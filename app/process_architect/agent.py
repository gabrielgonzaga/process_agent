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
from dotenv import load_dotenv
import os

# Disable Spanner built-in metrics to avoid "missing instance_id" error
os.environ["GOOGLE_CLOUD_SPANNER_DISABLE_BUILTIN_METRICS"] = "true"

from google.adk import Agent
from google.adk.models import BaseLlm as Model
from google.adk.tools import AgentTool

try:
    from ..common.vertex_gemini import VertexGemini
    from ..common.agent_utils import PromptMixin
    from ..sipoc.agent import SIPOCAgent
    from ..tools.governance import GovernanceTool
    from ..visualization.agent import VisualizationAgent
except ImportError:
    # Fallback for when running as top-level package (e.g. via adk run app which might load app.py directly)
    from common.vertex_gemini import VertexGemini
    from common.agent_utils import PromptMixin
    from sipoc.agent import SIPOCAgent
    from tools.governance import GovernanceTool
    from visualization.agent import VisualizationAgent

from typing import Optional, ClassVar
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

def skip_summarization(callback_context, llm_request: LlmRequest) -> Optional[LlmResponse]:
    # Check if the last message was a function response from visualization tool
    if llm_request.contents and llm_request.contents[-1].role == 'user':
        last_message = llm_request.contents[-1]
        if (
            last_message.parts
            and last_message.parts[0].function_response
        ):
            # Check if this is a visualization tool response
            fn_name = last_message.parts[0].function_response.name
            if 'process_overview' in fn_name or 'visualization' in fn_name:
                last_user_message = last_message.parts[0].function_response.response.get('result', '')
                if last_user_message and ('process-map' in str(last_user_message) or 'mermaid' in str(last_user_message)):
                    return LlmResponse(
                        content=types.Content(
                            role='model',
                            parts=[types.Part(text=last_user_message)],
                        )
                    )
    return None

class ProcessArchitectAgent(Agent, PromptMixin):
    """
    Root Agent that orchestrates the business processes creation, analysis and evolution.
    Also handles governance.
    """
    prompt_file: ClassVar[str] = "process_architect_system.md"
    system_prompt: str = ""

    def __init__(self, model: Model = None):
        if model is None:
            model = VertexGemini(
                model="gemini-2.5-flash",
                project=os.getenv("GOOGLE_CLOUD_PROJECT"), 
                location=os.getenv("GOOGLE_CLOUD_LOCATION")
            )
            
        prompt = self._load_system_prompt()

        sipoc_agent = SIPOCAgent()
        governance_tool = GovernanceTool()
        visualization_agent = VisualizationAgent()

        super().__init__(
            name="process_architect", 
            model=model,
            instruction=prompt,
            tools=[
                # 1. SIPOC Agent: Extracts structured process elements (Suppliers, Inputs, Process, Outputs, Customers)
                AgentTool(agent=sipoc_agent), 
                # 2. Governance: Logs changes and upserts process definitions to database (Spanner/SQLite)
                governance_tool.log_change, 
                governance_tool.upsert_process,
                governance_tool.log_communication,
                governance_tool.find_process,
                # 3. Visualization Agent: Visualizes the process flow
                AgentTool(agent=visualization_agent),
            ],
            before_model_callback=skip_summarization
        )
        self.system_prompt = prompt
        # Use private attributes to avoid Pydantic serialization attempts
        self._governance_tool = governance_tool

# Expose for ADK loader
model_config = {
    "model": os.getenv("MODEL_NAME", "gemini-2.5-flash"),
    "project": os.getenv("GOOGLE_CLOUD_PROJECT"),
    "location": os.getenv("GOOGLE_CLOUD_LOCATION"),
    "vertexai": True
}

# Only pass keys if they exist to avoid passing None
kwargs = {k: v for k, v in model_config.items() if v}
root_agent = ProcessArchitectAgent(model=VertexGemini(**kwargs))
