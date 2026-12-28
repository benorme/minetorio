"""The soils laid in fields, from straight above at 3 px a texel and small, and from eye level."""
import sys
from look import OUT, P, R
from kit.paint import hash_


def corner(x, z):
    return hash_(x, z, 91) >> 5 & 1


def code(x, z):
    """Variant from position: each corner's kind is a hash of the corner, so neighbours agree on it."""
    return corner(x, z) | corner(x + 1, z) << 1 | corner(x, z + 1) << 2 | corner(x + 1, z + 1) << 3


def lay(name, x0, z0, w, d):
    return [(name, (x, z), 0, code(x, z), None) for z in range(z0, z0 + d) for x in range(x0, x0 + w)]


SOILS = ("artificial-yumako-soil", "overgrowth-yumako-soil", "artificial-jellynut-soil", "overgrowth-jellynut-soil")
if __name__ == "__main__":
    lib = P.load("fp-crops", ao=False)
    ims = []
    for s, n in ((3, 6), (1, 18)):
        c = R.Canvas(4 * n * 32 * s // 1 // (1 if s > 1 else 1), n * 32 * s)
        qs = [q for i, k in enumerate(SOILS) for q in P.group(lib, lay(k, i * n, 0, n, n))]
        c.quads(lib, R.top(s * 2), qs)
        ims.append(c.image())
    w = ims[0].width
    im = P.Image.new("RGB", (w, sum(i.height for i in ims) + 10), P.BG)
    y = 0
    for i in ims:
        im.paste(i, (0, y))
        y += i.height + 10
    im.save(OUT / "soils.png")
    print(im.size)
