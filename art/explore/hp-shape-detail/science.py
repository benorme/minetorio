"""Lab: a prefabricated analyser house. Dominant mass: the clean white cabin
with its long window; a lit glass drum stands on the roof."""
from kit import Model, anim
from kit.paint import Paint, emit, hash_, rect
from fit import (ALL5, EW, NS, climb, deckplate, drum, handwheel, jbox, motor, rail, tray, valve)
from painters import (T, at, beam, boltrow, brushed, concrete, conduit, disc, door, fan, flat, gauge, glass, grating, lamp, louvre, px, rows,
                      sign, weld, words)


def interior(f):
    """The lit room behind the glass: ceiling light, back wall, benches with
    instruments, and one person-high cabinet."""
    W, H = f.w, f.h
    for y in range(H):
        for x in range(W):
            t = ("litglass", 1, 1)
            if y < 2:
                t = ("led", 0, 1) if (x // 9) % 2 else ("litglass", 2, 1)
            elif y > H - 6:
                t = ("glass", 2)
            elif y == H - 6:
                t = ("litglass", 2, 1)
            f.set(x, y, t)
    for x, w, h, k in ((3, 6, 7, 0), (12, 4, 4, 1), (18, 9, 9, 0), (31, 4, 5, 1), (38, 7, 7, 0), (48, 5, 5, 1)):
        if x + w < W:
            f.rect(x, H - 6 - h, w, h, T("glass", 0 if k else 1))
            if h > 5:
                f.rect(x + 1, H - 5 - h, w - 2, 3, ("screen", 0, 1))
                for i in range(1, w - 2):
                    f.set(x + 1 + i, H - 5 - h + (hash_(x, i) % 3), ("screen", 1, 1))
    for x in range(14, W, 15):                                          # mullions
        f.rect(x, 0, 1, H, T("stainless", 0))
    for y in range(H):                                                  # one soft reflection
        for x in range(W):
            if 6 <= (x + y) % 46 < 10 and f.get(x, y)[0] == "litglass":
                f.set(x, y, ("litglass", 2, 1))


def seams(*xs):
    return flat("white") + Paint(lambda f: [(f.step(x, y, -2), f.step(x + 1, y, 1)) for x in xs for y in range(f.h)])


def lab():
    m = Model("lab", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    white, ss = flat("white"), brushed(0)
    b.box((3, 0, 16), (94, 2, 95), concrete(0), up=concrete(1))
    for x in (8, 78):                                                                                    # jacks under a skid frame
        for z in (24, 74):
            b.box((x, 2, z), (x + 6, 6, z + 6), flat("steel", -1))
    b.box((4, 6, 20), (90, 10, 84), beam("charcoal", 1))
    # cabin: solid walls built round a window set back three texels
    b.box((5, 10, 21), (89, 53, 80), white, east=seams(20, 40) + at(4, 9, 34, 20, Paint(interior)) + Paint(lambda f: [f.rect(3, 8, 36, 1, T("stainless", 1)), f.rect(3, 29, 36, 1, T("stainless", -1)), f.rect(38, 8, 1, 22, T("stainless", 0)), f.rect(3, 8, 1, 22, T("stainless", 0))]),
          north=seams(28, 56) + louvre(6, 8, 14, 20) + door(62, 12, 14, 30, sign="safety"), west=seams(20, 40) + louvre(24, 10, 12, 8),
          south=white + at(5, 9, 54, 20, Paint(interior)))
    b.box((5, 10, 80), (62, 24, 83), white, south=seams(28) + words("LAB", 4, 5, "charcoal", 0) + px(18, 7, "charcoal", 0, 8, 1), up=brushed(1, True))
    b.box((5, 45, 80), (62, 53, 83), white, south=seams(28), down=flat("white", -2))
    b.box((5, 24, 80), (10, 45, 83), white, east=brushed(1)), b.box((60, 24, 80), (89, 53, 83), white, west=brushed(1), south=white)
    b.box((62, 10, 80), (89, 24, 83), white)
    # door, canopy, landing, steps, rails
    leaf = flat("white", -1) + Paint(lambda f: (f.rect(0, 0, f.w, 1, T("white", -3)), f.rect(0, 0, 1, f.h, T("white", -3)), f.rect(f.w - 1, 0, 1, f.h, T("white", -3)), f.rect(3, 4, 8, 12, T("glass", 1)), f.rect(3, 4, 8, 1, T("glass", 3)), f.rect(f.w - 4, 17, 2, 4, T("steel", 2)), f.rect(2, f.h - 4, f.w - 4, 3, T("stainless", 0))))
    b.box((67, 10, 82), (81, 42, 84), leaf, only=("south",))
    b.box((64, 44, 83), (84, 46, 91), ss, down=flat("stainless", -1) + emit(rect(4, 3, 12, 2, "led", 0)))
    jbox(b, (84, 24, 83), (87, 30, 85), "stainless", 0, lampm="go")
    deckplate(b, (62, 8, 84), (88, 10, 94), "galv", "stainless")
    for i in range(3):
        b.box((53 + 3 * i, 2 + 2 * i, 85), (56 + 3 * i, 4 + 2 * i, 94), flat("stainless", -1), up=grating("galv"))
    rail(b, (62, 93), (88, 93), 10, "stainless", 13, None, d=1), rail(b, (87, 84), (87, 93), 10, "stainless", 9, None, d=1)
    # roof: parapet, glazed drum, air plant, fans, two fume stacks
    b.box((4, 53, 20), (90, 55, 84), flat("white", 1), side=brushed(1, True), up=flat("white", -1) + px(1, 1, "white", 1, 84, 1) + px(1, -2, "white", 1, 84, 1) + px(42, 1, "white", -2, 1, 62))
    lit = emit(rect(0, 0, 99, 99, "litglass", 1) + rect(0, 0, 99, 1, "litglass", 2)) + px(0, 0, "stainless", 1, 1, 99) + px(0, -4, "litglass", -1, 99, 1)
    drum(b, (27, 55, 62), 17, 3, brushed(1), cap=disc("white", 0, rim=2))
    drum(b, (27, 58, 62), 15, 9, lit)
    drum(b, (27, 67, 62), 17, 2, flat("white", 1), cap=disc("white", 1, rim=1), cap2=disc("white", -1))
    ring = disc("litglass", 0) + emit(Paint(lambda f: [f.set(x, y, ("litglass", 2 if (x + y) % 9 == 0 else 1, 1)) for y in range(f.h) for x in range(f.w) if 16 < (x - 9.5) ** 2 + (y - 9.5) ** 2 < 90 and x not in (9, 10) and y not in (9, 10)])) + px(9, 0, "white", 1, 2, 99) + px(0, 9, "white", 1, 99, 2)
    drum(b, (27, 69, 62), 10, 3, brushed(0), cap=ring)
    g = flat("galv", 1)
    b.box((9, 56, 25), (43, 70, 42), g, south=g + weld("v", 11) + weld("v", 23) + louvre(2, 3, 8, 8) + door(12, 2, 10, 11), east=g + louvre(3, 3, 11, 8), up=flat("galv", 2) + weld("v", 17) + px(20, 4, "ink", 1, 10, 9))      # air handler
    b.box((43, 59, 29), (64, 67, 38), g, up=flat("galv", 2) + weld("v", 7) + weld("v", 14))                 # supply duct
    b.box((58, 55, 48), (84, 60, 74), g, up=flat("galv", 1) + px(2, 2, "ink", 1, 22, 22), side=g + louvre(3, 1, 20, 3))                 # extract fan
    r = m.part("rotor", anim=anim("spin", (71, 0, 61), (0, 1, 0), "work", scale=200))
    r.box((61, 60, 51), (81, 61, 71), fan("galv", 1), only=("up",))
    for x, z, top in ((70, 33, 94), (81, 33, 80)):
        drum(b, (x, 55, z), 4, top - 55, brushed(1) + px(0, 2, "stainless", -1, 9, 1) + px(0, 14, "stainless", -1, 9, 1), n=8, cap=disc("ink", 0), core=False)
        b.box((x - 5, 55, z - 5), (x + 5, 58, z + 5), brushed(0))
    b.box((74, 70, 32), (77, 71, 34), ss)
    for q in (((5, 21), (89, 21)), ((5, 22), (5, 83)), ((88, 34), (88, 83))):
        rail(b, *q, 55, "stainless", 20, None, d=1, h=15)
    climb(b, 90, 23, 2, 55, "east", "stainless")
    tray(b, (45, 55, 44), (58, 57, 48), "x")
    # east: gas bottles in a rack with regulators and a manifold
    b.box((89, 2, 38), (95, 4, 74), flat("charcoal", -1))
    for i, z in enumerate((42, 50, 58, 66)):
        drum(b, (92, 4, z), 3, 22, flat(("charcoal", "steel", "green", "charcoal")[i], 1) + px(0, 0, "stencil", 1, 9, 3), n=8, cap=disc("steel", 0), core=False)
        b.box((91, 26, z - 1), (93, 29, z + 1), flat("steel", 1))
    b.box((90, 29, 40), (91, 30, 72), ss, only=ALL5 + ("down",)), b.box((90, 16, 38), (91, 17, 74), flat("steel", 0), only=("up", "east", "down"))
    return m


def models():
    return [lab()]
