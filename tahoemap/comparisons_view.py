"""The reader of the comparisons outputs for every surface (40-comparisons 6.1, D3).

Non-numeric: it reads finished files and writes nothing. Every list is in its declared order (log10_q ascending,
NaN last, then log10_p ascending, then the row keys ascending) and shows its first n rows with common.k_of_n naming
the file that holds all rows. No row is added, dropped or moved because of a flag or a q value. Labels come from
keys.read only, keyed by index. Texts hold numbers and their names only.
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


def _flag_texts(row):
    ids = str(row.get("flags", "") or "")
    out = []
    for fid in [x for x in ids.split(";") if x]:
        try:
            fields = {k: row[k] for k in flags.entry(fid).fields if k in row}
            out.append(flags.render(fid, fields))
        except (KeyError, TypeError, ValueError):
            out.append(fid)
    return out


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


def row_text(row, kind: str, labels) -> str:
    """Numbers-only text of one row (40-comparisons 6.1)."""
    r = dict(row)
    if kind in ("response", "baseline"):
        role = int(r.get("target_role", 1))
        part = {0: " (partner)", 1: " (set gene)", 2: " (control target)", 3: ""}.get(role, "")
        s = f"set {int(r['cset'])} | target {_gl(labels, r['target'])}{part} | D {_f(r.get('D'))}"
        if "D_uncorrected" in r:
            s += f" (uncorrected {_f(r.get('D_uncorrected'))})"
        s += f" | T {_f(r.get('T'), 2)} | q {_q(r.get('log10_q'))}"
        if "log10_q_uncorrected" in r:
            s += f" (uncorrected {_q(r.get('log10_q_uncorrected'))})"
        if "n_low_used" in r:
            s += f" | lines {int(r['n_low_used'])}/{int(r['n_other_used'])}"
    elif kind == "level_pairs":
        s = (f"level of {_gl(labels, r['col_x'])} with response of {_gl(labels, r['col_y'])}: r {_f(r.get('r'), 2)} "
             f"(n {int(r['n'])}, dof {int(r['dof'])}) | q {_q(r.get('log10_q'))} | r swapped "
             f"{_f(r.get('r_swapped'), 2)} | p_r_diff {_q(r.get('log10_p_r_diff'))}")
    elif kind == "level_dd":
        s = (f"level of {_gl(labels, r['col'])} with cells of {labels.get('dd', {}).get(int(r['dd']), r['dd'])}: "
             f"r {_f(r.get('r'), 2)} (n {int(r['n'])}) | q {_q(r.get('log10_q'))}")
    else:
        s = (f"set {int(r['cset'])} | {labels.get('dd', {}).get(int(r['dd']), r['dd'])} | D {_f(r.get('D'))} | "
             f"T {_f(r.get('T'), 2)} | q {_q(r.get('log10_q'))} | lines {int(r.get('n_low_used', 0))}/"
             f"{int(r.get('n_other_used', 0))}")
    ft = _flag_texts(r)
    return s + ("" if not ft else " | " + "; ".join(ft))


def _set_head(srow, labels, n_genes_shown=5):
    gs = np.asarray(srow["genes"]).tolist()
    shown = ", ".join(_gl(labels, g) for g in gs[:n_genes_shown])
    k = min(len(gs), n_genes_shown)
    gtxt = f"genes {shown}: {common.k_of_n(k, len(gs), f'{CM}/line_sets.parquet')}" if gs else "genes: 0"
    return (f"set {int(srow['cset'])} ({FAMILY.get(int(srow['set_kind']), 'sets')}; lines {int(srow['n_low'])} low / "
            f"{int(srow['n_other'])} other; {gtxt})")


def _block(title, df, N, kind, labels, path):
    lines = [f"{title}: {common.k_of_n(len(df), N, path)}"]
    lines += ["  " + row_text(r, kind, labels) for r in df.to_dict("records")]
    return lines


def block_text(out: str, entity: str, key: int, n: int = 20) -> list[str]:
    """A section: headings, 'k of N' and rows (gene, dd or line)."""
    labels = _labels(out)
    key = int(key)
    lines = []
    if entity in ("gene", "col", "token"):
        g = pd.read_parquet(_p(out, f"{CM}/genes.parquet"), columns=["col", "cset"])
        cs = g.loc[g["col"] == key, "cset"]
        if len(cs) and int(cs.iloc[0]) >= 0:
            s = _sets(out)
            srow = s[s["cset"] == int(cs.iloc[0])].iloc[0]
            lines.append(_set_head(srow, labels))
            for kind in ("response", "baseline"):
                df, N = gene_rows(out, key, kind, "set_gene", n)
                lines += _block(f"rows of set {int(srow['cset'])}, {kind}", df, N, kind, labels, ROW_FILES[kind])
        else:
            lines.append("set defined by the gene: 0 of 0 rows")
        for kind in ("response", "baseline"):
            df, _N = gene_rows(out, key, kind, "target", None)
            for fam, roles in (("low-count sets", (0, 1)), ("control targets", (2,)), ("random line sets", (3,))):
                sub = df[df["target_role"].isin(roles)] if len(df) else df
                if fam != "low-count sets" and not len(sub):
                    continue
                shown, N = _cap(sub, n)
                lines += _block(f"{fam}: rows with the gene as target, {kind}", shown, N, kind, labels,
                                ROW_FILES[kind])
        for as_ in ("x", "y"):
            df, N = gene_rows(out, key, "level_pairs", as_, n)
            lines += _block(f"level pairs with the gene as {as_}", df, N, "level_pairs", labels,
                            ROW_FILES["level_pairs"])
        df, N = gene_rows(out, key, "level_dd", n=n)
        lines += _block("level with cells per drug-dose", df, N, "level_dd", labels, DD_DIRS["level_dd"])
    elif entity == "dd":
        for kind in ("cells", "selectivity", "level_dd"):
            df, N = dd_rows(out, key, kind, n)
            lines += _block(f"{kind} rows of the drug-dose", df, N, kind, labels, DD_DIRS[kind])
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
