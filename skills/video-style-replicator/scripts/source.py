#!/usr/bin/env python3
"""
source.py - the sourcing front door (steps/3-source.md): library-first footage, real material, stock, checks, the pick.

    python source.py clips    find PLAN.json --out clips                 precise clips for every footage shot, sheets part by part (also: check, take)
    python source.py library  TOPICS.json --out work/<slug>/library      topic searches -> whole videos, indexed as they land
    python source.py cut      [--index]                                 cut every footage shot from the library (clean windows)
    python source.py verdicts VERDICTS.json [--final]                   a reviewer's letters -> picks.json
    python source.py real     PLAN.json --out work/<slug>/broll --no-yt logos, official media, store screens, wikis, Commons
    python source.py posts    PLAN.json --out work/<slug>/broll --style card_style.json
    python source.py stock    PLAN.json --out work/<slug>/broll --providers mixkit,coverr,commons,openverse,nasa,archive
    python source.py vision   BROLL_DIR --plan PLAN.json               strips to LOOK at, then write _vision/verdicts.json
    python source.py pick     BROLL_DIR --plan PLAN.json --sheets DIR --credits CREDITS.md
    python source.py filler   FILM_DIR                                 generic stock people where the line names something, from the records
    python source.py cutout   PHOTO.jpg ... --out DIR                    an object or a person out of its photo; falls back to a small model
    python source.py place    --back CLIP.mp4@2.6 --desk WOOD.jpg --out PLATE.jpg    the channel's place as one plate, from the subject's own footage
    python source.py sheet | yt | subject | clean | window | lead-in | models ...   (each takes -h)

Every sub-command runs one module of scripts/lib with the same arguments, at the shared CPU priority (below normal,
efficiency-mode throttling off). Method and rules: references/broll-sourcing.md and references/real-assets.md.
"""
import importlib
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)

frontdoor.SOURCE.update(clips=("shot_clips", "precise clips per footage shot of the plan: searches, downloads together, clean takes, one sheet per part"),
                        filler=("../filler_check", "anonymous stock people or empty rooms under a line that names something"),
                        cutout=("cutout", "cut-outs: one model after another when memory runs out, never fetched twice, with a sheet"),
                        place=("place_plate", "the channel's recurring place: subject footage at night, a real desk, a monitor"))


class Later(types.ModuleType):
    """a module that is loaded at its first use: the web library needs a third of a second, several on a busy PC, and most calls never touch it"""

    def __getattr__(self, name):
        if sys.modules.get(self.__name__) is self:
            del sys.modules[self.__name__]
        return getattr(importlib.import_module(self.__name__), name)


if __name__ == "__main__":
    sys.modules.setdefault("requests", Later("requests"))
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
    frontdoor.start("source.py", frontdoor.SOURCE)
    sys.exit(f"source.py: unknown sub-command {sys.argv[1]!r} (python source.py -h)")
