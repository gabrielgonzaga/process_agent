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
Pydantic Monkeypatch for MCP ClientSession.
See: https://github.com/pydantic/pydantic/issues/...
"""
from typing import Any

def apply_pydantic_patch():
    """
    Monkeypatch Pydantic schema for mcp.client.session.ClientSession
    This must be done BEFORE importing google.adk or any module that uses ClientSession in a Pydantic model
    """
    try:
        import mcp.client.session
        from pydantic import GetCoreSchemaHandler
        from pydantic_core import core_schema

        def client_session_schema(cls, source_type: type[Any], handler: GetCoreSchemaHandler) -> core_schema.CoreSchema:
            """Schema for ClientSession to avoid Pydantic errors."""
            return core_schema.any_schema()

        mcp.client.session.ClientSession.__get_pydantic_core_schema__ = classmethod(client_session_schema)
    except ImportError:
        pass
