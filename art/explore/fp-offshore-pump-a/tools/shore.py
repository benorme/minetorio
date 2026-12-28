"""The pump on a shore, for this item's own checks: land south, water north."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
S = Path(__file__).resolve().parents[2] / "_shared2"
sys.path.insert(0, str(S))
from PIL import Image
import present as P
from render import Library
from kit.heroes import OUT
slug = Path(__file__).resolve().parents[1].name
lib = P.load(slug)
W = 5
items = [("offshore-pump", (4, W), 0, 0, None), ("pipe", (4, W + 1), 0, 5, None), ("pipe", (4, W + 2), 0, 5, None), ("storage-tank", (3, W + 3), 0, 0, None),
         ("offshore-pump", (9, W), 0, 0, None), ("chemical-plant", (9, W + 2), 0, 0, None)]
pl = P.Place(lib, "shore", (14, 11), lambda x, z: "water" if z < W else "grass", items, [(6.2, W + .6)])
iso = pl.iso(3)
w = iso.width // 2 - 8
eyes = [pl.eye(dict(pos=(6.6 * 16, 1.6 * 8, 7.6 * 16), yaw=-42, pitch=4), w, 700), pl.eye(dict(pos=(6.9 * 16, 1.6 * 8, 3.6 * 16), yaw=-125, pitch=4), w, 700)]
im = Image.new("RGB", (iso.width, iso.height + 716), P.BG)
im.paste(iso.convert("RGB"), (0, 0))
for i, e in enumerate(eyes):
    im.paste(e.convert("RGB"), (i * (w + 16), iso.height + 16))
im.save(OUT / slug / "sheets" / "scene-shore.png")
