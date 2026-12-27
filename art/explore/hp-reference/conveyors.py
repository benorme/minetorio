"""Conveyors: a quarry belt conveyor on channel stringers. The rubber is black
at every tier; the stringers change (painted channel, galvanised, a closed
stainless skirt). The splitter is a flap-gate diverter house over two strands;
the underground belt is a drift portal, a conveyor going into the ground."""
from kit import belt
from rig import *
from kit.paint import hash_

LO, HI, TOP = 5, 27, 10
Y0, Y1 = 3, 13


def rubber(pitch):
    W = HI - LO

    def texel(lat, s):
        a, b = int(lat), int(s)
        t = -1 if a < 2 or a >= W - 2 else 0                        # polished black where the skirt rubs
        if 2 <= a < W - 2:
            t += hash_(a // 3, b // 4, 5) % 5 == 0                   # dust ground into the carry side
            k = (s + abs(lat - W / 2) * .7) % pitch
            t += 2 if k < 1 else -2 if k < 2 else 0                  # moulded chevron cleat, lit and shaded
        return T("rubber", t)
    return texel


def metal(tier):
    return flat("charcoal", 1) if tier == 1 else galv() if tier == 2 else stainless(0, True)


def channel(tier):
    """Outer face of a stringer: a rolled channel with roller-shaft nuts."""
    def fn(f):
        L = f.w
        for x in range(L):
            f.step(x, 0, 1), f.step(x, 1, -1), f.step(x, f.h - 2, 1), f.step(x, f.h - 1, -1)
        for x in range(8, L, 16):
            f.rect(x - 1, 3, 3, 3, T("steel", -2)), f.set(x, 4, T("steel", 1)), f.step(x, 6, -2)
    return metal(tier) + Paint(fn) if tier < 3 else stainless(0, True) + seam_h(3) + seam_v(0, d=-2) + px(0, -2, "graphite", -1, 64, 2)


def dots(tier):
    m, n = ("ink", tier) if tier > 1 else ("stencil", 1)

    def fn(f):
        if f.h == 32:
            for k in range(n):
                f.rect(1, 14 - 3 * (n - 1) + 6 * k, 1, 3, T(m))
    return metal(tier) + Paint(fn)


def strand(p, tier, x0=0, z0=0, z1=32, ends=("north", "south")):
    """Stringers, legs and the dark underside of one straight strand."""
    y0, y1 = (Y0, Y1) if tier < 3 else (0, Y1 + 1)
    for x in (x0 + 2, x0 + HI):
        p.box((x, y0, z0), (x + 3, y1, z1), metal(tier), east=channel(tier), west=channel(tier), up=dots(tier), only=("up", "east", "west") + ends)
    if tier < 3 and z1 - z0 >= 16:
        z = (z0 + z1) // 2 - 3
        for x in (x0 + 1, x0 + HI):
            p.box((x, 0, z), (x + 4, 1, z + 6), flat("steel", -2), only=("up", "east", "west", "north", "south"))
            p.box((x + 1, 1, z + 1), (x + 3, y0, z + 5), metal(tier), only=("east", "west", "north", "south"))
    p.box((x0 + LO, 2, z0), (x0 + HI, TOP, z1), ribbed("rubber", (0, -2, -3), 0, False), only=ends)


def surface(m, x0=0, z0=0, z1=32, name="surface", shapes=None):
    m.part(name, strip="straight", shapes=shapes).box((x0 + LO, TOP - 1, z0), (x0 + HI, TOP, z1), None, up=NOTHING)


def conveyor(name, tier):
    m = Plant(name, (1, 1), ("early", "middle", "late")[tier - 1], "belt")
    belt.strips(m, rubber(16 if tier == 1 else 8), LO, HI)
    belt.surface(m, TOP, LO, HI)
    strand(m.part("frame", shapes=[0]), tier)
    y0, y1 = (Y0, Y1) if tier < 3 else (0, Y1 + 1)

    def bend(m, code):
        p = m.part("frame")
        s = -1 if code == 1 else 1
        c = 0 if code == 1 else 32
        for k in range(6):                                          # the outer stringer, rolled to the curve
            a = 7.5 + 15 * k
            face = flat("charcoal", 1) if tier == 1 else metal(tier)
            lo, hi = ((HI, y0, -4), (HI + 3, y1, 4)) if code == 1 else ((32 - HI - 3, y0, -4), (32 - HI, y1, 4))
            p.box(lo, hi, face + rib_h(0, w=1) if tier == 1 else face, up=face, only=("up", "east", "west"), rot=("y", s * a, (c, 0, 0)))
        for a, b in (((2, y0, 0), (5, y1, 4)), ((0, y0, 2), (4, y1, 5))):   # inner post
            if code == 2:
                a, b = (32 - b[0], a[1], a[2]), (32 - a[0], b[1], b[2])
            p.box(a, b, metal(tier))
        if tier < 3:
            x = 19 if code == 1 else 9
            p.box((x, 0, 19), (x + 4, y0 + 1, 23), flat("charcoal", 0), only=("east", "west", "north", "south"))
        under = ribbed("rubber", (0, -2, -3), 0, False)
        a, b = (LO, HI) if code == 1 else (32 - HI, 32 - LO)
        p.box((a, 2, 0), (b, TOP, 1), under, only=("north",))
        x = 0 if code == 1 else 31
        p.box((x, 2, LO), (x + 1, TOP, HI), under, only=("west" if code == 1 else "east",))
    m.by_shape((1, 2), bend)
    return m


def splitter():
    m = Plant("splitter", (2, 1), "early")
    belt.strips(m, rubber(16), LO, HI, ())
    m.attach["item_y"] = TOP
    p = m.part("frame")
    for i, x in enumerate((0, 32)):
        surface(m, x, name="surface_%d" % i)
        strand(p, 1, x)
    g = flat("charcoal", 1)
    # the diverter house: a plated box on side frames, with skirt rubber at both mouths
    for x0, x1 in ((0, 5), (59, 64)):
        p.box((x0, 0, 7), (x1, 24, 25), g, east=g + rib_v(3, 12) + rivet_row(2, 5), west=g + rib_v(3, 12) + rivet_row(2, 5))
    p.box((29, 0, 8), (35, 22, 24), g)
    hood = g + rivet_row(2, 6) + bars(1, x=6, y=3, w=2, h=6) + hazard(0, -1, 64, 2, 3)
    p.box((0, 24, 6), (64, 33, 26), g, south=hood + louvre(24, 2, 14, 5) + nameplate(44, 2, 9, 4), north=hood, up=g + panel(5, 3, 24, 14) + panel(34, 3, 24, 14), down=flat("charcoal", -2))
    curtain = Paint(lambda f: [f.set(x, y, T("rubber", 1 if x % 4 == 1 else -1) if x % 4 else None) for y in range(f.h) for x in range(f.w)])
    for x in (LO, 32 + LO):
        for z in (8, 23):
            p.box((x, 16, z), (x + 22, 24, z + 1), curtain, only=("north", "south"), solid=False)
    motor(p, (10, 38, 16), 4, 14, "x", "charcoal")
    p.box((25, 33, 11), (37, 41, 21), flat("steel", -2), south=flat("steel", -2) + bolts(1), up=flat("steel", -2) + bolts(1))       # flap gearbox
    drum(p, (31, 41, 16), 2, 3, machined(0), n=6, cap=flat("steel", 1))
    pipe(p, [(37, 34, 15), (56, 34, 15)], 2, flat("rubber", 2))
    c = m.part("cam", anim=anim("swing", (31, 0, 16), (0, 1, 0), "work", scale=50, offset=-25, wave="tri"))
    c.box((30, 44, 13), (32, 46, 25), flat("safety"))               # flap position indicator
    return m


def underground():
    m = Plant("underground-belt", (1, 1), "early", "underground")
    belt.strips(m, rubber(16), LO, HI, ())
    m.attach["item_y"] = TOP

    def build(m, code):
        z = (lambda a, b: (a, b)) if code == 0 else (lambda a, b: (32 - b, 32 - a))   # portal at the far end, mouth facing the belt
        mouth, back = ("south", "north") if code == 0 else ("north", "south")
        a, b = z(12, 32)
        m.part("surface", strip="straight").box((LO, TOP - 1, a), (HI, TOP, b), None, up=NOTHING)
        p = m.part("frame")
        a, b = z(17, 32)
        strand(p, 1, 0, a, b, (mouth,))

        def bx(lo, hi, paint, **kw):
            c, d = z(lo[2], hi[2])
            p.box((lo[0], lo[1], c), (hi[0], hi[1], d), paint, **{k if k not in ("south", "north") else {"south": mouth, "north": back}[k]: v for k, v in kw.items()})
        cc = concrete(0)
        for x0, x1 in ((0, 5), (27, 32)):                                                  # cast cheeks stepping down into the ground
            bx((x0, 0, 12), (x1, 29, 18), cc, south=cc + px(2, 5, "steel", -2) + px(2, 18, "steel", -2))
            bx((x0, 0, 6), (x1, 19, 12), cc), bx((x0, 0, 0), (x1, 10, 6), cc)
        bx((5, 0, 0), (27, 15, 4), cc)                                                     # back wall
        bx((5, 9, 4), (27, 10, 12), flat("rubber", -4), only=("up",))                      # the belt drops away into the dark
        beam_ = flat("charcoal", 1)
        bx((4, 22, 13), (28, 30, 20), beam_, south=beam_ + hazard(0, 1, 24, 3, 3) + rivet_row(-2, 5), down=flat("charcoal", -4), up=beam_ + bars(1, x=2, y=1, w=2, h=5))
        piv = (16, 28, 13) if code == 0 else (16, 28, 19)
        zz = (-3, 13) if code == 0 else (19, 35)
        roof = galv(-1) + seam_v(7, 14) + arrow(code)
        p.box((5, 25, zz[0]), (27, 28, zz[1]), galv(-1), up=roof, rot=("x", (-47 if code == 0 else 47), piv))   # sloping hood
        curtain = Paint(lambda f: [f.set(x, y, T("rubber", 0 if x % 4 == 1 else -2) if x % 4 else None) for y in range(f.h) for x in range(f.w)])
        bx((5, 15, 15), (27, 22, 16), curtain, only=(mouth,), solid=False)
    m.by_shape((0, 1), build)
    return m


def arrow(code):
    """A stencilled arrow, the way the belt runs (north)."""
    def fn(f):
        cx, cy = f.w // 2, f.h // 2
        for j in range(4):
            f.rect(cx - 1 - j, cy - 5 + j, 2 * j + 2, 1, T("stencil", -1))
        f.rect(cx - 1, cy - 1, 2, 6, T("stencil", -1))
    return Paint(fn)


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3), splitter(), underground()]
