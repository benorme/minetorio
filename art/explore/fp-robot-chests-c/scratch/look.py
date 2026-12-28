"""Scratch: the five in a row with the three approved chests, from far above, and among machines."""
import sys
from pathlib import Path
E = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(E / "_shared2"))
import present as P, render as R          # noqa: E402
from PIL import Image                     # noqa: E402
SLUG = "fp-robot-chests-c"
lib = P.load(SLUG)
early = P.load("fp-early-chests")
for n in ("wooden-chest", "iron-chest"):                       # borrow the approved pair
    lib.models[n] = early.model(n)
    ref = early.model(n)["texture"]
    lib.tex[ref] = early.texture(ref)
out = P.OUT / SLUG / "sheets"
K = ["storage-chest", "passive-provider-chest", "active-provider-chest", "requester-chest", "buffer-chest"]
OLD = ["wooden-chest", "iron-chest", "steel-chest"]
B = P.L.GROUPS and [q for q in ("bw",)]
what = sys.argv[1:] or ["row", "mix"]
if "row" in what:
    def strip(keys, k):
        ims = [R.render(lib, R.iso(k), lib.mesh(n, 0))[0] for n in keys]
        h = max(i.height for i in ims)
        o = Image.new("RGB", (sum(i.width + 24 for i in ims), h + 20), P.BG)
        x = 12
        for i in ims:
            o.paste(i, (x, 10 + h - i.height), P.mask_of(i)); x += i.width + 24
        return o
    a = strip(OLD + K[:1], 8); b = strip(K[1:], 8)
    row = [(k, (1 + 1.5 * i, 2), 0, 0, None) for i, k in enumerate(OLD + K)]
    p = P.Place(lib, "row", (15, 6), lambda x, z: "stone", row, [(0, 3)])
    e = p.eye(dict(pos=(6.6 * 16, 1.6 * 8, 5.4 * 16), yaw=0, pitch=-10, fov=86), 1600, 560)
    small = strip(OLD + K, 2)
    top = R.render(lib, R.top(8), [q for i, n in enumerate(K) for q in R.placed(lib.mesh(n, 0), 1, 1, (i * 1.25, 0), 0)])[0]
    w = max(a.width, b.width, e.width)
    o = Image.new("RGB", (w, a.height + b.height + e.height + small.height + top.height + 20), P.BG); y = 0
    for i in (a, b, e, small, top):
        o.paste(i, (0, y), P.mask_of(i) if i.mode == "RGBA" else None); y += i.height
    o.save(out / "look-row.png")
if "mix" in what:
    s = [("assembling-machine-3", (1, 1), 0, 0, None), ("assembling-machine-2", (9, 1), 0, 0, None), ("chemical-plant", (17, 1), 0, 0, None),
         ("electric-furnace", (1, 10), 0, 0, None), ("lab", (9, 10), 0, 0, None), ("electric-mining-drill", (17, 10), 0, 0, None), ("substation", (21, 6), 0, 0, None), ("beacon", (13, 10), 0, 0, None)]
    s += [("express-transport-belt", (x, 7), 4, 0, None) for x in range(20)]
    for i, x in enumerate((2, 10, 18)):
        s += [("fast-inserter", (x, 4), 8, 0, None), (K[(3, 3, 0)[i]], (x, 5), 0, 0, None), ("fast-inserter", (x + 1, 4), 0, 0, None), (K[(2, 4, 1)[i]], (x + 1, 5), 0, 0, None)]
        s += [("fast-inserter", (x, 9), 0, 0, None), (K[(3, 4, 1)[i]], (x, 8), 0, 0, None)]
    s += [(K[i % 5] if i < 5 else K[(i * 7 + i // 5) % 5], (5.0 + i % 3, 1 + i // 3), 0, 0, None) for i in range(12)]
    s += [((K[0], K[0], "steel-chest", K[0], K[0], "iron-chest")[i], (13 + i % 3, 1 + i // 3), 0, 0, None) for i in range(6)]
    fn = lambda x, z: "stone" if 5 <= z < 9 else "grass"      # noqa: E731
    q = P.Place(lib, "mix", (24, 14), fn, s, [(8, 6)])
    m = q.iso(2); m.save(out / "look-mix.png")
    e = q.eye(dict(pos=(8.6 * 16, 1.6 * 8, 7.6 * 16), yaw=315, pitch=-8, fov=80), 1280, 720)
    qs = list(P.ground_quads(lib, "mixtop", fn, 0, 0, 24, 14))
    for n, pos, d, sh, pose in s:
        qs += R.placed(lib.mesh(n, sh, pose), *lib.footprint(n), pos, d)
    c = R.render(lib, R.top(4), qs)[0].convert("RGB")
    f = c.resize((c.width // 4, c.height // 4), Image.BOX)
    f = f.resize((f.width * 3, f.height * 3), Image.NEAREST)
    o = Image.new("RGB", (max(e.width, c.width), e.height + c.height + f.height), P.BG); y = 0
    for i in (e, c, f):
        o.paste(i, (0, y)); y += i.height
    o.save(out / "look-mix-more.png")
