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
    createElement:()=>({style:{},isConnected:true,attachShadow:()=>({append:b=>btns.push(b)}),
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
  t.scan();assert.match(t.hosts[0].css,/display:none/);
  await t.btns[0].onclick(evt);assert.equal(t.sends.length,0);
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

test("only the popup can inspect formats and select a reviewed format",async()=>{
  let receive;
  const sent=[];
  const chrome={runtime:{id,getURL:f=>base+f,onMessage:{addListener:fn=>receive=fn}},
    storage:{session:{get:async()=>({pairing:"a".repeat(40)})}}};
  vm.runInNewContext(source("worker"),{chrome,URL,AbortSignal,
    fetch:async(url,init)=>{sent.push([url,init]);return {ok:true,json:async()=>({formats:[{id:"137+140"}]})}}});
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
