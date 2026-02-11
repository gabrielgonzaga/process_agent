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
Local Integration Test.
Verifies the GovernanceTool integration with SQLite using environment variables.
"""
import os
import pytest
import uuid
import sqlite3
import json
from unittest.mock import patch
from app.tools.governance import GovernanceTool

@pytest.mark.integration
def test_local_sqlite_integration():
    """
    Verifies that GovernanceTool correctly uses SQLite when configured via environment variables.
    Tests upsert_process and log_change.
    """
    db_path = "test_process_agent_local.db"
    
    # 1. Setup Environment
    os.environ["USE_LOCAL_DB"] = "true"
    os.environ["SQLITE_DB_PATH"] = db_path
    
    # Patch DB_FILE global in the module to ensure it picks up the new path
    with patch("app.tools.sqlite_governance.DB_FILE", db_path):
        # Cleanup before start
        if os.path.exists(db_path):
            os.remove(db_path)
            
        # 2. Initialize Tool
        tool = GovernanceTool()
        print(f"Tool impl: {type(tool._impl)}")
        
        # Verify DB file creation
        assert os.path.exists(db_path), "SQLite DB file should be created on initialization"
        
        # 3. Test upsert_process
        unique_key = f"LOCAL_{uuid.uuid4().hex}"
        process_data = {
            "process": {
                "name": "Local Integration Test", 
                "key": unique_key, 
                "owner_id": "tester"
            },
            "roles": [{"id": "r1", "name": "Tester", "type": "HUMAN"}],
            "swimlanes": [{"id": "s1", "role_id": "r1"}],
            "nodes": [{"id": "n1", "swimlane_id": "s1", "type": "START", "label": "Start"}],
            "transitions": []
        }
        
        success = tool.upsert_process(process_data, reason="Integration Test")
        assert success is True, "upsert_process failed"
        
        # Verify persistence
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM process WHERE process_key = ?", (unique_key,))
        row = cursor.fetchone()
        assert row is not None, "Process record not found in DB"
        conn.close()
        
        # 4. Test log_change
        # Get DB IDs
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM process WHERE process_key = ?", (unique_key,))
        pid = cursor.fetchone()[0]
        cursor.execute("SELECT id FROM process_version WHERE process_id = ?", (pid,))
        vid = cursor.fetchone()[0]
        conn.close()
        
        success = tool.log_change(
            process_id=pid,
            version_id=vid,
            new_value={"status": "active"},
            field="status",
            reason="Activation"
        )
        assert success is True, "log_change failed"
        
        # Verify log
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM process_changelog WHERE entity_id = ?", (pid,))
        log_rows = cursor.fetchall()
        assert len(log_rows) >= 2, "Should have at least 2 logs (1 from upsert, 1 from log_change)"
        conn.close()

        # Cleanup
        if os.path.exists(db_path):
            os.remove(db_path)
            
    print("✅ Local SQLite Integration Verified")

if __name__ == "__main__":
    test_local_sqlite_integration()
