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
Unit tests for the SIPOC Agent.
Verifies correct initialization and prompt loading.
"""
import pytest
from app.sipoc.agent import sipoc_agent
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

def test_sipoc_agent_initialization(mock_model):
    """
    Verifies that the agent initializes correctly with the expected name and prompt.
    """
    agent = sipoc_agent
    # Inject mock model
    agent.model = mock_model
    
    assert agent.name == "sipoc_agent"
    assert "SIPOC" in agent.instruction # Checks if prompt was loaded
    assert isinstance(agent.model, MockLlm)
    
    # Check that VisualizationAgent is initialized as a tool
    assert len(agent.tools) == 1
    # Check by name as we removed the class
    assert agent.tools[0].agent.name == "visualization_agent"
