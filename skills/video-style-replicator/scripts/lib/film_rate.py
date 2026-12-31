"""film_rate.py - how many pictures a second this film was planned at. The records of the scenes (build/shots/*.json: start_f, end_f) count in those pictures: at 60 a second a scene that is
read with 30 seems to last twice as long, and every sheet shows its second half black."""
import json
from pathlib import Path


def of(project, usual=30.0):
    """project: the folder with compositions/ and build/shots/. The plan beside it says it first (shots/film.py counts with that number), then what was booked"""
    p = Path(project)
    for f in (p.parent / "build" / "timeline.json", p / "timeline.json", p / "shots.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if isinstance(d, dict) and float(d.get("fps") or 0) > 0:
                return float(d["fps"])
        except (OSError, ValueError, TypeError):
            pass
    return usual
