"""sh_map.py - real outlines for a dark drawn map: countries and large lakes (Natural Earth, public domain, file outlines.dat of the skill), no picture, no request, no new package.
    to = mercator(2, 47, 40)                          px from (lon 2, lat 47), 40 px a degree      to = albers(-96, 38, 30) for a wide country (USA, Russia, Canada)
    L = lands(dict(hero=["FRA"], land=None), to)      {"hero": SVG path, "land": SVG path of all others, "lakes": SVG path}
    land(L["land"], fill="#1c1c20", edge="#4d4d50")   -> <svg>, its zero is the point (lon, lat) of `to`: put it into a div at the middle of the frame
For a film drawn in code (any engine): python sh_map.py mercator,-10,60,40 hero=ISL,GBR land= --js sets/coast.js      TOON.map.coast = {hero, land, lakes}: SVG paths for K.shape
Coarse on purpose (a line may be .05 degree beside the real one): up to about 60 px a degree. Closer than that, or for streets, take a real map picture and map_push()."""
import functools
import json
import math
import sys
import zlib
from pathlib import Path


@functools.lru_cache(None)
def _data():
    here = Path(__file__).resolve().parent
    f = next((p for p in (here / "outlines.dat", *(Path(s).parent / "assets/pack_starter/shelf/outlines.dat" for s in sys.path if s.replace("\\", "/").rstrip("/").endswith("scripts"))) if p.is_file()), None)
    if not f:
        sys.exit("outlines.dat: not beside sh_map.py and not in the skill (assets/pack_starter/shelf)")
    d = json.loads(zlib.decompress(f.read_bytes()))

    def real(rings):
        out = []
        for r in rings:
            x = y = 0
            out.append(R := [])
            for dx, dy in zip(r[::2], r[1::2]):
                x, y = x + dx, y + dy
                R.append((x / d["unit"], y / d["unit"]))
        return out
    return [(n, a3, c, real(r)) for n, a3, c, r in d["countries"]], [(n, real(r)) for n, r in d["lakes"]]


def mercator(lon0, lat0, k):
    """lon, lat -> px from (lon0, lat0); k = px a degree of longitude"""
    y = lambda la: math.degrees(math.log(math.tan(math.pi / 4 + math.radians(max(-84, min(84, la))) / 2)))
    return lambda lo, la: ((lo - lon0) * k, (y(lat0) - y(la)) * k)


def albers(lon0, lat0, k, p1=None, p2=None):
    """the usual shape of a wide country (equal areas), px from (lon0, lat0); k = px a degree at the middle; p1, p2 = its two true parallels"""
    r = math.radians
    p1, p2 = lat0 - 8 if p1 is None else p1, lat0 + 8 if p2 is None else p2
    n = (math.sin(r(p1)) + math.sin(r(p2))) / 2
    c = math.cos(r(p1)) ** 2 + 2 * n * math.sin(r(p1))
    rho = lambda la: math.sqrt(max(0, c - 2 * n * math.sin(r(la)))) / n
    K = math.degrees(1) * k
    turn = lambda lo: (lo - lon0 + 180) % 360 - 180
    return lambda lo, la: (K * rho(la) * math.sin(n * r(turn(lo))), K * (rho(la) * math.cos(n * r(turn(lo))) - rho(lat0)))


def lands(want, to, room=(2600, 1700), least=40):
    """{key: SVG path} of real countries, "lakes" too. want = {key: ["FRA", "Germany", ...] or a continent ["Europe"], None = all others}; to = mercator() or albers();
    room = px left and right, above and below of the middle that are drawn (what lies outside is left out), least = px2 of the smallest island"""
    C, K = _data()
    known = {x for n, a3, c, _ in C for x in (n, a3, c)}
    named = {x for v in want.values() if v for x in v}
    if named - known:
        sys.exit(f"lands(): {', '.join(sorted(named - known))}: unknown. Write the code of three letters or the name on the map, for example {', '.join(a for _, a, *_ in C[:12])}")

    def path(rings):
        d = ""
        for r in rings:
            P = [to(*q) for q in r]
            x, y = [p[0] for p in P], [p[1] for p in P]
            if min(x) > room[0] or max(x) < -room[0] or min(y) > room[1] or max(y) < -room[1] or (max(x) - min(x)) * (max(y) - min(y)) < least:
                continue
            if any(abs(b - a) > 2 * room[0] for a, b in zip(x, x[1:])):                # torn over the back of the globe
                continue
            d += "M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in P) + "Z"
        return d
    pick = lambda codes: [r for n, a3, c, R in C if ({n, a3, c} & set(codes) if codes else not {n, a3, c} & named) for r in R]
    return {**{k: path(pick(v)) for k, v in want.items()}, "lakes": path([r for _, R in K for r in R])}


def land(d, fill="none", edge="none", px=2, part="", glow=0):
    """one path of lands() as a layer; its zero is the point the projection is made round. glow = px of light round its edge"""
    p = lambda more: f'<path d="{d}" fill-rule="evenodd" stroke-linejoin="round" {more}/>'
    return (f'<svg{f" data-part={chr(34)}{part}{chr(34)}" if part else ""} width="10" height="10" style="position:absolute;left:0;top:0;overflow:visible">'
            + (p(f'fill="none" stroke="{edge}" stroke-width="{3 * px}" style="filter:blur({glow}px);opacity:.8"') if glow else "") + p(f'fill="{fill}" stroke="{edge}" stroke-width="{px}"') + "</svg>")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="real outlines of countries as SVG paths in a file that a drawn film can load")
    ap.add_argument("to", help="mercator,LON,LAT,PX_A_DEGREE or albers,LON,LAT,PX_A_DEGREE: the point in the middle")
    ap.add_argument("want", nargs="+", help="NAME=ISL,GBR (codes or names; a continent too), NAME= for all others")
    ap.add_argument("--js", required=True)
    a = ap.parse_args()
    kind, *q = a.to.split(",")
    got = lands({k: v.split(",") if v else None for k, v in (w.split("=", 1) for w in a.want)}, {"mercator": mercator, "albers": albers}[kind](*map(float, q)))
    Path(a.js).write_text(f"// Natural Earth, public domain; {a.to}\n(TOON.map = TOON.map || {{}})[{json.dumps(Path(a.js).stem)}] = {json.dumps(got)};\n", encoding="utf-8")
    print(f"{a.js}: " + ", ".join(f"{k} {len(v) // 1000} kB" for k, v in got.items()))
