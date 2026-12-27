"""Bake a direction's models and write them where present.py looks."""
import json
import sys
import time
from .heroes import HEROES, OUT
from .model import image


def run(slug, palette, modules, finish=None):
    """`modules` each have `models()`, returning a list of Model. Names on the
    command line build only those. `finish` is the direction's own wear pass."""
    out = OUT / slug / "models"
    out.mkdir(parents=True, exist_ok=True)
    want, t0, seen = set(sys.argv[1:]), time.time(), set()
    (out / "palette.json").write_text(json.dumps(palette.roles, indent=1) + "\n")
    for m in (m for mod in modules for m in mod.models()):
        if m.name in seen:
            raise SystemExit(m.name + ": defined twice")
        seen.add(m.name)
        if want and m.name not in want:
            continue
        try:
            m.bake(palette, finish)
        except Exception as e:
            e.add_note("while baking " + m.name)
            raise
        j = m.to_json()
        for old in [*out.glob(m.name + ".*"), out / (m.name + "_e.png"), *(f for k in ("straight", "curve_w", "curve_e", *m.strips) for f in out.glob("%s_%s*.png" % (m.name, k)))]:
            old.unlink(missing_ok=True)
        (out / (m.name + ".json")).write_text(m.dumps())
        image(m.sheet).save(out / (m.name + ".png"))
        if "emissive" in j:
            image(m.sheet, True).save(out / (m.name + "_e.png"))
        for k, s in m.strip_sheets.items():
            image(s).save(out / ("%s_%s.png" % (m.name, k)))
            if "emissive" in j["strips"][k]:
                image(s, True).save(out / ("%s_%s_e.png" % (m.name, k)))
        print("%-24s %4d quads  %4dx%-4d%s" % (m.name, sum(len(b["faces"]) for p in j["parts"] for b in p["boxes"]), m.sheet.w, m.sheet.h, "  32 px" if m.res == 32 else ""))
    if not want:                                    # a model that is no longer defined goes away
        for f in out.glob("*.json"):
            if f.stem != "palette" and f.stem not in seen:
                f.unlink()
    unknown = want - seen
    if unknown:
        raise SystemExit("no such model: " + ", ".join(sorted(unknown)))
    missing = [k for k in HEROES if k not in seen]
    print("built in %.1fs -> %s" % (time.time() - t0, out) + ("\nstill to do: " + ", ".join(missing) if missing else ""))
