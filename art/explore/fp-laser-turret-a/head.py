"""Laser turret A: an electron-beam welder's gun column, laid on its side in the
yoke. A sealed power pack in the breech, two heavy cables into its back, and one
slim barrel stepping down through three cooling collars to a small bright tip."""
from kit import anim
from kit.paint import Paint
from mount import ALL, D, bolts, cable, camera, disc, fill, lit, plate, tube, turret
from painters import box, frame, hseam, louvre, shade, text


def head(m, g):
    # power pack
    side = D + frame("drab", .35, 1) + hseam(5) + louvre(-3, 9, 5, 9)
    g.box((17, 43, 24), (47, 66, 52), side, only=ALL, down=fill("drab", -1),
          up=fill("drab", .3) + frame("drab", .6, 1) + hseam(9) + louvre(5, 13, 20, 12) + bolts(y=2, pitch=5) + text("HV", 4, 3),
          north=fill("graphite", .8) + frame("drab", .3, 2),
          south=D + frame("drab", .5, 2) + box(None, 4, 14, 14, "graphite", 1) + louvre(None, 5, 12, 12))
    coll = lambda i: fill("graphite", 1.6) + shade(0, 0, 20, 1, 1) + hseam(3)                                                     # noqa: E731
    pipe = lambda i: fill("stainless", -.9) + shade(0, -2, 20, 2, -1.2) + Paint(lambda f: f.rect(0, f.h - 1, f.w, 1, ("cold", 4, 1)))   # noqa: E731
    tube(g, 5, 16, 24, coll)
    plate(g, 5, 16, "north", fill("graphite", .9))
    tube(g, 3, 6, 16, pipe)
    tube(g, 4, 1, 6, coll)
    plate(g, 4, 1, "north", fill("graphite", .9))
    plate(g, 4, 6, "south", fill("graphite", .4))
    slim = fill("stainless", -.9) + Paint(lambda f: [f.rect(0, f.h - 1, f.w, 1, ("cold", 4, 1)), f.rect(0, 6, f.w, 1, ("cold", 4, 1))] and None) + shade(0, 0, 9, 1, 1.6)
    tube(g, 2, -23, 1, slim)                   # one tube to the tip, the last collar round it
    tube(g, 3, -16, -11, coll)
    plate(g, 3, -16, "north", fill("graphite", .9))
    plate(g, 3, -11, "south", fill("graphite", .4))
    plate(g, 2, -23, "north", fill("graphite", 1.6))
    disc(g, 3, -24, "north", lit(6))
    for x in (21, 43):                         # out of the pack's back and down into the sill
        cable(g, [(x, 60, 50), (x, 46, 60), (x, 28, 48)], 6)
    camera(g, 35, 65, 26)
    q = m.part("shot", parent="emitter", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=6, rate=4, wave="tri"))
    disc(q, 4, -18, "north", lit(6), glow=True)


def models():
    return [turret(head, .6)]
