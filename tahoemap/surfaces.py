"""Numeric dossier and the shared rendering of the surfaces (70-surfaces 1.1, 1.2, 2).

`tahoe dossier KIND NAME [--top N|all] [--json]` prints the stored numbers of one gene token, drug, drug-dose or line.
Nothing is written under OUT. Each section has two readers (1.2): the converted reader of the source package
(`tahoemap/surface_parts/<pkg>.py`, `surface_parts.section(sid)`), used once the output's stage is converted and that
package has landed (`source`), and the legacy reader of this module for an output of the e1e107c stage. The standing
request `plan/requests/surfaces-base--final.md` removes the legacy readers.

k-of-N rule (R3, R4), every list: the rows are ordered by one value (direction in the title), NaN last, then the
entity key ascending (stable); equal values share a rank (`2=`); the first n rows are shown, n = the list size below
(N_DOSSIER; `summary` uses N_SUMMARY; `--top N` sets every size, `--top all` shows every row); the line after the
title is `common.k_of_n(k, N, path)`, `path` the OUT-relative file holding all N rows, then `, <m> NaN` and
`(+<t> tied with row k)` when they apply. One-row sections print `all 1`. Flag ids are in the `Flags` column with one
legend; cross-reference blocks follow the numbers; the comparisons section comes last.

Sections per KIND: id, title (definition), source files (converted / legacy where they differ), order, list size
(N_DOSSIER key: default), N.

gene (gene_sections; key col; module columns of a legacy output are not tokens):
  G1   Token                  keys/genes / atlas/effects/genes.csv; tables/genes      one row
  G2   Pooled response counts atlas/effects/DD_z, DD_call, DD_call_unscaled column     one row
  G3   Drug-doses with z > 0  atlas/effects DD_* column (twins beside: z_unscaled,     z desc, dd; drugs: 12; N = z > 0
                              lfc_W0, lfc_raw, *_unscaled); legacy also tables/drug_effects columns
  G4   Drug-doses with z < 0  as G3                                                    z asc, dd; drugs: 12; N = z < 0
  G5   Lines                  tables/line_effects rows of col                          n_dd_up + n_dd_down desc, line;
                                                                                       lines: 12; N = L
  G6   Single cells           tables/drug_line_top rows of col                         direction, stored rank; single:
                                                                                       10; N = stored rows
  G7   Vector space           embed/genes, graph/nodes; min_responsive, min_active     one row
                              of embed/info.json
  G8   Partners               relations/gene_relations rows col_a = col; null numbers  rank (abs_cos desc, col_b);
                              of relations/fdr_curve.csv and relations/info.json       partners: 25; N = of_n (legacy:
                                                                                       stored rows)
  G9   Module M<id>           graph/modules row; graph/nodes members of the arm;       member_order (legacy abs
                              module 0: graph/info.json smallest module size           axis_proj desc), col; members:
                                                                                       15; N = members of the arm
  G10  Module pooled z        graph/module_pooled_z row of the module (+ _unscaled)    value desc and asc, dd; drugs:
                                                                                       12; N = finite values
  X1   Cross-reference        reference/genes / reference/annotations                  as stored
  X2, X3                      xref/crossref/gene_pairs, xref/effects (xref)            G8 order; xref: 12
  X4, X11                     validation/modules.csv, arm_gene_list_cos (validate)     mean_cos desc; arm_lists: 15
  C    Comparisons            comparisons_view.dossier_section                         CV order; comparisons: 20
drug (drug_sections; key drug_rank): D1, D2 for every dose, then P1-P7 of every dose in dd order, X5-X7, C per dose
  (the dose best_dd of tables first). dd (dd_sections; key dd): D1 of its drug, the D2 row, P1-P7, X5-X7, X10, C.
  D1   Drug                   tables/drugs; embed/drugs (converted layout only)        one row
  D2   Doses                  tables/drugdoses, embed/drugdoses rows of the drug       dd; every dose
  P1   Genes with z > 0       atlas/effects DD_* row dd (twins beside), token columns  z desc, col; top_genes: 25;
                                                                                       N = tokens with z > 0
  P2   Genes with z < 0       as P1                                                    z asc, col; top_genes: 25
  P3   Modules                graph/module_pooled_z column dd (+ _unscaled)            value desc and asc, module;
                                                                                       modules: 8; N = finite values
  P4   Lines by sel_z         tables/drug_line_response rows of dd                     sel_z desc, line; sensitivity:
                                                                                       12; N = L
  P5   Lines by abundance_z   as P4                                                    abundance_z asc, line; deplete:
                                                                                       15; N = L
  P6   Drug-doses by cos      embed/drug_similarity rows of dd                         rank, other_dd; near_dd: 10;
                                                                                       N = of_n (legacy: stored rows)
  P7   Plates and wells       tables/wells rows of dd                                  w; every well
  X5   Cross-reference        xref/crossref/drugs / reference drug annotations         as stored
  X6, X7, X10                 xref (X7 only with with_suite_lists), validate           col; xref: 12; organs: 12
line (line_sections; key line):
  L1   Line                   keys/lines, tables/lines; Cellosaurus link               one row
  L2   Tokens by spec         tables/line_effects baseline_cpm (G x L float32 pivot)   spec desc, col; baseline_hi: 25;
                                                                                       N = tokens with finite spec
  L3   Tokens by spec         as L2; counts of the e1e107c conditions                  spec asc, col; baseline_lo: 15
  L4   Drug-doses             tables/drug_line_response rows of the line               abundance_z asc, dd; deplete: 15;
                                                                                       N = D
  L5   Drug-doses             as L4                                                    sel_z desc, dd; sensitivity: 12
  L6   Single cells           tables/drug_line_top rows of the line                    abs z desc, col, dd; single: 10;
                                                                                       N = rows of the line
  L7   Components             embed/line_response_vectors row (+ component_line_rank)  value desc and asc, j;
                                                                                       components: 5; N = K
       Tokens of component j  embed/gene_vectors column j (+ component_gene_rank;      value desc and asc, col;
       (each j shown)         legacy: the tokens of embed/included_cols)               components: 5; N = tokens
  X8-X10L                     xref/genotype (validate); X10L: the organ groups of the   records: 12; units: 12;
                              line (X10 is the drug-dose's section)                    organs: 12
  C    Comparisons            comparisons_view.dossier_section                         CV order; comparisons: 20
"""
from __future__ import annotations

import functools
import hashlib
import json
import math
import os
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from . import common, flags, keys, schema, xref_registry

CONTRACT = "2.0.0"
KINDS = ("gene", "drug", "dd", "line")
KEY_NAME = {"gene": "col", "drug": "drug_rank", "dd": "dd", "line": "line"}
KEY_FORMS = ("col", "dd", "line", "drug", "plate", "module")
CONSUMER = "tahoemap.surfaces"
ENTITY_ID = {"gene": "gene:col:{}", "drug": "drug:drug_rank:{}", "dd": "dd:dd:{}", "line": "line:line:{}"}
CELLOSAURUS_URL = "https://www.cellosaurus.org/{}"
CELLOSAURUS_RE = re.compile(r"^CVCL_[A-Z0-9]{4,6}$")     # tests only: lines whose id has the accession form

# Display parameters (schema_parts/surfaces_base.py PARAMS: dossier_n_<list>, summary_n_<list>; e1e107c LIMITS / SHORT)
N_DOSSIER = {"drugs": 12, "single": 10, "lines": 12, "partners": 25, "members": 15, "top_genes": 25, "modules": 8,
             "deplete": 15, "sensitivity": 12, "near_dd": 10, "baseline_hi": 25, "baseline_lo": 15, "responses": 25,
             "components": 5, "records": 12, "comparisons": 20, "xref": 12, "units": 12, "organs": 12,
             "arm_lists": 15}
N_SUMMARY = {"drugs": 5, "single": 4, "lines": 3, "partners": 8, "members": 6, "top_genes": 10, "modules": 4,
             "deplete": 6, "sensitivity": 4, "near_dd": 5, "baseline_hi": 10, "baseline_lo": 5, "responses": 8,
             "components": 3, "records": 6, "comparisons": 5, "xref": 6, "units": 4, "organs": 4, "arm_lists": 6}

OPEN_MAPS = 0     # memory maps open through array_rows / open_maps (R11 test hook)
CELL_MAX = 40     # console without --wide (to_console): characters of a text cell before the cut (console_cell_max)
TWIN_MARKS = ("_unscaled", "_uncorrected", "_unclipped", "_with_broad", "_W0")   # D1 twin names (R9)

# Stage of an OUT-relative path (first folder), and the package that converts each stage (1.2)
STAGE_PACKAGE = {"build": "core", "effects": "core", "tensor": "core", "tables": "tables", "embed": "space",
                 "relations": "space", "graph": "space", "comparisons": "comparisons", "reference": "reference",
                 "xref": "xref", "validate": "validate-genotype"}
SECTION_STAGE = {"G1": "effects", "G2": "tables", "G3": "tables", "G4": "tables", "G5": "tables", "G6": "tables",
                 "G7": "embed", "G8": "relations", "G9": "graph", "G10": "graph", "D1": "tables", "D2": "tables",
                 "P1": "effects", "P2": "effects", "P3": "graph", "P4": "tables", "P5": "tables", "P6": "embed",
                 "P7": "tables", "L1": "tables", "L2": "tables", "L3": "tables", "L4": "tables", "L5": "tables",
                 "L6": "tables", "L7": "embed", "X1": "reference", "X2": "xref", "X3": "xref", "X4": "validate",
                 "X5": "xref", "X6": "xref", "X7": "xref", "X8": "validate", "X9": "validate", "X10": "validate",
                 "X10L": "validate", "X11": "validate", "C": "comparisons"}


def __getattr__(name):
    """DOSSIER_N_<LIST> / SUMMARY_N_<LIST>: the display parameters of schema_parts/surfaces_base.py."""
    m = re.fullmatch(r"(DOSSIER|SUMMARY)_N_([A-Z_]+)", name)
    if m:
        d = N_DOSSIER if m.group(1) == "DOSSIER" else N_SUMMARY
        k = m.group(2).lower()
        if k in d:
            return d[k]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class InputError(RuntimeError):
    """A file that exists lacks a required column, or cannot be read (R10): the dossier stops with this text."""


class InputAbsent(FileNotFoundError):
    """An optional input is absent: the section prints `0 of 0 rows: <stage> not run` (R10)."""


# ----------------------------------------------------------------------------- data classes (1.1)
@dataclass
class Section:
    title: str
    rows: pd.DataFrame
    k: int
    n_total: int
    path: str | None
    n_nan: int = 0
    flag_ids: frozenset = frozenset()
    xref: bool = False
    suite: str | None = None
    note: str = ""
    sid: str = ""
    absent: str = ""          # "<stage> not run" and the like: the section prints `0 of 0 rows: <absent>`
    n_tied: int = 0           # rows after the k-th with the k-th row's value (R4)
    source: str = ""          # "converted" or "legacy" (1.2)


@dataclass
class Dossier:
    kind: str
    key: int
    entity_id: str
    text: str
    data: dict = field(default_factory=dict)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------- files (R10, R11)
def _abs(out, rel):
    if os.path.isabs(str(rel)):
        return str(rel)
    return os.path.join(out, *str(rel).replace("\\", "/").split("/"))


def _exists(out, rel):
    return os.path.exists(_abs(out, rel))


def stage_of(rel: str) -> str | None:
    """The stage whose folder holds an OUT-relative path (the longest STAGE_DIRS prefix)."""
    r = str(rel).replace("\\", "/")
    best, blen = None, -1
    for st, d in common.STAGE_DIRS.items():
        if (r == d or r.startswith(d + "/")) and len(d) > blen:
            best, blen = st, len(d)
    return best


def read_json_strict(path) -> dict:
    """json.load of a file; an unreadable file raises (R10)."""
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _columns_of(p):
    if p.lower().endswith(".parquet"):
        return list(pq.read_schema(p).names)
    with open(p, encoding="utf-8") as fh:
        return fh.readline().rstrip("\r\n").split(",")


def check_inputs(out, rel, columns) -> None:
    """InputAbsent when the file is absent; InputError naming the first missing column (R10)."""
    p = _abs(out, rel)
    if not os.path.exists(p):
        raise InputAbsent(rel)
    if not columns:
        return
    try:
        have = set(_columns_of(p))
    except Exception as e:  # noqa: BLE001 - any read error stops with its text
        raise InputError(f"{rel} cannot be read: {e}") from e
    miss = [c for c in columns if c not in have]
    if miss:
        st = stage_of(rel) or "?"
        stamp = common.read_stamp(out, st) or {}
        raise InputError(f"{rel} has no column {miss[0]}: {st} version {stamp.get('version', '?')}; rerun {st}")


def with_twins(columns, rel, out=None) -> tuple:
    """`columns` with each column's declared twins (the columns of the FileSpec of `rel` whose twin_of names it, in
    FileSpec order) right after it (D1, R9: the twin in the next column; request vault--7). A twin listed in `columns`
    is moved after its value; with `out`, a twin the file does not hold is left out (an older output)."""
    try:
        spec_cols = schema.spec(rel).columns
    except Exception:  # noqa: BLE001 - a file without a FileSpec: no declared twins
        return tuple(columns)
    have = None
    if out is not None and _exists(out, rel):
        try:
            have = set(_columns_of(_abs(out, rel)))
        except Exception:  # noqa: BLE001 - an unreadable file: check_inputs / _table report it
            have = None
    tw = {}
    for c in spec_cols:
        if c.twin_of and (have is None or c.name in have):
            tw.setdefault(c.twin_of, []).append(c.name)
    listed = set(columns)
    placed = {t for v in columns for t in tw.get(v, ())}
    res = []
    for c in columns:
        if c in res or (c in placed and c not in tw):
            continue
        res.append(c)
        for t in tw.get(c, ()):
            if t not in res:
                res.append(t)
    return tuple(res + [c for c in columns if c in listed and c not in res])


def _table(out, rel, need=(), want=(), key=None, key_vals=None):
    """Rows of a table (parquet or csv): the required columns `need` (checked, R10) plus those of `want` the file has;
    rows with `key` in key_vals only (a partitioned table through common.read_rows, else a parquet filter)."""
    check_inputs(out, rel, need)
    p = _abs(out, rel)
    have = _columns_of(p)
    cols = list(dict.fromkeys(list(need) + [c for c in want if c in have]))
    if key is not None and key not in cols:
        cols = [key] + cols
    if p.lower().endswith(".csv"):
        df = pd.read_csv(p, usecols=cols)
    elif key is not None and key_vals is not None:
        parts = (common.read_json(common.parts_path(p)) or {}) if os.path.exists(common.parts_path(p)) else {}
        if parts.get("key") == key:
            df = common.read_rows(out, rel, cols, keys=list(key_vals))
        else:
            df = _scan_rows(p, cols, key, key_vals)
    else:
        df = pd.read_parquet(p, columns=cols)
    if key is not None and key_vals is not None:
        df = df[df[key].isin(list(key_vals))]
    return df.reset_index(drop=True)


def _scan_rows(path, cols, key, key_vals) -> pd.DataFrame:
    """Rows of a parquet file whose integer `key` is in key_vals, read one row group at a time: row groups whose
    statistics exclude the keys are skipped, the key column is read first and the other columns only for row groups
    that hold a match (2.5: one row group in memory, not the file)."""
    import pyarrow as pa
    want = np.unique(np.asarray([int(x) for x in key_vals], dtype=np.int64))
    pf = pq.ParquetFile(path)
    got = []
    try:
        md = pf.metadata
        ki = pf.schema_arrow.get_field_index(key)
        for i in range(md.num_row_groups):
            if not len(want):
                break
            try:
                st = md.row_group(i).column(ki).statistics
                if st is not None and st.has_min_max and (int(st.max) < want[0] or int(st.min) > want[-1]):
                    continue
            except (TypeError, ValueError, AttributeError, IndexError):
                pass
            kv = pf.read_row_group(i, columns=[key]).column(0).to_numpy(zero_copy_only=False)
            m = np.isin(kv, want)
            if m.any():
                t = pf.read_row_group(i, columns=cols)
                got.append(t.filter(pa.array(m)).to_pandas())
                del t
            del kv, m
        if not got:
            return pf.schema_arrow.empty_table().select(cols).to_pandas()
    finally:
        close = getattr(pf, "close", None)
        if close is not None:
            close()
        del pf
    return pd.concat(got, ignore_index=True) if len(got) > 1 else got[0]


def array_rows(out, rel, rows=None, cols=None) -> np.ndarray:
    """A copy of rows (and columns) of an .npy array read through a memory map that is closed before return (R11)."""
    global OPEN_MAPS
    a = np.load(_abs(out, rel), mmap_mode="r")
    OPEN_MAPS += 1
    try:
        x = a if rows is None else a[rows]
        if cols is not None:
            x = x[..., cols] if (rows is not None and np.ndim(rows) == 0) else x[:, cols]
        res = np.array(x, copy=True)
        del x
    finally:
        common.close_memmap(a)
        del a
        OPEN_MAPS -= 1
    return res


def _array_points(out, rel, index) -> np.ndarray:
    """a[index] (a tuple of integer arrays, one per axis) through a closed memory map."""
    global OPEN_MAPS
    a = np.load(_abs(out, rel), mmap_mode="r")
    OPEN_MAPS += 1
    try:
        res = np.array(a[tuple(np.asarray(i, dtype=np.int64) for i in index)], copy=True)
    finally:
        common.close_memmap(a)
        del a
        OPEN_MAPS -= 1
    return res


@contextmanager
def open_maps(out, rels):
    """{rel: memory map} of the arrays; every map is closed on exit (R11)."""
    global OPEN_MAPS
    maps = {}
    try:
        for r in rels:
            maps[r] = np.load(_abs(out, r), mmap_mode="r")
            OPEN_MAPS += 1
        yield maps
    finally:
        for r in list(maps):
            common.close_memmap(maps.pop(r))
            OPEN_MAPS -= 1


# ----------------------------------------------------------------------------- state, cache (REVIEW-DATA-DOCS-136)
def _stamp_times(out):
    d = os.path.join(out, "stages")
    res = []
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                try:
                    res.append((f, os.stat(os.path.join(d, f)).st_mtime_ns))
                except OSError:
                    pass
    return tuple(res)


def _state_key(out):
    return os.path.normcase(os.path.realpath(out)), _stamp_times(out)


class _Ctx:
    """Entity frames of one OUT state (read once per state; never written)."""

    def __init__(self, out):
        self.out = out
        self._cache = {}

    def get(self, name, fn):
        if name not in self._cache:
            self._cache[name] = fn()
        return self._cache[name]


@functools.lru_cache(maxsize=4)
def _ctx_cached(real_out, stamps):  # noqa: ARG001 - the stamps' times are the cache key
    return _Ctx(real_out)


def _ctx(out) -> _Ctx:
    return _ctx_cached(*_state_key(out))


# The e1e107c method version of each stage (contract 2.4: every converted stage sets a version above it, so a stamp
# at or below it was written by the e1e107c module; stages new in the plan have no entry). cli stamps `contract` on
# legacy stages too (2.5), so the contract key alone does not tell the two apart.
E1E107C_VERSION = {"build": 3, "effects": 3, "tensor": 2, "tables": 7, "embed": 5, "relations": 5, "graph": 7,
                   "reference": 3, "validate": 9}


def source(out, unit) -> str:
    """'converted' when the stage of the unit (a section id or an OUT-relative path) has a stamp with a contract and a
    version above its e1e107c version (written by a converted module), its module is converted
    (`common.is_converted`) and its package has landed; else 'legacy' (1.2)."""
    st = SECTION_STAGE.get(unit) or stage_of(unit)
    if st is None:
        return "legacy"
    stamp = common.read_stamp(out, st) or {}
    if "contract" not in stamp:
        return "legacy"
    try:
        ver = int(stamp.get("version"))
    except (TypeError, ValueError):
        return "legacy"
    if st in E1E107C_VERSION and ver <= E1E107C_VERSION[st]:
        return "legacy"
    if STAGE_PACKAGE.get(st) in schema.landed_packages() and common.is_converted(st):
        return "converted"
    return "legacy"


PLATE_OPTIONS = ("exclude_plates", "unreliable_plates")   # option keys whose values name plates by label


def _plate_keys_value(val, plate_of):
    """An option value naming plates (comma-separated labels or a list), each label replaced by 'plate:<index>' of the
    plate key table (exact label, else case-insensitive, as the effects stage resolves it), sorted; a label no plate
    has stays as written; '', 'none', 'no' give []. Other values unchanged."""
    if isinstance(val, str):
        names = [x.strip() for x in val.split(",") if x.strip()]
    elif isinstance(val, (list, tuple)):
        names = [str(x).strip() for x in val if str(x).strip()]
    else:
        return val
    if [n.lower() for n in names] in (["none"], ["no"]):
        return []
    low = {k.lower(): v for k, v in plate_of.items()}
    res = []
    for n in names:
        i = plate_of.get(n, low.get(n.lower()))
        res.append(f"plate:{i}" if i is not None else n)
    return sorted(set(res))


def _label_free_options(options, plate_of):
    """The stamp's options with the plate labels of PLATE_OPTIONS replaced by plate keys (request vault--5)."""
    if not isinstance(options, dict) or not any(k in options for k in PLATE_OPTIONS):
        return options
    return {k: (_plate_keys_value(v, plate_of) if k in PLATE_OPTIONS else v) for k, v in options.items()}


def run_id(out) -> str:
    """sha256 of the sorted (stage, version, contract, options) of the stamps and the data_digest columns of the
    gene and drug-dose key tables, first 16 hex characters (R13). The plate labels an option names (--exclude-plates
    and its legacy alias) are replaced by plate keys first, so the id is label-free (A1, A6; request vault--5)."""
    recs = []
    plate_of = None
    d = os.path.join(out, "stages")
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                st = read_json_strict(os.path.join(d, f))
                opts = st.get("options")
                if isinstance(opts, dict) and any(k in opts for k in PLATE_OPTIONS):
                    if plate_of is None:
                        try:
                            pl = keys.read(out, "plate", ["plate", "plate_label"])
                            plate_of = dict(zip(pl["plate_label"].astype(str), pl["plate"].astype(int)))
                        except keys.KeysMissing:
                            plate_of = {}
                    opts = _label_free_options(opts, plate_of)
                recs.append([st.get("stage"), st.get("version"), st.get("contract"), opts])
    recs.sort(key=lambda r: json.dumps(r, sort_keys=True, default=str))
    h = hashlib.sha256(json.dumps(recs, sort_keys=True, default=str).encode("utf-8"))
    for ent in ("gene", "dd"):
        try:
            dig = keys.read(out, ent, ["data_digest"])["data_digest"].astype(str).tolist()
        except keys.KeysMissing:
            dig = []
        h.update(("\n".join(dig)).encode("utf-8"))
    return h.hexdigest()[:16]


# ----------------------------------------------------------------------------- entities and labels (R7)
def _vehicle_record(out):
    st = common.read_stamp(out, "effects") or {}
    return st.get("vehicle") or {}


def _genes(out) -> pd.DataFrame:
    """The gene tokens, one row per col in col order (keys/genes, else the legacy atlas/effects/genes.csv). The
    e1e107c genes.csv also holds columns of kind 'module' (suite-list scores S_PHASE, G2M_PHASE, PROTEASOME, after the
    tokens in genes.csv and the dd x gene arrays): they are not tokens, so they are left out here and counted by
    _module_cols (brief 3.6, R2)."""
    c = _ctx(out)

    def load():
        try:
            df = keys.read(out, "gene")
        except keys.KeysMissing:
            df = None
        view = None
        mods = []
        for rel in ("atlas/effects/genes.parquet", "atlas/effects/genes.csv"):
            if _exists(out, rel):
                view = _table(out, rel, need=("col",), want=("token", "token_id", "symbol", "label", "kind",
                                                             "ensembl_id", "pooled_cpm", "median_line_cpm",
                                                             "n_lines_expressing"))
                if "kind" in view.columns:
                    tok = view["kind"].astype(str).to_numpy() == "gene"
                    mods = sorted(int(x) for x in view.loc[~tok, "col"].to_numpy())
                    view = view[tok].reset_index(drop=True)
                break
        c._cache["module_cols"] = mods
        if df is None:
            if view is None:
                raise InputAbsent("atlas/effects/genes.csv")
            df = view.rename(columns={"token": "token_id"})
            if "ensembl_id" not in df.columns and _exists(out, "tables/genes.parquet"):
                ens = _table(out, "tables/genes.parquet", need=("col",), want=("ensembl_id",))
                if "ensembl_id" in ens.columns:
                    df = df.merge(ens[["col", "ensembl_id"]], on="col", how="left")
        elif view is not None:
            extra = [x for x in view.columns if x not in df.columns]
            df = df.merge(view[["col"] + extra], on="col", how="left")
        return df.sort_values("col", kind="stable").reset_index(drop=True)
    return c.get("genes", load)


def _module_cols(out) -> list[int]:
    """The cols of kind 'module' in the legacy atlas/effects/genes.csv (e1e107c suite-list scores); [] otherwise."""
    _genes(out)
    return list(_ctx(out)._cache.get("module_cols", []))


def _token_pos(out) -> np.ndarray:
    """pos[col] = row of the token col in _genes (and in every G-row frame of this module); -1 for a col that is not
    a token (a module column of a legacy output)."""
    c = _ctx(out)

    def load():
        cols = _genes(out)["col"].to_numpy(dtype=np.int64)
        top = int(max([cols.max() if len(cols) else -1] + _module_cols(out))) + 1
        pos = np.full(top, -1, dtype=np.int64)
        pos[cols] = np.arange(len(cols), dtype=np.int64)
        return pos
    return c.get("token_pos", load)


def _module_note(out, where):
    """The sentence naming the module columns that a token list leaves out (empty when there are none)."""
    mods = _module_cols(out)
    if not mods:
        return ""
    return (f"; {where} also hold {len(mods)} columns of kind module (cols {', '.join(str(m) for m in mods)}: "
            "e1e107c suite-list scores, atlas/effects/genes.csv), not tokens, not listed and not counted in N")


def _dds(out) -> pd.DataFrame:
    c = _ctx(out)

    def load():
        try:
            df = keys.read(out, "dd")
        except keys.KeysMissing:
            df = None
        if df is None:
            rel = "atlas/effects/drugdose.csv"
            if not _exists(out, rel):
                raise InputAbsent(rel)
            df = _table(out, rel, need=("drug", "dose", "conc"))
            df.insert(0, "dd", np.arange(len(df), dtype=np.int64))
            names = sorted(set(df["drug"].astype(str)))      # legacy only: no drug key before core converts
            pos = {d: i for i, d in enumerate(names)}
            df.insert(1, "drug_rank", df["drug"].astype(str).map(pos).astype(np.int64))
            vr = _vehicle_record(out)
            if vr.get("rule"):
                df["is_vehicle"] = common.is_vehicle(df["drug"], common.VehicleRule(vr["rule"], vr["value"]))
        return df.sort_values("dd", kind="stable").reset_index(drop=True)
    return c.get("dds", load)


def _drugs(out) -> pd.DataFrame:
    c = _ctx(out)

    def load():
        try:
            return keys.read(out, "drug").sort_values("drug_rank", kind="stable").reset_index(drop=True)
        except keys.KeysMissing:
            pass
        dd = _dds(out)
        g = dd.groupby("drug_rank", sort=True)
        df = pd.DataFrame({"drug_rank": list(g.groups), "drug": g["drug"].first().astype(str).tolist()})
        if "is_vehicle" in dd.columns:
            df["is_vehicle"] = g["is_vehicle"].first().to_numpy()
        return df
    return c.get("drugs", load)


def _lines(out) -> pd.DataFrame:
    c = _ctx(out)

    def load():
        try:
            df = keys.read(out, "line")
        except keys.KeysMissing:
            df = None
        lab = None
        for rel in ("tables/lines.parquet", "atlas/effects/lines.parquet", "atlas/effects/lines.csv"):
            if _exists(out, rel):
                t = _table(out, rel, want=("line", "cell_line_id", "cell_name", "depmap_id", "Cell_ID_DepMap",
                                           "cellosaurus_id"))
                if "cell_name" in t.columns:
                    if "line" not in t.columns:
                        t.insert(0, "line", np.arange(len(t), dtype=np.int64))
                    # the legacy name of the DepMap id only where the file has no depmap_id: every column name of
                    # the frame unique (request lookups--3)
                    lab = (t.drop(columns=["Cell_ID_DepMap"]) if "depmap_id" in t.columns
                           else t.rename(columns={"Cell_ID_DepMap": "depmap_id"}))
                    lab = lab.loc[:, ~lab.columns.duplicated()]
                    break
        if df is None:
            if lab is None:
                raise InputAbsent("atlas/effects/lines.csv")
            df = lab
        elif lab is not None:
            extra = [x for x in lab.columns if x not in df.columns]
            df = df.merge(lab[["line"] + extra], on="line", how="left")
        if "cellosaurus_id" not in df.columns and "cell_line_id" in df.columns:
            # the line id as the source gives it (core joins the cell-line metadata on Cell_ID_Cellosaur = cell_line_id;
            # tables writes Cell_ID_Cellosaur itself): no pattern rule on the label text, so a relabelled id is mapped
            # like any label (request amend-r2--2); '' for a line without an id
            df["cellosaurus_id"] = df["cell_line_id"].fillna("").astype(str).to_numpy(dtype=object)
        return df.sort_values("line", kind="stable").reset_index(drop=True)
    return c.get("lines", load)


_ENTITY_FRAME = {"gene": _genes, "dd": _dds, "drug": _drugs, "line": _lines}
_LABEL_COLS = {"gene": ("symbol",), "dd": ("drug", "dose"), "drug": ("drug",), "line": ("cell_name",)}


def _frame(out, entity):
    return _ENTITY_FRAME[entity](out)


def labels_for(out, entity, keys_) -> pd.Series:
    """The display label of each key (gene: symbol; drug-dose: 'drug dose'; drug: drug; line: cell name)."""
    k = np.asarray(keys_, dtype=np.int64).reshape(-1)
    df = _add_labels(pd.DataFrame({"_k": k}), entity, "_k", out, prefix="_l_")
    cols = [c for c in df.columns if c.startswith("_l_")]
    lab = [" ".join(x for x in r if x) for r in df[cols].itertuples(index=False)] if cols else [""] * len(k)
    return pd.Series(lab, index=range(len(k)), dtype=object)


def _lab(v) -> str:
    """A label cell as text: '' for a missing value, numbers through common.fmt_num."""
    if v is None or (isinstance(v, float) and v != v) or v is pd.NA:
        return ""
    if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, (bool, np.bool_)):
        return common.fmt_num(v)
    return str(v)


def _add_labels(df, entity, keycol, out, prefix=""):
    """Label columns of an entity inserted right after its key column (R7: joined at display time)."""
    if keycol not in df.columns or df.empty:
        return df
    f = _frame(out, entity)                    # sorted by its key (the loaders sort)
    pos = list(df.columns).index(keycol) + 1
    kv = pd.to_numeric(df[keycol], errors="coerce").fillna(-1).astype(np.int64).to_numpy()
    fk = f[KEY_NAME[entity]].to_numpy(dtype=np.int64)
    at = np.searchsorted(fk, kv)
    hit = at < len(fk)
    hit[hit] = fk[at[hit]] == kv[hit]
    for c in _LABEL_COLS[entity]:
        name = prefix + c
        if c not in f.columns or name in df.columns:
            continue
        vals = f[c].to_numpy(dtype=object)
        df.insert(pos, name, [_lab(vals[a]) if h else "" for a, h in zip(at, hit)])
        pos += 1
    return df


def _key_form(name):
    m = re.fullmatch(r"\s*(col|dd|line|drug|plate|module)\s*:\s*(-?\d+)\s*", str(name))
    return (m.group(1), int(m.group(2))) if m else None


def _match(series, text, fold=False):
    s = series.astype(object).where(series.notna(), "").astype(str)
    if fold:
        return np.flatnonzero(s.str.casefold().to_numpy() == str(text).casefold())
    return np.flatnonzero(s.to_numpy() == str(text))


def _gene_alias_keys(out, name):
    """Gene keys whose HGNC alias or previous symbol equals the name (xref name keys, through xref_registry)."""
    for rel in ("reference/genes.parquet", "reference/annotations.parquet"):
        if not _exists(out, rel):
            continue
        try:
            t = xref_registry.read(out, rel, CONSUMER)
        except Exception:  # noqa: BLE001 - name keys are navigation only; an unreadable file gives no match
            return []
        cols = [c for c in ("aliases", "alias_symbols", "prev_symbols", "previous_symbols") if c in t.columns]
        if "col" not in t.columns or not cols:
            return []
        hits = set()
        want = str(name).casefold()
        for c in cols:
            for k, v in zip(t["col"].to_numpy(), t[c].astype(object).to_numpy()):
                if isinstance(v, str) and want in {x.strip().casefold() for x in re.split(r"[|,;]", v) if x.strip()}:
                    hits.add(int(k))
        return sorted(hits)
    return []


def _drug_name_keys(out, name):
    try:
        from . import mechanisms
    except ImportError:
        return []
    fn = getattr(mechanisms, "drug_name_keys", None)
    if fn is None:
        return []
    want = fn(str(name))
    want = {str(x).casefold() for x in (want if isinstance(want, (list, tuple, set)) else [want])}
    f = _drugs(out)
    got = []
    for k, d in zip(f["drug_rank"].to_numpy(), f["drug"].astype(str)):
        dk = fn(d)
        dk = {str(x).casefold() for x in (dk if isinstance(dk, (list, tuple, set)) else [dk])}
        if want & dk:
            got.append(int(k))
    return got


def _conc_equal(a, b):
    try:
        x, y = float(a), float(b)
    except (TypeError, ValueError):
        return False
    return math.isclose(x, y, rel_tol=1e-6, abs_tol=0.0) or f"{x:g}" == f"{y:g}"


def resolve(out, kind, name) -> list[int]:
    """Keys of the entities a name gives (R7, navigation only): a key form (col:N, dd:N, line:N, drug:N), else the
    first of exact label, symbol, token id, Ensembl id, xref name keys that matches (then the same, case folded);
    every match of that rule is returned, in key order. A drug-dose is named by its drug and its concentration
    ('<drug> <conc>' or a list [drug, conc])."""
    if kind not in KINDS:
        raise ValueError(f"kind {kind!r} is not one of {', '.join(KINDS)}")
    tokens = [str(x) for x in name] if isinstance(name, (list, tuple)) else [str(name)]
    text = " ".join(tokens).strip()
    f = _frame(out, kind)
    kc = KEY_NAME[kind]
    form = _key_form(text)
    if form is not None:
        want = {"gene": "col", "drug": "drug", "dd": "dd", "line": "line"}[kind]
        if form[0] != want:
            return []
        return [form[1]] if form[1] in set(f[kc].astype(np.int64).tolist()) else []
    kv = f[kc].astype(np.int64).to_numpy()
    if kind == "dd":
        drug, conc = text, None
        if len(tokens) >= 2:
            drug, conc = " ".join(tokens[:-1]), tokens[-1]
        elif " " in text:
            a, b = text.rsplit(" ", 1)
            try:
                float(b)
                drug, conc = a, b
            except ValueError:
                pass
        for fold in (False, True):
            idx = _match(f["drug"], drug, fold)
            if conc is not None:
                idx = [i for i in idx if _conc_equal(f["conc"].iloc[i], conc) or str(f["dose"].iloc[i]) == conc]
            if len(idx):
                return sorted(int(kv[i]) for i in idx)
        return []
    fields = {"gene": ("label", "symbol", "token_id", "ensembl_id"), "drug": ("drug",),
              "line": ("cell_name", "cell_line_id", "depmap_id", "cellosaurus_id")}[kind]
    for fold in (False, True):
        for c in fields:
            if c in f.columns:
                idx = _match(f[c], text, fold)
                if len(idx):
                    return sorted(int(kv[i]) for i in idx)
    if kind == "gene":
        return _gene_alias_keys(out, text)
    if kind == "drug":
        return sorted(_drug_name_keys(out, text))
    return []


# ----------------------------------------------------------------------------- orders and caps (R3, R4)
def ordered(values, key, descending=True) -> tuple[np.ndarray, np.ndarray, int]:
    """(order, rank, n_nan): positions by value (descending or ascending), NaN last, then key ascending (stable);
    rank[i] is the competition rank of the i-th ordered row (1, 2, 2, 4), 0 for NaN; n_nan counts NaN values."""
    v = np.asarray(values, dtype=np.float64)
    kk = np.asarray(key)
    nan = np.isnan(v)
    vv = np.where(nan, 0.0, -v if descending else v)
    order = np.lexsort((kk, vv, nan))
    sv = v[order]
    rank = np.zeros(len(order), dtype=np.int64)
    for i in range(len(order)):
        if np.isnan(sv[i]):
            continue
        rank[i] = rank[i - 1] if i > 0 and sv[i] == sv[i - 1] else i + 1
    return order.astype(np.int64), rank, int(nan.sum())


def cap(order, n) -> tuple[np.ndarray, int, int]:
    """(shown positions, k, N): the first n of the declared order (common.cap_rows; n None shows all)."""
    order = np.asarray(order)
    sel = common.cap_rows(len(order), n)
    return order[sel], int(len(sel)), int(len(order))


def _tied_beyond(sorted_values, k):
    sv = np.asarray(sorted_values, dtype=np.float64)
    if k <= 0 or k >= len(sv) or np.isnan(sv[k - 1]):
        return 0
    return int(np.sum(sv[k:] == sv[k - 1]))


def _rank_text(rank, sorted_values):
    """Competition ranks as text, a shared rank followed by '='."""
    sv = np.asarray(sorted_values, dtype=np.float64)
    res = []
    for i, r in enumerate(rank):
        if r == 0:
            res.append("")
            continue
        tied = (i > 0 and sv[i] == sv[i - 1]) or (i + 1 < len(sv) and sv[i] == sv[i + 1])
        res.append(f"{int(r)}=" if tied else str(int(r)))
    return res


def _ordered_section(title, df, value_col, key_cols, descending, n, path, n_total=None, sid="", note="",
                     level=None, out=None, value=None):
    """The first n rows of df by value (NaN last, then the keys), with a rank column '#'; k of N; ties (R4)."""
    vals = np.asarray(df[value_col] if value is None else value, dtype=np.float64)
    if isinstance(key_cols, str):
        key_cols = [key_cols]
    if len(key_cols) == 1:
        order, rank, n_nan = ordered(vals, df[key_cols[0]].to_numpy(), descending)
    else:
        kv = [df[c].to_numpy() for c in reversed(key_cols)]
        nan = np.isnan(vals)
        vv = np.where(nan, 0.0, -vals if descending else vals)
        order = np.lexsort(tuple(kv) + (vv, nan)).astype(np.int64)
        sv = vals[order]
        rank = np.zeros(len(order), dtype=np.int64)
        for i in range(len(order)):
            if not np.isnan(sv[i]):
                rank[i] = rank[i - 1] if i > 0 and sv[i] == sv[i - 1] else i + 1
    n_nan = int(np.isnan(vals).sum())
    shown, k, total = cap(order, n)
    sv = vals[order]
    rows = df.iloc[shown].reset_index(drop=True)
    rows.insert(0, "#", _rank_text(rank[:k], sv)[:k] if k else [])
    sec = Section(title=title, rows=rows, k=k, n_total=total if n_total is None else n_total, path=path,
                  n_nan=n_nan, note=note, sid=sid, n_tied=_tied_beyond(sv, k))
    if level is not None and out is not None:
        _flag_column(sec, out, level)
    return sec


def _one_row(title, df, sid="", note="", path=None, level=None, out=None):
    sec = Section(title=title, rows=df.reset_index(drop=True), k=len(df), n_total=len(df), path=path, note=note,
                  sid=sid)
    if level is not None and out is not None:
        _flag_column(sec, out, level)
    return sec


def _absent(title, sid, reason, xref=False, note=""):
    return Section(title=title, rows=pd.DataFrame(), k=0, n_total=0, path=None, sid=sid, absent=reason, xref=xref,
                   note=note)


# ----------------------------------------------------------------------------- flags (R5)
def flag_cell(ids: str) -> str:
    """The ids of one row as shown: 'id1; id2' (sorted, as stored)."""
    parts = sorted({x.strip() for x in re.split(r"[;,]", str(ids or "")) if x.strip()})
    return "; ".join(parts)


def _flag_unit(out, fid):
    folder = flags.flag_folder(fid)
    rec = f"{folder}/{fid}_record.parquet"
    dense = f"{folder}/{fid}.npy"
    return (rec if _exists(out, rec) else None), (dense if _exists(out, dense) else None)


def _stored_ids(df) -> list[set]:
    """Per row the ids of a stored `flag_ids` column (empty sets without one)."""
    ids = [set() for _ in range(len(df))]
    if "flag_ids" in df.columns:
        for i, v in enumerate(df["flag_ids"].astype(object).to_numpy()):
            if isinstance(v, str) and v:
                ids[i] |= {x.strip() for x in re.split(r"[;,]", v) if x.strip()}
    return ids


def _level_ids(out, level, kv_of: dict, n: int, ids: list) -> None:
    """Adds to ids[i] the id of every registry flag whose level's key columns are the names `level` (any order) and
    whose file exists in `out`, set at row i's keys kv_of[<key column>][i] (int arrays; -1 or NaN: no key)."""
    level = tuple(level)
    if not n:
        return
    try:
        reg = flags.registry()
    except Exception:  # noqa: BLE001 - an unreadable registry shows no ids; test_contract reports it
        reg = {}
    for fid in sorted(reg):
        e = reg[fid]
        try:
            kc = tuple(flags.key_columns(e.level))
        except Exception:  # noqa: BLE001
            continue
        if set(kc) != set(level) or len(kc) != len(level):
            continue
        try:
            rec, dense = _flag_unit(out, fid)
        except Exception:  # noqa: BLE001 - a flag of a stage without a folder in this output
            continue
        kv = [pd.to_numeric(pd.Series(kv_of[c]), errors="coerce").fillna(-1).astype(np.int64).to_numpy() for c in kc]
        if rec is not None:            # the record rows of the shown first keys only (request lookups--7)
            ok = np.all([x >= 0 for x in kv], axis=0)
            hit = np.zeros(n, dtype=bool)
            if ok.any():
                s = _scan_rows(_abs(out, rec), list(kc), kc[0], np.unique(kv[0][ok]))
                if len(s):
                    hit[ok] = _keys_in([x[ok] for x in kv], [s[c].to_numpy().astype(np.int64) for c in kc])
                del s
        elif dense is not None:
            ok = np.all([x >= 0 for x in kv], axis=0)
            hit = np.zeros(n, dtype=bool)
            if ok.any():
                hit[ok] = _array_points(out, dense, [x[ok] for x in kv]).astype(bool)
        else:
            continue
        for i in np.flatnonzero(hit):
            ids[i].add(fid)


def _keys_in(rows, recs) -> np.ndarray:
    """Per row whether its key tuple (rows: one int array per key column, values >= 0) is among the key tuples of
    `recs` (the same columns): each tuple packed into one int64 (mixed radix of the columns' sizes), or coded by
    np.unique over both sets when the packing does not fit (request lookups--7)."""
    rows = [np.asarray(x, dtype=np.int64) for x in rows]
    recs = [np.asarray(x, dtype=np.int64) for x in recs]
    n = len(rows[0]) if rows else 0
    if not n or not len(recs[0]):
        return np.zeros(n, dtype=bool)
    size = [int(max(int(a.max()), int(b.max()))) + 1 for a, b in zip(rows, recs)]
    if math.prod(size) < 2 ** 62:
        pa, pb = np.zeros(n, dtype=np.int64), np.zeros(len(recs[0]), dtype=np.int64)
        for a, b, m in zip(rows, recs, size):
            pa, pb = pa * m + a, pb * m + b
        return np.isin(pa, pb)
    both = np.concatenate([np.stack(rows, axis=1), np.stack(recs, axis=1)])
    _u, code = np.unique(both, axis=0, return_inverse=True)
    code = np.asarray(code).reshape(-1)
    return np.isin(code[:n], code[n:])


def _set_flags(sec: Section, df, ids) -> None:
    df = df.drop(columns=["flag_ids"], errors="ignore").copy()
    df["Flags"] = [flag_cell(";".join(s)) for s in ids]
    sec.rows = df
    sec.flag_ids = frozenset(sec.flag_ids | {x for s in ids for x in s})


def _flag_column(sec: Section, out, level):
    """Column `Flags` (last): per row the ids of every registry flag whose level's key columns are the row's keys
    `level` and whose file exists, joined with the row's stored `flag_ids` when the table has them."""
    df = sec.rows
    level = tuple(level)
    ids = _stored_ids(df)
    if len(df) and all(c in df.columns for c in level):
        _level_ids(out, level, {c: df[c].to_numpy() for c in level}, len(df), ids)
    _set_flags(sec, df, ids)


def _pair_flag_column(sec: Section, out, a, b, level):
    """Column `Flags` (last) of a table of pairs: per row its stored `flag_ids` joined with the ids of every registry
    flag of the pair level whose key columns are `level` (k0, k1), set at (a, b) or at (b, a): a pair row shows the
    ids of both orientations (R5; request vault--6). `a`, `b`: a column name of the rows or one key for every row."""
    df = sec.rows
    n = len(df)
    ids = _stored_ids(df)

    def _keys(x):
        return df[x].to_numpy() if isinstance(x, str) else np.full(n, int(x), dtype=np.int64)
    if n:
        va, vb = _keys(a), _keys(b)
        k0, k1 = level
        _level_ids(out, level, {k0: va, k1: vb}, n, ids)
        _level_ids(out, level, {k0: vb, k1: va}, n, ids)
    _set_flags(sec, df, ids)


def flag_legend(ids, out) -> list[str]:
    """One line per id shown: id, rule, thresholds in effect (the producing stage's info.json flag_thresholds),
    level, stage. Every line starts with 'Flags:' (R5)."""
    res = []
    for fid in sorted(set(ids)):
        try:
            e = flags.entry(fid)
        except Exception:  # noqa: BLE001 - an id not in the registry is shown alone (test_contract reports it)
            res.append(f"Flags: {fid}: not in the registry")
            continue
        rel = f"{common.STAGE_DIRS.get(e.stage, e.stage)}/info.json"
        try:
            info = read_json_strict(_abs(out, rel)) if out is not None and _exists(out, rel) else {}
        except (OSError, ValueError):
            info = {}
        rec = (info.get("flag_thresholds") or {}).get(fid)
        if rec:
            thr = ", ".join(f"{k} = {common.fmt_num(v, 6)}" for k, v in sorted(rec.items()))
        else:
            thr = f"none recorded in {rel}"
        res.append(f"Flags: {fid}: {e.rule}; thresholds {thr}; level {', '.join(e.level)}; stage {e.stage}")
    return res


# ----------------------------------------------------------------------------- numbers in text (R8, R15)
def q_text(log10_q) -> str:
    """A q value from its stored log10 (R8)."""
    return common.fmt_q(log10_q=log10_q)


def json_value(x):
    """A value for JSON (R15): NaN as None, +inf as 'inf', -inf as '-inf'; numpy scalars as Python numbers."""
    if x is None:
        return None
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        v = float(x)
        if v != v:
            return None
        if math.isinf(v):
            return "inf" if v > 0 else "-inf"
        return v
    if isinstance(x, (list, tuple, np.ndarray)):
        return [json_value(v) for v in x]
    if isinstance(x, dict):
        return {str(k): json_value(v) for k, v in x.items()}
    if x is pd.NA or x is pd.NaT:
        return None
    return str(x)


def json_number(x) -> float:
    """The reader of json_value's coding: None as NaN, 'inf' / '-inf' as infinities."""
    if x is None:
        return float("nan")
    if isinstance(x, str):
        return {"inf": math.inf, "-inf": -math.inf}.get(x.strip(), float("nan"))
    return float(x)


def banned_hits(text) -> list[str]:
    """The matches of common.BANNED_WORDS and of the signs of common.BANNED_SIGNS in a text (R6)."""
    return [m for m, _pos in common.banned_hits(text)]


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (float, np.floating)) and math.isinf(float(v)):
        return "inf" if v > 0 else "-inf"
    s = common.fmt_num(v, 6)
    return s.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _display_frame(df: pd.DataFrame) -> pd.DataFrame:
    """The table as printed: a q column (text of common.fmt_q) after each stored log10_q column (R8); Flags last."""
    cols = []
    data = {}
    for c in df.columns:
        if c == "Flags":
            continue
        data[c] = [_cell(v) for v in df[c].astype(object).to_numpy()]
        cols.append(c)
        if str(c).startswith("log10_q"):
            qc = "q" + str(c)[len("log10_q"):]
            data[qc] = [q_text(v) for v in df[c].to_numpy()]
            cols.append(qc)
    if "Flags" in df.columns:
        data["Flags"] = [str(v) for v in df["Flags"].to_numpy()]
        cols.append("Flags")
    return pd.DataFrame({c: data[c] for c in cols}, columns=cols)


def _kn_line(sec: Section) -> str:
    if sec.absent:
        return f"0 of 0 rows: {sec.absent}"
    s = common.k_of_n(sec.k, sec.n_total, sec.path)
    if sec.n_nan:
        s += f", {sec.n_nan:,} NaN"
    if sec.n_tied:
        s += f" (+{sec.n_tied} tied with row {sec.k})"
    return s


# ----------------------------------------------------------------------------- rendering (2.1)
def _md_table(df: pd.DataFrame, xref=False) -> list[str]:
    d = _display_frame(df)
    if not len(d.columns):
        return []
    head = [("Xref " + str(c)) if xref else str(c) for c in d.columns]
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    for row in d.itertuples(index=False):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return lines


def _split(sections):
    secs = list(sections)
    return ([s for s in secs if not s.xref and s.sid != "C"], [s for s in secs if s.xref],
            [s for s in secs if s.sid == "C" and not s.xref])


def to_markdown(sections, link=None, out=None) -> str:
    """Numeric sections (title, k of N, table, note), the flag legend of every id shown (thresholds from the
    info.json files of `out`), the cross-reference blocks (`Cross-reference: <source> (<n> fields)` and a table
    whose headers start with 'Xref'), then the comparisons lines (R1, R5). link(entity, key) may return a note link
    for a key cell ('[[note]]'); None prints keys only."""
    num, xr, cmp_ = _split(sections)
    lines, ids = [], set()
    for s in num:
        lines += [f"## {s.title}", _kn_line(s)]
        if not s.absent:
            lines += _md_table(_linked(s.rows, link) if link is not None else s.rows)
        if s.note:
            lines.append(s.note)
        lines.append("")
        ids |= set(s.flag_ids)
    if ids:
        lines += flag_legend(ids, out) + [""]
    for s in xr:
        lines.append(f"## {s.suite or s.title}")
        if s.absent:
            lines.append(_kn_line(s))
        else:
            lines.append(f"Cross-reference: {s.path or '-'} ({len(s.rows.columns)} fields)")
            lines += _md_table(s.rows, xref=True)
            lines.append(_kn_line(s))
        if s.note:
            lines.append(s.note)
        lines.append("")
    for s in cmp_:
        lines += [f"## {s.title}", _kn_line(s)]
        if not s.absent and "line" in s.rows.columns:
            lines += [str(x) for x in s.rows["line"].tolist()]
        if s.note:
            lines.append(s.note)
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def _linked(rows, link):
    rows = rows.copy()
    for col, ent in (("col", "gene"), ("dd", "dd"), ("line", "line"), ("drug_rank", "drug")):
        if col in rows.columns:
            rows[col] = [(link(ent, int(v)) or v) if pd.notna(v) else v for v in rows[col]]
    return rows


def to_console(sections, width, wide=False, out=None) -> str:
    """The text of `to_markdown` (pipe tables, the form the text rules of contract 5.6.4 read) for a console of
    `width` columns: unless wide, each section narrowed (`narrow`: the leading columns that fit, the first column and
    Flags always kept, a value and its twins kept or left out together, the others named on a note line under the
    table; a text cell over CELL_MAX characters cut with '... (k of N characters)'; numbers never cut). R1, R3, R9;
    request lookups--2."""
    secs = list(sections)
    return to_markdown(secs if wide else [narrow(s, width) for s in secs], out=out)


def narrow(sec, width):
    """A copy of a section for a console of `width` columns: the leading columns that fit (the first column and
    Flags kept), the others named in the note ('<d> of <c> columns left out for width: a, b; --wide shows them');
    text cells over CELL_MAX characters cut with '... (k of N characters)' (LOOKUPS-EXPLORER-07, -08)."""
    if sec.absent or sec.sid == "C" or not isinstance(sec.rows, pd.DataFrame) or not len(sec.rows.columns):
        return sec
    rows = sec.rows.copy()
    for c in rows.columns:
        if not (pd.api.types.is_numeric_dtype(rows[c]) or pd.api.types.is_bool_dtype(rows[c])):
            rows[c] = [(v[:CELL_MAX] + f"... ({CELL_MAX} of {len(v)} characters)") if isinstance(v, str) and
                       len(v) > CELL_MAX else v for v in rows[c]]
    disp = _display_frame(rows)
    pre = 5 if sec.xref else 0
    w = {c: max([len(str(c)) + pre] + [len(str(v)) for v in disp[c]]) + 3 for c in disp.columns}
    cols = list(rows.columns)
    keep_set, used = set(), 1
    for i, unit in enumerate(twin_units(cols, sec.path)):     # a value and its twins: kept or left out together
        cw = 0
        for c in unit:
            cw += w.get(c, len(str(c)) + 3)
            if str(c).startswith("log10_q"):
                cw += w.get("q" + str(c)[len("log10_q"):], 0)
        if i == 0 or unit == ["Flags"] or used + cw <= width:
            keep_set.update(unit)
            used += cw
    keep = [c for c in cols if c in keep_set]
    dropped = [c for c in cols if c not in keep_set]
    if not dropped:
        return replace(sec, rows=rows)
    note = f"{len(dropped)} of {len(cols)} columns left out for width: {', '.join(map(str, dropped))}; --wide " \
           "shows them"
    return replace(sec, rows=rows[keep], note=(sec.note + "\n" if sec.note else "") + note)


def twin_units(cols, path=None):
    """The columns grouped into units, in the order of each unit's first column: a value with its twins (the
    columns its FileSpec declares twin_of it, and the columns whose name with every TWIN_MARKS part taken out is
    its name, e.g. z / z_unscaled, n_call_plus / n_call_unscaled_plus, best_up_z / best_up_unscaled_z); 'Flags'
    alone. A console keeps or leaves out a unit as a whole (R9: no value shown without its twin)."""
    def base(c):
        b = str(c)
        for m in TWIN_MARKS:
            b = b.replace(m, "")
        return b
    root = {c: c for c in cols}

    def find(c):
        while root[c] != c:
            root[c] = root[root[c]]
            c = root[c]
        return c
    by_base = {}
    for c in cols:
        if c != "Flags":
            by_base.setdefault(base(c), []).append(c)
    pairs = [(v[0], t) for v in by_base.values() for t in v[1:]]
    try:
        spec = schema.spec_for(path) if path else None
    except Exception:  # noqa: BLE001 - a path without a FileSpec: the names only
        spec = None
    for c in (spec.columns if spec is not None else ()):
        if c.twin_of and c.name in root and c.twin_of in root and "Flags" not in (c.name, c.twin_of):
            pairs.append((c.twin_of, c.name))
    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra != rb:
            first, second = (ra, rb) if cols.index(ra) < cols.index(rb) else (rb, ra)
            root[second] = first
    units = {}
    for c in cols:
        units.setdefault(find(c), []).append(c)
    return list(units.values())


def to_json(sections, head=None) -> dict:
    """{"sections": [...]} with each section's rows as records (numbers as stored, R15 coding); head: entity fields."""
    res = []
    for s in sections:
        rows = s.rows.drop(columns=["#"], errors="ignore") if not s.absent else pd.DataFrame()
        recs = [{str(c): json_value(v) for c, v in zip(rows.columns, r)} for r in
                rows.astype(object).itertuples(index=False)]
        res.append({"id": s.sid, "title": s.title, "k": int(s.k), "n_total": int(s.n_total), "path": s.path,
                    "n_nan": int(s.n_nan), "n_tied": int(s.n_tied), "xref": bool(s.xref), "suite": s.suite,
                    "note": s.note, "absent": s.absent, "flag_ids": sorted(s.flag_ids), "source": s.source,
                    "columns": [str(c) for c in rows.columns], "rows": recs})
    d = {"sections": res}
    if head:
        d["entity"] = json_value(head)
    return d


# ----------------------------------------------------------------------------- dispatch (1.2)
def _run(sid, legacy_fn, out, key, n, title=None):
    """The section from the source package's surface part when the output's stage is converted (`source`) and the
    part has landed, else the legacy reader; an absent optional input gives `0 of 0 rows: <stage> not run` (R10)."""
    from . import surface_parts
    fn = surface_parts.section(sid) if source(out, sid) == "converted" else None
    src = "converted" if fn is not None else "legacy"
    try:
        res = fn(out, key, n) if fn is not None else legacy_fn(out, key, n)
    except InputAbsent as e:
        st = stage_of(str(e.args[0]) if e.args else "") or SECTION_STAGE.get(sid, "?")
        res = _absent(title or sid, sid, f"{st} not run", xref=sid.startswith("X"),
                      note=f"input absent: {e.args[0] if e.args else ''}")
        src = "legacy"
    secs = res if isinstance(res, list) else [res]
    for s in secs:
        s.sid = s.sid or sid
        s.source = s.source or src
    return secs


def _nd(n, name):
    return None if n is None else n.get(name, N_DOSSIER.get(name))


def _arr_rel(name):
    return f"atlas/effects/{name}.npy"


# ----------------------------------------------------------------------------- gene sections (2.2)
def _g1(out, col, n):
    g = _genes(out)
    row = g[g["col"] == col].copy()
    want = ["col", "kind", "token_id", "symbol", "label", "ensembl_id", "reads_total", "data_digest",
            "gene_key_tie_group", "gene_key_tie_size", "pooled_cpm", "median_line_cpm", "n_lines_expressing"]
    row = row[[c for c in want if c in row.columns]]
    if _exists(out, "tables/genes.parquet"):
        t = _table(out, "tables/genes.parquet", need=("col",), want=("pooled_cpm", "median_line_cpm",
                                                                    "n_lines_expressing", "n_dd_with_value",
                                                                    "flag_ids"), key="col", key_vals=[col])
        extra = [c for c in t.columns if c not in row.columns]
        if extra:
            row = row.merge(t[["col"] + extra], on="col", how="left")
    return _one_row("Token", row, note="Keys: atlas/effects/keys/genes.parquet (legacy: atlas/effects/genes.csv); "
                    "expression: tables/genes.parquet", level=("col",), out=out)


def _g2(out, col, n):
    rel = _arr_rel("DD_z")
    check_inputs(out, rel, ())
    z = array_rows(out, rel, cols=col).astype(np.float64)
    d = {"n_dd": len(z), "n_z_gt_0": int(np.sum(z > 0)), "n_z_lt_0": int(np.sum(z < 0)),
         "n_z_eq_0": int(np.sum(z == 0)), "n_z_nan": int(np.sum(np.isnan(z)))}
    for nm, lab in (("DD_call", ""), ("DD_call_unscaled", "_unscaled")):
        if _exists(out, _arr_rel(nm)):
            c = array_rows(out, _arr_rel(nm), cols=col)
            d[f"n_call{lab}_plus"] = int(np.sum(c == 1))
            d[f"n_call{lab}_minus"] = int(np.sum(c == -1))
            if not lab:
                d["n_call_zero"] = int(np.sum(c == 0))
    absent = [nm for nm in ("DD_call", "DD_call_unscaled") if not _exists(out, _arr_rel(nm))]
    note = f"Counts over the column of {rel}" + (f"; not in this output: {', '.join(absent)}" if absent else "")
    return _one_row("Pooled response counts over every drug-dose", pd.DataFrame([d]), note=note, path=rel)


# (shown column, atlas/effects array): each corrected array is followed by its uncorrected twins (D1, R9; 10-core
# 3.10: DD_lfc_W0 twin of DD_lfc, DD_lfc_raw twin of DD_lfc_W0, DD_*_unscaled twins of the scaled arrays)
_DD_ARRAYS = (("z", "DD_z"), ("z_unscaled", "DD_z_unscaled"),
              ("lfc", "DD_lfc"), ("lfc_W0", "DD_lfc_W0"), ("lfc_raw", "DD_lfc_raw"),
              ("log10_q_up", "DD_log10_qup"), ("log10_q_up_unscaled", "DD_log10_qup_unscaled"),
              ("log10_q_down", "DD_log10_qdn"), ("log10_q_down_unscaled", "DD_log10_qdn_unscaled"),
              ("q_up", "DD_qup"), ("q_up_unscaled", "DD_qup_unscaled"),
              ("q_down", "DD_qdn"), ("q_down_unscaled", "DD_qdn_unscaled"),
              ("call", "DD_call"), ("call_unscaled", "DD_call_unscaled"))
# (corrected column, twin column) pairs of _DD_ARRAYS: the twin is the next column when both arrays exist
DD_TWINS = (("z", "z_unscaled"), ("lfc", "lfc_W0"), ("lfc_W0", "lfc_raw"), ("log10_q_up", "log10_q_up_unscaled"),
            ("log10_q_down", "log10_q_down_unscaled"), ("q_up", "q_up_unscaled"), ("q_down", "q_down_unscaled"),
            ("call", "call_unscaled"))
_SIDE_RE = re.compile(r"_(up|down)(?:_|$)")


def _dd_values(out, rows=None, cols=None, sign=+1):
    """Columns of the atlas/effects dd x gene arrays at a row (dd) or a column (col), each corrected array followed by
    its twins; the q of the sign's side. Legacy outputs hold DD_qup / DD_qdn (float32 q) where converted ones hold the
    log10 forms (CORE-06). Returns ({column: values}, [absent arrays])."""
    data, absent = {}, []
    have_log = _exists(out, _arr_rel("DD_log10_qup"))
    for name, arr in _DD_ARRAYS:
        m = _SIDE_RE.search(name)
        if m and (m.group(1) == "up") != (sign > 0):
            continue
        if (name.startswith("q_") and have_log) or (name.startswith("log10_q") and not have_log):
            continue                                  # one q form per output: log10 (converted) or float32 (legacy)
        if not _exists(out, _arr_rel(arr)):
            absent.append(arr)
            continue
        data[name] = array_rows(out, _arr_rel(arr), rows=rows, cols=cols)
    return data, absent


def _gene_dd_side(out, col, n, sign):
    rel = _arr_rel("DD_z")
    check_inputs(out, rel, ())
    data, absent = _dd_values(out, cols=col, sign=sign)
    dd = _dds(out)
    df = pd.DataFrame({"dd": dd["dd"].to_numpy()})
    df = _add_labels(df, "dd", "dd", out)
    if "conc" in dd.columns:
        df["conc"] = dd["conc"].to_numpy()
    for k, v in data.items():
        df[k] = v
    legacy_note = ""
    if _exists(out, "tables/drug_effects.parquet") and not _exists(out, "tables/gene_dd.parquet"):
        side = "up" if sign > 0 else "down"
        t = _table(out, "tables/drug_effects.parquet", need=("col", "dd"),
                   want=("n_lines_measured", f"n_lines_{side}", "n_wells", "lfc_vs_dmso"), key="col", key_vals=[col])
        extra = [c for c in t.columns if c not in ("col",) and c not in df.columns]
        if extra:
            df = df.merge(t[["dd"] + extra], on="dd", how="left")
            legacy_note = (f"; {', '.join(extra)}: tables/drug_effects.parquet, whose rows are stored for "
                           "abs(z) >= 3 or q < 0.10 (empty elsewhere)")
    z = df["z"].to_numpy(dtype=np.float64)
    sel = (z > 0) if sign > 0 else (z < 0)
    sub = df[sel].reset_index(drop=True)
    sub.insert(1, "col", col)
    title = ("Drug-doses with z > 0, by z descending, then dd" if sign > 0
             else "Drug-doses with z < 0, by z ascending, then dd")
    note = (f"Values: column {col} of the atlas/effects arrays" +
            (f"; not in this output: {', '.join(absent)}" if absent else "") + legacy_note)
    sec = _ordered_section(title, sub, "z", "dd", sign > 0, _nd(n, "drugs"), rel, note=note, level=("dd", "col"),
                           out=out)
    sec.rows = sec.rows.drop(columns=["col"])
    return sec


def _g3(out, col, n):
    return _gene_dd_side(out, col, n, +1)


def _g4(out, col, n):
    return _gene_dd_side(out, col, n, -1)


def _g5(out, col, n):
    rel = "tables/line_effects.parquet"
    t = _table(out, rel, need=("col", "line"),
               want=("baseline_cpm", "expressed", "n_dd_with_value", "n_dd_up", "n_dd_down", "n_dd_up_unscaled",
                     "n_dd_down_unscaled", "n_dd_up_all", "n_dd_down_all", "best_up_dd", "best_up_lfc", "best_up_z",
                     "best_up_z_unscaled", "best_up_n_tied", "response_sd", "response_sd_n", "flag_ids"),
               key="col", key_vals=[col])
    t = _add_labels(t, "line", "line", out)
    v = t.get("n_dd_up", pd.Series(np.nan, index=t.index)).astype(float) + \
        t.get("n_dd_down", pd.Series(np.nan, index=t.index)).astype(float)
    sec = _ordered_section("Lines, by n_dd_up + n_dd_down descending, then line", t, None, "line", True,
                           _nd(n, "lines"), rel, level=("line", "col"), out=out,
                           value=v.to_numpy())
    sec.rows = sec.rows.drop(columns=["col"], errors="ignore")
    return sec


def _g6(out, col, n):
    rel = "tables/drug_line_top.parquet"
    t = _table(out, rel, need=("col", "direction", "rank", "dd", "line"),
               want=("rank_n_tied", "lfc", "z", "z_unscaled", "pooled_lfc", "pooled_z", "n_cells_passing",
                     "n_tied_beyond"), key="col", key_vals=[col])
    t = t.drop(columns=["col"])
    t["_d"] = (t["direction"].astype(str) != "up").astype(np.int64)
    t = t.sort_values(["_d", "rank", "dd", "line"], kind="stable").drop(columns=["_d"]).reset_index(drop=True)
    t = _add_labels(t, "dd", "dd", out)
    t = _add_labels(t, "line", "line", out)
    shown, k, total = cap(np.arange(len(t)), _nd(n, "single"))
    return Section(title="Single (drug-dose, line) cells, direction up then down, by stored rank",
                   rows=t.iloc[shown].reset_index(drop=True), k=k, n_total=total, path=rel,
                   note="Rows stored per direction (tables param TOP_CELLS); all per-line values: tensor/DDL_z.npy")


def _g7(out, col, n):
    rows = {"col": [col]}
    note = []
    if _exists(out, "embed/genes.parquet"):
        t = _table(out, "embed/genes.parquet", need=("col",),
                   want=("in_fit", "included", "n_responsive_contexts", "n_finite_contexts", "n_sig_drugdoses",
                         "n_sig_drugdoses_unscaled", "line_evidence", "vector_norm", "vector_norm_unscaled",
                         "vector_norm_with_broad", "represented_fraction", "n_sig_dd_flagged", "n_sig_dd_unflagged",
                         "flag_ids"), key="col", key_vals=[col])
        for c in t.columns:
            if c != "col":
                rows[c] = [t[c].iloc[0] if len(t) else np.nan]
        note.append("embed/genes.parquet")
        note.append(_embed_params(out))
    else:
        note.append("embed not run")
    if _exists(out, "graph/nodes.parquet"):
        t = _table(out, "graph/nodes.parquet", need=("col",),
                   want=("module", "side_code", "arm_code", "arm", "axis_proj", "member_order", "degree", "x", "y",
                         "xs", "ys"), key="col", key_vals=[col])
        for c in t.columns:
            if c != "col":
                rows[c] = [t[c].iloc[0] if len(t) else np.nan]
        if not len(t):
            note.append("graph/nodes.parquet holds no row of this token (module, x, y: no value)")
        else:
            note.append("graph/nodes.parquet")
    df = pd.DataFrame(rows)
    nan_xy = [c for c in ("x", "y", "xs", "ys") if c in df.columns and pd.isna(df[c].iloc[0])]
    if nan_xy:
        note.append(f"{len(nan_xy)} coordinates NaN (x, y: no value)")
    return _one_row("Vector space", df, note="Sources: " + "; ".join(note), level=("col",), out=out)


def _info(out, stage):
    """info.json of a stage folder ({} when absent; an unreadable file raises, R10)."""
    rel = f"{common.STAGE_DIRS[stage]}/info.json"
    return read_json_strict(_abs(out, rel)) if _exists(out, rel) else {}


def _recorded(info, name, *paths):
    """The first value recorded under info[p][name] for p in paths ('' = top level), else None."""
    for p in paths:
        d = info if not p else (info.get(p) or {})
        if isinstance(d, dict) and d.get(name) is not None:
            return d.get(name)
    return None


def _embed_params(out):
    """The embed fit-set parameters as recorded (REVIEW-DATA-DOCS-89): options / parameters (converted) or the top
    level (e1e107c)."""
    info = _info(out, "embed")
    vals = []
    for k in ("min_responsive", "min_active"):
        v = _recorded(info, k, "options", "parameters", "")
        vals.append(f"{k} = {common.fmt_num(v) if v is not None else 'not recorded'}")
    return ", ".join(vals) + " (embed/info.json)"


def _relations_null(out, info):
    """The relations null numbers as recorded (REVIEW-DATA-DOCS-82): the sign-concordance FDR curve
    relations/fdr_curve.csv (t, pairs_agree, pairs_disagree, fdr; the fdr column of a row is this curve at its
    abs_cos), repro_fdr and the rows at or below it, and every recorded random-pair cos value."""
    parts = []
    rel = "relations/fdr_curve.csv"
    if _exists(out, rel):
        cur = pd.read_csv(_abs(out, rel))
        if {"t", "fdr"} <= set(cur.columns) and len(cur):
            t = cur["t"].to_numpy(dtype=np.float64)
            f = cur["fdr"].to_numpy(dtype=np.float64)
            parts.append(f"FDR curve {rel}: {len(cur):,} rows, t {common.fmt_num(t.min(), 6)} to "
                         f"{common.fmt_num(t.max(), 6)}, fdr {common.fmt_num(f[np.argmin(t)], 6)} at the smallest t")
        else:
            parts.append(f"FDR curve {rel}: {len(cur):,} rows")
    else:
        parts.append(f"FDR curve {rel}: not in this output")
    rf = _recorded(info, "repro_fdr", "parameters", "")
    if rf is not None:
        parts.append(f"repro_fdr = {common.fmt_num(rf, 6)}")
    for k in sorted(x for x in info if str(x).startswith("rows_fdr_le_")):
        if isinstance(info[k], (int, float)) and not isinstance(info[k], bool):
            parts.append(f"{k} = {common.fmt_num(info[k])}")
    rnd = []

    def walk(d, path):
        for k, v in sorted(d.items()):
            p = f"{path}.{k}" if path else str(k)
            if isinstance(v, dict):
                walk(v, p)
            elif "random" in str(k).lower() and isinstance(v, (int, float)) and not isinstance(v, bool):
                rnd.append(f"{p} = {common.fmt_num(v, 6)}")
    walk(info, "")
    parts.append("; ".join(rnd) if rnd else "mean and sd of random-pair cos: not recorded in relations/info.json")
    return "Null numbers: " + "; ".join(parts)


def _g8(out, col, n):
    rel = "relations/gene_relations.parquet"
    t = _table(out, rel, need=("col_a", "col_b", "rank"),
               want=("rank_tie_group", "cos", "abs_cos", "z_gene", "z_ba", "rank_ba", "mutual_rank", "specificity",
                     "same_sign_halves", "cos_half1", "cos_half2", "fdr", "half_rule_code", "evidence",
                     "lines_shared", "lines_jaccard", "lineage_p", "of_n", "flag_ids"),
               key="col_a", key_vals=[col])
    t = t.sort_values(["rank", "col_b"], kind="stable").reset_index(drop=True)
    t = t.rename(columns={"col_a": "col"})
    t = _add_labels(t, "gene", "col_b", out, prefix="b_")
    of_n = int(t["of_n"].iloc[0]) if "of_n" in t.columns and len(t) else None
    info = _info(out, "relations")
    top = _recorded(info, "relations_top", "options", "parameters") or info.get("top")
    shown, k, total = cap(np.arange(len(t)), _nd(n, "partners"))
    rows = t.iloc[shown].reset_index(drop=True).drop(columns=["col"])
    if "of_n" in rows.columns:
        rows = rows.drop(columns=["of_n"])
    N = of_n if of_n is not None else total
    note = f"Stored partners per token: relations_top = {top}" if top is not None else ""
    if of_n is None:
        note += ("; " if note else "") + f"N = {total} stored rows (this output has no of_n column)"
    note += ("; " if note else "") + _relations_null(out, info)
    sec = Section(title="Partners, by relations rank (abs_cos descending, col_b)", rows=rows, k=k, n_total=N,
                  path=rel, note=note)
    _pair_flag_column(sec, out, col, "col_b", ("col", "gene_b"))     # the gene-pair level (request vault--6)
    return sec


def _module_of(out, col):
    if not _exists(out, "graph/nodes.parquet"):
        raise InputAbsent("graph/nodes.parquet")
    t = _table(out, "graph/nodes.parquet", need=("col", "module"), want=("arm", "arm_code", "side_code"),
               key="col", key_vals=[col])
    if not len(t):
        return None, None
    arm = None
    for c in ("arm_code", "side_code", "arm"):
        if c in t.columns:
            arm = (c, t[c].iloc[0])
            break
    return int(t["module"].iloc[0]), arm


def _g9(out, col, n):
    m, arm = _module_of(out, col)
    if m is None:
        return _absent("Module", "G9", "graph/nodes.parquet holds no row of this token")
    if m == 0:
        return _absent("Module M0", "G9", f"module 0 (graph: no community of at least {_min_module(out)} tokens)")
    mrel = "graph/modules.parquet"
    mt = _table(out, mrel, need=("module",),
                want=("n_genes", "n_nodes", "n_plus", "n_minus", "mean_cos_within_plus", "mean_cos_within_minus",
                      "mean_cos_between_arms", "arms_opposite", "n_dd_with_value", "flag_ids"))
    mrow = mt[mt["module"] == m]
    secs = [_one_row(f"Module M{m}", mrow, note=f"Row of {mrel}", level=("module",), out=out)]
    nrel = "graph/nodes.parquet"
    nodes = _table(out, nrel, need=("col", "module"),
                   want=("arm", "arm_code", "side_code", "axis_proj", "member_order"))
    mem = nodes[nodes["module"] == m]
    if arm is not None:
        mem = mem[mem[arm[0]].astype(str) == str(arm[1])]
    mem = mem.reset_index(drop=True)
    if "member_order" in mem.columns:
        order = np.lexsort((mem["col"].to_numpy(), mem["member_order"].to_numpy()))
        how = "member_order"
    else:
        ap = np.abs(mem["axis_proj"].to_numpy(dtype=np.float64)) if "axis_proj" in mem.columns else \
            np.zeros(len(mem))
        order, _r, _nn = ordered(ap, mem["col"].to_numpy(), True)
        how = "abs(axis_proj) descending, then col (legacy: no member_order column)"
    shown, k, total = cap(order, _nd(n, "members"))
    rows = mem.iloc[shown][["col"] + [c for c in ("axis_proj", "member_order") if c in mem.columns]]
    rows = _add_labels(rows.reset_index(drop=True), "gene", "col", out)
    arm_txt = f"{arm[0]} = {arm[1]}" if arm is not None else "all"
    secs.append(Section(title=f"Members of M{m} with {arm_txt}, by {how}", rows=rows, k=k, n_total=total,
                        path=nrel))
    return secs


def _min_module(out):
    """The graph's smallest module size as recorded: info.json parameters (converted; MIN_MODULE) or the e1e107c
    top-level 'min_module'; 'not recorded (graph/info.json)' when neither exists."""
    info = _info(out, "graph")
    for k in ("min_module_size", "MIN_MODULE", "min_module"):
        v = _recorded(info, k, "parameters", "")
        if v is not None:
            return common.fmt_num(v)
    return "not recorded (graph/info.json)"


def _module_row(out, m):
    mt = _table(out, "graph/modules.parquet", need=("module",))
    ids = mt["module"].astype(np.int64).tolist()
    return ids.index(m) if m in ids else None


def _pooled_z_sections(out, vec, unscaled, key, keyname, n, what, path, entity=None):
    secs = []
    df = pd.DataFrame({keyname: key, "module_pooled_z": vec})
    if unscaled is not None:
        df["module_pooled_z_unscaled"] = unscaled
    if entity is not None:
        df = _add_labels(df, entity, keyname, out)
    fin = np.isfinite(vec)
    for desc in (True, False):
        s = _ordered_section(f"{what}, by module_pooled_z {'descending' if desc else 'ascending'}, then {keyname}",
                             df[fin].reset_index(drop=True), "module_pooled_z", keyname, desc, n, path)
        s.n_nan = int(np.sum(~fin))           # N = finite values; the NaN values are counted on the k-of-N line
        secs.append(s)
    return secs


def _g10(out, col, n):
    m, _arm = _module_of(out, col)
    rel = "graph/module_pooled_z.npy"
    if m is None or m == 0:
        return _absent("Module pooled z", "G10", "no module of this token")
    check_inputs(out, rel, ())
    r = _module_row(out, m)
    if r is None:
        return _absent("Module pooled z", "G10", f"graph/modules.parquet has no row of M{m}")
    vec = array_rows(out, rel, rows=r).astype(np.float64)
    un = None
    if _exists(out, "graph/module_pooled_z_unscaled.npy"):
        un = array_rows(out, "graph/module_pooled_z_unscaled.npy", rows=r)
    return _pooled_z_sections(out, vec, un, np.arange(len(vec)), "dd", _nd(n, "drugs"),
                              f"Module pooled z of M{m}", rel, entity="dd")


# ----------------------------------------------------------------------------- cross-references (R1)
def xref_section(out, rel, consumer, key_cols, key, columns, title) -> Section:
    """Rows of a reference/ or xref/ file with key_cols == key, read through xref_registry (R1)."""
    if not _exists(out, rel):
        st = stage_of(rel) or "xref"
        return _absent(title, "", f"{st} not run", xref=True)
    t = xref_registry.read(out, rel, consumer)
    kc = [key_cols] if isinstance(key_cols, str) else list(key_cols)
    kv = [key] if not isinstance(key, (list, tuple)) else list(key)
    m = np.ones(len(t), dtype=bool)
    for c, v in zip(kc, kv):
        m &= (t[c].astype(str) == str(v)).to_numpy()
    cols = [c for c in columns if c in t.columns]
    rows = t.loc[m, cols].reset_index(drop=True)
    return Section(title=title, rows=rows, k=len(rows), n_total=len(rows), path=rel, xref=True)


def _x1(out, col, n):
    for rel in ("reference/genes.parquet", "reference/annotations.parquet"):
        if _exists(out, rel):
            s = xref_section(out, rel, CONSUMER, "col", col,
                             ("hgnc_symbol", "name", "location", "aliases", "alias_symbols", "prev_symbols",
                              "previous_symbols", "matched_by", "function"), "Cross-reference: identity")
            return s
    return _absent("Cross-reference: identity", "X1", "reference not run", xref=True)


def _xref_absent(sid, title, stage):
    def fn(out, key, n):
        st = "xref not run" if stage == "xref" else "validate not converted"
        return _absent(title, sid, st, xref=True)
    return fn


def _x5(out, drug_rank, n):
    d = _drugs(out)
    name = str(d.loc[d["drug_rank"] == drug_rank, "drug"].iloc[0])
    for rel in ("xref/crossref/drugs.parquet", "reference/drug_annotations.parquet"):
        if _exists(out, rel):
            return xref_section(out, rel, CONSUMER, "drug", name,
                                ("targets", "moa-broad", "moa-fine", "human-approved", "clinical-trials",
                                 "tahoe_targets", "tahoe_moa_fine", "tahoe_moa_broad", "pubchem_cid", "chembl_id",
                                 "chembl_parent", "chembl_pref_name", "chembl_name", "chembl_max_phase",
                                 "chembl_n_mechanisms", "chembl_mechanisms", "chembl_actions", "chembl_targets",
                                 "chembl_atc", "moa_texts", "action_types", "atc_codes", "chembl_human_targets"),
                                "Cross-reference: drug annotations")
    return _absent("Cross-reference: drug annotations", "X5", "xref not run", xref=True)


# ----------------------------------------------------------------------------- comparisons (R18)
def comparisons_section(out, entity, key, n) -> list[str]:
    """Lines of comparisons_view.dossier_section; the reason line when the module or its output is absent."""
    import importlib
    try:                     # imported here (R18); through importlib while the comparisons package has not landed
        CV = importlib.import_module(f"{__package__}.comparisons_view")
    except ImportError:
        return ["0 of 0 rows: comparisons not available"]
    if CV.load(out) is None:
        return ["0 of 0 rows: comparisons not run"]
    res = CV.dossier_section(out, entity, key, n)
    return [str(x) for x in (res if isinstance(res, (list, tuple)) else str(res).splitlines())]


def comparisons_lines_count(lines) -> int:
    """The k (and N) of a comparisons section: its lines without the `Flags:` lines under the rows (those are the
    flag layer, R5: a flag changes no count of the section)."""
    return sum(1 for x in lines if not str(x).startswith("Flags: "))


def _c(out, entity, key, n, title="Comparisons"):
    lines = comparisons_section(out, entity, key, _nd(n, "comparisons"))
    if len(lines) == 1 and lines[0].startswith("0 of 0 rows: "):
        sec = _absent(title, "C", lines[0][len("0 of 0 rows: "):])
    else:
        k = comparisons_lines_count(lines)
        sec = Section(title=title, rows=pd.DataFrame({"line": lines}), k=k, n_total=k, path=None, sid="C")
    sec.source = source(out, "C")
    return sec


# ----------------------------------------------------------------------------- section lists
def gene_sections(out, col, n: dict | None = None) -> list[Section]:
    """G1-G10, X1-X4, X11 and C of a gene token (2.2)."""
    n = N_DOSSIER if n is None else n
    secs = []
    secs += _run("G1", _g1, out, col, n, "Token")
    secs += _run("G2", _g2, out, col, n, "Pooled response counts over every drug-dose")
    secs += _run("G3", _g3, out, col, n, "Drug-doses with z > 0, by z descending, then dd")
    secs += _run("G4", _g4, out, col, n, "Drug-doses with z < 0, by z ascending, then dd")
    secs += _run("G5", _g5, out, col, n, "Lines, by n_dd_up + n_dd_down descending, then line")
    secs += _run("G6", _g6, out, col, n, "Single (drug-dose, line) cells, direction up then down, by stored rank")
    secs += _run("G7", _g7, out, col, n, "Vector space")
    secs += _run("G8", _g8, out, col, n, "Partners, by relations rank (abs_cos descending, col_b)")
    secs += _run("G9", _g9, out, col, n, "Module")
    secs += _run("G10", _g10, out, col, n, "Module pooled z")
    secs += _run("X1", _x1, out, col, n, "Cross-reference: identity")
    secs += _run("X2", _xref_absent("X2", "Cross-reference: the partners of G8", "xref"), out, col, n)
    secs += _run("X3", _xref_absent("X3", "Cross-reference: published S / G2M lists and fits", "xref"), out, col, n)
    secs += _run("X4", _xref_absent("X4", "Cross-reference: lists overlapping the module", "validate"), out, col, n)
    secs += _run("X11", _xref_absent("X11", "Cross-reference: arm tokens and lists of the module", "validate"),
                 out, col, n)
    secs.append(_c(out, "gene", col, n))
    return secs


def _drug_of(out, dd):
    f = _dds(out)
    return int(f.loc[f["dd"] == dd, "drug_rank"].iloc[0])


def _dds_of(out, drug_rank):
    f = _dds(out)
    return f.loc[f["drug_rank"] == drug_rank, "dd"].astype(np.int64).tolist()


def _join_ids(a, b):
    """Two flag_ids cells as one ('id1;id2'; '' when both are empty)."""
    parts = [str(x) for x in (a, b) if isinstance(x, str) and x]
    return ";".join(parts)


def _merge_side(rows, t, key, prefix):
    """Columns of t joined to rows on key; a column name already in rows gets the prefix; flag_ids are joined."""
    t = t.copy()
    if "flag_ids" in t.columns and "flag_ids" in rows.columns:
        t = t.rename(columns={"flag_ids": "_fid"})
    t = t.rename(columns={c: prefix + c for c in t.columns if c != key and c in rows.columns})
    rows = rows.merge(t, on=key, how="left")
    if "_fid" in rows.columns:
        rows["flag_ids"] = [_join_ids(x, y) for x, y in zip(rows["flag_ids"].astype(object),
                                                            rows.pop("_fid").astype(object))]
    return rows


def _drug_rows(out, rel, drug_rank, name, want):
    """Rows of a per-drug table: by drug_rank when it has that key, else (legacy) by the drug label."""
    kc = "drug_rank" if "drug_rank" in _columns_of(_abs(out, rel)) else "drug"
    t = _table(out, rel, need=(kc,), want=want)
    t = t[t[kc].astype(str) == (str(drug_rank) if kc == "drug_rank" else name)].drop(columns=[kc])
    t.insert(0, "drug_rank", drug_rank)
    return t


def _d1(out, drug_rank, n):
    d = _drugs(out)
    row = d[d["drug_rank"] == drug_rank]
    row = row[[c for c in ("drug_rank", "drug", "is_vehicle", "reads_total", "data_digest") if c in row.columns]]
    name = str(row["drug"].iloc[0])
    srcs = []
    if _exists(out, "tables/drugs.parquet"):
        row = _merge_side(row, _drug_rows(out, "tables/drugs.parquet", drug_rank, name, with_twins(
            ("n_doses", "n_plates", "doses_share_a_plate", "max_called", "max_sig", "best_dd", "best_dd_n_tied",
             "n_doses_active", "lowest_active_dose_index", "flag_ids"), "tables/drugs.parquet")), "drug_rank",
            "tables_")
        srcs.append("tables/drugs.parquet")
        if "best_dd" in row.columns and "best_dd_n_tied" not in row.columns:
            srcs.append("best_dd (e1e107c tables): the dose with the most significant genes (max_sig), a tie going to "
                        "the higher dose; this output records no tie count")
    erel = "embed/drugs.parquet"
    if _exists(out, erel) and "drug_rank" in _columns_of(_abs(out, erel)):
        row = _merge_side(row, _drug_rows(out, erel, drug_rank, name,
                                          ("best_dd", "best_dd_n_tied", "vector_norm", "n_sig_genes", "flag_ids")),
                          "drug_rank", "embed_")
        srcs.append(erel)
    elif _exists(out, erel):
        # e1e107c layout: one row per drug, the dose its embed stage chose by its flag rule (REVIEW-DATA-DOCS-99,
        # -108: no dose chosen by flags); its values are that dose's embed/drugdoses row, shown in D2 for every dose
        e = _drug_rows(out, erel, drug_rank, name, ("dd",))
        dds = ", ".join(str(int(x)) for x in e["dd"].dropna().tolist()) if "dd" in e.columns else ""
        srcs.append(f"{erel} not shown (e1e107c layout: one dose per drug{', dd ' + dds if dds else ''}; D2 shows "
                    "embed/drugdoses.parquet for every dose)")
    return _one_row("Drug", row, note="Sources: " + "; ".join(srcs or ["keys"]), level=("drug_rank",), out=out)


def _d2(out, drug_rank, n, only=None):
    dd = _dds(out)
    sub = dd[dd["drug_rank"] == drug_rank]
    if only is not None:
        sub = sub[sub["dd"] == only]
    rows = sub[[c for c in ("dd", "dose", "conc", "unit", "dose_index", "is_vehicle") if c in sub.columns]].copy()
    ks = rows["dd"].astype(np.int64).tolist()
    if _exists(out, "tables/drugdoses.parquet"):
        rows = _merge_side(rows, _table(out, "tables/drugdoses.parquet", need=("dd",),
                                        want=("n_wells", "plates", "n_genes_with_value", "n_touching_dd", "n_called",
                                              "n_called_unscaled", "n_genes_up", "n_genes_down", "n_sig_genes",
                                              "replicate_r", "flag_ids"), key="dd", key_vals=ks), "dd", "tables_")
    if _exists(out, "embed/drugdoses.parquet"):
        rows = _merge_side(rows, _table(out, "embed/drugdoses.parquet", need=("dd",),
                                        want=("n_sig_genes", "n_lines_active", "in_fit", "half",
                                              "vector_norm", "vector_norm_unscaled", "vector_norm_with_broad",
                                              "flag_ids"), key="dd", key_vals=ks), "dd", "embed_")
    rows = rows.sort_values("dd", kind="stable").reset_index(drop=True)
    sec = Section(title="Doses, by conc (dd order)", rows=rows, k=len(rows), n_total=len(rows),
                  path="tables/drugdoses.parquet")
    _flag_column(sec, out, ("dd",))
    return sec


def _p_side(out, dd, n, sign):
    rel = _arr_rel("DD_z")
    check_inputs(out, rel, ())
    data, absent = _dd_values(out, rows=dd, sign=sign)
    tok = _genes(out)["col"].to_numpy(dtype=np.int64)      # token columns only (F1: no module column)
    z = data["z"][tok].astype(np.float64)
    sel = np.flatnonzero((z > 0) if sign > 0 else (z < 0))
    cols = tok[sel]
    sub = pd.DataFrame({"col": cols, "dd": np.full(len(cols), dd, dtype=np.int64)})
    for k, v in data.items():
        sub[k] = v[cols]
    title = ("Genes with z > 0 at the drug-dose, by z descending, then col" if sign > 0
             else "Genes with z < 0 at the drug-dose, by z ascending, then col")
    note = (f"Values: row {dd} of the atlas/effects arrays; N = gene tokens with z {'>' if sign > 0 else '<'} 0" +
            (f"; not in this output: {', '.join(absent)}" if absent else "") + _module_note(out, "the arrays"))
    sec = _ordered_section(title, sub, "z", "col", sign > 0, _nd(n, "top_genes"), rel, note=note,
                           level=("dd", "col"), out=out)
    sec.rows = _add_labels(sec.rows.drop(columns=["dd"]), "gene", "col", out)
    return sec


def _p3(out, dd, n):
    rel = "graph/module_pooled_z.npy"
    check_inputs(out, rel, ())
    vec = array_rows(out, rel, cols=dd).astype(np.float64)
    mt = _table(out, "graph/modules.parquet", need=("module",))
    mods = mt["module"].astype(np.int64).to_numpy()[: len(vec)]
    un = None
    if _exists(out, "graph/module_pooled_z_unscaled.npy"):
        un = array_rows(out, "graph/module_pooled_z_unscaled.npy", cols=dd)
    return _pooled_z_sections(out, vec, un, mods, "module", _nd(n, "modules"), "Modules", rel)


_DLR_COLS = ("measured", "n_genes_with_value", "n_up", "n_down", "n_genes", "rms_z", "rms_z_unclipped", "rel_log2",
             "sel_z", "log2_rel_abundance", "abundance_z", "response_strength", "response_r", "in_growth_analysis",
             "flag_ids")


def _p4(out, dd, n):
    rel = "tables/drug_line_response.parquet"
    want = with_twins(_DLR_COLS, rel)
    t = _table(out, rel, need=("dd", "line", "sel_z"), want=want, key="dd", key_vals=[dd])
    t = _add_labels(t[["dd", "line"] + [c for c in want if c in t.columns]], "line", "line", out)
    sec = _ordered_section("Lines, by sel_z descending, then line", t, "sel_z", "line", True, _nd(n, "sensitivity"),
                           rel, n_total=len(t), level=("dd", "line"), out=out)
    sec.rows = sec.rows.drop(columns=["dd"])
    return sec


def _p5(out, dd, n):
    rel = "tables/drug_line_response.parquet"
    want = with_twins(_DLR_COLS, rel)
    t = _table(out, rel, need=("dd", "line", "abundance_z"), want=want, key="dd", key_vals=[dd])
    t = _add_labels(t[["dd", "line"] + [c for c in want if c in t.columns]], "line", "line", out)
    sec = _ordered_section("Lines, by abundance_z ascending, then line", t, "abundance_z", "line", False,
                           _nd(n, "deplete"), rel, n_total=len(t), level=("dd", "line"), out=out)
    sec.rows = sec.rows.drop(columns=["dd"])
    return sec


def _p6(out, dd, n):
    rel = "embed/drug_similarity.parquet"
    t = _table(out, rel, need=("dd", "rank", "other_dd"),
               want=("rank_tie_group", "cos_pooled", "cos_pooled_unscaled", "cos_pooled_all",
                     "cos_pooled_all_unscaled", "cos_contexts", "cos_contexts_unscaled", "n_shared_sig",
                     "n_shared_sig_unscaled", "of_n", "flag_ids"), key="dd", key_vals=[dd])
    t = t.sort_values(["rank", "other_dd"], kind="stable").reset_index(drop=True).drop(columns=["dd"])
    t = _add_labels(t, "dd", "other_dd", out, prefix="other_")
    of_n = int(t["of_n"].iloc[0]) if "of_n" in t.columns and len(t) else None
    shown, k, total = cap(np.arange(len(t)), _nd(n, "near_dd"))
    rows = t.iloc[shown].reset_index(drop=True).drop(columns=["of_n"], errors="ignore")
    note = "" if of_n is not None else f"N = {total} stored rows (this output has no of_n column)"
    sec = Section(title="Drug-doses by cos_pooled, by rank", rows=rows, k=k,
                  n_total=of_n if of_n is not None else total, path=rel, note=note)
    _pair_flag_column(sec, out, dd, "other_dd", ("dd", "dd_b"))     # the drug-dose pair level (request vault--6)
    return sec


def _p7(out, dd, n):
    rel = "tables/wells.parquet"
    cols = _columns_of(_abs(out, rel)) if _exists(out, rel) else []
    kc = "dd" if "dd" in cols else "drugdose_row"
    t = _table(out, rel, need=("w", kc), want=("plate", "slot", "slot_row", "slot_col", "well", "n_cells",
                                               "used_in_drugdose", "flag_ids"))
    t = t[t[kc].astype(np.int64) == dd].drop(columns=[kc]).sort_values("w", kind="stable").reset_index(drop=True)
    sec = Section(title="Plates and wells, by w", rows=t, k=len(t), n_total=len(t), path=rel)
    _flag_column(sec, out, ("w",))
    return sec


def _dose_sections(out, dd, n):
    secs = []
    pre = f"dd {dd}: "
    for sid, fn, title in (("P1", lambda o, k, m: _p_side(o, k, m, +1), "Genes with z > 0"),
                           ("P2", lambda o, k, m: _p_side(o, k, m, -1), "Genes with z < 0"),
                           ("P3", _p3, "Modules, by module pooled z"),
                           ("P4", _p4, "Lines, by sel_z descending, then line"),
                           ("P5", _p5, "Lines, by abundance_z ascending, then line"),
                           ("P6", _p6, "Drug-doses by cos_pooled, by rank"),
                           ("P7", _p7, "Plates and wells")):
        for s in _run(sid, fn, out, dd, n, title):
            s.title = pre + s.title
            secs.append(s)
    return secs


def _xref_drug(out, drug_rank, n, dd=None):
    secs = []
    secs += _run("X5", _x5, out, drug_rank, n, "Cross-reference: drug annotations")
    secs += _run("X6", _xref_absent("X6", "Cross-reference: target genes", "xref"), out, drug_rank, n)
    if _suite_lists(out, "xref"):
        secs += _run("X7", _xref_absent("X7", "suite_list:drug_classes", "xref"), out, drug_rank, n)
    if dd is not None:
        secs += _run("X10", _xref_absent("X10", "Cross-reference: organ tests of the drug-dose", "validate"),
                     out, dd, n)
    return secs


def _suite_lists(out, stage):
    rel = f"{common.STAGE_DIRS[stage]}/info.json"
    if not _exists(out, rel):
        return False
    return bool(read_json_strict(_abs(out, rel)).get("with_suite_lists"))


def drug_sections(out, drug_rank, n: dict | None = None) -> list[Section]:
    """D1, D2, then P1-P7 of every dose in dd order, X5-X7, and C of every dose (best_dd first) (2.3)."""
    n = N_DOSSIER if n is None else n
    secs = _run("D1", _d1, out, drug_rank, n, "Drug") + _run("D2", _d2, out, drug_rank, n, "Doses")
    doses = _dds_of(out, drug_rank)
    for dd in doses:
        secs += _dose_sections(out, dd, n)
    secs += _xref_drug(out, drug_rank, n)
    best = None
    d1 = secs[0].rows if secs and not secs[0].absent else pd.DataFrame()
    if "best_dd" in d1.columns and len(d1) and pd.notna(d1["best_dd"].iloc[0]):
        best = int(d1["best_dd"].iloc[0])
    for dd in ([best] if best in doses else []) + [x for x in doses if x != best]:
        secs.append(_c(out, "dd", dd, n, title=f"dd {dd}: Comparisons"))
    return secs


def dd_sections(out, dd, n: dict | None = None) -> list[Section]:
    """D1 of its drug, the D2 row of the dose, P1-P7, C, X5-X7, X10 (2.3)."""
    n = N_DOSSIER if n is None else n
    dr = _drug_of(out, dd)
    secs = _run("D1", _d1, out, dr, n, "Drug")
    secs += _run("D2", lambda o, k, m: _d2(o, k, m, only=dd), out, dr, n, "Doses")
    secs += _dose_sections(out, dd, n)
    secs += _xref_drug(out, dr, n, dd=dd)
    secs.append(_c(out, "dd", dd, n))
    return secs


# ----------------------------------------------------------------------------- line sections (2.4)
def _l1(out, line, n):
    f = _lines(out)
    row = f[f["line"] == line].copy()
    row = row[[c for c in ("line", "cell_line_id", "cell_name", "depmap_id", "cellosaurus_id", "no_line_id",
                           "n_cells", "reads_total", "data_digest") if c in row.columns]]
    if _exists(out, "tables/lines.parquet"):
        t = _table(out, "tables/lines.parquet", want=("line", "n_cells_total", "n_dd_with_abundance",
                                                      "median_response", "median_response_uncorrected",
                                                      "n_dd_abundance_flag", "n_dd_sel_flag", "flag_ids"))
        if "line" in t.columns:
            t = t[t["line"] == line]
            for c in t.columns:
                if c not in row.columns:
                    row[c] = t[c].iloc[0] if len(t) else np.nan
    cid = str(row["cellosaurus_id"].iloc[0]) if "cellosaurus_id" in row.columns and len(row) else ""
    note = f"Cellosaurus: {CELLOSAURUS_URL.format(cid)}" if cid and cid != "nan" else ""
    return _one_row("Line", row, note=note, level=("line",), out=out)


SPEC_BLOCK = 4096      # tokens per block of the median over the other lines (2.5: no G x L float64 copy)


def _baseline(out):
    """G x L baseline_cpm (float32; row = token position of _genes, column = line) from tables/line_effects (col,
    line, baseline_cpm), read one row group at a time with pyarrow into numpy (2.5: the 31 MB of rows and the 12.5 MB
    float32 pivot at REAL_DIMS; no pandas frame, no int64 copy of the rows)."""
    c = _ctx(out)

    def load():
        rel = "tables/line_effects.parquet"
        check_inputs(out, rel, ("col", "line", "baseline_cpm"))
        pos = _token_pos(out)
        G, L = len(_genes(out)), len(_lines(out))
        b = np.full((G, L), np.nan, dtype=np.float32)
        pf = pq.ParquetFile(_abs(out, rel))
        try:
            for rg in range(pf.metadata.num_row_groups):
                t = pf.read_row_group(rg, columns=["col", "line", "baseline_cpm"])
                ci = t.column("col").to_numpy()
                li = t.column("line").to_numpy()
                v = t.column("baseline_cpm").to_numpy().astype(np.float32, copy=False)
                del t
                ok = (ci >= 0) & (ci < len(pos)) & (li >= 0) & (li < L)
                r = np.full(len(ci), -1, dtype=np.int64)
                r[ok] = pos[ci[ok]]
                ok &= r >= 0
                b[r[ok], li[ok]] = v[ok]
                del ci, li, v, r, ok
        finally:
            close = getattr(pf, "close", None)      # pyarrow >= 13; older versions close on release
            if close is not None:
                close()
            del pf
        return b
    return c.get("baseline", load)


_NAN_COUNTS = {}


def _median_other(b, line):
    """med[g] = nanmedian over the lines other than `line` of log2(b[g, :] + 1), computed in blocks of SPEC_BLOCK
    tokens (float64 inside a block, so the values equal one float64 pass); NaN where no other line has a value."""
    G, L = b.shape
    other = np.array([j for j in range(L) if j != line], dtype=np.int64)
    med = np.full(G, np.nan, dtype=np.float64)
    if not len(other):
        return med
    for s in range(0, G, SPEC_BLOCK):
        blk = b[s:s + SPEC_BLOCK][:, other].astype(np.float64)
        np.add(blk, 1.0, out=blk)
        with np.errstate(invalid="ignore", divide="ignore"):
            np.log2(blk, out=blk)
        some = np.isfinite(blk).any(axis=1)
        if some.any():
            with np.errstate(invalid="ignore", divide="ignore"):
                med[s:s + SPEC_BLOCK][some] = np.nanmedian(blk[some], axis=1)
        del blk
    return med


def _spec_frame(out, line):
    """Every gene token: col, baseline_cpm at the line, median_other_log2, spec, n_lines_expressing (no labels: the
    caller adds them to the shown rows)."""
    b = _baseline(out)
    here = b[:, line].astype(np.float64)
    med = _median_other(b, line)
    with np.errstate(invalid="ignore", divide="ignore"):
        spec = np.log2(here + 1.0) - med
    _NAN_COUNTS["L2 spec"] = int(np.sum(np.isnan(spec)))
    g = _genes(out)
    df = pd.DataFrame({"col": g["col"].to_numpy(dtype=np.int64), "baseline_cpm": here,
                       "median_other_log2": med, "spec": spec})
    if "n_lines_expressing" in g.columns:
        df["n_lines_expressing"] = g["n_lines_expressing"].to_numpy()
    return df


def _specific_min_cpm():
    try:
        return schema.param("specific_min_cpm")
    except Exception:  # noqa: BLE001 - declared by the lookups package (round 7)
        return None


L3_MEDIAN_OTHER_MIN = math.log2(21)   # e1e107c baseline-low conditions (dossier.py:1878), printed as counts only
L3_EXPRESSING_SHARE = 0.5
L3_SPEC_MAX = -1.0


def _l3_counts(df, n_lines):
    """The e1e107c conditions of the baseline-low list as counts over the gene tokens (REVIEW-DATA-DOCS-123): no row
    is left out of L3 by them."""
    med = df["median_other_log2"].to_numpy(dtype=np.float64)
    spec = df["spec"].to_numpy(dtype=np.float64)
    with np.errstate(invalid="ignore"):
        a = med >= L3_MEDIAN_OTHER_MIN
        c = spec < L3_SPEC_MAX
    parts = [f"median_other_log2 >= log2(21): {int(a.sum()):,}"]
    if "n_lines_expressing" in df.columns:
        b = df["n_lines_expressing"].to_numpy(dtype=np.float64) >= L3_EXPRESSING_SHARE * n_lines
        parts += [f"n_lines_expressing >= 0.5 x {n_lines} lines: {int(b.sum()):,}", f"both: {int((a & b).sum()):,}",
                  f"both and spec < -1: {int((a & b & c).sum()):,}"]
    else:
        parts += ["n_lines_expressing: not in this output", f"spec < -1 and the first: {int((a & c).sum()):,}"]
    return "Counts (e1e107c conditions of this list, as counts; every token is ranked): " + "; ".join(parts)


def _l23(out, line, n, desc):
    df = _spec_frame(out, line)
    finite = np.isfinite(df["spec"].to_numpy())
    fin = int(finite.sum())
    if desc:
        smc = _specific_min_cpm()
        if smc is not None:
            cnt = int(np.sum(df["baseline_cpm"].to_numpy() >= float(smc)))
            note = (f"Tokens with baseline_cpm >= {common.fmt_num(smc)} (specific_min_cpm): {cnt:,}; with finite "
                    f"spec: {fin:,}")
        else:
            note = f"Tokens with finite spec: {fin:,}; specific_min_cpm is not declared in this version (lookups)"
    else:
        note = f"Tokens with finite spec: {fin:,}. " + _l3_counts(df, len(_lines(out)))
    title = ("Tokens by spec = log2(baseline_cpm + 1) - median over the other lines of log2(baseline_cpm + 1), "
             + ("descending" if desc else "ascending") + ", then col")
    sub = df[finite].reset_index(drop=True)
    del df
    sec = _ordered_section(title, sub, "spec", "col", desc,
                           _nd(n, "baseline_hi" if desc else "baseline_lo"), "tables/line_effects.parquet", note=note)
    sec.rows = _add_labels(sec.rows, "gene", "col", out)
    sec.n_nan = int((~finite).sum())          # N = tokens with a finite spec; the NaN ones are counted
    return sec


def _l2(out, line, n):
    return _l23(out, line, n, True)


def _l3(out, line, n):
    return _l23(out, line, n, False)


def _l45(out, line, n, by, desc, lst, title):
    rel = "tables/drug_line_response.parquet"
    want = with_twins(("abundance_z", "log2_rel_abundance", "sel_z", "n_genes", "response_strength", "flag_ids"), rel)
    t = _table(out, rel, need=("dd", "line", by), want=want, key="line", key_vals=[line])
    t = t.drop(columns=["line"])
    cols = ["dd"] + [c for c in want if c in t.columns]
    t = _add_labels(t[cols].copy(), "dd", "dd", out)
    t.insert(1, "line", line)
    sec = _ordered_section(title, t, by, "dd", desc, _nd(n, lst), rel, level=("dd", "line"), out=out)
    sec.rows = sec.rows.drop(columns=["line"])
    return sec


def _l4(out, line, n):
    return _l45(out, line, n, "abundance_z", False, "deplete", "Drug-doses by abundance_z ascending, then dd")


def _l5(out, line, n):
    return _l45(out, line, n, "sel_z", True, "sensitivity", "Drug-doses by sel_z descending, then dd")


def _l6(out, line, n):
    rel = "tables/drug_line_top.parquet"
    vals = with_twins(("lfc", "z", "pooled_z"), rel)
    t = _table(out, rel, need=("col", "line", "dd", "direction", "rank", "z"), want=vals, key="line", key_vals=[line])
    t = t.drop(columns=["line"])
    t = t[["col", "dd", "direction", "rank"] + [c for c in vals if c in t.columns]]
    t = _add_labels(t.reset_index(drop=True), "dd", "dd", out)
    t = _add_labels(t, "gene", "col", out)
    sec = _ordered_section("Single cells of the line, by abs(z) descending, then col, dd", t, None, ["col", "dd"],
                           True, _nd(n, "single"), rel, value=np.abs(t["z"].to_numpy(dtype=np.float64)))
    return sec


def _l7(out, line, n):
    rel = "embed/line_response_vectors.npy"
    check_inputs(out, rel, ())
    v = array_rows(out, rel, rows=line).astype(np.float64)
    df = pd.DataFrame({"j": np.arange(len(v)), "value": v})
    if _exists(out, "embed/component_line_rank.npy"):
        df["component_line_rank"] = array_rows(out, "embed/component_line_rank.npy", rows=line)
    secs = []
    for desc in (True, False):
        secs.append(_ordered_section(f"Components, by line_response_vectors[line, j] "
                                     f"{'descending' if desc else 'ascending'}, then j", df, "value", "j", desc,
                                     _nd(n, "components"), rel))
    shown = list(dict.fromkeys(int(j) for s in secs for j in s.rows["j"].tolist()))
    if shown and not _exists(out, "embed/gene_vectors.npy"):
        secs.append(_absent("Tokens of the components shown", "L7", "embed/gene_vectors.npy is not in this output"))
        return secs
    for j in shown:
        secs += _component_tokens(out, j, n)
    return secs


def _component_tokens(out, j, n):
    """Tokens of component j by gene_vectors[:, j] descending and ascending, then col (REVIEW-DATA-DOCS-130): the
    converted embed/component_gene_rank.npy is that order over every token and is shown as stored; a legacy output
    ranks the tokens of embed/included_cols.npy (the e1e107c space; the other rows of gene_vectors are NaN)."""
    vrel = "embed/gene_vectors.npy"
    rrel = "embed/component_gene_rank.npy"
    check_inputs(out, vrel, ())
    vals = array_rows(out, vrel, cols=j).astype(np.float64).reshape(-1)
    tok = _genes(out)["col"].to_numpy(dtype=np.int64)
    tok = tok[tok < len(vals)]
    conv = _exists(out, rrel)
    if conv:
        cols, path = tok, rrel
        note = f"Values: column {j} of {vrel}; component_gene_rank: column {j} of {rrel} (1 = largest), as stored"
    elif _exists(out, "embed/included_cols.npy"):
        inc = array_rows(out, "embed/included_cols.npy").astype(np.int64).reshape(-1)
        cols, path = np.intersect1d(inc, tok), vrel
        note = (f"Values: column {j} of {vrel}; N = the {len(cols):,} tokens of embed/included_cols.npy (the space of "
                f"this legacy output; the other {len(tok) - len(cols):,} rows of {vrel} hold no value)")
    else:
        cols, path = tok, vrel
        note = f"Values: column {j} of {vrel}"
    df = pd.DataFrame({"col": cols, "value": vals[cols]})
    if conv:
        df["component_gene_rank"] = array_rows(out, rrel, cols=j).reshape(-1)[cols]
    secs = []
    for desc in (True, False):
        s = _ordered_section(f"Tokens of component {j}, by gene_vectors[:, {j}] "
                             f"{'descending' if desc else 'ascending'}, then col", df, "value", "col", desc,
                             _nd(n, "components"), path, note=note)
        s.rows = _add_labels(s.rows, "gene", "col", out)
        secs.append(s)
    return secs


def line_sections(out, line, n: dict | None = None) -> list[Section]:
    """L1-L7, X8, X9, X10L and C of a line (2.4; X10L: the line's own id of the organ section, request
    validate-genotype--6)."""
    n = N_DOSSIER if n is None else n
    secs = []
    for sid, fn, title in (("L1", _l1, "Line"), ("L2", _l2, "Tokens by spec, descending"),
                           ("L3", _l3, "Tokens by spec, ascending"),
                           ("L4", _l4, "Drug-doses by abundance_z ascending, then dd"),
                           ("L5", _l5, "Drug-doses by sel_z descending, then dd"),
                           ("L6", _l6, "Single cells of the line"), ("L7", _l7, "Components")):
        secs += _run(sid, fn, out, line, n, title)
    secs += _run("X8", _xref_absent("X8", "Cross-reference: genotype records", "validate"), out, line, n)
    secs += _run("X9", _xref_absent("X9", "Cross-reference: genotype definitions and units of the line",
                                    "validate"), out, line, n)
    secs += _run("X10L", _xref_absent("X10L", "Cross-reference: organ groups of the line", "validate"), out, line,
                 n)
    secs.append(_c(out, "line", line, n))
    return secs


_SECTIONS = {"gene": gene_sections, "drug": drug_sections, "dd": dd_sections, "line": line_sections}


# ----------------------------------------------------------------------------- build, summary, main (2.1)
def _head(out, kind, key):
    f = _frame(out, kind)
    kc = KEY_NAME[kind]
    row = f[f[kc] == key]
    label = str(labels_for(out, kind, [key]).iloc[0])
    rt = row["reads_total"].iloc[0] if "reads_total" in row.columns and len(row) else None
    return label, rt


def _sections(out, kind, key, n):
    _NAN_COUNTS.clear()
    return _SECTIONS[kind](out, key, n)


@functools.lru_cache(maxsize=4)
def _build_cached(real_out, stamps, kind, key, n_items):  # noqa: ARG001 - stamps: the cache key (REVIEW-DATA-DOCS-136)
    out = real_out
    n = None if n_items is None else dict(n_items)
    nn = N_DOSSIER if n is None else n
    secs = _sections(out, kind, key, nn)
    nan_counts = dict(_NAN_COUNTS)
    label, _rt = _head(out, kind, key)
    eid = ENTITY_ID[kind].format(key)
    vr = _vehicle_record(out)
    head = [f"# {kind} {label} ({KEY_NAME[kind]} {key})", eid]
    if vr.get("rule"):
        head.append(f"Vehicle: {vr.get('rule')} {vr.get('value')}")
    head.append("")
    body = to_markdown(secs, out=out)
    text = "\n".join(head) + "\n" + body
    if nan_counts:
        text += "NaN results: " + ", ".join(f"{k} {v}" for k, v in sorted(nan_counts.items())) + "\n"
    data = {"kind": kind, "key": int(key), "entity_id": eid, "label": label, "sections": []}
    for s in secs:
        rows = s.rows.drop(columns=["#"], errors="ignore") if not s.absent else pd.DataFrame()
        data["sections"].append({"id": s.sid, "title": s.title, "k": s.k, "n_total": s.n_total, "path": s.path,
                                 "n_nan": s.n_nan, "source": s.source,
                                 "rows": [{str(c): json_value(v) for c, v in zip(rows.columns, r)}
                                          for r in rows.astype(object).itertuples(index=False)]})
    return Dossier(kind=kind, key=int(key), entity_id=eid, text=text, data=data), secs


def _n_key(n):
    return None if n is None else tuple(sorted(n.items()))


def build(out, kind, name, n: dict | None = None) -> Dossier:
    """The dossier of the one entity a name gives (ValueError when it gives none or several)."""
    ks = resolve(out, kind, name)
    if len(ks) != 1:
        raise ValueError(f"{len(ks)} {kind} matches for {name!r}")
    real, st = _state_key(out)
    return _build_cached(real, st, kind, int(ks[0]), _n_key(n))[0]


def summary(out, kind, name) -> str:
    """The dossier text with the short list sizes (N_SUMMARY)."""
    return build(out, kind, name, dict(N_SUMMARY)).text


def _emit(text):
    """Print through sys.stdout; characters the console encoding cannot encode become '?' and are counted."""
    try:
        sys.stdout.write(text)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        bad = sum(1 for ch in text if not ch.encode(enc, errors="ignore"))
        sys.stdout.write(text.encode(enc, errors="replace").decode(enc, errors="replace"))
        sys.stdout.write(f"{bad} characters replaced (console encoding {enc})\n")
    sys.stdout.flush()


def _candidates(out, kind, ks):
    f = _frame(out, kind).set_index(KEY_NAME[kind])
    lab = labels_for(out, kind, ks)
    lines = []
    for i, k in enumerate(ks):
        rt = f["reads_total"].get(k) if "reads_total" in f.columns else None
        rts = common.fmt_num(rt) if rt is not None else ""
        lines.append(f"{KEY_NAME[kind] if kind != 'drug' else 'drug'}:{k}  {lab.iloc[i]}  reads_total {rts}".rstrip())
    return lines


def main(opts) -> int:
    """`tahoe dossier KIND NAME [--top N|all] [--json]`: 0 with the text; exit 2 listing the candidates when the name
    gives several entities; exit 1 when it gives none."""
    names = [str(x) for x in (getattr(opts, "names", None) or [])]
    if len(names) < 2 or names[0] not in KINDS:
        _emit(f"usage: python -m tahoemap dossier KIND NAME [--top N|all] [--json] [--out OUT]; KIND one of "
              f"{', '.join(KINDS)}\n")
        raise SystemExit(2)
    kind, rest = names[0], names[1:]
    out = getattr(opts, "out", None) or "."
    top = getattr(opts, "top", None)
    n = None if top is None else {k: (None if int(top) == 0 else int(top)) for k in N_DOSSIER}
    try:
        ks = resolve(out, kind, rest)
    except InputAbsent as e:
        _emit(f"dossier: {e.args[0] if e.args else 'an input'} is not in {out}: the effects stage has not run\n")
        raise SystemExit(1) from None
    nm = " ".join(rest)
    if not ks:
        form = _key_form(nm)
        why = ""
        if kind == "gene" and form is not None and form[0] == "col" and form[1] in _module_cols(out):
            why = (f" (col {form[1]} is a column of kind module in atlas/effects/genes.csv, an e1e107c suite-list "
                   "score, not a gene token)")
        _emit(f"no {kind} matches '{nm}'{why}\n")
        raise SystemExit(1)
    if len(ks) > 1:
        _emit(f"{len(ks)} matches for {kind} '{nm}'; give the key:\n" + "\n".join(_candidates(out, kind, ks)) + "\n")
        raise SystemExit(2)
    real, st = _state_key(out)
    try:
        dos, secs = _build_cached(real, st, kind, int(ks[0]), _n_key(n))
    except InputError as e:
        _emit(f"dossier: {e}\n")
        raise SystemExit(1) from None
    if getattr(opts, "json", False):
        head = {"kind": kind, "key": dos.key, "entity_id": dos.entity_id, "label": dos.data.get("label")}
        _emit(json.dumps(to_json(secs, head=head), sort_keys=True) + "\n")
    else:
        _emit(dos.text)
    return 0
