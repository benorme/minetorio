"""Which paint goes where: a texel the base draws in a family paint keeps its
tone and its place; on side faces it is read from the fleet's `works` ramp
instead, except in one broad band. Of the upward faces only the main roof
keeps the family; decks, ledges and kit are `works` too."""
PAINTS = {"blue", "oxide", "yellow", "orange", "green", "white", "kiosk", "radome"}
BAND = (.50, .84)                       # of the height of the machine's main painted box
ROOF = .20                              # a roof is at least this share of the largest painted upward face
_band, _roof = {}, {}


def _uses(box, model, dirs=("south", "east")):
    from kit.paint import Face
    n = 0
    for d in dirs:
        p = box.paint.get(d)
        if p:
            w, h = box.dims(d)
            n += sum(1 for row in p(Face(w, h, pal=model.pal)).px for t in row if t and len(t) == 2 and t[0] in PAINTS)
    return n


def band(model):
    if model.name not in _band:
        best = max((b for p in model.parts if not p.strip for b in p.boxes if not b.rot), key=lambda b: _uses(b, model))
        lo, hi = best.lo[1], best.hi[1]
        _band[model.name] = lo + (hi - lo) * BAND[0], lo + (hi - lo) * BAND[1]
    return _band[model.name]


def roof(model):
    """Painted area of the largest painted upward face above the bottom quarter (not a deck)."""
    if model.name not in _roof:
        floor = model.height() / 4
        _roof[model.name] = floor, ROOF * max([_uses(b, model, ("up",)) for p in model.parts if not p.strip for b in p.boxes if b.hi[1] > floor] or [1])
    return _roof[model.name]


def after(finish):
    def fn(f, d, pos, model, box):
        finish(f, d, pos, model, box)
        if box.rot and model.footprint == (1, 1):                    # a handler's boom
            return
        if d == "up":
            floor, least = roof(model)
            if box.hi[1] > floor and _uses(box, model, ("up",)) >= least:
                return
        lo, hi = band(model)
        if box.rot or f.h > 5 * f.w and model.footprint != (1, 1):   # masts and braces are not banded
            lo = hi
        for j in range(f.h):
            for i in range(f.w):
                t = f.get(i, j)
                if t and len(t) == 2 and t[0] in PAINTS and (d == "up" or not lo <= pos(i, j)[1] < hi):
                    f.set(i, j, ("works", t[1]))
    return fn
