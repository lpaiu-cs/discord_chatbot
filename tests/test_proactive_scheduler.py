from __future__ import annotations

import asyncio
from types import SimpleNamespace

from discord_seo_yu.config import BotConfig
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.runtime.proactive_scheduler import ProactiveScheduler
from discord_seo_yu.runtime.runtime_guard import DiscordRuntimeGuard


class FakeCogbotProvider:
    def __init__(self, propose_result: dict, respond_result: dict | None = None) -> None:
        self.propose_result = propose_result
        self.respond_result = respond_result or {"should_speak": False, "reply": ""}
        self.propose_calls = 0
        self.respond_calls = 0

    async def propose(self, scope: dict) -> dict:
        self.propose_calls += 1
        return self.propose_result

    async def respond(self, request: dict) -> dict:
        self.respond_calls += 1
        return self.respond_result


def _scheduler(tmp_path, provider: FakeCogbotProvider, *, shadow: bool = True) -> ProactiveScheduler:
    config = BotConfig.from_env(
        {
            "DISCORD_BOT_TOKEN": "token",
            "DISCORD_ALLOWED_CHANNELS": "channel-1",
            "DISCORD_SHADOW_MODE": "true" if shadow else "false",
            "DISCORD_HARD_SEND_COOLDOWN_SECONDS": "0",
        }
    )
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=True)
    return ProactiveScheduler(
        config=config,
        cogbot_provider=provider,  # type: ignore[arg-type]
        turn_logger=logger,
        runtime_guard=DiscordRuntimeGuard(config),
        shadow_mode_provider=lambda: shadow,
    )


def test_propose_interval_tick(tmp_path) -> None:
    provider = FakeCogbotProvider({"proposal": None, "action": "suppress"})
    scheduler = _scheduler(tmp_path, provider)
    channel = SimpleNamespace(id="channel-1", guild=SimpleNamespace(id="guild-1"))

    asyncio.run(scheduler.tick_channel(channel, route="manual_tick"))

    assert provider.propose_calls == 1


def test_no_proposal_does_not_call_respond(tmp_path) -> None:
    provider = FakeCogbotProvider({"proposal": None, "action": "suppress"})
    scheduler = _scheduler(tmp_path, provider)
    channel = SimpleNamespace(id="channel-1", guild=SimpleNamespace(id="guild-1"))

    decision = asyncio.run(scheduler.tick_channel(channel, route="manual_tick"))

    assert provider.respond_calls == 0
    assert decision["sent"] is False


def test_proposal_calls_respond(tmp_path) -> None:
    provider = FakeCogbotProvider(
        {"proposal": {"proposal_id": "p-1", "action": "respond"}},
        {"should_speak": False, "reply": "", "response_id": "r-1"},
    )
    scheduler = _scheduler(tmp_path, provider)
    channel = SimpleNamespace(id="channel-1", guild=SimpleNamespace(id="guild-1"))

    asyncio.run(scheduler.tick_channel(channel, route="manual_tick"))

    assert provider.respond_calls == 1


def test_should_speak_false_does_not_send(tmp_path) -> None:
    provider = FakeCogbotProvider(
        {"proposal": {"proposal_id": "p-1", "action": "respond"}},
        {"should_speak": False, "reply": "ignored", "response_id": "r-1"},
    )
    scheduler = _scheduler(tmp_path, provider, shadow=False)
    sent: list[str] = []
    channel = SimpleNamespace(id="channel-1", guild=SimpleNamespace(id="guild-1"))

    decision = asyncio.run(
        scheduler.tick_channel(channel, route="manual_tick", send_func=_send_to(sent))
    )

    assert sent == []
    assert decision["sent"] is False


def test_shadow_mode_records_would_send_without_actual_send(tmp_path) -> None:
    provider = FakeCogbotProvider(
        {"proposal": {"proposal_id": "p-1", "action": "respond"}},
        {"should_speak": True, "reply": "hello", "response_id": "r-1"},
    )
    scheduler = _scheduler(tmp_path, provider, shadow=True)
    sent: list[str] = []
    channel = SimpleNamespace(id="channel-1", guild=SimpleNamespace(id="guild-1"))

    decision = asyncio.run(
        scheduler.tick_channel(channel, route="manual_tick", send_func=_send_to(sent))
    )

    assert decision["would_send"] is True
    assert decision["sent"] is False
    assert sent == []


def _send_to(target: list[str]):
    async def send(message: str) -> None:
        target.append(message)

    return send
