#!/usr/bin/env python3
"""Each design in the presenter's fixed factory, with the round-two base plant
round it: context-<design>.png (four labs in a block, day, night and from above)
and context.png (all four). The base models are read, never written."""
import sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared2")]
import present as P         # noqa: E402
import render as R          # noqa: E402

NAMES = {"cleanroom": "A: cleanroom", "observatory": "B: instrument dome", "containment": "C: containment", "testcell": "D: vacuum test cell"}
OUT = P.OUT / HERE.name / "sheets"


def world(design):
    lib, base = P.load(HERE.name), P.load("hp-base2x")
    for n in P.HEROES:
        lib.models[n] = m = base.model(n)
        for ref in [m["texture"], *(s["texture"] for s in m.get("strips", {}).values())]:
            lib.tex[ref] = base.texture(ref)
    for n in ("lab", "beacon", "assembling-machine-3"):
        lib.models[n] = lib.model(n + "-" + design)
    lib.missing, lib.slug = [], HERE.name
    return lib


def door(lib, at, eye, yaw, pitch, w=1100, h=720):
    """At the door, a player beside it: day, and night with only light sources lit."""
    qs = R.placed(lib.mesh("lab"), 3, 3, (0, 0)) + P.ground_quads(lib, "ground:door", lambda x, z: "stone", -9, -9, 12, 12)
    qs += R.placed(lib.mesh("beacon"), 3, 3, (-4, -4)) + R.placed(lib.mesh("lab"), 3, 3, (-3, 0)) + P.person(lib, *at)
    c = R.Canvas(w, h, persp=True).quads(lib, R.Eye(w, h, eye, yaw, pitch, 75), qs)
    c.settle()
    return c.image((146, 184, 232)), c.night((8, 11, 20))


# player in tiles; camera in world pixels, 16 to a tile, 13 up
DOORS = {"cleanroom": ((2.45, 3.05), (56, 13, 78)), "observatory": ((2.2, 3.05), (58, 13, 78)),
         "containment": ((1.5, 2.9), (54, 13, 78)), "testcell": ((1.6, 3.1), (52, 13, 84))}
sheets, doors = [], []
for d in sys.argv[1:] or NAMES:
    lib = world(d)
    iso = P.scene_iso(lib)
    print(d, iso.size)
    iso.save(OUT / ("context-%s.png" % d), compress_level=3)
    c = iso.crop((iso.width * 48 // 100, iso.height * 14 // 100, iso.width, iso.height * 88 // 100))
    sheets.append((NAMES[d], c))
    at, eye = DOORS[d]
    doors.append((NAMES[d], *door(lib, at, eye, -28, 20)))
if len(sheets) == 4:
    w, h = sheets[0][1].size
    im = Image.new("RGB", (2 * w + 72, 2 * (h + 60) + 24), P.BG)
    for i, (t, c) in enumerate(sheets):
        x, y = 24 + i % 2 * (w + 24), 60 + i // 2 * (h + 60)
        im.paste(c, (x, y))
        P.text(im, (x, y - 44), t, 32)
    P.headed(im, "Lab study", "Four labs in a block with their beacon, among the round-two base plant.").save(OUT / "context.png", compress_level=3)
    w, h = doors[0][1].size
    im = Image.new("RGB", (4 * (w + 24) + 24, 2 * (h + 24) + 60), P.BG)
    for i, (t, a, b) in enumerate(doors):
        P.text(im, (24 + i * (w + 24), 16), t, 32)
        im.paste(a, (24 + i * (w + 24), 60)), im.paste(b, (24 + i * (w + 24), 84 + h))
    P.headed(im, "Lab study", "At the door, eyes 1.6 blocks up, with a player; by day, and at night with only light sources lit.").save(OUT / "door.png", compress_level=3)
