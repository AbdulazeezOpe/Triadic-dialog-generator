# Architecture Note

- Prompt loading: `app/config.py` resolves prompt file paths and each provider adapter reads its prompt file at call time.
- Input/orchestration split: `SubmitTurnRequest` and `InputEvent` represent input acquisition; `TurnOrchestrator` consumes those events and coordinates providers.
- Canonical transcript: `CanonicalTranscript` in `app/transcript.py` is the single source of truth, with `commit_turn` as the only turn commit point.
- Provider adapters: `AnthropicAdapter` and `OpenAIAdapter` implement the shared `ProviderAdapter` interface in `app/providers/base.py`.
- Turn resolution: `TurnOrchestrator.handle_input` gathers both providers in parallel, applies timeout/error normalization, commits results in stable provider order, and persists the session.
