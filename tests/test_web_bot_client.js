/* Exercise browser boot/clock adaptation with synthetic exports; no game assets. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const crypto = require("node:crypto");
const delay = ms => new Promise(resolve => setTimeout(resolve,ms));

async function check(mode, adaptive, olderEngine=false, entry=false) {
  const nodes = new Map();
  const el = id => {
    if (!nodes.has(id)) nodes.set(id,{});
    return nodes.get(id);
  };
  const dirs = [], files = [], delivered = [];
  const heap = new Uint8Array(2048);
  let sent = false, payloadReceived = false, inited = false, reportedRules;
  const configuredEntry = [];
  let wasmNow = 100;
  const navigation = mode === "nf-guns";
  const batches = [];
  let flush;
  const clockCmd = new Uint8Array(20+28);
  clockCmd.set(Buffer.from("JKCP")); clockCmd[4]=1; clockCmd[5]=16;
  const view = new DataView(clockCmd.buffer);
  view.setUint16(6,28,true); view.setFloat64(20,5002,true);
  const command = (kind, deadline) => {
    const bytes = clockCmd.slice(), v = new DataView(bytes.buffer);
    bytes[5] = kind; v.setFloat64(20,deadline,true);
    v.setUint32(28,73,true);
    return Buffer.from(bytes).toString("base64");
  };
  const forwardedKinds = new Set();
  const roomTicket = "c".repeat(32), rosterHash = "a".repeat(64), mapHash = "d".repeat(64), rosterRequests = [];
  const ctx = { crypto:crypto.webcrypto, Uint8Array, DataView, TextDecoder, Blob, console, btoa, atob,
    location:{pathname:"/bot/lily",host:"127.0.0.1:3912",origin:"http://127.0.0.1:3912"},
    document:{querySelector:el,createElement:()=>({}),head:{append(script) {
      const m=ctx.Module;
      m.FS={mkdirTree:x=>dirs.push(x),writeFile:(p,b)=>files.push([p,b.length])};
      m.HEAPU8=heap; m.ENV={};
      m._jkBotWebNow=()=>wasmNow;
      if (mode === "ff-sabers" && !olderEngine) m._jkBotWebHitRules=()=>1;
      if (!olderEngine) m._jkBotWebSetNfSaberEntry=value=>{ configuredEntry.push(value); return value; };
      m._jkBotWebInbox=()=>160;
      m._jkBotWebReceive=n=>delivered.push(heap.slice(160,160+n));
      m._jkBotWebViewFlags=()=>0;
      m._jkBotWebRenderedModel=()=>0;
      if (mode === "nf-sabers") {
        ctx.adjoinPublishZoneRoster = async (...args) => { rosterRequests.push(args); };
        m.jkMods = {current:()=>({fp:rosterHash}), feedUp:()=>"engine publisher"};
        m.jkMaps = {
          host:(name,ext)=>`hosted:${name}.${ext}`,
          unhost:()=>"unhosted",
          hostedSha:(name,ext)=>(name==="jk1mplc" && ext==="gob") ? mapHash : "",
          feedUp:()=>"engine map publisher"
        };
      }
      m.preRun[0](); m.onRuntimeInitialized(); script.onload();
      for (const kind of [1,5,7]) {
        const frame = new Uint8Array(24); frame[5] = kind; m.onJkBotEvent(frame);
      }
      inited=true;
    }}},
    setTimeout:(fn,ms)=>setTimeout(fn,Math.min(3,ms)).unref(),
    AbortSignal, setInterval:fn => { flush = fn; },
    __JK_BOT_TOKEN:"synthetic-key",
    fetch:async (url, opts)=>{
      assert.equal(opts.headers.Authorization,"Bearer synthetic-key");
      if(url.endsWith("/navigation")) {
        const request = JSON.parse(opts.body);
        assert.ok(opts.signal instanceof AbortSignal);
        batches.push(request);
        if (batches.length === 1) throw Error("simulated lost acknowledgement");
        return {ok:true,json:async()=>({next:request.first+request.lines.length,discarded:1})};
      }
      if(url.endsWith("/boot")) return {ok:true,json:async()=>({mod:true,navigation,assets:[{path:"/jk1/resource/Res2.gob"}],
        env:{JK_BOT_LILY:adaptive ? "1" : "0",JK_BOT_WEB_NAME:"Bot_Lilitari",JK_BOT_WEB_MODEL:"dlil.3do",JK_BOT_WEB_SOUND:"dlil.snd",
             JK_BOT_WEB_NF_SABER_ENTRY:entry ? "1" : undefined,
             JK_BOT_WEB_HIT_RULES:mode === "ff-sabers" ? "hit-what-you-see" : undefined,
             JK_BOT_WEB_SCORE_LIMIT:mode === "ff-guns" ? "100" : undefined,
             JK_BOT_WEB_CYCLE_MAPS:mode === "ff-guns" ? "1" : undefined,
             ...(mode === "ctf" ? {JK_BOT_TEAM:"2"} : {}),
             JK_BOT_WEB_MODE:mode,JK_BOT_WEB_ROOM:"Canyon",JK_BOT_WEB_ROLE:"host",JK_BOT_FORCE_SIDE:"dark",JK_BOT_FORCE_STYLE:"competitive",JK_BOT_WEB_THIRD_PERSON:"1"}})};
      if(url.endsWith("/assets/0"))return {ok:true,arrayBuffer:async()=>new ArrayBuffer(17)};
      assert.ok(url.endsWith("/frames"));
      const msg=JSON.parse(opts.body);
      if (msg.hit_rules) reportedRules=msg.hit_rules;
      assert.ok(!("token" in msg));
      if(msg.frames.length)payloadReceived=true;
      for (const data of msg.frames) forwardedKinds.add(Buffer.from(data,"base64")[5]);
      const send=inited && !sent;
      if (send) {
        sent=true;
        wasmNow+=0.75; // The POST began at 100; the response arrives at 100.75.
      }
      return {ok:true,json:async()=>({frames:send?[command(16,5002),command(19,5001),command(20,5002),command(20,4999),command(20,5000.5),command(16,5000.5)]:[],server_mono:5000})};
    }
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../web_bots/client.js"),"utf8"),ctx);
  if (olderEngine) {
    for (let i=0;ctx.jkBot.info().stage!=="failed" && i<50;i++) await delay(5);
    assert.equal(ctx.jkBot.info().stage,"failed");
    assert.match(el("#error").textContent,entry ? /cannot enable predictive NF saber entry/ : /cannot host Hit what you see/);
    assert.equal(inited,false);
    return;
  }
  for(let i=0;!delivered.length && i<50;i++)await delay(5);
  assert.equal(ctx.__JK_BOT_TOKEN,undefined);
  assert.ok(dirs.includes("/jk1/player") && dirs.includes("/mots/persist"));
  assert.deepEqual(files,[["/jk1/resource/Res2.gob",17]]);
  assert.equal(ctx.Module.jkSavesMounted,true);
  // JK1 boots stay byte-for-byte unchanged: no -motsCompat, no personality, /jk1 paths.
  assert.deepEqual(Array.from(ctx.Module.arguments), ["-path","jkmods/companion"]);
  assert.equal(ctx.Module.jkBotConfig.personality, undefined);
  assert.equal(ctx.Module.jkBotConfig.game, undefined);
  assert.equal(ctx.Module.jkBotConfig.team, mode === "ctf" ? "2" : undefined);
  assert.equal(ctx.Module.jkBotConfig.mode,mode);
  assert.deepEqual(configuredEntry, entry ? [1] : []);
  assert.equal(reportedRules, mode === "ff-sabers" ? "hit-what-you-see" : undefined);
  assert.equal(ctx.Module.jkBotConfig.hitRules,reportedRules);
  assert.equal(ctx.Module.jkBotConfig.scoreLimit, mode === "ff-guns" ? "100" : undefined);
  assert.equal(ctx.Module.jkBotConfig.cycleMaps, mode === "ff-guns" ? "1" : undefined);
  if (mode === "nf-sabers") {
    const publish = ctx.Module.jkMods.feedUp;
    const feed = "https://jediknight.zone/feed/7?up=" + roomTicket;
    assert.equal(publish(feed, rosterHash, ()=>true), true);
    assert.equal(publish(feed, rosterHash, ()=>false), true);
    assert.equal(publish(feed, "b".repeat(64), ()=>true), "engine publisher");
    assert.equal(publish("http://127.0.0.1/feed/7", rosterHash, ()=>true), "engine publisher");
    // jkMaps.feedUp must return false before host() or on mod fingerprint so jkMods is never shadowed!
    const publishMap = ctx.Module.jkMaps.feedUp;
    assert.equal(publishMap(feed, mapHash, ()=>true), false);
    assert.equal(ctx.Module.jkMaps.host("JK1MPLC", "gob"), "hosted:JK1MPLC.gob");
    assert.equal(publishMap(feed, rosterHash, ()=>true), false);
    assert.equal(publishMap(feed, mapHash, ()=>true), true);
    assert.equal(publishMap(feed, mapHash, ()=>false), true);
    assert.equal(publishMap("http://127.0.0.1/feed/7", mapHash, ()=>true), "engine map publisher");
    assert.equal(ctx.Module.jkMaps.unhost(), "unhosted");
    assert.equal(publishMap(feed, mapHash, ()=>true), false);
    assert.deepEqual(rosterRequests, [
      [7, roomTicket, rosterHash],
      [7, roomTicket, mapHash, "map", "jk1mplc", "gob"],
    ]);
  }
  if (navigation) {
    for (let i=0; i<258; i++) ctx.Module.printErr("BOT_EDGE_ATTEMPT "+i);
    assert.equal(ctx.jkBot.info().navigationDiscarded,2);
    await flush(); await flush(); await flush();
    assert.deepEqual(batches[0],batches[1]);
    assert.equal(batches[2].first,33);
    assert.equal(batches[2].lines[0],"BOT_EDGE_ATTEMPT 32");
    assert.equal(ctx.jkBot.info().navigationDiscarded,4);
  }
  assert.equal(ctx.Module.ENV.JK_BOT_WEB_MODE,mode);
  assert.equal(ctx.Module.jkBotConfig.elite,true);
  assert.equal(ctx.Module.jkBotConfig.sound,"dlil.snd");
  assert.equal(ctx.Module.jkRelayUrl,"ws://127.0.0.1:3912/relay");
  assert.equal(payloadReceived,true);
  assert.deepEqual(Array.from(forwardedKinds), adaptive ? [1,5,7] : [1]);
  assert.equal(ctx.Module.jkBotConfig.lily,adaptive);
  assert.deepEqual(delivered.map(frame=>frame[5]), adaptive ? [16,19,20] : [16]);
  for (const frame of delivered) {
    const v = new DataView(frame.buffer);
    assert.equal(v.getFloat64(20,true), frame[5] === 19 ? 101 : 102);
    assert.equal(v.getUint32(28,true),73);
  }
  assert.equal(new DataView(delivered[0].buffer).getFloat64(20,true),102);
  console.log("Browser client boot, scoped MEMFS, frame transfer and monotonic TTL mapping passed.");
}

async function checkDeadNetGuard(triggerKind) {
  const nodes = new Map();
  const el = id => {
    if (!nodes.has(id)) nodes.set(id, {});
    return nodes.get(id);
  };
  const listeners = new Map();
  const calls = [];
  const wsSent = [];
  let wsClosed = 0;
  const fakeNet = {
    session: true,
    entry: "Room_1255",
    seat: 0,
    state: 1,
    feedAskCancel() { calls.push("feedAskCancel"); },
    feedStop(why) { calls.push(["feedStop", why]); },
    closeAll() { calls.push("closeAll"); },
    ws: {
      send(msg) { wsSent.push(msg); },
      close() { wsClosed++; },
    },
  };
  const ctx = {
    crypto: crypto.webcrypto, Uint8Array, DataView, TextDecoder, Blob, console, btoa, atob,
    WebAssembly, Error, TypeError,
    addEventListener(name, fn) {
      if (!listeners.has(name)) listeners.set(name, []);
      listeners.get(name).push(fn);
    },
    location: { pathname: "/bot/lily", host: "127.0.0.1:3912", origin: "http://127.0.0.1:3912" },
    document: {
      querySelector: el,
      createElement: () => ({}),
      head: {
        append(script) {
          const m = ctx.Module;
          m.FS = { mkdirTree() {}, writeFile() {} };
          m.HEAPU8 = new Uint8Array(512);
          m.ENV = {};
          m.jkNet = fakeNet;
          m._jkBotWebNow = () => 10;
          m._jkBotWebInbox = () => 64;
          m._jkBotWebReceive = () => {};
          m._jkBotWebViewFlags = () => 0;
          m._jkBotWebRenderedModel = () => 0;
          m.preRun[0]();
          m.onRuntimeInitialized();
          script.onload();
        },
      },
    },
    setTimeout: (fn, ms) => setTimeout(fn, Math.min(3, ms)).unref(),
    AbortSignal,
    setInterval: () => {},
    __JK_BOT_TOKEN: "synthetic-key",
    fetch: async url => {
      if (url.endsWith("/boot")) {
        return {
          ok: true,
          json: async () => ({
            mod: false, navigation: false, assets: [],
            env: { JK_BOT_WEB_NAME: "Bot_Lilitari", JK_BOT_WEB_MODE: "ff-guns", JK_BOT_WEB_ROLE: "host" },
          }),
        };
      }
      return { ok: true, json: async () => ({ frames: [], server_mono: 100 }) };
    },
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../web_bots/client.js"), "utf8"), ctx);
  for (let i = 0; ctx.jkBot.info().stage !== "running" && i < 50; i++) await delay(5);
  assert.equal(ctx.jkBot.info().stage, "running");

  // Non-WASM UI error must NOT tear down jkNet.
  for (const fn of listeners.get("error") || []) fn({ error: new TypeError("unrelated UI glitch") });
  assert.equal(ctx.jkBot.info().stage, "running");
  assert.equal(wsSent.length, 0);
  assert.equal(wsClosed, 0);

  if (triggerKind === "onAbort") {
    ctx.Module.onAbort("Aborted(OOM)");
  } else if (triggerKind === "wasm-error") {
    const trap = new WebAssembly.RuntimeError("memory access out of bounds");
    for (const fn of listeners.get("error") || []) fn({ error: trap });
  } else if (triggerKind === "unhandledrejection") {
    for (const fn of listeners.get("unhandledrejection") || []) fn({ reason: new Error("unreachable") });
  }

  assert.equal(ctx.jkBot.info().stage, "failed");
  assert.equal(el("#state").textContent, "Engine stopped");
  assert.equal(fakeNet.session, false);
  assert.equal(fakeNet.entry, "");
  assert.equal(fakeNet.seat, null);
  assert.deepEqual(wsSent, ["leave"]);
  assert.equal(wsClosed, 1);
  assert.deepEqual(calls, ["feedAskCancel", ["feedStop", "engine stopped"], "closeAll"]);

  // Second abort call must be idempotent (no duplicate leave/close).
  ctx.Module.onAbort("duplicate");
  assert.deepEqual(wsSent, ["leave"]);
  assert.equal(wsClosed, 1);
}

async function checkMots(mode, personality, prior, withMod=false, saberColor="purple", elite="1") {
  const nodes = new Map();
  const el = id => { if (!nodes.has(id)) nodes.set(id,{}); return nodes.get(id); };
  const dirs = [], files = new Map(), requests = [];
  const mapHash = "e".repeat(64), rosterHash = "c".repeat(64), ticket = "f".repeat(32);
  const assets = [{path:"/mots/resource/Jkmres.goo"},{path:"/mots/episode/JKM_KFY.goo"},
                  ...(withMod ? [{path:"/mots/jkmods/companion/lilitari.goo"}] : [])];
  const ctx = { crypto:crypto.webcrypto, Uint8Array, DataView, TextDecoder, TextEncoder, Blob, console, btoa, atob,
    location:{pathname:"/bot/emperors_hand",host:"127.0.0.1:3912",origin:"http://127.0.0.1:3912"},
    document:{querySelector:el,createElement:()=>({}),head:{append(script) {
      const m=ctx.Module;
      m.FS={mkdirTree:x=>dirs.push(x),writeFile:(p,b)=>files.set(p,typeof b==="string"?b:Buffer.from(b).toString())};
      m.HEAPU8=new Uint8Array(512); m.ENV={};
      m._jkBotWebNow=()=>10; m._jkBotWebInbox=()=>64; m._jkBotWebReceive=()=>{};
      m._jkBotWebViewFlags=()=>0; m._jkBotWebRenderedModel=()=>0;
      ctx.adjoinPublishZoneRoster = async (...args) => { requests.push(args); };
      if (withMod) m.jkMods = {current:()=>({fp:rosterHash}), feedUp:()=>"engine roster"};
      m.jkMaps = {host:(name,ext)=>`hosted:${name}.${ext}`, unhost:()=>"unhosted",
                  hostedSha:(name,ext)=>(name==="jkm_kfy" && ext==="goo") ? mapHash : "", feedUp:()=>"engine"};
      m.preRun[0](); m.onRuntimeInitialized(); script.onload();
    }}},
    setTimeout:(fn,ms)=>setTimeout(fn,Math.min(3,ms)).unref(), AbortSignal, setInterval:()=>{},
    __JK_BOT_TOKEN:"synthetic-key",
    fetch:async url=>{
      if (url.endsWith("/boot")) return {ok:true,json:async()=>({mod:withMod,navigation:!!prior,
        prior:prior ? ["weights-text","a".repeat(64)] : null, game:"mots", persona:"spawn\tReady.\n",
        behavior:"version=1\nsabers_only=0\nfists_peace=0\nforce_enabled=1\n",
        assets,
        env:{JK_BOT_WEB_NAME:"Bot_EmperorsHnd",JK_BOT_WEB_MODE:mode,JK_BOT_WEB_ROLE:"host",JK_BOT_WEB_GAME:"mots",
             JK_BOT_ELITE:elite,JK_BOT_PERSONALITY:personality,JK_BOT_WEB_MODEL:withMod ? "dlil.3do" : "kyMJ.3do",
             JK_BOT_WEB_SOUND:withMod ? "dlil.snd" : "mj.snd",
             JK_BOT_WEB_SABER_COLOR:saberColor,
             ...(withMod ? {JK_BOT_WEB_MOD:"1"} : {}),
             JK_BOT_WEB_EPISODE:"JKM_KFY",JK_BOT_WEB_MAP:"k1.jkl"}})};
      if (url.includes("/assets/")) return {ok:true,arrayBuffer:async()=>new ArrayBuffer(5)};
      return {ok:true,json:async()=>({frames:[],server_mono:100})};
    }};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../web_bots/client.js"),"utf8"),ctx);
  for (let i=0; ctx.jkBot.info().stage!=="running" && i<50; i++) await delay(5);
  assert.equal(ctx.jkBot.info().stage,"running");
  assert.deepEqual(Array.from(ctx.Module.arguments),
                   withMod ? ["-motsCompat","-path","jkmods/companion"] : ["-motsCompat"]);
  const cfg = ctx.Module.jkBotConfig;
  assert.equal(cfg.game, "mots");
  assert.equal(cfg.elite, elite === "1");
  assert.equal(ctx.Module.ENV.JK_BOT_ELITE, elite);
  assert.equal(cfg.personality, personality || "auto");
  assert.equal(cfg.mode, mode);
  assert.equal(cfg.model, withMod ? "dlil.3do" : "kyMJ.3do");
  assert.equal(cfg.saberColor, saberColor);
  assert.equal(cfg.edgeModel, prior ? "/mots/persist/geometry.weights" : undefined);
  assert.ok(dirs.includes("/mots/persist") && dirs.includes("/mots/resource") && dirs.includes("/mots/episode"));
  assert.ok(files.has("/mots/resource/Jkmres.goo") && files.has("/mots/episode/JKM_KFY.goo"));
  assert.equal(files.has("/mots/jkmods/companion/lilitari.goo"), withMod);
  assert.equal(files.get("/mots/bot-persona.tsv"), "spawn\tReady.\n");
  assert.match(files.get("/mots/bot-behavior.cfg"), /force_enabled=1/);
  assert.equal(files.has("/mots/persist/geometry.weights"), !!prior);
  assert.ok(![...files.keys()].some(p => p.startsWith("/jk1/")));
  assert.equal(ctx.Module.ENV.JK_BOT_PERSONALITY, personality);
  // The hosted MotS episode (and companion .goo mod when mounted) share cleanly on JKZone.
  const feed = "https://jediknight.zone/feed/9?up=" + ticket;
  if (withMod) {
    assert.equal(ctx.Module.jkMaps.feedUp(feed, rosterHash, ()=>true), false);
    assert.equal(ctx.Module.jkMods.feedUp(feed, rosterHash, ()=>true), true);
  }
  assert.equal(ctx.Module.jkMaps.feedUp(feed, mapHash, ()=>true), true);
  // A host() call without an extension is recorded as .goo under MotS.
  ctx.Module.jkMaps.host("JKM_KFY");
  assert.equal(ctx.Module.jkMaps.feedUp(feed, mapHash, ()=>true), true);
  assert.deepEqual(requests.map(r => Array.from(r)), [
    ...(withMod ? [[9, ticket, rosterHash]] : []),
    [9, ticket, mapHash, "map", "jkm_kfy", "goo"],
    [9, ticket, mapHash, "map", "jkm_kfy", "goo"],
  ]);
}

async function checkModPack(mismatch=false, badPath=false) {
  const nodes = new Map();
  const el = id => { if (!nodes.has(id)) nodes.set(id,{}); return nodes.get(id); };
  const dirs = [], written = [];
  // Build an intentionally unsorted GOB v20 pack; client.js must unpack in sorted order.
  const entries = [
    ["ui/jkstrings.uni", Buffer.from("MSGS 1\r\n\"A\" 0 \"B\"\r\nEND\r\n")],
    ["002-SBX-JK v31.gob", Buffer.from("sbx-base-gob")],
    ["001-SBX Dual Sabers.gob", Buffer.from("dual-sabers-gob")],
  ];
  const dataBytes = entries.reduce((n, [, b]) => n + b.length, 0);
  const packBuf = Buffer.alloc(12 + dataBytes + 4 + entries.length * 136);
  packBuf.write("GOB ", 0, "ascii");
  packBuf.writeUInt32LE(20, 4);
  packBuf.writeUInt32LE(12 + dataBytes, 8);
  let at = 12;
  packBuf.writeUInt32LE(entries.length, 12 + dataBytes);
  entries.forEach(([name, body], i) => {
    body.copy(packBuf, at);
    const base = 12 + dataBytes + 4 + i * 136;
    packBuf.writeUInt32LE(at, base);
    packBuf.writeUInt32LE(body.length, base + 4);
    packBuf.write(name, base + 8, "ascii");
    at += body.length;
  });
  const wantFp = "e3281e9f0f212d1a61cfcdd507c02209c54164d4ee654008f7dcc7739a9a34ef";
  const modName = "SBX Dual Sabers + SBX-JK v31";
  const expectPath = badPath ? "jkmods/companion" : "jkmods/set";
  const ctx = { crypto:crypto.webcrypto, Uint8Array, DataView, TextDecoder, TextEncoder, Blob, console, btoa, atob,
    location:{pathname:"/bot/lily",host:"127.0.0.1:3912",origin:"http://127.0.0.1:3912"},
    document:{querySelector:el,createElement:()=>({}),head:{append(script) {
      const m=ctx.Module;
      m.FS={mkdirTree:x=>dirs.push(x),writeFile:(p,b)=>written.push([p,Buffer.from(b).toString()])};
      m.HEAPU8=new Uint8Array(512); m.ENV={};
      m._jkBotWebNow=()=>10; m._jkBotWebInbox=()=>64; m._jkBotWebReceive=()=>{};
      m._jkBotWebViewFlags=()=>0; m._jkBotWebRenderedModel=()=>0;
      m.jkMods={current:()=>({fp: mismatch ? "0".repeat(64) : wantFp, name: modName, path: expectPath})};
      m.preRun[0](); m.onRuntimeInitialized(); script.onload();
    }}},
    setTimeout:(fn,ms)=>setTimeout(fn,Math.min(3,ms)).unref(), AbortSignal, setInterval:()=>{},
    __JK_BOT_TOKEN:"synthetic-key",
    fetch:async url=>{
      if (url.endsWith("/boot")) return {ok:true,json:async()=>({
        mod:true, mod_path: badPath ? "jkmods/.." : "jkmods/set", mod_name:modName, mod_fp:wantFp, mod_pack:"/engine/lily/mod-pack",
        navigation:false, assets:[{path:"/jk1/episode/islandruins.gob"}],
        env:{JK_BOT_WEB_NAME:"Bot_Lilitari",JK_BOT_WEB_MODE:"ff-sabers",JK_BOT_WEB_ROLE:"host",
             JK_BOT_WEB_ROOM:"SBX_IslandRuins",JK_BOT_WEB_EPISODE:"islandruins",JK_BOT_WEB_MAP:"level.jkl",
             JK_BOT_WEB_MODEL:"ky.3do",JK_BOT_WEB_SOUND:"ky.snd",JK_BOT_WEB_SABER_COLOR:"red",
             JK_BOT_WEB_MOD:"1",JK_BOT_SBX:"1",JK_BOT_SBX_STYLE:"dual",
             JK_BOT_FORCE_SIDE:"dark",JK_BOT_FORCE_STYLE:"competitive"}})};
      if (url.endsWith("/assets/0")) return {ok:true,arrayBuffer:async()=>new ArrayBuffer(7)};
      if (url.endsWith("/mod-pack")) return {ok:true,arrayBuffer:async()=>packBuf.buffer.slice(packBuf.byteOffset, packBuf.byteOffset + packBuf.byteLength)};
      return {ok:true,json:async()=>({frames:[],server_mono:100})};
    }};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../web_bots/client.js"),"utf8"),ctx);
  if (mismatch) {
    for (let i=0; ctx.jkBot.info().stage!=="failed" && i<50; i++) await delay(5);
    assert.equal(ctx.jkBot.info().stage,"failed");
    assert.match(el("#error").textContent, /Mounted mod fingerprint mismatch/);
    return;
  }
  for (let i=0; ctx.jkBot.info().stage!=="running" && i<50; i++) await delay(5);
  assert.equal(ctx.jkBot.info().stage,"running");
  assert.deepEqual(Array.from(ctx.Module.arguments), ["-path", expectPath]);
  assert.deepEqual(JSON.parse(JSON.stringify(ctx.Module.jkModFolders)), [{name: modName, path: expectPath}]);
  assert.equal(ctx.Module.jkBotConfig.mod, "1");
  assert.equal(ctx.Module.jkBotConfig.sbx, "1");
  assert.equal(ctx.Module.jkBotConfig.sbxStyle, "dual");
  assert.equal(ctx.Module.jkBotConfig.saberColor, "red");
  // Non-mod assets come first; mod files are written in strict ascending path order for jkRes_LoadNew.
  assert.deepEqual(written.map(x => x[0]), [
    "/jk1/episode/islandruins.gob",
    "/jk1/" + expectPath + "/001-SBX Dual Sabers.gob",
    "/jk1/" + expectPath + "/002-SBX-JK v31.gob",
    "/jk1/" + expectPath + "/ui/jkstrings.uni",
  ]);
  assert.equal(written[1][1], "dual-sabers-gob");
  assert.equal(written[2][1], "sbx-base-gob");
}

Promise.all([...["ff-guns","ff-sabers","nf-guns","nf-sabers","ctf","nf-ctf"].map((mode,i)=>check(mode,i%2===1)),
             checkMots("personalities","scout",false,false,"purple","0"),
             checkMots("personalities","bounty",true), checkMots("ktfy","auto",false),
             checkMots("ff-sabers",undefined,false), checkMots("ff-guns","auto",true,true,"dred"),
             check("ff-sabers",false,true),check("nf-sabers",false,false,true),check("nf-sabers",false,true,true),
             checkDeadNetGuard("onAbort"),checkDeadNetGuard("wasm-error"),checkDeadNetGuard("unhandledrejection"),
             checkModPack(false, false), checkModPack(true, false), checkModPack(false, true)])
  .then(() => console.log("Dead-host WASM trap disconnectDeadNet guard passed (onAbort, RuntimeError, unhandledrejection).\n" +
                          "MotS -motsCompat boot, /mots MEMFS, personality config and .goo map sharing passed.\n" +
                          "SBX mod-pack unpack, sorted MEMFS load order, jkModFolders, and fp parity guard passed."))
  .catch(e=>{console.error(e);process.exitCode=1;});
