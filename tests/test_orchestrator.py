from __future__ import annotations

import asyncio
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from app.events import EventBus
from app.models import InputEvent, TranscriptTurn, TurnError, utc_now_iso
from app.orchestrator import TurnOrchestrator
from app.providers.base import ProviderAdapter, render_transcript_for_provider
from app.transcript import CanonicalTranscript

TEST_OUTPUT_DIR = Path(__file__).resolve().parent.parent / ".test_output"


class FakeProvider(ProviderAdapter):
    def __init__(
        self,
        provider_id: str,
        model_name: str,
        chunks: list[str],
        *,
        delay_seconds: float = 0.0,
        exc: Exception | None = None,
        timeout_seconds: int = 120,
    ) -> None:
        self.provider_id = provider_id
        self._model_name = model_name
        self._chunks = chunks
        self._delay_seconds = delay_seconds
        self._exc = exc
        self.timeout_seconds = timeout_seconds
        self.seen_turns: list[TranscriptTurn] = []
        self.api_key = "configured"

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def system_prompt(self) -> str:
        return "test prompt"

    async def stream_response(self, transcript: list[TranscriptTurn]):
        self.seen_turns = transcript
        if self._exc is not None:
            raise self._exc
        for chunk in self._chunks:
            if self._delay_seconds:
                await asyncio.sleep(self._delay_seconds)
            yield chunk


class OrchestratorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        TEST_OUTPUT_DIR.mkdir(exist_ok=True)
        for path in TEST_OUTPUT_DIR.glob("*"):
            path.unlink()

    async def test_deterministic_order_and_persistence_with_parallel_completion(self):
        transcript = CanonicalTranscript(
            model_config={
                "claude_provider": "claude",
                "claude_model": "claude-model",
                "openai_provider": "openai",
                "openai_model": "openai-model",
            }
        )
        orchestrator = TurnOrchestrator(
            transcript=transcript,
            event_bus=EventBus(),
            session_dir=TEST_OUTPUT_DIR,
            providers=[
                FakeProvider("claude", "claude-model", ["hello"], delay_seconds=0.03),
                FakeProvider("openai", "openai-model", ["world"], delay_seconds=0.0),
            ],
        )

        await orchestrator.handle_input(InputEvent(content="Test prompt"))
        snapshot = await transcript.snapshot()

        self.assertEqual([turn.speaker for turn in snapshot.turns], ["user", "claude", "openai"])
        self.assertEqual(snapshot.turns[1].content, "hello")
        self.assertEqual(snapshot.turns[2].content, "world")

        files = list(TEST_OUTPUT_DIR.glob("*.json"))
        self.assertEqual(len(files), 1)
        payload = json.loads(files[0].read_text(encoding="utf-8"))
        self.assertEqual(payload["turns"][1]["speaker"], "claude")
        self.assertEqual(payload["turns"][2]["speaker"], "openai")

    async def test_timeout_becomes_structured_turn_without_blocking_success(self):
        transcript = CanonicalTranscript(
            model_config={
                "claude_provider": "claude",
                "claude_model": "claude-model",
                "openai_provider": "openai",
                "openai_model": "openai-model",
            }
        )
        orchestrator = TurnOrchestrator(
            transcript=transcript,
            event_bus=EventBus(),
            session_dir=TEST_OUTPUT_DIR,
            providers=[
                FakeProvider("claude", "claude-model", ["ok"]),
                FakeProvider(
                    "openai",
                    "openai-model",
                    ["slow"],
                    delay_seconds=0.05,
                    timeout_seconds=120,
                ),
            ],
        )

        original_timeout = asyncio.timeout

        def short_timeout(_: float):
            return original_timeout(0.01)

        with patch("app.orchestrator.asyncio.timeout", short_timeout):
            await orchestrator.handle_input(InputEvent(content="Test prompt"))

        snapshot = await transcript.snapshot()
        self.assertEqual(snapshot.turns[1].status, "completed")
        self.assertEqual(snapshot.turns[2].status, "timeout")
        self.assertEqual(snapshot.turns[2].error["code"], "timeout")

    async def test_missing_provider_configuration_surfaces_clean_error(self):
        transcript = CanonicalTranscript(
            model_config={
                "claude_provider": "claude",
                "claude_model": "",
                "openai_provider": "openai",
                "openai_model": "openai-model",
            }
        )
        missing_provider = FakeProvider("claude", "", [])
        missing_provider.api_key = ""
        working_provider = FakeProvider("openai", "openai-model", ["ok"])
        orchestrator = TurnOrchestrator(
            transcript=transcript,
            event_bus=EventBus(),
            session_dir=TEST_OUTPUT_DIR,
            providers=[missing_provider, working_provider],
        )

        await orchestrator.handle_input(InputEvent(content="Test prompt"))

        snapshot = await transcript.snapshot()
        self.assertEqual(snapshot.turns[1].status, "error")
        self.assertEqual(snapshot.turns[1].error["code"], "configuration_error")
        self.assertEqual(snapshot.turns[2].status, "completed")


class TranscriptRenderTests(unittest.TestCase):
    def test_rendered_transcript_preserves_speaker_identity(self):
        transcript = [
            TranscriptTurn(
                speaker="user",
                timestamp=utc_now_iso(),
                turn_order=1,
                provider=None,
                model=None,
                status="completed",
                content="Compare these plans.",
                error=None,
            ),
            TranscriptTurn(
                speaker="claude",
                timestamp=utc_now_iso(),
                turn_order=2,
                provider="claude",
                model="claude-model",
                status="completed",
                content="Plan A is safer.",
                error=None,
            ),
            TranscriptTurn(
                speaker="openai",
                timestamp=utc_now_iso(),
                turn_order=3,
                provider="openai",
                model="openai-model",
                status="error",
                content="",
                error=TurnError(code="provider_api_error", message="boom").to_dict(),
            ),
        ]

        rendered = render_transcript_for_provider(transcript, "claude")
        self.assertIn("[Turn 2] CLAUDE provider=claude model=claude-model status=completed", rendered)
        self.assertIn("[Turn 3] OPENAI provider=openai model=openai-model status=error", rendered)
        self.assertIn("ERROR:", rendered)


if __name__ == "__main__":
    unittest.main()
