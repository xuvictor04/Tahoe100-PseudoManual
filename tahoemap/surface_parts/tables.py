"""Surface part of package tables (contract 6.2; 20-tables 11; 70-surfaces 1.2, 2.2-2.4): the converted readers of
the dossier sections G2-G6, D1-D2, P4-P5, P7 and L1-L6.

Each reader takes (out, key of the entity, list sizes n) and returns a `surfaces.Section` built from the converted
tables files only: tables/gene_dd.parquet, line_effects.parquet and drug_line_top.parquet (partitioned by col, read
with `common.read_rows`), drug_line_response.parquet, drugs.parquet, drugdoses.parquet, lines.parquet, wells.parquet,
and the embed/drugs.parquet and embed/drugdoses.parquet columns D1 and D2 name when that file exists. Rows keep the
declared order of 70-surfaces 2.2-2.4 (one value, NaN last, then the entity key); a shown list is capped by
`common.cap_rows` with its k of N (R3); flags are shown by id (R5); labels come from the key tables (R7); each shown
value is followed by the twins its FileSpec declares (`surfaces.with_twins`; D1, R9, request vault--7)."""
import numpy as np
import pandas as pd

from tahoemap import common
from tahoemap import surfaces as S

CONTRACT = "2.0.0"

GENE_DD = "tables/gene_dd.parquet"
LINE_EFFECTS = "tables/line_effects.parquet"
DRUG_LINE_TOP = "tables/drug_line_top.parquet"
DLR = "tables/drug_line_response.parquet"
DRUGS = "tables/drugs.parquet"
DRUGDOSES = "tables/drugdoses.parquet"
LINES = "tables/lines.parquet"
WELLS = "tables/wells.parquet"


def _gene_rows(out, rel, col, columns):
    """Rows of a gene-partitioned tables file for one gene token (common.read_rows; required columns checked)."""
    S.check_inputs(out, rel, columns)
    return common.read_rows(out, rel, list(columns), keys=[int(col)]).reset_index(drop=True)


# ----------------------------------------------------------------------------- gene sections (70-surfaces 2.2)
def g2(out, col, n):
    """Pooled response counts of the token over every drug-dose, from its tables/gene_dd.parquet rows."""
    t = _gene_rows(out, GENE_DD, col, ("col", "dd", "z", "call", "call_unscaled"))
    z = t["z"].to_numpy(dtype=np.float64)
    c = t["call"].to_numpy()
    cu = t["call_unscaled"].to_numpy()
    d = {"n_dd": len(t), "n_call_plus": int(np.sum(c == 1)), "n_call_minus": int(np.sum(c == -1)),
         "n_call_zero": int(np.sum(c == 0)), "n_call_unscaled_plus": int(np.sum(cu == 1)),
         "n_call_unscaled_minus": int(np.sum(cu == -1)), "n_z_gt_0": int(np.sum(z > 0)),
         "n_z_lt_0": int(np.sum(z < 0)), "n_z_eq_0": int(np.sum(z == 0)), "n_z_nan": int(np.sum(np.isnan(z)))}
    return S._one_row("Pooled response counts over every drug-dose", pd.DataFrame([d]),
                      note=f"Counts over the rows of col {col} in {GENE_DD}", path=GENE_DD)


_G34_COLS = ("lfc", "lfc_W0", "fold", "fold_W0", "z", "z_unscaled", "{q}", "{q}_unscaled", "call", "call_unscaled",
             "n_lines_{s}", "n_lines_with_value", "n_lines_{s}_unscaled", "lfc_vs_dmso", "lfc_vs_dmso_W0", "n_wells",
             "flag_ids")


def _g34(out, col, n, sign):
    side = "up" if sign > 0 else "down"
    want = list(S.with_twins([c.format(q=f"log10_q_{side}", s=side) for c in _G34_COLS], GENE_DD, out))
    t = _gene_rows(out, GENE_DD, col, ("col", "dd") + tuple(want))
    z = t["z"].to_numpy(dtype=np.float64)
    sub = t[(z > 0) if sign > 0 else (z < 0)].reset_index(drop=True)
    dds = S._dds(out)
    lab = S._add_labels(sub[["dd"]].copy(), "dd", "dd", out)
    conc = dict(zip(dds["dd"].astype(np.int64), dds["conc"])) if "conc" in dds.columns else {}
    rows = pd.concat([lab.reset_index(drop=True), sub.drop(columns=["dd"]).reset_index(drop=True)], axis=1)
    rows.insert(len(lab.columns), "conc", [conc.get(int(x), np.nan) for x in sub["dd"]])
    title = ("Drug-doses with z > 0, by z descending, then dd" if sign > 0
             else "Drug-doses with z < 0, by z ascending, then dd")
    sec = S._ordered_section(title, rows, "z", "dd", sign > 0, S._nd(n, "drugs"), GENE_DD,
                             note=f"Values: the rows of col {col} in {GENE_DD}; N = rows with z "
                                  f"{'>' if sign > 0 else '<'} 0", level=("dd", "col"), out=out)
    sec.rows = sec.rows.drop(columns=["col"])
    return sec


def g3(out, col, n):
    return _g34(out, col, n, +1)


def g4(out, col, n):
    return _g34(out, col, n, -1)


_G5_COLS = ("baseline_cpm", "expressed", "n_dd_with_value", "n_dd_up", "n_dd_down", "n_dd_up_unscaled",
            "n_dd_down_unscaled", "best_up_dd", "best_up_n_tied", "best_up_lfc", "best_up_lfc_W0", "best_up_z",
            "best_up_z_unscaled", "best_down_dd", "best_down_n_tied", "best_down_lfc", "best_down_lfc_W0",
            "best_down_z", "best_down_z_unscaled", "response_sd", "response_sd_n")


def g5(out, col, n):
    t = _gene_rows(out, LINE_EFFECTS, col, ("col", "line") + S.with_twins(_G5_COLS, LINE_EFFECTS, out))
    t = S._add_labels(t, "line", "line", out)
    v = t["n_dd_up"].to_numpy(dtype=np.float64) + t["n_dd_down"].to_numpy(dtype=np.float64)
    sec = S._ordered_section("Lines, by n_dd_up + n_dd_down descending, then line", t, None, "line", True,
                             S._nd(n, "lines"), LINE_EFFECTS, level=("line", "col"), out=out, value=v)
    sec.rows = sec.rows.drop(columns=["col"])
    return sec


_G6_COLS = ("col", "direction", "rank", "rank_n_tied", "dd", "line", "lfc", "lfc_W0", "z", "z_unscaled", "pooled_lfc",
            "pooled_z", "n_cells_passing", "n_tied_beyond")


def g6(out, col, n):
    t = _gene_rows(out, DRUG_LINE_TOP, col, S.with_twins(_G6_COLS, DRUG_LINE_TOP, out)).drop(columns=["col"])
    t["_d"] = (t["direction"].astype(str) != "up").astype(np.int64)
    t = t.sort_values(["_d", "rank", "dd", "line"], kind="stable").drop(columns=["_d"]).reset_index(drop=True)
    t = S._add_labels(t, "dd", "dd", out)
    t = S._add_labels(t, "line", "line", out)
    shown, k, total = S.cap(np.arange(len(t)), S._nd(n, "single"))
    return S.Section(title="Single (drug-dose, line) cells, direction up then down, by stored rank",
                     rows=t.iloc[shown].reset_index(drop=True), k=k, n_total=total, path=DRUG_LINE_TOP,
                     note="Rows stored per direction: the first TOP_CELLS cells of each direction (tables "
                          "parameter); n_cells_passing = N of the direction; all per-line values: tensor/DDL_z.npy")


# ----------------------------------------------------------------------------- drug and dose sections (2.3)
_D1_COLS = ("n_doses", "n_plates", "doses_share_a_plate", "max_called", "best_dd", "best_dd_n_tied",
            "n_doses_active", "lowest_active_dose_index")


def _drug_row(out, rel, drug_rank, columns):
    S.check_inputs(out, rel, ("drug_rank",) + tuple(columns))
    t = pd.read_parquet(S._abs(out, rel), columns=["drug_rank"] + list(columns))
    return t[t["drug_rank"].astype(np.int64) == int(drug_rank)].reset_index(drop=True)


def d1(out, drug_rank, n):
    t = _drug_row(out, DRUGS, drug_rank, ("drug", "is_vehicle") + S.with_twins(_D1_COLS, DRUGS, out))
    srcs = [DRUGS]
    erel = "embed/drugs.parquet"
    if S._exists(out, erel) and "drug_rank" in S._columns_of(S._abs(out, erel)):
        e = S._table(out, erel, need=("drug_rank",), want=("best_dd", "best_dd_n_tied", "vector_norm", "flag_ids"))
        e = e[e["drug_rank"].astype(np.int64) == int(drug_rank)].reset_index(drop=True)
        t = S._merge_side(t, e, "drug_rank", "embed_")
        srcs.append(erel)
    elif S._exists(out, erel):
        # the e1e107c embed layout (one row per drug, the dose its embed stage chose by its flag rule): not shown,
        # named with its dd as surfaces' own D1 does (review F6; REVIEW-DATA-DOCS-99, -108)
        name = str(t["drug"].iloc[0]) if len(t) else ""
        e = S._drug_rows(out, erel, drug_rank, name, ("dd",))
        dds = ", ".join(str(int(x)) for x in e["dd"].dropna().tolist()) if "dd" in e.columns else ""
        srcs.append(f"{erel} not shown (e1e107c layout: one dose per drug{', dd ' + dds if dds else ''}; D2 shows "
                    "embed/drugdoses.parquet for every dose)")
    return S._one_row("Drug", t, note="Sources: " + "; ".join(srcs), level=("drug_rank",), out=out)


_D2_COLS = ("conc", "unit", "dose_index", "n_wells", "plates", "n_genes_with_value", "n_touching_dd")


def d2(out, drug_rank, n, only=None):
    dr = _drug_row(out, DRUGS, drug_rank, ("dds", "n_called_by_dose", "n_called_by_dose_unscaled"))
    dds = [int(x) for x in dr["dds"].iloc[0]] if len(dr) else []
    by = dict(zip(dds, dr["n_called_by_dose"].iloc[0])) if len(dr) else {}
    byu = dict(zip(dds, dr["n_called_by_dose_unscaled"].iloc[0])) if len(dr) else {}
    keep = [d for d in dds if only is None or d == int(only)]
    S.check_inputs(out, DRUGDOSES, ("dd",) + _D2_COLS)
    t = pd.read_parquet(S._abs(out, DRUGDOSES), columns=["dd"] + list(_D2_COLS))
    t = t[t["dd"].astype(np.int64).isin(keep)].sort_values("dd", kind="stable").reset_index(drop=True)
    t = S._add_labels(t, "dd", "dd", out)
    t["n_called_by_dose"] = [int(by.get(int(d), -1)) for d in t["dd"]]
    t["n_called_by_dose_unscaled"] = [int(byu.get(int(d), -1)) for d in t["dd"]]
    erel = "embed/drugdoses.parquet"
    if S._exists(out, erel):
        e = S._table(out, erel, need=("dd",), want=("n_sig_genes", "n_lines_active", "in_fit", "vector_norm",
                                                     "vector_norm_unscaled", "vector_norm_with_broad", "flag_ids"),
                     key="dd", key_vals=keep)
        t = S._merge_side(t, e, "dd", "embed_")
    sec = S.Section(title="Doses, by conc (dd order)", rows=t, k=len(t), n_total=len(dds), path=DRUGDOSES)
    S._flag_column(sec, out, ("dd",))
    return sec


_DLR_COLS = ("measured", "n_genes_with_value", "n_up", "n_down", "n_genes", "rms_z", "rms_z_unclipped", "rel_log2",
             "sel_z", "log2_rel_abundance", "abundance_z", "response_strength", "response_r")


def _dlr_rows(out, key, value):
    cols = S.with_twins(_DLR_COLS, DLR, out)
    S.check_inputs(out, DLR, ("dd", "line") + cols)
    t = pd.read_parquet(S._abs(out, DLR), columns=["dd", "line"] + list(cols))
    return t[t[key].astype(np.int64) == int(value)].reset_index(drop=True)


def _p45(out, dd, n, by, desc, lst, title):
    t = S._add_labels(_dlr_rows(out, "dd", dd), "line", "line", out)
    sec = S._ordered_section(title, t, by, "line", desc, S._nd(n, lst), DLR, n_total=len(t), level=("dd", "line"),
                             out=out)
    sec.rows = sec.rows.drop(columns=["dd"])
    return sec


def p4(out, dd, n):
    return _p45(out, dd, n, "sel_z", True, "sensitivity", "Lines, by sel_z descending, then line")


def p5(out, dd, n):
    return _p45(out, dd, n, "abundance_z", False, "deplete", "Lines, by abundance_z ascending, then line")


def p7(out, dd, n):
    S.check_inputs(out, DRUGDOSES, ("dd", "wells", "plates"))
    t = pd.read_parquet(S._abs(out, DRUGDOSES), columns=["dd", "wells", "plates"])
    t = t[t["dd"].astype(np.int64) == int(dd)]
    ws = [int(x) for x in t["wells"].iloc[0]] if len(t) else []
    S.check_inputs(out, WELLS, ("w", "plate", "slot", "slot_row", "slot_col", "flag_ids"))
    w = pd.read_parquet(S._abs(out, WELLS), columns=["w", "plate", "slot", "slot_row", "slot_col", "flag_ids"])
    w = w[w["w"].astype(np.int64).isin(ws)].sort_values("w", kind="stable").reset_index(drop=True)
    sec = S.Section(title="Plates and wells, by w", rows=w, k=len(w), n_total=len(ws), path=DRUGDOSES,
                    note=f"Wells: the wells list of dd {dd} in {DRUGDOSES}; columns: {WELLS}")
    S._flag_column(sec, out, ("w",))
    return sec


# ----------------------------------------------------------------------------- line sections (2.4)
_L1_COLS = ("cell_line_id", "cell_name", "depmap_id", "cellosaurus_id", "no_line_id", "n_cells", "reads_total",
            "data_digest", "n_dd_with_abundance", "median_response", "median_response_uncorrected",
            "n_dd_abundance_flag", "n_dd_sel_flag", "flag_ids")


def l1(out, line, n):
    S.check_inputs(out, LINES, ("line",) + _L1_COLS)
    t = pd.read_parquet(S._abs(out, LINES), columns=["line"] + list(_L1_COLS))
    t = t[t["line"].astype(np.int64) == int(line)].reset_index(drop=True)
    cid = str(t["cellosaurus_id"].iloc[0]) if len(t) else ""
    note = f"Cellosaurus: {S.CELLOSAURUS_URL.format(cid)}" if cid and cid != "nan" else ""
    return S._one_row("Line", t, note=note, level=("line",), out=out)


def l2(out, line, n):
    return S._l23(out, line, n, True)


def l3(out, line, n):
    return S._l23(out, line, n, False)


def _l45(out, line, n, by, desc, lst, title):
    vals = S.with_twins(("abundance_z", "log2_rel_abundance", "sel_z", "n_genes", "response_strength"), DLR, out)
    t = _dlr_rows(out, "line", line)[["dd", "line"] + list(vals)]
    t = S._add_labels(t, "dd", "dd", out)
    sec = S._ordered_section(title, t, by, "dd", desc, S._nd(n, lst), DLR, level=("dd", "line"), out=out)
    sec.rows = sec.rows.drop(columns=["line"])
    return sec


def l4(out, line, n):
    return _l45(out, line, n, "abundance_z", False, "deplete", "Drug-doses by abundance_z ascending, then dd")


def l5(out, line, n):
    return _l45(out, line, n, "sel_z", True, "sensitivity", "Drug-doses by sel_z descending, then dd")


def l6(out, line, n):
    cols = ["col", "line", "dd", "direction", "rank"] + list(S.with_twins(("lfc", "z", "pooled_z"), DRUG_LINE_TOP, out))
    S.check_inputs(out, DRUG_LINE_TOP, cols)
    t = common.read_rows(out, DRUG_LINE_TOP, cols)
    t = t[t["line"].astype(np.int64) == int(line)].drop(columns=["line"]).reset_index(drop=True)
    t = S._add_labels(t, "dd", "dd", out)
    t = S._add_labels(t, "gene", "col", out)
    return S._ordered_section("Single cells of the line, by abs(z) descending, then col, dd", t, None, ["col", "dd"],
                              True, S._nd(n, "single"), DRUG_LINE_TOP, value=np.abs(t["z"].to_numpy(np.float64)))


SECTIONS = {"G2": g2, "G3": g3, "G4": g4, "G5": g5, "G6": g6, "D1": d1, "D2": d2, "P4": p4, "P5": p5, "P7": p7,
            "L1": l1, "L2": l2, "L3": l3, "L4": l4, "L5": l5, "L6": l6}
