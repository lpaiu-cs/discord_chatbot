from __future__ import annotations

from discord_seo_yu.brain.base import BrainProvider
from discord_seo_yu.brain.http_provider import HttpBrainProvider
from discord_seo_yu.brain.mock_provider import MockBrainProvider
from discord_seo_yu.config import BotConfig, ConfigError


def create_brain_provider(config: BotConfig) -> BrainProvider:
    provider = config.brain_provider.strip().lower()
    if provider == "mock":
        return MockBrainProvider()
    if provider == "http":
        return HttpBrainProvider(
            config.brain_http_url,
            timeout_seconds=config.brain_http_timeout_seconds,
        )
    raise ConfigError(
        f"Unsupported BRAIN_PROVIDER={config.brain_provider!r}. Supported values: mock, http."
    )
