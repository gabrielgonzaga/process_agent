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

logger = logging.getLogger(__name__)

class PromptMixin:
    """
    Mixin to load system prompts from a file.
    Expects the class to have a `system_prompt` attribute (defaulting to empty string).
    """
    def _load_system_prompt(self) -> str:
        """
        Loads the system prompt from the centralized `agent/prompts` directory.
        Requires the class to have a `prompt_file` attribute (e.g. "process_architect_system.md").
        """
        if not hasattr(self, "prompt_file") or not self.prompt_file:
            # Fallback or return empty if no prompt file specified
            return ""
        
        return load_system_prompt(self.prompt_file)


def load_system_prompt(prompt_file: str) -> str:
    """
    Loads the system prompt from the centralized `app/prompts` directory.
    """
    # Resolving path relative to this file
    # File is at: app/common/agent_utils.py
    # Prompts are at: app/prompts/
    base_path = os.path.dirname(os.path.abspath(__file__))
    prompt_path = os.path.join(base_path, "..", "prompts", prompt_file)
    
    try:
        with open(prompt_path, "r") as f:
            return f.read()
    except FileNotFoundError:
        logger.warning(f"Prompt file not found at {prompt_path}")
        return ""

