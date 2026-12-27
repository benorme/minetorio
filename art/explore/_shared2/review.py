#!/usr/bin/env python3
"""A numbered review sheet: the owner approves designs one by one.

    python3 art/explore/_shared2/review.py art/review/sheet-01.json

The file lists the items: {"name": "sheet-01", "title": "...", "note": "...", "across": 3,
"items": [{"n": 1, "slug": "bw-field", "key": "transport-belt", "name": "Transport belt", "note": "..."}]}.
Each item is drawn large from the south-east and from a player's eyes beside the grey
player figure, under its number. `n` may be a number or a letter (A, B, C for choices).
Writes local/art-review/<name>.png and .jpg.
"""
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import present as P                                              # noqa: E402
import version as V                                              # noqa: E402
from kit.heroes import OUT, ROOT                                 # noqa: E402
from present import BG, INK, SOFT                                # noqa: E402

DEST = ROOT / "local/art-review"


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    libs = {}

    def lib(slug):
        if slug not in libs:
            libs[slug] = P.load(slug)
        return libs[slug]
    items = [(lib(i["slug"]), i["key"], "%s.  %s" % (i["n"], i.get("name") or V.plain(i["key"])), i.get("note", "")) for i in spec["items"]]
    body = V.panels(items, most=spec.get("across", 3), same=bool(spec.get("same")), name_size=56, cap=30)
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


if __name__ == "__main__":
    main()
