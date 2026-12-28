"""What each kind of picture on a sheet shows. A picture is name(lib, w, ...), and gives an image `w` wide."""
import math
from PIL import Image, ImageChops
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


def tree(lib, key, w, ground="grass_block_top", stages=True, tall=7, turn=1):
    """One of a kind beside a player, and under it its stages: all four, or those named as (stage, words). `tall` is its height in blocks."""
    shown = list(enumerate(STAGE)) if stages is True else stages
    middle = 8 * ITEMS[key]["footprint"][0]
    across = max(abs(p[0] + a * u[0] + b * v[0] - middle) for p, u, v, qw, qh, *_ in lib.mesh(lib.get(key)) for a in (0, qw) for b in (0, qh)) / 8
    s = Scene(lib).ground(lambda x, z: ground, -40, -48, 40, 16)
    s.put(key, 0, 0, direction=turn, scale=1).person(-across / 2 - .35, .3)
    d = max(tall * .5, across * .8 + .6) + across * .3
    big = s.eye(w, round(w * .74), (-.3, 1.62, d), 0, math.degrees(math.atan2(tall * .5 - 1.7, d * 2)), 62)
    if not stages:
        return big
    s = Scene(lib).ground(lambda x, z: ground, -40, -40, 40, 16)
    step, h = min(across, 3.3) + .35, round(w * .42)
    n = len(shown)
    view = max(n * step + .3, tall / 2 * 1.32 * w / h)          # tiles from side to side
    step = max(step, view / (n + .4))
    for i, (stage, _) in enumerate(shown):
        s.put(key, (i - (n - 1) / 2) * step, 0, stage, direction=3 + i, scale=1)
    small = s.eye(w, h, (0, tall * .4, 14), 0, 0, math.degrees(2 * math.atan(view * h / w / 28)), far=99)
    return stack(big, labelled(small, [(w / 2 + (i - (n - 1) / 2) * step / view * w, small.height - 24, words) for i, (_, words) in enumerate(shown)], 30))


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


# ---- the swamps of Gleba --------------------------------------------------------------------
THICK = (("cuttlepop", .020, 2), ("slipstack", .010, 1), ("funneltrunk", .012, 1), ("hairyclubnub", .014, 2), ("teflilly", .05, 0), ("lickmaw", .014, 1), ("stingfrond", .022, 1), ("boompuff", .010, 1), ("sunnycomb", .012, 1), ("water-cane", .42, 0))


def swamp(lib, w, eyes=((0, 2.6, 6, 0, 2, 66),)):
    """A stretch of Gleba about as thick as the planet's own rules make it: cane and lotus in the pools, the rest on the banks, and a few machines."""
    def wet(x, z):
        return noise(x, z, 9, 41) * .75 + noise(x, z, 4, 42) * .25 > .53 and not (abs(x) < 7 and -11 < z < 4)

    def ground(x, z):
        if wet(x, z):
            return "water_still"
        if noise(x, z, 5, 43) > .62 or any(wet(x + a, z + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            return "mud"
        return "podzol_top" if noise(x, z, 6, 44) > .62 else "moss_block"
    s = Scene(lib).ground(ground, -48, -56, 48, 24)
    for k, x, z, d in (("agricultural-tower", -3.5, -6.5, 0), ("biochamber", 2.5, -6.5, 0), ("big-electric-pole", 6, -9, 0)):
        s.put(k, x, z, 0, d)
    taken = []
    for x in range(-34, 34):
        for z in range(-40, 7):
            pool, roll = wet(x, z), h01(x, z, 45)
            if abs(x) < 7 and -10 < z < 5 or math.hypot(x, z - 6) < 3.2:
                continue
            for i, (key, share, room) in enumerate(THICK):
                if (key in ("teflilly", "water-cane")) != pool:
                    continue
                if h01(x, z, 50 + i) < share and all(math.hypot(x - a, z - b) > room + r for a, b, r in taken):
                    s.put(key, x + .5, z + .5)
                    if room:
                        taken.append((x, z, room))
                    break
    s.person(-.4, 1.2)
    out = []
    for e in eyes:
        im = s.eye(w, round(w * .5), e[:3], *e[3:])
        out.append(labelled(im, [(w / 2, 28, "{:,} plants, {:,} quads drawn, machines and all".format(len(s.things), s.drawn))], 26))
    return stack(*out)


# ---- fish -------------------------------------------------------------------------------
def fish(lib, key, w):
    """Out of the water, as big as it swims: from above, from its side, and as it is seen from the shore."""
    out = []
    for d, eye, pitch in ((4, (0, 5.2, .02), -89.9), (4, (0, 2.36, 1.35), 0), (2, (0, 4.1, .85), -46)):
        s = Scene(lib).ground(lambda x, z: "sand", -24, -24, 24, 24).put(key, 0, 0, 0, d, .5, y=16.4)
        out.append(s.eye(w // 3 - 6, w // 3 - 6, eye, 0, pitch, 24))
    im = Image.new("RGB", (w, out[0].height), (24, 26, 28))
    for i, p in enumerate(out):
        im.paste(p, (i * (w // 3 + 3), 0))
    return im


def lake(lib, w):
    """A shoal in a clear lake beside an offshore pump: from the bank, and from right above. The water is laid over the bed by its own alpha."""
    deep, out = 3, []
    shoal = [(5.6 * (h01(i, 1, 3) - .5) + 1.6 * h01(i, 5, 3), -1.4 - 6 * h01(i, 2, 3), int(16 * h01(i, 3, 3)), .5 + .9 * h01(i, 4, 3)) for i in range(26)]
    for at, yaw, pitch, fov, h in (((-.1, 6.8, 2.7), 2, -20, 54, 1150), ((.4, 6.6, -3.4), 0, -88, 52, 1100)):
        bed = Scene(lib).ground(lambda x, z: "sand", -56, -72, 56, 24)
        for x, z, d, up in shoal:
            bed.put("fish", x, z, 0, d, .5, y=up * 8)
        seen = bed.eye(w, h, at, yaw, pitch, fov)
        over = (at[0], at[1] - deep, at[2])
        water = Scene(lib).ground(lambda x, z: "water_still", -56, -72, 56, 24).eye(w, h, over, yaw, pitch, fov)
        shore = Scene(lib).ground(lambda x, z: "grass_block_top" if z >= -.5 else "water_still", -56, -72, 56, 24).put("offshore-pump", 2.2, -.2, 0, 0).person(-1.9, .5).eye(w, h, over, yaw, pitch, fov)
        dry = ImageChops.difference(shore, water).convert("L").point(lambda v: 255 * (v > 0))
        out.append(Image.composite(shore, Image.blend(seen, water, .42), dry))
    return stack(*out)


# ---- icons ------------------------------------------------------------------------------
LOADS = (("iron-ore", "coal"), ("iron-plate", "copper-plate"), ("steel-plate", "stone-brick"), ("iron-gear-wheel", "copper-cable"), ("electronic-circuit", "advanced-circuit"), ("processing-unit", "low-density-structure"),
         ("automation-science-pack", "logistic-science-pack"), ("chemical-science-pack", "military-science-pack"), ("production-science-pack", "utility-science-pack"), ("speed-module", "productivity-module-3"))


def carried(lib, w, icons):
    """Belts with their loads between machines, each thing flat on its belt and as big as the game draws it."""
    s = Scene(lib).ground(lambda x, z: "coarse_dirt" if abs(x) < 9 and z < -1 else "grass_block_top", -48, -56, 48, 24)
    half, deck = .19 * 16, 5.05                     # as DynamicRenderer has them
    for i, load in enumerate(LOADS):
        x = (i - (len(LOADS) - 1) / 2) * 1.35
        kind = ("transport-belt", "fast-transport-belt", "express-transport-belt")[i % 3]
        for z in range(-9, 4):
            s.put(kind, x, z + .5, 0, 0)
        for lane, name in zip((-.23, .23), load):
            ref = lib.add("icon/" + name, icons[name])
            for j in range(-34, 15):
                at = ((x + lane) * 16 - half, deck, (j + .5) * 4 - half)
                s.floor.append((at, (half / 16, 0, 0), (0, 0, half / 16), 32, 32, ref, (0, 0, 32, 32), False, None))
    for k, x, z in (("assembling-machine-2", -6, -11.5), ("electric-furnace", -2, -11.5), ("assembling-machine-3", 2, -11.5), ("chemical-plant", 6, -11.5), ("medium-electric-pole", 0, -9.5), ("medium-electric-pole", 8.3, -8), ("storage-tank", 11, -7)):
        s.put(k, x, z, 0, 0)
    for k, x, z in (("tree-07", -11, -14), ("tree-01", -9, -5), ("tree-04", 10.5, -14), ("tree-07", 4, -19), ("tree-08", -5, -20)):
        s.put(k, x, z)
    s.person(-7.6, .6)
    return s.eye(w, 1300, (0, 5.2, 4.6), 0, -24, 62)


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


def rock(lib, key, w, ground="grass_block_top"):
    """A rock in each of its looks: at eye height beside a player, and from above."""
    size, out, looks = max(ITEMS[key]["footprint"]), [], ITEMS[key]["laid"]["looks"]
    cw, tall = w // looks, key.startswith("vulcanus-chimney") and size == 3
    for v in range(looks):
        s = Scene(lib).ground(lambda x, z: ground, -48, -48, 48, 16)
        s.put(key, 0, 0, v, direction=0, scale=1).person(-size / 2 - .7, .5)
        a = s.eye(cw - 6, round(w * .3), (-.35, 1.62, size / 2 + 3 + size * .4), 0, 5 if tall else -5, 50 if tall else 40)
        s = Scene(lib).ground(lambda x, z: ground, -48, -48, 48, 16)
        s.put(key, 0, 0, v, direction=0, scale=1)
        out.append(stack(a, s.eye(cw - 6, round(w * .18), (0, 9 + 3 * size, size * .9 + 1.2), 0, -66, 9 + 4 * size)))
    im = Image.new("RGB", (w, out[0].height), (180, 184, 186))
    for v, o in enumerate(out):
        im.paste(o, (v * cw, 0))
    return im


HIGH = {"fulgoran-ruin-colossal": 15, "fulgoran-ruin-huge": 10, "fulgoran-ruin-attractor": 12, "crash-site-spaceship": 6.5, "fulgoran-ruin-vault": 6.5, "fulgora-sunk-ruin-medium-tall": 4.4, "crash-site-spaceship-wreck-big-2": 4.4, "crash-site-spaceship-wreck-medium-1": 4.4}


def ruin(lib, key, w, ground="dripstone_block", tall=.25):
    """A ruin in each of its looks: beside a player at eye height, from a little to the right, and from above."""
    (tw, td), out, looks = ITEMS[key]["footprint"], [], max(1, ITEMS[key]["laid"].get("looks", 1))
    cw, high = w // looks - 6, HIGH.get(key, 0)
    for v in range(looks):
        s = Scene(lib).ground(lambda x, z: ground, -64, -64, 64, 24).put(key, 0, 0, v, direction=0, scale=1).person(-tw / 2 - .35, td / 2 + .2)
        h, a, wide = round(w * (.42 if high > 6 else tall)), math.radians(24), (.92 if tw < 10 else 1.25) * tw + .4 * td + 1.7
        fov = 50 if high > 6 else 34
        far = max(wide / 2 / math.tan(math.radians(fov / 2)) * h / cw, (max(high, 2.6 if tall > .3 else 3.4) + 1.5) / 4 / math.tan(math.radians(fov / 2))) + td / 3
        a = s.eye(cw, h, (far * math.sin(a) - .35, 1.62, far * math.cos(a)), -24, math.degrees(math.atan2(max(high * .42, 1.0) - 1.62, 2 * far)), fov)
        s = Scene(lib).ground(lambda x, z: ground, -64, -64, 64, 24).put(key, 0, 0, v, direction=0, scale=1)
        up = 2 + (1.5 * max(tw, td * 1.4) + high * .55) / (1 if looks > 1 else 1.7 if tw < 12 or tw > 14 else 1.2)
        out.append(stack(a, s.eye(cw, round(w * .22), (up * .42, 2 * up * 1.3 + high * .3, up * .8), -28, -55, 21 if high < 7 else 17)))
    im = Image.new("RGB", (w, out[0].height), (180, 184, 186))
    for v, o in enumerate(out):
        im.paste(o, (v * (cw + 6), 0))
    return im


def crash(lib, w):
    """The ship and what it lost, as they lie in the save: from the ground, and from above."""
    s = from_save(lib, "1-nauvis", -22, 0, 56, ("container", "simple-entity-with-owner", "tree", "simple-entity"))
    s.person(1.2, 5.5)
    return stack(s.eye(w, round(w * .45), (-6, 3, 14), 42, 2, 42), s.eye(w, round(w * .42), (3, 30, 15), 2, -50, 50))


def salvage(lib, w):
    """The two chests by the ship."""
    s = from_save(lib, "1-nauvis", -22, 0, 56, ("container", "simple-entity-with-owner", "tree", "simple-entity"))
    s.put("crash-site-chest-1", -1.5, 8.5, 0, 14.6, 1).put("crash-site-chest-2", 1.5, 7.5, 0, 3, 1).person(.1, 6.6)
    return s.eye(w, round(w * .45), (-2.6, 2.6, 12.5), 22, -6, 40)


def embers(lib, w):
    """Hot rocks on the ground they come from, among cold ones."""
    def ground(x, z):
        n = noise(x, z, 9, 12)
        if n < .36:
            return "smooth_basalt" if noise(x, z, 5, 3) > .5 else "tuff"
        k = 32 * h01(math.floor(x * 2), math.floor(z * 2), 7)
        return "magma" if k < 4 else "netherrack" if k < 12 else "blackstone"
    s = Scene(lib).ground(ground, -64, -72, 64, 24)
    for key, x, z, v, d in (("huge-volcanic-rock-hot", -5, -4, 0, 3), ("big-volcanic-rock-hot", .5, -2.5, 1, 7), ("big-volcanic-rock-hot", 4.4, -6, 2, 1), ("huge-volcanic-rock-hot", 10, -9, 1, 12), ("big-volcanic-rock-hot", -9.5, -9, 0, 9),
                            ("huge-volcanic-rock", -13, -5, 1, 4), ("big-volcanic-rock", 8, -2.6, 0, 6), ("vulcanus-chimney", 1, -15, 0, 5), ("vulcanus-chimney-faded", -11, -19, 1, 2), ("huge-volcanic-rock-hot", 17, -17, 2, 8)):
        s.put(key, x, z, v, d, 1)
    s.person(-1.8, -.6)
    return looking(s, w, round(w * .45), (-.6, 2.7, 7.5), (.4, 1.6, -6), 36, 999)


FULGORA = (("fulgoran-dust", "dripstone_block"), ("fulgoran-dunes", "packed_mud"), ("fulgoran-sand", "packed_mud"), ("fulgoran-rock", "granite"), ("fulgoran-paving", "deepslate_tiles"), ("fulgoran-walls", "deepslate_bricks"),
           ("fulgoran-conduit", "polished_deepslate"), ("fulgoran-machinery", "weathered_copper"), ("oil-ocean", "black_terracotta"))


def fulgora(lib, w, x=0, z=0, eyes=((0, 2, 0, 0, 0, 60),), reach=64):
    """Fulgora as it is in the save, under its own sky, each time from (x, y, z, yaw, pitch, field of view)."""
    s = from_save(lib, "6-fulgora", x, z, reach, None, FULGORA)
    s.sky = (104, 88, 100, 255)
    return stack(*(s.eye(w, round(w * .5), e[:3], *e[3:]) for e in eyes))


def fallen(lib, w, h=1100):
    """A dead demolisher, every ring of it a heap on its winding way, and a living one behind; a stomper's shells in the swamp."""
    s = Scene(lib).ground(ash, -72, -72, 72, 80)
    k, x, z, gone = .5, -11.0, -4.0, 0.0
    for i in range(41):
        t = i / 39
        own = k * (.66 + .82 * min(1, (i + 2) / 6) * max(0, 1 - t) ** .8) if i < 40 else .64 * k
        a = -1.35 + .5 * math.sin(gone / 4.5)
        s.put("small-demolisher-corpse", x, z, int(3 * h01(i, 1, 90)), 16 * h01(i, 2, 90), .88 + .26 * h01(i, 3, 90))
        x, z, gone = x - math.sin(a) * own, z + math.cos(a) * own, gone + own
    crawler(s, "small", (-3, -17), -1.2, travel=1.3)
    for n, x, z, v, d in (("medium", 15, -7.5, 0, 3), ("big", 25, -14, 1, 12)):
        s.put(n + "-demolisher-corpse", x, z, v, d, 1)
    s.person(-1.5, 1.5)
    a = looking(s, w, round(h * .62), (-6, 5.5, 9), (2.2, 1.4, -5), 34, 999)
    s = Scene(lib).ground(lambda x, z: "water_still" if noise(x, z, 8, 41) > .66 else "moss_block" if noise(x, z, 7, 5) > .42 else "mud", -64, -72, 64, 24)
    for key, x, z, v, d in (("small-stomper-shell", -5.5, -3, 0, 14.5), ("medium-stomper-shell", 1.5, -6, 1, 1), ("big-stomper-shell", 11, -11, 0, 15.5)):
        s.put(key, x, z, v, d, 1)
    for i, (key, x, z) in enumerate((("cuttlepop", -13, -12), ("stingfrond", -3.5, -14), ("stingfrond", 5, -16), ("hairyclubnub", -8, -21), ("cuttlepop", 20, -20), ("slipstack", -10, -5), ("sunnycomb", 6.4, -4.4), ("teflilly", 17, -6), ("hairyclubnub", 12, -26), ("cuttlepop", 0, -27))):
        s.put(key, x, z, 0, 3 * i, 1)
    s.person(-2, .4)
    return stack(a, looking(s, w, round(h * .55), (-1.5, 3.4, 8), (2.4, 2.6, -8), 32, 999))


def stony(lib, w):
    """Rocks and cliffs beside machines: green country, Vulcanus as it is in the save, and Fulgora."""
    s = Scene(lib).ground(lambda x, z: "coarse_dirt" if abs(x) < 7 and -6 < z < 1 else "grass_block_top", -64, -72, 64, 24)
    s.cliffs(winding("cliff", "eeeneesee.", -18, -9.5))
    for k, x, z, d in (("assembling-machine-2", -4.5, -3.5, 0), ("assembling-machine-2", -.5, -3.5, 0), ("steel-furnace", 3, -3, 0), ("steel-furnace", 5.5, -3, 0), ("medium-electric-pole", 1.5, -1.5, 0), ("big-electric-pole", -10, -4, 0)):
        s.put(k, x, z, 0, d)
    for x in range(-7, 8):
        s.put("transport-belt", x + .5, -.5, 0, 4)
    for k, x, z, v in (("big-rock", 4.6, 2.4, 0), ("huge-rock", -6.6, 2.2, 1), ("big-rock", 8.4, .8, 1), ("big-rock", 11.5, -3.2, 2), ("big-rock", -12.5, -1.6, 1), ("tree-01", 13, -14, 0), ("tree-07", -8, -14, 0), ("tree-07", 1, -16, 0), ("tree-04", -14, -4.5, 0)):
        s.put(k, x, z, v)
    a = s.person(-2.6, .9).eye(w, round(w * .5), (.2, 2.2, 8), -1, 6, 54)
    s = from_save(lib, "4-vulcanus", -240, 1232, 52, ("cliff", "simple-entity"), None, True)
    for k, x, z in (("foundry", -9, 17), ("big-mining-drill", 5.5, 18.5), ("medium-electric-pole", -5.5, 18.5)):
        s.put(k, x, z, 0, 0)
    b = s.person(0, 19).eye(w, round(w * .55), (-1, 9, 34), 4, -22, 62)
    s = Scene(lib).ground(lambda x, z: "dripstone_block", -64, -72, 64, 24)
    for k, x, z, v in (("big-fulgora-rock", -7, -1, 0), ("big-fulgora-rock", 6.5, -6, 1), ("big-fulgora-rock", -11, -8, 2), ("fulgurite", 5.4, -.6, 0), ("fulgurite", -3.4, .6, 1), ("fulgurite-small", 2.6, .8, 0),
                       ("fulgurite-small", 8.6, .4, 1), ("big-fulgora-rock", 13, -12, 0), ("fulgurite", 10.5, -4, 2)):
        s.put(k, x, z, v)
    s.put("electromagnetic-plant", 0, -4, 0, 0).put("recycler", -4, -4, 0, 0)
    s.cliffs(winding("cliff-fulgora", "eeseneee.", -20, -13.5))
    c = s.person(1, 1.2).eye(w, round(w * .42), (.2, 2, 8), 0, 3, 56)
    return stack(stack(a, b), c)


def winding(name, way, x=-14, z=2.5):
    """A cliff that starts at x, z and goes as `way` says: n, e, s, w, and a full stop."""
    side = {"n": (0, -4, "north", "south"), "e": (4, 0, "east", "west"), "s": (0, 4, "south", "north"), "w": (-4, 0, "west", "east")}
    out, before = {}, "none"
    for d in way:
        i, j, to, back = side.get(d, (0, 0, "none", ""))
        out[x, z] = name, "%s-to-%s" % (before, to)
        x, z, before = x + i, z + j, back
    return out


RING = {(0, -4.95): "west-to-east", (4.95, -3.5): "west-to-south", (7, 0): "north-to-south", (4.95, 3.5): "north-to-west", (0, 4.95): "east-to-west",
        (-4.95, 3.5): "east-to-north", (-7, 0): "south-to-north", (-4.95, -3.5): "south-to-east"}


def crater(lib, key, w, ground="smooth_basalt"):
    """A crater whole, and what is left of two: at eye height from inside and from outside, and from above."""
    s = Scene(lib).ground(lambda x, z: ground, -56, -56, 56, 40)
    s.cliffs({(x, z): (key, o) for (x, z), o in RING.items()})
    s.cliffs({(x + 19, z - 2): (key, o) for (x, z), o in RING.items() if x > -1})
    s.cliffs({(-17, 1): (key, "west-to-south")}).person(-2, 1.5)
    a = s.eye(w, round(w * .42), (.4, 1.62, 1.8), 0, 3, 74)
    b = s.eye(w, round(w * .52), (4, 40, 12), 0, -61, 50)
    return stack(a, b)


def cliff(lib, key, w, ground="grass_block_top"):
    """A cliff that winds: from its low side at eye height, from above, and from its high side."""
    s = Scene(lib).ground(lambda x, z: ground, -56, -56, 56, 40)
    s.cliffs(winding(key, "eenneesse.")).person(-5, 6.4)
    a = s.eye(w, round(w * .34), (-1.5, 1.62, 12), 0, 3, 40)
    b = s.eye(w, round(w * .46), (-3, 27, 7.5), 0, -58, 44)
    c = s.eye(w, round(w * .30), (9, 1.62, -11.5), 220, 2, 40)
    return stack(stack(a, b), c)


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


def sizes(lib, w, keys, names, steps, h=620, fov=20, turn=5, ground="heath", eye=2.2):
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
    im = s.eye(w, h, (0, eye, d), 0, -1.5, fov, 999)
    return labelled(im, [(w / 2 + p / view * w, h - 24, n) for p, n in zip(spots, names)], 26)


def outlines(lib, w, rows, h=270, dist=30, view=27, turns=(6, 8), eye=2.1):
    """Only the outline, from 60 blocks away: what a player at the wall has to know them by. `rows` is [(name, key, step)]."""
    out = []
    for far, words in ((999, "near version"), (0, "far version")):
        for turn in turns:
            s = Scene(lib)
            x = -sum(r[2] for r in rows) / 2
            spots = []
            for name, k, step in rows:
                s.put(k, x + step / 2, 0, 0, turn, 1)
                spots.append((x + step / 2, name))
                x += step
            fov = 2 * math.degrees(math.atan(view / 2 / dist * h / w))
            im = s.eye(w, h, (0, eye, dist), 0, 0, fov, far).convert("RGB")
            sky = im.getpixel((2, 2))
            px = im.load()
            for j in range(h):
                for i in range(w):
                    px[i, j] = (206, 209, 211) if px[i, j] == sky else (22, 23, 25)
            out.append(labelled(im, [(110, h - 22, words)] + [(w / 2 + p / view * w, 22, n) for p, n in spots], 20))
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


def ash(x, z):
    """What a demolisher lives on: cooled lava under ash."""
    n = noise(x, z, 7, 3)
    return "tuff" if n > .62 else "smooth_basalt" if noise(x, z, 5, 8) > .3 else "blackstone"


def crawler(s, size, at=(0, 0), heading=0.0, bend=.55, wave=9, travel=0.0, pose=None):
    """A whole demolisher: its head at a place, the rings and the tail behind it on a winding path. It swells behind the neck
    and tapers to the tail; how much, and how many rings, the game says for itself."""
    k = {"small": .5, "medium": .75, "big": 1.0}[size]
    name, (x, z), rings, gone = size + "-demolisher", at, 40, 0.0
    s.put(name, x, z, 0, heading * 16 / math.tau, 1, {**(pose or {}), "travel": travel})
    step = s.lib.model(s.lib.get(name))["attach"]["next"][2] / 32 - ITEMS[name]["footprint"][1] / 2
    for i in range(rings + 1):
        t = i / (rings - 1)
        own = k * (.66 + .82 * min(1, (i + 2) / 6) * max(0, 1 - t) ** .8) if i < rings else .64 * k
        for _ in range(8):
            a = heading + bend * math.sin(gone / (wave * k))
            x, z, gone = x - math.sin(a) * step / 8, z + math.cos(a) * step / 8, gone + step / 8
        key = name + ("-segment" if i < rings else "-tail")
        s.put(key, x, z, 0, (heading + bend * math.sin(gone / (wave * k))) * 16 / math.tau, own / ITEMS[key]["laid"]["at"], {"travel": travel - .12 * i})
        step = own
    return s


def looking(s, w, h, eye, at, fov, far=28):
    """From a place to a place; both (x, y, z), x and z in tiles, y in blocks."""
    dx, dz = at[0] - eye[0], at[2] - eye[2]
    return s.eye(w, h, eye, math.degrees(math.atan2(dx, -dz)), -math.degrees(math.atan2(eye[1] - at[1], 2 * math.hypot(dx, dz))), fov, far)


def animal(lib, w, sizes=("small", "medium", "big"), h=760):
    """Each demolisher whole, from before its jaws and from the side, with a player."""
    out = []
    for size in sizes:
        k = {"small": .5, "medium": .75, "big": 1.0}[size]
        cw, ims = (w - 6) // 2, []
        for eye, at in (((-7 * k - 1, 2.2 + 2.6 * k, -9 * k - 1.5), (1.4 * k, 1.6 * k, 2.6 * k)), ((22 * k, 3 + 7 * k, 4 * k), (0, 0, 12 * k))):
            s = Scene(lib).ground(ash, -72, -72, 72, 80)
            crawler(s, size, travel=1.3, pose={"attack": .3})
            s.person(-3.4 * k - .8, -1.5 * k)
            ims.append(looking(s, cw, h, eye, at, 52, 999))
        out.append(labelled(beside(*ims), [(110, 26, size)], 28))
    return stack(*out, gap=6)


def rings(lib, key, w):
    """Three rings of one kind as they lie on each other, or a tail behind two."""
    at = ITEMS[key]["laid"]["at"]
    ring = key.replace("-tail", "-segment")
    s = Scene(lib).ground(ash, -40, -40, 40, 40)
    big = ITEMS[ring]["laid"]["at"]
    for i in range(3):
        last = i == 2 and key != ring
        s.put(key if last else ring, 0, (i - 1) * at, 0, 0, 1 if last else at / big, {"travel": -.12 * i})
    s.person(-3.4 * at - .5, -.6 * at)
    d = (5.6 if key == ring else 8.4) * at + .9
    return looking(s, w, round(w * .62), (-.62 * d, .8 * d + .4, .85 * d), (0, .8 * at, (.3 if key == ring else 1.6) * at), 46, 999)


def colony(lib, w, h=1150):
    """Nests as they stand on Nauvis: worms round about, and what they have hatched."""
    s = Scene(lib).ground(heath, -96, -120, 96, 32)
    for key, x, z, turn in (("biter-spawner", -6, -19, 0), ("spitter-spawner", 4, -22, 2), ("biter-spawner", 13, -30, 4), ("spitter-spawner", -17, -33, 1), ("biter-spawner", -2, -42, 6), ("spitter-spawner", 24, -46, 3), ("biter-spawner", -31, -52, 2)):
        s.put(key, x, z, 0, turn)
    for key, x, z, turn, aim, hit in (("behemoth-worm-turret", -.5, -13, 8, .02, 0), ("big-worm-turret", 10.5, -15, 8, -.05, .35), ("medium-worm-turret", -13, -14, 8, .06, 0), ("behemoth-worm-turret", -20, -24, 8, .05, .6), ("small-worm-turret", 5.4, -11, 8, 0, 0), ("big-worm-turret", 21, -31, 8, 0, 0)):
        s.put(key, x, z, 0, turn, 1, {"aim": aim, "attack": hit})
    for i, (key, x, z, turn) in enumerate((("medium-biter", -4.4, -8.8, 7), ("big-biter", 2.6, -9.4, 9), ("medium-spitter", 8.2, -10, 8.5), ("small-biter", -7.6, -8, 6.5), ("big-spitter", -10, -11.6, 7), ("behemoth-biter", 16.5, -18, 9))):
        s.put(key, x, z, 0, turn, 1, {"travel": .37 * i})
    s.person(-1.4, -3.4)
    return s.eye(w, h, (0, 5.2, 3), 0, -6, 52)


SPACE = (11, 12, 17, 255)


def asteroid(lib, key, w):
    """One rock as it tumbles: three moments."""
    size = max(ITEMS[key]["footprint"]) * (.44 if key.endswith("chunk") else .76)
    cw = (w - 12) // 3
    out = []
    for i, t in enumerate((.0, .31, .68)):
        rate = next(p["anim"]["rate"] for p in lib.model(lib.get(key))["parts"] if p.get("anim"))
        s = Scene(lib, SPACE)
        s.put(key, 0, 0, 0, 0, 1, {"work": t / rate})
        out.append(looking(s, cw, round(cw * .95), (0, 1.7 * size, 2.2 * size), (0, 0, 0), 32, 999))
    return beside(*out)


def rocks(lib, w, kinds, h=600):
    """Every size of a kind in a row, beside a player."""
    out, cw = [], (w - 6) // 2
    for kind in kinds:
        s, x, spots = Scene(lib, SPACE), -10.8, []
        s.person(x - .3, 0, -.9)
        for size, step in (("chunk", 1.4), ("small", 1.9), ("medium", 2.9), ("big", 5.4), ("huge", 11.0)):
            s.put(kind + "-asteroid-chunk" if size == "chunk" else "%s-%s-asteroid" % (size, kind), x + step / 2, 0, 0, 0, 1, {"work": 2.2})
            spots.append((x + step / 2, size))
            x += step
        view = 25.4
        d = view / 2 / math.tan(math.radians(10)) / (cw / h)
        im = looking(s, cw, h, (.3, .34 * d, d), (.3, 0, 0), 20, 999)
        out.append(labelled(im, [(cw / 2 + (a - .3) / view * cw, h - 20, n) for a, n in spots] + [(100, 24, kind)], 20))
    return stack(*(beside(*out[i:i + 2]) for i in range(0, len(out), 2)), gap=6)


def belt(lib, w, h=1150):
    """What comes at a platform in flight, seen by somebody who stands on it."""
    s = Scene(lib, SPACE)
    for x in range(-14, 14):
        for z in range(-7, 4):
            s.put("space-platform-foundation", x + .5, z + .5)
    for x, key in ((-11, "gun-turret"), (-7, "rocket-turret"), (-1, "gun-turret"), (4, "railgun-turret"), (9, "gun-turret")):
        s.put(key, x, -5, 0, 0)
    s.person(1.6, -1.6)
    kinds, put, i = ("metallic", "carbonic", "oxide", "promethium"), [], 0
    for size, count, r, near in (("huge", 3, 5, 30), ("big", 9, 2.4, 17), ("medium", 20, 1.2, 12), ("small", 26, .7, 10), ("chunk", 26, .5, 9)):
        n = 0
        while n < count:
            i += 1
            z = -near - h01(i, 1, 5) * (52 if size == "huge" else 38)
            x, y = (h01(i, 2, 5) - .5) * (12 - 1.5 * z), -4 + h01(i, 3, 5) * (12 - .95 * z)
            if any(math.hypot(x - a, z - b, (y - c) / 2) < r + q + .4 for a, b, c, q in put):
                continue
            put.append((x, z, y, r))
            kind = kinds[(i * 7 + n) % 4]
            s.put(kind + "-asteroid-chunk" if size == "chunk" else "%s-%s-asteroid" % (size, kind), x, z, 0, i % 16, 1, {"work": 9 * h01(i, 4, 5)}, y)
            n += 1
    im = s.eye(w, h, (0, 7.4, 4.5), 0, 9, 58, 28)
    return labelled(im, [(w / 2, 28, "%d asteroids: %s quads drawn with the platform" % (len(put), format(s.drawn, ",")))], 26)


PICTURES = {f.__name__: f for f in (tree, near_and_far, place, among_machines, swamp, ore, well, side_by_side, mine, rock, cliff, crater, stony, fallen, fish, lake, ruin, fulgora, crash, salvage, embers,
                                      creature, sizes, outlines, poses, swarm, animal, rings, colony, asteroid, rocks, belt)}
