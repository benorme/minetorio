"""Heavy Plant palette at double scale. A paint is one pigment under seven
levels of light: shadow tones cool and deepen, light tones pick up dust. BASE
is the tone a flat sheet starts from (index 4: four steps of shade below it,
two of light above). STEP is the brightness ratio between neighbouring tones,
so the shading pass can work in light and not in tones."""
import math
from kit import Palette


def _ramp(base, step=.15, dust=.10, cool=.16, n=7, mid=4):
    c = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    out = []
    for k in range(n):
        f = math.exp((k - mid) * step)
        v = [x * f for x in c]
        lum = .3 * v[0] + .59 * v[1] + .11 * v[2]
        if k > mid:                                 # dust: towards a warm grey of the same brightness
            a = dust * (k - mid)
            v = [x * (1 - a) + lum * g * a for x, g in zip(v, (1.06, 1.0, .9))]
        else:                                       # shade: a little towards blue-black
            a = cool * (mid - k) / mid
            v = [x * (1 - a) + lum * g * a for x, g in zip(v, (.86, .98, 1.22))]
        out.append("#%02x%02x%02x" % tuple(max(0, min(255, round(x))) for x in v))
    return out


STEP, BASE = {}, {}


def _set(names, **kw):
    out = {}
    for m, base in names.items():
        out[m] = _ramp(base, **kw)
        STEP[m], BASE[m] = kw.get("step", .15), 4
    return out


def _marks(names):
    for m, r in names.items():
        STEP[m], BASE[m] = .2, len(r) - 1
    return names


structure = {
    **_set({"rubber": "#1d1f21", "charcoal": "#2c3033", "cast": "#33302e", "graphite": "#292a2d"}, step=.17, dust=.12),
    **_set({"steel": "#6f767b", "galv": "#7b8385", "stainless": "#939c9f", "alu": "#888e8f"}, step=.13, dust=.08),
    **_set({"concrete": "#7d7a73", "ballast": "#67635d"}, step=.085, dust=.05, cool=.08),
    **_set({"stone": "#5b5850"}, step=.12, dust=.05, cool=.08),
    **_set({"firebrick": "#7a4836", "timber": "#4a3b2c", "porcelain": "#553426", "copper": "#8f5a3c", "rust": "#65402b"}, step=.16, cool=.08),
    **_set({"glass": "#1f3a42"}, step=.2, dust=0),
    **_set({"cell": "#1a2536"}, step=.14, dust=0),
}
family = _set({
    "blue": "#334a61", "oxide": "#6b3a2d", "yellow": "#957731", "orange": "#8c4a2c", "green": "#35594e",
    "white": "#b9bbb3", "kiosk": "#3b4c3a", "radome": "#a0a6a3", "cream": "#aa9c7c", "drab": "#675f42", "maroon": "#53272d"},
    step=.14, dust=.13)
STEP["white"] = STEP["radome"] = .10
family["white"] = _ramp("#b9bbb3", step=.10, dust=.04, cool=.10)
family["radome"] = _ramp("#a0a6a3", step=.10, dust=.04, cool=.10)

PALETTE = Palette({
    "structure": structure,
    "family": family,
    "marks": _marks({
        "stencil": ["#5f5e59", "#8b8981", "#b7b4a8"],
        "ink": ["#141617", "#1c1e20"],
        "safety": ["#4f3f13", "#7d6318", "#ac881f"],
        "signal": ["#4c1713", "#76231b", "#9c3023"],
        "primer": ["#4b2f27", "#6a453a"],
    }),
    "light": _marks({
        "fire": ["#d9560f", "#ff8c26", "#ffc457"],
        "arc": ["#b9e6ff", "#f4fbff"],
        "ember": ["#5a1a0c", "#8f2c0d", "#cf4c16"],
        "lamp": ["#c98f45", "#ffcf80"],
        "led": ["#a9bccb", "#e6f1fb"],
        "screen": ["#1c5560", "#2f8d99", "#77d3dc"],
        "go": ["#2f9a45", "#5fe077"],
        "amber": ["#c97d17", "#ffb63a"],
        "red": ["#a82219", "#ff4636"],
        "litglass": ["#24444c", "#3f7680", "#77aab0", "#b4d2d2"],
    }),
})
