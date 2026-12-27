"""The kit's Model in 32-pixel mode, with one change: a box is given the NAME
of its surface instead of a paint.

    b.box((4, 0, 12), (92, 4, 84), "foundation")

painters.SKINS[model name]["foundation"] says how each of its faces is painted,
and is only looked up while baking."""
from kit import anim                                            # noqa: F401
from kit import belt as _belt
from kit import model as _kit
from kit.model import DIRS
from kit.paint import Paint

FL = ("north", "south", "east", "west", "up")                   # every face but the underside


class Named(Paint):
    """The face `d` of surface `name`. The painter may read f.dir, f.box and f.model."""

    def __init__(self, model, name, d):
        self.model, self.name, self.d, self.box = model, name, d, None

    def __call__(self, face):
        from painters import skin_of
        face.dir, face.box, face.model = self.d, self.box, self.model
        return skin_of(self.model.name, self.name, self.d)(face)


class Part(_kit.Part):
    model = None

    def box(self, lo, hi, name, **kw):
        if isinstance(name, str):
            kw = {**{d: Named(self.model, name, d) for d in DIRS}, **kw}
        b = super().box(lo, hi, None, **kw)
        b.name = name
        for p in b.paint.values():
            if isinstance(p, Named):
                p.box = b
        return b

    def cyl(self, c, r, length, name, axis="y", **kw):
        """A round bar. Its corner steps are the round-one steps doubled, so `r`
        is even. The ends are painted by the surface's "cap"."""
        a = "xyz".index(axis)
        lo = [c[k] if k == a else c[k] - r for k in range(3)]
        hi = [c[k] + length if k == a else c[k] + r for k in range(3)]
        steps = [(2 * i, 2 * d) for i, d in _kit.circle(r // 2)]
        self.round(lo, hi, steps, name, axis=axis, cap=Named(self.model, name, "cap"), **kw)


class Model(_kit.Model):
    def __init__(self, name, footprint, shape_key=None, **kw):
        super().__init__(name, footprint, shape_key, res=32, **kw)

    def part(self, name, **kw):
        p = Part(name, **kw)
        p.model = self
        self.parts.append(p)
        return p


def belt_surface(m, y, lo, hi):
    """The scrolling surface; its look is painters.belt_texel."""
    def texel(lat, s):
        from painters import belt_texel
        return belt_texel(m.name, lat, s, hi - lo)
    _belt.strips(m, texel, lo, hi)
    _belt.surface(m, y, lo, hi)
