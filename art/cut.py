"""What the game lays or stretches between things, cut from the approved designs in field/machines.
Nothing here is painted anew."""


def raised(rail, painters):
    """The raised straight, which TrackKit.java cuts and lays along every raised line: what the
    approved ramp arrives at, with the same girders, floor and kerbs and the approved rails and
    sleepers, on the level."""
    class Level:
        length, sleepers, pitch = 64, 4, 16

        def at(self, s):
            return 0, 32 - s, 0

    m = rail.Model("elevated-straight-rail", (2, 2), "none", res=32, contact=0)
    way = rail.Way(m, m.part("track"), Level(), [0, 64], rail.H)
    for i in range(4):
        way.sleeper(i, ("up", "north", "south", "east", "west"))
    way.rails(0, [32])
    rail.deck(way, 0)
    m.wear = painters.Wear(painters.MIDDLE)
    return m


def drawbar(trains, painters):
    """The bar between two couplers that do not meet: the couplers' own shank, half a tile of it,
    running south from the middle of the north edge."""
    m = trains.Model("kit-drawbar", (1, 1), "none", res=32, contact=0)
    m.part("bar").box((13, 0, 0), (19, 5, 16), trains.fill("char", .1), only=("up", "down", "east", "west"), solid=False)
    m.wear = painters.Wear(painters.MIDDLE)
    return m


MODELS = {"elevated-straight-rail": ("rail", raised), "kit-drawbar": ("trains", drawbar)}


def couplers(j):
    """How far the heads of a vehicle's couplers reach: z of the front one and of the back one."""
    z = [v for p in j["parts"] for b in p["boxes"] if (b["from"][0], b["from"][1], b["to"][0], b["to"][1]) == (28, 17, 36, 25) for v in (b["from"][2], b["to"][2])]
    return [min(z), max(z)] if z else None
