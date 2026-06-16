const MCP_BROWSER_STATE = {
  endpoint: "http://127.0.0.1:9009/extension/rendezvous",
  token: "",
  sessionId: null,
  lastError: null
};

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message.type === "mcp-browser:set-config") {
    MCP_BROWSER_STATE.endpoint = message.endpoint || MCP_BROWSER_STATE.endpoint;
    if (Object.prototype.hasOwnProperty.call(message, "token")) {
      MCP_BROWSER_STATE.token = message.token || "";
    }
    chrome.storage.local.set({
      endpoint: MCP_BROWSER_STATE.endpoint,
      token: MCP_BROWSER_STATE.token
    });
    registerWithServer().then(sendResponse);
    return true;
  }

  if (message.type === "mcp-browser:disconnect") {
    MCP_BROWSER_STATE.sessionId = null;
    MCP_BROWSER_STATE.lastError = null;
    chrome.storage.local.remove("sessionId").then(() => {
      sendResponse({ ok: true, registered: false });
    });
    return true;
  }

  if (message.type === "mcp-browser:status") {
    loadConfig().then(() => {
      sendResponse({
        ok: true,
        endpoint: MCP_BROWSER_STATE.endpoint,
        token_configured: Boolean(MCP_BROWSER_STATE.token),
        registered: Boolean(MCP_BROWSER_STATE.sessionId),
        session_id: MCP_BROWSER_STATE.sessionId,
        last_error: MCP_BROWSER_STATE.lastError
      });
    });
    return true;
  }

  return false;
});

async function loadConfig() {
  const config = await chrome.storage.local.get(["endpoint", "token", "sessionId"]);
  MCP_BROWSER_STATE.endpoint = config.endpoint || MCP_BROWSER_STATE.endpoint;
  MCP_BROWSER_STATE.token = typeof config.token === "string" ? config.token : MCP_BROWSER_STATE.token;
  MCP_BROWSER_STATE.sessionId = config.sessionId || MCP_BROWSER_STATE.sessionId;
}

async function registerWithServer() {
  await loadConfig();
  try {
    const response = await fetch(MCP_BROWSER_STATE.endpoint, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        token: MCP_BROWSER_STATE.token,
        extension_id: chrome.runtime.id,
        browser_pid: 0,
        browser_name: navigator.userAgent,
        relay_capable: true
      })
    });
    const payload = await response.json();
    if (!response.ok || !payload.ok) {
      throw new Error(JSON.stringify(payload));
    }
    MCP_BROWSER_STATE.sessionId = payload.session_id;
    MCP_BROWSER_STATE.lastError = null;
    await chrome.storage.local.set({ sessionId: payload.session_id });
    return { ok: true, registered: true, session_id: payload.session_id };
  } catch (error) {
    MCP_BROWSER_STATE.sessionId = null;
    MCP_BROWSER_STATE.lastError = String(error);
    await chrome.storage.local.remove("sessionId");
    return { ok: false, registered: false, error: MCP_BROWSER_STATE.lastError };
  }
}

chrome.runtime.onStartup.addListener(() => {
  registerWithServer();
});

chrome.runtime.onInstalled.addListener(() => {
  loadConfig();
});
