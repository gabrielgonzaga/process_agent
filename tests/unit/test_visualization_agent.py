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
Unit tests for the Visualization Agent.
Verifies correct initialization and toolset integration.
"""
import pytest
import json
from app.visualization.agent import visualization_agent
from google.adk.models import BaseLlm
from unittest.mock import MagicMock
from pydantic import PrivateAttr
from app.tools.visualization import A2UIVisualizationToolset as VisualizationToolset

class MockLlm(BaseLlm):
    _mock_gen: MagicMock = PrivateAttr(default_factory=MagicMock)

    def generate_content(self, prompt, **kwargs):
        return self._mock_gen(prompt, **kwargs)

    async def generate_content_async(self, prompt, **kwargs):
        return self._mock_gen(prompt, **kwargs)

@pytest.fixture
def mock_model():
    return MockLlm(model="mock-model")

def test_visualization_agent_initialization(mock_model):
    """
    Verifies that the agent initializes correctly with the expected name and prompt.
    """
    agent = visualization_agent
    # Inject mock model
    agent.model = mock_model
    
    assert agent.name == "visualization_agent"
    
    # Check if instruction is set
    assert agent.instruction is not None
    # Check if tools are set
    assert len(agent.tools) == 1 
    assert isinstance(agent.tools[0], VisualizationToolset)

def test_visualization_toolset_methods():
    """
    Verifies that the VisualizationToolset methods work as expected.
    """
    toolset = VisualizationToolset()
    
    # Test Data
    process_data = {
        "process": {"name": "Test Process", "owner_id": "user@example.com"},
        "roles": [{"id": "r1", "name": "Admin", "type": "HUMAN"}],
        "swimlanes": [{"id": "s1", "role_id": "r1", "order_index": 0}],
        "nodes": [{"id": "n1", "swimlane_id": "s1", "type": "START", "label": "Start Node"}],
        "transitions": []
    }
    
    # Test to_markdown
    md = toolset.to_markdown(process_data)
    assert "# Process: Test Process" in md
    assert "Start Node" in md
    
    # Test to_mermaid
    mermaid = toolset.to_mermaid(process_data)
    assert "graph TD" in mermaid
    assert "Start Node" in mermaid

    # Test render_process_view
    view = toolset.render_process_view(process_data=process_data)
    assert view["type"] == "process-map"
    assert "props" in view
    assert "data" in view["props"]
