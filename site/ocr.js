// Lupa in the browser: what RapidOCR and lupa_ocr/align.py do, on RGB arrays, with
// onnxruntime-web. Images are {w, h, d: Uint8Array RGB}. Used by worker.js.

export const LupaOCR = (() => {
  const DET_LIMIT = 736, THRESH = 0.3, BOX_THRESH = 0.5, UNCLIP = 1.4, MAX_CANDIDATES = 1000;
  const REC_H = 48, REC_W = 320, REC_BATCH = 6, TEXT_SCORE = 0.5, MIN_SIDE = 30;
  const DET_SIDE = 1280, FLIP_BOXES = 8;
  const MAX_SIDE = 1600, READ_SIDE = 2000;
  const RO_FIX = { "\u015f": "\u0219", "\u015e": "\u0218", "\u0163": "\u021b", "\u0162": "\u021a" };

  // Python's round(): halves go to the even neighbour.
  const pyRound = x => {
    const f = Math.floor(x), d = x - f;
    return d > 0.5 ? f + 1 : d < 0.5 ? f : (f % 2 === 0 ? f : f + 1);
  };
  const mod = (a, n) => ((a % n) + n) % n;
  const hypot = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);

  // --- Images: {w, h, d: Uint8Array RGB} ---

  // cv2.resize INTER_LINEAR (half-pixel centres).
  function resize(img, nw, nh) {
    const { w, h, d } = img, out = new Uint8Array(nw * nh * 3);
    const sx = w / nw, sy = h / nh;
    const xa = new Int32Array(nw), xb = new Int32Array(nw), xf = new Float32Array(nw);
    for (let x = 0; x < nw; x++) {
      let f = (x + 0.5) * sx - 0.5;
      if (f < 0) f = 0;
      let i = Math.floor(f);
      if (i >= w - 1) { i = w - 1; f = i; }
      xa[x] = i * 3; xb[x] = Math.min(i + 1, w - 1) * 3; xf[x] = f - i;
    }
    for (let y = 0; y < nh; y++) {
      let f = (y + 0.5) * sy - 0.5;
      if (f < 0) f = 0;
      let i = Math.floor(f);
      if (i >= h - 1) { i = h - 1; f = i; }
      const r0 = i * w * 3, r1 = Math.min(i + 1, h - 1) * w * 3, wy = f - i;
      let o = y * nw * 3;
      for (let x = 0; x < nw; x++) {
        const a = xa[x], b = xb[x], wx = xf[x];
        for (let c = 0; c < 3; c++) {
          const top = d[r0 + a + c] + (d[r0 + b + c] - d[r0 + a + c]) * wx;
          const bot = d[r1 + a + c] + (d[r1 + b + c] - d[r1 + a + c]) * wx;
          out[o++] = top + (bot - top) * wy + 0.5;
        }
      }
    }
    return { w: nw, h: nh, d: out };
  }

  // PIL's Image.resize(LANCZOS).
  function lanczos(img, nw, nh) {
    const sinc = x => x === 0 ? 1 : Math.sin(Math.PI * x) / (Math.PI * x);
    const kernel = x => Math.abs(x) < 3 ? sinc(x) * sinc(x / 3) : 0;
    function weights(from, to) {
      const step = from / to, f = Math.max(step, 1), out = [];
      for (let i = 0; i < to; i++) {
        const c = (i + 0.5) * step, lo = Math.max(0, Math.trunc(c - 3 * f + 0.5)), hi = Math.min(from, Math.trunc(c + 3 * f + 0.5));
        const w = [];
        let sum = 0;
        for (let k = lo; k < hi; k++) { const v = kernel((k + 0.5 - c) / f); w.push(v); sum += v; }
        out.push({ lo, w: w.map(v => v / sum) });
      }
      return out;
    }
    const { w, h, d } = img, wx = weights(w, nw), wy = weights(h, nh);
    const mid = new Uint8ClampedArray(nw * h * 3), out = new Uint8ClampedArray(nw * nh * 3);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < nw; x++) {
        const { lo, w: ws } = wx[x];
        let a = 0, b = 0, c = 0, s = (y * w + lo) * 3;
        for (let k = 0; k < ws.length; k++, s += 3) { a += d[s] * ws[k]; b += d[s + 1] * ws[k]; c += d[s + 2] * ws[k]; }
        const o = (y * nw + x) * 3;
        mid[o] = a; mid[o + 1] = b; mid[o + 2] = c;
      }
    }
    for (let y = 0; y < nh; y++) {
      const { lo, w: ws } = wy[y];
      for (let x = 0; x < nw * 3; x++) {
        let a = 0;
        for (let k = 0; k < ws.length; k++) a += mid[(lo + k) * nw * 3 + x] * ws[k];
        out[y * nw * 3 + x] = a;
      }
    }
    return { w: nw, h: nh, d: new Uint8Array(out.buffer) };
  }

  // The lightness with its local contrast raised: cv2 RGB -> Lab, createCLAHE(3.0, (8, 8)), Lab -> RGB.
  function raiseContrast(img) {
    const { w, h, d } = img, n = w * h, L = new Uint8Array(n), A = new Float32Array(n), B = new Float32Array(n);
    const lin = new Float32Array(256);
    for (let i = 0; i < 256; i++) { const v = i / 255; lin[i] = v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }
    const f = t => t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116;
    for (let i = 0; i < n; i++) {
      const r = lin[d[3 * i]], g = lin[d[3 * i + 1]], b = lin[d[3 * i + 2]];
      const X = f((0.412453 * r + 0.357580 * g + 0.180423 * b) / 0.950456), Y0 = 0.212671 * r + 0.715160 * g + 0.072169 * b;
      const Y = f(Y0), Z = f((0.019334 * r + 0.119193 * g + 0.950227 * b) / 1.088754);
      L[i] = Math.round((Y0 > 0.008856 ? 116 * Y - 16 : 903.3 * Y0) * 2.55);
      A[i] = 500 * (X - Y); B[i] = 200 * (Y - Z);
    }
    const T = 8, W = w % T ? w + T - w % T : w, H = h % T ? h + T - h % T : h;        // padded like cv2 (mirrored edge)
    const tw = W / T, th = H / T, area = tw * th, clip = Math.max(1, Math.trunc(3 * area / 256));
    const mirror = (i, m) => i < m ? i : Math.max(0, 2 * m - 2 - i);
    const luts = [];
    for (let ty = 0; ty < T; ty++) {
      for (let tx = 0; tx < T; tx++) {
        const hist = new Int32Array(256);
        for (let y = ty * th; y < (ty + 1) * th; y++) {
          for (let x = tx * tw; x < (tx + 1) * tw; x++) hist[L[mirror(y, h) * w + mirror(x, w)]]++;
        }
        let over = 0;
        for (let i = 0; i < 256; i++) if (hist[i] > clip) { over += hist[i] - clip; hist[i] = clip; }
        const each = Math.trunc(over / 256);
        let rest = over - each * 256;
        for (let i = 0; i < 256; i++) hist[i] += each;
        if (rest) for (let i = 0, st = Math.max(1, Math.trunc(256 / rest)); i < 256 && rest > 0; i += st, rest--) hist[i]++;
        const lut = new Uint8Array(256);
        for (let i = 0, sum = 0; i < 256; i++) { sum += hist[i]; lut[i] = Math.min(255, pyRound(sum * 255 / area)); }
        luts.push(lut);
      }
    }
    const out = new Uint8ClampedArray(n * 3), gamma = v => 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(v, 1 / 2.4) - 0.055);
    const finv = t => t > 0.206893 ? t * t * t : (t - 16 / 116) / 7.787;
    const clampT = t => Math.max(0, Math.min(T - 1, t));
    for (let y = 0; y < h; y++) {
      const fy = y / th - 0.5, y1 = Math.floor(fy), ay = fy - y1, r1 = clampT(y1) * T, r2 = clampT(y1 + 1) * T;
      for (let x = 0; x < w; x++) {
        const fx = x / tw - 0.5, x1 = Math.floor(fx), ax = fx - x1, c1 = clampT(x1), c2 = clampT(x1 + 1);
        const i = y * w + x, v = L[i];
        const l = Math.round((luts[r1 + c1][v] * (1 - ax) + luts[r1 + c2][v] * ax) * (1 - ay) +
                             (luts[r2 + c1][v] * (1 - ax) + luts[r2 + c2][v] * ax) * ay) / 2.55;
        const Y = (l + 16) / 116, X = finv(Y + A[i] / 500) * 0.950456, Z = finv(Y - B[i] / 200) * 1.088754, yy = l > 7.9996 ? Y * Y * Y : l / 903.3;
        out[3 * i] = gamma(Math.max(0, 3.240479 * X - 1.53715 * yy - 0.498535 * Z));
        out[3 * i + 1] = gamma(Math.max(0, -0.969256 * X + 1.875991 * yy + 0.041556 * Z));
        out[3 * i + 2] = gamma(Math.max(0, 0.055648 * X - 0.204043 * yy + 1.057311 * Z));
      }
    }
    return { w, h, d: new Uint8Array(out.buffer) };
  }

  // Exact turns by 90 / 180 / 270 degrees counter-clockwise (PIL rotate).
  function turn(img, quarter) {
    const { w, h, d } = img;
    quarter = mod(quarter, 4);
    if (quarter === 0) return img;
    const nw = quarter === 2 ? w : h, nh = quarter === 2 ? h : w;
    const out = new Uint8Array(w * h * 3);
    for (let y = 0; y < nh; y++) {
      for (let x = 0; x < nw; x++) {
        let sx, sy;
        if (quarter === 1) { sx = w - 1 - y; sy = x; }
        else if (quarter === 2) { sx = w - 1 - x; sy = h - 1 - y; }
        else { sx = y; sy = h - 1 - x; }
        const o = (y * nw + x) * 3, s = (sy * w + sx) * 3;
        out[o] = d[s]; out[o + 1] = d[s + 1]; out[o + 2] = d[s + 2];
      }
    }
    return { w: nw, h: nh, d: out };
  }

  function edgeColor(img) {
    const { w, h, d } = img, ch = [[], [], []];
    const add = (x, y) => { const s = (y * w + x) * 3; ch[0].push(d[s]); ch[1].push(d[s + 1]); ch[2].push(d[s + 2]); };
    for (let x = 0; x < w; x++) { add(x, 0); add(x, h - 1); }
    for (let y = 0; y < h; y++) { add(0, y); add(w - 1, y); }
    return ch.map(v => {
      v.sort((a, b) => a - b);
      const m = v.length >> 1;
      return Math.trunc(v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2);
    });
  }

  // align._rotate: counter-clockwise, canvas expanded, edge colour fill.
  function rotate(img, degrees) {
    if (Math.abs(degrees) < 0.3) return img;
    if (Math.abs(mod(degrees, 90)) < 1e-6) return turn(img, Math.round(degrees / 90));
    const { w, h, d } = img, fill = edgeColor(img);
    const t = degrees * Math.PI / 180, c = Math.cos(t), s = Math.sin(t);
    const ex = (w * Math.abs(c) + h * Math.abs(s)) / 2, ey = (w * Math.abs(s) + h * Math.abs(c)) / 2;
    const nw = Math.ceil(w / 2 + ex) - Math.floor(w / 2 - ex);
    const nh = Math.ceil(h / 2 + ey) - Math.floor(h / 2 - ey);
    const out = new Uint8ClampedArray(nw * nh * 3);
    // PIL's bicubic weights (a = -0.5) of the 4 pixels around a point t after the second one
    const near = t => ((1.5 * t - 2.5) * t) * t + 1, far = t => ((-0.5 * t + 2.5) * t - 4) * t + 2;
    const cubic = t => [far(1 + t), near(t), near(1 - t), far(2 - t)];
    for (let Y = 0; Y < nh; Y++) {
      for (let X = 0; X < nw; X++) {
        const dx = X + 0.5 - nw / 2, dy = Y + 0.5 - nh / 2;
        const u = w / 2 + dx * c - dy * s - 0.5, v = h / 2 + dx * s + dy * c - 0.5;
        const o = (Y * nw + X) * 3;
        if (u < -0.5 || v < -0.5 || u > w - 0.5 || v > h - 0.5) {
          out[o] = fill[0]; out[o + 1] = fill[1]; out[o + 2] = fill[2];
          continue;
        }
        const ui = Math.floor(u), vi = Math.floor(v), cx = cubic(u - ui), cy = cubic(v - vi);
        let r = 0, g = 0, bl = 0;
        for (let j = 0; j < 4; j++) {
          const row = Math.max(0, Math.min(h - 1, vi - 1 + j)) * w;
          for (let i = 0; i < 4; i++) {
            const p = (row + Math.max(0, Math.min(w - 1, ui - 1 + i))) * 3, k = cx[i] * cy[j];
            r += d[p] * k; g += d[p + 1] * k; bl += d[p + 2] * k;
          }
        }
        out[o] = r; out[o + 1] = g; out[o + 2] = bl;
      }
    }
    return { w: nw, h: nh, d: new Uint8Array(out.buffer) };
  }

  // align.rotate_points
  function rotatePoints(q, w, h, degrees, nw, nh) {
    if (Math.abs(degrees) < 0.3) return q;
    const t = degrees * Math.PI / 180, c = Math.cos(t), s = Math.sin(t);
    return q.map(([px, py]) => {
      const x = px - w / 2, y = py - h / 2;
      return [nw / 2 + x * c + y * s, nh / 2 - x * s + y * c];
    });
  }

  function crop(img, x0, y0, x1, y1) {
    const { w, h, d } = img, cw = x1 - x0, ch = y1 - y0, out = new Uint8Array(cw * ch * 3);
    for (let y = 0; y < ch; y++) {
      const sy = y0 + y;
      if (sy < 0 || sy >= h) continue;
      for (let x = 0; x < cw; x++) {
        const sx = x0 + x;
        if (sx < 0 || sx >= w) continue;
        const o = (y * cw + x) * 3, s = (sy * w + sx) * 3;
        out[o] = d[s]; out[o + 1] = d[s + 1]; out[o + 2] = d[s + 2];
      }
    }
    return { w: cw, h: ch, d: out };
  }

  // --- Geometry ---

  function hull(pts) {
    pts = pts.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    if (pts.length < 3) return pts;
    const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lo = [], up = [];
    for (const p of pts) {
      while (lo.length >= 2 && cross(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop();
      lo.push(p);
    }
    for (let i = pts.length - 1; i >= 0; i--) {
      const p = pts[i];
      while (up.length >= 2 && cross(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop();
      up.push(p);
    }
    lo.pop(); up.pop();
    return lo.concat(up);
  }

  // cv2.minAreaRect: {cx, cy, u (unit axis), w along u, h along v}.
  function minAreaRect(pts) {
    const hp = hull(pts);
    if (hp.length === 1) return { cx: hp[0][0], cy: hp[0][1], u: [1, 0], w: 0, h: 0 };
    let best = null;
    for (let i = 0; i < hp.length; i++) {
      const a = hp[i], b = hp[(i + 1) % hp.length];
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (len === 0) continue;
      const ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len;
      let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
      for (const p of hp) {
        const pu = p[0] * ux + p[1] * uy, pv = -p[0] * uy + p[1] * ux;
        if (pu < minU) minU = pu; if (pu > maxU) maxU = pu;
        if (pv < minV) minV = pv; if (pv > maxV) maxV = pv;
      }
      const area = (maxU - minU) * (maxV - minV);
      if (!best || area < best.area) {
        const mu = (minU + maxU) / 2, mv = (minV + maxV) / 2;
        best = { area, cx: mu * ux - mv * uy, cy: mu * uy + mv * ux, u: [ux, uy], w: maxU - minU, h: maxV - minV };
      }
    }
    return best;
  }

  function rectCorners(r) {
    const [ux, uy] = r.u, vx = -uy, vy = ux, hw = r.w / 2, hh = r.h / 2;
    return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) =>
      [r.cx + a * hw * ux + b * hh * vx, r.cy + a * hw * uy + b * hh * vy]);
  }

  // DBPostProcess.get_mini_boxes ordering.
  function miniBox(corners) {
    const p = corners.slice().sort((a, b) => a[0] - b[0]);
    let i1, i2, i3, i4;
    if (p[1][1] > p[0][1]) { i1 = 0; i4 = 1; } else { i1 = 1; i4 = 0; }
    if (p[3][1] > p[2][1]) { i2 = 2; i3 = 3; } else { i2 = 3; i3 = 2; }
    return [p[i1], p[i2], p[i3], p[i4]];
  }

  function insideConvex(q, x, y) {
    let pos = false, neg = false;
    for (let i = 0; i < 4; i++) {
      const a = q[i], b = q[(i + 1) % 4];
      const cr = (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]);
      if (cr > 1e-9) pos = true; else if (cr < -1e-9) neg = true;
      if (pos && neg) return false;
    }
    return true;
  }

  function boxScoreFast(pred, W, H, box) {
    const xs = box.map(p => p[0]), ys = box.map(p => p[1]);
    const clip = (v, hi) => Math.max(0, Math.min(hi, v));
    const xmin = clip(Math.floor(Math.min(...xs)), W - 1), xmax = clip(Math.ceil(Math.max(...xs)), W - 1);
    const ymin = clip(Math.floor(Math.min(...ys)), H - 1), ymax = clip(Math.ceil(Math.max(...ys)), H - 1);
    const q = box.map(p => [Math.trunc(p[0] - xmin) + xmin, Math.trunc(p[1] - ymin) + ymin]);
    let sum = 0, n = 0;
    for (let y = ymin; y <= ymax; y++) {
      for (let x = xmin; x <= xmax; x++) {
        if (insideConvex(q, x, y)) { sum += pred[y * W + x]; n++; }
      }
    }
    return n ? sum / n : 0;
  }

  function orderClockwise(pts) {
    const xs = pts.slice().sort((a, b) => a[0] - b[0]);
    const left = xs.slice(0, 2).sort((a, b) => a[1] - b[1]);
    const right = xs.slice(2).sort((a, b) => a[1] - b[1]);
    return [left[0], right[0], right[1], left[1]];
  }

  function dbPostProcess(pred, W, H, destW, destH) {
    const N = W * H, bin = new Uint8Array(N), mask = new Uint8Array(N);
    for (let i = 0; i < N; i++) bin[i] = pred[i] > THRESH ? 1 : 0;
    for (let y = 0; y < H; y++) {           // dilate, 2x2 kernel, anchor (1, 1)
      for (let x = 0; x < W; x++) {
        const i = y * W + x;
        mask[i] = bin[i] | (x > 0 ? bin[i - 1] : 0) | (y > 0 ? bin[i - W] : 0) | (x > 0 && y > 0 ? bin[i - W - 1] : 0);
      }
    }
    const label = new Int32Array(N), stack = new Int32Array(N);
    const boxes = [];
    let comps = 0;
    for (let start = 0; start < N && comps < MAX_CANDIDATES; start++) {
      if (!mask[start] || label[start]) continue;
      comps++;
      const edge = [];
      let sp = 0;
      stack[sp++] = start;
      label[start] = comps;
      while (sp) {
        const i = stack[--sp], x = i % W, y = (i - x) / W;
        if (x === 0 || y === 0 || x === W - 1 || y === H - 1 ||
            !mask[i - 1] || !mask[i + 1] || !mask[i - W] || !mask[i + W]) edge.push([x, y]);
        for (let dy = -1; dy <= 1; dy++) {
          const yy = y + dy;
          if (yy < 0 || yy >= H) continue;
          for (let dx = -1; dx <= 1; dx++) {
            const xx = x + dx;
            if (xx < 0 || xx >= W) continue;
            const j = yy * W + xx;
            if (mask[j] && !label[j]) { label[j] = comps; stack[sp++] = j; }
          }
        }
      }
      const r = minAreaRect(edge);
      if (Math.min(r.w, r.h) < 3) continue;
      const box = miniBox(rectCorners(r));
      if (boxScoreFast(pred, W, H, box) < BOX_THRESH) continue;
      const dist = r.w * r.h * UNCLIP / (2 * (r.w + r.h));
      const big = { cx: r.cx, cy: r.cy, u: r.u, w: r.w + 2 * dist, h: r.h + 2 * dist };
      if (Math.min(big.w, big.h) < 5) continue;
      let q = miniBox(rectCorners(big)).map(([x, y]) => [
        Math.max(0, Math.min(destW, pyRound(x / W * destW))),
        Math.max(0, Math.min(destH, pyRound(y / H * destH)))]);
      q = orderClockwise(q).map(([x, y]) => [
        Math.trunc(Math.min(Math.max(x, 0), destW - 1)), Math.trunc(Math.min(Math.max(y, 0), destH - 1))]);
      if (Math.trunc(hypot(q[0], q[1])) <= 3 || Math.trunc(hypot(q[0], q[3])) <= 3) continue;
      boxes.push(q);
    }
    // TextDetector.sorted_boxes: top to bottom, then left to right on a line.
    boxes.sort((a, b) => a[0][1] - b[0][1] || a[0][0] - b[0][0]);
    for (let i = 0; i < boxes.length - 1; i++) {
      for (let j = i; j >= 0; j--) {
        if (Math.abs(boxes[j + 1][0][1] - boxes[j][0][1]) < 10 && boxes[j + 1][0][0] < boxes[j][0][0]) {
          [boxes[j], boxes[j + 1]] = [boxes[j + 1], boxes[j]];
        } else break;
      }
    }
    return boxes;
  }

  // Homography mapping src[i] -> dst[i] (4 points).
  function homography(src, dst) {
    const A = [], b = [];
    for (let i = 0; i < 4; i++) {
      const [x, y] = src[i], [X, Y] = dst[i];
      A.push([x, y, 1, 0, 0, 0, -x * X, -y * X]); b.push(X);
      A.push([0, 0, 0, x, y, 1, -x * Y, -y * Y]); b.push(Y);
    }
    for (let c = 0; c < 8; c++) {
      let p = c;
      for (let r = c + 1; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      [A[c], A[p]] = [A[p], A[c]]; [b[c], b[p]] = [b[p], b[c]];
      for (let r = 0; r < 8; r++) {
        if (r === c || A[c][c] === 0) continue;
        const f = A[r][c] / A[c][c];
        for (let k = c; k < 8; k++) A[r][k] -= f * A[c][k];
        b[r] -= f * b[c];
      }
    }
    const m = b.map((v, i) => v / A[i][i]);
    return [...m, 1];
  }

  // get_rotate_crop_image: the quad straightened to a rectangle.
  function cropQuad(img, q) {
    const cw = Math.trunc(Math.max(hypot(q[0], q[1]), hypot(q[2], q[3])));
    const ch = Math.trunc(Math.max(hypot(q[0], q[3]), hypot(q[1], q[2])));
    if (cw < 1 || ch < 1) return null;
    const m = homography([[0, 0], [cw, 0], [cw, ch], [0, ch]], q);
    const { w, h, d } = img, out = new Uint8Array(cw * ch * 3);
    for (let y = 0; y < ch; y++) {
      for (let x = 0; x < cw; x++) {
        const z = m[6] * x + m[7] * y + m[8];
        let u = (m[0] * x + m[1] * y + m[2]) / z, v = (m[3] * x + m[4] * y + m[5]) / z;
        u = Math.max(0, Math.min(w - 1, u)); v = Math.max(0, Math.min(h - 1, v));
        const x0 = Math.floor(u), y0 = Math.floor(v), x1 = Math.min(w - 1, x0 + 1), y1 = Math.min(h - 1, y0 + 1);
        const fx = u - x0, fy = v - y0, o = (y * cw + x) * 3;
        for (let k = 0; k < 3; k++) {
          const a = d[(y0 * w + x0) * 3 + k], b = d[(y0 * w + x1) * 3 + k];
          const e = d[(y1 * w + x0) * 3 + k], f = d[(y1 * w + x1) * 3 + k];
          const top = a + (b - a) * fx, bot = e + (f - e) * fx;
          out[o + k] = top + (bot - top) * fy + 0.5;
        }
      }
    }
    const res = { w: cw, h: ch, d: out };
    return ch / cw >= 1.5 ? turn(res, 1) : res;
  }

  // --- The engine ---

  async function create(ort, files) {
    const opts = { executionProviders: ["wasm"], graphOptimizationLevel: "all" };
    const detS = await ort.InferenceSession.create(new Uint8Array(files.det), opts);
    const recS = await ort.InferenceSession.create(new Uint8Array(files.rec), opts);
    const lines = files.dict.split("\n").map(l => l.replace(/\r$/, ""));
    if (lines.length && lines[lines.length - 1] === "") lines.pop();
    const chars = ["blank", ...lines, " "];

    // Normalised BGR planes ((v / 255 - 0.5) / 0.5) into t at offset, row width tw.
    function fill(img, t, offset, tw, th) {
      const { w, h, d } = img, plane = tw * th;
      for (let y = 0; y < h; y++) {
        for (let x = 0; x < w; x++) {
          const s = (y * w + x) * 3, o = offset + y * tw + x;
          t[o] = d[s + 2] / 127.5 - 1;
          t[o + plane] = d[s + 1] / 127.5 - 1;
          t[o + 2 * plane] = d[s] / 127.5 - 1;
        }
      }
    }

    async function detect(img) {
      const { w, h } = img;
      const ratio = Math.min(w, h) < DET_LIMIT ? DET_LIMIT / Math.min(w, h) : 1;
      const rh = Math.max(32, pyRound(Math.trunc(h * ratio) / 32) * 32);
      const rw = Math.max(32, pyRound(Math.trunc(w * ratio) / 32) * 32);
      const t = new Float32Array(3 * rw * rh);
      fill(resize(img, rw, rh), t, 0, rw, rh);
      const out = await detS.run({ [detS.inputNames[0]]: new ort.Tensor("float32", t, [1, 3, rh, rw]) });
      return dbPostProcess(out[detS.outputNames[0]].data, rw, rh, w, h);
    }

    async function recognize(crops, batch = REC_BATCH) {
      const res = new Array(crops.length);
      const order = crops.map((c, i) => i).sort((a, b) => crops[a].w / crops[a].h - crops[b].w / crops[b].h);
      for (let s = 0; s < order.length; s += batch) {
        const ids = order.slice(s, s + batch);
        let maxWH = REC_W / REC_H;
        ids.forEach(i => { maxWH = Math.max(maxWH, crops[i].w / crops[i].h); });
        const tw = Math.trunc(REC_H * maxWH), size = 3 * REC_H * tw;
        const t = new Float32Array(ids.length * size);
        ids.forEach((i, k) => {
          const c = crops[i];
          const rw = Math.min(tw, Math.ceil(REC_H * c.w / c.h));
          fill(resize(c, rw, REC_H), t, k * size, tw, REC_H);
        });
        const out = await recS.run({ [recS.inputNames[0]]: new ort.Tensor("float32", t, [ids.length, 3, REC_H, tw]) });
        const o = out[recS.outputNames[0]], [, T, C] = o.dims, p = o.data;
        ids.forEach((i, k) => {
          let text = "", sum = 0, n = 0, prev = -1;
          for (let j = 0; j < T; j++) {
            let best = 0, bp = -1;
            const base = (k * T + j) * C;
            for (let c = 0; c < C; c++) if (p[base + c] > bp) { bp = p[base + c]; best = c; }
            if (best !== 0 && best !== prev) { text += chars[best] || ""; sum += bp; n++; }
            prev = best;
          }
          res[i] = { text, score: n ? sum / n : 0 };
        });
      }
      return res;
    }

    // RapidOCR with use_det=False: the crop's short side raised to 30 px first.
    async function recognizeAlone(img) {
      if (Math.min(img.w, img.h) < MIN_SIDE) {
        const r = img.h < img.w ? MIN_SIDE / img.h : MIN_SIDE / img.w;
        const nh = pyRound(Math.trunc(img.h * r) / 32) * 32, nw = pyRound(Math.trunc(img.w * r) / 32) * 32;
        if (nh <= 0 || nw <= 0) return null;
        img = resize(img, nw, nh);
      }
      return (await recognize([img], 1))[0];
    }

    // align.text_angle
    function textAngle(quads) {
      const angles = [], weights = [];
      for (const q of quads) {
        const e1 = [q[1][0] - q[0][0], q[1][1] - q[0][1]], e2 = [q[2][0] - q[1][0], q[2][1] - q[1][1]];
        const n1 = Math.hypot(...e1), n2 = Math.hypot(...e2);
        const e = n1 >= n2 ? e1 : e2, long = Math.max(n1, n2), short = Math.min(n1, n2);
        if (long < 8 || long < 1.3 * short) continue;
        angles.push(mod(Math.atan2(e[1], e[0]) * 180 / Math.PI, 180));
        weights.push(long);
      }
      if (!angles.length) return null;
      const hist = new Float64Array(180);
      angles.forEach((a, i) => {
        for (let dd = -3; dd <= 3; dd++) hist[mod(pyRound(a + dd), 180)] += weights[i] * (1 - Math.abs(dd) / 4);
      });
      let peak = 0;
      for (let i = 1; i < 180; i++) if (hist[i] > hist[peak]) peak = i;
      let sw = 0, sd = 0;
      angles.forEach((a, i) => {
        const diff = mod(a - peak + 90, 180) - 90;
        if (Math.abs(diff) <= 6) { sw += weights[i]; sd += diff * weights[i]; }
      });
      const refined = sw ? peak + sd / sw : peak;
      return mod(refined + 90, 180) - 90;
    }

    async function confidence(img, quads) {
      const area = q => {
        const xs = q.map(p => p[0]), ys = q.map(p => p[1]);
        return (Math.max(...xs) - Math.min(...xs)) * (Math.max(...ys) - Math.min(...ys));
      };
      const top = quads.slice().sort((a, b) => area(b) - area(a)).slice(0, FLIP_BOXES);
      let total = 0, n = 0;
      for (const q of top) {
        const xs = q.map(p => p[0]), ys = q.map(p => p[1]);
        const x0 = Math.trunc(Math.min(...xs)), y0 = Math.trunc(Math.min(...ys));
        const x1 = Math.ceil(Math.max(...xs)), y1 = Math.ceil(Math.max(...ys));
        if (x1 - x0 < 8 || y1 - y0 < 6) continue;
        const r = await recognizeAlone(crop(img, x0, y0, x1, y1));
        if (r) { total += r.score * r.text.length; n += r.text.length; }
      }
      return n ? total / n : 0;
    }

    // align.straighten
    async function straighten(image) {
      let small = image;
      if (Math.max(image.w, image.h) > DET_SIDE) {
        const k = DET_SIDE / Math.max(image.w, image.h);
        small = lanczos(image, Math.max(1, pyRound(image.w * k)), Math.max(1, pyRound(image.h * k)));
      }
      const found = await detect(small);
      const angle = textAngle(found);
      if (angle === null) return { img: image, angle: 0 };
      const smallR = rotate(small, angle);
      const quads = found.map(q => rotatePoints(q, small.w, small.h, angle, smallR.w, smallR.h));
      const upright = await confidence(smallR, quads);
      const flippedQuads = quads.map(q => q.map(([x, y]) => [smallR.w - x, smallR.h - y]));
      const flipped = await confidence(turn(smallR, 2), flippedQuads) > upright + 0.02;
      const total = angle + (flipped ? 180 : 0);
      return { img: Math.abs(total) >= 0.3 ? rotate(image, total) : image, angle: total };
    }

    // RapidOCR.__call__: -> [{text, quad, score}] in pixels of img.
    async function read(img) {
      let src = img, kx = 1, ky = 1;
      if (Math.max(img.w, img.h) > READ_SIDE) {
        const r = READ_SIDE / Math.max(img.w, img.h), to32 = v => Math.max(32, pyRound(Math.trunc(v * r) / 32) * 32);
        src = resize(img, to32(img.w), to32(img.h));
        kx = img.w / src.w; ky = img.h / src.h;
      }
      const quads = await detect(src), kept = [], crops = [];
      quads.forEach(q => { const c = cropQuad(src, q); if (c) { kept.push(q); crops.push(c); } });
      const boxes = [];
      (await recognize(crops)).forEach((r, i) => {
        if (!r.text.trim() || r.score < TEXT_SCORE) return;
        boxes.push({ text: r.text.replace(/[\u015f\u015e\u0163\u0162]/g, ch => RO_FIX[ch]),
                     quad: kept[i].map(p => [p[0] * kx, p[1] * ky]), score: r.score });
      });
      return boxes;
    }

    return { straighten, read };
  }

  // The photo as reader.load() gives it to the models.
  function shrink(img) {
    const k = MAX_SIDE / Math.max(img.w, img.h);
    return k < 1 ? lanczos(img, Math.max(1, pyRound(img.w * k)), Math.max(1, pyRound(img.h * k))) : img;
  }

  return { create, shrink, crop, lanczos, raiseContrast };
})();
