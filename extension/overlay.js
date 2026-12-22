(() => {
  const videos = new Map();
  const encrypted = new WeakSet();
  const mediaFile = /\.(mp4|webm|mov|m4v|mkv)$/i;
  document.addEventListener("encrypted", e => encrypted.add(e.target), true);
  function unavailable(video) {
    return video.mediaKeys || encrypted.has(video) || video.srcObject ||
      video.controlsList?.contains("nodownload");
  }
  function rendered(el, reportRestriction = false) {
    return el.isConnected && el.getClientRects().length > 0 &&
      !el.closest('[hidden],[inert]') &&
      (reportRestriction || !el.closest('[aria-hidden="true"]')) &&
      el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
  }
  function isSiteControl(el) {
    if (el.matches(':disabled,[aria-disabled="true"]') || !rendered(el)) return false;
    if (el.matches("a") && (!/^https?:$/.test(el.protocol) || el.username || el.password)) return false;
    const text = [el.innerText, el.getAttribute("aria-label"), el.title].filter(Boolean)
      .join(" ").replace(/\s+/g, " ").trim();
    // Only explicitly labelled video actions. Never forward a URL, session
    // or page text to the popup.
    if (/\b(?:notes?|pdf|transcript|slides?|subtitles?|worksheet|unavailable)\b|নোট|সাবটাইটেল/i.test(text)) return false;
    if (/\bdownload\s+(?:this\s+)?(?:video|lesson|lecture|recording)\b|save (?:video )?for offline|(?:ভিডিও|লেসন|ক্লাস)\S*\s+ডাউনলোড/i.test(text)) {
      return true;
    }
    return el.matches("a[download]") && mediaFile.test(el.pathname || "");
  }

  function visiblePlayers() {
    // Custom players may mark a visible video aria-hidden. Only include
    // such a video to report a restriction, never as a download target.
    return [...videos.keys()].filter(v => v.clientWidth >= 190 && v.clientHeight >= 105 &&
      rendered(v, Boolean(unavailable(v))));
  }
  function siteControls() {
    return Array.from(document.querySelectorAll('a[href],button,[role="button"]')).filter(isSiteControl);
  }
  function onScreen(el) {
    const r = el.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    let hit = document.elementFromPoint(x, y);
    while (hit?.shadowRoot && !el.contains(hit)) {
      const child = hit.shadowRoot.elementFromPoint(x, y);
      if (child === hit) break;
      hit = child;
    }
    return el.contains(hit);
  }
  // The frame owns the URL. Only expose what action is possible to the popup.
  // A separate, explicit download can coexist with a playback-only embed.
  function browserTarget(controls, players) {
    if (window !== window.top || !window.isSecureContext) return;
    let element, kind;
    if (controls.length) {
      if (controls.length !== 1) return;
      element = controls[0];
      if (!element.matches("a[download][href]") || element.hasAttribute("onclick") ||
          (element.download && !mediaFile.test(element.download))) return;
      kind = "link";
    } else {
      if (players.length !== 1) return;
      element = players[0];
      if (!element.controls || unavailable(element) || !element.currentSrc ||
          !element.videoWidth || element.error) return;
      kind = "video";
    }
    const url = new URL(kind === "link" ? element.href : element.currentSrc);
    if (!/^https?:$/.test(url.protocol) || url.origin !== location.origin ||
        url.username || url.password || !mediaFile.test(url.pathname) ||
        !onScreen(element)) return;
    return {element, href:url.href, kind};
  }

  // Only a locally rendered frame goes to the popup. Never forward the URL,
  // cookies or a poster URL. A tainted canvas simply has no preview.
  function preview(video) {
    const width = video.videoWidth, height = video.videoHeight;
    const result = {width, height};
    if (video.readyState < 2) return result;
    try {
      const canvas = document.createElement("canvas");
      const scale = Math.min(1, 256 / width, 144 / height);
      canvas.width = Math.max(1, Math.round(width * scale));
      canvas.height = Math.max(1, Math.round(height * scale));
      canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
      result.image = canvas.toDataURL("image/jpeg", 0.82);
    } catch { /* Dimensions remain usable. */ }
    return result;
  }

  // Only list explicit alternatives of the active native player. A video
  // with its own src ignores child sources, so ignore them here as well.
  function variants(target) {
    const video = target.element;
    const choices = [{href:target.href, node:video,
      label:video.videoWidth + " \u00d7 " + video.videoHeight}];
    if (video.hasAttribute("src")) return choices;
    const sources = [...video.querySelectorAll(":scope > source[src]")];
    if (!sources.some(s => s.src === target.href)) return choices;
    const seen = new Set([target.href]);
    for (const node of sources) {
      if (!URL.canParse(node.src) || seen.has(node.src)) continue;
      seen.add(node.src);
      const url = new URL(node.src);
      if (url.origin !== location.origin || !/^https?:$/.test(url.protocol) ||
          url.username || url.password || !mediaFile.test(url.pathname) ||
          (node.type && !video.canPlayType(node.type))) continue;
      const quality = node.getAttribute("label") || node.dataset.quality ||
        node.dataset.res || node.getAttribute("size") || node.getAttribute("height");
      const label = /^\d{2,4}p?$/i.test(quality) ? parseInt(quality, 10) + "p" :
        /^\d{2,5}x\d{2,5}$/i.test(quality) ? quality : "Source " + (choices.length + 1);
      const format = url.pathname.split(".").pop().toUpperCase();
      choices.push({href:url.href, node, label:label + " / " + format});
    }
    return choices;
  }

  // No requests for separate site download links, no redirects or response bodies.
  async function mediaSize(choice, index, port, key) {
    try {
      const response = await fetch(choice.href, {
        method:"HEAD", mode:"same-origin", redirect:"error",
        referrerPolicy:"no-referrer", signal:AbortSignal.timeout(3000)
      });
      const bytes = Number(response.headers.get("Content-Length"));
      const type = response.headers.get("Content-Type") || "";
      if (response.status !== 200 || !/^video\//i.test(type) ||
          response.headers.has("Content-Encoding") ||
          !Number.isSafeInteger(bytes) || bytes <= 0) return;
      port.postMessage({key, index, bytes});
    } catch { /* HEAD unsupported, blocked or popup closed. */ }
  }

  // Recheck the top player on each explicit public format action.
  chrome.runtime.onMessage?.addListener((message, sender, reply) => {
    if (message.type !== "checkPlayer" || sender.id !== chrome.runtime.id ||
        sender.url !== chrome.runtime.getURL("pair.html") || window !== window.top) return;
    reply(visiblePlayers().some(v => unavailable(v) && !watchPage(v)) ? "blocked" : "ok");
  });

  // The toolbar popup connects to each frame only when the user opens it.
  chrome.runtime.onConnect.addListener(port => {
    if (port.name !== "dedm-site" || port.sender?.id !== chrome.runtime.id ||
        port.sender.url !== chrome.runtime.getURL("pair.html")) return;
    const players = visiblePlayers();
    const controls = siteControls();
    const control = controls[0];
    const target = browserTarget(controls, players);
    let used = false;
    const key = crypto.getRandomValues(new Uint32Array(3)).join("-");
    const details = target?.kind === "video" ? preview(target.element) : null;
    const choices = details ? variants(target) : [];
    if (details) {
      details.options = choices.map(choice => ({label:choice.label}));
      choices.slice(0, 8).forEach((choice, index) => mediaSize(choice, index, port, key));
    }
    port.postMessage({key, details, publicWatch: players.length === 1 && !!watchPage(players[0]), siteControl: Boolean(control), main: window === window.top, session: target?.kind,
      restricted: players.some(v => v.controlsList?.contains("nodownload")),
      unavailable: players.some(unavailable), playable: players.some(v => !unavailable(v))});
    port.onMessage.addListener(msg => {
      if (msg.probe === key && !used && Number.isInteger(msg.index) && msg.index >= 8 &&
          choices[msg.index] && !choices[msg.index].checked) {
        choices[msg.index].checked = true;
        mediaSize(choices[msg.index], msg.index, port, key);
      }
      if (msg.save === key && target && !used) {
        used = true;
        const current = browserTarget(siteControls(), visiblePlayers());
        if (document.hidden || !current || current.element !== target.element || current.href !== target.href) {
          port.postMessage({key, stale:true});
          return;
        }
        // Chrome manages authentication, download safety checks and the file.
        // Honor the site's own link handlers, including cancellation.
        if (target.kind === "link") {
          target.element.click();
        } else {
          const index = msg.index;
          const chosen = Number.isInteger(index) && choices[index];
          const live = variants(current)[index];
          if (!chosen || !live || chosen.node !== live.node ||
              chosen.href !== live.href || chosen.label !== live.label) {
            port.postMessage({key, stale:true});
            return;
          }
          const a = document.createElement("a");
          a.href = chosen.href;
          a.download = "";
          a.click();
        }
        port.postMessage({key, requested:true});
        return;
      }
      if (msg.show !== key || !control) return;
      if (!isSiteControl(control)) {
        port.postMessage({key, stale:true});
        return;
      }
      control.focus({preventScroll:true});
      control.scrollIntoView({block:"center",inline:"nearest",behavior:"instant"});
      control.animate([{outline:"4px solid #27dec7",outlineOffset:"5px"},
                       {outline:"4px solid #1676cf",outlineOffset:"2px"}],
                      {duration:850,iterations:8,direction:"alternate"});
      port.postMessage({key, highlighted:true});
    });
  });
  // Only the top-level watch URL is eligible for anonymous desktop lookup.
  // Never use a player URL, browser session, or embedded player for this path.
  function watchPage(video) {
    if (!/^https:\/\/(?:(?:www|m)\.)?youtube\.com\/watch\?/.test(location.href) ||
        window !== window.top || video.mediaKeys || encrypted.has(video) || video.srcObject ||
        !video.isConnected || !rendered(video)) return;
    const id = new URL(location.href).searchParams.get("v");
    if (/^[\w-]{11}$/.test(id)) return "https://www.youtube.com/watch?v="+id;
  }
  function label(video, btn) {
    if (watchPage(video)) {
      btn.textContent = "↓ DEDM · Quality";
      btn.title = "Check public formats using the page address without your login";
      return;
    }
    if (unavailable(video)) {
      btn.textContent = "ⓘ DEDM";
      btn.title = "Why is downloading unavailable?";
      return;
    }
    const direct = /^https?:\/\//i.test(video.currentSrc);
    btn.textContent = direct ? "↓ DEDM" : "↓ DEDM · Page";
    btn.title = direct ? "Offer this video link to DEDM" :
      "Only a page URL is available. Browser login is not shared.";
  }
  function attach(video) {
    const host = document.createElement("div");
    host.setAttribute("data-dedm-overlay", "");
    const shadow = host.attachShadow({ mode: "closed" });
    const btn = document.createElement("button");
    label(video, btn);
    video.addEventListener("encrypted", () => { encrypted.add(video); position(); }, {once:true});
    btn.style.cssText = "cursor:pointer;background:#10223a;color:#79f6d1;border:1px solid #57c6ac;border-radius:8px;padding:7px 12px;font:700 13px system-ui;box-shadow:0 2px 10px #0005";
    const note = document.createElement("div");
    note.id = "info";
    note.setAttribute("role", "status");
    const explanation = "This player disables downloads. Check the site's Download or Offline option if available.";
    note.style.cssText = "position:absolute;top:40px;right:0;width:min(226px,70vw);padding:12px 14px;background:#0b182bf5;color:#effaff;border:1px solid #5de4cc66;border-radius:12px;font:500 13px/1.5 system-ui;box-shadow:0 6px 20px #0005";
    btn.setAttribute("aria-controls", note.id);
    let request = 0;
    function showInfo(open) {
      ++request;
      note.textContent = explanation;
      note.hidden = !open;
      if (open) host.dataset.info = "open";
      else delete host.dataset.info;
      if (unavailable(video) || watchPage(video)) btn.setAttribute("aria-expanded", String(open));
      else btn.removeAttribute("aria-expanded");
    }
    async function chooseQuality(url) {
      const current = request;
      const valid = () => request === current && watchPage(video) === url;
      note.textContent = "Checking public formats…";
      try {
        const result = await chrome.runtime.sendMessage({type:"formats",url});
        if (!valid()) return;
        if (!result?.formats?.length) {
          note.textContent = result?.error === "Pair in toolbar"
            ? "In DEDM, click Pair browser. Enter the session code in the DEDM toolbar extension."
            : result?.error || "No public formats available.";
          return;
        }
        const picker = document.createElement("select");
        picker.setAttribute("aria-label","Video quality and file size");
        for (const f of result.formats) {
          const size = f.bytes ? (f.estimated ? "~" : "") + (f.bytes/1048576).toFixed(1)+" MiB" : "Size unknown";
          picker.add(new Option(f.label+" · "+size, f.id));
        }
        const send = document.createElement("button");
        send.textContent = "Review in DEDM";
        picker.style.cssText = "width:100%;margin:10px 0;padding:6px;background:#132944;color:white;border-radius:6px";
        send.style.cssText = btn.style.cssText;
        send.onclick = async event => {
          event.stopPropagation();
          if (!event.isTrusted || !valid() || send.disabled) return;
          btn.focus();
          send.disabled = true;
          picker.disabled = true;
          try {
            const status = await chrome.runtime.sendMessage({type:"select",url,id:picker.value});
            if (valid()) note.textContent = status;
          } catch { if (valid()) note.textContent = "Open DEDM and retry."; }
        };
        note.textContent = "Public formats · No browser login";
        note.append(picker,send);
        host.dataset.info = "formats";
        if (shadow.activeElement === btn) picker.focus();
      } catch { if (valid()) note.textContent = "Check pairing and reload the tab."; }
    }
    function escape(e) {
      if (e.key === "Escape" && !note.hidden) {
        e.stopPropagation();
        showInfo(false);
      }
    }
    btn.addEventListener("keydown", escape);
    note.addEventListener("keydown", escape);
    host.addEventListener("focusout", e => {
      if (e.relatedTarget !== host && !note.hidden) showInfo(false);
    });
    shadow.append(btn, note);
    document.documentElement.append(host);
    let page;
    videos.set(video, {host, update() {
      const url = watchPage(video);
      const state = url ? "public" : unavailable(video) ? "restricted" : "ready";
      if (host.dataset.state === state && page === url) return;
      page = url;
      host.dataset.state = state;
      btn.disabled = false;
      showInfo(false);
      label(video, btn);
    }});
    btn.onclick = async e => {
      if (!e.isTrusted) return;
      e.stopPropagation();
      const wasRestricted = host.dataset.state === "restricted";
      position();
      if (page) {
        showInfo(note.hidden);
        if (!note.hidden) chooseQuality(page);
        return;
      }
      if (unavailable(video)) {
        showInfo(note.hidden);
        return;
      }
      if (wasRestricted || !video.isConnected) return;
      const direct = /^https?:\/\//i.test(video.currentSrc);
      const url = direct ? video.currentSrc : location.href;
      btn.disabled = true;
      try {
        btn.textContent = await chrome.runtime.sendMessage({ type: "offer", url });
      } catch { btn.textContent = "Reload tab"; }
      setTimeout(() => { btn.disabled = false; label(video, btn); }, 2400);
    };
    video.addEventListener("loadedmetadata", () => { if (!btn.disabled) label(video, btn); });
  }
  function position() {
    for (const [video, {host, update}] of videos) {
      if (!video.isConnected || !host.isConnected) {
        host.remove();
        videos.delete(video);
        continue;
      }
      update();
      const r = video.getBoundingClientRect();
      const x = Math.min(r.right, innerWidth) - 55, y = Math.max(0, r.top) + 22;
      const visible = r.width >= 190 && r.height >= 105 && r.bottom > y + 20 &&
        x > 78 && y < innerHeight && !video.mediaKeys && !encrypted.has(video) && !video.srcObject &&
        getComputedStyle(video).visibility !== "hidden" &&
        getComputedStyle(video).opacity !== "0";
      const next = visible
        ? "all:initial!important;position:fixed!important;z-index:2147483646!important;top:" +
          (y - 14) + "px!important;right:" + (innerWidth - x - 45) + "px!important"
        : "display:none!important";
      if (host.getAttribute("style") !== next) host.setAttribute("style", next);
    }
  }
  // Observe additions in the document and open player components. Never
  // traverse closed roots. Keep only mounted videos in the positioning loop.
  const seen = new WeakSet();
  function watch(root) {
    if (seen.has(root)) return;
    seen.add(root);
    const observer = new MutationObserver(records => {
      for (const record of records) {
        for (const node of record.addedNodes) {
          if (node.nodeType === 1 && !node.hasAttribute("data-dedm-overlay")) scan(node);
        }
      }
      schedule();
    });
    observer.observe(root, {childList:true, subtree:true, attributeFilter:["controlslist"]});
    scan(root);
  }
  function scan(root) {
    function inspect(el) {
      if (el.localName === "video" && !videos.has(el)) attach(el);
      if (el.shadowRoot) watch(el.shadowRoot);
    }
    inspect(root);
    root.querySelectorAll("*").forEach(inspect);
  }
  let pending = false;
  function schedule() {
    if (pending || !videos.size) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; position(); });
  }
  addEventListener("scroll", schedule, true);
  addEventListener("resize", schedule);
  document.addEventListener("visibilitychange", schedule);
  setInterval(() => {
    if (document.hidden) return;
    document.querySelectorAll("video").forEach(v => { if (!videos.has(v)) attach(v); });
    position();
  }, 1200);
  watch(document);
  position();
})();
