"""python3 .../scratch/look.py <out folder> [one] [scene] [sheet]"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
K, PAD, BAY = "landing-pad-unloading-bay", "cargo-landing-pad", "cargo-bay"
lib = P.load("fp-unloading-bay")
want = sys.argv[2:] or ["one"]
for key, slug in ((PAD, "fp-landing-pad"), (BAY, "fp-space-hub")):   # the approved relatives, from their own folders
    if {"scene", "sheet"} & set(want):
        other = P.load(slug)
        m = lib.models[key] = other.model(key)
        for ref in [m["texture"], *(s["texture"] for s in m.get("strips", {}).values())]:
            lib.tex[ref] = other.texture(ref)


def show(im, name):
    im.convert("RGB").save(out / (name + ".png"))


if "one" in want:
    pl = P.Place(lib, "one", (12, 12), lambda x, z: "grass", [(K, (4, 4), 0, 0, None)], [(9, 3)])
    back = P.Place(lib, "two", (12, 12), lambda x, z: "grass", [(K, (4, 4), 8, 0, None)], [(3, 9.5)])
    show(back.iso(2).crop((180, 200, 1400, 860)), "iso-front")
    show(pl.iso(2).crop((180, 200, 1400, 860)), "iso-back")
    show(back.eye(dict(pos=(9.3 * 16, 12.8, 11.6 * 16), yaw=-32, pitch=5), 1280, 720), "eye")
if "black" in want:
    w, h = lib.footprint(K)
    a = R.render(lib, R.iso(2), R.placed(lib.mesh(K, 0), w, h, (0, 0), 8))[0].getchannel("A")
    im = Image.new("RGB", (a.width + 40, a.height + 40), (232, 233, 235)); im.paste((18, 19, 21), (20, 20), a); im.save(out / "black.png")


def works():
    """The pad, a cargo bay on its east side, two unloading bays on its south."""
    I, F, B, X = "inserter", "fast-inserter", "transport-belt", "express-transport-belt"
    it = [(PAD, (6, 3), 0, 0, None), (BAY, (14, 4), 0, 0, None), (K, (6, 11), 8, 0, None), (K, (10, 11), 8, 0, {"work": 1.4})]
    it += [(I, (x, 16), 0, 0, {"arm_rot": r}) for x, r in ((6, .02), (8, .5), (10, .02), (11, .45))]
    it += [(X, (x, 17), 4, 0, None) for x in range(2, 24)]
    it += [(I, (14, z), 12, 0, {"arm_rot": r}) for z, r in ((11, .02), (13, .45))] + [(B, (15, z), 8, 0, None) for z in range(10, 16)]
    it += [(I, (5, 12), 4, 0, {"arm_rot": .02}), ("steel-chest", (4, 12), 0, 0, None)]
    it += [("substation", (2, 13), 0, 0, None), ("assembling-machine-3", (18, 12), 0, 0, None), ("steel-chest", (17, 13), 0, 0, None)]
    return P.Place(lib, "works", (24, 20), lambda x, z: "stone" if 4 <= x < 17 and 2 <= z < 18 else "grass", it, [(9.4, 18.6), (16.4, 11.4), (4.4, 15)])


EYE = dict(pos=(14.75 * 16, 1.6 * 8 + 3, 17.6 * 16), yaw=-37, pitch=-2, fov=70)
if "scene" in want or "sheet" in want:
    pl = works()
    iso = pl.iso(2)
    eye = pl.eye(EYE, 1600, 900)
if "scene" in want:
    show(iso, "scene-iso"), show(eye, "scene-eye")
    show(pl.eye(dict(pos=(15.6 * 16, 1.6 * 8 + 27, 9 * 16), yaw=-125, pitch=-22, fov=75), 1280, 720), "scene-joint")
if "bayjoint" in want or "scene" in want:
    q = P.Place(lib, "j", (14, 14), lambda x, z: "stone", [(BAY, (5, 2), 0, 0, None), (K, (5, 6), 8, 0, None), (K, (1, 2), 12, 0, None), (K, (9, 6), 4, 0, None)], [(4, 9)])
    show(q.iso(2), "bayjoint")
if "sheet" in want or "side" in want:
    pl = works()
    side = pl.eye(dict(pos=(15.6 * 16, 1.6 * 8 + 24, 9.2 * 16), yaw=-138, pitch=-20, fov=74), 1600, 900)
    if "side" in want:
        show(side, "scene-side")
if "sheet" in want:
    c = R.render(lib, R.top(4), P.ground_quads(lib, "worksp", pl.kind, 0, 0, 24, 20, dark=pl.dark) + P.group(lib, pl.items) + pl.extra)[0].convert("RGB")
    plan = c.crop((3 * 64, 2 * 64, 19 * 64, 18 * 64 + 32))
    W, G, H = 2600, 20, 56
    iso_ = iso.convert("RGB").crop((250, 90, 2210, 1420))
    ih = round((W - 3 * G) * 1330 / (1960 + 1330 * plan.width / plan.height))
    iso_ = iso_.resize((round(ih * 1960 / 1330), ih), Image.LANCZOS)
    plan = plan.resize((W - 3 * G - iso_.width, ih), Image.LANCZOS)
    ew = (W - 3 * G) // 2
    eh = ew * 9 // 16
    im = Image.new("RGB", (W, 70 + ih + H + eh + H), P.BG)
    P.text(im, (G, 38), "Landing pad unloading bay", 34, anchor="lm")
    P.text(im, (G + 460, 41), "two against the approved landing pad, beside the approved cargo bay; inserters take from the front lanes and from the free sides", 22, P.SOFT, "lm")
    y = 70
    im.paste(iso_, (G, y)), im.paste(plan, (2 * G + iso_.width, y))
    P.text(im, (G, y + ih + 28), "from above", 22, P.SOFT, "lm"), P.text(im, (2 * G + iso_.width, y + ih + 28), "straight down", 22, P.SOFT, "lm")
    y += ih + H
    for k, (e, s) in enumerate(((eye, "at eye level, at the front"), (side, "from the cargo bay's deck: a free side, and where it meets the pad"))):
        im.paste(e.convert("RGB").resize((ew, eh), Image.LANCZOS), (G + k * (ew + G), y))
        P.text(im, (G + k * (ew + G), y + eh + 28), s, 22, P.SOFT, "lm")
    d = P.OUT / "fp-unloading-bay" / "sheets"
    d.mkdir(exist_ok=True)
    P.save(im, d / "with-pad.png")
