"""Surface part of package xref (50-reference-xref 8.7; contract 6.2): dossier sections X2, X3, X5, X6 and X7 of
70-surfaces 2.2-2.4, built from the xref files each section names, read through xref_registry, values as stored.

X2: the xref/crossref/gene_pairs rows of the pairs G8 shows (col_lo, col_hi sorted; G8 order), with the
suite_name_rule_gene_pairs columns when that file exists. X3: the token's xref/effects/genes row and cc_share
(xref/effects/cc_share.npy) at the drug-doses of G3 and G4. X5: the drug's xref/crossref/drugs row. X6: DD_lfc and
DD_z (atlas/effects) of each dose of the drug at the cols of tahoe_target_cols and chembl_human_target_cols, first n by
col. X7: the drug's suite_drug_classes rows (only when the file exists). Flags are shown by id."""
import os

import numpy as np
import pandas as pd

from tahoemap import surfaces as S
from tahoemap import xref_registry

CONTRACT = "2.0.0"
CONSUMER = "tahoemap.surface_parts.xref"
EF = "xref/effects"
CR = "xref/crossref"
X2_COLS = ("same_chrom", "distance_bp", "same_strand", "string_score", "n_shared_sets", "shared_hgnc_group",
           "paralogue_identity_max", "pseudogene_name_rule")
X2_SUITE = ("pseudogene_one_digit_stem", "readthrough_name_rule")
X3_COLS = ("cc_slope_s", "cc_slope_g2m", "cc_intercept", "cc_n_fit", "cc_slope_s_W0", "cc_slope_g2m_W0",
           "cc_intercept_W0", "cc_n_fit_W0", "corr_with_s", "corr_with_g2m", "corr_n_wells", "corr_with_s_W0",
           "corr_with_g2m_W0")
X5_COLS = ("targets", "moa-broad", "moa-fine", "human-approved", "clinical-trials", "pubchem_cid", "chembl_parent",
           "chembl_pref_name", "moa_texts", "action_types", "atc_codes", "tahoe_targets", "chembl_human_targets",
           "n_nonhuman_targets", "n_targets_both", "n_tahoe_only", "n_chembl_only", "n_chembl_records",
           "n_chembl_records_moa_unknown")


def _exists(out, rel):
    return os.path.exists(os.path.join(out, *rel.split("/")))


def _read(out, rel, columns=None):
    if not _exists(out, rel):
        raise S.InputAbsent(rel)
    return xref_registry.read(out, rel, CONSUMER, columns)


def _ids(series):
    return frozenset(i for v in pd.Series(series).fillna("").astype(str) for i in v.split(";") if i)


def _n(n, name):
    return None if n is None else n.get(name, S.N_DOSSIER.get(name))


def _g8_partners(out, col, n):
    """col_b of the rows G8 shows, in G8 order."""
    secs = S._run("G8", S._g8, out, col, n, "Partners")
    for s in secs:
        if s.sid == "G8" and not s.absent and "col_b" in s.rows:
            return [int(x) for x in s.rows["col_b"]]
    return []


def section_x2(out: str, key: int, n: dict | None = None) -> S.Section:
    """X2 of token `key`: gene_pairs rows of the pairs G8 shows, in G8 order."""
    title = "Cross-reference: the partners of G8"
    rel = f"{CR}/gene_pairs.parquet"
    part = _g8_partners(out, key, n)
    t = _read(out, rel, ["col_lo", "col_hi"] + list(X2_COLS))
    lo = np.minimum(int(key), np.asarray(part, dtype=np.int64))
    hi = np.maximum(int(key), np.asarray(part, dtype=np.int64))
    want = pd.DataFrame({"col_b": np.asarray(part, dtype=np.int64), "col_lo": lo, "col_hi": hi})
    t = t.astype({"col_lo": np.int64, "col_hi": np.int64})
    rows = want.merge(t, on=["col_lo", "col_hi"], how="inner", sort=False)
    srel = f"{CR}/suite_name_rule_gene_pairs.parquet"
    suite = None
    ids = frozenset()
    if _exists(out, srel):
        st = _read(out, srel, ["col_lo", "col_hi"] + list(X2_SUITE) + ["flag_ids"]).astype(
            {"col_lo": np.int64, "col_hi": np.int64})
        rows = rows.merge(st, on=["col_lo", "col_hi"], how="left", sort=False)
        for c in X2_SUITE:
            rows[c] = rows[c].fillna(False).astype(bool)
        ids = _ids(rows.pop("flag_ids"))
        suite = "suite_list:name_rules"
    rows = rows.drop(columns=["col_lo", "col_hi"]).reset_index(drop=True)
    return S.Section(title=title, rows=rows, k=len(rows), n_total=len(rows), path=rel, flag_ids=ids, xref=True,
                     suite=suite, sid="X2", source="converted")


def section_x3(out: str, key: int, n: dict | None = None) -> list:
    """X3 of token `key`: its xref/effects/genes row, and cc_share at the drug-doses of G3 and G4."""
    rel = f"{EF}/genes.parquet"
    t = _read(out, rel, ["col"] + list(X3_COLS) + ["flag_ids"])
    sub = t.loc[t["col"].astype(np.int64) == int(key)].reset_index(drop=True)
    ids = _ids(sub["flag_ids"])
    first = S.Section(title="Cross-reference: published S / G2M lists and fits", rows=sub[list(X3_COLS)], k=len(sub),
                      n_total=len(sub), path=rel, flag_ids=ids, xref=True, sid="X3", source="converted")
    dds = []
    for sid, fn in (("G3", S._g3), ("G4", S._g4)):
        for s in S._run(sid, fn, out, key, n, sid):
            if not s.absent and "dd" in s.rows:
                dds += [int(x) for x in s.rows["dd"]]
    dds = list(dict.fromkeys(dds))
    srel = f"{EF}/cc_share.npy"
    if dds and _exists(out, srel):
        a = xref_registry.read(out, srel, CONSUMER)
        try:
            vals = np.asarray(a[np.asarray(dds, dtype=np.int64), int(key)], dtype=np.float64)
        finally:
            mm = getattr(a, "_mmap", None)
            if mm is not None:
                mm.close()
            del a
    else:
        vals = np.zeros(0)
    rows = pd.DataFrame({"dd": np.asarray(dds[:len(vals)], dtype=np.int64), "cc_share": vals})
    second = S.Section(title="Cross-reference: cc_share at the G3 / G4 drug-doses", rows=rows, k=len(rows),
                       n_total=len(rows), path=srel, xref=True, sid="X3", source="converted")
    return [first, second]


def section_x5(out: str, key: int, n: dict | None = None) -> S.Section:
    """X5 of drug `key` (drug_rank): its xref/crossref/drugs row as stored."""
    rel = f"{CR}/drugs.parquet"
    t = _read(out, rel, ["drug_rank"] + list(X5_COLS) + ["flag_ids"])
    sub = t.loc[t["drug_rank"].astype(np.int64) == int(key)].reset_index(drop=True)
    return S.Section(title="Cross-reference: drug annotations", rows=sub[list(X5_COLS)], k=len(sub), n_total=len(sub),
                     path=rel, flag_ids=_ids(sub["flag_ids"]), xref=True, sid="X5", source="converted")


def section_x6(out: str, key: int, n: dict | None = None) -> S.Section:
    """X6 of drug `key`: DD_lfc and DD_z of each dose at the target cols of both sources, first n by col."""
    rel = f"{CR}/drugs.parquet"
    t = _read(out, rel, ["drug_rank", "tahoe_target_cols", "chembl_human_target_cols"])
    sub = t.loc[t["drug_rank"].astype(np.int64) == int(key)]
    tc = [int(c) for v in sub["tahoe_target_cols"] for c in (v if v is not None else [])]
    cc = [int(c) for v in sub["chembl_human_target_cols"] for c in (v if v is not None else [])]
    cols = sorted(set(tc) | set(cc))
    shown, k, n_total = S.cap(np.asarray(cols, dtype=np.int64), _n(n, "xref"))
    dd = _read(out, f"{CR}/dds.parquet", ["dd", "drug_rank"])
    dds = np.sort(dd.loc[dd["drug_rank"].astype(np.int64) == int(key), "dd"].to_numpy(np.int64))
    recs = []
    if shown.size and dds.size:
        lfc = S.array_rows(out, "atlas/effects/DD_lfc.npy", dds)[:, shown]
        z = S.array_rows(out, "atlas/effects/DD_z.npy", dds)[:, shown]
        for i, d in enumerate(dds):
            for j, c in enumerate(shown):
                recs.append({"dd": int(d), "col": int(c), "tahoe_target": int(c) in tc, "chembl_target": int(c) in cc,
                             "DD_lfc": float(lfc[i, j]), "DD_z": float(z[i, j])})
    rows = pd.DataFrame(recs, columns=["dd", "col", "tahoe_target", "chembl_target", "DD_lfc", "DD_z"])
    return S.Section(title="Cross-reference: target genes", rows=rows, k=int(k), n_total=int(n_total), path=rel,
                     xref=True, sid="X6", source="converted")


def section_x7(out: str, key: int, n: dict | None = None) -> S.Section:
    """X7 of drug `key`: its suite_drug_classes rows as stored (the file exists only with --with-suite-lists)."""
    rel = f"{CR}/suite_drug_classes.parquet"
    t = _read(out, rel)
    sub = t.loc[t["drug_rank"].astype(np.int64) == int(key)].drop(columns=["drug_rank"]).reset_index(drop=True)
    return S.Section(title="suite_list:drug_classes", rows=sub, k=len(sub), n_total=len(sub), path=rel, xref=True,
                     suite="suite_list:drug_classes", sid="X7", source="converted")


SECTIONS = {"X2": section_x2, "X3": section_x3, "X5": section_x5, "X6": section_x6, "X7": section_x7}
