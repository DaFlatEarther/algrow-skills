// finish_probe.js - injected into a HyperFrames page before its own scripts run (page.evaluateOnNewDocument).
// It reads what is on screen at the current seek time and returns it as one JSON record:
//   - DOM text: glyph box, font size, cap height, colour, halo (stroke / shadow), opacity, transform (angle, skew,
//     3D tilt, scale x / y), clip signature, block (paragraph) it belongs to;
//   - SVG strokes: visible (drawn) part from stroke-dasharray / dashoffset, full path, width, arrow role, data-target;
//   - media and boxes: images, videos, canvases, plates with a background, thin bars, CSS rings;
//   - text-on-text overlaps that are really visible (paint order checked with elementsFromPoint);
//   - 2D canvas drawing, recorded by wrapping CanvasRenderingContext2D: every fillText / strokeText with its
//     transform, every stroked or filled path in screen pixels, every rect and image, per frame;
//   - text drawn into canvases that are later uploaded as WebGL textures (text on a 3D surface).
// Modes used for the screenshots: __fa.setMode({noText: true}) hides all text (the background behind it is left),
// __fa.setMode({noOverlay: true}) hides everything drawn on 2D canvases (the 3D world is left).
// Conventions read here (documented in references/finish-review.md):
//   data-role="arrow|leader|connector|line|highlight|card|label|prop|background"   what an element is
//   data-target="CSS selector"   the element an arrow / leader must land on;   data-from="CSS selector"  where it starts
//   data-finish-ignore            leave this element (and its subtree) out of the audit
(function () {
  if (window.__fa) return;
  const FA = (window.__fa = { mode: { noText: false, noOverlay: false }, frame: [], tex: [], texCanvases: new WeakSet(), keyN: 0, names: {}, sent: new Set() });
  const R = (v) => Math.round(v * 10) / 10;
  const R0 = (v) => Math.round(v);

  // ------------------------------------------------------------------ WebGL: which canvases become textures
  for (const C of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) {
    if (!C) continue;
    for (const fn of ["texImage2D", "texSubImage2D"]) {
      const o = C.prototype[fn];
      if (!o) continue;
      C.prototype[fn] = function (...a) {
        for (const x of a) if (x && typeof x === "object" && (x instanceof HTMLCanvasElement || (window.OffscreenCanvas && x instanceof OffscreenCanvas))) FA.texCanvases.add(x);
        return o.apply(this, a);
      };
    }
  }

  // ------------------------------------------------------------------ 2D canvas instrumentation
  const P = CanvasRenderingContext2D.prototype;
  const O = {};
  for (const n of ["beginPath", "moveTo", "lineTo", "bezierCurveTo", "quadraticCurveTo", "arc", "arcTo", "ellipse", "rect", "roundRect", "closePath",
    "stroke", "fill", "fillText", "strokeText", "fillRect", "strokeRect", "drawImage", "save", "restore", "clip"]) O[n] = P[n];
  const ST = new WeakMap();
  const st = (c) => { let s = ST.get(c); if (!s) { s = { subs: [], cur: null, clip: [false], last: null }; ST.set(c, s); } return s; };
  const attached = (cv) => cv && cv.isConnected && cv.tagName === "CANVAS";
  const tp = (c, x, y) => { const m = c.getTransform(); return [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f]; };
  const startSub = (s, p) => { s.cur = { pts: [p], closed: false, arcs: [] }; s.subs.push(s.cur); };
  const addPt = (s, p) => { if (!s.cur) startSub(s, p); else if (s.cur.pts.length < 1500) s.cur.pts.push(p); else s.cur.pts[s.cur.pts.length - 1] = p; };
  P.beginPath = function () { const s = st(this); s.subs = []; s.cur = null; return O.beginPath.apply(this, arguments); };
  P.moveTo = function (x, y) { startSub(st(this), tp(this, x, y)); return O.moveTo.apply(this, arguments); };
  P.lineTo = function (x, y) { addPt(st(this), tp(this, x, y)); return O.lineTo.apply(this, arguments); };
  P.bezierCurveTo = function (a, b, c2, d, x, y) {
    const s = st(this); const p0 = s.cur ? s.cur.pts[s.cur.pts.length - 1] : tp(this, a, b);
    const m = this.getTransform(); const inv = m.inverse(); const l0 = [inv.a * p0[0] + inv.c * p0[1] + inv.e, inv.b * p0[0] + inv.d * p0[1] + inv.f];
    for (let i = 1; i <= 12; i++) { const u = i / 12, v = 1 - u; addPt(s, tp(this, v * v * v * l0[0] + 3 * v * v * u * a + 3 * v * u * u * c2 + u * u * u * x, v * v * v * l0[1] + 3 * v * v * u * b + 3 * v * u * u * d + u * u * u * y)); }
    return O.bezierCurveTo.apply(this, arguments);
  };
  P.quadraticCurveTo = function (a, b, x, y) {
    const s = st(this); const p0 = s.cur ? s.cur.pts[s.cur.pts.length - 1] : tp(this, a, b);
    const m = this.getTransform(); const inv = m.inverse(); const l0 = [inv.a * p0[0] + inv.c * p0[1] + inv.e, inv.b * p0[0] + inv.d * p0[1] + inv.f];
    for (let i = 1; i <= 10; i++) { const u = i / 10, v = 1 - u; addPt(s, tp(this, v * v * l0[0] + 2 * v * u * a + u * u * x, v * v * l0[1] + 2 * v * u * b + u * u * y)); }
    return O.quadraticCurveTo.apply(this, arguments);
  };
  function arcLike(c, cx, cy, rx, ry, rot, a0, a1, ccw) {
    const s = st(c);
    let sw = ccw ? a0 - a1 : a1 - a0; if (sw < 0) sw += 2 * Math.PI; if (Math.abs(a1 - a0) >= 2 * Math.PI - 1e-6) sw = 2 * Math.PI;
    const n = Math.max(6, Math.min(48, Math.ceil(sw / (Math.PI / 16))));
    const cr = Math.cos(rot), sr = Math.sin(rot);
    for (let i = 0; i <= n; i++) {
      const a = a0 + (ccw ? -1 : 1) * sw * (i / n); const ex = rx * Math.cos(a), ey = ry * Math.sin(a);
      const p = tp(c, cx + ex * cr - ey * sr, cy + ex * sr + ey * cr);
      if (i === 0 && !s.cur) startSub(s, p); else addPt(s, p);
    }
    const m = c.getTransform(); const k = Math.sqrt(Math.abs(m.a * m.d - m.b * m.c));
    const cc = tp(c, cx, cy);
    if (s.cur) s.cur.arcs.push([R(cc[0]), R(cc[1]), R(rx * k), R(ry * k), R((sw * 180) / Math.PI)]);
  }
  P.arc = function (x, y, r, a0, a1, ccw) { arcLike(this, x, y, r, r, 0, a0, a1, !!ccw); return O.arc.apply(this, arguments); };
  P.ellipse = function (x, y, rx, ry, rot, a0, a1, ccw) { arcLike(this, x, y, rx, ry, rot, a0, a1, !!ccw); return O.ellipse.apply(this, arguments); };
  P.arcTo = function (x1, y1, x2, y2) { addPt(st(this), tp(this, x1, y1)); return O.arcTo.apply(this, arguments); };
  const rectPts = (c, x, y, w, h) => [tp(c, x, y), tp(c, x + w, y), tp(c, x + w, y + h), tp(c, x, y + h)];
  P.rect = function (x, y, w, h) { const s = st(this); const q = rectPts(this, x, y, w, h); startSub(s, q[0]); for (let i = 1; i < 4; i++) addPt(s, q[i]); s.cur.closed = true; s.cur.rect = true; return O.rect.apply(this, arguments); };
  if (O.roundRect) P.roundRect = function (x, y, w, h) { const s = st(this); const q = rectPts(this, x, y, w, h); startSub(s, q[0]); for (let i = 1; i < 4; i++) addPt(s, q[i]); s.cur.closed = true; s.cur.rect = true; return O.roundRect.apply(this, arguments); };
  P.closePath = function () { const s = st(this); if (s.cur) { s.cur.closed = true; addPt(s, s.cur.pts[0]); } return O.closePath.apply(this, arguments); };
  P.save = function () { const s = st(this); s.clip.push(s.clip[s.clip.length - 1]); return O.save.apply(this, arguments); };
  P.restore = function () { const s = st(this); if (s.clip.length > 1) s.clip.pop(); return O.restore.apply(this, arguments); };
  P.clip = function () { const s = st(this); s.clip[s.clip.length - 1] = true; return O.clip.apply(this, arguments); };

  const colStr = (v) => (typeof v === "string" ? v : v && v.constructor ? v.constructor.name.replace("Canvas", "").toLowerCase() : "");
  const shadowOf = (c) => (c.shadowColor && c.shadowColor !== "transparent" && !/rgba\([^)]*,\s*0\)$/.test(c.shadowColor) && (c.shadowBlur > 0 || c.shadowOffsetX || c.shadowOffsetY) ? c.shadowColor : "");
  const cvId = (cv) => { if (!cv.__faId) cv.__faId = cv.id || "canvas" + ++FA.keyN; return cv.__faId; };
  const mInfo = (c) => { const m = c.getTransform(); const sx = Math.hypot(m.a, m.b), sy = Math.hypot(m.c, m.d); const ang = (Math.atan2(m.b, m.a) * 180) / Math.PI;
    const skew = sx && sy ? ((Math.acos(Math.max(-1, Math.min(1, (m.a * m.c + m.b * m.d) / (sx * sy)))) * 180) / Math.PI) - 90 : 0;
    return { sx, sy: (m.a * m.d - m.b * m.c) < 0 ? -sy : sy, ang, skew }; };
  function pathItem(c, kind) {
    const s = st(c); if (!s.subs.length) return;
    const it = { k: kind, cv: cvId(c.canvas), col: colStr(kind === "s" ? c.strokeStyle : c.fillStyle), a: R(c.globalAlpha * 100) / 100, w: kind === "s" ? R(c.lineWidth * Math.sqrt(Math.abs(mInfo(c).sx * mInfo(c).sy))) : 0,
      clip: s.clip[s.clip.length - 1], sh: shadowOf(c), dash: c.getLineDash().length > 0, parts: [] };
    let n = 0;
    for (const sp of s.subs) {
      if (sp.pts.length < 2 && !sp.arcs.length) continue;
      let pts = sp.pts; n += pts.length;
      it.parts.push({ p: pts.slice(), c: sp.closed ? 1 : 0, r: sp.rect ? 1 : 0, arcs: sp.arcs });
      if (it.parts.length >= 400) break;
    }
    it.n = n;
    if (it.parts.length) FA.frame.push(it);
  }
  const wrapDraw = (name, fn) => { P[name] = function () { const cv = this.canvas; const on = attached(cv);
    if (on && FA.mode.noOverlay) return; return fn.apply(this, arguments); }; };
  wrapDraw("stroke", function () { if (attached(this.canvas) && !(arguments[0] && typeof arguments[0] === "object")) pathItem(this, "s"); return O.stroke.apply(this, arguments); });
  wrapDraw("fill", function () { if (attached(this.canvas) && !(arguments[0] && typeof arguments[0] === "object")) pathItem(this, "f"); return O.fill.apply(this, arguments); });
  function textItem(c, kind, s, x, y) {
    const cv = c.canvas; const mt = c.measureText(s); const m = c.getTransform(); const mi = mInfo(c);
    const l = -(mt.actualBoundingBoxLeft || 0), r = mt.actualBoundingBoxRight || mt.width, t = -(mt.actualBoundingBoxAscent || 0), b = mt.actualBoundingBoxDescent || 0;
    const q = [[x + l, y + t], [x + r, y + t], [x + r, y + b], [x + l, y + b]].map(([u, v]) => [m.a * u + m.c * v + m.e, m.b * u + m.d * v + m.f]);
    const px = parseFloat((/(\d+(?:\.\d+)?)px/.exec(c.font) || [0, 0])[1]);
    const fam = (/px\s+(.+)$/.exec(c.font) || [0, ""])[1].split(",")[0].replace(/["']/g, "").trim();
    const capM = c.measureText("H");
    return { k: kind, cv: attached(cv) ? cvId(cv) : "", s: String(s).slice(0, 120), q: q.map((p) => [R(p[0]), R(p[1])]), ang: R(mi.ang * 10) / 10, skew: R(mi.skew * 10) / 10, sx: R(mi.sx * 1000) / 1000, sy: R(mi.sy * 1000) / 1000,
      px: R(px * Math.sqrt(Math.abs(mi.sx * mi.sy))), cap: R((capM.actualBoundingBoxAscent || px * 0.7) * Math.abs(mi.sy)), ff: fam, font: c.font,
      col: colStr(kind === "t" ? c.fillStyle : c.strokeStyle), a: R(c.globalAlpha * 100) / 100, lw: kind === "T" ? R(c.lineWidth * Math.abs(mi.sx)) : 0, sh: shadowOf(c), clip: st(c).clip[st(c).clip.length - 1] };
  }
  P.fillText = function (s, x, y) {
    const cv = this.canvas;
    if (attached(cv)) { if (FA.mode.noOverlay || FA.mode.noText) return; FA.frame.push(textItem(this, "t", s, x, y)); }
    else if (FA.tex.length < 400) FA.tex.push({ cv, it: textItem(this, "t", s, x, y), w: cv.width, h: cv.height });
    return O.fillText.apply(this, arguments);
  };
  P.strokeText = function (s, x, y) {
    const cv = this.canvas;
    if (attached(cv)) { if (FA.mode.noOverlay || FA.mode.noText) return; FA.frame.push(textItem(this, "T", s, x, y)); }
    return O.strokeText.apply(this, arguments);
  };
  P.fillRect = function (x, y, w, h) {
    const cv = this.canvas;
    if (attached(cv)) {
      if (FA.mode.noOverlay) return;
      const q = rectPts(this, x, y, w, h); const mi = mInfo(this);
      FA.frame.push({ k: "r", cv: cvId(cv), q: q.map((p) => [R(p[0]), R(p[1])]), ang: R(mi.ang * 10) / 10, col: colStr(this.fillStyle), a: R(this.globalAlpha * 100) / 100, sh: shadowOf(this), clip: st(this).clip[st(this).clip.length - 1], op: this.globalCompositeOperation });
    }
    return O.fillRect.apply(this, arguments);
  };
  P.strokeRect = function (x, y, w, h) {
    const cv = this.canvas;
    if (attached(cv)) {
      if (FA.mode.noOverlay) return;
      const q = rectPts(this, x, y, w, h);
      FA.frame.push({ k: "s", cv: cvId(cv), col: colStr(this.strokeStyle), a: R(this.globalAlpha * 100) / 100, w: R(this.lineWidth), clip: false, sh: shadowOf(this), dash: this.getLineDash().length > 0, n: 5, parts: [{ p: [...q, q[0]].map((p) => [R(p[0]), R(p[1])]), c: 1, r: 1, arcs: [] }] });
    }
    return O.strokeRect.apply(this, arguments);
  };
  P.drawImage = function (img) {
    const cv = this.canvas;
    if (attached(cv)) {
      if (FA.mode.noOverlay) return;
      const a = arguments; let x, y, w, h;
      if (a.length >= 9) { x = a[5]; y = a[6]; w = a[7]; h = a[8]; } else if (a.length >= 5) { x = a[1]; y = a[2]; w = a[3]; h = a[4]; } else { x = a[1]; y = a[2]; w = img.width || img.videoWidth || 0; h = img.height || img.videoHeight || 0; }
      const q = rectPts(this, x, y, w, h); const mi = mInfo(this);
      const src = img && img.tagName === "IMG" ? (img.currentSrc || img.src || "").split("/").pop().slice(0, 60) : img && img.tagName ? img.tagName.toLowerCase() : "bitmap";
      FA.frame.push({ k: "i", cv: cvId(cv), q: q.map((p) => [R(p[0]), R(p[1])]), ang: R(mi.ang * 10) / 10, sx: R(mi.sx * 1000) / 1000, sy: R(mi.sy * 1000) / 1000, a: R(this.globalAlpha * 100) / 100, sh: shadowOf(this), src, op: this.globalCompositeOperation });
    }
    return O.drawImage.apply(this, arguments);
  };

  // ------------------------------------------------------------------ DOM helpers
  const SKIP = new Set(["SCRIPT", "STYLE", "TEMPLATE", "TITLE", "HEAD", "META", "LINK", "NOSCRIPT", "AUDIO", "SOURCE", "DEFS", "defs", "clipPath", "mask", "marker", "symbol", "pattern", "linearGradient", "radialGradient", "filter", "style", "script", "title", "desc", "metadata"]);
  const GEOM = new Set(["path", "line", "polyline", "polygon", "circle", "ellipse", "rect"]);
  const W = () => window.innerWidth, H = () => window.innerHeight;
  function key(el) { if (el.__faK) return el.__faK; el.__faK = ++FA.keyN; FA.names[el.__faK] = nameOf(el); return el.__faK; }
  function nameOf(el) {
    const own = el.id ? "#" + el.id : el.tagName.toLowerCase() + (el.classList && el.classList.length ? "." + [...el.classList].slice(0, 2).join(".") : "");
    let p = el.parentElement, anc = "";
    while (p) { if (p.id) { anc = "#" + p.id; break; } p = p.parentElement; }
    const comp = el.closest ? el.closest("[data-composition-id]") : null;
    const cid = comp ? comp.getAttribute("data-composition-id") : "";
    return (cid && !anc.includes(cid) ? "[" + cid + "] " : "") + (anc && !el.id ? anc + " > " : "") + own;
  }
  const parseCol = (s) => { const m = /rgba?\(([^)]+)\)/.exec(s || ""); if (!m) return null; const v = m[1].split(/[ ,/]+/).filter(Boolean).map(parseFloat); return [v[0], v[1], v[2], v.length > 3 ? v[3] : 1]; };
  let inkC = null; const inkCtx = () => inkC || (inkC = document.createElement("canvas").getContext("2d"));
  const capCache = {};
  const capRatio = (fontStr, fam) => {
    if (capCache[fam] !== undefined) return capCache[fam];
    const c = document.createElement("canvas").getContext("2d"); c.font = fontStr.replace(/\d+(\.\d+)?px/, "100px");
    const v = (c.measureText("H").actualBoundingBoxAscent || 70) / 100; capCache[fam] = v; return v;
  };
  const GENERIC = /^(serif|sans-serif|monospace|cursive|fantasy|system-ui|ui-sans-serif|ui-serif|-apple-system|blinkmacsystemfont|arial|helvetica|helvetica neue|times|times new roman|segoe ui|verdana|tahoma|dejavu sans|liberation sans|liberation serif)$/i;
  const fontState = {};
  function fontStatus(fam) {
    if (fontState[fam]) return fontState[fam];
    let r = "system";
    if (GENERIC.test(fam)) r = "default";
    else { let found = false, ok = false; document.fonts.forEach((f) => { if (f.family.replace(/["']/g, "") === fam) { found = true; if (f.status === "loaded") ok = true; } }); r = found ? (ok ? "loaded" : "failed") : "system"; }
    fontState[fam] = r; return r;
  }

  // per-frame memo of cumulative transforms / clips
  let memo = new Map();
  function chain(el) {
    if (!el || el.nodeType !== 1 || el === document.documentElement) return { m: new DOMMatrix(), clip: null, csig: "", persp: false };
    let v = memo.get(el); if (v) return v;
    const par = chain(el.parentElement);
    const cs = getComputedStyle(el);
    let m = par.m;
    if (cs.transform && cs.transform !== "none" && !(el instanceof SVGElement && !(el instanceof SVGSVGElement))) { try { m = par.m.multiply(new DOMMatrix(cs.transform)); } catch (e) {} }
    let clip = par.clip, csig = par.csig;
    if ((cs.overflow !== "visible" || cs.overflowX !== "visible") && !(el instanceof SVGElement) && el !== document.body) {
      const r = el.getBoundingClientRect(); const c2 = [r.left, r.top, r.right, r.bottom];
      clip = clip ? [Math.max(clip[0], c2[0]), Math.max(clip[1], c2[1]), Math.min(clip[2], c2[2]), Math.min(clip[3], c2[3])] : c2;
    }
    if (cs.clipPath && cs.clipPath !== "none") csig += "|" + cs.clipPath;
    if (cs.clipPath && /^inset\(/.test(cs.clipPath) && !(el instanceof SVGElement)) {   // a mask wipe / type-on: what shows
      const r = el.getBoundingClientRect();
      const q = cs.clipPath.slice(6, -1).split(/\s+round\s+/)[0].trim().split(/\s+/);
      const v = q.length === 1 ? [q[0], q[0], q[0], q[0]] : q.length === 2 ? [q[0], q[1], q[0], q[1]] : q.length === 3 ? [q[0], q[1], q[2], q[1]] : q;
      const px = (x, L) => (String(x).endsWith("%") ? (parseFloat(x) / 100) * L : parseFloat(x) || 0);
      const c2 = [r.left + px(v[3], r.width), r.top + px(v[0], r.height), r.right - px(v[1], r.width), r.bottom - px(v[2], r.height)];
      clip = clip ? [Math.max(clip[0], c2[0]), Math.max(clip[1], c2[1]), Math.min(clip[2], c2[2]), Math.min(clip[3], c2[3])] : c2;
    }
    if ((cs.maskImage && cs.maskImage !== "none") || (cs.webkitMaskImage && cs.webkitMaskImage !== "none")) csig += "|m" + (cs.maskImage || cs.webkitMaskImage).length + (cs.maskPosition || "") + (cs.maskSize || "") + (cs.webkitMaskPosition || "");
    if (clip) csig += "|" + clip.map(R0).join(",");
    v = { m, clip, csig, persp: par.persp || cs.perspective !== "none" || cs.transformStyle === "preserve-3d", cs, shadow: par.shadow || /drop-shadow/.test(cs.filter || "") };
    memo.set(el, v); return v;
  }
  function mAnalyse(m) {
    const xv = [m.m11, m.m12, m.m13], yv = [m.m21, m.m22, m.m23];
    const lx = Math.hypot(...xv), ly = Math.hypot(...yv);
    const sx = Math.hypot(xv[0], xv[1]), sy = Math.hypot(yv[0], yv[1]);
    const ang = (Math.atan2(xv[1], xv[0]) * 180) / Math.PI;
    const cosk = sx && sy ? (xv[0] * yv[0] + xv[1] * yv[1]) / (sx * sy) : 0;
    const skew = ((Math.acos(Math.max(-1, Math.min(1, cosk))) * 180) / Math.PI) - 90;
    const tilt = Math.max(lx ? (Math.asin(Math.min(1, Math.abs(xv[2]) / lx)) * 180) / Math.PI : 0, ly ? (Math.asin(Math.min(1, Math.abs(yv[2]) / ly)) * 180) / Math.PI : 0);
    const persp = Math.abs(m.m14) > 1e-5 || Math.abs(m.m24) > 1e-5;
    return { ang: R(ang * 10) / 10, skew: R(skew * 10) / 10, tilt: R(tilt * 10) / 10, persp: persp ? 1 : 0, sx: R(sx * 1000) / 1000, sy: R(sy * 1000) / 1000 };
  }
  const svgAnalyse = (ctm) => mAnalyse(new DOMMatrix([ctm.a, ctm.b, ctm.c, ctm.d, ctm.e, ctm.f]));
  const inter = (a, b) => [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
  const area = (b) => Math.max(0, b[2] - b[0]) * Math.max(0, b[3] - b[1]);
  function blockOf(el) {
    let e = el;
    while (e && e !== document.body) {
      if (e instanceof SVGElement) { if (e.tagName === "text") return e; e = e.parentElement; continue; }
      const d = getComputedStyle(e).display; if (d !== "inline" && d !== "contents") return e;
      e = e.parentElement;
    }
    return el;
  }
  // geometry samples of an SVG shape (local user units), cached by its geometry + dash state
  const geomCache = new WeakMap();
  function dashIntervals(L, cs, el) {
    const da = cs.strokeDasharray; if (!da || da === "none") return [[0, L]];
    let arr = da.split(/[ ,]+/).map(parseFloat).filter((x) => !isNaN(x)); if (!arr.length || arr.every((x) => x === 0)) return [[0, L]];
    if (arr.length % 2) arr = arr.concat(arr);
    const pl = parseFloat(el.getAttribute("pathLength") || "0"); const k = pl > 0 ? L / pl : 1;
    arr = arr.map((x) => x * k); const off = (parseFloat(cs.strokeDashoffset) || 0) * k;
    const per = arr.reduce((a, b) => a + b, 0); if (per <= 0) return [[0, L]];
    const out = []; let pos = -off; pos = pos - Math.ceil((pos + per) / per) * per; let i = 0, guard = 0;
    while (pos < L && guard++ < 4000) { const len = arr[i % arr.length]; if (i % 2 === 0) { const a = Math.max(0, pos), b = Math.min(L, pos + len); if (b > a) out.push([a, b]); } pos += len; i++; }
    return out;
  }
  function geom(el, cs) {
    const sig = (el.getAttribute("d") || "") + "|" + ["x1", "y1", "x2", "y2", "points", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height"].map((a) => el.getAttribute(a) || "").join(",") + "|" + cs.strokeDasharray + "|" + cs.strokeDashoffset;
    const c = geomCache.get(el); if (c && c.sig === sig) return c;
    let L = 0; try { L = el.getTotalLength(); } catch (e) { L = 0; }
    const N = 40, all = [], vis = [];
    const iv = L > 0 ? dashIntervals(L, cs, el) : [];
    const drawn = L > 0 ? iv.reduce((a, b) => a + b[1] - b[0], 0) / L : 0;
    if (L > 0) {
      for (let i = 0; i <= N; i++) { const p = el.getPointAtLength((L * i) / N); all.push([p.x, p.y]); }
      for (const [a, b] of iv.slice(0, 30)) { const n = Math.max(2, Math.round((N * (b - a)) / L)); for (let i = 0; i <= n; i++) { const p = el.getPointAtLength(a + ((b - a) * i) / n); vis.push([p.x, p.y]); } vis.push(null); }
    }
    const dense = [];
    if (L > 0) { const nd = Math.max(40, Math.min(400, Math.round(L / 6))); for (const [a, b] of iv.slice(0, 60)) { const n = Math.max(2, Math.round((nd * (b - a)) / L)); for (let i = 0; i <= n; i++) { const p = el.getPointAtLength(a + ((b - a) * i) / n); dense.push([p.x, p.y]); } dense.push(null); } }
    const v = { sig, L, all, vis, drawn, dense, first: iv.length ? iv[0][0] / (L || 1) : 0 };
    geomCache.set(el, v); return v;
  }
  const mapPts = (ctm, pts) => pts.map((p) => (p ? [R(ctm.a * p[0] + ctm.c * p[1] + ctm.e), R(ctm.b * p[0] + ctm.d * p[1] + ctm.f)] : null));
  function roleOf(el) {
    let e = el;
    for (let i = 0; i < 4 && e; i++, e = e.parentElement) {
      const r = e.getAttribute && e.getAttribute("data-role"); if (r) return r;
      const t = e.getAttribute && e.getAttribute("data-target"); if (t) return "arrow";
    }
    const s = ((el.id || "") + " " + (el.getAttribute("class") || "") + " " + ((el.parentElement && (el.parentElement.id + " " + (el.parentElement.getAttribute("class") || ""))) || "")).toLowerCase();
    if (/arrow|(^|[-_ ])arr([-_ ]|$)|leader|connector|pointer|(^|[-_ ])str([-_ ]|$)|string/.test(s)) return /(^|[-_])h($|[-_ ])|head/.test(s) ? "arrowhead" : "arrow";
    return "";
  }
  const attrUp = (el, a) => { let e = el; for (let i = 0; i < 4 && e; i++, e = e.parentElement) { const v = e.getAttribute && e.getAttribute(a); if (v) return v; } return ""; };
  function boxOfSel(sel, from) {
    try { const t = (from.closest("[data-composition-id]") || document).querySelector(sel) || document.querySelector(sel); if (!t) return null; const r = t.getBoundingClientRect(); return { k: key(t), b: [R0(r.left), R0(r.top), R0(r.right), R0(r.bottom)] }; } catch (e) { return null; }
  }

  // ------------------------------------------------------------------ one frame
  FA.collect = function () {
    memo = new Map();
    const out = { text: [], strokes: [], media: [], boxes: [], bars: [], rings: [], ov: [], cv: FA.frame, names: {} };
    const fw = W(), fh = H(), FR = [0, 0, fw, fh];
    const stack = [[document.body, 1, true]];
    const texts = [];
    const domLines = [];
    const textEl = new Map();
    while (stack.length) {
      const [el, pop, pvis] = stack.pop();
      if (SKIP.has(el.tagName) || el.hasAttribute("data-finish-ignore")) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "none") continue;
      const op = pop * (parseFloat(cs.opacity) || 0);
      if (op < 0.004) continue;
      const vis = cs.visibility !== "hidden" && cs.visibility !== "collapse";
      const isSvg = el instanceof SVGElement;
      const tag = isSvg ? el.tagName : el.tagName.toUpperCase();
      // text-bearing?
      let tn = null;
      if (vis && tag !== "IMG" && tag !== "VIDEO" && tag !== "CANVAS") {
        for (const c of el.childNodes) if (c.nodeType === 3 && c.nodeValue.trim()) { tn = tn || []; tn.push(c); }
      }
      if (tn) texts.push([el, op, tn, cs]);
      // SVG geometry with a stroke
      if (isSvg && GEOM.has(tag) && vis) {
        const sw = parseFloat(cs.strokeWidth) || 0; const scol = parseCol(cs.stroke);
        const sop = op * (parseFloat(cs.strokeOpacity) || 0) * (scol ? scol[3] : 0);
        const fcol = parseCol(cs.fill); const fop = op * (parseFloat(cs.fillOpacity) || 0) * (fcol ? fcol[3] : cs.fill && cs.fill.startsWith("url") ? 1 : 0);
        const ctm = el.getScreenCTM();
        if (ctm && cs.stroke !== "none" && sw > 0 && sop > 0.02) {
          const g = geom(el, cs); const an = svgAnalyse(ctm); const k = Math.sqrt(Math.abs(ctm.a * ctm.d - ctm.b * ctm.c));
          const r = el.getBoundingClientRect();
          const rec = { k: key(el), tag, b: [R0(r.left), R0(r.top), R0(r.right), R0(r.bottom)], op: R(sop * 100) / 100, w: R(sw * k), col: cs.stroke, fill: fop > 0.1 ? 1 : 0,
            L: R(g.L * k), df: R(g.drawn * 1000) / 1000, d0: R(g.first * 1000) / 1000, all: mapPts(ctm, g.all), vis: mapPts(ctm, g.vis), me: cs.markerEnd !== "none" || cs.markerStart !== "none" || !!el.getAttribute("marker-end") ? 1 : 0,
            role: roleOf(el), tgt: attrUp(el, "data-target"), from: attrUp(el, "data-from"), ang: an.ang };
          if (rec.tgt) { const tb = boxOfSel(rec.tgt, el); if (tb) rec.tb = tb.b; else rec.tb = null; }
          if (rec.from) { const fb = boxOfSel(rec.from, el); rec.fb = fb ? fb.b : null; }
          if (tag === "circle" || tag === "ellipse") { const rx = parseFloat(el.getAttribute("rx") || el.getAttribute("r") || 0), ry = parseFloat(el.getAttribute("ry") || el.getAttribute("r") || 0); rec.circ = [R(rx * k), R(ry * k)]; }
          if (tag === "rect") rec.rect = 1;
          if (tag === "polygon" || (tag === "path" && /z\s*$/i.test(el.getAttribute("d") || ""))) rec.closed = 1;
          rec.clip = chain(el).csig.length;
          out.strokes.push(rec);
          if (g.L * k >= 80 && rec.role !== "arrow" && rec.role !== "arrowhead") domLines.push([rec.k, mapPts(ctm, g.dense), sop]);
        } else if (ctm && (tag === "circle" || tag === "ellipse") && fop > 0.1) {
          // filled discs are fine (dots, pins) - nothing to record
        }
      }
      // media
      if (!isSvg || tag === "svg") {
        const isMedia = tag === "IMG" || tag === "VIDEO" || tag === "CANVAS" || (tag === "svg" && !(el.parentElement instanceof SVGElement));
        const bgi = cs.backgroundImage && cs.backgroundImage !== "none" ? (/url\(/.test(cs.backgroundImage) ? "url" : "grad") : "";
        const bgc = parseCol(cs.backgroundColor);
        if (isMedia || bgi || (bgc && bgc[3] > 0.05) || (parseFloat(cs.borderTopWidth) >= 1.5 && parseFloat(cs.borderTopLeftRadius) > 0)) {
          const r = el.getBoundingClientRect(); const b = [R0(r.left), R0(r.top), R0(r.right), R0(r.bottom)];
          const ch = chain(el);
          let vbx = inter(b, FR); if (ch.clip) vbx = inter(vbx, ch.clip);       // a clip-path reveal shows part of it
          const ar = area(b), va = ar > 0 ? area(vbx) / ar : 0;
          if (va > 0 && vis && ar > 16) {
            const an = mAnalyse(ch.m);
            const shadow = ch.shadow || (cs.boxShadow && cs.boxShadow !== "none") ? 1 : 0;
            const ff = area(inter(b, FR)) >= 0.85 * fw * fh ? 1 : 0;
            const base = { k: key(el), b, op: R(op * 100) / 100, va: R(va * 100) / 100, ang: an.ang, skew: an.skew, tilt: an.tilt, sx: an.sx, sy: an.sy, sh: shadow, ff, clip: ch.csig.length, role: attrUp(el, "data-role") };
            if (isMedia) {
              const raw = tag === "IMG" ? el.currentSrc || el.src || "" : tag === "VIDEO" ? el.currentSrc || el.getAttribute("src") || "" : "";
              const dm = /^data:([^;,]+)/.exec(raw);
              const src = dm ? "inline." + dm[1].split("/").pop().replace("svg+xml", "svg").replace("jpeg", "jpg") : raw.split("/").pop().split("?")[0].slice(0, 60);
              out.media.push(Object.assign(base, { tag: tag.toLowerCase(), src }));
            } else {
              const w = b[2] - b[0], h = b[3] - b[1];
              const rad = parseFloat(cs.borderTopLeftRadius) || 0, bw = parseFloat(cs.borderTopWidth) || 0;
              const bcol = parseCol(cs.borderTopColor);
              if (Math.min(w, h) <= 14 && Math.max(w, h) >= 24 && (bgc && bgc[3] > 0.3 || bgi)) out.bars.push(Object.assign(base, { col: cs.backgroundColor }));
              else if (rad >= 0.35 * Math.min(w, h) && bw >= 1.5 && bcol && bcol[3] > 0.3 && (!bgc || bgc[3] < 0.15) && !bgi && Math.min(w, h) >= 24) out.rings.push(Object.assign(base, { bw }));
              else if (w >= 40 && h >= 18 && !ff) out.boxes.push(Object.assign(base, { bg: cs.backgroundColor, bgi, rad: R0(rad), bd: bw >= 1 && bcol && bcol[3] > 0.3 ? 1 : 0, cp: cs.clipPath && cs.clipPath !== "none" ? 1 : 0, sh2: cs.boxShadow !== "none" ? 1 : 0 }));
            }
          }
        }
      }
      // children (reverse so the DOM order is kept)
      const kids = el.children; for (let i = kids.length - 1; i >= 0; i--) stack.push([kids[i], op, vis]);
    }
    // ---- text records
    for (const [el, op, tn, cs] of texts) {
      let bx = null, lines = new Set(), txt = "";
      for (const n of tn) {
        const rg = document.createRange(); rg.selectNodeContents(n);
        for (const r of rg.getClientRects()) { if (r.width < 0.5 || r.height < 0.5) continue; bx = bx ? [Math.min(bx[0], r.left), Math.min(bx[1], r.top), Math.max(bx[2], r.right), Math.max(bx[3], r.bottom)] : [r.left, r.top, r.right, r.bottom]; lines.add(Math.round(r.top / 4)); }
        txt += n.nodeValue;
      }
      if (!bx) continue;
      txt = txt.replace(/\s+/g, " ").trim(); if (!txt) continue;
      const isSvg = el instanceof SVGElement;
      let an, sc;
      if (isSvg) { const ctm = el.getScreenCTM(); an = ctm ? svgAnalyse(ctm) : { ang: 0, skew: 0, tilt: 0, sx: 1, sy: 1 }; }
      else an = mAnalyse(chain(el).m);
      sc = Math.sqrt(Math.abs(an.sx * an.sy)) || 1;
      const ch = chain(el);
      const b = bx.map(R0); const ar = area(b);
      let vb = inter(b, FR); if (ch.clip) vb = inter(vb, ch.clip);
      const va = ar > 0 ? area(vb) / ar : 0;
      const fs = parseFloat(cs.fontSize) || 16;
      const fam = (cs.fontFamily || "").split(",")[0].replace(/["']/g, "").trim();
      const fontStr = `${cs.fontStyle} ${cs.fontWeight} ${fs}px ${cs.fontFamily}`;
      const bgclip = /text/.test(cs.backgroundClip || "") || /text/.test(cs.webkitBackgroundClip || "");
      const blk = blockOf(el);
      // ink box: the Range box is the font's content area; trim it to the glyphs (ascent / descent actually used)
      let ib = b;
      try {
        const mc = inkCtx(); mc.font = fontStr; const mt = mc.measureText(txt.slice(0, 200));
        const fa = mt.fontBoundingBoxAscent, fd = mt.fontBoundingBoxDescent, aa = mt.actualBoundingBoxAscent, ad = mt.actualBoundingBoxDescent;
        if (fa > 0 && aa >= 0) { const top = b[1] + Math.max(0, fa - aa) * sc, bot = b[3] - Math.max(0, fd - ad) * sc; if (bot > top + 2) ib = [b[0], R0(top), b[2], R0(bot)]; }
      } catch (e) {}
      const rec = { k: key(el), blk: key(blk), tx: txt.slice(0, 120), b, ib, va: R(va * 100) / 100, op: R(op * 100) / 100, fs: R(fs * sc), cap: R(fs * sc * capRatio(fontStr, fam + cs.fontWeight)),
        ff: fam, fst: fontStatus(fam), fw: cs.fontWeight, col: cs.color, tsh: cs.textShadow !== "none" ? cs.textShadow.slice(0, 160) : "", tsw: R(parseFloat(cs.webkitTextStrokeWidth) || 0), tsc: cs.webkitTextStrokeColor,
        bgclip: bgclip ? 1 : 0, fsh: ch.shadow ? 1 : 0, filt: (cs.filter || "none").slice(0, 160), ang: an.ang, skew: an.skew, tilt: an.tilt, sx: an.sx, sy: an.sy, clip: ch.csig.length + (ch.csig ? ch.csig.charCodeAt(ch.csig.length - 1) : 0) + (ch.clip ? R0(ch.clip[0] + ch.clip[1] * 3 + ch.clip[2] * 7 + ch.clip[3] * 11) : 0),
        nl: lines.size, role: attrUp(el, "data-role"), svg: isSvg ? 1 : 0, persp: ch.persp ? 1 : 0 };
      if (blk !== el) rec.btx = (blk.textContent || "").replace(/\s+/g, " ").trim().slice(0, 200);
      out.text.push(rec); textEl.set(rec.k, el);
    }
    // ---- visible text-on-text overlaps (paint order)
    const T = out.text.filter((t) => t.op > 0.05 && t.va > 0.2);
    if (T.length > 1 && T.length < 120) {
      const els = new Map(); for (const [el] of texts) els.set(el.__faK, el);
      for (let i = 0; i < T.length; i++) for (let j = i + 1; j < T.length; j++) {
        const a = T[i], b = T[j]; if (a.blk === b.blk) continue;
        const I = inter(a.ib, b.ib), ia = area(I); if (ia <= 0) continue;
        const frac = ia / Math.min(area(a.ib), area(b.ib)); if (frac < 0.08) continue;
        const ea = els.get(a.k), eb = els.get(b.k); if (!ea || !eb || ea.contains(eb) || eb.contains(ea)) continue;
        // sample 5 points of the overlap; count those where both texts are visible (nothing opaque between them)
        let seen = 0, n = 0;
        for (const [u, v] of [[0.5, 0.5], [0.25, 0.25], [0.75, 0.25], [0.25, 0.75], [0.75, 0.75]]) {
          const x = I[0] + (I[2] - I[0]) * u, y = I[1] + (I[3] - I[1]) * v; if (x < 0 || y < 0 || x >= fw || y >= fh) continue; n++;
          const list = document.elementsFromPoint(x, y);
          const idx = (e) => list.findIndex((z) => z === e || e.contains(z) && z.__faK === undefined);
          let ia2 = list.indexOf(ea), ib2 = list.indexOf(eb);
          if (ia2 < 0) ia2 = idx(ea); if (ib2 < 0) ib2 = idx(eb);
          if (ia2 < 0 || ib2 < 0) continue;
          const lo = Math.max(ia2, ib2), lowEl = lo === ia2 ? ea : eb, hiEl = lo === ia2 ? eb : ea;
          let occl = false;
          for (let q = 0; q < lo; q++) {
            const z = list[q];
            if (z === hiEl || hiEl.contains(z) || z.contains(lowEl)) continue;   // the upper text itself, or the lower text's own ancestors
            const zs = getComputedStyle(z); const bc = parseCol(zs.backgroundColor);
            if ((bc && bc[3] > 0.85) || z.tagName === "IMG" || z.tagName === "VIDEO" || z.tagName === "CANVAS" || (zs.backgroundImage && zs.backgroundImage !== "none" && !/text/.test(zs.backgroundClip || zs.webkitBackgroundClip || ""))) { occl = true; break; }
          }
          if (!occl) seen++;
        }
        if (seen > 0) out.ov.push([a.k, b.k, R(frac * 100) / 100, seen, n]);
      }
    }
    // ---- lines that run through text (map lines through place names), computed here on the full geometry
    const hit = (p, q, b) => {   // does segment p-q touch box b (Liang-Barsky)
      let t0 = 0, t1 = 1; const dx = q[0] - p[0], dy = q[1] - p[1];
      for (const [pp, qq] of [[-dx, p[0] - b[0]], [dx, b[2] - p[0]], [-dy, p[1] - b[1]], [dy, b[3] - p[1]]]) {
        if (pp === 0) { if (qq < 0) return false; } else { const r = qq / pp; if (pp < 0) { if (r > t1) return false; if (r > t0) t0 = r; } else { if (r < t0) return false; if (r < t1) t1 = r; } }
      }
      return true;
    };
    const shrink = (b, f) => { const w = b[2] - b[0], h = b[3] - b[1]; return [b[0] + w * f, b[1] + h * f, b[2] - w * f, b[3] - h * f]; };
    const hitPts = (polys, b) => { const o = []; for (const pts of polys) for (let i = 1; i < pts.length; i++) { const p = pts[i - 1], q = pts[i]; if (p && q && hit(p, q, b)) o.push([(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]); } return o; };
    const countHits = (polys, b) => hitPts(polys, b).length;
    const lineEls = new Map(); document.querySelectorAll("path,line,polyline,polygon").forEach((e) => { if (e.__faK) lineEls.set(e.__faK, e); });
    const opaque = (z) => { if (z.tagName === "IMG" || z.tagName === "VIDEO" || z.tagName === "CANVAS") return true; const zs = getComputedStyle(z); const bc = parseCol(zs.backgroundColor);
      return (bc && bc[3] > 0.85) || (zs.backgroundImage && zs.backgroundImage !== "none" && !/text/.test(zs.backgroundClip || zs.webkitBackgroundClip || "")); };
    const lineVisibleAt = (el, x, y) => {   // is the line painted on top at (x, y)? (nothing opaque above it)
      if (x < 0 || y < 0 || x >= fw || y >= fh) return false;
      const list = document.elementsFromPoint(x, y); const i = list.indexOf(el);
      if (i < 0) { for (const z of list) { if (z.contains(el)) return true; if (opaque(z)) return false; } return true; }
      for (let q = 0; q < i; q++) { const z = list[q]; if (z.contains(el) || z instanceof SVGElement) continue; if (opaque(z)) return false; }
      return true;
    };
    const textCovered = (t) => {   // something opaque (a layer fading in over a card) sits on top of the text at its centre
      const el = textEl.get(t.k); if (!el) return false;
      const x = (t.b[0] + t.b[2]) / 2, y = (t.b[1] + t.b[3]) / 2; if (x < 0 || y < 0 || x >= fw || y >= fh) return false;
      for (const z of document.elementsFromPoint(x, y)) { if (z === el || el.contains(z) || z.contains(el)) return false; if (z instanceof SVGElement) continue; if (opaque(z)) return true; }
      return false;
    };
    out.lx = [];
    for (const t of out.text) {
      if (t.op < 0.3 || t.va < 0.5 || textCovered(t)) continue; const b = shrink(t.b, 0.12);
      for (const [k, pts, sop] of domLines) { const segs = []; let cur = []; for (const p of pts) { if (!p) { if (cur.length > 1) segs.push(cur); cur = []; } else cur.push(p); } if (cur.length > 1) segs.push(cur);
        const hp = hitPts(segs, b); if (!hp.length) continue;
        const el = lineEls.get(k); const vis = el ? hp.slice(0, 6).filter(([x, y]) => lineVisibleAt(el, x, y)).length : hp.length;
        if (vis && sop >= 0.5) out.lx.push(["d", t.k, k, vis]); }
    }
    const cvT = [], cvS = [];
    FA.frame.forEach((it, i) => { if (it.k === "t" && it.a > 0.3) cvT.push([i, it]); if (it.k === "s" && it.a > 0.2) cvS.push([i, it]); });
    for (const [ti, t] of cvT) {
      const xs = t.q.map((p) => p[0]), ys = t.q.map((p) => p[1]); const b = shrink([Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)], 0.12);
      for (const [si, s2] of cvS) {
        const polys = s2.parts.filter((p) => !p.r).map((p) => p.p); if (!polys.length) continue;
        let len = 0; for (const pp of polys) for (let i = 1; i < pp.length; i++) len += Math.hypot(pp[i][0] - pp[i - 1][0], pp[i][1] - pp[i - 1][1]);
        if (len < 80) continue;
        const n = countHits(polys, b); if (!n) continue;
        let hidden = false;   // a line drawn before an opaque plate that covers the text is hidden by it
        if (si < ti) { const cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2;
          for (let j = si + 1; j < ti && !hidden; j++) { const o = FA.frame[j]; if (!o || o.a < 0.7 || o.op === "multiply") continue;
            if ((o.k === "r" || o.k === "i") && o.q) { const xs = o.q.map((p) => p[0]), ys = o.q.map((p) => p[1]); if (Math.min(...xs) <= cx && cx <= Math.max(...xs) && Math.min(...ys) <= cy && cy <= Math.max(...ys)) hidden = true; }
            if (o.k === "f" && o.parts) for (const sp of o.parts) { if (sp.p.length < 3) continue; const xs = sp.p.map((p) => p[0]), ys = sp.p.map((p) => p[1]); if (Math.min(...xs) <= b[0] && b[2] <= Math.max(...xs) && Math.min(...ys) <= b[1] && b[3] <= Math.max(...ys) && sp.p.length < 40) hidden = true; } } }
        if (!hidden) out.lx.push(["c", ti, si, n]);
      }
    }
    // ---- downsample canvas geometry for the record
    for (const it of FA.frame) if (it.parts) {
      it.np = it.parts.length;
      it.parts = it.parts.slice(0, 16).map((sp) => { let pts = sp.p; if (pts.length > 48) { const k = (pts.length - 1) / 47; const q = []; for (let i = 0; i < 48; i++) q.push(pts[Math.round(i * k)]); pts = q; } return { p: pts.map((p) => [R(p[0]), R(p[1])]), c: sp.c, r: sp.r, arcs: sp.arcs.slice(0, 4) }; });
    }
    // ---- names of new keys
    for (const k of Object.keys(FA.names)) if (!FA.sent.has(k)) { out.names[k] = FA.names[k]; FA.sent.add(k); }
    FA.frame = [];
    return JSON.stringify(out);
  };
  FA.reset = function () { FA.frame = []; };
  FA.fonts = function () { const o = []; document.fonts.forEach((f) => o.push([f.family.replace(/["']/g, ""), f.weight, f.status])); return JSON.stringify(o); };
  FA.textures = function () {
    return JSON.stringify(FA.tex.filter((t) => FA.texCanvases.has(t.cv)).map((t) => Object.assign({}, t.it, { cw: t.w, ch: t.h })).slice(0, 200));
  };
  let styleEl = null;
  FA.setMode = function (m) {
    Object.assign(FA.mode, m);
    if (!styleEl) { styleEl = document.createElement("style"); styleEl.setAttribute("data-finish-ignore", ""); document.head.appendChild(styleEl); }
    let css = "* { pointer-events: auto !important; }\n";
    if (FA.mode.noText) {
      css += "body *:not(svg):not(path):not(line):not(polyline):not(polygon):not(rect):not(circle):not(ellipse) { color: transparent !important; -webkit-text-fill-color: transparent !important; -webkit-text-stroke-width: 0 !important; text-shadow: none !important; }\n";
      css += "svg text, svg tspan { fill: transparent !important; stroke: transparent !important; }\n";
      css += ".__fa_bgclip { background: none !important; }\n";
      document.querySelectorAll("body *").forEach((e) => { const cs = getComputedStyle(e); if (/text/.test(cs.backgroundClip || "") || /text/.test(cs.webkitBackgroundClip || "")) e.classList.add("__fa_bgclip"); });
    }
    if (FA.mode.noOverlay) css += "body *:not(canvas):not(video) { visibility: hidden !important; } canvas, video { visibility: visible !important; }\n";
    styleEl.textContent = css;
    FA.frame = [];
  };
  document.addEventListener("DOMContentLoaded", () => FA.setMode({}));
})();
