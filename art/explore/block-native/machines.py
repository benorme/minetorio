"""Assemblers, furnaces, the mining drill and the lab."""
from kit import Model, anim
import painters as P
from painters import B, E, L, S, cyl, feature, lit, put

NONE = P.Skin(lambda f, c: None)


# ---- assembling machines: a portal over a table -----------------------------------------
def assembler(n):
    """Gantry machine. A heavy base, a work table running south from under a
    portal (two columns and a beam) at the north end, a tool head riding the beam."""
    m = Model("assembling-machine-%d" % n, (3, 3), "none", pose={"work": .15})
    b = m.part("body")
    frame = {1: P.WIRON, 2: P.IRON, 3: P.ALLOY}[n]
    plain = {1: P.WIRON_PLAIN, 2: P.IRON_PLAIN, 3: P.ALLOY_PLAIN}[n]
    blue = {1: P.BLUE_RIVET, 2: P.BLUE, 3: P.BLUE}[n]
    top = 44 if n < 3 else 48
    put(b, (1, 0, 1), (47, 4, 47), P.PAD_STONE if n == 1 else P.PAD)
    put(b, (3, 4, 3), (45, 8, 45), frame if n < 3 else P.ceramic(8, 0))           # skirt: the era's structure material
    put(b, (4, 8, 4), (44, 12, 44), P.BLUE)                                       # bed casting: the family colour from above
    wear = P.polish(8, 14, 6, 10) if n < 3 else NONE                              # wear by use; none on the late machine
    put(b, (13, 12, 6), (35, 16, 44), plain, up=P.CARBON + P.tslots() + wear)     # work table
    put(b, (19, 16, 22), (29, 18, 32), plain)                                     # fixture: a vise on the table
    for x in (19, 26):
        put(b, (x, 18, 22), (x + 3, 20, 32), P.material("steel", base=S))
    rails = P.rows((38, 41), "steel", L) + P.rows((37, 40), "blue", E)            # the ways the head rides on
    for x in (4, 36):
        put(b, (x, 12, 4), (x + 8, 36, 12), blue,
            south=blue + (P.rank(n, None, 3) if x == 4 else NONE),
            north=blue + (P.rank(n, None, 3) if x == 36 else NONE))
    put(b, (2, 36, 4), (46, top, 12), blue, south=P.BLUE + rails, north=P.BLUE + rails)             # beam
    bars = feature(1, lambda f, c: [f.rect(2, 2 + 2 * k, 3, 1, lit(P.ACCENT[n]) if n == 3 else P.ACCENT[n]) for k in range(n)])
    put(b, (2, top - 2, 2), (46, top, 14), P.BLUE, up=P.BLUE + bars)              # top flange: colour from above, rank bars at its west end
    if n == 2:                                          # guarded: a control cabinet, mesh rails, a pilot lamp
        put(b, (34, 12, 32), (44, 28, 44), P.IRON, south=P.IRON + P.louvre(None, 3, 6, 6) + P.door(None, -2, 8, 6, handle=False),
            east=P.IRON + P.door(None, None, 8, 12), up=P.IRON_PLAIN + P.lamp(2, 2))
        put(b, (5, 12, 43), (34, 20, 44), P.mesh(), only=("south", "north", "up"), solid=False)
        put(b, (4, 12, 13), (5, 20, 44), P.mesh(), only=("west", "east", "up"), solid=False)
    if n == 3:                                          # enclosed: a glass screen, light-curtain posts
        put(b, (6, 12, 42), (42, 19, 43), P.GLASS, only=("south", "north", "up"))
        for x in (4, 42):
            for z in (42, 20):
                put(b, (x, 12, z), (x + 2, 23, z + 2), P.ALLOY_PLAIN)
                put(b, (x, 23, z), (x + 2, 24, z + 2), P.glow("ice", 1))

    def head(name, x, w, scale):
        c = m.part(name, anim=anim("slide", (0, 0, 0), (1, 0, 0), "work", scale=scale, offset=-scale / 2, wave="tri"))
        face = plain
        if n == 2:
            face = plain + P.louvre(None, 2, 6, 5) + P.patch(1, -2, 2, 2, "fire", 2, 1, True)       # work lamp by the spindle
        if n == 3:
            face = plain + P.patch(2, 2, 6, 6, "ceramic", S) + P.patch(3, 3, 4, 1, "ceramic", B) + P.patch(-3, 2, 1, 7, "ice", 1, 1, True)   # service hatch, status bar
        put(c, (x, 26, 12), (x + w, 40, 18), plain, south=face)                    # head, hanging on the beam's south face
        for sx in ((x + 2,) if w == 8 else (x + 2, x + w - 6)):
            put(c, (sx, 21, 13), (sx + 4, 26, 17), P.STEEL_ROUND)                  # spindle
            put(c, (sx + 1, 18, 14), (sx + 3, 21, 16), P.flat("carbon", S))        # tool
        if n == 2:
            put(c, (x + 1, 24, 12), (x + 7, 26, 18), P.RED)                        # red on what moves
    if n < 3:
        head("head", 19, 8, 12)
    else:
        head("head", 16, 16, 8)
    if n == 1:                                          # open: the drive in plain view, flywheel over a bare-wound motor
        P.lantern(b, (14, 32, 7), (16, 36, 9))          # and a lantern hung under the beam
        fw = m.part("flywheel", anim=anim("spin", (40, 26, 13), (0, 0, 1), "work", scale=600))
        cyl(fw, (40, 26, 12), 6, 2, P.WIRON_PLAIN, axis="z", cap=P.flat("wiron", B) + P.spokes(40, 26, 6))
        cyl(b, (40, 16, 14), 4, 8, P.copper("z", 2), axis="z", cap=P.WIRON_PLAIN)
    return m


# ---- stone furnace: a bottle kiln ------------------------------------------------------
def _fire(f, c):
    f.rect(0, 0, f.w, f.h, ("carbon", E))
    f.rect(1, 2, f.w - 2, f.h - 2, lit(("fire", 0)))
    f.rect(2, 4, f.w - 4, f.h - 4, lit(("fire", 1)))
    f.rect(4, 6, f.w - 8, f.h - 6, lit(("fire", 2)))


def stone_furnace():
    m = Model("stone-furnace", (2, 2), "none")
    b = m.part("body")
    st = P.stone(8, 7)
    fire = P.flat("carbon", E) + feature(1, _fire)
    banded = st + P.rows((9,), "wiron", S) + P.rows((10,), "wiron", L)            # an iron band holds the masonry
    put(b, (2, 0, 2), (11, 14, 30), banded)             # west and east thirds
    put(b, (21, 0, 2), (30, 14, 30), banded)
    put(b, (11, 0, 5), (21, 14, 27), st, north=fire, south=fire)     # recessed centre: the firebox
    arch = P.BRICK + feature(2, lambda f, c: f.rect(0, f.h - 1, f.w, 1, ("wiron", S)) if c.side else None) + P.soot(None, 10, 1, "brick")
    for z in (2, 27):                                   # sill and lintel of each mouth
        put(b, (10, 0, 1 if z == 2 else 28), (22, 3, 5 if z == 2 else 31), st)                       # hearth lip, 1 px proud
        put(b, (11, 11, z), (21, 14, z + 3), arch)
    crown = P.BRICK + P.soot(None, 12, 5, "brick")
    put(b, (4, 14, 4), (28, 20, 28), P.BRICK, north=crown, south=crown)           # crown
    put(b, (8, 20, 8), (24, 26, 24), P.BRICK)           # neck
    dark = P.flat("brick", E)
    for lo, hi in (((11, 26, 11), (21, 38, 13)), ((11, 26, 19), (21, 38, 21)), ((11, 26, 13), (13, 38, 19)), ((19, 26, 13), (21, 38, 19))):
        put(b, lo, hi, P.BRICK + P.rows((36,), "wiron", S) + P.rows((37,), "wiron", B), up=dark)    # stack with an iron strap, a real flue
    ember = feature(1, lambda f, c: (f.rect(0, 0, f.w, f.h, lit(("fire", 0))), f.rect(1, 1, f.w - 2, f.h - 2, lit(("fire", 1))), f.rect(2, 2, f.w - 4, f.h - 4, lit(("fire", 2)))))
    put(b, (13, 26, 13), (19, 35, 19), P.flat("carbon", E), up=ember)
    return m


# ---- electric furnace: an arc furnace ----------------------------------------------------
def electric_furnace():
    m = Model("electric-furnace", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    put(b, (1, 0, 1), (47, 4, 47), P.PAD)
    shell = P.IRON + P.rows((14,), "iron", E) + P.rows((15,), "iron", L)          # a welded belly seam
    door = P.CARBON + feature(1, lambda f, c: (f.rect(1, 15, f.w - 2, 1, lit(("fire", 1))), f.rect(4, 10, f.w - 8, 2, lit(("fire", 1))),
                                               f.rect(5, 10, f.w - 10, 1, lit(("fire", 2))))) \
        + feature(2, lambda f, c: f.rect(f.w // 2 - 1, 7, 2, 2, ("steel", S)))
    put(b, (4, 4, 12), (17, 24, 44), shell, south=shell + P.rank(2, 3, 3))        # shell, with a real charging-door recess
    put(b, (31, 4, 12), (44, 24, 44), shell)
    put(b, (17, 4, 12), (31, 24, 42), shell, south=door)
    put(b, (16, 4, 42), (32, 8, 45), P.STEEL)           # sill, a step proud
    stay = P.material("iron", base=S)
    for z in (16, 24, 32, 40):                          # buckstays: the channels that hold a furnace wall in
        put(b, (44, 4, z), (45, 24, z + 2), stay, skip=("west",))
        put(b, (3, 4, z), (4, 24, z + 2), stay, skip=("east",))
    for x in (8, 12, 34, 38):
        put(b, (x, 4, 44), (x + 2, 24, 45), stay, skip=("north",))
    put(b, (17, 18, 42), (31, 24, 44), shell + P.soot(None, 12, 5, "iron"))
    put(b, (45, 9, 25), (47, 13, 31), P.STEEL, up=P.flat("carbon", E) + feature(1, lambda f, c: f.rect(0, 2, 2, f.h - 4, lit(("fire", 1)))))       # tapping spout
    roof = P.TILE
    for x in (15, 24, 33):
        roof = roof + P.ring(x, 28, 2, 4, ("fire", 0), 1, True, True) + P.ring(x, 28, 2, 3, ("fire", 1), 1, True, True)    # arc light where each rod enters
    put(b, (8, 24, 16), (40, 28, 40), P.TILE, up=roof)  # refractory roof
    mast = P.IRON + P.rivets("iron", 4)
    put(b, (20, 4, 2), (28, 46, 10), mast)              # mast
    put(b, (23, 46, 5), (25, 48, 7), P.glow("pilot", 1))              # obstruction light
    put(b, (30, 4, 2), (44, 20, 12), P.IRON, east=P.IRON + P.louvre(None, 3, 8, 7), up=P.IRON_PLAIN + P.lamp(2, -3))   # transformer cabinet, one pilot lamp
    put(b, (4, 4, 4), (18, 14, 12), P.IRON, up=P.IRON_PLAIN)
    put(b, (33, 20, 5), (36, 24, 8), P.insulator(), up=P.flat("copper", B))       # bushings on the transformer
    put(b, (39, 20, 5), (42, 24, 8), P.insulator(), up=P.flat("copper", B))
    a = m.part("arm", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-3, wave="tri"))
    put(a, (18, 36, 4), (30, 44, 11), P.IRON_PLAIN)                   # sleeve on the mast
    put(a, (22, 38, 11), (26, 42, 25), P.IRON_PLAIN)                  # boom
    put(a, (11, 38, 25), (37, 42, 31), P.copper("x", 9, lr=True))     # copper-clad yoke
    rod = P.flat("carbon", S) + feature(2, lambda f, c: (f.rect(0, 0, 1, f.h, ("carbon", L)), f.rect(0, 0, f.w, 2, ("iron", S))))
    for x in (13, 22, 31):
        put(a, (x, 25, 26), (x + 4, 38, 30), rod, skip=("up", "down"))
    return m


# ---- electric mining drill: a derrick over a hole ---------------------------------------
def drill():
    m = Model("electric-mining-drill", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    deck = P.IRON + P.tread()
    put(b, (1, 0, 1), (47, 6, 16), deck)                # skid ring round the hole
    put(b, (1, 0, 32), (47, 6, 47), deck)
    put(b, (1, 0, 16), (16, 6, 32), deck, up=deck + P.polish(-1, None, 3, 12))    # scuffed bright where cuttings come up
    put(b, (32, 0, 16), (47, 6, 32), deck, up=deck + P.polish(0, None, 3, 12))
    leg = P.material("yellow", lr=True, tb=False)
    for (x, z), ax in (((10, 10), (1, 0, -1)), ((38, 10), (1, 0, 1)), ((10, 38), (-1, 0, -1)), ((38, 38), (-1, 0, 1))):
        put(b, (x - 2, 6, z - 2), (x + 2, 43, z + 2), leg, rot=(ax, 22.6, (x, 6, z)), skip=("down",))
        put(b, (x - 3, 6, z - 3), (x + 3, 8, z + 3), P.IRON_PLAIN)                # foot plates
    put(b, (18, 40, 18), (30, 46, 30), P.YELLOW, up=P.YELLOW + P.patch(None, None, 6, 6, "iron", S),
        south=P.YELLOW + P.patch(None, -2, 4, 2, "fire", 2, 1, True))             # crown block, a work lamp on its south face
    for lo, hi in (((15, 23, 15), (33, 25, 17)), ((15, 23, 31), (33, 25, 33)), ((15, 23, 17), (17, 25, 31)), ((31, 23, 17), (33, 25, 31))):
        put(b, lo, hi, P.IRON_PLAIN)                    # girts
    put(b, (20, 33, 20), (28, 40, 28), P.IRON_PLAIN + P.louvre(None, 1, 6, 4))    # top drive: the motor that turns the kelly
    put(b, (23, 46, 23), (25, 48, 25), P.glow("pilot", 1))            # obstruction light
    pack = P.IRON + P.louvre(2, 3, 14, 7) + P.rank(2, -3, 3)
    put(b, (12, 6, 40), (36, 18, 46), P.IRON, south=pack, up=P.YELLOW + P.lamp(2, 2))              # power pack
    put(b, (19, 6, 4), (29, 12, 14), P.IRON, up=P.flat("carbon", E) + feature(2, lambda f, c: P.rim(f, "steel", B, B, S, S)))       # ore box
    put(b, (20, 3, 0), (28, 8, 4), P.STEEL + P.polish(0, 0, 8, 4))                # chute lip
    k = m.part("kelly", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=300))
    put(k, (22, 12, 22), (26, 33, 26), P.spiral("steel", B, S, 5), skip=("up", "down"))
    put(k, (21, 30, 21), (27, 33, 27), P.RED, skip=("up",))           # its collar: red on what moves
    cyl(k, (24, 0, 24), 4, 12, P.spiral("carbon", L, E, 4), skip=("down",))
    return m


# ---- lab: a cleanroom pavilion -------------------------------------------------------------
def lab():
    m = Model("lab", (3, 3), "none", pose={"work": .2})
    b = m.part("body")
    put(b, (1, 0, 1), (47, 4, 47), P.PAD)
    put(b, (6, 4, 6), (42, 10, 42), P.ceramic(8, 0))    # body, below the window
    put(b, (7, 10, 7), (41, 16, 41), P.litglass(8))     # ribbon window, set back
    put(b, (6, 16, 6), (42, 20, 42), P.ceramic(8, 0))
    fascia = P.ALLOY_PLAIN + P.rows((21,), "ice", 0, 1, True)
    roof = P.CERAMIC
    put(b, (1, 20, 1), (47, 24, 47), fascia, up=roof)   # oversailing roof slab
    pane = P.GLASS + feature(2, lambda f, c: [f.rect(i, 0, 1, f.h, ("alloy", B)) for i in range(f.w) if c.gu(i) % 8 == 4])
    sky = P.GLASS + feature(2, lambda f, c: P.rim(f, "alloy", L, L, B, B))
    put(b, (12, 24, 12), (36, 32, 36), pane, up=sky)    # lantern and skylight
    airlock = P.ALLOY_PLAIN + P.door(None, -1, 6, 8, "alloy", False) + P.patch(None, 1, 4, 1, "ice", 1, 1, True)
    put(b, (20, 4, 42), (28, 14, 46), P.ALLOY_PLAIN, south=airlock)   # airlock
    for x in (4, 8, 12):
        put(b, (x, 24, 4), (x + 2, 36, 6), P.ALLOY_PLAIN, up=P.flat("carbon", E))                    # fume stacks
    put(b, (38, 24, 4), (44, 28, 12), P.ceramic(99, 0), south=P.ceramic(99, 0) + P.louvre(None, None, 4, 3, "alloy"))   # air handler
    s = m.part("scanner", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=18, wave="tri"))
    put(s, (13, 32, 14), (35, 33, 16), P.glow("ice", 1), up=P.glow("ice", 2), skip=("down",))
    return m


def models():
    return [assembler(1), assembler(2), assembler(3), stone_furnace(), electric_furnace(), drill(), lab()]
