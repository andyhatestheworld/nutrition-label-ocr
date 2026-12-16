// Reads one photo at a time, away from the page so it stays responsive. The steps are
// those of lupa_ocr/reader.py; the decisions and the parser are the Python files
// themselves (lupa_ocr/lines.py, parser.py, table.py), run by Pyodide.
import { LupaOCR } from "./ocr.js";

const ORT = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.31.1/dist/";
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
const PY_FILES = ["lines.py", "parser.py", "table.py"];
const CACHE = "lupa-models-1";            // raise the number when a model file changes

let ready = null;
const say = (step, share) => postMessage({ type: "step", step, share });

// The model files with one progress bar over all of them; kept for the next visit.
async function models(names) {
  let cache = null;
  try { cache = await caches.open(CACHE); } catch (e) { /* private window: works without it */ }
  const total = {}, done = {};
  const report = () => {
    const t = Object.values(total).reduce((a, b) => a + b, 0), d = Object.values(done).reduce((a, b) => a + b, 0);
    if (Object.keys(total).length === names.length && d < t) say("download", d / t);
  };
  return Promise.all(names.map(async name => {
    const url = "models/" + name, hit = cache && await cache.match(url);
    if (hit) { total[name] = done[name] = 0; return hit.arrayBuffer(); }
    const res = await fetch(url);
    if (!res.ok) throw new Error(`${name}: ${res.status}`);
    const parts = [], reader = res.body.getReader();
    total[name] = Number(res.headers.get("content-length")) || 1;
    done[name] = 0;
    for (;;) {
      const { done: end, value } = await reader.read();
      if (end) break;
      parts.push(value);
      done[name] += value.length;
      report();
    }
    const blob = new Blob(parts);
    if (cache) await cache.put(url, new Response(blob)).catch(() => {});
    return blob.arrayBuffer();
  }));
}

async function start() {
  say("download", 0);
  const [ort, { loadPyodide }] = await Promise.all([import(ORT + "ort.wasm.min.mjs"), import(PYODIDE + "pyodide.mjs")]);
  ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency || 1) : 1;      // see sw.js
  ort.env.wasm.wasmPaths = ORT;
  const [[det, rec, chars], py] = await Promise.all([
    models(["ppocrv6_small_det.onnx", "lupa4_rec.onnx", "charset.txt"]),
    loadPyodide({ indexURL: PYODIDE }),
  ]);
  say("start");
  py.FS.mkdirTree("/lib/lupa/lupa_ocr");
  py.FS.writeFile("/lib/lupa/lupa_ocr/__init__.py", "");
  for (const f of PY_FILES) {
    const res = await fetch("py/" + f);
    if (!res.ok) throw new Error(`${f}: ${res.status}`);
    py.FS.writeFile("/lib/lupa/lupa_ocr/" + f, await res.text());
  }
  const call = py.runPython(`
import json, sys
sys.path.insert(0, "/lib/lupa")
from lupa_ocr import table

def region(boxes, size):
    found = table.table_region(boxes, size)
    return found and {"box": found[0], "height": found[1]}

def rate(boxes):
    v = table.values(boxes)
    return {"score": table.score(v), "complete": table.complete(v)}

def call(name, args):
    return json.dumps({"region": region, "rate": rate, "finish": table.finish}[name](*json.loads(args)))
call`);
  const python = (name, ...args) => JSON.parse(call(name, JSON.stringify(args)));
  const target = { zoom: py.runPython("table.ZOOM_TARGET"), side: py.runPython("table.ZOOM_MAX_SIDE") };
  const engine = await LupaOCR.create(ort, { det, rec, dict: new TextDecoder().decode(chars) });
  return { engine, python, target };
}

async function readPhoto(photo) {
  const { engine, python, target } = await ready;
  const t0 = performance.now();
  say("straighten");
  const { img, angle } = await engine.straighten(LupaOCR.shrink(photo));
  say("read");
  const first = await engine.read(img);
  let best = first, origin = [0, 0], scale = [1, 1], bestScale = scale, bestOrigin = origin, readings = 1;
  if (first.length) {
    const found = python("region", first, [img.w, img.h]), a = python("rate", first);
    let source = img, b = null, top = a;
    if (found) {
      say("zoom");
      const [l, t, r, btm] = found.box, w = r - l, h = btm - t;
      const s = Math.min(target.zoom / found.height, target.side / Math.max(w, h));
      source = LupaOCR.crop(img, l, t, r, btm);
      if (Math.abs(s - 1) > 0.05) source = LupaOCR.lanczos(source, Math.max(1, Math.round(w * s)), Math.max(1, Math.round(h * s)));
      origin = [l, t];
      scale = [source.w / w, source.h / h];
      const zoomed = await engine.read(source);
      readings = 2;
      b = python("rate", zoomed);
      if (b.score >= a.score) { best = zoomed; top = b; bestOrigin = origin; bestScale = scale; }
    }
    if (!a.complete && !(b && b.complete)) {
      say("contrast");
      const k = found ? 1 : Math.min(1.6, target.side / Math.max(source.w, source.h));
      if (Math.abs(k - 1) > 0.05) {
        const big = LupaOCR.lanczos(source, Math.round(source.w * k), Math.round(source.h * k));
        scale = [scale[0] * big.w / source.w, scale[1] * big.h / source.h];
        source = big;
      }
      const third = await engine.read(LupaOCR.raiseContrast(source)), c = python("rate", third);
      readings += 1;
      if (c.score > top.score) { best = third; bestOrigin = origin; bestScale = scale; }
    }
  }
  const boxes = best.map(x => ({ text: x.text, score: x.score,
    quad: x.quad.map(([px, py]) => [bestOrigin[0] + px / bestScale[0], bestOrigin[1] + py / bestScale[1]]) }));
  return { ...python("finish", best, first), boxes, angle, readings, size: [img.w, img.h], image: img.d, seconds: (performance.now() - t0) / 1000 };
}

onmessage = async e => {
  const { id, photo } = e.data;
  try {
    ready = ready || start();
    const result = await readPhoto(photo);
    postMessage({ type: "done", id, result }, [result.image.buffer]);
  } catch (err) {
    const loaded = ready && await ready.then(() => true, () => false);
    if (!loaded) ready = null;            // a failed download can be tried again
    postMessage({ type: "error", id, loaded, message: String(err && err.message || err) });
  }
};
