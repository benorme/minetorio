"""The owner's pictures: python3 art/explore/fp-made-ground/look/sheets.py all | landfill | platform"""
import sys
from world import *                                              # noqa: F403

SH = OUT / "sheets"
SH.mkdir(exist_ok=True)
INK, BAR = (232, 233, 234), 54


def panels(rows, name, w, h):
    G = 10
    n = len(rows[0])
    im = Image.new("RGB", (n * w + (n - 1) * G, len(rows) * (h + BAR) + (len(rows) - 1) * G), (24, 25, 27))
    for j, r in enumerate(rows):
        for i, (cap, pic) in enumerate(r):
            x, y = i * (w + G), j * (h + BAR + G)
            P.text(im, (x + 14, y + BAR // 2), cap, 28, INK, "lm", w - 28)
            im.paste(pic, (x, y + BAR))
    P.save(im, SH / name)
    print(SH / name, im.size)


what = sys.argv[1]
if what == "all":
    lib = load()
    W, H = 900, 800
    row = []
    for n, below, cap in (("landfill", "water", "Landfill, in a lake"), ("foundation", "lava", "Foundation, in lava"), ("ice-platform", "icesea", "Ice platform, on the ice sea"),
                          ("space-platform-foundation", "space", "Space platform foundation, over nothing")):
        kind = lambda x, z: n if x < 20 and z < 18 and not (x >= 17 and z >= 16) and x >= 2 and z >= 2 else below                      # noqa: E731
        w = World(lib, kind, (24, 24), (), [(18.2, 14.9)], margin=16)
        row.append((cap, w.eye((20.6, 3.0, 19.0), -40, -23, W, H, 60, SPACE if below == "space" else P.SKY)))
    panels([row], "all.png", W, H)
elif what == "landfill":
    import fill as F
    w = F.scene(2)
    a = w.eye((37, 26, 41.5), -34, -36, 1400, 800, 62)
    b = w.eye((8.2, 1.6, 22.2), 62, -9, 1400, 800)
    c = w.eye((12.0, 2.2, 34.5), 20, -16, 1400, 800)
    d = w.eye((33.5, 2.0, 6.2), 235, -18, 1400, 800)
    panels([[("Landfill from above: grass to the north and east, a lake to the south and west", a), ("At eye level", b)],
            [("From the water, whose surface is where Minecraft puts it", c), ("Where it meets grass", d)]], "landfill.png", 1400, 800)
else:
    import plat as Q
    w = World(Q.lib, Q.kind, (46, 46), Q.items, Q.people)
    O = Q.O
    a = w.eye((25.5 + O, 19, 33 + O), -34, -30, 1400, 800, 62, SPACE)
    b = w.eye((17.7 + O, 1.7, 25.3 + O), 34, -13, 1400, 800, 70, SPACE)
    c = w.eye((24.6 + O, 4.2, 28.5 + O), -30, -14, 1400, 800, 62, SPACE)
    d = w.eye((23 + O, -9, 33 + O), -30, 16, 1400, 800, 62, SPACE)
    panels([[("Space platform with the hub, cargo bays, thrusters and collectors", a), ("At eye level, on the edge", b)],
            [("From just outside", c), ("From below", d)]], "platform.png", 1400, 800)
