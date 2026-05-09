from __future__ import annotations

import asyncio
import logging

from discord_seo_yu.brain.provider_factory import create_brain_provider
from discord_seo_yu.config import BotConfig, load_env_file
from discord_seo_yu.discord.bot import SeoYuDiscordBot
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.logging_config import configure_logging

logger = logging.getLogger(__name__)


async def run() -> None:
    load_env_file()
    config = BotConfig.from_env()
    configure_logging()
    provider = create_brain_provider(config)
    turn_logger = JsonlTurnLogger(
        log_dir=config.bot_log_dir,
        privacy_hash_salt=config.privacy_hash_salt,
        log_raw_input=config.log_raw_input,
    )
    bot = SeoYuDiscordBot(config=config, brain_provider=provider, turn_logger=turn_logger)
    logger.info("Starting Discord bot with config: %s", config)
    await bot.start(config.discord_bot_token)


def main() -> None:
    asyncio.run(run())
