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
        health_ok = bool(health.get("ok", False))
        lines = [
            "Bot running: yes",
            f"provider={bot.brain_provider.name}",
            f"Cogbot health: {'ok' if health_ok else 'failed'}",
            f"Cogbot URL: {bot.config.cogbot_brain_url}",
            f"Cogbot ambient mode: {_ambient_mode(health)}",
            f"COGBOT_EXPECTED_AMBIENT_MODE: {bot.config.cogbot_expected_ambient_mode or '-'}",
            f"Brain detail: {health.get('detail') or health.get('error') or '-'}",
            f"Observe enabled: {bot.config.cogbot_observe_enabled}",
            f"Proactive enabled: {bot.config.cogbot_proactive_enabled}",
            f"Shadow mode: {bot.shadow_mode}",
            f"Full mode: {bot.config.full_mode_requested}",
            f"Allowed channels: {', '.join(bot.config.discord_allowed_channels) or '(all)'}",
            f"Hard cooldown seconds: {bot.config.discord_hard_send_cooldown_seconds}",
            f"Max bot messages per hour: {bot.config.discord_max_bot_messages_per_hour}",
            f"Reply mode: {bot.config.bot_reply_mode}",
            f"Log dir: {bot.config.bot_log_dir}",
            f"Message content enabled: {bot.config.bot_enable_message_content}",
            f"Last preflight result: {_preflight_summary(bot.preflight_result)}",
        ]
        await interaction.response.send_message("\n".join(lines))

    @bot.tree.command(name="shadow_mode", description="Enable or disable social response shadow mode.")
    @app_commands.describe(enabled="Whether Discord social response sends should stay disabled.")
    async def shadow_mode(interaction: discord.Interaction, enabled: bool) -> None:
        if not bot.is_admin_user(getattr(interaction.user, "id", None)):
            await interaction.response.send_message("admin only", ephemeral=True)
            return
        bot.shadow_mode = enabled
        await interaction.response.send_message(f"shadow_mode={bot.shadow_mode}", ephemeral=True)

    @bot.tree.command(name="proactive_status", description="Show proactive scheduler status.")
    async def proactive_status(interaction: discord.Interaction) -> None:
        if bot.proactive_scheduler is None:
            await interaction.response.send_message("proactive scheduler unavailable", ephemeral=True)
            return
        status_payload = bot.proactive_scheduler.status()
        lines = [f"{key}: {value}" for key, value in status_payload.items()]
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

    @bot.tree.command(name="proactive_tick", description="Run one cogbot proactive tick for this channel.")
    async def proactive_tick(interaction: discord.Interaction) -> None:
        if not bot.is_admin_user(getattr(interaction.user, "id", None)):
            await interaction.response.send_message("admin only", ephemeral=True)
            return
        if bot.proactive_scheduler is None:
            await interaction.response.send_message("proactive scheduler unavailable", ephemeral=True)
            return
        if not bot.is_channel_allowed(getattr(interaction, "channel_id", None)):
            await interaction.response.send_message("channel not allowed", ephemeral=True)
            return
        await interaction.response.defer(thinking=True, ephemeral=True)
        decision = await bot.proactive_scheduler.tick_channel(interaction.channel, route="manual_tick")
        prefix = "shadow mode is false; this command can send a real Discord message.\n"
        await interaction.followup.send(prefix + _decision_summary(decision), ephemeral=True)

    @bot.tree.command(name="last_decision", description="Show this channel's last social send decision.")
    async def last_decision(interaction: discord.Interaction) -> None:
        if bot.proactive_scheduler is None:
            await interaction.response.send_message("proactive scheduler unavailable", ephemeral=True)
            return
        decision = bot.proactive_scheduler.last_decision(str(interaction.channel_id))
        await interaction.response.send_message(_decision_summary(decision), ephemeral=True)

    @bot.tree.command(name="ask", description="Ask the configured brain provider.")
    @app_commands.describe(prompt="Prompt to send to the brain provider.")
    async def ask(interaction: discord.Interaction, prompt: str) -> None:
        await interaction.response.defer(thinking=True)
        if hasattr(bot.brain_provider, "respond"):
            if not bot.is_channel_allowed(getattr(interaction, "channel_id", None)):
                await interaction.followup.send("channel not allowed", ephemeral=True)
                return
            decision = await bot.respond_to_slash_command(interaction, prompt)
            if not decision.get("sent"):
                if decision.get("shadow_mode") and decision.get("would_send"):
                    await interaction.followup.send("shadow mode: response recorded, not sent.", ephemeral=True)
                else:
                    await interaction.followup.send("no response", ephemeral=True)
            return
        request = build_slash_command_request(interaction, prompt)
        response = await bot.ask_brain(request)
        chunks = chunk_reply(response.reply)
        await interaction.followup.send(chunks[0])
        for chunk in chunks[1:]:
            await interaction.followup.send(chunk)


def _decision_summary(decision: dict[str, object] | None) -> str:
    if not decision:
        return "no decision"
    keys = [
        "route",
        "proposal_id",
        "respond_request_id",
        "response_id",
        "should_speak",
        "shadow_mode",
        "would_send",
        "sent",
        "blocked_by_runtime_guard",
        "cogbot_suppressed",
        "runtime_blocked",
        "send_message_id",
        "bot_self_observe_sent",
        "bot_self_observe_error",
        "suppress_reasons",
    ]
    return "\n".join(f"{key}: {decision.get(key)}" for key in keys if key in decision)


def _ambient_mode(health: dict[str, object]) -> str:
    for key in ("ambient_mode", "cogbot_ambient_mode", "mode"):
        value = health.get(key)
        if value:
            return str(value)
    ambient = health.get("ambient")
    if isinstance(ambient, dict) and ambient.get("mode"):
        return str(ambient["mode"])
    return "unknown"


def _preflight_summary(preflight: dict[str, object] | None) -> str:
    if not preflight:
        return "not run"
    return "ok" if preflight.get("ok") else f"failed: {preflight.get('errors')}"
