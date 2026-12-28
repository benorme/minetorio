"""The bench's scenes: small factories, each described once.

`expand(data)` gives them all as plain data (bench/README.md says what the fields
mean). The real game and our core build the same list. Footprints, ingredients and
stack sizes are read from the player's own export, so none of the game's numbers
are written here.

A scene names one change that has to turn it red (`wrong`): `bench.py prove` makes
it on our side only and expects a difference.
"""
import json
from pathlib import Path

N, E, S, W = 0, 4, 8, 12
STEP = {N: (0, -1), E: (1, 0), S: (0, 1), W: (-1, 0)}
MINUTE, TEN = 3600, 36000
BELTS = ["transport-belt", "fast-transport-belt", "express-transport-belt", "turbo-transport-belt"]
ARMS = ["burner-inserter", "inserter", "long-handed-inserter", "fast-inserter", "bulk-inserter", "stack-inserter"]


class Data:
    """What the scenes need to know of the export."""

    def __init__(self, export):
        export = Path(export)
        self.root = json.loads((export / "prototypes.json").read_text())
        self.tiles = {k: v["tiles"] for k, v in json.loads((export / "footprints.json").read_text()).items()}
        self.kinds = {}
        for kind, group in self.root.items():
            for name, v in group.items():
                if isinstance(v, dict) and "collision_box" in v:
                    self.kinds[name] = kind
        self.stack = {}
        for group in self.root.values():
            for name, v in group.items():
                if isinstance(v, dict) and "stack_size" in v:
                    self.stack[name] = v["stack_size"]
        self.save = {}
        for line in (export / "forces.jsonl").read_text().splitlines():
            f = json.loads(line)
            if f["name"] == "player":
                self.save = {
                    "hand": round(f["inserter_stack_size_bonus"]), "bulk_hand": round(f["bulk_inserter_capacity_bonus"]),
                    "belt_stack": round(f["belt_stack_size_bonus"]), "mining": f["mining_drill_productivity_bonus"],
                    "lab_speed": f["laboratory_speed_modifier"], "lab_productivity": f["laboratory_productivity_bonus"],
                    "braking": f["train_braking_force_bonus"],
                }

    def entity(self, name):
        return self.root[self.kinds[name]][name]

    def size(self, name, d=N):
        w, h = self.tiles[name]
        return (h, w) if d % 8 == 4 else (w, h)

    def recipe(self, name):
        r = self.root["recipe"][name]
        listed = lambda v: v if isinstance(v, list) else []
        return listed(r.get("ingredients")), listed(r.get("results"))

    def electric(self, name):
        source = self.entity(name).get("energy_source")
        return isinstance(source, dict) and source.get("type") == "electric"


class Scene:
    def __init__(self, data, name, step, kind, about, ticks=(MINUTE, TEN), bonus=None, luck=False):
        self.data = data
        self.head = {"name": name, "step": step, "kind": kind, "about": about, "ticks": list(ticks)}
        if bonus:
            self.head["bonus"] = data.save if bonus == "save" else bonus
        if luck:
            self.head["luck"] = True
        self.things, self.ground, self.ore, self.recipes = [], [], [], []
        self.wrong = None
        self.sun = 1000

    def put(self, what, x, y, d=N, **more):
        t = {"is": what, "at": [x, y]}
        if d:
            t["dir"] = d
        t.update({k: v for k, v in more.items() if v is not None})
        if "recipe" in t:
            self.recipes.append(t["recipe"])
        self.things.append(t)
        return t

    # --- pieces ---

    def full(self, item, slots=48):
        return [[item, self.data.stack[item] * slots]]

    def chest(self, x, y, item=None, name=None, is_="steel-chest", q=None, slots=48):
        """A full one to take from, or an empty watched one to fill."""
        if item:
            return self.put(is_, x, y, name=name, holds=[[*h, q] if q else h for h in self.full(item, slots)])
        return self.put(is_, x, y, name=name or "out", watch=True)

    def arm(self, x, y, frm, is_="fast-inserter", **more):
        return self.put(is_, x, y, frm, **more)

    def belt(self, x, y, d, n, is_=BELTS[0]):
        dx, dy = STEP[d]
        for i in range(n):
            self.put(is_, x + dx * i, y + dy * i, d)
        return x + dx * n, y + dy * n

    def feed(self, x, y, d, arms, item, is_="bulk-inserter"):
        """Chests and arms on both sides of the first tiles of a belt."""
        dx, dy = STEP[d]
        for i in range(arms):
            bx, by = x + dx * i, y + dy * i
            for side, frm in ((1, (d + 12) % 16), (-1, (d + 4) % 16)):
                sx, sy = STEP[frm]
                self.arm(bx + sx, by + sy, frm, is_)
                self.chest(bx + 2 * sx, by + 2 * sy, item)

    def drain(self, x, y, d, arms, name="out", is_="bulk-inserter", sides=(12, 4)):
        """Arms and chests on both sides of the last tiles of a belt."""
        dx, dy = STEP[d]
        k = 0
        for i in range(arms):
            bx, by = x + dx * i, y + dy * i
            for frm in [(d + side) % 16 for side in sides]:
                sx, sy = STEP[frm]
                self.arm(bx + sx, by + sy, (frm + 8) % 16, is_)
                self.chest(bx + 2 * sx, by + 2 * sy, name="%s%d" % (name, k))
                k += 1

    # --- the end ---

    def taken(self):
        cells = set()
        for t in self.things:
            if "mid" in t:
                continue
            w, h = self.data.size(t["is"], t.get("dir", N))
            cells |= {(t["at"][0] + i, t["at"][1] + j) for i in range(w) for j in range(h)}
        for o in self.ore:
            cells |= {(o["at"][0] + i, o["at"][1] + j) for i in range(o["size"][0]) for j in range(o["size"][1])}
        for g in self.ground:
            cells |= {(g["at"][0] + i, g["at"][1] + j) for i in range(g["size"][0]) for j in range(g["size"][1])}
        return cells

    def power(self):
        """Substations until everything electric is reached, and a panel."""
        need = [t for t in self.things if self.data.electric(t["is"])]
        if not need:
            return
        taken, poles = self.taken(), []
        reach, wire = 9, 18

        def covers(px, py, t):
            w, h = self.data.size(t["is"], t.get("dir", N))
            x, y = t["at"]
            return px + 1 - reach < x + w and px + 1 + reach > x and py + 1 - reach < y + h and py + 1 + reach > y

        xs, ys = [c[0] for c in taken], [c[1] for c in taken]
        spots = [(x, y) for y in range(min(ys) - 4, max(ys) + 5) for x in range(min(xs) - 4, max(xs) + 5)]
        free = lambda x, y, n: all((x + i, y + j) not in taken for i in range(n) for j in range(n))
        while need:
            best = None
            for x, y in spots:
                near = not poles or any((x - a) ** 2 + (y - b) ** 2 <= (wire - 1) ** 2 for a, b in poles)
                if near and free(x, y, 2):
                    n = sum(covers(x, y, t) for t in need)
                    # Towards what is left, if nothing can be reached yet.
                    far = min(abs(x - t["at"][0]) + abs(y - t["at"][1]) for t in need)
                    if best is None or (n, -far) > best[0]:
                        best = ((n, -far), x, y)
            _, x, y = best
            poles.append((x, y))
            self.put("substation", x, y)
            taken |= {(x + i, y + j) for i in range(2) for j in range(2)}
            need = [t for t in need if not covers(x, y, t)]
        x0, y0 = poles[0]
        x, y = next((x, y) for x, y in sorted(spots, key=lambda c: abs(c[0] - x0) + abs(c[1] - y0)) if free(x, y, 3)
                    and abs(x + 1.5 - x0 - 1) < 9 and abs(y + 1.5 - y0 - 1) < 9)
        self.put("solar-panel", x, y)

    def apart(self):
        """The game's scripts build things into each other, a player cannot."""
        seen = {}
        for t in self.things:
            if "mid" not in t:
                w, h = self.data.size(t["is"], t.get("dir", N))
                for c in [(t["at"][0] + i, t["at"][1] + j) for i in range(w) for j in range(h)]:
                    assert c not in seen, "%s: %s stands in %s at %s" % (self.head["name"], t["is"], seen[c], c)
                    seen[c] = t["is"]

    def done(self):
        self.power()
        self.apart()
        cells = self.taken()
        x0, y0 = min(c[0] for c in cells), min(c[1] for c in cells)
        if any("rail" in t["is"] for t in self.things):
            x0, y0 = x0 - x0 % 2, y0 - y0 % 2  # track lies on every second tile
        for t in self.things:
            if "mid" in t:
                t["mid"] = [t["mid"][0] - x0 + 2, t["mid"][1] - y0 + 2]
        for t in self.things + self.ore + self.ground:
            t["at"] = [t["at"][0] - x0 + 2, t["at"][1] - y0 + 2]
        size = [max(c[0] for c in cells) - x0 + 5, max(c[1] for c in cells) - y0 + 5]
        s = dict(self.head, size=size, sun=self.sun, things=self.things)
        for k in ("ground", "ore"):
            if getattr(self, k):
                s[k] = getattr(self, k)
        if self.recipes:
            s["recipes"] = sorted(set(self.recipes))
        if self.wrong:
            s["wrong"] = {"thing": self.things.index(self.wrong[0]), "set": self.wrong[1], "all": len(self.wrong) > 2}
        return s


# --- step 1: one machine in and out ---------------------------------------------

def machine(d, what, recipe, *, q=None, modules=(), beacons=0, beacon_modules=(), arm="fast-inserter", step=1,
            fuel=None, item=None, tag="", bonus=None, luck=False, set_recipe=True, item_q=None, spoil_arm=False):
    """Chests, arms, a machine, an arm, a chest."""
    name = "one-%s-%s%s" % (what, recipe, tag)
    s = Scene(d, name, step, "machine", "%s makes %s" % (what, recipe), bonus=bonus, luck=luck)
    w, h = d.size(what)
    ins = [i["name"] for i in d.recipe(recipe)[0] if i["type"] == "item"]
    x, y = 0, 0
    m = s.put(what, x, y, name="machine", q=q, recipe=recipe if set_recipe else None, modules=list(modules) or None,
              fuel=[[fuel, d.stack[fuel]]] if fuel else None)
    if not set_recipe:
        s.recipes.append(recipe)
    places = [(x - 1, y + i, W) for i in range(h)] + [(x + i, y - 1, N) for i in range(w)]
    for item, (ax, ay, frm) in zip(ins, places):
        dx, dy = STEP[frm]
        s.arm(ax, ay, frm, arm)
        s.chest(ax + dx, ay + dy, item, name="in-" + item, q=item_q)
    out = s.arm(x + w, y, W, arm)
    s.chest(x + w + 1, y)
    for i in range(beacons):
        s.put("beacon", x + 4 * i, y + h + 1, modules=list(beacon_modules))
    # Luck hides a small change.
    s.wrong = (m, {"q": None if q not in (None, "normal") else "legendary" if luck else "uncommon"})
    if spoil_arm:
        s.wrong = (out, {"is": "inserter"})
    return s.done()


def drill(d, what, ore, *, q=None, modules=(), to="chest", tag="", bonus=None, luck=False, amount=100000, fuel=None):
    s = Scene(d, "one-%s-%s%s" % (what, ore, tag), 1, "drill", "%s on %s" % (what, ore), bonus=bonus, luck=luck)
    w, h = d.size(what)
    m = s.put(what, 0, 0, N, q=q, name="machine", modules=list(modules) or None, fuel=[[fuel, d.stack[fuel]]] if fuel else None)
    # Where it puts what it mined, facing north.
    vx, vy = d.entity(what)["vector_to_place_result"]
    ox, oy = int((w / 2 + vx) // 1), int((h / 2 + vy) // 1)
    s.chest(ox, oy)
    s.ore.append({"is": ore, "at": [0, 0], "size": [w, h], "amount": amount})
    s.wrong = (m, {"modules": [["speed-module", 1]]}) if d.entity(what).get("module_slots") else (m, {"is": "electric-mining-drill"})
    return s.done()


def machines(d):
    asm = ["assembling-machine-1", "assembling-machine-2", "assembling-machine-3"]
    for what in asm:
        for recipe in ("iron-gear-wheel", "copper-cable", "electronic-circuit", "transport-belt", "engine-unit"):
            yield machine(d, what, recipe)
    for what in ("stone-furnace", "steel-furnace"):
        for recipe in ("iron-plate", "steel-plate", "stone-brick"):
            yield machine(d, what, recipe, fuel="coal", set_recipe=False)
    for recipe in ("iron-plate", "copper-plate", "steel-plate", "stone-brick", "lithium-plate"):
        yield machine(d, "electric-furnace", recipe, set_recipe=False)
    for what, recipe in (("electromagnetic-plant", "copper-cable"), ("electromagnetic-plant", "electronic-circuit"),
                         ("foundry", "transport-belt"), ("biochamber", "iron-gear-wheel")):
        if what != "biochamber":
            yield machine(d, what, recipe)
    # The machine is to be the slowest link, here and with the modules.
    quick = {"arm": "bulk-inserter", "bonus": "save"}
    yield machine(d, "centrifuge", "kovarex-enrichment-process")
    yield machine(d, "centrifuge", "uranium-processing", luck=True)
    for recipe in ("metallic-asteroid-crushing", "carbonic-asteroid-crushing", "oxide-asteroid-crushing"):
        yield machine(d, "crusher", recipe, luck=True, **quick)
    for item in ("engine-unit", "advanced-circuit", "low-density-structure"):
        yield machine(d, "recycler", item + "-recycling", luck=True, set_recipe=False, **quick)
    # Modules, beacons, quality.
    gear, slow = "iron-gear-wheel", "engine-unit"
    fast, more = [["speed-module-3", 4]], [["productivity-module-3", 4]]
    yield machine(d, asm[2], slow, modules=[["speed-module", 4]], tag="+speed")
    yield machine(d, asm[2], slow, modules=fast, tag="+speed3")
    yield machine(d, asm[2], slow, modules=more, tag="+prod3")
    yield machine(d, asm[2], slow, modules=[["efficiency-module-2", 4]], tag="+eff2")
    yield machine(d, asm[2], gear, modules=[["quality-module-3", 4]], tag="+qual3", luck=True, **quick)
    yield machine(d, asm[2], slow, modules=[["speed-module-3", 4, "legendary"]], q="legendary", tag="+speed3-legendary")
    yield machine(d, asm[2], slow, beacons=1, beacon_modules=[["speed-module-3", 2]], tag="+beacon")
    yield machine(d, asm[2], slow, modules=more, beacons=2, beacon_modules=[["speed-module-3", 2]], tag="+prod3-beacons2")
    # Faster than its arms: how they take from a machine that has never much ready.
    for arm in ("fast-inserter", "bulk-inserter", "stack-inserter"):
        yield machine(d, asm[2], gear, modules=[["speed-module-3", 4, "legendary"]], q="legendary", tag="+speed3-legendary-" + arm, arm=arm, spoil_arm=True)
    for q in ("uncommon", "rare", "epic", "legendary"):
        yield machine(d, asm[1], gear, q=q, tag="-" + q)
    yield machine(d, "electric-furnace", "iron-plate", set_recipe=False, modules=[["productivity-module-3", 2]], tag="+prod3")
    yield machine(d, "electric-furnace", "iron-plate", set_recipe=False, item_q="rare", tag="-of-rare-ore")
    # Drills.
    for ore in ("iron-ore", "copper-ore", "coal", "stone"):
        yield drill(d, "electric-mining-drill", ore)
    for ore in ("iron-ore", "stone"):
        yield drill(d, "burner-mining-drill", ore, fuel="coal")
    for ore in ("iron-ore", "tungsten-ore", "calcite"):
        yield drill(d, "big-mining-drill", ore)
    yield drill(d, "big-mining-drill", "scrap")
    yield drill(d, "electric-mining-drill", "iron-ore", bonus="save", tag="+research")
    yield drill(d, "electric-mining-drill", "iron-ore", modules=[["speed-module-3", 3]], tag="+speed3")
    yield drill(d, "electric-mining-drill", "iron-ore", modules=[["quality-module-3", 3]], tag="+qual3", luck=True)
    yield drill(d, "big-mining-drill", "iron-ore", modules=[["quality-module-3", 4]], tag="+qual3", luck=True)
    yield drill(d, "electric-mining-drill", "iron-ore", amount=20, tag="-runs-out")
    yield drill(d, "big-mining-drill", "iron-ore", q="legendary", tag="-legendary")


# --- step 2: machines onto a belt ------------------------------------------------

# Bulk arms feed and empty the belts, twelve at a time. A stack arm would wait for
# a full hand, and the scene would show the arm and not the belt.
HANDS = {"bulk_hand": 11}


def producer(s, x, y, side, arm, what="assembling-machine-3", recipe="iron-gear-wheel", belt_y=0):
    """A machine at one side of an eastward belt with a chest behind it."""
    w, h = s.data.size(what)
    ins = [i["name"] for i in s.data.recipe(recipe)[0] if i["type"] == "item"]
    if side == N:
        m = s.put(what, x, belt_y - 1 - h, recipe=recipe)
        s.arm(x + 1, belt_y - 1, N, arm)
        for i, item in enumerate(ins):
            s.arm(x + i, belt_y - 2 - h, N, arm)
            s.chest(x + i, belt_y - 3 - h, item)
    else:
        m = s.put(what, x, belt_y + 2, recipe=recipe)
        s.arm(x + 1, belt_y + 1, S, arm)
        for i, item in enumerate(ins):
            s.arm(x + i, belt_y + 2 + h, S, arm)
            s.chest(x + i, belt_y + 3 + h, item)
    return m


def onto_belts(d):
    # Behind the first kind of assembler the machine is the slowest link, behind the third its arm.
    for belt, what in zip(BELTS, ("assembling-machine-1", "assembling-machine-3")):
        for tag, sides in (("same-lane", (N, N)), ("both-lanes", (N, S))):
            s = Scene(d, "two-%s-%s" % (tag, belt), 2, "onto a belt", "two assemblers onto one belt, " + tag, bonus=HANDS)
            ms = [producer(s, 4 * i, 0, side, "fast-inserter", what) for i, side in enumerate(sides)]
            s.belt(0, 0, E, 24, belt)
            s.drain(20, 0, E, 4)
            s.wrong = (ms[0], {"q": "uncommon"}) if what.endswith("1") else (s.things[2], {"is": "inserter"})
            yield s.done()
    s = Scene(d, "two-from-the-side", 2, "onto a belt", "one assembler's belt runs into the side of another's", bonus=HANDS)
    producer(s, 0, 0, N, "fast-inserter", "assembling-machine-1")
    s.belt(0, 0, E, 24)
    s.drain(20, 0, E, 4)
    m = producer(s, 0, 0, S, "fast-inserter", "assembling-machine-1", belt_y=8)
    s.belt(0, 8, E, 10)
    s.belt(10, 8, N, 8)
    s.wrong = (m, {"q": "uncommon"})
    yield s.done()
    for k, belt in enumerate(BELTS):
        many = 4 * (k + 1)
        s = Scene(d, "full-of-cable-" + belt, 2, "onto a belt", "%d assemblers fill a %s" % (2 * many, belt), bonus=HANDS)
        for i in range(many):
            producer(s, 3 * i, 0, N, "bulk-inserter", recipe="copper-cable")
            producer(s, 3 * i, 0, S, "bulk-inserter", recipe="copper-cable")
        n = 3 * many + 4
        s.belt(0, 0, E, n, belt)
        arms = 3 * (k + 1)
        end = n
        s.belt(end, 0, E, arms, belt)
        s.drain(end, 0, E, arms)
        s.wrong = (next(t for t in s.things if t["is"] == belt), {"is": BELTS[k - 1] if k else BELTS[1]}, "all")
        yield s.done()


# --- step 3: belts by themselves ---------------------------------------------------

def line(d, belt, tag, about, lay, k, one_side=False):
    """Chests feed a belt, `lay` leads it on and says where it ends."""
    s = Scene(d, "belt-%s-%s" % (tag, belt), 3, "belt", about, bonus=HANDS)
    arms = 3 * (k + 1)
    s.feed(0, 0, E, arms, "iron-plate")
    s.belt(0, 0, E, arms, belt)
    first = next(t for t in s.things if t["is"] == belt)
    ends = lay(s, arms, 0)
    for i, (x, y, dd) in enumerate(ends):
        # Two arms across from each other would fight for one lane: a question of arms.
        n = 2 * arms if one_side else arms
        s.belt(x, y, dd, n, belt)
        s.drain(x, y, dd, n, name="out%s-" % "abcd"[i] if len(ends) > 1 else "out", sides=(12,) if one_side else (12, 4))
    s.wrong = (first, {"is": BELTS[k - 1] if k else BELTS[1]}, "all")
    return s.done()


def belts(d):
    for k, belt in enumerate(BELTS):
        stem = belt.replace("transport-belt", "")
        under, split = stem + "underground-belt", stem + "splitter"

        def straight(s, x, y):
            return [(*s.belt(x, y, E, 20, belt), E)]

        def curves(s, x, y):
            for _ in range(3):
                x, y = s.belt(x, y, E, 3, belt)
                x, y = s.belt(x, y, S, 3, belt)
                x, y = s.belt(x, y, E, 3, belt)
                x, y = s.belt(x, y, N, 3, belt)
            return [(*s.belt(x, y, E, 3, belt), E)]

        def blocked(s, x, y):
            x, y = s.belt(x, y, E, 12, belt)
            s.put(belt, x, y, E, later=1800)
            return [(x + 1, y, E)]

        def below(s, x, y):
            far = s.data.entity(under)["max_distance"]
            for _ in range(2):
                s.put(under, x, y, E, type="input")
                s.put(under, x + far, y, E, type="output")
                x, y = s.belt(x + far + 1, y, E, 2, belt)
            return [(x, y, E)]

        def fork(s, x, y):
            s.put(split, x, y, E)
            return [(*s.belt(x + 1, y, E, 3, belt), E), (*s.belt(*s.belt(x + 1, y + 1, S, 8, belt), E, 3, belt), E)]

        def fork_first(s, x, y):
            s.put(split, x, y, E, splitter={"out": "left"})
            return [(*s.belt(x + 1, y, E, 3, belt), E), (*s.belt(*s.belt(x + 1, y + 1, S, 8, belt), E, 3, belt), E)]

        def into_side(s, x, y):
            x, y = s.belt(x, y, E, 4, belt)
            s.belt(x, y - 2, S, 2, belt)
            x, y = s.belt(x, y, S, 5, belt)
            return [(x, y, S)]

        yield line(d, belt, "straight", "as much as it carries, straight", straight, k)
        yield line(d, belt, "curves", "round twelve bends", curves, k)
        yield line(d, belt, "below", "twice under ground, as far as it goes", below, k)
        yield line(d, belt, "fork", "a splitter halves it", fork, k)
        yield line(d, belt, "fork-left-first", "a splitter with an output that comes first", fork_first, k)
        yield line(d, belt, "side", "into the side of another", into_side, k, one_side=True)
        yield line(d, belt, "freed", "its last piece is laid after half a minute", blocked, k)

    s = Scene(d, "belt-sorted-by-splitter", 3, "belt", "a splitter takes one of two items out", bonus=HANDS)
    s.feed(0, 0, E, 2, "iron-plate")
    for t in [t for t in s.things if t["is"] == "steel-chest"][:2]:
        t["holds"] = s.full("copper-plate")
    s.belt(0, 0, E, 6)
    f = s.put("splitter", 6, 0, E, splitter={"out": "left", "filter": "copper-plate"})
    s.belt(7, 0, E, 6)
    s.drain(9, 0, E, 4, name="left")
    s.belt(*s.belt(7, 1, S, 8), E, 6)
    s.drain(9, 9, E, 4, name="right")
    s.wrong = (f, {"splitter": {"out": "right", "filter": "copper-plate"}})
    yield s.done()

    s = Scene(d, "belt-two-into-one", 3, "belt", "a splitter with an input that comes first joins two belts", bonus=HANDS)
    s.feed(0, 0, E, 3, "iron-plate")
    s.belt(0, 0, E, 6)
    s.feed(0, 6, E, 3, "copper-plate")
    s.belt(*s.belt(0, 6, E, 5), N, 5)
    s.belt(5, 1, E, 1)
    f = s.put("splitter", 6, 0, E, splitter={"in": "left"})
    s.belt(7, 0, E, 10)
    s.drain(11, 0, E, 6)
    s.wrong = (f, {"splitter": {"in": "right"}})
    yield s.done()


# --- step 4: arms ----------------------------------------------------------------------

def arms(d):
    for bonus in (None, "save"):
        tag = "+research" if bonus else ""
        for arm in ARMS:
            r = 2 if arm.startswith("long") else 1
            fuel = [["coal", 50]] if arm.startswith("burner") else None
            better = {"q": "uncommon"}

            s = Scene(d, "arm-chest-chest-%s%s" % (arm, tag), 4, "arm", "from chest to chest", bonus=bonus)
            s.chest(0, 0, "iron-plate", name="in")
            a = s.arm(r, 0, W, arm, name="arm", fuel=fuel)
            s.chest(2 * r, 0)
            s.wrong = (a, better)
            yield s.done()

            s = Scene(d, "arm-chest-belt-%s%s" % (arm, tag), 4, "arm", "from a chest onto a belt that runs on", bonus=bonus)
            s.chest(0, 0, "iron-plate", name="in")
            a = s.arm(r, 0, W, arm, name="arm", fuel=fuel)
            s.belt(2 * r, 0, S, 12, BELTS[2])
            s.drain(2 * r, 9, S, 3)
            s.wrong = (a, better)
            yield s.done()

            s = Scene(d, "arm-belt-chest-%s%s" % (arm, tag), 4, "arm", "from a full moving belt into a chest", bonus=bonus)
            s.feed(0, 0, E, 2, "iron-plate")
            s.belt(0, 0, E, 16)
            a = s.arm(6, r, N, arm, name="arm", fuel=fuel)
            s.chest(6, 2 * r)
            s.drain(12, 0, E, 4, name="end")
            s.wrong = (a, better)
            yield s.done()

            s = Scene(d, "arm-end-of-belt-chest-%s%s" % (arm, tag), 4, "arm", "from the standing end of a full belt", bonus=bonus)
            s.feed(0, 0, E, 2, "iron-plate")
            s.belt(0, 0, E, 8)
            a = s.arm(7, r, N, arm, name="arm", fuel=fuel)
            s.chest(7, 2 * r)
            s.wrong = (a, better)
            yield s.done()


# --- step 6: trains --------------------------------------------------------------------

class Track(Scene):
    """A straight track from west to east with a locomotive standing on it at 40."""
    def __init__(self, d, name, about, long, bonus=None):
        super().__init__(d, name, 6, "train", about, ticks=(600, 6000), bonus=bonus)
        for x in range(0, long, 2):
            self.put("straight-rail", x, 0, E)

    def station(self, x, name):
        self.put("train-stop", x, 2, E, station=name)

    def signal(self, x):
        """For trains going east, at an even place."""
        self.put("rail-signal", x, 2, W)

    def train(self, at, name, orders, fuel, engines=1, wagons=0, loaded=False):
        burn = [[fuel, min(self.data.stack[fuel], 50)]]
        for i in range(engines):
            more = {} if i else {"name": name, "orders": orders, "trace": True}
            t = self.put("locomotive", 40, 0, E, mid=[at - 7 * i, 1], fuel=burn, **more)
            first = t if i == 0 else first
        for i in range(wagons):
            holds = self.full("iron-plate", 40) if loaded else None
            self.put("cargo-wagon", 40, 0, E, mid=[at - 7 * (engines + i), 1], holds=holds)
        self.wrong = (first, {"fuel": [["wood", 50]] if fuel != "coal" else [["solid-fuel", 50]]}, "all")


def trains(d):
    """A train at rest leaves for a station at the end of a straight track."""
    fuels = ("coal", "solid-fuel", "rocket-fuel", "nuclear-fuel")
    cases = [(1, n, fuel, False, None) for n in (0, 2, 4) for fuel in fuels]
    cases += [(1, n, fuel, True, None) for n in (2, 4) for fuel in ("coal", "nuclear-fuel")]
    cases += [(1, n, "nuclear-fuel", False, "save") for n in (0, 4)]
    # The make-up of every train in the imported factory.
    cases += [(5, 16, fuel, True, "save") for fuel in ("coal", "rocket-fuel")]
    for engines, wagons, fuel, loaded, bonus in cases:
        name = "train-%d+%d-%s%s%s" % (engines, wagons, fuel, "-full" if loaded else "", "+research" if bonus else "")
        about = "%d locomotives with %d wagons on %s" % (engines, wagons, fuel)
        s = Track(d, name, about, 2400, bonus)
        s.station(2392, "far")
        s.train(40 if engines == 1 else 180, "engine", ["far"], fuel, engines, wagons, loaded)
        yield s.done()

    # Too short for full speed: when does it turn from pulling to braking?
    for way in (8, 20, 50, 110, 230):
        for fuel in ("coal", "nuclear-fuel"):
            s = Track(d, "train-hop-%d-%s" % (way, fuel), "%d tiles to the next station on %s" % (way, fuel), 360)
            s.station(42 + way, "far")
            s.train(40, "engine", ["far"], fuel, wagons=2)
            yield s.done()

    s = Track(d, "train-three-stations", "three stations in a row, a second at each", 800)
    for x, name in ((92, "a"), (222, "b"), (700, "far")):
        s.station(x, name)
    s.train(40, "engine", [["a", 60], ["b", 60], "far"], "rocket-fuel", wagons=2)
    yield s.done()

    s = Track(d, "train-behind-another", "one waits at a red signal until the one before it leaves its station", 1300)
    s.station(500, "a")
    s.station(1200, "far")
    s.signal(300)
    s.signal(504)
    s.signal(1000)
    s.train(40, "engine", ["a"], "rocket-fuel", wagons=2)
    s.train(120, "before", [["a", 900], "far"], "rocket-fuel", wagons=2)
    yield s.done()

    # How far before a red signal does it brake? Two tiles apart, for the places between two ticks.
    for x in range(200, 212, 2):
        s = Track(d, "train-red-signal-%d" % x, "stops at a signal, someone stands behind it", 360)
        s.station(350, "far")
        s.signal(x)
        s.train(40, "engine", ["far"], "rocket-fuel", wagons=1)
        wrong = s.wrong
        s.train(280, "before", None, "rocket-fuel")
        s.wrong = wrong
        yield s.done()

    s = Track(d, "train-past-signals", "past nine signals that are all green", 1300)
    s.station(1200, "far")
    for x in range(100, 1000, 100):
        s.signal(x)
    s.train(40, "engine", ["far"], "nuclear-fuel", wagons=2)
    yield s.done()


def expand(data):
    all_ = [s for part in (machines, onto_belts, belts, arms, trains) for s in part(data)]
    names = [s["name"] for s in all_]
    double = {n for n in names if names.count(n) > 1}
    assert not double, "two scenes called %s" % sorted(double)
    return all_
