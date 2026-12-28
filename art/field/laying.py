"""How floors, made ground, soils, plants and wild things are laid: the rules, as code to copy.

Nothing here is random and nothing is kept: what a tile shows follows from its place and
from what lies beside it. x runs east and z south, in tiles; both may be negative, and a
shift rounds down, as `>>` does in Java. Lengths are pixels, 32 to a tile, 16 to a block.

A world is a function at(x, z) that names what a tile is: the key of one of the items
below, GROUND for anything natural that is as high, DROP for a liquid or empty space. A
hazard floor laid as `...-right` in the save is named with "/right" after its key.

quads(at, x, z) is what to draw for one tile, each (sheet, face, pos, uv): four corners,
top-left, bottom-left, bottom-right, top-right as seen from outside, first as x, y, z from
the tile's north-west corner with y 0 at the top of the ground, then as texels in the sheet.
Every piece of a run (tops, sides, strips) goes on from tile to tile within a patch of 8 by
8, so neighbours that show the same sheet can be joined into one quad: a whole patch, which
is one of Minecraft's chunks, needs a single quad for its top. `join` does that.

build.py --check draws every model again from the sheets with these functions, compares
them, and keeps laying.json, a table of answers for a test in another language."""
from kit.paint import hash_
from body import stride
from items import ITEMS

GROUND, DROP = "ground", "drop"
N, E, S, W = (0, -1), (1, 0), (0, 1), (-1, 0)
SIDES = {"north": N, "east": E, "south": S, "west": W}
P = 32
LAID = {k: it["laid"] for k, it in ITEMS.items() if it["laid"]}


def item_of(name):
    return name.partition("/")[0]


def rule_of(name):
    return LAID.get(item_of(name), {}).get("rule")


# ---- which piece of the drawing ---------------------------------------------------------
def floor_patch(x, z):
    """A floor's place in its sheet. Any two by two patches are all four of them."""
    k = ((x >> 3) + 2 * (z >> 3)) & 3
    return (k & 1) * 256 + (x & 7) * P, (k >> 1) * 256 + (z & 7) * P


def ground_patch(x, z):
    """Made ground's place in its sheet; 32-bit arithmetic, as Java's int with >>>."""
    m = 0xffffffff
    h = ((x >> 3) * 0x9E3779B1 ^ (z >> 3) * 0x85EBCA77) & m
    h = (h ^ h >> 15) * 0x2C1B3C6D & m
    f = (h ^ h >> 12) & 3
    return ((x & 7) + 8 * (f & 1)) * P, ((z & 7) + 8 * (f >> 1)) * P


def soil_corner(x, z):
    """The kind, 0 or 1, of the corner at a tile's north-west. `hash_` is in kit/paint.py: FNV-1a over the low
    16 bits of each number, 32-bit, then h ^= h >>> 13; h *= 0x5bd1e995; h ^= h >>> 15."""
    return hash_(x, z, 91) >> 5 & 1


def soil_shape(x, z):
    """A soil's shape code."""
    return soil_corner(x, z) | soil_corner(x + 1, z) << 1 | soil_corner(x, z + 1) << 2 | soil_corner(x + 1, z + 1) << 3


def plant_turn(x, z):
    """A plant's direction, 0 to 15, clockwise about the middle of its footprint; x, z is the footprint's
    north-west tile. It keeps it through all its stages."""
    return hash_(x, z, 17) >> 4 & 15


def plant_stage(grown):
    """A plant's shape code, from how far it has grown, 0 to 1. The design says only that 4 is ripe."""
    return 4 if grown >= 1 else int(grown * 4)


def wild(key, px, pz):
    """How a thing that grew or fell where it is stands: its direction in `turns`-ths of a circle, clockwise, and its size.
    px, pz is its position as the core holds it, in 1/256 tile, for these do not stand on the grid."""
    it = LAID[key]
    lo, hi = it["scale"]
    return (hash_(px, pz, 23) >> 4) % it["turns"], lo + (hi - lo) * (hash_(px, pz, 24) >> 4 & 255) / 255


def look(key, px, pz):
    """Which of its `looks` a rock wears: its shape code. px, pz as for `wild`."""
    return (hash_(px, pz, 25) >> 4) % LAID[key].get("looks", 1)


COMPASS = ("north", "east", "south", "west")
CLIFF_LOOKS = (2, 1, 1, 1, 1, 1)
CLIFF_WAYS = ["%s-to-%s" % (a, b) for a in (*COMPASS, "none") for b in (*COMPASS, "none") if a != b]
CLIFF_ENDS = ((True, True), (False, True), (True, False), (False, False))


def cliff_ends(at, x, z):
    """Whether the cliff at x, z has another where it comes from, and where it goes to. `at(x, z)` is the orientation of the
    cliff whose middle is there, such as "north-to-west", or None. Neighbours are 4 tiles away."""
    out = []
    for k, side in enumerate(at(x, z).split("-to-")):
        i, j = SIDES.get(side, (0, 0))
        n = at(x + 4 * i, z + 4 * j) if side != "none" else None
        out.append(bool(n) and n.split("-to-")[1 - k] == COMPASS[(COMPASS.index(side) + 2) % 4])
    return tuple(out)


def cliff(orientation, x, z, ends=(True, True)):
    """The shape code of a cliff and its direction, 0 to 15. Where no neighbour is, at `ends`, it runs out into the ground.
    The code is one of the six shapes, 0 straight, 1 turning left, 2 turning right, 3 beginning, 4 ending, 5 alone, and
    8 more for its other look."""
    a, b = (COMPASS.index(s) if s != "none" and e else None for s, e in zip(orientation.split("-to-"), ends))
    if a is None and b is None:
        a, b = (COMPASS.index(s) if s != "none" else None for s in orientation.split("-to-"))
        shape, turn = 5, a - 3 if a is not None else b - 1
    elif a is None:
        shape, turn = 3, b - 1
    elif b is None:
        shape, turn = 4, a - 3
    else:
        shape, turn = {2: 0, 1: 1, 3: 2}[(b - a) % 4], a - 3
    return shape + 8 * ((hash_(x, z, 41) >> 4) % CLIFF_LOOKS[shape]), turn % 4 * 4


def crater(orientation, x, z):
    """The shape code and the direction, 0 to 15, of a piece of a crater's rim. These lie in rings, off the grid, and are turned
    by eighths; each overlaps the next."""
    a, b = ((COMPASS.index(s) if s != "none" else None) for s in orientation.split("-to-"))
    a, b = (b + 2) % 4 if a is None else a, (a + 2) % 4 if b is None else b
    at, to = 4 * ((a + 1) % 4), 4 * ((b - 1) % 4)   # the way it goes as it comes in, and as it leaves; between them it lies
    return 6 + 8 * ((hash_(x, z, 41) >> 4) % 2), (at + ((to - at + 8) % 16 - 8) // 2) % 16


def ore_step(key, amount):
    """How rich a tile of ore is drawn, 0 to 5, from what is left in it."""
    return sum(amount >= n for n in LAID[key]["steps"])


def ore_patch(x, z, step):
    """An ore's place in its sheet: six drawings of 8 by 8 tiles, three to a row, the poorest first."""
    return step % 3 * 256 + (x & 7) * P, step // 3 * 256 + (z & 7) * P


def ore_lumps(x, z, step):
    """The shape code of the lumps that stand on a tile of ore, and their direction, 0 to 15. The code holds the step and
    one of four arrangements, of which one is bare; a tile keeps its own as it is mined out."""
    h = hash_(x, z, 31) >> 4
    return step + 8 * (h & 3), (h >> 2 & 3) * 4


# ---- quads --------------------------------------------------------------------------------
def flat(sheet, x0, z0, x1, z1, y, uv, face="up"):
    """A level quad. `uv` is given for its north-west, south-west, south-east and north-east corners."""
    pos = [(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)]
    if face == "down":                              # from below, south is at the top of the page
        pos, uv = [pos[i] for i in (1, 0, 3, 2)], [uv[i] for i in (1, 0, 3, 2)]
    return sheet, face, pos, list(uv)


def upright(sheet, side, y1, y0, u0, u1, v0, v1, inset=0, inward=False):
    """A side of the tile, whole width, u running to the right as seen from outside."""
    a, b, i = 0, P, inset
    pts = {"south": ((a, b - i), (b, b - i)), "north": ((b, i), (a, i)), "east": ((b - i, b), (b - i, a)), "west": ((i, a), (i, b))}[side]
    if inward:                                      # the same drawing from behind
        pts, u0, u1, side = pts[::-1], u1, u0, {"north": "south", "south": "north", "east": "west", "west": "east"}[side]
    (ax, az), (bx, bz) = pts
    return sheet, side, [(ax, y1, az), (ax, y0, az), (bx, y0, bz), (bx, y1, bz)], [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]


def rect(u0, v0, u1, v1):
    return (u0, v0), (u0, v1), (u1, v1), (u1, v0)


def strip(sheet, side, w, y, u, v, out=0, cut=(0, 0)):
    """A strip w wide lying along a side, `out` of it past the edge. u, v: its row 0, which is its inner side, at the left
    end as seen from outside. `cut` shortens the left and the right end."""
    a, b = cut[0], P - cut[1]
    i, o = P - w + out, P + out                     # its inner and outer edge, as on the south side
    at = {"south": lambda s, d: (s, d), "north": lambda s, d: (P - s, P - d), "east": lambda s, d: (d, P - s), "west": lambda s, d: (P - d, s)}[side]
    c = {at(s, d): (u + s, v + d - i) for s in (a, b) for d in (i, o)}
    (x0, z0), (x1, z1) = min(c), max(c)
    return flat(sheet, x0, z0, x1, z1, y, (c[x0, z0], c[x0, z1], c[x1, z1], c[x1, z0]))


# ---- floors --------------------------------------------------------------------------------
KERB_ROW, LINE_ROW, CORNER_ROW = 16, 24, 32
LIFT = {"line": .06, "edge": .16}                   # east and west strips .05 more; the least that does not flicker is the game's to say


def rank(name):
    """Between two floors the higher one draws the seam, once."""
    return LAID[item_of(name)]["rank"] if rule_of(name) == "floor" else 0


def floor_sheet(at, x, z):
    """Lining paint is worn where a hazard floor has its own kind all round it."""
    name = at(x, z)
    key, _, hand = name.partition("/")
    inside = LAID[key]["line"] and all(item_of(at(x + a, z + b)) == key for a in (-1, 0, 1) for b in (-1, 0, 1))
    return "sheet" + "_inside" * bool(inside) + "_right" * (hand == "right")


def floor(at, x, z):
    key = item_of(at(x, z))
    it, u, v = LAID[key], *floor_patch(x, z)
    out = [flat(floor_sheet(at, x, z), 0, 0, P, P, 0, rect(u, v, u + P, v + P))]
    a = {"north": (x & 7) * P, "south": (x & 7) * P, "west": (z & 7) * P, "east": (z & 7) * P}      # counted toward east and south on every side
    for side, d in SIDES.items():
        if at(x + d[0], z + d[1]) == DROP:          # deeper than one block: rows 12 to 15 again and again
            back = side in ("north", "east")        # there the columns run right to left
            out.append(upright("edge", side, 0, -16, a[side] + P * back, a[side] + P * (not back), 0, 16))

    def lower(n):
        return rank(n) < it["rank"]

    def other(n):
        return bool(it["line"]) and item_of(n) != key and not lower(n)
    for what, test, row, w, corner in (("line", other, LINE_ROW, it["line"], 8), ("edge", lower, KERB_ROW, it["edge"], 0)):
        on = {s: test(at(x + d[0], z + d[1])) for s, d in SIDES.items()}
        for side in SIDES:
            if on[side]:                            # row 0 is the outside; mirrored across the strip, never along it
                c = {"north": ((0, 0), (0, w), (P, w), (P, 0)), "south": ((0, w), (0, 0), (P, 0), (P, w)),
                     "west": ((0, 0), (P, 0), (P, w), (0, w)), "east": ((0, w), (P, w), (P, 0), (0, 0))}[side]
                x0, z0, x1, z1 = {"north": (0, 0, P, w), "south": (0, P - w, P, P), "west": (0, 0, w, P), "east": (P - w, 0, P, P)}[side]
                out.append(flat("edge", x0, z0, x1, z1, LIFT[what] + (.05 if side in ("west", "east") else 0), [(a[side] + i, row + j) for i, j in c]))
        for ns, dz in (("north", -1), ("south", 1)):
            for ew, dx in (("west", -1), ("east", 1)):
                if not on[ns] and not on[ew] and test(at(x + dx, z + dz)):
                    x0, z0 = (0 if dx < 0 else P - w), (0 if dz < 0 else P - w)         # drawn for the north-west: mirror it for the others
                    us, vs = ((0, w) if dx < 0 else (w, 0)), ((0, w) if dz < 0 else (w, 0))
                    out.append(flat("edge", x0, z0, x0 + w, z0 + w, LIFT[what], [(corner + us[i], CORNER_ROW + vs[j]) for i, j in ((0, 0), (0, 1), (1, 1), (1, 0))]))
    return out


# ---- made ground --------------------------------------------------------------------------
HAIR = .25                                          # as far as a strip lies above a top that is flush with it
ENDS = {"south": ("west", "east"), "north": ("east", "west"), "east": ("south", "north"), "west": ("north", "south")}       # left and right, from outside


def along(side, x, z):
    """Where along an edge drawing a tile's side begins."""
    return P * {"south": x & 7, "north": 7 - (x & 7), "east": 7 - (z & 7), "west": z & 7}[side]


def ground_strip(at, x, z, side):
    """What lies along a side of a tile of made ground: "lip" at a drop, "verge" at natural ground, or nothing."""
    n = at(x + SIDES[side][0], z + SIDES[side][1])
    return "lip" if n == DROP else "verge" if n == GROUND and "verge" in LAID[item_of(at(x, z))] else None


def ground(at, x, z):
    key = item_of(at(x, z))
    it, u, v = LAID[key], *ground_patch(x, z)
    proud, truss = it["proud"], "truss" in it
    out = [flat("top", 0, 0, P, P, 0, rect(u, v, u + P, v + P))]
    on = {s: ground_strip(at, x, z, s) for s in SIDES}
    open_ = [s for s, d in SIDES.items() if item_of(at(x + d[0], z + d[1])) != key]
    for side in SIDES:
        if not on[side]:
            continue
        a = along(side, x, z)
        if on[side] == "lip":                       # deeper than two blocks: the lowest 16 rows again and again
            h = P if truss else P + proud
            out.append(upright("side", side, proud, proud - h, a, a + P, 0, h))
        w, past = it[on[side]]
        left, right = (on[s] for s in ENDS[side])
        y = proud or HAIR
        if side in ("east", "west"):                # these keep their length, and turn the corner in the drawing
            out.append(strip(on[side], side, w, y, a, w * (bool(left) + 2 * bool(right)), past))
        else:                                       # these stop short of them
            out.append(strip(on[side], side, w, y, a, 0, past, [it[e][0] - it[e][1] if e else 0 for e in (left, right)]))
    if proud:
        w = it["lip"][0]
        for ns, dz in (("north", -1), ("south", 1)):
            for ew, dx in (("west", -1), ("east", 1)):
                if ns not in open_ and ew not in open_ and at(x + dx, z + dz) == DROP:  # drawn for the south-east
                    x0, z0 = (0 if dx < 0 else P - w), (0 if dz < 0 else P - w)
                    us, vs = ((w, 0) if dx < 0 else (0, w)), ((w, 0) if dz < 0 else (0, w))
                    out.append(flat("corner", x0, z0, x0 + w, z0 + w, proud, [(us[i], vs[j]) for i, j in ((0, 0), (0, 1), (1, 1), (1, 0))]))
    if truss:
        a, b = (x & 3) * P, (z & 3) * P
        out.append(flat("under", 0, 0, P, P, -5, mirrored(a, b), "down"))
        for side in open_ if len(open_) < 4 else ():        # the truss from behind, up to the underside
            a = along(side, x, z)
            out.append(upright("side", side, -5, -31, a, a + P, 6, 32, 1, True))
        if open_:
            a, b = (x & 1) * P, (z & 1) * P
            out.append(flat("rim", 0, 0, P, P, -31, mirrored(a, b), "down"))
            if len(open_) != 3:
                out.append(flat("rim", 0, 0, P, P, -28, rect(a, b, a + P, b + P)))
    return out


def ore_rim(x, z):
    """The richest a tile at the edge of a patch is drawn, 1 to 3: a full sheet that stops there would show its straight side."""
    return 1 + (hash_(x, z, 32) >> 4) % 3


def ore_shown(at, x, z):
    """The step to draw for the tile of ore named "key/step" at x, z, sheet and lumps alike."""
    key, _, step = at(x, z).partition("/")
    return int(step) if all(item_of(at(x + a, z + b)) == key for a, b in SIDES.values()) else min(ore_rim(x, z), int(step))


def ore(at, x, z):
    """One tile of ore named "key/step": a level sheet just over the ground, of whatever kind that is."""
    u, v = ore_patch(x, z, ore_shown(at, x, z))
    return [flat("sheet", 0, 0, P, P, HAIR, rect(u, v, u + P, v + P))]


def mirrored(a, b):
    """A drawing seen from below: its top row lies along the south edge."""
    return (a, b + P), (a, b), (a + P, b), (a + P, b + P)


def quads(at, x, z):
    """Everything to draw for the tile of floor, made ground or ore at x, z; an ore's lumps are a model of their own."""
    return {"floor": floor, "ground": ground, "ore": ore}[rule_of(at(x, z))](at, x, z)


# ---- fewer quads ----------------------------------------------------------------------------
def join(tiles):
    """Neighbouring quads made one, row by row and then column by column. `tiles` is {(x, z): quads}; positions come
    back counted from tile 0, 0. Two join if they have a sheet, a plane and an edge in common and their texels run on.
    The game must also keep apart what is lit differently."""
    out = [(q[0], q[1], [(a + x * P, b, c + z * P) for a, b, c in q[2]], list(q[3])) for (x, z), qs in tiles.items() for q in qs]
    for left in (True, False):                      # corners are top-left, bottom-left, bottom-right, top-right
        old, new = (0, 1), (3, 2)
        if not left:
            old, new = (0, 3), (1, 2)
        starts = {}
        for q in out:
            starts[q[0], q[1], *(tuple(q[2][i]) for i in old), *(tuple(q[3][i]) for i in old)] = q
        gone = set()
        for q in out:
            while id(q) not in gone:
                n = starts.get((q[0], q[1], *(tuple(q[2][i]) for i in new), *(tuple(q[3][i]) for i in new)))
                if n is None or n is q or id(n) in gone:
                    break
                for i in new:
                    q[2][i], q[3][i] = n[2][i], n[3][i]
                gone.add(id(n))
        out = [q for q in out if id(q) not in gone]
    return out


# ---- for a test in another language -----------------------------------------------------------
WILD = ("tree-01",)
PLACES = [(0, 0), (1, 0), (0, 1), (7, 7), (8, 0), (0, 8), (-1, -1), (-8, 3), (-9, -17), (100, -250), (1234, 987), (-4096, 2047)]


def answers():
    """The rules at a few places, and all the quads of the middle of a few 3 by 3 pieces of world."""
    out = {"places": [{"x": x, "z": z, "floor_uv": floor_patch(x, z), "ground_uv": ground_patch(x, z), "soil_shape": soil_shape(x, z), "plant_turn": plant_turn(x, z), "ore_uv": ore_patch(x, z, 4), "ore_lumps": ore_lumps(x, z, 4), "ore_rim": ore_rim(x, z)}
                      for x, z in PLACES],
           "wild": [{"key": k, "px": x, "pz": z, "turn": wild(k, x, z)[0], "scale": round(wild(k, x, z)[1], 4)} for k in WILD for x, z in ((0, 0), (384, -128), (-5121, 70003))],
           "ore_steps": [{"key": k, "amount": n, "step": ore_step(k, n)} for k in ("iron-ore", "uranium-ore") for n in (1, 99, 100, 150, 1299, 1300, 3670, 5499, 5500, 90000)],
           "looks": [{"key": k, "px": x, "pz": z, "look": look(k, x, z)} for k in ("big-rock", "vulcanus-chimney", "fulgurite") for x, z in ((0, 0), (384, -128), (-5121, 70003))],
           "cliffs": [{"way": w, "x": x, "z": z, "ends": e, "shape": s, "direction": d} for i, w in enumerate(CLIFF_WAYS) for e in CLIFF_ENDS
                      for x, z in ((4 * i - 38, 2 + 4 * i),) for s, d in (cliff(w, x, z, e),)],
           "craters": [{"way": w, "x": x, "z": z, "shape": s, "direction": d} for i, w in enumerate(CLIFF_WAYS) for x, z in ((3 * i - 20, 7 * i),) for s, d in (crater(w, x, z),)],
           "strides": [{"rate": r, "phase": p, "scale": s, "lift": h, "travel": t, "turned": [round(v, 4) for v in stride({"rate": r, "phase": p, "scale": s, "lift": h}, t)]}
                       for r, p, s, h in ((1.2, 0, 24, 20), (.55, .5, 17, 16)) for t in (0, .1, .49, .5, .51, .7, .9, 1.3, 1000.25)], "worlds": []}
    a, b, g, d = "concrete", "refined-concrete", GROUND, DROP
    h, r, f, s, l = "hazard-concrete", "hazard-concrete/right", "foundation", "space-platform-foundation", "landfill"
    for x, z, rows in ((3, 5, (g, g, g, a, a, a, a, a, a)), (-1, -9, (b, b, b, a, a, g, a, a, g)), (3, 5, (h,) * 9), (4, 0, (a, a, a, h, r, h, h, h, b)),
                       (0, 0, (g, a, a, a, a, a, a, a, a)), (8, 8, (d, d, d, "stone-brick", "stone-brick", d, "stone-brick", "stone-brick", d)),
                       (0, 0, (f,) * 9), (-1, 6, (f, f, d, f, f, f, f, f, f)), (2, 2, (d, d, d, d, s, d, d, d, d)), (5, -3, (s, s, s, s, s, s, s, d, d)),
                       (1, 1, (g, g, g, l, l, d, l, l, d)), (6, 1, (d, d, d, "ice-platform", "ice-platform", d, "ice-platform", "ice-platform", d)),
                       (3, 5, ("iron-ore/5",) * 9), (3, 5, ("iron-ore/5", g, "iron-ore/5", "iron-ore/3", "iron-ore/5", "iron-ore/4", g, "coal/5", g)), (-1, -9, ("uranium-ore/0",) * 9)):
        at = {(x + i, z + j): rows[(j + 1) * 3 + i + 1] for i in (-1, 0, 1) for j in (-1, 0, 1)}
        out["worlds"].append({"x": x, "z": z, "around": rows, "quads": [{"sheet": q[0], "face": q[1], "pos": q[2], "uv": q[3]} for q in quads(lambda i, k: at[i, k], x, z)]})
    return out
