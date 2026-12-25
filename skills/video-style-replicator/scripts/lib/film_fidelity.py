"""Match planned evidence beats to measured channel devices, then inspect the delivered pixels."""
import json
import re

from beat_routes import targets, pack_targets

def visual_features(image):
    import cv2
    import numpy as np
    # Compare in a shared coordinate system, independent of source resolution.
    frame = cv2.resize(image, (360, 202), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    cells = cv2.resize(cv2.Canny(gray, 50, 130), (8, 6), interpolation=cv2.INTER_AREA)
    b, g, r = cv2.split(frame.astype(np.int16))
    red = (r > 105) & (r > g * 1.6) & (r > b * 1.35)
    return dict(detail=int((cells > 3).sum()), outer=int((cells[[0,1,4,5]] > 3).sum()),
                red_width=int(red.sum(axis=1).max()), red_area=round(float(red.mean()),5))


def scroll_pixels(frames):
    """Sum coherent upward movement over adjacent frames, ignoring cuts and isolated wipes."""
    import cv2
    import numpy as np
    y = 0.0
    prev = None
    for frame in frames:
        gray = cv2.cvtColor(cv2.resize(frame, (360,202)), cv2.COLOR_BGR2GRAY)
        if prev is not None:
            pts = cv2.goodFeaturesToTrack(prev, 100, .02, 6)
            if pts is not None:
                nxt, ok, err = cv2.calcOpticalFlowPyrLK(prev, gray, pts, None)
                good = (ok.ravel() > 0) & (err.ravel() < 18)
                dy = (nxt-pts)[good,0,1]
                if len(dy) >= 8:
                    shift = float(np.median(dy))
                    if abs(shift) <= 16 and np.median(np.abs(dy-shift)) < 2:
                        y -= shift
        prev = gray
    return round(y, 2)


def scores(frames):
    import numpy as np
    if len(frames) < 3:
        raise ValueError("need at least three frames from a single device occurrence")
    rows = [visual_features(f) for f in frames]
    # Require growth across multiple samples. A red thumbnail or a hard cut to a solid
    # red frame does not demonstrate a highlight advancing through text.
    widths = [v['red_width'] if v['red_area'] < .30 else 0 for v in rows]
    # A smooth sweep sampled densely grows a few px per sample, so count the total advance of a run that keeps
    # growing over at least two samples (a one-sample jump is a cut, not a sweep), not a 10 px jump per sample.
    growth = 0
    for i, start in enumerate(widths):
        high, steps = start, 0
        for w in widths[i+1:]:
            if w < high - 14:
                break
            if w >= high + 2:
                steps += 1
            high = max(high, w)
            if steps >= 2 and high >= start + 10:
                growth = max(growth, high - start)
    return dict(detail=float(np.median([r['detail'] for r in rows])),
                outer=float(np.median([r['outer'] for r in rows])),
                growth=growth, peak=max(widths), scroll=scroll_pixels(frames))


def deviations(ref, actual, document, scroll=False):
    errors = []
    if document and ref['detail'] >= 16 and (actual['detail'] < ref['detail']*.5 or
                                               actual['outer'] < ref['outer']*.4):
        errors.append("lost surrounding page detail. Restore the source, heading and readable context")
    if document and ref['growth'] >= 55 and (actual['growth'] < max(30, ref['growth']*.25)
                                             or actual['peak'] < ref['peak']*.45):
        errors.append("missing or weak moving red emphasis. Sweep across the key phrase on the spoken beat")
    if scroll and ref['scroll'] >= 6 and actual['scroll'] < min(12,ref['scroll']*.35):
        errors.append("no sustained upward document movement. Move the whole page, keeping the type level")
    return errors


def sample(cap, start, end):
    import cv2
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0 or end > cap.get(cv2.CAP_PROP_FRAME_COUNT)/fps + 0.06:
        raise ValueError("beat outside the final video")
    first = round(start * fps)
    stride = max(1,min(round(fps/15),int((end-start)*fps/8)))
    cap.set(cv2.CAP_PROP_POS_FRAMES, first)
    frames = []
    for n in range(first, round(end * fps)):
        if not cap.grab():
            raise ValueError(f"unreadable video at frame {n}")
        if (n-first) % stride == 0:
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError(f"unreadable frame {n}")
            frames.append(cv2.resize(frame, (360,202), interpolation=cv2.INTER_AREA))
    return frames


def score_pair(ref, out, job):
    import style_signals
    r, o = style_signals.measure(ref), style_signals.measure(out)
    issues=style_signals.compare(r,o,job.get('categories',[]))
    if job.get("document"):
        r["document"], o["document"] = scores(ref), scores(out)
        issues += deviations(r["document"],o["document"],True,scroll=True)
    return r, o, issues


def audio_check(movie, start, end):
    # A missing track, a muted section or unmeasurable audio cannot prove a sound cue.
    import subprocess
    import numpy as np
    p = subprocess.run(["ffmpeg","-v","error","-nostdin","-ss",str(start),"-i",str(movie),"-t",str(end-start),
                        "-map","0:a:0","-ac","1","-ar","16000","-f","f32le","-"],
                       capture_output=True,stdin=subprocess.DEVNULL,timeout=45)
    samples=np.frombuffer(p.stdout,dtype="<f4")
    if p.returncode or not len(samples) or np.max(np.abs(samples))<.001:
        return ["silent reference beat: check the cue, mix and audio stream"]
    return []


def compare(jobs, reap, movie, review):
    import cv2
    import numpy as np
    review.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(movie))
    errors, log = [], []
    try:
        for i, job in enumerate(jobs):
            name = job['device']
            label = f"{job['shot']} {name} {job['start']:.2f}-{job['end']:.2f}s"
            paths = sorted((reap/'style'/'zoom'/name).glob('frame_*.jpg'))
            if len(paths) < 3:
                errors.append(f"{label}: extract a reference sequence in reap/style/zoom/{name}")
                continue
            ref = [cv2.imread(str(p)) for p in paths]
            if any(f is None for f in ref):
                raise ValueError(f"{label}: unreadable reference")
            out = sample(cap, job['start'], job['end'])
            r, o, problems = score_pair(ref, out, job)
            if "sound" in job.get("categories",[]) and not job.get("silent_by_request"):
                problems += audio_check(movie,job["start"],job["end"])
            def strip(frames):
                return np.hstack([cv2.resize(frames[j], (320,180), interpolation=cv2.INTER_AREA)
                                  for j in np.linspace(0,len(frames)-1,6,dtype=int)])
            sheet = review/f"{i:03d}-{name}.jpg"
            if not cv2.imwrite(str(sheet),np.vstack([strip(ref),strip(out)])):
                raise OSError(f"cannot write {sheet}")
            log.append(dict(**job, reference=r, rendered=o, issues=problems, sheet=sheet.name))
            errors += [f"{label}: {p} ({sheet.name})" for p in problems]
    finally:
        cap.release()
    (review/'comparison.json').write_text(json.dumps(log,indent=2),encoding='utf8')
    return errors
