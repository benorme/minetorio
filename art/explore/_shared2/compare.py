#!/usr/bin/env python3
"""Put every round-two variant side by side.

    python3 art/explore/_shared2/compare.py                  every variant with models
    python3 art/explore/_shared2/compare.py slug slug ...    only these
    python3 art/explore/_shared2/compare.py --machine lab    only that machine's sheet (repeatable)
    python3 art/explore/_shared2/compare.py --index          only the page

Writes local/art-directions/compare2/; open its index.html. Variants are grouped
by the one line in local/art-directions/<slug>/level.txt. Round-one Heavy Plant is
always first, as the baseline, and is drawn here at the new scale.
"""
import argparse
import html
import sys
import time
from pathlib import Path
from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import present as P                                              # noqa: E402
from kit.heroes import HEROES, OUT, title                        # noqa: E402
from present import BG, HEAD, INK, SHEETS, SOFT, fit, text       # noqa: E402

DEST, BASE = OUT / "compare2", "heavy-plant"
SAME = {"hp-base2x"}             # the shared base: the same art as the baseline
ROUND_ONE = {BASE, "block-native", "brutalist-works", "dark-foundry", "precision-works", "salvage-frontier", "_example"}
LEVELS = [("reference", "Reference", "The starting point, for comparison."),
          ("texture", "Texture only", "Same shapes as the base; only the painting of the surfaces changes."),
          ("colour", "Colour only", "Same shapes and same painting; only the colours change."),
          ("shape", "Shape", "The machines are rebuilt; colours follow the base."),
          ("full", "Full freedom", "Anything may change, as long as it still grows out of Heavy Plant."),
          ("study", "Studies", "Several alternative designs of a few machines."),
          ("other", "Other", "")]
NAMES = {"study": "Alternatives", "lineup": "Line-up", "silhouettes": "Silhouettes", "top": "From above", "tiers": "Tiers", "scene-iso": "Factory", "scene-eye": "Eye level",
         "scene-foot": "At its foot", "scene-works": "The works", "scene-works-eye": "The works, eye level", "scale-high": "Large scale, above",
         "scale-oblique": "Large scale, angled", "scale-night": "Large scale, night", "palette": "Palette"}


def level(slug):
    if slug == BASE:
        return "reference"
    f = OUT / slug / "level.txt"
    s = (f.read_text().strip().lower().replace("color", "colour").split() or ["other"])[0].strip(".,:;") if f.exists() else "other"
    return s if s in dict((a, b) for a, b, _ in LEVELS) else "other"


def order(slugs):
    ks = [k for k, *_ in LEVELS]
    return sorted(slugs, key=lambda s: (ks.index(level(s)), s != BASE, s))


def note(s):
    return "round one, redrawn at the new scale" if s == BASE else dict((a, b) for a, b, _ in LEVELS)[level(s)].lower()


def name_of(s):
    return "Heavy Plant, round one" if s == BASE else title(s)[0]


def sheet(slug, name):
    """A sheet without its heading strip, or None."""
    f = (DEST / "baseline" if slug == BASE else OUT / slug / "sheets") / (name + ".png")
    if not f.exists():
        return None
    try:
        im = Image.open(f).convert("RGB")
    except (OSError, SyntaxError) as e:             # being written by someone else just now
        print("skipped %s/%s: %s" % (slug, name, e))
        return None
    return im.crop((0, HEAD, *im.size))


def baseline(lib):
    """Round one's own sheets are at the old scale; draw its models at the new one."""
    d = DEST / "baseline"
    if (d / "page.png").exists():
        return
    d.mkdir(exist_ok=True)
    lib.title, raw = name_of(BASE) + ", at the new scale", {}

    def made(n):
        if n not in raw:
            if n in ("scale-oblique", "scale-night"):
                raw["scale-oblique"], raw["scale-night"] = P.scale_oblique(lib)
            else:
                raw[n] = SHEETS[n][0](lib)
        return raw[n]
    for n in ("lineup", "silhouettes", "top", "tiers", "scene-iso", "scene-eye", "scene-foot", "scale-high", "scale-oblique", "scale-night"):
        P.save(P.headed(made(n), lib.title, SHEETS[n][1]), d / (n + ".png"))
    P.save(P.board(lib, made), d / "page.png")


def stacked(slugs, names, W, cols=1):
    """One row (or cell) per variant: its sheets side by side, one height."""
    cells = []
    for s in slugs:
        ims = [i for i in (sheet(s, n) for n in names) if i]
        if ims:
            k = (W - 16 * (len(ims) - 1)) / sum(i.width / i.height for i in ims)
            row = Image.new("RGB", (W, round(k)), BG)
            x = 0
            for i in ims:
                j = fit(i, round(k * i.width / i.height))
                row.paste(j, (x, 0))
                x += j.width + 16
            cells.append((s, row))
    if not cells:
        return None
    rows = [cells[i:i + cols] for i in range(0, len(cells), cols)]
    im = Image.new("RGB", (24 + cols * (W + 24), sum(max(c.height for _, c in r) + 76 for r in rows) + 16), BG)
    y = 16
    for r in rows:
        for i, (s, c) in enumerate(r):
            x = 24 + i * (W + 24)
            text(im, (x, y), name_of(s), 30, INK, width=W * .7)
            text(im, (x + W, y + 8), note(s), 20, SOFT, "ra")
            im.paste(c, (x, y + 46))
        y += max(c.height for _, c in r) + 76
    return im


def keys_of(lib):
    return [(k, sh) for g in lib.groups for k, sh, _ in g["models"] if k not in lib.missing]


def machines(libs, only=()):
    """One sheet per machine: that machine in every variant."""
    d = DEST / "by-machine"
    d.mkdir(parents=True, exist_ok=True)
    keys, studied = [], {}
    for s, lib in libs.items():
        for t, alts in lib.studies:                 # a study's designs also join their machine's sheet
            for lb, k in alts:
                base = P.base_of(k)
                if base and lib.has(k):
                    studied.setdefault(base, []).append((s, k, lb))
        for k, _ in keys_of(lib):
            if k not in keys and not any(k in [a for _, a in alts] for _, alts in lib.studies):
                keys.append(k)
    keys += [k for k in studied if k not in keys]
    keys = [k for k in HEROES if k in keys] + [k for k in keys if k not in HEROES]
    made = []
    for k in keys:
        if only and k not in only:
            continue
        t0, tiles = time.time(), []
        for s, lib in libs.items():
            if lib.has(k) and k not in lib.missing and (s, k) not in [x[:2] for x in studied.get(k, [])]:
                tiles.append((lib, k, name_of(s), note(s)))
        for s, sk, lb in studied.get(k, []):
            tiles.append((libs[s], sk, lb, "study: " + name_of(s)))
        n = len(tiles)
        ok = []
        for t in tiles:                             # one half-built variant must not stop the rest
            try:
                P.group(t[0], P.posed(t[0], t[1])[1])
                P.machine_iso(t[0], t[1])
                ok.append(t)
            except Exception as e:
                print("  left out %s of %s: %s: %s" % (t[1], t[0].slug, type(e).__name__, e))
        tiles, n = ok, len(ok)
        if not n:
            continue
        im = P.tile_grid(P.machine_tiles(tiles), 2 if n <= 2 else 3 if n <= 6 else 4 if n <= 12 else 5)
        P.save(P.headed(im, k.replace("-", " ").capitalize(), "The same machine in every variant, from the same angle, and as a player sees it. The grey figure is a player."), d / (k + ".png"))
        made.append(k)
        print("%-28s %2d variants  %.1fs" % (k, n, time.time() - t0), flush=True)
        for lib in libs.values():                   # keep memory flat over many variants
            lib.sprites.clear(), lib.crops.clear(), lib.meshes.clear()
            for r in [r for r in lib.tex if r.startswith("m")]:
                del lib.tex[r]
    if not only:
        for f in d.glob("*.png"):
            if f.stem not in made:
                f.unlink()


CSS = """
body{margin:0;background:#e6e7e8;color:#1c1e20;font:17px/1.5 system-ui,sans-serif}
main{max-width:1500px;margin:0 auto;padding:32px 24px 80px}
h1{font-size:30px;margin:0 0 8px}h2{font-size:27px;margin:48px 0 4px;padding-top:20px;border-top:3px solid #1c1e20}h3{font-size:22px;margin:0 0 4px}
p{max-width:75ch;margin:0 0 14px}nav a,.links a{display:inline-block;margin:0 18px 8px 0}
a{color:#174ea6}section{border-top:1px solid #b4b8bb;padding:24px 0 28px;margin-top:20px}h2+p+section,h2+section{border-top:0;margin-top:0}
img{display:block;width:100%;height:auto;background:#b6babd}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:18px;list-style:none;padding:0;margin:0 0 20px}
.grid a{display:block;text-decoration:none}.grid img{aspect-ratio:4/3;object-fit:contain}.grid span{display:block;padding:6px 0;text-decoration:underline}
a:focus-visible,summary:focus-visible{outline:3px solid #174ea6;outline-offset:2px}
details{margin-top:14px}summary{cursor:pointer}pre{white-space:pre-wrap;background:#f4f4f4;padding:16px;font-size:14px;max-width:100ch}
"""


def page(slugs):
    e = html.escape
    by = sorted((DEST / "by-machine").glob("*.png"), key=lambda f: (list(HEROES).index(f.stem) if f.stem in HEROES else 99, f.stem))
    have = [(f, t) for f, t in (("lineups", "Line-ups"), ("scenes", "Factory scenes"), ("feet", "At the foot of an assembler"), ("fields", "Large scale")) if (DEST / (f + ".png")).exists()]
    have += [(f.stem, f.stem.replace("-", " ").capitalize()) for f in sorted(DEST.glob("*.png")) if f.stem not in dict(have)]
    out = ["<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Heavy Plant variants</title><style>%s</style><main>" % CSS,
           "<h1>Heavy Plant variants</h1><p>The same machines, factory, cameras and light in every variant; only the art changes. One factory tile is two Minecraft blocks. "
           "The easiest way to choose is one machine at a time. Click any picture for full size.</p>"]
    if by:
        out += ["<h2>One machine at a time</h2><p>Each sheet shows one machine in every variant.</p><ul class=grid>"]
        out += ["<li><a href='by-machine/%s.png'><img loading=lazy src='thumbs/%s.png' alt=''><span>%s</span></a></li>" % (f.stem, f.stem, e(f.stem.replace("-", " ").capitalize())) for f in by]
        out += ["</ul>"]
    if have:
        out += ["<h2>All variants together</h2><p class=links>" + "".join("<a href='%s.png'>%s</a>" % h for h in have) + "</p>"]
    out += ["<h2>Variant by variant</h2><nav>"] + ["<a href='#%s'>%s</a>" % (e(s), e(name_of(s))) for s in slugs] + ["</nav>"]
    for k, lb, what in LEVELS:
        mine = [s for s in slugs if level(s) == k]
        if not mine:
            continue
        out += ["<h2>%s</h2><p>%s</p>" % (lb, what)]
        for s in mine:
            d, pitch = "../" + s, title(s)[1]
            out += ["<section id='%s'><h3>%s</h3><p>%s</p><p class=links>" % (e(s), e(name_of(s)), e(pitch))]
            out += ["<a href='%s/sheets/%s.png'>%s</a>" % (d, n, NAMES[n]) for n in SHEETS if (OUT / s / "sheets" / (n + ".png")).exists()]
            if s == BASE and (DEST / "baseline/page.png").exists():
                out += ["<a href='baseline/page.png'>The same models at the new scale</a>"]
            main_ = "study" if level(s) == "study" and (OUT / s / "sheets/study.png").exists() else "page"
            if (OUT / s / "sheets" / (main_ + ".png")).exists():
                out += ["</p><a href='%s/sheets/%s.png'><img loading=lazy src='%s/sheets/%s.png' alt='%s: %s'></a>" % (d, main_, d, main_, "Alternatives" if main_ == "study" else "Summary board", e(name_of(s)))]
            else:
                out += ["</p><p>No summary board yet.</p>"]
            for f, t in (("bible.md", "Style bible"), ("notes.md", "Working notes")):
                if (OUT / s / f).exists():
                    out += ["<details><summary>%s</summary><p><a href='%s/%s'>Open the file</a></p><pre>%s</pre></details>" % (t, d, f, e((OUT / s / f).read_text()))]
            out += ["</section>"]
    return "\n".join(out) + "</main></html>\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--machine", action="append", default=[])
    ap.add_argument("--index", action="store_true")
    a = ap.parse_args()
    found = [p.parent.name for p in OUT.glob("*/models") if (p / "palette.json").exists() and any(f.stem != "palette" for f in p.glob("*.json"))]
    slugs = a.slugs or [s for s in found if s not in ROUND_ONE | SAME and not s.startswith("_")]
    for s in slugs:
        if s not in found:
            raise SystemExit("%s has no models" % s)
    slugs = order({*slugs, BASE} if BASE in found else set(slugs))
    DEST.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if not a.index:
        libs = {}
        for s in slugs:
            try:
                libs[s] = P.load(s)
            except (Exception, SystemExit) as e:
                print("skipped %s: %s" % (s, e))
        if BASE in libs:
            baseline(libs[BASE])
        machines(libs, a.machine)
    if not a.index and not a.machine:
        for f, names, W, cols in (("lineups", ["lineup"], 3000, 1), ("scenes", ["scene-iso", "scene-eye"], 3200, 1), ("feet", ["scene-foot"], 1500, 2), ("fields", ["scale-high", "scale-oblique"], 1500, 2)):
            im = stacked([s for s in slugs if level(s) != "study"], names, W, cols)
            if im:
                P.save(P.headed(im, NAMES[names[0]], "Every variant, same view."), DEST / (f + ".png"))
    (DEST / "thumbs").mkdir(exist_ok=True)
    for f in (DEST / "by-machine").glob("*.png"):   # the first two variants' pictures stand for the sheet
        im = Image.open(f).convert("RGB")
        last = min(im.width, 24 + 2 * 824)
        im.crop((824 if last > 1000 else 0, HEAD + 80, last if last > 1000 else im.width, min(im.height, HEAD + 80 + 760))).resize((420, 390), Image.BOX).save(DEST / "thumbs" / f.name)
    (DEST / "index.html").write_text(page(slugs))
    print("%.0fs  %s\n%s" % (time.time() - t0, ", ".join(slugs), DEST / "index.html"))


if __name__ == "__main__":
    main()
