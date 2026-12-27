"""Lab: a new research building, craned in as three modules. White composite
panels, a glass front with a real room behind it, air plant and stainless fume
stacks on the roof. Nothing on it is worn."""
from kit import anim
from kit.paint import Paint, hash_
from painters import (T, brushed, disc, flat, gauge, grating, lamp, louvre, panel, pane, px, rotor, seam, stiff, text, tone, warning)
from parts import dome, drum, machine, pipe, rail


def L(t):
    return ("room", t, 1)


def backwall():
    """The far side of the lab, lit: cupboards, a glazed partition, fume hood, shelves of glass."""
    def fn(f):
        W, H = f.w, f.h
        for y in range(H):
            for x in range(W):
                t = 4 if y < 1 else 3 if y < H * .55 else 2
                if x % 20 == 19:
                    t -= 1
                f.set(x, y, L(t))
        f.rect(3, 6, 15, 26, L(1)), f.rect(4, 7, 13, 11, ("screen", 0, 1)), f.rect(4, 7, 13, 1, L(4)), f.rect(6, 13, 3, 5, L(4)), f.rect(11, 11, 2, 7, L(3))     # fume hood
        f.rect(23, 9, 15, 1, L(1)), f.rect(23, 16, 15, 1, L(1))
        for x in range(24, 37, 2):
            f.rect(x, 9 - 1 - hash_(x, 1) % 3, 1, 1 + hash_(x, 1) % 3, [("screen", 1, 1), L(1), L(4), ("screen", 0, 1)][hash_(x, 4) % 4])
            f.rect(x, 16 - 1 - hash_(x, 2) % 4, 1, 1 + hash_(x, 2) % 4, [("screen", 1, 1), L(1), L(0), ("screen", 0, 1)][hash_(x, 5) % 4])
        f.rect(42, 5, 14, 35, L(2)), f.rect(43, 6, 12, 30, L(1)), f.rect(44, 9, 4, 2, ("go", 0, 1)), f.rect(44, 13, 10, 7, ("screen", 0, 1)), f.rect(45, 14, 4, 2, ("screen", 2, 1)), f.rect(45, 17, 7, 1, ("screen", 1, 1))   # analyser rack
        for y in range(23, 34, 3):
            f.rect(44, y, 10, 1, L(0))
    return Paint(fn)


def glazing(xs, sill=1, head=1):
    """Slim frames and clear panes (glass.json makes them see-through in the sheets)."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = y < head or y >= f.h - sill or x in xs or x in (0, f.w - 1)
                g = (x + y) % 37 in (9, 10) and 4 < y < f.h - 14 and hash_(x // 3, 3) % 3
                f.set(x, y, T("charcoal", -.3 if y else .5) if e else T("window", 1 if (x + y) % 41 < 7 else 0))
    return Paint(fn)


def lab():
    m = machine("lab", pose={"work": .3})
    b = m.part("body")
    white, st = flat("white", 1), brushed("stainless", 0)
    b.box((0, 0, 0), (96, 2, 96), flat("concrete", 1), up=flat("concrete", 1) + seam(xs=(32, 64), ys=(32, 64), d=-.8))
    b.box((6, 2, 8), (88, 7, 80), flat("charcoal", -1))                                                   # shadow gap: the building floats
    # three walls; the front is open to the room behind the glass
    side = white + seam(xs=(24, 50), d=-1.4) + tone(0, 50, 99, 1, -1)
    b.box((3, 7, 5), (92, 62, 58), white, north=white + seam(xs=(30, 60), d=-1.4) + louvre(8, 30, 16, 14) + panel(66, 16, 15, 34, 0, "r"), west=side, east=side + text("LAB", 6, 6, "charcoal", .6) + px(6, 13, "blue", 0, 11, 1))
    b.box((3, 7, 58), (6, 62, 84), white, west=white + seam(xs=(12,), d=-1.4))
    b.box((86, 7, 58), (92, 62, 84), white, east=white)
    b.box((6, 7, 58), (86, 12, 84), white, up=flat("room"), south=white + seam(xs=(26, 53), d=-1.2))
    b.box((6, 54, 58), (86, 62, 84), white, south=white + seam(xs=(26, 53), d=-1.2), down=flat("room", 1))
    b.box((6, 12, 57), (62, 54, 58), None, south=backwall(), only=("south",))
    b.box((62, 12, 57), (86, 54, 58), None, south=Paint(lambda f: [f.set(x, y, L(3 if y < 24 else 2)) for y in range(f.h) for x in range(f.w)] and None) + px(7, 8, "ink", 1, 10, 34), only=("south",))
    b.box((6, 12, 58), (7, 54, 84), None, east=Paint(lambda f: f.rect(0, 0, f.w, f.h, L(2))), only=("east",))
    b.box((85, 12, 58), (86, 54, 84), None, west=Paint(lambda f: f.rect(0, 0, f.w, f.h, L(2))), only=("west",))
    b.box((6, 12, 58), (86, 13, 82), None, south=flat("charcoal"), up=Paint(lambda f: [f.set(x, y, L(1 + (x // 13 + y // 13) % 2 * 0)) for y in range(f.h) for x in range(f.w)] and None), only=("up", "south"))
    for z in (64, 75):
        b.box((10, 53, z), (82, 54, z + 2), flat("led", 1), glow=True)
    # benches with instruments, seen through the glass
    for x0, x1, z in ((12, 36, 68), (42, 58, 68)):
        b.box((x0, 13, z), (x1, 26, z + 9), flat("room", 0), up=Paint(lambda f: f.rect(0, 0, f.w, f.h, L(4))), south=Paint(lambda f: [f.set(x, y, L(3 if y == 0 else 0 if x % 8 == 7 else 1)) for y in range(f.h) for x in range(f.w)] and None), only=("up", "south", "east", "west"), glow=True)
    b.box((15, 26, 70), (22, 34, 75), flat("white"), south=flat("white") + lamp(1, 1, "screen", 0, 4, 4) + lamp(2, 2, "screen", 2, 2, 1))
    b.box((27, 26, 71), (29, 35, 73), flat("charcoal")), b.box((26, 26, 70), (31, 27, 75), flat("charcoal", 1)), b.box((25, 33, 70), (29, 35, 73), flat("charcoal", 1))      # microscope
    b.box((45, 26, 69), (54, 37, 76), flat("white"), south=flat("white") + px(1, 2, "ink", 1, 7, 5) + lamp(2, 8, "go") + lamp(4, 8, "screen", 1, 3, 1))
    b.box((6, 12, 82), (62, 54, 83), glazing((18, 37)), only=("south",), solid=False).nochip = True
    b.box((62, 7, 82), (86, 54, 83), glazing((11, 12)) + Paint(lambda f: [f.set(x, y, T("stainless", 1)) for x in (9, 14) for y in range(18, 32)] and None), only=("south",), solid=False).nochip = True
    # portal: the white frame stands proud of the glass
    b.box((3, 7, 84), (7, 65, 88), white), b.box((88, 7, 80), (92, 65, 88), white), b.box((3, 61, 84), (92, 65, 88), white)
    b.box((58, 7, 84), (62, 61, 88), white)
    b.box((62, 2, 84), (88, 7, 92), flat("concrete", 1.6), up=grating("stainless", -1)), b.box((62, 2, 92), (88, 4, 95), flat("concrete", 1.6))
    b.box((60, 50, 88), (92, 52, 94), flat("charcoal", 1), up=flat("charcoal", 1.4), down=flat("led", 0))
    # east: ribbon window, services
    win = Paint(lambda f: [f.set(x, y, L(3 - (y > 7) - (x % 13 < 4 and y > 5)) if x % 13 and y and y < f.h - 1 else T("charcoal")) for y in range(f.h) for x in range(f.w)] and None)
    b.box((92, 34, 14), (93, 46, 54), win, only=("east", "up", "down"), east=win)
    b.box((92, 9, 62), (94, 30, 74), flat("stainless", -.6), east=brushed("stainless", -.3) + panel(1, 1, 10, 19, 0, "r") + px(3, 4, "safety", 1, 4, 3))
    # roof: membrane, parapet, lights, plant
    b.box((3, 62, 5), (92, 64, 84), white, up=flat("white") + seam(xs=(29, 58), d=-.8))
    for lo, hi in (((3, 64, 5), (92, 67, 7)), ((3, 64, 7), (5, 67, 88)), ((90, 64, 7), (92, 67, 88)), ((5, 64, 86), (90, 67, 88))):
        b.box(lo, hi, white, up=flat("white", 2))
    sky = Paint(lambda f: [f.set(x, y, T("stainless", 0) if x % 13 == 0 or y in (0, f.h - 1) or x == f.w - 1 else L(2 + ((x + y) % 19 < 6))) for y in range(f.h) for x in range(f.w)] and None)
    b.box((10, 64, 60), (50, 68, 78), flat("stainless", -.5), up=sky)
    ahu = white + seam(xs=(16, 32), d=-1.3)
    b.box((9, 66, 12), (57, 84, 34), white, south=ahu + louvre(3, 4, 10, 10) + panel(18, 2, 12, 14, 0, "r"), east=white + louvre(4, 4, 14, 10), up=white + seam(xs=(16, 32), d=-1.3) + px(3, 5, "ink", 1, 11, 11) + px(19, 5, "ink", 1, 11, 11))
    b.box((9, 64, 13), (57, 66, 33), flat("charcoal", -.6))
    b.box((57, 70, 18), (72, 80, 28), brushed("stainless", -.6, True)), b.box((22, 72, 34), (32, 80, 44), brushed("stainless", -.6)), b.box((22, 64, 44), (32, 80, 52), brushed("stainless", -.8))
    b.box((66, 64, 10), (88, 68, 40), flat("radome", -1))
    for z in (16, 25, 34):
        drum(b, (80, 68, z), 3, 34, brushed(), sides=8, gloss=1.2)
        drum(b, (80, 102, z), 4, 2, flat("stainless", .5), sides=8, cap=Paint(lambda f: [f.set(x, y, T("ink") if (x - 3.5) ** 2 + (y - 3.5) ** 2 < 7.5 else T("stainless", .8)) for y in range(f.h) for x in range(f.w)] and None))
    b.box((78, 86, 12), (79, 88, 38), flat("stainless", -1))
    b.box((62, 64, 54), (82, 74, 74), white, side=white + louvre(2, 3, 16, 5), up=white + px(3, 3, "ink", 0, 14, 14))
    fan = m.part("fan", anim=anim("spin", (72, 0, 64), (0, 1, 0), "work", scale=90))
    fan.box((65, 75, 57), (79, 76, 71), rotor("stainless", -.6, 4), only=("up",))
    return m


def models():
    return [lab()]
