"""Wear, applied to every face after it is painted.

Where dirt goes is decided by geometry (which way the face looks, how high it
is, where its edges are) and a hash of the texel's world position, so a build
is always the same and stains run on across neighbouring boxes.

    side faces   rust runs down from edges and seams; paint chips along edges;
                 the lower courses are scuffed and oily
    top faces    dust settles, oil pools, rust blooms
"""
from .paint import _hash
from .palette import MASONRY, METAL, PAINT

# strength per ramp group: (one rust run per N columns, chip 1-in-N, stain 1-in-N)
METAL_WEAR = (7, 0, 11)
PAINT_WEAR = (6, 4, 9)
STONE_WEAR = (0, 0, 6)


def _is(f, x, y, group):
    t = f.px[y][x]
    return t is not None and t[0] in group


def weather(f, d, pos, seed):
    """`pos[j][i]` is the world voxel behind texel (i, j)."""
    if f.w < 3 and f.h < 3:
        return
    if d == "up":
        _top(f, pos, seed)
    elif d != "down":
        _side(f, pos, seed + ("north", "south", "west", "east").index(d))


def _side(f, pos, seed):
    paint_or_metal = METAL | PAINT
    along = 0 if pos[0][0][0] != pos[0][-1][0] else 2
    base = pos[-1][0][1]
    for x in range(f.w):
        c = pos[0][x][along]
        # rust runs
        if f.h >= 5 and _hash(c, seed, 1) % METAL_WEAR[0] == 0:
            y0 = (0, 0, f.h // 3, f.h // 2)[_hash(c, seed, 2) % 4]
            n = 3 + _hash(c, seed, 3) % max(2, f.h - y0)
            for k in range(min(n, f.h - y0)):
                if _is(f, x, y0 + k, paint_or_metal):
                    f.set(x, y0 + k, ("rust", 2 if k < 2 else 1) if k * 2 < n else ("scale", 2) if k % 2 else f.px[y0 + k][x])
        # water stains on masonry
        if f.h >= 6 and _hash(c // 2, seed, 4) % STONE_WEAR[2] == 0:
            for y in range(_hash(c // 2, seed, 5) % 3, f.h * 2 // 3):
                if _is(f, x, y, MASONRY):
                    f.step(x, y, -1)
        # scuffed, oily foot
        g = _hash(c // 2, seed, 6) % 3 + (3 if base < 3 else 1 if f.h > 8 else 0)
        for y in range(max(1, f.h - g), f.h):
            t = f.px[y][x]
            if not t or t[0] not in paint_or_metal | MASONRY:
                continue
            if base < 3 and y == f.h - 1 and _hash(c // 3, seed, 7) % 3 == 0:
                f.set(x, y, ("oil", 2))
            else:
                f.step(x, y, -1)
    # chipped paint; a narrow strip only scuffs, or it would read as dashes
    if min(f.w, f.h) <= 2:
        _scuff(f, pos, seed)
        return
    for y in range(f.h):
        for x in range(f.w):
            if not _is(f, x, y, PAINT):
                continue
            c, h = pos[y][x][along], pos[y][x][1]
            edge = min(x, f.w - 1 - x, y, f.h - 1 - y)
            r = _hash(c // 2, h // 2, seed, 8)
            if (edge == 0 and r % 4 == 0) or (edge == 1 and r % 12 == 0) or r % 41 == 0:
                f.set(x, y, ("iron", 1) if _hash(c, h, seed, 9) % 3 else ("rust", 1))


def _scuff(f, pos, seed):
    for y in range(f.h):
        for x in range(f.w):
            c = pos[y][x][0] + pos[y][x][2]
            if _is(f, x, y, PAINT) and _hash(c // 3, seed, 30) % 6 == 0:
                f.step(x, y, -1)
                if _hash(c, seed, 31) % 4 == 0:
                    f.set(x, y, ("scale", 3))


def _top(f, pos, seed):
    if min(f.w, f.h) <= 2:
        return _scuff(f, pos, seed)
    big = f.w >= 6 and f.h >= 6
    calm = f.w * f.h > 900          # a wide roof gets fewer, larger marks
    cell, rare, speck = (9, 30, 97) if calm else (5, 40, 41) if f.w * f.h <= 256 else (5, 12, 29)
    for y in range(f.h):
        for x in range(f.w):
            t = f.px[y][x]
            if not t or t[0] not in METAL | PAINT | MASONRY:
                continue
            px, _, pz = pos[y][x]
            wob = _hash(px, pz // 2, seed, 10) % 3
            a = _hash((px + wob) // cell, (pz + wob) // (cell - 1), seed, 11) % rare
            if t[0] in PAINT:
                edge = min(x, f.w - 1 - x, y, f.h - 1 - y)
                r = _hash(px // 2, pz // 2, seed, 12)
                if (edge == 0 and r % 4 == 0) or r % (61 if calm else 23) == 0:
                    f.set(x, y, ("iron", 1) if r % 3 else ("rust", 1))
                    continue
            if not big:
                continue
            if a == 0 and t[0] not in MASONRY:
                f.set(x, y, ("scale", 2) if _hash(px, pz, seed, 13) % 3 else ("rust", 1))
            elif a == 1:
                f.set(x, y, ("oil", 3)) if _hash(px, pz, seed, 14) % 4 else f.step(x, y, -1)
            elif a == 2 and _hash(px, pz, seed, 15) % 3 == 0:
                f.set(x, y, ("dust", 1))
            elif _hash(px // 2, pz, seed, 16) % speck == 0:
                f.set(x, y, ("dust", 0))
