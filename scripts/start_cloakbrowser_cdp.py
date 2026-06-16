from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any


PROJECT = Path(__file__).resolve().parents[1]


def _wait_cdp_endpoint(*, port: int, timeout_s: float) -> str:
    url = f"http://127.0.0.1:{port}/json/version"
    deadline = time.monotonic() + timeout_s
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                payload = json.loads(response.read().decode("utf-8"))
            ws_endpoint = payload.get("webSocketDebuggerUrl")
            if isinstance(ws_endpoint, str) and ws_endpoint:
                return ws_endpoint
        except Exception as exc:  # noqa: BLE001 - CDP endpoint is expected to race startup.
            last_error = exc
        time.sleep(0.2)
    raise TimeoutError(f"Timed out waiting for {url}: {last_error}")


async def _run(args: argparse.Namespace) -> None:
    os.environ.setdefault(
        "CLOAKBROWSER_CACHE_DIR",
        str(PROJECT / ".runtime" / "cloakbrowser-cache"),
    )
    from cloakbrowser import launch_persistent_context_async

    profile_dir = Path(args.profile_dir)
    profile_dir.mkdir(parents=True, exist_ok=True)
    launch_args = [
        f"--remote-debugging-port={args.port}",
        "--remote-allow-origins=*",
        "--disable-default-apps",
        "--disable-popup-blocking",
    ]
    context = await launch_persistent_context_async(
        user_data_dir=str(profile_dir),
        headless=args.headless,
        args=launch_args,
        timezone=args.timezone,
        locale=args.locale,
        humanize=args.humanize,
        human_preset=args.human_preset,
        viewport={"width": args.width, "height": args.height},
    )
    try:
        page = await context.new_page()
        await page.goto(args.url)
        ws_endpoint = _wait_cdp_endpoint(
            port=args.port,
            timeout_s=args.startup_timeout_s,
        )
        print(
            json.dumps(
                {
                    "ok": True,
                    "adapter": "cloakbrowser",
                    "attach_adapter": "chromium",
                    "profile_dir": str(profile_dir),
                    "cdp_http_endpoint": f"http://127.0.0.1:{args.port}",
                    "ws_endpoint": ws_endpoint,
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        if args.hold_s > 0:
            await asyncio.sleep(args.hold_s)
        else:
            while True:
                await asyncio.sleep(3600)
    finally:
        await context.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9242)
    parser.add_argument(
        "--profile-dir",
        default=str(PROJECT / ".runtime" / "profiles" / "cloak-cdp-external"),
    )
    parser.add_argument("--url", default="about:blank")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--humanize", action="store_true")
    parser.add_argument("--human-preset", default="default")
    parser.add_argument("--locale", default="vi-VN")
    parser.add_argument("--timezone", default="Asia/Ho_Chi_Minh")
    parser.add_argument("--width", type=int, default=1366)
    parser.add_argument("--height", type=int, default=768)
    parser.add_argument("--startup-timeout-s", type=float, default=30.0)
    parser.add_argument(
        "--hold-s",
        type=float,
        default=0.0,
        help="Keep the browser alive for this many seconds; 0 means until interrupted.",
    )
    args = parser.parse_args()
    try:
        asyncio.run(_run(args))
    except KeyboardInterrupt:
        pass
    except Exception as exc:  # noqa: BLE001 - CLI should expose concise startup failures.
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
