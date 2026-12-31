/* Current JKWeb private arena. The native game loop never waits for this bridge. */
(() => {
  "use strict";
  const id = location.pathname.split("/").pop();
  const canvas = document.querySelector("#canvas");
  const status = document.querySelector("#state");
  const error = document.querySelector("#error");
  const record = document.querySelector("#record");
  const instance = Array.from(crypto.getRandomValues(new Uint8Array(16)), x => x.toString(16).padStart(2,"0")).join("");
  let token, mod, stage = "waiting", polling = false, captured = null, dropped = 0;
  const queue = [];
  let render = null, adaptiveLily = false;
  let latestView = {flags:0, model:""};

  function message(err) {
    error.textContent = err.message || String(err);
  }
  function heap() {
    return mod.HEAPU8 || globalThis.HEAPU8;
  }
  function wasmClock() {
    return stage === "running" && mod && typeof mod._jkBotWebNow === "function" ? mod._jkBotWebNow() : null;
  }
  function graphics() {
    if (!mod || typeof mod._jkBotWebViewFlags !== "function" || wasmClock() === null) return;
    const flags = mod._jkBotWebViewFlags();
    if (!flags) return;
    const ptr = mod._jkBotWebRenderedModel();
    const bytes = heap();
    let model = "";
    if (ptr > 0 && bytes && ptr < bytes.length) {
      const part = bytes.subarray(ptr, Math.min(bytes.length, ptr+96));
      const end = part.indexOf(0);
      if (end >= 0) model = new TextDecoder().decode(part.subarray(0,end));
    }
    latestView = {flags, model};
    // Query the game's own context after rendering starts. Creating a fresh
    // probing canvas could yield a different backend from the actual view.
    const gl = globalThis.GL?.currentContext?.GLctx || canvas.getContext("webgl2");
    if (!gl || gl.isContextLost()) return;
    const debug = gl.getExtension("WEBGL_debug_renderer_info");
    render = {renderer: String(gl.getParameter(debug ? debug.UNMASKED_RENDERER_WEBGL : gl.RENDERER)),
              vendor: String(gl.getParameter(debug ? debug.UNMASKED_VENDOR_WEBGL : gl.VENDOR)),
              width:gl.drawingBufferWidth, height:gl.drawingBufferHeight};
  }

  async function api(path, body, extra = {}, signal = undefined) {
    const headers = {Authorization:"Bearer "+token, ...extra};
    const options = {headers, cache:"no-store", signal};
    if (body !== undefined) {
      options.method = "POST";
      if (body instanceof Blob) options.body = body;
      else {
        headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
      }
    }
    const res = await fetch("/engine/"+id+"/"+path, options);
    if (!res.ok) throw new Error(path+" returned "+res.status+": "+(await res.text()).slice(0,180));
    return res;
  }
  // A separate bounded queue lets a slow disk or a missed acknowledgement
  // retry the same observation sequence while the game and coach keep running.
  const navLines = [];
  let navSequence = 1, navSending = false, navDropped = 0;
  async function flushNavigation() {
    if (navSending || !navLines.length) return;
    navSending = true;
    const lines = navLines.slice(0,32);
    try {
      const result = await (await api("navigation",{instance,first:navSequence,lines},{},AbortSignal.timeout(5000))).json();
      if (result.next === navSequence + lines.length) {
        navDropped = Math.min(0xffffffff, navDropped + (result.discarded || 0));
        navSequence = result.next;
        navLines.splice(0,lines.length);
      }
    } catch (err) { message(err); }
    finally { navSending = false; }
  }

  function outgoing(bytes) {
    if (!(bytes instanceof Uint8Array) || bytes.length < 20 || bytes.length > 512) return;
    const kind = bytes[5];
    if (![1,2,3,4].includes(kind) && !(adaptiveLily && [5,6,7].includes(kind))) return;
    if (queue.length >= 128) {
      const stateIndex = queue.findIndex(f => f[5] === 1);
      queue.splice(stateIndex < 0 ? 0 : stateIndex, 1);
      dropped++;
    }
    queue.push(bytes.slice());
  }
  function deliver(encoded, t0, serverMono) {
    if (t0 === null || !Number.isFinite(serverMono)) return;
    const data = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
    if (data.length < 28 || data.length > 512) return;
    const view = new DataView(data.buffer);
    const allowed = [16,17,18,21].includes(data[5]) || (adaptiveLily && [19,20].includes(data[5]));
    if (!allowed || view.getUint16(6,true) !== data.length-20) return;
    // Charge the full poll latency against TTL. Absolute clock origins in
    // Python and Emscripten need not agree. Dequeued commands are sent once.
    const expires = t0 + (view.getFloat64(20,true)-serverMono);
    if (!Number.isFinite(expires) || wasmClock() >= expires) return;
    view.setFloat64(20,expires,true);
    const ptr = mod._jkBotWebInbox();
    const bytes = heap();
    if (ptr <= 0 || ptr + data.length > bytes.length) throw new Error("Invalid native companion inbox.");
    bytes.set(data,ptr);
    mod._jkBotWebReceive(data.length);
  }
  async function pump() {
    let ticks = 0;
    while (polling) {
      try {
        if (stage === "running" && ticks++ % 20 === 0) graphics();
        const batch = queue.splice(0,32);
        const packet = {instance, frames:batch.map(f => btoa(String.fromCharCode(...f))),
                        dropped, navigation_dropped:navDropped, stage, view:latestView};
        if (stage === "running" && typeof mod._jkBotWebHitRules === "function") {
          const rule = mod._jkBotWebHitRules();
          if (rule === 0 || rule === 1) packet.hit_rules = rule === 1 ? "hit-what-you-see" : "classic";
        }
        if (render) packet.graphics = render;
        const t0 = wasmClock();
        const reply = await (await api("frames",packet)).json();
        for (const data of reply.frames) deliver(data,t0,reply.server_mono);
      } catch (err) {
        message(err);
      }
      await new Promise(done => setTimeout(done,50));
    }
  }

  // The engine's network log (Module.jkNet.log, the stock page's ?netlog):
  // with ?netlog every line goes to the console as "netlog <line>", otherwise
  // only the spectator feed's ("feed: ..."), so a headless run's console log
  // shows whether the host sends its keyframes.
  const netlogAll = /(?:^|[?&])netlog(?:[=&]|$)/.test(location.search || "");
  function watchNetlog() {
    const net = mod && mod.jkNet;
    if (!net || typeof net.note !== "function" || net.__adjoinNote) return;
    const note = net.note;
    const show = text => { if (netlogAll || String(text).startsWith("feed:")) console.log("netlog "+text); };
    for (const line of net.log || []) show(String(line).replace(/^\S+ /, ""));
    net.note = function(text) { note.call(this, text); show(text); };
    net.__adjoinNote = true;
  }
  if (typeof setInterval === "function") setInterval(watchNetlog, 500);

  let deadNetClosed = false;
  function isWasmCrash(err) {
    if (!err) return false;
    if (typeof WebAssembly !== "undefined" && typeof WebAssembly.RuntimeError === "function" &&
        err instanceof WebAssembly.RuntimeError) return true;
    const msg = String(err.message || err);
    return /memory access out of bounds|unreachable|table index is out of bounds|call_indirect/i.test(msg);
  }
  function disconnectDeadNet(reason) {
    const text = String(reason || "WASM engine stopped");
    stage = "failed";
    status.textContent = "Engine stopped";
    message(text);
    if (deadNetClosed) return;
    deadNetClosed = true;
    const net = mod && mod.jkNet;
    if (!net) return;
    try { net.session = false; net.entry = ""; net.seat = null; } catch (_) {}
    try { if (typeof net.endSeat === "function") net.endSeat(); } catch (_) {}
    try { if (typeof net.feedAskCancel === "function") net.feedAskCancel(); } catch (_) {}
    try { if (typeof net.feedStop === "function") net.feedStop("engine stopped"); } catch (_) {}
    try { if (net.ws && net.state === 1 && typeof net.ws.send === "function") net.ws.send("leave"); } catch (_) {}
    try { if (typeof net.closeAll === "function") net.closeAll(); } catch (_) {}
    try { if (net.ws && typeof net.ws.close === "function") net.ws.close(); } catch (_) {}
  }
  if (typeof addEventListener === "function") {
    addEventListener("error", ev => {
      if (!mod) return;
      const err = ev && (ev.error || ev.message);
      if (isWasmCrash(err)) disconnectDeadNet(err && err.message ? err.message : err);
    });
    addEventListener("unhandledrejection", ev => {
      if (!mod) return;
      const reason = ev && ev.reason;
      if (isWasmCrash(reason)) disconnectDeadNet(reason && reason.message ? reason.message : reason);
    });
  }

  function validModRel(rel) {
    if (typeof rel !== "string" || !rel.length || rel.length > 127 || !/^[\x20-\x7e]+$/.test(rel)) return false;
    const parts = rel.split("/");
    if (parts.length > 9) return false;
    for (const part of parts) {
      if (!part || part === "." || part === ".." || /[\\:*?"<>|]/.test(part) || /[ .]$/.test(part)) return false;
    }
    return true;
  }
  function unpackGobPack(bytes) {
    if (!(bytes instanceof Uint8Array) || bytes.length < 16) throw new Error("Invalid mod pack header.");
    if (bytes[0] !== 0x47 || bytes[1] !== 0x4F || bytes[2] !== 0x42 || bytes[3] !== 0x20)
      throw new Error("Mod pack is not a GOB archive.");
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    if (view.getUint32(4, true) !== 20) throw new Error("Unsupported mod pack GOB version.");
    const tableOffs = view.getUint32(8, true);
    if (tableOffs + 4 > bytes.length) throw new Error("Corrupt mod pack table offset.");
    const count = view.getUint32(tableOffs, true);
    if (!count || count > 50000 || tableOffs + 4 + count * 136 > bytes.length)
      throw new Error("Invalid mod pack entry count.");
    const entries = [], seen = new Set();
    for (let i = 0; i < count; i++) {
      const base = tableOffs + 4 + i * 136;
      const offset = view.getUint32(base, true);
      const size = view.getInt32(base + 4, true);
      if (size < 0 || offset + size > bytes.length) throw new Error("Corrupt mod pack entry bounds.");
      let name = "";
      for (let j = 0; j < 128 && bytes[base + 8 + j]; j++) name += String.fromCharCode(bytes[base + 8 + j]);
      const lower = name.toLowerCase();
      if (!validModRel(name) || seen.has(lower)) throw new Error("Invalid or duplicate mod pack path: " + name);
      seen.add(lower);
      entries.push({name, offset, size});
    }
    for (const e of entries) {
      const parts = e.name.toLowerCase().split("/");
      for (let i = 1; i < parts.length; i++) {
        if (seen.has(parts.slice(0, i).join("/"))) throw new Error("Mod pack path collision: " + e.name);
      }
    }
    entries.sort((a, b) => a.name < b.name ? -1 : a.name > b.name ? 1 : 0);
    return entries.map(e => [e.name, bytes.subarray(e.offset, e.offset + e.size)]);
  }

  async function start(auth) {
    if (token) throw new Error("An engine has already started on this page.");
    token = auth;
    let boot;
    try { boot = await (await api("boot",{instance})).json(); }
    catch (err) { token = null; throw err; }
    if (boot.navigation) setInterval(flushNavigation, 500);
    adaptiveLily = id === "lily" && boot.env.JK_BOT_LILY === "1";
    document.querySelector("#login").hidden = true;
    document.querySelector("#title").textContent = boot.env.JK_BOT_WEB_NAME;
    document.title = boot.env.JK_BOT_WEB_NAME+" · JKWeb";
    stage = "assets";
    polling = true;
    void pump();
    try {
      const loaded = [];
      for (const [i,item] of boot.assets.entries()) {
        status.textContent = "Loading game files "+(i+1)+" / "+boot.assets.length;
        const r = await api("assets/"+i);
        loaded.push([item.path,new Uint8Array(await r.arrayBuffer())]);
      }
      const env = boot.env;
      // jk1 (default) keeps every path unchanged; mots boots -motsCompat under /mots.
      const game = boot.game === "mots" ? "mots" : "jk1";
      const root = "/" + game;
      const modPath = typeof boot.mod_path === "string" &&
        /^jkmods\/(?!.*\.\.)[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}$/.test(boot.mod_path)
        ? boot.mod_path : "jkmods/companion";
      if (boot.mod && boot.mod_pack) {
        status.textContent = "Loading mod pack";
        const r = await api("mod-pack");
        const packBytes = new Uint8Array(await r.arrayBuffer());
        for (const [rel, slice] of unpackGobPack(packBytes)) {
          loaded.push([root + "/" + modPath + "/" + rel, slice]);
        }
      }
      stage = "startup";
      status.textContent = "Starting JKWeb";
      mod = globalThis.Module = {
        canvas,
        arguments: [...(game === "mots" ? ["-motsCompat"] : []), ...(boot.mod ? ["-path", modPath] : [])],
        ...(boot.mod && typeof boot.mod_name === "string" && boot.mod_name
          ? {jkModFolders: [{name: boot.mod_name, path: modPath}]} : {}),
        jkBotConfig:{navObserve:!!boot.navigation,
                     edgeModel:boot.prior ? root+"/persist/geometry.weights" : undefined,
                     edgeDigest:boot.prior ? boot.prior[1] : undefined,lily:adaptiveLily,mode:env.JK_BOT_WEB_MODE,role:env.JK_BOT_WEB_ROLE,room:env.JK_BOT_WEB_ROOM,name:env.JK_BOT_WEB_NAME,
                     episode:env.JK_BOT_WEB_EPISODE,map:env.JK_BOT_WEB_MAP,maxPlayers:env.JK_BOT_WEB_MAX_PLAYERS,
                     scoreLimit:env.JK_BOT_WEB_SCORE_LIMIT,cycleMaps:env.JK_BOT_WEB_CYCLE_MAPS,
                     model:env.JK_BOT_WEB_MODEL,sound:env.JK_BOT_WEB_SOUND,side:env.JK_BOT_FORCE_SIDE,
                     taunts:env.JK_BOT_TAUNTS,privateDuels:env.JK_BOT_PRIVATE_DUELS,hitRules:env.JK_BOT_WEB_HIT_RULES,
                     noRender:env.JK_BOT_WEB_NO_RENDER==="1" && env.JK_BOT_WEB_ROLE!=="host" ? "1" : undefined,
                     saberColor:env.JK_BOT_WEB_SABER_COLOR,trace:env.JK_BOT_TRACE_FORCE==="1",
                     style:env.JK_BOT_FORCE_STYLE,thirdPerson:env.JK_BOT_WEB_THIRD_PERSON==="1",
                     elite:env.JK_BOT_ELITE!=="0",
                     ...(env.JK_BOT_TEAM ? {team:env.JK_BOT_TEAM} : {}),
                     ...(env.JK_BOT_WEB_MOD ? {mod:env.JK_BOT_WEB_MOD} : {}),
                     ...(env.JK_BOT_SBX ? {sbx:env.JK_BOT_SBX} : {}),
                     ...(env.JK_BOT_SBX_STYLE ? {sbxStyle:env.JK_BOT_SBX_STYLE} : {}),
                     ...(game === "mots" ? {game, personality:env.JK_BOT_PERSONALITY || "auto"} : {})},
        jkRelayUrl:boot.relay || "ws://"+location.host+"/relay",
        locateFile:name => "/wasm/"+name,
        onJkBotEvent:outgoing,
        print:line => console.log(line),
        printErr:line => {
          if (boot.navigation && typeof line === "string" && line.startsWith("BOT_EDGE_ATTEMPT ")) {
            if (line.length <= 512 && navLines.length < 256) navLines.push(line);
            else navDropped = Math.min(0xffffffff, navDropped + 1);
            return;
          }
          console.error(line);
          if (boot.relay && String(line).includes("BOT_JOIN_REJECTED")) {
            stage = "failed";
            status.textContent = "Room join declined";
            message(String(line));
          }
        },
        onAbort:reason => disconnectDeadNet(reason),
        preRun:[() => {
          const fs = mod.FS;
          for (const path of ["/jk1/player","/jk1/controls","/jk1/persist","/mots/player","/mots/controls","/mots/persist"]) fs.mkdirTree(path);
          if (boot.prior) fs.writeFile(root+"/persist/geometry.weights",new TextEncoder().encode(boot.prior[0]));
          mod.jkSavesMounted = true;
          const modPrefix = root + "/jkmods/";
          const baseFiles = loaded.filter(([p]) => !p.startsWith(modPrefix));
          const modFiles = loaded.filter(([p]) => p.startsWith(modPrefix))
            .sort((a, b) => a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0);
          for (const [path,data] of [...baseFiles, ...modFiles]) {
            fs.mkdirTree(path.slice(0,path.lastIndexOf("/")));
            fs.writeFile(path,data,{canOwn:true});
          }
          if (boot.persona) fs.writeFile(root+"/bot-persona.tsv",boot.persona);
          if (game === "mots" && boot.behavior) fs.writeFile(root+"/bot-behavior.cfg",boot.behavior);
          loaded.length=0;
          if (mod.ENV || globalThis.ENV) Object.assign(mod.ENV || globalThis.ENV,env);
        }],
        onRuntimeInitialized:() => {
          if (env.JK_BOT_WEB_HIT_RULES === "hit-what-you-see" && typeof mod._jkBotWebHitRules !== "function") {
            stage = "failed";
            const reason = "This JKWeb bot engine cannot host Hit what you see. Select an engine with host hit-rule support.";
            message(reason);
            throw new Error(reason);
          }
          if (env.JK_BOT_WEB_NF_SABER_ENTRY === "1" &&
              (typeof mod._jkBotWebSetNfSaberEntry !== "function" || mod._jkBotWebSetNfSaberEntry(1) !== 1)) {
            stage = "failed";
            const reason = "This JKWeb bot engine cannot enable predictive NF saber entry. Select an engine with NF saber entry support.";
            message(reason);
            throw new Error(reason);
          }
          if (boot.mod_fp && mod.jkMods && typeof mod.jkMods.current === "function") {
            const curMod = mod.jkMods.current();
            if (!curMod || curMod.fp !== boot.mod_fp) {
              stage = "failed";
              const reason = "Mounted mod fingerprint mismatch (" +
                (curMod && curMod.fp ? curMod.fp.slice(0, 16) : "none") + " != " +
                String(boot.mod_fp).slice(0, 16) + ").";
              message(reason);
              throw new Error(reason);
            }
          }
          if (typeof globalThis.adjoinPublishZoneRoster === "function" && mod.jkMods) {
            const mods = mod.jkMods, original = mods.feedUp;
            mods.feedUp = (url, fp, alive) => {
              const feed = /^https:\/\/jediknight\.zone\/feed\/(\d+)\?up=([0-9a-f]{32})$/.exec(url);
              const current = mods.current();
              if (!feed || !current || current.fp !== fp) return original(url, fp, alive);
              if (alive()) void globalThis.adjoinPublishZoneRoster(Number(feed[1]), feed[2], fp)
                .catch(() => console.warn("Zone roster publisher stopped."));
              return true;
            };
          }
          if (typeof globalThis.adjoinPublishZoneRoster === "function" && mod.jkMaps) {
            const maps = mod.jkMaps, origHost = maps.host, origUnhost = maps.unhost, origFeedUp = maps.feedUp;
            const archiveExt = game === "mots" ? "goo" : "gob";
            let hostedMap = env.JK_BOT_WEB_EPISODE ? {name: String(env.JK_BOT_WEB_EPISODE).toLowerCase(), ext: archiveExt} : null;
            if (typeof origHost === "function") {
              maps.host = (name, ext) => {
                hostedMap = {name: String(name || "").toLowerCase(), ext: ext || archiveExt};
                return origHost(name, ext);
              };
            }
            if (typeof origUnhost === "function") {
              maps.unhost = () => { hostedMap = null; return origUnhost(); };
            }
            if (typeof origFeedUp === "function") {
              maps.feedUp = (url, fp, alive) => {
                const feed = /^https:\/\/jediknight\.zone\/feed\/(\d+)\?up=([0-9a-f]{32})$/.exec(url);
                const hostedFp = hostedMap && typeof maps.hostedSha === "function"
                  ? maps.hostedSha(hostedMap.name, hostedMap.ext) : "";
                if (!hostedFp || hostedFp !== fp) return false;
                if (!feed) return origFeedUp(url, fp, alive);
                if (alive()) void globalThis.adjoinPublishZoneRoster(
                  Number(feed[1]), feed[2], fp, "map", hostedMap.name, hostedMap.ext
                ).catch(() => console.warn("Zone map publisher stopped."));
                return true;
              };
            }
          }
          if (![mod._jkBotWebNow,mod._jkBotWebInbox,mod._jkBotWebReceive,
                mod._jkBotWebViewFlags,mod._jkBotWebRenderedModel].every(x=>typeof x==="function")) {
            stage="failed"; message("This WASM lacks the JKWeb companion exports."); return;
          }
          stage="running";
          status.textContent="Engine running";
          record.hidden = id !== "lily";
        }
      };
      await new Promise((resolve,reject)=>{
        const script=document.createElement("script");
        script.src="/wasm/openjkdf2.js"; script.onload=resolve;
        script.onerror=()=>reject(new Error("Could not load JKWeb engine."));
        document.head.append(script);
      });
    } catch (err) {
      stage="failed"; status.textContent="Startup failed"; throw err;
    }
  }

  async function startRecording(seconds=120) {
    if (id!=="lily" || stage!=="running" || captured) throw new Error("Lily's running view is required.");
    if (!(Number.isFinite(seconds) && seconds>0 && seconds<=240)) throw new Error("Duration must be more than 0 and at most 240 seconds.");
    if (!canvas.captureStream || typeof MediaRecorder==="undefined") throw new Error("Canvas recording is unavailable.");
    graphics();
    const stream=canvas.captureStream(30);
    const ctx=globalThis.AL?.currentCtx;
    let tap=null;
    if (ctx?.gain && ctx.audioCtx) {
      if (ctx.audioCtx.state!=="running") {
        try { await Promise.race([ctx.audioCtx.resume(),new Promise(resolve=>setTimeout(resolve,400))]); }
        catch (_) {}
      }
      if (ctx.audioCtx.state==="running") {
        tap=ctx.audioCtx.createMediaStreamDestination();
        ctx.gain.connect(tap);
        for (const track of tap.stream.getAudioTracks()) stream.addTrack(track);
      }
    }
    const mime=["video/webm;codecs=vp9,opus","video/webm;codecs=vp8,opus","video/webm"].find(x=>MediaRecorder.isTypeSupported(x));
    if (!mime) { for (const t of stream.getTracks()) t.stop(); throw new Error("No WebM encoder available."); }
    const rec=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:6000000});
    let n=0, queued=0, failure=null, writes=Promise.resolve();
    const headers={"X-Engine-Instance":instance};
    const cleanup=()=>{
      for (const t of stream.getTracks()) t.stop();
      if (tap) ctx.gain.disconnect(tap);
    };
    try {
      const reply=await (await api("capture/start",{mime,audio_tracks:stream.getAudioTracks().length,
                                   width:canvas.width,height:canvas.height},headers)).json();
      headers["X-Capture-ID"]=reply.capture_id;
    } catch (err) { cleanup(); throw err; }
    const started=performance.now();
    let timer;
    captured={rec,status:"recording",seconds};
    record.disabled=true; record.textContent="Recording…";
    rec.ondataavailable=ev=>{
      if (!ev.data.size || failure) return;
      if (queued+ev.data.size>24*1024*1024) {
        failure=new Error("Local recording upload fell behind."); if(rec.state==="recording")rec.stop(); return;
      }
      const idx=n++;
      queued+=ev.data.size;
      writes=writes.then(async()=>{
        if (!failure) await api("capture/chunk",ev.data,{...headers,"X-Chunk-Index":String(idx)});
      }).catch(err=>{failure=err; if(rec.state==="recording")rec.stop();}).finally(()=>{queued-=ev.data.size;});
    };
    rec.onerror=ev=>{failure=ev.error || new Error("Encoder failed."); if(rec.state==="recording")rec.stop();};
    rec.onstop=async()=>{
      clearTimeout(timer);
      const elapsed=(performance.now()-started)/1000;
      await writes;
      try {
        if (failure) throw failure;
        const res=await (await api("capture/finish",{chunks:n,duration_seconds:elapsed},headers)).json();
        status.textContent="Recording saved ("+res.bytes+" bytes)";
      } catch(err) {
        message(err);
        try { await api("capture/abort",{},headers); } catch (_) {}
      } finally {
        cleanup(); captured=null; record.disabled=false; record.textContent="Record 120 seconds";
      }
    };
    try {
      rec.start(1000);
      timer=setTimeout(()=>{if(rec.state==="recording")rec.stop();},seconds*1000);
    } catch(err) {
      await api("capture/abort",{},headers); cleanup(); captured=null; record.disabled=false; throw err;
    }
    return {seconds,audio_tracks:stream.getAudioTracks().length,mime};
  }
  globalThis.jkBot = {startRecording,info:()=>({id,stage,graphics:render,view:latestView,
                                 dropped,navigationDiscarded:navDropped,recording:captured?.status || null})};
  record.onclick=()=>startRecording().catch(message);
  document.querySelector("#credential").onchange=async ev=>{
    try {
      const file=ev.target.files[0];
      if (!file || file.size>4096) throw new Error("Choose this seat's engine credential.");
      const cred=JSON.parse(await file.text());
      if(cred.id!==id || cred.url!==location.origin) throw new Error("Credential belongs to another seat or run.");
      await start(cred.token);
    } catch(err) { message(err); }
  };
  if (globalThis.__JK_BOT_TOKEN) {
    const auth=globalThis.__JK_BOT_TOKEN;
    delete globalThis.__JK_BOT_TOKEN;
    start(auth).catch(message);
  }
})();
