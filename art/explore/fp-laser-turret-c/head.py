"""Laser turret C: a pumped laser rod in its cage. The rod runs bare and bright
down the middle; four heavy rails carry it from the breech and close on it at the
tip."""
import math
from kit import anim
from kit.paint import Paint
from mount import AX, D, T, bolts, cable, camera, disc, fill, lit, plate, tube, turret
from painters import hseam, louvre, shade
from shapes import boom

TIP = -20


def head(m, g):
    # breech
    tube(g, 6, 24, 50, lambda i: D + shade(0, 0, 20, 1, .7) + hseam(8, -6) + bolts(y=2, pitch=3, start=1))
    plate(g, 6, 24, "north", fill("graphite", .6))
    plate(g, 6, 50, "south", fill("drab", -.1))
    disc(g, 8, 51, "south", fill("graphite", 1.4) + louvre(None, 3, 12, 12))
    tube(g, 4, 17, 24, lambda i: fill("graphite", 1.6) + shade(0, 0, 20, 1, 1))
    plate(g, 4, 17, "north", fill("graphite", .8))
    # the rod
    tube(g, 1, TIP + 4, 17, Paint(lambda f: [f.set(x, y, ("cold", 5, 1) if y % 12 > 1 else T("stainless", .4)) for y in range(f.h) for x in range(f.w)] and None))
    # four rails, closing on the tip
    s = math.sqrt(.5)
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        a, b = (32 + sx * s * 10.6, AX + sy * s * 10.6, 25), (32 + sx * s * 3.6, AX + sy * s * 3.6, TIP + 2)
        rail = fill("drab", .2) + shade(0, 0, 1, 99, .5) + bolts(x=1, pitch=8, start=3)
        boom(g, b, a, 4, 6, rail, fill("drab", -.2), up=(sx * s, sy * s, 0))
    # the nozzle
    tube(g, 3, TIP - 3, TIP + 4, lambda i: fill("graphite", 1.7) + shade(0, 0, 20, 1, 1) + hseam(3))
    plate(g, 3, TIP - 3, "north", fill("graphite", .9))
    plate(g, 3, TIP + 4, "south", fill("graphite", .4))
    disc(g, 3, TIP - 4, "north", lit(6))
    camera(g, 35, AX + 14, 27)
    for x in (24, 40):
        cable(g, [(x, 53, 49), (x, 41, 59), (x, 29, 50)])
    q = m.part("shot", parent="emitter", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=6, rate=4, wave="tri"))
    disc(q, 5, TIP, "north", lit(6), glow=True)


def models():
    return [turret(head, .6)]
