#!/usr/bin/env python3
"""
Name the easing of a measured motion: fit a progress curve to a library of named easings.

    python analyze.py easing VALUES.(json|csv|txt) [--fps 30] [--top 3] [--json OUT.json]
    python analyze.py easing --values "0,0,0.08,0.3,0.62,0.86,0.97,1.02,1.0,1.0" --fps 30

VALUES: one value per frame (a JSON list, or one number per line), or "t,value" pairs per line (t in frames).
Leave a few still frames before and after the move: the fit finds the start and the end itself.

Library: linear, power1-4 (= quad, cubic, quart, quint) in / out / inOut, sine, expo, circ, back (with a
fitted overshoot), elastic.out (fitted period) and the CSS keywords ease / ease-in / ease-out / ease-in-out.
Each is scored by RMSE on the normalised progress (0 = start value, 1 = end value). For the best 3 you get
the GSAP name and a CSS timing function (cubic-bezier fitted to the curve, or linear() stops when no bezier
can draw it, e.g. elastic). A free cubic-bezier fitted straight to the data is given too.

Also reported:
  overshoot  the curve passes the target by > 2 % and settles -> spring: damping ratio
             zeta = -ln(OS) / sqrt(pi^2 + ln(OS)^2), natural frequency from the time to the first peak, refined
             by a least-squares fit of a damped spring; stiffness k = wn^2 and damping c = 2 zeta wn for mass 1
             (the units of Remotion spring() / Framer Motion springs) + a GSAP back / elastic suggestion.
  anticipation  the value first moves the wrong way by > 2 % (back.in / anticipation).
  stepped    progress holds for 2-3 frames between steps (animation on twos / threes): step length in frames.

As a module: from easing import fit_curve; res = fit_curve(frames, values, fps=30).
Only numpy is needed.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np


# ---------------------------------------------------------------- curve shapes (t and result in 0..1)
def _in_out(fin):
    """inOut built from an 'in' shape: the first half runs 'in' at double speed, the second half mirrors it"""
    def f(t):
        t = np.asarray(t, float)
        return np.where(t < 0.5, fin(2 * t) / 2, 1 - fin(2 * (1 - t)) / 2)
    return f


def _out(fin):
    def f(t):
        return 1 - fin(1 - np.asarray(t, float))
    return f


def _power(n):
    return lambda t: np.asarray(t, float) ** n


def _sine_in(t):
    return 1 - np.cos(np.asarray(t, float) * math.pi / 2)


def _expo_in(t):
    t = np.asarray(t, float)
    return np.where(t <= 0, 0.0, 2.0 ** (10 * t - 10))


def _circ_in(t):
    t = np.clip(np.asarray(t, float), 0, 1)
    return 1 - np.sqrt(1 - t * t)


def _back_in(s):
    return lambda t: np.asarray(t, float) ** 2 * ((s + 1) * np.asarray(t, float) - s)


def _elastic_out(period, amp=1.0):
    shift = period / (2 * math.pi) * math.asin(1 / amp)

    def f(t):
        t = np.asarray(t, float)
        return np.where(t >= 1, 1.0, amp * 2.0 ** (-10 * t) * np.sin((t - shift) * 2 * math.pi / period) + 1)
    return f


def bezier(x1, y1, x2, y2, n=600):
    """CSS cubic-bezier(x1, y1, x2, y2) as a function of time: sample the parametric curve densely, then read y
    at each wanted x (x(s) never decreases while x1 and x2 stay in 0..1)."""
    x1, x2 = min(max(x1, 0.0), 1.0), min(max(x2, 0.0), 1.0)
    s = np.linspace(0, 1, n)
    a, b, c = 3 * (1 - s) ** 2 * s, 3 * (1 - s) * s * s, s ** 3
    xs, ys = a * x1 + b * x2 + c, a * y1 + b * y2 + c

    def f(t):
        return np.interp(np.asarray(t, float), xs, ys)
    return f


def _library():
    """name -> (function, GSAP name, family, fixed CSS bezier or None)"""
    lib = {"linear": (lambda t: np.asarray(t, float), "none", "linear", (0.0, 0.0, 1.0, 1.0))}
    for n, alias in [(2, "quad"), (3, "cubic"), (4, "quart"), (5, "quint")]:
        fin = _power(n)
        p = f"power{n - 1}"
        lib[f"{p}.in"] = (fin, f"{p}.in", f"{p}.in", None)
        lib[f"{p}.out"] = (_out(fin), f"{p}.out", f"{p}.out", None)
        lib[f"{p}.inOut"] = (_in_out(fin), f"{p}.inOut", f"{p}.inOut", None)
    for name, fin in [("sine", _sine_in), ("expo", _expo_in), ("circ", _circ_in)]:
        lib[f"{name}.in"] = (fin, f"{name}.in", f"{name}.in", None)
        lib[f"{name}.out"] = (_out(fin), f"{name}.out", f"{name}.out", None)
        lib[f"{name}.inOut"] = (_in_out(fin), f"{name}.inOut", f"{name}.inOut", None)
    for s in (0.6, 0.8, 1.0, 1.2, 1.4, 1.7, 2.0, 2.5, 3.0):
        lib[f"back.out({s:g})"] = (_out(_back_in(s)), f"back.out({s:g})", "back.out", None)
    lib["back.in(1.7)"] = (_back_in(1.70158), "back.in(1.7)", "back.in", None)
    lib["back.inOut(1.7)"] = (_in_out(_back_in(1.70158)), "back.inOut(1.7)", "back.inOut", None)
    for p in (0.2, 0.3, 0.4, 0.5, 0.6):
        lib[f"elastic.out(1, {p:g})"] = (_elastic_out(p), f"elastic.out(1, {p:g})", "elastic.out", None)
    for name, bz in [("ease", (0.25, 0.1, 0.25, 1.0)), ("ease-in", (0.42, 0.0, 1.0, 1.0)),
                     ("ease-out", (0.0, 0.0, 0.58, 1.0)), ("ease-in-out", (0.42, 0.0, 0.58, 1.0))]:
        lib[f"css:{name}"] = (bezier(*bz), "CustomEase (CSS " + name + ")", f"css:{name}", bz)
    return lib


LIB = _library()
_TT = np.linspace(0, 1, 401)
SHAPE = {k: (float(v[0](_TT).max() - 1), float(-v[0](_TT).min())) for k, v in LIB.items()}   # own overshoot, anticipation


# ---------------------------------------------------------------- small optimiser (no scipy needed)
def nelder_mead(f, x0, step, iters=400, tol=1e-9):
    """Minimise f from x0 with the downhill simplex method. step: initial size per parameter."""
    x0 = np.asarray(x0, float)
    pts = [x0] + [x0 + np.eye(len(x0))[i] * step[i] for i in range(len(x0))]
    vals = [f(p) for p in pts]
    for _ in range(iters):
        order = np.argsort(vals)
        pts, vals = [pts[i] for i in order], [vals[i] for i in order]
        if abs(vals[-1] - vals[0]) < tol:
            break
        cen = np.mean(pts[:-1], axis=0)
        refl = cen + (cen - pts[-1])
        fr = f(refl)
        if fr < vals[0]:
            exp = cen + 2 * (cen - pts[-1])
            fe = f(exp)
            pts[-1], vals[-1] = (exp, fe) if fe < fr else (refl, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = refl, fr
        else:
            con = cen + 0.5 * (pts[-1] - cen)
            fc = f(con)
            if fc < vals[-1]:
                pts[-1], vals[-1] = con, fc
            else:
                pts = [pts[0] + 0.5 * (p - pts[0]) for p in pts]
                vals = [f(p) for p in pts]
    i = int(np.argmin(vals))
    return pts[i], vals[i]


def _bezier_err(params, t, target):
    x1, y1, x2, y2 = params
    pen = 0.0
    for x in (x1, x2):
        if x < 0 or x > 1:
            pen += 10 * (min(abs(x), abs(x - 1))) + 1
    return float(np.sqrt(np.mean((bezier(x1, y1, x2, y2, 300)(t) - target) ** 2))) + pen


def fit_bezier(t, target):
    """Best cubic-bezier through the samples (t in 0..1, target progress). Returns (x1, y1, x2, y2), rmse."""
    best = None
    for start in [(0.4, 0.0, 0.6, 1.0), (0.3, 0.0, 0.8, 0.5), (0.2, 0.5, 0.6, 1.0), (0.3, 1.4, 0.6, 1.0)]:
        p, e = nelder_mead(lambda q: _bezier_err(q, t, target), start, [0.15] * 4, iters=500)
        if best is None or e < best[1]:
            best = (p, e)
    p = [round(float(min(max(v, 0), 1)) if i % 2 == 0 else float(v), 3) for i, v in enumerate(best[0])]
    return tuple(p), float(np.sqrt(np.mean((bezier(*p)(t) - target) ** 2)))


_CSS_CACHE = {}


def css_for(name, fn=None):
    """CSS timing function for a library entry (or any curve fn): cubic-bezier when one draws it within
    1 % RMSE, otherwise linear() with 21 stops."""
    if name in _CSS_CACHE:
        return _CSS_CACHE[name]
    fn = fn or LIB[name][0]
    fixed = LIB[name][3] if name in LIB else None
    t = np.linspace(0, 1, 101)
    if fixed:
        bz, err = fixed, 0.0
    else:
        bz, err = fit_bezier(t, fn(t))
    if err <= 0.01:
        out = {"css": "cubic-bezier(%g, %g, %g, %g)" % tuple(bz), "css_rmse": round(err, 4)}
    else:
        out = {"css": linear_stops(fn), "css_rmse": 0.0,
               "css_note": f"no cubic-bezier draws it (best rmse {err:.3f}); linear() stops"}
    _CSS_CACHE[name] = out
    return out


def linear_stops(fn, n=21):
    t = np.linspace(0, 1, n)
    y = fn(t)
    parts = ["%g" % round(float(y[0]), 3)]
    parts += ["%g %g%%" % (round(float(v), 3), round(float(x) * 100, 1)) for x, v in zip(t[1:-1], y[1:-1])]
    parts.append("%g" % round(float(y[-1]), 3))
    return "linear(" + ", ".join(parts) + ")"


# ---------------------------------------------------------------- spring
def spring_curve(tau, zeta, wn):
    """step response of a mass-spring-damper released at rest (tau in seconds, 0 before the start)"""
    tau = np.maximum(np.asarray(tau, float), 0)
    zeta = min(max(zeta, 1e-3), 0.999)
    wd = wn * math.sqrt(1 - zeta * zeta)
    return 1 - np.exp(-zeta * wn * tau) * (np.cos(wd * tau) + zeta / math.sqrt(1 - zeta * zeta) * np.sin(wd * tau))


def spring_from_overshoot(os_frac, t_peak):
    """closed form: damping ratio from the overshoot fraction, natural frequency from the time to the first peak"""
    l = math.log(max(min(os_frac, 0.99), 1e-4))
    zeta = -l / math.sqrt(math.pi ** 2 + l * l)
    wn = math.pi / (max(t_peak, 1e-4) * math.sqrt(1 - zeta * zeta))
    return zeta, wn


# ---------------------------------------------------------------- stepped motion
def detect_steps(p, active, noise=0.0):
    """Animation on twos / threes: inside the move, the progress changes only every k-th frame.
    p: normalised progress per frame, active: (i0, i1) frame range of the move. Returns dict or None."""
    i0, i1 = active
    d = np.abs(np.diff(p[i0:i1 + 1]))
    if len(d) < 5:
        return None
    big = d[d > 0.01]
    if len(big) < 2:
        return None
    thr = max(0.004, 0.12 * float(np.median(big)))
    moving = np.nonzero(d > thr)[0]
    if len(moving) < 3:
        return None
    gaps = np.diff(moving)
    held = 1 - len(moving) / len(d)
    vals, counts = np.unique(gaps, return_counts=True)
    k = int(vals[np.argmax(counts)])
    share = float(counts.max() / len(gaps))
    if k >= 2 and share >= 0.6 and held >= 0.3:
        # every frame that brings a new drawing, over the whole series (also the small steps at the ends)
        dall = np.abs(np.diff(p))
        chg = np.nonzero(dall > max(0.002, 3 * noise))[0] + 1
        return {"step_frames": k, "share": round(share, 2), "held_share": round(float(held), 2),
                "label": {2: "on twos", 3: "on threes"}.get(k, f"on {k}s"),
                "change_frames": chg.tolist()}
    return None


# ---------------------------------------------------------------- main fit
def _normalise(v):
    v = np.asarray(v, float)
    v0 = float(v[0])
    v1 = float(np.median(v[-3:])) if len(v) >= 3 else float(v[-1])
    return v0, v1


def fit_curve(t, v, fps=None, top=3, v0=None, v1=None):
    """t: sample times (frames if fps is given, else seconds), v: measured values (a few still samples before and
    after the move help). Returns a dict (see the module docstring)."""
    t = np.asarray(t, float)
    v = np.asarray(v, float)
    ok = ~np.isnan(v)
    t, v = t[ok], v[ok]
    if len(v) < 4:
        return {"error": "fewer than 4 samples"}
    a0, a1 = _normalise(v)
    v0 = a0 if v0 is None else v0
    v1 = a1 if v1 is None else v1
    if abs(v1 - v0) < 1e-9:
        return {"error": "no change between start and end"}
    p = (v - v0) / (v1 - v0)
    dt = float(np.median(np.diff(t))) if len(t) > 1 else 1.0
    sec = (1.0 / fps) if fps else 1.0            # seconds per unit of t
    # rough move start / end
    half = int(np.argmax(p >= 0.5))
    lo = np.nonzero(p[:half + 1] <= 0.02)[0]
    ia = int(lo[-1]) if len(lo) else 0
    reach = np.nonzero(p[half:] >= 0.98)[0]
    ib = half + (int(reach[0]) if len(reach) else len(p) - 1 - half)
    outside = np.nonzero(np.abs(p - 1) > 0.02)[0]
    i_settle = int(outside[-1]) + 1 if len(outside) else ib
    i_settle = min(max(i_settle, ib), len(p) - 1)
    res = {"from": round(v0, 5), "to": round(v1, 5), "change": round(v1 - v0, 5), "samples": int(len(v))}

    # noise of the measurement: spread of the still samples before and after the move
    still = np.concatenate([p[:max(ia - 1, 0)], p[i_settle + 1:]])
    if len(still) >= 3:
        noise = float(np.std(still - np.round(still)))
    else:
        d2 = np.diff(p, 2)
        noise = float(1.4826 * np.median(np.abs(d2 - np.median(d2)))) / math.sqrt(6) if len(d2) else 0.0
    res["noise"] = round(noise, 4)

    # overshoot / anticipation: over 2 % and over 3x the noise, held for at least 2 samples
    peak_i = ib + int(np.argmax(p[ib:])) if ib < len(p) else ib
    os_frac = float(p[peak_i] - 1)
    os_real = os_frac > max(0.02, 3 * noise) and int((p[ib:] > 1 + 0.5 * os_frac).sum()) >= 2
    settled = len(p) - 1 - i_settle >= 2 or float(np.std(p[-3:])) < 0.01
    pre = p[:half + 1]
    antic = float(max(0.0, -pre.min())) if len(pre) else 0.0
    an_real = antic > max(0.02, 3 * noise) and int((pre < -0.5 * antic).sum()) >= 2
    res["overshoot"] = round(os_frac, 4) if os_real else 0.0
    res["anticipation"] = round(antic, 4) if an_real else 0.0

    # stepped motion: fit the eases at the time each step was drawn
    steps = detect_steps(p, (max(0, ia), max(i_settle, ib)), noise * math.sqrt(2))
    res["stepped"] = steps
    t_eff = t.copy()
    if steps:
        chg = set(i for i in steps["change_frames"])
        last = t[0]
        for i in range(len(t)):
            if i in chg or i <= ia:
                last = t[i]
            t_eff[i] = last

    # named eases with a free start and end: coarse grid, then a local refinement of the best candidates
    ta, tb = t[ia], t[ib]
    span = max(tb - ta, dt)
    stp = max(0.25 * dt, span / 40)
    t0s = np.arange(ta - max(2 * dt, 0.6 * span), ta + 1.01 * dt, stp)
    t1s = np.arange(tb - 1.0 * dt, tb + max(3 * dt, 1.2 * span) + 0.01, stp)
    T0, T1 = np.meshgrid(t0s, t1s, indexing="ij")
    T0, T1 = T0.ravel(), T1.ravel()
    keep = T1 - T0 >= dt
    T0, T1 = T0[keep], T1[keep]
    U = np.clip((t_eff[None, :] - T0[:, None]) / (T1 - T0)[:, None], 0, 1)
    coarse = []
    for name, (fn, gsap, fam, _) in LIB.items():
        os_e, an_e = SHAPE[name]
        if (os_e > 0.01 and not os_real) or (an_e > 0.01 and not an_real):
            continue
        err = np.sqrt(np.mean((fn(U) - p[None, :]) ** 2, axis=1))
        k = int(np.argmin(err))
        coarse.append((float(err[k]), name, float(T0[k]), float(T1[k])))
    coarse.sort()

    def ease_err(fn, q):
        s0, s1 = q
        if s1 - s0 < 0.5 * dt:
            return 1e3
        return float(np.sqrt(np.mean((fn(np.clip((t_eff - s0) / (s1 - s0), 0, 1)) - p) ** 2)))
    scores = []
    for i, (err, name, s0, s1) in enumerate(coarse):
        fn, gsap, fam, _ = LIB[name]
        if i < 12 or name == "linear":
            q, e = nelder_mead(lambda q: ease_err(fn, q), [s0, s1], [stp, stp], iters=120)
            if e < err:
                err, s0, s1 = e, float(q[0]), float(q[1])
        scores.append((err, name, gsap, fam, s0, s1))
    scores.sort()
    best, seen = [], set()
    for err, name, gsap, fam, s0, s1 in scores:
        if fam in seen:
            continue
        seen.add(fam)
        best.append({"name": name, "gsap": gsap, "rmse": round(err, 4), "start": round(s0, 3), "end": round(s1, 3),
                     "duration_s": round((s1 - s0) * sec, 4),
                     **({"duration_frames": round((s1 - s0), 2)} if fps else {}), **css_for(name)})
        if len(best) >= top:
            break
    res["best"] = best
    lin = next(s for s in scores if s[1] == "linear")
    res["linear_rmse"] = round(lin[0], 4)
    b0 = best[0]
    res["start"], res["end"] = b0["start"], b0["end"]
    res["duration_s"] = b0["duration_s"]
    if fps:
        res["duration_frames"] = b0["duration_frames"]

    # a free cubic-bezier on the data, start / end of the best named fit
    u = np.clip((t_eff - b0["start"]) / max(b0["end"] - b0["start"], 1e-9), 0, 1)
    inside = (u > 0) & (u < 1)
    if inside.sum() >= 3:
        uu = np.concatenate([[0.0], u[inside], [1.0]])
        pp = np.concatenate([[0.0], p[inside], [1.0]])
        bz, _ = fit_bezier(uu, pp)
        e_all = float(np.sqrt(np.mean((bezier(*bz)(u) - p) ** 2)))
        res["custom_bezier"] = {"css": "cubic-bezier(%g, %g, %g, %g)" % bz, "rmse": round(e_all, 4),
                                "gsap": 'CustomEase.create("custom", "M0,0 C%g,%g %g,%g 1,1")' % bz}

    # spring
    res["spring"] = None
    if os_real and settled:
        ts = t * sec
        tp = (t[peak_i] - ta) * sec
        zeta0, wn0 = spring_from_overshoot(os_frac, max(tp, 0.5 * dt * sec))

        def serr(q):
            s0, z, w = q
            if not (0.01 < z < 0.99) or w <= 0:
                return 1e3
            return float(np.sqrt(np.mean((spring_curve(ts - s0, z, w) - p) ** 2)))
        q, e = nelder_mead(serr, [ta * sec, zeta0, wn0], [dt * sec, 0.05, wn0 * 0.15], iters=600)
        s0, z, w = float(q[0]), float(q[1]), float(q[2])
        wd = w * math.sqrt(1 - z * z)
        settle = -math.log(0.02 * math.sqrt(1 - z * z)) / (z * w)
        # second extreme (the undershoot after the first peak): visible -> elastic, else back is enough
        under = math.exp(-2 * z * math.pi / math.sqrt(1 - z * z))
        back = next((b for b in scores if b[3] == "back.out"), None)
        if under > 0.02:
            per = (2 * math.pi / wd) / settle
            sug = f"elastic.out(1, {min(max(round(per, 2), 0.1), 1.0):g}) over {settle:.2f} s"
        else:
            sug = f"{back[2]} over {(back[5] - back[4]) * sec:.2f} s" if back else "back.out(1.7)"
        res["spring"] = {
            "overshoot_pct": round(os_frac * 100, 1),
            "estimate": {"zeta": round(zeta0, 3), "wn": round(wn0, 3), "time_to_peak_s": round(tp, 4)},
            "zeta": round(z, 3), "wn_rad_s": round(w, 3), "mass": 1,
            "stiffness": round(w * w, 2), "damping": round(2 * z * w, 3),
            "start_s": round(s0, 4), "settle_2pct_s": round(settle, 3), "period_s": round(2 * math.pi / wd, 4),
            "rmse": round(e, 4), "gsap_suggestion": sug,
            "css": linear_stops(lambda x: spring_curve(np.asarray(x) * settle, z, w)),
            "note": "Remotion: spring({fps, frame, config: {mass: 1, stiffness, damping}}); units are per second"}
    res["summary"] = summary_line(res, fps)
    return res


def fit_constant_rate(t, v, fps=None, unit="", rel=True):
    """A move that is already running when the window starts and still running when it ends (a Ken Burns push,
    a slow drift): no ease-in or ease-out can be seen, so a named easing with a start / end outside the window
    is a guess. Fit a straight line instead and report the rate.
    t: frames if fps is given (else seconds), v: values. rel: also give the rate as % of the start value per
    second (scale). Returns a dict with the same keys as fit_curve() plus "constant_rate"."""
    t = np.asarray(t, float)
    v = np.asarray(v, float)
    ok = ~np.isnan(v)
    t, v = t[ok], v[ok]
    if len(v) < 4:
        return {"error": "fewer than 4 samples"}
    sec = (1.0 / fps) if fps else 1.0
    ts = t * sec
    A = np.vstack([ts - ts[0], np.ones_like(ts)]).T
    (slope, icpt), *_ = np.linalg.lstsq(A, v, rcond=None)
    pred = A @ np.array([slope, icpt])
    resid = v - pred
    v0, v1 = float(pred[0]), float(pred[-1])
    change = v1 - v0
    if abs(change) < 1e-9:
        return {"error": "no change between start and end"}
    nrmse = float(np.sqrt(np.mean(resid ** 2)) / abs(change))
    ss = float(((v - v.mean()) ** 2).sum())
    r2 = 1 - float((resid ** 2).sum()) / ss if ss > 0 else 0.0
    # speed change across the window: slope of the second half over the first half
    h = len(ts) // 2
    s1 = np.polyfit(ts[:h + 1], v[:h + 1], 1)[0] if h >= 2 else slope
    s2 = np.polyfit(ts[h:], v[h:], 1)[0] if len(ts) - h >= 3 else slope
    accel = float(s2 / s1) if abs(s1) > 1e-12 and np.sign(s1) == np.sign(s2) else None
    linear = nrmse <= 0.05 and (accel is None or 0.7 <= accel <= 1.43)
    dur_s = float(ts[-1] - ts[0])
    cr = {"rate_per_s": round(float(slope), 5), "unit": f"{unit} per second".strip(),
          "rate_pct_per_s": round(100 * float(slope) / abs(v0), 3) if rel and abs(v0) > 1e-9 else None,
          "r2": round(r2, 4), "rmse_of_change": round(nrmse, 4),
          "speed_end_over_start": round(accel, 3) if accel is not None else None,
          "easing": "linear" if linear else ("speeding up" if accel and accel > 1 else
                                             "slowing down" if accel and accel < 1 else "not linear"),
          "moving_at_start": True, "moving_at_end": True,
          "note": "already moving when the window starts and still moving when it ends: no ease-in or ease-out is "
                  "visible, so the move is a constant rate (keep it linear: GSAP ease 'none', CSS 'linear')"
                  if linear else
                  "already moving at both ends of the window; the speed changes inside it (see speed_end_over_start)"}
    res = {"from": round(v0, 5), "to": round(v1, 5), "change": round(change, 5), "samples": int(len(v)),
           "noise": round(float(np.std(resid) / abs(change)), 4), "overshoot": 0.0, "anticipation": 0.0,
           "stepped": None,
           "best": [{"name": "linear", "gsap": "none", "rmse": round(nrmse, 4), "start": round(float(t[0]), 3),
                     "end": round(float(t[-1]), 3), "duration_s": round(dur_s, 4),
                     **({"duration_frames": round(float(t[-1] - t[0]), 2)} if fps else {}),
                     "css": "linear", "css_rmse": 0.0}],
           "linear_rmse": round(nrmse, 4), "start": round(float(t[0]), 3), "end": round(float(t[-1]), 3),
           "duration_s": round(dur_s, 4), "spring": None, "constant_rate": cr}
    if fps:
        res["duration_frames"] = round(float(t[-1] - t[0]), 2)
    res["summary"] = summary_line(res, fps)
    return res


def summary_line(res, fps=None, label=""):
    if "best" not in res:
        return res.get("error", "")
    if res.get("constant_rate"):
        cr = res["constant_rate"]
        rate = (f"{cr['rate_pct_per_s']:+.2f} %/s" if cr.get("rate_pct_per_s") is not None
                else f"{cr['rate_per_s']:+.4g} {cr['unit']}")
        dur = (f"{res['duration_frames']:.0f} frames ({res['duration_s']:.2f} s) from frame {res['start']:.0f}"
               if fps else f"{res['duration_s']:.3f} s from {res['start']:.3f}")
        return (f"{label}{res['from']:.3g}->{res['to']:.3g} at a constant rate {rate} over the whole window ({dur}), "
                f"{cr['easing']} (rmse {cr['rmse_of_change']:.3f} of the change, R2 {cr['r2']:.3f}"
                + (f", speed end/start x{cr['speed_end_over_start']:.2f}" if cr.get("speed_end_over_start") else "")
                + "); moving at both window edges")
    b = res["best"][0]
    dur = (f"{res['duration_frames']:.0f} frames ({res['duration_s']:.2f} s)" if fps
           else f"{res['duration_s']:.3f} s")
    start = f" starting at frame {res['start']:.0f}" if fps else f" starting at {res['start']:.3f}"
    if fps and res.get("duration_frames", 2) < 1.5:
        return f"{label}{res['from']:.3g}->{res['to']:.3g} in one frame{start} (a cut / pop, no easing)"
    s = f"{label}{res['from']:.3g}->{res['to']:.3g} over {dur}{start}, {b['gsap']} (rmse {b['rmse']:.3f})"
    if res.get("spring"):
        sp = res["spring"]
        s += (f", overshoot {sp['overshoot_pct']:.0f} % -> spring zeta {sp['zeta']}, k {sp['stiffness']}, "
              f"c {sp['damping']} (mass 1)")
    elif res.get("overshoot"):
        s += f", overshoot {res['overshoot'] * 100:.0f} %"
    if res.get("anticipation"):
        s += f", anticipation {res['anticipation'] * 100:.0f} %"
    if res.get("stepped"):
        s += f", stepped {res['stepped']['label']}"
    return s


# ---------------------------------------------------------------- CLI
def _load(path):
    txt = Path(path).read_text(encoding="utf-8").strip()
    if txt.startswith("["):
        data = json.loads(txt)
        if data and isinstance(data[0], (list, tuple)):
            return [float(x[0]) for x in data], [float(x[1]) for x in data]
        return None, [float(x) for x in data]
    t, v = [], []
    for line in txt.splitlines():
        parts = [x for x in line.replace(";", ",").replace("\t", ",").split(",") if x.strip()]
        if not parts:
            continue
        try:
            nums = [float(x) for x in parts]
        except ValueError:
            continue
        if len(nums) >= 2:
            t.append(nums[0])
            v.append(nums[1])
        else:
            v.append(nums[0])
    return (t if len(t) == len(v) and t else None), v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="values file (JSON list or CSV / text)")
    ap.add_argument("--values", help="comma-separated values, one per frame")
    ap.add_argument("--fps", type=float, default=None, help="frame rate (times are then frames)")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--json", help="write the full result here")
    a = ap.parse_args()
    if a.values:
        t, v = None, [float(x) for x in a.values.split(",") if x.strip()]
    elif a.file:
        t, v = _load(a.file)
    else:
        ap.error("give a file or --values")
    if t is None:
        t = list(range(len(v)))
    res = fit_curve(t, v, fps=a.fps, top=a.top)
    if "error" in res:
        raise SystemExit(res["error"])
    print(res["summary"])
    for b in res["best"]:
        print(f"  {b['gsap']:<22} rmse {b['rmse']:.4f}  {b['css'][:80]}")
    if res.get("custom_bezier"):
        print(f"  {'custom':<22} rmse {res['custom_bezier']['rmse']:.4f}  {res['custom_bezier']['css']}")
    print(f"  (linear rmse {res['linear_rmse']:.4f})")
    if res.get("spring"):
        sp = res["spring"]
        print(f"  spring: zeta {sp['zeta']} wn {sp['wn_rad_s']} rad/s -> stiffness {sp['stiffness']} damping "
              f"{sp['damping']} (mass 1), settles in {sp['settle_2pct_s']} s, rmse {sp['rmse']}; "
              f"GSAP {sp['gsap_suggestion']}")
    if res.get("stepped"):
        st = res["stepped"]
        print(f"  stepped: {st['label']} (step {st['step_frames']} frames, {st['share'] * 100:.0f} % of steps)")
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(f"-> {a.json}")


if __name__ == "__main__":
    main()
