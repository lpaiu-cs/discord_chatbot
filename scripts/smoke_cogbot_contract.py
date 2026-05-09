from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.config import load_env_file
from discord_seo_yu.runtime.normalization import normalize_propose_result, normalize_respond_result


async def _main() -> int:
    parser = argparse.ArgumentParser(description="Smoke-check cogbot HTTP social brain contract.")
    parser.add_argument("--url", default=None, help="Cogbot base URL. Defaults to COGBOT_BRAIN_URL.")
    parser.add_argument("--env-file", default=".env")
    args = parser.parse_args()

    load_env_file(args.env_file)
    url = args.url or os.environ.get("COGBOT_BRAIN_URL") or "http://127.0.0.1:8000"
    if url.startswith("%") and url.endswith("%"):
        url = os.environ.get(url.strip("%"), url)
    provider = CogbotProvider(url)
    report: dict[str, object] = {"url": url, "discord_send": False, "steps": []}

    health = await provider.health()
    report["steps"].append({"endpoint": "/health", "result": health})
    if not health.get("ok"):
        report["ok"] = False
        report["failure_reason"] = health.get("error") or health.get("detail") or "health not ok"
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
        return 1

    event = {
        "platform": "discord",
        "event_type": "message_create",
        "event_id": "synthetic-smoke-message",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "workspace_id": "synthetic-guild",
        "channel_id": "synthetic-channel",
        "thread_id": None,
        "user": {"id": "synthetic-user", "display_name": "Smoke", "is_bot": False, "roles": [], "metadata": {}},
        "message": {
            "id": "synthetic-smoke-message",
            "content": "synthetic contract smoke",
            "reply_to_id": None,
            "attachments": [],
            "mentions": [],
            "metadata": {},
        },
        "metadata": {"is_dm": False, "is_mention": False, "message_type": "synthetic_smoke"},
    }
    observe = await provider.observe(event)
    report["steps"].append({"endpoint": "/observe", "result": observe})

    propose = await provider.propose(
        {
            "platform": "discord",
            "workspace_id": "synthetic-guild",
            "channel_id": "synthetic-channel",
            "thread_id": None,
            "route": "smoke",
        }
    )
    normalized_propose = normalize_propose_result(propose)
    report["steps"].append({"endpoint": "/ambient/propose", "result": propose})

    if normalized_propose.has_proposal and normalized_propose.proposal:
        respond = await provider.respond(
            {
                "respond_request_id": "synthetic-smoke-respond",
                "platform": "discord",
                "route": "smoke",
                "proposal": normalized_propose.proposal,
            }
        )
        normalized_respond = normalize_respond_result(respond)
        report["steps"].append(
            {
                "endpoint": "/respond",
                "result": respond,
                "should_speak": normalized_respond.should_speak,
            }
        )

    report["ok"] = True
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))
