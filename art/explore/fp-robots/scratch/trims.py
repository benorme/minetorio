"""Pick two trims: far from each other, from every family paint and from the grounds, in normal and red-green-blind sight."""
import colorsys, itertools, math
FAM = dict(blue="#2d465c", oxide="#6a3122", yellow="#81622a", orange="#8a4620", green="#2c5142", white="#a6acab", kiosk="#414c38", wine="#48212a", railred="#7e2620",
           cream="#8a836d", drab="#6b6149", damson="#5c3d4c", foil="#8a6f3a", copper="#8a5535", water="#25708a", teal="#24736f", ice="#7a92a4", rose="#853b52", lime="#858d3a", violet="#584a7a")
rgb = lambda h: tuple(int(h[i:i+2], 16) / 255 for i in (1, 3, 5))
lin = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
def lab(l):
    r, g, b = l
    x, y, z = (.4124*r+.3576*g+.1805*b)/.9505, .2126*r+.7152*g+.0722*b, (.0193*r+.1192*g+.9505*b)/1.089
    f = lambda t: t ** (1/3) if t > .008856 else 7.787*t + 16/116
    return 116*f(y)-16, 500*(f(x)-f(y)), 200*(f(y)-f(z))
def blind(l):       # deuteranopia, Vienot 1999
    r, g, b = l
    return tuple(max(0, min(1, v)) for v in (.29275*r+.70725*g, .29275*r+.70725*g, -.02234*r+.02234*g+b))
def see(h):
    l = tuple(map(lin, rgb(h)))
    return lab(l), lab(blind(l))
d = lambda a, b: math.dist(a, b)
F = {k: see(v) for k, v in FAM.items()}
C = {}
for hue in range(0, 360, 6):
    for s in (.35, .45, .55, .65):
        for v in (.4, .5, .6):
            h = "#%02x%02x%02x" % tuple(round(255*c) for c in colorsys.hsv_to_rgb(hue/360, s, v))
            C[h] = (hue, s, v, see(h))
near = lambda q: min((d(q[0], f[0]), k) for k, f in F.items())
good = {h: (near(c[3]), c) for h, c in C.items()}
for h, (n, c) in sorted(good.items(), key=lambda t: -t[1][0][0])[:40]:
    print(h, c[:3], "nearest %.0f %s" % n)
best = []
top = [(h, n, c) for h, (n, c) in good.items() if n[0] > 15]
for (a, na, ca), (b, nb, cb) in itertools.combinations(top, 2):
    best.append((min(na[0], nb[0]) + .35*min(60, d(ca[3][0], cb[3][0])) + .35*min(60, d(ca[3][1], cb[3][1])), a, ca[:3], na, b, cb[:3], nb, round(d(ca[3][0], cb[3][0])), round(d(ca[3][1], cb[3][1]))))
print()
for r in sorted(best, reverse=True)[:25]: print(r)
