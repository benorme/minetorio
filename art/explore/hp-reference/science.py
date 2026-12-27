"""Science: a prefabricated analyser house on a skid, the cleanest thing on
site. White insulated panels, a glazed corner with the lit bench behind it,
roof plant, fume stacks and a tall white cryogenic tank."""
from rig import *


def bench(x, y, w, h, seed=0):
    """A lit laboratory seen through glass: ceiling light, back wall, shelves,
    instruments on a bench, screens, one soft reflection."""
    def fn(f):
        X, Y = P(x, w, f.w), P(y, h, f.h)
        f.rect(X - 1, Y - 1, w + 2, h + 2, T("graphite", -1))
        b = h * 2 // 3
        for j in range(h):
            for i in range(w):
                t = ("litglass", 3 if j == 1 else 2 if j < h // 3 else 1)
                if j == h // 4 + 2 and i % 21 < 13:
                    t = ("litglass", 1)                             # shelf, bottles above
                elif h // 4 - 1 <= j < h // 4 + 2 and i % 21 < 12 and hash_(i // 2, seed) % 3:
                    t = ("litglass", hash_(i // 2, 9, seed) % 2)
                if j == b:
                    t = ("litglass", 3)
                elif j > b:
                    t = ("litglass", 0 if (i + seed) % 12 == 0 or j > b + 1 and i % 12 > 9 else 1 if j == b + 1 else 0)
                f.set(X + i, Y + j, (*t, 1))
        i, k = 3, seed
        while i < w - 9:                                            # instruments
            q, hh = 5 + hash_(k, 1) % 5, 4 + hash_(k, 2) % max(1, h // 4)
            f.rect(X + i, Y + b - hh, q, hh, ("litglass", 0, 1))
            if hash_(k, 3) % 2:
                f.rect(X + i + 1, Y + b - hh + 1, q - 2, max(1, hh - 3), ("screen", 2 if hash_(k, 4) % 2 else 1, 1))
            i += q + 2 + hash_(k, 5) % 5
            k += 1
        for j in range(h):                                          # reflection
            for i in range(w):
                if (i + j) % 47 in (8, 9, 10, 13):
                    t = f.get(X + i, Y + j)
                    if t[0] == "litglass":
                        f.set(X + i, Y + j, ("litglass", min(3, t[1] + 1), 1))
    return Paint(fn)


def lab():
    m = Plant("lab", (3, 3), "late", pose={"work": .3})
    b = m.part("body")
    wh, ss, gr = flat("white"), stainless(0), flat("graphite")
    slab(b, 1, 1, 95, 95, 3, joint=48)
    for x in (10, 44, 76):                                                          # jack legs under a clear gap
        for z in (10, 74):
            b.box((x, 3, z), (x + 8, 9, z + 8), gr), b.box((x - 1, 3, z - 1), (x + 9, 4, z + 9), flat("steel", -1))
    beam(b, (5, 9, 5), (83, 14, 83), "graphite", 0)
    joints = seam_v(26, 52, d=-2)
    south = wh + seam_v(22, d=-2) + bench(25, 5, 51, 21, 3) + px(25, 27, "white", -1, 51, 1) + bars(1, x=4, y=5, w=2, h=9) + text("LAB", 4, 30, "ink") + door(5, -1, 14, 32, 1, False) + window(9, -18, 6, 9)
    south = wh + seam_v(21, d=-2) + bench(24, 5, 52, 22, 3) + door(4, -1, 14, 32, 1, False) + window(8, -17, 6, 10) + text("LAB 1", 24, 34, "ink") + seam_h(30, d=-1) + lit(9, 5, "go", 4, 1)
    b.box((6, 14, 6), (82, 56, 82), wh, south=south, east=wh + bench(3, 5, 32, 22, 8) + seam_v(38, 58, d=-2) + louvre(62, 26, 10, 10), north=wh + joints + louvre(6, 6, 16, 12) + panel(57, 8, 14, 22), west=wh + joints + panel(6, 24, 16, 14))
    b.box((5, 56, 5), (83, 59, 83), ss)                                             # roof coping, membrane inside it
    b.box((7, 58, 7), (81, 60, 81), flat("white", -1), up=flat("white", 0) + seam_v(26, 52, d=-1) + bars(1, x=5, y=-4, w=3, h=10))
    # canopy and steps at the door
    b.box((8, 48, 82), (26, 50, 90), gr, up=gr), b.box((9, 3, 83), (25, 8, 92), gr, up=grate("steel", -1)), b.box((9, 8, 83), (25, 13, 87), gr, up=grate("steel", -1))
    rail(b, 25, 83, 25, 92, 8, 17, "stainless")
    # roof plant: rooflight, air handler, fan, stacks
    b.box((12, 60, 52), (46, 63, 76), ss, up=ss + bench(2, 2, 30, 20, 5).__class__(lambda f: (f.rect(2, 2, f.w - 4, f.h - 4, ("litglass", 2, 1)), [f.rect(x, 2, 1, f.h - 4, T("graphite", 1)) for x in (12, 22)], [f.set(x, y, ("litglass", 3, 1)) for y in range(3, f.h - 3) for x in range(3, f.w - 3) if (x + y) % 19 < 5 and x not in (12, 22)])))
    ahu = galv(1)
    b.box((12, 62, 12), (48, 78, 34), ahu, south=ahu + seam_v(12, 24) + louvre(14, 3, 9, 9) + panel(26, 3, 8, 10), east=ahu + mesh(3, 3, 15, 9), west=ahu + mesh(3, 3, 15, 9), up=ahu + seam_v(12, 24))
    b.box((14, 60, 14), (46, 62, 32), gr)
    b.box((48, 63, 18), (62, 71, 28), ahu, up=ahu + seam_v(6))
    drum(b, (64, 60, 58), 12, 6, ss, n=16)
    b.box((52, 65, 46), (76, 66, 70), round_cut(gr + Paint(lambda f: [f.set(x, y, T("graphite", -4)) for y in range(f.h) for x in range(f.w)]) , 0), only=("up",), solid=False)
    fan = m.part("fan", anim=anim("spin", (64, 0, 58), (0, 1, 0), "work", scale=360, rate=2))
    fan.box((53, 66, 47), (75, 67, 69), rotor("stainless", -1), only=("up",), solid=False)
    m.part("guard").box((52, 68, 46), (76, 69, 70), round_cut(Paint(lambda f: [f.set(x, y, T("steel", 0) if x % 4 == 0 or (x - 11.5) ** 2 + (y - 11.5) ** 2 > 121 else None) for y in range(f.h) for x in range(f.w)])), only=("up",), solid=False)
    for x, h in ((66, 52), (75, 44)):
        drum(b, (x, 60, 22), 3, h, stainless(0) + seam_h(20), n=8)
        disc(b, (x, 60, 22), 5, 2, gr, n=8), disc(b, (x, 60 + h, 22), 4, 3, stainless(1), n=8)
    b.box((64, 92, 21), (78, 93, 22), flat("steel", 0))
    # cryogenic tank and its pad, vaporiser, gas line into the wall
    drum(b, (88, 8, 24), 7, 54, wh + seam_h(14, 40, d=-1) + weld_v(0), n=12, on={11: wh + text("N", None, 12, "blue", 0), 0: wh + px(None, 8, "blue", 0, 4, 3)})
    cone(b, (88, 62, 24), 7, 3, 4, wh, 12, flat("white", 1))
    for x, z in ((82, 18), (92, 18), (82, 28), (92, 28)):
        b.box((x, 3, z), (x + 2, 9, z + 2), gr)
    pipe(b, [(87, 66, 23), (87, 70, 23), (80, 70, 23), (80, 60, 23)], 2, stainless(1))
    pipe(b, [(87, 12, 31), (87, 12, 42), (82, 12, 42)], 2, stainless(1), flat("steel", -1))
    for i in range(4):                                                              # gas bottles in a rack
        q = ("green", "white", "drab", "charcoal")[i]
        drum(b, (89, 4, 50 + 8 * i), 3, 26, flat("steel", 0) + px(0, 0, q, 0, 9, 5), n=8, cap=flat(q, 1))
        b.box((88, 30, 49 + 8 * i), (90, 33, 51 + 8 * i), flat("copper", 0))
    b.box((85, 3, 45), (94, 4, 79), gr), b.box((92, 18, 46), (93, 20, 78), flat("safety", -1))
    return m


def models():
    return [lab()]
