"""Six side profiles and plans, black, at one scale: player in front, a wagon behind."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(__file__).resolve().parents[4]
BG, INK, MID, SOFT, FACE = (182, 186, 189), (18, 19, 20), (120, 124, 127), (84, 88, 92), (70, 75, 78)
F = ImageFont.load_default
RAIL, B, WAIST, T, WT = 11, 22, 37, 62, 54         # rail head, underside of the bar, its crease, its roof, wagon top
HW = {B: 20, WAIST: 28, T: 17, WT: 20}             # the section's half widths
W3, W2 = (24, 41, 58, 134, 151, 168), (24, 50, 110, 136)
at = lambda cut, y: cut[0] + (y - B) * cut[1]      # noqa: E731   where a sloping end stands at height y


def bar(front, tail, top):
    """A length of the bar: ends are (z at the underside, run per unit height)."""
    side = [(at(front, B), B), (at(front, top), top), (at(tail, top), top), (at(tail, B), B)]
    ys = (B, WAIST, top)
    plan = [(at(front, y), HW[y]) for y in ys] + [(at(tail, y), HW[y]) for y in ys[::-1]]
    return dict(side=side, plan=plan, front=front, tail=tail, top=top)


OVER = (180, .72)
P = [("1  Steep cut, square tail", "60 degree cut; tail and wagon ends square", bar((4, .58), (194, 0), T), bar((-4, 0), (164, 0), WT), None, W3, W2),
     ("2  One bar, sawn into lengths", "54 degree cut from rail guard to roof; every other end is sawn parallel to it", bar((2, .72), OVER, T), bar((-16, .72), (150, .72), WT), None, (24, 41, 58, 128, 145, 162), (22, 48, 104, 130)),
     ("3  Leaning forward", "fast, but the face vanishes from above", bar((26, -.6), (194, 0), T), bar((-4, 0), (164, 0), WT), None, W3, W2),
     ("4  Cut bar, tall cooler", "height spent at the back: two boxes, not one bar", bar((2, .72), (194, 0), T), bar((-4, 0), (164, 0), WT), [(130, T), (138, 74), (190, 74), (190, T)], W3, W2),
     ("5  Cut at both ends", "a true dual-cab: no front, no back, and the gap gapes", bar((2, .72), (190, -.72), T), bar((-4, 0), (164, 0), WT), None, W3, W2),
     ("6  Long shallow cut", "35 degree cut: a wedge, and the bar is gone", bar((2, 1.45), (194, 0), T), bar((-4, 0), (164, 0), WT), None, W3, W2)]


def main():
    CW, CH, k = 440, 196, 6                        # drawn at 6, halved
    im = Image.new("RGB", (CW * 2 * k, (CH * 3 + 26) * k), BG)
    d = ImageDraw.Draw(im)
    d.text((14 * k, 6 * k), "One extrusion: six profiles and their plans at one scale; a player in front, a wagon behind", INK, F(9 * k))
    for i, (name, why, loco, wag, extra, w1, w2) in enumerate(P):
        X, Y = (i % 2) * CW + 34, 26 + (i // 2) * CH
        g, c = Y + 104, Y + 142                    # ground line, plan axis
        pt = lambda z, y: ((X + z) * k, (g - y) * k)      # noqa: E731
        pl = lambda z, h: ((X + z) * k, (c - h) * k)      # noqa: E731
        d.rectangle((*pt(-26, RAIL), *pt(396, 5)), MID)
        for ox, v, ws in ((0, loco, w1), (224, wag, w2)):
            d.polygon([pt(z + ox, y) for z, y in v["side"]], INK)
            for z in ws:
                d.ellipse((*pt(ox + z - 8, RAIL + 16), *pt(ox + z + 8, RAIL)), INK)
            for a in (ws[:len(ws) // 2], ws[len(ws) // 2:]):
                d.rectangle((*pt(ox + a[0] - 8, 24), *pt(ox + a[-1] + 8, 17)), INK)
            if not ox:
                d.polygon([pt(z, y) for z, y in ((72, B), (76, 13), (108, 13), (112, B))], INK)
                f = v["front"]                     # the rail guard carries the cut on down
                d.polygon([pt(at(f, y) + e, y) for y, e in ((B, 0), (14, 0), (14, 6), (B, 14))], INK)
                if extra:
                    d.polygon([pt(*q) for q in extra], INK)
            ys = (B, WAIST, v["top"])              # the facets one by one: a sloping tail folds the outline over itself
            for s in (1, -1):
                for y0, y1 in zip(ys, ys[1:]):
                    d.polygon([pl(at(v[e], y) + ox, s * HW[y]) for e, y in (("front", y0), ("front", y1), ("tail", y1), ("tail", y0))], INK)
            for y in (B, v["top"]):
                d.rectangle((*pl(at(v["front"], y) + ox, HW[y]), *pl(at(v["tail"], y) + ox, -HW[y])), INK)
            for e in ("front", "tail"):
                for y0, y1 in zip(ys, ys[1:]):
                    d.polygon([pl(at(v[e], y) + ox, h) for y, h in ((y0, HW[y0]), (y1, HW[y1]), (y1, -HW[y1]), (y0, -HW[y0]))], INK)
            for end in ("front", "tail"):
                e = v[end]
                if end == "front" and not ox and e[1] > 0 or end == "tail" and e[1] < 0:
                    q = [(at(e, y), HW[y]) for y in (B, WAIST, v["top"])]
                    d.polygon([pl(z + ox, h) for z, h in q] + [pl(z + ox, -h) for z, h in q[::-1]], FACE)
            h, y = HW[v["top"]], v["top"]
            if ox:
                d.polygon([pl(z + ox, s) for z, s in ((at(v["front"], y) + 4, h - 3), (at(v["tail"], y) - 4, h - 3), (at(v["tail"], y) - 4, 3 - h), (at(v["front"], y) + 4, 3 - h))], FACE)
            else:
                for s in (h, -h):
                    d.line([pl(at(v["front"], y), s), pl(at(v["tail"], y), s)], FACE, k)
        d.rectangle((*pt(180, 28), *pt(224, 24)), INK)
        d.rectangle((*pt(-24, 29), *pt(-14, 0)), SOFT)
        d.text(((X - 26) * k, (Y + 4) * k), name, INK, F(8 * k))
        d.text(((X - 26) * k, (Y + 15) * k), why, SOFT, F(5 * k + 4))
    im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
    f = ROOT / "local/art-directions/fp-loco-b/sheets/profiles.png"
    im.save(f)
    print(f, im.size)


main()
