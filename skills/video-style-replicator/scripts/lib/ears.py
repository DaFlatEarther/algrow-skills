"""
ears.py - ears for somebody who cannot hear: what a recording is, its body in words, whether it fits an event, and the sounds of a film beside its pictures. Behind hear.py.

Two public models, on the processor, fetched once by `hear.py install`:
  CLAP  laion/clap-htsat-unfused, Apache-2.0, 618 MB: how near a sound is to a sentence
  AST   MIT/ast-finetuned-audioset-10-10-0.4593, BSD-3-Clause, 346 MB: the 527 tags of AudioSet
Without them the body, the place, the level and the movement in the picture still work, and one line says so. Every answer is kept under the hash of the sound (ears.db), so a second question
starts no model.

A plain CLAP number says little: some sentences are near every sound. Each one is read against two crowds, the same sentence with 224 recorded sounds of all kinds (assets/ears.npz: numbers only,
no sound) and the same sound with the phrases of KINDS; the tags and the movement (one hit, a run, one long sound) are the third and the fourth voice. CAL holds the weights and the limits.
Measured with sentences as a film plan has them, the names of the files taken away. On those 224: a right sentence gets yes 58 %, unsure 32 %, no 11 %; one of another kind yes 3 %, unsure 28 %,
no 69 %; one of a related kind yes 14 %. On 27 recordings that were in no fit: right yes 89 %, no 4 %; another kind yes 9 %, no 61 %; related yes 36 %. The best of all recordings for a sentence is of
the right kind in 52 %, one of the first five in 78 %: so look at five, not at one. "What is it?" without a sentence is right in 50 % at the first guess, in 74 % among three."""
import contextlib
import hashlib
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np

import priority

SR = 48000
STATE = Path(os.environ.get("BROLL_STATE_DIR") or Path.home() / ".cache" / "video-style-replicator")
DATA = Path(__file__).resolve().parents[2] / "assets" / "ears.npz"
CLAP = dict(name="laion/clap-htsat-unfused", rev="8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a", files=["*.json", "merges.txt", "pytorch_model.bin"], mb=618, licence="Apache-2.0")
AST = dict(name="MIT/ast-finetuned-audioset-10-10-0.4593", rev="f826b80d28226b62986cc218e5cec390b1096902", files=["*.json", "model.safetensors"], mb=346, licence="BSD-3-Clause")
PIP = "torch transformers"
VERSION = "s1"
CAL = dict(mean=[-.13784, -.07652, -.10492, .16229], std=[.9386, .97773, .90282, .26124], weights=[.69768, .71805, .47757, -.62693], bias=-1.77888, yes=.7365, no=.2234, alike=.6)
MISSING = "the listening models are not here ({}): `hear.py install` fetches them once ({} MB, public, no account). Until then only the body, the place and the level of a sound are measured"
# a kind of sound: how it can be said. The kind is the answer where its phrases cannot be told apart
KINDS = """air move (whoosh): a whoosh | a soft swish of air | a fast object flying past | a rush of air | a cloth pulled away fast
wind: wind blowing | howling wind | a storm
click or snap: a mouse click | a light switch | a button being pressed | a plastic clip snapping shut | a camera shutter | a finger tapping on a phone screen | a seat belt buckle | a pen clicking | a lock clicking | a mousetrap snapping | two pieces of wood clicking together
typing: typing on a computer keyboard | a typewriter | one key of a keyboard being pressed
ratchet or winding: a ratchet turning | a clock being wound up | a tape measure being pulled out | gears clicking | a zipper | a fishing reel
ticking: a clock ticking | a metronome | a stopwatch
beep: an electronic beep | a barcode scanner beep | an error beep | a computer beep | a countdown beep | a radar ping
bell or chime: a small bell | a hotel counter bell | a doorbell | a church bell | a bicycle bell | an airplane cabin chime | a phone notification sound | a school bell
musical note: a note on a marimba | a kalimba note | a piano note | a guitar string | a harp | a xylophone
music: music playing | an orchestra | a drum roll | a brass fanfare | a cymbal crash | a bass drum
phone ringing: a telephone ringing | a mobile phone ringtone
vibrating phone: a phone vibrating on a table | an electric buzz | electrical hum
pop: a pop | a bubble popping | a cork popping out of a bottle | a balloon bursting
coins: a coin dropped on a table | coins falling | coins jingling in a hand | a coin spinning
cash register: a cash register ringing up a sale | a cash drawer opening | a cash drawer closing
banknotes: counting banknotes by hand | flipping through a stack of banknotes | a machine counting banknotes
paper: a sheet of paper being moved | paper rustling | a page being turned | a newspaper being opened | paper flapping in the wind | a playing card being flipped | a roll of paper unrolling | shuffling cards
paper torn: paper being torn | cloth being torn
paper slapped or stamped: a paper slapped on a table | a rubber stamp on paper | a book closed | a playing card slapped on a table | a sticker pressed on
pen or marker: writing with a marker on paper | writing with a pencil | chalk on a blackboard | a felt pen drawing a line | a spray can
tape or plastic film: adhesive tape pulled off a roll | plastic wrap crinkling | a plastic bag rustling | a crisp packet
printer: a receipt printer | an inkjet printer printing | a laser printer | a label printer feeding | a dot matrix printer | a photocopier
machine or motor: a machine running in a factory | a conveyor belt | an electric motor | a petrol pump running | a film projector running | a generator | a drill | a saw | a vacuum cleaner | a fan | a sewing machine
vehicle: a car driving past | a car engine idling | a car engine starting | a truck | a motorcycle | a train | a subway train | traffic on a road | an airplane flying | a helicopter | a boat engine | a bicycle | tyres screeching
wheels or cart: a shopping cart rolling | a trolley with rattling wheels | a suitcase with wheels
horn or siren: a car horn | a ship horn | a police siren | an alarm | a factory whistle | a train whistle | an air horn
rocket or explosion: a rocket launch | an explosion | fireworks | thunder | a deep rumble | a gunshot | a cannon
dull thud: a dull thud | something soft falling on the ground | a heavy object dropped on the floor | a pillow being hit | a punch | something falling on grass | a body fall | a deep boom
box dropped: a cardboard box dropped | a suitcase put down | a wooden crate set down
wood hit or knock: a knock on a door | wood being hit | a hammer hitting a nail | an axe chopping wood | a wooden stake driven into the ground | a gavel
metal hit: a metal object falling on the floor | a metal clang | metal hitting metal | a metal plate sliding | a metal latch | chains rattling | a pan being hit | a sword | keys jingling | a heavy metal thud
stone: a stone falling on the ground | small stones falling | rocks tumbling | gravel
glass or dishes: glass breaking | glasses clinking | a cup put down on a table | dishes clattering | cutlery | a cup sliding over a table
door: a door closing | a door opening | a door creaking | a garage door | a drawer opening | a car door closing
knife cut: a knife cutting on a board | scissors cutting | food being chopped | a knife being stabbed
eating: a crunchy bite | chewing | biting into a chip | drinking and gulping | slurping
liquid poured: water being poured into a glass | a drink being poured | champagne being poured | water filling a bottle | a stream of liquid
water: a splash of water | a drop of water falling | water dripping | a running shower | a running tap | waves on a beach | a river | rain | bubbles | a toilet flushing | swimming
fire or sizzling: a fire crackling | food sizzling in a pan | a match being lit | a gas burner | a hiss of steam | a fizzing drink
crowd cheering: a crowd cheering | applause | a stadium crowd | people laughing | a crowd booing | a crowd gasping | children cheering
people talking: a crowd of people talking | the inside of a supermarket | the inside of a restaurant | a busy market | an office | a train station hall
voice: a man speaking | a woman speaking | a child speaking | a person shouting | a person singing | a scream | a whisper
breath or body: a person breathing | a sigh | a cough | a sneeze | a heartbeat | snoring | hands clapping once | fingers snapping | a kiss
steps: footsteps | footsteps on wood | footsteps in snow | running | footsteps on gravel
cloth or leather: clothes rustling | a jacket being put on | a leather wallet being opened | a leather bag | a flag flapping
dog: a dog barking | a dog breathing | a dog growling
other animal: a cat meowing | a cow | a horse galloping | a chicken | birds singing | a pig | insects buzzing | a lion roaring | a crow | an owl | a sheep | frogs | a bee
nature or place: a quiet forest with birds | a quiet car park | crickets at night | a room with quiet air | a jungle
static or noise: television static | white noise | radio interference | a digital glitch
game or cartoon: a video game coin | a cartoon boing | a cartoon slide whistle | a laser | a magic sparkle | a game over sound
tense film sound: a rising tension sound | a deep cinematic hit | a dark drone | a reversed sound"""
# what a movement cannot be: a single click is no ticking clock (the models hear it again and again), a quarter of a second is no factory
NEEDS_RUN = {"ticking", "typing", "ratchet or winding", "steps", "banknotes"}
NEEDS_TIME = {"music", "machine or motor", "vehicle", "wind", "people talking", "crowd cheering", "static or noise", "nature or place", "rocket or explosion", "voice", "wheels or cart", "liquid poured",
              "tense film sound", "other animal", "phone ringing"}
ONE_HIT = {"click or snap", "pop", "dull thud", "box dropped", "paper slapped or stamped", "stone", "knife cut", "beep"}
PLAIN_TAGS = {"Silence", "Speech", "Music", "Sound effect", "Inside, small room", "Outside, urban or manmade", "Outside, rural or natural", "Inside, large room or hall"}
AUDIO = (".wav", ".mp3", ".flac", ".ogg", ".oga", ".m4a", ".aac", ".aif", ".aiff")


class NoEars(Exception):
    """the models or their packages are not on this computer"""


# ---------------------------------------------------------------------------------------------------- a note that can be heard
END = r"(?:s|es|d|ed|ped|ged|ted|bed|med|ing|ping|ging|ting|bing|ming|ning)?\b"
HIT = re.compile(r"\b(?:drop|fall|fell|land|hit|snap|click|knock|slam|slap|bang|punch|stamp|press|tap|strik|struck|crash|put|set down|laid|lay|clos|shut|lock|break|broke|broken|smash|pop|burst|bounc|bit|bite|bitten|cut|chop|"
                 r"stab|hammer|flip|flick|switch|beep|scan|buckl|collid|clank|thud|bump|kick|throw|thrown|stick|stuck|open|spring)" + END, re.I)
RUN = re.compile(r"\b(?:count|print|typ|ratchet|wound|wind up|jingl|rattl|shuffl|appla|clap|roll|writ|draw|drawn|chew|eat|footstep|steps|walk|gallop|tick|crumpl|rustl|pull|unroll|unwrap|wrap|zip|scratch|shak|tear|torn|rip)\w*\b", re.I)
LONG = re.compile(r"\b(?:pour|run|runs|running|blow|driv|fly|flies|flying|flew|glid|swing|swung|wav|flow|rain|shower|cheer|shout|yell|laugh|celebrat|storm|burn|sizzl|hiss|hum|buzz|vibrat|dron|pass|launch|tak\w* off|talk|speak|sing|play|slid|slip|"
                  r"push|mov|drag|roar|howl|splash|drip|ring|rung|rang|rumbl|crackl|bark|breath|honk|toll|creak|squeak|turn|spin|flap|flutter|start|stop|goes out|go out|pump|jump|whistl|hoot|crowd|traffic|work|jam|leak|fill|spray|squirt|bubbl|boil|fry|grind|saw|drill|vacuum|swim)\w*\b", re.I)
SMALL = set("""a an the this that these those it its he she his her they them their you your we our i me my one two three four five six seven eight nine ten first second third last next other another each every all both some more most no
of on in at to into onto and or then than while when with without by from out up down off away over under through across around behind before after again back there here somewhere below above beside near together apart as for so very is are was were be been being has have had
do does did not just only also once twice by hand slowly fast quickly softly loudly suddenly goes go going gone comes come coming gets get getting becomes become new old big small little""".split())
# words that are a sound by themselves
NAMES = re.compile(r"\b(?:whoosh|swish|swoosh|beep|ping|thud|clunk|clank|clang|punch|knock|bang|scream|kiss|cough|sneeze|sigh|gasp|snore|heartbeat|footstep|applause|laughter|thunder|rain|storm|wind|crowd|shower|traffic|siren|alarm|horn|bell|"
                   r"chime|gong|metronome|ringtone|music|drum|piano|guitar|harp|xylophone|marimba|kalimba|engine|motor|helicopter|explosion|gunshot|firework|static|buzz|hum|rumble|splash)(?:s|es|ing)?\b|\blights? (?:is |are )?(?:go(?:es)?|switched|turned) (?:out|off|on)\b", re.I)
# leaves a sound on whatever it is done to: a pen, a printer, a stamp
MARKS = re.compile(r"\b(?:writ|wrot|print|typ|draw|drawn|stamp|struck|strik|scratch|scribbl|cross|underlin|circl|goes out|go out|switch|flick)\w*\b", re.I)
# makes none
SILENT = re.compile(r"\b(?:chang(?:es?|ed|ing)|becom(?:es?|ing)|became|gets?|getting|grows?|growing|grew|shrinks?|shrank|stands?|stood|stays?|appears?|appeared|disappears?|vanish(?:es)?|fades?|faded|lights? up|go(?:es)? up|went up|go(?:es)? down|remains?|"
                    r"looks?|means?|costs?|takes? (?:its|his|her|their) turns?)\b", re.I)
# has no body, so nothing falls, rolls or knocks
NO_BODY = set("""price prices sum sums total number numbers figure figures amount percent percentage value values digit digits date year years word words title titles name names text sentence line headline caption image images scene scenes shot shots
frame view light lights dark shadow color colour colors colours idea point part parts something everything nothing rest end begin beginning time moment way turn turns side delivery row rows share profit cost costs growth change changes chart graph arrow circle
highlight underline zoom effect half left right top bottom middle rear front red green white black""".split())


def cannot_be_heard(note):
    """why a cue's note does not say what is heard, or None. By its words alone, so it can be asked before a sound is looked for. The wish is a thing, what it does, on what ("a cup is put on a table");
    only what is plainly silent is named, a word it does not know passes"""
    t = str(note or "").strip().lower()
    left = [w for w in re.findall(r"[a-zà-ÿ]+", t) if w not in SMALL and len(w) > 1]
    if not t or NAMES.search(t):
        return None if t else "nothing is written"
    if not left:
        return "it names no thing"
    act = any(r.search(t) for r in (HIT, RUN, LONG))
    if SILENT.search(t) and not any(r.search(SILENT.sub(" ", t)) for r in (HIT, RUN, LONG)):
        return "nothing in it makes a sound"
    if all(w in NO_BODY or any(r.search(w) for r in (HIT, RUN, LONG)) for w in left) and any(w in NO_BODY for w in left) and not MARKS.search(t):
        return "a price, a word, a light or a part has no body: say what would click, print, drop or draw it"
    if len(set(left)) < 2:
        return "one word does not say what happens" if not act else "it does not say what thing does it"
    return None


def notes(cues):
    """-> (cues without a note, [(name, second or event, note, why)] of those that cannot be heard). cues: [name, when, length, volume, note]"""
    none, bad = [], []
    for c in cues:
        n = str(c[4]) if len(c) > 4 and c[4] else ""
        if not n.strip():
            none.append(str(c[0]))
        elif why := cannot_be_heard(n):
            bad.append((str(c[0]), c[1], n, why))
    return none, bad


def said_of(cues, most=6):
    """the same in two lines at most, for the programs that read cues"""
    none, bad = notes(cues)
    out = []
    if bad:
        out.append(f"{len(bad)} notes do not say what is heard: " + "; ".join(f"{n} \"{t[:44]}\" ({w})" for n, _, t, w in bad[:most]) + (" ..." if len(bad) > most else "") +
                   '. Write thing + what it does + on what, "a cup is put on a table", then pick the recording again: hear.py choose "THE NOTE"')
    if none:
        out.append(f"{len(none)} of {len(cues)} sounds have no note, the fifth word of a cue (what is heard: thing + what it does + on what): {', '.join(dict.fromkeys(none))[:120]}")
    return out


# ---------------------------------------------------------------------------------------------------- the body of a sound
def _wav(path, at, length):
    from scipy import signal
    from scipy.io import wavfile
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r, x = wavfile.read(path, mmap=True)
    a = int((at or 0) * r)
    x = x[a:a + int(length * r) if length else None]
    full = {"int16": 32768., "int32": 2147483648.}.get(x.dtype.name, 1.)
    if x.dtype.name == "uint8":
        x, full = x.astype(np.float32) - 128, 128.
    x = np.asarray(x, np.float32) / full
    x = x.mean(1) if x.ndim > 1 else x
    if r != SR:
        g = math.gcd(r, SR)
        x = signal.resample_poly(x, SR // g, r // g).astype(np.float32)
    return x


def load(path, at=None, length=None):
    """a sound file or the sound of a video -> mono, 48 kHz"""
    if str(path).lower().endswith(".wav"):                       # read here: starting ffmpeg costs more than the sound
        try:
            return _wav(path, at, length)
        except Exception:  # noqa: BLE001 - an odd kind of wav: ffmpeg reads it
            pass
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2"] + (["-ss", f"{max(0., at):.4f}"] if at else []) + (["-t", f"{length:.4f}"] if length else [])
    b = priority.run(cmd + ["-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]).stdout
    if len(b) < 4:
        raise ValueError(f"no sound to be read from {path}" + (f" at {at} s" if at else ""))
    return np.frombuffer(b[:len(b) // 4 * 4], np.float32).copy()


def db(v):
    return 10 * np.log10(np.maximum(v, 1e-12))


def _means(x, sec):
    """mean energy of every window of `sec` s, weighted as the ear does (BS.1770, 48 kHz)"""
    from scipy import signal
    y = signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1., -1.69065929318241, .73248077421585], x)
    y = signal.lfilter([1., -2., 1.], [1., -1.99004745483398, .99007225036621], y) ** 2
    n, c = min(int(sec * SR), len(y)), np.concatenate([[0], np.cumsum(y)])
    return (c[n:] - c[:-n]) / n


def loudness(x):
    """LUFS of the loudest 0.4 s (a shorter sound: of its own length)"""
    return float(-.691 + db(_means(x, min(.4, max(.05, len(x) / SR))).max())) if len(x) else -120.


def speech_level(x):
    """LUFS of a voice while it speaks"""
    if len(x) < .4 * SR:
        return loudness(x)
    p = _means(x, .4)[::SR // 10]
    p = p[db(p) > -70]
    return float(-.691 + db(p[db(p) > db(p.mean()) - 10].mean())) if len(p) else -120.


def envelope(x, win=.004, hop=.001):
    n, h, big = int(win * SR), int(hop * SR), 60 * SR
    if len(x) > 2 * big:                                         # a whole film, minute by minute: eight numbers a sample would be a gigabyte an hour
        return np.concatenate([envelope(x[max(0, a - n):a + big + n], win, hop)[min(a, n) // h:][:-(-min(big, len(x) - a) // h)] for a in range(0, len(x), big)])
    c = np.concatenate([[0], np.cumsum(np.concatenate([np.zeros(n // 2), x.astype(np.float64) ** 2, np.zeros(n)]))])
    i = np.arange(0, len(x), h)
    return db((c[i + n] - c[i]) / n)


def hits(x):
    """seconds at which something strikes"""
    from scipy import signal
    n, h, k = 512, 96, 50
    x = np.pad(x, (0, n - len(x))) if len(x) < n else x
    _, _, Z = signal.stft(np.pad(x, (2 * n, n)), SR, nperseg=n, noverlap=n - h, boundary=None, padded=False)       # air before it: a finished effect starts with its hit
    M = np.log1p(3000 * np.abs(Z) / (np.abs(Z).max() + 1e-9))
    fl = np.maximum(M[:, 3:] - M[:, :-3], 0).mean(0)               # how much rises within 6 ms
    if not len(fl) or fl.max() <= 0:
        return []
    med = np.array([np.median(fl[max(0, i - k):i + k + 1]) for i in range(len(fl))])
    e, out = envelope(x, .008, .002), []
    for i in signal.find_peaks(fl, distance=int(.035 * SR / h), height=max(.22 * fl.max(), .06))[0]:
        t = max(0., (i + 3) * h / SR - 1.5 * n / SR)
        j = int(t / .002)
        lev = e[j:j + 15].max() if j < len(e) else -120
        if fl[i] > med[i] * 1.8 + .02 and lev > e.max() - 22 and lev - (e[max(0, j - 12):j - 1].min() if j > 1 else -120) > 5:
            out.append(round(float(t), 3))
    return out


def measure(x):
    """one sound in numbers"""
    from scipy import signal
    x = np.asarray(x, np.float32)
    if len(x) < 48 or np.abs(x).max() < 1e-5:
        return dict(silent=True, seconds=round(len(x) / SR, 3), heard=0., hits=[])
    env, n = envelope(x), 2048
    top = env.max()
    on = np.where(env > top - 30)[0]
    a, z = on[0], on[-1]
    f, P = signal.welch(np.pad(x, (0, max(0, n - len(x)))), SR, nperseg=n, noverlap=n // 2)
    w = P * f / ((P * f).sum() + 1e-20)                          # per octave, as the ear spreads it
    mid = float(np.exp((w[1:] * np.log(f[1:])).sum()))
    # the start: the climb to the first crest near the loudest. A dark sound is slow, a finer look would see its single waves
    smooth = signal.medfilt(env, 5) if mid > 400 else envelope(x, 3 / max(mid, 60), .001)
    p = int(np.where(smooth > smooth.max() - 6)[0][0])
    while p + 1 < len(smooth) and smooth[p + 1:p + 7].max() > smooth[p]:
        p += 1
    i = p
    while i > 0 and smooth[i] > smooth[p] - 20:
        i -= 1
    j = i
    while j < p and smooth[j] < smooth[p] - 4:
        j += 1
    es = envelope(x, .012, .001)
    last = int(np.where(es > es.max() - 6)[0][-1])
    q = np.where(es[last:] < es[last:last + 5].max() - 20)[0]
    # a note?
    m = min(8192, max(1024, len(x)))
    f2, Q = signal.welch(np.pad(x, (0, max(0, m - len(x)))), SR, nperseg=m, noverlap=m // 2, nfft=16384)
    ok = (f2 > 80) & (f2 < 9000)
    qd = db(Q[ok])
    k = int(np.argmax(qd))
    note = round(float(f2[ok][k])) if qd[k] - signal.medfilt(qd, 301)[k] > 24 and np.sum(qd > qd[k] - 10) * (f2[1] - f2[0]) < max(260, 2.6 * SR / m) else None
    H, long_ = hits(x), (z - a) / 1000
    d = dict(silent=False, seconds=round(len(x) / SR, 3), heard=round(long_, 3), starts_at=round(a / 1000, 3), attack=round(max(1, j - i) / 1000, 4), ring=round(float(q[0]) / 1000, 3) if len(q) else None,
             centre=round(mid), low=round(float(w[f < 200].sum()), 3), note=note, hits=H, per_second=round(len(H) / max(.05, long_), 1), fill=round(float(np.mean(env[a:z + 1] > top - 15)), 2),
             even=bool(len(H) >= 4 and np.std(np.diff(H)) < .22 * np.mean(np.diff(H))), wobble=round(float(np.std(env[a:z + 1][20:-20])), 1) if z - a > 80 else None,
             loud=round(loudness(x), 1), crest=p, loudest_at=round(float(np.argmax(es)) / 1000, 3), room=None)
    if not note:                                                 # how the noise falls away after the last hit
        e2 = x[last * SR // 1000:].astype(np.float64) ** 2
        if len(e2) > SR * .04 and e2.sum() > 0:
            s = db(np.cumsum(e2[::-1])[::-1] / e2.sum())
            i5, i25 = np.where(s < -5)[0], np.where(s < -25)[0]
            if len(i5) and len(i25):
                d["room"] = round(3 * float(i25[0] - i5[0]) / SR, 3)
    return d


def shape(d):
    """hit | run | steady | swell: the movement a sound can belong to"""
    if d.get("silent"):
        return "silent"
    if len(d["hits"]) >= 3 and d["heard"] > .25:
        return "run"
    if d["heard"] > .45 and d["fill"] > .5:
        return "swell" if d["attack"] > .12 else "steady"
    return "swell" if d["attack"] > .07 else "hit"


def words(d, voice=None, gain=0.):
    """the numbers as one would say them"""
    if d.get("silent"):
        return ["silent: nothing is heard"]
    a, sh, n, r, c, q = d["attack"], shape(d), len(d["hits"]), d["ring"], d["centre"], d["room"]
    out = [("starts at once, like a hit" if a <= .008 else "starts fast" if a <= .03 else "starts softly" if a <= .1 else "swells in" if a <= .4 else "comes in slowly") + f" ({a * 1000:.0f} ms)" +
           (f"; {d['starts_at']:.2f} s of silence before it" if d["starts_at"] > .03 else "")]
    if sh == "run":
        out.append(f"a run of {n} hits, {d['per_second']:.0f} a second, {'evenly' if d['even'] else 'unevenly'} spaced" if d["per_second"] >= 1.5 else
                   f"{n} hits with air between, over {d['heard']:.0f} s" + (": several takes in one file, cut one out and ask again (--at --len)" if d["heard"] > 8 else ""))
    elif sh in ("steady", "swell") and d["heard"] > .45:
        out.append(f"one long sound of {d['heard']:.1f} s that " + ("hardly changes" if (d["wobble"] or 9) < 3 else "moves up and down"))
    else:
        out.append(f"two hits, {d['hits'][1] - d['hits'][0]:.2f} s apart" if n == 2 else "one single hit" if sh == "hit" else "one short move, no hit")
    out.append("cut off while it still sounds" if r is None else f"rings {r:.2f} s with a clear note (about {d['note']} Hz)" if d["note"] else
               ("over at once" if r < .05 else "short tail" if r < .15 else "rings on" if r < .5 else "long tail") + f" ({r:.2f} s until it is 20 dB down)")
    out.append(("very dark" if c < 350 else "dark" if c < 900 else "middle" if c < 2200 else "bright" if c < 5000 else "very bright and thin") + f" (centre {c} Hz)" +
               (", with weight below 200 Hz" if d["low"] > .15 else ", no weight below" if d["low"] < .01 else ""))
    out.append("room not to be told: " + ("the thing itself rings" if d["note"] else "no clean end") if d["note"] or q is None or q > 5 or sh in ("steady", "swell") else
               "dry, close to the ear" if q < .3 else "a small room around it" if q < .7 else f"roomy, an echo of about {q:.1f} s")
    lv = d["loud"] + gain
    out.append(f"{lv:.0f} LUFS in its loudest moment" if voice is None else f"{abs(lv - voice):.0f} dB {'over' if lv > voice else 'under'} the voice")
    return out


def wants(event):
    """the movements a sentence allows, None when its words do not say"""
    w = ({"hit"} if HIT.search(event) else set()) | ({"run"} if RUN.search(event) else set()) | ({"steady", "swell", "run"} if LONG.search(event) else set())
    return w or None


def shape_miss(event, d):
    """0: the movement of the sound belongs to the sentence ... 1: it cannot"""
    w, s, t = wants(event), shape(d), d["heard"]
    if w is None or s in w or s == "silent":
        return 0.
    if w == {"hit"}:
        return (1. if t > .8 else .2 if s == "swell" else 0.) if s != "run" else .4 if t > .8 else 0.
    if s == "hit" and "hit" not in w:
        return .5 if t < .3 else .2
    return .2


# ---------------------------------------------------------------------------------------------------- the models
def folder(m):
    """where the weights lie on this computer, or None: the skill's own folder, or the one other programs share"""
    hf = Path(os.environ.get("HF_HUB_CACHE") or Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub")
    big = next(f for f in m["files"] if f.endswith((".bin", ".safetensors")))
    return next((d for r in (STATE / "models", hf) if (d := r / ("models--" + m["name"].replace("/", "--")) / "snapshots" / m["rev"]).is_dir() and (d / big).exists() and (d / "config.json").exists()), None)


def there():
    import importlib.util
    return all(folder(m) for m in (CLAP, AST)) and all(importlib.util.find_spec(x) for x in PIP.split())


def install(say=print):
    """fetches the two models once"""
    import importlib.util
    miss = [m for m in (CLAP, AST) if not folder(m)]
    if lack := [p for p in PIP.split() if not importlib.util.find_spec(p)]:
        raise SystemExit(f"first: {Path(sys.executable).name} -m pip install {' '.join(lack)}   (torch for the processor alone: --index-url https://download.pytorch.org/whl/cpu)")
    from huggingface_hub import snapshot_download
    for m in (CLAP, AST):
        say(f"{m['name']}, {m['licence']}, {m['mb']} MB: " + (f"here already ({folder(m)})" if m not in miss else f"from huggingface.co into {STATE / 'models'}"))
        if m in miss:
            os.environ.update(HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_SYMLINKS_WARNING="1")
            t = time.time()
            snapshot_download(m["name"], revision=m["rev"], allow_patterns=m["files"], cache_dir=str(STATE / "models"))
            if not folder(m):
                raise SystemExit(f"{m['name']} did not arrive whole: run this again")
            say(f"  there after {time.time() - t:.0f} s")


def fill(x, how, n=10 * SR):
    """a short sound in the 10 s the models want: again and again with air between, and again and again without. Both are asked: one alone was right less often"""
    x = np.asarray(x, np.float32)[:n]
    x = x / (np.abs(x).max() + 1e-9) * .5
    y = np.zeros(n, np.float32)
    if how == "repeat":
        z = np.tile(x, max(1, n // max(len(x), 1)))
        y[:len(z)] = z
    else:
        for i in range(0, max(1, n - len(x) + 1), max(int(1.6 * SR), len(x) + SR // 2)):
            y[i:i + len(x)] = x
    return y


def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


class Sound:
    """one sound: a file, a part of it, or samples"""

    def __init__(self, path=None, at=None, length=None, x=None):
        self.path, self.at, self.length, self._x = path, at, length, x
        if x is None:
            h = hashlib.sha1()
            with open(path, "rb") as f:
                for b in iter(lambda: f.read(1 << 20), b""):
                    h.update(b)
            self.key = h.hexdigest() + (f"@{at or 0:.3f}+{length or 0:.3f}" if at or length else "")
        else:
            self.key = hashlib.sha1((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes()).hexdigest()

    def x(self):
        if self._x is None:
            self._x = load(self.path, self.at, self.length)
        return self._x

    def heard(self):
        """without the silence at its ends, the loudest 10 s of a long one"""
        x = self.x()
        e = envelope(x, .01, .005)
        on = np.where(e > e.max() - 45)[0] if len(e) else []
        x = x[max(0, on[0] * 240 - 240):on[-1] * 240 + 720] if len(on) else x
        if len(x) > 10 * SR:
            m = int(np.argmax(np.convolve(envelope(x, .01, .005), np.ones(400), "same"))) * 240
            a = max(0, min(m - 5 * SR, len(x) - 10 * SR))
            x = x[a:a + 10 * SR]
        return x


class Ears:
    """everything of one call: the store of answers, the models (loaded at most once, and only for what is new), the judgement"""

    def __init__(self, store=None):
        f = Path(store or STATE / "ears.db")
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            self.c = sqlite3.connect(f, timeout=30)
            self.c.execute("create table if not exists v (k text primary key, d blob)")
        except (OSError, sqlite3.Error):
            self.c = sqlite3.connect(":memory:")
            self.c.execute("create table v (k text primary key, d blob)")
        self.models, self.t0, self.new = {}, time.time(), 0

    def close(self):
        self.models = {}
        self.c.close()

    def _get(self, k):
        r = self.c.execute("select d from v where k=?", (VERSION + k,)).fetchone()
        return r and r[0]

    def _put(self, k, v):
        with self.c:
            self.c.execute("insert or replace into v values (?,?)", (VERSION + k, v))

    def _model(self, m):
        if m["name"] in self.models:
            return self.models[m["name"]]
        p = folder(m)
        if not p:
            raise NoEars(MISSING.format(m["name"], CLAP["mb"] + AST["mb"]))
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_VERBOSITY="error", HF_HUB_DISABLE_PROGRESS_BARS="1")
        try:
            import torch
            import transformers as T
            torch.set_num_threads(max(1, min(6, priority.threads() // 2)))
            T.logging.set_verbosity_error()
            T.logging.disable_progress_bar()
            r = (torch, T.ClapModel.from_pretrained(p).eval(), T.ClapProcessor.from_pretrained(p)) if m is CLAP else (torch, T.ASTForAudioClassification.from_pretrained(p).eval(), T.ASTFeatureExtractor.from_pretrained(p))
        except ImportError as e:
            raise NoEars(MISSING.format(f"no package {e.name}", CLAP["mb"] + AST["mb"])) from None
        except Exception as e:  # noqa: BLE001 - whatever is wrong with them (no memory, a broken file), the work goes on without
            raise NoEars(f"the listening models did not start ({type(e).__name__}: {str(e).splitlines()[0][:100] if str(e) else 'no memory?'}): now only the body, the place and the level of a sound are measured") from None
        self.models[m["name"]] = r
        return r

    def _vectors(self, m, tag, keys, make, most):
        """from the store, else made by `make`(positions) with the model m, `most` at a time"""
        out = [self._get(tag + k) for k in keys]
        todo = [i for i, o in enumerate(out) if o is None]
        if todo and not folder(m):
            self._model(m)                                       # says so at once, before it waits for its turn
        with priority.slot("ears", wait=300) if todo else contextlib.nullcontext():       # one of them at a time on this computer
            for i in range(0, len(todo), most):
                for j, v in zip(todo[i:i + most], make(todo[i:i + most])):
                    out[j] = v.astype(np.float32).tobytes()
                    self._put(tag + keys[j], out[j])
        return np.stack([np.frombuffer(o, np.float32) for o in out])

    def text(self, lines):
        def make(P):
            torch, model, proc = self._model(CLAP)
            with torch.no_grad():
                o = model.get_text_features(**proc(text=[lines[i] for i in P], return_tensors="pt", padding=True))
            return unit((o if torch.is_tensor(o) else o.pooler_output).numpy())
        return self._vectors(CLAP, "t", [hashlib.sha1(s.encode()).hexdigest() for s in lines], make, 64)

    def listen(self, sounds):
        """-> (a vector of each sound, its 527 tags)"""
        def clap(P):
            torch, model, proc = self._model(CLAP)
            self.new += len(P)
            x = torch.from_numpy(np.stack([fill(h, how) for i in P for h in [sounds[i].heard()] for how in ("gap", "repeat")]))
            Z = torch.stft(x, 1024, 480, window=torch.hann_window(1024), center=True, pad_mode="reflect", return_complex=True).abs() ** 2       # what its own reader makes, 20 times quicker
            mel = torch.from_numpy(np.asarray(proc.feature_extractor.mel_filters_slaney, np.float32)).T @ Z
            with torch.no_grad():
                o = model.get_audio_features(input_features=(10 * torch.log10(mel.clamp(min=1e-10))).transpose(1, 2)[:, None], is_longer=torch.zeros(len(x), 1, dtype=torch.bool))
            return unit(unit((o if torch.is_tensor(o) else o.pooler_output).numpy()).reshape(len(P), 2, -1).sum(1))

        def tags(P):
            from scipy import signal
            torch, model, proc = self._model(AST)
            b = [signal.resample_poly(fill(sounds[i].heard(), "gap"), 1, 3).astype(np.float32) for i in P]
            with torch.no_grad():
                return torch.sigmoid(model(**proc(b, sampling_rate=16000, return_tensors="pt")).logits).numpy()
        keys = [s.key for s in sounds]
        return self._vectors(CLAP, "a", keys, clap, 4), self._vectors(AST, "g", keys, tags, 4)

    def body(self, s):
        r = self._get("m" + s.key)
        if r is None:
            r = json.dumps(measure(s.x())).encode()
            self._put("m" + s.key, r)
        return json.loads(r)

    # ------------------------------------------------------------ the judgement
    def sentences(self, lines):
        return unit(self.text(lines) + self.text([f"the sound of {s}" for s in lines]))

    def crowd(self):
        """the background and the phrases, once a call"""
        if not hasattr(self, "A"):
            z = np.load(DATA)
            self.A, self.G, self.tag = unit(z["sounds"].astype(np.float32)), (z["tags"].astype(np.float32) / 255) ** 2, [str(s) for s in z["labels"]]
            self.kind, self.phrase = zip(*[(l.split(":")[0], p.strip()) for l in KINDS.splitlines() for p in l.split(":", 1)[1].split("|")])
            self.V = self.sentences(list(self.phrase))
            b = self.A @ self.V.T
            self.Vm, self.Vs = b.mean(0), b.std(0) + 1e-6
            L = self.text([s.lower() for s in self.tag])
            self.mid = L.mean(0)
            self.L = unit(L - self.mid)

    def fits(self, a, g, bodies, events):
        """how surely each sound (rows) is each event (columns), 0 to 1"""
        self.crowd()
        e = self.sentences(events)
        s, bg, v = a @ e.T, self.A @ e.T, a @ self.V.T
        w = np.exp(unit(e - self.mid) @ self.L.T / .05)
        w /= w.sum(1, keepdims=True)
        t, tb = np.log(g @ w.T + 1e-4), np.log(self.G @ w.T + 1e-4)
        F = np.stack([(s - bg.mean(0)) / (bg.std(0) + 1e-6), (s - v.mean(1, keepdims=True)) / (v.std(1, keepdims=True) + 1e-6), np.clip((t - tb.mean(0)) / (tb.std(0) + 1e-6), -3, 5),
                      np.array([[shape_miss(q, d) for q in events] for d in bodies])], -1)
        return 1 / (1 + np.exp(-(((F - CAL["mean"]) / CAL["std"]) @ np.array(CAL["weights"]) + CAL["bias"])))

    def vague(self, events):
        """a note the models cannot judge: it says nothing one could hear, or it is near to none of the phrases (a "no" to such a one was mostly wrong)"""
        self.crowd()
        c = self.V.mean(0)
        near = (unit(self.sentences(events) - c) @ unit(self.V - c).T).max(1)
        return [bool(q < .62 or cannot_be_heard(s)) for q, s in zip(near, events)]

    def what(self, a, g, bodies):
        """for each sound its kinds, the likeliest first: [(kind, share, nearest phrase)], four of them"""
        self.crowd()
        s = a @ self.V.T
        q = np.exp((s - s.max(1, keepdims=True)) * 40 + .35 * (s - self.Vm) / self.Vs)
        q /= q.sum(1, keepdims=True)
        w = np.exp(unit(self.V - self.mid) @ self.L.T / .05)
        w /= w.sum(0, keepdims=True)                             # a tag shares itself out over the phrases it is near to
        t = (g * np.array([k not in PLAIN_TAGS for k in self.tag])) @ w.T + 1e-5
        t /= t.sum(1, keepdims=True)
        kinds, out = list(dict.fromkeys(self.kind)), []
        M = np.array([[x == k for x in self.kind] for k in kinds], np.float32)
        for i, d in enumerate(bodies):
            p = (M @ q[i]) ** .65 * (M @ t[i]) ** .35 * np.array([possible(k, d) for k in kinds])
            p /= p.sum()
            out.append([(kinds[k], float(p[k]), max((j for j in range(len(self.phrase)) if self.kind[j] == kinds[k]), key=lambda j: q[i, j])) for k in np.argsort(-p)[:4]])
        return [[(k, s_, self.phrase[j]) for k, s_, j in r] for r in out]


def possible(kind, d):
    if d.get("silent"):
        return 1.
    if kind in NEEDS_RUN and len(d["hits"]) <= 1 and d["heard"] < .5:
        return .3
    if kind in NEEDS_TIME and d["heard"] < .45:
        return .25
    return .3 if kind in ONE_HIT and d["heard"] > 1.5 and shape(d) in ("steady", "swell") else 1.


def answer(p):
    return "yes" if p >= CAL["yes"] else "no" if p <= CAL["no"] else "unsure"


def say_what(w):
    """clearly was right in 67 % of the sounds, probably in 38 %, perhaps in 20 %"""
    k, s, near = w[0]
    more = [f"{q} {p * 100:.0f} %" for q, p, _ in w[1:3] if p > .12] if s < .75 else []
    return f"{'clearly' if s > .75 else 'probably' if s > .45 else 'perhaps'} {k} (nearest: {near})" + (f"; or {', '.join(more)}" if more else "")


# ---------------------------------------------------------------------------------------------------- a film
LATE, NEAR, STILL = .125, .4, .5       # s between a hit and its movement that is seen; s in which a movement still belongs to a sound; grey levels: less in the most changed parts is a standing picture


def sound_file(name, dirs):
    return next((q for q in [Path(name)] + [Path(d) / (name + s) for d in dirs for s in ("", *AUDIO)] if q.is_file()), None)


def size_of(video):
    r = priority.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,avg_frame_rate", "-of", "json", str(video)], text=True).stdout
    s = (json.loads(r or "{}").get("streams") or [{}])[0]
    a, _, b = str(s.get("avg_frame_rate", "0/1")).partition("/")
    return s.get("width", 0), s.get("height", 0), float(a) / float(b or 1) if float(b or 1) else 0.


def watch(video, wanted, w, h, fps):
    """the film once, small: how much the most changed parts change from picture to picture, the share of parts that change, and the wanted pictures by their number"""
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(video), "-an", "-vf", f"fps={fps:.5f},scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    last, some, whole, pics, n = None, [], [], {}, w * h * 3
    while len(b := p.stdout.read(n)) == n:
        f = np.frombuffer(b, np.uint8).reshape(h, w, 3)
        if len(some) in wanted:
            pics[len(some)] = f
        g = (f @ np.array([.3, .59, .11], np.float32)).reshape(h // 2, 2, w // 2, 2).mean((1, 3))
        d = np.zeros(1) if last is None else np.abs(g - last).reshape(h // 16, 8, w // 16, 8).mean((1, 3)).ravel()
        some.append(float(np.sort(d)[-3:].mean()))
        whole.append(float((d > 4).mean()))
        last = g
    p.stdout.close()
    p.wait()
    return np.array(some), np.array(whole), pics


def moments(v, whole, fps):
    """[(second, starts | stops | cut | peak)] of the movement in the picture"""
    out, n = [], max(2, round(fps * .1))
    for i in range(1, len(v) - 1):
        a, b = v[max(0, i - n):i], v[i:i + n]
        before = a.mean()
        if whole[i] > .6 and v[i] > 12 and v[i] > 2.5 * max(np.median(a), np.median(v[i + 1:i + 1 + n]), .5):
            out.append((i / fps, "cut"))
        elif v[i] > 1.2 and v[i] > 2.2 * before + .5 and v[i - 1] <= 2.2 * before + .5:
            out.append((i / fps, "starts"))
        elif before > 1.2 and b.mean() < .45 * before and v[i - 1] >= .45 * before:
            out.append((i / fps, "stops"))
        elif v[i] > 2 and v[i] >= v[max(0, i - n):i + n + 1].max() and v[i] > 1.6 * v[max(0, i - n):i + n + 1].mean():
            out.append((i / fps, "peak"))
    return out


def find(dry, track, at, others=(), reach=.5):
    """where a recording really lies in a track near `at`: its second, how well it matches, how far the place stands above the next best one, its gain. others: the seconds at which the same recording
    comes as well; each is looked for nearer to its own cue than to those"""
    from scipy import signal
    a, n = max(0, int((at - reach) * SR)), min(len(dry), int(1.5 * SR))
    t, d = track[a:a + int(2 * reach * SR) + n], dry[:n]
    if len(t) <= n or not np.any(d):
        return None
    d1, t1 = (signal.lfilter([1, -.95], [1], q) for q in (d, t))   # brings the high sounds forward, where a voice is weak
    c = signal.fftconvolve(t1, d1[::-1], "valid")
    s, e = np.concatenate([[0], np.cumsum(t1.astype(np.float64) ** 2)]), float((d1 ** 2).sum()) + 1e-12
    k, near = int(at * SR) - a, int(min([reach] + [abs(o - at) / 2 for o in others]) * SR)
    lo = max(0, k - near)
    i = lo + int(np.argmax(c[lo:k + near + 1]))
    far = np.abs(c)
    for q, r in [(i, 480)] + [(int(o * SR) - a, 2880) for o in others]:
        far[max(0, q - r):max(0, q + r)] = 0
    return dict(at=(a + i) / SR, match=float(c[i] / math.sqrt(max(s[i + n] - s[i], 1e-9) * e)), clear=float(c[i] / (far.max() + 1e-9)), gain=float(c[i] / e))


def beside(own, rest):
    """the share of its time in which a sound stands out of everything else, in two thirds of an octave or more"""
    from scipy import signal
    n, m = min(len(own), len(rest)), SR // 50
    if n < m:
        return None

    def bands(x):
        f, _, Z = signal.stft(x, SR, nperseg=m, noverlap=m // 2, boundary=None, padded=False)
        lo = [125 * 2 ** (k / 3 - 1 / 6) for k in range(21)]
        return np.stack([(np.abs(Z) ** 2)[(f >= a) & (f < max(a * 2 ** (1 / 3), a + 51))].sum(0) for a in lo])
    a, b = bands(own[:n]), bands(rest[:n])
    loud = a.sum(0) > a.sum(0).max() * .03
    return float((((a > 2 * b) & (a > a.max() * 1e-4)).sum(0) >= 2)[loud].mean()) if loud.any() else None


def film(video, cues, dirs, stems=None, out=None, most=None, say=print):
    """every sound of a film beside its note, its picture, the voice and its neighbour -> the rows. out: a folder for HEARD.md and heard.jpg. most: seconds; what is not heard by then stays open, the
    next call goes on there. It judges nothing for good: only a picture says whether the thing is there"""
    t0 = time.time()
    E, stems = Ears(), Path(stems) if stems and (Path(stems) / "sfx.wav").is_file() else None
    cues = sorted(((list(c) + [None] * 4)[:5] for c in cues), key=lambda c: float(c[1]))
    mix, own, rest = load(video), None, None
    if stems:
        own, others = load(stems / "sfx.wav"), [load(q) for q in stems.glob("*.wav") if q.name != "sfx.wav"]
        rest = np.zeros(max([len(q) for q in others] + [len(own)]), np.float32)
        for q in others:
            rest[:len(q)] += q
    voice = speech_level(load(stems / "voice.wav") if stems and (stems / "voice.wav").is_file() else mix)
    rows, S = [], []
    for no, (name, t, length, vol, note) in enumerate(cues, 1):
        name, t, note, flags, gain = str(name), float(t), str(note or "").strip(), [], None
        f = sound_file(name, dirs)
        length = float(length) if isinstance(length, (int, float)) and length else None
        if f:
            s, at, vol = Sound(f, None, length), t, float(vol or 1)
            try:
                q = find(s.x() * vol, own if own is not None else mix, t, [float(c[1]) for c in cues if str(c[0]) == name and abs(float(c[1]) - t) > .02])
            except ValueError:
                say(f"{f}: cannot be read")
                continue
            if q and (q["match"] > .4 if own is not None else q["clear"] > 1.45):      # in a finished mix alone 40 of 64 sounds were found, none at a wrong place
                at, gain = q["at"], q["gain"] * vol
                if abs(at - t) > .06:
                    flags.append(f"lies {at - t:+.2f} s from its cue")
            elif own is not None:
                flags.append("not found in the effects track")
        else:
            at, gain = t, 1.
            s = Sound(x=(own if own is not None else mix)[int(t * SR):int((t + (length or .8)) * SR)].copy())
            flags.append("its file was not found")
        d, x = E.body(s), s.x()
        sh = shape(d)
        if sh == "silent":
            flags.append("silent")
        hit = at + (0 if sh == "silent" else d["loudest_at"] if sh == "swell" else d["hits"][0] if sh == "run" and d["hits"] else d["crest"] / 1000)      # the moment the ear takes as "now"
        level = None if gain is None or sh == "silent" else d["loud"] + 20 * math.log10(max(gain, 1e-6)) - voice
        heard = None
        if gain is not None and f:
            n = int(at * SR)
            heard = beside(gain * x, rest[n:n + len(x)] if rest is not None else mix[n:n + len(x)] - gain * x[:max(0, len(mix) - n)])
            if heard is not None and heard < .15:
                flags.append("covered: hardly heard beside the voice and the music")
        if level is not None and level > 3:
            flags.append(f"{level:.0f} dB over the voice")
        plain = re.sub(r"[\W\d_]+", " ", Path(name).stem).strip()
        rows.append(dict(no=no, name=name, at=round(at, 3), hit=round(hit, 3), note=note, event=note or re.sub(r" \w$", "", plain), shape=sh, seconds=d["heard"], level=None if level is None else round(level), stands_out=heard and round(heard, 2),
                         heard="?", fits="?", chance=None, flags=flags))
        S.append(s)
    w, h, fps = size_of(video)
    if rows and fps:
        W, H = (256, 144) if w >= h else (144, 256)
        want = {no: [max(0, round((r["hit"] + dt) * fps)) for dt in (-.2, .03, .3)] for no, r in enumerate(rows)}
        some, whole, pics = watch(video, {k for v in want.values() for k in v} if out else set(), W, H, fps)
        ev = moments(some, whole, fps)
        for r in rows:
            m = min((m for m in ev if abs(m[0] - r["hit"]) <= NEAR), key=lambda m: abs(m[0] - r["hit"]), default=None)
            part = some[max(0, int((r["at"] - NEAR) * fps)):int((r["at"] + max(r["seconds"], .1) + NEAR) * fps) + 1]
            r["picture"] = "stands still" if len(part) and part.max() < STILL else f"{r['hit'] - m[0]:+.2f} s, {m[1]}" if m else "moves all the time"
            if r["picture"] == "stands still":
                r["flags"].append("nothing moves in the picture around it")
            elif m and r["shape"] == "hit" and abs(r["hit"] - m[0]) > LATE:
                r["flags"].append(f"{abs(r['hit'] - m[0]):.2f} s {'after' if r['hit'] > m[0] else 'before'} the picture {m[1]}")
    extra, why = [], None
    if own is not None:                                          # heard, but in no cue
        e = envelope(own, .05, .01)
        busy = np.zeros(len(e), bool)
        for r, s in zip(rows, S):
            busy[max(0, int((r["at"] - .15) * 100)):int((r["at"] + len(s.x()) / SR + .4) * 100)] = True
        on = np.diff(np.concatenate([[0], ((e > max(-55, np.percentile(e, 99) - 30)) & ~busy).astype(int), [0]]))
        extra = [dict(start=p / 100, end=q / 100, heard="?") for p, q in zip(np.where(on == 1)[0], np.where(on == -1)[0]) if q - p > 5]
    live = [i for i, r in enumerate(rows) if r["shape"] != "silent"]
    try:
        got = []
        for k in range(0, len(live), 8):
            if k and most and time.time() - t0 > most:
                why = f"{k} of {len(live)} sounds were listened to in {most:.0f} s; the same command again goes on there"
                live, extra = live[:k], []
                break
            got.append(E.listen([S[i] for i in live[k:k + 8]]))
        if live:
            a, g = (np.concatenate(q) for q in zip(*got))
            B = [E.body(S[i]) for i in live]
            K, P = E.what(a, g, B), E.fits(a, g, B, [rows[i]["event"] for i in live])
            dim, u = E.vague([rows[i]["event"] for i in live]), unit(a - E.A.mean(0))
            for k, i in enumerate(live):
                r, p = rows[i], float(P[k, k])
                r.update(heard=say_what(K[k]), chance=round(p, 2), fits="vague" if cannot_be_heard(r["event"]) else "unsure" if dim[k] and answer(p) == "no" else answer(p))
                if r["fits"] == "no":
                    r["flags"].insert(0, "sounds like something else than its note" if r["note"] else "does not sound like its name")
                if k and u[k] @ u[k - 1] > CAL["alike"] and r["at"] - rows[live[k - 1]]["at"] < 12:
                    r["flags"].append(f"very like the one {r['at'] - rows[live[k - 1]]['at']:.1f} s before")
        if extra:
            T = [Sound(x=own[int(q["start"] * SR):int(q["end"] * SR)].copy()) for q in extra]
            for q, z in zip(extra, E.what(*E.listen(T), [E.body(s) for s in T])):
                q["heard"] = say_what(z)
    except NoEars as e:
        why = str(e)
    for i in range(1, len(rows)):
        if S[i].path and S[i].path == S[i - 1].path and rows[i]["at"] - rows[i - 1]["at"] < 20:
            rows[i]["flags"] = [x for x in rows[i]["flags"] if not x.startswith("very like")] + [f"the same recording as {rows[i]['at'] - rows[i - 1]['at']:.1f} s before"]
    r = dict(video=str(video), seconds=round(len(mix) / SR, 1), voice=round(voice, 1), tracks=own is not None, sounds=rows, without_cue=extra, models=any(q["heard"] != "?" for q in rows), said=why)
    if out:
        Path(out).mkdir(parents=True, exist_ok=True)
        r["pages"] = sheets([(q, [pics.get(k) for k in want[no]]) for no, q in enumerate(rows)], Path(out), W, H) if rows and fps else []
        (Path(out) / "HEARD.md").write_text(page(r), encoding="utf-8")
    E.close()
    return r


def clock(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def summary(r):
    named, bare = ([q["fits"] for q in r["sounds"] if bool(q["note"]) == b] for b in (True, False))
    said = [f"{named.count('yes')} fit their note, {named.count('unsure')} unsure, {named.count('no')} do not, {named.count('vague')} notes say nothing one could hear"] if named else []
    said += [f"{len(bare)} have no note, so nobody knows whether they fit the picture ({bare.count('no')} do not even sound like the name of their file)"] if bare else []
    return (f"{len(r['sounds'])} sounds" + (": " + "; ".join(said) if r["models"] else "") +
            f"; {sum(bool(q['flags']) for q in r['sounds'])} with a remark" + (f"; {len(r['without_cue'])} heard without a cue" if r["without_cue"] else ""))


def page(r):
    """review/HEARD.md"""
    cell = lambda s: str(s).replace("|", "/")
    L = ["# What is heard beside what is seen", "", summary(r) + ".", "",
         "Written by a program that listens. It stops nothing and it is sometimes wrong (1 right sound in 10 is called `no`, 1 wrong one in 10 to 30 passes as `yes`, more often when it is of a related kind; cups, tills, sticky tape, cloth and single",
         "clicks are its weak kinds). So first look: three pictures of every sound, just before it, at it and after it, with what is heard under them: " + (", ".join(f"[{p}]({p})" for p in r.get("pages") or []) or "no pictures") + ". Is the thing that is heard there,",
         "and does it do that at this moment? Then change the recording (`hear.py choose \"THE NOTE\"`), the moment, the volume or the note. `vague`: the note says nothing one could hear.", ""]
    L += [r["said"] + ".", ""] if r["said"] else []
    if none := [q["name"] for q in r["sounds"] if not q["note"]]:
        L += [f"{len(none)} sounds have no note, the fifth word of a cue. They could only be compared with the name of their file (`name: yes`), and that says nothing about the picture.", ""]
    if not r["tracks"] and (lost := [str(q["no"]) for q in r["sounds"] if q["level"] is None]):
        L += [f"There were no separate tracks (`mix_audio.py mix --stems`), and in the finished mix these could not be told from the voice and the music, which happens to one in three: {', '.join(lost)}. Their second is the one of the cue.", ""]
    L += ["| | time | sound | note | heard | fits | the hit and the picture | under the voice | remark |", "|---|---|---|---|---|---|---|---|---|"]
    L += [f"| {q['no']} | {clock(q['hit'])} | {cell(q['name'])} | {cell(q['note'] or '-')} | {cell(q['heard'])} | {'' if q['note'] or q['fits'] == '?' else 'name: '}{q['fits']} | {q.get('picture', '-')} | {'-' if q['level'] is None else str(-q['level']) + ' dB'} | {cell('; '.join(q['flags']))} |" for q in r["sounds"]]
    L += ["", "## Heard without a cue", ""] + [f"- {clock(q['start'])} to {clock(q['end'])}: {q['heard']}" for q in r["without_cue"]] if r["without_cue"] else []
    return "\n".join(L) + "\n"


def sheets(rows, out, W, H, each=40):
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.load_default(13)
    except TypeError:
        font = ImageFont.load_default()
    for f in out.glob("heard*.jpg"):
        f.unlink()
    names = []
    for k in range(0, len(rows), each):
        part, C = rows[k:k + each], 2 if W > H else 3
        img = Image.new("RGB", (C * (3 * W + 16), -(-len(part) // C) * (H + 40)), "white")
        dr = ImageDraw.Draw(img)
        most = 3 * W // 7
        for i, (r, P) in enumerate(part):
            x, y = i % C * (3 * W + 16), i // C * (H + 40)
            for j, p in enumerate(P):
                if p is not None:
                    img.paste(Image.fromarray(np.ascontiguousarray(p)), (x + j * W, y))
            dr.text((x + 4, y + H + 3), f"{r['no']}. {clock(r['hit'])} {r['name']}: {r['heard']}"[:most], fill="black", font=font)
            dr.text((x + 4, y + H + 20), (f"note: {r['note'] or '-'} | fits: {r['fits']}" + (f" | {'; '.join(r['flags'])}" if r["flags"] else ""))[:most], fill=(170, 0, 0) if r["flags"] else (90, 90, 90), font=font)
        names.append(f"heard{k // each + 1 if len(rows) > each else ''}.jpg")
        img.save(out / names[-1], quality=86)
    return names
