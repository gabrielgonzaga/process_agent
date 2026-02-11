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
Unit tests for the Process Architect Agent (Root).
Verifies correct initialization of sub-agents and tools.
"""
import pytest
from app.process_architect.agent import ProcessArchitectAgent
from app.sipoc.agent import SIPOCAgent
from google.adk.models import BaseLlm
from unittest.mock import MagicMock
from pydantic import PrivateAttr

class MockLlm(BaseLlm):
    _mock_gen: MagicMock = PrivateAttr(default_factory=MagicMock)

    def generate_content(self, prompt, **kwargs):
        return self._mock_gen(prompt, **kwargs)
        
    async def generate_content_async(self, prompt, **kwargs):
        return self._mock_gen(prompt, **kwargs)

@pytest.fixture
def mock_model():
    return MockLlm(model="mock-model")

def test_process_architect_initialization(mock_model):
    """
    Verifies that the root agent initializes its sub-agents and tools correctly.
    """
    agent = ProcessArchitectAgent(model=mock_model)
    
    assert agent.name == "process_architect"
    assert "Process Architect" in agent.instruction
    
    # 1. SIPOC Agent Tool
    from google.adk.tools import AgentTool
    assert isinstance(agent.tools[0], AgentTool)
    assert agent.tools[0].agent.name == "sipoc_agent"
    
    # 3. Governance Tool (upsert_process)
    assert hasattr(agent.tools[2], '__name__')
    assert agent.tools[2].__name__ == "upsert_process"

    # 4. Governance Tool (log_communication)
    assert hasattr(agent.tools[3], '__name__')
    assert agent.tools[3].__name__ == "log_communication"

    # 5. Governance Tool (find_process)
    assert hasattr(agent.tools[4], '__name__')
    assert agent.tools[4].__name__ == "find_process"

    # 6. Visualization Agent
    from app.visualization.agent import VisualizationAgent
    assert isinstance(agent.tools[5], AgentTool)
    assert isinstance(agent.tools[5].agent, VisualizationAgent)
    assert agent.tools[5].agent.name == "visualization_agent"
