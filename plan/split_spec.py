#!/usr/bin/env python3
"""Split the objectivity spec into one reading file per package (standard library only).

Reads (all under plan/spec/): 00-index.md, 01-contract.md, the area files 10-80, audit/*.md.
Writes:
  plan/spec/packages.json        a JSON list, one object per package of contract 7.1 (round order, land order):
                                 name, round, land_order, spec_files, stages, owns, owns_by_action, plan_files,
                                 reads, items, depends_on, depends_on_why, acceptance, acceptance_notes, reading_file
  plan/spec/read/<package>.md    the package's reading file: A entry, B common contract sections, C area sections,
                                 D sections of other area files that name the package, E item entries
                                 "#### <ID> — <DISPOSITION> — package `<pkg>`" naming the package (any area file)
Checks (printed; exit status 1 when one fails, outputs are written in either case unless --check):
  item headings: strict format, one heading per ID, package in contract 7.1, disposition kinds of 00-index 5 joined
  by " + "; every audit ID has one heading and every heading ID without -N<nn> is an audit ID; heading counts per
  file, per package and per kind equal 00-index 4-6; packages and rounds of contract 7.1 equal those of the area file
  titles and 00-index 1; contract 7.3 owns no path twice and covers every path of contract 7.4 with its owner;
  STAGE_MODULE (contract 2.4) agrees with STAGE_PACKAGE (80-harness-docs 11.2); every section of a multi-package
  area file is mapped (SECTION_MAP); after writing: one reading file per package, every item heading in exactly one
  reading file (the file of its package), no other item-format heading in the reading files.

Usage: python3 plan/split_spec.py [--check]
  --check   run the checks only; write nothing.
Deterministic: the same spec files give byte-identical outputs (no times, sorted where no document order exists).
"""
import ast
import fnmatch
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))          # plan/
SPEC = os.path.join(HERE, "spec")
READ = os.path.join(SPEC, "read")
REPO = os.path.dirname(HERE)
CONTRACT_FILE = "01-contract.md"
INDEX_FILE = "00-index.md"

FENCE = re.compile(r"^\s*(```|~~~)")
HEAD = re.compile(r"^(#{1,6}) +(.*?)\s*$")
NUM = re.compile(r"^(\d+(?:\.\d+)*)\.?(?=\s|$)")
ITEM = re.compile(r"^#### (?P<id>[A-Z][A-Z-]*-N?\d+) — (?P<disp>.+?) — package `(?P<pkg>[a-z][a-z-]*)`$")
ITEM_LIKE = re.compile(r"^#{1,6} +[A-Z][A-Z-]*-N?\d+\b|^#{1,6} .*— package `")
AUDIT_HEAD = re.compile(r"^### (?P<id>[A-Z][A-Z-]*-\d+) — (?P<rest>.*)$")
SEPARATOR = re.compile(r"^-{10,}\s*$")
SPAN = re.compile(r"`([^`]+)`")

# Sections of the multi-package area files, by section number ("preamble" = text before the first "## " heading;
# a level-2 number covers its intro and every subsection not named itself). "*" = every package of the file.
# Reasons: 50-reference-xref 0.1, 0.2, 10.3, 12; 70-surfaces 0, 6 (intro: explorer-data 6.1-6.3, 6.5, 6.7-6.9;
# explorer-app 6.4; the data format 6.2-6.3 is their interface), 6.5 (links used by vault and map), 12.3;
# 80-harness-docs 0.1, 13.1 (integration runs and amends every harness driver and test_docs), 17, 18.2.
SECTION_MAP = {
    "50-reference-xref.md": {
        "preamble": "*", "0": "*", "1": "*", "2": "reference", "3": "xref", "4": "xref", "5": "xref", "6": "xref",
        "7": "*", "7.1": "reference", "7.2": "xref", "8": "*", "8.1": "reference", "8.2": "xref", "9": "*",
        "10": "*", "10.1": "reference", "10.2": "xref", "11": "*", "12": "*", "12.1": "reference", "12.2": "xref",
        "12.3": "xref", "13": "*",
    },
    "70-surfaces.md": {
        "preamble": "*", "0": "*", "1": "*", "2": "*", "3": "vault", "4": "map", "5": "lookups",
        "6": "explorer-data explorer-app", "6.1": "explorer-data", "6.2": "explorer-data explorer-app",
        "6.3": "explorer-data explorer-app", "6.4": "explorer-app", "6.5": "explorer-data explorer-app vault map",
        "6.6": "explorer-data explorer-app", "6.7": "explorer-data", "6.8": "explorer-data",
        "6.9": "explorer-data explorer-app", "7": "*", "8": "*", "9": "*", "10": "*", "11": "*", "12": "*",
        "12.3": "surfaces-base", "13": "*",
    },
    "80-harness-docs.md": {
        "preamble": "*", "0": "*", "0.2": "harness integration", "1": "harness integration",
        "2": "harness integration", "3": "harness integration", "4": "harness integration",
        "5": "harness integration", "6": "harness integration", "7": "harness integration",
        "8": "harness integration", "9": "harness integration", "10": "harness integration",
        "11": "docs integration", "12": "docs integration", "13": "integration", "14": "integration", "15": "*",
        "16": "*", "17": "*", "17.1": "harness", "17.2": "docs", "17.3": "integration", "18": "*",
        "18.2": "harness docs", "19": "*", "20": "*",
    },
}

# Acceptance sections per package: (file, section number, optional marker that starts the package's block,
# optional table first-cell package). Contract 9 is the common part (its items 1-2 for every package).
ACCEPTANCE = {
    "contract": [("01-contract.md", "9", None)],
    "harness": [("80-harness-docs.md", "17.1", None)],
    "core": [("10-core.md", "10.1", None)],
    "surfaces-base": [("70-surfaces.md", "8.2", "table")],
    "tables": [("20-tables.md", "9.2", None)],
    "reference": [("50-reference-xref.md", "10.3", "**reference")],
    "space": [("30-space.md", "8.2", None)],
    "docs": [("80-harness-docs.md", "17.2", None)],
    "comparisons": [("40-comparisons.md", "8.2", None)],
    "xref": [("50-reference-xref.md", "10.3", "**xref")],
    "validate-genotype": [("60-validate-genotype.md", "8.3", None)],
    "vault": [("70-surfaces.md", "8.2", "table")],
    "map": [("70-surfaces.md", "8.2", "table")],
    "lookups": [("70-surfaces.md", "8.2", "table")],
    "explorer-data": [("70-surfaces.md", "8.2", "table")],
    "explorer-app": [("70-surfaces.md", "8.2", "table")],
    "integration": [("80-harness-docs.md", "13.1", None), ("80-harness-docs.md", "17.3", None)],
}
BASE_ACCEPTANCE = ["python3 tests/test_contract.py --static", "python3 tests/run_tests.py --seed 0"]  # C8.5 1-2
REQUIRED_VARIANTS = ["R", "N", "K", "P", "D", "S", "X", "chunks:min", "chunks:7"]               # C9 item 4
REQUIRED_MODES = ["blank", "random:1", "extreme", "min_cells"]                                  # C9 item 5
OPTION_MODES = ["blank:options", "random:1:options", "extreme:options"]       # C9 item 5; 80-harness-docs 6 step 5
REAL_WIDTH = ["--genes 62713", "--zero-read-tokens 200", "--low-read-tokens 200"]               # C9 item 6; 80 0.3
SCALE_ENV = "TAHOEMAP_TEST_CHUNKS=min"                                                          # C9 item 6
ALIASES = {"explorer-export": ["explorer-data", "explorer-app"], "reference-xref": ["reference", "xref"],
           "surfaces": ["surfaces-base"]}

PROBLEMS = []   # structure and heading inconsistencies: exit status 1
WARNINGS = []   # differences between spec texts that the split does not depend on: printed, exit status unchanged


def problem(text):
    PROBLEMS.append(text)


def warn(text):
    WARNINGS.append(text)


def norm_ws(text):
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------------------------------------------------------
# Parsing


class Section:
    def __init__(self, doc, level, num, title, start):
        self.doc, self.level, self.num, self.title, self.start = doc, level, num, title, start
        self.end = None
        self.children = []
        self.parent = None

    def name(self):
        return re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", self.title)

    def label(self):
        return (self.num + " " if self.num else "") + self.name()


class Doc:
    def __init__(self, name):
        self.name = name
        with open(os.path.join(SPEC, name), encoding="utf-8") as fh:
            self.lines = fh.read().split("\n")
        self.heads = []            # (line index, level, text) outside code fences
        self.fenced = set()
        fence = False
        for i, line in enumerate(self.lines):
            if FENCE.match(line):
                fence = not fence
                self.fenced.add(i)
                continue
            if fence:
                self.fenced.add(i)
                continue
            m = HEAD.match(line)
            if m:
                self.heads.append((i, len(m.group(1)), m.group(2)))
        if fence:
            problem(f"{name}: unclosed code fence")
        self.sections = []         # level-2 sections in order
        stack = []
        flat = []
        for i, level, text in self.heads:
            if level < 2 or ITEM.match(self.lines[i]):
                continue
            m = NUM.match(text)
            sec = Section(self, level, m.group(1) if m else None, text, i)
            flat.append(sec)
        # ends: next heading (outside fences) of level <= own level
        for sec in flat:
            sec.end = len(self.lines)
            for i, level, _ in self.heads:
                if i > sec.start and level <= sec.level:
                    sec.end = i
                    break
        for sec in flat:
            while stack and stack[-1].level >= sec.level:
                stack.pop()
            if sec.level == 2:
                self.sections.append(sec)
            elif stack:
                sec.parent = stack[-1]
                stack[-1].children.append(sec)
            stack.append(sec)
        first2 = self.sections[0].start if self.sections else len(self.lines)
        self.preamble = (0, first2)
        self.title = self.lines[0][2:] if self.lines and self.lines[0].startswith("# ") else name
        self.items = []            # dicts: id, disp, pkg, start, end, section (level-2), sub (level-3 or None)
        for idx, (i, level, text) in enumerate(self.heads):
            line = self.lines[i]
            m = ITEM.match(line)
            if not m:
                if ITEM_LIKE.match(line):
                    problem(f"{name}:{i + 1}: heading looks like an item but is not "
                            f"'#### <ID> — <DISPOSITION> — package `<pkg>`': {line}")
                continue
            end = self.heads[idx + 1][0] if idx + 1 < len(self.heads) else len(self.lines)
            sec2 = self.section_of(i, 2)
            sub = self.section_of(i, 3)
            self.items.append(dict(id=m.group("id"), disp=m.group("disp"), pkg=m.group("pkg"), start=i,
                                   end=end, section=sec2, sub=sub, file=name))
        self.disp_sections = {id(it["section"]) for it in self.items}

    def section_of(self, line, level):
        best = None
        for sec in self.walk():
            if sec.level == level and sec.start <= line < sec.end:
                best = sec
        return best

    def walk(self):
        out = []

        def rec(sec):
            out.append(sec)
            for c in sec.children:
                rec(c)
        for s in self.sections:
            rec(s)
        return out

    def find(self, num):
        for sec in self.walk():
            if sec.num == num:
                return sec
        return None

    def is_disposition(self, sec):
        return id(sec) in self.disp_sections

    def text(self, a, b):
        return "\n".join(self.lines[a:b])

    def trimmed(self, a, b):
        while b > a and (not self.lines[b - 1].strip() or SEPARATOR.match(self.lines[b - 1])):
            b -= 1
        return a, b

    def intro_end(self, sec):
        return sec.children[0].start if sec.children else sec.end


def table_rows(doc, sec):
    rows = []
    for i in range(sec.start + 1, sec.end):
        line = doc.lines[i]
        if line.startswith("|") and not re.match(r"^\|[-| ]+\|\s*$", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append((i, cells))
    return rows


def load_docs():
    names = sorted(n for n in os.listdir(SPEC) if re.match(r"^\d\d-.*\.md$", n))
    docs = {n: Doc(n) for n in names if n not in (INDEX_FILE,) and not n.startswith("90-")}
    return names, docs


# ---------------------------------------------------------------------------------------------------------------
# Contract facts


def parse_rounds(contract):
    """Contract 7.1 rows: (package, round, position in the row, land order). The land order is "first" / "second"
    where the row states "(<package> lands first)", else "either" (contract 8.2: one after the other)."""
    sec = contract.find("7.1")
    out = []
    for _, cells in table_rows(contract, sec):
        if not cells[0].isdigit():
            continue
        rnd = int(cells[0])
        first = re.search(r"\(([a-z-]+) lands first\)", cells[1])
        names = [n.strip() for n in re.sub(r"\([^)]*\)", "", cells[1]).split(",")]
        for k, name in enumerate(names):
            order = "either" if not first else ("first" if name == first.group(1) else "second")
            out.append((name, rnd, k + 1, order))
    return out


REPO_ROOTS = ("tahoemap/", "tests/", "docs/", "tools/")
REPO_TOP = ("README.md", "requirements.txt", ".gitignore", ".gitattributes", "tahoe")


def is_repo_path(token):
    token = token.strip()
    if " " in token or "=" in token or token.startswith(("-", "<")):
        return False
    return token.startswith(REPO_ROOTS) or token in REPO_TOP


def parse_owns(contract, packages):
    """Contract 7.3: bullets of each package block that list files (start with a path, '(new)', '(delete)' or
    'changed:'). '(new)' / '(delete)' before paths set the action of the paths that follow in the bullet; a
    parenthesis right after a path that starts with 'new' / 'delete' sets that path's action. Text in other
    parentheses is description and is skipped."""
    sec = contract.find("7.3")
    owns = {p: [] for p in packages}
    actions = {}
    cur = None
    bullets = []
    for i in range(sec.start + 1, sec.end):
        line = contract.lines[i]
        m = re.match(r"^\*\*([a-z-]+)\*\* \(round", line)
        if m:
            cur = m.group(1)
            if cur not in owns:
                problem(f"{CONTRACT_FILE}:{i + 1}: 7.3 names package '{cur}' that 7.1 does not list")
                owns[cur] = []
            continue
        if cur is None:
            continue
        if line.startswith("- "):
            bullets.append([cur, line[2:]])
        elif line.startswith("  ") and bullets and bullets[-1][0] == cur:
            bullets[-1][1] += " " + line.strip()
    for pkg, text in bullets:
        if not re.match(r"^(`|\(new\)|\(delete\)|changed:|new:|deleted:)", text):
            continue
        mode = "change"
        pos = 0
        depth = 0
        tokens = re.split(r"(`[^`]*`|\(|\))", text)
        last_path = None
        paren_start = None
        for tok in tokens:
            if tok == "(":
                depth += 1
                if depth == 1:
                    paren_start = pos
                pos += 1
                continue
            if tok == ")":
                depth = max(0, depth - 1)
                pos += 1
                continue
            if depth == 0 and tok.startswith("`") and tok.endswith("`") and len(tok) > 1:
                path = tok[1:-1]
                if is_repo_path(path):
                    owns[pkg].append(path)
                    actions[(pkg, path)] = mode
                    last_path = path
                pos += len(tok)
                continue
            if depth == 1 and paren_start is not None:
                head = tok.strip()
                if head in ("new", "delete") or re.match(r"^(new|delete)\b[:,]", head):
                    word = "new" if head.startswith("new") else "delete"
                    before = text[:paren_start].rstrip()
                    if before.endswith("`") and last_path is not None and not re.search(r"[;,]\s*$", before):
                        actions[(pkg, last_path)] = word          # postfix: "`path` (new)"
                    else:
                        mode = word                                  # prefix: "(new) `path`, ..."
                paren_start = None
            if depth == 0:
                if re.search(r"changed:\s*$", tok) or tok.strip().startswith("changed:"):
                    mode = "change"
                if tok.strip().startswith("new:"):
                    mode = "new"
                if tok.strip().startswith("deleted:"):
                    mode = "delete"
            pos += len(tok)
    out = {}
    for pkg, paths in owns.items():
        seen = []
        for p in paths:
            if p not in seen:
                seen.append(p)
        out[pkg] = [(p, actions[(pkg, p)]) for p in seen]
    return out


def parse_74(contract):
    """Contract 7.4 rows: a cell item that does not start with a repository root (and is not a top-level file) is
    relative to the folder of the last item of the cell that does (`tahoemap/review/dossier.py`, `runner.py`)."""
    sec = contract.find("7.4")
    pairs = []
    for i, cells in table_rows(contract, sec):
        if cells[0] == "Files" or len(cells) < 2:
            continue
        base = ""
        for tok in SPAN.findall(cells[0]):
            if tok.startswith(REPO_ROOTS) or tok in REPO_TOP:
                path = tok
                stem = tok[:-3] if tok.endswith("/**") else tok
                base = stem[: stem.rfind("/") + 1] if "/" in stem else ""
            else:
                path = base + tok
            pairs.append((i, path, cells[1].strip()))
    return pairs


def covered(path, owned):
    p = path.rstrip("*").rstrip("/") if path.endswith("/**") else path
    for o in owned:
        oo = o.rstrip("/")
        if path == o or p == oo:
            return True
        if fnmatch.fnmatch(o, path):
            return True
        if path.endswith("/**") and (o.startswith(p + "/") or oo == p):
            return True
    return False


def parse_stages(contract):
    sec = contract.find("2.1")
    code = []
    fence = False
    for i in range(sec.start + 1, sec.end):
        if FENCE.match(contract.lines[i]):
            if fence:
                break
            fence = True
            continue
        if fence:
            code.append(contract.lines[i])
    stages = [s.strip() for s in " ".join(code).split(",") if s.strip()]
    m = re.search(r"NUMERIC_STAGES = STAGES\[:(\d+)\]", contract.text(sec.start, sec.end))
    numeric = stages[: int(m.group(1))] if m else []
    sec4 = contract.find("2.4")
    text = norm_ws(contract.text(sec4.start, sec4.end))
    m = re.search(r"`STAGE_MODULE` \(3\.6\): (.*?); legacy", text)
    stage_module = dict(re.findall(r"(\w+) -> `(\w+)`", m.group(1))) if m else {}
    # folders (2.2)
    sec2 = contract.find("2.2")
    stage_dir = {}
    for _, cells in table_rows(contract, sec2):
        if cells[0] in stages:
            first = SPAN.findall(cells[1])
            if first:
                stage_dir[cells[0]] = first[0].rstrip("/")
    # reads (2.3)
    sec3 = contract.find("2.3")
    dir_stage = {d: s for s, d in stage_dir.items()}
    reads = {}
    above = []
    for _, cells in table_rows(contract, sec3):
        st = cells[0]
        if st not in stages:
            continue
        got = []
        for tok in [t.strip() for t in re.sub(r"\([^)]*\)", "", cells[1]).split(",")]:
            tok = tok.strip("` ")
            if not tok or tok == "-" or "cache" in tok:
                continue
            if tok == "every numeric folder":
                got += numeric
                continue
            if tok == "every folder above":
                got += above
                continue
            hit = None
            for d in sorted(dir_stage, key=len, reverse=True):
                if tok == d or tok.startswith(d + "/"):
                    hit = dir_stage[d]
                    break
            if hit is None:
                problem(f"{CONTRACT_FILE} 2.3: read '{tok}' of stage {st} names no stage folder of 2.2")
                continue
            got.append(hit)
        reads[st] = sorted(set(got), key=stages.index)
        above.append(st)
    return stages, numeric, stage_module, stage_dir, reads


def parse_stage_package(docs):
    doc = docs.get("80-harness-docs.md")
    if doc is None:
        return None
    m = re.search(r"`STAGE_PACKAGE = (\{.*?\})`", "\n".join(doc.lines), re.S)
    if not m:
        return None
    return ast.literal_eval(norm_ws(m.group(1)))


def xref_on_packages(contract):
    sec = contract.find("9")
    text = norm_ws(contract.text(sec.start, sec.end))
    m = re.search(r"packages from xref on: ([a-z, -]+);", text)
    for word in REQUIRED_VARIANTS + REQUIRED_MODES:
        if word not in text:
            problem(f"{CONTRACT_FILE} 9: expected '{word}' in the common acceptance text")
    return [p.strip() for p in m.group(1).split(",")] if m else []


# ---------------------------------------------------------------------------------------------------------------
# Index and audits


def parse_index():
    doc = Doc(INDEX_FILE)
    out = {"files": {}, "per_file": {}, "kinds": {}, "per_package": {}}
    for sec in doc.sections:
        rows = table_rows(doc, sec)
        if sec.num == "1":
            for _, cells in rows:
                f = SPAN.findall(cells[0])
                if f and re.match(r"^\d\d-", f[0]) and len(cells) >= 3:
                    out["files"][f[0]] = [(n, int(r)) for n, r in re.findall(r"([a-z][a-z-]+) \((\d)", cells[2])]
        if sec.num == "4":
            for _, cells in rows:
                f = SPAN.findall(cells[0])
                if f and len(cells) >= 4:
                    out["per_file"][f[0]] = int(cells[3].replace(",", ""))
        if sec.num == "5":
            for _, cells in rows:
                if re.match(r"^[A-Z][A-Z-]+$", cells[0]):
                    out["kinds"][cells[0]] = int(cells[1].replace(",", ""))
        if sec.num == "6":
            for _, cells in rows:
                if len(cells) >= 4 and cells[0].isdigit():
                    name = re.sub(r"\s*\(.*$", "", cells[1]).strip()
                    out["per_package"][name] = int(cells[3].replace(",", ""))
    return out


def parse_audits():
    out = {}
    adir = os.path.join(SPEC, "audit")
    for name in sorted(os.listdir(adir)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(adir, name), encoding="utf-8") as fh:
            for i, line in enumerate(fh.read().split("\n")):
                m = AUDIT_HEAD.match(line)
                if m:
                    if m.group("id") in out:
                        problem(f"audit/{name}:{i + 1}: audit id {m.group('id')} also in {out[m.group('id')][0]}")
                    out[m.group("id")] = (f"audit/{name}", i + 1, line[4:])
    return out


# ---------------------------------------------------------------------------------------------------------------
# Section selection


def file_packages(doc, index_files):
    """Packages of an area file: the backticked package names of its title line (contract: 'contract')."""
    if doc.name == CONTRACT_FILE:
        return ["contract"]
    known = {n for f in index_files.values() for n, _ in f}
    names = [n for n in re.findall(r"`([a-z][a-z-]+)`", doc.title) if n in known]
    return names if names else [n for n, _ in index_files.get(doc.name, [])]


def title_rounds(doc):
    """(package, round) pairs stated in an area file title: "`a` (round 2)", "`a` round 1", "`a` and `b` (round 8)"."""
    out = []
    pending = []
    for m in re.finditer(r"`([a-z][a-z-]+)`|round (\d)", doc.title):
        if m.group(1):
            pending.append(m.group(1))
        else:
            out += [(n, int(m.group(2))) for n in pending]
            pending = []
    return out


def map_lookup(fmap, num, pkgs_of_file):
    key = num
    while key is not None:
        if key in fmap:
            val = fmap[key]
            return pkgs_of_file if val == "*" else val.split()
        key = key.rsplit(".", 1)[0] if "." in key else None
    return None


class Selection:
    """Per package: {file: {level-2 number: None (whole) | set of subsection numbers}, plus preamble flag}."""

    def __init__(self):
        self.files = {}
        self.why = {}

    def add(self, doc, sec, why, sub=None):
        f = self.files.setdefault(doc.name, {})
        key = "preamble" if sec is None else sec.num
        if sub is None:
            f[key] = None
        elif f.get(key, "absent") is not None:
            cur = f.get(key)
            f[key] = (set() if cur in (None, "absent") else cur) | {sub.num}
        self.why.setdefault((doc.name, key, None if sub is None else sub.num), why)


def select_sections(pkg, docs, pkg_files, index_files, server_pkgs, deps):
    sel = Selection()
    contract = docs[CONTRACT_FILE]
    sel.files[CONTRACT_FILE] = {}
    sel.add(contract, None, "common: contract preamble (terms)")
    for sec in contract.sections:
        if not contract.is_disposition(sec):
            sel.add(contract, sec, "common: contract")
    for fname in pkg_files[pkg]:
        if fname == CONTRACT_FILE:
            continue
        doc = docs[fname]
        fpk = file_packages(doc, index_files)
        fmap = SECTION_MAP.get(fname)
        if fmap is None:
            sel.add(doc, None, "area")
            for sec in doc.sections:
                if not doc.is_disposition(sec):
                    sel.add(doc, sec, "area")
            continue
        if pkg in map_lookup(fmap, "preamble", fpk):
            sel.add(doc, None, "area")
        for sec in doc.sections:
            if doc.is_disposition(sec):
                continue
            own = map_lookup(fmap, sec.num, fpk) or []
            subs = [c for c in sec.children if c.num and c.num in fmap]
            if not subs:
                if pkg in own:
                    sel.add(doc, sec, "area")
                continue
            for c in sec.children:
                cp = map_lookup(fmap, c.num, fpk) if c.num else own
                if pkg in (cp or []):
                    sel.add(doc, sec, "area", sub=c)
            if pkg in own and sec.num not in sel.files.get(fname, {}):
                sel.add(doc, sec, "area", sub=Section(doc, 3, "intro", "", sec.start))
    # docs: the analysis description of every area file (80-harness-docs 11.1 method.md sources, 12.1 item 2)
    if pkg == "docs":
        for doc in docs.values():
            for sec in doc.sections:
                if re.match(r"^\d+\.? (The )?[Aa]nalysis description", sec.title):
                    if sel.files.get(doc.name, {}).get(sec.num, "absent") is not None:
                        sel.add(doc, sec, "docs: analysis text (80-harness-docs 11.1, 12.1)")
    # packages that serve dossier sections (contract 6.2): 70-surfaces 1 and 2.2-2.4
    if pkg in server_pkgs and "70-surfaces.md" in docs and "70-surfaces.md" not in pkg_files[pkg]:
        doc = docs["70-surfaces.md"]
        why = "serves dossier sections (contract 6.2): 70-surfaces 1, 2.2-2.4"
        sel.add(doc, doc.find("1"), why)
        for n in ("2.2", "2.3", "2.4"):
            sub = doc.find(n)
            if sub is not None:
                sel.add(doc, doc.find("2"), why, sub=sub)
    # sections of other area files that name the package (dependencies, requests, spec inputs, later packages)
    for doc in docs.values():
        if doc.name in pkg_files[pkg] or doc.name == CONTRACT_FILE:
            continue
        for sec in doc.sections:
            dep_parent = re.match(r"^\d+\.? Dependencies", sec.title) is not None
            for c in sec.children:
                title = re.sub(r"^[\d.]+\s*", "", c.title)
                if not (dep_parent or re.match(r"^(Requests|Spec inputs|What later packages)", title)):
                    continue
                if names_package(doc.text(c.start, c.end), pkg):
                    cur = sel.files.get(doc.name, {}).get(sec.num, "absent")
                    if cur is None:
                        continue
                    sel.add(doc, sec, f"names this package: {doc.name} {c.num}", sub=c)
    return sel


def names_package(text, pkg):
    names = [pkg] + [a for a, targets in ALIASES.items() if pkg in targets]
    for name in names:
        pat = r"(?<![\w/._`-])`?" + re.escape(name) + r"`?(?![\w/._-])"
        for m in re.finditer(pat, text):
            tail = text[m.end(): m.end() + 14]
            lead = text[max(0, m.start() - 3): m.start()]
            if re.match(r"^`?(,| and| \(rounds?\b| \(round| \(same| \||:| \()", tail) or "- " in lead \
                    or "| " in lead:
                return True
    return False


def selection_reads(sel, docs):
    reads = []
    for fname in sorted(sel.files, key=lambda n: (n != CONTRACT_FILE, n)):
        doc = docs[fname]
        chosen = sel.files[fname]
        if "preamble" in chosen:
            a, b = doc.trimmed(*doc.preamble)
            reads.append(dict(file=fname, section="preamble", title=doc.title, lines=[a + 1, b],
                              why=sel.why.get((fname, "preamble", None), "")))
        for sec in doc.sections:
            if sec.num not in chosen:
                continue
            subs = chosen[sec.num]
            if subs is None:
                a, b = doc.trimmed(sec.start, sec.end)
                reads.append(dict(file=fname, section=sec.num, title=sec.name(), lines=[a + 1, b],
                                  why=sel.why.get((fname, sec.num, None), "")))
                continue
            a, b = doc.trimmed(sec.start, doc.intro_end(sec))
            reads.append(dict(file=fname, section=sec.num + " (heading and intro)", title=sec.name(),
                              lines=[a + 1, b], why="context of the subsections below"))
            for c in sec.children:
                if c.num in subs:
                    a, b = doc.trimmed(c.start, c.end)
                    reads.append(dict(file=fname, section=c.num, title=c.name(), lines=[a + 1, b],
                                      why=sel.why.get((fname, sec.num, c.num), "")))
    return reads


# ---------------------------------------------------------------------------------------------------------------
# Acceptance commands


def normalize_command(span):
    s = norm_ws(span)
    if re.match(r"^tests/\S+\.py\b", s):
        return "python3 " + s
    scripts = r"test_[a-z_]+|run_tests|compare_outputs|relabel_synthetic|make_synthetic_tahoe"
    m = re.match(r"^(" + scripts + r")(\.py)?(?=\s|$)(.*)$", s)
    if m:
        return f"python3 tests/{m.group(1)}.py{m.group(3)}"
    if re.match(r"^([A-Z_]+=\S+ )*python3? ", s):
        return s
    return None


def is_fragment(span):
    return norm_ws(span).startswith("--")


def is_env(span):
    return re.match(r"^[A-Z_]+=\S+$", norm_ws(span)) is not None


def apply_fragment(cmd, frag):
    frag = norm_ws(frag)
    first = frag.split()[0]
    m = re.search(r"(^|\s)" + re.escape(first) + r"(\s|$)", cmd)
    if m:
        return cmd[: m.start()].rstrip() + " " + frag
    return cmd + " " + frag


def item_commands(text, table_cell=False):
    """Commands of one numbered item (or one table cell of 70-surfaces 8.2). Rules, in order:
    - a span that normalizes to a command (normalize_command) is taken when it opens the item, when the item is a
      table cell, or when it names a script explicitly (`python...`, `tests/x.py`, `x.py`) outside parentheses;
      a bare `test_x` followed by " PASS" is the run of tests/test_x.py; spans with template placeholders
      (`--to <...>`, `--stages <...>`) are skipped;
    - `--to S` followed by "invariance" / "inert" is the run of tests/test_invariance.py / test_inert.py --to S;
    - an option fragment after "also with" is an extra run of the last command with the fragment;
    - an option fragment or an environment assignment after "with" changes every command of its clause (text
      between semicolons) when it stands in the command part (before the first ":" that follows a command);
    - any other option fragment is a further run of the last command (the fragment replaces that command's options
      from the fragment's first option on, or is appended); fragments in an item without a command are prose.
    Returns (commands, notes)."""
    cmds = []                     # [command, clause]
    derived = []
    notes = []
    spans = list(SPAN.finditer(text))
    depth = clause = 0
    pos = 0
    result_part = False
    last_full = None
    for k, m in enumerate(spans):
        seg = text[pos: m.start()]
        depth += seg.count("(") - seg.count(")")
        clause += seg.count(";")
        if cmds and not table_cell and ":" in seg:
            result_part = True
        pos = m.end()
        span = norm_ws(m.group(1))
        before = norm_ws(text[max(0, m.start() - 12): m.start()])
        after = text[m.end(): m.end() + 30]
        opens = (k == 0 and not text[: m.start()].strip()) or table_cell
        if re.search(r"--(to|stages) <", span):
            continue
        if is_env(span) or is_fragment(span):
            stage = re.match(r"^--to (\w+)$", span)
            if stage and re.match(r"^\s*(invariance|inert)", after):
                words = re.match(r"^\s*([a-z ]+)", after).group(1)
                for script in ("invariance", "inert"):
                    if script in words:
                        cmds.append([f"python3 tests/test_{script}.py --to {stage.group(1)}", clause])
                continue
            if before.endswith("also with") and last_full and not is_env(span):
                derived.append(apply_fragment(last_full, span))
                continue
            if before.endswith("with"):
                if not result_part:
                    for c in cmds:
                        if c[1] != clause:
                            continue
                        if is_env(span):
                            var = span.split("=")[0]
                            c[0] = c[0] if c[0].startswith(var + "=") else span + " " + c[0]
                        else:
                            c[0] = apply_fragment(c[0], span)
                continue
            if is_env(span):
                continue
            if last_full:
                derived.append(apply_fragment(last_full, span))
            continue
        if re.match(r"^test_[a-z_]+$", span) and re.match(r"^ PASS\b", after) and depth <= 0:
            cmds.append([f"python3 tests/{span}.py", clause])
            continue
        cmd = normalize_command(span)
        if cmd is None:
            continue
        explicit = re.match(r"^(([A-Z_]+=\S+ )*python3? |(tests/)?\w+\.py\b)", span) is not None
        if not (opens or (explicit and depth <= 0)):
            continue
        cmds.append([cmd, clause])
        last_full = cmd
    out = [c for c, _ in cmds]
    for d in derived:
        if d not in out:
            out.append(d)
    return out, notes


def section_items(doc, sec, marker):
    a, b = sec.start + 1, sec.end
    text_lines = doc.lines[a:b]
    if marker:
        start = next((k for k, l in enumerate(text_lines) if l.startswith(marker)), None)
        if start is None:
            problem(f"{doc.name} {sec.num}: acceptance marker '{marker}' not found")
            return []
        stop = next((k for k in range(start + 1, len(text_lines)) if text_lines[k].startswith("**")),
                    len(text_lines))
        text_lines = text_lines[start + 1: stop]
    items, cur = [], None
    for line in text_lines:
        if re.match(r"^\d+[a-z]?\. ", line):
            cur = [re.sub(r"^\d+[a-z]?\. ", "", line)]
            items.append(cur)
        elif cur is not None and (line.startswith("   ") or line.startswith("  ")):
            cur.append(line.strip())
        else:
            cur = None
    return ["\n".join(i) for i in items]


def acceptance(pkg, docs, owned_stages, last_stage, xref_on):
    cmds, notes = [], []
    for fname, num, marker in ACCEPTANCE.get(pkg, []):
        doc = docs[fname]
        sec = doc.find(num)
        if sec is None:
            problem(f"{fname}: acceptance section {num} of package {pkg} not found")
            continue
        if marker == "table":
            for _, cells in table_rows(doc, sec):
                if len(cells) < 2:
                    continue
                head = cells[0].split()[0] if cells[0] else ""
                if head != pkg:
                    continue
                got, nn = item_commands(cells[1], table_cell=True)
                cmds += got
                notes += [f"{fname} {num} ({cells[0]}): {n}" for n in nn]
        else:
            for item in section_items(doc, sec, marker):
                got, nn = item_commands(item)
                low = item.lower()
                if "real width" in low:
                    got = [add_real_width(c) if "test_scale.py" in c and "--stages" in c else c for c in got]
                cmds += got
                notes += [f"{fname} {num}: {n}" for n in nn]
    out = []
    for c in (BASE_ACCEPTANCE if pkg != "integration" else []) + cmds:
        if c not in out:
            out.append(c)
    if pkg != "integration":
        out, adj = contract9(pkg, out, owned_stages, last_stage, xref_on)
        notes += adj
    return out, notes


def add_real_width(cmd):
    for opt in REAL_WIDTH:
        if opt.split()[0] not in cmd:
            cmd += " " + opt
    return cmd


def contract9(pkg, cmds, owned_stages, last_stage, xref_on):
    """Contract 9 items 4-6 applied to the commands of one package (the contract holds over an area file, C8.1)."""
    notes = []
    out = []
    for c in cmds:
        new = c
        if "tests/test_scale.py" in new and "--stages" in new:
            if SCALE_ENV.split("=")[0] + "=" not in new:
                new = SCALE_ENV + " " + new
            new2 = add_real_width(new)
            if new2 != new or new != c:
                notes.append(f"contract 9 item 6 applied: `{c}` -> `{new2}`")
            new = new2
        m = re.search(r"--variants (\S+)", new)
        if "tests/test_invariance.py" in new and m:
            have = m.group(1).split(",")
            need = REQUIRED_VARIANTS + (["K:options"] if pkg in xref_on else [])
            add = [v for v in need if v not in have]
            if add:
                new = new.replace(m.group(0), "--variants " + ",".join(have + add))
                notes.append(f"contract 9 item 4 applied (variants {','.join(add)} added): `{c}`")
        m = re.search(r"--modes (\S+)", new)
        if "tests/test_inert.py" in new and m:
            have = m.group(1).split(",")
            need = REQUIRED_MODES + (OPTION_MODES if pkg in xref_on else [])
            add = [v for v in need if v not in have]
            if add:
                new = new.replace(m.group(0), "--modes " + ",".join(have + add))
                notes.append(f"contract 9 item 5 applied (modes {','.join(add)} added; option-base modes named "
                             f"as the blocks test_inert::<mode>:options of 80-harness-docs 6 step 5): `{c}`")
        if new not in out:
            out.append(new)
    if last_stage:
        variants = ",".join(REQUIRED_VARIANTS + (["K:options"] if pkg in xref_on else []))
        modes = ",".join(REQUIRED_MODES + (OPTION_MODES if pkg in xref_on else []))
        tmpl = {
            "tests/test_invariance.py": f"python3 tests/test_invariance.py --to {last_stage} --variants {variants}",
            "tests/test_inert.py": f"python3 tests/test_inert.py --to {last_stage} --modes {modes}",
            "tests/test_scale.py": f"{SCALE_ENV} python3 tests/test_scale.py --stages {','.join(owned_stages)} "
                                   + " ".join(REAL_WIDTH),
        }
        for script, cmd in tmpl.items():
            if not any(script in c for c in out):
                out.append(cmd)
                notes.append(f"contract 9 template added (no command of the area spec runs {script}): `{cmd}`")
        for k, c in enumerate(out):
            m = re.match(r"^python3 tests/test_(invariance|inert)\.py --to (\w+)$", c)
            if m:
                full = tmpl[f"tests/test_{m.group(1)}.py"].replace(f"--to {last_stage}", f"--to {m.group(2)}")
                out[k] = full
                notes.append(f"contract 9 items 4-5: `{c}` given the required variant / mode list: `{full}`")
    return out, notes


# ---------------------------------------------------------------------------------------------------------------
# Main


def main(argv):
    check_only = "--check" in argv
    names, docs = load_docs()
    contract = docs[CONTRACT_FILE]
    index = parse_index()
    audits = parse_audits()

    rounds = parse_rounds(contract)
    packages = [n for n, _, _, _ in rounds]
    round_of = {n: r for n, r, _, _ in rounds}
    position = {n: k for n, _, k, _ in rounds}
    land_order = {n: o for n, _, _, o in rounds}

    # --- item headings
    items = [it for d in docs.values() for it in d.items]
    kinds = set(index["kinds"])
    by_id = {}
    for it in items:
        where = f"{it['file']}:{it['start'] + 1}"
        if it["id"] in by_id:
            other = by_id[it["id"]]
            problem(f"{where}: item {it['id']} also at {other['file']}:{other['start'] + 1}")
        by_id[it["id"]] = it
        if it["pkg"] not in round_of:
            problem(f"{where}: item {it['id']} names package '{it['pkg']}', not a package of contract 7.1")
        parts = re.split(r"\s*(\+|/)\s*", it["disp"])
        words = parts[0::2]
        seps = parts[1::2]
        for w in words:
            if w not in kinds:
                problem(f"{where}: item {it['id']} disposition kind '{w}' is not a kind of 00-index 5")
        canonical = " + ".join(words)
        if it["disp"] != canonical:
            problem(f"{where}: item {it['id']} disposition '{it['disp']}' is not written as '{canonical}'"
                    + (" ('/' used)" if "/" in seps else ""))
        if not it["file"] == CONTRACT_FILE and it["section"] is None:
            problem(f"{where}: item {it['id']} outside a level-2 section")
    for aid in audits:
        if aid not in by_id:
            problem(f"{audits[aid][0]}:{audits[aid][1]}: audit item {aid} has no disposition heading")
    for iid, it in by_id.items():
        if not re.search(r"-N\d+$", iid) and iid not in audits:
            problem(f"{it['file']}:{it['start'] + 1}: item {iid} is not an audit id and has no -N<nn> suffix")
    # index counts
    per_file = {}
    per_pkg = {}
    per_kind = {}
    for it in items:
        per_file[it["file"]] = per_file.get(it["file"], 0) + 1
        per_pkg[it["pkg"]] = per_pkg.get(it["pkg"], 0) + 1
        k = re.split(r"\s*[+/]\s*", it["disp"])[0]
        per_kind[k] = per_kind.get(k, 0) + 1
    for f, n in index["per_file"].items():
        if per_file.get(f, 0) != n:
            problem(f"{INDEX_FILE} 4: {f} has {per_file.get(f, 0)} item headings, the index says {n}")
    for p, n in index["per_package"].items():
        if per_pkg.get(p, 0) != n:
            problem(f"{INDEX_FILE} 6: package {p} named by {per_pkg.get(p, 0)} headings, the index says {n}")
    for k, n in index["kinds"].items():
        if per_kind.get(k, 0) != n:
            problem(f"{INDEX_FILE} 5: kind {k} first in {per_kind.get(k, 0)} headings, the index says {n}")
    if sum(index["per_file"].values()) != len(items):
        problem(f"{INDEX_FILE} 4: {len(items)} item headings in the files, index total "
                f"{sum(index['per_file'].values())}")

    # --- packages per area file
    pkg_files = {p: [] for p in packages}
    for name, doc in docs.items():
        fp = file_packages(doc, index["files"])
        idx = [n for n, _ in index["files"].get(name, [])]
        if name != CONTRACT_FILE and fp != idx:
            problem(f"{name}: title names packages {fp}, 00-index 1 names {idx}")
        stated = dict(title_rounds(doc))
        for n, r in index["files"].get(name, []):
            if round_of.get(n) != r:
                problem(f"{INDEX_FILE} 1: {name} gives {n} round {r}, contract 7.1 round {round_of.get(n)}")
        for n, r in stated.items():
            if round_of.get(n) != r:
                problem(f"{name} title: {n} round {r}, contract 7.1 round {round_of.get(n)}")
        for n in fp:
            if n not in pkg_files:
                problem(f"{name}: names package {n}, not in contract 7.1")
                continue
            pkg_files[n].append(name)
    for p in packages:
        if not pkg_files[p]:
            problem(f"package {p} of contract 7.1 has no area file")
    # section maps cover every section of the multi-package files
    for fname, fmap in SECTION_MAP.items():
        doc = docs.get(fname)
        if doc is None:
            problem(f"SECTION_MAP names {fname}, which does not exist")
            continue
        fpk = file_packages(doc, index["files"])
        for key, val in fmap.items():
            if key != "preamble" and doc.find(key) is None:
                problem(f"SECTION_MAP {fname}: section {key} does not exist")
            for p in ([] if val == "*" else val.split()):
                if p not in round_of:
                    problem(f"SECTION_MAP {fname} {key}: unknown package {p}")
        for sec in doc.sections:
            if not doc.is_disposition(sec) and map_lookup(fmap, sec.num, fpk) is None:
                problem(f"SECTION_MAP {fname}: section {sec.num} ({sec.title}) is not mapped")
        for p in fpk:
            got = any(p in (map_lookup(fmap, s.num, fpk) or []) for s in doc.walk() if s.num)
            if not got:
                problem(f"SECTION_MAP {fname}: package {p} gets no section")

    # --- owners and stages
    owns = parse_owns(contract, packages)
    owner_of = {}
    for p, lst in owns.items():
        for path, _ in lst:
            if path in owner_of and owner_of[path] != p:
                problem(f"{CONTRACT_FILE} 7.3: {path} owned by {owner_of[path]} and {p}")
            owner_of.setdefault(path, p)
    for line, path, owner in parse_74(contract):
        if owner not in owns:
            problem(f"{CONTRACT_FILE}:{line + 1}: 7.4 owner '{owner}' is not a package")
            continue
        if not covered(path, [o for o, _ in owns[owner]]):
            problem(f"{CONTRACT_FILE}:{line + 1}: 7.4 gives {path} to {owner}; 7.3 does not list it for {owner}")
    stages, numeric, stage_module, stage_dir, stage_reads = parse_stages(contract)
    stage_owner = {}
    for st in stages:
        mod = stage_module.get(st)
        path = f"tahoemap/{mod}.py" if mod else None
        if path not in owner_of:
            problem(f"{CONTRACT_FILE} 2.4: stage {st} module {path} has no owner in 7.3")
            continue
        stage_owner[st] = owner_of[path]
    sp = parse_stage_package(docs)
    if sp is not None and sp != stage_owner:
        problem(f"80-harness-docs 11.2 STAGE_PACKAGE {sp} differs from contract 2.4 + 7.3 {stage_owner}")
    xref_on = xref_on_packages(contract)
    server_pkgs = {owner_of[p] for p in owner_of
                   if re.match(r"^tahoemap/surface_parts/(?!__init__)\w+\.py$", p)}
    if "tahoemap/comparisons_view.py" in owner_of:
        server_pkgs.add(owner_of["tahoemap/comparisons_view.py"])

    # owned-file sections of the area files name only paths that contract 7.3 gives to some package
    all_owned = [o for lst in owns.values() for o, _ in lst]
    for name, doc in docs.items():
        for sec in doc.walk():
            if sec.level == 3 and re.match(r"^[\d.]+ Owned files", sec.title):
                for i in range(sec.start + 1, sec.end):
                    for tok in SPAN.findall(doc.lines[i]):
                        tok = re.sub(r"(::\S*|:\d[\d,-]*)$", "", tok)        # test ids, file:line
                        if tok.endswith("/") and any(o.startswith(tok) for o in all_owned):
                            continue
                        if is_repo_path(tok) and not covered(tok, all_owned):
                            warn(f"{name}:{i + 1}: {sec.num} names `{tok}`, which contract 7.3 gives to no package")

    # --- dependencies
    def deps_of(p):
        why = {}

        def add(q, reason):
            if q != p and q in round_of:
                why.setdefault(q, []).append(reason)
        if p != "contract":
            add("contract", "contract APIs bind every package (contract 3, 6, 8.1)")
        if round_of[p] > 1:
            add("harness", "test drivers and plug-in API (contract 7.3 harness; 8.5, 9)")
        for st in [s for s in stages if stage_owner.get(s) == p]:
            for t in stage_reads.get(st, []):
                q = stage_owner.get(t)
                if q and round_of.get(q, 99) < round_of[p]:
                    add(q, f"stage {st} reads the outputs of stage {t} (contract 2.3)")
        if p in ("surfaces-base", "lookups"):
            for t in stages:
                q = stage_owner.get(t)
                if q and round_of.get(q, 99) < round_of[p]:
                    add(q, f"reads a finished run, stage {t} (contract 2.1: look-ups and dossier)")
        for fname in pkg_files[p]:
            doc = docs[fname]
            for sec in doc.sections:
                if not re.match(r"^\d+\.? Dependencies", sec.title):
                    continue
                text = norm_ws(doc.text(sec.start, sec.end))
                for name in sorted(round_of, key=len, reverse=True) + list(ALIASES):
                    pat = r"(?<![\w/`.-])" + re.escape(name) + r"(?![\w/.-]) \(rounds? ?(\d)(?:\s*-\s*(\d))?"
                    for m in re.finditer(pat, text):
                        lo = int(m.group(1))
                        hi = int(m.group(2)) if m.group(2) else lo
                        for q in ALIASES.get(name, [name]):
                            if lo <= round_of.get(q, 99) <= hi and round_of[q] < round_of[p]:
                                add(q, f"named with round {m.group(1)}{'-' + m.group(2) if m.group(2) else ''} "
                                       f"in {fname} {sec.num} ({name})")
        if fname_area_shared(p, pkg_files) and p != "surfaces-base" and "70-surfaces.md" in pkg_files[p]:
            add("surfaces-base", "the shared module tahoemap/surfaces.py (70-surfaces 1.1)")
        if p == "explorer-app":
            add("explorer-data", "explorer-data lands first; its data format and fixture OUT (contract 7.1, 8.2)")
        if p == "integration":
            for q in packages:
                add(q, "applies every owner's --final request and runs every check (contract 7.3, 9)")
        ordered = sorted(why, key=lambda q: (round_of[q], position[q]))
        return ordered, {q: sorted(set(why[q])) for q in ordered}

    # --- package objects
    item_by_pkg = {p: [it for it in items if it["pkg"] == p] for p in packages}
    out_pkgs = []
    selections = {}
    for p in packages:
        deps, deps_why = deps_of(p)
        own_stages = [s for s in stages if stage_owner.get(s) == p]
        last = own_stages[-1] if own_stages else None
        acc, acc_notes = acceptance(p, docs, own_stages, last, xref_on)
        sel = select_sections(p, docs, pkg_files, index["files"], server_pkgs, deps)
        selections[p] = sel
        reads = selection_reads(sel, docs)
        its = item_by_pkg[p]
        by_file = {}
        for it in its:
            by_file[it["file"]] = by_file.get(it["file"], 0) + 1
        mod = p.replace("-", "_")
        out_pkgs.append({
            "name": p,
            "round": round_of[p],
            "land_order": land_order[p],
            "spec_files": [f"plan/spec/{f}" for f in pkg_files[p]],
            "stages": own_stages,
            "owns": [path for path, _ in owns.get(p, [])],
            "owns_by_action": {a: [path for path, act in owns.get(p, []) if act == a]
                               for a in ("change", "new", "delete")},
            "plan_files": [f"plan/spec/read/{p}.md", f"plan/notes/{p}.md", f"plan/deliveries/{p}.md",
                           f"plan/wip/{p}.bundle", f"plan/requests/{p}--<n>.md", f"plan/requests/{p}--final.md"],
            "schema_part": f"tahoemap/schema_parts/{mod}.py",
            "reads": reads,
            "items": {"count": len(its), "by_file": dict(sorted(by_file.items())),
                      "ids": [it["id"] for it in its]},
            "depends_on": deps,
            "depends_on_why": deps_why,
            "acceptance": acc,
            "acceptance_notes": acc_notes,
            "reading_file": f"plan/spec/read/{p}.md",
        })

    # --- write
    if not check_only:
        os.makedirs(READ, exist_ok=True)
        with open(os.path.join(SPEC, "packages.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(out_pkgs, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
        for obj in out_pkgs:
            text = render(obj, docs, selections[obj["name"]], item_by_pkg[obj["name"]], pkg_files, audits)
            with open(os.path.join(READ, obj["name"] + ".md"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        for name in os.listdir(READ):
            if name.endswith(".md") and name[:-3] not in packages:
                problem(f"plan/spec/read/{name}: no package of contract 7.1 has this name (stale file)")
        verify_outputs(packages, items)

    # --- report
    print(f"spec files: {', '.join(sorted(docs))}")
    print(f"packages (contract 7.1): {len(packages)}; item headings: {len(items)}; audit ids: {len(audits)}")
    for obj in out_pkgs:
        print(f"  {obj['name']:<18} round {obj['round']}  items {obj['items']['count']:>4}  owns "
              f"{len(obj['owns']):>3}  reads {len(obj['reads']):>3}  depends_on {','.join(obj['depends_on']) or '-'}"
              f"  acceptance {len(obj['acceptance'])}")
    if WARNINGS:
        print(f"WARN (spec texts differ; not used by the split): {len(WARNINGS)}")
        for w in WARNINGS:
            print("  " + w)
    if PROBLEMS:
        print(f"INCONSISTENT: {len(PROBLEMS)}")
        for p in PROBLEMS:
            print("  " + p)
        return 1
    print("checks: PASS (0 inconsistencies)")
    return 0


def fname_area_shared(p, pkg_files):
    return any(len([q for q in pkg_files if f in pkg_files[q]]) > 1 for f in pkg_files[p])


# ---------------------------------------------------------------------------------------------------------------
# Rendering


def copy_block(doc, a, b, out):
    a, b = doc.trimmed(a, b)
    out.append(f"[source: plan/spec/{doc.name} lines {a + 1}-{b}]")
    out.append("")
    out.extend(doc.lines[a:b])
    out.append("")


def render_selection(sel, docs, files, out):
    for fname in files:
        doc = docs[fname]
        chosen = sel.files.get(fname, {})
        if not chosen:
            continue
        out.append(f"**From `plan/spec/{fname}`** ({doc.title})")
        out.append("")
        if "preamble" in chosen:
            copy_block(doc, *doc.preamble, out)
        for sec in doc.sections:
            if sec.num not in chosen:
                continue
            subs = chosen[sec.num]
            if subs is None:
                copy_block(doc, sec.start, sec.end, out)
                continue
            copy_block(doc, sec.start, doc.intro_end(sec), out)
            for c in sec.children:
                if c.num in subs:
                    copy_block(doc, c.start, c.end, out)


def render(obj, docs, sel, its, pkg_files, audits):
    p = obj["name"]
    own = [f.split("/")[-1] for f in obj["spec_files"]]
    out = []
    out.append(f"# Reading file: package `{p}` (round {obj['round']})")
    out.append("")
    out.append("Generated by `plan/split_spec.py` from `plan/spec/*.md`; do not edit (rerun the script). This file is "
               "the package's spec input (contract 8.1 step 1): its area sections, every disposition heading that "
               "names it in any area file (\"Dispositions written in other area files\" for those outside its own "
               "area file), and the contract sections every package needs. Where an area file and the contract "
               "differ, the contract holds. Also binding: `plan/brief.md` section 1 (the user's requests, verbatim).")
    out.append("")
    out.append("Parts: A package entry; B common contract sections; C area sections; D sections of other area files "
               "(the reason for each is listed in Part A); E item entries.")
    out.append("")
    out.append("# Part A - Package entry (from `plan/spec/packages.json`)")
    out.append("")
    out.append(f"- name: `{p}`; round {obj['round']}; land order in the round: {obj['land_order']} "
               "(contract 7.1, 8.2)")
    out.append(f"- spec files: {', '.join('`' + f + '`' for f in obj['spec_files'])}")
    out.append(f"- stages owned: {', '.join(obj['stages']) or 'none'}")
    out.append(f"- schema part (marks the package landed, contract 6.1): `{obj['schema_part']}`")
    for act, label in (("change", "changed"), ("new", "created"), ("delete", "deleted")):
        lst = obj["owns_by_action"][act]
        out.append(f"- files {label} ({len(lst)}): " + (", ".join(f"`{x}`" for x in lst) if lst else "none"))
    out.append(f"- plan files: {', '.join('`' + x + '`' for x in obj['plan_files'])}")
    out.append("- depends on (packages that land before it and whose files or APIs it uses):")
    for q in obj["depends_on"]:
        out.append(f"  - `{q}`: {'; '.join(obj['depends_on_why'][q])}")
    if not obj["depends_on"]:
        out.append("  - none")
    per_file = ", ".join(f"{k}: {v}" for k, v in obj["items"]["by_file"].items())
    out.append(f"- items: {obj['items']['count']} ({per_file})")
    out.append("- acceptance commands (contract 9 with the package's acceptance section; run from the repository "
               "root):")
    out.append("")
    out.append("```")
    out.extend(obj["acceptance"])
    out.append("```")
    out.append("")
    if obj["acceptance_notes"]:
        out.append("- acceptance notes:")
        for n in obj["acceptance_notes"]:
            out.append(f"  - {n}")
    out.append("- sections in this file:")
    for r in obj["reads"]:
        out.append(f"  - `{r['file']}` {r['section']} {r['title'] if r['section'] != 'preamble' else ''}".rstrip()
                   + f" (lines {r['lines'][0]}-{r['lines'][1]}; {r['why']})")
    out.append("")
    out.append("# Part B - Common contract sections (`plan/spec/01-contract.md`)")
    out.append("")
    render_selection(sel, docs, [CONTRACT_FILE], out)
    out.append("# Part C - Area sections")
    out.append("")
    area = [f for f in own if f != CONTRACT_FILE]
    if area:
        render_selection(sel, docs, area, out)
    else:
        out.append("The contract sections of Part B are this package's area sections.")
        out.append("")
    out.append("# Part D - Sections of other area files (reasons in Part A, \"sections in this file\")")
    out.append("")
    others = [f for f in sorted(sel.files) if f not in own and f != CONTRACT_FILE]
    if others:
        render_selection(sel, docs, others, out)
    else:
        out.append("None.")
        out.append("")
    out.append(f"# Part E - Item entries naming this package ({len(its)})")
    out.append("")
    notes149 = parse_149(docs)
    groups = [(f, [it for it in its if it["file"] == f]) for f in own] + \
             [(f, [it for it in its if it["file"] == f]) for f in sorted({it["file"] for it in its}) if f not in own]
    first_own = first_other = True
    for fname, lst in groups:
        if not lst:
            continue
        doc = docs[fname]
        if fname in own and first_own:
            out.append(f"## Dispositions in the package's own area file "
                       f"({sum(1 for it in its if it['file'] in own)})")
            out.append("")
            first_own = False
        if fname not in own and first_other:
            out.append(f"## Dispositions written in other area files "
                       f"({sum(1 for it in its if it['file'] not in own)})")
            out.append("")
            first_other = False
        out.append(f"### Items in `{fname}` ({len(lst)})")
        out.append("")
        seen_sec = set()
        last_sub = None
        for it in lst:
            sec = it["section"]
            if sec is not None and id(sec) not in seen_sec:
                seen_sec.add(id(sec))
                nxt = next(i for i, _, _ in doc.heads if i > sec.start)
                a, b = doc.trimmed(sec.start + 1, nxt)
                intro = [l for l in doc.lines[a:b] if l.strip()]
                if intro:
                    out.append(f"**{fname} {sec.label()}** (how its entries are written):")
                    out.append("")
                    out.extend(intro)
                    out.append("")
            if it["sub"] is not last_sub and it["sub"] is not None:
                last_sub = it["sub"]
                n_sub = sum(1 for x in doc.items if x["sub"] is last_sub)
                n_mine = sum(1 for x in lst if x["sub"] is last_sub)
                out.append(f"**{fname} {last_sub.label()}: {n_mine} of {n_sub} entries name this package**")
                out.append("")
            a, b = doc.trimmed(it["start"], it["end"])
            out.extend(doc.lines[a:b])
            out.append("")
            aud = audits.get(it["id"])
            if aud:
                out.append(f"[split: audit entry `plan/spec/{aud[0]}` line {aud[1]}: {aud[2]}]")
            else:
                out.append("[split: no audit entry (item found while writing the spec)]")
            if it["id"] in notes149:
                out.append(f"[split: 70-surfaces.md 14.9: {notes149[it['id']]}]")
            out.append("")
    if any(it["id"] in notes149 for it in its):
        doc = docs["70-surfaces.md"]
        sec = doc.find("14.9")
        out.append("## The list of 70-surfaces.md 14.9 (surface side of items disposed in 60-validate-genotype.md)")
        out.append("")
        copy_block(doc, sec.start, sec.end, out)
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out) + "\n"


def parse_149(docs):
    doc = docs.get("70-surfaces.md")
    sec = doc.find("14.9") if doc else None
    notes = {}
    if sec is None:
        return notes
    for line in doc.lines[sec.start + 1: sec.end]:
        m = re.match(r"^- ([A-Z][A-Z-]*-\d+) \((.*)\)\.?$", line)
        if m:
            notes[m.group(1)] = m.group(2)
    return notes


def verify_outputs(packages, items):
    names = sorted(os.listdir(READ))
    for p in packages:
        if f"{p}.md" not in names:
            problem(f"plan/spec/read/{p}.md missing")
    expected = {}
    for it in items:
        line = f"#### {it['id']} — {it['disp']} — package `{it['pkg']}`"
        expected[line] = it["pkg"]
    found = {}
    for name in names:
        if not name.endswith(".md"):
            continue
        with open(os.path.join(READ, name), encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        fence = False
        for i, line in enumerate(lines):
            if FENCE.match(line):
                fence = not fence
                continue
            if fence:
                continue
            if ITEM.match(line):
                found.setdefault(line, []).append(name[:-3])
                if line not in expected:
                    problem(f"plan/spec/read/{name}:{i + 1}: item heading not in the spec: {line}")
            elif ITEM_LIKE.match(line):
                problem(f"plan/spec/read/{name}:{i + 1}: item-like heading of another format: {line}")
    for line, pkg in expected.items():
        got = found.get(line, [])
        if got != [pkg]:
            problem(f"item heading in reading files {got or 'none'}, expected exactly [{pkg}]: {line}")
    print(f"reading files: {len([n for n in names if n.endswith('.md')])}; item headings placed: "
          f"{sum(len(v) for v in found.values())} of {len(expected)} (each in exactly one file: "
          f"{sum(1 for l, p in expected.items() if found.get(l) == [p])})")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
