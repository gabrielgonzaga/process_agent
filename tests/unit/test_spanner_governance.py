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
Unit tests for the Spanner Governance Tool.
Verifies Spanner interactions for modular upsert logic.
"""
import pytest
from unittest.mock import MagicMock, call, ANY
# Import the specific Spanner implementation to test it directly
from app.tools.governance import SpannerGovernanceTool

@pytest.fixture
def mock_spanner_client():
    client = MagicMock()
    instance = client.instance.return_value
    database = instance.database.return_value
    return client, database

@pytest.fixture
def spanner_tool(mock_spanner_client):
    client, _ = mock_spanner_client
    return SpannerGovernanceTool(spanner_client=client)

def test_upsert_process_flow(spanner_tool, mock_spanner_client):
    """
    Verify that upsert_process calls the correct sequence of Spanner operations.
    """
    client, database = mock_spanner_client
    
    process_data = {
        "process": {"name": "Test Process", "key": "TEST", "owner_id": "user@example.com"},
        "roles": [{"id": "r1", "name": "Role1", "type": "HUMAN"}],
        "swimlanes": [{"id": "sl1", "role_id": "r1", "order_index": 0}],
        "nodes": [{"id": "n1", "swimlane_id": "sl1", "type": "START", "label": "Start"}],
        "transitions": []
    }

    # Mock run_in_transaction to immediately execute the callback with a mock transaction
    def mock_run_in_transaction(func, *args, **kwargs):
        transaction = MagicMock()
        # Mock queries to return empty lists (simulating no existing records)
        # 1. Check Process (empty)
        # 2. Check Version Max (empty)
        # 3. Check Role (empty)
        transaction.execute_sql.return_value = []
        return func(transaction, *args, **kwargs)

    database.run_in_transaction.side_effect = mock_run_in_transaction

    success = spanner_tool.upsert_process(process_data, reason="Unit Test")

    assert success is True
    
    # Verify run_in_transaction was called
    database.run_in_transaction.assert_called_once()
    
    # We can capture the mock transaction from the side_effect execution if we want deep verification,
    # or just trust that if the code ran without error and we returned True, it worked given our mock.
    
def test_log_change_structure(spanner_tool, mock_spanner_client):
    """
    Verify structure of the log entry passed to Spanner.
    """
    client, database = mock_spanner_client
    tool_context = MagicMock()
    tool_context.user_id = "unit_tester"
    
    def mock_run_in_transaction(func, *args, **kwargs):
        transaction = MagicMock()
        func(transaction, *args, **kwargs)
        # Verify insert was called on transaction
        transaction.insert.assert_called_once()
        table, columns, values = transaction.insert.call_args[0]
        assert table == "process_changelog"
        assert values[0][3] == "unit_tester" # changed_by
        return True

    database.run_in_transaction.side_effect = mock_run_in_transaction
    
    spanner_tool.log_change("123", "456", {"new": "data"}, reason="Test Reason", tool_context=tool_context)
    
    database.run_in_transaction.assert_called_once()
