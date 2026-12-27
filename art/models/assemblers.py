"""Assemblers: an enclosed press on a poured pad. The ram works in an I-beam
frame on the roof, cooled by one, two or three shrouded fans by tier; higher
tiers add exhausts and a transformer."""
from tp_art import paint as P
from tp_art.kit import DARK, DECK, FIT, HULL, SLATE, STEEL, band, beam, dial, door, flange, lamp, loom, painted, slot, stack
from tp_art.model import Model, anim

FANS = {1: [(13, 34, 7)], 2: [(13, 34, 7), (35, 34, 7)], 3: [(13, 35, 7), (35, 35, 7), (35, 13, 7)]}
SKIN = {1: "iron", 2: "olive", 3: "sage"}


def assembler(tier):
    m = Model("assembling-machine-%d" % tier, (3, 3), "fluid_ports")
    b = m.part("body")
    skin = painted(SKIN[tier])
    b.box((0, 0, 0), (48, 2, 48), P.ashlar(), up=P.ashlar())
    b.box((2, 2, 2), (46, 8, 46), STEEL)
    slot(b, 3, 3, 45, 45)
    b.box((3, 16, 3), (45, 30, 45), skin, up=DECK,
          south=skin + door(4, 3, 10, 11) + P.vent(None, 5, 12, 7) + dial(-4, 4) + dial(-4, 9),
          east=skin + P.vent(5, 5, 14, 7) + door(-5, 3, 9, 11), west=skin + door(5, 3, 9, 11) + P.vent(-5, 5, 14, 7),
          north=skin + P.vent(None, 5, 20, 7))
    band(b, 3, 3, 45, 45, 17, tier)
    for x in (1, 44):                                   # corner posts, outside the shell
        for z in (1, 44):
            beam(b, (x, 2, z), (x + 3, 32, z + 3))
    ports = m.part("ports", shapes=[1])
    flange(ports, "north", 24, 0)
    flange(ports, "south", 24, 48)
    # press frame, back half of the roof
    f = b
    x0, x1 = (8, 40) if tier < 3 else (4, 24)
    c = (x0 + x1) // 2
    for x in (x0, x1 - 4):
        beam(f, (x, 30, 10), (x + 4, 43, 18))
    f.box((x0 - 1, 43, 9), (x1 + 1, 48, 19), STEEL + P.rivets(), up=STEEL + P.panel(None, None, 10, 6, "gun", 1))
    f.box((x0, 44, 8), (x1, 47, 9), P.enamel(tier))
    f.box((c - 7, 30, 8), (c + 7, 33, 20), DARK)
    r = m.part("ram", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=4, rate=1.5, wave="tri"))
    r.box((c - 3, 38, 11), (c + 3, 43, 17), P.solid("worn", 2)), r.box((c - 5, 37, 10), (c + 5, 39, 18), P.plate("gun", seam=0))
    for i, (x, z, s) in enumerate(FANS[tier]):
        m.rotor("fan%d" % i, x, 31, z, s, 3, way=1 if i % 2 else -1, speed=420)
    if tier == 1:
        b.box((26, 30, 27), (43, 37, 42), DARK + P.vent(None, 2, 11, 4), up=SLATE)       # drive motor
        loom(b, [(26, 32, 31), (22, 32, 31)])
    if tier > 1:
        stack(b, 40, 22, 4, 30, 46)
    if tier == 3:
        stack(b, 34, 22, 4, 30, 42)
        b.box((22, 30, 24), (27, 36, 44), P.fins("gun", True), up=DARK)
    lamp(b, 23, 30, 43) if tier < 3 else lamp(b, 42, 30, 27)
    return m


def models():
    return [assembler(t) for t in (1, 2, 3)]
