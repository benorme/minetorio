"""Late machines: the lab and the beacon. Flush graphite, ceramic, dark glass, cold light."""
from kit import Model, anim
from kit.paint import solid
import painters as P

SIDES4 = ("north", "south", "east", "west")
SIDES5 = ("up",) + SIDES4


def lab():
    """A cleanroom module: a ceramic slab floating on an inset plinth, a band of
    lit glass right round it, and on the roof an instrument drum whose cap turns."""
    m = Model("lab", (3, 3), "none", pose={"work": 0})
    b = m.part("body")
    b.box((5, 0, 5), (43, 3, 43), solid("graphite", 0))                              # inset plinth: the body floats
    b.box((1, 3, 1), (47, 19, 47), P.lab_wall(), up=P.lab_roof(), south=P.lab_wall(True))
    b.round((9, 19, 9), (39, 29, 39), P.octagon(30), P.drum_wall(), cap=P.drum_roof())
    b.box((40, 19, 6), (42, 43, 8), P.mast())                                        # sensor mast at the rear corner
    b.box((38, 35, 4), (44, 36, 10), solid("graphite", 2), down=solid("graphite", 0))
    b.box((40, 43, 6), (42, 45, 8), P.lamp("arc"), glow=True)
    cap = m.part("cap", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=120))
    cap.round((14, 29, 14), (34, 32, 34), P.octagon(20), P.oculus_side(), cap=P.oculus(), only=SIDES5)
    return m


def beacon():
    """An aerodrome beacon rebuilt as a sealed emitter mast: a pylon, a glazed
    lantern with a turning optic, a lit cap."""
    m = Model("beacon", (3, 3), "none", pose={"work": 0})
    b = m.part("body")
    b.box((6, 0, 6), (42, 2, 42), solid("graphite", 0))                              # inset plinth
    b.box((4, 2, 4), (44, 14, 44), P.beacon_base(), up=P.graphite_top(1, 20))
    b.box((8, 14, 8), (40, 18, 40), P.beacon_step(), up=P.graphite_top(1, 0))
    b.box((17, 18, 17), (31, 34, 31), P.pylon(True), up=P.graphite_top(1, 0))
    b.box((19, 34, 19), (29, 48, 29), P.pylon())
    b.round((12, 48, 12), (36, 50, 36), P.octagon(24), P.sheet("graphite", 2), cap=P.gallery())      # gallery under the lantern
    lat = P.glazing("graphite", 2, bay=5, streak=None, ends=False)
    for lo, hi, faces in (((14, 50, 33), (34, 60, 34), ("north", "south")), ((14, 50, 14), (34, 60, 15), ("north", "south")),
                          ((14, 50, 14), (15, 60, 34), ("east", "west")), ((33, 50, 14), (34, 60, 34), ("east", "west"))):
        b.box(lo, hi, lat, only=faces, solid=False)
    b.round((10, 60, 10), (38, 62, 38), P.octagon(28), P.sheet("graphite", 2), cap=P.beacon_cap())
    b.box((23, 62, 23), (25, 68, 25), solid("graphite", 2))                          # spike
    opt = m.part("optic", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=360))
    opt.round((17, 51, 17), (31, 59, 31), P.octagon(14), P.optic(), cap=P.optic(), glow=True)    # one lens drum: one light, never a pair
    return m


def models():
    return [lab(), beacon()]
