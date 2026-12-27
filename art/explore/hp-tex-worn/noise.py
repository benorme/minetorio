"""Smooth value noise from fixed tables; the same everywhere, every run."""
import bisect
import random

_T = {}


def _table(size, P):
    r = random.Random(size * 7919 + P)
    n = max(1, round(P / size))
    g = [[r.random() for _ in range(n)] for _ in range(n)]
    out = []
    for y in range(P):
        v = y * n / P
        j = int(v); b = v - j; b = b * b * (3 - 2 * b)
        row = []
        for x in range(P):
            u = x * n / P
            i = int(u); a = u - i; a = a * a * (3 - 2 * a)
            p, q, s, t = g[j][i], g[j][(i + 1) % n], g[(j + 1) % n][i], g[(j + 1) % n][(i + 1) % n]
            row.append((p + (q - p) * a) * (1 - b) + (s + (t - s) * a) * b)
        out.append(row)
    flat = sorted(v for r_ in out for v in r_)      # equalised, so a threshold is a share of the area
    return [[bisect.bisect_left(flat, v) / len(flat) for v in r_] for r_ in out]


def N(size, x, y, P=256):
    """0 to 1, evenly spread; blobs about `size` texels across. Repeats every P (256, or 32 for things that tile)."""
    t = _T.get((size, P))
    if t is None:
        t = _T[size, P] = _table(size, P)
    return t[int(y) & P - 1][int(x) & P - 1]
