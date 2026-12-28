"""python3 look.py iso|eyes|plan [train slug]: both shapes beside a red diesel on the approved rail, by day and at night."""
import sys
from pathlib import Path
EX = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(EX / "_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
from PIL import Image                                            # noqa: E402
SLUG = "fp-train-stop-b"
OUT = EX.parents[1] / "local/art-directions"
D = OUT / SLUG / "sheets"
D.mkdir(parents=True, exist_ok=True)
lib = P.load(SLUG)
TRAIN = sys.argv[2] if len(sys.argv) > 2 else "fp-train-f"


class Two:
    """This task's models, and the train from its own folder."""
    def __truediv__(self, n):
        d = TRAIN if n.startswith(("locomotive", "cargo-wagon")) else SLUG
        return OUT / d / "models" / n


lib.dir = Two()


def scene(place, cam, w=0, h=0, persp=False):      # day, night
    gw, gd = place.size
    if persp:
        c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
        qs = P.group(lib, place.items) + place.extra + P.ground_quads(lib, place.key + "e", place.kind, -40, -40, gw + 40, gd + 40, dark=place.dark)
        c.quads(lib, R.Eye(w, h, **cam), qs)
    else:
        k, up = cam, 300
        c = R.Canvas((gw + gd) * 32 * k + 40, (gw + gd) * 16 * k + up + 20)
        cm = R.iso(k).to(gd * 32 * k + 20, up)
        c.quads(lib, cm, P.ground_quads(lib, place.key, place.kind, 0, 0, gw, gd, dark=place.dark) + place.extra)
        for n, at, dr, sh, pose in place.items:
            R.place(c, lib, cm, n, at, dr, sh, pose, exact=True)
    bg = P.SKY if persp else P.BG
    return c.image(bg), c.night(bg)


def eye(x, z, yaw, pitch, fov=70):
    return dict(pos=(x * 16, 1.6 * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov)


def grid(rows, gap=10):
    w = max(sum(i.width + gap for i in r) for r in rows)
    out = Image.new("RGB", (w, sum(max(i.height for i in r) + gap for r in rows)), P.BG)
    y = 0
    for r in rows:
        x = 0
        for i in r:
            out.paste(i, (x, y))
            x += i.width + gap
        y += max(i.height for i in r) + gap
    return out


# the track runs north along x 4..6; one train stands under the first stop, the second waits idle further south
def line(first=1, second=0):
    it = [("straight-rail", (4, z), 0, 0, None) for z in range(0, 26, 2)]
    it += [("locomotive", (4, 5), 0, 0, None), ("cargo-wagon", (4, 11), 0, 0, None), ("train-stop", (6, 6), 0, first, None), ("train-stop", (6, 19), 0, second, None)]
    it += [("steel-chest", (7, 12), 0, 0, None), ("inserter", (6, 12), 12, 0, {"arm_rot": .4}), ("steel-chest", (7, 14), 0, 0, None), ("inserter", (6, 14), 12, 0, {"arm_rot": .1})]
    return P.Place(lib, "l", (13, 26), lambda x, z: "stone" if 6 <= x < 9 else "grass", it, [(8.6, 9.6), (7.4, 17.6)])


if sys.argv[1] == "iso":
    d, n = scene(line(), 2)
    grid([[d]]).save(D / "own-iso.png")
    grid([[n]]).save(D / "own-iso-night.png")
elif sys.argv[1] == "plan":
    pl = line()
    qs = P.group(lib, pl.items) + P.ground_quads(lib, "p", pl.kind, 0, 0, *pl.size, dark=pl.dark)
    c = R.render(lib, R.top(3), qs)[0]
    black = [Image.composite(Image.new("RGB", i.size, (15, 15, 16)), Image.new("RGB", i.size, P.BG), P.mask_of(i)) for i in (R.render(lib, cam, R.placed(lib.mesh("train-stop", 1), 2, 2, (0, 0), 0))[0] for cam in (R.iso(2), R.top(3), R.Ortho((3, 0, 0), (0, -3, 0), (0, 0, 1))))]
    grid([[c.convert("RGB"), grid([[b] for b in black])]]).save(D / "own-plan.png")
elif sys.argv[1] == "near":
    pl = line(1, 1)
    cams = [eye(9.6, 22.6, -48, 14), eye(5, 23.4, 14, 24), eye(9.9, 18.2, 236, 8), eye(2.6, 21.2, 66, 16)]
    grid([[scene(pl, e, 960, 640, True)[0] for e in cams[:2]], [scene(pl, e, 960, 640, True)[0] for e in cams[2:]]]).save(D / "own-near.png")
else:
    pl = line()
    W, H = 960, 600
    cams = [eye(5, 25.3, 0, 6), eye(9.8, 11.2, -42, 14), eye(2.2, 11, 34, 14), eye(11.5, 15, -28, 5)]
    grid([scene(pl, e, W, H, True) for e in cams]).save(D / "own-eyes.png")
