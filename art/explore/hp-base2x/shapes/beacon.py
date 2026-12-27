"""Beacon: a surveillance radar head on an equipment shelter."""
from .common import Model, anim


def beacon():
    m = Model("beacon", (3, 3), "none", pose={"work": 1.5})
    b = m.part("body")
    b.box((2, 0, 2), (94, 6, 94), "plinth")
    b.box((8, 6, 16), (88, 34, 80), "shelter")
    for x in (12, 68):
        b.box((x, 34, 20), (x + 16, 44, 36), "condenser")
    b.cyl((48, 34, 48), 12, 28, "neck")
    b.cyl((48, 62, 48), 14, 2, "bearing")
    for i, x in enumerate((12, 68)):
        r = m.part("fan%d" % i, anim=anim("spin", (x + 8, 0, 28), (0, 1, 0), "work", scale=150))
        r.box((x + 2, 44, 22), (x + 14, 46, 34), "fan", only=("up",))
    s = m.part("scanner", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=30))
    s.box((36, 64, 46), (60, 88, 50), "scanner")
    s.box((12, 64, 46), (36, 88, 50), "scanner", rot=("y", 22.5, (36, 76, 48)))
    s.box((60, 64, 46), (84, 88, 50), "scanner", rot=("y", -22.5, (60, 76, 48)))
    s.box((46, 72, 50), (50, 76, 66), "feed_boom")
    s.box((44, 70, 66), (52, 78, 72), "horn")
    s.box((46, 64, 38), (50, 72, 46), "back_frame")
    s.box((46, 88, 46), (50, 92, 50), "lamp_post")
    b.box((76, 34, 68), (78, 54, 70), "aerial")
    b.box((32, 34, 52), (36, 38, 76), "cable_trunk")
    m.part("lamp", parent="scanner").box((46, 92, 46), (50, 96, 50), "lamp", glow=True)
    return m


def models():
    return [beacon()]
