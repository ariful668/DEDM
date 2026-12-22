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


function sizeText(bytes) {
  if (!bytes) return "Size unknown";
  return bytes < 1048576 ? (bytes / 1024).toFixed(1) + " KiB" :
    (bytes / 1048576).toFixed(1) + " MiB";
}

const quality = document.querySelector("#quality");
function renderPreview(report) {
  const preview = document.querySelector("#preview");
  const thumbnail = document.querySelector("#thumbnail");
  const details = report?.details;
  preview.hidden = !details;
  document.querySelector("#variants").hidden = !details || details.options.length < 2;
  thumbnail.hidden = !details?.image;
  if (!details) {
    thumbnail.removeAttribute("src");
    return;
  }
  if (details.image) thumbnail.src = details.image;
  const index = report.index || 0;
  quality.replaceChildren(...details.options.map((item, i) =>
    new Option(item.label + (i ? "" : " (current)") + " - " + sizeText(item.bytes), i)));
  quality.selectedIndex = index;
  const {label, bytes} = details.options[index];
  document.querySelector("#resolution").textContent = label;
  const size = document.querySelector("#filesize");
  size.textContent = sizeText(bytes);
  size.title = bytes ? bytes + " bytes" : "";
}

function publicVideo(raw) {
  const url = new URL(raw);
  if (url.protocol !== "https:" || url.port || url.username || url.password) return;
  const host = url.hostname;
  if (host === "vimeo.com" && /^\/\d+$/.test(url.pathname))
    return url.origin + url.pathname;
  let id;
  if (host === "youtu.be") id = url.pathname.slice(1);
  if (["www.youtube.com","youtube.com","m.youtube.com"].includes(host) && url.pathname === "/watch")
    id = url.searchParams.get("v");
  if (id && /^[A-Za-z0-9_-]{11}$/.test(id)) return "https://www.youtube.com/watch?v=" + id;
}

function setupFormats(tab, url) {
  const panel = document.querySelector("#formats");
  const hint = document.querySelector("#format-status");
  const inspect = document.querySelector("#inspect");
  const choose = document.querySelector("#choose-format");
  const picker = document.querySelector("#public-quality");
  let busy = false;
  async function request(event, type) {
    if (!event.isTrusted || busy || panel.hidden) return;
    busy = inspect.disabled = choose.disabled = picker.disabled = true;
    try {
      const [active] = await chrome.tabs.query({active:true, currentWindow:true});
      if (active?.id !== tab.id || publicVideo(active.url) !== url || panel.hidden ||
          await chrome.tabs.sendMessage(tab.id, {type:"checkPlayer"}, {frameId:0}) !== "ok") {
        hint.textContent = "Player or page changed. Reopen DEDM.";
        return;
      }
      if (panel.hidden) return;
      if (type === "select") {
        hint.textContent = await chrome.runtime.sendMessage({type, url, id:picker.value});
        return;
      }
      hint.textContent = "Checking formats in DEDM...";
      const result = await chrome.runtime.sendMessage({type, url});
      if (!result?.formats?.length) {
        hint.textContent = result?.error || "No public formats found. Check pairing.";
        return;
      }
      picker.replaceChildren(...result.formats.map(f => new Option(
        f.label + " - " + (f.estimated && f.bytes ? "~" : "") + sizeText(f.bytes), f.id)));
      hint.textContent = result.title || "Choose a format";
      document.querySelector("#format-choices").hidden = false;
      inspect.hidden = true;
    } catch {
      hint.textContent = "Check desktop pairing and reopen DEDM.";
    } finally {
      busy = inspect.disabled = choose.disabled = picker.disabled = false;
    }
  }
  inspect.onclick = event => request(event, "formats");
  choose.onclick = event => request(event, "select");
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
  const canonical = publicVideo(tab.url);
  const formats = document.querySelector("#formats");
  if (canonical) setupFormats(tab, canonical);
  let selected, session, pending = false, done = false;
  port.onMessage.addListener(report => {
    if (done) return;
    if (report.bytes) {
      const frame = frames.get(report.key);
      if (frame?.details) {
        frame.details.options[report.index].bytes = report.bytes;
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
    formats.hidden = !canonical || !main || all.some(f => (f.unavailable || f.restricted) && !f.publicWatch);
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
    } else if (main?.publicWatch && !formats.hidden) {
      hint.textContent = "Check public formats without sending your browser login.";
    } else if (blocked) {
      hint.textContent = (restricted ? "This player disables downloads." : "This player is unavailable to DEDM.") +
        " No separate video download control was detected. Check the provider’s offline options.";
    } else {
      hint.textContent = "No single on-screen video file or download link from this site was found.";
    }
  });
  port.onDisconnect.addListener(() => {
    formats.hidden = true;
    const error = chrome.runtime.lastError;
    renderPreview(null);
    if (done) return;
    done = true;
    save.disabled = send.disabled = true;
    show.hidden = true;
    hint.textContent = error ? "Reload this video tab to enable the DEDM page check."
      : "The page changed. Reopen DEDM to check again.";
  });
  quality.onchange = () => {
    if (!session?.details || pending || done) return;
    session.index = quality.selectedIndex;
    if (session.index >= 8) port.postMessage({probe:session.key, index:session.index});
    renderPreview(session);
  };
  save.onclick = async event => {
    if (!event.isTrusted || !session || save.disabled || done) return;
    formats.hidden = true;
    pending = true;
    save.disabled = send.disabled = true;
    show.hidden = true;
    hint.textContent = "Requesting the file in this browser…";
    quality.disabled = true;
    await chrome.storage.session.set({nativeUntil:Date.now()+5000});
    port.postMessage({save:session.key, index:session.index || 0});
  };
  show.onclick = () => {
    if (selected) port.postMessage({show:selected.key});
  };
}
inspectSite().catch(() => {
  document.querySelector("#site").hidden = false;
  document.querySelector("#access").textContent = "Page check unavailable. Reload this tab and try again.";
});

const capture=document.querySelector("#capture");
chrome.storage.session.get("capture").then(async state=>{
  capture.checked=!!state.capture && await chrome.permissions.contains({permissions:["downloads"]});
});
capture.onchange=async()=>{
  try {
    const enabled=capture.checked && await chrome.permissions.request({permissions:["downloads"]});
    await chrome.storage.session.set({capture:enabled});
    capture.checked=enabled;
  } catch {
    capture.checked=false;
    document.querySelector("#capture-note").textContent="Could not update capture. Check browser permissions.";
  }
};

const excludeForm=document.querySelector("#exclusions");
const skipExt=document.querySelector("#skip-ext");
const skipDomains=document.querySelector("#skip-domains");
const ruleStatus=document.querySelector("#rule-status");
const saveRules=document.querySelector("#apply-rules");
chrome.storage.session.get("exclusions").then(({exclusions})=>{
  skipExt.value=(exclusions?.extensions||[]).join(", ");
  skipDomains.value=(exclusions?.domains||[]).join(", ");
  saveRules.disabled=false;
}).catch(()=>ruleStatus.textContent="Could not load exclusions. Reopen DEDM.");

function entries(value) {
  return [...new Set(value.toLowerCase().split(/[,\s]+/).filter(Boolean))];
}
excludeForm.onsubmit=async event=>{
  event.preventDefault();
  const extensions=entries(skipExt.value).map(ext=>ext.replace(/^\./,""));
  const domains=entries(skipDomains.value).map(domain=>domain.replace(/\.$/,""));
  if (extensions.some(ext=>!/^[a-z0-9]+(?:\.[a-z0-9]+)*$/.test(ext))) {
    ruleStatus.textContent="Invalid file type. Enter extensions such as pdf or tar.gz.";
    skipExt.focus();return;
  }
  if (domains.some(d=>d.length>253 || d.split(".").some(part=>!/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(part)))) {
    ruleStatus.textContent="Use plain domain names without paths, protocols or wildcards.";
    skipDomains.focus();return;
  }
  saveRules.disabled=true;
  try {
    await chrome.storage.session.set({exclusions:{extensions,domains}});
    ruleStatus.textContent="Capture exclusions saved for this session.";
  } catch {
    ruleStatus.textContent="Could not save exclusions. Reopen DEDM.";
  } finally { saveRules.disabled=false; }
};
