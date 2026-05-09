# Cogbot Integration Plan

Cogbot is treated as an independent brain backend, not as code owned by this Discord bot runtime.

## Supported Future Connection Models

1. Run cogbot as a separate HTTP server and connect through `HttpBrainProvider`.
2. Implement `CogbotBrainProvider` as a separate optional dependency.
3. Register providers through a plugin entrypoint so the core bot can discover optional backends.

## Recommended Model

Use an HTTP boundary first.

Reasons:

- Reduces repository coupling.
- Separates Discord bot lifecycle from brain lifecycle.
- Allows the same Discord runtime to compare cogbot with mock, OpenAI, local LLM, or other backends.
- Keeps the bot useful as an eval environment even when cogbot is unavailable.

## Non-Goals For This Phase

- No direct import from `C:\vs\cogbot`.
- No cogbot package dependency.
- No cogbot-specific memory, retrieval, or persona policy in the Discord runtime.
- No `CogbotBrainProvider` implementation until cogbot's brain API is stable.
