// runs inside a page that holds one scene (scene_clock.py): window.__sceneEvents(id, lead, fps) -> what happens in it and when, in seconds of the shot.
// It steps through the scene's own timeline and reads the page, no picture is made. Kinds:
//   text     letters or words that are uncovered, a counter that runs        marker   a wipe, a bar or a drawn line that grows
//   move     a big layer that is moved fast after a rest: the camera goes on
//   effect   something painted over the whole picture (a burst, a glitch)
//   part     a named layer (data-part) that comes into the picture           clip     a further footage window
// A heavy page is read in bigger steps (2, 3, ... frames) so that it takes about `limit` ms, not minutes; the answer then says `step`.
// on = it begins, done = it is complete, off = it goes, is moved away fast or leaves the frame after that (null: it stays).
(() => {
  const W = 1920, H = 1080;
  window.__sceneEvents = async (id, lead, fps, limit = 8000) => {
    try { await document.fonts.ready; } catch {}
    await Promise.all(Array.from(document.images).map((i) => (i.complete ? 0 : new Promise((r) => { i.onload = i.onerror = r; setTimeout(r, 1500); }))));
    const root = document.getElementById(id + "-canvas") || document.querySelector("[data-composition-id]");
    const tl = (window.__timelines || {})[id] || Object.values(window.__timelines || {})[0];
    if (!root || !tl) return { error: "no timeline" };
    const dur = +root.dataset.duration || tl.duration(), N = Math.round(dur * fps);
    const skip = "defs,script,style,mask,clipPath,filter,title,desc";
    const twin = root.querySelector('[data-part="twin"]');                       // the change of picture itself is no event of the scene
    let memo;
    const seen = (e) => {                                                        // how much of it shows: opacity, visibility and wipes of all its parents
      if (!e || e === root || e === twin) return 1;
      if (memo.has(e)) return memo.get(e);
      const c = getComputedStyle(e);
      let v = c.display === "none" ? 0 : seen(e.parentElement) * parseFloat(c.opacity);
      if (v > 0 && c.clipPath.startsWith("inset(")) v *= open(c.clipPath, e) > .005 ? 1 : 0;
      memo.set(e, v);
      return v;
    };
    const open = (s, e) => {                                                     // the open share of an inset() wipe, in % or in px of the element
      const m = s.slice(6, -1).split(" round ")[0].trim().split(/\s+/), q = [m[0], m[1] ?? m[0], m[2] ?? m[0], m[3] ?? m[1] ?? m[0]].map((x, i) => (x.endsWith("%") ? parseFloat(x) / 100 : x.endsWith("px") && parseFloat(x) ? parseFloat(x) / Math.max(1, (i % 2 ? e.offsetWidth : e.offsetHeight) || 1e9) : 0));
      return Math.max(0, 1 - Math.max(0, q[0]) - Math.max(0, q[2])) * Math.max(0, 1 - Math.max(0, q[1]) - Math.max(0, q[3]));
    };
    const shows = (e) => (getComputedStyle(e).visibility === "hidden" ? 0 : seen(e));
    const block = (n) => { let p = n.parentElement; const t = p.closest("text"); if (t) return t; while (p !== root && getComputedStyle(p).display.startsWith("inline")) p = p.parentElement; return p; };
    const named = (e) => { for (let p = e; p && p !== root; p = p.parentElement) if (p.dataset && p.dataset.part) return p.dataset.part; return ""; };
    const middle = (e) => { const r = e.getBoundingClientRect(); return [(r.left + r.right) / 2, (r.top + r.bottom) / 2, r.width, r.height]; };
    // canvases: from here on nothing is painted, what they are told to paint is written down as a number (painting took 40 s in one scene)
    const inks = new Map(), ink = (g, ...a) => {
      let o = inks.get(g.canvas); if (!o) inks.set(g.canvas, (o = { now: 0, hash: 0, told: false }));
      o.told = true;
      for (const v of a) {
        if (typeof v === "number") o.now = (Math.imul(o.now, 31) + Math.round(v * 4)) | 0;
        else if (typeof v === "string") for (let i = 0; i < v.length; i++) o.now = (Math.imul(o.now, 31) + v.charCodeAt(i)) | 0;
        else if (v && v.data) for (let i = 3; i < v.data.length; i += 404) o.now = (Math.imul(o.now, 31) + v.data[i]) | 0;
      }
    };
    const P = CanvasRenderingContext2D.prototype;
    for (const m of ["moveTo", "lineTo", "arc", "arcTo", "ellipse", "rect", "roundRect", "bezierCurveTo", "quadraticCurveTo", "fill", "stroke", "fillRect", "strokeRect", "fillText", "strokeText", "drawImage", "putImageData"])
      P[m] = function (...a) { const t = this.getTransform(); ink(this, m, this.globalAlpha, t.a, t.b, t.e, t.f, ...a); };
    for (const C of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) if (C) for (const m of ["drawArrays", "drawElements", "drawArraysInstanced", "drawElementsInstanced"]) C.prototype[m] = function () {};
    const look = (c) => { const o = inks.get(c); if (o && o.told) { o.hash = o.now; o.now = 0; o.told = false; } return o ? o.hash : 0; };

    const began = performance.now(), things = new Map();                                                    // element -> {kind, rows: [[share, state, x, y, w, h]]}
    const row = (e, kind, k, share, state, at) => {
      let o = things.get(e);
      if (!o) things.set(e, (o = { e, kind, rows: [], first: k }));
      o.rows[k] = [share, state, ...at];
    };
    // first round, nothing is measured: which elements does the scene touch at all? Only those are read in the second
    const touched = new Set(), eye = new MutationObserver(() => {}), told = () => { for (const m of eye.takeRecords()) touched.add(m.target); };
    eye.observe(root, { attributes: true, subtree: true });
    for (let k = 0, d = 1; k <= N; k += d) { tl.time(Math.min(k / fps, dur - 1e-4)); told(); if (d === 1 && performance.now() - began > limit / 4) d = Math.max(2, Math.ceil((N - k) / Math.max(1, k))); }
    eye.disconnect(); inks.clear();
    const all = Array.from(root.querySelectorAll("*")).filter((e) => e !== twin && !e.closest(skip) && (touched.has(e) || e.dataset?.part || e.tagName === "CANVAS" || e.tagName === "VIDEO"));
    let step = 1, from = performance.now();
    const at = [];
    for (let k = 0; k <= N; k = k < N ? Math.min(N, k + step) : N + 1) {
      if (at.length === 3) step = Math.max(1, Math.ceil(((performance.now() - from) / 3) * N / limit));       // what three frames cost, for the whole scene
      if (performance.now() - began > 2.5 * limit) return { error: `too heavy: one moment takes ${Math.round((performance.now() - from) / Math.max(1, at.length))} ms` };
      at.push(k);
      tl.time(Math.min(k / fps, dur - 1e-4));
      memo = new Map();
      // ---- text, by block: the share of its letters that can be seen
      const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), B = new Map();
      let last = null;
      for (let n = tw.nextNode(); n; n = tw.nextNode()) {
        const s = n.nodeValue.replace(/[\s\u00a0\u200b]/g, "");
        if (!s && n.nodeValue && last) last.txt += " ";
        if (!s || n.parentElement.closest(skip)) continue;
        const b = block(n), o = B.get(b) || { all: 0, on: 0, txt: "" }, v = shows(n.parentElement), m = getComputedStyle(n.parentElement);
        o.all += s.length; o.on += s.length * v; o.txt += n.nodeValue; if (m.webkitMaskPosition && v > 0) o.mask = m.webkitMaskPosition;
        B.set(b, (last = o));
      }
      for (const [b, o] of B) row(b, "text", k, o.on / o.all, o.txt.replace(/\s+/g, " ").trim(), middle(b));
      // ---- wipes, bars, drawn lines, painted canvases, named layers, footage windows
      for (const e of all) {
        if (things.get(e)?.kind === "text") continue;
        const tag = e.tagName.toLowerCase();
        if (tag === "video") { if (+e.dataset.start > .02) row(e, "clip", k, shows(e) > .5 ? 1 : 0, "", [0, 0, 1, 1]); continue; }
        const c = getComputedStyle(e);
        if (tag === "canvas") { const h = look(e); row(e, "marker", k, h && shows(e) > .3 ? 1 : 0, h, middle(e)); }
        else if (tag === "path" || tag === "line" || tag === "polyline") {
          const q = middle(e), dash = parseFloat(c.strokeDasharray), drawn = q[2] + q[3] > 3 && !(dash > 0 && Math.abs(parseFloat(c.strokeDashoffset)) >= dash - .001);
          row(e, "marker", k, drawn ? shows(e) : 0, ["d", "points", "x1", "y1", "x2", "y2"].map((n) => e.getAttribute(n) || "").join(" ").slice(0, 4000) + c.strokeDashoffset, q);
        }
        else if (c.clipPath.startsWith("inset(") && !e.closest("[data-moves]") && !e.dataset.part?.match(/^cam|^pg$|^page$/)) row(e, "marker", k, shows(e) > 0 ? open(c.clipPath, e) : 0, "", middle(e));
        else if (!e.childElementCount && !e.textContent.trim() && /rgba?\(/.test(c.backgroundColor) && !/, 0\)$/.test(c.backgroundColor) && e.offsetHeight < 260 && e.offsetHeight > 2) { const q = middle(e); row(e, "bar", k, q[2] > 2 && q[3] > .5 ? shows(e) : 0, e.offsetWidth + "|" + (/scale/.test(e.style.transform) ? e.style.transform : ""), q); }
        if (e.dataset.part && !things.has(e)) row(e, "part", k, 0, "", middle(e));
        const o = things.get(e);
        if (o && o.kind === "part") { const q = middle(e); row(e, "part", k, shows(e) > .5 && q[2] > 3 && q[3] > 3 && q[0] + q[2] / 2 > 20 && q[0] - q[2] / 2 < W - 20 && q[1] + q[3] / 2 > 20 && q[1] - q[3] / 2 < H - 20 ? 1 : 0, "", q); }
      }
    }
    if (step > 1) for (const o of things.values()) for (let i = 1; i < at.length; i++) {                      // between two steps: what was, on its way to what comes
      const p = at[i - 1], q = at[i], a = o.rows[p], b = o.rows[q] || a;
      if (a) for (let k = p + 1; k < q; k++) o.rows[k] = [a[0], a[1], ...[2, 3, 4, 5].map((n) => a[n] + (b[n] - a[n]) * (k - p) / (q - p))];
    }
    // ---- from the rows to events
    const out = [], big = [], T = (k) => Math.round((k / fps - lead) * 1000) / 1000, lead_k = Math.round(lead * fps);
    for (const o of things.values()) {
      const R = Array.from({ length: N + 1 }, (_, k) => o.rows[k] || [0, "", 0, 0, 0, 0]), canvas = o.e.tagName === "CANVAS", line = o.kind === "text" || o.kind === "marker";
      const top = Math.max(...R.map((r) => r[0]));
      if (top < .25) continue;
      const on = R.findIndex((r) => r[0] > .02 * top), speed = (k) => Math.hypot(R[k][2] - R[k - 1][2], R[k][3] - R[k - 1][3]) * fps;
      let done = R.findIndex((r) => r[0] >= .97 * top);
      if (canvas && R[on][4] * R[on][5] > .4 * W * H) { o.kind = "effect"; big.push(on); }                        // painted over the whole picture: a ground, a burst, a glitch
      if (o.kind !== "part" && o.kind !== "clip") {                              // it is complete when its line, its width or its number changes no more
        let last = -1, moves = 0;
        for (let k = Math.max(1, on + 1); k <= N; k++) if (R[k][1] !== R[k - 1][1] && R[k][0] > .02 * top && R[k - 1][0] > .02 * top) { last = k; moves++; }
        if (moves > 1 || (moves && o.kind === "text")) {
          if (o.kind === "effect" && on > lead_k + 3) done = on;                 // it goes on moving to the end, but it begins at a moment of the scene
          else if (o.kind !== "text" && (last > N - 3 || on <= lead_k + 2 && last > N - 14 && moves > .6 * (N - on))) continue;      // it never stands still: a ground, no event
          else done = Math.max(done, last);
        } else if (o.kind === "bar") continue;
      }
      if (on <= lead_k && done <= lead_k + 1) continue;                          // it is there when the scene begins
      if (o.kind === "part" && on <= lead_k) continue;
      const flew = line && on < N && speed(on + 1) > 420;
      if (flew) { let k = done; while (k < N && k < done + 1.5 * fps && Math.max(speed(k + 1), k + 2 <= N ? speed(k + 2) : 0) > 250) k++; if (k < N) done = k; }      // it flies in: complete when it has landed
      let off = null, edge = false;
      for (let k = done + 1; k <= N; k++) {
        const b = R[k];
        const out = b[2] < 0 || b[2] > W || b[3] < 0 || b[3] > H;
        const back = line && !out && b[0] < .6 * top ? R.findIndex((r, j) => j > k && j <= k + .4 * fps && r[0] >= .97 * top && r[1] === R[done][1] && Math.hypot(r[2] - R[done][2], r[3] - R[done][3]) < 60) : -1;
        if (back > 0) { k = back; continue; }                                    // it blinks: a display, a lamp. It is still there
        if (line && !out && b[0] >= .6 * top && speed(k) > 420) {                // a push of the camera of some frames: the words stand again at once, nearly where they were
          let j = k; while (j < N && j < k + .2 * fps && speed(j + 1) > 250) j++;
          const r = R[j], was = R[k - 1];
          if (j < N && speed(j + 1) <= 250 && r[0] >= .6 * top && Math.hypot(r[2] - was[2], r[3] - was[3]) < .12 * W && r[2] > 0 && r[2] < W && r[3] > 0 && r[3] < H) { k = j; continue; }
        }
        if (b[0] < .6 * top || line && (speed(k) > 420 || out)) { off = k; edge = flew && out && k < done + 4; break; }
      }
      if (edge) continue;                                                        // the camera only brushes past it
      if (canvas && off !== null && off - done < 8) continue;                    // painted and gone at once: an effect
      const r = R[Math.min(N, done)], text = String(o.kind === "text" ? r[1] : /[^\W\d_]{2}/.test(o.e.dataset?.mark || "") ? o.e.dataset.mark : o.kind === "marker" && o.e instanceof HTMLElement && !canvas ? o.e.textContent.replace(/\s+/g, " ").trim() : ""), label = /[^\W\d_]{2}|\d{2}|\d.*%/.test(text) || o.kind === "text" ? text : "";
      if (o.kind === "text" && label.replace(/\s/g, "").length < 2) continue;                       // one letter that is moved by itself
      if (o.kind !== "clip" && (r[2] + r[4] / 2 < 0 || r[2] - r[4] / 2 > W || r[3] + r[5] / 2 < 0 || r[3] - r[5] / 2 > H)) continue;      // outside the frame
      out.push({ e: o.e, at: [done, off ?? N, r], kind: o.kind === "bar" ? "marker" : o.kind, part: named(o.e), text: label.slice(0, 90), on: T(on), done: T(done), off: off === null ? null : T(off), n: label.replace(/\s/g, "").length, w: Math.round(r[4]), h: Math.round(r[5]) });
    }
    // ---- a big layer that is moved fast after a rest: the camera goes on, a page glides (a sound may hang on it)
    const go = [];
    for (const o of things.values()) if (o.kind === "part") {
      const R = Array.from({ length: N + 1 }, (_, k) => o.rows[k] || [0, "", 0, 0, 0, 0]), v = (k) => (k < 1 || k > N || !R[k][0] || !R[k - 1][0] ? 0 : (Math.hypot(R[k][2] - R[k - 1][2], R[k][3] - R[k - 1][3]) + Math.abs(R[k][4] - R[k - 1][4]) / 2) * fps);
      for (let k = lead_k + 4; k <= N; k++) if (v(k) > 350 && R[k][4] * R[k][5] > .25 * W * H) {
        let a = k, b = k, top = v(k);
        while (b < N && v(b + 1) > .2 * top) { b++; top = Math.max(top, v(b)); }
        while (a > 1 && v(a - 1) > .12 * top) a--;
        if (a > lead_k + 3 && b < N && !go.some((g) => Math.abs(g.a - a) < 6)) go.push({ a, b, o });
        k = b + 1;
      }
    }
    for (const g of go) out.push({ kind: "move", part: named(g.o.e), text: "", on: T(g.a), done: T(g.b), off: null, n: 0, w: 0, h: 0, at: [g.b, N] });
    // ---- something is laid over a complete text or marker: at two of three points of it another picture or a card is on top
    const st = document.createElement("style"); st.textContent = "*{pointer-events:auto!important}"; document.head.appendChild(st);
    const solid = (e) => { const c = getComputedStyle(e), a = /rgba\([^)]*,\s*([\d.]+)\)/.exec(c.backgroundColor); return (e.tagName === "CANVAS" ? inks.has(e) : ["IMG", "VIDEO"].includes(e.tagName) || (/^rgb\(/.test(c.backgroundColor) || a && +a[1] > .5)) && shows(e) > .5; };
    const over = (e) => { const r = e.getBoundingClientRect(); return [.25, .5, .75].map((f) => { const p = document.elementFromPoint(r.left + r.width * f, r.top + r.height / 2); return !p || p === root || p.contains(e) || e.contains(p) || e.parentElement.contains(p) || !solid(p) ? null : p; }); };
    for (const x of out) if (x.kind === "text" || x.kind === "marker") {
      const [a, b] = x.at;
      let was = null;
      if (performance.now() - began > 2 * limit) break;
      const cv = big.find((k) => k > a + 1 && k < b);                            // a canvas over the whole picture that begins to paint: a burst, a page that curls
      if (cv && cv < a + .7 * fps) { x.off = T(cv); x.under = true; continue; }
      for (let k = a; k < Math.min(b, a + .7 * fps); k += 3) {
        tl.time(Math.min(k / fps, dur - 1e-4)); memo = new Map();
        const now = over(x.e);
        if (was && now.filter((p, i) => p && p !== was[i]).length > 1) { x.off = T(k); x.under = true; break; }
        was = was || now;
      }
    }
    // the pale tip of a pen that runs before its marker and is gone when it stands: one event, the marker's
    const tip = (x) => x.kind === "marker" && x.off !== null && out.some((y) => y !== x && y.kind === "marker" && (y.e === x.e.nextElementSibling || y.e === x.e.previousElementSibling) && Math.abs(y.on - x.on) < .15 && x.off <= y.done + .15 && (y.off === null || y.off > x.off));
    const kept = out.filter((x) => !tip(x));
    // where a text or a marker lies on the 1920x1080 picture when it is complete (box) and just before it leaves (box_end): what the frame cuts can be read from it
    const ink_box = (e, text) => { let r = e.getBoundingClientRect(); if (text) { const g = document.createRange(); g.selectNodeContents(e); const q = g.getBoundingClientRect(); if (q.width > 1) r = q; } return [r.left, r.top, r.right, r.bottom].map(Math.round); };
    const asks = kept.filter((x) => x.kind === "text" || x.kind === "marker").flatMap((x) => [[x.at[0], "box", x], [Math.max(x.at[0], (x.off === null ? N : Math.min(N, Math.round((x.off + lead) * fps))) - 1), "box_end", x]]).sort((x, y) => x[0] - y[0]);
    let here = -1;
    for (const [k, name, x] of asks) {
      if (performance.now() - began > 2.2 * limit) break;
      if (k !== here) tl.time(Math.min((here = k) / fps, dur - 1e-4));
      x[name] = ink_box(x.e, x.kind === "text");
    }
    for (const x of kept) { delete x.e; delete x.at; }
    return { events: kept, step, ms: Math.round(performance.now() - began) };
  };
})();
