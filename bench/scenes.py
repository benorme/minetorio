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
        self.save, self.robots = {}, {}
        for line in (export / "forces.jsonl").read_text().splitlines():
            f = json.loads(line)
            if f["name"] == "player":
                self.save = {
                    "hand": round(f["inserter_stack_size_bonus"]), "bulk_hand": round(f["bulk_inserter_capacity_bonus"]),
                    "belt_stack": round(f["belt_stack_size_bonus"]), "mining": f["mining_drill_productivity_bonus"],
                    "lab_speed": f["laboratory_speed_modifier"], "lab_productivity": f["laboratory_productivity_bonus"],
                    "braking": f["train_braking_force_bonus"],
                }
                self.robots = {"robot_cargo": round(f["worker_robots_storage_bonus"]), "robot_speed": f["worker_robots_speed_modifier"]}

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


STEPS = {1: "One machine: a chest, an arm, the machine, an arm, a chest", 2: "Machines onto a belt",
         3: "Belts by themselves", 4: "Arms", 5: "Fluids, power, labs and rockets", 6: "Trains, robots, circuits, defence, space"}


def plain(name):
    return name.replace("-", " ")


def with_modules(modules):
    return " and ".join("%d x %s%s" % (m[1], m[2] + " " if len(m) > 2 else "", plain(m[0])) for m in modules)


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
        self.bare = set()  # tiles that have to stay empty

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
        return cells | self.bare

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
        seen = {c: "a tile to stay bare" for c in self.bare}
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
            fuel=None, item=None, tag="", bonus=None, luck=False, set_recipe=True, item_q=None, spoil_arm=False, emptied=True,
            crafts=None):
    """Chests, arms, a machine, an arm, a chest; or nothing that takes away what it makes."""
    name = "%s-%s-%s%s" % ("one" if emptied else "unemptied", what, recipe, tag)
    about = plain("%s%s: %s" % (q + " " if q else "", what, recipe))
    about += "".join([", with " + with_modules(modules) if modules else "",
                      ", beside %d beacon%s with %s each" % (beacons, "s" * (beacons > 1), with_modules(beacon_modules)) if beacons else "",
                      ", from %s goods" % item_q if item_q else "",
                      ", emptied by a " + plain(arm) if spoil_arm else "",
                      "" if emptied else ", and nobody takes away what it makes",
                      ", with goods for %d crafts and a bonus of 50 %%" % crafts if crafts else ""])
    s = Scene(d, name, step, "machine", about, bonus=bonus, luck=luck, ticks=(MINUTE, TEN) if emptied else (600, MINUTE))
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
        source = s.chest(ax + dx, ay + dy, item, name="in-" + item, q=item_q)
        if crafts:
            source["holds"] = [[item, crafts * next(i["amount"] for i in d.recipe(recipe)[0] if i["name"] == item)]]
    if emptied:
        out = s.arm(x + w, y, W, arm)
        s.chest(x + w + 1, y)
    for i in range(beacons):
        s.put("beacon", x + 4 * i, y + h + 1, modules=list(beacon_modules))
    # Luck hides a small change.
    s.wrong = (m, {"q": None if q not in (None, "normal") else "legendary" if luck else "uncommon"})
    if spoil_arm:
        s.wrong = (out, {"is": "inserter"})
    if not emptied or crafts:
        s.wrong = (source, {"holds": []})
    return s.done()


def drill(d, what, ore, *, q=None, modules=(), to="chest", tag="", bonus=None, luck=False, amount=100000, fuel=None):
    s = Scene(d, "one-%s-%s%s" % (what, ore, tag), 1, "drill", plain("%s%s: %s" % (q + " " if q else "", what, ore))
              + (", with " + with_modules(modules) if modules else "") + (", with the save's research" if bonus else "")
              + (", until it runs out" if amount < 1000 else ""), bonus=bonus, luck=luck)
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
    # The bonus is due with the last craft, and no other follows.
    for what, recipe in (("foundry", "transport-belt"), ("electromagnetic-plant", "copper-cable")):
        yield machine(d, what, recipe, crafts=2, tag="-two-crafts")
    # Where nobody empties it: how much a machine makes before it stops.
    for what, recipe in ((asm[1], gear), (asm[1], "copper-cable"), (asm[2], "copper-cable"), ("electromagnetic-plant", "copper-cable"),
                         ("foundry", "transport-belt"), ("centrifuge", "uranium-processing")):
        yield machine(d, what, recipe, emptied=False, luck=what == "centrifuge")
    yield machine(d, asm[2], "copper-cable", modules=more, tag="+prod3", emptied=False)
    yield machine(d, asm[2], gear, modules=[["speed-module-3", 4, "legendary"]], q="legendary", tag="+speed3-legendary", emptied=False)
    yield machine(d, "stone-furnace", "iron-plate", fuel="coal", set_recipe=False, emptied=False)
    yield machine(d, "electric-furnace", "steel-plate", set_recipe=False, emptied=False)
    yield machine(d, "crusher", "metallic-asteroid-crushing", luck=True, emptied=False)
    # Drills.
    for ore in ("iron-ore", "copper-ore", "coal", "stone"):
        yield drill(d, "electric-mining-drill", ore)
    for ore in ("iron-ore", "copper-ore", "coal", "stone"):
        yield drill(d, "burner-mining-drill", ore, fuel="coal")
        yield drill(d, "burner-mining-drill", ore, fuel="wood", tag="-wood")
    for ore in ("iron-ore", "tungsten-ore", "calcite"):
        yield drill(d, "big-mining-drill", ore)
    yield drill(d, "big-mining-drill", "scrap")
    yield drill(d, "electric-mining-drill", "iron-ore", bonus="save", tag="+research")
    yield drill(d, "electric-mining-drill", "iron-ore", modules=[["speed-module-3", 3]], tag="+speed3")
    yield drill(d, "electric-mining-drill", "iron-ore", modules=[["quality-module-3", 3]], tag="+qual3", luck=True)
    yield drill(d, "big-mining-drill", "iron-ore", modules=[["quality-module-3", 4]], tag="+qual3", luck=True)
    yield drill(d, "electric-mining-drill", "iron-ore", amount=20, tag="-runs-out")
    yield drill(d, "big-mining-drill", "iron-ore", q="legendary", tag="-legendary")


# Those that put out by themselves what they make: `vector_to_place_result` in their prototypes.
def outlets(d):
    """A recycler and the drills before a belt, a chest, a machine, and nothing."""
    # Goods that come apart without chance: 13 pieces of three kinds in 150 ticks; 2 plates in under 4.
    slow, quick = "laser-turret", "iron-chest"

    def start(what, tag, about, *, item=slow, ore="iron-ore", bonus=None, luck=False, d_=N, modules=None, ticks=(MINUTE, TEN)):
        """The machine at 0,0 and the tile before its outlet."""
        name = "out-%s-%s" % (what, tag)
        goods = item if what == "recycler" else ore
        s = Scene(d, name, 1, "outlet", "%s, %s: %s" % (plain(what), plain(goods), about), bonus={**HANDS, **(d.save if bonus else {})},
                  luck=luck, ticks=ticks)
        w, h = d.size(what)
        fuel = [["coal", 50]] if what.startswith("burner") else None
        s.machine = s.put(what, 0, 0, d_, name="machine", look=1200, modules=modules, fuel=fuel)
        s.wrong = {"recycler": (s.machine, {"q": "uncommon"}), "burner-mining-drill": (s.machine, {"is": "stone-furnace"})}.get(
            what, (s.machine, {"modules": [["speed-module", 1]]}))
        vx, vy = d.entity(what)["vector_to_place_result"]
        for _ in range(d_ // 4):
            vx, vy = -vy, vx
        if d_ % 8:
            w, h = h, w
        if what == "recycler":
            s.recipes.append(item + "-recycling")
            # From the two sides that are neither its outlet nor across from it.
            for i in (1, 2):
                for side in (-1, 1):
                    at, frm = ((w if side > 0 else -1, i), E if side > 0 else W) if not d_ % 8 else ((i, h if side > 0 else -1), S if side > 0 else N)
                    dx, dy = STEP[frm]
                    s.arm(*at, frm, "bulk-inserter")
                    s.chest(at[0] + dx, at[1] + dy, item, name="in-%d%s" % (i, "ab"[side > 0]))
        else:
            s.ore.append({"is": ore, "at": [0, 0], "size": [w, h], "amount": 100000})
        return s, int((w / 2 + vx) // 1), int((h / 2 + vy) // 1)

    def across(s, x, y, way, belt=BELTS[0], **more):
        """A belt that passes the outlet, two tiles before it and on to arms that clear it."""
        dx, dy = STEP[way]
        s.belt(x - 2 * dx, y - 2 * dy, way, 18, belt)
        front(s, x, y)
        s.drain(x + 12 * dx, y + 12 * dy, way, 3)

    def front(s, x, y):
        for t in s.things:
            if t["at"] == [x, y]:
                t.update(name="front", look=1200)

    drills = ("electric-mining-drill", "burner-mining-drill", "big-mining-drill")
    for what in ("recycler", *drills):
        for way, said in ((E, "to the right"), (W, "to the left")):
            s, x, y = start(what, "belt-" + {E: "right", W: "left"}[way], "onto a belt that passes " + said)
            across(s, x, y, way)
            yield s.done()
        s, x, y = start(what, "belt-away", "onto a belt that leads away from it")
        s.belt(x, y, N, 14)
        front(s, x, y)
        s.drain(x, y - 8, N, 3)
        yield s.done()
        s, x, y = start(what, "belt-towards", "onto the end of a belt that comes towards it", ticks=(MINUTE,))
        s.belt(x, y - 5, S, 6)
        front(s, x, y)
        yield s.done()
        s, x, y = start(what, "belt-freed", "onto a belt that stands still for 15 seconds", ticks=(MINUTE,))
        s.belt(x, y, E, 14)
        front(s, x, y)
        next(t for t in s.things if t["at"] == [x + 3, y])["later"] = 900
        s.machine["look"] = MINUTE
        s.drain(x + 8, y, E, 3)
        yield s.done()
        s, x, y = start(what, "nothing", "nothing in front of it", ticks=(MINUTE,))
        s.bare.add((x, y))
        if what != "recycler":
            s.wrong = (s.machine, {"is": "electric-furnace"})  # one piece lies there at any speed
        yield s.done()
        s, x, y = start(what, "machine-refuses", "before a machine that has no use for it", ticks=(MINUTE,))
        after = s.put("assembling-machine-2", x, y - 2, recipe="copper-cable", name="next", look=600)
        s.recipes.append("inserter")
        s.wrong = (after, {"recipe": "inserter"} if what == "recycler" else {"is": "electric-furnace", "recipe": None})
        yield s.done()

    # Onto a splitter: each of its exits has chests of its own.
    def exits(s, x, y, way, side, full=False):
        """A splitter whose half on `side` (4 is right) lies before the outlet."""
        dx, dy = STEP[way]
        rx, ry = STEP[(way + 4) % 16]
        rows = {side: (x, y), 16 - side: (x + (rx if side == 12 else -rx), y + (ry if side == 12 else -ry))}
        s.put("splitter", min(r[0] for r in rows.values()), min(r[1] for r in rows.values()), way)
        s.belt(x - 2 * dx, y - 2 * dy, way, 2)
        for at, (bx, by) in rows.items():
            s.belt(bx + dx, by + dy, way, 14)
            if not (full and at == side):
                s.drain(bx + 12 * dx, by + 12 * dy, way, 3, name={12: "left", 4: "right"}[at], sides=(at,))

    for what in ("recycler", *drills):
        for way, side, said in ((E, 4, "right"), (W, 12, "left")):
            s, x, y = start(what, "splitter-" + said, "onto a splitter that passes to the " + said)
            exits(s, x, y, way, side)
            yield s.done()
        s, x, y = start(what, "splitter-one-full", "onto a splitter whose nearer exit is full")
        exits(s, x, y, E, 4, full=True)
        yield s.done()
        s, x, y = start(what, "splitter-away", "onto a splitter that leads away from it")
        s.put("splitter", x, y, N)
        for k in (0, 1):
            s.belt(x + k, y - 1, N, 13)
            s.drain(x + k, y - 11, N, 3, name=("left", "right")[k], sides=((12, 4)[k],))
        yield s.done()

    # The recycler, faster than a belt, and into a chest.
    for item, name in ((slow, "three-kinds"), (quick, "one-kind")):
        s, x, y = start("recycler", "chest-" + name, "into a chest", item=item)
        s.chest(x, y, name="out")["look"] = 1200
        yield s.done()
    for belt in (BELTS[0], BELTS[2]):
        s, x, y = start("recycler", "too-much-for-" + belt, "onto a %s that cannot take it all" % plain(belt), item=quick)
        across(s, x, y, E, belt)
        s.wrong = (next(t for t in s.things if t["is"] == belt), {"is": BELTS[1]}, "all")
        yield s.done()
    s, x, y = start("recycler", "chest-one-slot", "into a chest with one open slot", ticks=(MINUTE,))
    c = s.chest(x, y, name="out")
    c["bar"], c["look"] = 1, 1200
    yield s.done()
    for d_ in (E, S, W):
        s, x, y = start("recycler", "chest-facing-" + {E: "east", S: "south", W: "west"}[d_], "into a chest, turned " + {E: "east", S: "south", W: "west"}[d_], d_=d_, ticks=(MINUTE,))
        s.chest(x, y, name="out")["look"] = 1200
        yield s.done()
        s, x, y = start("recycler", "belt-facing-" + {E: "east", S: "south", W: "west"}[d_], "onto a belt that passes, turned " + {E: "east", S: "south", W: "west"}[d_], d_=d_, ticks=(MINUTE,))
        across(s, x, y, (d_ + 4) % 16)
        yield s.done()
    # Into machines: all of it wanted, one of three kinds wanted, and taken apart again.
    s, x, y = start("recycler", "machine-takes-all", "into an assembler that makes gears", item=quick)
    s.wrong = (s.put("assembling-machine-2", x, y - 2, recipe="iron-gear-wheel", name="next", look=600), {"q": "uncommon"})
    s.arm(x + 1, y - 3, S)
    s.chest(x + 1, y - 4)
    yield s.done()
    s, x, y = start("recycler", "machine-takes-one-kind", "into an assembler that wants only the circuits", ticks=(MINUTE,))
    s.put("assembling-machine-2", x, y - 2, recipe="inserter", name="next", look=600)
    yield s.done()
    s, x, y = start("recycler", "recycler", "into a second recycler, and that into a chest", luck=True)
    s.put("recycler", x, y - 3, name="next", look=1200)
    s.recipes += [i["name"] + "-recycling" for i in d.recipe(slow + "-recycling")[1]]
    s.chest(x, y - 4, name="out")["look"] = 1200
    yield s.done()
    # What chance and quality do to the order.
    for tag, item, modules in (("scrap", "scrap", None), ("quality", slow, [["quality-module-3", 4]])):
        about = {"scrap": "", "quality": "with 4 x quality module 3, "}[tag]
        s, x, y = start("recycler", "belt-" + tag, about + "onto a belt that passes", item=item, luck=True, modules=modules)
        across(s, x, y, E)
        yield s.done()
        s, x, y = start("recycler", "chest-" + tag, about + "into a chest", item=item, luck=True, modules=modules)
        s.chest(x, y, name="out")["look"] = 1200
        yield s.done()
    # Drills before a machine that melts what they bring, and the big one with stacks on belts.
    for what in drills:
        s, x, y = start(what, "furnace", "into a furnace")
        after = s.put("electric-furnace", x, y - 2, name="next", look=600)
        if what.startswith("big"):
            s.wrong = (after, {"q": "uncommon"})  # it has more ore than it can melt
        s.arm(x + 1, y - 3, S)
        s.chest(x + 1, y - 4)
        yield s.done()
    s, x, y = start("big-mining-drill", "belt-stacks", "onto a belt that passes, with the save's research", bonus=True)
    across(s, x, y, E)
    yield s.done()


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
            s = Scene(d, "two-%s-%s" % (tag, belt), 2, "onto a belt", "two assemblers onto one %s, %s" % (plain(belt), plain(tag)), bonus=HANDS)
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
        s = Scene(d, "full-of-cable-" + belt, 2, "onto a belt", "%d assemblers fill one %s" % (2 * many, plain(belt)), bonus=HANDS)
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
    s = Scene(d, "belt-%s-%s" % (tag, belt), 3, "belt", plain(belt) + ": " + about, bonus=HANDS)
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

            s = Scene(d, "arm-chest-chest-%s%s" % (arm, tag), 4, "arm", plain(arm) + " " + "from chest to chest" + (", with the save's research" if bonus else ""), bonus=bonus)
            s.chest(0, 0, "iron-plate", name="in")
            a = s.arm(r, 0, W, arm, name="arm", look=600, fuel=fuel)
            s.chest(2 * r, 0)
            s.wrong = (a, better)
            yield s.done()

            s = Scene(d, "arm-chest-belt-%s%s" % (arm, tag), 4, "arm", plain(arm) + " " + "from a chest onto a belt that runs on" + (", with the save's research" if bonus else ""), bonus=bonus)
            s.chest(0, 0, "iron-plate", name="in")
            a = s.arm(r, 0, W, arm, name="arm", look=600, fuel=fuel)
            s.belt(2 * r, 0, S, 12, BELTS[2])
            s.drain(2 * r, 9, S, 3)
            s.wrong = (a, better)
            yield s.done()

            s = Scene(d, "arm-belt-chest-%s%s" % (arm, tag), 4, "arm", plain(arm) + " " + "from a full moving belt into a chest" + (", with the save's research" if bonus else ""), bonus=bonus)
            s.feed(0, 0, E, 2, "iron-plate")
            s.belt(0, 0, E, 16)
            a = s.arm(6, r, N, arm, name="arm", look=600, fuel=fuel)
            s.chest(6, 2 * r)
            s.drain(12, 0, E, 4, name="end")
            s.wrong = (a, better)
            yield s.done()

            s = Scene(d, "arm-end-of-belt-chest-%s%s" % (arm, tag), 4, "arm", plain(arm) + " " + "from the standing end of a full belt" + (", with the save's research" if bonus else ""), bonus=bonus)
            s.feed(0, 0, E, 2, "iron-plate")
            s.belt(0, 0, E, 8)
            a = s.arm(7, r, N, arm, name="arm", look=600, fuel=fuel)
            s.chest(7, 2 * r)
            s.wrong = (a, better)
            yield s.done()


    for belt in BELTS[1:]:
        for arm in ("inserter", "fast-inserter", "bulk-inserter", "stack-inserter"):
            s = Scene(d, "arm-%s-chest-%s" % (belt, arm), 4, "arm", "%s from a full moving %s into a chest" % (plain(arm), plain(belt)))
            s.feed(0, 0, E, 4, "iron-plate")
            s.belt(0, 0, E, 18, belt)
            a = s.arm(8, 1, N, arm, name="arm", look=600)
            s.chest(8, 2)
            s.drain(14, 0, E, 4, name="end")
            s.wrong = (a, {"q": "uncommon"})
            yield s.done()
    yield from arms_told(d)
    yield from arms_elsewhere(d)
    yield from arms_after_arms(d)
    yield from bare_ground(d)


def arms_told(d):
    """A filter, a limit, a full chest, its quality, and what a stack inserter waits for."""
    s = Scene(d, "arm-filter", 4, "arm", "filter for copper, the chest holds iron and copper")
    s.put("steel-chest", 0, 0, name="in", holds=[["iron-plate", 500], ["copper-plate", 500]])
    a = s.arm(1, 0, W, "fast-inserter", name="arm", look=600, filter=["copper-plate"])
    s.chest(2, 0)
    s.wrong = (a, {"filter": ["iron-plate"]})
    yield s.done()

    s = Scene(d, "arm-limit", 4, "arm", "bulk inserter told to carry three", bonus="save")
    s.chest(0, 0, "iron-plate", name="in")
    a = s.arm(1, 0, W, "bulk-inserter", name="arm", look=600, limit=3)
    s.chest(2, 0)
    s.wrong = (a, {"limit": 4})
    yield s.done()

    s = Scene(d, "arm-full-chest", 4, "arm", "until the chest is full, two slots of it open", bonus="save")
    s.chest(0, 0, "iron-plate", name="in")
    s.arm(1, 0, W, "bulk-inserter", name="arm", look=600)
    c = s.chest(2, 0)
    c["bar"] = 2
    s.wrong = (c, {"bar": 3})
    yield s.done()

    for arm in ("inserter", "stack-inserter"):
        s = Scene(d, "arm-chest-chest-%s-legendary" % arm, 4, "arm", "legendary %s from chest to chest" % plain(arm))
        s.chest(0, 0, "iron-plate", name="in")
        a = s.arm(1, 0, W, arm, name="arm", look=600, q="legendary")
        s.chest(2, 0)
        s.wrong = (a, {"q": "epic"})
        yield s.done()

    s = Scene(d, "arm-stack-thin-belt", 4, "arm", "stack inserter, 13 pieces come one by one: does it leave part-filled?", ticks=(MINUTE,))
    c = s.put("steel-chest", 0, 0, name="in", holds=[["iron-plate", 13]])
    s.arm(1, 0, W, "inserter")
    s.belt(2, 0, S, 8)
    s.arm(3, 7, W, "stack-inserter", name="arm", look=MINUTE)
    s.chest(4, 7)
    s.wrong = (c, {"holds": [["copper-plate", 13]]})
    yield s.done()

    # Two that wait for the same piece on a belt that runs on: does the lane decide, or who was built first?
    ways = [(BELTS[0], lane, early, r) for lane in ("east", "west") for early in ("east", "west") for r in (False, True)]
    ways += [(belt, "east", early, r) for belt in BELTS[1:] for early in ("east", "west") for r in (False, True)]
    for belt, lane, early, research in ways:
        s = Scene(d, "arm-rivals-%s%s-lane-%s-built-first%s" % (belt + "-" if belt != BELTS[0] else "", lane, early, "+research" if research else ""), 4, "arm",
                  "two %s inserters wait for the same piece on the %s lane of %s, the %s one was built first%s" % (
                      "bulk" if research else "fast", lane, ("an " if belt[0] == "e" else "a ") + plain(belt), early, ", with the save's research" if research else ""),
                  ticks=(MINUTE,), bonus="save" if research else None)
        x, frm = (1, W) if lane == "east" else (3, E)  # an arm lays on the far lane
        c = s.chest(2 * x - 2, 0, "iron-plate", name="in")
        s.arm(x, 0, frm, "fast-inserter" if research else "inserter", name="source")
        s.belt(2, 0, S, 14, belt)
        for side in (early, "west" if early == "east" else "east"):
            ax, afrm = (3, W) if side == "east" else (1, E)
            s.arm(ax, 7, afrm, "bulk-inserter" if research else "fast-inserter", name="arm " + side, look=600)
            s.chest(2 * ax - 2, 7, name=side)
        s.wrong = (c, {"holds": [["copper-plate", 1000]]})
        yield s.done()

    # Twelve to a hand, and pieces that come one by one: when does it leave with fewer?
    for arm in ("fast-inserter", "bulk-inserter"):
        for facing in (False, True):
            s = Scene(d, "arm-thin-belt-%s%s+research" % ("two-" if facing else "", arm), 4, "arm", "%s%s, pieces come one by one, with the save's research" % (
                "two facing each other, " if facing else "", plain(arm)), ticks=(MINUTE,), bonus="save")
            s.put("steel-chest", 0, 0, name="in", holds=[["iron-plate", 100]])
            s.arm(1, 0, W, "inserter", limit=1)
            s.belt(2, 0, S, 8)
            a = s.arm(3, 7, W, arm, name="arm", look=MINUTE)
            s.chest(4, 7, name="east")
            if facing:
                s.arm(1, 7, E, arm, name="other", look=MINUTE)
                s.chest(0, 7, name="west")
            s.wrong = (a, {"q": "uncommon"})
            yield s.done()

    for tag, about, holds, bonus in (
            ("", "stack inserter from a chest onto a belt", 2000, None),
            ("+stacking", "stack inserter from a chest onto a belt, four in a pile researched", 2000, {"belt_stack": 3}),
            ("-7", "stack inserter from a chest with seven pieces onto a belt", 7, None),
            ("-7+stacking", "stack inserter from a chest with seven pieces onto a belt, four in a pile researched", 7, {"belt_stack": 3})):
        s = Scene(d, "arm-stack-onto-belt" + tag, 4, "arm", about, ticks=(MINUTE,), bonus=bonus)
        s.put("steel-chest", 0, 0, name="in", holds=[["iron-plate", holds]])
        a = s.arm(1, 0, W, "stack-inserter", name="arm", look=600)
        s.belt(2, 0, S, 12, BELTS[1])
        s.drain(2, 9, S, 3)
        s.wrong = (a, {"is": "bulk-inserter"})
        yield s.done()

    s = Scene(d, "arm-two-at-one-lane", 4, "arm", "two inserters face each other over the end of a belt with one lane full")
    s.feed(0, 0, E, 2, "iron-plate")
    s.belt(0, 0, E, 6)
    s.belt(6, -2, S, 8)
    for x, frm, name in ((5, E, "west"), (7, W, "east")):
        a = s.arm(x, 5, frm, "fast-inserter", name="arm " + name, look=600)
        s.chest(2 * x - 6, 5, name=name)
    s.wrong = (a, {"is": "inserter"})
    yield s.done()

    s = Scene(d, "arm-fuels-furnace", 4, "arm", "one inserter brings ore to a stone furnace, another one coal")
    f = s.put("stone-furnace", 0, 0, name="furnace")
    s.arm(-1, 0, W)
    s.chest(-2, 0, "iron-ore", name="ore")
    s.arm(-1, 1, W)
    s.chest(-2, 1, "coal", name="coal")
    s.arm(2, 0, W)
    s.chest(3, 0)
    s.recipes.append("iron-plate")
    s.wrong = (f, {"is": "steel-furnace"})
    yield s.done()

    s = Scene(d, "arm-fuels-itself", 4, "arm", "burner inserter with one coal, its chest holds coal and iron")
    s.put("steel-chest", 0, 0, name="in", holds=[["coal", 50], ["iron-plate", 4000]])
    a = s.arm(1, 0, W, "burner-inserter", name="arm", look=600, fuel=[["coal", 1]])
    s.chest(2, 0)
    s.wrong = (a, {"q": "uncommon"})
    yield s.done()


def arms_that_burn(d):
    """Burner inserters: how far fuel goes, how they fuel themselves, and what they give to others."""
    def scene(tag, about, *, bonus=None, ticks=(MINUTE, TEN)):
        return Scene(d, "arm-burner-" + tag, 4, "arm", "burner inserter " + about, bonus=bonus, ticks=ticks)

    def burner(s, x, y, frm, fuel=None, look=MINUTE, name="arm"):
        a = s.arm(x, y, frm, "burner-inserter", name=name, look=look, fuel=[[fuel, 1]] if fuel else None)
        s.wrong = (a, {"is": "inserter"})
        return a

    def moves(tag, about, holds, fuel=None, **more):
        s = scene(tag, about, **more)
        s.put("steel-chest", 0, 0, name="in", holds=holds)
        burner(s, 1, 0, W, fuel)
        s.chest(2, 0)
        return s.done()

    plates = [["iron-plate", 2000]]
    yield moves("new", "that nobody gave any fuel", plates)
    yield moves("runs-dry", "with one piece of wood", plates, "wood")
    for tag, about, holds in (("refuels-coal", "with one piece of wood, from a chest with coal and plates", [["coal", 50], *plates]),
                              ("refuels-wood", "with one piece of coal, from a chest with wood and plates", [["wood", 100], *plates]),
                              ("two-fuels", "with one piece of wood, from a chest with solid fuel, coal and plates", [["solid-fuel", 50], ["coal", 50], *plates]),
                              ("spoilage", "with one piece of wood, from a chest with spoilage and plates", [["spoilage", 200], *plates]),
                              ("only-coal", "with one piece of wood, from a chest with nothing but coal", [["coal", 500]])):
        yield moves(tag, about, holds, "wood" if tag != "refuels-wood" else "coal")
    yield moves("refuels-coal+research", "with one piece of wood, from a chest with coal and plates, with the save's research",
                [["coal", 50], *plates], "wood", bonus="save")

    s = scene("refuels-from-belt", "with one piece of wood, from a standing belt with coal on one lane and plates on the other")
    s.belt(-6, 0, E, 7)
    for y, frm, item in ((-1, N, "coal"), (1, S, "iron-plate")):
        s.arm(-5, y, frm, "fast-inserter")
        s.chest(-5, 2 * y, item, name=item)
    burner(s, 1, 0, W, "wood")
    s.chest(2, 0)
    yield s.done()

    s = scene("fuels-furnace", "with one piece of wood, brings coal and ore to a stone furnace")
    s.put("steel-chest", 0, 0, name="in", holds=[["coal", 100], ["iron-ore", 1000]])
    burner(s, 1, 0, W, "wood")
    s.put("stone-furnace", 2, 0, name="furnace")
    s.arm(4, 0, W)
    s.chest(5, 0)
    s.recipes.append("iron-plate")
    yield s.done()

    s = scene("empties-furnace", "with one piece of wood, takes plates out of a furnace that holds coal")
    s.put("stone-furnace", 0, 0, name="furnace", fuel=[["coal", 20]], holds=[["iron-ore", 50]])
    burner(s, 2, 0, W, "wood")
    s.chest(3, 0)
    s.recipes.append("iron-plate")
    yield s.done()

    s = scene("fuels-drill", "with one piece of wood, brings coal to a burner mining drill")
    s.chest(0, 1, "coal", name="in")
    burner(s, 1, 1, W, "wood")
    s.put("burner-mining-drill", 2, 0, N, name="drill")
    s.ore.append({"is": "iron-ore", "at": [2, 0], "size": [2, 2], "amount": 100000})
    s.chest(2, -1)
    yield s.done()

    s = scene("fuelled-by-arm", "without fuel, an electric one brings it coal")
    s.chest(0, 0, "coal", name="coal")
    s.arm(1, 0, W)
    s.chest(2, -1, "iron-plate", name="in")
    burner(s, 2, 0, N)
    s.chest(2, 1)
    yield s.done()


def arms_elsewhere(d):
    """At bends, splitters and underground belts, at a wagon, over lava and water."""
    for piece in ("bend", "splitter", "underground entry", "underground exit"):
        for way in ("from", "onto"):
            s = Scene(d, "arm-%s-%s" % (way, piece.replace(" ", "-")), 4, "arm", "fast inserter %s a belt's %s" % (way, piece))
            if way == "from":
                s.feed(0, 0, E, 2, "iron-plate")
            s.belt(0, 0, E, 6)
            if piece == "bend":
                s.belt(6, 0, S, 8)
                at, side, frm, end = (6, 0), (6, -1), S, (6, 4, S)
            elif piece == "splitter":
                s.put("splitter", 6, 0, E)
                s.belt(7, 0, E, 8)
                s.belt(7, 1, E, 8)
                at, side, frm, end = (6, 0), (6, -1), S, (11, 0, E)
            else:
                s.put("underground-belt", 6, 0, E, type="input")
                s.put("underground-belt", 10, 0, E, type="output")
                s.belt(11, 0, E, 7)
                x = 6 if piece.endswith("entry") else 10
                at, side, frm, end = (x, 0), (x, -1), S, (14, 0, E)
            if way == "onto":
                s.chest(side[0], side[1] - 1, "copper-plate", name="in")
                a = s.arm(*side, N, "fast-inserter", name="arm", look=600)
            else:
                a = s.arm(*side, frm, "fast-inserter", name="arm", look=600)
                s.chest(side[0], side[1] - 1)
            s.drain(*end, 3, name="end", sides=(12,) if piece == "splitter" else (12, 4))
            if piece == "splitter":
                s.drain(11, 1, E, 3, name="right", sides=(4,))
            s.wrong = (a, {"is": "inserter"})
            yield s.done()

    for arm, bonus in (("inserter", None), ("bulk-inserter", "save"), ("stack-inserter", "save")):
        tag, told = ("+research", ", with the save's research") if bonus else ("", "")
        for way in ("into", "from"):
            s = Scene(d, "arm-%s-wagon-%s%s" % (way, arm, tag), 4, "arm", "%s %s a standing cargo wagon%s" % (plain(arm), way, told), bonus=bonus)
            for x in range(0, 14, 2):
                s.put("straight-rail", x, 0, E)
            wagon = {"holds": s.full("iron-plate", 40)} if way == "from" else {"watch": True}
            s.put("cargo-wagon", 0, 0, E, mid=[6, 1], name="wagon", **wagon)
            a = s.arm(6, 2, S if way == "into" else N, arm, name="arm", look=600)
            s.chest(6, 3, *(["iron-plate"] if way == "into" else []), name="chest")
            s.wrong = (a, {"q": "uncommon"})
            yield s.done()

    for tile, arm, bonus in (("lava", "inserter", None), ("lava", "stack-inserter", "save"), ("water", "inserter", None)):
        s = Scene(d, "arm-over-%s-%s" % (tile, arm), 4, "arm", "%s from a chest, %s in front of it" % (plain(arm), tile), bonus=bonus)
        c = s.chest(0, 0, "iron-plate", name="in")
        a = s.arm(1, 0, W, arm, name="arm", look=600)
        s.ground.append({"is": tile, "at": [2, -2], "size": [5, 5]})
        s.wrong = (a, {"q": "uncommon"}) if tile == "lava" else (c, {"holds": [["copper-plate", 100]]})
        yield s.done()

    # What stands there takes nothing in, or nothing of this: does the arm take one all the same?
    for thing, y in (("stone-wall", 0), ("medium-electric-pole", 0), ("pipe", 0), ("inserter", 0), ("straight-rail", 0), ("stone-furnace", 0), ("solar-panel", -1), ("lab", -1)):
        s = Scene(d, "arm-before-%s" % thing, 4, "arm", "inserter from a chest of plates of copper, %s in front of it" % plain(thing))
        c = s.chest(0, 0, "copper-plate", name="in")
        s.arm(1, 0, W, "inserter", name="arm", look=600)
        s.put(thing, 2, y, name="before")
        s.wrong = (c, {"holds": [["iron-plate", 100]]})
        yield s.done()


def arms_after_arms(d):
    """One arm lays onto a belt that backs up, and another takes in the same place: what it gets hangs on when each of them looks."""
    # As it stands in many a factory: a tunnel from a wagon to the machines behind the first row.
    for into in ("chests", "machines"):
        s = Scene(d, "arm-tunnel-cell-%s" % into, 4, "arm", "a bulk inserter feeds a tunnel, arms take at its entry and at its end, into %s" % into, bonus="save")
        s.chest(0, 0, "copper-plate", name="in")
        s.arm(1, 0, W, "bulk-inserter", name="feeder", look=600)
        s.put("express-underground-belt", 2, 0, E, type="input")
        s.put("express-underground-belt", 7, 0, E, type="output")
        a = s.arm(2, -2, S, "long-handed-inserter", name="arm", look=600)
        s.arm(7, -2, S, "long-handed-inserter", name="far", look=600)
        s.arm(6, 0, E, "bulk-inserter", name="near", look=600)
        if into == "machines":
            for name, x, y in (("arm", 1, -5), ("far", 5, -5), ("near", 3, -1)):
                s.put("assembling-machine-3", x, y, recipe="copper-cable", modules=[["speed-module", 4]], name="made-" + name)
            for name, x, y, frm in (("arm", 1, -6, S), ("far", 6, -6, S), ("near", 4, 2, N)):
                s.arm(x, y, frm, "bulk-inserter")
                s.chest(x, y - 1 if frm == S else y + 1, name="out-" + name)
        else:
            for name, x, y in (("arm", 2, -4), ("far", 7, -4), ("near", 5, 0)):
                s.chest(x, y, name="out-" + name)
        s.wrong = (a, {"q": "uncommon"})
        yield s.done()

    # And one thing after another different from that.
    usual = {"place": "entry", "belt": BELTS[2], "feeder": "bulk-inserter", "taker": "long-handed-inserter", "side": "left"}
    others = [("belt", BELTS[0]), ("belt", BELTS[1]), ("feeder", "inserter"), ("feeder", "fast-inserter"),
              ("taker", "inserter"), ("taker", "fast-inserter"), ("taker", "bulk-inserter"), ("side", "right")]
    cases = [{**usual, "place": place, k: v} for place in ("entry", "exit", "belt") for k, v in [("place", place)] + others if place != "exit" or k in ("place", "taker", "side")]
    for c in cases:
        name = "arm-after-arm-%s-%s" % (c["place"], c["taker"]) + "".join("-" + c[k] for k in ("belt", "feeder", "side") if c[k] != usual[k])
        where = {"belt": "a plain %s", "entry": "the entry of a tunnel of %s", "exit": "the exit of a tunnel of %s"}[c["place"]] % plain(c["belt"])
        s = Scene(d, name, 4, "arm", "%s takes at the %s of %s where a %s lays, and the belt backs up" % (plain(c["taker"]), c["side"], where, plain(c["feeder"])),
                  ticks=(600, MINUTE), bonus="save")
        s.chest(-2, 0, "copper-plate", name="in")
        s.arm(-1, 0, W, c["feeder"], name="feeder", look=600)
        under = c["belt"].replace("transport-belt", "underground-belt")
        if c["place"] == "entry":
            s.put(under, 0, 0, E, type="input")
            s.put(under, 4, 0, E, type="output")
        elif c["place"] == "exit":
            s.put(under, -4, 0, E, type="input")
            s.put(under, 0, 0, E, type="output")
            s.belt(1, 0, E, 4, c["belt"])
        else:
            s.belt(0, 0, E, 5, c["belt"])
        up, reach = (-1, S) if c["side"] == "left" else (1, N), 2 if c["taker"].startswith("long") else 1
        a = s.arm(0, up[0] * reach, up[1], c["taker"], name="arm", look=600)
        s.chest(0, up[0] * reach * 2)
        s.arm(5, 0, W, "bulk-inserter", name="last", look=600)
        s.chest(6, 0, name="end")
        s.wrong = (a, {"q": "uncommon"})
        yield s.done()

    # A splitter right before the tunnels: the arm lays on it, others take where its pieces come to the mouths.
    s = Scene(d, "arm-after-arm-splitter-entry", 4, "arm", "a bulk inserter lays on an express splitter with a tunnel at each of its ends, a long-handed inserter takes at one entry",
              ticks=(600, MINUTE), bonus="save")
    s.chest(-2, 0, "copper-plate", name="in")
    s.arm(-1, 0, W, "bulk-inserter", name="feeder", look=600)
    s.put("express-splitter", 0, 0, E)
    for y in (0, 1):
        s.put("express-underground-belt", 1, y, E, type="input")
        s.put("express-underground-belt", 5, y, E, type="output")
        s.arm(6, y, W, "bulk-inserter", name="last-%d" % y, look=600)
        s.chest(7, y, name="end-%d" % y)
    a = s.arm(1, -2, S, "long-handed-inserter", name="arm", look=600)
    s.chest(1, -4)
    s.wrong = (a, {"q": "uncommon"})
    yield s.done()


def bare_ground(d):
    """Nothing in front of the arm: it lays its pieces on the ground."""
    pairs = [("inserter", None, None), ("inserter", "inserter", None), ("fast-inserter", "bulk-inserter", None),
             ("long-handed-inserter", "long-handed-inserter", None), ("stack-inserter", "stack-inserter", "save")]
    for giver, taker, bonus in pairs:
        about = plain(giver) + " lays on bare ground" + (", %s takes it up" % plain(taker) if taker else "")
        s = Scene(d, "arm-ground-%s%s" % (giver, "-" + taker if taker else ""), 4, "arm", about + (", with the save's research" if bonus else ""), bonus=bonus)
        r = 2 if giver.startswith("long") else 1
        c = s.chest(0, 0, "iron-plate", name="in")
        a = s.arm(r, 0, W, giver, name="giver", look=600)
        s.bare.add((2 * r, 0))
        if taker:
            s.arm(3 * r, 0, W, taker, name="taker", look=600)
            s.chest(4 * r, 0)
        s.wrong = (a, {"q": "uncommon"}) if taker else (c, {"holds": [["copper-plate", 100]]})
        yield s.done()

    # Two givers over one tile: from the north and west they are in each other's way, from north and south not.
    for tag, about, other in (("one-spot", "in each other's way", (1, 0, W, 0, 0)), ("one-tile", "side by side on one tile", (2, 1, S, 2, 2))):
        s = Scene(d, "arm-ground-two-givers-" + tag, 4, "arm", "two inserters lay iron and copper on bare ground, %s, a third takes it up" % about)
        s.bare.add((2, 0))
        s.chest(2, -2, "iron-plate", name="iron")
        a = s.arm(2, -1, N, "inserter", name="north", look=600)
        x, y, frm, cx, cy = other
        s.chest(cx, cy, "copper-plate", name="copper")
        s.arm(x, y, frm, "inserter", name="other", look=600)
        s.arm(3, 0, W, "fast-inserter", name="taker", look=600)
        s.chest(4, 0)
        s.wrong = (a, {"q": "uncommon"})
        yield s.done()

    for first in ("north", "south"):
        s = Scene(d, "arm-ground-picks-%s-first" % first, 4, "arm",
                  "iron and copper lie on one tile, the %s one laid first: which does an inserter take?" % first, ticks=(MINUTE,))
        s.bare.add((2, 0))
        late = {"later": 120}
        s.put("steel-chest", 2, -2, name="iron", holds=[["iron-plate", 1]])
        s.arm(2, -1, N, "inserter", name="north", **({} if first == "north" else late))
        s.put("steel-chest", 2, 2, name="copper", holds=[["copper-plate", 1]])
        s.arm(2, 1, S, "inserter", name="south", **({} if first == "south" else late))
        a = s.arm(3, 0, W, "inserter", name="taker", look=600, later=300)
        s.chest(4, 0)
        s.wrong = (a, {"is": "long-handed-inserter"})
        yield s.done()

    for taker in (None, "fast-inserter"):
        s = Scene(d, "drill-ground%s" % ("-" + taker if taker else ""), 4, "drill",
                  "electric mining drill in front of bare ground" + (", a fast inserter takes it up" if taker else ""))
        m = s.put("electric-mining-drill", 0, 0, N, name="machine")
        s.ore.append({"is": "iron-ore", "at": [0, 0], "size": [3, 3], "amount": 100000})
        s.bare.add((1, -1))
        if taker:
            s.arm(1, -2, S, taker, name="taker", look=600)
            s.chest(1, -3)
        s.wrong = (m, {"modules": [["speed-module", 3]]}) if taker else (m, {"is": "burner-mining-drill"})
        yield s.done()


# --- step 5: fluids, power, labs, rockets ------------------------------------------------

def tank(s, x, y, fluid=None, amount=0, name=None, **more):
    """Open to the north and west at its upper left tile, to the east and south at its lower right one."""
    return s.put("storage-tank", x, y, name=name, fluid=[fluid, amount] if fluid else None, **more)


def pumps(d):
    """What a pump moves in a tick, by how full the two sides are and by its power."""
    for tag, about, first, second, sun in (
            ("500-to-empty", "a pump between two tanks: 500 in the first, the second empty", 500, 0, 1000),
            ("full-to-24500", "a pump between two tanks: the first full, 500 missing in the second", 25000, 24500, 1000),
            ("half-power", "a pump with half its power between two tanks: 500 in the first, the second empty", 500, 0, None),
            ("full-to-empty", "a pump between two tanks: the first full, the second empty", 25000, 0, 1000),
            ("full-to-empty-half-power", "a pump with half its power between two tanks: the first full, the second empty", 25000, 0, None)):
        s = Scene(d, "pump-" + tag, 5, "fluid", about, ticks=(MINUTE,))
        tank(s, 0, 0, "water", first, name="first", look=MINUTE)
        p = s.put("pump", 3, 2, E)
        tank(s, 5, 2, "water" if second else None, second, name="second", look=MINUTE)
        if sun is None:
            need, panel = (watts(d.entity(n)[k]) for n, k in (("pump", "energy_usage"), ("solar-panel", "production")))
            sun = need / panel / 2
        s.sun = sun
        s.wrong = (p, {"q": "uncommon"})
        yield s.done()


# The corner of a tank that opens towards a side, for one standing and one turned; None: the upper left one.
CORNERS = {N: ((0, 0), (2, 0)), E: ((2, 2), (2, 0)), S: ((2, 2), (0, 2)), W: ((0, 0), (0, 2))}


def openings(d, what, kind):
    """Where a machine that faces north takes (`input`) or gives (`output`) fluid: the tile in front, and the way out."""
    w, h = d.size(what)
    out = []
    for box in d.entity(what)["fluid_boxes"]:
        if box["production_type"] == kind:
            c = box["pipe_connections"][0]
            x, y = int(w / 2 + c["position"][0]), int(h / 2 + c["position"][1])
            dx, dy = STEP[c["direction"]]
            out.append((x + dx, y + dy, c["direction"]))
    return out


def fluids_of(recipe_side, boxes):
    """The fluids of one side of a recipe with the box each goes to, counted from 0, and how much of it a craft
    needs. If a machine has more boxes than the recipe fluids, the first fluid has those that are over as well
    (measured on every recipe and machine), so the next ones move up."""
    fluids = [i for i in recipe_side if i["type"] == "fluid"]
    over = max(boxes - len(fluids), 0) if not any("fluidbox_index" in f for f in fluids) else 0
    return [(f["name"], f.get("fluidbox_index", i + 1 + (over if i else 0)) - 1, f) for i, f in enumerate(fluids)]


def tank_places(s, x, y, way, taken, pipes):
    """Every place for a tank at the end of a pipe that starts at a tile and runs one way, the nearest first."""
    dx, dy = STEP[way]
    for far in range(1, 14):
        run = [(x + dx * i, y + dy * i) for i in range(far)]
        if any(c in taken for c in run) or ({(a + i, b + j) for a, b in run for i, j in STEP.values()} - set(run)) & pipes:
            return
        for turned in (0, 1):
            cx, cy = CORNERS[(way + 8) % 16][turned]
            left, top = x + dx * far - cx, y + dy * far - cy
            cells = {(left + i, top + j) for i in range(3) for j in range(3)}
            opens = {(left + CORNERS[o][turned][0] + STEP[o][0], top + CORNERS[o][turned][1] + STEP[o][1]) for o in STEP}
            if not cells & (taken | set(run)) and not (opens - {run[-1]}) & (pipes | set(run)):
                yield run, left, top, turned, cells, opens


def join_tanks(s, wanted):
    """Tanks at the ends of pipes, placed together so that none takes another's room: (x, y, way, fluid, amount, name, more)."""
    def place(i, taken, pipes, opened):
        if i == len(wanted):
            return []
        for spot in tank_places(s, *wanted[i][:3], taken, pipes):
            run, _, _, _, cells, opens = spot
            # The tiles where the later tanks begin must stay free, and no earlier tank may open onto this pipe.
            if {(w[0], w[1]) for w in wanted[i + 1:]} & (cells | opens) or opened & set(run):
                continue
            rest = place(i + 1, taken | cells | set(run), pipes | set(run), opened | (opens - {run[-1]}))
            if rest is not None:
                return [spot] + rest
        return None
    pipes = {(t["at"][0], t["at"][1]) for t in s.things if t["is"].startswith("pipe")}
    spots = place(0, set(s.taken()), pipes, set())
    if spots is None:
        raise AssertionError("%s: no room for its tanks" % s.head["name"])
    out = []
    for (run, left, top, turned, _, _), (_, _, _, fluid, amount, name, more) in zip(spots, wanted):
        for c in run:
            s.put("pipe", *c)
        out.append(tank(s, left, top, fluid, amount, name, d=E if turned else N, **more))
    return out


def join_tank(s, x, y, way, fluid=None, amount=0, name=None, **more):
    return join_tanks(s, [(x, y, way, fluid, amount, name, more)])[0]


def fluid_machine(d, what, recipe, *, modules=(), tag="", held=None, little=None, bonus=None, about=None, look=900, emptied=True):
    """A machine with a full tank for every fluid it needs, an empty one for each it makes, and chests with arms.
    `held`: what is in the tanks of its products; `little`: how much there is of a fluid, if not a full tank."""
    s = Scene(d, "%s-%s-%s%s" % ("fluid" if emptied else "unemptied", what, recipe, tag), 5, "fluid",
              about or plain("%s: %s" % (what, recipe)) + (", with " + with_modules(modules) if modules else "")
              + ("" if emptied else ", and nobody takes away its solid goods"), bonus=bonus)
    w, h = d.size(what)
    r = d.root["recipe"][recipe]
    often = d.entity(what)["crafting_speed"] / (r.get("energy_required") or 0.5)
    most = often * max([i["amount"] for i in r["ingredients"] + r["results"] if i["type"] == "item"], default=0)
    # A scene whose arms are slower than its machine says something about arms.
    arm = "fast-inserter"
    if most > 1.5:
        arm, s.head["bonus"] = "bulk-inserter", {**HANDS, **(s.head.get("bonus") or {})}
    m = s.put(what, 0, 0, name="machine", recipe=recipe, modules=list(modules) or None)
    needs, gives = d.recipe(recipe)
    ins, outs = openings(d, what, "input"), openings(d, what, "output")
    # A machine takes some crafts ahead; ours fills up at every craft, the game in every tick. What it makes
    # may just have left it or not yet.
    spare = s.head["spare"] = {}
    wanted = []
    for fluid, box, f in fluids_of(needs, len(ins)):
        # What a box holds that is a piece of the pipe is in the pipe, and it takes nothing ahead.
        ahead = 1 if what == "electromagnetic-plant" else f["fluidbox_multiplier"] + 1 if "fluidbox_multiplier" in f else 4
        spare["in " + fluid] = f["amount"] * ahead
        spare[fluid] = f["amount"]
        wanted.append((*ins[box], fluid, (little or {}).get(fluid, 25000), "in " + fluid, {"look": look}))
    for fluid, box, f in fluids_of(gives, len(outs)):
        spare["out " + fluid] = spare[fluid] = f["amount"]
        full = (held or {}).get(fluid, 0)
        wanted.append((*outs[box], fluid if full else None, full, "out " + fluid, {"look": look}))
    tanks = join_tanks(s, wanted)
    places = [(-1, i, W) for i in range(h)] + [(w, i, E) for i in range(h)] + [(i, -1, N) for i in range(w)] + [(i, h, S) for i in range(w)]
    def side(places, frm_machine):
        taken = s.taken()
        for x, y, way in places:
            dx, dy = STEP[way]
            if (x, y) not in taken and (x + dx, y + dy) not in taken:
                return x, y, (way + 8) % 16 if frm_machine else way, x + dx, y + dy
        raise AssertionError("%s: no room for an arm" % s.head["name"])
    for item in [i["name"] for i in needs if i["type"] == "item"]:
        x, y, frm, cx, cy = side(places, False)
        s.arm(x, y, frm, arm)
        s.chest(cx, cy, item, name="in-" + item)
    if emptied and any(i["type"] == "item" for i in gives):
        x, y, frm, cx, cy = side(places[h:2 * h] + places[:h] + places[2 * h:], True)
        s.arm(x, y, frm, arm)
        s.chest(cx, cy)
    s.wrong = (m, {"q": "uncommon"})
    if not emptied:
        s.wrong = (m, {"recipe": None})
    if held:
        s.wrong = (next(t for t in tanks if t["name"][4:] in held), {"fluid": [*held, 1000]})
    if little:
        s.wrong = (next(t for t in tanks if t["name"][3:] in little), {"fluid": [*little, 1000]})
    return s.done()


def fluids(d):
    for what, recipes in (
            ("oil-refinery", "basic-oil-processing advanced-oil-processing coal-liquefaction simple-coal-liquefaction"),
            ("chemical-plant", "heavy-oil-cracking light-oil-cracking lubricant sulfur sulfuric-acid plastic-bar battery explosives carbon"
                               " solid-fuel-from-light-oil solid-fuel-from-petroleum-gas thruster-fuel holmium-solution ice-melting acid-neutralisation"),
            ("foundry", "iron-ore-melting copper-ore-melting molten-iron-from-lava casting-iron casting-copper-cable casting-low-density-structure"
                        " concrete-from-molten-iron"),
            ("cryogenic-plant", "ammonia-rocket-fuel lithium solid-fuel-from-ammonia fluoroketone sulfur fluoroketone-cooling cryogenic-science-pack fusion-power-cell"),
            ("electromagnetic-plant", "processing-unit electrolyte superconductor supercapacitor quantum-processor"),
            ("assembling-machine-2", "concrete electric-engine-unit"),
            ("assembling-machine-3", "processing-unit rocket-fuel")):
        for recipe in recipes.split():
            yield fluid_machine(d, what, recipe)
    more = [["productivity-module-3", 3]]
    yield fluid_machine(d, "oil-refinery", "advanced-oil-processing", modules=more, tag="+prod3")
    yield fluid_machine(d, "oil-refinery", "advanced-oil-processing", modules=[["speed-module-3", 3]], tag="+speed3")
    yield fluid_machine(d, "chemical-plant", "plastic-bar", modules=more, tag="+prod3")
    yield fluid_machine(d, "chemical-plant", "heavy-oil-cracking", modules=more, tag="+prod3")
    for recipe in ("molten-iron-from-lava", "casting-iron"):
        yield fluid_machine(d, "foundry", recipe, emptied=False)
    # Their boxes are a piece of the pipe: what is anywhere in it counts, and so does the room there is.
    yield fluid_machine(d, "electromagnetic-plant", "superconductor", tag="-little-light-oil", little={"light-oil": 23},
                        about="electromagnetic plant: superconductor, with 23 of light oil in a whole tank")
    yield fluid_machine(d, "electromagnetic-plant", "electrolyte", tag="-full-electrolyte", held={"electrolyte": 24900},
                        about="electromagnetic plant: electrolyte, and its pipe is nearly full")
    # One product has nowhere to go.
    for fluid in ("heavy-oil", "petroleum-gas"):
        yield fluid_machine(d, "oil-refinery", "advanced-oil-processing", tag="-full-" + fluid, held={fluid: 24900},
                            about="oil refinery: the tank for its %s is nearly full" % plain(fluid))


def pipes(d):
    """Long pipes, what comes out of the ground and the sea, and several users of too little."""
    # Whether a machine that has two openings for a fluid is a piece of the pipe.
    s = Scene(d, "through-electromagnetic-plants", 5, "fluid", "a full tank, two electromagnetic plants in a row, an empty tank", ticks=(MINUTE,))
    s.put("electromagnetic-plant", 0, 0, recipe="superconductor")
    s.put("electromagnetic-plant", 5, -1, recipe="superconductor")
    s.put("pipe", 4, 1)
    c = join_tank(s, -1, 2, W, "light-oil", 25000, name="first", look=600)
    join_tank(s, 9, 0, E, name="second", look=600)
    s.wrong = (c, {"fluid": ["light-oil", 20000]})
    yield s.done()
    s = Scene(d, "through-chemical-plant", 5, "fluid", "a full tank, a chemical plant with both its openings, an empty tank", ticks=(MINUTE,))
    s.put("chemical-plant", 0, 0, recipe="lubricant")
    c, _ = join_tanks(s, [(0, -1, N, "heavy-oil", 25000, "first", {"look": 600}), (2, -1, N, None, 0, "second", {"look": 600})])
    s.wrong = (c, {"fluid": ["heavy-oil", 20000]})
    yield s.done()
    for long in (20, 200):
        s = Scene(d, "pipe-%d" % long, 5, "fluid", "a full tank, %d pipes, an empty tank" % long, ticks=(MINUTE,))
        c = tank(s, 0, 0, "water", 25000, name="first", look=600)
        for i in range(long):
            s.put("pipe", 3 + i, 2)
        tank(s, 3 + long, 2, name="second", look=600)
        s.wrong = (c, {"fluid": ["water", 20000]})
        yield s.done()
    # The game lets nothing into or out of a line that is longer than 320 tiles.
    for long in (310, 330):
        s = Scene(d, "pipe-%d" % long, 5, "fluid", "an offshore pump, %d pipes, a tank" % long, ticks=(MINUTE,))
        s.ground.append({"is": "water", "at": [-4, -4], "size": [4, 12]})
        p = s.put("offshore-pump", 0, 0, W)
        for i in range(long):
            s.put("pipe", 1 + i, 0)
        tank(s, 1 + long, 0, name="out", look=600)
        s.wrong = (p, {"is": "pipe"})
        yield s.done()

    s = Scene(d, "offshore-pump", 5, "fluid", "an offshore pump fills two tanks")
    s.ground.append({"is": "water", "at": [-4, -4], "size": [4, 12]})
    p = s.put("offshore-pump", 0, 0, W)
    s.put("pipe", 1, 0)
    tank(s, 2, 0, name="first", look=MINUTE)
    tank(s, 5, 2, name="second", look=MINUTE)
    s.wrong = (p, {"q": "uncommon"})
    yield s.done()

    for tag, amount, modules in (("", 300000, None), ("-poor", 61000, None), ("+speed3", 300000, [["speed-module-3", 2]])):
        s = Scene(d, "pumpjack" + tag, 5, "fluid", "pumpjack on a well of %d %%%s" % (amount // 3000, ", with " + with_modules(modules) if modules else ""))
        p = s.put("pumpjack", 0, 0, name="machine", modules=modules)
        s.ore.append({"is": "crude-oil", "at": [1, 1], "size": [1, 1], "amount": amount})
        # Facing north it gives at its upper right tile. What it brings up leaves it over some ticks.
        s.head["late"] = 4
        join_tank(s, 2, -1, N, name="out", look=MINUTE)
        s.wrong = (p, {"modules": [["speed-module", 1]]})
        yield s.done()

    # One plant melts ice, three crack oil with the water and would need more than twice as much.
    for tag, about, gap in (("near", "side by side", 1), ("far", "with ten pipes between", 11)):
        s = Scene(d, "pipe-users-" + tag, 5, "fluid", "three plants share too little water, " + about)
        # A plant keeps four crafts of 40 in its own box, which the game fills all the time and ours at every craft;
        # and one of them may be a craft ahead.
        s.head["spare"] = {"heavy-oil": 40, "water": 30, "light-oil": 30, **{"heavy " + k: 200 for k in "abc"}, **{"light " + k: 30 for k in "abc"}}
        m = s.put("chemical-plant", -4, -5, recipe="ice-melting")
        s.arm(-5, -5, W, "fast-inserter")
        s.chest(-6, -5, "ice", name="in-ice")
        s.put("pipe", -4, -2)
        s.put("pipe", -4, -1)
        s.put("pipe", -3, -1)
        s.put("pipe", -2, -1)
        x = 0
        s.put("pipe", -1, -1)
        for i in range(1, 4):
            s.put("chemical-plant", x, 0, name="plant %d" % i, recipe="heavy-oil-cracking")
            s.put("pipe", x, -1)
            join_tank(s, x + 2, -1, N, "heavy-oil", 25000, name="heavy %s" % "abc"[i - 1], look=MINUTE)
            join_tank(s, x, 3, S, name="light %s" % "abc"[i - 1], look=MINUTE)
            if i < 3:
                s.put("pipe-to-ground", x + 1, -1, W)
                s.put("pipe-to-ground", x + 4, -1, E)
                for k in range(gap):
                    s.put("pipe", x + 5 + k, -1)
                x += 5 + gap
        s.wrong = (m, {"q": "uncommon"})
        yield s.done()


def watts(text):
    """`29kW` and the like."""
    unit = {"W": 1, "kW": 1e3, "MW": 1e6, "GW": 1e9}
    for u in sorted(unit, key=len, reverse=True):
        if text.endswith(u):
            return float(text[:-len(u)]) * unit[u]
    raise ValueError(text)


# --- step 6: trains --------------------------------------------------------------------

class Track(Scene):
    """A straight track from west to east with a locomotive standing on it at 40."""
    def __init__(self, d, name, about, long, bonus=None):
        super().__init__(d, name, 6, "train", about, ticks=(600, 6000), bonus=bonus)
        for x in range(0, long, 2):
            self.put("straight-rail", x, 0, E)

    def station(self, x, name, places=None):
        return self.put("train-stop", x, 2, E, station=name, places=places)

    def signal(self, x):
        """For trains going east, at an even place."""
        self.put("rail-signal", x, 2, W)

    def train(self, at, name, orders, fuel, engines=1, wagons=0, loaded=False, back=0, look=None):
        """`back` more engines at the end face the other way. With `look` the fuel of every engine is followed."""
        burn = [[fuel, min(self.data.stack[fuel], 50)]]
        for i in range(engines):
            more = {} if i else {"name": name, "orders": orders, "trace": True}
            if look:
                more.update(name=more.get("name", "engine %d" % (i + 1)), look=look)
            t = self.put("locomotive", 40, 0, E, mid=[at - 7 * i, 1], fuel=burn, **more)
            first = t if i == 0 else first
        for i in range(wagons):
            holds = self.full("iron-plate", 40) if loaded else None
            self.put("cargo-wagon", 40, 0, E, mid=[at - 7 * (engines + i), 1], holds=holds)
        for i in range(back):
            self.put("locomotive", 40, 0, W, mid=[at - 7 * (engines + wagons + i), 1], fuel=burn, name="back %d" % (i + 1), look=look)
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
        about = "%d locomotive%s, %d wagons%s, %s%s" % (engines, "s" * (engines > 1), wagons, ", loaded" if loaded else "",
                                                       plain(fuel), ", with the save's braking research" if bonus else "")
        s = Track(d, name, about, 2400, bonus)
        s.station(2392, "far")
        s.train(40 if engines == 1 else 180, "engine", ["far"], fuel, engines, wagons, loaded)
        yield s.done()

    # What each engine burns: speeding up, at full speed, against the air, braking, standing.
    cases = [(1, 0, 0, "coal", None), (1, 0, 0, "rocket-fuel", None), (1, 4, 0, "coal", None), (2, 0, 0, "coal", None), (2, 4, 0, "solid-fuel", None),
             (5, 0, 0, "coal", None), (5, 16, 0, "coal", "save"), (5, 16, 0, "rocket-fuel", "save"), (1, 0, 1, "coal", None)]
    for engines, wagons, back, fuel, bonus in cases:
        name = "train-burns-%d+%d%s-%s" % (engines, wagons, "+%d" % back if back else "", fuel)
        about = "fuel of %d locomotive%s, %d wagons%s, %s" % (engines, "s" * (engines > 1), wagons,
                                                             ", one locomotive facing back" if back else "", plain(fuel))
        s = Track(d, name, about, 1600, bonus)
        s.head["ticks"] = [600, 2400]
        s.station(1392, "far")
        s.train(180, "engine", ["far"], fuel, engines, wagons, bool(bonus), back, 2400)
        yield s.done()

    # Too short for full speed: when does it turn from pulling to braking?
    for way in (8, 20, 50, 110, 230):
        for fuel in ("coal", "nuclear-fuel"):
            s = Track(d, "train-hop-%d-%s" % (way, fuel), "%d tiles to the next station, %s" % (way, plain(fuel)), 360)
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

    # Its wait is over, but the next station takes no train: do arms and pumps go on?
    for tag, about in (("from", "an arm empties its wagon"), ("into", "an arm fills its wagon"), ("pump", "a pump empties its fluid wagon")):
        s = Track(d, "train-no-room-" + tag, "through at its station after 900 ticks, but the next has no place; " + about, 260)
        s.head["ticks"] = [900, 3600]
        s.station(92, "a")
        s.train(40, "engine", [["a", 900], "far"], "rocket-fuel", wagons=0 if tag == "pump" else 1, loaded=tag == "from")
        if tag == "pump":
            s.put("fluid-wagon", 40, 0, E, mid=[33, 1], name="wagon", fluid=["water", 50000])
            s.put("pump", 83, 2, S)
            tank(s, 83, 4, name="tank", look=3600)
        else:
            s.arm(83, 2, S if tag == "into" else N, name="arm", look=3600)
            s.chest(83, 3, "iron-plate" if tag == "into" else None, name="chest")
        s.wrong = (s.station(200, "far", 0), {"places": 1})
        yield s.done()

    # How far before a red signal does it brake? Two tiles apart, for the places between two ticks.
    for x in range(200, 212, 2):
        s = Track(d, "train-red-signal-%d" % x, "stops at a red signal after %d tiles" % (x - 42), 360)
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


# --- step 6: robots ---------------------------------------------------------------

def robots(d):
    """One roboport, a chest that gives and one that asks; then more of each."""
    PORT = "roboport"

    def start(tag, about, *, many=10, bonus=None, ticks=(MINUTE, TEN)):
        s = Scene(d, "robots-" + tag, 6, "robots", about, bonus={**HANDS, **(bonus or {})}, ticks=ticks)
        s.head["robots"] = True
        s.port = s.put(PORT, 0, 0, name="port", holds=[["logistic-robot", many]])
        s.wrong = (s.port, {"holds": [["logistic-robot", 1]]})
        return s

    def gives(s, x, y, item="iron-plate", is_="passive-provider-chest", slots=48, name="gives"):
        return s.put(is_, x, y, holds=[[item, d.stack[item] * slots]], name=name)

    def asks(s, x, y, what=(("iron-plate", 100),), is_="requester-chest", name="asks", **more):
        return s.put(is_, x, y, requests=[list(w) for w in what], name=name, watch=True, **more)

    four = {"robot_cargo": 3}
    for bonus, tag, told in ((None, "", ""), (four, "-by-four", ", four to a robot"), (d.robots, "-save", ", with the save's research")):
        s = start("fill" + tag, "a chest that asks for 100 plates%s" % told, bonus=bonus, ticks=(MINUTE,))
        gives(s, -12, 1)
        asks(s, 15, 1)
        yield s.done()
        # Something takes them out again: whether a robot leaves for each plate that is missing.
        for arm in ("inserter", "fast-inserter", "bulk-inserter"):
            s = start("keep-%s%s" % (arm, tag), "a chest that asks for 50 plates, emptied by %s%s" % (plain(arm), told), bonus=bonus)
            gives(s, -12, 1)
            asks(s, 15, 1, (("iron-plate", 50),))
            s.arm(16, 1, W, arm)
            s.chest(17, 1)
            yield s.done()
        # Little to give: whether a robot leaves for each plate that comes in.
        for arm in ("inserter", "fast-inserter"):
            s = start("little-%s%s" % (arm, tag), "a chest that gives what %s brings%s" % (plain(arm), told), bonus=bonus)
            s.chest(-14, 1, "iron-plate", name="in")
            s.arm(-13, 1, W, arm)
            s.put("passive-provider-chest", -12, 1, name="gives")
            asks(s, 15, 1, (("iron-plate", 2000),))
            yield s.done()
    # A machine that asks for what it uses, and gives what it makes.
    for bonus, tag in ((None, ""), (four, "-by-four")):
        s = start("machine" + tag, "an assembler that is brought plates and copper cable for circuits, and gives them away", bonus=bonus)
        gives(s, -12, 0)
        gives(s, -12, 2, "copper-cable", name="gives-cable")
        m = s.put("assembling-machine-3", 14, 0, recipe="electronic-circuit", name="machine")
        asks(s, 12, 0, (("iron-plate", 4), ("copper-cable", 12)))
        s.arm(13, 0, W)
        s.arm(17, 0, W)
        s.put("passive-provider-chest", 18, 0, name="made")
        asks(s, -12, -4, (("electronic-circuit", 400),), name="end")
        yield s.done()
    # Who is served first, and from where.
    s = start("two-takers", "two chests that ask for what a fast inserter brings", bonus=four)
    s.chest(-14, 1, "iron-plate", name="in")
    s.arm(-13, 1, W)
    s.put("passive-provider-chest", -12, 1, name="gives")
    asks(s, 8, 1, (("iron-plate", 1000),), name="near")
    asks(s, 18, 1, (("iron-plate", 1000),), name="far")
    yield s.done()
    s = start("two-givers", "a chest that asks, two that give at unlike distances", bonus=four, ticks=(MINUTE,))
    near, far = gives(s, 6, 1, slots=1, name="near"), gives(s, -16, 1, slots=2, name="far")
    asks(s, 15, 1, (("iron-plate", 250),))
    yield s.done()
    s = start("two-kinds", "a chest that asks for two kinds", bonus=four, ticks=(MINUTE,))
    gives(s, -12, 1)
    gives(s, -12, 3, "copper-plate", name="gives-copper")
    asks(s, 15, 1, (("iron-plate", 90), ("copper-plate", 60)))
    yield s.done()
    s = start("few", "two robots and a chest that never has enough", many=2, bonus=four)
    gives(s, -20, 1)
    asks(s, 22, 1, (("iron-plate", 4000),))
    s.wrong = (s.port, {"holds": [["logistic-robot", 3]]})
    yield s.done()
    s = start("many", "fifty robots and a chest that never has enough", many=50, bonus=four)
    gives(s, -20, 1)
    asks(s, 22, 1, (("iron-plate", 4000),))
    s.wrong = (s.port, {"holds": [["logistic-robot", 20]]})
    yield s.done()
    # The other chests.
    s = start("active-to-storage", "a chest that wants to be rid of its plates, and one that stores", bonus=four, ticks=(MINUTE,))
    gives(s, -12, 1, is_="active-provider-chest", slots=2)
    s.put("storage-chest", 15, 1, name="stores", watch=True)
    yield s.done()
    s = start("buffer", "a buffer chest that serves a requester", bonus=four, ticks=(MINUTE,))
    gives(s, -20, 1)
    asks(s, 10, 1, (("iron-plate", 100),), is_="buffer-chest", name="buffer")
    asks(s, 18, 1, (("iron-plate", 100),), from_buffers=True)
    yield s.done()


def expand(data):
    all_ = [s for part in (machines, outlets, onto_belts, belts, arms, arms_that_burn, pumps, fluids, pipes, trains, robots) for s in part(data)]
    names = [s["name"] for s in all_]
    double = {n for n in names if names.count(n) > 1}
    assert not double, "two scenes called %s" % sorted(double)
    return all_
