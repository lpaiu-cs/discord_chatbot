from __future__ import annotations

import json

from discord_seo_yu.config import BotConfig
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.runtime.runtime_guard import DiscordRuntimeGuard


def _config(**overrides: str) -> BotConfig:
    env = {
        "DISCORD_BOT_TOKEN": "token",
        "DISCORD_ALLOWED_CHANNELS": "allowed",
        "DISCORD_HARD_SEND_COOLDOWN_SECONDS": "30",
        "DISCORD_MAX_BOT_MESSAGES_PER_HOUR": "1",
    }
    env.update(overrides)
    return BotConfig.from_env(env)


def test_hard_cooldown_blocks_send() -> None:
    guard = DiscordRuntimeGuard(_config())
    guard.record_send(channel_id="allowed", now=100)

    assert "hard_cooldown" in guard.check_send(channel_id="allowed", now=110).reasons


def test_hourly_cap_blocks_send() -> None:
    guard = DiscordRuntimeGuard(_config(DISCORD_HARD_SEND_COOLDOWN_SECONDS="0"))
    guard.record_send(channel_id="allowed", now=100)

    assert "max_messages_per_hour" in guard.check_send(channel_id="allowed", now=200).reasons


def test_duplicate_proposal_and_response_block_send() -> None:
    guard = DiscordRuntimeGuard(_config(DISCORD_HARD_SEND_COOLDOWN_SECONDS="0"))
    guard.record_send(channel_id="allowed", proposal_id="p-1", response_id="r-1", now=100)
    decision = guard.check_send(channel_id="allowed", proposal_id="p-1", response_id="r-1", now=200)

    assert "duplicate_proposal_id" in decision.reasons
    assert "duplicate_response_id" in decision.reasons


def test_allowed_channel_guard_blocks_send() -> None:
    guard = DiscordRuntimeGuard(_config())

    assert "channel_not_allowed" in guard.check_send(channel_id="blocked").reasons


def test_runtime_blocked_and_cogbot_suppressed_logged_separately(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=False)

    logger.log_send_decision(
        route="scheduler",
        guild_id="g",
        channel_id="allowed",
        thread_id=None,
        shadow_mode=False,
        would_send=False,
        sent=False,
        blocked_by_runtime_guard=True,
        full_mode=True,
        provider="cogbot",
        cogbot_ambient_mode="full",
        cogbot_suppressed=False,
        runtime_blocked=True,
    )
    item = json.loads((tmp_path / "send_decisions.jsonl").read_text(encoding="utf-8"))

    assert item["cogbot_suppressed"] is False
    assert item["runtime_blocked"] is True
