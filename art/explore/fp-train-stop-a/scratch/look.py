"""The stop beside the train on the approved rail: two states, from above, on foot, by night, as a black shape."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P, render as R
from PIL import Image
OUT = ROOT / "local/art-directions/fp-train-stop-a"
lib = P.load("fp-train-stop-a")
W, D = 24, 12
def scene(shape, train=True):
    items = [("straight-rail", (x, 4), 4, 0, None) for x in range(0, 24, 2)] + [("train-stop", (14, 6), 4, shape, None)]
    if train:
        items += [("locomotive", (10, 4), 4, 0, None), ("cargo-wagon", (5, 4), 4, 0, None)]
    return P.Place(lib, "q%d%d" % (shape, train), (W, D), lambda x, z: "grass", items, [(17.5, 7.2)])
def eye(pl, x, z, yaw, pitch, w=960, h=600, night=False):
    s = dict(pos=(x * 16, 1.6 * 8, z * 16), yaw=yaw, pitch=pitch, fov=70)
    if not night:
        return pl.eye(s, w, h)
    c = R.Canvas(w, h, persp=True)
    qs = P.group(lib, pl.items) + pl.extra + P.ground_quads(lib, pl.key + "e", pl.kind, -48, -48, W + 48, D + 48, dark=pl.dark)
    return c.quads(lib, R.Eye(w, h, **s), qs).night(P.SKY)
def flat(im, bg=(185, 188, 190)):
    return Image.alpha_composite(Image.new("RGBA", im.size, (*bg, 255)), im).convert("RGB") if im.mode == "RGBA" else im.convert("RGB")
def sheet(ims, wd, f):
    x = y = rh = 0
    out = Image.new("RGB", (wd, 6000), (185, 188, 190))
    for i in ims:
        if x and x + i.width > wd:
            x, y, rh = 0, y + rh + 8, 0
        out.paste(i, (x, y)); x += i.width + 8; rh = max(rh, i.height)
    out.crop((0, 0, wd, y + rh)).save(OUT / f)
a, b, c = scene(1), scene(0), scene(0, False)
if "world" in sys.argv or len(sys.argv) == 1:
    sheet([eye(a, 19.5, 8.2, 292, 2), eye(b, 11.2, 8.8, 72, 4), eye(c, 9, 5, 80, 2), eye(scene(1, False), 9, 5, 80, 2),
           eye(c, 9, 5, 80, 2, night=True), eye(scene(1, False), 9, 5, 80, 2, night=True)], 1928, "eyes.png")
    a.iso(2).save(OUT / "iso.png")
if "shape" in sys.argv or len(sys.argv) == 1:
    ims = []
    for s in (0, 1):
        for d in (0, 8):
            qs = R.placed(lib.mesh("train-stop", s), 2, 2, (0, 0), d)
            ims.append(flat(R.render(lib, R.iso(4), qs)[0]))
    for s in (0, 1):
        qs = R.placed(lib.mesh("train-stop", s), 2, 2, (0, 0), 0)
        i = R.render(lib, R.iso(4), qs)[0]
        ims.append(Image.composite(Image.new("RGB", i.size, (0, 0, 0)), Image.new("RGB", i.size, (185, 188, 190)), i.getchannel("A")))
        ims.append(flat(R.render(lib, R.top(10), qs)[0]))
    sheet(ims, 1800, "shape.png")
if "above" in sys.argv or len(sys.argv) == 1:
    ims = []
    for pl in (b, a):
        c_ = R.Canvas(W * 64, D * 64)
        c_.quads(lib, R.top(4), P.ground_quads(lib, pl.key, pl.kind, 0, 0, W, D, dark=pl.dark) + P.group(lib, pl.items) + pl.extra).settle()
        ims += [c_.image(P.BG).crop((500, 150, 1300, 600)), c_.night(P.BG).crop((500, 150, 1300, 600))]
    far = [eye(p, 1, 10.5, 80, 3, 800, 450) for p in (scene(0, False), scene(1, False))]
    sheet(ims + far, 1608, "above.png")
