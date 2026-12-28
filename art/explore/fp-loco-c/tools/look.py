"""Look at the train: trackside, above, coming and going, three wagons behind.
    look.py [name ...]    names: side front three away top iso ortho; default all
Writes sheets/look-<name>.png."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[2] / "_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402

SLUG = "fp-loco-c"
OUT = HERE.parents[4] / "local/art-directions" / SLUG / "sheets"
lib = P.load(SLUG)
# heading east on z 10..12: engine nose at x 34, three wagons behind it
N = 40
train = [("locomotive", (28, 10), 4, 0, None)] + [("cargo-wagon", (x, 10), 4, 0, None) for x in (22, 16, 10)]
rails = P.track(lib, 0, 10, N)


def place(items, people=()):
    return P.Place(lib, "t%d" % len(items), (N, 22), lambda x, z: "stone" if 9 <= z < 13 else "grass", items, people)


V = {   # tile position (x, z), yaw (90 looks east), pitch, height in blocks
    "side": ((31, 16.6), 0, 7, 1.6), "front": ((37.4, 12.7), 292, 12, 1.6), "three": ((36.6, 15.4), 312, 9, 1.6),
    "away": ((24.4, 14.6), 55, 8, 1.6), "run": ((37.4, 14.6), 310, -8, 4.6), "face": ((36.6, 10.9), 270, 15, 1.6),
    "door": ((32.6, 14.6), 350, 12, 1.6), "tail": ((25.6, 14.4), 40, 12, 1.6),
}


def eye(name, w=1100, h=620):
    pos, yaw, pitch, up = V[name]
    return place(rails + train, [(33.6, 13.2)]).eye(dict(pos=(pos[0] * 16, up * 8, pos[1] * 16), yaw=yaw, pitch=pitch), w, h, 24)


def flat(cam, items):
    c = R.render(lib, cam, P.group(lib, items))[0]
    im = P.Image.new("RGB", (c.width + 40, c.height + 40), P.BG)
    im.paste(c.convert("RGB"), (20, 20), P.mask_of(c))
    return im


def stack(ims, cols=1):
    w = max(i.width for i in ims)
    rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]
    im = P.Image.new("RGB", (w * cols, sum(max(i.height for i in r) for r in rows)), P.BG)
    y = 0
    for r in rows:
        for k, i in enumerate(r):
            im.paste(i, (k * w, y))
        y += max(i.height for i in r)
    return im


def make(name):
    if name == "eyes":
        return stack([eye(n) for n in ("three", "front", "side", "away")], 2)
    if name == "close":
        return stack([eye(n, 1100, 760) for n in ("face", "run", "door", "tail")], 2)
    if name in V:
        return eye(name)
    if name == "top":
        return flat(R.top(5), P.track(lib, 21, 10, 14) + train[:2])
    if name == "ortho":                                          # side, front, rear at 8 px a unit
        k = 5
        one = [("locomotive", (0, 0), 0, 0, None)]
        a = flat(R.Ortho((0, 0, -k), (0, -k, 0), (1, 0, 0)), one + [("cargo-wagon", (0, 7), 0, 0, None)])
        b = flat(R.Ortho((-2 * k, 0, 0), (0, -2 * k, 0), (0, 0, -1)), one)
        c = flat(R.Ortho((2 * k, 0, 0), (0, -2 * k, 0), (0, 0, 1)), one)
        ends = P.Image.new("RGB", (b.width + c.width, max(b.height, c.height)), P.BG)
        ends.paste(b, (0, 0)), ends.paste(c, (b.width, 0))
        return stack([a, ends])
    if name == "iso":
        return flat(R.iso(2), P.track(lib, 21, 10, 14) + train[:2])
    if name == "iso2":                                           # from the south-east, train heading south and away north
        return flat(R.iso(2), [("locomotive", (4, 7), 8, 0, None), ("cargo-wagon", (4, 1), 8, 0, None), ("locomotive", (12, 0), 0, 0, None), ("cargo-wagon", (12, 7), 0, 0, None)])


for n in sys.argv[1:] or ("eyes", "top", "ortho", "iso"):
    P.save(make(n), OUT / ("look-%s.png" % n))
    print(n)
