"""Heavy Plant, Real. Colours as they look on a dull day: every paint has gone
towards the grey-brown of the yard it stands in.

Every ramp has eight tones, dark to light, and B (4) is the tone a clean flat
surface starts from. A step is about 11 per cent, so grain made of one step
stays quiet. `<paint>_d` is the same surface under yard dust; the finishing
pass moves texels on to it, painters never ask for it by name."""
from kit import Palette

B = 4
DUST = "#857c6c"


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def _hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def mix(a, b, k):
    return _hex([p + (q - p) * k for p, q in zip(_rgb(a), _rgb(b))])


def ramp(dark, base, light, n=8):
    return [mix(dark, base, i / B) if i <= B else mix(base, light, (i - B) / (n - 1 - B)) for i in range(n)]


SURF = {  # name: dark, base, light
    "structure": {
        "charcoal": ("#101214", "#34383b", "#62676a"),     # structural steel, dark works grey
        "cast":     ("#100f0f", "#322f2d", "#5f5a54"),     # bare cast iron, oiled
        "rubber":   ("#0b0c0d", "#1d1e20", "#3b3c3d"),
        "steel":    ("#2b2e31", "#74787a", "#b4b7b6"),     # rubbed steel
        "galv":     ("#363b3d", "#7c8385", "#a9afaf"),
        "stainless": ("#3d4449", "#939ca1", "#d6dbdc"),
        "alu":      ("#41464a", "#8b9092", "#b6babb"),
        "concrete": ("#403e3a", "#7f7c74", "#a5a298"),
        "stone":    ("#211f1c", "#58544c", "#847f73"),
        "brick":    ("#1f1210", "#5e3b2f", "#8a614e"),
        "timber":   ("#15100c", "#40332a", "#6b5a4a"),
        "porcelain": ("#1c100d", "#4d2c22", "#8e6252"),
        "copper":   ("#2a1c15", "#735140", "#a98872"),
        "glass":    ("#090d0f", "#1f2b30", "#6f8890"),
        "rust":     ("#1e120d", "#4c3125", "#7c5945"),
    },
    "family": {
        "blue":   ("#10171f", "#354b60", "#6e8596"),
        "oxide":  ("#1f0f0b", "#6a3426", "#9b6350"),
        "yellow": ("#2c2110", "#9a762c", "#c4a867"),
        "orange": ("#2c150b", "#97502a", "#c08763"),
        "green":  ("#0f1f1a", "#355c4f", "#6d9082"),
        "white":  ("#50565a", "#c0c4c3", "#eceeec"),
        "kiosk":  ("#141a14", "#414d40", "#717d6e"),
        "radome": ("#444a4c", "#a3a9a8", "#d3d7d5"),
    },
}
DUSTY = ("charcoal", "cast", "rubber", "blue", "oxide", "yellow", "orange", "green", "kiosk")

roles = {r: {m: ramp(*a) for m, a in ms.items()} for r, ms in SURF.items()}
roles["under dust"] = {m + "_d": [mix(c, DUST, .13 + .012 * i) for i, c in enumerate(ramp(*a))]
                       for ms in SURF.values() for m, a in ms.items() if m in DUSTY}
roles["marks"] = {
    "stencil": ["#8c8a81", "#b0ada3", "#c8c5ba"],
    "ink":     ["#15171a", "#2a2d30"],
    "safety":  ["#4d3a12", "#7e6320", "#a5842f", "#bfa04e"],
    "valve":   ["#4a1713", "#7d2a22", "#9b443a"],
}
roles["see-through"] = {"window": ["#5f7c88", "#a9c3cb"]}
roles["light"] = {
    "fire":   ["#d9551a", "#f58a2c", "#ffc061", "#ffe6b0"],
    "ember":  ["#4e1a0d", "#8a2f12", "#bd4c1a"],
    "arc":    ["#d7ecff", "#ffffff"],
    "lamp":   ["#f0c487", "#ffe2b4"],
    "led":    ["#c9dce6", "#eef6fa"],
    "screen": ["#1f5a68", "#4fa3b2", "#a9dce4"],
    "go":     ["#52c069"], "amber": ["#f0a63a"], "red": ["#e2402f"],
    "room":   ["#6f8790", "#8fa7ae", "#b3c8cc", "#d5e2e3", "#f0f5f3"],
}
PALETTE = Palette(roles)
