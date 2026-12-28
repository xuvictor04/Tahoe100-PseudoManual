"""html_map - stage map: the gene map page OUT/map/gene_map.html with its data files under OUT/map/gene_map_data/.

Inputs (each checked against its FileSpec, R10; files read whole are small, the per-token tables by row-group blocks):
    atlas/effects/keys/genes.parquet      col, token_id, symbol (labels), reads_total
    tables/genes.parquet                  label, pooled_cpm, n_dd_up, n_dd_down (+ _unscaled), n_dd_with_value,
                                          n_lines_expressing (a flag tally)
    graph/nodes.parquet                   x, y, xs, ys, xm, ym, xsm, ysm, module, side_code, arm_code, axis_proj,
                                          member_order, degree
    graph/modules.parquet, graph/edges.parquet, graph/module_pooled_z.npy (+ _unscaled), graph/info.json
    embed/genes.parquet                   in_fit, n_responsive_contexts; embed/gene_unit.npy, singular_values.npy,
                                          drugdose_vectors.npy (the tour), embed/info.json
    tables/gene_dd.parquet                every (token, drug-dose) row, read by key range of 256 tokens
    tables/line_effects.parquet           every (token, line) row, by key range
    relations/gene_relations.parquet      the stored partner rows, by key range
    tables/drugdoses.parquet, drugs.parquet, lines.parquet, tables/info.json, atlas/effects/info.json
    flag files of the registry (flags.read_set) at the levels the page shows
    cross-references through xref_registry.read (consumer tahoemap.html_map): reference/genes.parquet,
    xref/crossref/gene_pairs.parquet, dds.parquet, xref/genotype/lines.parquet, records.parquet,
    validation/modules.csv, suite tables only when the xref stage recorded with_suite_lists
    vault/.tahoemap-paths.json            note paths by key, when the vault stage ran

Selections (each list = the first k rows of its declared order; ties by the entity key; k and N in the data):
    partners      per token the relations rows by relations rank, first MAP_N_PARTNERS; N = of_n
    drugs         per token the gene_dd rows with z > 0 by z descending, then dd, first MAP_N_DRUGS; the same with
                  z < 0 by z ascending; counts of z > 0, z < 0, z == 0 and z NaN over every drug-dose
    lines         per token every line by (n_dd_up + n_dd_down) descending, response_sd descending, line; first
                  MAP_N_LINES; N = L
    module rows   members per arm by member_order, first MAP_N_MEMBERS; drug-doses by module pooled z descending
                  and ascending, then dd, first MAP_N_MOD_DRUGS each way, NaN last and counted
    edges         every row of graph/edges.parquet

Data keys of the page (one JSON object; NaN as null, +-inf as "inf" / "-inf"; numbers rounded to the stated
significant digits for display, the stage files hold the stored values): stamp, genes, partners, drugs, lines, modules,
module_members, module_drugs, edges, tour, tour_ends, dd, lines_meta, drug_meta, flag_list, flag_records, vault.
The cross-reference values are in gene_map_data/xref.js (call TAHOE_MAP_XREF): genes, pairs, dds, modules, lines,
records, xref_flags, xref_flag_list. The data object is inline in the page up to MAP_INLINE_MAX_MB MiB, else in
gene_map_data/part_<NN>.js files (call TAHOE_MAP_PART) of at most MAP_PART_MAX_MB MiB, listed in
gene_map_data/index.json.

Parameters: the display parameters below (registered in schema_parts/map.py); the physics constants of the page
(AN-25); the seeds are constants (jiggle 7, placement 1234 + n, tour 20261109).

Versions: 12 (contract 2.0.0): data keys lit, lit_v, dir, fl, flw, rel, up, dn, ln removed; stamp, genes, partners,
drugs, lines, modules, module_members, module_drugs, edges counts, tour scales, flag_list, flag_records, the
gene_map_data/ parts and xref.js added. 11 and earlier: the e1e107c page.
"""

import contextlib
import hashlib
import itertools
import json
import math
import os
import shutil

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from . import common
from . import flags
from . import keys
from . import links
from . import schema
from . import surfaces as S
from . import xref_registry

CONTRACT = "2.0.0"
VERSION = 12
CONSUMER = "tahoemap.html_map"
ROOT = "map"
PAGE = "gene_map.html"
DATA_DIR = "gene_map_data"
INDEX = f"{DATA_DIR}/index.json"
XREF_FILE = f"{DATA_DIR}/xref.js"

# display parameters (schema_parts/map.py PARAMS; 70-surfaces 4.1)
MAP_N_PARTNERS = 15
MAP_N_DRUGS = 8
MAP_N_LINES = 5
MAP_N_MOD_DRUGS = 10
MAP_N_MEMBERS = 15
MAP_N_SEARCH = 14
MAP_N_LINE_CARD = 10
MAP_FN_CHARS = 110
MAP_INLINE_MAX_MB = 20
MAP_PART_MAX_MB = 45
MAP_MOD_LABELS = 40
MAP_LABEL_CAP = 450
MAP_NBR_MAX = 300
MAP_TOUR_ENDS_GENES = 3
MAP_TOUR_ENDS_DD = 2
MAP_PALETTE = ("#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948",
               "#104281", "#9a6324", "#00695c", "#7d8f00", "#a3307a", "#18a7c9", "#8b1a1a", "#9c7ce8",
               "#7cb518", "#37474f", "#5e2b97", "#bf8040")
# physics constants (AN-25, unchanged from e1e107c)
MAP_PHYS_ALPHA_MIN = 0.002
MAP_PHYS_ALPHA_DECAY = 1 - 0.002 ** (1 / 300)
MAP_PHYS_V_DECAY = 0.4
MAP_PHYS_REP = 30
MAP_PHYS_SPR = 1
MAP_PHYS_CENTRE = 0.03
MAP_PHYS_THETA2 = 0.64
MAP_PHYS_S0 = 30
MAP_PHYS_PUSH_LEN = 6
MAP_PHYS_DMIN2 = 4
MAP_PHYS_MAXD = 52
MAP_SEED_JIGGLE = 7
MAP_SEED_PLACEMENT = 1234
MAP_SEED_TOUR = 20261109

PARAM_ATTRS = ("MAP_N_PARTNERS", "MAP_N_DRUGS", "MAP_N_LINES", "MAP_N_MOD_DRUGS", "MAP_N_MEMBERS", "MAP_N_SEARCH",
               "MAP_N_LINE_CARD", "MAP_FN_CHARS", "MAP_INLINE_MAX_MB", "MAP_PART_MAX_MB", "MAP_MOD_LABELS",
               "MAP_LABEL_CAP", "MAP_NBR_MAX", "MAP_TOUR_ENDS_GENES", "MAP_TOUR_ENDS_DD", "MAP_PALETTE",
               "MAP_PHYS_ALPHA_MIN", "MAP_PHYS_ALPHA_DECAY", "MAP_PHYS_V_DECAY", "MAP_PHYS_REP", "MAP_PHYS_SPR",
               "MAP_PHYS_CENTRE", "MAP_PHYS_THETA2", "MAP_PHYS_S0", "MAP_PHYS_PUSH_LEN", "MAP_PHYS_DMIN2",
               "MAP_PHYS_MAXD", "MAP_SEED_JIGGLE", "MAP_SEED_PLACEMENT", "MAP_SEED_TOUR")

BLOCK = 256                     # tokens per block of the per-token tables (tables ROW_GROUP_GENES)
HALF_RULE_NOT_IN_RELATIONS = 3  # a graph edge without a relations row (MAP-37)
WHY_NO_EMBED_ROW = -3           # a token without an embed/genes.parquet row (MAP-60)
TOUR_REASONS = ("", "missing", "rows R < max col + 1", "not readable")
XREF_STAGES = ("reference", "xref")

# names other modules and tests still read (contract 7.2): legacy test blocks of tests/checks.py, test_surfaces.py
# and test_fix_back.py that tests/retire/map.txt retires; deleted by map--final once harness--final drops the blocks.
DEPRECATED = {"selective_by_line": "harness", "_snippet": "harness", "FN_CHARS": "harness", "N_DIR": "harness",
              "_validation_labels": "harness", "dir_missing": "harness"}


def _no_rows(*_a, **_k):
    return {}


def __getattr__(name):
    if name in DEPRECATED:
        return {"selective_by_line": _no_rows, "_snippet": _legacy_snippet, "FN_CHARS": MAP_FN_CHARS, "N_DIR": 0,
                "_validation_labels": _no_rows, "dir_missing": _no_rows}[name]
    raise AttributeError(f"module 'tahoemap.html_map' has no attribute {name!r}")


def params_record() -> dict:
    """{parameter name: value} of the map's display parameters (schema_parts/map.py PARAMS), read by the page."""
    return {a.lower(): (list(v) if isinstance(v, tuple) else v) for a in PARAM_ATTRS for v in [globals()[a]]}


# ----------------------------------------------------------------------------- reading (R10)
def _p(out, rel):
    return os.path.join(out, *str(rel).split("/"))


def _exists(out, rel):
    return os.path.exists(_p(out, rel))


def _declared(rel, cols) -> list:
    """The columns of `cols` the FileSpec of rel declares (a declared column the page shows is required)."""
    try:
        decl = {c.name for c in schema.spec(rel).columns}
    except Exception:  # noqa: BLE001 - a file without a FileSpec: no column is required
        return []
    return [c for c in dict.fromkeys(cols) if c in decl]


def check(out, rel, cols, optional=()) -> list:
    """R10: InputAbsent / InputError (surfaces.check_inputs) for the declared columns of `cols`; returns the columns
    of cols + optional the file holds."""
    S.check_inputs(out, rel, _declared(rel, cols) or list(cols))
    p = _p(out, rel)
    have = set(pq.read_schema(p).names) if p.lower().endswith(".parquet") else set(S._columns_of(p))
    miss = [c for c in cols if c not in have]
    if miss:
        st = S.stage_of(rel) or "?"
        stamp = common.read_stamp(out, st) or {}
        raise S.InputError(f"{rel} has no column {miss[0]}: {st} version {stamp.get('version', '?')}; rerun {st}")
    return list(dict.fromkeys(list(cols) + [c for c in optional if c in have]))


def read_table(out, rel, cols, optional=()) -> pd.DataFrame:
    return pd.read_parquet(_p(out, rel), columns=check(out, rel, cols, optional))


def _unique_key(df, key, rel):
    """MAP-21, -65: one row per key, else the stage stops naming the file."""
    if df[key].duplicated().any():
        k = df[key][df[key].duplicated()].iloc[0]
        raise RuntimeError(f"map: {rel} holds key {key} = {k} more than once")


# ----------------------------------------------------------------------------- numbers as JSON tokens (R15)
def _float_tokens(x, digits) -> list:
    """JSON number tokens of x with `digits` significant digits; NaN -> null, +-inf -> "inf" / "-inf"."""
    a = np.asarray(x, dtype=np.float64)
    fmt = "{:." + str(int(digits)) + "g}"
    res = []
    for v in a.tolist():
        if v != v:
            res.append("null")
        elif v in (math.inf, -math.inf):
            res.append('"inf"' if v > 0 else '"-inf"')
        else:
            t = fmt.format(v)
            res.append(t if t not in ("-0", "-0.0") else "0")
    return res


def _int_tokens(x) -> list:
    return [str(int(v)) for v in np.asarray(x).tolist()]


def _int_or_null_tokens(x) -> list:
    """JSON tokens of an integer column read as float (NaN where a row is absent): null for NaN (R15; MAP-R2: an
    absent value is not coded as a number)."""
    return ["null" if v != v else str(int(v)) for v in np.asarray(x, dtype=np.float64).tolist()]


def _bool_tokens(x) -> list:
    return ["true" if bool(v) else "false" for v in np.asarray(x).tolist()]


def _str_tokens(x) -> list:
    return [json.dumps("" if v is None or (isinstance(v, float) and v != v) else str(v), ensure_ascii=False)
            for v in list(x)]


class Csr:
    """Lists of integer codes, one list per row, held as two arrays (MAP-R5: no Python list per row is kept): row i
    holds vals[off[i]:off[i + 1]]."""

    __slots__ = ("off", "vals")

    def __init__(self, off, vals):
        self.off = np.asarray(off, dtype=np.int64)
        self.vals = np.asarray(vals, dtype=np.int32)

    @classmethod
    def of(cls, rows, code):
        """rows: lists of ids; code: {id: int}."""
        lens = np.fromiter((len(r) for r in rows), dtype=np.int64, count=len(rows))
        off = np.zeros(len(rows) + 1, dtype=np.int64)
        np.cumsum(lens, out=off[1:])
        return cls(off, np.fromiter((code[f] for r in rows for f in r), dtype=np.int32, count=int(off[-1])))

    def __len__(self):
        return len(self.off) - 1

    @classmethod
    def concat(cls, parts):
        lens = np.concatenate([p.lens() for p in parts]) if parts else np.zeros(0, dtype=np.int64)
        off = np.zeros(len(lens) + 1, dtype=np.int64)
        np.cumsum(lens, out=off[1:])
        vals = np.concatenate([p.vals for p in parts]) if parts else np.zeros(0, dtype=np.int32)
        return cls(off, vals)

    def lens(self):
        return np.diff(self.off)

    def take(self, rows):
        """The rows `rows` (an index array) as a new Csr."""
        rows = np.asarray(rows, dtype=np.int64)
        lens = self.lens()[rows]
        off = np.zeros(len(rows) + 1, dtype=np.int64)
        np.cumsum(lens, out=off[1:])
        idx = np.repeat(self.off[rows] - off[:-1], lens) + np.arange(int(off[-1]), dtype=np.int64)
        return Csr(off, self.vals[idx])

    def tokens(self, dense) -> list:
        """JSON tokens "[c,c,...]" of the rows with each code mapped through the array `dense`."""
        v = dense[self.vals].tolist()
        o = self.off.tolist()
        return ["[" + ",".join(map(str, v[o[i]:o[i + 1]])) + "]" for i in range(len(o) - 1)]


class Table:
    """A data key written as one object of equal-length columns: {name: [values]} (columns of tokens, built in
    blocks so that the page data can be split into parts at block boundaries)."""

    def __init__(self, name, columns):
        self.name = name
        self.columns = list(columns)
        self.blocks = []            # [(col_lo, col_hi, {column: "tok,tok,..."}, rows)]

    def add(self, lo, hi, toks: dict, keep=()):
        """A block of rows; columns in `keep` are Csr code lists until finish() writes their tokens (the flag ids,
        coded once every list is built)."""
        n = {len(v) for v in toks.values()}
        if len(n) > 1:
            raise RuntimeError(f"map: data key {self.name}: columns of unequal length {sorted(n)}")
        rows = n.pop() if n else 0
        self.blocks.append((int(lo), int(hi), {c: (toks[c] if c in keep else ",".join(toks[c]))
                                               for c in self.columns}, rows))

    def finish(self, column, tokens):
        """Joins the kept column of every block: tokens(Csr) -> list of JSON tokens."""
        for b in self.blocks:
            if not isinstance(b[2][column], str):
                b[2][column] = ",".join(tokens(b[2][column]))

    @property
    def rows(self):
        return sum(b[3] for b in self.blocks)

    def pieces(self, blocks=None):
        """The JSON text of the key in pieces (one block column each): never the whole text at once (MAP-R5)."""
        bl = [b for b in (self.blocks if blocks is None else blocks) if b[3]]
        yield "{"
        for j, c in enumerate(self.columns):
            yield ("," if j else "") + json.dumps(c) + ":["
            for i, b in enumerate(bl):
                yield ("," if i else "") + b[2][c]
            yield "]"
        yield "}"

    def nbytes(self, b) -> int:
        """Bytes of one block's columns in the JSON text."""
        return sum(len(v.encode("utf-8")) + len(c) + 5 for c, v in b[2].items()) + 2

    def text(self, blocks=None) -> str:
        return "".join(self.pieces(blocks))


def _js_safe(text: str) -> str:
    return text.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def json_text(obj) -> str:
    """Compact JSON of a small object after R15 coding (MAP-132: values passed through from info.json)."""
    return _js_safe(json.dumps(S.json_value(obj), separators=(",", ":"), ensure_ascii=False, allow_nan=False))


def _dump(v) -> str:
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


class Col:
    """A column of the cross-reference object encoded in chunks when written (MAP-R5): values (a numpy array, pandas
    Series or list) and a token function of one value (default: json_value, then compact JSON); or a Csr of codes
    and the array mapping them (token), written as lists of codes."""

    __slots__ = ("values", "token")
    CHUNK = 65_536

    def __init__(self, values, token=None):
        self.values = values
        self.token = token

    def __len__(self):
        return len(self.values)

    def pieces(self):
        v = self.values
        if isinstance(v, Csr):
            yield "["
            for i in range(0, len(v), self.CHUNK):
                ch = v.take(np.arange(i, min(len(v), i + self.CHUNK)))
                yield ("," if i else "") + ",".join(ch.tokens(self.token))
            yield "]"
            return
        tok = self.token or (lambda x: _dump(S.json_value(x)))
        yield "["
        for i in range(0, len(v), self.CHUNK):
            ch = v[i:i + self.CHUNK]
            ch = ch.tolist() if hasattr(ch, "tolist") else list(ch)
            yield ("," if i else "") + ",".join(tok(x) for x in ch)
        yield "]"


def _str_or_value(v) -> str:
    """A cross-reference text as stored (strings unchanged), other values through json_value."""
    return _dump(v if isinstance(v, str) else S.json_value(v))


def _g3_or_null(x) -> str:
    """A float at 3 significant digits (R15: NaN null)."""
    return "null" if x != x else _dump(S.json_value(float(f"{x:.3g}")))


def json_pieces(obj):
    """The compact JSON text of obj (R15 coding) in pieces, equal to json_text(obj) joined: dicts and lists recurse,
    Col columns are encoded in chunks (MAP-R5: no whole text or whole list of Python values of a large key)."""
    if isinstance(obj, Col):
        for p in obj.pieces():
            yield _js_safe(p)
    elif isinstance(obj, dict):
        yield "{"
        for i, (k, v) in enumerate(obj.items()):
            yield ("," if i else "") + _js_safe(_dump(str(k))) + ":"
            yield from json_pieces(v)
        yield "}"
    else:
        yield _js_safe(_dump(S.json_value(obj)))


# ----------------------------------------------------------------------------- flags (R5)
def is_xref_flag(e) -> bool:
    """A flag computed from a cross-reference: stage reference or xref, or source xref:* / suite_list:* (shown in
    xref.js, after the numbers: R1)."""
    return e.stage in XREF_STAGES or str(e.source).split(":")[0] in ("xref", "suite_list")


def _composite(arrs) -> np.ndarray:
    res = np.zeros(len(arrs[0]), dtype=np.int64)
    for a in arrs:
        a = np.asarray(a, dtype=np.int64)
        res = res * np.int64(1 << 20) + a
    return res


class FlagIdx:
    """The registry flags written in this output at the levels the page shows: a dense mask file is read through a
    memory map at the positions asked (R11), a record file's set positions (sorted composite keys of its key
    columns) and record fields are kept (flags.read_set; records are sparse)."""

    LEVELS = (("gene",), ("dd", "gene"), ("line", "gene"), ("gene", "gene_b"), ("module",), ("dd",), ("line",),
              ("drug",), ("dd", "line"))

    def __init__(self, out):
        self.out = out
        try:
            self.reg = flags.registry()
        except Exception:  # noqa: BLE001 - an unreadable registry: no ids shown; test_contract reports it
            self.reg = {}
        self.by_level = {}
        self.sets = {}
        self.dense = {}
        self.fields = {}
        self.n_record_positions = 0
        for fid in sorted(self.reg):
            e = self.reg[fid]
            lev = tuple(e.level)
            if lev not in self.LEVELS:
                continue
            try:
                folder = flags.flag_folder(fid)
            except Exception:  # noqa: BLE001 - a flag of a part with no folder in this output
                continue
            if _exists(out, f"{folder}/{fid}_record.parquet"):
                df = flags.read_set(out, fid)
                kc = flags.key_columns(lev)
                keyv = _composite([df[c].to_numpy() for c in kc]) if len(df) else np.zeros(0, dtype=np.int64)
                order = np.argsort(keyv, kind="stable")
                self.sets[fid] = keyv[order]
                self.n_record_positions += len(keyv)
                fc = [c for c in df.columns if c not in kc]
                if fc and len(df):
                    self.fields[fid] = (fc, df[fc].iloc[order].reset_index(drop=True))
            elif _exists(out, f"{folder}/{fid}.npy"):
                self.dense[fid] = f"{folder}/{fid}.npy"
            else:
                continue
            self.by_level.setdefault(lev, []).append(fid)

    def _hits(self, fid, kv, ok):
        if fid in self.dense:
            rel = self.dense[fid]
            with S.open_maps(self.out, [rel]) as maps:
                a = maps[rel]
                inside = ok.copy()
                for i, x in enumerate(kv):
                    inside &= x < a.shape[i]
                hit = np.zeros(len(ok), dtype=bool)
                if inside.any():
                    hit[inside] = np.asarray(a[tuple(x[inside] for x in kv)], dtype=bool)
                del a
            return hit
        s = self.sets[fid]
        if not len(s):
            return np.zeros(len(ok), dtype=bool)
        comp = _composite([np.where(ok, x, 0) for x in kv])
        pos = np.clip(np.searchsorted(s, comp), 0, len(s) - 1)
        return ok & (s[pos] == comp)

    def ids(self, level, key_arrays) -> list:
        """Per row the sorted ids set at the row's keys (one array per key column of the level)."""
        n = len(key_arrays[0]) if key_arrays else 0
        res = [[] for _ in range(n)]
        if not n:
            return res
        kv = [np.asarray(a, dtype=np.int64) for a in key_arrays]
        ok = np.all([x >= 0 for x in kv], axis=0)
        for fid in self.by_level.get(tuple(level), ()):
            for i in np.flatnonzero(self._hits(fid, kv, ok)).tolist():
                res[i].append(fid)
        return res

    def record(self, fid, key_tuple):
        """The record fields of a flag at one position ({} when the flag has none)."""
        if fid not in self.fields:
            return {}
        s = self.sets[fid]
        k = _composite([np.array([int(v)]) for v in key_tuple])[0]
        i = int(np.searchsorted(s, k))
        if i >= len(s) or s[i] != k:
            return {}
        fc, df = self.fields[fid]
        return {c: S.json_value(df[c].iloc[i]) for c in fc}


class FlagCodes:
    """The ids the page shows, numbered in id order once every list is built (flag_list rows); xref flags apart.
    Rows are held as Csr lists of registry codes (the index of the id in sorted(registry)), so a row's codes keep the
    id order; the positions of record flags as arrays per call (MAP-R5)."""

    def __init__(self, fx: FlagIdx):
        self.fx = fx
        self.ids = sorted(fx.reg)
        self.code = {fid: i for i, fid in enumerate(self.ids)}
        self.has_fields = np.zeros(len(self.ids) + 1, dtype=bool)
        for fid in fx.fields:
            self.has_fields[self.code[fid]] = True
        self.used = np.zeros(len(self.ids) + 1, dtype=bool)
        self.records = []           # (level, k1 array, k2 array, registry code array)

    def note(self, ids_rows, level=None, keys=None) -> Csr:
        """ids_rows: per row the ids; keys: (k1, k2) arrays of the rows for a level with record flags. -> Csr."""
        c = Csr.of(ids_rows, self.code)
        self.used[c.vals] = True
        if level is not None and len(c.vals):
            hit = self.has_fields[c.vals]
            if hit.any():
                row = np.repeat(np.arange(len(c), dtype=np.int64), c.lens())[hit]
                self.records.append((level, np.asarray(keys[0], dtype=np.int64)[row],
                                     np.asarray(keys[1], dtype=np.int64)[row], c.vals[hit]))
        return c

    def used_ids(self) -> list:
        return [self.ids[i] for i in np.flatnonzero(self.used[:len(self.ids)]).tolist()]

    def dense(self, idx) -> np.ndarray:
        """Registry code -> code of the flag list ({id: code}); -1 for an id not listed."""
        d = np.full(len(self.ids) + 1, -1, dtype=np.int64)
        for fid, i in idx.items():
            d[self.code[fid]] = i
        return d


# ----------------------------------------------------------------------------- text helpers
def _snippet_cut(s, n):
    """The first n characters of a function text, with its isoform tag and evidence references left out; returns
    (text, total characters, references left out)."""
    import re
    s = "" if s is None or (isinstance(s, float) and s != s) else str(s)
    tag = re.compile(r"^\s*\[[^\]]{1,80}\]:\s*")
    refs = re.compile(r"\s*\((?:PubMed|ECO|By similarity)[^)]*\)")
    s = tag.sub("", s)
    r = len(refs.findall(s))
    s = re.sub(r"\s+", " ", refs.sub("", s)).strip()
    if isinstance(n, (int, np.integer)):
        return s[:n], len(s), r
    return s, len(s), r


def _legacy_snippet(s, n):
    return _snippet_cut(s, n)[0]


# ----------------------------------------------------------------------------- the builder
GENE_DD = "tables/gene_dd.parquet"
LINE_EFFECTS = "tables/line_effects.parquet"
RELATIONS = "relations/gene_relations.parquet"
NODES = "graph/nodes.parquet"
MODULES = "graph/modules.parquet"
EDGES = "graph/edges.parquet"
POOLED = "graph/module_pooled_z.npy"
POOLED_UN = "graph/module_pooled_z_unscaled.npy"
GENE_UNIT = "embed/gene_unit.npy"
SINGULAR = "embed/singular_values.npy"
DD_VECTORS = "embed/drugdose_vectors.npy"
CC_SHARE = "xref/effects/cc_share.npy"
CC_SHARE_W0 = "xref/effects/cc_share_W0.npy"

DRUG_COLS = ("dd", "lfc", "lfc_W0", "z", "z_unscaled", "log10_q", "log10_q_unscaled", "call", "call_unscaled",
             "n_lines", "n_lines_unscaled", "n_lines_with_value", "lfc_vs_dmso", "lfc_vs_dmso_W0", "n_wells")
LINE_COLS = ("line", "n_dd_up", "n_dd_down", "n_dd_up_unscaled", "n_dd_down_unscaled", "response_sd",
             "response_sd_W0", "baseline_cpm", "best_up_dd", "best_up_n_tied", "best_up_lfc", "best_up_lfc_W0",
             "best_up_z", "best_up_z_unscaled", "best_up_unscaled_dd", "best_up_unscaled_n_tied", "best_up_unscaled_z",
             "best_down_dd", "best_down_n_tied", "best_down_lfc", "best_down_lfc_W0", "best_down_z",
             "best_down_z_unscaled", "best_down_unscaled_dd", "best_down_unscaled_n_tied", "best_down_unscaled_z",
             "expressed")
LINE_INT_COLS = ("line", "n_dd_up", "n_dd_down", "n_dd_up_unscaled", "n_dd_down_unscaled", "best_up_dd",
                 "best_up_n_tied", "best_up_unscaled_dd", "best_up_unscaled_n_tied", "best_down_dd", "best_down_n_tied",
                 "best_down_unscaled_dd", "best_down_unscaled_n_tied")
LINE_DD_COLS = ("sel_z", "sel_z_unscaled", "n_genes", "n_genes_unscaled", "abundance_z", "abundance_z_uncorrected",
                "log2_rel_abundance", "log2_rel_abundance_uncorrected")
PARTNER_COLS = ("col_b", "rank", "rank_tie_group", "cos", "z_gene", "cos_half1", "cos_half2", "same_sign_halves",
                "fdr", "half_rule_code")


class Builder:
    """One run of the stage: Phase A (keys, nodes, modules, edges, labels), B (per-token lists by blocks of 256
    tokens), C (tour), D (encoding, parts, page, swap)."""

    def __init__(self, out, opts):
        self.out = out
        self.opts = opts
        self.absent = set()
        self.nan_counts = {}
        self.tables = {}
        self.small = {}
        self.fx = FlagIdx(out)
        self.codes = FlagCodes(self.fx)
        self.xcodes = FlagCodes(self.fx)
        self.xrows = []                 # (level, k1 array, k2 array, Csr) of rows with xref flags (MAP-R5)

    # ------------------------------------------------------------------ helpers
    def info(self, rel):
        """A stage's info.json (surfaces.read_json_strict: an unreadable file stops the stage); None and a count in
        inputs_absent when absent (MAP-18)."""
        if not _exists(self.out, rel):
            self.absent.add(rel)
            return None
        return S.read_json_strict(_p(self.out, rel))

    def flag_split(self, ids_rows):
        """(numeric ids, xref ids) per row."""
        num, xr = [], []
        for ids in ids_rows:
            a, b = [], []
            for fid in ids:
                (b if is_xref_flag(self.fx.reg[fid]) else a).append(fid)
            num.append(a)
            xr.append(b)
        return num, xr

    def note_rows(self, ids_rows, xlevel, k1, k2, level=None):
        """Codes the rows' ids: numeric ids -> Csr (returned; records noted at `level`), xref ids kept for xref.js
        at (xlevel, k1, k2) for the rows that hold one (MAP-R5: arrays, no list per row)."""
        num, xr = self.flag_split(ids_rows)
        k1 = np.asarray(k1, dtype=np.int64)
        k2 = np.asarray(k2, dtype=np.int64)
        c = self.codes.note(num, level, (k1, k2))
        xc = self.xcodes.note(xr, level, (k1, k2))
        has = np.flatnonzero(xc.lens() > 0)
        if len(has):
            self.xrows.append((xlevel, k1[has], k2[has], xc.take(has)))
        return c

    @staticmethod
    def stored_ids(series) -> list:
        res = []
        for v in list(series):
            res.append(sorted({x.strip() for x in str(v).replace(",", ";").split(";") if x.strip()})
                       if isinstance(v, str) and v else [])
        return res

    def ids_at(self, level, key_arrays, stored=None):
        """Registry ids at the keys joined with the stored ids of the row (sorted, unique)."""
        got = self.fx.ids(level, key_arrays)
        if stored is not None:
            for i, s in enumerate(stored):
                if s:
                    got[i] = sorted(set(got[i]) | {x for x in s if x in self.fx.reg})
        return got

    # ------------------------------------------------------------------ Phase A
    def phase_a(self):
        out = self.out
        kg = keys.read(out, "gene", ["col", "token_id", "symbol", "reads_total", "gene_key_tie_group"])
        kg = kg.sort_values("col")
        self.G = G = len(kg)
        if not np.array_equal(kg["col"].to_numpy(), np.arange(G)):
            raise RuntimeError("map: atlas/effects/keys/genes.parquet does not hold cols 0..G-1")
        tg = read_table(out, "tables/genes.parquet", ["col", "label", "pooled_cpm", "n_dd_up", "n_dd_down",
                                                      "n_dd_up_unscaled", "n_dd_down_unscaled", "n_dd_with_value",
                                                      "n_lines_expressing", "flag_ids"])
        _unique_key(tg, "col", "tables/genes.parquet")
        tg = tg.set_index("col").reindex(np.arange(G))
        nd = read_table(out, NODES, ["col", "x", "y", "xs", "ys", "module", "side_code", "arm_code", "axis_proj",
                                     "member_order", "degree", "flag_ids"], optional=("xm", "ym", "xsm", "ysm"))
        _unique_key(nd, "col", NODES)
        nd = nd.set_index("col").reindex(np.arange(G))
        self.spread = all(c in nd.columns for c in ("xm", "ym", "xsm", "ysm"))
        if _exists(out, "embed/genes.parquet"):
            eg = read_table(out, "embed/genes.parquet", ["col", "in_fit", "n_responsive_contexts"])
            _unique_key(eg, "col", "embed/genes.parquet")
            has_e = np.zeros(G, dtype=bool)
            has_e[eg["col"].to_numpy()] = True
            eg = eg.set_index("col").reindex(np.arange(G))
        else:
            self.absent.add("embed/genes.parquet")
            eg = pd.DataFrame(index=np.arange(G), data={"in_fit": False, "n_responsive_contexts": np.nan})
            has_e = np.zeros(G, dtype=bool)
        x = nd["x"].to_numpy(dtype=np.float64)
        drawn = np.isfinite(x) & np.isfinite(nd["y"].to_numpy(dtype=np.float64))
        self.drawn = drawn
        nresp = eg["n_responsive_contexts"].to_numpy(dtype=np.float64)
        self.why = np.where(has_e, nresp, float(WHY_NO_EMBED_ROW))     # NaN (null) only for a NaN value
        stored = [sorted(set(a) | set(b)) for a, b in zip(self.stored_ids(tg["flag_ids"]),
                                                       self.stored_ids(nd["flag_ids"]))]
        gid = self.ids_at(("gene",), [np.arange(G)], stored)
        self.gene_codes = self.note_rows(gid, "gene", np.arange(G), np.full(G, -1), level="gene")
        del gid, stored
        self.genes_frame = pd.DataFrame({
            "col": np.arange(G), "label": tg["label"].fillna("").astype(str).to_numpy(),
            "symbol": kg["symbol"].fillna("").astype(str).to_numpy(), "token_id": kg["token_id"].to_numpy(),
            "reads_total": kg["reads_total"].to_numpy(),
            "gene_key_tie_group": kg["gene_key_tie_group"].fillna(-1).astype(np.int64).to_numpy()})
        self.gene_cols = {
            "x": nd["x"], "y": nd["y"], "xs": nd["xs"], "ys": nd["ys"],
            "xm": nd["xm"] if self.spread else nd["x"] * np.nan, "ym": nd["ym"] if self.spread else nd["x"] * np.nan,
            "xsm": nd["xsm"] if self.spread else nd["x"] * np.nan,
            "ysm": nd["ysm"] if self.spread else nd["x"] * np.nan,
            "module": nd["module"].fillna(0).astype(np.int64), "side_code": nd["side_code"].fillna(0).astype(np.int64),
            "arm_code": nd["arm_code"].fillna(0).astype(np.int64), "axis_proj": nd["axis_proj"],
            "member_order": nd["member_order"].fillna(0).astype(np.int64),
            "degree": nd["degree"].fillna(0).astype(np.int64),
            "pooled_cpm": tg["pooled_cpm"], "n_dd_up": tg["n_dd_up"], "n_dd_down": tg["n_dd_down"],
            "n_dd_up_unscaled": tg["n_dd_up_unscaled"], "n_dd_down_unscaled": tg["n_dd_down_unscaled"],
            "n_dd_with_value": tg["n_dd_with_value"], "n_lines_expressing": tg["n_lines_expressing"],
            "in_fit": eg["in_fit"].fillna(False).astype(bool), "n_responsive_contexts": nresp}
        self.module_of = self.gene_cols["module"].to_numpy(dtype=np.int64)
        self.arm_of = self.gene_cols["arm_code"].to_numpy(dtype=np.int64)
        self.member_order = self.gene_cols["member_order"].to_numpy(dtype=np.int64)
        self.axis_proj = nd["axis_proj"].to_numpy(dtype=np.float64)
        self._modules()
        self._edges()
        self._labels()

    def _modules(self):
        out = self.out
        md = read_table(out, MODULES, ["module", "n_genes", "n_plus", "n_minus", "mean_cos_between_arms",
                                       "arms_opposite", "n_dd_with_value", "flag_ids"])
        _unique_key(md, "module", MODULES)
        self.mod_rows = md.reset_index(drop=True)        # module_pooled_z axis 0 = this row order (MAP-82)
        M = len(md)
        mids = md["module"].to_numpy(dtype=np.int64)
        Z = S.array_rows(out, POOLED) if M else np.zeros((0, 0), dtype=np.float32)
        Zu = S.array_rows(out, POOLED_UN) if (M and _exists(out, POOLED_UN)) else None
        if Z.shape[0] != M:
            raise RuntimeError(f"map: {POOLED} has {Z.shape[0]} rows for {M} rows of {MODULES} (MAP-82)")
        if Zu is None:
            self.absent.add(POOLED_UN)
            Zu = np.full(Z.shape, np.nan, dtype=np.float32)
        mid = self.ids_at(("module",), [mids], self.stored_ids(md["flag_ids"]))
        self.mod_flags = self.note_rows(mid, "module", mids, np.full(M, -1), level="module")
        # members per arm by member_order (MAP-24)
        rows = {"module": [], "arm_code": [], "pos": [], "col": [], "member_order": [], "axis_proj": []}
        for m in mids.tolist():
            for arm in (1, -1):
                cols = np.flatnonzero((self.module_of == m) & (self.arm_of == arm))
                if not len(cols):
                    continue
                o = np.lexsort((cols, self.member_order[cols]))
                cols = cols[o][:MAP_N_MEMBERS]
                for k, c in enumerate(cols.tolist()):
                    rows["module"].append(m)
                    rows["arm_code"].append(arm)
                    rows["pos"].append(k + 1)
                    rows["col"].append(c)
                    rows["member_order"].append(int(self.member_order[c]))
                    rows["axis_proj"].append(float(self.axis_proj[c]))
        self.members = rows
        # drug-doses by module pooled z, both ways (MAP-07, -30)
        D = Z.shape[1] if M else 0
        drows = {"module": [], "sign": [], "pos": [], "rank": [], "dd": [], "z": [], "z_unscaled": []}
        n_nan = []
        for r, m in enumerate(mids.tolist()):
            z = Z[r].astype(np.float64)
            n_nan.append(int(np.isnan(z).sum()))
            for sign in (1, -1):
                order, rank, _nn = S.ordered(z, np.arange(D), descending=(sign == 1))
                fin = order[~np.isnan(z[order])][:MAP_N_MOD_DRUGS]
                for k, d in enumerate(fin.tolist()):
                    drows["module"].append(m)
                    drows["sign"].append(sign)
                    drows["pos"].append(k + 1)
                    drows["rank"].append(int(rank[k]))
                    drows["dd"].append(d)
                    drows["z"].append(float(z[d]))
                    drows["z_unscaled"].append(float(Zu[r, d]))
        self.mod_drugs = drows
        self.mod_nan = n_nan

    def _edges(self):
        out = self.out
        e = read_table(out, EDGES, ["col_a", "col_b", "cos", "half_rule_code"])
        a = e["col_a"].to_numpy(dtype=np.int64)
        b = e["col_b"].to_numpy(dtype=np.int64)
        c = e["cos"].to_numpy(dtype=np.float64)
        hr = e["half_rule_code"].to_numpy(dtype=np.float64)
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        key = lo * np.int64(self.G) + hi
        if len(np.unique(key)) != len(key):                       # MAP-36: one row per unordered pair
            k = key[np.r_[False, np.diff(np.sort(key)) == 0]] if len(key) else []
            raise RuntimeError(f"map: {EDGES} holds the pair {int(k[0]) // self.G}, {int(k[0]) % self.G} twice")
        inside = (lo >= 0) & (hi < self.G)
        dr = self.drawn
        both = inside & dr[np.clip(lo, 0, self.G - 1)] & dr[np.clip(hi, 0, self.G - 1)]
        o = np.lexsort((hi, lo))
        self.edges = {"col_a": lo[o], "col_b": hi[o], "cos": c[o],
                      "half_rule_code": np.where(np.isfinite(hr[o]) & (hr[o] >= 0), hr[o],
                                                 HALF_RULE_NOT_IN_RELATIONS).astype(np.int64)}
        self.edge_counts = {"rows": int(len(e)), "unordered_pairs": int(len(np.unique(key))),
                            "pairs_both_drawn": int(both.sum()), "pairs_end_not_drawn": int((~both).sum()),
                            "self_pairs": int((a == b).sum()), "nonfinite_cos": int((~np.isfinite(c)).sum())}

    def _labels(self):
        out = self.out
        dd = read_table(out, "tables/drugdoses.parquet", ["dd", "drug_rank", "drug", "dose", "conc", "unit",
                                                          "is_vehicle", "n_wells", "n_genes_up", "n_genes_down",
                                                          "n_genes_up_unscaled", "n_genes_down_unscaled"])
        _unique_key(dd, "dd", "tables/drugdoses.parquet")
        dd = dd.sort_values("dd").reset_index(drop=True)
        self.D = len(dd)
        did = self.ids_at(("dd",), [dd["dd"].to_numpy()])
        self.dd_flags = self.note_rows(did, "dd", dd["dd"].to_numpy(), np.full(len(dd), -1), level="dd")
        self.dd_frame = dd
        dr = read_table(out, "tables/drugs.parquet", ["drug_rank", "drug", "is_vehicle"])
        _unique_key(dr, "drug_rank", "tables/drugs.parquet")
        dr = dr.sort_values("drug_rank").reset_index(drop=True)
        rid = self.ids_at(("drug",), [dr["drug_rank"].to_numpy()])
        self.drug_flags = self.note_rows(rid, "drug", dr["drug_rank"].to_numpy(), np.full(len(dr), -1), level="drug")
        self.drug_frame = dr
        li = read_table(out, "tables/lines.parquet", ["line", "cell_line_id", "cell_name", "flag_ids"])
        _unique_key(li, "line", "tables/lines.parquet")
        li = li.sort_values("line").reset_index(drop=True)
        self.L = len(li)
        lid = self.ids_at(("line",), [li["line"].to_numpy()], self.stored_ids(li["flag_ids"]))
        self.line_flags = self.note_rows(lid, "line", li["line"].to_numpy(), np.full(len(li), -1), level="line")
        self.line_frame = li
        self._line_dd()

    def _line_dd(self):
        """Per line the drug-doses by sel_z descending (NaN last), then dd: the first MAP_N_LINE_CARD rows of
        tables/drug_line_response.parquet (MAP-114, -117); N = rows of the line."""
        t = read_table(self.out, "tables/drug_line_response.parquet", ["dd", "line"] + list(LINE_DD_COLS))
        line = t["line"].to_numpy(dtype=np.int64)
        dd = t["dd"].to_numpy(dtype=np.int64)
        z = t["sel_z"].to_numpy(dtype=np.float64)
        o = np.lexsort((dd, np.where(np.isnan(z), np.inf, -z), np.isnan(z), line))
        g = line[o]
        pos, keep = self._first_k(g, MAP_N_LINE_CARD)
        rank = self._comp_rank(g, (np.where(np.isnan(z[o]), np.inf, -z[o]),))
        sel = o[keep]
        sub = t.iloc[sel]
        ids = self.ids_at(("dd", "line"), [sub["dd"].to_numpy(), sub["line"].to_numpy()])
        num, xr = self.flag_split(ids)
        num = self.codes.note(num)
        self.xcodes.note(xr)
        self.line_dd = {"line": sub["line"].astype(int).tolist(), "pos": (pos[keep] + 1).tolist(),
                        "rank": rank[keep].tolist(), "dd": sub["dd"].astype(int).tolist(),
                        **{c: sub[c].to_numpy(dtype=np.float64) for c in LINE_DD_COLS}, "flags": num}   # Csr
        nl = int(self.line_frame["line"].max()) + 1 if len(self.line_frame) else 0
        n = np.bincount(line, minlength=nl)
        nn = np.bincount(line[np.isnan(z)], minlength=nl)          # R4: NaN sel_z counted in the k of N line
        lk = self.line_frame["line"].astype(int).tolist()
        self.line_dd_n = [int(n[k]) if k < len(n) else 0 for k in lk]
        self.line_dd_nan = [int(nn[k]) if k < len(nn) else 0 for k in lk]

    # ------------------------------------------------------------------ Phase B
    def blocks(self):
        """Key ranges of 256 tokens: the row groups of tables/gene_dd_parts.json when present, else fixed blocks."""
        pj = _p(self.out, "tables/gene_dd_parts.json")
        res = []
        if os.path.exists(pj):
            parts = S.read_json_strict(pj)
            for rg in parts.get("row_groups") or []:
                res.append((int(rg["key_lo"]), int(rg["key_hi"])))
        if not res or res[0][0] != 0 or res[-1][1] != self.G - 1:
            res = [(c, min(self.G, c + BLOCK) - 1) for c in range(0, self.G, BLOCK)]
        return res

    def phase_b(self):
        out, G = self.out, self.G
        gcols = check(out, GENE_DD, ["col", "dd", "lfc", "lfc_W0", "z", "z_unscaled", "log10_q_up", "log10_q_down",
                                     "log10_q_up_unscaled", "log10_q_down_unscaled", "call", "call_unscaled",
                                     "n_lines_up", "n_lines_down", "n_lines_up_unscaled", "n_lines_down_unscaled",
                                     "n_lines_with_value", "lfc_vs_dmso", "lfc_vs_dmso_W0", "n_wells", "flag_ids"])
        lcols = check(out, LINE_EFFECTS, ["col"] + list(LINE_COLS))
        rcols = check(out, RELATIONS, ["col_a", "col_b", "of_n", "flag_ids"] + list(PARTNER_COLS))
        self.counts = {k: np.zeros(G, dtype=np.int64) for k in ("n_dd_z_pos", "n_dd_z_neg", "n_dd_z_zero",
                                                                 "n_dd_z_nan", "up_tied_beyond", "down_tied_beyond",
                                                                 "lines_n", "lines_nan", "lines_tied_beyond",
                                                                 "partners_n")}
        self.tables["drugs"] = Table("drugs", ("col", "sign", "pos", "rank") + DRUG_COLS + ("flags",))
        self.tables["lines"] = Table("lines", ("col", "pos", "rank") + LINE_COLS + ("flags",))
        self.tables["partners"] = Table("partners", ("col",) + PARTNER_COLS + ("flags",))
        self.xpairs = []                # per block: lo * G + hi of the shown partner pairs (int64)
        self.drug_rows_shown = []
        for c0, c1 in self.blocks():
            with np.errstate(invalid="ignore"):
                self._drug_block(c0, c1, common.read_rows(out, GENE_DD, gcols, key_range=(c0, c1)))
                self._line_block(c0, c1, common.read_rows(out, LINE_EFFECTS, lcols, key_range=(c0, c1)))
                self._partner_block(c0, c1, common.read_rows(out, RELATIONS, rcols, key_range=(c0, c1)))

    @staticmethod
    def _first_k(groups, k):
        """groups sorted ascending: position of each row in its group (0-based) and the mask of the first k."""
        if not len(groups):
            return np.zeros(0, dtype=np.int64), np.zeros(0, dtype=bool)
        start = np.searchsorted(groups, groups, "left")
        pos = np.arange(len(groups)) - start
        return pos, pos < k

    @staticmethod
    def _same_as_previous(groups, keys):
        """Per row (sorted by group, then the keys): True when its group and every one of its order keys equal those
        of the row before (MAP-R3: each key compared on its own, never a sum of keys)."""
        same = groups[1:] == groups[:-1]
        for v in keys:
            same &= v[1:] == v[:-1]
        return np.r_[False, same]

    @classmethod
    def _comp_rank(cls, groups, keys):
        """Competition rank (1, 2, 2, 4) of rows sorted by (group, keys) inside each group; keys: a tuple of arrays."""
        n = len(groups)
        rank = np.ones(n, dtype=np.int64)
        if not n:
            return rank
        start = np.searchsorted(groups, groups, "left")
        pos = np.arange(n) - start
        same = cls._same_as_previous(groups, keys)
        r = pos + 1
        for i in np.flatnonzero(same).tolist():          # ties take the rank of the first row of the run
            r[i] = r[i - 1]
        rank[:] = r
        return rank

    def _tied_beyond(self, groups, keys, keep, k):
        """Per group: rows beyond the first k equal on every order key to row k (0 when the list is not cut)."""
        res = {}
        if not len(groups):
            return res
        start = np.searchsorted(groups, groups, "left")
        pos = np.arange(len(groups)) - start
        same = self._same_as_previous(groups, keys)
        last = np.flatnonzero(pos == k - 1)
        for i in last.tolist():
            j = i + 1
            while j < len(groups) and same[j]:
                j += 1
            if j - i - 1:
                res[int(groups[i])] = j - i - 1
        return res

    def _drug_block(self, c0, c1, df):
        col = df["col"].to_numpy(dtype=np.int64)
        z = df["z"].to_numpy(dtype=np.float64)
        cnt = self.counts
        for name, m in (("n_dd_z_pos", z > 0), ("n_dd_z_neg", z < 0), ("n_dd_z_zero", z == 0),
                        ("n_dd_z_nan", np.isnan(z))):
            cnt[name] += np.bincount(col[m], minlength=self.G)[:self.G]
        dd = df["dd"].to_numpy(dtype=np.int64)
        sels, signs, poss, ranks = [], [], [], []
        for sign, tb in ((1, "up_tied_beyond"), (-1, "down_tied_beyond")):
            m = np.flatnonzero((z * sign) > 0)
            v = -sign * z[m]                                   # ascending sort key: z desc for up, asc for down
            o = m[np.lexsort((dd[m], v, col[m]))]
            g = col[o]
            pos, keep = self._first_k(g, MAP_N_DRUGS)
            rank = self._comp_rank(g, (-sign * z[o],))
            for cc, t in self._tied_beyond(g, (-sign * z[o],), keep, MAP_N_DRUGS).items():
                cnt[tb][cc] = t
            sels.append(o[keep])
            signs.append(np.full(int(keep.sum()), sign, dtype=np.int64))
            poss.append(pos[keep] + 1)
            ranks.append(rank[keep])
        sel, sign, pos, rank = (np.concatenate(x) for x in (sels, signs, poss, ranks))
        o = np.lexsort((pos, -sign, col[sel]))                   # rows in col order, sign 1 first, then position
        sel, sign, pos, rank = sel[o], sign[o], pos[o], rank[o]
        sub = df.iloc[sel]
        up = sign > 0
        stored = self.stored_ids(sub["flag_ids"])
        ids = self.ids_at(("dd", "gene"), [sub["dd"].to_numpy(), sub["col"].to_numpy()], stored)
        num = self.note_rows(ids, "dd_gene", sub["dd"].to_numpy(), sub["col"].to_numpy())
        del ids, stored
        self.drug_rows_shown.append(np.stack([sub["dd"].to_numpy(dtype=np.int64), sub["col"].to_numpy(dtype=np.int64)]))
        toks = {"col": _int_tokens(sub["col"]), "sign": _int_tokens(sign), "pos": _int_tokens(pos),
                "rank": _int_tokens(rank), "dd": _int_tokens(sub["dd"])}
        for c in ("lfc", "lfc_W0", "z", "z_unscaled", "lfc_vs_dmso", "lfc_vs_dmso_W0"):
            toks[c] = _float_tokens(sub[c], 3)
        pick = lambda a, b: np.where(up, sub[a].to_numpy(dtype=np.float64), sub[b].to_numpy(dtype=np.float64))  # noqa
        toks["log10_q"] = _float_tokens(pick("log10_q_up", "log10_q_down"), 3)
        toks["log10_q_unscaled"] = _float_tokens(pick("log10_q_up_unscaled", "log10_q_down_unscaled"), 3)
        toks["call"] = _int_tokens(sub["call"])
        toks["call_unscaled"] = _int_tokens(sub["call_unscaled"])
        toks["n_lines"] = _int_tokens(pick("n_lines_up", "n_lines_down"))
        toks["n_lines_unscaled"] = _int_tokens(pick("n_lines_up_unscaled", "n_lines_down_unscaled"))
        toks["n_lines_with_value"] = _int_tokens(sub["n_lines_with_value"])
        toks["n_wells"] = _int_tokens(sub["n_wells"])
        toks["flags"] = num
        self.tables["drugs"].add(c0, c1, toks, keep=("flags",))

    def _line_block(self, c0, c1, df):
        col = df["col"].to_numpy(dtype=np.int64)
        line = df["line"].to_numpy(dtype=np.int64)
        tot = (df["n_dd_up"].to_numpy(dtype=np.float64) + df["n_dd_down"].to_numpy(dtype=np.float64))
        sd = df["response_sd"].to_numpy(dtype=np.float64)
        tot_k = np.where(np.isnan(tot), np.inf, -tot)
        sd_k = np.where(np.isnan(sd), np.inf, -sd)
        o = np.lexsort((line, sd_k, tot_k, col))
        g = col[o]
        pos, keep = self._first_k(g, MAP_N_LINES)
        val = (tot_k[o], sd_k[o])                              # MAP-R3: the two order keys, compared one by one
        rank = self._comp_rank(g, val)
        self.counts["lines_n"] += np.bincount(col, minlength=self.G)[:self.G]
        nan_k = np.isnan(tot) | np.isnan(sd)                   # R4: rows with a NaN order value (sorted last)
        self.counts["lines_nan"] += np.bincount(col[nan_k], minlength=self.G)[:self.G]
        for cc, t in self._tied_beyond(g, val, keep, MAP_N_LINES).items():
            self.counts["lines_tied_beyond"][cc] = t
        sel = o[keep]
        sub = df.iloc[sel]
        ids = self.ids_at(("line", "gene"), [sub["line"].to_numpy(), sub["col"].to_numpy()])
        num = self.note_rows(ids, "line_gene", sub["line"].to_numpy(), sub["col"].to_numpy())
        del ids
        toks = {"col": _int_tokens(sub["col"]), "pos": _int_tokens(pos[keep] + 1), "rank": _int_tokens(rank[keep])}
        for c in LINE_COLS:
            if c in LINE_INT_COLS:                              # -1 of best_*_dd as stored (none); NaN as null
                toks[c] = _int_or_null_tokens(sub[c])
            elif c == "expressed":
                toks[c] = _bool_tokens(sub[c].fillna(False))
            else:
                toks[c] = _float_tokens(sub[c], 3)
        toks["flags"] = num
        self.tables["lines"].add(c0, c1, toks, keep=("flags",))

    def _partner_block(self, c0, c1, df):
        a = df["col_a"].to_numpy(dtype=np.int64)
        b = df["col_b"].to_numpy(dtype=np.int64)
        rk = df["rank"].to_numpy(dtype=np.int64)
        hr = df["half_rule_code"].to_numpy(dtype=np.int64)
        bad = ~np.isin(hr, (0, 1, 2))
        if bad.any():                                              # MAP-38
            i = int(np.flatnonzero(bad)[0])
            raise RuntimeError(f"map: {RELATIONS} row ({a[i]}, {b[i]}) has half_rule_code {hr[i]} (not 0, 1, 2)")
        of_n = df["of_n"].to_numpy(dtype=np.int64)
        if len(a):
            self.counts["partners_n"][a] = of_n
        o = np.lexsort((b, rk, a))
        pos, keep = self._first_k(a[o], MAP_N_PARTNERS)
        sel = o[keep]
        sub = df.iloc[sel]
        sa, sb = sub["col_a"].to_numpy(dtype=np.int64), sub["col_b"].to_numpy(dtype=np.int64)
        stored = self.stored_ids(sub["flag_ids"])
        ids = self.ids_at(("gene", "gene_b"), [sa, sb], stored)
        rev = self.fx.ids(("gene", "gene_b"), [sb, sa])
        ids = [sorted(set(x) | set(y)) for x, y in zip(ids, rev)]
        num = self.note_rows(ids, "pair", sa, sb, level="pair")
        del ids, rev, stored
        self.xpairs.append(np.minimum(sa, sb) * np.int64(self.G) + np.maximum(sa, sb))
        toks = {"col": _int_tokens(sa), "col_b": _int_tokens(sb), "rank": _int_tokens(sub["rank"]),
                "rank_tie_group": _int_tokens(sub["rank_tie_group"]),
                "same_sign_halves": _bool_tokens(sub["same_sign_halves"].fillna(False)),
                "half_rule_code": _int_tokens(sub["half_rule_code"])}
        for c in ("cos", "z_gene", "cos_half1", "cos_half2"):
            toks[c] = _float_tokens(sub[c], 3)
        toks["fdr"] = _float_tokens(sub["fdr"], 2)
        toks["flags"] = num
        self.tables["partners"].add(c0, c1, toks, keep=("flags",))

    # ------------------------------------------------------------------ Phase C: the tour (MAP-31..-34)
    def phase_c(self):
        out = self.out
        self.tour = {"k": 0, "cols": [], "q": ""}
        self.tour_meta = {"reason": "", "k": 0, "rows": 0, "rows_nan_left_out": 0, "scale": [], "var_pct": [],
                          "rule": "q = round(v / s * 127), s = max abs v of the axis over the tour rows (int8)"}
        self.tour_genes = {"axis": [], "sign": [], "pos": [], "col": [], "value": []}
        self.tour_dds = {"axis": [], "sign": [], "pos": [], "dd": [], "value": []}
        if not _exists(out, GENE_UNIT):
            self.tour_meta["reason"] = "missing"
            self.absent.add(GENE_UNIT)
            return
        try:
            with S.open_maps(out, [GENE_UNIT]) as maps:
                U = maps[GENE_UNIT]
                R, K = int(U.shape[0]), int(U.shape[1])
                if R < self.G:
                    self.tour_meta["reason"] = "rows R < max col + 1"
                    return
                cols = np.flatnonzero(self.drawn)
                V = np.zeros((len(cols), K), dtype=np.float32)
                for s0 in range(0, len(cols), 4096):
                    V[s0:s0 + 4096] = np.asarray(U[cols[s0:s0 + 4096]], dtype=np.float32)
                Uall = np.zeros((self.G, K), dtype=np.float32)
                for s0 in range(0, self.G, 4096):
                    Uall[s0:s0 + 4096] = np.asarray(U[s0:s0 + 4096], dtype=np.float32)
        except (OSError, ValueError) as e:
            self.tour_meta["reason"] = "not readable"
            self.nan_counts["tour_read_error"] = 1
            common.log(f"  map: {GENE_UNIT} not readable ({type(e).__name__}): the tour is left out")
            return
        fin = np.all(np.isfinite(V), axis=1)
        self.tour_meta["rows_nan_left_out"] = int((~fin).sum())
        cols, V = cols[fin], V[fin]
        sc = np.abs(V).max(axis=0) if len(V) else np.zeros(K, dtype=np.float32)
        sc = np.where(sc > 0, sc, 1.0).astype(np.float64)
        q = np.clip(np.rint(V.astype(np.float64) / sc * 127), -127, 127).astype(np.int8)
        import base64
        self.tour = {"k": K, "cols": [int(c) for c in cols], "q": base64.b64encode(q.tobytes()).decode("ascii")}
        sv = S.array_rows(out, SINGULAR).astype(np.float64) if _exists(out, SINGULAR) else np.full(K, np.nan)
        tot = float(np.nansum(sv ** 2))
        self.tour_meta.update({"k": K, "rows": int(len(cols)), "scale": [float(f"{v:.6g}") for v in sc],
                               "var_pct": [float(f"{100 * v * v / tot:.4g}") if tot > 0 and np.isfinite(v) else None
                                           for v in sv[:K]]})
        # the ends of each axis: tokens with a finite vector and drug-doses by their coordinate (MAP-31)
        fin_all = np.all(np.isfinite(Uall), axis=1) & (np.abs(Uall).sum(axis=1) > 0)
        gc = np.flatnonzero(fin_all)
        Dv = S.array_rows(out, DD_VECTORS) if _exists(out, DD_VECTORS) else np.zeros((0, K), dtype=np.float32)
        for a in range(K):
            for sign in (1, -1):
                order, _rank, _nn = S.ordered(Uall[gc, a], gc, descending=(sign == 1))
                for k, i in enumerate(order[:MAP_TOUR_ENDS_GENES].tolist()):
                    for key, v in (("axis", a), ("sign", sign), ("pos", k + 1), ("col", int(gc[i])),
                                   ("value", float(Uall[gc[i], a]))):
                        self.tour_genes[key].append(v)
                if Dv.shape[0] and Dv.shape[1] > a:
                    order, _rank, _nn = S.ordered(Dv[:, a], np.arange(Dv.shape[0]), descending=(sign == 1))
                    for k, d in enumerate(order[:MAP_TOUR_ENDS_DD].tolist()):
                        for key, v in (("axis", a), ("sign", sign), ("pos", k + 1), ("dd", int(d)),
                                       ("value", float(Dv[d, a]))):
                            self.tour_dds[key].append(v)
        self.tour_counts = {"genes_with_vector": int(len(gc)), "dd_with_vector": int(Dv.shape[0])}
        del Uall, V

    # ------------------------------------------------------------------ Phase D: flags, tables, xref, stamp
    def _flag_list(self, codes: FlagCodes, xref=False):
        """(rows of the flag list, {id: code}) of the ids shown, in id order."""
        ids = codes.used_ids()
        idx = {fid: i for i, fid in enumerate(ids)}
        rows = {"code": [], "id": [], "level": [], "stage": [], "source": [], "rule": [], "template": [],
                "thresholds": [], "fields": []}
        if not xref:
            self.thr_in_effect = {}
        for fid in ids:
            e = self.fx.reg[fid]
            thr = self._thresholds(fid, e)
            if not xref:
                self.thr_in_effect[fid] = thr
            rule = e.rule
            try:
                rule = e.rule.format(**thr) if thr else e.rule
            except (KeyError, IndexError, ValueError):
                rule = e.rule
            for k, v in (("code", idx[fid]), ("id", fid), ("level", ",".join(e.level)), ("stage", e.stage),
                         ("source", str(e.source)), ("rule", rule), ("template", e.template),
                         ("thresholds", "; ".join(f"{k} = {common.fmt_num(v, 6)}" for k, v in sorted(thr.items()))),
                         ("fields", ",".join(sorted(e.fields)))):
                rows[k].append(v)
        return rows, idx

    def _thresholds(self, fid, e):
        """The thresholds in effect of a flag: the producing stage's info.json flag_thresholds record."""
        st = e.stage
        rel = f"{common.STAGE_DIRS.get(st, st)}/info.json"
        cache = getattr(self, "_thr_cache", None)
        if cache is None:
            cache = self._thr_cache = {}
        if rel not in cache:
            try:
                cache[rel] = (S.read_json_strict(_p(self.out, rel)) or {}).get("flag_thresholds") or {} \
                    if _exists(self.out, rel) else {}
            except (OSError, ValueError):
                cache[rel] = {}
            if st == "xref" and not cache[rel]:
                rec = {}
                for pr in ("xref/effects/info.json", "xref/crossref/info.json", "xref/genotype/info.json"):
                    if _exists(self.out, pr):
                        rec.update((S.read_json_strict(_p(self.out, pr)) or {}).get("flag_thresholds") or {})
                cache[rel] = rec
        rec = cache[rel].get(fid) or {}
        return {k: S.json_value(v) for k, v in sorted(rec.items())}

    def _records(self, codes: FlagCodes, idx):
        """The record fields of the record flags at the rows shown: one row per (level, k1, k2, flag), sorted."""
        rows = {"level": [], "k1": [], "k2": [], "flag": [], "values": []}
        levels = sorted({r[0] for r in codes.records})
        for level in levels:
            parts = [r for r in codes.records if r[0] == level]
            k1 = np.concatenate([r[1] for r in parts])
            k2 = np.concatenate([r[2] for r in parts])
            fc = np.concatenate([r[3] for r in parts]).astype(np.int64)
            u = np.unique(np.stack([k1, k2, fc], axis=1), axis=0)      # sorted by k1, k2, registry code (id order)
            single = level != "pair"
            for a, b, f in u.tolist():
                fid = codes.ids[f]
                rec = self.fx.record(fid, (a,) if single else (a, b))
                if level == "pair" and not rec:
                    rec = self.fx.record(fid, (b, a))
                if not rec:
                    continue
                for k, v in (("level", level), ("k1", int(a)), ("k2", int(b)), ("flag", idx[fid]),
                             ("values", json.dumps(rec, sort_keys=True, separators=(",", ":"), allow_nan=False))):
                    rows[k].append(v)
        return rows

    def phase_d(self):
        self.flag_rows, fidx = self._flag_list(self.codes)
        self.xflag_rows, xidx = self._flag_list(self.xcodes, xref=True)
        dense = self.codes.dense(fidx)
        codes = lambda c: c.tokens(dense)  # noqa: E731
        for name in ("drugs", "lines", "partners"):
            self.tables[name].finish("flags", codes)
        # genes (G rows, col order)
        gt = Table("genes", ("col", "label", "symbol", "token_id", "reads_total", "gene_key_tie_group", "x", "y", "xs",
                             "ys", "xm", "ym",
                             "xsm", "ysm", "module", "side_code", "arm_code", "axis_proj", "member_order", "degree",
                             "pooled_cpm", "n_dd_with_value", "n_dd_up", "n_dd_down", "n_dd_up_unscaled",
                             "n_dd_down_unscaled", "n_dd_z_pos", "n_dd_z_neg", "n_dd_z_zero", "n_dd_z_nan",
                             "up_tied_beyond", "down_tied_beyond", "lines_n", "lines_nan", "lines_tied_beyond",
                             "partners_n", "n_lines_expressing", "in_fit", "n_responsive_contexts", "why", "flags"))
        gf, gc, cnt = self.genes_frame, self.gene_cols, self.counts
        for c0, c1 in self.blocks():
            s = slice(c0, c1 + 1)
            toks = {"col": _int_tokens(gf["col"].to_numpy()[s]), "label": _str_tokens(gf["label"].to_numpy()[s]),
                    "symbol": _str_tokens(gf["symbol"].to_numpy()[s]),
                    "token_id": _int_tokens(gf["token_id"].to_numpy()[s]),
                    "reads_total": _int_tokens(gf["reads_total"].to_numpy()[s]),
                    "gene_key_tie_group": _int_tokens(gf["gene_key_tie_group"].to_numpy()[s])}
            for c in ("x", "y", "xs", "ys", "xm", "ym", "xsm", "ysm", "axis_proj", "pooled_cpm"):
                toks[c] = _float_tokens(np.asarray(gc[c], dtype=np.float64)[s], 3)
            for c in ("module", "side_code", "arm_code", "member_order", "degree"):
                toks[c] = _int_tokens(np.asarray(gc[c])[s])
            for c in ("n_dd_with_value", "n_dd_up", "n_dd_down", "n_dd_up_unscaled", "n_dd_down_unscaled",
                      "n_lines_expressing"):
                toks[c] = _int_or_null_tokens(np.asarray(gc[c], dtype=np.float64)[s])
            for c in ("n_dd_z_pos", "n_dd_z_neg", "n_dd_z_zero", "n_dd_z_nan", "up_tied_beyond", "down_tied_beyond",
                      "lines_n", "lines_nan", "lines_tied_beyond", "partners_n"):
                toks[c] = _int_tokens(cnt[c][s])
            toks["in_fit"] = _bool_tokens(np.asarray(gc["in_fit"])[s])
            toks["n_responsive_contexts"] = _int_or_null_tokens(np.asarray(gc["n_responsive_contexts"],
                                                                           dtype=np.float64)[s])
            toks["why"] = _int_or_null_tokens(self.why[s])
            toks["flags"] = codes(self.gene_codes.take(np.arange(c0, c1 + 1)))
            gt.add(c0, c1, toks)
        self.tables = {"genes": gt, **self.tables}
        self._small_tables(fidx, codes)
        self.xref_data = self._xref(xidx)

    def _small_tables(self, fidx, codes):
        md = self.mod_rows
        mt = Table("modules", ("module", "n_genes", "n_plus", "n_minus", "mean_cos_between_arms", "arms_opposite",
                               "n_dd_with_value", "n_dd_nan", "colour", "flags"))
        mids = md["module"].to_numpy(dtype=np.int64)
        mt.add(0, 0, {"module": _int_tokens(mids), "n_genes": _int_tokens(md["n_genes"]),
                      "n_plus": _int_tokens(md["n_plus"]), "n_minus": _int_tokens(md["n_minus"]),
                      "mean_cos_between_arms": _float_tokens(md["mean_cos_between_arms"], 3),
                      "arms_opposite": _bool_tokens(md["arms_opposite"].fillna(False)),
                      "n_dd_with_value": _int_tokens(md["n_dd_with_value"]), "n_dd_nan": _int_tokens(self.mod_nan),
                      "colour": _int_tokens(mids % len(MAP_PALETTE)),
                      "flags": codes(self.mod_flags)})
        mm = Table("module_members", ("module", "arm_code", "pos", "col", "member_order", "axis_proj"))
        r = self.members
        mm.add(0, 0, {"module": _int_tokens(r["module"]), "arm_code": _int_tokens(r["arm_code"]),
                      "pos": _int_tokens(r["pos"]), "col": _int_tokens(r["col"]),
                      "member_order": _int_tokens(r["member_order"]), "axis_proj": _float_tokens(r["axis_proj"], 3)})
        r = self.mod_drugs
        dtab = Table("module_drugs", ("module", "sign", "pos", "rank", "dd", "z", "z_unscaled"))
        dtab.add(0, 0, {"module": _int_tokens(r["module"]), "sign": _int_tokens(r["sign"]),
                        "pos": _int_tokens(r["pos"]), "rank": _int_tokens(r["rank"]), "dd": _int_tokens(r["dd"]),
                        "z": _float_tokens(r["z"], 3), "z_unscaled": _float_tokens(r["z_unscaled"], 3)})
        e = self.edges
        et = Table("edges", ("col_a", "col_b", "cos", "half_rule_code"))
        et.add(0, 0, {"col_a": _int_tokens(e["col_a"]), "col_b": _int_tokens(e["col_b"]),
                      "cos": _float_tokens(e["cos"], 3), "half_rule_code": _int_tokens(e["half_rule_code"])})
        dd = self.dd_frame
        ddt = Table("dd", ("dd", "drug_rank", "drug", "dose", "conc", "unit", "is_vehicle", "n_wells", "n_genes_up",
                           "n_genes_down", "n_genes_up_unscaled", "n_genes_down_unscaled", "flags"))
        ddt.add(0, 0, {"dd": _int_tokens(dd["dd"]), "drug_rank": _int_tokens(dd["drug_rank"]),
                       **{c: _int_or_null_tokens(dd[c]) for c in ("n_genes_up", "n_genes_down",
                                                                  "n_genes_up_unscaled", "n_genes_down_unscaled")},
                       "drug": _str_tokens(dd["drug"]), "dose": _str_tokens(dd["dose"]),
                       "conc": _float_tokens(dd["conc"], 6), "unit": _str_tokens(dd["unit"]),
                       "is_vehicle": _bool_tokens(dd["is_vehicle"].fillna(False)),
                       "n_wells": _int_or_null_tokens(dd["n_wells"]), "flags": codes(self.dd_flags)})
        li = self.line_frame
        lt = Table("lines_meta", ("line", "cell_name", "cell_line_id", "line_dd_n", "line_dd_nan", "flags"))
        lt.add(0, 0, {"line": _int_tokens(li["line"]), "cell_name": _str_tokens(li["cell_name"]),
                      "line_dd_n": _int_tokens(self.line_dd_n), "line_dd_nan": _int_tokens(self.line_dd_nan),
                      "cell_line_id": _str_tokens(li["cell_line_id"]), "flags": codes(self.line_flags)})
        dr = self.drug_frame
        rt = Table("drug_meta", ("drug_rank", "drug", "is_vehicle", "flags"))
        rt.add(0, 0, {"drug_rank": _int_tokens(dr["drug_rank"]), "drug": _str_tokens(dr["drug"]),
                      "is_vehicle": _bool_tokens(dr["is_vehicle"].fillna(False)),
                      "flags": codes(self.drug_flags)})
        tg = Table("tour_genes", ("axis", "sign", "pos", "col", "value"))
        r = self.tour_genes
        tg.add(0, 0, {"axis": _int_tokens(r["axis"]), "sign": _int_tokens(r["sign"]), "pos": _int_tokens(r["pos"]),
                      "col": _int_tokens(r["col"]), "value": _float_tokens(r["value"], 3)})
        td = Table("tour_dds", ("axis", "sign", "pos", "dd", "value"))
        r = self.tour_dds
        td.add(0, 0, {"axis": _int_tokens(r["axis"]), "sign": _int_tokens(r["sign"]), "pos": _int_tokens(r["pos"]),
                      "dd": _int_tokens(r["dd"]), "value": _float_tokens(r["value"], 3)})
        r = self.line_dd
        ld = Table("line_dd", ("line", "pos", "rank", "dd") + LINE_DD_COLS + ("flags",))
        ld.add(0, 0, {"line": _int_tokens(r["line"]), "pos": _int_tokens(r["pos"]), "rank": _int_tokens(r["rank"]),
                      "dd": _int_tokens(r["dd"]),
                      **{c: (_int_or_null_tokens(r[c]) if c.startswith("n_genes") else _float_tokens(r[c], 3))
                         for c in LINE_DD_COLS},
                      "flags": codes(r["flags"])})
        fl = Table("flag_list", tuple(self.flag_rows))
        fl.add(0, 0, {k: (_int_tokens(v) if k == "code" else _str_tokens(v)) for k, v in self.flag_rows.items()})
        rec = self._records(self.codes, fidx)
        fr = Table("flag_records", ("level", "k1", "k2", "flag", "values"))
        fr.add(0, 0, {"level": _str_tokens(rec["level"]), "k1": _int_tokens(rec["k1"]), "k2": _int_tokens(rec["k2"]),
                      "flag": _int_tokens(rec["flag"]), "values": _str_tokens(rec["values"])})
        for t in (mt, mm, dtab, et, ddt, lt, rt, tg, td, ld, fl, fr):
            self.tables[t.name] = t

    # ------------------------------------------------------------------ cross-references (R1, R2; xref.js)
    def _xread(self, rel, columns=None):
        """A cross-reference file read through xref_registry (R1); None and a count in inputs_absent when absent."""
        if not _exists(self.out, rel):
            self.absent.add(rel)
            return None
        if columns is not None:
            p = _p(self.out, rel)
            have = set(pq.read_schema(p).names) if p.endswith(".parquet") else set(S._columns_of(p))
            columns = [c for c in columns if c in have]
        return xref_registry.read(self.out, rel, CONSUMER, columns=columns)

    def suite_lists(self) -> bool:
        """with_suite_lists as the xref stage recorded it (xref/info.json, top level or its parts' options)."""
        if not _exists(self.out, "xref/info.json"):
            return False
        d = S.read_json_strict(_p(self.out, "xref/info.json")) or {}
        if d.get("with_suite_lists"):
            return True
        return any(bool(((p or {}).get("options") or {}).get("with_suite_lists"))
                   for p in (d.get("parts") or {}).values() if isinstance(p, dict))

    def _xref(self, xidx) -> dict:
        """The cross-reference object of xref.js; large keys hold Col columns, encoded in chunks when written
        (MAP-R5)."""
        res = {}
        g = self._xread("reference/genes.parquet", ["col", "hgnc_symbol", "hgnc_name", "location", "aliases",
                                                    "prev_symbols", "hgnc_matched_by", "protein_name",
                                                    "function_full", "function_chars"])
        if g is not None:
            _unique_key(g, "col", "reference/genes.parquet")
            g = g.sort_values("col").reset_index(drop=True)
            txt, tot, refs = [], [], []
            for v in g["function_full"].tolist() if "function_full" in g else [""] * len(g):
                t, n, r = _snippet_cut(v, MAP_FN_CHARS)
                txt.append(t)
                tot.append(n)
                refs.append(r)
            if "function_full" in g:
                g = g.drop(columns=["function_full"])
            res["genes"] = {"col": Col(g["col"].to_numpy(dtype=np.int64)), "function": Col(txt),
                            "function_chars": Col(np.asarray(tot, dtype=np.int64)),
                            "references_left_out": Col(np.asarray(refs, dtype=np.int64)),
                            **{c: Col(g[c], _str_or_value) for c in ("hgnc_symbol", "hgnc_name", "location",
                                                                     "aliases", "prev_symbols", "hgnc_matched_by",
                                                                     "protein_name") if c in g}}
        rel = "xref/crossref/gene_pairs.parquet"
        want = np.unique(np.concatenate(self.xpairs)) if self.xpairs else np.zeros(0, dtype=np.int64)
        if len(want) and _exists(self.out, rel):
            if xref_registry.covering_use(CONSUMER, rel) is None:
                raise xref_registry.UnregisteredRead(f"{CONSUMER} registered no XrefUse covering {rel}")
            cols = ["col_lo", "col_hi", "same_chrom", "distance_bp", "same_strand", "string_score", "n_shared_sets",
                    "shared_hgnc_group", "paralogue_identity_max", "pseudogene_name_rule"]
            got = []
            for c0, c1 in self.blocks():
                t = common.read_rows(self.out, rel, cols, key_range=(c0, c1))
                k = t["col_lo"].to_numpy(dtype=np.int64) * self.G + t["col_hi"].to_numpy(dtype=np.int64)
                got.append(t[np.isin(k, want)])
            pr = pd.concat(got, ignore_index=True).sort_values(["col_lo", "col_hi"]).reset_index(drop=True)
            del got
            res["pairs"] = {c: Col(pr[c]) for c in cols}
        elif not _exists(self.out, rel):
            self.absent.add(rel)
        d = self._xread("xref/crossref/dds.parquet", ["dd", "drug_rank", "targets", "moa-broad", "moa-fine",
                                                      "human-approved", "clinical-trials", "pubchem_cid",
                                                      "chembl_parent", "chembl_pref_name", "moa_texts", "action_types",
                                                      "atc_codes", "tahoe_targets", "chembl_human_targets"])
        if d is not None:
            d = d.sort_values("dd")
            res["dds"] = {c: [S.json_value(v) for v in d[c].tolist()] for c in d.columns}
        m = None
        if _exists(self.out, "validation/modules.csv"):       # the validate stage's file (STAGE_READS), xref values
            S.check_inputs(self.out, "validation/modules.csv", ["module"])
            m = pd.read_csv(_p(self.out, "validation/modules.csv"))
        else:
            self.absent.add("validation/modules.csv")
        if m is not None:
            _unique_key(m, "module", "validation/modules.csv")
            m = m.sort_values("module")
            src = ["published", "hallmark", "reactome", "hgnc_group", "other"]
            if self._validation_suite():
                src.append("suite")
            cols = ["module"] + [f"best_{s}_{f}" for s in src for f in ("vlist", "arm_code", "overlap", "fold",
                                                                         "log10_p", "log10_q", "n_tied")]
            cols = [c for c in cols if c in m.columns]
            res["modules"] = {c: [S.json_value(v) for v in m[c].tolist()] for c in cols}
        li = self._xread("xref/genotype/lines.parquet", ["line", "recorded", "n_records", "n_genes_recorded", "organ"])
        if li is not None:
            li = li.sort_values("line")
            res["lines"] = {c: [S.json_value(v) for v in li[c].tolist()] for c in li.columns}
        rc = self._xread("xref/genotype/records.parquet", ["line", "record_digest", "rec_gene", "rec_zygosity",
                                                           "rec_variant_type", "rec_change"])
        if rc is not None:
            rc = rc.sort_values([c for c in ("line", "record_digest") if c in rc.columns], kind="stable")
            res["records"] = {c: Col(rc[c].reset_index(drop=True)) for c in rc.columns}
        # the published-list cell-cycle share at the drug-dose rows the page shows (MAP-26)
        if self.drug_rows_shown and _exists(self.out, CC_SHARE):
            if xref_registry.covering_use(CONSUMER, CC_SHARE) is None:
                raise xref_registry.UnregisteredRead(f"{CONSUMER} registered no XrefUse covering {CC_SHARE}")
            pos = np.concatenate(self.drug_rows_shown, axis=1)
            o = np.lexsort((pos[0], pos[1]))
            pos = pos[:, o]
            cc = {"col": Col(pos[1]), "dd": Col(pos[0])}
            for name, rel in (("cc_share", CC_SHARE), ("cc_share_W0", CC_SHARE_W0)):
                v = S._array_points(self.out, rel, (pos[0], pos[1])) if _exists(self.out, rel) else \
                    np.full(pos.shape[1], np.nan)
                cc[name] = Col(np.asarray(v, dtype=np.float64), _g3_or_null)
            res["cc_share"] = cc
        elif not _exists(self.out, CC_SHARE):
            self.absent.add(CC_SHARE)
        if self.suite_lists():
            sc = self._xread("xref/crossref/suite_drug_classes.parquet", ["drug_rank", "class_key", "route",
                                                                          "rule_index", "matched_text"])
            if sc is not None:
                sc = sc.sort_values([c for c in ("drug_rank", "class_key", "route", "rule_index", "matched_text")
                                     if c in sc.columns], kind="stable")
                res["suite_drug_classes"] = {c: [S.json_value(v) for v in sc[c].tolist()] for c in sc.columns}
        # flags computed from cross-references at the rows the page shows (R1, R5): level, keys and the codes
        if self.xrows:
            names = sorted({r[0] for r in self.xrows})
            lv = np.concatenate([np.full(len(r[1]), names.index(r[0]), dtype=np.int64) for r in self.xrows])
            k1 = np.concatenate([r[1] for r in self.xrows])
            k2 = np.concatenate([r[2] for r in self.xrows])
            o = np.lexsort((k2, k1, lv))
            res["xref_flags"] = {"level": Col(lv[o], lambda i: _dump(names[i])), "k1": Col(k1[o]), "k2": Col(k2[o]),
                                 "flags": Col(Csr.concat([r[3] for r in self.xrows]).take(o),
                                              self.xcodes.dense(xidx))}
        else:
            res["xref_flags"] = {"level": [], "k1": [], "k2": [], "flags": []}
        res["xref_flag_list"] = self.xflag_rows
        res["xref_flag_records"] = self._records(self.xcodes, xidx)
        return res

    def _validation_suite(self) -> bool:
        if not _exists(self.out, "validation/info.json"):
            return False
        return bool((S.read_json_strict(_p(self.out, "validation/info.json")) or {}).get("with_suite_lists"))

    # ------------------------------------------------------------------ stamp, vault paths
    def _rules(self):
        out = self.out
        ei = self.info("atlas/effects/info.json") or {}
        ti = self.info("tables/info.json") or {}
        mi = self.info("embed/info.json") or {}
        gi = self.info("graph/info.json") or {}
        ri = self.info("relations/info.json") or {}
        ep, tp, mp, gp = (d.get("parameters") or {} for d in (ei, ti, mi, gi))
        lz = ti.get("line_z_threshold")
        rules = {
            "effects": {k: ep.get(k) for k in ("Q_CUT", "LFC_MIN")},
            "tables": {"line_z_threshold": lz, "line_z_source": "tables/info.json line_z_threshold" if lz is not None
                       else "per-line cut: not recorded", "line_z_expected_chance": ti.get("line_z_expected_chance"),
                       **{k: tp.get(k) for k in ("STRONG_LFC", "TOP_CELLS", "LINE_Z")}},
            "embed": {"min_responsive": (mi.get("options") or {}).get("min_responsive"), "k": mi.get("k"),
                      **{k: mp.get(k) for k in ("HIT_Z", "FIT_MIN_DD", "FIT_MIN_ROWS", "LINE_ACTIVE_Z",
                                                "LINE_ACTIVE_MIN_LINES")}},
            "graph": {**{k: gp.get(k) for k in ("K_EDGES", "MIN_EDGE", "ONE_HALF_EDGE", "LOOSE_COS", "MAX_MODULE",
                                                "MIN_MODULE", "SPLIT_DEPTH", "ARMS_OPPOSITE", "RESOLUTION",
                                                "K_LAYOUT", "TSNE_PERPLEXITY_MAX", "PRESERVE_TOP", "PRESERVE_K")},
                      "counts": gi.get("counts") or {}, "partner_preservation": gi.get("partner_preservation") or {}},
            "relations": {k: ((ri.get("parameters") or {}).get(k)) for k in ("REPRO_FDR", "REPRO_MIN", "TOP")},
        }
        return rules

    def _vault_paths(self):
        rel = "vault/.tahoemap-paths.json"
        if not _exists(self.out, rel):
            self.absent.add(rel)
            return {}
        d = S.read_json_strict(_p(self.out, rel)) or {}
        return {k: d.get(k) or {} for k in ("gene", "dd", "drug", "line", "module", "plate")}

    def stamp(self, site):
        why = {}
        for v in self.why.tolist():
            k = "no_embed_row" if v == float(WHY_NO_EMBED_ROW) else "embed_row"
            why[k] = why.get(k, 0) + 1
        vrec = (common.read_stamp(self.out, "effects") or {}).get("vehicle") or {}
        try:
            from . import comparisons_view as CV
            cmp_state = "run" if CV.load(self.out) is not None else "not run"
        except ImportError:
            cmp_state = "not available"
        return {
            "version": VERSION, "contract": CONTRACT, "run_id": S.run_id(self.out), "site_url": site or "",
            "explorer_base": site or "", "genes_total": int(self.G), "genes_drawn": int(self.drawn.sum()),
            "genes_searchable": int(self.G),
            "counts": {k: int(t.rows) for k, t in sorted(self.tables.items()) if k not in ("flag_list",
                                                                                          "flag_records")},
            "flag_tallies": {"flag_list": int(self.tables["flag_list"].rows),
                             "flag_records": int(self.tables["flag_records"].rows)},
            "inputs_absent": sorted(self.absent), "thresholds": self.thr_in_effect, "params": params_record(),
            "rules": self._rules(), "vehicle": {"rule": vrec.get("rule"), "value": vrec.get("value")},
            "tour": self.tour_meta, "tour_counts": getattr(self, "tour_counts", {}), "edges": self.edge_counts,
            "why_counts": why, "comparisons": cmp_state, "suite_lists": bool(self.suite_lists()),
            "spread_layouts": bool(self.spread), "nan_counts": self.nan_counts}

    # ------------------------------------------------------------------ encoding and parts (MAP-135, -137)
    DATA_ORDER = ("stamp", "genes", "partners", "drugs", "lines", "modules", "module_members", "module_drugs",
                  "edges", "tour", "tour_genes", "tour_dds", "dd", "lines_meta", "drug_meta", "line_dd", "flag_list",
                  "flag_records", "vault")

    def layout(self, site, inline_max, part_max):
        """(inline, part plan, small key texts): the data object inline when its JSON is at most inline_max bytes
        (plan: one selection of every item), else a plan of parts of at most part_max bytes split at the keys and the
        blocks of the per-token tables; each selection is written piece by piece (each data key encoded once:
        MAP-137; no whole text in memory: MAP-R5)."""
        small = {"stamp": self.stamp(site), "tour": self.tour, "vault": self._vault_paths()}
        stexts = {k: json_text(v) for k, v in small.items()}
        items = []                                    # (key, block or None, bytes)
        for k in self.DATA_ORDER:
            if k in small:
                items.append((k, None, len(stexts[k].encode("utf-8")) + len(k) + 4))
            else:
                t = self.tables[k]
                if not t.blocks:
                    items.append((k, None, 2 + len(k) + 4))
                for b in t.blocks:
                    items.append((k, b, t.nbytes(b)))
        total = sum(it[2] for it in items)
        if total <= inline_max:
            return True, [items], stexts
        parts, cur, size = [], [], 0
        for it in items:
            if cur and size + it[2] > part_max:
                parts.append(cur)
                cur, size = [], 0
            cur.append(it)
            size += it[2]
        if cur:
            parts.append(cur)
        return False, parts, stexts

    def obj_pieces(self, sel, stexts):
        """(keys, pieces): the JSON text of one selection of the data object, piece by piece."""
        keys_ = []
        for k, b, _n in sel:
            if not keys_ or keys_[-1][0] != k:
                keys_.append((k, []))
            if b is not None:
                keys_[-1][1].append(b)

        def gen():
            yield "{"
            for i, (k, bl) in enumerate(keys_):
                yield ("," if i else "") + json.dumps(k) + ":"
                if k in stexts:
                    yield stexts[k]
                else:
                    for piece in self.tables[k].pieces(bl):
                        yield _js_safe(piece)
            yield "}"
        return [k for k, _ in keys_], gen()

    # ------------------------------------------------------------------ writing (R14)
    def write_all(self, site, inline_max=None, part_max=None, root=None):
        """Writes the page, xref.js, the parts and index.json to <root>.tmp and swaps it in (root: OUT/map; the
        limits in MiB: MAP_INLINE_MAX_MB, MAP_PART_MAX_MB; tests pass smaller ones). Every file is written piece by
        piece with its bytes and sha256 counted on the way (MAP-R5)."""
        inline_max = int((MAP_INLINE_MAX_MB if inline_max is None else inline_max) * 1024 * 1024)
        part_max = int((MAP_PART_MAX_MB if part_max is None else part_max) * 1024 * 1024)
        final = root or _p(self.out, ROOT)
        tmp = final + ".tmp"
        if os.path.lexists(tmp):
            shutil.rmtree(tmp)
        os.makedirs(os.path.join(tmp, DATA_DIR))
        written = {}

        def put(rel, pieces):
            p = os.path.join(tmp, *rel.split("/"))
            h, n = hashlib.sha256(), 0
            with open(p + ".tmp", "wb") as fh:
                for piece in pieces:
                    data = piece.encode("utf-8")
                    fh.write(data)
                    h.update(data)
                    n += len(data)
            common.replace_file(p + ".tmp", p)
            written[rel] = (n, h.hexdigest())
        inline, plan, stexts = self.layout(site, inline_max, part_max)
        put(XREF_FILE, itertools.chain(("TAHOE_MAP_XREF(",), json_pieces(self.xref_data), (");\n",)))
        index = {"format": 1, "inline": inline, "parts": [], "xref": {}}
        tags = []
        if not inline:
            for n, sel in enumerate(plan, start=1):
                ks, pieces = self.obj_pieces(sel, stexts)
                lo = [b[0] for _k, b, _s in sel if b is not None]
                hi = [b[1] for _k, b, _s in sel if b is not None]
                rng = (min(lo), max(hi)) if lo else None
                rel = f"{DATA_DIR}/part_{n:02d}.js"
                put(rel, itertools.chain((f"TAHOE_MAP_PART({n}, ",), pieces, (");\n",)))
                b, h = written[rel]
                index["parts"].append({"part": n, "file": rel, "bytes": b, "sha256": h, "keys": ks,
                                       "col_lo": rng[0] if rng else None, "col_hi": rng[1] if rng else None})
                tags.append(f'<script src="{rel}"></script>')
        b, h = written[XREF_FILE]
        index["xref"] = {"file": XREF_FILE, "bytes": b, "sha256": h}
        xtag = f'<script src="{XREF_FILE}"></script>'
        pre, post = _TEMPLATE.split("__DATA__")
        if inline:
            _ks, pieces = self.obj_pieces(plan[0], stexts)
            block = itertools.chain(('<script id="tm-data" type="application/json">',),
                                    (x.replace("<", "\\u003c") for x in pieces), ("</script>",))
        else:
            block = ("\n".join(tags),)
        put(PAGE, itertools.chain((pre.replace("__XREF__", xtag),), block, (post.replace("__XREF__", xtag),)))
        index["page"] = {"file": PAGE, "bytes": written[PAGE][0], "sha256": written[PAGE][1]}
        put(INDEX, (json.dumps(index, indent=1, sort_keys=True) + "\n",))
        swap = swap_in(tmp, final)
        return swap, index


def _tree_files(root) -> list:
    res = []
    for r, _d, fs in os.walk(root):
        for f in fs:
            res.append(os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/"))
    return sorted(res)


def _remove_tree(root, errors):
    for r, ds, fs in os.walk(root, topdown=False):
        for f in fs:
            try:
                common.remove_file(os.path.join(r, f))
            except OSError as e:
                errors.append({"path": os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/"),
                               "error": type(e).__name__})
        for d in ds:
            try:
                os.rmdir(os.path.join(r, d))
            except OSError:
                pass
    try:
        os.rmdir(root)
    except OSError:
        pass


def swap_in(tmp, final) -> dict:
    """R14: final -> final.old, tmp -> final, final.old removed; when the first rename raises OSError (a program holds
    a handle inside the folder) each file of tmp is moved over its target with common.replace_file and the files of
    the old folder absent from the new one are removed with common.remove_file, failures listed (FEASIBILITY-14)."""
    old = final + ".old"
    res = {"how": "swap", "errors": [], "stale_not_removed": []}
    if os.path.lexists(old):
        _remove_tree(old, res["stale_not_removed"])
    if not os.path.lexists(final):
        os.rename(tmp, final)
        return res
    try:
        os.rename(final, old)
    except OSError:
        res["how"] = "in place"
        new = _tree_files(tmp)
        for rel in new:
            try:
                dst = os.path.join(final, *rel.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                common.replace_file(os.path.join(tmp, *rel.split("/")), dst)
            except OSError as e:
                res["errors"].append({"path": f"{ROOT}/{rel}", "error": type(e).__name__})
        for rel in sorted(set(_tree_files(final)) - set(new)):
            try:
                common.remove_file(os.path.join(final, *rel.split("/")))
            except OSError as e:
                res["stale_not_removed"].append({"path": f"{ROOT}/{rel}", "error": type(e).__name__})
        _remove_tree(tmp, res["errors"])
        return res
    try:
        os.rename(tmp, final)
    except OSError:
        os.rename(old, final)
        raise
    _remove_tree(old, res["stale_not_removed"])
    return res


def render(data) -> str:
    """The page text with a data object inline (the shell of the stage's page; the cross-references are read from
    gene_map_data/xref.js beside it)."""
    block = '<script id="tm-data" type="application/json">' + json_text(data).replace("<", "\\u003c") + "</script>"
    return _TEMPLATE.replace("__DATA__", block).replace("__XREF__", f'<script src="{XREF_FILE}"></script>')


# ----------------------------------------------------------------------------- stage interface (contract 2.4)
@contextlib.contextmanager
def arrow_reads_lean():
    """For the stage's duration: Arrow decodes on one thread into the system allocator (MAP-R5: with the default
    pool and one decode thread per CPU, the memory of the freed blocks stayed with the process: the measured peak grew
    by about 0.09 GB on the fixture); the previous pool and thread count are restored after."""
    import pyarrow as pa
    pool, cpus = pa.default_memory_pool(), pa.cpu_count()
    try:
        pa.set_memory_pool(pa.system_memory_pool())
        pa.set_cpu_count(1)
        yield
    finally:
        pa.set_memory_pool(pool)
        pa.set_cpu_count(cpus)


def run_stage(out: str, opts) -> dict:
    """Builds OUT/map.tmp/ (the page, xref.js, the parts when the data exceed MAP_INLINE_MAX_MB, index.json) and
    swaps it in; returns the stage info."""
    site = links.site_url(getattr(opts, "site_url", None))
    with arrow_reads_lean():
        b = Builder(out, opts)
        b.phase_a()
        b.phase_b()
        b.phase_c()
        b.phase_d()
        swap, _index = b.write_all(site)
    if S.OPEN_MAPS:
        raise RuntimeError(f"map: {S.OPEN_MAPS} memory maps open at the end of the stage")
    return {"counts": {k: int(t.rows) for k, t in sorted(b.tables.items()) if k not in ("flag_list",
                                                                                       "flag_records")},
            "genes_total": int(b.G), "genes_drawn": int(b.drawn.sum()), "inputs_absent": sorted(b.absent),
            "nan_counts": dict(sorted(b.nan_counts.items())), "tour_reason": b.tour_meta["reason"],
            "edges": b.edge_counts, "swap": swap["how"], "swap_fallback_errors": swap["errors"],
            "stale_not_removed": swap["stale_not_removed"]}


def _folder_bytes(path):
    tot = 0
    for r, _d, fs in os.walk(path):
        for f in fs:
            try:
                tot += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return tot


# bytes of the page files per unit, fitted on generator outputs (D 283, 33-352 modules, K 32) at G 1,222 (page
# 4,109,737 B, xref.js 1,353,356 B) and G 15,422 (49,415,233 B in two parts, 15,854,180 B); test_scale --stages map
# measures them at real width (70-surfaces 4.4)
B_GENE = 3_050                  # genes, partners, drugs, lines, flag records, vault paths per token
B_GENE_PER_K = 1.34             # tour: base64 of one int8 coordinate per axis
B_DD = 80
B_MODULE = 950
B_EDGE = 16.5
B_SHELL = 165_000
B_XREF_GENE = 1_050             # identity, partner pairs, cc_share at the drug rows, xref flag rows per token
B_XREF_DD = 190
# memory of the stage as run_stage runs it (arrow_reads_lean; MAP-R5), measured at G 1,222 (peak 0.224 GB), 5,322
# (0.307 GB) and 15,422 (0.378 GB with the vault paths, 0.369 GB through the cli; 0.398 GB with read blocks of 1,024
# tokens and no vault); need() is at or above each (delivery section 8):
M_BASE_GB = 0.15                # libraries, the flag registry and index, the small tables, and what the allocator
#                                 keeps of the freed read blocks (70-110 MB at D 283), beyond INTERPRETER_GB
M_TOKEN_B = 7_000               # per token: keys, genes, nodes and embed frames, flag code arrays, counts, the
#                                 cross-reference columns, vault paths and the transient peaks of phases A and D
M_BLOCK_ROW_B = 250             # per row of a read block (BLOCK x D gene_dd rows): the decoded data, the frame and
#                                 the sort arrays of the block
M_EDGE_B = 64                   # per graph edge: the edge arrays and their transient sort copies
RECORD_POSITION_B = 64          # a record flag position held by FlagIdx (key and fields)
RECORDS_PER_TOKEN = 10          # record flag positions per token before the flag files exist (measured: 0.5-1.2)


def need(dims, opts) -> common.Need:
    """Memory and disk plan (70-surfaces 4.4): module, edge and record counts from opts.out when the earlier stages
    ran, else 235 modules, 0.6 M edges and RECORDS_PER_TOKEN record positions per token scaled by G. Every file is
    written piece by piece (no copy of the page or of a part is held); the page text is held in blocks until it is
    written."""
    G, D = dims.G, dims.D
    K = getattr(dims, "K", 64) or 64
    out = getattr(opts, "out", None)
    n_mod = max(1, int(round(235 * G / 62713)))
    n_edges = int(round(0.6e6 * G / 62713))
    n_rec = RECORDS_PER_TOKEN * G
    if out:
        for rel, attr in (("graph/modules.parquet", "mod"), ("graph/edges.parquet", "edges")):
            p = _p(out, rel)
            if os.path.exists(p):
                n = int(pq.ParquetFile(p).metadata.num_rows)
                if attr == "mod":
                    n_mod = n
                else:
                    n_edges = n
        try:
            n_rec = FlagIdx(out).n_record_positions
        except Exception:  # noqa: BLE001 - no registry or flag folders yet: the estimate
            pass
    page = G * (B_GENE + B_GENE_PER_K * K) + D * B_DD + n_mod * B_MODULE + n_edges * B_EDGE + B_SHELL
    xref = G * B_XREF_GENE + D * B_XREF_DD + 20_000
    holds = {"libraries, flag registry and index, small tables": M_BASE_GB,
             f"per token: frames, flag code arrays, counts, cross-reference columns (G x {M_TOKEN_B} B)":
                 G * M_TOKEN_B / 1e9,
             "the data text in blocks until it is written (page bytes)": page / 1e9,
             f"one read block: gene_dd {BLOCK} x D rows with its frame and sort arrays (x {M_BLOCK_ROW_B} B)":
                 BLOCK * D * M_BLOCK_ROW_B / 1e9,
             f"graph edges (x {M_EDGE_B} B)": n_edges * M_EDGE_B / 1e9,
             "record flag positions with their fields (positions x 64 B)": n_rec * RECORD_POSITION_B / 1e9,
             "tour coordinates (2 x G x K x 4 B)": 2 * G * K * 4 / 1e9}
    disk = {f"{ROOT}/{PAGE} and {ROOT}/{DATA_DIR}/part_*.js": int(page),
            f"{ROOT}/{XREF_FILE}": int(xref),
            f"{ROOT}/{INDEX}": 400 + 250 * max(0, -(-int(page) // (MAP_PART_MAX_MB * 1024 * 1024)))}
    tmp = {f"tmp:{ROOT}.old": _folder_bytes(_p(out, ROOT)) if out else 0}
    return common.Need(stage="map", mem_holds=holds, disk_bytes=disk, tmp_bytes=tmp,
                       notes=[f"{n_mod} modules, {n_edges} graph edges, {n_rec} record flag positions"])


# ----------------------------------------------------------------------------- the page (70-surfaces 4.3)
_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>Tahoe-100M gene map</title>
<style>
:root{--surface:#fcfcfb;--page:#f9f9f7;--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;--grid:#e1e0d9;--axis:#c3c2b7;
--ring:rgba(11,11,11,.12);--pos:#1f77b4;--neg:#ff7f0e;--zero:#999999;--accent:#2a78d6;--hl:#eef3fb}
*{box-sizing:border-box}
html,body{margin:0;height:100%;font:13px/1.4 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);
background:var(--page)}
body{display:flex;flex-direction:column;overflow:hidden}
header{display:flex;align-items:flex-end;gap:4px 16px;padding:0 12px;border-bottom:1px solid var(--grid);
background:var(--surface);flex-wrap:wrap}
header h1{font-size:15px;margin:0 2px 11px 0;font-weight:600;white-space:nowrap}
#tabs{display:flex;flex-wrap:wrap}
#tabs button{border:0;border-bottom:2px solid transparent;background:transparent;padding:12px 9px 9px;font:inherit;
cursor:pointer;color:var(--ink2);white-space:nowrap}
#tabs button:hover{color:var(--ink);background:var(--hl)}
#tabs button[aria-selected="true"]{color:var(--ink);border-bottom-color:var(--ink);font-weight:600}
#tabs .ph{color:var(--muted);font-weight:400}
.grp{display:flex;align-items:center;gap:6px;color:var(--ink2);white-space:nowrap}
.seg{display:inline-flex;border:1px solid var(--axis);border-radius:6px;overflow:hidden;flex:none}
.seg button{border:0;background:transparent;padding:5px 10px;font:inherit;cursor:pointer;color:var(--ink2);
white-space:nowrap}
.seg button+button{border-left:1px solid var(--axis)}
.seg button[aria-pressed="true"]{background:var(--ink);color:#fff}
.btn{border:1px solid var(--axis);background:transparent;border-radius:6px;padding:5px 10px;font:inherit;cursor:pointer;
color:var(--ink2);white-space:nowrap}
.btn:hover,.seg button:hover{background:var(--hl);color:var(--ink)}
.seg button[aria-pressed="true"]:hover{background:var(--ink);color:#fff}
#sw{position:relative;margin:7px 0 7px auto}
#q{width:230px;padding:5px 8px;border:1px solid var(--axis);border-radius:6px;font:inherit;background:#fff}
#q:focus{outline:2px solid var(--accent);outline-offset:-1px}
#ac{position:absolute;top:calc(100% + 3px);right:0;z-index:30;background:#fff;border:1px solid var(--axis);
border-radius:6px;box-shadow:0 6px 18px rgba(0,0,0,.12);max-height:380px;overflow:auto;display:none;min-width:340px}
#ac div{padding:5px 9px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#ac div.on,#ac div:hover{background:var(--hl)}
#ac div.kn{cursor:default;color:var(--ink2);font-size:12px;border-top:1px solid var(--grid)}
#ac b{font-weight:600}
#ac .m{color:var(--muted)}
main{flex:1;display:flex;min-height:0}
#stage{flex:1;display:flex;flex-direction:column;min-width:0}
.pane{flex:1;display:none;flex-direction:column;min-height:0}
.pane.on{display:flex}
.bar{display:flex;flex-wrap:wrap;align-items:center;gap:6px 14px;padding:6px 10px;border-bottom:1px solid var(--grid);
background:var(--surface);color:var(--ink2)}
.bars{border-bottom:1px solid var(--grid);background:var(--surface)}
.bars .bar{border-bottom:0}
.bars .bar+.bar{padding-top:0}
.bar .seg button{padding:3px 9px}
.bar .btn{padding:3px 9px}
.bar select,.bar input[type=number]{font:inherit;padding:2px 4px;border:1px solid var(--axis);border-radius:5px;
background:#fff;color:var(--ink)}
.rng{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
.rng input{width:84px;accent-color:#52514e;margin:0}
.rng output{display:inline-block;min-width:26px;color:var(--ink);font-variant-numeric:tabular-nums}
.wrap{flex:1;position:relative;min-height:0;background:var(--surface);overflow:hidden}
.wrap canvas{position:absolute;inset:0;width:100%;height:100%;display:block;cursor:grab;touch-action:none}
.wrap canvas.drag{cursor:grabbing}
.wrap canvas.onnode{cursor:pointer}
.tip{position:absolute;pointer-events:none;background:#fff;border:1px solid var(--ring);border-radius:6px;
padding:5px 8px;box-shadow:0 2px 10px rgba(0,0,0,.14);display:none;max-width:360px;z-index:5}
.tip b{font-size:13px}
.tip .m{color:var(--ink2)}
.status{position:absolute;right:10px;bottom:5px;max-width:calc(100% - 20px);color:var(--ink2);font-size:12px;
pointer-events:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;background:rgba(252,252,251,.88);
border-radius:4px;padding:1px 6px}
.status:empty{display:none}
.info{position:absolute;left:10px;top:10px;max-width:min(470px,calc(100% - 20px));background:rgba(252,252,251,.94);
border:1px solid var(--ring);border-radius:8px;padding:6px 9px;z-index:4;color:var(--ink2);pointer-events:none}
.info.none{display:none}
.info b{color:var(--ink)}
.info .ky{margin-top:3px;font-size:12px;color:var(--muted)}
.info .ky span.it{white-space:nowrap;margin-right:9px}
.info .ictl{pointer-events:auto;display:flex;flex-wrap:wrap;align-items:center;gap:5px 8px;margin:0 0 6px;
padding:0 0 6px;border-bottom:1px solid var(--grid)}
.info .ictl select{font:inherit;padding:2px 4px;border:1px solid var(--axis);border-radius:5px;background:#fff;
color:var(--ink);max-width:290px}
.info .ictl .btn{padding:2px 8px}
.info .ictl label{display:flex;align-items:center;gap:4px;white-space:nowrap}
.msg{position:absolute;inset:0;display:none;align-items:center;justify-content:center;text-align:center;
padding:40px 15%;color:var(--ink2);font-size:14px;pointer-events:none}
.msg.on{display:flex}
.key{display:inline-block;width:16px;height:0;border-top:3px solid;vertical-align:middle;margin:0 3px 0 0}
.keyd{display:inline-block;width:16px;height:0;border-top:2px dashed;vertical-align:middle;margin:0 3px 0 0}
#legend{position:absolute;left:10px;top:10px;max-height:calc(100% - 46px);width:270px;display:flex;
flex-direction:column;background:rgba(252,252,251,.95);border:1px solid var(--ring);border-radius:8px;z-index:4}
#legend .hd{display:flex;align-items:center;justify-content:space-between;padding:6px 8px;
border-bottom:1px solid var(--grid);font-weight:600}
#legend .hd button{border:0;background:transparent;cursor:pointer;color:var(--ink2);font:inherit;padding:0 4px}
#lgbody{overflow:auto;padding:4px 0}
#legend.closed #lgbody,#legend.closed #armkey{display:none}
#armkey{padding:6px 8px;border-bottom:1px solid var(--grid);display:none;color:var(--ink2)}
.li{display:flex;align-items:center;gap:7px;padding:2px 8px;cursor:pointer;white-space:nowrap}
.li:hover{background:var(--hl)}
.li.on{background:#dde8f8}
.li .t{overflow:hidden;text-overflow:ellipsis;flex:1;color:var(--ink)}
.li .n{color:var(--muted);font-variant-numeric:tabular-nums}
.sw{display:inline-block;width:10px;height:10px;border-radius:50%;flex:none}
aside{width:460px;flex:none;border-left:1px solid var(--grid);overflow:auto;background:var(--surface);
padding:12px 16px 30px}
aside h2{font-size:20px;margin:0 0 2px}
aside h3{font-size:13px;margin:16px 0 5px;color:var(--ink);font-weight:600;border-bottom:1px solid var(--grid);
padding-bottom:3px}
aside .nm{color:var(--ink2);font-size:14px}
.note{color:var(--muted);font-size:12px}
aside p{margin:6px 0}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th{text-align:left;font-weight:600;color:var(--ink2);font-size:12px;border-bottom:1px solid var(--grid);padding:3px 4px}
td{padding:2px 4px;border-bottom:1px solid #f0efea;vertical-align:top}
td.r,th.r{text-align:right}
tr.ck{cursor:pointer}
tr.ck:hover td{background:var(--hl)}
tr.tm-flagged td:first-child{box-shadow:inset 3px 0 0 #a3a29b}
.k{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:4px;vertical-align:baseline}
.bd{display:inline-block;font-size:11px;line-height:15px;padding:0 5px;border-radius:9px;border:1px solid var(--axis);
color:var(--ink2);margin:1px 2px 1px 0;white-space:nowrap}
a,.lk{color:var(--accent);cursor:pointer;text-decoration:none}
a:hover,.lk:hover{text-decoration:underline}
.mcard{background:#f4f6f9;border:1px solid var(--grid);border-radius:8px;padding:8px 10px;margin:0 0 10px}
.mcard .row{margin:3px 0}
.lbl{color:var(--muted);font-size:12px}
.kofn{color:var(--ink2);font-size:12px;margin:3px 0 8px}
.def{color:var(--muted);font-size:12px;line-height:1.3;margin:2px 0 4px}
.tm-xref{background:#f6f5f0;border:1px dashed var(--axis);border-radius:6px;padding:4px 7px;margin:8px 0}
.tm-xref .xh{font-size:12px;font-weight:600;color:var(--ink2)}
.tm-suite{border-style:dotted}
.tm-flag.lg{display:block;color:var(--ink2);font-size:12px;line-height:1.3;margin:1px 0}
.tm-option{color:var(--ink2)}
.tsel{font:inherit;padding:2px 4px;border:1px solid var(--axis);border-radius:5px;background:#fff;color:var(--ink)}
.helpwrap{flex:1;overflow:auto;padding:14px 28px 40px;background:var(--surface)}
.howto{max-width:900px}
.howto h3{font-size:15px;margin:14px 0 4px}
.howto h4{margin:12px 0 3px;font-size:13px}
.howto p,.howto li{color:var(--ink2);margin:3px 0}
.howto ul{padding-left:18px;margin:4px 0}
.howto code{font-size:12px}
#err{display:none;margin:20px;padding:12px;border:1px solid #c33;border-radius:8px;background:#fff4f4;color:#611}
@media (max-width:1280px){#tabs button{padding:12px 6px 9px}#q{width:165px}#ac{min-width:300px}header{gap:4px 10px}}
</style>
</head>
<body>
<header>
  <h1>Tahoe-100M gene map</h1>
  <nav id="tabs" role="tablist" aria-label="Displays">
    <button role="tab" data-tab="nodal" aria-selected="true"
      title="t-SNE of 1 - abs(cos) (graph x, y)">Nodal map</button>
    <button role="tab" data-tab="signed" aria-selected="false"
      title="t-SNE of 1 - cos (graph xs, ys)">Signed vector map</button>
    <button role="tab" data-tab="tour" aria-selected="false"
      title="The unit gene vectors of the vector space through a moving 2D projection"
      id="tourtab">Vector-space tour</button>
    <button role="tab" data-tab="nbr" aria-selected="false"
      title="A force simulation of the selected token, its relations partners and theirs">
      <span
      class="ph">Physics:</span> neighbourhood</button>
    <button role="tab" data-tab="mod" aria-selected="false"
      title="A force simulation of one module with the graph edges among its tokens">
      <span
      class="ph">Physics:</span> module</button>
    <button role="tab" data-tab="all" aria-selected="false"
      title="A force simulation of every drawn token with every graph edge">
      <span
      class="ph">Physics:</span> all tokens</button>
    <button role="tab" data-tab="help" aria-selected="false">How to read this</button>
  </nav>
  <div class="grp" id="sw">
    <input id="q" type="search" placeholder="Search a gene, drug, drug-dose or cell line" autocomplete="off"
    spellcheck="false" aria-label="Search a gene, drug, drug-dose or cell line"><div id="ac" role="listbox"></div></div>
</header>
<div id="err"></div>
<main>
  <section id="stage">
    <div class="pane on" id="pane-map" role="tabpanel">
      <div class="bar">
        <div class="grp">Colour <span class="seg"><button id="c0" aria-pressed="true">Module</button>
          <button id="c1" aria-pressed="false">Arm code</button></span></div>
        <button class="btn" id="fitb" title="Show every drawn token">Reset view</button>
        <label class="rng" id="sprl"
          title="0: the t-SNE layout (graph x, y / xs, ys); 1: the spread layout (graph xm, ym / xsm, ysm)"
          >Spread <input
          type="range" id="spr" min="0" max="100" step="1" value="100" aria-label="Spread"><output id="spro"></output>
            </label>
        <button class="btn" id="sprb" title="Animate the spread between 0 and 1">Spread 0 / 1</button>
        <span class="note" id="mapnote"></span>
      </div>
      <div class="wrap" id="mapwrap">
        <canvas id="cv"></canvas>
        <div id="legend"><div class="hd"><span id="lgtitle">Modules</span>
          <button id="lgx" title="Collapse / expand">&#8722;</button></div><div
          id="armkey"></div><div id="lgbody"></div></div>
        <div id="tip" class="tip"></div>
        <div id="status" class="status"></div>
      </div>
    </div>
    <div class="pane" id="pane-tour" role="tabpanel"></div>
    <div class="pane" id="pane-nbr" role="tabpanel"></div>
    <div class="pane" id="pane-mod" role="tabpanel"></div>
    <div class="pane" id="pane-all" role="tabpanel"></div>
    <div class="pane" id="pane-help" role="tabpanel"><div class="helpwrap"><div id="helptext" class="howto"></div></div>
      </div>
  </section>
  <aside id="panel"></aside>
</main>
<noscript><p style="padding:20px">This map needs JavaScript.</p></noscript>
<script>
window.TAHOE_MAP_DATA = null;
window.TAHOE_MAP_X = null;
function TAHOE_MAP_PART(n, o) {
  var D = window.TAHOE_MAP_DATA || (window.TAHOE_MAP_DATA = {});
  for (var k in o) {
    var v = o[k];
    if (D[k] === undefined || v === null || typeof v !== "object" || Array.isArray(v)) { D[k] = v; continue; }
    for (var c in v) {
      if (Array.isArray(v[c]) && Array.isArray(D[k][c])) { var a = D[k][c], b = v[c]; for (var t = 0; t < b.length;
          t++) a.push(b[t]); }
      else D[k][c] = v[c];
    }
  }
}
function TAHOE_MAP_XREF(o) { window.TAHOE_MAP_X = o; }
</script>
__DATA__
__XREF__
<script>
"use strict";
(function () {
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"':
    "&quot;", "'": "&#39;"}[c]));
function fail(msg) { const e = $("err"); e.style.display = "block"; e.textContent = msg; }
let D = null;
try {
  const el = document.getElementById("tm-data");
  D = el ? JSON.parse(el.textContent) : window.TAHOE_MAP_DATA;
} catch (err) { fail("The page data could not be read: " + err); return; }
if (!D || !D.genes ||
    !D.stamp) { fail("The page data are missing (gene_map_data/part_NN.js not loaded: keep the folder gene_map_data " +
        "beside the page)."); return; }
const XR = window.TAHOE_MAP_X || null;           // cross-references (gene_map_data/xref.js)
const PR = D.stamp.params || {};
function param(name) {                            // a display parameter of the stamp; an error box names a missing one
  if (PR[name] === undefined) { fail("The page data hold no parameter " + name + "."); return null; }
  return PR[name];
}
// R15: null -> NaN, "inf" / "-inf" -> infinities
const num = v => v === null || v === undefined ? NaN : (v === "inf" ? Infinity : (v === "-inf" ? -Infinity : +v));
const fin = v => Number.isFinite(v);
// numbers as text: significant digits as stored for display; NaN as 'no value'
function fmt(v, d) {
  v = num(v);
  if (!fin(v)) return v === Infinity ? "inf" : (v === -Infinity ? "-inf" : "no value");
  if (Number.isInteger(v) && Math.abs(v) < 1e15) return String(v);
  return String(+v.toPrecision(d || 3));
}
const fmtN = v => String(v).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
// q from its stored log10 (R8): m x 10^e text
function qText(lq) {
  lq = num(lq);
  if (!fin(lq)) return lq === -Infinity ? "0" : "no value";
  if (lq >= 0) return "1";
  const e = Math.floor(lq), m = Math.pow(10, lq - e);
  let mm = Math.round(m);
  let ee = e;
  if (mm >= 10) { mm = 1; ee += 1; }
  return mm + "e" + ee;
}
function kOfN(k, n, where) { return (k >= n ? "all " + fmtN(n) : fmtN(k) + " of " + fmtN(n)) + (where ? " (all: " +
    where + ")" : ""); }
// R15: an integer of the data, null printed as 'no value' (MAP-R2); R4: NaN rows of a list counted beside k of N
const iv = v => v === null || v === undefined ? "no value" : String(v);
const nanOf = n => n > 0 ? ", " + fmtN(n) + " NaN" : "";

// ---------------------------------------------------------------- entities: every token col 0..G-1 (R17)
const GN = D.genes, G = GN.col.length;
const drawnC = new Uint8Array(G);
for (let c = 0; c < G; c++) drawnC[c] = fin(num(GN.x[c])) && fin(num(GN.y[c])) ? 1 : 0;
// entries: drawn tokens first (col order), then the others (col order); entry index -> col and back
const ENT_COL = new Int32Array(G), ENT_OF = new Int32Array(G);
let N = 0;
for (let c = 0; c < G; c++) if (drawnC[c]) ENT_COL[N++] = c;
{ let e = N; for (let c = 0; c < G; c++) if (!drawnC[c]) ENT_COL[e++] = c; }
for (let e = 0; e < G; e++) ENT_OF[ENT_COL[e]] = e;
const NA = G;
const colOf = e => ENT_COL[e];
const SYM = new Array(G), MOD = new Int32Array(G), ARM = new Array(G);
for (let e = 0; e < G; e++) {
  const c = ENT_COL[e];
  SYM[e] = GN.label[c] || GN.symbol[c] || ("col " + c);
  MOD[e] = GN.module[c] | 0;
  const a = GN.arm_code[c] | 0;
  ARM[e] = a > 0 ? "+" : (a < 0 ? "-" : ".");
}
const PAL = param("map_palette") || ["#888888"], GREY = "#bdbcb6";
const ARMC = {"+": "#eb6834", "-": "#2a78d6"};
const POS = "#1f77b4", NEG = "#ff7f0e", ZERO = "#999999", SURF = "#fcfcfb", INK = "#0b0b0b", INK2 = "#52514e";
const FF = "system-ui,-apple-system,sans-serif";
// cos colours: two neutral colours by sign; grey when cos is 0 at the shown precision (panels and edges alike)
const cosColour = c => { const r = +num(c).toPrecision(3); return !fin(r) || r === 0 ? ZERO : (r > 0 ? POS : NEG); };
const has = a => a && a.length > 0;
const MODS = new Map();
{
  const M = D.modules;
  for (let r = 0; r < M.module.length; r++) MODS.set(M.module[r], {id: M.module[r], r: r, n: M.n_genes[r], np:
      M.n_plus[r], nm: M.n_minus[r],
    cb: num(M.mean_cos_between_arms[r]), opp: !!M.arms_opposite[r], nval: M.n_dd_with_value[r], nnan: M.n_dd_nan[r],
        colour: M.colour[r], flags: M.flags[r]});
}
const MOD_LIST = [...MODS.values()];
const modColour = m => m > 0 && MODS.has(m) ? PAL[MODS.get(m).colour % PAL.length] : GREY;
const isMap = t => t === "nodal" || t === "signed";

// per-col row ranges of the per-token tables (rows in col order)
function starts(colArr) {
  const s = new Int32Array(G + 1);
  for (let i = 0; i < colArr.length; i++) s[colArr[i] + 1]++;
  for (let c = 0; c < G; c++) s[c + 1] += s[c];
  return s;
}
const PT = D.partners, PST = starts(PT.col);
const DG = D.drugs, DST = starts(DG.col);
const LN = D.lines, LST = starts(LN.col);
function partnersOf(e) {
  const c = ENT_COL[e], out = [];
  if (e < 0) return out;
  for (let r = PST[c]; r < PST[c + 1]; r++) {
    out.push({r: r, j: ENT_OF[PT.col_b[r]], cos: num(PT.cos[r]), fdr: num(PT.fdr[r]), hr: PT.half_rule_code[r], ss:
        PT.same_sign_halves[r],
      zg: num(PT.z_gene[r]), h1: num(PT.cos_half1[r]), h2: num(PT.cos_half2[r]), rank: PT.rank[r], tie:
          PT.rank_tie_group[r], flags: PT.flags[r]});
  }
  return out;
}
const DDT = D.dd, DD_OF = new Map(), DRUG_OF = new Map(), LINE_OF = new Map();
for (let r = 0; r < DDT.dd.length; r++) DD_OF.set(DDT.dd[r], r);
for (let r = 0; r < D.drug_meta.drug_rank.length; r++) DRUG_OF.set(D.drug_meta.drug_rank[r], r);
for (let r = 0; r < D.lines_meta.line.length; r++) LINE_OF.set(D.lines_meta.line[r], r);
const ddLabel = d => { const r = DD_OF.get(d); return r === undefined ? "dd " + d : (DDT.drug[r] + " " + DDT.dose[r] +
    (DDT.unit[r] ? " " + DDT.unit[r] : "")).trim(); };
const lineLabel = l => { const r = LINE_OF.get(l); return r === undefined ? "line " + l : (D.lines_meta.cell_name[r] ||
    D.lines_meta.cell_line_id[r] || "line " + l); };
const drugLabel = k => { const r = DRUG_OF.get(k); return r === undefined ? "drug " + k : D.drug_meta.drug[r]; };

// ---------------------------------------------------------------- flags (R5): ids as chips, texts from the registry
const FL = D.flag_list, FR = D.flag_records;
const REC = new Map();
for (let r = 0; r < FR.level.length; r++) REC.set(FR.level[r] + "|" + FR.k1[r] + "|" + FR.k2[r] + "|" + FR.flag[r],
    FR.values[r]);
// Python format specs of the templates: [+][.N](f|g|e|d|%) on numbers
function pyFmt(v, spec) {
  if (v === null || v === undefined) return "?";
  if (typeof v !== "number") return String(v);
  const m = /^([+]?)(?:\.(\d+))?([fgde%]?)$/.exec(spec || "");
  if (!m) return String(v);
  let t;
  const p = m[2] != null ? +m[2] : null;
  if (m[3] === "f") t = v.toFixed(p == null ? 6 : p);
  else if (m[3] === "e") t = v.toExponential(p == null ? 6 : p);
  else if (m[3] === "%") t = (v * 100).toFixed(p == null ? 6 : p) + "%";
  else if (m[3] === "g" || (m[3] === "" && p != null)) t = String(+v.toPrecision(p == null ? 6 : Math.max(1, p)));
  else t = String(v);
  if (m[1] === "+" && v >= 0) t = "+" + t;
  return t;
}
// the thresholds text of a flag list row ("name = value; ...") as numbers
function parseThr(text) {
  const o = {};
  for (const part of String(text || "").split("; ")) { const m = /^(\w+) = (.*)$/.exec(part); if (m) o[m[1]] = +m[2]; }
  return o;
}
function renderFlag(list, code, level, k1, k2) {
  const tpl = list.template[code] || "", thr = D.stamp.thresholds[list.id[code]] || parseThr(list.thresholds[code]);
  const rv = level ? REC.get(level + "|" + k1 + "|" + k2 + "|" + code) : null;
  const vals = Object.assign({}, thr, rv ? JSON.parse(rv) : {});
  if (list.fields[code] && !rv) return "";          // a record exists in the flag file: the id with its rule
  return tpl.replace(/\{(\w+)(?::([^}]*))?\}/g, (s, k, spec) => vals[k] === undefined ? s : pyFmt(vals[k], spec));
}
function flagChips(codes, level, k1, k2, list) {
  list = list || FL;
  if (!codes || !codes.length) return "";
  return codes.map(c => {
    const txt = renderFlag(list, c, level, k1, k2);
    return "<span class='bd tm-flag' title='" + esc((txt ? txt + " | " : "") + list.rule[c] + (list.thresholds[c] ?
        "; thresholds " + list.thresholds[c] : "")) + "'>" + esc(list.id[c]) + "</span>";
  }).join("");
}
// one legend of the ids a panel shows (R5): id, rule with the thresholds in effect, level, stage
function flagLegend(codes, list) {
  list = list || FL;
  const u = [...new Set(codes)].sort((a, b) => a - b);
  if (!u.length) return "";
  return "<div class='tm-flag lg'>" + u.map(c => "<div>Flags: " + esc(list.id[c]) + ": " + esc(list.rule[c]) +
      (list.thresholds[c] ? "; thresholds " + esc(list.thresholds[c]) : "") +
    "; level " + esc(list.level[c]) + "; stage " + esc(list.stage[c]) + "</div>").join("") + "</div>";
}
const rowCls = codes => codes && codes.length ? " class='tm-flagged'" : "";

// ---------------------------------------------------------------- cross-references (R1): after the numbers, marked
const XG = XR && XR.genes ? XR.genes : null, XG_OF = new Map();
if (XG) for (let r = 0; r < XG.col.length; r++) XG_OF.set(XG.col[r], r);
const XP_OF = new Map();
if (XR && XR.pairs) for (let r = 0; r < XR.pairs.col_lo.length; r++) XP_OF.set(XR.pairs.col_lo[r] * G +
    XR.pairs.col_hi[r], r);
const XD_OF = new Map();
if (XR && XR.dds) for (let r = 0; r < XR.dds.dd.length; r++) XD_OF.set(XR.dds.dd[r], r);
const XM_OF = new Map();
if (XR && XR.modules) for (let r = 0; r < XR.modules.module.length; r++) XM_OF.set(XR.modules.module[r], r);
const XL_OF = new Map();
if (XR && XR.lines) for (let r = 0; r < XR.lines.line.length; r++) XL_OF.set(XR.lines.line[r], r);
const XF = XR && XR.xref_flags ? XR.xref_flags : {level: [], k1: [], k2: [], flags: []}, XFL = XR &&
    XR.xref_flag_list ? XR.xref_flag_list : null;
const XF_OF = new Map();
for (let r = 0; r < XF.level.length; r++) XF_OF.set(XF.level[r] + "|" + XF.k1[r] + "|" + XF.k2[r], XF.flags[r]);
const xFlags = (level, k1, k2) => XF_OF.get(level + "|" + k1 + "|" + (k2 == null ? -1 : k2)) || [];
function xBlock(title, rows) {                    // rows: [[name, value]]
  const body = rows.filter(r => r[1] !== null && r[1] !== undefined &&
      r[1] !== "").map(r => "<div><span class='lbl'>" + esc(r[0]) + "</span> " + r[1] + "</div>").join("");
  return "<div class='tm-xref'><div class='xh'>Cross-reference: " + esc(title) + "</div>" + (body ||
      "<div class='note'>no row</div>") + "</div>";
}
function xFlagsHtml(level, k1, k2) {
  const c = xFlags(level, k1, k2);
  return c.length && XFL ? "<div class='tm-flag'>" + flagChips(c, null, 0, 0, XFL) + "</div>" + flagLegend(c, XFL) : "";
}
const xMissing = () => XR ? "" :
    "<div class='tm-xref'><div class='note'>Cross-reference file gene_map_data/xref.js not loaded.</div></div>";

// ---------------------------------------------------------------- shared by every tab: the selection and the
// highlighted module
let sel = -1, hlMod = -1, P = [], pset = new Set(), focus = "gene", active = "nodal", mapSelPending = false, selGen = 0;
let hlSet = null, extraSel = null;               // a drug-dose's tokens highlighted; a drug, drug-dose or line shown
const PHYS = {};                                   // the three physics tabs, by key
let TOUR = null;                                   // the vector-space tour tab
const LABEL_CAP = param("map_label_cap");

// ---------------------------------------------------------------- one frame loop, for the visible tab only
let pendingFrame = false;
function req() { if (!pendingFrame) { pendingFrame = true; requestAnimationFrame(loop); } }
function loop(now) {
  pendingFrame = false;
  let more = false;
  if (isMap(active)) more = mapFrame(now);
  else if (active === "tour" && TOUR) more = TOUR.frame(now);
  else if (PHYS[active]) more = PHYS[active].frame(now);
  if (more) req();
}

// ---------------------------------------------------------------- drawing helpers
// Points are written straight into one pixel buffer (a single putImageData per frame): no canvas call per point,
// so 16k+ points stay fast also where the canvas is not GPU-accelerated. Lines, rings and labels go on top.
const LITTLE = new Uint8Array(new Uint32Array([1]).buffer)[0] === 1;
const pack = (r, g, b) => LITTLE ? (((255 << 24) | (b << 16) | (g << 8) | r) >>> 0) :
    (((r << 24) | (g << 16) | (b << 8) | 255) >>> 0);
const rgbOf = hex => { const v = parseInt(hex.slice(1), 16); return [(v >> 16) & 255, (v >> 8) & 255, v & 255]; };
const SURF_RGB = rgbOf(SURF), SURF_PACKED = pack(SURF_RGB[0], SURF_RGB[1], SURF_RGB[2]);
function PointLayer(cv, ctx) {
  let img = null, buf8 = null, buf32 = null, mask = null;
  function getMask(R, Wd) {
    if (mask && mask.R === R && mask.Wd === Wd) return mask;
    const e = Math.ceil(R + 0.5), m = {R: R, Wd: Wd, e: e, full: [], fdx: [], fdy: [], part: [], cov: [], pdx: [], pdy:
        []};
    for (let dy = -e; dy <= e; dy++) for (let dx = -e; dx <= e; dx++) {
      const c = Math.max(0, Math.min(1, R + 0.5 - Math.hypot(dx, dy)));
      if (c >= 0.98) { m.full.push(dy * Wd + dx); m.fdx.push(dx); m.fdy.push(dy); }
      else if (c > 0.04) { m.part.push(dy * Wd + dx); m.cov.push(c); m.pdx.push(dx); m.pdy.push(dy); }
    }
    for (const key of ["full", "fdx", "fdy", "part", "pdx", "pdy"]) m[key] = Int32Array.from(m[key]);
    m.cov = Float32Array.from(m.cov);
    return (mask = m);
  }
  // XA, YA: world coordinates; screen = (XA * k + tx, ys * YA * k + ty) in CSS pixels; groups: [{c, a, idx}]
  return function (XA, YA, ys, groups, kk, txx, tyy, dpr, R) {
    const Wd = cv.width, Hd = cv.height;
    if (!img || img.width !== Wd || img.height !== Hd) { img = ctx.createImageData(Wd, Hd); buf8 = img.data;
        buf32 = new Uint32Array(buf8.buffer); }
    buf32.fill(SURF_PACKED);
    if (groups) {
      const k = kk * dpr, ky = ys * k, tx = txx * dpr, ty = tyy * dpr, M = getMask(R * dpr, Wd), e = M.e;
      const full = M.full, part = M.part, cov = M.cov, fdx = M.fdx, fdy = M.fdy, pdx = M.pdx, pdy = M.pdy;
      const nf = full.length, np = part.length;
      for (const g of groups) {
        const a = g.a * 0.92, rgb = rgbOf(g.c);
        const cr = rgb[0] * a + SURF_RGB[0] * (1 - a), cg = rgb[1] * a + SURF_RGB[1] * (1 - a), cb = rgb[2] * a +
            SURF_RGB[2] * (1 - a);
        const solid = pack(Math.round(cr), Math.round(cg), Math.round(cb)), idx = g.idx;
        for (let j = 0; j < idx.length; j++) {
          const i = idx[j], X = Math.round(XA[i] * k + tx), Y = Math.round(YA[i] * ky + ty);
          if (X < -e || Y < -e || X >= Wd + e || Y >= Hd + e) continue;
          if (X >= e && Y >= e && X < Wd - e && Y < Hd - e) {
            const base = Y * Wd + X;
            for (let t = 0; t < nf; t++) buf32[base + full[t]] = solid;
            for (let t = 0; t < np; t++) {
              const o = (base + part[t]) << 2, c = cov[t];
              buf8[o] += (cr - buf8[o]) * c; buf8[o + 1] += (cg - buf8[o + 1]) * c; buf8[o + 2] += (cb - buf8[o +
                  2]) * c;
            }
          } else {                                            // near the edge: clip pixel by pixel
            for (let t = 0; t < nf; t++) {
              const x = X + fdx[t], y = Y + fdy[t];
              if (x >= 0 && y >= 0 && x < Wd && y < Hd) buf32[y * Wd + x] = solid;
            }
            for (let t = 0; t < np; t++) {
              const x = X + pdx[t], y = Y + pdy[t];
              if (x < 0 || y < 0 || x >= Wd || y >= Hd) continue;
              const o = (y * Wd + x) << 2, c = cov[t];
              buf8[o] += (cr - buf8[o]) * c; buf8[o + 1] += (cg - buf8[o + 1]) * c; buf8[o + 2] += (cb - buf8[o +
                  2]) * c;
            }
          }
        }
      }
    }
    ctx.putImageData(img, 0, 0);
  };
}
function halo(ctx, text, x, y, font, colour) {
  ctx.font = font; ctx.lineJoin = "round"; ctx.lineWidth = 3.5; ctx.strokeStyle = "rgba(252,252,251,.92)";
  ctx.strokeText(text, x, y); ctx.fillStyle = colour || INK; ctx.fillText(text, x, y);
}
// labels that would overlap one already drawn are skipped
function Labeler(ctx) {
  const placed = [];
  return function (text, x, y, font, colour, hgt) {
    ctx.font = font;
    const w = ctx.measureText(text).width, b = [x - 1, y - hgt / 2, x + w + 1, y + hgt / 2];
    for (const q of placed) if (b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1]) return false;
    placed.push(b); halo(ctx, text, x, y, font, colour);
    return true;
  };
}
function quant(sorted, q) { return sorted[Math.min(sorted.length - 1, Math.max(0,
    Math.round(q * (sorted.length - 1))))]; }

// ================================================================ tabs 1-2: the two t-SNE maps (one canvas, two
// layouts)
function norm(xa, ya) {
  const n = xa.length, X = new Float32Array(n), Y = new Float32Array(n);
  if (!n) return {x: X, y: Y};
  const sx = Float64Array.from(xa).sort(), sy = Float64Array.from(ya).sort();
  const x0 = quant(sx, .005), x1 = quant(sx, .995), y0 = quant(sy, .005), y1 = quant(sy, .995);
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, s = Math.max(x1 - x0, y1 - y0, 1e-9) / 2;
  for (let i = 0; i < n; i++) { X[i] = (xa[i] - cx) / s; Y[i] = (ya[i] - cy) / s; }
  return {x: X, y: Y};
}
function lcol(k) { const a = new Float64Array(N); for (let e = 0; e < N; e++) a[e] = num(GN[k][ENT_COL[e]]); return a; }
const LAY = [norm(lcol("x"), lcol("y")), norm(lcol("xs"), lcol("ys"))];
// the spread layouts (graph xm, ym / xsm, ysm): every module moved apart as a block; the Spread slider mixes them in
const HAS_SPREAD = !!D.stamp.spread_layouts && ["xm", "ym", "xsm", "ysm"].every(k => lcol(k).every(fin));
const LAYM = HAS_SPREAD ? [norm(lcol("xm"), lcol("ym")), norm(lcol("xsm"), lcol("ysm"))] : LAY;
// the map opens at Spread 1 when the graph stage wrote the spread layouts
let spread = HAS_SPREAD ? 1 : 0;
const MIX = [0, 1].map(() => ({x: new Float32Array(N), y: new Float32Array(N), s: -1}));
function lay(l) {                                  // layout l at the current spread
  const t = MIX[l];
  if (t.s !== spread) {
    const A = LAY[l], B = LAYM[l], s = spread;
    for (let i = 0; i < N; i++) { t.x[i] = A.x[i] + (B.x[i] - A.x[i]) * s; t.y[i] = A.y[i] + (B.y[i] - A.y[i]) * s; }
    t.s = spread;
  }
  return t;
}
const PX = new Float32Array(N), PY = new Float32Array(N);
{ const L0 = lay(0); PX.set(L0.x); PY.set(L0.y); }
let layout = 0, anim = null;
const cv = $("cv"), ctx = cv.getContext("2d"), wrap = $("mapwrap"), tip = $("tip"), mapLayer = PointLayer(cv, ctx);

// view (screen = world * k + t; y up)
let W = 1, H = 1, DPR = 1, K0 = 1, mapSized = false;
const V = {k: 1, tx: 0, ty: 0}, T = {k: 1, tx: 0, ty: 0};
const legendW = () => $("legend").classList.contains("closed") ? 0 : 290;
function fitTarget() {
  const lw = W > 700 ? legendW() : 0, w = W - lw;
  K0 = Math.max(10, Math.min(w, H) / 2 * 0.9);
  return {k: K0, tx: lw + w / 2, ty: H / 2};
}
function fit(now) { Object.assign(T, fitTarget()); if (now) Object.assign(V, T); req(); }
function resize() {
  const r = wrap.getBoundingClientRect();
  if (r.width < 2 || r.height < 2) return;                 // the map tab is hidden
  DPR = window.devicePixelRatio || 1;
  W = r.width; H = r.height;
  cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
  if (!mapSized) {
    mapSized = true; fit(true);
    if (sel >= 0 && sel < N) { centreOn(sel, layout); Object.assign(V, T); mapSelPending = false; }
  } else { const f = fitTarget(); K0 = f.k; }
  req();
}
const sx = i => PX[i] * V.k + V.tx, sy = i => -PY[i] * V.k + V.ty;

let colourMode = 0, hover = -1, groups = null;
function colourOf(i) {
  if (colourMode === 1) return ARMC[ARM[i]] || GREY;
  return modColour(MOD[i]);
}
function regroup() {
  const g = new Map();
  const selOn = sel >= 0 && sel < N;
  for (let i = 0; i < N; i++) {
    let a = 1;
    if (hlMod >= 0 && MOD[i] !== hlMod) a = 0.13;
    if (hlSet && !hlSet.has(i)) a = Math.min(a, 0.13);
    if (selOn && i !== sel && !pset.has(i)) a = Math.min(a, 0.4);
    const c = colourOf(i), key = a + c;
    let e = g.get(key);
    if (!e) { e = {c: c, a: a, idx: []}; g.set(key, e); }
    e.idx.push(i);
  }
  groups = [...g.values()].sort((p, q) => (p.a - q.a) || ((q.c === GREY) - (p.c === GREY)));
  for (const e of groups) e.idx = Int32Array.from(e.idx);
  req();
}
const pointR = () => Math.min(5, Math.round(4 * 2 * Math.pow(V.k / K0, 0.3)) / 4);
function ease(t) { return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; }
function mapFrame(now) {
  if (!mapSized) resize();
  let more = false;
  if (anim) {
    const t = anim.dur > 0 ? Math.min(1, Math.max(0, (now - anim.t0) / anim.dur)) : 1, e = ease(t), A = anim.A,
        B = anim.B;
    for (let i = 0; i < N; i++) { PX[i] = A.x[i] + (B.x[i] - A.x[i]) * e; PY[i] = A.y[i] + (B.y[i] - A.y[i]) * e; }
    const f = anim.follow;                       // keep the selected gene where it is on the screen (Spread)
    if (f) {
      T.tx = f.sx - PX[f.i] * T.k; T.ty = f.sy + PY[f.i] * T.k;
      V.tx = f.sx - PX[f.i] * V.k; V.ty = f.sy + PY[f.i] * V.k;
    }
    if (t >= 1) anim = null; else more = true;
  }
  for (const key of ["k", "tx", "ty"]) {
    const d = T[key] - V[key];
    if (Math.abs(d) > (key === "k" ? V.k * 1e-3 : 0.3)) { V[key] += d * 0.28; more = true; } else V[key] = T[key];
  }
  mapDraw();
  return more;
}
function mapDraw() {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  mapLayer(PX, PY, -1, groups, V.k, V.tx, V.ty, DPR, pointR());
  const r = pointR();
  ctx.globalAlpha = 1;
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  drawModuleLabels();
  if (sel >= 0 && sel < N) drawSelection(r);
  if (hover >= 0 && hover !== sel) {
    ctx.beginPath(); ctx.arc(sx(hover), sy(hover), r + 3, 0, 2 * Math.PI);
    ctx.lineWidth = 1.5; ctx.strokeStyle = INK; ctx.stroke();
  }
}
const nModLabels = param("map_mod_labels");
function drawModuleLabels() {
  // one label per module at the mean position of its drawn tokens; on the signed map, for a module with
  // arms_opposite, one label per arm code ("M3 +", "M3 −")
  if (!MOD_LIST.length) return;
  const sum = new Map(), byArm = layout === 1;
  for (let i = 0; i < N; i++) {
    const m = MOD[i];
    if (m <= 0) continue;
    const md = MODS.get(m), key = byArm && md && md.opp ? m + ARM[i] : m;
    let s = sum.get(key);
    if (!s) { s = [0, 0, 0]; sum.set(key, s); }
    s[0] += PX[i]; s[1] += PY[i]; s[2]++;
  }
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  const zoomed = V.k / K0 > 2.2, selOn = sel >= 0 && sel < N;
  for (const m of MOD_LIST) {
    if (hlMod >= 0 && m.id !== hlMod) continue;
    if (hlMod < 0 && !zoomed && m.id > nModLabels) continue;
    const parts = byArm && m.opp ? [[m.id + "+", " +"], [m.id + "-", " −"]] : [[m.id, ""]];
    for (const [key, suffix] of parts) {
      const s = sum.get(key);
      if (!s) continue;
      const X = s[0] / s[2] * V.k + V.tx, Y = -s[1] / s[2] * V.k + V.ty;
      if (X < 0 || Y < 0 || X > W || Y > H) continue;
      // the highlighted module with its token count; otherwise the module number (muted while a token is selected)
      const text = hlMod === m.id ? "M" + m.id + suffix + " (" + fmtN(m.n) + " tokens)" : "M" + m.id + suffix;
      halo(ctx, text, X, Y, "600 11px " + FF, selOn && hlMod !== m.id ? "#898781" : "#2b2b2a");
    }
  }
}
function drawSelection(r) {
  const x0 = sx(sel), y0 = sy(sel), Pd = P.filter(p => p.j >= 0 && p.j < N);
  for (const p of Pd) {
    const a = Math.min(1, Math.abs(p.cos) || 0);
    ctx.strokeStyle = cosColour(p.cos); ctx.globalAlpha = 0.35 + 0.6 * a; ctx.lineWidth = 0.8 + 2.4 * a;
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(sx(p.j), sy(p.j)); ctx.stroke();
  }
  ctx.globalAlpha = 1;
  for (const p of Pd) {
    ctx.beginPath(); ctx.arc(sx(p.j), sy(p.j), r + 1.5, 0, 2 * Math.PI);
    ctx.fillStyle = colourOf(p.j); ctx.fill(); ctx.lineWidth = 2; ctx.strokeStyle = cosColour(p.cos); ctx.stroke();
  }
  ctx.beginPath(); ctx.arc(x0, y0, r + 4, 0, 2 * Math.PI);
  ctx.fillStyle = colourOf(sel); ctx.fill(); ctx.lineWidth = 2.5; ctx.strokeStyle = INK; ctx.stroke();
  // labels: the selected token first, then its partners in relations rank order, each skipped when it would
  // overlap one already drawn
  ctx.textAlign = "left"; ctx.textBaseline = "middle";
  const label = Labeler(ctx);
  label(SYM[sel], x0 + r + 7, y0, "700 13px " + FF, INK, 15);
  for (const p of Pd) label(SYM[p.j], sx(p.j) + r + 4, sy(p.j), "11px " + FF, INK2, 12);
}

// hit testing, pointer, wheel
function nearest(mx, my) {
  const r = Math.max(6, pointR() + 3), r2 = r * r;
  let best = -1, bd = r2;
  const k = V.k, tx = V.tx, ty = V.ty, dim = hlMod >= 0;
  for (let i = 0; i < N; i++) {
    const dx = PX[i] * k + tx - mx, dy = -PY[i] * k + ty - my, d = dx * dx + dy * dy;
    if (d < bd || (d === bd && dim && MOD[i] === hlMod)) { bd = d; best = i; }
  }
  return best;
}
const ptrs = new Map();
let dragged = false, pinch = null, downAt = null;
function local(e, el) { const r = el.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
cv.addEventListener("pointerdown", e => {
  cv.setPointerCapture(e.pointerId);
  ptrs.set(e.pointerId, local(e, cv));
  dragged = false; downAt = local(e, cv);
  if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = {d: Math.hypot(a[0] - b[0], a[1] - b[1]), k: T.k}; }
  cv.classList.add("drag");
});
cv.addEventListener("pointermove", e => {
  const p = local(e, cv);
  if (ptrs.has(e.pointerId)) {
    const q = ptrs.get(e.pointerId);
    ptrs.set(e.pointerId, p);
    if (ptrs.size === 2 && pinch) {
      const [a, b] = [...ptrs.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), mx = (a[0] + b[0]) / 2, my = (a[1] +
          b[1]) / 2;
      zoomAt(mx, my, (pinch.k * d / Math.max(pinch.d, 1)) / T.k, true);
      dragged = true;
      return;
    }
    const dx = p[0] - q[0], dy = p[1] - q[1];
    if (Math.abs(p[0] - downAt[0]) + Math.abs(p[1] - downAt[1]) > 3) dragged = true;
    V.tx += dx; V.ty += dy; T.tx += dx; T.ty += dy;
    hideTip(); req();
    return;
  }
  const h = nearest(p[0], p[1]);
  if (h !== hover) { hover = h; req(); }
  if (h >= 0) showTip(h, p[0], p[1]); else hideTip();
});
function endPtr(e) {
  ptrs.delete(e.pointerId);
  if (ptrs.size < 2) pinch = null;
  if (ptrs.size === 0) cv.classList.remove("drag");
}
cv.addEventListener("pointerup", e => {
  const p = local(e, cv), wasDrag = dragged;
  endPtr(e);
  if (!wasDrag && e.button === 0) { const h = nearest(p[0], p[1]); if (h >= 0) select(h, false, "map");
      else if (sel >= 0) select(-1, false, "map"); }
});
cv.addEventListener("pointercancel", endPtr);
cv.addEventListener("pointerleave", () => { if (hover >= 0) { hover = -1; req(); } hideTip(); });
function zoomAt(mx, my, f, immediate) {
  const k = Math.min(K0 * 400, Math.max(K0 * 0.3, T.k * f)), g = k / T.k;
  T.tx = mx - (mx - T.tx) * g; T.ty = my - (my - T.ty) * g; T.k = k;
  if (immediate) Object.assign(V, T);
  req();
}
cv.addEventListener("wheel", e => {
  e.preventDefault();
  const [mx, my] = local(e, cv), dy = e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY;
  zoomAt(mx, my, Math.exp(-dy * 0.0016), false);
  hideTip();
}, {passive: false});
cv.addEventListener("dblclick", e => { const [mx, my] = local(e, cv); zoomAt(mx, my, 2, false); });

function tipHtml(i) {
  const c = ENT_COL[i], m = MOD[i], mod = MODS.get(m);
  let h = "<b>" + esc(SYM[i]) + "</b> <span class='m'>col " + c + "</span>";
  if (i >= N) return h + "<br><span class='m'>x, y: no value (no map position; n_responsive_contexts = " +
      esc(fmt(GN.n_responsive_contexts[c])) + ")</span>";
  h += "<br><span class='k' style='background:" + modColour(m) + "'></span>" +
       (m > 0 ? "M" + m + ", arm_code " + (GN.arm_code[c] | 0) + (mod ? " <span class='m'>(" + fmtN(mod.n) +
           " tokens)</span>" : "") : "<span class='m'>module 0</span>");
  return h;
}
function placeTip(el, html, mx, my, Wd, Hd) {
  el.innerHTML = html; el.style.display = "block";
  const tw = el.offsetWidth, th = el.offsetHeight;
  let x = mx + 14, y = my + 14;
  if (x + tw > Wd - 4) x = mx - tw - 12;
  if (y + th > Hd - 4) y = my - th - 12;
  el.style.left = Math.max(2, x) + "px"; el.style.top = Math.max(2, y) + "px";
}
function showTip(i, mx, my) { placeTip(tip, tipHtml(i), mx, my, W, H); }
function hideTip() { tip.style.display = "none"; }

// views, colours, legend
function animateTo(l, dur) {
  // from the current (possibly mid-animation) positions to layout l at the current spread
  anim = {A: {x: Float32Array.from(PX), y: Float32Array.from(PY)}, B: lay(l), t0: performance.now(), dur: dur};
  req();
}
function setLayout(l) {
  if (l === layout && !anim && MIX[l].s === spread) return;
  layout = l;
  animateTo(l, 750);
  if (sel >= 0 && sel < N) { centreOn(sel, l); mapSelPending = false; }   // follow the selected gene to the new layout
  status(); req();
}
function setSpread(v, dur) {
  if (!HAS_SPREAD) return;
  spread = Math.max(0, Math.min(1, +v || 0));
  $("spr").value = Math.round(spread * 100); $("spro").textContent = spread.toFixed(2);
  if (isMap(active)) {
    animateTo(layout, dur == null ? 160 : dur);
    // the selected gene stays where it is on the screen while the groups move apart (its partner lines with it)
    if (sel >= 0 && sel < N) anim.follow = {i: sel, sx: V.tx + PX[sel] * V.k, sy: V.ty - PY[sel] * V.k};
  }
  else { const t = lay(layout); PX.set(t.x); PY.set(t.y); anim = null; }
  status();
}
function setColour(c) {
  colourMode = c;
  $("c0").setAttribute("aria-pressed", c === 0); $("c1").setAttribute("aria-pressed", c === 1);
  $("armkey").style.display = c === 1 ? "block" : "none";
  regroup();
}
function buildLegend() {
  const body = $("lgbody"), counts = new Map();
  const nArm = {"+": 0, "-": 0, ".": 0};
  for (let i = 0; i < N; i++) { counts.set(MOD[i], (counts.get(MOD[i]) || 0) + 1); nArm[ARM[i]] = (nArm[ARM[i]] || 0) +
      1; }
  $("armkey").innerHTML =
    "<div><span class='sw' style='background:" + ARMC["+"] + "'></span> arm_code 1 (" + fmtN(nArm["+"]) + ")" +
    " &nbsp; <span class='sw' style='background:" + ARMC["-"] + "'></span> arm_code &minus;1 (" + fmtN(nArm["-"]) +
        ")" +
    (nArm["."] ? " &nbsp; <span class='sw' style='background:" + GREY + "'></span> 0 (" + fmtN(nArm["."]) + ")" : "") +
        "</div>" +
    "<div class='note' style='margin-top:3px'>arm_code (graph nodes): side_code when the module has arms_opposite, " +
        "else 1; 0 outside modules.</div>";
  let h = "<div class='note' style='padding:2px 8px'>colour = module number mod " + PAL.length +
      "; drawn tokens per module</div>";
  for (const m of MOD_LIST) {
    h += "<div class='li' data-m='" + m.id + "' title='" + esc("M" + m.id + ": " + m.n + " tokens, n_plus " + m.np +
        ", n_minus " + m.nm) + "'>" +
      "<span class='sw' style='background:" + modColour(m.id) + "'></span><span class='t'><b>M" + m.id +
          "</b></span><span class='n'>" + fmtN(counts.get(m.id) || 0) + " of " + fmtN(m.n) + "</span></div>";
  }
  if (counts.get(0)) h += "<div class='li' data-m='0'><span class='sw' style='background:" + GREY +
      "'></span><span class='t'>module 0</span><span class='n'>" + fmtN(counts.get(0)) + "</span></div>";
  if (!MOD_LIST.length) h = "<div class='note' style='padding:4px 8px'>0 modules.</div>";
  body.innerHTML = h;
  $("lgtitle").textContent = "Modules (" + MOD_LIST.length + ")";
  body.addEventListener("click", e => {
    const li = e.target.closest(".li");
    if (li) highlight(+li.dataset.m === hlMod ? -1 : +li.dataset.m);
  });
}
function highlight(m) {
  hlMod = m; focus = "module"; extraSel = null;
  for (const li of document.querySelectorAll("#lgbody .li")) li.classList.toggle("on", +li.dataset.m === m);
  if (m >= 0) { const li = document.querySelector("#lgbody .li[data-m='" + m + "']"); if (li) li.scrollIntoView({block:
      "nearest"}); }
  regroup(); renderPanel(); status();
  for (const k in PHYS) PHYS[k].onHighlight(m);
  if (TOUR) TOUR.onHighlight();
}
function centreOn(i, l) {
  // zoom so that the gene and its partners fill the free part of the canvas, centred on the gene
  const lw = W > 700 ? legendW() : 0, w = W - lw, X = lay(l).x, Y = lay(l).y;
  let far = 0;
  for (const p of P) far = Math.max(far, Math.abs(X[p.j] - X[i]), Math.abs(Y[p.j] - Y[i]));
  const k = far > 0 ? Math.min(K0 * 40, Math.max(K0 * 1.2, 0.42 * Math.min(w, H) / far)) : Math.max(T.k, K0 * 4);
  T.k = k; T.tx = lw + w / 2 - X[i] * k; T.ty = H / 2 + Y[i] * k;
}

// ================================================================ tabs 3-5: one force simulation, three views of it
function mulberry(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t +
      Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
// graph/edges.parquet (the kNN graph of the graph stage): rows between two drawn tokens as entry pairs; cos;
// half_rule_code (3: a graph edge without a relations row); built on first use
let EG = null;
function b64bytes(s) { const t = atob(s || ""), u = new Uint8Array(t.length); for (let i = 0; i < t.length;
    i++) u[i] = t.charCodeAt(i); return u; }
function graphEdges() {
  if (EG) return EG;
  const e = D.edges, m0 = e.col_a.length;
  const A = new Int32Array(m0), B = new Int32Array(m0), C = new Float32Array(m0), EV = new Uint8Array(m0);
  let m = 0;
  for (let k = 0; k < m0; k++) {
    const a = ENT_OF[e.col_a[k]], b = ENT_OF[e.col_b[k]];
    if (a >= N || b >= N || a === b) continue;
    A[m] = a; B[m] = b; C[m] = num(e.cos[k]); EV[m] = e.half_rule_code[k]; m++;
  }
  const off = new Int32Array(N + 1);
  for (let k = 0; k < m; k++) { off[A[k] + 1]++; off[B[k] + 1]++; }
  for (let i = 0; i < N; i++) off[i + 1] += off[i];
  const adj = new Int32Array(2 * m), fill = off.slice(0, N);
  for (let k = 0; k < m; k++) { adj[fill[A[k]]++] = k; adj[fill[B[k]]++] = k; }
  return (EG = {m: m, A: A, B: B, C: C, EV: EV, off: off, adj: adj, rows: m0});
}

// The engine. Velocity Verlet with friction, as d3-force: every force adds to the velocities, scaled by alpha; alpha
// cools toward alphaTarget (0 unless a token is dragged); positions move by the damped velocities.
//   springs     every edge: (d - L) / d * spr * abs(cos) / min(degree) (shared by the two ends by degree), rest
//               length L = s0 * (1.6 - abs(cos)). With oppRepel, an edge with cos < 0
//               only pushes: rest length s0 * pushLen, and no pull beyond it.
//   repulsion   every pair: -rep / d (2D Coulomb), Barnes-Hut quadtree with theta 0.8 (a cell of width w at distance
//               d counts as one body when w / d < theta)
//   centre      -centre * position: a weak pull that keeps the layout together
function makeSim() {
  // the constants are the map's parameters (stamp params: map_phys_*), AN-25
  const S = {n: 0, m: 0, alpha: 0, alphaMin: param("map_phys_alpha_min"), alphaTarget: 0, alphaDecay:
      param("map_phys_alpha_decay"),
    vDecay: param("map_phys_v_decay"), rep: param("map_phys_rep"), spr: param("map_phys_spr"), centre:
        param("map_phys_centre"),
    theta2: param("map_phys_theta2"), oppRepel: false, s0: param("map_phys_s0"), pushLen: param("map_phys_push_len"),
    dmin2: param("map_phys_dmin2"), ticks: 0};
  let cap = 0, cnt = 0, qx0, qy0, qw, qcx, qcy, qm, qkid, qpt, qint, nxt;
  const MAXD = param("map_phys_maxd"), stack = new Int32Array(4 * 64 + 8);
  let seed = param("map_seed_jiggle");
  const jiggle = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return (seed / 0x7fffffff - 0.5) * 1e-3; };
  function grow(c) {                                     // only while the tree is built: centres of mass come after
    const o = cnt;
    const nx0 = new Float64Array(c), ny0 = new Float64Array(c), nw = new Float64Array(c), ncx = new Float64Array(c),
        ncy = new Float64Array(c);
    const nm = new Float64Array(c), nkid = new Int32Array(4 * c), npt = new Int32Array(c), nint = new Uint8Array(c);
    if (qx0) { nx0.set(qx0.subarray(0, o)); ny0.set(qy0.subarray(0, o)); nw.set(qw.subarray(0, o));
        nkid.set(qkid.subarray(0, 4 * o)); npt.set(qpt.subarray(0, o)); nint.set(qint.subarray(0, o)); }
    qx0 = nx0; qy0 = ny0; qw = nw; qcx = ncx; qcy = ncy; qm = nm; qkid = nkid; qpt = npt; qint = nint; cap = c;
  }
  function cell(x0, y0, w) {
    if (cnt >= cap) grow(Math.max(64, cap * 2));
    const c = cnt++;
    qx0[c] = x0; qy0[c] = y0; qw[c] = w; qkid[4 * c] = qkid[4 * c + 1] = qkid[4 * c + 2] = qkid[4 * c + 3] = -1;
    qpt[c] = -1; qint[c] = 0;
    return c;
  }
  function insert(i) {
    const x = S.x, y = S.y, px = x[i], py = y[i];
    let c = 0, depth = 0;
    for (;;) {
      if (qint[c]) {
        const h = qw[c] / 2, q = (px >= qx0[c] + h ? 1 : 0) + (py >= qy0[c] + h ? 2 : 0);
        let k = qkid[4 * c + q];
        if (k < 0) { k = cell(qx0[c] + (q & 1) * h, qy0[c] + (q >> 1) * h, h); qkid[4 * c + q] = k; qpt[k] = i;
            nxt[i] = -1; return; }
        c = k; depth++;
        continue;
      }
      const j = qpt[c];
      if (j < 0) { qpt[c] = i; nxt[i] = -1; return; }
      if (depth >= MAXD || (x[j] === px && y[j] === py)) { nxt[i] = j; qpt[c] = i; return; }
      // split the leaf: its point (and any coincident ones chained to it) moves down one level
      qint[c] = 1; qpt[c] = -1;
      const h = qw[c] / 2, q = (x[j] >= qx0[c] + h ? 1 : 0) + (y[j] >= qy0[c] + h ? 2 : 0);
      const k = cell(qx0[c] + (q & 1) * h, qy0[c] + (q >> 1) * h, h);
      qkid[4 * c + q] = k; qpt[k] = j;
    }
  }
  function buildTree() {
    const n = S.n, x = S.x, y = S.y;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (let i = 0; i < n; i++) { const a = x[i], b = y[i]; if (a < x0) x0 = a; if (a > x1) x1 = a; if (b < y0) y0 = b;
        if (b > y1) y1 = b; }
    let w = Math.max(x1 - x0, y1 - y0);
    if (!(w > 0)) w = 1;
    w = w * 1.0001 + 1e-6;
    cnt = 0; cell(x0, y0, w);
    for (let i = 0; i < n; i++) insert(i);
    // centres of mass, children before parents (a child always has a higher index than its parent)
    for (let c = cnt - 1; c >= 0; c--) {
      let m = 0, sx = 0, sy = 0;
      if (qint[c]) {
        for (let q = 0; q < 4; q++) { const k = qkid[4 * c + q]; if (k >= 0 && qm[k] > 0) { m += qm[k];
            sx += qcx[k] * qm[k]; sy += qcy[k] * qm[k]; } }
      } else for (let j = qpt[c]; j >= 0; j = nxt[j]) { m++; sx += x[j]; sy += y[j]; }
      qm[c] = m; qcx[c] = m ? sx / m : 0; qcy[c] = m ? sy / m : 0;
    }
  }
  let ordBuf = null;
  // the genes leaf by leaf, depth first: neighbours in space are neighbours in memory
  function treeOrder() {
    if (!ordBuf || ordBuf.length !== S.n) ordBuf = new Int32Array(S.n);
    let k = 0, sp = 0;
    stack[sp++] = 0;
    while (sp > 0) {
      const c = stack[--sp];
      if (!qint[c]) { for (let j = qpt[c]; j >= 0; j = nxt[j]) ordBuf[k++] = j; continue; }
      for (let q = 3; q >= 0; q--) { const kk = qkid[4 * c + q]; if (kk >= 0) stack[sp++] = kk; }
    }
    return ordBuf;
  }
  function repulse(alpha) {
    buildTree();
    const n = S.n, x = S.x, y = S.y, vx = S.vx, vy = S.vy, str = -S.rep * alpha, th2 = S.theta2, dmin2 = S.dmin2;
    const QM = qm, QI = qint, QP = qpt, QK = qkid, QX = qcx, QY = qcy, QW = qw, NX = nxt, st = stack;
    const ord = treeOrder();
    for (let oi = 0; oi < n; oi++) {
      const i = ord[oi], xi = x[i], yi = y[i];
      let ax = 0, ay = 0, sp = 0;
      st[sp++] = 0;
      while (sp > 0) {
        const c = st[--sp], m = QM[c];
        if (!m) continue;
        if (!QI[c]) {                                    // a leaf: every gene in it, one by one
          for (let j = QP[c]; j >= 0; j = NX[j]) {
            if (j === i) continue;
            let dx = x[j] - xi, dy = y[j] - yi, l = dx * dx + dy * dy;
            if (l === 0) { dx = jiggle(); dy = jiggle(); l = dx * dx + dy * dy; }
            if (l < dmin2) l = Math.sqrt(dmin2 * l);
            ax += dx * str / l; ay += dy * str / l;
          }
          continue;
        }
        const dx = QX[c] - xi, dy = QY[c] - yi, w = QW[c];
        let l = dx * dx + dy * dy;
        if (w * w < th2 * l) {                           // far enough: the whole cell as one body at its centre of mass
          if (l < dmin2) l = Math.sqrt(dmin2 * l);
          const f = str * m / l;
          ax += dx * f; ay += dy * f;
          continue;
        }
        const b = 4 * c;
        for (let q = 0; q < 4; q++) { const k = QK[b + q]; if (k >= 0) st[sp++] = k; }
      }
      vx[i] += ax; vy[i] += ay;
    }
  }
  S.load = function (n, px, py, ea, eb, ec) {
    S.n = n; S.x = Float32Array.from(px); S.y = Float32Array.from(py);
    S.vx = new Float32Array(n); S.vy = new Float32Array(n); S.fx = new Float32Array(n); S.fy = new Float32Array(n);
    S.fixed = new Uint8Array(n);
        // 1 pinned by the user, 2 being dragged, 4 the centre gene (pinned at the start)
    const m = ea.length;
    S.m = m; S.ea = Int32Array.from(ea); S.eb = Int32Array.from(eb); S.ec = Float32Array.from(ec);
    const deg = new Float32Array(n);
    for (let k = 0; k < m; k++) { deg[S.ea[k]]++; deg[S.eb[k]]++; }
    S.deg = deg;
    S.estr = new Float32Array(m); S.ebias = new Float32Array(m); S.elen = new Float32Array(m);
    for (let k = 0; k < m; k++) {
      const a = S.ea[k], b = S.eb[k], w = Math.abs(S.ec[k]);
      S.estr[k] = w / Math.max(1, Math.min(deg[a], deg[b]));
      S.ebias[k] = deg[a] / (deg[a] + deg[b]);
      S.elen[k] = S.s0 * (1.6 - w);
    }
    // incident edges per node (CSR)
    const off = new Int32Array(n + 1);
    for (let k = 0; k < m; k++) { off[S.ea[k] + 1]++; off[S.eb[k] + 1]++; }
    for (let i = 0; i < n; i++) off[i + 1] += off[i];
    const adj = new Int32Array(2 * m), fill = off.slice(0, n);
    for (let k = 0; k < m; k++) { adj[fill[S.ea[k]]++] = k; adj[fill[S.eb[k]]++] = k; }
    S.off = off; S.adj = adj;
    nxt = new Int32Array(Math.max(1, n));
    if (cap < 2 * n + 16) { cnt = 0; grow(2 * n + 16); }
  };
  S.tick = function () {
    const n = S.n;
    if (!n) return;
    S.alpha += (S.alphaTarget - S.alpha) * S.alphaDecay;
    const alpha = S.alpha, x = S.x, y = S.y, vx = S.vx, vy = S.vy;
    // springs
    const ea = S.ea, eb = S.eb, ec = S.ec, estr = S.estr, ebias = S.ebias, elen = S.elen, ks = S.spr * alpha;
    const rep = S.oppRepel, push = S.s0 * S.pushLen;
    if (ks > 0) for (let k = 0, m = S.m; k < m; k++) {
      const a = ea[k], b = eb[k];
      let dx = x[b] + vx[b] - x[a] - vx[a], dy = y[b] + vy[b] - y[a] - vy[a], l = Math.sqrt(dx * dx + dy * dy);
      if (l < 1e-9) { dx = jiggle(); dy = jiggle(); l = Math.sqrt(dx * dx + dy * dy); }
      let L = elen[k];
      if (rep && ec[k] < 0) { if (l >= push) continue; L = push; }
      const f = (l - L) / l * ks * estr[k], bb = ebias[k];
      dx *= f; dy *= f;
      vx[b] -= dx * bb; vy[b] -= dy * bb;
      vx[a] += dx * (1 - bb); vy[a] += dy * (1 - bb);
    }
    // repulsion between every pair, and the pull to the centre
    if (S.rep > 0 && n > 1) repulse(alpha);
    const c = S.centre * alpha;
    for (let i = 0; i < n; i++) { vx[i] -= x[i] * c; vy[i] -= y[i] * c; }
    // move
    const keep = 1 - S.vDecay, fixed = S.fixed, fx = S.fx, fy = S.fy;
    for (let i = 0; i < n; i++) {
      if (fixed[i]) { x[i] = fx[i]; y[i] = fy[i]; vx[i] = 0; vy[i] = 0; continue; }
      let a = vx[i] * keep, b = vy[i] * keep;
      if (!(a === a && b === b)) { a = 0; b = 0; }
      vx[i] = a; vy[i] = b; x[i] += a; y[i] += b;
    }
    S.ticks++;
  };
  S.heat = a => { S.alpha = Math.max(S.alpha, a); };
  S.moving = () => S.n > 0 && (S.alpha >= S.alphaMin || S.alphaTarget > 0);
  return S;
}

// springs among a set of tokens (loc: entry -> index in the set, -1 outside), as arrays
function relSprings(ids, loc, minCos,
    evMin) {               // each token's partner rows (relations, as in the side panel)
  const ea = [], eb = [], ec = [], ev = [], seen = new Set(), n = ids.length;
  let rows = 0;
  for (let u = 0; u < n; u++) {
    for (const p of partnersOf(ids[u])) {
      const v = p.j >= 0 ? loc[p.j] : -1;
      if (v < 0 || v === u) continue;
      rows++;
      if (!(Math.abs(p.cos) >= minCos) || p.hr < evMin) continue;
      const lo = Math.min(u, v), hi = Math.max(u, v), key = lo * n + hi;
      if (seen.has(key)) continue;
      seen.add(key); ea.push(lo); eb.push(hi); ec.push(p.cos); ev.push(p.hr);
    }
  }
  return {ea: ea, eb: eb, ec: ec, ev: ev, src: "rel", rows: rows};
}
function graphSprings(ids, loc, minCos, evMin) {             // the kNN graph (graph/edges.parquet)
  const GE = graphEdges();
  const ea = [], eb = [], ec = [], ev = [];
  let rows = 0;
  for (let u = 0; u < ids.length; u++) {
    const i = ids[u];
    if (i >= N) continue;
    for (let p = GE.off[i]; p < GE.off[i + 1]; p++) {
      const k = GE.adj[p];
      if (GE.A[k] !== i) continue;                             // each edge once, from its first token
      const v = loc[GE.B[k]];
      if (v < 0) continue;
      rows++;
      if (!(Math.abs(GE.C[k]) >= minCos) || GE.EV[k] < evMin) continue;
      ea.push(u); eb.push(v); ec.push(GE.C[k]); ev.push(GE.EV[k]);
    }
  }
  return {ea: ea, eb: eb, ec: ec, ev: ev, src: "graph", rows: rows};
}

const EV_TEXT = ["every relation (half_rule_code 0, 1, 2)", "half_rule_code >= 1", "half_rule_code 2"];
const PHYS_DEPTHS = 4;                               // depth buttons of the neighbourhood tab
function physBar(kind) {
  const seg = (k, labels, on, titles) => "<span class='seg'>" + labels.map((l, t) => "<button data-k='" + k + t +
      "' aria-pressed='" + (t === on) + "'" +
    (titles ? " title='" + titles[t] + "'" : "") + ">" + l + "</button>").join("") + "</span>";
  const rng = (k, label, min, max, step, val, title) => "<label class='rng' title='" + title + "'>" + label +
      " <input type='range' data-k='" + k +
    "' min='" + min + "' max='" + max + "' step='" + step + "' value='" + val + "'><output data-k='" + k +
        "o'></output></label>";
  let h = "<div class='bars'><div class='bar'>";
  h += "<div class='grp'>Springs with cos &lt; 0 " + seg("opp", ["pull", "push"], 0, [
    "An edge with cos < 0 is a spring like an edge with cos > 0 (rest length s0 x (1.6 - abs(cos)))",
    "An edge with cos < 0 only pushes: rest length s0 x pushLen, no pull beyond it"]) + "</div>";
  h += "<div class='grp'>Colour " + seg("col", ["Module", "Arm code"], kind === "mod" ? 1 : 0) + "</div>";
  h += "<span class='seg'><button data-k='pause' aria-pressed='false' title='Pause / resume the simulation " +
      "(space)'>Pause</button>" +
    "<button data-k='heat' title='Re-heat: alpha raised again'>Re-heat</button>" +
    "<button data-k='reset' title='Start the layout again and unpin every token'>Reset</button>" +
    "<button data-k='fit' title='Fit the view to all tokens'>Fit</button></span>";
  if (kind === "nbr") h += "<div class='grp' title='1: the selected token and its partner rows; 2: also their " +
      "partner rows; 3, 4: one more step each'>Depth " +
    seg("dep", ["1", "2", "3", "4"], 1) + "</div>" +
    rng("max", "Max tokens", 20, 2000, 10, param("map_nbr_max"),
        "At most this many tokens, by the product of abs(cos) along the path, then entry order");
  h += "</div><div class='bar'>";
  h += rng("rep", "Repulsion", 0, 150, 5, param("map_phys_rep"),
      "rep: strength of the push between every pair of tokens") +
    rng("spr", "Springs", 0, 300, 10, Math.round(100 * param("map_phys_spr")),
        "spr: strength of the springs, in % of the parameter") +
    rng("min", "Min abs(cos)", 0, 95, 5, 0, "Relation rows below this abs(cos) are no springs (0: every row)");
  h += "<label class='grp' title='The rows used as springs by half_rule_code (relations); every row stays in the " +
      "side panel'>Rows <select data-k='ev'>" +
    EV_TEXT.map((t, i) => "<option value='" + i + "'>" + t + "</option>").join("") + "</select></label>";
  return h + "</div></div>";
}
// the module tab's picker sits on the canvas, above the module's label and arms
const MOD_CTL = "<div class='ictl'><label>Module <select data-k='msel'></select></label>" +
  "<button class='btn' data-k='mselg' title='Show the module of the selected token'>Module of the selected " +
      "token</button>" +
  "<label title='Also show, dimmed, the tokens outside the module that its graph edges reach'><input " +
      "type='checkbox' data-k='ring'> outside tokens (1 hop)</label></div>";

function PhysPane(kind) {
  const pane = $("pane-" + kind);
  pane.innerHTML = physBar(kind) + "<div class='wrap'><canvas></canvas><div class='info none'>" + (kind === "mod" ?
      MOD_CTL : "") +
    "<div class='itxt'></div></div><div class='msg'></div><div class='tip'></div><div class='status'></div></div>";
  const q = k => pane.querySelector("[data-k='" + k + "']");
  const wrapEl = pane.querySelector(".wrap"), cvs = pane.querySelector("canvas"), g2 = cvs.getContext("2d");
  const tipEl = pane.querySelector(".tip"), infoEl = pane.querySelector(".info"), itxt = pane.querySelector(".itxt");
  const msgEl = pane.querySelector(".msg"), statusEl = pane.querySelector(".status");
  const S = makeSim(), layer = kind === "all" ? PointLayer(cvs, g2) : null;
  const st = {colour: kind === "mod" ? 1 : 0, paused: false, dirty: true, fresh: true, autoFit: true, follow: false,
    depth: 2, maxN: param("map_nbr_max"), minCos: 0, ev: 0, module: -1, ring: false,
    ids: new Int32Array(0), dim: new Uint8Array(0), level: new Uint8Array(0), byDeg: new Int32Array(0), centre: -1,
    msg: "", info: "", hover: -1, drag: -1, groups: null, groupsDirty: true, avgTick: 0, tpf: 0, drawMs: 0, frames: [],
    skip: 0, centreSel: false, lastStatus: 0, src: "", lastRun: 0, debt: 0, nRel: 0};
  const loc = new Int32Array(NA).fill(-1), nloc = new Int32Array(NA).fill(-1);
  let W = 1, H = 1, DPR = 1, fitK = 1, sized = false, clickTimer = 0, dragged = false, downAt = null, pinch = null,
      lastFit = null;
  // a click on a gene selects it after DBL_MS without a second click; the last two press-releases (a micro-drag too)
  // are kept so that a double-click - even a slow one, after the first click's selection re-centred the view - pins
  // the gene clicked first
  const DBL_MS = 400;
  let prevClick = null, lastClick = null;
  const V = {k: 1, tx: 0, ty: 0}, T = {k: 1, tx: 0, ty: 0}, ptrs = new Map();
  const visible = () => active === kind;
  const nodeColour = i => st.colour === 1 ? (ARMC[ARM[i]] || GREY) : modColour(MOD[i]);

  // ---------------------------------------------------------------- what to simulate
  const filt = () => "abs(cos) >= " + st.minCos.toFixed(2) + ", " + EV_TEXT[st.ev];
  function buildNbr() {
    if (sel < 0) return {msg: "Select a token (search above, or click one on another tab)."};
    const own = partnersOf(sel);
    if (!own.length) return {msg: "<b>" + esc(SYM[sel]) + "</b>: 0 of 0 partner rows (relations; no vector)."};
    // breadth first, one depth at a time: each depth's tokens by the product of abs(cos) along the path, then entry
    // order, until Max tokens
    const ids = [sel], parent = [-1], level = [0], score = [1], perLevel = [1], cands = [0];
    nloc[sel] = 0;
    const ok = p => p.j >= 0 && Math.abs(p.cos) >= st.minCos && p.hr >= st.ev;
    let frontier = [0], full = false;
    for (let L = 1; L <= st.depth && frontier.length; L++) {
      const cand = [];
      for (const u of frontier) for (const p of partnersOf(ids[u])) if (ok(p) && nloc[p.j] < 0) cand.push([p.j, u,
          Math.abs(p.cos) * score[u]]);
      cand.sort((a, b) => (b[2] - a[2]) || (a[0] - b[0]));
      const uniq = new Set(cand.map(c => c[0]));
      cands.push(uniq.size);
      const nxt = [];
      for (const c of cand) {
        if (nloc[c[0]] >= 0) continue;
        if (ids.length >= st.maxN) { full = true; break; }
        nloc[c[0]] = ids.length; nxt.push(ids.length); ids.push(c[0]); parent.push(c[1]); level.push(L);
            score.push(c[2]);
      }
      perLevel.push(nxt.length);
      frontier = nxt;
    }
    const sp = relSprings(ids, nloc, st.minCos, st.ev), left = own.filter(p => !ok(p)).length;
    const dl = perLevel.slice(1).map((c, t) => fmtN(c) + " of " + fmtN(cands[t + 1]) + " candidate tokens at depth " +
        (t + 1)).join(", ");
    const info = "<b>" + esc(SYM[sel]) + "</b>: " + dl + " &middot; " + fmtN(ids.length) + " of max " + fmtN(st.maxN) +
        " tokens" + (full ? " (max reached)" : "") +
      " &middot; " + fmtN(sp.ea.length) + " springs of " + fmtN(sp.rows) + " partner rows among them (" + filt() + ")" +
      (left ? "<br>" + fmtN(own.length - left) + " of " + fmtN(own.length) +
          " partner rows of the selected token pass the filter" : "");
    return {ids: ids, parent: parent, level: level, centre: 0, springs: sp, info: info};
  }
  function buildMod() {
    if (!MOD_LIST.length || !N) return {msg: "0 modules."};
    if (!MODS.has(st.module)) st.module = (sel >= 0 && sel < N && MOD[sel] > 0) ? MOD[sel] : (hlMod > 0 ? hlMod :
        MOD_LIST[0].id);
    const m = st.module, ids = [], parent = [], dim = [];
    syncPicker();
    for (let i = 0; i < N; i++) if (MOD[i] === m) { nloc[i] = ids.length; ids.push(i); parent.push(-1); dim.push(0); }
    const nIn = ids.length;
    let nOut = 0;
    if (st.ring && nIn) {
      const GE = graphEdges(), cand = [], seenOut = new Set();
      for (let u = 0; u < nIn; u++) {
        const i = ids[u];
        for (let p = GE.off[i]; p < GE.off[i + 1]; p++) {
          const k = GE.adj[p], j = GE.A[k] === i ? GE.B[k] : GE.A[k];
          if (MOD[j] !== m && Math.abs(GE.C[k]) >= st.minCos && GE.EV[k] >= st.ev) { cand.push([j, u,
              Math.abs(GE.C[k])]); seenOut.add(j); }
        }
      }
      nOut = seenOut.size;
      cand.sort((a, b) => (b[2] - a[2]) || (a[0] - b[0]));
      const cap = Math.max(30, 2 * nIn);
      for (const c of cand) {
        if (ids.length - nIn >= cap) break;
        if (nloc[c[0]] >= 0) continue;
        nloc[c[0]] = ids.length; ids.push(c[0]); parent.push(c[1]); dim.push(1);
      }
    }
    const sp = graphSprings(ids, nloc, st.minCos, st.ev);
    if (ids.length > nIn) {                                    // outside tokens hang on the module only
      const ea = [], eb = [], ec = [], ev = [];
      for (let k = 0; k < sp.ea.length; k++) if (sp.ea[k] < nIn || sp.eb[k] < nIn) { ea.push(sp.ea[k]);
          eb.push(sp.eb[k]); ec.push(sp.ec[k]); ev.push(sp.ev[k]); }
      sp.ea = ea; sp.eb = eb; sp.ec = ec; sp.ev = ev;
    }
    const md = MODS.get(m);
    let info = "<b>M" + m + "</b>: ";
    if (md) info += "n_genes = " + fmtN(md.n) + ", n_plus = " + fmtN(md.np) + ", n_minus = " + fmtN(md.nm) +
        ", mean cos between arms = " + fmt(md.cb) + ", arms_opposite = " + (md.opp ? 1 : 0);
    info += "<br>" + fmtN(nIn) + " drawn tokens &middot; " + fmtN(sp.ea.length) + " springs of " + fmtN(sp.rows) +
        " graph edges among them (" + filt() + ")" +
      (st.ring ? " &middot; " + kOfN(ids.length - nIn, nOut) + " outside tokens (1 hop; dimmed)" : "");
    return {ids: ids, parent: parent, dim: dim, centre: -1, springs: sp, info: info};
  }
  function buildAll() {
    if (!N) return {msg: "0 drawn tokens."};
    const ids = new Int32Array(N);
    for (let i = 0; i < N; i++) { ids[i] = i; nloc[i] = i; }
    const sp = graphSprings(ids, nloc, st.minCos, st.ev);
    return {ids: ids, parent: null, centre: -1, springs: sp,
      info: "All <b>" + fmtN(N) + "</b> drawn tokens &middot; " + fmtN(sp.ea.length) + " springs of " + fmtN(sp.rows) +
        " graph edges (" + filt() + "); edges drawn for the selected token only"};
  }
  // start positions for genes that were not in the simulation before
  function place(g, px, py, keep) {
    const n = g.ids.length, rnd = mulberry(param("map_seed_placement") + n), s0 = S.s0;
    const done = Uint8Array.from(keep);
    if (kind !== "nbr") {
      // nodal-map coordinates (y up there, down here), scaled to about the simulation's equilibrium size
      const L = LAY[0];
      let cx = 0, cy = 0, c = 0, r2 = 0;
      for (let u = 0; u < n; u++) if (!(g.dim && g.dim[u])) { cx += L.x[g.ids[u]]; cy += L.y[g.ids[u]]; c++; }
      if (c) { cx /= c; cy /= c; }
      for (let u = 0; u < n; u++) if (!(g.dim && g.dim[u])) { const dx = L.x[g.ids[u]] - cx, dy = L.y[g.ids[u]] - cy;
          r2 += dx * dx + dy * dy; }
      const rms = Math.sqrt(r2 / Math.max(1, c)) || 1, sc = 0.5 * Math.sqrt(Math.max(S.rep, 10) * Math.max(c,
          2) / S.centre) / rms;
      for (let u = 0; u < n; u++) if (!done[u] && !(g.dim && g.dim[u])) {
        px[u] = (L.x[g.ids[u]] - cx) * sc + jit(rnd); py[u] = -(L.y[g.ids[u]] - cy) * sc + jit(rnd); done[u] = 1;
      }
    }
    // the rest around the gene they were reached from (which comes first); level-1 partners on a circle
    let n1 = 0;
    if (g.level) for (let u = 0; u < n; u++) if (g.level[u] === 1) n1++;
    let t1 = 0;
    for (let u = 0; u < n; u++) {
      if (done[u]) continue;
      const p = g.parent ? g.parent[u] : -1, bx = p >= 0 ? px[p] : 0, by = p >= 0 ? py[p] : 0;
      if (p < 0) { px[u] = bx; py[u] = by; done[u] = 1; continue; }
      let a, r;
      if (g.level && g.level[u] === 1) { a = 2 * Math.PI * (t1++ + 0.5 * rnd()) / Math.max(1, n1); r = s0 * 2.2; }
      else { a = 2 * Math.PI * rnd(); r = s0 * (0.8 + 0.6 * rnd()); }
      px[u] = bx + r * Math.cos(a); py[u] = by + r * Math.sin(a); done[u] = 1;
    }
  }
  const jit = rnd => (rnd() - 0.5) * 0.5;
  function rebuild(fresh) {
    st.dirty = false;
    const g = kind === "nbr" ? buildNbr() : kind === "mod" ? buildMod() : buildAll();
    const oldIds = st.ids, oldN = oldIds.length, ox = S.x, oy = S.y, ofx = S.fx, ofy = S.fy, ofix = S.fixed;
    if (!g.ids) {
      for (let u = 0; u < oldN; u++) loc[oldIds[u]] = -1;
      st.ids = new Int32Array(0); st.dim = new Uint8Array(0); st.level = new Uint8Array(0);
          st.byDeg = new Int32Array(0);
      S.load(0, [], [], [], [], []); S.alpha = 0;
      st.msg = g.msg || ""; st.info = ""; st.centre = -1; st.nRel = 0;
      showText(); req();
      return;
    }
    const ids = Int32Array.from(g.ids), n = ids.length;
    const px = new Float32Array(n), py = new Float32Array(n), keep = new Uint8Array(n),
        old = new Int32Array(n).fill(-1);
    let kept = 0;
    if (!fresh) for (let u = 0; u < n; u++) { const o = loc[ids[u]]; if (o >= 0) { old[u] = o; px[u] = ox[o];
        py[u] = oy[o]; keep[u] = 1; kept++; } }
    for (let u = 0; u < oldN; u++) loc[oldIds[u]] = -1;
    for (let u = 0; u < n; u++) { loc[ids[u]] = u; nloc[ids[u]] = -1; }
    place(g, px, py, keep);
    S.load(n, px, py, g.springs.ea, g.springs.eb, g.springs.ec);
    for (let u = 0; u < n; u++) if (old[u] >= 0 && (ofix[old[u]] & 1)) { S.fixed[u] = 1; S.fx[u] = ofx[old[u]];
        S.fy[u] = ofy[old[u]]; }
    if (g.centre >= 0) { const c = g.centre; S.fixed[c] |= 4; S.fx[c] = S.x[c]; S.fy[c] = S.y[c]; }
    st.ids = ids; st.dim = g.dim ? Uint8Array.from(g.dim) : new Uint8Array(n); st.level = g.level ?
        Uint8Array.from(g.level) : new Uint8Array(n);
    st.centre = g.centre; st.info = g.info || ""; st.msg = ""; st.src = g.springs.src;
        st.sev = Uint8Array.from(g.springs.ev || []);
    st.nRel = g.springs.ea.length;
    const order = Array.from({length: n}, (_, u) => u);
    order.sort((a, b) => (st.dim[a] - st.dim[b]) || (S.deg[b] - S.deg[a]));
    st.byDeg = Int32Array.from(order);
    const most = kept >= 0.6 * n;
    S.alpha = most ? 0.5 : (kind === "all" ? 0.3 : 1);
    if (fresh || !most) {
      st.follow = false;
      st.autoFit = !(kind === "all" && sel >= 0 && sel < N);
      if (kind === "all") st.centreSel = sel >= 0 && sel < N;
    }
    st.groupsDirty = true;
    showText(); req();
  }
  function showText() {
    msgEl.innerHTML = st.msg ? "<div>" + st.msg + "</div>" : ""; msgEl.classList.toggle("on", !!st.msg);
    let key = "";
    if (S.n) {
      const it = s => "<span class='it'>" + s + "</span> ";
      key = "<div class='ky'>" + it("<span class='key' style='border-color:" + POS + "'></span>cos &gt; 0") +
        it(S.oppRepel ? "<span class='keyd' style='border-color:" + NEG + "'></span>cos &lt; 0: push only" :
            "<span class='key' style='border-color:" + NEG + "'></span>cos &lt; 0: spring") +
        it("<span class='key' style='border-color:" + ZERO + "'></span>cos = 0") + it("width = abs(cos)") +
        (st.colour === 1 ? it("<span class='sw' style='background:" + ARMC["+"] + "'></span> arm_code 1") +
            it("<span class='sw' style='background:" + ARMC["-"] + "'></span> arm_code &minus;1") : "") + "</div>";
    }
    itxt.innerHTML = st.info ? st.info + key : "";
    infoEl.classList.toggle("none", !st.info && kind !== "mod");
    st.infoH = infoEl.classList.contains("none") ? 0 : infoEl.offsetHeight;
  }

  // ---------------------------------------------------------------- view
  function computeFit() {
    const n = S.n, x = S.x, y = S.y, top = (st.infoH ? st.infoH + 10 : 0) + 22, bot = 26, side = 24;
    if (!n) return {k: 1, tx: W / 2, ty: H / 2};
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    if (n > 3000) {                                            // robust bounds from a sample
      const step = Math.ceil(n / 3000), xs = [], ys = [];
      for (let u = 0; u < n; u += step) { xs.push(x[u]); ys.push(y[u]); }
      xs.sort((a, b) => a - b); ys.sort((a, b) => a - b);
      x0 = quant(xs, .01); x1 = quant(xs, .99); y0 = quant(ys, .01); y1 = quant(ys, .99);
    } else for (let u = 0; u < n; u++) { const a = x[u], b = y[u]; if (a < x0) x0 = a; if (a > x1) x1 = a;
        if (b < y0) y0 = b; if (b > y1) y1 = b; }
    const w = Math.max(x1 - x0, S.s0 * 3), h = Math.max(y1 - y0, S.s0 * 3);
    const k = Math.max(0.002, Math.min(3, (W - 2 * side) / w, (H - top - bot) / h));
    fitK = k;
    return (lastFit = {k: k, tx: W / 2 - (x0 + x1) / 2 * k, ty: top + (H - top - bot) / 2 - (y0 + y1) / 2 * k});
  }
  function resize() {
    const r = wrapEl.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    DPR = window.devicePixelRatio || 1;
    const w0 = W, h0 = H;
    W = r.width; H = r.height;
    cvs.width = Math.round(W * DPR); cvs.height = Math.round(H * DPR);
    if (!sized) { sized = true; Object.assign(T, computeFit()); Object.assign(V, T); }
    else if (!st.autoFit && !st.follow) { const dx = (W - w0) / 2, dy = (H - h0) / 2; V.tx += dx; V.ty += dy;
        T.tx += dx; T.ty += dy; }
    if (visible()) req();
  }
  new ResizeObserver(resize).observe(wrapEl);
  const SX = u => S.x[u] * V.k + V.tx, SY = u => S.y[u] * V.k + V.ty;
  // node radius: grows a little when zoomed in; smaller when there are many genes
  const nodeR = () => kind === "all" ? Math.max(1.6, Math.min(5, 2.2 * Math.pow(V.k / fitK, 0.4))) :
    Math.max(2.2, Math.min(9, 5 * Math.min(1, Math.sqrt(300 / Math.max(1, S.n))) * Math.pow(V.k / fitK, 0.3)));
  function centreSel() {
    st.centreSel = false;
    const u = sel >= 0 ? loc[sel] : -1;
    if (u < 0 || !sized) return;
    let far = 0;
    for (let p = S.off[u]; p < S.off[u + 1]; p++) {
      const k = S.adj[p], v = S.ea[k] === u ? S.eb[k] : S.ea[k];
      far = Math.max(far, Math.abs(S.x[v] - S.x[u]), Math.abs(S.y[v] - S.y[u]));
    }
    const f = computeFit(), k = far > 0 ? Math.min(f.k * 60, Math.max(f.k * 2, 0.4 * Math.min(W, H) / far)) : f.k * 6;
    T.k = k; T.tx = W / 2 - S.x[u] * k; T.ty = H / 2 - S.y[u] * k;
    st.autoFit = false; st.follow = true;
  }

  // ---------------------------------------------------------------- frame: simulation steps within a time budget, then
  // draw
  // at most TPS steps a second, whatever the size: alpha cools from a re-heat (0.8) in ~290 steps, so a small
  // simulation (cheap steps) plays the sign switch or a re-heat over ~2.4 s instead of settling in a few frames
  const BUDGET = 13, MAXT = 12, TPS = 120;
  function frame(now) {
    if (!sized) resize();
    const run = S.moving() && !st.paused;
    if (run) {
      st.frames.push(now);
      while (st.frames.length > 2 && st.frames[0] < now - 1000) st.frames.shift();
      st.debt = Math.min(MAXT, st.debt + (st.lastRun ? Math.min(100, now - st.lastRun) : 1000 / 60) * TPS / 1000);
      st.lastRun = now;
      // several steps per frame when fast (up to the TPS allowance); one step every other frame when one step takes
      // longer than ~3 frames
      if (st.debt >= 1 && (st.avgTick < 45 || (st.skip ^= 1))) {
        const t0 = performance.now();
        let k = 0;
        do { S.tick(); k++; } while (k < MAXT && k + 1 <= st.debt && performance.now() - t0 + st.avgTick < BUDGET);
        st.debt = Math.max(0, st.debt - k);
        const dt = (performance.now() - t0) / k;
        st.avgTick = st.avgTick ? 0.8 * st.avgTick + 0.2 * dt : dt; st.tpf = k;
      }
    } else { st.frames.length = 0; st.lastRun = 0; st.debt = 0; }
    const f = computeFit();
    if (st.autoFit) Object.assign(T, f);
    let moving = false;
    for (const key of ["k", "tx", "ty"]) {
      const d = T[key] - V[key];
      if (Math.abs(d) > (key === "k" ? V.k * 1e-3 : 0.3)) { V[key] += d * 0.25; moving = true; } else V[key] = T[key];
    }
    if (st.follow && sel >= 0 && loc[sel] >= 0) {               // keep the selected gene where it is on the screen ...
      const u = loc[sel];
      let far = 0;                                               // ... and zoom out when its partners drift out of view
      for (let p = S.off[u]; p < S.off[u + 1]; p++) {
        const k = S.adj[p], v = S.ea[k] === u ? S.eb[k] : S.ea[k];
        far = Math.max(far, Math.abs(S.x[v] - S.x[u]), Math.abs(S.y[v] - S.y[u]));
      }
      if (far > 0) T.k = Math.max(f.k, Math.min(T.k, 0.45 * Math.min(W, H) / far));
      T.tx = W / 2 - S.x[u] * T.k; T.ty = H / 2 - S.y[u] * T.k;
      if (!moving) { V.tx = T.tx; V.ty = T.ty; }
    }
    if (st.groupsDirty && kind === "all") makeGroups();
    const t1 = performance.now();
    draw();
    st.drawMs = performance.now() - t1;
    if (!run || now - st.lastStatus > 300) status();
    return run || moving;
  }
  function makeGroups() {
    st.groupsDirty = false;
    const g = new Map(), n = S.n, u0 = sel >= 0 ? loc[sel] : -1, near = new Set();
    if (u0 >= 0) for (let p = S.off[u0]; p < S.off[u0 + 1]; p++) { const k = S.adj[p]; near.add(S.ea[k] === u0 ?
        S.eb[k] : S.ea[k]); }
    for (let u = 0; u < n; u++) {
      const i = st.ids[u];
      let a = 1;
      if (hlMod >= 0 && MOD[i] !== hlMod) a = 0.13;
      if (u0 >= 0 && u !== u0 && !near.has(u)) a = Math.min(a, 0.45);
      const c = nodeColour(i), key = a + c;
      let e = g.get(key);
      if (!e) { e = {c: c, a: a, idx: []}; g.set(key, e); }
      e.idx.push(u);
    }
    st.groups = [...g.values()].sort((p, q) => (p.a - q.a) || ((q.c === GREY) - (p.c === GREY)));
    for (const e of st.groups) e.idx = Int32Array.from(e.idx);
  }
  // [node, cos] of the selected gene's springs, strongest first
  function selNeighbours() {
    const u = sel >= 0 ? loc[sel] : -1, out = [];
    if (u < 0) return out;
    for (let p = S.off[u]; p < S.off[u + 1]; p++) { const k = S.adj[p]; if (k < st.nRel) out.push([S.ea[k] === u ?
        S.eb[k] : S.ea[k], S.ec[k]]); }
    return out.sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  }
  function draw() {
    const n = S.n;
    g2.setTransform(1, 0, 0, 1, 0, 0);
    if (layer) layer(S.x || [], S.y || [], 1, n ? st.groups : null, V.k, V.tx, V.ty, DPR, nodeR());
    else { g2.fillStyle = SURF; g2.fillRect(0, 0, cvs.width, cvs.height); }
    g2.setTransform(DPR, 0, 0, DPR, 0, 0);
    if (!n) return;
    const r = nodeR(), nb = selNeighbours();
    if (kind !== "all") { drawEdges(); drawNodes(r); }
    else drawSelected(r, nb);
    if (kind === "mod") drawArmLabels(r);
    drawLabels(r, nb);
    if (st.hover >= 0 && st.hover < n) {
      g2.beginPath(); g2.arc(SX(st.hover), SY(st.hover), r + 3, 0, 2 * Math.PI);
      g2.lineWidth = 1.5; g2.strokeStyle = INK; g2.stroke();
    }
  }
  function drawEdges() {
    const m = Math.min(S.m, st.nRel), ea = S.ea, eb = S.eb, ec = S.ec, dim = st.dim, paths = [];
    const dens = Math.max(0.08, Math.min(1, Math.sqrt(160 / Math.max(1, m))));   // many edges: each one lighter
    for (let b = 0; b < 24; b++) paths.push(null);
    for (let e = 0; e < m; e++) {
      const a = ea[e], b = eb[e], c = ec[e], wb = Math.min(3, Math.floor(Math.abs(c) * 4)), col = cosColour(c);
      const bk = ((dim[a] || dim[b]) ? 12 : 0) + (col === NEG ? 4 : (col === ZERO ? 8 : 0)) + wb;
      const p = paths[bk] || (paths[bk] = new Path2D());
      p.moveTo(SX(a), SY(a)); p.lineTo(SX(b), SY(b));
    }
    g2.lineCap = "round";
    for (let bk = 0; bk < 24; bk++) {
      if (!paths[bk]) continue;
      const dimmed = bk >= 12, sgn = Math.floor((bk % 12) / 4), neg = sgn === 1, w = ((bk & 3) + 0.5) / 4,
          push = neg && S.oppRepel;
      g2.strokeStyle = sgn === 0 ? POS : (neg ? NEG : ZERO);
      g2.lineWidth = push ? 0.3 + 1.8 * w : 0.35 + 3 * w;    // thickness proportional to |cos|; pushers thinner
      g2.globalAlpha = dimmed ? 0.14 : dens * (push ? 0.1 + 0.25 * w : 0.3 + 0.5 * w);
      g2.setLineDash(push ? [5, 4] : []);
      g2.stroke(paths[bk]);
    }
    g2.setLineDash([]); g2.globalAlpha = 1;
  }
  function drawNodes(r0) {
    const n = S.n, ids = st.ids, dim = st.dim, fixed = S.fixed;
    for (let pass = 0; pass < 2; pass++) for (let u = 0; u < n; u++) {
      if ((dim[u] ? 0 : 1) !== pass) continue;
      const i = ids[u], X = SX(u), Y = SY(u);
      if (X < -20 || Y < -20 || X > W + 20 || Y > H + 20) continue;
      const r = i === sel ? r0 + 3 : (pset.has(i) && kind === "nbr") ? r0 + 1 : r0;
      g2.beginPath(); g2.arc(X, Y, r, 0, 2 * Math.PI);
      g2.globalAlpha = dim[u] ? 0.5 : 1;
      g2.fillStyle = dim[u] ? GREY : nodeColour(i); g2.fill();
      if (n < 800) { g2.lineWidth = 1; g2.strokeStyle = SURF; g2.stroke(); }
      g2.globalAlpha = 1;
      if (fixed[u] & 5) { g2.beginPath(); g2.arc(X, Y, r + (i === sel ? 4.5 : 2.2), 0, 2 * Math.PI);
          g2.lineWidth = 1.6; g2.strokeStyle = INK2; g2.stroke(); }
      if (i === sel) { g2.beginPath(); g2.arc(X, Y, r + 1, 0, 2 * Math.PI); g2.lineWidth = 2.5; g2.strokeStyle = INK;
          g2.stroke(); }
    }
  }
  function drawSelected(r, nb) {                                // all-genes tab: edges only for the selected gene
    const u0 = sel >= 0 ? loc[sel] : -1;
    if (u0 < 0) return;
    const X0 = SX(u0), Y0 = SY(u0);
    for (const [v, c] of nb) {
      const a = Math.abs(c);
      g2.strokeStyle = cosColour(c); g2.globalAlpha = 0.35 + 0.55 * a; g2.lineWidth = 0.6 + 2.6 * a;
      g2.setLineDash(c < 0 && S.oppRepel ? [5, 4] : []);
      g2.beginPath(); g2.moveTo(X0, Y0); g2.lineTo(SX(v), SY(v)); g2.stroke();
    }
    g2.setLineDash([]); g2.globalAlpha = 1;
    for (const [v, c] of nb) {
      g2.beginPath(); g2.arc(SX(v), SY(v), r + 1.5, 0, 2 * Math.PI);
      g2.fillStyle = nodeColour(st.ids[v]); g2.fill(); g2.lineWidth = 2; g2.strokeStyle = cosColour(c); g2.stroke();
    }
    for (let u = 0; u < S.n; u++) if (S.fixed[u] & 5) { g2.beginPath(); g2.arc(SX(u), SY(u), r + 2.2, 0, 2 * Math.PI);
        g2.lineWidth = 1.6; g2.strokeStyle = INK2; g2.stroke(); }
    g2.beginPath(); g2.arc(X0, Y0, r + 4, 0, 2 * Math.PI);
    g2.fillStyle = nodeColour(sel); g2.fill(); g2.lineWidth = 2.5; g2.strokeStyle = INK; g2.stroke();
  }
  function armSplit() {                                       // per arm: [sum x, sum y, n, sum x^2 + y^2, top screen y]
    const s = {"+": [0, 0, 0, 0, Infinity], "-": [0, 0, 0, 0, Infinity]};
    for (let u = 0; u < S.n; u++) {
      if (st.dim[u]) continue;
      const v = s[ARM[st.ids[u]]];
      if (!v) continue;
      const x = S.x[u], y = S.y[u], Y = SY(u);
      v[0] += x; v[1] += y; v[2]++; v[3] += x * x + y * y; if (Y < v[4]) v[4] = Y;
    }
    return s;
  }
  function drawArmLabels(r) {
    // "arm_code 1" / "arm_code -1" over each arm when their centroids are further apart than the arms are wide
    const md = MODS.get(st.module);
    if (!md || !md.opp) return;
    const s = armSplit(), p = s["+"], m = s["-"];
    if (p[2] < 2 || m[2] < 2) return;
    const c = v => [v[0] / v[2], v[1] / v[2]], sd = v => { const q = c(v); return Math.sqrt(Math.max(0,
        v[3] / v[2] - q[0] * q[0] - q[1] * q[1])); };
    const cp = c(p), cm = c(m);
    if (Math.hypot(cp[0] - cm[0], cp[1] - cm[1]) < 1.3 * (sd(p) + sd(m)) / 2) return;
    g2.textAlign = "center"; g2.textBaseline = "middle";
    halo(g2, "arm_code 1 (" + p[2] + ")", cp[0] * V.k + V.tx, Math.max(14, p[4] - r - 14), "700 13px " + FF, ARMC["+"]);
    halo(g2, "arm_code −1 (" + m[2] + ")", cm[0] * V.k + V.tx, Math.max(14, m[4] - r - 14), "700 13px " + FF,
        ARMC["-"]);
  }
  function drawLabels(r, nb) {
    const n = S.n, label = Labeler(g2), seen = new Uint8Array(n), ids = st.ids;
    g2.textAlign = "left"; g2.textBaseline = "middle";
    const zoom = V.k / fitK, everyone = kind === "all" ? zoom > 5 : (n <= 150 || zoom > 1.8);
    let placed = 0;
    const put = (u, font, colour, hgt) => {
      if (seen[u] || placed > LABEL_CAP) return;
      seen[u] = 1;
      const X = SX(u), Y = SY(u);
      if (X < -40 || Y < -10 || X > W || Y > H + 10) return;
      if (label(SYM[ids[u]], X + r + 4, Y, font, colour, hgt)) placed++;
    };
    const u0 = sel >= 0 ? loc[sel] : -1;
    if (u0 >= 0) put(u0, "700 13px " + FF, INK, 15);
    for (const [v, _c] of nb) put(v, "600 11px " + FF, INK2, 12);
    if (st.hover >= 0 && st.hover < n) put(st.hover, "600 11px " + FF, INK, 12);
    for (let u = 0; u < n; u++) if (S.fixed[u] & 5) put(u, "600 11px " + FF, INK2, 12);
    if (everyone) for (const u of st.byDeg) { if (placed > LABEL_CAP) break; put(u, "11px " + FF, st.dim[u] ?
        "#a3a29b" : INK2, 12); }
  }

  // ---------------------------------------------------------------- status line and tooltip
  function fps() { const f = st.frames; return f.length > 2 ? (f.length - 1) * 1000 / (f[f.length - 1] - f[0]) : 0; }
  function status() {
    st.lastStatus = performance.now();
    if (!S.n) { statusEl.textContent = ""; return; }
    const s = [fmtN(S.n) + " tokens", fmtN(st.nRel) + " springs",
      st.paused ? "paused" : S.moving() ? "moving (alpha " + S.alpha.toFixed(2) + ")" : "settled"];
    const f = fps();
    if (f && !st.paused && S.moving()) s.push(Math.round(f) + " frames/s, " + st.tpf + " step" + (st.tpf === 1 ? "" :
        "s") + " per frame");
    s.push("drag a token = move it, double-click = pin, click = select, wheel = zoom");
    statusEl.textContent = s.join("  ·  ");
  }
  function springOf(a, b) {                                   // [cos, evidence code] of the spring a-b, or null
    if (a < 0 || b < 0) return null;
    for (let p = S.off[a]; p < S.off[a + 1]; p++) { const k = S.adj[p]; if (k < st.nRel && (S.ea[k] === a ? S.eb[k] :
        S.ea[k]) === b) return [S.ec[k], st.sev && k < st.sev.length ? st.sev[k] : 2]; }
    return null;
  }
  function showTipP(u, mx, my) {
    const i = st.ids[u];
    let h = tipHtml(i);
    if (sel >= 0 && i !== sel) {
      const sp = springOf(loc[sel], u);
      if (sp) h += "<br>spring with " + esc(SYM[sel]) + ": cos = " + fmt(sp[0]) + ", half_rule_code " + sp[1];
    }
    if (st.dim[u]) h += "<br><span class='m'>outside the module</span>";
    h += "<br><span class='m'>" + ((S.fixed[u] & 5) ? "pinned: double-click to unpin" :
        "drag to move, double-click to pin") + "</span>";
    placeTip(tipEl, h, mx, my, W, H);
  }
  const hideTipP = () => { tipEl.style.display = "none"; };

  // ---------------------------------------------------------------- pointer: drag a gene, pan, zoom, click,
  // double-click
  function hit(mx, my) {
    const n = S.n, r = Math.max(7, nodeR() + 3);
    let best = -1, bd = r * r;
    for (let u = 0; u < n; u++) {
      const dx = SX(u) - mx, dy = SY(u) - my, d = dx * dx + dy * dy;
      if (d < bd) { bd = d; best = u; }
    }
    return best;
  }
  const world = p => [(p[0] - V.tx) / V.k, (p[1] - V.ty) / V.k];
  function zoomAtP(mx, my, f, immediate) {
    const k = Math.min(fitK * 400, Math.max(fitK * 0.2, T.k * f)), g = k / T.k;
    T.tx = mx - (mx - T.tx) * g; T.ty = my - (my - T.ty) * g; T.k = k;
    if (immediate) Object.assign(V, T);
    st.autoFit = false; st.follow = false;
    req();
  }
  cvs.addEventListener("pointerdown", e => {
    cvs.setPointerCapture(e.pointerId);
    const p = local(e, cvs);
    ptrs.set(e.pointerId, p);
    downAt = p; dragged = false;
    if (ptrs.size === 2) {
      const [a, b] = [...ptrs.values()];
      pinch = {d: Math.hypot(a[0] - b[0], a[1] - b[1]), k: T.k};
      if (st.drag >= 0) { S.fixed[st.drag] &= ~2; S.alphaTarget = 0; st.drag = -1; }
      return;
    }
    const u = e.button === 0 ? hit(p[0], p[1]) : -1;
    if (u >= 0) { st.drag = u; S.fx[u] = S.x[u]; S.fy[u] = S.y[u]; S.fixed[u] |= 2; }
    cvs.classList.add("drag");
  });
  cvs.addEventListener("pointermove", e => {
    const p = local(e, cvs);
    if (ptrs.has(e.pointerId)) {
      const q0 = ptrs.get(e.pointerId);
      ptrs.set(e.pointerId, p);
      if (ptrs.size === 2 && pinch) {
        const [a, b] = [...ptrs.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        zoomAtP((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (pinch.k * d / Math.max(pinch.d, 1)) / T.k, true);
        dragged = true;
        return;
      }
      if (Math.abs(p[0] - downAt[0]) + Math.abs(p[1] - downAt[1]) > 3) dragged = true;
      if (st.drag >= 0) {
        if (!dragged) return;
        const u = st.drag, w = world(p);
        S.fx[u] = w[0]; S.fy[u] = w[1];
        if (st.paused) { S.x[u] = w[0]; S.y[u] = w[1]; }
        else { S.alphaTarget = 0.3; S.heat(0.15); }
        st.autoFit = false;
        hideTipP(); req();
        return;
      }
      const dx = p[0] - q0[0], dy = p[1] - q0[1];
      V.tx += dx; V.ty += dy; T.tx += dx; T.ty += dy;
      st.autoFit = false; st.follow = false;
      hideTipP(); req();
      return;
    }
    const u = hit(p[0], p[1]);
    if (u !== st.hover) { st.hover = u; cvs.classList.toggle("onnode", u >= 0); req(); }
    if (u >= 0) showTipP(u, p[0], p[1]); else hideTipP();
  });
  function endP(e) {
    ptrs.delete(e.pointerId);
    if (ptrs.size < 2) pinch = null;
    if (ptrs.size === 0) cvs.classList.remove("drag");
  }
  cvs.addEventListener("pointerup", e => {
    const wasDrag = dragged, u = st.drag;
    endP(e);
    if (u >= 0) { S.fixed[u] &= ~2; S.alphaTarget = 0; st.drag = -1; req(); }
    if (e.button !== 0) return;
    // every press-release is kept, a micro-drag too (the browser may count it as one click of a double-click): the
    // double-click then pins the gene of its own first click, not that of an earlier click
    const i = u >= 0 ? st.ids[u] : -1;
    prevClick = lastClick; lastClick = {id: i, t: performance.now(), pinned: u >= 0 && (S.fixed[u] & 5) !== 0};
    if (!wasDrag) {
      if (i >= 0 && i !== sel) {
        clearTimeout(clickTimer);
        const g0 = selGen;                                       // wait: a double-click pins instead; any other
        clickTimer = setTimeout(() => { if (selGen === g0) select(i, false, kind); }, DBL_MS);
            // selection meanwhile wins
      }
    }
  });
  cvs.addEventListener("pointercancel", e => { endP(e); if (st.drag >= 0) { S.fixed[st.drag] &= ~2; S.alphaTarget = 0;
      st.drag = -1; } });
  cvs.addEventListener("pointerleave", () => { if (st.hover >= 0) { st.hover = -1; req(); } hideTipP(); });
  cvs.addEventListener("dblclick", e => {
    clearTimeout(clickTimer);                                    // the second click selects nothing (no re-centring)
    const p = local(e, cvs);
    // the gene of the double-click's first click, wherever it is now (its selection may have rebuilt the view)
    const c = prevClick && lastClick && lastClick.t - prevClick.t < 1000 && performance.now() - lastClick.t < 1000 ?
        prevClick : null;
    prevClick = lastClick = null;
    const u = c ? (c.id >= 0 ? loc[c.id] : -1) : hit(p[0], p[1]);
    if (u < 0) { zoomAtP(p[0], p[1], 2, false); return; }
    if (c ? c.pinned : (S.fixed[u] & 5)) S.fixed[u] &= ~5;      // pinned (by you, or the centre) before: unpin
    else { S.fixed[u] = (S.fixed[u] & ~4) | 1; S.fx[u] = S.x[u]; S.fy[u] = S.y[u]; }   // else pinned by you
    S.heat(0.1); setPaused(false); req();
    if (st.hover === u) showTipP(u, p[0], p[1]);
  });
  cvs.addEventListener("wheel", e => {
    e.preventDefault();
    const [mx, my] = local(e, cvs), dy = e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY;
    zoomAtP(mx, my, Math.exp(-dy * 0.0016), false);
    hideTipP();
  }, {passive: false});

  // ---------------------------------------------------------------- controls
  function segSet(k, on, nb) { for (let t = 0; t < nb; t++) { const b = q(k + t); if (b) b.setAttribute("aria-pressed",
      t === on); } }
  function setPaused(p) {
    st.paused = p;
    const b = q("pause");
    b.textContent = p ? "Resume" : "Pause"; b.setAttribute("aria-pressed", p);
    status(); req();
  }
  function setOpp(rep) {
    S.oppRepel = rep; segSet("opp", rep ? 1 : 0, 2);
    S.heat(kind === "all" ? 0.5 : 0.8); setPaused(false); showText(); req();
  }
  function setModule(m) {
    if (!MODS.has(m)) return;
    if (m !== st.module) { st.module = m; st.dirty = true; }
    syncPicker();
    if (m !== hlMod) highlight(m);                             // the side panel shows the module card
    if (st.dirty && visible()) rebuild(false);
  }
  function syncPicker() {
    const s = q("msel");
    if (!s) return;
    if (!s.options.length) s.innerHTML = MOD_LIST.map(m => "<option value='" + m.id + "'>" + esc("M" + m.id + " (" +
        fmtN(m.n) + " tokens)") + "</option>").join("");
    s.value = String(st.module);
  }
  pane.addEventListener("click", e => {
    const b = e.target.closest("button[data-k]");
    if (!b) return;
    const k = b.dataset.k;
    if (k === "opp0" || k === "opp1") setOpp(k === "opp1");
    else if (k === "col0" || k === "col1") { st.colour = k === "col1" ? 1 : 0; segSet("col", st.colour, 2);
        st.groupsDirty = true; showText(); req(); }
    else if (k === "pause") setPaused(!st.paused);
    else if (k === "heat") { S.heat(kind === "all" ? 0.5 : 0.8); setPaused(false); }
    else if (k === "reset") { rebuild(true); st.autoFit = true; st.follow = false; setPaused(false); }
    else if (k === "fit") { st.autoFit = true; st.follow = false; req(); }
    else if (/^dep[0-3]$/.test(k)) { st.depth = +k.slice(3) + 1; segSet("dep", st.depth - 1, 4); rebuild(false); }
    else if (k === "mselg") { if (sel >= 0 && sel < N && MOD[sel] > 0) setModule(MOD[sel]); }
  });
  const out = (k, v) => { const o = q(k + "o"); if (o) o.textContent = v; };
  const sliders = () => {
    S.rep = +q("rep").value; S.spr = +q("spr").value / 100; st.minCos = +q("min").value / 100;
    out("rep", S.rep); out("spr", S.spr.toFixed(2) + " x"); out("min", st.minCos.toFixed(2));
    if (q("max")) out("max", q("max").value);
  };
  sliders();
  q("rep").addEventListener("input", () => { sliders(); S.heat(0.3); setPaused(false); });
  q("spr").addEventListener("input", () => { sliders(); S.heat(0.3); setPaused(false); });
  q("min").addEventListener("input", sliders);
  q("min").addEventListener("change", () => { sliders(); rebuild(false); });
  q("ev").addEventListener("change", () => { st.ev = +q("ev").value; rebuild(false); });
  if (q("max")) {
    q("max").addEventListener("input", sliders);
    q("max").addEventListener("change", () => { st.maxN = Math.max(20, Math.min(2000, +q("max").value ||
        param("map_nbr_max"))); q("max").value = st.maxN; sliders(); rebuild(false); });
  }
  if (q("msel")) q("msel").addEventListener("change", () => setModule(+q("msel").value));
  if (q("ring")) q("ring").addEventListener("change", () => { st.ring = q("ring").checked; rebuild(false); });

  // ---------------------------------------------------------------- the rest of the page talks to the tab through
  // these
  return {
    frame: frame,
    show: () => {
      resize();
      const first = !S.n && !st.msg;
      if (st.dirty || first) rebuild(st.fresh);
      st.fresh = false;
      if (first) { Object.assign(T, computeFit()); Object.assign(V, T); }
      if (kind === "all" && st.centreSel) { centreSel(); Object.assign(V, T); }
      showText(); status(); req();
    },
    onSelect: origin => {
      if (kind === "nbr") st.dirty = true;
      else if (kind === "mod") {
        if (origin !== "mod" && sel >= 0 && sel < N && MOD[sel] > 0 && MOD[sel] !== st.module) { st.module = MOD[sel];
            st.dirty = true; syncPicker(); }
      } else if (origin !== "all") st.centreSel = sel >= 0 && sel < N;
      st.groupsDirty = true;
      if (visible()) { if (st.dirty) rebuild(false); if (st.centreSel) centreSel(); req(); }
    },
    onHighlight: m => {
      if (kind === "mod" && m > 0 && m !== st.module && MODS.has(m)) { st.module = m; st.dirty = true; syncPicker(); }
      st.groupsDirty = true;
      if (visible()) { if (st.dirty) rebuild(false); req(); }
    },
    togglePause: () => setPaused(!st.paused),
    state: () => ({kind: kind, n: S.n, m: S.m, ids: Array.from(st.ids), x: Array.from(S.x || []), y: Array.from(S.y ||
        []),
      fixed: Array.from(S.fixed || []), alpha: S.alpha, moving: S.moving(), paused: st.paused, opposite: S.oppRepel ?
          "repel" : "attract",
      module: st.module, depth: st.depth, msg: st.msg, springs: st.src, ticks: S.ticks, minCos: st.minCos, ev: st.ev,
      maxN: st.maxN, edges: Array.from(S.ec || []).map((c, k) => [S.ea[k], S.eb[k], c])}),
    screen: i => { const u = i >= 0 && i < NA ? loc[i] : -1; return u < 0 ? null : {x: SX(u), y: SY(u), w: W, h: H}; },
    stats: () => ({fps: fps(), tickMs: st.avgTick, drawMs: st.drawMs, ticksPerFrame: st.tpf, alpha: S.alpha, n: S.n, m:
        S.m}),
    benchTick: k => { const a = S.alpha; S.alpha = Math.max(a, 0.5); const t0 = performance.now(); for (let r = 0;
        r < k; r++) S.tick(); const ms = (performance.now() - t0) / k; return ms; },
  };
}

// ================================================================ the vector-space tour: the gene vectors in k
// dimensions
// A grand tour (Asimov; Buja et al.): the unit gene vectors (embed stage) projected onto a 2D plane that moves along
// the geodesic between random planes (principal angles of the 2 x 2 matrix Fa' Fz, a closed-form SVD), so every
// view is a true linear projection of the space; or, in axis mode, onto two of the space's axes (components).
function svd2(a, b, c, d) {                         // [[a, b], [c, d]] = R(ph) diag(s1, s2) R(th), R = rotation
  const E = (a + d) / 2, F = (a - d) / 2, G = (c + b) / 2, H = (c - b) / 2;
  const Q = Math.hypot(E, H), R = Math.hypot(F, G), a1 = Math.atan2(G, F), a2 = Math.atan2(H, E);
  return {s1: Q + R, s2: Q - R, th: (a2 - a1) / 2, ph: (a2 + a1) / 2};
}
function TourPane() {
  const pane = $("pane-tour"), TD = D.tour || {}, TM = D.stamp.tour || {}, K = TD.k || 0, TC = TD.cols || [],
      n = TC.length;
  // tour row t <-> entry TE[t]; entry -> tour row TI[e] (-1: not in the tour)
  const TE = Int32Array.from(TC.map(c => ENT_OF[c])), TI = new Int32Array(NA).fill(-1);
  for (let t = 0; t < n; t++) TI[TE[t]] = t;
  const VP = TM.var_pct || [];
  const opt = labels => labels.map((l, t) => "<option value='" + t + "'>" + l + "</option>").join("");
  const axl = a => "axis " + (a + 1) + (VP[a] != null ? " (" + fmt(VP[a]) + " %)" : "");
  let h = "<div class='bars'><div class='bar'>" +
    "<span class='seg'><button data-k='play' aria-pressed='true' title='Play / pause the tour (space)'>Pause</button>" +
    "<button data-k='new' title='Turn toward a new random direction'>New direction</button></span>" +
    "<div class='grp'>View <span class='seg'><button data-k='m0' aria-pressed='true' title='A slowly rotating 2D " +
        "window on the full space'>Tour</button>" +
    "<button data-k='m1' aria-pressed='false' title='Two axes of the space, chosen below'>Axes</button></span></div>" +
    "<label class='grp' title='Horizontal axis'>x <select class='tsel' data-k='ai'>" + opt(Array.from({length: K}, (_,
        a) => axl(a))) + "</select></label>" +
    "<label class='grp' title='Vertical axis'>y <select class='tsel' data-k='aj'>" + opt(Array.from({length: K}, (_,
        a) => axl(a))) + "</select></label>" +
    "<label class='rng' title='How fast the window turns (radians per second)'>Speed <input type='range' " +
        "data-k='spd' min='2' max='100' step='1' value='20'><output data-k='spdo'></output></label>" +
    "<div class='grp'>Colour <span class='seg'><button data-k='c0' aria-pressed='true'>Module</button><button " +
        "data-k='c1' aria-pressed='false'>Arm</button></span></div>" +
    "<button class='btn' data-k='fit' title='Undo pan and zoom'>Reset view</button></div></div>";
  h += "<div class='wrap'><canvas></canvas><div class='info'><div class='itxt'></div></div><div " +
      "class='msg'></div><div class='tip'></div><div class='status'></div></div>";
  pane.innerHTML = h;
  const q = k => pane.querySelector("[data-k='" + k + "']");
  const wrapEl = pane.querySelector(".wrap"), cvs = pane.querySelector("canvas"), g2 = cvs.getContext("2d");
  const tipEl = pane.querySelector(".tip"), itxt = pane.querySelector(".itxt"), msgEl = pane.querySelector(".msg"),
      statusEl = pane.querySelector(".status");
  const layer = PointLayer(cvs, g2);
  const st = {mode: 0, playing: true, speed: 0.2, colour: 0, ai: 0, aj: 1, zoom: 1, panX: 0, panY: 0, rmsS: 0, hover:
      -1,
    frames: [], projMs: 0, drawMs: 0, last: 0, groups: null, groupsDirty: true, moves: 0};
  let W = 1, H = 1, DPR = 1, sized = false, VV = null, SCL = 1, TX = 0, TY = 0, rms = 0;
  const PXt = new Float32Array(n), PYt = new Float32Array(n);
  const F = new Float64Array(2 * K), f1 = new Float32Array(K), f2 = new Float32Array(K);
  let move = null;                                  // {len, at(t, out), t}
  const queue = [];                                 // moves still to make (axis mode: orient after the plane)
  const rnd = mulberry(param("map_seed_tour"));
  if (K >= 2) { F[0] = 1; F[K + 1] = 1; }
  if (!K || !n) {
    msgEl.innerHTML = "<div>0 tour rows: embed/gene_unit.npy " + esc(TM.reason || "holds no row of a drawn token") +
        ".</div>";
    msgEl.classList.add("on");
  }
  q("ai").value = "0"; q("aj").value = String(Math.min(1, K - 1));

  function decode() {
    if (VV || !K || !n) return;
    const Q8 = b64bytes(TD.q), sc = TM.scale || [];
    VV = new Float32Array(n * K);
    for (let i = 0, o = 0; i < n; i++) for (let a = 0; a < K; a++, o++) { const v = Q8[o]; VV[o] = (v > 127 ? v - 256 :
        v) * (sc[a] || 1) / 127; }
  }
  // ---------------------------------------------------------------- frames (k x 2, columns orthonormal)
  const col = (M, c, a) => M[c * K + a];
  function orth(M) {                                // Gram-Schmidt on the two columns, in place
    let s = 0;
    for (let a = 0; a < K; a++) s += M[a] * M[a];
    s = Math.sqrt(s) || 1;
    for (let a = 0; a < K; a++) M[a] /= s;
    let d = 0;
    for (let a = 0; a < K; a++) d += M[a] * M[K + a];
    for (let a = 0; a < K; a++) M[K + a] -= d * M[a];
    s = 0;
    for (let a = 0; a < K; a++) s += M[K + a] * M[K + a];
    s = Math.sqrt(s) || 1;
    for (let a = 0; a < K; a++) M[K + a] /= s;
    return M;
  }
  function gauss() { const u = Math.max(1e-12, rnd()), v = rnd();
      return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
  function randomFrame() { const M = new Float64Array(2 * K); for (let a = 0; a < 2 * K; a++) M[a] = gauss();
      return orth(M); }
  function axisFrame(i, j, sj) { const M = new Float64Array(2 * K); M[i] = 1; M[K + j] = sj || 1; return M; }
  const dot = (A, ca, B, cb) => { let s = 0; for (let a = 0; a < K; a++) s += A[ca * K + a] * B[cb * K + a]; return s;
      };
  function geo(Fa, Fz) {
    // the geodesic from plane Fa to plane Fz: principal directions Ga = Fa U, Gz = Fz V of Fa' Fz = U S V',
    // then F(t) = [Ga_c cos(t th_c) + Gp_c sin(t th_c)] U' (F(0) = Fa)
    const r = svd2(dot(Fa, 0, Fz, 0), dot(Fa, 0, Fz, 1), dot(Fa, 1, Fz, 0), dot(Fa, 1, Fz, 1));
    let u = [[Math.cos(r.ph), -Math.sin(r.ph)], [Math.sin(r.ph), Math.cos(r.ph)]], s2 = r.s2;
    if (s2 < 0) { s2 = -s2; u = [[u[0][0], -u[0][1]], [u[1][0], -u[1][1]]]; }
    const v = [[Math.cos(r.th), Math.sin(r.th)], [-Math.sin(r.th), Math.cos(r.th)]];
    const th = [Math.acos(Math.min(1, Math.max(-1, r.s1))), Math.acos(Math.min(1, s2))];
    const Ga = new Float64Array(2 * K), Gp = new Float64Array(2 * K);
    for (let c = 0; c < 2; c++) {
      let nn = 0;
      for (let a = 0; a < K; a++) {
        const ga = col(Fa, 0, a) * u[0][c] + col(Fa, 1, a) * u[1][c], gz = col(Fz, 0, a) * v[0][c] + col(Fz, 1,
            a) * v[1][c];
        Ga[c * K + a] = ga; Gp[c * K + a] = gz - Math.cos(th[c]) * ga; nn += Gp[c * K + a] * Gp[c * K + a];
      }
      nn = Math.sqrt(nn);
      for (let a = 0; a < K; a++) Gp[c * K + a] = nn > 1e-9 ? Gp[c * K + a] / nn : 0;
    }
    return {len: Math.hypot(th[0], th[1]), at: (t, out) => {
      const c0 = Math.cos(t * th[0]), s0 = Math.sin(t * th[0]), c1 = Math.cos(t * th[1]), s1 = Math.sin(t * th[1]);
      for (let a = 0; a < K; a++) {
        const h0 = Ga[a] * c0 + Gp[a] * s0, h1 = Ga[K + a] * c1 + Gp[K + a] * s1;
        out[a] = h0 * u[0][0] + h1 * u[0][1]; out[K + a] = h0 * u[1][0] + h1 * u[1][1];
      }
    }};
  }
  function rot(F0, alpha) {                         // F0 R(alpha t): a turn within the plane
    const A0 = Float64Array.from(F0);
    return {len: Math.abs(alpha), at: (t, out) => {
      const c = Math.cos(alpha * t), s = Math.sin(alpha * t);
      for (let a = 0; a < K; a++) { out[a] = A0[a] * c + A0[K + a] * s; out[K + a] = -A0[a] * s + A0[K + a] * c; }
    }};
  }
  function flip(F0, b) {                            // the second column turns by 180 degrees through direction b
    const A0 = Float64Array.from(F0);
    return {len: Math.PI, at: (t, out) => {
      const c = Math.cos(Math.PI * t), s = Math.sin(Math.PI * t);
      for (let a = 0; a < K; a++) { out[a] = A0[a]; out[K + a] = A0[K + a] * c + b[a] * s; }
    }};
  }
  function start(m) { move = m; move.t = 0; st.moves++; }
  function next() {
    // the next move: queued (axis mode), else a new random plane while the tour plays
    move = null;
    while (queue.length && !move) {
      const job = queue.shift();
      if (job.kind === "plane") start(geo(orth(F), job.Fz));
      else if (job.kind === "orient") {
        // the plane is reached; turn within it so that x = axis i and y = axis j exactly (a mirror image: turn to
        // (axis i, -axis j), then swing the y axis round through a third axis)
        const i = job.i, j = job.j, w00 = F[i], w01 = F[K + i], w10 = F[j], w11 = F[K + j], det = w00 * w11 - w01 * w10;
        if (det >= 0) { const al = Math.atan2(w01, w00); if (Math.abs(al) > 1e-6) start(rot(F, al)); }
        else {
          const al = Math.atan2(w01, w00);
          if (Math.abs(al) > 1e-6) start(rot(F, al));
          let l = 0; while (l === i || l === j) l++;
          queue.unshift({kind: "flip", l: l});
        }
      } else if (job.kind === "flip" && K >= 3) {
        const b = new Float64Array(K); b[job.l] = 1;
        start(flip(F, b));
      } else if (job.kind === "snap") F.set(axisFrame(job.i, job.j));   // exact axes (the moves end within rounding)
    }
    if (!move && st.mode === 0 && st.playing) start(geo(orth(F), randomFrame()));
  }
  function setAxes(i, j) {
    i = Math.max(0, Math.min(K - 1, i | 0)); j = Math.max(0, Math.min(K - 1, j | 0));
    if (i === j) j = (i + 1) % K;
    st.ai = i; st.aj = j; q("ai").value = String(i); q("aj").value = String(j);
    queue.length = 0;
    queue.push({kind: "plane", Fz: axisFrame(i, j)}, {kind: "orient", i: i, j: j}, {kind: "snap", i: i, j: j});
    next();
    if (!st.playing) setPlaying(true);           // choosing axes is a request to turn there (Pause holds the turn)
    showText(); req();
  }
  function setMode(m) {
    st.mode = m;
    for (let t = 0; t < 2; t++) q("m" + t).setAttribute("aria-pressed", t === m);
    if (m === 1) setAxes(st.ai, st.aj);
    else { queue.length = 0; if (!move) next(); showText(); req(); }
  }
  function setPlaying(p) {
    st.playing = p; const b = q("play");
    b.textContent = p ? "Pause" : "Play"; b.setAttribute("aria-pressed", p);
    if (p && st.mode === 0 && !move) next();
    st.last = 0; req();
  }

  // ---------------------------------------------------------------- projection and drawing
  function project() {
    for (let a = 0; a < K; a++) { f1[a] = F[a]; f2[a] = F[K + a]; }
    const V_ = VV;
    let ss = 0;
    for (let i = 0, o = 0; i < n; i++, o += K) {
      let x = 0, y = 0;
      for (let a = 0; a < K; a++) { const v = V_[o + a]; x += v * f1[a]; y += v * f2[a]; }
      PXt[i] = x; PYt[i] = y; ss += x * x + y * y;
    }
    rms = Math.sqrt(ss / Math.max(1, 2 * n));
  }
  function view() {
    if (!st.rmsS) st.rmsS = rms || 0.1;
    st.rmsS += (rms - st.rmsS) * 0.06;
    SCL = st.zoom * 0.45 * Math.min(W, H) / (3.2 * Math.max(st.rmsS, 1e-6));
    TX = W / 2 + st.panX; TY = H / 2 + st.panY;
  }
  const sxT = i => PXt[i] * SCL + TX, syT = i => -PYt[i] * SCL + TY;
  function makeGroups() {
    st.groupsDirty = false;
    const g = new Map(), selOn = sel >= 0 && TI[sel] >= 0;
    for (let t = 0; t < n; t++) {
      const i = TE[t];
      let a = 1;
      if (hlMod >= 0 && MOD[i] !== hlMod) a = 0.13;
      if (selOn && i !== sel && !pset.has(i)) a = Math.min(a, 0.4);
      const c = st.colour === 1 ? (ARMC[ARM[i]] || GREY) : modColour(MOD[i]), key = a + c;
      let e = g.get(key);
      if (!e) { e = {c: c, a: a, idx: []}; g.set(key, e); }
      e.idx.push(t);
    }
    st.groups = [...g.values()].sort((p, q2) => (p.a - q2.a) || ((q2.c === GREY) - (p.c === GREY)));
    for (const e of st.groups) e.idx = Int32Array.from(e.idx);
  }
  const ptR = () => Math.max(1.4, Math.min(4, 2.2 * Math.pow(st.zoom, 0.35) * Math.min(1, Math.sqrt(4000 / Math.max(1,
      n)) * 1.3)));
  function draw() {
    g2.setTransform(1, 0, 0, 1, 0, 0);
    if (st.groupsDirty) makeGroups();
    layer(PXt, PYt, -1, VV ? st.groups : null, SCL, TX, TY, DPR, ptR());
    g2.setTransform(DPR, 0, 0, DPR, 0, 0);
    if (!VV) return;
    drawCompass();
    const r = ptR();
    const ts = sel >= 0 ? TI[sel] : -1;
    if (ts >= 0) {
      const x0 = sxT(ts), y0 = syT(ts), Pt = P.filter(p => p.j >= 0 && TI[p.j] >= 0);
      for (const p of Pt) {
        const a = Math.min(1, Math.abs(p.cos) || 0), tj = TI[p.j];
        g2.strokeStyle = cosColour(p.cos); g2.globalAlpha = 0.3 + 0.55 * a; g2.lineWidth = 0.8 + 2 * a;
        g2.beginPath(); g2.moveTo(x0, y0); g2.lineTo(sxT(tj), syT(tj)); g2.stroke();
      }
      g2.globalAlpha = 1;
      for (const p of Pt) {
        const tj = TI[p.j];
        g2.beginPath(); g2.arc(sxT(tj), syT(tj), r + 1.5, 0, 2 * Math.PI);
        g2.fillStyle = st.colour === 1 ? (ARMC[ARM[p.j]] || GREY) : modColour(MOD[p.j]); g2.fill();
        g2.lineWidth = 2; g2.strokeStyle = cosColour(p.cos); g2.stroke();
      }
      g2.beginPath(); g2.arc(x0, y0, r + 4, 0, 2 * Math.PI); g2.lineWidth = 2.5; g2.strokeStyle = INK; g2.stroke();
      g2.textAlign = "left"; g2.textBaseline = "middle";
      const label = Labeler(g2);
      label(SYM[sel], x0 + r + 7, y0, "700 13px " + FF, INK, 15);
      for (const p of Pt) label(SYM[p.j], sxT(TI[p.j]) + r + 4, syT(TI[p.j]) , "11px " + FF, INK2, 12);
    }
    if (st.hover >= 0 && TE[st.hover] !== sel) {
      g2.beginPath(); g2.arc(sxT(st.hover), syT(st.hover), r + 3, 0, 2 * Math.PI); g2.lineWidth = 1.5;
          g2.strokeStyle = INK; g2.stroke();
    }
  }
  function drawCompass() {
    // where the space's axes point in this view: the 6 longest projected axes, from a corner
    const o = [58, H - 58], R0 = 44, ax = [];
    for (let a = 0; a < K; a++) ax.push([Math.hypot(F[a], F[K + a]), a]);
    ax.sort((p, q2) => q2[0] - p[0]);
    g2.strokeStyle = "#a3a29b"; g2.lineWidth = 1; g2.globalAlpha = 1;
    g2.beginPath(); g2.arc(o[0], o[1], R0, 0, 2 * Math.PI); g2.stroke();
    g2.textAlign = "center"; g2.textBaseline = "middle";
    for (const [len, a] of ax.slice(0, 6)) {
      if (len < 0.05) continue;
      const x = o[0] + R0 * F[a], y = o[1] - R0 * F[K + a];
      g2.strokeStyle = INK2; g2.lineWidth = 1.4; g2.beginPath(); g2.moveTo(o[0], o[1]); g2.lineTo(x, y); g2.stroke();
      if (len >= 0.3) halo(g2, String(a + 1), o[0] + (R0 * len + 9) * F[a] / len, o[1] - (R0 * len + 9) * F[K +
          a] / len, "600 10px " + FF, INK2);
    }
  }
  function ends(a) {                                  // the tokens and drug-doses at the two ends of axis a
    const TG = D.tour_genes, TDD = D.tour_dds, part = (tab, keyName, sign, lab) => {
      const r = [];
      for (let k = 0; k < tab.axis.length; k++) if (tab.axis[k] === a &&
          tab.sign[k] === sign) r.push(esc(lab(tab[keyName][k])) + " " + fmt(tab.value[k]));
      return r.join(", ");
    };
    const tc = D.stamp.tour_counts || {};
    const gl = c => SYM[ENT_OF[c]];
    return "<div class='ky'>value descending: " + part(TG, "col", 1, gl) + "; ascending: " + part(TG, "col", -1, gl) +
        " (" +
      kOfN(param("map_tour_ends_genes"), tc.genes_with_vector || 0) +
          " tokens with a vector each way, by coordinate)</div>" +
      "<div class='ky'>drug-doses descending: " + part(TDD, "dd", 1, ddLabel) + "; ascending: " + part(TDD, "dd", -1,
          ddLabel) + " (" +
      kOfN(param("map_tour_ends_dd"), tc.dd_with_vector || 0) +
          " drug-doses each way, embed/drugdose_vectors.npy)</div>";
  }
  function showText() {
    if (!K || !n) { itxt.innerHTML = ""; return; }
    const desc = a => "<b>" + axl(a) + "</b>" + ends(a);
    itxt.innerHTML = "<b>" + fmtN(n) + "</b> tokens (unit vectors of embed/gene_unit.npy, " + K + " dimensions; " +
        fmtN(TM.rows_nan_left_out || 0) + " rows with NaN left out), " +
      (st.mode === 0 ?
          "projected on a 2D plane that moves along geodesics between random planes: every view is a linear " +
              "projection." :
        "projected on two axes:<br>x: " + desc(st.ai) + "<br>y: " + desc(st.aj)) +
      "<div class='ky'>The circle (bottom left) draws the " + Math.min(6, K) +
          " longest projected axes. Var % = S[a]^2 / sum S^2 (embed/singular_values.npy).</div>";
  }
  function fps() { const f = st.frames; return f.length > 2 ? (f.length - 1) * 1000 / (f[f.length - 1] - f[0]) : 0; }
  function status() {
    if (!K || !n) { statusEl.textContent = ""; return; }
    const s = [fmtN(n) + " tokens", K + " dimensions", st.mode === 0 ? (st.playing ? "touring" : "paused") : "axis " +
        (st.ai + 1) + " vs axis " + (st.aj + 1) + (move && !st.playing ? " (turning there, paused)" : "")];
    const f = fps();
    if (f && move) s.push(Math.round(f) + " frames/s (projection " + st.projMs.toFixed(1) + " ms, drawing " +
        st.drawMs.toFixed(1) + " ms)");
    s.push("drag = pan, wheel = zoom, click = select");
    statusEl.textContent = s.join("  ·  ");
  }
  let lastStatus = 0;
  function frame(now) {
    if (!sized) resize();
    if (!K || !n) return false;
    decode();
    let moving = false;
    if (move && st.playing) {                   // Pause holds every move, the turn to chosen axes too
      const dt = st.last ? Math.min(0.1, (now - st.last) / 1000) : 1 / 60;
      move.t = Math.min(1, move.t + dt * st.speed * (st.mode === 1 ? 3 : 1) / Math.max(move.len, 0.15));
      move.at(move.t, F);
      if (move.t >= 1) next();
      moving = true;
      st.frames.push(now);
      while (st.frames.length > 2 && st.frames[0] < now - 1000) st.frames.shift();
    } else { st.frames.length = 0; if (!move && st.mode === 0 && st.playing) { next(); moving = true; } }
    st.last = moving ? now : 0;
    const t0 = performance.now();
    project();
    const t1 = performance.now();
    view();
    draw();
    const t2 = performance.now();
    st.projMs = st.projMs ? 0.9 * st.projMs + 0.1 * (t1 - t0) : t1 - t0;
    st.drawMs = st.drawMs ? 0.9 * st.drawMs + 0.1 * (t2 - t1) : t2 - t1;
    if (now - lastStatus > 400 || !moving) { lastStatus = now; status(); }
    return moving || Math.abs(rms - st.rmsS) > 1e-4 * Math.max(rms, 1e-6);
  }
  function resize() {
    const r = wrapEl.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    DPR = window.devicePixelRatio || 1; W = r.width; H = r.height;
    cvs.width = Math.round(W * DPR); cvs.height = Math.round(H * DPR); sized = true;
    if (active === "tour") req();
  }
  new ResizeObserver(resize).observe(wrapEl);

  // ---------------------------------------------------------------- pointer
  function hitT(mx, my) {
    const r = Math.max(6, ptR() + 3);
    let best = -1, bd = r * r;
    for (let t = 0; t < n; t++) { const dx = sxT(t) - mx, dy = syT(t) - my, d = dx * dx + dy * dy;
        if (d < bd) { bd = d; best = t; } }
    return best;
  }
  const tptr = new Map();
  let tdown = null, tdragged = false;
  cvs.addEventListener("pointerdown", e => { cvs.setPointerCapture(e.pointerId); const p = local(e, cvs);
      tptr.set(e.pointerId, p); tdown = p; tdragged = false; cvs.classList.add("drag"); });
  cvs.addEventListener("pointermove", e => {
    const p = local(e, cvs);
    if (tptr.has(e.pointerId)) {
      const q0 = tptr.get(e.pointerId); tptr.set(e.pointerId, p);
      if (Math.abs(p[0] - tdown[0]) + Math.abs(p[1] - tdown[1]) > 3) tdragged = true;
      st.panX += p[0] - q0[0]; st.panY += p[1] - q0[1];
      tipEl.style.display = "none"; req();
      return;
    }
    if (!VV) return;
    const u = hitT(p[0], p[1]);
    if (u !== st.hover) { st.hover = u; cvs.classList.toggle("onnode", u >= 0); req(); }
    if (u >= 0) placeTip(tipEl, tipHtml(TE[u]), p[0], p[1], W, H); else tipEl.style.display = "none";
  });
  const tend = e => { tptr.delete(e.pointerId); if (!tptr.size) cvs.classList.remove("drag"); };
  cvs.addEventListener("pointerup", e => {
    const p = local(e, cvs), was = tdragged; tend(e);
    if (!was && e.button === 0 && VV) { const u = hitT(p[0], p[1]); if (u >= 0) select(TE[u], false, "tour");
        else if (sel >= 0) select(-1, false, "tour"); }
  });
  cvs.addEventListener("pointercancel", tend);
  cvs.addEventListener("pointerleave", () => { if (st.hover >= 0) { st.hover = -1; req();
      } tipEl.style.display = "none"; });
  cvs.addEventListener("wheel", e => {
    e.preventDefault();
    const [mx, my] = local(e, cvs), dy = e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY, f = Math.exp(-dy * 0.0016);
    const z = Math.min(60, Math.max(0.2, st.zoom * f)), g = z / st.zoom;
    st.panX = (mx - W / 2) - ((mx - W / 2) - st.panX) * g; st.panY = (my - H / 2) - ((my - H / 2) - st.panY) * g;
        st.zoom = z;
    tipEl.style.display = "none"; req();
  }, {passive: false});

  // ---------------------------------------------------------------- controls
  pane.addEventListener("click", e => {
    const b = e.target.closest("button[data-k]");
    if (!b) return;
    const k = b.dataset.k;
    if (k === "play") setPlaying(!st.playing);
    else if (k === "new") { if (st.mode !== 0) setMode(0); queue.length = 0; start(geo(orth(F), randomFrame()));
        setPlaying(true); }
    else if (k === "m0" || k === "m1") setMode(k === "m1" ? 1 : 0);
    else if (k === "c0" || k === "c1") { st.colour = k === "c1" ? 1 : 0; for (let t = 0; t < 2; t++) q("c" +
        t).setAttribute("aria-pressed", t === st.colour); st.groupsDirty = true; req(); }
    else if (k === "fit") { st.zoom = 1; st.panX = 0; st.panY = 0; req(); }
  });
  q("ai").addEventListener("change", () => { st.ai = +q("ai").value; if (st.mode === 1) setAxes(st.ai, st.aj);
      else setMode(1); });
  q("aj").addEventListener("change", () => { st.aj = +q("aj").value; if (st.mode === 1) setAxes(st.ai, st.aj);
      else setMode(1); });
  const spd = () => { st.speed = +q("spd").value / 100; q("spdo").textContent = st.speed.toFixed(2); };
  q("spd").addEventListener("input", spd); spd();
  showText();
  return {
    frame: frame,
    show: () => { resize(); decode(); showText(); status(); req(); },
    onSelect: () => { st.groupsDirty = true; if (active === "tour") req(); },
    onHighlight: () => { st.groupsDirty = true; if (active === "tour") req(); },
    togglePause: () => setPlaying(!st.playing),
    state: () => ({k: K, n: n, mode: st.mode === 0 ? "tour" : "axes", playing: st.playing, moving: !!move, ai: st.ai,
        aj: st.aj,
      frame: Array.from(F), moves: st.moves, rms: rms, fps: fps(), projMs: st.projMs, drawMs: st.drawMs}),
    positions: () => ({x: Array.from(PXt), y: Array.from(PYt), entries: Array.from(TE)}),
    vector: i => { decode(); const t = i >= 0 && i < NA ? TI[i] : -1; return VV && t >= 0 ?
        Array.from(VV.subarray(t * K, (t + 1) * K)) : null; },
    axes: (i, j) => { if (st.mode !== 1) { st.ai = i; st.aj = j; setMode(1); } else setAxes(i, j); },
    mode: m => setMode(m === "axes" || m === 1 ? 1 : 0),
    play: p => setPlaying(!!p),
    bench: k => { decode(); if (!sized) resize(); const t0 = performance.now(); for (let r = 0; r < k;
        r++) { if (move) { move.t = Math.min(1, move.t + 0.01); move.at(move.t, F); } project(); view(); draw();
        } return (performance.now() - t0) / Math.max(1, k); },
    screen: i => { const t = i >= 0 && i < NA ? TI[i] : -1; return (t >= 0 && VV) ? {x: sxT(t), y: syT(t), w: W, h:
        H} : null; },
  };
}

// ================================================================ selection (shared by every tab) and the side panel
function select(i, centre, origin) {
  sel = i; focus = "gene"; selGen++; extraSel = null; hlSet = null;
  P = i >= 0 ? partnersOf(i) : []; pset = new Set(P.filter(p => p.j >= 0).map(p => p.j));
  qi.value = i >= 0 ? SYM[i] : "";
  if (i >= 0 && i < N) {
    if (isMap(active)) { if (centre) centreOn(i, layout); mapSelPending = false; }
    else mapSelPending = true;                     // centre the map on it when the map tab is shown again
  }
  try { history.replaceState(null, "", i >= 0 ? "#col=" + ENT_COL[i] : location.pathname + location.search);
      } catch (err) { /* file:// in some browsers */ }
  regroup(); renderPanel(); status();
  for (const k in PHYS) PHYS[k].onSelect(origin || "");
  if (TOUR) TOUR.onSelect();
}
// ---------------------------------------------------------------- links into the explorer (keys, not labels: MAP-53)
const XB0 = D.stamp.explorer_base || "";
const XB = XB0 ? (/\.html$/.test(XB0) ? XB0 : XB0 + "index.html") : "../explorer/web/index.html";
const xq = v => encodeURIComponent(String(v)).replace(/[!'()*]/g, c => "%" +
    c.charCodeAt(0).toString(16).toUpperCase());
const xGene = (c, tab) => XB + "#/gene/col:" + c + (tab ? "/" + tab : "");
const xDd = d => XB + "#/dd/" + d, xDrug = r => XB + "#/drug/" + r, xLine = l => XB + "#/line/" + l;
const xModule = m => XB + "#/module/" + m, xSearch = t => XB + "#/search/" + xq(t);
const xLink = (href, text) => "<a href='" + esc(href) + "' target='_blank' rel='noopener'>" + text + "</a>";
const VAULT = D.vault || {};
function vaultLink(kind, key) {
  const p = (VAULT[kind] || {})[String(key)];
  return p ? " &middot; " + xLink("../vault/" + p.split("/").map(xq).join("/"), "vault note") : "";
}
const geneLink = e => e >= 0 ? "<span class='lk' data-g='" + e + "'>" + esc(SYM[e]) + "</span>" : "";
const ddLink = d => "<span class='lk' data-xdd='" + d + "'>" + esc(ddLabel(d)) + "</span>";
const lineLink = l => "<span class='lk' data-xline='" + l + "'>" + esc(lineLabel(l)) + "</span>";
const VEH = D.stamp.vehicle || {};
const vehicleText = () => "<span class='tm-option'>vehicle = " + esc((VEH.rule || "") + " " + (VEH.value || "")) +
    "</span>";
const RU = D.stamp.rules || {}, RE = RU.effects || {}, RT = RU.tables || {}, RM = RU.embed || {}, RG = RU.graph || {};
// ranks as shown: competition ranks, a shared one marked '='
function rankCells(ranks) {
  return ranks.map((r, k) => String(r) + ((k > 0 && ranks[k - 1] === r) || (k + 1 < ranks.length && ranks[k +
      1] === r) ? "=" : ""));
}
const tied = t => t > 0 ? " (+" + fmtN(t) + " tied with row k)" : "";
// MAP-138: how many of the shown rows carry a flag id (they select nothing)
const flaggedOf = lists => "; " + fmtN(lists.filter(f => f && f.length).length) + " of the shown rows with a flag id";
function twin(a, b, d) { return fmt(a, d) + " <span class='note'>(" + fmt(b, d) + ")</span>"; }

function drugRows(c, sign) {
  const rows = [];
  for (let r = DST[c]; r < DST[c + 1]; r++) if (DG.sign[r] === sign) rows.push(r);
  return rows;
}
function drugTable(e, sign, codes) {
  const c = ENT_COL[e], rows = drugRows(c, sign), Nn = sign > 0 ? GN.n_dd_z_pos[c] : GN.n_dd_z_neg[c];
  const tb = sign > 0 ? GN.up_tied_beyond[c] : GN.down_tied_beyond[c];
  const rk = rankCells(rows.map(r => DG.rank[r]));
  let h = "<h3>Drug-doses with z " + (sign > 0 ? "&gt;" : "&lt;") + " 0, by z " + (sign > 0 ? "descending" :
      "ascending") + ", then dd</h3>" +
    "<div class='kofn'>" + kOfN(rows.length, Nn, "tables/gene_dd.parquet") + tied(tb) +
        flaggedOf(rows.map(r => DG.flags[r])) + " &middot; " + xLink(xGene(c,
        "drugs"), "explorer") + "</div>";
  if (!rows.length) return h;
  h += "<table><tr><th>#</th><th>drug-dose</th><th class='r'>lfc (lfc_W0)</th><th class='r'>z (z_unscaled)</th><th " +
      "class='r'>q_" + (sign > 0 ? "up" : "down") +
    " (unscaled)</th><th class='r'>call (unscaled)</th><th class='r'>n_lines_" + (sign > 0 ? "up" : "down") +
        " / with value</th><th class='r'>lfc_vs_dmso (W0)</th><th>Flags</th></tr>";
  rows.forEach((r, k) => {
    const f = DG.flags[r];
    for (const x of f) codes.push(x);
    h += "<tr" + rowCls(f) + "><td>" + rk[k] + "</td><td>" + ddLink(DG.dd[r]) + "</td><td class='r'>" + twin(DG.lfc[r],
        DG.lfc_W0[r]) + "</td><td class='r'>" + twin(DG.z[r], DG.z_unscaled[r]) +
      "</td><td class='r'>" + qText(DG.log10_q[r]) + " <span class='note'>(" + qText(DG.log10_q_unscaled[r]) +
          ")</span></td><td class='r'>" + DG.call[r] + " <span class='note'>(" + DG.call_unscaled[r] +
      ")</span></td><td class='r'>" + DG.n_lines[r] + " <span class='note'>(" + DG.n_lines_unscaled[r] +
          ")</span> / " + DG.n_lines_with_value[r] + "</td><td class='r'>" + twin(DG.lfc_vs_dmso[r],
          DG.lfc_vs_dmso_W0[r]) +
      "</td><td>" + flagChips(f, null) + "</td></tr>";
  });
  return h + "</table>";
}
const DRUG_DEF = () => "<div class='def'>lfc: pooled log2 fold change (effects); lfc_W0: the same without the " +
    "well-position correction; z: after the plate factor, z_unscaled without it; " +
  "q: one-sided Benjamini-Hochberg q of the sign's test, printed from its stored log10; call: q &lt; Q_CUT = " +
      fmt(RE.Q_CUT) + " and abs(lfc) &ge; LFC_MIN = " + fmt(RE.LFC_MIN) +
  " (effects parameters); lfc_vs_dmso: lfc + mean plate offset of the vehicle wells (" + vehicleText() +
      "); twins in brackets.</div>";

function lineTable(e, codes) {
  const c = ENT_COL[e], rows = [];
  for (let r = LST[c]; r < LST[c + 1]; r++) rows.push(r);
  const rk = rankCells(rows.map(r => LN.rank[r]));
  let h = "<h3>Lines, by n_dd_up + n_dd_down descending, then response_sd descending, then line</h3>" +
    "<div class='kofn'>" + kOfN(rows.length, GN.lines_n[c], "tables/line_effects.parquet") +
        nanOf(GN.lines_nan[c]) + tied(GN.lines_tied_beyond[c]) +
    flaggedOf(rows.map(r => LN.flags[r])) + " &middot; " + xLink(xGene(c, "lines"), "explorer") + "</div>";
  if (!rows.length) return h;
  h += "<table><tr><th>#</th><th>line</th><th class='r'>n_dd_up / down (unscaled)</th><th>best up: dd, z " +
      "(unscaled), lfc (W0); [chosen on unscaled: dd, z_unscaled]</th><th>best down: dd, z (unscaled), lfc (W0); " +
      "[chosen on unscaled: dd, z_unscaled]</th>" +
    "<th class='r'>response_sd (W0)</th><th class='r'>baseline_cpm</th><th>Flags</th></tr>";
  rows.forEach((r, k) => {
    const f = LN.flags[r];
    for (const x of f) codes.push(x);
    // a dd of -1 is the stored 'none' code; null (absent) prints 'no value'
    const ddOrNone = (v, t) => v === null ? "no value" : (v >= 0 ? ddLink(v) + (t > 0 ? " <span class='note'>(+" +
        fmtN(t) + " tied)</span>" : "") : "none");
    const best = s => ddOrNone(LN["best_" + s + "_dd"][r], LN["best_" + s + "_n_tied"][r]) +
      (LN["best_" + s + "_dd"][r] >= 0 ? ", " + twin(LN["best_" + s + "_z"][r], LN["best_" + s + "_z_unscaled"][r]) +
          ", " + twin(LN["best_" + s + "_lfc"][r], LN["best_" + s + "_lfc_W0"][r]) : "") +
      " <span class='note'>[" + ddOrNone(LN["best_" + s + "_unscaled_dd"][r], LN["best_" + s + "_unscaled_n_tied"][r]) +
          (LN["best_" + s + "_unscaled_dd"][r] >= 0 ? ", " + fmt(LN["best_" + s + "_unscaled_z"][r]) : "") +
          "]</span>";
    h += "<tr" + rowCls(f) + "><td>" + rk[k] + "</td><td>" + lineLink(LN.line[r]) + "</td><td class='r'>" +
        iv(LN.n_dd_up[r]) + " / " + iv(LN.n_dd_down[r]) + " <span class='note'>(" + iv(LN.n_dd_up_unscaled[r]) +
      " / " + iv(LN.n_dd_down_unscaled[r]) + ")</span></td><td>" + best("up") + "</td><td>" + best("down") +
          "</td><td class='r'>" + twin(LN.response_sd[r], LN.response_sd_W0[r]) + "</td><td class='r'>" +
      fmt(LN.baseline_cpm[r]) +
      "</td><td>" + flagChips(f, null) + (LN.expressed[r] ? "" :
          " <span class='bd tm-flag'>expressed = false</span>") + "</td></tr>";
  });
  h += "</table><div class='def'>Counts per line: drug-doses with per-line z &ge; t and per-line lfc &ge; " +
      "STRONG_LFC = " + fmt(RT.STRONG_LFC) + " (down: &le; &minus;t, &le; &minus;STRONG_LFC), t = " +
    (RT.line_z_threshold != null ? fmt(RT.line_z_threshold) + " (" + esc(RT.line_z_source) + ")" :
        "per-line cut: not recorded") +
    (RT.line_z_expected_chance != null ? "; expected count by chance per token and line at t: " +
        fmt(RT.line_z_expected_chance) : "") +
    "; best: the drug-dose with the largest (up) or smallest (down) per-line z among them, over every drug-dose; " +
    "in brackets the drug-dose chosen the same way on the unscaled per-line z (its twin); response_sd " +
    "(tables/line_effects.parquet) with its twin response_sd_W0 on lfc_W0; NaN: an order value NaN (sorted " +
    "last).</div>";
  return h;
}
function partnerTable(e, codes) {
  const c = ENT_COL[e], rows = P;
  let h = "<h3>Partners, by relations rank (abs cos)</h3><div class='kofn'>" + kOfN(rows.length, GN.partners_n[c],
      "relations/gene_relations.parquet") +
    flaggedOf(rows.map(p => p.flags)) +
    " &middot; " + xLink(xGene(c, "partners"), "explorer") + "</div>";
  if (!rows.length) return h;
  const rk = rankCells(rows.map(p => p.rank));
  h += "<table><tr><th>rank</th><th>partner</th><th class='r'>cos</th><th class='r'>z_gene</th><th class='r'>cos " +
      "half 1, 2</th><th class='r'>fdr</th><th class='r'>half_rule_code</th><th>map</th><th>Flags</th></tr>";
  rows.forEach((p, k) => {
    for (const x of p.flags) codes.push(x);
    h += "<tr" + rowCls(p.flags) + "><td>" + rk[k] + "</td><td><span class='k' style='background:" + cosColour(p.cos) +
        "'></span>" + geneLink(p.j) + "</td><td class='r'>" + fmt(p.cos) +
      "</td><td class='r'>" + fmt(p.zg) + "</td><td class='r'>" + fmt(p.h1) + ", " + fmt(p.h2) +
          "</td><td class='r'>" + fmt(p.fdr, 2) + "</td><td class='r'>" + p.hr +
      "</td><td>" + (p.j >= 0 && p.j < N ? "drawn" : "x, y: no value") + "</td><td>" + flagChips(p.flags, "pair", c,
          PT.col_b[p.r]) + "</td></tr>";
  });
  // the share of the shown partners in the token's module (MAP-141)
  const m = MOD[e], inMod = rows.filter(p => p.j >= 0 && m > 0 && MOD[p.j] === m).length;
  h += "</table><div class='def'>cos = gene_unit[a] . gene_unit[b]; half_rule_code: 2 same sign in both half spaces " +
      "with min abs half cos &ge; REPRO_MIN and fdr &lt; REPRO_FDR, 1 one half, 0 neither (relations); " +
    (m > 0 ? fmt(100 * inMod / Math.max(1, rows.length)) + " % of the first " + rows.length + " partners are in M" +
        m + "." : "") + "</div>";
  return h;
}
function whyText(c) {                            // the fit-set rule with the token's numbers (MAP-61, -139)
  return "x, y: no value (no map position; in_fit = " + (GN.in_fit[c] ? 1 : 0) + "; n_responsive_contexts = " +
      fmt(GN.n_responsive_contexts[c]) +
    (GN.why[c] === -3 ? " (no row in embed/genes.parquet)" : "") +
        "; fit-set rule: reads_total &gt; 0 and n_responsive_contexts &ge; min_responsive = " +
    fmt(RM.min_responsive) + " (hits: abs per-line z &ge; HIT_Z = " + fmt(RM.HIT_Z) +
        ") and a called drug-dose or line evidence)";
}
function geneCard(e) {
  const c = ENT_COL[e], codes = [], gf = GN.flags[c];
  for (const x of gf) codes.push(x);
  let h = "<h2>" + esc(SYM[e]) + "</h2><div class='nm'>col " + c + " &middot; token_id " + GN.token_id[c] +
      " &middot; symbol " + esc(GN.symbol[c]) + "</div>" +
    "<div class='tm-flag'>" + flagChips(gf, "gene", c, -1) + "</div>" +
    "<p class='note'>" + xLink(xGene(c), "explorer page") + vaultLink("gene", c) + "</p>";
  h += "<h3>Token</h3><table>" +
    "<tr><td>reads_total</td><td class='r'>" + fmtN(GN.reads_total[c]) + "</td></tr>" +
    "<tr><td>pooled_cpm</td><td class='r'>" + fmt(GN.pooled_cpm[c]) + "</td></tr>" +
    "<tr><td>n_lines_expressing (flag tally)</td><td class='r'>" + iv(GN.n_lines_expressing[c]) + "</td></tr>" +
    "<tr><td>map position</td><td class='r'>" + (e < N ? "x " + fmt(GN.x[c]) + ", y " + fmt(GN.y[c]) + "; xs " +
        fmt(GN.xs[c]) + ", ys " + fmt(GN.ys[c]) : whyText(c)) + "</td></tr>" +
    "<tr><td>module</td><td class='r'>" + (MOD[e] > 0 ? "<span class='lk' data-hl='" + MOD[e] + "'>M" + MOD[e] +
        "</span>, arm_code " + GN.arm_code[c] + ", side_code " + GN.side_code[c] +
      ", axis_proj " + fmt(GN.axis_proj[c]) + ", member_order " + GN.member_order[c] : "0") + "; degree " +
          GN.degree[c] + "</td></tr></table>";
  h += "<h3>Pooled counts over every drug-dose</h3><table>" +
    "<tr><td>n_dd_with_value</td><td class='r'>" + iv(GN.n_dd_with_value[c]) + "</td></tr>" +
    "<tr><td>z &gt; 0 / z &lt; 0 / z == 0 / z NaN</td><td class='r'>" + GN.n_dd_z_pos[c] + " / " + GN.n_dd_z_neg[c] +
        " / " + GN.n_dd_z_zero[c] + " / " + GN.n_dd_z_nan[c] + "</td></tr>" +
    "<tr><td>call +1 / call &minus;1 (call_unscaled)</td><td class='r'>" + iv(GN.n_dd_up[c]) + " / " +
        iv(GN.n_dd_down[c]) + " <span class='note'>(" + iv(GN.n_dd_up_unscaled[c]) + " / " +
        iv(GN.n_dd_down_unscaled[c]) +
        ")</span></td></tr></table>";
  h += drugTable(e, 1, codes) + drugTable(e, -1, codes) + DRUG_DEF() + lineTable(e, codes) + partnerTable(e, codes);
  h += "<h3>Comparisons</h3><div class='kofn'>" + (D.stamp.comparisons === "run" ?
      "rows of this token in the comparisons tables: " + xLink(xGene(c, "comparisons"), "explorer comparisons tab") :
    "0 of 0 rows: comparisons " + esc(D.stamp.comparisons)) + "</div>";
  h += flagLegend(codes);
  h += xGeneBlocks(e);
  return h;
}
function xGeneBlocks(e) {
  const c = ENT_COL[e];
  if (!XR) return xMissing();
  let h = "";
  const r = XG_OF.get(c);
  if (r !== undefined) {
    const n = XG.function_chars[r], t = XG.function[r] || "";
    h += xBlock("identity (reference/genes.parquet)", [["hgnc_symbol", esc(XG.hgnc_symbol ? XG.hgnc_symbol[r] : "")],
        ["hgnc_name", esc(XG.hgnc_name ? XG.hgnc_name[r] : "")],
      ["location", esc(XG.location ? XG.location[r] : "")], ["aliases", esc(XG.aliases ? XG.aliases[r] : "")],
          ["prev_symbols", esc(XG.prev_symbols ? XG.prev_symbols[r] : "")],
      ["hgnc_matched_by", XG.hgnc_matched_by ? esc(XG.hgnc_matched_by[r]) : ""], ["protein_name", esc(XG.protein_name ?
          XG.protein_name[r] : "")],
      ["function", t ? esc(t) + " (" + fmtN(t.length) + " of " + fmtN(n) + " characters; references left out: " +
          XG.references_left_out[r] + ") " + xLink(xGene(c, "xref"), "explorer") : ""]]);
  } else h += xBlock("identity (reference/genes.parquet)", []);
  if (XR.pairs && P.length) {
    let rows = "";
    for (const p of P) {
      const b = PT.col_b[p.r], key = Math.min(c, b) * G + Math.max(c, b), q = XP_OF.get(key);
      if (q === undefined) continue;
      const X = XR.pairs;
      rows += "<tr><td>" + geneLink(p.j) + "</td><td class='r'>" + esc(X.string_score[q]) + "</td><td class='r'>" +
          esc(X.distance_bp[q]) + "</td><td>" + esc(X.same_chrom[q]) + ", " + esc(X.same_strand[q]) +
        "</td><td class='r'>" + esc(X.n_shared_sets[q]) + "</td><td>" + esc(X.shared_hgnc_group[q]) +
            "</td><td class='r'>" + esc(X.paralogue_identity_max[q]) + "</td><td class='r'>" +
            esc(X.pseudogene_name_rule[q]) + "</td></tr>";
    }
    h += "<div class='tm-xref'><div class='xh'>Cross-reference: the partners above " +
        "(xref/crossref/gene_pairs.parquet)</div><table><tr><th>Xref " +
            "partner</th><th>string_score</th><th>distance_bp</th>" +
      "<th>same_chrom, " +
          "same_strand</th><th>n_shared_sets</th><th>shared_hgnc_group</th><th>paralogue_identity_max</th>" +
          "<th>pseudogene_name_rule</th></tr>" +
          (rows || "<tr><td colspan='8' class='note'>no row</td></tr>") + "</table></div>";
  }
  // the published-list cell-cycle share at the drug-dose rows shown (xref/effects/cc_share.npy; MAP-26)
  if (XR.cc_share) {
    const CC = XR.cc_share, rr = [];
    for (let q = 0; q < CC.col.length; q++) if (CC.col[q] === c) rr.push(q);
    h += "<div class='tm-xref'><div class='xh'>Cross-reference: cc_share at the drug-dose rows above " +
      "(xref/effects/cc_share.npy; cc_share_W0 in brackets)</div>" + (rr.length ? rr.map(q => "<div>" +
          ddLink(CC.dd[q]) +
      ": cc_share = " + fmt(CC.cc_share[q]) + " (" + fmt(CC.cc_share_W0[q]) + ")</div>").join("") :
          "<div class='note'>no row</div>") + "</div>";
  }
  // flags computed from cross-references at the rows shown
  let xf = xFlagsHtml("gene", c, -1);
  for (const p of P) xf += xFlagsHtml("pair", c, PT.col_b[p.r]);
  for (const sign of [1, -1]) for (const r of drugRows(c, sign)) xf += xFlagsHtml("dd_gene", DG.dd[r], c);
  for (let r = LST[c]; r < LST[c + 1]; r++) xf += xFlagsHtml("line_gene", LN.line[r], c);
  if (xf) h += "<div class='tm-xref'><div class='xh'>Cross-reference: flags from cross-references at these " +
      "rows</div>" + xf + "</div>";
  return h;
}
function moduleCard(m) {
  const md = MODS.get(m);
  if (!md) return "<p class='note'>module " + m + ": no row in graph/modules.parquet</p>";
  const codes = md.flags.slice();
  let h = "<div class='mcard'><h2>M" + m + "</h2><div class='tm-flag'>" + flagChips(md.flags, "module", m, -1) +
      "</div>" +
    "<div class='row'>n_genes = " + fmtN(md.n) + ", n_plus = " + fmtN(md.np) + ", n_minus = " + fmtN(md.nm) +
        ", mean cos between arms = " + fmt(md.cb) + ", arms_opposite = " + (md.opp ? 1 : 0) + "</div>" +
    "<div class='row note'>colour = module number mod " + PAL.length + " &middot; " + xLink(xModule(m),
        "explorer page") + vaultLink("module", m) + "</div>";
  const MM = D.module_members;
  for (const arm of [1, -1]) {
    const rows = [];
    for (let r = 0; r < MM.module.length; r++) if (MM.module[r] === m && MM.arm_code[r] === arm) rows.push(r);
    const Nn = arm > 0 ? (md.opp ? md.np : md.n) : (md.opp ? md.nm : 0);
    if (!rows.length && !Nn) continue;
    h += "<div class='row'><span class='lbl'>members with arm_code " + arm + ", by member_order (" + kOfN(rows.length,
        Nn, "graph/nodes.parquet") + "):</span> " +
      rows.map(r => geneLink(ENT_OF[MM.col[r]]) + " <span class='note'>" + fmt(MM.axis_proj[r]) +
          "</span>").join(", ") + "</div>";
  }
  const MD = D.module_drugs;
  for (const sign of [1, -1]) {
    const rows = [];
    for (let r = 0; r < MD.module.length; r++) if (MD.module[r] === m && MD.sign[r] === sign) rows.push(r);
    const rk = rankCells(rows.map(r => MD.rank[r]));
    h += "<div class='row'><span class='lbl'>module pooled z (graph/module_pooled_z.npy), " + (sign > 0 ?
        "descending" : "ascending") + ", then dd (" + kOfN(rows.length, md.nval, "graph/module_pooled_z.npy") +
      (md.nnan ? ", " + fmtN(md.nnan) + " NaN" : "") +
          "):</span><table><tr><th>#</th><th>drug-dose</th><th class='r'>z (z_unscaled)</th><th>Flags</th></tr>" +
      rows.map((r, k) => { const d = MD.dd[r], dr = DD_OF.get(d), f = dr === undefined ? [] : DDT.flags[dr];
          for (const x of f) codes.push(x);
        return "<tr" + rowCls(f) + "><td>" + rk[k] + "</td><td>" + ddLink(d) + "</td><td class='r'>" + twin(MD.z[r],
            MD.z_unscaled[r]) + "</td><td>" + flagChips(f, "dd", d, -1) + "</td></tr>"; }).join("") + "</table></div>";
  }
  h += flagLegend(codes);
  if (XR && XR.modules) {
    const r = XM_OF.get(m), X = XR.modules;
    const src = Object.keys(X).filter(k => /^best_.*_vlist$/.test(k)).map(k => k.slice(5, -6));
    const rows = r === undefined ? [] : src.map(s => [s, esc(X["best_" + s + "_vlist"][r]) + " (arm_code " +
        esc(X["best_" + s + "_arm_code"] ? X["best_" + s + "_arm_code"][r] : "") +
      ", overlap " + esc(X["best_" + s + "_overlap"] ? X["best_" + s + "_overlap"][r] : "") + ", fold " +
          esc(fmt(X["best_" + s + "_fold"] ? X["best_" + s + "_fold"][r] : null)) +
      ", p " + qText(X["best_" + s + "_log10_p"] ? X["best_" + s + "_log10_p"][r] : null) + ", q " + qText(X["best_" +
          s + "_log10_q"] ? X["best_" + s + "_log10_q"][r] : null) + ")"]);
    h += xBlock("lists with the smallest p per source (validation/modules.csv)", rows.filter(x => x[0] !== "suite"));
    if (D.stamp.suite_lists) h += "<div class='tm-xref tm-suite'><div class='xh'>suite_list:control_sets</div>" +
        rows.filter(x => x[0] === "suite").map(x => "<div>" + x[1] + "</div>").join("") + "</div>";
  } else h += xMissing() || xBlock("lists with the smallest p per source (validation/modules.csv)", []);
  h += xFlagsHtml("module", m, -1);
  return h + "</div>";
}
// ---------------------------------------------------------------- drug, drug-dose and line cards (search, links)
function ddCard(d) {
  const r = DD_OF.get(d);
  if (r === undefined) return "<p class='note'>dd " + d + ": no row</p>";
  const f = DDT.flags[r], tok = [];
  for (let k = 0; k < DG.dd.length; k++) if (DG.dd[k] === d) tok.push(ENT_OF[DG.col[k]]);
  const uniq = [...new Set(tok)];
  hlSet = new Set(uniq.filter(e => e < N)); regroup();
  let h = "<h2>" + esc(ddLabel(d)) + "</h2><div class='nm'>dd " + d + " &middot; drug " +
      esc(drugLabel(DDT.drug_rank[r])) + " (drug_rank " + DDT.drug_rank[r] + ")</div>" +
    "<div class='tm-flag'>" + flagChips(f, "dd", d, -1) + "</div><p class='note'>" + xLink(xDd(d), "explorer page") +
        vaultLink("dd", d) + "</p><table>" +
    "<tr><td>conc, unit</td><td class='r'>" + fmt(DDT.conc[r], 6) + " " + esc(DDT.unit[r]) + "</td></tr>" +
    "<tr><td>is_vehicle</td><td class='r'>" + (DDT.is_vehicle[r] ? 1 : 0) + " (" + vehicleText() + ")</td></tr>" +
    "<tr><td>n_wells</td><td class='r'>" + iv(DDT.n_wells[r]) + "</td></tr>" +
    "<tr><td>tokens with call +1 / call &minus;1 (call_unscaled): q &lt; Q_CUT = " + fmt(RE.Q_CUT) +
        " and abs(lfc) &ge; LFC_MIN = " + fmt(RE.LFC_MIN) + "</td><td class='r'>" + iv(DDT.n_genes_up[r]) + " / " +
        iv(DDT.n_genes_down[r]) +
      " <span class='note'>(" + iv(DDT.n_genes_up_unscaled[r]) + " / " + iv(DDT.n_genes_down_unscaled[r]) +
          ")</span></td></tr>" +
    "<tr><td>tokens listing this drug-dose among their first rows by z (highlighted on the map)</td><td class='r'>" +
        fmtN(uniq.length) + "</td></tr></table>";
  h += flagLegend(f);
  const q = XD_OF.get(d);
  if (XR && XR.dds && q !== undefined) {
    const X = XR.dds;
    h += xBlock("drug annotations as stored (xref/crossref/dds.parquet; Tahoe and ChEMBL side by side)",
        Object.keys(X).filter(k => k !== "dd" && k !== "drug_rank").map(k => [k, esc(X[k][q])]));
  } else h += xMissing() || xBlock("drug annotations (xref/crossref/dds.parquet)", []);
  h += xFlagsHtml("dd", d, -1);
  return h;
}
function drugCard(k) {
  const r = DRUG_OF.get(k);
  if (r === undefined) return "<p class='note'>drug_rank " + k + ": no row</p>";
  const f = D.drug_meta.flags[r], doses = [];
  for (let q = 0; q < DDT.dd.length; q++) if (DDT.drug_rank[q] === k) doses.push(DDT.dd[q]);
  let h = "<h2>" + esc(drugLabel(k)) + "</h2><div class='nm'>drug_rank " + k + " &middot; is_vehicle " +
      (D.drug_meta.is_vehicle[r] ? 1 : 0) + "</div>" +
    "<div class='tm-flag'>" + flagChips(f, "drug", k, -1) + "</div><p class='note'>" + xLink(xDrug(k),
        "explorer page") + vaultLink("drug", k) + "</p>" +
    "<h3>Doses, by dd</h3><div class='kofn'>" + kOfN(doses.length, doses.length) + "</div>" + doses.map(d => "<div>" +
        ddLink(d) + "</div>").join("");
  h += flagLegend(f);
  if (XR && XR.suite_drug_classes && D.stamp.suite_lists) {
    const S_ = XR.suite_drug_classes, rows = [];
    for (let q = 0; q < S_.drug_rank.length; q++) if (S_.drug_rank[q] === k) rows.push(esc(S_.class_key[q]) +
        " (route " + esc(S_.route[q]) + ": " + esc(S_.matched_text[q]) + ")");
    h += "<div class='tm-xref tm-suite'><div class='xh'>suite_list:drug_classes</div>" + (rows.map(x => "<div>" + x +
        "</div>").join("") || "<div class='note'>no row</div>") + "</div>";
  }
  h += xFlagsHtml("drug", k, -1);
  return h;
}
function lineCard(l) {
  const r = LINE_OF.get(l);
  if (r === undefined) return "<p class='note'>line " + l + ": no row</p>";
  const f = D.lines_meta.flags[r], LD = D.line_dd, rows = [], codes = f.slice();
  for (let q = 0; q < LD.line.length; q++) if (LD.line[q] === l) rows.push(q);
  const nrow = D.lines_meta.line_dd_n[r], nnan = D.lines_meta.line_dd_nan[r];
  const rk = rankCells(rows.map(q => LD.rank[q]));
  let h = "<h2>" + esc(lineLabel(l)) + "</h2><div class='nm'>line " + l + " &middot; cell_line_id " +
      esc(D.lines_meta.cell_line_id[r]) + "</div>" +
    "<div class='tm-flag'>" + flagChips(f, "line", l, -1) + "</div><p class='note'>" + xLink(xLine(l),
        "explorer page") + vaultLink("line", l) + "</p>" +
    "<h3>Drug-doses by sel_z descending, then dd (tables/drug_line_response.parquet)</h3><div class='kofn'>" +
        kOfN(rows.length, nrow, "tables/drug_line_response.parquet") + nanOf(nnan) + "</div>" +
    "<table><tr><th>#</th><th>drug-dose</th><th class='r'>sel_z (unscaled)</th><th class='r'>n_genes (unscaled)</th>" +
        "<th class='r'>abundance_z (uncorrected)</th><th class='r'>log2_rel_abundance (uncorrected)</th><th>Flags" +
        "</th></tr>" +
    rows.map((q, k) => { for (const x of LD.flags[q]) codes.push(x); return "<tr" + rowCls(LD.flags[q]) + "><td>" +
        rk[k] + "</td><td>" + ddLink(LD.dd[q]) + "</td><td class='r'>" + twin(LD.sel_z[q], LD.sel_z_unscaled[q]) +
        "</td><td class='r'>" + iv(LD.n_genes[q]) + " <span class='note'>(" + iv(LD.n_genes_unscaled[q]) +
        ")</span></td><td class='r'>" + twin(LD.abundance_z[q], LD.abundance_z_uncorrected[q]) +
        "</td><td class='r'>" + twin(LD.log2_rel_abundance[q], LD.log2_rel_abundance_uncorrected[q]) +
          "</td><td>" + flagChips(LD.flags[q], null) + "</td></tr>"; }).join("") + "</table>" +
    "<div class='def'>sel_z NaN when the line is not measured (sorted last); twins in brackets.</div>";
  h += flagLegend(codes);
  if (XR && XR.lines) {
    const q = XL_OF.get(l), X = XR.lines;
    let rec = "";
    if (XR.records) {
      const R = XR.records, rr = [];
      for (let t = 0; t < R.line.length; t++) if (R.line[t] === l) rr.push(t);
      rec = rr.length ? "<table><tr><th>Xref gene</th><th>zygosity</th><th>variant type</th><th>change</th></tr>" +
          rr.map(t => "<tr><td>" + esc(R.rec_gene[t]) + "</td><td>" + esc(R.rec_zygosity[t]) +
        "</td><td>" + esc(R.rec_variant_type[t]) + "</td><td>" + esc(R.rec_change[t]) + "</td></tr>").join("") +
            "</table>" : "<div>no record</div>";
    }
    h += "<div class='tm-xref'><div class='xh'>Cross-reference: genotype records as stored " +
        "(xref/genotype/lines.parquet, records.parquet)</div>" +
      (q === undefined ? "<div>no record</div>" : "<div>recorded " + esc(X.recorded[q]) + ", n_records " +
          esc(X.n_records[q]) + ", n_genes_recorded " + esc(X.n_genes_recorded[q]) + ", organ " + esc(X.organ[q]) +
          "</div>") + rec + "</div>";
  } else h += xMissing() ||
      "<div class='tm-xref'><div class='xh'>Cross-reference: genotype records</div><div>no record</div></div>";
  h += xFlagsHtml("line", l, -1);
  return h;
}
function extraCard(x) { return x.kind === "dd" ? ddCard(x.k) : x.kind === "drug" ? drugCard(x.k) : x.kind === "line" ?
    lineCard(x.k) : x.kind === "matches" ? x.html : ""; }
function showExtra(kind, k) { sel = -1; P = []; pset = new Set(); extraSel = {kind: kind, k: k}; hlSet = null;
    regroup(); renderPanel(); status(); }
function renderPanel() {
  if (extraSel && sel < 0) { $("panel").innerHTML = extraCard(extraSel); $("panel").scrollTop = 0; return; }
  const g = sel >= 0 ? geneCard(sel) : "", m = hlMod >= 0 ? moduleCard(hlMod) : "";
  let h = (focus === "module" || !g) ? m + g : g + (m ? "<h3>Highlighted module</h3>" + m : "");
  if (!h) h = "<p class='note'>Click a token on the map or search for one. <span class='lk' data-help='1'>How to " +
      "read this</span></p>";
  $("panel").innerHTML = h;
  $("panel").scrollTop = 0;
}
$("panel").addEventListener("click", e => {
  const g = e.target.closest("[data-g]"), m = e.target.closest("[data-hl]"), hp = e.target.closest("[data-help]");
  const xd = e.target.closest("[data-xdd]"), xl = e.target.closest("[data-xline]"),
      xg = e.target.closest("[data-xdrug]");
  if (xd) { showExtra("dd", +xd.dataset.xdd); return; }
  if (xl) { showExtra("line", +xl.dataset.xline); return; }
  if (xg) { showExtra("drug", +xg.dataset.xdrug); return; }
  if (g) select(+g.dataset.g, true, "panel");
  else if (m) highlight(+m.dataset.hl === hlMod ? -1 : +m.dataset.hl);
  else if (hp) showTab("help");
});
// ---------------------------------------------------------------- search: label prefix, then symbol, then token id,
// ties by col; drugs, drug-doses and lines by label prefix (a look-up by label: navigation, R7)
const LAB_L = new Array(G), SYMB_L = new Array(G), TOK_S = new Array(G);
for (let c = 0; c < G; c++) { LAB_L[c] = String(GN.label[c] || "").toLowerCase(); SYMB_L[c] = String(GN.symbol[c] ||
    "").toLowerCase(); TOK_S[c] = String(GN.token_id[c]); }
function search(q) {
  q = String(q || "").trim().toLowerCase();
  if (!q) return {items: [], n: 0};
  const out = [], seen = new Set();
  const add = (r, key) => { if (!seen.has(key)) { seen.add(key); out.push(r); } };
  const m = /^col[:=]\s*(\d+)$/.exec(q);
  if (m && +m[1] < G) add({i: ENT_OF[+m[1]], via: "col"}, "g" + m[1]);
  for (const [arr, via] of [[LAB_L, "label"], [SYMB_L, "symbol"], [TOK_S, "token_id"]]) for (let c = 0; c < G;
      c++) if (arr[c].startsWith(q)) add({i: ENT_OF[c], via: via}, "g" + c);
  for (let r = 0; r < D.drug_meta.drug_rank.length;
      r++) if (String(D.drug_meta.drug[r]).toLowerCase().startsWith(q)) add({kind: "drug", k: D.drug_meta.drug_rank[r],
      name: D.drug_meta.drug[r]}, "r" + r);
  for (let r = 0; r < DDT.dd.length; r++) if (ddLabel(DDT.dd[r]).toLowerCase().startsWith(q)) add({kind: "dd", k:
      DDT.dd[r], name: ddLabel(DDT.dd[r])}, "d" + r);
  const LM = D.lines_meta;
  for (let r = 0; r < LM.line.length; r++) if (String(LM.cell_name[r]).toLowerCase().startsWith(q) ||
      String(LM.cell_line_id[r]).toLowerCase().startsWith(q))
    add({kind: "line", k: LM.line[r], name: lineLabel(LM.line[r])}, "l" + r);
  return {items: out.slice(0, param("map_n_search")), n: out.length, all: out};
}
let acItems = [], acN = 0, acOn = 0;
const qi = $("q"), ac = $("ac");
function acRender() {
  if (!acItems.length) { ac.style.display = acN ? "block" : "none"; ac.innerHTML = acN ? "" : ""; if (!acN) return; }
  ac.innerHTML = acItems.map((r, k) => "<div data-k='" + k + "' class='" + (k === acOn ? "on" : "") + "'>" +
    (r.kind ? "<b>" + esc(r.name) + "</b> <span class='m'>" + r.kind + " " + r.k + "</span></div>" :
      "<b>" + esc(SYM[r.i]) + "</b> <span class='m'>col " + ENT_COL[r.i] + " (" + r.via + ")" + (r.i >= N ?
          "; x, y: no value" : "") + "</span></div>")).join("") +
    "<div class='kn'>" + kOfN(acItems.length, acN) + " matches &middot; " + xLink(xSearch(qi.value.trim()),
        "explorer search") + "</div>";
  ac.style.display = "block";
}
qi.addEventListener("input", () => { const r = search(qi.value); acItems = r.items; acN = r.n; acOn = 0; acRender(); });
qi.addEventListener("keydown", e => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    if (acItems.length) { acOn = (acOn + (e.key === "ArrowDown" ? 1 : acItems.length - 1)) % acItems.length;
        acRender(); }
    e.preventDefault();
  } else if (e.key === "Enter") {
    if (!acItems.length) { const r = search(qi.value); acItems = r.items; acN = r.n; }
    if (acItems.length) pick(acItems[acOn] ? acOn : 0);
    e.preventDefault();
  } else if (e.key === "Escape") { acItems = []; acN = 0; acRender(); qi.blur(); }
});
ac.addEventListener("mousedown", e => { const d = e.target.closest("[data-k]"); if (d) { pick(+d.dataset.k);
    e.preventDefault(); } });
qi.addEventListener("blur", () => setTimeout(() => { ac.style.display = "none"; }, 150));
qi.addEventListener("focus", () => qi.select());
function pick(k) {
  const r = acItems[k];
  if (!r) return;
  acItems = []; acN = 0; acRender();
  if (r.kind) { showExtra(r.kind, r.k); return; }
  qi.value = SYM[r.i];
  select(r.i, true, "search");
}

// ---------------------------------------------------------------- help: generated from the stamp (parameters, the
// stages' recorded rules), no number written here (MAP-131, -142, -143)
function helpText() {
  const gp = RG, cnt = gp.counts || {}, pp = gp.partner_preservation || {};
  const li = a => "<li>" + a + "</li>";
  let h = "<h3>The maps</h3><ul>" +
    li("Nodal map: graph x, y, the t-SNE of 1 - abs(cos) between the unit gene vectors; signed vector map: graph " +
        "xs, ys, the t-SNE of 1 - cos. Spread 1 draws the spread layouts xm, ym / xsm, ysm of the graph stage; " +
            "values between mix the two linearly. Coordinates are drawn with three significant digits after a " +
                "scaling to the central quantiles; graph/nodes.parquet holds the values.") +
    li("Drawn: tokens with a finite x and y (" + fmtN(D.stamp.genes_drawn) + " of " + fmtN(D.stamp.genes_total) +
        "); every token is searchable and has a side panel (" + fmtN(D.stamp.genes_searchable) + ").") +
    li("Modules (graph stage): K_EDGES = " + fmt(gp.K_EDGES) + " edges per token with abs(cos) &ge; MIN_EDGE = " +
        fmt(gp.MIN_EDGE) + " (ONE_HALF_EDGE = " + fmt(gp.ONE_HALF_EDGE) + "), communities split at MAX_MODULE = " +
      fmt(gp.MAX_MODULE) + " tokens (SPLIT_DEPTH = " + fmt(gp.SPLIT_DEPTH) + ", LOOSE_COS = " + fmt(gp.LOOSE_COS) +
          "), modules with at least MIN_MODULE = " + fmt(gp.MIN_MODULE) +
      " tokens; arms_opposite when n_minus &ge; MIN_MODULE and mean cos between arms &le; ARMS_OPPOSITE = " +
          fmt(gp.ARMS_OPPOSITE) + ". Counts: " +
      Object.keys(cnt).sort().map(k => esc(k) + " " + fmtN(cnt[k])).join(", ") + ".") +
    li("Colours: module number mod " + PAL.length + " (module 0 grey) or arm_code; lines between tokens: cos &gt; 0 " +
        "<span class='k' style='background:" + POS + "'></span>, cos &lt; 0 <span class='k' style='background:" + NEG +
      "'></span>, cos = 0 at three significant digits <span class='k' style='background:" + ZERO +
          "'></span>; width by abs(cos). Module numbers are drawn for modules 1 to " + fmtN(param("map_mod_labels")) +
          " (every module is in the legend).") +
    li("Partner preservation of each layout (graph/info.json): " + Object.keys(pp).sort().map(k => esc(k) + " " +
        fmt(100 * num(pp[k].share)) + " % (chance " + fmt(100 * num(pp[k].chance)) + " %)").join(", ") + ".") +
    "</ul><h3>The side panel</h3><ul>" +
    li("Each list is the first k rows of its stated order and says k of N and the file that holds all N; rows equal " +
        "on the value share a rank (2=); no flag adds, removes or moves a row. List sizes: partners " +
      param("map_n_partners") + ", drug-doses " + param("map_n_drugs") + " each way, lines " + param("map_n_lines") +
          ", module drug-doses " + param("map_n_mod_drugs") + " each way, module members " +
      param("map_n_members") + " per arm, line card " + param("map_n_line_card") + ", search " +
          param("map_n_search") + ".") +
    li("Twins: every corrected value is followed by its uncorrected twin in brackets (lfc_W0, z_unscaled, q " +
        "unscaled, call_unscaled, the _unscaled counts, module pooled z unscaled).") +
    li("q values are printed from the stored log10_q. NaN is printed as 'no value'.") +
    li("Flags: ids of the flag registry (chips, a grey left border on the row); the text of an id is its registry " +
        "template with the thresholds in effect and the record fields; each panel ends with the legend of the ids " +
            "it shows.") +
    li("Cross-references (dashed boxes) come after the numbers: HGNC and UniProt (reference stage), gene pairs, " +
        "drug annotations, genotype records (xref stage), list overlaps of modules (validation). Lists compiled for " +
            "this suite appear only with --with-suite-lists (" +
      (D.stamp.suite_lists ? "on" : "off") + ").") +
    li("Function texts are cut at " + param("map_fn_chars") +
        " characters with k of N characters; the explorer holds the whole text.") +
    "</ul><h3>Physics</h3><ul>" +
    li("Each tick: alpha = alpha + (alphaTarget - alpha) x alphaDecay (alphaDecay = " +
        fmt(param("map_phys_alpha_decay"), 6) + ", alphaMin = " + fmt(param("map_phys_alpha_min")) + ").") +
    li("Spring of an edge with w = abs(cos): strength w / max(1, min(degree a, degree b)) x spr (spr = " +
        fmt(param("map_phys_spr")) + "), rest length s0 x (1.6 - w) (s0 = " + fmt(param("map_phys_s0")) +
      "); with 'Springs with cos &lt; 0: push', an edge with cos &lt; 0 only pushes, rest length s0 x pushLen " +
          "(pushLen = " + fmt(param("map_phys_push_len")) + ").") +
    li("Repulsion between every pair: rep / d (rep = " + fmt(param("map_phys_rep")) + "), Barnes-Hut with theta2 = " +
        fmt(param("map_phys_theta2")) + " and dmin2 = " + fmt(param("map_phys_dmin2")) +
      " (tree depth at most " + fmt(param("map_phys_maxd")) + "); centre pull centre x position (centre = " +
          fmt(param("map_phys_centre")) + "); velocity decay vDecay = " + fmt(param("map_phys_v_decay")) + ".") +
    li("Springs: neighbourhood tab, the partner rows of the tokens shown; module and all-tokens tabs, " +
        "graph/edges.parquet. Defaults: every row (half_rule_code 0, 1, 2) and min abs(cos) 0; the info box states " +
            "k of N rows used.") +
    li("Neighbourhood: breadth first to the depth chosen (1 to " + PHYS_DEPTHS +
        "), each depth by the product of abs(cos) along the path, at most " +
        fmtN(param("map_nbr_max")) + " tokens by default. Seeds: placement " +
      fmt(param("map_seed_placement")) + " + n, jiggle " + fmt(param("map_seed_jiggle")) + ", tour " +
          fmt(param("map_seed_tour")) + ". Positions are a live display and never written to a file.") +
    li("Labels: at most " + fmtN(param("map_label_cap")) +
        " per physics view; labels that would overlap one already drawn are skipped; every token is reachable by " +
            "hover, search and the side panel.") +
    "</ul><h3>Tour</h3><ul>" +
    li("The unit gene vectors of the drawn tokens (embed/gene_unit.npy), quantised: " + esc((D.stamp.tour ||
        {}).rule || "") + "; rows with NaN left out: " + fmtN((D.stamp.tour || {}).rows_nan_left_out || 0) +
      ". A tour view is a linear projection on a 2D plane moving along geodesics between random planes; the axes " +
          "view projects on two axes of the space.") +
    "</ul>" + flagLegend(FL.id.map((_x, k) => k));
  return h;
}

// ---------------------------------------------------------------- tabs, status, keys, start
const TABS = ["nodal", "signed", "tour", "nbr", "mod", "all", "help"];
const PANE = {nodal: "map", signed: "map", tour: "tour", nbr: "nbr", mod: "mod", all: "all", help: "help"};
function showTab(t) {
  if (!TABS.includes(t)) return;
  active = t;
  for (const b of document.querySelectorAll("#tabs [data-tab]")) b.setAttribute("aria-selected", b.dataset.tab === t);
  for (const p of ["map", "tour", "nbr", "mod", "all", "help"]) $("pane-" + p).classList.toggle("on", PANE[t] === p);
  hideTip();
  if (isMap(t)) {
    resize();
    const l = t === "nodal" ? 0 : 1;
    if (l !== layout || anim || MIX[l].s !== spread) setLayout(l);
    else if (mapSelPending && sel >= 0 && sel < N) { centreOn(sel, layout); mapSelPending = false; }
    status();
  } else if (t === "tour") TOUR.show();
  else if (PHYS[t]) PHYS[t].show();
  else if (t === "help" && !$("helptext").innerHTML) $("helptext").innerHTML = helpText();
  req();
}
for (const b of document.querySelectorAll("#tabs [data-tab]")) b.addEventListener("click",
    () => showTab(b.dataset.tab));
function status() {
  const s = [fmtN(N) + " of " + fmtN(G) + " tokens drawn", fmtN(MOD_LIST.length) + " modules", layout === 0 ?
      "nodal map" : "signed vector map"];
  if (hlMod >= 0) s.push("M" + hlMod + " highlighted");
  if (HAS_SPREAD) s.push("spread " + spread.toFixed(2));
  s.push("drag = pan, wheel = zoom, click = select, Esc = clear");
  $("status").textContent = s.join("  ·  ");
  $("mapnote").textContent = layout === 0 ? "t-SNE of 1 - abs(cos)" : "t-SNE of 1 - cos";
}
$("c0").addEventListener("click", () => setColour(0));
$("c1").addEventListener("click", () => setColour(1));
$("fitb").addEventListener("click", () => fit(false));
if (HAS_SPREAD) {
  $("spr").value = Math.round(spread * 100); $("spro").textContent = spread.toFixed(2);
  $("spr").addEventListener("input", () => setSpread(+$("spr").value / 100, 160));
  $("sprb").addEventListener("click", () => setSpread(spread < 0.5 ? 1 : 0, 900));
} else {
  $("spr").value = 0; $("spro").textContent = "0.00";
  $("spr").disabled = true; $("sprb").disabled = true;
  $("sprl").title = $("sprb").title = "graph/nodes.parquet holds no spread layout (xm, ym, xsm, ysm)";
}
$("lgx").addEventListener("click", () => { const l = $("legend"); l.classList.toggle("closed");
    $("lgx").innerHTML = l.classList.contains("closed") ? "+" : "&#8722;"; });
document.addEventListener("keydown", e => {
  if (e.target === qi) return;
  const tag = e.target && e.target.tagName;
  if (e.key === "Escape") { if (sel >= 0) select(-1, false, "key"); else if (hlMod >= 0) highlight(-1); }
  else if (e.key === "/") { qi.focus(); e.preventDefault(); }
  else if (e.key === " " && (PHYS[active] || active === "tour") &&
      !/^(INPUT|SELECT|BUTTON|TEXTAREA)$/.test(tag)) { (PHYS[active] || TOUR).togglePause(); e.preventDefault(); }
});
new ResizeObserver(resize).observe(wrap);
window.addEventListener("hashchange", fromHash);
// the URL hash: #col=<col> (also #dd=, #drug=, #line=, #module=); a label is resolved by the search, every match listed
function fromHash() {
  const h = decodeURIComponent((location.hash || "").slice(1)).trim();
  if (!h) return;
  const m = /^(col|dd|drug|line|module)=(-?\d+)$/.exec(h);
  if (m) {
    const k = +m[2];
    if (m[1] === "col") { if (k >= 0 && k < G && ENT_OF[k] !== sel) select(ENT_OF[k], true, "hash"); }
    else if (m[1] === "module") highlight(k);
    else showExtra(m[1], k);
    return;
  }
  const r = search(h), exact = r.all ? r.all.filter(x => !x.kind ? (LAB_L[ENT_COL[x.i]] === h.toLowerCase() ||
      SYMB_L[ENT_COL[x.i]] === h.toLowerCase()) : String(x.name).toLowerCase() === h.toLowerCase()) : [];
  if (exact.length === 1) { const x = exact[0]; if (x.kind) showExtra(x.kind, x.k); else select(x.i, true, "hash"); }
  else if (exact.length > 1 || r.n) {
    const list = exact.length ? exact : r.all;
    extraSel = {kind: "matches", html: "<h2>" + fmtN(list.length) + " matches of '" + esc(h) + "'</h2>" +
        list.map(x => "<div>" + (x.kind ? "<span class='lk' data-x" + x.kind + "='" + x.k + "'>" + esc(x.name) +
        "</span> (" + x.kind + " " + x.k + ")" :
      geneLink(x.i) + " (col " + ENT_COL[x.i] + ")") + "</div>").join("")};
    sel = -1; renderPanel();
  }
}
for (const k of ["nbr", "mod", "all"]) PHYS[k] = PhysPane(k);
TOUR = TourPane();
if (D.tour && D.tour.k) $("tourtab").textContent = D.tour.k + "-D tour";
buildLegend(); resize(); setColour(0); renderPanel(); status(); fromHash();
window.TAHOE_MAP = {select: i => select(i, true, "api"), selectCol: c => select(ENT_OF[c], true, "api"), entryOf:
    c => ENT_OF[c], colOf: e => ENT_COL[e],
  search: q => search(q), data: D, xref: XR, tab: showTab, cosColour: cosColour,
  bench: n => { const t0 = performance.now(); for (let r = 0; r < n; r++) mapDraw();
      return (performance.now() - t0) / n; },
  state: () => ({layout: layout, sel: sel, hlMod: hlMod, colourMode: colourMode, k: V.k / K0, tab: active, drawn: N,
      total: G}),
  sim: key => PHYS[key] ? PHYS[key].state() : null,
  screen: (key, i) => PHYS[key] ? PHYS[key].screen(i) : null,
  stats: key => PHYS[key] ? PHYS[key].stats() : null,
  benchTick: (key, n) => PHYS[key] ? PHYS[key].benchTick(n) : null,
  spread: v => { if (v != null) setSpread(v, 0); return spread; },
  hasSpread: () => HAS_SPREAD,
  extra: (kind, k) => showExtra(kind, k),
  highlight: m => highlight(m),
  positions: () => ({x: Array.from(PX), y: Array.from(PY), animating: !!anim}),
  mapScreen: i => ({x: sx(i), y: sy(i)}),
  tour: () => TOUR.state(), tourPositions: () => TOUR.positions(), tourVector: i => TOUR.vector(i),
  tourAxes: (i, j) => TOUR.axes(i, j), tourMode: m => TOUR.mode(m), tourPlay: p => TOUR.play(p),
  tourBench: n => TOUR.bench(n || 30), tourScreen: i => TOUR.screen(i),
  panel: () => $("panel").innerText, help: () => { showTab("help"); return $("helptext").innerText; }};
})();
</script>
</body>
</html>
"""
