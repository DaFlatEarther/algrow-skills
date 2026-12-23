"""Observable failure checks for pack jobs. Visual judgement still belongs to the reviewer."""
import re
import subprocess


def scaffold(name, html):
    # Repeated empty gradient thumbnails with skeleton text. A gradient alone is legitimate.
    tiles = re.findall(r'<div\b[^>]*linear-gradient\([^>]+>\s*</div>', html, re.I)
    empty = re.findall(r'<div\b[^>]*class=["\x27]([^"\x27]+)["\x27]\s*>\s*</div>', html, re.I)
    if len(tiles) >= 4 and len(empty) >= len(tiles) and not re.search(
            r'<(?:img|video|canvas|svg:image)\b|url\(|backgroundImage|drawImage', html, re.I):
        return [f"{name}: repeated empty gradient tiles and blank rows. Populate the grid with real thumbnails and labels"]
    return []


def audio(path):
    try:
        result = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0",
                                 "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True, timeout=30)
        return result.returncode == 0 and "audio" in result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False

