"""said_seen.py - what the voice says while each picture stands: the link between word and picture, which no sheet of stills shows.

analyze.py channel said --out reap [--only V1 V2] [--whisper-model small]
  -> reap/said/V1.json   words with seconds, one row per shot with the words spoken over it
     reap/said/V1.txt    the same to read: `1:02.4  2.1 s  | words`
     reap/said/V1_1.jpg  every shot with its words underneath, 40 on a page
     reap/said/voice.json  words per minute, share of pauses, words per sentence, words per picture, for DNA.md

Two videos are enough. A channel is understood when you can say for each picture WHY it stands on these words: it shows the noun, it proves the
claim, it makes a joke of it, it moves the film's running object on. The effects are the form; this is what they are for."""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def _words(f, model, lang):
    import whisper_card
    whisper_card.find()
    from faster_whisper import WhisperModel
    import os
    threads = max(2, min(6, (os.cpu_count() or 4) // 3))
    last = None
    for dev, kind in (("cuda", "int8_float16"), ("cpu", "int8")):
        try:
            m = WhisperModel(model, device=dev, compute_type=kind, cpu_threads=threads)
            segs, info = m.transcribe(str(f), language=lang or None, word_timestamps=True, vad_filter=True, beam_size=1 if dev == "cpu" else 5)
            return [[w.word.strip(), round(w.start, 2), round(w.end, 2)] for s in segs for w in (s.words or [])], info.language
        except (RuntimeError, ValueError, OSError) as e:
            last = e
    raise SystemExit(f"no words: {str(last)[:160]}")


def rows(words, stretches):
    """One row per shot; a word belongs to the shot in which its middle falls."""
    out = [{"t0": s["t0"], "t1": s["t1"], "t": s["t"], "jpg": s.get("jpg"), "said": []} for s in stretches]
    i = 0
    for w, a, b in words:
        m = (a + b) / 2
        while i < len(out) - 1 and m >= out[i]["t1"]:
            i += 1
        if out:
            out[i]["said"].append(w)
    for r in out:
        r["said"] = " ".join(r["said"])
    return out


def voice(words, seconds):
    if not words:
        return {}
    gaps = [b[1] - a[2] for a, b in zip(words, words[1:])]
    pause = sum(g for g in gaps if g >= 0.25) + max(0.0, seconds - words[-1][2]) + words[0][1]
    text = " ".join(w[0] for w in words)
    sent = [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    n = sorted(len(s.split()) for s in sent) or [0]
    return {"words": len(words), "words_per_min": round(len(words) / max(seconds, 1) * 60, 1), "pause_pct": round(100 * pause / max(seconds, 1), 1),
            "longest_pause_s": round(max(gaps or [0]), 2), "words_per_sentence": n[len(n) // 2],
            "first_words": " ".join(text.split()[:40]), "last_words": " ".join(text.split()[-40:])}


def sheet(rs, folder, title, dst, cols=8):
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("arial.ttf", 13)
    except OSError:
        font = ImageFont.load_default()
    w, h, foot = 236, 133, 62
    lines = (len(rs) + cols - 1) // cols
    im = Image.new("RGB", (cols * (w + 6), 24 + lines * (h + foot)), (18, 18, 18))
    d = ImageDraw.Draw(im)
    d.text((6, 4), title, font=font, fill=(255, 255, 255))
    for k, r in enumerate(rs):
        x, y = (k % cols) * (w + 6), 24 + (k // cols) * (h + foot)
        p = folder / (r["jpg"] or "-")
        if p.is_file():
            im.paste(Image.open(p).convert("RGB").resize((w, h)), (x, y))
        d.text((x + 2, y + h + 1), f"{int(r['t0'] // 60)}:{r['t0'] % 60:04.1f}  {r['t1'] - r['t0']:.1f} s", font=font, fill=(250, 225, 60))
        line, ln = "", 0
        for word in (r["said"] or "(no words)").split():
            if d.textlength(line + " " + word, font=font) > w - 6:
                d.text((x + 2, y + h + 15 + ln * 14), line, font=font, fill=(235, 235, 235))
                line, ln = "", ln + 1
                if ln == 3:
                    break
            line = (line + " " + word).strip()
        if ln < 3 and line:
            d.text((x + 2, y + h + 15 + ln * 14), line, font=font, fill=(235, 235, 235))
    im.save(dst, quality=86)


def main(out, videos=(), model="small", language=None):
    out = Path(out)
    dst = out / "said"
    dst.mkdir(parents=True, exist_ok=True)
    looks = {json.loads(p.read_text("utf8"))["v"]: json.loads(p.read_text("utf8")) for p in sorted((out / "look").glob("V*_0.json"))}
    if not looks:
        raise SystemExit(f"{out}/look holds no read video yet: `analyze.py channel start ... --out {out}` first")
    import host
    import priority
    host.end_with_it()
    priority.apply()
    want = [v.strip(",").upper() for v in videos] or list(looks)[:2]
    all_ = {}
    for v in want:
        L = looks.get(v)
        if not L:
            print(f"{v}: not in {out}/look")
            continue
        keep = dst / f"{v}.json"
        old = json.loads(keep.read_text("utf8")) if keep.is_file() else None
        words, lang = (old["words"], old["language"]) if old else _words(L["file"], model, language)
        rs = rows(words, L["stretches"])
        vo = voice(words, L["seconds"])
        vo["words_per_picture"] = round(len(words) / max(1, len(rs)), 1)
        keep.write_text(json.dumps({"video": L["video"], "language": lang, "voice": vo, "rows": rs, "words": words}, ensure_ascii=False), "utf8")
        (dst / f"{v}.txt").write_text("\n".join(f"{int(r['t0'] // 60)}:{r['t0'] % 60:04.1f}  {r['t1'] - r['t0']:4.1f} s  | {r['said']}" for r in rs), "utf8")
        folder = next((p for p in (out / "look", out / "look" / "s") if rs and (p / (rs[0]["jpg"] or "-")).is_file()), out / "look")
        n = 0
        for k in range(0, len(rs), 40):
            n += 1
            sheet(rs[k:k + 40], folder, f"{v} = {L['video']}: every picture with the words spoken over it", dst / f"{v}_{n}.jpg")
        all_[v] = vo
        if not words:
            print(f"{v}: nobody speaks in it: {dst.as_posix()}/{v}.txt, {n} pages. So in the whole channel? Then `- no voice` in DNA.md")
            continue
        print(f"{v}: {vo['words_per_min']} words a minute, {vo['pause_pct']} % pauses, {vo['words_per_picture']} words per picture, {vo['words_per_sentence']} words per sentence: {dst.as_posix()}/{v}.txt, {n} pages")
    if all_:
        p = dst / "voice.json"
        have = json.loads(p.read_text("utf8")) if p.is_file() else {}
        p.write_text(json.dumps({**have, **all_}, indent=1, ensure_ascii=False), "utf8")
        print("For DNA.md, `## Word and picture`: why each kind of picture stands on its words (shows the noun | proves | jokes | moves the running object on), with three real lines each.")


def behind(out):
    """the first two videos in a process of its own while the list is written: a minute or two for 10 minutes of film"""
    import host
    host.owner()                                                         # this command ends at once: the one it starts learns from here whose it is
    log = open(Path(out) / "said.log", "w", encoding="utf-8")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    return subprocess.Popen([sys.executable, str(Path(__file__).resolve()), str(out)], stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=flags)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
