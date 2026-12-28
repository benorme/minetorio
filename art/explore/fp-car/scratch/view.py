"""Working views of the car: flat elevations, silhouettes, and a spot among Field Plant's machines."""
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P, render as R
lib = P.load("fp-car")
out = ROOT / "local/art-directions/fp-car/work"
out.mkdir(exist_ok=True)
N = "car"
def lay(ims, cols, f, bg=P.BG):
    w, h = max(i.width for i in ims) + 20, max(i.height for i in ims) + 20
    im = Image.new("RGB", (w * cols, h * -(-len(ims) // cols)), bg)
    for k, i in enumerate(ims):
        im.paste(i.convert("RGB"), (k % cols * w + (w - i.width) // 2, k // cols * h + (h - i.height) // 2), i if i.mode == "RGBA" else None)
    im.save(out / f)
what = sys.argv[1:] or ["flat", "iso", "world"]
mesh = lib.mesh(N, 0, {"aim": .0})
if "flat" in what:
    s = 24
    lay([R.render(lib, c, mesh)[0] for c in (R.Ortho((0, 0, -s), (0, -s, 0), (1, 0, 0)), R.Ortho((0, 0, s), (0, -s, 0), (-1, 0, 0)))], 1, "flat.png")
    lay([R.render(lib, c, mesh)[0] for c in (R.Ortho((-s, 0, 0), (0, -s, 0), (0, 0, -1)), R.Ortho((s, 0, 0), (0, -s, 0), (0, 0, 1)), R.top(s))], 3, "ends.png")
if "iso" in what:
    w, h = lib.footprint(N)
    lay([R.render(lib, R.iso(9), R.placed(lib.mesh(N, 0, {"aim": -.7}), w, h, (0, 0), d))[0] for d in (0, 4, 8, 12)], 2, "iso.png")
    sil = []
    for d in (0, 4, 8, 12):
        i = R.render(lib, R.iso(4), R.placed(mesh, w, h, (0, 0), d))[0]
        k = Image.new("RGBA", i.size, (18, 19, 20, 255)); k.putalpha(i.getchannel("A")); sil.append(k)
    lay(sil, 4, "sil.png", (232, 233, 234))
if "world" in what:
    items = [("gun-turret", (3, 1), 0, 0, None)] if lib.has("gun-turret") else []
    items += [("car", (7, 5), 2, 0, {"aim": -.6}), ("car", (11.5, 4.5), 12, 0, None), ("assembling-machine-1", (6, 0), 0, 0, None), ("electric-mining-drill", (10, 0), 0, 0, None), ("steel-chest", (4, 6), 0, 0, None)]
    items += [("stone-wall", (x, 9), 0, 10, None) for x in range(3, 13)]
    p = P.Place(lib, "car", (16, 12), lambda x, z: "dirt" if 4 < z < 8 else "grass", items, [(9.7, 6.6), (6.0, 6.3)])
    p.iso(3).save(out / "world.png")
    e = lambda x, z, yaw, pitch=6, fov=60: p.eye(dict(pos=(x * 16, 1.6 * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov), 1100, 700)
    # yaw 0 looks north; positive turns east
    lay([e(10.6, 8.6, -30, 10), e(5.0, 3.4, 120, 10), e(6.0, 7.9, 25, 14), e(9.5, 3.3, 215, 12)], 2, "eye.png")
    q = P.Place(lib, "drv", (16, 12), lambda x, z: "grass", [("car", (7, 6), 0, 0, None), *[(n, a, 0, 0, None) for n, a in (("gun-turret", (3, 0)), ("assembling-machine-1", (9, 0)), ("stone-furnace", (6, 1))) if lib.has(n)]])
    # the driver: hips on the cushion, eyes 31 px up, 41 back from the bumper
    q.eye(dict(pos=(7 * 16 + (9.5 + 16) / 2, 31 / 2, 6 * 16 + (41 - 4) / 2), yaw=2, pitch=8, fov=75), 1100, 700).save(out / "driver.png")
