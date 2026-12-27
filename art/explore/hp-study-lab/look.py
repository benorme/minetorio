#!/usr/bin/env python3
"""Work in progress: look.py out.png view model [model ...]; view is se, sw, ne, top, eye, block4."""
import sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared2")]
import render as R          # noqa: E402
import present as P         # noqa: E402

BG = (118, 124, 128)


def man(lib, x, z, y=0):
    """29 by 10 px at 32 to the tile; world units are half that."""
    out = []
    for lo, hi in (((2, 0, 3), (8, 11, 7)), ((0, 11, 3), (10, 22, 7)), ((2, 22, 2), (8, 29, 8))):
        out += P.block(lib, "plain", tuple((a + b) / 2 for a, b in zip(lo, (x, y, z))), tuple((a + b) / 2 for a, b in zip(hi, (x, y, z))))
    return out


def shot(lib, name, view, k):
    qs = lib.mesh(name)
    if view in ("se", "ne", "nw", "sw"):
        qs = R.placed(qs, 3, 3, (0, 0), {"se": 0, "ne": 4, "nw": 8, "sw": 12}[view]) + (man(lib, 100, 90) if view == "se" else [])
        im = R.render(lib, R.iso(k), qs)[0]
    elif view == "top":
        im = R.render(lib, R.top(2 * k), qs)[0]
    elif view == "front":
        im = R.render(lib, R.Ortho((2 * k, 0, 0), (0, -2 * k, 0), (0, 0, 1)), qs + man(lib, 98, 95))[0]
    elif view == "block4":
        qs = [q for x in (0, 3) for z in (0, 3) for q in R.placed(lib.mesh(name), 3, 3, (x, z))] + man(lib, 190, 180)
        im = R.render(lib, R.iso(k), qs)[0]
    else:
        W, H = 1100, 760
        cam = R.Eye(W, H, (66, 13, 76), -32, 17, 85) if view == "eye" else None
        c = R.Canvas(W, H, persp=True)
        g = lib.add("g", Image.new("RGB", (16, 16), (112, 116, 112)))
        qs = qs + man(lib, 50, 100) + [q for x in range(-6, 12) for z in range(-6, 12) for q in R.box_quads(R.IDENT, (x * 16, -1, z * 16), (x * 16 + 16, 0, z * 16 + 16), {"up": (0, 0, 16, 16)}, "g")]
        c.quads(lib, cam, qs)
        im = c.image((150, 170, 190)).convert("RGBA")
    return im


def main():
    out, view, *names = sys.argv[1:]
    lib = R.Library(P.OUT / HERE.name / "models")
    ims = []
    for v in view.split(","):
        ims += [shot(lib, n, v.split("@")[0], int(v.split("@")[1]) if "@" in v else 3) for n in names]
    n = len(names)
    rws = [ims[i:i + n] for i in range(0, len(ims), n)]
    W, H = max(sum(i.width + 24 for i in r) for r in rws), sum(max(i.height for i in r) + 24 for r in rws)
    im, y = Image.new("RGB", (W, H), BG), 0
    for r in rws:
        h, x = max(i.height for i in r), 0
        for i in r:
            im.paste(i.convert("RGB"), (x + 12, y + 12 + h - i.height), i.getchannel("A").point(lambda v: 255 if v else 0))
            x += i.width + 24
        y += h + 24
    im.save(out)


main()
