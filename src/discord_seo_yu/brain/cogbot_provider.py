from __future__ import annotations

from typing import Any

import httpx

from discord_seo_yu.brain.cogbot_types import (
    CogbotResponsePayload,
    ObservationEventPayload,
    ProposeScopePayload,
    RespondRequestPayload,
)


class CogbotProvider:
    name = "cogbot"

    def __init__(
        self,
        base_url: str,
        *,
        health_timeout_seconds: float = 5.0,
        observe_timeout_seconds: float = 10.0,
        propose_timeout_seconds: float = 10.0,
        respond_timeout_seconds: float = 45.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.health_timeout_seconds = health_timeout_seconds
        self.observe_timeout_seconds = observe_timeout_seconds
        self.propose_timeout_seconds = propose_timeout_seconds
        self.respond_timeout_seconds = respond_timeout_seconds
        self._transport = transport

    async def health(self) -> CogbotResponsePayload:
        return await self._request(
            "GET",
            "/health",
            timeout_seconds=self.health_timeout_seconds,
            fallback_kind="health",
        )

    async def observe(self, event: ObservationEventPayload) -> CogbotResponsePayload:
        return await self._request(
            "POST",
            "/observe",
            json=event,
            timeout_seconds=self.observe_timeout_seconds,
            fallback_kind="observe",
        )

    async def propose(self, scope: ProposeScopePayload) -> CogbotResponsePayload:
        return await self._request(
            "POST",
            "/ambient/propose",
            json=scope,
            timeout_seconds=self.propose_timeout_seconds,
            fallback_kind="propose",
        )

    async def respond(self, request: RespondRequestPayload) -> CogbotResponsePayload:
        return await self._request(
            "POST",
            "/respond",
            json=request,
            timeout_seconds=self.respond_timeout_seconds,
            fallback_kind="respond",
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        timeout_seconds: float,
        fallback_kind: str,
        json: dict[str, Any] | None = None,
    ) -> CogbotResponsePayload:
        try:
            async with self._client(timeout_seconds) as client:
                response = await client.request(method, f"{self.base_url}{path}", json=json)
                response.raise_for_status()
                payload = response.json()
        except httpx.TimeoutException as exc:
            return _fallback_payload(fallback_kind, "cogbot request timed out", exc)
        except (httpx.HTTPError, ValueError) as exc:
            return _fallback_payload(fallback_kind, "cogbot request failed", exc)

        if not isinstance(payload, dict):
            return _fallback_payload(fallback_kind, "cogbot returned invalid response")
        return payload

    def _client(self, timeout_seconds: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=timeout_seconds, transport=self._transport)


def _fallback_payload(
    kind: str,
    reason: str,
    exc: BaseException | None = None,
) -> CogbotResponsePayload:
    payload: CogbotResponsePayload = {
        "ok": False,
        "provider": "cogbot",
        "fallback": True,
        "error": reason,
    }
    if exc is not None:
        payload["error_type"] = type(exc).__name__
    if kind == "observe":
        payload["observed"] = False
    elif kind == "propose":
        payload["proposal"] = None
        payload["action"] = "suppress"
    elif kind == "respond":
        payload["should_speak"] = False
        payload["reply"] = ""
    return payload
