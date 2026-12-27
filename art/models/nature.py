"""Ground cover: trees, rocks, ore, cliffs, vents, fish. These appear in
hundreds of thousands, so quads are counted. Every model has the `variant`
shape key; the mod picks one of `variants` by hashing the position."""
from tp_art import paint as P
from tp_art.model import Model

TRUNK_FACES = ("north", "south", "east", "west")
CROWN = ("north", "south", "east", "west", "up")


def grow(m, v, form, leaf, trunk, seed):
    """One tree variant. Crowns are cut-out boxes with no underside."""
    p = m.part("v%d" % v, shapes=[v])
    c = 8 * m.footprint[0]
    j = (0, 3, -2)[v]                                   # height jitter

    def stem(h, w=2, dx=0):
        p.box((c - w + dx, 0, c - w), (c + w + dx, h, c + w), P.bark(trunk), only=TRUNK_FACES, solid=False)

    def tuft(dx, dz, r, y0, y1, k=0, drip=False):
        ramp, _, ember = leaf.partition("+")
        q = seed + v * 7 + k
        p.box((c + dx - r, y0, c + dz - r), (c + dx + r, y1, c + dz + r), P.leaves(ramp, q, drip, ember=ember or None),
              up=P.leaves(ramp, q, crown=True, ember=ember or None), only=CROWN, solid=False)
    s = (1, -1, 1)[v]
    e = (1, 1, -1)[v]
    if form == "round":
        stem(16 + j)
        tuft(-3 * s, 2 * e, 8, 14 + j, 27 + j), tuft(5 * s, -4 * e, 6, 18 + j, 32 + j, 1), tuft(-1 * s, -6 * e, 5, 12 + j, 22 + j, 2)
    elif form == "fir":
        stem(12)
        tuft(s, 0, 10, 9 + j, 18 + j), tuft(-s, e, 7, 18 + j, 29 + j, 1), tuft(0, 0, 3, 29 + j, 42 + j, 2)
    elif form == "poplar":
        stem(10)
        tuft(0, 0, 5, 8, 34 + j * 2), tuft(2 * s, -2 * e, 4, 20, 46 + j * 2, 1)
    elif form == "flat":
        stem(27 + j)
        tuft(-4 * s, 3 * e, 9, 25 + j, 31 + j), tuft(7 * s, -3 * e, 7, 28 + j, 34 + j, 1), tuft(-1 * s, -9 * e, 5, 23 + j, 28 + j, 2)
    elif form == "weep":
        stem(20 + j)
        tuft(-3 * s, 0, 8, 9 + j, 29 + j, 0, True), tuft(5 * s, 4 * e, 6, 12 + j, 25 + j, 1, True), tuft(3 * s, -5 * e, 5, 16 + j, 33 + j, 2)
    elif form == "twin":
        stem(18 + j, 2, -3), tuft(-6, 2 * e, 7, 16 + j, 30 + j)
        tuft(6, -4 * e, 6, 11 + j, 23 + j, 1), tuft(3, 6 * e, 5, 17 + j, 26 + j, 2)
    elif form == "bare":
        # A broken snag: the bole splits into two uneven spikes, one stub limb.
        h, k = 14 + j, (1, -1, 1)[v]
        p.box((c - 2, 0, c - 2), (c + 2, h, c + 2), P.bark(trunk), only=CROWN)
        a, b = (c - 2, c) if k > 0 else (c, c + 2)
        p.box((a, h, c - 2), (b, h + 14 + v, c), P.bark(trunk), only=CROWN)
        a, b = (c, c + 2) if k > 0 else (c - 2, c)
        p.box((a, h, c), (b, h + 5 + 2 * v, c + 2), P.bark(trunk), only=CROWN)
        a, b = (c + 2, c + 6 + v) if k > 0 else (c - 6 - v, c - 2)
        p.box((a, h - 4, c - 1), (b, h - 2, c + 1), P.bark(trunk, 2), only=("up", "south", "east"))
        p.box((c - 1, h + 7, c - 6), (c, h + 8, c - 2), P.bark(trunk, 2), only=("up", "east"))


SPECIES = {     # name: (form, foliage, bark, footprint)
    "tree-01": ("round", "leaf", "wood"), "tree-02": ("fir", "pine", "wood"), "tree-02-red": ("fir", "russet", "wood"),
    "tree-03": ("poplar", "leaf", "ash"), "tree-04": ("round", "pine", "wood"), "tree-05": ("twin", "scrub", "wood"),
    "tree-06": ("weep", "scrub", "ash"), "tree-06-brown": ("weep", "straw", "ash"), "tree-07": ("fir", "pine", "ash"),
    "tree-08": ("round", "scrub", "wood"), "tree-08-brown": ("round", "straw", "wood"), "tree-08-red": ("round", "russet", "wood"),
    "tree-09": ("flat", "leaf", "wood"), "tree-09-brown": ("flat", "straw", "wood"), "tree-09-red": ("flat", "russet", "wood"),
    "ashland-lichen-tree": ("flat", "ash", "basalt"), "ashland-lichen-tree-flaming": ("flat", "ash+glow", "basalt"),
    "dead-grey-trunk": ("bare", None, "ash", 2), "dead-tree-desert": ("bare", None, "straw", 2), "dead-dry-hairy-tree": ("bare", None, "wood", 2),
    "dry-tree": ("bare", None, "conc", 1), "dry-hairy-tree": ("weep", "straw", "wood", 2),
    "yumako-tree": ("twin", "raw", "wood", 2), "jellystem": ("flat", "raw", "frost", 2),
}


def tree(name, form, leaf, trunk, n=1):
    m = Model(name, (n, n), "variant", overhang=True)
    m.variants = 3
    for v in range(3):
        grow(m, v, form, leaf, trunk, len(name) * 5 + ord(name[-1]))
    return m


def stump():
    m = Model("kit-stump", (1, 1), "none", virtual=True)
    m.part("stump").box((5, 0, 5), (11, 5, 11), P.bark("wood"), up=P.solid("wood", 3) + P.ring(None, None, 4, "wood", None, 1))
    return m


def rock(name, n, m1, h, seam=None):
    """Three boulders leaning together; 15 quads or fewer per variant."""
    w = n * 16
    m = Model(name, (n, n), "variant")
    m.variants = 2
    for v in range(2):
        p = m.part("v%d" % v, shapes=[v])
        f = (lambda a, b: (a, b)) if v == 0 else (lambda a, b: (w - b, w - a))
        for i, (x0, z0, x1, z1, y) in enumerate(((.12, .2, .7, .85, 1), (.55, .1, .95, .6, .62), (.45, .55, .9, .95, .4))):
            a, b = f(round(w * x0), round(w * x1))
            p.box((a, 0, round(w * z0)), (b, max(3, round(h * y)), round(w * z1)), P.crag(m1, seam, 2, i + v * 3 + len(name)), only=CROWN)
    return m


def ore(name, m1, base=3, vein=None):
    """Three broken lumps on a dark, dug-over bed: 16 quads. The bed gives the
    patch an edge on pale ground, the lit lumps give it one on dark ground."""
    m = Model(name, (1, 1), "variant")
    m.variants = 3
    for v in range(3):
        p = m.part("v%d" % v, shapes=[v])
        p.box((0, 0, 0), (16, 1, 16), P.leaves("oil", v * 5 + len(name), crown=True) + P.scatter(m1, 4, v * 5 + len(name)), only=("up",), solid=False)
        for i, (x, z, w, h) in enumerate((((1, 2, 7, 6), (8, 8, 7, 4), (9, 1, 5, 3)), ((7, 1, 8, 5), (1, 7, 7, 7), (9, 10, 5, 3)), ((4, 6, 8, 7), (10, 1, 5, 4), (1, 1, 5, 3)))[v]):
            top = P.crag(m1, None, base, i + v)
            if vein:
                top = top + P.spot(1, 1, vein, 2, 2, 2) + P.spot(-1, -2, vein, 2, 2, 1)
            p.box((x, 0, z), (x + w, h, z + w), P.crag(m1, None, max(1, base - 1), i + v), up=top, only=CROWN)
    return m


def geyser(name, fluid, rim):
    m = Model(name, (3, 3), "none")
    p = m.part("pool")
    p.box((2, 0, 2), (46, 1, 46), P.pool(fluid, rim), only=("up",), solid=False)
    for x, z, w, h in ((3, 8, 8, 5), (34, 4, 9, 7), (36, 34, 8, 4), (8, 36, 10, 3)):
        p.box((x, 0, z), (x + w, h, z + w), P.crag(rim), only=CROWN)
    p.box((21, 1, 20), (26, 3, 25), P.solid(fluid, 3), only=CROWN)
    return m


def cliff(name, m1, seam=None):
    """A shelf of rock, high at the back (north), broken at the front."""
    m = Model(name, (2, 1), "variant")
    m.variants = 2
    for v in range(2):
        p = m.part("v%d" % v, shapes=[v])
        h = (34, 30)[v]
        p.box((0, 0, 0), (32, h, 8), P.crag(m1, seam, 2, v), only=CROWN)
        p.box(((0, 9)[v], 0, 8), ((19, 32)[v], h - 9, 13), P.crag(m1, seam, 2, v + 2), only=("south", "east", "west", "up"))
        p.box(((13, 2)[v], 0, 8), ((30, 14)[v], h - 20, 16), P.crag(m1, seam, 2, v + 4), only=("south", "east", "west", "up"))
    return m


def chimney(name, n, h, hot):
    """A stack of cooled lava collars round a vent."""
    m = Model(name, (n, n), "none")
    p = m.part("vent")
    c = n * 8
    for i in range(3):
        r = round(c * (1 - .06 - i * .24))
        y0, y1 = h * i // 3, h * (i + 1) // 3
        p.round((c - r, y0, c - r), (c + r, y1, c + r), [(r // 3, 0), (0, r // 3)], P.crag("basalt", "glow" if hot and i else None, 2, i),
                cap=P.crag("basalt") if i < 2 else P.solid("basalt", 2) + P.panel(None, None, max(2, r), max(2, r), "glow" if hot else "coal", 2 if hot else 0))
    return m


def fulgurite(name, n, h):
    """Branches of fused sand where lightning struck."""
    m = Model(name, (n, n), "variant")
    m.variants = 2
    c = n * 8
    for v in range(2):
        p = m.part("v%d" % v, shapes=[v])
        s = 1 - 2 * v
        for dx, dz, w, k in ((0, 0, 2, 1), (4 * s, 2, 1, .7), (-4 * s, -3, 1, .55)):
            p.box((c + dx - w, 0, c + dz - w), (c + dx + w, round(h * k), c + dz + w), P.barrel("frost"), only=CROWN)
        p.box((min(c, c + 5 * s), round(h * .6), c - 1), (max(c, c + 5 * s), round(h * .6) + 2, c + 1), P.solid("frost", 2), only=("up", "south", "north"))
    return m


def fish():
    """A blunt river fish: 12 quads, drawn just under the surface."""
    m = Model("fish", (2, 2), "none")
    p = m.part("fish")
    p.box((14, 1, 9), (18, 5, 19), P.shell("chitin", 2, 4), up=P.solid("chitin", 2) + P.spot(0, 1, "glow", 3, 1, 1) + P.spot(-1, 1, "glow", 3, 1, 1))
    p.box((15, 1, 19), (17, 6, 24), P.solid("rust", 2), only=CROWN)
    return m


ROCKS = {"metallic": ("iron", "rust"), "carbonic": ("coal", None), "oxide": ("frost", None), "promethium": ("raw", "glow")}


def asteroid(kind, size, n):
    """A tumbling lump: a core and three offset shoulders, about 20 quads."""
    m1, seam = ROCKS[kind]
    chunk = size == "chunk"
    m = Model("kit-chunk-" + kind if chunk else "%s-%s-asteroid" % (size, kind), (n, n), "none", virtual=chunk)
    m.wear = False
    p = m.part("body")
    w = 8 if chunk else n * 16
    o = 4 if chunk else 0
    q = sum(map(ord, kind)) % 4

    def lump(x0, y0, z0, x1, y1, z1, k):
        a = [(x0, z0, x1, z1), (1 - z1, x0, 1 - z0, x1), (1 - x1, 1 - z1, 1 - x0, 1 - z0), (z0, 1 - x1, z1, 1 - x0)][q]
        lo = [o + int(w * a[0]), int(w * y0), o + int(w * a[1])]
        hi = [o + round(w * a[2]), round(w * y1), o + round(w * a[3])]
        p.box(lo, [max(h, l + 1) for l, h in zip(lo, hi)], P.crag(m1, seam, 2, k + q))
    lump(.22, .16, .2, .74, .74, .76, 0)
    lump(0, .3, .34, .4, .62, .98, 1)
    if not chunk:
        lump(.52, .5, 0, 1, .96, .46, 2), lump(.4, 0, .46, .88, .4, .9, 3)
    return m


def models():
    out = [tree(n, *s) for n, s in SPECIES.items()] + [stump()]
    out += [rock("big-rock", 2, "stone", 20), rock("huge-rock", 3, "stone", 34), rock("big-sand-rock", 2, "sand", 18),
            rock("big-volcanic-rock", 2, "basalt", 22), rock("huge-volcanic-rock", 3, "basalt", 38, "glow"), rock("big-fulgora-rock", 2, "russet", 22)]
    out += [ore("iron-ore", "frost", 1, "rust"), ore("copper-ore", "rust", 3, "t2"), ore("coal", "coal", 2), ore("stone", "conc", 3), ore("uranium-ore", "acid", 1, "stone"),
            ore("calcite", "bone", 3), ore("tungsten-ore", "cell", 3, "worn"), ore("scrap", "worn", 2, "rust")]
    out += [geyser("crude-oil", "coal", "earth"), geyser("sulfuric-acid-geyser", "acid", "basalt")]
    out += [cliff("cliff-vulcanus", "basalt"), cliff("crater-cliff", "stone")]
    out += [chimney("vulcanus-chimney", 3, 54, True), chimney("vulcanus-chimney-faded", 3, 48, False), chimney("vulcanus-chimney-cold", 3, 40, False),
            chimney("vulcanus-chimney-short", 2, 26, False), chimney("vulcanus-chimney-truncated", 2, 18, False)]
    out += [fulgurite("fulgurite", 2, 30), fulgurite("fulgurite-small", 1, 16), fish()]
    out += [asteroid(k, s, n) for k in ROCKS for s, n in (("chunk", 1), ("small", 1), ("medium", 2), ("big", 4))]
    return out
