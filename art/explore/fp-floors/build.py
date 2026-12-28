#!/usr/bin/env python3
"""Build the five floors, then stand Field Plant's machines beside them.

    python3 art/explore/fp-floors/build.py

As `_task/build.py`, with two additions. Floors need finer steps than machines (a
machine's tone is a fifth brighter than the last, which on a hundred tiles is
gravel), so `floors.RAMPS` adds ramps of seventeen close tones. And beside each
model go its sheets: `<name>_sheet.png`, every tile of the floor, and
`<name>_edge.png`, its side face and edge strips.
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELD = HERE.parent / "bw-field"
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(FIELD), str(HERE.parent / "_shared2")]

from kit import Palette                                          # noqa: E402
from kit.build import run                                        # noqa: E402
from kit.heroes import OUT                                       # noqa: E402
import palette                                                   # noqa: E402
import ramps                                                     # noqa: E402

palette.PALETTE = Palette({**palette.make().roles, "floor": ramps.RAMPS})    # before painters takes it by name
from painters import finish                                      # noqa: E402
import floors                                                    # noqa: E402

out = OUT / HERE.name / "models"
run(HERE.name, palette.PALETTE, [floors], finish=finish)
floors.write_sheets(out)
mine = [m.name for m in floors.models()]
for f in sorted((OUT / "bw-field" / "models").iterdir()):         # Field Plant's own, wherever this task has none
    if f.name != "palette.json" and not any(f.name.startswith(n + ".") or f.name.startswith(n + "_") for n in mine):
        shutil.copyfile(f, out / f.name)
