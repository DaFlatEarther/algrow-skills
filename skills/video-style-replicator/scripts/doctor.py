#!/usr/bin/env python3
"""Check that everything the skill needs is installed. Prints OK / MISSING lines."""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import computer  # noqa: E402  (the lists of what is needed; `onboard.py` says the same in plain words)
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    frontdoor.start("doctor.py")
import importlib
import os
import shutil
import sys

ok = True


def line(status, name, hint=""):
    global ok
    if status != "OK" and status != "OPTIONAL":
        ok = False
    print(f"{status:9} {name}" + (f"  -> {hint}" if hint else ""))


line("OK" if sys.version_info >= (3, 10) else "MISSING", f"python {sys.version.split()[0]}", "need 3.10+")
for exe, hint in computer.PROGRAMS:
    line("OK" if shutil.which(exe) else ("OPTIONAL" if exe == "yt-dlp" else "MISSING"), exe, hint)

for mod, pkg, required in computer.PACKAGES:
    try:
        importlib.import_module(mod)
        line("OK", pkg)
    except ImportError:
        line("MISSING" if required else "OPTIONAL", pkg, f"{computer.python()} -m pip install {pkg}"
             + ("" if required else "  (fallback / feature off without it)"))

import ears  # noqa: E402
line("OK" if ears.there() else "OPTIONAL", "the listening models (hear.py)", "" if ears.there() else f"{computer.python()} scripts/hear.py install  (964 MB once; without them a sound is only measured)")

if shutil.which("nvidia-smi") and "torch" in sys.modules:   # the words, the picture search and the cut-outs run on the card with it
    if not sys.modules["torch"].cuda.is_available():
        line("OPTIONAL", "torch for the NVIDIA card", "this torch uses the processor only; the build for the card (pytorch.org, 2 to 3 GB) makes "
             "picture search and cut-outs several times faster")

try:   # OCR: rapidocr-onnxruntime (Python <= 3.12) or rapidocr + onnxruntime (3.13+), same engine
    importlib.import_module("rapidocr_onnxruntime")
    line("OK", "rapidocr-onnxruntime")
except ImportError:
    try:
        importlib.import_module("rapidocr")
        importlib.import_module("onnxruntime")
        line("OK", "rapidocr + onnxruntime")
    except ImportError:
        line("OPTIONAL", "rapidocr", "pip install rapidocr-onnxruntime  (Python 3.13+: pip install rapidocr onnxruntime)"
             "  (fallback / feature off without it)")


# route B (HyperFrames) renders, the browser audits (qa_gate audit, finish_audit) and the stills need node + the
# HyperFrames CLI + a Chrome on the RENDER HOST. Checked here for information only: a machine that only prepares the
# build (sourcing, hf_build) does not need them, so a missing one never makes this NOT READY.
import subprocess  # noqa: E402
print("\nrender host (needed where the film is rendered, not to prepare the build):")
node = shutil.which("node")
if node:
    try:
        v = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        v = "?"
    major = int(v.lstrip("v").split(".")[0]) if v[1:2].isdigit() else 0
    print(f"{'OK' if major >= 22 else 'OLD':9} node {v}" + ("" if major >= 22 else "  -> HyperFrames needs node 22+"))
else:
    print("ABSENT    node  -> needed on the render host (node 22+)")
hf = shutil.which("hyperframes")
print(f"{'OK' if hf else 'ABSENT':9} hyperframes CLI" + ("" if hf else "  -> npm i -g hyperframes on the render host "
      "(or npx hyperframes ...); hf_build.py only writes the project, it never needs it"))
chrome = next((p for p in [shutil.which("chrome"), shutil.which("google-chrome"), shutil.which("chromium"),
               "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe")] if p and os.path.exists(p)), None)
print(f"{'OK' if chrome else 'ABSENT':9} chrome" + ("" if chrome else "  -> the render host's HyperFrames downloads its own; "
      "qa_gate audit / finish_audit run there"))

print(("\nREADY" + ("" if node and major >= 22 else " to measure and to collect material. NOT ready to build and render: Node.js 22 or later is missing. Install it before a kit or a film")) if ok else "\nNOT READY - install the MISSING items above")
sys.exit(0 if ok else 1)
