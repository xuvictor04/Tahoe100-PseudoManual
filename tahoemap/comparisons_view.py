"""The reader of the comparisons outputs for every surface (40-comparisons 6.1, D3).

Non-numeric: it reads finished files and writes nothing. Every list is in its declared order (log10_q ascending,
NaN last, then log10_p ascending, then the row keys ascending) and shows its first n rows with common.k_of_n naming
the file that holds all rows. No row is added, dropped or moved because of a flag or a q value. Labels come from
keys.read only, keyed by index. Texts hold numbers and their names only; each corrected value is followed by its
stored twins in parentheses (D1, R9), and under a shown row a line `Flags: <id>; <id>` names the comparisons
registry flags set at the row's key (R5; request vault--3).

`dossier_sections(out, entity, keys, n)` builds the sections of a block of keys with one read of each file per
block (the vault calls it per row group of genes): the response and baseline rows through a per-run index of their
`target` column (int32, row positions sorted by target) and the set rows by their contiguous `cset` runs, the
level_pairs rows of the block by `col_x` row groups and one pass over `col_y`; only the row groups and columns of
the rows shown are decoded. `dossier_section(out, entity, key, n)` is the block of one key.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import common, flags, keys

CONTRACT = "2.0.0"
KINDS = ("response", "baseline", "cells", "selectivity", "level_pairs", "level_dd")
CM = "comparisons"
ROW_FILES = {"response": f"{CM}/set_tests_response.parquet", "baseline": f"{CM}/set_tests_baseline.parquet",
             "level_pairs": f"{CM}/level_pairs.parquet"}
DD_DIRS = {"cells": f"{CM}/set_tests_cells", "selectivity": f"{CM}/set_tests_selectivity",
           "level_dd": f"{CM}/level_dd"}
FAMILY = {0: "low-count sets", 1: "random line sets"}
ROLE_FAMILY = {0: "low-count sets", 1: "low-count sets", 2: "control targets", 3: "random line sets"}
TEST_AXIS = {"response": ("cmp_resp_test",), "baseline": ("cmp_base_test",), "level_pairs": ("cmp_level_pair",)}
# the levels whose comparisons flags a row of a kind shows, by the row's key columns (request vault--3 (a))
ROW_LEVELS = {"response": (("cmp_resp_test",),), "baseline": (("cmp_base_test",),),
              "level_pairs": (("cmp_level_pair",),), "cells": (("cset", "dd"), ("dd",)),
              "selectivity": (("cset", "dd"), ("dd",)), "level_dd": (("col", "dd"), ("dd",))}
# twins shown in parentheses after their value (D1, R9; the FileSpecs' twin_of; request vault--3 (c))
TWIN_TEXT = {
    "D": (("D_uncorrected", "uncorrected"), ("D_unclipped", "unclipped")),
    "T": (("T_unscaled", "unscaled"), ("T_uncorrected", "uncorrected")),
    "log10_p": (("log10_p_unscaled", "unscaled"), ("log10_p_pooled", "pooled"), ("log10_p_empirical", "empirical"),
                ("log10_p_uncorrected", "uncorrected"), ("log10_p_uncalibrated", "uncalibrated"),
                ("log10_p_unadjusted", "unadjusted"), ("log10_p_resp_uncorrected", "resp_uncorrected")),
    "log10_q": (("log10_q_uncorrected", "uncorrected"),),
    "r": (("r_unadjusted", "unadjusted"), ("r_resp_uncorrected", "resp_uncorrected")),
}
TWIN_COLS = tuple(t for v in TWIN_TEXT.values() for t, _lab in v)
# the columns a shown row is read with (row_text and the declared order); only those the file holds
ROW_COLS = {
    "response": ("cset", "target", "target_role", "D", "D_uncorrected", "D_unclipped", "T", "T_unscaled",
                 "T_uncorrected", "log10_p", "log10_p_unscaled", "log10_p_pooled", "log10_p_empirical",
                 "log10_p_uncorrected", "log10_q", "log10_q_uncorrected", "n_low_used", "n_other_used"),
    "level_pairs": ("col_x", "col_y", "n", "dof", "r", "r_unadjusted", "r_resp_uncorrected", "log10_p",
                    "log10_p_uncalibrated", "log10_p_unadjusted", "log10_p_resp_uncorrected", "log10_q", "r_swapped",
                    "log10_p_r_diff"),
}
ROW_COLS["baseline"] = ROW_COLS["response"]


@dataclass
class View:
    out: str
    info: dict
    n_sets: int
    n_lowcount: int


def _p(out, rel):
    return os.path.join(out, *rel.split("/"))


def load(out: str) -> View | None:
    """None when comparisons/info.json is absent or the stage stamp is missing."""
    if not os.path.exists(_p(out, f"{CM}/info.json")) or not common.read_stamp(out, CM):
        return None
    info = common.read_json(_p(out, f"{CM}/info.json"))
    dims = info.get("dims", {})
    return View(out=out, info=info, n_sets=int(dims.get("S0", 0)) + int(dims.get("n_random", 0)),
                n_lowcount=int(dims.get("S0", 0)))


def _order(df, key_cols):
    """The declared order: log10_q ascending (NaN last), log10_p ascending, then the keys ascending."""
    by = [c for c in ("log10_q", "log10_p") if c in df.columns] + [c for c in key_cols if c in df.columns]
    if not by or df.empty:
        return df.reset_index(drop=True)
    return df.sort_values(by, kind="mergesort", na_position="last").reset_index(drop=True)


def _cap(df, n):
    return df.iloc[common.cap_rows(len(df), n)].reset_index(drop=True), int(len(df))


def _sets(out):
    return pd.read_parquet(_p(out, f"{CM}/line_sets.parquet"),
                           columns=["cset", "set_kind", "lines_low", "lines_other", "n_low", "n_other", "genes",
                                    "n_genes", "is_control_set"])


def _rows_of_sets(out, kind, csets):
    csets = sorted({int(x) for x in csets})
    if not csets:
        return pd.DataFrame()
    return common.read_rows(out, ROW_FILES[kind], keys=csets)


def gene_rows(out: str, col: int, kind: str, as_: str = "target", n: int | None = None) -> tuple[pd.DataFrame, int]:
    """as_: "target" (rows with target == col), "set_gene" (rows of the set the gene defines), "x" / "y" (level
    pairs with col_x / col_y == col). Kinds response, baseline, level_pairs, level_dd (rows of the gene)."""
    col = int(col)
    if kind == "level_pairs":
        if as_ == "x":
            df = common.read_rows(out, ROW_FILES[kind], keys=[col])
        else:
            df = pd.read_parquet(_p(out, ROW_FILES[kind]), filters=[("col_y", "==", col)])
        return _cap(_order(df, ["col_x", "col_y"]), n)
    if kind == "level_dd":
        return _array_rows(out, kind, gene=col, n=n)
    if as_ == "set_gene":
        g = pd.read_parquet(_p(out, f"{CM}/genes.parquet"), columns=["col", "cset"])
        cs = int(g.loc[g["col"] == col, "cset"].iloc[0]) if (g["col"] == col).any() else -1
        df = _rows_of_sets(out, kind, [cs] if cs >= 0 else [])
    else:
        tc = pd.read_parquet(_p(out, ROW_FILES[kind]), columns=["cset", "target"])
        df = _rows_of_sets(out, kind, tc.loc[tc["target"] == col, "cset"].unique())
        df = df[df["target"] == col] if len(df) else df
    return _cap(_order(df, ["cset", "target"]), n)


def set_rows(out: str, cset: int, kind: str, n: int | None = None) -> tuple[pd.DataFrame, int]:
    if kind in DD_DIRS:
        return _array_rows(out, kind, cset=int(cset), n=n)
    return _cap(_order(_rows_of_sets(out, kind, [int(cset)]), ["cset", "target"]), n)


def _arr(out, kind, unit):
    from .comparisons import _NpyBlockReader
    return _NpyBlockReader(_p(out, f"{DD_DIRS[kind]}/{unit}.npy"))


def _array_rows(out, kind, cset=None, dd=None, gene=None, n=None):
    """Rows of the (set or gene) x dd arrays of cells, selectivity or level_dd for one set, one dd or one gene."""
    units = (["r", "n", "log10_p", "log10_q", "log10_q_dd"] if kind == "level_dd"
             else ["D", "T", "n_low_used", "n_other_used", "log10_p", "log10_q"])
    units += [t for t in TWIN_COLS if t not in units]        # the stored twins (D1; request vault--3 (c))
    first = "col" if kind == "level_dd" else "cset"
    vals = {}
    for u in units:
        if not os.path.exists(_p(out, f"{DD_DIRS[kind]}/{u}.npy")):
            continue
        r = _arr(out, kind, u)
        if dd is not None:
            vals[u] = r.cols(int(dd), int(dd) + 1)[:, 0]
        else:
            vals[u] = r.rows(int(cset if cset is not None else gene), int(cset if cset is not None else gene) + 1)[0]
    if not vals:
        return pd.DataFrame(), 0
    m = len(next(iter(vals.values())))
    df = pd.DataFrame(vals)
    if dd is not None:
        df.insert(0, "dd", int(dd))
        df.insert(0, first, np.arange(m))
    else:
        df.insert(0, "dd", np.arange(m))
        df.insert(0, first, int(cset if cset is not None else gene))
    return _cap(_order(df, [first, "dd"]), n)


def dd_rows(out: str, dd: int, kind: str, n: int | None = None) -> tuple[pd.DataFrame, int]:
    """kind: cells, selectivity, level_dd."""
    return _array_rows(out, kind, dd=int(dd), n=n)


def line_rows(out: str, line: int, n: int | None = None) -> tuple[pd.DataFrame, int]:
    """The sets with the line on a side (side 'low' or 'other'), by n_genes descending then cset."""
    s = _sets(out)
    line = int(line)
    low = s["lines_low"].map(lambda a: line in set(np.asarray(a).tolist()))
    oth = s["lines_other"].map(lambda a: line in set(np.asarray(a).tolist()))
    df = s[low | oth].copy()
    df.insert(1, "side", np.where(low[low | oth], "low", "other"))
    df = df.sort_values(["n_genes", "cset"], ascending=[False, True], kind="mergesort").reset_index(drop=True)
    return _cap(df, n)


def pair_rows(out: str, col_a: int, col_b: int) -> pd.DataFrame:
    """level_pairs rows of both orientations, and the response / baseline rows linking the two genes (the set one
    gene defines with the other as target)."""
    a, b = int(col_a), int(col_b)
    lp = common.read_rows(out, ROW_FILES["level_pairs"], keys=sorted({a, b}))
    lp = lp[((lp["col_x"] == a) & (lp["col_y"] == b)) | ((lp["col_x"] == b) & (lp["col_y"] == a))]
    parts = [lp.assign(kind="level_pairs")]
    g = pd.read_parquet(_p(out, f"{CM}/genes.parquet"), columns=["col", "cset"]).set_index("col")["cset"]
    for kind in ("response", "baseline"):
        for x, y in ((a, b), (b, a)):
            cs = int(g.get(x, -1))
            if cs < 0:
                continue
            df = _rows_of_sets(out, kind, [cs])
            if len(df):
                parts.append(df[df["target"] == y].assign(kind=kind))
    return pd.concat(parts, ignore_index=True, sort=False) if parts else pd.DataFrame()


# ----------------------------------------------------------------------------- texts
def _f(v, d=3):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if not math.isfinite(v):
        return "NaN"
    return f"{v:.{d}f}"


def _q(lv):
    """A log10 value shown as the number it is the log of ('3e-07'); NaN shown as NaN."""
    try:
        lv = float(lv)
    except (TypeError, ValueError):
        return "NaN"
    if not math.isfinite(lv):
        return "NaN"
    return f"{10.0 ** lv:.0e}" if lv < -3 else f"{10.0 ** lv:.3g}"


def _labels(out):
    lab = {}
    try:
        g = keys.read(out, "gene", ["col", "symbol"])
        lab["gene"] = dict(zip(g["col"].astype(int), g["symbol"].astype(str)))
    except (keys.KeysMissing, KeyError, ValueError):
        lab["gene"] = {}
    try:
        d = keys.read(out, "dd", ["dd", "drug", "dose"])
        lab["dd"] = {int(i): f"{dr} {do}" for i, dr, do in zip(d["dd"], d["drug"], d["dose"])}
    except (keys.KeysMissing, KeyError, ValueError):
        lab["dd"] = {}
    try:
        ln = keys.read(out, "line", ["line", "cell_line_id"])
        lab["line"] = dict(zip(ln["line"].astype(int), ln["cell_line_id"].astype(str)))
    except (keys.KeysMissing, KeyError, ValueError):
        lab["line"] = {}
    return lab


def _gl(labels, i):
    return labels.get("gene", {}).get(int(i), f"col {int(i)}")


def _tw(r, col, fmt):
    """A value and its stored twins: 'v (twin_name v, ...)' (D1, R9)."""
    tw = [f"{lab} {fmt(r[t])}" for t, lab in TWIN_TEXT.get(col, ()) if t in r]
    return fmt(r.get(col)) + (f" ({', '.join(tw)})" if tw else "")


def row_text(row, kind: str, labels) -> str:
    """Numbers-only text of one row (40-comparisons 6.1): each corrected value followed by its stored twins; flags
    are not part of the row's text (the `Flags:` line under it; request vault--3)."""
    r = dict(row)

    def f2(v):
        return _f(v, 2)
    if kind in ("response", "baseline"):
        role = int(r.get("target_role", 1))
        part = {0: " (partner)", 1: " (set gene)", 2: " (control target)", 3: ""}.get(role, "")
        s = (f"set {int(r['cset'])} | target {_gl(labels, r['target'])}{part} | D {_tw(r, 'D', _f)} | "
             f"T {_tw(r, 'T', f2)}")
        if "log10_p" in r:
            s += f" | p {_tw(r, 'log10_p', _q)}"
        s += f" | q {_tw(r, 'log10_q', _q)}"
        if "n_low_used" in r:
            s += f" | lines {int(r['n_low_used'])}/{int(r['n_other_used'])}"
    elif kind == "level_pairs":
        s = (f"level of {_gl(labels, r['col_x'])} with response of {_gl(labels, r['col_y'])}: r {_tw(r, 'r', f2)} "
             f"(n {int(r['n'])}, dof {int(r['dof'])})")
        if "log10_p" in r:
            s += f" | p {_tw(r, 'log10_p', _q)}"
        s += (f" | q {_tw(r, 'log10_q', _q)} | r swapped {_f(r.get('r_swapped'), 2)} | p_r_diff "
              f"{_q(r.get('log10_p_r_diff'))}")
    elif kind == "level_dd":
        s = (f"level of {_gl(labels, r['col'])} with cells of {labels.get('dd', {}).get(int(r['dd']), r['dd'])}: "
             f"r {_tw(r, 'r', f2)} (n {int(r['n'])})")
        if "log10_p" in r:
            s += f" | p {_tw(r, 'log10_p', _q)}"
        s += f" | q {_tw(r, 'log10_q', _q)}"
    else:
        s = (f"set {int(r['cset'])} | {labels.get('dd', {}).get(int(r['dd']), r['dd'])} | D {_tw(r, 'D', _f)} | "
             f"T {_tw(r, 'T', f2)}")
        if "log10_p" in r:
            s += f" | p {_tw(r, 'log10_p', _q)}"
        s += (f" | q {_tw(r, 'log10_q', _q)} | lines {int(r.get('n_low_used', 0))}/"
              f"{int(r.get('n_other_used', 0))}")
    return s


def _set_head(srow, labels, n_genes_shown=5):
    gs = np.asarray(srow["genes"]).tolist()
    shown = ", ".join(_gl(labels, g) for g in gs[:n_genes_shown])
    k = min(len(gs), n_genes_shown)
    gtxt = f"genes {shown}: {common.k_of_n(k, len(gs), f'{CM}/line_sets.parquet')}" if gs else "genes: 0"
    return (f"set {int(srow['cset'])} ({FAMILY.get(int(srow['set_kind']), 'sets')}; lines {int(srow['n_low'])} low / "
            f"{int(srow['n_other'])} other; {gtxt})")


def _block(title, df, N, kind, labels, path, ids=None):
    """Heading with k of N, then per shown row its text and, when the row has flag ids, the line
    `Flags: <id>; <id>` (no indent; R5, request vault--3 (a)). ids: one set per row of df, or None."""
    lines = [f"{title}: {common.k_of_n(len(df), N, path)}"]
    for i, r in enumerate(df.to_dict("records")):
        lines.append("  " + row_text(r, kind, labels))
        if ids is not None and ids[i]:
            lines.append("Flags: " + "; ".join(sorted(ids[i])))
    return lines


# ----------------------------------------------------------------------------- flags of the rows (R5)
def _row_flag_ids(out, kind, df) -> list:
    """Per row of df (a frame of `kind`) the ids of every comparisons registry flag set at the row's key: the row's
    position in its file (`_pos`; axes cmp_resp_test, cmp_base_test, cmp_level_pair) or its (cset, dd), (col, dd)
    and dd (request vault--3 (a)). Dense masks are read with plain reads (no memory map), records whole."""
    n = len(df) if df is not None else 0
    res = [set() for _ in range(n)]
    if not n:
        return res
    cols = {c: df[c].to_numpy() for c in ("cset", "dd", "col") if c in df.columns}
    if "_pos" in df.columns:
        for ax in TEST_AXIS.get(kind, ()):
            cols[ax] = df["_pos"].to_numpy()
    for level in ROW_LEVELS.get(kind, ()):
        if all(c in cols for c in level):
            _ids_at(out, level, [np.asarray(cols[c], dtype=np.int64) for c in level], res)
    return res


def _cmp_flags():
    """{key columns: [flag ids]} of the comparisons stage's registry flags."""
    res = {}
    try:
        reg = flags.registry()
    except Exception:  # noqa: BLE001 - an unreadable registry shows no ids; test_contract reports it
        return res
    for fid in sorted(reg):
        e = reg[fid]
        if getattr(e, "stage", "") != CM:
            continue
        try:
            kc = tuple(flags.key_columns(e.level))
        except Exception:  # noqa: BLE001
            continue
        res.setdefault(kc, []).append(fid)
    return res


def _ids_at(out, level, kv, res) -> None:
    from .comparisons import _NpyBlockReader
    n = len(res)
    for fid in _cmp_flags().get(tuple(level), []):
        try:
            folder = flags.flag_folder(fid)
        except Exception:  # noqa: BLE001
            continue
        dense, rec = _p(out, f"{folder}/{fid}.npy"), _p(out, f"{folder}/{fid}_record.parquet")
        hit = np.zeros(n, dtype=bool)
        if os.path.exists(dense):
            r = _NpyBlockReader(dense)
            if len(r.shape) != len(kv):
                continue
            ok = np.all([(v >= 0) & (v < s) for v, s in zip(kv, r.shape)], axis=0)
            if ok.any():
                if len(kv) == 1:
                    hit[ok] = r.all().astype(bool)[kv[0][ok]]
                else:
                    a = kv[0]
                    for ai in np.unique(a[ok]).tolist():
                        sel = ok & (a == ai)
                        hit[sel] = r.rows(ai, ai + 1)[0].astype(bool)[kv[1][sel]]
        elif os.path.exists(rec):
            t = pd.read_parquet(rec, columns=list(level))
            have = set(map(tuple, t[list(level)].astype(np.int64).to_numpy().tolist()))
            hit = np.array([tuple(int(x[i]) for x in kv) in have for i in range(n)], dtype=bool)
        for i in np.flatnonzero(hit):
            res[i].add(fid)


# ----------------------------------------------------------------------------- block reads (request vault--3 (b))
_CACHE: dict = {}
_CACHE_MAX = 16


def _cached(out, rels, name, make):
    """make() once per state of the files `rels` (normcase real path, mtime, size): labels, genes, sets and the
    test-table indexes are read once per run, not once per call."""
    sk = []
    for rel in rels:
        p = _p(out, rel)
        try:
            st = os.stat(p)
            sk.append((os.path.normcase(os.path.realpath(p)), st.st_mtime_ns, st.st_size))
        except OSError:
            sk.append((rel, None, None))
    k = (name, os.path.normcase(os.path.realpath(out)), tuple(sk))
    if k not in _CACHE:
        if len(_CACHE) >= _CACHE_MAX:
            _CACHE.clear()
        _CACHE[k] = make()
    return _CACHE[k]


@dataclass
class _TestIndex:
    """Positions of the rows of a set-test table: by target (int32 targets sorted, int32 or int64 positions), and
    the contiguous row run [start, end) of each cset (the table holds whole sets in cset order), else by cset."""
    tgt: np.ndarray
    tgt_pos: np.ndarray
    cs_vals: np.ndarray
    cs_start: np.ndarray
    cs_end: np.ndarray
    cs_pos: np.ndarray | None


def _test_index(out, kind) -> _TestIndex:
    def make():
        import pyarrow.parquet as pq
        pf = pq.ParquetFile(_p(out, ROW_FILES[kind]))
        tg, cs = [], []
        try:
            for i in range(pf.metadata.num_row_groups):
                t = pf.read_row_group(i, columns=["cset", "target"])
                cs.append(t.column(0).to_numpy().astype(np.int32))
                tg.append(t.column(1).to_numpy().astype(np.int32))
                del t
        finally:
            del pf
        tgt = np.concatenate(tg) if tg else np.zeros(0, np.int32)
        cset = np.concatenate(cs) if cs else np.zeros(0, np.int32)
        del tg, cs
        pdt = np.int32 if tgt.size < 2 ** 31 else np.int64
        order = np.argsort(tgt, kind="stable").astype(pdt)
        tgt = tgt[order]
        if cset.size == 0 or np.all(cset[1:] >= cset[:-1]):
            vals, start = np.unique(cset, return_index=True)
            end = np.append(start[1:], cset.size).astype(np.int64)
            return _TestIndex(tgt, order, vals.astype(np.int32), start.astype(np.int64), end, None)
        co = np.argsort(cset, kind="stable").astype(pdt)
        cs_sorted = cset[co]
        vals, start = np.unique(cs_sorted, return_index=True)
        end = np.append(start[1:], cs_sorted.size).astype(np.int64)
        return _TestIndex(tgt, order, vals.astype(np.int32), start.astype(np.int64), end, co)
    return _cached(out, [ROW_FILES[kind]], f"index:{kind}", make)


def _pos_of_targets(idx, keys_):
    k = np.asarray(keys_, dtype=np.int64)
    lo, hi = np.searchsorted(idx.tgt, k, "left"), np.searchsorted(idx.tgt, k, "right")
    parts = [idx.tgt_pos[a:b] for a, b in zip(lo.tolist(), hi.tolist()) if b > a]
    return np.sort(np.concatenate(parts).astype(np.int64)) if parts else np.zeros(0, np.int64)


def _pos_of_csets(idx, csets):
    parts = []
    for c in sorted({int(x) for x in csets}):
        i = int(np.searchsorted(idx.cs_vals, c))
        if i < idx.cs_vals.size and int(idx.cs_vals[i]) == c:
            a, b = int(idx.cs_start[i]), int(idx.cs_end[i])
            parts.append(np.arange(a, b, dtype=np.int64) if idx.cs_pos is None
                         else np.asarray(idx.cs_pos[a:b], dtype=np.int64))
    return np.sort(np.concatenate(parts)) if parts else np.zeros(0, np.int64)


def _read_at(out, rel, positions, columns) -> pd.DataFrame:
    """The rows at `positions` (sorted file row positions) of a parquet file, the columns of `columns` the file
    holds, and `_pos`: only the row groups holding a position are read, one column chunk at a time."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    positions = np.unique(np.asarray(positions, dtype=np.int64))
    pf = pq.ParquetFile(_p(out, rel))
    try:
        names = pf.schema_arrow.names
        cols = [c for c in columns if c in names]
        if not positions.size:
            df = pf.schema_arrow.empty_table().select(cols).to_pandas()
            df["_pos"] = np.zeros(0, np.int64)
            return df
        md = pf.metadata
        offs = np.concatenate([[0], np.cumsum([md.row_group(i).num_rows for i in range(md.num_row_groups)])])
        grp = np.searchsorted(offs, positions, side="right") - 1
        chunks = {c: [] for c in cols}
        for gi in np.unique(grp).tolist():
            local = pa.array(positions[grp == gi] - offs[gi])
            for c in cols:
                chunks[c].append(pf.read_row_group(int(gi), columns=[c]).column(0).take(local))
        tab = pa.table({c: pa.chunked_array(chunks[c]) for c in cols})
    finally:
        del pf
    df = tab.to_pandas()
    df["_pos"] = positions
    return df


def _pos_where(out, rel, col, keys_, key_range=None):
    """Sorted row positions whose `col` is in keys_, one column chunk at a time; with key_range the row groups of a
    partitioned table outside it (its parts file) are skipped."""
    import pyarrow.parquet as pq
    want = np.asarray(sorted({int(k) for k in keys_}), dtype=np.int64)
    p = _p(out, rel)
    parts = common.read_json(common.parts_path(p)) if os.path.exists(common.parts_path(p)) else None
    pf = pq.ParquetFile(p)
    res = []
    try:
        md = pf.metadata
        off = 0
        for i in range(md.num_row_groups):
            nr = md.row_group(i).num_rows
            skip = False
            if key_range is not None and parts is not None and parts.get("key") == col and \
                    i < len(parts.get("row_groups", [])):
                g = parts["row_groups"][i]
                skip = g["key_hi"] < key_range[0] or g["key_lo"] > key_range[1]
            if not skip:
                v = pf.read_row_group(i, columns=[col]).column(0).to_numpy()
                hit = np.flatnonzero(np.isin(v, want))
                if hit.size:
                    res.append(hit.astype(np.int64) + off)
            off += nr
    finally:
        del pf
    return np.concatenate(res) if res else np.zeros(0, np.int64)


def _split(df, col, keys_):
    """{key: rows of df with df[col] == key, in file order}."""
    if df is None or not len(df):
        return {}
    kv = df[col].to_numpy(dtype=np.int64)
    res = {}
    for k in keys_:
        m = kv == int(k)
        if m.any():
            res[int(k)] = df[m].reset_index(drop=True)
    return res


def _genes_cset(out):
    def make():
        g = pd.read_parquet(_p(out, f"{CM}/genes.parquet"), columns=["col", "cset"])
        return dict(zip(g["col"].astype(np.int64).tolist(), g["cset"].astype(np.int64).tolist()))
    return _cached(out, [f"{CM}/genes.parquet"], "genes", make)


def _sets_cached(out):
    return _cached(out, [f"{CM}/line_sets.parquet"], "sets", lambda: _sets(out))


def _labels_cached(out):
    rels = [keys._key_path(out, e)[0] for e in ("gene", "dd", "line")] if hasattr(keys, "_key_path") else []
    return _cached(out, rels, "labels", lambda: _labels(out))


def _ids_by_pos(out, kind, df):
    """{row position: set(ids)} of the rows of df (one read of each flag's mask per block)."""
    ids = _row_flag_ids(out, kind, df)
    return {int(p): s for p, s in zip(df["_pos"].tolist(), ids) if s} if len(df) else {}


def _gene_blocks(out, keys_, n):
    """{col: lines} of the gene sections of keys_ (sorted ints), each equal to the section of one key."""
    labels = _labels_cached(out)
    cs_of = _genes_cset(out)
    sets = _sets_cached(out)
    own = sorted({cs_of[k] for k in keys_ if cs_of.get(k, -1) >= 0})
    c0, c1 = keys_[0], keys_[-1]
    own_rows, tgt_rows, fl = {}, {}, {}
    for kind in ("response", "baseline"):
        idx = _test_index(out, kind)
        pos = np.union1d(_pos_of_csets(idx, own), _pos_of_targets(idx, keys_))
        df = _read_at(out, ROW_FILES[kind], pos, ROW_COLS[kind])
        fl[kind] = _ids_by_pos(out, kind, df)
        own_rows[kind] = _split(df, "cset", own)
        df_t = df[np.isin(df["target"].to_numpy(np.int64), keys_)] if len(df) else df
        tgt_rows[kind] = _split(df_t, "target", keys_)
        del df, df_t
    rel = ROW_FILES["level_pairs"]
    px = _pos_where(out, rel, "col_x", keys_, key_range=(c0, c1))
    py = _pos_where(out, rel, "col_y", keys_)
    lp = _read_at(out, rel, np.union1d(px, py), ROW_COLS["level_pairs"])
    fl["level_pairs"] = _ids_by_pos(out, "level_pairs", lp)
    lpx = _split(lp[np.isin(lp["_pos"].to_numpy(), px)] if len(lp) else lp, "col_x", keys_)
    lpy = _split(lp[np.isin(lp["_pos"].to_numpy(), py)] if len(lp) else lp, "col_y", keys_)
    del lp

    def ids_of(kind, df):
        f = fl.get(kind, {})
        return [f.get(int(p), set()) for p in df["_pos"].tolist()] if len(df) and "_pos" in df.columns else None
    empty = pd.DataFrame()
    res = {}
    for key in keys_:
        lines = []
        cs = cs_of.get(key, -1)
        if cs >= 0:
            srow = sets[sets["cset"] == cs].iloc[0]
            lines.append(_set_head(srow, labels))
            for kind in ("response", "baseline"):
                df, N = _cap(_order(own_rows[kind].get(cs, empty), ["cset", "target"]), n)
                lines += _block(f"rows of set {int(srow['cset'])}, {kind}", df, N, kind, labels, ROW_FILES[kind],
                                ids_of(kind, df))
        else:
            lines.append("set defined by the gene: 0 of 0 rows")
        for kind in ("response", "baseline"):
            df, _N = _cap(_order(tgt_rows[kind].get(key, empty), ["cset", "target"]), None)
            for fam, roles in (("low-count sets", (0, 1)), ("control targets", (2,)), ("random line sets", (3,))):
                sub = df[df["target_role"].isin(roles)] if len(df) else df
                if fam != "low-count sets" and not len(sub):
                    continue
                shown, N = _cap(sub, n)
                lines += _block(f"{fam}: rows with the gene as target, {kind}", shown, N, kind, labels,
                                ROW_FILES[kind], ids_of(kind, shown))
        for as_, part in (("x", lpx), ("y", lpy)):
            df, N = _cap(_order(part.get(key, empty), ["col_x", "col_y"]), n)
            lines += _block(f"level pairs with the gene as {as_}", df, N, "level_pairs", labels,
                            ROW_FILES["level_pairs"], ids_of("level_pairs", df))
        df, N = gene_rows(out, key, "level_dd", n=n)
        lines += _block("level with cells per drug-dose", df, N, "level_dd", labels, DD_DIRS["level_dd"],
                        _row_flag_ids(out, "level_dd", df))
        res[key] = lines
    return res


def dossier_sections(out: str, entity: str, keys_, n: int = 20) -> dict:
    """{key: lines} of the sections of a block of keys (request vault--3 (b)): each value equal to
    dossier_section(out, entity, key, n); for genes one read of each comparisons file per call (the vault passes the
    cols of one row group of tables/gene_dd_parts.json)."""
    ks = sorted({int(k) for k in keys_})
    if load(out) is None:
        return {k: ["0 of 0 rows: comparisons not run"] for k in ks}
    if not ks:
        return {}
    if entity in ("gene", "col", "token"):
        return _gene_blocks(out, ks, n)
    return {k: block_text(out, entity, k, n) for k in ks}


def block_text(out: str, entity: str, key: int, n: int = 20) -> list[str]:
    """A section: headings, 'k of N' and rows (gene, dd or line)."""
    key = int(key)
    if entity in ("gene", "col", "token"):
        return _gene_blocks(out, [key], n)[key]
    labels = _labels_cached(out)
    lines = []
    if entity == "dd":
        for kind in ("cells", "selectivity", "level_dd"):
            df, N = dd_rows(out, key, kind, n)
            lines += _block(f"{kind} rows of the drug-dose", df, N, kind, labels, DD_DIRS[kind],
                            _row_flag_ids(out, kind, df))
    elif entity == "line":
        df, _N = line_rows(out, key, None)
        for kcode, fam in FAMILY.items():
            for side in ("low", "other"):
                sub = df[(df["set_kind"] == kcode) & (df["side"] == side)] if len(df) else df
                if kcode != 0 and not len(sub):
                    continue
                shown, N = _cap(sub, n)
                lines.append(f"{fam} with the line on the {side} side: "
                             f"{common.k_of_n(len(shown), N, f'{CM}/line_sets.parquet')}")
                lines += ["  " + _set_head(r, labels) for r in shown.to_dict("records")]
    else:
        lines.append(f"0 of 0 rows: comparisons hold no rows keyed by {entity}")
    return lines


def dossier_section(out: str, entity: str, key: int, n: int = 20) -> list[str]:
    """What surfaces.build calls."""
    if load(out) is None:
        return ["0 of 0 rows: comparisons not run"]
    return block_text(out, entity, key, n)
