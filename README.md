# Discord SEO-YU Chatbot

This repository is a standalone Discord chatbot runtime and evaluation harness. It is not an adapter layer inside `C:\vs\cogbot`, and the bot runtime does not import cogbot directly.

The bot depends on a small brain provider interface. Backends can be swapped between mock, HTTP, future cogbot, OpenAI, local LLMs, or other providers without changing the Discord transport/runtime layer.

The source package is named `discord_seo_yu` because Python packages cannot contain hyphens.

## Architecture

```text
Discord Gateway / Slash Command
  -> Discord Runtime
  -> Event Mapper
  -> BrainRequest
  -> BrainProvider Interface
       -> MockBrainProvider
       -> HttpBrainProvider
       -> Future CogbotBrainProvider
  -> BrainResponse
  -> ReplyFormatter
  -> Discord Reply
  -> JSONL Eval Logger
```

Core boundaries:

- Discord runtime handles Discord events, slash commands, response chunking, and eval logging.
- Event mapper converts Discord objects into `BrainRequest` only.
- Brain providers implement `health()` and `chat()`.
- Cogbot remains a future optional brain backend, preferably behind an HTTP boundary.

## Setup

Use Python 3.11 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Edit `.env` or set equivalent environment variables before running the bot.

## Discord Developer Portal

Create a Discord application and bot in the Discord Developer Portal.

Required setup:

- Copy the bot token into `DISCORD_BOT_TOKEN`.
- Invite the bot with `bot` and `applications.commands` scopes.
- Keep Message Content Intent disabled for slash-only testing.
- Enable Message Content Intent only when testing mention-based guild messages.

The initial runtime is conservative:

- DM messages can be handled.
- Guild channel message handling only responds to bot mentions.
- Mention handling is active only when `BOT_ENABLE_MESSAGE_CONTENT=true`.
- Slash commands `/ask` and `/status` work without Message Content Intent.

## Environment

```dotenv
DISCORD_BOT_TOKEN=
DISCORD_ALLOWED_GUILDS=
DISCORD_ADMIN_USERS=

BOT_REPLY_MODE=mention_or_dm
BOT_ENABLE_MESSAGE_CONTENT=false
BOT_LOG_DIR=logs
BOT_ENV=dev

BRAIN_PROVIDER=mock
BRAIN_HTTP_URL=http://127.0.0.1:8000
BRAIN_HTTP_TIMEOUT_SECONDS=30

PRIVACY_HASH_SALT=dev-only-change-me
LOG_RAW_INPUT=true
```

Comma-separated values are supported for `DISCORD_ALLOWED_GUILDS` and `DISCORD_ADMIN_USERS`.

## Run With Mock Brain

```powershell
$env:DISCORD_BOT_TOKEN="your-token"
$env:BRAIN_PROVIDER="mock"
python scripts/run_bot.py
```

Then use:

- `/status` to inspect runtime and brain health.
- `/ask prompt:<text>` to run a turn through the mock brain.

## Run With HTTP Brain

Start an external brain server that exposes:

- `GET /health`
- `POST /chat`

Then run:

```powershell
$env:DISCORD_BOT_TOKEN="your-token"
$env:BRAIN_PROVIDER="http"
$env:BRAIN_HTTP_URL="http://127.0.0.1:8000"
python scripts/run_bot.py
```

Expected `/chat` response:

```json
{
  "reply": "text to send back to Discord",
  "debug": {},
  "raw": null
}
```

If the HTTP backend times out, disconnects, or returns an incomplete response, the Discord process stays alive and returns a safe fallback message.

## Eval Logs

Turns are written to:

```text
{BOT_LOG_DIR}/turns.jsonl
```

Each line includes route metadata, hashed user id, input text when allowed, summarized brain request/response, latency, and error state.

Privacy rules:

- Raw Discord user ids are not logged.
- User ids are hashed with `PRIVACY_HASH_SALT`.
- `LOG_RAW_INPUT=false` prevents raw prompt text from being stored.
- Tokens, secrets, authorization headers, and attachment bodies are not logged.
- Attachment logging stores metadata only.

## Future Cogbot Integration

Cogbot should be treated as one replaceable brain backend. The recommended next phase is to expose cogbot as a separate HTTP service and connect it through `HttpBrainProvider`.

Do not add direct cogbot imports to the core Discord runtime. If a dedicated `CogbotBrainProvider` is needed later, keep it in an optional adapter package or plugin entrypoint so the Discord bot remains usable with non-cogbot backends.
