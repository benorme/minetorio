"""Combat and weather sprites. Frames are stacked downward, as Minecraft does.
Flat sprites point east (+u); the mod turns them along the flight path."""
import math
from .paint import Face, _hash


def _sheet(w, h, n, draw):
    f = Face(w, h * n)
    for k in range(n):
        g = Face(w, h)
        draw(g, k)
        f.px[k * h:(k + 1) * h] = g.px
    return f


def _burst(m, core, frames=4, spikes=7, seed=0):
    """An uneven star that opens, hollows out and breaks up."""
    def draw(f, k):
        c, p = f.w / 2, (k + 1) / frames
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                q, a = math.hypot(dx, dy), int((math.atan2(dy, dx) / math.tau + .5) * spikes * 2) % (spikes * 2)
                reach = c * (.35 + .6 * p) * (1 if a % 2 else .62) * (.8 + _hash(a, seed, 1) % 5 * .05)
                if q > reach or q < c * (p - .45) or (p > .7 and _hash(x // 2, y // 2, k, seed) % 3 == 0):
                    continue
                t = 3 - int(q / reach * 2.2) - (p > .6)
                f.set(x, y, (core if q < reach * .45 and p < .6 else m, max(0, min(3, t))))
    return draw


def _slug(f, k):
    f.rect(1, 3, 5, 2, ("worn", 2)), f.rect(5, 3, 2, 2, ("glow", 2)), f.set(7, 3, ("glow", 3))


def _shell(f, k):
    f.rect(1, 2, 4, 4, ("gun", 2)), f.rect(1, 2, 4, 1, ("gun", 3)), f.rect(5, 2, 2, 4, ("iron", 2)), f.rect(7, 3, 1, 2, ("iron", 1))
    f.rect(2, 2, 1, 4, ("ochre", 2))


def _rocket(f, k):
    f.rect(4, 3, 8, 3, ("iron", 2)), f.rect(4, 5, 8, 1, ("iron", 1)), f.rect(12, 3, 2, 3, ("olive", 2)), f.set(14, 4, ("olive", 3))
    f.rect(4, 1, 2, 7, ("gun", 2)), f.rect(1 - k % 2 + 1, 3, 2 + k % 2, 3, ("glow", 1)), f.rect(3, 4, 1, 1, ("glow", 3))


def _acid(f, k):
    for y in range(8):
        for x in range(8):
            q = math.hypot((x - 4 + .5) * (.8 if k else 1), (y - 4 + .5) * (1 if k else .8))
            if q < 3:
                f.set(x, y, ("acid", 3 if q < 1 else 2 if x + y < 7 else 1))
    f.set(0, 4 - k, ("acid", 1))


def _tracer(f, k):
    for x in range(16):
        if x > 9 or _hash(x, 3) % 10 < x:
            f.set(x, 1, ("glow", 3 if x > 12 else 2 if x > 7 else 1))
        if 10 < x < 15:
            f.set(x, 0, ("glow", 1)), f.set(x, 2, ("glow", 0))


def _laser(f, k):
    for x in range(16):
        f.set(x, 2, ("glow", 3)), f.set(x, 1, ("glow", 1)), f.set(x, 3, ("glow", 1))
        if (x + k * 4) % 8 < 3:
            f.set(x, 0, ("glow", 0)), f.set(x, 4, ("glow", 0))


def _arc(f, k):
    """Enters and leaves at mid height, so segments join end to end."""
    y = 8
    for x in range(16):
        left = 15 - x
        y = max(2, min(13, y + _hash(x // 2, k, 5) % 5 - 2))
        if abs(y - 8) > left:
            y = 8 + (left if y > 8 else -left)
        f.set(x, y, ("frost", 3)), f.set(x, y + 1, ("cell", 3))
        if _hash(x, k, 6) % 5 == 0:
            f.set(x, y - 2, ("cell", 3))


def _flame(f, k):
    for y in range(16):
        w = 1 + (y * 5) // 15 + _hash(y // 2, k, 7) % 2
        cx = 8 + _hash(y // 3, k, 8) % 3 - 1
        for x in range(cx - w, cx + w):
            if y > 2 + _hash(x, k, 9) % 5:
                f.set(x, y, ("glow", 3 if abs(x - cx) < w - 3 and y > 8 else 2 if abs(x - cx) < w - 1 and y > 5 else 1 if y > 4 else 0))


def _muzzle(f, k):
    for x in range(12 - 3 * k):
        h = max(1, (4 - abs(x - 4)) - k)
        for y in range(8 - h, 8 + h):
            f.set(x, y, ("glow", 3 if abs(y - 7.5) < h / 2 else 1 + (x < 6)))


def _smoke(f, k):
    for y in range(16):
        for x in range(16):
            q = math.hypot(x - 7.5, y - 7.5) + _hash(x // 2, y // 2, k, 10) % 4
            if q < 5 + k * 1.4 and _hash(x // 2, y // 2, k, 11) % 6 >= k:
                f.set(x, y, ("coal", 3 if x + y < 13 else 2))


def _bar(f, k):
    """0 is the empty frame; 1 to 3 are full, worn and critical fills."""
    if k == 0:
        f.rect(0, 0, 32, 4, ("oil", 0)), f.rect(1, 1, 30, 2, ("gun", 1))
        return
    m, t = (("olive", 3), ("ochre", 2), ("t4", 2))[k - 1]
    f.rect(1, 1, 30, 1, (m, t)), f.rect(1, 2, 30, 1, (m, t - 1))


# name: (width, frame height, frames, ticks per frame, painter)
SPRITES = {
    "slug": (8, 8, 1, 0, _slug), "shell": (8, 8, 1, 0, _shell), "rocket": (16, 8, 2, 2, _rocket), "acid": (8, 8, 2, 3, _acid),
    "tracer": (16, 3, 1, 0, _tracer), "beam_laser": (16, 5, 2, 2, _laser), "beam_arc": (16, 16, 4, 1, _arc),
    "flame": (16, 16, 4, 2, _flame), "muzzle": (16, 16, 2, 1, _muzzle),
    "impact_flash": (16, 16, 4, 1, _burst("glow", "glow", 4, 7, 1)), "impact_dust": (16, 16, 4, 2, _burst("dust", "worn", 4, 6, 2)),
    "impact_acid": (16, 16, 4, 2, _burst("acid", "acid", 4, 6, 3)), "blast": (32, 32, 5, 2, _burst("glow", "glow", 5, 9, 4)), "smoke": (16, 16, 4, 3, _smoke),
    "health_bar": (32, 4, 4, 0, _bar),
}
HAZE = {1: 38, 2: 74, 3: 116}        # strength: alpha of 255


def sprites():
    return {n: _sheet(w, h, k, fn) for n, (w, h, k, _, fn) in SPRITES.items()}


def haze(strength):
    """(face, alpha rows). One flat brown; only the alpha drifts, in soft
    wrapping clumps, so tiles join without a pattern."""
    f = Face(16, 16, ("ochre", 0))
    a = [[HAZE[strength] + (_hash(x // 4, y // 4, 40) % 3 - 1) * 2 * strength for x in range(16)] for y in range(16)]
    return f, a


def manifest():
    d = {n: {"texture": "throughput:effect/" + n, "frame": [w, h], "frames": k, "ticks": t} for n, (w, h, k, t, _) in SPRITES.items()}
    for s, a in HAZE.items():
        d["haze_%d" % s] = {"texture": "throughput:effect/haze_%d" % s, "frame": [16, 16], "frames": 1, "ticks": 0, "blend": True}
    return d
