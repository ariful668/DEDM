"use strict";
const $ = id => document.getElementById(id);
const paths = {
 rows:"M4 5h16M4 10h16M4 15h16M4 20h16",
 search:"M17 17l5 5M3 10a7 7 0 1 0 14 0 7 7 0 1 0-14 0",
 file:"M6 3h8l5 5v13H6zM14 3v6h5M9 13h7M9 17h5",
 audio:"M9 18V5l11-2v13M9 18a3 3 0 1 1-3-3h3M20 16a3 3 0 1 1-3-3h3",
 download:"M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",plus:"M12 4v16M4 12h16",
 activity:"M2 12h5l3-8 4 16 3-8h5",check:"M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0m5 0 3 3 5-6",
 play:"M6 4v16l13-8z",pause:"M8 5v14M16 5v14",folder:"M3 5h7l2 3h9v12H3z",
 all:"M3 4h7v7H3zM14 4h7v7h-7zM3 15h7v6H3zM14 15h7v6h-7z",
 clock:"M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0m9-5v5l4 2",
 link:"M10 13a4 4 0 0 0 6 0l4-4a4 4 0 0 0-6-6l-3 3m3 5a4 4 0 0 0-6 0l-4 4a4 4 0 0 0 6 6l3-3",
 tune:"M3 7h5m4 0h9M3 17h9m4 0h5M8 4v6h4V4zM12 14v6h4v-6z",
 cross:"M6 6l12 12M18 6 6 18",alert:"M12 4 2 20h20zM12 10v4m0 3v.1",
 film:"M3 5h18v14H3zM9 9v6l6-3z"
};
function icon(name) {
 const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
 svg.setAttribute("viewBox","0 0 24 24");
 const path = document.createElementNS(svg.namespaceURI,"path");
 path.setAttribute("d",paths[name]);svg.append(path);return svg;
}
document.querySelectorAll("[data-icon]").forEach(el=>el.prepend(icon(el.dataset.icon)));
document.querySelectorAll("[data-close]").forEach(b=>b.onclick=()=>b.closest("dialog").close());
const active = j=>["Downloading","Starting","Processing","Pausing","Queued"].includes(j.stage);
const tabs = [
 ["All downloads","all",()=>true],["In progress","download",active],["Scheduled","clock",j=>j.stage==="Scheduled"],
 ["Paused","pause",j=>j.stage==="Paused"],["Completed","check",j=>j.stage==="Complete"],["Failed","alert",j=>j.stage==="Failed"]
];
let tab=0, snap, api, last="", notice, busy=false;
function show(text){
 clearTimeout(notice);$("toast").textContent=text;$("toast").hidden=false;
 notice=setTimeout(()=>$("toast").hidden=true,4600);
}
function elem(tag,text,cls){
 const node=document.createElement(tag);node.textContent=text||"";if(cls)node.className=cls;return node;
}
tabs.forEach(([title,image],i)=>{
 const btn=elem("button",title);btn.prepend(icon(image));btn.append(elem("b","0"));
 btn.onclick=()=>{tab=i;$("search").value="";render()};$("nav").append(btn);
});
const mib=n=>(n/1048576).toFixed(1)+" MiB";
const points=new Array(45).fill(0);
function graph(speed){
 points.shift();points.push(speed);
 const ctx=$("graph").getContext("2d"), peak=Math.max(.01,...points)*1.16;
 ctx.clearRect(0,0,380,150);ctx.beginPath();
 points.forEach((v,i)=>ctx.lineTo(380*i/44,140-130*v/peak));
 ctx.lineWidth=3;ctx.strokeStyle="#74f1d2";ctx.stroke();ctx.lineTo(380,150);ctx.lineTo(0,150);
 const grad=ctx.createLinearGradient(0,10,0,150);
 grad.addColorStop(0,"#79ffdf6b");grad.addColorStop(1,"#79ffdf00");ctx.fillStyle=grad;ctx.fill();
}
const fileTypes = {
 Video: /\.(mp4|m4v|webm|mkv|mov|avi|mpeg|mpg|wmv|flv|ts)$/i,
 Audio: /\.(mp3|m4a|wav|ogg|flac|aac|opus|wma)$/i,
 Archives: /\.(zip|7z|tar|gz|tgz|bz2|rar|xz|zst)$/i,
 Documents: /\.(pdf|docx?|xlsx?|pptx?|txt|md|csv|epub|rtf|odt)$/i,
 Images: /\.(png|jpe?g|webp|gif|svg|avif|heic|bmp|tiff?)$/i
};
function categoryOf(job){
 if(job.profile==="Audio only")return "Audio";
 if(job.profile!=="Direct file")return "Video";
 return Object.keys(fileTypes).find(type=>fileTypes[type].test(job.name||""))||"Other";
}
function render(){
 if(!snap)return;
 const rows=snap.rows;
 $("title").textContent=tabs[tab][0];
 $("subtitle").textContent=rows.length+(rows.length===1?" item":" items")+" in your library";
 [...$("nav").children].forEach((b,i)=>{
  b.classList.toggle("chosen",i===tab);b.lastChild.textContent=rows.filter(tabs[i][2]).length;
 });
 const term=$("search").value.toLowerCase();
 const category=$("category").value;
 const filtering=term||category;
 const visible=rows.filter(tabs[tab][2]).filter(j=>!category||categoryOf(j)===category)
  .filter(j=>(j.host+" "+(j.name||"")).toLowerCase().includes(term));
 const sort=$("sort").value;
 if(sort==="name")visible.sort((a,b)=>(a.name||a.host).localeCompare(b.name||b.host));
 if(sort==="size")visible.sort((a,b)=>(b.size||b.total||0)-(a.size||a.total||0));
 if(sort==="speed")visible.sort((a,b)=>(b.speed||0)-(a.speed||0));
 document.querySelector(".columns").hidden=!visible.length;
 const hash=JSON.stringify([tab,term,category,visible]);
 if(hash===last)return;last=hash;
 const list=$("list"),scroll=list.scrollTop;
 list.replaceChildren();
 if(!visible.length){
  const empty=elem("div","","empty"),art=elem("div","","art");art.append(icon("download"));
  empty.append(art,elem("h2",filtering?"No matches":tab?"No items here":"Ready for your first download"),
   elem("p",filtering?"Try another category or search term.":tab?"Items will appear here as their status changes.":"Add a video link or send one from your browser using the DEDM extension."));
  if(!filtering&&!tab){
   const add=elem("button","Add a link","primary");
   add.prepend(icon("plus"));add.onclick=openAdd;empty.append(add);
  }
  list.append(empty);return;
 }
 for(const j of visible){
  const row=elem("div","","item"),tile=elem("span","","tile");row.classList.add(j.stage.toLowerCase());
  tile.append(icon(j.profile==="Audio only"?"audio":j.profile==="Direct file"?"file":"film"));
  const desc=elem("div"),name=elem("strong",j.name||j.host);name.title=name.textContent+(j.sha256?" · SHA-256 "+j.sha256:"");
  desc.append(name,elem("small",(j.selection?"Format "+j.selection:j.profile)+(j.name?"  ·  "+j.host:"")));
  const complete=j.stage==="Complete",failed=j.stage==="Failed",running=j.stage==="Downloading";
  const pct=complete?100:j.total?Math.min(100,100*(j.done||0)/j.total):0;
  const progress=elem("div"),track=elem("div","","track"),fill=elem("div");fill.style.width=pct+"%";
  track.setAttribute("role","progressbar");
  track.setAttribute("aria-label",name.textContent);
  if(complete||j.total)track.setAttribute("aria-valuenow",Math.round(pct));
  track.append(fill); progress.append(elem("small",complete?mib(j.size):j.total?pct.toFixed(1)+"%  ·  "+mib(j.total):mib(j.done||0)),track);
  const info=elem("div"),label=elem("strong",j.stage,failed?"bad":complete?"ok":"");
  info.append(label,elem("small",failed?j.reason:running?mib(j.speed||0)+"/s"+(j.eta?" · "+j.eta+"s":""):j.stage==="Scheduled"?new Date(j.start*1000).toLocaleString():complete?"Saved":j.limit));
  if(failed && j.hint){
   const help=elem("button","Details","link");
   help.onclick=()=>{
    $("problemTitle").textContent=j.reason;
    $("problemText").textContent=j.hint;
    $("problem").showModal();
   };
   info.append(document.createElement("br"),help);
  }
  const actions=elem("div","","flex");
  function control(img,title,fn){
   const b=elem("button");b.title=title;b.setAttribute("aria-label",title);b.append(icon(img));b.onclick=fn;actions.append(b);
  }
  if(failed||j.stage==="Paused")control("play","Resume or retry",()=>api.action(j.key,"resume"));
  else if(!complete)control("pause","Pause",()=>api.action(j.key,"pause"));
  control("folder","Open folder",()=>api.open_folder(j.key));
  if(!active(j))control("cross","Remove from list, keep files",()=>api.action(j.key,"remove"));
  row.append(tile,desc,progress,info,actions);list.append(row);
 }
 list.scrollTop=scroll;
}
const offers=[];
let selectedFormat=null;
$("add").addEventListener("close",()=>{
 if(selectedFormat){
  $("urls").value="";
  $("urls").readOnly=false;
  $("profile").disabled=false;
  $("selectedFormat").hidden=true;
  selectedFormat=null;
 }
});
function openAdd(){
 if(!$("add").open){$("validation").textContent="";$("add").showModal()}
 $("urls").focus();
}
async function poll(){
 if(busy)return;busy=true;
 try {
  snap=await api.snapshot();
  const speed=snap.rows.reduce((n,j)=>n+(j.stage==="Downloading"?j.speed||0:0),0)/1048576;
  $("speed").textContent=speed.toFixed(2);graph(speed);
  $("active").textContent=snap.active;$("capacity").textContent="of "+snap.limit+" slots";
  const finished=snap.rows.filter(j=>j.stage==="Complete");
  $("done").textContent=finished.length;$("size").textContent=mib(finished.reduce((n,j)=>n+j.size,0));
  $("meter").style.setProperty("--value",100*snap.active/snap.limit+"%");
  $("finish").style.setProperty("--value",100*finished.length/Math.max(1,snap.rows.length)+"%");
  $("bridge").classList.toggle("ok",!!snap.verified);
  $("bridge").textContent=snap.verified?"Browser verified":snap.pairing?"Waiting for browser":"Local receiver off";
  $("pairStatus").textContent=snap.verified?"Pairing verified for this session.":"Waiting for the browser extension…";
  $("dest").textContent=snap.dest;$("dest").title=snap.dest;
  if(snap.error)show(snap.error);
  offers.push(...snap.offers);
  if(offers.length&&!selectedFormat&&!document.querySelector("dialog[open]")){
   const offer=offers[0];
   if(typeof offer==="string"){
    $("urls").value=[$("urls").value,offers.shift()].filter(Boolean).join("\n");
   }else if(!$("urls").value.trim()){
    selectedFormat=offers.shift();
    $("urls").value=offer.url;
    $("urls").readOnly=true;
    $("profile").value="Best video";
    $("profile").disabled=true;
    $("selectedFormat").textContent="Selected format: "+offer.label;
    $("selectedFormat").hidden=false;
   }else{
    show("Review your pending links before accepting the next format.");
   }
   openAdd();
  }
  render();
 } finally {busy=false}
}
window.addEventListener("pywebviewready",async()=>{
 api=window.pywebview.api;
 $("new").onclick=openAdd;$("search").oninput=render;$("sort").onchange=render;
 $("category").onchange=render;
 $("compact").onclick=()=>{
  $("compact").setAttribute("aria-pressed",$("list").classList.toggle("compact"));
 };
 document.addEventListener("keydown",e=>{
  if(!e.ctrlKey||document.querySelector("dialog[open]"))return;
  if(e.key.toLowerCase()==="k"){e.preventDefault();$("search").select()}
  if(e.key.toLowerCase()==="n"){e.preventDefault();openAdd()}
 });
 $("another").onclick=()=>{$("problem").close();openAdd()};
 $("submit").onclick=async()=>{
  const time=$("start").value?new Date($("start").value).getTime()/1000:0;
  const res=await api.enqueue($("urls").value,$("profile").value,$("rate").value,$("subs").checked,time,selectedFormat?.selection||null);
  if(res.error){$("validation").textContent=res.error;return}
  $("urls").value="";$("start").value="";$("add").close();tab=0;$("search").value="";$("category").value="";
  show(res.added+" added · "+res.skipped+" duplicates skipped");poll();
 };
 for(const action of ["pause","resume","clear"])$(action).onclick=()=>api.action("",action);
 $("convert").onclick=()=>$("exportMedia").showModal();
 $("exportStart").onclick=async()=>{
  const status=$("exportStatus");
  const start=$("clipStart"), length=$("clipLength");
  if(!start.reportValidity()||!length.reportValidity())return;
  const controls=$("exportMedia").querySelectorAll("input,select,#exportStart");
  controls.forEach(el=>el.disabled=true);
  status.textContent="Choose a source and a new output name. DEDM will then export the file.";
  try{
   status.textContent=await api.export_media($("exportFormat").value,start.valueAsNumber,
    length.value===""?null:length.valueAsNumber,$("smaller").checked);
  }catch{
   status.textContent="Unable to export. Check your installation.";
  }finally{
   controls.forEach(el=>el.disabled=false);
   if(!$("exportMedia").open)show(status.textContent);
  }
 };
 $("settings").onclick=()=>{
  $("slots").value=String(snap.limit);$("connections").value=String(snap.connections||8);$("remember").checked=snap.remember;$("prefs").showModal();
 };
 $("save").onclick=async()=>{await api.configure($("remember").checked,Number($("slots").value),Number($("connections").value));$("prefs").close()};
 $("choose").onclick=()=>api.choose();$("folder").onclick=()=>api.open_folder("");
 $("showext").onclick=()=>api.extension();
 $("pair").onclick=async()=>{
  try{$("code").value=await api.pair();$("pairing").showModal();$("code").select()}
  catch{show("Local receiver unavailable. Check port 49683.")}
 };
 await poll();setInterval(poll,650);
 document.documentElement.dataset.ready="true";
});
window.addEventListener("unhandledrejection",()=>show("Operation failed. Check the output folder and app setup."));

