#!/usr/bin/env python3
"""Every round-two variant on one sheet.

    python3 art/explore/_shared2/summary.py

Reads the sheets each variant already has (run present.py and compare.py first)
and writes local/art-directions/compare2/summary.png. Each variant gets its
line-up and the view from an assembler's foot, with a one-line read beside its
name. The reads are the reviewer's, kept here so the sheet can be rebuilt.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import present as P                                              # noqa: E402
from kit.heroes import OUT, title                                # noqa: E402
from present import BG, HEAD, INK, SOFT, font, text              # noqa: E402

Image.MAX_IMAGE_PIXELS = None
DEST = OUT / "compare2"
W, M, G = 3000, 40, 40
FULL = W - 2 * M
RULE = (140, 144, 147)

PAIRS = [
    ("Same shapes, repainted", "Round one's boxes, left where they were. Only the painting changes.", [
        ("compare2/baseline", "Round one at the new scale", "The starting point: flat paint, stepped drums, thick slabs."),
        ("hp-tex-real", None, "Clean enamel, cast iron and concrete. The least changed."),
        ("hp-tex-worn", None, "Wear with a cause: early machines rusted, late ones clean."),
        ("hp-tex-dark", None, "The darkest repaint: soot, oil and rust."),
    ]),
    ("New shapes", "The machines are rebuilt; colours follow the base.", [
        ("hp-shape-mass", None, "Fewer, bigger forms. Calm, but plain."),
        ("hp-shape-diesel", None, "Stacks, exhausts and frames. The most diesel in outline."),
        ("hp-shape-eng", None, "One working mass per machine, human-size access. The cleanest."),
        ("hp-shape-detail", None, "The most fittings, round vessels. Best from the ground, busiest from above."),
    ]),
    ("Full freedom", "Anything may change, as long as it still grows out of Heavy Plant.", [
        ("hp-free-dark", None, "The darkest full rebuild; late machines clean and lit. My pick for the base."),
        ("hp-free-real", None, "Aimed at realism. Lighter and cleaner; lab and assembler 3 are plain boxes."),
    ]),
]
COLOURS = ("Colour only", "Round one's shapes and painting; only the palette changes. In my order of preference.", [
    ("hp-col-iron", "1. Dark, and families still read."),
    ("hp-col-drab", "2. Greyed and quiet."),
    ("hp-col-dulled", "3. Closest to round one."),
    ("hp-col-night", "4. At the limit of telling families apart."),
    ("hp-col-two-tone", "5. The second colour blurs the family."),
])
REFERENCE = ("hp-reference", "The expanded hero sheet", "40 machines in one style: adds rail, power, refining, defence and robots.")
STUDIES = [
    ("hp-study-arms", "Inserters, four ways", "My pick: A, the knuckle-boom loader."),
    ("hp-study-belts", "Belts, four ways", "My pick: A, the quarry trough, for early tiers; D, the covered gallery, for late."),
    ("hp-study-lab", "Lab, beacon and assembler 3, four ways", "My pick: lab D, the vacuum test cell."),
]


def sheet(slug, name):
    """A variant's sheet without the presenter's own heading strip."""
    d = OUT / slug
    f = (d / "sheets" if (d / "sheets").is_dir() else d) / (name + ".png")
    im = Image.open(f).convert("RGB")
    return im.crop((0, HEAD, im.width, im.height))


def boxed(im, w, h):
    """Fit inside w by h, centred on the page colour."""
    k = min(w / im.width, h / im.height)
    s = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    out = Image.new("RGB", (w, h), BG)
    out.paste(s, ((w - s.width) // 2, (h - s.height) // 2))
    return out


def name_of(slug, given):
    return given or title(slug)[0]


def label(im, x, y, w, name, read):
    text(im, (x, y), name, 30, INK, "la", w)
    text(im, (x, y + 40), read, 21, SOFT, "la", w)


def section(im, y, head, sub):
    d = ImageDraw.Draw(im)
    d.line((M, y, W - M, y), RULE, 2)
    text(im, (M, y + 16), head, 38, INK, "la")
    x = M + d.textlength(head, font(38)) + 28
    text(im, (x, y + 30), sub, 22, SOFT, "la", W - M - x)
    return y + 84


def main():
    cw = (FULL - G) // 2                                # a card: line-up beside the foot view
    ih = round((cw - 16) / (3704 / 1945 + 1920 / 1080))
    lw, fw = round(ih * 3704 / 1945), round(ih * 1920 / 1080)
    im = Image.new("RGB", (W, 12000), BG)
    text(im, (M, 36), "Heavy Plant, round two: every variant on one sheet", 54, INK, "la")
    text(im, (M, 108), "Left of each pair: every machine at one scale. Right: standing at the foot of an assembler. "
         "One tile is two blocks across; the grey figure is a player.", 24, SOFT, "la", FULL)
    y = 176

    for head, sub, cards in PAIRS:
        y = section(im, y, head, sub)
        for i, (slug, given, read) in enumerate(cards):
            x = M + (i % 2) * (cw + G)
            label(im, x, y, cw, name_of(slug, given), read)
            im.paste(boxed(sheet(slug, "lineup"), lw, ih), (x, y + 84))
            im.paste(boxed(sheet(slug, "scene-foot"), fw, ih), (x + lw + 16, y + 84))
            if i % 2 == 1 or i == len(cards) - 1:
                y += 84 + ih + 44
        if head == "Same shapes, repainted":             # the palettes change the same shapes too
            head, sub, cards = COLOURS
            y = section(im, y, head, sub)
            n, g = len(cards), 24
            w = (FULL - g * (n - 1)) // n
            fh, sh = round(w * 1080 / 1920), round(w * 1710 / 3176)
            for i, (slug, read) in enumerate(cards):
                x = M + i * (w + g)
                label(im, x, y, w, title(slug)[0], read)
                im.paste(boxed(sheet(slug, "scene-foot"), w, fh), (x, y + 84))
                im.paste(boxed(sheet(slug, "scene-iso"), w, sh), (x, y + 84 + fh + 10))
            y += 84 + fh + 10 + sh + 44

    slug, given, read = REFERENCE
    y = section(im, y, given, read)
    parts = [sheet(slug, n) for n in ("lineup", "scene-foot", "scene-works")]
    h = round((FULL - 16 * (len(parts) - 1)) / sum(p.width / p.height for p in parts))
    x = M
    for p in parts:
        w = round(h * p.width / p.height)
        im.paste(boxed(p, w, h), (x, y))
        x += w + 16
    y += h + 44

    y = section(im, y, "Studies", "Several alternative designs of a few machines, lettered A to D.")
    arms, belts, lab = (sheet(s, "lineup") for s, *_ in STUDIES)
    k = arms.height / arms.width + belts.height / belts.width
    w1 = round((FULL - G - (84 + 28) * lab.width / lab.height) / (1 + k * lab.width / lab.height))
    ha, hb = round(w1 * arms.height / arms.width), round(w1 * belts.height / belts.width)
    hl = ha + hb + 84 + 28
    w2 = FULL - G - w1
    label(im, M, y, w1, *STUDIES[0][1:])
    im.paste(boxed(arms, w1, ha), (M, y + 84))
    label(im, M, y + 84 + ha + 28, w1, *STUDIES[1][1:])
    im.paste(boxed(belts, w1, hb), (M, y + 84 + ha + 28 + 84))
    label(im, M + w1 + G, y, w2, *STUDIES[2][1:])
    im.paste(boxed(lab, w2, hl), (M + w1 + G, y + 84))
    y += 84 + hl + 44

    out = im.crop((0, 0, W, y))
    DEST.mkdir(parents=True, exist_ok=True)
    P.save(out, DEST / "summary.png")
    print(DEST / "summary.png", out.size)


if __name__ == "__main__":
    main()
