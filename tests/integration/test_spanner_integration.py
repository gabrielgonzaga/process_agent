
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

"""
Integration tests for Process Architect Agent Spanner integration.
WARNING: This test interacts with REAL Spanner resources and requires valid credentials.
It attempts to insert a record and check for its existence.
"""
import pytest
import os
import uuid
import time
import json
import os

# Disable Spanner built-in metrics to avoid "missing instance_id" error
os.environ["GOOGLE_CLOUD_SPANNER_DISABLE_BUILTIN_METRICS"] = "true"

from google.cloud import spanner
from google.cloud.spanner_v1 import JsonObject
from app.tools.governance import GovernanceTool
from google.adk.tools import ToolContext

@pytest.mark.integration
def test_spanner_log_change_integration():
    """
    Verifies that log_change actually writes to Spanner.
    """
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    instance_id = os.getenv("SPANNER_INSTANCE", "process-agent-instance")
    database_id = os.getenv("SPANNER_DATABASE", "process-architecture")

    if not project_id:
        pytest.skip("Skipping Spanner integration test: GOOGLE_CLOUD_PROJECT not set.")

    # Initialize real Spanner client
    try:
        spanner_client = spanner.Client(project=project_id)
        instance = spanner_client.instance(instance_id)
        if not instance.exists():
             pytest.skip(f"Skipping Spanner integration test: Instance {instance_id} does not exist.")
        database = instance.database(database_id)
        if not database.exists():
             pytest.skip(f"Skipping Spanner integration test: Database {database_id} does not exist.")
    except Exception as e:
        pytest.skip(f"Skipping Spanner integration test: Could not connect to Spanner. Error: {e}")

    governance_tool = GovernanceTool(spanner_client=spanner_client)
    
    # Unique IDs for this test run
    # Process ID must be INT64 for Spanner
    test_process_id = uuid.uuid4().int & (1<<63)-1
    test_version_id = uuid.uuid4().int & (1<<63)-1
    test_new_value = "integration_verified"
    
    # Mock context
    class MockContext:
        user_id = "integration-tester@adk.google.com"
        
    # Execute log_change (Real Insert)
    success = governance_tool.log_change(
        process_id=test_process_id,
        new_value={"val": test_new_value},
        field="status",
        old_value={"val": "init"},
        reason="Automated Integration Test",
        # version_id should be INT64
        version_id=test_version_id,
        tool_context=MockContext()
    )
    
    assert success is True, "log_change returned False"
    
    # Verify via Query
    # Spanner reads are usually consistent immediately (strong consistency)
    
    with database.snapshot() as snapshot:
        results = snapshot.execute_sql(
            "SELECT count(*) FROM process_changelog WHERE entity_id = @proc_id",
            params={"proc_id": test_process_id},
            param_types={"proc_id": spanner.param_types.INT64}
        )
        count = list(results)[0][0]
    
    assert count >= 1, f"Expected at least 1 row for process_id {test_process_id}, found {count}"

if __name__ == "__main__":
    # Allow running directly
    pytest.main([__file__])
