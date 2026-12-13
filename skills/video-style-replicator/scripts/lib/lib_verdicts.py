"""Eye-check verdicts for the library candidates -> broll_lib/picks.json (the format pick_footage.py reads).
usage: python source.py verdicts VERDICTS.json [--dir broll_lib2 --merge]
verdicts file: {"k0s03": "AB", "k1s18": "", ...}  letters = candidates kept, in order of preference (first = pick);
"" = none fits (the line falls back to a sample clip or a graphic). --dir: the candidates' folder (a later round);
--merge: add to the existing picks.json instead of replacing it (automatic with --dir; --replace starts over). --final: the last round; any line left without a
true visual makes the run FAIL with the list (never shipped silently)."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sources  # noqa: E402  (the original video of a clip)

import os
FULL = Path(os.environ.get("LIBCUT_ROOT", ".")).resolve()
d = sys.argv[sys.argv.index("--dir") + 1] if "--dir" in sys.argv else "broll_lib"
man = json.loads((FULL / d / "manifest.json").read_text(encoding="utf-8"))
V = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
pp = FULL / "broll_lib" / "picks.json"
# a later round (--dir broll_lib2) always ADDS to broll_lib/picks.json: without --merge it used to replace the file,
# silently dropping every earlier round's picks (real-test 2026-12-13: 17 picked lines lost). --replace starts over.
merge = ("--merge" in sys.argv or d != "broll_lib") and "--replace" not in sys.argv
picks = json.loads(pp.read_text(encoding="utf-8")) if merge and pp.exists() else {}
if merge and picks:
    print(f"adding to {pp} ({len(picks)} lines already picked)")
none = []
for sid, letters in V.items():
    c = man.get(sid, {}).get("candidates", [])
    keep = [dict(c["ABCD".index(ch)]) for ch in letters if "ABCD".index(ch) < len(c)]
    if d != "broll_lib":
        for k in keep:
            k["file"] = f"../{d}/{k['file']}"
    sources.tag(keep)                                       # the original video (the builder's repeat rule)
    if keep:
        picks[sid] = {"pick": keep[0], "fallback": keep[1:], "why": f"eye check of the {d} sheet"}
    elif sid not in picks:
        none.append(sid)
pp.write_text(json.dumps(picks, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"{len(picks)} lines picked in all, {len(none)} with none: {none}")
if none and "--final" in sys.argv:
    # hard rule: every footage line needs a true visual; a key word on blur is never a gap filler
    sys.exit(f"FAILED: {len(none)} lines have no true visual after all sources: {none} - search the stock libraries "
             "(Mixkit / Coverr), Commons / Archive / NASA, or give them a graphic device that shows the idea")
