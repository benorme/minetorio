"""Plain boxes: placeholders that prove the pipeline, not a design."""
from kit import Model, anim
from kit.paint import bevel, emit, rect, solid
from painters import DARK, GREY, LAMP, panel, roof


def boxy(name, w, h, colour, height, lamp=False, res=16):
    k = res // 16
    m = Model(name, (w, h), "none", res=res)
    p = m.part("body")
    a, b, c = w * res - k, height * k, h * res - k
    p.box((k, 0, k), (a, 4 * k, c), DARK)
    p.box((3 * k, 4 * k, 3 * k), (a - 2 * k, b, c - 2 * k), panel(colour) + (LAMP if lamp else solid_none()), up=roof(colour))
    return m


def solid_none():
    from kit.paint import Paint
    return Paint(lambda f: None)


def assembler(n):
    m = boxy("assembling-machine-%d" % n, 3, 3, "blue", 28 + 6 * n)
    top = 28 + 6 * n
    for i in range(n):
        m.part("tier%d" % i).box((8 + 12 * i, top, 8), (16 + 12 * i, top + 3, 16), bevel("mark", 0))
    fan = m.part("fan", anim=anim("spin", (24, 0, 32), (0, 1, 0), "work", scale=90))
    fan.box((14, top + 1, 31), (34, top + 3, 33), GREY)
    return m


def drill():
    m = boxy("electric-mining-drill", 3, 3, "yellow", 14)
    p = m.part("mast")
    for x in (6, 38):                                   # two raking legs: rotated boxes
        p.box((x, 12, 22), (x + 4, 50, 26), GREY, rot=("z", -18 if x < 20 else 18, (x + 2, 12, 24)))
    p.box((18, 44, 18), (30, 50, 30), bevel("yellow", 1))
    m.part("bit", anim=anim("slide", (24, 0, 24), (0, 1, 0), "work", scale=-8, wave="tri")).cyl((24, 14, 24), 3, 30, DARK)
    return m


def lab():
    m = boxy("lab", 3, 3, "white", 30, res=32)          # 32 pixels per block
    m.part("screen").box((20, 24, 90), (76, 44, 92), DARK, only=("south", "up", "east", "west"), south=DARK + emit(rect(4, 4, 48, 12, "screen", 0)))
    m.part("lamp").box((44, 60, 44), (52, 68, 52), solid("lamp", 1), glow=True)
    return m


def models():
    return [assembler(1), assembler(2), assembler(3), drill(), lab(), boxy("stone-furnace", 2, 2, "red", 24, lamp=True), boxy("electric-furnace", 3, 3, "red", 34, lamp=True),
            boxy("chemical-plant", 3, 3, "green", 38), boxy("substation", 2, 2, "yellow", 40), boxy("steel-chest", 1, 1, "grey", 13),
            boxy("storage-tank", 3, 3, "grey", 40), boxy("beacon", 3, 3, "white", 52, lamp=True)]
