"""My own views: python3 look.py <name> [view ...]; views: side iso top front rear away coming high three"""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P, render as R                                  # noqa: E402
from PIL import Image                                             # noqa: E402
lib = P.load("fp-loco-b")
out = ROOT / "local/art-directions/fp-loco-b/sheets"
N = 3                                                             # wagons
X = 2 + N * 6                                                     # tiles, train heading east
G = 6 if "real" in sys.argv else 6
items = [("locomotive", (X, 8), 4, 0, None)] + [("cargo-wagon", (X - 6 * (i + 1), 8), 4, 0, None)for i in range(N)]
rails = [("straight-rail", (x, 8), 4, 0, None) for x in range(0, X + 12, 2)]
size = (X + 12, 18)
stone = lambda x, z: "stone" if 10 <= z < 13 else "grass"         # noqa: E731
who = [(X + 3, 10.3)]


def eye(x, z, yaw, pitch=0, y=1.6, fov=70, w=1280, h=640):
    return P.Place(lib, "t", size, stone, items + rails, who).eye(dict(pos=(x * 16, y * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov), w, h, 30)


def trim(c, s=2):
    im = Image.new("RGB", c.size, P.BG)
    im.paste(c.convert("RGB"), (0, 0), P.mask_of(c))
    return im


V = {
    "side": lambda: trim(R.render(lib, R.Ortho((3, 0, 0), (0, -3, 0), (0, 0, 1)), P.group(lib, items[:3] + rails[4:]))[0]),
    "west": lambda: trim(R.render(lib, R.Ortho((-3, 0, 0), (0, -3, 0), (0, 0, -1)), P.group(lib, items[:3] + rails[4:]))[0]),
    "top": lambda: trim(R.render(lib, R.top(3), P.group(lib, items[:3] + rails[4:]))[0]),
    "iso": lambda: trim(R.render(lib, R.iso(2), P.group(lib, items[:3] + rails[4:]))[0]),
    "front": lambda: trim(R.render(lib, R.Ortho((0, 0, -6), (0, -6, 0), (1, 0, 0)), P.group(lib, items[:1] + rails[-3:]))[0]),
    "three": lambda: eye(X + 8.6, 12.6, -58, 2),
    "coming": lambda: eye(X + 10.5, 10.6, -75, 3, 1.6),
    "away": lambda: eye(X - 3.2, 11.8, 48, 4),
    "tail": lambda: eye(-3.5, 11.5, 62, 3),
    "high": lambda: eye(X + 8, 15, -45, -32, 9),
    "back": lambda: eye(X - 8, 15, 52, -32, 9),
}
name, want = sys.argv[1], sys.argv[2:] or ["side", "iso", "top", "three"]
ims = [V[v]() for v in want]
W = max(i.width for i in ims)
im = Image.new("RGB", (W, sum(i.height + 12 for i in ims)), P.BG)
y = 0
for i in ims:
    im.paste(i, ((W - i.width) // 2, y))
    y += i.height + 12
im.save(out / (name + ".png"))
print(out / (name + ".png"), im.size)
