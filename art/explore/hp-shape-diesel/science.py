"""Lab: a high-voltage research station of about 1938. A low streamlined hall in
cream enamel with a tube-lit ribbon window, and on its roof an electrostatic
generator: a polished aluminium sphere on an insulated column."""
from kit import Model, anim
from diesel import *            # noqa: F401,F403


def lab():
    m = Model("lab", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    b.round((3, 0, 5), (93, 2, 93), [(12, 0), (6, 3), (0, 12)], flat("charcoal", -2))
    steps = [(17, 0), (11, 2), (6, 6), (2, 11), (0, 17)]

    def hall(x, y, z, d, t):
        if d in ("up", "down"):
            return None
        a = x if d in ("north", "south") else z
        if 20 <= y < 33:
            if y in (20, 32):
                return T("alu", 1 if y == 32 else -1)
            if a % 16 in (0, 1):
                return T("alu", 0 if a % 16 else -1)
            if y < 22 + (hash_(a // 4, 5) % 3 + 1 if hash_(a // 4, 9) % 3 else 0):
                return ("glass", 1 + (y == 21))                                          # benches and apparatus against the light
            return ("litglass", 2 if y in (29, 30) else 1 if y > 25 else 0, 1)           # tubes at the head
        if y in (36, 37, 39, 40):
            return T("alu", 1 if y % 3 else -1)                                          # speed lines are pressed gutter mouldings
        if y < 8:
            return T("charcoal", 1 if y == 7 else 0)
        if a % 32 == 8:
            return T("white", -2)
        return None
    with tagged(b, clean=1):
        with hook(b, hall):
            b.round((4, 2, 6), (92, 44, 92), steps, flat("white"), cap=skin("white", 0, 30, 30))
        b.round((9, 44, 11), (87, 47, 87), [(14, 0), (8, 3), (3, 7), (0, 14)], flat("alu", 0), cap=flat("white", 0) + skin("white", 1, 26, 26))
        # entrance on the south-east with canopy and steps
        en = flat("white") + at(3, 6, 12, 26, flat("alu", -1) + at(2, 3, 3, 10, emit(flat("litglass", 0))) + at(7, 3, 3, 10, emit(flat("litglass", 0))) + px(6, 1, "alu", -3, 1, 25) + px(4, 15, "steel", 2, 1, 4) + px(7, 15, "steel", 2, 1, 4))
        b.box((60, 5, 90), (78, 37, 94), flat("white"), south=en)
        b.box((57, 37, 88), (81, 40, 95), flat("alu", 0), south=flat("alu", 1) + px(0, 1, "alu", -2, 24, 1))
        b.box((60, 0, 90), (78, 5, 95), flat("concrete", 1))
        # generator: drum base, ribbed insulating column, sphere
        cx, cz = 34, 38
        with hook(b, lambda x, y, z, d, t: T("alu", 1) if y in (47, 55) and d != "up" else T("alu", -2) if y == 48 and d != "up" else None):
            b.cyl((cx, 47, cz), 15, 9, flat("alu", -1), cap=flat("alu", 0))
        with hook(b, lambda x, y, z, d, t: T("porcelain", (2, 0, -2)[y % 3]) if d not in ("up", "down") else None):
            b.cyl((cx, 56, cz), 7, 30, flat("porcelain"))
        y = 84
        for h, rr, tone in ((2, 8, -2), (3, 12, -2), (4, 15, -2), (4, 17, -1), (10, 18, 0), (4, 17, 0), (4, 15, 1), (3, 12, 1), (2, 8, 1)):
            q = flat("alu", tone)
            with tagged(b, ao=0), hook(b, lambda x, yy, z, d, t: T("alu", -3) if yy == 101 and d not in ("up", "down") else T("alu", 2) if yy in (102, 103) and d not in ("up", "down") and hash_(x // 5, z // 5) % 3 else None):
                b.cyl((cx, y, cz), rr, h, q, cap=flat("alu", tone + 1))
            y += h
        # discharge terminal: a small sphere on a stand-off
        for z in (58,):
            b.box((66, 47, z), (74, 50, z + 8), flat("charcoal", 1))
            b.box((69, 50, z + 3), (71, 86, z + 5), polished("alu", 0))
            b.box((66, 60, z), (74, 62, z + 8), flat("porcelain", 1)), b.box((66, 66, z), (74, 68, z + 8), flat("porcelain", 1))
            b.cyl((70, 86, z + 4), 5, 8, flat("alu", 0), cap=flat("alu", 2))
        # roof plant
        b.box((16, 47, 64), (52, 50, 80), flat("alu", 0), up=flat("alu", 0) + at(2, 2, 32, 12, Paint(lambda f: [f.set(x, y, T("alu", -1) if x % 8 == 7 else ("litglass", 1 if (x % 8 + y) % 12 < 3 else 0, 1)) for y in range(f.h) for x in range(f.w)])))
        b.box((62, 47, 18), (84, 54, 40), flat("alu", -1), side=louvres(2, 2, 18, 3, "alu"), up=flat("alu", 0) + disc(None, None, 18, *T("oil", 0)))
        for x, z in ((56, 18), (56, 28)):                                               # cowl vents
            b.cyl((x, 47, z), 3, 10, flat("alu", 0)), b.cyl((x, 57, z), 4, 3, flat("alu", 1))
    # gas bottles behind the entrance
    for i, z in enumerate((40, 47, 54, 61)):
        b.box((92, 2, z), (95, 26, z + 6), flat("charcoal", 2 if i % 2 else 3), up=flat("steel", 0))
    b.box((91, 18, 39), (96, 20, 68), flat("steel", 0))
    f = m.part("fan", anim=anim("spin", (73, 55, 29), (0, 1, 0), "work", scale=360))
    f.box((65, 55, 21), (81, 56, 37), c_fan("alu", -1), only=("up", "down"))
    return m


def models():
    return [lab()]
