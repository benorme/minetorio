#!/usr/bin/env python3
"""Looks into a jar before it is given away. Ends with 1 if something is in it that must not be.

    scripts/look_into_jar.py <file.jar> [--before <the jar given away before>] [--original <data folder of Factorio>]

- The mod's first name stands only in the classes that read what was stored under it.
- No folder, user or name of a computer.
- Nothing of the original's: no file of it, no picture with the same pixels, no text of it. For that its own files are read, where
  there is a Factorio on this computer; nothing of them is shown but the place.
- Every file is of a kind that belongs in here, and the version is higher than the one before.
"""
import argparse
import getpass
import hashlib
import io
import json
import os
import re
import socket
import struct
import sys
import zipfile
from pathlib import Path

FORMER = "through" + "put"
# They read worlds, settings and guests from before the name changed, or speak of it to the player.
READERS = {"OldName", "BesideOld", "IdentifierMixin", "OldKeys", "VersionPayload"}
KINDS = {"class", "png", "json", "mcmeta", "vsh", "fsh", "lua", "MF", "dylib", "so", "dll"}
# Written so that try.sh, which looks for the same, does not find them here.
FOLDERS = re.compile(rb"/User[s]/[A-Za-z0-9]|/hom[e]/[a-z]|/privat[e]/(?:tmp|var)|/var/folder[s]|/runner/|[A-Z]:\\+Users\\|worktrees/", re.I)
DATA = ("~/Library/Application Support/Steam/steamapps/common/Factorio/factorio.app/Contents/data", "/Applications/factorio.app/Contents/data",
        "~/.steam/steam/steamapps/common/Factorio/data", "C:/Program Files (x86)/Steam/steamapps/common/Factorio/data")
# The compiler's own sources, as the one that built it names them. It is no folder of ours.
COMPILER = re.compile(rb"/privat[e]/tmp/rust-[\w-]+/rustc-")
# Texts shorter than this are single words and names, which are the same in every language of machines.
LONG = 24
# A single line of a program that calls Factorio is often the only way to say it. So many in a row are not.
ROW = 3

bad = []


def wrong(what, where):
    bad.append(what)
    print(f"WRONG  {what}: {', '.join(where[:12])}{f' and {len(where) - 12} more' if len(where) > 12 else ''}")


def constants(b):
    """The texts in a class file."""
    n, at, i = struct.unpack_from(">H", b, 8)[0], 10, 1
    while i < n:
        tag = b[at]
        if tag == 1:
            size = struct.unpack_from(">H", b, at + 1)[0]
            yield b[at + 3:at + 3 + size].decode("utf-8", "replace")
            at += 3 + size
        else:
            at += {3: 5, 4: 5, 5: 9, 6: 9, 7: 3, 8: 3, 9: 5, 10: 5, 11: 5, 12: 5, 15: 4, 16: 3, 17: 5, 18: 5, 19: 3, 20: 3}[tag]
            i += tag in (5, 6)
        i += 1


def leaves(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from leaves(v)
    elif isinstance(x, list):
        for v in x:
            yield from leaves(v)
    elif isinstance(x, str):
        yield x


def texts(name, b):
    if name.endswith(".class"):
        yield from constants(b)
    elif name.endswith((".json", ".mcmeta")):
        yield from leaves(json.loads(b))
    elif name.endswith(".lua"):
        yield from program(b.decode())


def program(s):
    """What a program says, and its lines in rows."""
    said = [re.sub(r"^\s*--+\s*", "-- ", x).strip() for x in s.splitlines()]
    said = [x for x in said if len(x) > 6]
    yield from (x for x in said if x.startswith("--"))
    yield from (" ".join(said[i:i + ROW]) for i in range(len(said) - ROW + 1))


def plain(s):
    return " ".join(s.split()).casefold()


def size_of_png(b):
    return struct.unpack(">II", b[16:24]) if b[:8] == b"\x89PNG\r\n\x1a\n" else None


def compare(files, data):
    """Files, pictures and texts of the original that are in the jar as well."""
    theirs = [Path(d) / f for d, _, names in os.walk(data) for f in names]
    sizes, pictures = {}, {}
    for n, b in files.items():
        if len(b) > 64:
            sizes.setdefault(len(b), []).append(n)
        if n.endswith(".png"):
            pictures.setdefault(size_of_png(b), []).append(n)
    sums = {n: hashlib.sha256(b).digest() for n, b in files.items()}
    same = [f"{n} = {p.relative_to(data)}" for p in theirs for n in sizes.get(p.stat().st_size, ()) if hashlib.sha256(p.read_bytes()).digest() == sums[n]]
    if same:
        wrong("a file of the original's", same)

    try:
        from PIL import Image
    except ImportError:
        print("       pictures not compared by their pixels: there is no PIL here")
    else:
        def pixels(b):
            return hashlib.sha256(Image.open(io.BytesIO(b)).convert("RGBA").tobytes()).digest()
        ours, same, looked = {}, [], 0
        for p in theirs:
            if p.suffix != ".png":
                continue
            with open(p, "rb") as f:
                size = size_of_png(f.read(24))
            for n in pictures.get(size, ()):
                if n not in ours:
                    ours[n] = pixels(files[n])
            if pictures.get(size):
                looked += 1
                theirs_now = pixels(p.read_bytes())
                same += [f"{n} = {p.relative_to(data)}" for n in pictures[size] if ours[n] == theirs_now]
        if same:
            wrong("a picture of the original's", same)
        print(f"       {looked} pictures of the original's have a size that one of ours has, {len(same)} are the same")

    said = {}
    for p in theirs:
        if p.suffix in (".lua", ".cfg", ".txt"):
            b = p.read_text(errors="replace")
            for s in program(b) if p.suffix == ".lua" else b.splitlines():
                s = s.split("=", 1)[1] if p.suffix == ".cfg" and "=" in s else s
                if len(s.strip()) >= LONG:
                    said.setdefault(plain(s), p)
    same = sorted({f"{n} ({plain(s)[:60]!r} in {said[plain(s)].relative_to(data)})" for n, b in files.items() for s in texts(n, b)
                   if len(s.strip()) >= LONG and plain(s) in said})
    if same:
        wrong("a text of the original's", same)
    print(f"       compared with {len(theirs)} files and {len(said)} texts of the original's")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("jar")
    a.add_argument("--before")
    a.add_argument("--original")
    a = a.parse_args()
    whole = Path(a.jar).read_bytes()
    with zipfile.ZipFile(io.BytesIO(whole)) as z:
        files = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
    kinds = {}
    for n in files:
        kinds.setdefault(n.rsplit(".", 1)[-1], []).append(n)
    print(f"{Path(a.jar).name}: {len(files)} files: " + ", ".join(f"{len(v)} {k}" for k, v in sorted(kinds.items(), key=lambda x: -len(x[1]))))

    about = json.loads(files["fabric.mod.json"])
    print(f"       {about['name']} ({about['id']}) {about['version']}, the core for " + ", ".join(sorted(n.split("/")[1] for n in files if n.startswith("natives/"))))
    if FORMER in about["id"] + about["name"].casefold():
        wrong("the mod has its first name", ["fabric.mod.json"])
    if not any(n.startswith("natives/") for n in files):
        wrong("no core", ["natives/"])
    strange = [n for k, v in kinds.items() if k not in KINDS for n in v]
    if strange:
        wrong("a kind of file that is not known here", strange)

    first = [n for n, b in files.items() if FORMER in n.casefold() or FORMER.encode() in b.lower()]
    readers = [n for n in first if n.endswith(".class") and n.rsplit("/", 1)[-1][:-6].split("$")[0] in READERS and FORMER not in n.casefold()]
    rest = [n for n in first if n not in readers]
    if rest:
        wrong("the first name", rest)
    print(f"       the first name stands in {len(readers)} classes that read it: " + ", ".join(sorted(n.rsplit("/", 1)[-1][:-6] for n in readers)))

    names = {s for s in (getpass.getuser(), socket.gethostname().split(".")[0]) if len(s) > 3 and s not in ("runner", "root")}
    who = re.compile(b"|".join([FOLDERS.pattern] + [re.escape(s.encode()) for s in sorted(names)]), re.I)
    # The packed bytes of a picture mean nothing; its own texts stand unpacked in front of them.
    places = [n for n, b in files.items() if who.search(re.sub(rb"IDAT.*", b"", b, flags=re.S) if n.endswith(".png") else COMPILER.sub(b"", b))]
    if places:
        wrong("a folder or a name of this computer", places)

    if a.before:
        with zipfile.ZipFile(a.before) as z:
            was = json.loads(z.read("fabric.mod.json"))["version"]
            old = {n.replace(FORMER, about["id"]) for n in z.namelist() if not n.endswith("/")}
        number = lambda v: [int(x) for x in re.findall(r"\d+", v)]
        if number(about["version"]) <= number(was):
            wrong("the version is not higher than the one before", [f"{was} and now {about['version']}"])
        gone = sorted(n for n in old - set(files) if not n.endswith(".class"))
        print(f"       before {was}: {len(set(files) - old)} files are new, {len(old - set(files))} gone" + (", of these no classes: " + ", ".join(gone[:20]) if gone else ""))

    data = next((Path(p).expanduser() for p in ([a.original] if a.original else DATA) if Path(p).expanduser().is_dir()), None)
    if data:
        compare(files, data)
    else:
        print("NOT LOOKED AT: whether something of the original's is in it, as there is no Factorio here")

    print(f"       sha256 {hashlib.sha256(whole).hexdigest()}, {len(whole)} bytes")
    print("WRONG, not to be given away" if bad else "GOOD")
    sys.exit(bool(bad))


main()
