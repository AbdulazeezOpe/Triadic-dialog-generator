from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from app.models import ProviderResult, TranscriptTurn, TurnError


class ProviderAdapter(ABC):
    provider_id: str

    @property
    @abstractmethod
    def model_name(self) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        raise NotImplementedError

    @abstractmethod
    async def stream_response(
        self, transcript: list[TranscriptTurn]
    ) -> AsyncIterator[str]:
        raise NotImplementedError

    @property
    def configuration_error(self) -> TurnError | None:
        missing: list[str] = []
        if not getattr(self, "model_name", ""):
            missing.append("model")
        if not getattr(self, "api_key", ""):
            missing.append("api_key")
        if not missing:
            return None
        return TurnError(
            code="configuration_error",
            message=f"Missing required configuration for {self.provider_id}: {', '.join(missing)}",
            retryable=False,
            details={"missing_fields": missing},
        )


def render_transcript_for_provider(
    transcript: list[TranscriptTurn], responder_id: str
) -> str:
    lines = [
        f"You are {responder_id}. Respond to the most recent user message while using the full shared transcript below.",
        "Each assistant turn is labeled so you can reference, critique, or revise the other provider's earlier statements.",
        "",
        "Shared transcript:",
    ]
    for turn in transcript:
        speaker = turn.speaker.upper()
        status = f" status={turn.status}"
        provider = f" provider={turn.provider}" if turn.provider else ""
        model = f" model={turn.model}" if turn.model else ""
        lines.append(
            f"[Turn {turn.turn_order}] {speaker}{provider}{model}{status} @ {turn.timestamp}"
        )
        if turn.content:
            lines.append(turn.content)
        if turn.error:
            lines.append(f"ERROR: {turn.error}")
        lines.append("")
    lines.append(f"Now continue the conversation as {responder_id}.")
    return "\n".join(lines).strip()


def normalize_error(provider: str, model: str, exc: Exception, code: str) -> ProviderResult:
    return ProviderResult(
        provider=provider,
        model=model,
        status="error",
        content="",
        error=TurnError(
            code=code,
            message=str(exc),
            retryable=code in {"rate_limit", "timeout"},
        ),
    )
