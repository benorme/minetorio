"""My own views: python3 look.py <name> [view ...]. The train heads east at a true seven tiles centre to centre:
engine, cargo wagon, artillery wagon travelling, artillery wagon turned and raised to fire."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P, render as R                                  # noqa: E402
from PIL import Image                                             # noqa: E402
lib = P.load("fp-wagon-artillery-c", "ao" in sys.argv or "final" in sys.argv)
out = ROOT / "local/art-directions/fp-wagon-artillery-c" / ("sheets" if sys.argv[1] in ("train", "army") else "work")
A, X, ZT = "artillery-wagon", 24, 12                              # the engine's west end; the track's row
FIRE = {"aim": .15, "progress": 1}
TRAIN = [("locomotive", (X, ZT), 4, 0, None), ("cargo-wagon", (X - 7, ZT), 4, 0, None), (A, (X - 14, ZT), 4, 0, None), (A, (X - 21, ZT), 4, 0, FIRE)]
RAILS = [("straight-rail", (x, ZT), 4, 0, None) for x in range(0, X + 12, 2)]
SIZE = (X + 12, 26)
ground = lambda x, z: "stone" if ZT + 2 <= z < ZT + 5 else "grass"    # noqa: E731
WHO = [(X - 8.4, ZT + 3.2), (X - 15.2, ZT + 3.0)]


def trim(c):
    im = Image.new("RGB", c.size, P.BG)
    im.paste(c.convert("RGB"), (0, 0), P.mask_of(c))
    return im


def black(c):
    im = Image.new("RGB", c.size, P.BG)
    im.paste(P.BLACK, (0, 0), P.mask_of(c))
    return im


def eye(x, z, yaw, pitch=0, y=1.6, fov=70, w=1280, h=640, items=TRAIN):
    return P.Place(lib, "t", SIZE, ground, items + RAILS, WHO).eye(dict(pos=(x * 16, y * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov), w, h, 30)


def ortho(cam, items):
    return R.render(lib, cam, P.group(lib, items))[0]


SIDE = lambda k: R.Ortho((k, 0, 0), (0, -k, 0), (0, 0, 1))        # noqa: E731
def corner(d, pose=None, k=3):
    w, h = lib.footprint(A)
    return trim(R.render(lib, R.iso(k), R.placed(lib.mesh(A, 0, pose), w, h, (0, 0), d))[0])


ARMY = [(A, (5, 6), 4, 0, None), ("tank", (13, 6), 6, 0, {"aim": .04}), ("artillery-turret", (17, 5.4), 0, 0, {"aim": .3}), ("gun-turret", (22, 6.4), 0, 0, {"aim": .4})]
ARAIL = [("straight-rail", (x, 6), 4, 0, None) for x in range(0, 12, 2)]


def army(kind):
    """Beside the approved tank, artillery turret and gun turret, on their own ground."""
    if kind == "eye":
        pl = P.Place(lib, "army", (30, 16), lambda x, z: "grass" if z < 9 else "stone", ARMY + ARAIL, [(12.2, 9.4), (20.9, 9.2)])
        return pl.eye(dict(pos=(13.9 * 16, 1.6 * 8, 18.6 * 16), yaw=0, pitch=11, fov=41), 1775, 620, 30)
    flat = [(A, (1.7, 13.3), 4, 0, FIRE if kind == "fire" else None), ("tank", (7, 9), 4, 0, None), ("artillery-turret", (10.5, 5.5), 0, 0, None), ("gun-turret", (14.5, 2.5), 0, 0, None)]
    return (black if kind == "black" else trim)(ortho(R.iso(2), flat))


V = {
    "aeye": lambda: army("eye"), "afire": lambda: army("fire"), "arow": lambda: army("row"), "ablack": lambda: army("black"),
    "zoom": lambda: eye(X - 20.9, ZT + 7.4, 40, 14, fov=30, w=1600, h=900), "zoom2": lambda: eye(X - 21.6, ZT + 5, -5, 14, fov=50, w=1600, h=900),
    "ne": lambda: corner(0), "sw": lambda: corner(8), "nef": lambda: corner(0, FIRE), "swf": lambda: corner(8, FIRE),
    "legs": lambda: eye(X - 21.6, ZT + 5.2, 28, 4, fov=75),
    "bay": lambda: eye(X - 11.2, ZT + 5.2, -28, -32, 6, 65),
    "stern": lambda: eye(X - 16.8, ZT + 4.6, 30, 10, fov=70),
    "side": lambda: trim(ortho(SIDE(3), TRAIN + RAILS[1:])),
    "black": lambda: black(ortho(SIDE(3), TRAIN)),
    "top": lambda: trim(ortho(R.top(3), TRAIN + RAILS[1:])),
    "iso": lambda: trim(ortho(R.iso(1), TRAIN + RAILS)),
    "one": lambda: trim(ortho(R.iso(3), TRAIN[2:3])),
    "fire": lambda: trim(ortho(R.iso(3), TRAIN[3:])),
    "bside": lambda: trim(ortho(SIDE(7), TRAIN[2:3] + RAILS[4:9])),
    "track": lambda: eye(X - 5.6, ZT + 6.6, -52, -3, fov=75),
    "tail": lambda: eye(X - 24, ZT + 5.6, 62, -3, fov=75),
    "high": lambda: eye(X - 3.5, ZT + 9.5, -52, -24, 9, 70),
    "near": lambda: eye(X - 14.2, ZT + 5.2, 22, -2, fov=80),
    "end": lambda: eye(X - 14.6, ZT + 4.0, 4, 20, fov=24),
    "cend": lambda: eye(X - 7.6, ZT + 4.0, 4, 20, fov=24),
    "well": lambda: eye(X - 17.5, ZT + 5.4, -8, -38, 5.6, 60),
    "trackside": lambda: eye(X - 20.9, ZT + 7.4, 43, 9, fov=62, w=1632, h=720),
    "above": lambda: eye(X - 5.2, ZT + 16.5, -13, -26, 17, 41, w=1632, h=640),
    "turret": lambda: P.Place(lib, "t", SIZE, ground, TRAIN + RAILS + [("artillery-turret", (X - 17.5, ZT + 5.5), 0, 0, {"aim": .12})], WHO).eye(dict(pos=((X - 20.5) * 16, 1.6 * 8, (ZT + 12) * 16), yaw=30, pitch=8, fov=62), 1632, 720, 30),
    "shapes": lambda: black(ortho(R.iso(1), [(A, (4, 4), 8, 0, None), (A, (12, 4), 8, 0, {"aim": .4, "progress": 1}), ("artillery-turret", (18, 5), 8, 0, {"aim": .4}), ("cargo-wagon", (24, 4), 8, 0, None)])),
    "locker": lambda: eye(X - 14.6, ZT + 4.0, -14, -2, fov=70),
}
if __name__ == "__main__":
    out.mkdir(exist_ok=True)
    name, want = sys.argv[1], [a for a in sys.argv[2:] if a not in ("ao", "final")]
    ims = [V[v]() for v in want]
    W = max(i.width for i in ims)
    im = Image.new("RGB", (W, sum(i.height + 12 for i in ims) - 12), P.BG)
    y = 0
    for i in ims:
        im.paste(i, ((W - i.width) // 2, y))
        y += i.height + 12
    im.save(out / (name + ".png"))
    print(out / (name + ".png"), im.size)
