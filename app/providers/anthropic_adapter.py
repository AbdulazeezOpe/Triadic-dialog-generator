from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

from anthropic import APIError, APITimeoutError, AsyncAnthropic, RateLimitError

from app.models import TranscriptTurn
from app.providers.base import ProviderAdapter, render_transcript_for_provider


class AnthropicAdapter(ProviderAdapter):
    provider_id = "claude"

    def __init__(
        self,
        api_key: str,
        model: str,
        system_prompt_path: Path,
        timeout_seconds: int = 120,
    ) -> None:
        self.api_key = api_key
        self._client = AsyncAnthropic(api_key=api_key)
        self._model_name = model
        self._system_prompt_path = system_prompt_path
        self.timeout_seconds = timeout_seconds

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def system_prompt(self) -> str:
        return self._system_prompt_path.read_text(encoding="utf-8")

    async def stream_response(
        self, transcript: list[TranscriptTurn]
    ) -> AsyncIterator[str]:
        messages = [
            {
                "role": "user",
                "content": render_transcript_for_provider(transcript, self.provider_id),
            }
        ]
        try:
            async with self._client.messages.stream(
                model=self.model_name,
                system=self.system_prompt,
                max_tokens=4096,
                messages=messages,
            ) as stream:
                async for text in stream.text_stream:
                    yield text
        except RateLimitError:
            raise
        except APITimeoutError:
            raise
        except APIError:
            raise
