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

from typing import AsyncIterator, Optional
import logging
from google.adk.models import Gemini, LlmRequest, LlmResponse
from google.genai import Client, types

logger = logging.getLogger(__name__)


class VertexGemini(Gemini):
    project: Optional[str] = None
    location: Optional[str] = None
    vertexai: bool = True

    @property
    def api_client(self) -> Client:
        if hasattr(self, "_api_client_instance"):
            return self._api_client_instance

        self._api_client_instance = Client(
            vertexai=self.vertexai,
            project=self.project,
            location=self.location,
            http_options=types.HttpOptions(
                headers=self._tracking_headers(),
                retry_options=self.retry_options,
            )
        )
        return self._api_client_instance

    async def generate_content_async(self, llm_request: LlmRequest, **kwargs) -> AsyncIterator[LlmResponse]:
        """
        Overrides the base generate_content_async to use direct client calls (non-streaming),
        fixing compatibility issues with gemini in ADK.
        """
        logger.debug(f"VertexGemini.generate_content_async called with request: {llm_request.contents}")
        try:
            response = await self.api_client.aio.models.generate_content(
                model=self.model,
                contents=llm_request.contents,
                config=llm_request.config
            )
            logger.debug(f"VertexGemini received response: {response.candidates[0].content if response.candidates else 'No candidates'}")
            
            # content might be None if blocked
            content = None
            finish_reason = None
            if response.candidates:
                content = response.candidates[0].content
                finish_reason = response.candidates[0].finish_reason
                
            yield LlmResponse(
                content=content,
                usage_metadata=response.usage_metadata,
                finish_reason=finish_reason
            )
        except Exception as e:
            logger.debug(f"VertexGemini error: {e}")
            raise
