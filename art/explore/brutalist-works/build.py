#!/usr/bin/env python3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared")]

import logistics, machines, plant                                # noqa: E401,E402
from kit.build import run                                        # noqa: E402
from painters import finish                                      # noqa: E402
from palette import PALETTE                                      # noqa: E402

run(HERE.name, PALETTE, [logistics, machines, plant], finish=finish)
