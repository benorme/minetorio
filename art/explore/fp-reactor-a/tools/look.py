"""Scratch views: python3 look.py out_dir [view ...]  (see VIEWS below)"""
import shutil
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
SLUG = Path(__file__).resolve().parents[1].name
sys.path[:0] = [str(ROOT / "art/explore/_shared2")]
sys.dont_write_bytecode = True
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
from PIL import Image                                            # noqa: E402
KEY = "nuclear-reactor"
lib = P.load(SLUG)
out = Path(sys.argv[1])
tmp = out / "models"                                # my models, and the heat pipe as it stands today
shutil.copytree(lib.dir, tmp, dirs_exist_ok=True)
for slug, key in (("fp-heat", "heat-pipe"), ("fp-heat", "heat-exchanger"), ("fp-steam-turbine", "steam-turbine"), ("fp-centrifuge", "centrifuge")):
    for f in (ROOT / "local/art-directions" / slug / "models").glob(key + "*"):
        shutil.copy(f, tmp)
lib.dir = tmp
NIGHT = (.19, .21, .30)
GRASS = lambda x, z: "grass"                                     # noqa: E731


def night(c):
    day = c.image()
    im = day.point([int(i * d) for d in NIGHT for i in range(256)])
    im.paste(day, (0, 0), c.lit_mask())
    return im


def items(n, work=None):
    return [(KEY, (4 + 5 * i, 4 + 5 * j), 0, 0, None if work is None else {"work": work + 7 * i + 3 * j}) for i in range(n[0]) for j in range(n[1])]


def place(n, people=(), work=None):
    return P.Place(lib, "k%d%d" % n, (8 + 5 * n[0], 8 + 5 * n[1]), GRASS, items(n, work), people)


def draw_iso(pl, k, dark):
    (w, d), up = pl.size, 60
    cam = R.iso(k).to(d * 32 * k + 20, up * k)
    c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + up * k + 20)
    c.quads(lib, cam, P.ground_quads(lib, pl.key, pl.kind, 0, 0, w, d, dark=pl.dark) + pl.extra)
    for a, at, dr, sh, pose in pl.items:
        R.place(c, lib, cam, a, at, dr, sh, pose, exact=True)
    im = night(c) if dark else c.image(P.BG)
    return im.crop((im.width // 6, im.height // 8, im.width * 5 // 6, im.height * 15 // 16))


def iso(n, k, dark=False, people=(), work=None):
    return draw_iso(place(n, people, work), k, dark)


def top(n, s, dark=False):
    qs = [q for a, at, *_ in items(n) for q in R.placed(lib.mesh(a), 5, 5, (at[0] - 3, at[1] - 3))]
    c = R.Canvas((5 * n[0] + 2) * 16 * s, (5 * n[1] + 2) * 16 * s).quads(lib, R.top(s), qs)
    return night(c) if dark else c.image((110, 124, 84))


def eye(n, pos, yaw, pitch, dark=False, people=(), w=1100, h=720, fov=70, pl=None):
    pl = pl or place(n, people)
    c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
    qs = P.group(lib, pl.items) + pl.extra + P.ground_quads(lib, pl.key + "e", pl.kind, -40, -40, pl.size[0] + 40, pl.size[1] + 40, dark=pl.dark)
    c.quads(lib, R.Eye(w, h, tuple(v * 16 if i != 1 else v * 8 for i, v in enumerate(pos)), yaw, pitch, fov), qs)
    return night(c) if dark else c.image()


def fed():
    """One reactor with heat pipes run up to it and inserters loading it."""
    its = [(KEY, (4, 4), 0, 0, None)]
    its += [("heat-pipe", (x, z), 0, 5, None) for x in (4, 6, 8) for z in (9, 10, 11)]
    its += [("heat-pipe", (x, z), 0, 10, None) for x in (9, 10, 11) for z in (4, 6, 8)]
    its += [("fast-inserter", (x, 9), 0, 0, None) for x in (5, 7)] + [("fast-inserter", (9, 5), 12, 0, None)]
    return P.Place(lib, "j", (13, 13), GRASS, its, [(9.6, 10.2)])


def plant():
    """Two joined, heat pipes to two exchangers, turbine, centrifuge, assembler."""
    its = [(KEY, (1, 1), 0, 0, None), (KEY, (6, 1), 0, 0, {"work": 12})]
    its += [("heat-pipe", (3, z), 0, 5, None) for z in (6, 7)] + [("heat-pipe", (8, z), 0, 5, None) for z in (6, 7)]
    its += [("heat-exchanger", (2, 8), 0, 0, None), ("heat-exchanger", (7, 8), 0, 0, None)]
    its += [("centrifuge", (12, 1), 0, 0, None), ("assembling-machine-3", (12, 6), 0, 0, None), ("steam-turbine", (11, 10), 0, 0, None), ("electric-furnace", (5, 11), 0, 0, None), ("substation", (1, 12), 0, 0, None)]
    return P.Place(lib, "c", (16, 15), GRASS, its, [(10.3, 7.2)])


def black():
    a = R.render(lib, R.iso(1), R.placed(lib.mesh(KEY), 5, 5, (0, 0)))[0]
    b = R.render(lib, R.Ortho((4, 0, 0), (0, -4, 0), (0, 0, 1)), lib.mesh(KEY))[0]
    im = Image.new("RGB", (a.width + b.width + 60, max(a.height, b.height) + 40), P.BG)
    x = 20
    for q in (a, b):
        im.paste((20, 20, 22), (x, im.height - 20 - q.height), q.getchannel("A").point(lambda v: 255 if v else 0))
        x += q.width + 20
    return im


VIEWS = {
    "black": black,
    "fed": lambda: draw_iso(fed(), 2, False), "fednight": lambda: draw_iso(fed(), 2, True),
    "plant": lambda: fullscene(False), "plantnight": lambda: fullscene(True),
    "alone": lambda: iso((1, 1), 3, people=[(6, 9.6)]),
    "alonenight": lambda: iso((1, 1), 2, True, people=[(6, 9.6)]),
    "quad": lambda: iso((2, 2), 1, people=[(8, 14.5)]),
    "quadnight": lambda: iso((2, 2), 1, True, people=[(8, 14.5)]),
    "top": lambda: top((2, 2), 6), "topnight": lambda: top((2, 2), 6, True), "top1": lambda: top((1, 1), 10),
    "eye": lambda: eye((1, 1), (11.2, 1.6, 13.0), -40, 14, people=[(6, 9.4)]),
    "eyenight": lambda: eye((1, 1), (11.2, 1.6, 13.0), -40, 14, True, people=[(6, 9.4)]),
    "foot": lambda: eye((1, 1), (7.6, 1.6, 11.3), -18, 12, people=[(5.4, 9.6)]),
    "footnight": lambda: eye((1, 1), (7.6, 1.6, 11.3), -18, 12, True, people=[(5.4, 9.6)]),
    "across": lambda: eye((1, 1), (3.0, 1.6, 17.5), 20, 6, w=1100, h=620, fov=50, people=[(6, 9.6)]),
    "acrossnight": lambda: eye((1, 1), (3.0, 1.6, 17.5), 20, 6, True, w=1100, h=620, fov=50, people=[(6, 9.6)]),
    "fedeye": lambda: eye((1, 1), (12.4, 1.6, 12.6), -42, 6, pl=fed()),
    "quadeye": lambda: eye((2, 2), (15.6, 1.6, 19.5), -32, 12, people=[(8, 14.5)]),
    "fly": lambda: eye((1, 1), (10.6, 14, 12.4), -42, -42),
    "flynight": lambda: eye((1, 1), (10.6, 14, 12.4), -42, -42, True),
}


def idle(draw):
    """What the game would draw at rest: the light turned down to a third."""
    keep = {n: (lib.dir / n).read_bytes() for n in (KEY + ".png", KEY + "_e.png")}
    lit, im = (Image.open(lib.dir / (KEY + s + ".png")).convert("RGBA") for s in ("_e", ""))
    dim = Image.merge("RGBA", (*[lit.getchannel(c).point(lambda v: round(v * .36)) for c in "RGB"], lit.getchannel("A")))
    im.paste(dim, (0, 0), lit.getchannel("A")), im.save(lib.dir / (KEY + ".png")), dim.save(lib.dir / (KEY + "_e.png"))
    lib.tex.clear(), lib.crops.clear(), lib.sprites.clear()
    pic = draw()
    for n, b in keep.items():
        (lib.dir / n).write_bytes(b)
    lib.tex.clear(), lib.crops.clear(), lib.sprites.clear()
    return pic


def moves():
    """Four moments of the bridge's crossing and the rods' stroke."""
    ims = [iso((1, 1), 1, work=w) for w in (0, 6, 12, 17)]
    im = Image.new("RGB", (ims[0].width * 2, ims[0].height * 2), P.BG)
    for i, q in enumerate(ims):
        im.paste(q, (i % 2 * q.width, i // 2 * q.height))
    return im


VIEWS["moves"] = moves
VIEWS["idle"] = lambda: idle(lambda: iso((1, 1), 2, people=[(6, 9.6)]))
VIEWS["idlenight"] = lambda: idle(lambda: iso((1, 1), 2, True, people=[(6, 9.6)]))


def fullscene(dark):
    return draw_iso(plant(), 1, dark)


for v in sys.argv[2:]:
    im = VIEWS[v]()
    im.save(out / (v + ".png"))
    print(v, im.size)
