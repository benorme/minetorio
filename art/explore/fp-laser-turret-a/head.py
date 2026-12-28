"""Laser turret A: an electron-beam welder's gun column, laid on its side in the
yoke. A sealed power pack in the breech, two heavy cables up into the collar, and one
slim barrel stepping down through three cooling collars to a small bright nozzle."""
from kit import anim
from kit.paint import Paint
from mount import ALL, AX, D, T, bolts, cable, camera, disc, fill, lit, plate, tube, turret
from painters import add, box, fan, frame, hseam, louvre, shade, text


def head(m, g):
    # power pack
    side = D + frame("drab", .35, 1) + hseam(5) + louvre(-3, 9, 5, 9)
    g.box((17, 43, 24), (47, 66, 52), side, only=ALL, down=fill("drab", -1),
          up=fill("drab", .3) + frame("drab", .6, 1) + hseam(9) + louvre(5, 13, 20, 12) + bolts(y=2, pitch=5) + text("HV", 4, 3),
          north=fill("graphite", .8) + frame("drab", .3, 2),
          south=fill("graphite", 1) + frame("drab", .3, 2) + box(None, 5, 12, 12, "ink"))
    coll = lambda i: fill("graphite", 1.6) + shade(0, 0, 20, 1, 1) + hseam(3)                                                     # noqa: E731
    pipe = lambda i: fill("stainless", -.9) + shade(0, -2, 20, 2, -1.2) + Paint(lambda f: f.rect(0, f.h - 1, f.w, 1, ("cold", 4, 1)))   # noqa: E731
    tube(g, 5, 16, 24, coll)
    plate(g, 5, 16, "north", fill("graphite", .9))
    tube(g, 3, 6, 16, pipe)
    tube(g, 4, 1, 6, coll)
    plate(g, 4, 1, "north", fill("graphite", .9))
    disc(g, 10, 6, "south", fill("graphite", .4))
    tube(g, 2, -11, 1, pipe)
    tube(g, 3, -15, -11, coll)
    plate(g, 3, -15, "north", fill("graphite", .9))
    disc(g, 7, -11, "south", fill("graphite", .4))
    tube(g, 2, -22, -15, fill("stainless", -.4) + shade(0, 0, 9, 1, .8), m0=1)
    disc(g, 2, -22, "north", lit(6))
    for x in (23, 41):                         # out of the sill and up into the breech collar
        cable(g, [(x, 29, 27), (x, 34, 12), (x, 49, 21)])
    camera(g, 35, 65, 26)
    q = m.part("shot", parent="emitter", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=6, rate=4, wave="tri"))
    disc(q, 4, -17, "north", lit(6), glow=True)
    s = m.part("fan", parent="emitter", anim=anim("spin", (32, AX, 0), (0, 0, 1), "work", scale=720))
    s.box((26, AX - 6, 52), (38, AX + 6, 53), None, south=fan("steel", -1.3, 5), solid=False)


def models():
    return [turret(head)]
