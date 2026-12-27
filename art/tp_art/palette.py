"""Every colour the mod's art may use. Nothing else is allowed in a texture.

Each material is a ramp of four tones, dark to light, hue-shifted: shadows lean
to blue-violet, highlights lean warm. A texel is a (ramp, tone) pair until
export, so shading passes can step a tone without inventing a colour.
"""

RAMPS = {
    # structure
    "steel":  ("2f3646", "4d586c", "73808f", "a3b0b8"),
    "slate":  ("1f2331", "2f3646", "434d60", "5f6b7e"),
    "brass":  ("5b3a26", "94652e", "c9983f", "efcf7c"),
    "copper": ("5e2b30", "95463a", "c97350", "eea67c"),
    # first-tier masonry and timber
    "lime":   ("7a7068", "a79b86", "cabfa3", "e7dfc6"),
    "terra":  ("582c30", "864537", "ad6347", "cd8a62"),
    "wood":   ("432d2a", "694833", "8f6743", "b58c5c"),
    # moving parts, openings
    "rubber": ("15141c", "23222c", "35343f", "4c4b57"),
    "glass":  ("4d8788", "7db6ab", "addbca", "def6e6"),
    "glow":   ("a53a22", "df682b", "f8a83e", "ffe48f"),
    "cell":   ("1d2240", "2b3963", "42608c", "7a9cb9"),
    "water":  ("28486b", "3a7591", "62a5b4", "a4d5d0"),
    # tier enamels: T1 chalk, T2 teal, T3 plum, T4 ember
    "t1":     ("96938f", "c2bfb3", "e3e0d3", "f8f6ea"),
    "t2":     ("1c4b57", "28797d", "42a59d", "86d4c0"),
    "t3":     ("43244e", "6b3a72", "985a98", "c88ec0"),
    "t4":     ("74271f", "b2412a", "e26b39", "f8a868"),
    # ground and raw materials
    "earth":  ("54413d", "6b5348", "7f6555", "937966"),
    "moss":   ("47583c", "5b6f44", "70854e", "8a9c5e"),
    "sand":   ("b09a72", "c4af83", "d3c096", "e2d2ab"),
    "stone":  ("5f5f69", "777781", "8f9095", "a8a9a9"),
    "coal":   ("131219", "24232e", "3a3a49", "5d6076"),
    "leaf":   ("2f4a35", "4a7040", "749a4c", "abc56a"),
}
TIER = {1: "t1", 2: "t2", 3: "t3", 4: "t4"}


def rgba(texel):
    if texel is None:
        return (0, 0, 0, 0)
    h = RAMPS[texel[0]][texel[1]]
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


ALLOWED = {rgba((r, i)) for r in RAMPS for i in range(4)} | {(0, 0, 0, 0)}
