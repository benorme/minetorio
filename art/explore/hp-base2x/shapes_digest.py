#!/usr/bin/env python3
"""Print a hash of all geometry (boxes, faces kept, rotations, moving parts,
shape codes, attach points, poses). Paint and colour do not affect it.

    python3 art/explore/<slug>/shapes_digest.py        total, then one per model
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared")]
from shapes import FAMILIES         # noqa: E402


def geometry(m):
    return [m.name, m.footprint, m.res, m.shape_key, m.overhang, m.pose, m.attach, sorted(m.strips),
            [[p.name, p.shapes, p.strip, p.parent, p.anim,
              [[b.lo, b.hi, b.rot, b.glow, b.solid, sorted(d for d, v in b.paint.items() if v)] for b in p.boxes]] for p in m.parts]]


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


if __name__ == "__main__":
    all_ = sorted((geometry(m) for f in FAMILIES for m in f.models()), key=lambda g: g[0])
    print("geometry", digest(all_))
    for g in all_:
        print("  %-24s %s  %d boxes" % (g[0], digest(g), sum(len(p[5]) for p in g[8])))
