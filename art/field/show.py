#!/usr/bin/env python3
"""Sheets of what was decided for the owner, for them to skim: one per part, every item numbered and named.

    python3 art/field/show.py art/review/sheet-30.json [--only picture]
    python3 art/field/show.py art/review/sheet-30.json --record        put its items in the register as `decided`

Draws local/art-review/<sheet>.jpg and copies it to the owner's Downloads, beside the sheets of approved designs. Models come
straight from the code. pictures.py says what each picture shows, scene.py how."""
import argparse
import json
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "explore/_shared2")]
import build                                        # noqa: E402
from pictures import PICTURES                       # noqa: E402
from scene import Lib, font                         # noqa: E402

ROOT = HERE.parents[1]
DEST, DOWNLOADS = ROOT / "local/art-review", Path.home() / "Downloads/Throughput art review"
WIDE = 3000
BG, INK, SOFT, LINE = (182, 186, 189), (28, 30, 32), (84, 88, 92), (158, 162, 165)      # as the sheets of approved designs


def text(im, xy, s, size=20, fill=INK, width=None):
    d, f = ImageDraw.Draw(im), font(size)
    while width and size > 9 and d.textlength(s, f) > width:
        size -= 1
        f = font(size)
    d.text(xy, s, fill, f)


def wrap(s, size, width):
    d, out = ImageDraw.Draw(Image.new("L", (1, 1))), [""]
    for w in s.split():
        t = (out[-1] + " " + w).strip()
        if d.textlength(t, font(size)) > width and out[-1]:
            out.append(w)
        else:
            out[-1] = t
    return out


# ---- the page ---------------------------------------------------------------------------
class Page:
    """Pictures and words from the top down, `WIDE` across."""

    def __init__(self):
        self.jobs, self.y = [], 60

    def words(self, x, s, size, fill=INK, width=None, dy=None):
        self.jobs.append(("text", x, self.y, s, size, fill, width))
        self.y += dy if dy is not None else round(size * 1.5)

    def rule(self):
        self.jobs.append(("rule", self.y))
        self.y += 22

    def pictures(self, row, top=0):
        """`row` is [(x, picture)], side by side."""
        for x, im in row:
            self.jobs.append(("pic", x, self.y + top, im))
        self.y += top + max(im.height for _, im in row)

    def image(self):
        out = Image.new("RGB", (WIDE, self.y + 60), BG)
        for j in self.jobs:
            if j[0] == "text":
                text(out, (j[1], j[2]), j[3], j[4], j[5], width=j[6])
            elif j[0] == "rule":
                ImageDraw.Draw(out).line((60, j[1], WIDE - 60, j[1]), LINE, 3)
            else:
                out.paste(j[3], (j[1], j[2]))
        return out


def grid(page, cards, across, gap=30, label=46):
    """Cards of [(number and name, caption, small print), picture] in rows, names above and big."""
    w = (WIDE - 120 - gap * (across - 1)) // across
    for i in range(0, len(cards), across):
        row = cards[i:i + across]
        lines = [wrap(c[0][1], 25, w) for c in row]
        for k, (words, _) in enumerate(row):
            x = 60 + k * (w + gap)
            y = page.y
            page.jobs.append(("text", x, y, words[0], label, INK, w))
            for n, s in enumerate(lines[k]):
                page.jobs.append(("text", x, y + label + 14 + 32 * n, s, 25, INK, w))
            if words[2]:
                page.jobs.append(("text", x, y + label + 14 + 32 * len(lines[k]), words[2], 22, SOFT, w))
        page.y += label + 20 + 32 * max(map(len, lines)) + 34 * any(c[0][2] for c in row)
        page.pictures([(60 + k * (w + gap), c[1]) for k, c in enumerate(row)])
        page.y += 44


def draw(job):
    name, args = job
    os.nice(5)
    return PICTURES[name](Lib(), **args)


def sheet(spec, only=None):
    jobs = [(n, a) for g in spec["groups"] for n, a in picture_jobs(g)]
    if only:
        jobs = [j for j in jobs if only in json.dumps(j)]
    with ProcessPoolExecutor(3) as pool:
        got = dict(zip([json.dumps(j) for j in jobs], pool.map(draw, jobs)))
    if only:
        return got
    page = Page()
    page.words(60, spec["title"], 64, dy=88)
    for s in wrap(spec["note"], 30, WIDE - 120):
        page.words(60, s, 30, SOFT, dy=42)
    page.y += 20
    for g in spec["groups"]:
        page.y += 30
        page.words(60, g["title"], 44, dy=60)
        page.rule()
        pics = [got[json.dumps(j)] for j in picture_jobs(g)]
        if g.get("items"):
            cards = [((("%d. %s" % (i["n"], i["name"])), i["note"], i.get("small", "")), im) for i, im in zip(g["items"], pics)]
            grid(page, cards, g.get("across", 3))
        else:
            for p, im in zip(g["pictures"], pics):
                for s in wrap(p["caption"], 30, WIDE - 120):
                    page.words(60, s, 30, dy=42)
                page.pictures([(60, im)], 6)
                page.y += 40
    return page.image()


def picture_jobs(g):
    """The pictures a group needs, as (name, arguments)."""
    if g.get("items"):
        w = (WIDE - 120 - 30 * (g.get("across", 3) - 1)) // g.get("across", 3)
        return [[g["draw"], {"key": i["key"], "w": w, **g.get("with", {}), **i.get("with", {})}] for i in g["items"]]
    return [[p["draw"], {"w": WIDE - 120, **p.get("with", {})}] for p in g["pictures"]]


def record(spec):
    """The register learns what each number was. Decided is not approved: only the owner approves, by number."""
    reg = json.loads(build.REGISTER.read_text())
    items = {i["n"]: (g, i) for g in spec["groups"] for i in g.get("items", ())}
    keys = {i["key"] for _, i in items.values()}
    if any(i["key"] in keys and i["status"] == "approved" for i in reg["items"]):
        sys.exit("one of these is approved already")
    reg["items"] = [i for i in reg["items"] if i["key"] not in keys]
    reg["shown"] = [i for i in reg["shown"] if i["n"] not in items]
    for n, (g, i) in sorted(items.items()):
        reg["items"].append({"key": i["key"], "family": spec["family"], "status": build.DECIDED, "design": build.DECIDED, "n": n, "sheet": spec["name"], "said": spec["said"]})
        reg["shown"].append({"n": n, "sheet": int(spec["name"].split("-")[1]), "slug": build.DECIDED, "key": i["key"]})
    reg["next_number"] = max(reg["next_number"], *(n + 1 for n in items))
    build.REGISTER.write_text(json.dumps(reg, indent=1, ensure_ascii=False) + "\n")
    print("%d items recorded, next number %d" % (len(items), reg["next_number"]))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("sheet")
    a.add_argument("--only", help="draw only the pictures whose job has this in it, into local/art-review/one-N.png")
    a.add_argument("--record", action="store_true")
    a.add_argument("--keep", action="store_true", help="do not copy to Downloads")
    a = a.parse_args()
    spec = json.loads(Path(a.sheet).read_text())
    if a.record:
        return record(spec)
    DEST.mkdir(parents=True, exist_ok=True)
    got = sheet(spec, a.only)
    if a.only:
        for i, im in enumerate(got.values()):
            im.save(DEST / ("one-%d.png" % i))
            print(DEST / ("one-%d.png" % i))
        return
    ns = [i["n"] for g in spec["groups"] for i in g.get("items", ())]
    f = DEST / ("Sheet %s - items %d to %d.jpg" % (spec["name"].split("-")[1], min(ns), max(ns)))
    got.save(f, quality=90)
    print(f, got.size)
    if not a.keep and DOWNLOADS.is_dir():
        shutil.copy2(f, DOWNLOADS)


if __name__ == "__main__":
    main()
