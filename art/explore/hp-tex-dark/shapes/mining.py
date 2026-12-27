"""Mining: a continuous-flight-auger drilling rig. Ore leaves to the north.
Mast and auger to the east, machine house down the west."""
from .common import FL, Model, anim


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    b.box((4, 0, 2), (16, 8, 94), "skid")
    b.box((80, 0, 2), (92, 8, 94), "skid")
    b.box((16, 4, 2), (80, 8, 94), "deck")
    b.box((6, 8, 32), (42, 44, 76), "house")
    for x, z in ((8, 36), (36, 36), (8, 70), (36, 70)):
        b.box((x, 44, z), (x + 4, 48, z + 4), "lug")
    b.box((6, 8, 76), (38, 28, 92), "cab")                      # control cab, lower half
    for lo, hi in (((6, 28, 76), (38, 36, 88)), ((6, 36, 76), (38, 44, 82))):
        b.box(lo, hi, "cab_glazed")                             # stepped sides under the screen
    with b.rotated("x", -35, (22, 28, 91)):
        b.box((8, 28, 90), (36, 48, 92), "windscreen")
    b.box((50, 8, 14), (78, 14, 42), "collar")
    for x in (48, 72):
        b.box((x, 8, 24), (x + 8, 120, 32), "mast_leg")
    b.box((44, 120, 20), (84, 128, 36), "crown_block")
    for x in (50, 74):
        with b.rotated("x", -30, (x + 2, 104, 30)):
            b.box((x, -4, 28), (x + 4, 104, 32), "backstay")
    b.box((56, 8, 2), (72, 10, 14), "spoil_lip")
    b.box((56, 10, 2), (58, 14, 14), "spoil_side")
    b.box((70, 10, 2), (72, 14, 14), "spoil_side")
    b.cyl((54, 18, 72), 8, 20, "cable_reel", axis="x")
    b.box((52, 8, 66), (54, 20, 78), "reel_bracket")
    b.box((74, 8, 66), (76, 20, 78), "reel_bracket")
    b.box((90, 8, 44), (92, 18, 92), "railing", only=FL)
    sheave = m.part("sheave", anim=anim("spin", (64, 128, 28), (1, 0, 0), "work", scale=90))
    sheave.cyl((62, 128, 28), 6, 4, "sheave", axis="x")
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=56, rate=.1, wave="tri"))
    head.box((54, 88, 18), (74, 104, 38), "drill_head")
    head.box((58, 104, 22), (70, 110, 34), "head_motor")
    auger = m.part("auger", parent="head", anim=anim("spin", (64, 0, 28), (0, 1, 0), "work", scale=180))
    auger.cyl((64, 12, 28), 6, 76, "auger")
    return m


def models():
    return [drill()]
