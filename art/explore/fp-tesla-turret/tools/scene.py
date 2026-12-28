#!/usr/bin/env python3
"""The shared scenes do not place this turret, so: a defended corner of its own.
Two tesla turrets and two gun turrets behind a wall, the approved beacon and a
drill for company. Writes sheets/corner-iso.png and corner-eye.png."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P                                              # noqa: E402

lib = P.load("fp-tesla-turret")
out = P.OUT / "fp-tesla-turret" / "sheets"
W = "stone-wall"
items = [("tesla-turret", (3, 4), 0, 0, None), ("tesla-turret", (13, 9), 0, 0, {"work": .2}), ("gun-turret", (9, 10), 8, 0, None), ("gun-turret", (19, 5), 4, 0, None),
         ("beacon", (9, 3), 0, 0, None), ("electric-mining-drill", (14, 3), 0, 0, None), ("substation", (6, 1), 0, 0, None), ("small-electric-pole", (8, 8), 0, 0, None)]
items += [(W, (x, 15), 0, 10, None) for x in range(1, 21)] + [(W, (21, 15), 0, 9, None)] + [(W, (21, z), 0, 5, None) for z in range(5, 15)]
p = P.Place(lib, "corner", (24, 18), lambda x, z: "dirt" if 10 < z < 14 else "grass", items, [(8.4, 7), (12, 12.5), (18.3, 9.5)])
P.save(p.iso(2), out / "corner-iso.png")
eye = P.Image.new("RGB", (1920 * 2 + 16, 1080), P.BG)
for k, spec in enumerate((dict(pos=(7.5 * 16, 1.6 * 8, 12.6 * 16), yaw=68, pitch=10), dict(pos=(12 * 16, 1.6 * 8, 8.4 * 16), yaw=292, pitch=12))):
    eye.paste(p.eye(spec), (k * 1936, 0))
P.save(eye, out / "corner-eye.png")
