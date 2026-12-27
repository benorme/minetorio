"""Assemblers, furnaces, drill, lab, chemical plant.

Every machine is authored facing north; its front (operator side) is south.
x east, y up, z south. Sizes are in pixels, 16 to the block.
"""
from kit import Model, anim
from kit.paint import Paint, bands, bolts, diagonal, disc, emit, frame, rect, ribs, solid
from painters import (NOP, ashlar, cast, castbase, castdeck, cladding, deck, dial, door, fire, gauge, grille, hline,
                      label, lagged, lamp, lamps, litpane, louvre, matte, mesh, plate, plinth, px, screen, sheet, shell,
                      steel, tag, vline, wheel, window)
from parts import beam, drum, octagon, slope

SIDES = ("north", "south", "east", "west")
B = "blue"


# ---- assemblers: a column at the back, an arm reaching forward over an index table ----
def assembler1():
    """Tier 1, cast. An open C-frame: bed, column, overarm, head, quill."""
    m = Model("assembling-machine-1", (3, 3), "none", pose={"progress": 0})
    p = m.part("body")
    base = castbase(2)
    p.box((2, 0, 2), (46, 8, 46), NOP, side=base, south=base + plate(3, 1, 1, 1))
    p.box((2, 8, 2), (46, 9, 46), solid("ivory", 2), only=SIDES)                        # coach line
    p.box((1, 9, 1), (47, 13, 47), castdeck(B) + frame(B, 0, 1, 3), side=cast(B))       # bed, with a chip channel
    rib = vline(1, B, 2) + vline(2, B, 0) + vline(-2, B, 2) + vline(-3, B, 0)
    col = cast(B) + rib
    p.box((13, 13, 1), (35, 15, 16), castdeck(B) + bolts("steel", 0, 1), side=cast(B))   # column foot, bolted to the bed
    p.box((15, 13, 2), (33, 46, 14), castdeck(B), side=col,
          south=col + gauge(None, 16, 4) + door(None, 23, 8, 9, B, 0, None) + px(None, 27, "steel", 2),
          north=col + door(None, 6, 10, 22, B, 0, "right"))
    arm = cast(B) + hline(-3, B, 0)
    p.box((19, 32, 14), (29, 40, 28), castdeck(B), side=arm)                             # overarm
    head = cast(B)
    p.box((17, 29, 28), (31, 44, 39), castdeck(B) + disc(None, None, 5, B, 0), side=head,
          south=head + disc(None, 3, 8, B, 2) + disc(None, 4, 6, B, 0) + disc(None, 5, 4, "steel", 1) + label(None, -4, 4, 2, 0),
          east=head + disc(3, 5, 5, "steel", 1) + disc(4, 6, 3, "cast", 0) + rect(8, 4, 1, 5, "steel", 2))
    p.box((21, 40, 14), (27, 42, 28), solid(B, 1) + louvre(1, 2, 4, 10, B, 2, 0), side=cast(B, 1))   # drive guard, slotted
    p.box((8, 13, 20), (10, 15, 22), solid("cast", 2), side=solid("cast", 1))             # work lamp: foot, post, arm, shade
    p.box((9, 15, 21), (10, 28, 22), solid("steel", 0))
    p.box((9, 27, 22), (10, 28, 26), solid("steel", 0))
    shade = solid("cast", 1) + emit(hline(-1, "lamp", 1))
    p.box((8, 24, 25), (11, 27, 28), solid("cast", 2), side=shade, down=emit(solid("lamp", 1)))
    p.box((33, 25, 5), (37, 28, 11), solid("cast", 1))                                   # motor bracket
    fin = ribs("cast", [2, 1], vertical=True)
    p.box((33, 28, 3), (42, 37, 13), fin, side=fin, east=solid("cast", 1) + disc(None, None, 7, "cast", 2) + disc(None, None, 3, "steel", 0))
    p.box((46, 10, 37), (47, 12, 39), solid("steel", 0))
    p.cyl((47, 11, 38), 4, 1, solid("steel", 1), axis="x", cap=wheel())                  # handwheel
    p.box((44, 13, 42), (45, 18, 43), solid("steel", 2))                                 # lever
    d = m.part("dial", anim=anim("spin", (24, 0, 31), (0, 1, 0), "progress", scale=360))
    octagon(d, (24, 31), 26, 13, 16, bands("steel", [2, 1, 0], vertical=True), dial(6), solid("steel", 0))
    q = m.part("quill", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-4, wave="tri"))
    q.box((22, 23, 31), (26, 31, 35), solid("steel", 1), side=steel(True))
    q.box((20, 21, 29), (28, 23, 37), solid("cast", 1), side=matte("cast", 1))
    return m


def assembler2():
    """Tier 2, cabinet. The same C, now on a pressed-steel cabinet with a
    splash guard round the table, an electrical cabinet and a control station."""
    m = Model("assembling-machine-2", (3, 3), "none", pose={"progress": 0})
    p = m.part("body")
    p.box((1, 0, 1), (47, 8, 47), solid("graphite", 1), side=plinth())
    cab = sheet(B, mod=11) + hline(-1, "orange", 1)
    knob = px(9, 3, "steel", 2) + px(20, 3, "steel", 2) + px(31, 3, "steel", 2) + px(42, 3, "steel", 2)
    p.box((2, 8, 2), (46, 16, 46), solid(B, 1) + frame(B, 0, 1, 3), side=cab + knob,
          south=cab + knob + plate(2, 1, 2, 2), east=cab + louvre(-9, 2, 6, 4, B, 1, 0))

    def pane(f):
        """A splash-guard wall: enamel frame, tinted strip, a mullion every 10."""
        f.rect(0, 0, f.w, f.h, (B, 1))
        f.rect(0, 0, f.w, 1, (B, 2))
        f.rect(2, 1, f.w - 4, f.h - 2, ("glass", 1))
        f.rect(2, f.h - 2, f.w - 4, 1, ("glass", 0))
        for i in range(2, f.w - 2):
            if (i - 2) % 10 == 9:
                f.rect(i, 1, 1, f.h - 2, (B, 1))
            elif (i - 2) % 10 == 1:
                f.set(i, 1, ("glass", 2))
    g = Paint(pane)
    p.box((2, 16, 16), (4, 22, 46), solid(B, 2), side=g)                                 # guard: west, east, south
    p.box((44, 16, 16), (46, 22, 46), solid(B, 2), side=g)
    p.box((4, 16, 44), (44, 22, 46), solid(B, 2), side=g)
    col = sheet(B, mod=11)
    p.box((13, 16, 2), (35, 46, 16), deck(B, 1, B, 2), side=col,
          south=col + lamp(None, 15, 2, 1) + label(3, 19, 4, 3),
          north=col + door(4, 4, 14, 24, B, 0, "right") + louvre(7, 7, 8, 5, B, 1, 0))
    p.box((18, 32, 16), (30, 40, 28), deck(B, 1, B, 2), side=sheet(B, seam=False) + hline(-3, B, 0))   # overarm
    head = sheet(B, seam=False)
    p.box((16, 27, 28), (32, 44, 40), deck(B, 1, B, 2), side=head,
          south=head + window(2, 3, 12, 6, B, 2, lit=((8, 3, "lamp", 1), (9, 3, "lamp", 0))) + hline(11, B, 0) + rect(None, 13, 6, 1, "steel", 2),
          east=head + door(1, 2, 10, 12, B, 0, "left"))
    p.box((18, 44, 29), (30, 47, 39), grille("mgrey"), side=sheet("mgrey", seam=False) + hline(1, "mgrey", 0))   # motor cover
    box = sheet("mgrey", seam=False)
    p.box((35, 16, 2), (46, 36, 16), grille("mgrey"), side=box,
          east=box + door(1, 1, 12, 18, "mgrey", 0, "left") + louvre(4, 3, 7, 5, "mgrey", 2, 0) + tag(-5, 11),
          south=box + louvre(2, 3, 6, 3, "mgrey", 2, 0) + label(3, 9, 4, 3))
    tray = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("graphite", 1)), f.rect(0, 0, f.w, 1, ("graphite", 2)), [f.set(i, 0, ("steel", 0)) for i in range(2, f.w, 6)]))
    p.box((46, 14, 14), (47, 16, 46), solid("graphite", 2), side=tray)                    # conduit: station to cabinet
    p.box((46, 16, 14), (47, 22, 16), solid("graphite", 2), side=solid("graphite", 1))
    p.box((46, 16, 44), (47, 28, 46), solid("graphite", 2), side=solid("graphite", 1))
    p.box((44, 22, 44), (46, 28, 46), solid("mgrey", 1))                                  # station post
    con = solid("mgrey", 1) + rect(1, 1, 4, 4, "graphite", 0)
    p.box((40, 28, 43), (46, 34, 46), solid("mgrey", 2) + px(1, 1, "status", 2) + px(3, 1, "ivory", 2), side=matte("mgrey", 1),
          south=con + lamps(1, 1, vertical=True) + rect(3, 1, 2, 4, "ivory", 2) + px(3, 2, "cast", 1) + px(3, 4, "cast", 1))
    d = m.part("dial", anim=anim("spin", (24, 0, 31), (0, 1, 0), "progress", scale=360))
    octagon(d, (24, 31), 26, 16, 19, bands("steel", [2, 1, 0], vertical=True), dial(8), solid("steel", 0))
    q = m.part("turret", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-3, wave="tri"))
    q.box((22, 25, 32), (26, 28, 36), solid("steel", 1), side=steel(True))
    q.box((20, 23, 30), (28, 25, 38), solid("steel", 0), side=bands("steel", [1, 0], vertical=True))
    return m


def assembler3():
    """Tier 3, shell. The C is enclosed: a glazed cab with a sloped brow fills
    the throat; white service housings, blue process doors and roofs."""
    m = Model("assembling-machine-3", (3, 3), "none")
    p = m.part("body")
    p.box((4, 0, 4), (44, 7, 44), solid("graphite", 1), side=plinth("graphite", 1))
    p.box((1, 7, 1), (47, 8, 47), solid("ice", 0), only=SIDES, glow=True)                 # line of light under the body

    def front(f):
        """South face of the cab: white service panels flank two blue door leaves."""
        f.rect(0, 0, f.w, f.h, ("shell", 1))
        f.rect(0, f.h - 2, f.w, 2, ("shell", 0))
        f.rect(8, 0, 30, f.h, ("graphite", 0))                    # the door recess
    side = shell(B, gap=0) + rect(0, 0, 3, 10, "shell", 1) + rect(-1, 0, 3, 10, "shell", 1) + rect(0, -1, 3, 2, "shell", 0) + rect(-1, -1, 3, 2, "shell", 0)
    p.box((1, 8, 16), (47, 18, 47), solid(B, 1), side=side, south=Paint(front) + plate(1, 2, 3, 3))

    def leaf(lit, handle):
        """A sliding door leaf: enamel skin, a tinted pane, something lit behind it."""
        def fn(f):
            f.rect(0, 0, f.w, f.h, (B, 1))
            f.rect(0, 0, f.w, 1, (B, 2))
            f.rect(0, f.h - 2, f.w, 2, (B, 0))
            f.rect(1, 1, f.w - 2, 5, ("glass", 1))
            f.rect(1, 5, f.w - 2, 1, ("glass", 0))
            f.set(2, 2, ("glass", 2))
            f.set(3, 1, ("glass", 3))
            for i, t in lit:
                f.set(i, 4, ("ice", t, 1))
            f.rect(handle, 2, 1, 4, ("steel", 2))
        return Paint(fn)
    p.box((10, 9, 47), (24, 18, 48), solid(B, 1), south=leaf(((5, 0), (6, 1)), 12))
    p.box((24, 9, 47), (38, 18, 48), solid(B, 0), south=leaf(((8, 0),), 1), west=solid(B, 0))
    ex = shell(gap=0, band=False)
    p.box((3, 24, 19), (11, 29, 29), grille("graphite"), side=ex + hline(-1, "mgrey", 0), south=ex + emit(px(1, 1, "status", 0)) + label(-2, 1, 3, 2, 0))   # mist extractor
    p.box((5, 24, 16), (9, 27, 19), solid("shell", 1), side=ex)
    strip = solid(B, 1) + hline(0, B, 2) + rect(2, 1, 21, 4, "shell", 1) + rect(3, 2, 19, 2, "glass", 1) + px(4, 2, "glass", 3)
    p.box((1, 18, 16), (47, 24, 41), deck(B, 1, "shell", 2), side=solid(B, 1), east=strip, west=strip)

    def brow(f):
        """Sloped glass over the doors: white frame, tinted panes, work light behind."""
        f.rect(0, 0, f.w, f.h, ("glass", 1))
        f.rect(0, 0, f.w, 1, ("shell", 2))
        f.rect(0, f.h - 1, f.w, 1, ("shell", 1))
        for x0 in (0, 22, f.w - 3):
            f.rect(x0, 0, 3 if x0 != 22 else 2, f.h, ("shell", 1))
        for x0 in (4, 25):
            f.set(x0, 3, ("glass", 2))
            f.set(x0 + 1, 2, ("glass", 3))
            f.set(x0 + 2, 1, ("glass", 2))
        for x0, t in ((12, 0), (13, 1), (14, 0), (31, 0), (32, 1)):
            f.set(x0, f.h - 3, ("ice", t, 1))
    slope(p, 1, 47, (24, 41), (18, 47), 2, solid("shell", 1), up=Paint(brow))
    sh = shell()
    p.box((1, 8, 2), (13, 24, 16), deck(B, 1, "shell", 2), side=sh, west=sh + door(2, 3, 10, 12, "mgrey", 0, "left"))        # west flank
    p.box((35, 8, 2), (47, 32, 16), grille("graphite"), side=sh,                                                           # east flank: electrical
          east=sh + louvre(3, 3, 8, 5, "graphite", 2, 0) + door(1, 10, 12, 13, "mgrey", 0, "left") + label(8, 12, 4, 3),
          south=sh + louvre(2, 2, 8, 3, "graphite", 2, 0))
    p.box((13, 8, 2), (35, 46, 16), deck(B, 1, "shell", 2), side=sh,                                                         # column cowl
          north=sh + door(4, 14, 14, 22, "mgrey", 0, "right") + louvre(6, 4, 10, 5, "graphite", 2, 0),
          east=sh + louvre(3, 3, 8, 5, "graphite", 2, 0), west=sh + louvre(3, 3, 8, 5, "graphite", 2, 0))
    hs = shell(gap=0, band=False)
    p.box((18, 24, 16), (30, 38, 28), deck(B, 1, "shell", 2), side=hs + hline(-1, "mgrey", 0))                              # spindle housing
    p.box((16, 24, 28), (32, 42, 40), deck(B, 1, "shell", 2) + emit(rect(None, 3, 10, 3, "ice", 0)), side=hs,
          south=hs + rect(0, 5, 16, 3, B, 1) + emit(rect(None, 2, 8, 1, "ice", 0)) + window(None, 10, 8, 6, "mgrey", 0, lit=((3, 3, "ice", 0), (4, 3, "ice", 1))),
          east=hs + rect(0, 5, 12, 3, B, 1), west=hs + rect(0, 5, 12, 3, B, 1))
    light = Paint(lambda f: [f.rect(0, 2 * i, f.w, 2, t) for i, t in enumerate((("status", 0, 1), ("yellow", 0), ("red", 0)))])
    p.box((32, 46, 12), (34, 52, 14), solid("graphite", 1), side=light)                   # stack light
    p.box((39, 10, 47), (45, 17, 48), solid("graphite", 1), south=solid("graphite", 2) + screen(1, 1, 4, 5, (2, 4)))   # screen panel
    return m


# ---- furnaces: a squat block, a hood over the mouth, a stack rising from the hood ----
def stone_furnace():
    """Tier 1, cast. Dressed stone bound in iron, an enamelled iron top plate,
    an arched cast mouth with a fire behind bars, a stout sooted stack."""
    m = Model("stone-furnace", (2, 2), "none")
    p = m.part("body")
    p.box((8, 0, 28), (24, 1, 32), solid("stone", 0))                                    # ash apron
    angle = rect(0, 0, 2, 99, "cast", 1) + rect(-1, 0, 2, 99, "cast", 1) + px(0, 2, "cast", 2) + px(-1, 2, "cast", 2) + px(0, -3, "cast", 2) + px(-1, -3, "cast", 2)
    lower = ashlar(8, 14, 3) + angle
    p.box((2, 0, 2), (30, 8, 28), solid("stone", 1), side=lower, north=lower + rect(None, 1, 8, 6, "cast", 1) + rect(None, 2, 6, 4, "cast", 0) + px(None, 4, "steel", 1))
    upper = ashlar(10, 12, 6) + hline(4, "cast", 1) + angle
    p.box((4, 8, 4), (28, 18, 26), solid("stone", 1), side=upper)
    edge = Paint(lambda f: (f.rect(0, 0, f.w, 1, ("red", 2)), f.rect(0, 1, f.w, 1, ("ivory", 2))))
    p.box((4, 18, 4), (28, 20, 26), castdeck("red") + bolts("cast", 1, 1), side=edge)     # top plate, ivory coach line
    p.cyl((16, 20, 10), 4, 1, solid("cast", 1), cap=solid("cast", 1) + disc(None, None, 4, "steel", 0, hole=2))   # charging lid
    mouth = cast("red") + fire(3, 3, 8, 9, bars=3) + bolts("cast", 0, 1) + rect(5, 1, 4, 2, "cast", 1) + px(4, 2, "cast", 1) + px(9, 2, "cast", 1) + px(1, -1, "cast", 0) + px(-3, -1, "cast", 0)   # soot over the mouth, two chips at the foot
    p.box((9, 1, 28), (23, 14, 30), castdeck("red"), side=cast("red"), south=mouth)       # door frame
    p.box((8, 3, 30), (9, 12, 32), solid("cast", 1), west=cast("cast") + px(1, 4, "steel", 1), east=solid("cast", 0))   # door leaf, open
    slope(p, 8, 24, (20, 26), (14, 31), 2, cast("red"), up=cast("red") + hline(2, "cast", 1) + hline(-2, "red", 0), down=solid("cast", 0))   # hood
    p.cyl((16, 20, 21), 5, 12, solid("red", 1), side=cast("red"))                         # stack
    p.cyl((16, 32, 21), 6, 2, solid("cast", 2), side=matte("cast", 1))
    soot = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("cast", 1)), f.rect(0, 0, f.w, 5, ("cast", 0))))
    p.cyl((16, 34, 21), 5, 10, solid("cast", 0), side=soot)
    p.cyl((16, 44, 21), 6, 2, solid("cast", 1), side=matte("cast", 1), cap=solid("cast", 1) + disc(None, None, 8, "cast", 0) + emit(disc(None, None, 4, "fire", 0)))   # embers down the flue
    return m


def electric_furnace():
    """Tier 3, shell. A sealed, insulated chamber: heat shows only through a
    sight slit and when the lift door rises in its goalpost."""
    m = Model("electric-furnace", (3, 3), "none")
    p = m.part("body")
    p.box((5, 0, 5), (43, 7, 44), solid("graphite", 1), side=plinth("graphite", 1))
    p.box((2, 7, 2), (46, 8, 45), solid("ice", 0), only=SIDES, glow=True)

    def quilt(f):
        """Insulated panels: four large quilts per face, graphite corner frames."""
        f.rect(0, 0, f.w, f.h, ("red", 1))
        f.rect(0, 0, f.w, 1, ("red", 2))
        f.rect(0, f.h - 1, f.w, 1, ("red", 0))
        f.rect(0, f.h // 2, f.w, 1, ("red", 0))
        f.rect(0, f.h // 2 + 1, f.w, 1, ("red", 2))
        f.rect(f.w // 2, 0, 1, f.h, ("red", 0))
        f.rect(0, 0, 2, f.h, ("graphite", 1))
        f.rect(f.w - 2, 0, 2, f.h, ("graphite", 1))
    q = Paint(quilt)
    p.box((2, 8, 2), (36, 28, 40), deck("red", 1, "shell", 2), side=q,
          south=q + rect(9, 1, 16, 17, "graphite", 0) + fire(10, 2, 14, 16, arch=False))
    sh = shell(gap=19)
    p.box((36, 8, 2), (46, 32, 40), grille("graphite"), side=sh,                            # service cabinet
          east=sh + louvre(3, 3, 12, 5, "graphite", 2, 0) + louvre(22, 3, 12, 5, "graphite", 2, 0) + door(1, 10, 17, 13, "mgrey", 0, "right") + door(20, 10, 17, 13, "mgrey", 0, "left") + label(24, 12, 4, 3),
          south=shell(gap=0) + screen(2, 3, 6, 5, (2, 3, 1, 4), hot="fire") + lamps(2, 10) + plate(2, 13, 3, 3))
    p.box((10, 8, 40), (28, 10, 45), solid("graphite", 2), side=matte("graphite", 1))       # sill
    post = matte("graphite", 1)
    p.box((9, 8, 41), (12, 40, 44), solid("graphite", 1), side=post, east=post + vline(1, "steel", 0))     # goalpost
    p.box((26, 8, 41), (29, 40, 44), solid("graphite", 1), side=post, west=post + vline(1, "steel", 0))
    hd = shell(gap=0, band=False)
    p.box((8, 36, 40), (30, 40, 45), solid("shell", 1), side=hd, south=hd + emit(rect(None, 2, 12, 1, "ice", 0)))   # header
    p.box((10, 28, 30), (28, 34, 40), deck("red", 1, "shell", 2), side=hd)                  # hood
    slope(p, 10, 28, (28, 24), (34, 30), 2, solid("shell", 1), up=shell(gap=0, band=False))
    ring = hd + hline(6, "mgrey", 0) + hline(14, "mgrey", 0)
    p.cyl((19, 34, 35), 5, 22, solid("shell", 1), side=ring)                                # stack
    p.cyl((19, 56, 35), 6, 2, solid("graphite", 1), side=matte("graphite", 1), cap=solid("graphite", 1) + disc(None, None, 8, "graphite", 0))
    duct = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("graphite", 1)), [f.set(i, 0, ("graphite", 3)) for i in range(2, f.w, 4)]))
    for z in (6, 12, 18):                                                                  # bus ducts to terminal caps
        p.box((8, 28, z), (36, 30, z + 2), duct, side=matte("graphite", 1))
        p.box((6, 28, z - 1), (10, 31, z + 3), solid("porcelain", 1), side=ribs("porcelain", [1, 0], vertical=True))
    d = m.part("door", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=12, wave="tri"))
    face = solid("graphite", 2) + frame("graphite", 3, 1) + rect(2, 4, 10, 4, "graphite", 0) + fire(3, 5, 8, 2, arch=False) + rect(3, 11, 8, 1, "steel", 1) + tag(-4, -4)
    d.box((12, 10, 41), (26, 26, 43), solid("graphite", 2), side=matte("graphite", 2), south=face)
    return m


# ---- mining drill ---------------------------------------------------------------------
def drill():
    """A skid drill rig: derrick on an open base, kelly, travelling rotary head."""
    m = Model("electric-mining-drill", (3, 3), "none")
    p = m.part("body")
    skid = matte("graphite", 1) + px(2, 1, "steel", 0) + px(-3, 1, "steel", 0)
    top = solid("graphite", 2)
    p.box((2, 0, 2), (6, 4, 46), top, side=skid)                                           # skid ring
    p.box((42, 0, 2), (46, 4, 46), top, side=skid)
    p.box((6, 0, 2), (42, 4, 6), top, side=skid)
    p.box((6, 0, 42), (42, 4, 46), top, side=skid, south=skid + tag(4, 0))
    p.box((16, 0, 16), (32, 2, 32), solid("cast", 1) + disc(None, None, 12, "cast", 2) + disc(None, None, 8, "cast", 0), side=matte("cast", 1))   # collar and bore
    leg = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("yellow", 1)), [f.rect(0, j, f.w, 1, ("yellow", 0)) for j in (0, 13, 27, f.h - 1)], [f.set(1, j, ("cast", 1)) for j in (1, 12, 14, 26, 28, f.h - 2) if f.w == 3]))
    for sx in (0, 1):
        for sz in (0, 1):
            beam(p, (4.5 + 39 * sx, 4, 4.5 + 39 * sz), (17.5 + 13 * sx, 44, 17.5 + 13 * sz), 3, 3, leg)
    girt = solid("yellow", 1)
    for y, lo, hi in ((16, 8, 40), (30, 13, 35)):                                           # girts
        p.box((lo, y - 1, lo - 1), (hi, y + 1, lo + 1), girt, side=solid("yellow", 0))
        p.box((lo, y - 1, hi - 1), (hi, y + 1, hi + 1), girt, side=solid("yellow", 0))
        p.box((lo - 1, y - 1, lo), (lo + 1, y + 1, hi), girt, side=solid("yellow", 0))
        p.box((hi - 1, y - 1, lo), (hi + 1, y + 1, hi), girt, side=solid("yellow", 0))
    for a, b in (((9, 16, 40), (34, 30, 35)), ((40, 16, 39), (35, 30, 14)), ((39, 16, 8), (14, 30, 13)), ((8, 16, 9), (13, 30, 34))):
        beam(p, a, b, 1, 1, solid("yellow", 0))                                             # one diagonal per side
    crown = solid("yellow", 1) + hline(0, "yellow", 2) + hline(-1, "yellow", 0)
    p.box((16, 44, 16), (32, 47, 32), castdeck("yellow") + rect(None, None, 6, 6, "mgrey", 1) + rect(None, None, 2, 2, "steel", 0), side=crown)
    for a, b in (((17, 2, 17), (31, 16, 18)), ((17, 2, 30), (31, 16, 31)), ((17, 2, 18), (18, 16, 30)), ((30, 2, 18), (31, 16, 30))):
        p.box(a, b, solid("yellow", 1), side=mesh())                                        # guard cage
    slope(p, 19, 29, (3, 1), (13, 17), 2, solid("graphite", 1), up=solid("graphite", 2) + vline(0, "yellow", 1) + vline(-1, "yellow", 1) + hline(0, "steel", 2))   # chute, north
    box = sheet("mgrey", seam=False) + hline(-1, "orange", 1)
    p.box((26, 4, 40), (36, 14, 46), grille("mgrey"), side=box,
          south=box + plate(1, 1, 2, 2) + lamps(-2, 1, vertical=True) + louvre(6, 5, 3, 3, "mgrey", 2, 0), east=box + door(1, 1, 4, 7, "mgrey", 0, None))
    k = m.part("kelly", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=720))
    k.cyl((24, 1, 24), 2, 43, solid("steel", 1), side=steel(True, (0, 1, 2, 1)) + Paint(lambda f: [f.set(i, j, ("steel", 0)) for j in range(f.h // 2, f.h) for i in range(f.w) if (i + j) % 4 == 0]))
    h = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-8, wave="tri"))
    hs = sheet("yellow", seam=False)
    h.box((18, 30, 18), (30, 38, 30), deck("yellow", 1, "yellow", 2) + rect(None, None, 6, 6, "mgrey", 1), side=hs,
          south=hs + rect(2, 1, 8, 6, "mgrey", 1) + louvre(3, 2, 6, 3, "mgrey", 2, 0) + px(3, 6, "steel", 2) + px(8, 6, "steel", 2),
          east=hs + rect(2, 1, 8, 6, "mgrey", 1) + disc(4, 2, 4, "steel", 0))
    return m


# ---- lab: a lantern ----------------------------------------------------------------------
def lab():
    """A cleanroom pavilion: a thick white roof slab floating over a lit glass
    room on a narrow dark base, with a clerestory lantern. The newest thing on site."""
    m = Model("lab", (3, 3), "none")
    p = m.part("body")
    p.box((9, 0, 9), (39, 6, 39), solid("graphite", 1), side=plinth("graphite", 1))
    slab = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("shell", 1)), f.rect(0, 0, f.w, 1, ("shell", 2)), f.rect(0, f.h - 1, f.w, 1, ("ice", 0, 1))))
    p.box((3, 6, 3), (45, 9, 45), solid("shell", 1), side=slab)                             # floor slab, light on its lower edge
    wall = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("litglass", 1)), f.rect(0, f.h - 3, f.w, 3, ("shell", 1)), f.rect(0, f.h - 3, f.w, 1, ("shell", 2))))

    def bays(a, b):
        return wall + litpane(3, 2, 14, 16, a) + litpane(19, 2, 12, 16, b)
    p.box((7, 9, 7), (41, 30, 36), NOP, side=wall, north=bays(0, 1), east=wall + litpane(3, 2, 14, 16, 1) + litpane(19, 2, 9, 16, 0),
          west=wall + litpane(1, 2, 14, 16, 0) + litpane(17, 2, 11, 16, 1),
          south=wall + emit(rect(3, 6, 12, 12, "litglass", 2)) + emit(rect(5, 8, 8, 1, "ice", 1)))   # the glowing back wall of the sample port
    port = solid("graphite", 1)
    p.box((7, 9, 36), (10, 30, 41), NOP, side=wall, east=port)                              # south strip round the sample port
    p.box((22, 9, 36), (41, 30, 41), NOP, side=wall, west=port, south=wall + litpane(11, 2, 7, 16, 1),
          east=wall)
    p.box((10, 24, 36), (22, 30, 41), solid("graphite", 0), side=wall, down=solid("graphite", 2))
    p.box((10, 9, 36), (22, 12, 41), solid("graphite", 2), side=wall)
    post = shell(gap=0, band=False)
    for x in (6, 39):                                                                       # corner posts
        for z in (6, 39):
            p.box((x, 9, z), (x + 3, 30, z + 3), NOP, side=post)
    p.box((23, 9, 6), (25, 30, 7), NOP, side=post)                                          # mullions
    p.box((22, 9, 41), (24, 30, 42), NOP, side=post)
    p.box((6, 9, 23), (7, 30, 25), NOP, side=post)
    p.box((41, 9, 23), (42, 30, 25), NOP, side=post)
    lock = solid("graphite", 1) + frame("graphite", 2, 1) + rect(2, 3, 2, 7, "glass", 1) + px(2, 3, "glass", 3) + emit(px(-3, 9, "status", 0)) + rect(-3, 8, 1, 1, "graphite", 3)
    p.box((28, 9, 41), (37, 26, 42), solid("graphite", 1), south=lock)                      # airlock door
    eave = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("shell", 1)), f.rect(0, 0, f.w, 1, ("shell", 2)), f.rect(0, f.h - 1, f.w, 1, ("shell", 0))))
    roof = solid("shell", 1) + frame("shell", 2, 1) + vline(23, "mgrey", 0) + hline(23, "mgrey", 0)
    p.box((1, 30, 1), (47, 36, 47), roof, side=eave, down=solid("shell", 0) + emit(frame("ice", 0, 1, 5)))   # roof slab; cove light under the eaves
    lan = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("litglass", 1)), f.rect(0, 0, f.w, 2, ("litglass", 2, 1)), f.rect(0, 0, 2, f.h, ("shell", 1)),
                           f.rect(f.w - 2, 0, 2, f.h, ("shell", 1)), f.rect(f.w // 2 - 1, 0, 2, f.h, ("shell", 1)), f.rect(0, f.h - 1, f.w, 1, ("shell", 0))))
    p.box((15, 36, 15), (33, 43, 33), NOP, side=lan)                                        # clerestory lantern
    cap = solid("shell", 1) + frame("shell", 2, 1) + rect(None, None, 14, 14, "graphite", 1) + emit(rect(None, None, 10, 10, "ice", 0)) + emit(rect(None, None, 4, 4, "ice", 1))
    p.box((13, 43, 13), (35, 45, 35), cap, side=eave, down=solid("shell", 0))
    p.box((4, 36, 4), (12, 40, 14), grille("graphite"), side=shell(gap=0, band=False) + hline(-1, "shell", 0))   # fan-filter unit
    duct = solid("shell", 1) + frame("shell", 2, 1)
    p.box((12, 36, 7), (20, 38, 10), duct, side=matte("shell", 1) + hline(-1, "shell", 0))                      # its duct to the lantern
    p.box((17, 36, 10), (20, 38, 15), duct, side=matte("shell", 1) + hline(-1, "shell", 0))
    p.box((40, 36, 6), (42, 38, 8), solid("graphite", 2), side=matte("graphite", 1))        # sensor mast
    p.box((41, 38, 7), (42, 49, 8), solid("graphite", 1))
    p.box((40, 44, 7), (43, 45, 8), solid("graphite", 2))
    m.part("tip").box((41, 49, 7), (42, 50, 8), solid("ice", 1), glow=True)
    c = m.part("carousel", anim=anim("spin", (16, 0, 39), (0, 1, 0), "work", scale=360))
    c.cyl((16, 12, 39), 3, 1, solid("steel", 1), cap=solid("steel", 1) + disc(None, None, 2, "steel", 2))
    for i, (x, z) in enumerate(((14, 37), (17, 37), (14, 40), (17, 40))):
        c.box((x, 13, z), (x + 1, 16, z + 1), solid("ice" if i % 3 else "lamp", 1), glow=True)   # sample vials
    return m


# ---- chemical plant ----------------------------------------------------------------------
def chemical_plant():
    """A skid-mounted pilot plant: jacketed reactor with agitator, a tall lagged
    column, a shell-and-tube exchanger, pump, cabinet, and the pipes between."""
    m = Model("chemical-plant", (3, 3), "none")
    p = m.part("body")
    G = "green"
    sk = plinth("graphite", 1) + hline(0, "orange", 1)
    tread = solid(G, 1) + frame(G, 2, 1) + Paint(lambda f: [f.set(i, j, (G, 0)) for j in range(2, f.h - 2, 4) for i in range(2 + (j // 4 % 2) * 2, f.w - 2, 4)])
    p.box((1, 0, 1), (47, 4, 47), NOP, side=sk, south=sk + plate(20, 0, 0, 0))
    p.box((1, 4, 1), (47, 5, 47), tread, side=solid(G, 2))                                   # chequer-plate deck
    fr = solid(G, 1)
    for x in (1, 45):
        for z in (1, 45):
            p.box((x, 5, z), (x + 2, 26, z + 2), fr, side=solid(G, 1) + hline(0, G, 2))
    p.box((3, 24, 1), (45, 26, 3), solid(G, 2), side=fr)                                      # ring beam
    p.box((3, 24, 45), (45, 26, 47), solid(G, 2), side=fr)
    p.box((1, 24, 3), (3, 26, 45), solid(G, 2), side=fr)
    p.box((45, 24, 3), (47, 26, 45), solid(G, 2), side=fr)
    # reactor, south-west: jacket, bands, sight glass, head, agitator drive
    jacket = Paint(lambda f: (f.rect(0, 0, f.w, f.h, (G, 1)), f.rect(0, 0, f.w, 1, (G, 2)), f.rect(0, 6, f.w, 1, ("steel", 1)), f.rect(0, 16, f.w, 1, ("steel", 1)),
                              f.rect(0, f.h - 2, f.w, 2, (G, 0))))
    drum(p, (15, 5, 33), 11, 23, solid("steel", 0), n=5, side=jacket)
    p.box((14, 9, 44), (16, 19, 45), NOP, south=solid("graphite", 2) + rect(None, 1, 1, 8, "litglass", 2) + emit(rect(None, 5, 1, 4, "status", 0)), only=("south", "east", "west", "up"),
          east=solid("graphite", 1), west=solid("graphite", 1), up=solid("graphite", 2))        # sight glass
    p.cyl((15, 28, 33), 8, 2, solid("steel", 1), side=bands("steel", [2, 0], vertical=True))
    p.cyl((15, 30, 33), 5, 2, solid("steel", 2), side=bands("steel", [2, 1], vertical=True))
    for x in (12, 17):
        for z in (30, 35):
            p.box((x, 32, z), (x + 1, 35, z + 1), solid("yellow", 1))                         # coupling guard posts
    gb = sheet("mgrey", seam=False)
    p.box((12, 35, 30), (18, 39, 36), solid("mgrey", 2), side=gb + px(None, 1, "steel", 2))   # gearbox
    p.cyl((15, 39, 33), 2, 6, solid("mgrey", 2), side=ribs("mgrey", [1, 0]))                 # motor
    # column, north-east: lagged, banded, portholes, landing
    lag = Paint(lambda f: (cladding("galv", 5)(f), [f.rect(0, r, f.w, 2, (G, 1)) for r in range(8, f.h, 12)]))
    col = lag
    p.cyl((37, 5, 11), 5, 49, solid("galv", 1), side=col)
    p.cyl((37, 54, 11), 4, 2, solid("steel", 1), side=matte("steel", 0))
    p.box((36, 14, 16), (38, 44, 17), NOP, south=Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("yellow", 1)), [f.rect(0, j, f.w, 1, ("graphite", 1)) for j in range(1, f.h, 3)])), only=("south",))   # ladder
    for y in (20, 30, 48):
        p.box((40, y, 15), (41, y + 1, 16), solid("lamp", 1), glow=True)                      # portholes
    grate = solid(G, 1) + frame(G, 2, 1)
    p.box((29, 40, 3), (45, 41, 19), grate, side=solid(G, 0))                                 # landing
    for a, b in (((29, 44, 18), (45, 45, 19)), ((44, 44, 3), (45, 45, 18)), ((29, 41, 18), (30, 44, 19)), ((44, 41, 18), (45, 44, 19)), ((44, 41, 3), (45, 44, 4))):
        p.box(a, b, solid("yellow", 1))                                                       # handrail
    # exchanger, south-east
    p.cyl((38, 12, 24), 4, 20, solid("galv", 1), axis="z", side=lagged())
    bon = solid(G, 1) + frame(G, 2, 1) + disc(None, None, 4, G, 0)
    p.cyl((38, 12, 22), 5, 2, solid(G, 1), axis="z", cap=bon, side=solid(G, 1))
    p.cyl((38, 12, 44), 5, 2, solid(G, 1), axis="z", cap=bon, side=solid(G, 1))
    p.box((36, 5, 28), (40, 8, 30), matte("graphite", 1))
    p.box((36, 5, 38), (40, 8, 40), matte("graphite", 1))
    # cabinet and pump, north-west; pedestal on the south edge
    cb = sheet("mgrey", seam=False)
    p.box((16, 5, 4), (26, 23, 12), grille("mgrey"), side=cb, south=cb + door(1, 1, 8, 16, "mgrey", 0, "right") + lamps(2, 3, vertical=True) + label(4, 3, 4, 3) + louvre(2, 11, 6, 4, "mgrey", 2, 0),
          east=cb + louvre(1, 2, 6, 5, "mgrey", 2, 0))
    p.box((5, 5, 3), (11, 11, 6), solid("steel", 1), side=matte("steel", 0), south=solid("steel", 0) + disc(None, None, 4, "steel", 1))     # pump
    p.cyl((8, 8, 6), 2, 8, solid("mgrey", 1), axis="z", side=ribs("mgrey", [1, 0]), cap=solid("mgrey", 0))
    pd = sheet("mgrey", seam=False)
    p.box((28, 5, 42), (32, 15, 46), solid("mgrey", 1), side=pd)
    p.box((27, 15, 42), (33, 19, 46), solid("mgrey", 2) + px(1, 1, "status", 2) + px(3, 1, "ivory", 2), side=matte("mgrey", 1),
          south=solid("mgrey", 1) + rect(1, 0, 4, 4, "graphite", 0) + lamps(1, 0, vertical=True) + rect(3, 1, 2, 2, "ivory", 2))
    # pipe runs, right angles only
    pv = bands("galv", [1, 2, 0])
    ph = lagged()
    p.box((37, 16, 26), (39, 30, 28), solid("galv", 1), side=pv)
    p.box((37, 28, 16), (39, 30, 26), bands("galv", [1, 2]), side=ph)
    p.box((26, 11, 32), (34, 13, 34), bands("galv", [1, 2], vertical=True), side=ph)
    p.box((34, 10, 31), (35, 14, 35), solid("graphite", 2))                                   # flange on the exchanger
    p.box((11, 7, 4), (16, 9, 6), solid("galv", 2), side=ph)                                  # pump discharge to the cabinet side
    fl = solid("graphite", 2) + bolts("steel", 1, 1)
    for x in (5, 37):                                                                         # ports: x 8 and x 40, north and south
        p.box((x, 5, 1), (x + 6, 9, 4), bands("galv", [1, 2, 2, 2, 2, 1]), side=ph)
        p.box((x, 5, 44), (x + 6, 9, 47), bands("galv", [1, 2, 2, 2, 2, 1]), side=ph)
        p.box((x - 1, 2, 0), (x + 7, 10, 1), solid("graphite", 2), north=fl, south=fl)
        p.box((x - 1, 2, 47), (x + 7, 10, 48), solid("graphite", 2), north=fl, south=fl)
    c = m.part("coupling", anim=anim("spin", (15, 0, 33), (0, 1, 0), "work", scale=720))
    c.box((13, 32, 31), (17, 35, 35), solid("steel", 1), side=bands("steel", [0, 2, 1, 0]))
    return m


def models():
    return [assembler1(), assembler2(), assembler3(), stone_furnace(), electric_furnace(), drill(), lab(), chemical_plant()]
