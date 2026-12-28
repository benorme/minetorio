"""What the owner approved is not recorded anew in passing: build.py, icon.py and effects.py ask here before they write a record."""
import json
from pathlib import Path

REGISTER = Path(__file__).resolve().parents[2] / "art/review/items.json"


def approved(prefix=""):
    """The keys that the owner approved, without their prefix (`icon/`, `effect/`); those without one if there is none."""
    keys = [i["key"] for i in json.loads(REGISTER.read_text())["items"] if i["status"] == "approved"]
    return {k[len(prefix):] for k in keys if (k.startswith(prefix) if prefix else "/" not in k)}


def kept(now, said, mine, named):
    """Which of `now` may not take the place of what `said` has, {name: hash} both: a record in `mine` changes only by its own name."""
    return sorted(k for k in now if k in mine and k in said and said[k] != now[k] and k not in named)


def refuse(names, tool):
    """What to say about them; nothing was written."""
    return ("the owner approved %s, and this would record something else. Nothing was recorded.\nIf they said yes to the change: %s --replace %s"
            % (", ".join(names), tool, " ".join(names)))
