// Whole-video look layers (tint, vignette, animated grain, scanlines, letterbox), cut-centred transition overlays
// (dip to black, white flash, light leak) and the channel furniture (logo bug, progress bar).
import React from "react";
import { AbsoluteFill, Img, interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme, clamp, font } from "./theme";
import { NOISE } from "./Shot";

export const LookOver: React.FC<{ th: Theme }> = ({ th }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const L = th.look;
  const gx = Math.floor(random(`gx${f}`) * 512), gy = Math.floor(random(`gy${f}`) * 512);
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {L.tint ? <AbsoluteFill style={{ background: L.tint.color, opacity: L.tint.opacity, mixBlendMode: (L.tint.blend ?? "soft-light") as any }} /> : null}
      {L.vignette > 0 ? <AbsoluteFill style={{ background: `radial-gradient(ellipse at center, rgba(0,0,0,0) 52%, rgba(0,0,0,${L.vignette}) 100%)` }} /> : null}
      {L.grain > 0 ? <AbsoluteFill style={{ backgroundImage: NOISE, backgroundPosition: `${gx}px ${gy}px`, opacity: 0.35 * L.grain, mixBlendMode: "overlay" }} /> : null}
      {L.scanlines > 0 || L.vhs > 0 ? (
        <AbsoluteFill style={{ backgroundImage: `repeating-linear-gradient(0deg, rgba(0,0,0,${0.22 * Math.max(L.scanlines, L.vhs)}) 0px, rgba(0,0,0,${0.22 * Math.max(L.scanlines, L.vhs)}) ${2 * u}px, transparent ${2 * u}px, transparent ${5 * u}px)` }} />
      ) : null}
      {L.letterbox > 0 ? (
        <>
          <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: L.letterbox * u, background: "#000" }} />
          <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: L.letterbox * u, background: "#000" }} />
        </>
      ) : null}
    </AbsoluteFill>
  );
};

// SVG filter for the VHS RGB split, applied on the footage container when look.vhs > 0
export const VhsDefs: React.FC<{ amt: number }> = ({ amt }) => {
  const f = useCurrentFrame();
  const j = 1 + 0.5 * Math.sin(f * 0.7) + (random(`v${f}`) > 0.93 ? 2 : 0);
  const d = (3 * amt * j).toFixed(2);
  return (
    <svg width="0" height="0" style={{ position: "absolute" }}>
      <filter id="vhs" x="0" y="0" width="100%" height="100%" colorInterpolationFilters="sRGB">
        <feColorMatrix in="SourceGraphic" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="r" />
        <feOffset in="r" dx={d} dy="0" result="r2" />
        <feColorMatrix in="SourceGraphic" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0" result="g" />
        <feColorMatrix in="SourceGraphic" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0" result="b" />
        <feOffset in="b" dx={`-${d}`} dy="0" result="b2" />
        <feBlend in="r2" in2="g" mode="screen" result="rg" />
        <feBlend in="rg" in2="b2" mode="screen" />
      </filter>
    </svg>
  );
};

// cut-centred transition overlays: frame 0 of the Sequence = d/2 before the cut
export const TransOver: React.FC<{ type: string; d: number; seed: string }> = ({ type, d, seed }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const mid = d / 2;
  if (type === "dip") {
    const op = interpolate(f, [0, mid, d], [0, 1, 0], clamp);
    return <AbsoluteFill style={{ background: "#000", opacity: op }} />;
  }
  if (type === "flash") {
    const op = interpolate(f, [mid - 2, mid, d], [0, 1, 0], clamp);
    return <AbsoluteFill style={{ background: "#fff", opacity: op }} />;
  }
  if (type === "leak") {
    // procedural light leak: warm blobs sweep across, screen-blended, brightest on the cut
    const p = f / Math.max(1, d);
    const env = interpolate(f, [0, mid, d], [0, 1, 0], clamp);
    const r1 = random(`${seed}a`), r2 = random(`${seed}b`);
    const x1 = interpolate(p, [0, 1], [-20 + 30 * r1, 90 + 20 * r2]), x2 = interpolate(p, [0, 1], [110 - 20 * r2, 10 + 30 * r1]);
    return (
      <AbsoluteFill style={{ mixBlendMode: "screen", opacity: env }}>
        <AbsoluteFill style={{ background: `radial-gradient(ellipse 55% 75% at ${x1}% ${40 + 20 * r1}%, rgba(255,170,60,0.95) 0%, rgba(255,90,20,0.6) 35%, rgba(0,0,0,0) 70%)` }} />
        <AbsoluteFill style={{ background: `radial-gradient(ellipse 40% 60% at ${x2}% ${60 - 20 * r2}%, rgba(255,235,190,0.95) 0%, rgba(255,140,60,0.5) 40%, rgba(0,0,0,0) 72%)` }} />
        <AbsoluteFill style={{ background: "#fff", opacity: interpolate(f, [mid - 1, mid, mid + 3], [0, 0.55, 0], clamp) }} />
      </AbsoluteFill>
    );
  }
  return null;
};

export const Logo: React.FC<{ th: Theme }> = ({ th }) => {
  const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const lg = th.logo;
  if (!lg) return null;
  const m = 40 * u;
  const pos: React.CSSProperties = { tl: { left: m, top: m }, tr: { right: m, top: m }, bl: { left: m, bottom: m }, br: { right: m, bottom: m } }[lg.pos ?? "br"] as any;
  return (
    <div style={{ position: "absolute", ...pos, opacity: lg.opacity ?? 0.85 }}>
      {lg.img ? <Img src={staticFile(lg.img)} style={{ height: (lg.size ?? 70) * u }} />
        : <div style={{ ...font(lg.font ?? "Montserrat:800"), fontSize: (lg.size ?? 34) * u, color: lg.color ?? "#fff", textShadow: "0 2px 6px rgba(0,0,0,0.8)" }}>{lg.text}</div>}
    </div>
  );
};

export const Progress: React.FC<{ th: Theme; total: number }> = ({ th, total }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const p = th.progress;
  if (!p) return null;
  const h = (p.h ?? 8) * u;
  return (
    <div style={{ position: "absolute", left: 0, right: 0, [p.pos === "top" ? "top" : "bottom"]: 0, height: h, background: p.bg ?? "rgba(255,255,255,0.15)" } as any}>
      <div style={{ width: `${((f / Math.max(1, total - 1)) * 100).toFixed(3)}%`, height: "100%", background: p.color }} />
    </div>
  );
};
