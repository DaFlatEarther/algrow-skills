#!/usr/bin/env python3
"""kit_py.py - run a python file of a kit, wherever the kit lies: python kit_py.py style/pack/devices/demo_d46.py [what the file takes]
A kit that was copied or moved looks for the skill at its old place. This puts the skill, its lib and the folder of the file on the path first."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    if len(sys.argv) < 2 or not Path(sys.argv[1]).is_file():
        sys.exit(__doc__ if len(sys.argv) < 2 else f"no file {sys.argv[1]}")
    S = Path(__file__).resolve().parent
    sys.path[:0] = [str(S), str(S / "lib"), str(Path(sys.argv[1]).resolve().parent)]
    sys.argv = sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")
