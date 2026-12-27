"""Brutalist Works palette. Ramps run dark to light. See the bible, section 3."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "board":    ["#45423c", "#57534b", "#676258", "#7a756b"],   # board-marked concrete, early
        "precast":  ["#636562", "#7b7d79", "#8f918c", "#a6a8a2"],   # smooth precast, middle
        "white":    ["#a7a69f", "#c9c7be", "#e0ded5", "#f2f0e8"],   # white precast, late
        "void":     ["#141517", "#2a2b2c"],                         # reveal black, shadow gap
        "steel":    ["#2b2e31", "#3b3f43", "#50555a", "#6c7278"],   # raw steel
        "galv":     ["#6f7679", "#929a9c", "#b7bebf", "#d8dcdb"],   # galvanised, aluminium paint
        "gunmetal": ["#2c3238", "#3e464e", "#566068"],
        "rubber":   ["#17181a", "#222427", "#34373a", "#45484b"],
        "glass":    ["#0f1a22", "#1c3140", "#4f7f96"],
        "rust":     ["#5a3220", "#7a4528"],
        "soot":     ["#2a2623"],
        "bitumen":  ["#1e1f21"],
        "porcelain": ["#b9b29f", "#e6e0cf"],
        "copper":   ["#7d4524", "#b56a36"],
    },
    "family": {
        "blue":      ["#1f3c78", "#2f58a6", "#4a78c4"],             # Works Blue, assemblers
        "red":       ["#6e1d1a", "#9e2d22", "#c2452f"],             # Kiln Red, furnaces
        "yellow":    ["#a37512", "#d9a520", "#f0c63a"],             # Quarry Yellow, drills
        "green":     ["#1d5f2c", "#2f8a3e", "#4fae56"],             # Process Green, chemical plant
        "verdigris": ["#256b61", "#3b9484", "#62b5a6"],             # power
        "orange":    ["#a04312", "#dc5f1a", "#f08436"],             # Jib Orange, inserter arms
    },
    "tier": {
        "marking": ["#bdb9ad", "#e8e4d6"],                          # Marking White paint
    },
    "light": {
        "sodium": ["#ffc861", "#fff1c2"],
        "fire":   ["#b3320e", "#ff7a1f", "#ffd27a"],
        "cyan":   ["#35c3e0", "#b8f6ff"],
        "violet": ["#a24dff", "#e3c2ff"],
        "fault":  ["#ff3b2b", "#ff8a7a"],
    },
})
