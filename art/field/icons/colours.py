"""The colours of item icons. Where the palette has the material they are the palette's, a little lighter, for a slot is
grey and an icon is small; the rest is only ever held in the hand."""
from palette import METALS, PAINTS, EARTH, grad, ramp, _rgb


def _lit(h, k):
    return "#%02x%02x%02x" % tuple(min(255, round(v * k)) for v in _rgb(h))


def nine(h, k=1.25, dust=.05):
    """Nine tones about a colour."""
    return ramp(_lit(h, k), dust, .3, (.30, .44, .60, .78, 1, 1.2, 1.42, 1.66, 1.95))


C = {
    **{n: nine(PAINTS[n]) for n in ("blue", "oxide", "yellow", "orange", "green", "white", "kiosk", "cream", "drab", "ice", "railred", "damson", "uranium", "teal", "violet", "enamel", "signal", "wine", "lime", "rose")},
    **{n: nine(METALS[n]) for n in ("iron", "steel", "stainless", "alu", "copper", "blued", "foil")},
    **{n: nine(EARTH[n]) for n in ("rubber", "timber", "porcelain", "rust", "canvas", "crate", "concrete", "stone")},
    "graphite": nine("#3a3e45", 1.05),
    # what is made
    "ironplate": nine("#686d72", 1), "steelplate": nine("#a3b1bf", 1), "copperplate": nine("#b5653a", 1), "wire": nine("#c4713c", 1), "brass": nine("#b08a3e", 1), "bronze": nine("#8a6a3c", 1),
    "tungsten": nine("#5c5a66", 1), "carbide": nine("#3b3d45", 1), "holmium": nine("#a27f8e", 1), "lithium": nine("#c3cbd0", 1), "gold": nine("#c79a3a", 1), "lead": nine("#565b62", 1), "oldiron": nine("#76604f", 1.02),
    "board": nine("#2f6a3c", 1), "pertinax": nine("#8a5a2c", 1), "ceramic": nine("#8d8396", 1), "blueboard": nine("#2c4678", 1), "blackboard": nine("#3a3f45", 1.1),
    "plastic": nine("#d6d3c8", 1), "sulphur": grad("#5d4a10", "#c9ac38", "#f4e79a"), "carbon": grad("#15161a", "#43474f", "#b4bac6"), "coal": grad("#0a0a0d", "#2b2e34", "#aab0bd"), "tarcoke": grad("#1c110a", "#5c3b24", "#b58a5e"), "ember": grad("#5a1a08", "#e0651c", "#ffd98a"),
    "wood": grad("#2b1c10", "#7d5a36", "#c79f6b"), "bark": grad("#1a120c", "#4b3728", "#83684e"), "paper": grad("#6d6654", "#cfc7ae", "#f5f0df"), "ink": nine("#2a2e35", 1),
    "glass": grad("#26363c", "#7fa3ae", "#e6f6f8"), "clear": grad("#46606a", "#a9c6cd", "#f6ffff"), "screen": grad("#0c2320", "#2f8a78", "#b4f3dc"), "lamp": grad("#7a5a12", "#ffc24a", "#fff3c4"),
    "leather": grad("#1e120b", "#5f3d25", "#9f7350"), "cloth": grad("#1d1f18", "#50543e", "#8b8d6c"), "darkcloth": grad("#101214", "#30353b", "#666d74"), "skin": grad("#3a1b14", "#a5664d", "#dfa98c"),
    # liquids and what glows
    "water": grad("#0e2c44", "#2f78a6", "#a5d8ee"), "acid": grad("#3a3f07", "#a8b022", "#eef08a"), "crude": grad("#040405", "#19171a", "#77727c"), "heavy": grad("#1d0a05", "#6e2f16", "#cf8656"),
    "light": grad("#4a2c08", "#c2872a", "#ffe0a0"), "petgas": grad("#1f1830", "#6c5a94", "#cdbdf0"), "lube": grad("#0c2413", "#2e7a45", "#9fe0ae"), "steam": grad("#6f7a80", "#c7d0d4", "#ffffff"),
    "ammonia": grad("#1b2f52", "#5b83c4", "#d2e4ff"), "ammonsol": grad("#3f6472", "#9cc4cf", "#f0fdff"), "fluorine": grad("#3c4712", "#a3b84a", "#f0fbb0"), "cold": grad("#0a3350", "#2ba3d4", "#d8fbff"),
    "hot": grad("#4a0d14", "#c8323a", "#ffb0a0"), "holsol": grad("#3d1030", "#a83f86", "#f3aede"), "electrolyte": grad("#1c1450", "#5a4ad0", "#c6c4ff"), "lava": grad("#4a0c04", "#e2521a", "#ffe08a"),
    "moltiron": grad("#5a1e06", "#f07c22", "#fff1b8"), "moltcopper": grad("#5a1408", "#e8603a", "#ffd0a0"), "fuel": grad("#3a1016", "#a23d48", "#f0a2a0"), "oxidizer": grad("#0f3138", "#3b8c98", "#b4eaee"),
    "plasma": grad("#3a1a70", "#b06ae8", "#fff0ff"), "glow": grad("#0a3d1a", "#2cb85a", "#c8ffd0"), "bluelight": grad("#0b2a52", "#3f9ae6", "#e0f6ff"),
    # alive
    "banana": grad("#5a220c", "#c8642a", "#f8b060"), "fig": grad("#3a0a16", "#a82a48", "#ec8a96"), "padgreen": grad("#1b2c1c", "#5a7a56", "#a8c0a0"), "cone": grad("#24140b", "#7a5030", "#bf9566"), "petal": grad("#4a2a10", "#d08a3a", "#ffe0a0"),
    "leaf": grad("#122410", "#3f7030", "#98bd62"), "fish": grad("#26343a", "#76919a", "#dbe9ea"), "belly": grad("#7a6a62", "#cfb9a8", "#f7ece0"), "yumako": grad("#4a1610", "#c4542c", "#f6b56a"),
    "jelly": grad("#2b1040", "#8a4aa8", "#e0b0ee"), "pulp": grad("#6a2410", "#e07f3c", "#ffd59a"), "redcup": grad("#2b120c", "#8a4a34", "#cf9a82"), "egg": grad("#4d3524", "#b38f69", "#efdcb8"), "pentegg": grad("#1a2c30", "#5b8c86", "#c6e8d4"), "rot": grad("#1a150c", "#5b4a2a", "#9f8a58"),
    "vein": grad("#3a0c10", "#96323a", "#e08078"), "nutrient": grad("#3e2a08", "#b98a34", "#f2d58c"), "flux": grad("#1d3a10", "#74a834", "#e0f098"),
    # broken stone
    "ironstone": grad("#2a1610", "#7d4a38", "#d5c3ba"), "wolfram": grad("#15161c", "#3d4150", "#a9afc4"), "limestone": grad("#46423a", "#a39d8f", "#e6e1d4"), "calcite": grad("#847d70", "#cfc8bb", "#fdfbf5"),
    "metalchunk": grad("#2a1c16", "#7b5b49", "#c9a68c"), "carbchunk": grad("#17171f", "#454754", "#a6aac0"), "icechunk": grad("#345c80", "#8abbd9", "#f4fcff"), "promchunk": grad("#3a0a1c", "#b0304e", "#ff9cae"), "holmore": grad("#33202a", "#8a6170", "#dcb4bf"),
    "red": nine("#a83228", 1.05), "redwire": nine("#b8342a", 1.05), "greenwire": nine("#3a9450", 1.05), "olive": nine("#5f6842", 1.05), "hazard": nine("#c79c2c", 1), "navy": nine("#33496b", 1.1), "bone": nine("#c9c2ae", 1), "sand": nine("#a08e66", 1)}
