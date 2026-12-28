"""Hub with bays berthed round it, on a bare deck: to see that rings meet.
    python3 art/explore/fp-space-hub/look/station_scene.py"""
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P                                              # noqa: E402

lib = P.load("fp-space-hub", True)
P.TILES["plate"] = [P.tile(((62, 65, 69), (58, 61, 65), (67, 70, 74)), s, 8) for s in range(4)]
P.BG = (24, 26, 31)
H, B = "space-platform-hub", "cargo-bay"
at = [(H, 6, 6), (B, 6, 14), (B, 10, 14), (B, 14, 6), (B, 14, 10), (B, 14, 14), (B, 2, 6), (B, 6, 2)]
items = [(n, (x, z), 0, 0, None) for n, x, z in at]
pl = P.Place(lib, "station", (20, 20), lambda x, z: "plate", items, [(12, 19), (4.5, 12.2)])
out = P.OUT / "fp-space-hub" / "sheets"
P.save(pl.iso(1), out / "station-iso.png")
P.save(pl.eye(dict(pos=(3.2 * 16, 12.8, 19.2 * 16), yaw=38, pitch=12), 1600, 900, 0), out / "station-eye.png")
