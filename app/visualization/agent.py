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
    from ..common.agent_utils import load_system_prompt
    from ..tools.visualization import A2UIVisualizationToolset, BasicVisualizationToolset
except ImportError:
    from common.agent_utils import load_system_prompt
    from tools.visualization import A2UIVisualizationToolset, BasicVisualizationToolset

load_dotenv()

a2ui_enabled = os.getenv("A2UI_ENABLED", "true").lower() == "true"

visualization_toolset = A2UIVisualizationToolset() if a2ui_enabled else BasicVisualizationToolset()
prompt_file = "visualization_agent.md" if a2ui_enabled else "visualization_agent_no_a2ui.md"

visualization_agent = Agent(
    name="visualization_agent",
    model="gemini-2.5-flash",
    description="Agent responsible for handling all visualization tasks for processes management.",
    instruction=load_system_prompt(prompt_file),
    tools=[
        visualization_toolset
    ],
    before_model_callback=skip_summarization,
    generate_content_config=types.GenerateContentConfig(
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(initial_delay=2, attempts=5),
        ),
    )
)

# Root agent is same as visualization_agent for this module if needed, 
# but usually it's used as a tool found in other agents.
root_agent = visualization_agent