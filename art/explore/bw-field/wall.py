"""Wall: precast blast panels, one to a tile, splayed at the foot and set down
side by side. Their marks (a joint, lifting pockets, fork slots, rain) come from painters._pour,
by place in the tile, so all sixteen shapes line up."""
from kit import Model
from painters import fill

H = 46
C = fill("concrete", 0)
RUNS = ((3, 0, 6), (5, 6, 9), (8, 9, H))                         # inset, from, to


def wall():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    hub = m.part("hub")
    for i, a, b in RUNS:
        hub.box((i, a, i), (32 - i, b, 32 - i), C).facet = "lrtb" if b < H else ""

    def arm(p, side):
        faces = ("up", "east", "west") if side in ("north", "south") else ("up", "north", "south")
        for i, a, b in RUNS:
            lo, hi = [i, a, i], [32 - i, b, 32 - i]
            k = 0 if side in ("east", "west") else 2
            if side in ("north", "west"):
                lo[k], hi[k] = 0, i
            else:
                lo[k], hi[k] = 32 - i, 32
            p.box(lo, hi, C, only=faces).facet = "lr"
    m.connect(None, arm)
    return m


def models():
    return [wall()]
