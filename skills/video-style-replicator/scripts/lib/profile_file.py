"""profile_file.py - the answers of the first use on this computer: `scripts/onboard.py` asks and saves them, run.py and the tools read them.

    ~/.video-style-replicator.json     one small file in the user's home folder, outside the skill, so that an update of the skill leaves it alone
                                       ($BROLL_STATE_DIR/profile.json when that is set: it moves with the other state files)

It holds choices, a link and the PATH of a proxy file. Never a key and never a proxy: what looks like one is refused, and nothing repeats it.
Who reads what: priority.py the power, yt_fast.py the proxy file, run.py the rest (`adopt`: into the RUN.json of a new job, which then keeps it).
Small on purpose: priority.py reads it at every start. Standard library only."""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

try:
    import host
except ImportError:                                              # priority.py also runs alone, on a rented machine
    host = None

DEFAULTS = dict(downloads="home", proxies_file="", voice="make", voice_id="", voice_service="", music="yes", power="usable", format="16:9", length="10min", language="", channel="")
CHOICES = dict(downloads=("algrow", "proxies", "home"), voice=("make", "own"), music=("yes", "no", "each"), power=("usable", "full", "light"), format=("16:9", "9:16"))
LENGTH = {"16:9": "10min", "9:16": "1min"}                       # the usual length of a shape, when nobody names one
POWER = {"usable": "normal", "full": "full", "light": "light"}   # the words of the question -> the switch of priority.py
OF_A_JOB = ("music", "voice", "voice_id", "voice_service", "format", "length", "language")
A_PROXY = re.compile(r"^(?:\w+://)?(?:[^@\s/]+@)?[\w.-]*[\w]:\d{2,5}(?::\S*)?/?$")
_told = set()
_algrow = {}
NOT_NOW = {401: "Algrow does not accept the key of this computer", 402: "the Algrow subscription is not active (a payment is open, or the plan ended): the billing page on Algrow shows it",
           403: "the Algrow plan does not include downloads for this key"}


def path():
    d = os.environ.get("BROLL_STATE_DIR")
    if os.environ.get("VSR_PROFILE"):                                      # a program keeps the answers given inside it apart from those given outside
        return Path(os.environ["VSR_PROFILE"])
    return Path(d) / "profile.json" if d else Path.home() / ".video-style-replicator.json"


def read():
    """the saved answers, whole and valid; {} when nobody has answered yet or the file cannot be read (then the questions come again)"""
    try:
        d = json.loads(path().read_text(encoding="utf-8"))
        return {k: d[k] if isinstance(d.get(k), str) and d[k] in CHOICES.get(k, (d[k],)) else v for k, v in DEFAULTS.items()} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write(p):
    f = path()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f"{f.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(dict(p, saved=time.strftime("%Y-%m-%d")), indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(f)


# ------------------------------------------------------------------------------------------------------- what may be saved
def proxies_in(text):
    """(the full path of the proxy file, how many proxies are in it), or ValueError with words for the user. Nothing of the file or of a pasted proxy is repeated"""
    t = text.strip().strip("\"'")
    f = Path(os.path.abspath(os.path.expanduser(t.splitlines()[0] if t else ".")))
    if not f.exists() and re.search(r"[:@\n]", re.sub(r"^[A-Za-z]:(?=[\\/])", "", t)):         # said without repeating it: it may hold a password
        raise ValueError("that is a proxy, not a file. Put the proxies into a text file, one per line, and give me the path of that file")
    if not t or f.is_dir():
        raise ValueError("I need the path of the text file itself, not of a folder")
    if not f.is_file():
        raise ValueError(f"there is no file at {f}. Please check the path")
    try:
        rows = [x.strip() for x in f.read_text(encoding="utf-8-sig").splitlines()]
    except UnicodeDecodeError:
        raise ValueError("this file is not plain text. Save it as a text file (UTF-8), one proxy per line") from None
    except OSError as e:
        raise ValueError(f"this file cannot be opened ({e.strerror})") from None
    n = sum(bool(A_PROXY.match(x)) for x in rows if x and not x.startswith("#"))
    if not n:
        raise ValueError("no line of this file looks like a proxy. One per line: host:port, or host:port:user:password")
    return str(f), n


def cleaned(key, value):
    """an answer as it is stored, or ValueError with words for the user"""
    v = " ".join(value.split())
    if key == "proxies_file":
        return proxies_in(value)[0]
    if key == "length":
        m = re.match(r"(?i)^(\d{1,3})(?: ?(?:-|to) ?(\d{1,3}))? ?(s|sec|second|m|min|minute|h|hour)s?$", v)
        if not m:
            raise ValueError("the length is a number with its unit, for example 10min, 8-12min or 50s")
        return f"{m[1]}{'-' + m[2] if m[2] else ''}{ {'s': 's', 'm': 'min', 'h': 'h'}[m[3][0].lower()] }"
    if key == "channel":
        if v.lower() in ("", "no", "none", "skip"):
            return ""
        if len(v) > 200 or not re.match(r"^(?:https?://[^\s@/]+(?:/\S*)?|@[\w.-]+)$", v):
            raise ValueError("the channel is a link (https://...) or its @name")
        return v
    if key == "voice_id":
        v = v.strip("\"'")
        m = re.search(r"(?i)(?:voiceId=|/voice-library/[^/\s]+/|/voices?/)([A-Za-z0-9]{20})\b", v)          # the page of a voice instead of its ID
        v = m[1] if m else "" if v.lower() in ("no", "none") else v
        if v and (not re.match(r"^[A-Za-z0-9][\w.-]{1,63}$", v) or re.match(r"(?i)^(?:sk|ak|pk|xi|key|alg\w*)[_-]|^[0-9a-f]{32}$|^.{45,}$", v)):
            raise ValueError("a voice ID is the short code of one voice, for example 6OzrBCQf8cjERkYgzSg8 (on ElevenLabs: Voices, the three dots, Copy voice ID). A key never belongs here")
        return v
    if key in ("language", "voice_service"):
        what = "language" if key == "language" else "name of the voice service"
        if len(v) > 40 or re.search(r"[\w-]{20,}|[:/@=]", v):
            raise ValueError(f"only the {what} is saved here, never a key or an address")
    return v


def change(old, new):
    """the answers after a change: `new` holds only what was said. Raises ValueError; nothing is written then"""
    new = {k: cleaned(k, v) for k, v in new.items() if v is not None}
    p = dict(old or assumed())
    if new.get("proxies_file"):
        new.setdefault("downloads", "proxies")
    elif new.get("downloads") == "proxies" and not p["proxies_file"]:
        raise ValueError("your own proxies: I need the path of the text file they are in (--proxies-file)")
    elif new.get("downloads", "proxies") != "proxies":
        new["proxies_file"] = ""
    if new.get("voice") == "own":
        new.update(voice_id="", voice_service="")
    elif new.get("voice_id") or new.get("voice_service"):
        new["voice"] = "make"
    if new.get("format", p["format"]) != p["format"]:
        new.setdefault("length", LENGTH[new["format"]])
    return {**p, **new}


# ------------------------------------------------------------------------------------------------------------- who asks
def ours():
    """the program this skill runs in has its own connection to Algrow"""
    return bool(host and host.ALGROW)


def _key():
    k = os.environ.get("ALGROW_API_KEY", "").strip()
    if not k and os.name == "nt":                                          # set in Windows after this terminal was opened, as in algrow_api.key()
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
                k = str(winreg.QueryValueEx(h, "ALGROW_API_KEY")[0]).strip()
        except OSError:
            pass
    return k


def algrow():
    """is an Algrow key set on this computer? Only whether, never which"""
    return ours() or bool(_key())


def algrow_state(wait=6):
    """{ok, why}: does Algrow take downloads with this key? One question that costs no download, a tenth of a second, asked once per run. A key alone says
    nothing: with an ended subscription the first request is refused. why: for the user, "" when it works"""
    if ours():
        return dict(ok=True, why="")
    if not _algrow:
        k, why = _key(), ""
        try:
            if k:
                q = urllib.request.Request("https://api.algrow.online/api/usage", headers={"Authorization": "Bearer " + k, "Accept": "application/json", "User-Agent": "video-style-replicator/1.0"})
                urllib.request.urlopen(q, timeout=wait).close()
            else:
                why = "there is no Algrow key on this computer"
        except urllib.error.HTTPError as e:
            why = NOT_NOW.get(e.code, "")                        # any other answer: it is there, the downloads themselves will tell
            e.close()
        except (OSError, ValueError):
            why = "Algrow cannot be reached right now"
        _algrow.update(ok=not why, why=why)
    return _algrow


def assumed():
    """what holds until the questions are answered: the recommended answers. With an Algrow key the home connection waits for a yes"""
    return dict(DEFAULTS, downloads="algrow" if algrow() else "home")


def home_ok():
    """may YouTube be asked over the user's own connection? BROLL_NO_DIRECT goes before the answer of the user (0 = yes, anything else = no)"""
    if ours():                                                   # what yt_fast.py calls a connection is the program's then
        return True
    e = os.environ.get("BROLL_NO_DIRECT", "").strip().lower()
    return e in ("0", "no", "false") if e else (read() or assumed())["downloads"] != "algrow"


def refused():
    """why YouTube was not asked, for the agent"""
    if os.environ.get("BROLL_NO_DIRECT", "").strip():
        return "YouTube was not asked: BROLL_NO_DIRECT keeps this connection off it, and there is no proxy. Unset it, name a proxy file (onboard.py save --proxies-file PATH), or use files on disk"
    return "YouTube was not asked: the user has not allowed their own connection for it. After their yes: onboard.py save --downloads home, then the same command again"


def ask_home(why, me="python onboard.py"):
    """the question for the user when Algrow brings nothing and nothing else is allowed yet"""
    return "\n".join((f"NO DOWNLOADS YET: {why}. ASK THE USER NOW, in their own language:",
                      f"  \"Algrow gives me no videos right now: {why}. May I download over your own internet connection instead? I go slowly. YouTube can still block it for an hour or more.\"",
                      f"  yes: {me} save --downloads home, then the same command again (from then on: Algrow first, their connection when Algrow cannot)",
                      "  no: wait until Algrow works again, or ask for the video files and run `analyze.py channel look FILE ... --out reap`"))


def power():
    """light | normal | full: what the user wants whenever the 12-hour switch of priority.py says nothing"""
    return POWER[read().get("power", "usable")]


def proxies():
    """the path of the user's proxy file, or None. A file that has gone is said once, and the downloads go on over the home connection"""
    f = "" if ours() else read().get("proxies_file")
    if f and not Path(f).is_file():
        if f not in _told:
            _told.add(f)
            print(f"The proxy file of the setup is not there any more: {f}. Going on without it; `onboard.py save --proxies-file PATH` names the new place", file=sys.stderr, flush=True)
        return None
    return f or None


def unattended():
    return os.environ.get("VSR_UNATTENDED", "").strip().lower() not in ("", "0", "no", "false")


def usual(p):
    return ",".join(x for x in (p["format"], p["length"], p["language"]) if x)


def adopt(st):
    """the answers into RUN.json (in memory; the command that called saves it). A job keeps the answers it began with. One that began before anybody answered
    ("open") takes them as soon as they are there. A job from before the first-use questions has no "profile": nothing changes for it"""
    mine = st.get("profile")
    if not isinstance(mine, dict) or not mine.get("open"):
        return
    a = read()
    if a:
        st["profile"] = {k: a[k] for k in OF_A_JOB if a[k]}
    if st.get("job") == "film" and (mine.get("filled") or not st.get("output")):
        st["output"] = usual(a or DEFAULTS)
        st["profile"]["filled"] = True                           # nobody named it for this film


def is_open(st):
    """this job began without answers, and there are none yet"""
    return bool((st.get("profile") or {}).get("open"))


def waits(st):
    """... and somebody is there who can be asked"""
    return is_open(st) and not st["profile"].get("unattended")
