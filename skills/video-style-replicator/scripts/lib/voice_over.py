"""voice_over.py - from a script to a voice-over: helper of `scripts/voice.py`, and what run.py says while a film has no voice yet.

Who speaks is always a voice ID or a finished file of the user. The words are sent to the voice service the user already has: a voice tool among the agent's
own tools (any), or Algrow with the key of this computer (ElevenLabs, Stealth and MiniMax voices; paid per character from their balance, a script of ten minutes
costs a few cents). Nothing is paid twice: beside the mp3 lies NAME.voice.json with the script, the voice and the job, and the same request is not sent again."""
import hashlib
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import host
import profile_file

TEXT = (".txt", ".md", ".markdown")
SOUND = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus")
PICTURE = (".mp4", ".mov", ".mkv", ".webm")
MODEL = "eleven_v4"
ACTS = ("eleven_v4", "eleven_v4_turbo", "eleven_v3")          # these act out [whispers]; every other model reads it aloud
PER_MIN = 155                                                 # words a minute, before a real take is measured
LEAST = 200                                                   # characters, ElevenLabs and MiniMax


# ------------------------------------------------------------------------------------------------------------------ the words
def spoken(text, tags=True, marks=False):
    """only what is said: without headings, comments, links' addresses and markdown signs. tags False: without [directions] too. The stops of the script, [1.4], are never sent to a voice
    (marks True: they stay, for voice_pauses.py)"""
    t = re.sub(r"(?s)<!--.*?-->|```.*?```", "", text.lstrip("\ufeff").replace("\r\n", "\n"))
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"\[([^\]]+)\]\((?:https?:|#|/)[^)]*\)", r"\1", t)
    t = re.sub(r"https?://\S+", "", t)
    rows = [re.sub(r"^\s*(?:>|[-*+]\s)\s*", "", r) for r in t.split("\n") if not re.match(r"^\s*(?:#{1,6}\s|-{3,}\s*$|={3,}\s*$|\|)", r)]
    t = re.sub(r"(\*\*|__|`)", "", "\n".join(rows))
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"\1", t)
    if not marks:
        t = re.sub(r"\[\d+(?:\.\d+)?\s*s?\]", "", t)
    if not tags:
        t = re.sub(r"\[[^\]\n]{1,60}\]", "", t)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r" ?\n ?", "\n", re.sub(r"[ \t]+", " ", t))).strip()


def words(t):
    return len(re.findall(r"[^\W_]+(?:['\u2019-][^\W_]+)*", re.sub(r"\[[^\]\n]{1,60}\]", "", t)))


def script_of(st):
    """the script this film starts from (a text file named with --content, or input/script.txt|md), or None"""
    c, d = str(st.get("content") or "").strip().strip("\"'"), Path(st["dir"])
    for p in ([Path(c), d / c] if c.lower().endswith(TEXT) else []) + [d / "input" / f"script{x}" for x in TEXT]:
        try:
            if p.is_file():
                return p
        except OSError:
            pass
    return None


def recording(st):
    """the finished voice of this film, or None"""
    c, d = str(st.get("content") or "").strip().strip("\"'"), Path(st["dir"])
    for p in ([Path(c), d / c] if c.lower().endswith(SOUND) else []) + [d / "input" / f"voice{x}" for x in SOUND] + [d / "build" / "voice.wav"]:
        try:
            if p.is_file():
                return p
        except OSError:
            pass
    return None


def todo(st, me="voice.py", first="onboard.py"):
    """for run.py: what is missing until this film has a voice, in a few lines; [] when there is one"""
    if recording(st):
        return []
    s, p, now = script_of(st), st.get("profile") or {}, profile_file.read()
    c = str(st.get("content") or "").strip("\"' ")
    if not s and (c.lower().endswith(SOUND + PICTURE) or c and any((q / c).is_dir() for q in (Path(), Path(st["dir"])))):
        return []                                            # files they bring: a recording, one per chapter, their own take
    v = p.get("voice_id") or now.get("voice_id")
    out = []
    if s:
        n = words(spoken(s.read_text(encoding="utf-8", errors="replace"), False))
        out.append(f"The film starts from a script ({n} words, about {n / PER_MIN:.1f} minutes). Its voice-over comes first: every cut is timed on its words")
    if (p.get("voice") or now.get("voice")) == "own":
        return out + ["The user brings the voice-over themselves: ask for the mp3 now" + (", spoken from this script" if s else "") + f". Put it into {Path(st['dir']) / 'input' / 'voice.mp3'}"]
    if not s:
        return [f"No script yet. ASK THE USER: \"Send me your script, or your finished voice-over (mp3).\" Then {Path(st['dir']) / 'input' / 'script.txt'} or input/voice.mp3. Never write it for them: nothing is planned before it is there"]
    if not v:
        out.append(f"No voice chosen yet. ASK THE USER: \"Send me a voice ID, or a finished voice-over (mp3).\" They know none: {host.VOICE_FIND or f'`{me} find "calm narrator"` gives three to listen to'}. Keep it: {first} save --voice-id ID")
    if host.VOICE_TOOL:
        return out + [host.VOICE_TOOL.format(script=s or "input/script.txt", voice=v or "ID", out=Path(st["dir"]) / "input" / "voice.mp3")]
    return out + [f"{me} make {s or 'input/script.txt'} --voice {v or 'ID'} --out {Path(st['dir']) / 'input' / 'voice.mp3'}   (or the voice tool among your own tools, with this ID; its file goes to the same place)"]


# ------------------------------------------------------------------------------------------------------------------ the service
class No(RuntimeError):
    """a refusal, with words for the user"""
    code = 0


class Service:
    """voices over Algrow, with the user's own key"""
    def __init__(self, key, api="https://api.algrow.online"):
        if host.VOICE:
            raise No(host.VOICE)
        self.k, self.api = key, api

    def ask(self, method, path, form=None, tmo=90):
        h, data = {"Authorization": "Bearer " + self.k, "Accept": "application/json", "User-Agent": "video-style-replicator/1.0"}, None
        if form is not None:
            b = uuid.uuid4().hex
            data = "".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in form.items()).encode("utf-8") + f"--{b}--\r\n".encode()
            h["Content-Type"] = "multipart/form-data; boundary=" + b
        try:
            with urllib.request.urlopen(urllib.request.Request(self.api + path, method=method, headers=h, data=data), timeout=tmo) as f:
                return json.loads(f.read())
        except urllib.error.HTTPError as e:
            t = e.read()[:600].decode("utf-8", "replace").replace(self.k, "[key]")
            try:
                t = json.loads(t).get("error") or t
            except (ValueError, AttributeError):
                pass
            x = No({401: "Algrow does not accept the key of this computer", 402: "the Algrow balance is too low for this voice-over (nothing was charged). The user adds money on Algrow, in Settings, Balance"}.get(e.code, str(t)[:300]))
            x.code = e.code
            raise x from None
        except (OSError, ValueError) as e:
            raise No(f"Algrow cannot be reached right now ({type(e).__name__})") from None

    def balance(self):
        try:
            return float(self.ask("GET", "/api/credits", tmo=30)["balance"]["usd"])
        except (No, KeyError, TypeError, ValueError):
            return None

    def price(self, provider, model, fast, n):
        """dollars for n characters, or None when the list cannot be read"""
        name = {"elevenlabs": ("elevenlabs-v4" if model == "eleven_v4" else "elevenlabs-fast") if fast else "elevenlabs"}.get(provider, provider)
        try:
            r = next(x for x in self.ask("GET", "/api/media-prices", tmo=30)["prices"]["voice"] if x["model"] == name)
            b = r.get("block_chars") or 1
            return -(-n // b) * b * r["usd_per_million"] / 1e6
        except (No, KeyError, TypeError, StopIteration):
            return None

    def voices(self, provider="elevenlabs", **q):
        path = {"elevenlabs": "/api/voices", "stealth": "/api/voices/stealth", "minimax": "/api/voices/minimax"}[provider]
        return self.ask("GET", path + "?" + urllib.parse.urlencode({k: v for k, v in q.items() if v}), tmo=45).get("voices") or []

    def who(self, voice):
        """(service, its entry) of a voice ID the service lists, or (None, None): it may still speak (a voice of the user's own)"""
        for p in ("elevenlabs", "stealth", "minimax"):
            try:
                for v in self.voices(p, search=voice) if p != "minimax" else self.voices(p):
                    if v.get("voice_id") == voice:
                        return p, v
            except No as e:
                if e.code == 401:
                    raise
        return None, None

    def wait(self, job, say=print, limit=1800):
        t = last = time.time()
        while time.time() - t < limit:
            try:
                r = self.ask("GET", f"/api/job-status/{job}", tmo=60)
            except No as e:
                if e.code in (401, 404):
                    raise
                r = {}
            if r.get("status") == "completed" and r.get("audio_url"):
                return r["audio_url"]
            if r.get("status") == "failed":
                raise No(r.get("error_message") or r.get("error") or "the voice service gave no reason")
            if time.time() - last > 30:
                last = time.time()
                say(f"  still speaking, {last - t:.0f} s")
            time.sleep(3)
        raise No("no answer after half an hour. The same command asks for the same job again and pays nothing twice")


def seconds(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    try:
        return float(r.stdout)
    except ValueError:
        return 0.0


def note(out):
    return Path(out).with_suffix(".voice.json")


def to_pace(take, out, has, wants, slow=.93, fast=1.08):
    """the same take, faster or slower without another pitch, never further than an ear forgives -> (factor, seconds)"""
    k = max(slow, min(fast, wants / has))
    k = 1.0 if abs(k - 1) < .015 else round(k, 3)
    if k == 1:
        Path(out).write_bytes(Path(take).read_bytes())
    else:
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "2", "-i", str(take), "-af", f"atempo={k}", "-c:a", "libmp3lame", "-q:a", "2", str(out)], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        if r.returncode:
            raise No(f"the pace could not be changed: {r.stderr.strip()[-200:]}")
    return k, round(seconds(out), 2)


def make(sv, text, voice, out, provider=None, model=MODEL, fast=False, say=print, **how):
    """speaks `text` into `out` (mp3). Returns {seconds, words, usd, again}"""
    out, N = Path(out), note(out)
    known, entry = sv.who(voice)
    provider = provider or known or "elevenlabs"
    if entry and entry.get("fast_only") and not fast:
        fast = True
        say("  this voice only speaks on the service's Fast line, which costs more")
    text = spoken(text, provider == "stealth" or provider == "elevenlabs" and model in ACTS)
    if not text:
        raise No("there is nothing to say in this script")
    if provider != "stealth" and len(text) < LEAST:
        raise No(f"this text has {len(text)} characters, and this service speaks {LEAST} or more. Give it more of the script")
    form = dict(script=text, voice_id=voice, provider=provider)
    if provider == "elevenlabs":
        form.update(model_id=model, **{k: v for k, v in how.items() if v is not None}, **({"fast": "true"} if fast else {}))
    elif how.get("speed") is not None:
        form["speaking_rate" if provider == "stealth" else "speed"] = how["speed"]
    mark = hashlib.sha256(json.dumps(form, sort_keys=True, default=str).encode()).hexdigest()
    try:
        old = json.loads(N.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    name = f"{entry['name']} ({voice})" if entry and entry.get("name") not in (None, voice) else voice
    if old.get("mark") == mark and old.get("done") and out.is_file():
        return dict(old, again=True)
    if old.get("mark") != mark or not old.get("job"):
        usd, have = sv.price(provider, model, fast, len(text)), sv.balance()
        say(f"{words(text)} words, {len(text)} characters, voice {name}, {provider}" + (f" {model}" if provider == "elevenlabs" else "") + (f": ${usd:.3f}" if usd is not None else "") +
            (f" of the ${have:.2f} on the user's balance" if have is not None else ""))
        if usd is not None and have is not None and usd > have:
            raise No("the Algrow balance is too low for this voice-over (nothing was charged). The user adds money on Algrow, in Settings, Balance")
        r = sv.ask("POST", "/api/generate-simple", form)
        if not r.get("job_id"):
            raise No(str(r.get("error") or "the service took no job")[:300])
        old = dict(mark=mark, job=str(r["job_id"]), voice=voice, name=(entry or {}).get("name") or voice, provider=provider, model=form.get("model_id"), fast=fast, usd=usd,
                   settings={k: v for k, v in form.items() if k not in ("script", "voice_id", "provider")}, characters=len(text), words=words(text))
        out.parent.mkdir(parents=True, exist_ok=True)
        N.write_text(json.dumps(old, indent=1, ensure_ascii=False), encoding="utf-8")
    else:
        say("  this script is being spoken already: asking for it, nothing new is paid")
    try:
        url = sv.wait(old["job"], say)
    except No as e:
        if e.code in (0, 404) and "half an hour" not in str(e) and "reached" not in str(e):
            N.unlink(missing_ok=True)                           # a job that failed is paid back: the next call asks anew
        raise
    tmp = out.with_name(out.stem + ".part" + out.suffix)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=180) as f:
        tmp.write_bytes(f.read())
    s = seconds(tmp)
    if s < 1:
        raise No(f"the file of the service holds no sound ({tmp})")
    tmp.replace(out)
    old.update(done=True, seconds=round(s, 2), url=url)
    N.write_text(json.dumps(old, indent=1, ensure_ascii=False), encoding="utf-8")
    return dict(old, again=False)
