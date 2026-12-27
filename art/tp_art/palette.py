"""Every colour the mod's art may use. Nothing else is allowed in a texture.

Each material is a ramp of four tones, dark to light. The range is dark and
the saturation low: this is plant that has been run hard and rained on. Only
`glow` is bright. A texel is a (ramp, tone) pair until export, so shading and
weathering can step a tone without inventing a colour.
"""

# The tier code. This is the only place a tier hue is written down.
TIERS = {
    1: ("55534b", "79766a", "9b9788", "b3af9f"),     # chalk
    2: ("17383b", "24585a", "36797a", "559693"),     # teal
    3: ("38203d", "58345e", "7a4b7e", "966b99"),     # plum
    4: ("561d15", "8a2f1c", "b84a25", "cf6f40"),     # ember
}

RAMPS = {
    # structure
    "iron":   ("232528", "37393b", "4f514f", "696a64"),     # cast iron and plate
    "gun":    ("151719", "212427", "303436", "44494a"),     # oiled gunmetal
    "worn":   ("35332e", "4e4b44", "69655a", "837e70"),     # bare, handled steel
    "rust":   ("38201a", "5a3020", "7c4529", "985d39"),     # live rust
    "scale":  ("251917", "38231d", "4c2f26", "61402f"),     # old rust
    # chipped industrial paint
    "olive":  ("2a2e20", "40462e", "575d3d", "6d724e"),
    "ochre":  ("46381d", "665128", "876c35", "a0854a"),
    "sage":   ("2b3532", "414e48", "59675e", "717f73"),
    # masonry, timber, openings
    "conc":   ("3b3a37", "53514c", "6c6961", "837f75"),
    "brick":  ("261a18", "3f2620", "573329", "6e4436"),
    "wood":   ("231c19", "362a23", "4b3b30", "615041"),
    "rubber": ("0e0f11", "191a1d", "26272a", "37383a"),
    "glass":  ("222b2a", "35423f", "4d5d56", "6c7b70"),
    "cell":   ("10131a", "1a202b", "27303f", "3f4a5e"),
    "water":  ("17252b", "24383e", "394f53", "566d6d"),
    "glow":   ("7b2a12", "c44f19", "ef8b2a", "ffd06c"),     # fire, melt, lamps
    # dirt
    "oil":    ("0c0c0d", "151414", "1f1d1b", "2b2825"),
    "dust":   ("4b453b", "5e574a", "71695a", "837a69"),
    # ground and raw materials
    "earth":  ("352c26", "463b32", "574a3e", "675949"),
    "scrub":  ("37351f", "4b472b", "5f5937", "746c46"),
    "sand":   ("5a503f", "71654f", "86795f", "998b6f"),
    "stone":  ("393938", "4e4d4a", "63615c", "78756d"),
    "coal":   ("0b0b0d", "17171a", "272729", "3e3e42"),
    "basalt": ("16151a", "252328", "373439", "4e4a4e"),
    # foliage and wild things
    "leaf":   ("24291b", "363c26", "4b5032", "626443"),
    "pine":   ("1b2320", "2a3530", "3c483e", "515c4d"),
    "russet": ("38211a", "553126", "704534", "885c45"),
    "straw":  ("3f3423", "5a4b31", "756340", "8d7a54"),
    "ash":    ("312f2f", "474443", "5f5b58", "77726c"),
    "chitin": ("1a1a1e", "2a292e", "3d3b41", "535056"),
    "bone":   ("463e34", "645a4b", "837765", "9d917c"),
    # chemistry
    "acid":   ("373b17", "565b1f", "7b812b", "a2a743"),
    "raw":    ("332024", "4d2e33", "694147", "83595d"),
    "frost":  ("434d51", "5b666a", "758082", "909997"),
}
RAMPS.update({"t%d" % t: r for t, r in TIERS.items()})
TIER = {t: "t%d" % t for t in TIERS}

METAL = {"iron", "gun", "worn", "rust", "scale"}
PAINT = {"olive", "ochre", "sage", *TIER.values()}
MASONRY = {"conc", "brick", "stone"}


def rgba(texel):
    if texel is None:
        return (0, 0, 0, 0)
    h = RAMPS[texel[0]][texel[1]]
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


ALLOWED = {rgba((r, i)) for r in RAMPS for i in range(4)} | {(0, 0, 0, 0)}
