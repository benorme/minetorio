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


def bogies(j):
    """Gives a vehicle on rails frames that turn: each takes its axles, and its beams, axle boxes and springs
    out of the body. Nothing is repainted or moved.

    In a curve the track runs at an angle under the two joints, 64 px before and behind the middle. A frame b px
    from the middle that turns by b/64 of that angle about a point (64*64 + b*b) / 2b px from the middle stands on
    the arc through both joints with its middle and its direction, however tight the arc is."""
    body, joint, middle = j["parts"][0], 64, 16 * j["footprint"][1]
    for name, driver in (("a", "bogie_front"), ("b", "bogie_back")):
        axles = [p for p in j["parts"] if p["name"].startswith("axle_" + name)]
        if not axles or body["name"] != "body":
            return
        z = [v for p in axles for b in p["boxes"] for v in (b["from"][2], b["to"][2])]
        lo, hi = min(z), max(z)

        def own(b):
            return "rotation" not in b and 13 <= b["from"][1] and b["to"][1] <= 25 and lo <= b["from"][2] and b["to"][2] <= hi \
                and any(x0 <= b["from"][0] and b["to"][0] <= x1 for x0, x1 in ((10, 16), (48, 54)))
        b = (lo + hi) / 2 - middle
        frame = {"name": "bogie_" + name, "anim": {"kind": "swing", "pivot": [32, 0, round(middle + (joint * joint + b * b) / (2 * b), 3)],
                 "axis": [0, -1, 0], "driver": driver, "scale": round(360 * abs(b) / joint, 3)}, "boxes": [x for x in body["boxes"] if own(x)]}
        body["boxes"] = [x for x in body["boxes"] if not own(x)]
        for p in axles:
            p["parent"] = frame["name"]
        j["parts"].insert(j["parts"].index(axles[0]), frame)


def couplers(j):
    """How far the heads of a vehicle's couplers reach: z of the front one and of the back one."""
    z = [v for p in j["parts"] for b in p["boxes"] if (b["from"][0], b["from"][1], b["to"][0], b["to"][1]) == (28, 17, 36, 25) for v in (b["from"][2], b["to"][2])]
    return [min(z), max(z)] if z else None
