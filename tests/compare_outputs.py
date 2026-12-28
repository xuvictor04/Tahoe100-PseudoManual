"""compare_outputs - unit-by-unit comparison of two runs, generic over the schema's FileSpecs (contract 5.6;
80-harness-docs section 2).

    python3 tests/compare_outputs.py BASE VAR --mode invariance|inert|same [--variant P] [--relabel MAP.json]
            [--stages a,b] [--json report.json]

Prints Report.text() (counts by status first, then every unit that is not SAME and not EXCLUDED_*); exit 0 when
Report.ok(): no DIFF, MISSING_BASE, MISSING_VARIANT, EXTRA or NOT_COMPARED unit and at least one compared unit.

Tolerances (contract 1.1): integers, strings, keys, labels after mapping, design and flag ids exact; float64 and
float32 |a-b| <= 1e-6 * max(|a|, |b|) or |a-b| <= 1e-6 * s, s = the nearest-rank 99th percentile of the finite |x|
of the base unit (1.0 when there is none); float16 the same with 2**-10; NaN equals NaN, inf equals inf of the same
sign; numbers in text equal within one unit of the last printed digit.

The FileSpecs come from tahoemap.schema (contract package). Toy outputs (the negative controls of
tests/test_harness.py) pass `specs=` (and `inner_specs=`, `entities=`, `tie_rep=`) instead; the dataclasses
Col, FileSpec, PairRule and Entity below mirror the contract's fields for that use. Before the contract package has
landed, compare() of real runs reports every stage as legacy and compares nothing.

How tables, arrays and containers are read (row alignment, blocks, tie groups, the decoded layout of a container) and
the memory bounds are in docs/testing.md section 6. flag_units_set(out) lists the flag units of one run that hold a
set value (test_inert's blank rule).
"""

import argparse
import dataclasses
import fnmatch
import importlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))

STATUSES = ("SAME", "DIFF", "RULE", "XREF_LABEL", "OPTION", "CERTIFIED", "EXCLUDED_FLAG", "EXCLUDED_RUN_FACT",
            "EXCLUDED_LABEL", "NOT_COMPARED", "MISSING_BASE", "MISSING_VARIANT", "EXTRA")
FAILING = ("DIFF", "MISSING_BASE", "MISSING_VARIANT", "EXTRA", "NOT_COMPARED")
COMPARED = ("SAME", "DIFF", "RULE", "XREF_LABEL", "OPTION")
TEXT_LINE_STATUSES = ("SAME", "DIFF", "RULE", "XREF_LABEL", "EXCLUDED_FLAG", "EXCLUDED_RUN_FACT", "EXCLUDED_LABEL",
                      "NOT_COMPARED",
                      "MISSING_BASE", "MISSING_VARIANT", "EXTRA")
FLAG_ROLES = ("flag", "flag_text", "flag_tally", "flag_record")
MODES = ("invariance", "inert", "same")
VARIANTS = ("R", "N", "K", "P", "D", "S", "X", "K:options", "chunks:min", "chunks:7", "min_cells", "")
RTOL = ATOL_FRAC = 1e-6
RTOL16 = ATOL16 = 2.0 ** -10
BLOCK_BYTES = 64 << 20
CHUNK = BLOCK_BYTES // 64                           # elements per comparison block: its ~8 float64 temporaries
                                                    # take about 64 MiB (80 2.6; review H3)
FIRST = 20                                          # differing items listed per unit
STAGE_DIRS = {"build": "atlas", "effects": "atlas/effects", "tensor": "tensor", "tables": "tables", "embed": "embed",
              "relations": "relations", "graph": "graph", "comparisons": "comparisons", "reference": "reference",
              "xref": "xref", "validate": "validation", "vault": "vault", "map": "map", "explorer": "explorer"}
PLACEHOLDER_FIELD = {"gene": "symbol", "drug": "drug", "dd": "drug", "line": "cell_line_id", "plate": "plate_label",
                     "well": "sample"}
# every label field of an entity a file-name placeholder may hold (request vault--1 (a)), PLACEHOLDER_FIELD first
LABEL_FIELDS = {"gene": ("symbol", "ensembl_id"), "line": ("cell_line_id", "cell_name", "depmap_id", "cellosaurus_id"),
                "drug": ("drug",), "dd": ("drug",), "plate": ("plate_label",), "well": ("sample",)}
KEY_SUFFIX = re.compile(r"^(?P<lab>.+?)(?P<suf> \((?:col|drug|line|dd|plate|module) \d+\))$")
TOKEN_ID_HEADS = ("token_id", "Xref token_id")
TIE_GROUP_HEADS = ("gene_key_tie_group", "Xref gene_key_tie_group")
TIE_COL_HEADS = ("col", "Xref col")
TIE_NOTE = re.compile(r"^\[\[(T\d+)(?:[#|][^\]]*)?\]\]$")
NUMBER = re.compile(r"[-+]?(?:\d+(?:[.,]\d+)*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")
README_FLAG_MARK = r"(?ms)^## Flag thresholds in effect$.*?(?=^## |\Z)"


# ------------------------------------------------------------------------------------------- toy dataclasses
@dataclasses.dataclass(frozen=True)
class Col:
    name: str
    dtype: str
    role: str
    definition: str = ""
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


@dataclasses.dataclass(frozen=True)
class PairRule:
    a: str
    b: str
    sided: tuple = ()


@dataclasses.dataclass(frozen=True)
class FileSpec:
    path: str
    stage: str
    package: str = "harness"
    kind: str = "parquet"
    definition: str = ""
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


@dataclasses.dataclass(frozen=True)
class Entity:
    name: str
    key_file: str = ""
    key_column: str = ""
    tie_column: object = None
    labels: tuple = ()
    package: str = "harness"


def _g(obj, name, default=None):
    return getattr(obj, name, default)


# ------------------------------------------------------------------------------------------------ the report
@dataclasses.dataclass
class Unit:
    file: str
    unit: str
    role: str
    status: str
    detail: str = ""
    max_rel_diff: float = 0.0
    n_bit_identical: int = 0
    rule: str = ""


@dataclasses.dataclass
class Report:
    units: list = dataclasses.field(default_factory=list)
    flag_units_changed: int = 0
    legacy_stages: list = dataclasses.field(default_factory=list)
    seconds: float = 0.0
    peak_mb: float = 0.0
    schema_only: list = dataclasses.field(default_factory=list)   # variant X: stages left to schema_complete

    def counts(self):
        n = {s: 0 for s in STATUSES}
        for u in self.units:
            n[u.status] = n.get(u.status, 0) + 1
        return n

    def compared(self):
        return sum(1 for u in self.units if u.status in COMPARED)

    def ok(self):
        n = self.counts()
        return all(n[s] == 0 for s in FAILING) and self.compared() > 0

    def head(self):
        n = self.counts()
        parts = []
        for s in STATUSES:
            if s == "EXCLUDED_FLAG":
                parts.append(f"{s} {n[s]} (changed {self.flag_units_changed})")
            elif s in TEXT_LINE_STATUSES or n[s]:
                parts.append(f"{s} {n[s]}")
        return " | ".join(parts)

    def text(self):
        lines = [self.head()]
        if self.legacy_stages:
            lines.append("legacy stages not compared: " + ", ".join(self.legacy_stages))
        if self.schema_only:
            lines.append("variant X: stages left to schema_complete (not compared by design): " +
                         ", ".join(self.schema_only))
        if self.compared() == 0:
            lines.append("no unit was compared (fails)")
        for u in self.units:
            if u.status in ("SAME", "EXCLUDED_FLAG", "EXCLUDED_RUN_FACT"):
                continue                                # EXCLUDED_LABEL units are counted and listed (5.6.3)
            rule = f" [rule {u.rule}]" if u.rule else ""
            lines.append(f"{u.status} {u.file}:{u.unit} {u.role}{rule} -- {u.detail} "
                         f"(max_rel_diff={u.max_rel_diff:.3g}, bit_identical={u.n_bit_identical})")
        if self.seconds:
            lines.append(f"compared in {self.seconds:.1f} s, peak {self.peak_mb:.0f} MB")
        return "\n".join(lines)

    def to_json(self, path):
        rec = {"ok": self.ok(), "counts": self.counts(), "flag_units_changed": self.flag_units_changed,
               "legacy_stages": self.legacy_stages, "schema_only": self.schema_only, "seconds": self.seconds,
               "peak_mb": self.peak_mb,
               "units": [dataclasses.asdict(u) for u in self.units]}
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, indent=1, default=str)
        os.replace(tmp, path)

    def add(self, *a, **k):
        self.units.append(Unit(*a, **k))

    def extend(self, other):
        self.units.extend(other.units)
        self.flag_units_changed += other.flag_units_changed
        for s in other.legacy_stages:
            if s not in self.legacy_stages:
                self.legacy_stages.append(s)


# ----------------------------------------------------------------------------------------------- tolerances
def scale_of(x):
    """s of contract 1.1 for an in-memory array: nearest-rank 99th percentile of the finite |x| (1.0 if none)."""
    a = np.abs(np.asarray(x, dtype=np.float64).ravel())
    a = a[np.isfinite(a)]
    if a.size == 0 or not np.any(a):
        return 1.0
    k = int(math.ceil(0.99 * a.size))
    s = float(np.partition(a, k - 1)[k - 1])
    return s if s > 0 else 1.0


_BITS = {np.dtype(np.float64): (np.uint64, 48), np.dtype(np.float32): (np.uint32, 16),
         np.dtype(np.float16): (np.uint16, 0)}


def scale_blocks(arr, block_rows=None):
    """scale_of for an array (in memory or a memory map) in block passes over a top-16-bit histogram
    (80-harness-docs 2.3; scale_source)."""
    return scale_source(ArraySource(arr=arr))


def float_compare(a, b, s, f16=False):
    """(bad mask, max_rel_diff, n_bit_identical) of two float arrays of one shape."""
    a = np.asarray(a)
    b = np.asarray(b)
    rt, at = (RTOL16, ATOL16) if f16 else (RTOL, ATOL_FRAC)
    a64, b64 = a.astype(np.float64), b.astype(np.float64)
    na, nb = np.isnan(a64), np.isnan(b64)
    with np.errstate(invalid="ignore", over="ignore"):
        d = np.abs(a64 - b64)
        m = np.maximum(np.abs(a64), np.abs(b64))
        fin = np.isfinite(a64) & np.isfinite(b64)
        close = fin & ((d <= rt * m) | (d <= at * s))
    inf_same = np.isinf(a64) & np.isinf(b64) & (np.sign(a64) == np.sign(b64))
    ok = close | (na & nb) | inf_same
    rel = d[fin] / np.maximum(m[fin], 1e-300) if np.any(fin) else np.zeros(0)
    mr = float(rel.max()) if rel.size else 0.0
    if a.dtype == b.dtype and a.dtype.kind == "f":
        ui = {2: np.uint16, 4: np.uint32, 8: np.uint64}[a.dtype.itemsize]
        ca, cb = a.copy(), b.copy()
        ca[np.isnan(ca)] = np.nan
        cb[np.isnan(cb)] = np.nan
        nbit = int(np.sum(ca.view(ui) == cb.view(ui)))
    else:
        nbit = int(np.sum(a64 == b64) + np.sum(na & nb))
    return ~ok, mr, nbit


def _is_float_dtype(dt):
    return str(dt) in ("float16", "float32", "float64") or (hasattr(dt, "kind") and dt.kind == "f")


def _canon(v):
    """A hashable, comparable form of one cell (lists to tuples, NaN to a marker, numpy scalars to Python)."""
    if v is None:
        return ("\x00none",)
    if isinstance(v, (list, tuple, np.ndarray)):
        return tuple(_canon(x) for x in list(v))
    if isinstance(v, (float, np.floating)):
        return ("\x00nan",) if math.isnan(v) else float(v)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def _sort_key(v):
    c = _canon(v)
    return (1, "") if c == ("\x00nan",) or c == ("\x00none",) else (0, repr(c) if not isinstance(c, (int, float))
                                                                    else f"{float(c):+.17e}")


def values_compare(a, b, dtype, s=None):
    """(bad mask, max_rel_diff, n_bit_identical) of two aligned 1-d value arrays (any dtype), vectorised; floats in
    blocks of CHUNK elements (the float comparison's temporaries stay near 64 MiB)."""
    a, b = np.asarray(a), np.asarray(b)
    n = len(a)
    if _is_float_dtype(dtype) or (a.dtype.kind == "f" and b.dtype.kind == "f"):
        if a.dtype.kind in "iuf" and b.dtype.kind in "iuf":
            a = a if a.dtype.kind == "f" else a.astype(np.float64)
            b = b if b.dtype.kind == "f" else b.astype(np.float64)
            s = scale_of(a) if s is None else s
            bad = np.zeros(n, dtype=bool)
            mr, nbit = 0.0, 0
            for i in range(0, n, CHUNK):
                m, r, nb_ = float_compare(a[i:i + CHUNK], b[i:i + CHUNK], s, f16=str(dtype) == "float16")
                bad[i:i + CHUNK] = m
                mr, nbit = max(mr, r), nbit + nb_
            return bad, mr, nbit
    if str(dtype).startswith("list<float"):
        return _values_compare_cells(a, b, dtype)
    if a.dtype.kind in "iub" and b.dtype.kind in "iub":
        bad = np.asarray(a != b, dtype=bool)
        return bad, 0.0, int(n - bad.sum())
    if a.dtype.kind in "iubf" and b.dtype.kind in "iubf":
        with np.errstate(invalid="ignore"):
            eq = (a == b) | (_isna(a) & _isna(b))
        return ~eq, 0.0, int(eq.sum())
    try:
        with np.errstate(invalid="ignore"):
            eq = np.asarray(a.astype(object) == b.astype(object), dtype=bool)
        if eq.shape != (n,):
            raise ValueError("elementwise comparison gave another shape")
        eq |= _isna(a.astype(object)) & _isna(b.astype(object))
    except (ValueError, TypeError):
        return _values_compare_cells(a, b, dtype)
    return ~eq, 0.0, int(eq.sum())


def _values_compare_cells(a, b, dtype):
    """values_compare cell by cell (list cells, values numpy cannot compare elementwise)."""
    bad = np.zeros(len(a), dtype=bool)
    mr, nbit = 0.0, 0
    for i, (x, y) in enumerate(zip(list(a), list(b))):
        cx, cy = _canon(x), _canon(y)
        if isinstance(cx, tuple) and isinstance(cy, tuple) and len(cx) == len(cy) and cx and all(
                isinstance(e, (float, int)) and not isinstance(e, bool) for e in cx + cy) and str(dtype).startswith(
                "list<float"):
            m, r, _n = float_compare(np.array(cx, dtype=float), np.array(cy, dtype=float), 1.0)
            bad[i] = bool(m.any())
            mr = max(mr, r)
        else:
            bad[i] = bool(cx != cy)
        nbit += int(not bad[i])
    return bad, mr, nbit


# -------------------------------------------------------------------------------------------- label mapping
def inverse_maps(relabel):
    """{(entity, label_field): {variant label: base label}}; dd uses the drug map; token ids as ints."""
    out = {}
    for ent, fields in ((relabel or {}).get("maps") or {}).items():
        for f, mp in (fields or {}).items():
            inv = {}
            for a, b in mp.items():
                if f == "token_id":
                    inv[int(b)] = int(a)
                else:
                    inv[b] = a
            out[(ent, f)] = inv
    if ("drug", "drug") in out:
        out.setdefault(("dd", "drug"), out[("drug", "drug")])
    if ("line", "cell_line_id") in out:
        out.setdefault(("line", "cellosaurus_id"), out[("line", "cell_line_id")])
    return out


def _all_text_map(relabel):
    m = {}
    for (ent, f), inv in inverse_maps(relabel).items():
        if f == "token_id":
            continue
        for a, b in inv.items():
            m[str(a)] = str(b)
    return m


def _trie_body(words):
    """The alternation of the words (merged by common prefix, longer alternatives first) without boundaries."""
    trie = {}
    for w in words:
        node = trie
        for ch in w:
            node = node.setdefault(ch, {})
        node[""] = True

    def build(node):
        alts, end = [], "" in node
        for ch in sorted(k for k in node if k):
            alts.append(re.escape(ch) + build(node[ch]))
        if not alts:
            return ""
        body = alts[0] if len(alts) == 1 and not end else "(?:" + "|".join(alts) + ")"
        return body + ("?" if end and alts else "")
    return build(trie) if words else None


def _trie_regex(words):
    """One regular expression matching any of the words as whole tokens, longest first, alternatives merged by
    common prefix."""
    if not words:
        return None
    return re.compile(r"(?<![A-Za-z0-9_])(?:" + _trie_body(words) + r")(?![A-Za-z0-9_])")


def _label_runs_regex(labels):
    """Maximal runs 'L1;L2[;...]' of two or more whole-token labels joined by ';' with no space (request tables--2)."""
    if not labels:
        return None
    b = "(?:" + _trie_body(labels) + r")(?![A-Za-z0-9_])"
    return re.compile(r"(?<![A-Za-z0-9_;])" + b + "(?:;" + b + ")+(?!;)")


TIE_MARK = "<tie {}>"


def _gene_label_pairs(out):
    """[(col, label)] of a real output's gene tokens: the key table's symbol and, once tables has run, the label
    column of tables/genes.parquet (symbol; 'symbol (ensembl_id)'; 'token <id>'). [] without a key table."""
    import pandas as pd
    try:
        k = importlib.import_module("tahoemap.keys").read(out, "gene", ["col", "symbol"])
    except Exception:                                   # noqa: BLE001 - no key table: no tie labels
        return []
    pairs = list(zip(k["col"].astype(np.int64).tolist(), k["symbol"].tolist()))
    p = os.path.join(out, *STAGE_DIRS["tables"].split("/"), "genes.parquet")
    if os.path.exists(p):
        try:
            g = pd.read_parquet(p, columns=["col", "label"])
            pairs += list(zip(g["col"].astype(np.int64).tolist(), g["label"].tolist()))
        except Exception:                               # noqa: BLE001 - another layout: the key table's symbols
            pass
    return pairs


def _tie_label_map(ctx, side, how):
    """{label: '<tie g>'} of one run (request tables--4): the labels that belong only to gene tokens of one key tie
    group of two or more tokens (g = its tie_rep), through the run's own label -> key map. how 'text': labels as the
    labels_mapped text holds them (the variant's through ctx.text_map; multi-symbol runs sorted; no empty label);
    else the label field of a key_list label unit (the variant's through the inverse map of that field, as
    map_labels maps a part; the empty label included)."""
    try:
        rep = ctx.rep(side, "gene")
    except LookupError:
        return {}
    out = ctx.base if side == "base" else ctx.var
    pairs = (list(ctx.gene_labels(out)) if ctx.gene_labels else []) if ctx.toy else _gene_label_pairs(out)
    if rep is None or not pairs:
        return {}
    rep = np.asarray(rep, dtype=np.int64)
    size = np.bincount(rep, minlength=len(rep))
    if how == "text":
        tr = (lambda x: ctx.norm_runs(ctx.text_map(x))) if side == "var" else ctx.norm_runs
    else:
        inv = ctx.inv.get(("gene", how)) or {}
        comp = how == "symbol"                      # the key table's ';'-joined symbols (request space--2)
        tr = (lambda x: _map_part(inv, x, comp)) if side == "var" else (lambda x: _norm_compound(x) if comp else x)
    groups = {}
    for c, lab in pairs:
        if lab is None or (isinstance(lab, float) and math.isnan(lab)) or (how == "text" and not str(lab).strip()):
            continue
        c = int(c)
        tied = 0 <= c < len(rep) and size[rep[c]] > 1
        groups.setdefault(tr(str(lab)), set()).add(("t", int(rep[c])) if tied else ("u", c))
    res = {}
    for t, gs in groups.items():
        kind, g = next(iter(gs))
        if len(gs) == 1 and kind == "t":
            res[t] = TIE_MARK.format(g)
    return res


class TextMapper:
    """Replaces every variant label in a text by its base label (whole-token match, longest label first)."""

    def __init__(self, relabel):
        self.m = _all_text_map(relabel)
        self.rx = _trie_regex(sorted(self.m, key=len, reverse=True)) if self.m else None

    def __call__(self, text):
        if self.rx is None:
            return text
        return self.rx.sub(lambda mm: self.m.get(mm.group(0), mm.group(0)), text)


# -------------------------------------------------------------------------------------------- the context
class Ctx:
    def __init__(self, base, var, mode, relabel, variant, specs, inner_specs, entities, tie_rep, flag_sources=None,
                 gene_labels=None):
        self.base, self.var, self.mode = base, var, mode
        self.variant = variant or ""
        self.v0 = self.variant.split(":")[0] if not self.variant.startswith("chunks") else self.variant
        self.relabel = relabel or {}
        self.inv = inverse_maps(self.relabel)
        self.specs = specs
        self.inner_specs = inner_specs or {}
        self.entities = entities or {}
        self.toy = specs is not None
        self._tie_rep = tie_rep
        self._reps = {}
        self.text_map = TextMapper(self.relabel)
        self.options = {"base": _stamp_options(base), "var": _stamp_options(var)}
        self.flag_sources = _flag_sources(specs) if flag_sources is None else dict(flag_sources)
        self.xref_flag = ""                             # scope of the file being compared (_xref_flag_scope)
        self.xref_flag_rule = ""                        # its RULE text in N and K (request xref--4)
        self.gene_labels = gene_labels                  # toy outputs: callable(out) -> [(col, label)]
        self._tie_maps = {}
        self._runs_rx = False
        self._order_heads = None

    def order_heads(self):
        """Request lookups--6 (3): the headers of order-role columns (5.5): the columns of role `order` of the toy
        FileSpecs given, else of the merged schema (a table column by its name; an array by its file stem, as the
        dossier and look-ups head it, e.g. component_gene_rank)."""
        if self._order_heads is None:
            self._order_heads = _order_heads(self.specs if self.specs else None)
        return self._order_heads

    def xref_flag_ids(self):
        """Request lookups--6 (1): the ids of the registry flags computed from cross-references (sources
        TEXT_XREF_FLAG_SOURCES)."""
        return {fid for fid, (src, _part) in self.flag_sources.items() if str(src).startswith(TEXT_XREF_FLAG_SOURCES)}

    def norm_runs(self, text):
        """Request tables--2: every maximal run 'L1;L2[;...]' of base labels of the gene symbol / ensembl_id maps
        with its parts sorted by code point (the order of a token's several symbols is not label-free)."""
        if self._runs_rx is False:
            labels = set()
            for f in ("symbol", "ensembl_id"):
                labels.update(str(v) for v in (self.inv.get(("gene", f)) or {}).values() if str(v))
            self._runs_rx = _label_runs_regex(sorted(labels, key=len, reverse=True))
        if self._runs_rx is None or ";" not in text:
            return text
        return self._runs_rx.sub(lambda mm: ";".join(sorted(mm.group(0).split(";"))), text)

    def tie_labels(self, side, how):
        k = (side, how)
        if k not in self._tie_maps:
            self._tie_maps[k] = _tie_label_map(self, side, how)
        return self._tie_maps[k]

    def rep(self, side, entity):
        """tie_rep array of an entity in one run, None for identity; raises LookupError with the reason.

        Toy outputs (specs= given) declare their own entities and hold no key tables: their tie_rep is the tie_rep=
        callable, or the identity without one; `tahoemap.keys` (whose entities are those of the merged schema) is
        read only for real outputs."""
        k = (side, entity)
        if k in self._reps:
            return self._reps[k]
        out = self.base if side == "base" else self.var
        if self._tie_rep is not None:
            r = self._tie_rep(out, entity)
        elif self.toy:
            r = None
        else:
            try:
                keys = importlib.import_module("tahoemap.keys")
            except ImportError:
                raise LookupError("contract module missing: tahoemap.keys")
            else:
                try:
                    r = keys.tie_rep(out, entity)
                except FileNotFoundError:
                    raise LookupError(f"keys of {entity} missing")
        self._reps[k] = None if r is None else np.asarray(r)
        return self._reps[k]


def _stamp_options(out):
    opts = {}
    d = os.path.join(out, "stages")
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                try:
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        opts.update((json.load(fh) or {}).get("options") or {})
                except (OSError, ValueError):
                    pass
    return opts


def _flag_sources(specs):
    """{flag id: (registry source, part)} of the flag registry for a real output; {} for toy outputs (specs given)
    or without the contract module."""
    if specs is not None:
        return {}
    try:
        flags = importlib.import_module("tahoemap.flags")
        return {fid: (str(e.source), str(e.part)) for fid, e in flags.registry().items()}
    except Exception:                                   # noqa: BLE001 - no registry: no xref flags
        return {}


def _flag_file_id(rel):
    """The flag id of a flag file '<folder>/flags/<id>.npy' or '<folder>/flags/<id>_record.parquet', else None."""
    parts = rel.split("/")
    if len(parts) < 2 or parts[-2] != "flags":
        return None
    for suf in ("_record.parquet", ".npy"):
        if parts[-1].endswith(suf):
            return parts[-1][:-len(suf)]
    return None


XREF_FLAG_SOURCES = {"R": ("xref:",), "X": ("xref:",), "N": ("xref:", "suite_list:"), "K": ("xref:", "suite_list:")}
TEXT_XREF_FLAG_SOURCES = ("xref:", "suite_list:")     # flag ids cut from Flags cells and lines of texts (lookups--6)


def _order_heads(specs=None):
    """frozenset of the headers of order-role columns: of `specs` (toy FileSpecs) or of the merged schema."""
    if specs is None:
        try:
            specs = importlib.import_module("tahoemap.schema").load().specs
        except Exception:                               # noqa: BLE001 - no contract module: no order heads
            return frozenset()
    heads = set()
    for sp in specs:
        cols = [c for c in (_g(sp, "columns", ()) or ()) if _g(c, "role", "") == "order"]
        if not cols:
            continue
        if _g(sp, "kind", "") in ("npy", "array"):
            heads.add(os.path.splitext(os.path.basename(str(_g(sp, "path", ""))))[0])
        else:
            heads.update(str(_g(c, "name", "")) for c in cols)
    heads.discard("")
    return frozenset(heads)


def _xref_flag_scope(ctx, spec, rel):
    """Flags computed from cross-reference matches (contract 4.2, 5.6.3, 5.7): 'file' for a flag file (mask, record
    columns and rows) whose registry source starts with one of the prefixes of the variant (XREF_FLAG_SOURCES); 'flag'
    for a file of a package (part) that has such flags: its flag-role columns (the flag_ids written from those masks
    by the part's FLAG_UNIT_WRITERS, the tallies); '' otherwise. Request reference--5: in R and X (source 'xref:'; the
    unrelabelled reference cache answers the matches differently) both give XREF_LABEL on difference. Request
    xref--4: in N and K (sources 'xref:' and 'suite_list:'; the matches are made by label rules: published-list
    members by symbol, the Tahoe target text split into symbols, the name look-ups) both give RULE, the rule named in
    ctx.xref_flag_rule (the flag id; for a 'flag' scope the package's flags). P, D, S, chunks and the inert modes
    compare them as before."""
    ctx.xref_flag_rule = ""
    pre = XREF_FLAG_SOURCES.get(ctx.v0) if ctx.mode == "invariance" else None
    if not pre or not ctx.flag_sources:
        return ""
    fid = _flag_file_id(rel)
    if fid is not None and fid in ctx.flag_sources:
        if ctx.flag_sources[fid][0].startswith(pre):
            ctx.xref_flag_rule = fid
            return "file"
        return ""
    pkg = _g(spec, "package", "")
    if pkg and any(src.startswith(pre) and part == pkg for src, part in ctx.flag_sources.values()):
        ctx.xref_flag_rule = f"flags of package {pkg} from sources {', '.join(p + '*' for p in pre)}"
        return "flag"
    return ""


COMPOSED_NOTE = "composed labels (label_field '*', core 11.4): the composing rule is not declared"


def composed_excluded(ctx, col):
    """True for a `label_field = "*"` unit (composed labels, core 11.4) in an invariance variant whose relabel maps
    change labels of its entity: the composing rule is not declared, so the unit is EXCLUDED_LABEL (contract 5.6.2
    step 3; counted, listed, not failing), and only that unit (request core--8)."""
    return ctx.mode == "invariance" and _g(col, "label_field", "") == "*" and any(
        m for (e, _f), m in ctx.inv.items() if e == _g(col, "entity", ""))


def decide(ctx, col, differs, flag_changed_note=False):
    """(status, rule) of a unit by its role, the mode and the variant (contract 5.6.3)."""
    role = _g(col, "role", "")
    if role == "run_fact":
        return "EXCLUDED_RUN_FACT", ""
    if composed_excluded(ctx, col):
        return "EXCLUDED_LABEL", ""
    if role in FLAG_ROLES and ctx.mode == "inert":
        return "EXCLUDED_FLAG", ""
    if not differs:
        return "SAME", ""
    lr = _g(col, "label_rule", "")
    rule = "+".join(lr) if isinstance(lr, (tuple, list)) else str(lr or "")
    if ctx.mode == "invariance":
        if rule and ctx.v0 in ("K", "N"):
            return "RULE", rule
        if role == "xref" and ctx.v0 in ("R", "X"):
            return "XREF_LABEL", ""
        if ctx.xref_flag == "file" or (ctx.xref_flag == "flag" and role in FLAG_ROLES):
            if ctx.v0 in ("N", "K"):                    # flags of label-rule matches in N and K (xref--4)
                return "RULE", ctx.xref_flag_rule
            return "XREF_LABEL", ""                     # flags of an xref source in R and X (reference--5)
        if role == "option_record" and ctx.v0 == "D" and _g(col, "option", "") in ("vehicle", "*"):
            return "OPTION", ""
        if role == "option_record" and ctx.v0 == "X" and _g(col, "option", "") in ("with_suite_lists", "*"):
            return "OPTION", ""                         # variant X gives --with-suite-lists by design (core--8)
    if ctx.mode == "inert" and ctx.variant == "min_cells" and role == "option_record" and \
            _g(col, "option", "") in ("min_cells", "*"):
        return "OPTION", ""
    return "DIFF", ""


# -------------------------------------------------------------------------------------------- spec matching
def _pattern_regex(path):
    parts = []
    for seg in path.split("/"):
        out, i = "", 0
        for mm in re.finditer(r"\{([a-z_]+)\}|\*", seg):
            out += re.escape(seg[i:mm.start()])
            out += "[^/]*" if mm.group(0) == "*" else f"(?P<{mm.group(1)}_{len(parts)}_{mm.start()}>[^/]+)"
            i = mm.end()
        parts.append(out + re.escape(seg[i:]))
    return re.compile("^" + "/".join(parts) + "$")


class Specs:
    def __init__(self, specs):
        self.specs = list(specs)
        self.rx = [(_pattern_regex(_g(s, "path")), s) for s in self.specs]

    def match(self, rel):
        hits = [(rx, s) for rx, s in self.rx if rx.match(rel)]
        if not hits:
            return None, {}
        rx, s = min(hits, key=lambda h: (_g(h[1], "path").count("*") + _g(h[1], "path").count("{"),
                                         -len(_g(h[1], "path"))))
        return s, rx.match(rel)


def _load_specs(ctx):
    if ctx.specs is not None:
        return ctx.specs
    sch = importlib.import_module("tahoemap.schema")
    s = sch.load()
    for attr in ("files", "specs", "FILES"):
        v = getattr(s, attr, None)
        if v:
            return list(v.values()) if isinstance(v, dict) else list(v)
    return list(getattr(sch, "FILES", []))


def _walk(root, folder):
    d = os.path.join(root, *folder.split("/")) if folder else root
    out = []
    if os.path.isfile(d):
        return [folder]
    for r, dirs, files in os.walk(d):
        dirs.sort()
        for f in sorted(files):
            out.append(os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/"))
    return out


def _placeholder_value(ctx, ent, val, side):
    """The key form of a file-name placeholder value (request vault--1 (a)): on the variant side each label mapped
    to its base label through every label-field map of its entity (PLACEHOLDER_FIELD first); a value ending in a key
    suffix ' (col <n>)', ' (drug <n>)', ' (line <n>)' (common.unique_names: a title clash) mapped by the part before
    it; a value of labels joined by ';' (a token's several symbols) mapped part by part. On both sides the parts of a
    ';' run sorted (as norm_runs does for text: their order is not label-free)."""
    m = KEY_SUFFIX.match(val)
    lab, suf = (m.group("lab"), m.group("suf")) if m else (val, "")
    if side == "var":
        f0 = PLACEHOLDER_FIELD.get(ent)
        fields = ([f0] if f0 else []) + [f for f in LABEL_FIELDS.get(ent, ()) if f != f0]

        def one(x):
            for f in fields:
                inv = ctx.inv.get((ent, f)) or {}
                if x in inv:
                    return str(inv[x])
            return None
        whole = one(lab)
        if whole is not None:
            lab = whole
        elif ";" in lab:
            lab = ";".join(one(p) or p for p in lab.split(";"))
    if ";" in lab:
        lab = ";".join(sorted(lab.split(";")))
    return lab + suf


def _map_rel(ctx, mm, rel, side="var"):
    """A file name with its label placeholders ({gene}, {drug}, ...) in their key form: the variant's mapped to the
    base labels; ';' runs sorted on both sides (_placeholder_value)."""
    if mm is None or not mm.groupdict():
        return rel
    spans = []
    for g, val in mm.groupdict().items():
        ent = re.sub(r"_\d+_\d+$", "", g)
        if val is None or ent not in LABEL_FIELDS:
            continue
        new = _placeholder_value(ctx, ent, val, side)
        if new != val:
            spans.append((mm.start(g), mm.end(g), new))
    for a, b, new in sorted(spans, reverse=True):
        rel = rel[:a] + new + rel[b:]
    return rel


# -------------------------------------------------------------------------------------------- table loading
def _table_columns(path, kind):
    if kind == "parquet":
        import pyarrow.parquet as pq
        return list(pq.read_schema(path).names)
    import pandas as pd
    sep = "\t" if kind == "tsv" else ","
    return list(pd.read_csv(path, sep=sep, nrows=0).columns)


_PD_DTYPE = {"string": str, "bool": "boolean", "json": str}


def _read_columns(path, kind, cols, specs_cols):
    """{column: numpy array} of the given columns."""
    if not cols:
        return {}
    if kind == "parquet":
        return {c: _read_parquet_column(path, c) for c in cols}
    import pandas as pd
    sep = "\t" if kind == "tsv" else ","
    dt = {}
    for c in cols:
        d = str(_g(specs_cols.get(c), "dtype", "") or "")
        if d in _PD_DTYPE:
            dt[c] = _PD_DTYPE[d]
        elif d.startswith(("int", "uint")):
            dt[c] = "Int64"
        elif d.startswith("float"):
            dt[c] = "float64"
        elif d.startswith("list<"):
            dt[c] = str
    df = pd.read_csv(path, sep=sep, usecols=list(cols), dtype=dt, keep_default_na=False, na_values=[""])
    out = {}
    for c in cols:
        s = df[c]
        if str(s.dtype) == "Int64":
            out[c] = s.to_numpy(dtype="float64", na_value=np.nan) if s.isna().any() else s.to_numpy(dtype="int64")
        elif str(s.dtype) == "boolean":
            out[c] = s.astype(object).where(s.notna(), None).to_numpy(dtype=object)
        else:
            out[c] = s.to_numpy()
    return out


def _read_parquet_column(path, c):
    """One parquet column as a numpy array, read row group by row group into one preallocated array (the Arrow
    buffers of a row group are released before the next is read, so the Arrow pool holds about one row group)."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    pool = pa.default_memory_pool()
    pf = pq.ParquetFile(path, memory_map=False, pre_buffer=False)
    try:
        n = pf.metadata.num_rows
        out, o = None, 0
        for g in range(pf.num_row_groups):
            col = pf.read_row_group(g, columns=[c], use_threads=False).column(0)
            if str(col.type).startswith(("list<", "large_list<", "fixed_size_list<")):
                x = np.empty(len(col), dtype=object)
                for i, v in enumerate(col.to_pylist()):
                    x[i] = None if v is None else list(v)
            else:
                x = col.to_numpy(zero_copy_only=False)
            if out is None:
                out = np.empty(n, dtype=x.dtype)
            elif x.dtype != out.dtype:
                both_num = out.dtype.kind in "iubf" and x.dtype.kind in "iubf"
                out = out.astype(np.result_type(out.dtype, x.dtype) if both_num else object)
            out[o:o + len(x)] = x
            o += len(x)
            del col, x
            pool.release_unused()
    finally:
        close = getattr(pf, "close", None)
        if close is not None:
            close()
    if out is None:
        t = pq.read_table(path, columns=[c])
        out = t.column(c).to_numpy(zero_copy_only=False)
    return out


class SideTable:
    """One run's table with the columns loaded on demand and mapped variant -> base."""

    def __init__(self, ctx, side, path, spec, cols):
        self.ctx, self.side, self.path, self.spec, self.cols = ctx, side, path, spec, cols
        self.kind = _g(spec, "kind", "parquet")
        self.names = _table_columns(path, self.kind)
        self.n = None
        self.swap = None

    def raw(self, c):
        a = _read_columns(self.path, self.kind, [c], self.cols)[c]
        self.n = len(a)
        return a

    def nrows(self):
        if self.n is None:
            if self.kind == "parquet":
                import pyarrow.parquet as pq
                self.n = int(pq.ParquetFile(self.path).metadata.num_rows)
            elif self.names:
                self.raw(self.names[0])
            else:
                self.n = 0
        return self.n

    def mapped(self, c, entity_by_col=None):
        col = self.cols[c]
        a = self.raw(c)
        a = map_labels(self.ctx, self.side, col, a)
        a = map_tie_labels(self.ctx, self.side, col, a)
        if entity_by_col is None and (_g(col, "entity_by", ()) or ()):
            entity_by_col = self._entity_by(c)
        a = map_keys(self.ctx, self.side, col, a, entity_by_col)
        if self.swap is not None:
            a = self._apply_swap(c, a)
        return a

    def _apply_swap(self, c, a):
        for pr in _g(self.spec, "pairs", ()) or ():
            pairs = [(_g(pr, "a"), _g(pr, "b"))] + [tuple(x) for x in (_g(pr, "sided", ()) or ())]
            for x, y in pairs:
                if c in (x, y):
                    other = self.mapped_noswap(y if c == x else x)
                    a = a.copy()
                    a[self.swap] = other[self.swap]
                    return a
        return a

    def mapped_noswap(self, c):
        sw, self.swap = self.swap, None
        try:
            return self.mapped(c, self._entity_by(c))
        finally:
            self.swap = sw

    def _entity_by(self, c):
        eb = _g(self.cols[c], "entity_by", ()) or ()
        if eb:
            return self.raw(eb[0])
        return None


def map_labels(ctx, side, col, a):
    """Variant label values replaced by base labels (any role with label_field; list cells split at key_list)."""
    lf = _g(col, "label_field", "")
    if side != "var" or not lf or ctx.mode != "invariance":
        return _sorted_multiset(col, a) if lf and ctx.mode == "invariance" else a
    ent = _g(col, "entity", "")
    if lf == "*":
        return _sorted_multiset(col, a)                 # not mapped (decide() gives EXCLUDED_LABEL under a relabel);
        #                                                 a multiset unit sorted as the base side (request space--3)
    inv = ctx.inv.get((ent, lf))
    if not inv:
        return _sorted_multiset(col, a)
    sep = _g(col, "key_list", "")
    comp = _compound(col)
    arr = np.asarray(a)
    if not sep and (arr.dtype.kind in "iuUS" or (arr.dtype == object and not any(
            isinstance(v, (list, tuple, np.ndarray)) for v in arr))):
        import pandas as pd
        m = pd.Series(arr, dtype=object).map(inv)          # a dict lookup per cell; misses are NaN
        hit = m.notna().to_numpy()
        out = arr.astype(object)
        out[hit] = m.to_numpy(dtype=object)[hit]
        if comp:
            for i in np.flatnonzero(~hit):
                out[i] = _map_part(inv, out[i], True)
        if arr.dtype.kind in "iu":
            return out.astype(arr.dtype)
        return out
    out = np.empty(len(a), dtype=object)
    for i, v in enumerate(a):
        if v is None or (isinstance(v, float) and math.isnan(v)):
            out[i] = v
        elif isinstance(v, (list, tuple, np.ndarray)):
            out[i] = [_map_part(inv, _py(x), comp) for x in v]
        elif sep and isinstance(v, str):
            m_ = [_map_part(inv, x, comp) for x in v.split(sep)] if v else []
            out[i] = sep.join(sorted(m_) if _g(col, "multiset", False) else m_) if v else v
        else:
            out[i] = _map_part(inv, _py(v), comp)
    if np.asarray(a).dtype.kind in "iu" and all(isinstance(x, (int, np.integer)) for x in out):
        return np.asarray(out, dtype=np.asarray(a).dtype)
    return out


def map_tie_labels(ctx, side, col, a):
    """Request tables--4: in a key_list label unit of the gene entity (invariance), each label of a token in a key
    tie group of two or more tokens replaced by the group marker '<tie g>' (_tie_label_map; g = tie_rep), as map_keys
    maps keys; the order of tied tokens (identical data, input order) then does not count. Multiset units sorted
    again."""
    sep = _g(col, "key_list", "")
    lf = _g(col, "label_field", "")
    if ctx.mode != "invariance" or not sep or not lf or lf == "*" or _g(col, "entity", "") != "gene":
        return a
    m = ctx.tie_labels(side, lf)
    if not m:
        return a
    multiset = bool(_g(col, "multiset", False))
    comp = _compound(col)
    out = np.empty(len(a), dtype=object)
    for i, v in enumerate(a):
        if isinstance(v, str) and v:
            parts = [m.get(_norm_compound(x) if comp else x, x) for x in v.split(sep)]
            out[i] = sep.join(sorted(parts) if multiset else parts)
        else:
            out[i] = v
    return out


def _compound(col):
    """Request space--2: a label unit of the gene symbol whose elements are not split at ';' (key_list "" or another
    separator, e.g. graph/modules `top_plus` '; ') can hold the key table's symbol of a token as stored: its distinct
    symbols joined by ';' (keys/genes `symbol`, core 3.3.7)."""
    return _g(col, "entity", "") == "gene" and _g(col, "label_field", "") == "symbol" and \
        _g(col, "key_list", "") != ";"


def _norm_compound(x):
    """The ';'-joined symbols of one token with the parts sorted (a multiset, as the key table joins them)."""
    return ";".join(sorted(x.split(";"))) if isinstance(x, str) and ";" in x else x


def _map_part(inv, x, comp):
    """One label through an inverse map. In a compound unit (_compound) a ';'-joined label that the map does not
    hold whole is split at ';', each part mapped, the parts sorted and joined with ';' (request space--2)."""
    if not comp or not isinstance(x, str) or ";" not in x or x in inv:
        return inv.get(x, x)
    return ";".join(sorted(inv.get(p, p) for p in x.split(";")))


def _sorted_multiset(col, a):
    """A `key_list` text column declared `multiset`: elements sorted by code point (the order is not part of the
    value; request core--8). In a compound unit (_compound, request space--2) each element's ';'-joined parts are
    sorted too, multiset or not. Other columns unchanged."""
    sep = _g(col, "key_list", "")
    multiset = bool(_g(col, "multiset", False))
    comp = _compound(col)
    if not (sep and multiset) and not comp:
        return a
    arr = np.asarray(a)
    if arr.dtype.kind not in "OU":
        return a
    out = np.empty(len(arr), dtype=object)
    for i, v in enumerate(arr):
        if not isinstance(v, str) or not v:
            out[i] = v
        elif not sep:
            out[i] = _norm_compound(v)
        else:
            parts = [_norm_compound(x) for x in v.split(sep)] if comp else v.split(sep)
            out[i] = sep.join(sorted(parts) if multiset else parts)
    return out


def _py(v):
    return v.item() if isinstance(v, np.generic) else v


def map_keys(ctx, side, col, a, entity_by_col=None):
    """key / key_ref (and xref with an entity) values replaced by tie_rep of their run; multiset lists sorted."""
    role = _g(col, "role", "")
    ent = _g(col, "entity", "")
    eb = _g(col, "entity_by", ()) or ()
    if role not in ("key", "key_ref", "xref") or not (ent or eb):
        return a
    if role == "key" and _g(col, "dtype", "") in ("string",):
        return a                                        # data digests
    if eb:
        ents = dict(eb[1])
        out = np.array(a, dtype=object)
        for e in set(ents.values()):
            rep = ctx.rep(side, e)
            if rep is None:
                continue
            rows = np.array([ents.get(_py(x)) == e for x in entity_by_col], dtype=bool)
            out[rows] = [_rep1(rep, v) for v in out[rows]]
        return out
    rep = ctx.rep(side, ent)
    multiset = bool(_g(col, "multiset", False)) or role == "xref"
    sep = _g(col, "key_list", "")
    if np.asarray(a).dtype.kind in "iu" and rep is not None:
        v = np.asarray(a).astype(np.int64)
        ok = (v >= 0) & (v < len(rep))
        out = v.copy()
        out[ok] = rep[v[ok]]
        return out.astype(np.asarray(a).dtype)
    if np.asarray(a).dtype.kind in "iuf":
        return a
    out = np.empty(len(a), dtype=object)
    for i, v in enumerate(a):
        if isinstance(v, (list, tuple, np.ndarray)):
            m = [_rep1(rep, x) for x in v]
            out[i] = sorted(m) if multiset else m
        elif sep and isinstance(v, str):
            m = [str(_rep1(rep, int(x))) if x.strip().lstrip("-").isdigit() else x for x in v.split(sep)] if v else []
            out[i] = sep.join(sorted(m, key=lambda s: int(s) if s.lstrip("-").isdigit() else 0) if multiset else m)
        else:
            out[i] = _rep1(rep, v)
    return out


def _rep1(rep, v):
    v = _py(v)
    if rep is None or not isinstance(v, (int, np.integer)) or isinstance(v, bool):
        return v
    return int(rep[v]) if 0 <= v < len(rep) else v


# ---------------------------------------------------------------------------------------- table comparison
def _hashable(a):
    """An array whose cells can be hashed (list cells as tuples)."""
    a = np.asarray(a)
    if a.dtype != object:
        return a
    if any(isinstance(v, (list, np.ndarray)) for v in a[: min(len(a), 64)]) or \
            any(isinstance(v, (list, np.ndarray)) for v in a):
        out = np.empty(len(a), dtype=object)
        for i, v in enumerate(a):
            out[i] = tuple(_canon(v)) if isinstance(v, (list, tuple, np.ndarray)) else v
        return out
    return a


def _codes_union(a, b):
    """(codes of a, codes of b, number of codes): dense int64 codes consistent across the two arrays (equal values,
    equal codes), in value order where the values can be sorted; NaN and None take the last code."""
    import pandas as pd
    a, b = _hashable(a), _hashable(b)
    na = len(a)
    if a.dtype.kind in "iub" and b.dtype.kind in "iub":
        both = np.concatenate([a.astype(np.int64), b.astype(np.int64)])
    elif a.dtype.kind in "iubf" and b.dtype.kind in "iubf":
        both = np.concatenate([a.astype(np.float64), b.astype(np.float64)])
    else:
        both = np.concatenate([a.astype(object), b.astype(object)])
    try:
        codes, uniq = pd.factorize(both, sort=True)
    except TypeError:                                   # values of mixed types: order of first appearance
        codes, uniq = pd.factorize(both, sort=False)
    codes = np.asarray(codes, dtype=np.int64)
    codes[codes < 0] = len(uniq)
    return codes[:na], codes[na:], len(uniq) + 1


def _composite(cols_b, cols_v):
    """Int64 row ids over several key columns, consistent across the two runs: integer keys combined by mixed radix
    over their joint range when it fits in 62 bits (no copy of the values beyond the ids); other keys, or a range
    too wide, through dense value codes re-densified after each column (so the ids never overflow)."""
    ints = all(np.asarray(x).dtype.kind in "iub" and np.asarray(y).dtype.kind in "iub" for x, y in zip(cols_b, cols_v))
    if ints:
        span, lo = 1, []
        for x, y in zip(cols_b, cols_v):
            mn = min(int(x.min()) if len(x) else 0, int(y.min()) if len(y) else 0)
            mx = max(int(x.max()) if len(x) else 0, int(y.max()) if len(y) else 0)
            lo.append((mn, mx - mn + 1))
            span *= mx - mn + 1
        if span < (1 << 62):
            rb = np.zeros(len(cols_b[0]) if cols_b else 0, dtype=np.int64)
            rv = np.zeros(len(cols_v[0]) if cols_v else 0, dtype=np.int64)
            for (mn, width), x, y in zip(lo, cols_b, cols_v):
                rb *= width
                rb += np.asarray(x, dtype=np.int64) - mn
                rv *= width
                rv += np.asarray(y, dtype=np.int64) - mn
            return rb, rv
    rb = rv = None
    for x, y in zip(cols_b, cols_v):
        cb, cv, n = _codes_union(x, y)
        if rb is None:
            rb, rv = cb, cv
            continue
        rb, rv, _n = _codes_union(rb * n + cb, rv * n + cv)
    return rb, rv


def _occurrence(sorted_ids):
    """Position of each element inside its run of equal values (0 for the first)."""
    n = len(sorted_ids)
    if n == 0:
        return np.zeros(0, dtype=np.int64)
    start = np.r_[True, sorted_ids[1:] != sorted_ids[:-1]]
    idx = np.arange(n, dtype=np.int64)
    return idx - np.maximum.accumulate(np.where(start, idx, 0))


def _dups_sorted(order, sorted_ids):
    """Rows (indices into the run) whose id occurs more than once, from the ids in sorted order."""
    if len(sorted_ids) < 2:
        return np.zeros(0, dtype=np.int64)
    eq = sorted_ids[1:] == sorted_ids[:-1]
    if not eq.any():
        return np.zeros(0, dtype=np.int64)
    m = np.zeros(len(sorted_ids), dtype=bool)
    m[1:] |= eq
    m[:-1] |= eq
    return np.sort(order[m])


def align_rows(ids, value_order=None):
    """(ib, iv, only_b, only_v) for ids = [row ids of the base, of the variant] (the list is emptied, so the ids are
    freed as soon as they are sorted): rows of equal id paired, in id order. Rows of one id (in either run) are
    paired in the order value_order(dup_b, dup_v) gives them (ranks by their compared values: whole-row
    multisets), else by position. Memory: a few int64 arrays of the row count (sort orders, sorted ids, positions)."""
    rid_b, rid_v = ids.pop(0), ids.pop(0)
    ob = np.argsort(rid_b, kind="stable")
    ov = np.argsort(rid_v, kind="stable")
    sb, sv = rid_b[ob], rid_v[ov]
    dup_b, dup_v = _dups_sorted(ob, sb), _dups_sorted(ov, sv)
    if (len(dup_b) or len(dup_v)) and value_order is not None:
        ord_b, ord_v = value_order(dup_b, dup_v)
        ob = np.lexsort((ord_b, rid_b))
        ov = np.lexsort((ord_v, rid_v))
        del ord_b, ord_v
        sb, sv = rid_b[ob], rid_v[ov]
    del rid_b, rid_v
    if len(dup_b) or len(dup_v):                        # (id, occurrence) as one key
        occ_b, occ_v = _occurrence(sb), _occurrence(sv)
        m = int(max(occ_b.max(initial=0), occ_v.max(initial=0))) + 1
        lo = min(int(sb[0]) if len(sb) else 0, int(sv[0]) if len(sv) else 0)
        hi = max(int(sb[-1]) if len(sb) else 0, int(sv[-1]) if len(sv) else 0)
        if (hi - lo + 1) * m < (1 << 62):
            kb, kv = (sb - lo) * m + occ_b, (sv - lo) * m + occ_v
        else:
            _u, inv = np.unique(np.concatenate([sb, sv]), return_inverse=True)
            kb = inv[:len(sb)].astype(np.int64) * m + occ_b
            kv = inv[len(sb):].astype(np.int64) * m + occ_v
            del _u, inv
        del occ_b, occ_v
    else:
        kb, kv = sb, sv
    del sb, sv
    pos = np.searchsorted(kv, kb)
    found = pos < len(kv)
    found[found] = kv[pos[found]] == kb[found]
    ib, iv = ob[found], ov[pos[found]]
    hit_v = np.zeros(len(kv), dtype=bool)
    hit_v[pos[found]] = True
    only_b, only_v = np.sort(ob[~found]), np.sort(ov[~hit_v])
    return ib, iv, only_b, only_v


def _value_order(sb, sv, cols, dup_b, dup_v):
    """Ranks of the duplicate-id rows of each run by their compared values (whole-row lexicographic, NaN last);
    0 for the other rows."""
    ord_b = np.zeros(sb.nrows(), dtype=np.int64)
    ord_v = np.zeros(sv.nrows(), dtype=np.int64)
    o_b, o_v = np.arange(len(dup_b)), np.arange(len(dup_v))
    for c in reversed(cols):                            # stable sorts from the last column: lexicographic order
        cb, cv, _n = _codes_union(sb.mapped(c)[dup_b], sv.mapped(c)[dup_v])
        o_b = o_b[np.argsort(cb[o_b], kind="stable")]
        o_v = o_v[np.argsort(cv[o_v], kind="stable")]
        del cb, cv
    ord_b[dup_b[o_b]] = np.arange(1, len(dup_b) + 1)
    ord_v[dup_v[o_v]] = np.arange(1, len(dup_v) + 1)
    return ord_b, ord_v


def _greater(x, y):
    """x > y elementwise (numbers, or the canonical sort keys of other values)."""
    x, y = np.asarray(x), np.asarray(y)
    if x.dtype.kind in "iubf" and y.dtype.kind in "iubf":
        return x > y
    return np.array([_sort_key(p) > _sort_key(q) for p, q in zip(x, y)], dtype=bool)


def _isna(a):
    import pandas as pd
    return np.asarray(pd.isna(a), dtype=bool) if np.asarray(a).dtype == object else (
        np.isnan(a) if np.asarray(a).dtype.kind == "f" else np.zeros(len(a), dtype=bool))


def compare_table(ctx, spec, rel, pb, pv, rep):
    """A table compared unit by unit (80 2.2 steps 2-7): key columns mapped (labels, tie_rep), rows aligned with
    numpy (composite ids from consistent value codes, np.intersect1d on (id, occurrence)), rows of one id after the
    mapping (tie groups, CS5) paired in the order of their compared values; then one column at a time."""
    cols = {_g(c, "name"): c for c in (_g(spec, "columns", ()) or ())}
    if list(cols) == ["*"]:
        return _compare_verbatim(ctx, spec, rel, pb, pv, rep, cols["*"])
    try:
        sb, sv = SideTable(ctx, "base", pb, spec, cols), SideTable(ctx, "var", pv, spec, cols)
    except Exception as e:                              # noqa: BLE001 - unreadable file
        rep.add(rel, "*", "", "NOT_COMPARED", f"unreadable: {type(e).__name__}: {e}")
        return
    for side, st in (("base", sb), ("var", sv)):
        for c in st.names:
            if c not in cols:
                rep.add(rel, c, "", "EXTRA", f"column not declared (in the {side} run)")
    missing = [c for c in cols if c not in sb.names or c not in sv.names]
    for c in missing:
        if c in sb.names or c in sv.names:
            rep.add(rel, c, _g(cols[c], "role", ""), "DIFF",
                    f"column present only in the {'base' if c in sb.names else 'variant'} run")
        elif not _g(cols[c], "nullable", False):
            rep.add(rel, c, _g(cols[c], "role", ""), "MISSING_BASE", "declared column in neither run")
    present = [c for c in cols if c in sb.names and c in sv.names]
    keys = [k for k in (_g(spec, "keys", ()) or ()) if k in present]
    tg = _g(spec, "tie_group", "")
    tg = tg if tg in present else ""
    order_cols = [c for c in present if _g(cols[c], "role", "") == "order"]
    nb, nv = sb.nrows(), sv.nrows()
    try:
        kb = {k: sb.mapped(k) for k in keys}
        kv = {k: sv.mapped(k) for k in keys}
        for pr in _g(spec, "pairs", ()) or ():          # rows with a > b swapped with their sided columns
            a, b = _g(pr, "a"), _g(pr, "b")
            for st, kk in ((sb, kb), (sv, kv)):
                va = kk[a] if a in kk else st.mapped(a)
                vb = kk[b] if b in kk else st.mapped(b)
                sw = _greater(va, vb)
                st.swap = sw if st.swap is None else (st.swap ^ sw)
                if a in kk and b in kk:
                    kk[a], kk[b] = np.where(sw, vb, va), np.where(sw, va, vb)
    except LookupError as e:
        for c in present:
            rep.add(rel, c, _g(cols[c], "role", ""), "NOT_COMPARED", str(e))
        return
    tgb = _tie_ids(sb.raw(tg)) if tg else None
    tgv = _tie_ids(sv.raw(tg)) if tg else None
    if keys:
        rid_b, rid_v = _composite([kb[k] for k in keys], [kv[k] for k in keys])
    else:                                               # by position; rows of one tie group share an id
        big = max(nb, nv)
        rid_b, rid_v = np.arange(nb, dtype=np.int64), np.arange(nv, dtype=np.int64)
        if tgb is not None:
            rid_b = np.where(tgb >= 0, big + tgb, rid_b)
            rid_v = np.where(tgv >= 0, big + tgv, rid_v)
    compared_cols = [c for c in present if c not in order_cols and c != tg and not composed_excluded(ctx, cols[c])]
    # units excluded by role (run facts; flag roles in inert mode) are not compared, so they do not pair rows either
    pair_cols = [c for c in compared_cols if not _excluded_by_role(ctx, cols[c])]       # request tables--5
    try:                                                # coinciding ids: whole-row multisets
        ids = [rid_b, rid_v]
        del rid_b, rid_v
        ib, iv, only_b, only_v = align_rows(ids, lambda db, dv: _value_order(sb, sv, pair_cols, db, dv))
    except LookupError as e:
        for c in present:
            rep.add(rel, c, _g(cols[c], "role", ""), "NOT_COMPARED", str(e))
        return

    def key_of(kk, i):
        return tuple(_py(kk[k][i]) for k in keys) if keys else (int(i),)
    if len(only_b) or len(only_v):
        rr = _g(spec, "row_rule", "")
        st = "DIFF"
        vals = [c for c in compared_cols if c not in keys]
        if ctx.mode == "inert" and ((vals and all(_g(cols[c], "role", "") in FLAG_ROLES for c in vals))
                                    or (not vals and "/flags/" in "/" + rel)):
            st = "EXCLUDED_FLAG"                        # rows chosen by a flag: a flag consequence (core--8)
            rep.flag_units_changed += 1
        elif rr and ctx.mode == "invariance" and ctx.v0 in ("N", "K"):
            st = "RULE"
        elif rr and ctx.mode == "invariance" and ctx.v0 == "R":
            st = "XREF_LABEL"
        elif ctx.xref_flag == "file" and ctx.v0 in ("N", "K"):     # rows of such a flag's record (xref--4)
            st, rr = "RULE", ctx.xref_flag_rule
        elif ctx.xref_flag == "file":                   # rows of an xref flag's record in R and X (reference--5)
            st = "XREF_LABEL"
        first = [key_of(kb, i) for i in only_b[:FIRST]] + [key_of(kv, i) for i in only_v[:FIRST]]
        rep.add(rel, "rows", "key", st, f"{len(only_b)} rows only in the base run, {len(only_v)} only in the variant;"
                f" first keys: {first[:FIRST]}", rule=rr if st == "RULE" else "")
    elif nb == 0 and nv == 0:
        rep.add(rel, "rows", "key", "SAME", "no rows in either run")
    tied = None
    if ctx.mode == "invariance" and any(_g(cols[c], "role", "") == "xref" for c in present):
        tied = _tied_key_rows(ctx, cols, keys, kb, kv, ib, iv)
    for c in present:
        col = cols[c]
        if composed_excluded(ctx, col) and c not in kb:
            rep.add(rel, c, _g(col, "role", ""), "EXCLUDED_LABEL", COMPOSED_NOTE)
            continue
        try:
            a = kb[c] if c in kb else sb.mapped(c)
            b = kv[c] if c in kv else sv.mapped(c)
        except LookupError as e:
            rep.add(rel, c, _g(col, "role", ""), "NOT_COMPARED", str(e))
            continue
        dt = _g(col, "dtype", "")
        group_note = ""
        if c in order_cols and tgb is not None:         # tie groups relax only their order column
            gdiff = _group_multisets_differ(a, tgb, b, tgv)
            a, b = _blank_tied(a, tgb), _blank_tied(b, tgv)
            group_note = "; the order values of a tie group differ as multisets" if gdiff else ""
        else:
            gdiff = False
        s = None
        if _is_float_dtype(dt) and len(a) and np.asarray(a).dtype.kind in "fiu":
            s = scale_source(ArraySource(arr=a)) if np.asarray(a).dtype.kind == "f" else scale_of(a)
        aa, bb = a[ib], b[iv]
        del a, b
        bad, mr, nbit = values_compare(aa, bb, dt, s)
        differs = bool(np.any(bad)) or gdiff
        status, rule = decide(ctx, col, differs)
        tie_note = ""
        if status == "DIFF" and tied is not None and _g(col, "role", "") == "xref" and not gdiff and \
                not np.any(np.asarray(bad, dtype=bool) & ~tied[0]):
            status = "EXCLUDED_LABEL"                   # request xref--6: one tied member's identity
            groups = sorted({g for i in np.nonzero(bad)[0] for g in tied[1](i)})[:FIRST]
            tie_note = (f"; every differing row has a key that is the representative of a gene tie group of more "
                        f"than one token (tie groups {', '.join(f'{g} ({tied[2][g]} tokens)' for g in groups)}): "
                        f"the xref value of one member, tie-ambiguous ({TIE_AMBIGUOUS_NOTE})")
        if _g(col, "role", "") in FLAG_ROLES and differs:
            rep.flag_units_changed += 1
        detail = ""
        if differs:
            w = np.nonzero(bad)[0][:FIRST]
            detail = f"{int(np.sum(bad))} of {len(bad)} rows differ; first: " + "; ".join(
                f"{_shortkey(key_of(kb, ib[i]))}: {_short(aa[i])} vs {_short(bb[i])}" for i in w) + group_note + \
                tie_note
        rep.add(rel, c, _g(col, "role", ""), status, detail, mr, nbit, rule)
        del aa, bb, bad


TIE_AMBIGUOUS_NOTE = "request xref--6"


def _tied_key_rows(ctx, cols, keys, kb, kv, ib, iv):
    """Request xref--6 (contract 5.6.2 steps 4-6): the aligned rows (ib, iv) whose mapped gene key (a key column of
    entity gene) is, in either run, the representative of a gene tie group of more than one token. Such a row holds
    one member of the group (the member a pair set picked by col, or the order of a tied pair), so an xref-role column
    that carries that member's identity (a genome position, a sided column) is tie-ambiguous there. -> (mask over the
    aligned rows, i -> the tie representatives of row i, {representative: group size}), or None without such keys."""
    gk = [k for k in keys if _g(cols[k], "entity", "") == "gene" and np.asarray(kb[k]).dtype.kind in "iu"]
    if not gk:
        return None
    sizes, multi = {}, {}
    for side in ("base", "var"):
        try:
            r = ctx.rep(side, "gene")
        except LookupError:
            return None
        if r is None:
            multi[side] = np.zeros(0, dtype=np.int64)
            continue
        u, n = np.unique(np.asarray(r).astype(np.int64), return_counts=True)
        multi[side] = u[n > 1]
        for g, k in zip(u[n > 1].tolist(), n[n > 1].tolist()):
            sizes[int(g)] = max(sizes.get(int(g), 0), int(k))
    if not sizes:
        return None
    mask = np.zeros(len(ib), dtype=bool)
    for k in gk:
        a, b = np.asarray(kb[k]).astype(np.int64)[ib], np.asarray(kv[k]).astype(np.int64)[iv]
        mask |= np.isin(a, multi["base"]) | np.isin(b, multi["var"])

    def groups_of(i):
        return [int(np.asarray(kb[k])[ib[i]]) for k in gk if int(np.asarray(kb[k])[ib[i]]) in sizes] + \
            [int(np.asarray(kv[k])[iv[i]]) for k in gk if int(np.asarray(kv[k])[iv[i]]) in sizes]
    return mask, groups_of, sizes


def _excluded_by_role(ctx, col):
    """True for a unit decide() excludes by its role alone: run_fact always, flag roles in inert mode."""
    role = _g(col, "role", "")
    return role == "run_fact" or (ctx.mode == "inert" and role in FLAG_ROLES)


def _tie_ids(t):
    """Tie group ids as int64 (-1 for rows outside a group, missing values included)."""
    t = np.asarray(t)
    if t.dtype.kind in "iu":
        return t.astype(np.int64)
    out = np.full(len(t), -1, dtype=np.int64)
    for i, v in enumerate(t):
        if v is not None and not (isinstance(v, float) and math.isnan(v)):
            out[i] = int(v)
    return out


def _group_multisets_differ(a, tga, b, tgb):
    """True when the order values of some tie group (by group id) differ as multisets between the runs."""
    def groups(x, tg):
        m = tg >= 0
        g, v = tg[m], np.asarray(x)[m]
        cg, cv, _n = _codes_union(v, v[:0])
        o = np.lexsort((cg, g))
        return g[o], v[o]
    ga, va = groups(a, tga)
    gb, vb = groups(b, tgb)
    if len(ga) != len(gb) or np.any(ga != gb):
        return True
    bad, _mr, _nb = values_compare(va, vb, str(np.asarray(va).dtype))
    return bool(np.any(bad))


def _blank_tied(x, tg):
    """Order values inside tie groups replaced by the group id (compared as multisets apart)."""
    x = np.asarray(x)
    m = tg >= 0
    if not m.any():
        return x
    out = x.astype(np.float64) if x.dtype.kind in "iuf" else x.astype(object)
    out[m] = tg[m]
    return out


def _shortkey(k):
    return k[0] if len(k) == 1 else k


def _short(v, n=60):
    s = repr(_py(v) if not isinstance(v, np.ndarray) else list(v))
    return s if len(s) <= n else s[:n] + "..."


def _compare_verbatim(ctx, spec, rel, pb, pv, rep, col):
    """Col('*'): a verbatim copy of a source table, compared as a multiset of whole rows (labels in text mapped)."""
    import pandas as pd
    kind = _g(spec, "kind", "parquet")

    def load(p):
        if kind == "parquet":
            return pd.read_parquet(p)
        return pd.read_csv(p, sep="\t" if kind == "tsv" else ",", dtype=str, keep_default_na=False)
    a, b = load(pb), load(pv)
    tm = ctx.text_map if ctx.mode == "invariance" else (lambda s: s)
    ra = sorted(_sort_key(tuple(_canon(x) for x in r)) for r in a.itertuples(index=False))
    rb = sorted(_sort_key(tuple(_canon(tm(x) if isinstance(x, str) else x) for x in r))
                for r in b.itertuples(index=False))
    differs = list(a.columns) != list(b.columns) or ra != rb
    st, rule = decide(ctx, col, differs)
    rep.add(rel, "*", _g(col, "role", "xref"), st, f"{len(a)} vs {len(b)} rows" if differs else "", rule=rule)


# ---------------------------------------------------------------------------------------- array comparison
class ArraySource:
    """An array read block by block along axis 0: an .npy file through explicit reads into fresh buffers (a memory
    map would count every page it touched in the process's resident memory), or an in-memory array (npz member).
    Fortran-ordered and object arrays fall back to np.load with a memory map."""

    def __init__(self, path=None, arr=None):
        self.fh = None
        self.arr = None
        self.mm = None
        if arr is not None:
            self.arr = np.asarray(arr)
            self.shape, self.dtype = self.arr.shape, self.arr.dtype
        else:
            fh = open(path, "rb")
            try:
                ver = np.lib.format.read_magic(fh)
                if ver == (1, 0):
                    shape, fortran, dtype = np.lib.format.read_array_header_1_0(fh)
                elif ver == (2, 0):
                    shape, fortran, dtype = np.lib.format.read_array_header_2_0(fh)
                else:
                    shape, fortran, dtype = np.lib.format._read_array_header(fh, ver)  # noqa: SLF001
            except Exception:
                fh.close()
                raise
            if fortran or dtype.hasobject:
                fh.close()
                self.mm = np.load(path, mmap_mode="r", allow_pickle=False)
                self.arr = self.mm
                self.shape, self.dtype = self.mm.shape, self.mm.dtype
            else:
                self.fh, self.offset = fh, fh.tell()
                self.shape, self.dtype = tuple(shape), np.dtype(dtype)
        self.nrows = self.shape[0] if self.shape else 1
        self.row_shape = tuple(self.shape[1:]) if self.shape else ()
        self.row_elems = int(np.prod(self.row_shape, dtype=np.int64)) if self.row_shape else 1
        self.row_bytes = self.row_elems * self.dtype.itemsize

    def rows(self, i, j):
        """Rows i..j-1 (a new array of shape (j - i,) + row_shape)."""
        if self.arr is not None:
            if not self.shape:
                return np.asarray(self.arr).reshape(1)
            return np.array(self.arr[i:j])
        self.fh.seek(self.offset + i * self.row_bytes)
        a = np.fromfile(self.fh, dtype=self.dtype, count=(j - i) * self.row_elems)
        return a.reshape((j - i,) + self.row_shape)

    def row_part(self, i, c0, c1):
        """Flat elements c0..c1-1 of row i."""
        if self.arr is not None:
            return np.array(np.asarray(self.arr[i]).reshape(-1)[c0:c1]) if self.shape else \
                np.asarray(self.arr).reshape(1)[c0:c1]
        self.fh.seek(self.offset + i * self.row_bytes + c0 * self.dtype.itemsize)
        return np.fromfile(self.fh, dtype=self.dtype, count=c1 - c0)

    def blocks(self, elems=None):
        """(i, j) row ranges of about `elems` elements (at least one row)."""
        step = max(1, (elems or CHUNK) // max(1, self.row_elems))
        for i in range(0, self.nrows, step):
            yield i, min(self.nrows, i + step)

    def close(self):
        if self.fh is not None:
            self.fh.close()
            self.fh = None
        if self.mm is not None:
            _close_memmap(self.mm)
            self.mm = None
        self.arr = None


def scale_source(src):
    """s of contract 1.1 over an ArraySource (80 2.3), exact: pass 1 counts the finite |x| per bin of the top 16 bits
    of the IEEE pattern (order-preserving for non-negative floats); each further pass splits the bin holding rank k
    by the next 16 bits, until the bin holds at most CHUNK values (gathered and partitioned) or a single bit pattern.
    Memory: one block and 65,536 counts."""
    dt = np.dtype(src.dtype)
    if dt not in _BITS:
        vals = [np.asarray(src.rows(i, j), dtype=np.float64).ravel() for i, j in src.blocks()]
        return scale_of(np.concatenate(vals) if vals else np.zeros(0))
    ut = _BITS[dt][0]
    bits = dt.itemsize * 8
    parts = list(_flat_parts(src))

    def finite_bits():
        for get in parts:
            b = np.abs(get())
            yield b[np.isfinite(b)].view(ut)
    n = 0
    shift, prefix, rank = bits - 16, None, None
    while True:
        counts = np.zeros(1 << 16, dtype=np.int64)
        for u in finite_bits():
            if prefix is not None:
                u = u[(u >> ut(shift + 16)) == ut(prefix)]
            else:
                n += u.size
            counts += np.bincount(((u >> ut(shift)) & ut(0xFFFF)).astype(np.int64), minlength=1 << 16)
        if rank is None:
            if n == 0 or counts[0] == n:
                return 1.0
            rank = int(math.ceil(0.99 * n))
        cum = np.cumsum(counts)
        binx = int(np.searchsorted(cum, rank))
        rank -= int(cum[binx - 1]) if binx else 0
        prefix = binx if prefix is None else (prefix << 16) | binx
        if shift == 0:
            s = float(np.array([prefix], dtype=ut).view(dt)[0])
            break
        if counts[binx] <= CHUNK:
            vals = [u[(u >> ut(shift)) == ut(prefix)].view(dt).astype(np.float64) for u in finite_bits()]
            v = np.concatenate(vals)
            s = float(np.partition(v, rank - 1)[rank - 1])
            break
        shift -= 16
    return s if s > 0 else 1.0


def _flat_parts(src):
    """Callables returning the array's elements in flat order, about CHUNK elements each."""
    if src.row_elems <= CHUNK:
        for i, j in src.blocks():
            yield (lambda i=i, j=j: src.rows(i, j).reshape(-1))
    else:
        for i in range(src.nrows):
            for c in range(0, src.row_elems, CHUNK):
                yield (lambda i=i, c=c: src.row_part(i, c, min(src.row_elems, c + CHUNK)))


def _axes_entities(ctx, axes):
    if ctx.entities and all(a in ctx.entities for a in axes):
        return [ctx.entities[a] for a in axes]
    try:
        sch = importlib.import_module("tahoemap.schema")
        ax = getattr(sch, "AXES", {}) or {}
        return [_g(ax.get(a), "entity", "") for a in axes]
    except ImportError:
        return [ctx.entities.get(a, "") for a in axes]


def _tie_groups(rb, rv, n):
    """Groups (index arrays of two or more positions) of an axis of length n: positions sharing a tie_rep in either
    run are one group (the union of both runs' partitions, so both sides are canonicalised alike)."""
    reps = [np.asarray(r, dtype=np.int64) for r in (rb, rv) if r is not None and len(r) == n]
    if not reps or n == 0:
        return []
    if len(reps) == 2 and not np.array_equal(reps[0], reps[1]):
        parent = np.arange(n)

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for r in reps:
            for i in np.nonzero(r != np.arange(n))[0]:
                a, b = find(int(i)), find(int(r[i]))
                if a != b:
                    parent[max(a, b)] = min(a, b)
        roots = np.array([find(i) for i in range(n)], dtype=np.int64)
    else:
        roots = reps[0]
    order = np.argsort(roots, kind="stable")
    sr = roots[order]
    cuts = np.nonzero(np.r_[True, sr[1:] != sr[:-1], True])[0]
    return [order[cuts[k]:cuts[k + 1]] for k in range(len(cuts) - 1) if cuts[k + 1] - cuts[k] > 1]


def _lex_keys(x):
    """np.lexsort keys of the rows of a 2-D array (members, values): lexicographic by value, NaN last; None for an
    object array (sorted in Python)."""
    x = np.asarray(x)
    keys = []
    if x.dtype.kind == "f":
        x = x.astype(np.float64)
        nan = np.isnan(x)
        v = np.where(nan, 0.0, x)
        for k in range(x.shape[1] - 1, -1, -1):
            keys += [v[:, k], nan[:, k]]
        return keys, [nan, v]
    if x.dtype.kind in "iub":
        x = x.astype(np.int64)
        return [x[:, k] for k in range(x.shape[1] - 1, -1, -1)], [x]
    return None, None


def _refine(buckets, chunk):
    """Buckets (index arrays into the members, in order) split and ordered by the values of one chunk
    (members x values): a lexicographic order of whole slices built chunk by chunk."""
    chunk = np.asarray(chunk)
    keys, parts = _lex_keys(chunk) if chunk.shape[1] else ([], [])
    out = []
    for b in buckets:
        if len(b) < 2 or not chunk.shape[1]:
            out.append(b)
            continue
        if keys is None:
            rows = [tuple(_sort_key(v) for v in r) for r in chunk[b].tolist()]
            o = np.array(sorted(range(len(b)), key=lambda t: rows[t]), dtype=np.int64)
            same = np.array([rows[o[t]] == rows[o[t - 1]] for t in range(1, len(o))], dtype=bool)
        else:
            o = np.lexsort([k[b] for k in keys])
            same = np.ones(len(b) - 1, dtype=bool)
            for p in parts:
                sp = p[b][o]
                same &= np.all(sp[1:] == sp[:-1], axis=1)
        bo = b[o]
        cut = np.nonzero(np.r_[True, ~same, True])[0]
        out.extend(bo[cut[k]:cut[k + 1]] for k in range(len(cut) - 1))
    return out


class _ArrayPrep:
    """One run's array canonicalised block by block (80 2.2 steps 4 and 6): key-holding values mapped through
    tie_rep of the run, positions of a tied axis other than 0 reordered by the lexicographic order of their whole
    slices (an order found in one extra block pass that reads only until every group is split), rows of a tied axis 0
    read in that order, multiset values sorted along the last axis."""

    def __init__(self, ctx, side, src, col, groups, keyrep):
        self.ctx, self.side, self.src, self.col = ctx, side, src, col
        self.groups = groups                            # {axis: [index arrays]}
        self.keyrep = keyrep
        self.multiset = bool(_g(col, "multiset", False))
        self.perm = {}
        self.row_perm = None

    def keymap(self, a):
        if self.keyrep is None or a.dtype.kind not in "iu":
            return a
        r = self.keyrep
        v = a.astype(np.int64)
        ok = (v >= 0) & (v < len(r))
        v[ok] = r[v[ok]]
        return v.astype(a.dtype)

    def _axis_perm(self, d):
        """Positions of axis d (>= 1) in canonical order: each group's members ordered by their whole slices."""
        groups = self.groups[d]
        members = np.concatenate(groups)
        buckets = {gi: [np.arange(len(g))] for gi, g in enumerate(groups)}
        offs = np.cumsum([0] + [len(g) for g in groups])
        for i, j in self.src.blocks():
            if all(len(b) < 2 for bl in buckets.values() for b in bl):
                break
            blk = self.keymap(self.src.rows(i, j))
            sub = np.moveaxis(np.take(blk, members, axis=d), d, 0).reshape(len(members), -1)
            for gi in buckets:
                buckets[gi] = _refine(buckets[gi], sub[offs[gi]:offs[gi + 1]])
        perm = np.arange(self.src.shape[d])
        for gi, g in enumerate(groups):
            o = np.concatenate(buckets[gi])
            perm[g] = g[o]
        return perm

    def prepare(self):
        for d in sorted(self.groups):
            if d >= 1:
                self.perm[d] = self._axis_perm(d)
        if 0 in self.groups:
            self.row_perm = np.arange(self.src.nrows)
            for g in self.groups[0]:
                self.row_perm[g] = g[self._row_order(g)]

    def _row_order(self, g):
        """Members of a tie group of axis 0 ordered by their whole canonical rows, refined chunk by chunk (at most
        CHUNK elements read at a time; rows that need an axis permutation or a multiset sort are canonicalised
        whole, one at a time)."""
        step = max(1, CHUNK // len(g))
        buckets = [np.arange(len(g))]
        for c in range(0, self.src.row_elems, step):
            if all(len(b) < 2 for b in buckets):
                break
            c1 = min(self.src.row_elems, c + step)
            if self.perm or self.multiset:
                part = np.stack([self.canon_rows(int(i), int(i) + 1).reshape(-1)[c:c1] for i in g])
            else:
                part = np.stack([self.keymap(self.src.row_part(int(i), c, c1)) for i in g])
            buckets = _refine(buckets, part)
        return np.concatenate(buckets)

    def canon_rows(self, i, j):
        """Rows i..j-1 keymapped, with the axis permutations applied and multisets sorted (no row reordering)."""
        a = self.keymap(self.src.rows(i, j))
        for d, p in self.perm.items():
            a = np.take(a, p, axis=d)
        if self.multiset and a.ndim >= 2:
            a = np.sort(a, axis=-1)
        return a

    def block(self, i, j):
        """Canonical rows i..j-1: tied rows replaced by the rows the canonical order puts there."""
        a = self.canon_rows(i, j)
        if self.row_perm is not None:
            moved = np.nonzero(self.row_perm[i:j] != np.arange(i, j))[0]
            if len(moved):
                a = np.array(a)
                for k in moved:
                    src_i = int(self.row_perm[i + k])
                    a[k] = self.canon_rows(src_i, src_i + 1)[0]
        return a


def compare_array(ctx, spec, rel, src_b, src_v, rep, name=None):
    """An array unit compared block by block along axis 0 (blocks of about CHUNK elements: the float comparison
    makes about eight float64 temporaries of a block): ties canonicalised per block (_ArrayPrep), key-holding
    values (role key / key_ref with an entity) mapped through tie_rep and, for multiset Cols, sorted along the last
    axis (contract 5.6.2 step 4)."""
    if not isinstance(src_b, ArraySource):
        src_b, src_v = ArraySource(arr=src_b), ArraySource(arr=src_v)
    col = (_g(spec, "columns", ()) or (Col(name or "values", str(src_b.dtype), "value"),))[0]
    unit = name or "values"
    role = _g(col, "role", "")
    if src_b.shape != src_v.shape:
        st, rule = decide(ctx, col, True)
        rep.add(rel, unit, role, st if st != "SAME" else "DIFF", f"shape {src_b.shape} vs {src_v.shape}")
        return
    axes = list(_g(spec, "axes", ()) or ())
    ent = _g(col, "entity", "")
    keyed = role in ("key", "key_ref") and bool(ent) and src_b.dtype.kind in "iu"
    try:
        groups = {}
        for d, e in enumerate(_axes_entities(ctx, axes) if axes else []):
            if not e or d >= len(src_b.shape):
                continue
            rb, rv = ctx.rep("base", e), ctx.rep("var", e)
            if (rb is None or len(rb) != src_b.shape[d]) and (rv is None or len(rv) != src_b.shape[d]):
                continue
            g = _tie_groups(rb, rv, src_b.shape[d])
            if g:
                groups[d] = g
        kb = ctx.rep("base", ent) if keyed else None
        kv = ctx.rep("var", ent) if keyed else None
    except LookupError as e:
        rep.add(rel, unit, role, "NOT_COMPARED", str(e))
        return
    pb, pv = _ArrayPrep(ctx, "base", src_b, col, groups, kb), _ArrayPrep(ctx, "var", src_v, col, groups, kv)
    pb.prepare()
    pv.prepare()
    lf = _g(col, "label_field", "")
    is_float = src_b.dtype.kind == "f" and src_v.dtype.kind == "f"
    s = scale_source(src_b) if is_float else None
    f16 = src_b.dtype == np.float16
    bad_n, mr, nbit, total = 0, 0.0, 0, 0
    first = []
    simple = not groups and not keyed and not pb.multiset and not (lf and ctx.mode == "invariance")
    if simple:
        pieces = zip(_flat_parts(src_b), _flat_parts(src_v))
        it = ((gb(), gv()) for gb, gv in pieces)
    else:
        it = ((pb.block(i, j).reshape(-1), pv.block(i, j).reshape(-1)) for i, j in src_b.blocks())
    for fb, fv in it:
        if lf and ctx.mode == "invariance":
            fv = np.asarray(map_labels(ctx, "var", col, fv))
        if is_float:
            bad, r, nb_ = float_compare(fb, fv, s, f16=f16)
            mr = max(mr, r)
        else:
            eq = np.asarray(fb == fv, dtype=bool).reshape(-1)
            bad, nb_ = ~eq, int(np.sum(eq))
        n_bad = int(bad.sum())
        if n_bad and len(first) < FIRST:
            first += [(total + int(j), _py(fb[j]), _py(fv[j])) for j in np.nonzero(bad)[0][:FIRST - len(first)]]
        bad_n += n_bad
        nbit += nb_
        total += fb.size
        del bad
    differs = bad_n > 0
    detail = f"{bad_n} of {total} values differ; first (flat index, base, variant): {first}" if differs else ""
    if groups:
        detail = (detail + "; " if detail else "") + "tie groups by axis: " + ", ".join(
            f"{axes[d]} {len(g)} groups of {sum(len(x) for x in g)} positions" for d, g in sorted(groups.items()))
    st, rule = decide(ctx, col, differs)
    if role in FLAG_ROLES and differs:
        rep.flag_units_changed += 1
    rep.add(rel, unit, role, st, detail, mr, nbit, rule)


def _close_memmap(a):
    try:
        from tahoemap.common import close_memmap
        close_memmap(a)
        return
    except (ImportError, AttributeError, TypeError):
        pass
    mm = getattr(a, "_mmap", None)
    if mm is not None:
        try:
            mm.close()
        except (BufferError, ValueError):
            pass


# ----------------------------------------------------------------------------------------- JSON comparison
def flatten_json(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        if not obj and prefix:
            out[prefix] = {}
        for k, v in obj.items():
            out.update(flatten_json(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        if not obj and prefix:
            out[prefix] = []
        for i, v in enumerate(obj):
            out.update(flatten_json(v, f"{prefix}.{i}" if prefix else str(i)))
    else:
        out[prefix] = obj
    return out


def _json_col(cols, path):
    best = None
    segs = path.split(".")
    for c in cols:
        pat = _g(c, "name", "").split(".")
        if len(pat) != len(segs) and not (pat and pat[-1] == "**"):
            continue
        if all(p == "*" or p == s or fnmatch.fnmatchcase(s, p) for p, s in zip(pat, segs)):
            n = sum(1 for p in pat if "*" in p)
            if best is None or n < best[0]:
                best = (n, c)
    return best[1] if best else None


def _map_json_path(ctx, col, path):
    """'*' segments of a label column's pattern mapped variant -> base (labels used as JSON keys)."""
    lf = _g(col, "label_field", "")
    if not lf or ctx.mode != "invariance":
        return path
    inv = ctx.inv.get((_g(col, "entity", ""), lf), {})
    pat = _g(col, "name", "").split(".")
    segs = path.split(".")
    return ".".join(inv.get(s, s) if p == "*" else s for p, s in zip(pat, segs))


PLATE_OPTION_KEYS = ("exclude_plates", "unreliable_plates")    # options whose values are plate labels (xref--8)


def _plate_option_value(ctx, path, val):
    """The variant's value of a JSON key that holds an option naming plates (`--exclude-plates` or its legacy
    alias: a comma-separated string or a list, in run_options.json, a stamp's options or the record a stage returned),
    each plate label mapped variant -> base through the plate map (request xref--8: K:options gives the variant the
    variant's label of the base's plate)."""
    segs = [x for x in path.split(".") if not x.isdigit()]
    inv = ctx.inv.get(("plate", "plate_label")) if ctx.mode == "invariance" else None
    if not inv or not segs or segs[-1] not in PLATE_OPTION_KEYS:
        return val
    if isinstance(val, str):
        return ",".join(p.replace(p.strip(), inv.get(p.strip(), p.strip())) if p.strip() else p
                        for p in val.split(","))
    if isinstance(val, list):
        return [inv.get(x, x) if isinstance(x, str) else x for x in val]
    return val


def _rows_follow(ctx, rep, rel, keys):
    """A stage stamp's differing keys that are all row counts `info.rows.<file>` of files of the stage whose `rows`
    unit this report already gives RULE or XREF_LABEL: (status, rule) for the stamp unit (a count follows the rows
    it counts; request xref--8); None when any differing key is another key or counts rows compared otherwise."""
    if ctx.mode != "invariance" or not keys or not (rel.startswith("stages/") and rel.count("/") == 1):
        return None
    stage = os.path.splitext(rel.split("/", 1)[1])[0]
    folder = STAGE_DIRS.get(stage, stage)
    rows = {os.path.splitext(u.file)[0]: u for u in rep.units if u.unit == "rows"}
    found = []
    for k in keys:
        if not k.startswith("info.rows.") or k.count(".") != 2:
            return None
        name = os.path.splitext(k.split(".", 2)[2])[0]
        u = rows.get(f"{folder}/{name}")
        if u is None or u.status not in ("RULE", "XREF_LABEL"):
            return None
        found.append(u)
    st = "RULE" if any(u.status == "RULE" for u in found) else "XREF_LABEL"
    return st, "; ".join(f"rows of {u.file}" + (f": {u.rule}" if u.rule else "") for u in found)


def compare_json_obj(ctx, spec, rel, ob, ov, rep):
    cols = list(_g(spec, "columns", ()) or ())
    fb, fv = flatten_json(ob), flatten_json(ov)
    groups = {}
    extra = []
    for side, flat in (("base", fb), ("var", fv)):
        for path, val in flat.items():
            c = _json_col(cols, path)
            if c is None:
                extra.append((side, path))
                continue
            mp = _map_json_path(ctx, c, path) if side == "var" else path
            if side == "var" and _g(c, "label_field", "") and ctx.mode == "invariance":
                val = map_labels(ctx, "var", c, np.array([val], dtype=object))[0]
            elif side == "var":
                val = _plate_option_value(ctx, path, val)
            groups.setdefault(_g(c, "name"), (c, {}, {}))[1 if side == "base" else 2][mp] = val
    for side, path in extra[:FIRST]:
        rep.add(rel, path, "", "EXTRA", f"JSON key not declared (in the {side} run)")
    if len(extra) > FIRST:
        rep.add(rel, "...", "", "EXTRA", f"{len(extra) - FIRST} more undeclared JSON keys")
    for name, (c, vb, vv) in groups.items():
        keys = sorted(set(vb) | set(vv))
        bad = []
        mr = 0.0
        nbit = 0
        s = scale_of([v for v in vb.values() if isinstance(v, (int, float)) and not isinstance(v, bool)] or [1.0])
        for k in keys:
            if k not in vb or k not in vv:
                bad.append((k, vb.get(k, "<missing>"), vv.get(k, "<missing>")))
                continue
            x, y = vb[k], vv[k]
            if isinstance(x, float) or isinstance(y, float):
                if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) \
                        and not isinstance(y, bool):
                    m, r, nb_ = float_compare(np.array([x], float), np.array([y], float), s,
                                              f16=_g(c, "dtype", "") == "float16")
                    mr = max(mr, r)
                    nbit += nb_
                    if m.any():
                        bad.append((k, x, y))
                    continue
            if _canon(x) != _canon(y):
                bad.append((k, x, y))
            else:
                nbit += 1
        st, rule = decide(ctx, c, bool(bad))
        if st == "DIFF":
            follow = _rows_follow(ctx, rep, rel, [k for k, _x, _y in bad])
            if follow:
                st, rule = follow
        if _g(c, "role", "") in FLAG_ROLES and bad:
            rep.flag_units_changed += 1
        detail = (f"{len(bad)} of {len(keys)} keys differ; first: " +
                  "; ".join(f"{k}: {_short(x)} vs {_short(y)}" for k, x, y in bad[:FIRST])) if bad else ""
        rep.add(rel, name, _g(c, "role", ""), st, detail, mr, nbit, rule)


def _read_json(path):
    try:
        from tahoemap.common import read_json
        return read_json(path)
    except (ImportError, AttributeError):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)


# ----------------------------------------------------------------------------------------- text comparison
_TM_ELEM = r"<(?P<tag>[a-zA-Z0-9]+)\b[^>]*\bclass=\"[^\"]*\b{cls}\b[^\"]*\"[^>]*>.*?</(?P=tag)>"


def _md_columns(text, prefix, action):
    """Markdown table columns whose header starts with prefix: removed (action 'drop') or cut out and returned. A
    table all of whose columns are cut is removed whole (no empty '||' lines: a cross-reference table with rows in
    one run and none in the other leaves no trace; amend-r6)."""
    lines = text.split("\n")
    out, spans = [], []
    drop = None
    whole = False
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("|"):
            cells = ln.strip().strip("|").split("|")
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if drop is None and re.match(r"^\s*\|?\s*:?-{2,}", nxt or ""):
                idx = [j for j, c in enumerate(cells) if c.strip().startswith(prefix)]
                drop = idx if idx else []
                whole = bool(idx) and len(idx) == len(cells)
            if drop:
                spans.extend(cells[j] for j in drop if j < len(cells))
                if whole:
                    continue
                cells = [c for j, c in enumerate(cells) if j not in drop]
                ln = "|" + "|".join(cells) + "|"
        else:
            drop = None
            whole = False
        out.append(ln)
    return "\n".join(out), spans


def _cut(text, regexes, md_line_prefix, html_cls, md_col_prefix):
    """(text with the marked spans replaced by a placeholder, [spans])."""
    spans = []

    def rm(mm):
        spans.append(mm.group(0))
        return "\x00"
    for rx in regexes:
        text = re.sub(rx, rm, text)
    if html_cls:
        text = re.sub(_TM_ELEM.format(cls=re.escape(html_cls)), rm, text, flags=re.S)
    if md_line_prefix:
        text = re.sub(r"(?m)^" + re.escape(md_line_prefix) + r".*$", rm, text)
    if md_col_prefix:
        text, cols = _md_columns(text, md_col_prefix, "cut")
        spans.extend(cols)
    return text, spans


def _drop_cut_lines(text):
    """text without the lines a cut left empty (the placeholder alone) and with each run of blank lines as one blank
    line (inert mode: the console texts of request surfaces-base--3)."""
    out = []
    for ln in text.split("\n"):
        if ln.strip() == "\x00" or (not ln.strip() and out and not out[-1].strip()):
            continue
        out.append(ln)
    return "\n".join(out)


def numbers_equal(a, b):
    """Two printed numbers equal within one unit of the last printed digit (of the mantissa in e-notation)."""
    def parse(s):
        t = s.replace(",", "") if re.match(r"^[-+]?\d{1,3}(,\d{3})+(\.\d*)?$", s) else s.replace(",", ".")
        mant, _, ex = t.lower().partition("e")
        dec = len(mant.split(".")[1]) if "." in mant else 0
        e = int(ex) if ex else 0
        return float(t), 10.0 ** (e - dec)
    try:
        x, ux = parse(a)
        y, uy = parse(b)
    except (ValueError, OverflowError):     # OverflowError: digits of a hex digest read as e-notation ("3e8471")
        return a == b
    return abs(x - y) <= max(ux, uy) * (1 + 1e-9)


def text_lines_compare(ta, tb, rule):
    """[(line number, base line, variant line)] of the lines that differ by the rule ('exact' / 'labels_mapped')."""
    la, lb = ta.split("\n"), tb.split("\n")
    bad = []
    for i in range(max(len(la), len(lb))):
        x = la[i] if i < len(la) else None
        y = lb[i] if i < len(lb) else None
        if x == y:
            continue
        if x is None or y is None or rule == "exact":
            bad.append((i + 1, x, y))
            continue
        nx, ny = NUMBER.findall(x), NUMBER.findall(y)
        if NUMBER.sub("#", x) != NUMBER.sub("#", y) or len(nx) != len(ny) or \
                not all(numbers_equal(p, q) for p, q in zip(nx, ny)):
            bad.append((i + 1, x, y))
    return bad


def _md_tables(lines):
    """[(header index, header cells, [row indexes])] of the Markdown tables of a text's lines (a '|' line followed by
    a separator line, then its '|' rows)."""
    res, i = [], 0
    while i < len(lines):
        ln = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if ln.lstrip().startswith("|") and re.match(r"^\s*\|?\s*:?-{2,}", nxt or ""):
            head = [c.strip() for c in ln.strip().strip("|").split("|")]
            rows, j = [], i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append(j)
                j += 1
            res.append((i, head, rows))
            i = j
        else:
            i += 1
    return res


def _cells(line):
    return line.strip().strip("|").split("|")


def _join_cells(cells):
    return "|" + "|".join(cells) + "|"


def _map_token_ids(text, inv):
    """Token ids are labels of the gene entity (variant P permutes them; request vault--1 (b)): the values of the
    Markdown table columns headed token_id and of the lines 'token_id: <n>' mapped variant -> base."""
    if not inv or "token_id" not in text:
        return text

    def tok(v):
        s = v.strip()
        if not re.fullmatch(r"\d+", s):
            return v
        return v.replace(s, str(inv.get(int(s), s)))
    text = re.sub(r"(?m)^(token_id: *)(\d+)(\s*)$", lambda m: m.group(1) + tok(m.group(2)) + m.group(3), text)
    lines = text.split("\n")
    for _h, head, rows in _md_tables(lines):
        idx = [k for k, c in enumerate(head) if c in TOKEN_ID_HEADS]
        if not idx:
            continue
        for j in rows:
            cells = _cells(lines[j])
            for k in idx:
                if k < len(cells):
                    cells[k] = tok(cells[k])
            lines[j] = _join_cells(cells)
    return "\n".join(lines)


def _tie_rows(text, order_heads=()):
    """Request vault--1 (c), the text form of 5.6.2 step 6: in a Markdown table with a column headed
    gene_key_tie_group, consecutive rows sharing one non-negative value of it (and in a table with a `note` column,
    consecutive rows whose note is one tie-group note [[T<col>]]) are compared as a multiset: their col cells
    replaced by the group and the rows sorted (inside a gene_key tie group the col of each token follows token_id).
    Request lookups--6 (3): the cells of the columns headed by an order-role column (`order_heads`: rank, rank_ba,
    member_order, component_gene_rank, ...; also with the 'Xref ' prefix) are replaced by the group too (5.5: a tie
    group relaxes only its order columns; a stored order follows col inside the group)."""
    if "|" not in text:
        return text
    lines = text.split("\n")
    oh = set(order_heads or ())
    for _h, head, rows in _md_tables(lines):
        gi = next((k for k, c in enumerate(head) if c in TIE_GROUP_HEADS), None)
        ni = next((k for k, c in enumerate(head) if c == "note"), None) if gi is None else None
        cis = [k for k, c in enumerate(head) if c in TIE_COL_HEADS or c in oh
               or (c.startswith("Xref ") and c[len("Xref "):] in oh)]
        if gi is None and ni is None:
            continue

        def key_of(cells):
            k = gi if gi is not None else ni
            if k >= len(cells):
                return None
            v = cells[k].strip()
            if gi is not None:
                return f"tie group {v}" if re.fullmatch(r"\d+", v) else None
            m = TIE_NOTE.match(v)
            return m.group(1) if m else None
        run, run_key = [], None

        def flush():
            if len(run) > 1 or (run and run_key is not None):
                new = []
                for j in run:
                    cells = _cells(lines[j])
                    for k in cis:
                        if k < len(cells):
                            cells[k] = f" <{run_key}> "
                    new.append(_join_cells(cells))
                for j, t in zip(run, sorted(new)):
                    lines[j] = t
        for j in rows:
            k = key_of(_cells(lines[j]))
            if k is not None and k == run_key:
                run.append(j)
                continue
            if run:
                flush()
            run, run_key = ([j], k) if k is not None else ([], None)
        if run:
            flush()
    return "\n".join(lines)


FLAG_LEGEND_LINE = re.compile(r"^\s*Flags: (?P<id>[A-Za-z0-9_]+): ")


def _cut_flag_ids(text, ids):
    """Request lookups--6 (1): (text, removed) with the flag ids of `ids` removed from every cell of a Markdown table
    column headed 'Flags' or 'Flags <name>' (the other ids of the cell kept, '; '-joined) and from every line
    starting 'Flags:' (a legend line 'Flags: <id>: ...' of such an id removed whole; a list line 'Flags: a; b' keeps
    its other ids, and goes when none is left). removed: [(where, ids)] in text order."""
    if not ids or "Flags" not in text:
        return text, []
    lines = text.split("\n")
    removed = []
    for _h, head, rows in _md_tables(lines):
        idx = [k for k, c in enumerate(head) if c == "Flags" or c.startswith("Flags ")]
        for j in rows if idx else ():
            cells = _cells(lines[j])
            hit = False
            for k in idx:
                if k >= len(cells):
                    continue
                c = cells[k]
                parts = [x.strip() for x in re.split(r"[;,]", c) if x.strip()]
                gone = [x for x in parts if x in ids]
                if gone:
                    lead, trail = c[:len(c) - len(c.lstrip())], c[len(c.rstrip()):]
                    cells[k] = lead + "; ".join(x for x in parts if x not in ids) + trail
                    removed.append(("cell", tuple(gone)))
                    hit = True
            if hit:
                lines[j] = _join_cells(cells)
    out = []
    for ln in lines:
        body = ln.lstrip()
        if body.startswith("Flags:"):
            m = FLAG_LEGEND_LINE.match(ln)
            if m:
                if m.group("id") in ids:
                    removed.append(("legend", (m.group("id"),)))
                    continue
            else:
                parts = [x.strip() for x in body[len("Flags:"):].split(";") if x.strip()]
                gone = [x for x in parts if x in ids]
                if gone:
                    removed.append(("line", tuple(gone)))
                    keep = [x for x in parts if x not in ids]
                    if not keep:
                        continue
                    ln = ln[:len(ln) - len(body)] + "Flags: " + "; ".join(keep)
        out.append(ln)
    return "\n".join(out), removed


def _squeeze_blank(text):
    """text with each run of blank lines as one blank line."""
    out = []
    for ln in text.split("\n"):
        if not ln.strip() and out and not out[-1].strip():
            continue
        out.append(ln)
    return "\n".join(out)


def _tie_text(text, m):
    """Whole-token labels of tied tokens replaced by their group marker (request tables--4)."""
    if not m:
        return text
    rx = _trie_regex(sorted(m, key=len, reverse=True))
    return rx.sub(lambda mm: m.get(mm.group(0), mm.group(0)), text)


def compare_text(base, var, relabel=None, text_rule="labels_mapped", flag_text_marks=(), xref_text_marks=(),
                 option_text_marks=(), variant="", mode="same", *, name="", flag_marks=(), xref_marks=(),
                 option_marks=(), text_label_rules=(), is_path=None, kind="md", outs=None):
    """One text pair (paths, or the texts themselves) compared by its rule and marks (contract 5.6.4); console text
    of the dossier and look-ups uses it with name = the command. relabel: the variant's relabel map (or None).
    outs: (base OUT, variant OUT) of the runs the texts were printed from (request lookups--6 (4)): the context reads
    their key tables, so the labels of tied tokens map to their group (request tables--4); without it no OUT is read.
    The flag registry's sources are read in both cases (the xref-source flag ids of request lookups--6 (1))."""
    flag_marks = tuple(flag_text_marks) + tuple(flag_marks)
    xref_marks = tuple(xref_text_marks) + tuple(xref_marks)
    option_marks = tuple(option_text_marks) + tuple(option_marks)
    if outs:
        ctx = Ctx(str(outs[0]), str(outs[1]), mode or "same", relabel, variant, None, {}, {}, None)
    else:
        ctx = Ctx("", "", mode or "same", relabel, variant, [], {}, {}, None, flag_sources=_flag_sources(None))
    if is_path is None:
        is_path = os.path.exists(base) and os.path.exists(var) if len(base) < 4096 and len(var) < 4096 else False
    if is_path:
        with open(base, encoding="utf-8", errors="replace") as fh:
            ta = fh.read()
        with open(var, encoding="utf-8", errors="replace") as fh:
            tb = fh.read()
        name = name or os.path.basename(base)
    else:
        ta, tb = base, var
    rep = Report()
    _text_units(ctx, rep, name or "text", ta, tb, text_rule, tuple(flag_marks), tuple(xref_marks),
                tuple(option_marks), tuple(text_label_rules), kind)
    return rep


def _text_units(ctx, rep, rel, ta, tb, rule, flag_marks, xref_marks, option_marks, label_rules, kind):
    if rule not in ("exact", "labels_mapped"):
        rep.add(rel, "text", "text", "NOT_COMPARED", f"text rule {rule or 'none'!r} has no comparison")
        return
    md = kind in ("md", "txt", "console")
    if ctx.mode == "invariance" and ctx.v0 in ("R", "X", "N", "K") and md:       # request lookups--6 (1)
        xids = ctx.xref_flag_ids()
        ta, ra = _cut_flag_ids(ta, xids)
        tb, rb = _cut_flag_ids(tb, xids)
        if ra or rb:            # a legend block of such ids alone leaves its blank separator line: runs as one
            ta, tb = _squeeze_blank(ta), _squeeze_blank(tb)
        if ra != rb:
            st = "XREF_LABEL" if ctx.v0 in ("R", "X") else "RULE"
            ids = sorted({x for _w, g in ra + rb for x in g})
            diff = [(i, x, y) for i, (x, y) in enumerate(zip(ra, rb)) if x != y][:FIRST]
            rep.add(rel, "xref flag ids", "flag", st, f"{len(ra)} vs {len(rb)} cells / lines with ids of flags "
                    f"from cross-references; first differing: {diff}",
                    rule=("flag ids " + ", ".join(ids)) if st == "RULE" else "")
        elif ra:
            rep.add(rel, "xref flag ids", "flag", "SAME", "")
    if ctx.mode == "invariance":
        tb = ctx.text_map(tb)
        if rule == "labels_mapped":                     # requests tables--2, tables--4
            ta, tb = ctx.norm_runs(ta), ctx.norm_runs(tb)
            ta, tb = _tie_text(ta, ctx.tie_labels("base", "text")), _tie_text(tb, ctx.tie_labels("var", "text"))
            if md:                                      # request vault--1 (b), (c); lookups--6 (3)
                tb = _map_token_ids(tb, ctx.inv.get(("gene", "token_id")))
                oh = ctx.order_heads()
                ta, tb = _tie_rows(ta, oh), _tie_rows(tb, oh)
    if ctx.mode == "inert":
        fm = list(flag_marks) + ([README_FLAG_MARK] if md else [])
        ta, _ = _cut(ta, fm, "Flags:" if md else "", "tm-flag" if kind == "html" else "", "Flags" if md else "")
        tb, _ = _cut(tb, fm, "Flags:" if md else "", "tm-flag" if kind == "html" else "", "Flags" if md else "")
        if md:      # a Flags: line or paragraph on one side only is the flag change itself
            ta, tb = _drop_cut_lines(ta), _drop_cut_lines(tb)
    if ctx.mode == "invariance" and ctx.v0 in ("R", "X", "N", "K"):
        ta, xa = _cut(ta, xref_marks, "Cross-reference:" if md else "", "tm-xref" if kind == "html" else "",
                      "Xref" if md else "")
        tb, xb = _cut(tb, xref_marks, "Cross-reference:" if md else "", "tm-xref" if kind == "html" else "",
                      "Xref" if md else "")
        if xa != xb:
            st = "XREF_LABEL" if ctx.v0 in ("R", "X") else ("RULE" if label_rules else "DIFF")
            diff = [(i, x, y) for i, (x, y) in enumerate(zip(xa, xb)) if x != y][:FIRST]
            rep.add(rel, "xref spans", "xref", st, f"{len(xa)} vs {len(xb)} spans; first differing: {diff}",
                    rule="+".join(label_rules) if st == "RULE" else "")
        elif xa:
            rep.add(rel, "xref spans", "xref", "SAME", "")
    by_design = (ctx.mode == "invariance" and ctx.v0 == "D") or (ctx.mode == "inert" and ctx.variant == "min_cells")
    if by_design:
        ta, oa = _cut(ta, option_marks, "Vehicle:" if md else "", "tm-option" if kind == "html" else "", "")
        tb, ob = _cut(tb, option_marks, "Vehicle:" if md else "", "tm-option" if kind == "html" else "", "")
        if oa != ob:
            rep.add(rel, "option spans", "option_record", "OPTION", f"{len(oa)} vs {len(ob)} option spans differ")
        elif oa:
            rep.add(rel, "option spans", "option_record", "SAME", "")
    bad = text_lines_compare(ta, tb, rule)
    detail = ""
    if bad:
        detail = f"{len(bad)} lines differ; first: " + "; ".join(
            f"line {i}: {_short(x, 80)} vs {_short(y, 80)}" for i, x, y in bad[:FIRST])
    rep.add(rel, "text", "text", "DIFF" if bad else "SAME", detail)


def _compare_canvas(ctx, spec, rel, pb, pv, rep):
    ob, ov = _read_json(pb), _read_json(pv)
    lm = ctx.mode == "invariance" and _g(spec, "text_rule", "labels_mapped") == "labels_mapped"

    def norm(side, s):
        """Node and edge texts as labels_mapped text (request vault--1 (d)): the variant's labels mapped, ';' runs
        of symbols sorted (norm_runs), the labels of tied tokens replaced by their group (tie labels)."""
        if ctx.mode != "invariance":
            return s
        if side == "var":
            s = ctx.text_map(s)
        if lm:
            s = _tie_text(ctx.norm_runs(s), ctx.tie_labels(side, "text"))
        return s

    def nodes(o, mapped):
        side = "var" if mapped else "base"
        return sorted(_sort_key((n.get("id"), norm(side, str(n.get("text", ""))), n.get("type")))
                      for n in o.get("nodes") or [])

    def edges(o, mapped):
        side = "var" if mapped else "base"
        return sorted(_sort_key((e.get("fromNode"), e.get("toNode"), norm(side, str(e.get("label", ""))))) for e in
                      o.get("edges") or [])
    col = Col("canvas", "json", "text")
    for what, fn in (("nodes", nodes), ("edges", edges)):
        a, b = fn(ob, False), fn(ov, True)
        st, rule = decide(ctx, col, a != b)
        rep.add(rel, what, "text", st, f"{len(a)} vs {len(b)}; multisets differ" if a != b else "", rule=rule)


# --------------------------------------------------------------------------------------------- the driver
def _converted_stages():
    try:
        common = importlib.import_module("tahoemap.common")
    except ImportError:
        return []
    fn = getattr(common, "is_converted", None)
    if fn is None:
        return []
    return [s for s in getattr(common, "STAGES", list(STAGE_DIRS)) if _safe(fn, s)]


def _safe(fn, *a):
    try:
        return bool(fn(*a))
    except Exception:                                   # noqa: BLE001
        return False


def _stage_dirs():
    try:
        return dict(importlib.import_module("tahoemap.common").STAGE_DIRS)
    except (ImportError, AttributeError):
        return dict(STAGE_DIRS)


def _when_on(opts, when):
    if not when:
        return True
    neg = when.startswith("!")
    v = bool(opts.get(when.lstrip("!")))
    return not v if neg else v


def compare(base_out, var_out, mode, relabel=None, stages=None, variant="", *, specs=None, inner_specs=None,
            entities=None, tie_rep=None, flag_sources=None, gene_labels=None):
    """Report of every unit of the given stages (default: every converted stage present in either run).
    flag_sources: {flag id: (source, part)} for toy outputs (default: the flag registry for real outputs);
    gene_labels: callable(out) -> [(col, label)] of a toy output's gene tokens (real outputs: their key table)."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    t0 = time.time()
    ctx = Ctx(base_out, var_out, mode, relabel, variant, specs, inner_specs, entities, tie_rep, flag_sources,
              gene_labels)
    rep = Report()
    dirs = _stage_dirs()
    requested = list(stages) if stages else None
    if specs is None:
        conv = _converted_stages()
        present = [s for s in dirs if os.path.isdir(os.path.join(base_out, dirs[s])) or
                   os.path.isdir(os.path.join(var_out, dirs[s]))]
        if stages is None:
            stages = [s for s in present if s in conv]
        rep.legacy_stages = [s for s in present if s not in conv and s in (requested or present)]
        stages = [s for s in stages if s in conv]
        if variant == "X":                              # numeric stages only, given or default (80 2.4; review H7)
            num = numeric_stages()
            rep.schema_only = [s for s in stages if s not in num]
            stages = [s for s in stages if s in num]
        if not stages:
            rep.seconds = time.time() - t0
            return rep
        try:
            all_specs = _load_specs(ctx)
        except ImportError as e:
            rep.add("-", "schema", "", "NOT_COMPARED", f"contract module missing: {e}")
            return rep
    else:
        all_specs = list(specs)
        if stages is None:
            stages = sorted({_g(s, "stage") for s in all_specs})
        if variant == "X":
            num = numeric_stages()
            rep.schema_only = [s for s in stages if s and s not in num]
            stages = [s for s in stages if not s or s in num]
    _compare_tree(ctx, rep, base_out, var_out, all_specs, stages, dirs)
    rep.seconds = time.time() - t0
    rep.peak_mb = _peak_mb()
    return rep


def _set_count(a):
    """Positions of a flag unit holding a set value: non-zero, true or a non-empty text or list; null and NaN are
    unset."""
    a = np.asarray(a)
    if a.dtype.kind == "b":
        return int(np.count_nonzero(a))
    if a.dtype.kind == "f":
        return int(np.count_nonzero((a != 0) & ~np.isnan(a)))
    if a.dtype.kind in "iu":
        return int(np.count_nonzero(a))
    n = 0
    for v, na in zip(a.reshape(-1), _isna(a.reshape(-1))):
        if na or v is False or v is None:
            continue
        if isinstance(v, (int, float, np.integer, np.floating)) and v == 0:
            continue
        if isinstance(v, (str, bytes, list, tuple, dict, np.ndarray)) and len(v) == 0:
            continue
        n += 1
    return n


def flag_units_set(out, stages=None, *, specs=None):
    """[(file, unit, n_set)] of the flag units of one run that hold a set value (test_inert: whether the blank flag
    layer must change the run; 80 6 step 3, review H12), read through the FileSpecs of the given stages (default:
    every converted stage present). A unit of role flag or flag_tally counts its set positions (_set_count); a flag
    record table (columns of roles key and flag_record only) counts its rows."""
    dirs = _stage_dirs()
    if specs is None:
        conv = _converted_stages()
        if stages is None:
            stages = [s for s in dirs if s in conv and os.path.isdir(os.path.join(out, dirs[s]))]
        stages = [s for s in stages if s in conv]
        all_specs = _load_specs(Ctx(out, out, "inert", None, "", None, None, None, None))
    else:
        all_specs = list(specs)
        stages = sorted({_g(s, "stage") for s in all_specs}) if stages is None else list(stages)
    stages = [s for s in stages if s]
    if not stages:
        return []
    sp = Specs(all_specs)
    folders = _stage_folders(all_specs, stages, dirs)
    files = set()
    for f in folders:
        files.update(_walk(out, f))
    if specs is not None and not any(folders):
        files = set(_walk(out, ""))
    found = []
    for rel in sorted(files):
        spec, _mm = sp.match(rel)
        if spec is None or _g(spec, "stage") not in stages:
            continue
        cols = list(_g(spec, "columns", ()) or ())
        fcols = [c for c in cols if _g(c, "role", "") in ("flag", "flag_tally", "flag_record")]
        roles = {_g(c, "role", "") for c in cols}
        kind = _g(spec, "kind", "")
        p = os.path.join(out, *rel.split("/"))
        if kind in ("parquet", "csv", "tsv"):
            if cols and roles <= {"key", "flag_record"} and (fcols or rel.endswith("_record.parquet")):
                if kind == "parquet":
                    import pyarrow.parquet as pq
                    n = pq.ParquetFile(p).metadata.num_rows
                else:
                    first = _g(cols[0], "name")
                    n = len(_read_columns(p, kind, [first], {first: cols[0]})[first])
                if n:
                    found.append((rel, "rows", int(n)))
                continue
            present = set(_table_columns(p, kind))
            for c in fcols:
                name = _g(c, "name")
                if name in present:
                    n = _set_count(_read_columns(p, kind, [name], {name: c})[name])
                    if n:
                        found.append((rel, name, n))
        elif kind == "npy" and fcols:
            src = ArraySource(p)
            try:
                n = sum(_set_count(src.rows(i, j)) for i, j in src.blocks())
            finally:
                src.close()
            if n:
                found.append((rel, _g(fcols[0], "name"), n))
        elif kind == "npz" and fcols:
            with np.load(p, allow_pickle=False) as z:
                for c in fcols:
                    if _g(c, "name") in z.files:
                        n = _set_count(z[_g(c, "name")])
                        if n:
                            found.append((rel, _g(c, "name"), n))
        elif kind == "json" and fcols:
            for path, v in flatten_json(_read_json(p)).items():
                c = _json_col(cols, path)
                if c is not None and c in fcols and _set_count(np.array([v], dtype=object)):
                    found.append((rel, path, 1))
    return found


def numeric_stages():
    """common.NUMERIC_STAGES (build .. comparisons), the stages variant X compares."""
    try:
        return list(importlib.import_module("tahoemap.common").NUMERIC_STAGES)
    except (ImportError, AttributeError):
        return list(STAGE_DIRS)[:8]


def _peak_mb():
    try:
        import resource
        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return r / 1024 if sys.platform != "darwin" else r / 1048576
    except ImportError:
        try:
            import psutil
            return psutil.Process().memory_info().peak_wset / 1048576
        except Exception:                               # noqa: BLE001
            return 0.0


def _stage_folders(all_specs, stages, dirs):
    """The folder of each stage: STAGE_DIRS, else the common folder of its FileSpecs ('' when there is none)."""
    folders = []
    for s in stages:
        d = dirs.get(s)
        if d is None:
            paths = [os.path.dirname(_g(x, "path")) for x in all_specs if _g(x, "stage") == s]
            d = os.path.commonpath(paths) if paths and all(paths) else ""
            d = d.replace(os.sep, "/") if d and "*" not in d and "{" not in d else ""
        folders.append(d)
    return folders


def _compare_tree(ctx, rep, base, var, all_specs, stages, dirs, walk_all=False):
    sp = Specs(all_specs)
    folders = _stage_folders(all_specs, stages, dirs)
    files_b, files_v = set(), set()
    for f in folders:
        files_b.update(_walk(base, f))
        files_v.update(_walk(var, f))
    if walk_all or (ctx.specs is not None and not any(folders)):
        files_b, files_v = set(_walk(base, "")), set(_walk(var, ""))
    root_specs = [x for x in all_specs if not _g(x, "stage")]
    if root_specs and any(stages):                      # the contract part's files (80 2.2 step 1; review H6)
        files_b.update(_root_files(base, root_specs))
        files_v.update(_root_files(var, root_specs))
    matched_b, matched_v = {}, {}
    for side, files, out in (("base", files_b, matched_b), ("var", files_v, matched_v)):
        for rel in sorted(files):
            spec, mm = sp.match(rel)
            if spec is None:
                rep.add(rel, "*", "", "EXTRA", f"no FileSpec matches this file (in the {side} run)")
                continue
            if not _g(spec, "stage"):
                if not _root_file_compared(rel, stages):
                    continue
            elif _g(spec, "stage") not in stages:
                continue
            key = _map_rel(ctx, mm, rel, side)
            out[key] = (rel, spec)
    # the stage stamps last: their row counts follow the units of the files they count (_rows_follow, xref--8)
    for key in sorted(set(matched_b) | set(matched_v), key=lambda k: (k.startswith("stages/"), k)):
        if key not in matched_v:
            rel, spec = matched_b[key]
            rep.add(rel, "*", "", "MISSING_VARIANT", "present only in the base run" + _req(spec))
            continue
        if key not in matched_b:
            rel, spec = matched_v[key]
            rep.add(rel, "*", "", "MISSING_BASE", "present only in the variant run" + _req(spec))
            continue
        rel_b, spec = matched_b[key]
        rel_v, _sv = matched_v[key]
        _compare_file(ctx, rep, spec, rel_b, os.path.join(base, rel_b), os.path.join(var, rel_v))


def _root_files(root, root_specs):
    """OUT-relative paths of the files at the top of OUT and of the files the stage-less FileSpecs (contract part:
    stamps stages/*.json, run_options.json, logs, markers) name in their folders (one level, no recursion)."""
    out = set()
    folders = {""}
    for x in root_specs:
        d = os.path.dirname(_g(x, "path"))
        if "*" not in d and "{" not in d:
            folders.add(d)
    for d in sorted(folders):
        full = os.path.join(root, *d.split("/")) if d else root
        try:
            names = sorted(os.listdir(full))
        except OSError:
            continue
        for n in names:
            if os.path.isfile(os.path.join(full, n)):
                out.add(f"{d}/{n}" if d else n)
    return out


def _root_file_compared(rel, stages):
    """A stage-less file is compared with every comparison of at least one stage; a stamp only with its stage."""
    if rel.startswith("stages/") and rel.count("/") == 1:
        return os.path.splitext(rel.split("/", 1)[1])[0] in stages
    return True


def _req(spec):
    if _g(spec, "required", True):
        return " (a required file)"
    return f" (written when {_g(spec, 'when', '')})" if _g(spec, "when", "") else " (an optional file)"


def _compare_file(ctx, rep, spec, rel, pb, pv):
    kind = _g(spec, "kind", "")
    cols = list(_g(spec, "columns", ()) or ())
    if cols and all(_g(c, "role", "") == "run_fact" for c in cols) or kind == "bin":
        rep.add(rel, "*", "run_fact", "EXCLUDED_RUN_FACT", "")
        return
    if _g(spec, "certified_by", ()):
        rep.add(rel, "*", "", "CERTIFIED", "compared through " + ", ".join(_g(spec, "certified_by")))
        return
    ctx.xref_flag = _xref_flag_scope(ctx, spec, rel)
    try:
        if _g(spec, "inner", "") or _g(spec, "text_rule", "") == "decoded" or kind == "tsf":
            _compare_container(ctx, rep, spec, rel, pb, pv)
        elif kind in ("parquet", "csv", "tsv"):
            compare_table(ctx, spec, rel, pb, pv, rep)
        elif kind == "npy":
            ab, av = ArraySource(pb), ArraySource(pv)
            try:
                compare_array(ctx, spec, rel, ab, av, rep)
            finally:
                ab.close()
                av.close()
        elif kind == "npz":
            with np.load(pb, allow_pickle=False) as zb, np.load(pv, allow_pickle=False) as zv:
                names = sorted(set(zb.files) | set(zv.files))
                declared = {_g(c, "name") for c in cols}
                for n in names:
                    if n not in zb.files or n not in zv.files:
                        rep.add(rel, n, "", "DIFF", "member present in one run only")
                        continue
                    if declared and n not in declared:
                        rep.add(rel, n, "", "EXTRA", "npz member not declared")
                        continue
                    c = next((c for c in cols if _g(c, "name") == n), None)
                    one = dataclasses.replace(spec, columns=(c,)) if c is not None and \
                        dataclasses.is_dataclass(spec) else spec
                    compare_array(ctx, one, rel, ArraySource(arr=zb[n]), ArraySource(arr=zv[n]), rep, name=n)
        elif kind == "json":
            compare_json_obj(ctx, spec, rel, _read_json(pb), _read_json(pv), rep)
        elif kind == "canvas":
            _compare_canvas(ctx, spec, rel, pb, pv, rep)
        elif kind in ("md", "txt", "html", "js", "css", "gmt"):
            with open(pb, encoding="utf-8", errors="replace") as fh:
                ta = fh.read()
            with open(pv, encoding="utf-8", errors="replace") as fh:
                tb = fh.read()
            _text_units(ctx, rep, rel, ta, tb, _g(spec, "text_rule", ""), tuple(_g(spec, "flag_text_marks", ())),
                        tuple(_g(spec, "xref_text_marks", ())), tuple(_g(spec, "option_text_marks", ())),
                        tuple(_g(spec, "text_label_rules", ())), kind)
        else:
            rep.add(rel, "*", "", "NOT_COMPARED", f"kind {kind!r} has no comparison")
    except LookupError as e:
        rep.add(rel, "*", "", "NOT_COMPARED", str(e))
    finally:
        ctx.xref_flag = ""


TM_DATA = re.compile(r'(<script\b[^>]*\bid="tm-data"[^>]*>)(.*?)(</script>)', re.S)
JS_CALL = re.compile(r"^\s*([A-Za-z_$][\w$.]*)\s*\((.*)\)\s*;?\s*$", re.S)
CONTAINER_KINDS = ("tsf", "html", "js")


def _inner_set(ctx, name):
    """The inner FileSpecs of a container (contract 6.1 INNER_SPECS: name -> list of FileSpec): inner_specs= for the
    toy outputs, else schema.load().inner_specs; None when the set is not declared."""
    v = ctx.inner_specs.get(name) if name in ctx.inner_specs else None
    if v is None and not ctx.toy:
        try:
            sch = importlib.import_module("tahoemap.schema")
        except ImportError:
            return None
        v = (getattr(sch.load(), "inner_specs", {}) or {}).get(name)
    if isinstance(v, dict):                             # a {"specs": [...]} record
        v = v.get("specs")
    return list(v) if v else None


def _write_data_keys(obj, folder, ispecs):
    """The decoded data object of an html or js container written as one file per top-level key: `<key>.parquet`
    when the inner set declares that path (columns as a dict of equal-length lists, or a list of records), else
    `<key>.json`. A data object that is not a dict is written whole as `data.json`."""
    import pandas as pd
    declared = {_g(x, "path") for x in ispecs}
    items = obj.items() if isinstance(obj, dict) else [("data", obj)]
    for k, v in items:
        if f"{k}.parquet" in declared and isinstance(v, (dict, list)):
            df = pd.DataFrame(v)
            df.to_parquet(os.path.join(folder, f"{k}.parquet"), index=False)
        else:
            with open(os.path.join(folder, f"{k}.json"), "w", encoding="utf-8") as fh:
                json.dump(v, fh)


def _decode_tsf(path, folder, text=None):
    """A TSF1 shard decoded by tahoemap.tsf_reader into `<array>.npy` per array, `<table>.parquet` per table,
    `meta.json` (the header's meta object) and `header.json` (the other header keys except the byte layout
    `arrays` / `tables`)."""
    import pandas as pd
    tr = importlib.import_module("tahoemap.tsf_reader")
    if text is None:
        head, arrays, tables = tr.read_shard(path)
    else:
        _sid, body = tr.unwrap(text)
        head, arrays, tables = tr.decode(body)
    for k, a in arrays.items():
        np.save(os.path.join(folder, f"{k}.npy"), a)
    for k, cols in tables.items():
        pd.DataFrame({c: (list(v) if not isinstance(v, np.ndarray) else v) for c, v in cols.items()}).to_parquet(
            os.path.join(folder, f"{k}.parquet"), index=False)
    with open(os.path.join(folder, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump(head.get("meta") or {}, fh)
    with open(os.path.join(folder, "header.json"), "w", encoding="utf-8") as fh:
        json.dump({k: v for k, v in head.items() if k not in ("arrays", "tables", "meta")}, fh)


def _decode_container(kind, path, folder, ispecs):
    """Decodes one container into folder; returns its shell text (html page or js call with the data replaced by
    a placeholder; None for tsf). Raises ImportError when the decoder's module is missing, ValueError when the
    file does not hold what its kind says."""
    if kind == "tsf":
        _decode_tsf(path, folder)
        return None
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    if kind == "html":
        m = TM_DATA.search(text)
        if m is None:                                   # the data are in part files (compared as js containers)
            return text
        _write_data_keys(json.loads(m.group(2)), folder, ispecs)
        return text[:m.start(2)] + "\x00tm-data\x00" + text[m.end(2):]
    if kind == "js":
        if text.lstrip().startswith("TAHOE_SHARD("):
            _decode_tsf(path, folder, text)
            return None
        m = JS_CALL.match(text)
        if m is None:
            raise ValueError("not one function call")
        args = json.loads("[" + m.group(2) + "]")
        data = [i for i, a in enumerate(args) if isinstance(a, (dict, list))]
        if not data:
            raise ValueError("no JSON object or list among the call's arguments")
        _write_data_keys(args[data[-1]], folder, ispecs)
        shell = [a if i != data[-1] else "\x00data\x00" for i, a in enumerate(args)]
        return f"{m.group(1)}({json.dumps(shell)})"
    raise LookupError(f"decoder missing for kind {kind!r} (containers: {', '.join(CONTAINER_KINDS)})")


def _compare_container(ctx, rep, spec, rel, pb, pv):
    """Containers (80 2.5 `decoded`; review H8): tsf shards decoded by tahoemap.tsf_reader, html pages by the JSON of
    their <script id="tm-data"> block, js parts by the JSON argument of their call (a TAHOE_SHARD line as tsf); the
    decoded files are compared as units of the inner spec set (`spec.inner`, from schema.load().inner_specs), the
    rest of an html page or js call (the shell) by the FileSpec's text rule (`exact` when it gives none)."""
    name = _g(spec, "inner", "")
    kind = _g(spec, "kind", "")
    if not name:
        rep.add(rel, "*", "", "NOT_COMPARED", f"a {kind} container whose FileSpec names no inner spec set")
        return
    ispecs = _inner_set(ctx, name)
    if ispecs is None:
        rep.add(rel, "*", "", "NOT_COMPARED", f"inner spec set {name!r} not declared (INNER_SPECS)")
        return
    if kind not in CONTAINER_KINDS:
        rep.add(rel, "*", "", "NOT_COMPARED", f"decoder missing for kind {kind!r} (inner spec set {name!r})")
        return
    tmp = tempfile.mkdtemp(prefix="tm_cmp_")
    try:
        db, dv = os.path.join(tmp, "b"), os.path.join(tmp, "v")
        os.makedirs(db)
        os.makedirs(dv)
        try:
            sh_b = _decode_container(kind, pb, db, ispecs)
            sh_v = _decode_container(kind, pv, dv, ispecs)
        except ImportError as e:
            rep.add(rel, "*", "", "NOT_COMPARED", f"decoder missing: {e}")
            return
        except (ValueError, KeyError, OSError) as e:
            rep.add(rel, "*", "", "NOT_COMPARED", f"cannot decode: {type(e).__name__}: {e}")
            return
        if sh_b is not None or sh_v is not None:
            rule = _g(spec, "text_rule", "")
            _text_units(ctx, rep, rel, sh_b or "", sh_v or "", rule if rule in ("exact", "labels_mapped") else "exact",
                        tuple(_g(spec, "flag_text_marks", ())), tuple(_g(spec, "xref_text_marks", ())),
                        tuple(_g(spec, "option_text_marks", ())), tuple(_g(spec, "text_label_rules", ())), kind)
        if ispecs:
            sub = Report()
            _compare_tree(ctx, sub, db, dv, ispecs, sorted({_g(s, "stage") for s in ispecs}), {}, walk_all=True)
            for u in sub.units:
                u.file = f"{rel}#{u.file}"
            rep.extend(sub)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare two runs unit by unit (contract 5.6).")
    ap.add_argument("base")
    ap.add_argument("var")
    ap.add_argument("--mode", choices=MODES, default="invariance")
    ap.add_argument("--variant", default="")
    ap.add_argument("--relabel", help="relabel_map.json of the variant")
    ap.add_argument("--stages", help="comma-separated stages (default: every converted stage present)")
    ap.add_argument("--json", help="write the report as JSON here")
    a = ap.parse_args(argv)
    relabel = None
    if a.relabel:
        with open(a.relabel, encoding="utf-8") as fh:
            relabel = json.load(fh)
    rep = compare(a.base, a.var, a.mode, relabel=relabel, stages=a.stages.split(",") if a.stages else None,
                  variant=a.variant)
    print(rep.text())
    if a.json:
        rep.to_json(a.json)
    return 0 if rep.ok() else 1


if __name__ == "__main__":
    sys.exit(main())
