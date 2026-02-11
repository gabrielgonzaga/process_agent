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
from google.adk import Agent
from google.adk.models import BaseLlm as Model
try:
    # Relative imports for checking package context
    from ..common.vertex_gemini import VertexGemini
    from ..common.agent_utils import PromptMixin
    from ..visualization.agent import VisualizationAgent
except ImportError:
    # Fallback imports for running as a standalone script
    from common.vertex_gemini import VertexGemini
    from common.agent_utils import PromptMixin
    from visualization.agent import VisualizationAgent

from google.adk.tools import AgentTool
from typing import ClassVar


class SIPOCAgent(Agent, PromptMixin):
    """
    Agent responsible for converting process descriptions into structured JSON data conforming to the SIPOC model.
    """
    prompt_file: ClassVar[str] = "sipoc_system.md"
    system_prompt: str = ""

    def __init__(self, model: Model = None):
        """Initializes the SIPOC Agent with a Vertex Gemini model."""
        if model is None:
            model = VertexGemini(
                model="gemini-2.5-flash",
                project=os.getenv("GOOGLE_CLOUD_PROJECT"),
                location=os.getenv("GOOGLE_CLOUD_LOCATION")
            )
            
        prompt = self._load_system_prompt()
        visualization_agent = VisualizationAgent()
        
        super().__init__(
            # OBS: passing model object as kwargs
            name="sipoc_agent", 
            model=model,
            instruction=prompt,
            tools=[AgentTool(agent=visualization_agent)]
        )
        self.system_prompt = prompt

# Expose for ADK loader
model_config = {
    "model": os.getenv("MODEL_NAME", "gemini-2.5-flash"),
    "project": os.getenv("GOOGLE_CLOUD_PROJECT"),
    "location": os.getenv("GOOGLE_CLOUD_LOCATION"),
    "vertexai": True
}
kwargs = {k: v for k, v in model_config.items() if v}
root_agent = SIPOCAgent(model=VertexGemini(**kwargs))
