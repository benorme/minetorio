"""Working views. look.py zoom | row   (writes to local/art-directions/fp-flamethrower-turret/sheets)"""
import json
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
SLUG, KEY = "fp-flamethrower-turret", "flamethrower-turret"
OUT = ROOT / "local/art-directions" / SLUG / "sheets"
lib = P.load(SLUG)


def borrow(slug, key):
    """An approved model from another folder, beside this one's."""
    d = ROOT / "local/art-directions" / slug / "models"
    m = json.loads((d / (key + ".json")).read_text())
    m["texture"] = "%s/%s" % (slug, key)
    m.pop("emissive", None)
    lib.models[key] = m
    lib.tex[m["texture"]] = (Image.open(d / (key + ".png")).convert("RGBA"), None)
    lib.missing = [n for n in lib.missing if n != key]


borrow("fp-pipe-c", "pipe"), borrow("fp-gun-turret", "gun-turret")
SKY = P.BG


def zoom():
    ims = []
    for d, k in ((0, 7), (4, 7), (10, 7)):
        ims.append(R.render(lib, R.iso(k), R.placed(lib.mesh(KEY), 2, 3, (0, 0), d))[0])
    ims.append(R.render(lib, R.Ortho((0, 0, -12), (0, -12, 0), (1, 0, 0)), lib.mesh(KEY))[0])      # from the east
    ims.append(R.render(lib, R.top(12), lib.mesh(KEY))[0])
    w = max(i.width for i in ims) + 20
    h = max(i.height for i in ims) + 20
    im = Image.new("RGB", (w * 3, h * 2), P.BG)
    for i, c in enumerate(ims):
        im.paste(c.convert("RGB"), (i % 3 * w + 10, i // 3 * h + 10), P.mask_of(c))
    im.save(OUT / "zoom.png")


def kind(x, z):
    return "grass" if hash((int(x) // 3, int(z) // 2)) % 5 else "dirt"


def line(front, z):
    """Three turrets on one main behind a wall, a gun turret at the end. front: 0 north, 8 south."""
    turned = front == 8
    y = lambda v, d=1: (z + v) if not turned else (z - v - d)     # noqa: E731
    aims = (.06, .06, -.05) if not turned else (.06, -.04, .05)
    items = [(KEY, (2 + 4 * i, y(0, 3)), front, 0, {"aim": a}) for i, a in enumerate(aims)]
    row = y(2)
    for x in (0, 1, 4, 5, 8, 9, 12, 13):
        items.append(("pipe", (x, row), 0, 10 if 0 < x < 13 else 2 if x == 0 else 8, None))
    items.append(("gun-turret", (13, y(-.0, 2)), front, 0, {"aim": .04}))
    for x in range(0, 16):
        items.append(("stone-wall", (x, y(-2)), 0, 2 if x == 0 else 8 if x == 15 else 10, None))
    return items


def eye(place, x, z, yaw, pitch=0, w=1500, h=820, fov=70, up=1.6):
    return place.eye(dict(pos=(x * 16, up * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov), w, h)


def row():
    """Three on one main behind a wall, a gun turret beside them: above, below, and from the ground."""
    a = P.Place(lib, "r1", (16, 9), kind, line(0, 3), [(5.4, 7.2)])
    b = P.Place(lib, "r2", (16, 9), kind, line(8, 5), [(5.5, 2.0), (9, 7.9)])
    A, B = a.iso(2), b.iso(2)
    w, h = A.width, round(A.width * .52)
    E = [eye(a, 12.6, 8.2, -52, 6, w, h), eye(a, 13.0, 2.7, -108, 9, w, h)]
    im = Image.new("RGB", (w * 2 + 20, A.height + h + 20), P.BG)
    for i, c in enumerate((A, B, *E)):
        im.paste(c.convert("RGB"), (i % 2 * (w + 20), i // 2 * (A.height + 20)))
    im.save(OUT / "row.png")


def tight():
    """Shoulder to shoulder at the ends of the arc, and black shapes beside the gun turret."""
    items = [(KEY, (1 + 2 * i, 2), 0, 0, {"aim": a, "work": .5}) for i, a in enumerate((-.166, .166, .166, 0))] + [("pipe", (0, 4), 0, 2, None), ("pipe", (9, 4), 0, 8, None)]
    a = P.Place(lib, "t1", (10, 7), kind, items, [(5.5, 5.8)])
    A = a.iso(3)
    ims = [A, eye(a, 3.4, 6.6, 12, 14, 1100, 760), eye(a, 9.6, 1.0, -112, 6, 1100, 760)]
    blk = [P.iso_cell(lib, "", lib.footprint(n), R.placed(lib.mesh(n), *lib.footprint(n), (0, 0), d), 3, black=True) for n, d in ((KEY, 0), (KEY, 4), ("gun-turret", 0), ("gun-turret", 4))]
    im = Image.new("RGB", (A.width + 1120, max(A.height, 1540) + 520), P.BG)
    im.paste(A.convert("RGB"), (0, 0)), im.paste(ims[1].convert("RGB"), (A.width + 10, 0)), im.paste(ims[2].convert("RGB"), (A.width + 10, 770))
    for i, c in enumerate(blk):
        c.draw(im, 300 + 560 * i, max(A.height, 1540) + 280)
    im.save(OUT / "tight.png")


def near():
    """Close to the metal, looking for gaps."""
    a = P.Place(lib, "n1", (6, 7), kind, [(KEY, (2, 2), 0, 0, {"aim": 0, "work": 0}), ("pipe", (1, 4), 0, 2, None), ("pipe", (4, 4), 0, 8, None)])
    v = [(4.4, .4, -128, 22, 60, 1.6), (4.6, 2.2, -100, 20, 60, 2.6), (1.0, 2.0, 60, 12, 70, 3.4), (4.9, 5.4, -52, 12, 70, 2.4), (3.1, 6.4, 0, 14, 80, 1.6), (3.6, 1.0, 180, -20, 80, 6)]
    im = Image.new("RGB", (3 * 1010, 2 * 810), P.BG)
    for i, (x, z, yaw, pitch, fov, up) in enumerate(v):
        im.paste(eye(a, x, z, yaw, pitch, 1000, 800, fov, up).convert("RGB"), (i % 3 * 1010, i // 3 * 810))
    im.save(OUT / "near.png")


for a in sys.argv[1:] or ["zoom", "row"]:
    globals()[a]()
