"""The four grounds side by side at an edge, each over its own drop, a player on each.
    python3 art/explore/fp-made-ground/look/edges.py [iso|eye]"""
import sys
from world import *                                              # noqa: F403

lib = load()
names = ["landfill", "foundation", "ice-platform", "space-platform-foundation"]
below = ["water", "lava", "icesea", "space"]


def one(i):
    n, b = names[i], below[i]
    def kind(x, z):
        return n if 2 <= x < 10 and 2 <= z < 8 and not (x >= 7 and z >= 6) else b if -8 <= x < 20 and -8 <= z < 18 else "space"
    return World(lib, kind, (12, 10), (), [(8.1, 5.2)], margin=8)


if __name__ == "__main__":
    what = sys.argv[1:] or ["iso"]
    W, H = 900, 620
    if "iso" in what:
        im = Image.new("RGB", (2 * W, 2 * H))
        for i in range(4):
            im.paste(label(one(i).iso(2, (7, 6.6), W, H, sky=SPACE), names[i]), (i % 2 * W, i // 2 * H))
        im.save(OUT / "look-edges-iso.png")
    if "eye" in what:
        im = Image.new("RGB", (2 * W, 2 * H))
        for i in range(4):
            im.paste(label(one(i).eye((11.5, 3.0, 9.6), -48, -24, W, H, sky=SPACE if i == 3 else P.SKY), names[i]), (i % 2 * W, i // 2 * H))
        im.save(OUT / "look-edges-eye.png")
