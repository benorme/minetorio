"""Which paint goes where: a texel the base draws in a family paint keeps its
tone and its place, but only the machine's main panel fields keep the family
ramp. Every smaller painted face is read from the `ironwork` ramp. The sealed
late shells (lab white, beacon grey) are one panel field and are left alone."""
PAINTS = {"blue", "oxide", "yellow", "orange", "green", "kiosk"}
FIELD = {"side": .92, "up": .30}        # a field is at least this share of the largest painted face
NARROW = 12                             # px: legs, posts and beams are not panels
_big = {}


def _size(box, d):
    w, h = box.dims(d)
    return w * h


def _painted(box, d, model):
    from kit.paint import Face
    p = box.paint.get(d)
    if not p:
        return False
    w, h = box.dims(d)
    n = sum(1 for row in p(Face(w, h, pal=model.pal)).px for t in row if t and len(t) == 2 and t[0] in PAINTS)
    return n * 2 > w * h


def largest(model):
    if model.name not in _big:
        boxes = [b for p in model.parts if not p.strip for b in p.boxes]
        _big[model.name] = {k: max([_size(b, d) for b in boxes for d in ds if _painted(b, d, model)] or [1])
                            for k, ds in (("side", ("south", "east")), ("up", ("up",)))}
    return _big[model.name]


def field(model, box, k):
    """The panel a face belongs to. The sides of a box are painted alike, and so
    are the boxes of one stepped round shell (same part, same height range)."""
    if k == "up":
        return box.dims("up")
    part = next(p for p in model.parts if any(b is box for b in p.boxes))
    ring = [b for b in part.boxes if (b.lo[1], b.hi[1], b.rot) == (box.lo[1], box.hi[1], box.rot)]
    return max((b.dims(e) for b in ring for e in ("south", "east") if _painted(b, e, model) or b is box), key=lambda s: s[0] * s[1])


def after(finish):
    def fn(f, d, pos, model, box):
        finish(f, d, pos, model, box)
        k = "up" if d == "up" else "side"
        w, h = field(model, box, k)
        if d != "down" and w * h >= FIELD[k] * largest(model)[k] and (min(w, h) >= NARROW or model.footprint == (1, 1)):
            return
        for j in range(f.h):
            for i in range(f.w):
                t = f.get(i, j)
                if t and len(t) == 2 and t[0] in PAINTS:
                    f.set(i, j, ("ironwork", t[1]))
    return fn
