param(
    [string]$ConfigPath = (Join-Path $env:USERPROFILE ".codex\config.toml"),
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$configDir = Split-Path -Parent $ConfigPath
if (-not (Test-Path -LiteralPath $configDir)) {
    New-Item -ItemType Directory -Force -Path $configDir | Out-Null
}

$lines = @()
if (Test-Path -LiteralPath $ConfigPath) {
    $lines = @(Get-Content -Encoding UTF8 -LiteralPath $ConfigPath)
}

$filtered = @()
$skip = $false
foreach ($line in $lines) {
    if ($line -match '^\[(.+)\]\s*$') {
        $section = $Matches[1]
        $skip = ($section -eq "mcp_servers.mcp-browser") -or
            ($section -eq "mcp_servers.mcp-browser.env")
    }
    if (-not $skip) {
        $filtered += $line
    }
}

while (($filtered.Count -gt 0) -and ($filtered[$filtered.Count - 1].Trim() -eq "")) {
    $filtered = @($filtered[0..($filtered.Count - 2)])
}

$cacheDir = "$ProjectRoot/.uv-cache"
$mainPath = "$ProjectRoot/main.py"
$block = @(
    "",
    "[mcp_servers.mcp-browser]",
    'command = "uv"',
    'type = "stdio"',
    'enabled = true',
    "args = [",
    '    "run",',
    '    "--project",',
    "    '$ProjectRoot',",
    '    "python",',
    "    '$mainPath',",
    '    "--stdio",',
    "]",
    "",
    "[mcp_servers.mcp-browser.env]",
    "UV_CACHE_DIR = '$cacheDir'",
    'PYTHONUTF8 = "1"'
)

$next = @($filtered + $block)
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllLines($ConfigPath, $next, $utf8NoBom)
Write-Output "[OK] mcp-browser configured in $ConfigPath"
