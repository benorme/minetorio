#!/usr/bin/env python3
"""Two-tone: hp-base2x with another palette. Shapes and painters are the base's own,
imported untouched; only palette.py and scheme.py (which paint goes on which face) here differ."""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "hp-base2x"), str(HERE.parent / "_shared")]

from kit.build import run           # noqa: E402
from painters import finish         # noqa: E402
from shapes import FAMILIES         # noqa: E402


def own(name):
    spec = importlib.util.spec_from_file_location("own_" + name, HERE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


run(HERE.name, own("palette").PALETTE, FAMILIES, finish=own("scheme").after(finish))
