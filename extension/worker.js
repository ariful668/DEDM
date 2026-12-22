chrome.runtime.onMessage.addListener((message, sender, reply) => {
  const popup = sender.url === chrome.runtime.getURL("pair.html");
  let watch = false;
  if (!popup && sender.tab && sender.frameId === 0 && sender.url &&
      /^https:\/\/(?:(?:www|m)\.)?youtube\.com\/watch\?/.test(sender.url)) {
    const id = new URL(sender.url).searchParams.get("v");
    watch = /^[\w-]{11}$/.test(id) && message.url === "https://www.youtube.com/watch?v="+id;
  }
  if ((!sender.tab && !popup) || sender.id !== chrome.runtime.id || !["offer","formats","select"].includes(message.type) || (message.type !== "offer" && !popup && !watch)) return;
  (async () => {
    const { pairing } = await chrome.storage.session.get("pairing");
    if (!pairing) return "Pair in toolbar";
    const url = new URL(message.url);
    if (!["https:", "http:"].includes(url.protocol) || url.username || url.password)
      return "Unsupported";
    const headers = {Authorization:"Bearer "+pairing};
    if (message.type === "select") headers["X-DEDM-Format"] = message.id;
    const result = await fetch("http://127.0.0.1:49683/"+message.type, {
      method: "POST", redirect: "error", credentials: "omit",
      headers, body: url.href,
      signal: AbortSignal.timeout(message.type==="formats"?37000:4000)
    });
    if (message.type === "formats") {
      return result.ok ? await result.json() : {error:"Cannot load formats. Check pairing or try another public video."};
    }
    if (message.type === "select" && result.status===409) return "Refresh formats and select again";
    return result.ok ? "Sent to DEDM" : "Check pairing";
  })().then(value=>reply(message.type==="formats" && typeof value==="string" ? {error:value} : value),
    ()=>reply(message.type==="formats"?{error:"Open DEDM and retry"}:"Open DEDM"));
  return true;
});

if(typeof importScripts==="function") importScripts("capture.js");
