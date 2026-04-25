# Triadic Dialog Generator

Triadic Dialog Generator is a local, single-user web tool for running one conversation across two LLM providers at the same time: Anthropic Claude and OpenAI GPT.

The point of the tool is not to open two unrelated chats in parallel. Its purpose is to create a shared conversation space where both providers see the same running transcript, including:

- the user's prior turns
- Claude's prior turns
- OpenAI's prior turns

That shared context makes the tool useful for comparison, critique, and revision workflows. You can ask an initial question, see both providers answer side by side, then ask one provider to critique the other's earlier response, and then ask the first provider to revise in light of that critique. Because the transcript is shared, you do not need to manually copy earlier answers back into the prompt.

This repository implements the Phase 1 shape of that idea as a lightweight localhost app:

- Python backend with FastAPI
- minimal HTML/CSS/vanilla JavaScript frontend
- streaming responses into separate provider panes
- canonical in-memory transcript for the session
- Markdown and JSON transcript persistence to disk
- external prompt files for each provider

The app is intentionally narrow in scope. It is a working instrument for structured cross-provider dialogue during active problem-solving, not a general-purpose chat platform, team product, or hosted service.

## What The Tool Does

At a high level, each submitted turn follows this flow:

1. The user submits one prompt.
2. The app records that user turn in a canonical transcript object.
3. The full transcript so far is rendered and sent to both providers in parallel.
4. Each provider streams its response independently into its own pane.
5. When both providers either complete, error, or time out, the turn resolves in a stable order.
6. The updated session is written to disk as both Markdown and JSON.

This means the UI is only a view over a deeper shared conversation model. The transcript is the source of truth, and both the providers and the persisted files derive from it.

## Core Behavior

- One shared input box drives both providers.
- Claude and OpenAI stream in parallel into separate panes.
- The transcript is shared, so each provider can reference the other's earlier content.
- Responses are committed in deterministic order even if one provider finishes earlier.
- A provider failure does not prevent the other provider from completing.
- Each session is persisted in both human-readable and machine-readable formats.

## Typical Use Case

A typical session looks like this:

1. Ask both providers a technical or architectural question.
2. Compare the first-pass answers side by side.
3. Ask one provider to critique the other by name.
4. Ask the other provider to revise its earlier answer in light of that critique.
5. Preserve the full exchange as a transcript for later review.

This is especially useful when you want disagreement to be explicit and traceable rather than hidden inside a single assistant's internal reasoning.

## Project Scope

This repository is built around a deliberately limited scope:

- localhost only
- one user
- one session per running app instance unless manually reset
- no login or authentication layer
- no database
- no session browser or resume system
- no cloud deployment assumptions

That narrow scope keeps the architecture focused on transcript quality, provider orchestration, and persistence.

## Requirements

- Python 3.11+
- Anthropic API key
- OpenAI API key

## Setup

1. Create and activate a virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Copy `config.toml.example` to `config.toml` and fill in API keys and model names, or provide equivalent environment variables.
4. Edit the prompt files in `prompts/claude_system.txt` and `prompts/openai_system.txt` as needed.

## Run

Start the app with:

```bash
uvicorn app.main:app --reload
```

Then open `http://127.0.0.1:8000`.

The main app UI is at:

- `http://127.0.0.1:8000/`

FastAPI's interactive backend docs are available separately at:

- `http://127.0.0.1:8000/docs`

## Required Provider Configuration

Both providers require:

- an API key
- a model name

If either value is missing for a provider, that provider will resolve with a structured `configuration_error` turn instead of failing with an opaque SDK exception.

## Configuration

- `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`
- `ANTHROPIC_MODEL`, `OPENAI_MODEL`
- `ANTHROPIC_TIMEOUT_SECONDS`, `OPENAI_TIMEOUT_SECONDS`
- `TRIAD_SESSION_DIR`

`config.toml` may also define the same settings:

- persistence directory
- provider API keys
- provider model names
- provider timeout values
- external prompt file paths

Timeout defaults clamp to a minimum of 120 seconds.

Typical model examples:

- Anthropic: `claude-sonnet-4-5`
- OpenAI: `gpt-4o`

## User Interface

The UI is intentionally simple:

- a single prompt composer
- one output pane for Claude
- one output pane for OpenAI
- a transcript log for the current session
- a reset action to begin a new session in the current app run

The frontend is deliberately minimal so the important behavior stays centered on shared context and streaming, not interface complexity.

## Interface Preview

Add a screenshot at `docs/interface.png` and GitHub will render it here:

![Triadic Dialog Generator interface](docs/interface.png)

## Persistence

Each session writes matching Markdown and JSON files to the configured session directory. The default directory is `~/Archeogen/triad_sessions/`.

The persisted Markdown file is meant for direct reading by a person. The persisted JSON file is meant for later machine ingestion or downstream tooling.

Sessions are not automatically resumed on the next application start. A new app invocation begins a new session unless you continue the current one before closing the process.

## JSON Schema

Each JSON transcript contains:

- `session_id`: unique string
- `created_at`: ISO 8601 timestamp
- `model_config`: object containing provider/model configuration used for the session
- `turns`: array of turn objects

Each turn object contains:

- `speaker`: `user`, `claude`, or `openai`
- `timestamp`: ISO 8601 timestamp
- `turn_order`: monotonic integer
- `provider`: provider identifier or `null` for user turns
- `model`: configured model name or `null` for user turns
- `status`: `completed`, `error`, or `timeout`
- `content`: textual content for the turn
- `error`: structured error object or `null`

The `error` object contains:

- `code`
- `message`
- `retryable`
- `details`

## Repository Structure

- `app/main.py`: FastAPI entrypoint and HTTP routes
- `app/orchestrator.py`: turn orchestration, parallel provider execution, deterministic resolution
- `app/transcript.py`: canonical transcript object and single turn-commit point
- `app/providers/`: provider adapters and shared provider interface
- `app/persistence.py`: Markdown and JSON transcript writing
- `prompts/`: external system prompt files
- `static/`: HTML, CSS, and browser-side JavaScript
- `tests/`: automated checks for orchestration and transcript behavior
- `examples/`: example transcript artifacts
- `docs/`: README images and supporting documentation assets

## Design Principles

This codebase is organized around a few non-negotiable principles:

- Shared transcript first: the transcript is the source of truth for provider calls, UI rendering, and persistence.
- Provider abstraction: orchestration talks to providers through adapters rather than provider-specific code paths.
- Prompt externalization: system prompts live in editable text files, not hardcoded Python strings.
- Deterministic turn resolution: final committed provider turns always land in a predictable order.
- Failure isolation: one provider can fail without collapsing the session.

## Acceptance Walkthrough

Use this sequence to validate the Phase 1 contract requirements:

1. Start the app from a clean shell with `uvicorn app.main:app --reload`.
2. Open `http://127.0.0.1:8000/`.
3. Submit an initial question and confirm both panes stream independently.
4. Ask OpenAI to critique Claude's previous answer.
5. Ask Claude to revise its answer in light of OpenAI's critique.
6. Confirm the critique/revise turns reference prior assistant content without manual copy-paste.
7. Temporarily invalidate one provider configuration and submit another prompt.
8. Confirm the working provider still completes, the failing provider records a structured error, and the app remains usable.
9. Confirm the session directory contains matching Markdown and JSON files.
10. Copy one real Markdown transcript and one real JSON transcript into `examples/` as delivery artifacts.

## Automated Tests

Run:

```bash
python -m unittest discover -s tests -v
```

The automated suite verifies:

- deterministic transcript order under parallel completion
- timeout resolution without blocking the working provider
- clean structured errors for missing provider configuration
- labeled shared-transcript rendering for cross-provider critique and revision

## Limitations

This is still a lightweight local tool, so a few constraints are intentional:

- It does not do sequential provider-to-provider exchange within a single user turn.
- It does not keep long-term memory across separate app invocations beyond saved transcript files.
- It does not include search, analytics, dashboards, or cost tracking.
- It assumes provider API access is handled through configuration, not an embedded credential flow.

## Troubleshooting

- If a provider shows `configuration_error`, set both its API key and model name.
- If one provider responds and the other fails, inspect the transcript JSON to confirm the error entry shape.
- If no transcript files are written, set `TRIAD_SESSION_DIR` or `session_dir` to a writable path.
- If you see the FastAPI docs page instead of the app, open `http://127.0.0.1:8000/` instead of `/docs`.

## Architecture Notes

- External system prompts load from `prompts/*.txt` via `app/config.py` and the provider adapters.
- Input acquisition is the FastAPI request model in `app/main.py`; orchestration lives in `app/orchestrator.py`.
- The canonical transcript object is `app/transcript.py`, and `commit_turn` is the single commit point.
- Provider adapters live in `app/providers/`.
- Deterministic turn resolution happens in `TurnOrchestrator.handle_input`.
