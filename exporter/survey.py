#!/usr/bin/env python3
"""What lies where on a map: measured alike on the game's maps and on our own.

    survey.py measure <out.json> <folder> [<folder> ...]     figures of all these maps together
    survey.py compare <game.json> <ours.json> [part ...]     both side by side
    survey.py map <out.png> <folder> [<folder> ...]          pictures, side by side

A folder is one map, as survey_maps.sh or `cargo run --example survey` of tp-land writes it. Lengths are tiles,
areas square kilotiles (1000 x 1000), and a distance is from where a player starts. A figure is the mean over all
patches (or maps), how much single ones differ (standard deviation), and how many there were."""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

ORES = ["iron-ore", "copper-ore", "coal", "stone", "uranium-ore"]
OIL = "crude-oil"
CELL = 4                        # tiles to a cell when looking for what hangs together
LEAST = 40                      # tiles: a smaller scrap is no patch
START = 200                     # what is nearer than this belongs to the start
BANDS = [(START, 600), (600, 1000), (1000, 1600), (3000, 5000), (7000, 9000)]
WORMS = ("small-worm-turret", "medium-worm-turret", "big-worm-turret", "behemoth-worm-turret")
NESTS = ("biter-spawner", "spitter-spawner")


# ---- reading ---------------------------------------------------------------------------------------
class Map:
    def __init__(self, folder):
        d = Path(folder)
        self.name = d.name
        self.ground, self.usual = {}, {}    # and what a well that never runs dry has to begin with
        for line in (d / "job.txt").read_text().splitlines():
            k, *v = line.split()
            if k == "area":
                self.x0, self.y0, self.x1, self.y1 = map(int, v)
            elif k in ("grid", "bin", "seed"):
                setattr(self, k, int(v[0]))
            elif k == "usual":
                self.usual[v[0]] = int(v[1])
            else:
                self.ground[v[0]] = (k == "water", v[1])
        self.ore = defaultdict(list)
        for line in open(d / "ore.txt"):
            n, x, y, a = line.split()
            self.ore[n].append((int(x), int(y), int(a)))
        self.ore = {k: np.array(v, np.int64) for k, v in self.ore.items()}
        self.things = defaultdict(list)
        for line in open(d / "things.txt"):
            n, x, y = line.split()
            self.things[n].append((int(x), int(y)))
        trees = [tuple(map(int, line.split())) for line in open(d / "trees.txt")]
        w, h = (self.x1 - self.x0) // self.bin, (self.y1 - self.y0) // self.bin
        self.trees = np.zeros((h, w), np.int32)
        for x, y, n in trees:
            i, j = y - self.y0 // self.bin, x - self.x0 // self.bin
            if 0 <= i < h and 0 <= j < w:
                self.trees[i, j] = n
        rows = [np.frombuffer(line.encode(), np.uint8) for line in (d / "ground.txt").read_text().splitlines()]
        self.tiles = np.array(rows)
        wet = np.zeros(256, bool)
        for c, (w, _) in self.ground.items():
            wet[ord(c)] = w
        self.wet = wet[self.tiles]

    def far(self, step):
        """How far each cell of `step` tiles is from the start."""
        x = np.arange(self.x0, self.x1, step) + step / 2
        y = np.arange(self.y0, self.y1, step) + step / 2
        return np.hypot(x[None, :], y[:, None])


def pieces(cells):
    """Sets of cells that touch, corners too: a number for each."""
    left, out, n = set(cells), {}, 0
    while left:
        todo = [left.pop()]
        while todo:
            c = todo.pop()
            out[c] = n
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    d = (c[0] + dx, c[1] + dy)
                    if d in left:
                        left.remove(d)
                        todo.append(d)
        n += 1
    return out, n


def grouped(xy, cell):
    c = [tuple(v) for v in (xy[:, :2] // cell).tolist()]
    names, n = pieces(set(c))
    which = np.array([names[v] for v in c])
    order = np.argsort(which, kind="stable")
    return np.split(order, np.flatnonzero(np.diff(which[order])) + 1) if n else []


# ---- figures ---------------------------------------------------------------------------------------
class Figures:
    def __init__(self):
        self.of = defaultdict(list)
        self.count, self.area = Counter(), Counter()

    def add(self, name, v):
        self.of[name].append(float(v))

    def result(self):
        out = {k: [float(np.mean(v)), float(np.std(v)), len(v)] for k, v in self.of.items()}
        for k, a in self.area.items():
            n = self.count[k]
            out[k] = [n / a * 1e6, math.sqrt(n) / a * 1e6, n]
        return out


def band(r):
    for a, b in BANDS:
        if a <= r < b:
            return "%d to %d" % (a, b)
    return None


def shape(p):
    """Of one patch: how it differs from a round one."""
    x, y, a = p[:, 0] - p[:, 0].min() + 1, p[:, 1] - p[:, 1].min() + 1, p[:, 2]
    g = np.zeros((y.max() + 2, x.max() + 2), np.int64)
    g[y, x] = a
    on = g > 0
    n = len(p)
    rim = sum(int((on & ~np.roll(on, s, ax)).sum()) for s in (1, -1) for ax in (0, 1))
    mx, my = x.mean(), y.mean()
    ev = np.sqrt(np.linalg.eigvalsh(np.cov(np.stack((x, y))) + np.eye(2) / 12))
    r = np.hypot(x - mx, y - my)
    ring = np.argsort(r)
    third = n // 3
    q = math.sqrt(n / math.pi)
    return {"tiles": n, "content": a.sum(), "content of a tile": a.mean(), "middle third against outer third": a[ring[:third]].mean() / a[ring[-third:]].mean(),
            "richest tile against mean": np.percentile(a, 99) / a.mean(), "rim against a circle's": rim / (4 * 2 * q), "length against width": ev[1] / ev[0],
            "within its circle": (r < q).mean(), "reach against its circle": r.max() / q}


def nearest(a, b, same):
    d = np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])
    if same:
        np.fill_diagonal(d, np.inf)
    return d.min(1)


def runs(on):
    """Mean length of what is on, along rows and columns, in cells."""
    starts = (on[:, 1:] & ~on[:, :-1]).sum() + on[:, 0].sum() + (on[1:] & ~on[:-1]).sum() + on[0].sum()
    return 2 * on.sum() / max(1, starts)


def measure(folders):
    f = Figures()
    for folder in folders:
        m = Map(folder)
        far = m.far(m.grid)
        inner = (max(m.x0, -10 ** 9) + 64, m.y0 + 64, m.x1 - 64, m.y1 - 64)

        def inside(x, y):
            return inner[0] <= x < inner[2] and inner[1] <= y < inner[3]
        x = np.arange(m.x0, m.x1, m.grid)
        y = np.arange(m.y0, m.y1, m.grid)
        ok = (x >= inner[0])[None, :] & (x < inner[2])[None, :] & ((y >= inner[1]) & (y < inner[3]))[:, None]
        size = {b: float((ok & (far >= b[0]) & (far < b[1])).sum()) * m.grid ** 2 for b in BANDS}
        centre = {}
        whole = m.x0 < 0 < m.x1

        for ore in ORES:
            p = m.ore.get(ore)
            got = [p[g] for g in grouped(p, CELL)] if p is not None else []
            got = [q for q in got if len(q) >= LEAST]
            c = np.array([(q[:, 0].mean(), q[:, 1].mean()) for q in got]).reshape(-1, 2)
            centre[ore] = c
            if whole:
                r = np.hypot(c[:, 0], c[:, 1])
                first = [i for i in range(len(c)) if r[i] < START]
                f.add("start/%s/patches within %d" % (ore, START), len(first))
                f.add("start/%s/nearest" % ore, r.min() if len(r) else 1e4)
                for i in first:
                    s = shape(got[i])
                    f.add("start/%s/distance" % ore, r[i])
                    for k in ("tiles", "content", "content of a tile"):
                        f.add("start/%s/%s" % (ore, k), s[k])
            out = [i for i in range(len(c)) if math.hypot(*c[i]) >= START and inside(*c[i])]
            for b, a in size.items():
                if a > 1e5:
                    f.area["ore/%s/patches in an area, %d to %d" % (ore, *b)] += a
            for i in out:
                b = band(math.hypot(*c[i]))
                if b is None:
                    continue
                f.count["ore/%s/patches in an area, %s" % (ore, b)] += 1
                s = shape(got[i])
                for k in ("tiles", "content", "content of a tile"):
                    f.add("ore/%s/%s, %s" % (ore, k, b), s[k])
                for k in s:
                    if k not in ("tiles", "content", "content of a tile"):
                        f.add("ore/%s/%s" % (ore, k), s[k])
            if whole and len(c) > 1:
                n = nearest(c, c, True)
                for i in out:
                    f.add("ore/%s/to the next of its kind" % ore, n[i])
        every = np.concatenate([c for c in centre.values()])
        if whole and len(every) > 1:
            n = nearest(every, every, True)
            for i in range(len(every)):
                if inside(*every[i]) and math.hypot(*every[i]) >= START:
                    f.add("ore/all/to the next of any kind", n[i])
        for ore, p in m.ore.items():
            if ore in ORES:
                r = np.hypot(p[:, 0], p[:, 1])
                for b, a in size.items():
                    if a > 1e5:
                        f.add("ore/%s/share of the ground in 1/1000, %d to %d" % (ore, *b), 1000 * ((r >= b[0]) & (r < b[1]) & (p[:, 0] >= inner[0]) & (p[:, 0] < inner[2]) & (p[:, 1] >= inner[1]) & (p[:, 1] < inner[3])).sum() / a)

        p = m.ore.get(OIL, np.zeros((0, 3), np.int64))
        got = [p[g] for g in grouped(p, 14)] if len(p) else []
        usual = m.usual[OIL] / 100
        for b, a in size.items():
            if a > 1e5:
                f.area["oil/fields in an area, %d to %d" % b] += a
        near = 1e4
        for q in got:
            cx, cy = q[:, 0].mean(), q[:, 1].mean()
            r = math.hypot(cx, cy)
            near = min(near, r)
            b = band(r)
            if b is None or not inside(cx, cy):
                continue
            f.count["oil/fields in an area, %s" % b] += 1
            f.add("oil/wells to a field", len(q))
            f.add("oil/percent of a well, %s" % b, q[:, 2].mean() / usual)
            f.add("oil/percent of a field, %s" % b, q[:, 2].sum() / usual)
            if len(q) > 1:
                f.add("oil/from well to well", nearest(q, q, True).mean())
                f.add("oil/reach of a field", np.hypot(q[:, 0] - cx, q[:, 1] - cy).max())
        if whole:
            f.add("oil/nearest field", near)

        # Water, on the grid.
        land = 0
        for b, a in size.items():
            if a > 1e5:
                f.add("water/share in 1/100, %d to %d" % b, 100 * m.wet[ok & (far >= b[0]) & (far < b[1])].mean())
        if whole:
            f.add("water/share in 1/100, within %d" % START, 100 * m.wet[far < START].mean())
            f.add("water/nearest to the start", far[m.wet].min() if m.wet.any() else 1e4)
            f.add("water/mean way across water", runs(m.wet) * m.grid)
            f.add("water/mean way across land", runs(~m.wet) * m.grid)
            cells = [tuple(c) for c in np.argwhere(m.wet).tolist()]
            names, n = pieces(cells)
            lakes = np.array(sorted(Counter(names.values()).values())) * m.grid ** 2 if n else np.zeros(0)
            big = lakes[lakes >= 250]
            f.area["water/lakes in an area"] += (m.x1 - m.x0) * (m.y1 - m.y0)
            f.count["water/lakes in an area"] += len(big)
            for v in big:
                f.add("water/log2 of a lake's tiles", math.log2(v))
            f.add("water/largest lake's share of all water in 1/100", 100 * lakes.max() / lakes.sum() if n else 0)
        names = np.array([m.ground.get(chr(i), (False, "-"))[1] for i in range(256)])
        if whole:
            land = ~m.wet
            for kind in ("grass", "dirt", "sand", "red-desert"):
                is_ = np.array([kind in n and not (kind == "dirt" and False) for n in names])
                here = is_[m.tiles] & land
                f.add("ground/%s, share of the land in 1/100" % kind, 100 * here.sum() / land.sum())
                f.add("ground/%s, mean way across" % kind, runs(here) * m.grid)

        # Trees, by bins.
        k = m.bin // m.grid
        dry = ~m.wet[: m.trees.shape[0] * k, : m.trees.shape[1] * k].reshape(m.trees.shape[0], k, m.trees.shape[1], k).any((1, 3))
        if whole:
            t = m.trees[dry]
            wood = m.trees >= 3
            f.add("trees/to 1000 tiles of land", 1000 * m.trees.sum() / (dry.sum() * m.bin ** 2))
            f.add("trees/share of the land with any in 1/100", 100 * (t > 0).mean())
            f.add("trees/share of the land that is wood in 1/100", 100 * (t >= 3).mean())
            f.add("trees/to 1000 tiles of wood", 1000 * m.trees[wood].mean() / m.bin ** 2)
            f.add("trees/mean way across wood", runs(wood) * m.bin)
            f.add("trees/share within %d in 1/100" % START, 100 * (m.trees[m.far(m.bin) < START] >= 3).mean())

        # Cliffs, nests, rocks.
        if whole:
            all_ = (m.x1 - m.x0) * (m.y1 - m.y0)
            c = np.array(m.things.get("cliff", [])).reshape(-1, 2)
            f.area["cliffs/pieces in an area"] += all_
            f.count["cliffs/pieces in an area"] += len(c)
            for g in grouped(c, 5) if len(c) else []:
                f.add("cliffs/pieces to a row", len(g))
            if len(c):
                f.add("cliffs/nearest to the start", np.hypot(c[:, 0], c[:, 1]).min())
            for rock in ("big-rock", "huge-rock", "big-sand-rock"):
                f.area["rocks/%s in an area" % rock] += all_
                f.count["rocks/%s in an area" % rock] += len(m.things.get(rock, []))
        n = np.array([v for k in NESTS for v in m.things.get(k, [])]).reshape(-1, 2)
        w = np.array([v for k in WORMS for v in m.things.get(k, [])]).reshape(-1, 2)
        r, rw = np.hypot(n[:, 0], n[:, 1]), np.hypot(w[:, 0], w[:, 1])
        for b, a in size.items():
            if a > 1e5:
                f.area["nests/in an area, %d to %d" % b] += a
                f.area["nests/worms in an area, %d to %d" % b] += a
        for v, d, what in ((n, r, "nests/in an area, %s"), (w, rw, "nests/worms in an area, %s")):
            for (x_, y_), d_ in zip(v, d):
                b = band(d_)
                if b and inside(x_, y_):
                    f.count[what % b] += 1
        if len(n):
            if whole:
                f.add("nests/nearest", r.min())
            for g in grouped(n, 16):
                f.add("nests/to a camp", len(g))
    return f.result()


# ---- showing ---------------------------------------------------------------------------------------
def num(v):
    return "%.0f" % v if abs(v) >= 100 else "%.1f" % v if abs(v) >= 10 else "%.2f" % v


def cells(g):
    return (num(g[0]), num(g[1]), g[2]) if g else ("-", "-", "-")


def table(a, b=None, parts=()):
    rows = [k for k in a if not parts or any(k.startswith(p) for p in parts)]
    rows += [k for k in b or {} if k not in a and (not parts or any(k.startswith(p) for p in parts))]
    head = "%-66s %9s %9s %6s" % ("", "mean", "differ by", "of")
    print(head + (" | %9s %9s %6s %7s" % ("ours", "differ by", "of", "ours/it") if b is not None else ""))
    for k in sorted(rows):
        g = a.get(k)
        line = "%-66s %9s %9s %6s" % (k, *cells(g))
        if b is not None:
            o = b.get(k)
            line += " | %9s %9s %6s" % cells(o)
            line += " %7s" % ("%.2f" % (o[0] / g[0]) if o and g and g[0] else "-")
        print(line)


COLOUR = {"iron-ore": (90, 140, 200), "copper-ore": (225, 120, 50), "coal": (15, 15, 15), "stone": (200, 180, 130), "uranium-ore": (90, 255, 60), OIL: (230, 40, 230)}


def picture(folder):
    from PIL import Image
    m = Map(folder)
    look = np.zeros((256, 3), np.uint8)
    for c, (wet, name) in m.ground.items():
        look[ord(c)] = (45, 85, 110) if wet else (92, 104, 56) if "grass" in name else (128, 112, 78) if "sand" in name else (130, 88, 58) if "red" in name else (108, 90, 62)
    im = look[m.tiles]
    k = m.bin // m.grid
    wood = np.repeat(np.repeat(m.trees, k, 0), k, 1)
    im[: wood.shape[0], : wood.shape[1]][wood >= 3] = im[: wood.shape[0], : wood.shape[1]][wood >= 3] * .45

    def put(xy, colour, wide=0):
        i, j = (xy[:, 1] - m.y0) // m.grid, (xy[:, 0] - m.x0) // m.grid
        for a in range(-wide, wide + 1):
            for b in range(-wide, wide + 1):
                im[np.clip(i + a, 0, im.shape[0] - 1), np.clip(j + b, 0, im.shape[1] - 1)] = colour
    for name, colour, wide in [("cliff", (60, 52, 44), 0)] + [(n, (220, 20, 20), 1) for n in NESTS]:
        if m.things.get(name):
            put(np.array(m.things[name]), colour, wide)
    for ore, p in m.ore.items():
        put(p, COLOUR[ore], 1 if ore == OIL else 0)
    return Image.fromarray(im)


def main():
    what, *rest = sys.argv[1:] or [""]
    if what == "measure" and len(rest) > 1:
        got = measure(rest[1:])
        Path(rest[0]).write_text(json.dumps(got, indent=1))
        table(got)
    elif what == "compare" and len(rest) > 1:
        table(*(json.loads(Path(p).read_text()) for p in rest[:2]), rest[2:])
    elif what == "map" and len(rest) > 1:
        from PIL import Image
        ims = [picture(p) for p in rest[1:]]
        out = Image.new("RGB", (sum(i.width for i in ims) + 12 * (len(ims) - 1), max(i.height for i in ims)), (255, 255, 255))
        x = 0
        for i in ims:
            out.paste(i, (x, 0))
            x += i.width + 12
        out.save(rest[0])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
