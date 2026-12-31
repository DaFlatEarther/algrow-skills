# Shots by hand: without film.py, long scenes, motion blur

[Step 4](../steps/4-build.md) comes first. This page is for a device call without the film starter, for scenes in one world that last, and for the motion blur of such scenes.

## One file per chapter, without film.py

```python
# shots/c1.py, without film.py
import sys; sys.path[:0] = ["<skill_dir>/scripts", "../<slug>-pack/style/pack/devices"]
from shotbook import *
from d07 import tv_frame
sb = Book("project", fps=30)
REF = "../<slug>-pack/reap/hd/VIDEO_252.mp4"

# a device from the pack
tv_frame(sb, "s014", 1245, 1347, "s014", clip_in=0.3, ref=(REF, 4.0, "412,180,1096,720"),
         line="In March the company announced it on stage.", type="graphics", role="footage",
         subject="the presenter on stage", texts=[{"text": "March 2019", "kind": "title", "start": 41.9, "end": 44.7}])

# plain footage with the reference's slow push
sb.shot("s015", 1347, 1428, ref=REF, at=31.0, box="0,0,1920,1080", device="",
        look="full-frame street footage", moves="push 2 % per second, linear", why="holds while the line is said",
        meta=dict(line="People queued for hours.", type="broll", role="footage", subject="a long queue outside a shop",
                  windows=[{"src": "assets/s015.mp4", "in": 0.3, "out": 3.0, "at": 0.0}]),
        body=layer("cam", "cam", vid("s015", "v", 0, 2.7, 0.3)),
        code="function draw(t){source(t); move(get('cam'),0,0,1+0.02*t);}")
```

## Scenes that last

When `SCENES.md` holds one world for many seconds, write the scene as one composition with `"$S"/scenekit.py` (its header is the manual): a fixed ground, one
camera path, and elements that enter on words (`words.json`), so nothing restarts at a line change. One camera move is one curve: through an opening, take the
recipe of [camera moves](camera-moves.md) (R17). A line that leads the eye is `guide()` (R32), a lit tag on a page is `page(pills=)` (R26). Whatever
flies keeps out of a clear zone round every text (R33). What leaves during a fast camera move fades out: thrown out at speed as well, it leaves streaks. Many
copies of one picture go on one canvas, drawn from one loaded file. Blur filters written in SVG
need `color-interpolation-filters="sRGB"` (R16). The strip behind a text takes its width from the measured text, not from a number (R15). Before a chapter
card, let the scene run about 2.5 s under the card while it recedes and dims (R18).

## Motion blur

Motion blur for scenekit scenes is made between the local render ([render hosts](render-hosts.md#on-this-machine)) and `finish_film.py`, which then takes `--renders project/renders_blur` (the rented host
adds the look by itself, so this join is not for its films):

```bash
python "$S"/motion_blur.py . && python "$S"/motion_blur_check.py project/renders      # look at every line with <<<
python "$S"/motion_blur.py join project/renders project/renders_blur
```

Stopped half way: `python "$S"/motion_blur.py . --resume` keeps the finished pictures.
