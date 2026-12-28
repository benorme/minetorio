"""Both fittings beside the family as black shapes, from the south-east and from above."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P, render as R                                 # noqa
from PIL import Image                                            # noqa
lib = P.load("fp-pipe-fittings")
keys = [("pipe", 5, 0), ("pipe-to-ground", 0, 0), ("pipe-to-ground", 0, 8), ("pump", 0, 0), ("pump", 0, 4), ("inserter", 0, 0), ("steel-chest", 0, 0), ("substation", 0, 0)]
rows = []
for cam in (R.iso(4), R.top(6)):
    ims = [R.render(lib, cam, R.placed(lib.mesh(k, s), *lib.footprint(k), (0, 0), d))[0] for k, s, d in keys]
    im = Image.new("RGB", (sum(i.width + 40 for i in ims), max(i.height for i in ims) + 20), P.BG)
    x = 20
    for i in ims:
        im.paste((18, 19, 20), (x, im.height - 10 - i.height), P.mask_of(i)); x += i.width + 40
    rows.append(im)
out = Image.new("RGB", (max(i.width for i in rows), sum(i.height for i in rows)), P.BG)
out.paste(rows[0], (0, 0)); out.paste(rows[1], (0, rows[0].height)); out.save(sys.argv[1])
