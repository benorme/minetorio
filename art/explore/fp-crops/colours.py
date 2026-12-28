"""What grows, and what it grows in. Living things need finer steps than plate
does, so these are nine-tone ramps, each drawn through three chosen colours
(shadow, middle, light). Tone 4 is the middle; painters count from there."""
TONES = 9


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def grad(lo, mid, hi):
    a, b, c = _rgb(lo), _rgb(mid), _rgb(hi)
    out = []
    for k in range(TONES):
        p, q, t = (a, b, k / 4) if k <= 4 else (b, c, (k - 4) / 4)
        out.append("#%02x%02x%02x" % tuple(round((u ** 1.6 * (1 - t) + v ** 1.6 * t) ** (1 / 1.6)) for u, v in zip(p, q)))
    return out


GROWING = {
    "blade": grad("#131c0f", "#374d26", "#75854a"),              # banana leaf, upper side
    "under": grad("#232f1c", "#4d5f39", "#89945f"),              # and its waxy underside
    "rib": grad("#3b4526", "#7c8450", "#aeae7c"),
    "straw": grad("#241a12", "#665035", "#a08c63"),              # dead leaf and husk
    "sheath": grad("#1b1a11", "#4a4c2d", "#7f8053"),
    "russet": grad("#30180d", "#864d27", "#c08d52"),             # ripe skin
    "bract": grad("#160d10", "#3b2329", "#6d4a4c"),
    "wax": grad("#18231e", "#4a6153", "#93a490"),                # cactus, with its bloom
    "cork": grad("#1b1612", "#51443a", "#8a7a68"),
    "spine": grad("#4a4335", "#a89c7f", "#d6ccb0"),
    "skin": grad("#250e10", "#70302e", "#b06c58"),
    "needle": grad("#111d15", "#354e36", "#74875b"),
    "plate": grad("#19130f", "#4d3e34", "#847161"),              # old bark, low on the trunk
    "flake": grad("#2f170d", "#85502f", "#bd8a60"),              # Scots pine's bark, high on the trunk
}
SOIL = {
    "laterite": grad("#2f1a13", "#5d3626", "#855843"),
    "humus": grad("#130e0b", "#33271e", "#5b4a39"),
    "ash": grad("#17171a", "#333337", "#56565b"),
    "pumice": grad("#3c3a38", "#706c66", "#9b968c"),
    "clover": grad("#121a0e", "#2f3f20", "#5e6b3b"),
    "lichen": grad("#262b26", "#525c4e", "#858d79"),
    "hose": grad("#0f0f10", "#29292b", "#4a4a4c"),             # the drip line
    "sedum": grad("#1b1512", "#453229", "#6f5644"),
}
