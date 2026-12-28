"""The same curve in 4, 5 and 6 chords, on it and beside it; and how far the chords lie from the line."""
from yard import *
from kit.model import image
import track as K
from painters import finish
ims = []
for n in (4, 5, 6):
    K.CHORDS = n
    for m in (K.ground("curved-rail-a", "curved-a", (2, 6)), K.ground("curved-rail-b", "curved-b", (2, 5))):
        m.bake(K.PALETTE, finish)
        lib.models[m.name] = m.to_json()
        ref = lib.models[m.name]["texture"]
        for d in (lib.tex, lib.crops, lib.meshes):
            for k in [k for k in d if (k == ref or k == ref + "~m" or isinstance(k, tuple) and k[0] in (ref, ref + "~m", m.name))]:
                del d[k]
        lib.tex[ref] = (image(m.sheet).convert("RGBA"), None)
        if n:
            ln = K.LINES[{"curved-rail-a": "curved-a", "curved-rail-b": "curved-b"}[m.name]]
            far = bend = 0
            for u in (-12.5, 0, 12.5):
                pt = lambda s: (lambda x, z, h: (x + u * math.cos(h), z + u * math.sin(h)))(*ln.at(s))
                c = [pt(ln.length * i / n) for i in range(n + 1)]
                hs = [math.atan2(b[0] - a[0], a[1] - b[1]) for a, b in zip(c, c[1:])]
                bend = max([bend] + [abs(math.degrees(b - a)) for a, b in zip(hs, hs[1:])])
                for i in range(n):
                    a, b = c[i], c[i + 1]
                    L = math.dist(a, b)
                    for j in range(21):
                        p = pt(ln.length * (i + j / 20) / n)
                        far = max(far, abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / L)
            print(n, m.name, "length %.2f px, off the line %.2f px, sharpest bend %.1f, pitch %.2f" % (ln.length, far, bend, ln.pitch), sum(len(b["faces"]) for p in lib.models[m.name]["parts"] for b in p["boxes"]))
    t = Track(6, 18, 0).go("SRRRRS")
    qs, g = quads([t], size=(20, 20), key="c", reach=30)
    ims += [eye(g + qs, v[0], *v[1:], W=720, H=420) for v in (((4.6, 1.6, 14.5), 25, -18), ((6, 1.6, 16.5), 5, -20), ((13, 1.6, 9.2), 285, -22))]
stack(ims, OUT / "chords.png", 3)
