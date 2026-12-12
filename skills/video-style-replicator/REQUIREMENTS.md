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
- **HyperFrames** (`npx hyperframes`, Node.js) to build the edit as HTML (graphics, cards, camera moves). The ffmpeg-only path does not need it.
- **yt-dlp** (in `requirements.txt`; keep it current) for reference links and YouTube b-roll. Its fallback lookup wants `deno` or `node` on PATH.

## Optional
| package | what it adds |
|---|---|
| `faster-whisper` | transcripts, word timings, words per minute |
| `torch` `transformers` `sentencepiece` `protobuf` | the b-roll subject check (SigLIP, about 800 MB, downloaded once; CPU is fine) |
| `psutil` | idle priority for the heavy steps |
| `demucs` | voice / effects separation for `sound_map.py --stems` (slow on CPU) |
| `cairosvg` | SVG logos to PNG in `real_assets.py` (else inkscape or rsvg-convert) |

## Accounts and keys
None. No cookies, logins or paid APIs. Proxies are optional (`BROLL_PROXIES` or `BROLL_PROXIES_FILE`) and only add YouTube lanes.
