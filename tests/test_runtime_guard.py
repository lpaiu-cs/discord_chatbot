from __future__ import annotations

from discord_seo_yu.config import BotConfig
from discord_seo_yu.runtime.runtime_guard import DiscordRuntimeGuard


def _guard(**overrides: str) -> DiscordRuntimeGuard:
    env = {
        "DISCORD_BOT_TOKEN": "token",
        "DISCORD_ALLOWED_CHANNELS": "allowed",
        "DISCORD_HARD_SEND_COOLDOWN_SECONDS": "30",
        "DISCORD_MAX_BOT_MESSAGES_PER_HOUR": "2",
    }
    env.update(overrides)
    return DiscordRuntimeGuard(BotConfig.from_env(env))


def test_hard_cooldown() -> None:
    guard = _guard()
    guard.record_send(channel_id="allowed", now=100.0)

    decision = guard.check_send(channel_id="allowed", now=110.0)

    assert decision.allowed is False
    assert "hard_cooldown" in decision.reasons


def test_max_messages_per_hour() -> None:
    guard = _guard(DISCORD_HARD_SEND_COOLDOWN_SECONDS="0")
    guard.record_send(channel_id="allowed", now=100.0)
    guard.record_send(channel_id="allowed", now=200.0)

    decision = guard.check_send(channel_id="allowed", now=300.0)

    assert decision.allowed is False
    assert "max_messages_per_hour" in decision.reasons


def test_duplicate_proposal_id_guard() -> None:
    guard = _guard(DISCORD_HARD_SEND_COOLDOWN_SECONDS="0")
    guard.record_send(channel_id="allowed", proposal_id="p-1", now=100.0)

    decision = guard.check_send(channel_id="allowed", proposal_id="p-1", now=200.0)

    assert decision.allowed is False
    assert "duplicate_proposal_id" in decision.reasons


def test_duplicate_discord_message_guard() -> None:
    guard = _guard(DISCORD_HARD_SEND_COOLDOWN_SECONDS="0")
    guard.record_send(channel_id="allowed", discord_message_key="r-1", now=100.0)

    decision = guard.check_send(channel_id="allowed", discord_message_key="r-1", now=200.0)

    assert decision.allowed is False
    assert "duplicate_discord_message" in decision.reasons


def test_allowed_channel_guard() -> None:
    guard = _guard()

    decision = guard.check_send(channel_id="blocked")

    assert decision.allowed is False
    assert "channel_not_allowed" in decision.reasons
