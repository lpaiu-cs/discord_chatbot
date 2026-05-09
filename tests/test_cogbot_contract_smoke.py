from __future__ import annotations

import asyncio

import httpx

from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.runtime.normalization import normalize_propose_result, normalize_respond_result


def test_fake_http_contract_health_observe_propose_respond() -> None:
    calls: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/health":
            return httpx.Response(200, json={"ok": True, "ambient_mode": "full"})
        if request.url.path == "/observe":
            return httpx.Response(200, json={"ok": True, "observation_id": "obs-1"})
        if request.url.path == "/ambient/propose":
            return httpx.Response(200, json={"proposal": {"proposal_id": "p-1", "action": "respond"}})
        if request.url.path == "/respond":
            return httpx.Response(200, json={"should_speak": False, "reply": "", "response_id": "r-1"})
        return httpx.Response(404)

    provider = CogbotProvider("http://cogbot.test", transport=httpx.MockTransport(handler))

    async def run() -> None:
        assert (await provider.health())["ok"] is True
        assert (await provider.observe({"event_id": "m-1"}))["observation_id"] == "obs-1"
        proposal = normalize_propose_result(await provider.propose({"channel_id": "c-1"}))
        assert proposal.has_proposal is True
        response = normalize_respond_result(await provider.respond({"proposal": proposal.proposal}))
        assert response.should_speak is False

    asyncio.run(run())
    assert calls == ["/health", "/observe", "/ambient/propose", "/respond"]


def test_invalid_response_normalizes_to_no_send() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"reply": "missing should_speak"})

    provider = CogbotProvider("http://cogbot.test", transport=httpx.MockTransport(handler))
    result = normalize_respond_result(asyncio.run(provider.respond({"respond_request_id": "req"})))

    assert result.malformed is True
    assert result.should_speak is False
