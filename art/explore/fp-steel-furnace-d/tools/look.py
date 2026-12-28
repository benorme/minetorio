"""The three furnaces together, and shared scenes with this one in the stone furnace's places."""
import shutil, sys
from pathlib import Path
sys.dont_write_bytecode = True
H = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(H.parent / "_shared2"))
import present as P
from PIL import Image
out = P.OUT / H.name
for f in (P.OUT / "fp-stone-furnace-b" / "models").glob("stone-furnace*"):       # the approved stone furnace
    shutil.copyfile(f, out / "models" / f.name)
lib = P.load(H.name)
row = [("stone-furnace", (3, 4), 0, 0, None), ("steel-furnace", (6, 4), 0, 0, None), ("steel-furnace", (8, 4), 0, 0, None),
       ("steel-furnace", (10, 4), 0, 0, None), ("electric-furnace", (13, 3), 0, 0, None)]
p = P.Place(lib, "trio", (19, 9), lambda x, z: "grass", row, [(7.5, 6.6)])
P.save(p.iso(2), out / "sheets" / "trio-iso.png")
P.save(p.eye(dict(pos=(9 * 16, 12.8, 10.5 * 16), yaw=0, pitch=6, fov=75), 1600, 800), out / "sheets" / "trio-eye.png")
P.save(P.R.render(lib, P.R.top(4), P.group(lib, row))[0], out / "sheets" / "trio-top.png")
if "scenes" in sys.argv:
    lib = P.load(H.name)                        # fresh: meshes are kept by name
    lib.models["stone-furnace"] = lib.model("steel-furnace")
    for n in ("scene_iso", "scene_yard_eye"):
        P.save(getattr(P, n)(lib), out / "sheets" / ("swap-%s.png" % n.replace("_", "-")))
