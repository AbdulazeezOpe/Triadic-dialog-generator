from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class TurnError:
    code: str
    message: str
    retryable: bool = False
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class TranscriptTurn:
    speaker: str
    timestamp: str
    turn_order: int
    provider: str | None
    model: str | None
    status: str
    content: str
    error: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SessionTranscript:
    session_id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=utc_now_iso)
    model_config: dict[str, Any] = field(default_factory=dict)
    turns: list[TranscriptTurn] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "model_config": self.model_config,
            "turns": [turn.to_dict() for turn in self.turns],
        }


@dataclass(slots=True)
class InputEvent:
    content: str
    submitted_at: str = field(default_factory=utc_now_iso)


@dataclass(slots=True)
class ProviderResult:
    provider: str
    model: str
    status: str
    content: str
    error: TurnError | None = None
