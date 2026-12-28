#!/usr/bin/env python3
"""Move an approved design's code into the module of its family.

    python3 art/field/adopt.py fp-gate/gate.py walls
    python3 art/field/adopt.py fp-gate/gate.py walls --rename lug=clamp_lug --paint foil=dullfoil

The design's file (under art/explore/) is appended to art/field/machines/<family>.py
as a section of its own, and its models are entered in that module's MODELS, and with
`--sheets` its drawings in SHEETS. If the family already has a section from that file, the
section is replaced.

 - Only what the approved models use is taken; `--also NAME` takes a model that the
   register does not list, such as a second set of textures.
 - A name the family already uses is given a suffix (`base` becomes `base_rocket`),
   unless it is the same helper word for word, which is then shared. Numbers are never
   shared by chance: say `--share TOP` where they mean the same thing.
 - `from handlers import ram` and `import pipe as line` find the section that file
   went into, in this family or another.
 - Lines that patch Field Plant at import (ERA, TILES, PAINT, PALETTE) are left out
   and printed: they belong in items.py and palette.py.
Then run build.py --check. README.md has the whole list of steps."""
import argparse
import ast
import builtins
import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
EXPLORE = ROOT / "art/explore"
MACHINES = HERE / "machines"
LIBS = ("kit", "painters", "shapes", "palette", "machines")
MARK = "# ==== %s ==== from %s"
MARKED = re.compile(r"^# ==== (.+) ==== from (\S+)$")
PATCH = re.compile(r"^(painters|palette|shapes)\.|^(ERA|TILES|PAINT|METAL|PALETTE)\b|^(PAINTS|METALS)\s*=|^sys\.path")
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


# ---- names -------------------------------------------------------------------------
def _bound(node):
    """Names a function or class body binds in its own scope."""
    out, free = set(), set()

    def walk(n):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
            return
        if isinstance(n, SCOPES):
            for q in ast.walk(n):
                if isinstance(q, ast.NamedExpr):
                    out.add(q.target.id)
            return
        if isinstance(n, ast.Global):
            free.update(n.names)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out.update((a.asname or a.name).split(".")[0] for a in n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            out.add(n.id)
        for c in ast.iter_child_nodes(n):
            walk(c)
    for s in node.body if isinstance(node.body, list) else [node.body]:
        walk(s)
    return out - free


def module_names(tree):
    """Every ast.Name that means a name of the module (or a builtin)."""
    out = []

    def go(n, scopes):
        if isinstance(n, ast.Name):
            if not any(n.id in s for s in scopes):
                n.inside = set().union(*scopes)             # what a new name must not collide with
                out.append(n)
            return
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            a = n.args
            for d in [*a.defaults, *(k for k in a.kw_defaults if k), *getattr(n, "decorator_list", [])]:
                go(d, scopes)
            own = {p.arg for p in [*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg] if p} | _bound(n)
            for s in n.body if isinstance(n.body, list) else [n.body]:
                go(s, [*[q for q in scopes if not isinstance(q, frozenset)], own])
            return
        if isinstance(n, ast.ClassDef):
            for d in [*n.bases, *(k.value for k in n.keywords), *n.decorator_list]:
                go(d, scopes)
            for s in n.body:
                go(s, [*scopes, frozenset(_bound(n))])      # frozen: methods do not see it
            return
        if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            own = {q.id for g in n.generators for q in ast.walk(g.target) if isinstance(q, ast.Name)}
            inner = [*scopes, own]
            for i, g in enumerate(n.generators):
                go(g.iter, inner if i else scopes)
                go(g.target, inner)
                for c in g.ifs:
                    go(c, inner)
            for k in ("elt", "key", "value"):
                if hasattr(n, k):
                    go(getattr(n, k), inner)
            return
        for c in ast.iter_child_nodes(n):
            go(c, scopes)
    go(tree, [])
    return out


class Piece:
    """One top-level statement with the comments above it."""

    def __init__(self, node, lead, text):
        self.node, self.lead, self.text = node, lead, text
        self.read()

    def read(self):
        n = self.node
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            self.binds = [n.name]
        else:
            self.binds = [q.id for t in getattr(n, "targets", []) for q in ast.walk(t) if isinstance(q, ast.Name) and isinstance(q.ctx, ast.Store)]
        self.uses = {q.id for q in module_names(ast.Module([n], []))} - set(self.binds if not isinstance(n, ast.Assign) else ())
        if isinstance(n, ast.Assign):
            self.uses |= {q.id for q in module_names(ast.Module([ast.Expr(n.value)], []))}

    def rename(self, names, paints=None):
        """`names` maps module names, `paints` maps material names (whole strings)."""
        t = ast.parse(self.text)
        refs = [q for q in module_names(t) if names.get(q.id, q.id) != q.id]
        for q in refs:
            if names[q.id] in q.inside:
                raise SystemExit("%s: %s would be hidden by a local of that name; choose another with --rename" % (self.binds, names[q.id]))
        edits = [(q.lineno, q.col_offset, q.end_col_offset, names[q.id]) for q in refs]
        n = t.body[0]
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and names.get(n.name, n.name) != n.name:
            a = n.col_offset + (4 if isinstance(n, ast.FunctionDef) else 6)
            edits.append((n.lineno, a, a + len(n.name.encode()), names[n.name]))
        for q in ast.walk(t):
            if isinstance(q, ast.JoinedStr) and edits:
                raise SystemExit("an f-string is in the way of renaming: %s" % self.binds)
            if isinstance(q, ast.Constant) and isinstance(q.value, str) and q.value in (paints or {}):
                edits.append((q.lineno, q.col_offset, q.end_col_offset, '"%s"' % paints[q.value]))
        ls = [s.encode() for s in self.text.split("\n")]
        for ln, a, b, new in sorted(set(edits), reverse=True):
            ls[ln - 1] = ls[ln - 1][:a] + new.encode() + ls[ln - 1][b:]
        self.text = b"\n".join(ls).decode()
        self.node = ast.parse(self.text).body[0]
        self.read()


class Source:
    def __init__(self, text):
        self.tree = ast.parse(text)
        self.doc = ast.get_docstring(self.tree) or ""
        ls, end, self.pieces, self.imports = text.split("\n"), 0, [], []
        for i, n in enumerate(self.tree.body):
            if i == 0 and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
                end = n.end_lineno
                continue
            first = min([n.lineno, *(d.lineno for d in getattr(n, "decorator_list", []))])
            lead = "\n".join(ls[end:first - 1])
            body = "\n".join(ls[first - 1:n.end_lineno])
            end = n.end_lineno
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                self.imports.append(n)
                self.pieces += [Piece(n, lead, "")] if MARKED.search(lead) else []
            else:
                self.pieces.append(Piece(n, lead, body))


# ---- the family's module -------------------------------------------------------------
class Family:
    def __init__(self, name):
        self.name, self.path = name, MACHINES / (name + ".py")
        self.doc, self.imports, self.sections, self.models, self.sheets = name.capitalize() + ".", {}, [], {}, {}
        if self.path.exists():
            self.load(self.path.read_text())

    def load(self, text):
        head, *rest = re.split(r"(?m)^(?=# ==== .+ ==== from \S+$)", text)
        s = Source(head)
        self.doc = s.doc
        for n in s.imports:
            self.take(n)
        body, _, table = rest[-1].partition("\nMODELS = {") if rest else ("", "", "")
        if rest:
            rest[-1] = body
        for sec in rest:
            first, _, more = sec.partition("\n")
            title, src = MARKED.match(first).groups()
            note = []
            ls = more.split("\n")
            while ls and ls[0].startswith("#"):
                note.append(ls.pop(0))
            q = Source("\n".join(ls))
            self.sections.append([title, src, note, q.pieces])
        for text, to in zip(table.split("\nSHEETS = {"), (self.models, self.sheets)):
            to.update(m.groups() for m in (re.match(r'\s+"([^"]+)": (.+),$', ln) for ln in text.split("\n")) if m)

    def take(self, n):
        """Enter an import: {local name: (module, name)}."""
        for a in n.names:
            self.imports[a.asname or a.name] = (n.module, a.name) if isinstance(n, ast.ImportFrom) else (None, a.name)

    def names(self, but=None):
        return {b: (s[1], p) for s in self.sections if s[1] != but for p in s[3] for b in p.binds}

    def write(self):
        used = {u for s in self.sections for p in s[3] for u in p.uses}
        used |= {q.id for t in (self.models, self.sheets) for e in t.values() for q in module_names(ast.parse(e))}
        mods, plain = {}, []
        for local, (mod, name) in self.imports.items():
            if local not in used:
                continue
            if mod is None:
                plain.append("import " + name + (" as " + local if local != name else ""))
            else:
                mods.setdefault(mod, []).append(name + (" as " + local if local != name else ""))
        order = {"kit": 0, "painters": 1, "shapes": 2, "palette": 3, "machines": 4}
        out = ['"""%s"""' % self.doc] + sorted(plain, key=lambda s: (s.split()[1] in LIBS, s))
        for mod in sorted(mods, key=lambda k: (order.get(k.split(".")[0], 9), k)):
            line = "from %s import %s" % (mod, ", ".join(sorted(mods[mod], key=str.lower)))
            if len(line) > 150:
                line = "from %s import (\n%s)" % (mod, "\n".join(textwrap.wrap(", ".join(sorted(mods[mod], key=str.lower)), 146, initial_indent="    ", subsequent_indent="    ")))
            out.append(line)
        text = "\n".join(out)
        for title, src, note, pieces in self.sections:
            text += "\n\n\n" + "\n".join([MARK % (title, src), *note])
            gap = "\n"
            for p in pieces:
                lead = p.lead.strip("\n")
                blank = 2 if isinstance(p.node, (ast.FunctionDef, ast.ClassDef)) else min(2, len(p.lead) - len(p.lead.lstrip("\n")) + (p is pieces[0]))
                text += gap + "\n" * blank + (lead + "\n" if lead else "") + p.text
        for name, table in (("MODELS", self.models), ("SHEETS", self.sheets)):
            text += "\n" * (3 if table is self.models else 1) + name + " = {\n" + "".join('    "%s": %s,\n' % kv for kv in table.items()) + "}\n" if table else ""
        ast.parse(text)
        self.path.write_text(text)


def taken_in(name):
    """The exploration file of that name that some family holds."""
    for f in sorted(MACHINES.glob("*.py")):
        for m in map(MARKED.match, f.read_text().split("\n")):
            if m and m[2].split("/")[1] == name:
                return EXPLORE / m[2]
    return None


def section_of(design_file):
    """The family that holds a design's file, if any does."""
    for f in sorted(MACHINES.glob("*.py")):
        if any(m and m[2] == design_file for m in map(MARKED.match, f.read_text().split("\n"))):
            return f.stem
    return None


# ---- adopting ------------------------------------------------------------------------
PROBE = r"""
import importlib, importlib.util, json, sys
from pathlib import Path
sys.dont_write_bytecode = True
here, stem, asks = Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3])
field = here.parent / "bw-field"
sys.path[:0] = [str(here), str(field), str(here.parent / "_shared2")]
import palette
extra = json.loads((here / "paints.json").read_text()) if (here / "paints.json").exists() else {}
for k in ("PAINTS", "METALS", "EARTH"):
    getattr(palette, k).update(extra.get(k, {}))
palette.PALETTE = palette.make()
q = importlib.util.spec_from_file_location("ours", sys.argv[4])        # ramps a design's own build.py adds are in ours by now
ours = importlib.util.module_from_spec(q)
q.loader.exec_module(ours)
more = {k: v for r in ours.PALETTE.roles.values() for k, v in r.items() if k not in palette.PALETTE.ramps}
palette.PALETTE = type(palette.PALETTE)({**palette.PALETTE.roles, "more": more})
m = importlib.import_module(stem)
print(json.dumps({"names": [q.name for q in m.models()], "iters": [list(eval(a, vars(m))) for a in asks]}))
"""


def probe(path, asks):
    r = subprocess.run([sys.executable, "-c", PROBE, str(path.parent), path.stem, json.dumps(asks), str(HERE / "palette.py")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("%s does not run where it is:\n%s" % (path, r.stderr))
    return json.loads(r.stdout.splitlines()[-1])


def approved(design):
    reg = json.loads((ROOT / "art/review/items.json").read_text())["items"]
    return [i["key"] for i in reg if i.get("design") == design and i["status"] == "approved"]


def entries(src, path):
    """[(model's name, expression)], and the piece `models` if it must stay as a function."""
    fn = next(p for p in src.pieces if p.binds == ["models"])
    body, comp = fn.node.body, (ast.ListComp, ast.GeneratorExp)
    back = body[-1].value if isinstance(body[-1], ast.Return) else None
    back = back.elts if isinstance(back, ast.List) else [back]
    if len(body) == 1 and all(isinstance(e, (ast.Call, ast.Starred, *comp)) for e in back):
        elts, comps = [], []
        for e in back:
            e = e.value if isinstance(e, ast.Starred) else e
            elts.append(e)
            comps += [ast.unparse(e.generators[0].iter)] if isinstance(e, comp) else []
        got = probe(path, comps)
        exprs, iters = [], iter(got["iters"])
        for e in elts:
            if isinstance(e, comp):
                var = e.generators[0].target.id
                for v in next(iters):
                    t = ast.unparse(e.elt)
                    exprs.append(re.sub(r"\b%s\b" % var, json.dumps(v), t))
            else:
                exprs.append(ast.unparse(e).replace("'", '"'))
        return list(zip(got["names"], ["lambda: " + e if not e.endswith("()") else e[:-2] for e in exprs])), None
    if len(back) != 1 or not isinstance(back[0], ast.Name):
        raise SystemExit("models() in %s is not a list of calls or one model; rewrite it first" % path)
    names = probe(path, [])["names"]
    return [(names[0], None)], fn


def with_helper(text, path, name):
    """`text` with the code of a sibling that only has helpers put in front, as
    one module: its models() goes, and so does the line that imports it."""
    def cut(t, gone):
        ls = t.split("\n")
        for n in reversed([n for n in ast.parse(t).body if gone(n)]):
            del ls[n.lineno - 1:n.end_lineno]
        return "\n".join(ls)

    def is_doc(n):
        return isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
    helper = (path.parent / name).read_text()
    said = "\n\n".join(ast.get_docstring(ast.parse(t)) or "" for t in (text, helper)).strip()
    helper = cut(helper, lambda n: is_doc(n) or isinstance(n, ast.FunctionDef) and n.name == "models")
    text = cut(text, lambda n: is_doc(n) or isinstance(n, ast.ImportFrom) and n.module == name[:-3])
    return '"""%s"""\n%s\n\n%s' % (said, helper.strip("\n"), text.lstrip("\n"))


def whole_siblings(text, path, family):
    """`import pipe as line` of a design already taken in: `line.clamp` becomes
    `clamp` in the same family, `pipes.clamp` in another."""
    for n in [a for n in ast.parse(text).body if isinstance(n, ast.Import) for a in n.names]:
        local = n.asname or n.name
        homes = [f.stem for f in sorted(MACHINES.glob("*.py")) if re.search(r"(?m)^# ==== .+/%s\.py$" % n.name, f.read_text())]
        if n.name in LIBS or n.name in sys.stdlib_module_names or not homes:
            continue
        home = family if family in homes else homes[0]
        own = {b for p in Source(text).pieces for b in p.binds}
        hit = own & set(re.findall(r"\b%s\.(\w+)" % local, text)) if home == family else ()
        if hit:
            raise SystemExit("%s: its own %s and %s's have one name; rename one with --rename" % (path, ", ".join(hit), n.name))
        text = re.sub(r"(?m)^import %s( as %s)?\b.*$" % (n.name, local), "" if home == family else "from machines import " + home, text)
        text = re.sub(r"\b%s\.(?=\w)" % local, "" if home == family else home + ".", text)
    return text


def adopt(design_file, family, rename=None, paint=None, share=(), also=(), only=(), title=None, tag=None, drop=(), helpers=(), edits=(), sheets=None):
    design, stem = design_file.split("/")
    path = EXPLORE / design_file
    text = path.read_text()
    for h in helpers:
        text = with_helper(text, path, h)
    for a, b in edits:                              # they reach the helpers too
        if a not in text:
            raise SystemExit("%s: not found: %s" % (design_file, a))
        text = text.replace(a, b)
    text = whole_siblings(text, path, family)
    src, fam = Source(text), Family(family)
    if not any(s[1] == design_file for s in fam.sections):
        place = len(fam.sections)
    else:
        place = [s[1] for s in fam.sections].index(design_file)
    old = fam.sections[place:place + 1]
    keep = [*approved(design), *also]
    table, fn = entries(src, path)
    table = [(k, e) for k, e in table if k in (only or keep)]
    if not table:
        raise SystemExit("%s: nothing in it is approved" % design_file)
    rename = dict(rename or {})
    tag = tag or re.sub(r"\W", "_", table[0][0]).split("_")[0]
    if fn:                                          # models() itself is the machine: it becomes a function of that name
        key = table[0][0]
        rename["models"] = key.replace("-", "_")
        table = [(key, rename["models"])]
        fn.text = re.sub(r"return \[(\w+)\]\s*$", r"return \1", fn.text)
        fn.node = ast.parse(fn.text).body[0]
    # patches, printed for the tables
    left = []
    for p in src.pieces:
        flat = " ".join(p.text.split())
        if PATCH.match(flat) or any(d in p.binds or flat.startswith(d) for d in drop):
            print("   left out:", flat[:200])
        elif not p.binds:
            raise SystemExit("%s: a statement that names nothing; say --drop if it can go: %s" % (design_file, flat))
        else:
            left.append(p)
    # only what the models need
    need, todo = set(), {u for _, e in table for u in (q.id for q in module_names(ast.parse(e)))} | ({"models"} if fn else set()) | ({sheets} if sheets else set())
    while todo:
        need |= todo
        todo = {u for p in left if set(p.binds) & need for u in p.uses} - need
    head = ""
    pieces = []
    for p in left:
        if set(p.binds) & need:
            if head and "# ----" not in p.lead:
                p.lead = "\n\n" + head + "\n" + p.lead.lstrip("\n")
            pieces.append(p)
            head = ""
        else:
            hs = [ln for ln in p.lead.split("\n") if ln.startswith("# ----")]
            head = hs[-1] if hs else head
    # where each imported name goes
    names, here = fam.names(but=design_file), dict(fam.imports)
    mine = {b for p in pieces for b in p.binds}
    mapped, alias = dict(rename), {}
    for n in src.imports:
        for a in n.names:
            local = a.asname or a.name
            if local not in need:
                continue
            mod = n.module if isinstance(n, ast.ImportFrom) else None
            ident = (mod, a.name)
            sib = path.parent / ((mod or a.name) + ".py")
            sib = sib if sib.exists() else taken_in(sib.name) or EXPLORE / "bw-field" / sib.name
            if mod and sib.exists() and mod not in LIBS:    # a name the other file only passes on
                on = [q for q in Source(sib.read_text()).imports if isinstance(q, ast.ImportFrom) and a.name in [z.asname or z.name for z in q.names]]
                if on:
                    mod = on[0].module
                    ident = (mod, next(z.name for z in on[0].names if (z.asname or z.name) == a.name))
                    sib = path.parent / (mod + ".py")
            if sib.exists() and (mod or a.name).split(".")[0] not in LIBS:
                key = "%s/%s" % (sib.parent.name, sib.name)
                home = section_of(key) if key not in {s[1] for s in fam.sections} else family
                if not home:
                    raise SystemExit("%s uses %s: adopt that first" % (design_file, key))
                if home == family:
                    if a.name not in names:
                        raise SystemExit("%s: %s has no %s" % (family, key, a.name))
                    mapped[local] = a.name
                    continue
                ident = ("machines." + home, a.name)
            new = mapped.get(local, local)
            if (new in names or here.get(new, ident) != ident) and local not in rename:
                twin = [k for k, v in here.items() if v == ident]
                new = twin[0] if twin else "%s_%s" % (a.name, (mod or a.name).split(".")[-1].rstrip("s"))
            alias[new] = ident
            mapped[local] = new
    # names the family has already: shared if they are the same helper, else given a suffix
    clash = {b for b in mine if (rename.get(b, b) in names or rename.get(b, b) in here or rename.get(b, b) in alias) and b not in rename}
    others = {u for s in fam.sections if s[1] != design_file for p in s[3] for u in p.uses}
    clash |= {b for b in mine if hasattr(builtins, b) and b in others}

    def alike(p):
        q = names.get(p.binds[0], (None, None))[1]
        if q is None or q.binds != p.binds or ast.dump(q.node) != ast.dump(p.node):
            return False
        numbers = isinstance(p.node, ast.Assign) and not any(isinstance(x, (ast.Call, ast.Lambda)) or isinstance(x, ast.Constant) and isinstance(x.value, str) for x in ast.walk(p.node))
        return not numbers or set(p.binds) <= set(share)
    same = {id(p) for p in pieces if set(p.binds) <= clash and alike(p)}
    while True:                                     # a helper is only the same if what it uses is the same
        ours = {b for p in pieces if id(p) not in same for b in p.binds}
        gone = {id(p) for p in pieces if id(p) in same and any(u in ours and u in clash or mapped.get(u, u) != u for u in p.uses)}
        if not gone:
            break
        same -= gone
    for p in pieces:
        for b in p.binds:
            if b in clash and id(p) not in same:
                up = b.replace("_", "").isupper()
                mapped[b] = "%s_%s" % (b.rstrip("_"), tag.upper() if up else tag)
    done = [p for p in pieces if id(p) not in same]
    for p in done:
        p.rename(mapped, paint)
    fresh = [b for p in done for b in p.binds]
    twice = [b for b in fresh if b in names or (b in here and b not in alias)]
    if twice:
        raise SystemExit("%s: still in the way: %s" % (design_file, twice))
    fam.imports.update(alias)
    fam.imports.update({"Model": ("kit", "Model")})
    note = [("# " + ln).rstrip() for ln in src.doc.split("\n")] if src.doc else []
    fam.sections[place:place + len(old)] = [[title or ", ".join(k for k, _ in table), design_file, note, done]]
    exprs = {k: Piece(ast.parse(e).body[0], "", e) for k, e in table}
    for k, p in exprs.items():
        p.rename(mapped, paint)
        fam.models[k] = p.text
        if sheets:
            fam.sheets[k] = 'lambda: %s("%s")' % (mapped.get(sheets, sheets), k)
    fam.write()
    moved = sorted("%s>%s" % (k, v) for k, v in mapped.items() if k != v)
    print("%-44s -> %-10s %2d models%s%s" % (design_file, family, len(table), "; renamed " + " ".join(moved) if moved else "",
          "; shared " + " ".join(sorted(b for p in pieces if id(p) in same for b in p.binds)) if same else ""))


def pairs(s):
    a, _, b = s.partition("=")
    return a, b


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("file", help="<design>/<module>.py under art/explore/")
    ap.add_argument("family", help="module in art/field/machines/")
    for k, h in (("rename", "old=new, for a name in the code"), ("paint", "old=new, for a material")):
        ap.add_argument("--" + k, type=pairs, action="append", default=[], help=h)
    for k, h in (("share", "a constant that means the same as the family's"), ("also", "a model the register does not list"), ("only", "take only this model"), ("drop", "a statement to leave out"),
                 ("helper", "a sibling file with no models of its own, such as mount.py, to take in with this one")):
        ap.add_argument("--" + k, action="append", default=[], help=h)
    ap.add_argument("--sheets", help="a function of the file that draws, by an item's name, what is laid beside its model: {sheet: Face}")
    ap.add_argument("--tag", help="suffix for names the family uses already; else the first word of the model's name")
    ap.add_argument("--title", help="the section's title; else the models' names")
    o = ap.parse_args()
    adopt(o.file, o.family, dict(o.rename), dict(o.paint), o.share, o.also, o.only, o.title, o.tag, o.drop, o.helper, sheets=o.sheets)
