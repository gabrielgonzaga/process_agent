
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

import os
import glob
import sys
import time

# Disable Spanner built-in metrics to avoid "missing instance_id" error
os.environ["GOOGLE_CLOUD_SPANNER_DISABLE_BUILTIN_METRICS"] = "true"

from google.cloud import spanner
from google.api_core.exceptions import NotFound, AlreadyExists
from dotenv import load_dotenv

load_dotenv()

def apply_schema():
    print("--- 🚀 Starting Deployment (Spanner) ---")
    
    # Default values from Environment (Fallback)
    env_project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    env_instance_id = os.getenv("SPANNER_INSTANCE", "process-agent-instance")
    env_database_id = os.getenv("SPANNER_DATABASE", "process-architecture")

    # Final values
    project_id = env_project_id
    instance_id = env_instance_id
    database_id = env_database_id

    # Try loading from artifacts/config.yaml to override
    config_path = os.path.join(os.path.dirname(__file__), "../artifacts/config.yaml")
    if os.path.exists(config_path):
        print(f"Loading config from {config_path}")
        with open(config_path, "r") as f:
            for line in f:
                if ":" in line:
                    key, val = line.split(":", 1)
                    key = key.strip()
                    val = val.split("#")[0].strip().strip('"').strip("'")
                    
                    if key == "dataset_project_id" and val:
                         project_id = val
                    # Map dataset_id to database_id for compatibility if needed, but better to use specific keys
                    elif key == "spanner_instance_id" and val:
                         instance_id = val
                    elif key == "spanner_database_id" and val:
                         database_id = val

    # 2. Validation
    if not project_id or not instance_id or not database_id:
        print("Error: Missing configuration. Need project_id, instance_id, and database_id.")
        print(f"Current values: PROJECT={project_id}, INSTANCE={instance_id}, DATABASE={database_id}")
        sys.exit(1)

    print(f"Target Project:  {project_id}")
    print(f"Target Instance: {instance_id}")
    print(f"Target Database: {database_id}")
    print("------------------------------")

    spanner_client = spanner.Client(project=project_id)
    instance = spanner_client.instance(instance_id)

    if not instance.exists():
        print(f"❌ Instance {instance_id} does not exist. Please run Terraform first.")
        sys.exit(1)

    database = instance.database(database_id)
    
    if not database.exists():
        print(f"Database {database_id} does not exist. Creating...")
        try:
            operation = database.create()
            print("Waiting for database creation to complete...")
            operation.result(timeout=120)
            print("✅ Database created.")
        except Exception as e:
            print(f"❌ Failed to create database: {e}")
            sys.exit(1)
    else:
        print(f"Database {database_id} already exists.")

    # 4. Apply SQL Files
    schema_dir = os.path.join(os.path.dirname(__file__), "../schema/spanner")
    sql_files = sorted(glob.glob(f"{schema_dir}/*.sql"))
    
    if not sql_files:
        print(f"Warning: No SQL files found in {schema_dir}")
    
    all_ddl_statements = []

    for sql_file in sql_files:
        filename = os.path.basename(sql_file)
        print(f"Reading: {filename}")
        
        with open(sql_file, "r") as f:
            ddl = f.read()
            
        # Remove comments (simple approach) and split
        # Spanner DDL usually separated by semi-colon.
        
        # A simple parser to extract statements
        statements = ddl.split(";")
        for stmt in statements:
            stmt = stmt.strip()
            if not stmt:
                continue
            # Remove leading comments
            lines = stmt.split('\n')
            clean_lines = [l for l in lines if not l.strip().startswith("--")]
            clean_stmt = "\n".join(clean_lines).strip()
            
            if clean_stmt:
                all_ddl_statements.append(clean_stmt)

    if all_ddl_statements:
        print(f"Applying {len(all_ddl_statements)} DDL statements...")
        try:
            operation = database.update_ddl(all_ddl_statements)
            print("Waiting for DDL operation to complete...")
            operation.result(timeout=600)
            print("✅ Schema applied successfully.")
        except Exception as e:
            print(f"❌ Failed to apply schema: {e}")
            if hasattr(e, 'errors'):
                 for err in e.errors:
                     print(f"  - {err}")
            sys.exit(1)
    else:
        print("No DDL statements found to apply.")

    # Seed initial statuses (Data Manipulation)
    # Ideally this should be a separate script or part of the app, but we can do it here for convenience if needed.
    # However, setup_schema is typically DDL only.
    # Let's check if we want to seed data. The BigQuery script did INSERT.
    # Spanner `update_ddl` does NOT support INSERT.
    # We need to run DML for seeding.
    
    print("Checking for data seeding requirements...")
    # Check if process_status is empty
    with database.snapshot() as snapshot:
        results = snapshot.execute_sql("SELECT count(*) FROM process_status")
        count = list(results)[0][0]
        
    if count == 0:
        print("Seeding initial process statuses...")
        def insert_statuses(transaction):
            transaction.execute_update("""
                INSERT INTO process_status (code, label, description) VALUES
                    ('BACKLOG', 'Backlog', 'Process identified but not yet analyzed'),
                    ('ANALYSIS', 'In Analysis', 'Currently being mapped and analyzed'),
                    ('VALIDATED', 'Validated', 'Process mapping validated by owner'),
                    ('COMPLIANCE_ERROR', 'Compliance Error', 'Process flagged for compliance issues'),
                    ('ARCHIVED', 'Archived', 'Process no longer in use')
            """)
        
        try:
            database.run_in_transaction(insert_statuses)
            print("✅ Data seeded.")
        except Exception as e:
             print(f"❌ Failed to seed data: {e}")

    print("--- 🎉 Deployment Complete ---")

if __name__ == "__main__":
    apply_schema()
