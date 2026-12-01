// One shot = one picture on screen (video clip, still, card...). Layouts, camera moves and the enter / exit halves of
// transitions live here. Media files are pre-cut by stylelib (start at 0, speed baked in), so nothing seeks.
import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, OffthreadVideo, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme, clamp, easeOut, font, fitSize, k01, shadowCss, strokeCss, accentPieces, stripAccents } from "./theme";

export type Media = { src: string; kind: "video" | "image"; fit?: "cover" | "contain"; ox?: number; oy?: number; audio?: boolean; vol?: number };
export type ShotT = {
  id: string; from_: number; dur: number; tail?: number; layout: string; media?: Media[];
  move?: string; kb?: number; punch?: { f: number; scale: number; x?: number; y?: number; ease?: number }[];
  shake?: { f: number; dur: number; amp: number }[];
  enter?: { type: string; d: number }; exit?: { type: string; d: number };
  look?: { filter?: string; bw?: boolean };
  text?: string; sub?: string; num?: string; color?: string; by?: string; label?: string;
  frame?: Partial<Theme["frame"]>;
  [k: string]: any;
};

// ---------------------------------------------------------------- camera move (Ken Burns / push / pan) + punch-ins
function moveTransform(s: ShotT, f: number, W: number, H: number, th: Theme) {
  const total = Math.max(1, s.dur + (s.tail ?? 0));
  const isImg = s.media?.[0]?.kind === "image";
  const k = s.kb ?? (isImg ? th.motion.kb : th.motion.videoKb);
  const p = interpolate(f, [0, total], [0, 1], { ...clamp, easing: Easing.inOut(Easing.sin) });
  let scale = 1, tx = 0, ty = 0;
  const pan = k * 0.5;
  switch (s.move) {
    case "push": scale = 1 + k * p; break;
    case "pull": scale = 1 + k * (1 - p); break;
    case "left": scale = 1 + k; tx = (pan - 2 * pan * p) * W * -1; break;   // drifts toward the left side of the picture
    case "right": scale = 1 + k; tx = (pan - 2 * pan * p) * W; break;
    case "up": scale = 1 + k; ty = (pan - 2 * pan * p) * H * -1; break;
    case "down": scale = 1 + k; ty = (pan - 2 * pan * p) * H; break;
    case "none": case undefined: default: break;
  }
  let ox = s.media?.[0]?.ox ?? 0.5, oy = s.media?.[0]?.oy ?? 0.5;
  for (const q of s.punch ?? []) {
    if (f >= q.f) {
      const e = q.ease ?? 3;
      const kk = e <= 0 ? 1 : interpolate(f, [q.f, q.f + e], [0, 1], { ...clamp, easing: easeOut });
      scale *= 1 + (q.scale - 1) * kk;
      ox = q.x ?? ox; oy = q.y ?? oy;
    }
  }
  let dx = 0, dy = 0, rot = 0;
  for (const q of s.shake ?? []) {
    const t = f - q.f;
    if (t < 0 || t >= q.dur) continue;
    const d = Math.pow(1 - t / q.dur, 2);
    dx += q.amp * d * (Math.sin(t * 2.3 + 0.7) * 0.8 + Math.sin(t * 5.1 + 2.1) * 0.35);
    dy += q.amp * d * (Math.cos(t * 1.9 + 1.4) * 0.7 + Math.sin(t * 4.3) * 0.3);
    rot += q.amp * d * 0.02 * Math.sin(t * 3.1 + 0.3);
  }
  if (s.shake?.length) scale *= 1.04;
  return {
    transform: `translate(${(tx + dx).toFixed(2)}px, ${(ty + dy).toFixed(2)}px) rotate(${rot.toFixed(3)}deg) scale(${scale.toFixed(4)})`,
    transformOrigin: `${(ox * 100).toFixed(1)}% ${(oy * 100).toFixed(1)}%`,
  };
}

export const MediaEl: React.FC<{ m: Media; fit?: "cover" | "contain"; style?: React.CSSProperties }> = ({ m, fit, style }) => {
  const st: React.CSSProperties = { width: "100%", height: "100%", objectFit: fit ?? m.fit ?? "cover", objectPosition: `${(m.ox ?? 0.5) * 100}% ${(m.oy ?? 0.5) * 100}%`, ...style };
  if (m.kind === "image") return <Img src={staticFile(m.src)} style={st} />;
  // always muted: a clip's own sound (m.audio) is mixed into m/mix.wav by stylelib, frame-exact
  return <OffthreadVideo src={staticFile(m.src)} muted style={st} />;
};

// ---------------------------------------------------------------- backgrounds
export const ThemeBg: React.FC<{ th: Theme; card?: boolean }> = ({ th, card }) => {
  if (card) {
    const c = th.card;
    return (
      <AbsoluteFill style={{ background: `radial-gradient(ellipse at 50% 45%, ${c.bg} 0%, ${c.bg2} 100%)` }}>
        {c.texture === "paper" ? <AbsoluteFill style={{ backgroundImage: NOISE, opacity: 0.18, mixBlendMode: "multiply" }} /> : null}
        {c.texture === "grunge" ? <AbsoluteFill style={{ backgroundImage: NOISE, opacity: 0.25, mixBlendMode: "screen" }} /> : null}
      </AbsoluteFill>
    );
  }
  const b = th.bg;
  if (b.type === "image" && b.image) return <AbsoluteFill><Img src={staticFile(b.image)} style={{ width: "100%", height: "100%", objectFit: "cover" }} /></AbsoluteFill>;
  if (b.type === "gradient") return <AbsoluteFill style={{ background: `radial-gradient(ellipse at 50% 45%, ${b.value} 0%, ${b.value2} 100%)` }} />;
  return <AbsoluteFill style={{ background: b.value }} />;
};
export const NOISE =
  "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='512' height='512'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 14 -10.6'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>\")";

// ---------------------------------------------------------------- text helpers
// long titles wrap onto two balanced lines instead of shrinking (manual "\n" always wins)
export function wrapTitle(text: string, size: number, maxW: number, f: { fontFamily: string; fontWeight: number }) {
  if (text.includes("\n")) return { lines: text.split("\n"), size: fitSize(text.split("\n").map(stripAccents), size, maxW, f) };
  const one = fitSize([stripAccents(text)], size, maxW, f);
  const words = text.split(" ");
  if (one >= size * 0.75 || words.length < 2) return { lines: [text], size: one };
  let best = 1, diff = 1e9;
  for (let i = 1; i < words.length; i++) {
    const a = stripAccents(words.slice(0, i).join(" ")).length, b = stripAccents(words.slice(i).join(" ")).length;
    if (Math.abs(a - b) < diff) { diff = Math.abs(a - b); best = i; }
  }
  const lines = [words.slice(0, best).join(" "), words.slice(best).join(" ")];
  // a *marked* phrase split across the lines keeps its marks on both halves
  const fix = (l: string) => ((l.match(/\*/g) || []).length % 2 ? (l.startsWith("*") ? l + "*" : "*" + l) : l);
  const ls = lines.map(fix);
  return { lines: ls, size: fitSize(ls.map(stripAccents), size, maxW, f) };
}
export const Accent: React.FC<{ text: string; accent: string }> = ({ text, accent }) => (
  <>{accentPieces(text).map((p, j) => <span key={j} style={{ color: p.accent ? accent : undefined }}>{p.t}</span>)}</>
);

// ---------------------------------------------------------------- layouts
const Full: React.FC<{ s: ShotT; th: Theme }> = ({ s, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const m = s.media?.[0];
  if (!m) return <AbsoluteFill style={{ background: "#000" }} />;
  return <AbsoluteFill style={{ background: "#000", overflow: "hidden" }}><AbsoluteFill style={moveTransform(s, f, W, H, th)}><MediaEl m={m} /></AbsoluteFill></AbsoluteFill>;
};

// contain over a blurred, darkened copy (vertical phone clips, odd aspect ratios, screenshots)
const Fit: React.FC<{ s: ShotT; th: Theme }> = ({ s, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const m = s.media?.[0];
  if (!m) return null;
  // bg "theme" = pillarbox on the channel's background (e.g. 4:3 archive clips on a brand colour); default = blurred copy
  return (
    <AbsoluteFill style={{ background: "#000", overflow: "hidden" }}>
      {s.bg === "theme" ? <ThemeBg th={th} /> : s.bg === "black" ? null
        : <AbsoluteFill style={{ transform: "scale(1.15)", filter: "blur(38px) brightness(0.45)" }}><MediaEl m={{ ...m, audio: false }} /></AbsoluteFill>}
      <AbsoluteFill style={moveTransform(s, f, W, H, th)}><MediaEl m={m} fit="contain" /></AbsoluteFill>
    </AbsoluteFill>
  );
};

// person / thing introduction: name (+ role) on the theme background, photo filling one half
const Profile: React.FC<{ s: ShotT; th: Theme }> = ({ s, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const m = s.media?.[0];
  const t = th.title;
  const tf = font(t.font);
  const right = s.side !== "left";
  const half = W * (s.split ?? 0.5);
  const txt = t.upper ? (s.text ?? "").toUpperCase() : (s.text ?? "");
  const wt = wrapTitle(txt, (s.size ?? t.size * 0.85) * u, (W - half) * 0.84, tf);
  const k = k01(f, 0, 9), ks = k01(f, 5, 14);
  return (
    <AbsoluteFill>
      <ThemeBg th={th} />
      {m ? (
        <div style={{ position: "absolute", top: 0, bottom: 0, width: half, [right ? "right" : "left"]: 0, overflow: "hidden" } as any}>
          <div style={{ width: "100%", height: "100%", ...moveTransform({ ...s, move: s.move ?? "push" }, f, half, H, th) }}><MediaEl m={m} /></div>
        </div>
      ) : null}
      <div style={{ position: "absolute", top: 0, bottom: 0, width: W - half, [right ? "left" : "right"]: 0, display: "flex", flexDirection: "column",
        justifyContent: "center", alignItems: "center", textAlign: "center" } as any}>
        <div style={{ ...tf, fontSize: wt.size, color: t.color, opacity: k, transform: `translateY(${((1 - k) * 24 * u).toFixed(1)}px)`, textShadow: shadowCss((t as any).shadow ?? true, u), lineHeight: 1.05 }}>
          {wt.lines.map((ln, i) => <div key={i}><Accent text={ln} accent={t.accent} /></div>)}
        </div>
        {s.sub ? <div style={{ ...font(t.subFont), fontSize: t.subSize * u, color: t.subColor, opacity: ks, marginTop: 14 * u, maxWidth: (W - half) * 0.8 }}>{s.sub}</div> : null}
      </div>
    </AbsoluteFill>
  );
};

const Framed: React.FC<{ s: ShotT; th: Theme }> = ({ s, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const fr = { ...th.frame, ...(s.frame ?? {}) };
  const m = s.media?.[0];
  if (!m) return null;
  const asp = (fr as any).aspect as number | undefined;                       // e.g. 4/3 = an archive window on the background
  const fh = H * fr.scale, fw = asp ? fh * asp : W * fr.scale;
  const enter = s.enter?.type === "pop" ? k01(f, 0, 9) : 1;
  const drift = interpolate(f, [0, Math.max(1, s.dur)], [1, 1.03], clamp);
  return (
    <AbsoluteFill>
      {fr.bg === "blur"
        ? <AbsoluteFill style={{ transform: "scale(1.15)", filter: "blur(40px) brightness(0.4)" }}><MediaEl m={{ ...m, audio: false }} /></AbsoluteFill>
        : <ThemeBg th={th} />}
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
        <div style={{
          width: fw, height: fh, borderRadius: fr.radius * u, overflow: "hidden", border: fr.borderW ? `${fr.borderW * u}px solid ${fr.border}` : undefined,
          boxShadow: fr.shadow ? `0 ${18 * u}px ${50 * u}px rgba(0,0,0,0.6)` : undefined, position: "relative",
          transform: `rotate(${fr.tilt}deg) scale(${((0.85 + 0.15 * enter) * drift).toFixed(4)})`, opacity: enter,
        }}>
          <div style={{ width: "100%", height: "100%", ...moveTransform({ ...s, move: s.move === "none" ? "none" : s.move }, f, fw, fh, th) }}><MediaEl m={m} /></div>
        </div>
        {s.label ? (
          <div style={{
            position: "absolute", top: (H + fh) / 2 + 14 * u, ...font((fr as any).labelFont ?? th.lower.font), fontSize: ((fr as any).labelSize ?? 38) * u,
            color: (fr as any).labelColor ?? th.lower.color, background: (fr as any).labelBg ?? th.lower.bg, padding: `${6 * u}px ${18 * u}px`, borderRadius: 8 * u,
            textShadow: (fr as any).labelShadow, left: (fr as any).labelAlign === "left" ? (W - fw) / 2 : undefined,
          }}>{s.label}</div>
        ) : null}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const Split: React.FC<{ s: ShotT; th: Theme }> = ({ s, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const ms = s.media ?? [];
  const n = Math.max(1, ms.length);
  const vertical = H > W;
  const gap = (s.gap ?? 10) * u;
  return (
    <AbsoluteFill style={{ background: th.frame.border || "#000" }}>
      {ms.map((m, i) => {
        const k = k01(f, i * 4, i * 4 + 8);
        const w = vertical ? W : (W - gap * (n - 1)) / n, h = vertical ? (H - gap * (n - 1)) / n : H;
        const left = vertical ? 0 : i * (w + gap), top = vertical ? i * (h + gap) : 0;
        return (
          <div key={i} style={{ position: "absolute", left, top, width: w, height: h, overflow: "hidden", background: "#000",
            transform: vertical ? `translateX(${((1 - k) * (i % 2 ? 1 : -1) * W).toFixed(1)}px)` : `translateY(${((1 - k) * (i % 2 ? 1 : -1) * H).toFixed(1)}px)` }}>
            <div style={{ width: "100%", height: "100%", ...moveTransform({ ...s, media: [m], punch: [], shake: [] }, f, w, h, th) }}><MediaEl m={m} /></div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

// full-screen title card (chapter / section / big statement)
const Card: React.FC<{ s: ShotT; th: Theme; part?: "bg" | "text" }> = ({ s, th, part }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const t = th.title;
  const tf = font(t.font);
  const raw = t.upper ? (s.text ?? "").toUpperCase() : (s.text ?? "");
  // theme.title.fill = the width (fraction of the frame) a card title should span - the text grows or shrinks to it
  const fill = (s.fill ?? (t as any).fill) as number | undefined;
  // fill: one big line spanning the width; only titles that would get smaller than ~110 px wrap onto two lines
  const one = fill && !raw.includes("\n") ? fitSize([stripAccents(raw)], 420 * u, W * fill, tf) : 0;
  const wt = fill
    ? (one >= 110 * u ? { lines: [raw], size: one } : wrapTitle(raw, 420 * u, W * fill, tf))
    : wrapTitle(raw, (s.size ?? t.size) * u, W * 0.86, tf);
  const size = Math.min(wt.size, (H * 0.34) / Math.max(1, wt.lines.length));
  const k = k01(f, 2, 12);
  const ks = k01(f, 8, 18);
  const m = s.media?.[0];
  return (
    <AbsoluteFill>
      {part === "text" ? null : m ? (
        <AbsoluteFill>
          <AbsoluteFill style={{ filter: `brightness(${th.card.bright}) blur(${th.card.blur}px)`, transform: `scale(${(1.12 + interpolate(f, [0, Math.max(1, s.dur)], [0, 0.05], clamp)).toFixed(4)})` }}><MediaEl m={{ ...m, audio: false }} /></AbsoluteFill>
          {th.card.tint ? <AbsoluteFill style={{ background: th.card.tint, mixBlendMode: "soft-light" as any, opacity: 0.9 }} /> : null}
        </AbsoluteFill>
      ) : <ThemeBg th={th} card />}
      {part === "bg" ? null : <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", flexDirection: "column", textAlign: "center" }}>
        {s.num ? <div style={{ ...font(t.font), fontSize: size * 0.55, color: t.accent, opacity: k, transform: `translateY(${(1 - k) * 30 * u}px)`, textShadow: shadowCss(true, u) }}>{s.num}</div> : null}
        <div style={{ ...tf, fontSize: size, lineHeight: 1.02, color: t.color, opacity: k, transform: `scale(${(0.92 + 0.08 * k).toFixed(4)})`, textShadow: shadowCss((t as any).shadow ?? true, u), whiteSpace: "pre" }}>
          {wt.lines.map((ln, i) => <div key={i}><Accent text={ln} accent={t.accent} /></div>)}
        </div>
        {s.sub ? <div style={{ ...font(t.subFont), fontSize: t.subSize * u, color: t.subColor, marginTop: 18 * u, opacity: ks, transform: `translateY(${(1 - ks) * 20 * u}px)`, maxWidth: W * 0.8 }}>{s.sub}</div> : null}
      </AbsoluteFill>}
    </AbsoluteFill>
  );
};

// quote over the dimmed picture (or the card background)
const Quote: React.FC<{ s: ShotT; th: Theme }> = ({ s, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const m = s.media?.[0];
  const tf = font(th.text.font);
  const words = (s.text ?? "").split(/\s+/);
  const per = Math.max(1, Math.floor((s.dur * 0.6) / Math.max(1, words.length)));
  const size = Math.min(80 * u, fitSize([s.text ?? ""], 80 * u, W * 0.8 * 3, tf) );
  return (
    <AbsoluteFill>
      {m ? <AbsoluteFill style={{ filter: "brightness(0.3) blur(4px)", transform: "scale(1.06)" }}><MediaEl m={{ ...m, audio: false }} /></AbsoluteFill> : <ThemeBg th={th} card />}
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: `0 ${W * 0.1}px`, flexDirection: "column" }}>
        <div style={{ ...tf, fontSize: size, lineHeight: 1.25, color: "#fff", textAlign: "center", textShadow: shadowCss(true, u) }}>
          <span style={{ color: th.text.accent }}>“</span>
          {words.map((w, i) => <span key={i} style={{ opacity: interpolate(f, [i * per, i * per + 4], [0.15, 1], clamp) }}>{w}{" "}</span>)}
          <span style={{ color: th.text.accent }}>”</span>
        </div>
        {s.by ? <div style={{ ...font(th.title.subFont), fontSize: 40 * u, color: th.text.accent, marginTop: 24 * u, opacity: k01(f, 10, 20) }}>— {s.by}</div> : null}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// PNG cut-out (no background) floating on the theme background
const Cutout: React.FC<{ s: ShotT; th: Theme }> = ({ s, th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const m = s.media?.[0];
  const k = k01(f, 0, 10);
  const fl = Math.sin(f / 25) * 6;
  return (
    <AbsoluteFill>
      <ThemeBg th={th} />
      {m ? (
        // anchor "bottom" = a chest-up cut-out standing on the bottom edge (no floating torso); default centred
        <AbsoluteFill style={{ justifyContent: s.anchor === "bottom" ? "flex-end" : "center", alignItems: "center" }}>
          <Img src={staticFile(m.src)} style={{
            maxWidth: W * (s.w ?? 0.62), maxHeight: H * (s.anchor === "bottom" ? (s.h ?? 0.9) : 0.8), objectFit: "contain",
            marginBottom: s.anchor === "bottom" ? -2 : 0,
            filter: "drop-shadow(0 24px 40px rgba(0,0,0,0.55))",
            transformOrigin: "50% 100%",
            transform: s.anchor === "bottom"
              ? `scale(${(0.97 + 0.03 * k + interpolate(f, [0, s.dur], [0, 0.05], clamp)).toFixed(4)})`
              : `translateY(${((1 - k) * 60 + fl).toFixed(1)}px) scale(${(0.94 + 0.06 * k + interpolate(f, [0, s.dur], [0, 0.04], clamp)).toFixed(4)})`,
            opacity: s.anchor === "bottom" ? 1 : k,
          }} />
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};

const ColorShot: React.FC<{ s: ShotT; th: Theme }> = ({ s }) => <AbsoluteFill style={{ background: s.color ?? "#000" }} />;

export const ShotBody: React.FC<{ s: ShotT; th: Theme; part?: "bg" | "text" }> = ({ s, th, part }) => {
  switch (s.layout) {
    case "fit": return <Fit s={s} th={th} />;
    case "framed": return <Framed s={s} th={th} />;
    case "split": return <Split s={s} th={th} />;
    case "card": return <Card s={s} th={th} part={part} />;
    case "quote": return <Quote s={s} th={th} />;
    case "cutout": return <Cutout s={s} th={th} />;
    case "profile": return <Profile s={s} th={th} />;
    case "color": case "black": return <ColorShot s={{ ...s, color: s.layout === "black" ? "#000" : s.color }} th={th} />;
    default: return <Full s={s} th={th} />;
  }
};

// ---------------------------------------------------------------- transitions: enter / exit halves on the shot itself
export const ShotFx: React.FC<{ s: ShotT; children: React.ReactNode }> = ({ s, children }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const en = s.enter?.type ?? "cut", ed = Math.max(1, s.enter?.d ?? 8);
  const ex = s.exit?.type ?? "cut", xd = Math.max(1, s.exit?.d ?? 8);
  const end = s.dur;                // first frame of the next shot
  let op = 1, tx = 0, sc = 1, blur = 0, hb = 0, br = 1, rgb = 0, slice = 0;
  // enter
  if (en === "fade") op = interpolate(f, [0, ed], [0, 1], clamp);
  else if (en === "slide") tx += interpolate(f, [0, ed], [W, 0], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  else if (en === "whip") { const k = interpolate(f, [0, ed], [1, 0], { ...clamp, easing: Easing.out(Easing.cubic) }); tx += 0.08 * W * k; hb = 90 * k; sc *= 1 + 0.08 * k; }
  else if (en === "zoom") { const k = interpolate(f, [0, ed], [1, 0], { ...clamp, easing: Easing.out(Easing.cubic) }); sc *= 1 + 0.4 * k; blur = 14 * k; br = 1 + 0.5 * k; }
  else if (en === "blur") { const k = interpolate(f, [0, ed], [1, 0], { ...clamp, easing: Easing.out(Easing.cubic) }); sc *= 1 + 0.04 * k; blur = 12 * k; }
  else if (en === "flash") { const k = interpolate(f, [0, ed], [1, 0], { ...clamp, easing: Easing.out(Easing.quad) }); br = 1 + 1.8 * k; sc *= 1 + 0.05 * k; }
  else if (en === "glitch") { const k = f < ed ? 1 - f / ed : 0; rgb = 14 * k; slice = k; }
  else if (en === "pop") { /* framed layout handles its own pop */ }
  // exit (only runs inside the tail or the last frames)
  if (ex === "slide" && f >= end) tx += interpolate(f, [end, end + xd], [0, -W], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  if (ex === "whip") { const k = interpolate(f, [end - xd, end], [0, 1], { ...clamp, easing: Easing.in(Easing.cubic) }); tx -= 0.08 * W * k; hb = Math.max(hb, 90 * k); sc *= 1 + 0.08 * k; }
  if (ex === "zoom") { const k = interpolate(f, [end - xd, end], [0, 1], { ...clamp, easing: Easing.in(Easing.cubic) }); sc *= 1 + 0.35 * k; blur = Math.max(blur, 12 * k); }
  const id = `hb_${s.id}`;
  const filters = [hb > 0.5 ? `url(#${id})` : "", rgb > 0.5 ? `url(#rgb_${s.id})` : "", blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : "", br !== 1 ? `brightness(${br.toFixed(3)})` : ""].filter(Boolean).join(" ");
  const sl = slice > 0 ? Math.floor(random(`${s.id}-${f}`) * 3) : 0;
  return (
    <AbsoluteFill style={{ overflow: "hidden", opacity: op }}>
      {hb > 0.5 || rgb > 0.5 ? (
        <svg width="0" height="0" style={{ position: "absolute" }}>
          <filter id={id} x="-15%" y="0" width="130%" height="100%"><feGaussianBlur stdDeviation={`${hb.toFixed(1)} 0`} /></filter>
          <filter id={`rgb_${s.id}`} x="0" y="0" width="100%" height="100%">
            <feColorMatrix in="SourceGraphic" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="r" />
            <feOffset in="r" dx={rgb} dy="0" result="r2" />
            <feColorMatrix in="SourceGraphic" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0" result="gb" />
            <feOffset in="gb" dx={-rgb} dy="0" result="gb2" />
            <feBlend in="r2" in2="gb2" mode="screen" />
          </filter>
        </svg>
      ) : null}
      <AbsoluteFill style={{ transform: `translate(${tx.toFixed(1)}px, ${sl ? ((sl - 1) * 0.02 * H).toFixed(1) : 0}px) scale(${sc.toFixed(4)})`, filter: filters || undefined }}>
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
