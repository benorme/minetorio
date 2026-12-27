"""Furnaces: a masonry shaft kiln, then an electric arc furnace. The mouth is
to the south."""
from .common import Model, anim


def stone():
    m = Model("stone-furnace", (2, 2), "none", pose={"work": .3})
    b = m.part("body")
    b.box((4, 0, 4), (60, 28, 56), "hearth_core")               # its south face is the back of the mouth
    for lo, hi in (((4, 0, 56), (22, 28, 60)), ((42, 0, 56), (60, 28, 60)), ((22, 0, 56), (42, 8, 60)), ((22, 24, 56), (42, 28, 60))):
        b.box(lo, hi, "hearth")                                 # built round the mouth
    for x in (22, 38):
        b.box((x, 20, 56), (x + 4, 24, 60), "arch")
    b.box((20, 4, 60), (44, 8, 64), "lip")
    b.box((8, 8, 60), (20, 24, 62), "door")
    b.box((10, 28, 10), (54, 52, 54), "casing")
    b.box((18, 52, 14), (46, 60, 42), "hood")
    b.box((26, 60, 22), (38, 88, 34), "stack")
    b.box((24, 82, 20), (40, 84, 36), "cap_ring")
    with b.rotated("z", 45, (54, 30, 28)):
        b.box((52, 28, 20), (66, 30, 36), "chute")
        b.box((52, 30, 20), (66, 34, 22), "chute_side")
        b.box((52, 30, 34), (66, 34, 36), "chute_side")
    return m


def electric():
    m = Model("electric-furnace", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    b.box((2, 0, 2), (94, 4, 94), "foundation")
    b.box((14, 4, 26), (82, 14, 94), "platform")                # tilting platform
    for x in (20, 68):
        b.box((x, 4, 22), (x + 8, 10, 26), "rocker")
    b.cyl((48, 14, 60), 32, 28, "shell")
    b.cyl((48, 42, 60), 28, 4, "roof_ring")
    b.cyl((48, 46, 60), 16, 4, "roof_centre")
    b.box((28, 4, 6), (36, 68, 18), "gantry")
    b.box((60, 4, 6), (68, 68, 18), "gantry")
    b.box((28, 68, 6), (68, 76, 18), "gantry_beam")
    b.box((70, 4, 4), (94, 44, 20), "transformer")
    for x in (74, 82, 90):
        b.box((x - 2, 44, 8), (x + 2, 52, 12), "bushing")
    for x, deg, top in ((74, 15, 76), (82, 30, 80)):
        with b.rotated("z", deg, (x, 52, 10)):
            b.box((x - 2, 52, 8), (x + 2, top, 12), "cable")
    b.box((42, 20, 92), (54, 28, 96), "tap_spout")
    for i, (x, z) in enumerate(((34, 62), (56, 62), (46, 48))):
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, rate=.7 + .2 * i, wave="tri"))
        e.box((x, 46, z), (x + 6, 78, z + 6), "electrode")
        e.box((x, 76, 18), (x + 6, 80, z - 2), "electrode_arm")
        e.box((x - 2, 74, z - 2), (x + 8, 82, z + 8), "clamp")
    return m


def models():
    return [stone(), electric()]
