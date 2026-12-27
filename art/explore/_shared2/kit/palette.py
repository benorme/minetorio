"""A direction's declared palette. The kit holds no colours of its own.

    PALETTE = Palette({
        "structure": {"steel": ["#2a2d30", "#44484c", "#62676b"], ...},
        "family":    {"assembler": [...], "furnace": [...], ...},
        "tier":      {...},
        "light":     {"fire": [...]},
    })

Outer keys are roles (they group the swatches on palette.png), inner keys are
material names. A material is a ramp of any length, ordered DARK TO LIGHT: the
contact shadow and `Face.step` move along it. Material names are unique across
roles. A texel is `(material, tone)`, or `(material, tone, 1)` if it emits light.
"""


def _rgb(h):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


class Palette:
    def __init__(self, roles):
        self.roles = {r: {m: ["#" + c.lstrip("#").lower() for c in ramp] for m, ramp in ms.items()} for r, ms in roles.items()}
        self.ramps = {}
        for ms in self.roles.values():
            for m, ramp in ms.items():
                if m in self.ramps:
                    raise ValueError("material %r is declared twice" % m)
                if not ramp:
                    raise ValueError("material %r has no tones" % m)
                self.ramps[m] = [_rgb(c) for c in ramp]

    def tones(self, m):
        return len(self.ramps[m])

    def clamp(self, m, tone):
        return max(0, min(len(self.ramps[m]) - 1, tone))

    def rgba(self, texel):
        if texel is None:
            return 0, 0, 0, 0
        if texel[0] not in self.ramps:
            raise KeyError("material %r is not in this direction's palette" % (texel[0],))
        return (*self.ramps[texel[0]][self.clamp(texel[0], texel[1])], 255)
