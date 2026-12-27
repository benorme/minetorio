"""Heavy Plant's paints for its newest machines, at 32 px to the tile. Seven
close tones per main material, dark to light; BASE is the tone a plain sheet
starts from, leaving three steps down for shade and two up for light."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "charcoal":  ["#0f1113", "#15181a", "#1c2023", "#24292d", "#2d3338", "#3a4147", "#4c545b"],
        "graphite":  ["#0b0c0e", "#101214", "#16181b", "#1d2023", "#26292d", "#32363b"],
        "stainless": ["#3b444b", "#4d575f", "#616c74", "#77828a", "#8d989f", "#a4aeb4", "#c0c8cc"],
        "galv":      ["#3c4347", "#4b5357", "#5c656a", "#6e777c", "#80898d", "#929a9d"],
        "steel":     ["#2b3035", "#3a4046", "#4c535a", "#616970", "#788088", "#959da4"],
        "concrete":  ["#45453f", "#53534d", "#605f59", "#6c6b65", "#777670", "#82817b", "#8e8d86"],
        "ceramic":   ["#565b5c", "#6d7373", "#858b8a", "#9da2a0", "#b3b7b4", "#c6c9c5"],
        "copper":    ["#3f2416", "#5a3420", "#76472d", "#925c3c", "#ab7450"],
        "rubber":    ["#0d0e10", "#131517", "#1a1c1f", "#222528"],
        "pane":      ["#86aebb", "#d9ecf2"],
        "glass":     ["#0a1316", "#0f1b20", "#15262c", "#1e343c", "#2b4650", "#86a5ab"],
    },
    "family": {
        "white":  ["#5d666a", "#798287", "#969ea2", "#b0b7ba", "#c8cdce", "#d8dcdc", "#e7e9e8"],
        "blue":   ["#0f1b2b", "#15263b", "#1b314b", "#233e5d", "#2d4c6f", "#3b5d82", "#527399"],
        "radome": ["#4a5150", "#5d6564", "#727a78", "#878f8c", "#9aa19e", "#adb3af", "#c2c7c3"],
    },
    "marks": {
        "stencil": ["#a3a29a", "#d2d1c9"],
        "ink":     ["#17191b", "#2b2f32"],
        "safety":  ["#6b5312", "#8f7018", "#b98f22"],
        "orange":  ["#5f2f17", "#7f4120", "#9c532b", "#b26a42"],
        "obswhite": ["#8b8c86", "#a9aaa3", "#c4c5be", "#d6d7d0"],
    },
    "light": {
        "led":    ["#a9cfe0", "#d3eaf2", "#f3fbff"],
        "room":   ["#33464f", "#4a626c", "#6a858f", "#8eabb3", "#b6ced3", "#d6e6e8"],
        "beam":   ["#3f7fa6", "#6fb6d8", "#b9e6f8"],
        "screen": ["#1d4a5c", "#3c93ab", "#8fd6e2"],
        "litho":  ["#a8742a", "#d9a648", "#f2cd7e"],
        "go":     ["#4fd06a"],
        "amber":  ["#f0a634"],
        "red":    ["#e8402e"],
    },
})

BASE = {"charcoal": 3, "graphite": 3, "stainless": 4, "galv": 3, "steel": 3, "concrete": 4, "ceramic": 4, "copper": 2, "rubber": 2,
        "glass": 2, "pane": 0, "white": 4, "blue": 4, "radome": 4, "stencil": 1, "ink": 0, "safety": 2, "orange": 2, "obswhite": 2,
        "led": 1, "room": 3, "beam": 1, "screen": 1, "litho": 1, "go": 0, "amber": 0, "red": 0}
