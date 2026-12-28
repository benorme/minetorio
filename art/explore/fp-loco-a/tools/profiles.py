"""Six side profiles and plans of the hill, flat black, one scale, player and wagon behind.
z runs left (front) to right; y up; rail top at 11; pixels of the model."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
from present import font, BG, INK, SOFT
S, SS = 3, 3
K = S * SS
BLACK, MID, PALE = (22, 23, 25), (88, 92, 96), (150, 155, 158)
W, RH = 1500, 432


def mir(pts, c=96):
    return pts + [(2 * c - z, y) for z, y in reversed(pts)]


def wheels(zs, r=8):
    return [(z, 11 + r, r) for z in zs]


# (name, note, upper outline from the front to the middle, wheels, belly (z0, z1, y0), plan: base half width at nose/cab, top half width nose/cab, cab half width base/top, cab z0, roof z0)
P = [
    ("1  Steeple", "one straight slope from beam to cab; upright cab. Clear, but it is a shunter with its bonnets cut down.",
     [(-8, 22), (-8, 36), (70, 62), (70, 84)], (14, 42, 150, 178), (62, 130, 13), (28, 28, 14, 14, 28, 28, 70, 70)),
    ("2  Three bodies", "level snouts with dropped noses on their own trucks, upright cab slung between. Honest, but old and boxy.",
     [(-8, 22), (-8, 40), (-1, 52), (62, 56), (62, 50), (66, 50), (66, 84)], (10, 32, 54, 138, 160, 182), (66, 126, 13), (22, 22, 18, 18, 28, 28, 66, 66)),
    ("3  Ingot", "one plate folded over two flat sides. Very simple; the cab disappears into it and it could be a car.",
     [(-8, 22), (-8, 33), (-3, 42), (62, 60), (82, 78)], (12, 34, 56, 136, 158, 180), (72, 120, 13), (28, 28, 26, 22, 28, 18, 34, 82)),
    ("4  Summit", "long snouts fall along the driver's line of sight; the cab is a trapezoid rising from the sill at the angle of the nose face.",
     [(-8, 22), (-8, 32), (-3, 32), (3, 45), (67, 61), (78, 81), (76, 81), (76, 84)], (10, 32, 54, 138, 160, 182), (70, 122, 13), (20, 28, 15, 15, 28, 21, 52, 78)),
    ("5  Ridge", "everything lower, a long roof. Fast, but the hill flattens into an ordinary cab unit.",
     [(-8, 22), (-8, 32), (-2, 42), (46, 54), (62, 72)], (12, 34, 56, 136, 158, 180), (72, 120, 13), (24, 28, 16, 20, 28, 24, 34, 62)),
    ("6  Beak", "undercut noses, visored cab. Aggressive, but it dives instead of rising, and it frowns.",
     [(-8, 22), (-4, 32), (-8, 47), (66, 62), (70, 78), (62, 80), (62, 84)], (10, 32, 54, 138, 160, 182), (68, 124, 13), (22, 28, 16, 16, 28, 25, 66, 62)),
]


def row(i, name, note, up, wh, belly, plan):
    im = Image.new("RGB", (W * SS, RH * SS), BG)
    d = ImageDraw.Draw(im)
    ox, oy = 60, 264
    sx = lambda z: (ox + (z + 20) * S) * SS                         # noqa: E731
    sy = lambda y: (oy - (y - 11) * S) * SS                         # noqa: E731
    pg = lambda pts, c=BLACK: d.polygon([(sx(z), sy(y)) for z, y in pts], c)      # noqa: E731
    d.rectangle((0, sy(11), W * SS, sy(9)), MID)
    pg(mir(up))
    pg([(belly[0], 24), (belly[0] + 4, belly[2]), (belly[1] - 4, belly[2]), (belly[1], 24)])
    for z, y, r in wheels(wh):
        d.ellipse((sx(z - r), sy(y + r), sx(z + r), sy(y - r)), BLACK)
        d.ellipse((sx(z - 2), sy(y + 2), sx(z + 2), sy(y - 2)), BG)
    for a in (-16, 200):
        pg([(a, 23), (a + 8, 23), (a + 8, 29), (a, 29)])
    pg([(-8, 24), (-13, 13), (-6, 13), (0, 24)]), pg([(200, 24), (205, 13), (198, 13), (192, 24)])
    # wagon behind: same sill, its ends at the nose face's angle
    w0 = 224
    pg([(w0 - 8, 22), (w0 - 8, 32), (w0 - 3, 32), (w0 + 10, 60), (w0 + 150, 60), (w0 + 163, 32), (w0 + 168, 32), (w0 + 168, 22)])
    for z in (w0 + 14, w0 + 40, w0 + 120, w0 + 146):
        d.ellipse((sx(z - 8), sy(27), sx(z + 8), sy(11)), BLACK)
    # player
    px = 412
    for a, b, lo, hi in ((-3, 3, 0, 11), (-5, 5, 11, 22), (-3, 3, 22, 29)):
        d.rectangle((sx(px + a), sy(hi), sx(px + b), sy(lo)), MID)
    # plan
    X = lambda z: (ox + (z + 20) * S) * SS                          # noqa: E731
    Y = lambda x: (354 + (x) * S * .72) * SS                        # noqa: E731
    bn, bc, tn, tc, cb, ct, cz, rz = plan
    pl = lambda pts, c: d.polygon([(X(z), Y(x)) for z, x in pts], c)           # noqa: E731
    pl([(-8, -28), (200, -28), (200, 28), (-8, 28)], MID)
    for m in (0, 1):
        f = (lambda z: 192 - z) if m else (lambda z: z)
        pl([(f(-3), -bn), (f(cz + 4), -bc), (f(cz + 4), bc), (f(-3), bn)], BLACK)
        pl([(f(2), -tn + 1), (f(rz), -tc + 1), (f(rz), tc - 1), (f(2), tn - 1)], (52, 55, 58))
    pl([(cz, -cb), (192 - cz, -cb), (192 - cz, cb), (cz, cb)], BLACK)
    pl([(rz, -ct), (192 - rz, -ct), (192 - rz, ct), (rz, ct)], PALE)
    pl([(w0 - 8, -28), (w0 + 168, -28), (w0 + 168, 28), (w0 - 8, 28)], BLACK)
    pl([(w0 + 11, -22), (w0 + 149, -22), (w0 + 149, 22), (w0 + 11, 22)], MID)
    im = im.resize((W, RH), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    d.text((24, 10), name, INK, font(24))
    d.text((230, 15), note, SOFT, font(17))
    return im


rows = [row(i, *p) for i, p in enumerate(P)]
pick = 3
im = Image.new("RGB", (W, 70 + RH * len(rows)), BG)
d = ImageDraw.Draw(im)
d.text((24, 18), "The hill: six profiles, with the plan of each, a wagon and a player at one scale", INK, font(28))
for i, r in enumerate(rows):
    im.paste(r, (0, 70 + i * RH))
    if i == pick:
        d.rectangle((6, 70 + i * RH + 2, W - 7, 70 + (i + 1) * RH - 4), None, (150, 40, 30), 4)
f = ROOT / "local/art-directions/fp-loco-a/sheets/profiles.png"
im.save(f)
print(f, im.size)
