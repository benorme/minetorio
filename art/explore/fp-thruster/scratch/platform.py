"""Scratch: thrusters in a row on a dark deck with people, from outside, from
the deck, from above, and as black shapes. Writes local/art-directions/fp-thruster/platform-*.png"""
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402

lib = P.load("fp-thruster")
P.TILES["deck"] = [P.tile(((58, 61, 64), (52, 55, 58), (64, 67, 70)), s, 8) for s in range(4)]
P.TILES["void"] = [Image.new("RGB", (16, 16), (12, 13, 18))] * 4
P.SKY = (12, 13, 18)
out = ROOT / "local/art-directions/fp-thruster"
kind = lambda x, z: "deck" if 0 <= x < 16 and 0 <= z < 8 else "void"        # noqa: E731
items = [("thruster", (x, 3), 0, 0, None) for x in (1, 5, 9)] + [("pipe", (13, 5), 0, 10, None), ("pipe", (14, 5), 0, 10, None), ("pipe", (13, 3), 0, 10, None), ("pipe", (14, 3), 0, 10, None)]
pl = P.Place(lib, "t", (16, 16), kind, items, [(13.6, 7), (6.9, 2.2), (4.7, 6.8)])
which = sys.argv[1:] or ["iso", "deck", "out", "black"]
if "iso" in which:
    im = pl.iso(2); im.save(out / "platform-iso.png")
if "deck" in which:
    pl.eye(dict(pos=(16.2 * 16, 14, 7.2 * 16), yaw=-72, pitch=8, fov=70), 1400, 800).save(out / "platform-deck.png")
if "out" in which:
    pl.eye(dict(pos=(17 * 16, 50, 16 * 16), yaw=-42, pitch=-6, fov=60), 1400, 800).save(out / "platform-out.png")
if "black" in which:
    c = R.render(lib, R.iso(2), lib.mesh("thruster", 0))[0]
    t = R.render(lib, R.top(4), lib.mesh("thruster", 0))[0]
    im = Image.new("RGB", (c.width + t.width + 90, max(c.height, t.height) + 60), (225, 226, 228))
    im.paste((15, 15, 16), (30, 30), P.mask_of(c)); im.paste((15, 15, 16), (c.width + 60, 30), P.mask_of(t))
    im.save(out / "platform-black.png")
