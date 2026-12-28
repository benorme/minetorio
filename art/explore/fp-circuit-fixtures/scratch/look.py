"""python3 look.py row | site [k]: the four in a row, or among machines, by day and at night."""
import sys
from pathlib import Path
EX = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(EX / "_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
from PIL import Image                                            # noqa: E402
SLUG = "fp-circuit-fixtures"
D = EX.parents[1] / "local/art-directions" / SLUG / "sheets"
D.mkdir(parents=True, exist_ok=True)
lib = P.load(SLUG)
ROW = [("small-lamp", (1, 1), 0, 0, None), ("small-lamp", (3, 1), 0, 1, None), ("programmable-speaker", (5, 1), 0, 0, None), ("display-panel", (7, 1), 0, 0, None),
       ("power-switch", (9, 1), 0, 0, None), ("power-switch", (12, 1), 0, 1, None)]


def scene(place, cam, w, h, persp, night=False):
    """Place.iso and Place.eye, with a night."""
    (gw, gd) = place.size
    if persp:
        c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
        qs = P.group(lib, place.items) + place.extra + P.ground_quads(lib, place.key + "e", place.kind, -40, -40, gw + 40, gd + 40, dark=place.dark)
        c.quads(lib, R.Eye(w, h, **cam), qs)
    else:
        k, up = cam, 460
        c = R.Canvas((gw + gd) * 32 * k + 40, (gw + gd) * 16 * k + up + 20)
        cm = R.iso(k).to(gd * 32 * k + 20, up)
        c.quads(lib, cm, P.ground_quads(lib, place.key, place.kind, 0, 0, gw, gd, dark=place.dark) + place.extra)
        for n, at, dr, sh, pose in place.items:
            R.place(c, lib, cm, n, at, dr, sh, pose, exact=True)
    im = c.night(P.BG if not persp else P.SKY) if night else c.image(P.BG)
    return im if persp else im.crop((0, max(0, c.shape().getbbox()[1] - 20), im.width, im.height))


def eye(x, z, yaw, pitch, fov=70):
    return dict(pos=(x * 16, 1.6 * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov)


def down(ims, gap=10):
    out = Image.new("RGB", (max(i.width for i in ims), sum(i.height + gap for i in ims)), P.BG)
    y = 0
    for i in ims:
        out.paste(i, (0, y))
        y += i.height + gap
    return out


def beside(ims, gap=10):
    out = Image.new("RGB", (sum(i.width + gap for i in ims), max(i.height for i in ims)), P.BG)
    x = 0
    for i in ims:
        out.paste(i, (x, 0))
        x += i.width + gap
    return out


def row():
    pl = P.Place(lib, "r", (15, 4), lambda x, z: "grass", ROW, [(4.3, 2.6), (11.3, 3.1)])
    qs = [q for n, at, d, s, _ in ROW for q in R.placed(lib.mesh(n, s), *lib.footprint(n), at, d)]
    c = R.render(lib, R.iso(2), qs)[0]
    black = Image.new("RGB", c.size, (185, 188, 190))
    black.paste((15, 15, 16), (0, 0), P.mask_of(c))
    t, f = [R.render(lib, cam, qs)[0] for cam in (R.top(4), R.Ortho((4, 0, 0), (0, -4, 0), (0, 0, 1)))]
    flat = [Image.composite(i.convert("RGB"), Image.new("RGB", i.size, P.BG), P.mask_of(i)) for i in (t, f)]
    eyes = [scene(pl, eye(6, 5.4, 8, 6), 1100, 520, True), scene(pl, eye(6, 5.4, 8, 6), 1100, 520, True, True)]
    a = scene(pl, 2, 0, 0, False)
    down([a, beside([black, down(flat)]), beside(eyes)]).save(D / "row.png")


def site():
    B = "transport-belt"
    it = [(B, (x, 9), 4, 0, None) for x in range(0, 22)] + [("assembling-machine-2", (3, 5), 0, 0, None), ("inserter", (4, 8), 0, 0, {"arm_rot": .3}), ("electric-furnace", (8, 5), 0, 0, None), ("inserter", (9, 8), 0, 0, {"arm_rot": .6}),
          ("steel-chest", (1, 8), 0, 0, None), ("substation", (18, 4), 0, 0, None), ("small-electric-pole", (13, 8), 0, 0, None), ("chemical-plant", (17, 11), 0, 0, None), ("storage-tank", (12, 11), 0, 0, None),
          ("power-switch", (13, 4), 0, 1, None), ("power-switch", (16, 7), 0, 0, None), ("programmable-speaker", (11, 8), 0, 0, None), ("display-panel", (6, 8), 0, 0, None), ("display-panel", (8, 11), 0, 0, None)]
    it += [("small-lamp", at, 0, 0, None) for at in ((2, 8), (7, 8), (12, 8), (19, 8), (2, 10), (7, 10), (11, 10), (16, 10), (21, 10))]
    pl = P.Place(lib, "s", (22, 15), lambda x, z: "stone" if 4 <= z <= 10 else "grass", it, [(5.2, 10.4), (14.6, 10.2)])
    if "eye" not in sys.argv:
        scene(pl, 2, 0, 0, False).save(D / "site-day.png")
        scene(pl, 2, 0, 0, False, True).save(D / "site-night.png")
        qs = P.group(lib, it) + P.ground_quads(lib, "st", pl.kind, 0, 0, *pl.size, dark=pl.dark)
        R.render(lib, R.top(4), qs)[0].convert("RGB").save(D / "site-above.png")
    es = [eye(9, 12.4, -30, 6), eye(13.6, 11, 12, 8), eye(12.9, 9.6, 292, 6)]
    down([beside([scene(pl, e, 960, 600, True), scene(pl, e, 960, 600, True, True)]) for e in es]).save(D / "site-eye.png")


if __name__ == "__main__":
    {"row": row, "site": site}[sys.argv[1]]()
