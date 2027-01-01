"""new_cuts.py - a clip that was cut again behind its old name reaches the film. A kit's asset() brings a clip of FILM/clips/ into the project's assets once and never looks at it again, and
each kit carries its own copy of that function, so this is done for every film, whatever kit it has: by `film.py go` before the scenes, and by `run.py look`."""
import filecmp
import os
import shutil
from pathlib import Path

RAW = {"raw"}                                                     # whole downloads: never a clip of the film


def bring(film, project):
    """copies every clip of film/clips/ that is newer than the one of its name in the project's assets, and another one. -> their names"""
    A, newest = Path(project) / "assets", {}
    for f in (Path(film) / "clips").rglob("*"):
        if f.is_file() and (A / f.name).is_file() and not (A / f.name).is_symlink() and not RAW & set(f.relative_to(film).parts) and f.stat().st_mtime > newest.get(f.name, (0, None))[0]:
            newest[f.name] = f.stat().st_mtime, f
    out = []
    for name, (t, f) in sorted(newest.items()):
        here = A / name
        if t > here.stat().st_mtime + 1 and not filecmp.cmp(f, here, shallow=False):
            tmp = here.with_name(f".{os.getpid()}.{name}")
            shutil.copy2(f, tmp)
            tmp.replace(here)
            out.append(name)
    return out


def told(names):
    return f"CUT AGAIN, the new clip is in the film now: {', '.join(names)}" if names else ""
