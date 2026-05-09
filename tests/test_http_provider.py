from __future__ import annotations

import asyncio

import httpx

from discord_seo_yu.brain.http_provider import HttpBrainProvider
from tests.test_jsonl_logger import _request


def test_health_success() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        return httpx.Response(200, json={"ok": True, "provider": "external", "detail": "ready"})

    provider = HttpBrainProvider(
        "http://brain.test",
        transport=httpx.MockTransport(handler),
    )

    health = asyncio.run(provider.health())

    assert health.ok is True
    assert health.provider == "external"
    assert health.detail == "ready"


def test_chat_success() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/chat"
        payload = await request.aread()
        assert b"secret prompt" in payload
        return httpx.Response(200, json={"reply": "hello", "debug": {"ok": True}, "raw": {"x": 1}})

    provider = HttpBrainProvider(
        "http://brain.test",
        transport=httpx.MockTransport(handler),
    )

    response = asyncio.run(provider.chat(_request()))

    assert response.reply == "hello"
    assert response.debug == {"ok": True}
    assert response.raw == {"x": 1}


def test_timeout_fallback() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timeout", request=request)

    provider = HttpBrainProvider(
        "http://brain.test",
        transport=httpx.MockTransport(handler),
    )

    response = asyncio.run(provider.chat(_request()))

    assert "unavailable" in response.reply.lower()
    assert response.debug["fallback"] is True
    assert response.debug["reason"] == "brain backend timed out"


def test_invalid_response_fallback() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"debug": {"missing": "reply"}})

    provider = HttpBrainProvider(
        "http://brain.test",
        transport=httpx.MockTransport(handler),
    )

    response = asyncio.run(provider.chat(_request()))

    assert "unavailable" in response.reply.lower()
    assert response.debug["fallback"] is True
