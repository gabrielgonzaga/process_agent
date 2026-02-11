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
Unit tests for the SQLite Governance Tool.
"""
import pytest
import sqlite3
import os
import json
from app.tools.sqlite_governance import SQLiteGovernanceTool
from unittest.mock import MagicMock

@pytest.fixture
def sqlite_tool(tmp_path):
    # Use temporary file for testing to persist data across connections
    db_file = tmp_path / "test_process.db"
    tool = SQLiteGovernanceTool(db_path=str(db_file))
    return tool

def test_initialize_db(sqlite_tool):
    conn = sqlite_tool._get_connection()
    cursor = conn.cursor()
    
    # Check if tables exist
    tables = ["process", "process_version", "role", "swimlane", "process_node", "process_transition", "process_changelog"]
    for table in tables:
        cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}'")
        assert cursor.fetchone() is not None, f"Table {table} should exist"
    conn.close()

def test_upsert_process_sqlite(sqlite_tool):
    process_data = {
        "process": {"name": "Test Process", "key": "TEST_SQLITE", "owner_id": "user@example.com"},
        "roles": [{"id": "r1", "name": "Role1", "type": "HUMAN"}],
        "swimlanes": [{"id": "sl1", "role_id": "r1", "order_index": 0}],
        "nodes": [{"id": "n1", "swimlane_id": "sl1", "type": "START", "label": "Start"}],
        "transitions": []
    }
    
    success = sqlite_tool.upsert_process(process_data, reason="Unit Test")
    assert success is True
    
    conn = sqlite_tool._get_connection()
    cursor = conn.cursor()
    
    # Verify Process
    cursor.execute("SELECT * FROM process WHERE process_key = 'TEST_SQLITE'")
    process = cursor.fetchone()
    assert process is not None
    assert process['name'] == "Test Process"
    
    # Verify Version
    cursor.execute("SELECT * FROM process_version WHERE process_id = ?", (process['id'],))
    version = cursor.fetchone()
    assert version is not None
    assert version['version_num'] == 1
    
    # Verify Role
    cursor.execute("SELECT * FROM role WHERE name = 'Role1'")
    role = cursor.fetchone()
    assert role is not None
    
    # Verify Node
    cursor.execute("SELECT * FROM process_node WHERE label = 'Start'")
    node = cursor.fetchone()
    assert node is not None
    
    # Verify Changelog
    cursor.execute("SELECT * FROM process_changelog")
    log = cursor.fetchone()
    assert log is not None
    assert log['changed_by'] == "unknown" # No context provided
    
    conn.close()

def test_log_interaction(sqlite_tool):
    """Test log communication."""
    # First create a process to link to
    process_data = {
        "process": {"name": "Test Process", "key": "TEST_COMM", "owner_id": "user@example.com"}
    }
    sqlite_tool.upsert_process(process_data)
    
    success = sqlite_tool.log_communication(
        process_key="TEST_COMM",
        message="Hello World",
        sender="User",
        recipient="Agent"
    )
    assert success is True
    
    conn = sqlite_tool._get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM process_communication_log WHERE message = 'Hello World'")
    row = cursor.fetchone()
    assert row is not None
    assert row['sender'] == "User"
    conn.close()
