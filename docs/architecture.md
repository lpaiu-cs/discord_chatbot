# Architecture

`discord_seo_yu` is the Discord shell for a separate cogbot social brain.

```text
Discord Gateway
  -> discord_seo_yu event mapper
  -> POST /observe
  -> scheduler tick
  -> POST /ambient/propose
  -> optional POST /respond
  -> if should_speak=true, send candidate
  -> Discord runtime guard
  -> ReplyFormatter
  -> Discord Reply, unless shadow mode is enabled
  -> JSONL eval logs
```

## Responsibilities

`discord_seo_yu` owns:

- Discord gateway events and slash commands.
- Allowed guild/channel checks.
- Message-to-observation mapping.
- Scheduler ticks for proactive proposals.
- Discord send cooldown, per-hour cap, duplicate proposal/message guards.
- Shadow mode.
- Local JSONL eval logs.

Cogbot owns:

- Social context construction.
- Ambient judgment.
- Speech act selection.
- Final `should_speak` decision.

## HTTP Boundary

The Discord shell calls cogbot through JSON over HTTP:

- `GET /health`
- `POST /observe`
- `POST /ambient/propose`
- `POST /respond`

No cogbot Python package is imported by the Discord shell.

## Logging

The logger writes:

- `discord_events.jsonl`
- `cogbot_calls.jsonl`
- `send_decisions.jsonl`

Raw user ids are not stored. Message content is omitted when `LOG_RAW_INPUT=false`.

## Full Mode Notes

In full mode, `COGBOT_AMBIENT_MODE=full` is expected on the cogbot server and `DISCORD_SHADOW_MODE=false` is expected in `discord_seo_yu`.

The shell records `cogbot_suppressed` separately from `runtime_blocked` so social silence is not confused with local Discord safety blocking.

After a successful Discord send, the shell sends a bot-generated self-observation with `proposal_id` and `response_id` when available. If the Discord send fails, self-observe is not sent and the send decision is logged with `sent=false`.
