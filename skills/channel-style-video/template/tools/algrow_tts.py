#!/usr/bin/env python3
"""Minimal Algrow TTS client (the workflow's algrow-tts.mjs is not on this machine).

Measured 2026-09-22 against api.algrow.online:
  POST /api/generate-simple   form-urlencoded: script, voice_id, provider  -> {job_id, status: pending}
  GET  /api/job-status/<id>   -> {status: pending|processing|completed|failed, ...}
Auth: Authorization: Bearer <key>, key in ~/.config/algrow/api.key.

Rules kept from the workflow: >= 200 characters per request (shorter ones hang ~30 min),
hard kill timeout, never overwrite an existing take.

  python3 algrow_tts.py submit --text-file t.txt --voice <id> --provider stealth --out take.mp3
  python3 algrow_tts.py poll --job <job_id> --out take.mp3
"""
import argparse, json, os, sys, time
from pathlib import Path
import requests

BASE = "https://api.algrow.online"
_KF = Path("~/.config/algrow/api.key").expanduser()
KEY = _KF.read_text().strip() if _KF.exists() else ""
H = {"Authorization": f"Bearer {KEY}", "Accept": "application/json"}
MIN_CHARS = 200


def find_url(obj):
    """First http(s) URL in the job payload that looks like audio."""
    if isinstance(obj, dict):
        for k in ("audio_url", "url", "file_url", "download_url", "result_url", "output_url"):
            v = obj.get(k)
            if isinstance(v, str) and v.startswith("http"):
                return v
        for v in obj.values():
            u = find_url(v)
            if u:
                return u
    elif isinstance(obj, list):
        for v in obj:
            u = find_url(v)
            if u:
                return u
    return None


def poll(job, out: Path, timeout_s=900):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout_s:
        r = requests.get(f"{BASE}/api/job-status/{job}", headers=H, timeout=30)
        d = r.json()
        st = d.get("status")
        if st != last:
            print(f"[{time.time()-t0:5.0f}s] status={st} detail={d.get('status_detail_message')}", flush=True)
            last = st
        if st in ("completed", "complete", "done", "success", "finished"):
            url = find_url(d)
            (out.parent / (out.stem + ".job.json")).write_text(json.dumps(d, indent=2))
            if not url:
                print("COMPLETED but no audio URL in payload:", json.dumps(d)[:800])
                return 2
            if out.exists():
                print(f"REFUSED: {out} exists (takes are never overwritten)")
                return 3
            a = requests.get(url, timeout=120)
            a.raise_for_status()
            out.write_bytes(a.content)
            print(f"SAVED {out} ({len(a.content)} bytes) from {url}")
            return 0
        if st in ("failed", "error", "cancelled"):
            print("FAILED:", json.dumps(d)[:800])
            return 4
        time.sleep(8)
    print(f"TIMEOUT after {timeout_s}s; job {job} still {last}")
    return 5


def submit(text_file, voice, provider, out: Path):
    text = Path(text_file).read_text().strip()
    if len(text) < MIN_CHARS:
        print(f"REFUSED: {len(text)} chars < {MIN_CHARS}; merge with a neighbour, never pad.")
        return 1
    if out.exists():
        print(f"REFUSED: {out} exists")
        return 3
    data = {"script": text, "voice_id": voice}
    if provider:
        data["provider"] = provider
    for k in ("stealth_model", "temperature", "speaking_rate"):
        v = os.environ.get("ALGROW_" + k.upper())
        if v:
            data[k] = v
    r = requests.post(f"{BASE}/api/generate-simple", headers=H, data=data, timeout=120)
    d = r.json()
    print("submit:", r.status_code, d.get("job_id"), d.get("status"))
    if not d.get("job_id"):
        print(json.dumps(d)[:800])
        return 4
    (out.parent / (out.stem + ".submit.json")).write_text(json.dumps(d, indent=2))
    return poll(d["job_id"], out)


def credits():
    r = requests.get(f"{BASE}/api/credits", headers=H, timeout=30)
    d = r.json()
    st = d.get("stealth_characters", {}); tt = d.get("tts_characters", {}); cr = d.get("credits", {})
    print(f"plan: {d.get('plan')}")
    print(f"Stealth voice characters left: {st.get('remaining')}  (Stealth 2.0 uses 2 per character of script)")
    print(f"other TTS characters left: {tt.get('remaining')}   Algrow credits left: {cr.get('remaining')}")
    return 0


def voices(words):
    """search the bundled Stealth voice list (library/stealth_voices.tsv): all words must appear in name/description"""
    skill = os.environ.get("SV_SKILL") or os.path.expanduser("~/.claude/skills/channel-style-video")
    f = Path(skill) / "library" / "stealth_voices.tsv"
    if not f.exists():
        print("voice list missing:", f); return 1
    ws = [w.lower() for w in words]
    n = 0
    for ln in f.read_text().splitlines()[1:]:
        vid, name, desc = (ln.split("\t") + ["", ""])[:3]
        text = f"{name} {desc}".lower()
        if all((" " + w) in (" " + text) or w in text.split() for w in ws):
            print(f"{vid} | {desc[:150]}"); n += 1
    print(f"{n} voices" + ("" if n else " - try fewer words, e.g. 'american male'"))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("submit"); s.add_argument("--text-file", required=True); s.add_argument("--voice", required=True)
    s.add_argument("--provider", default="stealth"); s.add_argument("--out", required=True)
    s.add_argument("--rate", help="speaking rate, e.g. 1.0 (0.85-1.15)"); s.add_argument("--temp", help="temperature, e.g. 1.1")
    s.add_argument("--model", help="Stealth model, e.g. 2.0")
    p = sp.add_parser("poll"); p.add_argument("--job", required=True); p.add_argument("--out", required=True)
    sp.add_parser("credits")
    v = sp.add_parser("voices"); v.add_argument("words", nargs="*")
    a = ap.parse_args()
    if a.cmd == "credits":
        sys.exit(credits())
    if a.cmd == "voices":
        sys.exit(voices(a.words))
    if a.cmd == "submit":
        for flag, env in (("rate", "ALGROW_SPEAKING_RATE"), ("temp", "ALGROW_TEMPERATURE"), ("model", "ALGROW_STEALTH_MODEL")):
            if getattr(a, flag):
                os.environ[env] = getattr(a, flag)
    out = Path(a.out).expanduser().resolve()
    sys.exit(submit(a.text_file, a.voice, a.provider, out) if a.cmd == "submit" else poll(a.job, out))
