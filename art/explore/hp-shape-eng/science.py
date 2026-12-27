"""Lab: a prefabricated two-module laboratory. The lower module holds the
entrance, plant room and gas store; the upper is a glazed laboratory set across
it, with a roof terrace, fume stacks and a liquid-nitrogen vessel. The newest
thing on site."""
from kit import Model, anim
from kit.paint import Paint, at, emit, rect
from painters import (NOTHING, T, bare, chequer, door, fan, flat, galv, glass, grating, hatch, lamp, louvre, moulded, nameplate, noise, on, px, rows, seam, stainless)
from parts import (ALL5, bolts, drum, edgebolts, handwheel, pipe, rail, rung, slab)


def room(seed=0, bay=20):
    """A lit laboratory seen through its glazing: ceiling strips, wall units,
    a bench line with instruments, slim stainless mullions."""
    def fn(f):
        W, H = f.w, f.h
        for y in range(H):
            for x in range(W):
                t = ("litglass", 1, 1) if y < H * .62 else ("litglass", 0, 1)
                f.set(x, y, t)
        for x in range(W):
            if (x + seed) % 11 < 8:
                f.set(x, 2, ("room", 3, 1))
                f.set(x, 3, ("litglass", 2, 1))
        by = H - 7                                          # bench top
        f.rect(0, by, W, 1, ("room", 2, 1))
        f.rect(0, by + 1, W, 6, ("room", 0))
        for x in range(4, W, 9):
            f.rect(x, by + 2, 1, 5, ("glass", 2))
        k = 0
        x = 2 + seed % 3
        while x < W - 4:                                    # instruments on the bench
            w = (5, 3, 6, 4)[(k + seed) % 4]
            h = (6, 4, 7, 9)[(k + seed) % 4]
            f.rect(x, by - h, w, h, ("room", 1))
            f.rect(x, by - h, w, 1, ("room", 2, 1))
            if w > 3:
                f.rect(x + 1, by - h + 1, w - 2, 3, ("screen", 0, 1))
                f.set(x + 1, by - h + 2, ("screen", 1, 1))
            x += w + (3, 5, 2, 6)[(k * 3 + seed) % 4]
            k += 1
        for x in range(0, W, bay):
            f.rect(x, 0, 1, H, T("graphite", 1))
        f.rect(W - 1, 0, 1, H, T("graphite", 1))
        f.rect(0, 0, W, 1, T("graphite", 1)), f.rect(0, H - 1, W, 1, T("graphite", 1))
    return Paint(fn)


def coping(m="white"):
    return on(lambda f: [f.rect(*r, T(m, 1)) for r in ((0, 0, f.w, 2), (0, f.h - 2, f.w, 2), (0, 0, 2, f.h), (f.w - 2, 0, 2, f.h))]
              + [f.rect(*r, T(m, -2)) for r in ((2, 2, f.w - 4, 1), (2, 2, 1, f.h - 4))])


def lab():
    m = Model("lab", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    white, wall = flat("white"), moulded("white", 0, 24)
    slab(b, 1, 1, 95, 95, 2, joint=False)
    b.box((6, 2, 34), (90, 8, 90), flat("graphite", -1), only=ALL5)                                            # shadow plinth
    # lower module
    ent = wall + door(60, -1, 16, 34) + at(63, 7, 10, 24, room(1, 30)) + rect(75, 17, 1, 8, "stainless", 1) + at(6, 9, 46, 20, room(0, 23))
    b.box((4, 8, 32), (92, 48, 88), wall, south=ent, east=wall + at(4, 9, 22, 20, room(2, 22)) + louvre(36, 20, 14, 16, "white", -1),
          up=grating("galv", 0) + coping("graphite"))
    b.box((62, 44, 88), (84, 46, 95), flat("graphite", 1), down=flat("graphite", 1) + emit(rect(None, None, 10, 2, "led", 0)))      # entrance canopy
    b.box((62, 2, 88), (82, 8, 95), galv(-1), up=grating("galv", 0), only=ALL5)                                # landing, steps to the west
    b.box((56, 2, 88), (62, 5, 95), galv(-1), up=grating("galv", 0), only=ALL5)
    rail(b, (62, 94), (83, 94), 8, "stainless", 16)
    rail(b, (82, 88), (82, 94), 8, "stainless", 16)
    m.part("doorlamp").box((78, 38, 88), (80, 40, 89), flat("go"), glow=True)
    # upper module, set back over the lower and carried out over the yard behind it
    b.box((24, 48, 14), (94, 50, 74), flat("graphite"), down=flat("graphite", -1))                             # transfer frame
    b.box((24, 50, 14), (94, 84, 74), wall, up=white + coping() + on(lambda f: [seam(f, 35, 2, 1, f.h - 4)]),
          south=white + at(4, 5, 62, 25, room(3, 31)), east=white + at(6, 5, 50, 25, room(5, 25)), north=white + at(6, 5, 58, 25, room(7, 29)), west=wall + door(30, -1, 14, 32, window=True))
    for x in (28, 86):
        b.box((x, 2, 16), (x + 5, 48, 21), stainless(-1), only=("north", "south", "east", "west"))             # columns
    rail(b, (5, 33), (5, 88), 48, "stainless", 16)
    rail(b, (5, 87), (91, 87), 48, "stainless", 16)
    rail(b, (91, 74), (91, 88), 48, "stainless", 16)
    # roof plant: air handler, duct, fume stacks, fan-filter unit, rooflight
    ahu = galv(1)
    b.box((28, 84, 17), (56, 98, 35), ahu, south=ahu + hatch(2, 2, 10, 10) + louvre(15, 2, 11, 10, "galv"), east=ahu + louvre(3, 2, 12, 10, "galv"), up=ahu + rect(4, 4, 8, 10, "galv", -1))
    b.box((56, 87, 21), (72, 95, 31), ahu, up=ahu + on(lambda f: seam(f, 8, 0, 1, f.h)))
    for x, h in ((74, 128), (83, 118)):
        drum(b, (x + 2, 84, 26), 3, h - 84, stainless(0), cap=flat("stainless", -3))
        b.box((x - 2, h - 5, 22), (x + 6, h - 3, 30), stainless(-1), only=ALL5)
    b.box((72, 104, 25), (88, 105, 27), stainless(-2), only=ALL5)                                              # tie between the stacks
    b.box((30, 84, 44), (60, 87, 68), flat("graphite", 1), up=flat("graphite", 1) + at(1, 1, 28, 22, on(lambda f: [f.set(x, y, T("graphite", 1) if x % 9 == 8 else ("litglass", 2 if (x + y) % 23 < 3 else 1, 1)) for y in range(f.h) for x in range(f.w)])))   # rooflight
    b.box((68, 84, 46), (88, 90, 66), ahu, up=ahu + rect(1, 1, 18, 18, "graphite", 0))                         # fan-filter unit
    # yard: liquid-nitrogen vessel, vaporiser, gas bottles, all piped to the wall
    drum(b, (12, 6, 16), 9, 48, flat("white", 1), cap=flat("white", 0) + rect(None, None, 6, 6, "stainless", 0))
    b.cyl((12, 2, 16), 10, 4, flat("graphite"), cap=flat("graphite"))
    b.box((9, 54, 13), (15, 57, 19), stainless(-1), only=ALL5)
    pipe(b, [(12, 12, 25), (12, 12, 32)], 1, "stainless")
    pipe(b, [(21, 16, 18), (34, 16, 18), (34, 16, 32)], 1, "stainless")
    b.box((40, 2, 10), (56, 22, 24), galv(0), north=galv(0) + louvre(1, 2, 14, 16, "galv"), up=grating("galv", 0))    # chiller
    bottle = Paint(lambda f: f.rect(0, 0, f.w, f.h, T("steel", 0))) + on(lambda f: (f.rect(0, 0, f.w, 3, T("graphite", 1)), f.rect(0, 9, f.w, 1, T("safety", 1))))
    for z in (50, 56, 62, 68):
        b.box((92, 8, z), (95, 34, z + 4), bottle, up=flat("graphite", 2), only=ALL5)                         # gas bottles on their rack
    b.box((92, 5, 48), (95, 8, 74), flat("graphite"), only=ALL5)
    b.box((92, 37, 50), (93, 38, 72), stainless(0), only=ALL5)
    rotor = m.part("rotor", anim=anim("spin", (78, 0, 56), (0, 1, 0), "work", scale=200))
    rotor.box((70, 90, 48), (86, 91, 64), fan("galv", 0), only=("up",))
    return m


def models():
    return [lab()]
