from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


DEFAULT_SESSION_DIR = Path.home() / "Archeogen" / "triad_sessions"
DEFAULT_CONFIG_PATH = Path("config.toml")


@dataclass(slots=True)
class ProviderSettings:
    api_key: str
    model: str
    system_prompt_path: Path
    timeout_seconds: int = 120


@dataclass(slots=True)
class AppConfig:
    session_dir: Path
    claude: ProviderSettings
    openai: ProviderSettings

    @classmethod
    def load(cls, path: Path | None = None) -> "AppConfig":
        config_path = path or DEFAULT_CONFIG_PATH
        file_data = {}
        if config_path.exists():
            file_data = tomllib.loads(config_path.read_text(encoding="utf-8"))

        session_dir = Path(
            os.getenv("TRIAD_SESSION_DIR")
            or file_data.get("app", {}).get("session_dir")
            or DEFAULT_SESSION_DIR
        ).expanduser()

        return cls(
            session_dir=session_dir,
            claude=_load_provider_settings(
                provider_id="claude",
                env_prefix="ANTHROPIC",
                file_data=file_data.get("providers", {}).get("claude", {}),
                default_prompt_path=Path("prompts/claude_system.txt"),
            ),
            openai=_load_provider_settings(
                provider_id="openai",
                env_prefix="OPENAI",
                file_data=file_data.get("providers", {}).get("openai", {}),
                default_prompt_path=Path("prompts/openai_system.txt"),
            ),
        )


def _load_provider_settings(
    provider_id: str,
    env_prefix: str,
    file_data: dict,
    default_prompt_path: Path,
) -> ProviderSettings:
    api_key = os.getenv(f"{env_prefix}_API_KEY") or file_data.get("api_key", "")
    model = os.getenv(f"{env_prefix}_MODEL") or file_data.get("model", "")
    timeout_value = (
        os.getenv(f"{env_prefix}_TIMEOUT_SECONDS")
        or file_data.get("timeout_seconds")
        or 120
    )
    prompt_path = Path(file_data.get("system_prompt_path", default_prompt_path)).expanduser()
    if not prompt_path.is_absolute():
        prompt_path = Path.cwd() / prompt_path

    return ProviderSettings(
        api_key=api_key,
        model=model,
        system_prompt_path=prompt_path,
        timeout_seconds=max(int(timeout_value), 120),
    )
