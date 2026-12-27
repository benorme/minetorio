"""Block Native palette. Ramps run dark to light: edge, shade, base, light.
Tone indices are E, S, B, L in painters.py; copper has a fifth, H."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "stone":    ["#45484C", "#5C6065", "#74787D", "#8C9095"],     # plinth stone: early pads, stone furnace
        "concrete": ["#6F6D67", "#8B8982", "#A19F97", "#B6B4AB"],     # wall, later pads
        "timber":   ["#2C231B", "#43352A", "#594735", "#6E5942"],     # creosote: early rails, pole
        "wiron":    ["#1F2124", "#303337", "#42464B", "#575C62"],     # wrought iron: early frames
        "iron":     ["#3A3F45", "#535960", "#6C737B", "#8A929A"],     # plate iron: middle bodies
        "steel":    ["#6C737A", "#959DA4", "#B8BFC5", "#DADFE3"],     # bright steel: arms, chest, chutes
        "alloy":    ["#14151A", "#20222A", "#2C2F39", "#434753"],     # dark alloy: late frames
        "ceramic":  ["#A6A9AA", "#CBCFD0", "#E4E7E6", "#F6F8F6"],     # insulators, late cladding, lab
        "carbon":   ["#17181A", "#232427", "#303236", "#3E4045"],     # belt deck, electrodes, louvres
        "glass":    ["#0F151B", "#1A2630", "#2B3F4E", "#4D6C80"],     # opaque dark glass
    },
    "family": {
        "brick":     ["#40241D", "#613428", "#804435", "#9A5846"],    # kiln brick: furnaces
        "copper":    ["#6B3320", "#97492B", "#BE683A", "#DB8A56", "#F0B48C"],
        "verdigris": ["#214E45", "#327062", "#479280", "#6BB39F"],    # chemical vessels
        "blue":      ["#1B2E44", "#274260", "#36587E", "#4B7199"],    # works blue enamel: assemblers
        "yellow":    ["#624714", "#97711D", "#C19328", "#DBB146"],    # plant yellow enamel: drills
    },
    "tier": {
        "red":  ["#6E1917", "#A82623", "#CC332D"],                    # signal red
        "mark": ["#8C9095"],                                          # belt chevrons
    },
    "light": {
        "fire":  ["#B5441A", "#F08A2C", "#FFD27A"],
        "pilot": ["#CC332D", "#FF5A47"],
        "ice":   ["#2A9FB8", "#6FE6F2", "#E8FDFF"],
        "lit":   ["#9FDDE8", "#D5F6FA"],                              # lit glass
    },
})
