from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.config import BotConfig, load_env_file
from discord_seo_yu.runtime.preflight import run_full_mode_preflight


async def _main() -> int:
    parser = argparse.ArgumentParser(description="Validate full-mode cogbot preflight without Discord I/O.")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--no-discord", action="store_true", help="Do not require a Discord token.")
    args = parser.parse_args()

    load_env_file(args.env_file)
    config = BotConfig.from_env(require_token=not args.no_discord)
    provider = CogbotProvider(
        config.cogbot_brain_url,
        health_timeout_seconds=config.cogbot_health_timeout_seconds,
        observe_timeout_seconds=config.cogbot_observe_timeout_seconds,
        propose_timeout_seconds=config.cogbot_propose_timeout_seconds,
        respond_timeout_seconds=config.cogbot_respond_timeout_seconds,
    )
    result = await run_full_mode_preflight(config, provider, require_token=not args.no_discord)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))
