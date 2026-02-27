# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import asyncio
import datetime
import importlib
import inspect
import json
import logging
import warnings
from typing import Any

import click
import google.auth
import vertexai
from vertexai._genai import _agent_engines_utils
from vertexai._genai.types import AgentEngine, AgentEngineConfig
from dotenv import load_dotenv
import os
import shutil
import tempfile
import contextlib
import fnmatch
from pathlib import Path

load_dotenv()

# Suppress google-cloud-storage version compatibility warning
warnings.filterwarnings(
    "ignore", category=FutureWarning, module="google.cloud.aiplatform"
)

logger = logging.getLogger(__name__)


def generate_class_methods_from_agent(agent_instance: Any) -> list[dict[str, Any]]:
    """Generate method specifications with schemas from agent's register_operations().

    See: https://docs.cloud.google.com/agent-builder/agent-engine/use/custom#supported-operations
    """
    registered_operations = _agent_engines_utils._get_registered_operations(
        agent=agent_instance
    )
    class_methods_spec = _agent_engines_utils._generate_class_methods_spec_or_raise(
        agent=agent_instance,
        operations=registered_operations,
    )
    class_methods_list = [
        _agent_engines_utils._to_dict(method_spec) for method_spec in class_methods_spec
    ]
    return class_methods_list


@contextlib.contextmanager
def create_clean_packages(source_packages: list[str]) -> list[str]:
    """Create temporary clean copies of source packages excluding large/unwanted files."""
    
    with tempfile.TemporaryDirectory(dir=os.getcwd()) as temp_dir:
        clean_paths = []
        temp_dir_name = os.path.basename(temp_dir)

        def custom_ignore_patterns(path, names):
            ignored = set()
            # Ignore the temp directory itself to prevent infinite recursion
            if temp_dir_name in names:
                ignored.add(temp_dir_name)
            
            # Standard ignores
            for pattern in [
                "node_modules",
                ".adk",
                "__pycache__",
                "*.pyc",
                ".git",
                ".DS_Store",
                "*.db",
                "*.lock",
                ".venv",
                "venv",
                ".pytest_cache",
                "site-packages",
                "tmp*", # Catch other temp directories
                "deployment_metadata.json",
                "deploy.log",
                ".terraform",
            ]:
                ignored.update(fnmatch.filter(names, pattern))
            return ignored

        for pkg_path in source_packages:
            src_path = Path(pkg_path).resolve()
            if not src_path.exists():
                logger.warning(f"Source package not found: {src_path}")
                continue
            
            dest_path = Path(temp_dir) / src_path.name
            logger.info(f"Staging clean package: {src_path} -> {dest_path}")
            
            if src_path.is_dir():
                shutil.copytree(src_path, dest_path, ignore=custom_ignore_patterns)
            else:
                shutil.copy2(src_path, dest_path)
            
            clean_paths.append(str(dest_path))
        
        # Verify package size
        total_size = 0
        for path in clean_paths:
            for root, _, files in os.walk(path):
                for f in files:
                    fp = os.path.join(root, f)
                    if not os.path.islink(fp):
                        total_size += os.path.getsize(fp)
        
        size_mb = total_size / (1024 * 1024)
        logger.info(f"Total package size: {size_mb:.2f} MB")
        
        if total_size > 8 * 1024 * 1024:  # 8MB limit
            raise ValueError(f"Package size {size_mb:.2f} MB exceeds the 8MB limit for Agent Engine.")

        yield clean_paths


def parse_key_value_pairs(kv_string: str | None) -> dict[str, str]:
    """Parse key-value pairs from a comma-separated KEY=VALUE string."""
    result = {}
    if kv_string:
        for pair in kv_string.split(","):
            if "=" in pair:
                key, value = pair.split("=", 1)
                result[key.strip()] = value.strip()
            else:
                logging.warning(f"Skipping malformed key-value pair: {pair}")
    return result


def write_deployment_metadata(
    remote_agent: Any,
    metadata_file: str = "deployment_metadata.json",
) -> None:
    """Write deployment metadata to file."""
    metadata = {
        "remote_agent_engine_id": remote_agent.api_resource.name,
        "deployment_target": "agent_engine",
        "is_a2a": False,
        "deployment_timestamp": datetime.datetime.now().isoformat(),
    }

    with open(metadata_file, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    logging.info(f"Agent Engine ID written to {metadata_file}")


def print_deployment_success(
    remote_agent: Any,
    location: str,
    project: str,
) -> None:
    """Print deployment success message with console URL."""
    # Extract agent engine ID and project number for console URL
    resource_name_parts = remote_agent.api_resource.name.split("/")
    agent_engine_id = resource_name_parts[-1]
    project_number = resource_name_parts[1]
    logger.info("✅ Deployment successful!")
    service_account = remote_agent.api_resource.spec.service_account
    if service_account:
        logger.info(f"Service Account: {service_account}")
    else:
        default_sa = (
            f"service-{project_number}@gcp-sa-aiplatform-re.iam.gserviceaccount.com"
        )
        logger.info(f"Service Account: {default_sa}")
    playground_url = f"https://console.cloud.google.com/vertex-ai/agents/locations/{location}/agent-engines/{agent_engine_id}/playground?project={project}"
    logger.info(f"📊 Open Console Playground: {playground_url}")


@click.command()
@click.option(
    "--project",
    default=None,
    help="GCP project ID (defaults to application default credentials)",
)
@click.option(
    "--location",
    default=lambda: os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1"),
    show_default="us-central1",
    help="GCP region (defaults to GOOGLE_CLOUD_LOCATION or us-central1)",
)
@click.option(
    "--display-name",
    default="example-agent",
    help="Display name for the agent engine",
)
@click.option(
    "--description",
    default="Simple ReAct agent",
    help="Description of the agent",
)
@click.option(
    "--source-packages",
    multiple=True,
    default=["./app"],
    help="Source packages to deploy. Can be specified multiple times (e.g., --source-packages=./app --source-packages=./lib)",
)
@click.option(
    "--entrypoint-module",
    default="app.agent_engine",
    help="Python module path for the agent entrypoint (required)",
)
@click.option(
    "--entrypoint-object",
    default="agent_engine",
    help="Name of the agent instance at module level (required)",
)
@click.option(
    "--requirements-file",
    default="app/app_utils/.requirements.txt",
    help="Path to requirements.txt file",
)
@click.option(
    "--set-env-vars",
    default=None,
    help="Comma-separated list of environment variables in KEY=VALUE format",
)
@click.option(
    "--labels",
    default=None,
    help="Comma-separated list of labels in KEY=VALUE format",
)
@click.option(
    "--service-account",
    default=None,
    help="Service account email to use for the agent engine",
)
@click.option(
    "--min-instances",
    type=int,
    default=1,
    help="Minimum number of instances (default: 1)",
)
@click.option(
    "--max-instances",
    type=int,
    default=10,
    help="Maximum number of instances (default: 10)",
)
@click.option(
    "--cpu",
    default="4",
    help="CPU limit (default: 4)",
)
@click.option(
    "--memory",
    default="8Gi",
    help="Memory limit (default: 8Gi)",
)
@click.option(
    "--container-concurrency",
    type=int,
    default=9,
    help="Container concurrency (default: 9)",
)
@click.option(
    "--num-workers",
    type=int,
    default=1,
    help="Number of worker processes (default: 1)",
)
def deploy_agent_engine_app(
    project: str | None,
    location: str,
    display_name: str,
    description: str,
    source_packages: tuple[str, ...],
    entrypoint_module: str,
    entrypoint_object: str,
    requirements_file: str,
    set_env_vars: str | None,
    labels: str | None,
    service_account: str | None,
    min_instances: int,
    max_instances: int,
    cpu: str,
    memory: str,
    container_concurrency: int,
    num_workers: int,
) -> AgentEngine:
    """Deploy the agent engine app to Vertex AI."""

    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    # Parse CLI environment variables and labels
    env_vars = parse_key_value_pairs(set_env_vars)
    labels_dict = parse_key_value_pairs(labels)

    # Set deployment-specific environment variables
    env_vars["GOOGLE_CLOUD_REGION"] = location
    env_vars["NUM_WORKERS"] = str(num_workers)

    # Enable telemetry by default for Agent Engine
    env_vars.setdefault("GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY", "true")
    env_vars.setdefault("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "true")
    
    # Propagate common configuration from local environment
    for key in ["USE_LOCAL_DB", "MODEL_NAME", "BQ_DATASET", "SPANNER_INSTANCE", "SPANNER_DATABASE"]:
        if val := os.environ.get(key):
            env_vars.setdefault(key, val)
    
    if os.environ.get("USE_LOCAL_DB") == "true":
         env_vars.setdefault("SQLITE_DB_PATH", "/tmp/process_agent.db")

    if not project:
        _, project = google.auth.default()

    logger.info("""
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║   🤖 DEPLOYING AGENT TO VERTEX AI AGENT ENGINE 🤖         ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
    """)

    # Log deployment parameters
    click.echo("\n📋 Deployment Parameters:")
    click.echo(f"  Project: {project}")
    click.echo(f"  Location: {location}")
    click.echo(f"  Display Name: {display_name}")
    click.echo(f"  Min Instances: {min_instances}")
    click.echo(f"  Max Instances: {max_instances}")
    click.echo(f"  CPU: {cpu}")
    click.echo(f"  Memory: {memory}")
    click.echo(f"  Container Concurrency: {container_concurrency}")
    if service_account:
        click.echo(f"  Service Account: {service_account}")
    if env_vars:
        click.echo("\n🌍 Environment Variables:")
        for key, value in sorted(env_vars.items()):
            click.echo(f"  {key}: {value}")

    source_packages_list = list(source_packages)

    # Initialize vertexai client
    client = vertexai.Client(
        project=project,
        location=location,
    )
    vertexai.init(project=project, location=location)

    # Add agent garden labels if configured

    # Dynamically import the agent instance to generate class_methods
    logging.info(f"Importing {entrypoint_module}.{entrypoint_object}")
    module = importlib.import_module(entrypoint_module)
    agent_instance = getattr(module, entrypoint_object)

    # If the agent_instance is a coroutine, await it to get the actual instance
    if inspect.iscoroutine(agent_instance):
        logging.info(f"Detected coroutine, awaiting {entrypoint_object}...")
        agent_instance = asyncio.run(agent_instance)
    # Generate class methods spec from register_operations
    class_methods_list = generate_class_methods_from_agent(agent_instance)

    display_name = os.getenv("DISPLAY_NAME") or "process-architect-agent"

    # Check if an agent with this name already exists
    existing_agents = list(client.agent_engines.list())
    matching_agents = [
        agent
        for agent in existing_agents
        if agent.api_resource.display_name == display_name
    ]

    if matching_agents:
        click.echo(f"\n📝 Updating existing agent: {display_name}")
    else:
        click.echo(f"\n🚀 Creating new agent: {display_name}")

    click.echo("🚀 Deploying to Vertex AI Agent Engine (this can take 3-5 minutes)...")

    # Use clean packages to avoid uploading unnecessary files
    # We change CWD to the temp dir so that the archive root contains 'app' directly
    # instead of 'tmpXYZ/app'.
    current_cwd = os.getcwd()
    try:
        with create_clean_packages(source_packages_list) as clean_source_packages:
            if not clean_source_packages:
                 raise ValueError("No packages to deploy.")

            # Identify the temp directory where packages were copied
            temp_dir = os.path.dirname(clean_source_packages[0])
            os.chdir(temp_dir)
            
            # Use relative paths (e.g. "app")
            relative_source_packages = [os.path.basename(p) for p in clean_source_packages]

            config = AgentEngineConfig(
                display_name=display_name,
                description=description,
                source_packages=relative_source_packages,
                entrypoint_module=entrypoint_module,
                entrypoint_object=entrypoint_object,
                class_methods=class_methods_list,
                env_vars=env_vars,
                service_account=service_account,
                requirements_file=requirements_file,
                labels=labels_dict,
                min_instances=min_instances,
                max_instances=max_instances,
                resource_limits={"cpu": cpu, "memory": memory},
                container_concurrency=container_concurrency,
                agent_framework="google-adk",
            )

            if matching_agents:
                remote_agent = client.agent_engines.update(
                    name=matching_agents[0].api_resource.name, config=config
                )
            else:
                remote_agent = client.agent_engines.create(config=config)
    finally:
        os.chdir(current_cwd)

    write_deployment_metadata(remote_agent)
    print_deployment_success(remote_agent, location, project)

    return remote_agent


if __name__ == "__main__":
    deploy_agent_engine_app()
