# Full Mode Runbook

This runbook is for a real Discord research channel test. Codex must not run the live Discord send test.

## Boundary

`discord_seo_yu` does not import cogbot. It calls cogbot over HTTP:

- `GET /health`
- `POST /observe`
- `POST /ambient/propose`
- `POST /respond`

Cogbot is the social brain. It owns social context, ambient judgment, speech act policy, memory policy, and final `should_speak`.

`discord_seo_yu` is the Discord shell. It owns allowed channel checks, scheduler ticks, Discord sending, hard runtime guard, self-observe after successful sends, and local eval logs.

## Full Mode Configuration

Cogbot server side:

```dotenv
COGBOT_AMBIENT_MODE=full
```

Discord shell side:

```dotenv
BRAIN_PROVIDER=cogbot
COGBOT_EXPECTED_AMBIENT_MODE=full
COGBOT_BRAIN_URL=http://127.0.0.1:8000
COGBOT_OBSERVE_ENABLED=true
COGBOT_PROACTIVE_ENABLED=true
BOT_ENABLE_MESSAGE_CONTENT=true
DISCORD_SHADOW_MODE=false
DISCORD_ALLOWED_CHANNELS_REQUIRE_SINGLE=true
DISCORD_ALLOWED_CHANNELS=<one research channel id>
```

If Message Content Intent is unavailable, `/observe` can still run, but social context quality may be lower because guild message content can be limited.

## Preflight

Run without connecting to Discord:

```powershell
python scripts/preflight_full_mode.py --no-discord
```

The preflight checks:

- provider is `cogbot`
- cogbot URL is configured
- `/health` responds and is ok
- expected ambient mode is `full`
- `DISCORD_SHADOW_MODE=false` is explicitly set
- observe/proactive/message-content are enabled
- allowed channel is configured
- cooldown, hourly cap, proactive interval are positive
- `LOG_RAW_INPUT` is explicit

If cogbot `/health` does not expose ambient mode, preflight reports a warning. Set `COGBOT_REQUIRE_AMBIENT_MODE_MATCH=true` to make that warning fatal.

## Smoke Contract

Run without Discord:

```powershell
python scripts/smoke_cogbot_contract.py --url $env:COGBOT_BRAIN_URL
```

This checks `/health`, `/observe`, `/ambient/propose`, and optionally `/respond`. `should_speak=false` is a successful silent result.

## Actual Discord Test Procedure

1. Start cogbot with `COGBOT_AMBIENT_MODE=full`.
2. Configure `discord_seo_yu` from `.env.full.example`.
3. Set `DISCORD_ALLOWED_CHANNELS` to exactly one research channel.
4. Run `python scripts/preflight_full_mode.py --no-discord`.
5. Start the bot with `python scripts/run_bot.py`.
6. In Discord, run `/status` and confirm provider, health, ambient mode, full mode, and shadow mode false.
7. Run `/ask` to test explicit observe-before-respond.
8. Type normal conversation in the research channel; this should call `/observe` only.
9. Run `/proactive_tick` to force `/ambient/propose -> /respond -> send decision`.
10. Wait for the scheduler interval and confirm proactive behavior.
11. Inspect `logs/discord_events.jsonl`.
12. Inspect `logs/cogbot_calls.jsonl`.
13. Inspect `logs/send_decisions.jsonl`.
14. Compare cogbot eval logs with `proposal_id`, `response_id`, and sent Discord message ids.

## Contamination Checklist

- `BRAIN_PROVIDER=cogbot`; no mock provider fallback.
- No `import cogbot` or `from cogbot` in `src/discord_seo_yu`.
- All mention, DM, and `/ask` inputs are observed before `/respond`.
- Normal guild messages are observe-only; proactive response only comes from scheduler ticks.
- `should_speak=false` is normal silence.
- Runtime guard blocks are logged as `runtime_blocked`, not as cogbot silence.
- Cogbot suppressions are logged as `cogbot_suppressed`.
- Send failures are `sent=false` with an error.
- Send success triggers bot self-observe with `bot_generated=true`, `proposal_id`, and `response_id`.
- Bot self-message events do not trigger explicit respond loops.

## Residual Risk

If cogbot updates internal `last_bot_intervention` at `/respond` time, a later Discord send failure can leave cogbot state ahead of real Discord state. `discord_seo_yu` mitigates this by logging send failures and only sending self-observe after send success, but a dedicated cogbot `/interaction/ack` endpoint would be cleaner.
