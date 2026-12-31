"""pale_text.py - can the letters be told from what is behind them? White letters on a yellow marker, grey on a bright sky: whole, large, at rest and unreadable.

The page is photographed twice at a second in which the line stands: as it is, and with its letters taken away (their outline and their shadow stay). The difference is the letters; round them lies what the eye
sees them against. A line that seems too pale is measured again with its letters painted, so that a video which went on between the pictures, or a line that lies under another picture, is not taken for one. Their contrast is the ratio of the two brightnesses (1 = the same, 21 = black on white). Hue does not help: white on yellow is 1.1 and nobody reads it."""
import io

LOW = 1.55                                                   # below it a viewer has to look for the letters. Measured: the lines of two finished films stand at 1.9 and more
INK = """(c)=>{let e=document.getElementById('_pale');if(!c){e&&e.remove();return}if(!e){e=document.createElement('style');e.id='_pale';document.head.appendChild(e)}
 e.textContent=`#stage *{-webkit-text-fill-color:${c}!important}#stage text,#stage tspan{fill:${c}!important}`}"""      # the inside of every letter in one colour, its outline and its shadow stay; null = as they were


def _light(a):
    import numpy as np
    a = a.astype(np.float32) / 255
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4) @ np.array([.2126, .7152, .0722], np.float32)


def ratio(with_, without, box, painted=None):
    """contrast of the letters inside box (x0, y0, x1, y1) of two pictures of one second; None = there are no letters to measure. painted: the same with the letters in one loud colour, which shows for sure where they are"""
    import cv2
    import numpy as np
    H, W = with_.shape[:2]
    x0, y0, x1, y1 = (int(max(0, box[0] - 8)), int(max(0, box[1] - 8)), int(min(W, box[2] + 8)), int(min(H, box[3] + 8)))
    if x1 - x0 < 12 or y1 - y0 < 12:
        return None
    a, b = with_[y0:y1, x0:x1], without[y0:y1, x0:x1]
    d = np.abs((a if painted is None else painted[y0:y1, x0:x1]).astype(np.int16) - b.astype(np.int16)).max(2)
    if painted is not None and d.max() < 60:
        return None                                          # painted, and still not to be seen: it lies under something
    if d.max() < 12:                                         # letters of the colour of their ground: taken away, nothing changes
        return 1.0
    core = (d > .55 * np.percentile(d[d >= 12], 95)).astype(np.uint8)
    if core.sum() < 30:
        return None
    k = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
    ring = (cv2.dilate(core, k(11)) > 0) & (cv2.dilate(core, k(3)) == 0) & (d < 12)
    if ring.sum() < 30:
        ring = (cv2.dilate(core, k(15)) > 0) & (cv2.dilate(core, k(5)) == 0)
    if ring.sum() < 30:
        return None
    L = _light(a)
    hi, lo = sorted((float(np.median(L[core > 0])), float(np.median(L[ring]))), reverse=True)
    return (hi + .05) / (lo + .05)


def times(lines):
    """[(name, [seconds it stands whole in the picture])] -> {second: [names]}: as few seconds as possible, each line once"""
    left, out = {n: set(ts) for n, ts in lines if ts}, {}
    while left:
        every = {t for ts in left.values() for t in ts}
        mid = lambda t: min(abs(sorted(ts).index(t) - len(ts) / 2) for ts in left.values() if t in ts)
        t = max(every, key=lambda t: (sum(t in ts for ts in left.values()), -mid(t)))
        out[t] = [n for n, ts in left.items() if t in ts]
        left = {n: ts for n, ts in left.items() if t not in ts}
    return out


def shot(page):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(page.screenshot(type="jpeg", quality=95))).convert("RGB"))


def covered(page, seek, t, box):
    """is this line of text under another picture at that second? Its letters are painted in a loud colour: nothing changes, nobody sees it"""
    import numpy as np
    seek(t)
    page.evaluate(INK, "transparent")
    page.wait_for_timeout(120)
    a = shot(page)
    page.evaluate(INK, "#ff00ff")
    b = shot(page)
    page.evaluate(INK, None)
    H, W = a.shape[:2]
    x0, y0, x1, y1 = int(max(0, box[0])), int(max(0, box[1])), int(min(W, box[2])), int(min(H, box[3]))
    if x1 - x0 < 3 or y1 - y0 < 3:
        return False
    return int(np.abs(a[y0:y1, x0:x1].astype(np.int16) - b[y0:y1, x0:x1].astype(np.int16)).max()) < 60


def pale(page, seek, lines):
    """lines: {name: {second: box}} of what stands still -> [(name, second, contrast)] of those nobody can read. seek(t) puts the page on a second"""
    bad = []
    for t, names in sorted(times([(n, list(at)) for n, at in lines.items()]).items()):
        seek(t)
        a = shot(page)
        page.evaluate(INK, "transparent")
        b = shot(page)
        low = [n for n in names if (r := ratio(a, b, lines[n][t])) is not None and r < LOW]
        if low:
            page.wait_for_timeout(250)                       # a clip that was still on its way to this second
            b = shot(page)
            page.evaluate(INK, "#ff00ff")
            c = shot(page)
            page.evaluate(INK, None)
            a = shot(page)
            bad += [(n, t, r) for n in low if (r := ratio(a, b, lines[n][t], c)) is not None and r < LOW]
        else:
            page.evaluate(INK, None)
    return bad
