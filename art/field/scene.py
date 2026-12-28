"""Things on natural ground, seen by somebody who stands there. Used by show.py and pictures.py.

The ground is Minecraft's own, read from the copy of the game that the mod is built against, for pictures only; without
one it is plain colour. Pictures of places in the save need its export: TP_BUNDLE, else local/export/huel-v3 here or in
the main checkout."""
import io
import json
import math
import os
import sys
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
HERE = Path(__file__).resolve().parent
SHARED = str(HERE.parent / "explore/_shared2")
sys.path[:0] = [str(HERE), SHARED]                  # this folder's `kit` before that one's
import build                                        # noqa: E402
import laying                                       # noqa: E402
import palette                                      # noqa: E402
import render as R                                  # noqa: E402
from body import stride                             # noqa: E402
from items import ITEMS                             # noqa: E402

ROOT = HERE.parents[1]
MAIN = build.DIRECTIONS.parents[1]
SKY = (150, 186, 232, 255)
TINT = {"grass_block_top": (127, 176, 76), "water_still": (63, 118, 228)}         # as the game colours them
PLAIN = {"grass_block_top": (88, 122, 53), "sand": (219, 207, 163), "red_sand": (190, 102, 33), "coarse_dirt": (119, 85, 59), "packed_mud": (142, 107, 80)}
_ZIP = None


def ground_texture(name):
    global _ZIP
    if _ZIP is None:
        jars = sorted((Path.home() / ".gradle/caches/fabric-loom").glob("*/minecraft-client.jar"))
        _ZIP = zipfile.ZipFile(jars[-1]) if jars else False
    if not _ZIP:
        return Image.new("RGB", (16, 16), PLAIN.get(name, (112, 112, 112)))
    im = Image.open(io.BytesIO(_ZIP.read("assets/minecraft/textures/block/%s.png" % name))).convert("RGB").crop((0, 0, 16, 16))
    if name in TINT:
        im = Image.merge("RGB", [c.point(lambda v, k=k: v * k // 255) for c, k in zip(im.split(), TINT[name])])
    return im


# ---- a place with things in it ----------------------------------------------------------
class Lib(R.Library):
    """Items straight from the code. What grows or lies about is not darkened in its corners, for the game does not either."""

    def __init__(self):
        ramps = palette.PALETTE.ramps
        super().__init__("/nonexistent", {tuple(c[:3]): round(255 * a) for m, a in palette.SEE_THROUGH.items() for c in ramps[m]})

    def get(self, key, lod="near"):
        name = key + "~" + lod
        if name not in self.models:
            j, pics = build.bake(key)
            if ITEMS[key]["laid"].get("rule") == "ore" and lod == "near":        # its sheet is laid by rule
                j["parts"] = [p for p in j["parts"] if not p["name"].startswith("bed")]
            for e in ("near", "far"):
                self.models[key + "~" + e] = {**j, "parts": [p for p in j["parts"] if p.get("lod", e) == e]}
            _, flat = build.as_approved(j, pics, None, None)
            self.tex[j["texture"]] = flat[key], flat[key + "_e"].getchannel("A") if key + "_e" in flat else None
            for k, s in j.get("strips", {}).items():
                n = s["texture"].rsplit("/", 1)[1]
                self.tex[s["texture"]] = flat[n], flat[n + "_e"].getchannel("A") if n + "_e" in flat else None
        return name

    def mesh(self, name, shape=0, pose=None):
        j, it = self.model(name), ITEMS[name.split("~")[0]]
        if any(p.get("anim", {}).get("kind") == "step" for p in j["parts"]):        # a leg turns about two axes at once
            drv, name = {**CALM, **(pose or {})}, name + json.dumps(pose)
            if name not in self.models:
                self.models[name] = {**j, "parts": [q for p in j["parts"] for q in stepped(p, drv["travel"])]}
            pose = drv
        elif it["module"] in ("creatures", "nests", "demolishers", "asteroids") and (pose or any(p.get("anim", {}).get("driver") in CALM for p in j["parts"])):
            pose = {**CALM, **(pose or {})}         # a machine stands as it was approved, a turret's aim included
        self.ao = it["laid"].get("rule") not in ("wild", "ore", "cliff", "crater", "creature") and it["module"] != "fish"
        return super().mesh(name, shape, pose)


CALM = {"attack": 0.0, "rise": 1.0, "travel": 0.0, "aim": 0.0}


def stepped(p, travel):
    """A leg's part as two that the renderer knows: one turns it about the upright axis, the other lifts it."""
    a = p.get("anim", {})
    if a.get("kind") != "step":
        return [p]
    turn, lift = stride(a, travel)
    fixed = dict(kind="swing", pivot=a["pivot"], driver="work", scale=0)
    return [{"name": p["name"] + "~", "anim": {**fixed, "axis": a["axis"], "offset": turn}, "boxes": [], **({"parent": p["parent"]} if "parent" in p else {})},
            {**p, "parent": p["name"] + "~", "anim": {**fixed, "axis": a["lift_axis"], "offset": lift}}]


class Scene:
    def __init__(self, lib, sky=None):
        self.lib, self.floor, self.things, self.lumps, self.sky = lib, [], [], [], sky or SKY

    def ground(self, at, x0, z0, x1, z1, step=8):
        """`at(x, z)` names the block that a tile's quarter shows."""
        seen, tag = {}, "ground%d" % id(self)
        for z in range(z0, z1, step):
            for x in range(x0, x1, step):
                rows = tuple(at(x + a / 2, z + b / 2) for b in range(step * 2) for a in range(step * 2))
                if rows not in seen:
                    seen[rows] = "%s:%d" % (tag, len(seen))
                    im = Image.new("RGB", (step * 32, step * 32))
                    for i, n in enumerate(rows):
                        im.paste(self.lib.crops.setdefault(("block", n), ground_texture(n)), (i % (step * 2) * 16, i // (step * 2) * 16))
                    self.lib.add(seen[rows], im)
                w = step * 32
                self.floor.append(((x * 16, 0, z * 16), (.5, 0, 0), (0, 0, .5), w, w, seen[rows], (0, 0, w, w), False, None))
        return self

    def ore(self, tiles, built=()):
        """`tiles` is {(x, z): "key/step"}; no lumps stand on those that are `built` on. Tells how many level quads it took."""
        def at(x, z):
            return tiles.get((x, z), laying.GROUND)
        chunks = {}
        for (x, z), n in tiles.items():
            chunks.setdefault((x >> 3, z >> 3, n.split("/")[0]), {})[x, z] = n
        flat = 0
        for (_, _, key), part in chunks.items():
            ref = "sheet/" + key
            if ref not in self.lib.tex:
                pics = build.bake(key)[1]
                e = pics.get("laid/%s_sheet_e" % key)
                self.lib.tex[ref] = pics["laid/%s_sheet" % key], e and e.getchannel("A")
            for _, _, pos, uv in laying.join({t: laying.quads(at, *t) for t in part}):
                x, y, z = pos[0]
                w, h = pos[2][0] - x, pos[2][2] - z
                self.floor.append(((x / 2, y / 2, z / 2), (.5, 0, 0), (0, 0, .5), round(w), round(h), ref, (*uv[0], *uv[2]), False, None))
                flat += 1
        self.lumps += [(x, z, laying.item_of(n), laying.ore_shown(at, x, z)) for (x, z), n in tiles.items() if (x, z) not in built]
        return flat

    def put(self, key, x, z, shape=0, direction=None, scale=None, pose=None, y=0):
        """Its middle at x, z in tiles. A wild thing stands as the game would stand it there."""
        self.things.append((key, x, z, shape, direction, scale, pose, y))
        return self

    def cliffs(self, them):
        """`them` is {(x, z) of its middle: (name, orientation)}."""
        def at(x, z):
            return them.get((x, z), (0, None))[1]
        for (x, z), (name, way) in them.items():
            if ITEMS[name]["laid"]["rule"] == "crater":
                self.put(name, x, z, *laying.crater(way, math.floor(x), math.floor(z)))
                continue
            self.put(name, x, z, *laying.cliff(way, math.floor(x), math.floor(z), laying.cliff_ends(at, x, z)))
        return self

    def person(self, x, z, y=0):
        if "person" not in self.lib.tex:
            self.lib.add("person", Image.new("RGB", (16, 16), (126, 130, 134)))
        for lo, hi in (((-3, 0, -2), (3, 11, 2)), ((-5, 11, -2), (5, 22, 2)), ((-3, 22, -3), (3, 29, 3))):
            a, b = (tuple(v / 2 + o for v, o in zip(c, (x * 16, y, z * 16))) for c in (lo, hi))
            self.floor += R.box_quads(R.IDENT, a, b, dict.fromkeys(("up", "north", "south", "east", "west"), (0, 0, 16, 16)), "person")
        return self

    def stood(self, key, x, z, shape, direction, scale, pose, y, lod):
        w, h = ITEMS[key]["footprint"]
        q = self.lib.mesh(self.lib.get(key, lod), shape, pose)
        if direction is None and ITEMS[key]["laid"].get("rule") == "wild":
            n, s = laying.wild(key, round(x * 256), round(z * 256))
            direction, scale = n * 16 // ITEMS[key]["laid"]["turns"], scale or s
        direction = direction or 0
        if (direction // 4) % 2:
            w, h = h, w
        own = ITEMS[key]["laid"].get("scale", 1)            # a creature's is one number, a wild thing's the range wild() drew from
        s = (scale or 1) * (1 if isinstance(own, (list, tuple)) else own)
        q = R.placed(q, *ITEMS[key]["footprint"], (-w / 2, -h / 2), direction)
        return [(tuple(c * s + o for c, o in zip(p, (x * 16, y, z * 16))), tuple(c * s for c in u), tuple(c * s for c in v), *r) for p, u, v, *r in q]

    def eye(self, w, h, pos, yaw, pitch, fov=70, far=28, lumps=16):
        """What a player sees whose eyes are at pos: x and z in tiles, y in blocks. Past `far` tiles things take their far version."""
        qs, n = list(self.floor), 0
        for t in self.things:
            d = math.hypot(t[1] - pos[0], t[2] - pos[2])
            a = (math.degrees(math.atan2(t[1] - pos[0], pos[2] - t[2])) - yaw + 180) % 360 - 180
            if d > 9 and abs(a) > fov * w / h / 2 + 20:
                continue
            q = self.stood(*t, "far" if d > far else "near")
            n += len(q)
            qs += q
        for x, z, key, step in self.lumps:
            if math.hypot(x + .5 - pos[0], z + .5 - pos[2], pos[1] / 2) < lumps:
                code, turn = laying.ore_lumps(x, z, step)
                q = R.placed(self.lib.mesh(self.lib.get(key), code), 1, 1, (x, z), turn)
                n += len(q)
                qs += q
        self.drawn = n
        cam = R.Eye(w, h, (pos[0] * 16, pos[1] * 8, pos[2] * 16), yaw, pitch, fov)
        self.canvas = R.Canvas(w, h, self.sky, persp=True).quads(self.lib, cam, qs).settle()       # it can show the same by night
        return self.canvas.image().convert("RGB")


def bundle():
    if os.environ.get("TP_BUNDLE"):
        return Path(os.environ["TP_BUNDLE"])
    return next((p for p in (ROOT / "local/export/huel-v3", MAIN / "local/export/huel-v3") if p.is_dir()), None)


BLOCKS = (("grass", "grass_block_top"), ("dirt", "coarse_dirt"), ("dry-dirt", "packed_mud"), ("sand", "sand"), ("red-desert", "red_sand"), ("volcanic-ash-soil", "soul_soil"),
          ("volcanic-ash", "tuff"), ("volcanic", "smooth_basalt"), ("lava", "magma"), ("fulgoran", "dripstone_block"), ("water", "water_still"), ("deepwater", "water_still"))


def from_save(lib, surface, cx, cz, reach, kinds=None, blocks=None, ore=False):
    """What stands within `reach` tiles of a place in the save, on its own ground. The place is the scene's 0, 0."""
    root = bundle() / "surfaces" / surface
    s, chunks = Scene(lib), {}
    with (root / "tiles.jsonl").open() as f:
        for line in f:
            c = json.loads(line)
            if abs(c["cx"] * 32 + 16 - cx) < reach + 24 and abs(c["cy"] * 32 + 16 - cz) < reach + 24:
                chunks[c["cx"], c["cy"]] = c["palette"], c["tiles"]

    def at(x, z):
        x, z = math.floor(x) + cx, math.floor(z) + cz
        c = chunks.get((x // 32, z // 32))
        n = c[0][c[1][(z % 32) * 32 + x % 32]] if c else ""
        return next((b for a, b in (*(blocks or ()), *BLOCKS) if n.startswith(a)), "stone")
    r = reach // 8 * 8 + 8
    s.ground(at, -r, -r, r, r)
    if ore:
        tiles = {}
        with (root / "resources.jsonl").open() as f:
            for line in f:
                for key, spots in json.loads(line)["resources"].items():
                    for x, z, n, *_ in spots:
                        x, z = x // 256 - cx, z // 256 - cz
                        if key in ITEMS and abs(x) < reach and abs(z) < reach:
                            if ITEMS[key]["laid"]["rule"] == "ore":
                                tiles[x, z] = "%s/%d" % (key, laying.ore_step(key, n))
                            else:
                                s.put(key, x + .5, z + .5, 0)
        s.level = len(tiles), s.ore(tiles)
    with (root / "entities.jsonl").open() as f:
        cliffs = {}
        for line in f:
            e = json.loads(line)
            x, z = e["x"] / 256 - cx, e["y"] / 256 - cz
            if "cliff_orientation" in e:
                if e["name"] in ITEMS and abs(x) < reach + 8 and abs(z) < reach + 8 and (not kinds or "cliff" in kinds):
                    cliffs[x, z] = e["name"], e["cliff_orientation"]
                continue
            if e["name"] in ITEMS and abs(x) < reach and abs(z) < reach and (not kinds or e["type"] in kinds or e["name"] in kinds):
                laid = ITEMS[e["name"]]["laid"]
                shape = laying.look(e["name"], e["x"], e["y"]) if "looks" in laid else max(0, e.get("tree_stage", 1) - 1) if ITEMS[e["name"]]["shapes"] else 0
                s.put(e["name"], x, z, shape, None if laid.get("rule") == "wild" else e.get("dir", 0))
    s.cliffs(cliffs)
    return s


def font(size):
    return ImageFont.load_default(size)


def labelled(im, spots, size=22):
    """Words over a picture: [(x, y, words)], centred, on a dark ground so that they read on anything."""
    d = ImageDraw.Draw(im)
    for x, y, s in spots:
        w = d.textlength(s, font(size))
        d.rectangle((x - w / 2 - 8, y - size * .72, x + w / 2 + 8, y + size * .72), (24, 26, 28))
        d.text((x, y), s, (240, 240, 238), font(size), anchor="mm")
    return im
