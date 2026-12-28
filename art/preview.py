"""Contact sheets and scenes of the art in models/ and tp_art/. Output is git-ignored. The approved
designs have a preview of their own: see field/README.md."""
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw
from tp_art.paint import _hash
from tp_art.render import BG, Canvas, Eye, Iso, Library, Top, card, ground, quads, sheet

G = "throughput:block/ground/"


def turf(x, z):
    r = _hash(x // 3, z // 3, 5) % 5
    return G + ("bare_earth" if r < 3 else "turf") + "_%d" % ((x * 7 + z * 5 + x * z) % 3)


def sizes(im, name, out):
    im.save(out / (name + ".png"))
    print("  " + str(out / (name + ".png")))


def scene(lib, items, cam, w, h, gref, area):
    c = Canvas(w, h)
    c.draw(lib, cam, ground(gref, *area))
    for n, at, d, sh, drv in items:
        c.draw(lib, cam, quads(lib, n, at, d, sh, drv or {"work": .3}))
    return c.image()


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


SCENES = ("effects", "ground-tiled", "forest-top", "wild", "items", "ground")


def run(assets, out, index, only):
    """Each sheet in its own process."""
    out.mkdir(parents=True, exist_ok=True)
    index = {f: [n for n in names if "pixels_per_block" not in Library(assets).model(n)] for f, names in index.items()}
    jobs = [n for n in [*(f for f in index if index[f]), *SCENES] if not only or n in only]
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
                ext = lib.model(n).get("attach", {}).get("rest_ext")
                cards.append(card(lib, n, 0, {"work": .3, "arm_rot": 0, "arm_ext": ext, "progress": .7}))
                labels.append(n)
            sizes(sheet(cards, labels, 1500, 2 if fam in ("belts", "inserters", "chests", "fluids") else 1), fam, out)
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
