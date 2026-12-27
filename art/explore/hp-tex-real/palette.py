"""Heavy Plant's hues as real paint and metal. Seven tones to a material, each
ramp given as dark, plain and light: the dark end is the paint in shadow, the
light end is the same paint under dust, so it greys as it rises. Tone 3 is the
plain sheet."""
from kit import Palette


def ramp(dark, base, light):
    a, b, c = ([int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in (dark, base, light))
    out = []
    for k, t in enumerate((0, .4, .73, 0, .26, .6, 1)):            # small steps near the plain tone, large ones far from it
        p, q = (a, b) if k < 3 else (b, c)
        out.append("#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(p, q)))
    return out


PALETTE = Palette({
    "structure": {
        "rubber":    ramp("#0c0d0e", "#1d1f21", "#57554f"),
        "charcoal":  ramp("#111214", "#2b2d30", "#64635e"),
        "cast":      ramp("#141312", "#302d2b", "#686157"),
        "steel":     ramp("#23272b", "#686f77", "#c9ced2"),
        "galv":      ramp("#363e42", "#788287", "#b7bec0"),
        "stainless": ramp("#39424a", "#8a949d", "#e2e7ea"),
        "alu":       ramp("#40474b", "#868e92", "#c4c9ca"),
        "graphite":  ramp("#0c0d0e", "#242528", "#5e5f60"),
        "concrete":  ramp("#3b3935", "#74716a", "#a7a49a"),
        "stone":     ramp("#211f1c", "#58544d", "#8c867a"),
        "firebrick": ramp("#29130d", "#784430", "#ae866c"),
        "timber":    ramp("#16100b", "#403022", "#83725f"),
        "porcelain": ramp("#1e0f09", "#5c3323", "#a47860"),
        "copper":    ramp("#34190d", "#92552e", "#cf9a70"),
        "glass":     ramp("#070e11", "#17303a", "#8bafb5"),
        "primer":    ramp("#3a2f2a", "#6b5a4e", "#968a7e"),
        "rust":      ramp("#26120a", "#5e321b", "#8f5c3a"),
    },
    "family": {
        "blue":   ramp("#0f1a28", "#294664", "#687f95"),
        "oxide":  ramp("#240f0a", "#683123", "#96695a"),
        "yellow": ramp("#38290c", "#98741f", "#bda366"),
        "orange": ramp("#39190a", "#98491d", "#b87f59"),
        "green":  ramp("#0c211d", "#2b574b", "#6d9183"),
        "white":  ramp("#5d625c", "#b9bcb3", "#eceee8"),
        "kiosk":  ramp("#111811", "#364636", "#748570"),
        "radome": ramp("#4f5755", "#a1a8a5", "#dee2df"),
    },
    "tier": {
        "stencil": ["#8d8c84", "#b4b2a9", "#d6d4ca"],
        "ink":     ["#17191b"],
        "safety":  ramp("#3f2f08", "#b08a1c", "#cdb56d"),
    },
    "light": {
        "fire":   ["#e8590f", "#ff7a1a", "#ffb63d", "#ffe08a"],
        "arc":    ["#cfefff", "#ffffff"],
        "lamp":   ["#ffc56b"],
        "led":    ["#eaf4ff"],
        "screen": ["#1f6470", "#3fb8c8", "#7fe0ee"],
        "go":     ["#57e06a"],
        "amber":  ["#ffb52e"],
        "red":    ["#ff3a2e"],
        "ember":  ["#7d240c", "#a8320f", "#e2571a"],
        "litglass": ["#24555e", "#2d6973", "#4b98a3", "#8fcfd6"],
    },
})
