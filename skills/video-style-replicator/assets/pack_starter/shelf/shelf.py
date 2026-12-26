"""shelf.py - the ready effects: `from shelf import *` in a device file of the pack. Which one: README.md of the shelf, or `python shelf.py` (table), `python shelf.py counter` (one effect with all its look names).
The channel's measured values go into kit.json "shelf": {"counter": {"size": 300}}; see sh_base.py. All effects: name(book, sid, a, b, CONTENT, ref=(clip, second), look_=dict(...), **meta)"""
import inspect
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import footage, page_marked, person_front, picture_card, words_typed  # noqa: E402,F401
from sh_base import *  # noqa: E402,F401,F403
from sh_numbers import bars, change, counter, line_chart, map_push, timeline  # noqa: E402,F401
from sh_pages import page_scroll, post_card, post_wall  # noqa: E402,F401
from sh_people import clip_framed, phone_screen, photo_cards, split_screen, two_people, wall  # noqa: E402,F401
from sh_words import chapter_card, list_fill, name_tag, quote_face, sentence, title_over  # noqa: E402,F401

EFFECTS = [sentence, title_over, chapter_card, name_tag, quote_face, list_fill, page_scroll, post_card, post_wall, two_people, photo_cards, split_screen, clip_framed, phone_screen, wall, counter, bars, line_chart, timeline, map_push, change]


def told(f):
    """(what it is, content arguments, look names with their defaults)"""
    doc = " ".join(inspect.getdoc(f).split())
    args = [str(v).split(":")[0] for k, v in inspect.signature(f).parameters.items() if k not in ("book", "sid", "a", "b", "ref", "device", "look_", "meta")]
    src = inspect.getsource(f)
    m = re.search(r"look\(\"\w+\", look_, (.*?)\)\n    \w", src, re.S)
    names = re.sub(r"\s+", " ", m[1]) if m else ""
    return doc, args, names


if __name__ == "__main__":
    pick = [f for f in EFFECTS if f.__name__ in sys.argv[1:]] or EFFECTS
    if "--table" in sys.argv or len(sys.argv) == 1:
        print("| Effect | What it is | Content |\n|---|---|---|")
    for f in pick:
        doc, args, names = told(f)
        if "--table" in sys.argv or len(sys.argv) == 1:
            print(f"| `{f.__name__}` | {doc.split(' When: ')[0]} | `{', '.join(args)}` |")
        else:
            print(f"{f.__name__}({', '.join(args)})\n  {doc}\n  look: {names}\n")
