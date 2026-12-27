"""Palette: Heavy Plant's families, slightly dulled, in finer ramps. Every ramp
runs dark to light; BASE names the tone a flat surface starts from. The step
between neighbours is small on purpose, so shading reads as light on one
surface and not as a pattern."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "rubber":    ["#0d0e10", "#131517", "#191b1e", "#212427", "#2b2e32"],
        "charcoal":  ["#0f1113", "#171a1c", "#202427", "#2a2f33", "#363c41", "#464d53", "#5b6369"],
        "cast":      ["#121110", "#1b1918", "#252322", "#312e2c", "#3e3a37", "#4e4945", "#625c56"],
        "steel":     ["#262b2f", "#394046", "#4f575d", "#677076", "#818a90", "#9da5aa", "#bcc2c6"],
        "galv":      ["#373f42", "#4a5357", "#5f696d", "#747e82", "#899396", "#9ea7a9", "#b3babb"],
        "stainless": ["#333c42", "#48525a", "#616c74", "#7c878f", "#98a3aa", "#b4bdc2", "#d0d6d9"],
        "alu":       ["#444b4e", "#596164", "#6e7679", "#838b8d", "#979fa0", "#abb2b2", "#bfc4c3"],
        "graphite":  ["#0e0f10", "#151618", "#1d1f21", "#27292c", "#33363a", "#43474b"],
        "concrete":  ["#383733", "#46443f", "#53514b", "#5f5d57", "#6b6962", "#77756d", "#838179", "#908e86"],
        "stone":     ["#252422", "#33312e", "#413f3a", "#4f4c47", "#5d5a53", "#6c6860", "#7c776e"],
        "firebrick": ["#2c1710", "#432419", "#5a3223", "#704130", "#855240", "#996653"],
        "timber":    ["#1a130e", "#261c14", "#33271c", "#413226", "#504031", "#61503f"],
        "porcelain": ["#24130c", "#371d14", "#4b291c", "#603726", "#784a36"],
        "copper":    ["#3f2317", "#5c3320", "#7b472d", "#97603f", "#b07d5b"],
        "glass":     ["#070d10", "#0b161a", "#112127", "#1a3038", "#28464f", "#5c8088", "#9dbcc0"],
        "rust":      ["#24140d", "#361d12", "#4b2a19", "#613924", "#784c32"],
        "grime":     ["#100f0d", "#1a1815", "#26231e"],
    },
    "family": {
        "blue":   ["#0e1722", "#152331", "#1d3145", "#27425b", "#345370", "#476783", "#617e97"],
        "oxide":  ["#200e0a", "#321610", "#461f17", "#5c2b1f", "#723b2c", "#87503f", "#9d6b59"],
        "yellow": ["#3b2e0f", "#554213", "#715919", "#8e7124", "#a58737", "#b89c51", "#c8b071"],
        "orange": ["#30180d", "#482413", "#633219", "#7c4025", "#935436", "#a66b4c", "#b88568"],
        "green":  ["#0b1c18", "#122b25", "#1a3c33", "#244f43", "#336355", "#48796a", "#648f81"],
        "white":  ["#565a57", "#737772", "#8f938d", "#a9aca5", "#bfc1ba", "#d0d1cb", "#dfdfda"],
        "kiosk":  ["#131b14", "#1d291e", "#28382a", "#354737", "#445746", "#576a58", "#6f806e"],
        "radome": ["#4b5251", "#636b69", "#7b8380", "#929a96", "#a7aeaa", "#bac0bb", "#cccfcb"],
    },
    "tier": {
        "stencil": ["#8f8d85", "#b0aea5", "#cfcdc3"],
        "ink":     ["#141618"],
        "safety":  ["#543f0b", "#79590f", "#9f7717", "#c09426"],
        "valve":   ["#4c1410", "#74201a", "#963128"],
    },
    "light": {
        "fire":   ["#ff7a1a", "#ffb63d", "#ffe08a"],
        "arc":    ["#cfefff", "#ffffff"],
        "lamp":   ["#ffc56b"],
        "led":    ["#eaf4ff"],
        "screen": ["#2f8f9e", "#7fe0ee"],
        "go":     ["#57e06a"],
        "amber":  ["#ffb52e"],
        "red":    ["#ff3a2e"],
        "ember":  ["#7a240d", "#a8320f", "#e2571a"],
        "litglass": ["#1f4b54", "#357a86", "#64b0b8", "#a8dce0"],
        "room":   ["#4a5a5c", "#71878a", "#a3babb", "#d5e4e2"],
    },
})

BASE = {"rubber": 1, "charcoal": 3, "cast": 3, "steel": 3, "galv": 3, "stainless": 4, "alu": 4, "graphite": 2,
        "concrete": 4, "stone": 3, "firebrick": 3, "timber": 3, "porcelain": 2, "copper": 2, "glass": 2, "rust": 2, "grime": 1,
        "blue": 3, "oxide": 3, "yellow": 3, "orange": 3, "green": 3, "white": 4, "kiosk": 3, "radome": 4,
        "stencil": 1, "ink": 0, "safety": 2, "valve": 1,
        "ember": 1, "litglass": 1, "red": 0, "fire": 1, "lamp": 0, "led": 0, "screen": 0, "go": 0, "amber": 0, "arc": 0, "room": 1}
