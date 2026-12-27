"""Chemical: a skid-mounted reactor-and-column process unit. Fluid ports at
x 16 and x 80 on the north and south edges."""
from .common import FL, Model, anim


def plant():
    m = Model("chemical-plant", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    b.box((2, 0, 2), (94, 6, 94), "skid")
    b.cyl((24, 6, 24), 12, 96, "column")
    b.cyl((24, 102, 24), 8, 4, "column_cap")
    m.part("toplamp").box((22, 106, 22), (26, 110, 26), "obstruction_lamp", glow=True)
    b.box((4, 66, 4), (44, 68, 44), "platform")
    for lo, hi in (((4, 68, 4), (44, 78, 6)), ((4, 68, 42), (44, 78, 44)), ((4, 68, 6), (6, 78, 42))):
        b.box(lo, hi, "railing", only=FL)
    b.box((38, 6, 20), (40, 68, 30), "ladder", only=FL)
    for x, z in ((42, 42), (4, 42)):
        m.part("lamp%d" % (x // 2)).box((x, 78, z), (x + 2, 82, z + 2), "platform_lamp", glow=True)
    for x in (52, 76):
        for z in (52, 76):
            b.box((x, 6, z), (x + 4, 18, z + 4), "reactor_leg")
    b.cyl((66, 16, 66), 20, 40, "reactor")
    b.cyl((66, 56, 66), 14, 4, "reactor_flange")
    b.box((62, 60, 62), (70, 66, 70), "gearbox")
    b.box((60, 68, 60), (72, 80, 72), "agitator_motor")
    b.cyl((6, 18, 80), 8, 36, "drum", axis="x")
    for x in (12, 32):
        b.box((x, 6, 74), (x + 4, 14, 86), "saddle")
    b.box((36, 98, 22), (52, 102, 26), "line")                  # overhead line: column top ...
    b.box((48, 24, 22), (52, 98, 26), "downcomer")              # ... down ...
    b.box((48, 20, 22), (52, 24, 80), "line")                   # ... and along to the drum
    b.box((42, 16, 78), (48, 20, 82), "line")
    b.box((76, 6, 8), (90, 28, 18), "cabinet")
    b.box((60, 6, 10), (72, 16, 18), "pump")
    for x, z0, z1 in ((16, 0, 12), (80, 0, 8), (16, 88, 96), (80, 86, 96)):
        b.cyl((x, 12, z0), 6, z1 - z0, "port_stub", axis="z", only=FL)
        zf = 0 if z0 == 0 else 94
        b.box((x - 8, 4, zf), (x + 8, 20, zf + 2), "port_flange", only=FL)
    drive = m.part("coupling", anim=anim("spin", (66, 0, 66), (0, 1, 0), "work", scale=240))
    drive.box((64, 66, 64), (68, 68, 68), "coupling")
    return m


def models():
    return [plant()]
