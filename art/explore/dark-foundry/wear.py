"""World-space marks and wear: the one pass that knows where a texel is.

Every mark here has a cause that is drawn (bible, section 8): board marks and
tie holes from the wall's formwork, drips from its top, damp at its foot; a
rust line where early iron meets the ground; a content band beside a pipe's
flange; straps round the chemical plant's drum; oil under a bearing.
Boxes ask for a mark by carrying a `tag`.
"""
from kit.paint import hash_

EARLY = {"transport-belt", "inserter"}          # early iron that stands on the ground


def _is(t, m):
    return t and len(t) == 2 and t[0] == m


def wall_stem(f, d, pos, box):
    if d == "up":
        for j in range(f.h):
            for i in range(f.w):
                x, _, z = pos(i, j)
                edge = (x == 3 and box.lo[0] == 3) or (x == 12 and box.hi[0] == 13) or (z == 3 and box.lo[2] == 3) or (z == 12 and box.hi[2] == 13)
                f.set(i, j, ("concrete", 3 if edge else 2))
        return
    for j in range(f.h):
        for i in range(f.w):
            x, y, z = pos(i, j)
            a = z if d in ("east", "west") else x
            k = z if d in ("north", "south") else x                                   # which face of the wall this is
            t = 2
            if y == 21:
                t = 3                                                                 # the chamfered arris
            elif y in (15, 9):
                t = 1                                                                 # the lines between lifts of the pour
            elif a % 8 == 4 and y in (12, 6):
                t = 0                                                                 # formwork tie holes
            elif y == 3:
                t = 1                                                                 # damp at the foot
            f.set(i, j, ("concrete", t))                                             # no vertical marks at all: nothing here can read as blocks


def pipe_band(f, d, pos, box):
    along_x = box.hi[0] - box.lo[0] > box.hi[2] - box.lo[2]
    for j in range(f.h):
        for i in range(f.w):
            x, _, z = pos(i, j)
            t = f.get(i, j)
            if (x if along_x else z) in (2, 3) and _is(t, "iron"):
                f.set(i, j, ("porcelain", 1 if t[1] >= 3 else 0))


def drum_straps(f, d, pos, box):
    for j in range(f.h):
        for i in range(f.w):
            z = pos(i, j)[2]
            if z in (13, 34) and _is(f.get(i, j), "green"):
                f.set(i, j, ("iron", 1))
            elif z in (12, 35) and _is(f.get(i, j), "green"):
                f.set(i, j, ("green", 0))


def rust_line(f, d, pos, at=0):
    for j in range(f.h):
        for i in range(f.w):
            x, y, z = pos(i, j)
            if y == at and _is(f.get(i, j), "iron"):
                h = hash_(x, z, 9)
                if h % 3:
                    f.set(i, j, ("rust", 1 if h % 5 == 0 else 0))


def oil(f, d, pos, box):
    """A dark run below a bearing, with one sheen texel. `box.oil` is the span along the east face."""
    if d != "east":
        return
    for j in range(f.h):
        for i in range(f.w):
            x, y, z = pos(i, j)
            a = z if d in ("east", "west") else x
            lo, hi = box.oil
            if lo <= a < hi and _is(f.get(i, j), "iron"):
                h = hash_(a, 4)
                if j < 3 + h % (f.h - 3) and (a - lo) % 2 == 0:
                    f.set(i, j, ("oil", 1 if j == 1 + h % 2 and h % 3 == 0 else 0))


MARKS = {"stem": wall_stem, "tube": pipe_band, "drum": drum_straps, "oily": oil}


def finish(f, d, pos, model, box):
    tag = getattr(box, "tag", None)
    if tag in MARKS:
        MARKS[tag](f, d, pos, box)
    if model.name in EARLY and d not in ("up", "down"):
        rust_line(f, d, pos)
    elif model.name == "assembling-machine-1" and tag == "oily" and d not in ("up", "down"):
        rust_line(f, d, pos, 3)                                                       # where the bed sits on its sleepers
