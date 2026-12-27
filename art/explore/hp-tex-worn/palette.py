"""Heavy Plant after twenty years. The base's family hues, greyed by sun and
dust. Every ramp runs dark to light; BASE is the tone a flat sheet starts from.

Each material also has stained versions, made here by mixing its own ramp with
the stain, so a stain always shows what it lies on:
  _f faded by sun    _t touched up, slightly wrong shade    _r rust-stained
  _o oil and soot    _d dusted                               _h scorched
"""
from kit import Palette


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def mix(ramp, other, k):
    """Each tone moved a fraction k toward `other` (a colour, or a ramp of the same length)."""
    o = [other] * len(ramp) if isinstance(other, str) else other
    return ["#%02x%02x%02x" % tuple(round(a + (b - a) * k) for a, b in zip(_rgb(x), _rgb(y))) for x, y in zip(ramp, o)]


STRUCTURE = {
    "charcoal":  ["#0e1012", "#16181b", "#1f2225", "#292d30", "#363b3f", "#474d51", "#5e6467"],
    "cast":      ["#0f0f0f", "#181818", "#222222", "#2d2d2c", "#3a3937", "#4a4845", "#5e5b56"],
    "rubber":    ["#0a0b0c", "#101113", "#16171a", "#1d1f21", "#26282a", "#323436"],
    "graphite":  ["#0c0d0f", "#131416", "#1a1b1e", "#222427", "#2d2f33", "#3b3e42"],
    "steel":     ["#212427", "#33373b", "#484d51", "#5f656a", "#7a8085", "#989ea2", "#b9bec0"],
    "galv":      ["#30363a", "#444b4e", "#585f62", "#6c7375", "#808787", "#949a98", "#a9aeaa"],
    "stainless": ["#363d43", "#4e565d", "#69727a", "#868f96", "#a2aab0", "#bcc3c7", "#d4d8da"],
    "alu":       ["#383d3f", "#4b5153", "#5f6667", "#747a7b", "#898e8e", "#9da1a0", "#b1b4b1"],
    "concrete":  ["#2f2f2c", "#3f3f3b", "#4f4e4a", "#5d5c57", "#6b6a64", "#787771", "#86857e", "#96958d"],
    "stone":     ["#171614", "#23211f", "#302e2b", "#3f3c38", "#4f4b46", "#625d56"],
    "firebrick": ["#26140d", "#3c2015", "#55301f", "#6e422c", "#87573d", "#a07256"],
    "timber":    ["#15100b", "#1f1811", "#2c2218", "#3a2e21", "#4b3d2d", "#5f503d"],
    "porcelain": ["#1e0f0a", "#2f1810", "#452419", "#5c3324", "#754634", "#94664f"],
    "copper":    ["#301b11", "#4b2a1a", "#6b3e26", "#895536", "#a57150", "#5f7f70"],
    "glass":     ["#060d10", "#0b161a", "#122227", "#1b3138", "#2b474e", "#6f9299"],
}
FAMILY = {
    "blue":   ["#111b27", "#192839", "#22374e", "#2c4763", "#3a5976", "#4f6e89", "#6c889e"],
    "oxide":  ["#22100c", "#361811", "#4b2319", "#613024", "#784232", "#905a48", "#a77865"],
    "yellow": ["#34270e", "#4d3b14", "#6c521b", "#8b6a23", "#a37f32", "#b6954e", "#c6ab72"],
    "orange": ["#35190d", "#502511", "#6f3417", "#8d4520", "#a35a33", "#b5744e", "#c5916f"],
    "green":  ["#0d211d", "#14312a", "#1d443a", "#28584c", "#3a6d60", "#538477", "#749c90"],
    "white":  ["#4b4e49", "#676a64", "#858880", "#a2a59c", "#b9bcb2", "#cccec5", "#dcddd6"],
    "kiosk":  ["#111812", "#1a251b", "#253325", "#324332", "#435541", "#5a6b56", "#75836d"],
    "radome": ["#474c4b", "#606664", "#7b817e", "#949a96", "#a9aea9", "#bbbfba", "#cbcec9"],
}
RUST = ["#180e09", "#27160e", "#382014", "#4b2c1a", "#613b23", "#7a5031"]
WEAR = {
    "rust":   RUST,
    "primer": ["#3d2119", "#522d22", "#683c2e", "#7d4f3f"],      # red lead, under early and middle paint
    "undercoat": ["#4a4c48", "#5f625d", "#767972"],               # grey, under late and oxide paint
    "dust":   ["#4a4337", "#5f5647", "#766b59", "#8b7f6b"],
    "grime":  ["#0a0908", "#12100e", "#1b1815", "#26221e"],
}
MARKS = {
    "stencil": ["#6f6d65", "#8f8d84", "#aeaba0", "#c6c3b7"],
    "ink":     ["#131416", "#1c1e20"],
    "safety":  ["#4e3a0c", "#6d510f", "#8f6c14", "#ae861f", "#c49b35"],
}
LIGHT = {
    "fire":   ["#d9560f", "#ff8a26", "#ffb845", "#ffdf8c"],
    "ember":  ["#6d1f0c", "#a53410", "#d9541c"],
    "arc":    ["#cfefff", "#ffffff"],
    "lamp":   ["#e0a24c", "#ffc873"],
    "led":    ["#dfeaf2"],
    "screen": ["#1c5a62", "#33949f", "#66c6d0"],
    "go":     ["#4cc45d"],
    "amber":  ["#f0a22c"],
    "red":    ["#e8382b"],
    "litglass": ["#1d474e", "#2f6d76", "#4c97a1", "#83c0c7"],
}

SUN = {"blue": "#8b979f", "oxide": "#9c8577", "yellow": "#b9ad92", "orange": "#ae988a", "green": "#87978f",
       "white": "#c9c6b6", "kiosk": "#8b907f", "radome": "#c2c1b4"}
TOUCH = {"blue": "#23546f", "oxide": "#6f2f1c", "yellow": "#96601a", "orange": "#97380f", "green": "#1f5f45",
         "white": "#b8b494", "kiosk": "#2f4b3f", "radome": "#8e9c9f"}
_all = {**STRUCTURE, **FAMILY, "safety": MARKS["safety"], "stencil": MARKS["stencil"]}
FADED = {m + "_f": mix(FAMILY[m], c, .22) for m, c in SUN.items()}
TOUCHED = {m + "_t": mix(FAMILY[m], c, .4) for m, c in TOUCH.items()}
RUSTED = {m + "_r": mix(r, ["#1f120c", "#2d1a11", "#3f2517", "#52331f", "#674329", "#7c5637", "#90694a", "#9d7a5c"][:len(r)], .5)
          for m, r in _all.items()}
OILED = {m + "_o": mix(r, "#0d0b09", .5) for m, r in _all.items()}
DUSTY = {m + "_d": mix(r, "#83776a", .36) for m, r in _all.items()}
SCORCHED = {m + "_h": mix(r, "#2a1d17", .55) for m, r in _all.items() if m in ("blue", "oxide", "steel", "charcoal", "firebrick", "galv")}

PALETTE = Palette({"structure": STRUCTURE, "family": FAMILY, "wear": WEAR, "marks": MARKS, "light": LIGHT,
                   "faded": FADED, "touched up": TOUCHED, "rust-stained": RUSTED, "oiled": OILED, "dusted": DUSTY, "scorched": SCORCHED})

BASE = {m: 3 for m in PALETTE.ramps}
BASE.update({m: len(r) // 2 for m, r in {**WEAR, **MARKS, **LIGHT}.items()})
BASE.update(concrete=4, stone=3, rubber=2, graphite=2, white=4, radome=4, stencil=3, safety=3, ink=0, glass=2, alu=4, stainless=4)


def kind(m):
    """The material under a stained version."""
    return m[:-2] if m[-2:-1] == "_" else m


for _m in list(BASE):
    if kind(_m) != _m:
        BASE[_m] = BASE[kind(_m)]
