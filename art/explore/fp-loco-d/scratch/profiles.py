"""Six side profiles, plans and front views of idea D as flat black shapes, one scale."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
OUT = Path(__file__).resolve().parents[4] / "local/art-directions/fp-loco-d/sheets/profiles.png"
S, SS = 4, 2                                   # px per texel, supersample
K, G, BG, R = (18, 19, 20), (150, 154, 158), (190, 194, 197), (126, 38, 32)
F = lambda n: ImageFont.load_default(n * SS)   # noqa: E731

# side: (z, y) top line from the front coupler to the tail; crease: extra side lines; plan: (z, half width); front: (half width, y)
V = [
 dict(n="1  Axe", t="Vertical prow at full height, level ridge, gable tail",
      side=[(8, 14), (8, 72), (184, 72), (184, 26), (174, 26), (12, 26)], lines=[[(8, 72), (44, 54), (184, 54)], [(44, 54), (44, 26)]],
      plan=[(8, 0), (44, 26), (184, 26)], front=[(0, 72), (26, 54), (26, 26), (14, 14), (0, 14)]),
 dict(n="2  Shark", t="Low raked prow, V screens above, stepped down behind the cab",
      side=[(4, 14), (16, 48), (30, 52), (44, 80), (74, 80), (80, 70), (184, 70), (184, 26), (12, 26)], lines=[[(16, 48), (46, 46), (184, 46)], [(44, 80), (54, 64), (74, 64)], [(46, 46), (40, 26)]],
      plan=[(4, 0), (46, 26), (184, 26)], front=[(0, 80), (20, 64), (26, 46), (26, 26), (14, 14), (0, 14)]),
 dict(n="3  Hatchet", t="One raked prow to a peak over the cab, then the ridge falls straight to the tail",
      side=[(4, 14), (26, 80), (184, 56), (184, 26), (12, 26)], lines=[[(26, 80), (62, 59), (184, 40)], [(62, 59), (50, 26)]],
      plan=[(4, 0), (56, 26), (184, 26)], front=[(0, 80), (26, 59), (26, 26), (14, 14), (0, 14)]),
 dict(n="4  Clipper", t="Prow leans out at the top like a ship's bow; ridge falls away",
      side=[(20, 14), (4, 78), (184, 60), (184, 26), (26, 26)], lines=[[(4, 78), (52, 56), (184, 42)], [(52, 56), (58, 26)]],
      plan=[(4, 0), (54, 26), (184, 26)], front=[(0, 78), (26, 56), (24, 26), (12, 14), (0, 14)]),
 dict(n="5  Arrow", t="Broad V head for the cab; behind it a narrow ridged engine cover between walkways",
      side=[(4, 14), (24, 76), (76, 76), (78, 70), (176, 70), (184, 48), (184, 26), (12, 26)], lines=[[(24, 76), (52, 56), (78, 56), (78, 32)], [(78, 32), (184, 32)], [(52, 56), (44, 26)]],
      plan=[(4, 0), (52, 27), (78, 27), (78, 17), (176, 17), (184, 6)], front=[(0, 76), (27, 56), (27, 26), (14, 14), (0, 14)]),
 dict(n="6  Keel", t="A prow at both ends, the ridge a dead straight keel between them",
      side=[(4, 14), (20, 68), (172, 68), (188, 14), (180, 26), (12, 26)], lines=[[(20, 68), (58, 46), (134, 46), (172, 68)], [(58, 46), (50, 26)], [(134, 46), (142, 26)]],
      plan=[(4, 0), (58, 26), (134, 26), (188, 0)], front=[(0, 68), (26, 46), (26, 26), (14, 14), (0, 14)]),
]


def draw(d, v, ox, oy, black=True):
    q = lambda z, y: ((ox + z * S) * SS, (oy - y * S) * SS)          # noqa: E731
    fill = K
    d.line([q(-14, 10.5), q(372, 10.5)], K, S * SS)                  # rail
    d.polygon([q(*p) for p in v["side"]], fill)
    d.rectangle([*q(-3, 27), *q(8, 22)], fill), d.rectangle([*q(184, 27), *q(200, 22)], fill)
    for c in (42, 150):
        d.rectangle([*q(c - 22, 27), *q(c + 22, 15)], fill)
        for a in (-14, 14):
            d.ellipse([*q(c + a - 7, 25), *q(c + a + 7, 11)], fill)
    d.rectangle([*q(74, 27), *q(118, 14)], fill)
    for ln in v["lines"]:
        d.line([q(*p) for p in ln], G, 2 * SS)
    # a wagon behind: sill at 32, rim at 58
    w0 = 196
    d.polygon([q(w0 + 6, 32), q(w0 + 4, 58), q(w0 + 156, 58), q(w0 + 154, 32)], fill), d.rectangle([*q(w0 + 4, 32), *q(w0 + 156, 26)], fill)
    for c in (w0 + 32, w0 + 128):
        d.rectangle([*q(c - 20, 27), *q(c + 20, 15)], fill)
        for a in (-13, 13):
            d.ellipse([*q(c + a - 7, 25), *q(c + a + 7, 11)], fill)
    p = -26                                                          # the player
    d.rectangle([*q(p - 2, 11), *q(p + 2, 0)], (96, 100, 104)), d.rectangle([*q(p - 2, 22), *q(p + 2, 11)], (96, 100, 104)), d.rectangle([*q(p - 3, 29), *q(p + 3, 22)], (96, 100, 104))
    # plan under it
    py = oy + 46 * S
    q2 = lambda z, x: ((ox + z * S) * SS, (py + x * S) * SS)         # noqa: E731
    pl = v["plan"]
    d.polygon([q2(z, -x) for z, x in pl] + [q2(z, x) for z, x in reversed(pl)], fill)
    if v["n"].startswith("5"):
        d.rectangle([*q2(78, -27), *q2(184, 27)], outline=K, width=2 * SS)
    d.line([q2(pl[0][0], 0), q2(184 if pl[-1][1] else pl[-1][0], 0)], G, 2 * SS)
    d.rectangle([*q2(w0 + 4, -26), *q2(w0 + 156, 26)], fill), d.rectangle([*q2(w0 + 9, -21), *q2(w0 + 151, 21)], G)
    # front
    fx = ox + 420 * S
    q3 = lambda x, y: ((fx + x * S) * SS, (oy - y * S) * SS)         # noqa: E731
    fr = v["front"]
    d.polygon([q3(-x, y) for x, y in fr] + [q3(x, y) for x, y in reversed(fr)], fill)
    d.line([q3(0, fr[0][1]), q3(0, 14)], G, 2 * SS), d.rectangle([*q3(-15, 22), *q3(-11, 11)], K), d.rectangle([*q3(11, 22), *q3(15, 11)], K)
    d.rectangle([*q3(38, 29), *q3(48, 0)], (96, 100, 104))


W, H = 1960, 800
im = Image.new("RGB", (W * 2 * SS, (H * 3 + 40) * SS), BG)
d = ImageDraw.Draw(im)
for i, v in enumerate(V):
    x, y = (i % 2) * W, (i // 2) * H + 60
    d.text(((x + 40) * SS, (y - 30) * SS), v["n"], K, F(34)), d.text(((x + 260) * SS, (y - 20) * SS), v["t"], (70, 74, 78), F(22))
    draw(d, v, x + 150, y + 380)
im = im.resize((im.width // SS, im.height // SS), Image.LANCZOS)
im.save(OUT)
im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(OUT.parent / "_profiles_small.png")
