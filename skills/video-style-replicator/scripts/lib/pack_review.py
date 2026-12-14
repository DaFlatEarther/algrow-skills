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


def rounds(text, ids, seconds):
    parts = re.split(r"(?im)^##[ \t]+Round[ \t]+(\d+)\b[^\n]*", text)
    numbers = [int(n) for n in parts[1::2]]
    if len(numbers) < 2 or numbers != list(range(1, len(numbers) + 1)):
        return ["COMPARE.md needs consecutive rounds starting at 1, at least two"]
    errors = []
    for n, body in zip(numbers, parts[2::2]):
        for name in ids:
            rows = re.findall(r"(?im)^[ \t]*[-*]?[ \t]*" + re.escape(name) + r"[ \t]*:[ \t]*(.*)$", body)
            label = f"COMPARE.md round {n} {name}"
            if len(rows) != 1 or not re.match(r"^(match|close|different)\b", rows[0], re.I):
                errors.append(label + ": give one explicit verdict")
                continue
            if n != numbers[-1]:
                continue
            fields = [v.strip() for v in rows[0].split("|")]
            if fields[0].lower().startswith("different"):
                errors.append(label + ": unresolved difference, rebuild and review again")
            elif len(fields) != 5 or fields[0].lower() not in ("match", "close") or not all(fields):
                errors.append(label + ": use verdict | seconds | scene content | motion comparison | remaining difference")
            elif not re.fullmatch(r"\d+(?:\.\d+)?", fields[1]) or not seconds or float(fields[1]) >= seconds:
                errors.append(label + ": timestamp outside the proof video")
            elif fields[0].lower() == "close" and fields[4].lower() in ("none", "-", "n/a"):
                errors.append(label + ": describe the minor difference")
    return errors
