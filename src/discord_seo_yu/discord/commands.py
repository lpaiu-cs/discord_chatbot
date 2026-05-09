from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import discord
from discord import app_commands

from discord_seo_yu.discord.event_mapper import build_slash_command_request
from discord_seo_yu.discord.reply_formatter import chunk_reply

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from discord_seo_yu.discord.bot import SeoYuDiscordBot


def register_commands(bot: "SeoYuDiscordBot") -> None:
    @bot.tree.command(name="status", description="Show bot and brain status.")
    async def status(interaction: discord.Interaction) -> None:
        health = await bot.safe_health()
        lines = [
            "Bot running: yes",
            f"Brain provider: {bot.brain_provider.name}",
            f"Brain health: {'ok' if health.ok else 'failed'}",
            f"Brain detail: {health.detail or '-'}",
            f"Reply mode: {bot.config.bot_reply_mode}",
            f"Log dir: {bot.config.bot_log_dir}",
            f"Message content enabled: {bot.config.bot_enable_message_content}",
        ]
        await interaction.response.send_message("\n".join(lines))

    @bot.tree.command(name="ask", description="Ask the configured brain provider.")
    @app_commands.describe(prompt="Prompt to send to the brain provider.")
    async def ask(interaction: discord.Interaction, prompt: str) -> None:
        await interaction.response.defer(thinking=True)
        request = build_slash_command_request(interaction, prompt)
        response = await bot.ask_brain(request)
        chunks = chunk_reply(response.reply)
        await interaction.followup.send(chunks[0])
        for chunk in chunks[1:]:
            await interaction.followup.send(chunk)
