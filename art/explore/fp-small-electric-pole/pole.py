"""Small electric pole: Field Plant's own, with its crossarm braces made to meet the pole and the arm."""
import math
from kit import Model
from painters import bars, bolts, box, fill, planks, porcelain, shade, timber
from shapes import vcyl


def brace(b, s):
    """A one-pixel flat bar, s = -1 west, 1 east. The arm is bolted to the pole's south
    face, so the bar leans south as it rises: its foot is sunk in the pole and its head
    in the arm, and neither end needs a cap."""
    x = 16 + s
    foot = x + s / 2, 71, 16.5
    dx, dy, dz = 8.4 * s, 14.4, 4                   # to the middle of the arm's underside, and in
    n = math.sqrt(dx * dx + dy * dy + dz * dz)
    b.box((min(x, x + s), 71, 16), (max(x, x + s), 71 + round(n), 17), fill("galv", -.8), only=("north", "south", "east", "west"),
          rot=((dz, 0, -dx), math.degrees(math.acos(dy / n)), foot))


def pole():
    m = Model("small-electric-pole", (1, 1), "none", res=32, contact=0)
    m.attach = {"wire": [16, 102, 16]}
    b = m.part("body")
    b.box((2, 0, 13), (30, 3, 19), planks(-.8)), b.box((13, 0, 2), (19, 3, 30), planks(-.8))      # two sleepers crossed: it stands on them
    vcyl(b, (16, 16), 3, 3, 98, timber() + box(0, 82, 16, 13, "char", .3) + bolts(y=84, pitch=3) + bolts(y=92, pitch=3) + box(0, 30, 16, 2, "galv", -.5) + shade(0, 84, 16, 11, -1) + box(6, 50, 4, 5, "steel", -.4) + bars(1, 7, 57, 2, 4), fill("timber", -.5), n=8)
    b.box((3, 84, 19), (29, 88, 22), timber("h") + bolts(y=1, pitch=22, start=2), up=fill("timber", .6))
    for s in (-1, 1):
        brace(b, s)
    for x in (4, 25):
        b.box((x, 88, 19), (x + 3, 96, 22), porcelain(), up=fill("copper", 0))
    b.box((14, 98, 14), (18, 105, 18), porcelain(), up=fill("copper", 0))
    return m


def models():
    return [pole()]
