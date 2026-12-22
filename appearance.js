// Personalization stays local. Clicking Apply is the only persistence point.
window.addEventListener("pywebviewready",async()=>{
 const root=document.documentElement;
 const presets={
  simple:{compact:false,sidebar:false,details:false,stats:false},
  balanced:{compact:false,sidebar:false,details:true,stats:true},
  power:{compact:true,sidebar:true,details:true,stats:true}
 };
 const defaults={preset:"balanced",theme:"dark",accent:"mint",...presets.balanced,
  reduced:false,sound:false,completion:true};
 const system=matchMedia("(prefers-color-scheme: light)");
 const settings=$("settings"), open=elem("button","Setup guide");
 open.id="guide";open.prepend(icon("tune"));settings.before(open);
 const dialog=elem("dialog");
 dialog.id="appearance";
 dialog.setAttribute("aria-labelledby","guideHeading");
 dialog.innerHTML=`
 <h2 id="guideHeading">Make DEDM yours</h2>
 <p>Choose a layout, then fine-tune it. Changes preview immediately.</p>
 <div class="modes">
  <button data-mode="simple">Simple<small>Files first</small></button>
  <button data-mode="balanced">Balanced<small>Full dashboard</small></button>
  <button data-mode="power">Power<small>More rows</small></button>
 </div>
 <div class="flex">
  <label>Theme<select id="theme"><option value="system">System</option><option value="dark">Dark</option><option value="light">Light</option></select></label>
  <label>Accent<select id="accent"><option value="mint">Mint</option><option value="sky">Sky</option><option value="violet">Violet</option><option value="amber">Amber</option></select></label>
 </div>
 <div class="choices">
  <label><input id="dense" type="checkbox"> Compact rows</label>
  <label><input id="sidebar" type="checkbox"> Icon sidebar</label>
  <label><input id="details" type="checkbox"> File details</label>
  <label><input id="stats" type="checkbox"> Speed dashboard</label>
  <label><input id="reduced" type="checkbox"> Reduce visual effects</label>
  <label><input id="completion" type="checkbox"> Completion banner</label>
  <label><input id="sound" type="checkbox"> Completion sound</label>
  <button class="link" id="tryTone">Play sample</button>
 </div>
 <div class="flex"><button id="restore" class="link">Restore defaults</button><div class="spacer"></div>
 <button id="dismiss">Cancel</button><button class="primary" id="applyStyle">Apply</button></div>`;
 document.body.append(dialog);
 for(const btn of document.querySelectorAll("aside button")){
  const title=btn.firstElementChild?.nextSibling?.textContent.trim()||btn.textContent.trim();
  btn.title=title;btn.setAttribute("aria-label",title);
 }
 const fields=["compact","sidebar","details","stats","reduced","sound","completion"];
 const field=k=>$(k==="compact"?"dense":k);
 let saved={...defaults},draft,context;
 function apply(config){
  root.dataset.theme=config.theme==="system"?(system.matches?"light":"dark"):config.theme;
  root.dataset.accent=config.accent;
  for(const k of ["sidebar","details","stats","reduced"])root.classList.toggle("ui-"+k,config[k]);
  $("list").classList.toggle("compact",config.compact);
  $("compact").setAttribute("aria-pressed",config.compact);
 }
 function preview(){
  apply(draft);
  for(const key of fields)field(key).checked=draft[key];
  for(const key of ["theme","accent"])$(key).value=draft[key];
  for(const btn of dialog.querySelectorAll("[data-mode]")){
   btn.setAttribute("aria-pressed",btn.dataset.mode===draft.preset);
  }
 }
 function enableAudio(){
  context??=new AudioContext();
  if(context.state==="suspended")context.resume().catch(()=>{});
 }
 function playTone(){
  if(!context)return;
  const osc=context.createOscillator(),gain=context.createGain(),now=context.currentTime;
  osc.frequency.value=740;
  gain.gain.setValueAtTime(0.04,now);
  gain.gain.exponentialRampToValueAtTime(0.0001,now+0.27);
  osc.connect(gain).connect(context.destination);osc.start();osc.stop(now+0.3);
 }
 $("tryTone").onclick=()=>{enableAudio();playTone()};
 document.addEventListener("pointerdown",()=>{if(saved.sound)enableAudio()});
 for(const btn of dialog.querySelectorAll("[data-mode]")){
  btn.onclick=()=>{const preset=btn.dataset.mode;Object.assign(draft,presets[preset],{preset});preview()};
 }
 dialog.onchange=()=>{
  for(const key of fields)draft[key]=field(key).checked;
  draft.theme=$("theme").value;draft.accent=$("accent").value;apply(draft);
 };
 $("restore").onclick=()=>{draft={...defaults};preview()};
 $("dismiss").onclick=()=>dialog.close();
 dialog.onclose=()=>apply(saved);
 $("applyStyle").onclick=async()=>{
  if(draft.sound)enableAudio();
  const change={...draft};
  $("applyStyle").disabled=true;
  try{
   if(await api.save_appearance(change)===false)throw Error();
   saved=change;
   apply(saved);dialog.close();
  }catch{dialog.close();show("Could not save appearance settings.")}
  finally{$("applyStyle").disabled=false}
 };
 open.onclick=()=>{draft={...saved};preview();dialog.showModal()};
 $("compact").addEventListener("click",()=>{saved.compact=$("list").classList.contains("compact")});
 system.onchange=()=>apply(dialog.open?draft:saved);
 let completed;
 new MutationObserver(()=>{
  if(!snap)return;
  const now=new Set(snap.rows.filter(j=>j.stage==="Complete").map(j=>j.key));
  if(completed){
   const count=[...now].filter(key=>!completed.has(key)).length;
   if(count&&saved.completion&&!snap.error)show(count===1?"Download complete":count+" downloads complete");
   if(count&&saved.sound)playTone();
  }
  completed=now;
 }).observe($("list"),{childList:true});
 if(typeof api.appearance==="function"){
  try{saved={...defaults,...await api.appearance()}}
  catch{show("Could not load appearance settings.")}
 }
 apply(saved);
});
