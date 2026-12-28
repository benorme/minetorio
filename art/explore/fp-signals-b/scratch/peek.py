"""A junction with several of each beside a train: above, from an angle, at eye level and at night."""
import math, sys; from pathlib import Path
sys.dont_write_bytecode = True
R0 = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R0 / "_shared2"))
import present as P, render as R
from PIL import Image
D = R0.parents[1] / "local/art-directions/fp-signals-b"
lib = P.load("fp-signals-b")
W, H = 34, 24
S, C = "rail-signal", "rail-chain-signal"
items = [("straight-rail", (x, 12), 4, 0, None) for x in range(0, W, 2)] + [("straight-rail", (20, z), 0, 0, None) for z in range(0, H, 2) if z != 12]
items += [("locomotive", (12, 12), 4, 0, None), ("cargo-wagon", (7, 12), 4, 0, None), ("cargo-wagon", (2, 12), 4, 0, None)]
sig = [(C, (18, 14), 4, 0), (S, (23, 14), 4, 0), (S, (28, 14), 4, 1), (S, (13, 14), 4, 2), (S, (8, 14), 4, 2), (S, (3, 14), 4, 1),       # eastbound
       (C, (23, 11), 12, 2), (S, (18, 11), 12, 1), (S, (28, 11), 12, 0), (S, (12, 11), 12, 0),                                            # westbound
       (C, (22, 15), 0, 2), (S, (22, 10), 0, 0), (S, (22, 5), 0, 1), (S, (22, 20), 0, 0),                                                # northbound
       (C, (19, 10), 8, 1), (S, (19, 15), 8, 0), (S, (19, 20), 8, 2), (S, (19, 4), 8, 0)]                                              # southbound
items += [(n, at, d, s, None) for n, at, d, s in sig]
kind = lambda x, z: "grass"
pl = P.Place(lib, "q", (W, H), kind, items, [(24, 15.5), (16.5, 16.2)])
only = sys.argv[1:]


def eye(x, z, yaw, pitch, w=960, h=600, y=1.6, night=False, fov=70):
    c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
    qs = P.group(lib, items) + pl.extra + P.ground_quads(lib, "qe", kind, -40, -40, W + 40, H + 40, dark=pl.dark)
    c.quads(lib, R.Eye(w, h, (x * 16, y * 8, z * 16), yaw, pitch, fov), qs)
    return c.night(P.SKY) if night else c.image()


def above(s, night=False):
    c = R.Canvas(int(W * 16 * s), int(H * 16 * s))
    c.quads(lib, R.top(s), P.ground_quads(lib, "q", kind, 0, 0, W, H, dark=pl.dark) + P.group(lib, items))
    return c.night(P.BG) if night else c.image(P.BG)


def sheet(ims, wd, f):
    y = x = rh = 0
    out = Image.new("RGB", (wd, 12000), P.BG)
    for i in ims:
        if x and x + i.width > wd:
            x, y, rh = 0, y + rh + 10, 0
        out.paste(i.convert("RGB"), (x, y)); x += i.width + 10; rh = max(rh, i.height)
    out.crop((0, 0, wd, y + rh)).save(D / f)


def black(k=3):
    out = Image.new("RGB", (900, 300), P.BG); x = 10
    for n in (S, C):
        im = R.render(lib, R.iso(k), lib.mesh(n, 0))[0]
        out.paste((0, 0, 0), (x, 20), P.mask_of(im)); x += im.width + 30
        im = R.render(lib, R.top(k * 2), lib.mesh(n, 0))[0]
        out.paste((0, 0, 0), (x, 20), P.mask_of(im)); x += im.width + 30
    return out


if __name__ == "__main__":
    full = above(4)
    crop = full.crop((14 * 64, 8 * 64, 30 * 64, 18 * 64))
    n4 = above(4, True)
    small = [im.resize((im.width // q, im.height // q), Image.BOX) for q in (4, 8) for im in (full, n4)]
    sheet([crop, n4.crop((14 * 64, 8 * 64, 30 * 64, 18 * 64))] + small, 2080, "peek-above.png")
    sheet([pl.iso(2).crop((900, 500, 2700, 1500)), black()], 1810, "peek-iso.png")
    v = [(24.4, 16.2, -62, 0), (16.6, 17.4, 40, 0), (22.8, 18.6, -8, 0), (10, 15.4, 88, -4)]
    ims = [eye(*a) for a in v] + [eye(*a, night=True) for a in v[:2]] + [eye(17.6, 13, 88, -10, y=3.6), eye(17.6, 13, 88, -10, y=3.6, night=True)]
    sheet(ims, 1940, "peek-eye.png")
    a, b, c = pl.iso(2).crop((900, 640, 2700, 1340)), eye(17.6, 13, 88, -10, 895, 500, 3.6), eye(16.6, 17.4, 40, -4, 895, 500, night=True)
    sheet([a, b, c], 1800, "junction.png")
