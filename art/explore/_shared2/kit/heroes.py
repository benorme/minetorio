"""The hero set, once, for build, check and present. Order is the brief's."""
import re
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "art/explore/BRIEF.md").exists())
OUT = ROOT / "local/art-directions"
DUMP = ROOT / "local/factorio-run/data/script-output/data-raw-dump.json"

BELT, MASK = (0, 1), tuple(range(16))
# key: (footprint, shape codes that must exist, quad budget for one shape)
HEROES = {
    "transport-belt": ((1, 1), BELT, 60),
    "express-transport-belt": ((1, 1), (0,), 60),
    "inserter": ((1, 1), (0,), 150),
    "fast-inserter": ((1, 1), (0,), 150),
    "assembling-machine-1": ((3, 3), (0,), 600),
    "assembling-machine-2": ((3, 3), (0,), 600),
    "assembling-machine-3": ((3, 3), (0,), 600),
    "stone-furnace": ((2, 2), (0,), 350),
    "electric-furnace": ((3, 3), (0,), 600),
    "electric-mining-drill": ((3, 3), (0,), 600),
    "lab": ((3, 3), (0,), 600),
    "chemical-plant": ((3, 3), (0,), 600),
    "small-electric-pole": ((1, 1), (0,), 60),
    "substation": ((2, 2), (0,), 350),
    "steel-chest": ((1, 1), (0,), 80),
    "stone-wall": ((1, 1), MASK, 70),
    "pipe": ((1, 1), MASK, 60),
    "storage-tank": ((3, 3), (0,), 600),
    "beacon": ((3, 3), (0,), 600),
}


def title(slug):
    """(title, one-sentence pitch) from the first lines of the bible."""
    f = OUT / slug / "bible.md"
    if not f.exists():
        return slug, ""
    name, para = None, []
    for ln in f.read_text().splitlines()[:60]:
        ln = ln.strip()
        if ln.startswith("#"):
            if para:
                break
            if name is None:
                name = ln.lstrip("# ").strip()
        elif ln and not set(ln) <= set("-=*_|"):
            para.append(ln)
        elif para:
            break
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", re.sub(r"^[>\-*\d.\s]+", "", " ".join(para)))
    text = re.sub(r"[*_`]+", "", text)
    m = re.match(r"(.{25,}?[.!?])(\s|$)", text)
    text = m.group(1) if m else text
    return name or slug, text if len(text) <= 320 else text[:317].rsplit(" ", 1)[0] + "..."
