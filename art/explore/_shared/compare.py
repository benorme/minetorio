#!/usr/bin/env python3
"""Put every presented direction side by side.

    python3 art/explore/_shared/compare.py [slug ...]

With no slugs: every direction that has sheets, in alphabetical order (folders
starting with "_" are used only if there is nothing else). Writes
local/art-directions/compare/, whose index.html is the page to open.
"""
import html
import sys
from pathlib import Path
from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit.heroes import OUT, title                               # noqa: E402
from present import BG, HEAD, INK, SHEETS, text                  # noqa: E402

DEST = OUT / "compare"
NAMES = {"lineup": "Line-up", "silhouettes": "Silhouettes", "top": "From above", "tiers": "Tiers", "scene-iso": "Factory", "scene-eye": "Eye level",
         "scale-high": "Large scale, above", "scale-oblique": "Large scale, angled", "scale-night": "Large scale, night", "palette": "Palette"}


def sheet(slug, name):
    """A sheet without its heading strip."""
    im = Image.open(OUT / slug / "sheets" / (name + ".png")).convert("RGB")
    return im.crop((0, HEAD, *im.size))


def grid(slugs, cell, cols, label=40):
    """Lay out one picture per direction, each under its title."""
    ims = [cell(s) for s in slugs]
    w, h = max(i.width for i in ims), max(i.height for i in ims) + label + 16
    out = Image.new("RGB", (w * cols + 24 * (cols + 1), h * -(-len(ims) // cols) + 16), BG)
    for k, (s, im) in enumerate(zip(slugs, ims)):
        x, y = 24 + k % cols * (w + 24), 16 + k // cols * h
        text(out, (x, y), title(s)[0], 28, INK, width=w)
        out.paste(im, (x, y + label))
    return out


def half(im):
    return im.resize((im.width // 2, im.height // 2), Image.BOX)


def scenes(s):
    a, b = sheet(s, "scene-iso"), sheet(s, "scene-eye")
    a, b = a.resize((round(a.width * 900 / a.height), 900), Image.BOX), b.resize((1600, 900), Image.BOX)
    out = Image.new("RGB", (a.width + 24 + b.width, 900), BG)
    out.paste(a, (0, 0)), out.paste(b, (a.width + 24, 0))
    return out


CSS = """
body{margin:0;background:#e6e7e8;color:#1c1e20;font:17px/1.5 system-ui,sans-serif}
main{max-width:1500px;margin:0 auto;padding:32px 24px 80px}
h1{font-size:30px;margin:0 0 8px}h2{font-size:26px;margin:0 0 4px}
p{max-width:75ch;margin:0 0 14px}nav a,.links a{display:inline-block;margin:0 18px 8px 0}
a{color:#174ea6}section{border-top:2px solid #b4b8bb;padding:28px 0 36px;margin-top:28px}
img{display:block;width:100%;height:auto;background:#b6babd}
a:focus-visible,summary:focus-visible{outline:3px solid #174ea6;outline-offset:2px}
details{margin-top:14px}summary{cursor:pointer}pre{white-space:pre-wrap;background:#f4f4f4;padding:16px;font-size:14px;max-width:100ch}
"""


def page(slugs):
    e = html.escape
    out = ["<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Art directions</title><style>%s</style><main>" % CSS,
           "<h1>Art directions</h1><p>The same machines, the same factory, the same cameras and light; only the art changes. Click any picture for full size.</p><nav>"]
    out += ["<a href='#%s'>%s</a>" % (e(s), e(title(s)[0])) for s in slugs]
    out += ["</nav><p class=links>Side by side: <a href=lineups.png>line-ups</a><a href=silhouettes.png>silhouettes</a><a href=scenes.png>factory scenes</a><a href=scale.png>large scale</a></p>"]
    for s in slugs:
        name, pitch = title(s)
        d = "../" + s
        out += ["<section id='%s'><h2>%s</h2><p>%s</p><p class=links>" % (e(s), e(name), e(pitch))]
        out += ["<a href='%s/sheets/%s.png'>%s</a>" % (d, n, NAMES[n]) for n in SHEETS if (OUT / s / "sheets" / (n + ".png")).exists()]
        out += ["</p><a href='%s/sheets/page.png'><img loading=lazy src='%s/sheets/page.png' alt='Summary board: %s'></a>" % (d, d, e(name))]
        f = OUT / s / "bible.md"
        if f.exists():
            out += ["<details><summary>Style bible</summary><p><a href='%s/bible.md'>Open the file</a></p><pre>%s</pre></details>" % (d, e(f.read_text()))]
        out += ["</section>"]
    return "\n".join(out) + "</main></html>\n"


def main():
    slugs = sys.argv[1:] or sorted(p.parent.parent.name for p in OUT.glob("*/sheets/page.png"))
    if not sys.argv[1:]:
        slugs = [s for s in slugs if not s.startswith("_")] or slugs
    if not slugs:
        raise SystemExit("nothing presented yet")
    DEST.mkdir(parents=True, exist_ok=True)
    for name, im in (("lineups", lambda: grid(slugs, lambda s: sheet(s, "lineup"), 1)),
                     ("silhouettes", lambda: grid(slugs, lambda s: sheet(s, "silhouettes"), 1)),
                     ("scenes", lambda: grid(slugs, scenes, 1)),
                     ("scale", lambda: grid(slugs, lambda s: half(sheet(s, "scale-high")), min(3, len(slugs))))):
        im().save(DEST / (name + ".png"), compress_level=3)
    (DEST / "index.html").write_text(page(slugs))
    print("%s\n%s" % (", ".join(slugs), DEST / "index.html"))


if __name__ == "__main__":
    main()
