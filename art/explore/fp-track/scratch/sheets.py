"""The two pictures for the owner. Usage: sheets.py curves | raised"""
from yard import *
W = 2200


def framed(big, small, path, title, line):
    k = W / big.width
    big = big.resize((W, round(big.height * k)), Image.LANCZOS) if k < 1 else big
    out = Image.new("RGB", (W, 0), P.BG)
    h = sum(max(i.height for i in r) + 10 for r in small)
    out = Image.new("RGB", (W, big.height + h), P.BG)
    out.paste(big, ((W - big.width) // 2, 0))
    y = big.height + 10
    for r in small:
        x = 0
        for i in r:
            out.paste(i, (x, y))
            x += i.width + 10
        y += max(i.height for i in r) + 10
    P.headed(out, title, line).save(path)
    print(path, out.size)


if sys.argv[1] == "curves":
    size = (34, 29)
    main = Track(0, 20, 4).go("S" * 17)
    round_ = Track(16, 20, 4).go("LLLL", True).go("SSS")
    slant = Track(2, 20, 4).go("LL", True).go("SSSSRRSSS")
    side = Track(4, 20, 4).go("R", True).go("SSL").go("S" * 6)
    ts = [main, round_, slant, side]
    tr = [(round_, "locomotive", 18.5), (round_, "cargo-wagon", 11.5)]
    ppl = [(22, 13)]
    qs, g = quads(ts, tr, [], ppl, size)
    a = iso(size, g + qs, 1, 40)
    tz = R.top(4).to(-14 * 64, -13 * 64)                         # straight down on the turnout, two pixels to a texel
    c = R.Canvas(1095, 620)
    t = c.quads(lib, tz, [q for q in g] + [q for x in ts for q in x.quads()] + [q for n in tr for q in n[0].vehicle(*n[1:])]).image(P.BG)
    qs, g = quads(ts, tr, [], ppl, size, "e", 40)
    v = [eye(g + qs, (19.5, 1.6, 9.5), 118, -4, 1095, 620), eye(g + qs, (14.8, 1.6, 20), 78, -18, 1095, 620), eye(g + qs, (3.4, 1.6, 21.8), 62, -18, 1095, 620)]
    framed(a, [[v[0], v[1]], [v[2], t]], OUT / "sheets/curves.png", "Curved and diagonal track",
           "the approved straight's own rails, sleepers and ballast, laid along the line of every curve; a full quarter turn, three turnouts, a crossing")
else:
    size = (30, 48)
    low = Track(0, 27, 4).go("S" * 15)
    high = Track(22, 48, 0).go("SUSSSLSLSLLS")
    sup = [("rail-support", (x - 1.5, z - 1.5), d) for x, z, d in ((21.95, 22, 0), (19, 15, 15), (14, 9, 14), (5.5, 5, 4))]
    its = sup + [("assembling-machine-2", (8, 14), 0), ("assembling-machine-2", (11.0, 14), 0)]
    tr = [(high, "locomotive", 30), (high, "cargo-wagon", 23), (high, "cargo-wagon", 16), (low, "locomotive", 15.5), (low, "cargo-wagon", 8.5)]
    ppl = [(17.6, 24), (17.5, 40)]
    qs, g = quads([low, high], tr, its, ppl, size)
    a = iso(size, g + qs, 1, 60)
    qs, g = quads([low, high], tr, its, [], size, "e", 40)
    me = P.person(lib, 18.6, 24.4)
    v = [eye(g + qs + me, (14.6, 1.6, 23.4), 82, 12, 1095, 620), eye(g + qs, (25.5, 1.6, 24.4), 318, 16, 1095, 620),
         eye(g + qs, (26.6, 1.6, 38.5), 285, 4, 1095, 620), eye(g + qs, (20.4, 1.6, 20.2), 335, 26, 1095, 620)]
    framed(a, [[v[0], v[1]], [v[2], v[3]]], OUT / "sheets/raised.png", "Raised track and its ramp",
           "one in four over three bents of growing height, then the same track on two girders, a red line along its kerb; every raised piece is in this run")
