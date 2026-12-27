"""How the six kept base models are painted: this variant's palette, painters
and wear, on the shared base's boxes."""
from kit.model import SIDES
from kit.paint import Paint, at, emit, rect
from painters import (T, bare, bars, concrete, courses, door, fan, flat, galv, hatch, ladder, lamp, louvre, moulded, nameplate, on, placard, plate, porcelain,
                      px, railing, seam, stainless, timber, drips)
from parts import beam, bolts, edgebolts


def skin(all=None, **faces):
    return {"all": all, **faces}


def skin_of(model, name, d):
    s = SKINS[model][name]
    if isinstance(s, Paint):
        return s
    return s.get(d) or (s.get("side") if d in SIDES else None) or s["all"]


def band(f):
    for k in range(max(f.w, f.h)):
        t = T("orange", 0) if (k // 12) % 2 == 0 else T("stencil", 0)
        f.rect(*((k, 0, 1, f.h) if f.w >= f.h else (0, k, f.w, 1)), t)


def ribs(f):
    for x in range(f.w):
        for y in range(f.h):
            f.set(x, y, T("stainless", -1 if x % 8 in (2, 3) or y in (5, f.h - 6) else -3))


def status(f):
    f.rect(0, 0, f.w, f.h, T("graphite", 0))
    for i, x in enumerate(range(2, f.w - 1, 4)):
        f.set(x, 2, (("go", 0, 1), ("go", 0, 1), ("screen", 1, 1), ("amber", 0, 1), ("go", 0, 1))[i % 5])


def radial(f):
    """Radial laps of the roof plates."""
    c = (f.w - 1) / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x - c, y - c
            if abs(dx) < .6 or abs(dy) < .6 or abs(abs(dx) - abs(dy)) < .6:
                f.step(x, y, -1)


def wheel(f):
    """A valve handwheel over the dark flange below it."""
    c = (f.w - 1) / 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x - c), abs(y - c))
            f.set(x, y, T("steel", 0 if r > c - 1 else -1) if r > c - 1 or abs(x - c) < 1 or abs(y - c) < 1 else T("charcoal", -2))


def gauge(f):
    f.rect(0, 0, f.w, f.h, T("stencil", 1))
    for y in range(2, f.h, 2):
        f.rect(f.w - (4 if y % 10 == 0 else 2), y, 4, 1, T("ink"))


def flanged(f):
    bolts([(2, 2), (-3, 2), (2, -4), (-3, -4)])(f) if f.w >= 12 and f.h >= 12 else None


W, K = moulded("radome", 0, 26), plate("kiosk", 0, 0)
WALL = bare(0, True) + on(lambda f: [(f.step(x - 1, y, 1), f.step(x, y, -2), f.step(x + 1, y, -1)) for x in (8, 16) for y in range(2, f.h)])
CX = on(lambda f: (hatch(5, 23, 9, 9)(f), f.step(0, 0, 0)))
ROOF = flat("alu", -1) + on(radial)

SKINS = {
    "beacon": {
        "plinth": skin(flat("graphite", -1), up=flat("charcoal", -1)),
        "shelter": skin(W, south=W + door(56, -1, 14, 25, lock=1) + at(8, 5, 34, 5, on(status)) + louvre(10, 14, 22, 9, "radome") + bars(0), east=W + at(8, 5, 24, 5, on(status)) + hatch(40, 8, 14, 12)),
        "condenser": skin(flat("graphite", 1), side=flat("graphite", 1) + louvre(1, 1, 14, 8, "graphite", 1), up=flat("graphite", 0)),
        "neck": skin(stainless(0), cap=stainless(-1)),
        "bearing": skin(flat("steel", -1), cap=flat("steel") + edgebolts(5, 2)),
        "fan": fan("stainless", -1),
        "scanner": skin(flat("stainless", -1), south=on(band), up=on(band), north=on(ribs)),
        "feed_boom": flat("stainless", -1), "horn": skin(flat("graphite", 1), north=flat("graphite", -1)), "back_frame": flat("stainless", -2),
        "lamp_post": flat("stainless", -1), "aerial": flat("stainless", -1), "cable_trunk": flat("graphite", 1), "lamp": flat("red"),
    },
    "pipe": {
        "tube": skin(flat("alu", -1) + on(lambda f: [f.step(x, y, -1 if y >= f.h - 3 else 1 if y == 1 else 0) for y in range(f.h) for x in range(f.w)] if f.h == 10 else None)),
        "tube_top": flat("alu"), "flange": skin(flat("steel", -1), side=flat("steel", -1) + on(flanged)), "sleeper": concrete(-1),
        "hub": skin(flat("alu", -2), up=flat("alu", -1)),
    },
    "storage-tank": {
        "foundation": concrete(0),
        "shell": skin(courses("alu", 14, -1, "charcoal"), cap=ROOF),
        "roof": skin(flat("alu", -2), cap=ROOF), "roof_centre": skin(flat("alu", -2), cap=flat("alu", -1) + edgebolts(9, 9) + rect(8, 26, 8, 8, "charcoal", 3)),
        "vent": flat("charcoal", 1), "gauge_board": skin(flat("stencil"), south=on(gauge)), "ladder": ladder(), "railing": railing(),
        "port_stub": flat("alu", -1), "port_flange": skin(flat("steel", -1), side=flat("steel", -1) + on(flanged)), "valve_stem": flat("steel"), "handwheel": skin(flat("steel", -1), up=on(wheel)), "gauge_pointer": flat("orange", 1),
    },
    "small-electric-pole": {
        "footing": concrete(),
        "post": skin(timber(), south=timber() + px(0, 50, "galv", 1, 4, 3) + px(1, 56, "stencil", 0, 2, 7)),
        "crossarm": timber(1), "brace": flat("galv", -1), "insulator": skin(porcelain(), up=flat("copper")),
    },
    "substation": {
        "foundation": concrete(0),
        "tank": skin(K, south=K + nameplate(4, 6, 9, 6) + px(29, 6, "glass", 2, 2, 9) + drips(13, 10, 10, 10)),
        "lid": skin(flat("kiosk", 1), up=flat("kiosk", 1) + edgebolts(6, 1)), "fin": flat("kiosk", -1), "fin_header": flat("kiosk"),
        "conservator": flat("kiosk"), "conservator_leg": flat("kiosk", -1), "insulator": skin(porcelain(), up=flat("copper")),
        "takeoff_post": galv(), "cabinet": skin(K, south=K + on(lambda f: [f.step(x, y, -2) for y in range(f.h) for x in range(f.w) if x == 0 or x == f.w - 1 or y == 1]) + placard(2, 3) + lamp(9, 11, "go")),
    },
    "steel-chest": {
        "runner": flat("charcoal", -1),
        "body": skin(WALL, south=WALL + px(10, 0, "charcoal", 0, 4, 7) + px(11, 3, "safety", 0, 2, 2) + bars(3, x=-3, y=4, w=1, h=3, m="ink")),
        "lid": skin(flat("charcoal", 1), up=flat("charcoal", 1) + on(lambda f: at(4, 4, f.w - 8, f.h - 8, bare(0) + hatch(0, 0, 20, 20, False))(f)) + bars(3, x=3, y=-4, w=1, h=3, m="ink")),
        "stacking_cup": flat("steel"),
    },
}
