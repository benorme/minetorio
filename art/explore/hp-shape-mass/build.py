#!/usr/bin/env python3
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared")]

from kit.build import run                                        # noqa: E402
from palette import PALETTE                                      # noqa: E402
from painters import finish                                      # noqa: E402

MODULES = ["conveyors", "handlers", "assemblers", "furnaces", "mining", "science", "chemical", "wall", "utility"]
run(HERE.name, PALETTE, [importlib.import_module(m) for m in MODULES if (HERE / (m + ".py")).exists()], finish=finish)
