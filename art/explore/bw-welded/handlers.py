"""Handlers: a pedestal loader crane in fabricated box section. The arm stands
over the pickup tile (north) and the whole upper works slews. Every hidden face
is left out: these are placed in thousands."""
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bars, bolts, box, fill, light, louvre, plate, shade, slots, vseam
from shapes import strut, vcyl

SIDES4 = ("north", "south", "east", "west")


def bands(n, end):
    """White tier bands round the boom, close to the elbow."""
    return Paint(lambda f: [f.rect(0, end + 5 * k, f.w, 3, T("stencil", .2)) for k in range(n)] and None)


def pin(d=0):
    """A pivot boss drawn on the plate: a bright pin in a dark collar."""
    def fn(f):
        c, q = f.w / 2, f.h / 2
        for y in range(f.h):
            for x in range(f.w):
                r = ((x + .5 - c) ** 2 + (y + .5 - q) ** 2) ** .5
                if r < 3.9:
                    f.set(x, y, T("steel", .8 + d) if r < 2.2 else T("char", 0))
    return Paint(fn)


def ram(p, x0, x1, a, b, k=.55, t=4):
    """Hydraulic ram: a black barrel and a bright rod."""
    c = tuple(u + (v - u) * k for u, v in zip(a, b))
    for q in (strut(p, "x", (x0, x1), a, c, fill("char", -.1) + box(0, 0, 9, 2, "char", 1), t), strut(p, "x", (x0 + 1, x1 - 1), c, b, fill("steel", 1.6), t - 2)):
        q.paint["down"] = None


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    b = m.part("base")
    k = "char" if fast else "iron"
    top = fill(k, .3) + Paint(lambda f: [f.rect(x, y, 3, 3, T("steel", -.6)) for x in (2, f.w - 5) for y in (2, f.h - 5)] and None)
    b.box((3, 0, 3), (29, 3, 29), fill(k, 0), up=top)
    vcyl(b, (16, 16), 10, 3, 9, fill(k, .4) + bolts(y=1, pitch=4), n=8)
    a = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    o = lambda d=.2: fill("orange", d)                           # noqa: E731
    # slew table
    if fast:
        vcyl(a, (16, 16), 12, 9, 14, o() + bolts(y=1, pitch=5), o(.4), n=8, rim=False)
        pk = fill("char", .4)
        a.box((6, 14, 19), (26, 28, 29), pk, south=pk + louvre(2, 3, 11, 8) + light(16, 3, 2, 2, "go", 0) + plate(15, 8, 4, 2), up=pk + bars(2, 4, 2, 3, 6), only=("up", *SIDES4))
    else:
        vcyl(a, (16, 16), 12, 9, 12, fill("steel", -.8) + slots((.8, -1.6), "v"), fill("iron", .2), n=8, rim=False)
        w = fill("iron", .5)
        a.box((6, 12, 21), (26, 24, 29), w + bolts(y=2, pitch=6), south=w + bars(1, 9, 2, 3, 7), up=w + bars(1, 9, 2, 3, 5), only=("up", *SIDES4))
    # king post: one fabricated box with the boom foot pinned through it
    y = 13 if fast else 12
    post = o(0) + (shade(3, 8, 6, 6, -.6) if fast else bolts(x=1, pitch=4) + bolts(x=-2, pitch=4))
    a.box((9, y, 9), (23, 28, 20), post, east=post + Paint(lambda f: pin()(f)), west=post + pin(), only=("up", *SIDES4))
    foot, elbow, wrist = (24, 16), (43, -6), (23, -16)
    boom = o() + bands(2 if fast else 1, 6) + Paint(lambda f: [add(f, f.w - 2, j, -1.3) for j in range(f.h)] and None)
    strut(a, "x", (12, 20), foot, elbow, boom, 7).paint["down"] = None
    st = fill("steel", .2) + shade(2, 0, 1, 40, -.9) + Paint(lambda f: f.rect(0, 0, f.w, 6, T("orange", .2))) if fast else o(.1) + shade(0, 0, 9, 6, -1.4)
    strut(a, "x", (14, 18), wrist, (46, -4), st, 5).paint["down"] = None
    a.box((10, 39, -9), (22, 46, -2), fill("char", .3), east=fill("char", .3) + pin(), west=fill("char", .3) + pin())          # elbow
    ram(a, 14, 18, (17, 7), (35, 2), .5)
    ram(a, 14, 18, (34, 11), (48, -4), .6)
    strut(a, "x", (20, 21), (27, 13), (42, -5), fill("rubber", .8), 2).paint["down"] = None                                     # hose
    # grab
    a.box((11, 18, -21), (21, 23, -11), fill(k, .4) + bolts(y=1, pitch=3), up=fill(k, .7))
    jaw = fill("steel", -.5) + shade(0, -2, 12, 2, 1.4) + shade(3, 0, 2, 6, -1)
    for z0, z1 in ((-23, -20), (-12, -9)):
        a.box((12, 11, z0), (20, 21, z1), jaw, only=("up", *SIDES4))
    return m


def models():
    return [handler("inserter"), handler("fast-inserter", True)]
