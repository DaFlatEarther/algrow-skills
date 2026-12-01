// Written by edit/stylelib.py from the fonts the plan uses. Do not edit by hand.
import { loadFont as f0, getInfo as g0 } from "@remotion/google-fonts/Montserrat";
const pick = (info: any, want: number) => {
  const ws = Object.keys(info.fonts?.normal ?? {}).map(Number).sort((a, b) => Math.abs(a - want) - Math.abs(b - want));
  return ws.length ? ws[0] : want;
};
const w0 = pick(g0(), 800);
const l0 = f0("normal", { weights: [String(w0)] as any, subsets: ["latin"] as any });
export const FONTS: Record<string, { family: string; weight: number }> = {
  "Montserrat:800": { family: l0.fontFamily, weight: w0 },
};
export const FONT_WAIT: Promise<void>[] = [l0.waitUntilDone()];
