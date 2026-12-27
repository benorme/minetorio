"""Storage. Plain chests differ by build; courier chests share one body and
carry their role twice: an enamel lid colour and an arrow glyph."""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, FIT
from tp_art.model import Model

ROLES = {   # lid ramp, glyph ramp, arrows: out = gives, in = asks, bars = keeps
    "active-provider-chest": ("rust", "bone", ("...##...", "..####..", ".######.", "...##...", "..####..", ".######.")),
    "passive-provider-chest": ("sage", "bone", ("...##...", "..####..", ".######.", "...##...", "...##...", "...##...")),
    "storage-chest": ("conc", "coal", (".######.", "........", ".######.", "........", ".######.")),
    "buffer-chest": ("raw", "bone", ("..#.....", ".###..#.", "#####.#.", "..#..###", "..#...#.")),
    "requester-chest": ("ochre", "bone", ("...##...", "...##...", "...##...", ".######.", "..####..", "...##...")),
}


def wooden():
    m = Model("wooden-chest", (1, 1), "none")
    b = m.part("body")
    b.box((2, 0, 2), (14, 8, 14), P.planks())
    b.box((1, 8, 1), (15, 11, 15), P.planks(n=3), up=P.planks(vertical=True))
    for x in (3, 11):
        b.box((x, 0, 1), (x + 2, 8, 2), P.plate("gun", 1, seam=0))
        b.box((x, 0, 14), (x + 2, 8, 15), P.plate("gun", 1, seam=0))
        b.box((x, 11, 1), (x + 2, 12, 15), P.solid("gun", 2))
    b.box((7, 5, 15), (9, 9, 16), FIT)
    return m


def metal(name, m1, tier):
    m = Model(name, (1, 1), "none")
    b = m.part("body")
    b.box((2, 0, 2), (14, 9, 14), P.plate(m1, seam=0) + P.panel(None, 3, 6, 4, m1, 1))
    for x in (1, 12):
        for z in (1, 12):
            b.box((x, 0, z), (x + 3, 9, z + 3), P.plate("gun", seam=0))
    b.box((1, 9, 1), (15, 12, 15), P.plate(m1, seam=0), up=P.plate(m1, seam=0) + P.panel(None, None, 8, 8, m1, 1))
    if tier == 2:
        b.box((0, 6, 0), (16, 8, 16), P.enamel(2), up=P.solid("t2", 3))
        b.box((6, 12, 3), (10, 13, 13), FIT)
    b.box((6, 7 if tier == 1 else 8, 15 if tier == 1 else 15), (10, 11, 16), FIT)
    return m


def courier(name):
    lid, ink, rows = ROLES[name]
    m = Model(name, (1, 1), "none")
    b = m.part("body")
    b.box((2, 0, 2), (14, 9, 14), P.plate("iron", seam=0) + P.panel(None, 2, 8, 5, lid, 1))
    for x in (1, 12):
        for z in (1, 12):
            b.box((x, 0, z), (x + 3, 9, z + 3), P.plate("gun", seam=0))
    b.box((1, 9, 1), (15, 12, 15), P.plate("iron", seam=0), up=P.plate("iron", seam=0) + P.raised(None, None, 11, 10, lid, 1) + P.glyph(rows, ink, 2 if ink == "bone" else 0, shade=False))
    for x in (1, 13):                                   # docking pins for robots
        for z in (1, 13):
            b.box((x, 12, z), (x + 2, 14, z + 2), P.solid("worn", 2), up=P.solid("worn", 3))
    return m


def models():
    return [wooden(), metal("iron-chest", "iron", 1), metal("steel-chest", "iron", 2)] + [courier(n) for n in ROLES]
