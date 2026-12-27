"""Heavy Plant palette. Every ramp runs dark to light; BASE names the tone a
flat surface of that material starts from, so shading has room both ways."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "rubber":    ["#101214", "#17191c", "#202327", "#2b2f34"],
        "charcoal":  ["#15181b", "#1e2226", "#2a2f34", "#3a4046", "#535a62"],
        "cast":      ["#171616", "#211f1f", "#2f2d2c", "#403d3a", "#57534d"],
        "steel":     ["#3a4047", "#525961", "#717982", "#98a0a9", "#c4cbd1"],
        "galv":      ["#4a5358", "#626c72", "#7f8a90", "#9da7ac"],
        "stainless": ["#44505a", "#5d6974", "#8995a0", "#b7c1c9", "#e0e6ea"],
        "alu":       ["#596165", "#747c80", "#8f979b", "#abb2b5"],
        "graphite":  ["#121316", "#191a1d", "#25262a", "#34363b"],
        "concrete":  ["#4b4a46", "#5a5954", "#676661", "#716f6a", "#7b7a74", "#85847d", "#908e87", "#a09e96"],
        "stone":     ["#33322f", "#4b4a46", "#62605b", "#79766e"],
        "firebrick": ["#482619", "#653624", "#844b33", "#a06846"],
        "timber":    ["#221911", "#30241a", "#423224", "#554230"],
        "porcelain": ["#2c170e", "#41241a", "#603726", "#824d36"],
        "copper":    ["#5a311c", "#7f4628", "#aa6438", "#cf8b59"],
        "glass":     ["#09161a", "#0e2128", "#18353e", "#28505a", "#8ac1c9"],
    },
    "family": {
        "blue":   ["#142639", "#1c3450", "#2a4a70", "#3a5f8a", "#577ca6"],
        "oxide":  ["#391810", "#502318", "#713425", "#8c4631", "#a85f46"],
        "yellow": ["#584311", "#7a5d18", "#a58024", "#bb9838", "#d0b35c"],
        "orange": ["#5a2810", "#7d3817", "#a64d1e", "#bd6430", "#cf8250"],
        "green":  ["#12332b", "#1b483e", "#2a6657", "#3b7d6b", "#579784"],
        "white":  ["#757a75", "#9b9f98", "#c2c5bd", "#d6d8d1", "#e8e9e4"],
        "kiosk":  ["#19241a", "#263527", "#364835", "#465b43", "#5d7458"],
        "radome": ["#666e6c", "#868e8c", "#a9b0ad", "#bfc5c2", "#d6dad8"],
    },
    "tier": {
        "stencil": ["#b4b2a9", "#e2e0d6"],
        "ink":     ["#17191b"],
        "safety":  ["#73570c", "#9c7711", "#d6a81c"],
    },
    "light": {
        "fire":   ["#ff7a1a", "#ffb63d", "#ffe08a"],
        "arc":    ["#cfefff", "#ffffff"],
        "lamp":   ["#ffc56b"],
        "led":    ["#eaf4ff"],
        "screen": ["#3fb8c8", "#7fe0ee"],
        "go":     ["#57e06a"],
        "amber":  ["#ffb52e"],
        "red":    ["#ff3a2e"],
        "ember":  ["#a8320f", "#e2571a"],
        "litglass": ["#2d6973", "#58aab5", "#9fd8de"],
    },
})

BASE = {"ember": 0, "litglass": 1, "red": 0, "fire": 1, "lamp": 0, "led": 0, "screen": 1, "go": 0, "amber": 0, "arc": 0,
        "rubber": 1, "charcoal": 2, "cast": 2, "steel": 2, "galv": 2, "stainless": 2, "alu": 2, "graphite": 2,
        "concrete": 4, "stone": 2, "firebrick": 2, "timber": 2, "porcelain": 2, "copper": 2, "glass": 2,
        "blue": 2, "oxide": 2, "yellow": 2, "orange": 2, "green": 2, "white": 2, "kiosk": 2, "radome": 2,
        "stencil": 1, "ink": 0, "safety": 2}
