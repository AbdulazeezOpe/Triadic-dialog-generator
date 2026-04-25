from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import AppConfig
from app.events import EventBus
from app.models import InputEvent
from app.orchestrator import TurnOrchestrator
from app.providers.anthropic_adapter import AnthropicAdapter
from app.providers.openai_adapter import OpenAIAdapter
from app.transcript import CanonicalTranscript


class SubmitTurnRequest(BaseModel):
    content: str


class AppState:
    def __init__(self) -> None:
        self.config = AppConfig.load()
        self.event_bus = EventBus()
        self.transcript = CanonicalTranscript(
            model_config={
                "claude_provider": "claude",
                "claude_model": self.config.claude.model,
                "openai_provider": "openai",
                "openai_model": self.config.openai.model,
            }
        )
        claude = AnthropicAdapter(
            api_key=self.config.claude.api_key,
            model=self.config.claude.model,
            system_prompt_path=self.config.claude.system_prompt_path,
            timeout_seconds=self.config.claude.timeout_seconds,
        )
        openai = OpenAIAdapter(
            api_key=self.config.openai.api_key,
            model=self.config.openai.model,
            system_prompt_path=self.config.openai.system_prompt_path,
            timeout_seconds=self.config.openai.timeout_seconds,
        )
        self.orchestrator = TurnOrchestrator(
            transcript=self.transcript,
            event_bus=self.event_bus,
            session_dir=self.config.session_dir,
            providers=[claude, openai],
        )

    async def reset(self) -> None:
        self.transcript = CanonicalTranscript(
            model_config={
                "claude_provider": "claude",
                "claude_model": self.config.claude.model,
                "openai_provider": "openai",
                "openai_model": self.config.openai.model,
            }
        )
        self.orchestrator.replace_transcript(self.transcript)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.runtime = AppState()
    yield


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    html = (Path("static/index.html")).read_text(encoding="utf-8")
    return HTMLResponse(html)


@app.get("/api/events")
async def events() -> StreamingResponse:
    runtime = app.state.runtime
    return StreamingResponse(runtime.event_bus.subscribe(), media_type="text/event-stream")


@app.get("/api/session")
async def session_state() -> dict:
    runtime = app.state.runtime
    snapshot = await runtime.transcript.snapshot()
    return snapshot.to_dict()


@app.post("/api/turn")
async def submit_turn(request: SubmitTurnRequest) -> dict:
    runtime = app.state.runtime
    asyncio.create_task(runtime.orchestrator.handle_input(InputEvent(content=request.content)))
    return {"status": "ok", "session_id": runtime.transcript.session_id}


@app.post("/api/reset")
async def reset_session() -> dict:
    runtime = app.state.runtime
    await runtime.reset()
    snapshot = await runtime.transcript.snapshot()
    await runtime.event_bus.publish("session_reset", snapshot.to_dict())
    return {"status": "ok", "session_id": runtime.transcript.session_id}
