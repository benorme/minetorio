#!/usr/bin/env python3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared")]

import belts, inserters, assemblers, furnaces, machines, power, infra      # noqa: E401,E402
from kit.build import run                                        # noqa: E402
from palette import PALETTE                                      # noqa: E402
from wear import finish                                          # noqa: E402

run(HERE.name, PALETTE, [belts, inserters, assemblers, furnaces, machines, power, infra], finish=finish)
