"use strict";
const el=id=>document.getElementById(id);
el("keep").onclick=()=>window.close();
async function load(){
  const key=location.hash.slice(1);
  const item=(await chrome.storage.session.get(key))[key];
  if(!item?.url)return;
  const url=new URL(item.url);
  const name=/\.[a-z0-9]{1,8}$/i.test(item.name||"")?item.name:url.pathname.split("/").pop()||"download";
  const size=item.size>0?(item.size/1048576).toFixed(2)+" MiB":"Size unknown";
  el("meta").textContent=[url.hostname,item.mime,size,item.resumable?"Resumable":""].filter(Boolean).join(" • ");
  el("name").value=name;
  el("category").value=item.image||/^image\//.test(item.mime)||/\.(png|jpe?g|gif|webp)$/i.test(name)?"Images":
    /^video\//.test(item.mime)||/\.(mkv|mp4|mov|webm)$/i.test(name)?"Video":
    /^audio\//.test(item.mime)||/\.(mp3|wav|flac)$/i.test(name)?"Audio":
    /\.(zip|rar|7z|tar|gz)$/i.test(name)?"Archives":item.mime==="application/pdf"||/\.(pdf|txt|docx|xlsx)$/i.test(name)?"Documents":"Other";
  const paused=Number.isInteger(item.id);
  el("keep").textContent=paused?"Keep in Chrome":"Cancel";
  el("notice").textContent=(paused?"Switching cancels the paused Chrome transfer after DEDM accepts the job. ":"")+
    "Only send trusted public links. DEDM receives the URL without your browser login.";
  const send=el("send");
  send.disabled=false;
  el("time").onchange=()=>send.textContent=el("time").value?"Schedule in DEDM":"Start in DEDM";
  send.onclick=async event=>{
    if(!event.isTrusted||send.disabled)return;
    const start=el("time").value?new Date(el("time").value).getTime()/1000:0;
    if(start && start<=Date.now()/1000){el("status").textContent="Choose a future time.";return}
    send.disabled=true;
    try {
      const result=await chrome.runtime.sendMessage({type:"queue-file",name:el("name").value,
        category:el("category").value,start});
      if(result==="Queued"){window.close();return}
      el("status").textContent=result||"Check pairing.";
    } catch { el("status").textContent="Open DEDM and check pairing."; }
    send.disabled=false;
  };
}
load().catch(()=>el("status").textContent="Review unavailable. Check your Chrome downloads.");
