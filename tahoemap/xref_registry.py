"""xref_registry - the cross-reference parts, their registered consumers and the static check that numeric modules
read no cross-reference (contract 2.0.0, sections 1.3 and 3.5).

Cross-references (annotations, targets, genotype, published and suite lists) are read only by the reference and xref
stages and by registered consumers (validate, the surfaces), after the numbers. Each package declares its parts,
uses and label rules in its schema part (XREF_PARTS, XREF_USES, LABEL_RULES); this module merges them."""

import ast
import fnmatch
import os
from dataclasses import dataclass

CONTRACT = "2.0.0"


@dataclass(frozen=True)
class XrefPart:
    name: str                 # "effects", "crossref", "genotype"
    package: str              # owner package
    module: str               # "tahoemap.xref_parts.crossref"
    order: int                # run order inside the xref stage (effects 1, crossref 2, genotype 3)
    reads: tuple = ()         # OUT-relative globs, "source:<metadata table>:<column>", "data:<file in tahoemap/data>"
    writes: tuple = ()        # OUT-relative globs, all under xref/<name>/
    options: tuple = ()       # option dests it reads (e.g. "with_suite_lists")


@dataclass(frozen=True)
class XrefUse:
    consumer: str             # module, e.g. "tahoemap.validate"
    reads: tuple = ()         # OUT-relative globs under reference/ or xref/, and "data:<file>"
    columns: tuple = ()       # columns read ("*" for all)


@dataclass(frozen=True)
class LabelRule:
    name: str                 # e.g. "name_without_bracket_suffix"
    definition: str           # what label text it reads and how
    package: str


NUMERIC_MODULES = ("stream", "tlib", "atlas_core", "tensor", "tables", "embed", "relations", "graph", "comparisons",
                   "common", "keys", "flags", "schema")
NON_NUMERIC_MODULES = ("mechanisms", "reference", "xref", "xref_parts", "validate", "vault", "html_map", "query",
                       "explorer", "export", "surfaces", "links", "direction", "direction_view", "comparisons_view")
XREF_DATA_FILES = ("control_sets.json", "drug_classes.json", "gene_set_lists.json")
XREF_SOURCE_COLUMNS = {"cell_line": ("Organ", "Driver_Gene_Symbol", "Driver_VarZyg", "Driver_VarType",
                                     "Driver_ProtEffect_or_CdnaEffect", "Driver_Mech_InferDM", "Driver_GeneType_DM"),
                       "drug": ("targets", "moa-broad", "moa-fine", "human-approved", "clinical-trials",
                                "canonical_smiles", "pubchem_cid", "gpt-notes-approval"),
                       "expression": ("moa-fine", "canonical_smiles", "pubchem_cid")}
# Module-level names of the contract modules that declare the stage vocabulary (stage names, folders, the stages
# each stage may read, roles). They read nothing; string literals inside their assignments are not charged by
# check_numeric_tree. Code in those modules names the cross-reference stages through them.
DECLARATIONS = {"common": ("STAGES", "XREF_STAGES", "REFERENCE_STAGE", "XREF_STAGE", "REFERENCE_CACHE",
                           "STAGE_MODULES", "STAGE_DIRS", "STAGE_READS", "STAGE_SOURCE_READS"),
                "schema": ("ROLES", "ROW_RULE_XREF")}
# Names of common through which code reaches the cross-reference stages and the reference cache without a literal
# (R3). A converted numeric module other than common (which declares them) may not use them, except in the contract
# functions listed in XREF_NAME_USES, which name the stages for the machinery and read no file of theirs.
XREF_NAMES = ("REFERENCE_STAGE", "XREF_STAGE", "XREF_STAGES", "REFERENCE_CACHE", "cache_folder")
XREF_NAME_USES = {"flags.flag_folder": "the folder flags.write uses for flags of stage xref (xref/<part>/flags)",
                  "schema.check_records": "checks that xref parts write and xref uses read under reference/, xref/"}


class UnregisteredRead(PermissionError):
    """A reference/ or xref/ file read by a module that registered no XrefUse covering it."""


def parts() -> dict:
    """{name: XrefPart} merged from the schema parts (XREF_PARTS)."""
    from . import schema
    return dict(schema._merged_parts().xref_parts)


def uses() -> list:
    """Every XrefUse of the schema parts (XREF_USES)."""
    from . import schema
    return list(schema._merged_parts().xref_uses)


def label_rules() -> dict:
    """{name: LabelRule} merged from the schema parts (LABEL_RULES)."""
    from . import schema
    return dict(schema._merged_parts().label_rules)


def _consumer_name(consumer):
    c = consumer if isinstance(consumer, str) else getattr(consumer, "__name__", str(consumer))
    return c if c.startswith("tahoemap.") else "tahoemap." + c


def covering_use(consumer, rel: str):
    """The XrefUse of `consumer` whose reads cover the OUT-relative path rel, or None."""
    rel = str(rel).replace("\\", "/").lstrip("/")
    c = _consumer_name(consumer)
    for u in uses():
        if _consumer_name(u.consumer) != c:
            continue
        for pat in u.reads:
            if fnmatch.fnmatchcase(rel, pat) or (pat.endswith("/**") and rel.startswith(pat[:-2])):
                return u
    return None


def read(out: str, rel: str, consumer, columns=None):
    """A reference/ or xref/ file read for a registered consumer: a DataFrame (parquet, csv, tsv), a dict or list
    (json), an array (npy) or text; UnregisteredRead when no XrefUse of the consumer covers rel, or a column asked is
    not among the use's columns."""
    use = covering_use(consumer, rel)
    if use is None:
        raise UnregisteredRead(f"{_consumer_name(consumer)} registered no XrefUse covering {rel}")
    if columns and use.columns and "*" not in use.columns:
        extra = [c for c in columns if c not in use.columns]
        if extra:
            raise UnregisteredRead(f"{_consumer_name(consumer)} reads columns {extra} of {rel} beyond its XrefUse")
    p = os.path.join(out, *str(rel).replace("\\", "/").split("/"))
    low = p.lower()
    if low.endswith(".parquet"):
        import pandas as pd
        return pd.read_parquet(p, columns=list(columns) if columns else None)
    if low.endswith((".csv", ".tsv")):
        import pandas as pd
        return pd.read_csv(p, sep="\t" if low.endswith(".tsv") else ",", usecols=list(columns) if columns else None)
    if low.endswith(".json"):
        import json
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    if low.endswith(".npy"):
        import numpy as np
        return np.load(p, mmap_mode="r")
    with open(p, encoding="utf-8") as fh:
        return fh.read()


# ----------------------------------------------------------------------------- static check (3.5)
def _module_files(root, name):
    """The .py files of tahoemap module `name` (a file, or every file of a package folder)."""
    base = os.path.join(root, name)
    if os.path.isfile(base + ".py"):
        return [base + ".py"]
    if os.path.isdir(base):
        res = []
        for dp, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            res += [os.path.join(dp, f) for f in sorted(files) if f.endswith(".py")]
        return res
    return []


def _docstring_nodes(tree):
    ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(n, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                ids.add(id(body[0].value))
    return ids


def _declared_nodes(tree, names):
    """ids of the string constants inside module-level assignments to the declared names."""
    ids = set()
    for n in tree.body:
        targets = []
        if isinstance(n, ast.Assign):
            for t in n.targets:
                targets += [x for x in ast.walk(t) if isinstance(x, ast.Name)]
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            targets = [n.target]
        if targets and all(t.id in names for t in targets) and n.value is not None:
            ids |= {id(x) for x in ast.walk(n.value) if isinstance(x, ast.Constant)}
    return ids


def _top(modname, level=0, current=""):
    """The tahoemap module a dotted import names (first component after tahoemap), or None for another package."""
    if level:
        return modname.split(".")[0] if modname else None
    if modname == "tahoemap":
        return None
    if modname.startswith("tahoemap."):
        return modname.split(".")[1]
    return None


def _qualnames(tree):
    """{id(node): 'qualname' of the innermost enclosing function or class ('' at module level)}."""
    res = {}

    def walk(node, qual):
        for ch in ast.iter_child_nodes(node):
            q = qual
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = f"{qual}.{ch.name}" if qual else ch.name
            res[id(ch)] = q
            walk(ch, q)
    walk(tree, "")
    return res


def scan_module_file(path: str, module: str) -> list[str]:
    """The problems (1) - (4) of check_numeric_tree in one file, and the uses of XREF_NAMES and xref_registry.read."""
    try:
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
    except (OSError, UnicodeDecodeError) as e:
        return [f"{path}: cannot be read ({e})"]
    return scan_module_source(src, module, os.path.basename(path))


def scan_module_source(src: str, module: str, rel: str = "<source>") -> list[str]:
    """The problems of check_numeric_tree in the source text of one numeric module (module: its name under
    tahoemap, e.g. 'keys'). Besides (1) - (4): an attribute, name, getattr literal or from-import of XREF_NAMES
    (STAGE_DIRS[common.REFERENCE_STAGE], common.cache_folder(...), ...) outside common and XREF_NAME_USES, and any use
    of xref_registry.read."""
    probs = []
    try:
        tree = ast.parse(src, filename=rel)
    except SyntaxError as e:
        return [f"{rel}: cannot be parsed ({e})"]
    skip = _docstring_nodes(tree) | _declared_nodes(tree, set(DECLARATIONS.get(module, ())))
    cols = {c for v in XREF_SOURCE_COLUMNS.values() for c in v}
    files = set(XREF_DATA_FILES) | {"sources.json"}
    qual = _qualnames(tree)
    xr_alias = {"xref_registry", "tahoemap.xref_registry"}
    read_alias = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name == "tahoemap.xref_registry" and a.asname:
                    xr_alias.add(a.asname)
        elif isinstance(n, ast.ImportFrom):
            if n.module in ("xref_registry", "tahoemap.xref_registry"):
                read_alias |= {a.asname or a.name for a in n.names if a.name == "read"}
            elif (n.level and not n.module) or n.module == "tahoemap":
                xr_alias |= {a.asname or a.name for a in n.names if a.name == "xref_registry"}
    names_ok = module == "common"

    def xref_name(n, what, line):
        q = qual.get(id(n), "")
        if names_ok or f"{module}.{q}" in XREF_NAME_USES:
            return
        probs.append(f"{module} ({rel}:{line}): reaches a cross-reference stage through {what}"
                     f"{' in ' + q if q else ''}")

    for n in ast.walk(tree):
        line = getattr(n, "lineno", 0)
        if isinstance(n, ast.Import):
            for a in n.names:
                t = _top(a.name)
                if t in NON_NUMERIC_MODULES:
                    probs.append(f"{module} ({rel}:{line}): imports tahoemap.{t}")
        elif isinstance(n, ast.ImportFrom):
            t = _top(n.module or "", n.level)
            if t in NON_NUMERIC_MODULES:
                probs.append(f"{module} ({rel}:{line}): imports tahoemap.{t}")
            if (n.level and not n.module) or n.module == "tahoemap":
                for a in n.names:
                    if a.name in NON_NUMERIC_MODULES:
                        probs.append(f"{module} ({rel}:{line}): imports tahoemap.{a.name}")
            for a in n.names:
                if a.name in XREF_NAMES:
                    xref_name(n, f"the import of {a.name}", line)
                if a.name == "read" and n.module in ("xref_registry", "tahoemap.xref_registry"):
                    probs.append(f"{module} ({rel}:{line}): imports xref_registry.read")
        elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load):
            if n.attr in XREF_NAMES:
                xref_name(n, f".{n.attr}", line)
            if n.attr == "read" and isinstance(n.value, (ast.Name, ast.Attribute)) and (
                    (isinstance(n.value, ast.Name) and n.value.id in xr_alias)
                    or (isinstance(n.value, ast.Attribute) and n.value.attr == "xref_registry")):
                probs.append(f"{module} ({rel}:{line}): uses xref_registry.read")
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            if n.id in XREF_NAMES:
                xref_name(n, n.id, line)
            if n.id in read_alias:
                probs.append(f"{module} ({rel}:{line}): uses xref_registry.read")
        elif isinstance(n, ast.Call):
            fn = n.func
            name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if name in ("import_module", "__import__") and n.args and isinstance(n.args[0], ast.Constant) \
                    and isinstance(n.args[0].value, str):
                lit = n.args[0].value
                t = lit.lstrip(".").split(".")[0] if lit.startswith(".") else _top(lit)
                if t in NON_NUMERIC_MODULES:
                    probs.append(f"{module} ({rel}:{line}): imports tahoemap.{t} through {name}")
            if name == "getattr" and len(n.args) >= 2 and isinstance(n.args[1], ast.Constant) \
                    and n.args[1].value in XREF_NAMES:
                xref_name(n, f"getattr(..., {n.args[1].value!r})", line)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip:
            v = n.value
            if v in ("reference", "xref") or any(x in v for x in ("reference/", "xref/", "reference\\", "xref\\")):
                probs.append(f"{module} ({rel}:{line}): names a cross-reference path ({v[:60]!r})")
            if any(v == f or v.endswith(("/" + f, "\\" + f)) for f in files):
                probs.append(f"{module} ({rel}:{line}): names the cross-reference data file {v!r}")
            if v in cols:
                probs.append(f"{module} ({rel}:{line}): names the source annotation column {v!r}")
    return probs


def _stage_reads_problems():
    from . import common
    numeric_dirs = {common.STAGE_DIRS[s] for s in common.NUMERIC_STAGES}
    probs = []
    for s in list(common.NUMERIC_STAGES) + list(common.LEGACY_STAGES.values()):
        for r in common.STAGE_READS.get(s, ()):
            if common.STAGE_DIRS.get(r) not in numeric_dirs:
                probs.append(f"common.STAGE_READS[{s!r}] names {r!r}, a stage outside the numeric folders")
    return probs


def numeric_tree_report(root: str | None = None) -> dict:
    """{module: {"status": "converted" | "legacy" | "absent", "problems": [...]}} over NUMERIC_MODULES, plus the
    LEGACY_MODULES of the schema parts (always legacy), and "STAGE_READS" (problem 5)."""
    from . import common, schema
    root = root or os.path.dirname(os.path.abspath(__file__))
    rep = {}
    legacy_named = set()
    try:
        legacy_named = {m.split(".", 1)[1] for m in schema.legacy_modules()}
    except Exception:  # noqa: BLE001 - a broken part is reported by test_contract.schema
        legacy_named = set()
    for m in list(NUMERIC_MODULES) + sorted(legacy_named):
        files = _module_files(root, m.replace(".", os.sep))
        if not files:
            rep[m] = {"status": "absent", "problems": []}
            continue
        main = files[0] if files[0].endswith(m.split(".")[-1] + ".py") else os.path.join(root, m, "__init__.py")
        converted = common._static_contract(main) == common.CONTRACT and m not in legacy_named
        probs = []
        for f in files:
            probs += scan_module_file(f, m)
        rep[m] = {"status": "converted" if converted else "legacy", "problems": probs}
    rep["STAGE_READS"] = {"status": "converted", "problems": _stage_reads_problems()}
    return rep


def check_numeric_tree(root: str | None = None) -> list[str]:
    """Problems of the converted numeric modules (3.5): (1) an import of a NON_NUMERIC_MODULES module (import,
    from-import, importlib with a literal); (2) a string literal equal to 'reference' or 'xref' or holding
    'reference/', 'xref/' (or backslash forms); (3) a literal naming a file of XREF_DATA_FILES or sources.json; (4) a
    literal equal to a column of XREF_SOURCE_COLUMNS; (5) a stage outside the numeric folders in STAGE_READS of a
    numeric stage; (6) a use of XREF_NAMES outside common and XREF_NAME_USES, or of xref_registry.read. Docstrings
    and the declarations of DECLARATIONS are not charged. Legacy modules (not converted, or listed in a part's
    LEGACY_MODULES) are not in this list: numeric_tree_report gives their problem counts."""
    probs = []
    for m, r in numeric_tree_report(root).items():
        if r["status"] == "converted":
            probs += r["problems"]
    return probs
