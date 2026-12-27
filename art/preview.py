"""Contact sheets and scenes for the review loop. Output is git-ignored."""
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw
from tp_art.render import BG, Canvas, Eye, Iso, Library, Top, card, ground, quads, sheet

G = "throughput:block/ground/"


def turf(x, z):
    return G + "turf_%d" % ((x * 7 + z * 5 + x * z) % 3)


def floor(x, z):
    if 1 <= x < 25 and 1 <= z < 14:
        return G + "concrete_%d" % ((x * 3 + z * 7) % 3)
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


SCENES = ("tracks", "street", "walk", "items", "ground")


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
    if want("items"):
        sizes(items(assets), "items", out)
    if want("ground"):
        sizes(grounds(assets), "ground", out)
