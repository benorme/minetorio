#!/usr/bin/env python3
"""Put the Black Works versions of round three side by side.

    python3 art/explore/_shared2/round3.py                  everything
    python3 art/explore/_shared2/round3.py bw-control ...   only these versions, finished or not
    python3 art/explore/_shared2/round3.py --machine lab    only that machine's sheet (repeatable)
    python3 art/explore/_shared2/round3.py --index          only the page

Writes local/art-directions/round3/; open its index.html. A version is a bw-*
folder whose models include everything its line-up lists; the rest are named on
the console and left out. Each version's own sheet comes from present.py.
"""
import argparse
import html
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import present as P                                              # noqa: E402
import version as V                                              # noqa: E402
from compare import CSS                                          # noqa: E402
from kit.heroes import OUT                                       # noqa: E402

DEST = OUT / "round3"
MACHINES = [k for k in V.CHANGED if k != "steel-furnace"]
EXTRA = ["steel-furnace"]                       # welcome, not required


def name_of(key):
    return V.NAMES.get(key, V.plain(key))


def versions(named=()):
    """{slug: library}, the control first. A half-built version is left out unless named."""
    found = sorted((p.parent.name for p in OUT.glob("bw-*/models")), key=lambda s: (s != "bw-control", s))
    for s in named:
        if not (OUT / s / "models").exists():
            raise SystemExit("%s has no models" % s)
    libs = {}
    for s in sorted(named, key=lambda s: (s != "bw-control", s)) or found:
        try:
            lib = P.load(s)
            gone = [k for k in dict.fromkeys(lib.absent + [k for k in MACHINES if not lib.has(k)])]
            if gone and not named:
                print("left out %s, not finished: no %s" % (s, ", ".join(gone[:6]) + (" and %d more" % (len(gone) - 6) if len(gone) > 6 else "")))
                continue
            for k in [k for g in lib.groups for k, *_ in g["models"]]:
                lib.texture(lib.model(k)["texture"])        # a file that cannot be read shows up here, not halfway through
            libs[s] = lib
        except (Exception, SystemExit) as e:
            print("left out %s: %s: %s" % (s, type(e).__name__, e))
    return libs


def forget(lib):
    """Keep memory flat over many versions."""
    lib.sprites.clear(), lib.crops.clear(), lib.kept.clear()
    for r in [r for r in lib.tex if ":" in r]:
        del lib.tex[r]


def overview(libs):
    bands = []
    for n, (s, lib) in enumerate(libs.items()):
        t = time.time()
        page = V.Page()
        if n == 0:
            page.words("Black Works, round three: every version", V.TITLE, 1.3)
            page.words("The control first, then the variations. Each has its line-up, all at one scale, and the same yard and train. "
                       "Every version also has a much larger sheet of its own.", 32, width=2500)
        page.rule(lib.title, size=72)
        page.y -= 20
        card = V.card_of(lib)
        if card["tag"]:
            page.words(card["tag"], 38, 1.5)
        for c in card["changes"] or [lib.pitch]:
            page.words(c, V.BODY, 1.4)
        page.y += 30
        page.row([(V.lineup(lib, k=2), "")], after=0)
        if P.has_yard(lib):
            pics = [V.tidy(P.scene_yard(lib))]
            if V.have(lib, "locomotive"):
                pics.append(V.yard_view(lib, "Train on rails", 1600, 900))
            page.row(list(zip(V.across(pics) if len(pics) > 1 else [V.scaled(pics[0], V.FULL)], ["The yard", "Train on rails"])), after=20)
        bands.append(page.draw())
        forget(lib), lib.meshes.clear()
        print("overview: %-16s %.1fs" % (s, time.time() - t), flush=True)
    im = V.down(bands)
    P.save(im, DEST / "overview.png")
    V.save_jpg(im, DEST / "overview.jpg")


def machine_sheet(libs, key):
    t = time.time()
    specs = [(lib, key, lib.title, str(V.card_of(lib)["captions"].get(key) or "")) for lib in libs.values() if V.have(lib, key)]
    if not specs:
        return
    n = len(specs)
    page = V.Page(w=3600)
    page.words(name_of(key), V.TITLE, 1.3)
    page.words("In every version, at one scale and from the same two places. The grey figure is a player.", 36, 1.4)
    page.y += 40
    page.row([(V.panels(specs, 3600 - 2 * V.M, n if n <= 3 else 3 if n in (5, 6) else 4, .75, same=True, name_size=48, cap=34), "")], after=0)
    P.save(page.draw(), DEST / "changed" / (key + ".png"))
    print("%-24s %d versions  %.1fs" % (key, n, time.time() - t), flush=True)


def index(slugs):
    e, name = html.escape, {s: P.title(s) for s in slugs}
    out = ["<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Black Works, round three</title><style>%s</style><main>" % CSS,
           "<h1>Black Works, round three</h1><p>Click any picture for full size.</p>",
           "<h2>One sheet per version</h2><p>Every machine, the changed ones large, and all of it in the world.</p><nav>"]
    out += ["<a href='#%s'>%s</a>" % (s, e(name[s][0])) for s in slugs] + ["</nav>"]
    out += ["<h2>One machine at a time</h2><p>Each changed machine in every version, side by side.</p><p class=links>"]
    out += ["<a href='changed/%s.png'>%s</a>" % (k, e(name_of(k))) for k in V.CHANGED if (DEST / "changed" / (k + ".png")).exists()] + ["</p>"]
    if (DEST / "overview.jpg").exists():
        out += ["<h2>All versions on one sheet</h2><p class=links><a href='overview.png'>Overview</a> <a href='overview.jpg'>Overview, smaller file</a></p>"]
    out += ["<h2>The versions</h2>"]
    for s in slugs:
        d = "../%s/sheets/" % s
        out += ["<section id='%s'><h3>%s</h3><p>%s</p>" % (s, e(name[s][0]), e(name[s][1]))]
        if (OUT / s / "sheets/version.jpg").exists():
            out += ["<p class=links><a href='%sversion.png'>Full quality</a></p><a href='%sversion.jpg'><img loading=lazy src='%sversion.jpg' alt='%s: the version sheet'></a>" % (d, d, d, e(name[s][0]))]
        else:
            out += ["<p>Its sheet has not been drawn yet.</p>"]
            print("no version sheet yet: python3 art/explore/_shared2/present.py %s version" % s)
        out += ["</section>"]
    (DEST / "index.html").write_text("\n".join(out) + "</main></html>\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--machine", action="append", default=[], choices=V.CHANGED)
    ap.add_argument("--index", action="store_true")
    a = ap.parse_args()
    (DEST / "changed").mkdir(parents=True, exist_ok=True)
    libs = versions(a.slugs)
    if not libs:
        raise SystemExit("no finished version yet; name one or more to draw them as they are")
    if not a.index:
        for k in a.machine or MACHINES + EXTRA:
            machine_sheet(libs, k)
            for lib in libs.values():
                forget(lib)
        if not a.machine:
            overview(libs)
    index(list(libs))
    print("%s\n%s" % (", ".join(libs), DEST / "index.html"))


if __name__ == "__main__":
    main()
