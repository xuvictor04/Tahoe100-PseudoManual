"""vault - stage `vault` (70-surfaces 3): Obsidian notes generated from the finished outputs and the schema.

Every note is generated on every run from the files of the earlier stages; nothing is written by hand and nothing is
computed here beyond selecting, ordering and showing stored numbers (the predicted z of 3.3.1 and the plate medians are
the two values computed on display). The folder is built in OUT/vault.tmp/ and swapped in (R14).

Inputs (3.1, R10): the key tables (atlas/effects/keys), tables/ (genes, gene_dd, line_effects, drug_line_top,
drug_line_response, drugdoses, drugs, lines, plates, wells, plate_dose_groups, info.json), embed/ (genes,
gene_vectors.npy, drugdose_vectors.npy), relations/gene_relations.parquet, graph/ (nodes, modules,
module_pooled_z.npy, module_line_spread.npy), atlas/effects/ (W2.npy, W1.npy) for the plate notes, comparisons through
comparisons_view (R18), reference/ and xref/ files through xref_registry (consumer tahoemap.vault, R1), the validation
and genotype files only through the sections of tahoemap/surface_parts/validate_genotype.py (X4, X8-X11), the flag
registry and the flag files of every stage. Drug and line notes use the section builders of tahoemap/surfaces.py.

Notes (3.2): Genes/G<NN>/<title>.md (a token with its own data: gene_key_tie_size 1), Genes/tie groups/T<col>.md (a
gene_key tie group of two or more tokens, the zero-read tokens among them), Drugs/, Cell lines/, Plates/, Modules/
(note and canvas), Indexes/, Home.md, How to read this vault.md, .obsidian/app.json and graph.json,
.tahoemap-paths.json (every key to its note) and .tahoemap-manifest.json (every file with bytes and sha256, run_id).

Lists (R3, R4): each list is the first n rows of one declared order (a value with its direction, NaN last, then the
entity key); its line after the title is `k of N` with the file holding all N rows; equal values share a rank (2=).
Flags are ids in a `Flags` column with one legend per note (lines starting `Flags:`); cross-reference blocks follow
the numbers (lines starting `Cross-reference:` and columns headed `Xref`); the vehicle rule is printed only on lines
starting `Vehicle:` (R16). Names (3.4): titles from labels in key order, every member of a clash with its key suffix.

Parameters (schema_parts/vault.py PARAMS, display): list sizes VAULT_N_*, VAULT_HOME_MODULES, VAULT_GENES_PER_FOLDER,
VAULT_NAMES_PER_INDEX, VAULT_MAX_TEXT, and the canvas layout CANVAS_SPAN, CANVAS_NODE_W, CANVAS_NODE_H, CANVAS_GRID_X,
CANVAS_GRID_Y.

Versions: 10 (contract 2.0.0): notes rebuilt on the converted outputs; the written layer (vault_seed), the
literature, review and direction sections and the concept notes removed; tie-group notes, every token in the indexes
and the paths file, plate grids by slot, module canvases coloured by side_code.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from . import common, flags, keys, schema, xref_registry
from . import surfaces as S

CONTRACT = "2.0.0"
VERSION = 10
CONSUMER = "tahoemap.vault"
ROOT = "vault"
PATHS = ".tahoemap-paths.json"
MANIFEST = ".tahoemap-manifest.json"
HOME = "Home"
HOW_TO = "How to read this vault"

# display parameters (schema_parts/vault.py PARAMS; e1e107c constants kept by value)
VAULT_N_PRED = 5
VAULT_N_GLANCE = 3
VAULT_N_SINGLE = 3
VAULT_N_DRUGS = 15
VAULT_N_PARTNERS = 12
VAULT_N_NEAR_DRUGS = 8
VAULT_N_GENES_DOSE = 12
VAULT_N_LINE_LIST = 12
VAULT_N_OWN_LEVEL = 15
VAULT_N_MOD_DRUGS = 10
VAULT_N_MEMBERS = 15
VAULT_N_SIMILAR = 10
VAULT_N_UNITS = 12
VAULT_N_ORGANS = 12
VAULT_N_COMPONENTS = 5
VAULT_N_COMPARISONS = 15
VAULT_HOME_MODULES = 12
VAULT_GENES_PER_FOLDER = 1000
VAULT_NAMES_PER_INDEX = 5000
VAULT_MAX_TEXT = 500
CANVAS_SPAN = 3000
CANVAS_NODE_W = 180
CANVAS_NODE_H = 50
CANVAS_GRID_X = 200
CANVAS_GRID_Y = 70

DIGITS = 3                      # significant digits in notes (VAULT-19); the files hold the stored values
OUT_MAX_CHARS = 140             # 3.6: the longest note path is 115 characters under OUT; MAX_PATH 260
SLOT_ROWS, SLOT_COLS = 8, 12
ROW_LETTERS = "ABCDEFGH"

# bytes per note at the defaults (3.5): the means on the seed-0 fixture (G 1,222, D 283), rounded up to 1,000 B;
# canvases and indexes per row (the delivery records the measured means)
B_GENE = 44_000                 # 43,600 B mean with the twins and Flags of the review fixes (38,391 before)
B_DRUG = 50_000                 # 49,503 B mean
B_LINE = 25_000
B_PLATE = 17_000
B_MODULE = 8_000                # 7,805 B mean with the member and pooled z Flags (4,621 before)
B_CANVAS = 1_000
B_CANVAS_MEMBER = 160
B_INDEX_ROW = 55
B_PATH_GENE = 40
B_PATH_DD = 50
B_MANIFEST_FILE = 150

# names other modules and tests still read (contract 7.2), with neutral values: the legacy html_map reads the review
# names until package map converts it (round 7; the review layer is deleted, so they serve "no review"); the other
# names are read only by legacy test blocks that tests/retire/vault.txt retires (checks, test_fix_back, test_surfaces;
# deleted by harness--final). vault--final deletes them.
DEPRECATED = {"review_fingerprint": "map", "review_connections": "map", "verdict_label": "map",
              "DIR_NOTE": "harness", "DIR_NOT_RUN": "harness", "direction_positions": "harness",
              "N_DIRECTION": "harness", "cap_keep": "harness", "value_marks": "harness", "after_value": "harness",
              "N_SIMILAR": "harness", "fdmso": "harness", "LK": "harness"}


def _no_review(*_a, **_k):
    return None


def _no_review_rows(*_a, **_k):
    return []


def _no_review_label(*_a, **_k):
    return "", ""


def _empty_text(*_a, **_k):
    return ""


def _no_positions(*_a, **_k):
    return {}


def _all_rows(alert, n):
    return np.arange(len(alert))


def __getattr__(name):
    if name in DEPRECATED:
        if name == "LK":
            from . import links
            return links
        return {"review_fingerprint": _no_review, "review_connections": _no_review_rows,
                "verdict_label": _no_review_label, "DIR_NOTE": "", "DIR_NOT_RUN": "",
                "direction_positions": _no_positions, "N_DIRECTION": 0, "cap_keep": _all_rows,
                "value_marks": _empty_text, "after_value": _empty_text, "N_SIMILAR": VAULT_N_SIMILAR,
                "fdmso": _empty_text}[name]
    raise AttributeError(f"module 'tahoemap.vault' has no attribute {name!r}")


# ----------------------------------------------------------------------------- sizes and files
def n_sizes() -> dict:
    """The list sizes of the surfaces section builders (N_DOSSIER keys) for the vault notes."""
    return {"drugs": VAULT_N_DRUGS, "single": VAULT_N_LINE_LIST, "lines": VAULT_N_LINE_LIST,
            "partners": VAULT_N_PARTNERS, "members": VAULT_N_MEMBERS, "top_genes": VAULT_N_GENES_DOSE,
            "modules": VAULT_N_MOD_DRUGS, "deplete": VAULT_N_LINE_LIST, "sensitivity": VAULT_N_LINE_LIST,
            "near_dd": VAULT_N_NEAR_DRUGS, "baseline_hi": VAULT_N_OWN_LEVEL, "baseline_lo": VAULT_N_OWN_LEVEL,
            "responses": VAULT_N_DRUGS, "components": VAULT_N_COMPONENTS, "records": VAULT_N_UNITS,
            "comparisons": VAULT_N_COMPARISONS, "xref": VAULT_N_GENES_DOSE, "units": VAULT_N_UNITS,
            "organs": VAULT_N_ORGANS, "arm_lists": VAULT_N_MEMBERS}


def _p(out, rel):
    return os.path.join(out, *str(rel).split("/"))


def _exists(out, rel):
    return os.path.exists(_p(out, rel))


def required_columns(rel, cols) -> list:
    """The columns of `cols` the FileSpec of rel declares (R10: a declared column the vault shows is required; a
    column the FileSpec does not declare is shown when the file has it)."""
    try:
        decl = {c.name for c in schema.spec(rel).columns if c.role != "option_record"}
    except Exception:  # noqa: BLE001 - a file without a FileSpec in this version: no column is required
        return []
    return [c for c in dict.fromkeys(cols) if c in decl]


def check_columns(out, rel, cols) -> list:
    """R10 for a file the vault reads itself: surfaces.check_inputs with the FileSpec-declared columns of `cols` (a
    missing one stops with '<rel> has no column <c>: <stage> version <v>; rerun <stage>'); returns the columns of
    `cols` the file has (in the order of cols)."""
    S.check_inputs(out, rel, required_columns(rel, cols))
    have = set(pq.read_schema(_p(out, rel)).names)
    return [c for c in dict.fromkeys(cols) if c in have]


def read_checked(out, rel, cols) -> pd.DataFrame:
    """The columns `cols` of a whole table the file has, after check_columns (R10)."""
    return pd.read_parquet(_p(out, rel), columns=check_columns(out, rel, cols))


def _yaml(v) -> str:
    """A YAML flow value: json.dumps (valid YAML); numbers with DIGITS significant digits; NaN as null."""
    if v is None:
        return "null"
    if isinstance(v, (bool, np.bool_)):
        return "true" if bool(v) else "false"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        f = float(v)
        if f != f:
            return "null"
        if math.isinf(f):
            return json.dumps("inf" if f > 0 else "-inf")
        return common.fmt_num(f, DIGITS)
    if isinstance(v, dict):
        return "{" + ", ".join(f"{json.dumps(str(k))}: {_yaml(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_yaml(x) for x in v) + "]"
    return json.dumps(str(v), ensure_ascii=False)


def _frontmatter(d: dict) -> list[str]:
    return ["---"] + [f"{k}: {_yaml(v)}" for k, v in d.items()] + ["---"]


def _cell(v) -> str:
    """A table cell: numbers with DIGITS significant digits, '' for NaN, '|' escaped."""
    if v is None or v is pd.NA:
        return ""
    if isinstance(v, (float, np.floating)) and math.isinf(float(v)):
        s = "inf" if v > 0 else "-inf"
    elif isinstance(v, (list, tuple, np.ndarray)):
        s = "; ".join(_cell(x) for x in list(v))
    else:
        s = common.fmt_num(v, DIGITS)
    return s.replace("|", "&#124;").replace("\r", " ").replace("\n", " ")


_FLAG_COLS = None
FLAG_FILES_LEFT_OUT = ("atlas/effects/failed_wells.csv", "tables/drug_effects.parquet")


def flag_role_columns() -> frozenset:
    """Names of the columns with a flag role (flag, flag_text, flag_tally, flag_record) in the FileSpecs of the tables
    the notes show (the stages before vault; flag record files and two legacy files the vault does not read left out,
    which removes every name that is a flag in one of these files and a value in another)."""
    global _FLAG_COLS
    if _FLAG_COLS is None:
        names = set()
        try:
            for sp in schema.load().specs:
                if not sp.stage or sp.stage in ("vault", "map", "explorer") or "/flags/" in sp.path \
                        or sp.path in FLAG_FILES_LEFT_OUT or sp.kind == "npy":
                    continue
                names |= {c.name for c in sp.columns if c.role in schema.FLAG_ROLES}
        except Exception:  # noqa: BLE001 - without the schema no column is renamed (test_contract reports it)
            names = set()
        _FLAG_COLS = frozenset(names - {"flag_ids", "Flags"})
    return _FLAG_COLS


def _display(df: pd.DataFrame) -> tuple[list[str], list[list[str]]]:
    """(headers, rows) as printed: a q column (common.fmt_q from the stored log10) after each log10_q column (R8);
    a column with a flag role in its FileSpec headed `Flags <name>` (flag-derived numbers, R5); `Flags` last."""
    fc = flag_role_columns()
    names = [str(c) for c in df.columns]
    arr = df.to_numpy(dtype=object) if len(df) else np.zeros((0, len(names)), dtype=object)
    cols, data = [], []
    for j, c in enumerate(names):
        if c == "Flags":
            continue
        vals = arr[:, j]
        data.append([_cell(v) for v in vals])
        cols.append(f"Flags {c}" if c in fc else c)
        if c.startswith("log10_q"):
            data.append([S.q_text(v) for v in vals])
            cols.append("q" + c[len("log10_q"):])
    if "Flags" in names:
        data.append([str(v) for v in arr[:, names.index("Flags")]])
        cols.append("Flags")
    return cols, [list(r) for r in zip(*data)] if data else []


def _md_table(df: pd.DataFrame, xref=False) -> list[str]:
    if df is None or not len(df.columns):
        return []
    head, rows = _display(df)
    head = [("Xref " + h) if xref else h for h in head]
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return out


def _text_cut(text, n=VAULT_MAX_TEXT, total=None, source=""):
    """A text cut at n characters with '... (k of N characters)' and the file of the whole text (R3, VAULT-09)."""
    s = "" if text is None or (isinstance(text, float) and text != text) else str(text)
    tot = int(total) if total is not None and not (isinstance(total, float) and total != total) else len(s)
    if len(s) <= n and tot <= len(s):
        return s
    k = min(len(s), n)
    return s[:k] + f"... ({k} of {tot} characters; all: {source})"


# ----------------------------------------------------------------------------- flags (R5)
class FlagIndex:
    """The ids of the registry flags set at given key positions: per level (its key columns) the dense mask files
    (read through a memory map closed after each lookup) or the record files (key columns loaded once)."""

    def __init__(self, out):
        self.out = out
        try:
            self.reg = flags.registry()
        except Exception:  # noqa: BLE001 - an unreadable registry shows stored ids only; test_contract reports it
            self.reg = {}
        self.units = {}
        for fid in sorted(self.reg):
            try:
                kc = tuple(flags.key_columns(self.reg[fid].level))
                folder = flags.flag_folder(fid)
            except Exception:  # noqa: BLE001 - a flag of a part without a folder in this output
                continue
            dense = f"{folder}/{fid}.npy"
            rec = f"{folder}/{fid}_record.parquet"
            kind = "dense" if _exists(out, dense) else ("record" if _exists(out, rec) else None)
            if kind is None:
                continue
            self.units.setdefault(frozenset(kc), []).append((fid, kc, kind, dense if kind == "dense" else rec))
        self._rec = {}
        self.legend_cache = {}

    def _record_keys(self, fid, rel, kc):
        if fid not in self._rec:
            t = pq.read_table(_p(self.out, rel), columns=list(kc))
            arr = [t.column(c).to_numpy().astype(np.int64) for c in kc]
            self._rec[fid] = _composite(arr)
            del t
        return self._rec[fid]

    def ids(self, df: pd.DataFrame, level) -> list[set]:
        """Per row of df the registry ids set at the row's keys (the df columns named by `level`)."""
        n = len(df)
        res = [set() for _ in range(n)]
        if not n:
            return res
        for fid, kc, kind, rel in self.units.get(frozenset(level), []):
            kv = [pd.to_numeric(df[c], errors="coerce").fillna(-1).astype(np.int64).to_numpy() for c in kc]
            ok = np.all([x >= 0 for x in kv], axis=0)
            hit = np.zeros(n, dtype=bool)
            if not ok.any():
                continue
            if kind == "dense":
                a = np.load(_p(self.out, rel), mmap_mode="r")
                S.OPEN_MAPS += 1
                try:
                    inside = ok.copy()
                    for i, x in enumerate(kv):
                        inside &= x < a.shape[i]
                    if inside.any():
                        hit[inside] = np.asarray(a[tuple(x[inside] for x in kv)], dtype=bool)
                finally:
                    common.close_memmap(a)
                    del a
                    S.OPEN_MAPS -= 1
            else:
                keyset = self._record_keys(fid, rel, kc)
                hit[ok] = np.isin(_composite([x[ok] for x in kv]), keyset)
            for i in np.flatnonzero(hit):
                res[i].add(fid)
        return res

    def with_ids(self, df: pd.DataFrame, level, stored="flag_ids") -> pd.DataFrame:
        """df with its column `stored` replaced by the stored ids joined with the registry ids at the level's keys
        (one lookup for a whole block of rows; the sections then show the column as stored)."""
        if df is None or not len(df):
            return df
        ids = [set() for _ in range(len(df))]
        if stored in df.columns:
            for i, v in enumerate(df[stored].astype(object).to_numpy()):
                if isinstance(v, str) and v:
                    ids[i] |= {x.strip() for x in v.replace(",", ";").split(";") if x.strip()}
        if level is not None and all(c in df.columns for c in level):
            for i, st in enumerate(self.ids(df, level)):
                ids[i] |= st
        df = df.copy()
        df[stored] = [";".join(sorted(st)) for st in ids]
        return df

    def column(self, sec, level, stored="flag_ids"):
        """Adds column `Flags` (last) to a section's rows: the stored flag_ids joined with the registry ids at the
        level's keys (as surfaces._flag_column); the ids go to the section's flag_ids."""
        df = sec.rows
        ids = [set() for _ in range(len(df))]
        if stored in df.columns:
            for i, v in enumerate(df[stored].astype(object).to_numpy()):
                if isinstance(v, str) and v:
                    ids[i] |= {x.strip() for x in v.replace(",", ";").split(";") if x.strip()}
            df = df.drop(columns=[stored])
        if level is not None and len(df) and all(c in df.columns for c in level):
            for i, s in enumerate(self.ids(df, level)):
                ids[i] |= s
        df = df.copy()
        df["Flags"] = [S.flag_cell(";".join(s)) for s in ids]
        sec.rows = df
        sec.flag_ids = frozenset(set(sec.flag_ids) | {x for s in ids for x in s})
        return sec

    def legend(self, ids) -> list[str]:
        """'Flags:' lines of the ids of numeric stages, then one 'Cross-reference flags legend:' line of the ids of
        the reference and xref stages and of the suite lists (their values follow cross-reference text: R1)."""
        res, xr = [], []
        for fid in sorted(set(ids)):
            if fid not in self.legend_cache:
                self.legend_cache[fid] = S.flag_legend([fid], self.out)[0]
            (xr if self.is_xref(fid) else res).append(self.legend_cache[fid])
        return res + ["Cross-reference flags legend: " + (" | ".join(x[len("Flags: "):] for x in xr) if xr
                                                          else "none")]

    def is_xref(self, fid) -> bool:
        """A flag computed from a cross-reference (stage reference or xref, source xref:* or suite_list:*)."""
        e = self.reg.get(fid)
        if e is None:
            return False
        return e.stage in ("reference", "xref") or str(e.source).split(":")[0] in ("xref", "suite_list")

    def gene_counts(self, G) -> dict:
        """{flag id: int64 array of length G}: per token the set positions of the flag at the token, over every flag
        file whose level holds a gene axis (a position of a pair level counts once for each of its tokens)."""
        sch = schema._merged_parts()
        res = {}
        for units in self.units.values():
            for fid, kc, kind, rel in units:
                lev = tuple(self.reg[fid].level)
                gpos = [i for i, ax in enumerate(lev) if getattr(sch.axes.get(ax), "entity", "") == "gene"]
                if not gpos:
                    continue
                cnt = np.zeros(G, dtype=np.int64)
                if kind == "dense":
                    a = np.load(_p(self.out, rel), mmap_mode="r")
                    S.OPEN_MAPS += 1
                    try:
                        step = max(1, int(32e6 // max(1, int(np.prod(a.shape[1:])) if a.ndim > 1 else 1)))
                        for s0 in range(0, a.shape[0], step):
                            blk = np.asarray(a[s0:s0 + step], dtype=bool)
                            for gi in gpos:
                                if gi == 0:
                                    v = blk.reshape(blk.shape[0], -1).sum(axis=1) if blk.ndim > 1 else blk
                                    m = min(G, s0 + len(v)) - s0
                                    if m > 0:
                                        cnt[s0:s0 + m] += v[:m]
                                else:
                                    v = blk.sum(axis=tuple(i for i in range(blk.ndim) if i != gi))
                                    cnt[: min(G, len(v))] += v[:G]
                            del blk
                    finally:
                        common.close_memmap(a)
                        del a
                        S.OPEN_MAPS -= 1
                else:
                    t = pq.read_table(_p(self.out, rel), columns=[kc[i] for i in gpos])
                    for c in t.column_names:
                        v = t.column(c).to_numpy().astype(np.int64)
                        v = v[(v >= 0) & (v < G)]
                        cnt += np.bincount(v, minlength=G)[:G]
                    del t
                if cnt.any():
                    res[fid] = cnt
        return res


def pair_ids(fl, df: pd.DataFrame, a: str, b: str, level) -> pd.DataFrame:
    """df with column flag_ids = its stored ids joined with the registry ids of a pair level (key columns `level`)
    at (a, b) and at (b, a): a pair row shows the ids of both orientations (R5)."""
    if df is None or not len(df):
        return df
    k0, k1 = level
    st = df["flag_ids"].to_numpy(dtype=object) if "flag_ids" in df.columns else np.full(len(df), "", dtype=object)
    t = fl.with_ids(pd.DataFrame({k0: df[a].to_numpy(), k1: df[b].to_numpy(), "flag_ids": st}), level)
    t = fl.with_ids(pd.DataFrame({k0: df[b].to_numpy(), k1: df[a].to_numpy(),
                                  "flag_ids": t["flag_ids"].to_numpy(dtype=object)}), level)
    df = df.copy()
    df["flag_ids"] = t["flag_ids"].to_numpy(dtype=object)
    return df


def _sign_code(v) -> np.ndarray:
    """+1 for a value > 0, -1 for < 0, 0 for 0 and NaN (the partner groups of the gene notes)."""
    v = np.asarray(v, dtype=np.float64)
    return np.where(v > 0, 1, np.where(v < 0, -1, 0)).astype(np.int8)


def _composite(arrs) -> np.ndarray:
    """One int64 per key tuple (1 to 3 columns of non-negative ints below 2**20 for three, 2**31 for two)."""
    if len(arrs) == 1:
        return np.asarray(arrs[0], dtype=np.int64)
    if len(arrs) == 2:
        return (np.asarray(arrs[0], dtype=np.int64) << 32) | np.asarray(arrs[1], dtype=np.int64)
    out = np.zeros(len(arrs[0]), dtype=np.int64)
    for a in arrs:
        out = (out << 21) | np.asarray(a, dtype=np.int64)
    return out


# ----------------------------------------------------------------------------- the run context
class Ctx:
    """Phase A (3.5): keys, labels and per-entity tables of one output, the names of every note and the flag index."""

    def __init__(self, out, opts=None):
        self.out = out
        self.opts = opts
        self.absent = set()
        g = keys.read(out, "gene").sort_values("col", kind="stable").reset_index(drop=True)
        self.G = len(g)
        self.genes = g
        self.cols = g["col"].to_numpy(dtype=np.int64)
        self.symbol = g["symbol"].fillna("").astype(str).to_numpy(dtype=object)
        self.tie_size = g["gene_key_tie_size"].to_numpy(dtype=np.int64)
        self.tie_group = g["gene_key_tie_group"].to_numpy(dtype=np.int64)
        self.reads = g["reads_total"].to_numpy(dtype=np.int64)
        self.tgenes = self._table("tables/genes.parquet", "col", ("label", "pooled_cpm", "median_line_cpm",
                                                                   "n_lines_expressing", "n_dd_with_value",
                                                                   "flag_ids"))
        self.dds = keys.read(out, "dd").sort_values("dd", kind="stable").reset_index(drop=True)
        self.D = len(self.dds)
        self.dd_drug = self.dds["drug_rank"].to_numpy(dtype=np.int64)
        self.dd_drug_label = self.dds["drug"].fillna("").astype(str).to_numpy(dtype=object)
        self.dd_dose_label = self.dds["dose"].fillna("").astype(str).to_numpy(dtype=object)
        self.drugs = keys.read(out, "drug").sort_values("drug_rank", kind="stable").reset_index(drop=True)
        self.lines = S._lines(out)
        self.line_name = self.lines["cell_name"].fillna("").astype(str).to_numpy(dtype=object) \
            if "cell_name" in self.lines.columns else np.full(len(self.lines), "", dtype=object)
        self.plates = keys.read(out, "plate").sort_values("plate", kind="stable").reset_index(drop=True)
        self.nodes = self._table("graph/nodes.parquet", "col", ("module", "side_code", "arm_code", "axis_proj",
                                                                 "member_order", "degree", "x", "y", "xs", "ys",
                                                                 "flag_ids"))
        self.modules = None
        if _exists(out, "graph/modules.parquet"):
            check_columns(out, "graph/modules.parquet", G9_COLS)
            self.modules = pd.read_parquet(_p(out, "graph/modules.parquet")).sort_values(
                "module", kind="stable").reset_index(drop=True)
        else:
            self.absent.add("graph")
        self.embed_genes = self._table("embed/genes.parquet", "col", (
            "in_fit", "n_responsive_contexts", "n_finite_contexts", "n_sig_drugdoses", "n_sig_drugdoses_unscaled",
            "line_evidence", "vector_norm", "vector_norm_unscaled", "vector_norm_with_broad", "represented_fraction",
            "n_sig_dd_flagged", "n_sig_dd_unflagged", "flag_ids"))
        self.flags = FlagIndex(out)
        self.titles, self.collisions = assign_names(self)
        self.gene_note = self._gene_note_titles()

    def _table(self, rel, key, cols):
        """A per-entity table indexed by key position (key value = row), columns those of cols the file has."""
        if not _exists(self.out, rel):
            self.absent.add(S.stage_of(rel) or rel)
            return None
        return read_checked(self.out, rel, [key] + list(cols)).sort_values(key, kind="stable").reset_index(drop=True)

    def own_note(self, col) -> bool:
        """A token has its own note when it is the only member of its gene_key tie group (3.2; a single zero-read
        token too, R17)."""
        return int(self.tie_size[col]) <= 1

    def group_first(self, col) -> int:
        g = int(self.tie_group[col])
        return int(col) if g < 0 else g

    def _gene_note_titles(self):
        return {c: self.titles[("gene", c)] if self.own_note(c) else self.titles[("tie", self.group_first(c))]
                for c in range(self.G)}

    # paths and links (3.2, 3.4)
    def path(self, entity, key) -> str:
        t = self.titles
        if entity == "gene":
            c = int(key)
            if self.own_note(c):
                return f"Genes/G{c // VAULT_GENES_PER_FOLDER:02d}/{t[('gene', c)]}.md"
            return f"Genes/tie groups/{t[('tie', self.group_first(c))]}.md"
        if entity == "dd":
            return self.path("drug", int(self.dd_drug[int(key)]))
        folder = {"drug": "Drugs", "line": "Cell lines", "plate": "Plates", "module": "Modules"}[entity]
        return f"{folder}/{t[(entity, int(key))]}.md"

    def link(self, entity, key, text=None) -> str:
        """[[title]] / [[title#Dose dd <dd>]] of an entity key, with the key as the shown text when given."""
        try:
            key = int(key)
        except (TypeError, ValueError):
            return str(key)
        if entity == "gene":
            if not 0 <= key < self.G:
                return str(key)
            tgt = self.gene_note[key]
        elif entity == "dd":
            if not 0 <= key < self.D:
                return str(key)
            tgt = f"{self.titles[('drug', int(self.dd_drug[key]))]}#Dose dd {key}"
        else:
            tgt = self.titles.get((entity, key))
            if tgt is None:
                return str(key)
        return f"{text} [[{tgt}]]" if text is not None else f"[[{tgt}]]"


LINK_COLS = {"col": "gene", "col_b": "gene", "dd": "dd", "other_dd": "dd", "best_up_dd": "dd",
             "best_down_dd": "dd", "best_up_unscaled_dd": "dd", "best_down_unscaled_dd": "dd", "best_dd": "dd",
             "line": "line", "drug_rank": "drug", "module": "module"}


def _linked(ctx, rows: pd.DataFrame) -> pd.DataFrame:
    """Key cells shown as note links with the key as text (R7: a link target is found by key)."""
    if rows is None or not len(rows):
        return rows
    rows = rows.copy()
    for c, ent in LINK_COLS.items():
        if c in rows.columns:
            vals = rows[c].astype(object).to_numpy()
            rows[c] = [ctx.link(ent, v, text=common.fmt_num(v)) if (v is not None and v == v and v is not pd.NA
                                                                    and str(v) != "") else v for v in vals]
    return rows


def assign_names(ctx) -> tuple[dict, list]:
    """{(entity, key): title} of every note in key order (genes by col, tie groups by their first col, drugs by
    drug_rank, lines by line, plates by plate, modules by module), and the clash groups (keys only). Titles: gene =
    symbol, else 'col <col>'; tie group = 'T<col>'; drug = label; line = cell_name, else 'line <line>'; plate =
    'Plate <plate + 1:02d>' (+ ' (tied)'); module = 'M<id>'. Every member of a clash (equal after
    common.safe_filename and casefold, over the whole vault, since links resolve by title) gets its key suffix
    (common.unique_names; 3.4, CORE-12); the reserved titles (reserved_titles: Home, How to read this vault, the index
    notes) never take one, so an entity titled like one of them gets its key suffix and the stage goes on (A1)."""
    ents, titles, sfx = [], [], []
    for c in range(ctx.G):
        if ctx.own_note(c):
            s = str(ctx.symbol[c]).strip()
            ents.append(("gene", c))
            titles.append(s if s else f"col {c}")
            sfx.append(f"col {c}")
        elif ctx.group_first(c) == c:
            ents.append(("tie", c))
            titles.append(f"T{c}")
            sfx.append(f"col {c}")
    for r, lab in zip(ctx.drugs["drug_rank"].astype(int), ctx.drugs["drug"].fillna("").astype(str)):
        ents.append(("drug", int(r)))
        titles.append(lab.strip() or f"drug {r}")
        sfx.append(f"drug {r}")
    for i, ln in enumerate(ctx.lines["line"].astype(int)):
        nm = str(ctx.line_name[i]).strip()
        ents.append(("line", int(ln)))
        titles.append(nm if nm and nm.lower() != "nan" else f"line {ln}")
        sfx.append(f"line {ln}")
    ptie = ctx.plates["plate_rank_tie_size"].to_numpy(dtype=np.int64) if "plate_rank_tie_size" in ctx.plates \
        else np.ones(len(ctx.plates), dtype=np.int64)
    for i, p in enumerate(ctx.plates["plate"].astype(int)):
        ents.append(("plate", int(p)))
        titles.append(f"Plate {p + 1:02d}" + (" (tied)" if ptie[i] > 1 else ""))
        sfx.append(f"plate {p}")
    if ctx.modules is not None:
        for m in ctx.modules["module"].astype(int):
            ents.append(("module", int(m)))
            titles.append(f"M{m}")
            sfx.append(f"module {m}")
    for nm in reserved_titles(ctx.G):
        ents.append(("fixed", nm))
        titles.append(nm)
        sfx.append("note")
    uniq = common.unique_names(titles, sfx)
    fixed = [i for i, e in enumerate(ents) if e[0] == "fixed"]
    for i in fixed:                    # a reserved title never takes a suffix; its clash partners keep theirs
        uniq[i] = ents[i][1]
    for _round in range(3):            # a suffixed title equal to another title: each of them gets its key again
        seen = {}
        for i, t in enumerate(uniq):
            seen.setdefault(common.safe_filename(t, max_len=10 ** 6).casefold(), []).append(i)
        again = [i for ix in seen.values() if len(ix) > 1 for i in ix if ents[i][0] != "fixed"]
        if not again:
            break
        for i in again:
            tail = f" ({sfx[i]})"
            uniq[i] = common.safe_filename(uniq[i][:max(1, 80 - len(tail))].rstrip(". ") + tail, max_len=10 ** 6)
    groups = {}
    for e, t in zip(ents, titles):
        groups.setdefault(common.safe_filename(t).casefold(), []).append(e)
    coll = [{"keys": [_clash_key(e) for e in g]} for _k, g in sorted(groups.items(), key=lambda kv: kv[1][0])
            if len(g) > 1]
    return dict(zip(ents, uniq)), coll


INDEX_TITLES = ("Drugs", "Cell lines", "Plates", "Modules", "Drugs by annotation", "Cell lines by organ")


def reserved_titles(G) -> list:
    """The titles of the fixed notes (Home, How to read this vault) and of every index note (3.4: reserved; an
    entity whose title equals one after safe_filename and casefold gets its key suffix, V-6)."""
    n = max(1, math.ceil(G / VAULT_NAMES_PER_INDEX))
    return [HOME, HOW_TO] + list(INDEX_TITLES) + [f"Genes by col {k}" for k in range(1, n + 1)] + \
        [f"Genes A-Z {k}" for k in range(1, n + 1)]


def _clash_key(e) -> str:
    """The key of a clash member in the stage info: '<entity>:<key>' (a reserved note: 'note:<title as a slug>')."""
    if e[0] == "fixed":
        return "note:" + re.sub(r"[^A-Za-z0-9]+", "_", str(e[1])).strip("_").lower()
    return f"{e[0]}:{e[1]}"


# ----------------------------------------------------------------------------- rendering of sections
def section_lines(ctx, sec, level=2, link=True) -> list[str]:
    """Title, k of N, table (key cells as links), note of one numeric or comparisons section."""
    head = "#" * level
    lines = [f"{head} {sec.title}", S._kn_line(sec)]
    if sec.sid == "C":
        if not sec.absent and "line" in sec.rows.columns:
            lines += [str(x) for x in sec.rows["line"].tolist()]
    elif not sec.absent:
        rows = _linked(ctx, sec.rows) if link and not getattr(sec, "linked", False) else sec.rows
        xline = None
        if "Flags" in rows.columns:
            num, xr = [], []
            for i, v in enumerate(rows["Flags"].astype(object).to_numpy()):
                ids = [x.strip() for x in str(v or "").split(";") if x.strip()]
                num.append("; ".join(x for x in ids if not ctx.flags.is_xref(x)))
                xi = [x for x in ids if ctx.flags.is_xref(x)]
                if xi:
                    xr.append(f"row {i + 1}: {', '.join(xi)}")
            rows = rows.copy()
            rows["Flags"] = num
            xline = "Cross-reference flags: " + ("; ".join(xr) if xr else "none")
        lines += _md_table(rows)
        if xline is not None:
            lines.append(xline)
    if sec.note:
        lines.append(sec.note)
    lines.append("")
    return lines


def xref_lines(sec, level=2) -> list[str]:
    """A cross-reference block (R1): heading, 'Cross-reference: <source> (<n> fields)', a table headed Xref, and its
    k of N line marked 'Cross-reference: ' too (the count of cross-reference rows is part of the cross-reference;
    contract 5.6.4)."""
    head = "#" * level
    lines = [f"{head} {sec.suite or sec.title}"]
    if sec.absent:
        lines.append("Cross-reference: " + S._kn_line(sec))
    else:
        lines.append(f"Cross-reference: {sec.path or '-'} ({len(sec.rows.columns)} fields)")
        lines += _md_table(sec.rows, xref=True)
        lines.append("Cross-reference: " + S._kn_line(sec))
    if sec.note:
        lines.append(f"Cross-reference: {sec.note}")
    lines.append("")
    return lines


def render_note(ctx, head: list[str], groups, xref, tail: list[str] = ()) -> str:
    """Head lines, numeric groups [(heading or None, [sections])], the cross-reference blocks, the flag legend of
    every id shown, then tail lines."""
    lines = list(head)
    ids = set()
    for h, secs in groups:
        if h:
            lines += [h, ""]
        lvl = 3 if h else 2
        for s in secs:
            if isinstance(s, str):
                lines.append(s)
                continue
            if s.xref:
                continue
            lines += section_lines(ctx, s, lvl)
            ids |= set(s.flag_ids)
    for s in xref:
        lines += xref_lines(s)
        ids |= set(s.flag_ids)
    lines += ctx.flags.legend(ids) + [""]
    lines += list(tail)
    return "\n".join(lines).rstrip("\n") + "\n"


# ----------------------------------------------------------------------------- the stage
class Vault:
    """One run of the stage: Phase A (Ctx), B (gene notes by blocks), C (drug, line, plate, module notes), D (indexes,
    Home, How to read, paths, manifest, swap)."""

    def __init__(self, out, opts):
        self.out = out
        self.opts = opts
        self.final = _p(out, ROOT)
        self.tmp = self.final + ".tmp"
        self.written = {}
        self.counts = {}
        self.nan_counts = {}
        self.inputs_absent = set()
        self.n = n_sizes()
        from . import links
        self.site = links.site_url(getattr(opts, "site_url", None))
        self.links = links

    # writing (R14)
    def write(self, rel, text):
        p = os.path.join(self.tmp, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        data = text.encode("utf-8")
        with open(p + ".tmp", "wb") as fh:
            fh.write(data)
        common.replace_file(p + ".tmp", p)
        self.written[rel] = (len(data), hashlib.sha256(data).hexdigest())

    def write_json(self, rel, obj):
        self.write(rel, json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n")

    def count(self, kind, k=1):
        self.counts[kind] = self.counts.get(kind, 0) + k

    def explorer(self, kind, key):
        if not self.site:
            return f"Explorer: {self.links.local_hint(None) if hasattr(self.links, 'local_hint') else ''}".rstrip()
        fn = {"gene": self.links.gene, "drug": self.links.drug, "dd": self.links.dd, "line": self.links.line,
              "module": self.links.module}[kind]
        return f"Explorer: {fn(self.site, int(key))}"

    def run(self) -> dict:
        out = self.out
        if len(os.path.abspath(out)) > OUT_MAX_CHARS:
            raise RuntimeError(f"vault: the output folder path has {len(os.path.abspath(out))} characters; the note "
                               f"paths need it at most {OUT_MAX_CHARS} (Windows MAX_PATH 260; 70-surfaces 3.6)")
        if os.path.lexists(self.tmp):
            shutil.rmtree(self.tmp)
        os.makedirs(self.tmp)
        ctx = Ctx(out, self.opts)
        self.ctx = ctx
        self.inputs_absent |= ctx.absent
        GeneNotes(self, ctx).run()
        self.drug_notes(ctx)
        self.line_notes(ctx)
        self.plate_notes(ctx)
        self.module_notes(ctx)
        self.indexes(ctx)
        self.home(ctx)
        self.how_to(ctx)
        self.obsidian()
        self.paths_json(ctx)
        self.manifest()
        swap = swap_in(self.tmp, self.final)
        if S.OPEN_MAPS:
            raise RuntimeError(f"vault: {S.OPEN_MAPS} memory maps open at the end of the stage")
        return {"counts": dict(sorted(self.counts.items())), "name_collisions": ctx.collisions,
                "inputs_absent": sorted(self.inputs_absent), "nan_counts": dict(sorted(self.nan_counts.items())),
                "files_total": len(self.written),
                "swap_fallback_errors": swap["errors"], "swap": swap["how"],
                "stale_not_removed": swap["stale_not_removed"]}

    # ------------------------------------------------------------------ drug notes (3.2)
    def drug_notes(self, ctx):
        n = self.n
        vr = S._vehicle_record(self.out)
        isv = ctx.dds["is_vehicle"].astype(bool).to_numpy() if "is_vehicle" in ctx.dds.columns \
            else np.zeros(ctx.D, dtype=bool)
        for dr in ctx.drugs["drug_rank"].astype(int).tolist():
            dds = ctx.dds.loc[ctx.dds["drug_rank"] == dr, "dd"].astype(int).tolist()
            head_secs = S._run("D1", S._d1, self.out, dr, n, "Drug") + S._run("D2", S._d2, self.out, dr, n, "Doses")
            groups = [(None, head_secs)]
            for dd in dds:
                secs = S._dose_sections(self.out, dd, n)
                secs.append(S._c(self.out, "dd", dd, n, title=f"dd {dd}: Comparisons"))
                groups.append((f"## Dose dd {dd}", secs))
            xr = S._xref_drug(self.out, dr, n) + self._xref_list_scores(ctx, dds)
            for dd in dds:
                for s in S._run("X10", S._xref_absent("X10", "Cross-reference: organ tests of the drug-dose",
                                                      "validate"), self.out, dd, n):
                    s.title = f"dd {dd}: {s.title}"
                    xr.append(s)
            d1 = head_secs[0].rows if head_secs and not head_secs[0].absent else pd.DataFrame()
            fm = {"drug_rank": dr, "n_doses": len(dds)}
            for c in ("best_dd", "tables_best_dd"):
                if c in d1.columns and len(d1):
                    fm["best_dd"] = d1[c].iloc[0]
                    break
            fm["xref"] = self._drug_xref(dr)
            fm["tags"] = ["drug"]
            title = ctx.titles[("drug", dr)]
            head = _frontmatter(fm) + [f"# {title}", f"drug_rank {dr}; doses (dd): "
                                       + ", ".join(ctx.link("dd", d, text=str(d)) for d in dds),
                                       self.explorer("drug", dr), ""]
            if dds and isv[dds].any() and vr.get("rule"):
                head += [f"Vehicle: {vr.get('rule')} {vr.get('value')}", ""]
            head += [self._active_rule(), ""]
            self.write(ctx.path("drug", dr), render_note(ctx, head, groups, xr))
            self.count("drug_notes")

    def _active_rule(self) -> str:
        """The rule of n_doses_active and lowest_active_dose_index (VAULT-125): the FileSpec definitions and the
        parameter in force (tables/info.json parameters)."""
        if not hasattr(self, "_active_txt"):
            try:
                sp = schema.spec("tables/drugs.parquet")
                defs = {c.name: c.definition for c in sp.columns}
            except Exception:  # noqa: BLE001 - tables not converted in this version
                defs = {}
            par = S._info(self.out, "tables").get("parameters") or {}
            mag = par.get("MIN_ACTIVE_GENES")
            self._active_txt = ("n_doses_active: " + defs.get("n_doses_active", "not declared") +
                                "; lowest_active_dose_index: " + defs.get("lowest_active_dose_index", "not declared") +
                                f"; MIN_ACTIVE_GENES = {'not recorded' if mag is None else _cell(mag)} "
                                "(tables/info.json parameters)")
        return self._active_txt

    def _xref_list_scores(self, ctx, dds) -> list:
        """Cross-reference block (VAULT-126): the xref/effects/module_drugdoses.parquet rows of the drug's doses (the
        published S / G2M lists and, with --with-suite-lists, the suite lists), with the list names of
        xref/effects/modules.parquet."""
        rel = "xref/effects/module_drugdoses.parquet"
        title = "Cross-reference: scores of the published lists at the doses"
        if not _exists(self.out, rel):
            return [S._absent(title, "", "xref not run", xref=True)]
        if not hasattr(self, "_mdd"):
            t = xref_registry.read(self.out, rel, CONSUMER)
            names = xref_registry.read(self.out, "xref/effects/modules.parquet", CONSUMER,
                                       ["module_x", "list_name", "list_kind", "source"]) \
                if _exists(self.out, "xref/effects/modules.parquet") else None
            if names is not None:
                t = t.merge(names, on="module_x", how="left")
            self._mdd = t.sort_values(["dd", "module_x"], kind="stable").reset_index(drop=True)
        t = self._mdd
        sub = t[t["dd"].astype(np.int64).isin(list(dds))]
        cols = [c for c in ("dd", "module_x", "list_name", "list_kind", "source", "DD_z", "DD_z_unscaled", "DD_lfc",
                            "DD_lfc_W0", "DD_log10_qup", "DD_log10_qdn") if c in sub.columns]
        ids = frozenset(i for v in sub.get("flag_ids", pd.Series(dtype=object)).fillna("").astype(str)
                        for i in v.split(";") if i)
        rows = sub[cols].reset_index(drop=True)
        return [S.Section(title=title, rows=rows, k=len(rows), n_total=len(rows), path=rel, flag_ids=ids, xref=True)]

    def _drug_xref(self, dr) -> dict:
        rel = "xref/crossref/drugs.parquet"
        if not _exists(self.out, rel):
            return {}
        if not hasattr(self, "_xdrugs"):
            self._xdrugs = xref_registry.read(self.out, rel, CONSUMER, ["drug_rank", "moa-fine", "targets",
                                                                       "salt_words_removed", "chembl_parent"])
        t = self._xdrugs
        row = t[t["drug_rank"].astype(np.int64) == int(dr)]
        if not len(row):
            return {}
        return {c: (None if pd.isna(row[c].iloc[0]) else str(row[c].iloc[0]))
                for c in ("moa-fine", "targets", "salt_words_removed", "chembl_parent")}

    # ------------------------------------------------------------------ line notes (3.2)
    def line_notes(self, ctx):
        n = self.n
        for i, ln in enumerate(ctx.lines["line"].astype(int).tolist()):
            secs = []
            for sid, fn, title in (("L1", S._l1, "Line"), ("L2", S._l2, "Tokens by spec, descending"),
                                   ("L3", S._l3, "Tokens by spec, ascending"),
                                   ("L4", S._l4, "Drug-doses by abundance_z ascending, then dd"),
                                   ("L5", S._l5, "Drug-doses by sel_z descending, then dd"),
                                   ("L6", S._l6, "Single cells of the line"), ("L7", S._l7, "Components")):
                secs += S._run(sid, fn, self.out, ln, n, title)
            secs.append(S._c(self.out, "line", ln, n))
            xr = []
            xr += S._run("X8", S._xref_absent("X8", "Cross-reference: genotype records", "validate"), self.out, ln, n)
            xr += S._run("X9", S._xref_absent("X9", "Cross-reference: genotype definitions and units of the line",
                                              "validate"), self.out, ln, n)
            xr += S._run("X10L", S._xref_absent("X10L", "Cross-reference: organ groups of the line", "validate"),
                         self.out, ln, n)
            uniq = ctx.lines.loc[:, ~ctx.lines.columns.duplicated()]      # surfaces._lines can repeat a label column
            row = uniq.iloc[i]
            fm = {"line": ln}
            for c in ("cell_line_id", "cell_name", "depmap_id", "n_cells", "reads_total"):
                if c in uniq.columns:
                    v = row[c]
                    fm[c] = None if (v is None or (isinstance(v, float) and v != v)) else v
            fm["tags"] = ["line"]
            title = ctx.titles[("line", ln)]
            head = _frontmatter(fm) + [f"# {title}", f"line {ln}", self.explorer("line", ln), ""]
            self.write(ctx.path("line", ln), render_note(ctx, head, [(None, secs)], xr))
            self.count("line_notes")

    # ------------------------------------------------------------------ plate notes (3.2)
    def plate_notes(self, ctx):
        out = self.out
        if not _exists(out, "tables/wells.parquet"):
            self.inputs_absent.add("tables")
            return
        wells = read_checked(out, "tables/wells.parquet", (
            "w", "sample", "plate", "slot", "slot_row", "slot_col", "dd", "drug_rank", "is_vehicle", "reads_total",
            "umi_total", "n_cells", "flag_ids")).sort_values("w", kind="stable").reset_index(drop=True)
        pcols = ("plate", "plate_label", "reads_total", "data_digest", "plate_rank_tie_group", "plate_rank_tie_size",
                 "n_wells", "n_vehicle_wells", "n_dd", "n_drugs", "median_cells_per_well", "n_dose_groups",
                 "plate_factor_max", "flag_ids")
        vcols = ("vp", "plate", "conc", "dose", "factor", "factor_raw", "n_drug_wells", "n_peer_groups",
                 "vp_plate_tied", "flag_ids")
        plates = read_checked(out, "tables/plates.parquet", pcols) if _exists(out, "tables/plates.parquet") else None
        vps = (read_checked(out, "tables/plate_dose_groups.parquet", vcols)
               if _exists(out, "tables/plate_dose_groups.parquet") else None)
        have_w = _exists(out, "atlas/effects/W2.npy") and _exists(out, "atlas/effects/W1.npy")
        vr = S._vehicle_record(out)
        for p in ctx.plates["plate"].astype(int).tolist():
            pw = wells[wells["plate"].astype(int) == p].reset_index(drop=True)
            lines = _frontmatter({"plate": p, "n_wells": len(pw), "tags": ["plate"]})
            title = ctx.titles[("plate", p)]
            lines += [f"# {title}", f"plate {p}", ""]
            if vr.get("rule"):
                lines += [f"Vehicle: {vr.get('rule')} {vr.get('value')}", ""]
            ids = set()
            if plates is not None:
                prow = plates[plates["plate"].astype(int) == p]
                prow = prow[[c for c in pcols if c in prow.columns]]
                sec = S.Section(title="Plate", rows=prow.reset_index(drop=True), k=len(prow), n_total=len(prow),
                                path="tables/plates.parquet")
                ctx.flags.column(sec, ("plate",))
                lines += section_lines(ctx, sec, link=False)
                ids |= set(sec.flag_ids)
            # grid of slots (VAULT-108): the dd of the well in each slot, (v) for a vehicle well; wells without a
            # slot and slots with two wells are listed under the grid
            grid = {}
            noslot = []
            for r in pw.itertuples(index=False):
                s = getattr(r, "slot", None)
                if s is None or (isinstance(s, float) and s != s) or int(s) < 0 or int(s) >= SLOT_ROWS * SLOT_COLS:
                    noslot.append(int(r.w))
                    continue
                grid.setdefault(int(s), []).append(r)
            lines += ["## Slots, by slot (rows A-H, columns 1-12): dd of the well, (v) vehicle well", ""]
            lines.append("| row | " + " | ".join(str(c + 1) for c in range(SLOT_COLS)) + " |")
            lines.append("|---|" + "|".join("---" for _ in range(SLOT_COLS)) + "|")
            for ri in range(SLOT_ROWS):
                cells = []
                for ci in range(SLOT_COLS):
                    rs = grid.get(ri * SLOT_COLS + ci, [])
                    txt = []
                    for r in rs:
                        d = getattr(r, "dd", None)
                        dtxt = f"dd {int(d)}" if d is not None and d == d and int(d) >= 0 else "no dd"
                        if bool(getattr(r, "is_vehicle", False)):
                            dtxt += " (v)"
                        txt.append(dtxt)
                    cells.append("; ".join(txt))
                lines.append(f"| {ROW_LETTERS[ri]} | " + " | ".join(cells) + " |")
            multi = sorted(s for s, rs in grid.items() if len(rs) > 1)
            lines += ["", f"Slots holding two or more wells: {len(multi)}"
                      + (" (" + ", ".join(f"slot {s}: {len(grid[s])} wells" for s in multi) + ")" if multi else ""),
                      f"Wells without a slot: {len(noslot)}" + (" (w " + ", ".join(map(str, noslot)) + ")"
                                                                  if noslot else ""), ""]
            # wells
            t = pw.copy()
            if "dd" in t.columns:
                t.insert(list(t.columns).index("dd") + 1, "drug",
                         [ctx.dd_drug_label[int(d)] if d == d and 0 <= int(d) < ctx.D else "" for d in t["dd"]])
                t.insert(list(t.columns).index("drug") + 1, "dose",
                         [ctx.dd_dose_label[int(d)] if d == d and 0 <= int(d) < ctx.D else "" for d in t["dd"]])
            if have_w and len(t):
                w2, w1 = self._plate_medians(t["w"].to_numpy(dtype=np.int64))
                t["W2_median_over_genes"] = w2
                t["W1_median_over_genes"] = w1
            t = t.drop(columns=[c for c in ("plate", "drug_rank") if c in t.columns])
            sec = S.Section(title="Wells, by w", rows=t, k=len(t), n_total=len(t), path="tables/wells.parquet",
                            note="W2_median_over_genes / W1_median_over_genes: median over the gene tokens of the "
                                 "well's row of atlas/effects/W2.npy (corrected) and W1.npy (its uncorrected twin)")
            ctx.flags.column(sec, ("w",))
            lines += section_lines(ctx, sec)
            ids |= set(sec.flag_ids)
            if vps is not None:
                g = vps[vps["plate"].astype(int) == p]
                g = g[[c for c in ("vp", "conc", "dose", "factor", "factor_raw", "n_drug_wells", "n_peer_groups",
                                   "vp_plate_tied", "flag_ids") if c in g.columns]].sort_values("vp", kind="stable")
                sec = S.Section(title="Plate-dose groups, by vp", rows=g.reset_index(drop=True), k=len(g),
                                n_total=len(g), path="tables/plate_dose_groups.parquet",
                                note="factor: the plate factor of the group; factor_raw: its uncorrected twin")
                ctx.flags.column(sec, ("vp",))
                lines += section_lines(ctx, sec)
                ids |= set(sec.flag_ids)
            lines += ctx.flags.legend(ids) + [""]
            self.write(ctx.path("plate", p), "\n".join(lines).rstrip("\n") + "\n")
            self.count("plate_notes")

    def _plate_medians(self, w):
        """Median over the gene tokens of the W2 and W1 rows of the wells w (one plate's rows read inside open_maps
        and closed before the next plate; VAULT-62, -109)."""
        res = []
        with S.open_maps(self.out, ["atlas/effects/W2.npy", "atlas/effects/W1.npy"]) as maps:
            for rel in ("atlas/effects/W2.npy", "atlas/effects/W1.npy"):
                a = maps[rel]
                ok = (w >= 0) & (w < a.shape[0])
                med = np.full(len(w), np.nan, dtype=np.float64)
                if ok.any():
                    blk = np.array(a[w[ok]], dtype=np.float64)
                    fin = np.isfinite(blk).any(axis=1)
                    vals = np.full(len(blk), np.nan)
                    if fin.any():
                        with np.errstate(invalid="ignore"):
                            vals[fin] = np.nanmedian(blk[fin], axis=1)
                    med[ok] = vals
                    del blk
                nm = f"plate_median_{rel.split('/')[-1][:-4]}"
                self.nan_counts[nm] = self.nan_counts.get(nm, 0) + int(np.isnan(med).sum())
                res.append(med)
        return res

    # ------------------------------------------------------------------ module notes and canvases (3.2)
    def module_notes(self, ctx):
        if ctx.modules is None or ctx.nodes is None:
            return
        out = self.out
        nodes = ctx.nodes
        pooled = S.array_rows(out, "graph/module_pooled_z.npy") if _exists(out, "graph/module_pooled_z.npy") \
            else None
        pooled_u = S.array_rows(out, "graph/module_pooled_z_unscaled.npy") \
            if _exists(out, "graph/module_pooled_z_unscaled.npy") else None
        spread = S.array_rows(out, "graph/module_line_spread.npy") if _exists(out, "graph/module_line_spread.npy") \
            else None
        mcols = ("module", "n_genes", "n_nodes", "n_plus", "n_minus", "mean_cos_within_plus", "mean_cos_within_minus",
                 "mean_cos_between_arms", "arms_opposite", "n_dd_with_value", "flag_ids")
        mods = ctx.modules
        for i, m in enumerate(mods["module"].astype(int).tolist()):
            secs = []
            row = mods.iloc[[i]][[c for c in mcols if c in mods.columns]].reset_index(drop=True)
            sec = S.Section(title=f"Module M{m}", rows=row, k=1, n_total=1, path="graph/modules.parquet",
                            note="Row of graph/modules.parquet")
            ctx.flags.column(sec, ("module",))
            secs.append(sec)
            mem = nodes[nodes["module"].astype(int) == m].reset_index(drop=True)
            arms = sorted(set(int(x) for x in mem["arm_code"].tolist())) if "arm_code" in mem.columns else []
            for arm in arms:
                a = mem[mem["arm_code"].astype(int) == arm].reset_index(drop=True)
                order = np.lexsort((a["col"].to_numpy(), a["member_order"].to_numpy()))
                shown, k, tot = S.cap(order, VAULT_N_MEMBERS)
                rows = a.iloc[shown][[c for c in ("col", "axis_proj", "member_order", "side_code", "flag_ids")
                                      if c in a.columns]].reset_index(drop=True)
                rows.insert(1, "symbol", [ctx.symbol[int(c)] for c in rows["col"]])
                sec = S.Section(title=f"Members with arm_code = {arm}, by member_order, then col", rows=rows,
                                k=k, n_total=tot, path="graph/nodes.parquet",
                                note="Flags: graph/nodes.parquet flag_ids and the ids at (col)")
                secs.append(ctx.flags.column(sec, ("col",)))
            if pooled is not None and i < pooled.shape[0]:
                vec = pooled[i].astype(np.float64)
                un = pooled_u[i] if pooled_u is not None and i < pooled_u.shape[0] else None
                for s in S._pooled_z_sections(out, vec, un, np.arange(len(vec)), "dd", VAULT_N_MOD_DRUGS,
                                              f"Module pooled z of M{m}", "graph/module_pooled_z.npy"):
                    s.rows.insert(2, "drug", [ctx.dd_drug_label[int(d)] for d in s.rows["dd"]])
                    s.rows.insert(3, "dose", [ctx.dd_dose_label[int(d)] for d in s.rows["dd"]])
                    secs.append(ctx.flags.column(s, ("dd",)))
            if spread is not None and i < spread.shape[0]:
                v = spread[i].astype(np.float64)
                df = pd.DataFrame({"line": np.arange(len(v)), "cell_name": ctx.line_name[:len(v)],
                                   "module_line_spread": v})
                secs.append(S._ordered_section(f"Lines, by module_line_spread of M{m} descending, then line", df,
                                               "module_line_spread", "line", True, VAULT_N_LINE_LIST,
                                               "graph/module_line_spread.npy"))
            first = None
            if len(mem):
                o = np.lexsort((mem["col"].to_numpy(), mem["member_order"].to_numpy()))
                first = int(mem["col"].iloc[o[0]])
            xr = []
            if first is not None:
                for sid, title in (("X4", "Cross-reference: lists overlapping module M{m}"),
                                   ("X11", "Cross-reference: arm tokens and lists of module M{m}")):
                    xr += S._run(sid, S._xref_absent(sid, title.format(m=m), "validate"), out, first, self.n)
            fm = {"module": m, "n_genes": row["n_genes"].iloc[0] if "n_genes" in row.columns else None,
                  "tags": ["module"]}
            title = ctx.titles[("module", m)]
            head = _frontmatter(fm) + [f"# {title}", f"module {m}; canvas: [[{title}.canvas]]",
                                       self.explorer("module", m), ""]
            self.write(ctx.path("module", m), render_note(ctx, head, [(None, secs)], xr))
            self.write(f"Modules/{title}.canvas", canvas(ctx, m, mem))
            self.count("module_notes")
            self.count("module_canvases")

    # ------------------------------------------------------------------ indexes (3.2)
    def indexes(self, ctx):
        per = VAULT_NAMES_PER_INDEX
        rows = []
        for c in range(ctx.G):
            rows.append((c, str(ctx.symbol[c]), int(ctx.genes["token_id"].iloc[c]), int(ctx.reads[c])))
        by_col = rows
        by_lab = sorted(rows, key=lambda r: (r[1].casefold(), r[1], r[0]))
        head = "| col | symbol | token_id | note | reads_total |"
        for name, rs, order in (("Genes by col", by_col, "col"), ("Genes A-Z", by_lab, "symbol, then col")):
            nfile = max(1, math.ceil(len(rs) / per))
            for k in range(nfile):
                part = rs[k * per:(k + 1) * per]
                lines = [f"# {name} {k + 1}", f"Gene tokens by {order}: rows {k * per + 1:,} to "
                         f"{k * per + len(part):,} of {len(rs):,} in {nfile} files", "", head, "|---|---|---|---|---|"]
                for c, sym, tok, rt in part:
                    lines.append(f"| {c} | {_cell(sym)} | {tok} | {ctx.link('gene', c)} | {rt} |")
                self.write(f"Indexes/{name} {k + 1}.md", "\n".join(lines) + "\n")
                self.count("index_notes")
        # drugs, lines: by label (look-up order, R7); plates by title; modules by id
        drows = sorted(((str(lab), int(r)) for r, lab in zip(ctx.drugs["drug_rank"], ctx.drugs["drug"].astype(str))),
                       key=lambda t: (t[0].casefold(), t[0], t[1]))
        lines = ["# Drugs", f"Every drug ({len(drows):,}) by label, then drug_rank", "", "| drug | drug_rank | note |",
                 "|---|---|---|"]
        lines += [f"| {_cell(lab)} | {r} | {ctx.link('drug', r)} |" for lab, r in drows]
        self.write("Indexes/Drugs.md", "\n".join(lines) + "\n")
        lrows = sorted(((str(ctx.line_name[i]), int(ln)) for i, ln in enumerate(ctx.lines["line"])),
                       key=lambda t: (t[0].casefold(), t[0], t[1]))
        lines = ["# Cell lines", f"Every line ({len(lrows):,}) by cell_name, then line", "",
                 "| cell_name | line | note |", "|---|---|---|"]
        lines += [f"| {_cell(lab)} | {r} | {ctx.link('line', r)} |" for lab, r in lrows]
        self.write("Indexes/Cell lines.md", "\n".join(lines) + "\n")
        lines = ["# Plates", f"Every plate ({len(ctx.plates):,}) by plate", "", "| plate | plate_label | note |",
                 "|---|---|---|"]
        for p, lab in zip(ctx.plates["plate"].astype(int), ctx.plates["plate_label"].astype(str)):
            lines.append(f"| {p} | {_cell(lab)} | {ctx.link('plate', p)} |")
        self.write("Indexes/Plates.md", "\n".join(lines) + "\n")
        lines = ["# Modules", "Every module of graph/modules.parquet by module", "",
                 "| module | n_genes | n_plus | n_minus | note |", "|---|---|---|---|---|"]
        if ctx.modules is not None:
            for r in ctx.modules.itertuples(index=False):
                lines.append(f"| {int(r.module)} | {_cell(getattr(r, 'n_genes', None))} | "
                             f"{_cell(getattr(r, 'n_plus', None))} | {_cell(getattr(r, 'n_minus', None))} | "
                             f"{ctx.link('module', int(r.module))} |")
        self.write("Indexes/Modules.md", "\n".join(lines) + "\n")
        self.count("index_notes", 4)
        self._xref_indexes(ctx)

    def _xref_indexes(self, ctx):
        rel = "xref/crossref/drugs.parquet"
        lines = ["# Drugs by annotation", ""]
        if _exists(self.out, rel):
            t = xref_registry.read(self.out, rel, CONSUMER, ["drug_rank", "moa-fine"])
            t["moa-fine"] = t["moa-fine"].fillna("").astype(str)
            groups = {}
            for r, v in zip(t["drug_rank"].astype(int), t["moa-fine"]):
                groups.setdefault(v, []).append(int(r))
            lines += [f"Cross-reference: {rel} (moa-fine; {len(groups):,} values, {len(t):,} drugs)",
                      "| Xref moa-fine | Xref drugs (by drug_rank) |", "|---|---|"]
            for v in sorted(groups):
                ds = "; ".join(ctx.link("drug", r) for r in sorted(groups[v]))
                lines.append(f"| {_cell(v) or '(empty)'} | {ds} |")
        else:
            lines.append("0 of 0 rows: xref not run")
        self.write("Indexes/Drugs by annotation.md", "\n".join(lines) + "\n")
        rel = "xref/genotype/lines.parquet"
        lines = ["# Cell lines by organ", ""]
        if _exists(self.out, rel):
            t = xref_registry.read(self.out, rel, CONSUMER)
            if "organ" in t.columns and "line" in t.columns:
                t["organ"] = t["organ"].fillna("").astype(str)
                groups = {}
                for ln, v in zip(t["line"].astype(int), t["organ"]):
                    groups.setdefault(v, []).append(int(ln))
                lines += [f"Cross-reference: {rel} (organ; {len(groups):,} values, {len(t):,} lines)",
                          "| Xref organ | Xref lines (by line) |", "|---|---|"]
                for v in sorted(groups):
                    lines.append(f"| {_cell(v) or '(empty)'} | "
                                 + "; ".join(ctx.link("line", x) for x in sorted(groups[v])) + " |")
            else:
                lines.append(f"0 of 0 rows: {rel} has no organ column")
        else:
            lines.append("0 of 0 rows: the genotype part of xref has not run")
        self.write("Indexes/Cell lines by organ.md", "\n".join(lines) + "\n")
        self.count("index_notes", 2)

    # ------------------------------------------------------------------ Home, How to read (3.2)
    def home(self, ctx):
        out = self.out
        lines = ["# Home", "", "Notes of the run folder (the parent of this vault), generated by stage vault from the "
                 "stage outputs. Indexes: [[Genes by col 1]], [[Genes A-Z 1]], [[Drugs]], [[Cell lines]], [[Plates]], "
                 "[[Modules]], [[Drugs by annotation]], [[Cell lines by organ]]; definitions: [[How to read this "
                 "vault]].", "", "## Note kinds", ""]
        from .schema_parts import vault as part
        for sp in part.FILESPECS:
            lines.append(f"- {sp.path[len(ROOT) + 1:]}: {sp.definition}")
        lines += ["", "## Stages", "", "| stage | version | contract |", "|---|---|---|"]
        opts_lines = []
        vr = None
        for st in common.STAGES:
            stamp = common.read_stamp(out, st)
            if not stamp:
                continue
            lines.append(f"| {st} | {stamp.get('version')} | {stamp.get('contract', '')} |")
            for k, v in sorted((stamp.get("options") or {}).items()):
                if k == "vehicle":
                    continue
                opts_lines.append(f"Option {st} {k}: {json.dumps(v, sort_keys=True, ensure_ascii=False)}")
            if stamp.get("vehicle") and vr is None:
                vr = stamp.get("vehicle")
        lines.append("")
        if vr:
            lines += [f"Vehicle: {vr.get('rule')} {vr.get('value')}", ""]
        lines += ["## Options in force (stage stamps)", ""] + opts_lines + [""]
        g = ctx.genes
        n_reads = int((ctx.reads > 0).sum())
        n_groups = int(((g["gene_key_tie_group"] >= 0) & (g["gene_key_tie_group"] == g["col"])).sum())
        lines += ["## Counts", "", "| unit | count |", "|---|---|",
                  f"| gene tokens (G) | {ctx.G} |", f"| tokens with reads | {n_reads} |",
                  f"| gene_key tie groups of two or more tokens | {n_groups} |",
                  f"| drug-doses (D) | {ctx.D} |", f"| drugs (DR) | {len(ctx.drugs)} |",
                  f"| lines (L) | {len(ctx.lines)} |", f"| plates (P) | {len(ctx.plates)} |"]
        try:
            dims = common.dims_of(out)
            lines.append(f"| wells (N) | {dims.N} |")
        except (KeyError, OSError, ValueError):
            pass
        lines.append(f"| modules | {0 if ctx.modules is None else len(ctx.modules)} |")
        lines += ["", "## Flag tallies by stage (info.json flag_tallies)", ""]
        for st in common.STAGES:
            info = S._info(out, st)
            tal = info.get("flag_tallies") or {}
            if isinstance(tal, dict):
                for fid, v in sorted(tal.items()):
                    pre = "Cross-reference flags tally" if ctx.flags.is_xref(fid) or st in ("reference", "xref") \
                        else "Flags"
                    lines.append(f"{pre}: {st}: {fid}: {json.dumps(v, sort_keys=True)}")
        lines.append("")
        if ctx.modules is not None and "n_genes" in ctx.modules.columns:
            m = ctx.modules
            order = np.lexsort((m["module"].to_numpy(), -m["n_genes"].to_numpy(dtype=np.float64)))
            shown, k, tot = S.cap(order, VAULT_HOME_MODULES)
            lines += ["## Modules, by n_genes descending, then module", common.k_of_n(k, tot, "graph/modules.parquet"),
                      "| module | n_genes | n_plus | n_minus | note |", "|---|---|---|---|---|"]
            for i in shown:
                r = m.iloc[int(i)]
                lines.append(f"| {int(r['module'])} | {_cell(r['n_genes'])} | {_cell(r.get('n_plus'))} | "
                             f"{_cell(r.get('n_minus'))} | {ctx.link('module', int(r['module']))} |")
            lines.append("")
        self.write("Home.md", "\n".join(lines).rstrip("\n") + "\n")

    def how_to(self, ctx):
        lines = ["# How to read this vault", "",
                 "Generated from the schema (FileSpec definitions of the files each section reads), the flag registry "
                 "and the parameters; the same text on every run of this version.", ""]
        vr = S._vehicle_record(self.out)
        if vr.get("rule"):
            lines += [f"Vehicle: {vr.get('rule')} {vr.get('value')}", ""]
        lines += ["## Lists", "", "Each list shows the first n rows of its stated order (a value and its direction, "
                  "NaN last, then the entity key); the line under its title is 'k of N' with the file that holds all N "
                  "rows. Rows equal on the value share a rank (2=). Numbers are printed with "
                  f"{DIGITS} significant digits; q values from the stored log10_q. Flags are ids (column Flags) and "
                  "never add, remove or move a row. Cross-reference blocks (lines starting 'Cross-reference:', columns "
                  "headed Xref) come after the numbers.", ""]
        for kind, secs in HOW_TO_SECTIONS:
            lines += [f"## {kind} notes", ""]
            for title, rel, cols in secs:
                lines += [f"### {title}", f"Source: {rel}", "", "| column | definition |", "|---|---|"]
                try:
                    sp = schema.spec(rel)
                    defs = {c.name: c.definition for c in sp.columns} if sp is not None else {}
                except Exception:  # noqa: BLE001 - a file without a FileSpec in this version
                    defs = {}
                for c in cols:
                    lines.append(f"| {c} | {_cell(defs.get(c, 'not declared in this version'))} |")
                lines.append("")
        lines += ["## Definitions of the stored values the notes show", "", "| file | definition |", "|---|---|"]
        for rel in ("atlas/effects/W1.npy", "atlas/effects/W2.npy", "atlas/effects/DD_lfc.npy",
                    "atlas/effects/DD_z.npy", "atlas/effects/DD_call.npy", "tables/gene_dd.parquet"):
            try:
                sp = schema.spec(rel)
                lines.append(f"| {rel} | {_cell(sp.definition) if sp is not None else 'not declared'} |")
            except Exception:  # noqa: BLE001 - not declared in this version
                lines.append(f"| {rel} | not declared in this version |")
        lines.append("")
        if S._suite_lists(self.out, "xref") if _exists(self.out, "xref/info.json") else False:
            rel = "xref/crossref/suite_drug_classes.parquet"
            lines += ["## suite_list:drug_classes", ""]
            if _exists(self.out, rel):
                t = xref_registry.read(self.out, rel, CONSUMER)
                cls = [c for c in t.columns if c not in ("drug_rank", "flag_ids")]
                lines.append(f"Cross-reference: {rel}: values of {', '.join(cls)}")
                for c in cls:
                    vals = sorted({str(v) for v in t[c].dropna().astype(str)})
                    lines.append(f"Cross-reference: {c}: " + "; ".join(vals))
            else:
                lines.append(f"Cross-reference: {rel} is not in this output")
            lines.append("")
        lines += ["## Computed on display", "",
                  "predicted z = dot(drug-dose vector, gene vector) (embed/drugdose_vectors.npy, "
                  "embed/gene_vectors.npy; float64 sum of the float32 products); difference = z - predicted z.",
                  "W2_median_over_genes, W1_median_over_genes: median over the gene tokens of a well's row of "
                  "atlas/effects/W2.npy and W1.npy.", ""]
        lines += ["## Parameters (display sizes of this stage)", "", "| parameter | value |", "|---|---|"]
        for nm in PARAM_NAMES:
            lines.append(f"| {nm} | {globals()[nm.upper()]} |")
        lines += ["", "## Flags of the registry", ""]
        reg = ctx.flags.reg
        lines += ctx.flags.legend(sorted(reg))
        self.write("How to read this vault.md", "\n".join(lines).rstrip("\n") + "\n")

    def obsidian(self):
        self.write_json(".obsidian/app.json", {"userIgnoreFilters": []})
        self.write_json(".obsidian/graph.json", {"collapse-filter": False, "search": "", "showTags": False,
                                                  "showAttachments": False, "hideUnresolved": False,
                                                  "showOrphans": True})

    def paths_json(self, ctx):
        d = {"generated_by": CONSUMER, "version": VERSION, "root": ROOT, "site_url": self.site or "",
             "gene": {str(c): ctx.path("gene", c) for c in range(ctx.G)},
             "drug": {str(int(r)): ctx.path("drug", int(r)) for r in ctx.drugs["drug_rank"]},
             "dd": {str(d): f"{ctx.path('dd', d)}#Dose dd {d}" for d in range(ctx.D)},
             "line": {str(int(x)): ctx.path("line", int(x)) for x in ctx.lines["line"]},
             "plate": {str(int(p)): ctx.path("plate", int(p)) for p in ctx.plates["plate"]},
             "module": {} if ctx.modules is None else
             {str(int(m)): ctx.path("module", int(m)) for m in ctx.modules["module"]}}
        self.write_json(PATHS, d)

    def manifest(self):
        files = [{"path": p, "bytes": b, "sha256": h} for p, (b, h) in sorted(self.written.items())]
        d = {"generated_by": CONSUMER, "version": VERSION, "run_id": S.run_id(self.out), "files": files}
        self.write_json(MANIFEST, d)


# ----------------------------------------------------------------------------- gene notes (3.3; Phase B)
GENE_DD = "tables/gene_dd.parquet"
REF_GENES = "reference/genes.parquet"
LINE_EFFECTS = "tables/line_effects.parquet"
DRUG_LINE_TOP = "tables/drug_line_top.parquet"
RELATIONS = "relations/gene_relations.parquet"
GENE_PAIRS = "xref/crossref/gene_pairs.parquet"
# Shown columns in display order: every corrected value directly followed by its twins (R9, D1; the FileSpec columns
# of role twin; test_vault::twins); a best-over-the-uncorrected-values block (best_*_unscaled_dd, _n_tied, _z) follows
# the block of its corrected best.
G34_COLS = ("lfc", "lfc_W0", "fold", "fold_W0", "z", "z_unscaled", "log10_q_{s}", "log10_q_{s}_unscaled", "call",
            "call_unscaled", "n_lines_{s}", "n_lines_{s}_unscaled", "n_lines_with_value", "lfc_vs_dmso",
            "lfc_vs_dmso_W0", "n_wells", "flag_ids")
G5_COLS = ("baseline_cpm", "expressed", "n_dd_with_value", "n_dd_up", "n_dd_up_unscaled", "n_dd_down",
           "n_dd_down_unscaled", "best_up_dd", "best_up_n_tied", "best_up_lfc", "best_up_lfc_W0", "best_up_z",
           "best_up_z_unscaled", "best_up_unscaled_dd", "best_up_unscaled_n_tied", "best_up_unscaled_z",
           "best_down_dd", "best_down_n_tied", "best_down_lfc", "best_down_lfc_W0", "best_down_z",
           "best_down_z_unscaled", "best_down_unscaled_dd", "best_down_unscaled_n_tied", "best_down_unscaled_z",
           "response_sd", "response_sd_W0", "response_sd_n")
G6_COLS = ("direction", "rank", "rank_n_tied", "dd", "line", "lfc", "lfc_W0", "z", "z_unscaled", "pooled_lfc",
           "pooled_lfc_W0", "pooled_z", "pooled_z_unscaled", "n_cells_passing", "n_cells_passing_unscaled",
           "n_tied_beyond")
G8_COLS = ("rank", "rank_tie_group", "col_b", "cos", "z_gene", "z_ba", "rank_ba", "mutual_rank", "specificity",
           "cos_half1", "cos_half2", "same_sign_halves", "fdr", "half_rule_code", "lines_shared", "lines_jaccard",
           "lineage_p", "of_n", "flag_ids")
G9_COLS = ("module", "n_genes", "n_nodes", "n_plus", "n_minus", "mean_cos_within_plus", "mean_cos_within_minus",
           "mean_cos_between_arms", "arms_opposite", "n_dd_with_value", "flag_ids")
X1_COLS = ("hgnc_symbol", "hgnc_name", "location", "aliases", "prev_symbols", "hgnc_matched_by", "function",
           "function_chars")
X2_COLS = ("same_chrom", "distance_bp", "same_strand", "string_score", "n_shared_sets", "shared_hgnc_group",
           "paralogue_identity_max", "pseudogene_name_rule")
X2_SUITE = ("pseudogene_one_digit_stem", "readthrough_name_rule")
X3_COLS = ("cc_slope_s", "cc_slope_s_W0", "cc_slope_g2m", "cc_slope_g2m_W0", "cc_intercept", "cc_intercept_W0",
           "cc_n_fit", "cc_n_fit_W0", "corr_with_s", "corr_with_s_W0", "corr_with_g2m", "corr_with_g2m_W0",
           "corr_n_wells")
BLOCK = 256
# The columns of the block inputs the gene notes show (their keys first); check_columns requires those the FileSpecs
# declare (R10).
GENE_INPUTS = {GENE_DD: ("col", "dd") + tuple(sorted({x.format(s=s) for x in G34_COLS for s in ("up", "down")})),
               LINE_EFFECTS: ("col", "line") + G5_COLS + ("flag_ids",),
               DRUG_LINE_TOP: ("col",) + G6_COLS,
               RELATIONS: ("col_a",) + G8_COLS}


def _have(out, rel):
    return pq.read_schema(_p(out, rel)).names if _exists(out, rel) else []


def _partner_rows(t: pd.DataFrame, n: int | None) -> pd.DataFrame:
    """The shown partner rows of a token's relations rows: per sign of cos the first n by (rank, col_b)."""
    t = t.sort_values(["rank", "col_b"], kind="stable")
    pos = t["cos"].to_numpy(dtype=np.float64) > 0
    parts = []
    for sel in (pos, ~pos):
        sub = t[sel]
        parts.append(sub.iloc[common.cap_rows(len(sub), n)])
    return pd.concat(parts, ignore_index=True) if parts else t.iloc[:0]


class Rows:
    """The rows of one entity in a block as numpy arrays (column -> array, in the file's column order): the per-note
    path selects and orders with numpy and builds one DataFrame per shown section."""

    def __init__(self, cols: dict, names: list):
        self.c, self.names = cols, list(names)
        self.n = len(next(iter(cols.values()))) if cols else 0

    def __contains__(self, k):
        return k in self.c

    def __getitem__(self, k):
        return self.c[k]

    def take(self, idx):
        return Rows({k: v[idx] for k, v in self.c.items()}, self.names)


def _np_col(series) -> np.ndarray:
    if pd.api.types.is_bool_dtype(series) or pd.api.types.is_numeric_dtype(series):
        try:
            return series.to_numpy()
        except (TypeError, ValueError):
            return series.to_numpy(dtype=object)
    return series.to_numpy(dtype=object)


def _frame(cols: dict, names) -> pd.DataFrame:
    names = [n for n in names if n in cols]
    return pd.DataFrame({n: np.asarray(cols[n], dtype=object) for n in names}, columns=names, dtype=object)


def _row_at(t: pd.DataFrame, col: int) -> pd.DataFrame:
    """The rows of a per-token table with col == col (position col when the table holds one row per token in col
    order, else a filter)."""
    if 0 <= col < len(t) and int(t["col"].iat[col]) == col:
        return t.iloc[col:col + 1]
    return t[t["col"].astype(np.int64) == col]


def _ids_cell(v) -> str:
    return S.flag_cell(v) if isinstance(v, str) else ""


class _Block:
    """The rows of a block per col; get(col) gives the Rows of the col, the empty Rows when the file holds no row of
    it, None when the file is absent."""

    def __init__(self, rows: dict, empty):
        self.rows, self.empty = rows, empty

    def get(self, col):
        return self.rows.get(col, self.empty)


# The registry levels of a shown row by its key columns (R5: the ids set at the row's keys): G6 cells are keyed by
# (dd, line, col), so every level of two or three of these keys; gene pairs and drug-dose pairs in both orientations.
G6_LEVELS = (("dd", "col"), ("dd", "line"), ("line", "col"), ("col", "dd", "line"))
GENE_PAIR_LEVEL = ("col", "gene_b")


class GeneNotes:
    """Phase B (3.5): gene and tie-group notes in col order by row-group blocks of tables/gene_dd_parts.json."""

    def __init__(self, v: Vault, ctx: Ctx):
        self.v, self.ctx, self.out = v, ctx, v.out
        self.module_cache = {}
        self.pooled_cache = {}
        self.x4_cache = {}
        out = self.out
        self.have = {rel: _have(out, rel) for rel in (GENE_DD, LINE_EFFECTS, DRUG_LINE_TOP, RELATIONS)}
        for rel, cols in self.have.items():
            if not cols:
                v.inputs_absent.add(S.stage_of(rel) or rel)
        for rel, cols in GENE_INPUTS.items():          # R10: a declared column the notes show is required
            if self.have[rel]:
                check_columns(out, rel, cols)
        self.ref = None
        if _exists(out, "reference/genes.parquet"):
            have = _have(out, "reference/genes.parquet")
            self.ref = xref_registry.read(out, "reference/genes.parquet", CONSUMER,
                                          ["col", "hgnc_name", "location", "aliases"]
                                          + [c for c in X1_COLS if c in have and c not in ("hgnc_name", "location",
                                                                                           "aliases")]
                                          + (["flag_ids"] if "flag_ids" in have else [])
                                          ).sort_values("col", kind="stable").reset_index(drop=True)
        self.xeff = None
        if _exists(out, "xref/effects/genes.parquet"):
            have = _have(out, "xref/effects/genes.parquet")
            self.xeff = xref_registry.read(out, "xref/effects/genes.parquet", CONSUMER,
                                           ["col"] + [c for c in X3_COLS if c in have]
                                           + (["flag_ids"] if "flag_ids" in have else [])
                                           ).sort_values("col", kind="stable").reset_index(drop=True)
        self.gv = S.array_rows(out, "embed/gene_vectors.npy") if _exists(out, "embed/gene_vectors.npy") else None
        self.dv = S.array_rows(out, "embed/drugdose_vectors.npy") if _exists(out, "embed/drugdose_vectors.npy") \
            else None
        self.dv64 = None if self.dv is None else self.dv.astype(np.float64)
        self.gene_flag_counts = ctx.flags.gene_counts(ctx.G)
        self.x2 = self._x2_rows()
        self.suite_x2 = _exists(out, "xref/crossref/suite_name_rule_gene_pairs.parquet")
        self.embed_params = S._embed_params(out) if _exists(out, "embed/info.json") else ""
        self.rel_info = S._info(out, "relations") if _exists(out, "relations/info.json") else {}
        self.rel_null = S._relations_null(out, self.rel_info) if self.rel_info else ""
        self.tables_info = S._info(out, "tables") if _exists(out, "tables/info.json") else {}
        fl = ctx.flags
        base = pd.DataFrame({"col": np.arange(ctx.G, dtype=np.int64)})
        t = base.copy()
        t["flag_ids"] = ctx.tgenes["flag_ids"].to_numpy() if ctx.tgenes is not None and "flag_ids" in ctx.tgenes \
            else ""
        self.tok_ids = fl.with_ids(t, ("col",))["flag_ids"].to_numpy(dtype=object)
        t = base.copy()
        t["flag_ids"] = ctx.embed_genes["flag_ids"].to_numpy() if ctx.embed_genes is not None and \
            "flag_ids" in ctx.embed_genes else ""
        self.g7_ids = fl.with_ids(t, ("col",))["flag_ids"].to_numpy(dtype=object)

    # -- X2: the gene_pairs rows of every shown partner pair, read once (one pass over relations, one over pairs)
    def _x2_rows(self):
        out = self.out
        if not self.have[RELATIONS] or not _exists(out, GENE_PAIRS):
            return None
        pf = pq.ParquetFile(_p(out, RELATIONS))
        want = []
        try:
            for rg in range(pf.metadata.num_row_groups):
                t = pf.read_row_group(rg, columns=["col_a", "col_b", "rank", "cos"]).to_pandas()
                t = t.sort_values(["col_a", "rank", "col_b"], kind="stable")
                t["_s"] = _sign_code(t["cos"].to_numpy(dtype=np.float64))
                k = t.groupby(["col_a", "_s"], sort=False).cumcount().to_numpy()
                t = t[k < VAULT_N_PARTNERS]
                a, b = t["col_a"].to_numpy(np.int64), t["col_b"].to_numpy(np.int64)
                want.append(_composite([np.minimum(a, b), np.maximum(a, b)]))
                del t
        finally:
            del pf
        keyset = np.unique(np.concatenate(want)) if want else np.zeros(0, np.int64)
        have = _have(out, GENE_PAIRS)
        cols = ["col_lo", "col_hi"] + [c for c in X2_COLS if c in have]
        xref_registry.covering_use(CONSUMER, GENE_PAIRS) or self._unregistered(GENE_PAIRS)
        pf = pq.ParquetFile(_p(out, GENE_PAIRS))
        got = []
        try:
            for rg in range(pf.metadata.num_row_groups):
                kk = pf.read_row_group(rg, columns=["col_lo", "col_hi"])
                k = _composite([kk.column(0).to_numpy().astype(np.int64), kk.column(1).to_numpy().astype(np.int64)])
                m = np.isin(k, keyset)
                if m.any():
                    t = pf.read_row_group(rg, columns=cols).to_pandas()[m]
                    got.append(t)
                del kk, k, m
        finally:
            del pf
        df = pd.concat(got, ignore_index=True) if got else pd.DataFrame(columns=cols)
        if _exists(out, "xref/crossref/suite_name_rule_gene_pairs.parquet"):
            st = xref_registry.read(out, "xref/crossref/suite_name_rule_gene_pairs.parquet", CONSUMER)
            keep = [c for c in ("col_lo", "col_hi") + X2_SUITE + ("flag_ids",) if c in st.columns]
            df = df.merge(st[keep].rename(columns={"flag_ids": "_suite_ids"}), on=["col_lo", "col_hi"], how="left")
        df["_k"] = _composite([df["col_lo"].to_numpy(np.int64), df["col_hi"].to_numpy(np.int64)])
        return df.sort_values("_k", kind="stable").reset_index(drop=True)

    @staticmethod
    def _unregistered(rel):
        raise xref_registry.UnregisteredRead(f"{CONSUMER} registered no XrefUse covering {rel}")

    def run(self):
        ctx = self.ctx
        pp = common.parts_path(_p(self.out, GENE_DD))
        parts = S.read_json_strict(pp) if self.have[GENE_DD] and os.path.exists(pp) else None
        if parts and parts.get("row_groups"):
            ranges = [(int(g["key_lo"]), int(g["key_hi"])) for g in parts["row_groups"]]
        else:
            ranges = [(s, min(ctx.G, s + BLOCK) - 1) for s in range(0, ctx.G, BLOCK)]
        done = set()
        for c0, c1 in ranges:
            self.block(c0, c1)
            done.update(range(c0, c1 + 1))
        rest = [c for c in range(ctx.G) if c not in done]
        for s in range(0, len(rest), BLOCK):
            blk = rest[s:s + BLOCK]
            self.block(min(blk), max(blk), only=set(blk))

    def _rows(self, rel, cols, c0, c1, key="col"):
        have = self.have.get(rel) or []
        if not have:
            return None
        use = [key] + [c for c in cols if c in have and c != key]
        parts = common.parts_path(_p(self.out, rel))
        if os.path.exists(parts):
            t = common.read_rows(self.out, rel, use, key_range=(c0, c1))
        else:
            t = pd.read_parquet(_p(self.out, rel), columns=use, filters=[(key, ">=", c0), (key, "<=", c1)])
        return t

    @staticmethod
    def _split(t, key, c0, c1):
        """_Block of a block frame: {col: Rows} (one sort and one numpy conversion per block) and the Rows of no row
        with the frame's columns, given to a token the file holds no row of (V-4: '0 of 0 rows: <stage> not run'
        only when the file is absent, R10); a None frame (file absent) gives a _Block that returns None."""
        if t is None:
            return _Block({}, None)
        t = t.sort_values(key, kind="stable").reset_index(drop=True)
        names = list(t.columns)
        arrs = {c: _np_col(t[c]) for c in names}
        kv = arrs[key].astype(np.int64)
        res = {}
        cs = np.unique(kv)
        lo = np.searchsorted(kv, cs, "left")
        hi = np.searchsorted(kv, cs, "right")
        for c, x, y in zip(cs, lo, hi):
            res[int(c)] = Rows({k: v[x:y] for k, v in arrs.items()}, names)
        return _Block(res, Rows({k: v[:0] for k, v in arrs.items()}, names))

    def block(self, c0, c1, only=None):
        ctx = self.ctx
        cols = [c for c in range(c0, c1 + 1) if (only is None or c in only) and
                (ctx.own_note(c) or ctx.group_first(c) == c)]
        if not cols:
            return
        gd_cols = sorted({x.format(s=s) for x in G34_COLS for s in ("up", "down")} | {"dd"})
        fl = ctx.flags
        gd = self._split(fl.with_ids(self._rows(GENE_DD, gd_cols, c0, c1), ("dd", "col")), "col", c0, c1)
        le = self._split(fl.with_ids(self._rows(LINE_EFFECTS, ("line",) + G5_COLS + ("flag_ids",), c0, c1),
                                     ("line", "col")), "col", c0, c1)
        dt = self._rows(DRUG_LINE_TOP, G6_COLS, c0, c1)
        if dt is not None:
            dt = dt.assign(flag_ids="")
            for lev in G6_LEVELS:
                dt = fl.with_ids(dt, lev)
        dt = self._split(dt, "col", c0, c1)
        rel = self._rows(RELATIONS, G8_COLS, c0, c1, key="col_a")
        if rel is not None:
            rel = pair_ids(fl, rel, "col_a", "col_b", GENE_PAIR_LEVEL)
        rl = self._split(rel, "col_a", c0, c1)
        cc = None
        if _exists(self.out, "xref/effects/cc_share.npy"):
            a = xref_registry.read(self.out, "xref/effects/cc_share.npy", CONSUMER)
            S.OPEN_MAPS += 1
            try:
                cc = np.array(a[:, c0:c1 + 1], dtype=np.float64)
            finally:
                common.close_memmap(a)
                del a
                S.OPEN_MAPS -= 1
        self.cmp = self._comparisons(cols)
        for c in cols:
            text = self.note(c, gd.get(c), le.get(c), dt.get(c), rl.get(c),
                             None if cc is None else cc[:, c - c0])
            self.v.write(ctx.path("gene", c), text)
            self.v.count("gene_notes" if ctx.own_note(c) else "tie_group_notes")

    def _comparisons(self, cols) -> dict:
        """{col: comparisons Section} of a block through comparisons_view.dossier_sections when the module offers it
        (request vault--3); {} otherwise (each note then calls dossier_section through surfaces._c; R18)."""
        import importlib
        try:
            CV = importlib.import_module("tahoemap.comparisons_view")
        except ImportError:
            return {}
        fn = getattr(CV, "dossier_sections", None)
        if fn is None or CV.load(self.out) is None:
            return {}
        res = {}
        for c, lines in fn(self.out, "gene", list(cols), self.v.n["comparisons"]).items():
            lines = [str(x) for x in lines]
            k = S.comparisons_lines_count(lines)
            sec = S.Section(title="Comparisons", rows=pd.DataFrame({"line": lines}), k=k, n_total=k, path=None,
                            sid="C")
            sec.source = S.source(self.out, "C")
            res[int(c)] = sec
        return res

    # -- sections of one token
    def _dd_labels(self, df, after="dd", prefix=""):
        if df is None or after not in df.columns or not len(df):
            return df
        pos = list(df.columns).index(after) + 1
        d = pd.to_numeric(df[after], errors="coerce").fillna(-1).astype(np.int64).to_numpy()
        ok = (d >= 0) & (d < self.ctx.D)
        df = df.copy()
        df.insert(pos, prefix + "drug", np.where(ok, self.ctx.dd_drug_label[np.clip(d, 0, None) % max(1, self.ctx.D)],
                                                 ""))
        df.insert(pos + 1, prefix + "dose", np.where(ok, self.ctx.dd_dose_label[np.clip(d, 0, None)
                                                                                 % max(1, self.ctx.D)], ""))
        return df

    def _line_labels(self, df, after="line"):
        if df is None or after not in df.columns or not len(df):
            return df
        pos = list(df.columns).index(after) + 1
        x = pd.to_numeric(df[after], errors="coerce").fillna(-1).astype(np.int64).to_numpy()
        n = len(self.ctx.line_name)
        df = df.copy()
        df.insert(pos, "cell_name", [self.ctx.line_name[i] if 0 <= i < n else "" for i in x])
        return df

    def _gene_labels(self, df, after, name):
        if df is None or after not in df.columns or not len(df):
            return df
        pos = list(df.columns).index(after) + 1
        x = pd.to_numeric(df[after], errors="coerce").fillna(-1).astype(np.int64).to_numpy()
        df = df.copy()
        df.insert(pos, name, [self.ctx.symbol[i] if 0 <= i < self.ctx.G else "" for i in x])
        return df

    def _absent(self, title, sid, stage):
        return S._absent(title, sid, f"{stage} not run")

    def _arrays(self):
        """Per-token columns of the key, tables, embed and graph tables as numpy arrays (indexed by col)."""
        ctx = self.ctx
        if getattr(self, "_arr", None) is None:
            arr = {}
            for src, names in ((ctx.genes, ("col", "token_id", "symbol", "ensembl_id", "reads_total", "data_digest",
                                            "gene_key_tie_group", "gene_key_tie_size")),
                               (ctx.tgenes, ("label", "pooled_cpm", "median_line_cpm", "n_lines_expressing",
                                             "n_dd_with_value")),
                               (ctx.embed_genes, tuple(c for c in (ctx.embed_genes.columns if ctx.embed_genes
                                                                    is not None else ())
                                                       if c not in ("col", "flag_ids"))),
                               (ctx.nodes, ("module", "side_code", "arm_code", "axis_proj", "member_order", "degree",
                                            "x", "y", "xs", "ys"))):
                if src is None:
                    continue
                for c in names:
                    if c in src.columns and c not in arr:
                        arr[c] = _np_col(src[c])
            arr["_embed"] = [c for c in (ctx.embed_genes.columns if ctx.embed_genes is not None else ())
                             if c not in ("col", "flag_ids")]
            arr["_conc"] = ctx.dds["conc"].to_numpy(dtype=np.float64) if "conc" in ctx.dds.columns else None
            self._arr = arr
        return self._arr

    def _link_cols(self, cols: dict) -> dict:
        """Key columns as note links with the key as text (as _linked does for a frame)."""
        ctx = self.ctx
        for c, ent in LINK_COLS.items():
            if c in cols:
                cols[c] = [ctx.link(ent, v, text=common.fmt_num(v))
                           if (v is not None and v == v and v is not pd.NA and str(v) != "") else v
                           for v in list(cols[c])]
        return cols

    def _section(self, title, cols, names, k, n_total, path, note="", n_nan=0, n_tied=0, flags=None, sid=""):
        """A Section from numpy columns: key cells linked, `Flags` from the merged id strings."""
        ids = frozenset()
        if flags is not None:
            cols["Flags"] = [_ids_cell(v) for v in flags]
            ids = frozenset(x for v in flags if isinstance(v, str) and v for x in v.split(";") if x)
            names = list(names) + ["Flags"]
        self._link_cols(cols)
        sec = S.Section(title=title, rows=_frame(cols, names), k=k, n_total=n_total, path=path, n_nan=n_nan,
                        flag_ids=ids, note=note, sid=sid, n_tied=n_tied)
        sec.linked = True
        return sec

    def _labels(self, cols, names, after, ent, prefix=""):
        """Label columns inserted after a key column (dd: drug, dose; line: cell_name; gene: symbol)."""
        ctx = self.ctx
        x = np.asarray(pd.to_numeric(pd.Series(cols[after]), errors="coerce").fillna(-1), dtype=np.int64)
        i = names.index(after) + 1
        if ent == "dd":
            ok = (x >= 0) & (x < ctx.D)
            xi = np.where(ok, x, 0)
            cols[prefix + "drug"] = np.where(ok, ctx.dd_drug_label[xi] if ctx.D else "", "")
            cols[prefix + "dose"] = np.where(ok, ctx.dd_dose_label[xi] if ctx.D else "", "")
            names[i:i] = [prefix + "drug", prefix + "dose"]
        elif ent == "line":
            nl = len(ctx.line_name)
            cols["cell_name"] = [ctx.line_name[j] if 0 <= j < nl else "" for j in x]
            names[i:i] = ["cell_name"]
        else:
            cols[prefix + "symbol"] = [ctx.symbol[j] if 0 <= j < ctx.G else "" for j in x]
            names[i:i] = [prefix + "symbol"]
        return cols, names

    def _ordered(self, title, rows: Rows, value, key, desc, n, path, names, note="", n_total=None, extra=None,
                 flags=True):
        """The first n rows by value (NaN last, then key), with the rank column '#' (R4; as
        surfaces._ordered_section)."""
        vals = np.asarray(value, dtype=np.float64)
        order, rank, _nn = S.ordered(vals, rows[key], desc)
        n_nan = int(np.isnan(vals).sum())
        shown, k, total = S.cap(order, n)
        sv = vals[order]
        cols = {"#": S._rank_text(rank[:k], sv)[:k] if k else []}
        for c in names:
            if c in rows:
                cols[c] = rows[c][shown]
        for c, v in (extra or {}).items():
            cols[c] = v[shown]
        sec = self._section(title, cols, ["#"] + list(names), k, total if n_total is None else n_total, path,
                            note=note, n_nan=n_nan, n_tied=S._tied_beyond(sv, k),
                            flags=rows["flag_ids"][shown] if flags and "flag_ids" in rows else None)
        sec.shown = shown
        return sec

    def note(self, col, gd, le, dt, rl, cc):
        ctx, n = self.ctx, self.v.n
        tie = not ctx.own_note(col)
        xr = []
        A = self._arrays()
        # G1 token
        names = [c for c in ("col", "token_id", "symbol", "ensembl_id", "reads_total", "data_digest",
                             "gene_key_tie_group", "gene_key_tie_size", "pooled_cpm", "median_line_cpm",
                             "n_lines_expressing", "n_dd_with_value") if c in A]
        g1 = self._section("Token", {c: [A[c][col]] for c in names}, names, 1, 1,
                           "atlas/effects/keys/genes.parquet",
                           note="Keys: atlas/effects/keys/genes.parquet; expression: tables/genes.parquet",
                           flags=[self.tok_ids[col]])
        # G2-G4
        n_up = n_down = None
        g34 = []
        if gd is not None:
            z = gd["z"].astype(np.float64)
            call = gd["call"] if "call" in gd else np.zeros(gd.n)
            cu = gd["call_unscaled"] if "call_unscaled" in gd else np.zeros(gd.n)
            n_up, n_down = int(np.sum(call == 1)), int(np.sum(call == -1))
            d2 = {"n_dd": gd.n, "n_call_plus": n_up, "n_call_minus": n_down, "n_call_zero": int(np.sum(call == 0)),
                  "n_call_unscaled_plus": int(np.sum(cu == 1)), "n_call_unscaled_minus": int(np.sum(cu == -1)),
                  "n_z_gt_0": int(np.sum(z > 0)), "n_z_lt_0": int(np.sum(z < 0)), "n_z_eq_0": int(np.sum(z == 0)),
                  "n_z_nan": int(np.sum(np.isnan(z)))}
            g2 = S.Section(title="Pooled response counts over every drug-dose", rows=pd.DataFrame([d2]), k=1,
                           n_total=1, path=GENE_DD, note=f"Counts over the rows of col {col} in {GENE_DD}")
            for sign in (+1, -1):
                side = "up" if sign > 0 else "down"
                want = [x.format(s=side) for x in G34_COLS if x.format(s=side) in gd and x != "flag_ids"]
                sub = gd.take(np.flatnonzero((z > 0) if sign > 0 else (z < 0)))
                sub.c["conc"] = (A["_conc"][sub["dd"].astype(np.int64)] if A["_conc"] is not None
                                 else np.full(sub.n, np.nan))
                title = ("Drug-doses with z > 0, by z descending, then dd" if sign > 0
                         else "Drug-doses with z < 0, by z ascending, then dd")
                sec = self._ordered(title, sub, sub["z"], "dd", sign > 0, VAULT_N_DRUGS, GENE_DD,
                                    ["dd", "conc"] + want,
                                    note=f"Values: the rows of col {col} in {GENE_DD}; N = rows with z "
                                         f"{'>' if sign > 0 else '<'} 0; lfc_vs_dmso = lfc + mean plate offset of the "
                                         "vehicle wells (vehicle rule in [[How to read this vault]])")
                raw = sub["dd"][sec.shown].astype(np.int64)
                cols = {c: sec.rows[c].to_numpy(dtype=object) for c in sec.rows.columns}
                cols2, nm = self._labels({"dd": raw}, ["dd"], "dd", "dd")
                names2 = list(sec.rows.columns)
                i = names2.index("dd") + 1
                names2[i:i] = ["drug", "dose"]
                cols["drug"], cols["dose"] = cols2["drug"], cols2["dose"]
                sec.rows = _frame(cols, names2)
                sec.dd_raw = raw
                g34.append(sec)
        else:
            g2 = self._absent("Pooled response counts over every drug-dose", "G2", "tables")
            g34 = [self._absent("Drug-doses with z > 0, by z descending, then dd", "G3", "tables"),
                   self._absent("Drug-doses with z < 0, by z ascending, then dd", "G4", "tables")]
        # G5
        if le is not None:
            names5 = [c for c in le.names if c not in ("col", "flag_ids")]
            v = le["n_dd_up"].astype(np.float64) + le["n_dd_down"].astype(np.float64)
            g5 = self._ordered("Lines, by n_dd_up + n_dd_down descending, then line", le, v, "line", True,
                               VAULT_N_LINE_LIST, LINE_EFFECTS, names5, note=self._line_cut_note())
            raw = le["line"][g5.shown].astype(np.int64)
            cols = {c: g5.rows[c].to_numpy(dtype=object) for c in g5.rows.columns}
            lab, _nm = self._labels({"line": raw}, ["line"], "line", "line")
            names2 = list(g5.rows.columns)
            i = names2.index("line") + 1
            names2[i:i] = ["cell_name"]
            cols["cell_name"] = lab["cell_name"]
            g5.rows = _frame(cols, names2)
        else:
            g5 = self._absent("Lines, by n_dd_up + n_dd_down descending, then line", "G5", "tables")
        # G6
        g6_all = None
        if dt is not None:
            d_ = np.asarray([0 if str(x) == "up" else 1 for x in dt["direction"]], dtype=np.int64)
            order = np.lexsort((dt["line"], dt["dd"], dt["rank"], d_))
            t = dt.take(order)
            names6 = [c for c in t.names if c not in ("col", "flag_ids")]
            cols = {c: t[c] for c in names6}
            cols, names6 = self._labels(cols, names6, "dd", "dd")
            cols, names6 = self._labels(cols, names6, "line", "line")
            shown, k, tot = S.cap(np.arange(t.n), VAULT_N_LINE_LIST)
            raw = {c: np.asarray(cols[c], dtype=object) for c in names6}
            ids6 = np.asarray(t["flag_ids"], dtype=object) if "flag_ids" in t else np.full(t.n, "", dtype=object)
            g6 = self._section("Single (drug-dose, line) cells, direction up then down, by stored rank",
                               {c: raw[c][shown] for c in names6}, names6, k, tot, DRUG_LINE_TOP,
                               note=f"N = rows of col {col} in {DRUG_LINE_TOP} (rows stored per direction: tables "
                                    "parameter TOP_CELLS); all per-line values: tensor/DDL_z.npy; Flags: the ids at "
                                    "(dd, col), (dd, line), (line, col) and (col, dd, line)",
                               flags=ids6[shown])
            g6_all = (raw, names6, t.n, ids6)
        else:
            g6 = self._absent("Single (drug-dose, line) cells, direction up then down, by stored rank", "G6",
                              "tables")
        # G7
        names7 = ["col"] + [c for c in A["_embed"] if c in A]
        module = arm = None
        if ctx.nodes is not None:
            names7 += [c for c in ("module", "side_code", "arm_code", "axis_proj", "member_order", "degree", "x", "y",
                                   "xs", "ys") if c in A]
            mv = A["module"][col] if "module" in A else np.nan
            av = A["arm_code"][col] if "arm_code" in A else np.nan
            module = int(mv) if mv == mv else None
            arm = int(av) if av == av else None
        row7 = {c: [A[c][col]] for c in names7}
        nan_xy = [c for c in ("x", "y", "xs", "ys") if c in row7 and pd.isna(row7[c][0])]
        note7 = "Sources: embed/genes.parquet; graph/nodes.parquet" + (f"; fit-set rule: {self.embed_params}"
                                                                     if self.embed_params else "")
        if nan_xy:
            note7 += f"; x, y: no value ({len(nan_xy)} of 4 coordinates NaN)"
        g7 = self._section("Vector space", row7, names7, 1, 1, "embed/genes.parquet", note=note7,
                           flags=[self.g7_ids[col]])
        # prediction (3.3.1)
        pred_secs = self._prediction(col, gd)
        # G8
        shown_partners = []
        g8 = []
        glance_partners = None
        if rl is not None:
            order = np.lexsort((rl["col_b"], rl["rank"]))
            t = rl.take(order)
            of_n = int(t["of_n"][0]) if "of_n" in t and t.n else 0
            sc = _sign_code(t["cos"].astype(np.float64))
            names8 = [c for c in t.names if c not in ("col_a", "of_n", "flag_ids")]
            for sign, nm in ((1, "cos > 0"), (-1, "cos < 0"), (0, "cos = 0 or NaN")):
                if sign == 0 and not (sc == 0).any():
                    continue
                sub = t.take(np.flatnonzero(sc == sign))
                shown, k, tot = S.cap(np.arange(sub.n), VAULT_N_PARTNERS)
                cols = {c: sub[c][shown] for c in names8}
                cols, nm8 = self._labels(cols, list(names8), "col_b", "gene", prefix="b_")
                shown_partners += [int(x) for x in sub["col_b"][shown]]
                g8.append(self._section(f"Partners with {nm}, by relations rank (abs_cos descending, col_b)", cols,
                                        nm8, k, tot, RELATIONS,
                                        note=f"N = rows of col {col} in {RELATIONS} with {nm}" +
                                             (f"; of_n = {of_n} other tokens with a vector" if t.n else "") +
                                             "; Flags: relations flag_ids and the ids at (col, gene_b) in both "
                                             "orientations; " + self.rel_null,
                                        flags=sub["flag_ids"][shown] if "flag_ids" in sub else None))
            glance_partners = t
        else:
            g8 = [self._absent("Partners, by relations rank (abs_cos descending, col_b)", "G8", "relations")]
        # G9, G10
        g9 = self._module_sections(module, arm)
        g10 = self._pooled_sections(module)
        # C
        c = self.cmp.get(col) if getattr(self, "cmp", None) else None
        c = c if c is not None else S._c(self.out, "gene", col, n)
        # X1-X4 (a tie-group note: the rows of every member, with the group column)
        members = [col] if not tie else [int(x) for x in np.flatnonzero(ctx.tie_group == ctx.tie_group[col])]
        xr.append(self._x1(members))
        xr.append(self._x2(members, shown_partners))
        if self.suite_x2:
            xr.append(self._x2_suite(col, shown_partners))
        xr += self._x3(members, g34, cc)
        xr += self._x4(col, module)
        # frontmatter, At a glance
        sym = str(ctx.symbol[col])
        fm = {"col": col, "token_id": int(A["token_id"][col]), "symbol": sym,
              "label": None if "label" not in A else str(A["label"][col]),
              "ensembl_id": None if "ensembl_id" not in A or pd.isna(A["ensembl_id"][col])
              else str(A["ensembl_id"][col]),
              "reads_total": int(A["reads_total"][col]), "module": module, "arm_code": arm, "n_dd_up": n_up,
              "n_dd_down": n_down,
              "flags": {fid: int(v[col]) for fid, v in sorted(self.gene_flag_counts.items())
                        if v[col] and not ctx.flags.is_xref(fid)},
              "xref_flags": {fid: int(v[col]) for fid, v in sorted(self.gene_flag_counts.items())
                             if v[col] and ctx.flags.is_xref(fid)},
              "xref": self._fm_xref(col), "tags": ["gene"] + ([f"module/M{module}"] if module else [])}
        if tie:
            fl_sum = {fid: int(v[members].sum()) for fid, v in sorted(self.gene_flag_counts.items())
                      if v[members].any()}
            fm = {"col": col, "n_members": len(members), "reads_total": int(A["reads_total"][col]),
                  "module": module, "arm_code": arm, "n_dd_up": n_up, "n_dd_down": n_down,
                  "flags": {k: v for k, v in fl_sum.items() if not ctx.flags.is_xref(k)},
                  "xref_flags": {k: v for k, v in fl_sum.items() if ctx.flags.is_xref(k)}, "tags": fm["tags"]}
        title = ctx.gene_note[col]
        head = _frontmatter(fm) + [f"# {title}", (f"tie group of col {col}" if tie else f"gene token col {col}"),
                                   self.v.explorer("gene", col), ""]
        glance = self._glance(g2, g34, glance_partners, module, g6_all, col)
        groups = ([("## Tie group", [self._tie_members(col)])] if tie else []) + \
            [("## At a glance", glance), (None, ([] if tie else [g1]) + [g2] + g34 + [g5, g6, g7] + pred_secs + g8 + g9
                                             + g10 + [c])]
        return render_note(ctx, head, groups, xr)

    def _line_cut_note(self):
        info = self.tables_info
        cut = info.get("line_z_threshold")
        txt = "per-line cut: " + (f"line_z_threshold = {_cell(cut)} (tables/info.json)" if cut is not None
                                  else "not recorded")
        ch = info.get("line_z_expected_chance")
        if ch is not None:
            txt += f"; line_z_expected_chance = {json.dumps(ch, sort_keys=True)} (tables/info.json)"
        return txt

    def _tie_members(self, col):
        ctx = self.ctx
        g = int(ctx.tie_group[col])
        mem = np.flatnonzero(ctx.tie_group == g)
        df = ctx.genes.iloc[mem][[c for c in ("col", "token_id", "symbol", "ensembl_id", "reads_total", "data_digest",
                                              "gene_key_tie_group") if c in ctx.genes.columns]].reset_index(drop=True)
        if ctx.tgenes is not None:
            for c in ("pooled_cpm", "median_line_cpm", "n_lines_expressing", "n_dd_with_value"):
                if c in ctx.tgenes.columns:
                    df[c] = ctx.tgenes[c].iloc[mem].to_numpy()
        df["flag_ids"] = self.tok_ids[mem]
        sec = S.Section(title=f"Members of tie group {g}: {len(mem)} tokens with equal reads_total and data_digest, "
                              "by col", rows=df, k=len(df), n_total=len(df), path="atlas/effects/keys/genes.parquet",
                        note=f"The sections below are those of col {col}, the first member; every member has the same "
                             "counts in every profile")
        ctx.flags.column(sec, None)
        return sec

    def _glance(self, g2, g34, partners, module, g6_all, col):
        """At a glance (3.3 item 2; numbers only): G2 counts, the first VAULT_N_GLANCE rows of G3 and G4 and of the
        partners, the module link, the first VAULT_N_SINGLE single cells."""
        ctx = self.ctx
        res = []
        if not g2.absent:
            res.append(S.Section(title="Counts over every drug-dose", rows=g2.rows, k=1, n_total=1, path=GENE_DD))
        for sec in g34:
            if sec.absent:
                res.append(sec)
                continue
            keep = [c for c in ("#", "dd", "drug", "dose", "z", "z_unscaled", "lfc", "lfc_W0", "Flags")
                    if c in sec.rows.columns]
            m = min(VAULT_N_GLANCE, len(sec.rows))
            rows = _frame({c: sec.rows[c].to_numpy(dtype=object)[:m] for c in keep}, keep)
            s2 = S.Section(title=f"{sec.title.split(',')[0]}: first {m} (section [[#{sec.title}]])", rows=rows, k=m,
                           n_total=sec.n_total, path=sec.path, n_nan=sec.n_nan, flag_ids=sec.flag_ids)
            s2.linked = True
            res.append(s2)
        if partners is not None:
            m = min(VAULT_N_GLANCE, partners.n)
            cols = {c: partners[c][:m] for c in ("rank", "col_b", "cos")}
            cols, nm = self._labels(cols, ["rank", "col_b", "cos"], "col_b", "gene", prefix="b_")
            res.append(self._section("Partners by relations rank: first rows", cols, nm, m, partners.n, RELATIONS,
                                     flags=partners["flag_ids"][:m] if "flag_ids" in partners else None))
        if module:
            res.append(f"Module: {ctx.link('module', module)}")
            res.append("")
        elif module is not None:
            res.append("Module: none (graph/nodes.parquet module 0)")
            res.append("")
        if g6_all is not None:
            raw, names6, total, ids6 = g6_all
            keep = [c for c in ("direction", "rank", "dd", "drug", "dose", "line", "cell_name", "z", "z_unscaled")
                    if c in names6]
            shown, k, tot = S.cap(np.arange(total), VAULT_N_SINGLE)
            res.append(self._section("Single cells by stored rank: first rows", {c: raw[c][shown] for c in keep},
                                     keep, k, tot, DRUG_LINE_TOP, flags=ids6[shown]))
        return res

    def _prediction(self, col, gd):
        """Predicted z (3.3.1): pred[dd] = drugdose_vectors[dd] . gene_vectors[col] (float64 sum of the float32
        products); first VAULT_N_PRED by pred descending and ascending, then dd; observed z and the difference."""
        if self.gv is None or self.dv is None or col >= self.gv.shape[0]:
            return [S._absent("Predicted z", "", "embed not run")]
        g = self.gv[col].astype(np.float64)
        with np.errstate(invalid="ignore"):
            pred = self.dv64 @ g
        nn = int(np.isnan(pred).sum())
        self.v.nan_counts["predicted_z"] = self.v.nan_counts.get("predicted_z", 0) + nn
        D = self.ctx.D
        z = np.full(D, np.nan)
        zu = np.full(D, np.nan)
        ids = np.full(D, None, dtype=object)
        if gd is not None:
            d = gd["dd"].astype(np.int64)
            ok = (d >= 0) & (d < D)
            z[d[ok]] = gd["z"].astype(np.float64)[ok]
            if "z_unscaled" in gd:
                zu[d[ok]] = gd["z_unscaled"].astype(np.float64)[ok]
            if "flag_ids" in gd:
                ids[d[ok]] = gd["flag_ids"][ok]
        miss = np.flatnonzero(np.equal(ids, None))
        if len(miss):       # drug-doses without a gene_dd row of the token: the registry ids at (dd, col)
            t = self.ctx.flags.with_ids(pd.DataFrame({"dd": miss, "col": col, "flag_ids": ""}), ("dd", "col"))
            ids[miss] = t["flag_ids"].to_numpy(dtype=object)
        with np.errstate(invalid="ignore"):
            diff = z - pred
        names = ["dd", "predicted_z", "z", "z_unscaled", "z_minus_predicted_z"]
        rows = Rows({"dd": np.arange(D), "predicted_z": pred, "z": z, "z_unscaled": zu, "z_minus_predicted_z": diff,
                     "flag_ids": ids}, names + ["flag_ids"])
        res = []
        for desc in (True, False):
            sec = self._ordered(f"Predicted z = dot(drug-dose vector, gene vector) (embed), "
                                f"{'descending' if desc else 'ascending'}, then dd", rows, pred, "dd", desc,
                                VAULT_N_PRED, "embed/drugdose_vectors.npy", names,
                                note=f"Vectors: embed/drugdose_vectors.npy and embed/gene_vectors.npy; z, z_unscaled "
                                     f"and Flags (the ids at (dd, col)): {GENE_DD}",
                                n_total=D)
            raw = sec.shown
            cols = {c: sec.rows[c].to_numpy(dtype=object) for c in sec.rows.columns}
            lab, _nm = self._labels({"dd": raw}, ["dd"], "dd", "dd")
            shown_names = list(sec.rows.columns)
            i = shown_names.index("dd") + 1
            shown_names[i:i] = ["drug", "dose"]
            cols["drug"], cols["dose"] = lab["drug"], lab["dose"]
            sec.rows = _frame(cols, shown_names)
            res.append(sec)
        return res

    def _module_sections(self, module, arm):
        if module is None:
            return [S._absent("Module", "G9", "graph not run")]
        if module == 0:
            return [S._absent("Module M0", "G9", "module 0 (no community of the graph's smallest module size)")]
        k = (module, arm)
        if k not in self.module_cache:
            ctx = self.ctx
            secs = []
            m = ctx.modules
            row = m[m["module"].astype(int) == module]
            row = row[[c for c in G9_COLS if c in row.columns]].reset_index(drop=True)
            sec = S.Section(title=f"Module M{module}", rows=row, k=len(row), n_total=len(row),
                            path="graph/modules.parquet", note="Row of graph/modules.parquet")
            ctx.flags.column(sec, ("module",))
            secs.append(sec)
            nd = ctx.nodes
            mem = nd[(nd["module"].astype(int) == module) & (nd["arm_code"].astype(int) == arm)].reset_index(drop=True)
            order = np.lexsort((mem["col"].to_numpy(), mem["member_order"].to_numpy()))
            shown, kk, tot = S.cap(order, VAULT_N_MEMBERS)
            rows = mem.iloc[shown][[c for c in ("col", "axis_proj", "member_order", "flag_ids")
                                    if c in mem.columns]].reset_index(drop=True)
            rows = self._gene_labels(rows, "col", "symbol")
            sec = S.Section(title=f"Members of M{module} with arm_code = {arm}, by member_order, then col",
                            rows=rows, k=kk, n_total=tot, path="graph/nodes.parquet",
                            note="N = members of the arm; Flags: graph/nodes.parquet flag_ids and the ids at (col)")
            secs.append(ctx.flags.column(sec, ("col",)))
            self.module_cache[k] = secs
        return self.module_cache[k]

    def _pooled_sections(self, module):
        if not module:
            return []
        if module not in self.pooled_cache:
            ctx = self.ctx
            rel = "graph/module_pooled_z.npy"
            if not _exists(self.out, rel) or ctx.modules is None:
                self.pooled_cache[module] = [S._absent("Module pooled z", "G10", "graph not run")]
            else:
                ids = ctx.modules["module"].astype(int).tolist()
                r = ids.index(module) if module in ids else None
                if r is None:
                    self.pooled_cache[module] = [S._absent("Module pooled z", "G10",
                                                           f"graph/modules.parquet has no row of M{module}")]
                else:
                    vec = S.array_rows(self.out, rel, rows=r).astype(np.float64)
                    un = S.array_rows(self.out, "graph/module_pooled_z_unscaled.npy", rows=r) \
                        if _exists(self.out, "graph/module_pooled_z_unscaled.npy") else None
                    secs = S._pooled_z_sections(self.out, vec, un, np.arange(len(vec)), "dd", VAULT_N_MOD_DRUGS,
                                                f"Module pooled z of M{module}", rel)
                    for s in secs:
                        s.rows = self._dd_labels(s.rows)
                        ctx.flags.column(s, ("dd",))
                    self.pooled_cache[module] = secs
        return self.pooled_cache[module]

    def _fm_xref(self, col):
        if self.ref is None:
            return {}
        r = self.ref.iloc[col] if col < len(self.ref) and int(self.ref["col"].iloc[col]) == col else None
        if r is None:
            return {}
        return {k: (None if pd.isna(r.get(k)) else str(r.get(k))) for k in ("hgnc_name", "location", "aliases")
                if k in self.ref.columns}

    def _group_cols(self, rows, members):
        """The member col and gene_key_tie_group columns in front of a tie-group note's cross-reference rows."""
        if len(members) > 1:
            rows.insert(0, "gene_key_tie_group", int(self.ctx.tie_group[members[0]]))
        return rows

    def _x1(self, members):
        title = "Cross-reference: identity"
        if self.ref is None:
            return S._absent(title, "X1", "reference not run", xref=True)
        sub = pd.concat([_row_at(self.ref, m) for m in members], ignore_index=True)
        cols = (["col"] if len(members) > 1 else []) + [c for c in X1_COLS if c in sub.columns]
        rows = sub[cols].reset_index(drop=True).copy()
        if "function" in rows.columns and len(rows):
            tot = rows["function_chars"] if "function_chars" in rows.columns else [None] * len(rows)
            rows["function"] = [_text_cut(x, VAULT_MAX_TEXT, t, "column function_full of " + REF_GENES)
                                for x, t in zip(rows["function"], tot)]
        ids = frozenset(i for v in sub.get("flag_ids", pd.Series(dtype=object)).fillna("").astype(str)
                        for i in v.split(";") if i)
        rows = self._group_cols(rows, members)
        return S.Section(title=title, rows=rows, k=len(rows), n_total=len(rows), path="reference/genes.parquet",
                         flag_ids=ids, xref=True, sid="X1")

    def _x2(self, members, partners):
        title = "Cross-reference: the partners of G8"
        if self.x2 is None:
            return S._absent(title, "X2", "xref not run", xref=True)
        p = np.asarray(partners, dtype=np.int64)
        m = np.repeat(np.asarray(members, dtype=np.int64), len(p))
        pp = np.tile(p, len(members))
        keep = pp != m
        m, pp = m[keep], pp[keep]
        k = _composite([np.minimum(m, pp), np.maximum(m, pp)]) if len(pp) else np.zeros(0, np.int64)
        kv = self.x2["_k"].to_numpy()
        at = np.searchsorted(kv, k)
        ok = (at < len(kv))
        ok[ok] = kv[at[ok]] == k[ok]
        cols = [c for c in X2_COLS if c in self.x2.columns]
        rows = self.x2.iloc[at[ok]][cols].reset_index(drop=True)
        rows.insert(0, "col_b", pp[ok])
        if len(members) > 1:
            rows.insert(0, "col", m[ok])
        rows = self._group_cols(rows, members)
        return S.Section(title=title, rows=rows, k=len(rows), n_total=len(pp), path=GENE_PAIRS, xref=True, sid="X2",
                         note=f"{len(rows)} of the {len(pp)} shown partner pairs are rows of {GENE_PAIRS}")

    def _x2_suite(self, col, partners):
        p = np.asarray(partners, dtype=np.int64)
        k = _composite([np.minimum(col, p), np.maximum(col, p)]) if len(p) else np.zeros(0, np.int64)
        kv = self.x2["_k"].to_numpy()
        at = np.searchsorted(kv, k)
        ok = (at < len(kv))
        ok[ok] = kv[at[ok]] == k[ok]
        cols = [c for c in X2_SUITE if c in self.x2.columns]
        rows = self.x2.iloc[at[ok]][cols].reset_index(drop=True).copy()
        for c in cols:
            rows[c] = rows[c].fillna(False).astype(bool)
        rows.insert(0, "col_b", p[ok])
        ids = frozenset(i for v in self.x2.iloc[at[ok]].get("_suite_ids", pd.Series(dtype=object)).fillna("")
                        .astype(str) for i in v.split(";") if i)
        return S.Section(title="suite_list:name_rules", rows=rows, k=len(rows), n_total=len(p),
                         path="xref/crossref/suite_name_rule_gene_pairs.parquet", xref=True, sid="X2",
                         suite="suite_list:name_rules", flag_ids=ids)

    def _x3(self, members, g34, cc):
        title = "Cross-reference: published S / G2M lists and fits"
        if self.xeff is None:
            return [S._absent(title, "X3", "xref not run", xref=True)]
        sub = pd.concat([_row_at(self.xeff, m) for m in members], ignore_index=True)
        ids = frozenset(i for v in sub.get("flag_ids", pd.Series(dtype=object)).fillna("").astype(str)
                        for i in v.split(";") if i)
        rows = sub[(["col"] if len(members) > 1 else []) + [c for c in X3_COLS if c in sub.columns]]
        rows = self._group_cols(rows.reset_index(drop=True), members)
        first = S.Section(title=title, rows=rows, k=len(rows), n_total=len(rows), path="xref/effects/genes.parquet",
                          flag_ids=ids, xref=True, sid="X3")
        dds = []
        for s in g34:
            if not s.absent and getattr(s, "dd_raw", None) is not None:
                dds += [int(x) for x in s.dd_raw]
        dds = list(dict.fromkeys(dds))
        rel = "xref/effects/cc_share.npy"
        if len(members) == 1:
            vals = np.asarray([cc[d] for d in dds], dtype=np.float64) if cc is not None and dds else np.zeros(0)
            rows = pd.DataFrame({"dd": np.asarray(dds[:len(vals)], dtype=np.int64), "cc_share": vals})
        else:
            recs = []
            if dds and _exists(self.out, rel):
                a = xref_registry.read(self.out, rel, CONSUMER)
                S.OPEN_MAPS += 1
                try:
                    blk = np.array(a[np.asarray(dds, dtype=np.int64)][:, members], dtype=np.float64)
                finally:
                    common.close_memmap(a)
                    del a
                    S.OPEN_MAPS -= 1
                for j, m in enumerate(members):
                    for i, d in enumerate(dds):
                        recs.append((int(self.ctx.tie_group[m]), m, d, blk[i, j]))
            rows = pd.DataFrame(recs, columns=["gene_key_tie_group", "col", "dd", "cc_share"])
        second = S.Section(title="Cross-reference: cc_share at the drug-doses shown in the z lists", rows=rows,
                           k=len(rows), n_total=len(rows), path=rel, xref=True, sid="X3")
        return [first, second]

    def _x4(self, col, module):
        if not module:
            return [S._absent("Cross-reference: lists overlapping the module", "X4", "the token is in no module",
                              xref=True)]
        if module not in self.x4_cache:
            self.x4_cache[module] = S._run("X4", S._xref_absent("X4", f"Cross-reference: lists overlapping module "
                                                                      f"M{module}", "validate"), self.out, col,
                                           self.v.n)
        return self.x4_cache[module]


# ----------------------------------------------------------------------------- canvas (3.2)
def canvas(ctx, m, mem) -> str:
    """JSON Canvas of a module: one text node per member (the first CANVAS_SPAN by member_order, then col) at its
    graph node (x, y) scaled to the canvas, on a grid of CANVAS_GRID_X x CANVAS_GRID_Y cells; a member whose cell is
    taken goes to the nearest free cell (the search radius grows by one cell until one is free). Members with NaN
    coordinates are listed in one text node right of the drawing. Colours by side_code: '1' for +1, '2' for -1."""
    order = np.lexsort((mem["col"].to_numpy(), mem["member_order"].to_numpy())) if len(mem) else np.zeros(0, int)
    shown, k, tot = S.cap(order, CANVAS_SPAN)
    sub = mem.iloc[shown].reset_index(drop=True)
    x = sub["x"].to_numpy(dtype=np.float64) if "x" in sub.columns else np.full(len(sub), np.nan)
    y = sub["y"].to_numpy(dtype=np.float64) if "y" in sub.columns else np.full(len(sub), np.nan)
    ok = np.isfinite(x) & np.isfinite(y)
    nodes = []
    taken = set()
    span_cells = max(4, int(math.ceil(math.sqrt(max(1, int(ok.sum()))) * 2)))
    if ok.any():
        lo_x, hi_x = float(x[ok].min()), float(x[ok].max())
        lo_y, hi_y = float(y[ok].min()), float(y[ok].max())
        rx, ry = max(hi_x - lo_x, 1e-12), max(hi_y - lo_y, 1e-12)
    for i in range(len(sub)):
        if not ok[i]:
            continue
        gx = int(round((x[i] - lo_x) / rx * span_cells))
        gy = int(round((hi_y - y[i]) / ry * span_cells))
        pos = None
        rad = 0
        while pos is None:
            cand = [(gx + dx, gy + dy) for dx in range(-rad, rad + 1) for dy in range(-rad, rad + 1)
                    if max(abs(dx), abs(dy)) == rad]
            cand.sort(key=lambda t: ((t[0] - gx) ** 2 + (t[1] - gy) ** 2, t))
            for t in cand:
                if t not in taken:
                    pos = t
                    break
            rad += 1
        taken.add(pos)
        c = int(sub["col"].iloc[i])
        sc = sub["side_code"].iloc[i] if "side_code" in sub.columns else 0
        node = {"id": f"col:{c}", "type": "text", "text": ctx.link("gene", c),
                "x": pos[0] * CANVAS_GRID_X, "y": pos[1] * CANVAS_GRID_Y, "width": CANVAS_NODE_W,
                "height": CANVAS_NODE_H}
        if sc == sc and int(sc) in (1, -1):
            node["color"] = "1" if int(sc) == 1 else "2"
        nodes.append(node)
    right = (max([t[0] for t in taken]) + 2) * CANVAS_GRID_X if taken else 0
    nan_cols = [int(c) for c, o in zip(sub["col"], ok) if not o]
    head = {"id": "legend", "type": "text", "x": 0, "y": -4 * CANVAS_GRID_Y, "width": 600, "height": 160,
            "text": f"M{m}: {common.k_of_n(k, tot, 'graph/nodes.parquet')} members by member_order, then col, at "
                    "graph/nodes.parquet (x, y); colour = side_code (\"1\": +1, \"2\": -1, none: 0)"}
    nodes.insert(0, head)
    if nan_cols:
        nodes.append({"id": "no_xy", "type": "text", "x": right, "y": 0, "width": 360,
                      "height": CANVAS_NODE_H * (1 + len(nan_cols)),
                      "text": "x, y: no value\n" + "\n".join(ctx.link("gene", c) for c in nan_cols)})
    return json.dumps({"nodes": nodes, "edges": []}, indent=1, ensure_ascii=False) + "\n"


# ----------------------------------------------------------------------------- swap (R14)
def _tree_files(root):
    res = []
    for r, _d, fs in os.walk(root):
        for f in fs:
            res.append(os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/"))
    return sorted(res)


def _remove_tree(root, errors):
    """Removes a folder file by file with common.remove_file; paths not removed go to errors."""
    for r, ds, fs in os.walk(root, topdown=False):
        for f in fs:
            p = os.path.join(r, f)
            try:
                common.remove_file(p)
            except OSError as e:
                errors.append({"path": os.path.relpath(p, os.path.dirname(root)).replace(os.sep, "/"),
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
    """Moves the built folder in (R14, 3.6): final -> final.old, tmp -> final, final.old removed; when the first
    rename raises OSError (a program holds a handle inside the folder) each file of tmp is moved over its target with
    common.replace_file, files of the old manifest absent from the new one are removed with common.remove_file, and
    the failures are listed (VAULT-25; FEASIBILITY-14)."""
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
        return _in_place(tmp, final, res)
    try:
        os.rename(tmp, final)
    except OSError:
        os.rename(old, final)
        raise
    _remove_tree(old, res["stale_not_removed"])
    return res


def _in_place(tmp, final, res):
    new = _tree_files(tmp)
    oldm = common.read_json(os.path.join(final, MANIFEST)) or {}
    old_files = [f.get("path") for f in (oldm.get("files") or []) if isinstance(f, dict)] + [MANIFEST]
    for rel in new:
        src = os.path.join(tmp, *rel.split("/"))
        dst = os.path.join(final, *rel.split("/"))
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            common.replace_file(src, dst)
        except OSError as e:
            res["errors"].append({"path": f"{ROOT}/{rel}", "error": type(e).__name__})
    keep = set(new)
    for rel in sorted(set(old_files) - keep):
        if not rel:
            continue
        p = os.path.join(final, *rel.split("/"))
        if not os.path.lexists(p):
            continue
        try:
            common.remove_file(p)
        except OSError as e:
            res["stale_not_removed"].append({"path": f"{ROOT}/{rel}", "error": type(e).__name__})
    _remove_tree(tmp, res["errors"])
    return res


# ----------------------------------------------------------------------------- How to read: sections per note kind
_GD = GENE_DD
HOW_TO_SECTIONS = (
    ("Gene", (("Drug-doses with z > 0 / z < 0", _GD, ("dd", "lfc", "lfc_W0", "fold", "fold_W0", "z", "z_unscaled",
                                                      "log10_q_up", "log10_q_up_unscaled", "log10_q_down", "call",
                                                      "call_unscaled", "n_lines_up", "n_lines_with_value",
                                                      "lfc_vs_dmso", "lfc_vs_dmso_W0", "n_wells", "flag_ids")),
              ("Lines", LINE_EFFECTS, ("line",) + G5_COLS),
              ("Single (drug-dose, line) cells", DRUG_LINE_TOP, G6_COLS),
              ("Vector space", "embed/genes.parquet", ("in_fit", "n_responsive_contexts", "n_finite_contexts",
                                                       "n_sig_drugdoses", "line_evidence", "vector_norm",
                                                       "vector_norm_unscaled", "vector_norm_with_broad",
                                                       "represented_fraction")),
              ("Nodes", "graph/nodes.parquet", ("module", "side_code", "arm_code", "axis_proj", "member_order",
                                                "degree", "x", "y")),
              ("Partners", RELATIONS, G8_COLS),
              ("Module", "graph/modules.parquet", G9_COLS))),
    ("Drug", (("Drug", "tables/drugs.parquet", ("drug_rank", "n_doses", "n_plates", "max_called", "best_dd",
                                                "best_dd_n_tied", "n_doses_active", "lowest_active_dose_index")),
              ("Doses", "tables/drugdoses.parquet", ("dd", "conc", "unit", "dose_index", "n_wells", "plates",
                                                     "n_genes_with_value", "n_touching_dd")),
              ("Lines by sel_z / abundance_z", "tables/drug_line_response.parquet",
               ("line", "measured", "n_genes", "rms_z", "rms_z_unclipped", "rel_log2", "sel_z", "log2_rel_abundance",
                "abundance_z", "response_strength", "response_r")),
              ("Drug-doses by cos_pooled", "embed/drug_similarity.parquet",
               ("rank", "other_dd", "cos_pooled", "cos_pooled_unscaled", "cos_contexts", "n_shared_sig")))),
    ("Line", (("Line", "tables/lines.parquet", ("line", "cell_line_id", "cell_name", "n_cells", "median_response",
                                                "median_response_uncorrected")),)),
    ("Plate", (("Plate", "tables/plates.parquet", ("plate", "plate_label", "n_wells", "n_vehicle_wells", "n_dd",
                                                   "median_cells_per_well", "plate_factor_max")),
               ("Wells", "tables/wells.parquet", ("w", "slot", "slot_row", "slot_col", "dd", "reads_total",
                                                  "umi_total", "n_cells")),
               ("Plate-dose groups", "tables/plate_dose_groups.parquet", ("vp", "conc", "factor", "factor_raw",
                                                                         "n_drug_wells")))),
)
PARAM_NAMES = ("vault_n_pred", "vault_n_glance", "vault_n_single", "vault_n_drugs", "vault_n_partners",
               "vault_n_near_drugs", "vault_n_genes_dose", "vault_n_line_list", "vault_n_own_level",
               "vault_n_mod_drugs", "vault_n_members", "vault_n_similar", "vault_n_units", "vault_n_organs",
               "vault_n_components", "vault_n_comparisons", "vault_home_modules", "vault_genes_per_folder",
               "vault_names_per_index", "vault_max_text", "canvas_span", "canvas_node_w", "canvas_node_h",
               "canvas_grid_x", "canvas_grid_y")


# ----------------------------------------------------------------------------- stage interface (2.4)
def run_stage(out: str, opts) -> dict:
    """Builds OUT/vault.tmp/ and swaps it in; returns the stage info (3.2)."""
    return Vault(out, opts).run()


def _folder_bytes(path):
    tot = 0
    for r, _d, fs in os.walk(path):
        for f in fs:
            try:
                tot += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return tot


CV_FIXED_GB = 0.15              # comparisons_view per call: label and set tables, frames (measured: section 7)
CV_PAIR_ROW_B = 300              # bytes per row of comparisons/level_pairs.parquet read by one call (col_y scan)
CV_TEST_ROW_B = 150              # bytes per row of the response and baseline test tables (target columns, sets)
LEVEL_PAIRS_REAL = 18.4e6        # rows of level_pairs at REAL_DIMS (40-comparisons)
TEST_ROWS_PER_PAIR = 0.97        # response + baseline test rows per level_pairs row (the fixture and G 6,128)


CV_BLOCK_GB = 0.02               # comparisons_view.dossier_sections per block of genes, above its index (vault--3)
CV_INDEX_ROW_B = 8               # its per-run index: int32 target and int32 position per test row
CV_INDEX_BUILD_ROW_B = 16        # while one table's index is built: its cset and target columns and the argsort


def _comparisons_hold(out, G) -> float:
    """GB held by the comparisons sections of the gene notes. With comparisons_view.dossier_sections (request
    vault--3): CV_BLOCK_GB per block plus the per-run index of the response and baseline test tables (8 B per row
    kept, 16 B per row of the larger table while it is built). Without it: dossier_section reads the target columns
    of the test tables and scans level_pairs whole per call, measured 0.21 GB at G 1,222 and 0.57 GB at G 6,128."""
    try:
        import importlib
        block = hasattr(importlib.import_module("tahoemap.comparisons_view"), "dossier_sections")
    except ImportError:
        return 0.0
    if block:
        rows = []
        if out:
            try:
                rows = [pq.ParquetFile(os.path.join(out, "comparisons", f)).metadata.num_rows
                        for f in ("set_tests_response.parquet", "set_tests_baseline.parquet")]
            except (OSError, ValueError):
                rows = []
        if not rows:
            per = TEST_ROWS_PER_PAIR * LEVEL_PAIRS_REAL * G / 62713 / 2
            rows = [per, per]
        return CV_BLOCK_GB + (CV_INDEX_ROW_B * sum(rows) + CV_INDEX_BUILD_ROW_B * max(rows)) / 1e9
    lp = tests = None
    if out:
        try:
            lp = pq.ParquetFile(os.path.join(out, "comparisons", "level_pairs.parquet")).metadata.num_rows
            tests = sum(pq.ParquetFile(os.path.join(out, "comparisons", f)).metadata.num_rows
                        for f in ("set_tests_response.parquet", "set_tests_baseline.parquet"))
        except (OSError, ValueError):
            lp = tests = None
    if lp is None:
        lp = LEVEL_PAIRS_REAL * G / 62713
        tests = TEST_ROWS_PER_PAIR * lp
    return CV_FIXED_GB + (lp * CV_PAIR_ROW_B + tests * CV_TEST_ROW_B) / 1e9


PAIR_POSITIONS_PER_TOKEN = 96    # estimate without an output: 6 record pair flags x 16 partner positions per token


def _record_positions(out, G) -> int:
    """Set positions of the record-stored registry flags (FlagIndex caches their key columns: G8 gene pairs,
    (col, dd, line) and other levels whose dense size passes storage_dense_max): the rows of the record files of the
    output, else PAIR_POSITIONS_PER_TOKEN x G."""
    if out:
        try:
            n = 0
            for units in FlagIndex(out).units.values():
                for _fid, _kc, kind, rel in units:
                    if kind == "record":
                        n += int(pq.ParquetFile(_p(out, rel)).metadata.num_rows)
            return n
        except Exception:  # noqa: BLE001 - no registry or flag folders yet: the estimate
            pass
    return PAIR_POSITIONS_PER_TOKEN * G


def need(dims, opts) -> common.Need:
    """Memory and disk plan (3.5). Note counts from the key tables of opts.out when they exist, else every token a
    note and the REAL_DIMS module count scaled by G."""
    G, D, L, N, P, DR = dims.G, dims.D, dims.L, dims.N, dims.P, dims.DR
    K = getattr(dims, "K", 64)
    out = getattr(opts, "out", None)
    n_gene, n_tie, n_mod = G, 0, max(1, int(round(235 * G / 62713)))
    n_members = G
    if out:
        try:
            g = keys.read(out, "gene", ["col", "gene_key_tie_group", "gene_key_tie_size"])
            n_gene = int((g["gene_key_tie_size"].to_numpy() <= 1).sum())
            n_tie = int((g["gene_key_tie_group"].to_numpy() == g["col"].to_numpy()).sum())
        except Exception:  # noqa: BLE001 - keys not written yet: the estimate above
            pass
        mp = os.path.join(out, "graph", "modules.parquet")
        if os.path.exists(mp):
            n_mod = int(pq.ParquetFile(mp).metadata.num_rows)
        npth = os.path.join(out, "graph", "nodes.parquet")
        if os.path.exists(npth):
            mods = pq.read_table(npth, columns=["module"]).column(0).to_numpy()
            n_members = int((mods > 0).sum())
    rt = 100
    rec = _record_positions(out, G)
    holds = {"interpreter and libraries": 0.25,
             "keys and names (G x 200 B)": G * 200 / 1e9,
             "per-token tables (G x 400 B)": G * 400 / 1e9,
             "gene_vectors (G x K x 4 B)": G * K * 4 / 1e9 + D * K * 4 / 1e9,
             "gene_dd block (256 x D x 120 B)": BLOCK * D * 120 / 1e9,
             "line_effects block (256 x L x 80 B)": BLOCK * L * 80 / 1e9,
             "relations block (256 x 100 x 60 B)": BLOCK * rt * 60 / 1e9,
             "shown partner pairs of xref gene_pairs (G x 2 x n_partners x 100 B)":
                 G * 2 * VAULT_N_PARTNERS * 100 / 1e9,
             "one plate's W2 and W1 rows (2 x N / P x G x 8 B)": 2 * (N / max(1, P)) * G * 8 / 1e9,
             "comparisons section of one note (comparisons_view)": _comparisons_hold(out, G),
             "registry record keys the Flags lookups cache (record positions x 16 B)": rec * 16 / 1e9}
    n_files = n_gene + n_tie + DR + L + P + 2 * n_mod + 2 * max(1, -(-G // VAULT_NAMES_PER_INDEX)) + 12
    disk = {"vault/Genes": (n_gene + n_tie) * B_GENE,
            "vault/Drugs": DR * B_DRUG,
            "vault/Cell lines": L * B_LINE,
            "vault/Plates": P * B_PLATE,
            "vault/Modules": n_mod * (B_MODULE + B_CANVAS) + n_members * B_CANVAS_MEMBER,
            "vault/Indexes": 2 * G * B_INDEX_ROW + (DR + L + P + n_mod) * 60 + 10_000,
            "vault/Home.md": 9_000, "vault/How to read this vault.md": 40_000, "vault/.obsidian": 300,
            f"vault/{PATHS}": G * B_PATH_GENE + D * B_PATH_DD + (DR + L + P + n_mod) * 40 + 2_000,
            f"vault/{MANIFEST}": n_files * B_MANIFEST_FILE}
    tmp = {"tmp:vault.old": _folder_bytes(os.path.join(out, ROOT)) if out else 0}
    return common.Need(stage="vault", mem_holds=holds, disk_bytes=disk, tmp_bytes=tmp,
                       notes=[f"{n_gene} gene notes, {n_tie} tie-group notes, {n_mod} modules"])
