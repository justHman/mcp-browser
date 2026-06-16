"""Real browser tests for all 16 MCP tools.

Every test hits a REAL CloakBrowser — no mocks.
Output format: [tool.action] input / output / PASSED (time)
"""

import asyncio
from pathlib import Path

import pytest
from mcp_browser.services.browser import BrowserService
from conftest import run_tool, log_artifact, PROJECT_ROOT, DUMMY_FILE

# ═══════════════════════════════════════════════════════════
# Tool 1: browser — launch, status, list
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_01_browser_status(service: BrowserService):
    r = await run_tool(service, "browser", {"action": "status"}, label="browser.status")
    assert r["launched"] is True

@pytest.mark.asyncio
async def test_02_browser_list(service: BrowserService):
    r = await run_tool(service, "browser", {"action": "list"}, label="browser.list")
    assert len(r["sessions"]) >= 1

@pytest.mark.asyncio
async def test_03_viewport_960x540(service: BrowserService, tab_id: str):
    r = await run_tool(service, "viewport", {"action": "get", "tab_id": tab_id}, label="viewport.get")
    assert r["width"] == 960
    assert r["height"] == 540

# ═══════════════════════════════════════════════════════════
# Tool 2: tabs — new, list, switch, close
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_04_tabs_list(service: BrowserService):
    r = await run_tool(service, "tabs", {"action": "list"}, label="tabs.list")
    assert r["count"] >= 1

@pytest.mark.asyncio
async def test_05_tabs_new_switch_close(service: BrowserService):
    # New tab
    r1 = await run_tool(service, "tabs", {"action": "new", "url": "about:blank"}, label="tabs.new")
    new_id = r1["tab_id"]
    assert new_id

    # Switch to new tab
    r2 = await run_tool(service, "tabs", {"action": "switch", "tab_id": new_id}, label="tabs.switch")
    assert r2.get("switched") or r2.get("tab_id") == new_id

    # List — should have 2+ tabs
    r3 = await run_tool(service, "tabs", {"action": "list"}, label="tabs.list_after_new")
    assert r3["count"] >= 2

    # Switch back to tab 1
    await run_tool(service, "tabs", {"action": "switch", "tab_id": "1"}, label="tabs.switch_back")

    # Close new tab
    r4 = await run_tool(service, "tabs", {"action": "close", "tab_id": new_id}, label="tabs.close")
    assert r4["closed"] is True

# ═══════════════════════════════════════════════════════════
# Tool 3: page — navigate, reload, back, forward
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_06_page_navigate(service: BrowserService, tab_id: str, local_server: str):
    r = await run_tool(service, "page", {"action": "navigate", "url": local_server, "tab_id": tab_id}, label="page.navigate")
    assert "127.0.0.1" in r["url"]

@pytest.mark.asyncio
async def test_07_page_reload(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "page", {"action": "reload", "tab_id": tab_id}, label="page.reload")
    assert r["url"]
    await asyncio.sleep(0.5)

@pytest.mark.asyncio
async def test_08_page_back_forward(service: BrowserService, tab_id: str, local_server: str):
    # Navigate to about:blank, then back to test page, then forward
    await run_tool(service, "page", {"action": "navigate", "url": "about:blank", "tab_id": tab_id}, label="page.navigate_blank")
    await asyncio.sleep(0.5)

    r_back = await run_tool(service, "page", {"action": "back", "tab_id": tab_id}, label="page.back")
    assert r_back["url"]
    await asyncio.sleep(0.5)

    r_fwd = await run_tool(service, "page", {"action": "forward", "tab_id": tab_id}, label="page.forward")
    assert r_fwd["url"]
    await asyncio.sleep(0.5)

    # Navigate back to test page for subsequent tests
    await run_tool(service, "page", {"action": "navigate", "url": local_server, "tab_id": tab_id}, label="page.navigate_restore")

# ═══════════════════════════════════════════════════════════
# Tool 4: viewport — get, set
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_09_viewport_set_and_get(service: BrowserService, tab_id: str):
    await run_tool(service, "viewport", {"action": "set", "tab_id": tab_id, "width": 800, "height": 600}, label="viewport.set_800x600")
    r = await run_tool(service, "viewport", {"action": "get", "tab_id": tab_id}, label="viewport.get_verify")
    assert r["width"] == 800 and r["height"] == 600
    # Restore
    await run_tool(service, "viewport", {"action": "set", "tab_id": tab_id, "width": 960, "height": 540}, label="viewport.set_restore")

# ═══════════════════════════════════════════════════════════
# Tool 5: capture — snapshot, screenshot
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_10_capture_snapshot(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "capture", {"type": "snapshot", "tab_id": tab_id}, label="capture.snapshot")
    assert r["nodes"]
    assert r["meta"]["total"] > 0
    assert r["nodes"][0]["ref"].startswith("@e")
    # Write snapshot output (overwrite)
    import json
    out_path = PROJECT_ROOT / ".runtime" / "snapshot" / "outputs.txt"
    out_path.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    log_artifact("snapshot", out_path)

@pytest.mark.asyncio
async def test_11_capture_screenshot(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "capture", {"type": "screenshot", "tab_id": tab_id}, label="capture.screenshot")
    assert r["format"] == "png"
    assert "path" in r, "Screenshot must return file path, not base64"
    assert Path(r["path"]).exists(), f"Screenshot file not found: {r['path']}"
    assert "base64" not in r, "Screenshot must NOT return base64"
    log_artifact("screenshot", r["path"])

# ═══════════════════════════════════════════════════════════
# Tool 6: interact — click, fill, hover, check, select, key, scroll, focus, upload, coordinate_click
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_12_interact_click(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "interact", {"action": "click", "selector": "#submit-btn", "tab_id": tab_id}, label="interact.click")
    assert r["clicked"] == "#submit-btn"
    js = await run_tool(service, "javascript", {"mode": "run", "tab_id": tab_id, "expression": "document.getElementById('output').textContent"}, label="js.verify_click")
    assert js["result"] == "Submitted!"

@pytest.mark.asyncio
async def test_13_interact_fill(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "interact", {"action": "fill", "selector": "#username", "value": "testuser", "tab_id": tab_id}, label="interact.fill")
    assert r["filled"] == "#username"
    val = await run_tool(service, "extract", {"type": "value", "selector": "#username", "tab_id": tab_id}, label="extract.verify_fill")
    assert val["value"] == "testuser"

@pytest.mark.asyncio
async def test_14_interact_hover(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "interact", {"action": "hover", "selector": "#submit-btn", "tab_id": tab_id}, label="interact.hover")
    assert r["hovered"] == "#submit-btn"

@pytest.mark.asyncio
async def test_15_interact_check(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "interact", {"action": "check", "selector": "#agree", "tab_id": tab_id}, label="interact.check")
    assert r["checked"] == "#agree"
    js = await run_tool(service, "javascript", {"mode": "run", "tab_id": tab_id, "expression": "document.getElementById('agree').checked"}, label="js.verify_check")
    assert js["result"] is True

@pytest.mark.asyncio
async def test_16_interact_select(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "interact", {"action": "select", "selector": "#country", "value": "vn", "tab_id": tab_id}, label="interact.select")
    assert r["selected"] == "vn"

@pytest.mark.asyncio
async def test_17_interact_key(service: BrowserService, tab_id: str, test_page_url: str):
    await run_tool(service, "interact", {"action": "click", "selector": "#username", "tab_id": tab_id}, label="interact.focus_for_key")
    r = await run_tool(service, "interact", {"action": "key", "key": "End", "tab_id": tab_id}, label="interact.key")
    assert r["pressed"] == "End"

@pytest.mark.asyncio
async def test_18_interact_scroll(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "interact", {"action": "scroll", "delta_y": 500, "tab_id": tab_id}, label="interact.scroll")
    assert r["scrolled"] is True

@pytest.mark.asyncio
async def test_19_interact_focus(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "interact", {"action": "focus", "selector": "#email", "tab_id": tab_id}, label="interact.focus")
    assert r["focused"] == "#email"

@pytest.mark.asyncio
async def test_20_interact_upload(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "interact", {"action": "upload", "selector": "#avatar", "files": [str(DUMMY_FILE)], "tab_id": tab_id}, label="interact.upload")
    assert r["uploaded"]

@pytest.mark.asyncio
async def test_21_interact_coordinate_click(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "interact", {"action": "coordinate_click", "x": 100, "y": 100, "tab_id": tab_id}, label="interact.coordinate_click")
    assert r["clicked"]["x"] == 100

# ═══════════════════════════════════════════════════════════
# Tool 7: extract — url, text (Reader Mode), html, value
# Each of text/html/value has 3 sub-tests: null ref, single ref, batch ref
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_22_extract_url(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "extract", {"type": "url", "tab_id": tab_id}, label="extract.url")
    assert "test_page.html" in r["url"]

# ── extract text (innerText default, reader_mode opt-in) ──

@pytest.mark.asyncio
async def test_23_extract_text_null_ref(service: BrowserService, tab_id: str, test_page_url: str):
    """Full page innerText — all visible text, nothing stripped."""
    r = await run_tool(service, "extract", {"type": "text", "tab_id": tab_id}, label="extract.text_null_ref")
    assert r["scope"] == "full_page"
    text = r["text"]
    assert "MCP Browser Test Page" in text
    # innerText keeps ALL visible text including nav/footer
    assert len(text) > 50
    print(f"\n    innerText output ({len(text)} chars):\n    {text[:500]}")

@pytest.mark.asyncio
async def test_23b_extract_text_reader_mode(service: BrowserService, tab_id: str, test_page_url: str):
    """Reader Mode opt-in — article extraction."""
    r = await run_tool(service, "extract", {"type": "text", "reader_mode": True, "tab_id": tab_id}, label="extract.text_reader_mode")
    assert r["scope"] == "full_page"
    assert r.get("mode") == "reader_mode"
    print(f"\n    Reader Mode output ({len(r['text'])} chars):\n    {r['text'][:500]}")

@pytest.mark.asyncio
async def test_24_extract_text_single_ref(service: BrowserService, tab_id: str, test_page_url: str):
    """Single ref — extract markdown for one element."""
    snap = await service.dispatch("capture", {"type": "snapshot", "tab_id": tab_id})
    ref = snap["nodes"][0]["ref"]
    r = await run_tool(service, "extract", {"type": "text", "ref": ref, "tab_id": tab_id}, label="extract.text_single_ref")
    assert r["ref"] == ref
    assert "text" in r

@pytest.mark.asyncio
async def test_25_extract_text_batch_ref(service: BrowserService, tab_id: str, test_page_url: str):
    """Batch refs — extract markdown for multiple elements."""
    snap = await service.dispatch("capture", {"type": "snapshot", "tab_id": tab_id})
    refs = [n["ref"] for n in snap["nodes"][:3]]
    r = await run_tool(service, "extract", {"type": "text", "refs": refs, "tab_id": tab_id}, label="extract.text_batch_ref")
    assert r["scope"] == "batch"
    assert len(r["results"]) == len(refs)

# ── extract html ──

@pytest.mark.asyncio
async def test_26_extract_html_null_ref(service: BrowserService, tab_id: str, test_page_url: str):
    """Full page HTML source."""
    r = await run_tool(service, "extract", {"type": "html", "tab_id": tab_id}, label="extract.html_null_ref")
    assert "<html" in r["html"].lower()
    assert "<article" in r["html"].lower()

@pytest.mark.asyncio
async def test_27_extract_html_single_ref(service: BrowserService, tab_id: str, test_page_url: str):
    """Single ref — inner HTML of one element."""
    snap = await service.dispatch("capture", {"type": "snapshot", "tab_id": tab_id})
    ref = snap["nodes"][0]["ref"]
    r = await run_tool(service, "extract", {"type": "html", "ref": ref, "tab_id": tab_id}, label="extract.html_single_ref")
    assert r["ref"] == ref
    assert "html" in r

@pytest.mark.asyncio
async def test_28_extract_html_batch_ref(service: BrowserService, tab_id: str, test_page_url: str):
    """Batch refs — inner HTML of multiple elements."""
    snap = await service.dispatch("capture", {"type": "snapshot", "tab_id": tab_id})
    refs = [n["ref"] for n in snap["nodes"][:3]]
    r = await run_tool(service, "extract", {"type": "html", "refs": refs, "tab_id": tab_id}, label="extract.html_batch_ref")
    assert r["scope"] == "batch"
    assert len(r["results"]) == len(refs)

# ── extract value ──

@pytest.mark.asyncio
async def test_29_extract_value_selector(service: BrowserService, tab_id: str, test_page_url: str):
    """Value by CSS selector."""
    r = await run_tool(service, "extract", {"type": "value", "selector": "#username", "tab_id": tab_id}, label="extract.value_selector")
    assert "value" in r

@pytest.mark.asyncio
async def test_30_extract_value_single_ref(service: BrowserService, tab_id: str, test_page_url: str):
    """Value by single ref."""
    snap = await service.dispatch("capture", {"type": "snapshot", "tab_id": tab_id})
    # Find an input ref
    input_ref = None
    for n in snap["nodes"]:
        if n.get("role") == "textbox" or "input" in n.get("selector", ""):
            input_ref = n["ref"]
            break
    if input_ref:
        r = await run_tool(service, "extract", {"type": "value", "ref": input_ref, "tab_id": tab_id}, label="extract.value_single_ref")
        assert "value" in r
    else:
        pytest.skip("No input ref found in snapshot")

@pytest.mark.asyncio
async def test_31_extract_value_batch_ref(service: BrowserService, tab_id: str, test_page_url: str):
    """Value by batch refs."""
    snap = await service.dispatch("capture", {"type": "snapshot", "tab_id": tab_id})
    input_refs = [n["ref"] for n in snap["nodes"] if n.get("role") == "textbox" or "input" in n.get("selector", "")][:2]
    if len(input_refs) >= 2:
        r = await run_tool(service, "extract", {"type": "value", "refs": input_refs, "tab_id": tab_id}, label="extract.value_batch_ref")
        assert r["scope"] == "batch"
    else:
        pytest.skip("Not enough input refs in snapshot")

# ═══════════════════════════════════════════════════════════
# Tool 8: javascript — run, init_script
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_32_javascript_run(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "javascript", {"mode": "run", "tab_id": tab_id, "expression": "2 + 3"}, label="javascript.run")
    assert r["result"] == 5

@pytest.mark.asyncio
async def test_33_javascript_init_script(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "javascript", {"mode": "init_script", "tab_id": tab_id, "script": "window.__mcp_init = true;"}, label="javascript.init_script")
    assert r["injected"] is True

# ═══════════════════════════════════════════════════════════
# Tool 9: wait — selector
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_34_wait_selector(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "wait", {"selector": "#submit-btn", "tab_id": tab_id, "timeout_s": 5.0}, label="wait.selector")
    assert r["found"] is True

# ═══════════════════════════════════════════════════════════
# Tool 10: diagnostics — console_errors
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_35_diagnostics_console(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "diagnostics", {"type": "console_errors", "tab_id": tab_id}, label="diagnostics.console")
    assert "errors" in r

# ═══════════════════════════════════════════════════════════
# Tool 11: storage — cookies + localStorage
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_36_storage_cookies_list(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "storage", {"scope": "cookies", "action": "list", "tab_id": tab_id}, label="storage.cookies_list")
    assert "cookies" in r

@pytest.mark.asyncio
async def test_37_storage_cookies_set_get(service: BrowserService, tab_id: str, test_page_url: str):
    url_r = await service.dispatch("extract", {"type": "url", "tab_id": tab_id})
    await run_tool(service, "storage", {"scope": "cookies", "action": "set", "cookie": {"name": "mcp_test", "value": "hello", "url": url_r["url"]}, "tab_id": tab_id}, label="storage.cookies_set")
    r = await run_tool(service, "storage", {"scope": "cookies", "action": "get", "name": "mcp_test", "tab_id": tab_id}, label="storage.cookies_get")
    assert any(c["name"] == "mcp_test" for c in r["cookies"])

@pytest.mark.asyncio
async def test_38_storage_local_get(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "storage", {"scope": "local_storage", "action": "get", "key": "test_key", "tab_id": tab_id}, label="storage.local_get")
    assert r["value"] == "test_value"

@pytest.mark.asyncio
async def test_39_storage_local_set(service: BrowserService, tab_id: str, test_page_url: str):
    await run_tool(service, "storage", {"scope": "local_storage", "action": "set", "key": "mcp_new", "value": "world", "tab_id": tab_id}, label="storage.local_set")
    r = await run_tool(service, "storage", {"scope": "local_storage", "action": "get", "key": "mcp_new", "tab_id": tab_id}, label="storage.local_get_verify")
    assert r["value"] == "world"

# ═══════════════════════════════════════════════════════════
# Tool 12: challenge — detect (no captcha on local page)
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_40_challenge_detect(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "challenge", {"action": "detect", "tab_id": tab_id}, label="challenge.detect")
    assert r["detected"] is False

# ═══════════════════════════════════════════════════════════
# Tool 13: visual — find (screenshot-based)
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_41_visual_find(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "visual", {"tab_id": tab_id}, label="visual.find")
    assert "path" in r, "Visual must return file path"
    assert Path(r["path"]).exists()
    log_artifact("visual", r["path"])

# ═══════════════════════════════════════════════════════════
# Tool 14: workflow — record_start, actions, record_stop
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_42_workflow_record(service: BrowserService, tab_id: str, test_page_url: str):
    import datetime, json
    # Start recording
    r1 = await run_tool(service, "workflow", {"action": "record_start", "name": "test_wf"}, label="workflow.record_start")
    assert r1["recording"] is True

    # Record some actions
    await run_tool(service, "interact", {"action": "click", "selector": "#submit-btn", "tab_id": tab_id}, label="workflow.recorded_click")
    await run_tool(service, "interact", {"action": "fill", "selector": "#email", "value": "test@test.com", "tab_id": tab_id}, label="workflow.recorded_fill")

    # Stop recording
    r2 = await run_tool(service, "workflow", {"action": "record_stop"}, label="workflow.record_stop")
    assert r2["stopped"] is True
    # Save workflow YAML (no overwrite — timestamped)
    yaml_data = r2.get("yaml", {})
    if yaml_data:
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        wf_dir = PROJECT_ROOT / "workflows"
        wf_dir.mkdir(parents=True, exist_ok=True)
        wf_path = wf_dir / f"workflow_{ts}.yml"
        wf_path.write_text(json.dumps(yaml_data, indent=2), encoding="utf-8")
        log_artifact("workflow", wf_path)
    print(f"\n    workflow YAML: {str(yaml_data)[:300]}")

# ═══════════════════════════════════════════════════════════
# Tool 15: recording — video (ffmpeg required)
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_43_recording_video(service: BrowserService, tab_id: str):
    r = await run_tool(service, "recording", {"action": "start"}, label="recording.start")
    assert "status" in r
    vid_dir = PROJECT_ROOT / '.runtime' / 'recordings'
    log_artifact("video_dir", vid_dir)
    print(f"\n    Video dir: {vid_dir}")

# ═══════════════════════════════════════════════════════════
# Tool 16: batch_execute
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_44_batch_execute(service: BrowserService, tab_id: str, test_page_url: str):
    r = await run_tool(service, "batch_execute", {
        "actions": [
            {"tool": "extract", "args": {"type": "url", "tab_id": tab_id}},
            {"tool": "capture", "args": {"type": "snapshot", "tab_id": tab_id}},
            {"tool": "javascript", "args": {"mode": "run", "tab_id": tab_id, "expression": "1+1"}},
        ]
    }, label="batch_execute")
    assert r["total"] == 3
    assert r["results"][0]["result"]["url"]
    assert r["results"][1]["result"]["nodes"]
    assert r["results"][2]["result"]["result"] == 2

# ═══════════════════════════════════════════════════════════
# Multi-session tests
# ═══════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_45_multi_session(service: BrowserService):
    """Launch a second session, verify isolation, close it."""
    # Launch second session with different profile
    r1 = await run_tool(service, "browser", {
        "action": "launch",
        "profile_dir": str(PROJECT_ROOT / ".runtime" / "profiles" / "test_s2"),
    }, label="multi.launch_s2")
    s2 = r1["session_id"]
    assert s2 != "s1", "Second session must have different ID"

    # List sessions
    r2 = await run_tool(service, "browser", {"action": "list"}, label="multi.list")
    assert len(r2["sessions"]) >= 2

    # Navigate in s2
    tab_s2 = r1["default_tab_id"]
    await run_tool(service, "page", {
        "action": "navigate", "url": "about:blank",
        "tab_id": tab_s2, "session_id": s2,
    }, label="multi.navigate_s2")

    # Close s2 only
    await run_tool(service, "browser", {"action": "close", "session_id": s2}, label="multi.close_s2")

    # Original session still alive
    r3 = await run_tool(service, "browser", {"action": "status"}, label="multi.status_s1")
    assert r3["launched"] is True
