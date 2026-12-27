"""Black Works on an overcast day. Every material has seven tones made from one
base colour, tone B: shadows go cold and near black, lights go grey, never
bright. `<paint>_d` is the same surface under yard dust; the finishing pass
moves texels on to it.

Painters work in fine tones, about 12 per cent apart, where 4 is a clean flat
surface; `nearest` turns a fine tone into one of the seven at the very end."""
import math
from kit import Palette

B = 4                                                   # a clean surface, in fine tones
GAIN = (.40, .55, .76, 1, 1.17, 1.37, 1.63)
FINE = 1.12
DUST = "#6f675a"


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def _hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def mix(a, b, k):
    return _hex([p + (q - p) * k for p, q in zip(_rgb(a), _rgb(b))])


def ramp(base, bleach=.09, cold=.30):
    b, out = _rgb(base), []
    for k, g in enumerate(GAIN):
        c = [v * g for v in b]
        grey = sum(c) / 3
        if k < 3:
            t = cold * (3 - k) / 3
            c = [v * (1 - t) + grey * w * t for v, w in zip(c, (.95, 1, 1.09))]
        else:
            t = bleach * (k - 3)
            c = [v * (1 - t) + grey * w * t for v, w in zip(c, (1.05, 1.02, .95))]
        out.append(_hex(c))
    return out


CUTS = [math.log(math.sqrt(a * b)) for a, b in zip(GAIN, GAIN[1:])]
_LF = math.log(FINE)


def nearest(q):
    """The one of seven tones that a fine tone comes out as."""
    v = (q - B) * _LF
    return sum(v > c for c in CUTS)


SURF = {
    "metal": {
        "charcoal": "#2f3437", "cast": "#322e2b", "graphite": "#212428", "steel": "#6a6f72", "galv": "#6a7274",
        "stainless": "#858f96", "alu": "#767d80", "copper": "#74482f"},
    "earth": {
        "rubber": "#1c1d1f", "concrete": "#6b6860", "stone": "#4f4b45", "brick": "#6b3a29", "timber": "#3b3027", "ballast": "#504d47",
        "porcelain": "#54301f", "rust": "#4f3223", "soil": "#4c4133", "glass": "#1b262b"},
    "family": {
        "blue": "#30475b", "oxide": "#6c3224", "yellow": "#87672d", "orange": "#8c4924", "green": "#305143", "white": "#b3b7b3",
        "kiosk": "#414d39", "radome": "#8d9492", "plum": "#4c323a"},
}
DUSTY = ("charcoal", "cast", "blue", "oxide", "yellow", "orange", "green", "kiosk", "plum")

roles = {r: {m: ramp(c, .05 if r != "family" else .09) for m, c in ms.items()} for r, ms in SURF.items()}
roles["under dust"] = {m + "_d": [mix(c, DUST, .15 + .012 * i) for i, c in enumerate(ramp(c0))]
                       for ms in SURF.values() for m, c0 in ms.items() if m in DUSTY}
roles["marks"] = {
    "stencil": ["#84827a", "#a6a399", "#bebbb1"],
    "ink":     ["#131517", "#26292c"],
    "safety":  ["#46350f", "#73591b", "#977625", "#b0913f"],
    "valve":   ["#451512", "#70241c", "#8d362b"],
}
roles["see-through"] = {"window": ["#5f7f8a", "#a4c0c8"]}
roles["light"] = {
    "fire":   ["#d2501a", "#f2852a", "#ffbd5c", "#ffe4ac"],
    "ember":  ["#48190d", "#842c11", "#b94818"],
    "lamp":   ["#e6ab5e", "#ffd592"],
    "led":    ["#b9d4dd", "#eaf6f8"],
    "cold":   ["#14262d", "#1f3f49", "#2f6470", "#4b8f9b", "#83c1c8", "#c0e4e6", "#ecfbfb"],
    "beam":   ["#2f6f8c", "#62a9c6", "#b4e2ee"],
    "screen": ["#1c505e", "#48a0b0", "#a4dbe2"],
    "go":     ["#4dc266"], "amber": ["#f2a637"], "red": ["#e4402f"],
    "room":   ["#566e77", "#7a949c", "#a2babf", "#c9d9da", "#e9f1ee"],
}
PALETTE = Palette(roles)
