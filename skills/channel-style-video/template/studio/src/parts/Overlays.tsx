// Graphics drawn above the footage: kinetic text, section titles, lower thirds, counters, highlights (circle / box /
// arrow / underline), stickers, headline cards, numbered lists, subscribe button. Each overlay is mounted in its own
// <Sequence>, so frame 0 = the overlay's first frame. Styles come from the theme unless the overlay overrides them.
import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme, clamp, easeOut, font, fitSize, k01, shadowCss, strokeCss, accentPieces, stripAccents, posXY } from "./theme";
import { AnalogView, ANALOG_TYPES } from "./Analog";

export type OverlayT = { id: string; type: string; from_: number; dur: number; [k: string]: any };

const outK = (f: number, dur: number, d = 6) => interpolate(f, [dur - d, dur], [1, 0], clamp);

// ---------------------------------------------------------------- kinetic text
const TextO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const t = { ...th.text, ...(o.style ?? {}) };
  const tf = font(o.font ?? t.font);
  const upper = o.upper ?? t.upper;
  const raw = String(o.text ?? "");
  const lines = raw.split("\n");
  const plain = lines.map((l) => (upper ? stripAccents(l).toUpperCase() : stripAccents(l)));
  const size = fitSize(plain, (o.size ?? t.size) * u, W * (o.maxW ?? t.maxW), tf);
  const [cx, cy] = posXY(o.pos, W, H);
  const anim = o.anim ?? t.anim;
  const out = o.hold ? 1 : outK(f, o.dur, 5);
  let op = 1, sc = 1, ty = 0, blur = 0, rot = o.rotate ?? 0;
  if (anim === "pop") { const k = spring({ frame: f, fps, config: { damping: 12, stiffness: 200, mass: 0.6 } }); sc = 0.5 + 0.5 * k; op = Math.min(1, k * 1.6); }
  else if (anim === "stamp") { const k = k01(f, 0, 5, Easing.out(Easing.cubic)); sc = 2.2 - 1.2 * k; blur = (1 - k) * 10; op = k; }
  else if (anim === "slide") { const k = k01(f, 0, 9); ty = (1 - k) * 60 * u; op = k; }
  else if (anim === "fade") { op = k01(f, 0, 8); }
  const totalChars = plain.join("").length;
  const typeEnd = Math.max(6, Math.min(o.dur * 0.6, totalChars * 1.5));
  const allWords = plain.join(" ").split(/\s+/).length;
  let charSeen = 0, wordSeen = 0;
  const boxSt = "box" in o ? o.box : t.box;      // "box": null on the overlay = no box even when the theme has one
  const strokeW = o.strokeW ?? t.strokeW;
  const color = o.color ?? t.color, accent = o.accent ?? t.accent;
  // accentFont: the *accent* words in a different font (e.g. a serif line with one heavy red word)
  const af = (o.accentFont ?? (t as any).accentFont) ? font(o.accentFont ?? (t as any).accentFont) : null;
  const aScale = o.accentScale ?? (t as any).accentScale ?? 1;
  const acc = (on: boolean): React.CSSProperties => (on ? { color: accent, ...(af ?? {}), ...(aScale !== 1 ? { fontSize: size * aScale, lineHeight: 1 } : {}) } : {});
  return (
    <AbsoluteFill style={{ opacity: op * out, pointerEvents: "none" }}>
      <div style={{
        position: "absolute", left: cx, top: cy, transform: `translate(-50%, -50%) translateY(${ty}px) rotate(${rot}deg) scale(${sc.toFixed(4)})`,
        filter: blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : undefined, textAlign: o.align ?? "center", whiteSpace: "pre",
        ...tf, fontSize: size, lineHeight: t.lineHeight, color, textShadow: boxSt ? undefined : shadowCss(o.shadow ?? t.shadow, u),
        ...strokeCss(o.stroke ?? t.stroke, strokeW, u), letterSpacing: o.spacing ? o.spacing * u : undefined,
        background: boxSt ? hexA(boxSt.color, boxSt.opacity) : undefined, padding: boxSt ? `${boxSt.pad * u * 0.5}px ${boxSt.pad * u}px` : undefined,
        borderRadius: boxSt ? boxSt.radius * u : undefined,
        boxShadow: boxSt && (o.glow ?? (t as any).glow) ? `0 0 ${50 * u}px rgba(255,255,255,0.35)` : undefined,
      }}>
        {lines.map((ln, i) => (
          <div key={i}>
            {accentPieces(upper ? ln.toUpperCase() : ln).map((p, j) => {
              if (anim === "type") {
                const chars = p.t.split("");
                return <span key={j} style={acc(p.accent)}>{chars.map((c, q) => {
                  const idx = charSeen++;
                  const fi = (idx / Math.max(1, totalChars)) * typeEnd;
                  return <span key={q} style={{ opacity: f >= fi ? 1 : 0 }}>{c}</span>;
                })}</span>;
              }
              if (anim === "words") {
                const ws = p.t.split(/(\s+)/);
                return <span key={j} style={acc(p.accent)}>{ws.map((w, q) => {
                  if (/^\s+$/.test(w) || !w) return <span key={q}>{w}</span>;
                  const idx = wordSeen++;
                  const fi = Array.isArray(o.wordF) && o.wordF[idx] !== undefined ? o.wordF[idx] : (idx / Math.max(1, allWords)) * Math.min(o.dur * 0.5, allWords * 6);
                  const k = k01(f, fi, fi + 5);
                  return <span key={q} style={{ display: "inline-block", opacity: k, transform: `translateY(${((1 - k) * 18 * u).toFixed(1)}px) scale(${(0.8 + 0.2 * k).toFixed(3)})` }}>{w}</span>;
                })}</span>;
              }
              return <span key={j} style={acc(p.accent)}>{p.t}</span>;
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

function hexA(c: string, a: number) {
  if (!c) return undefined;
  if (c.startsWith("#") && (c.length === 7 || c.length === 4)) {
    const h = c.length === 4 ? c.slice(1).split("").map((x) => x + x).join("") : c.slice(1);
    const n = parseInt(h, 16);
    return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
  }
  return c;
}

// ---------------------------------------------------------------- section title (over footage)
const TitleO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const t = { ...th.title, ...(o.style ?? {}) };
  const tf = font(t.font);
  const txt = t.upper ? stripAccents(String(o.text ?? "")).toUpperCase() : stripAccents(String(o.text ?? ""));
  const k = k01(f, 0, 10), ks = k01(f, 6, 16), out = outK(f, o.dur, 7);
  const st = o.variant ?? t.style;
  if (st === "kicker") {
    // documentary name card: KICKER (small, spaced, accent) / BIG NAME / accent rule / sub line, on a soft dark glow; blurs in and out
    const nf = font(t.nameFont);
    const name = String(o.text ?? "").toUpperCase();
    const nsize = fitSize([name], t.nameSize * u, W * 0.8, nf, t.nameSpacing * t.nameSize * u);
    const kin = k01(f, 0, 14), kout = interpolate(f, [o.dur - 9, o.dur], [0, 1], clamp);
    const blur = (1 - kin) * 18 * u + kout * 14 * u;
    const nameW = Math.min(W * 0.84, name.length * nsize * 0.46);
    return (
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", opacity: Math.min(kin * 1.4, 1) * (1 - kout) }}>
        <div style={{ position: "absolute", width: nameW * 1.35, height: nsize * 2.1, borderRadius: "50%", background: t.backing, filter: `blur(${48 * u}px)` }} />
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", filter: blur > 0.4 ? `blur(${blur.toFixed(1)}px)` : undefined, transform: `scale(${(1.06 - 0.06 * kin + 0.04 * kout).toFixed(4)})` }}>
          {o.kicker ? <div style={{ ...font(t.kickerFont), fontSize: t.kickerSize * u, color: t.kickerColor, letterSpacing: `${t.kickerSpacing}em`, marginBottom: -4 * u, textShadow: shadowCss(true, u) }}>{String(o.kicker).toUpperCase()}</div> : null}
          <div style={{ ...nf, fontSize: nsize, color: t.color, letterSpacing: `${t.nameSpacing}em`, lineHeight: 1, textShadow: `0 0 ${30 * u}px rgba(0,0,0,0.55), 0 ${4 * u}px ${10 * u}px rgba(0,0,0,0.6)` }}>{name}</div>
          <div style={{ width: Math.min(nameW * 1.08, W * 0.5) * k01(f, 4, 18), height: 3 * u, background: `linear-gradient(90deg, transparent, ${t.kickerColor} 12%, ${t.kickerColor} 88%, transparent)`, margin: `${6 * u}px 0 ${8 * u}px` }} />
          {o.sub ? <div style={{ ...font(t.subFont), fontSize: t.subSize * u, color: "#ffffff", textShadow: shadowCss(true, u) }}>{o.sub}</div> : null}
        </div>
      </AbsoluteFill>
    );
  }
  if (st === "band") {
    const size = fitSize([txt], t.size * 0.8 * u, W * 0.8, tf);
    return (
      <AbsoluteFill style={{ justifyContent: "center", opacity: out }}>
        <div style={{ background: t.bg, width: "100%", padding: `${24 * u}px 0`, transform: `scaleY(${k.toFixed(3)})`, textAlign: "center" }}>
          {o.num ? <span style={{ ...tf, fontSize: size * 0.8, color: t.accent, marginRight: 24 * u }}>{o.num}</span> : null}
          <span style={{ ...tf, fontSize: size, color: t.color }}>{txt}</span>
          {o.sub ? <div style={{ ...font(t.subFont), fontSize: t.subSize * u, color: t.subColor, opacity: ks }}>{o.sub}</div> : null}
        </div>
      </AbsoluteFill>
    );
  }
  if (st === "corner") {
    const size = fitSize([txt], t.size * 0.5 * u, W * 0.45, tf);
    return (
      <div style={{ position: "absolute", left: 60 * u, top: 60 * u, opacity: out, transform: `translateX(${((1 - k) * -80 * u).toFixed(1)}px)` }}>
        {o.num ? <div style={{ ...tf, fontSize: size * 0.8, color: t.accent }}>{o.num}</div> : null}
        <div style={{ ...tf, fontSize: size, color: t.color, background: t.bg, padding: `${6 * u}px ${16 * u}px` }}>{txt}</div>
      </div>
    );
  }
  if (st === "number") {
    const size = fitSize([txt], t.size * 0.75 * u, W * 0.7, tf);
    return (
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", opacity: out }}>
        <div style={{ ...tf, fontSize: size * 2.4, color: t.accent, lineHeight: 0.9, textShadow: shadowCss(true, u), transform: `scale(${(1.6 - 0.6 * k).toFixed(3)})`, opacity: k }}>{o.num ?? ""}</div>
        <div style={{ ...tf, fontSize: size, color: t.color, textShadow: shadowCss(true, u), opacity: ks, transform: `translateY(${((1 - ks) * 30 * u).toFixed(1)}px)` }}>{txt}</div>
      </AbsoluteFill>
    );
  }
  if (st === "underline") {
    const size = fitSize([txt], t.size * 0.7 * u, W * 0.8, tf);
    return (
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", opacity: out }}>
        <div style={{ ...tf, fontSize: size, color: t.color, textShadow: shadowCss(true, u), opacity: k }}>{txt}</div>
        <div style={{ height: 8 * u, width: `${(ks * Math.min(W * 0.7, txt.length * size * 0.55)).toFixed(0)}px`, background: t.accent, marginTop: 10 * u }} />
      </AbsoluteFill>
    );
  }
  const size = fitSize([txt], t.size * u, W * 0.86, tf);
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", flexDirection: "column", opacity: out, background: `rgba(0,0,0,${(0.35 * k).toFixed(3)})` }}>
      {o.num ? <div style={{ ...tf, fontSize: size * 0.55, color: t.accent, opacity: k, textShadow: shadowCss(true, u) }}>{o.num}</div> : null}
      <div style={{ ...tf, fontSize: size, color: t.color, textShadow: shadowCss(true, u), opacity: k, transform: `scale(${(0.9 + 0.1 * k).toFixed(3)})` }}>{txt}</div>
      {o.sub ? <div style={{ ...font(t.subFont), fontSize: t.subSize * u, color: t.subColor, opacity: ks, marginTop: 12 * u }}>{o.sub}</div> : null}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- lower third (name / place / date label)
const LowerO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const l = { ...th.lower, ...(o.style ?? {}) };
  const tf = font(l.font);
  const k = k01(f, 0, 9), ks = k01(f, 5, 13), out = outK(f, o.dur, 7);
  const right = o.side === "right";
  const x = right ? { right: 80 * u } : { left: 80 * u };
  // default: just above the caption line so the two never collide
  const capY = th.captions.mode === "none" ? 0.86 : th.captions.y;
  const y = (o.y ?? Math.min(0.72, capY - 0.2)) * H;
  const st = o.variant ?? l.style;
  const size = fitSize([String(o.text ?? "")], l.size * u, W * 0.6, tf);
  if (st === "underline") {
    return (
      <div style={{ position: "absolute", top: y, ...x, opacity: out }}>
        <div style={{ ...tf, fontSize: size, color: l.color, textShadow: shadowCss(true, u), opacity: k }}>{o.text}</div>
        <div style={{ height: 5 * u, background: l.bg, width: `${(k * 100).toFixed(1)}%` }} />
        {o.sub ? <div style={{ ...font(th.title.subFont), fontSize: size * 0.62, color: l.sub, opacity: ks, marginTop: 6 * u, textShadow: shadowCss(true, u) }}>{o.sub}</div> : null}
      </div>
    );
  }
  if (st === "tag") {
    return (
      <div style={{ position: "absolute", top: y, ...x, opacity: out, transform: `translateX(${((1 - k) * (right ? 60 : -60) * u).toFixed(1)}px)`, display: "flex", flexDirection: "column", alignItems: right ? "flex-end" : "flex-start" }}>
        <div style={{ ...tf, fontSize: size, color: l.color, background: l.bg, padding: `${6 * u}px ${18 * u}px`, borderRadius: 6 * u }}>{o.text}</div>
        {o.sub ? <div style={{ ...font(th.title.subFont), fontSize: size * 0.6, color: l.sub, background: l.subBg, padding: `${4 * u}px ${14 * u}px`, opacity: ks, marginTop: 4 * u, borderRadius: 4 * u }}>{o.sub}</div> : null}
      </div>
    );
  }
  // bar: coloured accent bar + text block that wipes in
  return (
    <div style={{ position: "absolute", top: y, ...x, opacity: out, display: "flex", alignItems: "stretch", flexDirection: right ? "row-reverse" : "row" }}>
      <div style={{ width: 10 * u, background: l.bg, transform: `scaleY(${k.toFixed(3)})` }} />
      <div style={{ overflow: "hidden", clipPath: `inset(0 ${((1 - k) * 100).toFixed(1)}% 0 0)`, background: "rgba(0,0,0,0.62)", padding: `${10 * u}px ${22 * u}px` }}>
        <div style={{ ...tf, fontSize: size, color: l.color, lineHeight: 1.1 }}>{o.text}</div>
        {o.sub ? <div style={{ ...font(th.title.subFont), fontSize: size * 0.62, color: l.sub, opacity: ks }}>{o.sub}</div> : null}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------- counter / stat
const StatO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const tf = font(o.font ?? th.text.font);
  const k = interpolate(f, [0, Math.min(o.dur * 0.6, o.count ?? 30)], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const v = (o.from ?? 0) + ((o.to ?? 0) - (o.from ?? 0)) * k;
  const dec = o.decimals ?? 0;
  const num = v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  const [cx, cy] = posXY(o.pos ?? "center", W, H);
  const pop = f >= (o.count ?? 30) ? interpolate(f, [o.count ?? 30, (o.count ?? 30) + 6], [1.12, 1], clamp) : 1;
  const size = (o.size ?? 150) * u;
  if (o.variant === "card") {
    // dark translucent card with a coloured top rule: big number + small spaced caps label ("$10-15M / LOST BY ...")
    const sc = { ...th.statcard, ...(o.style ?? {}) };
    const kc = k01(f, 0, 9), kl = k01(f, 6, 14);
    const nsz = (o.size ?? sc.size) * u;
    return (
      <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) }}>
        <div style={{ position: "absolute", left: cx, top: cy, transform: `translate(-50%,-50%) translateY(${((1 - kc) * 30 * u).toFixed(1)}px)`, opacity: kc,
          background: sc.bg, borderTop: `${4 * u}px solid ${o.bar ?? sc.bar}`, padding: `${22 * u}px ${40 * u}px ${26 * u}px`, boxShadow: `0 ${16 * u}px ${44 * u}px rgba(0,0,0,0.45)` }}>
          <div style={{ ...font(o.font ?? sc.font), fontSize: nsz, color: o.color ?? sc.color, lineHeight: 1, fontVariantNumeric: "tabular-nums", whiteSpace: "pre" }}>
            {o.prefix ?? ""}{num}{o.suffix ?? ""}
            {o.unit ? <span style={{ fontSize: nsz * 0.5, marginLeft: nsz * 0.04, color: o.unitColor ?? (o.color ?? sc.color) }}>{o.unit}</span> : null}
          </div>
          {o.label ? <div style={{ ...font(sc.labelFont), fontSize: sc.labelSize * u, color: sc.labelColor, letterSpacing: sc.spacing * u, textTransform: "uppercase", marginTop: 14 * u, opacity: kl, whiteSpace: "pre" }}>{o.label}</div> : null}
        </div>
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) * k01(f, 0, 4) }}>
      <div style={{ position: "absolute", left: cx, top: cy, transform: `translate(-50%,-50%) scale(${pop.toFixed(3)})`, textAlign: "center" }}>
        <div style={{ ...tf, fontSize: size, color: o.color ?? th.text.accent, lineHeight: 1, textShadow: shadowCss(true, u), fontVariantNumeric: "tabular-nums", ...strokeCss(th.text.stroke, th.text.strokeW, u) }}>
          {o.prefix ?? ""}{num}{o.suffix ?? ""}
          {o.unit ? <span style={{ fontSize: size * 0.42, color: o.unitColor ?? th.text.accent, marginLeft: -size * 0.04, letterSpacing: -0.5 * u }}>{o.unit}</span> : null}
        </div>
        {o.label ? <div style={{ ...font(th.title.subFont), fontSize: size * 0.3, color: th.text.color, textShadow: shadowCss(true, u), marginTop: 8 * u }}>{o.label}</div> : null}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- highlight: circle / box / arrow / underline, drawn on
const HighlightO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const color = o.color ?? th.highlight.color, sw = (o.width ?? th.highlight.width) * u;
  const draw = k01(f, 0, o.draw ?? 8);
  const out = outK(f, o.dur, 5);
  const x = (o.x ?? 0.5) * W, y = (o.y ?? 0.5) * H, w = (o.w ?? 0.2) * W, h = (o.h ?? o.w ?? 0.2) * (o.h ? H : W);
  const kind = o.kind ?? "circle";
  const lab = o.label ? (
    <div style={{ position: "absolute", left: (o.lx ?? (o.x ?? 0.5)) * W, top: (o.ly ?? Math.max(0.08, (o.y ?? 0.5) - (o.h ?? 0.2) / 2 - 0.07)) * H,
      transform: `translate(-50%,-50%) scale(${k01(f, 4, 10).toFixed(3)})`, ...font(th.text.font), fontSize: (o.labelSize ?? 54) * u,
      color: "#fff", background: color, padding: `${4 * u}px ${14 * u}px`, borderRadius: 6 * u, whiteSpace: "nowrap" }}>{o.label}</div>
  ) : null;
  let el: React.ReactNode = null;
  if (kind === "circle") {
    const rx = w / 2, ry = h / 2, L = Math.PI * (3 * (rx + ry) - Math.sqrt((3 * rx + ry) * (rx + 3 * ry))) * 1.05;
    el = <ellipse cx={x} cy={y} rx={rx} ry={ry} fill="none" stroke={color} strokeWidth={sw} strokeLinecap="round" strokeDasharray={L} strokeDashoffset={L * (1 - draw)} transform={`rotate(-8 ${x} ${y})`} />;
  } else if (kind === "box") {
    const L = 2 * (w + h);
    el = <rect x={x - w / 2} y={y - h / 2} width={w} height={h} rx={8 * u} fill="none" stroke={color} strokeWidth={sw} strokeDasharray={L} strokeDashoffset={L * (1 - draw)} />;
  } else if (kind === "underline") {
    el = <line x1={x - w / 2} y1={y} x2={x - w / 2 + w * draw} y2={y} stroke={color} strokeWidth={sw} strokeLinecap="round" />;
  } else if (kind === "arrow") {
    const sx = (o.sx ?? (o.x ?? 0.5) - 0.15) * W, sy = (o.sy ?? (o.y ?? 0.5) - 0.2) * H;
    const ex = sx + (x - sx) * draw, ey = sy + (y - sy) * draw;
    const ang = Math.atan2(y - sy, x - sx) * 180 / Math.PI;
    const head = interpolate(draw, [0.8, 1], [0, 1], clamp);
    el = (
      <>
        <line x1={sx} y1={sy} x2={ex} y2={ey} stroke={color} strokeWidth={sw} strokeLinecap="round" />
        {head > 0 ? <polygon points={`${-34 * u},${-22 * u} ${6 * u},0 ${-34 * u},${22 * u}`} fill={color} transform={`translate(${x} ${y}) rotate(${ang.toFixed(1)}) scale(${head.toFixed(3)})`} /> : null}
      </>
    );
  }
  return (
    <AbsoluteFill style={{ opacity: out }}>
      <svg width={W} height={H} style={{ position: "absolute", left: 0, top: 0, filter: `drop-shadow(0 ${3 * u}px ${5 * u}px rgba(0,0,0,0.6))` }}>{el}</svg>
      {lab}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- sticker / image overlay
const ImageO: React.FC<{ o: OverlayT; th: Theme }> = ({ o }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const [cx, cy] = posXY(o.pos ?? "center", W, H);
  const anim = o.anim ?? "pop";
  let sc = 1, op = 1, ty = 0;
  if (anim === "pop") { const k = spring({ frame: f, fps, config: { damping: 11, stiffness: 190, mass: 0.6 } }); sc = k; op = Math.min(1, k * 2); }
  else if (anim === "slide") { const k = k01(f, 0, 10); ty = (1 - k) * H * 0.5; }
  else if (anim === "fade") op = k01(f, 0, 8);
  const out = outK(f, o.dur, 5);
  const outline = o.outline ? `drop-shadow(${6 * u}px 0 0 #fff) drop-shadow(-${6 * u}px 0 0 #fff) drop-shadow(0 ${6 * u}px 0 #fff) drop-shadow(0 -${6 * u}px 0 #fff) ` : "";
  return (
    <AbsoluteFill style={{ opacity: op * out }}>
      <Img src={staticFile(o.src)} style={{
        position: "absolute", left: cx, top: cy, width: (o.w ?? 0.3) * W, transform: `translate(-50%,-50%) translateY(${ty}px) rotate(${o.rotate ?? 0}deg) scale(${sc.toFixed(4)})`,
        borderRadius: o.round ? (o.round * u) : undefined, filter: `${outline}drop-shadow(0 ${14 * u}px ${24 * u}px rgba(0,0,0,0.55))`,
        border: o.border ? `${o.border * u}px solid ${o.borderColor ?? "#fff"}` : undefined,
      }} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- headline / article / tweet card
// look comes from theme.headline (width, size, font, where the publication name sits), overrides per overlay
const HeadlineO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const hl = { ...th.headline, ...(o.style ?? {}) };
  const k = spring({ frame: f, fps, config: { damping: 15, stiffness: 150, mass: 0.8 } });
  if (o.variant === "doc") return <DocCard o={o} th={th} />;
  const cw = W * (o.w ?? hl.w);
  const hf = font(o.font ?? hl.font);
  const size = fitSize([String(o.text ?? "")], (o.size ?? hl.size) * u, (cw - 96 * u) * 2.2, hf);
  const mark = o.mark ?? "rgba(255,221,0,0.55)";   // highlighter colour behind *marked* words
  const [cx, cy] = posXY(o.pos ?? "center", W, H);
  const srcEl = o.source ? (
    <div style={{ ...font("Montserrat:800"), fontSize: (hl.sourcePos === "bottom" ? 24 : 32) * u, color: hl.sourcePos === "bottom" ? "#444" : hl.sourceColor,
      letterSpacing: 1, textTransform: "uppercase", margin: hl.sourcePos === "bottom" ? `${26 * u}px 0 0` : `0 0 ${12 * u}px` }}>{o.source}</div>
  ) : null;
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) }}>
      {o.page ? <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 45%, #ffffff 0%, #ececec 70%, #d6d6d6 100%)" }} /> : null}
      <div style={{
        position: "absolute", left: cx, top: cy, width: cw,
        transform: `translate(-50%,-50%) translateY(${((1 - k) * 300 * u).toFixed(1)}px) rotate(${o.rotate ?? hl.rotate}deg) scale(${(1 + interpolate(f, [0, Math.max(1, o.dur)], [0, o.push ?? (hl as any).push ?? 0], clamp)).toFixed(4)})`,
        background: "#fff", borderRadius: 10 * u, padding: `${40 * u}px ${48 * u}px`, boxShadow: `0 ${24 * u}px ${60 * u}px rgba(0,0,0,0.55)`,
        textAlign: (o.align ?? hl.align) as any,
      }}>
        {hl.sourcePos !== "bottom" ? srcEl : null}
        <div style={{ ...hf, fontSize: size, lineHeight: 1.2, color: "#111" }}>
          {accentPieces(String(o.text ?? "")).map((p, i) => <span key={i} style={{ background: p.accent ? `linear-gradient(transparent 58%, ${mark} 58%, ${mark} 92%, transparent 92%)` : undefined }}>{p.t}</span>)}
        </div>
        {o.by || o.date ? (
          <div style={{ ...font("Montserrat:600"), fontSize: 28 * u, color: "#666", marginTop: 20 * u }}>
            {o.by ? <span style={{ color: "#222", textDecoration: "underline" }}>{o.by}</span> : null}{o.by && o.date ? "  ·  " : ""}{o.date ?? ""}
          </div>
        ) : null}
        {hl.sourcePos === "bottom" ? srcEl : null}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- YouTube video card (thumbnail + title + channel · views)
const YtCardO: React.FC<{ o: OverlayT; th: Theme }> = ({ o }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const k = spring({ frame: f, fps, config: { damping: 15, stiffness: 160, mass: 0.7 } });
  const cw = W * (o.w ?? 0.5);
  const [cx, cy] = posXY(o.pos ?? "center", W, H);
  const push = 1 + interpolate(f, [0, Math.max(1, o.dur)], [0, o.push ?? 0.07], clamp);
  const tf = font("Roboto:700");
  const size = fitSize([String(o.title ?? "")], 38 * u, (cw - 48 * u) * 1.9, tf);
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 5) }}>
      {o.page ? <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 45%, #ffffff 0%, #ececec 70%, #d6d6d6 100%)" }} /> : null}
      <div style={{
        position: "absolute", left: cx, top: cy, width: cw, transform: `translate(-50%,-50%) translateY(${((1 - k) * 220 * u).toFixed(1)}px) scale(${(push * (0.9 + 0.1 * k)).toFixed(4)})`,
        background: o.dark ? "#0f0f0f" : "#ffffff", borderRadius: 16 * u, padding: 16 * u,
        boxShadow: `0 0 ${40 * u}px rgba(255,255,255,0.28), 0 ${20 * u}px ${50 * u}px rgba(0,0,0,0.6)`,
      }}>
        <Img src={staticFile(o.src)} style={{ width: "100%", aspectRatio: "16 / 9", objectFit: "cover", borderRadius: 12 * u, display: "block" }} />
        <div style={{ ...tf, fontSize: size, lineHeight: 1.2, color: o.dark ? "#f1f1f1" : "#0f0f0f", marginTop: 14 * u, padding: `0 ${8 * u}px` }}>{o.title}</div>
        <div style={{ ...font("Roboto:700"), fontWeight: 400, fontSize: 28 * u, color: "#606060", marginTop: 8 * u, padding: `0 ${8 * u}px ${6 * u}px` }}>
          {[o.channel, o.views, o.age].filter(Boolean).join(" • ")}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- numbered list that builds item by item
const ListO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const tf = font(o.font ?? th.text.font);
  const items: { t: string; f: number }[] = o.items ?? [];
  const size = fitSize(items.map((i) => i.t), (o.size ?? 64) * u, W * 0.7, tf);
  return (
    <AbsoluteFill style={{ justifyContent: "center", paddingLeft: W * 0.12, opacity: outK(f, o.dur, 6), background: o.dim ? `rgba(0,0,0,${o.dim})` : undefined }}>
      {items.map((it, i) => {
        const k = k01(f, it.f, it.f + 8);
        const active = o.highlightLast ? i === items.filter((x) => f >= x.f).length - 1 : false;
        return (
          <div key={i} style={{ ...tf, fontSize: size, color: active ? th.text.accent : th.text.color, opacity: k, transform: `translateX(${((1 - k) * -60 * u).toFixed(1)}px)`, textShadow: shadowCss(true, u), margin: `${8 * u}px 0` }}>
            <span style={{ color: th.text.accent, marginRight: 20 * u }}>{o.numbered === false ? "•" : `${i + 1}.`}</span>{it.t}
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- subscribe button + cursor click
const SubscribeO: React.FC<{ o: OverlayT; th: Theme }> = ({ o }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const k = spring({ frame: f, fps, config: { damping: 12, stiffness: 170, mass: 0.7 } });
  const click = Math.round(o.dur * 0.45);
  const done = f >= click;
  const cur = interpolate(f, [8, click], [1, 0], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  const press = interpolate(f, [click, click + 3, click + 7], [1, 0.9, 1], clamp);
  const [cx, cy] = posXY(o.pos ?? [0.5, 0.82], W, H);
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) }}>
      <div style={{ position: "absolute", left: cx, top: cy, transform: `translate(-50%,-50%) scale(${(k * press).toFixed(3)})`, display: "flex", alignItems: "center", gap: 18 * u }}>
        <div style={{ ...font("Roboto:700"), fontSize: 40 * u, color: done ? "#606060" : "#fff", background: done ? "#e5e5e5" : "#cc0000", padding: `${16 * u}px ${34 * u}px`, borderRadius: 40 * u, letterSpacing: 1 }}>
          {done ? "SUBSCRIBED" : "SUBSCRIBE"}
        </div>
        <svg width={56 * u} height={56 * u} viewBox="0 0 24 24" style={{ opacity: done ? 1 : 0.85 }}>
          <path fill="#fff" d="M12 22c1.1 0 2-.9 2-2h-4a2 2 0 0 0 2 2zm6-6v-5c0-3.07-1.64-5.64-4.5-6.32V4a1.5 1.5 0 0 0-3 0v.68C7.63 5.36 6 7.92 6 11v5l-2 2v1h16v-1l-2-2z" />
        </svg>
      </div>
      <svg width={48 * u} height={48 * u} viewBox="0 0 24 24" style={{ position: "absolute", left: cx - 60 * u + cur * 260 * u, top: cy + 10 * u + cur * 160 * u, filter: "drop-shadow(0 2px 3px rgba(0,0,0,0.6))" }}>
        <path fill="#fff" stroke="#000" strokeWidth="1.2" d="M4 2l15 11-7 1 4 8-3 1-4-8-5 5z" />
      </svg>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- viewfinder corner marks (documentary "camera" frame)
const CornersO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const c = { ...th.corners, ...(o.style ?? {}) };
  const k = k01(f, 0, 12);
  const grow = 1 + (c.zoom ?? 0) * (1 - k);              // starts slightly outside, settles in
  const ins = c.inset * u, L = c.len * u, sw = c.width * u;
  const x0 = W / 2 - (W / 2 - ins) * grow, x1 = W / 2 + (W / 2 - ins) * grow;
  const y0 = H / 2 - (H / 2 - ins) * grow, y1 = H / 2 + (H / 2 - ins) * grow;
  const pts = [[x0, y0, 1, 1], [x1, y0, -1, 1], [x0, y1, 1, -1], [x1, y1, -1, -1]];
  return (
    <AbsoluteFill style={{ opacity: c.opacity * k * outK(f, o.dur, 6) }}>
      <svg width={W} height={H} style={{ position: "absolute", left: 0, top: 0, filter: `drop-shadow(0 0 ${3 * u}px rgba(0,0,0,0.45))` }}>
        {pts.map(([x, y, dx, dy], i) => (
          <path key={i} d={`M ${x} ${y + dy * L} L ${x} ${y} L ${x + dx * L} ${y}`} fill="none" stroke={o.color ?? c.color} strokeWidth={sw} strokeLinecap="square" />
        ))}
      </svg>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- stacked fact tags ("≈ 500 people" / "9,000 miles")
// items: [{t, sub?, kind: "light" | "accent", f}] - each wipes in at its own frame; the stack grows upwards from y
const TagsO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const t = { ...th.tags, ...(o.style ?? {}) };
  const items: { t: string; sub?: string; kind?: string; f: number }[] = o.items ?? [{ t: o.text, sub: o.sub, kind: o.kind, f: 0 }];
  const right = o.side === "right";
  const x = (o.x ?? t.x) * W, bottom = (1 - (o.y ?? t.y)) * H;
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) }}>
      <div style={{ position: "absolute", bottom, ...(right ? { right: x } : { left: x }), display: "flex", flexDirection: "column-reverse", alignItems: right ? "flex-end" : "flex-start", gap: 10 * u }}>
        {items.map((it, i) => {
          const k = k01(f, it.f, it.f + 9), ks = k01(f, it.f + 5, it.f + 13);
          if (f < it.f) return null;
          const acc = it.kind === "accent";
          const tf = font(acc ? t.accentFont : t.font);
          const size = (acc ? t.accentSize : t.size) * u;
          const showPointer = !acc && t.pointer && !right && i === 0;
          return (
            <div key={i} style={{ position: "relative", display: "flex", flexDirection: "column", alignItems: right ? "flex-end" : "flex-start", transform: `translateX(${((1 - k) * (right ? 24 : -24) * u).toFixed(1)}px)`, opacity: Math.min(1, k * 1.5) }}>
              {showPointer ? (
                <svg width={46 * u} height={70 * u} style={{ position: "absolute", left: -48 * u, top: 4 * u, overflow: "visible" }}>
                  <rect x={30 * u} y={0} width={13 * u} height={13 * u} fill={t.bar} />
                  <line x1={30 * u} y1={14 * u} x2={(30 - 28 * ks) * u} y2={(14 + 52 * ks) * u} stroke="#fff" strokeWidth={2.2 * u} />
                </svg>
              ) : null}
              <div style={{
                ...tf, fontSize: size, lineHeight: 1.15, whiteSpace: "pre", color: acc ? t.accentColor : t.color, background: acc ? t.accentBg : t.bg,
                padding: acc ? `${4 * u}px ${18 * u}px ${4 * u}px ${20 * u}px` : `${5 * u}px ${18 * u}px ${6 * u}px`,
                borderLeft: acc ? `${7 * u}px solid ${t.accentBar}` : undefined, borderBottom: acc ? undefined : `${5 * u}px solid ${t.bar}`,
                clipPath: `inset(0 ${((1 - k) * 100).toFixed(1)}% 0 0)`, boxShadow: `0 ${3 * u}px ${12 * u}px rgba(0,0,0,0.28)`,
              }}>{it.t}</div>
              {it.sub ? (
                <div style={{ ...font(t.subFont), fontSize: t.subSize * u, color: t.subColor, background: t.subBg, padding: `${3 * u}px ${18 * u}px ${5 * u}px`, opacity: ks, whiteSpace: "pre" }}>{it.sub}</div>
              ) : null}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- place marker: radar + pin + PLACE NAME + small pill
const PlaceO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const p = { ...th.place, ...(o.style ?? {}) };
  const kr = k01(f, 0, 9), kp = k01(f, 4, 11), kn = k01(f, 8, 18), ks = k01(f, 13, 20);
  const x = (o.x ?? p.x) * W, y = (o.y ?? p.y) * H;
  const R = (p.radarSize ?? 72) * u, sweep = (f * 6) % 360;
  const name = String(o.text ?? "").toUpperCase();
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) }}>
      {(o.radar ?? p.radar) ? (
        <svg width={R * 2 + 4} height={R * 2 + 4} style={{ position: "absolute", left: x - 4 * u, top: y - R * 2 - 34 * u, opacity: kr, transform: `scale(${(0.7 + 0.3 * kr).toFixed(3)})`, overflow: "visible" }}>
          <circle cx={R + 2} cy={R + 2} r={R} fill="rgba(15,22,30,0.55)" stroke="rgba(255,255,255,0.8)" strokeWidth={1.8 * u} />
          <circle cx={R + 2} cy={R + 2} r={R * 0.66} fill="none" stroke="rgba(255,255,255,0.4)" strokeWidth={1.2 * u} />
          <circle cx={R + 2} cy={R + 2} r={R * 0.33} fill="none" stroke="rgba(255,255,255,0.4)" strokeWidth={1.2 * u} />
          <line x1={R + 2} y1={2} x2={R + 2} y2={R * 2 + 2} stroke="rgba(255,255,255,0.3)" strokeWidth={1 * u} />
          <line x1={2} y1={R + 2} x2={R * 2 + 2} y2={R + 2} stroke="rgba(255,255,255,0.3)" strokeWidth={1 * u} />
          <line x1={R + 2} y1={R + 2} x2={R + 2 + R * Math.cos((sweep * Math.PI) / 180)} y2={R + 2 + R * Math.sin((sweep * Math.PI) / 180)} stroke="#7fd8ff" strokeWidth={2 * u} />
          <circle cx={R + 2 + R * 0.35} cy={R + 2 - R * 0.2} r={6 * u} fill={p.pin} />
        </svg>
      ) : null}
      <div style={{ position: "absolute", left: x, top: y - 26 * u, display: "flex", alignItems: "flex-start", gap: 6 * u }}>
        <svg width={30 * u} height={40 * u} viewBox="0 0 24 32" style={{ opacity: kp, transform: `translateY(${((1 - kp) * -16 * u).toFixed(1)}px)`, filter: "drop-shadow(0 2px 3px rgba(0,0,0,0.5))" }}>
          <path d="M12 0C5.4 0 0 5.2 0 11.7 0 20.4 12 32 12 32s12-11.6 12-20.3C24 5.2 18.6 0 12 0zm0 16.5a5 5 0 1 1 0-10 5 5 0 0 1 0 10z" fill={p.pin} />
        </svg>
        <div>
          <div style={{ ...font(p.font), fontSize: p.size * u, color: p.color, letterSpacing: p.spacing * u, lineHeight: 1.05, whiteSpace: "pre",
            clipPath: `inset(0 ${((1 - kn) * 100).toFixed(1)}% 0 0)`, textShadow: shadowCss(true, u) }}>{name}</div>
          {o.sub ? (
            <div style={{ display: "inline-block", ...font(p.pillFont), fontSize: p.pillSize * u, color: p.pillColor, background: p.pillBg, borderRadius: 30 * u,
              padding: `${2 * u}px ${12 * u}px ${3 * u}px`, marginTop: 4 * u, opacity: ks, whiteSpace: "pre" }}>{o.sub}</div>
          ) : null}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- typed pill ("IT IS STOPPING_"): a key line typed out
const PillO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const p = { ...th.pill, ...(o.style ?? {}) };
  const txt = String(o.text ?? "").toUpperCase();
  const k = k01(f, 0, 7);
  const typeEnd = Math.max(8, Math.min(o.dur * 0.55, txt.length * 1.6));
  const n = Math.round(interpolate(f, [4, typeEnd], [0, txt.length], clamp));
  const cursor = Math.floor(f / (fps * 0.4)) % 2 === 0 ? "_" : " ";
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) }}>
      <div style={{ position: "absolute", left: (o.x ?? p.x) * W, top: (o.y ?? p.y) * H, transform: `translateY(-50%) scaleX(${(0.3 + 0.7 * k).toFixed(3)})`, transformOrigin: "left center",
        display: "flex", alignItems: "center", gap: 12 * u, background: p.bg, borderRadius: 40 * u, padding: `${8 * u}px ${26 * u}px ${8 * u}px ${12 * u}px`, minWidth: 240 * u,
        boxShadow: `0 ${3 * u}px ${12 * u}px rgba(0,0,0,0.3)`, opacity: k }}>
        <svg width={30 * u} height={30 * u} viewBox="0 0 30 30"><circle cx="15" cy="15" r="12" fill={p.dot} /><rect x="10" y="10" width="10" height="10" rx="2" fill="#fff" /></svg>
        <div style={{ ...font(p.font), fontSize: p.size * u, color: p.color, whiteSpace: "pre", letterSpacing: 0.5 * u }}>{txt.slice(0, n)}{cursor}</div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- document card (headline variant "doc"): agency / news
// release / article excerpt on an off-white card - source + date row, red kicker, bold title, by-line, quoted body with a
// grey left rule; "*marked*" body words get a yellow highlighter that sweeps in at `markAt` (seconds into the overlay)
const DocCard: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const d = { ...th.doc, ...(o.style ?? {}) };
  const k = spring({ frame: f, fps, config: { damping: 16, stiffness: 140, mass: 0.8 } });
  const cw = W * (o.w ?? d.w);
  const [cx, cy] = posXY(o.pos ?? [0.5, 0.45], W, H);
  const push = 1 + interpolate(f, [0, Math.max(1, o.dur)], [0, o.push ?? 0.05], clamp);
  const m0 = Math.round((o.markAt ?? 0.8) * fps), km = k01(f, m0, m0 + 14);
  const tf = font(d.titleFont), bf = font(d.bodyFont);
  const tsz = fitSize([String(o.text ?? "")], d.titleSize * u, (cw - 80 * u) * 2.0, tf);
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) }}>
      <div style={{ position: "absolute", left: cx, top: cy, width: cw, background: d.bg, borderRadius: 6 * u, padding: `${30 * u}px ${40 * u}px ${34 * u}px`,
        transform: `translate(-50%,-50%) translateY(${((1 - k) * 80 * u).toFixed(1)}px) scale(${push.toFixed(4)})`, opacity: Math.min(1, k * 1.4),
        boxShadow: `0 ${22 * u}px ${60 * u}px rgba(0,0,0,0.5)` }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 22 * u }}>
          <div style={{ ...font("Montserrat:800"), fontSize: 22 * u, color: "#1a1a1a", letterSpacing: 0.3 * u }}>{o.source ?? ""}</div>
          <div style={{ ...font("Montserrat:600"), fontSize: 16 * u, color: "#777" }}>{o.date ?? ""}</div>
        </div>
        {o.kicker ? <div style={{ ...font("Montserrat:800"), fontSize: 15 * u, color: d.kickerColor, letterSpacing: 1.6 * u, textTransform: "uppercase", marginBottom: 8 * u }}>{o.kicker}</div> : null}
        <div style={{ ...tf, fontSize: tsz, lineHeight: 1.18, color: "#151515" }}>{o.text}</div>
        {o.by ? <div style={{ ...font("Montserrat:600"), fontSize: 15 * u, color: "#777", marginTop: 10 * u }}>{o.by}</div> : null}
        {o.body ? (
          <div style={{ ...bf, fontSize: d.bodySize * u, lineHeight: 1.45, color: "#2a2a2a", borderLeft: `${3 * u}px solid #cfcac2`, paddingLeft: 20 * u, marginTop: 22 * u }}>
            {accentPieces(String(o.body)).map((p, i) => p.accent
              ? <span key={i} style={{ backgroundImage: `linear-gradient(${d.mark}, ${d.mark})`, backgroundRepeat: "no-repeat", backgroundSize: `${(km * 100).toFixed(1)}% 100%`, padding: `0 ${2 * u}px` }}>{p.t}</span>
              : <span key={i}>{p.t}</span>)}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- era / date tag top-right ("— JANUARY 1998")
const EraO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const e = { ...th.era, ...(o.style ?? {}) };
  const k = k01(f, 0, 10), kd = k01(f, 0, 8);
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) }}>
      <div style={{ position: "absolute", right: (o.right ?? e.right) * W, top: (o.y ?? e.y) * H, display: "flex", alignItems: "center", gap: 10 * u }}>
        <div style={{ width: e.dashW * u * kd, height: 2.4 * u, background: e.dash }} />
        <div style={{ ...font(e.font), fontSize: e.size * u, color: e.color, letterSpacing: e.spacing * u, textTransform: "uppercase", whiteSpace: "pre",
          opacity: k, textShadow: `0 ${1 * u}px ${6 * u}px rgba(0,0,0,0.6)` }}>{o.text}</div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- map / chart header top-left (red bar + TITLE + sub line)
const HeaderO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const h = { ...th.header, ...(o.style ?? {}) };
  const kb = k01(f, 0, 8), kt = k01(f, 3, 13), ks = k01(f, 8, 16);
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 6) }}>
      <div style={{ position: "absolute", left: (o.x ?? h.x) * W, top: (o.y ?? h.y) * H, display: "flex", alignItems: "stretch", gap: 12 * u,
        background: o.bg ?? h.bg ?? undefined, padding: (o.bg ?? h.bg) ? `${8 * u}px ${16 * u}px ${8 * u}px ${10 * u}px` : undefined }}>
        <div style={{ width: h.barW * u, background: h.bar, transform: `scaleY(${kb.toFixed(3)})`, transformOrigin: "top" }} />
        <div>
          <div style={{ ...font(h.font), fontSize: h.size * u, color: h.color, letterSpacing: h.spacing * u, textTransform: "uppercase", lineHeight: 1.15, whiteSpace: "pre",
            clipPath: `inset(0 ${((1 - kt) * 100).toFixed(1)}% 0 0)`, textShadow: `0 ${1 * u}px ${8 * u}px rgba(0,0,0,0.55)` }}>{o.text}</div>
          {o.sub ? <div style={{ ...font(h.subFont), fontSize: h.subSize * u, color: h.subColor, marginTop: 3 * u, opacity: ks, whiteSpace: "pre",
            textShadow: `0 ${1 * u}px ${6 * u}px rgba(0,0,0,0.55)` }}>{o.sub}</div> : null}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- map label pinned at (x, y)
// kind "light": white box, dark caps (+ sub) next to a marker (dot | ring | none); `side` left (default) / right of the marker
// kind "accent": small white kicker box above a coloured value box ("TORONTO" / "23.7°C"); `color` = box colour
// kind "lower": lower-left place / date label - white box, red left bar, caps title + small grey sub line
const LabelO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const l = { ...th.label, ...(o.style ?? {}) };
  const kind = o.kind ?? "light";
  const km = spring({ frame: f, fps, config: { damping: 11, stiffness: 220, mass: 0.5 } });
  const kb = k01(f, 3, 12), ks = k01(f, 8, 16);
  const out = outK(f, o.dur, 6);
  if (kind === "lower") {
    return (
      <AbsoluteFill style={{ opacity: out }}>
        <div style={{ position: "absolute", left: (o.x ?? l.lowerX) * W, bottom: (1 - (o.y ?? l.lowerY)) * H, display: "flex", alignItems: "stretch",
          clipPath: `inset(0 ${((1 - kb) * 100).toFixed(1)}% 0 0)`, boxShadow: `0 ${3 * u}px ${14 * u}px rgba(0,0,0,0.35)` }}>
          <div style={{ width: 6 * u, background: o.color ?? l.bar }} />
          <div style={{ background: l.bg, padding: `${8 * u}px ${18 * u}px ${9 * u}px ${14 * u}px` }}>
            <div style={{ ...font(l.font), fontSize: l.lowerSize * u, color: l.color, textTransform: "uppercase", letterSpacing: 0.4 * u, lineHeight: 1.1, whiteSpace: "pre" }}>{o.text}</div>
            {o.sub ? <div style={{ ...font(l.subFont), fontSize: l.lowerSubSize * u, color: l.subColor, marginTop: 3 * u, opacity: ks, whiteSpace: "pre" }}>{o.sub}</div> : null}
          </div>
        </div>
      </AbsoluteFill>
    );
  }
  const x = (o.x ?? 0.5) * W, y = (o.y ?? 0.5) * H;
  const left = (o.side ?? "left") === "left";
  const marker = o.marker ?? (kind === "accent" ? "none" : "dot");
  const gap = marker === "none" ? 0 : 14 * u;
  const pos: React.CSSProperties = left ? { right: W - x + gap } : { left: x + gap };
  const mk = marker === "ring"
    ? <div style={{ position: "absolute", left: x - 13 * u, top: y - 13 * u, width: 26 * u, height: 26 * u, borderRadius: "50%", border: `${3 * u}px solid ${l.ring}`, boxSizing: "border-box", transform: `scale(${km.toFixed(3)})`, boxShadow: `0 0 ${8 * u}px rgba(0,0,0,0.5)` }} />
    : marker === "dot"
      ? <div style={{ position: "absolute", left: x - 7 * u, top: y - 7 * u, width: 14 * u, height: 14 * u, borderRadius: "50%", background: l.dot, border: `${2.5 * u}px solid #222`, boxSizing: "border-box", transform: `scale(${km.toFixed(3)})` }} />
      : null;
  const wipe = `inset(0 ${left ? 0 : ((1 - kb) * 100).toFixed(1)}% 0 ${left ? ((1 - kb) * 100).toFixed(1) : 0}%)`;
  if (kind === "accent") {
    return (
      <AbsoluteFill style={{ opacity: out }}>
        {mk}
        <div style={{ position: "absolute", top: y, ...pos, transform: "translateY(-50%)", display: "flex", flexDirection: "column", alignItems: left ? "flex-end" : "flex-start", gap: 4 * u }}>
          {o.kicker ? <div style={{ ...font(l.font), fontSize: l.kickerSize * u, color: l.color, background: l.bg, padding: `${2 * u}px ${7 * u}px`, textTransform: "uppercase", letterSpacing: 0.5 * u, opacity: ks, whiteSpace: "pre" }}>{o.kicker}</div> : null}
          <div style={{ ...font(l.accentFont), fontSize: (o.size ?? l.accentSize) * u, color: l.accentColor, background: o.color ?? l.accentBg, padding: `${3 * u}px ${12 * u}px ${4 * u}px`,
            lineHeight: 1.05, whiteSpace: "pre", clipPath: wipe, transform: `scale(${(0.85 + 0.15 * km).toFixed(3)})`, transformOrigin: left ? "right center" : "left center",
            boxShadow: `0 ${4 * u}px ${16 * u}px rgba(0,0,0,0.4)` }}>{o.text}</div>
        </div>
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ opacity: out }}>
      {mk}
      <div style={{ position: "absolute", top: y, ...pos, transform: "translateY(-50%)", clipPath: wipe, background: l.bg, padding: `${5 * u}px ${12 * u}px ${6 * u}px`,
        boxShadow: `0 ${3 * u}px ${12 * u}px rgba(0,0,0,0.35)`, textAlign: left ? "right" : "left" }}>
        <div style={{ ...font(l.font), fontSize: (o.size ?? l.size) * u, color: l.color, textTransform: "uppercase", letterSpacing: 0.4 * u, lineHeight: 1.1, whiteSpace: "pre" }}>{o.text}</div>
        {o.sub ? <div style={{ ...font(l.subFont), fontSize: l.subSize * u, color: l.subColor, marginTop: 2 * u, opacity: ks, whiteSpace: "pre" }}>{o.sub}</div> : null}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- weather fill / glow: soft coloured blob that grows in
// x, y = centre, rx, ry = radii (fractions of W / H), color, opacity, grow (s), blur (px at 1080); breathes slowly
const GlowO: React.FC<{ o: OverlayT; th: Theme }> = ({ o }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const g = Math.max(1, Math.round((o.grow ?? 0.9) * fps));
  const k = k01(f, 0, g);
  const breathe = 1 + 0.035 * Math.sin((f / fps) * 1.6);
  const rx = (o.rx ?? 0.12) * W, ry = (o.ry ?? 0.12) * H;
  const sc = (0.55 + 0.45 * k) * breathe;
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 8) * k * (o.opacity ?? 0.8), mixBlendMode: (o.blend ?? "normal") as any }}>
      <div style={{ position: "absolute", left: (o.x ?? 0.5) * W - rx, top: (o.y ?? 0.5) * H - ry, width: rx * 2, height: ry * 2, borderRadius: "50%",
        background: `radial-gradient(ellipse at 50% 50%, ${o.color ?? "#8c46eb"} 0%, ${o.color ?? "#8c46eb"}cc 35%, ${o.color ?? "#8c46eb"}00 70%)`,
        transform: `scale(${sc.toFixed(4)}) rotate(${o.rotate ?? 0}deg)`, filter: `blur(${(o.blur ?? 30) * u}px)` }} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- path: a region outline / route / arrow drawn on
// points [[x, y], ...] (fractions; from tools/sv maps --outline via "ref"), color, width (px at 1080), draw (s), closed,
// fill (colour, fades in after the line), arrow (arrowhead at the end), glow
const PathO: React.FC<{ o: OverlayT; th: Theme }> = ({ o }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const pts: [number, number][] = (o.points ?? []).map((q: number[]) => [q[0] * W, q[1] * H]);
  if (pts.length < 2) return null;
  let len = 0;
  for (let i = 1; i < pts.length; i++) len += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  if (o.closed) len += Math.hypot(pts[0][0] - pts[pts.length - 1][0], pts[0][1] - pts[pts.length - 1][1]);
  const dr = Math.max(1, Math.round((o.draw ?? 1.2) * fps));
  const k = k01(f, 0, dr, Easing.inOut(Easing.cubic));
  const kf = k01(f, dr * 0.7, dr * 0.7 + 12);
  const d = "M " + pts.map((q) => `${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join(" L ") + (o.closed ? " Z" : "");
  const w = (o.width ?? 4) * u, col = o.color ?? "#ffffff";
  const last = pts[pts.length - 1], prev = pts[Math.max(0, pts.length - 4)];
  const ang = Math.atan2(last[1] - prev[1], last[0] - prev[0]);
  const ah = 22 * u * (o.width ? o.width / 4 : 1);
  return (
    <AbsoluteFill style={{ opacity: outK(f, o.dur, 8) }}>
      <svg width={W} height={H} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
        {o.fill ? <path d={d} fill={o.fill} opacity={kf * (o.fillOpacity ?? 0.35)} /> : null}
        <path d={d} fill="none" stroke={col} strokeWidth={w} strokeLinejoin="round" strokeLinecap="round"
          strokeDasharray={len.toFixed(1)} strokeDashoffset={(len * (1 - k)).toFixed(1)}
          style={{ filter: o.glow === false ? undefined : `drop-shadow(0 0 ${6 * u}px ${col}aa)` }} />
        {o.arrow && k > 0.97 ? (
          <polygon points={`0,0 ${-ah},${ah * 0.55} ${-ah},${-ah * 0.55}`} fill={col}
            transform={`translate(${last[0].toFixed(1)} ${last[1].toFixed(1)}) rotate(${((ang * 180) / Math.PI).toFixed(1)})`} />
        ) : null}
      </svg>
    </AbsoluteFill>
  );
};

export const OverlayView: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  switch (o.type) {
    case "glow": return <GlowO o={o} th={th} />;
    case "path": return <PathO o={o} th={th} />;
    case "era": return <EraO o={o} th={th} />;
    case "header": return <HeaderO o={o} th={th} />;
    case "label": return <LabelO o={o} th={th} />;
    case "corners": return <CornersO o={o} th={th} />;
    case "tags": return <TagsO o={o} th={th} />;
    case "place": return <PlaceO o={o} th={th} />;
    case "pill": return <PillO o={o} th={th} />;
    case "text": return <TextO o={o} th={th} />;
    case "title": return <TitleO o={o} th={th} />;
    case "lower": return <LowerO o={o} th={th} />;
    case "stat": return <StatO o={o} th={th} />;
    case "highlight": return <HighlightO o={o} th={th} />;
    case "image": return <ImageO o={o} th={th} />;
    case "headline": return <HeadlineO o={o} th={th} />;
    case "list": return <ListO o={o} th={th} />;
    case "subscribe": return <SubscribeO o={o} th={th} />;
    case "ytcard": return <YtCardO o={o} th={th} />;
    default: return ANALOG_TYPES.includes(o.type) ? <AnalogView o={o} th={th} /> : null;
  }
};
