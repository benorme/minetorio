"""The train at the game's own spacing above the train as it was approved, one scale:
    python3 pitch.py        -> sheets/pitch.png
Every vehicle is 7 tiles from the next, centre to centre. `approved/` keeps the approved models."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P, render as R                                  # noqa: E402
from PIL import Image                                             # noqa: E402
OUT = ROOT / "local/art-directions/fp-loco-b"
S = 3                                                             # px to a world unit, so 1.5 to a texel


def side(lib, centres, keys, span):
    """Engine and wagons heading east, seen from the south. `centres` in tiles."""
    items = [(k, (c - lib.footprint(k)[1] / 2, 0), 4, 0, None) for k, c in zip(keys, centres)]
    items += [("straight-rail", (x, 0), 4, 0, None) for x in range(0, span, 2)]
    c = R.render(lib, R.Ortho((S, 0, 0), (0, -S, 0), (0, 0, 1)), P.group(lib, items))[0]
    im = Image.new("RGB", c.size, P.BG)
    im.paste(c.convert("RGB"), (0, 0), P.mask_of(c))
    return im


if __name__ == "__main__":
    new = P.load("fp-loco-b")
    old = R.Library(OUT / "approved", {}, True)
    old.models["straight-rail"], old.dir = new.model("straight-rail"), OUT / "approved"
    old.tex[new.model("straight-rail")["texture"]] = new.texture(new.model("straight-rail")["texture"])
    keys = ["locomotive"] + ["cargo-wagon"] * 3
    top = side(new, [26 - 7 * i for i in range(4)], keys, 30)
    low = side(old, [26, 19.5, 13.5, 7.5], keys, 30)              # one tile between footprints, as he saw it
    W = max(top.width, low.width) + 40
    im = Image.new("RGB", (W, top.height + low.height + 130), P.BG)
    y = 14
    for cap, c in (("now: 7 tiles from centre to centre, every wagon 6 tiles long", top), ("as approved: 5-tile wagons drawn one tile apart", low)):
        P.text(im, (20, y), cap, 18)
        im.paste(c, (W - 20 - c.width, y + 34))
        y += c.height + 62
    im.save(OUT / "sheets/pitch.png")
    print(im.size)
