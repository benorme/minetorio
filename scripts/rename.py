#!/usr/bin/env python3
"""The mod's first name becomes Minetorio, in every file of a commit and in the paths.

    scripts/rename.py now <commit>          prints a new commit on top of it in which everything has the new name
    scripts/rename.py join <branch>         takes a branch that still has the old name into the one that is checked out here
    scripts/rename.py list <commit>         what stands where: seen by players, kept in worlds and settings, only ours

The same files always give the same files, whatever was done to them before. So work can go on under the old name, and whoever
gives out a version renames it last. `join` renames the branch, and the commit where it parted, and compares these: a line that
only got the new name is no conflict. The branch itself stays as it is and can be joined again later.

No tree is touched except by `join`, which needs one without changes. What the script leaves alone it says.
"""
import os
import re
import subprocess
import sys
import tempfile

OLD = "through" + "put"
NEW = "minetorio"
WORDS = ((OLD, NEW), (OLD.capitalize(), NEW.capitalize()), (OLD.upper(), NEW.upper()))
# A rate; folders that exist on the owner's computer; the wish that names the old name.
KEEP = re.compile("|".join((
    OLD + r"_follows_from_speed\w*", "T%s (art review|approved designs)" % OLD[1:], r"\(not T%s\)" % OLD[1:], r"local/demo/%s[\w.-]*" % OLD)))
# This script; and what Claude works by, which only the owner changes.
ALONE = ("scripts/rename.py", "CLAUDE.md")
# Said of a file by its path before it is renamed: (what stands there once its words are renamed, what takes its place).
AFTER = {
    # Designs were approved and recorded under the old name. What is compared is the design, so the records stay as they are.
    "art/field/build.py": (
        ('h = hashlib.sha256(json.dumps(j, sort_keys=True, separators=(",", ":")).encode())',
         '# Recorded when the mod had another name; the name of its folder is no part of a design.\n'
         '    h = hashlib.sha256(json.dumps(j, sort_keys=True, separators=(",", ":")).replace(\'"minetorio:\', \'"\' + "through" + \'put:\').encode())'),
        ('old = json.loads((ref / (key + ".json")).read_text())',
         'old = json.loads((ref / (key + ".json")).read_text().replace(\'"\' + "through" + \'put:\', \'"minetorio:\'))')),
}


def git(*a, text=None, ok=(0,)):
    p = subprocess.run(["git", *a], input=text, capture_output=True)
    if p.returncode not in ok:
        sys.exit(f"git {' '.join(a[:3])}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout


def line(*a, **k):
    return git(*a, **k).decode().strip()


def named(s):
    for a, b in WORDS:
        s = s.replace(a, b)
    return s


def renamed(path, s, kept):
    if path in ALONE:
        kept.append(path)
        return s
    done = [b for _, b in AFTER.get(path, ()) if b in s]
    for i, b in enumerate(done):
        s = s.replace(b, f"\0{i}\0")
    out, at = [], 0
    for m in KEEP.finditer(s):
        kept.append(f"{path}: {m.group()}")
        out += [named(s[at:m.start()]), m.group()]
        at = m.end()
    s = "".join(out + [named(s[at:])])
    for i, b in enumerate(done):
        s = s.replace(f"\0{i}\0", b)
    for a, b in AFTER.get(path, ()):
        if b not in s:
            if s.count(a) != 1:
                sys.exit(f"{path}: this has to be there once, and is {s.count(a)} times: {a}")
            s = s.replace(a, b)
    return s


def files(commit):
    """(mode, blob, path) of every file."""
    for e in git("ls-tree", "-r", "-z", "--full-tree", commit).split(b"\0"):
        if e:
            head, path = e.split(b"\t", 1)
            mode, _, blob = head.decode().split()
            yield mode, blob, path.decode()


def blobs(names):
    """What is in each blob. Asked for all at once, or it would take minutes."""
    out = git("cat-file", "--batch", text="".join(n + "\n" for n in names).encode())
    at, have = 0, {}
    for n in names:
        end = out.index(b"\n", at)
        size = int(out[at:end].split()[2])
        have[n] = out[end + 1:end + 1 + size]
        at = end + size + 2
    return have


def tree(commit, say=False):
    """The tree of a commit with everything renamed. One that is so already comes out as it is."""
    all_ = list(files(commit))
    have = blobs(sorted({b for m, b, _ in all_ if m != "160000"}))
    kept, odd, new, changed, moved = [], [], {}, 0, 0
    out = []
    for mode, blob, path in all_:
        raw = have.get(blob, b"")
        if mode in ("100644", "100755") and (OLD.encode() in raw.lower() or path in AFTER):
            try:
                s = raw.decode()
                if "\0" in s:
                    raise UnicodeDecodeError("utf-8", b"", 0, 1, "binary")
                t = renamed(path, s, kept)
                if t != s:
                    changed += 1
                    new[path] = t.encode()
            except UnicodeDecodeError:
                odd.append(path)
        moved += named(path) != path
        out.append([mode, blob, path])
    stored = dict(zip(new, store(new.values())))
    seen = {}
    for e in out:
        e[1] = stored.get(e[2], e[1])
        to = named(e[2])
        if to in seen:
            sys.exit(f"both {seen[to]} and {e[2]} would be {to}")
        seen[to] = e[2]
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": d + "/index"}
        info = b"".join(f"{m} {b}\t{named(p)}\0".encode() for m, b, p in out)
        subprocess.run(["git", "update-index", "-z", "--index-info"], input=info, env=env, check=True)
        made = subprocess.run(["git", "write-tree"], env=env, check=True, capture_output=True, text=True).stdout.strip()
    if say:
        print(f"{changed} files changed, {moved} moved", file=sys.stderr)
        print("left alone:", *(sorted(set(kept)) or ["nothing"]), sep="\n  ", file=sys.stderr)
        print("not text, but names it:", *(odd or ["nothing"]), sep="\n  ", file=sys.stderr)
    return made


def store(texts):
    """Puts each into git's store and returns its names there, in the same order."""
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for i, t in enumerate(texts):
            paths.append(f"{d}/{i}")
            with open(paths[-1], "wb") as f:
                f.write(t)
        return git("hash-object", "-w", "--no-filters", "--stdin-paths", text="".join(p + "\n" for p in paths).encode()).decode().split()


def commit_of(tree_, message, *parents, dated=True):
    """With the time of its first parent, so that the same gives the same commit too."""
    when = line("show", "-s", "--format=%cI", parents[0]) if parents else "2026-01-01T00:00:00Z"
    env = {**os.environ, **({"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when} if dated else {})}
    return subprocess.run(["git", "commit-tree", tree_, *[x for p in parents for x in ("-p", p)]], input=message, env=env, check=True, capture_output=True, text=True).stdout.strip()


def now(what):
    c = line("rev-parse", "--verify", what + "^{commit}")
    t = tree(c, say=True)
    if t == line("rev-parse", c + "^{tree}"):
        print(c)
        return
    print(commit_of(t, "The mod is called Minetorio everywhere\n\nBy scripts/rename.py, which gives the same for the same files.\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\n", c))


def beside(head, theirs):
    """Both as commits under the new name, on top of all commits that git compares them with, renamed too."""
    under, seen = {head: set(), theirs: set()}, set()

    def meet(a, b):
        if (a, b) in seen:
            return
        seen.add((a, b))
        bases = git("merge-base", "--all", a, b, ok=(0, 1)).decode().split()
        for c in (a, b):
            under[c].update(x for x in bases if x != c)
        for x in bases:
            under.setdefault(x, set())
        # Where there are several, git first joins these with each other.
        for i, x in enumerate(bases):
            for y in bases[:i]:
                meet(y, x)

    meet(head, theirs)
    made = {}

    def make(c):
        if c not in made:
            made[c] = commit_of(tree(c, say=c == theirs), "renamed", *[make(x) for x in sorted(under[c])])
        return made[c]

    return make(head), make(theirs)


def join(what):
    if git("status", "--porcelain", "--untracked-files=no").strip():
        sys.exit("there are changes here that are not committed")
    head, theirs = line("rev-parse", "HEAD"), line("rev-parse", "--verify", what + "^{commit}")
    if tree(head) != line("rev-parse", "HEAD^{tree}"):
        sys.exit("what is checked out here still has the old name: use `git merge`, or `now` first")
    base = line("merge-base", head, theirs)
    if base == theirs:
        print("nothing new in it")
        return
    ours, renamed_ = beside(head, theirs)
    message = f"Merge {what}, renamed\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\n"
    p = subprocess.run(["git", "merge-tree", "--write-tree", "--name-only", ours, renamed_], capture_output=True, text=True)
    if p.returncode == 0:
        made = commit_of(p.stdout.split()[0], message, head, theirs, dated=False)
        git("merge", "-q", "--ff-only", made)
        print(f"joined as {line('rev-parse', '--short', 'HEAD')}")
    elif p.returncode == 1:
        # The same again, but into the files here, to be settled by hand and committed as a merge of the real branch.
        git("reset", "-q", "--soft", ours)
        subprocess.run(["git", "merge", "-q", "--no-commit", "--no-ff", renamed_], capture_output=True)
        git("update-ref", "HEAD", head)
        where = line("rev-parse", "--absolute-git-dir")
        open(where + "/MERGE_HEAD", "w").write(theirs + "\n")
        open(where + "/MERGE_MSG", "w").write(message)
        open(where + "/MERGE_MODE", "w").write("")
        print("settle these, `git add` them and `git commit`:", git("diff", "--name-only", "--diff-filter=U").decode(), sep="\n")
        sys.exit(1)
    else:
        sys.exit(p.stderr)


def heap(path, text):
    if path.startswith(("docs/", "README", "art/", "bench/", "exporter/", "crates/", "scripts/", "CLAUDE", ".github")):
        return "only ours" if not path.startswith(("docs/", "README")) else "seen"
    if "/src/test/" in path or "/src/gametest/" in path or path.endswith((".gradle", ".properties", ".h")):
        return "only ours"
    if re.match(r"\s*(package|import)\b", text) or OLD + "$" in text or f"dev.{OLD}" in text or f"T{OLD[1:]}." in text and '"' not in text:
        return "only ours"
    if re.search(r"/(data|blockstates|items|models|tpmodels)/", path) or f'"{OLD}' in text or "key." + OLD in text or "MOD_ID" in text:
        return "kept in worlds or settings, or a name the game knows"
    return "seen" if '"' in text or "/lang/" in path else "only ours"


def listed(what):
    out = git("grep", "-n", "-I", "-i", OLD, what).decode(errors="replace").splitlines()
    n = {}
    for l in out:
        _, path, number, text = l.split(":", 3)
        n.setdefault(heap(path, text), []).append(f"{path}:{number}: {text.strip()[:150]}")
    for h, ls in sorted(n.items()):
        print(f"== {h}: {len(ls)} lines")
        print(*("  " + x for x in ls), sep="\n")


if __name__ == "__main__":
    do = {"now": now, "join": join, "list": listed}
    if len(sys.argv) != 3 or sys.argv[1] not in do:
        sys.exit(__doc__)
    do[sys.argv[1]](sys.argv[2])
