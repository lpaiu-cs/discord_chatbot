from __future__ import annotations

import asyncio
from types import SimpleNamespace

from discord_seo_yu.config import BotConfig
from discord_seo_yu.discord.bot import SeoYuDiscordBot
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger


class RecordingCogbotProvider:
    name = "cogbot"

    def __init__(self) -> None:
        self.calls: list[str] = []

    async def health(self) -> dict:
        return {"ok": True}

    async def observe(self, event: dict) -> dict:
        self.calls.append(f"observe:{event['event_type']}")
        return {"ok": True, "observation_id": f"obs-{event['event_id']}"}

    async def respond(self, request: dict) -> dict:
        self.calls.append(f"respond:{request['route']}")
        return {"should_speak": False, "reply": "", "response_id": "r-1"}


def _bot(tmp_path, provider: RecordingCogbotProvider) -> SeoYuDiscordBot:
    config = BotConfig.from_env(
        {
            "DISCORD_BOT_TOKEN": "token",
            "BRAIN_PROVIDER": "cogbot",
            "DISCORD_ALLOWED_CHANNELS": "44",
            "DISCORD_SHADOW_MODE": "true",
        }
    )
    return SeoYuDiscordBot(
        config=config,
        brain_provider=provider,  # type: ignore[arg-type]
        turn_logger=JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=True),
    )


def test_mention_path_observes_before_respond(tmp_path) -> None:
    provider = RecordingCogbotProvider()
    bot = _bot(tmp_path, provider)
    observation = {
        "event_id": "m-1",
        "event_type": "message_create",
        "workspace_id": "33",
        "channel_id": "44",
        "thread_id": None,
        "user": {"id": "user-1", "display_name": "u", "is_bot": False},
        "message": {"content": "<@99> hi"},
    }
    message = SimpleNamespace(channel=SimpleNamespace(send=_noop_send), reply=_noop_reply)

    async def run() -> None:
        obs = await bot.observe_discord_message(observation, route="mention")
        await bot.respond_to_message(
            message=message, observation=observation, observe_result=obs, route="mention", prompt="hi"
        )

    asyncio.run(run())
    assert provider.calls[:2] == ["observe:message_create", "respond:mention"]


def test_dm_path_observes_before_respond(tmp_path) -> None:
    provider = RecordingCogbotProvider()
    bot = _bot(tmp_path, provider)
    observation = {
        "event_id": "dm-1",
        "event_type": "message_create",
        "workspace_id": None,
        "channel_id": "44",
        "thread_id": None,
        "user": {"id": "user-1", "display_name": "u", "is_bot": False},
        "message": {"content": "hi"},
    }
    message = SimpleNamespace(channel=SimpleNamespace(send=_noop_send), reply=_noop_reply)

    async def run() -> None:
        obs = await bot.observe_discord_message(observation, route="dm")
        await bot.respond_to_message(
            message=message, observation=observation, observe_result=obs, route="dm", prompt="hi"
        )

    asyncio.run(run())
    assert provider.calls[:2] == ["observe:message_create", "respond:dm"]


async def _noop_send(message: str) -> None:
    return None


async def _noop_reply(message: str, mention_author: bool = False) -> None:
    return None
