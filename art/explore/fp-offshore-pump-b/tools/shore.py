"""The pump at a shore: land south, water north, a pipe run inland."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P
from PIL import Image
S = "fp-offshore-pump-b"
lib = P.load(S)
if len(sys.argv) > 1:
    lib2 = lib
items = [("offshore-pump", (8, 8), 0, 0, None)] + [("pipe", (8, z), 0, 5, None) for z in range(9, 12)] + [("pipe", (8, 12), 0, 3, None), ("pipe", (9, 12), 0, 10, None), ("storage-tank", (10, 11), 0, 0, None)]
pl = P.Place(lib, "shore", (16, 16), lambda x, z: "water" if z < 8 else "grass", items, [(9.8, 8.8)])
a = pl.iso(3)
T = 16
eye = lambda x, z, yaw, pitch, y=1.6: pl.eye(dict(pos=(x * T, y * 8, z * T), yaw=yaw, pitch=pitch, fov=60), 1000, 640)
v = [eye(11.6, 11.2, 315, 2), eye(5.2, 10.4, 40, 2), eye(13, 7.4, 280, 0), eye(8.2, 14.5, 0, 0)]
im = Image.new("RGB", (2010, 1290))
for i, e in enumerate(v):
    im.paste(e, (i % 2 * 1010, i // 2 * 650))
out = ROOT / "local/art-directions" / S / "sheets"
out.mkdir(exist_ok=True)
im.save(out / "shore-eye.png"); a.save(out / "scene-shore.png")
