# Requirements

`python scripts/doctor.py` prints OK or MISSING for each of these. `python scripts/onboard.py ask` says it in plain words, with the one command that installs
what is missing.

## Always

- Python 3.10 or newer, with `python -m pip install -r scripts/requirements.txt` (`python3` on a Mac or Linux). When pip answers "externally managed" (Homebrew, Debian): `python3 -m venv ~/.venvs/vsr`, `. ~/.venvs/vsr/bin/activate`, then the same command; that second line begins every new terminal
- `ffmpeg` and `ffprobe` on PATH (ffmpeg 8 is recommended)
- optional, Windows with several helpers at work: `python scripts/lib/ffgate_build.py` (needs `rustc`) builds a small gate
  in front of ffmpeg, so that not too many jobs run at once and the computer stays quick. Its source is `scripts/bin/ffgate.rs`;
  without it the installed ffmpeg is used directly
- Node.js 22 or newer, for the HyperFrames CLI: `npx hyperframes@0.8.162` installs it at first use. The scripts are tested with that
  version and GSAP 3.14.2. Only route A (ffmpeg) works without it.
- Page and document captures: `pip install playwright pymupdf`, then `playwright install chromium` (`doctor.py` sees whether playwright is there, not whether its browser is). Drawn films (`toon.py`) are drawn in the same browser, on the graphics card when there is one; drawn people in 3D sets (`toon3d.py`) need Node.js too (three.js comes by itself on the first call)
- `yt-dlp`, included in the requirements, for reference links and subject footage. Keep it current. Its fallback needs
  `deno` or `node`.

## Recommended

| Package | What it adds |
|---|---|
| `faster-whisper` (with `av<17`) | word timings of the narration, or of a person's own take (`creator.py plan`); without it, bring a transcript with word times |
| `torch`, `transformers`, `sentencepiece`, `protobuf` | the check that a clip shows its subject, and the grouping of the inventory (SigLIP, about 800 MB, downloaded once; a processor is enough) |
| `torch`, `transformers` and `python scripts/hear.py install` | ears for the sounds: which recording fits what happens in the picture, and a page of the finished film with what is heard under its pictures (CLAP, Apache-2.0, 618 MB, and AST, BSD-3-Clause, 346 MB, downloaded once; a processor is enough) |
| a graphics card | much faster stills and renders |

## Optional

| Package or tool | What it adds |
|---|---|
| `psutil` | the power switch and the memory guard: how many browsers and measuring programs run at once |
| `caffeinate` (part of macOS), `systemd-inhibit` (most Linux systems) | keep the computer awake during a job; Windows needs nothing |
| `demucs` | separates voice and effects (`analyze.py sound --stems`); quick only with a torch built for the graphics card, otherwise the tool takes a quick way without it |
| `rembg` with `onnxruntime` (and `pymatting` for finer edges) | cut-outs from photos (`source.py cutout`) |
| `fonttools` | `analyze.py text patch` |
| the model of [Robust Video Matting](https://github.com/PeterL1n/RobustVideoMatting/releases/tag/v1.0.0) (`rvm_mobilenetv3_fp32.onnx`, 14 MB) | the mask of the person in [creator mode](references/creator.md), only when something passes behind them or they ask for another light. GPL-3, so it is not in this skill; it goes to `~/.cache/video-style-replicator/models/` |
| `cairosvg`, Inkscape or `rsvg-convert` | SVG logos to PNG |
| a RunPod account, an SSH key and `pod-dev.mjs` | rendering on a rented GPU ([render hosts](references/render-hosts.md)) |
| `NARA_API_KEY` (free) | direct search of the US National Archives |

No other account or key is needed. Cookies and logins are never used. Proxies are optional
([YouTube access](references/youtube-access.md)).

Scripts run themselves, and the programs they start, below normal priority: `VSR_PRIORITY=idle|below|normal`.
