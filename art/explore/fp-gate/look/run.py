"""Working views the presenter has no sheet for: a gateway of three in a wall with corners, and
one with a track through it, from above and at eye level, shut, half open and open.

    python3 art/explore/fp-gate/look/run.py [iso] [top] [eyes] [states] [silhouette]"""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P, render as R                                 # noqa
from kit.heroes import OUT                                       # noqa
from PIL import Image
S = "fp-gate"
out = OUT / S / "sheets"
out.mkdir(exist_ok=True)
lib = P.load(S)
W, G = "stone-wall", "gate"
SIZE = (20, 15)


def scene(p, train=False):
    """South wall z 10, x 2 to 13, with a gateway of three at 6 to 8; east wall x 13, north to z 3, a
    gateway of two at z 6, 7 with a track through it running east and west."""
    walls = {(x, 10) for x in range(2, 14) if x not in (6, 7, 8)} | {(13, z) for z in range(2, 10) if z not in (5, 6)} | {(2, z) for z in range(7, 10)}
    pose = {"progress": p}
    it = [(W, (x, z), 0, sum(b for b, q in ((1, (x, z - 1)), (2, (x + 1, z)), (4, (x, z + 1)), (8, (x - 1, z))) if q in walls), None) for x, z in sorted(walls)]
    it += [(G, (x, 10), 0, 0, pose) for x in (6, 7, 8)] + [(G, (13, z), 4, 0, pose) for z in (5, 6)]
    it += [("straight-rail", (x, 5), 4, 0, None) for x in range(0, 20, 2)]
    it += [("assembling-machine-2", (8, 1), 0, 0, None), ("gun-turret", (10, 7), 0, 0, None)] if lib.has("gun-turret") else [("assembling-machine-2", (4, 1), 0, 0, None)]
    if train:
        it += [("locomotive", (12, 5), 4, 0, None)]
    return P.Place(lib, "u", SIZE, lambda x, z: "grass", it, [(7.4, 11.6), (10.2, 9.0), (15.2, 7.6)])


EYES = (("in front of the gateway", (7.2, 14.2, 4, 3)), ("along the wall", (3.4, 12.0, 62, 4)), ("outside, at the track gate", (16.6, 8.0, -50, -4)), ("close to the gateway", (8.9, 11.9, -28, -4)))


def eye(pl, e, w=1000, h=640):
    x, z, yaw, pitch = e
    return pl.eye(dict(pos=(16 * x, 12.8, 16 * z), yaw=yaw, pitch=pitch), w, h)


which = sys.argv[1:] or ["iso", "top", "eyes", "states"]
if "iso" in which:
    a, b = scene(0).iso(2), scene(1).iso(2)
    im = Image.new("RGB", (a.width, a.height + b.height), P.BG)
    im.paste(a, (0, 0)), im.paste(b, (0, a.height))
    im.save(out / "run-iso.png")
if "train" in which:
    scene(1, True).iso(2).save(out / "run-train.png")
if "top" in which:
    ims = []
    for p in (0, 1):
        pl = scene(p)
        qs = P.group(lib, pl.items) + P.ground_quads(lib, "u", pl.kind, 0, 0, *SIZE, dark=pl.dark)
        ims.append(R.render(lib, R.top(4), qs)[0].convert("RGB"))
    im = Image.new("RGB", (ims[0].width, 2 * ims[0].height + 12), P.BG)
    im.paste(ims[0], (0, 0)), im.paste(ims[1], (0, ims[0].height + 12))
    im.save(out / "run-top.png")
if "eyes" in which:
    im = Image.new("RGB", (2012, 4 * 652), P.BG)
    for c, p in enumerate((0, 1)):
        pl = scene(p)
        for r, (_, e) in enumerate(EYES):
            im.paste(eye(pl, e), (c * 1012, r * 652))
    im.save(out / "run-eyes.png")
if "states" in which:                                            # one alone, between two wall ends: shut, half open, open
    im = Image.new("RGB", (3 * 900, 620 + 620), P.BG)
    for c, p in enumerate((0, .5, 1)):
        it = [(W, (5, 6), 0, 8, None), (G, (6, 6), 0, 0, {"progress": p}), (W, (7, 6), 0, 2, None), (W, (4, 6), 0, 2, None), (W, (8, 6), 0, 8, None)]
        pl = P.Place(lib, "s", (13, 13), lambda x, z: "grass", it, [(5.5, 7.6)])
        qs = P.group(lib, it) + pl.extra
        g = R.render(lib, R.iso(6), qs + P.ground_quads(lib, "s", pl.kind, 4, 5, 9, 9, dark=pl.dark))[0]
        g = g.resize((round(g.width * .62), round(g.height * .62)), Image.LANCZOS)
        im.paste(g.convert("RGB"), (c * 900 + (900 - g.width) // 2, 0), P.mask_of(g))
        im.paste(eye(pl, (7.3, 8.5, -24, -2), 892, 612), (c * 900, 628))
    im.save(out / "states.png")
if "silhouette" in which:
    ims = [P.R.render(lib, R.iso(5), lib.mesh(G, 0, {"progress": p}))[0] for p in (0, .5, 1)]
    im = Image.new("RGB", (1200, 420), P.PAPER)
    for i, c in enumerate(ims):
        im.paste(P.BLACK, (40 + i * 390, 380 - c.height), P.mask_of(c))
    im.save(out / "silhouette.png")
if "close" in which:                                             # the sunk gate near to, on bare ground and under a track
    im = Image.new("RGB", (2012, 1912), P.BG)
    pl = scene(1)
    for i, e in enumerate(((8.6, 11.8, -30, -22), (15.2, 6.4, -78, -20))):
        im.paste(eye(pl, e), (i * 1012, 0))
    qs = P.group(lib, pl.items) + P.ground_quads(lib, "u", pl.kind, 0, 0, *SIZE, dark=pl.dark)
    for i, (p, x, z) in enumerate(((1, 7.5, 10.5), (1, 13.5, 6), (0, 7.5, 10.5), (0, 13.5, 6))):
        q = qs if p else P.group(lib, scene(0).items) + P.ground_quads(lib, "u", pl.kind, 0, 0, *SIZE, dark=pl.dark)
        c, _, ox, oy = R.render(lib, R.iso(5), q)
        X, Y = (x - z) * 160 - ox, (x + z) * 80 - oy - (0 if p else 60)
        im.paste(c.convert("RGB").crop((round(X - 250), round(Y - 300), round(X + 250), round(Y + 300))), (i * 504, 660))
    im.crop((0, 0, 2012, 1264)).save(out / "close.png")
