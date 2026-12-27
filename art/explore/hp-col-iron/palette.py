"""Iron: black iron and gunmetal bodies; family paint only on the main panel fields.

Same materials, same ramp lengths and same base tones as hp-base2x; only the values differ."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "rubber":    ["#101215", "#16181b", "#1f2124", "#292c2f"],
        "charcoal":  ["#0d1013", "#14171a", "#1d2022", "#2b2e31", "#414448"],
        "cast":      ["#110f0f", "#171515", "#211f1e", "#2e2d2b", "#41403e"],
        "steel":     ["#26292c", "#35383b", "#474b4f", "#686b6f", "#8d8f92"],
        "galv":      ["#323538", "#404448", "#52565a", "#6b6e71"],
        "stainless": ["#45484d", "#54585c", "#6e7276", "#8e9195", "#aaacae"],
        "alu":       ["#3a3e42", "#4a4e52", "#5a5e62", "#717579"],
        "graphite":  ["#0f1014", "#141619", "#1e1f23", "#2b2d31"],
        "concrete":  ["#3c3b37", "#474642", "#504f4b", "#575652", "#5f5e59", "#676662", "#706f6a", "#7e7d78"],
        "stone":     ["#272521", "#373631", "#474540", "#595853"],
        "firebrick": ["#371f15", "#4c2a1d", "#623928", "#7a523a"],
        "timber":    ["#1c130b", "#271b12", "#352518", "#453321"],
        "porcelain": ["#201009", "#2e1811", "#432518", "#603826"],
        "copper":    ["#3c2317", "#54311f", "#6e442a", "#8e6446"],
        "glass":     ["#030e12", "#04161d", "#05232c", "#113a44", "#669ca4"],
    },
    "family": {
        "blue":      ["#1e2c3b", "#24384d", "#2f4a66", "#3c5b7a", "#537190"],
        "oxide":     ["#391e17", "#4b261d", "#643326", "#794032", "#8f5344"],
        "yellow":    ["#564423", "#6f5729", "#8e6f32", "#a28040", "#b49459"],
        "orange":    ["#512d1c", "#693922", "#864729", "#99583a", "#a86d53"],
        "green":     ["#203a32", "#284b40", "#336354", "#3f7565", "#548979"],
        "white":     ["#737168", "#8c8b81", "#a7a59b", "#b6b4aa", "#c3c1b7"],
        "kiosk":     ["#212a1f", "#2c3829", "#384834", "#44573f", "#556b50"],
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
        "ironwork":  ["#161719", "#1d1f21", "#282a2d", "#36393d", "#4b4e52"],
    },
})
