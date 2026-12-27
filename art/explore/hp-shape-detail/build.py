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

NAMES = ["logistics", "handlers", "assemblers", "furnaces", "mining", "science", "chemical", "wall", "rest"]
run(HERE.name, PALETTE, [importlib.import_module(n) for n in NAMES if (HERE / (n + ".py")).exists()], finish=finish)
