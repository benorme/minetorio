"""Scratch: the five with the three approved chests, far above, among machines, at eye level."""
import sys
from pathlib import Path
E = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(E / "_shared2"))
import present as P, render as R          # noqa: E402
from PIL import Image                                   # noqa: E402
lib = P.load("fp-robot-chests-b")
import shutil                                            # noqa: E402
early = P.OUT / "fp-early-chests" / "models"
for f in early.glob("*-chest*"):
    if f.name.startswith(("wooden", "iron")):
        shutil.copyfile(f, lib.dir / f.name)
out = P.OUT / "fp-robot-chests-b" / "sheets"
K = ["storage-chest", "passive-provider-chest", "active-provider-chest", "requester-chest", "buffer-chest"]
A = ["wooden-chest", "iron-chest", "steel-chest"]


def row():
    it = [(k, (1 + 1.6 * i, 2), 0, 0, None) for i, k in enumerate(A + K)]
    p = P.Place(lib, "row", (15, 6), lambda x, z: "stone", it, [(0, 3)])
    a = p.iso(4).crop((260, 60, 2688, 1420))
    e1 = p.eye(dict(pos=(6.4 * 16, 13, 6.0 * 16), yaw=0, pitch=6, fov=80), 1900, 620)
    e2 = p.eye(dict(pos=(10.5 * 16, 13, 4.3 * 16), yaw=-35, pitch=12, fov=70), 1900, 800)
    top = R.render(lib, R.top(7), P.group(lib, it))[0]
    big = R.render(lib, R.iso(9), P.group(lib, [(k, (1.5 * i, -1.5 * i), 0, 0, None) for i, k in enumerate(K)]))[0]
    big.save(out / "look-big.png")
    ts = [R.render(lib, R.top(16), lib.mesh(k, 0))[0] for k in K] + [R.render(lib, R.Ortho((16, 0, 0), (0, -16, 0), (0, 0, 1)), lib.mesh(k, 0))[0] for k in K[:2]] + [R.render(lib, R.Ortho((0, 0, -16), (0, -16, 0), (1, 0, 0)), lib.mesh(k, 0))[0] for k in K]
    fl = Image.new("RGB", (1900, 900), P.BG); x = y = 0
    for i in ts:
        if x + i.width > 1900: x, y = 0, y + 290
        fl.paste(i.convert("RGB"), (x, y), i); x += i.width + 20
    fl.save(out / "look-flat.png")
    return stackup("look-row.png", [a, e1, e2, top])


def stackup(name, ims, W=1900):
    ims = [i if i.width <= W else i.resize((W, i.height * W // i.width), Image.LANCZOS) for i in ims]
    o = Image.new("RGB", (W, sum(i.height + 8 for i in ims)), P.BG)
    y = 0
    for i in ims:
        o.paste(i.convert("RGB"), (0, y), i if i.mode == "RGBA" else None); y += i.height + 8
    o.save(out / name)


def mix():
    s = [("assembling-machine-3", (1, 1), 0, 0, None), ("assembling-machine-2", (9, 1), 0, 0, None), ("chemical-plant", (17, 1), 0, 0, None),
         ("electric-furnace", (1, 10), 0, 0, None), ("lab", (9, 10), 0, 0, None), ("electric-mining-drill", (17, 10), 0, 0, None), ("substation", (21, 6), 0, 0, None), ("beacon", (13, 10), 0, 0, None)]
    s += [("express-transport-belt", (x, 7), 4, 0, None) for x in range(20)]
    for i, x in enumerate((2, 10, 18)):
        s += [("fast-inserter", (x, 4), 8, 0, None), (K[(3, 3, 0)[i]], (x, 5), 0, 0, None), ("fast-inserter", (x + 1, 4), 0, 0, None), (K[(2, 4, 1)[i]], (x + 1, 5), 0, 0, None)]
        s += [("fast-inserter", (x, 9), 0, 0, None), (K[(3, 4, 1)[i]], (x, 8), 0, 0, None)]
    s += [(K[i % 5] if i < 5 else K[(i * 7 + i // 5) % 5], (5.0 + i % 3, 1 + i // 3), 0, 0, None) for i in range(12)]
    s += [((K[0], "steel-chest")[i % 3 == 2], (13 + i % 3, 1 + i // 3), 0, 0, None) for i in range(6)]
    q = P.Place(lib, "mix", (24, 14), lambda x, z: "stone" if 5 <= z < 9 else "grass", s, [(8, 6)])
    q.iso(2).save(out / "look-mix.png")
    q.eye(dict(pos=(8.6 * 16, 13, 7.6 * 16), yaw=315, pitch=8, fov=80), 1280, 720).save(out / "look-mix-eye.png")
    qs = list(P.ground_quads(lib, "mixtop", lambda x, z: "stone" if 5 <= z < 9 else "grass", 0, 0, 24, 14))
    for n, at, d, sh, pose in s:
        qs += R.placed(lib.mesh(n, sh, pose), *lib.footprint(n), at, d)
    c = R.render(lib, R.top(4), qs)[0].convert("RGB")
    f = c.resize((c.width // 4, c.height // 4), Image.BOX)
    stackup("look-top.png", [c, f.resize((f.width * 4, f.height * 4), Image.NEAREST)], 1540)


for w in sys.argv[1:] or ["row", "mix"]:
    globals()[w]()
