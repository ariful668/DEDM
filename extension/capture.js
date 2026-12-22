// Only pause eligible transfers after the user enables capture and pairs.
const localStore = chrome.storage.session;
const getEntry = async key => (await localStore.get(key))[key];
const pending = id => "review-"+id;
const directURL = raw => {
  try {
    const url = new URL(raw);
    return /^https?:$/.test(url.protocol) && !url.username && !url.password &&
      raw.length <= 6000 && !url.hash;
  } catch { return false; }
};
async function desktop(path, body="") {
  const key = await getEntry("pairing");
  if (!key) throw Error("Pair DEDM first");
  const response = await fetch("http://127.0.0.1:49683/"+path, {
    method:"POST", redirect:"error", credentials:"omit", body,
    headers:{Authorization:"Bearer "+key}, signal:AbortSignal.timeout(3500)
  });
  if (!response.ok) throw Error("Check browser pairing");
  return response;
}

chrome.runtime.onInstalled.addListener(()=>{
  chrome.contextMenus.removeAll(()=>{
    chrome.contextMenus.create({id:"dedm-image",title:"Download image with DEDM",contexts:["image"]});
    chrome.contextMenus.create({id:"dedm-link",title:"Download link with DEDM",contexts:["link"]});
  });
});

async function review(data) {
  const key = "item-"+crypto.randomUUID();
  await localStore.set({[key]:data});
  try {
    const w = await chrome.windows.create({type:"popup",width:565,height:555,
      url:chrome.runtime.getURL("file.html")+"#"+key});
    await localStore.set({[pending(w.id)]:key});
  } catch (error) {
    await localStore.remove(key);
    throw error;
  }
}

chrome.contextMenus.onClicked.addListener((info,tab)=>{
  if (!tab || tab.incognito || !["dedm-image","dedm-link"].includes(info.menuItemId)) return;
  const image=info.menuItemId==="dedm-image";
  const url=image?info.srcUrl:info.linkUrl;
  if (directURL(url)) review({url,image});
});

async function resume(id) {
  if (Number.isInteger(id)) await chrome.downloads.resume(id).catch(()=>{});
}

function excluded(item, filters) {
  if (!filters) return false;
  const {extensions, domains}=filters;
  const names=[item.filename||""];
  for (const raw of [item.url,item.finalUrl,item.referrer]) {
    if (!raw) continue;
    try {
      const url=new URL(raw);
      const host=url.hostname.toLowerCase().replace(/\.$/,"");
      if (domains.some(d=>host===d || host.endsWith("."+d))) return true;
      if (raw!==item.referrer || raw===item.url || raw===item.finalUrl)
        names.push(decodeURIComponent(url.pathname));
    } catch { return true; } // Keep ambiguous downloads in the browser.
  }
  return names.some(name=>extensions.some(ext=>name.toLowerCase().endsWith("."+ext)));
}

async function intercept(item) {
  if (item.state!=="in_progress" || item.paused || item.incognito || item.byExtensionId ||
      item.danger!=="safe" || !directURL(item.url) ||
      !(await getEntry("capture")) || (await getEntry("nativeUntil"))>Date.now()) return;
  if (excluded(item,await getEntry("exclusions"))) return;
  const name=(item.filename||"").split(/[\\/]/).pop();
  if (!/\.(mp4|webm|mkv|mov|mp3|flac|pdf|zip|7z|rar|png|jpg|jpeg|webp)$/i.test(name||new URL(item.url).pathname)
      && !/^(video\/|audio\/|image\/|application\/(pdf|zip|octet-stream))/.test(item.mime||"")) return;
  try {
    await desktop("pair");
    await chrome.downloads.pause(item.id);
  } catch { return; }
  try {
    const [now]=await chrome.downloads.search({id:item.id});
    if (!now?.paused || now.state!=="in_progress" || now.danger!=="safe" ||
        excluded(now,await getEntry("exclusions"))) {
      await resume(item.id);return;
    }
    await review({id:item.id,url:item.url,name:(now.filename||name).split(/[\\/]/).pop(),
      size:now.totalBytes,mime:now.mime,resumable:now.canResume});
  } catch { await resume(item.id); }
}

function register() {
  const event=chrome.downloads?.onCreated;
  if(event && !event.hasListener(intercept))event.addListener(intercept);
}
register();
chrome.permissions.onAdded.addListener(register);
chrome.windows.onRemoved.addListener(async id=>{
  const key=await getEntry(pending(id));
  if(!key)return;
  const item=await getEntry(key);
  await localStore.remove([pending(id),key]);
  if(item && !item.sent)await resume(item.id);
});

chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
  if (!sender.url?.startsWith(chrome.runtime.getURL("file.html")+"#item-") ||
      sender.id!==chrome.runtime.id || msg.type!=="queue-file") return;
  const key=new URL(sender.url).hash.slice(1);
  (async()=>{
    const item=await getEntry(key);
    if(!item || item.sent || !directURL(item.url)) return "Review expired.";
    if(Number.isInteger(item.id)){
      const [now]=await chrome.downloads.search({id:item.id});
      if(!now?.paused || now.state!=="in_progress" || now.url!==item.url || now.danger!=="safe")
        return "Chrome download changed. Check Downloads.";
    }
    const r=await desktop("file",JSON.stringify({url:item.url,category:msg.category,
      name:msg.name,start:msg.start}));
    const result=await r.json();
    if(!result.added)return result.error||"Already queued in DEDM.";
    await localStore.set({[key]:{sent:true}});
    if(Number.isInteger(item.id))await chrome.downloads.cancel(item.id);
    return "Queued";
  })().then(reply,()=>reply("Check DEDM pairing and the download list."));
  return true;
});
