"""The two fusion machines at work among Field Plant's: a reactor feeding two lines of generators."""
import shutil, sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
O = ROOT / "local/art-directions"
for e in ("json", "png"):
    shutil.copyfile(O / "fp-pipe-c/models" / ("pipe." + e), O / "fp-fusion/models" / ("pipe." + e))
import present as P
lib = P.load("fp-fusion")
G, R = "fusion-generator", "fusion-reactor"
i = lambda n, x, z, d=0, sh=0, **p: (n, (x, z), d, sh, p or None)
# reactor at 4,12 to 10,18: its north ports are at x 5 and 8
it = [i(R, 4, 12)]
# west port (tile 5): a line of two generators straight north; east port the same
it += [i(G, 4, 6), i(G, 4, 1), i(G, 8, 6), i(G, 8, 1)]
it += [i("pipe", 5, 11, 0, 5), i("pipe", 8, 11, 0, 5)]
it += [i("substation", 1, 8), i("assembling-machine-3", 13, 1), i("electric-furnace", 13, 5), i("lab", 13, 9), i("inserter", 7, 18, 0), i("steel-chest", 7, 19)]
it += [i("oil-refinery", 17, 3), i("beacon", 18, 9), i("storage-tank", 14, 14), i("chemical-plant", 18, 14)]
it += [i("pipe", x, 16, 0, 10) for x in (10, 11, 12, 13)]
pl = P.Place(lib, "fus", (24, 21), lambda x, z: "stone" if 2 <= x < 12 and z < 20 else "grass", it, [(11, 19), (3.2, 10.5), (12, 11.5)])
out = O / "fp-fusion/sheets"
P.save(pl.iso(2), out / "scene-power.png")
eyes = [dict(pos=(12.3, 20.3), yaw=317, pitch=-4), dict(pos=(2.6, 11.4), yaw=20, pitch=-3)]
for k, e in enumerate(eyes):
    e["pos"] = (e["pos"][0] * 16, 1.6 * 8, e["pos"][1] * 16)
    P.save(pl.eye(e, 1280, 720), out / ("scene-power-eye%d.png" % (k + 1)))
