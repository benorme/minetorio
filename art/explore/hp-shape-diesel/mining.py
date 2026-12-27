"""Electric mining drill: a rotary rig. Riveted lattice derrick over the hole, a
corrugated power house along the west, and an open drawworks with its motor."""
from kit import Model, anim
from diesel import *            # noqa: F401,F403


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    for z in (6, 34, 62, 86):
        beam(b, (2, 0, z), (94, 7, z + 5))
    b.box((3, 7, 3), (93, 10, 93), flat("charcoal", 0), up=chequer())
    Yw = ribbed("yellow", 0, 4)
    # power house
    win = Paint(lambda f: [(px(X, 8, "charcoal", 1, 14, 9)(f), px(X + 1, 9, "glass", 1, 12, 7)(f), lamp(X + 1, 9, "lamp", 0, 3, 3)(f), lamp(X + 5, 9, "lamp", 0, 4, 3)(f), lamp(X + 5, 13, "lamp", 0, 4, 3)(f), lamp(X + 10, 13, "lamp", 0, 3, 3)(f)) for X in (30, 72 if f.w > 80 else 30)] and None)
    b.box((5, 10, 8), (35, 42, 90), Yw, south=Yw + door(8, 7, 14, 25, "yellow", 0) + bars(2, 24, 6),
          east=Yw + louvres(6, 6, 18, 18, "yellow") + door(54, 7, 15, 25, "yellow") + win, west=Yw + louvres(2, 6, 24, 18, "yellow") + win)
    for x0, x1, y0, y1 in ((5, 35, 42, 45), (10, 30, 45, 48), (15, 25, 48, 51)):
        b.box((x0, y0, 9), (x1, y1, 89), flat("yellow", -1))
    roof = ribbed("yellow", 1, 4)
    for sg, px0 in ((1, 3), (-1, 37)):                                       # pitched roof of corrugated iron
        with b.rotated("z", 29 * sg, (px0, 41, 48)):
            x0, x1 = (3, 23) if sg > 0 else (17, 37)
            b.box((x0, 41, 6), (x1, 42, 92), flat("yellow"), up=roof + (Paint(lambda f: [f.rect(0, y, f.w, 1, T("yellow", -1)) for y in (28, 57)] and None) + (bars(2, 6, -7) if sg > 0 else NOTHING)))
    b.box((17, 51, 20), (23, 56, 78), flat("yellow", 0), side=louvres(0, 0, 80, 5, "yellow"), up=flat("yellow", 1))    # ridge vent
    stack(b, 12, 16, 42, 86, 3, shield=16)
    # derrick
    cx, cz, y0, half, top = 62, 36, 14, 24, 8
    b.box((cx - 26, 10, cz - 26), (cx + 26, 14, cz + 26), flat("charcoal"), up=chequer("charcoal", 1))
    tilt, L = 8.35, 111
    lat = c_lattice("yellow", 0, 16, 4, 28, 1.7)
    for ax, sg in (("x", -1), ("x", 1), ("z", 1), ("z", -1)):
        if ax == "x":
            z = cz + half - 2 if sg < 0 else cz - half
            with b.rotated("x", sg * tilt, (cx, y0, cz - sg * half)):
                b.box((cx - half, y0, z), (cx + half, y0 + L, z + 2), lat, solid=False, only=("north", "south"))
        else:
            x = cx + half - 2 if sg > 0 else cx - half
            with b.rotated("z", sg * tilt, (cx + sg * half, y0, cz)):
                b.box((x, y0, cz - half), (x + 2, y0 + L, cz + half), lat, solid=False, only=("east", "west"))
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.box((cx + sx * 23 - 3, 14, cz + sz * 23 - 3), (cx + sx * 23 + 3, 18, cz + sz * 23 + 3), flat("cast", 1))
    b.box((cx - 11, 123, cz - 11), (cx + 11, 126, cz + 11), flat("yellow"), up=grating("charcoal", 0) + at(5, 5, 12, 12, flat("yellow", 1)))    # water table
    b.box((cx - 6, 126, cz - 4), (cx + 6, 129, cz + 4), flat("cast"))
    b.cyl((cx - 2, 130, cz), 4, 4, flat("cast", 1), axis="x", cap=polished("steel", 0))                                        # crown sheave
    b.box((cx + 8, 126, cz + 8), (cx + 10, 130, cz + 10), flat("red"), glow=True)
    # rotary table, spoil hopper on the north
    b.box((cx - 10, 14, cz - 10), (cx + 10, 18, cz + 10), flat("cast"), side=flat("cast") + hazard(0, 0, 20, 4), up=flat("cast", 1) + disc(None, None, 16, *T("steel", -1)) + disc(None, None, 10, *T("cast", -2)))
    with b.rotated("x", 24, (50, 16, 10)):
        b.box((41, 14, 2), (57, 16, 18), flat("cast", 1), up=polished("steel", -1))
        b.box((39, 14, 2), (41, 21, 18), flat("cast", 1)), b.box((57, 14, 2), (59, 21, 18), flat("cast", 1))
    # drawworks: open drum, gear guard, ribbed motor
    b.box((40, 10, 68), (92, 13, 92), flat("charcoal", 1))
    with hook(b, lambda x, y, z, d, t: T("steel", (0, -1, -2)[x % 3]) if d not in ("east", "west") else None):
        b.cyl((46, 24, 78), 9, 18, flat("steel"), axis="x")
    for x in (43, 64):
        b.cyl((x, 24, 78), 12, 3, flat("cast", 1), axis="x", cap=flat("cast", 1) + disc(None, None, 16, *T("cast", -1)) + disc(None, None, 5, *T("steel", 0)))
    guard = riveted("yellow", 0, 0)
    b.box((67, 13, 68), (72, 40, 90), guard, up=flat("yellow", 1))
    fins = ribbed("cast", 1, 2, False)
    with hook(b, lambda x, y, z, d, t: T("charcoal", (1, 0, -2)[(y + z) % 3]) if d not in ("east", "west") and x < 86 else None):
        b.cyl((72, 25, 79), 10, 18, flat("charcoal", 1), axis="x", cap=flat("alu", -2) + disc(None, None, 14, *T("alu", -1)) + disc(None, None, 5, *T("cast", -1)))
    b.box((76, 34, 75), (84, 38, 83), flat("charcoal", 1), south=flat("charcoal", 1) + px(2, 1, "steel", 0, 4, 2))              # terminal box
    pipe(b, [(80, 37, 83), (80, 37, 91), (80, 11, 91)], 1, "rubber", 1)
    for x in (57,):                                                                                                            # fast line up to the crown
        with b.rotated("x", -20.5, (x, 33, 78)):
            b.box((x, 33, 77), (x + 1, 138, 78), flat("steel", -1), solid=False, only=("north", "south", "east", "west"))
    rail(b, 92, 12, 93, 66, 10)
    b.box((86, 14, 62), (90, 30, 66), flat("charcoal", 1), south=flat("charcoal", 1) + px(1, 2, "steel", 0, 2, 2))
    with b.rotated("x", 20, (88, 30, 64)):
        b.box((87, 30, 63), (88, 42, 64), flat("steel", 0)), b.box((86, 41, 62), (89, 44, 65), flat("oxide"))
    q = m.part("string", anim=anim("spin", (cx, 0, cz), (0, 1, 0), "work", scale=360))
    def flight(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (y + x) % 10
                f.set(x, y, T("steel", 1 if k < 2 else 0 if k < 4 else -2 if k < 6 else -1))
    q.box((cx - 4, 18, cz - 4), (cx + 4, 60, cz + 4), Paint(flight))
    q.box((cx - 2, 60, cz - 2), (cx + 2, 84, cz + 2), polished("steel", 1))
    h = m.part("block", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=20, wave="tri"))
    h.box((cx - 6, 76, cz - 5), (cx + 6, 90, cz + 5), flat("cast", 1), side=flat("cast", 1) + hazard(0, 5, 12, 4))
    h.box((cx - 3, 90, cz - 3), (cx + 3, 98, cz + 3), flat("oxide"))
    for x in (cx - 2, cx + 1):
        h.box((x, 98, cz), (x + 1, 122, cz + 1), flat("steel", -1), solid=False)
    return m


def models():
    return [drill()]
