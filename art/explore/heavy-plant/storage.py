"""Storage: a steel stillage with fork pockets. Unpainted: the tier is the metal."""
from kit import Model
from kit.paint import Paint
from painters import T, bare, bars, flat, plate, px


def chest():
    m = Model("steel-chest", (1, 1), "none")
    b = m.part("body")
    runner = flat("charcoal", -1)
    b.box((2, 0, 1), (5, 2, 15), runner)                            # fork-pocket runners
    b.box((11, 0, 1), (14, 2, 15), runner)
    ribs = Paint(lambda f: [(f.rect(x, 1, 1, f.h - 1, T("steel", -1)), f.rect(x - 1, 1, 1, f.h - 1, T("steel", 1))) for x in (4, 8)] and None)
    wall = bare(0, True) + ribs
    b.box((2, 2, 2), (14, 12, 14), wall, south=wall + px(5, 0, "charcoal", -1, 2, 3) + px(5, 2, "safety", 1, 2, 1) + bars(3, x=-2, y=4, w=1, h=3, m="ink"))   # body, hasp
    lid = flat("charcoal", 1)
    top = flat("charcoal", 1) + Paint(lambda f: f.rect(2, 2, f.w - 4, f.h - 4, T("steel", 0))) + bars(3, x=3, y=-4, w=1, h=3, m="ink")
    b.box((1, 12, 1), (15, 14, 15), lid, up=top)                    # lid: frame round a bare plate
    for x in (1, 13):
        for z in (1, 13):
            b.box((x, 14, z), (x + 2, 15, z + 2), flat("steel", 1))  # stacking cups
    return m


def models():
    return [chest()]
