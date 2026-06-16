"""mcp-browser CLI — production entry point.

Subcommands:
    serve       Start the MCP server (default)
    tools       List registered tools
    config      Show active configuration
    setup       Configure MCP for antigravity/codex/vscode/all
    doctor      Run health checks
    version     Show version
"""

from __future__ import annotations

import argparse
import json
import sys
import logging
from pathlib import Path

import structlog

from mcp_browser import __version__

# Configure structlog and logging to always use stderr to protect MCP stdio protocol
logging.basicConfig(level=logging.INFO, stream=sys.stderr)
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(colors=False)
    ],
    logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="mcp-browser",
        description="CloakBrowser-powered MCP automation server",
    )
    parser.add_argument("-V", "--version", action="version", version=f"mcp-browser {__version__}")

    sub = parser.add_subparsers(dest="command")

    # serve (default)
    p_serve = sub.add_parser("serve", help="Start MCP server (default)")
    p_serve.add_argument("--transport", choices=["stdio", "http", "sse"], default="stdio")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)

    # tools
    sub.add_parser("tools", help="List all 16 registered tools")

    # config
    sub.add_parser("config", help="Show active configuration as JSON")

    # setup
    p_setup = sub.add_parser("setup", help="Configure MCP for a client")
    p_setup.add_argument("target", choices=["antigravity", "codex", "vscode", "all"])
    p_setup.add_argument("--dry-run", action="store_true", help="Print config without writing")

    # doctor
    sub.add_parser("doctor", help="Check CloakBrowser + dependencies")

    args = parser.parse_args(argv)

    # Default to serve if no subcommand
    cmd = args.command or "serve"

    if cmd == "serve":
        _cmd_serve(args)
    elif cmd == "tools":
        _cmd_tools()
    elif cmd == "config":
        _cmd_config()
    elif cmd == "setup":
        _cmd_setup(args)
    elif cmd == "doctor":
        _cmd_doctor()


def _cmd_serve(args: argparse.Namespace) -> None:
    from mcp_browser.mcp_app import create_mcp_app

    app = create_mcp_app()
    transport = getattr(args, "transport", "stdio")

    if transport == "stdio":
        app.run(transport="stdio")
    else:
        host = getattr(args, "host", "127.0.0.1")
        port = getattr(args, "port", 8765)
        app.run(transport=transport, host=host, port=port)


def _cmd_tools() -> None:
    from mcp_browser.tools.registry import ToolRegistry

    reg = ToolRegistry.default()
    print(f"\n  mcp-browser -- {reg.count()} tools\n")
    for spec in reg.all_specs():
        actions = ", ".join(spec.actions) if spec.actions else "-"
        batch = "Y" if spec.allowed_in_batch else "N"
        print(f"  {spec.name:<16} [{spec.category}]  batch={batch}")
        print(f"    {spec.description}")
        if spec.actions:
            print(f"    actions: {actions}")
        print()


def _cmd_config() -> None:
    from mcp_browser.config import load_config

    cfg = load_config()
    print(json.dumps(cfg.model_dump(mode="json"), indent=2))


def _cmd_setup(args: argparse.Namespace) -> None:
    target = args.target
    dry_run = args.dry_run
    project_dir = str(Path.cwd())
    # Use forward slashes for TOML compatibility
    project_dir_fwd = project_dir.replace("\\", "/")
    configs_generated = []

    if sys.platform == "win32":
        python_exe = f"{project_dir_fwd}/.venv/Scripts/python.exe"
    else:
        python_exe = f"{project_dir_fwd}/.venv/bin/python"

    if target in ("vscode", "all"):
        path = Path.cwd().parent / ".vscode" / "mcp.json"
        data = {
            "servers": {
                "mcp-browser": {
                    "type": "stdio",
                    "command": python_exe,
                    "args": ["-m", "mcp_browser", "serve"],
                    "env": {
                        "PYTHONUTF8": "1",
                        "PYTHONPATH": f"{project_dir_fwd}/src"
                    },
                }
            }
        }
        _write_json_config(path, data, dry_run)
        configs_generated.append(str(path))

    if target in ("antigravity", "all"):
        path = Path.home() / ".gemini" / "antigravity" / "mcp_config.json"
        data = {
            "mcpServers": {
                "mcp-browser": {
                    "command": python_exe,
                    "args": ["-m", "mcp_browser", "serve"],
                    "env": {
                        "PYTHONUTF8": "1",
                        "PYTHONPATH": f"{project_dir_fwd}/src"
                    },
                }
            }
        }
        _write_json_config(path, data, dry_run)
        configs_generated.append(str(path))

    if target in ("codex", "all"):
        path = Path.home() / ".codex" / "config.toml"
        toml_block = f"""
[mcp_servers.mcp-browser]
command = "{python_exe}"
type = "stdio"
enabled = true
args = [
    "-m",
    "mcp_browser",
    "serve"
]

[mcp_servers.mcp-browser.env]
PYTHONUTF8 = "1"
PYTHONPATH = "{project_dir_fwd}/src"
"""
        _write_toml_config(path, "mcp_servers.mcp-browser", toml_block.strip(), dry_run)
        configs_generated.append(str(path))

    print(f"\n  [OK] Setup complete for: {target}")
    for p in configs_generated:
        label = "[dry-run] " if dry_run else ""
        print(f"    {label}{p}")
    print(f"\n  CLI hint: {python_exe} -m mcp_browser serve")


def _write_json_config(path: Path, data: dict, dry_run: bool) -> None:
    if dry_run:
        print(f"\n  [dry-run] Would write to {path}:")
        print(json.dumps(data, indent=2))
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = {}
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    for key, val in data.items():
        if key not in existing:
            existing[key] = val
        elif isinstance(existing[key], dict) and isinstance(val, dict):
            existing[key].update(val)
        else:
            existing[key] = val
    path.write_text(json.dumps(existing, indent=2), encoding="utf-8")


def _write_toml_config(path: Path, section_key: str, toml_block: str, dry_run: bool) -> None:
    if dry_run:
        print(f"\n  [dry-run] Would append to {path}:")
        print(toml_block)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    content = ""
    if path.exists():
        content = path.read_text(encoding="utf-8")
    # Remove old mcp-browser section if exists
    lines = content.split("\n")
    new_lines = []
    skip = False
    for line in lines:
        if line.strip().startswith("[mcp_servers.mcp-browser"):
            skip = True
            continue
        if skip and line.strip().startswith("[") and "mcp-browser" not in line:
            skip = False
        if not skip:
            new_lines.append(line)
    content = "\n".join(new_lines).rstrip() + "\n\n" + toml_block + "\n"
    path.write_text(content, encoding="utf-8")


def _cmd_doctor() -> None:
    import shutil

    print("\n  mcp-browser doctor\n")

    print(f"  Python:        {sys.version.split()[0]} [OK]")

    try:
        import cloakbrowser
        ver = getattr(cloakbrowser, "__version__", "installed")
        print(f"  CloakBrowser:  {ver} [OK]")
    except ImportError:
        print("  CloakBrowser:  NOT FOUND [FAIL]")

    try:
        from importlib.metadata import version as pkg_version
        pw_ver = pkg_version("playwright")
        print(f"  Playwright:    {pw_ver} [OK]")
    except ImportError:
        print("  Playwright:    NOT FOUND [FAIL]")

    try:
        from readability import Document
        print("  readability:   installed [OK]")
    except ImportError:
        print("  readability:   NOT FOUND [FAIL]")

    try:
        import markdownify
        print("  markdownify:   installed [OK]")
    except ImportError:
        print("  markdownify:   NOT FOUND [FAIL]")

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        import subprocess
        try:
            ver = subprocess.check_output([ffmpeg, "-version"], text=True).split("\n")[0].split(" ")[2]
            print(f"  ffmpeg:        {ver} [OK]")
        except Exception:
            print(f"  ffmpeg:        found [OK]")
    else:
        print("  ffmpeg:        NOT FOUND (video finalize disabled)")

    print()


if __name__ == "__main__":
    main()
