"""Lab: the containment gallery. A sealed steel cell stands inside a glass
gallery carried high on columns over a shielded base; the overhang, with
daylight under it, and one tall exhaust stack are its outline."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brushed, chequer, door, fan, fill, grate, h01, hseam, light, louvre, plate, recess, shade, slots, text, vseam)
from shapes import SIDE4, beam, ladder_at, lamp, out, pipe, ring, round_cap, strut, turned, vcyl

W = lambda d=.6: fill("white", d)                                # noqa: E731


def ports(f):
    """The cell wall: stainless, lit round-cornered windows, glove ports beneath."""
    brushed(.4)(f)
    p = f.w // 3
    for i in range(3):
        x = i * p + 2
        w = p - 4
        f.rect(x, 7, w, 14, T("stainless", -2.4))
        for j in range(12):
            for k in range(w - 2):
                if (k, j) not in ((0, 0), (w - 3, 0), (0, 11), (w - 3, 11)):
                    f.set(x + 1 + k, 8 + j, ("cold", 6 if j < 2 else 5 if (k * 5 + j) % 13 < 9 else 4, 1))
        f.rect(x + 3, 14, 4, 6, ("cold", 2, 1)), f.rect(x + w - 6, 11, 2, 9, ("cold", 2, 1))
        for gx in (x + 1, x + w - 6):
            f.rect(gx, 24, 5, 5, T("graphite", 1)), f.rect(gx + 1, 25, 3, 3, T("graphite", -1))


ports = Paint(ports)


def pane(n=18):
    """Glazing: mullions and a transom are solid, the rest is see-through."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r = (x + 2 * y) % 67
                f.set(x, y, T("stainless", .6) if x % n == 0 or x == f.w - 1 or y in (0, 22, f.h - 1) else ("pane", 2 if r < 5 or 8 < r < 10 else 1 if y < 9 else 0))
    return Paint(fn)


def screen(k):
    def fn(f):
        f.rect(0, 0, f.w, f.h, T("graphite", .5))
        for y in range(1, f.h - 1):
            for x in range(1, f.w - 1):
                f.set(x, y, ("cold", 6 if h01(x // 3, y, k) > .72 and y % 2 else 3, 1))
    return Paint(fn)


def lab():
    m = Model("lab", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    gr = fill("graphite", .8)
    b.box((1, 0, 1), (95, 3, 95), gr, up=gr + vseam(31, 62) + hseam(31, 62))
    # shielded base, set well back
    cast = fill("concrete", -.4) + vseam(27) + hseam(14)
    s = cast + door(6, 7, 15, 30, d=.5) + light(11, 3, 5, 2, "go", 0) + louvre(36, 10, 14, 10)
    e = cast + louvre(5, 10, 16, 10) + door(33, 7, 15, 30, d=.5) + light(38, 3, 5, 2, "go", 0)
    b.box((21, 3, 21), (75, 40, 75), cast, south=s, east=e, north=s, west=e)
    # columns at the corners and halfway
    for x in (5, 85):
        for z in (5, 85):
            b.box((x, 3, z), (x + 6, 40, z + 6), W(.3), solid=True), b.box((x - 1, 3, z - 1), (x + 7, 6, z + 7), gr)
    for d in SIDE4:
        b.box(*out((48, 48), d, -2, 2, 38, 40, 28, 40), light(0, 0, 99, 99, "cold", 6), down=light(0, 0, 99, 99, "cold", 6), solid=False)
    # gallery: floor plate, cell, glass, roof plate
    fl = W() + hseam(5) + vseam(31, 62)
    b.box((1, 40, 1), (95, 47, 95), fl, up=W(1.2) + hseam(23, 46, 69) + vseam(23, 46, 69), down=fill("graphite", 1.6) + vseam(31, 62) + hseam(31, 62))
    b.box((25, 47, 25), (71, 82, 71), ports)
    b.box((23, 47, 23), (73, 50, 73), gr)
    for x in (2, 90):
        for z in (2, 90):
            b.box((x, 47, z), (x + 4, 82, z + 4), W())
    for d in SIDE4:
        lo, hi = out((48, 48), d, -42, 42, 47, 82, 43, 44)
        b.box(lo, hi, pane(), only=(d,), solid=False)
    # work inside the gallery: desks with screens, instrument racks
    for d, a in (("south", -30), ("south", 10), ("east", -12), ("north", -30), ("west", 4)):
        b.box(*out((48, 48), d, a, a + 18, 47, 57, 32, 40), W(.2), up=gr)
        b.box(*out((48, 48), d, a + 3, a + 15, 58, 66, 35, 36), gr, **{d: screen(a), {"south": "north", "north": "south", "east": "west", "west": "east"}[d]: screen(a + 1)})
    for d, a in (("east", 16), ("east", -34), ("north", 8), ("west", -30)):
        k = gr + Paint(lambda f: [f.set(x, y, ("cold", 5, 1) if x % 4 == 1 else ("go", 0, 1)) for y in range(4, f.h - 3, 4) for x in range(2, f.w - 2, 2) if h01(x, y, 4) > .55] and None)
        b.box(*out((48, 48), d, a, a + 13, 47, 72, 32, 40), k)
    rf = W() + shade(0, 6, 94, 1, -1) + light(3, 7, 88, 1, "cold", 6)
    b.box((0, 82, 0), (96, 90, 96), rf + text("L-04", 8, 1, "ink", 0), up=W(.4) + vseam(31, 63) + hseam(31, 63), down=light(0, 0, 99, 99, "cold", 4))
    b.box((3, 90, 3), (93, 92, 93), W(.2), up=W(.8) + vseam(29, 60) + hseam(29, 60))
    # filter canisters in two ranks on their headers
    for x in (10, 38):
        b.box((x - 1, 92, 8), (x + 21, 97, 88), W(0) + vseam(20, 40, 60), up=W(.2) + hseam(20, 40, 60))
        for z in (18, 38, 58, 78):
            vcyl(b, (x + 10, z), 7, 97, 108, W(.5) + shade(0, 8, 99, 1, -1.4), W(.8) + box(4, 4, 6, 6, "graphite", 1), n=8)
    # plenum and the stack
    b.box((66, 92, 8), (90, 103, 60), W(.2) + vseam(18, 36) + louvre(4, 3, 10, 6), up=W(.5) + hseam(18, 36))
    S = (78, 22)
    st = fill("stainless", 0) + hseam(12, 26, 40) + slots((0,) * 11 + (-.7,), "v") + box(0, 4, 99, 5, "graphite", 1)
    turned(b, (78, 103, 22), [(11, 0), (8, 7), (8, 57)], st, 16)
    turned(b, (78, 159, 22), [(8, 0), (10, 2), (10, 6), (7, 6), (7, 1)], fill("stainless", .5), 8)
    b.box((70, 160, 14), (86, 161, 30), None, up=round_cap(fill("oil", -1), 7, 8), solid=False)
    ring(b, S, 15, 8, 140, fill("graphite", 1.4) + grate(), 16, fill("graphite", 0))
    for lo, hi in (((66, 140, 10), (90, 157, 11)), ((66, 140, 33), (90, 157, 34)), ((66, 140, 10), (67, 157, 34)), ((89, 140, 10), (90, 157, 34))):
        from shapes import handrail
        handrail(b, lo, hi, "stainless", .4)
    for p in ((66, 92, 54), (90, 92, 54)):
        beam(b, p, (78, 136, 26), 1, fill("stainless", -.4))
    ladder_at(b, (87, 103, 18), (88, 140, 26), "stainless", 0)
    lamp(b, (77, 165, 14), (79, 167, 16), "red", 0)
    b.box((66, 92, 66), (90, 102, 88), W(.1) + louvre(3, 3, 16, 5), up=gr)
    q = m.part("fan", anim=anim("spin", (78, 0, 77), (0, 1, 0), "work", scale=300))
    q.box((68, 103, 67), (88, 104, 87), fan("stainless", -1.4), only=("up",), solid=False)
    return m


def models():
    return [lab()]
