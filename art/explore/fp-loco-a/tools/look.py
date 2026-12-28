"""One sheet to judge the form by: side, front, plan, iso both ways, trackside coming and going, black shapes.
    python3 tools/look.py out.png [wagons]"""
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402

BG = P.BG


def flat(im):
    o = Image.new("RGB", im.size, BG)
    o.paste(im.convert("RGB"), (0, 0), P.mask_of(im))
    return o


def black(im):
    o = Image.new("RGB", im.size, BG)
    o.paste((20, 21, 23), (0, 0), P.mask_of(im))
    return o


def cap(im, s):
    o = Image.new("RGB", (im.width, im.height + 30), BG)
    P.text(o, (6, 4), s, 18, P.SOFT)
    o.paste(im, (0, 30))
    return o


def row(ims, gap=20):
    o = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) + 1), max(i.height for i in ims)), BG)
    x = gap
    for i in ims:
        o.paste(i, (x, 0))
        x += i.width + gap
    return o


def col(ims, gap=20):
    o = Image.new("RGB", (max(i.width for i in ims), sum(i.height + gap for i in ims)), BG)
    y = 0
    for i in ims:
        o.paste(i, (0, y))
        y += i.height + gap
    return o


def train(lib, n, z0=10, x=10):
    items = [("locomotive", (x, z0), 0, 0, None)]
    z = z0 + 7
    for _ in range(n):
        items.append(("cargo-wagon", (x, z), 0, 0, None))
        z += 6
    return items


def line(lib, n):
    items = train(lib, n) + [("straight-rail", (10, z), 0, 0, None) for z in range(0, 40, 2)]
    kind = lambda x, z: "stone" if 9 <= x < 13 else "grass"           # noqa: E731
    return P.Place(lib, "track", (24, 40), kind, items, [(13.2, 18.2), (8.2, 9.0)])


def eye(pl, x, z, yaw, pitch, w=1100, h=620, up=1.6, fov=70):
    return pl.eye(dict(pos=(x * 16, up * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov), w, h)


def main(out, n=3, slug="fp-loco-a"):
    lib = P.load(slug)
    has = lib.has("cargo-wagon") and "cargo-wagon" not in lib.missing
    n = n if has else 0
    loco = lib.mesh("locomotive")
    s = 4
    side = R.Ortho((0, 0, -s), (0, -s, 0), (1, 0, 0))                 # from the east, front to the right
    front = R.Ortho((-s, 0, 0), (0, -s, 0), (0, 0, -1))
    rail = [q for z in range(0, 12, 2) for q in R.placed(lib.mesh("straight-rail"), 2, 2, (0, z / 2 * 2 if 0 else z))]
    two = loco + (R.placed(lib.mesh("cargo-wagon"), 2, 5, (0, 7)) if has else [])
    a = row([cap(flat(R.render(lib, side, two)[0]), "side (east)"), cap(flat(R.render(lib, front, loco)[0]), "front")])
    b = row([cap(flat(R.render(lib, R.Ortho((0, 0, -s), (s, 0, 0), (0, 1, 0)), two)[0]), "plan, front to the right")])
    k = 2
    c = row([cap(flat(R.render(lib, R.iso(k), R.placed(loco, 2, 6, (0, 0), 8))[0]), "iso, front towards us"), cap(flat(R.render(lib, R.iso(k), loco)[0]), "iso, front away"),
             cap(flat(R.render(lib, R.iso(k), R.placed(loco, 2, 6, (0, 0), 4))[0]), "iso, heading east")])
    d = row([cap(black(R.render(lib, side, two)[0].resize((1000, 260))), "black"), cap(black(R.render(lib, R.iso(1), R.placed(loco, 2, 6, (0, 0), 4))[0]), "black"),
             cap(black(R.render(lib, R.Ortho((0, 0, -2), (2, 0, 0), (0, 1, 0)), loco)[0]), "black plan")])
    pl = line(lib, n)
    e = row([cap(eye(pl, 13.9, 7.9, 214, 9, fov=62), "coming, trackside"), cap(eye(pl, 14.2, 17.6, 325, 9, fov=62), "going, trackside")])
    f = row([cap(eye(pl, 16.0, 12.9, 270, 9), "broadside, a player's eye"), cap(eye(pl, 11, 7.0, 180, 8, up=2.2), "head on")])
    g = row([cap(eye(pl, 15.6, 7, 216, -27, up=8.5, fov=60), "from above, coming"), cap(eye(pl, 6.6, 20.5, 32, -27, up=8.5, fov=60), "from above, going")])
    im = col([a, b, c, d, e, f, g])
    im.save(out)
    print(out, im.size)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3)
