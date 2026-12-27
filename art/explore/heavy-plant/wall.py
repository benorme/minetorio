"""Wall: one plain pour of concrete with a splayed foot. No bricks, no caps.
The surface (tie holes, pour line, damp foot) is laid on in painters.finish
from each texel's place in the tile, so every connection shape lines up."""
from kit import Model
from painters import concrete, flat

H = 20


def wall():
    m = Model("stone-wall", (1, 1), "pipe")
    C = concrete()
    hub = m.part("hub")
    hub.box((2, 0, 2), (14, 3, 14), C)
    hub.box((4, 3, 4), (12, H, 12), C, up=concrete(1))
    arms = {"north": (((2, 0, 0), (14, 3, 2)), ((4, 3, 0), (12, H, 4)), ("east", "west", "up")),
            "south": (((2, 0, 14), (14, 3, 16)), ((4, 3, 12), (12, H, 16)), ("east", "west", "up")),
            "west": (((0, 0, 2), (2, 3, 14)), ((0, 3, 4), (4, H, 12)), ("north", "south", "up")),
            "east": (((14, 0, 2), (16, 3, 14)), ((12, 3, 4), (16, H, 12)), ("north", "south", "up"))}

    def arm(p, side):
        foot, stem, faces = arms[side]
        p.box(*foot, C, only=faces)
        p.box(*stem, C, up=concrete(1), only=faces)
    m.connect(None, arm)
    return m


def models():
    return [wall()]
