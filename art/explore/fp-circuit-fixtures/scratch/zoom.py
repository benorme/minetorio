"""python3 zoom.py model shape x z yaw pitch out.png: one close look, x and z in tiles from the model's corner."""
import sys
from look import P, eye, lib, scene                              # noqa: F401

name, sh, x, z, yaw, pitch = sys.argv[1], int(sys.argv[2]), *map(float, sys.argv[3:7])
pl = P.Place(lib, "z", (12, 12), lambda a, b: "grass", [(name, (6, 6), 0, sh, None)])
scene(pl, eye(6 + x, 6 + z, yaw, pitch, 45), 900, 700, True).save(sys.argv[7])
