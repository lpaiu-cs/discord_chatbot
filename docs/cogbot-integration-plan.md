# Cogbot Integration Plan

Cogbot integration is now through the HTTP social brain boundary.

## Current Boundary

`discord_seo_yu` calls:

- `GET /health`
- `POST /observe`
- `POST /ambient/propose`
- `POST /respond`

The Discord shell does not import cogbot and does not implement deep social reasoning.

## Expected Cogbot Responsibilities

Cogbot should:

- Accept Discord observation events from `/observe`.
- Build and maintain social context internally.
- Return proactive intervention proposals from `/ambient/propose`.
- Return `/respond` results with `should_speak` and `reply`.
- Treat `should_speak=false` as normal silence.

## Recommended Runtime

Run cogbot as a separate HTTP server.

Reasons:

- Keeps repository coupling low.
- Separates Discord bot lifecycle from brain lifecycle.
- Allows the same Discord shell to evaluate future backends.
- Makes shadow-mode evaluation possible before live Discord sends.

## Future Optional Extensions

- Optional provider plugin discovery.
- A dedicated optional `CogbotBrainProvider` package if cogbot exposes a stable Python API.
- Structured schema validation once cogbot's JSON contract stabilizes.
- A dedicated `/interaction/ack` or send-result endpoint so cogbot can update final intervention state after Discord send success instead of relying on self-observe.
