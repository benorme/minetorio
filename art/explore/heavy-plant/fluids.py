"""Fluids: clad process pipe on sleepers, and a welded vertical storage tank."""
from kit import Model, anim
from kit.paint import Paint, rect
from painters import T, bare, concrete, courses, flat, ladder, plate, px, railing, strapped

Y, R = 6, 3


def tube(p, a0, a1, axis):
    """Clad pipe, 6 across: a body with a narrower strip on top, so it reads round
    from the side and from above. Aluminium: a highlight along the top, a strap every 8."""
    body = flat("alu") + Paint(lambda f: f.rect(0, f.h - 1, f.w, 1, T("alu", -1)))
    top = flat("alu", 1)
    if axis == "z":
        p.box((5, 3, a0), (11, 8, a1), body, up=flat("alu"), only=("up", "east", "west")).noedge = True
        p.box((6, 8, a0), (10, 9, a1), top, only=("up", "east", "west")).noedge = True
    else:
        p.box((a0, 3, 5), (a1, 8, 11), body, up=flat("alu"), only=("up", "north", "south")).noedge = True
        p.box((a0, 8, 6), (a1, 9, 10), top, only=("up", "north", "south")).noedge = True


def flange(p, side):
    lo, hi, inward = {"north": ((4, 2, 0), (12, 10, 1), "south"), "south": ((4, 2, 15), (12, 10, 16), "north"),
                      "west": ((0, 2, 4), (1, 10, 12), "east"), "east": ((15, 2, 4), (16, 10, 12), "west")}[side]
    faces = ("up", "east", "west") if side in ("north", "south") else ("up", "north", "south")
    p.box(lo, hi, flat("steel", -1), only=faces + (inward,))


def pipe():
    m = Model("pipe", (1, 1), "pipe")
    straight_ns, straight_ew = [5, 1, 4], [10, 2, 8]
    other = [c for c in range(16) if c not in straight_ns + straight_ew]
    sleeper = concrete(-1)
    p = m.part("run_ns", shapes=straight_ns)
    tube(p, 4, 12, "z")
    p.box((4, 0, 6), (12, 3, 10), sleeper, only=("north", "south", "east", "west", "up"))
    p = m.part("run_ew", shapes=straight_ew)
    tube(p, 4, 12, "x")
    p.box((6, 0, 4), (10, 3, 12), sleeper, only=("north", "south", "east", "west", "up"))
    p = m.part("fitting", shapes=other)
    for lo, hi in (((5, 3, 6), (11, 9, 10)), ((6, 3, 5), (10, 9, 11))):       # a round hub the size of the pipe
        p.box(lo, hi, flat("alu", -1), up=flat("alu", 0), only=("up", "north", "south", "east", "west"))
    p.box((5, 0, 5), (11, 3, 11), sleeper, only=("north", "south", "east", "west"))
    ends = {"north": (0, 4, "z"), "south": (12, 16, "z"), "west": (0, 4, "x"), "east": (12, 16, "x")}

    def arm(p, side):
        a0, a1, axis = ends[side]
        tube(p, a0, a1, axis)
        flange(p, side)
    m.connect(None, arm)
    return m


def roofplates(f):
    c = (f.w - 1) / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x - c, y - c
            if abs(dx) < .6 or abs(dy) < .6 or abs(abs(dx) - abs(dy)) < .7:
                f.step(x, y, -1)


def tank():
    m = Model("storage-tank", (3, 3), "none", pose={"progress": .6})
    b = m.part("body")
    b.box((1, 0, 1), (47, 2, 47), concrete(-1))
    shell = courses("alu", 7, 0, "charcoal") + Paint(lambda f: f.rect(0, 0, f.w, 1, T("charcoal", 0)))
    roof = flat("alu", 0) + Paint(roofplates)
    b.cyl((24, 2, 24), 22, 28, shell, cap=roof)                     # shell: four plate courses
    b.cyl((24, 30, 24), 19, 2, flat("alu", -1), cap=roof)           # stepped roof
    b.cyl((24, 32, 24), 11, 2, flat("alu", -1), cap=flat("alu", 1) + px(3, 12, "charcoal", 0, 4, 4) + px(4, 13, "steel", -1, 2, 2))
    b.box((23, 34, 23), (26, 36, 26), flat("charcoal", 1))          # vent
    board = flat("stencil", 1) + Paint(lambda f: [f.set(x, y, T("ink")) for y in range(1, f.h, 2) for x in range(2 if y % 4 == 1 else 1, f.w)] and None)
    b.box((27, 6, 46), (30, 29, 47), flat("stencil", 0), south=board)   # float-gauge board
    b.box((18, 2, 46), (23, 35, 47), ladder(), only=("north", "south", "east", "west", "up"))      # ladder
    b.box((12, 34, 40), (30, 39, 41), railing(), only=("north", "south", "east", "west", "up"))    # roof handrail
    stub = flat("alu", -1)
    for c, axis, lo, hi in (((8, Y, 0), "z", (4, 2, 0), (12, 10, 1)), ((40, Y, 38), "z", (36, 2, 47), (44, 10, 48)),
                            ((0, Y, 8), "x", (0, 2, 4), (1, 10, 12)), ((38, Y, 40), "x", (47, 2, 36), (48, 10, 44))):
        b.cyl(c, R, 10, stub, axis=axis, only=("up", "north", "south", "east", "west"))    # port stubs
        b.box(lo, hi, flat("steel", -1), only=("up", "north", "south", "east", "west"))
    for x, z in ((7, 5), (39, 42), (4, 7), (42, 39)):
        b.box((x, 9, z), (x + 2, 11, z + 2), flat("charcoal"))      # valve stems and handwheels
        b.box((x - 1, 11, z - 1), (x + 3, 12, z + 3), flat("steel", 0))
    mark = m.part("gauge", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=18))
    mark.box((26, 8, 47), (31, 10, 48), flat("orange", 1))
    return m


def models():
    return [pipe(), tank()]
