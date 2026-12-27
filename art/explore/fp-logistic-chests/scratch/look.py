"""Scratch: the five in a row, from far above, and among machines."""
import sys
from pathlib import Path
E = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(E / "_shared2"))
import present as P, render as R, layout as L          # noqa: E402
from PIL import Image                                   # noqa: E402
lib = P.load("fp-logistic-chests")
out = P.OUT / "fp-logistic-chests" / "sheets"
out.mkdir(exist_ok=True)
K = ["storage-chest", "passive-provider-chest", "active-provider-chest", "requester-chest", "buffer-chest"]
row = [(k, (1 + 2 * i, 2), 0, 0, None) for i, k in enumerate(K + ["steel-chest"])]
p = P.Place(lib, "row", (13, 6), lambda x, z: "stone", row, [(0, 3)])
p.eye(dict(pos=(6.0 * 16, 1.6 * 8, 6.2 * 16), yaw=0, pitch=12, fov=80), 1600, 700).save(out / "look-row-eye.png")
p.iso(5).save(out / "look-row.png")
s = [("assembling-machine-3", (1, 1), 0, 0, None), ("assembling-machine-2", (9, 1), 0, 0, None), ("chemical-plant", (17, 1), 0, 0, None),
     ("electric-furnace", (1, 10), 0, 0, None), ("lab", (9, 10), 0, 0, None), ("electric-mining-drill", (17, 10), 0, 0, None), ("substation", (21, 6), 0, 0, None), ("beacon", (13, 10), 0, 0, None)]
s += [("express-transport-belt", (x, 7), 4, 0, None) for x in range(20)]
for i, x in enumerate((2, 10, 18)):
    s += [("fast-inserter", (x, 4), 8, 0, None), (K[(3, 3, 0)[i]], (x, 5), 0, 0, None), ("fast-inserter", (x + 1, 4), 0, 0, None), (K[(2, 4, 1)[i]], (x + 1, 5), 0, 0, None)]
    s += [("fast-inserter", (x, 9), 0, 0, None), (K[(3, 4, 1)[i]], (x, 8), 0, 0, None)]
s += [(K[i % 5] if i < 5 else K[(i * 7 + i // 5) % 5], (5.0 + i % 3, 1 + i // 3), 0, 0, None) for i in range(12)]
s += [(K[0], (13 + i % 3, 1 + i // 3), 0, 0, None) for i in range(6)]
q = P.Place(lib, "mix", (24, 14), lambda x, z: "stone" if 5 <= z < 9 else "grass", s, [(8, 6)])
q.iso(2).save(out / "look-mix.png")
q.eye(dict(pos=(8.6 * 16, 1.6 * 8, 7.6 * 16), yaw=315, pitch=8, fov=80), 1280, 720).save(out / "look-mix-eye.png")
g = P.ground_quads(lib, "mixtop", lambda x, z: "stone" if 5 <= z < 9 else "grass", 0, 0, 24, 14)
qs = list(g)
for n, at, d, sh, pose in s:
    qs += R.placed(lib.mesh(n, sh, pose), *lib.footprint(n), at, d)
c = R.render(lib, R.top(4), qs)[0].convert("RGB")
c.save(out / "look-top.png")
f = c.resize((c.width // 4, c.height // 4), Image.BOX)
f.resize((f.width * 3, f.height * 3), Image.NEAREST).save(out / "look-top-far.png")

a = Image.open(out / "look-row.png").convert("RGB").crop((500, 0, 2700, 1690)).resize((1540, 1183)); b = Image.open(out / "look-row-eye.png").convert("RGB").crop((0, 350, 1600, 600)); c = Image.open(out / "look-top.png")
t = Image.open(out / "look-top-far.png")
o = Image.new("RGB", (1600, a.height + b.height + c.height + t.height)); y = 0
for i in (a, b, c, t):
    o.paste(i, (0, y)); y += i.height
o.save(out / "look-all.png")
