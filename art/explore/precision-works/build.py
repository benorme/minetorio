#!/usr/bin/env python3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared")]

import logistics, machines, utility                              # noqa: E401,E402
from kit.build import run                                        # noqa: E402
from palette import PALETTE                                      # noqa: E402

class _Deep:
    """Every model takes a two-tone contact shadow: reveals read as depth."""
    def __init__(self, mod):
        self.mod = mod

    def models(self):
        out = self.mod.models()
        for m in out:
            m.contact = 2
        return out


run(HERE.name, PALETTE, [_Deep(logistics), _Deep(machines), _Deep(utility)])
