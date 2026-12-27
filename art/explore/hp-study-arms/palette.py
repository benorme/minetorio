"""Heavy Plant, greyed and darkened for the arms study. Ramps run dark to
light, seven tones for paint; BASE is the tone a flat sheet starts from.
The `code` ramps are the mod's own tier code (art/tp_art/palette.py), used for
marks a few texels across and nothing else."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "rubber":    ["#0f1011", "#151719", "#1b1d20", "#23262a", "#2d3034"],
        "charcoal":  ["#121416", "#191c1f", "#212528", "#2a2f33", "#363b40", "#454b50", "#5a6065"],
        "cast":      ["#131211", "#1b1a18", "#252321", "#302d2a", "#3d3935", "#4d4842", "#625b53"],
        "steel":     ["#2d3135", "#3e4348", "#53595e", "#6a7075", "#838a8e", "#a0a6a9", "#c0c5c6"],
        "galv":      ["#3a4042", "#4b5254", "#5e6668", "#717a7b", "#858d8e", "#9ba2a2"],
        "stainless": ["#3b4247", "#525a60", "#6d767c", "#8a9399", "#a5adb1", "#c2c8ca", "#dcdfdf"],
        "graphite":  ["#0e0f10", "#151618", "#1d1f21", "#27292c", "#34373a"],
        "concrete":  ["#3a3935", "#494843", "#57564f", "#62615a", "#6c6a63", "#76746c", "#838077"],
        "primer":    ["#3a1c14", "#522a1d", "#6a3a29"],
        "coal":      ["#0a0a0b", "#131314", "#1e1e20", "#303033"],
    },
    "family": {
        "orange":    ["#321b11", "#492716", "#64361c", "#7f4524", "#925732", "#a56f49", "#b68a67"],
    },
    "code": {
        "chalk":     ["#9b9788", "#c9c5b4"],
        "teal":      ["#36797a", "#5fa3a0"],
        "plum":      ["#7a4b7e", "#a57aa9"],
        "ember4":    ["#b84a25", "#d97a48"],
    },
    "marks": {
        "ink":       ["#101112"],
        "safety":    ["#5c480f", "#8a6a14", "#b48a1e"],
    },
    "light": {
        "fire":      ["#8a2c0c", "#e2611a", "#ffb04a"],
        "go":        ["#57d06a"],
        "led":       ["#dfe9ee"],
    },
})

BASE = {"rubber": 2, "charcoal": 3, "cast": 3, "steel": 3, "galv": 3, "stainless": 4, "graphite": 2, "concrete": 4,
        "primer": 1, "coal": 1, "orange": 3, "chalk": 1, "teal": 1, "plum": 1, "ember4": 1, "ink": 0, "safety": 2, "fire": 1, "go": 0, "led": 0}
