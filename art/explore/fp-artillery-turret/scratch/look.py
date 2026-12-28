"""Scratch views: big corners, silhouette, the gun in Field Plant's yard, at a wall beside the gun turret."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "_shared2"))
import layout as L, render as R, present as P
from PIL import Image
lib = P.load("fp-artillery-turret", True)
K = "artillery-turret"
want = sys.argv[1:]
def flat(im): 
    bg = Image.new("RGB", im.size, P.BG); bg.paste(im.convert("RGB"), None, P.mask_of(im) if im.mode == "RGBA" else None); return bg
if "big" in want:
    ims = [flat(R.render(lib, R.iso(7), R.placed(lib.mesh(K, 0), 3, 3, (0, 0), d))[0]) for d in (0, 8)]
    im = Image.new("RGB", (sum(i.width for i in ims), max(i.height for i in ims)), P.BG); x = 0
    for i in ims: im.paste(i, (x, 0)); x += i.width
    im.save(HERE / "big.png")
W = "stone-wall"
items = [(K, (12, 10), 0, 0, {"aim": .92}), ("assembling-machine-2", (17, 10), 0, 0, None), ("electric-mining-drill", (6, 10), 0, 0, None), ("inserter", (13, 13), 0, 0, {"arm_rot": .4}),
         ("small-electric-pole", (15, 13), 0, 0, None)] + [("transport-belt", (x, 14), 4, 0, None) for x in range(4, 22)] + [(W, (x, 7), 0, 10, None) for x in range(4, 22)]
if lib.has("gun-turret"): items += [("gun-turret", (9.5, 8), 0, 0, {"aim": .95}), ("gun-turret", (15.5, 8), 0, 0, {"aim": .05})]
def place(): return P.Place(lib, "art", (26, 20), lambda x, z: "grass", items, [(16.3, 15.6), (11.4, 9.4)])
if "iso" in want: place().iso(2).save(HERE / "iso.png")
if "eye" in want:
    a = place().eye(dict(pos=(17.2 * 16, 1.6 * 8, 17.5 * 16), yaw=-32, pitch=12), 1500, 950)
    b = place().eye(dict(pos=(10.2 * 16, 1.6 * 8, 3.6 * 16), yaw=160, pitch=16), 1500, 950)
    im = Image.new("RGB", (3000, 950)); im.paste(a.convert("RGB"), (0, 0)); im.paste(b.convert("RGB"), (1500, 0)); im.save(HERE / "eye.png")
if "sil" in want:
    ims = []
    for n in (K, "gun-turret", "electric-mining-drill", "storage-tank", "assembling-machine-2"):
        if not lib.has(n): continue
        w, h = lib.footprint(n)
        for m in (R.render(lib, R.iso(2), R.placed(lib.mesh(n, 0), w, h, (0, 0), 0))[0], R.render(lib, R.top(4), lib.mesh(n, 0))[0]):
            s = Image.new("RGB", m.size, P.BG); s.paste((18, 19, 20), None, P.mask_of(m)); ims.append(s)
    im = Image.new("RGB", (sum(i.width + 20 for i in ims), max(i.height for i in ims)), P.BG); x = 0
    for i in ims: im.paste(i, (x, im.height - i.height)); x += i.width + 20
    im.save(HERE / "sil.png")

if "near" in want:
    im = Image.new("RGB", (2400, 1700))
    for i, (px, pz, yaw, pit) in enumerate(((16.2, 14.4, -40, 22), (10.6, 14.2, 28, 26), (11.2, 8.7, 145, 26), (17.0, 11.5, -90, 24))):
        q = P.Place(lib, "near", (26, 20), lambda x, z: "grass", [(K, (12, 10), 0, 0, {"aim": .95})], [(15.4, 12.4)]).eye(dict(pos=(px * 16, 1.6 * 8, pz * 16), yaw=yaw, pitch=pit, fov=80), 1200, 850)
        im.paste(q.convert("RGB"), (i % 2 * 1200, i // 2 * 850))
    im.save(HERE / "near.png")
