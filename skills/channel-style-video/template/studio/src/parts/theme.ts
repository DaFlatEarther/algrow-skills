// Theme = the channel's look, measured by the scan and written into research/style.json -> timeline.theme.
// Every value here is a default; the plan's theme overrides it key by key (deep merge).
// Sizes are in px for a 1080-px short side (scaled by `u` on other canvases); positions are fractions of the frame.
import { Easing, interpolate } from "remotion";
import { measureText } from "@remotion/layout-utils";
import { FONTS } from "../fonts.gen";

export const DEFAULT_THEME = {
  bg: { type: "color", value: "#101010", value2: "#000000", image: null as string | null },
  look: {
    filter: "",            // CSS filter on all footage, e.g. "contrast(1.08) saturate(0.85)"
    bw: false,             // whole video black & white
    tint: null as null | { color: string; opacity: number; blend?: string },
    vignette: 0.25,        // 0..1
    grain: 0,              // 0..1 animated film grain
    letterbox: 0,          // bar height in px (1080 scale), e.g. 110 for 2.39:1
    vhs: 0,                // 0..1 RGB split + scanlines
    scanlines: 0,          // 0..1
  },
  captions: {
    mode: "phrase",        // none | phrase | karaoke | word | line
    font: "Montserrat:800", size: 64, color: "#ffffff", active: "#ffd400", stroke: "#000000", strokeW: 0,
    shadow: true, upper: true, y: 0.8, maxW: 0.8, box: null as null | { color: string; opacity: number; radius: number; pad: number },
    anim: "pop",           // pop | fade | slide | none
    activeScale: 1.0,      // karaoke: active word scale
    lineHeight: 1.1,
  },
  text: {                  // kinetic text overlays
    font: "Montserrat:800", size: 120, color: "#ffffff", accent: "#ffd400", stroke: "#000000", strokeW: 0,
    shadow: true, upper: true, anim: "pop", box: null as null | { color: string; opacity: number; radius: number; pad: number },
    maxW: 0.86, lineHeight: 1.05,
  },
  title: {                 // section / chapter titles (overlay "title" and layout "card")
    style: "center",       // center | band | corner | number | underline
    font: "Montserrat:800", size: 110, color: "#ffffff", accent: "#ffd400", bg: "rgba(0,0,0,0.55)", upper: true,
    subFont: "Montserrat:600", subSize: 46, subColor: "#dddddd",
    fill: undefined as number | undefined,   // e.g. 0.85: card titles scale to span 85 % of the width
    shadow: true as boolean | string,        // drop shadow on card / profile titles (false = flat)
    // variant "kicker" (documentary name card): small spaced line above, big name, accent rule, sub line, dark glow
    kickerFont: "Montserrat:800", kickerSize: 34, kickerColor: "#ff7112", kickerSpacing: 0.32,
    nameFont: "Bebas Neue:400", nameSize: 180, nameSpacing: 0.04, backing: "rgba(4,18,32,0.62)",
  },
  card: { bg: "#0d0d0d", bg2: "#000000", texture: "none", blur: 6, bright: 0.35, tint: null as null | string },   // card backgrounds; blur / bright / tint apply when the card has a picture behind it
  lower: { style: "bar", font: "Montserrat:700", size: 44, color: "#ffffff", bg: "#d81e1e", sub: "#ffffff", subBg: "#111111" },
  frame: { radius: 24, border: "#ffffff", borderW: 6, shadow: true, scale: 0.8, tilt: 0, bg: "theme" },  // bg: theme | blur
  motion: { kb: 0.08, videoKb: 0.03, punch: 1.18, ease: "out" },
  highlight: { color: "#ff2b2b", width: 10 },
  headline: { w: 0.62, size: 66, font: "Merriweather:700", sourcePos: "top", sourceColor: "#cc0000", rotate: -1.5, align: "left" },
  // documentary info graphics (overlays "corners", "tags", "place", "pill")
  corners: { color: "#ffffff", len: 66, width: 4, inset: 70, opacity: 0.92, zoom: 0.06 },   // viewfinder corner marks; px at 1080
  tags: {                  // stacked fact tags, e.g. "≈ 500 people" (light) / "9,000 miles" (accent)
    font: "Poppins:700", size: 42, color: "#111111", bg: "#ffffff", bar: "#ff7112",
    accentFont: "Barlow Condensed:800i", accentSize: 50, accentColor: "#ffffff", accentBg: "#ff7112", accentBar: "#ffffff",
    subFont: "Poppins:500", subSize: 28, subColor: "#ffffff", subBg: "rgba(10,14,18,0.6)", pointer: true, x: 0.056, y: 0.86,
  },
  place: { font: "Montserrat:700", size: 40, color: "#ffffff", spacing: 3, pin: "#ff7112", pillBg: "#ff7112", pillColor: "#ffffff",
           pillFont: "Montserrat:600", pillSize: 22, radar: true, radarSize: 72, x: 0.045, y: 0.86 },
  pill: { font: "Montserrat:700", size: 30, color: "#111111", bg: "#ffffff", dot: "#ff7112", x: 0.045, y: 0.87 },
  // explainer / weather-map graphics (overlays "era", "header", "label"; stat variant "card"; headline variant "doc")
  era: { font: "Marcellus:400", size: 21, color: "rgba(255,255,255,0.88)", dash: "#e32b2b", dashW: 24, spacing: 1.6, right: 0.045, y: 0.072 },
  header: { font: "Montserrat:800", size: 26, color: "#ffffff", subFont: "Montserrat:500", subSize: 16, subColor: "rgba(255,255,255,0.72)",
            bar: "#e32b2b", barW: 5, spacing: 0.6, x: 0.052, y: 0.066, bg: null as null | string },
  label: { font: "Montserrat:800", size: 22, color: "#111111", bg: "#ffffff", subFont: "Montserrat:500", subSize: 14, subColor: "#555555",
           accentFont: "Montserrat:900", accentSize: 44, accentColor: "#ffffff", accentBg: "#e32b2b", kickerSize: 13,
           dot: "#ffffff", ring: "#e32b2b", bar: "#e32b2b", lowerSize: 28, lowerSubSize: 15, lowerX: 0.024, lowerY: 0.935 },
  statcard: { font: "Montserrat:800", size: 120, color: "#ffffff", labelFont: "Montserrat:700", labelSize: 26, labelColor: "#ffffff",
              bg: "rgba(14,16,24,0.78)", bar: "#8a63ff", spacing: 1.5 },
  doc: { titleFont: "Inter:800", titleSize: 46, bodyFont: "Inter:500", bodySize: 30, kickerColor: "#d0021b", bg: "#f5f3ef", w: 0.5,
         mark: "rgba(255,221,0,0.75)" },
  logo: null as null | { text?: string; img?: string; pos: string; opacity: number; size: number; font?: string; color?: string },
  progress: null as null | { color: string; h: number; pos: "top" | "bottom"; bg?: string },
};
export type Theme = typeof DEFAULT_THEME;

function isObj(x: any) { return x && typeof x === "object" && !Array.isArray(x); }
export function deepMerge<T>(base: T, over: any): T {
  if (!isObj(over)) return base;
  const out: any = Array.isArray(base) ? [...(base as any)] : { ...(base as any) };
  for (const k of Object.keys(over)) {
    const v = over[k];
    out[k] = isObj(v) && isObj((base as any)?.[k]) ? deepMerge((base as any)[k], v) : v;
  }
  return out;
}

// "Name:700" or "Name:800i" (i = italic)
export function font(spec?: string, fallbackWeight = 700): { fontFamily: string; fontWeight: number; fontStyle?: "italic" } {
  const s = spec || "Montserrat:800";
  const f = FONTS[s] as { family: string; weight: number; style?: string } | undefined;
  const ital = /i$/.test(s.split(":")[1] ?? "") ? { fontStyle: "italic" as const } : {};
  if (f) return { fontFamily: f.family, fontWeight: f.weight, ...ital };
  const [name, w] = s.split(":");
  const first = Object.values(FONTS)[0];
  return { fontFamily: `${name}, ${first ? first.family + "," : ""} Arial, Helvetica, sans-serif`, fontWeight: parseInt(w || String(fallbackWeight), 10), ...ital };
}

// shrink a font size until the widest line fits inside maxWidth (px). Fonts are loaded before anything renders.
export function fitSize(lines: string[], size: number, maxWidth: number, f: { fontFamily: string; fontWeight: number }, letterSpacing = 0) {
  let widest = 0;
  for (const ln of lines) {
    if (!ln) continue;
    try {
      const m = measureText({ text: ln, fontFamily: f.fontFamily, fontSize: size, fontWeight: String(f.fontWeight), letterSpacing: `${letterSpacing}px` } as any);
      widest = Math.max(widest, m.width);
    } catch { widest = Math.max(widest, ln.length * size * 0.6); }
  }
  if (widest <= maxWidth || widest === 0) return size;
  return Math.max(10, Math.floor(size * (maxWidth / widest) * 0.98));
}

export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const easeOut = Easing.bezier(0.22, 1, 0.36, 1);
export const k01 = (f: number, a: number, b: number, ease = easeOut) => interpolate(f, [a, b], [0, 1], { ...clamp, easing: ease });

export function shadowCss(on: boolean | string | undefined, u: number) {
  if (!on) return undefined;
  if (typeof on === "string") return on;
  return `0 ${4 * u}px ${14 * u}px rgba(0,0,0,0.85), 0 ${2 * u}px ${3 * u}px rgba(0,0,0,0.9)`;
}
export function strokeCss(color: string | undefined, w: number | undefined, u: number): React.CSSProperties {
  if (!w || !color) return {};
  return { WebkitTextStroke: `${w * u}px ${color}`, paintOrder: "stroke fill" } as React.CSSProperties;
}

// "*word*" -> accent colour. Returns [{t, accent}] pieces.
export function accentPieces(text: string): { t: string; accent: boolean }[] {
  const out: { t: string; accent: boolean }[] = [];
  const re = /\*([^*]+)\*/g;
  let last = 0, m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push({ t: text.slice(last, m.index), accent: false });
    out.push({ t: m[1], accent: true });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ t: text.slice(last), accent: false });
  return out;
}
export const stripAccents = (t: string) => t.replace(/\*/g, "");

// position keyword or [x, y] fractions -> centre point in px
export function posXY(pos: any, W: number, H: number): [number, number] {
  if (Array.isArray(pos)) return [pos[0] * W, pos[1] * H];
  const m: Record<string, [number, number]> = {
    center: [0.5, 0.5], top: [0.5, 0.18], bottom: [0.5, 0.8], left: [0.27, 0.5], right: [0.73, 0.5],
    tl: [0.27, 0.2], tr: [0.73, 0.2], bl: [0.27, 0.78], br: [0.73, 0.78], upper: [0.5, 0.33], lower: [0.5, 0.66],
  };
  const p = m[pos || "center"] || m.center;
  return [p[0] * W, p[1] * H];
}
