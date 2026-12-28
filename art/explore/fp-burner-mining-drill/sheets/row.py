"""The three drills in a row, ore side toward the viewer: at an angle, from above, from a player's eyes.

    nice python3 art/explore/fp-burner-mining-drill/sheets/row.py      writes sheets/row.png
"""
import sys
from pathlib import Path
from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P                                             # noqa: E402
import render as R                                              # noqa: E402


def ore(x, z):
    return "ore" if 1 <= x < 21 and 1 <= z < 7 else "grass"


def draw(slug="fp-burner-mining-drill"):
    lib = P.load(slug)
    row = [("burner-mining-drill", (2, 5), 8, 0, None), ("electric-mining-drill", (6, 4), 8, 0, None), ("big-mining-drill", (11, 2), 8, 0, None),
           ("burner-mining-drill", (18, 5), 0, 0, None)]
    row += [("transport-belt", (x, 7), 4, 0, None) for x in range(0, 17)]
    pl = P.Place(lib, "row", (22, 10), ore, row, [(4.4, 6), (17, 6.2), (9.6, 8.3)])
    a = pl.iso(2).convert("RGB")
    eyes = [pl.eye(dict(pos=(x * 16, 12.8, z * 16), yaw=y, pitch=p, fov=70), 1200, 720).convert("RGB") for x, z, y, p in ((5.2, 10.6, 10, 10), (.6, 9.4, 24, 9))]
    tops = []
    for k, n in ((0, "burner-mining-drill"), (1, "electric-mining-drill"), (2, "big-mining-drill")):
        tops.append(R.render(lib, R.top(6), lib.mesh(n, 0))[0])
    H = max(t.height for t in tops) + 40
    im = Image.new("RGB", (2400, 720 + H + a.height), P.BG)
    im.paste(eyes[0], (0, 0)), im.paste(eyes[1], (1200, 0))
    x = (2400 - sum(t.width for t in tops) - 160) // 2
    for t in tops:
        im.paste(t.convert("RGB"), (x, 720 + (H - t.height) // 2), P.mask_of(t))
        x += t.width + 80
    im.paste(a, ((2400 - a.width) // 2, 720 + H))
    im.save(P.OUT / slug / "sheets" / "row.png")


if __name__ == "__main__":
    draw()
