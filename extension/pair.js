const statusText = document.querySelector("#status");
const field = document.querySelector("#token");
document.querySelector("#version").textContent = "v" + chrome.runtime.getManifest().version;

async function verify(pairing, save) {
  if (!pairing || !/^[a-f0-9]{40}$/.test(pairing)) {
    statusText.textContent = save ? "Check the session code." : "No pairing code.";
    return;
  }
  try {
    const r = await fetch("http://127.0.0.1:49683/pair", {
      method: "POST", redirect: "error", credentials: "omit",
      headers: {Authorization: "Bearer " + pairing}, signal: AbortSignal.timeout(3000)
    });
    // 0.1.0 has no /pair endpoint. Let the user verify with a real offer.
    if (r.status !== 204 && r.status !== 403) {
      statusText.textContent = "Could not verify. Copy the current DEDM code.";
      return;
    }
    if (save) {
      await chrome.storage.session.set({ pairing });
      field.value = "";
    }
    statusText.textContent = r.status === 204
      ? "Verified. Click ↓ DEDM on your video."
      : "Code saved but unverified. With DEDM 0.1.0, send a link to confirm.";
  } catch {
    statusText.textContent = "Open DEDM and choose Pair browser first.";
  }
}

chrome.storage.session.get("pairing").then(({pairing}) => verify(pairing, false));
document.querySelector("#form").onsubmit = async event => {
  event.preventDefault();
  await verify(field.value.trim(), true);
};

document.querySelector("#page").onclick = async () => {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!/^https?:/.test(tab.url || "")) {
      statusText.textContent = "Select a web page first.";
      return;
    }
    statusText.textContent = await chrome.runtime.sendMessage({ type: "offer", url: tab.url });
  } catch {
    statusText.textContent = "Reopen the extension and try again.";
  }
};


function renderPreview(report) {
  const preview = document.querySelector("#preview");
  const thumbnail = document.querySelector("#thumbnail");
  const details = report?.details;
  preview.hidden = !details;
  thumbnail.hidden = !details?.image;
  if (!details) {
    thumbnail.removeAttribute("src");
    return;
  }
  if (details.image) thumbnail.src = details.image;
  document.querySelector("#resolution").textContent = details.width + " × " + details.height;
  const size = document.querySelector("#filesize");
  const bytes = report.bytes;
  size.textContent = bytes ? bytes < 1048576 ? (bytes / 1024).toFixed(1) + " KiB" :
    (bytes / 1048576).toFixed(1) + " MiB" : "Size unknown";
  size.title = bytes ? bytes + " bytes" : "";
}

async function inspectSite() {
  const [tab] = await chrome.tabs.query({active:true, currentWindow:true});
  const hint = document.querySelector("#access");
  if (!tab || !/^https?:/.test(tab.url || "")) {
    hint.textContent = "Open a video page in this browser.";
    return;
  }
  const save = document.querySelector("#save-browser");
  const show = document.querySelector("#show-site");
  const send = document.querySelector("#page");
  const port = chrome.tabs.connect(tab.id, {name:"dedm-site"});
  const frames = new Map();
  let selected, session, pending = false, done = false;
  port.onMessage.addListener(report => {
    if (done) return;
    if (report.bytes) {
      const frame = frames.get(report.key);
      if (frame?.details) {
        frame.bytes = report.bytes;
        if (session === frame) renderPreview(frame);
      }
      return;
    }
    if (report.requested) {
      done = true;
      hint.textContent = "Requested in this browser. Check Downloads for the result.";
      return;
    }
    if (report.highlighted) {
      hint.textContent = "Click the highlighted site control on the page. Your browser handles the sign-in and download.";
      return;
    }
    if (report.stale) {
      renderPreview(null);
      done = true;
      hint.textContent = "The page changed. Reopen DEDM to check again.";
      save.disabled = true;
      show.hidden = true;
      send.disabled = true;
      return;
    }
    if (pending) return;
    frames.set(report.key, report);
    const all = [...frames.values()];
    selected = all.find(f => f.siteControl && f.main) || all.find(f => f.siteControl);
    const restricted = all.some(f => f.restricted);
    const blocked = all.some(f => f.unavailable) && !all.some(f => f.playable);
    const main = all.find(f => f.main);
    const otherMedia = all.some(f => !f.main && (f.unavailable || f.playable || f.siteControl));
    const canSave = main?.session === "link" || (main?.session === "video" && !otherMedia);
    session = canSave ? main : null;
    renderPreview(session);
    save.disabled = !session;
    send.disabled = blocked;
    show.hidden = !selected;
    if (session) {
      hint.textContent = session.session === "link"
        ? "Use the site's video download link. A separate player may be playback only."
        : "Save the visible video from this site using your current browser session.";
    } else if (selected) {
      hint.textContent = "Review the site's download control and click it on the page. Your browser handles the sign-in.";
    } else if (blocked) {
      hint.textContent = (restricted ? "This player disables downloads." : "This player is unavailable to DEDM.") +
        " No separate video download control was detected. Check the provider’s offline options.";
    } else {
      hint.textContent = "No single on-screen video file or download link from this site was found.";
    }
  });
  port.onDisconnect.addListener(() => {
    const error = chrome.runtime.lastError;
    renderPreview(null);
    if (done) return;
    done = true;
    save.disabled = send.disabled = true;
    show.hidden = true;
    hint.textContent = error ? "Reload this video tab to enable the DEDM page check."
      : "The page changed. Reopen DEDM to check again.";
  });
  save.onclick = event => {
    if (!event.isTrusted || !session || save.disabled || done) return;
    pending = true;
    save.disabled = send.disabled = true;
    show.hidden = true;
    hint.textContent = "Requesting the file in this browser…";
    port.postMessage({save:session.key});
  };
  show.onclick = () => {
    if (selected) port.postMessage({show:selected.key});
  };
}
inspectSite().catch(() => {
  document.querySelector("#site").hidden = false;
  document.querySelector("#access").textContent = "Page check unavailable. Reload this tab and try again.";
});
