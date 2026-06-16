chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message.type === "mcp-browser:tab-info") {
    sendResponse({
      ok: true,
      title: document.title,
      url: location.href
    });
    return true;
  }

  return false;
});
