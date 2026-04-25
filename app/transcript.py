from __future__ import annotations

import asyncio

from app.models import SessionTranscript, TranscriptTurn, TurnError, utc_now_iso


class CanonicalTranscript:
    def __init__(self, model_config: dict[str, object]) -> None:
        self._transcript = SessionTranscript(model_config=model_config)
        self._lock = asyncio.Lock()

    @property
    def session_id(self) -> str:
        return self._transcript.session_id

    @property
    def created_at(self) -> str:
        return self._transcript.created_at

    async def snapshot(self) -> SessionTranscript:
        async with self._lock:
            turns = [TranscriptTurn(**turn.to_dict()) for turn in self._transcript.turns]
            return SessionTranscript(
                session_id=self._transcript.session_id,
                created_at=self._transcript.created_at,
                model_config=dict(self._transcript.model_config),
                turns=turns,
            )

    async def commit_turn(
        self,
        *,
        speaker: str,
        provider: str | None,
        model: str | None,
        status: str,
        content: str,
        error: TurnError | None = None,
    ) -> TranscriptTurn:
        async with self._lock:
            turn = TranscriptTurn(
                speaker=speaker,
                timestamp=utc_now_iso(),
                turn_order=len(self._transcript.turns) + 1,
                provider=provider,
                model=model,
                status=status,
                content=content,
                error=error.to_dict() if error else None,
            )
            self._transcript.turns.append(turn)
            return TranscriptTurn(**turn.to_dict())
