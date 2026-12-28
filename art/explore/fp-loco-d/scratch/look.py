"""Quick looks at the train: elevations, plan, trackside, coming and going.  look.py [key] [views...]"""
import os, sys
from pathlib import Path
sys.dont_write_bytecode = True
os.environ["TP_NO_SLOT"] = "1"
E = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(E / "_shared2"))
import present as P                                             # noqa: E402
import render as R                                              # noqa: E402
from PIL import Image                                           # noqa: E402
if "empty" in sys.argv:                                         # the wagon as the game shows it unloaded
    sys.argv.remove("empty")
    EMPTY = True
else:
    EMPTY = False
key = sys.argv[1] if len(sys.argv) > 1 else "locomotive"
views = sys.argv[2:] or ["side", "top", "iso", "isoback", "eye", "eyeback"]
lib = P.load("fp-loco-d")
if EMPTY:
    w = lib.model("cargo-wagon")
    w["parts"] = [p for p in w["parts"] if p["name"] != "load"]
SZ, TZ = (44, 20), 9
flip = lambda items: items                                      # noqa: E731


def items(d, n=3):
    """A train heading east (4) or west (12)."""
    out = [(k, (x, TZ), 4, 0, None) for k, x in [("straight-rail", x) for x in range(0, SZ[0], 2)]]
    if d == 4:
        out += [(key, (30, TZ), 4, 0, None)] + [("cargo-wagon", (24 - 6 * i, TZ), 4, 0, None) for i in range(n)]
    else:
        out += [(key, (8, TZ), 12, 0, None)] + [("cargo-wagon", (15 + 6 * i, TZ), 12, 0, None) for i in range(n)]
    return out


kind = lambda x, z: "stone" if TZ - 1 <= z < TZ + 3 else "grass"   # noqa: E731
out = Path(__file__).resolve().parents[4] / "local/art-directions/fp-loco-d/sheets"
ims = {}


def ortho(cam, d=4, n=1):
    it = [i for i in items(d, n) if i[0] != "straight-rail"]
    c = R.render(lib, cam, P.group(lib, it))[0]
    im = Image.new("RGB", (c.width + 40, c.height + 40), P.BG)
    im.paste(c.convert("RGB"), (20, 20), P.mask_of(c))
    return im


for v in views:
    if v == "side":
        ims[v] = ortho(R.Ortho((6, 0, 0), (0, -6, 0), (0, 0, 1)))
    elif v == "top":
        ims[v] = ortho(R.top(6))
    elif v == "front":
        ims[v] = ortho(R.Ortho((0, 0, -12), (0, -12, 0), (1, 0, 0)), 4, 0)
    elif v == "back":
        ims[v] = ortho(R.Ortho((0, 0, 12), (0, -12, 0), (-1, 0, 0)), 4, 0)
    elif v == "iso":
        ims[v] = ortho(R.iso(3), 4, 1)
    elif v == "isoback":
        ims[v] = ortho(R.iso(3), 12, 1)
    else:
        spec = {"eye": (4, dict(pos=(38.6, 12.6), yaw=299, pitch=6)), "eyeback": (12, dict(pos=(20.5, 13.2), yaw=296, pitch=5)),
                "track": (4, dict(pos=(40.6, 10.9), yaw=273, pitch=5)), "tail": (4, dict(pos=(27.2, 13.2), yaw=48, pitch=10)), "tailhigh": (4, dict(pos=(26.6, 12.6), yaw=62, pitch=-14, y=5.2)), "near": (4, dict(pos=(33.5, 13.6), yaw=338, pitch=9)), "high": (4, dict(pos=(41, 14.5), yaw=295, pitch=-16, y=7))}[v]
        d, e = spec
        pl = P.Place(lib, v + key, SZ, kind, items(d, 0 if v.startswith("tail") else 3), [(36.2, 11.9)] if v != "track" else [])
        e = dict(e)
        up = e.pop("y", 1.6)
        e["pos"] = (e["pos"][0] * 16, up * 8, e["pos"][1] * 16)
        ims[v] = pl.eye(e, 1280, 720)
W = max(i.width for i in ims.values())
H = sum(i.height + 10 for i in ims.values())
sheet = Image.new("RGB", (W, H), P.BG)
y = 0
for i in ims.values():
    sheet.paste(i, (0, y))
    y += i.height + 10
f = out / ("train.png" if key == "locomotive" and not EMPTY and len(views) > 6 else "_look_%s.png" % key)
f.unlink(missing_ok=True)
sheet.save(f)
print(f, sheet.size)
