"""Heavy Plant: Mass. Seven close tones per material, worked out from one base
colour: shadows go cooler, light tones go dusty instead of white. Tone 3 is the
base everywhere, so shading has three steps of room both ways."""
from kit import Palette

DUST = (150, 143, 126)
BASE, STEP = {}, {}


def ramp(name, base, step=1.17, n=7, dust=.09):
    c = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    out, mid = [], n // 2
    for k in range(-mid, n - mid):
        f = step ** k
        v = [a * f for a in c]
        lum = .3 * v[0] + .59 * v[1] + .11 * v[2]
        if k > 0:
            d = lum / (.3 * DUST[0] + .59 * DUST[1] + .11 * DUST[2])
            v = [a + (b * d - a) * dust * k for a, b in zip(v, DUST)]
        else:
            v = [v[0] * (1 + .02 * k), v[1] * (1 + .008 * k), v[2] * (1 - .02 * k)]
        out.append("#%02x%02x%02x" % tuple(max(0, min(255, round(a))) for a in v))
    BASE[name], STEP[name] = mid, step
    return out


def group(**ms):
    return {k: ramp(k, *(v if isinstance(v, tuple) else (v,))) for k, v in ms.items()}


ROLES = {
    "structure": group(
        rubber=("#1c1d20", 1.16), charcoal=("#2b2e32", 1.19), cast=("#2f2c2a", 1.19), steel=("#6b7177", 1.16), galv=("#6f787c", 1.12),
        stainless=("#87919a", 1.12), alu=("#7c8386", 1.12), graphite=("#26272b", 1.2), concrete=("#77746c", 1.09), stone=("#575550", 1.13),
        firebrick=("#744230", 1.15), timber=("#403326", 1.16), porcelain=("#5a3528", 1.18), copper=("#8a5636", 1.16), glass=("#16282f", 1.22), primer=("#5d4a40", 1.15)),
    "family": group(
        blue=("#293f58", 1.16), oxide=("#633228", 1.16), yellow=("#8b6c2f", 1.14), orange=("#794524", 1.15), green=("#28544a", 1.16),
        white=("#b9beba", 1.075, 7, .05), kiosk=("#354536", 1.16), radome=("#9ba19f", 1.09)),
    "tier": {"stencil": ["#9a978c", "#c9c6ba"], "ink": ["#1b1d1f"], "safety": ["#6d5414", "#957018", "#bd9224"]},
    "light": {"fire": ["#d9541a", "#ff8a24", "#ffc24d", "#ffe59a"], "ember": ["#5c1d0e", "#932f10", "#d04a16"], "arc": ["#d9f1ff"], "lamp": ["#ffce82"], "led": ["#e6f1fa"],
              "litglass": ["#2a5f69", "#3f8790", "#6fb7bd", "#a9dcde"], "screen": ["#8ed3da"], "go": ["#57e06a"], "amber": ["#ffb52e"], "red": ["#ff3a2e"]},
}
PALETTE = Palette(ROLES)
BASE.update(stencil=1, ink=0, safety=1)
