"""Close looks and a scene of company: python3 .../scratch/look.py <out folder> [close] [company]"""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
K = "cargo-landing-pad"
lib = P.load("fp-landing-pad")
want = sys.argv[2:] or ["close", "company"]
if "close" in want:
    im = P.machine_iso(lib, K, target=1536)
    print(im.size); im.save(out / "iso.png")
    im.crop((im.width // 2 - 700, im.height - 1000, im.width // 2 + 700, im.height)).save(out / "iso-front.png")
if "black" in want:
    from PIL import Image
    from render import iso, render, placed
    w, h = lib.footprint(K)
    near = render(lib, iso(2), placed(lib.mesh(K, 0), w, h, (0, 0), 0))[0]
    a = near.getchannel("A")
    im = Image.new("RGB", (near.width + 40, near.height + 40), (232, 233, 235)); im.paste((18, 19, 21), (20, 20), a); im.save(out / "black.png")
    pl = P.Place(lib, "one", (24, 24), lambda x, z: "grass", [(K, (8, 8), 0, 0, None)], [(11, 16.6)])
    pl.eye(dict(pos=(11.3 * 16, 1.6 * 8, 17.8 * 16), yaw=0, pitch=7, fov=75), 1280, 720).convert("RGB").save(out / "bays.png")
    pl.eye(dict(pos=(16.9 * 16, 1.6 * 8, 12.4 * 16), yaw=-30, pitch=28, fov=75), 1280, 720).convert("RGB").save(out / "under.png")
if "company" in want:
    B, I = "transport-belt", "inserter"
    it = [(K, (8, 5), 0, 0, None)]
    it += [(I, (10, 13), 0, 0, {"arm_rot": .1}), (I, (14, 13), 0, 0, {"arm_rot": .45}), (I, (16, 8), 12, 0, {"arm_rot": .1}), (I, (16, 11), 12, 0, {"arm_rot": .5}), (I, (11, 4), 8, 0, {"arm_rot": .2})]
    it += [(B, (x, 14), 4, 0, None) for x in range(4, 24)] + [(B, (17, z), 8, 0, None) for z in range(3, 14)]
    it += [("assembling-machine-3", (19, 9), 0, 0, None), ("electric-furnace", (19, 5), 0, 0, None), ("lab", (3, 9), 0, 0, None), ("storage-tank", (3, 5), 0, 0, None),
           ("oil-refinery", (19, 0), 0, 0, None), ("substation", (5, 3), 0, 0, None), ("steel-chest", (11, 3), 0, 0, None)]
    who = [(13, 15.6), (7.2, 13.4), (20, 13)]
    pl = P.Place(lib, "company", (26, 18), lambda x, z: "stone" if 7 <= x < 18 and 4 <= z < 14 else "grass", it, who)
    pl.iso(2).convert("RGB").save(out / "company.png")
    pl.eye(dict(pos=(17.6 * 16, 1.6 * 8, 16.6 * 16), yaw=-40, pitch=4, fov=70), 1280, 720).convert("RGB").save(out / "company-eye.png")
    pl.eye(dict(pos=(12.4 * 16, 5.6 * 8 + 8, 12.2 * 16), yaw=-12, pitch=-6, fov=75), 1280, 720).convert("RGB").save(out / "deck-eye.png")
    pl.eye(dict(pos=(7.3 * 16, 1.6 * 8, 14.6 * 16), yaw=30, pitch=6, fov=75), 1280, 720).convert("RGB").save(out / "corner-eye.png")
