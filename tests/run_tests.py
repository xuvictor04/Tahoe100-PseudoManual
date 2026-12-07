#!/usr/bin/env python3
"""run_tests.py - the pipeline on synthetic data with planted answers, the legacy check blocks, the legacy scripts and
every discovered test (contract 6.2, 8.5, 8.6; 80-harness-docs section 8).

    python3 tests/run_tests.py [--workdir W] [--seed 0 | --seeds 0,1,2] [--regen] [--reuse] [--integration]
            [--only PATTERN] [--list-blocks [--write]] [--list-tests] [--variant N|K] [--json PATH]

Steps of one run (one seed):
1. Data: tests/make_synthetic_tahoe.py writes <W>/data_seed<S> when the cache key changes (sha1 over the generator,
   tahoe_meta_snapshot.py, every tests/synth_plants/*.py, the generator arguments and the seed; --regen forces it).
   The reference cache copy <W>/reference_cache_seed<S> is refreshed from tests/fixtures/reference_cache.
2. OUT: <W>/out_seed<S> removed, then `python -m tahoemap run --redo --data D --out OUT` with the base options
   (--min-cells 10 --offline --dims 32 --reference-cache <copy> --memory-gb <TAHOEMAP_TEST_MEMORY_GB, default 6>;
   options the cli does not have yet are left out and listed), plus --truth while tahoemap.validate is legacy. The
   console goes to <W>/logs/pipeline_seed<S>.log. --reuse keeps OUT when <W>/out_seed<S>.key (data key, options,
   git HEAD, sha1 of git diff) matches.
3. The legacy check blocks of checks.py, test_fix_back.py, test_direction.py, test_surfaces.py, test_explorer.py
   and test_explorer_browser.py (block id <file stem>::<block name>; tests/retire/blocks.tsv), through the retire
   runner (tests/retire/*.txt).
4. LEGACY_SCRIPTS (scripts without a TEST dict) as blocks.
5. Every tests/test_*.py with a module-level TEST dict: run(ctx) -> [(check name, value) or Result].
6. <W>/test_results.json (format 2) and the summary line; exit 1 on any FAIL (in integration mode also on any SKIP of
   a required check, LEGACY or RETIRED_PENDING).

Statuses: PASS, FAIL, SKIP (reason required), WARN (only for the blocks of _helpers.NON_REQUIRED_WARN), LEGACY,
RETIRED, RETIRED_PENDING. Integration mode: --integration or TAHOEMAP_INTEGRATION=1.
"""

import argparse
import ast
import fnmatch
import glob
import hashlib
import importlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (REPO, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures", "reference_cache")
RETIRE_DIR = os.path.join(HERE, "retire")
BLOCKS_TSV = os.path.join(RETIRE_DIR, "blocks.tsv")
BLOCKS_HEADER = ["block_id", "file", "e1e107c_lines", "owner", "aliases", "required", "platform"]
PACKAGE_ROUND = {"contract": 1, "harness": 1, "core": 2, "surfaces-base": 2, "tables": 3, "reference": 3, "space": 4,
                 "docs": 4, "comparisons": 5, "xref": 5, "validate-genotype": 6, "vault": 6, "map": 7, "lookups": 7,
                 "explorer-data": 8, "explorer-app": 8, "integration": 9}
TEST_KEYS = {"package": tuple(PACKAGE_ROUND), "kind": ("unit", "output", "pipeline"),
             "required": ("land", "integration"), "platform": H.PLATFORMS}
# scripts without a TEST dict (80-harness-docs 8.6): (file, owner, how)
LEGACY_SCRIPTS = [("test_mechanisms.py", "xref", "subprocess"), ("test_tables_rules.py", "tables", "subprocess"),
                  ("test_relations_rules.py", "space", "subprocess"),
                  ("test_validate_rules.py", "validate-genotype", "subprocess"), ("test_port.py", "core", "subprocess"),
                  ("test_export.py", "explorer-data", "import"), ("test_windows.py", "harness", "import")]
PORT_GIT_MESSAGE = "cannot read"
# owner of a checks.py block by its stage (80-harness-docs 8.4)
STAGE_OWNER = {"build": "core", "effects": "core", "tensor": "core", "run": "core", "code": "core", "tables": "tables",
               "embed": "space", "relations": "space", "graph": "space", "direction": "comparisons",
               "reference": "reference", "validate": "validate-genotype", "vault": "vault", "map": "map",
               "query": "lookups", "explorer": "explorer-data", "export": "explorer-data", "fix-back": "harness",
               "surfaces": "harness"}
FIX_BACK_OWNER = {"value_marks": "vault", "per_line_rise": "tables", "baseline_absent": "comparisons",
                  "coabsent_distance": "comparisons", "changed_notes": "comparisons", "dose_response_tier": "tables",
                  "class_plural": "xref", "selective_lines": "vault", "unknown_mechanism": "xref",
                  "report_words": "validate-genotype", "compara_progress": "reference", "chembl_progress": "reference",
                  "pubchem_failed": "reference", "f2": "tables", "f1": "vault", "map_page": "map",
                  "report": "validate-genotype", "direction_notes": "comparisons", "tahoe_fallback": "xref"}
OUTPUT_FILES = ("checks", "test_fix_back", "test_direction", "test_surfaces", "test_explorer", "test_explorer_browser")
REMOVED_PIPELINE_LOG = "pipeline_console.log"         # the e1e107c log inside OUT (now <W>/logs)


def integration_mode(flag=False):
    return bool(flag) or os.environ.get("TAHOEMAP_INTEGRATION", "") not in ("", "0")


# ================================================================================================== legacy blocks
def _e1e_text(rel):
    git = shutil.which("git")
    if not git:
        return None
    r = subprocess.run([git, "-C", REPO, "show", f"{H.E1E107C}:{rel}"], capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def _str_value(node):
    """The text of a string literal (implicit concatenation included); f-strings with their {...} parts kept."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        out = []
        for v in node.values:
            if isinstance(v, ast.Constant):
                out.append(str(v.value))
            else:
                out.append("{" + ast.unparse(v.value) + "}")
        return "".join(out)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _str_value(node.left), _str_value(node.right)
        return a + b if a is not None and b is not None else None
    return None


def _checks_blocks(text):
    """checks.py: every check(stage, text, fn) call with a literal text -> (name, stage, lineno, end_lineno)."""
    tree = ast.parse(text)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "check" \
                and len(node.args) >= 3:
            st, tx = _str_value(node.args[0]), _str_value(node.args[1])
            if st is None or tx is None:
                continue
            out.append((tx, st, node.lineno, node.end_lineno))
    out.sort(key=lambda x: x[2])
    seen, res = {}, []
    for tx, st, a, b in out:
        k = seen.get(tx, 0) + 1
        seen[tx] = k
        res.append((tx if k == 1 else f"{tx} #{k}", st, a, b, [f"{st}: {tx}"]))
    return res


def _list_pairs(node):
    """[(label, function name)] of a list literal of (label, fn) tuples; fn a Name or a lambda calling a Name."""
    out = []
    if not isinstance(node, ast.List):
        return out
    for el in node.elts:
        if isinstance(el, ast.Tuple) and len(el.elts) >= 2:
            lab = _str_value(el.elts[0])
            fn = el.elts[1]
            name = None
            if isinstance(fn, ast.Name):
                name = fn.id
            elif isinstance(fn, ast.Lambda) and isinstance(fn.body, ast.Call) and isinstance(fn.body.func, ast.Name):
                name = fn.body.func.id
            if lab is not None and name:
                out.append((lab, name))
    return out


def _func_lines(tree):
    lines = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines.setdefault(node.name, (node.lineno, node.end_lineno))
    return lines


def _fix_back_blocks(text):
    tree = ast.parse(text)
    fl = _func_lines(tree)
    res = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "UNIT" for t in node.targets):
            for lab, name in _list_pairs(node.value):
                res.append((name, fl.get(name, (0, 0)), [lab]))
        if isinstance(node, ast.FunctionDef) and node.name == "output_checks":
            inner = {n.name: (n.lineno, n.end_lineno) for n in node.body if isinstance(n, ast.FunctionDef)}
            for st in node.body:
                if isinstance(st, ast.Return):
                    for lab, name in _list_pairs(st.value):
                        res.append((name, inner.get(name, (0, 0)), [lab]))
    return res


def _surfaces_blocks(text):
    tree = ast.parse(text)
    fl = _func_lines(tree)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in ("check", "blocks"):
            for st in ast.walk(node):
                if isinstance(st, ast.Assign) and isinstance(st.value, ast.List):
                    pairs = _list_pairs(st.value)
                    if pairs:
                        merged = {}
                        for lab, name in pairs:
                            merged.setdefault(name, []).append(lab)
                        return [(name, fl.get(name, (0, 0)), labs) for name, labs in merged.items()]
    return []


def _checks_list_blocks(text, var="CHECKS"):
    tree = ast.parse(text)
    fl = _func_lines(tree)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == var for t in node.targets):
            return [(name, fl.get(name, (0, 0)), [lab]) for lab, name in _list_pairs(node.value)]
    return []


def _case_blocks(text, main_names=None):
    """Case functions (decorated with @case) in the order main() calls them."""
    tree = ast.parse(text)
    cases = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and any(isinstance(d, ast.Name) and d.id == "case"
                                                     for d in node.decorator_list):
            cases[node.name] = (node.lineno, node.end_lineno)
    order = []
    for node in tree.body:             # a module CASES tuple of names (the block order of block_session)
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "CASES" for t in node.targets):
            try:
                order = [c for c in ast.literal_eval(node.value) if c in cases]
            except ValueError:
                order = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == (main_names or "main"):
            for st in ast.walk(node):
                if isinstance(st, ast.Call) and isinstance(st.func, ast.Name) and st.func.id in cases:
                    if st.func.id not in order:
                        order.append(st.func.id)
                if isinstance(st, ast.Tuple):
                    for el in st.elts:
                        if isinstance(el, ast.Name) and el.id in cases and el.id not in order:
                            order.append(el.id)
    order += [c for c in cases if c not in order]
    return [(c, cases[c], []) for c in order]


def _direction_blocks(text):
    """test_direction.py (comparisons): the case names of check (its first result), tier_checks and v5_checks."""
    tree = ast.parse(text)
    res = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in ("check", "tier_checks", "v5_checks"):
            for st in ast.walk(node):
                if isinstance(st, ast.Call) and isinstance(st.func, ast.Attribute) and st.func.attr == "append" \
                        and st.args and isinstance(st.args[0], ast.Tuple) and st.args[0].elts:
                    lab = _str_value(st.args[0].elts[0])
                    if lab is not None:
                        res.append((lab, (st.lineno, st.end_lineno), []))
    return res


def _blocks_of(stem, text):
    if stem == "checks":
        return [(n, (a, b), al, STAGE_OWNER.get(st, "harness")) for n, st, a, b, al in _checks_blocks(text)]
    if stem == "test_fix_back":
        return [(n, ln, al, FIX_BACK_OWNER.get(n, "harness")) for n, ln, al in _fix_back_blocks(text)]
    if stem == "test_surfaces":
        def own(n):
            for p, o in (("links", "explorer-data"), ("map_", "map"), ("validation_", "validate-genotype"),
                         ("vault_", "vault"), ("query_", "lookups"), ("lookup_", "lookups")):
                if n.startswith(p):
                    return o
            return "harness"
        return [(n, ln, al, own(n)) for n, ln, al in _surfaces_blocks(text)]
    if stem == "test_explorer":
        return [("setup", (0, 0), ["set-up: read the explorer (or build it in a copy)"], "explorer-data")] + \
            [(n, ln, al, "explorer-data") for n, ln, al in _checks_list_blocks(text)]
    if stem == "test_explorer_browser":
        return [(n, ln, al, "explorer-app") for n, ln, al in _checks_list_blocks(text)]
    if stem == "test_export":
        return [(n, ln, al, "explorer-data") for n, ln, al in _case_blocks(text)]
    if stem == "test_windows":
        return [(n, ln, al, "harness") for n, ln, al in _case_blocks(text)]
    if stem == "test_direction":
        return [(n, ln, al, "comparisons") for n, ln, al in _direction_blocks(text)]
    return []


LEGACY_FILES = ("checks", "test_fix_back", "test_direction", "test_surfaces", "test_explorer",
                "test_explorer_browser", "test_export", "test_windows")
PLATFORM_BLOCKS = {"test_export::publish_ps1_end_to_end": "windows", "test_windows::launcher_stop": "posix",
                   "test_windows::real_os": "windows"}


def legacy_blocks(with_lines=True):
    """The inventory of legacy blocks (blocks.tsv rows) from the current files; e1e107c line ranges from the e1e107c
    version of each file (blocks new in round 1 get '-')."""
    rows = []
    for stem in LEGACY_FILES:
        path = os.path.join(HERE, stem + ".py")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            cur = _blocks_of(stem, fh.read())
        old = {}
        if with_lines:
            t = _e1e_text(f"tests/{stem}.py")
            if t:
                for n, ln, _al, _o in _blocks_of(stem, t):
                    old.setdefault(n, ln)
        for n, ln, al, owner in cur:
            bid = f"{stem}::{n}"
            a, b = old.get(n, (0, 0))
            rows.append({"block_id": bid, "file": f"tests/{stem}.py", "e1e107c_lines": f"{a}-{b}" if a else "-",
                         "owner": owner, "aliases": " | ".join(al), "required": "land",
                         "platform": PLATFORM_BLOCKS.get(bid, "any")})
    return rows


def write_blocks_tsv(rows, path=BLOCKS_TSV):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\t".join(BLOCKS_HEADER) + "\n")
        for r in rows:
            fh.write("\t".join(str(r[k]).replace("\t", " ") for k in BLOCKS_HEADER) + "\n")
    os.replace(tmp, path)


def read_blocks_tsv(path=BLOCKS_TSV):
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as fh:
        head = fh.readline().rstrip("\n").split("\t")
        for ln in fh:
            if ln.strip():
                rows.append(dict(zip(head, ln.rstrip("\n").split("\t"))))
    return rows


# ================================================================================================== retire runner
class RetireEntry:
    def __init__(self, file, lineno, block, replacement, until, reasons):
        self.file, self.lineno = file, lineno
        self.block, self.replacement, self.until, self.reasons = block, replacement, until, reasons
        self.match = None

    def where(self):
        return f"{os.path.basename(self.file)}:{self.lineno}"


def read_retire(folder=RETIRE_DIR):
    """(entries, problems): every line of tests/retire/*.txt (block id, replacement, until, reasons)."""
    entries, problems = [], []
    for path in sorted(glob.glob(os.path.join(folder, "*.txt"))):
        with open(path, encoding="utf-8") as fh:
            for i, ln in enumerate(fh, 1):
                s = ln.rstrip("\n")
                if not s.strip() or s.lstrip().startswith("#"):
                    continue
                parts = s.split("\t")
                if len(parts) != 4 or not all(p.strip() for p in parts):
                    problems.append(f"{os.path.basename(path)}:{i}: malformed (4 tab-separated fields needed): {s!r}")
                    continue
                e = RetireEntry(path, i, *[p.strip() for p in parts])
                if e.replacement != "-" and not re.match(r"^[A-Za-z0-9_]+::.+", e.replacement):
                    problems.append(f"{e.where()}: replacement {e.replacement!r} is not <test file stem>::<check>")
                    continue
                if e.until != "-" and e.until not in PACKAGE_ROUND and e.until != "explorer-export":
                    problems.append(f"{e.where()}: until {e.until!r} is not a package")
                    continue
                entries.append(e)
    return entries, problems


def match_entries(entries, blocks):
    """Sets entry.match to the block id; returns the problems (no match, several matches)."""
    ids = {}
    for b in blocks:
        ids[b["block_id"]] = b["block_id"]
        for a in [x.strip() for x in (b.get("aliases") or "").split(" | ") if x.strip()]:
            stem = b["block_id"].split("::", 1)[0]
            ids.setdefault(f"{stem}::{a}", b["block_id"])
            ids.setdefault(a, b["block_id"])
    problems = []
    for e in entries:
        if e.block in ids:
            e.match = ids[e.block]
            continue
        stem, sep, rest = e.block.partition("::")
        if not sep or len(rest) < 20:
            problems.append(f"{e.where()}: {e.block!r} matches no block (a prefix needs >= 20 characters after ::)")
            continue
        hits = {v for k, v in ids.items() if k.startswith(e.block)}
        if len(hits) == 1:
            e.match = hits.pop()
        else:
            problems.append(f"{e.where()}: {e.block!r} matches {len(hits)} blocks" +
                            (f" ({sorted(hits)[:4]})" if hits else ""))
    return problems


DELETED_FEATURE = re.compile(r"\bD3\b|DIRECTION-\d+|deleted|direction", re.I)


def retired_status(entry, results_by_id, test_files):
    """(status, detail) of a retired block (contract 8.6; 80-harness-docs 8.5 step 4)."""
    if entry.replacement == "-":
        if DELETED_FEATURE.search(entry.reasons):
            return "RETIRED", f"retired ({entry.reasons}; no replacement: deleted feature)"
        return "FAIL", f"retired without a replacement but {entry.reasons!r} names no deleted feature (D3)"
    stem = entry.replacement.split("::", 1)[0]
    if stem not in test_files:
        return "RETIRED_PENDING", f"replacement {entry.replacement} not written yet ({entry.reasons})"
    r = results_by_id.get(entry.replacement)
    if r is None:
        return "FAIL", f"replacement {entry.replacement} did not run in this run"
    if r.status == "PASS":
        return "RETIRED", f"replaced by {entry.replacement} (PASS)"
    return "FAIL", f"replacement {entry.replacement} is {r.status}: {str(r.detail)[:300]}"


# ================================================================================================== the run
class Runner:
    """Collects Results; the check callback of the legacy files maps (stage, text) to a block id and applies the
    retire entries."""

    def __init__(self, integration, only=None, landed=()):
        self.results = []
        self.integration = integration
        self.only = only
        self.landed = set(landed)
        self.blocks = {b["block_id"]: b for b in read_blocks_tsv()}
        self.entries, self.problems = read_retire()
        self.problems += match_entries(self.entries, list(self.blocks.values()) or legacy_blocks(False))
        self.retired = {}
        for e in self.entries:
            if e.match and not (e.until != "-" and (e.until in self.landed or
                                                    (e.until == "explorer-export" and "explorer-app" in self.landed))):
                self.retired.setdefault(e.match, e)
        self.deferred = []                     # retired blocks resolved after the discovered tests ran
        self._seen = {}
        self.stage = ""

    def wanted(self, block):
        return self.only is None or fnmatch.fnmatchcase(block, self.only)

    def add(self, r, echo=True):
        self.results.append(r)
        if echo:
            H.print_result(r)

    def block_info(self, bid):
        b = self.blocks.get(bid, {})
        return b.get("owner", "harness"), b.get("platform", "any") or "any"

    def run(self, bid, fn, *args, **kw):
        """One block: retired -> deferred status; else run fn through _helpers.run_block."""
        if not self.wanted(bid):
            return None
        owner, platform = self.block_info(bid)
        stem = bid.split("::", 1)[0]
        if bid in self.retired:
            r = H.Result(stem, bid, "RETIRED_PENDING", "", 0.0, "land", owner, platform)
            self.deferred.append((r, self.retired[bid]))
            self.results.append(r)
            return r
        r = H.run_block(bid, fn, *args, required="land", package=owner, platform=platform, test=stem, **kw)
        self.add(r)
        return r

    def check(self, stage, text, fn, block=None, aliases=()):
        """The legacy files' check(stage, text, fn): block id checks::<text> (repeats ' #n') unless block is given."""
        if block is None:
            k = self._seen.get(text, 0) + 1
            self._seen[text] = k
            block = f"checks::{text}" if k == 1 else f"checks::{text} #{k}"
        return self.run(block, fn)

    def skip_file_blocks(self, stems, reason):
        for bid, b in self.blocks.items():
            if bid.split("::", 1)[0] in stems and self.wanted(bid):
                st = "SKIP" if not self.integration else "FAIL"
                self.add(H.Result(bid.split("::", 1)[0], bid, st, reason, 0.0, "land", b.get("owner", "harness"),
                                  b.get("platform", "any")))

    def resolve_retired(self):
        by_id = {r.block: r for r in self.results}
        tests = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(HERE, "test_*.py"))}
        for r, e in self.deferred:
            r.status, r.detail = retired_status(e, by_id, tests)
            H.print_result(r)


def ensure_data(work, seed, gen_args=(), regen=False):
    """<work>/data_seed<S> made when its key changes; returns (data folder, key, made)."""
    data = os.path.join(work, f"data_seed{seed}")
    h = hashlib.sha1()
    files = [os.path.join(HERE, "make_synthetic_tahoe.py"), os.path.join(HERE, "tahoe_meta_snapshot.py")]
    files += sorted(glob.glob(os.path.join(HERE, "synth_plants", "*.py")))
    for f in files:
        with open(f, "rb") as fh:
            h.update(os.path.basename(f).encode() + b"\0" + fh.read().replace(b"\r\n", b"\n"))
    h.update(json.dumps([str(a) for a in gen_args]).encode())
    key = f"{h.hexdigest()}-{seed}"
    stamp = os.path.join(data, "generator.key")
    old = None
    if os.path.exists(stamp):
        with open(stamp, encoding="utf-8") as fh:
            old = fh.read()
    made = regen or old != key
    if made:
        print(f"Generating synthetic data (seed {seed}) in {data} ...", flush=True)
        if os.path.isdir(data):
            H.remove_tree(data)
        os.makedirs(os.path.join(work, "logs"), exist_ok=True)
        glog = os.path.join(work, "logs", f"generator_seed{seed}.log")
        if os.path.exists(glog):
            os.remove(glog)
        info = H.run_streamed([sys.executable, os.path.join(HERE, "make_synthetic_tahoe.py"), data, "--seed",
                               str(seed), *gen_args], glog, cwd=REPO)
        if info.code != 0:
            raise RuntimeError(f"generator exit code {info.code} (log {glog})")
        with open(stamp, "w", encoding="utf-8") as fh:
            fh.write(key)
    return data, key, made


def fresh_cache(work, seed, src=FIXTURES, name=None):
    if not os.path.isdir(src):
        return None
    dst = os.path.join(work, name or f"reference_cache_seed{seed}")
    if os.path.lexists(dst):
        H.remove_tree(dst)
    shutil.copytree(src, dst)
    return dst


def validate_legacy():
    return not H.stage_converted("validate")


def pipeline_argv(data, out, cache):
    opts, dropped = H.base_options(cache or "")
    if not cache:
        i = opts.index("--reference-cache") if "--reference-cache" in opts else -1
        if i >= 0:
            del opts[i:i + 2]
    argv = [sys.executable, "-m", "tahoemap", "run", "--redo", "--data", data, "--out", out, *opts]
    if validate_legacy():
        argv += ["--truth", os.path.join(data, "ground_truth.json")]
    return argv, dropped


def _run_key(data_key, argv):
    head, diff = H.git_state()
    return json.dumps({"data": data_key, "argv": [a for a in argv[3:] if not os.path.isabs(a)], "head": head,
                       "diff": diff}, sort_keys=True)


def run_pipeline(work, seed, data, data_key, out, cache, reuse=False, tag=""):
    """(ok, detail): OUT made fresh (or kept with --reuse when its key matches)."""
    argv, dropped = pipeline_argv(data, out, cache)
    key = _run_key(data_key, argv)
    kpath = out + ".key"
    if reuse and os.path.exists(kpath) and os.path.isdir(out):
        with open(kpath, encoding="utf-8") as fh:
            if fh.read() == key:
                return True, f"reused {out} (key matches)"
    if os.path.lexists(out):
        H.remove_tree(out)
    if os.path.exists(kpath):
        os.remove(kpath)
    log = os.path.join(work, "logs", f"pipeline_seed{seed}{tag}.log")
    if os.path.exists(log):
        os.remove(log)
    print("Running:", " ".join(argv), flush=True)
    info = H.run_streamed(argv, log, cwd=REPO)
    detail = (f"exit code {info.code} in {info.seconds / 60:.1f} min, peak {(info.peak_rss_bytes or 0) / 1e6:.0f} MB "
              f"(log {log})" + (f"; options the cli does not have yet: {' '.join(dropped)}" if dropped else ""))
    print("  pipeline " + detail, flush=True)
    if info.code == 0:
        with open(kpath, "w", encoding="utf-8") as fh:
            fh.write(key)
    else:
        with open(log, encoding="utf-8", errors="replace") as fh:
            print(fh.read()[-3000:], flush=True)
    return info.code == 0, detail


# ------------------------------------------------------------------------------------------- legacy file blocks
def browser_ready():
    try:
        with H.browser():
            return True, ""
    except H.Skip as e:
        return False, e.reason
    except H.BLOCK_ERRORS as e:  # noqa: BLE001
        return False, f"browser: {type(e).__name__}: {e}"


def legacy_output_blocks(runner, ctx):
    """checks.run_all (with test_fix_back, test_direction, test_surfaces, test_explorer) and the browser blocks."""
    try:
        import checks
    except H.BLOCK_ERRORS as e:  # noqa: BLE001
        runner.add(H.Result("checks", "checks::import", "FAIL", f"{type(e).__name__}: {e}", 0.0))
        return
    try:
        checks.run_all(ctx.out, ctx.data, ctx.truth, runner.check, planted=ctx.planted())
    except H.BLOCK_ERRORS as e:  # noqa: BLE001
        runner.add(H.Result("checks", "checks::run_all", "FAIL", f"{type(e).__name__}: {e}\n{traceback.format_exc()}",
                            0.0))
    browser_blocks(runner, ctx)


def browser_blocks(runner, ctx):
    stem = "test_explorer_browser"
    if not os.path.exists(os.path.join(HERE, stem + ".py")):
        return
    ok, why = browser_ready()
    if not ok:
        runner.skip_file_blocks({stem}, why)
        return
    try:
        mod = importlib.import_module(stem)
    except H.BLOCK_ERRORS as e:  # noqa: BLE001
        runner.add(H.Result(stem, f"{stem}::import", "FAIL", f"{type(e).__name__}: {e}", 0.0, "land", "explorer-app"))
        return
    mod.check(ctx.out, ctx.data, report=runner.check)


def _parse_script_lines(text):
    out = []
    for ln in text.splitlines():
        mm = re.match(r"^\s*\[(PASS|FAIL|SKIP|WARN)\]\s+(.*?)(?:\s+--\s+(.*))?$", ln)
        if mm:
            out.append((mm.group(1), mm.group(2).strip(), (mm.group(3) or "").strip()))
    return out


def legacy_scripts(runner, ctx):
    for name, owner, how in LEGACY_SCRIPTS:
        path = os.path.join(HERE, name)
        stem = name[:-3]
        if not os.path.exists(path) or _has_test_dict(path):
            continue
        if how == "import":
            import_script_blocks(runner, ctx, stem, owner)
            continue
        bid = f"{stem}::script"
        if not runner.wanted(bid) and not any(runner.wanted(f"{stem}::{x}") for x in ("*",)):
            continue
        t0 = time.time()
        log = os.path.join(ctx.workdir, "logs", f"{stem}.log")
        if os.path.exists(log):
            os.remove(log)
        info = H.run_streamed([sys.executable, path], log, cwd=REPO)
        with open(log, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        subs = _parse_script_lines(text)
        seen = {}
        for st, nm, det in subs:
            k = seen.get(nm, 0) + 1
            seen[nm] = k
            sub = f"{stem}::{nm}" + (f" #{k}" if k > 1 else "")
            if st == "WARN":
                st, det = H.to_status(sub, ("warn", det))
            runner.add(H.Result(stem, sub, st, det, 0.0, "land", owner))
        if stem == "test_port" and info.code != 0 and PORT_GIT_MESSAGE in text and "from git" in text:
            msg = next((ln for ln in text.splitlines() if PORT_GIT_MESSAGE in ln), "")
            runner.add(H.Result(stem, bid, "SKIP", f"old method files not available: {msg.strip()[:300]}",
                                time.time() - t0, "land", owner))
            continue
        fails = [s for s in subs if s[0] == "FAIL"]
        if info.code != 0 and not fails:
            st, det = "FAIL", f"exit code {info.code} with no FAIL line; {text.strip()[-400:]}"
        else:
            st = "FAIL" if info.code != 0 else "PASS"
            det = f"exit code {info.code}; {len(subs)} checks, {len(fails)} FAIL; {time.time() - t0:.0f} s"
        runner.add(H.Result(stem, bid, st, det, time.time() - t0, "land", owner))


def import_script_blocks(runner, ctx, stem, owner):
    """test_export / test_windows: each case function one block (module function blocks(ctx) -> [(name, fn)])."""
    try:
        mod = importlib.import_module(stem)
    except H.BLOCK_ERRORS as e:  # noqa: BLE001
        runner.add(H.Result(stem, f"{stem}::import", "FAIL", f"{type(e).__name__}: {e}", 0.0, "land", owner))
        return
    fn = getattr(mod, "blocks", None)
    if fn is None:
        runner.add(H.Result(stem, f"{stem}::blocks", "FAIL", "no blocks(ctx) function", 0.0, "land", owner))
        return
    try:
        with mod.block_session(ctx) as items:
            for name, f in items:
                runner.run(f"{stem}::{name}", f)
    except H.BLOCK_ERRORS as e:  # noqa: BLE001
        runner.add(H.Result(stem, f"{stem}::session", "FAIL", f"{type(e).__name__}: {e}\n{traceback.format_exc()}",
                            0.0, "land", owner))


# ------------------------------------------------------------------------------------------------ discovery
def _has_test_dict(path):
    try:
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
    except (OSError, SyntaxError):
        return False
    return any(isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TEST" for t in n.targets)
               and isinstance(n.value, ast.Dict) for n in tree.body)


def _test_dict(path):
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TEST" for t in n.targets):
            return ast.literal_eval(n.value)
    return None


def discover():
    """[(path, TEST dict, problem)] of every tests/test_*.py with a module-level TEST dict, in run order."""
    found = []
    for p in sorted(glob.glob(os.path.join(HERE, "test_*.py"))):
        if not _has_test_dict(p):
            continue
        try:
            t = _test_dict(p)
            prob = test_dict_problem(t)
        except (ValueError, SyntaxError) as e:
            t, prob = {}, f"TEST is not a literal dict: {e}"
        found.append((p, t or {}, prob))
    found.sort(key=lambda x: (PACKAGE_ROUND.get(x[1].get("package"), 99), os.path.basename(x[0])))
    return found


def test_dict_problem(t):
    if not isinstance(t, dict):
        return "TEST is not a dict"
    bad = [k for k in t if k not in TEST_KEYS]
    if bad:
        return f"unknown TEST keys {bad}"
    for k in ("package", "kind", "required"):
        if k not in t:
            return f"TEST has no {k!r}"
    for k, allowed in TEST_KEYS.items():
        if k in t and t[k] not in allowed:
            return f"TEST[{k!r}] = {t[k]!r} not in {allowed}"
    return ""


def run_discovered(runner, ctx, only_named=False):
    for path, t, prob in discover():
        stem = os.path.basename(path)[:-3]
        pkg = t.get("package", "harness")
        if prob:
            runner.add(H.Result(stem, f"{stem}::test_dict", "FAIL", prob, 0.0, "land", pkg))
            continue
        if t["required"] == "integration" and not (runner.integration or runner.only):
            continue
        plat = t.get("platform", "any")
        if plat not in ("any", H.this_platform()):
            runner.add(H.Result(stem, f"{stem}::*", "SKIP", f"platform: {plat} only", 0.0, "none", pkg, plat))
            continue
        if runner.only and not any(fnmatch.fnmatchcase(f"{stem}::{x}", runner.only) for x in ("*", "")) and \
                not fnmatch.fnmatchcase(stem, runner.only.split("::")[0]):
            continue
        t0 = time.time()
        try:
            spec = importlib.util.spec_from_file_location(stem, path)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[stem] = mod
            spec.loader.exec_module(mod)
            fn = getattr(mod, "run")
        except H.BLOCK_ERRORS as e:  # noqa: BLE001
            runner.add(H.Result(stem, f"{stem}::import", "FAIL", f"{type(e).__name__}: {e}\n{H._tb(e)}", 0.0,
                                t["required"], pkg, plat))
            continue
        print(f"\n== {stem} ({pkg}, {t['kind']})", flush=True)
        try:
            items = fn(ctx) or []
        except H.BLOCK_ERRORS as e:  # noqa: BLE001
            runner.add(H.Result(stem, f"{stem}::run", "FAIL", f"{type(e).__name__}: {e}\n{H._tb(e)}",
                                time.time() - t0, t["required"], pkg, plat))
            continue
        for it in items:
            if isinstance(it, H.Result):
                r = it
            elif isinstance(it, tuple) and len(it) == 2:
                bid = f"{stem}::{it[0]}"
                st, det = H.to_status(bid, it[1])
                r = H.Result(stem, bid, st, det, 0.0, t["required"], pkg, plat)
            else:
                r = H.Result(stem, f"{stem}::?", "FAIL", f"unrecognised item {it!r}"[:300], 0.0, t["required"],
                             pkg, plat)
            if runner.wanted(r.block) or runner.only and fnmatch.fnmatchcase(stem, runner.only.split("::")[0]):
                runner.add(r)


def check_orphans(runner):
    """A legacy file deleted by its owner: every block of it needs a retire entry (8.5 step 5)."""
    retired = {e.match for e in runner.entries if e.match}
    for bid, b in runner.blocks.items():
        f = os.path.join(REPO, b.get("file", ""))
        if b.get("file") and not os.path.exists(f) and bid not in retired:
            runner.add(H.Result("harness", "harness::orphan_blocks", "FAIL",
                                f"{bid}: its file {b['file']} is deleted and no retire entry names it", 0.0))


# ================================================================================================== one seed
def run_seed(a, seed, work):
    integ = integration_mode(a.integration)
    landed = H.landed_packages()
    runner = Runner(integ, a.only, landed)
    for p in runner.problems:
        runner.add(H.Result("harness", "harness::retire_entries", "FAIL", p, 0.0))
    os.makedirs(os.path.join(work, "logs"), exist_ok=True)
    t0 = time.time()
    data, key, _made = ensure_data(work, seed, (), a.regen)
    tag = ""
    if a.variant:
        import relabel_synthetic as RS
        vdata = os.path.join(work, f"data_seed{seed}_{a.variant}")
        vcache = os.path.join(work, f"reference_cache_seed{seed}_{a.variant}_src")
        RS.make_variant(data, vdata, a.variant, seed=seed, cache=(FIXTURES, vcache))
        data, key, tag = vdata, key + "-" + a.variant, "_" + a.variant
        cache = fresh_cache(work, seed, vcache, f"reference_cache_seed{seed}{tag}")
    else:
        cache = fresh_cache(work, seed)
    out = os.path.join(work, f"out_seed{seed}{tag}")
    with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
        truth = json.load(fh)
    ctx = H.Ctx(REPO, work, seed, data, out, truth, integ, a.variant or "", os.path.join(work, "logs"))
    ctx.landed = landed
    ok, detail = run_pipeline(work, seed, data, key, out, cache, a.reuse, tag)
    ctx.pipeline_ok = ok
    runner.add(H.Result("run_tests", "run_tests::pipeline", "PASS" if ok else "FAIL", detail, 0.0))
    if ok:
        legacy_output_blocks(runner, ctx)
    else:
        runner.skip_file_blocks(set(OUTPUT_FILES), "pipeline failed")
    legacy_scripts(runner, ctx)
    run_discovered(runner, ctx)
    runner.resolve_retired()
    check_orphans(runner)
    n = H.summary(runner.results)
    head, diff = H.git_state()
    rec = {"format": 2, "seed": seed, "variant": a.variant or "", "integration": integ, "commit": head,
           "dirty": bool(diff and diff != hashlib.sha1(b"").hexdigest()), "landed": sorted(landed), "counts": n,
           "seconds": round(time.time() - t0, 1), "results": [r.as_dict() for r in runner.results]}
    path = os.path.join(work, "test_results.json" if seed == 0 and not a.variant else
                        f"test_results_seed{seed}{tag}.json")
    H.write_json(rec, path)
    if a.json:
        H.write_json(rec, a.json)
    print(f"\n{H.summary_text(n)} (details: {path})", flush=True)
    bad = n["FAIL"] > 0
    if integ:
        bad = bad or n["LEGACY"] > 0 or n["RETIRED_PENDING"] > 0 or any(
            r.status == "SKIP" and r.required != "none" for r in runner.results)
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    ap.add_argument("--workdir", default=None, help="default $TAHOE_TEST_DIR, else <tempdir>/tahoemap_test_<hash>")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--seeds", default=None, help="comma-separated seeds, each with its own data and OUT")
    ap.add_argument("--regen", action="store_true", help="make the synthetic data again")
    ap.add_argument("--reuse", action="store_true", help="keep OUT when its key matches")
    ap.add_argument("--integration", action="store_true")
    ap.add_argument("--only", default=None, help="run only the blocks and checks whose id matches this glob")
    ap.add_argument("--list-blocks", action="store_true")
    ap.add_argument("--write", action="store_true", help="with --list-blocks: rewrite tests/retire/blocks.tsv")
    ap.add_argument("--list-tests", action="store_true")
    ap.add_argument("--variant", choices=("N", "K"), default=None)
    ap.add_argument("--json", default=None)
    a = ap.parse_args(argv)
    if a.list_blocks:
        rows = legacy_blocks()
        for r in rows:
            print(f"{r['block_id']}\t{r['file']}:{r['e1e107c_lines']}\t{r['owner']}\t{r['platform']}\t"
                  f"{r['aliases']}")
        print(f"{len(rows)} legacy blocks")
        if a.write:
            write_blocks_tsv(rows)
            print(f"written {BLOCKS_TSV}")
        return 0
    if a.list_tests:
        for p, t, prob in discover():
            print(f"{os.path.basename(p)}\t{json.dumps(t, sort_keys=True)}" + (f"\tPROBLEM: {prob}" if prob else ""))
        names = [n for n, _o, _h in LEGACY_SCRIPTS if os.path.exists(os.path.join(HERE, n))]
        print("legacy scripts: " + ", ".join(names))
        return 0
    work = H.workdir_from(a.workdir)
    seeds = [int(s) for s in a.seeds.split(",")] if a.seeds else [a.seed]
    rc = 0
    for s in seeds:
        rc = max(rc, run_seed(a, s, work))
    return rc


if __name__ == "__main__":
    sys.exit(main())
