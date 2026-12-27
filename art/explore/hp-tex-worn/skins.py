"""What each box of the shared base is painted as. SKINS[model][surface] gives
the paint for each face; the wear pass goes on top (wear.py).

Reading a face: x runs left to right as seen from outside, y down from the top."""
from kit.model import SIDES
from kit.paint import Paint, hash_
from noise import N
import painters as P
from painters import (T, bars, box, brushed, casting, chequer, concrete, conduit, courses, door, dot, fan, firebrick, flat, galv, glass,
                      grain, grating, hazard, ladder, lines, lit, louvre, moulded, number, panel, placard, plate, pocket, railing, ribs,
                      ring_bolts, rings, rivets, rub, seams, sheet, spokes, stonework, timber, touch, weld)


def skin(all=None, **faces):
    """Keys: up, down, north, south, east, west; "side" for the four sides; "cap" for the ends of a round bar."""
    return {"all": all, **faces}


def skin_of(model, name, d):
    s = SKINS[model][name]
    if isinstance(s, Paint):
        return s
    return s.get(d) or (s.get("side") if d in SIDES else None) or s["all"]


def table_top():
    """A cast bolster: T-slots with bright worked metal between."""
    return rub("steel", -1) + Paint(lambda f: [(f.rect(0, y, f.w, 1, T("steel", -3)), f.rect(0, y + 1, f.w, 1, T("steel", 0))) for y in range(3, f.h - 1, 7)])


def rollers(m="steel", d=0):
    """Rollers lying east to west, 5 apart, bright where work rides."""
    return lines(m, (1, 0, -1, -3, 0), d)


def bolted(m, d=0, n=4):
    """A small plate with a bolt in each corner."""
    return Paint(lambda f: [f.set(x, y, T("steel", 1)) for x in (1, f.w - 2) for y in (1, f.h - 2)])


def fins(m, d=0, along="x"):
    return lines(m, (0, 1, -2), d, along)


def assembler_1():
    """1: cast and riveted, oldest thing on site."""
    blue = sheet("blue")
    iron = casting("cast")
    crown = blue + rivets(ys=(2, -4), pitch=6) + seams((24, 49))
    return {
        "foundation": skin(concrete(-1), up=concrete(-1) + seams((44,), (), -1), side=concrete(-2)),
        "foot_flange": skin(casting("cast", -1), up=casting("cast", -1) + Paint(lambda f: [f.rect(x, y, 2, 2, T("steel", 0)) for x in range(3, f.w - 3, 14) for y in (1, f.h - 3)])),
        "bed": skin(iron, south=iron + plate(27, 8, 12, 6, "copper") + number("0417", 47, 9, d=-1, lost=.3),
                    east=iron + pocket(4, 5, 13, 11) + pocket(23, 5, 13, 11), west=iron + pocket(4, 5, 13, 11) + door(22, 5, 14, 12)),
        "table": skin(iron, up=table_top(), south=iron + seams((), (3,), -1) + pocket(4, 6, 11, 12) + pocket(18, 6, 10, 12), north=iron + seams((), (3,), -1) + pocket(4, 6, 11, 12) + pocket(18, 6, 10, 12)),
        "bolster": skin(rub("steel", -1), up=table_top()),
        "die": rub("steel", 0),
        "upright": skin(blue + rivets(xs=(2, -3), pitch=6), south=blue + rivets(xs=(2, -3), pitch=6) + touch(1, 9, 9, 8, "blue_t"),
                        east=blue + rivets(xs=(2, -3), pitch=6) + conduit([(22, 0), (22, 31)]), west=blue + rivets(xs=(2, -3), pitch=6) + panel(9, 12, 14, 12, "blue_t", -1)),
        "crown": skin(crown,
                      south=crown + bars(1, 4, 4, 4, 8) + number("017", 54, 5, lost=.4) + box(31, -2, 10, 3, "cast", -1) + lit(33, -2, 6, 2, "lamp", 0) + touch(12, 5, 10, 6, "blue_t"),
                      north=crown + panel(27, 3, 18, 9, "blue_t", 0),
                      east=blue + rivets(ys=(2, -4), pitch=6) + dot(18, 4, "cast", 0, 10, 9),
                      up=blue + rivets(ys=(2, -4), pitch=6) + rivets(xs=(2, -3), pitch=6) + seams((24, 49)) + touch(29, 12, 17, 13, "blue_t") + bars(1, 12, -5, 4, 9)),
        "nut": skin(flat("steel", -1), up=flat("steel", -1) + dot(1, 1, "steel", 1, 2, 2)),
        "crankshaft": rub("steel", 0),
        "motor": skin(casting("cast", 1), south=fins("cast", 0), east=fins("cast", 0), up=casting("cast", 1) + dot(5, 3, "charcoal", -1, 5, 5)),
        "pulley": rub("steel", -1),
        "drive_belt": skin(flat("rubber", 1) + Paint(lambda f: [f.step(x, y, 1) for x in range(f.w) for y in range(f.h) if N(5, x * 3, y // 2) > .7])),
        "ram": skin(casting("cast", 0), south=casting("cast", 0) + box(0, 0, 3, 99, "steel", 0) + box(-1, 0, 3, 99, "steel", 0) + number("30", 11, 3, lost=.4)),
        "upper_die": rub("steel", 0),
        "connecting_rod": rub("steel", -1, "y"),
        "flywheel": skin(rub("steel", -1), cap=spokes("cast", 1)),
    }


def assembler_2():
    """2: welded plate and hydraulics."""
    blue, dark = sheet("blue"), sheet("charcoal")
    crown = blue + seams((28, 57)) + weld(ys=(3,))
    return {
        "skid": skin(sheet("charcoal", -1), side=sheet("charcoal", -1) + Paint(lambda f: (f.rect(0, 0, f.w, 1, T("charcoal", 1)), f.rect(0, 1, f.w, 1, T("charcoal", -3)), f.rect(0, f.h - 1, f.w, 1, T("charcoal", 0))))),
        "bed": skin(dark + seams((25, 51)), south=dark + seams((25, 51)) + door(4, 5, 17, 16) + louvre(57, 9, 14, 9) + hazard(24, 0, 28, 4, 4, .4), up=sheet("charcoal", -1),
                    east=dark + louvre(30, 8, 12, 9) + plate(6, 6), west=dark + door(14, 5, 20, 16) + placard(38, 7)),
        "roller_table": skin(dark, up=rollers(), south=dark + seams((), (4,), -1) + ribs(15, 8) + number("204", 18, 12, d=-1, lost=.35), north=dark + seams((), (4,), -1) + ribs(15, 8)),
        "bolster": skin(rub("steel", -1), up=table_top()),
        "die": rub("steel", 0),
        "upright": skin(blue + weld(xs=(1,)), south=blue + weld(xs=(1,)) + dot(5, 14, "charcoal", 0, 4, 7) + dot(6, 16, "steel", 0, 2, 2),
                        east=blue + door(7, 7, 18, 22) + touch(8, 20, 14, 7, "blue_t"), west=blue + conduit([(9, 0), (9, 35)]) + conduit([(12, 0), (12, 35)]) + touch(17, 6, 10, 14, "blue_t")),
        "crown": skin(crown, south=crown + bars(2, 15, 6) + louvre(33, 6, 20, 10) + number("12", 66, 7, lost=.25) + box(33, -3, 18, 3, "charcoal", -1) + lit(35, -4, 14, 1, "lamp", 0),
                      north=crown + door(8, 5, 16, 16) + panel(36, 5, 18, 14, "blue_t"), east=blue + seams((26,)) + weld(ys=(3,)),
                      west=blue + seams((26,)) + weld(ys=(3,)) + louvre(6, 7, 14, 9),
                      up=blue + seams((28, 57), (26,)) + bars(2, 14, -2, 4, 6, lost=.1) + touch(60, 34, 18, 10, "blue_t")),
        "lug": skin(flat("steel", -1), side=flat("steel", -1) + dot(1, 1, "charcoal", -3, 2, 2)),
        "main_cylinder": skin(sheet("charcoal", 1) + Paint(lambda f: [(f.rect(0, y, f.w, 1, T("charcoal", 2)), f.rect(0, y + 2, f.w, 1, T("charcoal", -2))) for y in (0, f.h - 5)]),
                              cap=rings("charcoal", (1, 2, 0, 1), 0) + ring_bolts(9.5, 12) + dot(10, 10, "steel", 1, 4, 4)),
        "oil_tank": skin(sheet("blue", -1) + seams((), (2,), -1), south=sheet("blue", -1) + dot(12, 2, "steel", -1, 4, 7) + dot(13, 3, "glass", 3, 2, 5),
                         up=sheet("blue", -1) + dot(6, 7, "steel", 0, 5, 5) + dot(7, 8, "steel", -2, 3, 3) + seams((), (18,), -1)),
        "pump_motor": skin(fins("charcoal", 0, "y"), up=fins("charcoal", 0), north=sheet("charcoal"), south=sheet("charcoal") + dot(5, 2, "steel", -1, 6, 6) + dot(7, 4, "steel", 1, 2, 2)),
        "oil_line": skin(galv(), side=galv() + Paint(lambda f: [f.step(x, y, -2) for y in range(9, f.h, 20) for x in range(f.w)])),
        "coolant_tank": skin(sheet("charcoal"), south=sheet("charcoal") + dot(3, 4, "steel", -1, 4, 12) + dot(4, 5, "glass", 2, 2, 10) + number("40", 9, 8, lost=.2), up=sheet("charcoal") + dot(10, 9, "steel", 0, 5, 5) + dot(11, 10, "steel", -2, 3, 3)),
        "desk": skin(sheet("charcoal", 1), south=sheet("charcoal", 1) + door(1, 2, 10, 14)),
        "desk_panel": skin(flat("steel", -1), up=flat("steel", -1) + lit(2, 2, 2, 2, "amber") + dot(6, 2, "ink", 0, 1, 2) + dot(8, 2, "ink", 0, 1, 2) + dot(2, 7, "ink", 1, 8, 3) + dot(3, 8, "steel", 0, 3, 1)),
        "ladder": ladder(),
        "railing": railing(),
        "ram": skin(sheet("charcoal", 1), south=sheet("charcoal", 1) + box(0, 0, 3, 99, "steel", 0) + box(-1, 0, 3, 99, "steel", 0) + number("60", 13, 5, lost=.3),
                    north=sheet("charcoal", 1) + box(0, 0, 3, 99, "steel", 0) + box(-1, 0, 3, 99, "steel", 0)),
        "upper_die": rub("steel", 0),
    }


def assembler_3():
    """3: moulded housings, servo drives, barely run in."""
    blue = moulded("blue")
    kick = Paint(lambda f: f.rect(0, f.h - 2, f.w, 2, T("charcoal", -3)))
    glow = box(None or 14, 7, 8, 22, "blue", -2) + lit(17, 9, 2, 18, "led", 0)
    crown = blue + seams((29, 59), (), -3)
    post = brushed(0)
    curtain = brushed(-1) + Paint(lambda f: (f.rect(1, 4, 2, f.h - 10, T("ink")), [f.set(1, y, T("safety", 1)) for y in range(6, f.h - 8, 4)])) + lit(1, 1, 2, 2, "amber")
    bed = moulded("charcoal") + seams((28, 56), (), -2) + box(0, 0, 99, 2, "stainless", 0)
    return {
        "plinth": skin(moulded("charcoal", -1) + kick, up=moulded("charcoal", -1)),
        "bed": skin(bed, south=bed + louvre(6, 9, 16, 9), up=brushed(-1), east=moulded("charcoal") + seams((26,)) + box(0, 0, 99, 2, "stainless", 0) + door(6, 5, 16, 17), west=moulded("charcoal") + seams((26,)) + box(0, 0, 99, 2, "stainless", 0) + louvre(30, 9, 16, 9)),
        "roller_table": skin(brushed(-1), up=rollers("stainless", 0), south=brushed(-1) + seams((14, 28, 42), (), -2) + box(0, 0, 99, 2, "stainless", 1),
                             north=brushed(-1) + seams((14, 28, 42), (), -2) + box(0, 0, 99, 2, "stainless", 1)),
        "die": skin(rub("steel", 1), up=table_top()),
        "upright_west": skin(blue + seams((), (17,), -3), east=blue + glow),
        "upright_east": skin(blue + seams((), (17,), -3), west=blue + glow, east=blue + seams((), (17,), -3) + door(9, 21, 18, 12)),
        "crown": skin(crown, south=crown + bars(3, 6, 6, 4, 9, lost=.03) + number("31", 70, 8, d=0, lost=.05), up=brushed(-1),
                      east=blue + seams((30,), (), -3) + louvre(37, 7, 16, 9), west=blue + seams((30,), (), -3)),
        "crown_cap": skin(blue, south=blue + lit(8, 1, 64, 1, "led", 0), up=blue + seams((26, 53), (), -3) + bars(3, 4, -5, 4, 9, lost=.03)),
        "curtain_post_west": skin(post, east=curtain),
        "curtain_post_east": skin(post, west=curtain),
        "servo_drive": skin(flat("graphite") + Paint(lambda f: [f.rect(0, y, f.w, 1, T("graphite", 2 if y in (3,) else -2)) for y in (1, 3, *range(7, f.h - 4, 2))]) + box(0, 3, 99, 1, "stainless", 0) + box(0, -2, 99, 1, "stainless", -1),
                            cap=rings("graphite", (2, 1, 1, 0, 0), 0) + ring_bolts(8, 8) + dot(7, 7, "graphite", -2, 6, 6)),
        "status_post": brushed(-1),
        "status_lamp": flat("go"),
        "control_station": skin(moulded("graphite", 1), south=moulded("graphite", 1) + lit(1, 4, 8, 6, "screen", 0) + lit(2, 5, 4, 1, "screen", 2) + lit(2, 7, 6, 1, "screen", 1) + dot(2, 13, "stainless", -1, 6, 3) + door(1, 18, 8, 5)),
        "ram": skin(brushed(-1), south=brushed(-1) + seams((), (3,), -2)),
        "upper_die": rub("steel", 1),
    }


def stone_furnace():
    """Masonry hearth in an iron casing. The hottest, dirtiest thing on site."""
    casing = sheet("oxide")

    def straps(f):
        for y in (3, f.h - 6):
            for x in range(f.w):
                f.step(x, y, 1), f.step(x, y + 1, 0), f.step(x, y + 2, 0), f.step(x, y + 3, -2)
            for x in range(3, f.w - 1, 6):
                f.set(x, y + 1, T("steel", -1))
    straps = Paint(straps)

    def fire(f):
        """The fire at the back of the mouth: a coal bed, brighter low down."""
        for y in range(4, 20):
            for x in range(18, 38):
                k = N(3, x * 2, y * 2) + (y - 12) * .06
                if y > 7 + 3 * N(3, x, 9):
                    m = ("fire", 2) if k > .95 else ("fire", 1) if k > .62 else ("fire", 0) if k > .3 else ("ember", 1)
                    f.set(x, y, (*m, 1))
    masonry = skin(stonework(), up=stonework(15, 11, 1))
    return {
        "hearth_core": {**masonry, "south": firebrick(-1) + Paint(fire)},
        "hearth": masonry,
        "arch": firebrick(),
        "lip": skin(casting("cast", 0), up=rub("steel", -1)),
        "door": skin(casting("cast", 1), south=casting("cast", 1) + Paint(lambda f: [f.step(x, y, -2) for y in (4, 11) for x in range(f.w)]) + dot(9, 7, "steel", 1, 1, 3) + rivets(ys=(1, -3), pitch=4)),
        "casing": skin(casing + straps + seams((22,), (), -1), south=casing + straps + bars(1, 4, 9, 4, 8, lost=.25) + touch(30, 9, 10, 8, "oxide_t"),
                       west=casing + straps + panel(12, 8, 17, 10, "oxide_t"), east=casing + straps + number("08", 5, 9, lost=.45), up=sheet("oxide", -1)),
        "hood": skin(casing + rivets(ys=(-3,), pitch=5), up=sheet("oxide", -1) + bars(1, 3, -4, 4, 8)),
        "stack": skin(casing + weld(xs=(5,)) + seams((), (15,), -2) + Paint(lambda f: [f.step(x, 16, 1) for x in range(f.w)]),
                      up=flat("cast", -2) + lit(2, 2, 8, 8, "ember", 0) + lit(3, 4, 5, 4, "ember", 1)),
        "cap_ring": casting("cast", 0),
        "chute": skin(rub("steel", -1), up=rub("steel", 0, "x")),
        "chute_side": casting("cast", 0),
    }


def electric_furnace():
    """An arc furnace, repainted once and scorched since."""
    ox = sheet("oxide")

    def shell(f):
        for y in range(8):                                  # the water-cooled band: a stack of pipes
            for x in range(f.w):
                f.set(x, y, T("charcoal", (2, 1, -2)[y % 3] if y < 7 else -3))
        if f.w >= 12:
            c = f.w // 2
            for y in range(9, f.h):
                f.step(c - 2, y, 1), f.step(c + 1, y, -2)
        for x in range(2, f.w - 1, 5):
            f.step(x, f.h - 3, 1), f.step(x, f.h - 2, -1)
    return {
        "foundation": skin(concrete(-1), up=concrete(-1) + seams((46,), (46,), -1) + hazard(34, -1, 28, 7, 5, .45), side=concrete(-2)),
        "platform": skin(sheet("charcoal") + ribs(17, 7), up=chequer("charcoal", -1)),
        "rocker": casting("cast"),
        "shell": skin(ox + Paint(shell), cap=sheet("oxide", -1)),
        "roof_ring": skin(sheet("oxide", -1), cap=ox + ring_bolts(25.5, 20) + ring_bolts(18.5, 12)),
        "roof_centre": skin(firebrick(0), cap=firebrick(0) + Paint(lambda f: [f.set(x, y, ("ember", 0 + (N(4, x, y) > .4) + (N(4, x, y) > .85), 1)) for y in range(f.h) for x in range(f.w)
                            if (x - 15.5) ** 2 + (y - 15.5) ** 2 < 14 + 34 * N(4, x + 9, y)])),
        "gantry": skin(ox + weld(xs=(1,)), south=ox + conduit([(2, 0), (2, 63)], "copper", -1) + touch(1, 26, 7, 13, "oxide_t"), east=ox + ribs(6, 5), west=ox + ribs(6, 5) + panel(1, 34, 10, 12, "oxide_t")),
        "gantry_beam": skin(ox, south=ox + plate(14, 2, 12, 4) + rivets(xs=(2, -3), pitch=4), up=ox + seams((13, 27))),
        "transformer": skin(ox, south=ox + placard(9, 13) + louvre(4, 22, 16, 13) + bars(3, 3, 2, 3, 8, lost=.15), east=ox + louvre(3, 20, 10, 13) + door(1, 3, 13, 14), up=sheet("oxide", 0) + bars(3, 3, -2, 4, 6), north=ox + door(4, 8, 16, 27)),
        "bushing": skin(lines("porcelain", (1, 0, -2)), up=flat("copper")),
        "cable": flat("rubber", 1),
        "tap_spout": skin(casting("cast", 0), up=firebrick(-1) + lit(4, 0, 4, 4, "fire", 0) + lit(5, 1, 2, 3, "fire", 2), south=casting("cast", 0) + lit(4, 0, 4, 2, "fire", 0) + lit(5, 0, 2, 1, "fire", 2)),
        "electrode": skin(flat("graphite") + Paint(lambda f: [(f.rect(0, y, f.w, 1, T("graphite", -2)), f.rect(0, y + 1, f.w, 1, T("graphite", 1))) for y in range(5, f.h - 8, 9)])
                          + lit(0, -5, 6, 3, "ember", 1) + lit(0, -1, 6, 4, "fire", 1) + lit(2, -1, 2, 3, "arc", 1), up=rings("graphite", (1, 0, -1))),
        "electrode_arm": skin(ox, up=ox + Paint(lambda f: (f.rect(2, 0, 2, f.h, T("copper", 0)), f.rect(4, 0, 1, f.h, T("oxide", -2))))),
        "clamp": skin(casting("cast", 1), up=casting("cast", 1) + dot(2, 2, "copper", 0, 6, 6) + dot(3, 3, "copper", -2, 4, 4)),
    }


def mining_drill():
    """A drill rig: yellow over mud."""
    yel, gear = sheet("yellow"), sheet("charcoal", 1)
    leg = yel + weld(xs=(1,)) + Paint(lambda f: [(f.step(x, y, -2), f.step(x, y + 1, 1)) for y in range(22, f.h, 28) for x in range(f.w)])
    hood = gear + box(0, 0, 99, 5, "yellow", 0) + seams((), (5,), -2) + rivets(ys=(8, -3), pitch=6)
    glazed = yel + box(2, 1, 99, 5, "glass", 0)
    return {
        "skid": skin(sheet("charcoal"), side=sheet("charcoal") + Paint(lambda f: (f.rect(0, 0, f.w, 1, T("charcoal", 1)), f.rect(0, 1, f.w, 1, T("charcoal", -3)), f.rect(0, f.h - 2, f.w, 1, T("charcoal", 0))))),
        "deck": skin(sheet("charcoal", -1), up=chequer("charcoal", 0)),
        "house": skin(yel + seams((15, 29)), east=yel + louvre(4, 8, 16, 15) + door(24, 5, 14, 29) + bars(2, 5, 26, 4, 8, lost=.25), west=yel + seams((15, 29)) + louvre(4, 8, 22, 12) + panel(29, 14, 12, 15, "yellow_t"),
                      north=yel + door(8, 5, 20, 27), up=yel + seams((), (15, 29)) + bars(2, 9, -5) + box(12, 17, 12, 9, "charcoal", 0) + Paint(lambda f: [f.rect(13, y, 10, 1, T("charcoal", -3)) for y in (19, 21, 23)])),
        "lug": skin(flat("steel", -1), side=flat("steel", -1) + dot(1, 1, "charcoal", -3, 2, 2)),
        "cab": skin(yel, east=yel + placard(8, 5) + touch(1, 11, 12, 7, "yellow_t"), south=yel + louvre(6, 9, 20, 6) + number("22", 23, 2, m="ink", d=1, lost=.1)),
        "cab_glazed": skin(yel, east=glazed, west=yel + box(0, 1, 99, 5, "glass", 0)),
        "windscreen": skin(flat("yellow", -1), south=glass() + box(0, 0, 99, 2, "yellow", -1) + box(0, 0, 2, 99, "yellow", -1) + box(-1, 0, 2, 99, "yellow", -1) + box(13, 0, 2, 99, "yellow", -1)
                           + Paint(lambda f: [f.set(16 + k // 2, 17 - k, T("rubber", 0)) for k in range(12)])),
        "collar": skin(sheet("charcoal"), side=sheet("charcoal") + hazard(0, 0, 28, 6, 5, .35), up=flat("graphite", -2) + box(0, 0, 99, 3, "steel", -2) + box(0, 0, 3, 99, "steel", -2) + box(-1, 0, 3, 99, "steel", -2) + box(0, -1, 99, 3, "steel", -2)),
        "mast_leg": skin(leg, south=leg + Paint(lambda f: [f.set(3 + i, y, T("yellow", -3)) for y in range(10, f.h - 6, 9) for i in range(2)]), east=leg + conduit([(5, 0), (5, 111)])),
        "crown_block": skin(yel, south=yel + number("60", 4, 1, m="ink", d=1, lost=.2) + dot(14, -2, "charcoal", 0, 12, 4) + lit(16, -2, 8, 2, "lamp", 1), up=yel + seams((13, 27))),
        "backstay": skin(sheet("yellow", -1), side=sheet("yellow", -1) + Paint(lambda f: [(f.step(x, y, -2)) for y in (50,) for x in range(f.w)])),
        "spoil_lip": rub("steel", 0, "y"),
        "spoil_side": rub("steel", -1),
        "cable_reel": skin(lines("rubber", (2, 0, 1, -1), 1, "y"), cap=rings("charcoal", (1, 0, -1, 1)) + dot(6, 6, "steel", 0, 4, 4)),
        "reel_bracket": sheet("charcoal"),
        "railing": railing(),
        "sheave": skin(rub("steel", -1), cap=spokes("cast", 1, 2, 2, 4)),
        "drill_head": skin(gear, south=hood, east=hood, west=hood, north=hood),
        "head_motor": fins("charcoal", 0),
        "auger": Paint(lambda f: [f.set(x, y, T("steel", (1, 1, 0, -1, -3, -3, -2, -1)[(x + y) % 8])) for y in range(f.h) for x in range(f.w)]),
    }


def lab():
    """Prefabricated, sealed, a year old. Clean because it has to be."""
    white, tin = moulded("white", 1), moulded("galv", 1)

    def screens(X, Y, W, H):
        """Lit glass with benches and readouts behind it."""
        def fn(f):
            for y in range(H):
                for x in range(W):
                    f.set(X + x, Y + y, ("litglass", 1 if y < H * .45 else 0, 1))
            x = 3
            k = 0
            while x < W - 7:
                w = (9, 6, 12, 5, 8)[k % 5]
                w = min(w, W - 2 - x)
                y0 = (3, 5, 2, 4)[k % 4]
                for y in range(y0, H - 3):
                    for i in range(w):
                        f.set(X + x + i, Y + y, ("screen", 0, 1))
                for r in range(y0 + 1, H - 4, 2):                       # lines of readout, each its own length
                    for i in range(1, 2 + hash_(r, k, 4) % max(1, w - 2)):
                        f.set(X + x + i, Y + r, ("screen", 2 if r == y0 + 1 else 1, 1))
                x += w + (4, 7, 3)[k % 3]
                k += 1
            for x in range(W):
                f.set(X + x, Y + H - 2, ("litglass", 0, 1)), f.set(X + x, Y + H - 1, T("glass", -1))
            for x in range(21, W, 21):
                f.rect(X + x, Y, 1, H, T("stainless", -2))
            for y in range(H // 2):
                f.set(X + 1 + y, Y + H // 2 - y, ("litglass", 3, 1)), f.set(X + 2 + y, Y + H // 2 - y, ("litglass", 2, 1))
        return Paint(fn)

    def skylight(f):
        for y in range(2, f.h - 2):
            for x in range(2, f.w - 2):
                f.set(x, y, T("stainless", -1) if (x - 2) % 11 == 10 else ("litglass", 2 if (x + y) % 19 > 3 else 3, 1))
    white2 = white + seams((28, 56), (), -2)
    return {
        "jack_leg": skin(flat("charcoal", -1), up=flat("steel", -1)),
        "skid": skin(moulded("charcoal"), side=moulded("charcoal") + box(0, 0, 99, 1, "charcoal", 2)),
        "cabin": skin(white2, up=white + seams((28, 56), (31,), -1), south=flat("stainless", -1) + box(5, 12, 66, 18, "stainless", 0) + screens(7, 14, 62, 13),
                      east=white + seams((44,), (), -2) + box(3, 13, 34, 17, "stainless", 0) + screens(5, 15, 30, 13), west=white2 + door(6, 8, 16, 31), north=white2 + louvre(33, 8, 18, 9)),
        "wall_below": skin(white, south=white + seams((28, 56), (), -2) + number("05", 5, 5, m="ink", lost=.02)),
        "wall_above": skin(white, south=white + seams((28, 56), (), -2)),
        "wall_west": white,
        "wall_door": skin(white, south=white + Paint(lambda f: (f.rect(1, 0, 12, 14, T("white", -2)), f.rect(2, 0, 10, 14, T("white", 1)), f.rect(4, 2, 6, 6, T("glass", 1)), f.rect(4, 2, 2, 3, T("glass", 2)), f.rect(9, 9, 2, 2, T("stainless", -2))))),
        "door_canopy": brushed(-1),
        "door_lamp": flat("go"),
        "step_upper": skin(galv(-1), up=grating("galv", 1)),
        "step_lower": skin(galv(-1), up=grating("galv", 1)),
        "air_handler": skin(tin, south=tin + louvre(3, 3, 17, 9) + door(22, 2, 9, 11), east=tin + seams((12,)), up=tin + seams((16,), (12,), -1) + Paint(lambda f: [f.set(x, y, T("galv", 1 if x % 4 == 0 or y % 4 == 0 else -3)) for x in range(5, 14) for y in range(3, 11)])),
        "duct": skin(tin, up=tin + Paint(lambda f: [(f.rect(x, 0, 1, f.h, T("galv", 2)), f.rect(x + 1, 0, 1, f.h, T("galv", -2))) for x in range(7, f.w, 12)]), south=tin + Paint(lambda f: [(f.rect(x, 0, 1, f.h, T("galv", 2)), f.rect(x + 1, 0, 1, f.h, T("galv", -2))) for x in range(7, f.w, 12)])),
        "fan_unit": skin(tin, up=tin + Paint(lambda f: [f.set(x, y, T("graphite", -1)) for x in range(f.w) for y in range(f.h) if (x - 11.5) ** 2 + (y - 11.5) ** 2 < 108])),
        "rooflight": skin(brushed(-1), up=flat("stainless", 0) + Paint(skylight)),
        "stack": skin(brushed(0) + Paint(lambda f: f.rect(0, f.h // 2, f.w, 1, T("stainless", -3))), up=flat("stainless", 0) + dot(1, 1, "ink", 0, 4, 4)),
        "stack_collar": flat("stainless", -1),
        "stay": flat("stainless", -2),
        "gas_cylinder": skin(sheet("steel", 0) + box(0, 0, 99, 4, "charcoal", 0) + box(1, 0, 3, 3, "copper", 0) + box(0, 9, 99, 2, "safety", -1) + box(0, 22, 99, 1, "steel", -3), up=flat("charcoal", 1) + dot(1, 2, "copper", 0, 2, 2)),
        "cylinder_rack": flat("charcoal", -1),
        "gas_line": brushed(0),
        "rotor": fan("galv", 0),
    }


def flange(m="steel", d=-1, bore="alu"):
    """A bolted blank flange."""
    def fn(f):
        c, e = (f.w - 1) / 2, (f.h - 1) / 2
        if f.w >= 14 and f.h >= 14:
            for y in range(f.h):
                for x in range(f.w):
                    r = ((x - c) ** 2 + (y - e) ** 2) ** .5
                    if 4.2 < r < 5.2:
                        f.step(x, y, -2)
                    elif r <= 4.2:
                        f.set(x, y, T(bore, -1))
            for x, y in ((2, 2), (7, 1), (f.w - 3, 2), (f.w - 2, 7), (f.w - 3, f.h - 3), (8, f.h - 2), (2, f.h - 3), (1, 8)):
                f.set(x, y, T("steel", 2)), f.step(x, y + 1, -1)
    return sheet(m, d) + Paint(fn)


def chemical_plant():
    """Reactor and column. Leaks at its flanges, clean elsewhere."""
    green, alu = sheet("green"), sheet("alu")

    def deck(f):
        for y in range(f.h):
            for x in range(f.w):
                if 43 <= x <= 54:
                    f.set(x, y, T("galv", -4 if x % 3 and y % 4 else -1))
    clad = courses("alu", 16) + weld(xs=(3,))
    pipe = alu + Paint(lambda f: [(f.rect(*r, T("steel", 0))) for k in range(14, max(f.w, f.h) - 4, 24) for r in [((k, 0, 2, f.h) if f.w >= f.h else (0, k, f.w, 2))]])
    return {
        "skid": skin(sheet("charcoal"), side=sheet("charcoal") + Paint(lambda f: (f.rect(0, 0, f.w, 1, T("charcoal", 1)), f.rect(0, 1, f.w, 1, T("charcoal", -3)))) + ribs(23, 11), up=chequer("green", -2) + Paint(deck) + seams((31, 66), (47,), -1)),
        "column": skin(clad, cap=rings("alu", (1, 0, -1, 0)) + ring_bolts(9.5, 12)),
        "column_cap": skin(alu, cap=rings("alu", (0, 1))),
        "obstruction_lamp": flat("red"),
        "platform": skin(sheet("galv"), up=grating("galv", 0), down=flat("galv", -3)),
        "railing": railing(),
        "ladder": ladder(),
        "platform_lamp": flat("lamp"),
        "reactor_leg": sheet("charcoal"),
        "reactor": skin(green + Paint(lambda f: [(f.step(x, 2, 1), f.step(x, 4, -2), f.step(x, 26, -2), f.step(x, 27, 1)) for x in range(f.w)]), cap=green + ring_bolts(17, 16),
                        south=green + Paint(lambda f: [(f.step(x, 2, 1), f.step(x, 4, -2), f.step(x, 26, -2), f.step(x, 27, 1)) for x in range(f.w)]) + Paint(lambda f: None if f.w < 10 else (f.rect(f.w // 2 - 4, 9, 8, 8, T("steel", -2)), f.rect(f.w // 2 - 3, 10, 6, 6, T("glass", 1)), f.rect(f.w // 2 - 3, 10, 3, 2, T("glass", 3))))),
        "reactor_flange": skin(sheet("green", -1), cap=sheet("green", -1) + ring_bolts(11.5, 16)),
        "gearbox": skin(sheet("charcoal", 1), side=sheet("charcoal", 1) + dot(2, 2, "steel", 0, 2, 2)),
        "agitator_motor": skin(fins("charcoal", 0, "y"), up=sheet("charcoal", 1) + dot(4, 4, "charcoal", -2, 4, 4)),
        "drum": skin(green + Paint(lambda f: [(f.step(x, y, -2), f.step(x + 1, y, 1)) for x in (10, 26) for y in range(f.h)]), cap=rings("green", (1, 0, 0, -1)) + dot(6, 6, "steel", 0, 4, 4)),
        "saddle": sheet("charcoal"),
        "line": pipe,
        "downcomer": pipe,
        "cabinet": skin(green, south=green + door(1, 1, 12, 20) + lit(3, 4, 2, 1, "amber") + dot(6, 4, "ink", 0, 4, 2) + placard(4, 9)),
        "pump": skin(fins("charcoal", 0, "y"), up=sheet("charcoal", 1) + dot(4, 2, "steel", 0, 4, 4)),
        "port_stub": sheet("alu", -1),
        "port_flange": flange(),
        "coupling": rub("steel", 0),
    }


def belt_texel(name, lat, s, width):
    """Rubber: chevron cleats, scuffed dull along the middle where the load rides."""
    pitch = 16 if name == "transport-belt" else 8
    old = name == "transport-belt"
    c = abs(lat - width / 2)
    cleat = (s + c) % pitch < 2 and 2 < lat < width - 2
    if old and c < 6 and N(4, lat, s, 32) < .75 - c * .1:
        cleat = False                                       # worn flat in the middle
    if old and cleat and c > 5 and N(6, lat, s, 32) > .7:
        return "rubber_d", 2                                # ore dust packed behind the cleats
    return T("rubber", 1 if cleat else 0)


def belt_rails(tier):
    if tier == 1:
        base = sheet("charcoal")
        top = sheet("charcoal", 1) + Paint(lambda f: [f.set(x, y, T("steel", -1)) for y in range(f.h) for x in range(f.w) if N(5, x * 2, y, 32) > .72])
    else:
        base = top = brushed(-1, along="x")

    def side(f):
        if tier == 1:                                       # a rolled channel: lit flange, shaded web, bolts
            f.rect(0, 0, f.w, 1, T("charcoal", 1)), f.rect(0, 1, f.w, 1, T("charcoal", -2)), f.rect(0, f.h - 2, f.w, 1, T("charcoal", 0)), f.rect(0, f.h - 1, f.w, 1, T("charcoal", -2))
            for x in (8, 24):
                f.rect(x - 1, 3, 3, 3, T("steel", -2)), f.set(x, 4, T("steel", 1))
        else:
            f.rect(0, 1, f.w, 1, T("stainless", -2)), f.rect(0, f.h - 3, f.w, 3, T("charcoal", -2))
            for x in (4, 12, 20, 28):
                f.rect(x - 1, 5, 2, 2, T("stainless", -3)), f.set(x - 1, 5, T("stainless", 1))
    m, d = ("ink", 0) if tier == 3 else ("stencil", -1)
    dots = Paint(lambda f: [f.rect(1, 16 - 2 * tier + 4 * k, 2, 2, T(m, d)) for k in range(tier)] if f.w < 6 else None)
    return {
        "rail": skin(base, east=base + Paint(side), west=base + Paint(side), up=top + dots),
        "rail_bend": skin(base, side=base + Paint(side) if tier == 1 else base, up=top),
        "foot": sheet("charcoal", -1),
        "underbelt": flat("rubber", -1),
    }


def ram(split):
    """A hydraulic ram: bright rod above, dark barrel and gland below."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T("charcoal", 0)), f.rect(0, 0, f.w, split, T("steel", 2))
        f.rect(0, split, f.w, 2, T("charcoal", 2)), f.rect(0, split + 2, f.w, 1, T("charcoal", -2))
        if f.w > 2:
            f.rect(f.w - 1, 0, 1, split, T("steel", 0)), f.rect(f.w - 1, split + 3, 1, f.h, T("charcoal", -1))
    return Paint(fn)


def inserter(fast):
    org = sheet("orange") if fast else sheet("orange") + grain(.1, 3, 5)
    dark = sheet("charcoal") if fast else casting("cast")
    n = 2 if fast else 1
    pin = dot(3, 3, "steel", -2, 4, 4) + dot(4, 4, "steel", 1, 2, 2)
    bolts = Paint(lambda f: [f.rect(x, y, 2, 2, T("steel", 0)) for x in (2, f.w - 4) for y in (2, f.h - 4)])
    band = ("stencil", 2)

    def bands(sign):
        def fn(f):
            for k in range(n):
                x = f.w - 7 - 5 * k if sign > 0 else 4 + 5 * k
                for y in range(f.h):
                    for i in range(3):
                        if N(3, i + x, y * 2) > (.12 if fast else .25):
                            f.set(x + i, y, band)
        return Paint(fn)

    def upband(f):
        for k in range(n):
            for y in range(3):
                for x in range(f.w):
                    if N(3, x, y + k * 9) > .2:
                        f.set(x, 4 + 5 * k + y, band)
    edge = Paint(lambda f: [(f.step(x, 0, 1), f.step(x, f.h - 1, -1)) for x in range(f.w)])
    jaw = rub("steel", -1, "y") + Paint(lambda f: [f.rect(0, y, f.w, 1, T("steel", -3)) for y in (f.h - 2, f.h - 4)])
    out = {
        "foot": skin(dark, up=dark + bolts),
        "pedestal": dark,
        "king_post": skin(org, south=org + number("7", 2, 3, lost=.3) if fast else org),
        "cheek": skin(org, west=org + pin, east=org + pin),
        "boom": skin(org + edge, east=org + edge + bands(1), west=org + edge + bands(-1), up=org + Paint(upband)),
        "stick_ram": skin(sheet("charcoal", 0), up=sheet("charcoal", 0) + box(0, 0, 99, 5, "steel", 2) + box(0, 5, 99, 1, "charcoal", 2)),
        "stick": skin(org + (Paint(lambda f: (f.rect(0, f.h - 7, f.w, 7, T("steel", 0)), f.rect(0, f.h - 7, f.w, 1, T("steel", -3)))) if fast else flat_none()), ),
        "boom_ram": ram(8),
        "grab_head": skin(dark, side=dark + dot(1, 1, "steel", 0) + dot(-2, 1, "steel", 0)),
        "jaw": skin(jaw, up=flat("steel", -2), down=flat("steel", 0)),
    }
    if fast:
        out["slew_drum"] = skin(org, side=org + seams((), (2,), -2) + louvre(5, 3, 9, 4), up=org)
        out["hydraulic_pack"] = skin(dark, south=dark + louvre(2, 3, 9, 6) + lit(-2, 1, 1, 1, "go"), up=dark + bars(2, 2, 1, 3, 6, lost=.1) + dot(11, 2, "steel", 0, 3, 3))
    else:
        out["slew_ring"] = skin(lines("steel", (0, -1, -3), -1, "y"), up=casting("cast", -1))
        out["deck"] = skin(dark, up=chequer("cast"))
        out["counterweight"] = skin(casting("cast", 0), up=casting("cast", 0) + bars(1, 2, -1, 3, 5, lost=.15), south=casting("cast", 0) + number("40", 7, 2, d=-1, lost=.35))
    return out


def flat_none():
    return Paint(lambda f: None)


def electric_pole():
    post = timber()
    return {
        "footing": concrete(-1),
        "post": skin(post, south=post + dot(0, 46, "galv", 0, 4, 3) + dot(1, 52, "stencil", 0, 2, 6), up=timber(-1)),
        "crossarm": skin(timber(1), up=timber(0), south=timber(1) + dot(12, 1, "galv", 0, 2, 2)),
        "brace": galv(-1),
        "insulator": skin(lines("porcelain", (1, 0, -2)), up=flat("copper")),
    }


def substation():
    k = sheet("kiosk")
    return {
        "foundation": skin(concrete(-1), side=concrete(-2)),
        "tank": skin(k + weld(ys=(3,)), south=k + weld(ys=(3,)) + plate(4, 8, 9, 6) + dot(27, 6, "steel", -1, 4, 9) + dot(28, 7, "glass", 3, 2, 7) + number("11", 5, 18, lost=.3) + touch(19, 20, 12, 9, "kiosk_t")),
        "lid": skin(sheet("kiosk", 1), up=sheet("kiosk", 1) + rivets(ys=(1, -3), pitch=5)),
        "fin": skin(sheet("kiosk", 0), side=sheet("kiosk", 0) + Paint(lambda f: [f.step(x, y, -1) for x in range(3, f.w - 1, 4) for y in range(2, f.h - 2)] if f.w > 5 else None)),
        "fin_header": k,
        "conservator": skin(k, cap=rings("kiosk", (1, 0, -1))),
        "conservator_leg": sheet("kiosk", -1),
        "insulator": skin(lines("porcelain", (1, 0, -2)), up=flat("copper")),
        "takeoff_post": galv(),
        "cabinet": skin(sheet("kiosk", 1), south=sheet("kiosk", 1) + door(1, 1, 10, 14) + placard(3, 3) + lit(-3, 3, 1, 1, "go")),
    }


def steel_chest():
    wall = sheet("steel", 0) + ribs(8, 6, 2)
    return {
        "runner": sheet("charcoal"),
        "body": skin(wall, south=wall + dot(10, 0, "charcoal", 0, 4, 6) + dot(11, 4, "safety", 0, 2, 2) + bars(3, -2, 9, 2, 6, "ink", lost=.1) + number("66", 2, 13, m="ink", lost=.3)),
        "lid": skin(sheet("charcoal", 1), up=sheet("charcoal", 1) + box(3, 3, 22, 22, "steel", -1) + grain(.2, 4) + seams((), (13,), -2) + bars(3, 6, -7, 2, 6, "ink", lost=.1)),
        "stacking_cup": skin(sheet("steel", 0), up=flat("steel", 1) + dot(1, 1, "steel", -2, 2, 2)),
    }


def pipe():
    """Clad process pipe. Repeats by the thousand, so it stays quiet."""
    clad = sheet("alu", 0)

    def strap(f):
        if f.w > 8 and f.h > 3:
            x = f.w // 2
            for y in range(f.h):
                f.step(x - 1, y, 1), f.step(x, y, -2)
    under = Paint(lambda f: [f.step(x, y, -1 - (y == f.h - 1)) for y in range(f.h - 3, f.h) for x in range(f.w)] if f.h > 6 else None)
    return {
        "tube": skin(clad + under + Paint(strap), up=sheet("alu", 0)),
        "tube_top": sheet("alu", 1),
        "flange": skin(sheet("steel", -1), side=flange("steel", -1), up=sheet("steel", -1) + dot(3, 0, "steel", 1) + dot(12, 0, "steel", 1)),
        "sleeper": concrete(-1),
        "hub": skin(clad + under, up=sheet("alu", 1)),
    }


def storage_tank():
    alu = sheet("alu")

    def radial(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = abs(x - c), abs(y - c)
                if dx < .6 or dy < .6 or abs(dx - dy) < .7:
                    f.step(x, y, -1)
    roof = alu + Paint(radial)
    marks = Paint(lambda f: [f.set(x, y, T("ink")) for y in range(2, f.h, 4) for x in range(1 if y % 8 == 2 else 3, f.w - 1)])
    return {
        "foundation": skin(concrete(-1), side=concrete(-2)),
        "shell": skin(courses("alu", 14, 0, "charcoal") + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h - 14) if y // 14 % 2 == 0 for x in range(9, f.w, 23)]), cap=roof,
                      south=courses("alu", 14, 0, "charcoal") + Paint(lambda f: None if f.w < 30 else number("4-04", f.w - 26, 10, m="ink", lost=.35)(f))),
        "roof": skin(sheet("alu", -1), cap=roof + ring_bolts(35, 28)),
        "roof_centre": skin(sheet("alu", -1), cap=sheet("alu", 1) + dot(7, 24, "charcoal", 1, 8, 8) + dot(8, 25, "charcoal", 0, 6, 6) + dot(10, 25, "steel", 1, 2, 1)),
        "vent": skin(sheet("charcoal", 1), side=lines("charcoal", (1, -2), 0)),
        "gauge_board": skin(flat("stencil", -1), south=flat("stencil", 0) + marks),
        "ladder": ladder(),
        "railing": railing(),
        "port_stub": sheet("alu", -1),
        "port_flange": flange(),
        "valve_stem": sheet("steel", -1),
        "handwheel": skin(flat("oxide", 1), up=flat("oxide", 1) + Paint(lambda f: [f.set(x, y, T("charcoal", -2)) for x in range(1, f.w - 1) for y in range(1, f.h - 1) if x not in (3, 4) and y not in (3, 4)])),
        "gauge_pointer": flat("orange", 1),
    }


def beacon():
    """The newest thing on site."""
    shell = moulded("radome")
    top = box(0, 0, 99, 2, "stainless", 0)

    def bands(f):
        for k in range(max(f.w, f.h)):
            t = T("orange", 0) if (k // 12) % 2 == 0 else T("stencil", 0)
            f.rect(*((k, 0, 1, f.h) if f.w >= f.h else (0, k, f.w, 1)), t)

    def status(X, Y, n):
        def fn(f):
            f.rect(X, Y, n * 4 + 3, 5, T("graphite", -1))
            for i in range(n):
                c = (("go", 0, 1), ("go", 0, 1), ("screen", 1, 1), ("amber", 0, 1), ("go", 0, 1), ("screen", 1, 1))[i % 6]
                f.rect(X + 2 + i * 4, Y + 2, 2, 1, c)
        return Paint(fn)

    def back(f):
        for x in range(f.w):
            for y in range(f.h):
                f.set(x, y, T("stainless", 0 if x % 8 in (2, 3) or y in (5, 6, f.h - 7, f.h - 6) else -3))
    unit, rim = moulded("graphite", 1), brushed(-1)
    kick = Paint(lambda f: f.rect(0, f.h - 2, f.w, 2, T("charcoal", -3)))
    s = seams((20, 40, 60), (), -2)
    return {
        "plinth": skin(moulded("charcoal", -1) + kick, up=moulded("charcoal", -1) + seams((46,), (46,), -1)),
        "shelter": skin(shell + s + top, south=shell + seams((20, 40), (), -2) + top + status(6, 6, 8) + louvre(10, 17, 18, 7) + door(55, 5, 13, 22), east=shell + seams((21, 43), (), -2) + top + status(5, 6, 5), west=shell + seams((21, 43), (), -2) + top + louvre(24, 8, 16, 12),
                        up=shell + seams((20, 40, 60), (32,), -1)),
        "condenser": skin(unit, side=unit + louvre(2, 2, 12, 6, 2), up=flat("graphite", -2)),
        "neck": skin(brushed(0) + Paint(lambda f: [f.step(x, y, -2) for y in (13,) for x in range(f.w)]), cap=rim),
        "bearing": skin(rub("steel", -1), cap=rub("steel", 0)),
        "fan": fan("stainless", -1),
        "scanner": skin(rim, south=Paint(bands), up=Paint(bands), north=Paint(back)),
        "feed_boom": rim,
        "horn": skin(moulded("graphite", 2), north=flat("graphite", 0)),
        "back_frame": brushed(-2),
        "lamp_post": rim,
        "aerial": brushed(-1),
        "cable_trunk": skin(moulded("graphite", 1), up=moulded("graphite", 1) + seams((), (8, 16), -1)),
        "lamp": flat("red"),
    }


def stone_wall():
    return {"foot": flat("concrete"), "stem": flat("concrete")}         # all of it is in wear.wall


SKINS = {
    "transport-belt": belt_rails(1), "express-transport-belt": belt_rails(3), "inserter": inserter(False), "fast-inserter": inserter(True),
    "assembling-machine-1": assembler_1(), "assembling-machine-2": assembler_2(), "assembling-machine-3": assembler_3(),
    "stone-furnace": stone_furnace(), "electric-furnace": electric_furnace(), "electric-mining-drill": mining_drill(), "lab": lab(),
    "chemical-plant": chemical_plant(), "small-electric-pole": electric_pole(), "substation": substation(), "steel-chest": steel_chest(),
    "stone-wall": stone_wall(), "pipe": pipe(), "storage-tank": storage_tank(), "beacon": beacon(),
}
