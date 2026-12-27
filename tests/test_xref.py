#!/usr/bin/env python3
"""test_xref.py - the xref stage (tahoemap/xref.py, VERSION 1; parts effects and crossref) and the converted
tahoemap/mechanisms.py (50-reference-xref 3-6, 10.2).

    python tests/test_xref.py [--workdir W] [--seed 0] [--out OUT] [--data D] [--only a,b] [--with-suite-lists]

Unit checks on toy tables: lists_equal_e1e107c, members_every_match, cc_fit_flag_free, cc_uncapped,
loo_equals_refit, share_rule, module_covariates_null, distance_and_five_prime, string_and_sets, read_sharing_rules,
target_comparison_columns, moa_unknown_counted, drug_target_topj, bh_blocked_equals_full, salt_pairs,
name_rules_listed, legacy_readers, cache_keys_normcase, drug_name_keys, need_formula, phase_memory (child
processes). Checks on the seed-0 fixture run of tests/run_tests.py (<W>/out_seed0; skipped when absent):
module_columns_via_core, corr_with_w2, corr_w0_twins, stage_memory, pairs_unordered, cc_pred_w0, suite_rules_listed,
dossier_sections, drug_annotation_view, dd_annotation_flags, tahoe_fallback, suite_off, the output part
output_fixture and planted_xref (the plants of tests/synth_plants/xref.py). The suite-list checks
(suite_classes_fixture, translation_flags, the option side of salt_pairs and output_fixture) run the xref stage with
--with-suite-lists on a hard-linked copy of the fixture output (<W>/xref_suite_seed<S>); --with-suite-lists is
accepted for the runner's command line and changes nothing (the suite checks always run).
"""
import argparse
import contextlib
import importlib
import json
import os
import shutil
import subprocess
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

TEST = {"package": "xref", "kind": "unit", "required": "land"}

# e1e107c tahoemap/tlib.py S_GENES and G2M_GENES (the cell-cycle lists the suite used before the conversion)
E1_S = """MCM5 PCNA TYMS FEN1 MCM2 MCM4 RRM1 UNG GINS2 MCM6 CDCA7 DTL PRIM1 UHRF1 MLF1IP CENPU
HELLS RFC2 RPA2 NASP RAD51AP1 GMNN WDR76 SLBP CCNE2 UBR7 POLD3 MSH2 ATAD2 RAD51 RRM2 CDC45 CDC6
EXO1 TIPIN DSCC1 BLM CASP8AP2 USP1 CLSPN POLA1 CHAF1B BRIP1 E2F8""".split()
E1_G2M = """HMGB2 CDK1 NUSAP1 UBE2C BIRC5 TPX2 TOP2A NDC80 CKS2 NUF2 CKS1B MKI67 TMPO CENPF TACC3
FAM64A PIMREG SMC4 CCNB2 CKAP2L CKAP2 AURKB BUB1 KIF11 ANP32E TUBB4B GTSE1 KIF20B HJURP CDCA3 HN1
JPT1 CDC20 TTK CDC25C KIF2C RANGAP1 NCAPD2 DLGAP5 CDCA2 CDCA8 ECT2 KIF23 HMMR AURKA PSRC1 ANLN LBR
CKAP5 CENPE CTCF NEK2 G2E3 GAS2L3 CBX5 CENPA""".split()
# the class member lists of the deleted tests/test_mechanisms.py REAL (reported by suite_classes_fixture)
E1_CLASSES = {
    "TOP2_POISON": {"Amsacrine", "Doxorubicin (hydrochloride)", "Epirubicin (hydrochloride)",
                    "Idarubicin (hydrochloride)", "Mitoxantrone (dihydrochloride)"},
    "TOP1_POISON": {"Irinotecan", "Irinotecan (hydrochloride)", "Topotecan (hydrochloride)"},
    "TRANSLATION_ELONGATION": {"Harringtonine", "Homoharringtonine"},
    "GR_AGONIST": {"Betamethasone dipropionate", "Budesonide", "Clobetasol propionate", "Dexamethasone",
                   "Methylprednisolone succinate", "Triamcinolone"},
    "PARP_TRAPPER": {"olaparib", "Rucaparib (phosphate)"},
    "HDAC_INHIBITOR": {"Belinostat", "Panobinostat", "Tucidinostat"},
    "PROTEASOME_INHIBITOR": {"Bortezomib", "Ixazomib", "Ixazomib citrate"},
    "TUBULIN_STABILISER": {"Docetaxel", "Docetaxel (Trihydrate)", "Paclitaxel"},
    "TUBULIN_DESTABILISER": {"Mebendazole", "Vinblastine (sulfate)", "vincristine"}}
SUITE_ON = {}


def _E():
    return importlib.import_module("tahoemap.xref_parts.effects")


def _C():
    return importlib.import_module("tahoemap.xref_parts.crossref")


def _M():
    return importlib.import_module("tahoemap.mechanisms")


@contextlib.contextmanager
def _patched(obj, **attrs):
    old = {k: getattr(obj, k) for k in attrs}
    for k, v in attrs.items():
        setattr(obj, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(obj, k, v)


def _e1_bh(p, m=None):
    """e1e107c direction._bh (BH q values; NaN stays NaN)."""
    p = np.asarray(p, dtype=np.float64)
    q = np.full(p.shape, np.nan)
    ok = np.isfinite(p)
    n = int(ok.sum())
    if not n:
        return q
    m = max(n, int(m or 0))
    pv = p[ok]
    o = np.argsort(pv, kind="stable")
    r = pv[o] * m / np.arange(1, n + 1)
    r = np.minimum.accumulate(r[::-1])[::-1]
    qq = np.empty(n)
    qq[o] = np.minimum(r, 1.0)
    q[ok] = qq
    return q


def _need_out(ctx):
    if not ctx.out:
        raise H.Skip("no fixture output (run tests/run_tests.py --seed 0 first)")
    if not os.path.exists(os.path.join(ctx.out, "xref", "crossref", "drugs.parquet")):
        raise H.Skip("the fixture output has no converted xref stage")
    return ctx.out


def _pq(out, rel, columns=None):
    return pd.read_parquet(os.path.join(out, *rel.split("/")), columns=columns)


def _link_copy(src, dst, skip=("xref",)):
    """A copy of OUT src in dst with hard links (file copies where links fail), without the folders of `skip` and
    stages/xref.json."""
    if os.path.exists(dst):
        H.remove_tree(dst) if hasattr(H, "remove_tree") else shutil.rmtree(dst)

    def ign(d, names):
        res = [n for n in names if os.path.abspath(d) == os.path.abspath(src) and n in skip]
        if os.path.basename(d) == "stages":
            res += [n for n in names if n == "xref.json"]
        return res

    def cp(a, b):
        try:
            os.link(a, b)
        except OSError:
            shutil.copy2(a, b)
    shutil.copytree(src, dst, ignore=ign, copy_function=cp)
    return dst


def _suite_out(ctx):
    """The fixture output with the xref stage rerun with --with-suite-lists (cached per process)."""
    if "out" in SUITE_ON:
        return SUITE_ON["out"]
    src = _need_out(ctx)
    dst = _link_copy(src, os.path.join(ctx.workdir, f"xref_suite_seed{ctx.seed}"))
    cache = os.path.join(ctx.workdir, f"reference_cache_seed{ctx.seed}")
    opts, _dropped = H.base_options(cache, memory=float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB", "6")))
    argv = [sys.executable, "-m", "tahoemap", "run", "--data", ctx.data, "--out", dst, *opts, "--from", "xref",
            "--to", "xref", "--with-suite-lists", "--xref-parts", "effects,crossref"]
    log = os.path.join(ctx.workdir, f"xref_suite_seed{ctx.seed}.log")
    with open(log, "w", encoding="utf-8") as fh:
        r = subprocess.run(argv, cwd=REPO, stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        raise AssertionError(f"xref run with --with-suite-lists exit {r.returncode} ({log})")
    SUITE_ON["out"] = dst
    return dst


def _cleanup():
    pass


# ============================================================================== lists and members (4.1, 4.2.1)
def lists_equal_e1e107c(ctx):
    """The published lists plus additions equal the e1e107c S_GENES (44) and G2M_GENES (56)."""
    L = {x["name"]: x for x in _E().published_lists()}
    s = set(L["S_PHASE"]["published"]) | set(L["S_PHASE"]["additions"])
    g = set(L["G2M_PHASE"]["published"]) | set(L["G2M_PHASE"]["additions"])
    ok = s == set(E1_S) and g == set(E1_G2M) and len(s) == 44 and len(g) == 56
    return ok, (f"S {len(L['S_PHASE']['published'])} + {len(L['S_PHASE']['additions'])} = {len(s)} (e1e107c "
                f"{len(E1_S)}); G2M {len(L['G2M_PHASE']['published'])} + {len(L['G2M_PHASE']['additions'])} = "
                f"{len(g)} (e1e107c {len(E1_G2M)})")


def _toy_genes():
    return pd.DataFrame({"col": np.arange(6, dtype=np.int32),
                         "symbol": ["AAA", "AAA", "BBB", "CCC", "DDD;EEE", "FFF"],
                         "hgnc_symbol": ["AAA", "AAA", "BBB", "", "DDD", "NEWF"]})


def _toy_hgnc():
    return pd.DataFrame({"hgnc_id": ["H:1", "H:2", "H:6", "H:6", "H:7", "H:3", "H:4"],
                         "kind": np.array([0, 0, 0, 1, 1, 1, 1], dtype=np.int8),
                         "symbol": ["AAA", "BBB", "NEWF", "OLDF", "OLDX", "OLDX", "BBB"],
                         "cols": [[0, 1], [2], [5], [5], [3], [4], [2]]})


def members_every_match(ctx):
    """A listed symbol reaching two tokens keeps both; the previous-symbol step only when one approved record lists
    it and no record has it as approved symbol (VALIDATE-REFERENCE-07)."""
    E = _E()
    lk = E.SymbolLookup(_toy_genes(), _toy_hgnc())
    got = {s: E.match_list(s, lk) for s in ("AAA", "OLDF", "OLDX", "EEE", "NEWF", "ZZZ")}
    want = {"AAA": [(0, 0), (1, 0)], "OLDF": [(5, 2)], "OLDX": [], "EEE": [(4, 0)], "NEWF": [(5, 1)], "ZZZ": []}
    return got == want, f"matches {got}"


# ============================================================================== the cell-cycle fit (4.2.3)
def _toy_screen(D=40, B=7, seed=3):
    rng = np.random.default_rng(seed)
    s = rng.normal(size=D)
    g = rng.normal(size=D)
    y = 0.4 * s[:, None] - 0.7 * g[:, None] + rng.normal(scale=0.3, size=(D, B))
    y[rng.random((D, B)) < 0.1] = np.nan
    y[3, 2] = 9.0                                      # an outlier the Huber step weighs down
    return y, s, g


def _weights(E, y, s, g):
    """The final weights of the fit (OLS, robust scale, Huber weights) computed independently."""
    D, B = y.shape
    X = np.stack([np.ones(D), s, g], axis=1)
    ok = np.isfinite(y) & (np.isfinite(s) & np.isfinite(g))[:, None]
    W = np.zeros((D, B))
    for b in range(B):
        r = np.flatnonzero(ok[:, b])
        A = X[r].T @ X[r] + np.eye(3) * E.CC_RIDGE
        beta = np.linalg.solve(A, X[r].T @ y[r, b])
        res = y[r, b] - X[r] @ beta
        sc = 1.4826 * np.median(np.abs(res))
        sc = sc if sc > 0 else 1.0
        W[r, b] = np.minimum(1.0, E.CC_HUBER * sc / np.maximum(np.abs(res), 1e-12))
    return X, ok, W


def cc_fit_flag_free(ctx):
    """Slopes on a toy screen equal a direct weighted solve over every drug-dose with values; the fit has no flag
    input, and on the fixture changing every tables flag file changes no cc value."""
    E = _E()
    y, s, g = _toy_screen()
    f = E.cc_fit_block(y, s, g)
    X, ok, W = _weights(E, y, s, g)
    worst = 0.0
    for b in range(y.shape[1]):
        r = np.flatnonzero(ok[:, b])
        A = (X[r] * W[r, b][:, None]).T @ X[r] + np.eye(3) * E.CC_RIDGE
        beta = np.linalg.solve(A, (X[r] * W[r, b][:, None]).T @ y[r, b])
        got = np.array([f["cc_intercept"][b], f["cc_slope_s"][b], f["cc_slope_g2m"][b]])
        worst = max(worst, float(np.max(np.abs(got - beta))))
    sig = __import__("inspect").signature(E.cc_fit_block)
    detail = f"toy: largest slope difference {worst:.2e}; cc_fit_block{sig}"
    ok_toy = worst < 1e-8 and list(sig.parameters) == ["y", "s", "g"]
    if not ctx.out or not os.path.exists(os.path.join(ctx.out, "xref", "effects", "genes.parquet")):
        return ok_toy, detail + "; fixture part skipped (no fixture output)"
    dst = _link_copy(ctx.out, os.path.join(ctx.workdir, f"xref_flagfree_seed{ctx.seed}"))
    fl = os.path.join(dst, "tables", "flags")
    n_inv = 0
    for fn in sorted(os.listdir(fl)) if os.path.isdir(fl) else []:
        if fn.endswith(".npy"):
            p = os.path.join(fl, fn)
            a = np.load(p)
            os.remove(p)
            np.save(p, ~a.astype(bool) if a.dtype == bool else a)
            n_inv += 1
    from tahoemap import flags
    opts = types.SimpleNamespace(memory_gb=6.0, with_suite_lists=False, with_tahoe_de=False, out=dst)
    flags.configure(opts) if hasattr(flags, "configure") else None
    E.run_part(dst, opts)
    a = _pq(ctx.out, "xref/effects/genes.parquet").drop(columns=["flag_ids"])
    b = _pq(dst, "xref/effects/genes.parquet").drop(columns=["flag_ids"])
    same = a.equals(b)
    for n in ("cc_pred", "cc_share", "cc_pred_W0", "cc_share_W0"):
        x = np.load(os.path.join(ctx.out, "xref", "effects", f"{n}.npy"))
        z = np.load(os.path.join(dst, "xref", "effects", f"{n}.npy"))
        same = same and np.array_equal(x, z, equal_nan=True)
    shutil.rmtree(dst, ignore_errors=True)
    return ok_toy and same, detail + f"; fixture: {n_inv} tables flag masks inverted, cc values equal: {same}"


def cc_uncapped(ctx):
    """3 drug-doses with values give slopes and cc_n_fit 3; a singular design (S equal to G2M) gives NaN slopes with
    cc_solved False."""
    E = _E()
    s = np.array([0.1, -0.5, 0.9, np.nan, 0.3])
    g = np.array([0.4, 0.2, -0.3, 0.1, np.nan])
    y = np.array([[1.0], [0.0], [-1.0], [2.0], [5.0]])
    f = E.cc_fit_block(y, s, g)
    f2 = E.cc_fit_block(y, s, s)
    ok = (int(f["cc_n_fit"][0]) == 3 and bool(f["cc_solved"][0]) and np.isfinite(f["cc_slope_s"][0])
          and not bool(f2["cc_solved"][0]) and np.isnan(f2["cc_slope_s"][0]))
    return ok, (f"3 rows: n_fit {f['cc_n_fit'][0]}, solved {f['cc_solved'][0]}, slopes {f['cc_slope_s'][0]:.3f} "
                f"{f['cc_slope_g2m'][0]:.3f}; singular: solved {f2['cc_solved'][0]}, cond {f2['cc_cond'][0]:.3g}")


def loo_equals_refit(ctx):
    """The Sherman-Morrison leave-one-out prediction equals a weighted refit without the row within 1e-6."""
    E = _E()
    y, s, g = _toy_screen(D=25, B=4, seed=5)
    f = E.cc_fit_block(y, s, g)
    X, ok, W = _weights(E, y, s, g)
    worst, n = 0.0, 0
    for b in range(y.shape[1]):
        r = np.flatnonzero(ok[:, b])
        for i in r:
            rr = r[r != i]
            A = (X[rr] * W[rr, b][:, None]).T @ X[rr] + np.eye(3) * E.CC_RIDGE
            beta = np.linalg.solve(A, (X[rr] * W[rr, b][:, None]).T @ y[rr, b])
            want = s[i] * beta[1] + g[i] * beta[2]
            worst = max(worst, abs(float(f["pred"][i, b]) - want))
            n += 1
    return worst < 1e-6, f"{n} rows; largest difference {worst:.2e}"


def share_rule(ctx):
    """cc_share: NaN where y or pred is not finite; 0 for y == 0 or opposite signs; min(abs(pred)/abs(y), 1)."""
    E = _E()
    y = np.array([1.0, -2.0, 0.0, 1.0, np.nan, 2.0, -1.0])
    p = np.array([0.5, -4.0, 1.0, -0.5, 1.0, np.nan, 0.0])
    got = E.share_rule(y, p)
    want = np.array([0.5, 1.0, 0.0, 0.0, np.nan, np.nan, 0.0])
    return np.array_equal(got, want, equal_nan=True), f"{got.tolist()}"


def module_covariates_null(ctx):
    """The null of each xref module is seeded by label_free_seed('xref.module_covariates', n, COV_PERM, x) from
    integers only; the result is identical on a repeat and under relabelled modules (seeds carry no label)."""
    E = _E()
    from tahoemap import keys
    rng = np.random.default_rng(1)
    pooled = rng.normal(size=(4, 30))
    xv = rng.normal(size=(30, 3))
    xv[2, 1] = np.nan
    calls = []
    real = keys.label_free_seed

    def rec(purpose, *parts):
        calls.append((purpose, parts))
        return real(purpose, *parts)
    with _patched(keys, label_free_seed=rec):
        a = E.module_covariates(pooled, xv)
    b = E.module_covariates(pooled, xv)
    same = all(np.array_equal(a[k], b[k], equal_nan=True) for k in a)
    ok = (same and calls and all(c[0] == "xref.module_covariates" and all(isinstance(x, (int, np.integer))
                                                                         for x in c[1]) for c in calls))
    src = open(E.__file__, encoding="utf-8").read()
    return ok and "GR.COV_PERM" in src, f"{len(calls)} seeds {calls[:3]}; repeat identical {same}"


# ============================================================================== gene pairs (5.1)
def _toy_gene_frame(rows):
    cols = ["col", "symbol", "hgnc_matched_by", "hgnc_symbol", "hgnc_name", "locus_type", "gene_groups", "chrom",
            "start", "end", "strand"]
    df = pd.DataFrame(rows, columns=cols)
    return df.astype({"col": np.int32, "hgnc_matched_by": np.int8, "start": np.int64, "end": np.int64,
                      "strand": np.int8})


def _write_toy_pairs(C, out, genes, pairs, cpm):
    from scipy import sparse
    k = np.unique(C._key(np.minimum(pairs[:, 0], pairs[:, 1]), np.maximum(pairs[:, 0], pairs[:, 1])))
    G = len(genes)
    ctx = {"pair_keys": k, "pair_bits": np.ones(k.size, dtype=np.int8), "genes": genes,
           "pooled_cpm": np.asarray(cpm, dtype=np.float64),
           "sets": (sparse.csr_matrix((G, 1), dtype=np.int8), np.zeros(1, np.int64), np.zeros(1, bool)),
           "string": (np.zeros(0, np.int64), np.zeros(0, np.int16), np.zeros(0, np.int16)),
           "read_sharing": C.read_sharing_table(pd.DataFrame(columns=["identity_ab", "identity_ba", "homology_types",
                                                                      "cols_a", "cols_b"]), {})}
    info = {"rows": {}}
    C.write_gene_pairs(out, ctx, info)
    return _pq(out, "xref/crossref/gene_pairs.parquet")


def distance_and_five_prime(ctx):
    """Toy coordinates: overlap gives distance 0, a gap its size, the minus strand takes the larger end as 5', equal
    starts are marked tied with five_prime_col = col_lo, other chromosomes -1."""
    C = _C()
    genes = _toy_gene_frame([
        (0, "A", -1, "", "", "", "", "1", 100, 500, 1), (1, "B", -1, "", "", "", "", "1", 400, 900, 1),
        (2, "C", -1, "", "", "", "", "1", 1500, 1600, 1), (3, "D", -1, "", "", "", "", "2", 100, 200, -1),
        (4, "E", -1, "", "", "", "", "2", 300, 700, -1), (5, "F", -1, "", "", "", "", "1", 100, 300, 1),
        (6, "G", -1, "", "", "", "", "", 0, 0, 0)])
    with tempfile.TemporaryDirectory() as td:
        t = _write_toy_pairs(C, td, genes, np.array([[0, 1], [1, 2], [3, 4], [0, 5], [0, 3], [6, 0]]),
                             [10, 20, 40, 5, 50, 1, 3])
    r = {(int(a), int(b)): x for a, b, x in zip(t["col_lo"], t["col_hi"], t.to_dict("records"))}
    ok = (r[(0, 1)]["distance_bp"] == 0 and r[(0, 1)]["five_prime_col"] == 0
          and r[(1, 2)]["distance_bp"] == 600 and r[(3, 4)]["five_prime_col"] == 4
          and abs(r[(3, 4)]["cpm_ratio_5p"] - 50 / 5) < 1e-5 and r[(0, 5)]["five_prime_tied"]
          and r[(0, 5)]["five_prime_col"] == 0 and r[(0, 3)]["distance_bp"] == -1
          and r[(0, 3)]["five_prime_col"] == -1 and r[(0, 6)]["distance_bp"] == -1 and len(t) == 6)
    return ok, {k: (v["distance_bp"], v["five_prime_col"], v["five_prime_tied"]) for k, v in r.items()}


def string_and_sets(ctx):
    """The STRING score of a token pair is the largest combined_score over the protein pairs placed on it, with the
    number of protein pairs; every shared gene set is listed, with the sizes as numbers (no size cut)."""
    C = _C()
    prot = pd.DataFrame({"protein": [0, 1, 2, 3], "cols": [[0], [1], [1], [2, 0]]})
    links = pd.DataFrame({"protein_a": [0, 0, 3, 1], "protein_b": [1, 2, 1, 2],
                          "combined_score": np.array([400, 900, 150, 999], dtype=np.int16)})
    k, sc, n = C.string_pairs(prot, links)
    got = {(int(x >> 32), int(x & 0xFFFFFFFF)): (int(s), int(m)) for x, s, m in zip(k, sc, n)}
    want = {(0, 1): (900, 3), (1, 2): (150, 1)}                  # protein 3 places on cols 2 and 0
    mem = pd.DataFrame({"set_id": [0, 0, 1, 1, 2], "cols": [[0], [1], [0, 1], [2], [0, 1]]})
    idx = pd.DataFrame({"set_id": [0, 1, 2], "source": ["reactome", "hgnc_group", "hallmark"],
                        "n_present": [2, 5000, 2]})
    A, npres, hg = C.set_matrix(mem, idx, 3)
    ids, nsh, mn, anyhg = C._shared_sets(A, np.array([0, 0]), np.array([1, 2]), npres, hg)
    ok = (got == want and [list(map(int, x)) for x in ids] == [[0, 1, 2], [1]] and list(nsh) == [3, 1]
          and list(mn) == [2, 5000] and list(anyhg) == [True, True])
    return ok, (f"STRING {got}; sets {[list(map(int, x)) for x in ids]}, n {[int(x) for x in nsh]}, min n_present "
                f"{[int(x) for x in mn]}")


def read_sharing_rules(ctx):
    """Toy HGNC symbols: rules 1 and 3 (default) in read_sharing_table; with the option the one-digit stem rule and the
    read-through rule give suite pairs only; every match kept (both tokens of an ambiguous symbol)."""
    C = _C()
    genes = _toy_gene_frame([
        (0, "ABC", 0, "ABC", "abc protein", "gene with protein product", "", "", 0, 0, 0),
        (1, "ABCP2", 0, "ABCP2", "ABC pseudogene 2", "pseudogene", "", "", 0, 0, 0),
        (2, "XYZ", 0, "XYZ", "xyz", "gene with protein product", "", "", 0, 0, 0),
        (3, "QQQP1", 0, "QQQP1", "XYZ pseudogene 7", "pseudogene", "", "", 0, 0, 0),
        (4, "MNOPQ1", 0, "MNOPQ1", "m", "gene with protein product", "", "", 0, 0, 0),
        (5, "MNOPQ2P1", 0, "MNOPQ2P1", "m2 pseudogene", "pseudogene", "", "", 0, 0, 0),
        (6, "RRR-SSS", 0, "RRR-SSS", "r-s readthrough", "readthrough", "", "", 0, 0, 0),
        (7, "RRR", 0, "RRR", "r", "gene with protein product", "", "", 0, 0, 0),
        (8, "SSS", 0, "SSS", "s", "gene with protein product", "", "", 0, 0, 0),
        (9, "XYZ", -1, "", "", "", "", "", 0, 0, 0)])
    idx = C.symbol_index(genes, pd.DataFrame(columns=["hgnc_id", "kind", "symbol", "cols"]))
    ps = C.pseudogene_pairs(genes, idx)
    rs = C.read_sharing_table(pd.DataFrame(columns=["identity_ab", "identity_ba", "homology_types", "cols_a",
                                                    "cols_b"]), ps)
    su = C.suite_name_rule_pairs(genes, idx)
    want_ps = {(0, 1): 1, (2, 3): 3, (3, 9): 3}
    want_su = {(4, 5): (True, False), (6, 7): (False, True), (6, 8): (False, True)}
    ok = ps == want_ps and su == want_su and len(rs) == 3 and set(rs["pseudogene_name_rule"]) == {1, 3}
    return ok, f"rules 1/3 {ps}; suite {su}; read_sharing rows {len(rs)}"


# ============================================================================== drugs (5.2-5.4)
def _toy_drug_ctx():
    drugs = pd.DataFrame({"drug_rank": np.array([0, 1, 2, 3], dtype=np.int32),
                          "drug": ["DMSO_TF", "Alpha", "Alpha (hydrochloride)", "Beta"],
                          "is_vehicle": [True, False, False, False],
                          "targets": ["", "A, B", "A", "C"], "moa-broad": ["", "x", "x", "y"],
                          "moa-fine": ["", "kinase blocker", "kinase blocker", "other"],
                          "human-approved": ["", "yes", "yes", "no"], "clinical-trials": ["", "", "", ""],
                          "pubchem_cid": ["", "1", "1", "2"],
                          "name_without_bracket_suffix": ["DMSO_TF", "Alpha", "Alpha", "Beta"],
                          "salt_words_removed": ["DMSO_TF", "ALPHA", "ALPHA", "BETA"],
                          "chembl_parent": ["", "CH1", "CH1", ""], "chembl_pref_name": ["", "ALPHA", "ALPHA", ""]})
    ct = pd.DataFrame({"drug_rank": [1, 1, 1, 1], "record": [0, 1, 2, 3], "parent_chembl_id": ["CH1"] * 4,
                       "parent_chosen": [True] * 4, "moa_text": ["B blocker", "C blocker", "D binder", "Unknown"],
                       "action_type": ["INHIBITOR", "INHIBITOR", "BINDING AGENT", "UNKNOWN"],
                       "target_chembl_id": ["T1", "T2", "T3", "T4"], "target_pref_name": ["b", "c", "Dd", "u"],
                       "target_type": ["SINGLE PROTEIN"] * 4, "target_organism": ["Homo sapiens"] * 2 + ["Mus", "x"],
                       "human": [True, True, False, True], "target_symbols": ["B", "C", "", ""],
                       "target_cols": [[1], [2], [], []]})
    genes = pd.DataFrame({"col": np.arange(4, dtype=np.int32), "symbol": ["A", "B", "C", "Z"],
                          "hgnc_symbol": ["A", "B", "C", "Z"], "gene_groups": ["g1", "g1|g2", "g2", ""]})
    return drugs, ct, genes


def target_comparison_columns(ctx):
    """Toy drug: Tahoe {A, B}, ChEMBL human {B, C}, non-human {D}: n_targets_both 1, only 1 / 1, n_nonhuman 1, flag
    drug_targets_partial_overlap (TABLES-128, -135)."""
    C = _C()
    from tahoemap import flags
    drugs, ct, genes = _toy_drug_ctx()
    idx = C.symbol_index(genes, pd.DataFrame(columns=["hgnc_id", "kind", "symbol", "cols"]))
    d = C.drug_table(drugs, ct, pd.DataFrame({"chembl_id": ["CH1"], "atc_codes": ["L01X|L02"]}), genes, idx)
    r = d.set_index("drug_rank").loc[1]
    got = {}
    with _patched(flags, write=lambda out, fid, comp, fields=None, evaluated=None: got.setdefault(
            fid, np.asarray(comp, dtype=bool))):
        C.flag_drugs("", {"drug_df": d, "dd_keys": pd.DataFrame({"dd": [0], "drug_rank": [0]}), "G": 4, "D": 1})
    ok = (r["n_targets_both"] == 1 and r["n_tahoe_only"] == 1 and r["n_chembl_only"] == 1
          and r["n_nonhuman_targets"] == 1 and bool(got["drug_targets_partial_overlap"][1])
          and r["chembl_all_targets"] == "B@Homo sapiens;C@Homo sapiens;Dd@Mus;u@x" and r["atc_codes"] == "L01X|L02"
          and list(r["tahoe_target_cols"]) == [0, 1] and list(r["chembl_human_target_cols"]) == [1, 2])
    return ok, (f"both {r['n_targets_both']}, tahoe only {r['n_tahoe_only']}, chembl only {r['n_chembl_only']}, "
                f"non-human {r['n_nonhuman_targets']}; all targets {r['chembl_all_targets']!r}; flags set on drug 1: "
                f"{sorted(f for f, m in got.items() if m[1])}")


def moa_unknown_counted(ctx):
    """A ChEMBL record with text 'Unknown' stays as given and is counted in n_chembl_records_moa_unknown."""
    C = _C()
    drugs, ct, genes = _toy_drug_ctx()
    idx = C.symbol_index(genes, pd.DataFrame(columns=["hgnc_id", "kind", "symbol", "cols"]))
    d = C.drug_table(drugs, ct, pd.DataFrame(columns=["chembl_id", "atc_codes"]), genes, idx).set_index("drug_rank")
    r = d.loc[1]
    ok = r["n_chembl_records_moa_unknown"] == 1 and "Unknown" in r["moa_texts"].split("|") and r[
        "n_chembl_records"] == 4
    return ok, f"moa_texts {r['moa_texts']!r}; unknown {r['n_chembl_records_moa_unknown']} of {r['n_chembl_records']}"


def drug_target_topj(ctx):
    """Toy screen: p equals the hypergeometric top-j by hand; members ordered by (M, drug_rank) with m_tied; N = 1
    gives NaN; the BH of the table equals the e1e107c _bh on the finite p; on the fixture every (test, token) row."""
    from scipy.stats import hypergeom
    C = _C()
    nC = 12
    Mb = np.array([[3, 1, 12], [1, 1, 5], [7, 1, 12], [3, 2, 12]])     # 4 members x 3 tokens
    tabs = C.topj_tables(nC, [4, 1])
    p, jb, mb, tied = C.topj_block(Mb, tabs[4], 4)
    want_p, want_j, want_m = [], [], []
    for b in range(3):
        ms = np.sort(Mb[:, b], kind="stable")
        pj = [hypergeom.sf(j - 1, nC, ms[j - 1], 4) for j in range(2, 5)]
        j = int(np.argmin(pj)) + 2
        want_p.append(min(1.0, 3 * min(pj)))
        want_j.append(j)
        want_m.append(ms[j - 1])
    p1, j1, _m1, _t1 = C.topj_block(Mb[:1], None, 1)
    rng = np.random.default_rng(0)
    pp = rng.random(500)
    pp[::7] = np.nan
    pp[1::9] = pp[2]
    fin = np.sort(pp[np.isfinite(pp)])
    q = C.bh_lookup(pp, fin, C.bh_sorted(fin))
    bh_ok = np.allclose(q, _e1_bh(pp), equal_nan=True, rtol=0, atol=1e-12)
    ok = (np.allclose(p, want_p, rtol=0, atol=1e-12) and list(jb) == want_j and list(mb) == want_m
          and list(tied) == [int((Mb[:, b] == want_m[b]).sum()) for b in range(3)] and np.isnan(p1[0])
          and j1[0] == 0 and bh_ok)
    detail = f"p {p.tolist()} vs {want_p}; j {list(jb)}; m {list(mb)}; tied {list(tied)}; N=1 p {p1[0]}; BH {bh_ok}"
    if ctx.out and os.path.exists(os.path.join(ctx.out, "xref", "crossref", "drug_target_comparisons.parquet")):
        info = json.load(open(os.path.join(ctx.out, "xref", "info.json")))["parts"]["crossref"]
        G = len(_pq(ctx.out, "atlas/effects/keys/genes.parquet", ["col"]))
        n = info["rows"]["drug_target_comparisons"]
        cl = _pq(ctx.out, "xref/crossref/drug_target_classes.parquet", ["class_id"])
        ok = ok and n == 2 * len(cl) * G
        detail += f"; fixture rows {n} = 2 x {len(cl)} classes x {G} tokens"
    return ok, detail


def bh_blocked_equals_full(ctx):
    """The sorted-copy BH equals a full in-memory BH on 10^6 p values (ties and NaN included); bh_counts (the BH of
    the drug-target table from cell counts) equals the sorted copy bit for bit."""
    C = _C()
    rng = np.random.default_rng(7)
    p = rng.random(1_000_000) ** 3
    p[::13] = np.nan
    p[5::17] = p[5]
    fin = np.sort(p[np.isfinite(p)])
    q = C.bh_lookup(p, fin, C.bh_sorted(fin))
    e = _e1_bh(p)
    d = float(np.nanmax(np.abs(q - e)))
    # bh_counts (drug_target_tests, review XR-1): the q of a multiset held as cells with counts equals the sorted
    # copy's q bit for bit (cells of 4 table sizes with ties across them, cells with count 0 give NaN)
    vals = np.concatenate([np.minimum(1.0, (N - 1) * rng.random(300) ** 2) for N in (2, 3, 5, 8)])
    vals[::7] = vals[3]
    counts = rng.integers(0, 50, vals.size)
    exp = np.repeat(vals, counts)
    fe = np.sort(exp)
    qe = C.bh_lookup(exp, fe, C.bh_sorted(fe))
    qc = C.bh_counts(vals, counts)
    same = np.array_equal(np.repeat(qc, counts), qe) and bool(np.isnan(qc[counts == 0]).all())
    return d < 1e-12 and np.array_equal(np.isnan(q), np.isnan(e)) and same, (
        f"largest difference {d:.2e}; bh_counts equals the sorted copy bit for bit: {same} ({vals.size} cells, "
        f"{exp.size:,} p values)")


def salt_pairs(ctx):
    """With the option two labels differing by a bracketed suffix give the two dd-pair flags from n_sig and cosine;
    without it neither flag nor suite_drug_pairs.parquet exists."""
    C = _C()
    from tahoemap import flags
    drugs, ct, genes = _toy_drug_ctx()
    idx = C.symbol_index(genes, pd.DataFrame(columns=["hgnc_id", "kind", "symbol", "cols"]))
    d = C.drug_table(drugs, ct, pd.DataFrame(columns=["chembl_id", "atc_codes"]), genes, idx)
    ddk = pd.DataFrame({"dd": np.arange(5, dtype=np.int32), "drug_rank": np.array([0, 1, 2, 1, 2], np.int32)})
    dda = pd.DataFrame({"dd": np.arange(5), "n_sig_genes": [0, 200, 150, 400, 20], "conc": [0, 1.0, 1.0, 5.0, 5.0],
                        "unit": ["uM"] * 5})
    cos = np.full((5, 5), 0.9, dtype=np.float32)
    cos[1, 2] = cos[2, 1] = 0.1
    got = {}

    def w(out, fid, comp, fields=None, evaluated=None):
        got[fid] = np.asarray(comp, dtype=bool)
        return got[fid]
    sr = pd.DataFrame({"drug_rank": [1, 2], "class_key": ["K", "K"], "route": [0, 0]})
    with tempfile.TemporaryDirectory() as td:
        from tahoemap import common
        common.PartWriter(td, "xref/crossref/gene_pairs.parquet", "col_lo").close()
        base = {"G": 4, "D": 5, "drug_df": d, "dd_keys": ddk, "dd_atlas": dda, "cos": cos}
        with _patched(flags, write=w, is_dense=lambda *a, **k: True, mask=lambda fid, c, evaluated=None: c):
            C.flag_pairs(td, dict(base, suite_rows=sr))
            on = dict(got)
            got.clear()
            C.flag_pairs(td, dict(base, suite_rows=None))
            off = dict(got)
    a = on["dd_pair_same_bracket_base_cos_lt_nsig_ge"]
    b = on["dd_pair_same_bracket_base_nsig_ratio_ge"]
    ok = (bool(a[1, 2]) and bool(a[2, 1]) and int(a.sum()) == 2 and bool(b[3, 4]) and bool(b[4, 3])
          and int(b.sum()) == 2 and "dd_pair_same_bracket_base_cos_lt_nsig_ge" not in off
          and "dd_pair_same_bracket_base_nsig_ratio_ge" not in off)
    detail = f"cos flag at {np.argwhere(a).tolist()}, ratio flag at {np.argwhere(b).tolist()}; off: {sorted(off)}"
    if ctx.out and os.path.exists(os.path.join(ctx.out, "xref", "crossref")):
        absent = not os.path.exists(os.path.join(ctx.out, "xref", "crossref", "suite_drug_pairs.parquet"))
        so = _suite_out(ctx)
        present = os.path.exists(os.path.join(so, "xref", "crossref", "suite_drug_pairs.parquet"))
        ok = ok and absent and present
        detail += f"; fixture: suite_drug_pairs absent without the option {absent}, present with it {present}"
    return ok, detail


def name_rules_listed(ctx):
    """Every xref unit naming a label rule names a registered LabelRule, and the name-rule units name one."""
    from tahoemap import schema
    sch = schema._merged_parts()
    rules = set(sch.label_rules) if hasattr(sch, "label_rules") else set()
    bad, n = [], 0
    must = {"tahoe_targets", "salt_words_removed", "name_without_bracket_suffix", "pseudogene_name_rule",
            "pseudogene_one_digit_stem", "readthrough_name_rule", "same_name_without_bracket_suffix", "cols",
            "target_cols", "n_targets_both"}
    seen = set()
    for s in schema.load().specs:
        if not s.path.startswith("xref/"):
            continue
        for c in s.columns:
            for r in (c.label_rule or ()):
                n += 1
                if rules and r not in rules:
                    bad.append(f"{s.path}:{c.name} {r}")
            if c.name in must and c.label_rule:
                seen.add(c.name)
    return not bad and seen == must, f"{n} label_rule references; unknown {bad}; name-rule units {sorted(seen)}"


# ============================================================================== mechanisms (6)
def legacy_readers(ctx):
    """Every deprecated name of mechanisms imports; drug_classes(out) on a run without reference/ returns an empty
    frame and logs the reason (TABLES-132)."""
    M = _M()
    from tahoemap import tlib
    miss = [n for n in M.DEPRECATED if getattr(M, n, None) is None]
    lines = []
    with tempfile.TemporaryDirectory() as td:
        with _patched(tlib, log=lambda m: lines.append(str(m))):
            df = M.drug_classes(td)
    ok = not miss and len(df) == 0 and len(df.columns) > 0 and any("missing" in x for x in lines)
    return ok, f"{len(M.DEPRECATED)} names, missing {miss}; empty frame columns {list(df.columns)[:4]}; log {lines}"


def cache_keys_normcase(ctx):
    """Two spellings of one folder give one cache entry (TABLES-133)."""
    L = importlib.import_module("tahoemap.mechanisms_legacy")
    L._RULES.clear()
    p = L.DATA
    alt = os.path.join(os.path.dirname(p), ".", os.path.basename(p))
    alt2 = os.path.join(os.path.dirname(p), "..", os.path.basename(os.path.dirname(p)), os.path.basename(p))
    a, b, c = L.load_rules(p), L.load_rules(alt), L.load_rules(alt2)
    with tempfile.TemporaryDirectory() as td:
        L._TABLES.clear()
        L._tables(td)
        L._tables(os.path.join(td, ".", ""))
        nt = len(L._TABLES)
    return len(L._RULES) == 1 and a is b is c and nt == 1, f"rule cache entries {len(L._RULES)}; table entries {nt}"


def drug_name_keys(ctx):
    """Keys of fixed labels (LOOKUPS-EXPLORER-109)."""
    M = _M()
    got = {x: M.drug_name_keys(x) for x in ("Doxorubicin (hydrochloride)", "Paclitaxel", "")}
    want = {"Doxorubicin (hydrochloride)": ("doxorubicin (hydrochloride)", "doxorubicin"),
            "Paclitaxel": ("paclitaxel",), "": ()}
    t = M.target_text_split("a, B;c|nan|-|A")
    return got == want and t == ["A", "B", "C"], f"{got}; target_text_split {t}"


def need_formula(ctx):
    """need(REAL_DIMS) equals the phase formulas of 4.4 and 5.7 with the measured bytes per unit (no OUT:
    DT_TESTS_PLAN tests, 100 G pairs, STRING_LINKS_PLAN links); every hold is below the --memory-gb 6 budget."""
    from tahoemap import common, xref
    E, C = _E(), _C()
    d = common.REAL_DIMS
    opts = types.SimpleNamespace(xref_parts="effects,crossref", with_suite_lists=False, with_tahoe_de=False,
                                 memory_gb=6.0, out=None)
    ne, nc, n = E.need_part(d, opts), C.need_part(d, opts), xref.need(d, opts)
    G, D, N, DR = d.G, d.D, d.N, d.DR
    blk = min(E.CC_GENE_BLOCK, G)
    e2 = (blk * D * E.CC_FIT_BYTES + blk * N * E.CC_CORR_BYTES + G * 14 * 8) / 1e9
    n_tests = C.DT_TESTS_PLAN
    n_rows = n_tests * G
    b = min(C.DT_GENE_BLOCK, G)
    per = max(1, C.DT_WRITE_ROWS // G)
    ctx_b = G * C.CTX_GENE_BYTES + D * D * 4
    t = (max(D * b * 30 + (DR - 1) * b * 80, min(per, n_tests) * G * C.DT_ROW_BYTES) + n_tests * b * 16 + ctx_b) / 1e9
    n_pairs = 100 * G
    p = (n_pairs * 21 + min(C.PAIR_BLOCK, n_pairs) * C.GP_BLOCK_BYTES + ctx_b) / 1e9
    holds_c = {k: v for k, v in nc.mem_holds.items() if k != C.IMPORTS_HOLD}
    ok = len(holds_c) == 1 and max(holds_c.values()) >= max(t, p) - 1e-9
    ok = ok and max(v for k, v in ne.mem_holds.items() if k != E.IMPORTS_HOLD) >= e2 - 1e-12
    base = E.IMPORTS_GB + G * E.BASE_GENE_BYTES / 1e9
    ok = ok and nc.mem_holds.get(C.IMPORTS_HOLD) == ne.mem_holds.get(E.IMPORTS_HOLD) == base
    ok = ok and nc.tmp_bytes == {f"tmp:{C.CR}/.dt_stats.tmp": n_rows * 8 + 128}
    ok = ok and nc.disk_bound.get(f"{C.CR}/drug_target_comparisons.parquet") == n_rows * 26
    ok = ok and all(ne.disk_bytes[f"{E.EF}/{a}.npy"] == D * G * 4 + 128 for a in ("cc_pred", "cc_share",
                                                                                   "cc_pred_W0", "cc_share_W0"))
    mem = common.INTERPRETER_GB + sum(n.mem_holds.values())
    ok = ok and mem <= 6.0
    return ok, (f"xref need at REAL_DIMS: memory {mem:.2f} GB ({ {k: round(v, 3) for k, v in n.mem_holds.items()} }), "
                f"output {sum(n.disk_bytes.values()) / 1e9:.2f} GB (bounds {sum(n.disk_bound.values()) / 1e9:.2f} GB), "
                f"temporaries {sum(n.tmp_bytes.values()) / 1e9:.2f} GB")


# the high-water mark of a child process itself (the reset sets it to the present resident size; Linux /proc), else
# common.peak_rss_mb (the probes then measure from the process start)
_CHILD_PEAK = r"""
def _peak_bytes(reset=False):
    if reset:
        try:
            with open("/proc/self/clear_refs", "w", encoding="ascii") as fh:
                fh.write("5")
        except OSError:
            pass
    try:
        with open("/proc/self/status", encoding="ascii") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) * 1024
    except OSError:
        pass
    from tahoemap import common as _c
    v = _c.peak_rss_mb()
    return float("nan") if v is None else v * 2 ** 20
"""

_CHILD_PHASES = r"""
import json, os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, sys.argv[1])
""" + _CHILD_PEAK + r"""
from tahoemap.xref_parts import crossref as C, effects as E
phase, n, tmp, n2 = sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5])
rng = np.random.default_rng(0)
res = {"phase": phase, "n": n}
if phase == "cc":
    D = 1132
    y = rng.standard_normal((D, n)).astype(np.float32)
    y[rng.random((D, n)) < 0.05] = np.nan
    s, g = rng.standard_normal(D).astype(np.float32), rng.standard_normal(D).astype(np.float32)
    base = _peak_bytes(reset=True)
    E.cc_fit_block(y, s, g)
    res["delta"] = _peak_bytes() - base
elif phase == "dt":
    G, D, DR = n2, 1132, 380
    os.makedirs(os.path.join(tmp, "atlas", "effects"), exist_ok=True)
    os.makedirs(os.path.join(tmp, "xref", "crossref"), exist_ok=True)
    zp = os.path.join(tmp, "atlas", "effects", "DD_z.npy")
    if not os.path.exists(zp):
        z = rng.standard_normal((D, G)).astype(np.float32)
        np.save(zp, z)
        np.save(os.path.join(tmp, "atlas", "effects", "DD_call.npy"), ((np.abs(z) > 2.5) * np.sign(z)).astype(np.int8))
        del z
    dd_dr = np.r_[np.repeat(np.arange(DR - 1), 3), [DR - 1] * (D - 3 * (DR - 1))][:D]
    comp = np.arange(DR - 1)
    rows = [(c, int(d)) for c in range(n) for d in rng.choice(comp, size=int(rng.integers(1, 9)), replace=False)]
    mem = pd.DataFrame(rows, columns=["class_id", "drug_rank"])
    cl = pd.DataFrame({"class_id": np.arange(n),
                       "n_compounds": mem.groupby("class_id").size().reindex(range(n)).to_numpy(np.int16)})
    ctx = {"dt_classes": cl, "dt_members": mem, "G": G, "compounds": comp,
           "dd_keys": pd.DataFrame({"dd": np.arange(D), "drug_rank": dd_dr})}
    C.DT_WRITE_ROWS = 100_000
    base = _peak_bytes(reset=True)
    C.drug_target_tests(tmp, ctx, {"counts": {}, "rows": {}, "inputs_used": {}})
    res["delta"] = _peak_bytes() - base
else:
    G = 62_713
    lo = rng.integers(0, G - 1, 2 * n)
    hi = np.minimum(lo + rng.integers(1, 5000, 2 * n), G - 1)
    pk = np.unique(C._key(lo[lo < hi], hi[lo < hi]))[:n]
    del lo, hi
    if phase == "string":
        NP = 19_600
        prot = pd.DataFrame({"protein": np.arange(NP), "cols": [np.array([i % G], np.int32) for i in range(NP)]})
        links = pd.DataFrame({"protein_a": rng.integers(0, NP, n2), "protein_b": rng.integers(0, NP, n2),
                              "combined_score": rng.integers(150, 1000, n2)})
        base = _peak_bytes(reset=True)
        C.string_pairs(prot, links, pk)
        res["delta"] = _peak_bytes() - base
    else:
        genes = pd.DataFrame({"col": np.arange(G), "chrom": rng.choice([str(i) for i in range(1, 23)], G),
                              "start": rng.integers(0, 10 ** 8, G), "strand": rng.choice([-1, 1], G).astype(np.int8),
                              "hgnc_matched_by": rng.integers(-1, 3, G)})
        genes["end"] = genes["start"] + rng.integers(100, 10 ** 5, G)
        S = 2600
        cols = [np.unique(rng.integers(0, G, int(rng.integers(5, 300)))).astype(np.int32) for _ in range(S)]
        sets = C.set_matrix(pd.DataFrame({"set_id": np.arange(S), "cols": cols}),
                            pd.DataFrame({"set_id": np.arange(S), "source": rng.choice(["reactome", "hallmark"], S),
                                          "n_present": [c.size for c in cols]}), G)
        z = np.zeros(0, np.int64)
        rs = pd.DataFrame({"col_lo": np.zeros(0, np.int32), "col_hi": np.zeros(0, np.int32),
                           "paralogue_identity_max": np.zeros(0, np.float32),
                           "pseudogene_name_rule": np.zeros(0, np.int8)})
        ctx = {"pair_keys": pk, "pair_bits": np.ones(pk.size, np.int8), "genes": genes, "G": G, "D": 4,
               "pooled_cpm": rng.random(G) * 100, "sets": sets, "string": (z, z.astype(np.int16), z.astype(np.int16)),
               "read_sharing": rs}
        os.makedirs(os.path.join(tmp, "xref", "crossref", "flags"), exist_ok=True)
        base = _peak_bytes(reset=True)
        C.write_gene_pairs(tmp, ctx, {"rows": {}, "counts": {}})
        res["delta"] = _peak_bytes() - base
        ctx["pair_keys"] = pk

        class _Stop(Exception):
            pass

        def _stop(ctx):
            raise _Stop()
        C.drug_pair_values = _stop                      # the pair flags only (the drug pairs follow them)
        base = _peak_bytes(reset=True)
        try:
            C.flag_pairs(tmp, ctx)
        except _Stop:
            pass
        res["delta_flags"] = _peak_bytes() - base
print(json.dumps(res))
"""


def phase_memory(ctx):
    """The resident peak of each phase whose hold the review found too small (XR-1..XR-4) stays within its hold
    (1.10 x hold + 10 MB), measured in a child process from a high-water mark reset after the inputs are built:
    cc_fit_block at the gene block (E2 fit part); drug_target_tests at 120 and 1,200 tests x G 3,000 (hold T without
    the context; the growth between them within 1.10 x the hold's growth + 10 MB: no per-row bytes); string_pairs at
    0.6 M and 1.5 M links (hold S without the links frame); write_gene_pairs and the pair flags at 0.3 M and 0.9 M
    pairs, G 62,713 (holds P and F). The delivered code (35 B per drug-target row, 138 B per link, 440 B per pair of
    a 1 M block, 2 x the cc hold) fails each."""
    if not sys.platform.startswith("linux"):
        raise H.Skip("the probes reset the high-water mark through /proc/self/clear_refs (Linux)")
    E, C = _E(), _C()
    D, DR = 1132, 380
    blk_c = E.CC_GENE_BLOCK
    rows, ok = [], True

    def probe(*a):
        tmp = tempfile.mkdtemp(prefix="xref_mem_")
        try:
            r = subprocess.run([sys.executable, "-c", _CHILD_PHASES, REPO, a[0], str(a[1]), tmp, str(a[2])],
                               capture_output=True, text=True, cwd=REPO)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if r.returncode != 0:
            raise AssertionError(f"child {a} failed: {r.stderr[-800:]}")
        return json.loads(r.stdout.strip().splitlines()[-1])

    def within(name, meas, hold):
        nonlocal ok
        good = meas <= 1.10 * hold + 10e6
        ok = ok and good
        rows.append(f"{name} {meas / 1e6:.0f} MB (hold {hold / 1e6:.0f}){'' if good else ' OVER'}")

    r = probe("cc", blk_c, 0)
    within(f"cc_fit_block B {blk_c}", r["delta"], blk_c * D * E.CC_FIT_BYTES)
    G = 3000
    b = min(C.DT_GENE_BLOCK, G)
    per = max(1, 100_000 // G)

    def t_hold(nt):
        return max(D * b * 30 + (DR - 1) * b * 80, min(per, nt) * G * C.DT_ROW_BYTES) + nt * b * 16
    d1, d2 = probe("dt", 60, G), probe("dt", 600, G)
    within("drug_target_tests 120 tests", d1["delta"], t_hold(120))
    within("drug_target_tests 1,200 tests", d2["delta"], t_hold(1200))
    within("its growth", d2["delta"] - d1["delta"], t_hold(1200) - t_hold(120))
    for nl in (600_000, 1_500_000):
        r = probe("string", 300_000, nl)
        within(f"string_pairs {nl / 1e6:.1f} M links", r["delta"],
               300_000 * 15 + min(C.STRING_LINK_BLOCK, nl) * C.STRING_BLOCK_BYTES)
    for npairs in (300_000, 900_000):
        r = probe("pairs", npairs, 0)
        within(f"write_gene_pairs {npairs / 1e6:.1f} M pairs", r["delta"],
               npairs * 21 + min(C.PAIR_BLOCK, npairs) * C.GP_BLOCK_BYTES)
        within("pair flags", r["delta_flags"], npairs * C.PAIR_FLAG_BYTES + 32_000_000)
    return ok, "; ".join(rows)


STAGE_RUNS = 3          # stage_memory: runs at most, while a temporary was never seen by the polling


def stage_memory(ctx):
    """test_scale's rules at the fixture's width (review XR-5): stage xref alone on a hard-linked copy of the fixture
    output (TAHOEMAP_TEST_CHUNKS=min, the base options), its peak (VmHWM of the child, _helpers.run_streamed) against
    common.mem_need (peak <= 1.10 x need + 0.10 GB, need <= 3 x peak + 0.5 GB), every output against disk_bytes
    (10 % + 1 MB; keys with a disk_bound: at most the bound), the temporaries against tmp_bytes and no file outside
    need(), through test_scale.measure_checks. The delivered code gave 0.286 GB against 0.114 GB here.
    A temporary is seen only by polling (every 0.1 s); at this width .dt_stats.tmp lives for about that long, so a run
    whose only problem is a temporary never seen (0 B) is repeated, up to STAGE_RUNS runs, with the largest size
    seen per temporary over the runs; a temporary seen at a wrong size fails at once."""
    import test_scale as TS
    src = _need_out(ctx)
    dst = _link_copy(src, os.path.join(ctx.workdir, f"xref_mem_seed{ctx.seed}"), skip=())
    cache = os.path.join(ctx.workdir, f"reference_cache_seed{ctx.seed}")
    opts, _dropped = H.base_options(cache, memory=float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB", "6")))
    need = TS.get_need("xref", TS.dims_for(dst), TS.parse_opts("xref", ctx.data, dst, opts))
    polls = {k: TS._key_path(k[4:], dst, cache) for k in need.tmp_bytes}
    env = dict(os.environ, TAHOEMAP_TEST_CHUNKS="min")
    argv = [sys.executable, "-m", "tahoemap", "xref", "--data", ctx.data, "--out", dst, *opts]
    seen: dict = {}
    for run in range(1, STAGE_RUNS + 1):
        start = time.time()
        info = H.run_streamed(argv, os.path.join(ctx.workdir, f"xref_mem_seed{ctx.seed}.log"), env=env, cwd=REPO,
                              poll_paths=polls)
        if info.code != 0:
            return False, f"stage xref exit {info.code}"
        for k, v in info.poll_max.items():
            seen[k] = max(seen.get(k, 0), v)
        info.poll_max = dict(seen)
        probs, mem_ok, txt = TS.measure_checks(need, info, dst, cache, TS.stage_files(dst, "xref", start), 30)
        if mem_ok is None:
            raise H.Skip(f"peak memory not measurable here ({txt})")
        unseen = [k for k in need.tmp_bytes if seen.get(k, 0) == 0]
        if not probs or len(probs) != len(unseen) or not all(p.startswith("temporary ") for p in probs):
            break
    return not probs, f"{txt}; {run} run(s); problems {probs[:5]}"


def corr_w0_twins(ctx):
    """corr_with_s_W0 / corr_with_g2m_W0 equal Pearson r of W1 with the module's W1 over the non-vehicle wells within
    1e-6 (review XR-8: the uncorrected twins of corr_with_s / corr_with_g2m)."""
    out = _need_out(ctx)
    g = _pq(out, "xref/effects/genes.parquet", ["col", "corr_with_s_W0", "corr_with_g2m_W0"])
    w = _pq(out, "atlas/effects/wells.parquet", ["w", "is_vehicle"]).sort_values("w")
    mw = _pq(out, "xref/effects/module_wells.parquet")
    nv = np.flatnonzero(~w["is_vehicle"].to_numpy(bool))
    W1 = np.load(os.path.join(out, "atlas", "effects", "W1.npy"), mmap_mode="r")
    worst, n = 0.0, 0
    mods = _pq(out, "xref/effects/modules.parquet", ["module_x", "list_name"])
    mx_of = dict(zip(mods["list_name"].astype(str), mods["module_x"].astype(int)))
    for lst, name in zip(_E().CC_LISTS, ("corr_with_s_W0", "corr_with_g2m_W0")):
        zs = mw[mw["module_x"] == mx_of[lst]].sort_values("w")["W1"].to_numpy(np.float64)[nv]
        for c in range(0, len(g), max(1, len(g) // 40)):
            x = np.asarray(W1[nv, c], dtype=np.float64)
            m = np.isfinite(x) & np.isfinite(zs)
            if m.sum() < 3 or np.std(x[m]) == 0 or np.std(zs[m]) == 0:
                continue
            r = np.corrcoef(x[m], zs[m])[0, 1]
            worst = max(worst, abs(r - float(g[name].iloc[c])))
            n += 1
    del W1
    return worst < 1e-6 and n > 0, f"{n} token values; largest difference {worst:.2e}"


# ============================================================================== fixture checks
def module_columns_via_core(ctx):
    """The module arrays equal atlas_core.token_set_effects for the same token sets (CORE-61)."""
    out = _need_out(ctx)
    from tahoemap import atlas_core
    mods = _pq(out, "xref/effects/modules.parquet")
    gk = _pq(out, "atlas/effects/keys/genes.parquet", ["col", "token_id"]).sort_values("col")
    tok = gk["token_id"].to_numpy(np.int64)
    sets = {str(int(x)): [int(tok[i]) for i in c] for x, c, n in zip(mods["module_x"], mods["cols"], mods["n_tokens"])
            if n}
    res = atlas_core.token_set_effects(out, sets, 6.0)
    md = _pq(out, "xref/effects/module_drugdoses.parquet")
    mw = _pq(out, "xref/effects/module_wells.parquet")
    bad = []
    for k, r in res.items():
        a = md[md["module_x"] == int(k)].sort_values("dd")
        w = mw[mw["module_x"] == int(k)].sort_values("w")
        for c in _E().DD_ARRAYS:
            if not np.array_equal(a[c].to_numpy(np.float32), np.asarray(r[c], np.float32), equal_nan=True):
                bad.append(f"{k}:{c}")
        for c in _E().W_ARRAYS:
            if not np.array_equal(w[c].to_numpy(np.float32), np.asarray(r[c], np.float32), equal_nan=True):
                bad.append(f"{k}:{c}")
    return not bad and len(res) > 0, f"{len(res)} modules compared; differing {bad}"


def corr_with_w2(ctx):
    """corr_with_s equals Pearson r on W2 over the non-vehicle wells within 1e-6 (TABLES-59)."""
    out = _need_out(ctx)
    g = _pq(out, "xref/effects/genes.parquet", ["col", "corr_with_s", "corr_with_g2m"])
    w = _pq(out, "atlas/effects/wells.parquet", ["w", "is_vehicle"]).sort_values("w")
    mw = _pq(out, "xref/effects/module_wells.parquet")
    nv = np.flatnonzero(~w["is_vehicle"].to_numpy(bool))
    zs = mw[mw["module_x"] == 0].sort_values("w")["Z_unscaled"].to_numpy(np.float64)[nv]
    W2 = np.load(os.path.join(out, "atlas", "effects", "W2.npy"), mmap_mode="r")
    worst, n = 0.0, 0
    for c in range(0, len(g), max(1, len(g) // 40)):
        x = np.asarray(W2[nv, c], dtype=np.float64)
        m = np.isfinite(x) & np.isfinite(zs)
        if m.sum() < 3 or np.std(x[m]) == 0:
            continue
        r = np.corrcoef(x[m], zs[m])[0, 1]
        worst = max(worst, abs(r - float(g["corr_with_s"].iloc[c])))
        n += 1
    del W2
    return worst < 1e-6 and n > 0, f"{n} tokens; largest difference {worst:.2e}"


def _source_pair_keys(out):
    """{bit: sorted unique keys lo << 32 | hi} of the PAIR_SOURCES tables present in out (relations bit 0,
    comparisons/level_pairs bit 1; request xref--2)."""
    res = {}
    for bit, (rel, ca, cb) in enumerate((("relations/gene_relations.parquet", "col_a", "col_b"),
                                         ("comparisons/level_pairs.parquet", "col_x", "col_y"))):
        if not os.path.exists(os.path.join(out, *rel.split("/"))):
            continue
        t = _pq(out, rel, [ca, cb])
        a, b = t[ca].to_numpy(np.int64), t[cb].to_numpy(np.int64)
        k = (a != b) & (a >= 0) & (b >= 0)
        res[bit] = np.unique((np.minimum(a[k], b[k]) << 32) | np.maximum(a[k], b[k]))
    return res


def pairs_unordered(ctx):
    """Each pair of a PAIR_SOURCES table once (col_lo < col_hi, distinct): the union of the relations pairs and the
    comparisons level_pairs pairs; in_pair_source bit 0 set exactly on the relations pairs, bit 1 exactly on the
    level_pairs pairs (request xref--2); the sided columns are the per-token values at col_lo and col_hi, so a token
    permutation swaps them with the pair (SPACE-60)."""
    out = _need_out(ctx)
    gp = _pq(out, "xref/crossref/gene_pairs.parquet", ["col_lo", "col_hi", "in_pair_source", "chrom_lo", "chrom_hi",
                                                        "start_lo", "start_hi", "pooled_cpm_lo", "pooled_cpm_hi"])
    src = _source_pair_keys(out)
    want = np.unique(np.concatenate(list(src.values()))) if src else np.zeros(0, np.int64)
    lo, hi = gp["col_lo"].to_numpy(np.int64), gp["col_hi"].to_numpy(np.int64)
    got = (lo << 32) | hi
    bits = gp["in_pair_source"].to_numpy(np.int64)
    bit_ok = {bit: bool(np.array_equal(got[(bits & (1 << bit)) != 0], keys)) for bit, keys in src.items()}
    g = _pq(out, "reference/genes.parquet", ["col", "chrom", "start"]).sort_values("col")
    cpm = _pq(out, "atlas/effects/genes.parquet", ["col", "pooled_cpm"]).sort_values("col")["pooled_cpm"].to_numpy()
    side_ok = (np.array_equal(gp["chrom_lo"].to_numpy(object), g["chrom"].fillna("").to_numpy(object)[lo])
               and np.array_equal(gp["start_hi"].to_numpy(), g["start"].to_numpy()[hi])
               and np.allclose(gp["pooled_cpm_hi"].to_numpy(), cpm[hi].astype(np.float32)))
    ok = (np.array_equal(got, want) and bool(np.all(lo < hi)) and side_ok and 1 in src and all(bit_ok.values())
          and not bool(np.any(bits & ~3)))
    n_src = {bit: int(v.size) for bit, v in src.items()}
    return ok, (f"{len(gp)} pairs, {want.size} distinct unordered pairs of the sources (per bit {n_src}); bits set "
                f"exactly on each source's pairs {bit_ok}; sided columns per token {side_ok}")


def cc_pred_w0(ctx):
    """cc_pred_W0.npy equals the leave-one-out prediction on DD_lfc_W0 within 1e-6; shape (D, G) float32."""
    out = _need_out(ctx)
    E = _E()
    a = np.load(os.path.join(out, "xref", "effects", "cc_pred_W0.npy"))
    md = _pq(out, "xref/effects/module_drugdoses.parquet")
    s = md[md["module_x"] == 0].sort_values("dd")["DD_lfc_W0"].to_numpy(np.float64)
    g = md[md["module_x"] == 1].sort_values("dd")["DD_lfc_W0"].to_numpy(np.float64)
    L = np.load(os.path.join(out, "atlas", "effects", "DD_lfc_W0.npy"), mmap_mode="r")
    cols = np.arange(0, a.shape[1], max(1, a.shape[1] // 50))
    f = E.cc_fit_block(np.asarray(L[:, cols]), s, g)
    del L
    d = float(np.nanmax(np.abs(f["pred"].astype(np.float32) - a[:, cols])))
    D = len(_pq(out, "atlas/effects/keys/dds.parquet", ["dd"]))
    G = len(_pq(out, "atlas/effects/keys/genes.parquet", ["col"]))
    return d < 1e-6 and a.shape == (D, G) and a.dtype == np.float32, f"shape {a.shape} {a.dtype}; difference {d:.2e}"


def suite_rules_listed(ctx):
    """reference/sources.json['suite_rules'] lists every default-on matching rule with its value and an e1e107c source
    line; no suite_list:name_rules unit or flag without the option (OBJECTIVITY-15). The default-on rule
    pseudogene_name_stem of crossref is listed there with the regular expressions crossref applies, or (until
    reference applies request xref--9) in xref/info.json parts.crossref.parameters PSEUDOGENE_NAME_STEM (review
    XR-7)."""
    out = _need_out(ctx)
    C = _C()
    src = json.load(open(os.path.join(out, "reference", "sources.json"), encoding="utf-8"))
    recs = src.get("suite_rules") or []
    names = [r.get("name") for r in recs]
    want = ["name_without_bracket_suffix", "salt_words_removed", "cation_first", "greek_spelt", "combination_parts",
            "chembl_name_lookup"]
    complete = all(r.get("value") not in (None, "") and r.get("e1e107c_source") for r in recs)
    from tahoemap import flags
    ids = [f for f, e in flags.registry().items() if e.source == "suite_list:name_rules"]
    present = [f for f in ids if any(os.path.exists(os.path.join(out, "xref", p, "flags", f"{f}{x}"))
                                     for p in ("effects", "crossref") for x in (".npy", "_record.parquet"))]
    files = [p for p in ("suite_name_rule_gene_pairs.parquet", "suite_drug_pairs.parquet")
             if os.path.exists(os.path.join(out, "xref", "crossref", p))]
    applied = [C._PSEUDO_STEM.pattern, C._PSEUDO_NAME.pattern]
    rec = next((r for r in recs if r.get("name") == "pseudogene_name_stem"), None)
    info = json.load(open(os.path.join(out, "xref", "info.json"), encoding="utf-8"))
    par = ((info.get("parts") or {}).get("crossref") or {}).get("parameters", {}).get("PSEUDOGENE_NAME_STEM")
    if rec is not None:
        pseudo_ok, where = list(rec.get("value") or []) == applied, "reference/sources.json"
    else:
        pseudo_ok, where = list(par or []) == applied, "xref/info.json parameters only (request xref--9 open)"
    ok = set(want) <= set(names) and complete and not present and not files and pseudo_ok
    return ok, (f"listed {names}; pseudogene_name_stem {applied} listed in {where}: {pseudo_ok}; values and "
                f"sources complete {complete}; name-rule flags present {present}, files {files}")


def dossier_sections(ctx):
    """Each xref section built from the fixture OUT equals the rows of its source file (8.7)."""
    out = _need_out(ctx)
    X = importlib.import_module("tahoemap.surface_parts.xref")
    d = _pq(out, "xref/crossref/drugs.parquet")
    dr = int(d.loc[(d["tahoe_targets"] != "").to_numpy()].iloc[0]["drug_rank"])
    x5 = X.section_x5(out, dr, None)
    ok5 = x5.rows.reset_index(drop=True).equals(d[d["drug_rank"] == dr][list(X.X5_COLS)].reset_index(drop=True))
    g = _pq(out, "xref/effects/genes.parquet")
    x3 = X.section_x3(out, 5, None)
    ok3 = x3[0].rows.reset_index(drop=True).equals(g[g["col"] == 5][list(X.X3_COLS)].reset_index(drop=True))
    x2 = X.section_x2(out, 0, None)
    gp = _pq(out, "xref/crossref/gene_pairs.parquet")
    sub = gp[(gp["col_lo"] == 0) | (gp["col_hi"] == 0)]
    ok2 = len(x2.rows) <= len(sub) and set(x2.rows.columns) >= set(X.X2_COLS)
    dt = d.loc[(d["tahoe_target_cols"].map(len) > 0).to_numpy()]
    x6 = X.section_x6(out, int(dt.iloc[0]["drug_rank"]) if len(dt) else dr, None)
    so = _suite_out(ctx)
    sd = _pq(so, "xref/crossref/suite_drug_classes.parquet")
    k7 = int(sd["drug_rank"].iloc[0]) if len(sd) else dr
    x7 = X.section_x7(so, k7, None)
    ok7 = len(x7.rows) == int((sd["drug_rank"] == k7).sum())
    return ok5 and ok3 and ok2 and ok7, (f"X2 {len(x2.rows)} rows; X3 {ok3}; X5 {ok5}; X6 {x6.k} of {x6.n_total}; "
                                         f"X7 {len(x7.rows)} rows")


def drug_annotation_view(ctx):
    """crossref/drugs: Tahoe columns verbatim, ChEMBL parent for 93 of the 94 fixture drugs (reported), target
    counts, no prose column (replaces checks::(l); TESTS-64)."""
    out = _need_out(ctx)
    from tahoemap import schema
    d = _pq(out, "xref/crossref/drugs.parquet")
    r = _pq(out, "reference/drugs.parquet")
    cols = ["drug", "targets", "moa-broad", "moa-fine", "human-approved", "clinical-trials", "pubchem_cid"]
    m = d.merge(r[["drug_rank"] + cols], on="drug_rank", suffixes=("", "_ref"))
    verb = all((m[c].fillna("").astype(str) == m[f"{c}_ref"].fillna("").astype(str)).all() for c in cols)
    nv = d.merge(r[["drug_rank", "is_vehicle"]], on="drug_rank")
    nv = nv[~nv["is_vehicle"].astype(bool)]
    n_par = int((nv["chembl_parent"].fillna("") != "").sum())
    tt = d["tahoe_targets"].fillna("").map(lambda s: len([x for x in s.split(";") if x]))
    counts = bool((d["n_targets_both"] + d["n_tahoe_only"] == tt).all())
    spec_cols = [c.name for c in schema.spec("xref/crossref/drugs.parquet").columns]
    ok = verb and counts and list(d.columns) == spec_cols and len(d) == len(r)
    return ok, (f"{len(d)} drugs; Tahoe columns verbatim {verb}; ChEMBL parent for {n_par} of {len(nv)} drugs "
                f"(e1e107c 93 of 94); target counts {counts}; columns as the FileSpec {list(d.columns) == spec_cols}")


def dd_annotation_flags(ctx):
    """crossref/dds has the drug's columns per drug-dose; comparison results as flag ids only (replaces checks::(n);
    TESTS-65)."""
    out = _need_out(ctx)
    from tahoemap import flags
    d = _pq(out, "xref/crossref/drugs.parquet")
    dd = _pq(out, "xref/crossref/dds.parquet")
    C = _C()
    m = dd.merge(d, on="drug_rank", suffixes=("", "_drug"))
    same = all((m[c].astype(str) == m[f"{c}_drug"].astype(str)).all() for c in C.DRUG_COLS
               if c not in ("tahoe_target_cols", "chembl_human_target_cols"))
    reg = set(flags.registry())
    ids = {i for v in dd["flag_ids"].fillna("") for i in v.split(";") if i}
    ok = same and ids <= reg and len(dd) == len(_pq(out, "atlas/effects/keys/dds.parquet", ["dd"]))
    return ok, f"{len(dd)} drug-doses; drug columns equal {same}; flag ids {sorted(ids)} all registered {ids <= reg}"


def tahoe_fallback(ctx):
    """pooled_cpm comes from atlas/effects/genes.parquet only (no genes.csv or tables/genes.parquet fallback); its
    length is checked against G and the input is recorded in inputs_used (SPACE-62)."""
    C = _C()
    src = open(C.__file__, encoding="utf-8").read()
    no_fb = "genes.csv" not in src and "tables/genes.parquet" not in src
    checked = "pooled_cpm has" in src
    if not ctx.out or not os.path.exists(os.path.join(ctx.out, "xref", "info.json")):
        return no_fb and checked, f"no fallback {no_fb}; length check {checked}; fixture part skipped"
    info = json.load(open(os.path.join(ctx.out, "xref", "info.json")))["parts"]["crossref"]["inputs_used"]
    rec = info.get("atlas/effects/genes.parquet")
    return no_fb and checked and rec == "ok", f"no fallback {no_fb}; length check {checked}; inputs_used {rec}"


def _suite_ids():
    from tahoemap import flags
    return {f for f, e in flags.registry().items() if str(e.source).startswith("suite_list:")}


def _flag_files(out):
    res = set()
    for part in ("effects", "crossref"):
        d = os.path.join(out, "xref", part, "flags")
        for fn in os.listdir(d) if os.path.isdir(d) else []:
            res.add(fn.replace("_record.parquet", "").replace(".npy", ""))
    return res


def suite_off(ctx):
    """Without the option: no file of when = with_suite_lists, no suite flag id, suite_rules(opts) and suite_sets(opts)
    None (TABLES-115, -121, REVIEW-DATA-DOCS-148..154)."""
    out = _need_out(ctx)
    from tahoemap import schema
    when = [s.path for s in schema.load().specs if s.path.startswith("xref/") and s.when == "with_suite_lists"]
    present = [p for p in when if "*" not in p and os.path.exists(os.path.join(out, *p.split("/")))]
    ids = _flag_files(out) & _suite_ids()
    in_cols = set()
    for p in ("xref/crossref/drugs.parquet", "xref/crossref/dds.parquet", "xref/effects/genes.parquet"):
        in_cols |= {i for v in _pq(out, p, ["flag_ids"])["flag_ids"].fillna("") for i in v.split(";") if i}
    opts = types.SimpleNamespace(with_suite_lists=False)
    ok = (not present and not ids and not (in_cols & _suite_ids()) and _M().suite_rules(opts) is None
          and _E().suite_sets(opts) is None and len(when) > 0)
    return ok, f"{len(when)} suite FileSpecs, present {present}; suite flag files {sorted(ids)}"


def suite_classes_fixture(ctx):
    """With the option on the fixture: class memberships with routes, both tubulin memberships kept with the flag,
    not-members as notes; the e1e107c member lists of the nine classes are reported (TESTS-85)."""
    so = _suite_out(ctx)
    sd = _pq(so, "xref/crossref/suite_drug_classes.parquet")
    d = _pq(so, "xref/crossref/drugs.parquet", ["drug_rank", "drug", "flag_ids"])
    lab = dict(zip(d["drug_rank"], d["drug"]))
    mem = sd[sd["route"].isin([0, 1, 2])]
    by = {k: sorted({lab[x] for x in g["drug_rank"]}) for k, g in mem.groupby("class_key")}
    both = sd[sd["both_tubulin_rules"]]["drug_rank"].unique()
    both_ok = all(set(mem[mem["drug_rank"] == x]["class_key"]) >= {"TUBULIN_STABILISER", "TUBULIN_DESTABILISER"}
                  for x in both)
    flag_ok = all("drug_suite_both_tubulin_rules" in str(d.set_index("drug_rank").loc[x, "flag_ids"]) for x in both)
    notes = int(sd["listed_not_member"].sum())
    rep = {k: (sorted(set(by.get(k, [])) & v), len(v)) for k, v in E1_CLASSES.items()}
    ok = len(mem) > 0 and set(sd["route"]) <= {-1, 0, 1, 2, 3} and both_ok and flag_ok
    return ok, (f"{len(sd)} rows, routes {sd['route'].value_counts().to_dict()}; both tubulin rules {len(both)} drugs "
                f"(kept {both_ok}, flag {flag_ok}); not-member notes {notes}; e1e107c classes on the fixture {rep}")


def translation_flags(ctx):
    """With the option: dd_suite_class_translation on every drug-dose of the translation classes; the (dd, gene)
    flag exactly where DD_lfc > 0 on those rows; both absent without the option (TESTS-56, -112)."""
    so = _suite_out(ctx)
    rules = _M().suite_rules(types.SimpleNamespace(with_suite_lists=True))
    tcls = {k for k, v in rules["classes"].items() if not k.startswith("_") and v.get("effect") == "translation"}
    sd = _pq(so, "xref/crossref/suite_drug_classes.parquet")
    drs = set(sd[sd["route"].isin([0, 1, 2]) & sd["class_key"].isin(tcls)]["drug_rank"])
    ddk = _pq(so, "atlas/effects/keys/dds.parquet", ["dd", "drug_rank"]).sort_values("dd")
    want = ddk["drug_rank"].isin(drs).to_numpy()
    m = np.load(os.path.join(so, "xref", "crossref", "flags", "dd_suite_class_translation.npy"))
    m2 = np.load(os.path.join(so, "xref", "crossref", "flags", "dd_gene_suite_class_translation_lfc_gt_0.npy"))
    L = np.load(os.path.join(so, "atlas", "effects", "DD_lfc.npy"))
    with np.errstate(invalid="ignore"):
        w2 = want[:, None] & (L > 0)
    off = _flag_files(ctx.out) if ctx.out else set()
    absent = not ({"dd_suite_class_translation", "dd_gene_suite_class_translation_lfc_gt_0"} & off)
    ok = np.array_equal(m, want) and np.array_equal(m2, w2) and absent and want.any()
    return ok, (f"{int(want.sum())} drug-doses of {len(drs)} drugs in {sorted(tcls)}; dd flag equal "
                f"{np.array_equal(m, want)}; (dd, gene) flag equal {np.array_equal(m2, w2)} ({int(m2.sum())} set); "
                f"absent without the option {absent}")


def output_fixture(ctx):
    """On the fixture run: every FileSpec of 4.3 and 5.6 present and valid (suite files only with the option);
    gene_pairs rows = distinct unordered pairs of relations and comparisons level_pairs; drug_pairs D(D-1); test rows
    n_tests x G."""
    out = _need_out(ctx)
    from tahoemap import schema
    so = _suite_out(ctx)
    specs = [s for s in schema.load().specs if s.package == "xref" and s.path.startswith("xref/")
             and "/flags/" not in s.path and "*" not in s.path and s.kind == "parquet"]
    probs, n = [], 0
    for o, on in ((out, False), (so, True)):
        for s in specs:
            p = os.path.join(o, *s.path.split("/"))
            want = (s.when != "with_suite_lists") or on
            if os.path.exists(p) != want:
                probs.append(f"{'on' if on else 'off'} {s.path} exists {os.path.exists(p)}")
                continue
            if want:
                n += 1
                pr = schema.validate_frame(pd.read_parquet(p), s)
                if pr:
                    probs.append(f"{s.path}: {pr[:2]}")
    D = len(_pq(out, "atlas/effects/keys/dds.parquet", ["dd"]))
    G = len(_pq(out, "atlas/effects/keys/genes.parquet", ["col"]))
    info = json.load(open(os.path.join(out, "xref", "info.json")))
    rows = info["parts"]["crossref"]["rows"]
    src = _source_pair_keys(out)
    n_pairs = np.unique(np.concatenate(list(src.values()))).size if src else 0
    ncl = len(_pq(out, "xref/crossref/drug_target_classes.parquet", ["class_id"]))
    ok = (not probs and rows["gene_pairs"] == n_pairs and rows["drug_pairs"] == D * (D - 1)
          and rows["drug_target_comparisons"] == 2 * ncl * G)
    eff = info["parts"]["effects"]["rows"]
    return ok, (f"{n} files validated, problems {probs}; gene_pairs {rows['gene_pairs']} (distinct pairs of relations "
                f"and level_pairs "
                f"{n_pairs}); drug_pairs {rows['drug_pairs']} (D(D-1) {D * (D - 1)}); tests {2 * ncl} x {G}; effects "
                f"rows {eff}")


def _dd_of(out, drug, conc):
    k = _pq(out, "atlas/effects/keys/dds.parquet", ["dd", "drug", "conc"])
    m = (k["drug"].astype(str) == str(drug)) & np.isclose(k["conc"].to_numpy(np.float64), float(conc))
    return [int(x) for x in k.loc[m, "dd"]]


def planted_xref(ctx):
    """The three plants of tests/synth_plants/xref.py, from truth['plants']['xref'] (token ids and (drug, conc)
    keys): cc_shift flag at the 3 drug-doses and positive follower slopes; the planted Tahoe class has the smallest
    up-test p of its token; the bracket pair flag on the run with --with-suite-lists."""
    out = _need_out(ctx)
    t = ((ctx.truth or {}).get("plants") or {}).get("xref") or {}
    if not t:
        raise H.Skip("the fixture's truth has no xref plants (generated without tests/synth_plants/xref.py)")
    gk = _pq(out, "atlas/effects/keys/genes.parquet", ["col", "token_id"])
    col = dict(zip(gk["token_id"].astype(int), gk["col"].astype(int)))
    parts = []
    cc = t["cc_shift"]
    f = np.load(os.path.join(out, "xref", "effects", "flags", "dd_cc_module_lfc_abs_gt.npy"))
    dds = [d for x in cc["drug_doses"] for d in _dd_of(out, x[0], x[1])]
    g = _pq(out, "xref/effects/genes.parquet", ["col", "cc_slope_s", "cc_slope_g2m"]).set_index("col")
    fc = [col[x] for x in cc["follower_tokens"] if x in col]
    sl = g.loc[fc]
    ok1 = len(dds) == 3 and all(bool(f[d]) for d in dds) and bool((sl["cc_slope_s"] > 0).all()) and bool(
        (sl["cc_slope_g2m"] > 0).all())
    parts.append(f"cc_shift: flag at {[bool(f[d]) for d in dds]}; follower slopes S min "
                 f"{sl['cc_slope_s'].min():.3f}, G2M min {sl['cc_slope_g2m'].min():.3f}")
    tc = t["target_class"]
    cl = _pq(out, "xref/crossref/drug_target_classes.parquet", ["class_id", "source", "action_text", "target_symbol"])
    cid = cl.loc[(cl["source"] == 0) & (cl["action_text"] == tc["moa_fine"]) & (cl["target_symbol"] == tc["symbol"]),
                 "class_id"].tolist()
    c = col.get(int(tc["token"]))
    cmp = pd.read_parquet(os.path.join(out, "xref", "crossref", "drug_target_comparisons.parquet"),
                          columns=["col", "class_id", "direction", "log10_p"], filters=[("col", "==", c)])
    up = cmp[cmp["direction"] == 0]
    mine = up.loc[up["class_id"].isin(cid), "log10_p"]
    ok2 = len(cid) == 1 and len(mine) == 1 and float(mine.iloc[0]) <= float(up["log10_p"].min())
    parts.append(f"target_class: class {cid}, log10 p {float(mine.iloc[0]) if len(mine) else None:.3f}, smallest "
                 f"of the token's {len(up)} up tests {float(up['log10_p'].min()):.3f}")
    ok3 = True
    if "bracket_pair" in t:
        bp = t["bracket_pair"]
        so = _suite_out(ctx)
        a, b = _dd_of(so, bp["drugs"][0], bp["conc"]), _dd_of(so, bp["drugs"][1], bp["conc"])
        F = np.load(os.path.join(so, "xref", "crossref", "flags", "dd_pair_same_bracket_base_cos_lt_nsig_ge.npy"))
        ok3 = len(a) == 1 and len(b) == 1 and bool(F[a[0], b[0]]) and bool(F[b[0], a[0]])
        parts.append(f"bracket_pair (--with-suite-lists): dds {a} {b}, flag {ok3}, {int(F.sum())} positions set")
    return ok1 and ok2 and ok3, "; ".join(parts)


CHECKS = [lists_equal_e1e107c, members_every_match, module_columns_via_core, cc_fit_flag_free, cc_uncapped,
          loo_equals_refit, share_rule, corr_with_w2, module_covariates_null, pairs_unordered,
          distance_and_five_prime, string_and_sets, read_sharing_rules, cc_pred_w0, suite_rules_listed,
          dossier_sections, drug_annotation_view, dd_annotation_flags, target_comparison_columns,
          moa_unknown_counted, drug_target_topj, bh_blocked_equals_full, salt_pairs, name_rules_listed, suite_off,
          suite_classes_fixture, translation_flags, legacy_readers, cache_keys_normcase, drug_name_keys,
          need_formula, phase_memory, stage_memory, corr_w0_twins, tahoe_fallback, output_fixture,
          planted_xref]


def run(ctx, only=None):
    """[(check name, value)] for the runner (statuses by tests/_helpers.to_status)."""
    res = []
    SUITE_ON.clear()
    try:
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
    finally:
        _cleanup()
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None, help="a finished fixture output (default <W>/out_seed<S>)")
    ap.add_argument("--data", default=None, help="its data folder (default <W>/data_seed<S>)")
    ap.add_argument("--only", default=None, help="comma-separated check names")
    ap.add_argument("--with-suite-lists", action="store_true", help="accepted; the suite checks always run")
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
        st, det = H.to_status(f"test_xref::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_xref", f"test_xref::{name}", st, det, 0.0, package="xref"))
    print(f"\ntest_xref: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
