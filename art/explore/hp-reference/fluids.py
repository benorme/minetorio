"""Fluids: clad process pipe with flanged joints on concrete sleepers, and a
welded vertical tank with a stair winding up its shell."""
from rig import *
from chemical import bolt_ring, nozzle


def lagging():
    return flat("alu") + Paint(lambda f: [(f.step(x, f.h // 2, -2), f.step(x, f.h // 2 + 1, 1)) for x in range(f.w)] and None)


def pipes():
    m = Plant("pipe", (1, 1), "middle", "pipe")
    C, R, F = 12, 6, 8

    def joint(p, side):
        """The half of a flange pair that belongs to this tile."""
        ax = "z" if side in ("north", "south") else "x"
        c = {"north": [16, C, 0], "south": [16, C, 30], "west": [0, C, 16], "east": [30, C, 16]}[side]
        drum(p, c, F, 2, flat("steel", 0), ax, n=8)
        a = "xyz".index(ax)
        lo, hi = [v - F for v in c], [v + F for v in c]
        lo[a], hi[a] = c[a], c[a] + 2
        p.box(lo, hi, round_cut(flat("steel", 0) + bolt_ring(F), 0, 8), only=({"north": "south", "south": "north", "west": "east", "east": "west"}[side],), solid=False)

    def arm(p, side):
        joint(p, side)
        ax = "z" if side in ("north", "south") else "x"
        c = {"north": (16, C, 2), "south": (16, C, 16), "west": (2, C, 16), "east": (16, C, 16)}[side]
        drum(p, c, R, 14, lagging(), ax, n=8, arc=(0, 1, 2, 3, 5, 6, 7))

    def shape(m, code):
        p = m.part("body")
        if code in (5, 10):
            for s in (("north", "south") if code == 5 else ("west", "east")):
                joint(p, s)
            ax = "z" if code == 5 else "x"
            drum(p, (16, C, 2) if code == 5 else (2, C, 16), R, 28, lagging(), ax, n=8, arc=(0, 1, 2, 3, 5, 6, 7))
        else:
            for s, bit in (("north", 1), ("east", 2), ("south", 4), ("west", 8)):
                if code & bit:
                    arm(p, s)
            drum(p, (16, 5 if bin(code).count("1") < 3 else 3, 16), 7, 14 if bin(code).count("1") < 3 else 16, flat("alu"), n=8)
            p.box((9, 18, 9), (23, 19, 23), round_cut(flat("alu", 1) + seam_h(None, d=-1), 0, 8), only=("up",), solid=False)
        wide = (10, 22, 6, 26) if code in (5, 1, 4) else (6, 26, 10, 22) if code in (10, 2, 8) else (8, 24, 8, 24)
        z0, z1, x0, x1 = wide[0], wide[1], wide[2], wide[3]
        p.box((x0, 0, z0), (x1, 3, z1), concrete(0))
        if code not in (7, 11, 13, 14, 15):
            p.box((x0 + 3, 3, z0 + 2), (x1 - 3, 7, z1 - 2), flat("charcoal", 0), only=("north", "south", "east", "west"))
    m.by_shape(range(16), shape)
    return m


def tank():
    m = Plant("storage-tank", (3, 3), "middle", pose={"work": .3})
    b = m.part("body")
    slab(b, 1, 1, 95, 95, 3)
    R, H = 38, 62
    disc(b, (48, 3, 48), 42, 3, concrete(1), n=24, under=False)

    def shell(f):
        """Plate courses, each in the shade of the one above; a tarred foot; runs from the rim."""
        for y in range(f.h):
            yy = f.h - 1 - y
            k = yy % 15
            for x in range(f.w):
                f.set(x, y, T("alu", 0) if yy >= 8 else T("charcoal", 0))
                if yy >= 8:
                    f.step(x, y, -2 if k == 14 else 1 if k == 13 else 0)
        for x in range(0, f.w, 1):
            if hash_(x, 41) % 7 == 0:
                for y in range(2, 8 + hash_(x, 4) % 18):
                    f.step(x, y, -1)
    base = Paint(shell)
    weld = base + Paint(lambda f: [f.step(1, y, -1) for y in range(f.h) if (y // 15) % 2] and None)
    drum(b, (48, 6, 48), R, H, base, n=24, on={k: weld for k in range(0, 24, 4)} | {17: base, 16: base + text("T1", None, 12, "ink", 0) + bars(2, "ink", x=None, y=20, w=2, h=8)})
    disc(b, (48, 64, 48), R + 1, 3, flat("alu", 1), side=flat("steel", -1), n=24, under=False)       # wind girder
    cone(b, (48, 67, 48), R, 8, 6, flat("alu", 0), 24, flat("alu", 1))
    drum(b, (48, 72, 48), 5, 7, flat("steel", -1), n=8, cap=flat("steel", 0)), disc(b, (48, 79, 48), 8, 2, flat("alu", 1), n=8)          # vent cowl
    # the stair: treads winding from the south foot round the east side
    n = 19
    for i in range(n):
        a = 16 - 7.2 * i
        y = 8 + 3 * i
        b.box((48 + R, y, 45), (48 + R + 8, y + 1, 51), grate("steel", -1), side=flat("charcoal", 1), only=("up", "down", "east", "north", "south"), solid=False, rot=("y", -a, (48, y, 48)))
        if i % 2 == 0:
            b.box((48 + R + 7, y, 45), (48 + R + 8, y + 21, 57 if i < n - 1 else 51), Paint(lambda f: [f.set(x, yy, T("safety", -1) if x == 0 else None) for yy in range(f.h) for x in range(f.w)]), only=("east", "west"), solid=False, rot=("y", -a, (48, y, 48)))
    for i in range(n - 1):                                                          # handrail, one bar per tread
        a, y = 16 - 7.2 * (i + .5), 8 + 3 * i
        with b.rotated("y", -a, (48, y, 48)):
            b.box((48 + R + 7, y + 18, 45), (48 + R + 8, y + 21, 51), Paint(lambda f: [f.set(x, yy, T("safety", 0) if yy == 2 - round(x * 2 / 5) else None) for yy in range(f.h) for x in range(f.w)]), only=("east",), solid=False)
    # roof edge rail
    for k in range(24):
        if k not in (8, 9):
            with b.rotated("y", 15 * k, (48, 67, 48)):
                b.box((48 + R - 2, 67, 43), (48 + R - 1, 84, 53), Paint(lambda f: [f.set(x, y, T("safety", -1 + (y == 0)) if y in (0, 8) or x == 4 else None) for y in range(f.h) for x in range(f.w)]), only=("east", "west"), solid=False)
    # gauge board with its float marker, manhole
    b.box((44, 8, 87), (52, 64, 88), flat("stencil", 0), south=flat("stencil", 1) + Paint(lambda f: [f.rect(0, y, 5 if (y // 5) % 2 else 3, 1, T("ink")) for y in range(3, f.h, 5)] and None))
    m.part("float", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=44, wave="tri")).box((42, 11, 88), (54, 14, 90), flat("orange", 1))
    disc(b, (30, 17, 79), 6, 6, flat("steel", -1) + bolt_ring(6), "z", n=12)
    for x, z, s in ((16, 1, "n"), (80, 95, "s"), (95, 80, "e"), (1, 16, "w")):
        nozzle(b, x, z, s)
    b.box((11, 7, 14), (21, 17, 26), galv()), b.box((75, 7, 70), (85, 17, 85), galv())
    handwheel(b, (16, 21, 18), "y", 4), handwheel(b, (80, 21, 78), "y", 4)
    b.box((15, 17, 17), (17, 21, 19), flat("steel", 0)), b.box((79, 17, 77), (81, 21, 79), flat("steel", 0))
    return m


def models():
    return [pipes(), tank()]
