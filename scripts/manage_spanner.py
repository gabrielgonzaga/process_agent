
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

import argparse
import os
import sys
import time
from dotenv import load_dotenv
from google.cloud import spanner
from google.api_core.exceptions import NotFound, AlreadyExists

load_dotenv()

def get_client(project_id):
    return spanner.Client(project=project_id)

def create_instance(project_id, instance_id, config, nodes, display_name):
    print(f"Creating Spanner Instance: {instance_id} in project {project_id}...")
    client = get_client(project_id)
    full_config = f"projects/{project_id}/instanceConfigs/{config}"
    print(f"Using config: {full_config}")
    instance = client.instance(instance_id, configuration_name=full_config, display_name=display_name, node_count=nodes)
    
    if instance.exists():
        print(f"Instance {instance_id} already exists.")
        return

    try:
        operation = instance.create()
        print("Waiting for creation to complete (this may take a few minutes)...")
        operation.result(timeout=300)
        print(f"✅ Instance {instance_id} created successfully.")
    except Exception as e:
        print(f"❌ Failed to create instance: {e}")
        sys.exit(1)

def delete_instance(project_id, instance_id):
    print(f"Attempting to delete Spanner Instance: {instance_id} in project {project_id}...")
    client = get_client(project_id)
    instance = client.instance(instance_id)

    if not instance.exists():
        print(f"Instance {instance_id} does not exist.")
        return

    confirm = input(f"⚠️  Are you sure you want to PERMANENTLY DELETE '{instance_id}'? (y/N): ")
    if confirm.lower() != 'y':
        print("Operation cancelled.")
        return

    try:
        instance.delete()
        print(f"✅ Instance {instance_id} deleted successfully.")
    except Exception as e:
        print(f"❌ Failed to delete instance: {e}")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="Manage Google Cloud Spanner Infrastructure")
    parser.add_argument("action", choices=["create", "delete"], help="Action to perform")
    parser.add_argument("--project_id", help="Google Cloud Project ID", default=os.getenv("GOOGLE_CLOUD_PROJECT"))
    parser.add_argument("--instance_id", help="Spanner Instance ID", default=os.getenv("SPANNER_INSTANCE", "process-agent-instance"))
    parser.add_argument("--config", help="Spanner Configuration", default="regional-us-central1")
    parser.add_argument("--nodes", help="Node count", type=int, default=1)
    parser.add_argument("--display_name", help="Display Name", default="Process Agent Instance")
    parser.add_argument("--env", choices=["prod", "test"], help="Environment preset (overrides instance_id)", default=None)

    args = parser.parse_args()

    project_id = args.project_id
    if not project_id:
        print("❌ GOOGLE_CLOUD_PROJECT is not set.")
        sys.exit(1)

    instance_id = args.instance_id
    display_name = args.display_name
    
    # Environment Logic
    if args.env == "test":
        instance_id = "process-agent-test"
        display_name = "Process Agent Test Instance"
    elif args.env == "prod":
        instance_id = "process-agent-instance"
        display_name = "Process Agent Prod Instance"

    if args.action == "create":
        create_instance(project_id, instance_id, args.config, args.nodes, display_name)
    elif args.action == "delete":
        delete_instance(project_id, instance_id)

if __name__ == "__main__":
    main()
