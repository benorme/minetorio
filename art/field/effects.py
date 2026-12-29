#!/usr/bin/env python3
"""Effects: what flies, burns, smokes and sparks. Small pictures with hard edges, drawn by rule.

    python3 art/field/effects.py [names]       draw them into local/field, ready for the mod's textures/block/effect
    python3 art/field/effects.py --check       the same, and compare with what was decided (effects.json)
    python3 art/field/effects.py --accept      draw, and record what they look like now
    python3 art/field/effects.py --sheet       sheet 47, into local/art-review and the owner's Downloads
    python3 art/field/effects.py --record      put their numbers in the register

A shot's own picture lies along its way: across is its width, up is where it flies. `<name>-muzzle` and `<name>-hit` face the
camera, their frames one below another. A texel is there or not. Sides are multiples of 16, for they go into the atlas of blocks,
where a narrower picture would take a mipmap from every block."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import record as proof                              # noqa: E402
ROOT = HERE.parents[1]
OUT, PROVEN, REGISTER = ROOT / "local/field/assets/throughput/textures/block/effect", HERE / "effects.json", ROOT / "art/review/items.json"


def ramp(*hexes):
    return np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in hexes], np.uint8)


FIRE = ramp("15110f", "2b1a13", "5a1a08", "a2300d", "e05a18", "ff9a30", "ffd873", "fff6d8")        # soot to white heat
SMOKE = ramp("171514", "262321", "37332f", "4c4741", "655f56", "7f786d", "979083")                 # burnt oil and powder
SOOT = ramp("0f0d0c", "1a1716", "262220", "332e2b", "403a36", "4c4641", "58514b")                  # smoke in a picture that gives light: it must not shine by night
PALE = ramp("4c4d4b", "646663", "7e817d", "989b96", "b0b3ad", "c5c8c1")                            # a propellant's
DUST = ramp("41352a", "5b4b38", "77644a", "93805f", "ad9b79", "c4b494")
ACID = ramp("2a220a", "54450f", "826d18", "b0962a", "d8c257", "f6edb0")                            # a bombardier beetle's: benzoquinone, brown-yellow
COLD = ramp("0b4a6b", "0f6d8f", "1899b4", "4fd0dc", "b4f3f4", "f6ffff")                             # the light in the laser turret's slits
ARC = ramp("3a4fae", "6f8ff0", "a9c8ff", "dcebff", "ffffff")
ICHOR = ramp("231d0e", "433915", "6b5c1e", "95822f", "bfae55")                                     # what a beetle bleeds
SHELL = ramp("23100b", "3d1c12", "5e2d1c", "7f432b", "a3623f")                                     # its horn
BRASS, STEEL, OLIVE, COPPER = ramp("3b2c12", "6f5423", "a9843a", "d9b765"), ramp("1f2225", "3b4045", "646b70", "949ca0", "c9cfd0"), ramp("20241a", "363c2a", "505840", "6d7657"), ramp("47220f", "7d4020", "b5653a", "dc9466")


# ---- noise, by place and seed: the same on every machine ------------------------------------------
def h(x, y, s=0):
    x, y = np.asarray(x, np.int64), np.asarray(y, np.int64)
    v = (x * 374761393 + y * 668265263 + int(s) * 2147483647 + 144665) & 0xffffffff
    for turn, by in ((13, 1274126177), (16, 1103515245)):
        v = ((v ^ (v >> turn)) * by) & 0xffffffff
    return ((v ^ (v >> 13)) & 0xffff) / 65535


def noise(x, y, cell, s=0):
    """Smooth, 0 to 1, in two sizes."""
    out = 0
    for c, k in ((cell, .68), (cell / 2.1, .32)):
        u, v = np.asarray(x) / c + 37.3, np.asarray(y) / c + 11.9
        i, j = np.floor(u), np.floor(v)
        f, g = u - i, v - j
        f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
        a, b, d, e = (h(i + p, j + q, s) for q in (0, 1) for p in (0, 1))
        out = out + k * ((a * (1 - f) + b * f) * (1 - g) + (d * (1 - f) + e * f) * g)
        s += 17
    return out


class Pic:
    """A canvas; colours by ramp and step."""

    def __init__(self, w, high):
        self.w, self.h = w, high
        self.a = np.zeros((high, w, 4), np.uint8)
        self.y, self.x = (v + .5 for v in np.mgrid[0:high, 0:w])

    def put(self, where, r, step):
        i = np.clip(np.floor(np.broadcast_to(step, where.shape)), 0, len(r) - 1).astype(int)
        self.a[where, :3] = r[i][where]
        self.a[where, 3] = 255

    def dot(self, x, y, r, step, w=1, high=1):
        x, y = math.floor(x), math.floor(y)
        if x + w > 0 and y + high > 0 and x < self.w and y < self.h:
            self.a[max(0, y):y + high, max(0, x):x + w] = (*r[int(np.clip(step, 0, len(r) - 1))], 255)

    def clear(self, where):
        self.a[where] = 0

    def line(self, x0, y0, x1, y1, r, step, w=1):
        n = max(1, math.ceil(max(abs(x1 - x0), abs(y1 - y0)) * 1.5))
        for i in range(n + 1):
            t = i / n
            self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, step(t) if callable(step) else step, w, w)

    def puff(self, x, y, r, heat=0.0, smoke=SMOKE, tone=2.6, seed=0, thin=0.0, light=(-.42, -.74, .52), fire=FIRE):
        """A billow: lit from above, its edge in lobes. `heat` over about .3 shows as fire, hottest in its middle; `thin` eats holes in it."""
        dx, dy = (self.x - x) / r, (self.y - y) / r
        rough = noise(self.x + seed * 7.3, self.y - seed * 3.1, max(2.2, r * .7), seed)
        d = np.hypot(dx, dy) / (.74 + .52 * rough)
        on = (d < 1) & (self.x > 1) & (self.y > 1) & (self.x < self.w - 1) & (self.y < self.h - 1)
        nz = np.sqrt(np.clip(1 - d * d, 0, 1))
        fine = noise(self.x, self.y, 2.4, seed + 5)
        lit = dx * light[0] + dy * light[1] + nz * light[2]
        if thin:
            on &= noise(self.x, self.y, 3.4, seed + 9) * .8 + nz * .35 > thin
        self.put(on, smoke, tone + 2.1 * lit + 1.5 * (fine - .5))
        if heat > 0:
            hot = heat + .85 * (rough - .5) + .5 * (fine - .5) + .55 * (nz - .62)
            self.put(on & (hot > .3), fire, 1.6 + hot * 5.6)

    def star(self, x, y, r, points, col, seed=0, inner=.34, core=.42):
        """A flash: spikes of uneven length, white in the middle."""
        dx, dy = self.x - x, self.y - y
        a, d = np.arctan2(dy, dx), np.hypot(dx, dy)
        k = (a / math.tau * points + 100 + h(0, 0, seed)) % 1
        which = np.floor(a / math.tau * points + 100 + h(0, 0, seed))
        reach = r * (.55 + .45 * h(which, 3, seed)) * (inner + (1 - inner) * np.abs(k * 2 - 1) ** 1.7)
        on = d < reach
        n = len(col)
        self.put(on, col, n - 1 - (d / np.maximum(reach, .01) - core) / (1 - core) * (n - 1.2))


def frames(w, high, n, draw):
    """`draw(pic, k, t)` for each frame, one below another; `t` runs from 0 to 1."""
    out = []
    for k in range(n):
        p = Pic(w, high)
        draw(p, k, k / max(1, n - 1))
        out.append(p.a)
    return np.concatenate(out)


def thrown(p, n, k, col, seed, x, y, speed=2.6, fall=.32, up=1.0, spread=math.pi, dirs=-math.pi / 2, size=1, tail=0, cool=1.0, life=99):
    """Bits thrown from a place, `k` frames ago: they fly, fall and cool."""
    for i in range(n):
        a = dirs + (h(i, 1, seed) * 2 - 1) * spread / 2 * 1.0
        v = speed * (.45 + .75 * h(i, 2, seed))
        if k > life * (.5 + .5 * h(i, 4, seed)):
            continue
        at = lambda q: (x + math.cos(a) * v * q, y + math.sin(a) * v * up * q + fall * q * q)       # noqa: E731
        q = k + .4
        step = len(col) - 1 - cool * k - (h(i, 3, seed) > .6)
        for b in range(tail + 1):
            X, Y = at(max(0, q - b * .28))
            p.dot(X, Y, col, max(0, step - b), size + (h(i, 5, seed) > .7) * (size > 1), size)


# ---- what flies ------------------------------------------------------------------------------------
def ray():
    """A laser: white heat in the turret's own cold light, and dust that lights up in it. No wobble: light goes straight."""
    p = Pic(16, 64)
    d = np.abs(p.x - 8)
    for a, b, share, long, step in ((5, 6, .16, 5, 0), (4, 5, .42, 9, 1), (3, 4, .84, 14, 2), (2, 3, 1.1, 1, 2.4), (1, 2, 1.1, 1, 4), (0, 1, 1.1, 1, 5)):
        side = p.x > 8
        run = np.floor((p.y + 64 * h(side, a, 3)) % 64 / long)
        p.put((d >= a) & (d < b) & (h(run, side * 7 + a, 21) < share), COLD, step + .8 * (h(np.floor(p.y / 3), side, a) - .3))
    return p.a


def ray_muzzle():
    """The slit it leaves by, too bright to look at."""
    return frames(16, 16, 3, lambda p, k, t: (p.star(8, 8, (7.5, 6.4, 4.4)[k], (8, 6, 4)[k], COLD, k + 2, .3, .3), p.puff(8, 8, (3.6, 3.1, 2.0)[k], 0, COLD, 5, k)))


def ray_hit():
    """Horn boils where it lands: a white spot, melt that is thrown off, and a thread of smoke."""
    def draw(p, k, t):
        for i in range(3):
            if k > i:
                q = k - i
                p.puff(16 + (i - 1) * 2.2 + q * .8, 15.5 - q * 2.5, 1.9 + .75 * q, 0, SOOT, 1.4 + .6 * q, 11 + i, .15 * max(0, k - 2))
        if k < 4:
            thrown(p, 14, k, FIRE[2:], 4, 16, 18, 2.7, .34, 1, math.tau * .8, tail=2, cool=.8, life=5)
        r = (3.6, 4.2, 3.3, 2.2, 1.2)[k]
        p.puff(16, 18, r + 1.5, .95 - .16 * k, SOOT, .8, k + 2)
        if k < 4:
            p.puff(16, 18, r, 1.5 - .25 * k, SOOT, 1, k)
        if k < 3:
            p.puff(16, 18, r * .55, 0, COLD, 5.5, k)
    return frames(32, 32, 5, draw)


def spit():
    """A gob of a beetle's own acid, drawn out by its flight, with drops that lag behind."""
    p = Pic(16, 32)
    y = p.y
    t = np.clip((y - 3) / 24, 0, 1)
    wide = 5.6 * np.sqrt(np.clip(t / .22, 0, 1)) * (1 - t) ** .62 * (1 + .30 * (noise(p.x * .4, y, 5, 3) - .5))
    mid = 8 + 1.0 * np.sin(y / 4.6)
    d = np.abs(p.x - mid)
    on = (d < wide) & (y > 3)
    rim = d / np.maximum(wide, .1)
    p.put(on, ACID, 3.6 - 2.6 * rim ** 2 - (p.x > mid) * .9 + 1.4 * (noise(p.x, y, 3, 8) - .5) - t * .8)
    p.put(on & (np.hypot(p.x - 6.3, (y - 8.5) * .7) < 1.5), ACID, 5)
    for x, yy, s in ((8, 28, 2), (6, 30, 1), (10, 25, 1), (4, 21, 1), (12, 19, 1)):
        p.dot(x, yy, ACID, 2.6, s, s)
        p.dot(x, yy, ACID, 3.6)
    return p.a


def spit_muzzle():
    def draw(p, k, t):
        for i in range(4):
            p.puff(8 + (h(i, k, 3) - .5) * (3 + 4 * k), 8 + (h(i, k, 4) - .5) * (3 + 4 * k), 3.4 - .6 * k, 0, ACID, 2.6, i + k, .28 * k)
        thrown(p, 8, k, ACID, 6, 8, 8, 2.4, .2, 1, math.tau, cool=.4)
    return frames(16, 16, 3, draw)


def spit_hit():
    """A crown of drops as it bursts, then a pool that eats and gives off fumes."""
    def draw(p, k, t):
        base = 25
        if k:                                   # the pool
            w = (0, 7, 10.5, 12, 11, 8)[k]
            d = np.hypot((p.x - 16) / w, (p.y - base) / (w * .24)) / (.8 + .4 * noise(p.x, p.y, 4, 2))
            p.put(d < 1, ACID, 3.2 - 1.8 * d + 1.6 * (noise(p.x, p.y, 2.2, k) - .5) - .25 * k)
        if k < 4:                               # the crown
            for i in range(11):
                a = math.tau * i / 11 + .2
                r, up = (3.2, 7.5, 10.5, 12.5)[k], (5, 11, 9, 3)[k] * (.7 + .5 * h(i, 0, 5))
                x, y = 16 + math.cos(a) * r, base + math.sin(a) * r * .28
                for q in range(int(up)):
                    if k < 2 or q > up * (.45 if k == 2 else .1) and q % 3 != 1:
                        p.dot(x + math.cos(a) * q * .18, y - q, ACID, 4.4 - q / max(1, up) * .8 - (math.sin(a) < 0) * 1.4 - .4 * k, 2 if q < up * .5 and k < 2 else 1)
                p.dot(x + math.cos(a) * up * .2, y - up - 1, ACID, 5, 1 + (k < 3), 1 + (k < 3))
        if k == 0:
            p.puff(16, base - 3, 5.5, 0, ACID, 3.4, 1)
        for i in range(3):                      # fumes
            if k >= 2 + i % 2:
                q = k - 1 - i % 2
                p.puff(12 + i * 4.4, base - 4 - 4.2 * q, 2.0 + .7 * q, 0, ramp("56542e", "716e40", "8c8856", "a7a270"), 1.3, i + 20, .3 + .13 * q)
    return frames(32, 32, 6, draw)


def flame():
    """A jet of burning fuel: a dark thread of oil in the middle where it does not burn yet, fire round it, soot at the edge."""
    p = Pic(16, 32)
    t = (p.y - 1) / 30
    wide = (2.6 + 5.0 * np.sin(np.clip(t, 0, 1) * math.pi * .86) ** .8) * (.7 + .6 * noise(p.x * .5, p.y, 5, 4))
    d = np.abs(p.x - 8 - 1.5 * (noise(0 * p.x, p.y, 8, 6) - .5)) / wide
    on = (d < 1) & (p.y > 1) & (p.y < 31)
    hot = 1.12 - .85 * d ** 1.5 - .42 * t + .8 * (noise(p.x, p.y, 3.6, 9) - .5)
    p.put(on, FIRE, 1.2 + 5.6 * hot)
    return p.a


def flame_muzzle():
    def draw(p, k, t):
        for i in range(5):
            a = h(i, k, 2) * math.tau
            p.puff(8 + math.cos(a) * 2.6, 8 + math.sin(a) * 2.6, 3.7 - .4 * (k % 2), .52, SOOT, 1.4, i * 3 + k * 7, .1)
        p.puff(8, 8, 2.2, 1.1, SOOT, 1, k)
    return frames(16, 16, 4, draw)


def tongues(p, k, n, base, high, wide, seed, heat=1.0, count=5):
    """Fire that stands on something: tongues of uneven height that stretch, tear off and go out. It runs in a circle of `n` frames."""
    for i in range(count):
        u = (i + .5) / count * 2 - 1
        x0 = p.w / 2 + u * wide * .82 + (h(i, 1, seed) - .5) * 2
        turn_ = (k / n + h(i, 2, seed)) % 1                      # where this one is in its own turn
        tall = high * (1 - .55 * abs(u)) * (.55 + .5 * math.sin(turn_ * math.tau) ** 2 * (.6 + .4 * h(i, 3, seed)) + .15 * h(i, k, seed))
        y = (base - p.y) / tall
        sway = np.sin(p.y / 3.4 + turn_ * math.tau) * 1.5 * np.clip(y, 0, 1) + (h(i, 4, seed) - .5) * 5 * np.clip(y, 0, 1) ** 1.5
        w = wide / count * 1.9 * np.clip(1 - y, 0, 1) ** .75 * (.8 + .35 * np.sin(np.clip(y, 0, 1) * math.pi)) + .15
        d = np.abs(p.x - x0 - sway) / w
        on = (y > 0) & (y < 1) & (d < 1) & (p.y > 1)
        hot = heat * (1.0 - .62 * y) - .52 * d ** 2 + .35 * (noise(p.x, p.y + turn_ * 14, 3.2, seed + i) - .5)
        hotter = p.a[..., :3].sum(-1) > FIRE[np.clip(1.4 + 5.0 * hot, 0, 7).astype(int)].astype(int).sum(-1)
        p.put(on & ~((p.a[..., 3] > 0) & hotter), FIRE, 1.4 + 5.0 * hot)


def flame_hit():
    """What it wets burns on: a low fire that goes round without a seam, with soot rolling off it."""
    def draw(p, k, t):
        n = 6
        for i in range(3):
            q = ((k + i * 2) % n) / n
            p.puff(16 + (h(i, 1, 7) - .5) * 8 + 3 * q, 14 - 9 * q, 3.0 + 1.6 * q, .22 * (1 - q), SOOT, .8 + 1.2 * q, i + 3, .26 + .40 * q)
        tongues(p, k, n, 30, 24, 10, 5, .84)
        tongues(p, k, n, 31, 10, 13, 9, 1.05, 7)
    return frames(32, 32, 6, draw)


def flame_cloud():
    """What the jet becomes on its way: fire that rolls and swells, hottest within, torn open and sooty when it arrives."""
    def draw(p, k, t):
        for i in range(16):
            a, d = (i * .382 + .25 * h(i, 1, 90)) * math.tau + .7 * t, (.25 + .75 * h(i, 2, 90)) * (8 + 6 * t)
            heat = .80 - .42 * t + .44 * (h(i, 5, 90) - .5) - .012 * d
            p.puff(24 + math.cos(a) * d, 25 + math.sin(a) * d * .85 - 2 * t, (5.4 + 1.2 * t) * (.70 + .5 * h(i, 4, 90)), heat, SOOT, 1.0 + 1.2 * t, 5 * i + k, max(0, t - .3) * .78)
        p.puff(24, 25, 6.4 - 2 * t, .92 - .30 * t, SOOT, 1, k, .1 + .3 * t)
    return frames(48, 48, 8, draw)


def body(p, x0, x1, y0, y1, col, step=2):
    """A turned part, seen from the side: light on the left, dark on the right."""
    w = x1 - x0
    d = (p.x - x0) / w
    p.put((p.x > x0) & (p.x < x1) & (p.y > y0) & (p.y < y1), col, step + 1.5 - 3.2 * np.abs(d - .3) - (d > .8))


def shell():
    """A shell: olive body, copper driving band, brass fuse; its base still glows."""
    p = Pic(16, 32)
    for y in range(3, 14):                      # the ogive
        r = 4.4 * math.sin(min(1, (y - 2) / 11) * math.pi / 2) ** .7
        body(p, 8 - r, 8 + r, y, y + 1, BRASS if y < 7 else OLIVE, 1.4)
    body(p, 3.6, 12.4, 14, 27, OLIVE, 1.4)
    body(p, 3.6, 12.4, 15, 16, ramp("6f6427", "a8973a", "cdbb58"), 1)
    body(p, 3, 13, 23, 25, COPPER, 1.6)
    p.put((np.abs(p.x - 8) < 3.6) & (p.y > 27) & (p.y < 28), FIRE, 4)
    for x in range(4, 12):
        for y in range(28, 28 + int(4 * h(x, 0, 3))):
            p.dot(x, y, FIRE, 5 - (y - 28))
    return p.a


def rocket():
    """A guided missile: grey tube, four fins, a dark seeker head; behind it a short hard flame."""
    p = Pic(16, 48)
    for y in range(2, 9):
        r = 2.9 * math.sin(min(1, (y - 1) / 7) * math.pi / 2) ** .8
        body(p, 8 - r, 8 + r, y, y + 1, STEEL, .6 if y < 6 else 1.8)
    body(p, 5, 11, 9, 28, STEEL, 2.2)
    body(p, 5, 11, 12, 14, ramp("5a1f17", "8a3324", "b04a34"), 1)
    body(p, 5, 11, 21, 22, STEEL, .4)
    for s in (-1, 1):                           # fins
        for y in range(20, 29):
            for d in range(int(min(4, (y - 19) * .8))):
                p.dot(8 + s * (3 + d) - (s < 0), y, STEEL, 2.4 - (s > 0) - (d == 3))
    body(p, 5.9, 10.1, 28, 30, STEEL, .3)
    t = (p.y - 30) / 17
    wide = 2.6 * np.clip(1 - t, 0, 1) ** .8 * (.8 + .5 * noise(p.x, p.y, 3, 4))
    d = np.abs(p.x - 8) / np.maximum(wide, .05)
    p.put((p.y > 30) & (d < 1), FIRE, 7.4 - 2.6 * d - 3.4 * t)
    return p.a


def bullet():
    """A tracer: what one sees of a round is its burning base and the light it draws behind it."""
    p = Pic(16, 32)
    for y in range(1, 31):
        t = (y - 1) / 29
        w = 2.2 * (1 - t) ** .6 + .3
        for x in range(16):
            d = abs(x + .5 - 8)
            if d < w + 1.2 * (h(x, y // 2, 4) > .55) * (1 - t) and (t < .35 or h(x, y // 3, 5) > (t - .3) * .9):
                p.dot(x, y, FIRE, 7.6 - 2.1 * d / max(w, .5) - 3.6 * t)
    return p.a


def bullet_muzzle():
    """The flash at the muzzle, a flower with a hole in it, gone at once."""
    def draw(p, k, t):
        if k < 2:
            thrown(p, 9 - 3 * k, k + 1, FIRE[3:], 55 + k, 8, 8, 3.0, .05, 1, math.tau, tail=3, cool=.6)
            p.puff(8.4, 7.6, (4.4, 2.9)[k], .98 - .2 * k, SOOT, 1, k + 6)
            p.puff(8, 8, (2.3, 1.2)[k], 1.5, SOOT, 1, k)
        if k:
            for i in range(3):
                p.puff(8 + (h(i, k, 2) - .5) * 6 * k * .7, 8 - 1.6 * k + (h(i, k, 3) - .5) * 4, 2.0 + .4 * k, 0, SOOT, 2.0, i + 4, .12 + .24 * k)
    return frames(16, 16, 3, draw)


def bullet_hit():
    """Sparks and a little dust."""
    def draw(p, k, t):
        for i in range(4):
            if k:
                p.puff(8 + (h(i, 0, 3) - .5) * 5 * (k + 1) * .5, 11 - 1.8 * k * h(i, 1, 3), 1.9 + .55 * k, 0, DUST, 2.4, i, .2 * k)
        thrown(p, 7, k, FIRE[2:], 8, 8, 11, 2.7, .34, 1, math.pi * .9, tail=1, cool=1.1)
        if k == 0:
            p.star(8, 11, 5.0, 6, FIRE[3:], 2, .24, .4)
    return frames(16, 16, 4, draw)


def bolt(p, pts, w, seed=0, col=ARC, sheath=1.0):
    """A line of light, thin and hard: white where it is, blue air on both sides of it."""
    d = np.full((p.h, p.w), 99.0)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        l2 = (x1 - x0) ** 2 + (y1 - y0) ** 2 or 1
        u = np.clip(((p.x - x0) * (x1 - x0) + (p.y - y0) * (y1 - y0)) / l2, 0, 1)
        d = np.minimum(d, np.hypot(p.x - x0 - u * (x1 - x0), p.y - y0 - u * (y1 - y0)))
    speck_ = h(np.floor(p.x), np.floor(p.y), seed)
    for r, step in ((w + 1.5 * sheath, 0), (w + .8 * sheath, 1), (w + .25, 2.5), (w * .75, 4)):
        on = d < r
        if step == 0:
            on &= speck_ > .72
        old = p.a[..., :3].sum(-1) * (p.a[..., 3] > 0)
        p.put(on & (old < int(col[int(step)].sum())), col, step)


def jagged(x0, y0, x1, y1, n, by, seed):
    out = []
    for i in range(n + 1):
        t = i / n
        s = by * (h(i, 0, seed) * 2 - 1) * (0 < i < n)
        q = math.hypot(x1 - x0, y1 - y0) or 1
        out.append((x0 + (x1 - x0) * t - (y1 - y0) / q * s, y0 + (y1 - y0) * t + (x1 - x0) / q * s))
    return out


def lightning():
    """An arc. It begins and ends in the middle, so that the pieces of one join; branches leave it forwards."""
    p = Pic(16, 64)
    main_ = jagged(8, 64, 8, 0, 11, 3.6, 5)
    for i, (dx, dy) in ((2, (5, -11)), (5, (-6, -9)), (8, (5, -10))):
        x, y = main_[i]
        bolt(p, jagged(x, y, np.clip(x + dx, 1.5, 14.5), y + dy, 4, 1.3, i), .32, i, sheath=.5)
    bolt(p, main_, .95, 9)
    return p.a


def lightning_muzzle():
    def draw(p, k, t):
        for i in range(6 - k):
            a = math.tau * (i + h(i, k, 3)) / (6 - k)
            r = 6.6 * (.6 + .4 * h(i, k, 4))
            bolt(p, jagged(8, 8, 8 + math.cos(a) * r, 8 + math.sin(a) * r, 3, 1.5, i + 10 * k), .35, i, sheath=.6)
        p.puff(8, 8, 2.3 - .5 * k, 0, ARC, 4.4, k)
    return frames(16, 16, 3, draw)


def lightning_hit():
    """It spreads over what it struck, looking for a way to the ground."""
    def draw(p, k, t):
        n = (6, 6, 5, 4, 3)[k]
        for i in range(n):
            a = math.tau * (i + .95 * h(i, k, 7)) / n
            r, r0 = (10, 14, 14, 14, 13)[k] * (.45 + .55 * h(i, k, 8)), (0, 0, 2, 5, 8)[k]
            pts = jagged(16 + math.cos(a) * r0, 17 + math.sin(a) * r0, 16 + math.cos(a) * r, 17 + math.sin(a) * r * .85, 5, 2.4, i + 9 * k)
            bolt(p, pts, .5 - .06 * k, i, sheath=.4)
            if k < 3 and h(i, k, 11) > .45:
                x, y = pts[3]
                b = a + (.8 if h(i, k, 9) > .5 else -.8)
                bolt(p, jagged(x, y, x + math.cos(b) * 5, y + math.sin(b) * 5, 3, 1.2, i), .3, i, sheath=.2)
        if k < 3:
            p.puff(16, 17, (4.2, 3.2, 1.8)[k], 0, ARC, 4.5, k)
        if k:
            thrown(p, 9, k, FIRE[3:], 9, 16, 17, 2.8, .4, 1, math.tau, cool=.7, life=5)
    return frames(32, 32, 5, draw)


def blast(size, n, seed, dirt=DUST, clods=16):
    """High explosive: a ball too bright to look at with streaks out of it, fire that turns itself inside out, then soot that thins as
    it rises, and earth thrown up."""
    c, s = size / 2, size / 32

    def draw(p, k, t):
        base = c + 5 * s
        grow = 1 - (1 - t) ** 2.2
        if k < 3:                                   # streaks: bits that burn as they fly, faster than the fire
            for i in range(int(15 * s)):
                a, v = h(i, 6, seed) * math.tau, (.5 + .5 * h(i, 7, seed)) * 14 * s
                for q in np.arange((.35, .72, .95)[k], (.62, .92, 1.02)[k], .5 / v):
                    x, y = c + math.cos(a) * v * q, base - 2 * s + math.sin(a) * v * q * .9
                    if 1 <= x < size - 1 and 1 <= y < size - 1:
                        p.dot(x, y, FIRE, (6.9, 5.9, 4.4)[k] - 1.5 * h(i, 8, seed))
        thrown(p, clods, k * 7 / (n - 1), dirt[:4], seed + 3, c, base + 2 * s, 3.3 * s, .36 * s, 1.15, math.pi * .95, size=1 + (size > 32), cool=.1, life=8)
        for i in range(5 if k == 0 else 12):
            u, rise = (i * .382 + .3 * h(i, 1, seed)) % 1 * 2 - 1, h(i, 3, seed)        # it stands on the ground: wide below, narrower as it climbs
            x = c + u * (3.4 + (7.2 - 3.8 * rise) * grow) * s
            y = base + (2.2 - 3.4 * h(i, 2, seed)) * s - (1.0 + 11.5 * rise * (1 - .45 * u * u)) * grow * s
            r = (3.6 + 2.9 * grow) * s * (.75 + .5 * h(i, 4, seed)) * (1 - .3 * max(0, t - .7) / .3)
            x = min(max(x, r * 1.2 + 1), size - r * 1.2 - 1)      # or the frame cuts it
            p.puff(x, y, r, max(0, .98 - 1.42 * t + .34 * (h(i, 5, seed) - .5)), SOOT, 1.2 + 1.6 * t, seed + i * 5 + k, max(0, (t - .45) * 1.35))
        if k < 3:
            p.puff(c, base - 2 * s, (4.8 - 1.2 * k) * s, 1.45 - .3 * k, SOOT, 1, seed + k)
    return frames(size, size, n, draw)


def shell_muzzle():
    """A great gun's: a tongue of fire that breaks up at once, then a bank of black smoke."""
    def draw(p, k, t):
        for i in range(9):
            a, d = h(i, 1, 40) * math.tau, h(i, 2, 40) ** .7
            q = 3 + 7.5 * (1 - (1 - t) ** 2)
            p.puff(16 + math.cos(a) * d * q, 17 + math.sin(a) * d * q * .8 - 3 * t, 3.6 + 2.0 * t, max(0, .86 - 2.6 * t + .3 * (h(i, 3, 40) - .5)), SOOT, 2.4 + 1.0 * t, i + k, max(0, t - .35) * .95)
        if k < 2:
            thrown(p, 14, k + 1, FIRE[3:], 41, 16, 17, 4.4, .1, 1, math.tau, tail=3, cool=.8)
            p.puff(16, 17, (6.4, 5.0)[k], .95 - .2 * k, SOOT, 1, k + 4)
            p.puff(16, 17, (4.2, 2.6)[k], 1.4 - .4 * k, SOOT, 1, k)
    return frames(32, 32, 6, draw)


def rocket_muzzle():
    def draw(p, k, t):
        for i in range(6):
            a, d = h(i, 1, 50) * math.tau, h(i, 2, 50)
            p.puff(8 + math.cos(a) * d * (1.5 + 4 * t), 8 + math.sin(a) * d * (1.5 + 3 * t), 2.6 + 1.4 * t, max(0, .9 - 2.2 * t), PALE, 2.4, i + k, max(0, t - .3) * .9)
    return frames(16, 16, 4, draw)


# ---- what machines give off, and what dies ---------------------------------------------------------
def puffs(col, n=4, seed=0):
    """Puffs one can see through, each another: how much there is at a place is in its alpha, and the mod wears the thinnest away first as one grows old
    (plume.fsh). Lumpy and never round, or they float about like cotton; nothing of it reaches the rim, as each lies turned another way."""
    def draw(p, k, t):
        s, mid = seed + 11 * k, p.w / 2
        x, y = p.x + 15 * (noise(p.x, p.y, 10, s + 3) - .5), p.y + 15 * (noise(p.x, p.y, 10, s + 5) - .5)
        r, rim = np.hypot(x - mid, y - mid) / mid, np.hypot(p.x - mid, p.y - mid) / mid
        lump = .55 * noise(x, y, 8, s) + .30 * noise(p.x, p.y, 4.2, s + 1) + .15 * noise(p.x, p.y, 2.1, s + 2)
        thick = np.clip(1 - r ** 1.25, 0, 1) * (.35 + 1.35 * lump) * np.clip((1 - rim) * 3.2, 0, 1)
        p.a[..., :3] = np.clip(np.array(col)[None, None] * (.80 + .36 * np.clip(.5 + 1.5 * (lump - .5), 0, 1))[..., None], 0, 255)
        p.a[..., 3] = np.round(np.clip(thick, 0, 1) * 255)
    return frames(32, 32, n, draw)


def billows(col, seed=0):
    """Puffs of what boils out of a chimney: heaps that press against each other, light on top and dark in the folds between them. Twice as fine as `puffs`,
    as they grow several times as wide; the mod wears them away in the same manner."""
    def draw(p, k, t):
        s, u, v = seed + 97 * k, p.x / 2, p.y / 2
        x, y = (w + 7 * (noise(u, v, 11, s + i) - .5) + 2.2 * (noise(u, v, 4, s + i + 3) - .5) for w, i in ((u, 3), (v, 5)))
        lump = sum(part * np.clip(abs(2 * noise(x, y, cell, s + i) - 1) * 1.9, 0, 1) ** .6 for part, cell, i in ((.46, 12, 1), (.33, 6.5, 12), (.21, 3.4, 23)))
        lump = (lump - lump.min()) / (lump.max() - lump.min())
        r, rim = np.hypot(x - 16, y - 16) / 16, np.hypot(u - 16, v - 16) / 16
        thick = np.clip(1.25 * (1 - r ** 1.6), 0, 1) * (.45 + .85 * lump) * np.clip((1 - rim) * 3.4, 0, 1)
        fold = np.hypot(*np.gradient(lump))
        p.a[..., :3] = np.clip(np.array(col)[None, None] * np.clip(.80 + .24 * lump - 1.1 * fold, 0, 1.06)[..., None], 0, 255)
        p.a[..., 3] = np.round(np.clip(thick, 0, 1) * 255)
    return frames(64, 64, 4, draw)


def sparks():
    """What a welding arc throws off: white at the arc, straw on the way, red when it has fallen. It starts afresh every turn."""
    def draw(p, k, t):
        for j, late in enumerate((0, 3)):
            q = (k + late) % 6
            thrown(p, 6, q, FIRE[2:], 61 + j, 8, 6, 2.0, .26, 1, math.pi * 1.2, tail=1, cool=.75, life=6)
        if k in (0, 1, 3):
            p.star(8, 6, (4.2, 3.0, 0, 3.6)[k], 4, ARC[1:], k, .2, .3)
        p.dot(7, 5, ARC, 4, 2, 2)
    return frames(16, 16, 6, draw)


def death():
    """A creature's end: its shell bursts, plates and ichor fly, and a dark stain stays for a moment."""
    def draw(p, k, t):
        base = 26
        if k > 1:                                   # the stain
            w = (0, 0, 7, 10, 11.5, 12, 11)[k]
            d = np.hypot((p.x - 16) / w, (p.y - base) / (w * .22)) / (.75 + .5 * noise(p.x, p.y, 4, 12))
            p.put(d < 1, ICHOR, 2.4 - 1.8 * d + 1.2 * (noise(p.x, p.y, 2.4, 3) - .5) - .15 * k)
        if k < 2:                                   # what is left of it
            p.puff(16, 21, 6.4 - 1.8 * k, 0, SHELL, 2.6, 4)
        for i in range(5):                          # the spray
            if k < 4:
                a, d = h(i, 1, 81) * math.tau, h(i, 2, 81)
                p.puff(16 + math.cos(a) * d * (3 + 2.4 * k), 18 + math.sin(a) * d * (2.5 + 1.6 * k), 4.6 - .5 * k, 0, ICHOR, 2.2, i + k, .22 * k)
        thrown(p, 18, k, ICHOR, 82, 16, 19, 3.0, .42, 1.1, math.pi * 1.5, cool=.2, life=6)
        for i in range(8):                          # plates of its shell, turning as they fly
            a, v, q = -math.pi / 2 + (h(i, 3, 81) - .5) * math.pi * 1.35, 1.5 + 1.9 * h(i, 4, 81), k + 1.3
            x, y = 16 + math.cos(a) * v * q, 19 + math.sin(a) * v * q * 1.2 + .40 * q * q
            y = min(y, base + 1.5 * h(i, 5, 81))
            spin = 0 if y >= base else q * (1.2 + h(i, 6, 81))
            c, s = math.cos(a + spin), math.sin(a + spin)
            u, v_ = (p.x - x) * c + (p.y - y) * s, -(p.x - x) * s + (p.y - y) * c
            size = 2.7 - 1.1 * h(i, 7, 81)
            p.put((np.abs(u) < size) & (np.abs(v_) < size * .55 - .12 * u) & (p.x > 1) & (p.x < 31) & (p.y > 1), SHELL, 2.6 - .8 * v_ - .3 * u)
    return frames(32, 32, 7, draw)


# ---- all of them -----------------------------------------------------------------------------------
FIRST, SHEET, DECIDED = 648, 47, "decided"
# Drawn after the numbers behind the row had gone to others: 674 to 686 are sounds (art/sound/README.md), which the register does not know.
LATER = {"flame-cloud": 687}
SAID = "Decided on their behalf, to be skimmed; every one can still be changed by its number."
# A shot: name: (what draws it, its picture, (half as wide as it is, as long as a piece of it, in blocks; 0: a fifth of its way), does it give light, words)
SHOTS = {
    "ray": (ray, (16, 64), (.21, 0), True, "Laser: white heat in the cold light of the turret's own slits, and dust that lights up in it"),
    "spit": (spit, (16, 32), (.25, 1.0), False, "Acid: a brown-yellow gob drawn out by its flight, as a bombardier beetle makes it"),
    "flame": (flame, (16, 32), (.30, 1.4), True, "Burning fuel, with soot at its edge"),
    "shell": (shell, (16, 32), (.30, 1.2), False, "Olive shell, copper driving band, brass fuse, its base still hot"),
    "bullet": (bullet, (16, 32), (.11, 3.0), True, "Tracer: only its burning base and the light behind it are seen"),
    "rocket": (rocket, (16, 48), (.25, 1.5), False, "Grey tube, dark head, four fins, a short hard flame"),
    "lightning": (lightning, (16, 64), (.40, 0), True, "An arc; its pieces join in the middle, whichever way each strays"),
}
# What faces the camera, 16 texels to a block: name: (what draws it, its frame, frames, ticks for each, does it give light, words)
FACING = {
    "ray-muzzle": (ray_muzzle, 16, 3, 2, True, "The slit it leaves by"),
    "ray-hit": (ray_hit, 32, 5, 4, True, "Horn boils: a white spot, melt thrown off, a thread of smoke"),
    "spit-muzzle": (spit_muzzle, 16, 3, 3, False, "Spray at the mouth"),
    "spit-hit": (spit_hit, 32, 6, 5, False, "A crown of drops, then a pool that eats and fumes"),
    "flame-muzzle": (flame_muzzle, 16, 4, 3, True, "The pilot catches it"),
    "flame-hit": (flame_hit, 32, 6, 5, True, "What it wets burns on. It goes round without a seam, so it serves for any fire"),
    "shell-muzzle": (shell_muzzle, 32, 6, 5, True, "A great gun: fire, then a bank of black smoke"),
    "shell-hit": (lambda: blast(64, 9, 5, clods=26), 64, 9, 6, True, "Large explosion: flash, fire that turns itself inside out, soot, earth thrown up"),
    "bullet-muzzle": (bullet_muzzle, 16, 3, 2, True, "Muzzle flash"),
    "bullet-hit": (bullet_hit, 16, 4, 3, False, "Sparks and a little dust"),
    "rocket-muzzle": (rocket_muzzle, 16, 4, 5, False, "Pale smoke of its propellant"),
    "rocket-hit": (lambda: blast(32, 8, 29), 32, 8, 5, True, "Small explosion"),
    "lightning-muzzle": (lightning_muzzle, 16, 3, 2, True, "Corona on the coil"),
    "lightning-hit": (lightning_hit, 32, 5, 3, True, "It looks for a way to the ground over what it struck"),
    "death": (death, 32, 7, 5, False, "A creature's end: plates of its shell, ichor, a stain"),
    "smoke": (lambda: billows((112, 105, 97), 11), 64, 4, 30, False, "Of what burns: dark at the mouth, thinner as it climbs"),
    "steam": (lambda: billows((252, 253, 254), 57), 64, 4, 24, False, "Engines, turbines, leaks: it boils up white, with dark folds"),
    "dust": (lambda: puffs((173, 155, 121), 4, 103), 32, 4, 20, False, "What a drill throws up"),
    "sparks": (sparks, 16, 6, 4, True, "Welding, grinding. It goes round without a seam"),
    "flame-cloud": (flame_cloud, 48, 8, 3, True, "What the jet of fuel becomes on its way: fire that rolls, swells and tears open"),
}
SOFT = ("smoke", "steam", "dust")                   # half there: four puffs, of which a source has many at once, and no moments. All else has hard edges
THINGS = {n: (d[0], d[1], 1) for n, d in SHOTS.items()} | {n: (d[0], (d[1], d[1]), d[2]) for n, d in FACING.items()}


# What a machine gives off while it works, or a vehicle while it drives: (which, where it leaves in pixels of its model, 32 to a tile, from
# the north-west corner of its footprint; how wide a puff is at first and at last and how high it climbs, in blocks; how many there are at once, MOST
# at the most, as the mod makes so many of a record; and how many ticks one is there, if not as long as FACING says). What ends wider than GREAT is seen from
# afar, and of many together some give all they have and the rest nothing (plume.vsh). It tells something: dark smoke where fuel burns, steam where there is steam or cold vapour, dust
# where rock is broken, sparks where hot metal is worked. So an electric furnace does not smoke.
GIVES = {
    "stone-furnace": [("smoke", (32, 77, 32), (.7, 2.0), 4.0, 14)],
    "steel-furnace": [("smoke", (32, 89, 32), (.7, 2.1), 4.4, 14)],
    "boiler": [("smoke", (83, 107, 32), (1.6, 7), 16, 32, 240)],
    "heating-tower": [("smoke", (48, 180, 48), (1.7, 7.2), 16, 32, 240)],
    "oil-refinery": [("smoke", (120, 176, 116), (.9, 2.9), 6.0, 16)],
    "burner-mining-drill": [("smoke", (14, 77, 47), (.45, 1.4), 3.0, 12), ("dust", (26, 7, 29), (.7, 1.8), 1.4, 10)],
    "electric-mining-drill": [("dust", (48, 7, 42), (.9, 2.4), 1.8, 14)],
    "big-mining-drill": [("dust", (80, 18, 82), (1.6, 4.0), 2.6, 16)],
    "steam-turbine": [("steam", (48, 78, 88), (2.1, 12), 27, 32, 320)],
    "steam-engine": [("steam", (44, 106, 56), (2, 11), 26, 32, 320)],                             # the head of its tall cylinder
    "heat-exchanger": [("steam", (72, 93, 33), (.35, 1.2), 3.0, 12)],                               # one of its two safety valves
    "chemical-plant": [("steam", (24, 118, 26), (.4, 1.3), 2.8, 12)],                               # the top of the column
    "cryogenic-plant": [("steam", (26, 115, 48), (.6, 1.6), .9, 9)],                                # cold vapour off a tank: it hardly climbs
    "rocket-silo": [("steam", (28, 68, 110), (.7, 2.2), 2.4, 12), ("steam", (260, 68, 178), (.7, 2.2), 2.4, 12)],   # oxygen that boils off
    "electric-furnace": [("sparks", (48, 86, 48), (1.5, 1.5), 0, 1)],
    "foundry": [("sparks", (80, 56, 138), (1.7, 1.7), 0, 1)],                                       # where the stream meets the mould
    "recycler": [("sparks", (32, 44, 74), (1.2, 1.2), 0, 1), ("dust", (32, 16, 12), (.6, 1.7), .9, 10)],
    "assembling-machine-1": [("sparks", (43, 51, 60), (1, 1), 0, 1)],
    "assembling-machine-2": [("sparks", (45, 46, 74), (1, 1), 0, 1)],
    "assembling-machine-3": [("sparks", (48, 57, 69), (1, 1), 0, 1)],
    "locomotive": [("smoke", (32, 68, 133), (.6, 2.4), 3.4, 16)],
    "car": [("smoke", (31, 9, 48), (.25, .9), .9, 8)],
    "tank": [("smoke", (10, 41, 87), (.4, 1.5), 1.8, 10), ("smoke", (54, 41, 87), (.4, 1.5), 1.8, 10)],
}


# So many of a kind within 16 blocks each show all they have, whatever the distance. Where there are more, each has fewer and thinner puffs from afar, or a hall of a thousand
# turbines is gone in its own cloud.
ALONE = {"steam": 2, "smoke": 4, "dust": 4, "sparks": 4}
MOST = 32                                           # puffs to a source
GREAT = 5
CLOCK = 9600                                        # the mod's clock starts afresh after so many ticks: a life must go into it


def life(effect, own=None):
    return own or FACING[effect][2] * FACING[effect][3]


def gives_off():
    """The same for the mod: art/build.py puts it into tpmodels/index.json. `life` is in ticks."""
    return {k: [{"effect": e, "at": list(at), "size": list(size), "rise": rise, "faces": n, "life": life(e, *own), "alone": ALONE[e]} for e, at, size, rise, n, *own in v] for k, v in GIVES.items()}


def order():
    """As they are numbered: each shot with its muzzle and its hit, then the rest."""
    first = [n + k for n in SHOTS for k in ("", "-muzzle", "-hit")]
    return first + [n for n in FACING if n not in first]


def numbers():
    """The number of each: one after the other from FIRST on, but for those in LATER."""
    row = [n for n in order() if n not in LATER]
    return {n: i for i, n in enumerate(row, FIRST)} | LATER


def told():
    """The numbers in words."""
    row = [i for n, i in numbers().items() if n not in LATER]
    return "%d to %d%s" % (row[0], row[-1], "".join(" and %d" % i for i in LATER.values()))


def picture(name):
    fn, (w, high), n = THINGS[name]
    a = fn()
    if a.shape != (high * n, w, 4) or name not in SOFT and not set(np.unique(a[..., 3])) <= {0, 255} or w % 16 or high % 16:
        sys.exit("%s is %s, or half there" % (name, a.shape))
    return a


def digest(a):
    """Of the shape and the colours in steps of eight, so that another machine's rounding does not count."""
    return hashlib.sha256((a // 8).tobytes()).hexdigest()[:16]


def digest_of(file):
    return digest(np.asarray(Image.open(file).convert("RGBA")))


# ---- in the world ----------------------------------------------------------------------------------
WORN, SOFTLY = .30, .42                             # as in plume.vsh and plume.fsh: how thick a puff must be to outlast its life, and how soft its rim is


class Shown:
    """Puts them into a Scene as the mod does: faces turned to somebody whose eyes are at `pos`, tiles across and blocks up."""

    def __init__(self, s, pos, yaw, pitch):
        self.s, self.eye, y, p = s, self.at(*pos), math.radians(yaw), math.radians(pitch)
        self.right, self.up = (math.cos(y), 0, math.sin(y)), (-math.sin(y) * math.sin(p), math.cos(p), math.cos(y) * math.sin(p))

    @staticmethod
    def at(x, y, z):
        return np.array((x * 16, y * 8, z * 16), float)

    def _ref(self, name):
        ref = "effect/" + name
        if ref not in self.s.lib.tex:
            self.s.lib.tex[ref] = Image.fromarray(picture(name)), None
        return ref

    def face(self, name, pos, k, size=1.0):
        """One that faces the camera, at its moment `k`, in the middle of `pos`."""
        w, r, u = FACING[name][1], np.array(self.right) * .5 * size, np.array(self.up) * .5 * size
        k = int(k) % FACING[name][2]
        p = self.at(*pos) - r * w / 2 + u * w / 2
        self.s.floor.append((tuple(p), tuple(r), tuple(-u), w, w, self._ref(name), (0, k * w, w, (k + 1) * w), FACING[name][4], None))

    def puff(self, name, pos, wide, age, which, turn, bright, thick):
        """One of `puffs`, `wide` blocks, as plume.vsh and plume.fsh have it: what is thin is gone first, and it lies turned."""
        step = min(int(age * 12), 11)
        ref, px = "effect/%s/%d/%d/%d" % (name, which, step, int(thick * 12)), FACING[name][1]
        lib = self.s.lib
        if ref not in lib.tex:
            a, w = picture(name)[which * px:which * px + px].astype(float), WORN * (step + .5) / 12
            t = np.clip((a[..., 3] / 255 - w) / SOFTLY, 0, 1)
            there = np.round(np.minimum(t * t * (3 - 2 * t) * (int(thick * 12) + .5) / 12, .97) * 255).astype(np.uint8)
            a[..., :3] *= bright + (1 - bright) * (step + .5) / 12
            a[..., 3] = np.where(there > 0, 255, 0)
            lib.tex[ref], lib.panes[ref], lib.glass = (Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), None), Image.fromarray(there), lib.glass or {None: 0}
        c, n = math.cos(turn), math.sin(turn)
        r, u = (np.array(self.right) * c + np.array(self.up) * n) * wide * 8 / px, (np.array(self.up) * c - np.array(self.right) * n) * wide * 8 / px
        p = self.at(*pos) - r * px / 2 + u * px / 2
        self.s.floor.append((tuple(p), tuple(r), tuple(-u), px, px, ref, (0, 0, px, px), True, None))

    def piece(self, name, a, b, wide=1.0):
        """A piece of a shot from a to b, points of `at`."""
        (w, high), half = SHOTS[name][1], SHOTS[name][2][0] * 8 * wide
        side = np.cross((a + b) / 2 - self.eye, b - a)
        side *= half / np.linalg.norm(side)
        self.s.floor.append((tuple(b - side), tuple(side * 2 / w), tuple((a - b) / high), w, high, self._ref(name), (0, 0, w, high), SHOTS[name][3], None))

    def shot(self, name, a, b, t=1.0, seed=0, arc=0.0, pieces=1, apart=.1):
        """On its way from a to b; at `t` of it, if it flies."""
        a, b, long = self.at(*a), self.at(*b), SHOTS[name][2][1] * 8
        way = np.linalg.norm(b - a)
        on = lambda q: a + (b - a) * q + np.array((0, 4 * arc * way * q * (1 - q), 0))       # noqa: E731
        if not long:                                # there at once, in five
            stray = [np.array([h(i, j, seed) * 2 - 1 for j in range(3)]) * (3.6 if name == "lightning" and 0 < i < 5 else 0) for i in range(6)]
            for i in range(5):
                self.piece(name, on(i / 5) + stray[i], on((i + 1) / 5) + stray[i + 1], t)
            return
        for i in range(pieces):
            q = t - i * apart
            if q > 0:
                self.piece(name, on(max(0, q - long / way)), on(min(1, q)), 1 - .13 * i)


def attack(lib, w, high):
    """Their wall under attack, with everything that flies."""
    from pictures import heath, h01
    from scene import Scene
    import build
    pos, yaw, pitch = (3.0, 11.0, 4.5), -9, -24
    s = Scene(lib).ground(heath, -64, -72, 64, 24)
    f = Shown(s, pos, yaw, pitch)
    for x in range(-30, 30):
        for z in (-1, -2):
            s.put("stone-wall", x + .5, z + .5, 10, 0)
    tall = lambda k: build.bake(k)[0]["height"] / 16      # noqa: E731
    guns = [("laser-turret", -8), ("gun-turret", -4), ("laser-turret", 0), ("flamethrower-turret", 4), ("rocket-turret", 8), ("laser-turret", 12), ("tesla-turret", -13), ("gun-turret", 16), ("laser-turret", -18)]
    for k, x in guns:
        s.put(k, x, 1.2 if k != "tesla-turret" else 2, 0, 0)
    foes, i = [], 0
    while len(foes) < 74 and i < 4000:
        i += 1
        u, v, q = (h01(i, k, 31) for k in range(3))
        z, key = -6.5 - 34 * v ** 1.2, "medium-biter" if q < .45 else "big-biter" if q < .72 else "big-spitter"
        x = (u - .5) * (30 + 1.1 * -z)
        r = 1.0 if key[0] == "m" else 1.5
        if any(math.hypot(x - a, z - b) < r + c for a, b, c, _ in foes):
            continue
        foes.append((x, z, r, key))
        s.put(key, x, z, 0, 8 + round((h01(i, 9, 3) - .5) * 3 - x / 26), 1, {"travel": 9 * h01(i, 4, 8), "attack": .5 if z > -8 else 0})
    foes.sort(key=lambda c: -c[1])
    left, biters = list(foes), [c for c in foes if "biter" in c[3]]

    def near(x, most=4, reach=9):
        got = sorted((c for c in left if abs(c[0] - x) < reach), key=lambda c: math.hypot(c[0] - x, c[1]))[:most]
        for c in got:
            left.remove(c)
        return got
    for j, (k, x) in enumerate(guns):
        name = {"laser": "ray", "gun": "bullet", "flamethrower": "flame", "rocket": "rocket", "tesla": "lightning"}[k.split("-")[0]]
        a = (x, tall(k) * (.93 if name == "lightning" else .72), .6)
        for n, (fx, fz, r, _) in enumerate(near(x, {"ray": 1, "bullet": 1, "flame": 1, "rocket": 2, "lightning": 3}[name])):
            b = (fx, 1.3, fz + r * .9)
            if name in ("ray", "lightning"):
                f.shot(name, a, b, 1.0, j * 7 + n)
                f.face(name + "-hit", b, 1 + (j + n) % 3)
            elif name == "bullet":
                f.shot(name, a, b, .7)
                f.face("bullet-hit", b, 1)
            elif name == "flame":
                f.shot(name, a, b, .95, 0, .06, 5, .2)
                f.face("flame-hit", (fx, 1.0, fz + r), 2)
                f.face("flame-hit", (fx + 1.2, .9, fz + r * .6), 4)
            else:
                f.shot(name, a, b, (.45, .8)[n], 0, .04)
            if not n:
                f.face(name + "-muzzle", (a[0] + (fx - a[0]) * .1, a[1], -.5), j % 2)
    spitters = [c for c in foes if "spitter" in c[3]][:7]
    for j, (x, z, r, _) in enumerate(spitters):
        b = (x * .8, 1.6, -1.2)
        f.shot("spit", (x, 1.7, z + r), b, .3 + .11 * j, 0, .14, 5, .055)
        if j % 3 == 0:
            f.face("spit-hit", (b[0] - 2, 1.5, -.4), 1 + j // 3)
    for j, (x, z, k) in enumerate(((-9, -17, 3), (13, -20, 5), (1.5, -22, 1), (-20, -26, 6))):
        f.face("shell-hit", (x, 2.0, z), k)
    f.shot("shell", (3, 13, -4), (4, 1, -16), .5)
    f.face("rocket-hit", (9.5, 1.4, -10.5), 3)
    for j, c in enumerate(biters[6:22:5]):
        f.face("death", (c[0] + 1.5, .7, c[1] + 1.2), 1 + j)
    im = s.eye(w, high, pos, yaw, pitch, 62)
    return im, s.canvas.night((150, 186, 232)).convert("RGB")


YARDS = ((("stone-furnace", -11.2, -3), ("electric-mining-drill", -8.1, -3), ("steel-furnace", -4.6, -3), ("assembling-machine-1", -1.4, -3.2), ("assembling-machine-2", 2.1, -3.2),
          ("assembling-machine-3", 5.6, -3.2), ("steam-turbine", 10, -3.6), ("boiler", 10, -10), ("boiler", 14, -10), ("burner-mining-drill", -12.6, -5), ("stone-furnace", -9, -10),
          ("electric-mining-drill", -5.5, -10), ("big-mining-drill", 0.4, -13), ("heating-tower", 5.6, -12), ("oil-refinery", -16, -14), ("locomotive", 14.6, -4.5)),
         (("steam-engine", -9.6, -3), ("heat-exchanger", -5.4, -3), ("chemical-plant", -1.8, -3), ("electric-furnace", 2, -3), ("foundry", 6.6, -3), ("recycler", 10.6, -3),
          ("cryogenic-plant", -12, -13), ("steam-engine", -14, -5), ("rocket-silo", 2, -15)))


def yard(lib, w, high, row=0):
    """Machines at work: what they give off."""
    from items import ITEMS
    from pictures import heath
    from scene import Scene
    pos, yaw, pitch = (0.2, 8.0, 7.6) if row == 0 else (-1.5, 10.5, 8.5), 0, -3 if row == 0 else -9
    s = Scene(lib).ground(heath, -48, -56, 48, 24)
    f = Shown(s, pos, yaw, pitch)

    def works(key, x, z, seed):
        """It, and what it gives off: puffs each at an age of its own, on their way up, as plume.vsh has them."""
        s.put(key, x, z, 0, 0, None, {"working": 1})
        wide, deep = ITEMS[key]["footprint"]
        for m, (name, at, size, up, n, *_) in enumerate(GIVES[key]):
            start = x - wide / 2 + at[0] / 32, at[1] / 16, z - deep / 2 + at[2] / 32
            if name == "sparks":
                f.face(name, start, int(h(seed, m, 7) * FACING[name][2]), size[0])
                continue
            for i in range(n):
                t = ((i + .5) / n + .05 * h(i, seed, 5)) % 1
                a, b, c, e = (h(i, seed, k) for k in (6, 7, 8, 9))
                over, high = (.3 * up * t ** 1.6 + (a - .5) * (.15 + .9 * t) * size[1] / 2) / 2, up * (1 - (1 - t) ** 1.35) * (.9 + .2 * b)
                aside = (c - .5) * (.15 + .9 * t) * size[1] / 4
                if name == "dust":                  # it does not climb, it rolls away on all sides
                    way = math.tau * (i * .618 + b)
                    over, aside, high = math.cos(way) * size[1] / 4 * (.3 + 1.4 * t ** .7), math.sin(way) * size[1] / 4 * (.3 + 1.4 * t ** .7), up * (1 - (1 - t) ** 1.7) * (.3 + .7 * c)
                f.puff(name, (start[0] + over, start[1] + high, start[2] + aside), (size[0] + (size[1] - size[0]) * t ** .7) * (.8 + .4 * e), t, int(e * 4), math.tau * b,
                       {"smoke": .42, "steam": .94, "dust": .85}[name], {"smoke": .92, "steam": .95, "dust": .85}[name] * min(1, t / .06) * (1 - t) ** .9)
    for i, (key, x, z) in enumerate(YARDS[row]):
        works(key, x, z, 3 * i + 1)
    return s.eye(w, high, pos, yaw, pitch, 62)


def sheet(k=6):
    """Every effect with its frames, half before the sky and half before grass; then a fight by day and by night, and a yard."""
    import sheets
    from scene import Lib, ground_texture
    from sheets import BG, INK, LINE, SOFT, text, wrap
    wide = 3240
    im = Image.new("RGB", (wide, 12000), BG)
    d = ImageDraw.Draw(im)
    text(im, (60, 60), "Effects (items %s): what flies, burns, smokes and sparks" % told(), 64)
    y = 150
    for s in wrap("Drawn by rule from what they really are: a laser as cold light with dust in it, a beetle's acid, a tracer, high explosive. Small pictures with hard edges, so that "
                  "hundreds of them can be drawn in one go and none has to be sorted; only smoke, steam and dust are soft, at most thirty-two puffs to a chimney. Below them a fight by day, the same by night, and machines at work, each drawn with these pictures "
                  "as the game draws them.", 32, wide - 120):
        text(im, (60, y), s, 32, SOFT)
        y += 44
    y += 24
    grass = ground_texture("grass_block_top").resize((16 * k, 16 * k), Image.NEAREST)

    def cell(name, x, y, q):
        """Its frames side by side, `q` pixels to a texel; tells where they end."""
        (w, high), n, a = THINGS[name][1], THINGS[name][2], Image.fromarray(picture(name))
        for i in range(n):
            back = Image.new("RGB", (w * q, high * q), (150, 186, 232))
            g = grass.resize((16 * q, 16 * q), Image.NEAREST)
            for gx in range(0, w, 16):
                for gy in range(high // 2 // 16 * 16 if high > 16 else 8, high, 16):
                    back.paste(g, (gx * q, gy * q))
            c = a.crop((0, i * high, w, (i + 1) * high)).resize((w * q, high * q), Image.NEAREST)
            back.paste(c, (0, 0), c)
            im.paste(back, (x, y))
            x += w * q + 6
        return x

    def says(name, x, y, room):
        text(im, (x, y), "%d" % numbers()[name], 40)
        text(im, (x + 92, y + 5), name.replace("-", " ").capitalize(), 32, INK)
        words = (SHOTS if name in SHOTS else FACING)[name][-1]
        for i, s in enumerate(wrap(words, 26, room)):
            text(im, (x, y + 52 + i * 34), s, 26, SOFT)

    def row(cells, q, high):
        nonlocal y
        d.line((60, y, wide - 60, y), LINE, 3)
        for x, name in cells:
            room = max(420, THINGS[name][1][0] * q * THINGS[name][2])
            says(name, x, y + 14, room)
            cell(name, x, y + 186, q)
        y += 186 + high * q + 34
    for n in SHOTS:
        big = FACING[n + "-hit"][1]
        if n == "shell":
            row(((60, n), (560, n + "-muzzle")), k, 32)
            row(((60, n + "-hit"),), 5, 64)
        else:
            row(((60, n), (560, n + "-muzzle"), (1160, n + "-hit")), k, max(big, SHOTS[n][1][1]))
    row(((60, "death"), (1560, "sparks")), k, 32)
    row(((60, "smoke"), (1100, "steam"), (2140, "dust")), 3, 64)
    row(((60, "flame-cloud"),), k, 48)
    d.line((60, y, wide - 60, y), LINE, 3)
    lib = Lib()
    day, night = attack(lib, wide - 120, 1500)
    for title, pic in (("The wall under attack, by day", day), ("The same by night: what gives light keeps it", night), ("Machines at work: smoke, steam, dust and sparks", yard(lib, wide - 120, 1240)), ("The same", yard(lib, wide - 120, 1240, 1))):
        text(im, (60, y + 24), title, 42)
        im.paste(pic, (60, y + 90))
        y += 90 + pic.height + 30
    im = im.crop((0, 0, wide, y + 30))
    sheets.DEST.mkdir(parents=True, exist_ok=True)
    f = sheets.DEST / ("Sheet %d - items %s, effects.jpg" % (SHEET, told()))
    im.save(f, quality=90)
    return f


# ---- the register ----------------------------------------------------------------------------------
def record():
    """Their numbers in the register. Decided is not approved: only the owner approves, by number."""
    reg = json.loads(REGISTER.read_text())
    for k in ("items", "shown"):
        if any(i.get("status") == "approved" for i in reg[k] if i["key"].startswith("effect/")):
            sys.exit("one of these is approved already")
        reg[k] = [i for i in reg[k] if not i["key"].startswith("effect/")]
    for name, n in numbers().items():
        reg["items"].append({"key": "effect/" + name, "family": "Effects", "status": DECIDED, "design": DECIDED, "n": n, "sheet": "sheet-%d" % SHEET, "said": SAID})
        reg["shown"].append({"n": n, "sheet": SHEET, "slug": DECIDED, "key": "effect/" + name})
    reg["next_number"] = max(reg["next_number"], *(n + 1 for n in numbers().values()))
    REGISTER.write_text(json.dumps(reg, indent=1, ensure_ascii=False) + "\n")
    print("%d effects recorded, next number %d" % (len(order()), reg["next_number"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    for k in ("check", "accept", "sheet", "record"):
        ap.add_argument("--" + k, action="store_true")
    ap.add_argument("--replace", nargs="+", metavar="NAME", default=[], help="like --accept, for effects that the owner approved and said may change")
    a = ap.parse_args()
    if a.record:
        return record()
    if a.sheet:
        import shutil
        import sheets
        f = sheet()
        print(f)
        if sheets.DOWNLOADS.is_dir():
            shutil.copy2(f, sheets.DOWNLOADS)
        return
    got = {n: picture(n) for n in a.replace or a.names or order()}
    OUT.mkdir(parents=True, exist_ok=True)
    for n, im in got.items():
        Image.fromarray(im).save(OUT / (n + ".png"), optimize=True)
    print("%d effects, %d texels -> %s" % (len(got), sum(im.shape[0] * im.shape[1] for im in got.values()), OUT.relative_to(ROOT)))
    now, old = {n: digest(im) for n, im in got.items()}, json.loads(PROVEN.read_text()) if PROVEN.exists() else {}
    if a.accept or a.replace:
        kept = proof.kept(now, old, proof.approved("effect/"), a.replace)
        if kept:
            sys.exit(proof.refuse(kept, "art/field/effects.py"))
        PROVEN.write_text(json.dumps({**(old if a.names or a.replace else {}), **now}, indent=1) + "\n")
    if a.check:
        from items import ITEMS
        for k, v in GIVES.items():
            wide, deep = (32 * n for n in ITEMS[k]["footprint"])
            if any(e not in FACING or not (0 <= at[0] <= wide and 0 <= at[2] <= deep) for e, at, *_ in v):
                sys.exit("%s gives off what it cannot" % k)
            if any(n > MOST or CLOCK % (5 * life(e, *own)) for e, _, _, _, n, *own in v):
                sys.exit("%s gives off more than %d puffs, or their life does not go into the clock" % (k, MOST))
        said = {i["key"][7:]: i["n"] for i in json.loads(REGISTER.read_text())["items"] if i["key"].startswith("effect/")}
        if said != numbers():
            sys.exit("the register has other effects, or other numbers: --record")
        bad = [n for n in now if now[n] != old.get(n)] + [n for n in old if n not in THINGS]
        print("%d of %d as decided%s" % (len(now) - len(bad), len(now), "".join("\n  not: " + n for n in bad)))
        if bad:
            sys.exit(1)


if __name__ == "__main__":
    main()
