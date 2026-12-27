"""Drawing helpers at double scale. The presenter draws a 32 px model at half
size, so a tile is 16 units, a block 8, a texel half a unit; people, ground and
blocks are brought to that scale here."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared")]
import present as P         # noqa: E402
import render as R          # noqa: E402

SLUG = "hp-study-arms"
DESIGNS = [("knuckle", "A  Knuckle-boom loader"), ("jib", "B  Pillar jib with trolley"), ("pallet", "C  Parallel-link palletiser"), ("forge", "D  Forge manipulator")]
TYPES = ["burner-inserter", "inserter", "long-handed-inserter", "fast-inserter", "bulk-inserter", "stack-inserter"]
OUT = P.OUT / SLUG / "sheets"
lib = P.load(SLUG)


def half(qs, at=(0, 0)):
    return [(tuple(a / 2 + b for a, b in zip(p, (at[0], 0, at[1]))), tuple(c / 2 for c in u), tuple(c / 2 for c in v), *r) for p, u, v, *r in qs]


def person(x, z):
    """Standing on the block whose corner is (x, z) in tiles."""
    return half(P.person(lib), (x * 16, z * 16))


def put(name, at, d=0, y=0, **pose):
    return R.placed(lib.mesh(name, 0, pose or None), 1, 1, at, d, y)


def ground(x0, z0, x1, z1, kind="stone"):
    """Two blocks to a tile."""
    qs = P.ground_quads(lib, "b" + kind, lambda x, z: kind, x0 * 2, z0 * 2, x1 * 2, z1 * 2, 8)
    return half(qs)


def item(name, at, d, pose):
    """The held item, where the model's `hand` says."""
    m = lib.model(name)
    h = m["attach"]["hand"]
    world, drv = {}, {**R.POSE, "arm_ext": m["attach"]["rest_ext"], **pose}
    for p in m["parts"]:
        t = world.get(p.get("parent"), ((.5, 0, 0, 0), (0, .5, 0, 0), (0, 0, .5, 0)))
        a = p.get("anim")
        if a:
            v = a.get("offset", 0) + a["scale"] * R.wave(a.get("wave"), a.get("rate", 1) * drv[a["driver"]])
            t = R.mul(t, R.shift(*[c * v for c in a["axis"]]) if a["kind"] == "slide" else R.rotate(a["axis"], v, a["pivot"]))
        world[p["name"]] = t
    t = R.mul(world[h["part"]], R.shift(h["pos"][0] - 16, h["pos"][1] - 4, h["pos"][2] - 16))
    out = []
    for p in lib.model("ctx-item")["parts"]:
        for b in p["boxes"]:
            out += R.box_quads(t, b["from"], b["to"], b["faces"], lib.model("ctx-item")["texture"])
    return R.placed(out, 1, 1, at, d)


def draw(cam, qs, bg=P.BG, pad=10):
    c, _, x, y = R.render(lib, cam, qs)
    im = Image.new("RGB", (c.width + 2 * pad, c.height + 2 * pad), bg)
    im.paste(c.convert("RGB"), (pad, pad), c.getchannel("A").point(lambda v: 255 if v else 0))
    return im


SIDE = lambda s: R.Ortho((0, 0, s), (0, -s, 0), (-1, 0, 0))     # noqa: E731  from the west, north to the left
EAST = lambda s: R.Ortho((0, 0, -s), (0, -s, 0), (1, 0, 0))     # noqa: E731


def beside(ims, gap=16, bg=P.BG, align="b"):
    H = max(i.height for i in ims)
    im = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), H), bg)
    x = 0
    for i in ims:
        im.paste(i, (x, H - i.height if align == "b" else 0 if align == "t" else (H - i.height) // 2))
        x += i.width + gap
    return im


def below(ims, gap=16, bg=P.BG):
    im = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims) + gap * (len(ims) - 1)), bg)
    y = 0
    for i in ims:
        im.paste(i, ((im.width - i.width) // 2, y))
        y += i.height + gap
    return im


def label(im, s, size=18, fill=P.SOFT):
    out = Image.new("RGB", (im.width, im.height + size + 12), P.BG)
    out.paste(im, (0, 0))
    P.text(out, (im.width / 2, im.height + 4), s, size, fill, "ma")
    return out
