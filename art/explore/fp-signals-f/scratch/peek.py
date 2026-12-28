"""Junction scenes: python3 peek.py [studio|day|night|top]  ->  local/art-directions/fp-signals-f/peek-*.png"""
import sys
from pathlib import Path
R0 = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(R0 / "_shared2"))
import present as P, render as R                                 # noqa: E402,E401
from PIL import Image                                            # noqa: E402
D = R0.parents[1] / "local/art-directions/fp-signals-f"
lib = R.Library(D / "models")
S, C = "rail-signal", "rail-chain-signal"
BG = (185, 188, 190)


def flat(i):
    if i.mode != "RGBA":
        return i
    return Image.composite(i.convert("RGB"), Image.new("RGB", i.size, BG), i.getchannel("A").point(lambda v: 255 if v else 0))


def sheet(ims, name, wide=2000):
    x = y = rh = 0
    out = Image.new("RGB", (wide, 9000), BG)
    for i in map(flat, ims):
        if x and x + i.width > wide:
            x, y, rh = 0, y + rh + 8, 0
        out.paste(i, (x, y))
        x, rh = x + i.width + 8, max(rh, i.height)
    out.crop((0, 0, wide, y + rh)).save(D / ("peek-%s.png" % name))


# the junction: a line running east, one running north off it, a train held at the points
items = [("straight-rail", (x, 8), 4, 0, None) for x in range(0, 30, 2)] + [("straight-rail", (18, z), 0, 0, None) for z in range(0, 8, 2)] \
    + [("locomotive", (9, 8), 4, 0, None), ("cargo-wagon", (3, 8), 4, 0, None)] \
    + [(C, (16, 10), 4, 2, None), (S, (22, 10), 4, 0, None), (S, (2, 10), 4, 1, None), (S, (26, 10), 4, 2, None),
       (S, (24, 7), 12, 1, None), (C, (20, 1), 0, 0, None), (S, (17, 3), 8, 2, None), (S, (14, 7), 12, 0, None)]
pl = P.Place(lib, "q", (30, 14), lambda x, z: "stone" if 7 <= z < 11 else "grass", items, [(17.5, 11.3), (22.6, 6.2)])


def eye(x, z, yaw, pitch, night=False, h=1.6, fov=70, size=(996, 600)):
    w, d = pl.size
    qs = P.group(lib, pl.items) + pl.extra + P.ground_quads(lib, "qe", pl.kind, -40, -40, w + 40, d + 40, dark=pl.dark)
    c = R.Canvas(*size, (*P.SKY, 255), persp=True).quads(lib, R.Eye(*size, pos=(x * 16, h * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov), qs)
    return c.night(P.SKY) if night else c.image()


def iso(k=2, night=False):
    (w, d) = pl.size
    c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + 100)
    cam = R.iso(k).to(d * 32 * k + 20, 90)
    c.quads(lib, cam, P.ground_quads(lib, "q", pl.kind, 0, 0, w, d, dark=pl.dark) + pl.extra + P.group(lib, pl.items))
    return c.night(BG) if night else c.image(BG)


def plan(s, night=False):
    (w, d) = pl.size
    c = R.Canvas(int(w * 16 * s), int(d * 16 * s)).quads(lib, R.top(s), P.ground_quads(lib, "q", pl.kind, 0, 0, w, d, dark=pl.dark) + pl.extra + P.group(lib, pl.items))
    return c.night(BG) if night else c.image(BG)


E1, E2 = (11.8, 12.2, 62, 8), (30.4, 9, 275, 8)
if "far" in sys.argv:                                             # forty blocks off, and in black
    front = R.Ortho((3, 0, 0), (0, -3, 0), (0, 0, 1))
    its = [(n, (i * 1.8, 0), 0, i % 3, None) for i, n in enumerate([S, S, S, C, C, C])]
    dark = []
    for cam in (front, R.iso(2)):
        i = R.render(lib, cam, [q for n, at, d, s, _ in its for q in R.placed(lib.mesh(n, s), 1, 1, at, d)])[0]
        dark.append(Image.composite(Image.new("RGB", i.size, (0, 0, 0)), Image.new("RGB", i.size, BG), i.getchannel("A").point(lambda v: 255 if v else 0)))
    pl = P.Place(lib, "far", (20, 6), lambda x, z: "grass", [(n, (4 + i * 2, 2), 0, i % 3, None) for i, n in enumerate([S, S, S, C, C, C])], [])
    f = [eye(9.5, 23, 0, 4, night=n, size=(500, 300), fov=30) for n in (False, True)]
    sheet(dark + [i.resize((996, 598), 0) for i in f], "far")
    sys.exit()
if "junction" in sys.argv:
    sheet([eye(*E1), eye(*E1, night=True), eye(*E2), eye(*E2, night=True), plan(2.07), plan(2.07, True)], "junction")
    (D / "peek-junction.png").replace(D / "sheets/junction.png")
    sys.exit()
EYES = [(12.5, 11.6, 80, 6), (24.2, 9, 275, 8), (15.2, 12.6, 35, 4), (19, 9, 0, 6)]
for w in sys.argv[1:] or ["studio", "day", "night", "top"]:
    if w == "studio":
        its = [(n, (i * 1.5, 0), 0, i % 3, None) for i, n in enumerate([S, S, S, C, C, C])]
        qs = [q for n, at, d, s, _ in its for q in R.placed(lib.mesh(n, s), 1, 1, at, d)]
        bk = [q for i, (n, at, d, s, _) in enumerate(its) for q in R.placed(lib.mesh(n, s), 1, 1, at, 8)]
        sd = [q for i, (n, at, d, s, _) in enumerate(its) for q in R.placed(lib.mesh(n, s), 1, 1, at, 4)]
        i4 = R.render(lib, R.iso(3), qs)[0]
        front = R.Ortho((6, 0, 0), (0, -6, 0), (0, 0, 1))
        ims = [i4, R.render(lib, R.iso(3), bk)[0], R.render(lib, front, qs)[0], R.render(lib, front, bk)[0], R.render(lib, front, sd)[0], R.render(lib, R.top(6), qs)[0],
               Image.composite(Image.new("RGB", i4.size, (0, 0, 0)), Image.new("RGB", i4.size, BG), i4.getchannel("A").point(lambda v: 255 if v else 0))]
        sheet(ims, "studio")
    elif w == "top":
        sheet([plan(2), plan(2, True), plan(1), plan(1, True), plan(.5), plan(.5, True)], "top", 976)
    else:
        n = w == "night"
        sheet([iso(1, n)] + [eye(*e, night=n) for e in EYES], w)
