"""The version sheet: everything about one version on one tall page.

    python3 art/explore/_shared2/present.py <slug> version

Writes sheets/version.png and version.jpg. round3.py reuses the pieces.
"""
import math
import unicodedata
from PIL import Image, ImageDraw

import layout as L
import present as P
import render as R
from present import BG, INK, PLATE, SOFT, font, group

W, M, G = 3000, 90, 45                  # page, margin, gap
FULL = W - 2 * M
TITLE, SECTION, NAME, BODY, SMALL = 88, 52, 40, 32, 26      # text sizes, final pixels

# The machines the owner asked to change, in his order, then the new ones.
CHANGED = ["lab", "beacon", "stone-furnace", "steel-furnace", "electric-furnace", "electric-mining-drill", "big-mining-drill", "oil-refinery", "locomotive"]
NAMES = {"locomotive": "Train on rails"}
CALLED = {"big-mining-drill": "large mining drill"}         # the owner's own word for it
TURNED = {"electric-mining-drill": 8, "big-mining-drill": 8, "burner-mining-drill": 8}      # so that the side the ore leaves by is seen
# yard views, and the machine each is about
SUBJECT = {"Train on rails": "locomotive", "Big mining drill": "big-mining-drill", "Refinery": "oil-refinery"}
VIEW_NAMES = {"Big mining drill": "Large mining drill"}

# the font lacks these; without a stand-in they print as empty boxes
STAND_IN = str.maketrans({"\u2013": "-", "\u2014": "-", "\u2011": "-", "\u2212": "-", "\u00d7": "x", "\u2022": "-", "\u2192": "to", "\u2264": "at most ", "\u2265": "at least ",
                          "\u00bd": " 1/2", "\u00bc": " 1/4", "\u00a0": " "})


def clean(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.translate(STAND_IN)) if not unicodedata.combining(c))


def text(im, xy, s, *a, **k):
    P.text(im, xy, clean(s), *a, **k)


def wrap(s, size, width):
    return P.wrap(clean(s), size, width)


def plain(key):
    s = CALLED.get(key) or key.replace("-", " ")
    return s[0].upper() + s[1:]


def have(lib, key):
    return lib.has(key) and key not in lib.missing


def card_of(lib):
    """card.json, with whatever is absent or misshapen left empty."""
    try:
        c = P.side_file(lib.slug, "card.json")
    except SystemExit as e:
        print("ignored:", e)
        c = None
    c = c if isinstance(c, dict) else {}
    ch, caps = c.get("changes") or [], c.get("captions")
    return {"tag": str(c.get("tag") or ""), "changes": [str(s) for s in ([ch] if isinstance(ch, str) else ch) if s],
            "captions": caps if isinstance(caps, dict) else {}}


def tidy(im, pad=10):
    """Cut the empty page colour off a picture's edges."""
    box = P.ImageChops.difference(im, Image.new("RGB", im.size, BG)).getbbox()
    return im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad))) if box else im


def scaled(im, w):
    return im if im.width == w else im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)


def across(ims, w=FULL, gap=G):
    """Pictures side by side at one height, filling the width."""
    k = (w - gap * (len(ims) - 1)) / sum(i.width / i.height for i in ims)
    return [i.resize((round(k * i.width / i.height), round(k)), Image.LANCZOS) for i in ims]


# ---- what is posed --------------------------------------------------------------------
def posed(lib, key, shapes=None):
    """As the line-up poses it, but drills turned to show where the ore leaves."""
    size, items = P.posed(lib, key, shapes)
    if key in TURNED and not shapes:
        items = [(n, at, TURNED[key], s, p) for n, at, _, s, p in items]
    return size, items


def train(lib):
    """(size, vehicles, track): a locomotive heading east with a wagon behind it."""
    items = [("locomotive", (7, 0), 4, 0, None)] + ([("cargo-wagon", (1, 0), 4, 0, None)] if have(lib, "cargo-wagon") else [])
    x = 0 if len(items) > 1 else 6
    items = [(n, (a - x, b), *r) for n, (a, b), *r in items]
    return (14 - x, 2), items, P.track(lib, 0, 0, 14 - x)


# ---- the line-up ------------------------------------------------------------------------
class Item:
    """One model of the line-up, drawn once: its picture, where its tiles are,
    and its name on as many lines as it needs."""

    def __init__(self, lib, name, size, qs, k, label=SMALL):
        # an odd half step is drawn at twice the size and halved, to keep pixels even
        two = 1 if k == int(k) else 2
        c, _, x, y = R.render(lib, R.iso(int(k * two)), qs)
        w, h = size
        kk = k * two
        left, up = min(x, -h * 32 * kk), min(y, 0)
        right, down = max(x + c.width, w * 32 * kk), max(y + c.height, (w + h) * 16 * kk)
        im = Image.new("RGB", (math.ceil((right - left) / two) * two + two, math.ceil((down - up) / two) * two + two), BG)
        P.plate_iso(ImageDraw.Draw(im), round(-left), round(-up), w, h, int(kk))
        im.paste(c.convert("RGB"), (round(x - left), round(y - up)), P.mask_of(c))
        self.im = im.reduce(two) if two > 1 else im
        self.lines = wrap(name, label, max(self.im.width, 170))
        self.w = max([self.im.width] + [math.ceil(font(label).getlength(s)) for s in self.lines])


def lineup_rows(groups, w, gap=36, apart=80):
    """Groups in order, broken into rows where that wastes least height."""
    runs = []
    for t, items in groups:                     # a group too wide for the page is cut
        run, x = [], 0
        for i in items:
            if run and x + i.w + gap > w:
                runs.append((t, run))
                t, run, x = t + ", continued" if not t.endswith("continued") else t, [], 0
            run.append(i)
            x += i.w + gap
        if run:
            runs.append((t, run))
    span = lambda r: max(sum(i.w + gap for i in r[1]) - gap, font(34).getlength(r[0]))      # noqa: E731
    best = [(0, [])]
    for j in range(1, len(runs) + 1):
        opts = []
        for i in range(j):
            row = runs[i:j]
            if i == j - 1 or sum(map(span, row)) + apart * (len(row) - 1) <= w:
                opts.append((best[i][0] + max(it.im.height for r in row for it in r[1]) + 170, best[i][1] + [row]))
        best.append(min(opts, key=lambda o: (o[0], len(o[1]))))
    return best[-1], span


def lineup(lib, w=FULL, k=None, tall=5200, label=SMALL):
    """The line-up with large names and little empty space. Without k, the
    largest scale whose rows come to no more than `tall`."""
    def groups(k):
        out = [("For size", [Item(lib, "One block", (1, 1), P.block(lib, "plain", (0, 0, 0), (8, 8, 8)), k, label),
                             Item(lib, "A player", (1, 1), P.person(lib, .25, .25), k, label)])]
        for g in lib.groups:
            its = []
            for key, sh, lb in g["models"]:
                size, items = posed(lib, key, sh)
                name = (lb[0].upper() + lb[1:] if lb else plain(key)) + (" (missing)" if key in lib.missing else "")
                its.append(Item(lib, name, size, group(lib, items), k, label=label))
            out.append((g["title"], its))
        return out
    for k in [k] if k else [3, 2.5, 2]:
        gs = groups(k)
        # the size guide opens the line-up, unless that would cost it a row of its own
        (high, rows), span = min((lineup_rows(g, w) for g in (gs, gs[1:] + gs[:1])), key=lambda r: r[0][0])
        if high <= tall and max(i.w for _, its in gs for i in its) <= w:
            break
    gap, out = 36, []
    for row in rows:
        ims = [i for _, its in row for i in its]
        up, words = max(i.im.height for i in ims), max(len(i.lines) for i in ims)
        r = Image.new("RGB", (w, 70 + up + 14 + words * round(label * 1.25) + 50), BG)
        slack = w - sum(span(g) for g in row) - 80 * (len(row) - 1)
        more = min(slack / max(1, len(ims)), 90)            # spread out, but not absurdly
        x = 0
        for g in row:
            t, its = g
            wide = max(sum(i.w + gap + more for i in its) - gap, font(34).getlength(t))
            text(r, (x, 0), t, 34)
            ImageDraw.Draw(r).line((x, 50, x + wide, 50), SOFT, 2)
            a = x
            for i in its:
                mid = a + (i.w + more) / 2
                r.paste(i.im, (round(mid - i.im.width / 2), 70 + up - i.im.height))
                for n, s in enumerate(i.lines):
                    text(r, (mid, 70 + up + 14 + n * round(label * 1.25)), s, label, INK, "ma")
                a += i.w + gap + more
            x += wide + 80
        out.append(r)
    im = Image.new("RGB", (w, sum(r.height for r in out)), BG)
    y = 0
    for r in out:
        im.paste(r, (0, y))
        y += r.height
    return im


# ---- one machine, large and at eye level ------------------------------------------------
def points(lib, items):
    """The outermost corners of some models: the farthest one in each of 240 directions."""
    pts = list({tuple(round(p[i] + a * u[i] + b * v[i], 1) for i in range(3)) for p, u, v, w, h, *_ in group(lib, items) for a in (0, w) for b in (0, h)})
    out = set()
    for i in range(240):                        # directions spread evenly over a sphere
        y = 1 - (2 * i + 1) / 240
        r, t = math.sqrt(1 - y * y), i * 2.399963
        x, z = r * math.cos(t), r * math.sin(t)
        out.add(max(pts, key=lambda p: p[0] * x + p[1] * y + p[2] * z))
    return list(out)


def eye_fit(lib, key, size, items, who, w, h, yaw=-28, ground=None, extra=(), fill=.9, also=()):
    """From a player's eyes, stepping back along one bearing until the whole
    machine and the figure beside it are in the picture, then centred. `also` is
    [(lib, items)] that must fit too, so that several versions share one camera."""
    o = 10
    move = lambda its: [(n, (a + o, b + o), d, s, p) for n, (a, b), d, s, p in its]         # noqa: E731
    who = who[0] + o, who[1] + o
    pts = points(lib, move(items)) + [p for b, its in also for p in points(b, move(its))] + [(who[0] * 16 + 4 + a, b, who[1] * 16 + 4) for a in (-3, 3) for b in (0, 15)]
    cx, cz = (o + size[0] / 2) * 16, (o + size[1] / 2) * 16
    a, dist = math.radians(yaw), min(size) * 8 + 16
    while True:
        spec = dict(pos=(cx - dist * math.sin(a), 1.6 * 8, cz + dist * math.cos(a)), yaw=yaw, pitch=0, fov=70)
        for _ in range(12):                     # turn the head until the machine is in the middle
            cam = R.Eye(w, h, **spec)
            d = [[p[i] - cam.pos[i] for i in range(3)] for p in pts]
            if min(R.dot(cam.rows[2], v) for v in d) < 6:
                break
            at = [cam.at(p) for p in pts]
            x0, x1, y0, y1 = min(p[0] for p in at), max(p[0] for p in at), min(p[1] for p in at), max(p[1] for p in at)
            spec["yaw"] += math.degrees(math.atan(((x0 + x1) / 2 - w / 2) / cam.k))
            spec["pitch"] -= math.degrees(math.atan(((y0 + y1) / 2 - h / 2) / cam.k))
        else:
            e, f = w * (1 - fill) / 2, h * (1 - fill) / 2
            if x0 >= e and y0 >= f and x1 <= w - e and y1 <= h - f:
                break
        dist += 2
    place = P.Place(lib, "v%s%d,%d" % (key, *size), (size[0] + 2 * o, size[1] + 2 * o), ground or (lambda x, z: "grass"), move([*items, *extra]), [who])
    return place.eye(spec, w, h, 40)


def machine(lib, key, w, h, others=()):
    """(large view, eye-level view w by h) of one changed machine, or None.
    `others` are more versions whose machine must fit the same eye-level view."""
    if not have(lib, key):
        return None
    if key == "locomotive":
        size, items, rails = train(lib)
        also = [(o, train(o)[1]) for o in others]
        eye = eye_fit(lib, key, size, items, (size[0] - 6.5, 2.6), w, h, -62, lambda x, z: "stone" if 9 <= z < 13 else "grass", rails, also=also)
    else:
        (size, items), rails = posed(lib, key), []
        eye = eye_fit(lib, key, size, items, (.3, size[1] + .15), w, h, also=[(o, posed(o, key)[1]) for o in others])
    want = w / ((size[0] + size[1]) * 32)
    k = next((k for k in (6, 5.5, 5, 4.5, 4, 3.5, 3, 2.5, 2, 1.5, 1) if k <= want), 1)
    im = Item(lib, "", size, group(lib, rails + items), k).im
    return im, eye


def panels(specs, w=FULL, most=3, eye=.6, same=False, name_size=NAME, cap=30):
    """[(lib, key, name, caption)] in rows of at most `most`, pictures standing
    on common lines. Short rows get wider panels, unless `same`, which is for one
    machine in several versions: equal panels, one scale and one camera."""
    n, rows = len(specs), []
    if not n:
        return None
    count = 4 if n == 9 and most == 3 and not same else math.ceil(n / most)     # nine: the furnaces, drills and long train in pairs
    for r in range(count):                      # the wide rows last
        m = min(most, len(specs)) if same else [3, 2, 2, 2][r] if n == 9 and most == 3 else n // count + (r < n % count)
        rows.append(specs[:m])
        specs = specs[m:]
    libs, out, cols = [s[0] for r in rows for s in r], [], len(rows[0])
    drawn, line, head = [], round(cap * 1.33), round(name_size * 1.45)
    for row in rows:
        cw = (w - G * ((cols if same else len(row)) - 1)) // (cols if same else len(row))
        eh = round(min(cw * eye, 740))
        pics = [machine(lib, k, cw, eh, libs if same else ()) for lib, k, *_ in row]
        pics = [p and (tidy(p[0], 4), p[1]) for p in pics]
        drawn.append((row, cw, eh, pics, [min(cw / p[0].width, 900 / p[0].height, 1) if p else 1 for p in pics]))
    least = min(f for *_, fs in drawn for f in fs)
    for row, cw, eh, pics, fs in drawn:
        caps = [wrap(c, cap, cw) if c else [] for *_, c in row]
        big = []
        for p, f in zip(pics, fs):
            i, f = p[0] if p else Image.new("RGB", (cw, 200), PLATE), least if same else f
            big.append(i if f == 1 else i.resize((round(i.width * f), round(i.height * f)), Image.LANCZOS))
        up, words = max(i.height for i in big), max(len(c) for c in caps)
        top = head + words * line + 16
        im = Image.new("RGB", (w, top + up + 20 + eh + 70), BG)
        for i, ((_, _, name, _), c, b, p) in enumerate(zip(row, caps, big, pics)):
            x = i * (cw + G)
            text(im, (x, 0), name + ("" if p else " (missing)"), name_size, width=cw)
            for j, s in enumerate(c):
                text(im, (x, head + line * j), s, cap)
            im.paste(b, (x + (cw - b.width) // 2, top + up - b.height))
            im.paste(p[1] if p else Image.new("RGB", (cw, eh), PLATE), (x, top + up + 20))
        out.append(im)
    return down(out)


def down(ims, gap=0):
    im = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims) + gap * (len(ims) - 1)), BG)
    y = 0
    for i in ims:
        im.paste(i, (0, y))
        y += i.height + gap
    return im


# ---- the page ---------------------------------------------------------------------------------
class Page:
    """A tall page filled from the top."""

    def __init__(self, w=W, m=M):
        self.w, self.m, self.y, self.todo = w, m, 80, []

    def words(self, s, size=BODY, gap=1.35, fill=INK, indent=0, width=None, most=99):
        for ln in wrap(s, size, (width or self.w - 2 * self.m) - indent)[:most]:
            self.todo.append((ln, self.m + indent, self.y, size, fill))
            self.y += round(size * gap)

    def rule(self, s, what="", size=SECTION):
        self.y += 50
        self.todo.append((None, self.m, self.y, 5, INK))
        self.y += 28
        self.words(s, size, 1.35)
        if what:
            self.words(what, 28)
        self.y += 28

    def row(self, pics, gap=G, after=50):
        """[(picture, name)] side by side, named above."""
        x, named = self.m, any(n for _, n in pics)
        for im, n in pics:
            if n:
                self.todo.append((n, x, self.y, 34, INK))
            self.todo.append((im, x, self.y + (52 if named else 0), 0, None))
            x += im.width + gap
        self.y += (52 if named else 0) + max(i.height for i, _ in pics) + after

    def draw(self):
        im = Image.new("RGB", (self.w, self.y + 40), BG)
        for s, x, y, size, fill in self.todo:
            if s is None:
                ImageDraw.Draw(im).rectangle((x, y, self.w - self.m, y + size), fill)
            elif isinstance(s, str):
                text(im, (x, y), s, size, fill)
            else:
                im.paste(s, (x, y))
        return im


def header(page, lib, card, size=TITLE):
    if card["tag"]:
        page.words(card["tag"], 38, 1.4)
    page.words(lib.title, size, 1.3)
    page.y += 8
    page.words(lib.pitch, 36, 1.4, width=2400)
    if card["changes"]:
        page.y += 24
        page.words("What is different" if "control" not in card["tag"].lower() else "What was changed", 36, 1.5)
        for s in card["changes"][:8]:
            page.todo.append((Image.new("RGB", (10, 10), INK), page.m + 4, page.y + 14, 0, None))     # the font has no bullet
            page.words(s, BODY, 1.4, indent=36)


def yard_view(lib, name, w, h):
    spec = dict(L.Y_EYES)[name]
    return P.yard(lib).eye({**spec, "pos": (spec["pos"][0] * 16, 1.6 * 8, spec["pos"][1] * 16)}, w, h)


def cost(lib):
    """(models, quads in all, dearest, its quads) over the line-up, each model's dearest shape."""
    n = {}
    for key in dict.fromkeys(k for g in lib.groups for k, *_ in g["models"]):
        if have(lib, key):
            ps = lib.model(key)["parts"]
            shapes = {0} | {s for p in ps for s in p.get("shapes", [])}
            n[key] = max(sum(len(b["faces"]) for p in ps if "shapes" not in p or s in p["shapes"] for b in p["boxes"]) for s in shapes)
    big = max(n, key=n.get) if n else ""
    return len(n), sum(n.values()), big, n.get(big, 0)


def changed(lib, card):
    return [(lib, k, NAMES.get(k, plain(k)), str(card["captions"].get(k) or "")) for k in CHANGED if have(lib, k)]


def version(lib, made):
    """`made(name)` gives another sheet's picture, drawn once."""
    page, card = Page(), card_of(lib)
    header(page, lib, card)

    page.rule("Every machine", "All at one scale. A pale square is one factory tile, two Minecraft blocks across; the thin lines are single blocks. The grey figure is a player.")
    page.row([(lineup(lib), "")], after=0)

    specs = changed(lib, card)
    if specs:
        page.rule("The machines that changed", "Each one large, then as a player standing beside it sees it. These are not to one scale: compare sizes by the grey player.")
        page.row([(panels(specs), "")], after=0)

    page.rule("In the world")
    page.row([(scaled(tidy(made("scene-iso")), FULL), "A small factory")])
    if P.has_yard(lib):
        page.row([(scaled(tidy(made("scene-yard")), FULL), "The yard: mine, smelters, refinery, lab, beacon and train")])
    w = (FULL - G) // 2
    h = round(w * 9 / 16)
    views = [(P.scene_foot(lib, w, h), "At the foot of an assembling machine"), (P.scene_eye(lib, w, h), "Along the belt")]
    if P.has_yard(lib):
        for name, _ in L.Y_EYES:
            if have(lib, SUBJECT.get(name, "")) or name not in SUBJECT:
                views.append((yard_view(lib, name, w, h), VIEW_NAMES.get(name, name)))
    page.y += 20
    page.words("On the ground, from a player's eyes", 40, 1.7)
    for i in range(0, len(views), 2):
        page.row(views[i:i + 2], after=40)

    page.rule("At scale", "About 1,150 machines and 5,600 belts, the same field for every version.")
    w = (FULL - 2 * G) // 3
    near = P.field(lib, R.top(3), None).image(P.GRASS).reduce(2)        # one cell of the field; it repeats
    two = down([near, near])
    s = two.height
    above = two.crop((60, 0, 60 + s, s)).resize((w, w), Image.LANCZOS)

    def middle(im):
        s = min(*im.size, w)
        x, y = (im.width - s) // 2, (im.height - s) // 2
        return im.crop((x, y, x + s, y + s)).resize((w, w), Image.LANCZOS)
    page.row([(above, "From straight above"), (middle(made("scale-oblique")), "From an angle"), (middle(made("scale-night")), "At night")])
    n, total, big, most = cost(lib)
    if n:
        page.words("Drawing cost: {:,} quads (flat faces) across these {} models. The largest is the {} at {:,}.".format(total, n, plain(big).lower(), most), 28)
    return page.draw()


def write(lib, made, out):
    im = version(lib, made)
    P.save(im, out / "version.png")
    save_jpg(im, out / "version.jpg")


def save_jpg(im, f):
    t = f.with_name(f.name + ".part")
    im.save(t, "JPEG", quality=90, subsampling=0)
    t.replace(f)
