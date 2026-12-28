"""Working views: a bus of all four tiers diving under crossing belts."""
import shutil, sys
from pathlib import Path
sys.dont_write_bytecode = True
H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parents[1] / "_shared2"))
import present as P, render as R                                 # noqa
from kit.heroes import OUT                                       # noqa
from PIL import Image
S = "fp-underground-belts"
out = OUT / S / "sheets"; out.mkdir(exist_ok=True)
tmp = OUT / S / "look-models"
shutil.rmtree(tmp, ignore_errors=True); shutil.copytree(OUT / S / "models", tmp)
for f in (OUT / "fp-belt-tiers" / "models").glob("*"):
    if f.name.startswith(("fast-transport", "turbo-transport")): shutil.copy(f, tmp)
lib = P.load(S); L2 = R.Library(tmp, {}, True)
for k in ("groups", "studies", "missing", "absent", "title", "pitch", "slug", "kept"): setattr(L2, k, getattr(lib, k))
L2.missing = []
PRE = ("", "fast-", "express-", "turbo-")
it = []
for t, z in ((0, 1), (1, 2), (2, 3), (3, 4), (0, 6)):
    b, u = PRE[t] + "transport-belt", PRE[t] + "underground-belt"
    for x in (0, 1, 2, 9, 10, 11): it.append((b, (x, z), 4, 0, None))
    it += [(u, (3, z), 4, 0, None), (u, (8, z), 4, 1, None)]
for z in range(8):
    it += [("transport-belt", (5, z), 0, 0, None), ("express-transport-belt", (6, z), 8, 0, None)]
pl = P.Place(L2, "u", (12, 8), lambda x, z: "grass", it, [(4.3, 7.0), (9.5, 5.4)])
pl.iso(2).save(out / "bus-iso.png")
qs = P.group(L2, it)
R.render(L2, R.top(3), qs)[0].save(out / "bus-top.png")
a = pl.eye(dict(pos=(16 * .2, 12.8, 16 * 7.3), yaw=62, pitch=-12), 1100, 620)
b = pl.eye(dict(pos=(16 * 11.8, 12.8, 16 * 7.3), yaw=-62, pitch=-12), 1100, 620)
c = pl.eye(dict(pos=(16 * 4.4, 12.8, 16 * 8), yaw=-25, pitch=-14), 1100, 620)
im = Image.new("RGB", (2200, 1240)); im.paste(a, (0, 0)); im.paste(b, (1100, 0)); im.paste(c, (0, 620))
d = pl.eye(dict(pos=(16 * 1.0, 12.8, 16 * 2.5), yaw=90, pitch=-12), 1100, 620); im.paste(d, (1100, 620))
im.save(out / "bus-eye.png")
k = 5; w = 0; cells = []
for sh in (0, 1):
    for t in range(4):
        for dr in (0, 8):
            cells.append(R.render(L2, R.iso(k), R.placed(L2.mesh(PRE[t] + "underground-belt", sh), 1, 1, (0, 0), dr))[0])
im = Image.new("RGB", (8 * 340, 2 * 360), P.BG)
for i, c in enumerate(cells): im.paste(c.convert("RGB"), (i % 8 * 340 + 10, i // 8 * 360 + 340 - c.height), P.mask_of(c))
im.save(out / "pieces.png")
shutil.rmtree(tmp)
