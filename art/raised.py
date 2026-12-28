"""The raised straight, which the game cuts and lays along every raised line (TrackKit.java).

It is what the approved ramp (field/machines/rail.py) arrives at: the same girders, floor and kerbs
and the approved rails and sleepers, on the level. Nothing here is painted anew."""


def model(rail, painters):
    """`rail` is that module, `painters` field's own."""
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
