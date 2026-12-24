# Requirements

`python scripts/doctor.py` prints OK or MISSING for each of these.

## Always

- Python 3.10 or newer, with `pip install -r scripts/requirements.txt`
- `ffmpeg` and `ffprobe` on PATH (ffmpeg 8 is recommended)
- Node.js 22 or newer, for the HyperFrames CLI: `npx hyperframes@0.8.162` installs it at first use. The scripts are tested with that
  version and GSAP 3.14.2. Only route A (ffmpeg) works without it.
- Page and document captures: `pip install playwright pymupdf`, then `playwright install chromium` (`doctor.py` does not
  check these two)
- `yt-dlp`, included in the requirements, for reference links and subject footage. Keep it current. Its fallback needs
  `deno` or `node`.

## Recommended

| Package | What it adds |
|---|---|
| `faster-whisper` (with `av<17`) | word timings of the narration; without it, bring a transcript with word times |
| `torch`, `transformers`, `sentencepiece`, `protobuf` | the check that a clip shows its subject, and the grouping of the inventory (SigLIP, about 800 MB, downloaded once; a processor is enough) |
| a graphics card | much faster stills and renders |

## Optional

| Package or tool | What it adds |
|---|---|
| `psutil` | keeps analysis and device clips on 4 cores |
| `caffeinate` (part of macOS), `systemd-inhibit` (most Linux systems) | keep the computer awake during a job; Windows needs nothing |
| `demucs` | separates voice and effects (`analyze.py sound --stems`), slow on a processor |
| `cairosvg`, Inkscape or `rsvg-convert` | SVG logos to PNG |
| a RunPod account, an SSH key and `pod-dev.mjs` | rendering on a rented GPU ([render hosts](references/render-hosts.md)) |
| `NARA_API_KEY` (free) | direct search of the US National Archives |

No other account or key is needed. Cookies and logins are never used. Proxies are optional
([YouTube access](references/youtube-access.md)).

Scripts run themselves, and the programs they start, below normal priority: `VSR_PRIORITY=idle|below|normal`.
