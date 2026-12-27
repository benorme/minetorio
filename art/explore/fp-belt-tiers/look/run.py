"""The four tiers together: from above, from the south-east, from a player's eyes."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
from PIL import Image
import present as P, render as R
lib = P.load("fp-belt-tiers")
out = P.OUT / "fp-belt-tiers" / "sheets"
N = ["transport-belt", "fast-transport-belt", "express-transport-belt", "turbo-transport-belt"]
# a square turn each: north, bend east, then a lane of one tier after another
items = []
for i, n in enumerate(N):                       # four lanes side by side, each turning the corner
    x = 3 + i
    items += [(n, (x, z), 0, 0, None) for z in range(4 + i, 12)] + [(n, (x, 3 + i), 4, 2, None)]
    items += [(n, (a, 3 + i), 4, 0, None) for a in range(x + 1, 11)]
items += [(N[a // 2], (1 + a, 14), 4, 0, None) for a in range(8)]      # end to end
items += [(n, (9 + i * 1.5, 11), 0, 0, None) for i, n in enumerate(N)]
print({(n, s): len(lib.mesh(n, s)) for n in N for s in (0, 1, 2)})
p = P.Place(lib, "look", (16, 17), lambda x, z: "stone" if z < 9 else "grass", items, [(8.2, 12.6)])
p.iso(2).save(out / "mixed-iso.png")
im = Image.new("RGB", (16 * 64, 17 * 64))
qs = P.group(lib, items) + p.extra + P.ground_quads(lib, "look", p.kind, 0, 0, 16, 17, dark=p.dark)
c = R.Canvas(16 * 64, 17 * 64); c.quads(lib, R.top(4), qs); c.image(P.BG).save(out / "mixed-top.png")
eyes = [dict(pos=(5 * 16, 25.6 / 2 , 16.2 * 16), yaw=5, pitch=-10), dict(pos=(8.4 * 16, 12.8, 9.5 * 16), yaw=-60, pitch=-15), dict(pos=(11.8 * 16, 12.8, 13.2 * 16), yaw=0, pitch=-20), dict(pos=(5.3 * 16, 12.8, 16 * 16), yaw=42, pitch=-14)]
im = Image.new("RGB", (1920, 1080))
for i, e in enumerate(eyes):
    im.paste(p.eye(e, 956, 536), (i % 2 * 964, i // 2 * 544))
im.save(out / "mixed-eye.png")

# both bends of each, from outside the corner
for s in (1, 2):
    b = [(n, (4 + 3 * i, 4), 0, s, None) for i, n in enumerate(N)] + [(n, (4 + 3 * i, 3), 0, 0, None) for i, n in enumerate(N)]
    b += [(n, (4 + 3 * i + (-1 if s == 1 else 1), 4), 4 if s == 1 else 12, 0, None) for i, n in enumerate(N)]
    p = P.Place(lib, "b%d" % s, (17, 8), lambda x, z: "stone", b)
    im = Image.new("RGB", (1920, 1000))
    for i, n in enumerate(N):
        q = R.placed(lib.mesh(n, s), 1, 1, (0, 0), 0 if s == 1 else 4)
        c = R.render(lib, R.iso(6), q)[0]
        im.paste(c, (i * 480 + 40, 40), c)
        im.paste(p.eye(dict(pos=((4.5 + 3 * i + (.7 if s == 1 else -.7)) * 16, 12.8, 5.9 * 16), yaw=-25 if s == 1 else 25, pitch=-28, fov=60), 476, 500), (i * 480, 496))
    im.save(out / ("mixed-bend%d.png" % s))
