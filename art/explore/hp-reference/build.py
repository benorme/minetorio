#!/usr/bin/env python3
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared2")]

from kit.build import run                                        # noqa: E402
from palette import PALETTE                                      # noqa: E402
from painters import finish                                      # noqa: E402

FAMILIES = "conveyors handlers assemblers furnaces mining science chemical power storage wall fluids beacon steam rail defence robots".split()
run(HERE.name, PALETTE, [importlib.import_module(f) for f in FAMILIES if (HERE / (f + ".py")).exists()], finish=finish)
