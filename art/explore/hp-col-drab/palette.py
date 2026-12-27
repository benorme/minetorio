"""Drab: a diesel-era utility palette: slate blue, oxide red, ochre, red lead, olive, bone, black iron.

Same materials, same ramp lengths and same base tones as hp-base2x; only the values differ."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "rubber":    ["#101215", "#16181b", "#1f2124", "#292c2f"],
        "charcoal":  ["#111316", "#181b1e", "#212427", "#303336", "#474a4d"],
        "cast":      ["#141212", "#1b1919", "#252423", "#333230", "#464543"],
        "steel":     ["#33363a", "#45494d", "#5d6165", "#7f8387", "#a4a8ab"],
        "galv":      ["#3f4548", "#51575b", "#666d71", "#808689"],
        "stainless": ["#454b4f", "#555a5f", "#70757a", "#909598", "#adafb1"],
        "alu":       ["#494e51", "#5d6265", "#707578", "#878d8f"],
        "graphite":  ["#0f1014", "#141619", "#1e1f23", "#2b2d31"],
        "concrete":  ["#403f3b", "#4c4a46", "#555450", "#5c5b57", "#64635f", "#6d6c67", "#767570", "#84837e"],
        "stone":     ["#2a2924", "#3c3a36", "#4c4a45", "#5f5d58"],
        "firebrick": ["#3b2219", "#512e22", "#683e2d", "#80573f"],
        "timber":    ["#1f170f", "#2b1f15", "#3a2a1c", "#4b3826"],
        "porcelain": ["#23130c", "#321c14", "#492a1d", "#663d2b"],
        "copper":    ["#40271a", "#583523", "#744930", "#946a4c"],
        "glass":     ["#051115", "#071920", "#0a2831", "#174049", "#6ca2aa"],
    },
    "family": {
        "blue":      ["#283139", "#313d49", "#3f4f5f", "#4d6072", "#647688"],
        "oxide":     ["#341b16", "#44231c", "#5c2e26", "#703c32", "#864f44"],
        "yellow":    ["#564426", "#6f562e", "#8f6e39", "#a38047", "#b5935f"],
        "orange":    ["#5a3020", "#753c26", "#954c2e", "#a85c3e", "#b77358"],
        "green":     ["#2f301e", "#3d3e26", "#505332", "#61643f", "#757853"],
        "white":     ["#7f7761", "#9a927b", "#b6ad96", "#c5bda5", "#d3cab2"],
        "kiosk":     ["#241d17", "#31271f", "#3f3328", "#4f4032", "#645243"],
        "radome":    ["#475252", "#596464", "#6b7778", "#7b8787", "#8b9798"],
    },
    "tier": {
        "stencil":   ["#a09e95", "#c0beb4"],
        "ink":       ["#17191b"],
        "safety":    ["#554216", "#745b20", "#a18231"],
    },
    "light": {
        "fire":      ["#ee7218", "#eeaa38", "#f0d382"],
        "arc":       ["#cfefff", "#ffffff"],
        "lamp":      ["#e8ba76"],
        "led":       ["#eaf4ff"],
        "screen":    ["#52a2ad", "#82c6d0"],
        "go":        ["#65b46c"],
        "amber":     ["#d99f3e"],
        "red":       ["#bd3a2e"],
        "ember":     ["#a8320f", "#e2571a"],
        "litglass":  ["#33595f", "#5c9198", "#98bec2"],
    },
})
