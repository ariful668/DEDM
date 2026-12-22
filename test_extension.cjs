// Isolated unit tests, no real browser profile or site is involved.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const test = require("node:test");
const source = name => fs.readFileSync(__dirname+"/extension/"+name+".js","utf-8");
const id="a".repeat(32);
const base="chrome-extension://"+id+"/";
const page="https://example.org/video";
const src=page+".mp4";
function overlay() {
  let handler, scan;
  const hosts=[], videos=[], btns=[], sends=[];
  const document={
    hidden:false, addEventListener:(type,fn)=>{if(type==="encrypted")handler=fn},
    querySelectorAll:()=>videos, documentElement:{append:h=>hosts.push(h)},
    createElement:()=>({style:{},dataset:{},addEventListener(){},removeAttribute(){},isConnected:true,attachShadow:()=>({append:b=>btns.push(b)}),
      getAttribute(){return this.css},setAttribute(_,v){this.css=v},remove(){this.isConnected=false}})
  };
  vm.runInNewContext(source("overlay"),{
    document,innerWidth:900,innerHeight:700,MutationObserver:class{observe(){}},
    getComputedStyle:()=>({visibility:"visible",opacity:"1"}),
    location:{href:page}, addEventListener(){},setTimeout:fn=>fn(),setInterval:fn=>scan=fn,
    chrome:{runtime:{onConnect:{addListener(){}},sendMessage:async msg=>{sends.push(msg.url);return "Sent"}}}
  });
  const video={localName:"video",addEventListener(){},isConnected:true,currentSrc:src,
    getBoundingClientRect:()=>({width:600,height:400,top:50,right:700,bottom:450})};
  videos.push(video);scan();scan();
  return {btns,hosts,sends,video,scan,encrypted:()=>handler({target:video})};
}
const evt={isTrusted:true,stopPropagation(){}};
test("dynamic video gets one button, no automatic submission; hidden after removal",async()=>{
  const t=overlay();assert.equal(t.btns.length,1);assert.match(t.hosts[0].css,/fixed/);
  await t.btns[0].onclick({isTrusted:false});assert.equal(t.sends.length,0);
  await t.btns[0].onclick(evt);assert.deepEqual(t.sends,[src]);
  t.video.isConnected=false;t.scan();assert.equal(t.hosts[0].isConnected,false);
});
test("blob offers the page, encrypted video offers nothing",async()=>{
  const t=overlay();t.video.currentSrc="blob:local";
  await t.btns[0].onclick(evt);assert.deepEqual(t.sends,[page]);
  t.encrypted();t.scan();assert.match(t.hosts[0].css,/display:none/);
  await t.btns[0].onclick(evt);assert.deepEqual(t.sends,[page]);
});
test("respect a native player's nodownload control",async()=>{
  const t=overlay();
  t.video.controlsList={contains:flag=>flag==="nodownload"};
  t.scan();assert.match(t.hosts[0].css,/fixed/);
  assert.equal(t.hosts[0].dataset.state,"restricted");
  await t.btns[0].onclick(evt);assert.equal(t.sends.length,0);
  assert.equal(t.hosts[0].dataset.info,"open");
});
test("pairing required, fixed loopback target, reject credential and non-web URLs",async()=>{
  let receive,pairing;const sent=[];
  const chrome={runtime:{id,getURL:f=>base+f,onMessage:{addListener:fn=>receive=fn}},
    storage:{session:{get:async()=>({pairing})}}};
  vm.runInNewContext(source("worker"),{chrome,URL,AbortSignal,
    fetch:async(url,init)=>{sent.push([url,init]);return {ok:true}}});
  const send=(url,sender={id,tab:{}})=>new Promise(resolve=>receive({url,type:"offer"},sender,resolve));
  assert.match(await send(src),/Pair/);pairing="1".repeat(40);
  assert.equal(await send("file:///test"),"Unsupported");
  assert.equal(await send("https://a:b@example.org/test"),"Unsupported");
  assert.equal(sent.length,0);assert.equal(await send(src),"Sent to DEDM");
  assert.equal(await send(page,{id,url:base+"pair.html"}),"Sent to DEDM");
  assert.equal(sent[0][0],"http://127.0.0.1:49683/offer");
  assert.equal(sent[0][1].body,src);assert.equal(sent[0][1].headers.Authorization,"Bearer "+pairing);
  assert.equal(sent[1][1].body,page);
});

test("format actions require the popup or a matching top-level YouTube watch page",async()=>{
  let receive;
  const sent=[];
  const chrome={runtime:{id,getURL:f=>base+f,onMessage:{addListener:fn=>receive=fn}},
    storage:{session:{get:async()=>({pairing:"a".repeat(40)})}}};
  vm.runInNewContext(source("worker"),{chrome,URL,AbortSignal,
    fetch:async(url,init)=>{sent.push([url,init]);return {ok:true,json:async()=>({formats:[{id:"137+140"}]})}}});
  const watch="https://www.youtube.com/watch?v=testvideo01";
  const sender={id,tab:{},url:watch,frameId:0};
  for (const bad of [{frameId:1},{url:watch+"2"},{url:watch.replace(".com",".com.example")}]) {
    assert.equal(receive({type:"formats",url:watch},{...sender,...bad},()=>{}),undefined);
  }
  assert.equal(receive({type:"formats",url:watch+"&private=1"},sender,()=>{}),undefined);
  const url="https://vimeo.com/123";
  assert.equal(receive({type:"formats",url},{id,tab:{}},()=>{}),undefined);
  assert.equal(sent.length,0);
  const send=message=>new Promise(resolve=>receive(message,{id,url:base+"pair.html"},resolve));
  assert.equal((await send({type:"formats",url})).formats[0].id,"137+140");
  assert.equal(await send({type:"select",url,id:"137+140"}),"Sent to DEDM");
  assert.equal(sent[0][0],"http://127.0.0.1:49683/formats");
  assert.equal(sent[1][0],"http://127.0.0.1:49683/select");
  assert.equal(sent[1][1].headers["X-DEDM-Format"],"137+140");
  assert.equal(sent[1][1].credentials,"omit");
});

test("right-click passes only an explicit public image to the local review window",async()=>{
  const state={}, windows=[];
  let clicked;
  const chrome={storage:{session:{set:async x=>Object.assign(state,x),get:async()=>state}},
    runtime:{onInstalled:{addListener(){}},onMessage:{addListener(){}},getURL:f=>base+f},
    contextMenus:{onClicked:{addListener:fn=>clicked=fn}},permissions:{onAdded:{addListener(){}}},
    windows:{onRemoved:{addListener(){}},create:async data=>{windows.push(data);return {id:99}}}};
  vm.runInNewContext(source("capture"),{chrome,crypto:require("node:crypto"),URL});
  const pick=(url,incognito=false)=>clicked({menuItemId:"dedm-image",srcUrl:url},{incognito});
  pick("file:///sensitive");pick("https://example.org/a.png",true);pick("blob:https://example.org/a");
  assert.equal(windows.length,0);
  pick("https://example.org/photo.jpg");
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(windows.length,1);
  assert.ok(windows[0].url.startsWith(base+"file.html#item-"));
  assert.ok(!windows[0].url.includes("example.org"));
  assert.equal(state[state["review-99"]].url,"https://example.org/photo.jpg");
});

test("capture filters check domain boundaries, redirects and late filenames",async()=>{
  const state={pairing:"paired",capture:true,exclusions:{extensions:["pdf","tar.gz"],domains:["example.org"]}};
  const events=[];
  const item={id:1,url:"https://notexample.org/file.zip",state:"in_progress",danger:"safe"};
  let intercept;
  const chrome={storage:{session:{get:async()=>state,set:async()=>{}}},
    runtime:{onInstalled:{addListener(){}},onMessage:{addListener(){}},getURL:f=>base+f},
    contextMenus:{onClicked:{addListener(){}}},permissions:{onAdded:{addListener(){}}},
    downloads:{onCreated:{hasListener:()=>false,addListener:fn=>intercept=fn},
      pause:async()=>events.push("pause"),resume:async()=>events.push("resume"),
      search:async()=>[{...item,paused:true,filename:"late.PDF"}]},
    windows:{onRemoved:{addListener(){}},create:async()=>{events.push("review");return {id:99}}}};
  vm.runInNewContext(source("capture"),{chrome,URL,AbortSignal,crypto:require("node:crypto"),
    fetch:async()=>{events.push("pair");return {ok:true}}});
  for (const extra of [
    {url:"https://example.org/a.zip"},{finalUrl:"https://CDN.EXAMPLE.ORG./a.zip"},
    {referrer:"https://example.org/files"},{filename:"C:\\Temp\\manual.PDF"},
    {finalUrl:"https://cdn.test/a%2Etar.GZ?q=1"},{url:"https://else.test/a.PDF?x=1"}
  ])await intercept({...item,...extra});
  assert.deepEqual(events,[]);
  await intercept(item);
  assert.deepEqual(events,["pair","pause","resume"]);
  events.length=0;
  delete state.exclusions;
  await intercept(item);
  assert.deepEqual(events,["pair","pause","review"]);
});

test("exclusion UI normalizes, validates and clears session rules",async()=>{
  const fields={},state={};
  const chrome={storage:{session:{set:async data=>Object.assign(state,data),get:async()=>state}}};
  const document={querySelector:id=>fields[id]??={value:"",focus(){}}};
  const script=source("pair");
  vm.runInNewContext(script.slice(script.indexOf("const excludeForm=")),{chrome,document});
  await new Promise(resolve=>setImmediate(resolve));
  const submit=()=>fields["#exclusions"].onsubmit({preventDefault(){}});
  fields["#skip-ext"].value=".PDF tar.gz";
  fields["#skip-domains"].value="https://example.org";
  await submit();assert.equal(state.exclusions,undefined);
  fields["#skip-domains"].value="Example.ORG, files.test";
  await submit();
  assert.deepEqual([...state.exclusions.extensions],["pdf","tar.gz"]);
  assert.deepEqual([...state.exclusions.domains],["example.org","files.test"]);
  fields["#skip-ext"].value=fields["#skip-domains"].value="";
  await submit();
  assert.equal(state.exclusions.domains.length+state.exclusions.extensions.length,0);
});
