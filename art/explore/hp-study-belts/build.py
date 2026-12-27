#!/usr/bin/env python3
"""Bake the belt study: four designs, four tiers, belt + underground + splitter.
    python3 art/explore/hp-study-belts/build.py [model ...]"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared")]

from types import SimpleNamespace                                # noqa: E402
from kit.build import run                                        # noqa: E402
from designs import DESIGNS                                      # noqa: E402
from frame import TIERS, splitter, straight, underground         # noqa: E402
from palette import PALETTE                                      # noqa: E402


def models():
    for D in DESIGNS:
        for t, pre in TIERS.items():
            for fn, base in ((straight, "transport-belt"), (underground, "underground-belt"), (splitter, "splitter")):
                yield fn(D(t), "%s-%s%s" % (D.key, pre, base))


if __name__ == "__main__":
    run(HERE.name, PALETTE, [SimpleNamespace(models=models)])
