"""My own views of the fluid wagon: look.py <name> [view ...]
Everything stands at the game's spacing, 7 tiles from centre to centre."""
import copy
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P, render as R                                  # noqa: E402
from PIL import Image                                             # noqa: E402
SLUG = "fp-wagon-fluid"
lib = P.load(SLUG)
out = ROOT / "local/art-directions" / SLUG / "sheets"
MARK = "throughput:block/machine/"


def filled(name, tint):
    """The wagon as the game shows it: the strip's grey multiplied by the liquid's colour."""
    m = copy.deepcopy(lib.model("fluid-wagon"))
    im = lib.texture(m["texture"])[0].copy()
    for p in m["parts"]:
        if p["name"].startswith("fluid_"):
            for b in p["boxes"]:
                for u0, v0, u1, v1 in b["faces"].values():
                    c = im.crop((u0, v0, u1, v1))
                    c = Image.merge("RGBA", [ch.point(lambda v, t=t: min(255, round(v * t / 190))) for ch, t in zip(c.split()[:3], tint)] + [c.getchannel("A")])
                    im.paste(c, (u0, v0))
    m["texture"] = "tinted/" + name
    lib.models[name] = m
    lib.tex[m["texture"]] = (im, None)
    return name


water, oil = filled("fluid-wagon-water", (58, 104, 128)), filled("fluid-wagon-oil", (118, 88, 40))
N = 3
X = 28                                                            # the engine's middle, train heading east
KEYS = [("locomotive", None), ("cargo-wagon", None), (oil, {"progress": .5}), (water, {"progress": .8})]
at = lambda i, k: X - 7 * i - lib.footprint(k)[1] / 2             # noqa: E731
items = [(k, (at(i, k), 8), 4, 0, p) for i, (k, p) in enumerate(KEYS)]
rails = [("straight-rail", (x, 8), 4, 0, None) for x in range(0, X + 14, 2)]
size = (X + 14, 18)
stone = lambda x, z: "stone" if 10 <= z < 13 else "grass"         # noqa: E731
C = X - 14                                                        # the first tank's middle
who = [(C + 2.2, 10.4)]
pump = [("pump", (C - .5, 10), 0, 0, None), ("pipe", (C - .5, 12), 0, 5, None), ("pipe", (C - .5, 13), 0, 5, None), ("pipe", (C - .5, 14), 0, 5, None)]


def eye(x, z, yaw, pitch=0, y=1.6, fov=70, w=1280, h=640, more=()):
    return P.Place(lib, "t", size, stone, items + rails + list(more), who).eye(dict(pos=(x * 16, y * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov), w, h, 30)


def trim(c):
    im = Image.new("RGB", c.size, P.BG)
    im.paste(c.convert("RGB"), (0, 0), P.mask_of(c))
    return im


def black(cam):
    c = R.render(lib, cam, P.group(lib, items))[0]
    o = Image.new("RGB", c.size, P.BG)
    o.paste(P.BLACK, (0, 0), P.mask_of(c))
    return o


def flat(cam, its):
    return trim(R.render(lib, cam, P.group(lib, its))[0])


one = [(water, (0, 0), 4, 0, {"progress": .7}), ("straight-rail", (0, 0), 4, 0, None), ("straight-rail", (2, 0), 4, 0, None), ("straight-rail", (4, 0), 4, 0, None)]
south, above, end = R.Ortho((3, 0, 0), (0, -3, 0), (0, 0, 1)), R.top(3), R.Ortho((0, 0, -8), (0, -8, 0), (1, 0, 0))
V = {
    "side": lambda: flat(south, items + rails[4:]), "top": lambda: flat(above, items + rails[4:]), "iso": lambda: flat(R.iso(2), items[1:] + rails[2:]),
    "blackside": lambda: black(south), "blacktop": lambda: black(above), "blackiso": lambda: black(R.iso(1)),
    "bigside": lambda: flat(R.Ortho((8, 0, 0), (0, -8, 0), (0, 0, 1)), one), "end": lambda: flat(end, one), "bigtop": lambda: flat(R.top(8), one),
    "ends": lambda: flat(R.Ortho((0, 0, -20), (0, -20, 0), (1, 0, 0)), one[:1]),
    "dish": lambda: eye(C + 5.2, 10.6, -58, -4, 2.2, 45),
    "dishback": lambda: eye(C - 11.8, 10.9, 58, 0, 2.2, 45),
    "gear": lambda: eye(C + 1.2, 11.7, -25, -5, 1.5, 55),
    "e1": lambda: eye(C - 5.6, 13.2, 46, 1),
    "e2": lambda: eye(C - 9.5, 13.6, 52, 0, 1.6, 60),
    "e3": lambda: eye(C + 8.2, 13.4, -50, 1, 1.6, 65),
    "o1": lambda: eye(C - 8, 16.5, 42, -30, 9, 60),
    "o2": lambda: eye(C + 12, 17, -44, -30, 10, 62),
    "all": lambda: eye(17.6, 19.6, 0, 2, 1.6, 66),
    "e4": lambda: eye(C - 7.4, 14.6, 40, 1, 1.6, 66),
    "p_eye": lambda: eye(C - 8.6, 15.2, 40, 3, 1.6, 54, 1632, 600),
    "p_side": lambda: flat(south, items + rails[1:17]), "p_top": lambda: flat(above, items + rails[1:17]),
    "p_over": lambda: eye(C - 11.5, 18, 42, -27, 10, 54, 1632, 700),
    "p_ahead": lambda: eye(C + 13.5, 15.5, -52, 0, 1.6, 62, 1632, 700),
    "levels": lambda: flat(R.Ortho((4, 0, 0), (0, -4, 0), (0, 0, 1)), [(water, (7 * i, 0), 4, 0, {"progress": p}) for i, p in enumerate((0, .5, 1))]).resize((4131, 447), 0).crop((500, 0, 3500, 447)),
    "three": lambda: eye(C + 6.6, 12.6, -58, 2),
    "coming": lambda: eye(X + 9, 12.2, -66, 2),
    "beside": lambda: eye(C + .3, 14.2, 0, 4),
    "pump": lambda: eye(C + 2.6, 12.6, -38, 0, 1.6, 75, more=pump),
    "rear": lambda: eye(C - 11.5, 12.4, 58, 2),
    "over": lambda: eye(X + 5, 15.5, -52, -28, 9),
    "back": lambda: eye(C - 12, 14.5, 52, -30, 8),
    "hatch": lambda: eye(C + 2, 11.6, -35, -40, 6.5, 60),
}
if __name__ == "__main__":
    name, want = sys.argv[1], sys.argv[2:] or ["side", "blackside", "top", "three"]
    ims = [V[v]() for v in want]
    W = max(i.width for i in ims)
    im = Image.new("RGB", (W, sum(i.height + 12 for i in ims)), P.BG)
    y = 0
    for i in ims:
        im.paste(i, ((W - i.width) // 2, y))
        y += i.height + 12
    im.save(out / (name + ".png"))
    print(out / (name + ".png"), im.size)
