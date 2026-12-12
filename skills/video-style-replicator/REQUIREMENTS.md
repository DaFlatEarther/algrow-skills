# Requirements

## Needed
- Python 3.10 or newer
- `ffmpeg` and `ffprobe` on PATH
- The Python packages in `scripts/requirements.txt`:

```bash
pip install -r scripts/requirements.txt
python scripts/doctor.py        # prints OK / MISSING for every tool
```

## Needed for some paths
- **HyperFrames** (`npm i -g hyperframes`, Node.js) to build the edit as HTML (graphics, cards, camera moves) and for the pre-render code audit (`qa_gate.py audit` drives its headless Chrome). The ffmpeg-only path does not need it.
- **yt-dlp** (in `requirements.txt`; keep it current) for reference links and YouTube b-roll. Its fallback lookup wants `deno` or `node` on PATH.

## Optional
| package | what it adds |
|---|---|
| `faster-whisper` (with `av<17`) | transcripts, word timings, words per minute (a GPU without its CUDA libraries falls back to the CPU) |
| `torch` `transformers` `sentencepiece` `protobuf` | the b-roll subject check and the builder's same-subject dissolves (SigLIP, about 800 MB, downloaded once; CPU is fine; without it the builder falls back to OpenCV feature matches) |
| `psutil` | keeps the channel reap and device clips on 4 cores (priority itself needs nothing) |
| `demucs` | voice / effects separation for `analyze.py sound --stems` (slow on CPU) |
| `cairosvg` | SVG logos to PNG in `source.py real` (else inkscape or rsvg-convert) |


## Priority
Every entry point runs itself and the programs it starts below normal priority, with Windows efficiency-mode throttling
off (no package needed; a no-op where the OS has no such setting). `VSR_PRIORITY=idle|below|normal` changes it.

## Accounts and keys
None. No cookies, logins or paid APIs. Proxies are optional (`BROLL_PROXIES` or `BROLL_PROXIES_FILE`) and only add YouTube lanes.
