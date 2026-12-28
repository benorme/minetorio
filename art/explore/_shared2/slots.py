"""Only so many renders at once on this machine.

Importing `render` takes one of SLOTS places and keeps it until the process
ends. With dozens of agents drawing at the same time, a queue finishes every
picture sooner than all of them fighting for ten cores. After PATIENCE seconds
a process goes ahead without a place, so a script that starts another can never
lock up. TP_NO_SLOT=1 skips the queue.
"""
import fcntl
import os
import random
import time
from pathlib import Path

SLOTS, PATIENCE = 7, 90
_held = None


def take():
    global _held
    if _held or os.environ.get("TP_NO_SLOT"):
        return
    root = Path(__file__).resolve().parents[3] / "local/.render-slots"
    root.mkdir(parents=True, exist_ok=True)
    end = time.time() + PATIENCE
    while time.time() < end:
        for i in random.sample(range(SLOTS), SLOTS):
            f = open(root / str(i), "w")
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                _held = f
                os.environ["TP_NO_SLOT"] = "1"          # children run inside this place
                return
            except OSError:
                f.close()
        time.sleep(.3 + random.random() * .4)
