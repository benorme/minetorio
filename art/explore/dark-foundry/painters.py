"""Dark Foundry surfaces and marks. Materials and tones are in palette.py.

Rules these painters hold (bible, sections 4 and 8): no per-pixel noise on
iron; texture comes from seams, edges and rivets on a module; paint is a flat
field that chips only at edges; emissive texels are light sources and the
surfaces they light, nothing else.

Positions on a face count from its top-left seen from outside.
"""
import math
from kit.paint import Face, Paint, at, emit, frame, hash_, rect, ribs, solid

NOTHING = Paint(lambda f: None)

PIT, SHADE, IRON, EDGE = 0, 1, 2, 3              # iron
SPILL, GLOW, BODY, CORE = 0, 1, 2, 3             # every light but fire
F_SPILL, F_GLOW, F_DEEP, F_BODY, F_CORE = 0, 1, 2, 3, 4
RUNG = {1: "ember", 2: "sodium-mark", 3: "arc-mark"}       # tier marks
WORK = {1: "filament", 2: "sodium", 3: "arc"}              # the work lamp of each era


def E(m, tone):
    """A light-giving texel."""
    return (m, tone, 1)


def octagon(across, n=None):
    """Corner steps for `Part.round`: a stepped octagon `across` px over flats."""
    c = round(across * .293)
    n = n or (1 if c <= 3 else 2)
    return [(round(c * (n - k) / n), round(c * k / n)) for k in range(n + 1)]


def _border(f, texel):
    for r in ((0, 0, f.w, 1), (0, f.h - 1, f.w, 1), (0, 0, 1, f.h), (f.w - 1, 0, 1, f.h)):
        f.rect(*r, texel)


# =====================================================================================
# Materials
# =====================================================================================
def sheet(m, base=1, hi=1, lo=1):
    """A flat sheet: lighter along the top edge, darker along the bottom."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, base))
        if f.h >= 3:
            f.rect(0, 0, f.w, 1, (m, base + hi))
            f.rect(0, f.h - 1, f.w, 1, (m, max(0, base - lo)))
    return Paint(fn)


plain = sheet


def flat(m, tone=1):
    return solid(m, tone)


def iron(base=IRON, era=2, seam=None):
    """Iron plate. Early: riveted, a seam every 8. Middle: welded, a seam every 16.
    `seam` overrides the spacing; 0 means none."""
    step = (8 if era == 1 else 16) if seam is None else seam

    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", base))
        if f.h >= 3:
            f.rect(0, 0, f.w, 1, ("iron", base + 1))
            f.rect(0, f.h - 1, f.w, 1, ("iron", max(0, base - 1)))
        if step and f.w >= step + 4 and f.h >= 5:
            n = max(2, round(f.w / step))
            for i in range(1, n):
                x = i * f.w // n
                f.rect(x, 1, 1, f.h - 2, ("iron", max(0, base - 1)))
                if era == 1:
                    for y in range(3, f.h - 1, 4):
                        f.set(x + 1, y, ("iron", base + 1))
        if era == 1 and f.h >= 6 and f.w >= 6:                                       # a rivet row under the top edge
            for x in range(2, f.w - 1, 4):
                f.set(x, 2, ("iron", base + 1))
    return Paint(fn)


def iron_top(base=IRON, era=2, seam=None):
    step = (8 if era == 1 else 16) if seam is None else seam

    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", base))
        _border(f, ("iron", base + 1))
        if step and f.w >= step + 4 and f.h >= 6:
            n = max(2, round(f.w / step))
            for i in range(1, n):
                f.rect(i * f.w // n, 1, 1, f.h - 2, ("iron", max(0, base - 1)))
    return Paint(fn)


def graphite(base=1, panel=12):
    """Flush late panels: a gap line every `panel`, one light line on the top edge."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", base))
        if f.h >= 3:
            f.rect(0, 0, f.w, 1, ("graphite", base + 1))
            f.rect(0, f.h - 1, f.w, 1, ("graphite", max(0, base - 1)))
        if panel and f.w >= panel + 6 and f.h >= 5:
            n = max(2, round(f.w / panel))
            for i in range(1, n):
                f.rect(i * f.w // n, 1, 1, f.h - 2, ("graphite", 0))
    return Paint(fn)


def graphite_top(base=1, panel=16):
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", base))
        _border(f, ("graphite", base + 1))
        if panel and f.w >= panel + 6 and f.h >= 6:
            n = max(2, round(f.w / panel))
            for i in range(1, n):
                f.rect(i * f.w // n, 1, 1, f.h - 2, ("graphite", 0))
    return Paint(fn)


def chips(era, seed=0, under=("iron", IRON)):
    """Paint worn back to the metal, on edges only. Early a third of the edge, middle a tenth, late none."""
    amount = {1: 22, 2: 8, 3: 0}[era]

    def fn(f):
        if not amount or f.w < 4 or f.h < 3:
            return
        for y in range(f.h):
            for x in range(f.w):
                d = min(x, y, f.w - 1 - x, f.h - 1 - y)
                if d > 1:
                    continue
                h = hash_(x // 2, y // 2 if d else y, f.w, f.h, seed) % 100
                t = f.get(x, y)
                if h < (amount if d == 0 else amount // 4) and t and len(t) == 2 and t[0] not in ("iron", "graphite"):
                    f.set(x, y, under)
    return Paint(fn)


def livery(m, era=2, base=1, seed=0):
    """A painted field in a family colour: flat, faded along the top edge, chipped by age."""
    return sheet(m, base) + chips(era, seed)


def livery_top(m, era=2, base=1, border="iron", inset=2, seed=0):
    """A top face: the colour field inside a dark border."""
    under = (border, 2 if border == "iron" else 1)

    def fn(f):
        f.rect(0, 0, f.w, f.h, under)
        _border(f, (border, under[1] + 1))
        g = Face(f.w - 2 * inset, f.h - 2 * inset, pal=f.pal)
        g.rect(0, 0, g.w, g.h, (m, base))
        chips(era, seed, under)(g)
        for j, row in enumerate(g.px):
            for i, t in enumerate(row):
                f.set(inset + i, inset + j, t)
    return Paint(fn)


def timber(base=1):
    """Creosoted timber: grain along the longer side."""
    def fn(f):
        along_x = f.w >= f.h
        for y in range(f.h):
            for x in range(f.w):
                k = y if along_x else x
                f.set(x, y, ("timber", base + (1 if k == 0 else -1 if hash_(k, f.w, f.h) % 3 == 0 else 0)))
    return Paint(fn)


def porcelain():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("porcelain", 1))
        f.rect(0, f.h - 1, f.w, 1, ("porcelain", 0))
        f.set(0, 0, ("porcelain", 2))
    return Paint(fn)


def stone(course=4, seed=0, base=1):
    """Dressed stone: courses 4 high, blocks about 14 long, staggered."""
    def fn(f):
        for y in range(f.h):
            c = y // course
            off = hash_(c, seed, 3) % 12
            for x in range(f.w):
                b = (x + off) // 14
                joint = y % course == course - 1 or (x + off) % 14 == 13
                f.set(x, y, ("stone", base - 1) if joint else ("stone", base + (1 if hash_(b, c, seed) % 4 == 0 else 0)))
    return Paint(fn)


def stone_top(base=1):
    return solid("stone", base) + frame("stone", base + 1)


def concrete():
    """The wall's stem. Board marks, tie holes and stains are added in world space by wear.py."""
    return solid("concrete", 2)


def concrete_top():
    return solid("concrete", 3)


def concrete_foot():
    return solid("concrete", 1)


def concrete_foot_top():
    return solid("concrete", 2)


def pad(base=2):
    return sheet("concrete", base)


def pad_top(lit=None):
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("concrete", 2))
        _border(f, ("concrete", 3))
        if lit:
            pool("sodium", *lit, glow=2)(f)
    return Paint(fn)


# =====================================================================================
# Cutout
# =====================================================================================
def lattice(m, tone=1, leg=2, bay=12, bar=1.0, girt=1):
    """A see-through braced frame: legs at both edges, a girt and an X in every bay."""
    def fn(f):
        inner = f.w - 2 * leg
        n = max(1, round(f.h / bay))
        for y in range(f.h):
            k = min(n - 1, y * n // f.h)
            y0, y1 = k * f.h // n, (k + 1) * f.h // n
            h = y1 - y0
            for x in range(f.w):
                t = None
                if x < leg or x >= f.w - leg:
                    t = (m, tone)
                elif y - y0 < girt or y >= f.h - girt:
                    t = (m, max(0, tone - 1))
                else:
                    u, v = (x - leg + .5) / inner, (y - y0 - girt + .5) / max(1, h - girt)
                    L = math.hypot(inner, h - girt)
                    if abs(u - v) * inner * (h - girt) / L < bar / 2 + .2 or abs(u + v - 1) * inner * (h - girt) / L < bar / 2 + .2:
                        t = (m, tone)
                f.set(x, y, t)
    return Paint(fn)


def mesh(m, tone=1, pitch=2):
    """Wire mesh guard: a frame, and every other texel cut away."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                edge = x == 0 or y == 0 or x == f.w - 1 or y == f.h - 1
                f.set(x, y, (m, tone) if edge or (x % pitch == 0 or y % pitch == 0) else None)
    return Paint(fn)


def glazing(m, tone=1, bay=8, streak=("glass", 2), ends=True):
    """Glass the way the host game draws it: a frame, mullions, a streak in each pane, the rest cut away.
    `ends` False leaves the two end posts out, so a lantern's band of light runs unbroken round its corners."""
    def fn(f):
        n = max(1, round(f.w / bay))
        for y in range(f.h):
            for x in range(f.w):
                k = min(n - 1, x * n // f.w)
                x0 = k * f.w // n
                t = None
                if y == 0 or y == f.h - 1 or ((x == x0 or x == f.w - 1) and (ends or 0 < x < f.w - 1)):
                    t = (m, tone)
                elif streak and f.h >= 6 and (x - x0, y) in ((3, 2), (2, 3), (4, 5) if f.h > 8 else (-1, -1)):
                    t = streak
                f.set(x, y, t)
    return Paint(fn)


def ribbed_stack(m, tone=1):
    """An insulator: wide sheds alternate with a narrow core, cut away at the sides."""
    def fn(f):
        for y in range(f.h):
            wide = y % 3 != 2
            for x in range(f.w):
                if wide:
                    f.set(x, y, (m, tone + (1 if x == 0 and y % 3 == 0 else 0)))
                else:
                    f.set(x, y, (m, tone - 1) if 1 <= x < f.w - 1 else None)
    return Paint(fn)


def ladder(m="iron", tone=EDGE):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, (m, tone) if x in (0, f.w - 1) or y % 3 == 1 else None)
    return Paint(fn)


# =====================================================================================
# Marks and lights
# =====================================================================================
def plaque(tier):
    """Three lamp sockets on an iron plate, 10 by 4; `tier` of them lit in the rung colour."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", PIT))
        for i in range(3):
            f.rect(1 + 3 * i, 1, 2, 2, E(RUNG[tier], 1) if i < tier else ("iron", SHADE))
    return Paint(fn)


def lamp(m, tone=BODY):
    return emit(solid(m, tone))


def bulkhead(light, x, y):
    """A small housed lamp on a face: a pit frame 4 by 4 round a lit 2 by 2."""
    def fn(f):
        X, Y = (f.w + x if x < 0 else x), (f.h + y if y < 0 else y)
        f.rect(X, Y, 4, 4, ("iron", PIT))
        f.rect(X + 1, Y + 1, 2, 2, E(light, BODY))
        f.set(X + 1, Y + 1, E(light, CORE))
    return Paint(fn)


def pool(light, x, y, w, h, glow=2):
    """The patch a work lamp lights on a surface: spill, with a brighter middle."""
    def fn(f):
        X, Y = (f.w - w) // 2 if x is None else x, (f.h - h) // 2 if y is None else y
        f.rect(X, Y, w, h, E(light, SPILL))
        if w > 2 * glow + 1 and h > 2 * glow + 1:
            f.rect(X + glow, Y + glow, w - 2 * glow, h - 2 * glow, E(light, GLOW))
    return Paint(fn)


# =====================================================================================
# Belts
# =====================================================================================
def belt_texel(width, late):
    every = 4 if late else 8

    def texel(lat, s):
        if lat < 1 or lat > width - 1:
            return ("rubber", 0)
        return ("rubber", 2) if s % every < 1 else ("rubber", 1)
    return texel


def rail_side(tier):
    if tier == 3:
        return sheet("graphite", 1)

    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", IRON))
        f.rect(0, 0, f.w, 1, ("iron", EDGE))
        f.rect(0, f.h - 1, f.w, 1, ("iron", SHADE))
        for x in range(1, f.w, 4):                                                    # idler ends
            f.set(x, 2, ("iron", EDGE))
    return Paint(fn)


def rail_top(tier, outer_left):
    late = tier == 3

    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 2) if late else ("iron", EDGE))
        inner = f.w - 1 if outer_left else 0
        if late:
            f.rect(inner, 0, 1, f.h, ("steel", 0))
            f.rect(1, 0, 1, f.h, ("graphite", 1))
        else:
            f.rect(inner, 0, 1, f.h, ("iron", IRON))
        n = 2 * tier
        f.rect(0 if outer_left else f.w - 2, (f.h - n) // 2, 2, n, E(RUNG[tier], 1))
    return Paint(fn)


def rail_block_top(tier, dash):
    late = tier == 3

    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 2) if late else ("iron", EDGE))
        if dash:
            f.rect(f.w // 2 - 1, f.h // 2 - 1, 2, 2, E(RUNG[tier], 1))
    return Paint(fn)


# =====================================================================================
# Inserters
# =====================================================================================
def ins_base_top(tier):
    def fn(f):
        for x in (1, f.w - 2):
            for y in (1, f.h - 2):
                f.set(x, y, ("iron", PIT))                                            # anchor bolts
    return iron_top(IRON, tier, seam=0) + Paint(fn)


def ins_post(tier):
    return iron(IRON, tier, seam=0)


def ins_heel(tier):
    if tier == 1:
        return sheet("iron", SHADE)                                                   # a cast counterweight
    return ribs("iron", [SHADE, EDGE])                                                # a finned hydraulic pack


def ins_rod(tier):
    return sheet("iron", IRON) if tier == 1 else ribs("steel", [2, 1])


def ins_upper(tier):
    n = 2 * tier

    def fn(f):
        if f.w > f.h:
            f.rect((f.w - n) // 2, 0, n, f.h, (RUNG[tier], 0))
        else:
            f.rect(0, (f.h - n) // 2, f.w, n, (RUNG[tier], 0))
    return sheet("iron", IRON) + Paint(fn)


def ins_elbow(tier):
    return sheet("iron", SHADE)


def ins_elbow_top(tier):
    return solid("iron", SHADE) + emit(rect(None, None, 2, 2, RUNG[tier], 1))


def ins_fore(tier):
    def fn(f):
        if tier == 2 and f.h == 2 and f.w > 6:                                        # lightening holes in the box section
            for x in range(2, f.w - 2, 3):
                f.set(x, 1, ("iron", PIT))
    return sheet("iron", IRON) + Paint(fn)


# =====================================================================================
# Chest
# =====================================================================================
def chest_side(front=False):
    def fn(f):
        for x in (2, f.w - 3) if front else (2, f.w // 2 - 1, f.w - 3):
            f.rect(x, 1, 1, f.h - 2, ("iron", EDGE))                                  # pressed ribs
        if front:
            f.rect(f.w // 2 - 1, 0, 2, 3, ("silver", 0))                              # hasp
            f.set(f.w // 2, 3, ("steel", 2))                                          # padlock
    return iron(IRON, 2, seam=0) + Paint(fn)


def chest_lid_side():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("silver", 1))
        f.rect(0, f.h - 1, f.w, 1, ("silver", 0))
    return Paint(fn)


def chest_lid():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("silver", 1))
        _border(f, ("silver", 2))
        f.rect(f.w // 2 - 1, 2, 2, f.h - 4, ("silver", 0))                            # cross rib
        f.rect(2, f.h // 2 - 1, f.w - 4, 2, ("silver", 0))
        for x in (0, f.w - 2):
            for y in (0, f.h - 2):
                f.rect(x, y, 2, 2, ("silver", 2))                                     # corner castings
    return Paint(fn)


# =====================================================================================
# Pipe
# =====================================================================================
def pipe_tube():
    """Painted round: light along the top, dark underneath."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", IRON))
        if f.h >= 4:
            f.rect(0, 0, f.w, 1, ("iron", EDGE))
            f.rect(0, f.h - 2, f.w, 1, ("iron", SHADE))
            f.rect(0, f.h - 1, f.w, 1, ("iron", PIT))
    return Paint(fn)


def pipe_tube_top(along_x):
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", IRON))
        if along_x:
            f.rect(0, f.h // 2 - 1, f.w, 2, ("iron", EDGE))
        else:
            f.rect(f.w // 2 - 1, 0, 2, f.h, ("iron", EDGE))
    return Paint(fn)


def pipe_collar():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("silver", 1))
        if f.w >= 6 and f.h >= 6:
            for x in (1, f.w - 2):
                for y in (1, f.h - 2):
                    f.set(x, y, ("silver", 0))                                        # bolts
    return Paint(fn)


def pipe_collar_top():
    return solid("silver", 2)


def pipe_fitting():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", IRON))
        f.rect(0, 0, f.w, 1, ("iron", EDGE))
        f.rect(0, f.h - 1, f.w, 1, ("iron", SHADE))
        f.set(1, 1, ("iron", EDGE))
    return Paint(fn)


# =====================================================================================
# Assemblers. n is the tier, which is also the era.
# =====================================================================================
def _frame(n):
    return "graphite" if n == 3 else "iron"


def am_bed(n):
    return graphite(1, 12) if n == 3 else iron(IRON, n)


def am_bed_top(n, x0, x1, z0, z1):
    """The bed. The work lamp's pool lies where the head overhangs it (given in face texels)."""
    return (graphite_top(1, 0) if n == 3 else iron_top(IRON, n, seam=0)) + pool(WORK[n], x0, z0, x1 - x0, z1 - z0, glow=5)


def am_column(n, face=None):
    p = graphite(1, 12) if n == 3 else iron(IRON, n)
    if face == "s":                                                                   # the back wall of the daylight, lit by the work lamp

        def fn(f):
            pool(WORK[n], 2, 1, f.w - 4, f.h - 2, glow=3)(f)
            if n == 1:
                bulkhead(WORK[n], 4, 4)(f)
            elif n == 2:
                bulkhead(WORK[n], f.w // 2 + 3, 3)(f)
            else:
                f.rect(3, 2, f.w - 6, 1, E("arc", BODY))                              # a strip light
                f.rect(3, 3, f.w - 6, 1, E("arc", GLOW))
        p = p + Paint(fn)
    return p


def am_head_side(n, face=None):
    """The head: the family's blue field, trimmed in the frame's own metal."""
    m = _frame(n)

    def fn(f):
        f.rect(0, 0, f.w, f.h, ("blue", 1))
        f.rect(0, 1, f.w, 1, ("blue", 2))
        chips(n, f.w)(f)
        f.rect(0, 0, f.w, 1, (m, 3 if n < 3 else 2))                                  # trim: top rail, bottom lip
        f.rect(0, f.h - 2, f.w, 2, (m, 1 if n < 3 else 0))
        if n == 1:
            for x in range(2, f.w - 1, 4):
                f.set(x, f.h - 2, ("iron", EDGE))                                     # rivets along the lip
        if face == "s":
            at(2, 3, 10, 4, plaque(n))(f)
            if n == 3:
                f.rect(1, f.h - 2, f.w - 2, 1, E("arc", BODY))                        # the strip light under the lip
        elif face == "ew" and n < 3:
            x = f.w // 2 - 4                                                          # a bolted inspection hatch
            f.rect(x, 4, 8, 6, ("iron", EDGE))
            f.rect(x + 1, 5, 6, 4, ("iron", IRON))
            for bx, by in ((x, 4), (x + 7, 4), (x, 9), (x + 7, 9)):
                f.set(bx, by, ("iron", SHADE))
    return Paint(fn)


def am_head_top(n):
    return livery_top("blue", n, border=_frame(n), seed=n) + at(2, -3, 10, 4, plaque(n))


def am_head_under(n):
    return solid(_frame(n), 0)


def am_jig(n):
    return solid(_frame(n), 3 if n < 3 else 2) + emit(frame(WORK[n], GLOW))


def am_tower(n):
    return graphite(2, 0) if n == 3 else iron(IRON, n, seam=0)


def am_tower_top(n):
    return ((graphite_top(2, 0) if n == 3 else iron_top(IRON, n, seam=0)) + rect(None, None, 6, 6, _frame(n), 0)
            + emit(rect(None, None, 4, 4, "weld", BODY)) + emit(rect(None, None, 2, 2, "weld", CORE)))


def am_platen(n):
    """The tool: a weld arc at its tip."""
    def fn(f):
        f.rect(f.w // 2 - 2, f.h - 2, 4, 2, E("weld", GLOW))
        f.rect(f.w // 2 - 1, f.h - 2, 2, 1, E("weld", BODY))
        f.rect(f.w // 2 - 1, f.h - 1, 2, 1, E("weld", CORE))
    return (graphite(2, 0) if n == 3 else sheet("iron", IRON)) + Paint(fn)


def ram_rod():
    return ribs("steel", [0, 1, 2, 1, 0, 0])


def chiller_top():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 2))
        f.rect(1, 1, f.w - 2, f.h - 2, ("graphite", 0))
        for y in range(2, f.h - 2, 2):
            f.rect(2, y, f.w - 4, 1, ("graphite", 1))
    return Paint(fn)


def flywheel():
    """A spoked wheel: rim, four spokes, hub; the rest cut away."""
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                d = math.hypot(x - c, y - c)
                t = None
                if d > c - 2.6:
                    t = ("iron", IRON if d > c - 1.3 else EDGE)
                elif d < 2.6:
                    t = ("iron", EDGE if d < 1.5 else SHADE)
                elif abs(x - c) < 1 or abs(y - c) < 1:
                    t = ("iron", IRON)
                f.set(x, y, t)
    return Paint(fn)


def motor():
    return ribs("iron", [IRON, SHADE]) + rect(0, 0, 99, 1, "iron", EDGE)


def bottle():
    return ribs("steel", [0, 1, 1, 0]) + rect(0, 0, 99, 1, "steel", 2)


# =====================================================================================
# Furnaces
# =====================================================================================
def fire_back():
    """The core's south face: the fire shows where the mouth leaves it open."""
    def fn(f):
        f.rect(8, 5, 12, 10, E("fire", F_DEEP))
        f.rect(9, 8, 10, 7, E("fire", F_BODY))
        for x, h in ((9, 0), (11, 2), (13, 1), (15, 3), (17, 1)):                     # flame tongues
            f.rect(x, 7 - h, 2, h + 1, E("fire", F_BODY))
        f.rect(11, 11, 6, 4, E("fire", F_CORE))
        f.rect(12, 10, 3, 1, E("fire", F_CORE))
    return stone() + Paint(fn)


def mouth_reveal():
    return emit(solid("fire", F_GLOW))


def hearth():
    return emit(solid("fire", F_GLOW))


def grate():
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, ("iron", PIT) if y == 0 or x % 3 == 1 else None)
    return Paint(fn)


def firebrick():
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, ("firebrick", 0) if x % 3 == 2 or y % 2 == 1 and x % 3 == 0 else ("firebrick", 1))
    return Paint(fn)


def stone_lintel():
    """Stone over the mouth, with the firebrick arch along its lower edge and soot above it."""
    def fn(f):
        for x in range(f.w):
            f.set(x, f.h - 1, ("firebrick", 0 if x % 3 == 2 else 1))
            f.set(x, f.h - 2, ("firebrick", 1 if x % 3 == 2 else 0))
        f.rect(1, f.h - 3, f.w - 2, 1, ("stone", 0))
        f.rect(3, f.h - 4, f.w - 6, 1, ("stone", 0))
    return stone(seed=5) + Paint(fn)


def furnace_side():
    """A wall of the body, with a tuyere slot glowing low down."""
    def fn(f):
        x = f.w // 2 - 2
        f.rect(x - 1, f.h - 7, 6, 4, ("iron", SHADE))
        f.rect(x, f.h - 6, 4, 2, E("fire", F_DEEP))
        f.rect(x + 1, f.h - 6, 2, 1, E("fire", F_BODY))
    return stone() + Paint(fn)


def furnace_door():
    def fn(f):
        f.rect(0, 2, f.w, 1, ("iron", SHADE))                                         # strap hinges
        f.rect(0, f.h - 3, f.w, 1, ("iron", SHADE))
    return livery("red", 1, seed=3) + Paint(fn)


def hood(face=None):
    def fn(f):
        for x in range(2, f.w - 1, 4):
            f.set(x, f.h - 2, ("red", 0))                                             # rivets
        if face == "s":
            at(2, 1, 10, 4, plaque(1))(f)
    return livery("red", 1, seed=7) + Paint(fn)


def hood_top():
    """Cap plates round the stack, sooted towards it."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("red", 1))
        _border(f, ("red", 2))
        chips(1, 11)(f)
        f.rect(4, 0, 14, 13, ("red", 0))                                              # soot round the stack's foot
        f.rect(f.w // 2, 13, 1, f.h - 14, ("red", 0))                                 # plate seam
        at(1, -2, 10, 4, plaque(1))(f)
    return Paint(fn)


def stack():
    """Stone, iron-banded, black with soot towards the top."""
    def fn(f):
        for y in (3, 13):
            f.rect(0, y, f.w, 2, ("iron", IRON))
            f.rect(0, y, f.w, 1, ("iron", EDGE))
            for x in (2, 7):                                                          # rust weeps below the band's bolts
                f.set(x, y + 2, ("rust", 0))
        for y in range(0, 3):
            for x in range(f.w):
                f.step(x, y, -1)
    return stone(seed=2) + Paint(fn)


def stack_rim():
    return solid("iron", SHADE) + rect(0, 0, 99, 1, "iron", IRON)


def throat():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", IRON))
        f.rect(1, 1, f.w - 2, f.h - 2, ("soot", 0))
        f.rect(2, 2, f.w - 4, f.h - 4, E("fire", F_GLOW))
        f.rect(3, 3, f.w - 6, f.h - 6, E("fire", F_DEEP))
        f.rect(4, 4, f.w - 8, f.h - 8, E("fire", F_BODY))
    return Paint(fn)


def vault(face=None):
    def fn(f):
        if face == "s":
            at(2, 2, 10, 4, plaque(3))(f)
        elif face == "ew":
            for y in range(4, f.h - 3, 2):
                f.rect(2, y, f.w - 4, 1, ("graphite", 0))                             # louvres
    return graphite(1, 11) + Paint(fn)


def vault_top():
    return graphite_top(1, 11) + at(2, -3, 10, 4, plaque(3))


def vessel():
    """The shell: graphite, two weld bands, and a band of the family's red under the lid."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 1))
        f.rect(0, 0, f.w, 5, ("red", 1))
        f.rect(0, 0, f.w, 1, ("red", 2))
        f.rect(0, 5, f.w, 1, ("graphite", 0))
        f.rect(0, 13, f.w, 1, ("graphite", 0))
        f.rect(0, 14, f.w, 1, ("graphite", 2))
        f.rect(0, f.h - 1, f.w, 1, ("graphite", 0))
    return Paint(fn)


def lid_side():
    return solid("red", 1)


def lid_top(hot=False):
    """Unchipped enamel. `hot`: the strip along the electrodes glows dull red."""
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                d = max(abs(x - c), abs(y - c))
                f.set(x, y, ("red", 2 if d > c - 1.2 else 1))
        if hot:
            f.rect(2, f.h // 2 - 5, f.w - 4, 10, ("red", 0))
            f.rect(3, f.h // 2 - 4, f.w - 6, 8, E("fire", F_SPILL))
            f.rect(4, f.h // 2 - 3, f.w - 8, 6, E("fire", F_GLOW))
    return Paint(fn)


def slag_door():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 2))
        if f.w >= 6 and f.h >= 6:
            f.rect(1, 1, f.w - 2, f.h - 2, E("fire", F_GLOW))
            f.rect(2, 2, f.w - 4, f.h - 4, E("fire", F_BODY))
            f.rect(3, 3, f.w - 6, f.h - 6, E("fire", F_CORE))
    return Paint(fn)


def port():
    return emit(solid("fire", F_BODY))


def arm_side():
    return sheet("graphite", 2)


def bus_top(across=False):
    """An arm's top, carrying its copper bus bar."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 2))
        if across:
            f.rect(1, f.h // 2 - 1, f.w - 2, 2, ("copper", 1))
            f.rect(1, f.h // 2 - 1, f.w - 2, 1, ("copper", 2))
        else:
            f.rect(f.w // 2 - 1, 0, 2, f.h, ("copper", 1))
            f.rect(f.w // 2 - 1, 0, 1, f.h, ("copper", 2))
    return Paint(fn)


def electrode():
    """A graphite rod: clamp marks, and red heat where it enters the lid."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 0))
        f.rect(0, 0, 1, f.h, ("graphite", 1))
        for y in (f.h - 14, f.h - 9):
            f.rect(0, y, f.w, 1, ("graphite", 2))
        f.rect(0, f.h - 5, f.w, 2, E("fire", F_GLOW))
        f.rect(0, f.h - 3, f.w, 3, E("fire", F_DEEP))
    return Paint(fn)


# =====================================================================================
# Mining drill
# =====================================================================================
def runner():
    """An I-beam skid runner."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", PIT))
        f.rect(0, 0, f.w, 1, ("iron", EDGE))
        f.rect(0, f.h - 1, f.w, 1, ("iron", IRON))
    return Paint(fn)


def deck(lit=None):
    """Deck plate. `lit` is the rectangle of it that the flood under the crown lights."""
    p = iron_top(IRON, 2, seam=12)
    return p + pool("sodium", *lit, glow=2) if lit else p


def drill_house(face=None):
    """The engine house: a broad band of plant yellow over louvred iron."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", IRON))
        f.rect(0, f.h - 1, f.w, 1, ("iron", SHADE))
        f.rect(0, 0, f.w, 9, ("yellow", 1))
        f.rect(0, 0, f.w, 1, ("yellow", 2))
        f.rect(0, 8, f.w, 1, ("yellow", 0))
        chips(2, f.w)(f)
        if face == "s":
            at(2, 2, 10, 4, plaque(2))(f)
            f.rect(f.w - 12, 9, 8, f.h - 10, ("iron", SHADE))                         # door
            f.rect(f.w - 12, 9, 8, 1, ("iron", EDGE))
            f.set(f.w - 6, 13, ("steel", 1))
            for y in range(11, f.h - 2, 2):
                f.rect(4, y, f.w - 20, 1, ("iron", PIT))                              # louvres
        else:
            for y in range(11, f.h - 2, 2):
                f.rect(2, y, f.w - 4, 1, ("iron", PIT))
    return Paint(fn)


def drill_roof():
    """The house roof: plant yellow, sooted round the engine's vent."""
    def fn(f):
        for y in range(1, 13):
            for x in range(31, 43):
                t = f.get(x, y)
                if t and t[0] == "yellow" and abs(x - 36.5) + abs(y - 6.5) < 8:
                    f.set(x, y, ("yellow", 0))
    return livery_top("yellow", 2, seed=5) + Paint(fn) + at(2, -3, 10, 4, plaque(2))


def vent_top():
    return solid("iron", PIT) + frame("iron", EDGE)


def crown_block_top():
    return (livery_top("yellow", 2, inset=1) + rect(None, None, 6, 6, "iron", PIT) + emit(rect(None, None, 4, 4, "sodium", BODY))
            + emit(rect(None, None, 2, 2, "sodium", CORE)))


def crown_block_under():
    return solid("iron", SHADE) + emit(rect(None, None, 6, 6, "sodium", GLOW)) + emit(rect(None, None, 4, 4, "sodium", CORE))


def chute():
    return solid("iron", PIT) + frame("iron", EDGE)


def kelly():
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, ("steel", 1 if (x + y) % 4 == 0 else 0))                  # the bar's flutes, climbing
    return Paint(fn)


def topdrive():
    return sheet("yellow", 1) + rect(0, -1, 99, 2, "iron", SHADE)


# =====================================================================================
# Chemical plant
# =====================================================================================
def grating():
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, ("iron", SHADE if (x + y) % 2 else PIT))
        _border(f, ("iron", EDGE))
    return Paint(fn)


def skid():
    return iron(SHADE, 2, seam=12)


def reactor():
    """Process green over a bare iron foot; sight glasses on the flats."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", IRON))
        f.rect(0, f.h - 1, f.w, 1, ("iron", SHADE))
        f.rect(0, 0, f.w, f.h - 8, ("green", 1))
        f.rect(0, 0, f.w, 1, ("green", 2))
        f.rect(0, f.h - 9, f.w, 1, ("green", 0))
        f.rect(0, 10, f.w, 1, ("green", 0))                                           # a flange line
        if f.w == 8:
            for y in (3, 12, 17):
                f.rect(2, y, 4, 4, ("iron", PIT))
                f.rect(3, y + 1, 2, 2, E("reagent", BODY))
                f.set(3, y + 1, E("reagent", CORE))
    return Paint(fn)


def vessel_cap(m, tone=1, port=None):
    """A vessel's top. `port` (x, y): a lit inspection glass."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, tone))
        _border(f, (m, tone + 1))
        if port:
            f.rect(port[0], port[1], 4, 4, ("iron", PIT))
            f.rect(port[0] + 1, port[1] + 1, 2, 2, E("reagent", BODY))
    return Paint(fn)


def drum():
    return solid("green", 1)


def drum_end():
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                d = math.hypot(x - c, y - c)
                f.set(x, y, ("iron", EDGE) if d < 1.6 else ("green", 0) if d < c - 1.5 else ("green", 1))
    return Paint(fn)


def column(face=None):
    """The column: iron below, process green above the middle collar; a ladder up one face."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", IRON))
        f.rect(0, 0, 1, f.h, ("iron", EDGE))
        f.rect(f.w - 1, 0, 1, f.h, ("iron", SHADE))
        f.rect(0, 0, f.w, 24, ("green", 1))
        f.rect(0, 0, 1, 24, ("green", 2))
        f.rect(f.w - 1, 0, 1, 24, ("green", 0))
        f.rect(0, 0, f.w, 1, ("green", 2))
        if face == "s":
            for y in range(9, f.h - 1):
                f.set(3, y, ("iron", PIT))
                f.set(5, y, ("iron", PIT))
                if y % 3 == 0:
                    f.set(4, y, ("iron", PIT))
    return Paint(fn)


def collar():
    return solid("iron", EDGE)


# =====================================================================================
# Storage tank
# =====================================================================================
def tank_shell():
    """Three plate courses: the top one silver, the lower two bare and riveted."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", IRON))
        f.rect(0, 0, f.w, 12, ("silver", 1))
        f.rect(0, 0, f.w, 1, ("silver", 2))
        f.rect(0, 11, f.w, 1, ("silver", 0))
        f.rect(0, 12, f.w, 1, ("iron", EDGE))
        f.rect(0, 23, f.w, 1, ("iron", SHADE))
        f.rect(0, 24, f.w, 1, ("iron", EDGE))
        f.rect(0, f.h - 1, f.w, 1, ("iron", SHADE))
        for x in range(1, f.w, 3):
            f.set(x, 14, ("iron", EDGE))
            f.set(x, 26, ("iron", EDGE))
    return Paint(fn)


def tank_roof_side():
    return solid("silver", 1) + rect(0, 0, 99, 1, "silver", 2)


def tank_roof():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("silver", 1))
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                d = max(abs(x - c), abs(y - c))
                if d > c - 1.2:
                    f.set(x, y, ("silver", 2))
                elif abs(x - c) < .6 or abs(y - c) < .6:
                    f.set(x, y, ("silver", 0))                                        # plate seams
    return Paint(fn)


def gauge_board():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("porcelain", 1))
        f.rect(0, 0, f.w, 1, ("porcelain", 2))
        for y in range(2, f.h, 4):
            f.rect(0, y, 2, 1, ("iron", PIT))
    return Paint(fn)


# =====================================================================================
# Lab
# =====================================================================================
def lab_wall(door=False):
    """Ceramic panels round a continuous band of dark glass, lit cold along its top."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("white", 1))
        f.rect(0, 0, f.w, 1, ("white", 2))
        f.rect(0, f.h - 1, f.w, 1, ("white", 0))
        f.rect(0, 4, f.w, 7, ("glass", 1))
        f.rect(0, 4, f.w, 1, E("arc", BODY))
        f.rect(0, 5, f.w, 1, E("arc", GLOW))
        for x in range(5, f.w - 6, 9):                                                # benches in silhouette behind the glass
            f.rect(x, 8, 5, 2, ("glass", 0))
        f.rect(0, 10, f.w, 1, ("glass", 0))
        if door:
            f.rect(f.w // 2 - 4, 3, 8, f.h - 3, ("graphite", 1))
            f.rect(f.w // 2 - 4, 3, 8, 1, ("graphite", 2))
            f.rect(f.w // 2, 5, 1, f.h - 7, E("arc", BODY))
    return Paint(fn)


def lab_roof():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 1))
        f.rect(2, 2, f.w - 4, f.h - 4, ("white", 1))
        f.rect(2, 2, f.w - 4, 1, ("white", 2))
        for k in (f.w // 4 + 1, 3 * f.w // 4 - 2):
            f.rect(k, 3, 1, f.h - 6, ("white", 0))
            f.rect(3, k, f.w - 6, 1, ("white", 0))
    return Paint(fn)


def drum_wall():
    """The instrument drum: ceramic, with its own band of lit glass."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("white", 1))
        f.rect(0, 0, f.w, 1, ("white", 2))
        f.rect(0, 3, f.w, 4, ("glass", 1))
        f.rect(0, 3, f.w, 1, E("arc", BODY))
        f.rect(0, f.h - 1, f.w, 1, ("graphite", 0))                                   # the shadow gap it stands on
    return Paint(fn)


def mast():
    return ribs("white", [1, 0]) + rect(0, -1, 99, 2, "graphite", 1)


def drum_roof():
    return solid("white", 1) + frame("white", 2)


def oculus_side():
    return solid("white", 1) + rect(0, 0, 99, 1, "white", 2)


def oculus():
    """The cap: a round eye of dark glass with a lit ring, and a slot that shows it turning."""
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                d = math.hypot(x - c, y - c)
                t = ("white", 2 if max(abs(x - c), abs(y - c)) > c - 1.2 else 1)
                if d < c - 2.5:
                    t = ("glass", 1)
                    if c - 6 < d <= c - 4:
                        t = E("arc", BODY)
                    elif d < 2:
                        t = E("arc", CORE if d < 1.2 else BODY)
                if abs(x - c) < 1 and y > c + 1:
                    t = E("arc", BODY) if d < c - 2.5 else ("glass", 0)               # the slot, pointing south
                f.set(x, y, t)
    return Paint(fn)


# =====================================================================================
# Beacon
# =====================================================================================
def beacon_base():
    def fn(f):
        f.rect(f.w // 2 - 10, 4, 20, 4, ("glass", 0))
        f.rect(f.w // 2 - 9, 5, 18, 1, E("uv", BODY))
        f.rect(f.w // 2 - 9, 6, 18, 1, E("uv", GLOW))
    return graphite(1, 0) + Paint(fn)


def beacon_step():
    return sheet("graphite", 2)


def pylon(lower=False):
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 1))
        f.rect(0, 0, 1, f.h, ("graphite", 2))
        f.rect(f.w - 1, 0, 1, f.h, ("graphite", 0))
        f.rect(f.w // 2 - 1, 2, 2, f.h - 3, ("glass", 0))
        f.rect(f.w // 2 - 1, 2, 1, f.h - 3, E("uv", GLOW if lower else BODY))
    return Paint(fn)


def gallery():
    return solid("graphite", 1) + frame("graphite", 2)


def beacon_cap():
    """Lit glass: ultraviolet spill, a brighter ring."""
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                d = max(abs(x - c), abs(y - c)) * .6 + math.hypot(x - c, y - c) * .4
                f.set(x, y, ("graphite", 2) if d > c - 1.5 else E("uv", BODY) if c - 6 < d <= c - 4 else E("uv", GLOW))
    return Paint(fn)


def optic():
    """The lens drum: lit all round, with one bright belt. No bull's-eyes: two of them side by side make a face."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("uv", BODY))
        if f.h >= 6 and f.w < 14:
            f.rect(0, f.h // 2 - 1, f.w, 2, ("uv", CORE))                             # the lens's bright belt
    return Paint(fn)


# =====================================================================================
# Power
# =====================================================================================
def tank_iron(face=None):
    def fn(f):
        if face == "s":                                                               # control cabinet door
            f.rect(4, 5, 12, 14, ("iron", SHADE))
            f.rect(4, 5, 12, 1, ("iron", EDGE))
            f.set(14, 12, ("steel", 1))
            f.rect(6, 8, 3, 2, ("porcelain", 1))                                      # rating plate
    return iron(IRON, 2, seam=10) + Paint(fn)


def fins():
    return ribs("iron", [EDGE, PIT])


def conservator():
    return solid("iron", IRON) + rect(0, 0, 99, 1, "iron", EDGE)
