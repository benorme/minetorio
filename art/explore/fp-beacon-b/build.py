#!/usr/bin/env python3
"""Build this task's models in Field Plant's paints and method, then stand Field
Plant's other machines beside them so that the presenter's scenes can be drawn.

    python3 art/explore/<slug>/build.py            everything this task defines
    python3 art/explore/<slug>/build.py beacon     only that model

Every other .py file in this folder is a model module with a `models()` function
(do not name one palette, painters or shapes). A module may add base colours with
`PAINTS = {"name": "#rrggbb"}` (also METALS, EARTH); each becomes a seven-tone ramp.
"""
import importlib
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELD = HERE.parent / "bw-field"                  # Field Plant: palette.py, painters.py, shapes.py
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(FIELD), str(HERE.parent / "_shared2")]

from kit.build import run                                        # noqa: E402
from kit.heroes import OUT                                       # noqa: E402
import palette                                                   # noqa: E402
from painters import finish                                      # noqa: E402

mods = [importlib.import_module(p.stem) for p in sorted(HERE.glob("*.py")) if p.name != "build.py"]
extra = {k: {} for k in ("PAINTS", "METALS", "EARTH")}
for m in mods:
    for k in extra:
        extra[k].update(getattr(m, k, {}))
pal = palette.make(extra["PAINTS"], extra["METALS"], extra["EARTH"]) if any(extra.values()) else palette.PALETTE
run(HERE.name, pal, mods, finish=finish)

mine = [m.name for mod in mods for m in mod.models()]
out = OUT / HERE.name / "models"
for f in sorted((OUT / "bw-field" / "models").iterdir()):         # Field Plant's own, wherever this task has none
    if f.name != "palette.json" and not any(f.name.startswith(n + ".") or f.name.startswith(n + "_") for n in mine):
        shutil.copyfile(f, out / f.name)
