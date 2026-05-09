from __future__ import annotations

import asyncio

import httpx

from discord_seo_yu.brain.cogbot_provider import CogbotProvider


def test_health_success() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        return httpx.Response(200, json={"ok": True, "provider": "cogbot"})

    provider = CogbotProvider("http://cogbot.test", transport=httpx.MockTransport(handler))

    assert asyncio.run(provider.health()) == {"ok": True, "provider": "cogbot"}


def test_observe_success() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/observe"
        return httpx.Response(200, json={"ok": True, "observation_id": "obs-1"})

    provider = CogbotProvider("http://cogbot.test", transport=httpx.MockTransport(handler))

    result = asyncio.run(provider.observe({"event_id": "m-1"}))

    assert result["observation_id"] == "obs-1"


def test_propose_success() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/ambient/propose"
        return httpx.Response(200, json={"proposal": {"proposal_id": "p-1", "action": "respond"}})

    provider = CogbotProvider("http://cogbot.test", transport=httpx.MockTransport(handler))

    result = asyncio.run(provider.propose({"channel_id": "c-1"}))

    assert result["proposal"]["proposal_id"] == "p-1"


def test_respond_success() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/respond"
        return httpx.Response(200, json={"should_speak": True, "reply": "hello", "response_id": "r-1"})

    provider = CogbotProvider("http://cogbot.test", transport=httpx.MockTransport(handler))

    result = asyncio.run(provider.respond({"respond_request_id": "req-1"}))

    assert result["should_speak"] is True
    assert result["reply"] == "hello"


def test_timeout_fallback() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timeout", request=request)

    provider = CogbotProvider("http://cogbot.test", transport=httpx.MockTransport(handler))

    result = asyncio.run(provider.respond({"respond_request_id": "req-1"}))

    assert result["fallback"] is True
    assert result["should_speak"] is False
    assert result["error"] == "cogbot request timed out"


def test_invalid_response_fallback() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=["not", "a", "dict"])

    provider = CogbotProvider("http://cogbot.test", transport=httpx.MockTransport(handler))

    result = asyncio.run(provider.propose({"channel_id": "c-1"}))

    assert result["fallback"] is True
    assert result["proposal"] is None
    assert result["action"] == "suppress"
