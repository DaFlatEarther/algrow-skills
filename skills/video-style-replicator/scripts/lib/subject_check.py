#!/usr/bin/env python3
"""Does this clip actually SHOW what the shot asks for? A picture check with SigLIP (google/siglip-base-patch16-224:
free, no key, ~800 MB downloaded once, ~0.3-0.5 s per frame on a CPU).

For each clip, 3 frames are scored against "a photo of <query>" (SigLIP gives an independent probability per text) and
against a few look-alikes that are never wanted as b-roll: a video game, a 3D render / CGI, someone talking to the camera,
a slide. The clip passes when its best frame matches the subject (>= MIN_MATCH) and no unwanted look wins clearly.

Thresholds: a real match usually scores 0.1-0.99, a miss under 0.01 (calibration of the same check in an earlier b-roll
pipeline, 70 shots). Dark or odd-angle shots can score low too: a fail means "look at it", the review sheet decides.

Two more pretrained classifiers run on the same 3 frames (downloaded once, free, no key):
  watermark  prithivMLmods/Watermark-Detection-SigLIP2 (Apache-2.0): channel bugs, semi-transparent and spaced-letter
             watermarks, icon logos with no text - what the OCR in source.py clean cannot read. It is NOT reliable alone:
             on 286 YouTube clips, real marks scored 0.67-0.96 and clean clips up to 0.90 (fine texture, bokeh, keys,
             book spines), crops of the corners did not separate them either. So >= WM_HARD rejects, WM_SOFT..WM_HARD
             is a soft note "maybe_watermark" that the sheet review must look at (corners!). Text marks are caught by
             source.py clean (OCR + still overlay), which stays the main watermark check.
  render_ai  umm-maybe/AI-image-detector (CC-BY-4.0): 3D renders and AI-generated pictures, which SigLIP cannot tell from
             camera footage. Mean P >= AI_HARD -> reject; AI_SOFT..AI_HARD -> soft note "maybe_render" (look at it): heavily
             graded stock footage can score high too (test v5: an AI forest 0.71, a 3D Moon 0.77, but a real stock crowd shot 0.69),
             so it only rejects when very sure.
Each classifier is skipped when it cannot load (no network the first time): the sheet review then has to catch those.

People: talking heads, presenters next to a slide and stage talks are judged relative to the subject (softmax over the
subject, neutral scenes and PERSON prompts); see PERSON_HARD. check_full(..., strict=True) asks generic stock for a closer match
(MIN_MATCH_STRICT); people_ok=True turns a presenter into a soft note for event / official footage.

Optional: without torch + transformers installed, check() returns None and the sheet review is the only subject check.

  python source.py subject "<query>" clip1.mp4 clip2.mp4 ...
"""
import subprocess
import sys
import threading
from pathlib import Path

MODEL = "google/siglip-base-patch16-224"
MIN_MATCH = 0.01
MIN_MATCH_STRICT = 0.03      # generic stock must match the line closely (strict=True): a city street scores ~0.015
#                              for "a residential street", a matching street 0.03-0.99
# People talking to the camera, presenters and stage talks. SigLIP's sigmoid scores are tiny for these looks, so they
# are judged RELATIVE to the subject: softmax over [subject] + NEUTRAL + PERSON prompts, per frame (calibration below).
# A share >= PERSON_HARD on 2+ frames (or on one frame with the mean >= PERSON_HARD) flags "talking_head".
PERSON = ["a person talking to the camera", "a close-up of a person's face looking at the camera",
          "a news presenter or youtuber talking in front of a backdrop",
          "a presenter standing next to a presentation screen", "a man giving a talk on stage with slides"]
PERSON_HARD = 0.6
# Neutral scenes share the softmax with the subject: without them, a clip that does not match the subject prompt at
# all pushed its mass onto the person prompts (aerial city clips read as talking heads). With them (2026-12-10):
# stock 0.00-0.11 whatever the subject prompt, face-cams / presenters 0.79-1.00.
NEUTRAL = ["a photo of a city", "a photo of a street", "a photo of a landscape", "a photo of a building",
           "a photo of an object", "a photo of a room", "a screenshot of an app", "a crowd of people"]
UNWANTED = {"game": "a screenshot of a video game", "render": "a 3D computer render, CGI",
            "talking_head": "a person talking to the camera", "slide": "a presentation slide with text"}
UNWANTED_MIN = 0.30          # an unwanted look this likely AND well above the subject -> reject
WM_MODEL, WM_SUB, WM_HARD, WM_SOFT = "prithivMLmods/Watermark-Detection-SigLIP2", "checkpoint-1424", 0.93, 0.60
AI_MODEL, AI_HARD, AI_SOFT = "umm-maybe/AI-image-detector", 0.80, 0.55

_M = {}
_LOCK = threading.Lock()


def _room():
    """is there room for the models? They and torch take about 4 GB in every process that loads them. Six agents that searched at the same time
    made the page file of Windows grow until the disk was full. So one or two processes at a time on this machine; the others wait up to
    5 minutes. None when there is room, else the reason."""
    import shutil
    try:
        import priority
    except ImportError:
        return None
    if "slot" not in _M:
        free = priority.memory()[1]
        _M["slot"] = priority.slot("picture_models", 2 if free is None or free >= 12 else 1, wait=300)
        _M["slot"].__enter__()                       # held until this process ends
    free, disk = priority.memory()[1], shutil.disk_usage(str(Path.home())).free / 2 ** 30
    if free is not None and free < 4:
        return f"only {free:.1f} GB of memory free, the picture models need 4"
    if disk < 8:
        return f"only {disk:.0f} GB free on the disk, the page file needs room for the picture models"
    return None


def _load():
    with _LOCK:
        if "m" not in _M:
            why = _room()
            if why:
                print(f"PICTURE CHECK DID NOT RUN: {why}. Look at every sheet with your own eyes", file=sys.stderr, flush=True)
                _M["m"] = None
                return None
            try:
                import torch  # noqa: F401
                from transformers import AutoModel, AutoProcessor
            except ImportError:
                _M["m"] = None
                return None
            _M["p"] = AutoProcessor.from_pretrained(MODEL)
            _M["m"] = AutoModel.from_pretrained(MODEL).eval()
    return _M["m"]


def _clf(key, repo, sub=None):
    """a pretrained image classifier, loaded once; None when it cannot load"""
    with _LOCK:
        if key not in _M and "m" in _M and _M["m"] is None:
            _M[key] = None                           # no room or no torch: said once by _load
        if key not in _M:
            try:
                from transformers import AutoImageProcessor, AutoModelForImageClassification
                kw = {"subfolder": sub} if sub else {}
                mod = AutoModelForImageClassification.from_pretrained(repo, **kw).eval()
                lab = {i: l.lower() for i, l in mod.config.id2label.items()}
                bad = next(i for i, l in lab.items() if l in ("watermark", "artificial"))
                _M[key] = (AutoImageProcessor.from_pretrained(repo, **kw), mod, bad)
            except Exception as e:
                print(f"  subject_check: {repo} unavailable ({str(e)[:80]})")
                _M[key] = None
    return _M[key]


def _clf_prob(key, repo, sub, ims):
    c = _clf(key, repo, sub)
    if c is None or not ims:
        return None
    import torch
    proc, mod, bad = c
    with _LOCK:
        with torch.no_grad():
            pr = mod(**proc(images=ims, return_tensors="pt")).logits.softmax(-1)[:, bad].numpy()
    return round(float(pr.mean()), 4)


def frames(path, fracs=(0.2, 0.5, 0.8), width=480):
    """3 frames as PIL images: one ffmpeg pass (clean_check.frames_of), not one seek per frame"""
    from PIL import Image
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        import clean_check
        fr, _ = clean_check.frames_of(Path(path), n=8, width=width)
    except Exception:
        fr = []
    if fr:
        pick = [fr[min(len(fr) - 1, int(len(fr) * f))] for f in fracs]
        return [Image.fromarray(f[..., ::-1]) for f in pick]
    return _frames_seek(path, fracs, width)


def _frames_seek(path, fracs=(0.2, 0.5, 0.8), width=448):
    from PIL import Image
    import io
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        dur = float(p.stdout.strip())
    except ValueError:
        dur = 0.0
    out = []
    for f in fracs if dur else (0,):
        q = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{dur * f:.2f}", "-i", str(path), "-frames:v", "1",
                            "-vf", f"scale={width}:-2", "-f", "image2", "-c:v", "mjpeg", "-"], capture_output=True)
        if q.stdout:
            out.append(Image.open(io.BytesIO(q.stdout)).convert("RGB"))
    return out


def scores(path, query):
    """{"subject": best probability over the frames, "<unwanted>": best probability, ...} or None (no model)"""
    m = _load()
    if m is None:
        return None
    import torch
    ims = frames(path) if Path(str(path)).suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp") else \
        [__import__("PIL.Image", fromlist=["Image"]).open(path).convert("RGB")]
    if not ims:
        return {"subject": 0.0}
    texts = [f"a photo of {query}"] + list(UNWANTED.values())
    with _LOCK:                                  # one model, many threads: one forward pass at a time
        inp = _M["p"](text=texts + NEUTRAL + PERSON, images=ims, padding="max_length", return_tensors="pt")
        with torch.no_grad():
            logits = m(**inp).logits_per_image                              # (frames, texts + NEUTRAL + PERSON)
            prob = torch.sigmoid(logits[:, :len(texts)]).numpy()
            rel = torch.softmax(torch.cat([logits[:, :1], logits[:, len(texts):]], 1), 1).numpy()
    best = prob.max(axis=0)
    out = {"subject": round(float(best[0]), 4), **{k: round(float(best[i + 1]), 4) for i, k in enumerate(UNWANTED)}}
    person = rel[:, 1 + len(NEUTRAL):].sum(axis=1)                          # per frame: share of the person looks
    out["person_rel"] = round(float(person.mean()), 4)
    out["person_frames"] = int((person >= PERSON_HARD).sum())
    for key, repo, sub in (("watermark", WM_MODEL, WM_SUB), ("render_ai", AI_MODEL, None)):
        v = _clf_prob(key, repo, sub, ims)
        if v is not None:
            out[key] = v
    return out


def check_full(path, query, strict=False, people_ok=False):
    """-> (hard flags, soft notes, scores); (None, [], None) when the model is not installed.
    strict: generic stock, the subject must score >= MIN_MATCH_STRICT. people_ok: event / official footage where
    people on a stage or speaking are the point (a presenter is then a soft note, not a reject)."""
    s = scores(path, query)
    if s is None:
        return None, [], None
    flags, soft = [], []
    if s["subject"] < (MIN_MATCH_STRICT if strict else MIN_MATCH):
        flags.append("off_subject")
    for k in UNWANTED:
        if s.get(k, 0) >= UNWANTED_MIN and s[k] > s["subject"] * 3:
            flags.append(k)
    n = s.get("person_frames", 0)
    if (n >= 2 or (n >= 1 and s.get("person_rel", 0) >= PERSON_HARD)) and "talking_head" not in flags:
        (soft if people_ok else flags).append("talking_head")
    if s.get("watermark", 0) >= WM_HARD:
        flags.append("watermark")
    elif s.get("watermark", 0) >= WM_SOFT:
        soft.append("maybe_watermark")
    if s.get("render_ai", 0) >= AI_HARD:
        flags.append("render_ai")
    elif s.get("render_ai", 0) >= AI_SOFT:
        soft.append("maybe_render")
    return flags, soft, s


def check(path, query, strict=False):
    """-> list of hard flags ([] = keep), or None when the model is not installed"""
    return check_full(path, query, strict)[0]


def score_images(images, texts):
    """sigmoid probabilities (len(images), len(texts)) of PIL images against texts, or None without the model.
    Used by real_assets.py to find the moment of a long official video that shows the line."""
    m = _load()
    if m is None or not images:
        return None
    import torch
    with _LOCK:
        inp = _M["p"](text=list(texts), images=list(images), padding="max_length", return_tensors="pt")
        with torch.no_grad():
            return torch.sigmoid(m(**inp).logits_per_image).numpy()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    q = sys.argv[1]
    for f in sys.argv[2:]:
        h, so, sc = check_full(f, q)
        print(f, sc, h, so)
