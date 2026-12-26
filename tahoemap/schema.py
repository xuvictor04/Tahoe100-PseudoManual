"""schema - one FileSpec per output file (contract 2.0.0, section 5): columns, dtypes, roles, keys, axes and the
compare rule of each unit. Every package declares its records in tahoemap/schema_parts/<package>.py; load() merges the
parts (a duplicate path, axis, entity, option, parameter, command, xref part or label rule is a SchemaError naming
both parts) and adds the FileSpecs of the flag files from the flag registry."""

import fnmatch
import importlib
import json
import os
import pkgutil
import re
from dataclasses import dataclass, field

CONTRACT = "2.0.0"

ROLES = ("key", "key_ref", "tie", "order", "label", "design", "value", "twin", "statistic", "flag", "flag_text",
         "flag_tally", "flag_record", "xref", "run_fact", "text", "option_record")
FLAG_ROLES = ("flag", "flag_text", "flag_tally", "flag_record")
DTYPES = ("bool", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64", "float16", "float32",
          "float64", "string", "list<int32>", "list<int64>", "list<float32>", "list<string>", "json")
KINDS = ("parquet", "csv", "npy", "npz", "json", "md", "txt", "tsv", "gmt", "html", "js", "css", "tsf", "canvas",
         "bin")
TEXT_KINDS = ("md", "html", "js", "txt", "canvas")
TEXT_RULES = ("exact", "labels_mapped", "decoded")
TABLE_KINDS = ("parquet", "csv", "tsv")
NUMERIC_DTYPES = ("bool", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64", "float16",
                  "float32", "float64")
PARTS_PACKAGE = "tahoemap.schema_parts"
ROW_RULE_XREF = "xref"          # FileSpec.row_rule value: the row set is decided by a cross-reference match
README_FLAG_MARK = r"(?ms)^## Flag thresholds in effect$.*?(?=^## |\Z)"


class SchemaError(ValueError):
    """An invalid or duplicate schema record, or a file that does not match its FileSpec."""


# ----------------------------------------------------------------------------- records (5.1)
@dataclass(frozen=True)
class Axis:
    name: str            # unique across all parts (one axis name, one meaning)
    entity: str          # an entity of KEY_ENTITY, or "" for a plain index axis (e.g. "dim")
    size: str            # a Dims field, a product ("D*L"), a decimal number, "" (not fixed), "rows:<table>" or
    #                      "json:<file>:<dotted key>"
    definition: str


@dataclass(frozen=True)
class Entity:
    name: str
    key_file: str
    key_column: str
    tie_column: str | None
    labels: tuple
    package: str


@dataclass(frozen=True)
class Col:
    name: str
    dtype: str
    role: str
    definition: str
    unit: str = ""
    nullable: bool = False
    entity: str = ""
    label_field: str = ""
    key_list: str = ""
    multiset: bool = False
    entity_by: tuple = ()
    twin_of: str = ""
    label_rule: object = ""
    order: str = ""
    option: str = ""


@dataclass(frozen=True)
class PairRule:
    a: str
    b: str
    sided: tuple = ()


@dataclass(frozen=True)
class FileSpec:
    path: str
    stage: str
    package: str
    kind: str
    definition: str
    columns: tuple = ()
    axes: tuple = ()
    rows: str = ""
    keys: tuple = ()
    tie_group: str = ""
    pairs: tuple = ()
    partition: str = ""
    required: bool = True
    when: str = ""
    text_rule: str = ""
    flag_text_marks: tuple = ()
    xref_text_marks: tuple = ()
    option_text_marks: tuple = ()
    text_label_rules: tuple = ()
    inner: str = ""
    certified_by: tuple = ()
    row_rule: str = ""


@dataclass(frozen=True)
class Option:
    flags: tuple
    dest: str
    kwargs: dict
    result: tuple = ()
    recorded: tuple = ()
    switch: object = None
    package: str = ""
    commands: tuple = ()


@dataclass(frozen=True)
class Param:
    name: str
    stage: str
    module: str
    attr: str
    definition: str
    unit: str = ""
    package: str = ""
    kind: str = "method"


@dataclass(frozen=True)
class Command:
    name: str
    module: str
    function: str
    help: str
    writes: bool = False
    package: str = ""


@dataclass
class Schema:
    specs: list = field(default_factory=list)
    inner_specs: dict = field(default_factory=dict)
    axes: dict = field(default_factory=dict)
    entities: dict = field(default_factory=dict)
    options: list = field(default_factory=list)
    params: dict = field(default_factory=dict)
    commands: dict = field(default_factory=dict)
    xref_parts: dict = field(default_factory=dict)
    xref_uses: list = field(default_factory=list)
    label_rules: dict = field(default_factory=dict)
    legacy_modules: set = field(default_factory=set)
    source_identifiers: set = field(default_factory=set)
    flag_unit_writers: set = field(default_factory=set)
    parts: dict = field(default_factory=dict)        # package -> module name of its schema part
    owner: dict = field(default_factory=dict)        # ("spec", path) ... -> package (duplicate messages)


# ----------------------------------------------------------------------------- loading and merging (6.1)
_CACHE = {}
PART_ATTRS = ("PACKAGE", "FILESPECS", "INNER_SPECS", "AXES", "ENTITIES", "OPTIONS", "PARAMS", "COMMANDS",
              "XREF_PARTS", "XREF_USES", "LABEL_RULES", "LEGACY_MODULES", "SOURCE_IDENTIFIERS", "FLAG_UNIT_WRITERS")


def _parts_dir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema_parts")


def part_modules() -> list[str]:
    """The module names of tahoemap/schema_parts/*.py (sorted by name)."""
    names = sorted(m.name for m in pkgutil.iter_modules([_parts_dir()]) if not m.name.startswith("_"))
    return [f"{PARTS_PACKAGE}.{n}" for n in names]


def _parts_key():
    d = _parts_dir()
    key = []
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith(".py"):
            st = os.stat(os.path.join(d, f))
            key.append((f, st.st_mtime_ns, st.st_size))
    return tuple(key)


def _add(sch, kind, name, pkg, store, value):
    k = (kind, name)
    if k in sch.owner:
        raise SchemaError(f"duplicate {kind} {name!r}: parts {sch.owner[k]} and {pkg}")
    sch.owner[k] = pkg
    store(value)


def _merged_parts() -> Schema:
    """Every schema part merged and validated, without the generated flag FileSpecs (cached by the parts' mtimes)."""
    key = ("parts", _parts_key())
    if key in _CACHE:
        return _CACHE[key]
    sch = Schema()
    for modname in part_modules():
        mod = importlib.import_module(modname)
        pkg = getattr(mod, "PACKAGE", None)
        if not isinstance(pkg, str) or not pkg:
            raise SchemaError(f"{modname}: PACKAGE missing")
        if pkg in sch.parts:
            raise SchemaError(f"package {pkg} has two schema parts: {sch.parts[pkg]} and {modname}")
        expect = pkg.replace("-", "_")
        if modname.rsplit(".", 1)[-1] != expect:
            raise SchemaError(f"{modname}: the part of package {pkg} must be schema_parts/{expect}.py")
        sch.parts[pkg] = modname
        for ax in getattr(mod, "AXES", ()):
            _add(sch, "axis", ax.name, pkg, lambda v: sch.axes.__setitem__(v.name, v), ax)
        for en in getattr(mod, "ENTITIES", ()):
            _add(sch, "entity", en.name, pkg, lambda v: sch.entities.__setitem__(v.name, v), en)
        for fs in getattr(mod, "FILESPECS", ()):
            _add(sch, "FileSpec path", fs.path, pkg, sch.specs.append, fs)
        for nm, lst in (getattr(mod, "INNER_SPECS", None) or {}).items():
            _add(sch, "inner spec set", nm, pkg, lambda v, nm=nm: sch.inner_specs.__setitem__(nm, list(v)), lst)
        for op in getattr(mod, "OPTIONS", ()):
            for fl in op.flags:
                _add(sch, "option flag", fl, pkg, lambda v: None, op)
            _add(sch, "option dest", op.dest, pkg, sch.options.append, op)
        for pa in getattr(mod, "PARAMS", ()):
            _add(sch, "parameter", pa.name, pkg, lambda v: sch.params.__setitem__(v.name, v), pa)
        for co in getattr(mod, "COMMANDS", ()):
            _add(sch, "command", co.name, pkg, lambda v: sch.commands.__setitem__(v.name, v), co)
        for xp in getattr(mod, "XREF_PARTS", ()):
            _add(sch, "xref part", xp.name, pkg, lambda v: sch.xref_parts.__setitem__(v.name, v), xp)
        sch.xref_uses += list(getattr(mod, "XREF_USES", ()))
        for lr in getattr(mod, "LABEL_RULES", ()):
            _add(sch, "label rule", lr.name, pkg, lambda v: sch.label_rules.__setitem__(v.name, v), lr)
        sch.legacy_modules |= set(getattr(mod, "LEGACY_MODULES", ()))
        sch.source_identifiers |= set(getattr(mod, "SOURCE_IDENTIFIERS", ()))
        sch.flag_unit_writers |= set(getattr(mod, "FLAG_UNIT_WRITERS", ()))
    _CACHE.clear()
    _CACHE[key] = sch
    return sch


def load() -> Schema:
    """The merged schema: every part, plus the FileSpecs of the flag files generated from the registry (4.4)."""
    base = _merged_parts()
    from . import flags
    reg_key = flags.registry_key()
    key = ("full", _parts_key(), reg_key)
    if key in _CACHE:
        return _CACHE[key]
    sch = Schema(specs=list(base.specs), inner_specs=dict(base.inner_specs), axes=dict(base.axes),
                 entities=dict(base.entities), options=list(base.options), params=dict(base.params),
                 commands=dict(base.commands), xref_parts=dict(base.xref_parts), xref_uses=list(base.xref_uses),
                 label_rules=dict(base.label_rules), legacy_modules=set(base.legacy_modules),
                 source_identifiers=set(base.source_identifiers), flag_unit_writers=set(base.flag_unit_writers),
                 parts=dict(base.parts), owner=dict(base.owner))
    for fs in flags.file_specs():
        _add(sch, "FileSpec path", fs.path, fs.package, sch.specs.append, fs)
    _CACHE[key] = sch
    return sch


def __getattr__(name):
    if name == "AXES":
        return dict(_merged_parts().axes)
    if name == "KEY_ENTITY":
        return dict(_merged_parts().entities)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def landed_packages() -> set[str]:
    """The packages whose marker part tahoemap/schema_parts/<pkg_module>.py exists."""
    return set(_merged_parts().parts)


def legacy_modules() -> set[str]:
    return set(_merged_parts().legacy_modules)


def source_identifiers() -> set[str]:
    return set(_merged_parts().source_identifiers)


# ----------------------------------------------------------------------------- paths
_PLACE = re.compile(r"\{([a-z_]+)\}")


def path_regex(pattern: str) -> re.Pattern:
    """A FileSpec path as a regular expression: '*' = any characters inside one segment, '{x_key}' = digits, '{x}' = a
    label (any characters inside one segment)."""
    out, i = [], 0
    for m in re.finditer(r"\*|\{([a-z_]+)\}", pattern):
        out.append(re.escape(pattern[i:m.start()]))
        if m.group(0) == "*":
            out.append(r"[^/]*")
        elif m.group(1).endswith("_key"):
            out.append(r"[0-9]+")
        else:
            out.append(r"[^/]+")
        i = m.end()
    out.append(re.escape(pattern[i:]))
    return re.compile("^" + "".join(out) + "$")


_RX_CACHE = {}


def _rx(pattern):
    r = _RX_CACHE.get(pattern)
    if r is None:
        r = _RX_CACHE[pattern] = path_regex(pattern)
    return r


def specs_matching(rel: str, specs=None) -> list:
    rel = str(rel).replace("\\", "/").lstrip("/")
    specs = load().specs if specs is None else specs
    return [s for s in specs if _rx(s.path).match(rel)]


def spec_for(rel: str, specs=None):
    """The one FileSpec matching an OUT-relative path (None when none does; SchemaError when several do)."""
    hits = specs_matching(rel, specs)
    if len(hits) > 1:
        raise SchemaError(f"{rel}: matched by {len(hits)} FileSpecs: {[s.path for s in hits]}")
    return hits[0] if hits else None


spec = spec_for


def specs_for_stage(stage: str) -> list:
    return [s for s in load().specs if s.stage == stage]


def patterns_overlap(a: str, b: str) -> bool:
    """True when some path could match both FileSpec patterns (segment by segment, with fnmatch-style wildcards)."""
    sa, sb = a.split("/"), b.split("/")
    if len(sa) != len(sb):
        return False

    def glob_of(seg):
        return _PLACE.sub("*", seg)

    for x, y in zip(sa, sb):
        gx, gy = glob_of(x), glob_of(y)
        if "*" not in gx and "*" not in gy:
            if gx != gy:
                return False
        elif "*" not in gx:
            if not fnmatch.fnmatchcase(gx, gy):
                return False
        elif "*" not in gy:
            if not fnmatch.fnmatchcase(gy, gx):
                return False
        else:
            px, py = gx.split("*")[0], gy.split("*")[0]
            qx, qy = gx.split("*")[-1], gy.split("*")[-1]
            if not (px.startswith(py) or py.startswith(px)) or not (qx.endswith(qy) or qy.endswith(qx)):
                return False
    return True


def _walk_files(root):
    for dp, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(files):
            yield os.path.join(dp, f)


def stage_files(out: str, stage: str) -> tuple[list, list]:
    """([(rel, bytes)] of files under OUT a FileSpec of `stage` matches, [(rel, bytes)] of files under the stage's
    folder no FileSpec of the merged schema matches; folders of other stages nested in it are left out)."""
    from . import common
    sch = load()
    mine = [s for s in sch.specs if s.stage == stage]
    matched, unmatched = [], []
    if not os.path.isdir(out):
        return matched, unmatched
    sdir = common.STAGE_DIRS.get(stage)
    others = [d for s, d in common.STAGE_DIRS.items() if s != stage and sdir and d.startswith(sdir + "/")]
    for p in _walk_files(out):
        rel = os.path.relpath(p, out).replace(os.sep, "/")
        if rel.endswith(".tmp"):
            continue
        try:
            size = os.path.getsize(p)
        except OSError:
            continue
        if any(_rx(s.path).match(rel) for s in mine):
            matched.append((rel, size))
            continue
        if sdir and (rel.startswith(sdir + "/")) and not any(rel.startswith(o + "/") for o in others):
            if not any(_rx(s.path).match(rel) for s in sch.specs):
                unmatched.append((rel, size))
    return matched, unmatched


# ----------------------------------------------------------------------------- sizes
def dims_expr(expr: str, dims) -> int | None:
    """A Dims expression ('G', 'D*G', '96') evaluated on dims; None for ''."""
    expr = str(expr or "").strip()
    if not expr:
        return None
    val = 1
    for part in expr.split("*"):
        part = part.strip()
        if part.isdigit():
            val *= int(part)
        elif hasattr(dims, part):
            val *= int(getattr(dims, part))
        else:
            raise SchemaError(f"size {expr!r}: {part!r} is neither a Dims field nor a number")
    return val


def _table_rows(path):
    if path.endswith(".parquet"):
        import pyarrow.parquet as pq
        return int(pq.ParquetFile(path).metadata.num_rows)
    with open(path, encoding="utf-8") as fh:
        return max(0, sum(1 for _ in fh) - 1)


def axis_size(out: str, name: str) -> int | None:
    """The size of an axis on a finished run (any form of Axis.size); None for an axis of size ''."""
    from . import common
    ax = _merged_parts().axes.get(name)
    if ax is None:
        raise SchemaError(f"unknown axis {name!r}")
    size = str(ax.size or "")
    if not size:
        return None
    if size.startswith("rows:"):
        return _table_rows(os.path.join(out, *size[5:].split("/")))
    if size.startswith("json:"):
        _, rel, key = size.split(":", 2)
        obj = common.read_json(os.path.join(out, *rel.split("/")))
        for k in key.split("."):
            obj = obj[k]
        return int(obj)
    if re.fullmatch(r"[0-9]+", size):
        return int(size)
    return dims_expr(size, common.dims_of(out))


# ----------------------------------------------------------------------------- validation of data against a FileSpec
def pandas_dtype(dtype: str):
    """The pandas dtype a column of a schema dtype is written with."""
    if dtype in NUMERIC_DTYPES:
        return dtype
    return object


def dtype_of_series(s) -> str:
    """The schema dtype name of a pandas column (list columns by their first non-null element); "empty" for an object
    column with no non-null value (an empty table read back from Parquet): it has no element type."""
    import numpy as np
    import pandas as pd
    dt = s.dtype
    if pd.api.types.is_bool_dtype(dt):
        return "bool"
    if pd.api.types.is_numeric_dtype(dt):
        return np.dtype(dt).name
    if isinstance(dt, pd.StringDtype):
        return "string"
    vals = s.dropna()
    if not len(vals):
        return "empty"
    v = vals.iloc[0]
    if isinstance(v, str):
        return "string" if all(isinstance(x, str) for x in vals) else "mixed"
    if isinstance(v, (list, tuple, np.ndarray)):
        arr = np.asarray(v)
        if arr.dtype.kind in "OUS":
            return "list<string>"
        return f"list<{arr.dtype.name}>" if arr.size else "list<int32>"
    if isinstance(v, dict):
        return "json"
    return type(v).__name__


def _dtype_ok(want, got):
    if want.startswith("option:"):
        return got in ("float32", "float16")
    if want == got:
        return True
    if got == "empty":                                  # no value: any declared text, json or list type
        return want in ("string", "json") or want.startswith("list<")
    if want.startswith("list<") and got == "list<int32>":
        return True                                     # an empty list has no element type
    return False


def validate_frame(df, spec: FileSpec) -> list[str]:
    """Problems of a table against its FileSpec (missing, extra, dtype, column order); [] when valid."""
    if len(spec.columns) == 1 and spec.columns[0].name == "*":
        return []
    names = {str(c) for c in df.columns}
    dtypes = {c.name: dtype_of_series(df[c.name]) for c in spec.columns if c.name in names}
    nulls = {c.name for c in spec.columns if c.name in names and not c.nullable and c.dtype in ("string",)
             and df[c.name].isna().any()}
    return validate_columns([str(c) for c in df.columns], dtypes, nulls, spec)


def validate_columns(got: list, dtypes: dict, nulls: set, spec: FileSpec) -> list[str]:
    """validate_frame's problems from what a reader found: the column names in file order, the dtype_of_series name
    of each declared column present, and the declared non-nullable string columns holding a null (a reader that goes
    by record batch combines its batches first: tests/test_contract.py, request space--8)."""
    if len(spec.columns) == 1 and spec.columns[0].name == "*":
        return []
    want = [c.name for c in spec.columns]
    probs = []
    miss = [c for c in want if c not in got]
    extra = [c for c in got if c not in want]
    if miss:
        probs.append(f"missing columns {miss}")
    if extra:
        probs.append(f"undeclared columns {extra}")
    if not miss and not extra and got != want:
        probs.append(f"column order {got} differs from the declared {want}")
    for c in spec.columns:
        if c.name in dtypes:
            d = dtypes[c.name]
            if not _dtype_ok(c.dtype, d):
                probs.append(f"column {c.name}: dtype {d}, declared {c.dtype}")
            if c.name in nulls:
                probs.append(f"column {c.name}: null values in a column not declared nullable")
    return probs


def check_array_shape(spec: FileSpec, shape: tuple, dtype, out: str | None = None) -> list[str]:
    """Problems of an array (shape, dtype) against its FileSpec: kind, dtype, number of axes, and the size of each
    axis that can be resolved (on `out` when given)."""
    import numpy as np
    probs = []
    if spec.kind != "npy":
        probs.append(f"kind {spec.kind}, not an array file")
        return probs
    col = spec.columns[0] if spec.columns else None
    dname = np.dtype(dtype).name
    if col is not None and not _dtype_ok(col.dtype, dname):
        probs.append(f"dtype {dname}, declared {col.dtype}")
    if len(shape) != len(spec.axes):
        probs.append(f"{len(shape)} axes, declared {len(spec.axes)} ({', '.join(spec.axes)})")
        return probs
    if out is not None:
        for ax, n in zip(spec.axes, shape):
            try:
                want = axis_size(out, ax)
            except (KeyError, OSError, ValueError, TypeError):
                want = None
            if want is not None and int(want) != int(n):
                probs.append(f"axis {ax}: {n}, expected {want}")
    return probs


def validate_array(arr, spec: FileSpec, dims) -> list[str]:
    """Problems of an array against its FileSpec with sizes from dims (axes of form rows:/json:/'' not checked)."""
    import numpy as np
    probs = check_array_shape(spec, tuple(arr.shape), np.asarray(arr).dtype if not hasattr(arr, "dtype")
                              else arr.dtype, None)
    if probs:
        return probs
    axes = _merged_parts().axes
    for ax, n in zip(spec.axes, arr.shape):
        a = axes.get(ax)
        if a is None:
            probs.append(f"unknown axis {ax}")
            continue
        size = str(a.size or "")
        if not size or size.startswith(("rows:", "json:")):
            continue
        want = dims_expr(size, dims)
        if want is not None and want != int(n):
            probs.append(f"axis {ax}: {n}, expected {want} ({size})")
    return probs


# ----------------------------------------------------------------------------- readers of the records
def param(name: str):
    """A registered parameter's value: getattr(import_module(module), attr)."""
    pa = _merged_parts().params.get(name)
    if pa is None:
        raise SchemaError(f"no parameter {name!r} is registered")
    return getattr(importlib.import_module(pa.module), pa.attr)


def parameters_record(stage: str) -> dict:
    """{name: value} of the method parameters registered for a stage."""
    return {p.name: param(p.name) for p in sorted(_merged_parts().params.values(), key=lambda p: p.name)
            if p.stage == stage and p.kind == "method"}


def ft_columns(rel: str) -> dict[str, str]:
    """The flag-role units of a file: {column or key path: role}."""
    s = spec_for(rel)
    if s is None:
        return {}
    return {c.name: c.role for c in s.columns if c.role in FLAG_ROLES}


# ----------------------------------------------------------------------------- generated READMEs (5.8)
def _cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def readme(stage: str) -> str:
    """The README.md of a converted stage: title with version and contract, the stage definition, one section per
    FileSpec with its units, then the parameters, then (last) the flag thresholds in effect."""
    from . import common, flags
    try:
        version = getattr(common.stage_module(stage), "VERSION", "?")
    except ImportError:
        version = "?"
    L = [f"# {stage} (version {version}, contract {CONTRACT})", ""]
    L += [f"Folder `{common.STAGE_DIRS.get(stage, stage)}/`. Reads the outputs of: "
          + (", ".join(common.STAGE_READS.get(stage, ())) or "none") + ".", ""]
    for s in sorted(specs_for_stage(stage), key=lambda x: x.path):
        L += [f"## {s.path} - {_cell(s.definition)}", ""]
        if s.axes:
            L += [f"Axes: {', '.join(s.axes)}.", ""]
        L += ["| column | definition | dtype | role | unit |", "|---|---|---|---|---|"]
        for c in s.columns:
            L.append(f"| `{c.name}` | {_cell(c.definition)} | {c.dtype} | {c.role} | {_cell(c.unit)} |")
        L.append("")
    L += ["## Parameters", "", "| parameter | value | unit | definition |", "|---|---|---|---|"]
    for p in sorted(_merged_parts().params.values(), key=lambda p: p.name):
        if p.stage == stage and p.kind == "method":
            try:
                v = param(p.name)
            except (ImportError, AttributeError) as e:
                v = f"not available: {type(e).__name__}"
            L.append(f"| `{p.name}` | {_cell(v)} | {_cell(p.unit)} | {_cell(p.definition)} |")
    L += ["", "## Flag thresholds in effect", "", "| Flags: flag id | threshold | value | option |",
          "|---|---|---|---|"]
    for fid, th in sorted(flags.thresholds_in_effect(stage).items()):
        e = flags.entry(fid)
        for nm, v in sorted(th.items()):
            L.append(f"| `{fid}` | {nm} | {v:g} | {e.thresholds[nm].get('option') or '-'} |")
    return "\n".join(L) + "\n"


def readme_spec(stage: str, package: str) -> FileSpec:
    """The FileSpec of a converted stage's README.md (text_rule exact; the thresholds section is flag text)."""
    from . import common
    return FileSpec(path=f"{common.STAGE_DIRS[stage]}/README.md", stage=stage, package=package, kind="md",
                    definition=f"the {stage} stage's files and units, generated by schema.readme",
                    columns=(Col("*", "string", "text", "generated text of schema.readme"),),
                    text_rule="exact", flag_text_marks=(README_FLAG_MARK,))


# ----------------------------------------------------------------------------- checks of the records (5.2)
def check_records(sch: Schema | None = None) -> list[str]:
    """Every rule of 5.2 that can be checked without a run: roles, dtypes, kinds, definitions, entities, axes,
    twin_of, label_rule, option, text rules, path overlaps. Returns the problems."""
    from . import common, xref_registry
    sch = load() if sch is None else sch
    probs = []
    dests = {o.dest for o in sch.options}
    try:
        from . import cli
        dests |= {o.dest for o in cli.GLOBAL_OPTIONS} | {o.dest for o in cli.LEGACY_OPTIONS}
    except ImportError:
        pass
    rules = set(sch.label_rules)
    for ax in sch.axes.values():
        if ax.entity and ax.entity not in sch.entities:
            probs.append(f"axis {ax.name}: unknown entity {ax.entity}")
        if not ax.definition.strip():
            probs.append(f"axis {ax.name}: empty definition")
        size = str(ax.size or "")
        if size and not (size.startswith(("rows:", "json:")) or re.fullmatch(r"[0-9]+", size)):
            for part in size.split("*"):
                if not (part.strip().isdigit() or part.strip() in common.DIM_NAMES):
                    probs.append(f"axis {ax.name}: size {size!r}")
    for en in sch.entities.values():
        if not en.key_column or not en.key_file:
            probs.append(f"entity {en.name}: key file and key column required")
    all_specs = list(sch.specs) + [s for lst in sch.inner_specs.values() for s in lst]
    for s in all_specs:
        where = s.path
        if s.kind not in KINDS:
            probs.append(f"{where}: kind {s.kind!r}")
        if s.stage not in common.STAGES and s.stage not in ("", "direction") and not s.stage.startswith("inner:"):
            probs.append(f"{where}: stage {s.stage!r}")
        if not str(s.definition).strip():
            probs.append(f"{where}: empty definition")
        bad = sorted({h[0] for h in common.banned_hits(s.definition)})
        if bad:
            probs.append(f"{where}: definition holds {', '.join(bad)} (A5)")
        if s.kind in TEXT_KINDS and s.text_rule not in TEXT_RULES:
            probs.append(f"{where}: kind {s.kind} needs a text_rule of {TEXT_RULES}")
        if s.kind == "npy":
            if not s.axes:
                probs.append(f"{where}: an array declares its axes")
            if len(s.columns) != 1:
                probs.append(f"{where}: an array declares one Col describing its values")
        for ax in s.axes:
            if ax not in sch.axes:
                probs.append(f"{where}: unknown axis {ax}")
        for t in s.text_label_rules:
            if t not in rules:
                probs.append(f"{where}: text_label_rules names no LabelRule {t!r}")
        if s.row_rule and s.row_rule != ROW_RULE_XREF and s.row_rule not in rules:
            probs.append(f"{where}: row_rule {s.row_rule!r} is neither 'xref' nor a LabelRule")
        if s.when and s.when.lstrip("!") not in dests:
            probs.append(f"{where}: when {s.when!r} names no option dest")
        names = [c.name for c in s.columns]
        if len(set(names)) != len(names):
            probs.append(f"{where}: duplicate column names")
        for k in s.keys:
            if k not in names:
                probs.append(f"{where}: key {k} is not a column")
        if s.tie_group and s.tie_group not in names:
            probs.append(f"{where}: tie_group {s.tie_group} is not a column")
        for pr in s.pairs:
            for c in (pr.a, pr.b) + tuple(x for p in pr.sided for x in p):
                if c not in names:
                    probs.append(f"{where}: pair column {c} is not a column")
        for c in s.columns:
            u = f"{where}:{c.name}"
            if c.role not in ROLES:
                probs.append(f"{u}: role {c.role!r}")
            if not (c.dtype in DTYPES or c.dtype.startswith("option:")):
                probs.append(f"{u}: dtype {c.dtype!r}")
            if c.dtype.startswith("option:") and c.dtype[7:] not in dests:
                probs.append(f"{u}: dtype {c.dtype!r} names no option dest")
            if not str(c.definition).strip():
                probs.append(f"{u}: empty definition")
            hits = common.banned_hits(f"{c.definition} {c.unit}")
            if hits:
                probs.append(f"{u}: definition holds {', '.join(sorted({h[0] for h in hits}))} (A5)")
            if c.entity and c.entity not in sch.entities:
                probs.append(f"{u}: unknown entity {c.entity}")
            if c.twin_of:
                if s.kind == "npy":
                    folder = s.path.rsplit("/", 1)[0]
                    tgt = c.twin_of if "/" in c.twin_of else f"{folder}/{c.twin_of}"
                    if not any(x.path == tgt for x in sch.specs) or tgt.rsplit("/", 1)[0] != folder:
                        probs.append(f"{u}: twin_of {c.twin_of} is no FileSpec in the same folder")
                elif c.twin_of not in names:
                    probs.append(f"{u}: twin_of {c.twin_of} is no unit of this FileSpec")
            if c.role == "twin" and not c.twin_of:
                probs.append(f"{u}: role twin without twin_of")
            lr = c.label_rule if isinstance(c.label_rule, tuple) else ((c.label_rule,) if c.label_rule else ())
            for r in lr:
                if r not in rules:
                    probs.append(f"{u}: label_rule {r!r} is no LabelRule")
            if (c.role == "option_record") != bool(c.option):
                probs.append(f"{u}: option is set exactly for role option_record")
            if c.option and c.option != "*" and c.option not in dests:
                probs.append(f"{u}: option {c.option!r} names no option dest")
            if c.entity_by:
                if len(c.entity_by) != 2 or c.entity_by[0] not in names:
                    probs.append(f"{u}: entity_by (column, mapping) invalid")
                else:
                    for e in dict(c.entity_by[1]).values():
                        if e not in sch.entities:
                            probs.append(f"{u}: entity_by names unknown entity {e}")
            if c.order not in ("", "asc", "desc"):
                probs.append(f"{u}: order {c.order!r}")
    for i, a in enumerate(sch.specs):
        for b in sch.specs[i + 1:]:
            if patterns_overlap(a.path, b.path):
                probs.append(f"FileSpec paths overlap: {a.path} ({a.package}) and {b.path} ({b.package})")
    for p in sch.params.values():
        if p.kind not in ("method", "display"):
            probs.append(f"parameter {p.name}: kind {p.kind!r}")
        if not p.definition.strip():
            probs.append(f"parameter {p.name}: empty definition")
    xdirs = tuple(common.STAGE_DIRS[s] + "/" for s in common.XREF_STAGES)
    for xp in sch.xref_parts.values():
        home = f"{common.STAGE_DIRS[common.XREF_STAGE]}/{xp.name}/"
        for w in xp.writes:
            if not w.startswith(home):
                probs.append(f"xref part {xp.name}: writes {w} outside {home}")
    for u in sch.xref_uses:
        for r in u.reads:
            if not (r.startswith(xdirs + ("data:",))):
                probs.append(f"xref use of {u.consumer}: read {r} is not under {' or '.join(xdirs)} (or data:)")
    for n in sch.legacy_modules:
        if not n.startswith("tahoemap."):
            probs.append(f"LEGACY_MODULES entry {n}: a module path tahoemap.<name>")
    _ = xref_registry
    return probs


def spec_json(s: FileSpec) -> dict:
    """A FileSpec as plain data (docs, explorer meta)."""
    from dataclasses import asdict
    d = asdict(s)
    return json.loads(json.dumps(d, default=str))
