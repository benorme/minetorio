"""sheets.py all|yard: the owner's two pictures, into local/art-directions/fp-floors/sheets."""
import sys
from scene import *                                              # noqa: F403
NAME = {"stone-brick": ("Stone brick", "granite setts, laid in courses"), "concrete": ("Concrete", "precast yard slabs, crane sockets"),
        "hazard-concrete": ("Hazard concrete", "the same slabs, worn lining paint"), "refined-concrete": ("Refined concrete", "ground, sealed panels, steel edge"),
        "refined-hazard-concrete": ("Refined hazard concrete", "the same panels, painted and sealed")}


def one(n):
    at = lambda x, z: n if x >= 1 and z >= 1 else None           # noqa: E731
    items = [("assembling-machine-2", (3, 3), 0, 0, None), ("inserter", (4, 6), 8, 0, {"arm_rot": .3})] + [("transport-belt", (x, 7), 4, 0, None) for x in range(1, 9)]
    return Yard("one" + n, (9, 9), at, items, [(6.9, 4.9)])


def near(n):
    return Yard("near" + n, (16, 16), lambda x, z: n if 1 <= x < 13 and 1 <= z < 9 else None,
                [("assembling-machine-2", (4, 3), 0, 0, None), ("inserter", (5, 2), 0, 0, None)] + [("transport-belt", (x, 1), 4, 0, None) for x in range(1, 13)], [(8.3, 6.1)])


def far(n):
    s = [(m, (x, z), 0, 0, None) for i, x in enumerate(range(4, 42, 6)) for m, z in ((("assembling-machine-2", "assembling-machine-3", "lab", "electric-furnace")[i % 4], 5),
         (("storage-tank", "assembling-machine-1", "chemical-plant")[i % 3], 12), (("electric-furnace", "assembling-machine-3")[i % 2], 24))]
    s += [("transport-belt", (x, z), 4, 0, None) for x in range(2, 46) for z in (9, 10, 21)]
    return Yard("tw" + n, (48, 32), lambda x, z: n if 2 <= x < 46 and 2 <= z < 30 else None, s, [(20, 18)])


def all_():
    W, G = 720, 20
    cols = []
    for n in FIVE:
        y = one(n)
        a = y.iso(2, 150).image(P.BG)
        a = a.resize((W, round(a.height * W / a.width)), Image.LANCZOS)
        b = near(n).eye(9.2, 1.6, 10.2, -31, -15, W, 480, reach=32, step=1).image()
        t = far(n).top(W / 768)
        ims = [a, b, t.image(P.BG), t.night(P.BG).crop((0, 0, W, 300))]
        cols.append(ims)
        print(n, flush=True)
    caps = ["", "At a player's eyes", "From high up", "The same at night"]
    H = [max(c[i].height for c in cols) for i in range(4)]
    im = Image.new("RGB", (5 * W + 6 * G, 100 + sum(H) + 4 * 44 + G), P.BG)
    for i, c in enumerate(cols):
        x, y = G + i * (W + G), 20
        P.text(im, (x, y), NAME[FIVE[i]][0], 40)
        P.text(im, (x, y + 48), NAME[FIVE[i]][1], 24, P.SOFT)
        y += 80
        for j, p in enumerate(c):
            if caps[j]:
                P.text(im, (x, y + 8), caps[j], 22, P.SOFT)
                y += 40
            im.paste(p, (x, y))
            y += H[j]
    return im


def yard():
    from yard import Y, EYES
    W, G = 2560, 20
    a = Y.iso(2, 150).image(P.BG)
    a = a.resize((W, round(a.height * W / a.width)), Image.LANCZOS)
    w, h = (W - G) // 2, 714
    b = [(t, Y.eye(*e, w, h)) for t, e in EYES]
    b = [(t, c.image()) for t, c in b] + [("The lane at night", b[2][1].night(P.BG)), ("The roof at night", b[3][1].night(P.BG))]
    im = Image.new("RGB", (W + 2 * G, 100 + a.height + 3 * (h + 50) + G), P.BG)
    P.text(im, (G, 18), "One yard, five floors", 40)
    P.text(im, (G, 66), "Setts at the old end, slabs in the middle, refined under the late machines, hazard paint where a person should not stand.", 24, P.SOFT)
    im.paste(a, (G, 100))
    for i, (t, p) in enumerate(b):
        x, y = G + i % 2 * (w + G), 100 + a.height + i // 2 * (h + 50)
        P.text(im, (x, y + 10), t, 26)
        im.paste(p, (x, y + 46))
    return im


for w in sys.argv[1:]:
    im = {"all": all_, "yard": yard}[w]()
    P.save(im, SHEETS / (w + ".png"))
    print(w, im.size)
