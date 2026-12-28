#!/usr/bin/env python3
"""The parts of verify.sh that read logs and sources. Not meant to be run by hand.

Commands that judge something write "STATUS<tab>detail" to a file named by the caller.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict
from pathlib import Path


def verdict(out, status, detail):
    Path(out).write_text("%s\t%s\n" % (status, " ".join(detail.split())))


def some(names, limit=8):
    return ", ".join(names[:limit]) + (" and %d more" % (len(names) - limit) if len(names) > limit else "")


# ---- Rust tests ------------------------------------------------------------

def tests(build, out):
    """Follows `cargo test` on stdin; `build` is the JSON of `--no-run`, which names each binary's crate."""
    owner = {}
    for line in open(build):
        if not line.startswith("{"):
            continue
        m = json.loads(line)
        if m.get("executable") and m.get("profile", {}).get("test"):
            owner[os.path.basename(m["executable"])] = Path(m["manifest_path"]).parent.name
    crates = OrderedDict()
    failing, broken = [], []
    crate = label = None  # what runs now, until its result line

    def ended_badly():
        if label:
            broken.append("%s %s" % (crate, label))
            print("  %-12s %-28s NO RESULT" % (crate, label), flush=True)

    for line in sys.stdin:
        run = re.match(r"\s+Running (.+) \((.+)\)$", line)
        doc = re.match(r"\s+Doc-tests (\S+)", line)
        if run or doc:
            ended_badly()
            if run:
                crate, label = owner.get(os.path.basename(run[2]), "?"), run[1].replace("unittests ", "")
            else:
                crate, label = doc[1].replace("_", "-"), "doc-tests"
            crates.setdefault(crate, [0, 0, 0])
            continue
        bad = re.match(r"test (.+?)(?: - should panic)? \.\.\. FAILED", line)
        if bad:
            failing.append("%s::%s" % (crate, bad[1]))
        r = re.match(r"test result: \S+ (\d+) passed; (\d+) failed; (\d+) ignored", line)
        if r and crate:
            n = [int(x) for x in r.groups()]
            crates[crate] = [a + b for a, b in zip(crates[crate], n)]
            if sum(n):
                print("  %-12s %-28s %4d passed %3d failed" % (crate, label, n[0], n[1]), flush=True)
            label = None
    ended_badly()

    print("\n  %-12s %6s %6s %7s" % ("crate", "passed", "failed", "ignored"))
    for name, n in crates.items():
        print("  %-12s %6d %6d %7d" % (name, *n))
    print(flush=True)
    passed, failed, ignored = (sum(n[i] for n in crates.values()) for i in range(3))
    detail = "%d passed, %d failed, %d ignored in %d crates" % (passed, failed, ignored, len(crates))
    if failing:
        detail += ": " + some(failing)
        print("  failing:\n    " + "\n    ".join(failing) + "\n", flush=True)
    if broken:
        detail += "; died before the end: " + some(broken)
    if not passed + failed:
        detail += "; no test ran"
    verdict(out, "FAIL" if failed or broken or not passed else "PASS", detail)


# ---- determinism rules -----------------------------------------------------

# Everything else under crates/ counts as part of the simulation.
NOT_SIM = {"tp-cli", "tp-ffi", "tp-import"}
CLOCK_FILES = {"timing.rs"}
# Prototype and tuning modules may keep floats; so may any `...Proto` struct.
FLOAT_FILES = {"proto.rs", "tune.rs", "tuning.rs", "rules.rs"}
# Float fields looked at and found not to be sim state. (file, struct, field)
REVIEWED = {
    ("tp-sim/src/build.rs", "CraftProgress", "done"): "input of the builder",
    ("tp-sim/src/build.rs", "WorldBuilder", "drills"): "input of the builder",
    ("tp-sim/src/rail_build.rs", "TrainSetup", "speed"): "input of the builder",
    ("tp-sim/src/rail_build.rs", "Restore", "speed"): "input of the builder",
    ("tp-sim/src/world.rs", "World", "suns"): "scratch, worked out again each tick",
}
LIBM = "sin|cos|tan|sin_cos|asin|acos|atan|atan2|sinh|cosh|tanh|asinh|acosh|atanh|exp|exp2|exp_m1|ln|ln_1p|log|log2|log10|powf|powi|cbrt|hypot"
SIMPLE = [
    ("unsafe", re.compile(r"\bunsafe\b"), set()),
    ("mul_add", re.compile(r"\bmul_add\b"), set()),
    ("libm function", re.compile(r"(?:\.|\bf(?:32|64)::)(?:%s)\s*\(" % LIBM), set()),
    ("clock", re.compile(r"\bInstant::now\b|\bSystemTime\b"), CLOCK_FILES),
]
WALK = r"iter|iter_mut|into_iter|keys|into_keys|values|values_mut|into_values|drain"
TOKEN = re.compile(
    r"//[^\n]*|/\*.*?\*/"
    r"|\bb?r(#*)\".*?\"\1"
    r"|\"(?:\\.|[^\"\\])*\""
    r"|'(?:\\(?:x..|u\{[^}]*\}|.)|[^'\\\n])'", re.S)


def blank(text):
    return re.sub(r"[^\n]", " ", text)


def closing(text, at):
    """Index after the bracket matching the one at `at`."""
    pair = {"{": "}", "(": ")"}
    depth = 0
    for i in range(at, len(text)):
        depth += (text[i] == text[at]) - (text[i] == pair[text[at]])
        if depth == 0:
            return i + 1
    return len(text)


def code_only(text):
    """Source without comments, literals and test items, lines kept; and the test modules in files of their own."""
    text = TOKEN.sub(lambda m: blank(m[0]), text)
    outside = []
    attr = re.compile(r"#\[cfg\((?:test|all\(test\b[^\]]*)\)\]|#\[test\]")
    at = 0
    while True:
        m = attr.search(text, at)
        if not m:
            return text, outside
        ends = re.compile(r"[{;]").search(text, m.end())
        end = len(text) if not ends else ends.end() if ends[0] == ";" else closing(text, ends.start())
        named = re.search(r"\bmod\s+(\w+)\s*;$", text[m.end():end])
        if named:
            outside.append(named[1])
        text = text[:m.start()] + blank(text[m.start():end]) + text[end:]
        at = end


def sources(crate):
    files = {p: code_only(p.read_text()) for p in sorted((crate / "src").rglob("*.rs"))}
    skip = set()
    for p, (_, mods) in files.items():
        base = p.parent if p.stem in ("lib", "main", "mod") else p.parent / p.stem
        for m in mods:
            skip |= {q for q in files if q == base / (m + ".rs") or base / m in q.parents}
    return {p: text for p, (text, _) in files.items() if p not in skip}


def hash_names(text):
    """Names of variables and fields that are hash maps or sets: all, and those other files can see."""
    kinds = {"HashMap", "HashSet"} | set(re.findall(r"\btype\s+(\w+)[^=;]*=[^;]*\bHash(?:Map|Set)\b", text))
    kind = r"(?:%s)\b" % "|".join(sorted(kinds))
    # `name: HashMap<`, `name: &mut std::collections::HashMap<`, `let name = HashMap::`
    typed = re.compile(r"(pub(?:\([^)]*\))?\s+)?\b(\w+)\s*:\s*&?\s*(?:'\w+\s+)?(?:mut\s+)?(?:\w+::)*" + kind)
    made = re.compile(r"\blet\s+(?:mut\s+)?(\w+)\s*=\s*(?:\w+::)*" + kind)
    every = {m[2] for m in typed.finditer(text)} | set(made.findall(text))
    return every, {m[2] for m in typed.finditer(text) if m[1]}


def float_fields(text):
    for m in re.finditer(r"\bstruct\s+(\w+)[^;{(]*([{(])", text):
        end = closing(text, m.start(2))
        body = text[m.end():end - 1]
        if m[2] == "(":
            if re.search(r"\bf(32|64)\b", body):
                yield m.start(), m[1], "0"
            continue
        for f in re.finditer(r"\b(\w+)\s*:\s*(?!:)([^:].*?)(?=,\s*(?:#\[[^\]]*\]\s*)*(?:pub\b[^:]*?\s)?\w+\s*:|\Z)", body, re.S):
            if re.search(r"\bf(32|64)\b", f[2]):
                yield m.end() + f.start(), m[1], f[1]


def rules(root, out):
    root = Path(root)
    hits, reviewed, count = [], [], 0
    crates = [c for c in sorted((root / "crates").iterdir()) if (c / "src").is_dir() and c.name not in NOT_SIM]
    for crate in crates:
        files = sources(crate)
        count += len(files)
        names = {p: hash_names(t) for p, t in files.items()}
        shared = set().union(*(s for _, s in names.values()))
        for p, text in files.items():
            original = p.read_text().split("\n")

            def hit(at, what):
                n = text.count("\n", 0, at)
                hits.append("%s:%d: %s: %s" % (p.relative_to(root), n + 1, what, original[n].strip()[:120]))

            for what, pattern, allowed in SIMPLE:
                if p.name not in allowed:
                    for m in pattern.finditer(text):
                        hit(m.start(), what)
            maps = names[p][0] | shared
            if maps:
                name = r"\b(?:%s)" % "|".join(sorted(maps))
                walked = re.compile(name + r"\s*\.\s*(?:%s)\s*\(" % WALK +
                                    r"|\bfor\b[^{;]*?\bin\s+&?\s*(?:mut\s+)?(?:\w+\.)*" + name + r"\s*\{")
                for m in walked.finditer(text):
                    hit(m.start(), "walks a hash map")
            if p.name not in FLOAT_FILES:
                for at, struct, field in float_fields(text):
                    key = (p.relative_to(root / "crates").as_posix(), struct, field)
                    if key in REVIEWED:
                        reviewed.append("reviewed: %s %s.%s, %s" % (*key, REVIEWED[key]))
                    elif not struct.endswith("Proto"):
                        hit(at, "float kept in %s.%s" % (struct, field))
    if not count:
        raise SystemExit("Error: no sim sources under %s" % root)
    print("\n".join(hits + reviewed))
    detail = "%d hits in %d files of %d sim crates" % (len(hits), count, len(crates))
    if hits:
        detail += ": " + some([":".join(h.split(":")[:3]) for h in hits], 4)
    if reviewed:
        detail += " (%d reviewed float fields left out)" % len(reviewed)
    verdict(out, "WARN" if hits else "PASS", detail)


# ---- the real save ---------------------------------------------------------

def manifest(folder):
    try:
        m = json.loads((Path(folder) / "manifest.json").read_text())
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError):
        return {}


def bundle(root):
    """Prints the export of the newest format the reader supports; exit 1 and a reason if there is none."""
    root = Path(root)
    reader = (root / "crates/tp-import/src/bundle.rs").read_text()
    known = {k: int(v) for k, v in re.findall(r"const (FORMAT\w*): \w+ = (\d+);", reader)}
    if "FORMAT" not in known:
        print("cannot tell which formats the reader supports; use --bundle")
        raise SystemExit(1)
    low, high = known["FORMAT"], known.get("FORMAT_NEWEST", known["FORMAT"])
    found, others = [], []
    for p in sorted((root / "local/export").glob("*/manifest.json")):
        m = manifest(p.parent)
        if m.get("mode") != "export":
            continue
        fits = isinstance(m.get("format"), int) and low <= m["format"] <= high
        (found if fits else others).append((m.get("format"), p.stat().st_mtime, str(p.parent)))
    if not found:
        print("no export of format %d to %d under local/export" % (low, high) +
              ("; unsupported: " + some([Path(o[2]).name for o in others]) if others else ""))
        raise SystemExit(1)
    print(max(found)[2])


def number(text, title):
    m = re.search(r"^%s: (\d+)" % re.escape(title), text, re.M)
    return int(m[1]) if m else None


def last_words(text):
    lines = [l for l in text.splitlines() if l.strip()]
    said = [l for l in lines if l.startswith("tp-cli ") or "panicked at" in l]
    return (said or lines or ["no output"])[-1][:160]


def imported(code, log, out):
    text = Path(log).read_text()
    titles = ["live entities", "inert entities", "refused entities", "belt items spilled", "references ignored"]
    n = [number(text, t) for t in titles]
    if code != "0" or None in n:
        return verdict(out, "FAIL", "exit code %s: %s" % (code, last_words(text)))
    detail = "%d live, %d inert, %d refused; %d belt items spilled, %d references ignored" % tuple(n)
    joints = number(text, "open fluid joints")
    if joints is not None:
        detail += ", %d open fluid joints" % joints
    verdict(out, "WARN" if any(n[2:]) else "PASS", detail)


def check_world(code, log, out):
    text = Path(log).read_text()
    good = re.findall(r"^ok    (.+)", text, re.M)
    bad = re.findall(r"^FAIL  (.+)", text, re.M)
    if code != "0" and not bad or not good + bad:
        return verdict(out, "FAIL", "exit code %s: %s" % (code, last_words(text)))
    table = text.partition(" subject\n")[2].partition("\n\n")[0]
    rows = re.findall(r"^ *(\d+) +(\d+)  (\S.*)$", table, re.M)
    off = [(int(d), s) for _, d, s in rows if int(d)]
    detail = "%d of %d checks hold" % (len(good), len(good + bad))
    if bad:
        detail += "; not: " + "; ".join(b[:200] for b in bad)
    detail += "; %d of %d values differ from the bundle" % (sum(d for d, _ in off), sum(int(a) + int(b) for a, b, _ in rows))
    if off:
        detail += " (%s)" % some(["%s %d" % (s, d) for d, s in sorted(off, reverse=True)], 3)
    verdict(out, "FAIL" if bad or code != "0" else "PASS", detail)


def bench(code, log, out, before):
    text = Path(log).read_text()
    m = re.search(r"^whole tick +([\d.]+) +([\d.]+)", text, re.M)
    if code != "0" or not m:
        return verdict(out, "FAIL", "exit code %s: %s" % (code, last_words(text)))
    load, cores = max(float(before), os.getloadavg()[0]), os.cpu_count() or 1
    busy = load > cores / 2
    detail = "whole tick best %s ms, median %s ms; load average %.1f on %d cores" % (m[1], m[2], load, cores)
    verdict(out, "WARN" if busy else "PASS", detail + (", UNRELIABLE: machine busy" if busy else ""))


# ---- Java ------------------------------------------------------------------

def java(code, folder, start, out):
    since = Path(start).stat().st_mtime
    passed, failing, skipped = 0, [], 0
    files = [f for f in sorted(Path(folder).glob("TEST-*.xml")) if f.stat().st_mtime >= since - 1]
    for f in files:
        suite = ET.parse(f).getroot()
        name = suite.get("name").rpartition(".")[2]
        cases = suite.findall("testcase")
        bad = [c.get("name") for c in cases if c.find("failure") is not None or c.find("error") is not None]
        left = sum(c.find("skipped") is not None for c in cases)
        print("  %-24s %4d passed %3d failed %3d skipped" % (name, len(cases) - len(bad) - left, len(bad), left))
        passed += len(cases) - len(bad) - left
        skipped += left
        failing += ["%s.%s" % (name, b) for b in bad]
    detail = "%d passed, %d failed, %d skipped in %d classes" % (passed, len(failing), skipped, len(files))
    if failing:
        detail += ": " + some(failing)
    elif code != "0" or not passed:
        detail = "gradle exited with %s without a failing test, see java.log; %s" % (code, detail)
    verdict(out, "PASS" if code == "0" and passed and not failing else "FAIL", detail)


COMMANDS = {
    "tests": tests, "rules": rules, "bundle": bundle, "import": imported, "check-world": check_world,
    "bench": bench, "java": java,
    "format": lambda folder: print("format %s" % manifest(folder).get("format", "unknown")),
    "load": lambda: print("%.2f" % os.getloadavg()[0]),
}

if __name__ == "__main__":
    COMMANDS[sys.argv[1]](*sys.argv[2:])
