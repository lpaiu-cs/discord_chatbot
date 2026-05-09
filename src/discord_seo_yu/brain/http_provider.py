from __future__ import annotations

from dataclasses import asdict
from typing import Any

import httpx

from discord_seo_yu.brain.base import BrainProvider
from discord_seo_yu.brain.types import BrainHealth, BrainRequest, BrainResponse


class HttpBrainProvider(BrainProvider):
    name = "http"

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    async def health(self) -> BrainHealth:
        try:
            async with self._client() as client:
                response = await client.get(f"{self.base_url}/health")
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            return BrainHealth(ok=False, provider=self.name, detail=str(exc))

        if not isinstance(payload, dict):
            return BrainHealth(ok=False, provider=self.name, detail="invalid health response")

        ok = payload.get("ok", True)
        return BrainHealth(
            ok=bool(ok),
            provider=str(payload.get("provider") or self.name),
            detail=_optional_str(payload.get("detail")),
        )

    async def chat(self, request: BrainRequest) -> BrainResponse:
        try:
            async with self._client() as client:
                response = await client.post(f"{self.base_url}/chat", json=asdict(request))
                response.raise_for_status()
                payload = response.json()
        except httpx.TimeoutException as exc:
            return _fallback_response("brain backend timed out", exc)
        except (httpx.HTTPError, ValueError) as exc:
            return _fallback_response("brain backend unavailable", exc)

        if not isinstance(payload, dict):
            return _fallback_response("brain backend returned invalid response")

        reply = payload.get("reply")
        if not isinstance(reply, str) or not reply.strip():
            return _fallback_response("brain backend returned no reply")

        debug = payload.get("debug")
        raw = payload.get("raw")
        return BrainResponse(
            reply=reply,
            debug=debug if isinstance(debug, dict) else {"provider": self.name},
            raw=raw if isinstance(raw, dict) else None,
        )

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=self.timeout_seconds,
            transport=self._transport,
        )


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _fallback_response(reason: str, exc: BaseException | None = None) -> BrainResponse:
    debug: dict[str, Any] = {"provider": "http", "fallback": True, "reason": reason}
    if exc is not None:
        debug["error_type"] = type(exc).__name__
    return BrainResponse(
        reply="Brain backend is unavailable. Please try again later.",
        debug=debug,
        raw=None,
    )
