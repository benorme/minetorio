#!/usr/bin/env python3
"""Round three on one page: every version's yard, control first.

    python3 art/explore/_shared2/round3_summary.py

Reads each bw-* version's `sheets/scene-yard.png` (run present.py first) and
writes local/art-directions/round3/summary.png and .jpg. The yard holds every
machine the owner asked to have changed, laid out the same way for each
version, so it is the one picture that compares them. The one-line reads are
the reviewer's, kept here so the sheet can be rebuilt.
"""
import json
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import present as P                                              # noqa: E402
from kit.heroes import OUT, ROOT, title                          # noqa: E402
from present import BG, HEAD, INK, SOFT, font, text              # noqa: E402

Image.MAX_IMAGE_PIXELS = None
DEST = OUT / "round3"
W, M, G = 3600, 48, 48
RULE = (140, 144, 147)
READS = [
    ("bw-control", "Black Works with only the changes you asked for. The fair baseline for the other six."),
    ("bw-pitch", "The darkest. Paint only on roofs and bands, yet every family still separates from above."),
    ("bw-skyline", "The easiest to tell machines apart: every family owns a tall part and each tier changes it."),
    ("bw-welded", "The calmest. One furnace form in three eras; the big drill is the least drill-like."),
    ("bw-field", "Everything on skids and jacks. Strong furnaces and beacon; the assemblers barely changed."),
    ("bw-foundry", "The heaviest. Cupola furnaces and a brick still; the mine has the weakest outline."),
    ("bw-real", "The quietest surfaces and truest proportions; lab and assembler 3 still blocky in outline."),
]


def card(slug):
    for d in (ROOT / "art/explore" / slug, OUT / slug):
        if (d / "card.json").exists():
            return json.loads((d / "card.json").read_text())
    return {}


def main():
    cols = 2
    cw = (W - 2 * M - G * (cols - 1)) // cols
    ih = round(cw * 1640 / 3000)
    rows = -(-(len(READS) + 1) // cols)
    im = Image.new("RGB", (W, 230 + rows * (ih + 150) + M), BG)
    d = ImageDraw.Draw(im)
    text(im, (M, 40), "Black Works, round three: seven versions on one page", 64, INK, "la")
    text(im, (M, 126), "The same yard in every version: a mine with small drills and one big drill, a row of furnaces, the refinery and tanks, "
         "the lab and beacon, and a train on rails.", 28, SOFT, "la", W - 2 * M)
    d.line((M, 196, W - M, 196), RULE, 3)
    for i, (slug, read) in enumerate(READS):
        x, y = M + (i % cols) * (cw + G), 230 + (i // cols) * (ih + 150)
        name, tag = title(slug)[0], card(slug).get("tag", "")
        text(im, (x, y), name, 44, INK, "la")
        text(im, (x + d.textlength(name, font(44)) + 24, y + 14), tag, 26, SOFT, "la")
        text(im, (x, y + 58), read, 26, SOFT, "la", cw)
        yard = Image.open(OUT / slug / "sheets/scene-yard.png").convert("RGB")
        yard = yard.crop((0, HEAD, yard.width, yard.height))
        box = ImageChops.difference(yard, Image.new("RGB", yard.size, BG)).getbbox()       # trim the empty page round it
        yard = yard.crop(box) if box else yard
        k = min(cw / yard.width, ih / yard.height)
        s = yard.resize((round(yard.width * k), round(yard.height * k)), Image.LANCZOS)
        im.paste(s, (x + (cw - s.width) // 2, y + 104 + (ih - s.height) // 2))
    x, y = M + (len(READS) % cols) * (cw + G), 230 + (len(READS) // cols) * (ih + 150)
    text(im, (x, y), "Where to look next", 44, INK, "la")
    for j, ln in enumerate(["Each version has its own sheet: every machine, the changed machines close up,",
                            "the machines in the world, and a large field by day and night.",
                            "",
                            "One sheet per changed machine shows it across all seven versions:",
                            "lab, beacon, the three furnaces, both drills, the refinery and the train.",
                            "",
                            "All of it is linked from local/art-directions/round3/index.html."]):
        text(im, (x, y + 70 + j * 40), ln, 28, SOFT, "la", cw)
    DEST.mkdir(parents=True, exist_ok=True)
    P.save(im, DEST / "summary.png")
    im.save(DEST / "summary.jpg", quality=90, subsampling=0)
    print(DEST / "summary.png", im.size)


if __name__ == "__main__":
    main()
