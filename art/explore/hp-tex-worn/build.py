#!/usr/bin/env python3
"""Bake every model, or the ones named: python3 art/explore/<slug>/build.py [name ...]"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared")]

from kit.build import run           # noqa: E402
from palette import PALETTE         # noqa: E402
from painters import finish         # noqa: E402
from shapes import FAMILIES         # noqa: E402

run(HERE.name, PALETTE, FAMILIES, finish=finish)
