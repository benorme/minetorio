"""The floors' own colours: seventeen tones each, one and a half times as bright at
the top as in the middle and two thirds at the bottom, about 5 percent a step."""
STEP, N = 1.055, 17


def fine(base, step=STEP):
    b, out = [int(base[i:i + 2], 16) for i in (1, 3, 5)], []
    for k in range(N):
        d = k - N // 2
        g = step ** d
        c = [v * g for v in b]
        grey = sum(c) / 3
        t = .03 * abs(d)                            # both ends lose colour: shadows go cold, lights dusty
        w = (.95, 1, 1.08) if d < 0 else (1.06, 1.02, .93)
        c = [v * (1 - t) + grey * q * t for v, q in zip(c, w)]
        out.append("#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c))
    return out


BASE = {
    "sett": "#57534c", "sett blue": "#525453", "sett brown": "#59514a", "sett bed": "#403b33",      # granite, and the grit between
    "slab": "#67645b",                                                                               # the precast wall's concrete, gone darker underfoot
    "ground slab": "#474b4e",                                                                        # hard aggregate, ground and sealed
    "lining": "#86671e", "lining worn": "#77663c", "lining sealed": "#5c5439",                     # the project's safety yellow, dulled, and what is left of it
}
RAMPS = {k: fine(v) for k, v in BASE.items()}
