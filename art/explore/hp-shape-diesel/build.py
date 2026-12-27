#!/usr/bin/env python3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared2"), str(HERE.parent / "hp-base2x")]

import assemblers, chemical, furnaces, logistics, mining, science  # noqa: E402,E401
from shapes import beacon, fluids, power, storage                 # noqa: E402
from kit.build import run                                        # noqa: E402
from palette import PALETTE                                      # noqa: E402
from diesel import finish                                        # noqa: E402

run(HERE.name, PALETTE, [logistics, assemblers, furnaces, mining, science, chemical, power, storage, fluids, beacon], finish=finish)
