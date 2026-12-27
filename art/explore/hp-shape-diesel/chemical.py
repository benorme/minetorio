"""Chemical plant: an oil-works process unit of the 1940s. A riveted reaction
kettle with its agitator, a horizontal autoclave, a tall fractionating column."""
from kit import Model, anim
from diesel import *            # noqa: F401,F403


def plant():
    m = Model("chemical-plant", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    slab(b, 2, 2, 94, 94)
    for lo, hi in (((3, 5, 3), (93, 9, 5)), ((3, 5, 91), (93, 9, 93)), ((3, 5, 5), (5, 9, 91)), ((91, 5, 5), (93, 9, 91))):
        b.box(lo, hi, flat("concrete", 0))                                   # spill kerb
    deck = flat("green", -1) + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h) for x in range(f.w) if vn(x / 9, y / 9, 61) > .6 or x % 28 == 0])
    b.box((5, 5, 5), (91, 6, 91), deck)                                      # acid-proof floor paint in the bund
    # kettle
    kx, kz = 62, 56
    b.cyl((kx, 5, kz), 17, 11, flat("cast"), side=flat("cast"))              # skirt
    b.box((52, 7, 72), (64, 15, 75), flat("cast", 1), south=flat("cast", 0) + firelight(2, 2, 8, 5))      # burner mouth
    with hook(b, shell("green", 0, 14, 22)):
        b.cyl((kx, 16, kz), 25, 40, flat("green"), cap=flat("green"))
    with hook(b, lambda x, y, z, d, t: T("steel", 0) if d not in ("up", "down") and (x + z) % 4 == 0 else None):
        b.cyl((kx, 56, kz), 26, 4, flat("green", -1), cap=flat("green", 0) + Paint(lambda f: [f.set(round(26 + 23.5 * math.cos(a * math.pi / 16)), round(26 + 23.5 * math.sin(a * math.pi / 16)), T("steel", 0)) for a in range(32)]))   # bolted cover
    b.cyl((kx, 60, kz), 19, 5, flat("green"), cap=flat("green", 0))
    b.cyl((kx, 65, kz), 11, 3, flat("green"), cap=flat("green", 0))
    b.box((55, 68, 49), (69, 78, 63), flat("cast", 1), south=flat("cast", 1) + panel(3, 2, 8, 6, "cast", 1))           # gearbox
    with hook(b, lambda x, y, z, d, t: T("charcoal", (1, 0, -2)[(y + z) % 3]) if d not in ("east", "west") and x < 85 else None):
        b.cyl((69, 73, 56), 6, 18, flat("charcoal", 1), axis="x", cap=flat("alu", -2) + disc(None, None, 6, *T("cast", 0)))  # agitator motor
    b.cyl((46, 60, 68), 4, 5, flat("cast", 1), cap=flat("cast", 1) + disc(None, None, 4, *T("steel", 0)))              # manhole
    valve(b, 78, 60, 46)
    # autoclave
    for x in (12, 28):
        b.box((x, 5, 66), (x + 5, 14, 88), flat("concrete", 0))
    with hook(b, lambda x, y, z, d, t: T("green", -2) if x in (17, 31) else T("green", 1) if x in (18, 30, 32) else T("green", 1) if x in (14, 21, 28, 34) and (y + z) % 4 == 0 else None):
        b.cyl((8, 23, 77), 12, 30, flat("green"), axis="x", cap=flat("green"))
    for x0, r, w, m_ in ((5, 13, 3, "cast"), (3, 9, 2, "green")):
        b.cyl((x0, 23, 77), r, w, flat(m_, 1), axis="x", cap=flat(m_, 1) + Paint(lambda f: [f.set(round(f.w / 2 - .5 + (f.w / 2 - 2) * math.cos(a * math.pi / 8)), round(f.h / 2 - .5 + (f.h / 2 - 2) * math.sin(a * math.pi / 8)), T("steel", 1)) for a in range(16)]))
    b.box((20, 34, 74), (26, 40, 80), flat("cast", 1)), valve(b, 23, 40, 77)
    # column
    col = shell("cast", 1, 22, 0)
    with tagged(b, soot=None):
        with hook(b, lambda x, y, z, d, t: col(x, y, z, d, t)):
            b.cyl((22, 5, 26), 11, 117, flat("cast", 1), cap=flat("cast", 1))
    b.cyl((22, 122, 26), 7, 4, flat("cast", 1), cap=flat("cast", 1))
    b.box((21, 126, 25), (23, 129, 27), flat("red"), glow=True)
    for y in (62, 98):
        b.box((8, y, 12), (37, y + 2, 40), flat("charcoal", 0), up=grating())
        rail(b, 8, 39, 37, 40, y + 2), rail(b, 36, 12, 37, 40, y + 2), rail(b, 8, 12, 37, 13, y + 2), rail(b, 8, 12, 9, 40, y + 2)
    ladder(b, 34, 20, 5, 98)
    for y in (76, 112):
        b.box((35, y, 38), (37, y + 3, 40), flat("lamp"), glow=True)
    # pipework: vapour line over to the kettle, feed from the autoclave
    pipe(b, [(33, 114, 24), (46, 114, 24), (46, 70, 24)], 3, "galv", -1)
    pipe(b, [(46, 70, 24), (46, 64, 24), (46, 64, 46)], 3, "galv", -1)
    b.box((42, 88, 20), (50, 90, 28), flat("steel", 0))
    pipe(b, [(23, 14, 66), (23, 14, 40)], 3, "galv", -1)
    pipe(b, [(38, 23, 77), (44, 23, 77), (44, 23, 70)], 2, "galv", -1)
    # feed pumps on the north-east
    b.box((70, 5, 12), (90, 8, 26), flat("charcoal", 1))
    with hook(b, lambda x, y, z, d, t: T("green", (1, 0, -2)[y % 3]) if d in ("north", "south") else None):
        b.box((71, 8, 14), (82, 18, 24), flat("green"))
    b.cyl((82, 13, 19), 5, 5, flat("cast", 1), axis="x", cap=polished("steel", 0))
    for x in (16, 80):                                                       # four ports
        for z0, z1, fz in ((0, 14, 0), (82, 96, 94)):
            b.cyl((x, 12, z0), 6, z1 - z0, flat("galv", -1), axis="z")
            b.box((x - 8, 4, fz), (x + 8, 20, fz + 2), flat("steel", -1) + bolts_(2))
    s = m.part("agitator", anim=anim("spin", (62, 0, 56), (0, 1, 0), "work", scale=360))
    s.box((59, 78, 53), (65, 84, 59), polished("steel", 0)), s.box((55, 84, 54), (69, 86, 58), flat("cast", 2))
    return m


def bolts_(k):
    return Paint(lambda f: [f.set(x, y, T("steel", 2)) for x in (k, f.w - 1 - k) for y in (k, f.h - 1 - k)] and None)


def models():
    return [plant()]
