"""Belt study palette. Ramps run dark to light, seven close tones for the
materials that cover area. The four tier ramps are the mod's own tier code
(chalk, teal, plum, ember), three tones each."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "rubber":  ["#0c0d0e", "#121416", "#181a1c", "#1e2123", "#25282b", "#2d3033", "#383b3e"],
        "black":   ["#121314", "#1a1b1c", "#232425", "#2d2e2e", "#393a39", "#484846", "#5b5a56"],
        "charc":   ["#14171a", "#1c2023", "#252a2d", "#2f3538", "#3a4145", "#475055", "#586268"],
        "galv":    ["#2f3537", "#3c4346", "#495154", "#565f62", "#646d70", "#747d80", "#878f91"],
        "bright":  ["#3f4446", "#565c5e", "#6e7476", "#888d8e", "#a3a7a7"],
        "timber":  ["#15110d", "#1f1813", "#2a211a", "#362b21", "#43362a", "#524334"],
        "concrete": ["#3b3a36", "#494843", "#565550", "#62615b", "#6d6c66", "#797770", "#86847c"],
        "rust":    ["#2b1b14", "#3d261b", "#523324", "#69432e"],
        "dust":    ["#38342d", "#474239", "#575146", "#686155"],
        "shadow":  ["#070808", "#0b0c0d", "#101112"],
    },
    "tier": {
        "t1": ["#79766a", "#9b9788", "#b3af9f"],
        "t2": ["#24585a", "#36797a", "#559693"],
        "t3": ["#58345e", "#7a4b7e", "#966b99"],
        "t4": ["#8a2f1c", "#b84a25", "#cf6f40"],
    },
    "signal": {
        "safety": ["#5d4712", "#8a6a1c", "#b08a2e"],
        "ink":    ["#141516"],
    },
})
