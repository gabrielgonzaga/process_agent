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
    from ..common.agent_utils import load_system_prompt
    from ..sipoc.agent import sipoc_agent
    from ..tools.governance import GovernanceTool
    from ..visualization.agent import visualization_agent
except ImportError:
    # Fallback for when running as top-level package
    from common.agent_utils import load_system_prompt
    from sipoc.agent import sipoc_agent
    from tools.governance import GovernanceTool
    from visualization.agent import visualization_agent

from typing import Optional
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

governance_tool = GovernanceTool()

a2ui_enabled = os.getenv("A2UI_ENABLED", "true").lower() == "true"
prompt_file = "process_architect_system.md" if a2ui_enabled else "process_architect_system_no_a2ui.md"

process_architect_agent = Agent(
    name="process_architect",
    model="gemini-2.5-flash",
    instruction=load_system_prompt(prompt_file),
    tools=[
        # 1. SIPOC Agent: Extracts structured process elements
        AgentTool(agent=sipoc_agent), 
        # 2. Governance: Logs changes and upserts process definitions to database
        governance_tool.log_change, 
        governance_tool.upsert_process,
        governance_tool.find_process,
        # 3. Visualization Agent: Visualizes the process flow
        AgentTool(agent=visualization_agent),
    ],
    before_model_callback=skip_summarization,
    generate_content_config=types.GenerateContentConfig(
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(initial_delay=2, attempts=5),
        ),
    )
)

root_agent = process_architect_agent

