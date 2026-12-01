// channel-style-video composition ("StyleVideo"). Everything comes from src/timeline.json, written by
// edit/stylelib.py from edit/plan.json + research/style.json. Layers, bottom to top:
//   footage (shots, with the theme's colour look) -> look overlays (tint, vignette, grain, scanlines, letterbox)
//   -> graphics (overlays) -> captions -> cut overlays (dip / flash / light leak) -> logo + progress bar -> fade out.
// Sound is ONE pre-mixed file (m/mix.wav: voice, music with ducking, sound effects, clip sound), so the picture and
// the mix can never drift, and renders are muted + muxed (tools/render.sh).
import React, { useEffect, useState } from "react";
import { AbsoluteFill, Audio, Sequence, continueRender, delayRender, interpolate, staticFile, useCurrentFrame } from "remotion";
import tl from "./timeline.json";
import { FONT_WAIT } from "./fonts.gen";
import { DEFAULT_THEME, Theme, deepMerge, clamp } from "./parts/theme";
import { ShotBody, ShotFx, ShotT } from "./parts/Shot";
import { OverlayView, OverlayT } from "./parts/Overlays";
import { CaptionChunk, CapChunk } from "./parts/Captions";
import { LookOver, VhsDefs, TransOver, Logo, Progress } from "./parts/Look";

const T = tl as any;
const TH: Theme = deepMerge(DEFAULT_THEME, T.theme ?? {});
const SHOTS = (T.shots ?? []) as ShotT[];
const OVERLAYS = (T.overlays ?? []) as OverlayT[];
const CAPS = (T.captions ?? []) as CapChunk[];
const TRANS = (T.trans ?? []) as { at: number; type: string; d: number }[];

function useFontsReady() {
  const [handle] = useState(() => delayRender("fonts"));
  const [ready, setReady] = useState(false);
  useEffect(() => {
    Promise.all(FONT_WAIT).catch(() => undefined).then(() => { setReady(true); continueRender(handle); });
  }, [handle]);
  return ready;
}

const Footage: React.FC = () => {
  const L = TH.look;
  const filt = [L.filter, L.bw ? "grayscale(1)" : "", L.vhs > 0 ? "url(#vhs)" : ""].filter(Boolean).join(" ");
  return (
    <AbsoluteFill style={{ filter: filt || undefined }}>
      {SHOTS.map((s) => (
        <Sequence key={s.id} from={s.from_} durationInFrames={Math.max(1, s.dur + (s.tail ?? 0))} layout="none" name={`shot ${s.id} ${s.layout}`}>
          <AbsoluteFill style={{ filter: [s.look?.filter, s.look?.bw ? "grayscale(1)" : ""].filter(Boolean).join(" ") || undefined }}>
            <ShotFx s={s}><ShotBody s={s} th={TH} part={s.layout === "card" ? "bg" : undefined} /></ShotFx>
          </AbsoluteFill>
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

// words on card shots are drawn ABOVE the colour grade (a heavy grade must never dim or tint text)
const CardText: React.FC = () => (
  <>
    {SHOTS.filter((s) => s.layout === "card" && (s.text || s.sub || s.num)).map((s) => (
      <Sequence key={"ct" + s.id} from={s.from_} durationInFrames={Math.max(1, s.dur + (s.tail ?? 0))} layout="none" name={`card text ${s.id}`}>
        <ShotFx s={s}><ShotBody s={s} th={TH} part="text" /></ShotFx>
      </Sequence>
    ))}
  </>
);

export const StyleVideo: React.FC = () => {
  const ready = useFontsReady();
  const frame = useCurrentFrame();
  const D = T.durationInFrames as number;
  const fo = T.fadeOut ?? 20;
  const fadeOut = fo > 0 ? interpolate(frame, [D - fo, D - 1], [0, 1], clamp) : 0;
  if (!ready) return <AbsoluteFill style={{ background: "#000" }} />;
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {TH.look.vhs > 0 ? <VhsDefs amt={TH.look.vhs} /> : null}
      <Footage />
      <LookOver th={TH} />
      <CardText />
      {OVERLAYS.map((o) => (
        <Sequence key={o.id} from={o.from_} durationInFrames={Math.max(1, o.dur)} layout="none" name={`${o.type} ${o.id}`}>
          <OverlayView o={o} th={TH} />
        </Sequence>
      ))}
      {TH.captions.mode !== "none" ? CAPS.map((c, i) => (
        <Sequence key={"c" + i} from={c.from_} durationInFrames={Math.max(1, c.dur)} layout="none" name={`cap ${i}`}>
          <CaptionChunk c={c} th={TH} />
        </Sequence>
      )) : null}
      {TRANS.map((t, i) => (
        <Sequence key={"t" + i} from={Math.max(0, t.at - Math.round(t.d / 2))} durationInFrames={Math.max(1, t.d)} layout="none" name={`trans ${t.type}`}>
          <TransOver type={t.type} d={t.d} seed={`t${i}`} />
        </Sequence>
      ))}
      <Logo th={TH} />
      <Progress th={TH} total={D} />
      {fadeOut > 0 ? <AbsoluteFill style={{ background: "#000", opacity: fadeOut }} /> : null}
      {T.audio?.mix ? <Audio src={staticFile(T.audio.mix)} /> : null}
    </AbsoluteFill>
  );
};
