"""Precision Works: the declared palette. Ramps run dark to light; the working
tone is the second, which leaves one below it for the kit's contact shadow."""
from kit import Palette

PALETTE = Palette({
    "structure": {
        "graphite": ["#23262A", "#33383D", "#474D53", "#5C636A"],
        "cast": ["#1F1E1D", "#2E2C2A", "#413E3B", "#57534F"],
        "steel": ["#56606A", "#87929B", "#B7C1C8", "#E2E9ED"],
        "mgrey": ["#4A4F54", "#62686D", "#7C8388"],
        "shell": ["#A7AEB2", "#CBD1D3", "#E4E8E8"],
        "glass": ["#0F171C", "#1A2932", "#2C4451", "#7CA3B5"],
        "litglass": ["#4F7480", "#7FA9B3", "#B4D6DB"],
        "rubber": ["#17191B", "#24272A", "#34383C"],
        "concrete": ["#5A5A56", "#74746F", "#92918B", "#ABAAA3"],
        "stone": ["#5C5953", "#78746C", "#928D83"],
        "timber": ["#38281E", "#4C392A", "#624B38"],
        "porcelain": ["#B9B4A6", "#E7E3D7"],
        "copper": ["#8A4B28", "#B5683A"],
    },
    "family": {
        "blue": ["#1E3D5C", "#2C5883", "#3D74A4", "#6E9FC7"],
        "red": ["#5C221A", "#883425", "#AA4932", "#CD6C50"],
        "green": ["#16473B", "#216758", "#2E8872", "#5BB19A"],
        "yellow": ["#8D6811", "#C7961B", "#E1B72E", "#F1D566"],
        "pebble": ["#807F68", "#A6A488", "#C2C0A6"],
        "gunmetal": ["#2E363F", "#404B56", "#55626F"],
        "galv": ["#667074", "#858F93", "#A3ADB0"],
    },
    "tier": {
        "ivory": ["#8C8263", "#B3A884", "#DAD0AE"],
        "orange": ["#B24E1B", "#E06E28"],
        "ice": ["#8CE4F1", "#D6F9FC"],
    },
    "light": {
        "fire": ["#FF8A2A", "#FFC24A", "#FFE9A0"],
        "lamp": ["#E8B45A", "#FFD98A"],
        "violet": ["#9A6BFF", "#D3C1FF"],
        "status": ["#58D36A", "#F2B233", "#E5483B"],
    },
})
