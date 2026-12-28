#!/usr/bin/env python3
"""test_xref_genotype.py - the genotype part of the xref stage (tahoemap/xref_parts/genotype.py, PART_VERSION 1;
60-validate-genotype 3, 8.2).

    python tests/test_xref_genotype.py [--workdir W] [--seed 0] [--out OUT] [--data D] [--only a,b]

Unit checks (toy records, temporary folders, or the fixture output where the part's files are needed):
locate_paths, records_verbatim, lines_no_record, definitions_all_values, definition_order_label_free,
cooccurrence_values, pseudo_units, pseudo_phi_floor, q_family_memory, test_groups_rows, families, organ_tables,
cset_records, heavy_lines_flag. Output
checks on the seed-0 fixture run of tests/run_tests.py (<W>/out_seed0; skipped when absent): planted_genotype,
pseudo_rate, unit_time_model, no_interpretation.
"""
import argparse
import importlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
import types

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "validate-genotype", "kind": "unit", "required": "land"}
GT = "xref/genotype"


def _G():
    return importlib.import_module("tahoemap.xref_parts.genotype")


def _p(out, *rel):
    return os.path.join(out, *[x for r in rel for x in r.split("/")])


def _pq(out, rel, columns=None):
    return pd.read_parquet(_p(out, rel), columns=columns)


def _need_out(ctx):
    if not ctx.out:
        raise H.Skip("no fixture output (run tests/run_tests.py --seed 0 first)")
    if not os.path.exists(_p(ctx.out, f"{GT}/units.parquet")):
        raise H.Skip("the fixture output has no genotype part")
    return ctx.out


def _flags_normal(out):
    st = json.load(open(_p(out, "stages/xref.json"), encoding="utf-8")).get("flags_mode") or {}
    return st.get("flags", "normal") == "normal" and st.get("thresholds", "normal") == "normal"


def _records(rows):
    """A records frame (3.2 columns) from (line, gene, zygosity, variant type, change, inferred effect, gene type,
    organ) tuples."""
    G = _G()
    recs = []
    for ln, g, z, vt, ch, inf, gt, org in rows:
        recs.append({"line": ln, "line_tie": ln, "matched_by": 1, "record_digest": "", "n_identical": 1,
                     "meta_cell_name": "", "meta_cellosaurus_id": "", "meta_depmap_id": "", "organ": org,
                     "rec_gene": g, "rec_zygosity": z, "rec_variant_type": vt, "rec_change": ch, "rec_infer_dm": inf,
                     "rec_gene_type_dm": gt, "cols": np.array([hash(g) % 50], np.int32)})
    del G
    return pd.DataFrame(recs)


TOY = [(0, "KRAS", "Het", "Missense", "p.G12C", "GoF", "Oncogene", "Lung"),
       (1, "KRAS", "Het", "Missense", "p.G12D", "GoF", "Oncogene", "Lung"),
       (2, "KRAS", "Hom", "Missense", "p.G13D", "GoF", "Oncogene", "Bowel"),
       (3, "TP53", "Hom", "Missense", "p.R273H", "LoF", "Suppressor", "Bowel"),
       (4, "TP53", "Het", "Frameshift", "p.S90fs", "LoF", "Suppressor", "Lung"),
       (5, "TP53", "Het", "Missense", "p.T125T", "", "Suppressor", "Breast"),
       (6, "APC", "Het", "Stopgain", "p.E853*", "LoF", "Suppressor", "Bowel"),
       (7, "", "", "", "", "", "", "Bowel")]


# ============================================================================== unit checks
def locate_paths(ctx):
    """file_index.json with Windows paths and a data_dir re-rooted on --data; duplicates by normcase / realpath;
    statuses not_found and unreadable recorded; no fallback to the lines.csv drivers text (DIRECTION-19, -20)."""
    G = _G()
    with tempfile.TemporaryDirectory() as d:
        data = _p(d, "data")
        os.makedirs(_p(data, "metadata"))
        pd.DataFrame({"cell_name": ["A"]}).to_parquet(_p(data, "metadata/cell_line_metadata.parquet"))
        out = _p(d, "out")
        os.makedirs(_p(out, "atlas"))
        fi = {"data_dir": "C:\\data", "cell_line": ["C:\\data\\metadata\\cell_line_metadata.parquet",
                                                    "C:/data/metadata/cell_line_metadata.parquet"]}
        json.dump(fi, open(_p(out, "atlas/file_index.json"), "w"))
        loc = G.locate_metadata(out, data)
        n_found = len(loc["paths"])
        nf = G.locate_metadata(out, _p(d, "empty"))
        with open(_p(data, "bad.parquet"), "w") as fh:
            fh.write("not a parquet file")
        bad = {"status": "read", "paths": [_p(data, "bad.parquet")], "candidates": [], "error": ""}
        meta = G.read_metadata(bad)
    ok = n_found == 1 and nf["status"] == "not_found" and meta is None and bad["status"] == "unreadable" and \
        bad["error"]
    src = open(os.path.join(REPO, "tahoemap", "xref_parts", "genotype.py"), encoding="utf-8").read()
    no_drivers = "drivers" not in re.sub(r'""".*?"""', "", src, flags=re.S)
    return ok and no_drivers, (f"Windows paths re-rooted on --data: {n_found} file; not_found {nf['status']}; "
                               f"unreadable recorded: {bad['status']} ({bad['error'][:40]}); no drivers fallback: "
                               f"{no_drivers}")


def records_verbatim(ctx):
    """Every metadata row is a record (empty gene included); no value rewritten (CORE-91); the join by Cellosaurus
    id, then by cell name (matched_by; DIRECTION-44); the source columns read from XREF_SOURCE_COLUMNS."""
    G = _G()
    lines = pd.DataFrame({"line": [0, 1, 2], "cell_line_id": ["CVCL_1", "CVCL_2", ""], "no_line_id": [False, False,
                                                                                                      True],
                          "cell_name": ["A-1", "B 2", ""]})
    meta = pd.DataFrame({"cell_name": ["A-1", " b 2 ", "C"], "Cell_ID_Cellosaur": ["CVCL_1", "CVCL_X", "CVCL_Z"]})
    ln, how = G.join_lines(meta, lines)
    ok_join = list(ln) == [0, 1, -1] and list(how) == [1, 2, 0]
    if not ctx.out or not os.path.exists(_p(ctx.out, f"{GT}/records.parquet")):
        return ok_join, f"toy join {list(ln)} by {list(how)}; no fixture output"
    out = ctx.out
    from tahoemap import xref_registry
    m = pd.read_parquet(_p(ctx.data, "metadata/cell_line_metadata.parquet"))
    rec = _pq(out, f"{GT}/records.parquet")
    src = xref_registry.XREF_SOURCE_COLUMNS["cell_line"]

    def txt(v):
        return "" if v is None or (isinstance(v, float) and math.isnan(v)) or pd.isna(v) else str(v)
    want = sorted(tuple(txt(v) for v in r) for r in m[list(src)].itertuples(index=False))
    got = sorted(tuple(r) for r in rec[list(G.OUT_FIELDS)].itertuples(index=False))
    return ok_join and want == got and len(rec) == len(m), (f"toy join {list(ln)} by {list(how)}; {len(rec)} records "
                                                           f"of {len(m)} metadata rows; fields as recorded: "
                                                           f"{want == got}")


def lines_no_record(ctx):
    """Lines without a record have recorded False and empty fields; no genotype word anywhere under xref/genotype/
    (TABLES-43, TESTS-62, -93)."""
    G = _G()
    rec = _records(TOY)
    lines, _organs = G.lines_table(rec[rec["rec_gene"] != ""], 10)
    toy = bool((~lines.loc[lines["line"] >= 7, "recorded"]).all())
    if not ctx.out or not os.path.exists(_p(ctx.out, f"{GT}/lines.parquet")):
        return toy, "toy only"
    out = ctx.out
    gl = _pq(out, f"{GT}/lines.parquet")
    nr = gl[~gl["recorded"]]
    empty = bool((nr["organ"] == "").all() and (nr["n_records"] == 0).all())
    words = []
    for dp, _ds, fs in os.walk(_p(out, GT)):
        for f in fs:
            if f.endswith(".parquet"):
                df = pd.read_parquet(os.path.join(dp, f))
                for c in df.columns:
                    if df[c].dtype == object:
                        for v in df[c].astype(str).unique()[:5000]:
                            if re.search(r"(?i)wild[- ]type|presum|knock-?out", v):
                                words.append((f, c, v))
    return toy and empty and not words, f"{len(nr)} lines without a record (empty fields: {empty}); genotype " \
                                        f"words found {words[:3]}"


def definitions_all_values(ctx):
    """Every recorded value is a definition, sizes 1 included; the codon rule on p.G12C, G12C, p.T125T (none),
    p.S90fs (none) (DIRECTION-06, -46; TESTS-127); suite hotspots only with the option."""
    G = _G()
    cod = [G.change_codon(x) for x in ("p.G12C", "G12C", "p.T125T", "p.S90fs")]
    ok_cod = cod[0] == ("G", 12, "C") and cod[1] == ("G", 12, "C") and cod[2] is None and cod[3] is None
    rec = _records(TOY)
    recorded = np.zeros(8, bool)
    recorded[:7] = True
    d0 = G.definitions(rec[rec["line"] < 7], recorded, 8, False)
    d1 = G.definitions(rec[rec["line"] < 7], recorded, 8, True)
    k = d0.groupby("kind").size().to_dict()
    want_changes = 7
    kr = d0[(d0["gene_text"] == "KRAS") & (d0["kind"] == 5)]
    return ok_cod and int(k.get(4, 0)) == want_changes and int((d0["n_alt"] == 1).sum()) > 0 and \
        set(kr["value_text"]) == {"G12", "G13"} and int((d1["kind"] == 7).sum()) == 1 and \
        int((d0["kind"] == 7).sum()) == 0, (f"codons {cod}; definitions by kind {k}; KRAS codons "
                                            f"{sorted(kr['value_text'])}; hotspot definitions with the option "
                                            f"{int((d1['kind'] == 7).sum())}, without {int((d0['kind'] == 7).sum())}")


def definition_order_label_free(ctx):
    """Renaming genes and permuting the records leaves geno_unit and the line sets unchanged; the definitions of one
    unit form one tie group (DIRECTION-42, -45)."""
    G = _G()
    rec = _records(TOY)
    rec = rec[rec["line"] < 7]
    recorded = np.zeros(8, bool)
    recorded[:7] = True
    a = G.definitions(rec, recorded, 8, False)
    ren = {"KRAS": "ZZ1", "TP53": "AA2", "APC": "MM3"}
    r2 = rec.sample(frac=1.0, random_state=3).copy()
    r2["rec_gene"] = r2["rec_gene"].map(ren)
    b = G.definitions(r2, recorded, 8, False)
    ua = sorted((tuple(x), tuple(y)) for x, y in zip(a["alt_lines"], a["cmp_lines"]))
    ub = sorted((tuple(x), tuple(y)) for x, y in zip(b["alt_lines"], b["cmp_lines"]))
    gu_a = [tuple(r) for r in a[["geno_unit", "n_alt", "n_cmp"]].drop_duplicates().itertuples(index=False)]
    gu_b = [tuple(r) for r in b[["geno_unit", "n_alt", "n_cmp"]].drop_duplicates().itertuples(index=False)]
    ties = bool((a["def_tie"] == a["geno_unit"]).all())
    return ua == ub and gu_a == gu_b and ties, f"{len(a)} definitions, {a['geno_unit'].nunique()} units; line sets " \
                                               f"equal {ua == ub}; geno_unit sizes equal {gu_a == gu_b}"


def cooccurrence_values(ctx):
    """Jaccard and phi on a toy with two genes recorded in the same lines; the flags G3, G4 set from the values only
    (DIRECTION-48)."""
    G = _G()
    rows = [(i, g, "Het", "Missense", "p.A1B", "LoF", "Suppressor", "Lung") for i in range(4) for g in ("X1", "X2")]
    rows += [(i, "X3", "Het", "Missense", "p.A1B", "LoF", "Suppressor", "Lung") for i in range(4, 8)]
    rec = _records(rows)
    recorded = np.ones(10, bool)
    recorded[8:] = False
    d = G.definitions(rec, recorded, 10, False)
    co = G.cooccurrence(d, 10)
    k0 = d.index[(d["kind"] == 0) & (d["gene_text"] == "X1")][0]
    ok_toy = co["max_jaccard_other"][k0] == 1.0
    if not ctx.out or not os.path.exists(_p(ctx.out, f"{GT}/definitions.parquet")) or not _flags_normal(ctx.out):
        return ok_toy, f"toy Jaccard {co['max_jaccard_other'][k0]}, phi {co['min_phi_other'][k0]}"
    out = ctx.out
    df = _pq(out, f"{GT}/definitions.parquet")
    m3 = np.load(_p(out, f"{GT}/flags/geno_def_other_gene_jaccard_ge.npy"))
    m4 = np.load(_p(out, f"{GT}/flags/geno_def_other_gene_phi_le.npy"))
    with np.errstate(invalid="ignore"):
        w3 = df["max_jaccard_other"].to_numpy(np.float64) >= 0.5
        w4 = df["min_phi_other"].to_numpy(np.float64) <= -0.5
    return ok_toy and np.array_equal(m3, w3) and np.array_equal(m4, w4), \
        f"toy Jaccard {co['max_jaccard_other'][k0]}; G3 {int(m3.sum())}, G4 {int(m4.sum())} set from the values"


def pseudo_units(ctx):
    """Seeds from sizes and the index: the same draws on two calls and whatever the gene names; accepted draws below
    both phi cuts."""
    G = _G()
    rec = _records(TOY)
    rec = rec[rec["line"] < 7]
    recorded = np.zeros(8, bool)
    recorded[:7] = True
    d = G.definitions(rec, recorded, 8, False)
    U = G.units(d)
    a = G.pseudo_units(U, None, 8, recorded)
    b = G.pseudo_units(U, None, 8, recorded)
    same = a[["n_alt", "n_cmp", "pseudo_draw"]].equals(b[["n_alt", "n_cmp", "pseudo_draw"]]) and all(
        np.array_equal(x, y) for x, y in zip(a["alt_lines"], b["alt_lines"]))
    acc = a[a["accepted"]]
    below = bool((acc["max_abs_phi"] < max(G.PSEUDO_PHI, G.PSEUDO_PHI_CSET)).all())
    if ctx.out and os.path.exists(_p(ctx.out, f"{GT}/units.parquet")):
        u = _pq(ctx.out, f"{GT}/units.parquet")
        pu = u[u["unit_class"] == 1]
        info = f"; fixture: {len(pu)} pseudo units, {int(pu['accepted'].sum())} accepted, max abs phi median " \
               f"{float(pu['max_abs_phi'].median()) if len(pu) else float('nan'):.3f}"
    else:
        info = ""
    return same and below and len(a) == G.N_PSEUDO, f"toy {len(a)} pseudo units, same draws {same}, accepted " \
                                                    f"{len(acc)} below the cuts {below}{info}"


def _sim_units(G, L=50, n_genes=300, seed=0):
    """Definition units of simulated metadata (review VG-R4): L lines, L // 15 without a record, genes with
    Zipf-distributed line counts plus value sub-definitions (half of the lines of a gene with >= 4)."""
    rng = np.random.default_rng(seed)
    recorded = np.ones(L, bool)
    recorded[:L // 15] = False
    rec = np.flatnonzero(recorded)
    rows = []
    for _ in range(n_genes):
        k = int(min(len(rec) - 2, max(1, rng.zipf(1.6))))
        alt = np.sort(rng.choice(rec, k, replace=False))
        rows.append((alt, np.setdiff1d(rec, alt)))
    for alt, cmp_ in list(rows):
        if alt.size >= 4:
            rows.append((np.sort(rng.choice(alt, alt.size // 2, replace=False)), cmp_))
    uniq = {}
    for a, c in rows:
        uniq.setdefault((tuple(a), tuple(c)), (a, c))
    U = pd.DataFrame({"alt_lines": [v[0].astype(np.int32) for v in uniq.values()],
                      "cmp_lines": [v[1].astype(np.int32) for v in uniq.values()]})
    U["n_alt"] = U["alt_lines"].map(len).astype(np.int16)
    U["n_cmp"] = U["cmp_lines"].map(len).astype(np.int16)
    U = U.sort_values(["n_alt", "n_cmp"]).reset_index(drop=True)
    U["testable"] = (U["n_alt"] >= 2) & (U["n_cmp"] >= 2)
    for c, v in (("geno_unit", 0), ("unit_class", 0), ("n_defs", 1), ("first_def", 0), ("pseudo_draw", -1)):
        U[c] = v
    U["accepted"] = False
    U["max_abs_phi"] = np.nan
    return U, recorded


def pseudo_phi_floor(ctx):
    """Why no pseudo unit is accepted (3.5; review VG-R4): a draw of 2 alt lines sharing one line with a testable
    definition unit of 2 alt lines, over R recorded lines, has phi = (R - 4) / (2 (R - 2)), above PSEUDO_PHI for every
    R >= 8 (genotype.phi_vec); every pseudo unit not accepted has max_abs_phi >= PSEUDO_PHI. Simulated metadata of
    50 lines (3 seeds) gives the accepted count and the max_abs_phi distribution the delivery reports."""
    G = _G()
    bad = []
    for R in range(8, 61):
        a1, a0 = np.zeros(R, bool), np.zeros(R, bool)
        a1[[0, 1]] = True
        a0[2:] = True
        b1, b0 = np.zeros(R, bool), np.zeros(R, bool)
        b1[[1, 2]] = True
        b0[[0] + list(range(3, R))] = True
        v = float(G.phi_vec(a1, a0, b1[None, :], b0[None, :])[0])
        if not (np.isclose(abs(v), (R - 4) / (2 * (R - 2))) and abs(v) > G.PSEUDO_PHI):
            bad.append((R, v))
    sims = []
    for seed in (0, 1, 2):
        U, recorded = _sim_units(None, seed=seed)
        P = G.pseudo_units(U, None, 50, recorded)
        inc = bool((P.loc[~P["accepted"], "max_abs_phi"] >= G.PSEUDO_PHI).all())
        sims.append((int(U["testable"].sum()), int(P["accepted"].sum()), len(P),
                     float(P["max_abs_phi"].min()), float(P["max_abs_phi"].median()), inc))
    ok = not bad and all(x[5] for x in sims)
    return ok, (f"phi of a 2-line draw sharing one line with a 2-line unit: (R - 4) / (2 (R - 2)) > {G.PSEUDO_PHI} "
                f"for R 8..60 ({len(bad)} differ; R 47: {43 / 90:.3f}); simulated 50 lines: "
                + "; ".join(f"{t} testable units, {k} of {n} accepted, max_abs_phi min {mn:.3f} median {md:.3f}"
                            for t, k, n, mn, md, _i in sims))


def q_family_memory(ctx):
    """_q_families (3.6; review VG-R3) traced on synthetic p arrays: the peak is at most 1.10 x need_part's phase Q
    holds (U_g G (8 + 4) + U_d G Q_BH_BYTES; the modules are their own hold) + 4 MB (measured slope 28.7 B per
    unit x gene at G 4,000 and 40,000 against the formula's 29.5)."""
    import tracemalloc
    from tahoemap import common
    G = _G()
    Ug, Gn, D, nps = 64, 4000, 50, 8
    d = tempfile.mkdtemp(prefix="vg_q_")
    try:
        rng = np.random.default_rng(0)
        for k in G.KINDS:
            n = Gn if k in G.GENE_KINDS else D
            os.makedirs(_p(d, f"{GT}/{k}"), exist_ok=True)
            for nm in ("log10_p", "log10_p_uncorrected", "log10_p_strat"):
                if nm == "log10_p_uncorrected" and "log10_q_uncorrected" not in G._arrays_spec(k):
                    continue
                np.save(_p(d, f"{GT}/{k}/{nm}.npy"), np.log10(rng.random((Ug, n))).astype(np.float32))
        U = pd.DataFrame({"unit_class": np.r_[np.zeros(Ug - nps, np.int8), np.ones(nps, np.int8)]})
        keep = dict(G._READ_PARAMS)
        G._READ_PARAMS["Q_CUT"] = 0.1
        tracemalloc.start()
        try:
            G._q_families(d, U, {"phase_minutes": {}})
            pk = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
            G._READ_PARAMS.clear()
            G._READ_PARAMS.update(keep)
    finally:
        H.remove_tree(d)
    hold = Ug * Gn * 12 + (Ug - nps) * Gn * G.Q_BH_BYTES
    lim = 1.10 * hold + 4e6                     # the scale rule's 1.10 x; 4 MB: the fixed buffers of a small run
    return pk <= lim, (f"U_g {Ug}, G {Gn}: traced peak {pk / 1e6:.2f} MB, phase Q hold {hold / 1e6:.2f} MB "
                       f"(limit {lim / 1e6:.2f} MB)")


def test_groups_rows(ctx):
    """The response row of a unit equals comparisons.test_groups called directly on its sides; the stratified call
    uses the organ codes (by smallest line key) as strata."""
    out = _need_out(ctx)
    from tahoemap import comparisons
    G = _G()
    u = _pq(out, f"{GT}/units.parquet")
    t = u[u["testable"]].iloc[0]
    g = int(t["geno_unit"])
    r = comparisons.test_groups(out, [(np.asarray(t["alt_lines"]), np.asarray(t["cmp_lines"]))],
                                kinds=("response",), seed_parts=(1,))["response"]
    T = np.load(_p(out, f"{GT}/response/T.npy"))[g]
    lines = _pq(out, f"{GT}/lines.parquet")
    strata = G.strata_codes(lines, len(lines))
    rs = comparisons.test_groups(out, [(np.asarray(t["alt_lines"]), np.asarray(t["cmp_lines"]))],
                                 kinds=("response",), strata=strata, seed_parts=(2,))["response"]
    Ts = np.load(_p(out, f"{GT}/response/T_strat.npy"))[g]
    a = r.sort_values("target")["T"].to_numpy(np.float32)
    b = rs.sort_values("target")["T"].to_numpy(np.float32)
    org = _pq(out, f"{GT}/organs.parquet")
    first = [int(np.min(x)) for x in org["lines"]]
    order_ok = first == sorted(first)
    # with the arrays of comparisons.test_context passed as ctx (request validate-genotype--7): the same rows, also
    # when the context is reused by a second call
    cc = comparisons.test_context(out)
    grp = [(np.asarray(t["alt_lines"]), np.asarray(t["cmp_lines"]))]
    rc = comparisons.test_groups(out, grp, kinds=("response",), seed_parts=(1,), ctx=cc)["response"]
    rsc = comparisons.test_groups(out, grp, kinds=("response",), strata=strata, seed_parts=(2,), ctx=cc)["response"]
    rc2 = comparisons.test_groups(out, grp, kinds=("response",), seed_parts=(1,), ctx=cc)["response"]
    ctx_ok = all(x.reset_index(drop=True).equals(y.reset_index(drop=True)) for x, y in ((rc, r), (rsc, rs), (rc2, r)))
    ok = np.array_equal(a, T, equal_nan=True) and np.array_equal(b, Ts, equal_nan=True) and order_ok and ctx_ok
    return ok, (f"unit {g}: T equal {np.array_equal(a, T, equal_nan=True)}, T_strat equal "
                f"{np.array_equal(b, Ts, equal_nan=True)}; organ codes by smallest line key {order_ok}; rows with ctx "
                f"(and reused) equal to the rows without {ctx_ok}")


def unit_time_model(ctx):
    """The genotype part's time per unit (4.3, VALIDATE-GENOTYPE-N06; review VG-R2): one Monte Carlo unit's two
    comparisons.test_groups calls over all G gene targets and over G / 4 (best of 3 each) on the fixture; the time
    grows with the targets (ratio 1.1-10 for 4 x the targets; a fixed load cost is part of each call), and the detail
    extrapolates per gene target to common.REAL_DIMS.G x U_g 460 (the bound itself is checked by the scale run)."""
    out = _need_out(ctx)
    from math import comb
    from tahoemap import common, comparisons
    G_ = _G()
    u = _pq(out, f"{GT}/units.parquet")
    u = u[u["testable"].to_numpy(bool)]
    mc = [r for _, r in u.iterrows()
          if comb(int(r["n_alt"]) + int(r["n_cmp"]), int(r["n_alt"])) > comparisons.PERMS + 1]
    if not mc:
        raise H.Skip("no Monte Carlo unit on this output")
    r = mc[0]
    groups = [(np.asarray(r["alt_lines"]), np.asarray(r["cmp_lines"]))]
    lines = _pq(out, f"{GT}/lines.parquet")
    strata = G_.strata_codes(lines, len(lines))
    Gn = int(np.load(_p(out, "comparisons/gene_line/side.npy"), mmap_mode="r").shape[0])
    import scipy.stats  # noqa: F401  (import time not counted)
    tt = {}
    for n in (max(1, Gn // 4), Gn):
        tg = {"response": np.arange(n), "baseline": np.arange(n)}
        best = float("inf")
        for _ in range(3):
            t = time.time()
            comparisons.test_groups(out, groups, kinds=G_.KINDS, targets=tg, strata=None, seed_parts=(1,))
            comparisons.test_groups(out, groups, kinds=G_.KINDS, targets=tg, strata=strata, seed_parts=(2,))
            best = min(best, time.time() - t)
        tt[n] = best
    lo, hi = tt[max(1, Gn // 4)], tt[Gn]
    per = (hi - lo) / max(1, Gn - Gn // 4)
    real_h = per * common.REAL_DIMS.G * 460 / 3600.0
    ratio = hi / lo if lo > 0 else float("inf")
    return 1.1 <= ratio <= 10.0, (f"unit {int(r['geno_unit'])} ({int(r['n_alt'])} vs {int(r['n_cmp'])} lines): "
                                 f"{tt[max(1, Gn // 4)]:.2f} s at {Gn // 4} targets, {hi:.2f} s at {Gn} (ratio "
                                 f"{ratio:.1f}); {per * 1e3:.3f} ms per gene target: about {real_h:.1f} h for 460 "
                                 f"units at G {common.REAL_DIMS.G} on this machine (N06 bound 1 h: request "
                                 f"validate-genotype--8)")


def families(ctx):
    """Definition and pseudo units are separate BH families; log10_q_unit is the BH of each unit's row."""
    out = _need_out(ctx)
    from tahoemap import common
    u = _pq(out, f"{GT}/units.parquet", ["geno_unit", "unit_class"]).sort_values("geno_unit")
    fam = u["unit_class"].to_numpy()
    bad = 0
    for kind in ("response", "selectivity"):
        P = np.load(_p(out, f"{GT}/{kind}/log10_p.npy")).astype(np.float64)
        Q = np.load(_p(out, f"{GT}/{kind}/log10_q.npy"))
        Qu = np.load(_p(out, f"{GT}/{kind}/log10_q_unit.npy"))
        for f in (0, 1):
            rows = np.flatnonzero(fam == f)
            if rows.size:
                q = common.bh_log10(P[rows].reshape(-1)).reshape(rows.size, -1).astype(np.float32)
                bad += not np.array_equal(q, Q[rows], equal_nan=True)
        for i in range(0, P.shape[0], max(1, P.shape[0] // 10)):
            bad += not np.array_equal(common.bh_log10(P[i]).astype(np.float32), Qu[i], equal_nan=True)
    return bad == 0, f"{len(u)} units ({int((fam == 1).sum())} pseudo): {bad} families or rows differ"


def organ_tables(ctx):
    """Every organ row of every group (k = 0 included): rows = (U_g + S0) x Q; the chi-square Monte Carlo p seeded by
    sizes (a recomputed group equals its rows)."""
    out = _need_out(ctx)
    G = _G()
    og = _pq(out, f"{GT}/organ_groups.parquet")
    u = _pq(out, f"{GT}/units.parquet")
    org = _pq(out, f"{GT}/organs.parquet")
    cs = _pq(out, "comparisons/line_sets.parquet", ["cset", "set_kind", "lines_low", "lines_other"])
    cs = cs[cs["set_kind"] == 0]
    Q = len(org)
    lines = _pq(out, f"{GT}/lines.parquet")
    oc = lines.sort_values("line")["organ_code"].to_numpy(np.int64)
    t = u.iloc[0]
    rows = G.organ_group_rows(0, int(t["geno_unit"]), t["alt_lines"], t["cmp_lines"], oc, Q)
    got = og[(og["group_kind"] == 0) & (og["group"] == int(t["geno_unit"]))]
    same = all(np.isclose(float(r[10]), float(g), equal_nan=True) for r, g in zip(rows, got["log10_p_chi2"])) and \
        [int(r[3]) for r in rows] == got["k"].tolist()
    return len(og) == (len(u) + len(cs)) * Q and same and bool((og["k"] == 0).any()), \
        f"{len(og)} rows = ({len(u)} + {len(cs)}) x {Q}; recomputed group equal: {same}"


def cset_records(ctx):
    """The low-side record counts of cset_records equal a direct count."""
    out = _need_out(ctx)
    cr = _pq(out, f"{GT}/cset_records.parquet")
    cs = _pq(out, "comparisons/line_sets.parquet", ["cset", "set_kind", "lines_low", "lines_other", "genes"])
    cs = cs[cs["set_kind"] == 0].set_index("cset")
    rec = _pq(out, f"{GT}/records.parquet")
    rec = rec[rec["line"] >= 0]
    lines = _pq(out, f"{GT}/lines.parquet").set_index("line")
    bad = 0
    for _, r in cr.iterrows():
        c = cs.loc[int(r["cset"])]
        lo = set(int(x) for x in c["lines_low"])
        genes = set(int(x) for x in c["genes"])
        hit = {int(ln) for ln, cl in zip(rec["line"], rec["cols"]) if genes & set(int(x) for x in cl)}
        bad += int(r["n_low_gene_record"]) != len(hit & lo)
        bad += int(r["n_low_recorded"]) != int(lines.loc[sorted(lo), "recorded"].sum())
    return bad == 0 and len(cr) == len(cs), f"{len(cr)} sets: {bad} counts differ"


def heavy_lines_flag(ctx):
    """G1 line_gene_records_ge and G2 geno_unit_heavy_lines_ratio_ge from the values (DIRECTION-49, VAULT-139)."""
    out = _need_out(ctx)
    if not _flags_normal(out):
        raise H.Skip("flag test mode in force")
    lines = _pq(out, f"{GT}/lines.parquet")
    m1 = np.load(_p(out, f"{GT}/flags/line_gene_records_ge.npy"))
    w1 = lines.sort_values("line")["n_genes_recorded"].to_numpy() >= 15
    u = _pq(out, f"{GT}/units.parquet").sort_values("geno_unit")
    ha = np.array([int(m1[np.asarray(a, np.int64)].sum()) for a in u["alt_lines"]])
    hc = np.array([int(m1[np.asarray(c, np.int64)].sum()) for c in u["cmp_lines"]])
    with np.errstate(invalid="ignore", divide="ignore"):
        w2 = (ha >= 2) & (ha / u["n_alt"].to_numpy() >= 2.0 * hc / u["n_cmp"].to_numpy())
    m2 = np.load(_p(out, f"{GT}/flags/geno_unit_heavy_lines_ratio_ge.npy"))
    return np.array_equal(m1, w1) and np.array_equal(m2, w2) and np.array_equal(u["n_alt_heavy"].to_numpy(), ha), \
        f"G1 {int(m1.sum())} lines; G2 {int(m2.sum())} units; n_alt_heavy from the line flag"


# ============================================================================== output checks
def _dd_of(out, drug, doses):
    k = _pq(out, "atlas/effects/keys/dds.parquet", ["dd", "drug", "conc"])
    k = k[(k["drug"] == drug) & k["conc"].round(6).isin([round(float(x), 6) for x in doses])]
    return k["dd"].to_numpy(np.int64)


def _line_of(out, names):
    kl = _pq(out, "atlas/effects/keys/lines.parquet", ["line", "cell_line_id"])
    lc = pd.read_csv(_p(out, "atlas/effects/lines.csv"), dtype=str, keep_default_na=False)
    m = dict(zip(lc["cell_name"], lc["cell_line_id"]))
    ids = {m.get(n) for n in names}
    return set(kl.loc[kl["cell_line_id"].isin(ids), "line"].astype(int))


def planted_genotype(ctx):
    """The KRAS codon-12 plant: the unit of the KRAS codon definition (kind 5, G12) has log10_q < log10(Q_CUT) in
    selectivity/ at the planted drug-doses; the TP53 any-record unit at the planted response tokens in response/."""
    out = _need_out(ctx)
    pl = (ctx.truth.get("plants") or {}).get("validate_genotype") or {}
    if not pl:
        raise H.Skip("no plants.validate_genotype in the truth")
    q = json.load(open(_p(out, "atlas/effects/info.json"), encoding="utf-8"))["parameters"]["Q_CUT"]
    lc = math.log10(q)
    d = _pq(out, f"{GT}/definitions.parquet")
    k = pl["kras_codon12_selectivity"]
    kd = d[(d["gene_text"] == k["gene"]) & (d["kind"] == 5) & (d["value_text"] == k["codon"])]
    res = []
    ok = True
    if not len(kd):
        return False, "no KRAS codon-12 definition"
    g = int(kd["geno_unit"].iloc[0])
    alt = set(int(x) for x in kd["alt_lines"].iloc[0])
    dds = _dd_of(out, k["drug"], k["doses"])
    sq = np.load(_p(out, f"{GT}/selectivity/log10_q.npy"))[g, dds]
    sp = np.load(_p(out, f"{GT}/selectivity/log10_p.npy"))[g, dds]
    sT = np.load(_p(out, f"{GT}/selectivity/T.npy"))[g]
    rank = [int(np.sum(np.abs(np.nan_to_num(sT)) > abs(float(sT[x])))) + 1 for x in dds]
    ok &= bool(np.all(sq < lc)) and alt == _line_of(out, k["lines"])
    res.append(f"KRAS G12 unit {g} ({len(alt)} lines = planted {alt == _line_of(out, k['lines'])}): selectivity at "
               f"dd {dds.tolist()} log10_p {np.round(sp, 2).tolist()}, log10_q {np.round(sq, 2).tolist()}, |T| rank "
               f"{rank} of {sT.size}")
    t = pl["tp53_record_response"]
    td = d[(d["gene_text"] == t["gene"]) & (d["kind"] == 0)]
    if len(td):
        g2 = int(td["geno_unit"].iloc[0])
        kg = _pq(out, "atlas/effects/keys/genes.parquet", ["col", "token_id"])
        cols = kg.loc[kg["token_id"].isin([x for x in t["token_ids"] if x is not None]), "col"].to_numpy(np.int64)
        rq = np.load(_p(out, f"{GT}/response/log10_q.npy"))[g2, cols]
        rp = np.load(_p(out, f"{GT}/response/log10_p.npy"))[g2, cols]
        ok &= bool(np.all(rq < lc))
        res.append(f"TP53 any-record unit {g2}: response at {len(cols)} planted tokens log10_p "
                   f"{np.round(rp, 2).tolist()}, log10_q {np.round(rq, 2).tolist()}")
    else:
        ok = False
        res.append("no TP53 any-record definition")
    return ok, "; ".join(res) + f" (cut log10 {lc:.2f})"


def pseudo_rate(ctx):
    """The pseudo family's share of q < Q_CUT is at most 2 x Q_CUT on the fixture."""
    out = _need_out(ctx)
    q = json.load(open(_p(out, "atlas/effects/info.json"), encoding="utf-8"))["parameters"]["Q_CUT"]
    u = _pq(out, f"{GT}/units.parquet", ["geno_unit", "unit_class"]).sort_values("geno_unit")
    rows = np.flatnonzero(u["unit_class"].to_numpy() == 1)
    k = n = 0
    for kind in ("response", "baseline", "cells", "selectivity"):
        Q = np.load(_p(out, f"{GT}/{kind}/log10_q.npy"))[rows]
        with np.errstate(invalid="ignore"):
            k += int(np.sum(Q < math.log10(q)))
        n += int(np.isfinite(Q).sum())
    share = k / n if n else float("nan")
    return (n > 0 and share <= 2 * q), f"{k} of {n} pseudo-unit tests with q < {q} (share {share:.4f}, limit {2 * q})"


def no_interpretation(ctx):
    """No BANNED_WORDS in any text unit of xref/genotype/ (values written by the part, source text excepted:
    record fields are quoted as recorded)."""
    out = _need_out(ctx)
    from tahoemap import common
    hits = []
    for dp, _ds, fs in os.walk(_p(out, GT)):
        for f in fs:
            if f.endswith(".parquet") and f != "records.parquet":
                df = pd.read_parquet(os.path.join(dp, f))
                for c in df.columns:
                    if c in ("gene_text", "value_text", "organ", "organ_text", "variant_types"):
                        continue
                    if df[c].dtype == object:
                        for v in df[c].astype(str).unique()[:2000]:
                            h = common.banned_hits(v)
                            if h:
                                hits.append((f, c, h))
            elif f.endswith((".json", ".md")):
                h = common.banned_hits(open(os.path.join(dp, f), encoding="utf-8").read())
                if h:
                    hits.append((f, h))
    return not hits, f"hits {hits[:4]}"


CHECKS = [locate_paths, records_verbatim, lines_no_record, definitions_all_values, definition_order_label_free,
          cooccurrence_values, pseudo_units, pseudo_phi_floor, q_family_memory, test_groups_rows, families,
          organ_tables, cset_records, heavy_lines_flag, planted_genotype, pseudo_rate, unit_time_model,
          no_interpretation]


def run(ctx, only=None):
    """[(check name, value)] for the runner (statuses by tests/_helpers.to_status)."""
    res = []
    for fn in CHECKS:
        if only and fn.__name__ not in only:
            continue
        try:
            val = fn(ctx)
        except H.Skip as e:
            val = ("skip", e.reason)
        except H.BLOCK_ERRORS as e:  # noqa: BLE001
            val = e
        res.append((fn.__name__, val))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None, help="a finished fixture output (default <W>/out_seed<S>)")
    ap.add_argument("--data", default=None, help="its data folder (default <W>/data_seed<S>)")
    ap.add_argument("--only", default=None, help="comma-separated check names")
    a = ap.parse_args()
    work = H.workdir_from(a.workdir)
    data = a.data or os.path.join(work, f"data_seed{a.seed}")
    out = a.out or os.path.join(work, f"out_seed{a.seed}")
    tp = os.path.join(data, "ground_truth.json")
    truth = json.load(open(tp, encoding="utf-8")) if os.path.exists(tp) else {}
    ctx = H.Ctx(REPO, work, a.seed, data, out if os.path.isdir(os.path.join(out, "stages")) else "", truth, False,
                landed=set(H.landed_packages() or ()))
    t0 = time.time()
    n = {}
    for name, val in run(ctx, set(a.only.split(",")) if a.only else None):
        st, det = H.to_status(f"test_xref_genotype::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_xref_genotype", f"test_xref_genotype::{name}", st, det, 0.0,
                                package="validate-genotype"))
    print(f"\ntest_xref_genotype: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
