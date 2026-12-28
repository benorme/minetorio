#!/usr/bin/env python3
"""Every approved design as one PNG each, in a flat folder.

    nice python3 art/explore/_shared2/export_png.py                          all approved items, to Downloads
    nice python3 art/explore/_shared2/export_png.py --to local/x lab beacon  only these, somewhere else
    nice python3 art/explore/_shared2/export_png.py --not cargo-wagon        all but these

Reads art/review/items.json for what is approved and which folder holds it, and the
review sheets for the shapes it was shown in, then draws the sheets' large view with the
sheets' own code (version.posed, render.iso): no text, a soft shadow in place of the
tile plate. Each item is drawn at the largest whole scale that fits, so its pixels stay
square-edged; only what is too large for scale 3 uses quarter steps, drawn at four times
the size and averaged down. Never writes over a file: if a name is taken, nothing is drawn.
"""
import argparse
import io
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path
from PIL import Image, ImageChops, ImageFilter

sys.dont_write_bytecode = True
os.environ["TP_NO_SLOT"] = "1"                                  # its own limit is WORKERS
sys.path.insert(0, str(Path(__file__).resolve().parent))
import present as P                                              # noqa: E402
import render as R                                              # noqa: E402
import version as V                                              # noqa: E402
from kit.heroes import OUT, ROOT                                 # noqa: E402

TO = Path.home() / "Downloads" / "Throughput approved designs"
SIZE, MARGIN, WORKERS = 1600, 100, 3
SHOWN = {"rocket-turret": {"aim": .3}}                          # turned as on its review sheet, where the built pose has changed since
SHADE, BROAD, TIGHT = (64, 68, 74), .42, .5                    # shadow colour; how dark under a thing, and where it touches


def approved():
    """[(key, design folder, shapes or None)] as the register and the sheets have them."""
    reg, shapes = json.loads((ROOT / "art/review/items.json").read_text()), {}
    for f in sorted((ROOT / "art/review").glob("sheet-*.json")):
        s = json.loads(f.read_text())
        for g in s.get("groups") or [s]:
            shapes.update({(i["n"], i["slug"], i["key"]): i.get("shapes") for i in g["items"]})
    return [(i["key"], i["design"], shapes.get((i.get("n"), i["design"], i["key"]))) for i in reg["items"] if i["status"] == "approved"]


def name(key):
    s = key.replace("-", " ")
    return s[0].upper() + s[1:] + ".png"


def scene(lib, key, shapes):
    size, items = V.posed(lib, key, shapes)
    if key == "locomotive":                                     # as on the sheets: nose towards the viewer
        items = [(n, at, 4, s, p) for n, at, _, s, p in items]
    return [(n, at, d, s, SHOWN.get(n, p)) for n, at, d, s, p in items]


def shadow(lib, items, qs, k, at):
    """How dark the ground is, 0 to 255, over the whole picture. `at` is where the world's origin falls."""
    s, pad = max(1, round(k / 3)), 24                           # map pixels to a unit
    c, _, x, y = R.render(lib, R.top(s), qs)
    whole = Image.new("L", (c.width + 2 * pad * s, c.height + 2 * pad * s))
    whole.paste(P.mask_of(c), (pad * s, pad * s))
    x0, y0 = x - pad * s, y - pad * s
    touch = Image.new("L", whole.size)
    for n, a, d, sh, pose in items:                             # what stands on the ground, from the corner-darkening grid
        low = lib.low.get((n, sh, tuple(sorted(pose.items())) if pose else None))
        if low:
            low = low.rotate(-22.5 * d, expand=True)
            low = low.resize((low.width * s, low.height * s), Image.BILINEAR)
            box = (a[0] * 16 - 16) * s - x0, (a[1] * 16 - 16) * s - y0
            spot = Image.new("L", whole.size)
            spot.paste(low, box)
            touch = ImageChops.lighter(touch, spot)
    r = s * 11 / k                                              # the same softness on the finished picture at every scale
    whole = whole.filter(ImageFilter.GaussianBlur(r)).point(lambda v: v * BROAD)
    touch = touch.filter(ImageFilter.GaussianBlur(r / 2)).point(lambda v: v * TIGHT)
    dark = ImageChops.add(whole, touch)
    # picture pixel -> ground -> map pixel
    a, b, (ox, oy) = s / (4 * k), s / (2 * k), at
    return dark.transform((SIZE, SIZE), Image.AFFINE, (a, b, -a * ox - b * oy - x0, -a, b, a * ox - b * oy - y0), Image.BILINEAR)


def picture(key, slug, shapes=None):
    lib = P.load(slug)
    if key in lib.missing or not lib.has(key):
        raise ValueError("no built model for %s in %s" % (key, slug))
    items = scene(lib, key, shapes)
    qs = P.group(lib, items)
    flat = [((p[0], 0, p[2]), (u[0], 0, u[2]), (v[0], 0, v[2]), *r) for p, u, v, *r in qs]
    a, b = R.bounds(R.iso(1), qs), R.bounds(R.iso(1), flat)     # the thing, and its shadow
    cx, cy = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2               # the thing in the middle, its shadow wherever that falls
    fit = (SIZE / 2 - MARGIN) / max(abs(v - c) for box in (a, b) for v, c in zip(box, (cx, cy, cx, cy)))
    k, n = (int(fit), 1) if fit >= 3 else (int(fit * 4) / 4, 4)
    at = round(SIZE / 2 - cx * k), round(SIZE / 2 - cy * k)
    im = Image.composite(Image.new("RGB", (SIZE, SIZE), SHADE), Image.new("RGB", (SIZE, SIZE), P.BG), shadow(lib, items, qs, k, at))
    c = R.Canvas(SIZE * n, SIZE * n).quads(lib, R.iso(int(k * n)).to(at[0] * n, at[1] * n), qs).settle().col
    top = c.convert("RGB")
    if n > 1:                                                   # average colour only over what was drawn
        m = P.mask_of(c)
        top = Image.composite(top, im.resize(top.size, Image.NEAREST), m).reduce(n)
        im = top
    else:
        im.paste(top, (0, 0), P.mask_of(c))
    return im, k


def one(key, slug, shapes, to):
    t = time.time()
    im, k = picture(key, slug, shapes)
    data = io.BytesIO()
    im.save(data, "PNG", optimize=False, compress_level=6)
    with open(Path(to) / name(key), "xb") as f:                 # fails if the name is taken
        f.write(data.getvalue())
    return "%-28s %-24s scale %-5g %.1fs" % (key, slug, k, time.time() - t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("keys", nargs="*")
    ap.add_argument("--to", type=Path, default=TO)
    ap.add_argument("--not", dest="skip", action="append", default=[])
    a = ap.parse_args()
    todo = [t for t in approved() if t[0] not in a.skip and (not a.keys or t[0] in a.keys)]
    unknown = set(a.keys) - {t[0] for t in todo}
    taken = [name(t[0]) for t in todo if (a.to / name(t[0])).exists()]
    if unknown or taken:
        raise SystemExit("not approved: %s\nalready there, nothing drawn: %s" % (sorted(unknown), taken))
    a.to.mkdir(parents=True, exist_ok=True)
    weight = lambda t: -(OUT / t[1] / "models" / (t[0] + ".json")).stat().st_size       # noqa: E731
    bad = 0
    with ProcessPoolExecutor(min(WORKERS, len(todo)), mp_context=get_context("spawn")) as pool:
        jobs = {pool.submit(one, *t, a.to): t for t in sorted(todo, key=weight)}
        for j in as_completed(jobs):
            try:
                print(j.result(), flush=True)
            except Exception as e:
                bad += 1
                print("FAILED", jobs[j][0], repr(e), flush=True)
    print("%d drawn, %d failed, in %s" % (len(todo) - bad, bad, a.to))
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
