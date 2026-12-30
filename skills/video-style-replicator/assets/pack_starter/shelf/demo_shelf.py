"""demo_shelf.py - every effect of the shelf once, filled with the ready material set (analyze.py pack material get). A builder copies a call and changes its content.
    python demo_shelf.py [counter bars ...]      writes the compositions of the demos into this pack; then: python "$S"/look.py stills PACK --changed --out sheet.jpg"""
import json
import os
import sys

from shelf import *  # noqa: F403
from shelf import Book, Path, bars, change, chapter_card, clip_framed, counter, line_chart, list_fill, map_push, name_tag, page_scroll, phone_screen, photo_cards, post_card, post_wall, quote_face, sentence, split_screen, timeline, title_over, two_people, wall

PK = Path(__file__).resolve().parents[1]
SET = next((p for p in (Path(os.environ.get("VSR_MATERIAL", "-")), PK / "material", Path.home() / ".cache/video-style-replicator/material/moon_v1") if (p / "photo").is_dir()), None) or sys.exit("no material yet: python analyze.py pack material get")
B, FPS = Book(PK), 30
m = lambda f: str(SET / f) if (SET / f).exists() else Path(f).name          # already in the pack
s = lambda t: round(t * FPS)
P, K, V = (lambda n: m(f"photo/{n}.jpg")), (lambda n: m(f"cutout/cut_{n}.png")), (lambda n: m(f"clip/{n}.mp4"))
BUDGET = [(1959, 331), (1960, 523), (1961, 964), (1962, 1825), (1963, 3674), (1964, 5100), (1965, 5250), (1966, 5175), (1967, 4968), (1968, 4589), (1969, 3995), (1970, 3749), (1971, 3313), (1972, 3310), (1973, 3408)]    # million dollars, en.wikipedia.org/wiki/Budget_of_NASA
ROCK = [("Apollo 11", 21.55), ("Apollo 12", 34.3), ("Apollo 14", 42.8), ("Apollo 15", 76.7), ("Apollo 16", 95.2), ("Apollo 17", 110.4)]                                  # kg, en.wikipedia.org/wiki/Moon_rock

DEMOS = dict(
    sentence=lambda i: sentence(B, i, 0, s(4.5), "Three men flew there. Only two of them walked on it.", hits={"Only two": "mark", "walked on it": "colour"}),
    sentence_struck=lambda i: sentence(B, i, 0, s(4.5), "It was impossible, until July 1969", hits={"impossible": dict(how="strike", at=2.0, end=2.4, colour="#e0322b"), "July 1969": dict(how="line", at=2.5, end=2.9)},
                                       look_=dict(role="body", weight=700, size=104, by="word", way="up", cps=22, come_s=.25)),
    title_over=lambda i: title_over(B, i, 0, s(4), "Cape Kennedy, July 1969", V("rocket_climb"), .5),
    chapter_card=lambda i: chapter_card(B, i, 0, s(4.5), "Chapter two", "Eight years to the Moon", under=P("control_consoles"), title_at=1.5),
    name_tag=lambda i: name_tag(B, i, 0, s(4), P("armstrong_suits_up"), "Neil Armstrong", "On the morning of the launch", x=960, y=830, focus=(50, 20)),
    quote_face=lambda i: quote_face(B, i, 0, s(6.5), K("kennedy"), "We choose to go to the moon in this decade and do the other things, not because they are easy, but because they are hard", who="John F. Kennedy, 12 September 1962", bg=P("launch_traffic"),
                                    hits={"because they are hard": "mark"}, look_=dict(role="body", weight=700, size=68, cps=32)),
    list_fill=lambda i: list_fill(B, i, 0, s(5), [("A rocket", .5, "tick", 2.9), ("A lander", 1.0, "tick", 3.2), ("A computer", 1.5, "tick", 3.5), ("A second try", 2.0, "strike", 3.6)], title="What they had", bg=P("computer_room_1957")),
    page_scroll=lambda i: page_scroll(B, i, 0, s(7), m("page/nasa_giant_leap.jpg"), [([(941, 344, 2340, 448), (941, 444, 1520, 548)], .8, 2.2), ([(1509, 2010, 1907, 2044)], 4.4, 5.3)], crop=(860, 200, 2480, 3200)),
    two_people=lambda i: two_people(B, i, 0, s(4.5), [(K("jackson"), "Mary Jackson", 0), (K("hamilton"), "Margaret Hamilton", 1.2, 960)], bg=P("computer_room_1957"), look_=dict(tag_bg=KIT["colours"]["accent"])),
    photo_cards=lambda i: photo_cards(B, i, 0, s(5), [(P("launch_campers"), 0), (P("control_celebrates"), 1.3), (P("parade_new_york"), 2.5)], bg=P("launch_traffic")),
    split_screen=lambda i: split_screen(B, i, 0, s(5), [dict(src=V("control_room"), label="Houston", at=0, focus=(45, 50), lit=1.6), dict(src=V("moonwalk_window"), label="The Moon", at=.8, focus=(60, 50), lit=3)]),
    clip_framed=lambda i: clip_framed(B, i, 0, s(4), V("tv_flag"), .2, caption="Live on television, 20 July 1969"),
    phone_screen=lambda i: phone_screen(B, i, 0, s(5), [(V("rocket_liftoff"), 0), (V("tv_flag"), 2.0)], bg=P("control_tv"), to=[(3.2, .5, .5, 1.0), (4.8, .5, .5, 1.25)], look_=dict(h=900, y=540, radius=44, rim=22)),
    wall=lambda i: wall(B, i, 0, s(5), [m(f"logo/{n}.png") for n in ("logo_ibm", "logo_boeing", "logo_grumman", "logo_gm", "logo_cbs", "logo_omega", "logo_whirlpool", "logo_motorola")], lit=[(2, 2.2), (0, 3.4)], look_=dict(ratio=1.45, inset=.16, cell_bg="#ffffff", radius=22)),
    counter=lambda i: counter(B, i, 0, s(4), 7.5, dec=1, suffix=" million", title="Thrust at lift-off", sub="pounds", bg=V("rocket_liftoff")),
    bars=lambda i: bars(B, i, 0, s(5), [(n, v, .3 + .4 * k) for k, (n, v) in enumerate(ROCK)], title="Moon rock brought home", dec=1, suffix=" kg", look_=dict(num_size=64)),
    bars_flat=lambda i: bars(B, i, 0, s(5), [(n, v, .3 + .4 * k) for k, (n, v) in enumerate(ROCK)], title="Moon rock brought home", dec=1, suffix=" kg", flat_=True),
    line_chart=lambda i: line_chart(B, i, 0, s(6), BUDGET, "The budget of NASA, million dollars", marks=[(1965, "5,250"), (1971, "3,313")], xlabels=[(y, str(y)) for y in (1959, 1963, 1967, 1971)], ylines=[(k * 1500, f"{k * 1500:,}") for k in range(5)]),
    timeline=lambda i: timeline(B, i, 0, s(7), [("16 July 1969", "Lift-off at 9:32 in the morning", 0, V("rocket_liftoff")), ("20 July 1969", "The landing", 2.2, P("moon_experiment")), ("24 July 1969", "Back in the Pacific", 4.5, P("splashdown"))]),
    map_push=lambda i: map_push(B, i, 0, s(6.5), m("map/moon_landing_sites.jpg"), [(1387, 972, "Apollo 11", 1.7, 1.7), (1510, 679, "Apollo 17", 4.6, 1.7)], route=True, look_=dict(side="left", off=112)),
    change=lambda i: change(B, i, 0, s(3), V("rocket_liftoff"), V("control_pan"), 1.4),
    change_in=lambda i: change(B, i, 0, s(3), P("earthrise"), V("moon_flight"), 1.4, look_=dict(way="in", frames=14)),
)
_posts = json.loads((SET / "facts.json").read_text(encoding="utf-8")).get("post", []) if (SET / "facts.json").exists() else []
if _posts:                                    # only real posts: a set without any has no demo of these two
    q = _posts[0]
    DEMOS["post_card"] = lambda i: post_card(B, i, 0, s(5), q["name"], q["text"], q.get("handle", ""), q.get("date", ""), q.get("av") and m(q["av"]), {}, bg=V("control_room"))
    if len(_posts) > 5:
        DEMOS["post_wall"] = lambda i: post_wall(B, i, 0, s(6), [dict(name=x["name"], text=x["text"], date=x.get("date", ""), av=x.get("av") and m(x["av"])) for x in _posts], bg=V("control_room"))

if __name__ == "__main__":
    for k in sys.argv[1:] or DEMOS:
        DEMOS[k]("sh_" + k)
