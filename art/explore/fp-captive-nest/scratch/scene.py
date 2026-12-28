"""The nest in company, which none of the fixed scenes shows: python3 scratch/scene.py -> local/.../work/"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P
lib = P.load("fp-captive-nest")
N = "captive-biter-spawner"
it = [(N, (8, 5), 0, 0, None), ("lab", (15, 2), 0, 0, None), ("lab", (15, 6), 0, 0, None), ("beacon", (4, 1), 0, 0, None), ("oil-refinery", (1, 11), 0, 0, None),
      ("electric-furnace", (4, 6), 0, 0, None), ("big-mining-drill", (14, 11), 0, 0, None), ("storage-tank", (9, 1), 0, 0, None),
      ("fast-inserter", (9, 10), 8, 0, {"arm_rot": .1}), ("fast-inserter", (11, 10), 0, 0, {"arm_rot": .3}), ("fast-inserter", (13, 7), 4, 0, {"arm_rot": .2}), ("assembling-machine-3", (9, 13), 0, 0, None)]
it += [("transport-belt", (x, 11), 4, 0, None) for x in range(7, 14)]
p = P.Place(lib, "n", (20, 17), lambda x, z: "grass", it, [(12.2, 12.3), (7.2, 11.9)])
out = P.OUT / "fp-captive-nest" / "work"
out.mkdir(exist_ok=True)
P.save(p.iso(2), out / "company.png")
P.save(p.eye(dict(pos=(6.2 * 16, 12.8, 14.6 * 16), yaw=26, pitch=-8), 1280, 720), out / "company-eye.png")
