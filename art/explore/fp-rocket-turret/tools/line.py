#!/usr/bin/env python3
"""A defended line for judging the rocket turret in company: walls, gun turrets, an assembler and players."""
import shutil
import sys
from pathlib import Path
E = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(E / "_shared2"))
import present as P                                              # noqa: E402
from kit.heroes import OUT                                       # noqa: E402

S = "fp-rocket-turret"
out = OUT / S
took = []
for f in (OUT / "fp-gun-turret" / "models").glob("gun-turret*"):
    shutil.copyfile(f, out / "models" / f.name)
    took.append(out / "models" / f.name)
try:
    lib = P.load(S)
    I = lambda n, x, z, d=0, sh=0, **p: (n, (x, z), d, sh, p or None)          # noqa: E731
    items = [I("rocket-turret", x, 5, 0, aim=a) for x, a in ((2, .02), (6, .96), (13, .3))]
    items += [I("gun-turret", x, z, 0, aim=a) for x, z, a in ((10, 5, .05), (10, 8, .3), (17, 5, .1))]
    items += [I("stone-wall", x, 2, 0, 10) for x in range(0, 21)]
    items += [I("assembling-machine-3", 2, 11), I("assembling-machine-2", 6, 11), I("beacon", 13, 11), I("chemical-plant", 17, 11), I("electric-furnace", 10, 11)]
    items += [I("inserter", 3, 8, 0, arm_rot=.4), I("inserter", 7, 8, 0, arm_rot=.1)] + [I("transport-belt", x, 9, 4) for x in range(0, 10)]
    p = P.Place(lib, "line", (21, 15), lambda x, z: "stone" if z >= 10 else "grass", items, [(5.3, 7.2), (12.4, 6.3), (16.4, 8.6)])
    p.iso(2).save(out / "sheets" / "line-iso.png")
    im = p.eye(dict(pos=(17.6 * 16, 1.6 * 8, 9.6 * 16), yaw=300, pitch=8), 1600, 900)
    im.save(out / "sheets" / "line-eye.png")
finally:
    for f in took:
        f.unlink()
