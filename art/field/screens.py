#!/usr/bin/env python3
"""A proposal for the look of the mod's screens: pictures on one sheet, and nothing in the game.

    python3 art/field/screens.py [--keep]      draws sheet 46 into local/art-review (--keep: and does not copy it to Downloads)

Drawn as the game would: in units of the interface, every unit `k` pixels at interface scale `k`, icons sampled to the nearest
texel, letters from the game's own font, read from the installed game and never copied here. What is original is the look: a
cabinet of dark sheet steel, type plates, wells that are lit when something is in them, and small numerals drawn for it.
The amounts are made up for the pictures."""
import argparse
import functools
import io
import shutil
from types import SimpleNamespace
import numpy as np
from PIL import Image, ImageDraw
import scene
from palette import PAINTS, _rgb
from show import BG, DEST, DOWNLOADS, INK, LINE, ROOT, SOFT, text as say, wrap

ITEM = ROOT / "mod/src/main/resources/assets/throughput/textures/item"      # the icons as the mod has them
WIDE = 3240                                     # wider than the other sheets: two scales side by side
W, H = 236, 236                                 # SimMenu's own measure: it fits the smallest window, 320 by 240
STEEL = dict(EDGE=(12, 12, 13), PLATE=(42, 43, 43), LIT=(78, 78, 74), SHADE=(26, 27, 27), FIELD=(31, 32, 32), EMPTY=(46, 48, 46), FULL=(88, 90, 85), TEXT=(214, 209, 197), DIM=(163, 159, 148),
             CHOSEN=(224, 160, 48), RED=(208, 72, 58), GREEN=(124, 168, 72), CREAM=(201, 193, 168), DARK=(24, 25, 26), QUIET=(52, 52, 50), KEY=(58, 59, 58), KEYLIT=(100, 100, 94), HOLLOW=(20, 21, 21),
             WORK=(184, 128, 40), BARRED=(150, 96, 40), TIPEDGE=(112, 106, 92), TIP=(19, 20, 21), BONUS=(124, 84, 136), BANDS=None)
# the paints of the approved machines: bottle-green enamel, a band in the paint of the machine it belongs to, and cream for what is chosen
ENAMEL = dict(STEEL, EDGE=(9, 12, 11), PLATE=(37, 48, 44), LIT=(76, 91, 84), SHADE=(22, 29, 27), FIELD=(26, 34, 31), EMPTY=(38, 48, 44), FULL=(94, 104, 97), TEXT=(219, 214, 199), DIM=(156, 167, 156),
              CHOSEN=(232, 222, 190), QUIET=(46, 57, 53), KEY=(55, 69, 63), KEYLIT=(104, 121, 112), HOLLOW=(15, 20, 18), WORK=(92, 136, 172), BARRED=(116, 128, 120), TIPEDGE=(150, 143, 122), TIP=(17, 22, 20),
              BONUS=(150, 108, 128), BANDS={"machine": "blue", "chest": "teal"})
C = SimpleNamespace(**STEEL)

NUM = {"0": "###,#.#,#.#,#.#,###", "1": ".#.,##.,.#.,.#.,###", "2": "###,..#,###,#..,###", "3": "###,..#,.##,..#,###", "4": "#.#,#.#,###,..#,..#", "5": "###,#..,###,..#,###",
       "6": "###,#..,###,#.#,###", "7": "###,..#,..#,.#.,.#.", "8": "###,#.#,###,#.#,###", "9": "###,#.#,###,..#,###", ".": ".,.,.,.,#", "k": "#..,#.#,##.,#.#,#.#", "M": "#...#,##.##,#.#.#,#...#,#...#",
       "/": "..#,..#,.#.,#..,#..", "%": "#.#,..#,.#.,#..,#.#", "+": "...,.#.,###,.#.,...", "-": "...,...,###,...,...", " ": "..,..,..,..,.."}


class Font:
    """The game's letters: cells of eight by eight, as wide as what is in them."""

    def __init__(self):
        scene.ground_texture("stone")           # opens the installed game's file
        if not scene._ZIP:
            raise SystemExit("the game is not installed here, so there are no letters to draw with")
        a = np.asarray(Image.open(io.BytesIO(scene._ZIP.read("assets/minecraft/textures/font/ascii.png"))).convert("RGBA"))[..., 3] > 0
        self.cells = {chr(c): a[c // 16 * 8:c // 16 * 8 + 8, c % 16 * 8:c % 16 * 8 + 8] for c in range(33, 127)}
        self.wide = {c: int(np.nonzero(m.any(0))[0].max()) + 2 for c, m in self.cells.items()}
        self.wide[" "] = 4

    def width(self, s):
        return sum(self.wide[c] for c in s) - 1


FONT = Font()
ART = functools.cache(lambda name: Image.open(ITEM / (name + ".png")).convert("RGBA"))


class Screen:
    """A canvas in interface units at scale `k`."""

    def __init__(self, w, h, k, back=(17, 18, 20)):
        self.k, self.im = k, Image.new("RGB", (w * k, h * k), back)
        self.d, self.ox, self.oy = ImageDraw.Draw(self.im, "RGBA"), 0, 0

    def fill(self, x, y, w, h, c, a=255):
        k, x, y = self.k, x + self.ox, y + self.oy
        if w > 0 and h > 0:
            self.d.rectangle((x * k, y * k, (x + w) * k - 1, (y + h) * k - 1), (*c, a))

    def mask(self, x, y, m, c):
        for j, i in zip(*np.nonzero(m)):
            self.fill(x + int(i), y + int(j), 1, 1, c)

    def text(self, x, y, s, c=None, shadow=False):
        c = c or C.TEXT
        for ch in s:
            if ch != " ":
                if shadow:
                    self.mask(x + 1, y + 1, FONT.cells[ch], tuple(v // 4 for v in c))
                self.mask(x, y, FONT.cells[ch], c)
            x += FONT.wide[ch]

    def right(self, x, y, s, c=None):
        self.text(x - FONT.width(s), y, s, c)

    def num(self, x, y, s, c=(255, 255, 255)):
        """Numerals of three by five units in a dark line, that end at `x`, `y`."""
        g = [np.array([[v == "#" for v in r] for r in NUM[ch].split(",")]) for ch in s]
        x -= sum(m.shape[1] + 1 for m in g)
        at = [x + sum(m.shape[1] + 1 for m in g[:i]) for i in range(len(g))]
        for x0, m in zip(at, g):
            p = np.pad(m, 1)
            self.mask(x0 - 1, y - 6, p | np.roll(p, 1, 0) | np.roll(p, -1, 0) | np.roll(p, 1, 1) | np.roll(p, -1, 1) | np.roll(p, (1, 1), (0, 1)), C.EDGE)
        for x0, m in zip(at, g):
            self.mask(x0, y - 5, m, c)

    def old(self, x, y, s):
        """As counts are drawn today: the game's letters at three quarters of their size."""
        k, size = self.k, min(.75, 17 / (FONT.width(s) + 1))
        w = FONT.width(s) + 1
        m = np.zeros((9, w + 1), bool)
        px = 0
        for ch in s:
            c = FONT.cells[ch]
            n = min(c.shape[1], w + 1 - px)
            m[:8, px:px + n] |= c[:, :n]
            px += FONT.wide[ch]
        sh = np.roll(np.roll(m, 1, 0), 1, 1)
        x0, y0 = (self.ox + x - w * size) * k, (self.oy + y - 8 * size) * k
        for q, c in ((sh, (63, 63, 63)), (m, (255, 255, 255))):
            for j in range(int(9 * size * k) + 1):
                for i in range(int((w + 1) * size * k) + 1):
                    a, b = int((j + .5) / size / k), int((i + .5) / size / k)
                    if a < 9 and b < w + 1 and q[a, b]:
                        self.im.putpixel((int(x0) + i, int(y0) + j), c)

    def icon(self, x, y, name, size=16, faint=False):
        a = ART(name).resize((size * self.k,) * 2, Image.NEAREST)
        if faint:
            a.putalpha(a.getchannel("A").point(lambda v: v * 5 // 16))
        self.im.paste(a, ((x + self.ox) * self.k, (y + self.oy) * self.k), a)

    # ---- what the screens are made of
    def plate(self, x, y, w, h, c=None, lit=None, shade=None):
        self.fill(x + 1, y, w - 2, h, C.EDGE)
        self.fill(x, y + 1, w, h - 2, C.EDGE)
        self.fill(x + 1, y + 1, w - 2, h - 2, c or C.PLATE)
        self.fill(x + 1, y + 1, w - 2, 1, lit or C.LIT)
        self.fill(x + 1, y + h - 2, w - 2, 1, shade or C.SHADE)

    def field(self, x, y, w, h, c=None):
        self.fill(x, y, w, h, C.SHADE)
        self.fill(x + 1, y + 1, w - 1, h - 1, C.LIT)
        self.fill(x + 1, y + 1, w - 2, h - 2, c or C.FIELD)

    def bolt(self, x, y):
        self.fill(x, y, 2, 2, (110, 106, 96))
        self.fill(x + 1, y + 1, 1, 1, C.EDGE)

    def name(self, x, y, s):
        """An engraved plate, as machines carry one."""
        w = FONT.width(s) + 17
        self.fill(x, y, w, 13, C.EDGE)
        self.fill(x, y, w - 1, 12, C.CREAM)
        self.fill(x, y, w - 1, 1, (228, 221, 200))
        self.fill(x, y + 11, w - 1, 1, (150, 143, 122))
        for bx in (x + 3, x + w - 6):
            self.fill(bx, y + 5, 2, 2, (112, 106, 90))
        self.text(x + 8, y + 2, s, C.DARK)
        return w

    def slot(self, x, y, name=None, n=None, faint=False, hot=False, shut=False, size=16):
        """Its well is lit when something is in it. `x`, `y` is the corner of its edge."""
        self.field(x, y, size + 2, size + 2, C.FULL if name and not faint else C.EMPTY)
        if name:
            self.icon(x + 1, y + 1, name, size, faint)
        if shut:                                # machines may not fill it: a lattice is drawn across
            for i in range(0, 16, 4):
                self.fill(x + 1 + i, y + 1, 1, 16, C.BARRED, 200)
            self.fill(x + 1, y + 1, 16, 1, C.BARRED)
        if hot:
            self.fill(x + 1, y + 1, size, size, C.CHOSEN, 70)
            for q in ((x, y, size + 2, 1), (x, y + size + 1, size + 2, 1), (x, y, 1, size + 2), (x + size + 1, y, 1, size + 2)):
                self.fill(*q, C.CHOSEN)
        if n:
            self.num(x + size + 2, y + size + 1, n)

    def gauge(self, x, y, w, h, full, c, step=10):
        self.field(x, y, w, h, C.HOLLOW)
        self.fill(x + 1, y + 1, round((w - 2) * full), h - 2, c)
        for i in range(x + step, x + w - 1, step):
            self.fill(i, y + 1, 1, h - 2, C.EDGE, 120)

    def lamp(self, x, y, c):
        self.fill(x, y, 7, 7, C.EDGE)
        self.fill(x + 1, y + 1, 5, 5, c)
        self.fill(x + 1, y + 1, 2, 1, (255, 255, 255), 130)

    def button(self, x, y, s, w=None, on=False):
        w = w or FONT.width(s) + 10
        self.plate(x, y, w, 13, C.KEY, C.KEYLIT)
        self.text(x + (w - FONT.width(s)) // 2, y + 3, s, C.CHOSEN if on else C.TEXT)
        return w

    def tabs(self, names, now):
        w = max(map(FONT.width, names)) + 14
        for i, s in enumerate(names):
            on = i == now
            if on and C.BANDS:                  # what is chosen is a plate of cream, as the name is
                self.plate(-w, 6 + i * 18, w + 1, 17, C.CREAM, (228, 221, 200), (150, 143, 122))
                self.text(-w + 7, 11 + i * 18, s, C.DARK)
                continue
            self.plate(-w, 6 + i * 18, w + (2 if on else 0), 17, C.PLATE if on else C.SHADE, C.LIT if on else C.QUIET)
            if on:
                self.fill(-w + 1, 7 + i * 18, 2, 15, C.CHOSEN)
                self.fill(0, 7 + i * 18, 2, 15, C.PLATE)
            self.text(-w + 7, 11 + i * 18, s, C.TEXT if on else C.DIM)

    def tip(self, x, y, lines):
        """Nothing shines through it."""
        w, h = max(FONT.width(s) for s, _ in lines) + 12, len(lines) * 10 + 7
        self.fill(x - 1, y - 1, w + 2, h + 2, C.EDGE)
        self.fill(x, y, w, h, C.TIPEDGE)
        self.fill(x + 1, y + 1, w - 2, h - 2, C.TIP)
        self.fill(x + 1, y + 1, 2, h - 2, C.CHOSEN)
        for i, (s, c) in enumerate(lines):
            self.text(x + 7, y + 4 + i * 10, s, c)

    def pointer(self, x, y):
        k, x, y = self.k, (x + self.ox) * self.k, (y + self.oy) * self.k
        p = [(0, 0), (0, 11), (3, 8), (5, 12), (7, 11), (5, 7), (8, 7)]
        self.d.polygon([(x + a * k, y + b * k) for a, b in p], (240, 240, 240), (10, 10, 10))

    def cabinet(self, title, kind=None):
        self.plate(0, 0, W, H)
        if C.BANDS and kind in C.BANDS:         # in the paint of the machine that was opened
            paint = _rgb(PAINTS[C.BANDS[kind]])
            for y, h, k in ((1, 20, 1.12), (1, 1, 1.7), (19, 1, .8), (20, 1, .45)):
                self.fill(1, y, W - 2, h, tuple(round(v * k) for v in paint))
        for x, y in ((3, 3), (W - 5, 3), (3, H - 5), (W - 5, H - 5)):
            self.bolt(x, y)
        return self.name(9, 6, title)

    def pockets(self, held):
        """What the player carries, in the lower half of the same cabinet."""
        self.fill(1, 135, W - 2, 1, C.EDGE)
        self.fill(1, 136, W - 2, 1, C.LIT)
        self.text(38, 140, "Inventory", C.DIM)
        for i in range(36):
            x, y = 37 + i % 9 * 18, 151 + i // 9 * 18 + (4 if i > 26 else 0)
            self.slot(x, y, *held.get(i, ()))


POCKETS = {0: ("iron-plate", "64"), 1: ("electronic-circuit", "64"), 2: ("electronic-circuit", "18"), 9: ("express-transport-belt", "64"), 10: ("express-underground-belt", "12"), 11: ("stack-inserter", "22"),
           27: ("express-transport-belt", "64"), 28: ("fast-inserter", "40"), 29: ("medium-electric-pole", "16"), 30: ("roboport", "3"), 31: ("piercing-rounds-magazine", "64"), 35: ("repair-pack", "9")}


def machine(s):
    s.tabs(["Machine", "Power", "Circuit"], 0)
    s.cabinet("Assembling machine 3", "machine")
    s.lamp(W - 12 - FONT.width("Working") - 10, 9, C.GREEN)
    s.right(W - 11, 9, "Working", C.TEXT if C.BANDS else C.GREEN)
    s.text(11, 25, "Flying robot frame", C.TEXT)
    s.button(W - 10 - 46, 22, "Change", 46)
    s.field(9, 37, W - 18, 34)
    for i, (n, have, need, full) in enumerate((("steel-plate", "2", "1", 1), ("battery", "8", "2", 1), ("electronic-circuit", "14", "3", 1), ("electric-engine-unit", "", "1", 0))):
        x = 14 + i * 22
        s.slot(x, 41, n, have or None, faint=not have)
        s.gauge(x, 61, 18, 5, 1, C.GREEN if full else C.RED, 99)
    s.gauge(108, 44, 68, 11, .62, C.WORK)
    s.fill(108 + 1, 57, 66, 3, C.HOLLOW)
    s.fill(108 + 1, 57, 26, 3, C.BONUS)
    for i in range(5):                          # an arrow head: this way
        s.fill(178 + i, 44 + i, 1, 11 - 2 * i, C.WORK)
    s.text(110, 62, "20 s", C.DIM)
    s.slot(194, 40, "flying-robot-frame", "3", size=24)
    for i, (a, b) in enumerate((("Speed", "2.5"), ("Per minute", "7.5"), ("Productivity", "+40%"))):
        s.text(11, 76 + i * 11, a, C.DIM)
        s.right(112, 76 + i * 11, b, C.TEXT)
    for i, (a, b) in enumerate((("Power", "1.3 MW"), ("Network", "100%"), ("Made so far", "519"))):
        s.text(124, 76 + i * 11, a, C.DIM)
        s.right(W - 11, 76 + i * 11, b, C.TEXT)
    s.text(11, 118, "Modules", C.DIM)
    for i in range(4):
        s.slot(58 + i * 18, 113, "productivity-module-3")
    s.text(144, 118, "Beacons", C.DIM)
    s.slot(190, 113, "speed-module-3", "8")
    s.pockets(POCKETS)


CHEST = """express-transport-belt:100 stone-brick:100 express-transport-belt:100 productivity-module-3 productivity-module-3 fast-inserter:50 fast-transport-belt:100 express-transport-belt:100 blueprint iron-plate:1.2k stack-inserter:50 express-transport-belt:91
speed-module-3:50 fast-transport-belt:100 copper-plate:100 iron-gear-wheel:91 pipe:100 stone-furnace:20 blueprint steel-plate:100 express-transport-belt:100 uranium-235:3 stone-brick:100 copper-cable:200
grenade:9 fast-transport-belt:100 rail:47 stone-brick:100 electronic-circuit:200 advanced-circuit:200 fast-inserter:50 coal:50 express-transport-belt:100 processing-unit:100 flying-robot-frame:50 fast-transport-belt:100
- - - - - - - - - - - -""".split()


def chest(s, tip=True):
    s.tabs(["Contents", "Robots", "Network"], 0)
    s.cabinet("Storage chest", "chest")
    s.right(W - 11, 9, "36 of 48 slots", C.TEXT)
    for i, c in enumerate(CHEST):
        n = c.split(":")
        s.slot(10 + i % 12 * 18, 24 + i // 12 * 18, n[0] if n[0] != "-" else None, n[1] if len(n) > 1 else None, hot=i == 2 and tip, shut=i >= 40)
    s.text(11, 101, "Machines may fill", C.DIM)
    s.button(104, 98, "-", 13)
    s.field(118, 98, 24, 13)
    s.text(124, 101, "40", C.CHOSEN)
    s.button(143, 98, "+", 13)
    s.text(161, 101, "of 48", C.DIM)
    s.text(11, 119, "Kept for", C.DIM)
    s.slot(56, 114)
    s.text(79, 119, "anything", C.TEXT)
    w = s.button(W - 10 - 48, 117, "Take all", 48)
    s.button(W - 10 - w - 2 - 30, 117, "Sort", 30)
    s.pockets(POCKETS)
    if tip:
        s.tip(66, 37, [("Express transport belt", C.TEXT), ("100 here, 482 in this chest", C.DIM)])
        s.pointer(56, 33)


GROUPS = [("Transport", "express-transport-belt"), ("Machines", "assembling-machine-2"), ("Parts", "electronic-circuit"), ("Fluids", "storage-tank"), ("Power", "solar-panel"), ("Science", "chemical-science-pack"), ("Arms", "gun-turret"), ("Space", "thruster")]
LISTS = {0: ["transport-belt fast-transport-belt express-transport-belt turbo-transport-belt underground-belt fast-underground-belt express-underground-belt turbo-underground-belt splitter fast-splitter express-splitter turbo-splitter",
             "burner-inserter inserter long-handed-inserter fast-inserter bulk-inserter stack-inserter", "wooden-chest iron-chest steel-chest storage-chest passive-provider-chest active-provider-chest requester-chest buffer-chest",
             "rail rail-ramp rail-support train-stop rail-signal rail-chain-signal locomotive cargo-wagon fluid-wagon artillery-wagon", "roboport logistic-robot construction-robot"],
         2: ["iron-plate copper-plate steel-plate tungsten-plate holmium-plate lithium-plate", "iron-gear-wheel iron-stick copper-cable plastic-bar sulfur battery low-density-structure", "electronic-circuit advanced-circuit processing-unit quantum-processor supercapacitor superconductor",
             "engine-unit electric-engine-unit flying-robot-frame rocket-part", "speed-module speed-module-2 speed-module-3 efficiency-module efficiency-module-2 efficiency-module-3 productivity-module productivity-module-2 productivity-module-3"]}


def recipes(s, now=0, hot="requester-chest", of=(("steel-chest", None), ("electronic-circuit", "3"), ("advanced-circuit", "1")), time="0.5 s"):
    s.cabinet("Choose a recipe")
    s.field(112, 6, 96, 13)
    s.text(116, 9, "Type to search", C.DIM)
    s.button(W - 23, 6, "x", 13)
    y = 25
    for i, (n, i_) in enumerate(GROUPS):         # a tab for each group, with its picture
        on = i == now
        s.plate(8, y, 25 if on else 22, 21, C.PLATE if on else C.SHADE, C.LIT if on else C.QUIET)
        if on:
            s.fill(9, y + 1, 2, 19, C.CHOSEN)
        s.icon(12, y + 2, i_)
        y += 20
    s.field(30, 24, W - 39, 163)
    s.fill(30, 25 + now * 20 + 1, 2, 19, C.FIELD)
    s.text(37, 28, GROUPS[now][0], C.TEXT)
    s.right(W - 18, 28, "%d recipes" % sum(len(g.split()) for g in LISTS[now]), C.DIM)
    y, at = 39, None
    for g in LISTS[now]:                        # every kind begins on a line of its own
        g = g.split()
        for i, n in enumerate(g):
            x = 36 + i % 10 * 18
            yy = y + i // 10 * 18
            if yy > 168:
                break
            s.slot(x, yy, n, hot=n == hot)
            at = (x, yy) if n == hot else at
        y += -(-len(g) // 10) * 18 + 3
    if y > 188:                                 # more than fits: how much, and where one is
        s.field(W - 15, 39, 5, 145, C.HOLLOW)
        s.fill(W - 14, 40, 3, 143 * 145 // (y - 39), (150, 146, 132))
    s.field(9, 190, W - 18, 38)                 # what is under the mouse, told where it covers nothing
    s.slot(13, 196, hot, size=24)
    s.text(44, 194, hot.replace("-", " ").capitalize(), C.TEXT)
    s.right(W - 14, 194, time, C.DIM)
    for i, (n, c) in enumerate(of):
        s.slot(44 + i * 20, 206, n, c)
    s.text(110, 211, "Quality", C.DIM)
    for i in range(5):
        s.plate(150 + i * 14, 208, 13, 13, C.KEY if i else C.CREAM, C.KEYLIT)
        for q in range(i + 1):
            s.fill(153 + i * 14 + q % 3 * 3, 212 + q // 3 * 3, 2, 2, C.DARK if not i else C.CHOSEN)
    if at:
        s.pointer(at[0] + 9, at[1] + 9)


def numerals(s, new):
    """The same twelve slots with today's counts and with the ones proposed."""
    for i, c in enumerate(("express-transport-belt:100", "iron-plate:1.2k", "copper-cable:200", "electronic-circuit:47", "coal:50", "uranium-235:3", "steel-plate:999k", "stone-brick:12M")):
        n, q = c.split(":")
        s.slot(2 + i * 18, 2, n)
        (s.num if new else s.old)(*((20 + i * 18, 19) if new else (20 + i * 18, 20)), q)


NOTES = [
    ("machine", "Machine", 643, machine, 62,
     ["Its name is on a type plate, as on a real machine; beside it a lamp, and the state in words.",
      "From left to right it says what it does: what goes in, how far it is, what comes out.",
      "Under each part is a bar: green when there is enough for the next one, red when it is what the machine waits for.",
      "A well is lighter when something is in it, so that dark things stand out and empty slots stay quiet.",
      "The same cabinet holds your own things below: one panel, not two."]),
    ("chest", "Chest", 644, chest, 62,
     ["Slots that machines may not fill have bars across them. The number below sets how many; today a gauge says it, and one must count.",
      "What a storage chest is kept for is on the first page, not behind a tab.",
      "Sort and Take all as buttons.",
      "What is written over the slots covers them: nothing shines through."]),
    ("recipes", "Recipe list with groups", 645, recipes, 6,
     ["Eight groups down the side, each with a picture. Within a group every kind begins on a line of its own: belts, inserters, chests, rails.",
      "Typing searches all groups at once, as today.",
      "What the recipe takes is told at the foot, so that nothing covers the list while you look through it.",
      "Quality is chosen by its number of dots."]),
]


OWN = ("Dark grey with orange for what is chosen comes close to the colours of the game's own screens. This is the same layout in the paints of the machines you approved: a cabinet in bottle-green enamel, across its top a band in "
       "the paint of what you opened (blue for assembling machines, teal for the storage chest, red for furnaces, ochre for drills), and cream for what is chosen, the cream of the type plates. My advice is this one.")


def picture(paint, side, k, back=(17, 18, 20)):
    s = Screen(W + side + 8, H + 8, k, back)
    s.ox, s.oy = side + 2, 4
    paint(s)
    return s.im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--only", help="machine, chest or recipes, into a file of its own")
    ap.add_argument("--own", action="store_true", help="with --only: in our own colours")
    a = ap.parse_args()
    if a.only:
        vars(C).update(ENAMEL if a.own else STEEL)
        for name, _, _, paint, side, _ in NOTES:
            if name == a.only:
                picture(paint, side, 4).save(DEST / ("screen-%s.png" % name))
        return
    im = Image.new("RGB", (WIDE, 12000), BG)
    say(im, (60, 60), "The look of the screens: a proposal (items 643 to 647)", 64)
    y = 150
    for t in wrap("Nothing of this is in the game, and it is not decided: say which numbers you like and what should change. Every picture is drawn as the game would draw it, at interface scale 3 on the left and "
                  "scale 2 on the right, twice as large here as on the screen. All of it is drawn by rule, with no pictures but the icons. The amounts are made up.", 30, WIDE - 120):
        say(im, (60, y), t, 30, SOFT)
        y += 42
    for name, title, n, paint, side, notes in NOTES:
        y += 40
        ImageDraw.Draw(im).line((60, y, WIDE - 60, y), LINE, 3)
        say(im, (60, y + 20), "%d   %s" % (n, title), 48)
        y += 110
        x = 60
        for k in (3, 2):
            if paint is recipes and k == 2:
                paint = functools.partial(recipes, now=2, hot="flying-robot-frame", of=(("steel-plate", None), ("battery", "2"), ("electronic-circuit", "3")), time="20 s")
            p = picture(paint, side, k)
            p = p.resize((p.width * 2, p.height * 2), Image.NEAREST)
            im.paste(p, (x, y))
            x2, tall = x, p.height
            x += p.width + 40
        yy = y + tall + 30
        for t in notes:
            for i, line in enumerate(wrap(t, 27, WIDE - 60 - x2)):
                say(im, (x2, yy), line, 27)
                yy += 36
            yy += 10
        y += 244 * 6
        y = max(y, yy)
    y += 40
    ImageDraw.Draw(im).line((60, y, WIDE - 60, y), LINE, 3)
    say(im, (60, y + 20), "646   Counts, and what is written over the slots", 48)
    y += 110
    for col, k in ((60, 3), (1560, 2)):
        for j, (new, s) in enumerate(((False, "today, scale %d" % k), (True, "proposed, scale %d" % k))):
            c = Screen(148, 22, k, C.PLATE)
            numerals(c, new)
            p = c.im.resize((c.im.width * 3, c.im.height * 3), Image.NEAREST)
            say(im, (col, y + j * 270), s, 27, SOFT)
            im.paste(p, (col, y + 40 + j * 270))
    y += 560
    for t in ("Numerals of our own, three by five units, each in a dark line. They are whole pixels at every scale; today's letters are shrunk to three quarters, which makes them uneven at scales 2 and 3.",
              "What is written over the slots gets a ground of its own that lets nothing through. Today it is the game's, a sixteenth of which is clear: white counts shine through it."):
        for line in wrap(t, 27, WIDE - 120):
            say(im, (60, y), line, 27)
            y += 36
        y += 10
    vars(C).update(ENAMEL)                      # the same once more, in our own colours
    y += 40
    ImageDraw.Draw(im).line((60, y, WIDE - 60, y), LINE, 3)
    say(im, (60, y + 20), "647   Machine and chest in colours of our own: this, or the grey above?", 48)
    y += 110
    for t in wrap(OWN, 27, WIDE - 120):
        say(im, (60, y), t, 27)
        y += 36
    y += 20
    for pair in ((machine, chest), (chest, machine)):
        x = 60
        for paint, k in zip(pair, (3, 2)):
            p = picture(paint, 62, k)
            im.paste(p.resize((p.width * 2, p.height * 2), Image.NEAREST), (x, y))
            x += p.width * 2 + 40
        y += 244 * 6 + 40
    im = im.crop((0, 0, WIDE, y + 20))
    DEST.mkdir(parents=True, exist_ok=True)
    f = DEST / "Sheet 46 - items 643 to 647, screens, a proposal.jpg"
    im.save(f, quality=93)
    print(f)
    if DOWNLOADS.is_dir() and not a.keep:
        shutil.copy2(f, DOWNLOADS)


if __name__ == "__main__":
    main()
