const endpoint = document.getElementById("endpoint");
const token = document.getElementById("token");
const status = document.getElementById("status");
const connect = document.getElementById("connect");
const state = document.getElementById("state");
let connected = false;

async function refreshStatus() {
  const response = await chrome.runtime.sendMessage({ type: "mcp-browser:status" });
  endpoint.value = response.endpoint || endpoint.value;
  connected = Boolean(response.registered);
  state.textContent = connected ? "Connected" : "Offline";
  state.classList.toggle("connected", connected);
  connect.textContent = connected ? "Disconnect" : "Connect";
  connect.classList.toggle("disconnect", connected);
  status.textContent = JSON.stringify(response, null, 2);
}

connect.addEventListener("click", async () => {
  if (connected) {
    await chrome.runtime.sendMessage({ type: "mcp-browser:disconnect" });
  } else {
    await chrome.runtime.sendMessage({
      type: "mcp-browser:set-config",
      endpoint: endpoint.value,
      token: token.value
    });
  }
  await refreshStatus();
});

refreshStatus();
