"""Two-tone: one works grey-green for the fleet; family paint on the band and the roof.

Same materials, same ramp lengths and same base tones as hp-base2x; only the values differ."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "rubber":    ["#101215", "#16181b", "#1f2124", "#292c2f"],
        "charcoal":  ["#121518", "#1a1d20", "#24272a", "#323639", "#494c50"],
        "cast":      ["#151313", "#1d1b1b", "#282625", "#363433", "#494846"],
        "steel":     ["#35383c", "#484b4f", "#606468", "#81868a", "#a7abae"],
        "galv":      ["#41474a", "#53595d", "#697073", "#83898c"],
        "stainless": ["#474d51", "#575d62", "#73787d", "#93989b", "#b0b2b4"],
        "alu":       ["#4b5053", "#5f6467", "#73787b", "#8a9093"],
        "graphite":  ["#0f1014", "#141619", "#1e1f23", "#2b2d31"],
        "concrete":  ["#42413d", "#4e4d48", "#585752", "#5f5e59", "#676662", "#706f6a", "#797873", "#878681"],
        "stone":     ["#2c2a26", "#3e3d38", "#4f4d48", "#62605b"],
        "firebrick": ["#3d241a", "#533124", "#6b4130", "#835a42"],
        "timber":    ["#211810", "#2d2117", "#3c2d1f", "#4d3b29"],
        "porcelain": ["#25140d", "#341e16", "#4c2c1f", "#69402e"],
        "copper":    ["#42281c", "#5b3726", "#774c32", "#976d4f"],
        "glass":     ["#061317", "#081b22", "#0d2b33", "#1a424c", "#6fa5ad"],
    },
    "family": {
        "blue":      ["#1e2934", "#243444", "#2f445a", "#3d556d", "#546b83"],
        "oxide":     ["#321c16", "#42241c", "#593026", "#6d3e32", "#835144"],
        "yellow":    ["#534325", "#6a552c", "#896d37", "#9c7e45", "#af925d"],
        "orange":    ["#4f2e1f", "#673a26", "#83492f", "#955a3f", "#a56f57"],
        "green":     ["#1e2f2a", "#273d36", "#335248", "#416358", "#55776c"],
        "white":     ["#737168", "#8c8b81", "#a7a59b", "#b6b4aa", "#c3c1b7"],
        "kiosk":     ["#1e241c", "#283026", "#333e30", "#3f4d3c", "#51614d"],
        "radome":    ["#565b58", "#6a6f6c", "#7f8581", "#8f9592", "#a0a5a2"],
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
    "scheme": {
        "works":     ["#333732", "#3c423b", "#4b5249", "#586157", "#6c756a"],
    },
})
