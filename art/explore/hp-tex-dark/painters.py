"""hp-tex-dark: what every named surface of the shared shapes is made of.

SKINS[model][surface] is a function of the face, or a dict of them by
direction ("side", "cap" and "all" are fallbacks). The shapes in `shapes/` are
the shared base's, untouched; everything seen here is painted.
"""
import sys
from kit.model import DIRS, SIDES
from kit.paint import hash_
from surface import (T, anchor, bars, casting, chequer, concrete, conduit, cuts, dial, disc_face, fan, fill, finish, fins,   # noqa: F401
                     firebrick, fitted, glass, grating, hatch, hazard, ladder, lapped, light, louvres, nameplate, porcelain,
                     railing, rivet, rivets_h, rivets_v, rollers, run, shade, shade_rect, slab, slots, stonework, timber, turned,
                     uv, vn, welded, worn)


def do(fn, *a, **k):
    return lambda f: fn(f, *a, **k)


def seq(*fns):
    def go(f):
        for g in fns:
            g(f)
    return go


def flat(m, d=0):
    return do(fill, m, d)


IRON, PLATE = do(casting), do(welded, "black", 0, 30)
BLACK = flat("black")


def lamp_box(m, tone=0):
    return flat(m, tone)


def nut(f):
    fill(f, "steel", -1)
    f.rect(0, 0, f.w, 1, T("steel", 2)), f.rect(0, f.h - 1, f.w, 1, T("steel", -3))


def lug(f):
    fill(f, "black", 1)
    if f.dir != "up" and f.w >= 4 and f.h >= 4:
        f.rect(1, 1, 2, 2, T("soot", 0))
        for x in (1, 2):
            run(f, x, f.h - 1, "rust", 2)


def pipe(m, d=0):
    """A square run of pipe read as round: lit along the top or one side."""
    def fn(f):
        fill(f, m, d)
        tall = f.h > f.w
        n = f.w if tall else f.h
        for k in range(n):
            t = d + (1 if k == n // 3 else -1 if k == n - 1 else -1 if k == 0 and tall else 0)
            f.rect(*((k, 0, 1, f.h) if tall else (0, k, f.w, 1)), T(m, t))
        L = f.h if tall else f.w
        for k in range(18, L - 4, 24):                              # couplings
            f.rect(*((0, k, f.w, 3) if tall else (k, 0, 3, f.h)), T(m, d + 1))
            f.rect(*((0, k + 3, f.w, 1) if tall else (k + 3, 0, 1, f.h)), T(m, d - 2))
            if tall:
                run(f, f.w // 2, k + 4, "rust", 9)
    return fn


def chrome(f):
    """A ground ram rod: one hard glint."""
    for x in range(f.w):
        f.rect(x, 0, 1, f.h, T("steel", 3 if x == f.w // 3 else -1 if x == f.w - 1 else 1))


# ---- assembling machines -------------------------------------------------------------
def am1():
    def bed(f):
        casting(f, "iron", 0, 13)
        f.rect(0, 0, f.w, 2, T("iron", 1))
        if f.dir == "south":
            hatch(f, 2, 5, 11, 12, "iron", 1)
        elif f.dir in ("east", "west"):
            f.rect(8, 6, f.w - 16, 9, T("iron", -2)), f.rect(8, 14, f.w - 16, 1, T("iron", 2))
            nameplate(f, f.w // 2 - 4, 8, 8, 5)
        for x in range(9, f.w, 17):
            run(f, x, 2, "oil", 6 + hash_(x, 3) % 8)

    def flange(f):
        casting(f, "iron", 1 if f.dir == "up" else 0)
        if f.dir == "up":
            for x in range(3, f.w - 3, 8):
                for y in (1, f.h - 3):
                    f.rect(x, y, 2, 2, T("steel", -1)), f.set(x, y, T("steel", 1)), f.set(x + 1, y + 2, T("rust", 1))
            for y in range(9, f.h - 9, 8):
                for x in (1, f.w - 3):
                    f.rect(x, y, 2, 2, T("steel", -1)), f.set(x, y, T("steel", 1))

    def table(f):
        casting(f, "iron", 0, 10)
        f.rect(0, 0, f.w, 3, T("steel", -1)), f.rect(0, 3, f.w, 1, T("iron", -3))

    def upright(f):
        lapped(f, "blue", 0, 40, 40)
        if f.dir in ("east", "west"):
            f.rect(13, 6, 6, 20, T("blue", -1)), f.rect(13, 25, 6, 1, T("blue", 2)), f.rect(13, 6, 6, 1, T("blue", -3))   # cast pocket
        for x in range(1, f.w - 1, 4):
            f.set(x, f.h - 2, T("steel", 1))

    def crown(f):
        lapped(f, "blue", 0, 36, 40)
        if f.dir == "south":
            bars(f, 1, 6, 3, 4, 10)
            nameplate(f, 14, 5, 9, 5)
            light(f, 33, 11, 6, 3, "lamp")
            run(f, 34, 15, "soot", 1)
        elif f.dir == "north":
            hatch(f, 10, 4, 18, 9, "blue")
        elif f.dir == "east":
            shade_rect(f, 10, 2, 26, 14, -.8)

    def crown_top(f):
        lapped(f, "blue", 0, 24, 44)
        rivets_v(f, 2), rivets_v(f, f.w - 3)
        for x, y in ((3, 3), (63, 3), (3, 35), (63, 35)):
            f.rect(x, y, 6, 6, T("blue", -1)), f.rect(x, y, 6, 1, T("blue", 1))
        f.rect(27, 14, 18, 16, T("blue", -2)), f.rect(28, 14, 16, 15, T("black", 0)), f.rect(28, 14, 16, 1, T("black", 2))   # crank inspection cover
        for x in (29, 34, 39, 42):
            f.set(x, 16, T("steel", 1)), f.set(x, 27, T("steel", 1))
        bars(f, 1, 13, -5, 4, 10)

    def motor(f):
        fins(f, "black", 0, 3)
        f.rect(0, 0, f.w, 2, T("black", 1))
        if f.dir == "south":
            f.rect(4, 3, 6, 6, T("black", -1)), f.rect(5, 4, 4, 4, T("steel", -1)), f.set(6, 5, T("steel", 2))

    def ram(f):
        casting(f, "iron", 1)
        if f.dir in ("north", "south"):
            for x in (0, 1, f.w - 2, f.w - 1):
                f.rect(x, 0, 1, f.h, T("steel", 1 if x in (1, f.w - 2) else -1))
            f.rect(8, 3, f.w - 16, 6, T("iron", -1)), f.rect(8, 8, f.w - 16, 1, T("iron", 3))

    def belt(f):
        fill(f, "rubber", 0)
        for y in range(0, f.h, 9):
            f.step(hash_(y) % f.w, y, 1)

    def wheel(f):
        def fn(r, dx, dy, R):
            if r > R:
                return None
            if r > R - 5:
                return T("iron", 2 if r > R - 1.2 else -1 if r < R - 4 else 1 if dy < 0 else 0)
            if r < 5:
                return T("steel", 1) if r < 2 else T("iron", 1 if dx + dy < 0 else -1)
            for k in range(6):
                import math
                a = math.pi * k / 3 + .26
                off = dx * math.sin(a) - dy * math.cos(a)
                if dx * math.cos(a) + dy * math.sin(a) > 0 and abs(off) < 1.6:
                    return T("iron", 1 if off < 0 else -1)
            return None
        disc_face(f, fn)
    die = do(worn, "steel", 0)
    return {"foundation": do(slab, -1), "foot_flange": flange, "bed": bed, "table": {"up": do(slots, -1), "all": table},
            "bolster": {"up": do(slots, 0), "all": do(worn, "steel", -1)}, "die": die, "upright": upright, "crown": {"up": crown_top, "all": crown},
            "nut": nut, "crankshaft": flat("steel", 1), "motor": {"up": do(fins, "black", 0, 3), "all": motor}, "pulley": flat("steel", -1),
            "drive_belt": belt, "ram": ram, "upper_die": die, "connecting_rod": chrome, "flywheel": {"cap": wheel, "all": do(worn, "iron", 1)}}


def am2():
    def bed(f):
        welded(f, "black", 0, 38)
        f.rect(0, 0, f.w, 1, T("black", 2))
        if f.dir == "south":
            hatch(f, 2, 6, 11, 16, "black", 1)
            louvres(f, f.w - 12, 8, 8, 12, "black", 0)
            hazard(f, 14, 0, f.w - 28, 3)
        elif f.dir in ("east", "west"):
            hatch(f, 4, 5, 14, 16, "black", 0), hatch(f, 28, 5, 14, 16, "black", 0, "right")
        else:
            hazard(f, 14, 0, f.w - 28, 3)

    def table(f):
        welded(f, "black", 0, 24)
        for x in range(3, f.w - 1, 5):                              # roller ends in the side frame
            f.rect(x, 2, 2, 2, T("steel", 0)), f.set(x, 2, T("steel", 2)), f.set(x, 4, T("black", -2))
        f.rect(6, 9, f.w - 12, 9, T("black", -2)), f.rect(6, 17, f.w - 12, 1, T("black", 2))

    def upright(f):
        welded(f, "blue", 0, 40, 24)
        if f.dir in ("east", "west"):
            for x in (8, 22):                                       # stiffeners
                f.rect(x, 2, 2, f.h - 5, T("blue", 1)), f.rect(x + 2, 2, 1, f.h - 5, T("blue", -2))

    def crown(f):
        welded(f, "blue", 0, 42)
        f.rect(0, f.h - 3, f.w, 1, T("blue", -2)), f.rect(0, f.h - 2, f.w, 2, T("blue", 1))
        if f.dir == "south":
            bars(f, 2, 6, 5, 4, 11)
            louvres(f, 28, 5, 24, 9, "blue", 0)
            light(f, 34, 18, 16, 2, "lamp")
            hatch(f, 60, 5, 15, 13, "blue", 0, "right")
        elif f.dir == "north":
            louvres(f, 10, 5, 24, 12, "blue", 0), hatch(f, 46, 5, 20, 13, "blue")
        elif f.dir == "east":
            conduit(f, [(6, 4), (6, 21)]), hatch(f, 12, 6, 10, 12, "blue"), f.rect(34, 5, 13, 9, T("blue", -1)), nameplate(f, 36, 7)
        else:
            louvres(f, 14, 6, 24, 9, "blue", 0)

    def crown_top(f):
        welded(f, "blue", 0, 28, 0)
        f.rect(66, 34, 14, 12, T("blue", -1)), f.rect(66, 34, 14, 1, T("blue", 2)), f.rect(66, 46, 15, 1, T("blue", -3))
        for x in range(27, 58, 5):
            f.rect(x, 26 - 18, 2, 2, T("black", 0))
        bars(f, 2, 7, -4, 4, 11)
        conduit(f, [(62, 28), (62, 49)], "zinc", 0)

    def cylinder(f):
        fill(f, "black", 0)
        f.rect(0, 2, f.w, 2, T("steel", 0)), f.rect(0, 4, f.w, 1, T("black", -3)), f.rect(0, f.h - 4, f.w, 1, T("black", 2)), f.rect(0, f.h - 3, f.w, 1, T("black", -2))
        turned(f, 48, 12)
        for x in range(2, f.w, 6):
            run(f, x, 5, "oil", 5 + hash_(x) % 6)

    def cyl_cap(f):
        def fn(r, dx, dy, R):
            import math
            if r > R - 2:
                return T("black", 1)
            if 7 < r < 9.4 and (math.atan2(dy, dx) / math.pi * 6) % 1 < .42:
                return T("steel", 2 if dy < 0 else 0)
            if r < 5:
                return T("steel", 1 if dy < -1 else 0) if r > 2 else T("copper", 0)
            return T("black", 0 if r > 6 else -2)
        disc_face(f, fn)

    def tank(f):
        welded(f, "blue", -1 if f.dir != "up" else 0, 20)
        if f.dir == "south":
            f.rect(5, 2, 2, 6, T("steel", 1)), f.rect(5, 4, 2, 4, T("copper", 1))
        if f.dir == "up":
            f.rect(6, 6, 6, 6, T("steel", -1)), f.rect(6, 6, 6, 1, T("steel", 2)), f.rect(7, 12, 6, 1, T("blue", -3))
            f.rect(4, 22, 10, 9, T("black", 0)), f.rect(4, 22, 10, 1, T("black", 2)), f.rect(4, 31, 10, 1, T("black", -3))

    def motor(f):
        fins(f, "iron", 1, 4, f.dir != "up")
        if f.dir == "up":
            fins(f, "iron", 1, 4)
            f.rect(4, 8, 8, 9, T("black", 1)), f.rect(4, 17, 8, 1, T("black", -3)), nameplate(f, 5, 10, 6, 5)

    def coolant(f):
        welded(f, "black", 1, 0 or 30)
        if f.dir == "south":
            f.rect(3, 4, 3, 13, T("steel", 0)), f.rect(4, 5, 1, 11, T("glass", 0)), f.rect(4, 10, 1, 6, T("copper", 1))
            run(f, 9, 6, "rust", 12)
        elif f.dir == "up":
            f.rect(10, 9, 5, 5, T("steel", 0)), f.rect(10, 9, 5, 1, T("steel", 2))

    def desk(f):
        welded(f, "black", 1, 30)
        if f.h > 8 and f.dir == "south":
            hatch(f, 1, 4, 9, 11, "black", 1)

    def panel(f):
        fill(f, "gun", -1)
        if f.dir == "up":
            for x, m, t in ((2, "amber", 0), (6, "go", 0)):
                light(f, x, 2, 1, 1, m, t)
            f.rect(9, 2, 2, 2, T("rust", 4)), dial(f, 1, 6), dial(f, 7, 6)

    def ram(f):
        welded(f, "black", 1, 60)
        if f.dir in ("north", "south"):
            for x in (0, 1, f.w - 2, f.w - 1):
                f.rect(x, 0, 1, f.h, T("steel", 2 if x in (1, f.w - 2) else 0))
            f.rect(8, 4, f.w - 16, 6, T("black", -1)), f.rect(8, 10, f.w - 16, 1, T("black", 2))
    die = do(worn, "steel", 0)
    return {"skid": skid, "bed": bed, "roller_table": {"up": rollers, "all": table}, "bolster": {"up": do(slots, 0), "all": do(worn, "steel", -1)},
            "die": die, "upright": upright, "crown": {"up": crown_top, "all": crown}, "lug": lug, "main_cylinder": {"cap": cyl_cap, "all": cylinder},
            "oil_tank": tank, "pump_motor": motor, "oil_line": pipe("copper", -1), "coolant_tank": coolant, "desk": desk, "desk_panel": panel,
            "ladder": ladder, "railing": railing, "ram": ram, "upper_die": die}


def skid(f):
    """A rolled beam: flanges lit, web in shade."""
    fill(f, "black", 0)
    if f.dir != "up" and f.w > f.h:
        f.rect(0, 0, f.w, 1, T("black", 2)), f.rect(0, 1, f.w, 1, T("black", -2)), f.rect(0, f.h - 1, f.w, 1, T("black", 1))
        for x in range(12, f.w - 4, 24):
            f.rect(x, 1, 1, f.h - 2, T("black", 1)), f.rect(x + 1, 1, 1, f.h - 2, T("black", -3))


def am3():
    def plinth(f):
        fill(f, "graphite", 0)
        if f.dir == "up":
            chequer(f, "graphite", 0)
        else:
            f.rect(0, 0, f.w, 1, T("gun", 0)), f.rect(0, f.h - 2, f.w, 2, T("graphite", -3))

    def bed(f):
        fitted(f, "black", 0, 28)
        f.rect(0, 0, f.w, 3, T("gun", 1)), f.rect(0, 3, f.w, 1, T("black", -3))
        if f.dir == "south":
            louvres(f, 3, 9, 9, 12, "black", 0)
        elif f.dir in ("east", "west"):
            hatch(f, 5, 7, 18, 14, "black", 1), hatch(f, 30, 7, 18, 14, "black", 1, "right")

    def table(f):
        fitted(f, "gun", -1, 28)
        f.rect(0, 0, f.w, 2, T("gun", 1)), f.rect(0, 2, f.w, 1, T("gun", -3))
        f.rect(0, f.h - 4, f.w, 1, T("gun", -3))

    def upright(inner):
        def fn(f):
            fitted(f, "blue", 0, 40, 18)
            if f.dir == inner:
                fill(f, "black", -1), light(f, f.w // 2 - 1, 8, 2, 20, "led")
        return fn

    def crown(f):
        fitted(f, "blue", 0, 30)
        f.rect(0, 0, f.w, 2, T("gun", 1)), f.rect(0, 2, f.w, 1, T("blue", -3))
        f.rect(0, f.h - 4, f.w, 1, T("blue", -3)), f.rect(0, f.h - 3, f.w, 3, T("black", 0))
        if f.dir == "south":
            bars(f, 3, 5, 5, 4, 11)
            louvres(f, 62, 6, 20, 9, "blue", 0)
        elif f.dir in ("east", "north", "west"):
            louvres(f, 5, 6, 18, 9, "blue", 0)

    def cap(f):
        fill(f, "blue", 0)
        if f.dir == "south":
            light(f, 10, 1, 60, 1, "led")

    def cap_top(f):
        fitted(f, "blue", 0, 27, 26)
        f.rect(24, 13, 32, 1, T("blue", -2)), f.rect(24, 39, 32, 1, T("blue", 1))
        bars(f, 3, 3, -4, 4, 11)
        hatch(f, 57, 4, 18, 9, "blue")

    def post(face):
        def fn(f):
            fill(f, "gun", 0)
            if f.dir == face:
                fill(f, "safety", 1), light(f, 1, 5, 2, 2, "amber")
                for y in range(12, f.h - 3, 4):
                    f.rect(1, y, 2, 2, T("ink"))
        return fn

    def drive(f):
        fins(f, "graphite", 1, 4)
        f.rect(0, 0, f.w, 3, T("gun", 1)), f.rect(0, 3, f.w, 1, T("graphite", -3)), f.rect(0, f.h - 3, f.w, 3, T("gun", 0))
        c = 38 if f.box.lo[0] < 45 else 62
        if f.dir in ("north", "south"):
            turned(f, 34 if f.box.hi[0] <= 48 else 62, 10)
        else:
            turned(f, 48, 10)

    def drive_cap(f):
        def fn(r, dx, dy, R):
            if r > R - 2:
                return T("gun", 1)
            return T("graphite", 1 if int(r) % 2 else -2) if r > 3 else T("gun", 1)
        disc_face(f, fn)

    def station(f):
        fitted(f, "gun", -1, 30)
        if f.dir == "south":
            light(f, 2, 3, 6, 5, "screen", 0)
            for x in (2, 3, 5, 6):
                f.set(x, 4 + x % 3, ("screen", 1, 1))
            f.rect(2, 11, 6, 3, T("graphite", 0)), f.set(3, 12, T("safety", 2)), f.set(5, 12, T("rust", 4))
            hatch(f, 1, 16, 7, 6, "gun", -1)

    def ram(f):
        worn(f, "gun", 1, "y")
        f.rect(0, 2, f.w, 1, T("gun", -2))
    die = do(worn, "steel", 1)
    return {"plinth": plinth, "bed": {"up": do(worn, "gun", 0), "all": bed}, "roller_table": {"up": do(rollers, 0), "all": table}, "die": die,
            "upright_west": upright("east"), "upright_east": upright("west"), "crown": {"up": do(fitted, "gun", 0, 30), "all": crown},
            "crown_cap": {"up": cap_top, "all": cap}, "curtain_post_west": post("east"), "curtain_post_east": post("west"),
            "servo_drive": {"cap": drive_cap, "all": drive}, "status_post": flat("gun", 0), "status_lamp": flat("go"),
            "control_station": station, "ram": ram, "upper_die": die}


# ---- furnaces ------------------------------------------------------------------------
def slabtop(f):
    """Hearth top: large flags, scorched."""
    for y in range(f.h):
        for x in range(f.w):
            u, v = uv(f, x, y)
            f.set(x, y, T("stone", -3) if v % 14 == 0 or (u + (7 if v // 14 % 2 else 0)) % 15 == 0 else T("stone", (0, -1, 0)[hash_(u // 15, v // 14) % 3]))


def stone_furnace():
    def mouth(f):
        """The back of the mouth: fire bed low, brick above. Face starts at x 4, top y 28."""
        firebrick(f, -2)
        x0, y0 = 18, 4                                              # the opening: 20 wide, 16 tall
        for i in range(20):
            tip = 5 + hash_(i // 2, 4) % 6 + (abs(i - 9.5) > 6) * 4
            for j in range(16):
                if j >= tip:
                    q = (j - tip) / (16 - tip)
                    f.set(x0 + i, y0 + j, ("ember", 1, 1) if q < .18 else ("fire", 0, 1) if q < .5 else ("fire", 1, 1) if q < .8 or abs(i - 9.5) > 5 else ("fire", 2, 1))
                elif j >= tip - 3:
                    f.set(x0 + i, y0 + j, ("ember", 0, 1))
        for i in range(2, 19, 4):                                   # grate bars in front of the fire
            f.rect(x0 + i, y0 + 11, 1, 5, T("iron", -2))

    def casing(f):
        lapped(f, "oxide", 0, 60, 60, 3)
        for y in (6, f.h - 7):                                      # riveted strap bands
            f.rect(0, y - 2, f.w, 4, T("oxide", 1)), f.rect(0, y - 2, f.w, 1, T("oxide", 2)), f.rect(0, y + 2, f.w, 1, T("oxide", -3))
            for x in range(2, f.w - 1, 4):
                f.set(x, y, T("steel", 1)), f.set(x, y + 1, T("oxide", -2))
                if hash_(x, y, f.dir == "south") % 4 == 0:
                    run(f, x, y + 3, "rust", 8)
        if f.dir == "south":
            bars(f, 1, 4, 10, 4, 7)
        elif f.dir in ("west", "north"):
            hatch(f, 14, 9, 14, 7, "oxide", 0)

    def hood(f):
        lapped(f, "oxide", -1, 60, 60, 4, False)
        rivets_h(f, f.h - 3, 2, None, 4)

    def hood_top(f):
        lapped(f, "oxide", 0, 60, 60, 4)
        bars(f, 1, 3, -2, 4, 7)

    def stack(f):
        fill(f, "iron", 0)
        for y in (10, 19):
            f.rect(0, y, f.w, 2, T("iron", 2)), f.rect(0, y + 2, f.w, 1, T("iron", -3))
            for x in (2, 6, 10):
                f.set(x, y, T("steel", 1))
                run(f, x, y + 3, "rust", 7)

    def throat(f):
        fill(f, "soot", 0)
        for y in range(2, f.h - 2):
            for x in range(2, f.w - 2):
                r = ((x - f.w / 2 + .5) ** 2 + (y - f.h / 2 + .5) ** 2) ** .5 + hash_(x // 2, y, 6) % 10 / 6
                if r < 5.2:
                    f.set(x, y, ("ember", 0 if r > 3.6 else 1 if r > 2.2 else 2, 1))
        f.rect(0, 0, f.w, 1, T("iron", 1))

    def door(f):
        casting(f, "iron", 1)
        if f.dir == "south":
            f.rect(1, 1, f.w - 2, 1, T("iron", 3)), f.rect(1, f.h - 2, f.w - 2, 1, T("iron", -3))
            for y in (4, 11):
                f.rect(0, y, 8, 2, T("steel", -1)), f.set(2, y, T("steel", 2))
            f.rect(9, 6, 1, 5, T("steel", 2))
            for y in range(4, 13, 2):
                f.rect(4, y + 3 if y < 8 else y, 3, 1, T("iron", -2))
    return {"hearth_core": {"south": mouth, "up": slabtop, "all": do(stonework, 0)}, "hearth": {"up": slabtop, "all": do(stonework, 0)},
            "arch": do(firebrick, -1), "lip": {"up": do(worn, "iron", 1), "all": do(stonework, -1)}, "door": door, "casing": {"up": do(lapped, "oxide", 0, 60, 60, 4), "all": casing},
            "hood": {"up": hood_top, "all": hood}, "stack": {"up": throat, "all": stack}, "cap_ring": IRON,
            "chute": {"up": do(worn, "steel", 0), "all": do(worn, "iron", 1)}, "chute_side": IRON}


def electric_furnace():
    def pad(f):
        slab(f, -1)
        if f.dir == "up":
            hazard(f, 34, f.h - 6, 28, 5)
            shade_rect(f, 38, f.h - 14, 20, 14, -1)

    def platform(f):
        welded(f, "black", 0, 17)
        f.rect(0, 0, f.w, 1, T("black", 2))

    def shell(f):
        fill(f, "oxide", 0)
        for y in range(0, 8):                                       # water-cooled band: a bank of pipes
            f.rect(0, y, f.w, 1, T("black", (1, 0, -2, -3)[y % 4]))
        f.rect(0, 8, f.w, 1, T("oxide", -3)), f.rect(0, 9, f.w, 1, T("oxide", 2))
        rivets_h(f, 11, 1, None, 4)
        f.rect(0, 20, f.w, 1, T("oxide", 1)), f.rect(0, 21, f.w, 1, T("oxide", -2))     # lap of the lower course
        rivets_h(f, 18, 3, None, 4)
        for i in range(f.w):
            if hash_(i, f.box.lo[0], f.box.lo[2], 5) % 9 == 0:
                run(f, i, 22, "rust", 6)
        if f.dir in ("north", "south"):
            turned(f, 48, 32, glint=False)
        else:
            turned(f, 60, 32, glint=False)

    def roof(d):
        def fn(f):
            import math

            def g(r, dx, dy, R):
                a = (math.atan2(dy, dx) / math.pi * 8) % 1
                if r > R - 1.4:
                    return T("oxide", d + 1)
                if a < .07 * R / max(r, 8):
                    return T("oxide", d - 2)
                if abs(r - R + 4) < .5 and int((math.atan2(dy, dx) / math.pi + 1) * R * .75) % 4 == 0:
                    return T("oxide", d + 2)
                return T("oxide", d)
            disc_face(f, g)
        return fn

    def centre(f):
        def g(r, dx, dy, R):
            if r > 11:
                return T("brick", (0, 1, -1)[hash_(int(dx + 40) // 5, int(dy + 40) // 4) % 3]) if (int(dy + 40) % 4 and int(dx + 40) % 5) else T("brick", -3)
            if r > 9:
                return ("ember", 0, 1)
            k = vn(int(dx + 40), int(dy + 40), 4, 5) + hash_(int(dx + 40), int(dy + 40), 5) % 10 / 60      # slag crust, open only in cracks
            return T("soot", 3) if k > .78 else ("ember", 0, 1) if k > .55 else ("ember", 1, 1) if k > .4 else ("ember", 2, 1) if k > .24 else ("fire", 0, 1)
        disc_face(f, g)

    def gantry(f):
        welded(f, "oxide", 0, 40, 22)
        if f.dir in ("south", "north") and f.w < 12:
            f.rect(2, 0, 1, f.h, T("oxide", 1)), f.rect(5, 0, 1, f.h, T("oxide", -2))

    def beam(f):
        welded(f, "oxide", 0, 20)
        f.rect(0, 0, f.w, 1, T("oxide", 2)), f.rect(0, f.h - 1, f.w, 1, T("oxide", 1)), f.rect(0, 1, f.w, 1, T("oxide", -2))

    def vault(f):
        welded(f, "oxide", 0, 40)
        if f.dir == "south":
            bars(f, 3, 3, 3, 3, 9)
            louvres(f, 3, 17, 17, 12, "oxide", 0)
            f.rect(17, 4, 4, 5, T("safety", 1)), f.rect(18, 5, 1, 3, T("ink")), f.rect(19, 6, 1, 2, T("ink"))
            conduit(f, [(21, 32), (21, 39)])
        elif f.dir == "east":
            louvres(f, 2, 16, 11, 12, "oxide", 0), hatch(f, 2, 3, 11, 9, "oxide")
        elif f.dir == "north":
            hatch(f, 3, 5, 17, 32, "oxide")

    def vault_top(f):
        welded(f, "oxide", 0, 40)
        bars(f, 3, 3, -1, 3, 7)

    def spout(f):
        if f.dir == "up":
            fill(f, "brick", -2), f.rect(4, 0, 4, f.h, ("fire", 0, 1)), f.rect(5, 0, 2, f.h, ("fire", 1, 1))
        else:
            welded(f, "iron", 1, 30)
            if f.dir == "south":
                f.rect(3, 0, 6, 3, ("ember", 1, 1)), f.rect(4, 0, 4, 2, ("fire", 0, 1))

    def rod(f):
        for x in range(f.w):
            f.rect(x, 0, 1, f.h, T("graphite", (0, 2, 1, 0, 0, -1)[x % 6]))
        for y in (11, 22):
            f.rect(0, y, f.w, 1, T("graphite", -3))
        for x in range(f.w):                                        # white hot where it enters the roof, dulling fast and unevenly
            top = 5 + hash_(x, f.box.lo[0], f.dir == "south") % 4
            for k in range(4, 4 + top):
                q = (k - 4) / top
                f.set(x, f.h - 1 - k, ("fire", 1, 1) if q < .2 else ("fire", 0, 1) if q < .4 else ("ember", 2, 1) if q < .6 else ("ember", 1, 1) if q < .8 else ("ember", 0, 1))
        f.rect(0, f.h - 4, f.w, 4, ("fire", 1, 1))

    def arm(f):
        welded(f, "oxide", 0, 60)
        if f.dir == "up":
            f.rect(1, 0, 4, f.h, T("copper", 0)), f.rect(2, 0, 1, f.h, T("copper", 2)), f.rect(4, 0, 1, f.h, T("copper", -2))

    def clamp(f):
        fill(f, "black", 1)
        if f.dir == "up":
            f.rect(2, 2, f.w - 4, f.h - 4, T("copper", 0)), f.rect(3, 3, f.w - 6, f.h - 6, T("graphite", 1))
        else:
            f.rect(1, 2, 2, 2, T("steel", 1)), f.rect(f.w - 3, 2, 2, 2, T("steel", 1)), f.rect(0, f.h - 2, f.w, 1, T("black", -2))
    return {"foundation": pad, "platform": {"up": do(chequer, "black", -1), "all": platform}, "rocker": IRON, "shell": {"cap": do(fill, "oxide", -1), "all": shell},
            "roof_ring": {"cap": roof(0), "all": flat("oxide", 0)}, "roof_centre": {"cap": centre, "all": do(firebrick, -1)}, "gantry": gantry, "gantry_beam": beam,
            "transformer": {"up": vault_top, "all": vault}, "bushing": {"up": flat("copper", 1), "all": porcelain}, "cable": pipe("rubber", 1),
            "tap_spout": spout, "electrode": rod, "electrode_arm": arm, "clamp": clamp}


# ---- mining drill ------------------------------------------------------------------------
def drill():
    def house(f):
        welded(f, "yellow", 0, 24)
        f.rect(0, f.h - 4, f.w, 1, T("yellow", -2)), f.rect(0, f.h - 3, f.w, 3, T("black", 0))
        if f.dir == "east":
            louvres(f, 4, 7, 15, 12, "yellow", 0)
            hatch(f, 24, 5, 13, 25, "yellow", 0)
            bars(f, 2, 4, 21, 4, 9)
        elif f.dir == "west":
            louvres(f, 4, 6, 14, 15, "yellow", 0), louvres(f, 25, 6, 14, 15, "yellow", 0)
        elif f.dir == "north":
            hatch(f, 4, 6, 13, 24, "yellow"), dial(f, 24, 9), nameplate(f, 22, 18, 10, 6)

    def house_top(f):
        welded(f, "yellow", 0, 36, 22)
        bars(f, 2, 4, -4, 4, 10)
        f.rect(19, 5, 12, 12, T("black", 0)), f.rect(19, 5, 12, 1, T("black", 2)), f.rect(20, 17, 12, 1, T("yellow", -3))
        fr = [(20 + i, 7 + j) for j in range(0, 9, 2) for i in range(10)]
        for x, y in fr:
            f.set(x, y, T("black", -3))

    def cab(f):
        welded(f, "yellow", 0, 50)
        f.rect(0, f.h - 4, f.w, 4, T("black", 0))
        if f.dir == "south":
            louvres(f, 7, 5, 18, 8, "yellow", 0)
            for x in (2, 27):
                light(f, x + 1, 9, 2, 2, "lamp", 0)
        elif f.dir == "east":
            hatch(f, 2, 1, 10, 15, "yellow", 0)
        elif f.dir == "west":
            hatch(f, 4, 1, 10, 15, "yellow", 0)

    def glazed(f):
        fill(f, "yellow", -1)
        if f.dir in ("east", "west") and f.h >= 6:
            glass(f, 1, 1, f.w - 2, f.h - 1)

    def screen(f):
        fill(f, "yellow", -1)
        if f.dir == "south":
            glass(f, 2, 2, 11, f.h - 4), glass(f, 15, 2, 11, f.h - 4)
            f.rect(5, 12, 1, 5, T("ink"))

    def collar(f):
        worn(f, "iron", 1)
        if f.dir == "up":
            fill(f, "soot", 1)
            f.rect(0, 0, f.w, 2, T("steel", -1)), f.rect(0, f.h - 2, f.w, 2, T("steel", -1)), f.rect(0, 0, 2, f.h, T("steel", -1)), f.rect(f.w - 2, 0, 2, f.h, T("steel", -1))
        else:
            hazard(f, 0, 0, f.w, 4)

    def leg(f):
        fill(f, "yellow", 0)
        if f.w >= 6:
            f.rect(2, 0, f.w - 4, f.h, T("yellow", -1)), f.rect(1, 0, 1, f.h, T("yellow", 1)), f.rect(f.w - 2, 0, 1, f.h, T("yellow", -2))
        for y in range(16, f.h - 4, 32):                             # splice plates
            f.rect(0, y, f.w, 5, T("yellow", 0)), f.rect(0, y + 5, f.w, 1, T("yellow", -3))
            for x in range(1, f.w, 3):
                f.set(x, y + 1, T("steel", 1)), f.set(x, y + 3, T("steel", 0))
            run(f, f.w // 2, y + 6, "rust", 9)
        if f.dir in ("east", "west"):                               # rack the head climbs, greased
            for y in range(0, f.h, 3):
                f.rect(3, y, 2, 1, T("oil", 2))

    def crown(f):
        welded(f, "yellow", 0, 50)
        if f.dir == "south":
            light(f, 15, 6, 8, 2, "lamp", 0)
        elif f.dir == "up":
            f.rect(12, 2, 14, 12, T("black", -1)), f.rect(12, 2, 14, 1, T("black", 1))

    def stay(f):
        fill(f, "yellow", -1)
        if f.h > 30:
            f.rect(0, 0, 1, f.h, T("yellow", 0)), f.rect(f.w - 1, 0, 1, f.h, T("yellow", -3))

    def reel(f):
        for x in range(f.w):
            f.rect(x, 0, 1, f.h, T("rubber", (2, 0, -2)[x % 3]))

    def reel_end(f):
        disc_face(f, lambda r, dx, dy, R: T("yellow", -1) if r > R - 2 else T("steel", 0) if r < 2.5 else T("black", 0))

    def head(f):
        welded(f, "black", 1, 50)
        f.rect(0, 0, f.w, 5, T("yellow", 0)), f.rect(0, 5, f.w, 1, T("black", -3))
        if f.dir != "up" and f.h >= 14:
            for x in (3, f.w - 5):
                f.rect(x, 8, 2, 2, T("steel", 1))
            for x in range(2, f.w, 5):
                run(f, x, 9, "oil", 7)

    def auger(f):
        for y in range(f.h):
            for x in range(f.w):
                p = f.box.texel_pos(f.dir, x, y)
                a = p[0] if f.dir in ("north", "south") else p[2] + 7
                k = (y + (a if f.dir in ("south", "east") else -a)) % 12
                f.set(x, y, T("steel", 2) if k == 0 else T("steel", 1) if k < 3 else T("steel", -1) if k < 5 else T("iron", -1) if k < 9 else T("iron", 0))
        turned(f, 64 if f.dir in ("north", "south") else 28, 6, glint=False)

    def sheave(f):
        disc_face(f, lambda r, dx, dy, R: None if r > R else T("iron", 2) if r > R - 1.5 else T("steel", 1) if r < 2 else T("iron", 0))
    return {"skid": skid, "deck": {"up": do(chequer, "black", 0), "all": PLATE}, "house": {"up": house_top, "all": house}, "lug": lug,
            "cab": cab, "cab_glazed": {"up": flat("yellow", 0), "all": glazed}, "windscreen": screen, "collar": collar, "mast_leg": leg, "crown_block": crown,
            "backstay": stay, "spoil_lip": do(worn, "steel", 0, "y"), "spoil_side": IRON, "cable_reel": {"cap": reel_end, "all": reel},
            "reel_bracket": BLACK, "railing": railing, "sheave": {"cap": sheave, "all": do(worn, "steel", 0)}, "drill_head": head,
            "head_motor": do(fins, "black", 0, 3), "auger": {"cap": do(worn, "steel", 0), "all": auger}}


# ---- lab ------------------------------------------------------------------------------------
def lab():
    frame = ("gun", -1)

    def lit(f, x, y, w, h, seed=0):
        """A lit room behind glass: racks in silhouette, two or three instrument screens."""
        f.rect(x - 1, y - 1, w + 2, h + 2, T("gun", -3))
        for j in range(h):
            for i in range(w):
                f.set(x + i, y + j, ("litglass", 0 if j > 1 else 1, 1))
        for k, x0 in enumerate(range(2, w - 6, 9)):
            hh = 4 + hash_(k, seed) % 4
            f.rect(x + x0, y + h - hh, 6, hh, T("graphite", 0))     # bench or rack
            if hash_(k, seed, 2) % 3:
                for i in range(4):
                    for j in range(min(2, hh - 2)):
                        f.set(x + x0 + 1 + i, y + h - hh + 1 + j, ("screen", 1 if (i * 3 + j + k) % 4 == 0 else 0, 1))
        for i in range(0, w, 16):                                   # mullions
            f.rect(x + i, y, 1, h, T(*frame))
        for i in range(w):
            if i % 16 in (3, 4, 5) and i + 3 < w:
                f.set(x + i, y, ("litglass", 2, 1))

    def cabin(f):
        fitted(f, "white", 0, 21)
        if f.dir == "south":                                        # behind the wall: the ribbon window
            fill(f, "gun", -2), lit(f, 7, 13, 62, 12, 1)
        elif f.dir == "east":
            lit(f, 7, 14, 32, 12, 2)
            f.rect(0, f.h - 5, f.w, 5, T("gun", -2))
        elif f.dir == "west":
            louvres(f, 8, 8, 16, 12, "white", 0), hatch(f, 38, 8, 14, 27, "white"), f.rect(0, f.h - 5, f.w, 5, T("gun", -2))
        elif f.dir == "north":
            hatch(f, 8, 8, 14, 27, "white"), louvres(f, 50, 8, 22, 9, "white", 0), f.rect(0, f.h - 5, f.w, 5, T("gun", -2))

    def roof(f):
        fitted(f, "white", 0, 28, 31)
        f.rect(0, 0, f.w, 1, T("white", -2)), f.rect(0, f.h - 1, f.w, 1, T("white", -2)), f.rect(0, 0, 1, f.h, T("white", -2)), f.rect(f.w - 1, 0, 1, f.h, T("white", -2))

    def below(f):
        fitted(f, "white", 0, 21)
        f.rect(0, 0, f.w, 1, T("gun", 1)), f.rect(0, f.h - 5, f.w, 5, T("gun", -2)), f.rect(0, f.h - 6, f.w, 1, T("white", -2))

    def above(f):
        fitted(f, "white", 0, 21)
        f.rect(0, f.h - 1, f.w, 1, T("gun", -2))

    def door(f):
        fill(f, "white", 0)
        if f.dir == "south":
            f.rect(1, 0, 12, 14, T("gun", -2)), f.rect(2, 1, 10, 13, T("white", -1)), glass(f, 4, 3, 6, 5), f.rect(10, 9, 1, 3, T("steel", 3))

    def ahu(f):
        fitted(f, "zinc", 1, 16)
        if f.dir in ("south", "north"):
            louvres(f, 4, 4, 24, 7, "zinc", 0)
        elif f.dir == "up":
            f.rect(7, 5, 18, 14, T("zinc", -2)), grid(f, 8, 6, 16, 12)

    def grid(f, x, y, w, h):
        for j in range(h):
            for i in range(w):
                f.set(x + i, y + j, T("graphite", 2) if j % 3 == 0 else T("graphite", -2))

    def unit(f):
        fitted(f, "zinc", 0, 30)
        if f.dir == "up":
            disc_face(f, lambda r, dx, dy, R: T("zinc", 0) if r > R - 1.5 else T("graphite", -2))
            for x in (0, 1, 22, 23):
                f.rect(x, 0, 1, f.h, T("zinc", 1 if x in (0, 23) else 0))

    def sky(f):
        fill(f, "gun", 0)
        for y in range(1, f.h - 1):
            for x in range(1, f.w - 1):
                if x % 9 and y % 10:
                    f.set(x, y, ("litglass", 2 if (x + y * 2) % 37 == 6 else 1 if (x + y * 2) % 37 < 13 else 0, 1))

    def stack(f):
        for x in range(f.w):
            f.rect(x, 0, 1, f.h, T("gun", (-1, 1, 2, 0, 0, -2)[x % 6]))
        for y in range(9, f.h, 13):
            f.rect(0, y, f.w, 1, T("gun", -2))
        if f.dir == "up":
            fill(f, "gun", 0), f.rect(1, 1, f.w - 2, f.h - 2, T("soot", 0))

    def cylinder(f):
        for x in range(f.w):
            f.rect(x, 0, 1, f.h, T("black", (-1, 1, 2, 0, 0, -2)[x % 6]))
        k = f.box.lo[2] // 8 % 4
        m = (("green", 1), ("oxide", 1), ("green", 1), ("blue", 1))[k]
        f.rect(0, 2, f.w, 4, T(*m)), f.rect(0, 17, f.w, 1, T("steel", 1))

    def cyl_top(f):
        disc_face(f, lambda r, dx, dy, R: T("steel", 1) if r < 1.5 else T("black", 1))
    return {"jack_leg": do(casting, "iron", 1), "skid": skid, "cabin": {"up": roof, "all": cabin}, "wall_below": {"up": flat("gun", 0), "all": below},
            "wall_above": above, "wall_west": flat("white"), "wall_door": door, "door_canopy": flat("gun", 0), "door_lamp": flat("go"),
            "step_upper": {"up": grating, "all": flat("zinc", -1)}, "step_lower": {"up": grating, "all": flat("zinc", -2)}, "air_handler": ahu,
            "duct": do(fitted, "zinc", 1, 11), "fan_unit": unit, "rooflight": {"up": sky, "all": flat("gun", -1)}, "stack": stack,
            "stack_collar": flat("gun", 1), "stay": flat("gun", -1), "gas_cylinder": {"up": cyl_top, "all": cylinder}, "cylinder_rack": BLACK,
            "gas_line": flat("copper", 0), "rotor": do(fan, "zinc", 0)}


# ---- chemical plant ---------------------------------------------------------------------------
def flange_face(m="iron", hub="lead"):
    def fn(f):
        import math
        fill(f, m, 0)
        if f.w >= 12 and f.h >= 12:
            cx, cy = (f.w - 1) / 2, (f.h - 1) / 2
            for y in range(f.h):
                for x in range(f.w):
                    r, a = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx)
                    if r < 4.6:
                        f.set(x, y, T(hub, 0 if r > 3 else -3))
                    elif 5.6 < r < 7.4 and (a / math.pi * 4) % 1 < .36:
                        f.set(x, y, T("steel", 1))
                    elif abs(r - 5) < .5:
                        f.set(x, y, T(m, -2))
        else:
            n = max(f.w, f.h)
            for k in range(2, n - 1, 4):
                f.rect(*((k, 0, 1, f.h) if f.w >= f.h else (0, k, f.w, 1)), T("steel", 0))
    return fn


def lagged(m="lead", d=0, every=16, c=None, r=1, axis="y"):
    """Insulated pipe or column: sheet cladding with banding straps."""
    def fn(f):
        fill(f, m, d)
        for y in range(every - 1, f.h, every):
            f.rect(0, y - 1, f.w, 1, T(m, d + 1)), f.rect(0, y, f.w, 1, T(m, d - 3))
            for x in range(1, f.w, 7):
                if f.h > 30 and hash_(x, y, f.w) % 3 == 0:
                    run(f, x, y + 1, "rust", 10)
        if c:
            turned(f, c[0] if f.dir in ("north", "south") else c[1], r)
    return fn


def chemical():
    def deck(f):
        chequer(f, "green", -1)                                    # deck paint, trodden to bare plate beside the walkway and pumps
        for y in range(f.h):
            for x in range(f.w):
                if vn(x, y, 12, 31) + max(0, 1 - abs(x - 46) / 22) * .45 + hash_(x, y, 2) % 10 / 90 > .88:
                    f.set(x, y, T("black", 1 if (x % 6 in (0, 1) and y % 6 == 0) else 0))
        for y in range(f.h):
            for x in range(43, 51):
                f.set(x, y, T("zinc", 0) if y % 4 == 0 else T("zinc", -1) if x % 2 == 0 else T("soot", 0))
        for r in ((40, 4, 1, 86), (53, 4, 1, 86)):                  # painted walkway edge, worn through
            for y in range(r[3]):
                if hash_(y // 3, r[0]) % 4:
                    f.set(r[0], r[1] + y, T("safety", 1))
        for x, y in ((3, 3), (87, 3), (3, 87), (87, 87)):
            anchor(f, x, y)

    def vessel(c):
        def fn(f):
            fill(f, "green", 0)
            f.rect(0, 1, f.w, 1, T("green", 2)), f.rect(0, 2, f.w, 1, T("green", -2))
            for y in (14, 28):
                for x in range(f.w):
                    f.set(x, y, T("green", -1 - (x % 3 == 0)))
                run(f, f.w // 3, y + 1, "rust", 9)
            f.rect(0, f.h - 6, f.w, 1, T("green", 1)), f.rect(0, f.h - 5, f.w, 5, T("black", 0))      # skirt
            if f.dir == "south" and f.w > 12 and f.box.hi[2] > 84:
                nameplate(f, f.w // 2 - 6, 17, 12, 6)
            if f.dir == "east" and f.w > 12 and f.box.hi[0] > 84:
                cx = f.w // 2                                       # bolted manway
                for y in range(-6, 7):
                    for x in range(-6, 7):
                        r = (x * x + y * y) ** .5
                        if r < 6.4 and 0 <= cx + x < f.w:
                            f.set(cx + x, 20 + y, T("green", 1 if r < 4.4 else -2 if r < 5.2 else 0))
                for x, y in ((0, -6), (0, 6), (-6, 0), (6, 0), (4, 4), (-4, 4), (4, -4), (-4, -4)):
                    f.set(cx + x, 20 + y, T("steel", 1))
                run(f, cx, 27, "rust", 8)
            turned(f, 66, 20)
        return fn

    def reactor_cap(f):
        import math

        def g(r, dx, dy, R):
            if r > R - 1.5:
                return T("green", 2)
            if abs(r - 17) < .8 and (math.atan2(dy, dx) / math.pi * 10) % 1 < .4:
                return T("steel", 1)
            return T("green", 0)
        disc_face(f, g)

    def drum(f):
        fill(f, "green", 0)
        for x in (9, 26):
            f.rect(x, 0, 2, f.h, T("black", 1)), f.rect(x + 2, 0, 1, f.h, T("green", -2))
        for y in range(f.h):
            p = f.box.texel_pos(f.dir, 0, y)
            q = (p[1] + .5 - 18) / 8 if f.dir in ("north", "south") else 1
            for x in range(f.w):
                shade(f, x, y, 1.2 * q - .3 if f.dir in ("north", "south") else .4)

    def drum_cap(f):
        disc_face(f, lambda r, dx, dy, R: T("green", 1 if r > R - 1.5 else -1 if r > 4 else 0) if r > 2 else T("steel", 1))

    def motor(f):
        fins(f, "black", 1, 3, f.dir != "up")
        if f.dir == "up":
            disc_face(f, lambda r, dx, dy, R: T("black", 1 if r > 4 else -2 if r > 3 else 2))

    def cabinet(f):
        welded(f, "green", 0, 40)
        if f.dir == "south":
            hatch(f, 1, 9, 11, 11, "green"), light(f, 3, 3, 2, 2, "amber"), dial(f, 7, 2)
        elif f.dir == "east":
            louvres(f, 2, 5, 6, 9, "green", 0)

    def column_cap(f):
        disc_face(f, lambda r, dx, dy, R: T("lead", 1 if r > R - 1.5 else 0) if r > 4 else T("lead", -2))
    col = lagged("lead", 0, 16, (24, 24), 12)
    return {"skid": {"up": deck, "all": skid}, "column": {"cap": column_cap, "all": col}, "column_cap": flat("lead", 0), "obstruction_lamp": flat("red"),
            "platform": {"up": grating, "down": flat("zinc", -2), "all": flat("safety", 0)}, "railing": railing, "ladder": ladder,
            "platform_lamp": flat("lamp"), "reactor_leg": BLACK, "reactor": {"cap": reactor_cap, "all": vessel((66, 66))},
            "reactor_flange": {"cap": lambda f: disc_face(f, lambda r, dx, dy, R: T("iron", 1 if r > R - 1 else 0) if r > 6 else T("iron", -2)), "all": flange_face()},
            "gearbox": do(casting, "iron", 2), "agitator_motor": motor, "drum": {"cap": drum_cap, "all": drum}, "saddle": BLACK,
            "line": pipe("lead", 0), "downcomer": pipe("lead", 0), "cabinet": cabinet, "pump": do(fins, "iron", 1, 4, True),
            "port_stub": pipe("lead", 0), "port_flange": flange_face(), "coupling": flat("steel", 1)}


# ---- belts ----------------------------------------------------------------------------------------
def belt_texel(name, lat, s, width):
    """Black rubber: chevron cleats one tone up with a shade behind, the middle polished by what it carries."""
    late = name.startswith("express")
    pitch = 8 if late else 16
    k = (s + abs(lat - width / 2)) % pitch
    if 2 < lat < width - 2:
        if k < 1.5:
            return T("rubber", 2)
        if k < 2.6:
            return T("rubber", -2)
    if lat < 1.5 or lat > width - 1.5:
        return T("rubber", -2)
    return T("rubber", 0 if abs(lat - width / 2) > 5 or hash_(int(lat), int(s) // 8 % 4, 3) % 3 else 1)


def belts(late):
    m = "gun" if late else "iron"

    def rail(f):
        if late:
            fill(f, m, 0)
            if f.dir == "up":
                f.rect(0, 0, 1, f.h, T(m, 1)), f.rect(f.w - 1, 0, 1, f.h, T(m, -1))
                for k in range(3):
                    f.rect(1, 11 + 4 * k, 2, 2, T("stencil", 2))
            elif f.w > 8:
                f.rect(0, 0, f.w, 2, T(m, 1)), f.rect(0, 2, f.w, 1, T(m, -2)), f.rect(0, f.h - 2, f.w, 2, T(m, -3))
                for x in (4, 12, 20, 28):
                    f.rect(x - 1, 5, 2, 2, T("steel", 1)), f.set(x, 7, T(m, -2))
                f.rect(0, f.h - 4, 32, 1, T(m, -1))
            return
        fill(f, m, 0)
        if f.dir == "up":
            f.rect(1, 0, 2, f.h, T(m, 1))
            if f.h == 32:
                f.rect(1, 14, 2, 4, T("stencil", 1))
        elif f.w > 8:                                               # channel: lit flanges, shaded web, roller ends
            f.rect(0, 0, f.w, 1, T(m, 2)), f.rect(0, 1, f.w, 1, T(m, -2)), f.rect(0, f.h - 1, f.w, 1, T(m, 1))
            for x in (8, 24):
                if x < f.w:
                    f.rect(x - 1, 3, 3, 3, T("steel", -1)), f.set(x - 1, 3, T("steel", 2)), f.set(x, 6, T("oil", 1))
    return {"rail": rail, "rail_bend": rail, "foot": do(casting, "iron", -1), "underbelt": flat("rubber", -2)}


# ---- inserters -------------------------------------------------------------------------------------
def handler(fast):
    n = 2 if fast else 1
    o = "orange"

    def skin(d=0):
        def fn(f):
            fill(f, o, d)
            if not fast and f.h >= 6 and f.w >= 6:
                rivets_h(f, 1, 1, None, 3)
        return fn

    def foot(f):
        casting(f, "iron", 0)
        if f.dir == "up":
            for x, y in ((2, 2), (20, 2), (2, 20), (20, 20)):
                f.rect(x, y, 2, 2, T("steel", 0)), f.set(x, y, T("steel", 2)), f.set(x + 1, y + 2, T("rust", 2))

    def ring(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("steel", 0 if x % 3 else -3) if f.dir != "up" else T("oil", 1 + (hash_(x, y) % 19 == 0)))

    def drum(f):
        fill(f, o, 0)
        if f.dir == "up":
            f.rect(1, 1, f.w - 2, f.h - 2, T("black", 0))
        else:
            f.rect(0, 0, f.w, 1, T(o, 1)), f.rect(0, f.h - 2, f.w, 1, T(o, -2))
            for x in range(2, f.w, 5):
                f.set(x, 2, T("steel", 1))

    def pack(f):
        fill(f, "black", 1)
        if f.dir == "south":
            louvres(f, 2, 3, 9, 6, "black", 1), light(f, 13, 1, 2, 2, "go", 0)
        elif f.dir == "up":
            bars(f, 2, 2, 1, 3, 6)
        elif f.w >= 6:
            louvres(f, 2, 3, f.w - 3, 5, "black", 1)

    def deck(f):
        casting(f, "iron", 1)
        if f.dir != "up" and f.w > 8:
            fins(f, "iron", 1, 4, True)

    def weight(f):
        casting(f, "iron", 0)
        if f.dir == "up":
            bars(f, 1, 3, 1, 3, 4)
        elif f.dir == "south":
            f.rect(5, 2, 10, 4, T("iron", -2)), f.rect(5, 6, 10, 1, T("iron", 2))

    def cheek(f):
        fill(f, o, -1)
        if f.dir in ("east", "west"):
            f.rect(4, 2, 3, 3, T("steel", 0)), f.set(4, 2, T("steel", 3)), f.rect(3, 5, 4, 1, T(o, -3))
            run(f, 5, 5, "oil", 4)

    def boom(f):
        fill(f, o, 0)
        for k in range(n):
            if f.dir == "east":
                f.rect(f.w - 7 - 5 * k, 0, 3, f.h, ("stencil", 1))
            elif f.dir == "west":
                f.rect(4 + 5 * k, 0, 3, f.h, ("stencil", 1))
            elif f.dir == "up":
                f.rect(0, 4 + 5 * k, f.w, 3, ("stencil", 1))
        if f.dir in ("east", "west"):
            f.rect(0, f.h - 2, f.w, 1, T(o, -2)), f.rect(0, 0, f.w, 1, T(o, 1))
            if not fast:
                for x in range(1, f.w, 4):
                    f.step(x, 2, 2)

    def ram(split):
        def fn(f):
            for y in range(f.h):
                for x in range(f.w):
                    f.set(x, y, T("steel", 3 if x == 0 and f.w > 1 else 1) if y < split else T("black", 1 if x == 0 else 0))
            if split < f.h:
                f.rect(0, split, f.w, 1, T("black", 2))
        return fn

    def stick(f):
        fill(f, o, 0)
        if f.h > 8:
            f.rect(0, 2, f.w, 2, T("steel", 0))
            f.rect(0, f.h - 6 if fast else f.h - 2, f.w, 6, T("steel", 0))

    def head(f):
        casting(f, "iron", 1)
        if f.dir in ("east", "west"):
            f.rect(2, 1, 2, 2, T("steel", 2)), f.rect(8, 1, 2, 2, T("steel", 2))

    def jaw(f):
        worn(f, "steel", -1, "y")
        if f.dir in SIDES:
            f.rect(0, f.h - 2, f.w, 2, T("steel", 2)), f.rect(0, f.h - 3, f.w, 1, T("steel", -2))
    return {"foot": foot, "pedestal": do(casting, "iron", 1), "slew_ring": ring, "slew_drum": drum, "hydraulic_pack": pack, "deck": deck,
            "counterweight": weight, "king_post": skin(0), "cheek": cheek, "boom": boom, "stick_ram": {"up": ram(6), "all": flat("black", 1)},
            "stick": stick, "boom_ram": ram(8), "grab_head": head, "jaw": jaw}


# ---- power, storage, wall, fluids, beacon ------------------------------------------------------------
def pole():
    def post(f):
        timber(f, 0)
        for y in range(f.h - 14, f.h):
            f.rect(0, y, f.w, 1, T("timber", -2))                   # creosoted butt
        if f.dir == "south":
            f.rect(0, 54, 4, 3, T("zinc", 1)), f.rect(1, 60, 1, 6, ("stencil", 1))
        f.rect(0, 9, f.w, 1, T("zinc", 0))
    return {"footing": do(concrete, -1), "post": post, "crossarm": do(timber, 1), "brace": flat("zinc", -1),
            "insulator": {"up": flat("copper", 1), "all": porcelain}}


def substation():
    k = "kiosk"

    def tank(f):
        welded(f, k, 0, 18)
        f.rect(0, 3, f.w, 2, T(k, 1)), f.rect(0, 5, f.w, 1, T(k, -3))
        if f.dir == "south":
            nameplate(f, 2, 9, 9, 7), dial(f, 28, 8)
            f.rect(30, 16, 1, 12, T("steel", 0))
        for x in range(4, f.w, 11):
            run(f, x, 6, "oil", 10 + hash_(x) % 12)

    def lid(f):
        fill(f, k, 0)
        if f.dir == "up":
            for x in range(1, f.w, 5):
                f.set(x, 1, T("steel", 1)), f.set(x, f.h - 2, T("steel", 1))
            for y in range(4, f.h - 2, 5):
                f.set(1, y, T("steel", 1)), f.set(f.w - 2, y, T("steel", 1))

    def fin(f):
        fill(f, k, 0)
        if f.w > 4:
            for x in range(0, f.w, 4):
                f.rect(x, 0, 1, f.h, T(k, 1)), f.rect(x + 1, 0, 1, f.h, T(k, -2))

    def cab(f):
        welded(f, k, 1, 40)
        if f.dir == "south":
            hatch(f, 1, 2, 9, 12, k, 1), light(f, 9, 1, 1, 1, "go", 0, False)
            f.rect(3, 5, 4, 4, ("safety", 2)), f.rect(5, 5, 1, 2, ("ink", 0)), f.rect(4, 7, 1, 2, ("ink", 0))

    def cons(f):
        fill(f, k, 0)
        f.rect(6, 0, 1, f.h, T(k, -2)), f.rect(f.w - 7, 0, 1, f.h, T(k, -2))

    def pad(f):
        slab(f, -1)
        if f.dir == "up":
            shade_rect(f, 10, 12, 40, 36, -.8)
    return {"foundation": pad, "tank": tank, "lid": lid, "fin": fin, "fin_header": flat(k, 1), "conservator": {"cap": flat(k, 1), "all": cons},
            "conservator_leg": BLACK, "insulator": {"up": flat("copper", 1), "all": porcelain}, "takeoff_post": pipe("zinc", 0), "cabinet": cab}


def chest():
    def body(f):
        worn(f, "steel", 0, "y")
        for x in (3, 11, 19):                                       # pressed ribs
            f.rect(x, 1, 1, f.h, T("steel", 2)), f.rect(x + 1, 1, 1, f.h, T("steel", 0)), f.rect(x + 2, 1, 1, f.h, T("steel", -2))
        f.rect(0, f.h - 2, f.w, 2, T("black", 0))
        if f.dir == "south":
            f.rect(10, 0, 4, 7, T("black", -1)), f.rect(10, 4, 4, 2, ("safety", 1)), f.rect(11, 5, 1, 1, T("ink"))
            bars(f, 3, -2, 9, 1, 6, "ink")

    def lid(f):
        fill(f, "black", 1)
        if f.dir == "up":
            f.rect(4, 4, f.w - 8, f.h - 8, T("steel", 0))
            for y in range(4, f.h - 4):
                for x in range(4, f.w - 4):
                    if hash_(x, y // 6, 4) % 6 == 0:
                        f.step(x, y, 1)
            f.rect(4, 4, f.w - 8, 1, T("steel", -2)), f.rect(4, f.h - 5, f.w - 8, 1, T("steel", 2))
            bars(f, 3, 6, -7, 2, 7, "ink")
    return {"runner": BLACK, "body": body, "lid": lid, "stacking_cup": nut}


def wall():
    """One pour. Board-marked by its formwork, lift line, tie holes, damp foot, soot-stained cap; every mark is placed
    by position in the tile, so all sixteen shapes line up."""
    def mark(f, stem):
        concrete(f, 0)
        for y in range(f.h):
            for x in range(f.w):
                a, h = uv(f, x, y)
                if f.dir == "up":
                    if stem and hash_(a // 2, h // 2, 5) % 29 == 0:
                        f.step(x, y, -1)
                    continue
                if stem:
                    if h == 23 and hash_(a // 3, 2) % 5:
                        f.step(x, y, -1)                            # the line between two lifts
                    if h == 22 and hash_(a // 3, 2) % 5 > 2:
                        f.step(x, y, 1)
                    if a % 16 == 7 and h in (14, 31):
                        f.set(x, y, T("concrete", -3))              # tie holes, weeping
                        run(f, x, y + 1, "soot", 7)
                    if h > 36 and hash_(a // 2, 7) % 3:
                        f.step(x, y, -1)                            # soot washed off the top
                    if a in (5, 21) and h == 37:
                        run(f, x, y, "soot", 8 + a % 9)
                    if h < 11 + hash_(a // 4, 9) % 4:
                        f.step(x, y, -1)                            # damp
                else:
                    f.step(x, y, 0 if h > 2 else -1)
    return {"foot": lambda f: mark(f, False), "stem": lambda f: mark(f, True)}


def pipes():
    m = "lead"

    def tube(f):
        fill(f, m, 0)
        if f.dir == "up":
            return
        for y in range(f.h):
            f.rect(0, y, f.w, 1, T(m, (1, 1, 0, 0, 0, -1, -1, -2, -2, -3)[min(9, y)]))

    def top(f):
        fill(f, m, 1)

    def flange(f):
        fill(f, "iron", 1)
        if f.w >= 12 and f.h >= 12:
            for x, y in ((2, 2), (f.w - 3, 2), (2, f.h - 3), (f.w - 3, f.h - 3)):
                f.set(x, y, T("steel", 1))
        elif max(f.w, f.h) >= 12:
            for k in (2, 7, 13):
                f.rect(*((k, 0, 1, f.h) if f.w > f.h else (0, k, f.w, 1)), T("steel", 0))
            if f.h > f.w:
                run(f, 0, 14, "rust", 2, 2)
    return {"tube": tube, "tube_top": top, "flange": flange, "sleeper": do(concrete, -1), "hub": flat(m, 0)}


def tank():
    m = "lead"

    def shell(f):
        fill(f, m, 0)
        for y in (14, 28, 42):                                      # riveted courses, each lapping the one below
            f.rect(0, y - 1, f.w, 1, T(m, 1)), f.rect(0, y, f.w, 1, T(m, -3))
            rivets_h(f, y - 3, 1 + y % 3, None, 4)
            for x in range(f.w):
                u = uv(f, x, 0)[0]
                if hash_(u, y, f.dir == "south", 6) % 8 == 0:
                    run(f, x, y + 1, "rust", 6 + hash_(u, y) % 10)
        f.rect(0, 43, f.w, f.h - 43, T("black", 0))                 # bitumen on the bottom course
        for x in range(f.w):
            if (uv(f, x, 0)[0] + 9) % 44 == 0:
                f.rect(x, 0, 1, 14, T(m, -2)), f.rect(x, 28, 1, 14, T(m, -2))
            elif (uv(f, x, 0)[0] + 31) % 44 == 0:
                f.rect(x, 15, 1, 13, T(m, -2))
        turned(f, 48, 44, glint=False)

    def roof(f):
        import math

        def g(r, dx, dy, R):
            a = (math.atan2(dy, dx) / math.pi * 6) % 1
            if r > R - 1.5:
                return T(m, 1)
            if a < 3.0 / max(r, 6) and r > 8:
                return T(m, -2 if a < 1.5 / max(r, 6) else 1)
            return T(m, 0)
        disc_face(f, g)

    def crown(f):
        roof(f)
        f.rect(6, 28, 9, 9, T("black", 0)), f.rect(6, 28, 9, 1, T("black", 2)), f.rect(7, 37, 9, 1, T(m, -3))

    def board(f):
        fill(f, "stencil", 1)
        if f.dir == "south":
            for y in range(2, f.h, 4):
                f.rect(0, y, 4 if (y // 4) % 5 == 0 else 2, 1, T("ink"))

    def wheel(f):
        disc_face(f, lambda r, dx, dy, R: T("oxide", 1 if dy < 0 else 0) if r > R - 1.6 or abs(dx) < 1 or abs(dy) < 1 else T("soot", 0)) if f.dir == "up" else fill(f, "oxide", 0)
    return {"foundation": do(slab, -1), "shell": {"cap": roof, "all": shell}, "roof": {"cap": roof, "all": flat(m, -1)}, "roof_centre": {"cap": crown, "all": flat(m, -1)},
            "vent": do(casting, "iron", 0), "gauge_board": board, "ladder": ladder, "railing": railing, "port_stub": pipe(m, 0),
            "port_flange": flange_face(), "valve_stem": do(casting, "iron", 1), "handwheel": wheel, "gauge_pointer": flat("orange", 1)}


def beacon():
    r = "radome"

    def shelter(f):
        fitted(f, r, 0, 27)
        f.rect(0, 0, f.w, 2, T("gun", 1)), f.rect(0, 2, f.w, 1, T(r, -3)), f.rect(0, f.h - 4, f.w, 4, T("gun", -2))

        def strip(x, w):
            f.rect(x, 7, w, 5, T("graphite", -1))
            for i, a in enumerate(range(x + 2, x + w - 2, 4)):
                m, t = (("go", 0), ("go", 0), ("screen", 1), ("amber", 0), ("go", 0))[i % 5]
                f.rect(a, 9, 2, 1, (m, t, 1))
        if f.dir == "south":
            strip(5, 36), louvres(f, 9, 16, 22, 7, r, 0), hatch(f, 50, 5, 14, 19, r)
        elif f.dir == "east":
            strip(5, 26), hatch(f, 40, 6, 16, 14, r)
        elif f.dir in ("north", "west"):
            louvres(f, 8, 9, 22, 9, r, 0), hatch(f, 38, 6, 14, 17, r)

    def top(f):
        fitted(f, r, 0, 27, 32)
        for x0, y0, w, h in ((0, 0, f.w, 1), (0, f.h - 1, f.w, 1), (0, 0, 1, f.h), (f.w - 1, 0, 1, f.h)):
            f.rect(x0, y0, w, h, T(r, -2))

    def cond(f):
        fitted(f, "graphite", 1, 30)
        if f.dir == "up":
            disc_face(f, lambda q, dx, dy, R: T("graphite", 1) if q > R - 1.5 else T("graphite", -3))
        else:
            fins(f, "graphite", 1, 3)

    def neck(f):
        for x in range(f.w):
            f.rect(x, 0, 1, f.h, T("gun", 0))
        for y in (6, 20):
            f.rect(0, y, f.w, 1, T("gun", 1)), f.rect(0, y + 1, f.w, 1, T("gun", -3))
        turned(f, 48, 12)

    def face(f):
        """The reflector: a perforated dish skin with worn obstruction bands."""
        for y in range(f.h):
            for x in range(f.w):
                band = (x // 12) % 2 == 0
                f.set(x, y, T("orange", 1) if band else ("stencil", 1))
                if f.dir == "south" and x % 3 == 1 and y % 3 == 1:
                    f.set(x, y, T("orange", -1) if band else ("stencil", 0))

    def back(f):
        fill(f, "gun", -1)
        for x in range(1, f.w, 7):
            f.rect(x, 0, 1, f.h, T("gun", 1)), f.rect(x + 1, 0, 1, f.h, T("gun", -3))
        for y in (5, f.h - 7):
            f.rect(0, y, f.w, 1, T("gun", 1)), f.rect(0, y + 1, f.w, 1, T("gun", -3))

    def plinth(f):
        fill(f, "graphite", 1)
        if f.dir == "up":
            chequer(f, "graphite", 1)
        else:
            f.rect(0, f.h - 2, f.w, 2, T("graphite", -3))
    g = flat("gun", 0)
    return {"plinth": plinth, "shelter": {"up": top, "all": shelter}, "condenser": cond, "neck": {"cap": g, "all": neck}, "bearing": do(worn, "steel", 0),
            "fan": do(fan, "gun", 0), "scanner": {"north": back, "south": face, "up": face, "all": flat("gun", -1)}, "feed_boom": g, "horn": flat("graphite", 1),
            "back_frame": flat("gun", -1), "lamp_post": g, "aerial": g, "cable_trunk": flat("graphite", 1), "lamp": flat("red")}


SKINS = {
    "assembling-machine-1": am1(), "assembling-machine-2": am2(), "assembling-machine-3": am3(), "stone-furnace": stone_furnace(),
    "electric-furnace": electric_furnace(), "electric-mining-drill": drill(), "lab": lab(), "chemical-plant": chemical(),
    "transport-belt": belts(False), "express-transport-belt": belts(True), "inserter": handler(False), "fast-inserter": handler(True),
    "small-electric-pole": pole(), "substation": substation(), "steel-chest": chest(), "stone-wall": wall(), "pipe": pipes(),
    "storage-tank": tank(), "beacon": beacon(),
}


def skin_of(model, name, d):
    s = SKINS[model].get(name)
    if s is None:
        print("no skin:", model, name, file=sys.stderr)
        s = do(fill, "copper", 2)
    if not callable(s):
        s = s.get(d) or (s.get("side") if d in SIDES else None) or s["all"]

    def paint(f):
        s(f)
        return f
    return paint
