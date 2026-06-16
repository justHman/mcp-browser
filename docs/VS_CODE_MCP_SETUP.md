# VS Code MCP Setup

Setup guide for using `mcp-browser` with VS Code Copilot Chat.

## Automatic Setup

```powershell
cd mcp_browser_super_plan
uv run mcp-browser setup vscode
```

This writes `../.vscode/mcp.json` with the correct paths.

## Manual Config

Create or edit `<workspace>/.vscode/mcp.json`:

```json
{
  "servers": {
    "mcp-browser": {
      "type": "stdio",
      "command": "${workspaceFolder}/mcp_browser_super_plan/.venv/Scripts/python.exe",
      "args": [
        "-m",
        "mcp_browser",
        "serve"
      ],
      "env": {
        "PYTHONUTF8": "1",
        "PYTHONPATH": "${workspaceFolder}/mcp_browser_super_plan/src"
      }
    }
  }
}
```

Restart VS Code after changing MCP config.

## Verify

After restart, run in Copilot Chat:

```
@mcp-browser browser(action=status)
```

Or run the CLI health check:

```powershell
cd mcp_browser_super_plan
uv run mcp-browser doctor
```

## CloakBrowser Profile

CloakBrowser creates its own profiles in `.runtime/profiles/`.
Do not point it at an active Chrome profile — Chrome locks active profiles.

For existing Chrome profiles, use `chrome://version` → `Profile Path` to find
the correct `user-data-dir` and `profile-directory` values.
