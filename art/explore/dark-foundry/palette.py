"""Dark Foundry palette. Ramps run dark to light. See the bible, section 3."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "iron": ["#16171a", "#222428", "#2e3136", "#454a52"],          # pit, shade, iron, edge
        "graphite": ["#1b1d21", "#2a2d33", "#3a3f47", "#5c6470"],      # gap, graphite, satin, glint
        "rubber": ["#131416", "#1c1e21", "#34383e"],
        "glass": ["#0b1014", "#152027", "#24343d"],
        "steel": ["#6e7780", "#a9b3bc", "#e3eaf0"],
        "silver": ["#6f787e", "#98a2a8", "#c2cace"],
        "concrete": ["#55534e", "#74716a", "#8d8a82", "#a6a39a"],      # stain, shade, concrete, arris
        "stone": ["#3f3b38", "#55504b", "#6b655e"],
        "firebrick": ["#6e3b2c", "#8c4e38"],
        "timber": ["#2a211c", "#3b2f27", "#52423a"],
        "porcelain": ["#a59e8e", "#d9d3c5", "#f3efe6"],
        "copper": ["#7e4222", "#b5672f", "#e2995a"],
        "soot": ["#101113"],
        "oil": ["#1a1922", "#3a3f5c"],
        "rust": ["#5e3320", "#8a4a28"],
    },
    "family": {
        "blue": ["#264b78", "#356aa6", "#5c8fc4"],                     # engineer's blue: assemblers
        "red": ["#6e2a1c", "#9c3d27", "#bc5a3c"],                      # oxide red: furnaces
        "green": ["#14614b", "#1e8c6a", "#49ae8b"],                    # process green: chemical plant
        "yellow": ["#9c7412", "#d2a21e", "#e8c24e"],                   # plant yellow: mining drill
        "white": ["#9ba6ab", "#cbd3d6", "#e9eef0"],                    # ceramic white: lab
    },
    "tier": {
        "ember": ["#b5452b", "#f2582c"],                               # paint band, lamp
        "sodium-mark": ["#c9951a", "#ffb81c"],
        "arc-mark": ["#9fb9c4", "#bdefff"],
    },
    "light": {                                                         # spill, glow, body, core (fire: + deep)
        "fire": ["#4f2012", "#8a3316", "#d2421a", "#ff8a1f", "#ffe7a3"],
        "filament": ["#3e2a16", "#6b4520", "#ffae57", "#ffe6b8"],
        "sodium": ["#45340f", "#7a5a12", "#ffb81c", "#ffeda6"],
        "arc": ["#14303a", "#245766", "#a6e9ff", "#f4fcff"],
        "weld": ["#142744", "#22437a", "#4c93ff", "#eaf3ff"],
        "reagent": ["#143a1e", "#226b33", "#5fe36a", "#e6ffd6"],
        "uv": ["#2a1a47", "#4b2f8a", "#a56bff", "#f1e4ff"],
    },
})
