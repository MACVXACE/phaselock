// Web Worker: runs the WASM kernel over the replay subject at wall-clock rate (x speed) in 10 ms blocks and posts
// per-sample outputs to the main thread as transferables (~60 Hz). All kernel/gate logic lives in core.js.
import createModule from "../wasm/phaselock.mjs";
import { Replayer, sliceReplay } from "./core.js";

let R = null, man = null;
let playing = false, speed = 1, dAct = 10;
let head = 0;                 // play head, in samples (float)
let last = 0;                 // performance.now() at the previous tick
const sent = {};              // lane d -> samples already posted
let processed = 0;            // cumulative samples run through the kernel (all lanes), for __plStats

async function init(msg) {
  man = msg.manifest;
  const M = await createModule();
  R = new Replayer(M, man, sliceReplay(man, msg.buffer));
  postMessage({ type: "ready", stateSize: R.stateSize });
}

function post(d, upTo) {
  const L = R.lane(d);
  const from = sent[d] || 0;
  if (upTo <= from) return;
  const cut = (a) => a.slice(from, upTo);
  const msg = { type: "chunk", d, start: from, end: upTo, kflags: cut(L.kflags), phase: cut(L.phase), amp: cut(L.amp),
    dphi: cut(L.dphi), gshared: cut(L.gshared), gopen: cut(L.gopen), processed };
  postMessage(msg, [msg.kflags.buffer, msg.phase.buffer, msg.amp.buffer, msg.dphi.buffer, msg.gshared.buffer, msg.gopen.buffer]);
  sent[d] = upTo;
}

function run(target) {
  target = Math.min(Math.floor(target), man.n_samples);
  const L = R.lane(dAct);
  const before = L.pos;
  if (target > L.pos) R.advance(dAct, target);
  processed += L.pos - before;
  post(dAct, L.pos);
  postMessage({ type: "head", head: Math.min(head, man.n_samples), d: dAct, pos: L.pos, processed });
}

function tick() {
  const now = performance.now();
  if (playing) {
    head += ((now - last) / 1000) * man.fs * speed;
    if (head >= man.n_samples) { head = man.n_samples; playing = false; postMessage({ type: "ended" }); }
    run(head);
  }
  last = now;
}
setInterval(tick, 16);

onmessage = async (e) => {
  const m = e.data;
  if (m.type === "init") return init(m);
  if (!R) return;
  switch (m.type) {
    case "play": playing = true; last = performance.now(); if (head >= man.n_samples) head = 0; break;
    case "pause": playing = false; break;
    case "speed": speed = m.speed; break;
    case "seek": head = Math.max(0, Math.min(m.sample, man.n_samples)); run(head); break;
    case "latency": {   // new D_act: each D_act lane keeps its own kernel state; the selected lane continues from where it stopped, caught up to the play head, then streamed. Nothing is re-run.
      dAct = m.d; run(head); break;
    }
    case "restart": {   // deterministic re-run from sample 0
      head = 0; R.rerun(dAct, 0, 0); run(0); break;
    }
  }
};
