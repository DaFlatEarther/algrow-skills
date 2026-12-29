"""engines.py - the tools that make a picture in code, and which one a job uses. A tool is a TECHNIQUE (how a line, a body, a light is made), never a style: the look
is written from the measurements of the reference into the job's own folder (references/code-made-channels.md).

Who says which one, the first that is there:
    1. the user's word     style/mode.json: `run.py mode drawn --engine cel --said "..."` (older kits: `--sets 3d`)
    2. DNA.md, ## Materials `- engine: cel` (older kits: `- 3d: 90 %` beside `- drawn: 95 %`)
    3. nobody              toon, as it always was
All tools know the words still, strip, render, check. `own` = a small tool written for this one channel: style/toon/make.py with the same words."""
import re
from pathlib import Path

SETS3D = 40                                                 # % of the time in places built in 3D that makes a drawn channel "drawn people in 3D sets"
# script; what it makes; how you see that the reference is made like this; the page; the calls; words = how its film folder works:
#   clock "film.js" (one canvas, seconds in shots/00_times.js) or "times.json"; pal = the colours stand in look.json; sweep = it has its own `check`; shots = one file per shot
E = {
    "toon": dict(script="toon.py", name="flat drawing on a canvas", sees="people and places are flat, lines on flat colour, one plane behind the other",
                 page="references/drawn-animation.md, 6", calls="assets/toon/CALLS.md", assets="toon", clock="film.js", pal=True, sweep=True, shots=False),
    "toon3d": dict(script="toon3d.py", name="drawn people in places built in 3D", sees="flat people with a line, nothing moves round them; behind them a floor in perspective, a sun, soft shadows, blur",
                   page="references/drawn-animation.md, 9", calls="assets/toon3d/CALLS.md", assets="toon3d", clock="times.json", pal=False, sweep=True, shots=False),
    "cel": dict(script="cel.py", name="3D with one hard shadow and an ink line", sees="round people with a line, ONE hard edge between light and shadow, the camera goes round them",
                page="references/cel-animation.md", calls="assets/cel/CALLS.md", assets="cel", clock="times.json", pal=False, sweep=True, shots=True),
    "blox": dict(script="blox.py", name="3D with real light", sees="bodies without lines, soft shadows, light that bounces, shine, haze: block people, toys, clay, puppets, simple figures",
                 page="references/block-animation.md", calls="assets/blox/CALLS.md", assets="blox", clock="times.json", pal=False, sweep=True, shots=True),
    "explainer": dict(script="scene3d.py", name="3D things cut open and taken apart", sees="machines and objects, no actors: cuts, layers that part, gears that turn, name tags",
                      page="references/3d.md, first section", calls="references/3d.md, first section", assets="threejs/explainer", clock="own", pal=False, sweep=False, shots=False),
    "own": dict(script="make.py", name="a small tool written for this channel", sees="none of the others can make such a picture: paper on a table, sand, thread, pixels, chalk",
                page="references/code-made-channels.md, 4", calls="style/toon/make.py", assets="own", clock="times.json", pal=False, sweep=False, shots=False),
}
OWN = ("make.py", "picture.js", "picture.py")              # the files of a tool of the kit's own
OLD = {"3d": "toon3d", "drawn": "toon"}                     # the words of `--sets`
SKILL = Path(__file__).resolve().parents[2]


def of(word, dna):
    """word: style/mode.json, dna: the part `## Materials` of DNA.md -> a name of E"""
    if word.get("engine") in E:
        return word["engine"]
    if word.get("sets") in OLD:
        return OLD[word["sets"]]
    m = re.search(r"(?mi)^\s*[-*]\s*engine\s*:\s*`?([a-z0-9]+)", dna)
    if m and m[1].lower() in E:
        return m[1].lower()
    m = re.search(r"(?mi)^\s*[-*]\s*3d\s*:\s*(\d+(?:\.\d+)?)(?:\s*(?:-|to)\s*(\d+(?:\.\d+)?))?", dna)
    return "toon3d" if m and (float(m[1]) + float(m[2] or m[1])) / 2 >= SETS3D else "toon"


def unknown(dna):
    """`- engine: xyz` that no tool answers to -> "xyz" """
    m = re.search(r"(?mi)^\s*[-*]\s*engine\s*:\s*`?([\w-]+)", dna)
    return m[1] if m and m[1].lower() not in E else ""


def script(name, style=None):
    """the file that films. `own` lies in the kit"""
    return Path(style) / "toon" / "make.py" if name == "own" and style else SKILL / "scripts" / E[name]["script"]


def assets(name):
    return SKILL / "assets" / E[name]["assets"] if E[name]["assets"] else None


def table():
    return "\n".join(f"  {k:<10}{v['name']}. The reference shows: {v['sees']}. {v['page']}" for k, v in E.items())
