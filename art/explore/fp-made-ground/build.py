#!/usr/bin/env python3
"""Build this task's models in Field Plant's paints and method, then stand Field
Plant's other machines beside them so that the presenter's scenes can be drawn.

    python3 art/explore/<slug>/build.py            everything this task defines
    python3 art/explore/<slug>/build.py beacon     only that model

Every other .py file in this folder is a model module with a `models()` function
(do not name one palette, painters or shapes). To add base colours Field Plant lacks,
put a `paints.json` beside this file: {"PAINTS": {"name": "#rrggbb"}, "METALS": {}, "EARTH": {}}.
Each becomes a seven-tone ramp that Field Plant's painters know by name.
"""
import importlib
import json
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

extra = json.loads((HERE / "paints.json").read_text()) if (HERE / "paints.json").exists() else {}
if any(extra.values()):                           # before painters is imported: it takes PALETTE by name
    palette.PAINTS.update(extra.get("PAINTS", {}))
    palette.METALS.update(extra.get("METALS", {}))
    palette.EARTH.update(extra.get("EARTH", {}))
    palette.PALETTE = palette.make()
    # FINE: ground has to be calm, so its colours are ramps of nine near tones, seven per cent apart
    roles = {**palette.PALETTE.roles, "ground": {k: palette.ramp(v, .02, .15, [1.075 ** (i - 4) for i in range(9)]) for k, v in extra["FINE"].items()}}
    palette.PALETTE = type(palette.PALETTE)(roles)
from painters import finish                                      # noqa: E402

mods = [importlib.import_module(p.stem) for p in sorted(HERE.glob("*.py")) if p.name != "build.py"]
run(HERE.name, palette.PALETTE, mods, finish=finish)

mine = [m.name for mod in mods for m in mod.models()]
import ground                                                    # noqa: E402
ground.write_sheets(OUT / HERE.name / "tiles")                   # the 8 by 8 tile sheets the game picks from
out = OUT / HERE.name / "models"
for f in sorted((OUT / "bw-field" / "models").iterdir()):         # Field Plant's own, wherever this task has none
    if f.name != "palette.json" and not any(f.name.startswith(n + ".") or f.name.startswith(n + "_") for n in mine):
        shutil.copyfile(f, out / f.name)
