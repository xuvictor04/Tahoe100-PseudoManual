#!/usr/bin/env python3
"""test_validate_rules.py - the validate stage (tahoemap/validate.py, VERSION 10; 60-validate-genotype 2, 8.1).

    python tests/test_validate_rules.py [--workdir W] [--seed 0] [--out OUT] [--data D] [--only a,b]

Unit checks (toy inputs; the ones that need stage files use a temporary folder or the fixture output): auroc_ties,
list_collection, vlist_order_label_free, background_seeds, nan_vectors_left_out, set_dd_means_chunks,
cc_share_formula, top_dd_ties, pair_sums_equal_direct, map_mixing_ties, enrichment_rows, lineage_numbers,
modules_no_labels, module_classes_every_class, drug_class_check_pairs, line_auroc_exact, report_marks,
report_neighbour_section, suite_flags_in_lists, no_global_warning_filter, inputs_missing_recorded,
legacy_units_header_only, deprecated_names, need_formula, arm_rows_blocks, phase_memory, need_raises. Output checks
on the seed-0 fixture run of tests/run_tests.py (<W>/out_seed0; skipped when absent): row_counts, need_counts,
need_covers_outputs, report_comparisons_complete, planted_lists, planted_classes, metrics_cuts, report_order,
dossier_sections. The suite-list checks run xref (all parts) and validate with --with-suite-lists on a hard-linked
copy of the fixture output (<W>/validate_suite_seed<S>).
"""
import argparse
import importlib
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
import warnings

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "validate-genotype", "kind": "unit", "required": "land"}
VD = "validation"
SUITE_ON = {}
LEGACY_READERS = ("vault", "map", "explorer")


def _V():
    return importlib.import_module("tahoemap.validate")


def _p(out, *rel):
    return os.path.join(out, *[x for r in rel for x in r.split("/")])


def _pq(out, rel, columns=None):
    return pd.read_parquet(_p(out, rel), columns=columns)


def _need_out(ctx):
    if not ctx.out:
        raise H.Skip("no fixture output (run tests/run_tests.py --seed 0 first)")
    if not os.path.exists(_p(ctx.out, f"{VD}/sets.parquet")):
        raise H.Skip("the fixture output has no converted validate stage")
    return ctx.out


def _link_copy(src, dst, skip=()):
    if os.path.exists(dst):
        H.remove_tree(dst)

    def ign(d, names):
        return [n for n in names if os.path.abspath(d) == os.path.abspath(src) and n in skip]

    def cp(a, b):
        try:
            os.link(a, b)
        except OSError:
            shutil.copy2(a, b)
    shutil.copytree(src, dst, ignore=ign, copy_function=cp)
    return dst


def _suite_out(ctx):
    """The fixture output with xref (every part) and validate rerun with --with-suite-lists (cached per process)."""
    if "out" in SUITE_ON:
        return SUITE_ON["out"]
    src = _need_out(ctx)
    dst = _link_copy(src, os.path.join(ctx.workdir, f"validate_suite_seed{ctx.seed}"),
                     skip=("xref", VD, "vault", "map", "explorer"))
    cache = os.path.join(ctx.workdir, f"reference_cache_seed{ctx.seed}")
    opts, _dropped = H.base_options(cache, memory=float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB", "6")))
    argv = [sys.executable, "-m", "tahoemap", "run", "--data", ctx.data, "--out", dst, *opts, "--from", "xref",
            "--to", "validate", "--with-suite-lists", "--xref-parts", "effects,crossref,genotype"]
    log = os.path.join(ctx.workdir, f"validate_suite_seed{ctx.seed}.log")
    with open(log, "w", encoding="utf-8") as fh:
        r = subprocess.run(argv, cwd=REPO, stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        raise AssertionError(f"xref and validate with --with-suite-lists: exit {r.returncode} ({log})")
    SUITE_ON["out"] = dst
    return dst


# ============================================================================== toy folder of list inputs
def _toy_lists(d, perm=None, suite=False, rename=None):
    """A toy OUT with keys genes, two reference gene sets and the xref list modules (published and suite)."""
    G = 12
    tid = np.arange(100, 100 + G)
    genes = pd.DataFrame({"col": np.arange(G, dtype=np.int32), "token_id": tid, "symbol": [f"S{i}" for i in range(G)],
                          "ensembl_id": [f"E{i}" for i in range(G)], "reads_total": np.arange(G, 0, -1) * 10,
                          "data_digest": [f"{i:032x}" for i in range(G)],
                          "gene_key_tie_group": np.full(G, -1, np.int32), "gene_key_tie_size": np.ones(G, np.int32)})
    os.makedirs(_p(d, "atlas/effects/keys"), exist_ok=True)
    genes.to_parquet(_p(d, "atlas/effects/keys/genes.parquet"), index=False)
    ix = pd.DataFrame({"set_id": np.arange(4, dtype=np.int32), "source": ["hallmark", "reactome", "hgnc_group", "x"],
                       "set_name": ["H_A", "R_B", "G_C", "X_D"], "set_source_id": ["", "R-1", "7", "x1"],
                       "n_listed": np.array([3, 2, 1, 0], np.int32), "n_present": np.zeros(4, np.int32),
                       "n_unplaced": np.zeros(4, np.int32)})
    mem = pd.DataFrame({"set_id": np.array([0, 0, 0, 1, 1, 2], np.int32),
                        "member_index": np.array([0, 1, 2, 0, 1, 0], np.int32),
                        "listed_symbol": ["a", "b", "c", "d", "e", "f"],
                        "cols": [np.array([1], np.int32), np.array([2, 3], np.int32), np.array([], np.int32),
                                 np.array([4], np.int32), np.array([5], np.int32), np.array([6], np.int32)],
                        "cols_matched_by": [np.array([0])] * 6, "placed": [True] * 6})
    mods = pd.DataFrame({"module_x": np.array([0, 1], np.int16), "list_id": np.array([0, 1], np.int16),
                         "list_name": ["PUB", "SUITE"], "list_kind": np.array([0, 1], np.int8),
                         "source": ["Tirosh 2016", "suite_list:control_sets"],
                         "n_listed": np.array([2, 2], np.int16), "n_tokens": np.array([2, 1], np.int32),
                         "cols": [np.array([7, 8], np.int32), np.array([9], np.int32)]})
    lm = pd.DataFrame({"list_id": np.array([0, 0, 1], np.int16), "member_index": np.array([0, 1, 0], np.int32),
                       "list_kind": np.array([0, 0, 1], np.int8), "cols": [np.array([7], np.int32),
                                                                         np.array([8], np.int32),
                                                                         np.array([9], np.int32)]})
    if perm is not None:
        ix, mem, mods, lm = (x.sample(frac=1.0, random_state=perm).reset_index(drop=True) for x in (ix, mem, mods, lm))
    if rename:
        ix["set_name"] = ix["set_name"].map(lambda s: rename.get(s, s))
    os.makedirs(_p(d, "reference"), exist_ok=True)
    os.makedirs(_p(d, "xref/effects"), exist_ok=True)
    ix.to_parquet(_p(d, "reference/gene_set_index.parquet"), index=False)
    mem.to_parquet(_p(d, "reference/gene_set_members.parquet"), index=False)
    mods.to_parquet(_p(d, "xref/effects/modules.parquet"), index=False)
    lm.to_parquet(_p(d, "xref/effects/list_members.parquet"), index=False)
    return d


# ============================================================================== unit checks
def auroc_ties(ctx):
    """auroc counts ties 1/2 and equals the Mann-Whitney U / (n1 n2) of scipy (VALIDATE-REFERENCE-17)."""
    from scipy.stats import mannwhitneyu
    V = _V()
    rng = np.random.default_rng(3)
    bad = 0
    for _ in range(20):
        a = rng.integers(0, 6, rng.integers(1, 30)).astype(float)
        b = rng.integers(0, 6, rng.integers(1, 30)).astype(float)
        u = mannwhitneyu(a, b, alternative="two-sided").statistic / (a.size * b.size)
        bad += abs(V.auroc(a, b) - u) > 1e-12
    tie = V.auroc(np.array([1.0]), np.array([1.0]))
    return bad == 0 and tie == 0.5 and math.isnan(V.auroc(np.array([]), np.array([1.0]))), \
        f"20 random pairs with ties: {bad} differ from scipy; auroc([1],[1]) = {tie}"


def list_collection(ctx):
    """Reference sets, published and suite lists from toy files; every list kept (sizes 0, 1, 2); n_symbols_multi
    counts names on 2 tokens; suite lists absent without the option (VALIDATE-REFERENCE-06, -08, -10, -11)."""
    V = _V()
    with tempfile.TemporaryDirectory() as d:
        _toy_lists(d)
        off = V.collect_lists(d, False)
        on = V.collect_lists(d, True)
    lo = off.lists
    sizes = sorted(len(c) for c in lo["cols"])
    multi = int(lo.loc[lo["list_name"] == "H_A", "n_symbols_multi"].iloc[0])
    matched = int(lo.loc[lo["list_name"] == "H_A", "n_symbols_matched"].iloc[0])
    codes = lo["source_code"].tolist()
    ok = (off.S == 5 and on.S == 6 and 0 in sizes and 1 in sizes and 3 in sizes and multi == 1 and matched == 2
          and codes == sorted(codes) and "suite_list:control_sets" not in set(lo["source"])
          and "suite_list:control_sets" in set(on.lists["source"]))
    return ok, (f"without the option {off.S} lists (sizes {sizes}, codes {codes}), with it {on.S}; H_A matched "
                f"{matched}, multi {multi}")


def vlist_order_label_free(ctx):
    """Permuting the rows of every list input leaves vlist, members_digest and every number unchanged."""
    V = _V()
    res = []
    for perm in (None, 7, 11):
        with tempfile.TemporaryDirectory() as d:
            _toy_lists(d, perm=perm)
            ls = V.collect_lists(d, True).lists
        res.append(ls.drop(columns=["cols"]).assign(cols=[tuple(c) for c in ls["cols"]]))
    same = all(r.equals(res[0]) for r in res[1:])
    return same, f"3 row orders: {'identical' if same else 'different'} lists ({len(res[0])} rows)"


def _fake_space(U, module=None, arm=None):
    G = U.shape[0]
    fin = np.isfinite(U).all(axis=1)
    sp = types.SimpleNamespace(U=U.astype(np.float32), G=G, finite=fin, V=np.flatnonzero(fin), n_v=int(fin.sum()))
    sp.module = np.zeros(G, np.int64) if module is None else module
    sp.arm = np.zeros(G, np.int64) if arm is None else arm
    return sp


def background_seeds(ctx):
    """Background and null draws depend only on n_v and n; two lists of equal size share one null; the random-set p
    formula (VALIDATE-REFERENCE-14..-16, -18)."""
    V = _V()
    rng = np.random.default_rng(1)
    U = rng.normal(size=(40, 4))
    U /= np.linalg.norm(U, axis=1, keepdims=True)
    sp = _fake_space(U)
    sp2 = _fake_space(U[::-1].copy())
    b1, _a1 = V.background(sp)
    b2, _a2 = V.background(sp2)
    n1 = V.null_aurocs(sp, 5, b1, _a1)
    n1b = V.null_aurocs(sp, 5, b1, _a1)
    st = V.list_stats(sp.U, np.arange(5), b1, _a1)
    p = math.log10((1 + int(np.sum(n1[0] >= st["auroc_cos"] - 1e-12))) / (1 + V.NULL_SETS))
    seed_ok = np.array_equal(n1[0], n1b[0])
    a = np.random.default_rng(V.keys.label_free_seed("validate.random_pairs", 40)).integers(0, 40, V.RANDOM_PAIRS)
    return seed_ok and b1.size == V.RANDOM_PAIRS and a.size == V.RANDOM_PAIRS and np.isfinite(p), \
        (f"null of size 5 equal on two calls: {seed_ok}; {b1.size} random pairs (reversed U: other values, same "
         f"positions); p = {p:.3f}")


def nan_vectors_left_out(ctx):
    """A token with a NaN unit row is counted in n_no_vector and enters no cosine (VALIDATE-REFERENCE-13)."""
    V = _V()
    rng = np.random.default_rng(2)
    U = rng.normal(size=(10, 3))
    U /= np.linalg.norm(U, axis=1, keepdims=True)
    U[4] = np.nan
    sp = _fake_space(U)
    bg, ba = V.background(sp)
    cols = np.array([1, 2, 3, 4])
    rows = cols[sp.finite[cols]]
    st = V.list_stats(sp.U, rows, bg, ba)
    st3 = V.list_stats(sp.U, np.array([1, 2, 3]), bg, ba)
    return rows.size == 3 and st == st3, f"list of 4 tokens, 1 without a vector: {rows.size} in space, stats equal " \
                                         f"to the 3-token list: {st == st3}"


def set_dd_means_chunks(ctx):
    """set_dd arrays equal a direct mean for chunks 1, 7 and D; the unscaled and w0 twins (VALIDATE-REFERENCE-21,
    -26, -27, -30)."""
    out = _need_out(ctx)
    V = _V()
    LS = V.collect_lists(out, False)
    D = int(len(pd.read_parquet(_p(out, "atlas/effects/keys/dds.parquet"), columns=["dd"])))
    Mt = LS.matrix()
    res = {}
    old = os.environ.get("TAHOEMAP_TEST_CHUNKS")
    try:
        for c in ("1", "7", str(D)):
            os.environ["TAHOEMAP_TEST_CHUNKS"] = c
            res[c] = V.set_dd_arrays(out, LS, Mt, D, argparse.Namespace(memory_gb=6.0), V._Info())
    finally:
        if old is None:
            os.environ.pop("TAHOEMAP_TEST_CHUNKS", None)
        else:
            os.environ["TAHOEMAP_TEST_CHUNKS"] = old
    same = all(np.array_equal(res["1"][k], r[k], equal_nan=True) for r in res.values() for k in res["1"])
    Z = np.load(_p(out, "atlas/effects/DD_z.npy"))
    Zu = np.load(_p(out, "atlas/effects/DD_z_unscaled.npy"))
    W0 = np.load(_p(out, "atlas/effects/DD_lfc_W0.npy"))
    bad = 0
    for j, c in enumerate(LS.lists["cols"]):
        c = np.asarray(c, np.int64)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            for arr, k in ((Z, "mean_z"), (Zu, "mean_z_unscaled"), (W0, "mean_lfc_w0")):
                ref = np.nanmean(arr[:, c].astype(np.float64), axis=1) if c.size else np.full(D, np.nan)
                bad += int(np.sum(~np.isclose(ref, res["1"][k][j], rtol=1e-5, atol=1e-6, equal_nan=True)))
    written = np.load(_p(out, f"{VD}/set_dd_mean_z.npy"))
    return same and bad == 0 and np.array_equal(written, res[str(D)]["mean_z"], equal_nan=True), \
        f"chunks 1, 7, {D}: identical {same}; direct means: {bad} differ; written array equal"


def cc_share_formula(ctx):
    """The list share equals min(|pred|/|lfc|, 1) with the sign rules; the flag vlist_dd_cc_share_rule equals the
    e1e107c tables.cc_cleared rule (CC_SAFETY 2.0, CC_SHARE_MAX 0.5, LFC_MIN log2(1.2)) on the run's values
    (VALIDATE-REFERENCE-25)."""
    V = _V()
    pred = np.array([0.5, -0.5, 0.2, np.nan, 0.3, 2.0])
    lfc = np.array([1.0, 1.0, 0.0, 1.0, -0.6, 1.0])
    want = np.array([0.5, 0.0, 0.0, np.nan, 0.0, 1.0])
    got = V.cc_share(pred, lfc)
    ok1 = np.allclose(got, want, equal_nan=True)
    if not ctx.out or not os.path.exists(_p(ctx.out, f"{VD}/flags/vlist_dd_cc_share_rule.npy")):
        return ok1, f"toy share {got.tolist()}; no fixture flag file"
    s = np.load(_p(ctx.out, f"{VD}/set_dd_cc_share.npy")).astype(np.float64)
    m = np.load(_p(ctx.out, f"{VD}/set_dd_mean_lfc.npy")).astype(np.float64)
    with np.errstate(invalid="ignore"):
        e1 = np.isfinite(s) & (2.0 * s < 0.5) & (np.abs(m) * (1.0 - 2.0 * s) >= math.log2(1.2))
    mask = np.load(_p(ctx.out, f"{VD}/flags/vlist_dd_cc_share_rule.npy"))
    st = json.load(open(_p(ctx.out, "stages/validate.json"), encoding="utf-8")).get("flags_mode") or {}
    if st.get("flags", "normal") != "normal" or st.get("thresholds", "normal") != "normal":
        return ok1, "flag test mode in force: mask not compared"
    return ok1 and np.array_equal(e1, mask), f"toy share {got.tolist()}; mask equals the e1e107c rule: " \
                                             f"{np.array_equal(e1, mask)} ({int(mask.sum())} set)"


def top_dd_ties(ctx):
    """dd_up / dd_down: equal means ordered by dd, n_tied_beyond counted (keys.top_k; VALIDATE-REFERENCE-22, -29)."""
    from tahoemap import keys
    v = np.array([1.0, 3.0, 3.0, 2.0, 3.0, np.nan])
    idx, tb, n = keys.top_k(v, 2, np.arange(6), True)
    ok1 = list(idx) == [1, 2] and tb == 1 and n == 5
    if not ctx.out:
        return ok1, f"toy top_k {list(idx)}, tied beyond {tb}"
    out = _need_out(ctx)
    s = _pq(out, f"{VD}/sets.parquet")
    Z = np.load(_p(out, f"{VD}/set_dd_mean_z.npy")).astype(np.float64)
    bad = 0
    for j, r in s.iterrows():
        up, tbu, _n = keys.top_k(Z[j], 5, np.arange(Z.shape[1]), True)
        up = [int(x) for x in up if np.isfinite(Z[j, x])]
        bad += list(r["dd_up"]) != up or int(r["dd_up_n_tied_beyond"]) != int(tbu)
    return ok1 and bad == 0, f"toy {list(idx)} (+{tb}); fixture {len(s)} lists, {bad} differ from keys.top_k"


def pair_sums_equal_direct(ctx):
    """Every column of set_pairs equals the direct computation (explicit cross-cosine blocks) on 30 random lists
    with shared tokens on the fixture's space (VALIDATE-REFERENCE-32)."""
    out = _need_out(ctx)
    V = _V()
    sp = V._Space(out)
    rng = np.random.default_rng(5)
    G = sp.G
    lists = []
    base = rng.choice(G, 40, replace=False)
    for i in range(30):
        c = np.unique(np.concatenate([base[rng.integers(0, 40, 6)], rng.choice(G, rng.integers(0, 12))]))
        lists.append(c.astype(np.int32))
    df = pd.DataFrame({"source": "x", "source_code": 0, "list_id": [f"{i:05d}" for i in range(30)],
                       "list_name": "", "citation": "", "n_listed": 0, "n_symbols_matched": 0, "n_symbols_multi": 0,
                       "cols": lists, "members_digest": ""})
    LS = V.ListSet(lists=df, G=G)
    with tempfile.TemporaryDirectory() as d:
        V.set_pairs(d, LS, sp, LS.matrix(), argparse.Namespace(memory_gb=6.0))
        got = pd.read_parquet(_p(d, f"{VD}/set_pairs.parquet"))
    bad = []
    for _, r in got.iterrows():
        A = set(lists[int(r["vlist_a"])].tolist())
        B = set(lists[int(r["vlist_b"])].tolist())
        sh = A & B
        a = np.array(sorted(A - sh), np.int64)
        b = np.array(sorted(B - sh), np.int64)
        a, b = a[sp.finite[a]], b[sp.finite[b]]
        exp = {"n_shared": len(sh), "jaccard": len(sh) / len(A | B) if A | B else np.nan, "n_a_excl": a.size,
               "n_b_excl": b.size}
        if a.size and b.size:
            C = sp.U[a].astype(np.float64) @ sp.U[b].astype(np.float64).T
            exp["mean_cross_cos"] = C.mean()
            same = (sp.module[a][:, None] == sp.module[b][None, :]) & (sp.module[a][:, None] > 0)
            exp["share_same_module"] = same.mean()
            fa = np.isfinite(sp.xy[a]).all(axis=1)
            fb = np.isfinite(sp.xy[b]).all(axis=1)
            if fa.any() and fb.any():
                exp["nodal_centroid_dist"] = np.linalg.norm(sp.xy[a][fa].mean(0) - sp.xy[b][fb].mean(0)) / \
                    sp.spread["nodal"]
        for k, v in exp.items():
            g = float(r[k])
            if not (np.isclose(g, v, rtol=1e-4, atol=1e-5) or (np.isnan(g) and np.isnan(v))):
                bad.append((int(r["vlist_a"]), int(r["vlist_b"]), k, g, v))
    return not bad and len(got) == 30 * 29 // 2, f"{len(got)} pairs; {len(bad)} values differ: {bad[:3]}"


def map_mixing_ties(ctx):
    """Equal distances share the k-th slot fractionally; the row order does not change the value
    (VALIDATE-REFERENCE-33)."""
    V = _V()
    xy = np.array([[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1], [5, 5], [6, 5], [5, 6]], dtype=float)
    a = np.array([0, 5, 6])
    b = np.array([1, 2, 3, 4, 7])
    v1, t1 = V._map_mixing(xy, a, b, 2)
    perm = np.array([7, 3, 1, 5, 0, 2, 6, 4])
    inv = np.argsort(perm)
    v2, t2 = V._map_mixing(xy[perm], inv[a], inv[b], 2)
    v3 = V.map_mixing(xy, b, a, 2)
    return abs(v1 - v2) < 1e-12 and abs(v1 - v3) < 1e-12 and t1 > 0, \
        f"value {v1:.4f} (permuted {v2:.4f}, sides swapped {v3:.4f}); tokens with a tie at k: {t1}"


def enrichment_rows(ctx):
    """Every (unit, list) with overlap >= 1 written, one-member arms included; log10 p equals hypergeom.logsf; BH over
    every unit x list entry; expected and fold unrounded; overlap cols in member order (VALIDATE-REFERENCE-36..-39);
    overlap_independent on a toy read-sharing pair."""
    from scipy.stats import hypergeom
    from tahoemap import common
    V = _V()
    g = V._union_groups([1, 2, 3, 4], [(1, 2), (2, 3)])
    ok_toy = sorted(x.size for x in g) == [1, 3]
    out = _need_out(ctx)
    sp = V._Space(out)
    LS = V.collect_lists(out, False)
    units = V.module_units(sp)
    e = pd.read_parquet(_p(out, f"{VD}/enrichment.parquet"))
    info = json.load(open(_p(out, f"{VD}/info.json"), encoding="utf-8"))
    A, S = len(units), LS.S
    n0 = int(info["counts"]["enrichment_overlap_0"])
    bad = 0
    lp_all = np.zeros((A, S))
    for i, (m, a, toks) in enumerate(units):
        for j, c in enumerate(LS.lists["cols"]):
            c = np.asarray(c, np.int64)
            K = int(sp.finite[c].sum())
            O = int(np.isin(toks, c).sum())
            if O:
                lp = hypergeom.logsf(O - 1, sp.n_v, K, toks.size) / math.log(10)
                lp_all[i, j] = lp
                r = e[(e["module"] == m) & (e["arm_code"] == a) & (e["vlist"] == j)]
                if len(r) != 1 or not np.isclose(float(r["log10_p"].iloc[0]), lp, rtol=1e-5, atol=1e-6):
                    bad += 1
                    continue
                exp = toks.size * K / sp.n_v
                bad += not np.isclose(float(r["expected"].iloc[0]), exp, rtol=1e-12)
                oc = list(r["overlap_cols"].iloc[0])
                mo = sp.member_order[np.array(oc, np.int64)] if oc else np.zeros(0)
                bad += bool(len(oc) > 1 and np.any(np.diff(mo) < 0))
    q = common.bh_log10(lp_all.reshape(-1)).reshape(A, S)
    qd = 0
    for _, r in e.iterrows():
        i = [k for k, u in enumerate(units) if u[0] == r["module"] and u[1] == r["arm_code"]][0]
        qd += not np.isclose(float(r["log10_q"]), q[i, int(r["vlist"])], rtol=1e-5, atol=1e-6)
    ones = sum(1 for _m, a, t in units if t.size == 1)
    return ok_toy and bad == 0 and qd == 0 and len(e) + n0 == A * S, \
        (f"{A} units x {S} lists = {A * S}: {len(e)} rows + {n0} with overlap 0; {bad} rows differ; {qd} q differ; "
         f"one-member units {ones}; toy read-sharing groups {sorted(x.size for x in g)}")


def lineage_numbers(ctx):
    """median_lines_not_low, n_core_lines and core_lines recomputed from comparisons gene_line/side; the flag
    module_median_lines_not_low_lt set from the values only (VALIDATE-REFERENCE-57; TESTS-77, -106)."""
    out = _need_out(ctx)
    V = _V()
    side = np.load(_p(out, "comparisons/gene_line/side.npy"))
    nd = _pq(out, "graph/nodes.parquet", ["col", "module"])
    m = pd.read_csv(_p(out, f"{VD}/modules.csv"), keep_default_na=False, na_values=[""])
    L = side.shape[1]
    bad = 0
    for _, r in m.iterrows():
        mem = nd.loc[nd["module"] == r["module"], "col"].to_numpy(np.int64)
        med = float(np.median((side[mem] != 1).sum(axis=1)))
        core = np.flatnonzero((side[mem] != 1).mean(axis=0) >= V.LINEAGE_CORE)
        got = [int(x) for x in str(r["core_lines"]).split(";") if x not in ("", "nan")]
        bad += not np.isclose(float(r["median_lines_not_low"]), med) or got != core.tolist()
    fl = np.load(_p(out, f"{VD}/flags/module_median_lines_not_low_lt.npy"))
    want = m["median_lines_not_low"].to_numpy(np.float64) < 0.6 * L
    st = json.load(open(_p(out, "stages/validate.json"), encoding="utf-8")).get("flags_mode") or {}
    fok = np.array_equal(fl, want) if st.get("flags", "normal") == "normal" and st.get("thresholds",
                                                                                     "normal") == "normal" else True
    return bad == 0 and fok, f"{len(m)} modules: {bad} differ; flag from the values: {fok} ({int(fl.sum())} set)"


def modules_no_labels(ctx):
    """modules.csv has no label*, display, alert, grade, raised, lowered column; the best list per source by the
    smallest log10_p, ties members_digest then vlist (VALIDATE-REFERENCE-41..-43, -59; TESTS-76, -104)."""
    out = _need_out(ctx)
    V = _V()
    m = pd.read_csv(_p(out, f"{VD}/modules.csv"), keep_default_na=False, na_values=[""])
    badc = [c for c in m.columns if re.search(r"label|display|alert|grade|raised|lowered", c)]
    e = _pq(out, f"{VD}/enrichment.parquet")
    s = _pq(out, f"{VD}/sets.parquet", ["vlist", "source_code"])
    e = e.merge(s, on="vlist")
    bad = 0
    for _, r in m.iterrows():
        for c, src in enumerate(V.LIST_SOURCES):
            d = e[(e["module"] == r["module"]) & (e["source_code"] == c)]
            if not len(d):
                bad += int(r[f"best_{src}_vlist"]) != -1
                continue
            d = d[d["log10_p"] == d["log10_p"].min()].sort_values(["members_digest", "vlist"])
            bad += int(r[f"best_{src}_vlist"]) != int(d["vlist"].iloc[0])
    return not badc and bad == 0, f"{len(m)} modules; columns with label words {badc}; best lists differ {bad}"


def module_classes_every_class(ctx):
    """Every class with >= 1 drug-dose has a row per module; no 25 % rule (a class leading every module is still
    written); 'unclear' is a class when Tahoe records it (VALIDATE-REFERENCE-49..-51, -53; TESTS-105, -107)."""
    out = _need_out(ctx)
    cls = _pq(out, f"{VD}/classes.parquet")
    mc = _pq(out, f"{VD}/module_classes.parquet")
    M = int(len(_pq(out, "graph/modules.parquet", ["module"])))
    with_dd = cls[cls["n_dd"] > 0]
    per = mc.groupby("vclass").size()
    full = bool(len(per) == len(with_dd) and (per == M).all())
    dm = _pq(out, "xref/crossref/drugs.parquet", ["moa-broad", "moa-fine"])
    texts = set(dm["moa-broad"].dropna().astype(str)) | set(dm["moa-fine"].dropna().astype(str))
    unclear = [t for t in texts if t.lower() in ("unclear", "unknown")]
    has = all(((cls["class_text"] == t).any()) for t in unclear)
    plural = bool(cls["class_text"].str.contains(r"\binhibitors\b").any() and not
                  (dm["moa-fine"].astype(str).str.contains(r"\binhibitors\b").any()))
    return full and has and not plural, (f"{len(with_dd)} classes with a drug-dose x {M} modules = {len(mc)} rows "
                                         f"(every class in every module: {full}); 'unclear'/'unknown' texts "
                                         f"{unclear} are classes: {has}")


def drug_class_check_pairs(ctx):
    """Same-molecule pairs are left out; one row per class and subset; NaN when not computable
    (VALIDATE-REFERENCE-70..-72)."""
    out = _need_out(ctx)
    V = _V()
    cls = _pq(out, f"{VD}/classes.parquet")
    dcc = _pq(out, f"{VD}/drug_class_check.parquet")
    keyd = _pq(out, "atlas/effects/keys/dds.parquet", ["dd", "drug_rank", "is_vehicle"]).sort_values("dd")
    dp = _pq(out, "xref/crossref/drug_pairs.parquet", ["dd", "dd_b", "same_molecule"])
    same = set(zip(dp.loc[dp["same_molecule"], "dd"], dp.loc[dp["same_molecule"], "dd_b"]))
    vecs = np.load(_p(out, "embed/drugdose_vectors.npy"))
    ok_rows = len(dcc) == 2 * len(cls) and set(dcc["subset"]) <= {0, 1}
    bad = 0
    for _, c in cls.head(15).iterrows():
        dd = keyd[np.isin(keyd["drug_rank"], np.asarray(c["drugs"])) & ~keyd["is_vehicle"]]["dd"].to_numpy()
        dd = dd[np.isfinite(vecs[dd]).all(axis=1) & (np.linalg.norm(np.nan_to_num(vecs[dd]), axis=1) > 0)]
        n_pairs = sum(1 for a, b in itertools.combinations(sorted(dd), 2) if (a, b) not in same)
        r = dcc[(dcc["vclass"] == c["vclass"]) & (dcc["subset"] == 0)]
        bad += int(r["n_pairs_within"].iloc[0]) != n_pairs
    nan_ok = bool(dcc.loc[dcc["n_pairs_within"] == 0, "mean_cos_within"].isna().all())
    return ok_rows and bad == 0 and nan_ok, (f"{len(dcc)} rows for {len(cls)} classes; within-pair counts without "
                                             f"same-molecule pairs: {bad} of 15 differ; NaN without pairs: {nan_ok}")


def line_auroc_exact(ctx):
    """Exact enumeration when C(n, k) - 1 <= LINE_PERM (p equals the exact permutation p), Monte Carlo otherwise;
    seed from sizes and dd (VALIDATE-REFERENCE-84, -85; TESTS-108)."""
    V = _V()
    x = np.array([5.0, 4.0, 3.0, 1.0, 2.0, 0.0, 0.5])
    g = np.array([1, 1, 0, 0, 0, 0, 0], bool)
    au, lp, meth, npm = V.line_auroc_test(x, g, V.LINE_PERM, 1)
    allc = list(itertools.combinations(range(7), 2))
    stats = [V.auroc(x[list(c)], x[[i for i in range(7) if i not in c]]) for c in allc]
    p = sum(1 for s in stats if s >= au - 1e-12) / len(allc)
    rng = np.random.default_rng(0)
    xx = rng.normal(size=30)
    gg = np.zeros(30, bool)
    gg[:10] = True
    a2, l2, m2, n2 = V.line_auroc_test(xx, gg, V.LINE_PERM, 9)
    a3, l3, _m3, _n3 = V.line_auroc_test(xx, gg, V.LINE_PERM, 9)
    return meth == "exact" and abs(10 ** lp - p) < 1e-12 and m2 == "monte_carlo" and n2 == V.LINE_PERM and l2 == l3, \
        f"exact p {10 ** lp:.4f} = {p:.4f} over {len(allc)}; 30 lines: {m2} with {n2} arrangements, same seed same p"


def _report(out):
    with open(_p(out, f"{VD}/report.md"), encoding="utf-8") as fh:
        return fh.read()


def _own_words(txt):
    """The report without its xref-derived spans (the lines starting 'Cross-reference:' and the columns whose header
    starts with 'Xref'): the words the suite writes itself (contract 1.6: source text quoted in xref units is not
    scanned)."""
    out, head = [], None
    for ln in txt.split("\n"):
        if ln.startswith("Cross-reference:"):
            continue
        if ln.startswith("|"):
            cells = ln.strip().strip("|").split("|")
            if head is None and not re.match(r"^\s*\|?\s*:?-{2,}", ln):
                head = [c.strip() for c in cells]
            keep = [c for i, c in enumerate(cells) if not (head and i < len(head) and head[i].startswith("Xref"))]
            out.append("|" + "|".join(keep) + "|")
            continue
        head = None
        out.append(ln)
    return "\n".join(out)


def report_marks(ctx):
    """Every capped table has a 'k of N' line naming the file; list names only in Cross-reference lines or Xref
    columns; flag ids only in Flags lines or columns; no BANNED_WORDS, no alert sign, no arrow, no 'novel', 'raised
    by', 'lowered by', 'wild type', 'presumed', 'natural knockout' (VALIDATE-REFERENCE-91..-103; TESTS-120)."""
    from tahoemap import common, flags
    out = _need_out(ctx)
    txt = _report(out)
    hits = common.banned_hits(_own_words(txt))
    names = set(_pq(out, f"{VD}/sets.parquet", ["list_name"])["list_name"].astype(str))
    ids = set(flags.registry())
    bad_name, bad_flag = [], []
    head = None
    for ln in txt.split("\n"):
        if ln.startswith("|") and head is None:
            head = [c.strip() for c in ln.strip().strip("|").split("|")]
            continue
        if not ln.startswith("|"):
            head = None
        if ln.startswith("Cross-reference:") or ln.startswith("Flags:"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")] if ln.startswith("|") else [ln]
        for i, c in enumerate(cells):
            h = head[i] if head and i < len(head) else ""
            for nm in names:
                if nm and len(nm) > 3 and re.search(rf"\b{re.escape(nm)}\b", c) and not h.startswith("Xref"):
                    bad_name.append((nm, ln[:60]))
            for f in ids:
                if f in c and not h.startswith("Flags"):
                    bad_flag.append((f, ln[:60]))
    capped = [ln for ln in txt.split("\n") if " of " in ln and "(all: " in ln]
    return not hits and not bad_name and not bad_flag and bool(capped), \
        (f"banned {hits[:3]}; list names outside xref marks {bad_name[:2]}; flag ids outside flag marks "
         f"{bad_flag[:2]}; {len(capped)} 'k of N' lines naming a file")


def report_neighbour_section(ctx):
    """Section 4 rows ordered by (share desc, dd, dd_b), the first NB_TABLE_MAX; the counts by flag id equal the
    counts of the dd_pairs flag masks (TESTS-53, VALIDATE-REFERENCE-77..-80; TESTS-109)."""
    out = _need_out(ctx)
    V = _V()
    txt = _report(out)
    sec = txt.split("## 4. Neighbouring wells")[1].split("## 5.")[0]
    rows = [ln for ln in sec.split("\n") if ln.startswith("| ") and not ln.startswith("| dd ")]
    dds = [(int(r.split("|")[1]), int(r.split("|")[3])) for r in rows]
    dp = _pq(out, "tables/dd_pairs.parquet", ["dd", "dd_b", "share"])
    v = dp["share"].to_numpy(np.float64)
    o = np.lexsort((dp["dd_b"].to_numpy(), dp["dd"].to_numpy(), np.where(np.isfinite(v), -v, np.inf)))
    want = [(int(a), int(b)) for a, b in zip(dp["dd"].to_numpy()[o], dp["dd_b"].to_numpy()[o])][:V.NB_TABLE_MAX]
    ti = json.load(open(_p(out, "tables/info.json"), encoding="utf-8"))
    cnt_line = [ln for ln in sec.split("\n") if ln.startswith("Flags: rows of tables/dd_pairs.parquet")]
    bad = 0
    for f in (ti.get("neighbour_flags") or {}):
        pth = _p(out, f"tables/flags/{f}.npy")
        if os.path.exists(pth):
            n = int(np.load(pth).sum())
            bad += not (cnt_line and f"{f} {n}" in cnt_line[0])
    return dds == want and bad == 0, f"{len(dds)} rows in the declared order: {dds == want}; flag counts differ {bad}"


def suite_flags_in_lists(ctx):
    """With the option, the suite translation-class flag id appears in dd_up_flags where xref sets it; no list
    filtered by it (VALIDATE-REFERENCE-28; TESTS-58)."""
    so = _suite_out(ctx)
    s = _pq(so, f"{VD}/sets.parquet")
    fid = "dd_suite_class_translation"
    pth = _p(so, f"xref/crossref/flags/{fid}.npy")
    if not os.path.exists(pth):
        return ("skip", f"{fid} not written by the xref stage of this run")
    m = np.load(pth)
    bad = 0
    n_hits = 0
    for _, r in s.iterrows():
        for d, ids in zip(r["dd_up"], r["dd_up_flags"]):
            has = fid in str(ids).split(";")
            n_hits += has
            bad += has != bool(m[int(d)])
    Z = np.load(_p(so, f"{VD}/set_dd_mean_z.npy"))
    filtered = int(sum(1 for j, r in s.iterrows() if len(r["dd_up"]) < min(5, int(np.isfinite(Z[j]).sum()))))
    return bad == 0 and filtered == 0, f"{n_hits} listed drug-doses carry {fid}; {bad} differ from the mask; " \
                                       f"{filtered} lists shorter than their finite drug-doses allow"


def no_global_warning_filter(ctx):
    """Importing and running validate leaves warnings.filters unchanged (VALIDATE-REFERENCE-104)."""
    out = _need_out(ctx)
    before = list(warnings.filters)
    V = importlib.reload(_V())
    with tempfile.TemporaryDirectory() as d:
        cp = _link_copy(out, os.path.join(d, "o"), skip=("vault", "map", "explorer"))
        H.remove_tree(_p(cp, VD))
        V.run_stage(cp, argparse.Namespace(with_suite_lists=False, memory_gb=6.0))
    after = list(warnings.filters)
    return before == after, f"{len(before)} filters before, {len(after)} after"


def inputs_missing_recorded(ctx):
    """Without reference/ and xref/genotype/ the stage writes zero-row tables and names the inputs in inputs_missing;
    any other error propagates (VALIDATE-REFERENCE-107)."""
    out = _need_out(ctx)
    V = _V()
    with tempfile.TemporaryDirectory() as d:
        cp = _link_copy(out, os.path.join(d, "o"), skip=("vault", "map", "explorer", "reference"))
        H.remove_tree(_p(cp, VD))
        H.remove_tree(_p(cp, "xref/genotype"))
        V.run_stage(cp, argparse.Namespace(with_suite_lists=False, memory_gb=6.0))
        info = json.load(open(_p(cp, f"{VD}/info.json"), encoding="utf-8"))
        n_ult = len(pd.read_parquet(_p(cp, f"{VD}/unit_list_tests.parquet")))
        n_mo = len(pd.read_parquet(_p(cp, f"{VD}/module_organs.parquet")))
        miss = {m["path"] for m in info["inputs_missing"]}
        os.remove(_p(cp, "embed/gene_unit.npy"))
        try:
            V.run_stage(cp, argparse.Namespace(with_suite_lists=False, memory_gb=6.0))
            raised = False
        except (OSError, FileNotFoundError):
            raised = True
    want = {"reference/gene_set_index.parquet", "xref/genotype/units.parquet"}
    return n_ult == 0 and n_mo == 0 and want <= miss and raised, \
        f"unit_list_tests {n_ult} rows, module_organs {n_mo} rows; inputs_missing {sorted(miss)}; required input " \
        f"absent raises: {raised}"


def legacy_units_header_only(ctx):
    """Each legacy unit of 2.18 exists with its e1e107c header and zero rows; the legacy surface stages of the run
    (vault, map, explorer) finished on them."""
    out = _need_out(ctx)
    from tahoemap.schema_parts import validate_genotype as P
    bad = []
    for name, cols in P.LEGACY_HEADERS.items():
        pth = _p(out, f"{VD}/{name}")
        if not os.path.exists(pth):
            bad.append(f"{name} missing")
            continue
        df = pd.read_csv(pth)
        if list(df.columns) != list(cols) or len(df):
            bad.append(f"{name}: {len(df)} rows, header equal {list(df.columns) == list(cols)}")
    st = {s: os.path.exists(_p(out, f"stages/{s}.json")) for s in LEGACY_READERS}
    ran = [s for s, v in st.items() if v]
    return not bad, (f"{len(P.LEGACY_HEADERS)} legacy units with the e1e107c header and zero rows; problems {bad}; "
                     f"legacy surface stages of this run: {ran or 'none (they did not run)'}")


def deprecated_names(ctx):
    """validate.README, TL_WORDS, DRIVER_MIN_Z, LINEAGE_MAX_SHARE resolve through __getattr__."""
    V = _V()
    ok = all(hasattr(V, n) for n in V.DEPRECATED) and V.README.startswith("# validate") and V.DRIVER_MIN_Z == 3.0
    return ok, f"{sorted(V.DEPRECATED)} resolve"


def need_formula(ctx):
    """`validate.need` and `genotype.need_part` at `common.REAL_DIMS`: the phase holds of 4.1 and 4.3, the peak, and
    the disk entries of 4.2 and 4.3 (the numbers the delivery reports; the genotype phase T reads comparisons' set
    test holds from `comparisons.need`, so it follows that stage's measured numbers)."""
    from tahoemap import common
    from tahoemap.xref_parts import genotype as GT
    V = _V()
    o = argparse.Namespace(out=None, with_suite_lists=False, memory_gb=6.0, relations_top="100",
                           response_drugdoses="10", xref_parts="genotype", data=None)
    nd = V.need(common.REAL_DIMS, o)
    ng = GT.need_part(common.REAL_DIMS, o)
    v_mem, g_mem = nd.mem_gb, ng.mem_gb
    v_disk = sum(nd.disk_bytes.values()) / 1e9
    v_bound = sum(max(v, nd.disk_bound.get(k, 0)) for k, v in nd.disk_bytes.items()) / 1e9
    g_disk = sum(ng.disk_bytes.values()) / 1e9
    v_tmp = sum(nd.tmp_bytes.values()) / 1e9
    peaks = (next(iter(nd.mem_holds)).split(":")[0], next(iter(ng.mem_holds)))
    ok = (peaks[0] == "E enrichment" and peaks[1].startswith("T tests") and 0.9 <= v_mem <= 1.2
          and 1.2 <= v_disk <= 1.6 and 5.0 <= v_bound <= 6.0 and 2.0 <= g_mem <= 3.2 and 4.0 <= g_disk <= 4.7
          and set(nd.tmp_bytes) == {f"tmp:{VD}/_tmp/arm_gene_list_cos"} and 0.6 <= v_tmp <= 0.75
          and not ng.tmp_bytes)
    return ok, (f"validate: peak phase {peaks[0]}, mem_need {v_mem:.3f} GB, disk {v_disk:.3f} GB (with the bounds "
                f"{v_bound:.3f} GB), temporaries {v_tmp:.3f} GB; genotype: peak hold {peaks[1]}, mem_need "
                f"{g_mem:.3f} GB, disk {g_disk:.3f} GB, no temporaries")


def _arm_inputs(G=360, K=8, M=4, S=30, seed=3):
    """Synthetic space (some tokens without a vector or without half vectors), modules with and without opposite
    arms, and lists of the tokens (G x S matrix), for arm_gene_list_cos and _count_rows."""
    from scipy import sparse
    rng = np.random.default_rng(seed)
    U = rng.standard_normal((G, K)).astype(np.float32)
    U /= np.linalg.norm(U, axis=1, keepdims=True)
    U[rng.choice(G, 20, replace=False)] = np.nan
    module = np.where(rng.random(G) < 0.85, rng.integers(1, M + 1, G), 0).astype(np.int64)
    arm = np.where(module > 0, np.where(rng.random(G) < 0.5, 1, -1), 0).astype(np.int64)
    sp = _fake_space(U, module, arm)
    sp.U1 = U.copy()
    sp.U1[rng.choice(G, 25, replace=False), 0] = np.nan
    sp.U2 = U.copy()
    sp.opp = {m: bool(m % 2) for m in range(1, M + 1)}
    sp.modules = pd.DataFrame({"module": np.arange(1, M + 1)})
    cols = [np.sort(rng.choice(G, int(rng.integers(1, 40)), replace=False)).astype(np.int32) for _ in range(S)]
    LS = types.SimpleNamespace(S=S, G=G, lists=pd.DataFrame({"cols": pd.Series(cols, dtype=object)}))
    r = np.concatenate(cols).astype(np.int64)
    c = np.concatenate([np.full(x.size, j) for j, x in enumerate(cols)])
    Mt = sparse.csr_matrix((np.ones(r.size, np.float32), (r, c)), shape=(G, S))
    return sp, LS, Mt


def _arm_direct(sp, LS, units):
    """arm_gene_list_cos rows computed one (token, list) at a time from 2.9's definitions."""
    member_of = [set(np.asarray(c, np.int64).tolist()) for c in LS.lists["cols"]]
    rows = []
    for m, a, toks in units:
        if (a != 0) != sp.opp.get(m, False):
            continue
        tl = toks.tolist()
        for j in range(LS.S):
            sh = [t for t in tl if t in member_of[j]]
            if not sh:
                continue
            for g in tl:
                I = [i for i in sh if i != g]
                u = sp.U[g].astype(np.float64)
                cs = [float(u @ sp.U[i].astype(np.float64)) for i in I]
                h = []
                for Uh in (sp.U1, sp.U2):
                    if not np.isfinite(Uh[g]).all():
                        h.append(np.nan)
                        continue
                    Ih = [i for i in I if np.isfinite(Uh[i]).all()]
                    h.append(np.mean([float(Uh[g].astype(np.float64) @ Uh[i].astype(np.float64)) for i in Ih])
                             if Ih else np.nan)
                rows.append((g, j, g in member_of[j], len(I), np.mean(cs) if I else np.nan,
                             max(cs) if I else np.nan, h[0], h[1]))
    return pd.DataFrame(rows, columns=["col", "vlist", "in_list", "n_annotated", "mean_cos", "max_cos",
                                       "mean_cos_half1", "mean_cos_half2"]).sort_values(["col", "vlist"])


def arm_rows_blocks(ctx):
    """arm_gene_list_cos (2.9, review VG-R1) with blocks and row groups of a few rows: every row equals the direct
    computation of 2.9; the file is in (col, vlist) order with row groups by col that do not overlap; the column
    temporaries validation/_tmp/arm_gene_list_cos are gone; the report rows (in_list False, mean_cos descending, col,
    vlist) and their count equal the direct ones; need()'s row count of the inputs equals the rows written."""
    from tahoemap import common
    V = _V()
    sp, LS, Mt = _arm_inputs()
    units = V.module_units(sp)
    want = _arm_direct(sp, LS, units).reset_index(drop=True)
    d = tempfile.mkdtemp(prefix="vg_arm_")
    keep = (V.ARM_BLOCK_ROWS, V.ARM_GROUP_ROWS)
    try:
        V.ARM_BLOCK_ROWS, V.ARM_GROUP_ROWS = 7, 11
        info = V._Info()
        res = V.arm_gene_list_cos(d, LS, sp, units, Mt, info)
        got = pd.read_parquet(_p(d, f"{VD}/arm_gene_list_cos.parquet"))
        parts = json.load(open(_p(d, f"{VD}/arm_gene_list_cos_parts.json"), encoding="utf-8"))
        tmp_gone = not os.path.exists(_p(d, f"{VD}/_tmp"))
        # need(): rows counted from graph/nodes.parquet, graph/modules.parquet, embed/gene_unit.npy and the lists
        os.makedirs(_p(d, "graph"), exist_ok=True)
        os.makedirs(_p(d, "embed"), exist_ok=True)
        pd.DataFrame({"col": np.arange(sp.G), "module": sp.module, "arm_code": sp.arm}).to_parquet(
            _p(d, "graph/nodes.parquet"))
        pd.DataFrame({"module": sp.modules["module"], "arms_opposite": [sp.opp[m] for m in sp.modules["module"]]}
                     ).to_parquet(_p(d, "graph/modules.parquet"))
        np.save(_p(d, "embed/gene_unit.npy"), sp.U)
        LS.matrix = lambda: Mt
        A, n_arm, E_rows, X_rows = V._count_rows(d, LS, sp.G)
    finally:
        V.ARM_BLOCK_ROWS, V.ARM_GROUP_ROWS = keep
        H.remove_tree(d)
    same_keys = len(got) == len(want) and all(np.array_equal(got[c].to_numpy(), want[c].to_numpy())
                                              for c in ("col", "vlist", "in_list", "n_annotated"))
    vals = same_keys and all(np.allclose(got[c].to_numpy(np.float64), want[c].to_numpy(np.float64), rtol=1e-5,
                                         atol=1e-6, equal_nan=True)
                             for c in ("mean_cos", "max_cos", "mean_cos_half1", "mean_cos_half2"))
    key = got["col"].to_numpy(np.int64) * LS.S + got["vlist"].to_numpy(np.int64)
    grp = parts["row_groups"]
    groups_ok = (len(grp) >= 3 and all(a["key_hi"] < b["key_lo"] for a, b in zip(grp, grp[1:]))
                 and sum(g["rows"] for g in grp) == len(got))
    ni = want[~want["in_list"]]
    v = ni["mean_cos"].to_numpy(np.float64)
    o = np.lexsort((ni["vlist"].to_numpy(), ni["col"].to_numpy(), np.where(np.isfinite(v), -v, np.inf)))
    top_want = ni.iloc[o[:V.REPORT_ROWS]]
    top_ok = (res.not_in_list == len(ni) and np.array_equal(res.top["col"].to_numpy(), top_want["col"].to_numpy())
              and np.array_equal(res.top["vlist"].to_numpy(), top_want["vlist"].to_numpy()))
    E_direct = sum(1 for _m, _a, t in units for c in LS.lists["cols"] if np.isin(t, np.asarray(c)).any())
    ok = (vals and bool(np.all(np.diff(key) > 0)) and groups_ok and tmp_gone and top_ok and res.rows == len(got)
          and X_rows == len(got) and E_rows == E_direct and A == len(units))
    return ok, (f"{len(got)} rows ({len(want)} direct), values equal {vals}, (col, vlist) strictly ascending "
                f"{bool(np.all(np.diff(key) > 0))}, {len(grp)} row groups not overlapping {groups_ok}, temporaries "
                f"removed {tmp_gone}, report rows equal {top_ok} ({res.not_in_list} rows not on the list); need() "
                f"counts: X_rows {X_rows}, E_rows {E_rows} (direct {E_direct}), units {A} ({len(units)})")


def _traced(fn, *a):
    import tracemalloc
    tracemalloc.start()
    try:
        r = fn(*a)
        return r, tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def phase_memory(ctx):
    """The phase holds of need() (4.1; review VG-R1, VG-R3) against the traced peak of the stage functions on
    synthetic inputs: arm_gene_list_cos (its block and row-group holds; the peak does not grow with the rows: 4 x
    the lists give more than 3 x the rows and less than 1.6 x the peak), enrichment (A S ENR_CELL_BYTES + E_rows
    ENR_ROW_BYTES) and unit_list_tests (U_g S ULT_CELL_BYTES + its T block); need() holds the imported modules."""
    import scipy.sparse  # noqa: F401  (imported before tracing: the modules are need()'s own hold)
    import scipy.stats  # noqa: F401
    from tahoemap import common
    V = _V()
    res = {}
    d = tempfile.mkdtemp(prefix="vg_mem_")
    try:
        for S in (120, 480):
            sp, LS, Mt = _arm_inputs(G=3000, K=16, M=6, S=S, seed=5)
            units = V.module_units(sp)
            r, pk = _traced(V.arm_gene_list_cos, d, LS, sp, units, Mt, V._Info())
            n_arm = max(t.size for m, a, t in units if (a != 0) == sp.opp.get(m, False))
            K = sp.U.shape[1]
            hold = (max(n_arm ** 2 * 4 + n_arm * S + 3 * n_arm * K * 8 + 3 * S * K * 8
                        + V.ARM_BLOCK_ROWS * V.ARM_BLOCK_BYTES, V.ARM_GROUP_ROWS * V.ARM_GROUP_BYTES) + sp.G * 16)
            res[f"arm S {S}"] = (r.rows, pk, hold)
        sp, LS, Mt = _arm_inputs(G=3000, K=16, M=6, S=400, seed=6)
        sp.member_order = np.arange(sp.G)
        LS.lists["members_digest"] = [f"{j:016x}" for j in range(LS.S)]
        LS.matrix = lambda: Mt
        units = V.module_units(sp)
        info = V._Info()
        e, pk = _traced(V.enrichment, d, LS, sp, units, np.zeros((0, 2), np.int64), info)
        res["enrichment"] = (len(e), pk, len(units) * LS.S * V.ENR_CELL_BYTES + len(e) * V.ENR_ROW_BYTES)
        Ug, G = 40, sp.G
        gd = _p(d, "xref/genotype/response")
        os.makedirs(gd, exist_ok=True)
        rng = np.random.default_rng(0)
        for nm in ("T", "T_strat", "T_unscaled", "log10_q_unit"):
            a = rng.standard_normal((Ug, G)).astype(np.float32)
            a[:, ::7] = np.nan
            np.save(os.path.join(gd, f"{nm}.npy"), a)
        pd.DataFrame({"geno_unit": np.arange(Ug, dtype=np.int32),
                      "unit_class": np.r_[np.zeros(Ug - 8), np.ones(8)].astype(np.int8)}).to_parquet(
            _p(d, "xref/genotype/units.parquet"))
        keep = V._xread
        V._xread = lambda out_, rel, columns=None: (pd.read_parquet(_p(out_, rel), columns=columns)
                                                    if rel.endswith(".parquet") else np.load(_p(out_, rel),
                                                                                             mmap_mode="r"))
        try:
            n, pk = _traced(V.unit_list_tests, d, LS, Mt, 0.1, V._Info())
        finally:
            V._xread = keep
        res["unit_list_tests"] = (n, pk, Ug * LS.S * V.ULT_CELL_BYTES + 8 * G * 40)
    finally:
        H.remove_tree(d)
    o = argparse.Namespace(out=None, with_suite_lists=False, memory_gb=6.0)
    nd = V.need(common.REAL_DIMS, o)
    mods = any("modules imported" in k for k in nd.mem_holds)
    within = {k: pk <= hold for k, (_n, pk, hold) in res.items()}
    (r1, p1, _), (r2, p2, _) = res["arm S 120"], res["arm S 480"]
    flat = r2 > 3 * r1 and p2 < 1.6 * p1
    ok = all(within.values()) and flat and mods
    return ok, ("; ".join(f"{k}: {n:,} rows, traced peak {pk / 1e6:.1f} MB, hold {hold / 1e6:.1f} MB"
                          for k, (n, pk, hold) in res.items())
                + f"; arm peak flat in the rows {flat}; need() holds the imported modules {mods}")


def need_raises(ctx):
    """need() and need_part() (review VG-R7, VALIDATE-REFERENCE-107): an error of comparisons.need propagates; a
    comparisons.need without the set-test phase note raises; an unreadable graph/nodes.parquet raises in
    validate.need; a missing input gives the estimate with a note."""
    from tahoemap import common, comparisons
    from tahoemap.xref_parts import genotype as GT
    V = _V()
    o = argparse.Namespace(out=None, with_suite_lists=False, memory_gb=6.0)
    got = {}
    keep = comparisons.need
    try:
        def boom(*_a, **_k):
            raise RuntimeError("broken")
        comparisons.need = boom
        try:
            GT.need_part(common.REAL_DIMS, o)
            got["error propagates"] = False
        except RuntimeError:
            got["error propagates"] = True
        comparisons.need = lambda d, op: common.Need(stage="comparisons", mem_holds={"x": 1.0}, disk_bytes={},
                                                     tmp_bytes={}, notes=["A load: 1.0 GB"])
        try:
            GT.need_part(common.REAL_DIMS, o)
            got["no phase note raises"] = False
        except ValueError:
            got["no phase note raises"] = True
    finally:
        comparisons.need = keep
    d = tempfile.mkdtemp(prefix="vg_need_")
    try:
        os.makedirs(_p(d, "graph"))
        os.makedirs(_p(d, "embed"))
        os.makedirs(_p(d, "xref/effects"))
        _toy_lists(d)
        with open(_p(d, "graph/nodes.parquet"), "wb") as fh:
            fh.write(b"not a parquet file")
        pd.DataFrame({"module": [1], "arms_opposite": [False]}).to_parquet(_p(d, "graph/modules.parquet"))
        np.save(_p(d, "embed/gene_unit.npy"), np.ones((5, 4), np.float32))
        o2 = argparse.Namespace(out=d, with_suite_lists=False, memory_gb=6.0)
        try:
            V.need(common.REAL_DIMS, o2)
            got["unreadable input raises"] = False
        except Exception as e:  # noqa: BLE001  (any error class of the parquet reader)
            got["unreadable input raises"] = not isinstance(e, AssertionError)
        os.remove(_p(d, "graph/nodes.parquet"))
        nd = V.need(common.REAL_DIMS, o2)
        got["missing input noted"] = any("not counted" in n for n in nd.notes)
    finally:
        H.remove_tree(d)
    return all(got.values()), str(got)


# ============================================================================== output checks
def row_counts(ctx):
    """Rows of every file as 4.2's formulas with the run's S, A, M, U_g (set_pairs = S (S - 1) / 2)."""
    out = _need_out(ctx)
    V = _V()
    S = len(_pq(out, f"{VD}/sets.parquet", ["vlist"]))
    sp = V._Space(out)
    A = len(V.module_units(sp))
    M = sp.M
    info = json.load(open(_p(out, f"{VD}/info.json"), encoding="utf-8"))
    n = {k: len(pd.read_parquet(_p(out, f"{VD}/{k}"))) for k in ("set_pairs.parquet", "enrichment.parquet",
                                                                 "unit_list_tests.parquet", "module_classes.parquet")}
    Ug = len(_pq(out, "xref/genotype/units.parquet", ["geno_unit"])) if os.path.exists(
        _p(out, "xref/genotype/units.parquet")) else 0
    cls = _pq(out, f"{VD}/classes.parquet")
    sets = _pq(out, f"{VD}/sets.parquet")
    ok = {"set_pairs": n["set_pairs.parquet"] == S * (S - 1) // 2,
          "enrichment": n["enrichment.parquet"] + info["counts"]["enrichment_overlap_0"] == A * S,
          "unit_list_tests": n["unit_list_tests.parquet"] == Ug * S,
          "module_classes": n["module_classes.parquet"] == M * int((cls["n_dd"] > 0).sum()),
          "space": bool((sets["n_in_space"] + sets["n_no_vector"] == sets["n_tokens"]).all())}
    return all(ok.values()), f"S {S}, A {A}, M {M}, U_g {Ug}: {ok}"


def need_counts(ctx):
    """need() on the fixture output (review VG-R1, VG-R3): the units, enrichment rows and arm token x list rows it
    counts from the inputs equal the rows the stage wrote (validation/info.json counts.rows), and the arm temporaries
    entry is that count x ARM_ROW_BYTES."""
    from tahoemap import common
    out = _need_out(ctx)
    V = _V()
    info = json.load(open(_p(out, f"{VD}/info.json"), encoding="utf-8"))
    rows = info["counts"]["rows"]
    o = argparse.Namespace(out=out, with_suite_lists=bool(info.get("with_suite_lists")), memory_gb=6.0)
    dims = common.Dims(G=int(V._Space(out).G), N=1, L=1, D=1, DR=1, P=1, NP=1, VP=1, K=64)
    nd = V.need(dims, o)
    note = [n for n in nd.notes if n.startswith("validate: S ")][0]
    m = re.search(r"A (\d+),.*E_rows (\d+) \(counted\), X_rows (\d+) \(counted\)", note)
    A = len(V.module_units(V._Space(out)))
    ok = bool(m) and int(m.group(1)) == A and int(m.group(2)) == rows["enrichment.parquet"] \
        and int(m.group(3)) == rows["arm_gene_list_cos.parquet"] \
        and nd.tmp_bytes.get(f"tmp:{VD}/_tmp/arm_gene_list_cos") == rows["arm_gene_list_cos.parquet"] * V.ARM_ROW_BYTES
    return ok, (f"need(): {note}; written: units {A}, enrichment {rows['enrichment.parquet']}, arm "
                f"{rows['arm_gene_list_cos.parquet']}; tmp {nd.tmp_bytes}")


def need_covers_outputs(ctx):
    """Every file the run wrote under validation/ and xref/genotype/ is covered by a disk key of validate.need or
    genotype.need_part (a path, a glob, as test_scale matches them), so the disk preflight counts it (fix step:
    test_xref::stage_memory found the part's files under a key that named no file)."""
    import fnmatch
    from tahoemap import common
    from tahoemap.xref_parts import genotype as GT
    out = _need_out(ctx)
    V = _V()
    info = json.load(open(_p(out, f"{VD}/info.json"), encoding="utf-8"))
    o = argparse.Namespace(out=out, with_suite_lists=bool(info.get("with_suite_lists")), memory_gb=6.0)
    G = int(V._Space(out).G)
    dims = common.Dims(G=G, N=1, L=int(len(_pq(out, "atlas/effects/keys/lines.parquet", ["line"]))), D=1, DR=1, P=1,
                       NP=1, VP=1, K=64)
    loose, n = [], 0
    for folder, nd in ((VD, V.need(dims, o)), ("xref/genotype", GT.need_part(dims, o))):
        keys_ = list(nd.disk_bytes)
        for dp, _ds, fs in os.walk(_p(out, folder)):
            for f in fs:
                rel = os.path.relpath(os.path.join(dp, f), out).replace(os.sep, "/")
                n += 1
                if not any(fnmatch.fnmatchcase(rel, k) or rel == k for k in keys_):
                    loose.append(rel)
    return not loose, f"{n} files, {len(loose)} not covered by a disk key: {loose[:8]}"


def report_comparisons_complete(ctx):
    """Report section 9 (2.15 item 9, A4; review VG-R5): every leaf of comparisons/controls.json and of the records
    sets, families, level, level_dd of comparisons/info.json is a row (key path, JSON value) of its table, with a
    'k of N' line; no value is cut; metrics.json comparisons_info holds those four records."""
    out = _need_out(ctx)
    V = _V()
    txt = _report(out)
    sec = txt.split("## 9.", 1)[1].split("\n## ", 1)[0]
    ctl = json.load(open(_p(out, "comparisons/controls.json"), encoding="utf-8"))
    ci = json.load(open(_p(out, "comparisons/info.json"), encoding="utf-8"))
    rec = {k: ci.get(k) for k in V.COMPARISONS_INFO_KEYS}
    met = json.load(open(_p(out, f"{VD}/metrics.json"), encoding="utf-8"))
    miss = []
    n = 0
    for r in (ctl, rec):
        for k, v in V._json_leaves(r):
            n += 1
            if f"| {k} | {json.dumps(v, sort_keys=True)} |" not in sec:
                miss.append(k)
    kn = sec.count("comparisons/controls.json: ") == 1 and sec.count("comparisons/info.json: ") == 1
    ok = not miss and "\u2026" not in sec and kn and met.get("comparisons_info") == rec
    return ok, (f"{n} leaves, {len(miss)} not in section 9 {miss[:5]}; ellipsis {'\u2026' in sec}; k-of-N lines "
                f"{kn}; metrics comparisons_info equal {met.get('comparisons_info') == rec}")


def planted_lists(ctx):
    """The planted lists (plants.validate_genotype.cell_cycle_lists of the truth, and with the option the suite lists
    named in the truth's gene_sets) rank among the top max(planted, ceil(N/4)) of their source by auroc_cos; the
    planted list's best module overlap has log10_q < log10(Q_CUT)."""
    out = _need_out(ctx)
    pl = ((ctx.truth.get("plants") or {}).get("validate_genotype") or {}).get("cell_cycle_lists") or {}
    names = list(pl.get("lists") or [])
    if not names:
        raise H.Skip("no planted lists in the truth (plants.validate_genotype)")
    s = _pq(out, f"{VD}/sets.parquet")
    e = _pq(out, f"{VD}/enrichment.parquet")
    q = json.load(open(_p(out, "atlas/effects/info.json"), encoding="utf-8"))["parameters"]["Q_CUT"]
    res = []
    ok = True
    for nm in names:
        r = s[s["list_name"] == nm]
        if not len(r):
            ok = False
            res.append(f"{nm} absent")
            continue
        src = int(r["source_code"].iloc[0])
        d = s[s["source_code"] == src].sort_values(["auroc_cos", "members_digest"], ascending=[False, True])
        n_pl = int(d["list_name"].isin(names).sum())
        rank = int(np.flatnonzero(d["list_name"].to_numpy() == nm)[0]) + 1
        lim = max(n_pl, math.ceil(len(d) / 4))
        ee = e[e["vlist"] == int(r["vlist"].iloc[0])]
        best = float(ee["log10_q"].min()) if len(ee) else np.nan
        ok &= rank <= lim and best < math.log10(q)
        res.append(f"{nm}: rank {rank} of {len(d)} (limit {lim}), auroc {float(r['auroc_cos'].iloc[0]):.3f}, best "
                   f"module log10 q {best:.2f}")
    return ok, "; ".join(res)


def planted_classes(ctx):
    """The planted class of the synthetic data (plants.validate_genotype.glucocorticoid_class) has auroc_z >= 0.8
    with the planted module (the module holding most of its tokens)."""
    out = _need_out(ctx)
    pc = ((ctx.truth.get("plants") or {}).get("validate_genotype") or {}).get("glucocorticoid_class") or {}
    if not pc:
        raise H.Skip("no planted class in the truth (plants.validate_genotype)")
    cls = _pq(out, f"{VD}/classes.parquet")
    c = cls[(cls["class_source"] == pc["class_source"]) & (cls["class_text"] == pc["class_text"])]
    if not len(c):
        return False, f"class {pc['class_text']} absent"
    kg = _pq(out, "atlas/effects/keys/genes.parquet", ["col", "token_id"])
    cols = kg.loc[kg["token_id"].isin([t for t in pc["token_ids"] if t is not None]), "col"].to_numpy()
    nd = _pq(out, "graph/nodes.parquet", ["col", "module"])
    mods = nd.loc[nd["col"].isin(cols) & (nd["module"] > 0), "module"]
    if not len(mods):
        return False, "the planted tokens are in no module"
    m = int(mods.value_counts().sort_index().idxmax())
    mc = _pq(out, f"{VD}/module_classes.parquet")
    r = mc[(mc["module"] == m) & (mc["vclass"] == int(c["vclass"].iloc[0]))]
    au = float(r["auroc_z"].iloc[0]) if len(r) else np.nan
    return au >= 0.8, f"class {int(c['vclass'].iloc[0])} with module M{m}: auroc_z {au:.3f}, n_dd " \
                      f"{int(r['n_dd'].iloc[0]) if len(r) else 0}"


def metrics_cuts(ctx):
    """Every count object of metrics.json states cut, k and n (TESTS-81); no grade, sign summary or direction key."""
    out = _need_out(ctx)
    m = json.load(open(_p(out, f"{VD}/metrics.json"), encoding="utf-8"))
    objs, bad = [], []

    def walk(o, path):
        if isinstance(o, dict):
            if "k" in o and ("cut" in o or "n" in o):
                objs.append(path)
                if not {"cut", "k", "n"} <= set(o):
                    bad.append(path)
            for k, v in o.items():
                if re.search(r"grade|direction|arrow|sign", str(k)):
                    bad.append(f"{path}.{k}")
                walk(v, f"{path}.{k}")
    walk(m, "$")
    return objs and not bad, f"{len(objs)} count objects; problems {bad[:5]}"


def report_order(ctx):
    """Sections 1-10 (10 with the option) in order, then Design facts and Files; section 3 present (TESTS-78)."""
    out = _need_out(ctx)
    txt = _report(out)
    heads = [ln for ln in txt.split("\n") if ln.startswith("## ")]
    want = [f"## {i}." for i in range(1, 10)]
    got = [h for h in heads if re.match(r"## \d+\.", h)]
    order_ok = [h[:5].rstrip() for h in got][:9] == [w for w in want] or [h.split(" ")[1] for h in got][:9] == \
        [f"{i}." for i in range(1, 10)]
    tail = heads[-2:] == ["## Design facts", "## Files"]
    return order_ok and tail and "## 3. Drug annotations" in heads, f"{len(heads)} sections: {heads}"


def dossier_sections(ctx):
    """Each of X4, X8, X9, X10, X10L, X11 built from the fixture OUT through surface_parts/validate_genotype.py equals
    the rows of its source file in the declared order and cap (FEASIBILITY-3, COMPLETENESS-3, -9)."""
    out = _need_out(ctx)
    X = importlib.import_module("tahoemap.surface_parts.validate_genotype")
    nd = _pq(out, "graph/nodes.parquet", ["col", "module"])
    col = int(nd.loc[nd["module"] > 0, "col"].iloc[0])
    m = int(nd.loc[nd["col"] == col, "module"].iloc[0])
    x4 = X.section_x4(out, col, None)
    mods = pd.read_csv(_p(out, f"{VD}/modules.csv"), keep_default_na=False, na_values=[""])
    r = mods[mods["module"] == m].iloc[0]
    want4 = [int(r[f"best_{s}_vlist"]) for s in X.LIST_SOURCES if int(r[f"best_{s}_vlist"]) >= 0]
    ok4 = list(x4.rows["vlist"]) == want4
    x11 = X.section_x11(out, col, {"arm_lists": 15})
    a = _pq(out, f"{VD}/arm_gene_list_cos.parquet")
    a = a[a["col"].isin(nd.loc[nd["module"] == m, "col"])]
    v = a["mean_cos"].to_numpy(np.float64)
    o = np.lexsort((a["vlist"].to_numpy(), a["col"].to_numpy(), np.where(np.isfinite(v), -v, np.inf)))
    ok11 = x11.rows[["col", "vlist"]].values.tolist() == a.iloc[o[:15]][["col", "vlist"]].values.tolist() and \
        x11.n_total == len(a)
    lines = _pq(out, "xref/genotype/lines.parquet")
    ln = int(lines.loc[lines["recorded"], "line"].iloc[0]) if lines["recorded"].any() else 0
    x8 = X.section_x8(out, ln, {"records": 12})
    rec = _pq(out, "xref/genotype/records.parquet")
    ok8 = x8[1].n_total == int((rec["line"] == ln).sum())
    x9 = X.section_x9(out, ln, {"units": 4})
    u = _pq(out, "xref/genotype/units.parquet")
    n_u = sum(1 for aa, cc in zip(u["alt_lines"], u["cmp_lines"]) if ln in set(aa) | set(cc))
    ok9 = x9[0].n_total == n_u
    od = _pq(out, "xref/genotype/organ_dd.parquet")
    dd = int(od["dd"].iloc[0]) if len(od) else 0
    x10 = X.section_x10(out, dd, {"organs": 12})
    ok10 = x10.n_total == int((od["dd"] == dd).sum()) and x10.sid == "X10"
    # X10L: the organ groups of the line's organ, through the dispatch of a line (request validate-genotype--6)
    S = importlib.import_module("tahoemap.surfaces")
    og = _pq(out, "xref/genotype/organ_groups.parquet")
    oc = lines.loc[lines["line"] == ln, "organ_code"]
    o = int(oc.iloc[0]) if len(oc) else -1
    x10l = X.section_x10l(out, ln, {"organs": 12})
    via = [s for s in S.line_sections(out, ln) if s.sid in ("X10", "X10L")]
    ok10l = x10l.n_total == (int((og["organ"] == o).sum()) if o >= 0 else 0) and x10l.sid == "X10L" and \
        [s.sid for s in via] == ["X10L"] and via[0].title == x10l.title and via[0].n_total == x10l.n_total
    return ok4 and ok11 and ok8 and ok9 and ok10 and ok10l, (
        f"X4 {ok4} ({len(x4.rows)} sources), X11 {ok11} ({x11.k} of {x11.n_total}), X8 {ok8}, X9 {ok9} ({n_u} "
        f"units), X10 {ok10}, X10L {ok10l} (line {ln}, organ {o}, {x10l.n_total} rows; line_sections ids "
        f"{[s.sid for s in via]})")


CHECKS = [auroc_ties, list_collection, vlist_order_label_free, background_seeds, nan_vectors_left_out,
          set_dd_means_chunks, cc_share_formula, top_dd_ties, pair_sums_equal_direct, map_mixing_ties,
          enrichment_rows, lineage_numbers, modules_no_labels, module_classes_every_class, drug_class_check_pairs,
          line_auroc_exact, report_marks, report_neighbour_section, suite_flags_in_lists, no_global_warning_filter,
          inputs_missing_recorded, legacy_units_header_only, deprecated_names, need_formula, arm_rows_blocks,
          phase_memory, need_raises, row_counts, need_counts, need_covers_outputs, report_comparisons_complete,
          planted_lists,
          planted_classes, metrics_cuts, report_order, dossier_sections]


def run(ctx, only=None):
    """[(check name, value)] for the runner (statuses by tests/_helpers.to_status)."""
    res = []
    SUITE_ON.clear()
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
        st, det = H.to_status(f"test_validate_rules::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_validate_rules", f"test_validate_rules::{name}", st, det, 0.0,
                                package="validate-genotype"))
    print(f"\ntest_validate_rules: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
