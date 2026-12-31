"""
frontdoor.py - how the entry points in scripts/ start (shared helper).

Every entry point calls start() first: it applies the shared CPU priority (priority.py: below normal, efficiency-mode
throttling off, inherited by every child) and, for a front door with sub-commands, runs the helper module of
scripts/lib that the first argument names, exactly as `python lib/<module>.py ARGS` would (same argv, same exit code).

    analyze.py   VIDEO --out DIR | <sub> ...   analysis of a reference (step 1)
    source.py    <sub> ...                     sourcing (step 3)
    compare.py   REF DRAFT | <sub> ...         style match (steps 1, 5)
    reframe.py   <sub> ...                     framing of portrait / boxed / screen clips and pushes (steps 3, 4)
    render_edl.py EDL | captions ...           route A assembly + caption files (step 4)
    qa_gate.py   FILM | <sub> ...              every automatic check: pre-render audit, post-render gate (step 5)
"""
import ast
import builtins
import sys
import types
from pathlib import Path

import priority

LIB = Path(__file__).resolve().parent
SCRIPTS = LIB.parent
for _p in (str(SCRIPTS), str(LIB)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# sub-command -> (module in lib/, one-line help[, arguments put before the user's])
ANALYZE = {
    "channel": ("reap_channel", "start / look / candidates / moments / missed: a channel link -> candidate pages -> the clip of every effect; the long way: picked videos, windows, analysis, devices, CHANNEL_STYLE.md "
                                "(pick / fetch / analyze / devices / style / all / local / sweep / inventory / clip)"),
    "sheets": ("reap_tools", "time contact sheets of a reference + cuts.txt", ["sheets"]),
    "seq": ("reap_tools", "4 fps strips of moments (how a device enters, holds, exits)", ["seq"]),
    "zoom": ("reap_tools", "full-size frames at given times", ["zoom"]),
    "clips": ("reap_tools", "clean preview clips of the reference (LOCAL preview only)", ["clips"]),
    "reel": ("reap_tools", "one frame a second of a rendered reel, 8 x 8", ["reel"]),
    "pair": ("reap_tools", "our frames next to the closest reference frames", ["pair"]),
    "done": ("reap_tools", "is the style pack finished and clean? (no placeholder, TODO, channel name, ref media)",
             ["done"]),
    "pack": ("style_pack", "the measured style -> a HyperFrames style pack (init / sheet / sync)"),
    "merge": ("merge_analyses", "several analysis.json -> one profile (mean and spread per metric)"),
    "events": ("events", "where things happen: cuts, pops, steps, holds; timeline.png and strips"),
    "frames": ("frames", "dense frame strip around one moment"),
    "plate": ("clean_plate", "the background plate of a shot without what moves over it"),
    "motion": ("motion_curve", "track one element (x, y, scale, opacity) and name its easing"),
    "easing": ("easing", "fit a progress curve to named easings (GSAP, cubic-bezier, spring)"),
    "text": ("measure_text", "on-screen text: caption cards, font match, text boxes, type-on speed"),
    "character": ("character_measure", "flat 2D characters: outline, proportions, eyes, palette, shading"),
    "camera": ("camera_moves", "camera move records per shot; summary / plan / compare"),
    "path": ("camera_path", "frame-by-frame zoom / pan / roll curves of a shot"),
    "look": ("look_grade", "the look and lighting of a picture; compare"),
    "sound": ("sound_map", "sound design: SFX per minute by kind, share on cuts, music bed"),
    "soundtrack": ("sound_dna", "how the channel uses music and silence on whole videos: level, pieces, dead stops, dead air, sounds that come back -> `## Sound` of DNA.md"),
    "common": ("common_ground", "what 6 to 12 videos of the channel share in editing, sound and in what they show for their words, as spreads -> `## Common ground` of DNA.md (measure / pairs / listen / page / film)"),
    "changes": ("shot_changes", "the shared shot-change detector; compare pace by segment type"),
}
SOURCE = {
    "library": ("library", "library-first: topic searches, one lookup per video, ranged downloads, index as they land"),
    "cut": ("library_cut", "index the library, cut every footage shot locally (clean windows only), review sheets"),
    "verdicts": ("lib_verdicts", "a reviewer's letters for library candidates -> picks.json (--final fails on a gap)"),
    "real": ("real_assets", "real, subject-specific material: logos, official media, store screens, wikis, Commons"),
    "posts": ("real_posts", "real public posts and comments as cards in the channel's look"),
    "capture": ("web_capture", "real screens of the subject: YouTube thumbnails + titles, web page screenshots, PDF pages"),
    "stock": ("broll_search", "licensed stock and archive b-roll per line (Mixkit, Coverr, Commons, Openverse, ...)"),
    "vision": ("rank_pick", "vision strips for the eye check of every candidate", ["vision"]),
    "pick": ("rank_pick", "pick one clip per line with reasons, sheets and CREDITS.md", ["pick"]),
    "sheet": ("candidates_sheet", "quick contact sheet of every downloaded candidate"),
    "yt": ("yt_fast", "paced, budgeted YouTube access with no cookies (search, lookup, ranges, request log)"),
    "subject": ("subject_check", "does the clip show the subject (SigLIP); talking heads, games, slides"),
    "clean": ("clean_check", "burnt-in logos, captions, slides, animation, dark / blurry / low-res"),
    "window": ("clean_window", "one continuous take per window: scan / find / check"),
    "lead-in": ("lead_in", "a library video's body and the flat-opening check of a clip's first 0.6 s"),
    "models": ("objaverse_index", "free Creative Commons 3D models (Objaverse): build / search / get"),
}
COMPARE = {
    "diff": ("match_diff", "score a rebuilt moment against the reference (timing, ink F1, SSIM, colour)"),
    "device": ("device_clip", "a short device clip from a HyperFrames project, side by side with the reference"),
    "stats": ("style_stats", "style distributions of two sets of frames or videos"),
}
REFRAME = {
    "clips": ("reframe_check", "the subject of a clip (first / middle / last frame); --push: where a push ends",
              ["clips"]),
    "plan": ("reframe_check", "every footage shot's push ends on its subject (exit 1 otherwise)", ["plan"]),
    "render": ("reframe_check", "subject off the middle 60 % on a rendered film's footage shots", ["render"]),
}
RENDER_EDL = {
    "captions": ("captions", "burnt-in caption file (.ass) in the reference's style, from word timings"),
}
QA = {
    "audit": ("finish_audit", "pre-render code audit of a HyperFrames project in headless Chrome (step 7)"),
    "review": ("review_sheets", "dense review sheets for a fresh vision reviewer (from an audit, or --video)"),
    "relevance": ("relevance_sheets", "every footage shot as built next to its words; source_mix.json (step 7)"),
    "doctor": ("render_doctor", "the cause of every black / frozen hit in qa_gate.json and the parts to re-render"),
    "render-scan": ("render_scan", "one-frame flashes, GPU-filter shapes, the project source check, long freezes"),
    "loop-scan": ("loop_scan", "loops / repeats and short freezes inside a shot"),
    "frame-scan": ("frame_scan", "standard-library frame scan (bare render hosts): flashes, slabs, freezes, grade "
                                 "pops, micro-shots, edge bands"),
    "motion-scan": ("motion_scan", "smoothness of our moves per shot (judder, steps, frozen end)"),
    "halo-scan": ("halo_scan", "coloured glow or key fringe round an insert on its entrance frames"),
    "cut-strips": ("cut_strips", "sheets of frames -2..+3 around every cut"),
}


def _usage(door, subs, default):
    w = max(len(k) for k in subs)
    lines = [f"{door} sub-commands (each takes -h):"]
    lines += [f"  {door} {k:<{w}}  {v[1]}" for k, v in subs.items()]
    if default:
        lines.append(f"  {door} {default}")
    return "\n".join(lines)


def run_module(path, argv):
    """run a helper module as __main__ with this argv (like `python path args`, but the usage line names the door)"""
    src = path.read_text(encoding="utf-8")
    if argv[1:] in (["-h"], ["--help"]) and "argparse" not in src:      # a module that reads sys.argv by hand
        print(ast.get_docstring(ast.parse(src)) or f"{argv[0]}: no usage text")
        sys.exit(0)
    sys.argv = list(argv)
    main = types.ModuleType("__main__")
    main.__file__ = str(path)
    main.__builtins__ = builtins
    sys.modules["__main__"] = main
    exec(compile(src, str(path), "exec"), main.__dict__)


def start(door, subs=None, default=None):
    """priority for this process and its children; then run a sub-command's module, or return to the door's main"""
    priority.apply()
    if not subs:
        return
    a = sys.argv[1:]
    if a and a[0] in subs:
        mod, _help, *pre = subs[a[0]]
        prog = door if pre and pre[0] == [a[0]] else f"{door} {a[0]}"     # its own sub-parser adds the name
        run_module(LIB / f"{mod}.py", [prog, *(pre[0] if pre else []), *a[1:]])
        sys.exit(0)
    if not a or a[0] in ("-h", "--help"):
        print(_usage(door, subs, default))
        if default is None:
            sys.exit(0 if a else 2)
        print()
        if not a:
            return
