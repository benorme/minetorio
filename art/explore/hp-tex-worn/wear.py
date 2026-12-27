"""Twenty years. Runs on every face after its skin is painted.

Nothing here is sprinkled. Shade comes from what stands over or beside a
texel; paint chips along free edges, most at boot and hand height; rust starts
at bolts, seams and the foot of a plate that rain can reach, and runs down;
dust lies where nothing sweeps it. CAUSES lists what is particular to each
machine: where it is hot, handled, loaded, oiled or wet.

AGE follows technology: 1 is the oldest plant on site, 0 is new."""
from kit.model import DIRS, SIDES
from kit.paint import hash_
from noise import N
from palette import BASE, FAMILY, PALETTE, kind

AGE = {"transport-belt": .8, "inserter": .9, "assembling-machine-1": 1, "stone-furnace": 1, "small-electric-pole": 1,
       "assembling-machine-2": .55, "electric-furnace": .6, "electric-mining-drill": .65, "chemical-plant": .55, "fast-inserter": .5,
       "substation": .5, "steel-chest": .45, "pipe": .5, "storage-tank": .6, "stone-wall": .7,
       "express-transport-belt": .1, "assembling-machine-3": .12, "lab": .08, "beacon": .08}

# (what, centre, reach, strength), in the model's own pixels
CAUSES = {
    "assembling-machine-1": [
        ("rub", (48, 26, 77), (17, 3, 11), 1.1), ("rub", (48, 26, 19), (17, 3, 11), 1.1),       # work slid over both tables
        ("rub", (48, 30, 48), (24, 3, 20), .9),
        ("rub", (33, 41, 63), (4, 9, 5), .9), ("rub", (63, 41, 63), (4, 9, 5), .9),             # hands steadying work in the window
        ("oil", (85, 64, 48), (6, 22, 13), 1.1), ("oil", (84, 8, 74), (14, 12, 12), .8),        # crankshaft bearing, motor
        ("oil", (80, 4, 66), (16, 2, 18), 1.0), ("oil", (48, 20, 67), (20, 12, 4), .8), ("oil", (52, 4, 88), (24, 2, 7), .7),
        ("dust", (22, 4, 80), (18, 3, 12), .8), ("rust", (18, 76, 30), (12, 2, 9), .9), ("rust", (70, 76, 66), (14, 2, 8), .8)],
    "assembling-machine-2": [
        ("rub", (48, 28, 83), (22, 3, 10), .7), ("rub", (48, 28, 13), (22, 3, 10), .7), ("rub", (48, 32, 48), (25, 3, 19), .7),
        ("oil", (48, 90, 48), (21, 3, 21), .9), ("oil", (74, 90, 48), (14, 3, 17), .8), ("oil", (56, 82, 74), (9, 14, 3), .8),
        ("oil", (48, 24, 72), (18, 9, 3), .6), ("rub", (91, 14, 47), (3, 14, 8), .8), ("rub", (82, 20, 84), (9, 4, 8), .7),
        ("rub", (33, 44, 63), (4, 9, 5), .6), ("rub", (66, 44, 63), (4, 9, 5), .6)],
    "assembling-machine-3": [("rub", (48, 28, 84), (24, 3, 9), .5), ("rub", (48, 28, 12), (24, 3, 9), .5), ("oil", (48, 92, 48), (24, 3, 14), .4)],
    "stone-furnace": [
        ("soot", (32, 38, 55), (15, 24, 7), 1.35), ("soot", (32, 27, 60), (13, 9, 6), 1.1), ("heat", (32, 34, 52), (26, 20, 12), 1.0),
        ("soot", (32, 87, 28), (12, 22, 12), 1.2), ("oil", (32, 8, 62), (13, 5, 5), .9), ("heat", (32, 60, 28), (14, 9, 14), .9),
        ("rust", (50, 40, 54), (8, 12, 4), .8), ("dust", (56, 28, 28), (6, 4, 14), .8), ("rust", (54, 46, 16), (3, 10, 8), .8)],
    "electric-furnace": [
        ("heat", (48, 46, 60), (34, 9, 34), 1.0), ("soot", (48, 50, 58), (20, 5, 20), .9), ("heat", (48, 24, 92), (15, 14, 12), 1.2),
        ("soot", (48, 8, 94), (17, 9, 8), 1.1), ("soot", (48, 4, 94), (20, 3, 14), .45), ("soot", (48, 72, 18), (14, 7, 5), .7),
        ("rust", (82, 8, 20), (14, 7, 3), .7), ("oil", (82, 4, 24), (14, 2, 9), .7), ("dust", (14, 4, 14), (15, 2, 14), .7)],
    "electric-mining-drill": [
        ("dust", (64, 9, 28), (22, 8, 22), .8), ("dust", (48, 8, 54), (30, 3, 34), .8), ("dust", (48, 4, 96), (50, 13, 8), .7),
        ("dust", (4, 6, 50), (5, 16, 48), .8), ("dust", (93, 4, 50), (4, 9, 48), .7),
        ("rub", (64, 10, 7), (8, 4, 8), 1.3), ("rub", (56, 66, 28), (2, 50, 6), .8), ("rub", (72, 66, 28), (2, 50, 6), .8),
        ("oil", (64, 100, 32), (11, 7, 9), .8), ("oil", (64, 8, 70), (16, 4, 13), .8), ("rub", (40, 26, 58), (4, 7, 5), .9),
        ("rub", (38, 14, 80), (3, 5, 4), .8), ("rub", (90, 18, 60), (4, 3, 18), .7)],
    "lab": [("rub", (80, 10, 94), (6, 2, 3), .7), ("heat", (77, 96, 41), (6, 5, 6), .6)],
    "chemical-plant": [
        ("rust", (24, 63, 24), (15, 12, 15), .55), ("oil", (66, 60, 66), (12, 5, 12), .9), ("oil", (66, 50, 86), (6, 17, 4), .9),
        ("oil", (66, 6, 66), (24, 2, 24), .7), ("rust", (48, 18, 80), (9, 7, 7), .8), ("oil", (66, 6, 22), (14, 2, 9), .8),
        ("rub", (40, 14, 25), (3, 12, 7), .8), ("dust", (48, 6, 48), (12, 2, 40), .6), ("rust", (86, 50, 66), (4, 15, 7), .8)],
    "substation": [("oil", (40, 34, 47), (7, 16, 3), .8), ("oil", (42, 4, 54), (14, 2, 9), .7), ("rust", (18, 44, 42), (8, 3, 7), .8), ("rub", (32, 14, 52), (6, 5, 3), .5)],
    "steel-chest": [("rub", (16, 28, 16), (14, 2, 14), .6), ("rub", (16, 22, 28), (5, 5, 3), .8), ("rub", (7, 3, 16), (5, 3, 16), .7), ("rub", (25, 3, 16), (5, 3, 16), .7)],
    "inserter": [
        ("oil", (16, 24, 14), (9, 9, 7), .7), ("rub", (16, 13, -17), (8, 7, 9), 1.1), ("oil", (16, 35, -10), (5, 5, 5), .9), ("oil", (16, 9, 16), (13, 3, 13), .8),
        ("rub", (16, 24, -12), (5, 5, 5), .7)],
    "fast-inserter": [("oil", (16, 24, 14), (8, 7, 6), .5), ("rub", (16, 13, -17), (8, 7, 9), .9), ("oil", (16, 35, -10), (4, 4, 4), .7), ("oil", (16, 8, 16), (13, 2, 13), .6)],
    "storage-tank": [
        ("rust", (48, 40, 92), (10, 26, 3), .5), ("rust", (80, 30, 92), (9, 28, 5), .9), ("rust", (91, 40, 36), (4, 24, 7), .9), ("rust", (91, 44, 62), (4, 18, 5), .7),
        ("rust", (24, 42, 90), (5, 22, 5), .8), ("rust", (48, 64, 48), (31, 2, 31), .35), ("oil", (80, 4, 88), (13, 2, 9), .8), ("oil", (16, 4, 8), (13, 2, 9), .8), ("rub", (41, 14, 94), (5, 12, 3), .7)],
    "beacon": [("dust", (48, 34, 48), (20, 2, 20), .4), ("rub", (68, 16, 80), (4, 6, 2), .5)],
}
ROUND = {"shell", "roof", "roof_centre", "roof_ring", "column", "column_cap", "reactor", "reactor_flange", "drum", "port_stub", "main_cylinder",
         "servo_drive", "neck", "bearing", "conservator", "cable_reel", "auger", "flywheel", "sheave"}
CLEAN = {"glass", "stainless", "porcelain", "firebrick", "graphite", "rubber", "ink", "copper", "timber"}      # no chips, no rust runs
PAINTED = set(FAMILY) | {"charcoal", "safety"}
_VOX, _PART = {}, {}


def _vox(model, box):
    if _PART.get("model") is not model:
        _PART.clear(), _VOX.clear()
        _PART["model"] = model
        for p in model.parts:
            for q in p.boxes:
                _PART[id(q)] = p
    part = _PART[id(box)]
    key = (id(part), box.rot)
    if key not in _VOX:
        _VOX[key] = model._voxels(part, box.rot)
    return _VOX[key]


def stained(t, s):
    m = kind(t[0]) + "_" + s
    return (m, t[1]) if m in BASE else t


def tone(m, d=0):
    return m, max(0, min(PALETTE.tones(m) - 1, BASE[m] + d))


def finish(f, d, pos, model, box):
    if box.glow:
        return
    name = model.name
    if name == "stone-wall":
        return wall(f, d, pos, box)
    tiled = name in ("transport-belt", "express-transport-belt", "pipe")
    P = 32 if tiled else 256
    age, side, up = AGE[name], d in SIDES, d == "up"
    vox, n = _vox(model, box), DIRS[d][0]
    W, H = f.w, f.h
    p0, px, py = pos(0, 0), pos(1, 0), pos(0, 1)
    du, dv = [b - a for a, b in zip(p0, px)], [b - a for a, b in zip(p0, py)]
    role = getattr(box, "name", "")
    big = W >= 6 and H >= 6

    def at(i, j, k=0):
        return p0[0] + du[0] * i + dv[0] * j + n[0] * k, p0[1] + du[1] * i + dv[1] * j + n[1] * k, p0[2] + du[2] * i + dv[2] * j + n[2] * k

    ua = 0 if d in ("north", "south") or not side else 2
    plane = p0[2 if d in ("north", "south") else 0 if side else 1] if not tiled else 0
    ka = plane * 17 + (0 if ua == 0 else 91)

    # ---- shade: what stands over and beside each texel -----------------------------------
    S = [[0.] * W for _ in range(H)]
    dry = [[False] * W for _ in range(H)]
    if side and not box.rot:
        for i in range(W):
            for k, reach, deep in ((1, 9, 1.3), (4, 16, 1.0), (10, 30, .7)):
                last = None
                x, ytop, z = at(i, 0, k)
                for y in range(ytop + reach, ytop - H, -1):
                    if (x, y, z) in vox:
                        last = y
                    elif last is not None and y <= ytop:
                        q = last - y
                        if q <= reach:
                            S[ytop - y][i] -= deep * (1 - q / (reach + 1))
                            if k <= 4:
                                dry[ytop - y][i] = True
                        elif q <= reach * 2 and k == 4:
                            dry[ytop - y][i] = True
    for j in range(H):
        for i in range(W):
            if box.rot:
                continue
            s = 0
            for a, b in ((1, 0), (-1, 0)) + (((0, 1), (0, -1)) if not side else ()):
                for t in (1, 2, 4, 6):
                    if at(i + a * t, j + b * t, 1) in vox:
                        s -= .9 * (1 - (t - 1) / 7)
                        break
            if side:                                    # the joint with whatever it stands on
                for t in (1, 2, 3):
                    x, y, z = at(i, j, 1)
                    if (x, y - t, z) in vox:
                        s -= .8 * (1 - (t - 1) / 3)
                        break
                y = at(i, j)[1]
                if y < 14 and not tiled:
                    s -= .7 * (1 - y / 14)
            elif up:
                x, y, z = at(i, j, 1)
                for t in (3, 7, 12, 18, 26, 34):
                    if (x, y + t, z) in vox:
                        s -= 1.2 * (1 - t / 60)
                        dry[j][i] = True
                        break
                else:
                    s += .1
            else:
                s -= 1.2
            S[j][i] += s

    # ---- free edges -------------------------------------------------------------------------
    free = {}
    if (big or role in ("skid", "table", "lid", "crossarm", "runner")) and role not in ROUND and d != "down":
        for i in range(W):
            for key, a, b, j in (("t", 0, -1, 0), ("b", 0, 1, H - 1)):
                q = at(i, j)
                e = tuple(q[k] + du[k] * a + dv[k] * b for k in range(3))
                if e not in vox and tuple(e[k] + n[k] for k in range(3)) not in vox:
                    free[key, i] = True
        for j in range(H):
            for key, a, b, i in (("l", -1, 0, 0), ("r", 1, 0, W - 1)):
                q = at(i, j)
                e = tuple(q[k] + du[k] * a + dv[k] * b for k in range(3))
                if e not in vox and tuple(e[k] + n[k] for k in range(3)) not in vox:
                    free[key, j] = True

    causes = CAUSES.get(name, ())
    g0 = [row[:] for row in f.px]                       # as painted, for finding bolts and seams
    for j in range(H):
        for i in range(W):
            t = f.px[j][i]
            if not t or len(t) > 2:
                continue
            x, y, z = at(i, j)
            a = x if ua == 0 else z
            b = z if not side else y
            u, v = a + ka, b + plane * 5
            m = kind(t[0])
            fine, mid = N(3, u, v, P), N(8, u, v, P)
            s = S[j][i]
            lift = 0
            # sun
            if m in FAMILY and t[0] == m and not dry[j][i] and age > .2:
                want = (.62 if up else .30 if d in ("south", "east") else .16) * min(1, age + .25) + (.08 if y > 50 else 0)
                if N(48, u, v, P) * .8 + mid * .2 < want * .9:
                    t = stained(t, "f")
            # chips along free edges: undercoat at the rim of the chip, metal in the middle
            depth = 0
            if (m in PAINTED or m in ("cast", "concrete", "alu", "galv")) and free:
                at_hand = 0 if tiled and (a in (0, 31)) else 1.5 if y < 9 else 1.25 if 16 <= y <= 36 else .75
                c = .24 * (age if age > .15 else age / 3) * at_hand * (.6 if name in ("inserter", "fast-inserter") else 1) * (.5 if m in ("alu", "galv", "concrete") else 1)
                for key, k, along, w in (("t", j, i, 1), ("b", H - 1 - j, i, .8), ("l", i, j, 1), ("r", W - 1 - i, j, 1)):
                    if k < 4 and free.get((key, along)):
                        q = N(9, (a if key in "tb" else b) + 37 * (key in "lr"), ka * 3 + 11 * ord(key), P) + (fine - .5) * .15
                        if c and q > 1 - c * w:
                            depth = max(depth, (q - 1 + c * w) / (c * w) * 3.6 - k)
            if age < .1:
                depth = 0
            if m in PAINTED and age > .3 and big and depth <= 0 and N(7, u + 71, v + 13, P) > 1 - .007 * age * (1.6 if y < 40 else .8):
                depth = .5                              # a knock in the middle of a sheet
            chipped = False
            if depth > 0:
                chipped = True
                if m in ("concrete",):
                    t = tone(m, 1 if depth > 1 else -1)
                elif m in ("cast", "alu", "galv"):
                    lift += 1
                elif depth > .9:
                    t = tone("rust", -1 if fine < .4 else 0) if age > .3 and N(9, u, v + 50, P) < .55 * age else tone("steel", -1 if fine < .5 else 0)
                elif m in ("charcoal", "safety"):
                    t = (t[0], t[1] + 1) if m == "charcoal" else tone("steel", -1)
                else:
                    t = tone("undercoat" if m in ("oxide", "white", "radome") or age < .3 else "primer", fine > .5)
            # dust and splashed dirt
            if age > .2 and not chipped:
                if side and y < 9 and not tiled and N(5, u, v, P) < (.55 - y * .06) * age and t[0] == m:
                    t = stained(t, "d")
                elif up and not tiled and N(11, u + 31, v, P) < .16 * age * (2.2 if s < -.3 else 1) and m not in ("steel",):
                    t = stained(t, "d")
            # rust at the foot of a plate, and where water stands
            if m not in CLEAN and m not in ("concrete", "stone") and age > .2:
                if side and big and not tiled and H - 1 - j < 5 and m not in ("alu", "galv", "steel"):
                    r = N(7, u + 13, plane, P) + (fine - .5) * .3 - (H - 1 - j) * .07
                    if r > 1 - .17 * age:
                        t = stained(t, "r") if r < 1 - .06 * age or m == "cast" else tone("rust", -1 if fine < .5 else 0)
                elif up and big and not tiled and not dry[j][i]:
                    r = N(13, u + 5, v + 77, P) * .8 + fine * .2 + (.1 if s < 0 else 0)
                    if r > 1 - .06 * age * (1 if m in PAINTED else .5):
                        t = stained(t, "r") if r < 1 - .018 * age else tone("rust", 0 if fine < .5 else -1)
            # what is particular to this machine
            for what, c, r, k in causes:
                e = 1 - (((x + .5 - c[0]) / r[0]) ** 2 + ((y + .5 - c[1]) / r[1]) ** 2 + ((z + .5 - c[2]) / r[2]) ** 2) ** .5
                if e <= 0:
                    continue
                if side and what in ("oil", "rust") and r[1] >= 9:
                    # it starts at the top of its reach and runs down, each trickle its own length
                    e = 1 - max(abs(x + .5 - c[0]) / r[0], abs(z + .5 - c[2]) / r[2])
                    fall = (c[1] + r[1] - y) / (2 * r[1])
                    e = min(1, .35 + e) * k * 1.1 - fall * (.2 + 1.7 * N(2, u * 1.3 + 7, 11, P)) - .3 * (N(2, u + 3, 5, P) > .7)
                    if e > (.62 if what == "rust" else .7):
                        t = tone("rust", -(fine < .5)) if what == "rust" else tone("grime", fine > .6)
                    elif e > .28:
                        t = stained(t, "r" if what == "rust" else "o")
                    continue
                e = min(1.2, e * 1.5) * k + (N(5, u * 2 if what == "oil" and side else u, v if not (what in ("oil", "rust") and side) else v // 4, P) - .5) * .7
                m = kind(t[0])
                if what in ("oil", "soot"):
                    if e > (1.05 if what == "soot" else .85):
                        t = tone("grime", (fine > .6) - (e > 1.35))
                    elif e > .3:
                        t = stained(t, "o")
                elif what == "heat":
                    if e > .3:
                        t = stained(t, "h")
                        lift -= e > .8
                elif what == "dust":
                    if e > .8:
                        t = tone("dust", -1 - (fine < .4))
                    elif e > .25:
                        t = stained(t, "d")
                elif what == "rust":
                    if e > .75:
                        t = tone("rust", -(fine < .5))
                    elif e > .3:
                        t = stained(t, "r")
                elif what == "rub":
                    if m in PAINTED or m in ("cast", "primer", "undercoat"):
                        if e > .6:
                            t = tone("steel", (fine > .7) - 0)
                        elif e > .35 and m in FAMILY:
                            t = tone("primer" if age > .3 and m != "oxide" else "undercoat")
                    elif e > .3:
                        lift += 1 + (e > .8)
            q = s + lift + .5 + (N(3, u + 9, v, P) - .5) * .4
            t = t[0], max(0, min(PALETTE.tones(t[0]) - 1, t[1] + int(q // 1)))
            f.px[j][i] = t
    if side and age > .2 and big and not box.rot:
        runs(f, g0, d, at, ua, plane, age, dry, role)


def runs(f, g0, d, at, ua, plane, age, dry, role):
    """Rust that starts at a bolt, a seam or a wet top edge and runs down, thinning out."""
    seed = plane * 3 + ua
    for i in range(f.w):
        a = at(i, 0)[ua]
        j = 0
        while j < f.h - 3:
            t, below = g0[j][i], g0[j + 1][i]
            if not t or not below or len(below) > 2 or kind(below[0]) in CLEAN | {"concrete", "stone", "steel", "stencil", "cast"}:
                j += 1
                continue
            m = kind(t[0])
            bolt = m == "steel" and kind(below[0]) in PAINTED
            seam = t[1] <= BASE[t[0]] - 2 and below[1] >= BASE[below[0]] - 1
            top = j == 0 and not dry[0][i]
            odds = (.22 if bolt else .05 if top else .035 if seam else 0) * age * (.6 if kind(below[0]) in ("alu", "galv") else 1) * (.35 if dry[j][i] else 1)
            if odds and hash_(a, j, seed, 21) % 1000 < odds * 1000:
                L = int((5 + hash_(a, j, seed, 5) % 22) * (.5 + age * .6))
                for k in range(1, L):
                    y = j + k
                    q = f.get(i, y)
                    if y >= f.h or not q or len(q) > 2:
                        break
                    if kind(q[0]) in ("rust", "grime", "steel"):
                        continue
                    if k < 2 + L // 6:
                        f.px[y][i] = tone("rust", -1 if k > 2 else 0)
                    elif k < L * .7 or hash_(a, y, 3) % 3:
                        f.px[y][i] = stained(q, "r")
                    if k < L // 2 and hash_(a, j, 8) % 2:
                        q = f.get(i + 1, y)
                        if q and len(q) == 2 and kind(q[0]) not in ("rust", "grime", "steel", "stencil"):
                            f.px[y][i + 1] = stained(q, "r")
                j += 6
            j += 1


def wall(f, d, pos, box):
    """A poured blast wall, one piece through every joint: everything is placed
    by position in the tile, so runs and corners line up."""
    side = d in SIDES
    for j in range(f.h):
        for i in range(f.w):
            x, y, z = pos(i, j)
            a, b = (x if d in ("north", "south") else z), y
            if not side:
                a, b = x, z
            v = N(3, a, b * 2, 32)                      # fine grain only: a broad stain would repeat every tile
            s = (1 if v > .95 else -1 if v < .06 else 0) + (0 if side else 1)
            if side:
                if y > 6:
                    if y in (17, 28):
                        s -= 1 if N(5, a, y, 32) > .25 else 0           # pour lines
                    elif y in (16, 27) and N(5, a, y + 3, 32) > .55:
                        s += 1
                    if a % 16 in (7, 8) and y in (12, 13, 23, 24, 34, 35):
                        s = -3 if a % 16 == 7 and y % 11 == 2 else -2    # tie holes, 1 m apart
                    drip = N(3, a, 7, 32)
                    if y > 39 - max(0, drip - .4) * 14:
                        s -= 1                                          # water off the top edge
                    if y < 8 + N(8, a, 3, 32) * 3:
                        s -= 1
                else:
                    s -= 1 + (y < 2)
            f.px[j][i] = tone("concrete", s)
            if side and a % 16 == 7 and 12 > y > 7 and a > 16:
                f.px[j][i] = stained(f.px[j][i], "r")                    # one tie bolt was left in
            elif side and y < 4 and N(6, a, y, 32) < .4 or (not side and y > 20 and N(4, a, b, 32) < .07):
                f.px[j][i] = stained(f.px[j][i], "d")
