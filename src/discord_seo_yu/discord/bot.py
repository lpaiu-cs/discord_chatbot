from __future__ import annotations

import logging
import re
import time
from dataclasses import asdict
from typing import Any

import discord
from discord import app_commands

from discord_seo_yu.brain.base import BrainProvider
from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.brain.types import BrainHealth, BrainRequest, BrainResponse
from discord_seo_yu.config import BotConfig
from discord_seo_yu.discord.event_mapper import (
    build_explicit_respond_request_payload,
    build_message_request,
    build_observation_event_payload,
    build_slash_observation_event_payload,
    build_slash_command_request,
)
from discord_seo_yu.discord.reply_formatter import chunk_reply
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.runtime.proactive_scheduler import ProactiveScheduler
from discord_seo_yu.runtime.runtime_guard import DiscordRuntimeGuard

logger = logging.getLogger(__name__)


class SeoYuDiscordBot(discord.Client):
    def __init__(
        self,
        *,
        config: BotConfig,
        brain_provider: BrainProvider,
        turn_logger: JsonlTurnLogger,
        preflight_result: dict[str, Any] | None = None,
    ) -> None:
        intents = discord.Intents.default()
        intents.message_content = config.bot_enable_message_content
        super().__init__(intents=intents)
        self.config = config
        self.brain_provider = brain_provider
        self.turn_logger = turn_logger
        self.preflight_result = preflight_result
        self.shadow_mode = config.discord_shadow_mode
        self.runtime_guard = DiscordRuntimeGuard(config)
        self._message_content_warning_logged = False
        self._observed_event_ids: set[str] = set()
        self.tree = app_commands.CommandTree(self)
        self.proactive_scheduler: ProactiveScheduler | None = None
        if isinstance(brain_provider, CogbotProvider):
            self.proactive_scheduler = ProactiveScheduler(
                config=config,
                cogbot_provider=brain_provider,
                turn_logger=turn_logger,
                runtime_guard=self.runtime_guard,
                shadow_mode_provider=lambda: self.shadow_mode,
            )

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
        if self.proactive_scheduler is not None:
            self.proactive_scheduler.start(self)

    async def on_ready(self) -> None:
        logger.info("Logged in as %s (%s)", self.user, getattr(self.user, "id", "unknown"))

    async def close(self) -> None:
        if self.proactive_scheduler is not None:
            await self.proactive_scheduler.stop()
        await super().close()

    async def on_message(self, message: discord.Message) -> None:
        if self._is_self_message(message) and not self.config.cogbot_observe_self_messages:
            return

        if self._is_cogbot_social_mode():
            await self._handle_social_message(message)
            return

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

    async def safe_health(self) -> dict[str, Any]:
        try:
            health = await self.brain_provider.health()
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            logger.exception("Brain health check failed.")
            return {"ok": False, "provider": self.brain_provider.name, "detail": str(exc)}
        if isinstance(health, BrainHealth):
            return asdict(health)
        if isinstance(health, dict):
            return health
        return {"ok": False, "provider": self.brain_provider.name, "detail": "invalid health result"}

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

    async def _handle_social_message(self, message: discord.Message) -> None:
        is_self_message = self._is_self_message(message)
        observation = build_observation_event_payload(
            message,
            bot_user_id=str(self.user.id) if self.user is not None else None,
        )
        if is_self_message:
            observation["metadata"]["source"] = "discord_seo_yu"
            observation["metadata"]["bot_generated"] = True
            observation["message"]["metadata"]["source"] = "discord_seo_yu"
            observation["message"]["metadata"]["bot_generated"] = True
        if not self._is_allowed_observation(observation):
            return
        if not self.config.bot_enable_message_content and observation.get("workspace_id"):
            self._log_message_content_warning_once()

        observe_result: dict[str, Any] | None = None
        if self.config.cogbot_observe_enabled:
            observe_result = await self.observe_discord_message(observation, route="message_create")
        if is_self_message or bool((observe_result or {}).get("duplicate_event_detected")):
            return
        if self._is_explicit_message(message, observation):
            route = "dm" if bool(observation.get("metadata", {}).get("is_dm")) else "mention"
            prompt = str(observation.get("message", {}).get("content", ""))
            await self.respond_to_message(
                message=message,
                observation=observation,
                observe_result=observe_result,
                route=route,
                prompt=prompt,
            )

    async def observe_discord_message(
        self,
        observation: dict[str, Any],
        *,
        route: str,
    ) -> dict[str, Any]:
        event_id = _string_id(observation.get("event_id"))
        if event_id and event_id in self._observed_event_ids:
            self.turn_logger.log_discord_event(
                observation=observation,
                route=route,
                full_mode=self.config.full_mode_requested,
                provider=self.brain_provider.name,
                cogbot_ambient_mode=self.config.cogbot_expected_ambient_mode or "unknown",
                duplicate_event_detected=True,
                error="duplicate_event_detected",
            )
            return {"ok": True, "observed": False, "duplicate_event_detected": True}
        if event_id:
            self._observed_event_ids.add(event_id)
        self.turn_logger.log_discord_event(
            observation=observation,
            route=route,
            full_mode=self.config.full_mode_requested,
            provider=self.brain_provider.name,
            cogbot_ambient_mode=self.config.cogbot_expected_ambient_mode or "unknown",
        )
        started = time.perf_counter()
        error: str | None = None
        try:
            result = await self.brain_provider.observe(observation)  # type: ignore[attr-defined]
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            logger.exception("Cogbot observe failed.")
            result = {"ok": False, "observed": False, "error": str(exc)}
            error = f"{type(exc).__name__}: {exc}"
        latency_ms = (time.perf_counter() - started) * 1000
        self.turn_logger.log_cogbot_call(
            endpoint="/observe",
            latency_ms=latency_ms,
            route=route,
            guild_id=_string_id(observation.get("workspace_id")),
            channel_id=_string_id(observation.get("channel_id")),
            thread_id=_string_id(observation.get("thread_id")),
            user_id=_nested_user_id(observation),
            discord_event_id=_string_id(observation.get("event_id")),
            cogbot_observation_id=_string_id(result.get("observation_id") or result.get("id")),
            provider=self.brain_provider.name,
            full_mode=self.config.full_mode_requested,
            cogbot_ambient_mode=self.config.cogbot_expected_ambient_mode or "unknown",
            error=error or _string_id(result.get("error")),
        )
        return result

    async def respond_to_message(
        self,
        *,
        message: discord.Message,
        observation: dict[str, Any],
        observe_result: dict[str, Any] | None,
        route: str,
        prompt: str,
    ) -> dict[str, Any]:
        user = observation.get("user") if isinstance(observation.get("user"), dict) else {}
        request = build_explicit_respond_request_payload(
            route=route,
            prompt=prompt,
            guild_id=_string_id(observation.get("workspace_id")),
            channel_id=_string_id(observation.get("channel_id")),
            thread_id=_string_id(observation.get("thread_id")),
            user_id=str(user.get("id") or "unknown"),
            display_name=_string_id(user.get("display_name")),
            is_bot=bool(user.get("is_bot")),
            request_id=f"discord-message-{observation.get('event_id')}",
            event=observation,
        )
        response = await self.call_cogbot_respond(
            request=request,
            route=route,
            guild_id=_string_id(observation.get("workspace_id")),
            channel_id=_string_id(observation.get("channel_id")),
            thread_id=_string_id(observation.get("thread_id")),
            user_id=str(user.get("id") or "unknown"),
            discord_event_id=_string_id(observation.get("event_id")),
            cogbot_observation_id=_string_id((observe_result or {}).get("observation_id") or (observe_result or {}).get("id")),
        )

        first = True

        async def send_func(chunk: str) -> Any:
            nonlocal first
            if first and route == "mention":
                first = False
                return await message.reply(chunk, mention_author=False)
            first = False
            return await message.channel.send(chunk)

        return await self.dispatch_cogbot_response(
            response=response,
            route=route,
            guild_id=_string_id(observation.get("workspace_id")),
            channel_id=_string_id(observation.get("channel_id")),
            thread_id=_string_id(observation.get("thread_id")),
            user_id=str(user.get("id") or "unknown"),
            discord_event_id=_string_id(observation.get("event_id")),
            cogbot_observation_id=_string_id((observe_result or {}).get("observation_id") or (observe_result or {}).get("id")),
            proposal_id=_string_id(response.get("proposal_id")),
            respond_request_id=_string_id(request.get("respond_request_id")),
            send_func=send_func,
        )

    async def respond_to_slash_command(self, interaction: discord.Interaction, prompt: str) -> dict[str, Any]:
        brain_request = build_slash_command_request(interaction, prompt)
        observation = build_slash_observation_event_payload(interaction, prompt)
        observe_result: dict[str, Any] | None = None
        if self.config.cogbot_observe_enabled:
            observe_result = await self.observe_discord_message(observation, route="slash")
        request = build_explicit_respond_request_payload(
            route="slash",
            prompt=prompt,
            guild_id=brain_request.guild_id,
            channel_id=brain_request.channel_id,
            thread_id=brain_request.thread_id,
            user_id=brain_request.user.id,
            display_name=brain_request.user.display_name,
            is_bot=brain_request.user.is_bot,
            request_id=f"discord-slash-{brain_request.message.id}",
            event=observation,
        )
        response = await self.call_cogbot_respond(
            request=request,
            route="slash",
            guild_id=brain_request.guild_id,
            channel_id=brain_request.channel_id,
            thread_id=brain_request.thread_id,
            user_id=brain_request.user.id,
            discord_event_id=brain_request.message.id,
            cogbot_observation_id=_string_id((observe_result or {}).get("observation_id") or (observe_result or {}).get("id")),
        )

        async def send_func(chunk: str) -> Any:
            return await interaction.followup.send(chunk)

        return await self.dispatch_cogbot_response(
            response=response,
            route="slash",
            guild_id=brain_request.guild_id,
            channel_id=brain_request.channel_id,
            thread_id=brain_request.thread_id,
            user_id=brain_request.user.id,
            discord_event_id=brain_request.message.id,
            cogbot_observation_id=_string_id((observe_result or {}).get("observation_id") or (observe_result or {}).get("id")),
            proposal_id=_string_id(response.get("proposal_id")),
            respond_request_id=_string_id(request.get("respond_request_id")),
            send_func=send_func,
        )

    async def call_cogbot_respond(
        self,
        *,
        request: dict[str, Any],
        route: str,
        guild_id: str | None,
        channel_id: str | None,
        thread_id: str | None,
        user_id: str | None,
        discord_event_id: str | None,
        cogbot_observation_id: str | None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        error: str | None = None
        try:
            response = await self.brain_provider.respond(request)  # type: ignore[attr-defined]
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            logger.exception("Cogbot respond failed.")
            response = {"ok": False, "should_speak": False, "reply": "", "error": str(exc)}
            error = f"{type(exc).__name__}: {exc}"
        latency_ms = (time.perf_counter() - started) * 1000
        self.turn_logger.log_cogbot_call(
            endpoint="/respond",
            latency_ms=latency_ms,
            route=route,
            guild_id=guild_id,
            channel_id=channel_id,
            thread_id=thread_id,
            user_id=user_id,
            discord_event_id=discord_event_id,
            cogbot_observation_id=cogbot_observation_id,
            proposal_id=_string_id(response.get("proposal_id")),
            respond_request_id=_string_id(request.get("respond_request_id")),
            response_id=_string_id(response.get("response_id")),
            should_speak=bool(response.get("should_speak")),
            provider=self.brain_provider.name,
            full_mode=self.config.full_mode_requested,
            cogbot_ambient_mode=self.config.cogbot_expected_ambient_mode or "unknown",
            error=error or _string_id(response.get("error")),
        )
        return response

    async def dispatch_cogbot_response(
        self,
        *,
        response: dict[str, Any],
        route: str,
        guild_id: str | None,
        channel_id: str | None,
        thread_id: str | None,
        send_func: Any,
        user_id: str | None = None,
        discord_event_id: str | None = None,
        cogbot_observation_id: str | None = None,
        proposal_id: str | None = None,
        respond_request_id: str | None = None,
    ) -> dict[str, Any]:
        if self.proactive_scheduler is None:
            return {
                "route": route,
                "should_speak": False,
                "would_send": False,
                "sent": False,
                "suppress_reasons": ["scheduler_unavailable"],
            }
        return await self.proactive_scheduler.dispatch_respond_result(
            response=response,
            route=route,
            guild_id=guild_id,
            channel_id=channel_id,
            thread_id=thread_id,
            user_id=user_id,
            discord_event_id=discord_event_id,
            cogbot_observation_id=cogbot_observation_id,
            proposal_id=proposal_id,
            respond_request_id=respond_request_id,
            send_func=send_func,
        )

    def is_admin_user(self, user_id: int | str | None) -> bool:
        if user_id is None:
            return False
        return str(user_id) in set(self.config.discord_admin_users)

    def is_channel_allowed(self, channel_id: int | str | None) -> bool:
        return self.runtime_guard.is_channel_allowed(_string_id(channel_id))

    def _is_cogbot_social_mode(self) -> bool:
        return isinstance(self.brain_provider, CogbotProvider)

    def _is_allowed_observation(self, observation: dict[str, Any]) -> bool:
        guild_id = _string_id(observation.get("workspace_id"))
        channel_id = _string_id(observation.get("channel_id"))
        if self.config.discord_allowed_guilds and guild_id not in self.config.discord_allowed_guilds:
            return False
        return self.runtime_guard.is_channel_allowed(channel_id)

    def _is_self_message(self, message: discord.Message) -> bool:
        if self.user is None:
            return False
        return _string_id(getattr(message.author, "id", None)) == _string_id(getattr(self.user, "id", None))

    def _is_explicit_message(self, message: discord.Message, observation: dict[str, Any]) -> bool:
        metadata = observation.get("metadata") if isinstance(observation.get("metadata"), dict) else {}
        return bool(metadata.get("is_dm") or metadata.get("is_mention"))

    def _log_message_content_warning_once(self) -> None:
        if self._message_content_warning_logged:
            return
        logger.warning(
            "BOT_ENABLE_MESSAGE_CONTENT=false; guild message observe payloads may have limited content."
        )
        self._message_content_warning_logged = True


def _strip_bot_mentions(content: str, bot_user_id: str) -> str:
    patterns = [
        rf"<@!?{re.escape(bot_user_id)}>",
    ]
    cleaned = content
    for pattern in patterns:
        cleaned = re.sub(pattern, "", cleaned)
    return cleaned


def _string_id(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _nested_user_id(observation: dict[str, Any]) -> str | None:
    user = observation.get("user")
    if not isinstance(user, dict):
        return None
    return _string_id(user.get("id"))
