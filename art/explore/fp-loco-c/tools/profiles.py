"""Step one: six side profiles and their plans as flat black shapes, one scale,
a player beside each and a wagon behind. Front to the left."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "local/art-directions/fp-loco-c/sheets/profiles.png"
K, BG, BLACK, RED, SOFT = 3, (182, 186, 189), (18, 19, 20), (126, 38, 32), (84, 88, 92)
RAIL = 11
F = lambda n: ImageFont.load_default(n)            # noqa: E731

# side: list of polygons (z, y) from the front coupler to the tail; plan: (z, half width) of the upper mass, drawn over the hull
UNDER = [(0, 26), (8, 14), (24, 14), (28, 20), (176, 20), (180, 14), (192, 14), (198, 26)]
HULL = [(-4, 26), (198, 26), (198, 58), (66, 58), (60, 50), (-1, 50)]
P = [
    ("1  Falling back", "One wedge: brow at the front, the roof falls straight to the wagon's rim",
     [HULL, [(34, 50), (28, 66), (16, 64), (22, 80), (30, 81), (194, 59), (194, 50)]], [(16, 25), (30, 25), (196, 13)]),
    ("2  Level roof, brow at one end", "The real 1950s layout: one height throughout",
     [HULL, [(34, 50), (28, 62), (16, 62), (22, 76), (190, 76), (196, 70), (196, 50)]], [(16, 25), (190, 25), (196, 20)]),
    ("3  Head, neck, low body", "Brow and cab as a block, everything behind at one low height",
     [HULL, [(34, 50), (28, 66), (14, 64), (22, 84), (62, 84), (76, 62), (196, 60), (196, 50)]], [(14, 27), (62, 27), (76, 17), (196, 17)]),
    ("4  Two heads, sagging back", "A brow at each end, a saddle between",
     [HULL, [(34, 50), (28, 64), (16, 63), (22, 80), (34, 80), (98, 64), (162, 80), (174, 80), (180, 63), (168, 64), (162, 50)]],
     [(16, 25), (34, 25), (98, 15), (162, 25), (180, 25)]),
    ("5  Shoulder hump", "Brow low, the mass behind it like a bison",
     [HULL, [(34, 50), (28, 62), (16, 61), (20, 70), (62, 84), (84, 84), (196, 60), (196, 50)]], [(16, 22), (62, 27), (84, 27), (196, 13)]),
    ("6  Long muzzle, cab set back", "A bonnet before the brow, the mass in the middle",
     [HULL, [(74, 50), (68, 66), (54, 64), (62, 82), (72, 82), (196, 60), (196, 50)]], [(54, 25), (72, 25), (196, 13)]),
]


def main():
    W, RH = 1500, 470
    im = Image.new("RGB", (W * 2, 90 + RH * 3), BG)
    d = ImageDraw.Draw(im)
    d.text((40, 24), "Brow: six profiles, the plan of each under it. Front to the left; a wagon behind; the figure is a player.", BLACK, F(30))
    for i, (name, why, side, plan) in enumerate(P):
        ox, oy = 150 + i % 2 * W, 90 + i // 2 * RH + 340
        X = lambda z: ox + z * K                    # noqa: E731
        d.text((ox - 100, oy - 335), name, BLACK, F(26)), d.text((ox - 100, oy - 302), why, SOFT, F(19))
        d.rectangle((X(-40), oy - RAIL * K, X(398), oy - RAIL * K + 6), SOFT)
        poly = lambda pts: d.polygon([(X(z), oy - y * K) for z, y in pts], BLACK)       # noqa: E731
        poly(UNDER)
        for p in side:
            poly(p)
        for z in (22, 41, 60, 136, 155, 174, 244, 272, 340, 368):
            r = 8
            d.ellipse((X(z - r), oy - (RAIL + 2 * r) * K, X(z + r), oy - RAIL * K), BLACK)
        poly([(-14, 24), (0, 24), (0, 32), (-14, 32)]), poly([(198, 24), (222, 24), (222, 32), (198, 32)])
        poly([(222, 22), (386, 22), (386, 50), (384, 58), (224, 58), (222, 50)])
        for lo, hi, a, b in ((-32, -26, 0, 11), (-34, -24, 11, 22), (-32, -26, 22, 29)):
            d.rectangle((X(lo), oy - b * K, X(hi), oy - a * K), SOFT)
        # plan at one third
        q, py = 1.5, oy + 62
        Z = lambda z: ox + z * q                    # noqa: E731
        d.rectangle((Z(-2), py - 29 * q, Z(198), py + 29 * q), SOFT)
        d.rectangle((Z(222), py - 29 * q, Z(386), py + 29 * q), SOFT)
        d.polygon([(Z(z), py - w * q) for z, w in plan] + [(Z(z), py + w * q) for z, w in plan[::-1]], BLACK)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    im.save(OUT)


main()
