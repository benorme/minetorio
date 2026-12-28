"""python3 peek.py [studio|close|day|night|top|junction]  ->  local/art-directions/fp-signals-d/peek-*.png"""
import sys
from pathlib import Path
R0 = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(R0 / "_shared2"))
import present as P, render as R                                 # noqa: E402,E401
from PIL import Image                                            # noqa: E402
D = R0.parents[1] / "local/art-directions/fp-signals-d"
lib = R.Library(D / "models")
train = R.Library(D.parent / "fp-loco-b/models")                 # the approved train, read from its own folder
for n in ("locomotive", "cargo-wagon"):
    lib.models[n] = train.model(n)
    lib.tex[lib.models[n]["texture"]] = train.texture(lib.models[n]["texture"])
S, C = "rail-signal", "rail-chain-signal"
BG = (185, 188, 190)


def flat(i):
    return Image.composite(i.convert("RGB"), Image.new("RGB", i.size, BG), i.getchannel("A").point(lambda v: 255 if v else 0)) if i.mode == "RGBA" else i


def sheet(ims, f, wide=2000):
    x = y = rh = 0
    out = Image.new("RGB", (wide, 9000), BG)
    for i in map(flat, ims):
        if x and x + i.width > wide:
            x, y, rh = 0, y + rh + 8, 0
        out.paste(i, (x, y))
        x, rh = x + i.width + 8, max(rh, i.height)
    out.crop((0, 0, wide, y + rh)).save(f)


# the junction: a line running north, one leaving it westward, the train held at the chain signal
items = [("straight-rail", (8, z), 0, 0, None) for z in range(0, 28, 2)] + [("straight-rail", (x, 6), 4, 0, None) for x in range(0, 8, 2)] \
    + [("locomotive", (8, 14), 0, 0, None), ("cargo-wagon", (8, 20), 0, 0, None)] \
    + [(C, (10, 12), 0, 2, None), (S, (10, 19), 0, 1, None), (S, (10, 26), 0, 0, None), (S, (10, 3), 0, 0, None),
       (S, (3, 5), 12, 0, None), (C, (7, 10), 8, 2, None), (S, (7, 1), 8, 1, None)]
pl = P.Place(lib, "q", (17, 28), lambda x, z: "stone" if 7 <= x < 11 or (x < 7 and 5 <= z < 9) else "grass", items, [(11.8, 12.4), (12.2, 4.6)])


def eye(x, z, yaw, pitch, night=False, h=1.6, fov=70, size=(996, 600), p=None):
    p = p or pl
    w, d = p.size
    qs = P.group(lib, p.items) + p.extra + P.ground_quads(lib, "qe", p.kind, -40, -40, w + 40, d + 40, dark=p.dark)
    c = R.Canvas(*size, (*P.SKY, 255), persp=True).quads(lib, R.Eye(*size, pos=(x * 16, h * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov), qs)
    return c.night(P.SKY) if night else c.image()


def iso(k=2, night=False):
    (w, d) = pl.size
    c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + 100)
    c.quads(lib, R.iso(k).to(d * 32 * k + 20, 90), P.ground_quads(lib, "q", pl.kind, 0, 0, w, d, dark=pl.dark) + pl.extra + P.group(lib, pl.items))
    return c.night(BG) if night else c.image(BG)


def plan(s, night=False):
    (w, d) = pl.size
    c = R.Canvas(int(w * 16 * s), int(d * 16 * s)).quads(lib, R.top(s), P.ground_quads(lib, "q", pl.kind, 0, 0, w, d, dark=pl.dark) + pl.extra + P.group(lib, pl.items))
    return c.night(BG) if night else c.image(BG)


def row(cam, d, its):
    return R.render(lib, cam, [q for i, (n, s) in enumerate(its) for q in R.placed(lib.mesh(n, s), 1, 1, (i * 1.25, 0), d)])[0]


EYES = [(12.6, 15.4, -30, 16), (9, 13.4, 0, 12), (9, 0, 180, 10), (13.6, 8.4, 222, 14)]
if __name__ == "__main__":
    for w in sys.argv[1:] or ["studio"]:
        out = D / ("peek-%s.png" % w)
        if w == "studio":
            its = [(S, 0), (S, 1), (S, 2), (C, 2), (C, 1), (C, 0)]
            front = lambda k: R.Ortho((2 * k, 0, 0), (0, -2 * k, 0), (0, 0, 1))      # noqa: E731
            i4 = row(R.iso(3), 0, its)
            black = Image.composite(Image.new("RGB", i4.size, (0, 0, 0)), Image.new("RGB", i4.size, BG), i4.getchannel("A").point(lambda v: 255 if v else 0))
            sheet([i4, row(R.iso(3), 8, its[2:4]), row(front(4), 0, its[1:4]), row(front(4), 8, its[2:4]), row(front(4), 4, its[2:4]), row(front(4), 12, its[3:4]), row(R.top(8), 0, its[2:4]),
                   black.resize((black.width // 2, black.height // 2)), black.resize((black.width // 8, black.height // 8))], out)
        elif w == "close":                                      # a player's look at both, by day and night
            a = P.Place(lib, "c", (8, 8), lambda x, z: "grass", [(S, (2, 3), 0, 0, None), (C, (4.5, 3), 0, 2, None)], [(3.5, 3.6)])
            sheet([eye(3.9, 7.2, 0, 9, size=(660, 760), p=a), eye(5.6, 6.2, -38, 14, size=(660, 760), p=a), eye(5.4, 6, -30, 14, True, size=(660, 760), p=a),
                   eye(3.6, 1, 180, 12, size=(660, 760), p=a), eye(6.4, .9, 215, 14, size=(660, 760), p=a), eye(1.3, .8, 145, 14, True, size=(660, 760), p=a)], out)
        elif w == "top":
            sheet([plan(2), plan(2, True), plan(.5), plan(.5, True)], out, 976)
        elif w == "junction":
            W, G = 2968, 8
            out = Image.new("RGB", (W, 820 + 700 + 896 + 2 * G), BG)
            for k, n in enumerate((False, True)):
                out.paste(iso(1, n), (k * 1488, 0))
                out.paste(eye(12.6, 15.0, -32, 17, night=n, size=(1480, 700)), (k * 1488, 828))
                out.paste(plan(2, n), (k * 552, 1536))
                out.paste(eye(9, -2.4, 180, 9, night=n, size=(928, 444)), (1104 + k * 936, 1536))
                out.paste(eye(9.2, 13.3, -12, 10, night=n, size=(928, 444)), (1104 + k * 936, 1988))
            out.save(D / "sheets/junction.png")
        elif w == "far":                                        # forty blocks off
            a = P.Place(lib, "f", (12, 4), lambda x, z: "grass", [(n, (1 + 1.6 * i, 1), 0, s, None) for i, (n, s) in enumerate([(S, 0), (S, 1), (S, 2), (C, 2), (C, 1), (C, 0)])], [(6, 2)])
            ims = [eye(5.6, 1 + t, 0, 4, n, size=(1000, 460), p=a).crop((250, 60, 750, 460)).resize((1000, 800), 0) for t in (10, 20) for n in (False, True)]
            sheet(ims, out, 2008)
        else:
            sheet([eye(*e, night=w == "night") for e in EYES], out)
