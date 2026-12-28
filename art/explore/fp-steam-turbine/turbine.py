"""Steam turbine: a skid-mounted condensing turbo-generator. The steam engine's
order, two generations on: steam end north, one shaft, generator south. The
steam main runs straight through the skid under the shaft, so sets stand end to
end and share it; twin leads rise from it to the valve chest on the hot end.

Everything round is laid from flat gores with straight edges, mitred at bends."""
import math
from kit import Model, anim
from kit.paint import Face, Paint, emit
import painters
from painters import T, add, bolts, box, chequer, door, fill, frame, hseam, louvre, pocket, porcelain, text, vseam
from shapes import lug, round_cap, sheet

painters.ERA["steam-turbine"] = painters.LATE
CX, CY = 48, 48                                     # the shaft: x and y
MY = 12                                             # the main's height, as the pipe's
UP, EAST, SOUTH = (0, 1, 0), (1, 0, 0), (0, 0, 1)
UPPER = range(-4, 5)
# the casing's outline: (z, radius), hot end to exhaust
CASE = [(27, 15), (43, 15), (56, 17.6), (69, 23), (80, 27.65), (95, 27.65), (99, 22.6)]
LIP = 5                                             # how far the joint flange stands out


def _dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def _x(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _mix(*kv):
    return tuple(sum(k * v[i] for k, v in kv) for i in range(3))


# ---- round work ----------------------------------------------------------------------
def gore(b, C, a, top, lat, phi, r0, r1, L, n, tone, half=None, grow=0):
    """One flat of a barrel or cone about the axis `a`, middle at C. phi runs
    from `top` toward `lat`. `tone(along, s)`: along from the low end, s round
    from the top. `half(l)` cuts the ends to a mitre at radial distance l."""
    k = math.tan(math.pi / n)
    phi += .004                                     # off the exact diagonal, where which way a face looks is a toss-up
    e, tp = _mix((math.cos(phi), top), (math.sin(phi), lat)), _mix((-math.sin(phi), top), (math.cos(phi), lat))
    H = math.hypot(L, r1 - r0)
    u = _mix(((r1 - r0) / H, e), (L / H, a))
    t = tp if _dot(_x(tp, u), e) > 0 else _mix((-1, tp))
    sg = 1 if t is tp else -1
    nn = _x(t, u)
    w, h, rm = math.ceil(2 * max(r0, r1) * k + .2), max(1, round(H + (1 if r0 != r1 else grow))), (r0 + r1) / 2

    def fn(f):
        for j in range(f.h):
            al = (f.h / 2 - j - .5)
            for i in range(f.w):
                q = sg * (i + .5 - f.w / 2)
                if abs(q) > (rm + al / H * (r1 - r0)) * k + (.6 if r0 == r1 else .8) or half and abs(al) > half(rm * math.cos(phi) - q * math.sin(phi)) + .8:
                    continue
                f.set(i, j, T(*tone(al + L / 2, phi * rm + q)))
    x = sheet(b, _mix((1, C), (rm, e), (-.5, nn)), t, u, w, h, Paint(fn))
    x.clean, x.plain = True, False
    return x


def lathe(b, z0, r0, z1, r1, tone, n=16, keep=None, y=CY, x=CX, grow=0):
    """A barrel or cone along z. `tone(z, s)`. `grow` 1 laps it half a pixel over
    the flat ends it meets, so that no daylight shows in the joint."""
    for k in keep if keep is not None else range(n):
        gore(b, (x, y, (z0 + z1) / 2), SOUTH, UP, EAST, math.tau * k / n, r0, r1, z1 - z0, n, lambda a, s: tone(z0 + a, s), grow=grow)


def column(b, x, z, y0, y1, r, tone, n=8, keep=None, top=EAST):
    """A barrel standing up."""
    lat = _x(top, UP)
    for k in keep if keep is not None else range(n):
        gore(b, (x, (y0 + y1) / 2, z), UP, top, lat, math.tau * k / n, r, r, y1 - y0, n, lambda a, s: tone(y0 + a, s))


def bend(b, x, y, z, sg, R, r, tone, segs=2, n=8):
    """From rising at (x, y) round to running inward, toward the shaft."""
    step = math.pi / 2 / segs
    for i in range(segs):
        th = (i + .5) * step
        out = (sg * math.cos(th), math.sin(th), 0)
        a = (-sg * math.sin(th), math.cos(th), 0)
        rad = R * math.cos(step / 2)
        C = (x - sg * R + out[0] * rad, y + out[1] * rad, z)
        for k in range(n):
            phi = math.tau * k / n
            half = lambda l: (rad + l) * math.tan(step / 2)                      # noqa: E731
            q = max(1, math.ceil(2 * half(r * math.cos(phi) + r * .42 * abs(math.sin(phi)))))
            gore(b, C, a, out, SOUTH, phi, r, r, q, n, lambda al, s, i=i, q=q: tone(9 * i + al - q / 2, s), half)


def disc(b, face, z, r, paint, n=16, y=CY, y0=None, slack=-.2):
    """A flat round end, one quad, cut off below y0. `slack` keeps it inside its barrel."""
    lo = y - r if y0 is None else y0

    def fn(f):
        f.px = round_cap(paint, r + slack, n)(Face(2 * r, 2 * r, pal=f.pal)).px[:f.h]
    q = b.box((CX - r, lo, z), (CX + r, y + r, z + 1), None, solid=False, **{face: Paint(fn)})
    q.facet, q.clean = "lrtb", True
    return q


def rim(b, face, z, r, tone, keep=None, n=16, depth=5, y=CY):
    """The straight-edged border of a flat end: a plate to each facet, so that
    no cut corner shows. The drawn disc sits a pixel in front."""
    w = 2 * r * math.tan(math.pi / n)
    for k in keep if keep is not None else range(n):
        phi = math.tau * k / n
        e = (math.sin(phi), math.cos(phi), 0)
        nn = (0, 0, 1 if face == "south" else -1)
        t = _x(e, nn)
        C = _mix((1, (CX, y, z)), (r + .25 - depth / 2, e), (-.5, nn))
        q = sheet(b, C, t, e, math.ceil(w), depth, fill(*tone))
        q.clean, q.raw = True, True


# ---- surfaces ------------------------------------------------------------------------
def olive(z, s):
    """The lid: quiet paint, a double-bolted joint between hot casing and exhaust."""
    d = .45
    if 78 <= z < 79:
        d -= 1.4
    elif 79 <= z < 80:
        d += .6
    elif int(z) in (76, 82) and int(s) % 4 == 1:
        d += 1.4
    return "kiosk", d


def cladding(z, s):
    """Bright sheet over the lagging, strapped and lapped: the hot end."""
    q = int(z - 27) % 8
    d = .1 - (1.3 if q == 0 else 0) + (.5 if q == 1 else 0)
    if q == 1 and int(s) % 6 == 2:
        d += .8
    return "stainless", d


def lead(a, s):
    q = int(math.floor(a)) % 7
    return "stainless", .1 - (1.3 if q == 0 else 0) + (.4 if q == 1 else 0)


def pipe_wall(z, s):
    turn = (s - 2 * z + 12) % 64                    # the same spiral weld as the pipe
    return "alu", .3 + (1.0 if turn < 2 else -1.1 if turn < 4 else 0)


def clamp(b, z0, open_, inner):
    """The pipe's own clamp, so that a line and a set couple like two pipes."""
    lathe(b, z0, 12, z0 + 3, 12, lambda z, s: ("char", 1.1), n=12, keep=range(-4, 5), y=MY)

    def disc_(r, m, d=0):
        return Paint(lambda f: [f.set(x, y, T(m, d)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < r] and None)
    z = z0 if open_ == "north" else z0 + 2
    disc(b, open_, z, 12, fill("char", .6) + disc_(10, "rubber") + disc_(8.6, "ink"), 12, MY, 3, .25)
    disc(b, inner, z0 + 1, 12, fill("char", .8), 12, MY, 3, .25)
    split = fill("char", 1.8) + box(2, 0, 2, 3, "ink") + box(1, 1, 4, 1, "steel", 1.4)
    b.box((CX - 3, MY + 11, z0), (CX + 3, MY + 14, z0 + 3), fill("char", 1.4), up=split, only=("up", "east", "west", inner), solid=False, rot=("z", -50, (CX, MY, z0))).facet = "lrtb"


# ---- the horizontal joint -------------------------------------------------------------
def joint(b):
    """A flange down each side at shaft height, following the casing, its nuts
    standing on it."""
    for sg in (1, -1):
        pts = [(z, r + LIP) for z, r in CASE]
        dirs = []
        for (z0, r0), (z1, r1) in zip(pts, pts[1:]):
            L = math.hypot(z1 - z0, r1 - r0)
            dirs.append(((r1 - r0) / L, (z1 - z0) / L, L))
        for i, ((z0, r0), (z1, r1)) in enumerate(zip(pts, pts[1:])):
            dr, dz, L = dirs[i]
            d = (sg * dr, 0, dz)                    # along, hot end to exhaust
            o = (sg * dz, 0, -dr)                   # outward
            turn = [0, 0]                           # half the bend at each end
            if i:
                turn[0] = (math.atan2(dr, dz) - math.atan2(dirs[i - 1][0], dirs[i - 1][1])) / 2
            if i < len(dirs) - 1:
                turn[1] = (math.atan2(dirs[i + 1][0], dirs[i + 1][1]) - math.atan2(dr, dz)) / 2
            mid = (CX + sg * (r0 + r1) / 2, 0, (z0 + z1) / 2)
            nut = max(1, round(L / 5))
            W, h = 8, math.ceil(L) + 2

            def flat(paint, y, down=False, d=d, o=o, L=L, turn=turn):
                C = _mix((1, mid), (-W / 2, o), (1, (0, y + (.5 if down else -.5), 0)))
                n = (0, -1, 0) if down else UP
                t = _x(d, n)
                way = 1 if _dot(t, o) > 0 else -1

                def fn(f):
                    for j in range(f.h):
                        al = f.h / 2 - j - .5       # along d from the middle
                        for k in range(f.w):
                            q = f.w / 2 - way * (k + .5 - f.w / 2)     # in from the edge
                            if al < -L / 2 - q * math.tan(turn[0]) - .55 or al > L / 2 + q * math.tan(-turn[1]) + .55:
                                continue
                            v = paint(al + L / 2, q)
                            if v:
                                f.set(k, j, T(*v))
                x = sheet(b, C, t, d, W, h, Paint(fn))
                x.clean = True

            def on(a):                              # is there a nut at this place along?
                p = (a / L * nut) % 1 * L / nut
                return abs(p - L / nut / 2) < 1
            flat(lambda a, q: ("stainless", (.3 if q < 1 else -.5) - (1.5 if q > 4.6 else 0)), CY + 2)
            flat(lambda a, q: ("stainless", -1.5), CY - 2, True)
            flat(lambda a, q: ("steel", 1.1) if on(a) and 1 < q < 3 else None, CY + 5)
            t = _x(UP, o)
            edge = sheet(b, _mix((1, mid), (-.5, o), (1, (0, CY, 0))), t, UP, max(1, round(L + .4)), 4, Paint(lambda f: [f.set(x, y, T("stainless", (.6, -.9, .1, -.4)[y])) for y in range(f.h) for x in range(f.w)] and None))
            edge.clean = True
            way = 1 if _dot(t, d) > 0 else -1

            def nuts(f):
                for x in range(f.w):
                    if on(L / 2 + way * (x + .5 - f.w / 2)):
                        for y in range(f.h):
                            f.set(x, y, T("steel", .8 - .9 * (y == f.h - 1)))
            sheet(b, _mix((1, mid), (-1.5, o), (1, (0, CY + 3.5, 0))), t, UP, max(1, round(L)), 3, Paint(nuts)).clean = True
        for z, r0, face in ((CASE[0][0], CASE[0][1], "north"), (CASE[-1][0] - 1, CASE[-1][1], "south")):
            x0, x1 = sorted((CX + sg * int(r0 - 2), CX + sg * round(r0 + LIP)))
            b.box((x0, CY - 2, z), (x1, CY + 2, z + 1), fill("stainless", -.2), only=(face,), solid=False).facet = "lrtb"


# ---- the machine ---------------------------------------------------------------------
def web(f):
    fill("graphite", .5)(f)
    for x in range(f.w):
        add(f, x, 0, 1.2), add(f, x, 1, -1), add(f, x, f.h - 1, .5)


def base(b):
    """Two box girders either side of the main, floated on six screw jacks."""
    deck = fill("graphite", 1) + chequer() + frame("kiosk", .2, 2)
    for x0, x1, out, sg in ((12, 35, "west", -1), (61, 84, "east", 1)):
        side = Paint(web) + pocket(24, 48, 90, 114, y=3, h=4, c="kiosk")
        b.box((x0, 3, 8), (x1, 14, 152), Paint(web), only=("up", "north", "south", "east", "west"), up=deck, **{out: side})
        for z in (13, 76, 139):
            j0, j1 = sorted((84 * (sg > 0) + 12 * (sg < 0), 84 * (sg > 0) + 12 * (sg < 0) + sg * 8))
            b.box((j0, 5, z), (j1, 12, z + 8), fill("kiosk", .2), up=fill("kiosk", .5) + box(None, None, 4, 4, "steel", .8), only=("up", "north", "south", out))
            b.box((j0, 0, z), (j1, 5, z + 8), Paint(foot), only=("north", "south", out))
    lathe(b, 2, 10, 77, 10, pipe_wall, keep=range(-5, 6), y=MY)
    lathe(b, 140, 10, 158, 10, pipe_wall, keep=range(-5, 6), y=MY)
    clamp(b, 0, "north", "south"), clamp(b, 157, "south", "north")
    b.box((35, 0, 77), (61, 14, 140), fill("ink"), only=("north", "south"))


def foot(f):
    """A jack's thread over its pad: cut round, so the ground shows beside it."""
    for y in range(f.h):
        for x in range(f.w):
            if y >= f.h - 2:
                f.set(x, y, T("char", .8 if y == f.h - 2 else 0))
            elif 2 <= x < f.w - 2:
                f.set(x, y, T("steel", (.9, -.9)[y % 2]))
            else:
                f.set(x, y, None)


def portal(b, z0, z1, top, side=None):
    """A cross-beam on two posts, clear over the main."""
    s = fill("graphite", .8)
    b.box((24, 24, z0), (72, 30, z1), Paint(web), up=fill("graphite", 1.2) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6))
    for x in (24, 64):
        b.box((x, 14, z0 + 1), (x + 8, 24, z1 - 1), s, only=("north", "south", "east", "west"))
    b.box((CX - 10, 30, z0 + 1), (CX + 10, top, z1 - 1), s, up=fill("graphite", 1), north=side or s)


def turbine():
    m = Model("steam-turbine", (3, 5), "none", res=32, contact=0, pose={"work": 0})
    b = m.part("body")
    base(b)
    # --- hot end
    portal(b, 10, 20, 50, fill("graphite", .8) + frame("graphite", 1.6, 1) + emit(box(4, 4, 12, 3, "cold", 0)) + emit(box(4, 4, 8, 3, "cold", 3)) + bolts(y=11, pitch=5, start=3))
    b.box((CX - 8, 50, 11), (CX + 8, 55, 19), fill("kiosk", .3), up=fill("kiosk", .6) + bolts(y=1, pitch=4) + bolts(y=-3, pitch=4))
    lathe(b, 18, 8, 24, 8, lambda z, s: ("steel", -.6), n=8)
    lathe(b, 23, 10, 27, 15, cladding)
    disc(b, "north", 23, 10, fill("stainless", -1.6))
    full, up = range(16), UPPER                     # the exhaust's lower half is square, below
    case = [(cladding, full), (olive, full), (olive, full), (olive, full), (olive, up), (olive, up)]
    for (z0, r0), (z1, r1), (tone, keep) in zip(CASE, CASE[1:], case):
        lathe(b, z0, r0, z1, r1, tone, keep=keep)
        q = int(min(r0, r1) * .66)
        b.box((CX - q, CY - q, z0), (CX + q, CY + q, z1), None)
    rim(b, "south", 98, 22.6, ("kiosk", .2), UPPER)
    end = fill("kiosk", .2) + round_bolts(20, 18) + round_ring(12, "steel", -.6) + round_ring(9, "graphite", 1)
    disc(b, "south", 98, 22, end, y0=CY)
    joint(b)
    # exhaust: the lower half goes down square to the condenser in the skid
    h = fill("kiosk", .15) + vseam(3, -4) + bolts(y=2, pitch=5)
    b.box((CX - 28, 14, 77), (CX + 28, CY - 2, 99), h, only=("north", "south", "east", "west"), east=h + Paint(manhole) + text("T2", 7, 5), west=h + Paint(manhole))
    b.box((CX - 32, 14, 74), (CX + 32, 18, 102), fill("graphite", 1) + bolts(y=1, pitch=5), up=fill("graphite", 1.3) + bolts(y=1, pitch=5) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5))
    column(b, CX, 88, 74, 78, 9, lambda y, s: ("char", 1 + (.6 if y > 77 else 0)))
    b.box((CX - 9, 77, 79), (CX + 9, 78, 97), None, solid=False, up=round_cap(Paint(rupture), 9.2, 8)).facet = "lrtb"
    # twin leads from the main to the valve chest
    LZ = 33
    for sg in (1, -1):
        x = CX + sg * 27
        column(b, x, LZ, 14, 57, 5, lead, top=(sg, 0, 0))
        column(b, x, LZ, 14, 17, 7.24, lambda y, s: ("graphite", 1.5 if y > 16 else .8), top=(sg, 0, 0))
        b.box((x - 7, 16, LZ - 7), (x + 7, 17, LZ + 7), None, solid=False, up=round_cap(fill("graphite", 1.4) + round_bolts(8, 5.8), 7.3, 8)).facet = "lrtb"
        bend(b, x, 57, LZ, sg, 8, 5, lead)
        s0, s1 = sorted((CX + sg * 9, x - sg * 8))
        for i in range(8):
            gore(b, ((s0 + s1) / 2, 65, LZ), EAST, UP, SOUTH, math.tau * i / 8, 5, 5, s1 - s0, 8, lead)
    ch = fill("graphite", 1.4) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5)
    b.box((CX - 9, 58, 25), (CX + 9, 72, 41), ch, up=fill("graphite", 1.7) + frame("graphite", 2, 1))
    for z in (27, 34):
        b.box((CX - 4, 72, z), (CX + 4, 81, z + 5), fill("kiosk", .5) + hseam(3), up=fill("steel", .2), only=("up", "north", "south", "east", "west"))
    generator(b)
    for q in b.boxes:                               # undersides that rest on the deck or are sunk in a casing
        if q.paint and q.lo[1] in (14, 50, 58, 64) and not q.rot:
            q.paint = {d: v for d, v in q.paint.items() if d != "down"}
    # lubricating-oil set on the west deck: tank, twin filters, a lit sight glass
    t = fill("kiosk", .2)
    b.box((13, 14, 46), (24, 27, 68), t, west=t + bolts(y=1, pitch=5) + frame("kiosk", .3, 1) + box(15, 3, 4, 8, "ink") + emit(box(16, 5, 2, 5, "amber")) + louvre(3, 4, 9, 6), only=("up", "north", "south", "west"), up=fill("graphite", 1.4) + bolts(y=1, pitch=4))
    for z in (49, 58):
        b.box((15, 27, z), (21, 36, z + 6), fill("stainless", -.3) + hseam(2), up=fill("steel", .4) + box(None, None, 2, 2, "ink"), only=("up", "north", "south", "west", "east"))
    for z in (62, 84):
        lug(b, CX - 14, 69 if z == 84 else 63, z, "x", "stainless", 0), lug(b, CX + 14, 69 if z == 84 else 63, z, "x", "stainless", 0)
    # --- what turns
    s = m.part("shaft", anim=anim("spin", (CX, CY, 105), (0, 0, 1), "work", scale=720))
    lathe(s, 98, 4, 113, 4, lambda z, q: ("steel", 1.2), n=6)
    lathe(s, 101, 10, 109, 10, lambda z, q: ("ink", 0) if 4 <= z - 101 < 5 else ("stencil", 1) if abs(q) < 3 else ("steel", .5 + (.8 if int(z) in (102, 107) and int(q) % 5 == 2 else 0)), n=12)
    hub = fill("steel", .1) + round_bolts(6, 7) + box(9, 0, 3, 5, "stencil", 1)
    disc(s, "north", 101, 10, hub, 12), disc(s, "south", 108, 10, hub, 12)
    f = m.part("fan", anim=anim("spin", (CX, CY, 150), (0, 0, 1), "work", scale=720))
    f.box((CX - 8, CY - 8, 150), (CX + 8, CY + 8, 151), None, south=Paint(blades), solid=False).facet = "lrtb"
    return m


def generator(b):
    # coupling: a bearing pedestal and an open cage
    z0, z1, R = 112, 140, 22.6
    b.box((CX - 12, 14, 101), (CX + 12, 34, 111), fill("graphite", .8), up=fill("graphite", 1.2), only=("up", "east", "west"))
    for i in UPPER:
        wire(b, i, 14, 99, z0)
    # stator: a smooth loaf on straight walls
    I = 22                                          # half the wall-to-wall width, whole pixels
    skin = lambda z, s: ("kiosk", .45 + (-1.4 if int(z) in (119, 132) else .5 if int(z) in (120, 133) else 0))      # noqa: E731
    lathe(b, z0, R, z1, R, skin, keep=UPPER, grow=1)
    b.box((CX - I + 3, 14, z0 + 1), (CX + I - 3, CY + I - 6, z1 - 1), None)
    n = z1 - z0
    lit = emit(Paint(lambda f: f.rect(3, 8, f.w - 6, 2, ("cold", 6))))
    wall = fill("kiosk", .3) + vseam(7, 20) + hseam(6) + lit + louvre(9, 24, 10, 9)
    b.box((CX - I - 1, 14, z0), (CX + I + 1, CY + 4, z1), wall, only=("east", "west"), west=wall + text("T2", 9, 13) + text("62T", 9, -7))
    end = fill("kiosk", .2) + round_bolts(18, 19)

    def loaf(f):
        g = round_cap(end, I)(Face(f.w, f.w, pal=f.pal)).px
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, g[y + 1][x] if y < I - 4 else T("kiosk", .2 + (1.3 if x in (3, f.w - 4) and y % 5 == 0 else 0)))
    for face, z in (("north", z0), ("south", z1 - 1)):
        rim(b, face, z + (face == "south"), R, ("kiosk", .2), UPPER)
        b.box((CX - I - 1, 14, z), (CX + I + 1, CY + I, z + 1), None, solid=False, **{face: Paint(loaf)}).facet = "lrtb"
    k = fill("kiosk", .4)
    b.box((CX - 15, 64, 117), (CX + 15, 75, 135), k + hseam(2), east=k + louvre(3, 4, 10, 3), west=k + louvre(3, 4, 10, 3), up=fill("kiosk", .5) + frame("kiosk", .7, 1))
    for x in (38, 48, 58):
        b.box((x - 2, 75, 124), (x + 2, 83, 128), porcelain(), up=fill("copper", .3), only=("up", "north", "south", "east", "west"))
    # exciter
    portal(b, 141, 151, 40)
    lathe(b, z1 - 1, 10.06, 152, 10.06, lambda z, s: ("graphite", 1.4 + (.8 if int(z) in (141, 150) else -1.4 if int(z) in (143, 145, 147) else 0)), keep=range(-6, 7), grow=1)
    rim(b, "south", 152, 10.06, ("graphite", 2.2), depth=2)
    disc(b, "south", 149, 10, fill("ink"))
    disc(b, "south", 151, 9, Paint(grille))
    # local panel, facing whoever stands on the east side
    p = fill("graphite", 1.1)
    b.box((75, 14, 113), (84, 44, 135), p, only=("up", "north", "south", "east", "west"), east=p + Paint(panel), up=fill("graphite", 1.5))
    b.box((75, 44, 112), (87, 46, 136), fill("kiosk", .5), up=fill("kiosk", .6))


def wire(b, i, r, z0, z1):
    def tone(a, s):
        return "safety", .3
    phi = math.tau * i / 16
    x = gore(b, (CX, CY, (z0 + z1) / 2), SOUTH, UP, EAST, phi, r, r, z1 - z0, 16, tone)
    old = x.paint["south"]

    def cut(f):
        old(f)
        for y in range(f.h):
            for q in range(f.w):
                if not (y % 4 == 1 or y in (0, f.h - 1) or q in (0, f.w - 1) and i % 2 == 0):
                    f.set(q, y, None)
    x.paint["south"] = Paint(cut)


def round_bolts(n, R):
    def fn(f):
        for k in range(n):
            a = math.tau * (k + .5) / n
            x, y = int(f.w / 2 + R * math.cos(a)), int(f.h / 2 + R * math.sin(a))
            add(f, x, y, 1.6), add(f, x, y + 1, -.8)
    return Paint(fn)


def round_ring(r, m, d):
    return Paint(lambda f: [f.set(x, y, T(m, d)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < r] and None)


def rupture(f):
    """The exhaust's relief diaphragm: a bolted ring round a thin scored disc."""
    fill("char", 1.2)(f), round_bolts(10, 7.3)(f), round_ring(5.6, "stainless", 0)(f)
    for i in range(f.w):
        for x, y in ((i, i), (i, f.h - 1 - i)):
            if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 5:
                add(f, x, y, -1)


def manhole(f):
    cx, cy = f.w / 2, f.h / 2 + 3
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - cx, y + .5 - cy)
            if r < 7.6:
                f.set(x, y, T("graphite", 1.6 if r > 5 else 1))
    for k in range(10):
        a = math.tau * k / 10
        f.set(int(cx + 6.2 * math.cos(a)), int(cy + 6.2 * math.sin(a)), T("steel", 1))


def grille(f):
    """A guard over the exciter's fan: a plain cross."""
    for y in range(f.h):
        for x in range(f.w):
            a, c = abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)
            f.set(x, y, T("graphite", 2.4) if min(a, c) < 1 and math.hypot(a, c) > 2.5 else None)


def blades(f):
    """Five broad blades on a hub, one of them marked."""
    for y in range(f.h):
        for x in range(f.w):
            a, c = x + .5 - f.w / 2, y + .5 - f.h / 2
            r, q = math.hypot(a, c), (math.atan2(c, a) / math.tau * 5 + 5) % 5
            if r < 2.3:
                f.set(x, y, T("steel", 1))
            else:
                f.set(x, y, (T("stencil", 1) if q < 1 and r > 5.6 else T("steel", -.6 if q % 1 < .4 else -1.6)) if r < 8 and q % 1 < .62 else None)


def panel(f):
    """A lit trend, three meters, a row of lamps, a locker below."""
    f.rect(2, 2, 18, 10, T("ink"))
    f.rect(3, 3, 16, 8, ("cold", 2, 1))
    for x in range(1, 15):
        f.set(3 + x, 8 - (0, 0, 1, 2, 4, 4, 3, 3, 4, 4, 4, 3, 3, 4)[x - 1], ("cold", 6, 1))
    f.rect(4, 9, 9, 1, ("cold", 4, 1))
    for x, at in ((3, 1), (9, 2), (15, 3)):         # edgewise meters, each needle in its own place
        f.rect(x, 13, 5, 5, T("stencil", 1))
        f.rect(x, 17, 5, 1, T("steel", -1))
        f.rect(x + at, 14, 1, 3, T("ink"))
    for i, t in enumerate((("go", 0, 1), ("go", 0, 1), ("amber", 0, 1), ("cold", 4, 1))):
        f.set(4 + 4 * i, 20, t), f.set(5 + 4 * i, 20, t)
    door(2, 23, 18, 6)(f)


def models():
    return [turbine()]
