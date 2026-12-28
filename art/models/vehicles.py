"""Things that move freely: buggies, crawlers, walkers, robots, pods."""
from tp_art import paint as P
from tp_art.kit import FIT
from tp_art.model import Model, anim


def pod(name="cargo-pod", size=16):
    fly = name == "cargo-pod"                           # the container is the same pod, landed
    m = Model(name, (1, 1) if fly else (1, 2), "lit" if fly else "none", overhang=True)
    c = 8, 8 * m.footprint[1]
    b = m.part("shell", anim=anim("slide", (0, 0, 0), (0, 1, 0), "travel", scale=16) if fly else None)
    if fly:
        m.part("fire", parent="shell", shapes=[1]).box((4, -9, 4), (12, 0, 12), P.solid("glow", 2) + P.panel(None, 0, 4, 6, "glow", 3), glow=True)
    b.cyl((c[0], 3, c[1]), 10, 14, P.plate("sage", seam=0) + P.rivets("gun"))
    b.cyl((c[0], 17, c[1]), 8, 4, P.plate("ochre", seam=0)), b.cyl((c[0], 21, c[1]), 4, 3, FIT)
    b.cyl((c[0], 8, c[1]), 11, 3, P.enamel(4)), b.cyl((c[0], 0, c[1]), 8, 3, P.solid("coal", 1))
    return m


def models():
    return [pod("cargo-pod-container")]
