"""Build an editable, standalone dark article shot from cleared, story-specific inputs."""
import argparse
import html
import json
from pathlib import Path
import shutil
from string import Template

from PIL import Image, ImageFont


def build(spec, out):
    data = json.loads(spec.read_text(encoding="utf-8-sig"))
    values = {}
    for key in ("publisher", "date", "headline", "emphasis", "subtitle", "excerpt"):
        val = data.get(key)
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"missing article field: {key}")
        values[key] = html.escape(val.strip())
    seconds = float(data["duration"])
    if not 1.2 <= seconds <= 8:
        raise ValueError("use a 1.2 to 8 second article shot or adapt the timing first")
    values["duration"] = seconds
    inputs = {}
    for key, allowed in (("photo",(".jpg",".jpeg",".png",".webp")), ("grain",(".png",".jpg")),
                         ("font",(".ttf",".otf")), ("gsap",(".js",))):
        path = (spec.parent / data[key]).resolve()
        if not path.is_file() or path.suffix.lower() not in allowed:
            raise ValueError(f"{key}: supply a local file ({allowed})")
        if key in ("photo","grain"):
            with Image.open(path) as im:
                im.verify()
        values[key] = "gsap.min.js" if key == "gsap" else key + path.suffix.lower()
        inputs[key] = path

    def fits(size):
        font = ImageFont.truetype(str(inputs["font"]),size)
        return max(font.getlength(data[k]) for k in ("headline","emphasis")) <= 1020

    values["size"] = next((s for s in range(98,73,-2) if fits(s)),None)
    if not values["size"]:
        raise ValueError("shorten the headline or emphasis, keep each on one line")
    template = Path(__file__).resolve().parents[2] / "assets/document-scroll.html.in"
    page = Template(template.read_text(encoding="utf8")).substitute(values)
    assets = out / "assets"
    assets.mkdir(parents=True,exist_ok=True)
    for k, path in inputs.items():
        dest = assets / values[k]
        if dest.resolve() != path:
            shutil.copyfile(path,dest)
    (out/"index.html").write_text(page,encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    build(args.spec,args.out)
