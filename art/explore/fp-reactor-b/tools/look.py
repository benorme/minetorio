"""Scratch views: python3 look.py out.png [alone|quad|top|eye|night ...]"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "art/explore/_shared2")]
sys.dont_write_bytecode = True
import present as P
import render as R
from PIL import Image
KEY = "nuclear-reactor"
lib = P.load("fp-reactor-b")
out = Path(sys.argv[1])
import shutil
tmp = out / "models"                                # my models, and the heat pipe as it stands today
shutil.copytree(lib.dir, tmp, dirs_exist_ok=True)
for f in (ROOT / "local/art-directions/fp-heat/models").glob("heat-pipe*"):
    shutil.copy(f, tmp)
lib.dir = tmp
NIGHT = (.19, .21, .30)


def night(c):
    day = c.image()
    im = day.point([int(i * d) for d in NIGHT for i in range(256)])
    im.paste(day, (0, 0), c.lit_mask())
    return im


def items(n):
    return [(KEY, (4 + 5 * i, 4 + 5 * j), 0, 0, None) for i in range(n[0]) for j in range(n[1])]


def place(n, people=()):
    return P.Place(lib, "k%d%d" % n, (8 + 5 * n[0], 8 + 5 * n[1]), lambda x, z: "grass", items(n), people)


def iso(n, k, dark=False, people=()):
    pl = place(n, people)
    (w, d) = pl.size
    up = 40
    cam = R.iso(k).to(d * 32 * k + 20, up * k)
    c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + up * k + 20)
    c.quads(lib, cam, P.ground_quads(lib, pl.key, pl.kind, 0, 0, w, d, dark=pl.dark) + pl.extra)
    for a, at, dr, sh, pose in pl.items:
        R.place(c, lib, cam, a, at, dr, sh, pose, exact=True)
    return night(c) if dark else c.image(P.BG)


def top(n, s, dark=False):
    qs = [q for a, at, *_ in items(n) for q in R.placed(lib.mesh(a), 5, 5, (at[0] - 3, at[1] - 3))]
    c = R.Canvas((5 * n[0] + 2) * 16 * s, (5 * n[1] + 2) * 16 * s).quads(lib, R.top(s), qs)
    if dark:
        return night(c)
    return c.image((110, 124, 84))


def eye(n, pos, yaw, pitch, dark=False, people=(), w=1100, h=720, fov=70):
    pl = place(n, people)
    c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
    qs = P.group(lib, pl.items) + pl.extra + P.ground_quads(lib, pl.key + "e", pl.kind, -40, -40, pl.size[0] + 40, pl.size[1] + 40, dark=pl.dark)
    c.quads(lib, R.Eye(w, h, tuple(v * 16 if i != 1 else v * 8 for i, v in enumerate(pos)), yaw, pitch, fov), qs)
    return (night(c) if dark else c.image()).crop((0, 0, w, int(h * .9)))


def joined(k=2, dark=False):
    """One reactor with heat pipes run up to it and inserters loading it."""
    its = [(KEY, (4, 4), 0, 0, None)]
    its += [("heat-pipe", (x, z), 0, 5, None) for x in (4, 6, 8) for z in (9, 10, 11)]
    its += [("heat-pipe", (x, z), 0, 10, None) for x in (9, 10, 11) for z in (4, 6, 8)]
    its += [("fast-inserter", (x, 9), 0, 0, None) for x in (5, 7)] + [("fast-inserter", (9, 5), 12, 0, None)]
    pl = P.Place(lib, "j", (13, 13), lambda x, z: "grass", its, [(9.6, 10.2)])
    im = pl.iso(k)
    return im.crop((im.width // 5, im.height // 8, im.width * 4 // 5, im.height * 15 // 16))


def company(dark=False):
    """In a yard with the machines it will stand among, two reactors joined."""
    for slug, key in (("fp-steam-engine", "steam-engine"), ("fp-accumulator", "accumulator"), ("fp-boiler", "boiler")):
        for f in (ROOT / "local/art-directions" / slug / "models").glob(key + "*"):
            shutil.copy(f, tmp)
    its = [(KEY, (1, 1), 0, 0, None), (KEY, (6, 1), 0, 0, None), ("substation", (1, 7), 0, 0, None), ("accumulator", (4, 7), 0, 0, None), ("steam-engine", (12, 1), 0, 0, None),
           ("assembling-machine-3", (7, 8), 0, 0, None), ("electric-furnace", (11, 8), 0, 0, None), ("lab", (2, 10), 0, 0, None), ("boiler", (6, 12), 0, 0, None)]
    return P.Place(lib, "c", (16, 15), lambda x, z: "grass", its, [(10.3, 7.2)]).iso(1)


def black():
    a = R.render(lib, R.iso(1), R.placed(lib.mesh(KEY), 5, 5, (0, 0)))[0]
    b = R.render(lib, R.Ortho((4, 0, 0), (0, -4, 0), (0, 0, 1)), lib.mesh(KEY))[0]
    im = Image.new("RGB", (a.width + b.width + 60, max(a.height, b.height) + 40), P.BG)
    x = 20
    for q in (a, b):
        im.paste((20, 20, 22), (x, im.height - 20 - q.height), q.getchannel("A").point(lambda v: 255 if v else 0))
        x += q.width + 20
    return im


def frames(vals=(0, .12, .25, .5)):
    """The rods through half a stroke, then the reactor idle: its light at a third."""
    ims = [R.render(lib, R.iso(2), R.placed(lib.mesh(KEY, 0, {"work": v}), 5, 5, (0, 0)))[0] for v in vals]
    idle = out / "idle"
    shutil.copytree(tmp, idle, dirs_exist_ok=True)
    lit, im = (Image.open(idle / (KEY + e)).convert("RGBA") for e in ("_e.png", ".png"))
    dark = Image.merge("RGBA", (*[c.point(lambda v: v * 2 // 5) for c in lit.split()[:3]], lit.getchannel("A")))
    im.paste(dark, (0, 0), lit.getchannel("A")), im.save(idle / (KEY + ".png")), dark.save(idle / (KEY + "_e.png"))
    lb = R.Library(idle, None, True)
    ims.append(R.render(lb, R.iso(2), R.placed(lb.mesh(KEY, 0, {"work": 0}), 5, 5, (0, 0)))[0])
    im = Image.new("RGB", (sum(i.width + 20 for i in ims), max(i.height for i in ims) + 20), P.BG)
    x = 10
    for i in ims:
        im.paste(i.convert("RGB"), (x, im.height - i.height - 10), P.mask_of(i))
        x += i.width + 20
    return im


def meet():
    """Where a heat pipe meets a contact, from a player's eyes."""
    its = [(KEY, (4, 4), 0, 0, None)] + [("heat-pipe", (x, z), 0, 5, None) for x in (4, 6, 8) for z in (9, 10, 11)] + [("fast-inserter", (x, 9), 0, 0, None) for x in (5, 7)]
    pl = P.Place(lib, "mt", (13, 13), lambda x, z: "grass", its, [(9.4, 9.6)])
    return pl.eye(dict(pos=(10.6 * 16, 12.8, 12.4 * 16), yaw=-38, pitch=12), 1100, 720).crop((0, 0, 1100, 640))


VIEWS = {
    "frames": frames, "meet": meet,
    "joined": joined, "company": company, "black": black,
    "alone": lambda: iso((1, 1), 2, people=[(6, 9.6)]),
    "alonenight": lambda: iso((1, 1), 2, True, people=[(6, 9.6)]),
    "quad": lambda: iso((2, 2), 1, people=[(8, 14.5)]),
    "quadnight": lambda: iso((2, 2), 1, True, people=[(8, 14.5)]),
    "top": lambda: top((2, 2), 6),
    "topnight": lambda: top((2, 2), 6, True),
    "eye": lambda: eye((1, 1), (11.2, 1.6, 13.0), -40, 20, people=[(6, 9.4)]),
    "eyenight": lambda: eye((1, 1), (11.2, 1.6, 13.0), -40, 20, True, people=[(6, 9.4)]),
    "foot": lambda: eye((1, 1), (7.6, 1.6, 11.3), -18, 14, people=[(5.4, 9.6)]),
    "quadeye": lambda: eye((2, 2), (15.6, 1.6, 19.5), -32, 16, people=[(8, 14.5)]),
    "alley": lambda: eye((2, 2), (9.0, 1.6, 16.2), 0, 14, people=[(8, 14.6)]),
    "alleynight": lambda: eye((2, 2), (9.0, 1.6, 16.2), 0, 14, True, people=[(8, 14.6)]),
    "fly": lambda: eye((2, 2), (15.5, 17, 19), -38, -32),
}
for v in sys.argv[2:]:
    im = VIEWS[v]()
    im.save(out / (v + ".png"))
    print(v, im.size)
