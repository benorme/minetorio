"""64 by 64 tiles of each ground from straight above, nothing on it: does anything repeat?"""
from world import *                                              # noqa: F403
lib = load()
im = Image.new("RGB", (2 * 1030, 2 * 1030))
for i, n in enumerate(SPEC):
    w = World(lib, lambda x, z: n, (64, 64))
    im.paste(w.top(1, (32, 32), 1024, 1024), (i % 2 * 1030, i // 2 * 1030))
im.save(OUT / "look-far.png")
