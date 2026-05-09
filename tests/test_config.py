from __future__ import annotations

import pytest

from discord_seo_yu.config import BotConfig, ConfigError


def test_comma_separated_guild_and_admin_parsing() -> None:
    config = BotConfig.from_env(
        {
            "DISCORD_BOT_TOKEN": "token-value",
            "DISCORD_ALLOWED_GUILDS": "111, 222,,333",
            "DISCORD_ADMIN_USERS": "abc, def",
        }
    )

    assert config.discord_allowed_guilds == ("111", "222", "333")
    assert config.discord_admin_users == ("abc", "def")


def test_default_values() -> None:
    config = BotConfig.from_env({"DISCORD_BOT_TOKEN": "token-value"})

    assert config.bot_reply_mode == "mention_or_dm"
    assert config.bot_enable_message_content is False
    assert config.bot_log_dir == "logs"
    assert config.brain_provider == "mock"
    assert config.brain_http_timeout_seconds == 30.0
    assert config.log_raw_input is True


def test_token_masking() -> None:
    config = BotConfig.from_env({"DISCORD_BOT_TOKEN": "super-secret-token"})

    assert "super-secret-token" not in repr(config)
    assert config.to_safe_dict()["discord_bot_token"] == "***masked***"


def test_missing_token_error() -> None:
    with pytest.raises(ConfigError, match="DISCORD_BOT_TOKEN"):
        BotConfig.from_env({})
