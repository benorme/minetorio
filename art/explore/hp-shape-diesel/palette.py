"""Diesel works palette. Paints are deep and greyed; ramps run soot to dust in
seven close tones so wear and shade stay quiet. BASE is the tone of a flat sheet.
Names match Heavy Plant's, so the shared base models can be painted with it."""
from kit import Palette


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def _hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def ramp(base, dust="#8f887a", soot="#0d0c0c", hi=(.10, .21, .36), lo=(.60, .38, .18)):
    """Seven tones: three toward soot, the paint, three toward dust."""
    b, d, s = _rgb(base), _rgb(dust), _rgb(soot)
    mix = lambda a, c, k: [x + (y - x) * k for x, y in zip(a, c)]   # noqa: E731
    return [_hex(mix(b, s, k)) for k in lo] + [base] + [_hex(mix(b, d, k)) for k in hi]


PALETTE = Palette({
    "structure": {
        "charcoal":  ramp("#2b2d2f", "#85827a"),            # black-painted steel
        "cast":      ramp("#302c29", "#80776a"),            # oiled cast iron
        "steel":     ramp("#63676a", "#c9c8c2", hi=(.2, .42, .7)),     # worked bare steel
        "galv":      ramp("#5f6666", "#a5a69e"),
        "alu":       ramp("#7f8486", "#d6d6d0", hi=(.2, .42, .72), lo=(.55, .34, .16)),   # aircraft skin
        "stainless": ramp("#7b8184", "#dcdcd6", hi=(.2, .45, .75), lo=(.55, .34, .16)),
        "rubber":    ramp("#1b1b1c", "#6e6a62"),
        "graphite":  ramp("#222223", "#77746e"),
        "canvas":    ramp("#4f4a39"),
        "concrete":  ["#3d3b37", "#4a4843", "#55534d", "#5f5c56", "#68655e", "#706d66", "#79766e", "#838078"],
        "stone":     ramp("#4b4741", "#8b8678"),
        "firebrick": ramp("#5e3a2a", "#a08468"),
        "timber":    ramp("#3a2f24", "#7d7260"),
        "porcelain": ramp("#4a2a20", "#b08a70"),
        "copper":    ramp("#7c4a2c", "#d0a070"),
        "glass":     ["#0a1012", "#101a1c", "#1a282a", "#33474a", "#6f8a8c"],
    },
    "family": {
        "blue":   ramp("#2b3f51"),
        "oxide":  ramp("#5f2d22"),
        "yellow": ramp("#856023"),
        "orange": ramp("#7b4224"),
        "green":  ramp("#2b503e"),
        "white":  ramp("#aba48f", "#e6e0cd", hi=(.22, .45, .75), lo=(.45, .26, .12)),    # laboratory cream enamel
        "kiosk":  ramp("#39433a"),
        "radome": ramp("#747a75", "#c8c6bb"),
    },
    "wear": {
        "rust":   ["#291a13", "#382218", "#48291b", "#583422", "#6a432d"],
        "primer": ["#33261f", "#42312a", "#514036", "#645146"],
        "oil":    ["#0d0c0b", "#151311", "#1f1c19"],
    },
    "marks": {
        "stencil": ["#8f8a7b", "#b0aa98", "#c9c3b0"],
        "ink":     ["#131312"],
        "safety":  ["#5e4611", "#7d5c14", "#a07818"],
    },
    "light": {
        "fire":   ["#e8631a", "#ffab3d", "#ffe08a"],
        "ember":  ["#8c2a0e", "#d9501c"],
        "arc":    ["#cfefff", "#ffffff"],
        "lamp":   ["#ffc56b"],
        "led":    ["#f3efdc"],
        "screen": ["#4f9c7c", "#9fe0b8"],                  # cathode-ray green
        "go":     ["#69c46a"],
        "amber":  ["#ffab2e"],
        "red":    ["#e8402c"],
        "litglass": ["#5b8f93", "#93c4c4", "#cfe9e2"],     # tube-lit glazing
    },
})

BASE = {k: 0 for k in PALETTE.roles["light"]}
BASE.update({"fire": 1, "screen": 1, "litglass": 1, "stencil": 1, "ink": 0, "safety": 2, "rust": 2, "primer": 2, "oil": 1,
             "concrete": 4, "glass": 2})
BASE.update({m: 3 for r in ("structure", "family") for m in PALETTE.roles[r] if m not in BASE})
