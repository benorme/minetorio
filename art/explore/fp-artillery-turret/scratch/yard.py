"""Scratch: stand the gun in Field Plant's yard and beside the gun turret and a wall."""
import sys, json
from pathlib import Path
R0 = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(R0 / "_shared2"))
import layout as L, render as R, present as P
print([n for n in dir(P) if not n.startswith('_')])
