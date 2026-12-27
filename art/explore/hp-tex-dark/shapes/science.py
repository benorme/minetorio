"""Lab: a prefabricated analyser house on a skid, glazed, with plant on the roof."""
from .common import Model, anim


def lab():
    m = Model("lab", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    for x in (6, 80):
        for z in (30, 86):
            b.box((x, 0, z), (x + 6, 6, z + 6), "jack_leg")
    b.box((2, 6, 26), (90, 10, 94), "skid")
    b.box((4, 10, 28), (88, 50, 90), "cabin")                   # its south face is the recessed ribbon window
    b.box((4, 10, 90), (88, 24, 92), "wall_below")              # the south wall, built round the window
    b.box((4, 38, 90), (88, 50, 92), "wall_above")
    b.box((4, 24, 90), (10, 38, 92), "wall_west")
    b.box((74, 24, 90), (88, 38, 92), "wall_door")
    b.box((76, 38, 92), (82, 40, 94), "door_canopy")
    m.part("doorlamp").box((78, 40, 92), (80, 42, 94), "door_lamp", glow=True)
    b.box((74, 6, 92), (86, 10, 96), "step_upper")
    b.box((74, 0, 94), (86, 6, 96), "step_lower", only=("south", "east", "west", "up"))
    b.box((8, 50, 32), (40, 64, 56), "air_handler")
    b.box((40, 52, 40), (74, 60, 48), "duct")
    b.box((52, 50, 60), (76, 56, 84), "fan_unit")
    b.box((8, 50, 66), (44, 54, 86), "rooflight")
    for x, top in ((74, 96), (64, 84)):                         # fume stacks, a tall and a short
        b.box((x, 50 if x == 74 else 60, 38), (x + 6, top, 44), "stack")
        b.box((x - 2, top - 4, 36), (x + 8, top - 2, 46), "stack_collar")
    with b.rotated("z", 40, (74, 72, 42)):
        b.box((72, 52, 40), (74, 74, 42), "stay")
    for z in (36, 44, 52, 60):
        b.box((88, 4, z), (94, 32, z + 6), "gas_cylinder")
    b.box((88, 0, 34), (94, 4, 68), "cylinder_rack")
    b.box((86, 34, 38), (88, 36, 68), "gas_line")
    rotor = m.part("rotor", anim=anim("spin", (64, 0, 72), (0, 1, 0), "work", scale=200))
    rotor.box((54, 56, 62), (74, 58, 82), "rotor", only=("up",))
    return m


def models():
    return [lab()]
