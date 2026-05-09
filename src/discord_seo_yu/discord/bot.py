from __future__ import annotations

import logging
import re
import time

import discord
from discord import app_commands

from discord_seo_yu.brain.base import BrainProvider
from discord_seo_yu.brain.types import BrainHealth, BrainRequest, BrainResponse
from discord_seo_yu.config import BotConfig
from discord_seo_yu.discord.event_mapper import build_message_request
from discord_seo_yu.discord.reply_formatter import chunk_reply
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger

logger = logging.getLogger(__name__)


class SeoYuDiscordBot(discord.Client):
    def __init__(
        self,
        *,
        config: BotConfig,
        brain_provider: BrainProvider,
        turn_logger: JsonlTurnLogger,
    ) -> None:
        intents = discord.Intents.default()
        intents.message_content = config.bot_enable_message_content
        super().__init__(intents=intents)
        self.config = config
        self.brain_provider = brain_provider
        self.turn_logger = turn_logger
        self.tree = app_commands.CommandTree(self)

        from discord_seo_yu.discord.commands import register_commands

        register_commands(self)

    async def setup_hook(self) -> None:
        if self.config.discord_allowed_guilds:
            for guild_id in self.config.discord_allowed_guilds:
                guild = discord.Object(id=int(guild_id))
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    async def on_ready(self) -> None:
        logger.info("Logged in as %s (%s)", self.user, getattr(self.user, "id", "unknown"))

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return

        if isinstance(message.channel, discord.DMChannel):
            request = build_message_request(message, mode="dm")
            await self._reply_to_message(message, request)
            return

        if not self.config.bot_enable_message_content:
            return

        if self.user is None or not self.user.mentioned_in(message):
            return

        cleaned_content = _strip_bot_mentions(message.content, str(self.user.id)).strip()
        request = build_message_request(message, mode="mention", content_override=cleaned_content)
        await self._reply_to_message(message, request)

    async def safe_health(self) -> BrainHealth:
        try:
            return await self.brain_provider.health()
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            logger.exception("Brain health check failed.")
            return BrainHealth(ok=False, provider=self.brain_provider.name, detail=str(exc))

    async def ask_brain(self, request: BrainRequest) -> BrainResponse:
        started = time.perf_counter()
        error: str | None = None
        try:
            response = await self.brain_provider.chat(request)
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            logger.exception("Brain provider chat failed.")
            error = f"{type(exc).__name__}: {exc}"
            response = BrainResponse(
                reply="Brain provider failed before returning a response.",
                debug={"error_type": type(exc).__name__},
                raw=None,
            )
        latency_ms = (time.perf_counter() - started) * 1000
        self.turn_logger.log_turn(
            request=request,
            response=response,
            brain_provider=self.brain_provider.name,
            latency_ms=latency_ms,
            error=error,
        )
        return response

    async def _reply_to_message(self, message: discord.Message, request: BrainRequest) -> None:
        response = await self.ask_brain(request)
        chunks = chunk_reply(response.reply)
        first = True
        for chunk in chunks:
            if first and request.routing.mode == "mention":
                await message.reply(chunk, mention_author=False)
            else:
                await message.channel.send(chunk)
            first = False


def _strip_bot_mentions(content: str, bot_user_id: str) -> str:
    patterns = [
        rf"<@!?{re.escape(bot_user_id)}>",
    ]
    cleaned = content
    for pattern in patterns:
        cleaned = re.sub(pattern, "", cleaned)
    return cleaned
