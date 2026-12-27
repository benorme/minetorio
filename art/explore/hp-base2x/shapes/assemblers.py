"""Assemblers: a straight-side power press with feed tables front and back.
Tier 1 mechanical (flywheel), 2 hydraulic (cylinder, tank), 3 servo-electric."""
from .common import FL, Model, anim


def stroke(depth, rate=1, offset=0):
    return anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=depth, rate=rate, offset=offset, wave="tri")


def am1():
    m = Model("assembling-machine-1", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    b.box((4, 0, 12), (92, 4, 84), "foundation")
    b.box((12, 4, 24), (84, 8, 72), "foot_flange")
    b.box((16, 8, 28), (80, 28, 68), "bed")
    b.box((32, 4, 68), (64, 26, 84), "table")                   # feed tables, south and north
    b.box((32, 4, 12), (64, 26, 28), "table")
    b.box((26, 28, 32), (70, 30, 64), "bolster")
    b.box((38, 30, 40), (58, 34, 56), "die")
    b.box((20, 28, 32), (32, 60, 64), "upright")
    b.box((64, 28, 32), (76, 60, 64), "upright")
    b.box((12, 60, 26), (84, 76, 70), "crown")
    for x in (16, 76):
        for z in (30, 62):
            b.box((x, 76, z), (x + 4, 78, z + 4), "nut")        # tie-rod nuts
    b.box((84, 66, 46), (86, 70, 50), "crankshaft")
    b.box((76, 4, 72), (90, 16, 84), "motor")
    b.box((86, 16, 76), (90, 20, 80), "pulley")
    with b.rotated("x", -24, (88, 16, 78)):
        b.box((88, 16, 76), (90, 60, 80), "drive_belt")         # flat belt up to the wheel
    ram = m.part("ram", anim=stroke(10))
    ram.box((34, 44, 36), (62, 56, 60), "ram")
    ram.box((40, 40, 42), (56, 44, 54), "upper_die")
    ram.box((42, 56, 42), (54, 62, 54), "connecting_rod")
    wheel = m.part("flywheel", anim=anim("spin", (88, 68, 48), (1, 0, 0), "work", scale=120))
    wheel.cyl((86, 68, 48), 20, 6, "flywheel", axis="x")
    return m


def am2():
    m = Model("assembling-machine-2", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    b.box((2, 0, 26), (94, 6, 34), "skid")
    b.box((2, 0, 62), (94, 6, 70), "skid")
    b.box((10, 6, 24), (86, 30, 72), "bed")
    b.box((24, 6, 72), (72, 28, 92), "roller_table")
    b.box((24, 6, 4), (72, 28, 24), "roller_table")
    b.box((22, 30, 28), (74, 32, 68), "bolster")
    b.box((36, 32, 38), (60, 36, 58), "die")
    b.box((16, 30, 32), (30, 66, 64), "upright")
    b.box((66, 30, 32), (80, 66, 64), "upright")
    b.box((6, 66, 22), (90, 90, 74), "crown")
    for x, z in ((8, 24), (84, 24), (8, 68), (84, 68)):
        b.box((x, 90, z), (x + 4, 94, z + 4), "lug")            # lifting lugs
    b.cyl((48, 90, 48), 12, 18, "main_cylinder")
    b.box((12, 90, 30), (30, 100, 66), "oil_tank")
    b.box((66, 90, 36), (82, 100, 60), "pump_motor")
    b.box((30, 92, 46), (36, 96, 50), "oil_line")
    b.box((60, 92, 46), (66, 96, 50), "oil_line")
    b.box((14, 20, 74), (18, 90, 78), "oil_line")               # riser from the coolant tank
    b.box((14, 90, 66), (18, 94, 78), "oil_line")
    b.box((6, 0, 76), (24, 20, 92), "coolant_tank")
    b.box((76, 0, 78), (88, 18, 90), "desk")
    b.box((76, 18, 78), (88, 22, 84), "desk")
    with b.rotated("x", 25, (82, 18, 90)):
        b.box((76, 18, 78), (88, 20, 90), "desk_panel")
    b.box((90, 6, 42), (92, 100, 52), "ladder", only=FL)
    b.box((32, 90, 22), (88, 100, 24), "railing", only=FL)
    ram = m.part("ram", anim=stroke(10))
    ram.box((32, 50, 34), (64, 66, 62), "ram")
    ram.box((38, 46, 40), (58, 50, 56), "upper_die")
    return m


def am3():
    m = Model("assembling-machine-3", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    b.box((2, 0, 18), (94, 6, 78), "plinth")
    b.box((16, 0, 2), (80, 6, 94), "plinth")
    b.box((6, 6, 22), (90, 30, 74), "bed")
    b.box((20, 6, 74), (76, 28, 92), "roller_table")
    b.box((20, 6, 4), (76, 28, 22), "roller_table")
    b.box((32, 30, 36), (64, 34, 60), "die")
    b.box((14, 30, 30), (30, 66, 66), "upright_west")
    b.box((66, 30, 30), (82, 66, 66), "upright_east")
    b.box((4, 66, 18), (92, 88, 78), "crown")
    b.box((8, 88, 22), (88, 92, 74), "crown_cap")
    for x in (16, 76):
        for z in (4, 88):
            b.box((x, 6, z), (x + 4, 48, z + 4), "curtain_post_west" if x == 16 else "curtain_post_east")
    for x in (34, 62):
        b.cyl((x, 92, 48), 10, 20, "servo_drive")
    b.box((80, 92, 66), (84, 104, 70), "status_post")
    m.part("status").box((80, 104, 66), (84, 108, 70), "status_lamp", glow=True)
    b.box((80, 6, 80), (90, 30, 90), "control_station")
    for i, x in enumerate((34, 50)):
        ram = m.part("ram%d" % i, anim=stroke(10, 2, 0 if i == 0 else -6))
        ram.box((x, 50, 34), (x + 12, 64, 62), "ram")
        ram.box((x + 2, 46, 38), (x + 10, 50, 58), "upper_die")
    return m


def models():
    return [am1(), am2(), am3()]
