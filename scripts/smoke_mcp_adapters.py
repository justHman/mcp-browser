from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from mcp_browser.mcp_app import create_mcp_app


ADAPTER_ENDPOINTS = {
    "chromium": "memory://chromium-smoke",
    "cloakbrowser": "memory://cloak-smoke",
    "extension": "extension://relay/ext-smoke",
}


async def run_smoke(adapters: list[str]) -> dict[str, Any]:
    app = create_mcp_app(start_extension_rendezvous=False)
    results: list[dict[str, Any]] = []
    for adapter in adapters:
        attach = _structured(
            await app.call_tool(
                "browser_attach",
                {
                    "arguments": {
                        "adapter": adapter,
                        "ws_endpoint": ADAPTER_ENDPOINTS[adapter],
                    }
                },
            )
        )
        session_id = attach["session_id"]
        snapshot = _structured(
            await app.call_tool("snapshot", {"arguments": {"session_id": session_id}})
        )
        status = _structured(
            await app.call_tool(
                "browser_status",
                {"arguments": {"session_id": session_id}},
            )
        )
        await app.call_tool("browser_close", {"arguments": {"session_id": session_id}})
        results.append(
            {
                "adapter": adapter,
                "session_id": session_id,
                "tab_id": status["default_tab_id"],
                "node_count": len(snapshot["nodes"]),
                "extension_relay_mode": attach.get("extension_relay_mode"),
            }
        )
    return {"ok": True, "adapters": results}


def _structured(result: Any) -> dict[str, Any]:
    if isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], dict):
        return result[1]
    if isinstance(result, dict):
        return result
    raise TypeError(f"Expected structured tool result, got {type(result).__name__}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--adapters",
        nargs="+",
        choices=sorted(ADAPTER_ENDPOINTS),
        default=["chromium", "cloakbrowser", "extension"],
    )
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run_smoke(args.adapters)), indent=2))


if __name__ == "__main__":
    main()
