// runs inside the shot page (shot_probe.mjs): window.__probeShot(id, step) -> the measured geometry of one shot.
// All boxes are [x0, y0, x1, y1] px. "flat" boxes are measured with the shared parents' transforms switched off, so
// two things on the same tilted card are compared in the card's own plane.
(() => {
  const W = 1920, H = 1080;
  const r1 = (v) => Math.round(v * 10) / 10;
  const R = (r) => [r1(r.left ?? r[0]), r1(r.top ?? r[1]), r1(r.right ?? r[2]), r1(r.bottom ?? r[3])];
  const area = (b) => Math.max(0, b[2] - b[0]) * Math.max(0, b[3] - b[1]);
  const inter = (a, b) => [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
  const alphaOf = (c) => { const m = /rgba?\(([^)]+)\)/.exec(c || ""); if (!m) return c && c !== "transparent" && c !== "none" ? 1 : 0; const p = m[1].split(/[ ,/]+/).filter(Boolean); return p.length > 3 ? parseFloat(p[3]) : 1; };
  const cv = document.createElement("canvas").getContext("2d");

  window.__probeShot = async (id, step) => {
    const root = document.getElementById(id + "-canvas") || document.querySelector("[data-composition-id]");
    try { await document.fonts.ready; } catch {}
    // Only what has not arrived yet, and not for ever: in a tab behind another one Chrome may never answer decode(), also for a picture that is there (two minutes a page on a Mac). Sizes need no decoding
    await Promise.all(Array.from(document.images).filter((i) => !i.complete).map((i) => Promise.race([new Promise((ok) => { i.addEventListener("load", ok); i.addEventListener("error", ok); }), new Promise((ok) => setTimeout(ok, 10000))])));
    const tl = (window.__timelines || {})[id] || Object.values(window.__timelines || {})[0];
    const fps = 30, dur = +root.dataset.duration || (tl && tl.duration()) || 0, out = { id, dur, w: W, h: H };
    if (!tl) return { id, error: "no timeline registered" };
    const seek = (t) => tl.time(Math.max(0, Math.min(t, dur - 1e-4)));
    seek(0);
    const T0 = performance.now();

    const CS = new Map(), cs = (e) => { let c = CS.get(e); if (!c) CS.set(e, c = getComputedStyle(e)); return c; };
    const up = (e) => { const o = []; for (let p = e; p && p !== root.parentElement; p = p.parentElement) o.push(p); return o; };
    let memo = new Map();
    const op = (e) => {
      if (!e || e === root.parentElement) return 1;
      if (memo.has(e)) return memo.get(e);
      const c = cs(e); let v = c.display === "none" ? 0 : op(e.parentElement) * parseFloat(c.opacity || 1);
      if (v > 0 && c.clipPath.startsWith("inset(")) {                  // a wipe that has not opened yet hides it
        const m = c.clipPath.slice(6, -1).split(" round ")[0].trim().split(/\s+/), q = [m[0], m[1] ?? m[0], m[2] ?? m[0], m[3] ?? m[1] ?? m[0]].map((x) => (x.endsWith("%") ? parseFloat(x) / 100 : 0));
        if (q[0] + q[2] > .9 || q[1] + q[3] > .9) v = 0;
      }
      memo.set(e, v); return v;
    };
    const shown = (e) => (cs(e).visibility === "hidden" ? 0 : op(e));
    const shownText = (x) => { const n = x.nodes.filter((k) => k.parentElement); if (!n.length) return 0; const k = n.length > 8 ? [0, .15, .3, .45, .6, .75, .9, 1].map((f) => n[Math.round(f * (n.length - 1))]) : n; return k.reduce((a, b) => a + shown(b.parentElement), 0) / k.length; };
    const blurOf = (e) => { let b = 0; for (let p = e; p && p !== root.parentElement; p = p.parentElement) { const m = /blur\(\s*(\d*\.?\d+)/.exec(cs(p).filter); if (m) b = Math.max(b, +m[1]); } return b; };
    const name = (e) => { for (let p = e; p && p !== root; p = p.parentElement) if (p.dataset && p.dataset.part) return p.dataset.part; return e.tagName.toLowerCase(); };
    const srcOf = (e) => {
      const s = e.tagName === "CANVAS" ? "canvas" : e.getAttribute("src") || e.getAttribute("href") || e.getAttribute("xlink:href") || (/url\(["']?([^"')]+)/.exec(cs(e).backgroundImage) || [])[1] || "";
      return s.startsWith("data:") ? "data:" + s.length : decodeURIComponent(s.replace(location.origin + "/", "").replace(/^\d+\//, ""));
    };
    const bgOf = (e) => { const c = cs(e); if (e.tagName === "IMG" || e.tagName === "VIDEO" || c.webkitBackgroundClip === "text" || c.backgroundClip === "text" || /blur\(\s*([6-9]|\d\d)/.test(c.filter)) return 0;
      return Math.max(alphaOf(c.backgroundColor), /gradient/.test(c.backgroundImage) ? (/transparent|rgba\([^)]*,\s*0(\.\d+)?\)/.test(c.backgroundImage) ? .3 : 1) : 0); };

    // ---- what is in the page
    const all = Array.from(root.querySelectorAll("*")).filter((e) => !e.closest("defs,script,style,mask,clipPath,filter"));
    const media = all.filter((e) => ["IMG", "VIDEO", "CANVAS", "image"].includes(e.tagName) || (e instanceof HTMLElement && /url\(/.test(cs(e).backgroundImage)));
    const mediaSet = new Set(media);
    const texts = [], tKnown = new Map();
    const scanTexts = () => {                          // also finds texts the shot writes while it runs (counters, typing)
      const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), tmap = new Map();
      for (let n = tw.nextNode(); n; n = tw.nextNode()) {
        if (!n.nodeValue.replace(/[\s\u00a0\u200b]/g, "")) continue;
        let p = n.parentElement;
        if (p.closest("style,script,title,desc,defs,template")) continue;
        if (p.closest("svg")) p = p.closest("text") || p;
        else while (p !== root && cs(p).display.startsWith("inline")) p = p.parentElement;
        if (!tmap.has(p)) tmap.set(p, []);
        tmap.get(p).push(n);
      }
      for (const [el, nodes] of tmap) {
        const text = nodes.map((n) => n.nodeValue).join("").replace(/[\s\u00a0]+/g, " ").trim();
        let x = tKnown.get(el);
        if (!x) { x = { el, nodes, text }; tKnown.set(el, x); texts.push(x); }
        x.nodes = nodes; if (text.length > x.text.length) x.text = text;
      }
      for (const x of texts) if (!tmap.has(x.el)) x.nodes = [];
    };
    scanTexts();
    const outl = [];
    for (const e of all) {
      if (e instanceof HTMLElement) {
        const c = cs(e), bw = ["Top", "Right", "Bottom", "Left"].map((s) => (c[`border${s}Style`] === "none" ? 0 : parseFloat(c[`border${s}Width`]) * (alphaOf(c[`border${s}Color`]) > .4 ? 1 : 0)));
        if (bw.filter((v) => v >= 3).length === 4 && !mediaSet.has(e)) outl.push({ el: e, w: Math.max(...bw), svg: false, color: c.borderTopColor });
      } else if (["rect", "path", "polygon", "ellipse", "circle"].includes(e.tagName)) {
        const c = cs(e), sw = parseFloat(c.strokeWidth) || 0;
        if (sw < 3 || c.stroke === "none" || alphaOf(c.stroke) < .4 || (c.fill !== "none" && alphaOf(c.fill) * parseFloat(c.fillOpacity || 1) > .25)) continue;
        try {
          const L = e.getTotalLength(), a = e.getPointAtLength(0), b = e.getPointAtLength(L), bb = e.getBBox(), per = 2 * (bb.width + bb.height);
          if (Math.hypot(a.x - b.x, a.y - b.y) > .06 * per || L < .7 * per || L > 1.25 * per) continue;       // an arrow or a scribble, not a box / ring
          if (e.tagName === "path" && Array.from(e.parentElement.children).filter((p) => p !== e && p.tagName === "path" && cs(p).fill === "none" && Math.hypot(...((q, z) => [q.x - z.x, q.y - z.y])(p.getPointAtLength(0), p.getPointAtLength(p.getTotalLength()))) > 4).length >= 3) continue;      // the o of a word written by hand: open strokes stand beside it
        } catch { continue; }
        outl.push({ el: e, w: sw, svg: true, color: c.stroke });
      }
    }

    // ---- measuring
    const fmC = new Map();
    const fm = (n) => {
      const c = cs(n.parentElement), s = c.textTransform === "uppercase" ? n.nodeValue.toUpperCase() : n.nodeValue, k = `${c.fontStyle} ${c.fontWeight} ${c.fontSize} ${c.fontFamily}|${s}`;
      let v = fmC.get(k);
      if (!v) { cv.font = `${c.fontStyle} ${c.fontWeight} ${c.fontSize} ${c.fontFamily}`; const m = cv.measureText(s.trim()); const A = m.fontBoundingBoxAscent || 1, D = m.fontBoundingBoxDescent || 0;
        fmC.set(k, v = [(A - m.actualBoundingBoxAscent) / (A + D), (D - m.actualBoundingBoxDescent) / (A + D)]); }
      return v;
    };
    const lines = (x) => {                            // the ink box of every line of a text
      const o = [];
      for (const n of x.nodes) {
        if (!n.parentElement) continue;                 // the page has written its text anew since
        const g = document.createRange(); g.selectNodeContents(n);
        const [a, b] = fm(n);
        for (const r of g.getClientRects()) {
          if (r.width < 1 || r.height < 1) continue;
          const q = [r.left, r.top + a * r.height, r.right, r.bottom - b * r.height], p = o.find((l) => Math.min(l[3], q[3]) - Math.max(l[1], q[1]) > .5 * Math.min(l[3] - l[1], q[3] - q[1]));
          if (p) { p[0] = Math.min(p[0], q[0]); p[1] = Math.min(p[1], q[1]); p[2] = Math.max(p[2], q[2]); p[3] = Math.max(p[3], q[3]); } else o.push(q);
        }
      }
      return o;
    };
    const textNodes = (e) => { const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT), o = []; for (let n = w.nextNode(); n; n = w.nextNode()) if (n.nodeValue.trim()) o.push(n); return o; };
    const union = (l) => l.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])], [1e9, 1e9, -1e9, -1e9]);
    const flat = (e, fn) => {                          // run fn with the transforms of e and everything above it off
      const s = up(e).filter((p) => p instanceof HTMLElement && cs(p).transform !== "none").map((p) => [p, p.style.getPropertyValue("transform"), p.style.getPropertyPriority("transform")]);
      s.forEach(([p]) => p.style.setProperty("transform", "none", "important"));
      try { return fn(); } finally { s.forEach(([p, v, i]) => (v ? p.style.setProperty("transform", v, i) : p.style.removeProperty("transform"))); }
    };
    const lca = (a, b) => { const s = new Set(up(a)); return up(b).find((p) => s.has(p)) || root; };
    const clips = (e) => up(e).slice(1).filter((p) => p !== root && p instanceof HTMLElement && /hidden|clip|auto|scroll/.test(cs(p).overflowX + cs(p).overflowY));
    const quad = (e) => {                              // the four corners of an element after every transform
      if (!(e instanceof HTMLElement)) { const b = e.getBoundingClientRect(); return [[b.left, b.top], [b.right, b.top], [b.right, b.bottom], [b.left, b.bottom]].map((p) => p.map(r1)); }
      const c = cs(e), m = document.createElement("div");
      m.style.cssText = `position:absolute;left:${e.offsetLeft}px;top:${e.offsetTop}px;width:${e.offsetWidth}px;height:${e.offsetHeight}px;margin:0;padding:0;border:0;transform:${c.transform};transform-origin:${c.transformOrigin};visibility:hidden`;
      m.innerHTML = [[0, 0], [100, 0], [100, 100], [0, 100]].map(([x, y]) => `<i style="position:absolute;left:${x}%;top:${y}%;width:0;height:0"></i>`).join("");
      e.parentElement.appendChild(m);
      const q = Array.from(m.children).map((i) => { const b = i.getBoundingClientRect(); return [r1(b.left), r1(b.top)]; });
      m.remove(); return q;
    };

    // ---- pass 1: every sampled frame
    const T = []; for (let f = 0; f < Math.round(dur * fps); f += step) T.push(f / fps);
    const last = (Math.round(dur * fps) - 1) / fps; if (T[T.length - 1] < last) T.push(last);
    const tr = texts.map(() => []), br = outl.map(() => []), mr = media.map(() => []), tops = [], states = [];
    const cards = all.filter((e) => e instanceof HTMLElement && !mediaSet.has(e) && bgOf(e) > .6), kr = cards.map(() => []);
    const mIdx = new Map(media.map((e, i) => [e, i]));

    // how far a thing is turned on the screen, with all its parents: degrees from the nearest quarter turn, null when it lies in a real 3D camera or is pinned on a surface of a photo
    const TURN = new Map(), cam = root.querySelector('[data-part^="cam"]');
    let lin = new Map();
    const matrix = (e) => {
      if (!e || e === root.parentElement) return new DOMMatrix();
      if (lin.has(e)) return lin.get(e);
      let m;
      if (e instanceof SVGElement && e.ownerSVGElement) { const q = e.getCTM && e.getCTM(); m = matrix(e.ownerSVGElement).multiply(q ? new DOMMatrix([q.a, q.b, q.c, q.d, 0, 0]) : new DOMMatrix()); }
      else { const c = cs(e); m = matrix(e.parentElement); if (c.rotate && c.rotate !== "none") m = m.multiply(new DOMMatrix(`rotate(${/^-?[\d.]+deg$/.test(c.rotate) ? c.rotate : "0deg"})`)); if (c.transform !== "none") m = m.multiply(new DOMMatrix(c.transform)); }
      lin.set(e, m); return m;
    };
    const turned = (e) => { const m = matrix(e); if (Math.max(...[m.m13, m.m23, m.m31, m.m32].map(Math.abs)) > .12 || Math.max(Math.abs(m.m14), Math.abs(m.m24)) > 1e-6) return null; const a = Math.atan2(m.m12, m.m11) * 180 / Math.PI; return a - 90 * Math.round(a / 90); };
    const watchTurn = (t, e, kind, what, o, b) => {      // one sample: when, how far, where inside the camera's own move
      if (o < .5 || !b || b[2] - b[0] < 24 || b[3] - b[1] < 12 || area(inter(b, [0, 0, W, H])) < .3 * area(b)) return;
      const a = turned(e); if (a === null) return;
      const c = cam && cam !== e && cam.contains(e) ? cam.getBoundingClientRect() : { left: 0, top: 0, width: W }, k = W / (c.width || W);
      const id = kind + all.indexOf(e);                  // a box with its words in it is a card and a text: each has its own place
      if (!TURN.has(id)) TURN.set(id, { e, kind, what, row: [] });
      TURN.get(id).row.push([t, a, ((b[0] + b[2]) / 2 - c.left) * k, ((b[1] + b[3]) / 2 - c.top) * k, b]);
    };

    // things that are drawn while the shot runs (a marker sweep, an underline, a circle, a bar): [how much of it is there, how visible it is, how much of it is in the frame]
    const num = (v, whole) => (/%$/.test(v) ? (parseFloat(v) / 100) * whole : parseFloat(v) || 0);
    const drawn = (e, kind) => {
      const c = cs(e);
      if (kind === "sweep") {
        const w = e.offsetWidth || 1, h = e.offsetHeight || 1, q = c.clipPath;
        if (q.startsWith("inset(")) { const m = q.slice(6, -1).split(" round ")[0].trim().split(/\s+/), [t, r, b, l] = [m[0], m[1] ?? m[0], m[2] ?? m[0], m[3] ?? m[1] ?? m[0]]; return Math.min(1, Math.max(0, 1 - (num(l, w) + num(r, w)) / w)) * Math.min(1, Math.max(0, 1 - (num(t, h) + num(b, h)) / h)); }
        if (q.startsWith("polygon(")) { const p = q.slice(8, -1).replace(/^(nonzero|evenodd),\s*/, "").split(",").map((x) => x.trim().split(/\s+/)), x = p.map((v) => num(v[0], w)), y = p.map((v) => num(v[1], h)); return Math.min(1, (Math.max(...x) - Math.min(...x)) / w) * Math.min(1, (Math.max(...y) - Math.min(...y)) / h); }
        return 1;
      }
      if (kind === "stroke") {
        if (c.strokeDasharray === "none") return 1;
        const d = c.strokeDasharray.split(/[ ,]+/).map(parseFloat), L = +e.getAttribute("pathLength") || e.getTotalLength(), o = Math.abs(parseFloat(c.strokeDashoffset) || 0);
        return d[0] >= .9 * L ? 1 - Math.min(1, o / d[0]) : (d[1] || 0) >= .5 * L && !o ? Math.min(1, d[0] / L) : 1;
      }
      const m = /^matrix\(([^)]+)\)/.exec(c.transform), k = m ? m[1].split(",").map(parseFloat) : [1, 0, 0, 1], w = (parseFloat(c.width) || 0) * Math.abs(k[0]), h = (parseFloat(c.height) || 0) * Math.abs(k[3]);
      return Math.abs(k[1]) + Math.abs(k[2]) > .02 ? null : [w, h];
    };
    const grow = [], inDefs = (e) => e.closest("mask,clipPath"), cand = Array.from(root.querySelectorAll("*")).filter((e) => !e.closest("script,style,filter,template") && (inDefs(e) || !e.closest("defs")));
    if (cand.length < 6000) {
      const kinds = cand.map((e) => (e instanceof HTMLElement ? (mediaSet.has(e) || bgOf(e) <= .6 ? ["sweep"] : ["sweep", "bar"]) : e instanceof SVGGeometryElement ? (e.tagName === "rect" ? ["stroke", "bar"] : ["stroke"]) : [])), seen = cand.map(() => ({}));
      for (let t = 0; t < dur + .5; t += .5) { seek(t); cand.forEach((e, i) => kinds[i].forEach((k) => { if (k === "sweep" && cs(e).clipPath === "none" && !seen[i][k]) return; const v = drawn(e, k); (seen[i][k] = seen[i][k] || []).push(v); })); }
      cand.forEach((e, i) => { for (const k of kinds[i]) { const v = (seen[i][k] || []).filter((x) => x !== null); if (v.length < 2) continue;
        let on = e; const d = inDefs(e); if (d) { on = Array.from(root.querySelectorAll("*")).find((x) => [x.getAttribute("mask"), x.getAttribute("clip-path"), x.getAttribute("style")].some((q) => q && q.includes("#" + d.id + ")"))); if (!on) continue; }
        if (k === "bar") {                              // one side grows from (nearly) nothing, the other one stays: not a thing that pops up as a whole
          const w = v.map((q) => q[0]), h = v.map((q) => q[1]), W1 = Math.max(...w), H1 = Math.max(...h), at = (l, m) => Math.min(...l) < .35 * m, side = at(w, W1) && !at(h, H1) ? 0 : at(h, H1) && !at(w, W1) ? 1 : -1;
          if (side < 0 || [W1, H1][side] < 60 || W1 * H1 > .35 * W * H) continue; grow.push({ e, on, kind: k, side, max: [W1, H1][side], row: [] });
        } else if (Math.max(...v) - Math.min(...v) > .3) grow.push({ e, on, kind: k, row: [] });
      } });
    }
    const typed = texts.map(() => []);
    let html0 = root.textContent.length;
    for (const t of T) {
      seek(t); memo = new Map(); lin = new Map();
      if (texts.some((x) => x.nodes.some((n) => !n.isConnected)) || (T.indexOf(t) % 8 === 0 && root.textContent.length !== html0)) { html0 = root.textContent.length; scanTexts(); while (tr.length < texts.length) tr.push(Array(T.indexOf(t)).fill([0, null])); }
      texts.forEach((x, i) => { const o = shownText(x); tr[i].push(o > .03 ? [o, union(lines(x))] : [o, null]); });
      media.forEach((e, i) => { const o = shown(e); mr[i].push(o > .03 ? [o, R(e.getBoundingClientRect())] : [o, null]); });
      outl.forEach((b, i) => { const c = cs(b.el); let o = shown(b.el);
        if (b.svg && c.strokeDasharray !== "none" && parseFloat(c.strokeDashoffset) / (parseFloat(c.strokeDasharray) || 1) > .05) o = 0;
        br[i].push(o > .03 ? [o, R(b.el.getBoundingClientRect())] : [o, null]); });
      cards.forEach((e, i) => { const o = shown(e); kr[i].push(o > .03 ? [o, R(e.getBoundingClientRect())] : [o, null]); });
      texts.forEach((x, i) => { const q = tr[i][tr[i].length - 1]; watchTurn(t, x.el, "text", x.text.slice(0, 40), q[0], q[1]); });
      media.forEach((e, i) => { const q = mr[i][mr[i].length - 1]; watchTurn(t, e, "picture", srcOf(e), q[0], q[1]); });
      cards.forEach((e, i) => { const q = kr[i][kr[i].length - 1]; watchTurn(t, e, "card", "", q[0], q[1]); });
      for (const g of grow) { let v = drawn(g.e, g.kind); if (g.kind === "bar") v = v ? v[g.side] / g.max : 0; const b = R(g.on.getBoundingClientRect()); g.row.push([v, shown(g.on), area(b) ? area(inter(b, [0, 0, W, H])) / area(b) : 1, b]); }
      texts.forEach((x, i) => { while (typed.length < texts.length) typed.push(Array(T.indexOf(t)).fill(["", 0])); const q = tr[i][tr[i].length - 1], b = q[1];
        typed[i].push([b ? x.nodes.filter((n) => shown(n.parentElement) >= .5).map((n) => n.nodeValue).join("").replace(/[\s\u00a0]+/g, "") : "", b && area(b) ? area(inter(b, [0, 0, W, H])) / area(b) : 0]); });
      if (texts.length < 60) {                          // [text, x, y, letter size] of everything readable, reading order
        const now = [];
        texts.forEach((x, i) => { const q = tr[i][tr[i].length - 1]; if (!q[1] || q[0] < .25 || area(inter(q[1], [0, 0, W, H])) < .5 * area(q[1])) return;
          const w = x.nodes.filter((n) => shown(n.parentElement) >= .5).map((n) => n.nodeValue).join("").replace(/[\s\u00a0]+/g, " ").trim(); if (!w || now.some((p) => p[0] === w)) return;
          now.push([w, Math.round(q[1][0]), Math.round(q[1][1]), Math.round(q[1][3] - q[1][1])]); });
        const p = states[states.length - 1], key = now.map((q) => q[0]).join("\n"); if (!p || p[2] !== key) states.push([t, now, key]);
      }
      const n = new Map();                               // by element: a wall of many small copies of one picture is no whole picture
      for (const fx of [.2, .5, .8]) for (const fy of [.2, .5, .8]) {
        let k = "bg", who = null;
        for (const e of document.elementsFromPoint(fx * W, fy * H)) {
          if (!root.contains(e) || shown(e) < .5) continue;
          if (mediaSet.has(e)) { k = srcOf(e) || "bg"; who = e; break; }
          if (bgOf(e) > .9) { const b = e.getBoundingClientRect(); k = b.width * b.height > .9 * W * H ? "bg" : "card:" + name(e); break; }
        }
        const at = who || k, p = n.get(at) || [k, 0, who]; p[1] += 1; n.set(at, p);
      }
      const [k, c, who] = [...n.values()].sort((a, b) => b[1] - a[1])[0], was = tops[tops.length - 1];
      let stays = false;                                 // the picture before is still to be seen, smaller or aside: the camera moved, nothing was cut away
      if (was && was[1] !== k && was[3] && shown(was[3]) >= .5) {
        const b = inter(R(was[3].getBoundingClientRect()), [0, 0, W, H]);
        stays = area(b) > .01 * W * H && document.elementsFromPoint((b[0] + b[2]) / 2, (b[1] + b[3]) / 2).find((e) => mediaSet.has(e) && shown(e) >= .5) === was[3];
      }
      tops.push([t, k, c, who, stays]);
    }
    const dt = step / fps;
    const speed = (a, b, d) => (!a || !b ? 0 : Math.max(Math.hypot((a[0] + a[2] - b[0] - b[2]) / 2, (a[1] + a[3] - b[1] - b[3]) / 2), Math.abs((a[2] - a[0]) - (b[2] - b[0])) / 2, Math.abs((a[3] - a[1]) - (b[3] - b[1])) / 2) / d);
    const hold = (row, vmax) => {                      // the longest stretch where it is there and (nearly) still
      const mx = Math.max(...row.map((r) => r[0])); let best = null, s = -1;
      if (mx < .1) return null;
      for (let i = 0; i <= row.length; i++) {
        const inF = i < row.length && row[i][1] && area(inter(row[i][1], [0, 0, W, H])) > .02 * area(row[i][1]);
        const ok = inF && row[i][0] >= .8 * mx && (i === 0 || s < 0 || speed(row[i][1], row[i - 1][1], T[i] - T[i - 1]) < vmax);
        if (ok && s < 0) s = i;
        if (!ok && s >= 0) { if (!best || i - 1 - s > best[1] - best[0]) best = [s, i - 1]; s = inF && row[i][0] >= .8 * mx ? i : -1; }
      }
      return best;
    };
    const vis = (row) => { const mx = Math.max(...row.map((r) => r[0])), k = row.map((r, i) => (r[1] && r[0] >= .3 * mx && area(inter(r[1], [0, 0, W, H])) > 0 ? i : -1)).filter((i) => i >= 0); return k.length ? [k[0], k[k.length - 1]] : null; };
    const tailV = (row) => { const n = row.length - 1, i = Math.max(0, n - Math.round(.2 / dt)); return row[n][1] && row[i][1] && n > i ? speed(row[n][1], row[i][1], T[n] - T[i]) : 0; };
    const N = T.length - 1;

    // ---- what is drawn, typed or counted: when it is complete and when it leaves (gone null: it stays until the cut)
    out.grows = [];
    const cover = (x, y, own) => { for (const e of document.elementsFromPoint(x, y)) { if (e === own || own.contains(e) || e.contains(own)) return null; if (root.contains(e) && shown(e) > .9 && cs(e).mixBlendMode === "normal" && (mediaSet.has(e) || bgOf(e) > .9)) return e; } return null; };
    const stays = Math.round(.5 / dt), off = (row, k1, out_) => row.findIndex((q, k) => k > k1 && out_(q, k) && !row.slice(k + 1, k + 1 + stays).some((z, n) => !out_(z, k + 1 + n)));   // gone and not back within half a second (a flash, a twin in another colour)
    const says = (e) => { const q = e.closest("[data-mark]"), s = (q && q.dataset.mark) || ""; return /[^\W\d_]{2}|\d{2}/.test(s) ? s.slice(0, 60) : ""; };      // the printed words a marker lies on, as the page names them
    const leave = (o, k1, gone, own, at) => {            // a new layer over it also ends it: looked at for the half second that counts
      let was; for (let k = k1; k <= N && T[k] <= T[k1] + .5 && (gone < 0 || k < gone); k++) { seek(T[k]); memo = new Map(); const [x, y] = at(k); if (x < 2 || y < 2 || x > W - 2 || y > H - 2) break; const c = cover(x, y, own); if (k === k1) was = c; else if (c && c !== was) { gone = k; break; } }
      out.grows.push({ ...o, done: T[k1], gone: gone < 0 ? null : T[gone] });
    };
    for (const g of grow) {
      const v = g.row.map((q) => (q[1] > .3 ? q[0] : 0)), k0 = v.findIndex((x) => x > .02); if (k0 < 0) continue;
      // every stretch in which it grows: a marker may be used twice
      for (let i = Math.max(1, k0); i <= N; i++) {
        if (v[i] <= v[i - 1] + .004) continue;
        const from = i, lo = v[i - 1]; let j = i; while (j < N && v[j + 1] >= v[j] - .004 && (v[j + 1] > v[j] + .0005 || v[Math.min(N, j + 2)] > v[j] + .0005)) j++;
        i = j; if (v[j] - lo < .3 || j - from < 1) continue;
        const k1 = from + v.slice(from, j + 1).findIndex((x) => x >= .98 * v[j]), was = g.row[k1], gone = off(g.row, k1, (q, k) => q[1] < .5 * was[1] || q[2] < .5 * was[2] || v[k] < .5 * v[j]);
        const under = texts.find((x) => x.el === g.on || g.on.contains(x.el));
        leave({ kind: g.kind, part: name(g.on), text: under ? under.text.slice(0, 60) : "", mark: says(g.e), from: T[from], share: Math.round(v[j] * 100) / 100, box: was[3] }, k1, gone, g.on, (k) => { const b = g.row[k][3]; return [b[0] + .7 * (b[2] - b[0]), (b[1] + b[3]) / 2]; });
      }
    }
    texts.forEach((x, i) => {
      const s = typed[i]; if (!s) return; let steps = 0, digits = 0, k0 = -1, k1 = -1;
      for (let k = 1; k <= N; k++) { const a = s[k - 1][0], b = s[k][0]; if (a === b || b.length < a.length || !b) continue; if (!steps) k0 = k; steps++; k1 = k; if (a && a.length === b.length && /\d/.test(b)) digits++; }
      if (steps < 3 || k1 < 0 || /\d:\d\d/.test(s[k1][0])) return;                     // words that appear at once, and a running clock, are not this
      const n = s[k1][0].length, gone = off(s, k1, (q) => q[0].length < .5 * n || q[1] < .5 * s[k1][1]);
      leave({ kind: digits > 1 ? "counter" : "typed", part: name(x.el), text: x.text.slice(0, 60), from: T[k0], share: 1, box: R(tr[i][k1][1] || [0, 0, 0, 0]) }, k1, gone, x.el, (k) => { const b = tr[i][k][1] || [0, 0, 0, 0]; return [b[0] + .7 * (b[2] - b[0]), (b[1] + b[3]) / 2]; });
    });

    // ---- pass 2: settled geometry
    out.texts = [];
    const nC = new Map(), nIn = (p) => { let n = nC.get(p); if (n === undefined) nC.set(p, n = texts.filter((q) => p.contains(q.el)).length); return n; };
    texts.forEach((x, i) => {
      const h = hold(tr[i], 90), v = vis(tr[i]);
      if (!h || !v) return;
      let n_on = 0; const mxO = .3 * Math.max(...tr[i].map((z) => z[0])), on = (p) => p && p[1] && p[0] >= mxO; tr[i].forEach((q, k) => { if (on(q) && !on(tr[i][k - 1])) n_on++; });
      const o = { n_on, i, text: x.text.slice(0, 80), part: name(x.el), size: parseFloat(cs(x.el).fontSize) || 0, op: r1(Math.max(...tr[i].map((q) => q[0]))),
        hold: [T[h[0]], T[h[1]]], vis: [T[v[0]], T[v[1]]], tail_v: r1(tailV(tr[i])), end_op: r1(tr[i][N][0] * 10) / 10 };
      for (const k of h[1] - h[0] > 4 ? [h[0] + Math.round((h[1] - h[0]) * .35), h[1]] : [h[1]]) {
        seek(T[k]); memo = new Map(); if (x.nodes.some((n) => !n.isConnected)) scanTexts();
        const ls = lines(x); if (!ls.length) continue;
        const real = union(ls); o.ink = R(real); o.lines = ls.length; o.at = T[k];
        if (area(inter(real, [0, 0, W, H])) <= 0) continue;
        const cutBy = (L, b, what) => { for (const l of L) { const a = area(l), g = area(inter(l, b)); if (a > 0 && g > .06 * a && g < .985 * a) {
          const s = { left: b[0] - l[0], top: b[1] - l[1], right: l[2] - b[2], bottom: l[3] - b[3] }, w = Object.entries(s).sort((p, q) => q[1] - p[1])[0];
          if (w[1] > 2 && (!o.cut || o.cut.px < w[1])) o.cut = { by: what, side: w[0], px: r1(w[1]), share: r1((1 - g / a) * 100) / 100, at: T[k] }; } } };
        for (let p = x.el.parentElement; p && p !== root; p = p.parentElement) {
          const b = p.getBoundingClientRect(), n = nIn(p);
          if (n > 3 && (b.left < -.06 * W || b.top < -.06 * H || b.right > 1.06 * W || b.bottom > 1.06 * H) && (b.width > .5 * W || b.height > .5 * H)) o.wide = true;
          if ((cs(p).maskImage || cs(p).webkitMaskImage || "none") !== "none") o.faded = true;
        }
        cutBy(ls, [0, 0, W, H], "frame");
        // it lies under a clip, a photo or a full box (a cut-out has holes: that is none): nobody sees it at this second, so nothing of it is measured
        const lies = (px, py) => { for (const e of document.elementsFromPoint(px, py)) { if (x.el.contains(e) || e.contains(x.el)) return false; if (root.contains(e) && shown(e) >= .95 && (mediaSet.has(e) ? /\.(jpe?g|mp4|webm|mov)$/i.test(srcOf(e) || "") : bgOf(e) > .9)) return true; } return false; };
        const under = ls.every((l) => { const b = inter(l, [0, 0, W, H]); return area(b) <= 0 || [.04, .35, .65, .96].every((f) => lies(b[0] + f * (b[2] - b[0]), (b[1] + b[3]) / 2)); });
        if (under) { if (o.cut && o.cut.by === "frame" && o.cut.at === T[k]) o.cut = null; continue; }
        o.seen = true;
        if (o.cut && o.cut.by === "frame" && !o.faded) {
          const l = ls.find((q) => q[0] < 0 || q[2] > W) || ls[0], ex = o.cut.side === "left" ? 5 : o.cut.side === "right" ? W - 5 : Math.min(W - 5, Math.max(5, (l[0] + l[2]) / 2)),
            ey = o.cut.side === "top" ? 5 : o.cut.side === "bottom" ? H - 5 : Math.min(H - 5, Math.max(5, (l[1] + l[3]) / 2));
          for (const e of document.elementsFromPoint(ex, ey)) { if (x.el.contains(e) || e.contains(x.el)) break; const q = e.getBoundingClientRect(), strip = /left|right/.test(o.cut.side) ? q.width < .5 * W || /linear-gradient\((90deg|270deg|to (left|right))/.test(cs(e).backgroundImage) : q.height < .4 * H;     // a fade at the edge, not a vignette
            if (strip && /gradient/.test(cs(e).backgroundImage) && shown(e) > .5) { o.faded = true; break; } }
        }
        for (const c of clips(x.el)) flat(c, () => { const b = c.getBoundingClientRect(); if (b.width * b.height < .97 * W * H || b.width < .97 * W) cutBy(lines(x), R(b), "card:" + name(c)); });
        // the card behind the text
        const cx = Math.max(2, Math.min(W - 2, (real[0] + real[2]) / 2)), cy = Math.max(2, Math.min(H - 2, (real[1] + real[3]) / 2));
        for (const e of document.elementsFromPoint(cx, cy)) {
          if (!root.contains(e) || (e !== x.el && x.el.contains(e)) || shown(e) < .5) continue;
          const isM = mediaSet.has(e); if (!isM && bgOf(e) <= .6) continue;
          const b = R(e.getBoundingClientRect()); if ((b[2] - b[0] > .9 * W && b[3] - b[1] > .9 * H) || area(b) < 100) break;
          flat(lca(e, x.el), () => { const cb = R(e.getBoundingClientRect()), L = lines(x), k_ = R(union(L));
            const m = [k_[0] - cb[0], k_[1] - cb[1], cb[2] - k_[2], cb[3] - k_[3]].map(r1);
            if (!o.card || Math.min(...m) < Math.min(...o.card.margin)) o.card = { part: name(e), media: isM ? srcOf(e) : "", box: cb, ink: k_, margin: m, line_h: r1(L[0][3] - L[0][1]), lines: L.length, at: T[k] }; });
          break;
        }
      }
      if (o.seen || !o.ink) out.texts.push(o);
    });

    out.media = [];
    media.forEach((e, i) => {
      const v = vis(mr[i]); if (!v) return;
      let k = v[0], bestA = -1; for (let j = v[0]; j <= v[1]; j++) if (mr[i][j][1]) { const a = area(inter(mr[i][j][1], [0, 0, W, H])) * mr[i][j][0]; if (a > bestA * 1.02 || (a >= bestA * .98 && j <= (v[0] + v[1]) * .6)) { bestA = Math.max(a, bestA); k = j; } }
      seek(T[k]); memo = new Map();
      const c = cs(e), b = R(e.getBoundingClientRect()), o = { src: srcOf(e), part: name(e), video: e.tagName === "VIDEO", vis: [T[v[0]], T[v[1]]], at: T[k], box: b, op: r1(shown(e) * 10) / 10,
        nat: e.naturalWidth ? [e.naturalWidth, e.naturalHeight] : null, fit: c.objectFit, pos: c.objectPosition, tail_v: r1(tailV(mr[i])), blur: r1(blurOf(e)) };
      if (e.dataset && e.dataset.start !== undefined) { o.t0 = +e.dataset.start; o.in = +e.dataset.mediaStart || 0; }
      const cl = clips(e);
      o.clip = cl.length ? flat(cl[0], () => ({ part: name(cl[0]), box: R(cl[0].getBoundingClientRect()), el: R(e.getBoundingClientRect()), radius: parseFloat(cs(cl[0]).borderRadius) || 0 })) : null;
      const seen = cl.reduce((a, p) => inter(a, R(p.getBoundingClientRect())), inter(b, [0, 0, W, H])); o.seen = r1(area(seen) / (W * H) * 1000) / 1000; o.seen_box = R(seen);
      if (o.seen > .02 && o.seen < .85 && o.op > .5) {
        const scr = o.clip && area(o.clip.box) < area(o.clip.el) * .995 && area(inter(o.clip.box, o.clip.el)) > .98 * area(o.clip.box) ? cl[0] : e;
        o.quad = quad(scr);
        const cx = (seen[0] + seen[2]) / 2, cy = (seen[1] + seen[3]) / 2, st = document.elementsFromPoint(cx, cy), j = st.indexOf(e);
        const un = j >= 0 && st.slice(j + 1).find((p) => mediaSet.has(p) && shown(p) > .5), ov = j >= 0 && st.slice(0, j).find((p) => mediaSet.has(p) && shown(p) > .5);
        const plane = (p) => flat(lca(p, e), () => ({ src: srcOf(p), part: name(p), nat: p.naturalWidth ? [p.naturalWidth, p.naturalHeight] : null, box: R(p.getBoundingClientRect()), fit: cs(p).objectFit, pos: cs(p).objectPosition, quad: quad(scr) }));
        if (un) o.under = plane(un); if (ov) o.over = plane(ov);
        o.masked = up(e).some((p) => p !== root && (cs(p).clipPath !== "none" || (cs(p).maskImage || cs(p).webkitMaskImage || "none") !== "none"));
      }
      out.media.push(o);
    });

    out.boxes = [];
    outl.forEach((b, i) => {
      const h = hold(br[i], 200); if (!h) return;
      const k = h[1]; seek(T[k]); memo = new Map();
      const rr = R(b.el.getBoundingClientRect()), w = rr[2] - rr[0], g = rr[3] - rr[1];
      if (Math.max(w, g) < 60 || Math.min(w, g) < 28 || (w > .94 * W && g > .94 * H) || T[h[1]] - T[h[0]] < .2) return;
      const par = b.el.parentElement.closest("svg") ? b.el.closest("svg").parentElement : b.el.parentElement, plane = up(par);
      const tnear = (e) => up(e).find((p) => p instanceof HTMLElement && cs(p).transform !== "none") || root, mine = tnear(par);
      const o = { part: name(b.el), stroke: b.w, svg: b.svg, color: b.color, box: rr, hold: [T[h[0]], T[h[1]]], at: T[k], round: ["ellipse", "circle"].includes(b.el.tagName) };
      const same = (e) => { const p = tnear(e.parentElement || root); return p === mine; };
      const says = b.el.closest("[data-target]"), aim = says && says.dataset.target;                                    // the page says it: data-target = a selector, or the data-part of what stands inside
      if (aim) { let q = null; try { q = root.querySelector(aim); } catch {} q = q || root.querySelector(`[data-part="${CSS.escape(aim)}"]`); if (q) { const l = lines({ nodes: textNodes(q) }); o.says = R(l.length && !q.querySelector("img,video,canvas") ? union(l) : q.getBoundingClientRect()); } }
      flat(par, () => {
        const raw = b.el.getBoundingClientRect(), f = R(raw); o.flat = f;
        const mid_ = b.svg ? f : [f[0] + b.w / 2, f[1] + b.w / 2, f[2] - b.w / 2, f[3] - b.w / 2]; o.line = mid_.map(r1);
        const inner = [f[0] + b.w, f[1] + b.w, f[2] - b.w, f[3] - b.w];
        o.media = media.map((e, j) => [e, j]).filter(([e, j]) => mr[j][k][0] > .4 && mr[j][k][1]).map(([e, j]) => { let q = R(e.getBoundingClientRect()); const cl = clips(e).filter((p) => mine === root || mine.contains(p)); const see = cl.reduce((a, p) => inter(a, R(p.getBoundingClientRect())), q);
          return { src: srcOf(e), part: name(e), video: e.tagName === "VIDEO", box: q, seen: R(see), nat: e.naturalWidth ? [e.naturalWidth, e.naturalHeight] : null, fit: cs(e).objectFit, pos: cs(e).objectPosition, inside: b.el.contains(e), same: b.el.contains(e) || same(e) }; }).filter((q) => area(inter(q.seen, f)) > 0);
        if (texts.some((x) => x.nodes.some((n) => !n.isConnected))) scanTexts();
        o.texts = texts.map((x, j) => [x, j]).filter(([x, j]) => tr[j][k][0] > .4).map(([x]) => ({ text: x.text.slice(0, 60), inside: b.el.contains(x.el), same: same(x.el) || b.el.contains(x.el), lines: lines(x).map(R) })).map((q) => ({ ...q, lines: q.lines.filter((l) => area(inter(l, inner)) > 0) })).filter((q) => q.lines.length);
      });
      const hw = b.svg ? 0 : b.w / 2, ln = [rr[0] + hw, rr[1] + hw, rr[2] - hw, rr[3] - hw];
      o.real = ln.map(r1);
      o.real_texts = texts.map((x, j) => [x, j]).filter(([x, j]) => tr[j][k][0] > .4 && !b.el.contains(x.el)).map(([x]) => ({ text: x.text.slice(0, 60), lines: lines(x).map(R).filter((l) => area(inter(l, ln)) > 0) })).filter((q) => q.lines.length);
      const lineOf = () => { const f = R(b.el.getBoundingClientRect()); return f; };
      for (const cl of clips(b.el)) flat(cl, () => { const c = R(cl.getBoundingClientRect()); if (o.cut || area(c) > .97 * W * H) return; const f = lineOf(); const ov = { left: c[0] - f[0], top: c[1] - f[1], right: f[2] - c[2], bottom: f[3] - c[3] }; const m = Object.entries(ov).sort((p, q) => q[1] - p[1])[0]; if (m[1] > 2) o.cut = { by: "card:" + name(cl), side: m[0], px: r1(m[1]) }; });
      o.radius = b.svg ? 0 : parseFloat(cs(b.el).borderTopLeftRadius) * (/%/.test(cs(b.el).borderTopLeftRadius) ? (rr[2] - rr[0]) / 100 : 1) || 0;
      for (let p = b.el.parentElement; p && p !== root; p = p.parentElement) { const q = p.getBoundingClientRect(); if ((q.width > 1.12 * W || q.height > 1.12 * H) && texts.filter((x) => p.contains(x.el)).length + media.filter((x) => p.contains(x)).length >= 3) o.wide = true; }
      const ov = { left: -rr[0], top: -rr[1], right: rr[2] - W, bottom: rr[3] - H }, m = Object.entries(ov).sort((p, q) => q[1] - p[1])[0]; if (m[1] > 2 && !o.cut) o.cut = { by: "frame", side: m[0], px: r1(m[1]) };
      out.boxes.push(o);
    });

    // arrows and connectors: an open stroke with a small head at one end. Where the tip lands at the last frame, when it is complete
    out.arrows = [];
    const toScreen = (e, x, y) => { const m = e.getScreenCTM(), q = new DOMPoint(x, y).matrixTransform(m); return [q.x, q.y]; };
    const verts = (e) => {                             // the corners of a small head (triangle, chevron, barbed head)
      let v = [];
      if (e.tagName === "path") { const d = e.getAttribute("d") || ""; if (/[cqsta]/i.test(d.replace(/e-?\d+/g, ""))) return []; const L = e.getTotalLength(); let q = null, dir = null;
        const nums = (d.match(/-?\d*\.?\d+(?:e-?\d+)?/gi) || []).length; if (nums > 14) return [];
        for (let i = 0; i <= 120; i++) { const a = e.getPointAtLength((L * i) / 120); if (q) { const g = Math.atan2(a.y - q.y, a.x - q.x); if (dir === null || Math.abs(Math.sin(g - dir)) > .08 || Math.cos(g - dir) < 0) v.push([q.x, q.y]); dir = g; } q = a; } v.push([q.x, q.y]); }
      else if (e.points) v = Array.from(e.points).map((p) => [p.x, p.y]);
      v = v.filter((p, i) => v.findIndex((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < .5) === i);          // a closed path ends where it starts
      return v.length <= 12 ? v.map(([x, y]) => toScreen(e, x, y)) : [];
    };
    const shapes = all.filter((e) => ["path", "line", "polyline", "polygon"].includes(e.tagName));
    if (shapes.length && shapes.length < 400) {
      seek(T[N]); memo = new Map();
      const strokes = [], heads = [];
      for (const e of shapes) {
        const c = cs(e), sw = parseFloat(c.strokeWidth) || 0, b = e.getBoundingClientRect(), big = Math.max(b.width, b.height);
        if (big > 6 && big < 110 && shown(e) >= 0) { const v = verts(e); if (v.length >= 3) heads.push({ e, v, box: R(b) }); }
        if (sw < 2 || c.stroke === "none" || e.tagName === "polygon" || big < 60) continue;
        const L = e.getTotalLength(), a = e.getPointAtLength(0), z = e.getPointAtLength(L);
        if (Math.hypot(a.x - z.x, a.y - z.y) < .1 * L) continue;                        // closed: an outline
        strokes.push({ e, L, ends: [[z, e.getPointAtLength(Math.max(0, L - Math.min(20, L / 4)))], [a, e.getPointAtLength(Math.min(L, 20, L / 4))]], marker: c.markerEnd && c.markerEnd !== "none" });
      }
      const share = (e, L) => {                        // how much of a stroke is drawn: its own dash, or the dash of its mask
        const one = (x, l) => { const c = cs(x), d = c.strokeDasharray === "none" ? [] : c.strokeDasharray.split(/[ ,]+/).map(parseFloat); return d.length && d[0] >= .9 * l ? 1 - Math.min(1, Math.abs(parseFloat(c.strokeDashoffset) || 0) / d[0]) : 1; };
        let v = one(e, L); const m = /url\(["']?#([^"')]+)/.exec(e.getAttribute("mask") || cs(e).mask || "");
        const k = m && document.getElementById(m[1]); if (k) for (const x of k.querySelectorAll("path,line,polyline")) v = Math.min(v, one(x, x.getTotalLength()));
        return v;
      };
      for (const st of strokes) {
        let hit = null;
        for (const [end, before] of st.ends) {
          const p = toScreen(st.e, end.x, end.y), q = toScreen(st.e, before.x, before.y), l = Math.hypot(p[0] - q[0], p[1] - q[1]) || 1, dir = [(p[0] - q[0]) / l, (p[1] - q[1]) / l];
          for (const h of heads) { if (h.e === st.e) continue; const s_ = Math.max(h.box[2] - h.box[0], h.box[3] - h.box[1]), c = [(h.box[0] + h.box[2]) / 2, (h.box[1] + h.box[3]) / 2];
            if (Math.hypot(c[0] - p[0], c[1] - p[1]) > 1.3 * s_ + 6) continue;
            const far = h.v.map((x) => [x, (x[0] - p[0]) * dir[0] + (x[1] - p[1]) * dir[1]]).sort((a, b) => b[1] - a[1]);
            if (far[1] && far[0][1] - far[1][1] < .25 * s_) continue;                  // no point ahead: not a head
            if (!hit || s_ > hit.size) hit = { tip: far[0][0], dir, size: s_, head: h.e, from: toScreen(st.e, (end === st.ends[0][0] ? st.ends[1] : st.ends[0])[0].x, (end === st.ends[0][0] ? st.ends[1] : st.ends[0])[0].y) }; }
          if (!hit && st.marker && end === st.ends[0][0]) hit = { tip: p, dir, size: 12, head: st.e, from: toScreen(st.e, st.ends[1][0].x, st.ends[1][0].y) };
        }
        if (!hit) continue;
        const o = { part: name(st.e), tip: hit.tip.map(r1), dir: hit.dir.map((v) => Math.round(v * 100) / 100), size: r1(hit.size), from: hit.from.map(r1) };
        // complete = stroke drawn and head visible; the first sampled time from which it stays so
        let ok = -1; const state = () => [share(st.e, st.L), Math.min(shown(st.e), shown(hit.head))];
        const now = state(); o.drawn = Math.round(now[0] * 100) / 100; o.op = Math.round(now[1] * 100) / 100;
        for (let i = N; i >= 0; i--) { seek(T[i]); memo = new Map(); const [d, v] = state(); if (d < .97 || v < .5) break; ok = T[i]; }
        seek(T[N]); memo = new Map(); o.done = ok;
        // what it points at: the panels and pictures at the tip or ahead of it, those its own line starts in left out
        const things = [...media, ...cards, ...outl.map((b) => b.el)].filter((e) => shown(e) > .5 && !e.contains(st.e)).map((e) => { const cl = clips(e).reduce((a, p) => inter(a, R(p.getBoundingClientRect())), R(e.getBoundingClientRect())); return [e, cl]; })
          .filter(([, b]) => { const a = area(inter(b, [0, 0, W, H])); return a > 1200 && a < .7 * W * H && !(hit.from[0] > b[0] && hit.from[0] < b[2] && hit.from[1] > b[1] && hit.from[1] < b[3]); });
        const inB = (x, y, b) => x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3];
        const at = (k) => things.filter(([, b]) => inB(hit.tip[0] + hit.dir[0] * k, hit.tip[1] + hit.dir[1] * k, b)).sort((p, q) => area(p[1]) - area(q[1]));
        let gap = 0, t_ = null; for (; gap <= 200; gap += 2) { const l = at(gap); if (l.length) { t_ = l[l.length - 1]; break; } }       // the outer panel it enters
        if (t_) {
          const [e, b] = t_; let depth = 0; if (!gap) while (depth < 2000 && inB(hit.tip[0] - hit.dir[0] * depth, hit.tip[1] - hit.dir[1] * depth, b)) depth += 2;
          o.target = { part: name(e), src: mediaSet.has(e) ? srcOf(e) : "", outline: outl.some((q) => q.el === e) && bgOf(e) < .6 && !media.some((m) => e.contains(m)), box: b, gap, depth };
          if (!gap) { const bx = hit.tip[0] - hit.dir[0] * hit.size * .45, by = hit.tip[1] - hit.dir[1] * hit.size * .45, s_ = document.elementsFromPoint(bx, by), a = s_.indexOf(hit.head), z = s_.indexOf(e); o.under = z >= 0 && a > z; }
        }
        const lt = texts.filter((x, j) => tr[j][N][0] > .5).flatMap((x) => lines(x).map((l) => [x, l])).map(([x, l]) => [x, Math.hypot(Math.max(l[0] - hit.tip[0], 0, hit.tip[0] - l[2]), Math.max(l[1] - hit.tip[1], 0, hit.tip[1] - l[3])), l[3] - l[1]]).sort((p, q) => p[1] - q[1])[0];
        if (lt) o.text = { text: lt[0].text.slice(0, 40), gap: r1(lt[1]), line_h: r1(lt[2]) };
        out.arrows.push(o);
      }
    }

    // cards with nothing on them: a panel that is up while everything it carries is still hidden
    out.cards = [];
    cards.forEach((e, i) => {
      const inT = texts.map((x, j) => (e !== x.el && e.contains(x.el) ? j : -1)).filter((j) => j >= 0), inM = media.map((m, j) => (e.contains(m) ? j : -1)).filter((j) => j >= 0);
      const mx = Math.max(...kr[i].map((r) => (r[1] ? area(inter(r[1], [0, 0, W, H])) : 0))) / (W * H);
      if (mx < .06 || mx > .9 || !(inT.length + inM.length)) return;
      let run = 0, best = 0, at = 0;
      T.forEach((t, k) => { const up_ = kr[i][k][1] && kr[i][k][0] > .7 && area(inter(kr[i][k][1], [0, 0, W, H])) > .05 * W * H, has = inT.some((j) => tr[j][k][0] > .3) || inM.some((j) => mr[j][k][0] > .3); run = up_ && !has ? run + (k ? T[k] - T[k - 1] : 0) : 0; if (run > best) { best = run; at = t; } });
      const b = kr[i].find((r) => r[1] && r[0] > .7); out.cards.push({ part: name(e), share: r1(mx * 100) / 100, box: b ? b[1] : null, empty: r1(best * 100) / 100, empty_until: at });
    });

    // what stands turned: the longest stretch in which it neither turns nor travels
    out.turned = [];
    for (const x of TURN.values()) {
      const e = x.e;
      let best = null, k0 = 0; const q = x.row;
      for (let k = 1; k <= q.length; k++) {
        const dt = k < q.length ? q[k][0] - q[k - 1][0] : 9;
        if (dt < .2 && Math.abs(q[k][1] - q[k0][1]) < .3 && Math.hypot(q[k][2] - q[k - 1][2], q[k][3] - q[k - 1][3]) < 45 * dt) continue;
        const long = q[k - 1][0] - q[k0][0]; if (!best || long > best[0]) best = [long, k0, k - 1]; k0 = k;
      }
      if (!best || best[0] < .3 || Math.abs(q[best[1]][1]) < .3) continue;
      const names = up(e).map((p) => p.dataset && p.dataset.part).filter(Boolean);
      out.turned.push({ part: name(e), names, kind: x.kind, what: x.what, turn: Math.round(q[best[1]][1] * 100) / 100, t0: r1(q[best[1]][0] * 100) / 100, t1: r1(q[best[2]][0] * 100) / 100, box: q[best[1]][4] });
    }
    out.states = states.map(([t, now]) => [r1(t * 100) / 100, now]);
    // what fills the frame, as runs
    out.tops = [];
    for (const [t, k, c, , stays] of tops) { const p = out.tops[out.tops.length - 1]; if (p && p.key === k) { p.t1 = t; p.n = Math.max(p.n, c); } else { if (p && stays) p.stays = 1; out.tops.push({ key: k, t0: t, t1: t, n: c }); } }
    for (let i = 1; i < out.tops.length; i++) out.tops[i].t0 = out.tops[i - 1].t1 = (out.tops[i].t0 + out.tops[i - 1].t1) / 2;   // between two samples
    if (out.tops.length) out.tops[out.tops.length - 1].t1 = dur;
    if (out.texts.length) { seek(T[N]); memo = new Map(); texts.forEach((x) => { const o = out.texts.find((q) => q.i === texts.indexOf(x)); if (o) o.end_blur = r1(blurOf(x.el)); }); }
    out.ms = Math.round(performance.now() - T0);
    out.moves_out = r1(Math.max(0, ...media.map((e, i) => (mr[i][N][1] && mr[i][N][0] > .4 && area(inter(mr[i][N][1], [0, 0, W, H])) > .25 * W * H ? tailV(mr[i]) : 0))));
    return out;
  };
})();
