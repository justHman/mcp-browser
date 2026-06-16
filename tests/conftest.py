"""Shared test infrastructure — session-scoped CloakBrowser + run_tool helper.

All logs go to .runtime/test_logs/
Snapshots overwrite .runtime/snapshot/outputs.txt
Screenshots append to .runtime/screenshots/
Workflows append to workflows/
"""

from __future__ import annotations

import asyncio
import datetime
import http.server
import json
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from mcp_browser.services.browser import BrowserService
from mcp_browser.config import AppConfig

# ── Paths ──

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
DUMMY_FILE = FIXTURES_DIR / "dummy_upload.txt"
TEST_LOG_DIR = PROJECT_ROOT / ".runtime" / "test_logs"
SNAPSHOT_DIR = PROJECT_ROOT / ".runtime" / "snapshot"
SCREENSHOT_DIR = PROJECT_ROOT / ".runtime" / "screenshots"
WORKFLOW_DIR = PROJECT_ROOT / "workflows"

# Ensure dirs exist
for d in [TEST_LOG_DIR, SNAPSHOT_DIR, SCREENSHOT_DIR, WORKFLOW_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ── Log file ──

_log_path = TEST_LOG_DIR / f"log_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
_log_lines: list[str] = []
_artifacts: list[tuple[str, str]] = []  # (label, path)


def _log(msg: str) -> None:
    _log_lines.append(msg)
    print(msg)


def log_artifact(label: str, path: str | Path) -> None:
    """Register an artifact produced during tests."""
    p = str(path)
    _artifacts.append((label, p))
    _log(f"    artifact: {p}")


def _flush_log() -> None:
    # Always include session-level paths
    log_artifact("test_log", _log_path)
    log_artifact("profile_dir", PROJECT_ROOT / ".runtime" / "profiles" / "test")

    if _artifacts:
        _log_lines.append("\n" + "=" * 60)
        _log_lines.append("  ARTIFACTS SUMMARY")
        _log_lines.append("=" * 60)
        for label, path in _artifacts:
            _log_lines.append(f"  [{label:<14}] {path}")
        _log_lines.append("=" * 60)
        # Also print to console
        print("\n" + "=" * 60)
        print("  ARTIFACTS SUMMARY")
        print("=" * 60)
        for label, path in _artifacts:
            print(f"  [{label:<14}] {path}")
        print("=" * 60)
    _log_path.write_text("\n".join(_log_lines), encoding="utf-8")


# ── run_tool helper ──

# How long to pause after each tool call so you can observe in the browser.
# Set to 0 to go max speed. 0.5s is comfortable for eye-tracking.
TOOL_SLEEP: float = 0.5


async def run_tool(
    service: BrowserService,
    tool: str,
    args: dict[str, Any],
    *,
    label: str = "",
    sleep: float | None = None,
) -> dict[str, Any]:
    """Dispatch a tool, log [tool][input][output][status+time], then sleep."""
    tag = label or tool
    t0 = time.perf_counter()
    try:
        result = await service.dispatch(tool, args)
        elapsed = time.perf_counter() - t0
        inp_str = str(args)[:120]
        out_str = str(result)[:200]
        _log(f"\n  [{tag}]")
        _log(f"    input:  {inp_str}")
        _log(f"    output: {out_str}")
        _log(f"    status: PASSED ({elapsed:.2f}s)")
        await asyncio.sleep(sleep if sleep is not None else TOOL_SLEEP)
        return result
    except Exception as exc:
        elapsed = time.perf_counter() - t0
        _log(f"\n  [{tag}]")
        _log(f"    input:  {str(args)[:120]}")
        _log(f"    error:  {exc}")
        _log(f"    status: FAILED ({elapsed:.2f}s)")
        await asyncio.sleep(sleep if sleep is not None else TOOL_SLEEP)
        raise


# ── Local HTTP server for test_page.html ──

class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(FIXTURES_DIR), **kw)

    def log_message(self, *_a):
        pass  # suppress console noise


def _start_server() -> tuple[http.server.HTTPServer, int]:
    srv = http.server.HTTPServer(("127.0.0.1", 0), _QuietHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, port


# ── Fixtures ──

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def local_server():
    srv, port = _start_server()
    url = f"http://127.0.0.1:{port}/test_page.html"
    yield url
    srv.shutdown()


@pytest.fixture(scope="session")
async def service(local_server: str):
    """Launch CloakBrowser once for entire test session."""
    cfg = AppConfig(
        browser={
            "headless": False,
            "profile_dir": str(PROJECT_ROOT / ".runtime" / "profiles" / "test"),
            "humanize": True,
            "human_preset": "default",
            "debug_cursor": True,
            "locale": "vi-VN",
            "timezone": "Asia/Ho_Chi_Minh",
            "languages": ["vi-VN", "vi", "en-US", "en"],
            "viewport_width": 960,
            "viewport_height": 540,
        },
        recording={
            "video_enabled": True,
            "video_dir": str(PROJECT_ROOT / ".runtime" / "recordings"),
            "screenshot_dir": str(PROJECT_ROOT / ".runtime" / "screenshots"),
        },
        security={
            "run_js_enabled": True,
            "init_script_enabled": True,
            "upload_allowed_roots": [str(PROJECT_ROOT)],
        },
    )
    svc = BrowserService(cfg)
    await svc.dispatch("browser", {"action": "launch"})

    # Navigate to test page on default tab
    await svc.dispatch("page", {"action": "navigate", "url": local_server, "tab_id": "1"})
    await asyncio.sleep(1)

    yield svc

    # Teardown — close all sessions
    _flush_log()
    try:
        await svc.dispatch("browser", {"action": "close"})
    except Exception:
        pass


@pytest.fixture(scope="session")
def tab_id():
    return "1"


@pytest.fixture(scope="session")
def test_page_url(local_server: str):
    return local_server
