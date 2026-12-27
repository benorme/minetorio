"""Fluids: clad process pipe on sleepers, and a welded vertical storage tank."""
from .common import FL, Model, anim

Y, R = 12, 6


def tube(p, a0, a1, axis):
    if axis == "z":
        p.box((10, 6, a0), (22, 16, a1), "tube", only=("up", "east", "west"))
        p.box((12, 16, a0), (20, 18, a1), "tube_top", only=("up", "east", "west"))
    else:
        p.box((a0, 6, 10), (a1, 16, 22), "tube", only=("up", "north", "south"))
        p.box((a0, 16, 12), (a1, 18, 20), "tube_top", only=("up", "north", "south"))


def flange(p, side):
    lo, hi, inward = {"north": ((8, 4, 0), (24, 20, 2), "south"), "south": ((8, 4, 30), (24, 20, 32), "north"),
                      "west": ((0, 4, 8), (2, 20, 24), "east"), "east": ((30, 4, 8), (32, 20, 24), "west")}[side]
    faces = ("up", "east", "west") if side in ("north", "south") else ("up", "north", "south")
    p.box(lo, hi, "flange", only=faces + (inward,))


def pipe():
    m = Model("pipe", (1, 1), "pipe")
    straight_ns, straight_ew = [5, 1, 4], [10, 2, 8]
    other = [c for c in range(16) if c not in straight_ns + straight_ew]
    p = m.part("run_ns", shapes=straight_ns)
    tube(p, 8, 24, "z")
    p.box((8, 0, 12), (24, 6, 20), "sleeper", only=FL)
    p = m.part("run_ew", shapes=straight_ew)
    tube(p, 8, 24, "x")
    p.box((12, 0, 8), (20, 6, 24), "sleeper", only=FL)
    p = m.part("fitting", shapes=other)
    for lo, hi in (((10, 6, 12), (22, 18, 20)), ((12, 6, 10), (20, 18, 22))):
        p.box(lo, hi, "hub", only=FL)
    p.box((10, 0, 10), (22, 6, 22), "sleeper", only=FL[:4])
    ends = {"north": (0, 8, "z"), "south": (24, 32, "z"), "west": (0, 8, "x"), "east": (24, 32, "x")}

    def arm(p, side):
        tube(p, *ends[side])
        flange(p, side)
    m.connect(None, arm)
    return m


def tank():
    m = Model("storage-tank", (3, 3), "none", pose={"progress": .6})
    b = m.part("body")
    b.box((2, 0, 2), (94, 4, 94), "foundation")
    b.cyl((48, 4, 48), 44, 56, "shell")
    b.cyl((48, 60, 48), 38, 4, "roof")
    b.cyl((48, 64, 48), 22, 4, "roof_centre")
    b.box((46, 68, 46), (52, 72, 52), "vent")
    b.box((54, 12, 92), (60, 58, 94), "gauge_board")
    b.box((36, 4, 93), (46, 86, 94), "ladder", only=("north", "south"), solid=False)
    for lo, hi in (((20, 64, 82), (76, 81, 83)), ((20, 64, 14), (76, 81, 15))):       # handrails at true height
        b.box(lo, hi, "railing", only=("north", "south", "up"), solid=False)
    for c, axis, lo, hi in (((16, Y, 0), "z", (8, 4, 0), (24, 20, 2)), ((80, Y, 76), "z", (72, 4, 94), (88, 20, 96)),
                            ((0, Y, 16), "x", (0, 4, 8), (2, 20, 24)), ((76, Y, 80), "x", (94, 4, 72), (96, 20, 88))):
        b.cyl(c, R, 20, "port_stub", axis=axis, only=FL)
        b.box(lo, hi, "port_flange", only=FL)
    for x, z in ((14, 10), (78, 84), (8, 14), (84, 78)):
        b.box((x, 18, z), (x + 4, 22, z + 4), "valve_stem")
        b.box((x - 2, 22, z - 2), (x + 6, 24, z + 6), "handwheel")
    mark = m.part("gauge", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=36))
    mark.box((52, 16, 94), (62, 20, 96), "gauge_pointer")
    return m


def models():
    return [pipe(), tank()]
