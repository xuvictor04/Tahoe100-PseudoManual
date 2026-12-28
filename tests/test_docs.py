#!/usr/bin/env python3
"""test_docs.py - the checks of the docs package and the generator of the docs' generated blocks (80-harness-docs 11).

    python3 tests/test_docs.py                  every check (statuses PASS / FAIL / SKIP with counts)
    python3 tests/test_docs.py --regenerate     rewrite every generated block of the docs-owned files in place
    python3 tests/test_docs.py --only a,b       only these checks
    python3 tests/test_docs.py --integration    integration mode (no_banned_words over every docs/*.md and README.md)

A generated block is `<!-- gen:NAME[ ARG] -->` ... `<!-- /gen:NAME -->` in a docs-owned file; its content is what
GENERATORS[NAME](ARG) returns from the merged sources at this commit (11.2). The land step and the amendment step run
--regenerate after each land (contract 8.5 step 5); `generated_current` fails while a block differs from its
regeneration. Files are read as UTF-8 with `\\r\\n` normalised; --regenerate writes `\\n` line ends.

Checks (11.3): no_banned_words, line_length, physics_generated, no_model_names, no_deleted_names, deleted_files,
links_resolve, commands_exist, generated_current, windows_commands, layout_complete, analysis_inventory, no_run_results,
examples_placeholders, and (review of the docs package) no_entity_names, download_sources, sizes_complete,
negative_controls. The runner (tests/run_tests.py) discovers TEST and calls run(ctx).

Every check except generated_current reads a docs-owned file as --regenerate would write it (hand text plus the
regenerated blocks), so a block made stale by another package's land fails only generated_current until the land
step regenerates it (contract 8.5 step 5). The generators list repository files from the git index (`git ls-files`)
when the repository is a git checkout, so files that are not tracked never enter a generated block.
"""
import argparse
import contextlib
import fnmatch
import glob
import importlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (REPO, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "docs", "kind": "unit", "required": "land"}

WIDTH = 120
# the files the docs package owns (contract 7.3; 80-harness-docs 0.1)
DOCS_OWNED = ("README.md", "docs/DESIGN.md", "docs/method.md", "docs/quick-start.md", "docs/DESIGN-physics.md",
              "docs/surfaces.md", "docs/files.md")
DELETED_DOCS = ("docs/review.md", "docs/DESIGN-review-and-physics.md")
# stage -> the package that converts it (11.2; the explorer page files are explorer-app's)
STAGE_PACKAGE = {"build": "core", "effects": "core", "tensor": "core", "tables": "tables", "embed": "space",
                 "relations": "space", "graph": "space", "comparisons": "comparisons", "reference": "reference",
                 "xref": "xref", "validate": "validate-genotype", "vault": "vault", "map": "map",
                 "explorer": "explorer-data"}
# what each stage computes, one line (README stage rows: REVIEW-DATA-DOCS-351, -352, -353; VAULT-192)
STAGE_TEXT = {
    "build": "per (well, line) token counts summed over the cells; the well position of each sample",
    "effects": "log CPM, plate baseline, composition shift, well effect, position correction, z, plate-dose factors; "
               "per drug-dose lfc, z, p and BH q, calls; relative abundance; per-line slope; label-free keys; every "
               "corrected value with its uncorrected twin",
    "tensor": "per (token, well, line) and per (token, drug-dose, line) values",
    "tables": "per-entity tables of the pooled and per-line values; calls and counts; lists as k of N",
    "embed": "the vector space: fit set, standardising, broad components, SVD, half spaces, drug-dose similarity",
    "relations": "gene relations by cosine with FDR curves and the half rule; lines shared by a pair",
    "graph": "gene graph, modules and arms, the nodal and signed maps, module values",
    "comparisons": "groups of lines compared and per-line values correlated; every test with its p and q",
    "reference": "source records (HGNC, Ensembl, UniProt, NCBI, gene sets, STRING, Compara, ChEMBL, Tahoe metadata) "
                 "matched to tokens and drugs",
    "xref": "cross-references joined to the finished numbers; suite lists only with `--with-suite-lists`",
    "validate": "published gene lists in the vector space, per drug-dose and against the modules",
    "vault": "Obsidian notes built from the numbers and the schema",
    "map": "the gene map page: nodal map, signed map, tour, physics tabs",
    "explorer": "the explorer: a static site and its data volumes",
}
# packages whose status a `gen:stages PACKAGE` line states (parts of the text that are not a stage)
PACKAGES_OF_TEXT = {"lookups": "the look-ups (`gene`, `drug`, `line`, `pair`, `module`, `similar`, `signature`)",
                    "surfaces-base": "the dossier and the shared surface helpers",
                    "explorer-app": "the explorer's pages", "comparisons": "the comparisons stage and its reader",
                    "space": "the space stages (`embed`, `relations`, `graph`)",
                    "xref": "the xref stage", "validate-genotype": "the validate stage and the genotype part"}
# files of packages that have not landed yet, which docs-owned files may link to (11.1: a link may dangle until its
# owner lands; contract 7.3). Once the owner has landed the file must exist.
UNLANDED_TARGETS = {"docs/comparisons.md": "comparisons", "docs/xref.md": "xref",
                    "docs/validation.md": "validate-genotype", "docs/real-size.md": "integration",
                    "docs/flags/space.md": "space", "docs/flags/comparisons.md": "comparisons",
                    "docs/flags/xref.md": "xref", "docs/flags/validate-genotype.md": "validate-genotype"}
# names a docs-owned file never holds (11.3 no_deleted_names; core--10: the port files core deleted in round 2)
DELETED_NAMES = ("tahoe review", "test_review", "docs/review.md", "DESIGN-review-and-physics", "literature review",
                 "test_port", "port_from_old", "PORT_MANIFEST")
# names of e1e107c files that a later package deletes (contract 7.3). Hand-written text never names them: it cannot
# change at that package's land. A generated block names them while they exist, with their status, and is checked on
# its regeneration once the package has landed (DOCS-R1, DOCS-R3; 11.3 lists tahoemap/review and vault_seed).
DELETED_AFTER = {"vault": ("tahoemap/review", "vault_seed"), "comparisons": ("direction.md",),
                 "explorer-data": ("direction.py", "direction_view.py")}
# e1e107c files a later package deletes, as `gen:stages NAME` status lines: (package, paths, what they are, what
# reads them until then)
LATER_DELETIONS = {
    "review-seed": ("vault", ("tahoemap/review/", "tahoemap/vault_seed/"),
                    "the review layer's last files and the seed notes of the vault (decision D3)",
                    "the e1e107c vault imports the first and copies the notes into `vault/`"),
    "direction-modules": ("explorer-data", ("tahoemap/direction.py", "tahoemap/direction_view.py"),
                          "the e1e107c modules of the direction stage",
                          lambda ld: "e1e107c surfaces import them" + (
                              "" if "comparisons" in ld else ", and a run uses the direction stage in the place of "
                                                             "comparisons until package comparisons lands")),
}
# packages whose e1e107c modules read the suite lists (`tahoemap/data/control_sets.json`, `drug_classes.json`) with
# or without `--with-suite-lists` (embed, direction, mechanisms, validate, vault, html_map, query, explorer at the
# docs build; DOCS-R3): the rule "read only with --with-suite-lists" is in force once each has landed
SUITE_LIST_PACKAGES = ("space", "comparisons", "xref", "validate-genotype", "vault", "map", "lookups", "explorer-data")
PLACEHOLDERS = ("SYMBOL", "DRUG", "LINE", "PLATE")
# other placeholders of code examples (not entity names): a dose, a module number, a file, a folder
OTHER_PLACEHOLDERS = ("DOSE", "N", "FILE", "@FILE", "DEST", "DIR", "KIND", "NAME", "OUT", "STAGE", "LIST", "GB")
PS_PY = "C:\\tahoe\\.venv\\Scripts\\python.exe"
PS_OUT = "C:\\tahoe\\out"
MINGIT = "C:\\tahoe\\mingit\\cmd\\git.exe"
# the words physics_generated refuses in docs/DESIGN-physics.md (deleted map features; OBJECTIVITY-9)
PHYSICS_REFUSED = ("direction", "arrow", "grade", "alert", "annotation")
# blocks each docs-owned file must hold
REQUIRED_BLOCKS = {
    "README.md": ("outputs", "stages", "flags-index", "sizes", "citation", "test-commands", "layout"),
    "docs/DESIGN.md": ("stages", "flags-index"),
    "docs/method.md": tuple(f"params {s}" for s in ("build", "effects", "tensor", "tables", "embed", "relations",
                                                     "graph", "comparisons", "reference", "xref", "validate", "vault",
                                                     "map", "explorer")) + ("params display",),
    "docs/quick-start.md": ("options", "windows-commands", "sizes", "test-commands", "download-windows"),
    "docs/DESIGN-physics.md": ("physics",),
    "docs/files.md": ("files",),
}
# README layout rows: what each path holds (numbers and definitions only); a path not listed here is written with its
# owner package (the layout block is generated so that every module and doc file has a row)
LAYOUT_TEXT = {
    "tahoe": "the launcher (Linux / macOS): setup, download, run, status, log, stop, test, update, open; any other "
             "command is passed to `python -m tahoemap`",
    "requirements.txt": "the Python packages of the suite",
    "tahoemap/": "the package; `python -m tahoemap <command>`",
    "tahoemap/__init__.py": "the package version",
    "tahoemap/__main__.py": "`python -m tahoemap`",
    "tahoemap/cli.py": "commands, options, the run plan, stamps, preflight, status (contract 3.6)",
    "tahoemap/common.py": "stages, dims, the vehicle rule, chunks, memory and disk estimates, atomic writers and "
                          "readers, stamps, q and p in log10 form, k-of-N lists (contract 3.1)",
    "tahoemap/flags.py": "the flag registry: entries, thresholds, test modes, storage, render (contract 3.2)",
    "tahoemap/keys.py": "label-free keys, data digests, ties, halves and seeds (contract 3.3)",
    "tahoemap/schema.py": "FileSpecs, roles, axes, entities, options, parameters; generated READMEs (contract 3.4)",
    "tahoemap/xref_registry.py": "what each cross-reference part and consumer reads (contract 3.5)",
    "tahoemap/stream.py": "stage build: per (well, line) token counts from the expression files",
    "tahoemap/tlib.py": "helpers of the build and effects stages",
    "tahoemap/atlas_core.py": "stage effects: log CPM, corrections, drug-dose values, keys",
    "tahoemap/tensor.py": "stage tensor: per (token, well, line) and per (token, drug-dose, line) values",
    "tahoemap/tables.py": "stage tables: per-entity tables",
    "tahoemap/tables_legacy.py": "legacy module of the tables package (deleted by its final request)",
    "tahoemap/embed.py": "stage embed: the vector space",
    "tahoemap/relations.py": "stage relations: gene relations by cosine",
    "tahoemap/graph.py": "stage graph: gene graph, modules, maps",
    "tahoemap/comparisons.py": "stage comparisons: line sets, set tests, level pairs",
    "tahoemap/comparisons_view.py": "the reader of the comparisons tables for every surface",
    "tahoemap/direction.py": lambda ld: ("e1e107c stage, " + ("no longer run (package comparisons has landed)"
                                                              if "comparisons" in ld else "run in the place of "
                                                              "comparisons until package comparisons lands")
                                         + "; importable until package explorer-data lands and deletes it"),
    "tahoemap/direction_view.py": "e1e107c reader of the stage above; importable until package explorer-data lands "
                                  "and deletes it",
    "tahoemap/reference.py": "stage reference: source records matched to tokens and drugs",
    "tahoemap/mechanisms.py": "drug name keys; the suite lists, read only with `--with-suite-lists`",
    "tahoemap/xref.py": "stage xref: cross-references joined to the finished numbers",
    "tahoemap/validate.py": "stage validate: gene lists in the vector space",
    "tahoemap/vault.py": "stage vault: Obsidian notes from the numbers and the schema",
    "tahoemap/html_map.py": "stage map: the gene map page",
    "tahoemap/explorer.py": "stage explorer: the explorer's data volumes",
    "tahoemap/export.py": "the export command",
    "tahoemap/links.py": "links between the surfaces",
    "tahoemap/tsf_reader.py": "reader of the explorer's data files",
    "tahoemap/query.py": "the look-ups: gene, drug, line, pair, module, similar, signature",
    "tahoemap/surfaces.py": "numeric dossiers and shared helpers of the surfaces",
    "tahoemap/schema_parts/": "one schema part per package: FileSpecs, options, parameters (contract 6.1)",
    "tahoemap/surface_parts/": "dossier sections served by source packages",
    "tahoemap/xref_parts/": "the parts of the xref stage",
    "tahoemap/data/": "the flag registry and its parts, the suite lists, published gene lists",
    "tahoemap/explorer_app/": "the explorer's pages (index.html, app.css, js/*.js)",
    "tahoemap/review/": "e1e107c files of the review layer, imported by the e1e107c vault; deleted by package vault "
                        "(decision D3)",
    "tahoemap/vault_seed/": "e1e107c seed notes, copied into `vault/` by the e1e107c vault; deleted by package vault "
                            "(decision D3)",
    "tests/": "the test runner, the synthetic data generator, the comparison and scale programs and every "
              "package's tests",
    "tools/": "repository tools (the reference fixture cutter)",
    "docs/": "the documents below",
    "plan/": "the objectivity plan's working files (spec, requests, deliveries, reviews, notes); read by no stage",
}
DOC_TEXT = {
    "docs/quick-start.md": "install, test, download, run, options, Windows commands, update, export",
    "docs/DESIGN.md": "rules A1-A6 and decisions D1-D5 with their tests; contract modules; schema; keys; flags",
    "docs/method.md": "every computation the suite performs, per stage; the analysis inventory; provenance",
    "docs/files.md": "every file and column of every converted stage (generated from the schema)",
    "docs/surfaces.md": "what the surfaces select, order and compute on display",
    "docs/DESIGN-physics.md": "the force formulas and parameters of the gene map's physics tabs (generated)",
    "docs/contract.md": "the contract 2.0.0 in user-facing form",
    "docs/flags.md": "flag registry format, sources, storage, test modes, render rule",
    "docs/testing.md": "the test protocol, statuses, variants, inert modes, scale rule",
    "docs/reference.md": "stage reference",
    "docs/xref.md": "stage xref",
    "docs/comparisons.md": "stage comparisons",
    "docs/validation.md": "stage validate and the genotype part",
    "docs/vector-space-and-nodal-map.md": "stages embed, relations, graph",
    "docs/direction.md": "the e1e107c direction stage (deleted by package comparisons)",
    "docs/explorer.md": "the explorer's pages",
    "docs/explorer-data.md": "the explorer's data files",
    "docs/real-size.md": "sizes, times and memory measured at real width",
}


# ================================================================================================== sources
def _mod(name):
    return importlib.import_module(name)


def _common():
    return _mod("tahoemap.common")


def _schema():
    return _mod("tahoemap.schema")


def _contract_test():
    """tests/test_contract.py (the one definition of the model-name patterns and of the identifier spans)."""
    return _mod("test_contract")


def landed():
    return set(_schema().landed_packages())


@contextlib.contextmanager
def normal_flag_modes():
    """Generation reads the thresholds in effect: the flag test modes are off while it runs."""
    old = {k: os.environ.pop(k, None) for k in ("TAHOEMAP_FLAGS_TEST", "TAHOEMAP_FLAG_THRESHOLDS")}
    try:
        yield
    finally:
        for k, v in old.items():
            if v is not None:
                os.environ[k] = v


def read_text(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8", newline="") as fh:
        return fh.read().replace("\r\n", "\n")


def write_text(rel, text):
    p = os.path.join(REPO, rel)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp, p)


def owned_present():
    return [r for r in DOCS_OWNED if os.path.exists(os.path.join(REPO, r))]


def _same_path(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


_GIT_FILES = {}     # root -> tracked files (git_files)
_CACHE = {}         # generated blocks, effective texts and the sources list of one run of the checks


def git_files(root=None):
    """The files of the git index of `root` (default the repository) that exist on disk, with '/' separators; None
    when `root` is not the top folder of a git checkout or git cannot run (`TAHOE_GIT` names a git that is not on
    the PATH). DOCS-R4: a local file that is not tracked (a scratch script, a draft document) enters no block."""
    root = root or REPO
    if root not in _GIT_FILES:
        git = os.environ.get("TAHOE_GIT") or shutil.which("git")
        res = None
        if git:
            try:
                top = subprocess.run([git, "-C", root, "rev-parse", "--show-toplevel"], capture_output=True,
                                     timeout=60)
                if top.returncode == 0 and _same_path(top.stdout.decode("utf-8", "replace").strip(), root):
                    ls = subprocess.run([git, "-C", root, "ls-files", "-z"], capture_output=True, timeout=120)
                    if ls.returncode == 0:
                        res = sorted(p for p in ls.stdout.decode("utf-8", "replace").split("\0")
                                     if p and os.path.isfile(os.path.join(root, *p.split("/"))))
            except (OSError, subprocess.SubprocessError):
                res = None
        _GIT_FILES[root] = res
    return _GIT_FILES[root]


def _glob_rx(pattern):
    """A glob pattern as a regex over '/' paths ('*' and '?' do not cross '/')."""
    return re.compile("".join("[^/]*" if c == "*" else "[^/]" if c == "?" else re.escape(c) for c in pattern)
                      + r"\Z")


def tracked(pattern, root=None):
    """Files matching a glob pattern relative to the repository: from the git index in a git checkout, else from the
    file system (DOCS-R4)."""
    root = root or REPO
    files = git_files(root)
    if files is None:
        return sorted(os.path.relpath(p, root).replace(os.sep, "/") for p in glob.glob(os.path.join(root, pattern))
                      if os.path.isfile(p))
    rx = _glob_rx(pattern)
    return [p for p in files if rx.match(p)]


def tracked_dirs(parent, root=None):
    """The folders directly under `parent` (for example 'tahoemap/') that hold a tracked file; outside git, those
    holding an entry other than __pycache__."""
    root = root or REPO
    files = git_files(root)
    if files is None:
        full = os.path.join(root, parent)
        names = sorted(os.listdir(full)) if os.path.isdir(full) else []
        return [f"{parent}{d}/" for d in names if d != "__pycache__" and os.path.isdir(os.path.join(full, d))
                and any(f != "__pycache__" for f in os.listdir(os.path.join(full, d)))]
    return sorted({parent + p[len(parent):].split("/")[0] + "/" for p in files
                   if p.startswith(parent) and "/" in p[len(parent):]})


def files_under(folder, root=None):
    """The number of tracked files under a folder ('a/b/'); outside git, of files outside __pycache__."""
    root = root or REPO
    files = git_files(root)
    if files is not None:
        return sum(f.startswith(folder) for f in files)
    return sum(len(fs) for dp, _d, fs in os.walk(os.path.join(root, folder)) if "__pycache__" not in dp.split(os.sep))


def is_tracked(rel, root=None):
    files = git_files(root)
    return os.path.isfile(os.path.join(root or REPO, rel)) if files is None else rel in set(files)


def _cell(text):
    return " ".join(str(text).split()).replace("|", "\\|")


def _val(v):
    if isinstance(v, bool) or isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, str):
        return v
    try:
        return json.dumps(v, default=str)
    except (TypeError, ValueError):
        return str(v)


def _wrap_item(prefix, text, indent):
    return textwrap.fill(text, WIDTH, initial_indent=prefix, subsequent_indent=" " * indent,
                         break_long_words=False, break_on_hyphens=False)


def _gb(n):
    return f"{n / 1e9:.2f}"


def _link(base, target, text=None):
    rel = posixpath.relpath(target, base or ".")
    return f"[{text or target}]({rel})"


# ================================================================================================== generators
def _later_deletion_status(name, ld):
    pkg, paths, what, reader = LATER_DELETIONS[name]
    reader = reader(ld) if callable(reader) else reader
    present = []
    for p in paths:
        if p.endswith("/"):
            n = files_under(p)
            if n:
                present.append(f"`{p}` ({n:,} files)")
        elif is_tracked(p):
            present.append(f"`{p}`")
    if not present:
        return f"Status of {what}: deleted (package {pkg}).\n"
    return (f"Status of {what}: {', '.join(present)} are in the repository until package {pkg} lands and deletes "
            f"them; until then {reader}" + (f" (package {pkg} has landed)" if pkg in ld else "") + ".\n")


def _suite_list_status(ld):
    todo = [p for p in SUITE_LIST_PACKAGES if p not in ld]
    if not todo:
        return ("Status of the suite-list rule: in force (every package whose e1e107c modules read the suite lists "
                f"has landed: {', '.join(SUITE_LIST_PACKAGES)}).\n")
    done = [p for p in SUITE_LIST_PACKAGES if p in ld]
    return ("Status of the suite-list rule: " + (f"in force in packages {', '.join(done)}; " if done else "")
            + f"the e1e107c modules of packages {', '.join(todo)} read `tahoemap/data/control_sets.json` or "
            "`tahoemap/data/drug_classes.json` with or without `--with-suite-lists` until their package lands.\n")


def gen_stages(arg, base):
    """11.2 `stages`: numbered list (stage, folder, reads, status); with ARG one status line: of a stage, of a part
    of the text that is not a stage (PACKAGES_OF_TEXT), of e1e107c files a later package deletes (LATER_DELETIONS),
    or of the suite-list rule (`suite-lists`)."""
    C = _common()
    ld = landed()
    if arg in LATER_DELETIONS:
        return _later_deletion_status(arg, ld)
    if arg == "suite-lists":
        return _suite_list_status(ld)

    def status(s):
        p = STAGE_PACKAGE[s]
        return f"converted (package {p}, contract {C.CONTRACT})" if p in ld else f"e1e107c behaviour until package " \
                                                                                   f"{p} lands"
    if arg:
        if arg in C.STAGES:
            return f"Status of `{arg}`: {status(arg)}.\n"
        if arg not in PACKAGES_OF_TEXT:
            raise KeyError(f"gen:stages: unknown stage or package {arg!r}")
        st = (f"converted (package {arg}, contract {C.CONTRACT})" if arg in ld
              else f"e1e107c behaviour until package {arg} lands")
        return f"Status of {PACKAGES_OF_TEXT[arg]}: {st}.\n"
    lines = []
    for i, s in enumerate(C.STAGES, 1):
        reads = ", ".join(f"`{C.STAGE_DIRS[r]}/`" for r in C.STAGE_READS.get(s, ())) or "no OUT folder"
        src = "; ".join(C.STAGE_SOURCE_READS.get(s, ())) or "none"
        text = (f"`{s}`: {STAGE_TEXT.get(s, '')}. Writes `{C.STAGE_DIRS[s]}/`; reads {reads}; reads from the Tahoe "
                f"source: {src}; status: {status(s)}.")
        lines.append(_wrap_item(f"{i}. ", text, 4 if i >= 10 else 3))
    lines.append("")
    lines.append(textwrap.fill("Order a run uses at this commit (`common.active_stages()`): "
                               + ", ".join(C.active_stages()) + ".", WIDTH))
    subs = C.legacy_substitutions()
    if subs:
        lines.append("")
        lines.append("Substitutions in force while packages land:")
        lines.append("")
        lines += [_wrap_item("- ", t + ".", 2) for t in subs]
    return "\n".join(lines) + "\n"


def _specs_by_stage():
    sch = _schema().load()
    by = {}
    for s in sch.specs:
        by.setdefault(s.stage, []).append(s)
    return by


def _legacy_unit(spec):
    return str(spec.definition).startswith("legacy:")


OUTPUTS_SHOWN = 3      # files shown per folder in the README outputs table, before its k-of-N text


def gen_outputs(arg, base):
    """11.2 `outputs`: | folder | stage | files | definition | per stage folder, from the FileSpecs."""
    C = _common()
    by = _specs_by_stage()
    files_md = posixpath.relpath("docs/files.md", base or ".")
    rows = ["| folder | stage | files | definition |", "|---|---|---|---|"]
    stages = [("", "OUT top (contract)")] + [(s, s) for s in C.STAGES]
    for st, name in stages:
        specs = sorted(by.get(st, []), key=lambda s: (_legacy_unit(s), s.path))
        folder = f"`{C.STAGE_DIRS[st]}/`" if st else "`OUT/`"
        if not specs:
            rows.append(f"| {folder} | {name} | e1e107c files | no FileSpec yet: e1e107c behaviour until package "
                        f"{STAGE_PACKAGE[st]} lands |")
            continue
        shown = specs[:OUTPUTS_SHOWN]
        n_leg = sum(_legacy_unit(s) for s in specs)
        defs = "; ".join(f"`{s.path}`: {_cell(s.definition)}" for s in shown)
        kofn = C.k_of_n(len(shown), len(specs))
        count = f"{len(specs)}" + (f" ({n_leg} legacy units, listed last)" if n_leg else "")
        rows.append(f"| {folder} | {name} | {count} | {defs} ({kofn}, by path; every file and column: "
                    f"[files.md]({files_md})) |")
    return "\n".join(rows) + "\n"


def _option_default(o):
    kw = o.kwargs
    if kw.get("action") == "store_true" or kw.get("default") is False:     # a switch (also --lines [L1,...])
        return "off"
    if kw.get("action") == "append":
        return "none"
    d = kw.get("default")
    if d is None:
        return "none"
    return _val(d)


def gen_options(arg, base):
    """11.2 `options`: | option | default | changes results of | recorded by | help |, from the Option records."""
    cli = _mod("tahoemap.cli")
    aliases = {real: alias for alias, real in getattr(cli, "ALIASES", {}).items()}
    rows = ["| option | default | changes results of | recorded by | help |", "|---|---|---|---|---|"]
    for o in cli.all_options():
        flags_ = list(o.flags) + ([o.switch[1]] if o.switch else [])
        name = " / ".join(f"`{f}`" for f in flags_)
        for f in o.flags:
            if f in aliases:
                name += f" (alias `{aliases[f]}`)"
        res = ", ".join("every stage" if s == "*" else s for s in o.result) or "-"
        rec = ", ".join("every stage" if s == "*" else s for s in o.recorded) or "-"
        hlp = o.kwargs.get("help") or ""
        if o.commands:
            hlp = f"{hlp} (commands: {', '.join(o.commands)})"
        rows.append(f"| {name} | {_cell(_option_default(o))} | {res} | {rec} | {_cell(hlp)} |")
    return "\n".join(rows) + "\n"


def gen_params(arg, base):
    """11.2 `params <stage>`: | name | value | unit | definition | of the stage's Param records (value by import);
    `params display`: the display parameters of the surfaces (stage "")."""
    S = _schema()
    sch = S.load()
    if arg == "display":
        ps = [p for p in sch.params.values() if p.kind == "display"]
        who = "the surfaces (display parameters)"
    else:
        if arg not in _common().STAGES:
            raise KeyError(f"gen:params: unknown stage {arg!r}")
        ps = [p for p in sch.params.values() if p.stage == arg and p.kind == "method"]
        who = f"stage `{arg}`"
    if not ps:
        pkg = STAGE_PACKAGE.get(arg, "surfaces-base")
        if pkg in landed():
            return f"Parameters of {who}: none registered.\n"
        return f"Parameters of {who}: no Param record yet (package {pkg} has not landed).\n"
    rows = [f"Parameters of {who} (`schema.param`; {len(ps)} records):", "",
            "| name | value | unit | definition |", "|---|---|---|---|"]
    for p in sorted(ps, key=lambda p: p.name):
        try:
            v = _val(S.param(p.name))
        except (ImportError, AttributeError) as e:
            v = f"not available: {type(e).__name__}"
        rows.append(f"| `{p.name}` | {_cell(v)} | {_cell(p.unit)} | {_cell(p.definition)} |")
    return "\n".join(rows) + "\n"


def gen_flags_index(arg, base):
    """11.2 `flags-index`: per flag-owning package, the link to its flag doc and its number of flag ids."""
    reg = _mod("tahoemap.flags").registry()
    parts = {}
    for e in reg.values():
        parts[e.part] = parts.get(e.part, 0) + 1
    lines = [f"Flag ids in the merged registry: {len(reg)}, in {len(parts)} package parts:", ""]
    for p in sorted(parts):
        lines.append(f"- {_link(base, f'docs/flags/{p}.md')}: {parts[p]} flag ids")
    return "\n".join(lines) + "\n"


def gen_citation(arg, base):
    """11.2 `citation`: common.CITATION."""
    c = _common().CITATION
    text = f"Dataset: {c['dataset']}, licence {c['licence']}, {c['url']}. Cite: {c['paper']}."
    if c["doi"] not in c["paper"]:
        text += f" DOI: {c['doi']}."
    return textwrap.fill(text, WIDTH, break_long_words=False, break_on_hyphens=False) + "\n"


def _real_size_rows():
    """{stage: (memory GB, disk GB, largest temporary GB, minutes)} of docs/real-size.md when its line
    `status: measured` exists (integration writes it: a table whose header row starts `| stage | memory GB |`)."""
    if not is_tracked("docs/real-size.md"):
        return {}
    text = read_text("docs/real-size.md")
    if not re.search(r"(?mi)^status: measured\b", text):
        return {}
    rows, on = {}, False
    for line in text.splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells[:2] == ["stage", "memory GB"]:
            on = True
            continue
        if on and line.startswith("|") and len(cells) >= 5 and not set(cells[0]) <= set("-: "):
            rows[cells[0]] = tuple(cells[1:5])
        elif on and not line.startswith("|"):
            on = False
    return rows


# the machine the machine-dependent parts of the need() notes are evaluated for (the build's worker count): the
# plan's test machine (brief 2), stated in the sizes block, so the block does not depend on the machine (DOCS-R2)
REF_MACHINE = {"cpus": 4, "memory_gb": 15.0}


@contextlib.contextmanager
def reference_machine():
    """os.cpu_count and common.physical_memory_gb give REF_MACHINE, and TAHOEMAP_TEST_CHUNKS is unset, while need()
    runs (its notes name worker counts and chunk sizes that depend on them)."""
    C = _common()
    old_cpu, old_mem = os.cpu_count, C.physical_memory_gb
    old_env = os.environ.pop(C.TEST_CHUNKS_ENV, None)
    os.cpu_count = lambda: REF_MACHINE["cpus"]
    C.physical_memory_gb = lambda: REF_MACHINE["memory_gb"]
    try:
        yield
    finally:
        os.cpu_count, C.physical_memory_gb = old_cpu, old_mem
        if old_env is not None:
            os.environ[C.TEST_CHUNKS_ENV] = old_env


def size_needs():
    """[(stage, Need, measured row, error)] per stage of common.STAGES at REAL_DIMS with default options, the
    machine being REF_MACHINE."""
    C = _common()
    cli = _mod("tahoemap.cli")
    measured = _real_size_rows()
    res = []
    with reference_machine():
        opts = cli.make_parser().parse_args(["run", "--out", os.path.join(REPO, ".no_such_output_folder")])
        for s in C.STAGES:
            if s in measured:
                res.append((s, None, measured[s], None))
                continue
            try:
                res.append((s, C.mem_need(s, C.REAL_DIMS, opts), None, None))
            except Exception as e:  # noqa: BLE001 - a need() that fails is reported, not hidden
                res.append((s, None, None, e))
    return res


def gen_sizes(arg, base):
    """11.2 `sizes`: per stage at REAL_DIMS with default options: memory, disk, largest temporary, minutes; then
    every note of each stage's need() (DOCS-R2: where a stage holds more than the memory column)."""
    C = _common()
    rows = ["| stage | memory GB | disk GB | largest temporary GB | minutes | source |", "|---|---|---|---|---|---|"]
    tot_disk, tot_bound, peak_mem, n_est = 0, 0, 0.0, 0
    notes = []
    for s, need, m, err in size_needs():
        if m is not None:
            rows.append(f"| {s} | {m[0]} | {m[1]} | {m[2]} | {m[3]} | docs/real-size.md (measured) |")
            continue
        if err is not None:
            rows.append(f"| {s} | - | - | - | - | need() failed: {_cell(type(err).__name__)} |")
            continue
        if need is None:
            rows.append(f"| {s} | - | - | - | - | not estimated (legacy module) |")
            continue
        n_est += 1
        notes += [f"- {s}: {' '.join(str(n).split())}" for n in need.notes]
        disk = sum(v for k, v in need.disk_bytes.items() if not str(k).startswith("cache:"))
        cache = sum(v for k, v in need.disk_bytes.items() if str(k).startswith("cache:"))
        bound = sum(max(v, need.disk_bound.get(k, 0)) for k, v in need.disk_bytes.items()
                    if not str(k).startswith("cache:"))
        tmp = max(need.tmp_bytes.values()) if need.tmp_bytes else 0
        tot_disk += disk
        tot_bound += bound
        peak_mem = max(peak_mem, need.mem_gb)
        dtext = _gb(disk) + (f" (bound {_gb(bound)})" if bound > disk else "")
        src = "need() estimate" + (f"; downloads cache {_gb(cache)} GB" if cache else "")
        rows.append(f"| {s} | {need.mem_gb:.2f} | {dtext} | {_gb(tmp)} | not measured | {src} |")
    rows.append(f"| {n_est} estimated stages | {peak_mem:.2f} (largest) | {_gb(tot_disk)} (sum"
                + (f"; bound {_gb(tot_bound)}" if tot_bound > tot_disk else "") + ") | - | - | sum of the rows above |")
    head = (f"At `common.REAL_DIMS` ({', '.join(f'{k}={v:,}' for k, v in vars(C.REAL_DIMS).items())}) with default "
            "options; GB = 1e9 bytes. The memory column is `need().mem_gb`: the memory one process holds at the "
            "smallest chunk sizes, the number the preflight compares with `--memory-gb`. A stage can hold more: the "
            "build runs several worker processes of that size at once, and chunk sizes grow with `--memory-gb`; the "
            "notes of each estimate below say where.")
    tail = ""
    if notes:
        tail = ("\n" + textwrap.fill(f"Notes of the estimates (each stage's `need()` notes; counts that depend on "
                                     f"the machine are evaluated for {REF_MACHINE['cpus']} CPUs and "
                                     f"{REF_MACHINE['memory_gb']:g} GB of physical memory, `--memory-gb` default "
                                     f"{0.8 * REF_MACHINE['memory_gb']:g}; \"here\" in a note means that machine):",
                                     WIDTH) + "\n\n" + "\n".join(notes) + "\n")
    return textwrap.fill(head, WIDTH) + "\n\n" + "\n".join(rows) + "\n" + tail


def _lookup_args():
    return {"gene": "SYMBOL", "drug": "DRUG", "line": "LINE", "pair": "SYMBOL SYMBOL", "module": "N",
            "similar": "DRUG DOSE", "signature": "--up SYMBOL,SYMBOL", "dossier": "gene SYMBOL",
            "duplicate": "C:\\tahoe\\copy", "export": "C:\\tahoe\\results", "sources": "--list"}


def gen_windows_commands(arg, base):
    """11.2 `windows-commands`: one PowerShell line per stage and per command (cli parser and launcher)."""
    C = _common()
    cli = _mod("tahoemap.cli")
    args = _lookup_args()
    cmds = ["run", "status"] + list(C.STAGES) + list(cli.LOOKUPS) + list(cli.EXTRA_COMMANDS)
    cmds += [c for c in sorted(cli.part_commands()) if c not in cmds]
    lines = ["```powershell"]
    for c in cmds:
        a = args.get(c, "")
        lines.append(f"{PS_PY} -m tahoemap {c}{' ' + a if a else ''} --out {PS_OUT}")
    lines.append(f"{PS_PY} tests\\run_tests.py --workdir C:\\tahoe\\test")
    lines.append(f"& \"{MINGIT}\" -C C:\\tahoe\\repo pull")
    lines.append("```")
    note = ("The lines run from `C:\\tahoe\\repo`. The test line is the launcher's `test`; the git line is its "
            "`update` (MinGit's `git.exe`, which is not on PATH; check the integration status first, as the section "
            "Update says). The stages, look-ups and commands are those of `python -m tahoemap --help` at this "
            "commit.")
    return "\n".join(lines) + "\n\n" + textwrap.fill(note, WIDTH, break_long_words=False) + "\n"


def source_includes():
    """The include patterns `python -m tahoemap sources --list` prints at this commit (the list the launcher's
    `tahoe download` passes to `hf download`), run from the repository; cached for one run of the checks."""
    if "includes" not in _CACHE:
        r = subprocess.run([sys.executable, "-m", "tahoemap", "sources", "--list"], cwd=REPO, capture_output=True,
                           timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"python -m tahoemap sources --list: exit {r.returncode}: "
                               f"{r.stderr.decode('utf-8', 'replace').strip()[-300:]}")
        _CACHE["includes"] = [ln.strip() for ln in r.stdout.decode("utf-8", "replace").splitlines() if ln.strip()]
    return _CACHE["includes"]


def launcher_download():
    """(dataset id, size text) of the launcher's download: the `hf download <id>` line and its "needs ~N GB"."""
    src = read_text("tahoe")
    m = re.search(r"hf download (\S+) --repo-type dataset", src)
    g = re.search(r"download needs ~(\d[\d,.]*) GB", src)
    return (m.group(1) if m else None), (g.group(1) if g else None)


def gen_download_windows(arg, base):
    """quick-start 3 (DOCS-R5): the PowerShell `hf.exe download` command with one --include per line of
    `python -m tahoemap sources --list`, the dataset id and the size from the launcher."""
    inc = source_includes()
    repo_id, size = launcher_download()
    if not repo_id:
        raise RuntimeError("no `hf download <id> --repo-type dataset` line in the launcher `tahoe`")
    lines = ["```powershell"]
    cur = (f"C:\\tahoe\\.venv\\Scripts\\hf.exe download {repo_id} --repo-type dataset --local-dir "
           "C:\\tahoe\\Tahoe-100M")
    for p in inc:
        item = f'--include "{p}"'
        if len(cur) + 1 + len(item) + 2 > WIDTH:
            lines.append(cur + " `")
            cur = "  " + item
        else:
            cur += " " + item
    lines += [cur, "```", ""]
    note = (f"The {len(inc)} include patterns are those `python -m tahoemap sources --list` prints at this commit, "
            "the list `tahoe download` passes to `hf download`" + (f"; the launcher states that the download needs "
                                                                   f"about {size} GB of disk" if size else "") + ".")
    return "\n".join(lines) + "\n" + textwrap.fill(note, WIDTH, break_long_words=False) + "\n"


def gen_test_commands(arg, base):
    """11.2 `test-commands`: each discovered test file with its TEST dict, then the legacy scripts."""
    RT = _mod("run_tests")
    lines, found = [], set()
    for path, t, prob in RT.discover():
        found.add(os.path.basename(path))
        if not is_tracked(os.path.relpath(path, REPO).replace(os.sep, "/")):
            continue                     # a local test file that is not tracked (DOCS-R4)
        rel = os.path.relpath(path, REPO).replace(os.sep, "/")
        desc = ", ".join(f"{k} {t[k]}" for k in ("package", "kind", "required", "platform") if k in t)
        lines.append(f"- `python3 {rel}`: {desc}" + (f"; TEST problem: {prob}" if prob else ""))
    legacy = [n for n, _o, _h in RT.LEGACY_SCRIPTS if is_tracked(f"tests/{n}") and n not in found]
    lines.append("")
    lines.append("Legacy scripts without a TEST dict, run by `tests/run_tests.py` as one block each: "
                 + ", ".join(f"`tests/{n}`" for n in legacy) + ".")
    lines.append("")
    lines.append("Legacy block files (block ids, owners and e1e107c lines: `tests/retire/blocks.tsv`; a retired block "
                 "is replaced by the check its retire entry names):")
    lines.append("")
    by = {}
    with open(os.path.join(HERE, "retire", "blocks.tsv"), encoding="utf-8") as fh:
        for row in fh.read().splitlines()[1:]:
            cells = row.split("\t")
            if len(cells) >= 4:
                stem, _, name = cells[0].partition("::")
                by.setdefault((stem, cells[1]), []).append((name, cells[3]))
    for (stem, path), rows in sorted(by.items()):
        owners = sorted({o for _n, o in rows})
        text = f"`{path}`: {len(rows)} blocks (owners: {', '.join(owners)})"
        if all(re.fullmatch(r"[a-z0-9_]+", n) for n, _o in rows):
            text += ": " + ", ".join(f"`{n}`" for n, _o in rows)
        lines.append("- " + text)
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------------------------------- physics (11.1)
PHYSICS_KEYS = ("alphaMin", "alphaDecay", "vDecay", "rep", "spr", "centre", "theta2", "s0", "pushLen", "dmin2",
                "MAXD")


def _norm_key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _split_top(text):
    """The comma-separated items of a JS object literal's body, commas inside brackets kept."""
    items, depth, cur = [], 0, []
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            items.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        items.append("".join(cur))
    return items


def physics_params():
    """{key: (value text, source)} of the physics constants: the map package's Param records whose attr or name
    matches a key (once map has landed), else the values of the page script of tahoemap/html_map.py (the engine
    state `const S = {...}` and `MAXD`)."""
    vals = {}
    try:
        sch = _schema().load()
        want = {_norm_key(k): k for k in PHYSICS_KEYS}
        for p in sch.params.values():
            if p.module != "tahoemap.html_map":
                continue
            for cand in (p.attr, p.name):
                k = want.get(_norm_key(re.sub(r"^(map_)?(phys(ics)?_)?", "", cand, flags=re.I)))
                if k and k not in vals:
                    vals[k] = (_val(_schema().param(p.name)), f"Param `{p.name}`")
    except Exception:  # noqa: BLE001 - a missing record falls back to the page script below
        pass
    src = read_text("tahoemap/html_map.py")
    m = re.search(r"const S = \{(.*?)\};", src, re.S)
    if m:
        for item in _split_top(m.group(1).replace("\n", " ")):
            k, _, v = item.partition(":")
            if k.strip() in PHYSICS_KEYS and k.strip() not in vals:
                vals[k.strip()] = (" ".join(v.split()), "page script")
    m = re.search(r"\bMAXD\s*=\s*(\d+)", src)
    if m and "MAXD" not in vals:
        vals["MAXD"] = (m.group(1), "page script")
    return vals


def gen_physics(arg, base):
    """11.1 / 11.2 `physics`: the text of docs/DESIGN-physics.md, from the map's physics constants and the page
    rules of 70-surfaces 4.3 (e1e107c AN-25 formulas)."""
    P = physics_params()
    missing = [k for k in PHYSICS_KEYS if k not in P]

    def v(k):
        return P[k][0] if k in P else "?"
    srcs = sorted({s for _v, s in P.values()})
    L = ["# The gene map's physics view", "",
         "Generated by `python3 tests/test_docs.py --regenerate` from the constants of the map page "
         f"({', '.join(srcs) or 'none found'}); every number below is read from there.", ""]
    if missing:
        L += [f"Constants not found: {', '.join(missing)}.", ""]
    L += ["## Tabs", "",
          "The page has three physics tabs, each a live force simulation of a set of gene tokens:", "",
          "- neighbourhood: the selected token, then breadth first to a depth of 1 to 4 its relations partners and "
          "theirs, each depth in order of the product of abs(cos) along the path, up to the page's gene limit;",
          "- module: the tokens of one module of the graph stage, with the graph edges among them as springs;",
          "- all genes: every token on the map, started from the nodal-map positions, with every graph edge as a "
          "spring.",
          "", "## Forces", "",
          "Each tick adds every force to the velocities, scaled by alpha; alpha moves toward alphaTarget (0 unless a "
          "token is dragged):", "",
          "```",
          "alpha = alpha + (alphaTarget - alpha) * alphaDecay",
          "spring of edge k between a and b, w = abs(cos):",
          "  estr = w / max(1, min(deg a, deg b));  bias = deg a / (deg a + deg b)",
          "  L = s0 * (1.6 - w)",
          "  d = (x_b + v_b) - (x_a + v_a);  l = abs(d)",
          "  f = (l - L) / l * spr * alpha * estr;  v_b = v_b - d f bias;  v_a = v_a + d f (1 - bias)",
          "repulsion between every pair (Barnes-Hut quadtree, a cell of width w taken as one body at its centre of",
          "  mass when w^2 < theta2 * l, l the squared distance; l < dmin2 gives l = sqrt(dmin2 * l)):",
          "  v = v + d * (-rep * alpha * mass) / l",
          "centre pull:  v = v - x * centre * alpha",
          "move:  v = v * (1 - vDecay);  x = x + v",
          "```", "",
          "| constant | value |", "|---|---|"]
    for k in PHYSICS_KEYS:
        L.append(f"| `{k}` | `{v(k)}` |")
    L += ["", "`MAXD` is the depth limit of the quadtree. A simulation stops moving when alpha < alphaMin and no "
          "token is dragged.", "",
          "## Sign switch", "",
          "Edges with cos < 0 are drawn in one of two ways, chosen on the page:", "",
          "- as springs, with the same formula as edges with cos > 0 (w = abs(cos));",
          f"- as repulsion only: rest length L = s0 * pushLen ({v('s0')} * {v('pushLen')}) and no force when "
          "l >= s0 * pushLen.", "",
          "Edges are drawn in one colour for cos > 0 and another for cos < 0; the line width grows with abs(cos). "
          "With repulsion only, the cos < 0 edges are dashed.", "",
          "Start positions: the module and all-genes tabs start from the nodal-map coordinates; the neighbourhood tab "
          "places tokens with the seeded generator mulberry32(1234 + n), n the number of tokens. Two tokens at the "
          "same position are moved apart by a seeded linear congruential generator (seed 7).", ""]
    return "\n".join(L)


# ------------------------------------------------------------------------------------------- files.md (11.1)
def gen_files(arg, base):
    """docs/files.md: schema.readme(stage) of every stage of common.STAGES in order, the contract part's OUT-top
    files first; legacy stages: one line."""
    C = _common()
    S = _schema()
    by = _specs_by_stage()
    L = ["# Files and columns of every stage", "",
         "Generated by `python3 tests/test_docs.py --regenerate` from the merged schema (`schema.load()`): the "
         "OUT-top files of the contract part, then `schema.readme(stage)` of every stage of `common.STAGES` in "
         "order (the same text as the stage's `README.md` in OUT). A stage whose package has not landed has no "
         "FileSpec yet.", "",
         "# OUT top-level files (contract part)", ""]
    for s in sorted(by.get("", []), key=lambda x: x.path):
        L += [f"## {s.path} - {_cell(s.definition)}", ""]
        L += ["| column | definition | dtype | role | unit |", "|---|---|---|---|---|"]
        for c in s.columns:
            L.append(f"| `{c.name}` | {_cell(c.definition)} | {c.dtype} | {c.role} | {_cell(c.unit)} |")
        L.append("")
    for st in C.STAGES:
        if not by.get(st):
            L += [f"# {st}", "", f"legacy (e1e107c files; no FileSpec yet): package {STAGE_PACKAGE[st]} has not "
                                 "landed.", ""]
            continue
        L.append(S.readme(st).rstrip("\n"))
        L.append("")
    return "\n".join(L)


# ------------------------------------------------------------------------------------------- layout (11.1)
def _layout_paths():
    """The rows of README 11: the launcher, every tracked tahoemap/*.py module and tahoemap/ folder (review/ and
    vault_seed/ included while they exist: DOCS-R3), tests/, tools/, docs/ and every tracked docs/*.md, plan/."""
    paths = ["tahoe", "requirements.txt", "tahoemap/"]
    paths += tracked("tahoemap/*.py")
    paths += tracked_dirs("tahoemap/")
    paths += ["tests/", "tools/", "docs/"]
    paths += [p for p in tracked("docs/*.md") if p not in paths]
    if os.path.isdir(os.path.join(REPO, "plan")):
        paths.append("plan/")
    return [p for p in paths if os.path.exists(os.path.join(REPO, p))]


def _owner(rel):
    try:
        return _contract_test().owner_of(rel.rstrip("/")) or "-"
    except Exception:  # noqa: BLE001
        return "-"


def gen_layout(arg, base):
    """README section 11: one row per module, folder and doc file of the repository."""
    rows = ["| path | what it holds |", "|---|---|"]
    ld = landed()
    for p in _layout_paths():
        text = LAYOUT_TEXT.get(p) or DOC_TEXT.get(p)
        text = text(ld) if callable(text) else text
        o = _owner(p)
        if not text:
            text = f"a file of package {o}" if o != "-" else "a file of the repository"
        elif (p.startswith("tahoemap/") and p.endswith(".py") and o not in ("-", "docs") and o not in ld
              and "until package" not in text):
            text += f" (e1e107c module until package {o} lands)"
        link = f"[`{p}`]({posixpath.relpath(p, base or '.')})" if p.endswith(".md") else f"`{p}`"
        rows.append(f"| {link} | {_cell(text)} |")
    return "\n".join(rows) + "\n"


def gen_versions(arg, base):
    """Provenance (12.4, REVIEW-DATA-DOCS-297): the VERSION of each stage module at this commit, as stamped."""
    C = _common()
    cli = _mod("tahoemap.cli")
    rows = ["| stage | module | version | contract |", "|---|---|---|---|"]
    for s in C.STAGES:
        mod = cli.STAGE_MODULE.get(s, s)
        if not C.module_exists(s):
            sub = C.LEGACY_STAGES.get(s)
            try:
                sub_v = cli.stage_version(sub) if sub else None
            except ImportError:          # the substitute's module is gone too
                sub, sub_v = None, None
            rows.append(f"| {s} | `tahoemap/{mod}.py` not present | - | - "
                        + (f"(`{sub}` runs in its place, version {sub_v}) |" if sub else "|"))
            continue
        conv = C.CONTRACT if C.is_converted(s) else "e1e107c (legacy)"
        try:
            ver = cli.stage_version(s)
        except ImportError as e:         # reported in the block, not hidden
            ver = f"not importable ({type(e).__name__}{': ' + e.name if getattr(e, 'name', None) else ''})"
        rows.append(f"| {s} | `tahoemap/{mod}.py` | {_cell(ver)} | {conv} |")
    return "\n".join(rows) + "\n"


GENERATORS = {"versions": gen_versions, "stages": gen_stages, "outputs": gen_outputs, "options": gen_options,
              "params": gen_params, "flags-index": gen_flags_index, "citation": gen_citation, "sizes": gen_sizes,
              "windows-commands": gen_windows_commands, "test-commands": gen_test_commands,
              "physics": gen_physics, "files": gen_files, "layout": gen_layout,
              "download-windows": gen_download_windows}

BLOCK_RE = re.compile(r"<!-- gen:([a-z][a-z-]*)(?: ([^ ]+))? -->\n(.*?)<!-- /gen:\1 -->", re.S)


def blocks(text):
    """[(name, arg, start, end, content)] of the generated blocks of a text."""
    return [(m.group(1), m.group(2) or "", m.start(3), m.end(3), m.group(3)) for m in BLOCK_RE.finditer(text)]


def wrap_md(text):
    """Lines longer than WIDTH wrapped (list items with a hanging indent); table rows, headings and code lines are
    kept whole (a Markdown table row cannot be broken)."""
    out, in_code = [], False
    for line in text.split("\n"):
        if line.startswith("```"):
            in_code = not in_code
        if in_code or len(line) <= WIDTH or line.startswith(("|", "#", "```")):
            out.append(line)
            continue
        m = re.match(r"(\s*(?:[-*]|\d+\.) )", line)
        ind = len(m.group(1)) if m else len(line) - len(line.lstrip())
        out.append(_wrap_item(line[:ind], line[ind:], ind))
    return "\n".join(out)


def generate(name, arg, rel):
    """The content of block gen:NAME ARG of file rel (cached for one run of the checks)."""
    if name not in GENERATORS:
        raise KeyError(f"unknown generated block gen:{name}")
    key = ("block", name, arg or "", posixpath.dirname(rel))
    if key not in _CACHE:
        with normal_flag_modes():
            out = wrap_md(GENERATORS[name](arg or None, posixpath.dirname(rel)))
        _CACHE[key] = out if out.endswith("\n") else out + "\n"
    return _CACHE[key]


def regenerate_text(text, rel, keep_on_error=False, errors=None):
    """The text with every generated block regenerated; with keep_on_error a block whose generator fails keeps its
    text (the error is appended to `errors` when given)."""
    parts, pos = [], 0
    for name, arg, a, b, old in blocks(text):
        parts.append(text[pos:a])
        try:
            parts.append(generate(name, arg, rel))
        except Exception as e:  # noqa: BLE001 - the block is kept; generated_current reports the error
            if not keep_on_error:
                raise
            if errors is not None:
                errors.append(f"{rel}: gen:{name} {arg}: {type(e).__name__}: {e}")
            parts.append(old)
        pos = b
    parts.append(text[pos:])
    return "".join(parts)


def regenerate(files=DOCS_OWNED, errors=None):
    """Rewrite every generated block of the docs-owned files; a block whose generator fails keeps its text and its
    error is appended to `errors` (the other blocks and files are still written)."""
    changed = []
    for rel in files:
        if not os.path.exists(os.path.join(REPO, rel)):
            continue
        old = read_text(rel)
        new = regenerate_text(old, rel, keep_on_error=True, errors=errors)
        if new != old:
            write_text(rel, new)
            changed.append(rel)
    return changed


# ================================================================================================== text helpers
def effective_text(rel):
    """A docs-owned file as --regenerate would write it: its hand text and its regenerated blocks (a generator that
    fails keeps the block's text; generated_current reports it). Every check but generated_current reads this, so a
    block made stale by another package's land fails only generated_current until the land step regenerates it."""
    key = ("effective", rel)
    if key not in _CACHE:
        _CACHE[key] = regenerate_text(read_text(rel), rel, keep_on_error=True)
    return _CACHE[key]


def generated_lines(text):
    """The 1-based numbers of the lines of a text that lie inside a generated block (markers excluded)."""
    res = set()
    for _n, _a, a, b, _c in blocks(text):
        first = text.count("\n", 0, a) + 1
        res |= set(range(first, first + text.count("\n", a, b)))
    return res


def deleted_names_for(ld, generated):
    """The names no_deleted_names refuses: in hand text every name of DELETED_NAMES and DELETED_AFTER; in a
    generated block (read regenerated) those of DELETED_NAMES and of the DELETED_AFTER packages that have landed."""
    names = list(DELETED_NAMES)
    for pkg, extra in DELETED_AFTER.items():
        if not generated or pkg in ld:
            names += list(extra)
    return names


def name_hits(line, names):
    """The names found in a line, each at a path boundary and in any case: `direction.py` matches
    `tahoemap/direction.py`, not `test_direction.py` (DOCS-R1)."""
    return [n for n in names if re.search(r"(?<![\w.-])" + re.escape(n) + r"(?![\w-])", line, re.I)]


def deleted_hits(text, ld):
    """[(line number, name)] of the deleted names in a text (regenerated), hand text and generated blocks apart."""
    gen = generated_lines(text)
    hand_names, gen_names = deleted_names_for(ld, False), deleted_names_for(ld, True)
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        hits += [(i, n) for n in name_hits(line, gen_names if i in gen else hand_names)]
    return hits


FENCE_RE = re.compile(r"(?ms)^```[^\n]*\n(.*?)^```[ \t]*$")


def code_blocks(text):
    return [m.group(1) for m in FENCE_RE.finditer(text)]


def without_code(text):
    return FENCE_RE.sub("", text)


def prose(text):
    """Text with identifier spans removed (contract 1.6, RX-C3): test_contract.prose, the one definition."""
    return _contract_test().prose(text)


def snapshot_names():
    """(gene symbols, drug labels, line names) of tests/tahoe_meta_snapshot.py."""
    S = _mod("tahoe_meta_snapshot")
    genes = {g[0] for g in S.NAMED_GENES}
    drugs = {r[0] for r in S.DRUG_ROWS}
    lines = set()
    for r in S.CELL_LINE_ROWS:
        lines |= {x for x in r[:3] if x}
    return genes, drugs, lines


_NAME_RX = {}


def _name_in(text, names):
    """The names found in a text: a name of word characters, dots and hyphens at a word boundary, any other name
    as a substring (one compiled pattern per name set)."""
    key = frozenset(names)
    if key not in _NAME_RX:
        simple = sorted((n for n in key if " " not in n and re.fullmatch(r"[\w.-]+", n)), key=lambda n: (-len(n), n))
        rx = re.compile(r"(?<![\w.-])(?:" + "|".join(map(re.escape, simple)) + r")(?![\w-])") if simple else None
        _NAME_RX[key] = (rx, sorted(key - set(simple)))
    rx, other = _NAME_RX[key]
    hits = sorted({m.group(0) for m in rx.finditer(text)}) if rx else []
    return hits + [n for n in other if n in text]


def slug(heading):
    h = re.sub(r"`", "", heading.strip().lower())
    h = re.sub(r"[^\w\- ]", "", h)
    return h.replace(" ", "-")


def anchors(text):
    seen, res = {}, set()
    for m in re.finditer(r"(?m)^#{1,6} +(.+?)\s*#*\s*$", without_code(text)):
        s = slug(m.group(1))
        k = seen.get(s, 0)
        res.add(s if k == 0 else f"{s}-{k}")
        seen[s] = k + 1
    return res


LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)\)")


# ================================================================================================== checks
def _ok(probs, counted):
    if probs:
        return False, f"{len(probs)} problem(s) {counted}: " + "; ".join(map(str, probs[:15]))
    return True, f"0 problems {counted}"


def _integration(ctx):
    return bool(getattr(ctx, "integration", False)) or os.environ.get("TAHOEMAP_INTEGRATION", "") not in ("", "0")


def c_no_banned_words(ctx=None):
    """docs-owned files (integration mode: every docs/*.md and README.md): no BANNED_WORDS match outside identifier
    spans; no arrow or warning sign anywhere."""
    C = _common()
    files = owned_present()
    if _integration(ctx):
        files = sorted(set(files) | set(tracked("docs/*.md")) | {"README.md"})
    probs, n = [], 0
    for rel in files:
        text = effective_text(rel)
        n += 1
        for i, line in enumerate(text.splitlines(), 1):
            signs = [ch for ch in C.BANNED_SIGNS if ch in line]
            words = sorted({h[0] for h in C.banned_hits(prose(line))} - set(C.BANNED_SIGNS))
            if signs or words:
                probs.append(f"{rel}:{i}: {', '.join(words + signs)}")
    return _ok(probs, f"in {n} files")


def c_physics_generated(ctx=None):
    rel = "docs/DESIGN-physics.md"
    if not os.path.exists(os.path.join(REPO, rel)):
        return False, f"{rel} is missing"
    text = read_text(rel)
    probs = []
    bl = blocks(text)
    if [b[0] for b in bl] != ["physics"] or text.strip() != f"<!-- gen:physics -->\n{bl[0][4]}<!-- /gen:physics -->":
        probs.append("the file is not exactly one gen:physics block")
    elif bl[0][4] != generate("physics", "", rel):
        probs.append("the gen:physics block differs from its regeneration")
    if "?" in "".join(re.findall(r"\| `[^`]+` \| `([^`]*)` \|", text)) or "Constants not found" in text:
        probs.append("a physics constant was not found in the map's records or page script")
    for w in PHYSICS_REFUSED:
        if re.search(w, text, re.I):
            probs.append(f"names {w!r}")
    in_code = False
    for i, line in enumerate(text.splitlines(), 1):
        if line.startswith("```"):
            in_code = not in_code
            continue
        if not in_code and not line.startswith("$") and re.search(r"\d\s*%", line):
            probs.append(f"line {i}: a number followed by % outside a formula line")
    return _ok(probs, "in docs/DESIGN-physics.md")


def c_no_model_names(ctx=None):
    T = _contract_test()
    probs = []
    for rel in owned_present():
        for i, p in T._model_hits(effective_text(rel)):
            probs.append(f"{rel}:{i} ({p})")
    return _ok(probs, f"in {len(owned_present())} files (allowed: {', '.join(T.MODEL_NAME_ALLOWED)})")


def c_no_deleted_names(ctx=None):
    """11.3; hand text names no file a later package deletes (it cannot change at that land); generated blocks,
    read regenerated, name those only until the deleting package lands (DOCS-R1, DOCS-R3)."""
    ld = landed()
    probs = []
    for rel in owned_present():
        probs += [f"{rel}:{i}: {n}" for i, n in deleted_hits(effective_text(rel), ld)]
    return _ok(probs, f"({len(deleted_names_for(ld, False))} names in hand text, {len(deleted_names_for(ld, True))} "
                      f"in generated blocks, {len(owned_present())} files)")


def c_deleted_files(ctx=None):
    present = [r for r in DELETED_DOCS if os.path.exists(os.path.join(REPO, r))]
    missing = [r for r in DOCS_OWNED if not os.path.exists(os.path.join(REPO, r))]
    probs = [f"{r} still exists" for r in present] + [f"{r} is missing" for r in missing]
    return _ok(probs, f"({len(DELETED_DOCS)} deleted, {len(DOCS_OWNED)} owned files)")


def c_links_resolve(ctx=None):
    ld = landed()
    probs, n = [], 0
    cache = {}
    for rel in owned_present():
        text = without_code(effective_text(rel))
        text = re.sub(r"`[^`\n]*`", "", text)
        base = posixpath.dirname(rel)
        for m in LINK_RE.finditer(text):
            target = m.group(2)
            if re.match(r"[a-z]+:", target):
                continue
            n += 1
            path, _, anchor = target.partition("#")
            dest = posixpath.normpath(posixpath.join(base, path)) if path else rel
            full = os.path.join(REPO, dest)
            if not os.path.exists(full):
                owner = UNLANDED_TARGETS.get(dest)
                if owner and owner not in ld and not anchor:
                    continue
                probs.append(f"{rel}: link {target} -> {dest} does not exist")
                continue
            if anchor:
                if os.path.isdir(full) or not dest.endswith(".md"):
                    probs.append(f"{rel}: anchor on a non-Markdown target {target}")
                    continue
                if dest not in cache:
                    cache[dest] = anchors(effective_text(dest))
                if anchor not in cache[dest]:
                    probs.append(f"{rel}: anchor #{anchor} not found in {dest}")
    return _ok(probs, f"({n} relative links)")


def _script_options(rel):
    try:
        src = read_text(rel)
    except OSError:
        return None
    return set(re.findall(r"""add_argument\(\s*["'](--[\w-]+)["']""", src)) | set(
        re.findall(r"""["'](--[\w-]+)["']\s*[,)]""", src))


def _parser_info():
    cli = _mod("tahoemap.cli")
    ap = cli.make_parser()
    opts, cmds = set(), set()
    for act in ap._actions:  # noqa: SLF001 - argparse has no public listing
        opts |= {s for s in act.option_strings if s.startswith("--")}
        if act.dest == "command":
            cmds |= set(act.choices or ())
    return cmds, opts


LAUNCHER_CMDS = None


def launcher_commands():
    """The commands the launcher handles itself (its `case` labels) and passes on (`*`: python -m tahoemap)."""
    global LAUNCHER_CMDS
    if LAUNCHER_CMDS is None:
        src = read_text("tahoe")
        m = re.search(r"main\(\) \{(.*?)\n\}", src, re.S)
        labels = set()
        for lab in re.findall(r"(?m)^\s+([a-z|_-]+)\)", m.group(1) if m else ""):
            labels |= set(lab.split("|"))
        LAUNCHER_CMDS = labels
    return LAUNCHER_CMDS


def _invocations(line):
    """[(tool, command, rest)] in one code line: ('tahoemap', cmd, rest), ('tahoe', cmd, rest),
    ('script', 'tests/x.py', rest)."""
    res = []
    for seg in re.split(r"\s*(?:;|&&|\|\|)\s*", line.split(" #")[0]):
        seg = seg.strip()
        m = re.search(r"(?:python3?|python\.exe)\s+-m\s+tahoemap\s+(\S+)(.*)$", seg)
        if m:
            res.append(("tahoemap", m.group(1), m.group(2)))
            continue
        m = re.search(r"(?:python3?|python\.exe)\s+((?:tests|tools)[\\/][\w.]+\.py)(.*)$", seg)
        if m:
            res.append(("script", m.group(1).replace("\\", "/"), m.group(2)))
            continue
        m = re.match(r"(?:~/tahoemap-repo/)?tahoe\s+(\S+)(.*)$", seg)
        if m:
            res.append(("tahoe", m.group(1), m.group(2)))
    return res


def c_commands_exist(ctx=None):
    cmds, opts = _parser_info()
    lcmds = launcher_commands()
    rt_opts = _script_options("tests/run_tests.py") or set()
    probs, n = [], 0
    for rel in owned_present():
        for block in code_blocks(effective_text(rel)):
            for line in block.splitlines():
                for tool, cmd, rest in _invocations(line):
                    n += 1
                    used = set(re.findall(r"(?<![\w-])(--[a-z][\w-]*)", rest))
                    if tool == "tahoemap":
                        if cmd.startswith("-"):
                            used.add(cmd)
                        elif cmd not in cmds:
                            probs.append(f"{rel}: python -m tahoemap {cmd}: no such command")
                        bad = used - opts
                    elif tool == "tahoe":
                        if cmd.startswith("-"):
                            bad = {cmd} - opts - {"--help"}
                        elif cmd in lcmds:
                            bad = used - (rt_opts if cmd == "test" else {"--force"} if cmd == "update" else opts)
                        elif cmd in cmds:
                            bad = used - opts
                        else:
                            probs.append(f"{rel}: tahoe {cmd}: no such command")
                            bad = set()
                    else:
                        known = _script_options(cmd)
                        if known is None:
                            probs.append(f"{rel}: {cmd} does not exist")
                            continue
                        bad = used - known
                    if bad:
                        probs.append(f"{rel}: {tool} {cmd}: unknown options {sorted(bad)}")
    return _ok(probs, f"({n} invocations in code blocks)")


def c_generated_current(ctx=None):
    probs, n = [], 0
    for rel in DOCS_OWNED:
        if not os.path.exists(os.path.join(REPO, rel)):
            probs.append(f"{rel} is missing")
            continue
        text = read_text(rel)
        bl = blocks(text)
        names = [f"{b[0]} {b[1]}".strip() for b in bl]
        for want in REQUIRED_BLOCKS.get(rel, ()):
            if want not in names:
                probs.append(f"{rel}: no gen:{want} block")
        opened = len(re.findall(r"<!-- gen:", text))
        if opened != len(bl):
            probs.append(f"{rel}: {opened - len(bl)} gen marker(s) without a matching end marker")
        for name, arg, _a, _b, content in bl:
            n += 1
            try:
                new = generate(name, arg, rel)
            except Exception as e:  # noqa: BLE001 - a generator error is this block's FAIL
                probs.append(f"{rel}: gen:{name} {arg}: {type(e).__name__}: {e}")
                continue
            if new != content:
                a, b = content.splitlines(), new.splitlines()
                i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
                probs.append(f"{rel}: gen:{name} {arg} differs from its regeneration at block line {i + 1} "
                             "(python3 tests/test_docs.py --regenerate)")
    return _ok(probs, f"({n} generated blocks)")


def c_windows_commands(ctx=None):
    """quick-start: a PowerShell line for every stage and for test, status, update, export with the venv's
    python.exe; the MinGit git.exe note; --pages-max-mb with its unit (MiB) (TESTS-216)."""
    C = _common()
    qs = effective_text("docs/quick-start.md")
    lines = [ln.strip() for b in code_blocks(qs) for ln in b.splitlines()]
    probs = []
    for c in list(C.STAGES) + ["status", "export"]:
        if not any(ln.startswith(PS_PY) and re.search(rf"-m tahoemap {re.escape(c)}\b", ln) for ln in lines):
            probs.append(f"no PowerShell line for {c}")
    if not any(ln.startswith(PS_PY) and "tests\\run_tests.py" in ln for ln in lines):
        probs.append("no PowerShell line for test (tests\\run_tests.py)")
    if not any(MINGIT in ln and " pull" in ln for ln in lines):
        probs.append("no PowerShell line for update (MinGit git.exe pull)")
    if MINGIT not in without_code(qs) and "mingit" not in without_code(qs).lower():
        probs.append("no MinGit git.exe note outside the code blocks")
    if not re.search(r"--pages-max-mb[^\n]*MiB", qs):
        probs.append("--pages-max-mb without its unit (MiB)")
    return _ok(probs, f"({len(lines)} code lines)")


def _layout_rows():
    text = effective_text("README.md")
    bl = [b for b in blocks(text) if b[0] == "layout"]
    if not bl:
        return None
    rows = set()
    for line in bl[0][4].splitlines():
        m = re.match(r"\| \[?`([^`]+)`", line)
        if m:
            rows.add(m.group(1))
    return rows


def c_layout_complete(ctx=None):
    rows = _layout_rows()
    if rows is None:
        return False, "README.md has no gen:layout block"
    want = set(tracked("tahoemap/*.py")) | set(tracked("docs/*.md")) | set(tracked_dirs("tahoemap/")) | {
        "tahoemap/schema_parts/", "tahoemap/explorer_app/", "tests/", "tools/"}
    missing = sorted(want - rows)
    gone = sorted(r for r in rows if not os.path.exists(os.path.join(REPO, r)))
    deleted = sorted(r for r in rows if name_hits(r, deleted_names_for(landed(), True)))
    probs = [f"missing row {r}" for r in missing] + [f"row of a deleted path {r}" for r in gone + deleted]
    return _ok(probs, f"({len(rows)} rows, {len(want)} required paths)")


INVENTORY_HEAD = "| Stage | Analysis | Inputs | Output units | Full text |"


def inventory_rows():
    text = effective_text("docs/method.md")
    lines = text.splitlines()
    try:
        i = next(k for k, ln in enumerate(lines) if ln.strip().startswith(INVENTORY_HEAD))
    except StopIteration:
        return None
    rows = []
    for ln in lines[i + 2:]:
        if not ln.startswith("|"):
            break
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        rows.append(cells)
    return rows


def _matches_spec(name, paths):
    pat = name + "*" if name.endswith("/") else name
    return any(fnmatch.fnmatchcase(p, pat) or fnmatch.fnmatchcase(pat, p) for p in paths)


def c_analysis_inventory(ctx=None):
    C = _common()
    rows = inventory_rows()
    if rows is None:
        return False, "docs/method.md has no inventory table"
    stages = [r[0].strip("`* ") for r in rows]
    probs = [f"no row for {s}" for s in list(C.STAGES) + ["surfaces", "look-ups"] if s not in stages]
    ld = landed()
    paths = [s.path for s in _schema().load().specs]
    n_out = 0
    for r in rows:
        st = r[0].strip("`* ")
        if len(r) < 5:
            probs.append(f"row {st}: {len(r)} cells")
            continue
        if st in STAGE_PACKAGE and STAGE_PACKAGE[st] in ld:
            for name in re.findall(r"`([^`]+)`", r[3]):
                if "/" in name or re.search(r"\.(npy|parquet|csv|json|md|gmt|html|js|tsv)$", name):
                    n_out += 1
                    if not _matches_spec(name, paths):
                        probs.append(f"row {st}: output {name} matches no FileSpec")
    method = effective_text("docs/method.md")
    core = [p for p in _schema().load().params.values() if p.package == "core"
            and p.stage in ("build", "effects", "tensor")]
    for p in core:
        if not re.search(r"(?<![\w])" + re.escape(p.name) + r"(?![\w])", method):
            probs.append(f"core Param {p.name} is not named in method.md")
    return _ok(probs, f"({len(rows)} rows, {n_out} outputs of converted stages, {len(core)} core Params)")


def c_no_run_results(ctx=None):
    genes, drugs, lines = snapshot_names()
    names = genes | drugs | lines
    num = re.compile(r"\d(?:[\d.,]*\d)?\s*(?:%|times\b|fold\b|x\b|×)")
    probs, n = [], 0
    for rel in owned_present():
        text = effective_text(rel)
        for para in re.split(r"\n\s*\n|\n(?=\|)|\n(?=- )", text):
            for sent in re.split(r"(?<=[.!?])\s+", para):
                n += 1
                if num.search(sent):
                    hit = _name_in(sent, names)
                    if hit:
                        probs.append(f"{rel}: {sent[:80]!r} names {hit[:3]}")
    return _ok(probs, f"({n} sentences)")


LOOKUP_PLACE = {"gene": 1, "drug": 1, "line": 1, "pair": 2, "similar": 1, "dossier": 2}


def c_examples_placeholders(ctx=None):
    genes, drugs, lines = snapshot_names()
    names = genes | drugs | lines
    allowed = set(PLACEHOLDERS) | set(OTHER_PLACEHOLDERS) | {"gene", "drug", "dd", "line"}
    probs, n = [], 0
    for rel in owned_present():
        for block in code_blocks(effective_text(rel)):
            for line in block.splitlines():
                code = line.split(" #")[0]
                hit = _name_in(code, names)
                if hit:
                    probs.append(f"{rel}: {line.strip()[:70]!r} names {hit[:3]}")
                for tool, cmd, rest in _invocations(code):
                    if tool == "script" or cmd not in LOOKUP_PLACE:
                        continue
                    n += 1
                    args = [a for a in rest.split() if not a.startswith("-")][:LOOKUP_PLACE[cmd]]
                    bad = [a for a in args if a not in allowed]
                    if bad:
                        probs.append(f"{rel}: {cmd} with {bad} (placeholders: {', '.join(PLACEHOLDERS)})")
    return _ok(probs, f"({n} look-up examples)")


def c_line_length(ctx=None):
    """docs-owned files: no line over 120 characters except Markdown table rows and headings, which Markdown cannot
    break (11.2: generated blocks are written with lines <= 120 by the same rule)."""
    probs, n = [], 0
    for rel in owned_present():
        for i, line in enumerate(effective_text(rel).splitlines(), 1):
            n += 1
            if len(line) > WIDTH and not line.startswith(("|", "#")):
                probs.append(f"{rel}:{i} ({len(line)})")
    return _ok(probs, f"({n} lines, {len(owned_present())} files)")


def entity_hits(text, names):
    """[(line number, names)] of the entity names in the lines of a text outside its code blocks."""
    hits, in_code = [], False
    for i, line in enumerate(text.splitlines(), 1):
        if line.startswith("```"):
            in_code = not in_code
            continue
        if not in_code:
            h = _name_in(line, names)
            if h:
                hits.append((i, h))
    return hits


def c_no_entity_names(ctx=None):
    """11.1: entity names appear only in code examples, as placeholders: no gene symbol, drug label or line name of
    tests/tahoe_meta_snapshot.py in any line outside the code blocks (DOCS-R6; code blocks: examples_placeholders)."""
    genes, drugs, lines = snapshot_names()
    names = genes | drugs | lines
    probs, n = [], 0
    for rel in owned_present():
        text = effective_text(rel)
        n += len(text.splitlines())
        probs += [f"{rel}:{i}: {', '.join(h[:3])}" for i, h in entity_hits(text, names)]
    return _ok(probs, f"({n} lines, {len(names)} names)")


def hf_downloads(text):
    """[include patterns] of each `hf download` / `hf.exe download` command in the code blocks of a text (a line
    ending in a backtick or a backslash continues on the next)."""
    res = []
    for block in code_blocks(text):
        cmd = ""
        for line in block.splitlines() + [""]:
            s = line.rstrip()
            if s.endswith(("`", "\\")):
                cmd += s[:-1] + " "
                continue
            cmd += s
            if re.search(r"\bhf(?:\.exe)? download\b", cmd):
                res.append([a or b for a, b in re.findall(r'--include\s+(?:"([^"]+)"|(\S+))', cmd)])
            cmd = ""
    return res


DOWNLOAD_SIZE_RE = re.compile(r"download\w*\b[^.\n]{0,60}?\b(\d[\d,.]*)\s*GB|\b(\d[\d,.]*)\s*GB(?: in all)? download")


def c_download_sources(ctx=None):
    """quick-start 3 (DOCS-R5): every `hf download` command of the docs passes the include patterns of
    `python -m tahoemap sources --list`, in that order; hand-written text states no download size other than the
    launcher's (the generated download block states it)."""
    inc = source_includes()
    _id, size = launcher_download()
    probs, n = [], 0
    for rel in owned_present():
        text = effective_text(rel)
        for got in hf_downloads(text):
            n += 1
            if got != inc:
                probs.append(f"{rel}: hf download includes {got} differ from sources --list {inc}")
        gen = generated_lines(text)
        for i, line in enumerate(text.splitlines(), 1):
            if i in gen:
                continue
            for m in DOWNLOAD_SIZE_RE.finditer(line):
                fig = m.group(1) or m.group(2)
                if fig != size:
                    probs.append(f"{rel}:{i}: download size {fig} GB (the launcher says {size} GB)")
    if not n:
        probs.append("no hf download command in the docs")
    cli_help = " ".join(str(o.kwargs.get("help") or "") for o in _mod("tahoemap.cli").all_options()
                        if "--stream" in o.flags)
    other = sorted(set(re.findall(r"(\d[\d,.]*)\s*GB download", cli_help)) - {size})
    note = f"; cli --stream help names {', '.join(other)} GB (request docs--3)" if other else ""
    ok, det = _ok(probs, f"({n} hf download commands, {len(inc)} patterns, launcher {size} GB{note})")
    return ok, det


def c_sizes_complete(ctx=None):
    """README 9 and quick-start 9 (DOCS-R2): the sizes block defines its memory column and states every note of
    every estimated stage's need() (the build's workers, chunk sizes that grow with --memory-gb, the tensors that
    --no-well-tensor leaves out)."""
    want = []
    for s, need, _m, _e in size_needs():
        if need is not None:
            want += [" ".join(f"{s}: {n}".split()) for n in need.notes]
    probs = []
    for rel in ("README.md", "docs/quick-start.md"):
        bl = [b for b in blocks(effective_text(rel)) if b[0] == "sizes"]
        if not bl:
            probs.append(f"{rel}: no gen:sizes block")
            continue
        flat = " ".join(bl[0][4].split())
        if "`need().mem_gb`" not in flat or "--memory-gb" not in flat:
            probs.append(f"{rel}: the memory column is not defined")
        probs += [f"{rel}: need() note not stated: {w[:70]!r}" for w in want if w not in flat]
    return _ok(probs, f"({len(want)} need() notes, 2 files)")


def _control_git(probs, done):
    """DOCS-R4 control: in a temporary git repository with one tracked and one untracked module, tracked() lists
    only the tracked one."""
    git = os.environ.get("TAHOE_GIT") or shutil.which("git")
    if not git:
        done.append("git listing: not run (no git)")
        return
    with tempfile.TemporaryDirectory(prefix="test_docs_git_") as tmp:
        root = os.path.realpath(tmp)
        os.makedirs(os.path.join(root, "pkg"))
        for f in ("pkg/a.py", "pkg/b.py"):
            with open(os.path.join(root, *f.split("/")), "w", encoding="utf-8") as fh:
                fh.write("x = 1\n")
        ok = subprocess.run([git, "-C", root, "init", "-q"], capture_output=True).returncode == 0 and \
            subprocess.run([git, "-C", root, "add", "pkg/a.py"], capture_output=True).returncode == 0
        if not ok:
            done.append("git listing: not run (git init failed)")
            return
        try:
            got = tracked("pkg/*.py", root)
        finally:
            _GIT_FILES.pop(root, None)
        if got != ["pkg/a.py"]:
            probs.append(f"git listing: tracked() gave {got}, want ['pkg/a.py'] (pkg/b.py is not tracked)")
        done.append("git listing")


def c_negative_controls(ctx=None):
    """The review findings as planted inputs to the checks' own functions (each must be found): DOCS-R1 hand text
    naming the direction modules, a generated row of tests/test_direction.py; DOCS-R3 a generated layout row of
    tahoemap/vault_seed/ before and after vault lands; DOCS-R4 an untracked module; DOCS-R5 an hf.exe command without
    the DE pattern; DOCS-R6 a gene symbol in prose."""
    probs, done = [], []
    none, ed, vault = set(), {"explorer-data"}, {"vault"}
    hand = "the e1e107c modules `direction.py` and\n`direction_view.py` stay importable.\n"
    gen = "<!-- gen:test-commands -->\n- `tests/test_direction.py`: 27 blocks\n| `tahoemap/direction.py` | x |\n" \
          "| `tahoemap/vault_seed/` | y |\n<!-- /gen:test-commands -->\n"
    cases = [("R1 hand text, nothing landed", hand, none, [(1, "direction.py"), (2, "direction_view.py")]),
             ("R1 generated rows, explorer-data not landed", gen, none, []),
             ("R1 generated rows, explorer-data landed", gen, ed, [(3, "direction.py")]),
             ("R3 generated rows, vault landed", gen, vault, [(4, "vault_seed")]),
             ("R3 hand text, vault not landed", "the folder tahoemap/vault_seed/ holds notes\n", none,
              [(1, "vault_seed")])]
    for name, text, ld, want in cases:
        got = deleted_hits(text, ld)
        if got != want:
            probs.append(f"{name}: deleted_hits gave {got}, want {want}")
        done.append(name)
    _control_git(probs, done)
    qs = "```powershell\nhf.exe download tahoebio/Tahoe-100M `\n  --include \"data/*.parquet\" --include \"m/a\"\n```\n"
    if hf_downloads(qs) != [["data/*.parquet", "m/a"]]:
        probs.append(f"R5: hf_downloads gave {hf_downloads(qs)}")
    done.append("R5 include list parsed")
    if entity_hits("salt-form names and TP53 status are cross-references\n```\ntahoe gene TP53\n```\n",
                   {"TP53"}) != [(1, ["TP53"])]:
        probs.append("R6: a gene symbol in prose was not found (or one in a code block was)")
    done.append("R6 prose name")
    return _ok(probs, f"({len(done)} controls: {'; '.join(done)})")


CHECKS = [("no_banned_words", c_no_banned_words), ("line_length", c_line_length),
          ("physics_generated", c_physics_generated),
          ("no_model_names", c_no_model_names), ("no_deleted_names", c_no_deleted_names),
          ("deleted_files", c_deleted_files), ("links_resolve", c_links_resolve),
          ("commands_exist", c_commands_exist), ("generated_current", c_generated_current),
          ("windows_commands", c_windows_commands), ("layout_complete", c_layout_complete),
          ("analysis_inventory", c_analysis_inventory), ("no_run_results", c_no_run_results),
          ("examples_placeholders", c_examples_placeholders), ("no_entity_names", c_no_entity_names),
          ("download_sources", c_download_sources), ("sizes_complete", c_sizes_complete),
          ("negative_controls", c_negative_controls)]


def run(ctx=None, only=None):
    """[(check name, value)] for the runner (statuses by tests/_helpers.to_status)."""
    global LAUNCHER_CMDS
    _CACHE.clear()
    _GIT_FILES.clear()
    LAUNCHER_CMDS = None
    res = []
    for name, fn in CHECKS:
        if only and name not in only:
            continue
        try:
            val = fn(ctx)
        except H.Skip as e:
            val = ("skip", e.reason)
        except H.BLOCK_ERRORS as e:  # noqa: BLE001
            val = e
        res.append((name, val))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    ap.add_argument("--regenerate", action="store_true", help="rewrite every generated block in place")
    ap.add_argument("--only", default=None, help="comma-separated check names")
    ap.add_argument("--integration", action="store_true")
    a = ap.parse_args(argv)
    if a.regenerate:
        t0 = time.time()
        errors = []
        changed = regenerate(errors=errors)
        print(f"test_docs --regenerate: {len(changed)} file(s) changed"
              + (f": {', '.join(changed)}" if changed else "") + f" ({time.time() - t0:.1f} s)")
        for e in errors:
            print(f"  block kept, its generator failed: {e}")
        return 1 if errors else 0
    ctx = H.Ctx(REPO, "", 0, "", "", {}, a.integration)
    t0 = time.time()
    n = {}
    for name, val in run(ctx, set(a.only.split(",")) if a.only else None):
        st, det = H.to_status(f"test_docs::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_docs", f"test_docs::{name}", st, det, 0.0, package="docs"))
    print(f"\ntest_docs: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.1f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
