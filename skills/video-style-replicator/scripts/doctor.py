#!/usr/bin/env python3
"""Check that everything the skill needs is installed. Prints OK / MISSING lines."""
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
for exe, hint in [("ffmpeg", "install ffmpeg and put it on PATH"),
                  ("ffprobe", "comes with ffmpeg"),
                  ("yt-dlp", "optional: pip install yt-dlp  (reference links, YouTube b-roll)")]:
    line("OK" if shutil.which(exe) else ("OPTIONAL" if exe == "yt-dlp" else "MISSING"), exe, hint)

for mod, pkg, required in [("numpy", "numpy", True), ("cv2", "opencv-python", True),
                           ("PIL", "Pillow", True), ("scipy", "scipy", True),
                           ("scenedetect", "scenedetect[opencv]", True), ("requests", "requests", True),
                           ("rapidocr_onnxruntime", "rapidocr-onnxruntime", False),
                           ("yt_dlp", "yt-dlp", False), ("torch", "torch", False), ("transformers", "transformers", False),
                           ("sentencepiece", "sentencepiece", False), ("faster_whisper", "faster-whisper", False)]:
    try:
        importlib.import_module(mod)
        line("OK", pkg)
    except ImportError:
        line("MISSING" if required else "OPTIONAL", pkg, f"pip install {pkg}"
             + ("" if required else "  (fallback / feature off without it)"))


print("\nREADY" if ok else "\nNOT READY - install the MISSING items above")
sys.exit(0 if ok else 1)
