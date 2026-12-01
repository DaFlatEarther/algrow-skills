// Captions from the voice-over word timings (stylelib chunks them by the theme: words per caption, line length).
// Modes: phrase (chunk appears at once), karaoke (chunk + active word in the accent colour), word (one word at a time),
// line (plain subtitles). Each chunk is its own <Sequence>, so frame 0 = the chunk's first frame.
import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme, font, fitSize, k01, shadowCss, strokeCss } from "./theme";

export type CapChunk = { from_: number; dur: number; words: { t: string; f0: number; f1: number }[] };

export const CaptionChunk: React.FC<{ c: CapChunk; th: Theme }> = ({ c, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const cs = th.captions;
  const tf = font(cs.font);
  const words = c.words.map((w) => (cs.upper ? w.t.toUpperCase() : w.t));
  const text = words.join(" ");
  const maxW = W * cs.maxW;
  // phrases up to ~1.3x the max width wrap onto two lines; longer ones shrink
  const twoLine = cs.mode === "line" || text.length > 26;
  let lines = [text];
  if (twoLine && words.length > 1) {
    let best = 1, diff = 1e9;
    for (let i = 1; i < words.length; i++) {
      const a = words.slice(0, i).join(" ").length, b = words.slice(i).join(" ").length;
      if (Math.abs(a - b) < diff) { diff = Math.abs(a - b); best = i; }
    }
    lines = [words.slice(0, best).join(" "), words.slice(best).join(" ")];
  }
  const size = fitSize(lines, cs.size * u, maxW, tf);
  let sc = 1, op = 1, ty = 0;
  if (cs.anim === "pop") { const k = spring({ frame: f, fps, config: { damping: 14, stiffness: 260, mass: 0.5 } }); sc = 0.8 + 0.2 * k; op = Math.min(1, k * 2); }
  else if (cs.anim === "fade") op = k01(f, 0, 4);
  else if (cs.anim === "slide") { const k = k01(f, 0, 5); ty = (1 - k) * 16 * u; op = k; }
  const box = cs.box;
  let activeIdx = -1;
  for (let i = 0; i < c.words.length; i++) if (f >= c.words[i].f0) activeIdx = i;
  let wi = 0;
  const lineEls = lines.map((ln, li) => {
    const lw = ln.split(" ");
    return (
      <div key={li}>
        {lw.map((w, j) => {
          const idx = wi++;
          const word = c.words[idx];
          let color = cs.color, wsc = 1, wop = 1;
          if (cs.mode === "karaoke" && idx === activeIdx) { color = cs.active; wsc = cs.activeScale; }
          if (cs.mode === "word" && word && f < word.f0) wop = 0;
          return (
            <span key={j} style={{ display: "inline-block", color, opacity: wop, transform: wsc !== 1 ? `scale(${wsc})` : undefined, marginRight: j < lw.length - 1 ? "0.25em" : 0 }}>{w}</span>
          );
        })}
      </div>
    );
  });
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{
        position: "absolute", left: "50%", top: cs.y * H, transform: `translate(-50%, -50%) translateY(${ty.toFixed(1)}px) scale(${sc.toFixed(3)})`, opacity: op,
        textAlign: "center", whiteSpace: "nowrap", ...tf, fontSize: size, lineHeight: cs.lineHeight, color: cs.color,
        textShadow: box ? undefined : shadowCss(cs.shadow, u), ...strokeCss(cs.stroke, cs.strokeW, u),
        background: box ? toRgba(box.color, box.opacity) : undefined, padding: box ? `${box.pad * 0.45 * u}px ${box.pad * u}px` : undefined,
        borderRadius: box ? box.radius * u : undefined,
      }}>{lineEls}</div>
    </AbsoluteFill>
  );
};

function toRgba(c: string, a: number) {
  if (c?.startsWith("#") && c.length === 7) { const n = parseInt(c.slice(1), 16); return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`; }
  return c;
}
