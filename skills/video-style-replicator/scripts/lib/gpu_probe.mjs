// HyperFrames tests the graphics card for 2 s and falls back to the processor without a word when the test is late: on a busy PC it needs longer.
// Loaded through NODE_OPTIONS by local_render.py. Nothing installed is changed; on a Node without registerHooks nothing happens.
import * as m from 'node:module';
m.registerHooks?.({ load(url, ctx, next) {
  const r = next(url, ctx);
  if (!url.includes('/hyperframes/dist/') || !r.source) return r;
  const s = r.source.toString(), t = s.replace(/(GPU_PROBE_TIMEOUT_MS\w* = )2e3/g, '$125e3');
  return t === s ? r : { ...r, source: t };
} });
