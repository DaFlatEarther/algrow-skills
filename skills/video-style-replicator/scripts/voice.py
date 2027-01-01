#!/usr/bin/env python3
"""voice.py - the voice-over of a film, from its script and a voice ID.

    python voice.py                                      what this computer can do: the voice of the user, the balance
    python voice.py find "calm british narrator"         voices to listen to, with their IDs (--language en, --gender male|female)
    python voice.py make SCRIPT.txt --voice ID           speaks the script into voice.mp3 beside it (--out FILE)
      --try                                              only the first sentences, to hear the voice and measure its pace before the whole script is paid
      --pace 175                                         the words per minute of the channel (kit, DNA.md): the finished take is brought to it, up to 8 % faster or 7 % slower, same pitch, nothing
                                                         more is paid. Further away than that: `--model eleven_multilingual_v2 --speed 1.2` (.7 to 1.2; the same voice went from 155 to 184
                                                         words a minute; eleven_v4 does not listen to --speed), else another voice. The untouched take stays as voice_take.mp3
      --speed 1.05   --model eleven_v4   --language en   --stability .5   --similarity .5   --style 0   --fast   --provider elevenlabs|stealth|minimax
    python voice.py pauses TAKE.mp3 --script SCRIPT.txt --words transcript.json --usual .33 --pace 175 --out voice.mp3
                                                         the stops of the script ([1.4] = nothing is said for 1.4 s) and the channel's usual pause everywhere else; the transcript moves
                                                         along. Nothing is paid: as often as you like, always from the untouched take. `voice.py pauses FILE --words W` alone measures

It needs the user's Algrow key on this computer (ALGROW_API_KEY); voices are paid from their balance, a few cents for ten minutes. Without that key: any voice
tool among your own tools (Algrow, ElevenLabs, another) with the same voice ID and the text `voice.py text SCRIPT` prints, or the user's own mp3.
Headings, comments and links of the script are not spoken. The same script with the same voice is never paid twice."""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))
import argparse
import re
import sys
import time
from pathlib import Path

import algrow_api
import computer
import host
import profile_file as pf
import voice_over as vo

WITHOUT = ("No Algrow key on this computer. Other ways, in this order: a voice tool among your own tools (Algrow, ElevenLabs or another; give it the voice ID and the text of "
           "`voice.py text SCRIPT`, and save its file as input/voice.mp3), or the user's own voice-over as an mp3. Never ask for a key in the chat.")


def service():
    if host.VOICE:
        sys.exit(host.VOICE)
    k = algrow_api.key()
    if not k:
        sys.exit(WITHOUT)
    return vo.Service(k)


def first_part(t, least=320):
    """whole sentences, at least so many characters"""
    n = 0
    for m in re.finditer(r"[.!?\u2026][\"'\u201d\u2019)]*(?=\s|$)", t):
        n = m.end()
        if n >= least:
            break
    return t[:n] if n >= vo.LEAST else t[:max(least, vo.LEAST)]


def pauses(a):
    import voice_pauses as vp
    if not a.script:
        import json
        import scene_clock
        N = vp.numbers(vp.flat(json.loads(Path(a.words).read_text(encoding="utf-8-sig"))), scene_clock.pauses(a.take))
        return print(vp.said(N) if N else "too few sentences to measure")
    if not a.out or Path(a.out).resolve() == Path(a.take).resolve():
        sys.exit("--out: another file than the take, which stays as it is")
    rare = vp.seldom(a.style)
    stops, k, was, now, lines = vp.respace(a.take, a.out, a.script, a.words, a.usual, a.pace)
    print("\n".join([f"{a.out}: {len(stops)} stops of the script" + (f", {100 * (k - 1):+.1f} % faster" if k != 1 else ""), *lines, f"  before: {vp.said(was)}", f"  now:    {vp.said(now)}"]))
    if a.pace and abs(now["wpm"] - a.pace) > 10:
        print(f"STILL {'SLOW' if now['wpm'] < a.pace else 'FAST'}: the channel speaks {a.pace:.0f} words a minute")
    if stops and rare:
        print(f"REMARK {rare}. Keep the {len(stops)} stops only if they are in the user's own script")
    if not stops and not rare:
        print("no stop in the script. Right for most channels; one that stops its voice on purpose (`Common ground` or `Humour` in DNA.md): [1.2] where the picture answers")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    f = sub.add_parser("find")
    f.add_argument("words", nargs="?", default="")
    f.add_argument("--language")
    f.add_argument("--gender", choices=("male", "female", "neutral"))
    f.add_argument("--n", type=int, default=5)
    t = sub.add_parser("text")
    t.add_argument("script")
    q = sub.add_parser("pauses")
    q.add_argument("take")
    q.add_argument("--script")
    q.add_argument("--words", required=True)
    q.add_argument("--usual", type=float, default=.33)
    q.add_argument("--pace", type=float)
    q.add_argument("--style", help="the kit: says so when its channel hardly ever stops the voice")
    q.add_argument("--out")
    m = sub.add_parser("make")
    m.add_argument("script")
    m.add_argument("--voice", help="the voice ID; without it the one saved with onboard.py")
    m.add_argument("--out")
    m.add_argument("--try", dest="try_", action="store_true")
    m.add_argument("--provider", choices=("elevenlabs", "stealth", "minimax"))
    m.add_argument("--model", default=vo.MODEL)
    m.add_argument("--language")
    m.add_argument("--fast", action="store_true")
    m.add_argument("--pace", type=float, help="words a minute of the channel: the take is brought to it, within -7 to +8 %%")
    for k in ("speed", "stability", "similarity", "style"):
        m.add_argument("--" + k, type=float)
    a = ap.parse_args()
    p = pf.read() or pf.DEFAULTS
    if a.cmd is None:
        k = "" if host.VOICE else algrow_api.key()
        print("Voice of the user: " + (f"voice ID {p['voice_id']}" if p["voice_id"] else "their own recordings" if p["voice"] == "own" else "not chosen yet") + ".")
        b = vo.Service(k).balance() if k else None
        return print(f"Algrow makes voices on this computer: ${b:.2f} on the balance." if b is not None else "The Algrow key is here, but its balance cannot be read right now." if k else host.VOICE or WITHOUT)
    try:
        if a.cmd == "find":
            sv = service()
            L = [v for v in sv.voices(search=a.words, language=a.language, gender=a.gender, page_size=30) if v.get("preview_url")]
            for w in [x for x in re.findall(r"\w{4,}", a.words)] if not L else []:            # the service looks for the words as one: then each alone
                L += [v for v in sv.voices(search=w, language=a.language, gender=a.gender, page_size=10) if v.get("preview_url") and v not in L]
            if not L:
                sys.exit("No voice for these words. Fewer words (narrator, deep, calm), or --gender and --language alone.")
            for v in L[:a.n]:
                print(f"{v['name']}   ID {v['voice_id']}\n  {', '.join(x for x in (v.get('gender'), v.get('age'), v.get('accent')) if x)}. {' '.join((v.get('description') or '').split())[:160]}\n  listen: {v['preview_url']}")
            return print(f"\nSend the user the names and the links. Their choice for good: {computer.script('onboard.py')} save --voice-id ID")
        if a.cmd == "pauses":
            return pauses(a)
        s = Path(a.script)
        if not s.is_file():
            sys.exit(f"there is no script at {s}")
        if s.suffix.lower() not in vo.TEXT:
            sys.exit(f"{s.name}: give me the script as a text file (.txt or .md)")
        text = s.read_text(encoding="utf-8-sig")
        if a.cmd == "text":
            return print(vo.spoken(text, False))
        voice = pf.cleaned("voice_id", a.voice) if a.voice else p["voice_id"]
        if not voice:
            sys.exit("Which voice? --voice ID. The user has none: `voice.py find \"calm narrator\"` gives some to listen to.")
        out = Path(a.out) if a.out else s.with_name("voice.mp3")
        if a.try_:
            text, out = first_part(vo.spoken(text)), out.with_name(out.stem + "_try" + out.suffix)
        take = out.with_name(out.stem + "_take" + out.suffix) if a.pace else out
        for again in range(12, -1, -1):
            try:
                r = vo.make(service(), text, voice, take, a.provider, a.model, a.fast, speed=a.speed, stability=a.stability, similarity_boost=a.similarity, style=a.style, language_code=a.language)
                break
            except vo.No as e:                                                    # closed for a moment: nothing was made and nothing was paid
                if not again or not re.search(r"maintenance|temporarily|try again", str(e), re.I):
                    raise
                print(f"{e}: once more in a minute ({again} more times)", flush=True)
                time.sleep(60)
    except (vo.No, ValueError) as e:
        sys.exit(f"No voice-over: {e}.")
    wpm, far = r["words"] / r["seconds"] * 60, ""
    if a.pace:
        k, r["seconds"] = vo.to_pace(take, out, wpm, a.pace)
        far = f" (the take has {wpm:.0f}, brought to it by {100 * (k - 1):+.1f} %)" if k != 1 else ""
        wpm *= k
        if abs(wpm - a.pace) > 10:
            far += f"\nTHE VOICE IS TOO {'SLOW' if wpm < a.pace else 'FAST'}: the channel speaks {a.pace:.0f} words a minute. This command again with --model eleven_multilingual_v2 --speed {min(1.2, max(.7, a.pace / wpm)):.2f} (eleven_v4 does not listen to --speed), or another voice"
    print(f"{'Was there already, nothing paid' if r['again'] else 'Made'}: {out}   {r['seconds'] / 60:.1f} min, {wpm:.0f} words a minute{far}")
    if a.try_:
        return print("Compare the pace with `Voice and script` in the kit's DNA.md: about 10 words a minute off is fine, else --pace with the channel's number, or another voice. Then the same command without --try.")
    print(f"Next: {computer.script('analyze.py')} {out} --transcribe --out analysis/voice")


if __name__ == "__main__":
    main()
