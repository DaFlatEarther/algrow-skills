#!/usr/bin/env python3
"""Dark weather / explainer maps from Natural Earth (public domain, no credit needed): dark land, darker water, white
province / state lines, optional soft coloured "weather" glows. Lambert conformal projection centred on the map, so
north is up in the middle. Writes sources/img/map_<name>.png (3840x2160) and adds the label positions (fractions of
the frame, ready for overlay "label" x / y) to sources/img/map_points.json.

  tools/sv maps <name> <lon> <lat> <span_deg> [--places "WINNIPEG:-97.14,49.90;SNAG:-140.40,62.38"]
                [--glow "-98,55,700,#5f46e6,0.47"] [--glow ...] [--lines CAN,USA]
    lon / lat = centre, span_deg = degrees of longitude across the frame at that latitude (Canada ~118, a province ~30)
    glow = lon,lat,radius_px,colour,opacity (soft ellipse, clipped to land); --lines = countries whose internal
           (admin-1) borders are drawn (white for the first, grey for the rest)
    --sat [0.55]  dark satellite underlay (NASA Blue Marble, public domain) instead of flat grey land - the look of
                  most weather channels' maps; the number = brightness (0.4 very dark - 0.8 bright)
    --outline "Yukon" [--outline "Manitoba"]  also write that province / state outline (frame fractions) into
                  map_points.json -> overlay "path" with "ref" draws it on
First run downloads ~6 MB of Natural Earth GeoJSON (+ ~1 MB Blue Marble for --sat) into ~/.local/share/channel-style-video/geo.
"""
import json, math, os, sys
import numpy as np, requests
from PIL import Image, ImageDraw, ImageFilter

PROJ = os.environ.get("PROJ") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = os.path.expanduser("~/.local/share/channel-style-video/geo")
OUT = os.path.join(PROJ, "sources", "img")
W, H, SS = 3840, 2160, 2
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_{}.geojson"
PRJ = {}


def arg(name, default=None, many=False):
    vals = [sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == name]
    return vals if many else (vals[-1] if vals else default)


def load(name):
    os.makedirs(GEO, exist_ok=True)
    f = os.path.join(GEO, f"ne_50m_{name}.geojson")
    if not os.path.exists(f):
        r = requests.get(NE.format(name), timeout=120); r.raise_for_status()
        open(f, "wb").write(r.content)
    return json.load(open(f))["features"]


def setproj(lat1, lat2, lat0, lon0):
    P1, P2 = math.radians(lat1), math.radians(lat2)
    if abs(P1 - P2) < 1e-6:
        n = math.sin(P1)
    else:
        n = math.log(math.cos(P1) / math.cos(P2)) / math.log(math.tan(math.pi / 4 + P2 / 2) / math.tan(math.pi / 4 + P1 / 2))
    F_ = math.cos(P1) * math.tan(math.pi / 4 + P1 / 2) ** n / n
    PRJ.update(n=n, F=F_, rho0=F_ / math.tan(math.pi / 4 + math.radians(lat0) / 2) ** n, lon0=math.radians(lon0))


def proj(lon, lat):
    lat = max(min(lat, 89.5), -89.5)
    rho = PRJ["F"] / math.tan(math.pi / 4 + math.radians(lat) / 2) ** PRJ["n"]
    th = PRJ["n"] * (math.radians(lon) - PRJ["lon0"])
    return rho * math.sin(th), PRJ["rho0"] - rho * math.cos(th)


def rings(geom):
    if geom["type"] == "Polygon":
        yield from geom["coordinates"]
    elif geom["type"] == "MultiPolygon":
        for poly in geom["coordinates"]:
            yield from poly


def bluemarble():
    f = os.path.join(GEO, "bluemarble_7680.jpg")
    if not os.path.exists(f):
        UA = {"User-Agent": "channel-style-video-maps/1.0"}
        r = requests.get("https://commons.wikimedia.org/w/api.php", params={"action": "query", "titles": "File:Whole world - land and oceans 12000.jpg",
                         "prop": "imageinfo", "iiprop": "url", "iiurlwidth": 7680, "format": "json"}, headers=UA, timeout=60).json()
        u = list(r["query"]["pages"].values())[0]["imageinfo"][0]["thumburl"]
        b = requests.get(u, headers=UA, timeout=300); b.raise_for_status()
        open(f, "wb").write(b.content)
    Image.MAX_IMAGE_PIXELS = None
    return np.array(Image.open(f).convert("RGB")).astype(np.float32)


def unproj(x, y):
    """inverse Lambert (numpy arrays of projected x, y) -> lon, lat in degrees"""
    n, F_, rho0, lon0 = PRJ["n"], PRJ["F"], PRJ["rho0"], PRJ["lon0"]
    rho = np.sign(n) * np.sqrt(x ** 2 + (rho0 - y) ** 2)
    th = np.arctan2(x * np.sign(n), (rho0 - y) * np.sign(n))
    lon = np.degrees(th / n + lon0)
    lat = np.degrees(2 * np.arctan((F_ / np.maximum(rho, 1e-9)) ** (1 / n)) - np.pi / 2)
    return lon, lat


def hexrgb(c):
    c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def main():
    if len(sys.argv) < 5:
        print(__doc__); sys.exit(2)
    name, lon_c, lat_c, span = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
    if lat_c <= 5:
        sys.exit("maps.py: the Lambert projection here is for the northern mid / high latitudes (lat > 5)")
    lines = (arg("--lines", "CAN,USA") or "").split(",")
    places = {}
    for item in filter(None, (arg("--places", "") or "").split(";")):
        k, v = item.split(":"); lo, la = v.split(","); places[k.strip()] = (float(lo), float(la))
    glows = []
    for g in arg("--glow", many=True):
        lo, la, rad, col, op = g.split(","); glows.append((float(lo), float(la), float(rad), hexrgb(col) + (int(float(op) * 255),)))
    countries, provs, lakes = load("admin_0_countries"), load("admin_1_states_provinces"), load("lakes")
    setproj(lat_c - 12, min(lat_c + 12, 85), lat_c, lon_c)
    x0, _ = proj(lon_c - span / 2, lat_c); x1, _ = proj(lon_c + span / 2, lat_c)
    cx, cy = proj(lon_c, lat_c); sc = (W * SS) / abs(x1 - x0)
    lo_min, lo_max = lon_c - span * 1.6, lon_c + span * 1.6

    def px(lon, lat):
        x, y = proj(lon, lat); return ((x - cx) * sc + W * SS / 2, -(y - cy) * sc + H * SS / 2)

    def polys(feats, cond=lambda f: True):
        for f in feats:
            if not cond(f):
                continue
            for r in rings(f["geometry"]):
                pts = [px(lo, la) for lo, la in r if lo_min < lo < lo_max and la > 0]
                if len(pts) > 2:
                    yield f, pts
    img = Image.new("RGB", (W * SS, H * SS), (14, 17, 22)); d = ImageDraw.Draw(img)
    land = Image.new("L", (W * SS, H * SS), 0); ld = ImageDraw.Draw(land)
    for _, pts in polys(countries):
        d.polygon(pts, fill=(46, 50, 57)); ld.polygon(pts, fill=255)
    for _, pts in polys(lakes):
        d.polygon(pts, fill=(14, 17, 22))
    sat = arg("--sat") if "--sat" in sys.argv else None
    if "--sat" in sys.argv:
        try:
            gain = float(sat) if sat and not sat.startswith("--") else 0.55
        except ValueError:
            gain = 0.55
        bm = bluemarble(); BH, BW = bm.shape[:2]
        yy, xx = np.mgrid[0:H * SS:SS, 0:W * SS:SS].astype(np.float64)       # sample on the output grid, then upsample
        lon, lat = unproj((xx - W * SS / 2) / sc + cx, -(yy - H * SS / 2) / sc + cy)
        col = ((lon + 180) % 360) / 360 * (BW - 1); row = np.clip((90 - lat) / 180 * (BH - 1), 0, BH - 1)
        c0, r0 = np.floor(col).astype(int), np.floor(row).astype(int); c1, r1 = np.minimum(c0 + 1, BW - 1), np.minimum(r0 + 1, BH - 1)
        fc, fr = (col - c0)[..., None], (row - r0)[..., None]
        rgb = (bm[r0, c0] * (1 - fc) * (1 - fr) + bm[r0, c1] * fc * (1 - fr) + bm[r1, c0] * (1 - fc) * fr + bm[r1, c1] * fc * fr)
        grey = rgb.mean(axis=2, keepdims=True)
        rgb = (grey * 0.6 + rgb * 0.4) * gain
        rgb = np.where(rgb > 70, 70 + (rgb - 70) * 0.35, rgb) + np.array([4, 6, 10])   # tame snow / cloud highlights, slightly cool
        mag = (W / max(span, 1)) / (BW / 360)                                           # output px per source px
        satimg = Image.fromarray(rgb.clip(0, 255).astype(np.uint8)).resize((W * SS, H * SS), Image.BICUBIC).filter(ImageFilter.GaussianBlur(max(1.2, 0.45 * mag) * SS))
        landm = land.filter(ImageFilter.GaussianBlur(1.5 * SS))
        lk = Image.new("L", (W * SS, H * SS), 0); lkd = ImageDraw.Draw(lk)
        for _, pts in polys(lakes):
            lkd.polygon(pts, fill=255)
        mask = Image.fromarray((np.array(landm).astype(np.float32) * (1 - np.array(lk).astype(np.float32) / 255)).clip(0, 255).astype(np.uint8))
        img = Image.composite(satimg, Image.new("RGB", (W * SS, H * SS), (10, 13, 18)), mask); d = ImageDraw.Draw(img)
    if glows:
        g = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        for lo, la, rad, col in glows:
            x, y = px(lo, la); R = rad * SS
            gd.ellipse([x - R, y - R * 0.75, x + R, y + R * 0.75], fill=col)
        g = g.filter(ImageFilter.GaussianBlur(420 * SS / 2))
        a = np.array(g)[:, :, 3].astype(np.float32) * (np.array(land).astype(np.float32) / 255.0)
        g.putalpha(Image.fromarray(a.clip(0, 255).astype(np.uint8)))
        img = Image.alpha_composite(img.convert("RGBA"), g).convert("RGB"); d = ImageDraw.Draw(img)
    lw = 2 * SS
    for f, pts in polys(provs, lambda f: f["properties"].get("adm0_a3") in lines):
        main_c = f["properties"].get("adm0_a3") == lines[0]
        d.line(pts + [pts[0]], fill=(245, 247, 250) if main_c else (150, 156, 164), width=lw * 2 if main_c else lw, joint="curve")
    for f, pts in polys(countries, lambda f: f["properties"].get("ADM0_A3") not in lines[:1]):
        d.line(pts + [pts[0]], fill=(140, 146, 154), width=lw)
    img = img.resize((W, H), Image.LANCZOS)
    yy, xx = np.mgrid[0:H, 0:W]
    v = 1 - 0.45 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 2
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, f"map_{name}.png")
    Image.fromarray((np.array(img).astype(np.float32) * v[:, :, None]).clip(0, 255).astype(np.uint8)).save(out)
    pf = os.path.join(OUT, "map_points.json")
    allp = json.load(open(pf)) if os.path.exists(pf) else {}
    allp[name] = {k: [round(px(lo, la)[0] / (W * SS), 4), round(px(lo, la)[1] / (H * SS), 4)] for k, (lo, la) in places.items()}
    outl = arg("--outline", many=True)
    if outl:
        allp[name]["paths"] = {}
        for want in outl:
            best = None
            for f in provs:
                if (f["properties"].get("name") or "").lower() != want.lower():
                    continue
                for r in rings(f["geometry"]):
                    if best is None or len(r) > len(best):
                        best = r
            if best is None:
                print(f"  outline {want!r}: no province / state with that name"); continue
            step = max(1, len(best) // 400)
            allp[name]["paths"][want] = [[round(px(lo, la)[0] / (W * SS), 4), round(px(lo, la)[1] / (H * SS), 4)] for lo, la in best[::step]]
            print(f"  outline {want}: {len(allp[name]['paths'][want])} points -> overlay path ref {{\"file\": \"sources/img/map_points.json\", \"map\": \"{name}\", \"path\": \"{want}\"}}")
    json.dump(allp, open(pf, "w"), indent=1)
    print(f"{out}  (Natural Earth" + (" + NASA Blue Marble" if "--sat" in sys.argv else "") + ", public domain)")
    for k, (x, y) in ((k, v) for k, v in allp[name].items() if k != "paths"):
        print(f"  {k:14s} x {x:.4f}  y {y:.4f}" + ("" if 0.03 < x < 0.97 and 0.05 < y < 0.95 else "   <- outside / at the edge of the frame"))


if __name__ == "__main__":
    main()
