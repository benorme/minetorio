"""Wall: one plain pour of concrete, two blocks and a half high and thick
enough to believe. The surface marks are placed in painters.finish."""
from kit import Model
from painters import concrete

H = 40


def wall():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    C, top = concrete(), concrete(1)
    hub = m.part("hub")
    hub.box((2, 0, 2), (30, 7, 30), C)
    hub.box((6, 7, 6), (26, H, 26), C, up=top)
    arms = {"north": ((2, 0), (30, 2), (6, 0), (26, 6), ("east", "west", "up")), "south": ((2, 30), (30, 32), (6, 26), (26, 32), ("east", "west", "up")),
            "west": ((0, 2), (2, 30), (0, 6), (6, 26), ("north", "south", "up")), "east": ((30, 2), (32, 30), (26, 6), (32, 26), ("north", "south", "up"))}

    def arm(p, side):
        a, b, c, d, faces = arms[side]
        p.box((a[0], 0, a[1]), (b[0], 7, b[1]), C, only=faces)
        p.box((c[0], 7, c[1]), (d[0], H, d[1]), C, up=top, only=faces)
    m.connect(None, arm)
    return m


def models():
    return [wall()]
