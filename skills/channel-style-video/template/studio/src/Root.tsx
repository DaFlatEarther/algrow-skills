import React from "react";
import { Composition } from "remotion";
import { StyleVideo } from "./StyleVideo";
import tl from "./timeline.json";

const t = tl as any;
export const RemotionRoot: React.FC = () => (
  <Composition id="StyleVideo" component={StyleVideo} durationInFrames={Math.max(1, t.durationInFrames || 1)}
    fps={t.fps || 30} width={t.width || 1920} height={t.height || 1080} />
);
