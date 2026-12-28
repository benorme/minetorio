"""Laser turret B: two solid-state slab lasers side by side in one armoured case.
Each looks out of a deep square mouth with one bright bar of light standing in it;
their heat sinks stand in two banks along the top."""
from kit import anim
from kit.paint import Paint
from mount import ALL, D, T, bolts, cable, fill, lit, turret
from painters import box, frame, hseam, louvre, shade

Z = -9                                         # the mouths


def head(m, g):
    side = D + frame("drab", .35, 1) + hseam(5)
    g.box((17, 42, 16), (47, 65, 50), side, only=ALL, down=fill("drab", -1), up=fill("graphite", .4) + frame("drab", .4, 2),
          north=fill("graphite", .6) + frame("drab", .3, 2),
          south=D + frame("drab", .5, 2) + box(None, 4, 14, 14, "graphite", 1) + louvre(None, 5, 12, 12))
    for x0, x1, out in ((16, 30, "west"), (34, 48, "east")):
        flank = D + shade(0, 0, 60, 1, .7) + shade(0, -1, 60, 1, -.9) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6)
        flank += Paint(lambda f, o=out: [f.rect(8 + 4 * k if o == "west" else f.w - 10 - 4 * k, 6, 2, 8, T("ink", 0)) for k in range(3)] and None)     # vents behind the mouth
        lip = box(0, 0, 4, 40, "graphite", 1.8) if out == "west" else box(-1, 0, 4, 40, "graphite", 1.8)
        g.box((x0, 44, Z), (x1, 63, 16), fill("drab", -.6), only=("up", "down", "east", "west"), solid=False, **{out: flank + lip},
              up=fill("drab", .4) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6) + box(0, 0, 40, 4, "graphite", 2))

        def mouth(f):
            fill("graphite", 1.8)(f)
            frame("graphite", 2.2, 1)(f)
            f.rect(3, 3, f.w - 6, f.h - 6, None)
        g.box((x0, 44, Z), (x1, 63, Z + 1), None, north=Paint(mouth), solid=False)
        # the bore, seen from inside, and the slit at the back of it
        bore = fill("graphite", -.6)
        a, b = x0 + 3, x1 - 3
        g.box((a - 1, 47, Z), (a, 60, Z + 5), None, east=bore, solid=False).raw = True
        g.box((b, 47, Z), (b + 1, 60, Z + 5), None, west=bore, solid=False).raw = True
        g.box((a, 46, Z), (b, 47, Z + 5), None, up=bore, solid=False).raw = True
        g.box((a, 60, Z), (b, 61, Z + 5), None, down=bore, solid=False).raw = True

        g.box((a, 47, Z + 4), (b, 60, Z + 5), None, north=fill("ink", 0) + box(None, None, 6, 11, "cold", 1), solid=False).raw = True
        g.box((a + 3, 48, Z + 1), (b - 3, 59, Z + 4), None, north=lit(6), east=lit(4), west=lit(4), solid=False)
        # heat sink
        for x in range(x0 + 2, x1 - 1, 4):
            g.box((x, 65, 18), (x + 2, 71, 48), fill("graphite", 1.7) + shade(0, 0, 60, 1, .9) + shade(0, -2, 60, 2, -1), only=FIN, up=fill("graphite", 2.4))
    g.box((30, 49, 2), (34, 58, 16), fill("graphite", 1.2), only=("up", "north", "down"))
    for x in (23, 41):
        cable(g, [(x, 52, 49), (x, 41, 59), (x, 29, 50)])
    q = m.part("shot", parent="emitter", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=4, rate=4, wave="tri"))
    for x0 in (19, 37):
        q.box((x0, 47, Z + 5), (x0 + 8, 60, Z + 6), None, north=lit(6), solid=False, glow=True)


FIN = ("up", "north", "south", "east", "west")


def models():
    return [turret(head, .19)]
