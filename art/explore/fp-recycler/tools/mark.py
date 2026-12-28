"""Rasterise the three chasing arrows at a few small sizes, to pick one by eye."""
import math
def inside(poly, x, y):
    s = 0
    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
        k = (c - a) * (y - b) - (d - b) * (x - a)
        if k * s < 0: return False
        s = s or k
    return True
def raster(W, H, R, t, hw, hl, gap, cut):
    # one arrow: bar round the clockwise-first corner, then a head part way down the next side; turned three times
    ap = [(R * math.sin(math.radians(a)), -R * math.cos(math.radians(a))) for a in (0, 120, 240)]
    polys = []
    for i in range(3):
        P, C, N = ap[i - 1], ap[i], ap[(i + 1) % 3]
        u = [(C[k] - P[k]) for k in (0, 1)]; L = math.hypot(*u); u = [v / L for v in u]
        w = [(N[k] - C[k]) / L for k in (0, 1)]
        n = lambda d: (-d[1], d[0])
        def bar(a, b, d):
            m = n(d); return [(a[0] - m[0] * t / 2, a[1] - m[1] * t / 2), (b[0] - m[0] * t / 2, b[1] - m[1] * t / 2), (b[0] + m[0] * t / 2, b[1] + m[1] * t / 2), (a[0] + m[0] * t / 2, a[1] + m[1] * t / 2)]
        a = [P[k] + u[k] * (L * .5 + gap) for k in (0, 1)]
        b = [C[k] - u[k] * cut for k in (0, 1)]
        c = [C[k] + w[k] * cut for k in (0, 1)]
        e = [P2 for P2 in (C[0] + w[0] * (L * .5 - hl), C[1] + w[1] * (L * .5 - hl))]
        tip = (C[0] + w[0] * L * .5, C[1] + w[1] * L * .5)
        m = n(w)
        polys += [bar(a, b, u), bar(c, e, w), bar(b, c, [(c[0] - b[0]) / math.hypot(c[0] - b[0], c[1] - b[1]), (c[1] - b[1]) / math.hypot(c[0] - b[0], c[1] - b[1])]),
                  [(e[0] - m[0] * hw / 2, e[1] - m[1] * hw / 2), tip, (e[0] + m[0] * hw / 2, e[1] + m[1] * hw / 2)]]
    rows = []
    for j in range(H):
        r = ""
        for i in range(W):
            q = sum(any(inside(p, i + (a + .5) / 5 - W / 2, j + (b + .5) / 5 - H * .58) for p in polys) for a in range(5) for b in range(5))
            r += "#" if q > 12 else "."
        rows.append(r)
    return rows
if __name__ == "__main__":
    for args in ((21, 19, 11.5, 3, 7, 4.2, 1.4, 3.5), (21, 19, 11.5, 2.6, 7.5, 4.5, 1.8, 3.2), (19, 17, 10.5, 2.6, 6.5, 4, 1.4, 3), (23, 19, 12, 3, 8, 4.8, 1.6, 4)):
        print(args); print("\n".join(raster(*args)).replace("#", "##").replace(".", "  ")); print()
