from __future__ import annotations

import pytest

from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.brain.mock_provider import MockBrainProvider
from discord_seo_yu.brain.provider_factory import create_brain_provider
from discord_seo_yu.config import BotConfig, ConfigError


def test_brain_provider_cogbot_selects_cogbot_provider() -> None:
    config = BotConfig.from_env({"DISCORD_BOT_TOKEN": "token", "BRAIN_PROVIDER": "cogbot"})

    provider = create_brain_provider(config)

    assert isinstance(provider, CogbotProvider)
    assert provider.name == "cogbot"
    assert not isinstance(provider, MockBrainProvider)


def test_unknown_provider_error_and_no_mock_fallback() -> None:
    config = BotConfig.from_env({"DISCORD_BOT_TOKEN": "token", "BRAIN_PROVIDER": "unknown"})

    with pytest.raises(ConfigError, match="Unsupported BRAIN_PROVIDER"):
        create_brain_provider(config)
