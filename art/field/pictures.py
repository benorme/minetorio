"""What each kind of picture on a sheet shows. A picture is name(lib, w, ...), and gives an image `w` wide."""
import math
from PIL import Image
from items import ITEMS
from scene import Scene, from_save, labelled


def stack(*ims, gap=8):
    out, y = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims) + gap * (len(ims) - 1)), (24, 26, 28)), 0
    for im in ims:
        out.paste(im, (0, y))
        y += im.height + gap
    return out


# ---- trees ------------------------------------------------------------------------------
STAGE = ("in leaf", "thinning", "nearly gone", "bare")


def tree(lib, key, w, ground="grass_block_top", stages=True, tall=7):
    """One of a kind beside a player, and under it the four stages. `tall` is its height in blocks."""
    middle = 8 * ITEMS[key]["footprint"][0]
    across = max(abs(p[0] + a * u[0] + b * v[0] - middle) for p, u, v, qw, qh, *_ in lib.mesh(lib.get(key)) for a in (0, qw) for b in (0, qh)) / 8
    s = Scene(lib).ground(lambda x, z: ground, -40, -48, 40, 16)
    s.put(key, 0, 0, direction=1, scale=1).person(-across / 2 - .35, .3)
    d = max(tall * .5, across * .8 + .6) + across * .3
    big = s.eye(w, round(w * .74), (-.3, 1.62, d), 0, math.degrees(math.atan2(tall * .5 - 1.7, d * 2)), 62)
    if not stages:
        return big
    s = Scene(lib).ground(lambda x, z: ground, -40, -40, 40, 16)
    step, h = min(across, 3.3) + .35, round(w * .42)
    view = max(4 * step + .3, tall / 2 * 1.32 * w / h)          # tiles from side to side
    step = max(step, view / 4.4)
    for i in range(4):
        s.put(key, (i - 1.5) * step, 0, i, direction=3 + i, scale=1)
    small = s.eye(w, h, (0, tall * .4, 14), 0, 0, math.degrees(2 * math.atan(view * h / w / 28)), far=99)
    return stack(big, labelled(small, [(w / 2 + (i - 1.5) * step / view * w, small.height - 24, n) for i, n in enumerate(STAGE)], 30))


def near_and_far(lib, w, keys, ground="grass_block_top"):
    """The same trees at the distance where the game changes over, first the near version and then the far one."""
    out = []
    for far, words in ((999, "near version, seen from 28 tiles (56 blocks) away: %d quads for %d trees"), (0, "far version from the same place: %d quads for %d trees")):
        s = Scene(lib).ground(lambda x, z: ground, -56, -40, 56, 40)
        for i, k in enumerate(keys):
            s.put(k, (i - (len(keys) - 1) / 2) * 3.6, 0, scale=1)
        im = s.eye(w, 460, (0, 4.4, 28), 0, 0, 11.7, far)
        out.append(labelled(im, [(w / 2, 26, words % (s.drawn, len(keys)))], 26))
    return stack(*out)


def place(lib, w, surface, at, reach, eye, yaw, pitch, h=1250, fov=70, far=28, kinds=("tree",), person=None, blocks=None, clear=0, words="trees"):
    """A place in the save, as its own trees and rocks stand there. `clear` keeps the nearest things off the viewer's nose."""
    s = from_save(lib, surface, *at, reach, kinds, blocks)
    s.things = [t for t in s.things if math.hypot(t[1] - eye[0], t[2] - eye[2]) > clear]
    if person:
        s.person(*person)
    return labelled(s.eye(w, h, eye, yaw, pitch, fov, far), [(w / 2, 28, "{:,} {} here, {:,} quads drawn".format(len(s.things), words, s.drawn))], 26)


def among_machines(lib, w):
    """Trees round a small works."""
    s = Scene(lib).ground(lambda x, z: "coarse_dirt" if abs(x) < 7 and -7 < z < 1 else "grass_block_top", -56, -72, 56, 24)
    for k, x, z, d in (("assembling-machine-2", -4.5, -3.5, 0), ("assembling-machine-2", -.5, -3.5, 0), ("steel-furnace", 3, -3, 0), ("steel-furnace", 5.5, -3, 0), ("medium-electric-pole", 1.5, -1.5, 0),
                       ("big-electric-pole", 9, -7, 0), ("big-electric-pole", -11, -9, 0), ("storage-tank", -8.5, -4.5, 0), ("boiler", 4.5, -6.5, 0)):
        s.put(k, x, z, 0, d)
    for x in range(-7, 8):
        s.put("transport-belt", x + .5, -.5, 0, 4)
    for x in (-4.5, -.5):
        s.put("inserter", x, -1.5, 0, 0)
    for k, x, z, st in (("tree-01", -10.5, .4, 0), ("tree-07", -13, -5, 0), ("tree-07", -14.5, -9, 0), ("tree-04", 8.3, .2, 0), ("tree-08", 11.5, -4, 0), ("tree-08-red", 13, -8, 0), ("tree-05", -6.6, 2.4, 0),
                        ("tree-01", 1, -9.6, 0), ("tree-07", -2.6, -8, 0), ("tree-03", 3.2, -10.5, 0), ("tree-02", -6, -10, 0), ("tree-07", 7, -10.5, 2), ("dead-grey-trunk", 8, 3.2, 0), ("tree-01", 14, -1, 2),
                        ("tree-04", -17, -3, 0), ("tree-08", -3.5, -13, 0), ("tree-02-red", 11, -12, 0), ("tree-01", 4.5, -14, 3), ("tree-07", -9, -13, 0), ("tree-07", 17, -11, 0), ("tree-07", 0, -17, 0), ("tree-01", -15, -13, 0),
                        ("tree-07", 1.6, -8.2, 0), ("tree-08", 5.6, -9.4, 0), ("tree-04", -10, -9, 0)):
        s.put(k, x, z, st)
    s.person(-2.6, .9)
    return s.eye(w, 1200, (.2, 2.2, 8), -1, 7, 52)


PICTURES = {f.__name__: f for f in (tree, near_and_far, place, among_machines)}
