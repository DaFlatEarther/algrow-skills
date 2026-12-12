"""One OCR engine for every helper, whichever RapidOCR package is installed.

- `rapidocr-onnxruntime` (1.x): Python 3.8-3.12 only. Its call returns `(result, elapse)`, where result is a list of
  `[box_points, text, score]` or None.
- `rapidocr` (2.x / 3.x, with `onnxruntime`): Python 3.13+ too. Its call returns an output object
  (`.boxes`, `.txts`, `.scores`).

`RapidOCR()` here returns an engine whose call always gives the 1.x shape, so callers need not care.
Raises ImportError when neither package is installed (callers already fall back on that).
"""
from __future__ import annotations

import logging


def RapidOCR():  # noqa: N802  (same name as the packages' class)
    try:
        from rapidocr_onnxruntime import RapidOCR as _Old
        return _Old()
    except ImportError:
        pass
    from rapidocr import RapidOCR as _New      # ImportError when neither is installed
    try:
        logging.getLogger("RapidOCR").setLevel(logging.WARNING)   # 3.x logs every model load at INFO
    except Exception:  # noqa: BLE001
        pass
    eng = _New()
    for name in ("RapidOCR", "rapidocr"):                           # set again: the engine resets it on init
        lg = logging.getLogger(name)
        lg.setLevel(logging.ERROR)                                  # "detection result is empty" on every plain frame
        for h in lg.handlers:
            h.setLevel(logging.ERROR)

    def call(img, use_cls=None, **kw):
        out = eng(img, use_cls=use_cls, **kw) if use_cls is not None else eng(img, **kw)
        boxes, txts, scores = getattr(out, "boxes", None), getattr(out, "txts", None), getattr(out, "scores", None)
        if boxes is None or txts is None:
            return None, getattr(out, "elapse", 0.0)
        res = [[[list(map(float, p)) for p in b], str(t), float(s)] for b, t, s in zip(boxes, txts, scores)]
        return (res or None), getattr(out, "elapse", 0.0)

    return call
