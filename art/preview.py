"""Contact sheets and scenes for the review loop. Output is git-ignored."""
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw
from tp_art.paint import _hash
from tp_art.render import BG, Canvas, Eye, Iso, Library, Top, card, ground, quads, sheet

G = "throughput:block/ground/"


def turf(x, z):
    r = _hash(x // 3, z // 3, 5) % 5
    return G + ("bare_earth" if r < 3 else "turf") + "_%d" % ((x * 7 + z * 5 + x * z) % 3)


def floor(x, z):
    if 1 <= x < 25 and 1 <= z < 14:
        return G + "concrete_%d" % (0 if (h := _hash(x, z, 9) % 11) < 8 else 1 if h < 10 else 2)
    if x == 0 or z == 14 or z == 0:
        return G + "stone_path_%d" % ((x + z) % 3)
    return turf(x, z)


def factory():
    """(name, tile, direction, shape, drivers): ore in from the west, plates
    along the middle belt, parts out to the north-east."""
    s = []

    def put(n, x, z, d=0, sh=0, **drv):
        s.append((n, (x, z), d, sh, drv))
    for x in range(1, 13):                                      # ore belt, eastward
        put("transport-belt", x, 12, 4)
    for i, x in enumerate((2, 5, 8)):                           # furnaces between belts
        put("inserter" if i else "burner-inserter", x, 11, 8, arm_rot=(0, .5, .2)[i])
        put(("stone-furnace", "stone-furnace", "steel-furnace")[i], x, 9)
        put("inserter" if i < 2 else "fast-inserter", x, 8, 8, arm_rot=(.5, 0, .3)[i])
    for x in range(1, 16):                                      # plate belt
        put("transport-belt" if x < 9 else "fast-transport-belt", x, 7, 4)
    put("fast-transport-belt", 16, 7, 0, 1)                     # turns north
    for z in range(1, 7):
        put("fast-transport-belt", 16, z, 0)
    put("inserter", 11, 6, 8, arm_rot=0), put("assembling-machine-1", 10, 3)
    put("inserter", 14, 6, 8, arm_rot=.4), put("assembling-machine-2", 13, 3, sh=0)
    put("fast-inserter", 17, 4, 12, arm_rot=.5), put("assembling-machine-3", 18, 3)
    put("bulk-inserter", 21, 4, 12, arm_rot=.1)
    for z in range(1, 6):
        put("express-transport-belt", 22, z, 0)
    put("express-splitter", 22, 6, 0)
    put("express-underground-belt", 22, 7, 0, 1), put("express-underground-belt", 23, 7, 0, 1)
    put("electric-furnace", 18, 8), put("lab", 13, 9), put("long-handed-inserter", 17, 9, 12, arm_rot=0)
    put("small-electric-pole", 4, 10), put("small-electric-pole", 7, 10), put("medium-electric-pole", 9, 4)
    put("medium-electric-pole", 17, 7), put("steel-chest", 9, 5), put("requester-chest", 1, 5), put("active-provider-chest", 2, 5)
    put("storage-chest", 3, 5), put("wooden-chest", 11, 10), put("accumulator", 22, 9), put("substation", 22, 11)
    put("solar-panel", 1, 1), put("solar-panel", 4, 1), put("big-electric-pole", 7, 1)
    return s


def sizes(im, name, out):
    im.save(out / (name + ".png"))
    print("  " + str(out / (name + ".png")))


def scene(lib, items, cam, w, h, gref, area):
    c = Canvas(w, h)
    c.draw(lib, cam, ground(gref, *area))
    for n, at, d, sh, drv in items:
        c.draw(lib, cam, quads(lib, n, at, d, sh, drv or {"work": .3}))
    return c.image()


CASES = {   # models worth showing in more than one state
    "transport-belt": (0, 1, 2), "underground-belt": (0, 1), "pipe": (1, 5, 6, 7, 15),
    "assembling-machine-2": (1,), "electric-mining-drill": (1,),
}


def tracks(lib):
    """Every tier of belt, underground and splitter in one yard."""
    s = []
    for i, f in enumerate(("", "fast-", "express-", "turbo-")):
        x = 1 + i * 5
        for z in (6, 5):
            s.append((f + "transport-belt", (x, z), 0, 0, None))
        s += [(f + "transport-belt", (x, 4), 4, 2, None), (f + "transport-belt", (x + 1, 4), 4, 0, None),
              (f + "transport-belt", (x + 2, 4), 0, 1, None), (f + "splitter", (x + 2, 3), 0, 0, None),
              (f + "underground-belt", (x + 2, 2), 0, 0, None), (f + "underground-belt", (x + 2, 0), 0, 1, None),
              (f + "transport-belt", (x + 3, 2), 0, 0, None), (f + "transport-belt", (x + 3, 1), 0, 0, None)]
    return scene(lib, s, Iso(260, 20), 940, 470, turf, (0, 0, 20, 7))


def yard():
    """The big scene: siding, robot depot, fluid works, a walled corner and
    the edge of a dead wood."""
    s = []

    def put(n, x, z, d=0, sh=0, **drv):
        s.append((n, (x, z), d, sh, drv or None))
    for x in range(0, 44):                                      # rail siding, east-west
        put("kit-rail", x, 25, 4), put("kit-rail", x, 26.12, 4), put("kit-sleeper", x + .1, 25, 4), put("kit-sleeper", x + .6, 25, 4)
    put("locomotive", 1, 25, 12), put("cargo-wagon", 8.5, 25, 12), put("fluid-wagon", 15.5, 25, 12), put("artillery-wagon", 22.5, 25, 12)
    put("train-stop", 2, 22), put("rail-signal", 9, 23), put("rail-chain-signal", 29, 23)
    for x in (9, 11, 13):                                       # unloading to chests
        put("bulk-inserter", x, 24, 8, arm_rot=.5), put("steel-chest", x, 23)
    put("roboport", 13, 16), put("roboport", 13, 11)
    for i, n in enumerate(("active-provider-chest", "passive-provider-chest", "storage-chest", "buffer-chest", "requester-chest")):
        put(n, 11, 12 + i)
        put("fast-inserter", 10, 12 + i, 4, arm_rot=.2 * i)
    put("assembling-machine-3", 7, 11), put("assembling-machine-2", 7, 14), put("beacon", 4, 12), put("beacon", 4, 15)
    put("medium-electric-pole", 12, 21), put("big-electric-pole", 18, 19), put("substation", 18, 15)
    put("oil-refinery", 21, 11), put("chemical-plant", 27, 10), put("chemical-plant", 27, 14), put("storage-tank", 31, 10), put("storage-tank", 31, 14)
    put("foundry", 21, 17), put("centrifuge", 27, 18), put("steam-turbine", 35, 9), put("steam-turbine", 38, 9), put("heat-exchanger", 35, 15), put("nuclear-reactor", 35, 17)
    for x in range(22, 31):
        put("pipe", x, 8, 0, 10)
    put("pump", 31, 8, 4), put("pumpjack", 17, 5), put("big-mining-drill", 1, 5), put("electric-mining-drill", 7, 6), put("recycler", 12, 5), put("radar", 21, 4)
    for x in range(26, 42):                                     # walled corner
        put("stone-wall", x, 3, 0, 10 if 26 < x < 41 else 6 if x == 26 else 12)
    for z in range(4, 9):
        put("stone-wall", 41, z, 0, 5)
    put("gun-turret", 38, 5, aim=.1), put("laser-turret", 34, 5, aim=.05), put("artillery-turret", 29, 5, aim=.95), put("flamethrower-turret", 36, 5)
    for i, (n, x, z) in enumerate((("medium-biter", 31, 0), ("big-biter", 34, 0), ("big-spitter", 37, 1), ("behemoth-biter", 28, 0))):
        put(n, x, z, 8, travel=i * .3)
    for i in range(3):
        put("logistic-robot", 12 + i * 1.7, 13 + i, i * 2, lift=36 + 9 * i), put("construction-robot", 16 + i, 11 + 2 * i, 4, lift=44)
    kinds = ("dead-grey-trunk", "tree-08-brown", "tree-02", "dry-tree", "tree-06-brown", "tree-09", "tree-08-red", "dead-tree-desert", "tree-03")
    for i in range(90):
        x, z = _hash(i, 3, 50) % 24, _hash(i, 4, 50) % 5
        put(kinds[_hash(i, 51) % len(kinds)], x, z - 1, 0, i % 3)
    put("big-rock", 24, 1, 0, 0), put("huge-rock", 14, -1, 0, 1), put("biter-spawner", 38, -4), put("medium-worm-turret", 34, -3, aim=.5)
    for i in range(34):
        put(("iron-ore", "coal")[i % 2], 1 + (i * 7) % 11, 9 + (i * 5) % 2, 0, i % 3)
    return s


def yard_floor(x, z):
    if z in (25, 26):
        return G + "rock_%d" % (_hash(x, z) % 3)
    if 3 <= x < 41 and 10 <= z < 25:
        return floor(4, 4) if _hash(x, z, 3) % 9 else G + "concrete_%d" % (_hash(x, z) % 3)
    return turf(x, z)


def items(assets, zoom=4):
    names = sorted(p.stem for p in (assets / "textures/item").glob("*.png"))
    cols = 14
    cell = 16 * zoom + 14
    im = Image.new("RGB", (cols * cell, ((len(names) - 1) // cols + 1) * (cell + 10) + 40), BG)
    dr = ImageDraw.Draw(im)
    for i, n in enumerate(names):
        t = Image.open(assets / "textures/item" / (n + ".png"))
        x, y = i % cols * cell + 7, i // cols * (cell + 10) + 4
        im.paste((139, 139, 139), (x - 3, y - 3, x + 16 * zoom + 3, y + 16 * zoom + 3))
        b = t.resize((16 * zoom,) * 2, Image.NEAREST)
        im.paste(b, (x, y), b)
        dr.text((x - 3, y + 16 * zoom + 3), n[:13], fill=(200, 200, 190))
        im.paste(t, (4 + i * 17, im.height - 20), t)
    return im


def grounds(assets):
    from tp_art.ground import GROUND
    im = Image.new("RGB", (5 * 200, 196), BG)
    for i, g in enumerate(GROUND):
        for y in range(6):
            for x in range(6):
                t = Image.open(assets / ("textures/block/ground/%s_%d.png" % (g, (x * 7 + y * 5 + x * y) % 3)))
                im.paste(t.resize((32, 32), Image.NEAREST), (i * 200 + x * 32, y * 32))
    return im


SCENES = ("effects", "orbit", "belt-field", "ground-tiled", "forest-top", "tracks", "yard", "yard-walk", "wild", "street", "walk", "items", "ground")


def run(assets, out, index, only):
    """Each sheet in its own process."""
    out.mkdir(parents=True, exist_ok=True)
    jobs = [n for n in [*index, *SCENES] if not only or n in only]
    with ProcessPoolExecutor() as pool:
        list(pool.map(_one, [(assets, out, index, n) for n in jobs]))


def _one(job):
    assets, out, index, only = job
    lib = Library(assets)
    want = lambda n: n == only                                  # noqa: E731
    for fam, names in index.items():
        if want(fam):
            cards, labels = [], []
            for n in names:
                for sh in CASES.get(n, (0,)):
                    ext = lib.model(n).get("attach", {}).get("rest_ext")
                    cards.append(card(lib, n, sh, {"work": .3, "arm_rot": 0, "arm_ext": ext, "progress": .7}))
                    labels.append(n + (" #%d" % sh if sh else ""))
            sizes(sheet(cards, labels, 1500, 2 if fam in ("belts", "inserters", "chests", "fluids") else 1), fam, out)
    if want("tracks"):
        sizes(tracks(lib), "tracks", out)
    if want("street"):
        f = factory()
        sizes(scene(lib, f, Iso(16 * 32, 150), 1380, 820, floor, (0, 0, 26, 15)), "street", out)
        sizes(scene(lib, f, Top(0, 0, 3), 26 * 48, 15 * 48, floor, (0, 0, 26, 15)), "street-top", out)
    if want("walk"):
        f = factory()
        eye = Eye(1100, 620, (9.5 * 16, 27, 13.8 * 16), 38, -6)
        sizes(scene(lib, f, eye, 1100, 620, floor, (0, -12, 40, 15)), "walk", out)
        eye = Eye(1100, 620, (9.6 * 16, 27, 13.9 * 16), -42, -8)
        sizes(scene(lib, f, eye, 1100, 620, floor, (-14, -12, 26, 16)), "walk2", out)
    if want("effects"):                                         # every frame, x4, on dirt and on concrete
        from tp_art.effects import SPRITES
        im = Image.new("RGB", (1180, 60 + 64 * 9), BG)
        for z in range(10):
            for x in range(19):
                t = Image.open(assets / ("textures/block/ground/%s_0.png" % ("bare_earth" if x < 10 else "concrete")))
                im.paste(t.resize((64, 64), Image.NEAREST), (x * 64, z * 64))
        x = y = 8
        dr = ImageDraw.Draw(im)
        for n, (w, h, k, _, _) in SPRITES.items():
            t = Image.open(assets / ("textures/effect/%s.png" % n))
            if x + (w * 4 + 6) * k > 1170:
                x, y = 8, y + 92
            for i in range(k):
                b = t.crop((0, i * h, w, i * h + h)).resize((w * 4 if w < 32 else w * 2, h * 4 if w < 32 else h * 2), Image.NEAREST)
                im.paste(b, (x, y), b)
                x += b.width + 6
            dr.text((x - 6 - 40, y + 68), n, fill=(230, 226, 210))
            x += 24
        for s in (1, 2, 3):
            t = Image.open(assets / ("textures/effect/haze_%d.png" % s)).resize((64, 64), Image.NEAREST)
            for i in range(4):
                im.paste(t, (s * 300 - 200 + i % 2 * 64, 500 + i // 2 * 64), t)
        sizes(im, "effects", out)
    if want("orbit"):                                           # a platform adrift, rock coming in from the north
        s = [("space-platform-hub", (12, 14), 0, 0, None), ("cargo-bay", (20, 16), 0, 0, None), ("thruster", (12, 24), 0, 0, None), ("thruster", (17, 24), 0, 0, None),
             ("asteroid-collector", (8, 10), 0, 0, None), ("gun-turret", (13, 11), 0, 0, None), ("rocket-turret", (17, 11), 0, 0, {"aim": .05}), ("crusher", (21, 11), 0, 0, None),
             ("cargo-pod", (24, 10), 0, 1, {"travel": 3}), ("rocket-silo-rocket", (25, 14), 0, 1, {"travel": 2})]
        for i, k in enumerate(("metallic", "carbonic", "oxide", "promethium")):
            s += [("big-%s-asteroid" % k, (2 + i * 7, 1), 0, 0, None), ("medium-%s-asteroid" % k, (4 + i * 7, 6), 0, 0, None),
                  ("small-%s-asteroid" % k, (1 + i * 7, 7), 0, 0, None), ("kit-chunk-" + k, (3 + i * 7, 9), 0, 0, None)]
        deck = lambda x, z: G + ("concrete_%d" % (_hash(x, z) % 3) if 8 <= x < 25 and 10 <= z < 25 else "open-space_%d" % (_hash(x, z, 4) % 3))    # noqa: E731
        sizes(scene(lib, s, Iso(2 * 30 * 16, 150), 1940, 1130, deck, (0, 0, 30, 30)), "orbit", out)
    if want("belt-field"):                                      # 40x40 belts of one tier, from above and from eye height
        im = Image.new("RGB", (4 * 650, 1040), BG)
        for i, f in enumerate(("", "fast-", "express-", "turbo-")):
            qs = []
            for x in range(40):
                for z in range(40):
                    n = f + "transport-belt"
                    if x % 10 == 9:
                        n = "inserter" if f == "" else {"fast-": "fast-inserter", "express-": "bulk-inserter", "turbo-": "stack-inserter"}[f]
                        if z % 3:
                            continue
                    elif z in (10, 14) and x % 5 == 2:
                        n = f + "underground-belt"
                    elif 10 < z < 14 and x % 5 == 2 or z == 25 and x % 10 == 5:
                        continue
                    elif z == 25 and x % 10 == 4:
                        n = f + "splitter"
                    qs += quads(lib, n, (x, z), 0, int(z == 10 and "under" in n), {"arm_rot": .25})
            g = list(ground(turf, -6, -6, 46, 46))
            im.paste(Canvas(640, 640).draw(lib, Top(0, 0, 1), g + qs).image(), (i * 650, 0))
            im.paste(Canvas(640, 390).draw(lib, Eye(640, 390, (330, 40, 652), 6, -9), g + qs).image(), (i * 650, 650))
        sizes(im, "belt-field", out)
    if want("ground-tiled"):                                    # 16x16 tiles, any variant anywhere, an ore patch on each
        from tp_art.ground import GROUND
        ores = ("iron-ore", "copper-ore", "coal", "stone", "uranium-ore", "calcite", "tungsten-ore", "scrap")
        im = Image.new("RGB", (4 * 520, (len(GROUND) + 3) // 4 * 520), BG)
        for i, g in enumerate(GROUND):
            c = Canvas(512, 512).draw(lib, Top(0, 0, 2), ground(lambda x, z: G + "%s_%d" % (g, _hash(x, z, i, 77) % 3), 0, 0, 16, 16))
            for k, n in enumerate(ores if g not in ("lava", "open-space") else ()):
                for t in range(4):
                    c.draw(lib, Top(0, 0, 2), quads(lib, n, (1 + k % 4 * 4 + t % 2, 10 + k // 4 * 3 + t // 2), 0, (t + k) % 3))
            im.paste(c.image(), (i % 4 * 520, i // 4 * 520))
        sizes(im, "ground-tiled", out)
    if want("forest-top"):
        names = [n for n in lib.model("index")["families"]["nature"] if "tree" in n or "trunk" in n]
        c = Canvas(1280, 768).draw(lib, Top(0, 0, 2), ground(turf, 0, 0, 40, 24))
        for i in range(330):
            c.draw(lib, Top(0, 0, 2), quads(lib, names[_hash(i, 70) % len(names)], (_hash(i, 71) % 39, _hash(i, 72) % 23), 0, i % 3))
        sizes(c.image(), "forest-top", out)
    if want("yard"):
        sizes(scene(lib, yard(), Iso(2 * 30 * 16, 190), 2360, 1240, yard_floor, (0, -4, 44, 29)), "yard", out)
    if want("yard-walk"):
        sizes(scene(lib, yard(), Eye(1200, 640, (19.5 * 16, 27, 23.6 * 16), -28, 3), 1200, 640, yard_floor, (-10, -10, 50, 30)), "yard-walk", out)
    if want("wild"):
        put = []
        for i in range(260):
            x, z = _hash(i, 60) % 30, _hash(i, 61) % 18
            put.append((("dead-grey-trunk", "tree-07", "tree-08", "tree-05", "tree-04", "dry-tree", "tree-06", "tree-01", "tree-02-red")[_hash(i, 62) % 9], (x, z), 0, i % 3, None))
        put += [("big-rock", (3, 19), 0, 0, None), ("huge-rock", (12, 19), 0, 1, None), ("small-biter", (18, 20), 6, 0, None), ("medium-spitter", (21, 20), 8, 0, None)]
        sizes(scene(lib, put, Iso(2 * 23 * 16, 100), 1660, 900, lambda x, z: turf(x, z), (0, 0, 30, 23)), "wild", out)
    if want("items"):
        sizes(items(assets), "items", out)
    if want("ground"):
        sizes(grounds(assets), "ground", out)
