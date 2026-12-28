"""Gun and laser turrets alternating behind a wall, by day and night. The second laser turret is caught firing.
    nice python3 art/explore/fp-laser-turret-a/look/line.py a    -> local/art-directions/fp-laser-turret-a/sheets/line-*.png"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                       # noqa: E402
import render as R                        # noqa: E402
from PIL import Image                     # noqa: E402

slug = "fp-laser-turret-" + sys.argv[1]
lib = P.load(slug)
out = ROOT / "local/art-directions" / slug / "sheets"
out.mkdir(exist_ok=True)
N = 8
W, D = N * 2 + 4, 12
kinds = ["gun-turret", "laser-turret"]
aims = [.02, .97, .06, .0, .94, .04, .99, .08]
items = [("stone-wall", (x, 3), 0, 10, None) for x in range(1, W - 1)]
items = [(n, a, d, s if 1 < a[0] < W - 2 else (2 if a[0] == 1 else 8), p) for n, a, d, s, p in items]
items += [(kinds[i % 2], (2 + i * 2, 5), 0, 0, {"aim": aims[i], **({"work": .125} if i == 3 else {})}) for i in range(N)]
place = P.Place(lib, "line", (W, D), lambda x, z: "dirt" if z < 4 else "grass", items, [(9.2, 8.6)])


def shots(cam, w, h, name, extra=True):
    c = R.Canvas(w, h, (*P.SKY, 255) if cam.persp else (0, 0, 0, 0), persp=cam.persp)
    reach = 48 if cam.persp else 0
    qs = P.ground_quads(lib, "l%d" % reach, place.kind, -reach, -reach, W + reach, D + reach, dark=place.dark) + place.extra + P.group(lib, items)
    c.quads(lib, cam, qs)
    day = c.image(P.BG)
    night = c.night(P.BG)
    im = Image.new("RGB", (w, h * 2 + 8), P.BG)
    im.paste(day, (0, 0)), im.paste(night, (0, h + 8))
    P.save(im, out / ("line-%s.png" % name))


which = sys.argv[2:] or ["top", "eye", "front"]
if "top" in which:
    shots(R.top(4).to(-60, -120), W * 64 - 120, 460, "top")
if "iso" in which:
    shots(R.iso(1).to(D * 32 + 10, 70), (W + D) * 32 + 20, (W + D) * 16 + 90, "iso")
if "eye" in which:                          # a defender behind the line
    shots(R.Eye(1500, 760, (4.2 * 16, 12.8, 10.6 * 16), 38, 9), 1500, 760, "eye")
if "far" in which:                          # thirty blocks back
    shots(R.Eye(1500, 420, (10 * 16, 12.8, 21 * 16), 0, 3, 40), 1500, 420, "far")
if "front" in which:                        # what comes at it sees
    shots(R.Eye(1500, 760, (14.5 * 16, 16, -4.2 * 16), 205, 6), 1500, 760, "front")
