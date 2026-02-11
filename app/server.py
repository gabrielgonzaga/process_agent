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
Main Entry Point for the Process Agent Application.

This module initializes the Google ADK App, wrapping the root Process Architect Agent.
It supports both direct execution (via `python -m app`) and CLI execution (via `adk run app`).
"""
from typing import Any

from app.common.pydantic_patch import apply_pydantic_patch

# Apply patch before importing adk
apply_pydantic_patch()

try:
    # Attempt absolute import first (standard usage)
    from .process_architect import root_agent
except ImportError:
    # Fallback to direct import for local testing/execution logic
    from process_architect import root_agent
from google.adk.apps.app import App

app = App(root_agent=root_agent, name="process_agent_app")