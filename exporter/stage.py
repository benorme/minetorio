#!/usr/bin/env python3
"""Prepare the isolated mod folder: mod-list.json and the exporter's config."""
import argparse
import json
import re
import sys
import zipfile
import zlib
from pathlib import Path


def save_mods(path):
    """Names of the mods recorded at the start of a save's level data."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        entry = next((n for n in names if n.endswith("/level.dat0")), None) or next(
            (n for n in names if n.endswith("/level-init.dat")), None)
        if entry is None:
            sys.exit(f"stage: {path} does not look like a save")
        head = z.read(entry)
    try:
        head = zlib.decompressobj().decompress(head, 65536)
    except zlib.error:
        head = head[:65536]
    # Entry: length-prefixed name, three version numbers (one byte each, or
    # 0xff and two more), four checksum bytes. The first is always "base".
    number = rb"(?:[\x00-\xfe]|\xff..)"
    item = re.compile(rb"([\x01-\xfe])([A-Za-z0-9_ -]+)", re.S)
    tail = re.compile(number * 3 + rb".{4}", re.S)
    start = -1
    while True:
        start = head.find(b"\x04base", start + 1)
        if start < 0:
            return None
        found, at = [], start
        while m := item.match(head, at):
            size = m[1][0]
            name = head[at + 1:at + 1 + size]
            if not re.fullmatch(rb"[A-Za-z0-9_ -]+", name):
                break
            t = tail.match(head, at + 1 + size)
            if not t:
                break
            found.append(name.decode())
            at = t.end()
        # The entry count is the byte just before the list.
        if found and head[start - 1] == len(found):
            return found


def lua(value):
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{k} = {lua(v)}" for k, v in value.items()) + " }"
    if isinstance(value, list):
        return "{ " + ", ".join(map(lua, value)) + " }"
    return json.dumps(value)


def parse_target(text):
    if text == "robots":
        return {"robots": True}
    head, _, rest = text.partition(":")
    try:
        numbers = [int(n) for n in rest.split(",")]
    except ValueError:
        sys.exit(f"stage: cannot read --trace {text!r}")
    if head == "units":
        return {"units": numbers}
    if len(numbers) != 4 or numbers[0] >= numbers[2] or numbers[1] >= numbers[3]:
        sys.exit("stage: a trace box is surface:x0,y0,x1,y1 with x0 < x1 and y0 < y1")
    return {"surface": head, "box": numbers}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", type=Path, required=True)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--mods", type=Path, required=True)
    ap.add_argument("--trace", default="")
    ap.add_argument("--charted", action="store_true")
    ap.add_argument("--ticks", type=int, default=600)
    ap.add_argument("--every", type=int, default=1)
    a = ap.parse_args()

    infos = [json.loads(p.read_text()) for p in a.data.glob("*/info.json")]
    built_in = {i["name"]: i for i in infos if i["name"] != "core"}
    used = save_mods(a.save)
    if used is None:
        print("stage: could not read the save's mod list, enabling every built-in mod")
        used = list(built_in)
    foreign = [m for m in used if m not in built_in]
    if foreign:
        sys.exit("stage: the save uses mods that are not part of the game: " + ", ".join(foreign))

    # A built-in mod may have gained a dependency since the save was written.
    enabled, queue = set(), list(used)
    while queue:
        name = queue.pop()
        if name in enabled or name not in built_in:
            continue
        enabled.add(name)
        for dep in built_in[name].get("dependencies", []):
            m = re.match(r"\s*(\+|~|\?|\(\?\)|!)?\s*([A-Za-z0-9_-]+)", dep)
            if m and m[1] in (None, "+", "~"):
                queue.append(m[2])

    mods = [{"name": n, "enabled": n in enabled} for n in sorted(built_in)]
    mods.append({"name": "throughput-exporter", "enabled": True})
    (a.mods / "mod-list.json").write_text(json.dumps({"mods": mods}, indent=2) + "\n")

    config = {"mode": "charted" if a.charted else "export", "out": "throughput"}
    if a.trace:
        if a.ticks < 0 or a.every < 1:
            sys.exit("stage: --ticks must be >= 0 and --every >= 1")
        config.update(mode="trace", ticks=a.ticks, every=a.every, **parse_target(a.trace))
    (a.mods / "throughput-exporter" / "config.lua").write_text(f"return {lua(config)}\n")
    print("stage: mods " + ", ".join(sorted(enabled)))


if __name__ == "__main__":
    main()
