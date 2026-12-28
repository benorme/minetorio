"""The sheet of item icons: each big, at 32 and at 16 pixels, on the slot's own dark; and then all of them as small as they get."""
from PIL import Image, ImageDraw
from show import BG, DEST, DOWNLOADS, INK, LINE, SOFT, WIDE, text, wrap       # noqa: F401

WELL, EDGE, LIT = (0x34, 0x36, 0x34), (0x1a, 0x1b, 0x1b), (0x4a, 0x4a, 0x47)       # the slot of the mod's own screens
NOTE = ("Everything that can be held, and every fluid. Decided for you, as you asked: nothing waits for an answer, but any number can still be changed. What you place is the design you approved, "
        "made small; the rest is drawn as a real object, all from one corner and in one light. Beside each are its two real sizes, 32 and 16 pixels.")


def slot(im, x, y, icon, k):
    """An icon at k times its size in a slot of the mod's screens."""
    d, s = ImageDraw.Draw(im), icon.width * k
    p = max(2, k * 2)
    d.rectangle((x, y, x + s + 2 * p - 1, y + s + 2 * p - 1), WELL)
    d.line((x, y + s + 2 * p - 1, x, y, x + s + 2 * p - 1, y), EDGE, max(1, k // 2))
    d.line((x + s + 2 * p - 1, y, x + s + 2 * p - 1, y + s + 2 * p - 1, x, y + s + 2 * p - 1), LIT, max(1, k // 2))
    big = icon.resize((s, s), Image.NEAREST)
    im.paste(big, (x + p, y + p), big)


def carried(got):
    """Items as they lie on the belts of a small works."""
    import pictures
    from scene import Lib
    return pictures.carried(Lib(), WIDE - 120, got)


def icons(groups, got, first, number, scene=None):
    across, w = 12, (WIDE - 120) // 12
    high = 190
    total = sum(len(g) for _, g in groups)
    rows = [-(-len(g) // across) for _, g in groups]
    strip = -(-total // 60)
    im = Image.new("RGB", (WIDE, 330 + sum(r * high + 110 for r in rows) + strip * (48 + 84) + 330 + (scene.height + 140 if scene else 0)), BG)
    text(im, (60, 60), "Item icons (items %d to %d)" % (first, first + total - 1), 64)
    y = 150
    for s in wrap(NOTE, 30, WIDE - 120):
        text(im, (60, y), s, 30, SOFT)
        y += 42
    y += 40
    n, small = first, []
    for title, g in groups:
        text(im, (60, y), title, 42)
        ImageDraw.Draw(im).line((60, y + 62, WIDE - 60, y + 62), LINE, 3)
        y += 82
        for i, name in enumerate(g):
            x, yy, a = 60 + i % across * w, y + i // across * high, got[name]
            slot(im, x, yy, a, 4)
            slot(im, x + 150, yy, a, 1)
            slot(im, x + 150, yy + 44, a.resize((16, 16), Image.BOX), 1)
            text(im, (x + 150, yy + 74), str(n), 26)
            text(im, (x, yy + 150), name.replace("-", " "), 19, INK, w - 12)
            small.append(a)
            n += 1
        y += -(-len(g) // across) * high + 28
    for title, k in (("All of them, at twice the smallest size: is any mistaken for another?", 2), ("And at the smallest size itself, 16 pixels", 1)):
        text(im, (60, y), title, 42)
        y += 70
        step = 48 if k == 2 else 24
        per = (WIDE - 120) // step
        for i, a in enumerate(small):
            slot(im, 60 + i % per * step, y + i // per * step, a.resize((16, 16), Image.BOX), k)
        y += -(-len(small) // per) * step + 40
    if scene:
        text(im, (60, y), "On the belts, as they lie in the game", 42)
        im.paste(scene, (60, y + 70))
        y += scene.height + 110
    im = im.crop((0, 0, WIDE, y + 20))
    DEST.mkdir(parents=True, exist_ok=True)
    f = DEST / ("Sheet %d - items %d to %d.jpg" % (number, first, first + total - 1))
    im.save(f, quality=92)
    return f


def told_apart(rows, number, title, note, name):
    """A sheet for icons that have to be told apart: `rows` of (number, name, what tells it, icon, the icon it replaces). Each big,
    then as the game shows it at the four interface scales, then in grey at the smallest: what is left there is its shape."""
    high, xs = 330, (60, 470, 720, 1010, 1390, 1840, 2110)
    im = Image.new("RGB", (WIDE, 330 + len(rows) * high + 420), BG)
    text(im, (60, 60), title, 64)
    y = 150
    for s in wrap(note, 30, WIDE - 120):
        text(im, (60, y), s, 30, SOFT)
        y += 42
    y += 30
    for x, s in zip(xs, ("", "scale 1", "scale 2", "scale 3", "scale 4", "scale 1, grey", "before, grey")):
        text(im, (x, y), s, 26, SOFT)
    y += 44
    grey = lambda a: Image.merge("RGBA", (*[a.convert("RGB").convert("L")] * 3, a.getchannel("A")))        # noqa: E731
    for n, called, tells, icon, old in rows:
        ImageDraw.Draw(im).line((60, y, WIDE - 60, y), LINE, 3)
        slot(im, 60, y + 20, icon, 8)
        at = [icon.resize((s, s), Image.NEAREST) for s in (16, 32, 48, 64)]        # as the game samples them: the nearest texel
        for x, a in zip(xs[1:5], at):
            slot(im, x, y + 20, a.resize((a.width * 4, a.width * 4), Image.NEAREST), 1)
        slot(im, xs[5], y + 20, grey(at[0]), 12)
        slot(im, xs[6], y + 20, grey(old.resize((16, 16), Image.NEAREST)), 12)
        text(im, (xs[6] + 270, y + 20), "%d" % n, 44)
        text(im, (xs[6] + 270, y + 78), called, 34, INK, WIDE - xs[6] - 320)
        for i, s in enumerate(wrap(tells, 28, WIDE - xs[6] - 330)):
            text(im, (xs[6] + 270, y + 130 + i * 38), s, 28, SOFT)
        y += high
    ImageDraw.Draw(im).line((60, y, WIDE - 60, y), LINE, 3)
    text(im, (60, y + 24), "Side by side in a chest, at interface scale 2 and at scale 3", 42)
    x = 60
    for k, s in ((2, 32), (3, 48)):
        for _, _, _, icon, _ in rows:
            slot(im, x, y + 100, icon.resize((s, s), Image.NEAREST).resize((s * 3, s * 3), Image.NEAREST), 1)
            x += s * 3 + 8
        x += 60
    im = im.crop((0, 0, WIDE, y + 300))
    DEST.mkdir(parents=True, exist_ok=True)
    f = DEST / name
    im.save(f, quality=92)
    return f
