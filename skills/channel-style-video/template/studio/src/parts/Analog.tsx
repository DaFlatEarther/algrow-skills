// "Analog horror" / internet-mystery graphics (Nick Crowley-style channels): VHS tape layer, CRT screen with a page that
// types as it is read, extreme close-up of page text, Win98 Paint desktop with a photo + VCR name tag, posterized face
// with a typed VCR quote, digital tear bursts. Every device is an OVERLAY that fills the frame (put it over a `black`
// shot) except `vhs` and `tear`, which sit on top of anything. Fonts from theme.analog (VCR / mono / serif).
import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme, clamp, font, k01 } from "./theme";
import type { OverlayT } from "./Overlays";

const R = (s: string) => random(s);
const outK = (f: number, dur: number, d = 4) => interpolate(f, [dur - d, dur], [1, 0], clamp);
export const vcrShadow = (u: number) => `${-3.5 * u}px 0 rgba(255,40,60,0.8), ${3.5 * u}px 0 rgba(40,220,255,0.75), 0 0 ${10 * u}px rgba(255,255,255,0.25)`;
const noiseTile = (seed: number, freq = 0.85, size = 256) =>
  "data:image/svg+xml;utf8," + encodeURIComponent(
    `<svg xmlns='http://www.w3.org/2000/svg' width='${size}' height='${size}'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='${freq}' numOctaves='2' seed='${seed}' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='100%' height='100%' filter='url(#n)'/></svg>`);
const Scan: React.FC<{ o: number; u: number }> = ({ o, u }) => (
  <AbsoluteFill style={{ pointerEvents: "none", opacity: o, backgroundImage: `repeating-linear-gradient(0deg, rgba(0,0,0,0.55) 0px, rgba(0,0,0,0.55) ${u}px, transparent ${2 * u}px, transparent ${4 * u}px)` }} />
);
const an = (th: Theme) => ({ vcrFont: "VT323:400", monoFont: "Courier Prime:700", serifFont: "Old Standard TT:400", ...((th as any).analog ?? {}) });

// words revealed as spoken (build fills o.wordF for `sync: true`) or typed at cps chars / second from frame t0
function reveal(text: string, f: number, o: OverlayT, t0 = 0, cps = 30, fps = 30) {
  if (Array.isArray(o.wordF)) {
    const ws = text.split(/(\s+)/); let wi = 0, out = "";
    for (const w of ws) {
      if (/^\s+$/.test(w)) { out += w; continue; }
      const at = o.wordF[wi++] ?? 1e9; if (f < at) break; out += w;
    }
    return out.replace(/\s+$/, "");
  }
  return f < t0 ? "" : text.slice(0, Math.floor(((f - t0) * cps) / fps));
}

// ---------------------------------------------------------------- VHS tape layer: noise, rolling tracking band, jitter
const VhsO: React.FC<{ o: OverlayT; th: Theme }> = ({ o }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080, k = o.k ?? 1;
  const bandY = ((f * 9 * u) % (H * 1.2)) - 0.14 * H;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity: outK(f, o.dur, 3) }}>
      <AbsoluteFill style={{ backgroundImage: `url("${noiseTile(f % 9, 0.9)}")`, mixBlendMode: "screen", opacity: 0.08 * k }} />
      <div style={{ position: "absolute", left: (R("bx" + f) - 0.5) * 24 * u, right: 0, top: bandY, height: 16 * u, backgroundImage: `url("${noiseTile((f % 5) + 20, 1.6)}")`, mixBlendMode: "screen", opacity: 0.16 * k }} />
      <div style={{ position: "absolute", left: 0, right: 0, top: (bandY + 0.37 * H) % H, height: 9 * u, backgroundImage: `url("${noiseTile((f % 3) + 40, 1.8)}")`, mixBlendMode: "screen", opacity: 0.1 * k }} />
      {f % 23 === 0 ? <div style={{ position: "absolute", left: 0, right: 0, top: R("jy" + f) * H, height: 12 * u, background: "rgba(255,255,255,0.18)" }} /> : null}
      <Scan o={0.2 * k} u={u} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- digital tear burst (section starts)
const TearO: React.FC<{ o: OverlayT; th: Theme }> = ({ o }) => {
  const f = useCurrentFrame(); const { width: W, height: H } = useVideoConfig();
  if (f > (o.len ?? 6)) return null;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {Array.from({ length: 14 }).map((_, i) => (
        <div key={i} style={{ position: "absolute", left: (R("tx" + i + f) - 0.5) * W * 0.3, right: (R("tr" + i + f) - 0.5) * W * 0.2, top: R("ty" + i + f) * H,
          height: (4 + R("th" + i + f) * 26) * H / 1080, background: i % 3 ? "rgba(70,90,255,0.85)" : "rgba(235,240,255,0.9)", opacity: 1 - f * 0.15, mixBlendMode: "screen" }} />
      ))}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- CRT monitor showing a page that types as it is read
// bg [inner, mid, outer] colours, date, title, text (sync: true or typed from typeAt s), src (picture on the page), footer
const CrtO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080, A = an(th);
  const bg = o.bg ?? ["#8c2c43", "#6e1d31", "#3c0d19"];
  const sc = interpolate(f, [0, Math.max(1, o.dur)], [1.0, 1.06], clamp);
  const mono = font(A.monoFont);
  const body = reveal(String(o.text ?? ""), f, o, Math.round((o.typeAt ?? 0.3) * fps), o.cps ?? 34, fps);
  const typing = body.length < String(o.text ?? "").length;
  const sw = (o.w ?? 1300) * u, shh = (o.h ?? 900) * u;
  return (
    <AbsoluteFill style={{ background: "#050203", opacity: Math.min(1, k01(f, 0, 4) + 0.3) * outK(f, o.dur) }}>
      <AbsoluteFill style={{ background: `radial-gradient(ellipse 40% 60% at 8% 40%, ${bg[1]}73, transparent 70%), radial-gradient(ellipse 30% 40% at 92% 70%, ${bg[2]}4d, transparent 70%)` }} />
      <AbsoluteFill style={{ perspective: 1700 * u, alignItems: "center", justifyContent: "center" }}>
        <div style={{ width: sw, height: shh, transform: `rotateY(${o.tilt ?? -9}deg) rotateX(2deg) scale(${sc})`, borderRadius: 50 * u, background: "linear-gradient(150deg, #2b2426, #141011 60%)",
          boxShadow: `0 ${40 * u}px ${90 * u}px rgba(0,0,0,0.9)`, position: "relative" }}>
          <div style={{ position: "absolute", left: 60 * u, top: 54 * u, right: 60 * u, bottom: 70 * u, borderRadius: `${38 * u}px / ${54 * u}px`, overflow: "hidden",
            background: `radial-gradient(ellipse at 50% 45%, ${bg[0]} 0%, ${bg[1]} 60%, ${bg[2]} 100%)` }}>
            {o.date ? <div style={{ position: "absolute", left: 60 * u, top: 46 * u, ...mono, fontSize: 24 * u, color: o.dim ?? "rgba(255,220,225,0.55)", letterSpacing: u }}>{o.date}</div> : null}
            {o.title ? <div style={{ position: "absolute", left: 0, right: 0, top: 104 * u, textAlign: "center", ...mono, fontSize: (o.titleSize ?? 58) * u, color: o.color ?? "#fff4f5" }}>{o.title}</div> : null}
            <div style={{ position: "absolute", left: 80 * u, right: 80 * u, top: (o.title ? 220 : 120) * u, ...mono, fontSize: (o.size ?? 44) * u, lineHeight: 1.5, color: o.color ?? "#fff1f3", whiteSpace: "pre-wrap" }}>
              {body}{typing && Math.floor(f / 6) % 2 ? "█" : ""}
            </div>
            {o.src ? <Img src={staticFile(o.src)} style={{ position: "absolute", left: "50%", bottom: 110 * u, transform: "translateX(-50%)", height: (o.imgH ?? 230) * u, filter: "grayscale(1) contrast(1.2)", opacity: 0.9 }} /> : null}
            {o.footer ? <div style={{ position: "absolute", left: 60 * u, bottom: 40 * u, ...mono, fontSize: 18 * u, color: o.dim ?? "rgba(255,220,225,0.5)" }}>{o.footer}</div> : null}
            <Scan o={0.28} u={u} />
            <div style={{ position: "absolute", inset: 0, boxShadow: `inset 0 0 ${140 * u}px ${40 * u}px rgba(0,0,0,0.8)`, borderRadius: `${38 * u}px / ${54 * u}px` }} />
            <div style={{ position: "absolute", inset: 0, background: "linear-gradient(120deg, rgba(255,255,255,0.09), transparent 40%)" }} />
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- extreme close-up of page text, sharp centre, blurred edges
// lines [..] (or text), font (mono|serif|spec), color, paper, angle left|right|flat, mark (phrase to highlight) + markAt (s)
const PageO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080, A = an(th);
  const ff = font(o.font === "serif" ? A.serifFont : o.font === "mono" || !o.font ? A.monoFont : o.font);
  const lines: string[] = o.lines ?? String(o.text ?? "").split("\n");
  const drift = (o.angle === "left" ? f * 0.7 - 160 : o.angle === "flat" ? -f * 0.4 : -f * 0.9) * u;
  const paper = o.paper ?? "radial-gradient(ellipse 70% 80% at 40% 50%, #eef2f6 0%, #cfd8e2 55%, #7f8a96 100%)";
  const km = k01(f, Math.round((o.markAt ?? 0.6) * fps), Math.round((o.markAt ?? 0.6) * fps) + 8);
  const mark = String(o.mark ?? "");
  const lineEl = (l: string) => {
    if (!mark || !l.includes(mark)) return l;
    const i = l.indexOf(mark);
    return <>{l.slice(0, i)}<span style={{ background: `linear-gradient(90deg, ${o.markColor ?? "rgba(120,190,255,0.75)"} ${km * 100}%, transparent ${km * 100}%)` }}>{mark}</span>{l.slice(i + mark.length)}</>;
  };
  const block = (blur: number) => (
    <div style={{ position: "absolute", left: (o.x ?? 470) * u, top: (o.y ?? 420) * u, width: 2600 * u, ...ff, fontSize: (o.size ?? 104) * u, lineHeight: 1.38,
      color: o.color ?? "#16297d", filter: blur ? `blur(${blur * u}px)` : undefined, transform: `translateX(${drift}px)` }}>
      {lines.map((l, i) => <div key={i} style={{ whiteSpace: "nowrap", minHeight: 144 * u }}>{lineEl(l)}</div>)}
    </div>
  );
  const rot = o.angle === "left" ? "rotateY(-12deg) rotateZ(3deg)" : o.angle === "flat" ? "rotateX(22deg) rotateZ(-1deg)" : "rotateY(10deg) rotateZ(-2deg)";
  return (
    <AbsoluteFill style={{ background: "#000", opacity: outK(f, o.dur) }}>
      <AbsoluteFill style={{ perspective: 1400 * u }}>
        <AbsoluteFill style={{ transform: `${rot} scale(${interpolate(f, [0, Math.max(1, o.dur)], [1.3, 1.38], clamp)})`, background: paper }}>
          {block(7)}
          <AbsoluteFill style={{ WebkitMaskImage: "radial-gradient(ellipse 38% 46% at 42% 52%, #000 45%, transparent 85%)" }}>
            <AbsoluteFill style={{ background: paper }} />
            {block(0)}
          </AbsoluteFill>
        </AbsoluteFill>
      </AbsoluteFill>
      {o.tint ? <AbsoluteFill style={{ background: o.tint, mixBlendMode: "multiply" }} /> : null}
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 50%, transparent 50%, rgba(0,0,0,0.92) 100%)" }} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- Win98 Paint desktop with a photo + VCR name tag
const Win98O: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080, A = an(th);
  const ui = font("Inter:700"), vcr = font(A.vcrFont);
  const k = k01(f, 0, 6);
  const tagF = Math.round((o.tagAt ?? 0.5) * fps);
  const g = f >= tagF && f - tagF < 6, dx = g ? (R("vt" + f) - 0.5) * 40 * u : 0;
  const ww = (o.w ?? 900) * u, wh = (o.h ?? 700) * u;
  return (
    <AbsoluteFill style={{ background: "#000", opacity: outK(f, o.dur) }}>
      <AbsoluteFill style={{ filter: o.grey ? "grayscale(0.85) contrast(1.15)" : (o.grade ?? "saturate(0.7) brightness(0.86) contrast(1.1) sepia(0.18) blur(0.5px)"), transform: `scale(${interpolate(f, [0, Math.max(1, o.dur)], [1, 1.05], clamp)})` }}>
        <AbsoluteFill style={{ background: "linear-gradient(180deg, #1f6fd1 0%, #3d8fe6 45%, #8cc4f2 100%)" }} />
        {Array.from({ length: 9 }).map((_, i) => (
          <div key={i} style={{ position: "absolute", left: (R("cx" + i) * 1.2 - 0.1) * W, top: (R("cy" + i) * 0.9) * H, width: (260 + R("cw" + i) * 420) * u, height: (90 + R("ch" + i) * 120) * u,
            borderRadius: "50%", background: "rgba(255,255,255,0.85)", filter: `blur(${28 * u}px)`, transform: `translateX(${f * 0.3 * u}px)` }} />
        ))}
        <div style={{ position: "absolute", left: 22 * u, top: 20 * u, display: "flex", flexDirection: "column", gap: 26 * u }}>
          {["My Computer", "My Documents", "Internet", "Recycle Bin", "Network", "Paint"].map((n, i) => (
            <div key={n} style={{ width: 90 * u, textAlign: "center", color: "#fff", ...ui, fontWeight: 400, fontSize: 13 * u, textShadow: "1px 1px 0 #000" }}>
              <div style={{ width: 40 * u, height: 34 * u, margin: `0 auto ${5 * u}px`, background: ["#f6d36b", "#f6d36b", "#2b7de9", "#9aa", "#7ad", "#e55"][i], borderRadius: 3 * u, boxShadow: "inset -2px -2px rgba(0,0,0,0.3)" }} />{n}
            </div>
          ))}
        </div>
        {[2, 1].slice(0, o.stack ?? 2).map((g) => (
          <div key={g} style={{ position: "absolute", left: (W - ww) / 2 + 40 * u - g * 46 * u, top: (o.top !== undefined ? o.top * H : Math.max(40 * u, (H - wh) / 2 - 70 * u)) - g * 40 * u, width: ww, height: wh,
            background: "#c0c0c0", border: `${2 * u}px solid`, borderColor: "#fff #404040 #404040 #fff", opacity: k * 0.95 }}>
            <div style={{ height: 26 * u, background: "linear-gradient(90deg, #808080, #b5b5b5)" }} />
            <div style={{ position: "absolute", left: 66 * u, top: 50 * u, right: 10 * u, bottom: 60 * u, background: "#6d6d6d" }} />
          </div>
        ))}
        <div style={{ position: "absolute", left: (W - ww) / 2 + 40 * u, top: o.top !== undefined ? o.top * H : Math.max(40 * u, (H - wh) / 2 - 70 * u), width: ww, height: wh, background: "#c0c0c0", border: `${2 * u}px solid`, borderColor: "#fff #404040 #404040 #fff",
          boxShadow: `${4 * u}px ${4 * u}px 0 rgba(0,0,0,0.45)`, opacity: k, transform: `scale(${0.96 + 0.04 * k})` }}>
          <div style={{ height: 26 * u, background: "linear-gradient(90deg, #000080, #1084d0)", color: "#fff", ...ui, fontSize: 14 * u, display: "flex", alignItems: "center", padding: `0 ${8 * u}px`, justifyContent: "space-between" }}>
            <span>{o.file ?? "untitled"} - Paint</span><span style={{ letterSpacing: 4 * u }}>_ □ ×</span>
          </div>
          <div style={{ height: 20 * u, ...ui, fontWeight: 400, fontSize: 13 * u, display: "flex", gap: 14 * u, padding: `${2 * u}px ${8 * u}px` }}>
            {["File", "Edit", "View", "Image", "Colors", "Help"].map((m) => <span key={m}>{m}</span>)}
          </div>
          <div style={{ position: "absolute", left: 8 * u, top: 50 * u, width: 50 * u, bottom: 60 * u, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 3 * u }}>
            {Array.from({ length: 16 }).map((_, i) => <div key={i} style={{ background: "#d4d0c8", border: `${u}px solid #808080`, height: 22 * u }} />)}
          </div>
          <div style={{ position: "absolute", left: 66 * u, top: 50 * u, right: 10 * u, bottom: 60 * u, background: "#808080", overflow: "hidden", display: "flex", alignItems: "flex-start", justifyContent: "flex-start" }}>
            {o.src ? <Img src={staticFile(o.src)} style={o.cover ? { width: "100%", height: "100%", objectFit: "cover", objectPosition: `50% ${(o.imgY ?? 0.3) * 100}%`, filter: o.imgFilter ?? "contrast(1.1)" } : { height: "100%", maxWidth: "100%", objectFit: "contain", filter: o.imgFilter ?? "contrast(1.1)" }} /> : null}
          </div>
          <div style={{ position: "absolute", left: 66 * u, bottom: 14 * u, display: "flex", gap: 2 * u }}>
            {["#000", "#808080", "#800000", "#808000", "#008000", "#008080", "#000080", "#800080", "#fff", "#c0c0c0", "#f00", "#ff0", "#0f0", "#0ff", "#00f", "#f0f"].map((c) => <div key={c} style={{ width: 18 * u, height: 18 * u, background: c, border: `${u}px solid #404040` }} />)}
          </div>
        </div>
      </AbsoluteFill>
      <AbsoluteFill style={{ backgroundImage: `url("${noiseTile(f % 9, 0.9)}")`, mixBlendMode: "screen", opacity: 0.16 }} />
      <Scan o={0.3} u={u} />
      {o.tag && f >= tagF ? (
        <div style={{ position: "absolute", left: 0, right: 0, top: (o.tagY ?? 0.86) * H, display: "flex", flexDirection: "column", alignItems: "center", transform: `translateX(${dx}px)` }}>
          <div style={{ background: "#050505", padding: `${8 * u}px ${30 * u}px ${4 * u}px`, ...vcr, fontSize: (o.tagSize ?? 96) * u, color: "#f2f2f2", textShadow: vcrShadow(u), boxShadow: `${-6 * u}px 0 0 rgba(40,190,255,0.35), ${6 * u}px 0 0 rgba(255,40,60,0.35)` }}>{o.tag}</div>
          {o.sub ? <div style={{ marginTop: 6 * u, ...vcr, fontSize: (o.subSize ?? 46) * u, color: "#e8e8e8", textShadow: vcrShadow(u), background: "#050505", padding: `${2 * u}px ${16 * u}px` }}>{o.sub}</div> : null}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- posterized face (threshold + red / blue offsets) + typed VCR quote
const PosterO: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  const f = useCurrentFrame(); const { fps, width: W, height: H } = useVideoConfig();
  const u = Math.min(W, H) / 1080, A = an(th), vcr = font(A.vcrFont);
  const flick = R("pz" + Math.floor(f / 2)) < 0.07 ? 0.5 : 1;
  const jx = f % 17 === 0 ? (R("pj" + f) - 0.5) * 30 * u : 0;
  const side = o.side ?? "left";
  const hue = o.tint === "blue" ? 165 : -50;
  const face = (extra: React.CSSProperties) => (
    <Img src={staticFile(o.src)} style={{ position: "absolute", height: H * (o.scale ?? 0.95), bottom: 0, [side === "left" ? "left" : "right"]: W * 0.06, ...extra } as any} />
  );
  const txt = reveal(String(o.text ?? ""), f, o, Math.round((o.typeAt ?? 0.4) * fps), o.cps ?? 30, fps);
  return (
    <AbsoluteFill style={{ background: "#000", opacity: outK(f, o.dur) }}>
      <div style={{ position: "absolute", inset: 0, transformOrigin: side === "left" ? "25% 40%" : "75% 40%", transform: `translateX(${(jx + interpolate(f, [0, Math.max(1, o.dur)], [0, (side === "left" ? 30 : -30) * u], clamp)).toFixed(1)}px) scale(${interpolate(f, [0, Math.max(1, o.dur)], [1, 1 + (o.push ?? 0.14)], clamp)})`, opacity: k01(f, 0, 4) * flick }}>
        {face({ filter: "grayscale(1) contrast(7) brightness(1.25)", opacity: 0.95 })}
        <div style={{ position: "absolute", inset: 0, transform: `translateX(${9 * u}px)`, mixBlendMode: "screen", opacity: 0.8 }}>{face({ filter: `grayscale(1) contrast(9) brightness(0.9) sepia(1) hue-rotate(${hue}deg) saturate(9)` })}</div>
        <div style={{ position: "absolute", inset: 0, transform: `translateX(${-7 * u}px)`, mixBlendMode: "screen", opacity: 0.45 }}>{face({ filter: `grayscale(1) contrast(9) brightness(0.8) sepia(1) hue-rotate(${o.tint === "blue" ? -50 : 160}deg) saturate(6)` })}</div>
      </div>
      <AbsoluteFill style={{ backgroundImage: `url("${noiseTile(f % 9, 0.95)}")`, mixBlendMode: "screen", opacity: 0.12 }} />
      <div style={{ position: "absolute", [side === "left" ? "left" : "right"]: W * 0.5, [side === "left" ? "right" : "left"]: W * 0.07, top: 0, bottom: 0, display: "flex", flexDirection: "column", justifyContent: "center",
        ...vcr, fontSize: (o.size ?? 58) * u, lineHeight: 1.3, color: "#f2f2f2", textShadow: vcrShadow(u), whiteSpace: "pre-wrap" } as any}>{txt}</div>
      <Scan o={0.25} u={u} />
    </AbsoluteFill>
  );
};

export const AnalogView: React.FC<{ o: OverlayT; th: Theme }> = ({ o, th }) => {
  switch (o.type) {
    case "vhs": return <VhsO o={o} th={th} />;
    case "tear": return <TearO o={o} th={th} />;
    case "crt": return <CrtO o={o} th={th} />;
    case "page": return <PageO o={o} th={th} />;
    case "win98": return <Win98O o={o} th={th} />;
    case "posterize": return <PosterO o={o} th={th} />;
    default: return null;
  }
};
export const ANALOG_TYPES = ["vhs", "tear", "crt", "page", "win98", "posterize"];
