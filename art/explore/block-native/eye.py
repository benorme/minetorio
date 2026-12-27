#!/usr/bin/env python3
"""Work-in-progress eye-level views for this direction: a row of models on
grass, seen by a player standing a few blocks south of them, with a plain
block and a player figure for scale. Uses the shared renderer.

    python3 art/explore/block-native/eye.py out-name model[:shape[:direction]] ... [--back 4.5] [--yaw 0]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared")]
import present as PR                                             # noqa: E402
import render as R                                               # noqa: E402


def opt(name, default):
    if name in sys.argv:
        i = sys.argv.index(name)
        v = float(sys.argv[i + 1])
        del sys.argv[i:i + 2]
        return v
    return default


back, yaw, pitch = opt("--back", 4.5), opt("--yaw", 0), opt("--pitch", -8)
out, names = sys.argv[1], sys.argv[2:]
lib = PR.load(HERE.name)
qs, x = [], 2
for n in names:
    n, _, rest = n.partition(":")
    sh, _, d = rest.partition(":")
    w, h = lib.footprint(n)
    qs += R.placed(lib.mesh(n, int(sh or 0)), w, h, (x, 8 - h), int(d or 0))
    x += w + 1
qs += PR.block(lib, "cube:stone", (x * 16, 0, 7 * 16), (x * 16 + 16, 16, 8 * 16))
qs += R.placed(PR.person(lib), 1, 1, (x + 2, 7))
qs += PR.ground_quads(lib, "e", lambda a, b: "grass", -8, -24, x + 12, 20)
cx = (2 + x) / 2 * 16
cam = R.Eye(1920, 1080, pos=(cx, 1.6 * 16, (8 + back) * 16), yaw=yaw, pitch=pitch, fov=70)
c = R.Canvas(1920, 1080, (*PR.SKY, 255), persp=True)
c.quads(lib, cam, qs)
dst = PR.OUT / HERE.name / "wip" / (out + ".png")
dst.parent.mkdir(exist_ok=True)
c.image().save(dst)
print(dst)
