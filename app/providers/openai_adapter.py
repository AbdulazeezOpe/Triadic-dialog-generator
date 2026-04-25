from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

from openai import AsyncOpenAI

from app.models import TranscriptTurn
from app.providers.base import ProviderAdapter, render_transcript_for_provider


class OpenAIAdapter(ProviderAdapter):
    provider_id = "openai"

    def __init__(
        self,
        api_key: str,
        model: str,
        system_prompt_path: Path,
        timeout_seconds: int = 120,
    ) -> None:
        self.api_key = api_key
        self._client = AsyncOpenAI(api_key=api_key)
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
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": render_transcript_for_provider(transcript, self.provider_id),
            },
        ]

        stream = await self._client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content or ""
            if delta:
                yield delta
