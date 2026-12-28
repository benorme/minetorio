"""Track: the approved straight, cut into rails, sleepers and ballast and laid along a line.

    python3 art/field/build.py            writes track.json and textures/block/track/track.png
    python3 art/field/build.py --check    lays every piece from those two and compares it with the approved models

TRACK.md is the same rule in words. The first half of this file works out the line and
cuts the stock; `export` puts all that into numbers. The second half, from `mesh` on, is
what the game does: it reads the export only, and has no curve, no trigonometry and no
search in it. A piece is made once for each kind, turn and height, 52 in all, and from
then on only moved: rails always lie on whole tiles, so an offset is all that is left.

Pixels, 32 to a tile, x east, y up, z south, from the piece's position. `s` runs along
the line from its first end. Directions are sixteenths of a turn, clockwise from north."""
import math
from bisect import bisect
from kit.paint import Face
from machines import rail as M
from palette import PALETTE

TILE, RAISED, BAY = 32, M.H, 16                     # raised track; rows of texture to one sleeper
HEADINGS = (0, math.degrees(math.atan(.5)), 45, 90 - math.degrees(math.atan(.5)))
HANDLE = (.24, .43)                                 # of the distance between the ends: at an even direction, at an odd one
SIDE = {"up": "up", "down": "down", "west": "left", "east": "right", "north": "ahead", "south": "behind"}
STEPS = 40                                          # of the table that trains follow
NEAR = 9                                            # px: sleepers this near a straighter line are that line's to carry

# name, the core's number for the kind, the direction it is listed at, first end (tiles, and direction out of the piece), second end
ROWS = [("straight", 0, 0, (0, 1, 8), (0, -1, 0)), ("diagonal", 0, 2, (-1, 1, 10), (1, -1, 2)),
        ("half-diagonal", 1, 0, (1, 2, 7), (-1, -2, 15)), ("half-diagonal", 1, 2, (-1, 2, 9), (1, -2, 1)),
        ("curve-a", 2, 0, (0, 2, 8), (-1, -3, 15)), ("curve-a", 2, 2, (0, 2, 8), (1, -3, 1)),
        ("curve-b", 3, 0, (1, 2, 7), (-2, -2, 14)), ("curve-b", 3, 2, (-1, 2, 9), (2, -2, 2)),
        ("ramp", 4, 0, (0, 8, 8), (0, -8, 0))]
STRAIGHTER = ("straight", "diagonal", "half-diagonal", "curve-b", "curve-a")       # of two that share an end, the earlier one is laid whole
# Where tracks lie over each other no two may share a plane, or they flicker. In 64ths of a pixel down: of a kind, and for its other hand and each quarter turn
LEVEL = {"straight": (0, 0, 4), "diagonal": (8, 0, 4), "half-diagonal": (16, 4, 2), "curve-a": (24, 8, 2), "curve-b": (40, 8, 2)}
RAILS_TOO = 7                                       # rails go down by a seventh of it: more, and one shows its side beside the other in a turnout. Odd, or ODD_PLACE lands on another level
ODD_PLACE = 1 / 64                                  # two curves alike in all this, side by side in a yard: one lies this much lower, by its place
APART, CLEAR = 1 / 64, 1                            # px: what `flat_faces_apart` holds the rule to: between two pieces; from the ground
BANDS = {"straight": [("straight", 0, 64)], "diagonal": [("diagonal", 0, 96)], "half-diagonal": [("half", 0, 144)],
         "curve": [("straight", 0, 32), ("straight", 32, 64), ("straight", 0, 32), ("straight", 32, 64), ("last", 0, 32)]}


# ---- the line --------------------------------------------------------------------------
def heading(d):
    """Degrees clockwise from north. An odd direction is that of a half diagonal, 1 across to 2 along; not 22.5."""
    return 90 * (d // 4) + HEADINGS[d % 4]


class Line:
    """The cubic between two ends, by distance along it."""

    def __init__(self, a, b, n=2048):
        (ax, az), (bx, bz) = ([v * TILE for v in e[:2]] for e in (a, b))
        far = math.dist((ax, az), (bx, bz))
        p = [(ax, az)]
        for (x, z), d in (((ax, az), a[2]), ((bx, bz), b[2])):          # directions point out of the piece, handles into it
            h, r = math.radians(heading(d)), far * HANDLE[d % 2]
            p.append((x - math.sin(h) * r, z + math.cos(h) * r))
        self.p = (*p, (bx, bz))
        self.on = [0.0]
        for i in range(n):
            self.on.append(self.on[-1] + math.dist(self.point(i / n), self.point((i + 1) / n)))
        self.length = self.on[-1]

    def point(self, t):
        u = 1 - t
        return tuple(u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d for a, b, c, d in zip(*self.p))

    def at(self, s):
        """x, z and heading in degrees."""
        n = len(self.on) - 1
        i = min(max(bisect(self.on, s) - 1, 0), n - 1)
        t = min(max((i + (s - self.on[i]) / (self.on[i + 1] - self.on[i])) / n, 0), 1)
        u = 1 - t
        dx, dz = (u * u * (b - a) + 2 * u * t * (c - b) + t * t * (d - c) for a, b, c, d in zip(*self.p))
        return (*self.point(t), math.degrees(math.atan2(dx, -dz)) % 360)


def ramp_height(s):
    """Height and grade at s, measured on the level: four tiles of easing, eight at one in four, four of easing."""
    return M.ramp_y(s)


def ramp_line():
    """STEPS + 1 points at even distances along the slope: x, y, z, heading, grade."""
    n = 5120
    on = [0.0]
    for i in range(n):
        on.append(on[-1] + math.hypot(512 / n, ramp_height((i + 1) * 512 / n)[0] - ramp_height(i * 512 / n)[0]))
    out = []
    for k in range(STEPS + 1):
        want = on[-1] * k / STEPS
        i = min(max(bisect(on, want) - 1, 0), n - 1)
        s = (i + (want - on[i]) / (on[i + 1] - on[i])) * 512 / n
        y, g = ramp_height(s)
        out.append([0, y, 256 - s, 0, g])
    return on[-1], out


def turned(x, z, q):
    for _ in range(q):
        x, z = -z, x
    return x, z


def lowered(row, q):
    """How far all but the rails of a piece goes down, turned q quarters."""
    base, hand, turn = LEVEL[row[0]]
    return (base + hand * (row[1] > 0 and row[2] == 2) + turn * q) / 64


def odd_place(name, x, z):
    """Whether a piece at tile x, z is one of those that lie ODD_PLACE lower."""
    return name.startswith("curve") and ((x >> 2) + (z >> 1)) & 1 == 1


def left_out(row, end):
    """How many sleepers, counted from this end, a piece leaves to a straighter one that leaves the same end the same way:
    {that kind: count}. Two of one kind are mirrored twins; there the one listed at direction 0 is laid whole."""
    name, _, _, *ends = row
    me, mine = Line(*ends), ends[end]
    n = round(me.length / BAY)
    out = {}
    for other in ROWS[:-1]:
        if STRAIGHTER.index(other[0]) > STRAIGHTER.index(name) or other[0] == name and row[2] == 0 or other is row:
            continue
        for q in range(4):
            for e in (3, 4):
                x, z = turned(*other[e][:2], q)
                if (other[e][2] + 4 * q) % 16 != mine[2]:
                    continue
                o = Line(*other[3:])
                pts = [o.point(i / 400) for i in range(401)]
                if "-" not in other[0] or other[0] == "half-diagonal":          # a straight one goes on in its neighbour
                    (ax, az), (bx, bz) = pts[0], pts[-1]
                    pts = [(ax + (bx - ax) * i / 100, az + (bz - az) * i / 100) for i in range(-300, 401)]
                pts = [turned(*p, q) for p in pts]
                pts = [(a + (mine[0] - x) * TILE, b + (mine[1] - z) * TILE) for a, b in pts]
                k = 0
                while k < n:
                    s = (k + .5) * me.length / n
                    p = me.at(s if end == 0 else me.length - s)[:2]
                    if min(math.dist(p, w) for w in pts) >= NEAR:
                        break
                    k += 1
                if k and k < n:
                    out[other[0]] = k
    return out


# ---- the stock ---------------------------------------------------------------------------
def rows_of(band):
    """For each row of a band: the row of the approved rail, and that of ballast and deck."""
    roll = lambda a, b: [(i + 32) % 64 for i in range(a, b)]                            # noqa: E731  `r` in the design's notes: its fishplate lies at the ends
    whole, bed = [*range(64)], [*range(48)]
    rails, beds = {"straight": (whole, whole), "last": (roll(16, 48), whole[:32]), "diagonal": (roll(16, 64) + roll(0, 48), bed * 2),
                   "half": (roll(8, 56) + whole[8:56] + roll(8, 56), bed * 3)}[band]
    return list(zip(rails, beds))


def strips():
    """The cross-section: (group, name, side, from, to, face, is it rail). `from` and `to` are across and up, in the order of the face's columns."""
    s, d, out = M.stock(), M.deck_stock(), []

    def put(group, name, faces, u, v, sides, rail=False, up=0):
        (x0, x1), (y0, y1) = u, (v[0] + up, v[1] + up)
        for side in sides:
            a, b = {"up": ((x0, y1), (x1, y1)), "down": ((x0, y0), (x1, y0)), "west": ((x0, y1), (x0, y0)), "east": ((x1, y1), (x1, y0))}[side]
            out.append((group, name, SIDE[side], a, b, faces[side], rail))
    put("ground", "ballast", s["ballast"], (-30, 30), (0, 2), ("up",))
    for i, (a, b) in enumerate(M.SECT):
        put("rails", "foot", s["foot"][i], (a - 2, b + 2), (5, 6), ("up",), True)
        put("rails", "head", s["rail"][i], (a, b), (5, 11), ("up", "west", "east"), True)
    for name, sects in M.SECTS.items():
        for u, faces in zip(sects, d[name]):
            put("raised", name, faces, u, M.LEVEL[name], [k for k in ("up", "down", "west", "east") if k in faces and (name, k) != ("edge", "down")])
    return out


def texel(face, side, c, row):
    """Column c of a face at a distance `row` from the first end."""
    px = face.px
    return px[63 - row][c] if side == "up" else px[row][c] if side == "down" else px[c][63 - row] if side == "left" else px[c][row]


def put(sheet, u, v, w, h, fn):
    """Draw fn(column, row) at u, v, with its edge texels once more round it, so that mips do not bleed."""
    for j in range(-1, h + 1):
        for i in range(-1, w + 1):
            sheet.set(u + i, v + j, fn(min(max(i, 0), w - 1), min(max(j, 0), h - 1)))


def r(v, n=4):
    v = round(v, n)
    return int(v) if v == int(v) else v


_made = []


def export():
    """(track.json as a dict, the texture)"""
    if _made:
        return _made[0]
    bands, y = {}, 0
    for b in ("straight", "last", "diagonal", "half"):
        bands[b] = y + 1
        y += len(rows_of(b)) + 2
    sheet = Face(512, (y + 15) // 16 * 16, pal=PALETTE)
    x, section = 0, {"ground": [], "rails": [], "raised": []}
    for group, name, side, a, b, face, rail in strips():
        w = abs(a[0] - b[0]) + abs(a[1] - b[1])
        for band, v in bands.items():
            rows = rows_of(band)
            put(sheet, x + 1, v, w, len(rows), lambda i, j: texel(face, side, i, rows[j][not rail]))
        section[group].append({"name": name, "side": side, "from": list(a), "to": list(b), "u": [x + 1, x + 1 + w], "far": (name, side) in (("ballast", "up"), ("head", "up"))})
        x += w + 2
    # beside the strips: the four sleepers, one above the other, and the ends of rails and girders
    stock, sleeper = M.stock(), []
    for i in range(4):
        for d, u, v, w, h, c in (("up", 1, 1, 50, 10, ((-25, 5, 5), (-25, 5, -5), (25, 5, -5), (25, 5, 5))),
                                 ("south", 1, 13, 50, 4, ((-25, 5, -5), (-25, 1, -5), (25, 1, -5), (25, 5, -5))),
                                 ("north", 1, 19, 50, 4, ((25, 5, 5), (25, 1, 5), (-25, 1, 5), (-25, 5, 5))),
                                 ("west", 1, 25, 10, 4, ((-25, 5, 5), (-25, 1, 5), (-25, 1, -5), (-25, 5, -5))),
                                 ("east", 13, 25, 10, 4, ((25, 5, -5), (25, 1, -5), (25, 1, 5), (25, 5, 5)))):
            u, v, f = u + x, v + 30 * i, stock["sleepers"][3 - i][d]
            put(sheet, u, v, w, h, lambda a, b: f.px[b][a])
            if i == 0:                              # on raised track a kerb hides the sleepers' ends
                sleeper.append({"side": SIDE[d], "at": [list(p) for p in c], "uv": [[u, v], [u, v + h], [u + w, v + h], [u + w, v]], "ground_only": d in ("west", "east"), "far": d == "up"})
    ends, v = {"rails": [], "raised": []}, 121
    for group, faces, across, up in [("rails", stock["rail"][i], M.SECT[i], (5, 11)) for i in (0, 1)] + \
                                    [("raised", M.deck_stock()["girder"][i], M.GIRDER[i], M.LEVEL["girder"]) for i in (0, 1)]:
        w, h, u = across[1] - across[0], up[1] - up[0], x + 1
        for d, (a, b) in (("south", across), ("north", across[::-1])):
            put(sheet, u, v, w, h, lambda a, b: faces[d].px[b][a])
            ends[group].append({"side": SIDE[d], "at": [[a, up[1], 0], [a, up[0], 0], [b, up[0], 0], [b, up[1], 0]], "uv": [[u, v], [u, v + h], [u + w, v + h], [u + w, v]]})
            u += w + 2
        v += h + 2
    pieces = []
    for row in ROWS:
        name, kind, turn, a, b = row
        e = {"name": name, "kind": kind, "direction": turn, "ends": [list(a), list(b)], "turns": 2 if kind < 2 else 4}
        if name == "ramp":
            length, pts = ramp_line()
            e.update(length=r(length), model="throughput:rail-ramp", line=[[r(v, 5) for v in p] for p in pts])
            pieces.append(e)
            continue
        line = Line(a, b)
        n = round(line.length / BAY)
        runs = BANDS[name.partition("-")[0] if name.startswith("curve") else name]

        def spot(s):
            x, z, h = line.at(s)
            return [r(x), r(z), r(math.cos(math.radians(h)), 7), r(math.sin(math.radians(h)), 7)]
        e.update(length=r(line.length), lower=[r(lowered(row, q), 6) for q in range(e["turns"])],
                 cuts=[spot(line.length * i / len(runs)) for i in range(len(runs) + 1)],
                 rows=[[bands[k] + v0, bands[k] + v1] for k, v0, v1 in runs],
                 sleepers=[spot((i + .5) * line.length / n) for i in range(n)],
                 left_out=[left_out(row, 0), left_out(row, 1)],
                 line=[[r(x), 0, r(z), r(h, 5), 0] for x, z, h in (line.at(line.length * i / STEPS) for i in range(STEPS + 1))])
        pieces.append(e)
    out = {"format": 1, "pixels_per_tile": TILE, "raised": RAISED, "rails_lower": round(1 / RAILS_TOO, 6), "odd_place_lower": ODD_PLACE, "texture": "throughput:block/track/track", "texture_size": [sheet.w, sheet.h],
           "section": section, "sleeper": sleeper, "sleeper_versions": [[0, 30 * i] for i in range(4)],
           "ends": ends, "pieces": pieces}
    _made.append((out, sheet))
    return _made[0]


# ---- what the game does with it ------------------------------------------------------------
def ahead(p):
    """Along the line at a spot [x, z, right x, right z]."""
    return p[3], -p[2]


def strip_quad(c, near, far, rows, y):
    """A strip of the cross-section between two spots. Corners from the top left, against the clock, as seen from outside;
    `rows` are the texture's at the near and at the far end."""
    (x0, y0), (x1, y1), (u0, u1), (v0, v1) = c["from"], c["to"], c["u"], rows

    def at(p, x, h):
        return p[0] + x * p[2], y + h, p[1] + x * p[3]
    a, b, d, e = at(near, x0, y0), at(near, x1, y1), at(far, x0, y0), at(far, x1, y1)
    if c["side"] in ("up", "left"):
        return c["side"], [d, a, b, e] if c["side"] == "up" else [d, e, b, a], [(u0, v1), (u0, v0), (u1, v0), (u1, v1)] if c["side"] == "up" else [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
    return c["side"], [a, d, e, b] if c["side"] == "down" else [a, b, e, d], [(u0, v0), (u0, v1), (u1, v1), (u1, v0)] if c["side"] == "down" else [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def set_down(q, p, y, move=(0, 0)):
    """A quad given across, up and along, put at a spot."""
    f = ahead(p)
    return q["side"], [(p[0] + a * p[2] + c * f[0], y + b, p[1] + a * p[3] + c * f[1]) for a, b, c in q["at"]], [(u + move[0], v + move[1]) for u, v in q["uv"]]


def mesh(track, piece, turns, raised):
    """One kind of piece, once. `turns`: quarters clockwise. Quads are (side, four corners, four texels), counted from the
    piece's position: {"steel": .., "bed": .., "sleepers": one list each, from the first end, "ends": [first, last]}.
    To lay a piece: steel and bed; the sleepers but those left out at either end, which are always the outermost; and an
    end only where no other track joins it."""
    def spot(p):
        (x, z), (a, b) = turned(p[0], p[1], turns), turned(p[2], p[3], turns)
        return x, z, a, b
    y = track["raised"] if raised else 0
    down = piece["lower"][turns % piece["turns"]]   # where tracks lie over each other, no two may share a plane
    low, y = y - down, y - down * track["rails_lower"]
    cuts, cross = [spot(p) for p in piece["cuts"]], track["section"]

    def run(group, y):
        return [strip_quad(c, cuts[i], cuts[i + 1], rows, y) for i, rows in enumerate(piece["rows"]) for c in cross[group]]
    out = {"steel": run("rails", y) + (run("raised", low) if raised else []), "bed": [] if raised else run("ground", low), "sleepers": [], "ends": []}
    for i, p in enumerate(piece["sleepers"]):
        out["sleepers"].append([set_down(q, spot(p), low, track["sleeper_versions"][i % 4]) for q in track["sleeper"] if not (raised and q["ground_only"])])
    for p, side in ((cuts[0], "behind"), (cuts[-1], "ahead")):
        out["ends"].append([set_down(q, p, h) for group, h in (("rails", y), ("raised", low))[:1 + raised] for q in track["ends"][group] if q["side"] == side])
    return out


def find(track):
    """{(direction out of one end, out of the other): (piece, turns)}; the ramp by its foot, then its head, as "ramp"."""
    out = {}
    for piece in track["pieces"]:
        for q in range(piece["turns"]):
            a, b = ((e[2] + 4 * q) % 16 for e in piece["ends"])
            if piece["name"] == "ramp":
                out["ramp", a, b] = piece, q
            else:
                out[a, b] = piece, q
                out.setdefault((b, a), (piece, q))
    return out


def far(track):
    """The export with only what is left of ground track far away, for a second set of meshes."""
    return {**track, "section": {k: [c for c in v if c["far"]] for k, v in track["section"].items()}, "sleeper": [q for q in track["sleeper"] if q["far"]]}


def all_of(m, front=0, back=0, ends=(False, False)):
    """The quads of a mesh as it lies: `front` and `back` sleepers left out, `ends` that nothing joins."""
    s = m["sleepers"]
    return m["steel"] + m["bed"] + [q for x in s[front:len(s) - back] for q in x] + [q for e, on in zip(m["ends"], ends) if on for q in e]


def counts(track):
    """Quads of every kind of piece and to a tile of its length; `ends` more where nothing joins; `far`, for ground track, of the version for a distance."""
    out = {}
    for piece in track["pieces"][:-1]:
        for up in (False, True) if piece["direction"] == 0 or piece["name"] == "diagonal" else ():
            m, tiles = mesh(track, piece, 0, up), piece["length"] / track["pixels_per_tile"]
            n = len(all_of(m))
            e = out[("raised " if up else "") + piece["name"]] = {"quads": n, "a_tile": r(n / tiles, 1), "ends": sum(map(len, m["ends"]))}
            if not up:
                n = len(all_of(mesh(far(track), piece, 0, False)))
                e.update(far=n, far_a_tile=r(n / tiles, 1))
    return out


def flat_faces_apart(track):
    """Faults: a level face of one piece of track that lies in, or nearly in, the plane of another's, or near the ground.
    Any two pieces may lie over each other, so every two are held against each other; rails only with rails, as they are
    never level with anything else."""
    def levels(m, drop):
        out = {}
        for group, qs in (("rails", m["steel"][:8 * runs]), ("deck", m["steel"][8 * runs:] + m["bed"] + m["sleepers"][0])):
            for side, pos, _ in qs:
                if side in ("up", "down"):
                    out.setdefault(group, set()).add(round(pos[0][1] - drop, 6))
        return out
    faults, seen = [], []
    for raised in (False, True):
        for piece in track["pieces"][:-1]:
            runs = len(piece["rows"])
            for q in range(piece["turns"]):
                for drop in (0, track["odd_place_lower"])[:1 + piece["name"].startswith("curve")]:
                    who = "%s%s/%d turned %d%s" % ("raised " * raised, piece["name"], piece["direction"], q, " at an odd place" * (drop > 0))
                    at = levels(mesh(track, piece, q, raised), drop)
                    if min(min(v) for v in at.values()) < CLEAR:
                        faults.append("%s: a level face %.3f px from the ground" % (who, min(min(v) for v in at.values())))
                    for other, there in seen:
                        for group, least in (("deck", APART), ("rails", APART / RAILS_TOO)):
                            near = min(abs(a - b) for a in at[group] for b in there[group])
                            if near < least - 1e-5:
                                faults.append("%s and %s: %s %.4f px apart" % (other, who, group, near))
                    seen.append((who, at))
    return faults


# ---- against the approved models --------------------------------------------------------------
APPROVED = {"straight": "straight-rail", "diagonal": "diagonal-rail", "half-diagonal": "half-diagonal-rail", "curve-a": "curved-rail-a", "curve-b": "curved-rail-b"}


def cut(image, uv):
    """The texels between four corners, the way up they are seen, and whether any is there."""
    (a, b), (c, d), _, (e, f) = uv
    w, h = abs(e - a) + abs(f - b), abs(c - a) + abs(d - b)
    im = image.transform((w, h), 0, ((e - a) / w, (c - a) / h, a, (f - b) / w, (d - b) / h, b), 0)
    return im.size, im.tobytes()


def wrong(track, texture, folder):
    """What an approved model has and the rule does not, and the other way round. Returns (faults, by piece how far a
    corner of a rail or of the deck lies from its approved place, across the line and along it). The models are boxes of
    whole pixels, up to one longer than their stretch of line, so along it they may differ by that; and square, where here
    they are cut to the bend, which moves a corner the more the farther out it is. `folder`: the design's models."""
    import json
    from PIL import Image
    from kit.model import quad
    faults, apart = [], {}
    for piece in track["pieces"][:-1]:
        if piece["direction"] == 2 and piece["name"] != "diagonal":
            continue                                # the approved models are for one hand
        for up in (False, True):
            name = ("elevated-" if up else "") + APPROVED[piece["name"]]
            j = json.loads((folder / (name + ".json")).read_text())
            im = Image.open(folder / (name + ".png")).convert("RGBA")
            w, h = (v * 16 for v in j["footprint"])
            m, bends = mesh(track, {**piece, "lower": [0] * 4}, 0, up), len(piece["rows"]) > 1            # the models lie where no other track crosses
            same = piece["name"] == "straight"      # on the ground every texel of it must be; the other models fill their rails up with other plain rows
            turn = max(math.tan(math.asin(abs(a[2] * b[3] - a[3] * b[2])) / 2) for a, b in zip(piece["cuts"], piece["cuts"][1:]))      # of half a bend

            def out(p):
                return min(math.dist((p[0], p[2]), c[:2]) for c in piece["cuts"])
            for shape in range(4) if bends else (0,):
                theirs = []
                for p in j["parts"]:
                    for b in p["boxes"] if shape in p.get("shapes", (shape,)) else ():
                        for d in b["faces"]:
                            pos, uv = quad(b, d)
                            theirs.append(([(x - w, y, z - h) for x, y, z in pos], uv, d))
                front, back = (max(piece["left_out"][e].values(), default=0) if shape >> e & 1 else 0 for e in (0, 1))
                ours = [(q, True) for x in m["sleepers"][front:len(m["sleepers"]) - back] for q in x] + [(q, same and not up) for q in m["steel"] + m["ends"][0] + m["ends"][1]]
                ours += [(q, True) for q in m["bed"]] if same else []
                worst = (0, 0)
                for (side, pos, uv), exact in ours:
                    best, e = None, (pos[0], pos[1] if side in ("up", "down") else pos[3])
                    way = [(b - a) / math.dist(*e) for a, b in zip(*e)]
                    if side in ("ahead", "behind"):             # an end stands across the line
                        e = [(b - a) / math.dist(pos[1], pos[2]) for a, b in zip(pos[1], pos[2])]
                        way = [e[2], 0, -e[0]]
                    for k, (p, u, d) in enumerate(theirs):
                        if (d in ("up", "down")) != (side in ("up", "down")) or d in ("up", "down") and d != side:
                            continue
                        # whichever corner a model names first, the way round is the same
                        for t in range(4):
                            q = p[t:] + p[:t]
                            off = max(math.dist(a, b) for a, b in zip(pos, q))
                            if best is None or off < best[0]:
                                on = [sum((b[i] - a[i]) * way[i] for i in range(3)) for a, b in zip(pos, q)]
                                best = off, k, u[t:] + u[:t], max(math.sqrt(max(math.dist(a, b) ** 2 - o * o, 0)) for a, b, o in zip(pos, q, on)), max(map(abs, on))
                    if best is None or best[0] > .02 and exact or best[3] > .05 or best[4] > 1.05 + turn * max(out(p) for p in pos):
                        faults.append("%s, shape %d: a face that looks %s lies %.2f px from the nearest approved one" % (name, shape, side, best[0] if best else 99))
                        continue
                    if exact and cut(texture, uv) != cut(im, best[2]):
                        faults.append("%s, shape %d: a face that looks %s has other texels" % (name, shape, side))
                    worst = worst if exact else (max(worst[0], best[3]), max(worst[1], best[4]))
                    theirs.pop(best[1])
                # what is left over: undersides nobody sees, and the ballast that the models have as one cut-out
                for p, u, d in theirs:
                    if not (d == "down" and not up or d == "up" and not bends and not same and p[0][1] == 2 or d == "up" and bends and p[0][1] == 2):
                        faults.append("%s, shape %d: the approved model has a face more, looking %s at height %.0f" % (name, shape, d, p[0][1]))
                apart[name] = tuple(max(a, round(b, 2)) for a, b in zip(apart.get(name, (0, 0)), worst))
    return faults, apart
