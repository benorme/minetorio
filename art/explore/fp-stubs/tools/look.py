"""Every machine joined to the new pipe on each of its fluid connections.

    look.py survey [key ...]          before only, all round: sheets/survey/<key>.png
    look.py pair [key ...]            before and after: sheets/<key>-before-after.png
    look.py near <key> [before]       close to each joint
    look.py plant                     all of them joined up
Connections come from the game's own data (numbers only)."""
import json
import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
SLUG = "fp-stubs"
AD = ROOT / "local/art-directions"
OUT = AD / SLUG / "sheets"
OUT.mkdir(parents=True, exist_ok=True)
REG = {i["key"]: i for i in json.loads((ROOT / "art/review/items.json").read_text())["items"]}
DUMP = json.loads((ROOT / "local/factorio-run/data/script-output/data-raw-dump.json").read_text())
STEP = {0: (0, -1), 4: (1, 0), 8: (0, 1), 12: (-1, 0)}
BIT = {0: 1, 4: 2, 8: 4, 12: 8}
SOURCES = [str(p.name) for p in AD.iterdir() if (p / "models").is_dir()]


def boxes_of(o):
    if isinstance(o, dict):
        if isinstance(o.get("pipe_connections"), list):
            yield o
        for v in o.values():
            yield from boxes_of(v)
    elif isinstance(o, list):
        for v in o:
            yield from boxes_of(v)


def ports(key, foot, direction=0):
    """[(tile outside, way out, flow)] for a machine at 0,0 facing `direction`."""
    proto = next(g[key] for t, g in DUMP.items() if t not in ("item", "recipe", "technology", "corpse", "item-with-entity-data") and key in g and "collision_box" in g[key])
    w, h = foot
    out = []
    for fb in boxes_of(proto):
        for c in fb["pipe_connections"]:
            if c.get("connection_type", "normal") != "normal" or c.get("connection_category", "default") not in ("default", ["default"]):
                continue
            x, z = c["position"] if "position" in c else c["positions"][direction // 4]
            a = (c.get("direction", 0) + direction) % 16
            if "position" in c:                 # turned with the machine; `positions` already are
                for _ in range(direction // 4):
                    x, z = -z, x
            rw, rh = (h, w) if (direction // 4) % 2 else (w, h)
            t = round(x + rw / 2 - .5), round(z + rh / 2 - .5)
            dx, dz = STEP[a]
            out.append(((t[0] + dx, t[1] + dz), a, c.get("flow_direction", "both")))
    return out


def library():
    lib = P.load("fp-pipe-c")
    lib.src = {}
    return lib


def borrow(lib, slug, key, name=None):
    d = AD / slug / "models"
    m = json.loads((d / (key + ".json")).read_text())
    pre = lambda r: "%s/%s" % (slug, r.rsplit("/", 1)[1])         # noqa: E731
    refs = [m] + list(m.get("strips", {}).values())
    for r in refs:
        f = d / (r["texture"].rsplit("/", 1)[1] + ".png")
        e = f.with_name(f.stem + "_e.png")
        r["texture"] = pre(r["texture"])
        lib.tex[r["texture"]] = (Image.open(f).convert("RGBA"), Image.open(e).convert("RGBA").getchannel("A") if e.exists() else None)
    lib.glass.update(P.glass_of(slug, d))
    lib.models[name or key] = m
    lib.missing = [n for n in lib.missing if n != (name or key)]
    return name or key


def joined(lib, name, key, at=(0, 0), d=0, length=2):
    """The machine at `at` and a short line of new pipe on each connection."""
    foot = lib.footprint(name)
    items = [(name, at, d, 0, None)]
    for (x, z), a, _ in ports(key, foot, d):
        dx, dz = STEP[a]
        for i in range(length):
            back, on = BIT[(a + 8) % 16], BIT[a]
            items.append(("pipe", (at[0] + x + dx * i, at[1] + z + dz * i), 0, back | on if i < length - 1 else back, None))
    return items


def turned_foot(lib, name, d):
    w, h = lib.footprint(name)
    return (h, w) if (d // 4) % 2 else (w, h)


def place(lib, name, key, d=0, pad=2, tag=""):
    w, h = turned_foot(lib, name, d)
    return P.Place(lib, "%s-%s-%d" % (name, tag, d), (w + 2 * pad, h + 2 * pad), lambda x, z: "grass" if hash((int(x) // 3, int(z) // 2)) % 5 else "dirt", joined(lib, name, key, (pad, pad), d))


def plan(lib, pl, s=5):
    w, d = pl.size
    cam = R.top(s)
    c = R.Canvas(w * 16 * s, d * 16 * s)
    c.quads(lib, cam, P.ground_quads(lib, pl.key + "t", pl.kind, 0, 0, w, d, dark=pl.dark))
    for n, at, dr, sh, pose in pl.items:
        R.place(c, lib, cam, n, at, dr, sh, pose, exact=True)
    return c.image(P.BG)


def eye(pl, x, z, yaw, pitch=8, w=1000, h=640, fov=70, up=1.6):
    return pl.eye(dict(pos=(x * 16, up * 8, z * 16), yaw=yaw, pitch=-pitch, fov=fov), w, h)


def aim(px, pz, tx, tz):
    return math.degrees(math.atan2(tx - px, -(tz - pz)))


def port_eye(pl, key, d, k, pad=2, w=1000, h=640, back=.7, side=2.0, up=1.8, fov=62):
    """A player standing beside the line at connection k, looking at the joint."""
    foot = pl.lib.footprint(pl.items[0][0])
    (x, z), a, _ = ports(key, foot, d)[k]
    dx, dz = STEP[a]
    jx, jz = pad + x + .5 - dx * .5, pad + z + .5 - dz * .5       # the joint, on the machine's edge
    W, H = pl.size
    sx = 1 if (dz and jx >= W / 2) else -1
    sz = 1 if (dx and jz >= H / 2) else -1
    ex, ez = (jx + sx * side, jz + dz * back) if dz else (jx + dx * back, jz + sz * side)
    dist = math.hypot(ex - jx, ez - jz) * 2                     # blocks
    pitch = math.degrees(math.atan2(up - .75, dist))
    return eye(pl, ex, ez, aim(ex, ez, jx, jz), pitch, w, h, fov, up)


def sheet(ims, cols, path, titles=None, gap=12):
    rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]
    cw = [max(r[i].width if i < len(r) else 0 for r in rows) for i in range(cols)]
    hs = [max(i.height for i in r) + (34 if titles else 0) for r in rows]
    im = Image.new("RGB", (sum(cw) + gap * (cols + 1), sum(hs) + gap * (len(rows) + 1)), P.BG)
    y, n = gap, 0
    for r, h in zip(rows, hs):
        x = gap
        for i, c in enumerate(r):
            if titles:
                P.text(im, (x + 4, y + 4), titles[n], 22)
            im.paste(c.convert("RGB"), (x, y + (34 if titles else 0)))
            x += cw[i] + gap
            n += 1
        y += h + gap
    im.save(path)
    print(path.relative_to(ROOT), im.size)


def survey(*keys):
    lib = library()
    (OUT / "survey").mkdir(exist_ok=True)
    for key in keys or CONNECTED:
        slug = REG[key]["design"]
        borrow(lib, slug, key)
        a = place(lib, key, key)
        b = place(lib, key, key, 8)
        ims = [a.iso(2), b.iso(2), plan(lib, a, 4)]
        n = len(ports(key, lib.footprint(key)))
        ims += [port_eye(a, key, 0, k, w=700, h=480) for k in range(n)]
        sheet(ims, 3, OUT / "survey" / (key + ".png"), ["%s  %s" % (key, slug), "turned", "plan"] + ["joint %d" % k for k in range(n)])


REFIT = ["chemical-plant", "oil-refinery", "storage-tank", "boiler", "steam-engine", "pumpjack"]


def zoom(pl, x, z, w=760, h=600, k=9, d="se", y=6):
    """A close parallel view from above onto a spot of ground, in tiles."""
    a = {"se": 45, "sw": -45, "ne": 135, "nw": 225}[d]
    e, a = math.radians(34), math.radians(a)
    near = (math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))
    right = (math.cos(a), 0, -math.sin(a))
    up = R.cross(near, right)
    cam = R.Ortho(tuple(k * v for v in right), tuple(-k * v for v in up), near)
    c = (x * 16, y, z * 16)
    cam = cam.to(w / 2 - R.dot(cam.m[0], c), h / 2 - R.dot(cam.m[1], c))
    cv = R.Canvas(w, h)
    W, D = pl.size
    cv.quads(pl.lib, cam, P.ground_quads(pl.lib, pl.key + "z", pl.kind, 0, 0, W, D, dark=pl.dark) + P.group(pl.lib, pl.items) + pl.extra)
    return cv.image(P.BG)


def near(key, which="after", *only):
    """Each joint from above on both hands, with the pipe and without."""
    lib = library()
    borrow(lib, SLUG if which == "after" else REG[key]["design"], key)
    foot = lib.footprint(key)
    a = place(lib, key, key, tag=which)
    bare = P.Place(lib, key + "-bare", a.size, a.kind, a.items[:1])
    ims, ts = [], []
    for k, ((x, z), w, _) in enumerate(ports(key, foot)):
        if only and str(k) not in only:
            continue
        dx, dz = STEP[w]
        jx, jz = 2 + x + .5 - dx * .5, 2 + z + .5 - dz * .5
        views = {0: ("ne", "nw"), 8: ("se", "sw"), 4: ("se", "ne"), 12: ("sw", "nw")}[w]
        for pl, t in ((a, "joined"), (bare, "bare")):
            for v in views:
                ims.append(zoom(pl, jx, jz, d=v)), ts.append("%d %s %s" % (k, t, v))
    (OUT / "near").mkdir(exist_ok=True)
    sheet(ims, 4, OUT / "near" / ("%s-%s.png" % (key, which)), ts)


CONNECTED = ["boiler", "heat-exchanger", "steam-engine", "steam-turbine", "offshore-pump", "assembling-machine-2", "assembling-machine-3", "oil-refinery", "chemical-plant",
             "biochamber", "foundry", "electromagnetic-plant", "cryogenic-plant", "storage-tank", "electric-mining-drill", "pumpjack", "big-mining-drill", "flamethrower-turret"]

if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])
