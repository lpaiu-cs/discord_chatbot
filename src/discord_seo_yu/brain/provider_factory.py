from __future__ import annotations

from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.brain.base import BrainProvider
from discord_seo_yu.brain.http_provider import HttpBrainProvider
from discord_seo_yu.brain.mock_provider import MockBrainProvider
from discord_seo_yu.config import BotConfig, ConfigError


def create_brain_provider(config: BotConfig) -> BrainProvider | CogbotProvider:
    provider = config.brain_provider.strip().lower()
    if provider == "cogbot":
        return CogbotProvider(
            config.cogbot_brain_url,
            health_timeout_seconds=config.cogbot_health_timeout_seconds,
            observe_timeout_seconds=config.cogbot_observe_timeout_seconds,
            propose_timeout_seconds=config.cogbot_propose_timeout_seconds,
            respond_timeout_seconds=config.cogbot_respond_timeout_seconds,
        )
    if provider == "mock":
        return MockBrainProvider()
    if provider == "http":
        return HttpBrainProvider(
            config.brain_http_url,
            timeout_seconds=config.brain_http_timeout_seconds,
        )
    raise ConfigError(
        f"Unsupported BRAIN_PROVIDER={config.brain_provider!r}. Supported values: cogbot, mock, http."
    )
