"""How everything is painted, at 32 pixels to a tile. Four layers, in order:

  1. surfaces      a material on a whole face (cast, plate, moulded, concrete ...)
  2. marks         something drawn on a face (tier bars, louvres, lamps, doors)
  3. SKINS         model -> surface name -> which paint each face gets. The names
                   are the ones the boxes in shapes/ carry.
  4. finish        the last pass over every face: edge light, foot shade, wear

Materials are named in palette.py; T(material, d) is the texel `d` tones from
that material's BASE. All lengths are real texels (1/16 of a Minecraft block).
What the doubling did to round one's painters: spacings, marks and cut-outs are
twice the texels, so they are the same size on the machine; seams, edge light
and grain stay one texel, so they are finer.

A painter is Paint(fn), fn(face). In a skin, `face.dir`, `face.box` (.lo, .hi,
.name) and `face.model` (.name) say which face is being painted.
"""
from kit.model import DIRS, SIDES
from kit.paint import Face, Paint, at, diagonal, emit, glyph, hash_, rect, solid
from palette import BASE

NOTHING = Paint(lambda f: None)


def T(m, d=0):
    return (m, max(0, BASE[m] + d))


def flat(m, d=0):
    return solid(*T(m, d))


def doubled(paint):
    """A round-one drawing: painted at half size, then every texel made 2 by 2."""
    def fn(f):
        g = paint(Face((f.w + 1) // 2, (f.h + 1) // 2, pal=f.pal))
        for y in range(f.h):
            for x in range(f.w):
                t = g.px[y // 2][x // 2]
                if t:
                    f.set(x, y, t)
    return Paint(fn)


# ==== 1. surfaces ================================================================
def speckle(d=1, amount=7, seed=0):
    """Single texels moved `d` tones: the grain of a casting."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if hash_(x, y, f.w * 31 + f.h, seed) % amount == 0:
                    f.step(x, y, d)
    return Paint(fn)


def patches(d=-1, amount=11, size=4, seed=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if hash_(x // size, y // size, f.w * 31 + f.h, seed) % amount == 0:
                    f.step(x, y, d)
    return Paint(fn)


def vseams(m, every=20, d=-1):
    """Vertical joint lines about `every` apart."""
    def fn(f):
        n = max(1, round(f.w / every))
        for i in range(1, n):
            f.rect(i * f.w // n, 0, 1, f.h, T(m, d))
    return Paint(fn)


def rivets(pitch=6, d=1, rows=True, cols=False):
    """Light rivet heads in from the edges."""
    def dot(f, x, y):
        for j in (0, 1):
            for i in (0, 1):
                f.step(x + i, y + j, d)

    def fn(f):
        if f.w < 12 or f.h < 10:
            return
        if rows:
            for x in range(2, f.w - 3, pitch):
                dot(f, x, 2), dot(f, x, f.h - 4)
        if cols:
            for y in range(2, f.h - 3, pitch):
                dot(f, 2, y), dot(f, f.w - 4, y)
    return Paint(fn)


def cast(m, d=0, riv=True):
    """Early: paint on cast iron, riveted."""
    return flat(m, d) + patches(-1, 41, 4, 3) + (rivets() if riv else NOTHING)


def iron(d=0):
    """Bare cast iron."""
    return flat("cast", d) + speckle(1, 23)


def plate(m, d=0, seam=20):
    """Middle: paint on welded plate."""
    return flat(m, d) + patches(-1, 37, 4) + (vseams(m, seam, d - 1) if seam else NOTHING)


def moulded(m, d=0, gap=22):
    """Late: dead-flat moulded panels with shadow-gap joints."""
    return flat(m, d) + (vseams(m, gap, d - 2) if gap else NOTHING)


_BRUSH = (0, 0, 0, 1, 1, 1, 1, 2, 1, 0, 0, 0, 0, -1, 0, 0, 1, 1, 1, 0, 0, 0, 1, 1)


def stainless(d=0, along=False):
    """Brushed bands with one glint and one shade column."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("stainless", d + _BRUSH[((y if along else x) // 2 + 3) % len(_BRUSH)]))
    return Paint(fn)


def galv(d=0):
    return flat("galv", d) + patches(1, 3, 4, 1)


def bare(d=0, vertical=False, m="steel"):
    """Rubbed metal: light streaks along the direction of travel."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (x, y) if vertical else (y, x)
                if hash_(a, b // 10, f.w + f.h, 3) % 4 == 0:
                    f.step(x, y, 1)
    return flat(m, d) + Paint(fn)


def concrete(d=0):
    return flat("concrete", d) + patches(-1, 7, 10, 2) + patches(1, 9, 8, 4)


def stonework(d=0, bw=16, bh=10):
    """Large dressed blocks, one tone each. Only the stone furnace is masonry."""
    def fn(f):
        for y in range(f.h):
            up = f.h - 1 - y
            row = up // bh
            for x in range(f.w):
                xx = x + (bw // 2 if row % 2 else 0)
                if up % bh == bh - 1 or xx % bw == 0:
                    f.set(x, y, ("stone", 0))
                else:
                    f.set(x, y, T("stone", d + (0, 0, 1, -1, 0)[hash_(xx // bw, row, 7) % 5]))
                    if hash_(x, y, 9) % 17 == 0:
                        f.step(x, y, -1)
    return Paint(fn)


def slabs(f):
    """Stone paving seen from above."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, ("stone", 0) if x % 14 == 7 or y % 14 == 7 else T("stone", -1))


def firebrick(d=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                xx = x + (4 if (y // 6) % 2 else 0)
                f.set(x, y, ("firebrick", 0) if y % 6 == 5 or xx % 8 == 7 else T("firebrick", d + (hash_(xx // 8, y // 6, 5) % 3 == 0)))
    return Paint(fn)


def timber(d=0):
    return Paint(lambda f: [f.set(x, y, T("timber", d + (0, -1, 0, 1)[hash_(x, y // 18, f.w, 2) % 4])) for y in range(f.h) for x in range(f.w)])


def porcelain():
    """Stacked sheds, two texels each."""
    def fn(f):
        for y in range(f.h):
            f.rect(0, y, f.w, 1, T("porcelain", 0 if y // 2 % 2 else -1))
        f.rect(0, 0, 2, f.h, T("porcelain", 1))
    return Paint(fn)


def glass(d=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("glass", d if (x + y * 2) % 28 < 8 else d - 1))
        f.rect(min(f.w - 2, 4), 0, 2, 2, T("glass", 2))
    return Paint(fn)


def chequer(m, d=0):
    """Tread plate."""
    return flat(m, d) + doubled(Paint(lambda f: [f.set(x, y, T(m, d + 1)) for y in range(f.h) for x in range(f.w)
                                                 if (x % 4 == 0 and y % 4 == 0) or (x % 4 == 2 and y % 4 == 2)]))


def grating(m="galv", d=-1):
    return Paint(lambda f: [f.set(x, y, T(m, d + (x // 2 + y // 2) % 2)) for y in range(f.h) for x in range(f.w)])


def rows(m, tones, d=0, w=2):
    """Tones repeated `w` texels each down the face: louvres, rollers, fins."""
    return Paint(lambda f: [f.rect(0, y, f.w, 1, T(m, d + tones[y // w % len(tones)])) for y in range(f.h)])


def cols(m, tones, d=0, w=2):
    return Paint(lambda f: [f.rect(x, 0, 1, f.h, T(m, d + tones[x // w % len(tones)])) for x in range(f.w)])


def strapped(m, every=16, d=0):
    """Cladding with a strap line every few texels."""
    return flat(m, d) + Paint(lambda f: [f.rect(0, k, f.w, 1, T(m, d - 1)) for k in range(every - 1, f.h, every)])


def courses(m, h=14, d=0, foot=None):
    """Tank shell: welded plate courses (horizontal lines only), an optional dark bottom course."""
    def fn(f):
        for y in range(f.h):
            c, k = (f.h - 1 - y) // h, (f.h - 1 - y) % h
            if foot and c == 0:
                f.rect(0, y, f.w, 1, T(foot, 1 if k == h - 1 else 0))
            elif k == h - 1:
                f.rect(0, y, f.w, 1, T(m, d - 1))
    return flat(m, d) + Paint(fn)


def rollers(d=0):
    """A roller table from above: rollers lie east to west."""
    return rows("steel", (1, 0, -1), d)


def slots(d=-1):
    """A bolster plate with T-slots."""
    return bare(d) + Paint(lambda f: [f.rect(0, y, f.w, 2, T("steel", d - 1)) for y in range(4, f.h, 8)])


# ==== 2. marks ===================================================================
# x, y count from the top-left; None centres; in lamp, bars, rect and at, -1 is flush right or bottom.
def px(x, y, m, d=0, w=2, h=2):
    """A plain rectangle. Here a negative x or y is simply added to the face size."""
    return Paint(lambda f: f.rect(x if x >= 0 else f.w + x, y if y >= 0 else f.h + y, w, h, T(m, d)))


def edge(top=None, bottom=None, sides=None, w=2):
    """Bands `w` wide along the edges of a face."""
    def fn(f):
        if top:
            f.rect(0, 0, f.w, w, top)
        if bottom:
            f.rect(0, f.h - w, f.w, w, bottom)
        if sides:
            f.rect(0, 0, w, f.h, sides), f.rect(f.w - w, 0, w, f.h, sides)
    return Paint(fn)


def bars(n, m="stencil", x=4, y=4, w=4, h=10, gap=2):
    """Tier: a count of stencilled bars."""
    def fn(f):
        X = x if x >= 0 else f.w + x - (n * (w + gap) - gap) + 1
        Y = y if y >= 0 else f.h + y - h + 1
        for i in range(n):
            f.rect(X + i * (w + gap), Y, w, h, T(m))
    return Paint(fn)


def louvre(x, y, w, h, m="charcoal", d=0):
    return at(x, y, w, h, rows(m, (-2, 0), d))


def hazard(x, y, w, h, s=4):
    return at(x, y, w, h, diagonal(("safety", 2), ("ink", 0), s))


def placard(x, y):
    return at(x, y, 6, 6, doubled(glyph([".#.", "###", ".#."], "safety", 2, 0, 0) + rect(1, 1, 1, 1, "ink", 0)))


def lamp(x, y, m, tone=0, w=2, h=2):
    return emit(rect(x, y, w, h, m, tone))


# cut-out drawings on thin boxes: the texels left clear are holes
def ladder(m="safety", d=0, pitch=6):
    return Paint(lambda f: [f.set(x, y, T(m, d)) for y in range(f.h) for x in range(f.w) if x < 2 or x >= f.w - 2 or y % pitch // 2 == 1])


def railing(m="safety", d=0, post=12):
    """Handrail seen from the side: top rail, knee rail, posts."""
    return Paint(lambda f: [f.set(x, y, T(m, d)) for y in range(f.h) for x in range(f.w)
                            if y < 2 or (f.h >= 10 and y // 2 == f.h // 4) or x % post < 2 or x >= f.w - 2])


def spokes(m, d=0, rim=6, hub=6):
    """A wheel face: rim, hub and four spokes, open between."""
    def fn(f):
        c, R = (f.w - 1) / 2, f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = (dx * dx + dy * dy) ** .5
                if r <= R and (r >= R - rim or r <= hub or abs(dx) < 2 or abs(dy) < 2):
                    f.set(x, y, T(m, d + 1) if r >= R - 2 else T(m, d))
    return Paint(fn)


def fan(m="steel", d=-1):
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = (dx * dx + dy * dy) ** .5
                if r <= 3 or (r <= f.w / 2 and (dx * dy > 0) == (abs(dx) > abs(dy))):
                    f.set(x, y, T(m, d))
    return Paint(fn)


# ==== 3. skins ===================================================================
def skin(all=None, *, noedge=False, **faces):
    """Paint for each face of a surface. Keys: up, down, north, south, east,
    west; "side" for the four sides; "cap" for the ends of a round bar.
    noedge=True leaves out the edge light and foot shade."""
    return {"all": all, "noedge": noedge, **faces}


def skin_of(model, name, d):
    s = SKINS[model][name]
    if isinstance(s, Paint):
        return s
    return s.get(d) or (s.get("side") if d in SIDES else None) or s["all"]


KICK = edge(bottom=T("charcoal", -2))


def assembler_1():
    blue = cast("blue")
    fins = iron(1) + rows("cast", (0, 1))
    return {
        "foundation": concrete(-1),
        "foot_flange": skin(iron(-1), up=iron(-1) + rivets(8, 2, True, True)),
        "bed": skin(iron(), south=iron() + px(26, 6, "steel", -1, 12, 6)),          # maker's plate
        "table": skin(iron(), up=slots()),
        "bolster": skin(bare(-1), up=slots()),
        "die": bare(0),
        "upright": blue,
        "crown": skin(blue, south=blue + bars(1) + px(34, -6, "cast", 1, 8, 2) + lamp(34, -3, "lamp", 0, 8, 4),
                      up=blue + rivets(8, 1, True, True) + bars(1, y=-5)),
        "nut": flat("steel"),
        "crankshaft": flat("steel"),
        "motor": skin(iron(1), south=fins, east=fins),
        "pulley": flat("steel", -1),
        "drive_belt": flat("rubber", 1),
        "ram": skin(iron(1), south=iron(1) + edge(sides=T("steel", 0))),
        "upper_die": bare(0),
        "connecting_rod": flat("steel", -1),
        "flywheel": skin(bare(-1, m="cast"), cap=spokes("cast", 0)),
    }


def assembler_2():
    blue, dark, pipe = plate("blue", 0, 18), plate("charcoal", 0, 24), galv()
    door = px(8, 6, "charcoal", -1, 18, 14) + px(22, 12, "steel", 0) + px(56, 6, "steel", -1, 10, 4)
    slide = plate("charcoal", 1, 0) + edge(sides=T("steel", 0))
    tank, desk = plate("blue", -1, 0), plate("charcoal", 1, 0)
    return {
        "skid": flat("charcoal", -1) + edge(T("charcoal", 0), T("charcoal", 0)),
        "bed": skin(dark, south=dark + door + hazard(22, 0, 32, 4)),
        "roller_table": skin(dark, up=rollers()),
        "bolster": skin(bare(-1), up=slots()),
        "die": bare(0),
        "upright": blue,
        "crown": skin(blue, south=blue + louvre(28, 10, 28, 10, "blue") + bars(2) + px(34, -6, "charcoal", 0, 16, 2) + lamp(36, -3, "lamp", 0, 12, 2),
                      up=plate("blue", 0, 28) + bars(2, y=-5)),
        "lug": flat("steel", -1),
        "main_cylinder": skin(flat("charcoal", 1) + Paint(lambda f: f.rect(0, 4, f.w, 2, T("steel", 0))),
                              cap=flat("charcoal", 1) + rect(None, None, 8, 8, "steel", 1)),
        "oil_tank": skin(tank, south=tank + px(8, 2, "glass", 1, 2, 6), up=tank + px(6, 6, "steel", 0, 4, 4)),
        "pump_motor": skin(cols("charcoal", (0, 1)), up=rows("charcoal", (0, 1)), north=flat("charcoal"),
                           south=flat("charcoal") + px(6, 2, "steel", -1, 4, 4)),
        "oil_line": pipe,
        "coolant_tank": skin(dark, south=dark + px(4, 4, "glass", 1, 2, 10), up=dark + px(10, 8, "steel", -1, 4, 4)),
        "desk": desk,
        "desk_panel": skin(flat("steel", -1), up=flat("steel", -1) + lamp(2, 2, "amber") + px(6, 2, "ink", 0, 4, 2) + px(2, 6, "ink", 0, 8, 4)),
        "ladder": ladder(),
        "railing": railing(),
        "ram": skin(plate("charcoal", 1, 0), south=slide, north=slide),
        "upper_die": bare(0),
    }


def assembler_3():
    blue = moulded("blue")
    led = lamp(None, 8, "led", 0, 2, 18)
    curtain = flat("safety") + lamp(0, 4, "amber")
    return {
        "plinth": flat("charcoal", -1) + KICK,
        "bed": skin(moulded("charcoal", 0, 28) + edge(top=T("stainless", 0), w=4), up=stainless(-1)),
        "roller_table": skin(stainless(-1), up=rollers(1)),
        "die": skin(bare(0), up=slots(0)),
        "upright_west": skin(blue, east=flat("blue", -1) + led),                    # work lamps inside
        "upright_east": skin(blue, west=flat("blue", -1) + led),
        "crown": skin(blue, south=blue + bars(3), up=stainless(0)),
        "crown_cap": skin(flat("blue"), south=flat("blue") + lamp(None, 2, "led", 0, 60, 2), up=moulded("blue", 0, 26) + bars(3, y=-5)),
        "curtain_post_west": skin(stainless(0), east=curtain),
        "curtain_post_east": skin(stainless(0), west=curtain),
        "servo_drive": skin(flat("graphite") + Paint(lambda f: (f.rect(0, 2, f.w, 2, T("stainless", 0)), f.rect(0, f.h - 4, f.w, 2, T("stainless", -1)))),
                            cap=flat("graphite", 1) + rect(None, None, 8, 8, "graphite", -1)),
        "status_post": stainless(-1),
        "status_lamp": flat("go"),
        "control_station": skin(flat("graphite"), south=flat("graphite") + lamp(2, 4, "screen", 1, 6, 6) + lamp(2, 4, "screen", 0, 6, 2) + px(2, 14, "stainless", 0, 6, 2)),
        "ram": stainless(-1),
        "upper_die": bare(0),
    }


def beacon():
    def bands(f):
        """Obstruction marking: orange and white bands, on the face and along the top edge."""
        for k in range(max(f.w, f.h)):
            t = T("orange", 0) if (k // 12) % 2 == 0 else T("stencil", 0)
            f.rect(*((k, 0, 1, f.h) if f.w >= f.h else (0, k, f.w, 1)), t)

    def status(f):
        """A dark instrument strip with a row of status lights."""
        f.rect(0, 0, f.w, f.h, T("graphite", 0))
        for i, x in enumerate(range(1, f.w - 1, 2)):
            f.set(x, 1, (("go", 0, 1), ("go", 0, 1), ("screen", 1, 1), ("amber", 0, 1), ("go", 0, 1))[i % 5])

    def back(f):
        for x in range(f.w):
            for y in range(f.h):
                f.set(x, y, T("stainless", -1 if x % 4 == 1 or y in (3, f.h - 4) else -2))
    strip = doubled(Paint(status))
    shell = moulded("radome", 0, 20) + edge(top=T("stainless", 0))
    door = px(54, 8, "radome", -2, 2, 20) + px(68, 8, "radome", -2, 2, 20) + px(54, 8, "radome", -2, 16, 2) + px(64, 18, "stainless", 1)
    unit, rim, dark = flat("graphite"), flat("stainless", -1), T("radome", -1)
    return {
        "plinth": skin(flat("charcoal", -1) + KICK, up=flat("charcoal", -1)),
        "shelter": skin(shell, south=shell + door + at(8, 6, 38, 6, strip) + louvre(10, 18, 20, 6, "radome"), east=shell + at(6, 6, 22, 6, strip),
                        up=moulded("radome", 0, 20) + edge(dark, dark, dark)),
        "condenser": skin(unit, south=unit + louvre(2, 2, 12, 6, "graphite", 1), up=flat("graphite", -1)),
        "neck": skin(stainless(0), cap=rim),
        "bearing": skin(flat("steel", -1), cap=flat("steel", 0)),
        "fan": fan("stainless", -1),
        "scanner": skin(rim, south=Paint(bands), up=Paint(bands), north=doubled(Paint(back))),
        "feed_boom": rim,
        "horn": skin(flat("graphite", 1), north=flat("graphite", -1)),
        "back_frame": flat("stainless", -2),
        "lamp_post": rim,
        "aerial": rim,
        "cable_trunk": flat("graphite", 1),
        "lamp": flat("red"),
    }


def flange(m="charcoal"):
    """A bolted flange face: bolts round the rim, the bore blanked in the middle."""
    def fn(f):
        for y in range(2, f.h - 1, 6):
            for x in range(2, f.w - 1, 6):
                f.rect(x, y, 2, 2, T("steel", -1))
        if f.w >= 16 and f.h >= 16:
            f.rect(4, 4, f.w - 8, f.h - 8, T("alu", -1))
    return flat(m, 0) + Paint(fn)


def chemical_plant():
    green, alu = plate("green", 0, 0), flat("alu")
    walkway = Paint(lambda f: [f.set(x, y, T("galv", -2 + (x // 2 + y // 2) % 2)) for y in range(f.h) for x in range(44, 52)])
    return {
        "skid": skin(plate("charcoal", 0, 0) + edge(T("charcoal", 1), T("charcoal", -1)), up=chequer("green", -2) + walkway),
        "column": skin(strapped("alu"), cap=flat("alu", 1) + rect(None, None, 8, 8, "alu", 0)),
        "column_cap": skin(flat("alu", -1), cap=alu),
        "obstruction_lamp": flat("red"),
        "platform": skin(grating(), down=flat("galv", -2)),
        "railing": railing(),
        "ladder": ladder(),
        "platform_lamp": flat("lamp"),
        "reactor_leg": flat("charcoal"),
        "reactor": skin(green + Paint(lambda f: (f.rect(0, 2, f.w, 2, T("green", 1)), f.rect(0, f.h - 10, f.w, 2, T("green", -1)))), cap=plate("green", -1, 0)),
        "reactor_flange": skin(flat("green", -1), cap=flange("green")),
        "gearbox": flat("green", 1),
        "agitator_motor": skin(cols("charcoal", (0, 1)), up=flat("charcoal", 1) + px(4, 4, "charcoal", -1, 4, 4)),
        "drum": skin(flat("green"), cap=bare(-1) + px(6, 6, "steel", 1, 4, 4)),
        "saddle": flat("charcoal"),
        "line": alu,
        "downcomer": strapped("alu"),
        "cabinet": skin(green, south=green + louvre(2, 12, 10, 6, "green") + lamp(2, 4, "amber") + px(6, 4, "ink", 0, 6, 4)),
        "pump": skin(cols("charcoal", (0, 1)), up=flat("charcoal", 1)),
        "port_stub": flat("alu", -1),
        "port_flange": flange(),
        "coupling": flat("steel", 1),
    }


def belt_texel(name, lat, s, width):
    """The scrolling rubber: moulded chevron cleats, one tone up. `lat` runs
    across the belt, `s` along it in the direction of travel; repeats every 32."""
    pitch = 16 if name == "transport-belt" else 8
    cleat = (s + abs(lat - width / 2)) % pitch < 2 and 2 < lat < width - 2
    return T("rubber", 1 if cleat else 0)


def belt_rails(tier):
    base = {1: flat("charcoal"), 2: galv(), 3: stainless(0, True)}[tier]
    pitch = 16 if tier == 1 else 8

    def side(f):
        for k in range(32 // pitch):                                # roller-end caps on the rail's outer face
            f.rect(pitch // 2 + k * pitch, f.h - (6 if tier < 3 else 8), 2, 2, T("steel", 1))
        if tier == 3:
            f.rect(0, f.h - 2, f.w, 2, T("stainless", -2))          # shadow kick
    dots = Paint(lambda f: [f.rect(0, 16 - 2 * tier + 4 * k, 2, 2, T("ink" if tier == 3 else "stencil")) for k in range(tier)])
    top = flat("charcoal", 1) if tier == 1 else base
    return {
        "rail": skin(base, east=base + Paint(side), west=base + Paint(side), up=top + dots),
        "rail_bend": skin(base, up=top),
        "foot": flat("charcoal", -1),
        "underbelt": flat("rubber", -1),
    }


def pipe():
    return {
        "tube": skin(flat("alu") + edge(bottom=T("alu", -1)), up=flat("alu"), noedge=True),
        "tube_top": skin(flat("alu", 1), noedge=True),
        "flange": flat("steel", -1),
        "sleeper": concrete(-1),
        "hub": skin(flat("alu", -1), up=flat("alu")),
    }


def storage_tank():
    def seams(f):
        """Radial joints of the roof plates."""
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = abs(x - c), abs(y - c)
                if dx < .6 or dy < .6 or abs(dx - dy) < .7:
                    f.step(x, y, -1)
    roof = flat("alu") + Paint(seams)
    marks = doubled(Paint(lambda f: [f.set(x, y, T("ink")) for y in range(1, f.h, 2) for x in range(2 if y % 4 == 1 else 1, f.w)]))
    return {
        "foundation": concrete(-1),
        "shell": skin(courses("alu", 14, 0, "charcoal") + edge(top=T("charcoal", 0)), cap=roof),
        "roof": skin(flat("alu", -1), cap=roof),
        "roof_centre": skin(flat("alu", -1), cap=flat("alu", 1) + px(6, 24, "charcoal", 0, 8, 8) + px(8, 26, "steel", -1, 4, 4)),
        "vent": flat("charcoal", 1),
        "gauge_board": skin(flat("stencil"), south=flat("stencil", 1) + marks),
        "ladder": ladder(),
        "railing": railing(),
        "port_stub": flat("alu", -1),
        "port_flange": flat("steel", -1),
        "valve_stem": flat("charcoal"),
        "handwheel": flat("steel"),
        "gauge_pointer": flat("orange", 1),
    }


def stone_furnace():
    def straps(f):
        """Two riveted strap bands round the iron casing."""
        for y in (4, f.h - 8):
            f.rect(0, y, f.w, 2, T("oxide", 1))
            for x in range(2, f.w, 6):
                f.rect(x, y, 2, 2, T("oxide", 2))

    def soot(f):
        """Smoke-blackening that fans up from the mouth."""
        c = f.w // 2
        for y in range(min(16, f.h)):
            for x in range(f.w):
                if abs(x - c) <= 10 - y // 2 + (x * 3 + y) % 3:
                    f.step(x, f.h - 1 - y, -1)
    masonry = skin(stonework(-1), up=Paint(slabs))
    fire = firebrick(-1) + emit(rect(20, 10, 16, 10, "fire", 0) + rect(22, 14, 12, 6, "fire", 1) + rect(26, 16, 4, 4, "fire", 2))
    casing = cast("oxide") + Paint(straps)
    return {
        "hearth_core": {**masonry, "south": fire},                                  # the back of the mouth
        "hearth": masonry,
        "arch": firebrick(),
        "lip": skin(flat("stone", -1), up=flat("stone")),
        "door": skin(iron(1), south=rows("cast", (0, 0, 0, 2)) + px(-4, 6, "steel", 0)),
        "casing": skin(casing, south=casing + Paint(soot) + bars(1), up=cast("oxide", -1)),
        "hood": skin(cast("oxide"), up=cast("oxide", -1) + bars(1, y=-5)),
        "stack": skin(cast("oxide", 0, False) + Paint(lambda f: (f.rect(0, 0, f.w, 6, T("cast", 0)), f.rect(0, 6, f.w, 2, T("oxide", -2)))),
                      up=flat("cast", -2) + emit(rect(2, 2, 8, 8, "ember", 0) + rect(4, 4, 4, 4, "ember", 1))),
        "cap_ring": iron(),
        "chute": skin(bare(-1), up=bare(0)),
        "chute_side": iron(),
    }


def electric_furnace():
    def shell(f):
        for y in range(8):
            f.rect(0, y, f.w, 1, T("charcoal", 1 if y // 2 % 2 else -1))            # water-cooled band: pipe rows
        if f.w >= 12:                                                               # a stiffener, light and shade
            c = f.w // 2
            f.rect(c - 2, 8, 2, f.h - 8, T("oxide", 1)), f.rect(c, 8, 2, f.h - 8, T("oxide", -1))
    ox, pad, vault, arm = plate("oxide", 0, 16), concrete(-1), plate("oxide", 0, 12), plate("oxide", 0, 0)
    return {
        "foundation": skin(pad, up=pad + hazard(36, -1, 24, 6), south=pad + hazard(36, 0, 24, 4)),       # tap apron
        "platform": skin(plate("charcoal", 0, 16), up=flat("charcoal", -1)),
        "rocker": flat("charcoal", -1),
        "shell": skin(plate("oxide", 0, 0) + Paint(shell), cap=plate("oxide", -1, 0)),
        "roof_ring": skin(plate("oxide", -1, 0), cap=plate("oxide", 0, 14)),
        "roof_centre": skin(firebrick(0), cap=firebrick(1) + emit(rect(10, 10, 12, 12, "ember", 0) + rect(14, 14, 4, 4, "ember", 1))),
        "gantry": ox,
        "gantry_beam": skin(ox, south=ox + px(4, 2, "steel", -1, 32, 2)),
        "transformer": skin(vault, south=vault + louvre(4, 18, 16, 12, "oxide") + placard(10, 6) + bars(3, x=2, y=2, w=2, h=8),
                            east=vault + louvre(2, 18, 12, 12, "oxide"), up=plate("oxide", -1, 0) + bars(3, y=-5)),
        "bushing": skin(porcelain(), up=flat("copper")),
        "cable": flat("rubber", 1),
        "tap_spout": skin(plate("oxide", -1, 0), up=flat("firebrick", -1) + emit(rect(None, None, 4, 4, "fire", 1))),
        "electrode": skin(flat("graphite") + Paint(lambda f: [f.rect(0, y, f.w, 2, T("graphite", 1)) for y in range(6, f.h, 10)])
                          + emit(rect(0, -1, 6, 4, "fire", 1) + rect(0, -5, 6, 2, "fire", 0) + rect(2, -1, 2, 2, "arc", 1)), up=flat("graphite", 1)),
        "electrode_arm": skin(arm, up=arm + Paint(lambda f: f.rect(2, 0, 2, f.h, T("copper")))),                    # copper bus tube
        "clamp": skin(plate("charcoal", 1, 0), up=flat("charcoal", 1) + px(2, 2, "copper", 0, 6, 6)),
    }


def hydraulic(split):
    """A hydraulic ram seen from the side: dark barrel below, bright rod above."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T("charcoal", 1))
        f.rect(0, 0, f.w, split, T("steel", 1))
        if f.w > 2:
            f.rect(0, 0, 2, split, T("steel", 2))
    return Paint(fn)


def inserter(fast):
    paint = (lambda d=0: plate("orange", d, 0)) if fast else (lambda d=0: cast("orange", d))
    dark = (lambda d=0: plate("charcoal", d, 0)) if fast else iron
    bolts = px(2, 2, "steel", 1) + px(-4, 2, "steel", 1) + px(2, -4, "steel", 1) + px(-4, -4, "steel", 1)
    mark = bars(2 if fast else 1, x=2, y=2, w=2, h=6)
    n, band = 2 if fast else 1, ("stencil", 0)                      # tier bands round the boom, near the elbow
    pin = px(4, 2, "steel", 1)
    jaw = bare(-1, True) + edge(bottom=T("steel", 1))
    out = {
        "foot": skin(dark(-1), up=dark(-1) + bolts),
        "pedestal": dark(),
        "king_post": paint(),
        "cheek": skin(paint(-1), west=paint(-1) + pin, east=paint(-1) + pin),
        "boom": skin(paint(), east=paint() + Paint(lambda f: [f.rect(f.w - 6 - 4 * k, 0, 2, f.h, band) for k in range(n)]),
                     west=paint() + Paint(lambda f: [f.rect(4 + 4 * k, 0, 2, f.h, band) for k in range(n)]),
                     up=paint() + Paint(lambda f: [f.rect(0, 4 + 4 * k, f.w, 2, band) for k in range(n)])),
        "stick_ram": skin(flat("charcoal", 1), up=flat("charcoal", 1) + Paint(lambda f: f.rect(0, 0, f.w, 6, T("steel", 1)))),
        "stick": paint() + (Paint(lambda f: f.rect(0, f.h - 6, f.w, 6, T("steel", 0))) if fast else px(0, 2, "steel", 0)),
        "boom_ram": hydraulic(8),
        "grab_head": dark(),
        "jaw": skin(jaw, up=flat("steel", -1), down=flat("steel", 0)),
    }
    if fast:
        out["slew_drum"] = skin(paint(), side=flat("orange"))
        out["hydraulic_pack"] = skin(dark(), south=dark() + louvre(2, 2, 12, 6) + lamp(-3, 0, "go"), up=dark() + mark)
    else:
        out["slew_ring"] = skin(cols("steel", (0, 1), -2), up=flat("cast", -1))     # open toothed ring
        out["deck"] = skin(iron(), up=rows("cast", (0, -1)))
        out["counterweight"] = skin(iron(-1), up=iron(-1) + mark)
    return out


def mining_drill():
    yel, cab, gear, leg = plate("yellow"), plate("yellow", 0, 0), plate("charcoal", 1, 0), plate("yellow", 0, 0)
    frame, rim = T("yellow", -1), T("steel", -1)
    hood = gear + px(0, 0, "yellow", 0, 20, 6)
    return {
        "skid": plate("charcoal", 0, 0) + edge(top=T("charcoal", 1)),
        "deck": skin(flat("charcoal", -1), up=chequer("charcoal", -1)),
        "house": skin(yel, east=yel + louvre(6, 10, 18, 12, "yellow") + px(28, 8, "yellow", -2, 12, 28) + px(36, 20, "steel", 0) + bars(2),
                      up=plate("yellow", 0, 18) + bars(2, y=-5)),
        "lug": flat("steel", -1),
        "cab": skin(cab, east=cab + placard(6, 6), south=cab + louvre(6, 8, 20, 6, "yellow")),
        "cab_glazed": skin(cab, east=cab + px(2, 2, "glass", 0, 99, 4), west=cab + px(0, 2, "glass", 0, 99, 4), noedge=True),
        "windscreen": skin(flat("yellow", -1), south=glass() + edge(top=frame, sides=frame)),
        "collar": skin(bare(-1), side=bare(-1) + hazard(0, 0, 28, 6), up=flat("graphite", -1) + edge(rim, rim, rim)),
        "mast_leg": leg,
        "crown_block": skin(yel, south=yel + px(14, -4, "charcoal", 0, 12, 2) + lamp(16, -1, "lamp", 0, 8, 2)),
        "backstay": flat("yellow", -1),
        "spoil_lip": bare(0, True),
        "spoil_side": bare(-1),
        "cable_reel": skin(rows("charcoal", (1, 0)), cap=flat("charcoal") + px(6, 6, "steel", -1, 4, 4)),
        "reel_bracket": flat("charcoal"),
        "railing": railing(),
        "sheave": skin(flat("charcoal", 1), cap=spokes("charcoal", 1, 2, 2)),
        "drill_head": skin(gear, south=hood, east=hood, west=hood),
        "head_motor": plate("charcoal", 0, 0),
        "auger": diagonal(T("steel", -1), T("steel", 1), 4),
    }


def electric_pole():
    post = timber() + Paint(lambda f: f.rect(0, f.h - 8, f.w, 8, T("timber", -1)))
    return {
        "footing": flat("concrete"),
        "post": skin(post, south=post + px(0, 56, "galv", 1, 4, 2) + px(0, 60, "stencil", 0, 2, 6)),       # tag and one bar
        "crossarm": timber(1),
        "brace": flat("galv", -1),
        "insulator": skin(porcelain(), up=flat("copper")),
    }


def substation():
    k, cab = plate("kiosk", 0, 0), plate("kiosk", 1, 0)
    return {
        "foundation": concrete(-1),
        "tank": skin(k, south=k + px(4, 6, "steel", -1, 6, 4) + px(28, 6, "glass", 1, 2, 8)),              # nameplate, oil gauge
        "lid": flat("kiosk", 1),
        "fin": flat("kiosk", -1),
        "fin_header": flat("kiosk"),
        "conservator": flat("kiosk"),
        "conservator_leg": flat("kiosk", -1),
        "insulator": skin(porcelain(), up=flat("copper")),
        "takeoff_post": galv(),
        "cabinet": skin(cab, south=cab + placard(2, 2) + lamp(-3, 10, "go")),
    }


def lab():
    def screens(f):
        """Lit glass with instrument screens behind it: a few panels, each a plain readout."""
        f.rect(0, 0, f.w, f.h, ("litglass", 0, 1))
        for x0, w in ((2, 5), (9, 3), (14, 6), (22, 4)):
            for x in range(x0, min(f.w - 1, x0 + w)):
                f.rect(x, 1, 1, f.h - 2, ("screen", 0, 1))
            for x in range(x0 + 1, min(f.w - 1, x0 + w - 1)):
                f.set(x, 2 + (x * 5 + x0) % 2, ("screen", 1, 1))
        f.set(0, 0, ("litglass", 2, 1))

    def skylight(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("stainless", -1) if x % 5 == 4 else ("litglass", 1 if (x + y) % 7 else 2, 1))
    lit, white, wall, rim = doubled(Paint(screens)), moulded("white"), flat("white"), T("white", -1)
    door = Paint(lambda f: (f.rect(0, 0, 14, 14, T("white", -1)), f.rect(2, 0, 10, 14, T("white", 0)),
                            f.rect(8, 8, 2, 2, T("stainless", 1)), f.rect(4, 2, 6, 4, T("glass", 0))))
    unit = galv()
    return {
        "jack_leg": skin(flat("charcoal", -1), up=flat("steel", -1)),
        "skid": flat("charcoal"),
        "cabin": skin(white, up=wall + edge(rim, rim, rim),
                      south=flat("stainless", -1) + rect(8, 8, 60, 16, *T("stainless", 0)) + at(10, 10, 56, 12, lit),     # the ribbon window
                      east=white + rect(6, 14, 32, 16, *T("stainless", 0)) + at(8, 16, 28, 12, lit)),                      # the glazing turns the corner
        "wall_below": skin(wall, south=wall + Paint(lambda f: [f.rect(x, 0, 1, f.h, T("white", -2)) for x in (20, 42)]), noedge=True),
        "wall_above": skin(wall, noedge=True),
        "wall_west": skin(wall, noedge=True),
        "wall_door": skin(wall, south=wall + door, noedge=True),
        "door_canopy": flat("stainless", -1),
        "door_lamp": flat("go"),
        "step_upper": skin(galv(-1), up=galv(0)),
        "step_lower": galv(-1),
        "air_handler": skin(unit, south=unit + louvre(4, 4, 24, 8, "galv"), up=unit + px(6, 6, "galv", -2, 20, 12) + px(8, 8, "galv", -1, 16, 8)),
        "duct": skin(unit, up=unit + Paint(lambda f: [f.rect(x, 0, 1, f.h, T("galv", -1)) for x in range(10, f.w, 12)])),
        "fan_unit": skin(unit, up=galv(-1) + px(2, 2, "graphite", 0, 20, 20)),
        "rooflight": skin(flat("stainless", -1), up=flat("stainless", 0) + at(2, 2, 32, 16, doubled(Paint(skylight)))),
        "stack": stainless(0),
        "stack_collar": flat("stainless", -1),
        "stay": flat("stainless", -2),
        "gas_cylinder": skin(bare(0, True) + Paint(lambda f: (f.rect(0, 0, f.w, 4, T("charcoal", 0)), f.rect(0, 12, f.w, 2, T("safety", 0)))), up=flat("charcoal", 1)),
        "cylinder_rack": flat("charcoal", -1),
        "gas_line": flat("stainless"),
        "rotor": fan("galv", 0),
    }


def steel_chest():
    wall = bare(0, True) + Paint(lambda f: [(f.rect(x, 2, 2, f.h - 2, T("steel", -1)), f.rect(x - 2, 2, 2, f.h - 2, T("steel", 1))) for x in (8, 16)])
    return {
        "runner": flat("charcoal", -1),
        "body": skin(wall, south=wall + px(10, 0, "charcoal", -1, 4, 6) + px(10, 4, "safety", 1, 4, 2) + bars(3, x=-3, y=8, w=2, h=6, m="ink")),   # hasp
        "lid": skin(flat("charcoal", 1), up=flat("charcoal", 1) + Paint(lambda f: f.rect(4, 4, f.w - 8, f.h - 8, T("steel", 0)))
                    + bars(3, x=6, y=-7, w=2, h=6, m="ink")),
        "stacking_cup": flat("steel", 1),
    }


def stone_wall():
    """Tie holes, pour line and damp foot are laid on in `finish`."""
    return {"foot": concrete(), "stem": skin(concrete(), up=concrete(1))}


SKINS = {
    "transport-belt": belt_rails(1), "express-transport-belt": belt_rails(3), "inserter": inserter(False), "fast-inserter": inserter(True),
    "assembling-machine-1": assembler_1(), "assembling-machine-2": assembler_2(), "assembling-machine-3": assembler_3(),
    "stone-furnace": stone_furnace(), "electric-furnace": electric_furnace(), "electric-mining-drill": mining_drill(), "lab": lab(),
    "chemical-plant": chemical_plant(), "small-electric-pole": electric_pole(), "substation": substation(), "steel-chest": steel_chest(),
    "stone-wall": stone_wall(), "pipe": pipe(), "storage-tank": storage_tank(), "beacon": beacon(),
}


# ==== 4. the finishing pass ======================================================
EARLY, MIDDLE, LATE = 0, 1, 2
ERA = {"transport-belt": EARLY, "inserter": EARLY, "assembling-machine-1": EARLY, "stone-furnace": EARLY, "small-electric-pole": EARLY,
       "express-transport-belt": LATE, "assembling-machine-3": LATE, "lab": LATE, "beacon": LATE}
PAINT = {"blue", "oxide", "yellow", "orange", "green", "kiosk"}
DARK = {"charcoal", "cast", "rubber", "graphite", "stone", "timber"}
_VOX, _PART = {}, {}


def _vox(model, box):
    """Solid voxels around a box, for telling a free edge from a flush joint."""
    if _PART.get("model") is not model:
        _PART.clear(), _VOX.clear()
        _PART["model"] = model
        for p in model.parts:
            for q in p.boxes:
                _PART[id(q)] = p
    part = _PART[id(box)]
    key = (id(part), box.rot)
    if key not in _VOX:
        _VOX[key] = model._voxels(part, box.rot)
    return _VOX[key]


def finish(f, d, pos, model, box):
    """Runs on every face. `pos(i, j)` is a texel's place in the model."""
    s = SKINS[model.name].get(getattr(box, "name", None))
    era = ERA.get(model.name, MIDDLE)
    side = d in SIDES
    n = DIRS[d][0]
    if side and f.h >= 8 and f.w >= 4 and not (isinstance(s, dict) and s["noedge"]):
        vox = _vox(model, box)
        for i in range(f.w):
            x, y, z = pos(i, 0)
            if (x, y + 1, z) not in vox and (x + n[0], y + 1, z + n[2]) not in vox:
                f.step(i, 0, 1)
            x, y, z = pos(i, f.h - 1)
            if (x, y - 1, z) not in vox and f.h >= 10:
                f.step(i, f.h - 1, -1)
    if model.name == "stone-wall":
        for j in range(f.h if side else 0):
            for i in range(f.w):
                x, y, z = pos(i, j)
                a = x if d in ("north", "south") else z
                if a % 16 // 2 == 3 and y // 2 in (6, 11, 16):
                    f.step(i, j, -3)                                # formwork tie holes
                elif y == 18 and hash_(a // 6, 2) % 4:
                    f.step(i, j, -1)                                # pour line, broken
                elif y < 4 or (y < 6 and hash_(a // 2, 5) % 2):
                    f.step(i, j, -2)                                # damp at the base
                elif 34 <= y < 38 and hash_(a // 2, y // 2, 3) % 9 == 0:
                    f.step(i, j, -1)                                # drips under the top edge
        return
    if box.glow or box.rot and era == LATE:
        return
    big = f.w >= 8 and f.h >= 8
    rusty = model.footprint != (1, 1)                               # nothing that repeats by the thousand
    for j in range(f.h):
        for i in range(f.w):
            t = f.get(i, j)
            if not t or len(t) > 2:
                continue
            x, y, z = pos(i, j)
            m = t[0]
            h = hash_(x, y * 7 + z, z, DIRS[d][1] + 11)
            if era != LATE and m in PAINT and big and d != "down" and (i in (0, f.w - 1) or j == 0):
                if h % (14 if era == EARLY else 23) == 0:           # paint worn off the edges
                    f.set(i, j, ("cast", 3) if era == EARLY else ("steel", 1))
                    continue
            if side and y < 4 and not box.rot:
                if m in DARK and h % 3 == 0:
                    f.step(i, j, 1)                                 # dust at the foot
                elif m not in DARK and m not in PAINT and y < 2 and h % 2:
                    f.step(i, j, -1)
            if era != LATE and rusty and m in ("charcoal", "cast") and (y < 6 or d == "up") and h % (89 if d == "up" else 43) == 7 and not box.rot:
                f.set(i, j, ("oxide", 1))                           # rust specks where water sits
