from __future__ import annotations

from discord_seo_yu.config import BotConfig, validate_full_mode_config


def _full_env(**overrides: str) -> dict[str, str]:
    env = {
        "DISCORD_BOT_TOKEN": "token",
        "DISCORD_ALLOWED_CHANNELS": "research-channel",
        "DISCORD_ALLOWED_CHANNELS_REQUIRE_SINGLE": "true",
        "BOT_ENABLE_MESSAGE_CONTENT": "true",
        "BOT_REPLY_MODE": "social_brain",
        "BRAIN_PROVIDER": "cogbot",
        "COGBOT_EXPECTED_AMBIENT_MODE": "full",
        "COGBOT_OBSERVE_ENABLED": "true",
        "COGBOT_PROACTIVE_ENABLED": "true",
        "COGBOT_PROPOSE_INTERVAL_SECONDS": "45",
        "DISCORD_SHADOW_MODE": "false",
        "DISCORD_HARD_SEND_COOLDOWN_SECONDS": "30",
        "DISCORD_MAX_BOT_MESSAGES_PER_HOUR": "8",
        "LOG_RAW_INPUT": "true",
    }
    env.update(overrides)
    return env


def test_discord_shadow_mode_false_parsing() -> None:
    config = BotConfig.from_env(_full_env())

    assert config.discord_shadow_mode is False
    assert config.discord_shadow_mode_explicit is True
    assert validate_full_mode_config(config) == []


def test_expected_ambient_mode_full() -> None:
    config = BotConfig.from_env(_full_env())

    assert config.cogbot_expected_ambient_mode == "full"
    assert config.full_mode_requested is True


def test_allowed_channel_required_for_full_mode() -> None:
    config = BotConfig.from_env(_full_env(DISCORD_ALLOWED_CHANNELS=""))

    errors = validate_full_mode_config(config)

    assert any("DISCORD_ALLOWED_CHANNELS" in error for error in errors)


def test_single_allowed_channel_required_when_flag_enabled() -> None:
    config = BotConfig.from_env(_full_env(DISCORD_ALLOWED_CHANNELS="one,two"))

    errors = validate_full_mode_config(config)

    assert any("exactly one" in error for error in errors)


def test_hard_cooldown_and_hourly_cap_required() -> None:
    config = BotConfig.from_env(
        _full_env(DISCORD_HARD_SEND_COOLDOWN_SECONDS="0", DISCORD_MAX_BOT_MESSAGES_PER_HOUR="0")
    )

    errors = validate_full_mode_config(config)

    assert any("COOLDOWN" in error for error in errors)
    assert any("MAX_BOT_MESSAGES" in error for error in errors)


def test_shadow_mode_missing_is_validation_error_not_silent_false() -> None:
    env = _full_env()
    env.pop("DISCORD_SHADOW_MODE")
    config = BotConfig.from_env(env)

    errors = validate_full_mode_config(config)

    assert any("DISCORD_SHADOW_MODE" in error for error in errors)
