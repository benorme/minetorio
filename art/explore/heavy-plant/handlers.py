"""Handlers: a pedestal knuckle-boom material handler, the kind that stands in
a scrapyard. Authored with the arm over the pickup tile (north); the whole
upper works slews with arm_rot. Heavy dark foot, orange post, boom and stick."""
from kit import Model, anim
from painters import T, bare, bars, cast, flat, iron, lamp, louvre, plate, px, rows
from kit.paint import Paint


def ram_paint(split):
    """A hydraulic ram seen from the side: dark barrel below, bright rod above."""
    def fn(f):
        for y in range(f.h):
            f.rect(0, y, f.w, 1, T("steel", 1) if y < split else T("charcoal", 1))
        if f.w > 1:
            for y in range(split):
                f.set(0, y, T("steel", 2))
    return Paint(fn)


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [8, 7, -8]}}
    skin = (lambda d=0: plate("orange", d, 0)) if fast else (lambda d=0: cast("orange", d))
    dark = (lambda d=0: plate("charcoal", d, 0)) if fast else iron
    base = m.part("base")
    bolt = px(1, 1, "steel", 1) + px(-2, 1, "steel", 1) + px(1, -2, "steel", 1) + px(-2, -2, "steel", 1)
    base.box((2, 0, 2), (14, 2, 14), dark(-1), up=dark(-1) + bolt)      # foot, bolted down
    base.box((4, 2, 4), (12, 4, 12), dark())                             # pedestal
    if not fast:
        base.box((3, 4, 3), (13, 5, 13), Paint(lambda f: [f.set(x, y, T("steel", -2 + x % 2)) for y in range(f.h) for x in range(f.w)]),
                 up=flat("cast", -1))                                     # open toothed slew ring
    t = m.part("arm", anim=anim("swing", (8, 0, 8), (0, -1, 0), "arm_rot", scale=360))
    mark = bars(2 if fast else 1, x=1, y=1, w=1, h=3)
    if fast:
        t.box((3, 4, 3), (13, 8, 13), skin(), side=skin() + rows("orange", (0,), 0))   # enclosed slew drum
        t.box((4, 8, 9), (12, 13, 13), dark(), south=dark() + louvre(1, 1, 6, 3) + lamp(-2, 0, "go"),
              up=dark() + mark)                                                         # hydraulic pack
    else:
        t.box((4, 5, 5), (12, 9, 12), iron(), up=iron() + rows("cast", (0, -1), 0))     # machinery deck
        t.box((3, 5, 11), (13, 9, 14), iron(-1), up=iron(-1) + mark)                    # counterweight
    y0 = 8 if fast else 9
    t.box((6, y0, 4), (10, 14, 9), skin())                                              # king post
    pin = px(1, 1, "steel", 1, 2, 2) if False else px(2, 1, "steel", 1)
    t.box((5, 11, 4), (6, 16, 9), skin(-1), west=skin(-1) + pin)                        # cheek plates
    t.box((10, 11, 4), (11, 16, 9), skin(-1), east=skin(-1) + pin)
    n = 2 if fast else 1                                                                # tier bands round the boom, near the elbow
    band = ("stencil", 0)
    east = skin() + Paint(lambda f: [f.rect(f.w - 3 - 2 * k, 0, 1, f.h, band) for k in range(n)] and None)
    west = skin() + Paint(lambda f: [f.rect(2 + 2 * k, 0, 1, f.h, band) for k in range(n)] and None)
    top = skin() + Paint(lambda f: [f.rect(0, 2 + 2 * k, f.w, 1, band) for k in range(n)] and None)
    with t.rotated("x", 22.5, (8, 13.5, 6.5)):                                          # boom
        t.box((6, 12, -6), (10, 15, 7), skin(), west=west, east=east, up=top)
        t.box((7, 15, -5), (9, 16, 2), flat("charcoal", 1), up=ram_paint(0) + Paint(lambda f: f.rect(0, 0, f.w, 3, T("steel", 1))))  # stick ram
    stick = skin() + (Paint(lambda f: f.rect(0, f.h - 3, f.w, 3, T("steel", 0))) if fast else px(0, 1, "steel", 0))
    with t.rotated("x", 22.5, (8, 18, -5)):                                             # stick
        t.box((7, 11, -7), (9, 20, -4), stick)
    if fast:
        for x in (5, 10):
            with t.rotated("x", -16, (8, 7, 3)):                                        # twin boom rams
                t.box((x, 7, 2), (x + 1, 15, 4), ram_paint(4))
    else:
        with t.rotated("x", -16, (8, 7, 3)):                                            # boom ram
            t.box((7, 6, 2), (9, 15, 4), ram_paint(4))
    t.box((6, 10, -11), (10, 12, -5), dark())                                           # grab head
    jaw = bare(-1, True) + Paint(lambda f: f.rect(0, f.h - 1, f.w, 1, T("steel", 1)))
    t.box((6, 6, -11), (10, 10, -9), jaw, up=flat("steel", -1), down=flat("steel", 0))  # jaws
    t.box((6, 6, -7), (10, 10, -5), jaw, up=flat("steel", -1), down=flat("steel", 0))
    return m


def models():
    return [handler("inserter"), handler("fast-inserter", True)]
