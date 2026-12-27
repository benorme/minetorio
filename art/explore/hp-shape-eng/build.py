#!/usr/bin/env python3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared2")]

import presses, furnaces, mining, science, chemical, lines    # noqa: E401,E402
from base import beacon, fluids, power, storage                  # noqa: E402
from kit.build import run                                        # noqa: E402
from palette import PALETTE                                      # noqa: E402
from painters import finish                                      # noqa: E402

MODULES = [lines, presses, furnaces, mining, science, chemical, power, storage, fluids, beacon]
run(HERE.name, PALETTE, MODULES, finish=finish)
