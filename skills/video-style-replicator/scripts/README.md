# scripts/

One line per script: what it does, and its step in the SKILL.md pipeline
(0 setup, 2 analyse, 3 spec, 4 script / VO / plan, 5 sourcing, 6 build, 7 pre-render checks, 8 render,
9 post-render checks, 10 by-eye review). Every script prints its full usage in its docstring (`python X.py -h` or the top
of the file).

| Script | What it does | Step |
|---|---|---|
| `doctor.py` | checks that ffmpeg, Python packages and optional tools are installed | 0 |
| `requirements.txt` | Python packages (`pip install -r requirements.txt`) | 0 |
| `reap_channel.py` | a channel link -> picked videos, fetched windows, analysis, devices, `CHANNEL_STYLE.md` (`pick / fetch / analyze / devices / style / all / local`) | 2 |
| `channel_style.py` | what a channel's edit is made of, read across its videos (run by `reap_channel.py style`) | 2 |
| `style_devices.py` | what repeats across a channel's videos: shot mix, pace, devices, text, colours (run by `reap_channel.py devices`) | 2 |
| `reap_tools.py` | study and finish tools of a style rebuild: `sheets`, `seq`, `zoom`, `clips`, `reel`, `pair`, `done` | 2 |
| `style_pack.py` | turns the measured style into a HyperFrames style pack (`style.json`, `STYLE.md`, one template per device) | 2-3 |
| `analyze.py` | measures one video: shots, pacing, energy, cadence, camera mix, transitions, look, loudness, SFX on cuts, WPM, contact sheets | 2, 4, 9 |
| `shot_changes.py` | the one shot-change detector (used by analyze, camera_moves, match_diff); `compare` scores pace by segment type | 2, 9 |
| `merge_analyses.py` | merges several `analysis.json` into one profile (mean and spread per metric) | 2 |
| `events.py` | where things happen: cuts, pops, steps, holds as boxed regions, `timeline.png` and strips | 2 |
| `frames.py` | dense frame strip around one moment, for studying a device | 2, 7 |
| `clean_plate.py` | the background plate of a shot without what moves over it (and without its text) | 2 |
| `motion_curve.py` | tracks one element (x, y, scale, opacity) and names its easing | 2 |
| `easing.py` | fits a measured progress curve to named easings (GSAP name, cubic-bezier, spring) | 2 |
| `measure_text.py` | on-screen text from the pixels: caption cards, font match, text boxes, type-on speed | 2 |
| `character_measure.py` | flat 2D characters: outline width, proportions, eyes, palette, shading | 2 |
| `camera_moves.py` | camera move records per shot (move, speed, easing, overlays, events, triggers); `summary`, `plan`, `compare` | 2, 4, 9 |
| `camera_path.py` | frame-by-frame zoom / pan / roll curves of a shot | 2 |
| `look_grade.py` | the look and lighting of a picture (haze, tints, vignette, key light, ratios); `compare` | 2, 9 |
| `sound_map.py` | sound design: SFX per minute by kind, share on cuts, music bed under the voice | 2 |
| `captions.py` | burnt-in caption file (.ass) in the reference's style, from word timings | 6 |
| `library.py` | library-first sourcing: topic searches, one lookup per chosen video, whole downloads | 5 |
| `library_cut.py` | indexes the library once (SigLIP + hard cuts) and cuts every footage shot locally from the videos' body, clean windows only (clean_window), with review sheets | 5 |
| `clean_window.py` | one continuous take per window: full-frame-rate scan for hard cuts, dissolves, source black frames and slow dissolves; excludes dirty windows, spots montages, re-checks cut clips (`scan / find / check`; used by library_cut and yt_fast) | 5 |
| `lead_in.py` | a library video's body (past its intro, before its outro) and the flat-opening check of a clip's first 0.6 s (dark / still reported with it) | 5, 9 |
| `lib_verdicts.py` | turns a reviewer's letters for library candidates into `picks.json` (`--final` fails on an empty line) | 5 |
| `fastscan.py` | cached moment search in long videos (used by library and library_cut) | 5 |
| `real_assets.py` | real, subject-specific material before stock: logos, official media, store screens, wikis, Commons | 5 |
| `real_posts.py` | real public posts and comments as cards in the channel's look | 5 |
| `broll_search.py` | licensed stock and archive b-roll per line (Mixkit, Coverr, Commons, Openverse, NASA, Archive, LoC, NARA, YouTube CC) | 5 |
| `yt_fast.py` | paced, budgeted YouTube access with no cookies (search, lookup, byte ranges, request log) | 2, 5 |
| `subject_check.py` | does the clip show the subject (SigLIP); flags talking heads, games, slides | 5 |
| `clean_check.py` | rejects burnt-in logos, captions, slides, animation, dark / blurry / low-res clips | 5 |
| `candidates_sheet.py` | quick contact sheet of every downloaded candidate | 5 |
| `rank_pick.py` | `vision` strips for the eye check, then `pick` one clip per line with reasons, sheets and `CREDITS.md` | 5 |
| `objaverse_index.py` | free Creative Commons 3D models (Objaverse): index, search, download with credits | 5 |
| `normalize_clips.py` | every clip made render-safe before the build: stutter (duplicate-frame pattern, slowed footage) dropped or conformed by interpolation with a warp strip, HDR tone-mapped, bars cropped, cover-scaled, closed GOP + BT.709; slow-downs < 0.8x blended / interpolated (pod-safe) | 6 |
| `reframe_check.py` | the subject (the strongest saliency + motion blob; no-subject frames such as aerials are skipped) in the middle 60 % on the first, middle and last frame; push end points on it; suggests the push centre (`clips / plan / render`) | 6, 7, 9 |
| `render_edl.py` | route A: assembles an edit with ffmpeg from an EDL (moves, grade, mix, captions, overlays) | 6, 8 |
| `device_clip.py` | a short device clip from a HyperFrames project (no full render), side by side with the reference | 7 |
| `match_diff.py` | scores a rebuilt moment against the reference (timing, ink F1, SSIM, colour; device and style modes) | 7, 9 |
| `style_stats.py` | style distributions of two sets of frames or videos, for builds whose content differs | 7, 9 |
| `compare.py` | reference vs draft, metric by metric, PASS / CLOSE / OFF (also from stills + timeline before a render) | 7, 9 |
| `finish_audit.py` | code audit of a HyperFrames build in headless Chrome: tilt, pop-ins, arrows, text, read time, variety (render host) | 7 |
| `finish_probe.mjs` | seeks the project frame by frame in headless Chrome for finish_audit | 7 |
| `finish_probe.js` | injected into the page: reads DOM, SVG and canvas draws per frame for finish_audit | 7 |
| `review_sheets.py` | dense review sheets for the fresh vision reviewer (from an audit, or `--video` from any render) | 7, 10 |
| `qa_gate.py` | **the post-render gate**: runs every render scan below plus its own edge-band, micro-shot, black-frame, stutter, loudness, music-to-voice and timeline checks (unplanned cuts, stray frames, lead-ins, reframe); one table, `qa_gate.json`, exit 1 on any blocker | 9 |
| `render_doctor.py` | the cause of every black / frozen hit in `qa_gate.json` (part join, clip ran out, black or still source, lost frames; designed dark cards excused) and the parts to render again | 9 |
| `render_scan.py` | whole-film scan: one-frame flashes, GPU-filter shapes, the project source check, frozen stretches | 9 (via qa_gate) |
| `loop_scan.py` | loops / repeats and short freezes inside a shot | 9 (via qa_gate) |
| `frame_scan.py` | standard-library frame scan (bare render pods): flashes, flat slabs, freezes, grade pops, micro-shots, edge bands | 8 (per part), 9 (via qa_gate) |
| `cut_strips.py` | sheets of frames -2..+3 around every cut, for the by-eye cut review | 9-10 (via qa_gate) |
