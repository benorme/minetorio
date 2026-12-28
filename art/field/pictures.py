"""What each kind of picture on a sheet shows. A picture is name(lib, w, ...), and gives an image `w` wide."""
import math
from PIL import Image
from items import ITEMS
from painters import h01, noise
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
            s.put(k, (i - (len(keys) - 1) / 2) * 3.45, 0, scale=1)
        im = s.eye(w, 460, (0, 4.4, 28), 0, 0, 11.7, far)
        out.append(labelled(im, [(w / 2, 26, words % (s.drawn, len(keys)))], 26))
    return stack(*out)


def place(lib, w, surface, at, reach, eye, yaw, pitch, h=1250, fov=70, far=28, kinds=("tree",), person=None, blocks=None, clear=0, words="trees", ore=False):
    """A place in the save, as its own trees and rocks stand there. `clear` keeps the nearest things off the viewer's nose."""
    s = from_save(lib, surface, *at, reach, kinds, blocks, ore)
    s.things = [t for t in s.things if math.hypot(t[1] - eye[0], t[2] - eye[2]) > clear]
    if person:
        s.person(*person)
    im = s.eye(w, h, eye, yaw, pitch, fov, far)
    said = "{:,} {} here, {:,} quads drawn".format(len(s.things), words, s.drawn)
    if ore:
        said = "{:,} tiles of ore: {:,} quads for the ground, {:,} for lumps and trees".format(*s.level, s.drawn)
    return labelled(im, [(w / 2, 28, said)], 26)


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


# ---- ores -------------------------------------------------------------------------------
def patch(key, cx, cz, r, seed=0, squash=.8):
    """A patch of ore as they lie in the world: rich in the middle, thinning outward."""
    out = {}
    for z in range(math.floor(cz - r - 2), math.ceil(cz + r + 2)):
        for x in range(math.floor(cx - r - 2), math.ceil(cx + r + 2)):
            d = math.hypot(x + .5 - cx, (z + .5 - cz) / squash) / r + (noise(x, z, 4, seed) - .5) * .5
            if d < 1:
                out[x, z] = "%s/%d" % (key, min(5, int((1 - d) * 11)))
    return out


def ore(lib, key, w, ground="grass_block_top"):
    """One ore: a patch at eye height beside a player, from above, and the six steps."""
    s = Scene(lib).ground(lambda x, z: ground, -48, -48, 48, 16)
    s.ore(patch(key, 0, -4.2, 8, 3))
    s.person(-1.5, -1.3)
    a = s.eye(w, round(w * .56), (0, 1.62, 1.6), 0, -13, 60)
    b = s.eye(w, round(w * .56), (0, 22, 2.6), 0, -58, 47, lumps=99)
    s = Scene(lib).ground(lambda x, z: ground, -16, -16, 24, 16)
    s.ore({(x, z): "%s/%d" % (key, max(0, min(5, 5 - (x + 9) // 3))) for x in range(-13, 13) for z in range(-6, 6)})
    c = s.eye(w, round(w * .2), (0, 60, .1), 0, -89.8, 7.1, lumps=99)
    return stack(a, b, labelled(c, [(w * (.105 + .158 * i), c.height - 22, n) for i, n in enumerate(("rich", "good", "fair", "thin", "poor", "nearly gone"))], 24))


def well(lib, key, w, ground="grass_block_top", tapped=None):
    """A well beside a player, and from above; `tapped`: with the pumpjack on another."""
    s = Scene(lib).ground(lambda x, z: ground, -48, -48, 48, 16)
    s.put(key, 0, 0, direction=0).person(-2.3, .2)
    a = s.eye(w, round(w * .6), (-.2, 1.62, 3.9), 0, -14, 56)
    b = s.eye(w, round(w * .5), (0, 11, 1.8), 0, -72, 42)
    return stack(a, b)


def side_by_side(lib, w, keys, names, ground="grass_block_top"):
    """Every ore on one ground: in a row from above, rich and below that thin, then each at eye height from the same place."""
    n, step, h = len(keys), 9, round(w * .21)
    s = Scene(lib).ground(lambda x, z: ground, -64, -48, 64, 24)
    for i, k in enumerate(keys):
        x0 = i * step - n * step // 2 + 1
        s.ore({(x0 + a, b): "%s/%d" % (k, 5 if b < -4 else 2) for a in range(step - 2) for b in range(-12, 3)})
    across = n * step + 1                           # tiles from side to side, seen from 65 tiles up
    top = s.eye(w, h, (0, 130, -4.6), 0, -89.8, 2 * math.degrees(math.atan(across * h / w / 2 / 65)), lumps=199)
    labelled(top, [((i + .5) * w / n, 26, t) for i, t in enumerate(names)], 30)
    cw, ch = w // 4, w // 7
    out = Image.new("RGB", (w, n // 4 * ch))
    for i, k in enumerate(keys):
        s = Scene(lib).ground(lambda x, z: ground, -48, -48, 48, 16)
        s.ore(patch(k, 0, -5, 9, 3))
        im = s.eye(cw - 4, ch - 4, (0, 1.62, 1.5), 0, -11, 50, lumps=24)
        out.paste(labelled(im, [(cw / 2, 26, names[i])], 30), (i % 4 * cw, i // 4 * ch))
    return stack(top, out)


def mine(lib, w):
    """Drills at work on iron and copper, with stone and coal beside, and pumpjacks on oil."""
    s = Scene(lib).ground(lambda x, z: "grass_block_top", -64, -72, 64, 24)
    built = set()

    def on(key, x, z, d=0, shape=0, pose=None):
        fw, fh = ITEMS[key]["footprint"]
        if (d // 4) % 2:
            fw, fh = fh, fw
        s.put(key, x + fw / 2, z + fh / 2, shape, d, pose=pose)
        if key != "transport-belt":
            built.update((x + i, z + j) for i in range(fw) for j in range(fh))
    for i in range(4):
        on("electric-mining-drill", -11 + 3 * i, -9, 8)
        on("electric-mining-drill", -11 + 3 * i, -5, 0)
    for x in range(-12, 12):
        on("transport-belt", x, -6, 4)
        built.add((x, -6))
    for x in (-8, -2):
        on("medium-electric-pole", x + (x == -2) * 0, -10, 0)
    on("pumpjack", 13, -8)
    s.put("crude-oil", 14.5, -6.5, 0, 0)
    s.put("crude-oil", 9.5, -13, 0, 0)
    on("big-electric-pole", 4, -10)
    ore = {**patch("iron-ore", -6, -4.4, 9.5, 5), **patch("copper-ore", 7.5, -21, 8, 9), **patch("coal", -20, -13, 8, 4), **patch("stone", 4.5, -1.5, 3.6, 6)}
    s.ore(ore, built)
    for k, x, z, st in (("tree-07", -16, -20, 0), ("tree-07", -13, -22, 0), ("tree-01", -8, -20, 0), ("tree-04", 0, -17, 0), ("tree-08", 19, -13, 0), ("tree-01", 21, -5, 1), ("tree-07", 15, -23, 0), ("tree-07", 18, -27, 0), ("tree-04", -1, -27, 0), ("tree-01", -24, -24, 0),
                        ("tree-08", -5, -26, 0), ("tree-02", 24, -20, 0), ("tree-05", 18, -1.6, 0)):
        s.put(k, x, z, st)
    s.person(.4, -1.6)
    a = s.eye(w, 1250, (1.5, 3.2, 6.6), -4, -4, 58, lumps=26)
    b = s.eye(w, 1250, (1, 34, 7), 0, -51, 58, lumps=20)
    return stack(a, b)


# ---- what attacks -----------------------------------------------------------------------
def heath(x, z):
    """Worn grass with bare earth in it."""
    return "coarse_dirt" if noise(x, z, 6, 11) + .35 * noise(x, z, 2, 5) > .78 else "grass_block_top"


def about(lib, key, w, h, az, el, size, fov=38, pose=None, person=True, ground=heath, up=.42, back=1.75):
    """A thing seen from `az` degrees round (0 is its front) and `el` above the ground, with a player at its side."""
    s = Scene(lib).ground(ground, -48, -48, 48, 48)
    s.put(key, 0, 0, 0, 0, 1, pose)
    a, e = math.radians(az), math.radians(el)
    if person:
        r = size * .5 + .55
        s.person(math.cos(a) * r, math.sin(a) * r)
    d = size * back + 1.1
    x, z, y = math.sin(a) * d * math.cos(e), -math.cos(a) * d * math.cos(e), 2 * d * math.sin(e) + up * size
    return s.eye(w, h, (x, y, z), math.degrees(math.atan2(-x, z)), -math.degrees(math.atan2(y - up * size, 2 * math.hypot(x, z))), fov, 99)


def beside(*ims, gap=6):
    out, x = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), max(i.height for i in ims)), (24, 26, 28)), 0
    for im in ims:
        out.paste(im, (x, 0))
        x += im.width + gap
    return out


def creature(lib, key, w, size=1.2, up=.42, ground="heath"):
    """One creature beside a player, and under it from the front, the side and above."""
    at = heath if ground == "heath" else lambda x, z: ground
    third = (w - 12) // 3
    return stack(about(lib, key, w, round(w * .62), 38, 13, size, ground=at, up=up),
                 beside(*(about(lib, key, third, round(third * .78), az, el, size, 42, person=False, ground=at, up=up) for az, el in ((0, 9), (90, 7), (30, 62)))), gap=6)


def sizes(lib, w, keys, names, steps, h=620, fov=20, turn=5, ground="heath"):
    """All sizes of one kind in a row on one ground, beside a player."""
    s = Scene(lib).ground(heath if ground == "heath" else lambda x, z: ground, -56, -48, 56, 40)
    across, spots, x = sum(steps), [], -sum(steps) / 2
    s.person(x - .5, 0)
    for k, step in zip(keys, steps):
        s.put(k, x + step / 2, 0, 0, turn, 1)
        spots.append(x + step / 2)
        x += step
    view = across + 2.4
    d = view / 2 / math.tan(math.radians(fov / 2)) / (w / h)
    im = s.eye(w, h, (0, 2.2, d), 0, -1.5, fov, 999)
    return labelled(im, [(w / 2 + p / view * w, h - 24, n) for p, n in zip(spots, names)], 26)


def outlines(lib, w, rows, h=270, dist=30, view=27):
    """Only the outline, from 60 blocks away: what a player at the wall has to know them by. `rows` is [(name, key, step)]."""
    out = []
    for far, words in ((999, "near version"), (0, "far version")):
        for turn in (6, 8):
            s = Scene(lib)
            x = -sum(r[2] for r in rows) / 2
            spots = []
            for name, k, step in rows:
                s.put(k, x + step / 2, 0, 0, turn, 1)
                spots.append((x + step / 2, name))
                x += step
            fov = 2 * math.degrees(math.atan(view / 2 / dist * h / w))
            im = s.eye(w, h, (0, 2.1, dist), 0, 0, fov, far).convert("RGB")
            sky = im.getpixel((2, 2))
            px = im.load()
            for j in range(h):
                for i in range(w):
                    px[i, j] = (206, 209, 211) if px[i, j] == sky else (22, 23, 25)
            out.append(labelled(im, [(110, 22, words)] + [(w / 2 + p / view * w, 22, n) for p, n in spots], 20))
    return stack(*out, gap=4)


def poses(lib, w, rows, h=300):
    """Strips of one creature: `rows` is [(key, size, from where, how high, [(words, pose)])]."""
    out = []
    for key, size, az, el, steps in rows:
        cw = (w - 6 * (len(steps) - 1)) // len(steps)
        out.append(beside(*(labelled(about(lib, key, cw, h, az, el, size, 34, pose, False), [(cw / 2, 20, t)], 20) for t, pose in steps)))
    return stack(*out, gap=6)


def swarm(lib, w, count=260, h=1300):
    """An attack as it comes to the wall: each creature in its own step, near ones near and far ones far."""
    s = Scene(lib).ground(heath, -96, -120, 96, 24)
    joined = 10                                     # a wall that goes on to the left and the right
    for x in range(-34, 34):
        for z in (-1, -2):
            s.put("stone-wall", x + .5, z + .5, joined, 0)
    for x in range(-29, 29, 7):
        s.put("gun-turret" if x % 2 else "laser-turret", x + 1, .5, 0, 0)
    kinds = [("medium-biter", .20), ("big-biter", .30), ("big-spitter", .24), ("behemoth-biter", .10), ("behemoth-spitter", .08), ("medium-spitter", .08)]
    put = []
    i = 0
    while len(put) < count and i < 9000:
        i += 1
        u, v, q, t = (h01(i, k, 77) for k in range(4))
        z = -4.5 - 62 * v ** 1.25
        x = (u - .5) * (24 + 1.15 * -z)
        for key, share in kinds:
            q -= share
            if q < 0:
                break
        r = {"m": 1.0, "b": 1.5}[key[0]] * (1.35 if key.startswith("behe") else 1)
        if any(math.hypot(x - a, z - b) < r + c for a, b, c in put):
            continue
        put.append((x, z, r))
        s.put(key, x, z, 0, 8 + round((h01(i, 9, 3) - .5) * 3 - x / 26), 1, {"travel": 9 * t, "attack": .5 if z > -7 and t > .5 else 0})
    im = s.eye(w, h, (-1.5, 12.5, 8), 0, -21, 58)
    return labelled(im, [(w / 2, 28, "%d creatures, walls and turrets: %s quads drawn" % (len(put), format(s.drawn, ",")))], 26)


def crawler(s, size, at=(0, 0), heading=0, bend=.55, wave=9, travel=0, pose=None):
    """A whole demolisher: its head at a place, the rings and the tail behind on a winding path."""
    k = {"small": .5, "medium": .75, "big": 1.0}[size]
    name = size + "-demolisher"
    lib = s.lib
    mark = ITEMS[name + "-segment"]["laid"]["at"]
    x, z = at
    s.put(name, x, z, 0, heading * 16 / math.tau, 1, {**(pose or {}), "travel": travel})
    far = (lib.model(lib.get(name))["attach"]["next"][2] / 32 - ITEMS[name]["footprint"][1] / 2)
    gone, i = 0.0, 0
    turn = lambda d: heading + bend * math.sin(d / (wave * k)) - bend * 0      # noqa: E731
    step, n = far, 40
    for i in range(n + 1):
        t = i / (n - 1)
        own = k * (.66 + .82 * min(1, (i + 2) / 6) * max(0, 1 - t) ** .8) if i < n else .64 * k
        for _ in range(8):
            a = turn(gone)
            x, z, gone = x - math.sin(a) * step / 8, z + math.cos(a) * step / 8, gone + step / 8
        key = name + ("-segment" if i < n else "-tail")
        s.put(key, x, z, 0, turn(gone) * 16 / math.tau, own / ITEMS[key]["laid"]["at"], {"travel": travel - .12 * i})
        step = own
    return s


PICTURES = {f.__name__: f for f in (tree, near_and_far, place, among_machines, ore, well, side_by_side, mine,
                                    creature, sizes, outlines, poses, swarm)}
