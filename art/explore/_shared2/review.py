#!/usr/bin/env python3
"""Numbered review sheets: the owner approves designs one by one.

    python3 art/explore/_shared2/review.py art/review/sheet-01.json          draw a sheet again
    python3 art/explore/_shared2/review.py new "Title" [group ...]           the next sheet

A group is `@Heading` or `@same Heading` followed by items `slug:key[:Label]`. A key may
name the shapes to stand side by side, as `underground-belt[0,1]` for entry and exit.
`&slug:key[:Label]` is the other half of a pair: it takes the number of the item in the
same place in the group before. `+file:Caption` after a group's items adds a picture the agent drew, full width.
`@same` is for several designs of one machine: equal panels, one scale, one camera.
`new` takes the next sheet number and the next item numbers from art/review/items.json
(numbers run on from sheet to sheet and are never reused), writes art/review/sheet-NN.json,
draws it into local/art-review/, copies the JPEG to the owner's Downloads, and records in
items.json what each number was. Captions come from each design's card.json.
"""
import json
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
os.environ["TP_NO_SLOT"] = "1"                                  # the owner is waiting for these
sys.path.insert(0, str(Path(__file__).resolve().parent))
import present as P                                              # noqa: E402
import version as V                                              # noqa: E402
from kit.heroes import OUT, ROOT                                 # noqa: E402
from present import BG, INK, SOFT                                # noqa: E402

DEST, REG = ROOT / "local/art-review", ROOT / "art/review"
DOWNLOADS = Path.home() / "Downloads" / "Throughput art review"
LIBS = {}


SHAPES, _posed = {}, V.posed                                     # (model folder, key): shapes to show


def posed(lb, key, shapes=None):
    return _posed(lb, key, shapes or SHAPES.get((id(lb), key)))


V.posed = posed


def lib(slug):
    if slug not in LIBS:
        LIBS[slug] = P.load(slug)
    return LIBS[slug]


def section(g, across):
    """One group of a sheet with its pictures under it. Needs nothing from the other groups."""
    for i in g["items"]:
        if i.get("shapes"):
            SHAPES[id(lib(i["slug"])), i["key"]] = i["shapes"]
    items = [(lib(i["slug"]), i["key"], "%s.  %s" % (i["n"], i.get("name") or V.plain(i["key"])), i.get("note", "")) for i in g["items"]]
    body = V.panels(items, most=g.get("across", across), same=bool(g.get("same")), name_size=56, cap=30)
    for pic in g.get("pictures", []):
        im = Image.open(ROOT / pic["file"]).convert("RGB")
        k = min(1, V.FULL / im.width, 1500 / im.height)
        im = im if k == 1 else im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        row = Image.new("RGB", (V.FULL, im.height + 70), BG)
        V.text(row, (0, 8), pic["caption"], 34, INK)
        row.paste(im, ((V.FULL - im.width) // 2, 64))
        body = V.down([body, row], 20)
    if g.get("title"):
        head = Image.new("RGB", (V.FULL, 96), BG)
        V.text(head, (0, 14), g["title"], V.SECTION, INK)
        ImageDraw.Draw(head).line((0, 88, V.FULL, 88), SOFT, 2)
        body = V.down([head, body], 24)
    return body


def draw(spec):
    groups = spec.get("groups") or [{"title": "", "same": bool(spec.get("same")), "items": spec["items"]}]
    across = spec.get("across", 3)
    if len(groups) > 1:                                          # the owner is waiting: draw the groups side by side
        with ProcessPoolExecutor(min(3, len(groups)), mp_context=get_context("spawn")) as pool:
            parts = list(pool.map(section, groups, [across] * len(groups)))
    else:
        parts = [section(groups[0], across)]
    body = V.down(parts, 70)
    notes = V.wrap(spec.get("note", ""), V.BODY, V.FULL)
    top = 60 + 110 + len(notes) * 44 + 50
    page = Image.new("RGB", (V.W, top + body.height + 60), BG)
    V.text(page, (V.M, 60), spec["title"], V.TITLE, INK)
    for j, s in enumerate(notes):
        V.text(page, (V.M, 60 + 118 + j * 44), s, V.BODY, SOFT)
    ImageDraw.Draw(page).line((V.M, top - 24, V.W - V.M, top - 24), INK, 4)
    page.paste(body, (V.M, top))
    DEST.mkdir(parents=True, exist_ok=True)
    f = DEST / (spec["name"] + ".png")
    P.save(page, f)
    V.save_jpg(page, f.with_suffix(".jpg"))
    print(f, page.size)
    return f.with_suffix(".jpg")


def card(slug):
    f = OUT / slug / "card.json"
    try:
        return json.loads(f.read_text()) if f.exists() else {}
    except ValueError:
        return {}


def new(title, args):
    reg = json.loads((REG / "items.json").read_text())
    n = first = reg["next_number"]
    sheet = len(list(REG.glob("sheet-*.json"))) + 1
    groups, by_key = [], {i["key"]: i for i in reg["items"]}
    for a in args:
        if a.startswith("@"):
            same = a.startswith("@same ")
            groups.append({"title": a[6:] if same else a[1:].strip(), "same": same, "items": []})
            continue
        if a.startswith("+"):
            file, _, caption = a[1:].partition(":")
            groups[-1].setdefault("pictures", []).append({"file": file, "caption": caption})
            continue
        pair = a.startswith("&")
        slug, key, *label = a.lstrip("&").split(":", 2)
        key, _, sh = key.partition("[")
        shapes = [int(v) for v in sh.rstrip("]").split(",")] if sh else None
        c = card(slug)
        if not groups:
            groups.append({"title": "", "same": False, "items": []})
        one = (c.get("items") or {}).get(key) or {}             # a task that drew several items keeps a card entry for each
        one = one if isinstance(one, dict) else {"caption": one}
        num = groups[-2]["items"][len(groups[-1]["items"])]["n"] if pair else n
        groups[-1]["items"].append({"n": num, "slug": slug, "key": key, "name": (label[0] if label else one.get("name") or c.get("name") or V.plain(key)),
                                    "note": str(one.get("caption") or c.get("caption") or ""), **({"shapes": shapes} if shapes else {})})
        reg.setdefault("shown", []).append({"n": num, "sheet": sheet, "slug": slug, "key": key})
        it = by_key.get(key)
        if it and it["status"] in ("drawing", "redo"):
            it.update(status="review", n=num, sheet="sheet-%02d" % sheet, design=slug)
        elif it and it["status"] == "choices":
            it.setdefault("numbers", []).append(num)
        n += not pair
    name = "sheet-%02d" % sheet
    spec = {"name": name, "title": "%s (items %d to %d)" % (title, first, n - 1) if n - first > 1 else "%s (item %d)" % (title, first),
            "note": "Each is shown large, then as a player standing beside it sees it. Answer by number: yes, or what to change.", "groups": groups}
    (REG / (name + ".json")).write_text(json.dumps(spec, indent=1) + "\n")
    reg["next_number"] = n
    (REG / "items.json").write_text(json.dumps(reg, indent=1) + "\n")
    jpg = draw(spec)
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    to = DOWNLOADS / ("Sheet %02d - items %d to %d.jpg" % (sheet, first, n - 1))
    shutil.copyfile(jpg, to)
    print(to)


if __name__ == "__main__":
    if sys.argv[1] == "new":
        new(sys.argv[2], sys.argv[3:])
    else:
        draw(json.loads(Path(sys.argv[1]).read_text()))
