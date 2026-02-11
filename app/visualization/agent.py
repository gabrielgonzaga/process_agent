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
import logging
from dotenv import load_dotenv
from google.adk import Agent
from google.adk.models import BaseLlm as Model

from typing import ClassVar, Any, Optional
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

logger = logging.getLogger(__name__)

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

# Monkeypatch Pydantic schema for mcp.client.session.ClientSession
# This is required because litellm/google.adk might import ClientSession which lacks Pydantic V2 schema
try:
    import mcp.client.session
    from pydantic import GetCoreSchemaHandler
    from pydantic_core import core_schema

    def client_session_schema(cls, source_type: type[Any], handler: GetCoreSchemaHandler) -> core_schema.CoreSchema:
        """Schema for ClientSession to avoid Pydantic errors."""
        return core_schema.any_schema()

    mcp.client.session.ClientSession.__get_pydantic_core_schema__ = classmethod(client_session_schema)
    logger.debug("ClientSession Patch Applied in visualization/agent.py")
except ImportError:
    pass

try:
    from ..common.vertex_gemini import VertexGemini
    from ..common.agent_utils import PromptMixin
    from ..tools.visualization import VisualizationToolset
except ImportError:
    from common.vertex_gemini import VertexGemini
    from common.agent_utils import PromptMixin
    from tools.visualization import VisualizationToolset

load_dotenv()

class VisualizationAgent(Agent, PromptMixin):
    """
    Agent responsible for handling visualization for process management tasks.
    """
    prompt_file: ClassVar[str] = "visualization_agent.md"
    system_prompt: str = ""

    def __init__(self, model: Model = None):
        """Initializes the Visualization Agent with a Vertex Gemini model."""
        if model is None:
            model = VertexGemini(
                model="gemini-2.5-flash",
                project=os.getenv("GOOGLE_CLOUD_PROJECT"),
                location=os.getenv("GOOGLE_CLOUD_LOCATION")
            )

        prompt = self._load_system_prompt()

        visualization_toolset = VisualizationToolset()
        
        super().__init__(
            name="visualization_agent", 
            model=model,
            description="Agent responsible for handling all visualization tasks for processes management.",
            instruction=prompt,
            tools=[
                visualization_toolset
            ],
            before_model_callback=skip_summarization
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

root_agent = VisualizationAgent(model=VertexGemini(**kwargs))
