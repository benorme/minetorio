"""Laser turret B: two solid-state slab lasers side by side in one armoured case.
Each looks out of a deep square mouth with one bright slit at the back of it;
their heat sinks stand in two banks along the top."""
from kit import anim
from kit.paint import Paint
from mount import ALL, AX, D, T, bolts, cable, camera, fill, lit, turret
from painters import add, box, fan, frame, hseam, louvre, shade, text, vseam

Z = -9                                         # the mouths


def head(m, g):
    side = D + frame("drab", .35, 1) + hseam(5)
    g.box((17, 42, 16), (47, 65, 50), side, only=ALL, down=fill("drab", -1), up=fill("graphite", .4) + frame("drab", .4, 2),
          north=fill("graphite", .6) + frame("drab", .3, 2),
          south=fill("graphite", 1) + frame("drab", .3, 2) + box(None, 5, 12, 12, "ink"))
    for x0, x1, out in ((16, 30, "west"), (34, 48, "east")):
        flank = D + shade(0, 0, 60, 1, .7) + shade(0, -1, 60, 1, -.9) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6)
        flank += Paint(lambda f, o=out: [f.set((7 + 4 * k + j // 4) if o == "west" else (f.w - 8 - 4 * k - j // 4), 5 + j, T("ink", 0)) for k in range(3) for j in range(9)] and None)     # vents behind the mouth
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
        g.box((a - 1, 47, Z), (a, 60, Z + 7), None, east=bore, solid=False).raw = True
        g.box((b, 47, Z), (b + 1, 60, Z + 7), None, west=bore, solid=False).raw = True
        g.box((a, 46, Z), (b, 47, Z + 7), None, up=bore, solid=False).raw = True
        g.box((a, 60, Z), (b, 61, Z + 7), None, down=bore, solid=False).raw = True

        def slit(f):
            f.rect(0, 0, f.w, f.h, T("ink", 0))
            f.rect(2, 1, 4, f.h - 2, ("cold", 3, 1))
            f.rect(3, 2, 2, f.h - 4, ("cold", 5, 1))
        g.box((a, 47, Z + 6), (b, 60, Z + 7), None, north=Paint(slit), solid=False).raw = True
        # heat sink
        for x in range(x0 + 2, x1 - 1, 4):
            g.box((x, 65, 18), (x + 2, 71, 48), fill("graphite", 1.7) + shade(0, 0, 60, 1, .9) + shade(0, -2, 60, 2, -1), only=FIN, up=fill("graphite", 2.4))
    g.box((30, 49, 2), (34, 58, 16), fill("graphite", 1.2), only=("up", "north", "down"))
    for x in (23, 41):
        cable(g, [(x, 52, 49), (x, 41, 59), (x, 29, 50)])
    q = m.part("shot", parent="emitter", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=3, rate=4, wave="tri"))
    for x0 in (19, 37):
        q.box((x0, 47, Z + 7), (x0 + 8, 60, Z + 8), None, north=lit(6), solid=False, glow=True)
    s = m.part("fan", parent="emitter", anim=anim("spin", (32, AX, 0), (0, 0, 1), "work", scale=720))
    s.box((26, AX - 6, 50), (38, AX + 6, 51), None, south=fan("steel", -1.3, 5), solid=False)


FIN = ("up", "north", "south", "east", "west")


def models():
    return [turret(head)]
