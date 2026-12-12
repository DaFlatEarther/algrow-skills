#!/usr/bin/env python3
"""
Burnt-in caption file (.ass) in the reference's caption style, from word timings.

    python render_edl.py captions TRANSCRIPT.json --out captions.ass [style options]

TRANSCRIPT.json: analyze.py --transcribe output ({"segments": [{"words": [{"w", "s", "e"}]}]}) or a plain list
of {"w", "s", "e"}. Get word timings for a new voice-over with: analyze.py VOICE.mp3 --transcribe (audio works).

Style options (copy them from what you measured on the reference's frames):
  --font "Montserrat" --size 0.075        size = cap height as a fraction of the frame height
  --weight 900 --upper                     bold / all caps
  --color FFFFFF --active FFE14D           text colour and the colour of the word being spoken (hex RGB)
  --outline 0.008 --outline-color 000000   outline width (fraction of frame height)
  --shadow 0.004 --box                     drop shadow; --box draws an opaque box behind the line
  --pos 0.72                               vertical centre of the caption line (0 top .. 1 bottom)
  --words 3                                max words per card (1 = one word at a time)
  --mode highlight                         highlight (card stays, active word recoloured) | karaoke (fills in)
                                           | pop (each word appears as it is said) | plain (one card, no effect)
  --pop-scale 115                          words scale in from this % (0 = off)
  --width 1920 --height 1080
The font must be installed on the machine that renders (or give ffmpeg fontsdir); pick the closest Google Font.
"""
import argparse
import json
from pathlib import Path


def ts(t):
    t = max(0.0, t)
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def bgr(hexrgb, alpha="00"):
    h = hexrgb.lstrip("#")
    return f"&H{alpha}{h[4:6]}{h[2:4]}{h[0:2]}"


def load_words(p):
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    if isinstance(d, dict):
        words = [w for s in d.get("segments", []) for w in s.get("words", [])]
    else:
        words = d
    return [w for w in words if w.get("s") is not None and w.get("e") is not None and w.get("w", "").strip()]


def cards(words, n):
    """Group words into cards of at most n words; break at sentence ends and at pauses > 0.35 s."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        end = w["w"].rstrip()[-1:] in ".!?,;:" or (nxt and nxt["s"] - w["e"] > 0.35)
        if len(cur) >= n or end or nxt is None:
            out.append(cur)
            cur = []
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("transcript")
    ap.add_argument("--out", required=True)
    ap.add_argument("--font", default="Montserrat")
    ap.add_argument("--size", type=float, default=0.07)
    ap.add_argument("--weight", type=int, default=800)
    ap.add_argument("--upper", action="store_true")
    ap.add_argument("--color", default="FFFFFF")
    ap.add_argument("--active", default="FFE14D")
    ap.add_argument("--outline", type=float, default=0.006)
    ap.add_argument("--outline-color", default="000000")
    ap.add_argument("--shadow", type=float, default=0.003)
    ap.add_argument("--box", action="store_true")
    ap.add_argument("--pos", type=float, default=0.75)
    ap.add_argument("--words", type=int, default=3)
    ap.add_argument("--mode", default="highlight", choices=["highlight", "karaoke", "pop", "plain"])
    ap.add_argument("--pop-scale", type=int, default=0)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    a = ap.parse_args()

    W, H = a.width, a.height
    fs = round(a.size * H / 0.72)          # ASS size is the em box; cap height is ~0.72 em
    bold = -1 if a.weight >= 600 else 0
    border = 3 if a.box else 1
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{a.font},{fs},{bgr(a.color)},{bgr(a.active)},{bgr(a.outline_color)},{bgr('000000', '80')},{bold},0,0,0,100,100,0,0,{border},{a.outline * H:.1f},{a.shadow * H:.1f},5,{int(W * 0.08)},{int(W * 0.08)},0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    y = int(a.pos * H)
    lines = []
    for card in cards(load_words(a.transcript), max(1, a.words)):
        txt = [(w["w"].strip().upper() if a.upper else w["w"].strip()) for w in card]
        c0, c1 = card[0]["s"], card[-1]["e"] + 0.08
        pos = f"\\pos({W // 2},{y})"
        pop = (f"\\fscx{a.pop_scale}\\fscy{a.pop_scale}\\t(0,90,\\fscx100\\fscy100)" if a.pop_scale else "")
        if a.mode == "plain":
            lines.append(f"Dialogue: 0,{ts(c0)},{ts(c1)},Cap,,0,0,0,,{{{pos}{pop}}}{' '.join(txt)}")
        elif a.mode == "karaoke":
            parts = "".join(f"{{\\kf{max(1, round((w['e'] - w['s']) * 100))}}}{t} " for w, t in zip(card, txt))
            # karaoke fills from SecondaryColour to PrimaryColour: swap so the filled part is the active colour
            lines.append(f"Dialogue: 0,{ts(c0)},{ts(c1)},Cap,,0,0,0,,{{{pos}\\1c{bgr(a.active)}\\2c{bgr(a.color)}}}{parts.strip()}")
        else:
            for i, w in enumerate(card):
                s = w["s"]
                e = card[i + 1]["s"] if i + 1 < len(card) else c1
                seg = []
                for j, t in enumerate(txt):
                    if a.mode == "pop" and j > i:
                        seg.append(f"{{\\alpha&HFF&}}{t}{{\\alpha&H00&}}")
                    elif j == i:
                        seg.append(f"{{\\1c{bgr(a.active)}}}{t}{{\\1c{bgr(a.color)}}}")
                    else:
                        seg.append(t)
                p = pop if (i == 0 or a.mode == "pop") else ""
                lines.append(f"Dialogue: 0,{ts(s)},{ts(e)},Cap,,0,0,0,,{{{pos}{p}}}{' '.join(seg)}")
    Path(a.out).write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"-> {a.out}  ({len(lines)} events)")


if __name__ == "__main__":
    main()
