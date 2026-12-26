"""ffgate_build.py - make scripts/bin/ffmpeg.exe and ffprobe.exe again from scripts/bin/ffgate.rs (Windows, needs rustc, no packages).

    python scripts/lib/ffgate_build.py

Without the two programs nothing breaks: `ffmpeg` is then simply the installed one. A gate that is at work cannot be written over by Windows,
it is moved to the temp folder first."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BIN = Path(__file__).resolve().parents[1] / "bin"


def main():
    if os.name != "nt" or not shutil.which("rustc"):
        raise SystemExit("ffgate_build: needs Windows and rustc")
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / "gate.exe"
        subprocess.run(["rustc", "--edition", "2021", "-C", "opt-level=z", "-C", "panic=abort", "-C", "strip=symbols", "-C", "lto", "-C", "codegen-units=1",
                        "-C", "target-feature=+crt-static", "-o", str(exe), str(BIN / "ffgate.rs")], check=True, creationflags=0x08000000)
        aside = Path(tempfile.gettempdir())                  # a program that runs can be moved, not written over
        for name in ("ffmpeg.exe", "ffprobe.exe"):
            to = BIN / name
            if to.exists():
                shutil.move(to, aside / f"{name}.old{os.getpid()}")
            shutil.copyfile(exe, to)
    print(f"built {BIN / 'ffmpeg.exe'} and ffprobe.exe ({(BIN / 'ffmpeg.exe').stat().st_size // 1024} KB each)")


if __name__ == "__main__":
    sys.exit(main())
