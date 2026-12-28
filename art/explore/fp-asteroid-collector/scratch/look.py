import sys
from pathlib import Path
sys.dont_write_bytecode = True
H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parents[1] / "_shared2"))
import present as P
lib = P.load("fp-asteroid-collector")
K = "asteroid-collector"
from PIL import Image
if "phases" in sys.argv:
    ims = []
    for d in (0, 8):
        items = [(K, (2 + 5 * i, 4), d, 0, {"work": 5 * (i / 8)}) for i in range(5)]
        ims.append(P.Place(lib, "p%d" % d, (27, 11), lambda x, z: "stone", items).iso(1))
    o = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims)))
    y = 0
    for i in ims:
        o.paste(i, (0, y)); y += i.height
    o.save(H / "phases.png")
if "company" in sys.argv:
    items = [(K, (3, 5), 0, 0, None), (K, (7, 5), 0, 0, {"work": 1.2}), ("assembling-machine-3", (12, 5), 0, 0, None), ("beacon", (12, 10), 0, 0, None), ("lab", (3, 10), 0, 0, None), ("inserter", (4, 8), 0, 0, {"arm_rot": .1}), ("gun-turret" if lib.has("gun-turret") else "storage-tank", (7, 10), 0, 0, None)]
    p = P.Place(lib, "c", (17, 15), lambda x, z: "stone", items, [(6.4, 8.6), (2.2, 3.4)])
    p.iso(2).save(H / "company.png")
    p.eye(dict(pos=(6.2 * 16, 13, 0.8 * 16), yaw=165, pitch=12), 1280, 720, 24).save(H / "eye.png")
