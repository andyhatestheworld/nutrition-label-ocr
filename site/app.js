// The examples (read beforehand by scripts/make_examples.py) and the visitor's own photo.
const ROWS = [
  ["energy_kj", "Energy", "kJ"], ["energy_kcal", "Energy", "kcal"], ["fat_g", "Fat", "g"],
  ["saturated_fat_g", "of which saturates", "g", true], ["carbohydrates_g", "Carbohydrate", "g"],
  ["sugars_g", "of which sugars", "g", true], ["fiber_g", "Fibre", "g"], ["proteins_g", "Protein", "g"],
  ["salt_g", "Salt", "g"],
];
// labels with all of energy, protein, carbohydrate, fat and fibre right, of 368 test photos
const RESULTS = [["Lupa 4 + Lentila 1", 211], ["PP-OCRv6 small + Lentila 8", 293], ["Lupa 4 + Lentila 8", 317]];
const TEST_PHOTOS = 368;

const $ = id => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
let examples = [], current = null, boxesShown = true;

const same = (a, b) => a != null && b != null && Math.abs(a - b) <= Math.max(0.011, 0.01 * Math.abs(b));

function el(tag, props = {}, ...children) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...children);
  return e;
}

function drawStage() {
  const stage = $("stage"), ex = current, [w, h] = ex.size;
  stage.replaceChildren();
  $("picked").textContent = "";
  $("showPhoto").setAttribute("aria-pressed", String(!boxesShown));
  $("showBoxes").setAttribute("aria-pressed", String(boxesShown));
  if (!boxesShown) {
    stage.append(el("img", { src: ex.photo, alt: "The photo as it was taken" }));
    return;
  }
  const svg = document.createElementNS(SVG, "svg");
  // only the part that was read, with a margin: the rest of the photo makes the text tiny on a phone
  const points = ex.boxes.length ? ex.boxes.flatMap(b => b.quad) : [[0, 0], [w, h]];
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]), pad = 0.04 * Math.max(w, h);
  const x0 = Math.max(0, Math.min(...xs) - pad), y0 = Math.max(0, Math.min(...ys) - pad);
  const x1 = Math.min(w, Math.max(...xs) + pad), y1 = Math.min(h, Math.max(...ys) + pad);
  svg.setAttribute("viewBox", `${x0} ${y0} ${x1 - x0} ${y1 - y0}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "The straightened photo with a rectangle around each piece of text");
  const image = document.createElementNS(SVG, "image");
  image.setAttribute("href", ex.straightened);
  image.setAttribute("width", w);
  image.setAttribute("height", h);
  svg.append(image);
  for (const box of ex.boxes) {
    const p = document.createElementNS(SVG, "polygon");
    p.setAttribute("points", box.quad.map(q => q.join(",")).join(" "));
    if (/\d/.test(box.text)) p.classList.add("number");
    const pick = () => {
      svg.querySelectorAll(".on").forEach(o => o.classList.remove("on"));
      p.classList.add("on");
      $("picked").textContent = `"${box.text}", confidence ${Math.round(box.score * 100)}%`;
    };
    p.addEventListener("click", pick);
    p.addEventListener("mouseenter", pick);
    svg.append(p);
  }
  stage.append(svg);
  $("picked").textContent = ex.boxes.length ? "Tap a rectangle to see what was read. Green ones hold a number." : "";
}

function show(ex) {
  current = ex;
  [...$("thumbs").children].forEach((b, i) => b.setAttribute("aria-pressed", String(examples[i] === ex)));
  $("title").textContent = ex.title;
  $("note").textContent = ex.note;
  const turned = Math.round(((ex.angle + 180) % 360 + 360) % 360 - 180);
  $("turned").textContent = Math.abs(turned) >= 1 ? `turned by ${Math.abs(turned)} degrees` : "";
  $("text").textContent = ex.text;
  $("printedHead").hidden = !ex.printed;
  const body = $("values"), printedOf = ex.printed || {};
  body.replaceChildren();
  let right = 0, total = 0;
  for (const [key, name, unit, sub] of ROWS) {
    const read = ex.values[key], printed = printedOf[key];
    if (read == null && printed == null) continue;
    const ok = same(read, printed);
    total += 1;
    right += ok;
    const row = el("tr", {}, el("td", { textContent: name, className: sub ? "sub" : "" }),
      el("td", { textContent: read == null ? "not read" : `${read} ${unit}`, className: `num ${!ex.printed ? "" : ok ? "ok" : "bad"}` }));
    if (ex.printed) row.append(el("td", { textContent: printed == null ? "-" : `${printed} ${unit}`, className: "num" }));
    body.append(row);
  }
  const per = ex.unit ? `per 100 ${ex.unit}` : "no \"per 100 g\" found on the label";
  if (ex.printed) {
    $("verdict").textContent = right === total ? `All ${total} values right, ${per}.` : `${right} of ${total} values right, ${per}.`;
    $("verdict").className = right === total ? "ok" : "bad";
  } else {
    $("verdict").textContent = total ? `Values ${per}. Check them against the label: about 1 label in 7 has one missing or wrong.`
      : "No nutrition values found. Try a sharper photo, with the whole table in it.";
    $("verdict").className = total ? "hint" : "bad";
  }
  drawStage();
}

// --- The visitor's own photo, read in worker.js ---

const STEPS = { download: "Downloading the model", start: "Starting", straighten: "Straightening the photo", read: "Reading the label",
                zoom: "Reading the table again, enlarged", contrast: "Reading it once more, with more contrast" };
const DECODE_SIDE = 4000;       // bigger photos are halved by the browser first: some phones cannot hold them in a canvas
let worker = null, jobs = 0, ownUrls = [];

function progress(step, share) {
  $("progress").hidden = !step;
  if (!step) return;
  $("step").textContent = STEPS[step] + (share == null ? "..." : ` ${Math.round(share * 100)}%`);
  $("bar").style.width = share == null ? "100%" : `${100 * share}%`;
  $("bar").classList.toggle("busy", share == null);
}

function fail(text) {
  progress(null);
  $("error").textContent = text;
  $("error").hidden = false;
}

async function pixels(file) {
  const url = URL.createObjectURL(file), img = new Image();
  img.src = url;
  await img.decode();
  const k = Math.min(1, DECODE_SIDE / Math.max(img.naturalWidth, img.naturalHeight));
  const canvas = el("canvas", { width: Math.round(img.naturalWidth * k), height: Math.round(img.naturalHeight * k) });
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  const rgba = ctx.getImageData(0, 0, canvas.width, canvas.height).data, d = new Uint8Array(canvas.width * canvas.height * 3);
  for (let i = 0, j = 0; i < rgba.length; i += 4) { d[j++] = rgba[i]; d[j++] = rgba[i + 1]; d[j++] = rgba[i + 2]; }
  return { url, photo: { w: canvas.width, h: canvas.height, d } };
}

function toUrl(rgb, [w, h]) {
  const canvas = el("canvas", { width: w, height: h }), ctx = canvas.getContext("2d"), data = ctx.createImageData(w, h);
  for (let i = 0, j = 0; j < rgb.length; i += 4) { data.data[i] = rgb[j++]; data.data[i + 1] = rgb[j++]; data.data[i + 2] = rgb[j++]; data.data[i + 3] = 255; }
  ctx.putImageData(data, 0, 0);
  return new Promise(done => canvas.toBlob(b => done(URL.createObjectURL(b)), "image/jpeg", 0.9));
}

async function readOwn(file) {
  const id = ++jobs;
  $("error").hidden = true;
  progress("start");
  let own;
  try { own = await pixels(file); } catch (e) { return fail("This file could not be opened as a photo. Try a JPEG or PNG."); }
  if (!worker) {
    worker = new Worker("worker.js", { type: "module" });
    worker.onerror = () => { worker = null; fail("This browser could not start the reader. A recent Chrome, Edge, Firefox or Safari is needed."); };
  }
  return new Promise(finished => {
    worker.onmessage = async e => {
      const m = e.data;
      if (m.type === "step") return progress(m.step, m.share);
      if (m.id !== id) return;
      if (m.type === "error") {
        fail(m.loaded ? "Something went wrong while reading this photo. Try another one." : "The model could not be downloaded. Check the connection and try again.");
        console.error(m.message);
        return finished(null);
      }
      const r = m.result;
      ownUrls.forEach(u => URL.revokeObjectURL(u));
      const straightened = await toUrl(r.image, r.size);
      ownUrls = [own.url, straightened];
      progress(null);
      show({ ...r, photo: own.url, straightened, title: "Your photo", note: `Read in ${r.seconds.toFixed(1)} seconds on this device.` });
      $("title").scrollIntoView({ block: "start" });
      finished(r);
    };
    worker.postMessage({ id, photo: own.photo }, [own.photo.d.buffer]);
  });
}

$("file").addEventListener("change", e => {
  const file = e.target.files[0];
  e.target.value = "";                  // the same photo can be picked again
  if (file) readOwn(file);
});

function drawBars() {
  const best = Math.max(...RESULTS.map(r => r[1]));
  for (const [name, n] of RESULTS) {
    const fill = el("b");
    fill.style.width = `${100 * n / TEST_PHOTOS}%`;
    $("bars").append(el("div", { className: n === best ? "bar best" : "bar" },
      el("span", {}, el("span", { textContent: name }), el("span", { textContent: `${n} of ${TEST_PHOTOS} (${Math.round(100 * n / TEST_PHOTOS)}%)` })),
      el("i", {}, fill)));
  }
}

// sw.js lets the reader use several processor cores. The page has to be loaded through it
// once, so it is reloaded right away on the first visit, before anything was clicked.
if ("serviceWorker" in navigator && window.isSecureContext && !window.crossOriginIsolated) {
  const first = !navigator.serviceWorker.controller && !sessionStorage.getItem("sw-tried");
  navigator.serviceWorker.register("sw.js").then(() => navigator.serviceWorker.ready).then(() => {
    if (!first || jobs) return;
    sessionStorage.setItem("sw-tried", "1");      // never twice, also where it does not help
    location.reload();
  }).catch(() => {});
}

drawBars();
$("showPhoto").addEventListener("click", () => { boxesShown = false; drawStage(); });
$("showBoxes").addEventListener("click", () => { boxesShown = true; drawStage(); });
fetch("examples.json").then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(data => {
  examples = data.examples.map(x => ({ ...x, photo: `img/${x.id}/photo.jpg`, straightened: `img/${x.id}/straightened.jpg` }));
  for (const ex of examples) {
    const b = el("button", { type: "button", title: ex.title }, el("img", { src: ex.photo, alt: ex.title, loading: "lazy" }));
    b.addEventListener("click", () => show(ex));
    $("thumbs").append(b);
  }
  show(examples[0]);
  for (const s of data.synthetic) {
    $("synthetic").append(el("figure", {}, el("img", { src: `img/synthetic/${s.file}`, alt: s.caption, loading: "lazy" }), el("figcaption", { textContent: s.caption })));
  }
}).catch(() => { $("loadError").hidden = false; });
