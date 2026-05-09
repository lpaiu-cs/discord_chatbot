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
        proposal = _extract_proposal(proposal_result)
        proposal_id = _payload_id(proposal_result, proposal, "proposal_id")
        self.turn_logger.log_cogbot_call(
            endpoint="/ambient/propose",
            latency_ms=propose_latency_ms,
            route=route,
            guild_id=guild_id,
            channel_id=channel_id,
            thread_id=thread_id,
            proposal_id=proposal_id,
            error=_payload_error(proposal_result),
        )

        if proposal is None or _proposal_action(proposal) in {"suppress", "ignore"}:
            decision = {
                "route": route,
                "channel_id": channel_id,
                "proposal_id": proposal_id,
                "shadow_mode": self.shadow_mode_provider(),
                "should_speak": False,
                "would_send": False,
                "sent": False,
                "suppress_reasons": ["no_proposal" if proposal is None else _proposal_action(proposal)],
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
        response_id = _payload_id(response, None, "response_id")
        should_speak = _should_speak(response)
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
            should_speak=should_speak,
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
        should_speak = _should_speak(response)
        reply = _reply_text(response)
        response_id = _payload_id(response, None, "response_id")
        shadow_mode = self.shadow_mode_provider()
        suppress_reasons: list[str] = []
        would_send = bool(should_speak and reply)
        sent = False
        blocked_by_runtime_guard = False

        if not should_speak:
            suppress_reasons.append("should_speak_false")
        elif not reply:
            suppress_reasons.append("empty_reply")
            logger.warning("Cogbot response requested speech but returned an empty reply.")
        else:
            guard_decision = self.runtime_guard.check_send(
                channel_id=channel_id,
                proposal_id=proposal_id,
                discord_message_key=response_id,
            )
            if not guard_decision.allowed:
                blocked_by_runtime_guard = True
                suppress_reasons.extend(guard_decision.reasons)
                would_send = False
            elif shadow_mode:
                sent = False
            else:
                for chunk in chunk_reply(reply):
                    await send_func(chunk)
                if channel_id is not None:
                    self.runtime_guard.record_send(
                        channel_id=channel_id,
                        proposal_id=proposal_id,
                        discord_message_key=response_id,
                    )
                sent = True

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
            "shadow_mode": shadow_mode,
            "would_send": would_send,
            "sent": sent,
            "blocked_by_runtime_guard": blocked_by_runtime_guard,
            "suppress_reasons": suppress_reasons,
            "reply": reply,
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
            suppress_reasons=list(decision.get("suppress_reasons") or []),
            reply=_string_id(decision.get("reply")),
            error=_string_id(decision.get("error")),
        )


def _channel_send_func(channel: Any) -> SendFunc:
    async def send(message: str) -> Any:
        return await channel.send(message)

    return send


def _extract_proposal(payload: dict[str, Any]) -> dict[str, Any] | None:
    proposal = payload.get("proposal")
    if isinstance(proposal, dict):
        return proposal
    if payload.get("action") or payload.get("proposal_id") or payload.get("respond_request"):
        return payload
    return None


def _proposal_action(proposal: dict[str, Any]) -> str:
    return str(proposal.get("action") or proposal.get("type") or "respond").lower()


def _payload_id(
    payload: dict[str, Any],
    nested: dict[str, Any] | None,
    key: str,
) -> str | None:
    value = payload.get(key)
    if value is None and nested is not None:
        value = nested.get(key)
    return _string_id(value)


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
