from __future__ import annotations

import json
from pathlib import Path

from app.models import SessionTranscript


def persist_session(transcript: SessionTranscript, directory: Path) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    base_name = f"{transcript.created_at.replace(':', '-').replace('+00:00', 'Z')}_{transcript.session_id}"
    markdown_path = directory / f"{base_name}.md"
    json_path = directory / f"{base_name}.json"

    markdown_path.write_text(_to_markdown(transcript), encoding="utf-8")
    json_path.write_text(json.dumps(transcript.to_dict(), indent=2), encoding="utf-8")
    return markdown_path, json_path


def _to_markdown(transcript: SessionTranscript) -> str:
    lines = [
        f"# Session {transcript.session_id}",
        "",
        f"- Created at: {transcript.created_at}",
        f"- Claude model: {transcript.model_config.get('claude_model', '')}",
        f"- OpenAI model: {transcript.model_config.get('openai_model', '')}",
        "",
    ]

    for turn in transcript.turns:
        lines.append(
            f"## Turn {turn.turn_order} | {turn.speaker} | status={turn.status}"
        )
        lines.append(f"- Timestamp: {turn.timestamp}")
        lines.append(f"- Provider: {turn.provider or 'n/a'}")
        lines.append(f"- Model: {turn.model or 'n/a'}")
        if turn.error:
            lines.append(f"- Error: `{json.dumps(turn.error)}`")
        lines.append("")
        lines.append(turn.content or "_No content_")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
