"""Rail facts the game's API does not state directly.

The API gives each piece's two ends (position, direction, layer) and its
length, but not the line between them. That line is rebuilt here as the
arc-like cubic fixed by both ends and their directions, and used for two
things: where pieces cross, and how far along a piece a carriage's joints are.
"""
import collections
import math


def _headings(run, rise):
    """Unit vectors of the 16 directions, odd ones at slope run:rise off an axis."""
    a, b = run, rise
    table = [(0, -1), (a, -b), (1, -1), (b, -a), (1, 0), (b, a), (1, 1), (a, b),
             (0, 1), (-a, b), (-1, 1), (-b, a), (-1, 0), (-b, -a), (-1, -1), (-a, -b)]
    return [(x / math.hypot(x, y), y / math.hypot(x, y)) for x, y in table]


# Straight track in an odd direction runs at slope 1:2. Curves pass through that
# joint a little steeper, at 5:12: the outer curve piece is then an arc of 13
# tiles radius whose length is the game's to a tenth of a unit, and carriages
# standing on curves are found within 0.03 tile of the line.
STRAIGHT = _headings(1, 2)
CURVED = _headings(5, 12)
STEPS = 32
CELL = 2048


class Piece:
    """`line` is [(x, y, distance from the front end)], distances scaled to `length`."""

    def __init__(self, record):
        self.id = record["id"]
        self.length = record["length"]
        self.segment = record.get("rail_segment")
        self.ends = [tuple(e) for e in record["rail_ends"]]
        (x0, y0, d0, _), (x1, y1, d1, _) = self.ends
        heading = CURVED if "curved" in record["type"] else STRAIGHT
        out0, out1 = heading[d0], heading[d1]
        chord = math.hypot(x1 - x0, y1 - y0)
        turn = math.acos(max(-1.0, min(1.0, -(out0[0] * out1[0] + out0[1] * out1[1]))))
        if turn < 1e-9:
            points = [(x0, y0), (x1, y1)]
        else:
            handle = 4 / 3 * math.tan(turn / 4) * chord / (2 * math.sin(turn / 2))
            ax, ay = x0 - out0[0] * handle, y0 - out0[1] * handle
            bx, by = x1 - out1[0] * handle, y1 - out1[1] * handle
            points = []
            for i in range(STEPS + 1):
                t = i / STEPS
                u = 1 - t
                p, q, r, s = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
                points.append((p * x0 + q * ax + r * bx + s * x1, p * y0 + q * ay + r * by + s * y1))
        run, total = [0.0], 0.0
        for a, b in zip(points, points[1:]):
            total += math.dist(a, b)
            run.append(total)
        self.drawn_length = total
        self.line = [(x, y, d * self.length / total) for (x, y), d in zip(points, run)]

    def nearest(self, x, y):
        """(distance off the track, distance from the front end) of the closest point."""
        best = (math.inf, 0.0)
        for (ax, ay, da), (bx, by, db) in zip(self.line, self.line[1:]):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
            off = math.hypot(ax + t * dx - x, ay + t * dy - y)
            best = min(best, (off, da + t * (db - da)))
        return best


def _joints(piece):
    """Both ends as undirected keys: place and layer."""
    return {(x, y, layer) for x, y, _, layer in piece.ends}


def _meet(p, q):
    """Where two lines intersect: (x, y, distance on p, distance on q) or None."""
    for (ax, ay, da), (bx, by, db) in zip(p.line, p.line[1:]):
        for (cx, cy, dc), (ex, ey, de) in zip(q.line, q.line[1:]):
            rx, ry, sx, sy = bx - ax, by - ay, ex - cx, ey - cy
            det = rx * sy - ry * sx
            if abs(det) < 1e-9:
                continue
            t = ((cx - ax) * sy - (cy - ay) * sx) / det
            u = ((cx - ax) * ry - (cy - ay) * rx) / det
            if 0 <= t <= 1 and 0 <= u <= 1:
                return ax + t * rx, ay + t * ry, da + t * (db - da), dc + u * (de - dc)
    return None


def crossings(pieces):
    """Pairs on one layer whose lines cross and that share no end."""
    cells = collections.defaultdict(list)
    for p in pieces:
        xs, ys = [x for x, _, _ in p.line], [y for _, y, _ in p.line]
        for layer in {e[3] for e in p.ends}:
            for cx in range(int(min(xs) // CELL), int(max(xs) // CELL) + 1):
                for cy in range(int(min(ys) // CELL), int(max(ys) // CELL) + 1):
                    cells[layer, cx, cy].append(p)
    seen, rows = set(), []
    for group in cells.values():
        for i, p in enumerate(group):
            for q in group[i + 1:]:
                a, b = (p, q) if p.id < q.id else (q, p)
                if (a.id, b.id) in seen:
                    continue
                seen.add((a.id, b.id))
                if _joints(a) & _joints(b):
                    continue
                hit = _meet(a, b)
                if hit:
                    rows.append({"a": a.id, "b": b.id, "x": round(hit[0]), "y": round(hit[1]),
                                 "offset_a": round(hit[2]), "offset_b": round(hit[3])})
    rows.sort(key=lambda r: (r["a"], r["b"]))
    return rows


def carriage_track(train, pieces, joint_distance):
    """Front and back joint of every carriage on the train's own rails."""
    under = [pieces[r] for r in train.get("rails", ()) if r in pieces]
    rows = []
    for stock, name, x, y, orientation, faces_front in train["stock"]:
        angle = orientation * 2 * math.pi
        half = joint_distance[name] * 128
        hx, hy = math.sin(angle) * half, -math.cos(angle) * half
        if not faces_front:
            hx, hy = -hx, -hy
        row, worst = {"id": stock}, 0.0
        for side, px, py in (("front", x + hx, y + hy), ("back", x - hx, y - hy)):
            found = min(((*p.nearest(px, py), p.id) for p in under), default=None)
            if found:
                worst = max(worst, found[0])
                row[side] = [found[2], round(found[1])]
        row["off_track"] = round(worst, 1)
        rows.append(row)
    return rows
