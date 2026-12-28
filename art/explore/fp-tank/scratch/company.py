"""Scratch: the tank among Field Plant's machines and the approved gun turret."""
import shutil, sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P, render as R
HERE = Path(__file__).resolve().parent
ROOT = Path("local/art-directions")
D = HERE / "models"
shutil.rmtree(D, ignore_errors=True); shutil.copytree(ROOT / "fp-tank/models", D)
for f in (ROOT / "fp-gun-turret/models").glob("gun-turret*"): shutil.copyfile(f, D / f.name)
lib = P.load("fp-tank"); lib.dir = D
i = lambda n, x, z, d=0, sh=0, **p: (n, (x, z), d, sh, p or None)
items = [i("tank", 3, 6, 4, aim=.93), i("tank", 9, 9, 8, aim=.04), i("tank", 13, 5, 0, aim=0, work=0),
         i("gun-turret", 5, 1, 0, aim=.95), i("gun-turret", 9, 1, 0, aim=.03), i("assembling-machine-2", 12, 0), i("electric-furnace", 0, 10), i("steel-chest", 7, 10)]
items += [i("stone-wall", x, 4, 0, 10 if 0 < x < 11 else (2 if x == 0 else 8)) for x in range(12) if x not in (7, 8)]
items = [it for it in items if lib.has(it[0]) and it[0] not in lib.missing]
pl = P.Place(lib, "c", (17, 15), lambda x, z: "grass" if (x * 7 + z * 3) % 11 else "stone", items, [(6.4, 8.6), (12.2, 9.5)])
pl.iso(2).convert("RGB").save(HERE / "company-iso.png")
pl.eye(dict(pos=(8.2 * 16, 1.6 * 8, 13.6 * 16), yaw=-28, pitch=2), 1280, 720).convert("RGB").save(HERE / "company-eye.png")
pl.eye(dict(pos=(9.6 * 16, 1.6 * 8, 16.2 * 16), yaw=2, pitch=2), 1280, 720).convert("RGB").save(HERE / "company-eye2.png")
from PIL import Image
qs = P.group(lib, [i("tank", 0, 0, 0), i("tank", 4, 0, 0, aim=.1)])
P_ = R.render(lib, R.top(4), qs)[0]
im = Image.new("RGB", (P_.width + 20, P_.height + 20), (110, 140, 90)); im.paste(P_.convert("RGB"), (10, 10), P.mask_of(P_)); im = im.resize((im.width * 2, im.height * 2), 0); im.save(HERE / "company-top.png")
