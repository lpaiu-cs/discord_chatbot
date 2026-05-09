from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.config import BotConfig
from discord_seo_yu.discord.reply_formatter import chunk_reply
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.runtime.normalization import (
    NormalizedRespondResult,
    normalize_propose_result,
    normalize_respond_result,
)
from discord_seo_yu.runtime.runtime_guard import DiscordRuntimeGuard

logger = logging.getLogger(__name__)

SendFunc = Callable[[str], Awaitable[Any]]
ShadowModeProvider = Callable[[], bool]


class ProactiveScheduler:
    def __init__(
        self,
        *,
        config: BotConfig,
        cogbot_provider: CogbotProvider,
        turn_logger: JsonlTurnLogger,
        runtime_guard: DiscordRuntimeGuard,
        shadow_mode_provider: ShadowModeProvider,
    ) -> None:
        self.config = config
        self.cogbot_provider = cogbot_provider
        self.turn_logger = turn_logger
        self.runtime_guard = runtime_guard
        self.shadow_mode_provider = shadow_mode_provider
        self.enabled = config.cogbot_proactive_enabled
        self.interval_seconds = config.cogbot_propose_interval_seconds
        self._task: asyncio.Task[None] | None = None
        self._last_tick_at: float | None = None
        self._last_decisions_by_channel: dict[str, dict[str, Any]] = {}

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def start(self, client: Any) -> None:
        if not self.enabled or self.running:
            return
        self._task = asyncio.create_task(self.run_forever(client), name="cogbot-proactive-scheduler")

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass

    async def run_forever(self, client: Any) -> None:
        await client.wait_until_ready()
        while not client.is_closed():
            for channel_id in self.config.discord_allowed_channels:
                channel = client.get_channel(int(channel_id))
                if channel is None:
                    self._record_last_decision(
                        channel_id,
                        {"route": "scheduler", "sent": False, "suppress_reasons": ["channel_not_found"]},
                    )
                    continue
                await self.tick_channel(channel, route="scheduler")
            self._last_tick_at = time.time()
            await asyncio.sleep(self.interval_seconds)

    async def tick_channel(
        self,
        channel: Any,
        *,
        route: str,
        send_func: SendFunc | None = None,
    ) -> dict[str, Any]:
        channel_id = _string_id(getattr(channel, "id", channel))
        guild = getattr(channel, "guild", None)
        guild_id = _string_id(getattr(guild, "id", None))
        thread_id = _string_id(getattr(channel, "thread_id", None))
        if not self.runtime_guard.is_channel_allowed(channel_id):
            decision = {
                "route": route,
                "channel_id": channel_id,
                "shadow_mode": self.shadow_mode_provider(),
                "would_send": False,
                "sent": False,
                "suppress_reasons": ["channel_not_allowed"],
            }
            self._log_send_decision(decision, guild_id=guild_id, thread_id=thread_id)
            self._record_last_decision(channel_id, decision)
            return decision

        scope = {
            "platform": "discord",
            "workspace_id": guild_id,
            "channel_id": channel_id,
            "thread_id": thread_id,
            "route": route,
            "metadata": {
                "shadow_mode": self.shadow_mode_provider(),
            },
        }
        started = time.perf_counter()
        proposal_result = await self.cogbot_provider.propose(scope)
        propose_latency_ms = (time.perf_counter() - started) * 1000
        normalized_proposal = normalize_propose_result(proposal_result)
        proposal = normalized_proposal.proposal
        proposal_id = normalized_proposal.proposal_id
        self.turn_logger.log_cogbot_call(
            endpoint="/ambient/propose",
            latency_ms=propose_latency_ms,
            route=route,
            guild_id=guild_id,
            channel_id=channel_id,
            thread_id=thread_id,
            proposal_id=proposal_id,
            provider=_provider_name(self.cogbot_provider),
            full_mode=self.config.full_mode_requested,
            cogbot_ambient_mode=self.config.cogbot_expected_ambient_mode or "unknown",
            cogbot_suppressed=not normalized_proposal.has_proposal,
            cogbot_reasons=normalized_proposal.reasons,
            cogbot_blocked_by=normalized_proposal.blocked_by,
            error=_payload_error(proposal_result),
        )

        if (
            normalized_proposal.malformed
            or not normalized_proposal.has_proposal
            or normalized_proposal.action in {"suppress", "ignore"}
        ):
            decision = {
                "route": route,
                "channel_id": channel_id,
                "proposal_id": proposal_id,
                "shadow_mode": self.shadow_mode_provider(),
                "should_speak": False,
                "would_send": False,
                "sent": False,
                "cogbot_suppressed": not normalized_proposal.malformed,
                "runtime_blocked": False,
                "suppress_reasons": normalized_proposal.reasons
                or [normalized_proposal.action if proposal is not None else "no_proposal"],
                "cogbot_reasons": normalized_proposal.reasons,
                "cogbot_blocked_by": normalized_proposal.blocked_by,
                "stale_proposal_detected": "stale_proposal" in normalized_proposal.blocked_by,
                "error": "malformed_propose_response" if normalized_proposal.malformed else None,
            }
            self._log_send_decision(decision, guild_id=guild_id, thread_id=thread_id)
            self._record_last_decision(channel_id, decision)
            return decision

        respond_request_id = f"proactive-{uuid.uuid4()}"
        respond_request = {
            "respond_request_id": respond_request_id,
            "platform": "discord",
            "route": route,
            "scope": scope,
            "proposal": proposal,
            "metadata": {
                "proposal_id": proposal_id,
            },
        }
        started = time.perf_counter()
        response = await self.cogbot_provider.respond(respond_request)
        respond_latency_ms = (time.perf_counter() - started) * 1000
        normalized_response = normalize_respond_result(response)
        response_id = normalized_response.response_id
        self.turn_logger.log_cogbot_call(
            endpoint="/respond",
            latency_ms=respond_latency_ms,
            route=route,
            guild_id=guild_id,
            channel_id=channel_id,
            thread_id=thread_id,
            proposal_id=proposal_id,
            respond_request_id=respond_request_id,
            response_id=response_id,
            should_speak=normalized_response.should_speak,
            provider=_provider_name(self.cogbot_provider),
            full_mode=self.config.full_mode_requested,
            cogbot_ambient_mode=self.config.cogbot_expected_ambient_mode or "unknown",
            cogbot_suppressed=not normalized_response.should_speak,
            cogbot_reasons=normalized_response.reasons,
            cogbot_blocked_by=normalized_response.blocked_by,
            error=_payload_error(response),
        )
        decision = await self.dispatch_respond_result(
            response=response,
            route=route,
            guild_id=guild_id,
            channel_id=channel_id,
            thread_id=thread_id,
            proposal_id=proposal_id,
            respond_request_id=respond_request_id,
            send_func=send_func or _channel_send_func(channel),
        )
        return decision

    async def dispatch_respond_result(
        self,
        *,
        response: dict[str, Any],
        route: str,
        guild_id: str | None,
        channel_id: str | None,
        thread_id: str | None,
        send_func: SendFunc,
        user_id: str | None = None,
        discord_event_id: str | None = None,
        cogbot_observation_id: str | None = None,
        proposal_id: str | None = None,
        respond_request_id: str | None = None,
    ) -> dict[str, Any]:
        normalized = normalize_respond_result(response)
        should_speak = normalized.should_speak
        reply = normalized.reply
        response_id = normalized.response_id
        proposal_id = proposal_id or normalized.proposal_id
        shadow_mode = self.shadow_mode_provider()
        suppress_reasons: list[str] = []
        would_send = bool(should_speak and reply)
        sent = False
        blocked_by_runtime_guard = False
        send_message_id: str | None = None
        error: str | None = None
        bot_self_observe_sent = False
        bot_self_observe_error: str | None = None

        if normalized.malformed:
            suppress_reasons.extend(normalized.reasons or ["malformed_respond_response"])
            would_send = False
        elif not should_speak:
            suppress_reasons.extend(normalized.reasons or ["should_speak_false"])
        elif not reply:
            suppress_reasons.append("empty_reply")
            logger.warning("Cogbot response requested speech but returned an empty reply.")
        else:
            guard_decision = self.runtime_guard.check_send(
                channel_id=channel_id,
                proposal_id=proposal_id,
                response_id=response_id,
                discord_message_key=response_id,
            )
            if not guard_decision.allowed:
                blocked_by_runtime_guard = True
                suppress_reasons.extend(guard_decision.reasons)
                would_send = False
            elif shadow_mode:
                sent = False
            else:
                try:
                    for chunk in chunk_reply(reply):
                        sent_message = await send_func(chunk)
                        if send_message_id is None:
                            send_message_id = _string_id(getattr(sent_message, "id", None))
                    if channel_id is not None:
                        self.runtime_guard.record_send(
                            channel_id=channel_id,
                            proposal_id=proposal_id,
                            response_id=response_id,
                            discord_message_key=send_message_id,
                        )
                    sent = True
                except Exception as exc:  # pragma: no cover - Discord runtime defensive guard
                    error = f"{type(exc).__name__}: {exc}"
                    sent = False
                    would_send = True
                    logger.exception("Discord send failed after cogbot should_speak=true.")

        if sent and send_message_id:
            bot_self_observe_sent, bot_self_observe_error = await self._observe_bot_send(
                route=route,
                guild_id=guild_id,
                channel_id=channel_id,
                thread_id=thread_id,
                send_message_id=send_message_id,
                reply=reply,
                proposal_id=proposal_id,
                response_id=response_id,
                respond_request_id=respond_request_id,
            )

        decision = {
            "route": route,
            "guild_id": guild_id,
            "channel_id": channel_id,
            "thread_id": thread_id,
            "discord_event_id": discord_event_id,
            "cogbot_observation_id": cogbot_observation_id,
            "proposal_id": proposal_id,
            "respond_request_id": respond_request_id,
            "response_id": response_id,
            "should_speak": should_speak,
            "speech_act": normalized.speech_act,
            "shadow_mode": shadow_mode,
            "would_send": would_send,
            "sent": sent,
            "send_message_id": send_message_id,
            "blocked_by_runtime_guard": blocked_by_runtime_guard,
            "runtime_blocked": blocked_by_runtime_guard,
            "cogbot_suppressed": not should_speak and not normalized.malformed,
            "suppress_reasons": suppress_reasons,
            "cogbot_reasons": normalized.reasons,
            "cogbot_blocked_by": normalized.blocked_by,
            "bot_self_observe_sent": bot_self_observe_sent,
            "bot_self_observe_error": bot_self_observe_error,
            "stale_proposal_detected": False,
            "duplicate_event_detected": False,
            "reply": reply,
            "error": error,
        }
        self._log_send_decision(decision, guild_id=guild_id, thread_id=thread_id, user_id=user_id)
        self._record_last_decision(channel_id, decision)
        return decision

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "running": self.running,
            "interval_seconds": self.interval_seconds,
            "allowed_channels": list(self.config.discord_allowed_channels),
            "shadow_mode": self.shadow_mode_provider(),
            "last_tick_at": self._last_tick_at,
            "last_decisions": self._last_decisions_by_channel,
        }

    def last_decision(self, channel_id: str | None) -> dict[str, Any] | None:
        if channel_id is None:
            return None
        return self._last_decisions_by_channel.get(channel_id)

    def _record_last_decision(self, channel_id: str | None, decision: dict[str, Any]) -> None:
        if channel_id is not None:
            self._last_decisions_by_channel[channel_id] = decision

    def _log_send_decision(
        self,
        decision: dict[str, Any],
        *,
        guild_id: str | None,
        thread_id: str | None,
        user_id: str | None = None,
    ) -> None:
        self.turn_logger.log_send_decision(
            route=str(decision.get("route") or "unknown"),
            guild_id=guild_id,
            channel_id=_string_id(decision.get("channel_id")),
            thread_id=thread_id,
            user_id=user_id,
            discord_event_id=_string_id(decision.get("discord_event_id")),
            cogbot_observation_id=_string_id(decision.get("cogbot_observation_id")),
            proposal_id=_string_id(decision.get("proposal_id")),
            respond_request_id=_string_id(decision.get("respond_request_id")),
            response_id=_string_id(decision.get("response_id")),
            should_speak=decision.get("should_speak") if isinstance(decision.get("should_speak"), bool) else None,
            shadow_mode=bool(decision.get("shadow_mode")),
            would_send=bool(decision.get("would_send")),
            sent=bool(decision.get("sent")),
            blocked_by_runtime_guard=bool(decision.get("blocked_by_runtime_guard")),
            full_mode=self.config.full_mode_requested,
            provider=_provider_name(self.cogbot_provider),
            cogbot_ambient_mode=self.config.cogbot_expected_ambient_mode or "unknown",
            send_message_id=_string_id(decision.get("send_message_id")),
            cogbot_suppressed=bool(decision.get("cogbot_suppressed")),
            runtime_blocked=bool(decision.get("runtime_blocked")),
            cogbot_reasons=list(decision.get("cogbot_reasons") or []),
            cogbot_blocked_by=list(decision.get("cogbot_blocked_by") or []),
            bot_self_observe_sent=bool(decision.get("bot_self_observe_sent")),
            bot_self_observe_error=_string_id(decision.get("bot_self_observe_error")),
            stale_proposal_detected=bool(decision.get("stale_proposal_detected")),
            duplicate_event_detected=bool(decision.get("duplicate_event_detected")),
            suppress_reasons=list(decision.get("suppress_reasons") or []),
            reply=_string_id(decision.get("reply")),
            error=_string_id(decision.get("error")),
        )

    async def _observe_bot_send(
        self,
        *,
        route: str,
        guild_id: str | None,
        channel_id: str | None,
        thread_id: str | None,
        send_message_id: str,
        reply: str,
        proposal_id: str | None,
        response_id: str | None,
        respond_request_id: str | None,
    ) -> tuple[bool, str | None]:
        observation = {
            "platform": "discord",
            "event_type": "message_create",
            "event_id": send_message_id,
            "timestamp": None,
            "workspace_id": guild_id,
            "channel_id": channel_id,
            "thread_id": thread_id,
            "user": {
                "id": "discord_seo_yu",
                "display_name": "discord_seo_yu",
                "is_bot": True,
                "roles": [],
                "metadata": {
                    "source": "discord_seo_yu",
                    "bot_generated": True,
                },
            },
            "message": {
                "id": send_message_id,
                "content": reply,
                "reply_to_id": None,
                "attachments": [],
                "mentions": [],
                "metadata": {
                    "source": "discord_seo_yu",
                    "bot_generated": True,
                    "proposal_id": proposal_id,
                    "response_id": response_id,
                    "respond_request_id": respond_request_id,
                    "route": route,
                },
            },
            "metadata": {
                "guild_id": guild_id,
                "channel_id": channel_id,
                "thread_id": thread_id,
                "message_type": "bot_send",
                "is_dm": guild_id is None,
                "is_mention": False,
                "source": "discord_seo_yu",
                "bot_generated": True,
                "proposal_id": proposal_id,
                "response_id": response_id,
                "respond_request_id": respond_request_id,
            },
        }
        started = time.perf_counter()
        try:
            result = await self.cogbot_provider.observe(observation)
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            return False, f"{type(exc).__name__}: {exc}"
        latency_ms = (time.perf_counter() - started) * 1000
        error = _payload_error(result)
        self.turn_logger.log_cogbot_call(
            endpoint="/observe",
            latency_ms=latency_ms,
            route=f"{route}_self_observe",
            guild_id=guild_id,
            channel_id=channel_id,
            thread_id=thread_id,
            discord_event_id=send_message_id,
            cogbot_observation_id=_string_id(result.get("observation_id") or result.get("id")),
            proposal_id=proposal_id,
            respond_request_id=respond_request_id,
            response_id=response_id,
            provider=_provider_name(self.cogbot_provider),
            full_mode=self.config.full_mode_requested,
            cogbot_ambient_mode=self.config.cogbot_expected_ambient_mode or "unknown",
            error=error,
        )
        if error:
            return False, error
        return True, None


def _channel_send_func(channel: Any) -> SendFunc:
    async def send(message: str) -> Any:
        return await channel.send(message)

    return send


def _provider_name(provider: Any) -> str:
    return str(getattr(provider, "name", "cogbot"))


def _payload_error(payload: dict[str, Any]) -> str | None:
    value = payload.get("error")
    if value is None:
        return None
    return str(value)


def _should_speak(response: dict[str, Any]) -> bool:
    return bool(response.get("should_speak"))


def _reply_text(response: dict[str, Any]) -> str:
    value = response.get("reply")
    if isinstance(value, str):
        return value
    value = response.get("message")
    if isinstance(value, str):
        return value
    return ""


def _string_id(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)
