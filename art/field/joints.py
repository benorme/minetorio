#!/usr/bin/env python3
"""Whether belts close at their bends: measured from the models, in centimetres (a pixel is 6.25 of them).

    python3 art/field/joints.py             all belts
    python3 art/field/joints.py --check     ends with 1 if one is not as it should be

Every belt is asked at both of its bends: how far its outer rail stops short of the next tile, how much ground is seen
through it from above, where two of its tops lie in the same plane with different colours (which flickers), and whether its
rails are as high as those of a straight belt, an underground one and a splitter."""
import math
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

CM, R = 6.25, 32
TIERS = ("", "fast-", "express-", "turbo-")
FINE = .125
SLIVER, TONE = 20, 30                               # half a pixel of the texture, in cm2, and one tone apart: cannot be seen


def turned(p, rot, back=False):
    """x, z turned about an upright axis, or back again."""
    if not rot:
        return p
    a = math.radians(-rot["angle"] if back else rot["angle"])
    x, z = p[0] - rot["origin"][0], p[1] - rot["origin"][2]
    return rot["origin"][0] + x * math.cos(a) + z * math.sin(a), rot["origin"][2] - x * math.sin(a) + z * math.cos(a)


def solids(j, shape):
    """The boxes of its rails that stand still, each once."""
    out = {}
    for p in j["parts"]:
        if ("shapes" not in p or shape in p["shapes"]) and "strip" not in p:
            for b in p["boxes"]:
                rot = b.get("rotation")
                if not rot or rot["axis"][1] == 1:
                    key = (tuple(b["from"]), tuple(b["to"]), rot and (rot["angle"], tuple(rot["origin"])))
                    out.setdefault(key, [b["from"], b["to"], rot, {}])[3].update(b["faces"])
    return list(out.values())


def inside(b, x, y, z, more=0.0):
    lo, hi, rot, _ = b
    x, z = turned((x, z), rot, True)
    return lo[0] - more <= x <= hi[0] + more and lo[1] - more <= y <= hi[1] + more and lo[2] - more <= z <= hi[2] + more


def height(bs, x, z):
    return max([b[1][1] for b in bs if inside(b, x, b[1][1], z, 1e-6)] or [0])


def steps(a, b, by):
    n = round((b - a) / by)
    return [a + (i + .5) * by for i in range(n)]


def colour(im, b, x, z):
    """Of its top at x, z."""
    x, z = turned((x, z), b[2], True)
    u, v = b[3]["up"][:2]
    return im[int(u + max(0, min(x, b[1][0] - .01) - b[0][0])), int(v + max(0, min(z, b[1][2] - .01) - b[0][2]))]


def bend(j, pics, shape):
    bs, plain = solids(j, shape), solids(j, 0)
    east = shape == 2                               # the mirrored one is asked as if it were the first
    at = (lambda x, z: (R - x, z)) if east else (lambda x, z: (x, z))
    top = max(b[1][1] for b in bs if b[2])
    # 1. from the tile's edge along the rail to where there is something of it
    gap = 0
    for r in steps(27, 30, FINE):
        for y in (y for y in (.5, 2.5, 6.5, 10.5) if any(inside(b, r, y, R - .5) for b in plain)):
            for way in ((lambda s, r=r: (r, s)), (lambda s, r=r: (s, r))):
                s = 0
                while s < 4 and not any(inside(b, at(*way(s))[0], y, way(s)[1]) for b in bs):
                    s += FINE / 2
                gap = max(gap, s)
    # 2. seen from above: rubber, rail or ground
    strip = next(p for p in j["parts"] if p.get("strip") and shape in p["shapes"])
    im = pics[j["strips"][strip["strip"]]["texture"].split("block/")[1]]
    alpha = im.getchannel("A").load()
    holes = 0
    for x in steps(0, R, FINE):
        for z in steps(0, R, FINE):
            r = math.hypot(x, z)
            if 3 < r < 28.5:
                a, b = at(x, z)
                holes += not (alpha[int(a), int(b)] or height(bs, a, b))
    # 3. tops in one plane, and of what colour
    sheet = pics["machine/" + j["name"]].convert("RGB").load()
    twice = most = 0
    tops = [b for b in bs if "up" in b[3]]
    for x in steps(0, R, FINE):
        for z in steps(0, R, FINE):
            here = [b for b in tops if inside(b, x, b[1][1], z)]
            high = height(bs, x, z)
            if high < j["attach"]["item_y"] and math.hypot(*at(x, z)) < 28:     # under the rubber
                continue
            seen = [colour(sheet, b, x, z) for b in here if b[1][1] == high]
            if len(seen) > 1:
                d = max(max(c) - min(c) for c in zip(*seen))
                twice, most = twice + (d > 12), max(most, d)
                if d > 12 and "--where" in sys.argv:
                    print("    %.2f %.2f, %.2f up" % (x, z, high))
    # 4. how far it reaches into the next tile
    over = max(max(0, -z, x - R if not east else -x) for b in bs for x, z in
               (turned((b[k][0], b[m][2]), b[2]) for k in (0, 1) for m in (0, 1)))
    # ... and what colour it and the straight rail are where they share a plane
    flat = [b for b in plain if "up" in b[3]]
    for s in steps(0, over, FINE / 2) if over else ():
        for r in steps(27, 30, FINE):
            for here, there in ((at(r, -s), at(r, R - s)), (at(-s, r), (r, s))):        # north of it a belt goes on north, before it one comes in
                a, b = height(bs, *here), height(plain, *there)
                if a and a == b:
                    seen = [colour(sheet, q, *here) for q in tops if q[1][1] == a and inside(q, here[0], a, here[1])] + \
                           [colour(sheet, q, *there) for q in flat if q[1][1] == a and inside(q, there[0], a, there[1])]
                    twice += .5 * (max(max(c) - min(c) for c in zip(*seen)) > TONE)
    return dict(gap=gap * CM, holes=holes * (FINE * CM) ** 2, twice=twice * (FINE * CM) ** 2, most=most, over=over * CM, top=top)


def section(j, shape, z, wide=R):
    """Heights across, just inside the tile's edge at z: 0 the north one, 32 the south one."""
    bs = solids(j, shape)
    return [height(bs, x, z) for x in steps(0, wide, .5)]


def main():
    import build
    bad = 0
    for t in TIERS:
        key = t + "transport-belt"
        j, pics = build.bake(key)
        pics = {n.split("block/")[-1].removesuffix(".png"): im for n, im in pics.items()}
        for shape, words in ((1, "from the left "), (2, "from the right")):
            m = bend(j, pics, shape)
            print("%-24s %s  gap at the tile's edge %5.1f cm   ground seen through %6.0f cm2   flickering tops %4.0f cm2 (at most %d of 255 apart)   into the next tile %4.1f cm" %
                  (key, words, m["gap"], m["holes"], m["twice"], m["most"], m["over"]))
            bad += m["gap"] > .8 or m["holes"] > 0 or m["twice"] > SLIVER or m["most"] > TONE
        straight = section(j, 0, .3)
        print("%24s rail tops, in px: straight %s, in the bend %s" % ("", max(straight), m["top"]), end="")
        for name, shape, z in ((t + "underground-belt", 0, 31.7), (t + "underground-belt", 1, .3), (t + "splitter", 0, .3), (t + "splitter", 0, 31.7)):
            other = section(build.bake(name)[0], shape, z)
            print(", %s%s %s" % (name.removeprefix(t), {31.7: " back", .3: " front"}[z], max(other[4:9])), end="")
        print()
        bad += m["top"] != max(straight)
    if "--check" in sys.argv and bad:
        sys.exit("%d bends do not close" % bad)


if __name__ == "__main__":
    main()
