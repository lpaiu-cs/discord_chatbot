# Discord SEO-YU Chatbot

`discord_chatbot` is a standalone Discord shell and local eval harness for a pluggable social brain. The Python package is `src/discord_seo_yu`.

This repository is not a cogbot adapter inside `C:\vs\cogbot`. Cogbot runs as a separate process or server and is reached through HTTP JSON contracts. The Discord shell owns Discord permissions, allowed channel checks, scheduler ticks, message sending, final hard rate limits, and local eval logs. Cogbot owns social context construction, ambient judgment, speech act selection, and final `should_speak` decisions.

## Architecture

```text
Discord Gateway
  -> discord_seo_yu event mapper
  -> POST /observe
  -> scheduler tick
  -> POST /ambient/propose
  -> optional POST /respond
  -> if should_speak=true, Discord runtime guard
  -> if shadow mode is false, send Discord message
  -> local eval log
```

The core runtime never imports cogbot Python packages. It only calls:

- `GET /health`
- `POST /observe`
- `POST /ambient/propose`
- `POST /respond`

Legacy `mock` and generic `http` brain providers remain for narrow runtime tests, but the social brain path uses `CogbotProvider`.

## Setup

Use Python 3.11 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

## Discord Developer Portal

Create a Discord application and bot.

Required setup:

- Add the bot token to `DISCORD_BOT_TOKEN`.
- Invite the bot with `bot` and `applications.commands` scopes.
- Enable Message Content Intent for broad observe testing.
- Keep `DISCORD_SHADOW_MODE=true` until observe/propose/respond logs look correct.

## Environment

```dotenv
DISCORD_BOT_TOKEN=
DISCORD_ALLOWED_GUILDS=
DISCORD_ALLOWED_CHANNELS=
DISCORD_ADMIN_USERS=

BOT_ENABLE_MESSAGE_CONTENT=true
BOT_REPLY_MODE=social_brain
BOT_LOG_DIR=logs
BOT_ENV=dev

COGBOT_BRAIN_URL=http://127.0.0.1:8000
COGBOT_HEALTH_TIMEOUT_SECONDS=5
COGBOT_OBSERVE_TIMEOUT_SECONDS=10
COGBOT_PROPOSE_TIMEOUT_SECONDS=10
COGBOT_RESPOND_TIMEOUT_SECONDS=45

COGBOT_OBSERVE_ENABLED=true
COGBOT_PROACTIVE_ENABLED=true
COGBOT_PROPOSE_INTERVAL_SECONDS=45
COGBOT_OBSERVE_SELF_MESSAGES=false

DISCORD_HARD_SEND_COOLDOWN_SECONDS=30
DISCORD_MAX_BOT_MESSAGES_PER_HOUR=8
DISCORD_SHADOW_MODE=true

LOG_RAW_INPUT=true
PRIVACY_HASH_SALT=dev-only-change-me
```

`DISCORD_ALLOWED_GUILDS`, `DISCORD_ALLOWED_CHANNELS`, and `DISCORD_ADMIN_USERS` are comma-separated.

## Run

Start cogbot's social brain HTTP server first, then:

```powershell
$env:DISCORD_BOT_TOKEN="your-token"
$env:DISCORD_ALLOWED_CHANNELS="123456789012345678"
$env:COGBOT_BRAIN_URL="http://127.0.0.1:8000"
$env:DISCORD_SHADOW_MODE="true"
python scripts/run_bot.py
```

With shadow mode enabled, the bot calls cogbot and writes logs but does not send social responses to Discord channels.

## Slash Commands

- `/status`: Discord bot state, cogbot health, cogbot URL, observe/proactive flags, shadow mode, allowed channels, hard cooldown, max messages per hour.
- `/shadow_mode enabled`: admin only. Turns social response sending on or off.
- `/proactive_status`: scheduler state.
- `/proactive_tick`: admin only. Runs one `/ambient/propose -> /respond` tick for the current channel.
- `/last_decision`: last propose/respond/send decision for the current channel.
- `/ask prompt`: explicit `/respond` request. If cogbot returns `should_speak=false`, the command replies with a short ephemeral `no response`.

## Local Eval Logs

Files are written under `{BOT_LOG_DIR}`:

- `discord_events.jsonl`
- `cogbot_calls.jsonl`
- `send_decisions.jsonl`
- `turns.jsonl` for legacy provider turns

Privacy rules:

- Raw Discord user ids are hashed with `PRIVACY_HASH_SALT`.
- `LOG_RAW_INPUT=false` prevents message content previews from being stored.
- Discord token, Authorization headers, API keys, secrets, and passwords are redacted by key.
- Attachment bodies are never read. Only filename, content type, size, and URL presence are logged.

## Runtime Guard

Cogbot decides social timing through `should_speak`. After that decision, `discord_seo_yu` applies final Discord operational guards:

- `DISCORD_HARD_SEND_COOLDOWN_SECONDS`
- `DISCORD_MAX_BOT_MESSAGES_PER_HOUR`
- duplicate `proposal_id` guard
- duplicate response/message key guard
- allowed channel recheck

These guards do not replace cogbot social judgment. They only prevent Discord operating accidents.

## Cogbot Contract

Expected successful `/respond` shape:

```json
{
  "should_speak": true,
  "reply": "message to send",
  "response_id": "optional-response-id",
  "proposal_id": "optional-proposal-id"
}
```

`should_speak=false` is normal silence, not an error. Empty replies are not sent.

## Verification

```powershell
python -m compileall src scripts tests
python -m pytest tests -q
git diff --check
```

For live proactive research-channel preparation, use [.env.full.example](</C:/vs/macro/discord_chatbot/.env.full.example>) and [docs/full-mode-runbook.md](</C:/vs/macro/discord_chatbot/docs/full-mode-runbook.md>). `COGBOT_AMBIENT_MODE=full` is a cogbot server-side setting; `DISCORD_SHADOW_MODE=false` is the Discord shell setting.
