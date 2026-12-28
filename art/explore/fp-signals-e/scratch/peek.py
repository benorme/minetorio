"""Pictures for judging: python3 peek.py studio | junction   (junction -> sheets/junction.png)
Stands the approved train (fp-loco-b) on Field Plant's track beside both signals."""
import shutil
import sys
import tempfile
from pathlib import Path
R0 = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(R0 / "_shared2"))
import present as P, render as R                                 # noqa: E402,E401
from PIL import Image                                            # noqa: E402
ART = R0.parents[1] / "local/art-directions"
D = ART / "fp-signals-e"
S, C = "rail-signal", "rail-chain-signal"
BG = (185, 188, 190)
tmp = tempfile.TemporaryDirectory()
T = Path(tmp.name)
for src, names in ((ART / "bw-field/models", ("straight-rail",)), (ART / "fp-loco-b/models", ("locomotive", "cargo-wagon")), (D / "models", (S, C))):
    for n in names:
        for f in [src / (n + ".json"), *src.glob(n + ".png"), *src.glob(n + "_*.png")]:
            shutil.copy(f, T)
lib = R.Library(T)


def flat(i):
    if i.mode != "RGBA":
        return i
    return Image.composite(i.convert("RGB"), Image.new("RGB", i.size, BG), i.getchannel("A").point(lambda v: 255 if v else 0))


def sheet(ims, f, wide):
    x = y = rh = 0
    out = Image.new("RGB", (wide, 9000), BG)
    for i in map(flat, ims):
        if x and x + i.width > wide:
            x, y, rh = 0, y + rh + 10, 0
        out.paste(i, (x, y))
        x, rh = x + i.width + 10, max(rh, i.height)
    out.crop((0, 0, wide, y + rh)).save(f)
    print(f)


def black(i):
    return Image.composite(Image.new("RGB", i.size, (0, 0, 0)), Image.new("RGB", i.size, BG), i.getchannel("A").point(lambda v: 255 if v else 0))


def studio():
    its = [(n, (i * 1.6, 0), s) for i, (n, s) in enumerate([(S, 0), (S, 1), (S, 2), (C, 0), (C, 1), (C, 2)])]
    row = lambda d, keep=its: [q for n, at, s in keep for q in R.placed(lib.mesh(n, s), 1, 1, at, d)]      # noqa: E731
    front = R.Ortho((5, 0, 0), (0, -5, 0), (0, 0, 1))
    two = [(S, (0, 0), 2), (C, (2.2, 0), 2)]
    man = lambda x: [q for q in P.person(lib, x, .5)]            # noqa: E731
    big = R.Ortho((7, 0, 0), (0, -7, 0), (0, 0, 1))
    ims = [R.render(lib, front, row(0) + man(9.8))[0], R.render(lib, front, row(8))[0], R.render(lib, front, row(4))[0],
           R.render(lib, R.iso(3), row(0, [(S, (0, 0), 0), (S, (1.7, 0), 2), (C, (3.6, 0), 0), (C, (5.4, 0), 2)]))[0],
           black(R.render(lib, front, row(0, two) + man(4))[0]), black(R.render(lib, front, row(4, two))[0]), black(R.render(lib, R.iso(2), row(0, two))[0]),
           R.render(lib, R.top(8), row(0, two))[0]]
    sheet(ims, D / "peek-studio.png", 1900)


def junction():
    # a main line running east, a branch running north off it; trains held on both
    rails = [("straight-rail", (x, 8), 4, 0, None) for x in range(0, 30, 2)] + [("straight-rail", (18, z), 0, 0, None) for z in range(0, 8, 2)]
    items = rails + [("locomotive", (9, 8), 4, 0, None), ("cargo-wagon", (3, 8), 4, 0, None)] \
        + [(C, (16, 10), 4, 2, None), (C, (8, 10), 4, 1, None), (S, (22, 10), 4, 0, None), (S, (26, 10), 4, 2, None), (S, (2, 10), 4, 0, None),
           (S, (21, 7), 12, 1, None), (S, (25, 7), 12, 0, None), (C, (20, 1), 0, 0, None), (S, (20, 5), 0, 0, None), (S, (17, 3), 8, 2, None), (C, (14, 7), 12, 0, None)]
    pl = P.Place(lib, "q", (30, 14), lambda x, z: "stone" if 7 <= z < 11 else "grass", items, [(17.5, 11.3), (22.6, 6.2)])
    w, d = pl.size
    world = P.group(lib, pl.items) + pl.extra
    near = world + P.ground_quads(lib, "qe", pl.kind, -30, -30, w + 30, d + 30, dark=pl.dark)
    here = world + P.ground_quads(lib, "q", pl.kind, 0, 0, w, d, dark=pl.dark)
    W, H = 960, 580
    out = []
    for x, z, yaw, pitch in ((12.5, 11.6, 80, 9), (24.2, 9, 275, 8)):
        c = R.Canvas(W, H, (*P.SKY, 255), persp=True).quads(lib, R.Eye(W, H, pos=(x * 16, 12.8, z * 16), yaw=yaw, pitch=pitch, fov=70), near)
        out += [c.image(), c.night(P.SKY)]
    # the junction itself from the south-east, then straight down
    ox, oy = R.iso(1).at((18 * 16, 20, 8.6 * 16))
    c = R.Canvas(W, H).quads(lib, R.iso(1).to(W // 2 - ox, H // 2 - oy), here)
    out += [c.image(BG), c.night(BG)]
    c = R.Canvas(W, H).quads(lib, R.top(4).to(W // 2 - 18.5 * 64, H // 2 - 6.6 * 64), here)
    out += [c.image(BG), c.night(BG)]
    sheet(out, D / "sheets/junction.png", 1930)


globals()[sys.argv[1]]()
