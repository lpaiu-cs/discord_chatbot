from __future__ import annotations

import pytest

from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.brain.http_provider import HttpBrainProvider
from discord_seo_yu.brain.mock_provider import MockBrainProvider
from discord_seo_yu.brain.provider_factory import create_brain_provider
from discord_seo_yu.config import BotConfig, ConfigError


def _config(provider: str) -> BotConfig:
    return BotConfig.from_env(
        {
            "DISCORD_BOT_TOKEN": "token",
            "BRAIN_PROVIDER": provider,
        }
    )


def test_mock_provider_created() -> None:
    assert isinstance(create_brain_provider(_config("mock")), MockBrainProvider)


def test_cogbot_provider_created() -> None:
    assert isinstance(create_brain_provider(_config("cogbot")), CogbotProvider)


def test_http_provider_created() -> None:
    assert isinstance(create_brain_provider(_config("http")), HttpBrainProvider)


def test_unknown_provider_error() -> None:
    with pytest.raises(ConfigError, match="Unsupported BRAIN_PROVIDER"):
        create_brain_provider(_config("unknown"))
