"""hp-tex-dark palette: black iron, oil and soot under deep, dirty works paint.

Every working material is a ramp of seven tones, dark to light, made from one
base colour: shadows lose colour and go toward soot, lights go toward dust.
The base is always tone 3 (B). Signals and light sources are listed by hand."""
from kit import Palette

B = 3                                           # the tone a flat sheet starts from
STEPS = (.47, .64, .82, 1, 1.17, 1.38, 1.68)
SOOT, DUST = (17, 16, 16), (150, 142, 124)


def ramp(hex_, dust=.10, steps=STEPS):
    c = [int(hex_[i:i + 2], 16) for i in (1, 3, 5)]
    out = []
    for i, k in enumerate(steps):
        far = abs(i - B) / 3
        to, w = (SOOT, .30 * far) if i < B else (DUST, dust * far)
        out.append("#%02x%02x%02x" % tuple(max(0, min(255, round(v * k * (1 - w) + t * w))) for v, t in zip(c, to)))
    return out


STRUCTURE = {
    "iron":     "#2c2a29",                      # oiled cast iron, near black, warm
    "black":    "#272b2f",                      # black-painted plate, cool
    "steel":    "#5c6063",                      # bare working steel, oiled
    "gun":      "#4b5257",                      # late machines: blued, ground steel
    "zinc":     "#5e6561",                      # weathered galvanising
    "lead":     "#6a6f6b",                      # lagging and tank plate, dull grey
    "graphite": "#1d1e21",
    "rubber":   "#1b1c1e",
    "concrete": "#77736a",
    "stone":    "#46423d",
    "brick":    "#6b3d2a",
    "timber":   "#392a1e",
    "porcelain": "#4d2a1c",
    "copper":   "#6b482c",
    "glass":    "#16272b",
}
FAMILY = {
    "blue":   "#23415b",
    "oxide":  "#5f281b",
    "yellow": "#82601c",
    "orange": "#803917",
    "green":  "#205043",
    "white":  "#a9aba2",
    "kiosk":  "#333f2b",
    "radome": "#7a8482",
}
DIRT = {
    "rust":   ["#211512", "#331f18", "#472a1d", "#5e3823", "#7a4b2d"],
    "primer": ["#3d2620", "#53342a", "#694337"],          # red lead, under everything but the furnaces
    "greyprimer": ["#45433f", "#595650", "#6c6961"],
    "soot":   ["#0c0c0c", "#121111", "#191817", "#22201e"],
    "oil":    ["#0a0a0b", "#111214", "#1b1d20", "#3b4046"],
}
PALETTE = Palette({
    "structure": {k: ramp(v, .22 if k in ("iron", "black", "rubber") else .10) for k, v in STRUCTURE.items()},
    "family": {k: ramp(v, .20) for k, v in FAMILY.items()},
    "dirt": DIRT,
    "tier": {
        "stencil": ["#6f6c62", "#99958a", "#c0bcae"],
        "ink":     ["#121314"],
        "safety":  ["#5f470d", "#86640f", "#b38a18"],
    },
    "light": {
        "fire":   ["#ff6a12", "#ffa62e", "#ffdc7a"],
        "arc":    ["#cfefff", "#ffffff"],
        "lamp":   ["#ffb347", "#ffd68c"],
        "led":    ["#dcecff"],
        "screen": ["#38a9b8", "#7fe0ee"],
        "go":     ["#49b95a"],
        "amber":  ["#ffa81f"],
        "red":    ["#d9382b"],
        "ember":  ["#6e1c08", "#a8320f", "#e2571a"],
        "litglass": ["#23565f", "#3f8f9a", "#8fd0d8"],
    },
})
