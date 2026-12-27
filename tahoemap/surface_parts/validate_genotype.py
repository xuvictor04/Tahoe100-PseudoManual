"""Surface part of package validate-genotype (60-validate-genotype 9.3; contract 6.2): dossier sections X4, X8, X9,
X10 and X11 of 70-surfaces 2.2-2.4, built from the validation and xref/genotype files each section names, values as
stored (xref files through xref_registry).

X4: the validation/modules.csv row of the token's module: per source the list with the smallest p over the module's
units. X11: validation/arm_gene_list_cos rows of the module's tokens, first n by mean_cos descending, then col, vlist.
X8: the line's xref/genotype/lines row and its records as recorded ('no record' for a line without one). X9: the
genotype units with the line on a side, and per unit its response rows by log10_q ascending, then col. X10: for a
drug-dose its xref/genotype/organ_dd rows by log10_p ascending, then organ; for a line the organ_groups rows of its
organ. Flags are shown by id."""
import inspect
import os

import numpy as np
import pandas as pd

from tahoemap import surfaces as S
from tahoemap import xref_registry

CONTRACT = "2.0.0"
CONSUMER = "tahoemap.surface_parts.validate_genotype"
VD = "validation"
GT = "xref/genotype"
LIST_SOURCES = ("published", "hallmark", "reactome", "hgnc_group", "other", "suite")
X8_LINE = ("recorded", "n_records", "n_genes_recorded", "organ", "n_organ_texts")
X8_REC = ("matched_by", "meta_cell_name", "meta_cellosaurus_id", "meta_depmap_id", "organ", "rec_gene",
          "rec_zygosity", "rec_variant_type", "rec_change", "rec_infer_dm", "rec_gene_type_dm", "record_digest",
          "n_identical")
X9_UNIT = ("geno_unit", "unit_class", "n_alt", "n_cmp", "testable", "side", "n_q_lt_response",
           "n_q_lt_baseline", "n_q_lt_cells", "n_q_lt_selectivity", "n_q_lt_response_strat",
           "n_q_lt_baseline_strat", "n_q_lt_cells_strat", "n_q_lt_selectivity_strat")
X9_RESP = ("D", "D_uncorrected", "T", "T_unscaled", "log10_p", "log10_q")
X10_DD = ("organ", "n_organ", "n_other", "auroc_sel_z", "log10_p", "log10_q", "auroc_sel_z_unscaled",
          "log10_p_unscaled", "log10_q_unscaled")


def _p(out, rel):
    return os.path.join(out, *rel.split("/"))


def _exists(out, rel):
    return os.path.exists(_p(out, rel))


def _xread(out, rel, columns=None):
    if not _exists(out, rel):
        raise S.InputAbsent(rel)
    return xref_registry.read(out, rel, CONSUMER, columns)


def _vread(out, rel, columns=None):
    """A validation/ file (not a cross-reference folder): read directly, an absent file is InputAbsent."""
    if not _exists(out, rel):
        raise S.InputAbsent(rel)
    if rel.endswith(".csv"):
        return pd.read_csv(_p(out, rel), usecols=columns, keep_default_na=False, na_values=[""])
    return pd.read_parquet(_p(out, rel), columns=columns)


def _n(n, name):
    return None if n is None else n.get(name, S.N_DOSSIER.get(name))


def _ids(series):
    return frozenset(i for v in pd.Series(series).fillna("").astype(str) for i in v.split(";") if i)


def _module_of(out, col):
    nd = pd.read_parquet(_p(out, "graph/nodes.parquet"), columns=["col", "module"])
    m = nd.loc[nd["col"].astype(np.int64) == int(col), "module"]
    return int(m.iloc[0]) if len(m) else 0


def _first(order_vals, keys_, n, descending):
    """Positions of the rows by (value, then the keys ascending), NaN last; the first n (all when n is None)."""
    v = np.asarray(order_vals, dtype=np.float64)
    vv = np.where(np.isfinite(v), -v if descending else v, np.inf)
    o = np.lexsort(tuple(np.asarray(k)[::1] for k in reversed(keys_)) + (vv,))
    shown, k, total = S.cap(o, n)
    return shown, int(k), int(total), int(np.sum(~np.isfinite(v)))


def section_x4(out: str, key: int, n: dict | None = None) -> S.Section:
    """X4 of token `key`: the modules.csv row of its module, per source the list with the smallest p."""
    rel = f"{VD}/modules.csv"
    m = _module_of(out, key)
    title = f"Cross-reference: lists overlapping module M{m}"
    t = _vread(out, rel)
    sets = _vread(out, f"{VD}/sets.parquet", ["vlist", "source", "list_name"]).set_index("vlist")
    row = t[t["module"].astype(np.int64) == m]
    recs = []
    if len(row):
        r = row.iloc[0]
        for s in LIST_SOURCES:
            j = int(r[f"best_{s}_vlist"])
            if j < 0:
                continue
            recs.append({"source": str(sets.at[j, "source"]), "vlist": j, "list_name": str(sets.at[j, "list_name"]),
                         "arm_code": int(r[f"best_{s}_arm_code"]), "overlap": int(r[f"best_{s}_overlap"]),
                         "fold": float(r[f"best_{s}_fold"]), "log10_p": float(r[f"best_{s}_log10_p"]),
                         "log10_q": float(r[f"best_{s}_log10_q"]), "n_tied": int(r[f"best_{s}_n_tied"])})
    rows = pd.DataFrame(recs, columns=["source", "vlist", "list_name", "arm_code", "overlap", "fold", "log10_p",
                                       "log10_q", "n_tied"])
    ids = _ids(row["flags"]) if len(row) and "flags" in row else frozenset()
    return S.Section(title=title, rows=rows, k=len(rows), n_total=len(rows), path=rel, flag_ids=ids, xref=True,
                     sid="X4", source="converted",
                     note="module 0: the token is in no module" if m == 0 else "")


def section_x11(out: str, key: int, n: dict | None = None) -> S.Section:
    """X11 of token `key`: arm_gene_list_cos rows of the tokens of its module, by mean_cos descending, col, vlist."""
    rel = f"{VD}/arm_gene_list_cos.parquet"
    m = _module_of(out, key)
    nd = pd.read_parquet(_p(out, "graph/nodes.parquet"), columns=["col", "module"])
    cols = np.sort(nd.loc[nd["module"].astype(np.int64) == m, "col"].to_numpy(np.int64)) if m else np.zeros(0,
                                                                                                         np.int64)
    if not _exists(out, rel):
        raise S.InputAbsent(rel)
    import tahoemap.common as common
    t = common.read_rows(out, rel, keys=cols) if cols.size else pd.read_parquet(_p(out, rel)).iloc[0:0]
    shown, k, total, n_nan = _first(t["mean_cos"], [t["col"].to_numpy(), t["vlist"].to_numpy()],
                                    _n(n, "arm_lists"), True)
    rows = t.iloc[shown].reset_index(drop=True)
    return S.Section(title=f"Cross-reference: arm tokens and lists of module M{m}", rows=rows, k=k, n_total=total,
                     path=rel, n_nan=n_nan, xref=True, sid="X11", source="converted")


def section_x8(out: str, key: int, n: dict | None = None) -> list:
    """X8 of line `key`: its lines.parquet row and its records as recorded; 'no record' for a line without one."""
    lines = _xread(out, f"{GT}/lines.parquet")
    lr = lines[lines["line"].astype(np.int64) == int(key)].reset_index(drop=True)
    first = S.Section(title="Cross-reference: genotype records", rows=lr[list(X8_LINE)], k=len(lr), n_total=len(lr),
                      path=f"{GT}/lines.parquet", flag_ids=_ids(lr["flags"]) if len(lr) else frozenset(),
                      xref=True, sid="X8", source="converted",
                      note="" if len(lr) and bool(lr["recorded"].iloc[0]) else "no record")
    rec = _xread(out, f"{GT}/records.parquet")
    rr = rec[rec["line"].astype(np.int64) == int(key)].reset_index(drop=True)
    shown, k, total = S.cap(np.arange(len(rr)), _n(n, "records"))
    second = S.Section(title="Cross-reference: genotype records of the line, as recorded",
                       rows=rr.iloc[shown][list(X8_REC)].reset_index(drop=True), k=int(k), n_total=int(total),
                       path=f"{GT}/records.parquet", xref=True, sid="X8", source="converted",
                       note="" if len(rr) else "no record")
    return [first, second]


def section_x9(out: str, key: int, n: dict | None = None) -> list:
    """X9 of line `key`: the genotype units with the line on a side (geno_unit order), and per shown unit its
    response rows by log10_q ascending, then col."""
    rel = f"{GT}/units.parquet"
    u = _xread(out, rel)
    line = int(key)
    on_alt = np.array([line in set(np.asarray(a).tolist()) for a in u["alt_lines"]], dtype=bool)
    on_cmp = np.array([line in set(np.asarray(c).tolist()) for c in u["cmp_lines"]], dtype=bool)
    sub = u[on_alt | on_cmp].copy()
    sub["side"] = np.where(on_alt[on_alt | on_cmp], "alt", "cmp")
    sub = sub.sort_values("geno_unit").reset_index(drop=True)
    shown, k, total = S.cap(np.arange(len(sub)), _n(n, "units"))
    rows = sub.iloc[shown][list(X9_UNIT)].reset_index(drop=True)
    secs = [S.Section(title="Cross-reference: genotype definitions and units of the line", rows=rows, k=int(k),
                      n_total=int(total), path=rel, flag_ids=_ids(sub["flags"]), xref=True, sid="X9",
                      source="converted")]
    for g in rows["geno_unit"].to_numpy(np.int64):
        arr = {nm: S.array_rows(out, f"{GT}/response/{nm}.npy", rows=np.array([g]))[0] for nm in X9_RESP}
        df = pd.DataFrame({"col": np.arange(arr["T"].size, dtype=np.int64), **arr})
        sh, kk, tot, n_nan = _first(df["log10_q"], [df["col"].to_numpy()], _n(n, "units"), False)
        secs.append(S.Section(title=f"Cross-reference: response rows of genotype unit {int(g)}, by log10_q, then col",
                              rows=df.iloc[sh].reset_index(drop=True), k=kk, n_total=tot, n_nan=n_nan,
                              path=f"{GT}/response/", xref=True, sid="X9", source="converted"))
    return secs


def _called_for_line() -> bool:
    """X10 serves a drug-dose (surfaces._xref_drug) and a line (surfaces.line_sections) with one section id: the
    caller decides which (the keys are of different entities)."""
    for fr in inspect.stack()[1:12]:
        if fr.function == "line_sections":
            return True
        if fr.function in ("_xref_drug", "dd_sections", "drug_sections"):
            return False
    return False


def section_x10(out: str, key: int, n: dict | None = None) -> S.Section:
    """X10: organ_dd rows of drug-dose `key` (by log10_p, organ), or organ_groups rows of line `key`'s organ."""
    if _called_for_line():
        lines = _xread(out, f"{GT}/lines.parquet", ["line", "organ_code"])
        oc = lines.loc[lines["line"].astype(np.int64) == int(key), "organ_code"]
        o = int(oc.iloc[0]) if len(oc) else -1
        rel = f"{GT}/organ_groups.parquet"
        t = _xread(out, rel)
        sub = t[t["organ"].astype(np.int64) == o].reset_index(drop=True) if o >= 0 else t.iloc[0:0]
        shown, k, total = S.cap(np.arange(len(sub)), _n(n, "organs"))
        return S.Section(title="Cross-reference: organ groups of the line", rows=sub.iloc[shown].reset_index(
            drop=True), k=int(k), n_total=int(total), path=rel, xref=True, sid="X10", source="converted",
            note="" if o >= 0 else "no record")
    rel = f"{GT}/organ_dd.parquet"
    t = _xread(out, rel)
    sub = t[t["dd"].astype(np.int64) == int(key)].reset_index(drop=True)
    shown, k, total, n_nan = _first(sub["log10_p"], [sub["organ"].to_numpy()], _n(n, "organs"), False)
    return S.Section(title="Cross-reference: organ tests of the drug-dose", rows=sub.iloc[shown][list(X10_DD)]
                     .reset_index(drop=True), k=k, n_total=total, n_nan=n_nan, path=rel, xref=True, sid="X10",
                     source="converted")


SECTIONS = {"X4": section_x4, "X8": section_x8, "X9": section_x9, "X10": section_x10, "X11": section_x11}
