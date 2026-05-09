from __future__ import annotations

import asyncio
import logging

from discord_seo_yu.brain.provider_factory import create_brain_provider
from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.config import BotConfig, ConfigError, load_env_file
from discord_seo_yu.discord.bot import SeoYuDiscordBot
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.logging_config import configure_logging
from discord_seo_yu.runtime.preflight import run_full_mode_preflight

logger = logging.getLogger(__name__)


async def run() -> None:
    load_env_file()
    config = BotConfig.from_env()
    configure_logging()
    provider = create_brain_provider(config)
    preflight_result = None
    if config.full_mode_requested:
        if not isinstance(provider, CogbotProvider):
            raise ConfigError("Full mode requires CogbotProvider.")
        preflight_result = await run_full_mode_preflight(config, provider)
        if not preflight_result.ok:
            raise ConfigError(
                "Full mode preflight failed: " + "; ".join(preflight_result.errors)
            )
    turn_logger = JsonlTurnLogger(
        log_dir=config.bot_log_dir,
        privacy_hash_salt=config.privacy_hash_salt,
        log_raw_input=config.log_raw_input,
    )
    bot = SeoYuDiscordBot(
        config=config,
        brain_provider=provider,
        turn_logger=turn_logger,
        preflight_result=preflight_result.to_dict() if preflight_result else None,
    )
    logger.info("Starting Discord bot with config: %s", config)
    await bot.start(config.discord_bot_token)


def main() -> None:
    asyncio.run(run())
