chrome.runtime.onMessage.addListener((message, sender, reply) => {
  const popup = sender.url === chrome.runtime.getURL("pair.html");
  if ((!sender.tab && !popup) || sender.id !== chrome.runtime.id || message.type !== "offer") return;
  (async () => {
    const { pairing } = await chrome.storage.session.get("pairing");
    if (!pairing) return "Pair in toolbar";
    const url = new URL(message.url);
    if (!["https:", "http:"].includes(url.protocol) || url.username || url.password)
      return "Unsupported";
    const result = await fetch("http://127.0.0.1:49683/offer", {
      method: "POST", redirect: "error", credentials: "omit",
      headers: { Authorization: "Bearer " + pairing }, body: url.href,
      signal: AbortSignal.timeout(4000)
    });
    return result.ok ? "Sent to DEDM" : "Check pairing";
  })().then(reply, () => reply("Open DEDM"));
  return true;
});
