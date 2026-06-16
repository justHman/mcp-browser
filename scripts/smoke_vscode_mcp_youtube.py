from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import socket
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


WORKSPACE = Path(__file__).resolve().parents[2]
PROJECT = WORKSPACE / "mcp_browser_super_plan"
MCP_CONFIG = WORKSPACE / ".vscode" / "mcp.json"


async def run_youtube_smoke(*, query: str, headless: bool) -> dict[str, Any]:
    server = _load_vscode_server_config()
    chrome = _chrome_path()
    profile_dir = Path(tempfile.mkdtemp(prefix="mcp-browser-youtube-profile-"))
    port = _free_port()
    result: dict[str, Any] = {"ok": False, "profile_dir": str(profile_dir), "port": port}

    try:
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                result["tool_count"] = len(tools.tools)

                launch = await _call(
                    session,
                    "browser_launch",
                    {
                        "adapter": "chromium",
                        "executable_path": str(chrome),
                        "profile_dir": str(profile_dir),
                        "remote_debugging_port": port,
                        "startup_timeout_s": 30,
                        "headless": headless,
                        "url": "https://www.youtube.com",
                        "extra_args": [
                            "--disable-default-apps",
                            "--disable-popup-blocking",
                        ],
                    },
                )
                session_id = str(launch["session_id"])
                search = await _call(
                    session,
                    "wait_for_selector",
                    {
                        "session_id": session_id,
                        "selector": 'input[name="search_query"]',
                        "timeout_s": 30,
                    },
                )
                search_ref = search["node"]["ref"]
                await _call(
                    session,
                    "fill",
                    {"session_id": session_id, "ref": search_ref, "value": query},
                )
                button = await _call(
                    session,
                    "wait_for_selector",
                    {
                        "session_id": session_id,
                        "selector": 'button#search-icon-legacy, ytd-searchbox button, button[aria-label="Search"]',
                        "timeout_s": 15,
                    },
                )
                await _call(
                    session,
                    "click",
                    {"session_id": session_id, "ref": button["node"]["ref"]},
                )
                await _call(
                    session,
                    "press_key",
                    {"session_id": session_id, "key": "Enter"},
                )
                await asyncio.sleep(2.0)
                after_submit = await _call(session, "get_url", {"session_id": session_id})
                fallback_used = "results" not in str(after_submit.get("url", ""))
                if fallback_used:
                    await _call(
                        session,
                        "navigate",
                        {
                            "session_id": session_id,
                            "url": f"https://www.youtube.com/results?search_query={quote_plus(query)}",
                        },
                    )
                results_selector_found = True
                try:
                    await _call(
                        session,
                        "wait_for_selector",
                        {
                            "session_id": session_id,
                            "selector": "ytd-video-renderer, a#video-title, video",
                            "timeout_s": 30,
                        },
                    )
                except RuntimeError:
                    results_selector_found = False
                    await _call(
                        session,
                        "wait_for_selector",
                        {
                            "session_id": session_id,
                            "selector": "body",
                            "timeout_s": 10,
                        },
                    )
                current = await _call(session, "get_url", {"session_id": session_id})
                await _call(session, "browser_close", {"session_id": session_id})

                if "youtube.com" not in str(current["url"]):
                    raise RuntimeError(f"Expected YouTube URL, got {current['url']}")
                result.update(
                    {
                        "ok": True,
                        "session_id": session_id,
                        "url": current["url"],
                        "after_submit_url": after_submit["url"],
                        "query": query,
                        "headless": headless,
                        "fallback_used": fallback_used,
                        "results_selector_found": results_selector_found,
                    }
                )
                return result
    finally:
        shutil.rmtree(profile_dir, ignore_errors=True)


async def _call(
    session: ClientSession,
    name: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    result = await session.call_tool(name, {"arguments": payload})
    if result.isError:
        text = "\n".join(getattr(item, "text", "") for item in result.content)
        raise RuntimeError(f"{name} failed: {text}")
    if not isinstance(result.structuredContent, dict):
        raise RuntimeError(f"{name} did not return structured content")
    return result.structuredContent


def _load_vscode_server_config() -> StdioServerParameters:
    data = json.loads(MCP_CONFIG.read_text(encoding="utf-8"))
    server = data["servers"]["mcp-browser-super-plan"]
    env = {
        key: _expand_workspace(value)
        for key, value in server.get("env", {}).items()
    }
    return StdioServerParameters(
        command=_expand_workspace(server["command"]),
        args=[_expand_workspace(value) for value in server.get("args", [])],
        env=env,
        cwd=str(WORKSPACE),
    )


def _expand_workspace(value: str) -> str:
    return value.replace("${workspaceFolder}", str(WORKSPACE))


def _chrome_path() -> Path:
    candidates = []
    if os.environ.get("CHROME_PATH"):
        candidates.append(Path(os.environ["CHROME_PATH"]))
    candidates.extend(
        [
        Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
        Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
        ]
    )
    for candidate in candidates:
        if candidate and candidate.exists():
            return candidate
    raise FileNotFoundError("Chrome executable was not found; set CHROME_PATH.")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="OpenAI")
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()
    result = asyncio.run(run_youtube_smoke(query=args.query, headless=args.headless))
    print(json.dumps(result, indent=2))
    if not result["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
