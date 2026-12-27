"""Paint for the shared base models that this variant did not rebuild
(hp-base2x: pole, substation, chest, pipe, tank, beacon). Same materials and
wear pass as the rebuilt machines; the boxes are the base's own."""
from diesel import *            # noqa: F401,F403

POR = Paint(lambda f: [f.rect(0, y, f.w, 1, T("porcelain", 1 if y % 3 == 0 else -1)) for y in range(f.h)])


def grain():
    return Paint(lambda f: [f.set(x, y, T("timber", (0, -1, 0, 1, -2)[hash_(x, y // 14, f.w, 2) % 5])) for y in range(f.h) for x in range(f.w)])


def belt_texel(name, lat, s, w):
    return T("rubber")


def courses(m, h=14):
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m))
        for y in range(f.h):
            k = (f.h - 1 - y) % h
            if k == h - 1:
                f.rect(0, y, f.w, 1, T(m, -2))
            elif k == h - 2:
                f.rect(0, y, f.w, 1, T(m, 1))
            elif k in (h - 5, 2):
                [f.step(x, y, 1) for x in range(2, f.w, 4)]
    return Paint(fn)


wheel = Paint(lambda f: [f.set(i, j, T("oxide", 1) if f.h < 3 or 2.4 <= math.hypot(i - f.w / 2 + .5, j - f.h / 2 + .5) <= 4.2 or i in (f.w // 2, f.w // 2 - 1) or j in (f.h // 2, f.h // 2 - 1) else None) for j in range(f.h) for i in range(f.w)])
COMMON = {
    "foundation": flat("concrete", 0), "footing": flat("concrete", 0), "sleeper": flat("concrete", -1), "insulator": POR, "brace": flat("cast", 1),
    "ladder": c_ladder(), "railing": c_rail(), "valve_stem": flat("steel", -1), "handwheel": wheel,
    "port_stub": flat("cast", 1), "port_flange": flat("cast", 1),
}
SKINS = {
    "small-electric-pole": {"post": {None: grain(), "south": grain() + bars(1, 1, 50, 2, 6)}, "crossarm": grain()},
    "substation": {
        "tank": riveted("kiosk", 0, 0), "lid": flat("kiosk", 0), "fin": flat("kiosk", 0), "fin_header": flat("kiosk", -1), "conservator": {None: flat("kiosk", 0), "cap": flat("kiosk", 1)},
        "conservator_leg": flat("charcoal"), "takeoff_post": flat("charcoal", 1),
        "cabinet": {None: flat("kiosk", -1), "south": door(0, 0, 12, 16, "kiosk", 0) + gauge(3, 3, 6) + lamp(8, 11, "go", 0, 1, 1), "up": flat("kiosk", 1)}},
    "steel-chest": {"runner": flat("cast"), "body": {None: riveted("charcoal", 1, 0) + px(11, 3, "steel", 0, 2, 4), "south": riveted("charcoal", 1, 0) + panel(9, 5, 6, 5, "steel", -1)},
                    "lid": {None: flat("charcoal", 2), "up": flat("charcoal", 2) + panel(4, 4, 20, 20, "charcoal", 1) + bars(3, 7, 9, 2, 7)}, "stacking_cup": flat("cast", 1)},
    "pipe": {"tube": Paint(lambda f: [f.rect(0, y, f.w, 1, T("cast", (2, 1, 1, 1, 0, 0, 0, -1, -1, -2)[min(9, y * 10 // f.h)])) for y in range(f.h)]), "tube_top": flat("cast", 2),
             "flange": flat("cast", 0) + Paint(lambda f: [f.set(x, y, T("steel", 0)) for x in (2, f.w - 3) for y in (2, f.h - 3)] if f.w > 8 and f.h > 8 else None), "hub": flat("cast", 1)},
    "storage-tank": {"shell": courses("charcoal", 14), "roof": flat("charcoal", 1), "roof_centre": {None: flat("charcoal", 0), "cap": flat("charcoal", 2)}, "vent": flat("cast", 1),
                     "gauge_board": Paint(lambda f: [f.rect(0, y, f.w, 1, T("ink") if y % 6 == 0 else T("stencil", 0)) for y in range(f.h)]), "gauge_pointer": flat("oxide", 2)},
    "beacon": {"plinth": flat("concrete", 0),
               "shelter": {None: skin("radome", -1, 26) + louvres(8, 7, 12, 12, "radome", -1), "south": skin("radome", -1, 26) + door(12, 3, 14, 24, "radome", -1) + louvres(56, 7, 16, 12, "radome", -1) + gauge(34, 8) + gauge(43, 8), "up": skin("radome", 0, 40, 32)},
               "condenser": {None: ribbed("charcoal", 1, 3), "up": flat("charcoal", 1) + disc(None, None, 13, *T("oil", 0))}, "fan": c_fan("alu", -1),
               "neck": {None: ribbed("alu", -1, 6, False), "cap": flat("alu", -1)}, "bearing": flat("steel", 0),
               "scanner": {None: flat("radome", 1) + Paint(lambda f: [f.rect(x, 0, 1, f.h, T("radome", -2)) for x in range(5, f.w, 6)] and None), "south": ribbed("alu", 0, 3, False), "up": flat("radome", 2)},
               "feed_boom": flat("charcoal", 1), "horn": flat("alu", 0), "back_frame": flat("charcoal", 1), "lamp_post": flat("charcoal", 1), "aerial": flat("steel", 0), "cable_trunk": flat("rubber", 1), "lamp": flat("red")},
}


def skin_of(model, name, d):
    v = SKINS.get(model, {}).get(name) or COMMON.get(name) or SKINS.get(model, {}).get(None)
    if isinstance(v, dict):
        v = v.get(d) or v[None]
    return v or flat("charcoal")
