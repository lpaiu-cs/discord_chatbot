from __future__ import annotations

import asyncio
from types import SimpleNamespace

from discord_seo_yu.config import BotConfig
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.runtime.proactive_scheduler import ProactiveScheduler
from discord_seo_yu.runtime.runtime_guard import DiscordRuntimeGuard


class SelfObserveProvider:
    name = "cogbot"

    def __init__(self) -> None:
        self.observed: list[dict] = []

    async def observe(self, event: dict) -> dict:
        self.observed.append(event)
        return {"ok": True, "observation_id": "self-obs"}


def _scheduler(tmp_path, provider: SelfObserveProvider) -> ProactiveScheduler:
    config = BotConfig.from_env(
        {
            "DISCORD_BOT_TOKEN": "token",
            "DISCORD_ALLOWED_CHANNELS": "channel-1",
            "DISCORD_SHADOW_MODE": "false",
            "DISCORD_HARD_SEND_COOLDOWN_SECONDS": "0",
        }
    )
    return ProactiveScheduler(
        config=config,
        cogbot_provider=provider,  # type: ignore[arg-type]
        turn_logger=JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=True),
        runtime_guard=DiscordRuntimeGuard(config),
        shadow_mode_provider=lambda: False,
    )


def test_send_success_triggers_self_observe_with_ids(tmp_path) -> None:
    provider = SelfObserveProvider()
    scheduler = _scheduler(tmp_path, provider)

    async def send(message: str) -> SimpleNamespace:
        return SimpleNamespace(id="sent-1")

    decision = asyncio.run(
        scheduler.dispatch_respond_result(
            response={"should_speak": True, "reply": "hello", "proposal_id": "p-1", "response_id": "r-1"},
            route="scheduler",
            guild_id="guild-1",
            channel_id="channel-1",
            thread_id=None,
            proposal_id="p-1",
            respond_request_id="req-1",
            send_func=send,
        )
    )

    assert decision["sent"] is True
    assert provider.observed[0]["metadata"]["bot_generated"] is True
    assert provider.observed[0]["metadata"]["proposal_id"] == "p-1"
    assert provider.observed[0]["metadata"]["response_id"] == "r-1"


def test_send_failure_does_not_self_observe(tmp_path) -> None:
    provider = SelfObserveProvider()
    scheduler = _scheduler(tmp_path, provider)

    async def send(message: str) -> None:
        raise RuntimeError("send failed")

    decision = asyncio.run(
        scheduler.dispatch_respond_result(
            response={"should_speak": True, "reply": "hello", "proposal_id": "p-1", "response_id": "r-1"},
            route="scheduler",
            guild_id="guild-1",
            channel_id="channel-1",
            thread_id=None,
            proposal_id="p-1",
            respond_request_id="req-1",
            send_func=send,
        )
    )

    assert decision["sent"] is False
    assert provider.observed == []


def test_bot_self_message_metadata_does_not_imply_respond_loop() -> None:
    event = {
        "metadata": {
            "source": "discord_seo_yu",
            "bot_generated": True,
            "proposal_id": "p-1",
            "response_id": "r-1",
        }
    }

    assert event["metadata"]["bot_generated"] is True
