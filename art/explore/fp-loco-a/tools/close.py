"""Close looks: iso at four times, trackside near the nose, the wagon's side and its load."""
import sys
sys.dont_write_bytecode = True
import look as K                                                 # noqa: E402
P, R = K.P, K.R
out = sys.argv[1]
lib = P.load("fp-loco-a")
pl = K.line(lib, 3)
W, H = 1200, 760
a = K.row([K.eye(pl, 13.0, 8.6, 222, 14, W, H, fov=66), K.eye(pl, 13.3, 16.4, 318, 12, W, H, fov=66)])
b = K.row([K.eye(pl, 13.6, 14.6, 236, 8, W, H, fov=66), K.eye(pl, 13.5, 8.2, 225, -16, W, H, up=5.4, fov=56)])
c = K.row([K.flat(R.render(lib, R.iso(4), R.placed(lib.mesh("locomotive"), 2, 6, (0, 0), 4))[0]).crop((0, 0, 1210, 780))] +
          [K.flat(R.render(lib, R.iso(3), R.placed(lib.mesh("cargo-wagon"), 2, 5, (0, 0), 4))[0]).resize((1200, 860))[:0] if 0 else K.flat(R.render(lib, R.iso(3), R.placed(lib.mesh("cargo-wagon"), 2, 5, (0, 0), 4))[0])])
K.col([a, b, c]).save(out)
