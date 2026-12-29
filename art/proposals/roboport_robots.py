"""How robots move round the proposed roboports, for a film: python3 art/proposals/roboport_robots.py OUT_FOLDER [frames] [first] [design...]

Made only of what the game's core knows of a robot: where it is over the ground, where its way ends, and its state (flying, on its
way to charge, waiting, going to its place, charging, going in). Everything up and down is drawing. Heights in pixels of the model."""
import math
import sys
import os
from multiprocessing import Pool
from pathlib import Path
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import roboports as P                               # noqa: E402

HIGH = 160                                          # they fly ten blocks up
TICKS = 5                                           # from one picture of the film to the next: twelve a second
SPEED = .08                                         # tiles a tick
ROUND = 300                                         # after so many ticks all is as at first: sixty pictures, and the film can begin again
PLACES = [((x - 64) / 32, (z - 64) / 32) for x, z in P.SPIKES]


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def bob(t, k):
    return 2.2 * math.sin(t / 19 + 2.1 * k)


def charging(t, k, tip):
    """One that comes from the ring where they wait, sinks over its spike, charges for 2.4 s and leaves: a round of 300 ticks."""
    x, z = PLACES[k]
    t = (t + 75 * k) % ROUND
    a = math.atan2(z, x)
    far = 5.0
    over = tip + 7
    if t < 45:                                      # from the ring, and down in a curve
        q = 1 - ease(t / 45)
        r = math.hypot(x, z)
        return math.cos(a) * (r + (far - r) * q), math.sin(a) * (r + (far - r) * q), over + (HIGH - over) * ease(q * 1.15), a + math.pi, None
    if t < 60:
        return x, z, over + 5 * (1 - ease((t - 45) / 15)), a + math.pi, None
    if t < 204:                                     # it charges; it dips a little each time an arc jumps
        return x, z, over + .8 * math.sin(t / 7), a + math.pi, k
    q = (t - 204) / 96                              # up, round, and off over the port's edge
    return x + math.cos(a) * 9 * ease(q) * q, z + math.sin(a) * 9 * ease(q) * q, over + (HIGH - over) * ease(q * 2.2), a + math.pi * (1 - ease(q * 3)), None


def enters(t, start, mouth, way):
    """It comes down in a bend over the last tiles, stands over the opening for a moment, and sinks out of sight."""
    t = (t - start) % ROUND
    if t > 170:
        return None
    d = max(0.0, 8 - SPEED * t)
    down = ease(1 - d / 3.2)
    y = HIGH + (mouth + 20 - HIGH) * down
    if d == 0:
        s = (t - 100) / 60
        y = mouth + 20 - 62 * ease(max(0, s)) if s < 1 else None
    return y and (math.sin(way) * d, math.cos(way) * d, y, way + math.pi, None)


def leaves(t, start, mouth, way):
    """It rises out of the opening faster than others sink, turns to where it must go, and is off."""
    t = (t - start) % ROUND
    if t > 150:
        return None
    up = ease(t / 34)
    y = mouth - 40 + (mouth + 26 - mouth + 40) * up
    q = max(0.0, (t - 34) / 60)
    d = SPEED * max(0.0, t - 40) * ease((t - 40) / 25)
    return math.sin(way) * d, math.cos(way) * d, y + (HIGH - mouth - 26) * ease(q), way * ease((t - 14) / 26), None


def robots(t, key):
    """(x, z, height, heading, spike it charges over) of each and its kind."""
    tip, mouth = P.CHARGE[key], P.MOUTH[key]
    out = [("construction-robot" if k == 2 else "logistic-robot", charging(t, k, tip)) for k in range(4)]
    for i, a in enumerate((25, 48, 71)):            # they wait on a ring ten blocks out, spread and one above another
        w = math.radians(a)
        out.append(("logistic-robot", (5.2 * math.sin(w), 5.2 * math.cos(w), HIGH - 14 * i + bob(t, i), w + math.pi, None)))
    # One at a time through the opening: a robot sinks in from 88 to 150 ticks after it set out, one coming out needs 45.
    for start, way in ((-80, 3.6), (40, -.9), (155, 2.6)):
        out.append(("logistic-robot", enters(t, start, mouth, way)))
    for start, way in ((75, 1.9), (195, -2.3)):
        out.append(("construction-robot" if way > 1 else "logistic-robot", leaves(t, start, mouth, way)))
    return [(k, r) for k, r in out if r]


def scene(L, key, t, pos, yaw, pitch):
    import numpy as np
    from scene import Scene
    from pictures import heath
    from effects import Shown, h
    s = Scene(L).ground(heath, -24, -24, 24, 24)
    s.put(key, 0, 0)
    s.person(-2.9, 2.2)
    f = Shown(s, pos, yaw, pitch)
    for kind, (x, z, y, head, spike) in robots(t, key):
        s.put(kind, x, z, 0, round(head / math.tau * 16) % 16, None, None, y / 2)
        if spike is not None:                       # two arcs from the point to its copper feet, never twice the same
            a = np.array((x * 16, P.CHARGE[key] / 2 + .5, z * 16))
            for j in range(3):
                if h(t // TICKS, j, spike) < .25:
                    continue
                foot = math.pi / 4 + math.pi / 2 * int(h(t // TICKS, j, spike + 9) * 4)
                b = np.array((x * 16 + 4.6 * math.cos(foot), y / 2 + 1, z * 16 + 4.6 * math.sin(foot)))
                way = [a + (b - a) * q + [0 if q in (0, 1) else 2.4 * (h(j * 7 + i, t // TICKS, 11 + spike + c) - .5) for c in range(3)] for i, q in enumerate((0, .35, .7, 1))]
                for p, q in zip(way, way[1:]):
                    f.piece("lightning", p, q, .34)
    return s


VIEW = ((-4.9, 9.6, 8.6), 30, -11)
_LIB = None


def picture(a):
    global _LIB
    key, t, w, h, view = a
    P.enter()
    if _LIB is None:
        from scene import Lib
        _LIB = Lib()
    pos, yaw, pitch = view
    return scene(_LIB, key, t, pos, yaw, pitch).eye(w, h, pos, yaw, pitch, 47, 99)


if __name__ == "__main__":
    from PIL import Image
    out, n, first = Path(sys.argv[1]), int((sys.argv + ["", "60"])[2] or 60), int((sys.argv + ["", "", "0"])[3] or 0)
    os.makedirs(out, exist_ok=True)
    keys = sys.argv[4:] or list(P.MODELS)
    wide = 640 if len(keys) > 1 else 1280
    with Pool(3) as p:
        for i, im in enumerate(p.imap(picture, [(k, (first + i) * TICKS, wide, 720, VIEW) for i in range(n) for k in keys], chunksize=1)):
            if i % len(keys) == 0:
                row = Image.new("RGB", (wide * len(keys), 720))
            row.paste(im, (i % len(keys) * wide, 0))
            if i % len(keys) == len(keys) - 1:
                row.save(out / ("%03d.png" % (first + i // len(keys))))
