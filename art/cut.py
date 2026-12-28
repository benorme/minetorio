"""What the game puts between things, cut from the approved designs in field/machines. Nothing here is
painted anew. (Track is cut by field/track.py.)"""


def drawbar(trains, painters):
    """The bar between two couplers that do not meet: the couplers' own shank, half a tile of it,
    running south from the middle of the north edge."""
    m = trains.Model("kit-drawbar", (1, 1), "none", res=32, contact=0)
    m.part("bar").box((13, 0, 0), (19, 5, 16), trains.fill("char", .1), only=("up", "down", "east", "west"), solid=False)
    m.wear = painters.Wear(painters.MIDDLE)
    return m


MODELS = {"kit-drawbar": ("trains", drawbar)}


def couplers(j):
    """How far the heads of a vehicle's couplers reach: z of the front one and of the back one."""
    z = [v for p in j["parts"] for b in p["boxes"] if (b["from"][0], b["from"][1], b["to"][0], b["to"][1]) == (28, 17, 36, 25) for v in (b["from"][2], b["to"][2])]
    return [min(z), max(z)] if z else None
