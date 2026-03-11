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
    # Relative imports
    from ..common.agent_utils import load_system_prompt
    from ..visualization.agent import visualization_agent
except ImportError:
    # Fallback imports
    from common.agent_utils import load_system_prompt
    from visualization.agent import visualization_agent

from google.adk.tools import AgentTool
from google.genai import types

sipoc_agent = Agent(
    name="sipoc_agent",
    model="gemini-2.5-flash",
    description="Agent responsible for converting process descriptions into structured JSON data conforming to the SIPOC model.",
    instruction=load_system_prompt("sipoc_system.md"),
    tools=[AgentTool(agent=visualization_agent)],
    generate_content_config=types.GenerateContentConfig(
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(initial_delay=2, attempts=5),
        ),
    )
)

