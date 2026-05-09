from __future__ import annotations

import pytest

from discord_seo_yu.config import BotConfig, ConfigError


def test_comma_separated_guild_and_admin_parsing() -> None:
    config = BotConfig.from_env(
        {
            "DISCORD_BOT_TOKEN": "token-value",
            "DISCORD_ALLOWED_GUILDS": "111, 222,,333",
            "DISCORD_ALLOWED_CHANNELS": "444, 555",
            "DISCORD_ADMIN_USERS": "abc, def",
        }
    )

    assert config.discord_allowed_guilds == ("111", "222", "333")
    assert config.discord_allowed_channels == ("444", "555")
    assert config.discord_admin_users == ("abc", "def")


def test_default_values() -> None:
    config = BotConfig.from_env({"DISCORD_BOT_TOKEN": "token-value"})

    assert config.bot_reply_mode == "social_brain"
    assert config.bot_enable_message_content is True
    assert config.bot_log_dir == "logs"
    assert config.brain_provider == "cogbot"
    assert config.cogbot_brain_url == "http://127.0.0.1:8000"
    assert config.cogbot_proactive_enabled is True
    assert config.discord_shadow_mode is True
    assert config.discord_max_bot_messages_per_hour == 8
    assert config.log_raw_input is True


def test_token_masking() -> None:
    config = BotConfig.from_env({"DISCORD_BOT_TOKEN": "super-secret-token"})

    assert "super-secret-token" not in repr(config)
    assert config.to_safe_dict()["discord_bot_token"] == "***masked***"


def test_missing_token_error() -> None:
    with pytest.raises(ConfigError, match="DISCORD_BOT_TOKEN"):
        BotConfig.from_env({})
