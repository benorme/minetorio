"""Solar panel: a single-axis tracker. Eight framed modules on one torque tube
that runs north to south through every tile, held by ballasted skids. The table
rolls from east to west with the day."""
import painters
import palette
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, door, fill, h01, hseam, light, louvre, plate, pocket, shade, text
from shapes import skid

PAINTS = {"cell": "#1b283c"}                                     # coated silicon: blue only where light catches it
painters.PALETTE = palette.make(PAINTS)
painters.ERA["solar-panel"] = painters.NEW                       # a late machine that stands in dirt

SEEN = ("up", "north", "south", "east", "west")               # nobody sees under these
AXIS = 36                                                        # height of the torque tube's centre
MODULE = 24                                                      # 22 of module and a 2 gap: four to a tile, even across the joint
TURN = 35                                                        # the table stops this far over, morning and evening


def modules(outer):
    """Four modules, 2.6 by 1.4 m: a bright frame, ten by five cells. `outer` is
    the side away from the tube, where rain leaves the dust."""
    def fn(f):
        for y in range(f.h):
            n, v = divmod(y, MODULE)
            for x in range(f.w):
                if v >= 22:
                    f.set(x, y, None)                            # the gap, right through
                    continue
                o = x if outer == "west" else f.w - 1 - x        # 0 at the outer edge
                if v in (0, 21) or x in (0, f.w - 1):
                    f.set(x, y, T("alu", 1.2 if v == 0 or o == 0 else .5))
                    continue
                cx, cy = (x - 1) % 4, (v - 1) % 4
                k = .36 * (h01((x - 1) // 4 + (50 if outer == "west" else 0), (v - 1) // 4 + 7 * n, 3) - .5) + .3 * (h01(n, outer == "west", 9) - .5)
                if cx == 3 and cy == 3:
                    k += 2.1                                     # the bare corner between four cells
                elif cx == 3 or cy == 3:
                    k += .95
                if x == f.w // 2:
                    k += .8                                      # the half-cut joint
                f.set(x, y, T("cell", k))
                if o < 3 and h01(o, y, 4) > .25 + .3 * o:        # a thin line of dust against the frame
                    f.set(x, y, T("dirt", -1.2 - .4 * o))
    return Paint(fn)


def backs(f):
    """Pale backsheet, frame returns, a junction box and its lead to the tube."""
    for y in range(f.h):
        v = y % MODULE
        for x in range(f.w):
            if v >= 22:
                f.set(x, y, None)
            else:
                e = v in (0, 1, 20, 21) or x in (0, 1, f.w - 2, f.w - 1)
                f.set(x, y, T("alu", -.2) if e else T("radome", -.4))
    for n in range(4):
        y = n * MODULE
        f.rect(f.w // 2 - 3, y + 4, 6, 3, T("rubber", 0))
        f.rect(4, y + 5, f.w - 8, 1, T("rubber", 0))


def panel():
    m = Model("solar-panel", (3, 3), "none", res=32, contact=0, pose={"progress": .2})
    b = m.part("body")
    olive, char = fill("kiosk", .3), fill("char", 0)
    # cable trunks on the ground, meeting the next tile's on all four sides
    trunk = fill("char", -.3) + shade(0, 0, 96, 1, .8)
    for lo, hi in (((0, 0, 46), (96, 3, 50)), ((46, 0, 0), (50, 2, 96))):
        b.box(lo, hi, trunk, up=fill("char", .3) + Paint(lambda f: [add(f, i, j, -1.5) for j in range(f.h) for i in range(f.w) if max(i, j) % 32 == 16] and None))
    for z in (16, 80):
        skid(b, (12, z - 4), (84, z + 4), 0, 5, "kiosk", up=fill("kiosk", .5) + bolts(y=1, pitch=6), ns=pocket(24, -35, y=1, h=2), d=.1)
        for x in (14, 66):                                       # ballast, cast in a yard and set down here
            c = fill("concrete", -.2)
            b.box((x, 5, z - 7), (x + 16, 14, z + 7), c, north=c + text("1T", 4, 2, "ink", .5), south=c + text("1T", 4, 2, "ink", .5),
                  up=fill("concrete", .3) + box(4, 5, 8, 4, "concrete", -2.4) + box(4, 6, 8, 1, "steel", -.4), only=SEEN)
        b.box((45, 5, z - 3), (51, 30, z + 3), fill("galv", -.4) + shade(2, 0, 2, 25, -1.2) + bolts(y=22, pitch=3, start=1))
        b.box((42, 28, z - 4), (54, 33, z + 4), olive + bolts(y=1, pitch=3, start=1), only=SEEN)
    # the drive's cabinet: combiner box below, slewing gear on top
    side = olive + louvre(2, 4, 8, 6)
    front = olive + door(2, 2, 14, 20) + light(5, 5, 2, 1, "go", 0) + box(9, 5, 4, 3, "safety", 1) + plate(6, 11, 6, 3)
    b.box((39, 3, 42), (57, 27, 54), olive, north=front, south=front, east=side, west=side, up=fill("kiosk", .6))
    b.box((42, 27, 43), (54, 31, 53), char + hseam(1), only=SEEN[1:])

    t = m.part("table", anim=anim("swing", (48, AXIS, 48), (0, 0, 1), "progress", scale=2 * TURN, offset=-TURN))
    tube = fill("kiosk", .3) + bolts(x=1, pitch=24, start=0) + bolts(x=4, pitch=24, start=0)
    t.box((45, AXIS - 3, 0), (51, AXIS + 3, 96), fill("kiosk", .1), up=tube)
    t.box((43, AXIS - 5, 45), (53, AXIS + 5, 51), char + bolts(y=1, pitch=3, start=1))
    for n in range(4):
        z = n * MODULE + 11
        t.box((8, AXIS + 3, z), (88, AXIS + 5, z + 3), fill("galv", -.6))
    for x, o in ((4, "west"), (50, "east")):
        q = t.box((x, AXIS + 5, 1), (x + 42, AXIS + 7, 95), fill("alu", .4), up=modules(o), down=Paint(backs),
                  east=Paint(lambda f: [f.set(i, j, None if i % MODULE >= 22 else T("alu", .4)) for j in range(f.h) for i in range(f.w)] and None),
                  west=Paint(lambda f: [f.set(i, j, None if i % MODULE >= 22 else T("alu", .4)) for j in range(f.h) for i in range(f.w)] and None))
        q.clean = q.plain = True
    return m


def models():
    return [panel()]
