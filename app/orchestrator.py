from __future__ import annotations

import asyncio

from anthropic import APIError as AnthropicAPIError
from anthropic import APITimeoutError as AnthropicTimeoutError
from anthropic import RateLimitError as AnthropicRateLimitError
from openai import APIError as OpenAIAPIError
from openai import APITimeoutError as OpenAITimeoutError
from openai import RateLimitError as OpenAIRateLimitError

from app.events import EventBus
from app.models import InputEvent, ProviderResult, TranscriptTurn, TurnError
from app.persistence import persist_session
from app.providers.base import ProviderAdapter, normalize_error
from app.transcript import CanonicalTranscript


class TurnOrchestrator:
    def __init__(
        self,
        transcript: CanonicalTranscript,
        event_bus: EventBus,
        session_dir,
        providers: list[ProviderAdapter],
    ) -> None:
        self._transcript = transcript
        self._event_bus = event_bus
        self._session_dir = session_dir
        self._providers = providers
        self._submit_lock = asyncio.Lock()
        self._provider_order = [provider.provider_id for provider in providers]

    def replace_transcript(self, transcript: CanonicalTranscript) -> None:
        self._transcript = transcript

    async def handle_input(self, input_event: InputEvent) -> None:
        async with self._submit_lock:
            user_turn = await self._transcript.commit_turn(
                speaker="user",
                provider=None,
                model=None,
                status="completed",
                content=input_event.content,
            )
            await self._event_bus.publish("user_turn", user_turn.to_dict())

            snapshot = await self._transcript.snapshot()
            results = await asyncio.gather(
                *[
                    self._collect_provider_response(provider, snapshot.turns)
                    for provider in self._providers
                ]
            )

            ordered_results = sorted(
                results,
                key=lambda item: self._provider_order.index(item.provider),
            )
            committed_turns: list[TranscriptTurn] = []
            for result in ordered_results:
                committed_turns.append(
                    await self._transcript.commit_turn(
                        speaker=result.provider,
                        provider=result.provider,
                        model=result.model,
                        status=result.status,
                        content=result.content,
                        error=result.error,
                    )
                )

            updated_snapshot = await self._transcript.snapshot()
            markdown_path, json_path = persist_session(updated_snapshot, self._session_dir)
            await self._event_bus.publish(
                "turn_resolved",
                {
                    "turns": [turn.to_dict() for turn in committed_turns],
                    "markdown_path": str(markdown_path),
                    "json_path": str(json_path),
                },
            )

    async def _collect_provider_response(
        self,
        provider: ProviderAdapter,
        transcript_turns: list[TranscriptTurn],
    ) -> ProviderResult:
        config_error = provider.configuration_error
        if config_error is not None:
            return ProviderResult(
                provider=provider.provider_id,
                model=provider.model_name,
                status="error",
                content="",
                error=config_error,
            )

        chunks: list[str] = []

        async def _stream() -> None:
            async for chunk in provider.stream_response(transcript_turns):
                chunks.append(chunk)
                await self._event_bus.publish(
                    "provider_delta",
                    {"provider": provider.provider_id, "delta": chunk},
                )

        try:
            async with asyncio.timeout(_provider_timeout(provider)):
                await _stream()
            return ProviderResult(
                provider=provider.provider_id,
                model=provider.model_name,
                status="completed",
                content="".join(chunks).strip(),
            )
        except TimeoutError:
            return ProviderResult(
                provider=provider.provider_id,
                model=provider.model_name,
                status="timeout",
                content="",
                error=TurnError(
                    code="timeout",
                    message=f"{provider.provider_id} exceeded configured timeout",
                    retryable=True,
                ),
            )
        except (AnthropicRateLimitError, OpenAIRateLimitError) as exc:
            return normalize_error(provider.provider_id, provider.model_name, exc, "rate_limit")
        except (AnthropicTimeoutError, OpenAITimeoutError) as exc:
            return normalize_error(provider.provider_id, provider.model_name, exc, "timeout")
        except (AnthropicAPIError, OpenAIAPIError) as exc:
            return normalize_error(provider.provider_id, provider.model_name, exc, "provider_api_error")
        except Exception as exc:
            return normalize_error(provider.provider_id, provider.model_name, exc, "unexpected_error")


def _provider_timeout(provider: ProviderAdapter) -> int:
    return getattr(provider, "timeout_seconds", 120)
