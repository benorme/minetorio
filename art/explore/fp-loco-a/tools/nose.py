"""The nose and the cab's corners, very close."""
import sys
sys.dont_write_bytecode = True
import look as K                                                 # noqa: E402
P, R = K.P, K.R
lib = P.load("fp-loco-a")
pl = K.line(lib, 1)
W, H = 1100, 700
a = K.row([K.eye(pl, 12.6, 8.7, 232, -10, W, H, up=3.2, fov=48), K.eye(pl, 9.6, 8.6, 140, 4, W, H, up=2.4, fov=52)])
b = K.row([K.eye(pl, 13.4, 11.2, 246, 4, W, H, up=4.2, fov=52), K.eye(pl, 12.6, 17.0, 322, -14, W, H, up=4.4, fov=56)])
K.col([a, b]).save(sys.argv[1])
