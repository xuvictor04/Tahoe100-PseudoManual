#!/usr/bin/env python3
"""test_relations_rules.py - the rules of the stages embed, relations and graph (plan/spec/30-space.md 8.1).

    python tests/test_relations_rules.py [--seed 0] [--work DIR] [--reuse] [--only NAME] [--out OUT --data DATA]

Unit checks build toy arrays (no run; every seed from keys.label_free_seed): the Krylov SVD, the block invariance
of the operator products, the fit set, the standardising map, the projections, the broad-component rule, the
drug-dose similarity, the partner rows (median without self, ties, rank_ba), the half rule code, the FDR curve, the
lineage numbers, the edge rule, the arm tie rule, the module numbering, the representatives, the covariates, the
partner preservation, the registry part, the legacy units, pair_cos, and the doc numbers. Output checks read the
fixture run (ctx.out inside run_tests.py; standalone: the synthetic data with every plant, run to the graph stage in
--work): complete tables, the planted sets, pairs, partners, arms and maps, the similarity table, the lineage plant,
the count units, the module drug-dose lists, the graph tables, the identical-data tokens, the balanced module, the
output relations of 8.2 item 4 and the --relations-top all run. Planted identities come from the truth file
(plants.space, by token key; TESTS-36); no planted count is written here.
"""

import argparse
import inspect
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

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (REPO, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "space", "kind": "unit", "required": "land"}

STAGES = ("embed", "relations", "graph")
FX = "atlas/effects"
ENV_CLEAR = ("TAHOEMAP_FLAGS_TEST", "TAHOEMAP_FLAG_THRESHOLDS", "TAHOEMAP_TEST_CHUNKS")
FLAG_FUNCTIONS = {"embed": ("flag_genes",), "relations": ("flag_pairs",), "graph": ("flag_modules",)}
MIX_K = 5                    # validate.map_mixing's neighbours (the rule copied below)
FORBIDDEN_CONSTANTS = ("MAX_SHARE", "MIN_JACCARD", "MIN_ABS_R")


def _mem():
    return float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB") or 6)


def _mods():
    from tahoemap import common, embed, flags, graph, keys, relations, schema, tlib
    return types.SimpleNamespace(common=common, EM=embed, flags=flags, GR=graph, keys=keys, RL=relations,
                                 schema=schema, tl=tlib)


def _seed(name, *sizes):
    return _mods().keys.label_free_seed(f"space.test_{name}", *sizes)


def _rng(name, *sizes):
    return np.random.default_rng(_seed(name, *sizes))


class _Env:
    """Clears the flag and chunk test variables for a toy check (restored afterwards)."""

    def __enter__(self):
        self.saved = {k: os.environ.pop(k) for k in ENV_CLEAR if k in os.environ}
        return self

    def __exit__(self, *a):
        for k in ENV_CLEAR:
            os.environ.pop(k, None)
        os.environ.update(self.saved)


class _Patch:
    """Sets module attributes for the duration of a with block."""

    def __init__(self, mod, **kw):
        self.mod, self.kw, self.saved = mod, kw, {}

    def __enter__(self):
        for k, v in self.kw.items():
            self.saved[k] = getattr(self.mod, k)
            setattr(self.mod, k, v)
        return self

    def __exit__(self, *a):
        for k, v in self.saved.items():
            setattr(self.mod, k, v)


def _rel_err(a, b):
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    den = max(1e-300, float(np.max(np.abs(b))) if b.size else 1.0)
    return float(np.max(np.abs(a - b))) / den if a.size else 0.0


def _t_ref(X, mu, sc):
    """The transform of 2.4.3 written out: (clip(nan_to_num(x), +-Z_CLIP) - mu[g]) / sc[g], float64."""
    Z = _mods().EM.Z_CLIP
    x = np.clip(np.nan_to_num(np.asarray(X, np.float64), nan=0.0, posinf=Z, neginf=-Z), -Z, Z)
    return (x - np.asarray(mu)[:, None]) / np.asarray(sc)[:, None]


def _unit_rows(n, k, rng):
    X = rng.standard_normal((n, k))
    return X / np.linalg.norm(X, axis=1, keepdims=True)


# ============================================================================================ the fixture
class Fix:
    """Lazy reads of one output folder and the plants.space truth."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.out = ctx.out
        self.truth = ctx.truth or {}
        self.planted = ctx.planted()
        self._c = {}
        if not os.path.exists(self.p("graph/info.json")):
            raise H.Skip(f"no graph output in {self.out} (the graph stage did not run)")

    def p(self, rel):
        return os.path.join(self.out, *rel.split("/"))

    def pq(self, rel, columns=None):
        k = (rel, tuple(columns) if columns else None)
        if k not in self._c:
            self._c[k] = pd.read_parquet(self.p(rel), columns=list(columns) if columns else None)
        return self._c[k]

    def npy(self, rel, dtype=None):
        if ("npy", rel) not in self._c:
            m = np.load(self.p(rel), mmap_mode="r")
            try:
                self._c[("npy", rel)] = np.array(m, dtype=dtype if dtype is not None else m.dtype)
            finally:
                _mods().common.close_memmap(m)
                del m
        return self._c[("npy", rel)]

    def info(self, stage):
        if ("info", stage) not in self._c:
            with open(self.p(f"{stage}/info.json"), encoding="utf-8") as fh:
                self._c[("info", stage)] = json.load(fh)
        return self._c[("info", stage)]

    def plants(self):
        sp = (self.truth.get("plants") or {}).get("space")
        if not sp:
            raise H.Skip("the truth file has no plants.space section (data made without tests/synth_plants/space.py)")
        return sp

    def keys_genes(self):
        return self.pq(f"{FX}/keys/genes.parquet")

    def col(self, base_token):
        if "col_of" not in self._c:
            kg = self.keys_genes()
            self._c["col_of"] = dict(zip(kg["token_id"].astype(int), kg["col"].astype(int)))
        return self._c["col_of"][self.planted.token(int(base_token))]

    def cols(self, tokens):
        return np.array([self.col(t) for t in tokens], dtype=np.int64)

    def G(self):
        return int(len(self.keys_genes()))

    def unit(self):
        return self.npy("embed/gene_unit.npy", np.float64)

    def rel(self, columns=None):
        return self.pq("relations/gene_relations.parquet", columns)

    def nodes(self):
        return self.pq("graph/nodes.parquet")

    def modules(self):
        return self.pq("graph/modules.parquet")

    def mask(self, fid):
        return np.asarray(_mods().flags.read_mask(self.out, fid), dtype=bool)


def _fix(ctx):
    if not hasattr(ctx, "_space_fix"):
        ctx._space_fix = Fix(ctx)
    return ctx._space_fix


def _write_npy(folder, rel, arr):
    p = os.path.join(folder, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    np.save(p, arr)
    return p


def _blocks(n):
    """Patches embed's block sizing (no memory budget in a toy context): n blocks per read."""
    M = _mods()
    return _Patch(M.EM, _bpr=lambda c, phase, fixed: n, _fixed=lambda c, phase: 0.0)


class _Toy:
    """A toy output folder holding tensor/DDL_z.npy (G x C) and an embed context over it."""

    def __init__(self, X, J=None, fit_cols=None, D=None, L=None):
        M = _mods()
        self.tmp = tempfile.mkdtemp(prefix="space_toy_")
        X = np.asarray(X, dtype=np.float32)
        self.X = X
        _write_npy(self.tmp, M.EM.INPUTS["DDL"], X)
        ctx = M.EM.Ctx()
        ctx.out, ctx.G, ctx.C = self.tmp, int(X.shape[0]), int(X.shape[1])
        ctx.D, ctx.L = (D or ctx.C), (L or 1)
        ctx.fit_cols = np.arange(ctx.G, dtype=np.int64) if fit_cols is None else np.asarray(fit_cols, np.int64)
        ctx.in_fit = np.zeros(ctx.G, bool)
        ctx.in_fit[ctx.fit_cols] = True
        J = np.arange(ctx.C, dtype=np.int64) if J is None else np.asarray(J, np.int64)
        ctx.J = {"full": J}
        ctx.rep_g = np.arange(ctx.G, dtype=np.int64)
        ctx.rep_j = np.arange(ctx.C, dtype=np.int64)
        ctx.reads, ctx.bpr = {}, {}
        self.ctx = ctx

    def source(self, bpr):
        return _mods().EM.TensorSource(self.tmp, "DDL", self.ctx.G, self.ctx.C, bpr)

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


# ============================================================================================ unit checks: embed
def _low_rank(n, c, r, noise, *seed):
    rng = _rng(*seed)  # seed = (name, sizes...)
    A = rng.standard_normal((n, r)) @ np.diag(np.linspace(3.0, 1.0, r)) @ rng.standard_normal((r, c)) / math.sqrt(c)
    return (A + noise * rng.standard_normal((n, c))).astype(np.float32)


def krylov_svd_exact(ctx):
    """krylov_svd(k=10) of a 300 x 200 rank-12 matrix plus noise: singular values within 1e-8 relative of
    numpy.linalg.svd, U and V orthonormal to 1e-10, the sign rule, two calls bit-identical."""
    M = _mods()
    X = _low_rank(300, 200, 12, 1e-3, "krylov", 300, 200)
    if float(np.max(np.abs(X))) >= M.EM.Z_CLIP:
        raise RuntimeError("toy values reach Z_CLIP")
    op = M.EM.BlockOperator(M.EM.ArraySource(X), np.arange(300), np.arange(200), np.zeros(300), np.ones(300))
    seed = M.keys.label_free_seed("embed.svd", 300, 200, 10, 0)
    U, S, V = M.EM.krylov_svd(op, 10, seed)
    U2, S2, V2 = M.EM.krylov_svd(op, 10, seed)
    ref = np.linalg.svd(X.astype(np.float64), compute_uv=False)[:10]
    e_s = float(np.max(np.abs(S - ref) / ref))
    e_u = float(np.max(np.abs(U.T @ U - np.eye(10))))
    e_v = float(np.max(np.abs(V.T @ V - np.eye(10))))
    sign = all(U[int(np.argmax(np.abs(U[:, j]))), j] > 0 for j in range(10))
    same = np.array_equal(U, U2) and np.array_equal(S, S2) and np.array_equal(V, V2)
    ok = e_s <= 1e-8 and e_u <= 1e-10 and e_v <= 1e-10 and sign and same
    return ok, f"sv rel err {e_s:.1e}; U orth {e_u:.1e}; V orth {e_v:.1e}; sign rule {sign}; repeat identical {same}"


def block_invariance(ctx):
    """The operator products and the SVD read with 1, 7 and all blocks per read are bit-identical (GENE_BLOCK
    fixed)."""
    M = _mods()
    G = 8 * M.EM.GENE_BLOCK - 24
    X = _low_rank(G, 60, 6, 0.05, "blocks", G, 60)
    toy = _Toy(X)
    try:
        nb = -(-G // M.EM.GENE_BLOCK)
        fc = np.arange(0, G, 2, dtype=np.int64)
        J = np.arange(0, 60, dtype=np.int64)[::1]
        mu = np.asarray(X, np.float64).mean(axis=1)
        sc = np.ones(G)
        A = _rng("blocks_a").standard_normal((J.size, 5))
        B = _rng("blocks_b").standard_normal((fc.size, 5))
        res = {}
        for bpr in (1, 7, nb):
            op = M.EM.BlockOperator(toy.source(bpr), fc, J, mu, sc)
            y = M.EM._matmat([op], [A])[0]
            z = M.EM._rmatmat([op], [B])[0]
            u, s, v = M.EM.krylov_svd(op, 5, M.keys.label_free_seed("embed.svd", fc.size, J.size, 5, 0))
            res[bpr] = (y, z, u, s, v, op.source.n_reads)
        base = res[1]
        same = {b: all(np.array_equal(x, y) for x, y in zip(base[:5], r[:5])) for b, r in res.items()}
        reads = {b: r[5] for b, r in res.items()}
    finally:
        toy.close()
    return all(same.values()), f"bit-identical by blocks per read {same}; reads {reads}; {nb} blocks"


def _fit_ctx(nsg, line_hits, hit, n_sig, n_dd_lr, n_finite, min_active=3, min_responsive=2, reads=None):
    M = _mods()
    G, D = hit.shape
    L = line_hits.shape[1]
    c = M.EM.Ctx()
    c.reads_total = np.ones(G, np.int64) if reads is None else np.asarray(reads, np.int64)
    c.G, c.D, c.L, c.C = G, D, L, D * L
    c.core_dds = pd.DataFrame({"dd": np.arange(D)[::-1], "n_sig_genes": np.asarray(nsg)[::-1]})
    c.min_active, c.min_responsive = min_active, min_responsive
    c.line_hits = np.asarray(line_hits, np.int64)
    c.hit = np.asarray(hit, np.uint8)
    c.n_sig = np.asarray(n_sig, np.int32)
    c.n_dd_lr = np.asarray(n_dd_lr, np.int32)
    c.n_finite = np.asarray(n_finite, np.int64)
    c.half = (np.arange(D) % 2).astype(np.int8)
    c.rep_d, c.rep_l = np.arange(D), np.arange(L)
    c.kd = pd.DataFrame({"dd": np.arange(D), "dd_key_tie_group": np.full(D, -1)})
    c.kl = pd.DataFrame({"line": np.arange(L), "line_key_tie_group": np.full(L, -1)})
    c.line_z = 6.8
    return c


def _fit_expect(nsg, line_hits, hit, n_sig, n_dd_lr, n_finite, min_active=3, min_responsive=2, reads=None):
    M = _mods()
    G, D = hit.shape
    L = line_hits.shape[1]
    dd = (np.asarray(nsg) >= min_active) | ((np.asarray(line_hits) >= min_active).sum(axis=1)
                                            >= M.EM.LINE_ACTIVE_MIN_LINES)
    rule = "rule"
    if dd.sum() < M.EM.FIT_MIN_DD:
        dd, rule = np.ones(D, bool), "all_dd"
    resp = (np.asarray(n_sig) > 0) | (np.asarray(n_dd_lr) > 0)
    tok = (np.asarray(hit)[:, dd].sum(axis=1) >= min_responsive) & resp
    if reads is not None:
        tok &= np.asarray(reads) > 0                       # 2.4.2: zero-read tokens never pass
    cmin = max(M.EM.CTX_MIN_FINITE, math.ceil(M.EM.CTX_MIN_FINITE_FRAC * G))
    ctxs = np.repeat(dd, L) & (np.asarray(n_finite) >= cmin)
    return dd, tok, ctxs, rule


def fit_set_rule(ctx):
    """Toy hits and counts give the documented fit sets, fit_set_rule 'all_dd' when fewer than FIT_MIN_DD
    drug-doses pass; tokens with reads_total 0 never pass, also when their (finite, computed) z pass the hit rule
    (2.4.2), and are counted in n_zero_reads_hit_rule; the fit-set code reads no flag (CORE-127, SPACE-04, -05, -08)."""
    M = _mods()
    G, D, L = 60, 12, 5
    rng = _rng("fit_set", G, D, L)
    got = {}
    for case in ("rule", "all_dd"):
        nsg = rng.integers(0, 6, D) if case == "rule" else np.r_[5, 5, np.zeros(D - 2, int)]
        line_hits = rng.integers(0, 6, (D, L)) if case == "rule" else np.zeros((D, L), int)
        hit = rng.integers(0, 3, (G, D))
        n_sig = rng.integers(0, 2, G)
        n_dd_lr = rng.integers(0, 2, G)
        n_finite = rng.integers(8, 40, D * L)
        reads = rng.integers(1, 1000, G)
        zr = np.arange(G - 7, G)                            # 7 tokens without reads that pass the hit rule
        reads[zr], hit[zr], n_sig[zr] = 0, 2, 1
        c = _fit_ctx(nsg, line_hits, hit, n_sig, n_dd_lr, n_finite, reads=reads)
        M.EM.fit_set(c)
        dd, tok, ctxs, rule = _fit_expect(nsg, line_hits, hit, n_sig, n_dd_lr, n_finite, reads=reads)
        zr_ok = not c.in_fit[zr].any() and c.n_zero_reads == 7 and c.n_zero_reads_hit_rule == 7
        got[case] = (c.fit_set_rule == rule == case and np.array_equal(c.fit_dd, dd) and np.array_equal(c.in_fit, tok)
                     and np.array_equal(c.in_fit_ctx, ctxs) and zr_ok, int(dd.sum()), int(tok.sum()),
                     int(ctxs.sum()), int(c.in_fit[zr].sum()))
    src = inspect.getsource(M.EM.fit_set) + inspect.getsource(M.EM.phase_a)
    no_flag = "flag" not in src
    ok = all(v[0] for v in got.values()) and no_flag
    return ok, (f"cases (ok, fit dd, fit tokens, fit contexts, zero-read tokens fitted of 7) {got}; fit-set code "
                f"reads no flag {no_flag}")


def standardise(ctx):
    """mu, sd, floor and sc of row_stats equal the formulas; a constant row and an all-NaN row give zero rows of
    the standardised matrix."""
    M = _mods()
    G, C = 40, 30
    X = _rng("standardise").standard_normal((G, C)).astype(np.float32) * 3
    X[3] = 2.5
    X[4] = np.nan
    X[5, :4] = np.nan
    X[6, 0] = 50.0
    J = np.arange(2, C)
    toy = _Toy(X, J=J, fit_cols=np.arange(0, G - 5))
    try:
        with _blocks(2):
            st = M.EM.row_stats(toy.ctx, "DDL", ("full",))["full"]
        x = np.clip(np.nan_to_num(X.astype(np.float64), nan=0.0), -M.EM.Z_CLIP, M.EM.Z_CLIP)[:, J]
        mu = x.mean(axis=1)
        sd = x.std(axis=1)
        pos = sd[toy.ctx.in_fit]
        floor = float(np.median(pos[pos > 0]))
        sc = np.maximum(sd, floor)
        T = _t_ref(X, st["mu"], st["sc"])[:, J]
        ok = (_rel_err(st["mu"], mu) < 1e-12 and _rel_err(st["sd"], sd) < 1e-12 and abs(st["floor"] - floor) < 1e-12
              and _rel_err(st["sc"], sc) < 1e-12 and not np.any(T[3]) and not np.any(T[4]))
    finally:
        toy.close()
    return ok, (f"floor {st['floor']:.4f}; constant row max |t| {np.abs(T[3]).max():.1e}; NaN row max |t| "
                f"{np.abs(T[4]).max():.1e}")


def _space_of(toy, k, stats=None, removal=None, sid=0):
    M = _mods()
    c = toy.ctx
    if stats is None:
        with _blocks(1):
            stats = M.EM.row_stats(c, "DDL", ("full",))
    st = stats["full"]
    op = M.EM.BlockOperator(toy.source(1), c.fit_cols, c.J["full"], st["mu"], st["sc"], removal)
    U, S, V = M.EM.krylov_svd(op, k, M.keys.label_free_seed("embed.svd", c.fit_cols.size, c.J["full"].size, k, sid))
    return stats, {"full": {"U": U, "S": S, "V": V, "space": "full"}}


def projection_identity(ctx):
    """For fit tokens gvec == U S within 1e-6 relative; a non-fit token gets its standardised row times V; context
    vectors of fit contexts equal the rows of V within 1e-6 relative (SPACE-09, -16, -34)."""
    M = _mods()
    G, C = 300, 60
    X = _low_rank(G, C, 8, 1e-7, "projection", G, C)
    J = np.r_[np.arange(0, 20), np.arange(25, C)]
    toy = _Toy(X, J=J, fit_cols=np.arange(0, 250))
    try:
        stats, sp = _space_of(toy, 8)
        with _blocks(1):
            res = M.EM.projection_pass(toy.ctx, stats, {}, sp, key="DDL", key_u=None, names=("full",))
        U, S, V = sp["full"]["U"], sp["full"]["S"], sp["full"]["V"]
        gv = res["gv"]["full"]
        fc = toy.ctx.fit_cols
        e_fit = _rel_err(gv[fc], U * S[None, :])
        T = _t_ref(X, stats["full"]["mu"], stats["full"]["sc"])[:, J]
        nf = np.setdiff1d(np.arange(G), fc)
        e_non = _rel_err(gv[nf], T[nf] @ V)
        e_ctx = _rel_err(res["cvec"]["full"][J], V)
    finally:
        toy.close()
    ok = e_fit <= 1e-6 and e_non <= 1e-6 and e_ctx <= 1e-6
    return ok, f"rel err: fit tokens {e_fit:.1e}; non-fit tokens {e_non:.1e}; fit contexts {e_ctx:.1e}"


def svd_residual_rule(ctx):
    """svd_residuals (2.4.5 accuracy, SP-R4): per component |X' v_j - S_j u_j| / S_j over the fit tokens, from the
    gene vectors of pass P and the removed broad part, equals the direct computation on the toy matrix; it is below
    1e-8 for an exact low-rank matrix and grows when the subspace iterations are cut to 0 on a noisy one."""
    M = _mods()
    G, C, k = 260, 70, 6
    out = {}
    for case, noise, n_iter in (("exact", 1e-9, M.EM.SVD_ITER), ("noisy", 0.5, 0)):
        X = _low_rank(G, C, 10, noise, "svd_residual", G, C)
        toy = _Toy(X, fit_cols=np.arange(0, 240))
        try:
            with _blocks(1):
                stats = M.EM.row_stats(toy.ctx, "DDL", ["full"])
                op = M.EM.BlockOperator(toy.source(1), toy.ctx.fit_cols, toy.ctx.J["full"], stats["full"]["mu"],
                                        stats["full"]["sc"])
                Ub, Sb, Vb = M.EM.krylov_svd(op, 3, 11)
                rem = np.array([True, False, False])
                op = M.EM.BlockOperator(toy.source(1), toy.ctx.fit_cols, toy.ctx.J["full"], stats["full"]["mu"],
                                        stats["full"]["sc"], removal=(Ub[:, rem], Sb[rem], Vb[:, rem]))
                U, S, V = M.EM.krylov_svd(op, k, 12, n_iter=n_iter)
            sp = {"full": {"U": U, "S": S, "V": V, "space": "full"}}
            broad = {"full": {"U": Ub, "S": Sb, "V": Vb, "removed": rem}}
            T = _t_ref(X, stats["full"]["mu"], stats["full"]["sc"])
            got = M.EM.svd_residuals(toy.ctx, sp, broad, {"full": T @ V})["full"]
            fc = toy.ctx.fit_cols
            Xr = T[fc] - (Ub[:, rem] * Sb[rem]) @ Vb[:, rem].T
            want = np.linalg.norm(Xr @ V - U * S, axis=0) / S
        finally:
            toy.close()
        out[case] = (float(np.max(np.abs(got - want))), float(np.max(got)))
    ok = out["exact"][0] <= 1e-10 and out["noisy"][0] <= 1e-10 and out["exact"][1] <= 1e-8 and out["noisy"][1] > 1e-3
    return ok, ("(largest difference from the direct formula, largest residual): exact low rank "
                f"({out['exact'][0]:.1e}, {out['exact'][1]:.1e}); noisy with n_iter 0 ({out['noisy'][0]:.1e}, "
                f"{out['noisy'][1]:.1e})")


def broad_rule(ctx):
    """A planted broad component followed by more than BROAD_MIN rows is removed; the with_broad space equals the
    space fitted without removal; the saved loadings reconstruct the removed part (SPACE-18, -19)."""
    M = _mods()
    G, C = 400, 50
    rng = _rng("broad", G, C)
    X = _low_rank(G, C, 6, 0.02, "broad_rest", G, C).astype(np.float64)
    X += 2.0 * np.outer(rng.uniform(0.6, 1.0, G) * rng.choice([-1.0, 1.0], G), rng.standard_normal(C))
    X = np.clip(X, -7.9, 7.9).astype(np.float32)
    toy = _Toy(X, fit_cols=np.arange(0, 380))
    try:
        c = toy.ctx
        c.dims_opt = 8
        with _blocks(1):
            stats = M.EM.row_stats(c, "DDL", ("full",))
            broad = M.EM.broad_step(c, "DDL", stats, ("full",), {"full": 10})
            specs = [("full", "full", True, 0), ("with_broad", "full", False, 3)]
            sp = M.EM.main_step(c, "DDL", stats, broad, specs)
            pres = M.EM.projection_pass(c, stats, broad, sp, key="DDL", key_u=None, names=("full", "with_broad"))
        b = broad["full"]
        removed = b["removed"]
        st = stats["full"]
        op0 = M.EM.BlockOperator(toy.source(1), c.fit_cols, c.J["full"], st["mu"], st["sc"])
        k = sp["with_broad"]["S"].size
        U0, S0, V0 = M.EM.krylov_svd(op0, k, M.keys.label_free_seed("embed.svd", c.fit_cols.size, C, k, 3))
        same = np.array_equal(S0, sp["with_broad"]["S"]) and np.array_equal(V0, sp["with_broad"]["V"])
        m = removed
        part = (b["U"][:, m] * b["S"][m]) @ b["V"][:, m].T
        rec = pres["bgl"][c.fit_cols][:, m] @ pres["bcl"]["full"][c.J["full"]][:, m].T
        e_rec = _rel_err(rec, part)
        opr = M.EM.BlockOperator(toy.source(1), c.fit_cols, c.J["full"], st["mu"], st["sc"],
                                 (b["U"][:, m], b["S"][m], b["V"][:, m]))
        I = np.eye(C)
        e_imp = _rel_err(M.EM._matmat([op0], [I])[0] - M.EM._matmat([opr], [I])[0], part)
    finally:
        toy.close()
    ok = bool(removed[0]) and int(b["n_following"][0]) > M.EM.BROAD_MIN and same and e_rec <= 1e-6 and e_imp <= 1e-9
    return ok, (f"removed {removed.tolist()[:4]}; rows following component 1: {int(b['n_following'][0])} (need "
                f"{b['need']}); with_broad == fit without removal {same}; loadings reconstruct the removed part "
                f"(rel err {e_rec:.1e}); implicit removal rel err {e_imp:.1e}")


def similarity_rule(ctx):
    """The Gram accumulation of the signatures by blocks of DD_COLS_PER_READ gene columns equals the direct cosine
    of the D x G signatures (toy sizes); ties of the rank order marked and NaN last (keys.sort_with_ties)
    (SPACE-30..34)."""
    M = _mods()
    D, G = 9, 3 * M.EM.DD_COLS_PER_READ + 17
    rng = _rng("similarity", D, G)
    z = rng.standard_normal((D, G)) * 3
    z[2] = 0.0                                                        # no signature: NaN cosines
    z[5] = z[4]                                                       # equal cosines (ties)
    lq_up = np.log10(rng.uniform(1e-4, 1.0, (D, G)))
    lq_dn = np.log10(rng.uniform(1e-4, 1.0, (D, G)))
    lq_up[5], lq_dn[5] = lq_up[4], lq_dn[4]
    gram = np.zeros((D, D))
    for c0 in range(0, G, M.EM.DD_COLS_PER_READ):
        c1 = min(G, c0 + M.EM.DD_COLS_PER_READ)
        sk, _sa = M.EM._sig(z[:, c0:c1], lq_up[:, c0:c1], lq_dn[:, c0:c1])
        gram += sk @ sk.T
    cos = M.EM._cos_from_gram(gram)
    sk, _ = M.EM._sig(z, lq_up, lq_dn)
    nrm = np.linalg.norm(sk, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        direct = (sk @ sk.T) / np.outer(nrm, nrm)
    direct[(nrm == 0)[:, None] | (nrm == 0)[None, :]] = np.nan
    same_nan = np.array_equal(np.isnan(cos), np.isnan(direct))
    err = float(np.nanmax(np.abs(cos - direct)))
    d = 0
    others = np.arange(1, D)
    order, tg, _ = M.keys.sort_with_ties([cos[d, others]], [True])
    v = cos[d, others][order]
    nan_last = bool(np.all(np.isnan(v[np.isnan(v).argmax():]))) if np.isnan(v).any() else True
    tied = {int(i) for i in np.flatnonzero(tg >= 0)}
    want_tied = {i for i in range(v.size - 1) if v[i] == v[i + 1]} | {i + 1 for i in range(v.size - 1)
                                                                       if v[i] == v[i + 1]}
    ok = same_nan and err < 1e-12 and nan_last and bool(want_tied) and want_tied <= tied
    return ok, f"block Gram vs direct max diff {err:.1e}; NaN rows equal {same_nan}; NaN last {nan_last}; ties {tied}"


# ============================================================================================ unit checks: relations
def _cosines(U):
    """float32 cosines of the rows of U by the stage's own tile arithmetic (one tile block per GENE_BLOCK rows)."""
    M = _mods()
    U = np.asarray(U, np.float64)
    nb = -(-U.shape[0] // M.EM.GENE_BLOCK)
    return np.concatenate([M.RL._cos_block(U, i) for i in range(nb)], axis=0)


def partners_median_without_self(ctx):
    """median_cos and mad_cos are the median and MAD_TO_SD x MAD over the n - 1 others (the self value 1 is not in
    the sample) (SPACE-55)."""
    M = _mods()
    G = 41
    U = _unit_rows(G, 6, _rng("median", G))
    pt = M.RL.partner_table(U, np.arange(G), 5)
    C = _cosines(U)
    err = 0.0
    for a in range(G):
        o = np.delete(C[a], a).astype(np.float64)
        med = float(np.median(o))
        mad = M.tl.MAD_TO_SD * float(np.median(np.abs(o - med)))
        err = max(err, abs(med - float(pt["median_cos"][a])), abs(mad - float(pt["mad_cos"][a])))
    with_self = float(np.median(C[0].astype(np.float64)))
    return err < 1e-6, f"max diff {err:.1e} over {G} tokens (median with self for token 0 would be {with_self:.4f})"


def _tie_vectors():
    """Token 0 = e0; token 1 at cos 0.9; tokens 2-6 at cos 0.5 exactly (one coordinate each); tokens 7.. far."""
    k = 14
    U = np.zeros((12, k))
    U[0, 0] = 1.0
    U[1, 0], U[1, 1] = 0.9, math.sqrt(1 - 0.81)
    for i, t in enumerate(range(2, 7)):
        U[t, 0], U[t, 2 + i] = 0.5, math.sqrt(0.75)
    for i, t in enumerate(range(7, 12)):
        U[t, 0], U[t, 7 + i] = 0.1, math.sqrt(0.99)
    return U.astype(np.float32).astype(np.float64)


def partner_ties(ctx):
    """5 partners tied at the 2nd place with top = 3: 3 rows, n_tied_beyond = 3, the two tied rows in one
    rank_tie_group (the file row index of the first), order by col (SPACE-54)."""
    M = _mods()
    U = _tie_vectors()
    pt = M.RL.partner_table(U, np.arange(U.shape[0]), 3)
    r = np.flatnonzero(pt["col_a"] == 0)
    cb = pt["col_b"][r].tolist()
    tg = pt["rank_tie_group"][r].tolist()
    ok = (r.size == 3 and cb == [1, 2, 3] and int(pt["n_tied_beyond"][0]) == 3 and tg[0] == -1
          and tg[1] == tg[2] == int(r[1]))
    return ok, f"rows {r.size}; partners {cb}; n_tied_beyond {int(pt['n_tied_beyond'][0])}; rank_tie_group {tg}"


def rank_ba_every_row(ctx):
    """rank_ba and z_ba equal a brute-force computation for every row, including rows outside the partner's own
    first N (SPACE-59); identical-data tokens included."""
    M = _mods()
    G = 70
    U = _unit_rows(G, 5, _rng("rank_ba", G))
    U[11] = U[10]                                          # identical data: tokens 10 and 11 (rep 10)
    rep = np.arange(G)
    rep[11] = 10
    pt = M.RL.partner_table(U, rep, 10)
    C = _cosines(U)
    A = np.abs(C)
    bad, outside = 0, 0
    zerr = 0.0
    for i in range(pt["col_a"].size):
        a, b = int(pt["col_a"][i]), int(pt["col_b"][i])
        x = A[b, a]
        oth = np.delete(np.arange(G), b)
        want = 1 + int(np.sum(A[b, oth] > x)) + int(np.sum((A[b, oth] == x) & (oth < a)))
        bad += int(want != int(pt["rank_ba"][i]))
        outside += int(want > 10)
        z = (float(C[a, b]) - float(pt["median_cos"][b])) / max(float(pt["mad_cos"][b]), M.RL.MAD_FLOOR)
        zerr = max(zerr, abs(z - float(pt["z_ba"][i])))
    return bad == 0 and zerr < 1e-4, (f"{pt['col_a'].size} rows, {bad} rank_ba mismatches ({outside} rows outside the "
                                      f"partner's first 10); max z_ba diff {zerr:.1e}")


def half_rule_code(ctx):
    """Each code from constructed half cosines; a NaN half gives -1 (SPACE-57)."""
    M = _mods()
    R = M.RL
    cases = [  # cos, h1, h2, fdr, expected
        (0.6, 0.5, 0.4, 0.05, 2), (-0.6, -0.5, -R.REPRO_MIN, R.REPRO_FDR, 2), (0.6, 0.5, 0.4, 0.2, 0),
        (0.6, 0.5, -0.4, 0.05, 0), (0.6, R.ONE_HALF, 0.1, 0.5, 1), (0.6, -0.1, -0.7, 0.5, 1), (0.6, 0.45, 0.1, 0.5, 0),
        (0.0, 0.5, 0.4, 0.01, 0), (0.6, np.nan, 0.4, np.nan, -1), (0.6, 0.4, np.nan, np.nan, -1)]
    a = np.array(cases, dtype=np.float64)
    got = R.half_rule_code(a[:, 0], a[:, 1], a[:, 2], a[:, 3]).tolist()
    want = [int(c[4]) for c in cases]
    return got == want, f"codes {got} (expected {want})"


def fdr_curve(ctx):
    """The curve of a toy equals the formula (top FDR_TOP partners by abs cosine in one half, sign agreement in the
    other, both directions, reversed cumulative counts, (disagree + 1) / agree made monotone); 101 rows."""
    M = _mods()
    R = M.RL
    G = 60
    rng = _rng("fdr", G)
    base = _unit_rows(G, 4, rng)
    U1 = base + 0.4 * _unit_rows(G, 4, rng)
    U2 = base + 0.4 * _unit_rows(G, 4, rng)
    U1 /= np.linalg.norm(U1, axis=1, keepdims=True)
    U2 /= np.linalg.norm(U2, axis=1, keepdims=True)
    U1, U2 = U1.astype(np.float32), U2.astype(np.float32)
    got = R.fdr_curve(U1, U2, np.arange(G))
    n = int(round(1 / R.FDR_GRID_STEP)) + 1
    ha, hd = np.zeros(n, np.int64), np.zeros(n, np.int64)
    N = min(R.FDR_TOP, G - 1)
    for A, B in ((U1, U2), (U2, U1)):
        CA = _cosines(A)
        B64 = np.asarray(B, np.float64)
        for a in range(G):
            oth = np.delete(np.arange(G), a)
            o = oth[np.lexsort((oth, -np.abs(CA[a, oth]).astype(np.float64)))][:N]
            ca = CA[a, o].astype(np.float64)
            cb = (B64[o] @ B64[a]).astype(np.float32).astype(np.float64)
            agree = (np.sign(ca) == np.sign(cb)) & (ca != 0) & (cb != 0)
            idx = np.minimum(np.floor(np.abs(cb) / R.FDR_GRID_STEP + 1e-9).astype(np.int64), n - 1)
            ha += np.bincount(idx[agree], minlength=n)
            hd += np.bincount(idx[~agree], minlength=n)
    pa, pd_ = np.cumsum(ha[::-1])[::-1], np.cumsum(hd[::-1])[::-1]
    raw = np.where(pa > 0, np.minimum(1.0, (pd_ + 1.0) / np.maximum(pa, 1)), 1.0)
    want = np.minimum.accumulate(raw)
    f = got["fdr"].to_numpy()
    ok = (len(got) == n and np.allclose(f, want, rtol=0, atol=1e-12) and bool(np.all(np.diff(f) <= 0))
          and np.array_equal(got["pairs_agree"].to_numpy(), pa))
    return ok, f"{len(got)} rows; max diff {float(np.max(np.abs(f - want))):.1e}; fdr at 0.5 {f[50]:.3f}"


def lineage_rule(ctx):
    """n_lines, shared, Jaccard, the bins over [0, 1] (every bin reachable), the null and lineage_p equal brute force
    (flag_pairs on a toy folder with the two core line flags); the null sample is in col order with the label-free
    seed (SPACE-69..71)."""
    M = _mods()
    R = M.RL
    G, L = 40, 10
    rng = _rng("lineage", G, L)
    U = _unit_rows(G, 4, rng).astype(np.float32)
    E = rng.random((G, L)) < 0.6
    E[0] = False
    E[1:4, :3] = True
    E[1:4, 3:] = False
    m1 = np.zeros((L, G), bool)
    m2 = np.zeros((L, G), bool)
    off = ~E.T
    m1[:, ::2] = off[:, ::2]
    m2[:, 1::2] = off[:, 1::2]
    nbins = int(round(1 / R.LINEAGE_BIN_WIDTH))
    reach = sorted(set(R._bin(np.arange(11), np.full(11, 10), np.arange(11), nbins).tolist()))   # J = k / 10
    tmp = tempfile.mkdtemp(prefix="space_lineage_")
    try:
        with _Env():
            for fid, m in zip(R.LINE_FLAGS, (m1, m2)):
                _write_flag(tmp, fid, m)
            ca, cb = np.nonzero(~np.eye(G, dtype=bool))
            C = _cosines(U)
            acs = np.abs(C[ca, cb])
            fr = R.flag_pairs(tmp, {"col_a": ca, "col_b": cb, "abs_cos": acs, "U": U, "V": np.arange(G), "G": G,
                                    "L": L})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    nl = E.sum(axis=1)
    sh = (E[ca] & E[cb]).sum(axis=1)
    un = nl[ca] + nl[cb] - sh
    jac = np.where(un > 0, sh / np.maximum(un, 1), 0.0)
    P = np.flatnonzero(nl >= 1)
    ii, jj = np.triu_indices(P.size, 1)
    pa_, pb_ = P[ii], P[jj]
    psh = (E[pa_] & E[pb_]).sum(axis=1)
    pun = nl[pa_] + nl[pb_] - psh
    pj = np.where(pun > 0, psh / np.maximum(pun, 1), 0.0)
    pbin = np.minimum(np.floor(pj / R.LINEAGE_BIN_WIDTH + 1e-9).astype(int), nbins - 1)
    pv = np.abs(_cosines(U)[pa_, pb_])
    rbin = np.minimum(np.floor(jac / R.LINEAGE_BIN_WIDTH + 1e-9).astype(int), nbins - 1)
    p = np.array([(1 + np.sum(pv[pbin == b] >= x - R.LINEAGE_TIE)) / (1 + np.sum(pbin == b)) for b, x in
                  zip(rbin, acs)])
    p[(nl[ca] == 0) | (nl[cb] == 0)] = np.nan
    ok_counts = (np.array_equal(fr["n_lines_a"], nl[ca]) and np.array_equal(fr["lines_shared"], sh)
                 and np.allclose(fr["lines_jaccard"], jac, atol=1e-6))
    ok_p = bool(np.allclose(fr["lineage_p"], p, atol=1e-6, equal_nan=True))
    P2 = np.arange(50, dtype=np.int64)
    bits = np.packbits(np.ones((50, L), bool), axis=1)
    with _Patch(R, LINEAGE_NULL_MAX=20):
        S, _null = R._lineage_null(np.tile(U, (2, 1))[:50], P2, bits, np.full(50, L), nbins)
        want_s = np.sort(P2[np.sort(np.random.default_rng(M.keys.label_free_seed("relations.lineage_null", 50, 20))
                                    .choice(50, 20, replace=False))])
    ok_s = np.array_equal(S, want_s) and bool(np.all(np.diff(S) > 0))
    ok = ok_counts and ok_p and ok_s and reach == list(range(nbins))
    return ok, (f"counts and Jaccard {ok_counts}; lineage_p {ok_p}; bins reached {reach}; null sample in col order "
                f"with the label-free seed {ok_s}")


def _write_flag(out, fid, mask_lg):
    """A dense (line, gene) flag file of a toy folder, written by flags.write with its registry fields (none)."""
    M = _mods()
    L, G = mask_lg.shape
    os.makedirs(os.path.join(out, *FX.split("/"), "keys"), exist_ok=True)
    kg = os.path.join(out, *FX.split("/"), "keys", "genes.parquet")
    kl = os.path.join(out, *FX.split("/"), "keys", "lines.parquet")
    if not os.path.exists(kg):
        pd.DataFrame({"col": np.arange(G, dtype=np.int32)}).to_parquet(kg)
        pd.DataFrame({"line": np.arange(L, dtype=np.int32)}).to_parquet(kl)
        dims = {"G": G, "N": 1, "L": L, "D": 1, "DR": 1, "P": 1, "NP": 1, "VP": 1}
        with open(os.path.join(out, *FX.split("/"), "info.json"), "w", encoding="utf-8") as fh:
            json.dump({"dims": dims}, fh)
    M.flags.write(out, fid, mask_lg)


def pair_cos_equals_table(ctx):
    """relations.pair_cos of two stored unit rows equals the table's cos (float64 dot stored as float32; 3.1)."""
    M = _mods()
    G = 30
    U = _unit_rows(G, 7, _rng("pair_cos", G)).astype(np.float32)
    pt = M.RL.partner_table(U, np.arange(G), None)
    got = np.array([M.RL.pair_cos(U[a], U[b]) for a, b in zip(pt["col_a"], pt["col_b"])], dtype=np.float32)
    same = np.array_equal(got, pt["cos"])
    return same, f"{got.size} rows; equal {same}; max diff {float(np.max(np.abs(got - pt['cos']))):.1e}"


# ============================================================================================ unit checks: graph
def _edge_brute(rows, rep, K, min_edge, one_half):
    rep = np.asarray(rep)
    best = {}
    for a in sorted(set(rows["col_a"].astype(int))):
        if rep[a] != a:
            continue
        r = rows[rows["col_a"] == a].sort_values("rank")
        seen = {}
        for b, ac, hc in zip(r["col_b"].astype(int), r["abs_cos"].astype(np.float32), r["half_rule_code"]):
            ok = ac >= np.float32(min_edge) and (hc == 2 or (hc == 1 and ac >= np.float32(one_half)))
            bp = int(rep[b])
            if ok and bp != a and bp not in seen:
                seen[bp] = float(ac)
        cand = sorted(seen.items(), key=lambda t: (-t[1], t[0]))
        if len(cand) > K:
            cut = cand[K - 1][1]
            cand = [c for i, c in enumerate(cand) if i < K or c[1] == cut]
        for bp, ac in cand:
            best.setdefault((min(a, bp), max(a, bp)), ac)
    return set(best)


def edge_rule(ctx):
    """K_EDGES with 2 rows tied at the cut keeps both; code-1 rows below ONE_HALF_EDGE and code-0 rows dropped;
    member rows mapped to their representatives, members' own rows not read (SPACE-86, -87)."""
    M = _mods()
    GR = M.GR
    K = GR.K_EDGES
    n = K + 12
    rep = np.arange(n + 2)
    rep[n + 1] = n                                                    # token n + 1 is a member of rep n
    ac = np.round(np.linspace(0.95, 0.35, n), 4).astype(np.float32)
    ac[K + 1] = ac[K]                     # tie at the cut: the K-th and (K+1)-th kept rows (row 4 is code 0)
    code = np.full(n, 2, np.int8)
    code[2] = 1                                                       # code 1 above ONE_HALF_EDGE: kept
    code[K + 3] = 1                                                   # code 1 below ONE_HALF_EDGE: dropped
    code[4] = 0
    b = np.arange(1, n + 1)
    b[5] = n + 1                                                      # a row to a member: mapped to rep n
    rows = pd.DataFrame({"col_a": np.zeros(n, np.int64), "col_b": b, "rank": np.arange(1, n + 1),
                         "cos": ac * np.where(np.arange(n) % 3 == 0, -1, 1).astype(np.float32), "abs_cos": ac,
                         "half_rule_code": code})
    mem = pd.DataFrame({"col_a": [n + 1], "col_b": [3], "rank": [1], "cos": np.float32([0.9]),
                        "abs_cos": np.float32([0.9]), "half_rule_code": np.int8([2])})
    rows = pd.concat([rows, mem], ignore_index=True)
    e = GR.select_edges(rows, rep)
    got = set(zip(e["col_a"].astype(int), e["col_b"].astype(int)))
    want = _edge_brute(rows, rep, K, GR.MIN_EDGE, GR.ONE_HALF_EDGE)
    tied_kept = {(0, int(b[K])), (0, int(b[K + 1]))} <= got
    ok = (got == want and tied_kept and (0, n) in got and (0, int(b[4])) not in got and (0, int(b[K + 3])) not in got
          and int(e.attrs.get("edges_tied_at_cut", -1)) == 1 and (3, n + 1) not in got)
    return ok, (f"{len(got)} edges (brute force {len(want)}); both tied rows kept {tied_kept}; tied at cut "
                f"{e.attrs.get('edges_tied_at_cut')}; member row mapped to rep {(0, n) in got}")


def arm_tie_rule(ctx):
    """Equal side counts with sum(p) < 0 flip the axis; a module given in reversed col order gives the same arms
    (SPACE-94)."""
    M = _mods()
    rng = _rng("arms")
    n_side = 6
    base = np.zeros(8)
    base[0] = 1.0
    rows = []
    for i in range(2 * n_side):
        v = base * (0.6 if i < n_side else -0.9)
        v = v + 0.05 * rng.standard_normal(8)
        v[1 + i % 7] += 0.3
        rows.append(v / np.linalg.norm(v))
    Mx = np.array(rows)
    cols = np.arange(100, 100 + 2 * n_side)
    a = M.GR.arms(Mx, cols)
    r = M.GR.arms(Mx[::-1], cols[::-1])
    same = np.array_equal(a["side_code"], r["side_code"][::-1]) and np.array_equal(a["arm_code"], r["arm_code"][::-1])
    flipped = bool(np.all(a["side_code"][n_side:] == 1)) and bool(np.all(a["side_code"][:n_side] == -1))
    ok = a["n_plus"] == a["n_minus"] == n_side and float(np.sum(a["p"])) >= 0 and flipped and same
    return ok, (f"n_plus {a['n_plus']}, n_minus {a['n_minus']}; sum p {float(np.sum(a['p'])):+.3f}; the larger-sum "
                f"side is plus {flipped}; reversed order gives the same arms {same}")


def module_numbering(ctx):
    """Equal-size communities are numbered by their smallest member col; a community under MIN_MODULE keeps its
    community number (module 0 on the output) (SPACE-91, -92)."""
    M = _mods()
    GR = M.GR
    groups = [np.array([10, 11, 12, 13, 14, 15]), np.array([2, 3, 4, 20, 21, 22]), np.array([30, 31, 32])]
    nodes = np.sort(np.concatenate(groups))
    pos = {int(c): i for i, c in enumerate(nodes)}
    ea, eb = [], []
    for g in groups:
        for i in range(g.size):
            for j in range(i + 1, g.size):
                ea.append(int(g[i]))
                eb.append(int(g[j]))
    edges = pd.DataFrame({"col_a": ea, "col_b": eb, "abs_cos": np.full(len(ea), 0.9, np.float32)})
    U = np.zeros((nodes.size, 4))
    for k, g in enumerate(groups):
        for c in g:
            U[pos[int(c)], k] = 1.0
    comm, depth = GR.communities(nodes, edges, U)
    num = {tuple(g.tolist()): int(comm[pos[int(g[0])]]) for g in groups}
    ok = list(num.values()) == [2, 1, 3] and all(len({int(comm[pos[int(c)]]) for c in g}) == 1 for g in groups)
    detail = f"community of each group (6 by col 10, 6 by col 2, 3): {list(num.values())}"
    out = getattr(ctx, "out", "")
    if out and os.path.exists(os.path.join(out, "graph", "nodes.parquet")):
        nd = pd.read_parquet(os.path.join(out, "graph", "nodes.parquet"), columns=["col", "community", "module"])
        cm = nd[nd["community"] > 0]
        size = cm.groupby("community").size()
        big = cm["community"].map(size) >= GR.MIN_MODULE
        ok_out = bool(np.all(np.where(big, cm["module"] > 0, cm["module"] == 0)))
        small = int((~big).sum())
        ok &= ok_out
        detail += f"; output: tokens of communities under MIN_MODULE with module 0: {small} ({ok_out})"
    return ok, detail


def representatives(ctx):
    """Identical-data tokens share their partner rows (members copy the rep's rows with the self row swapped)
    (toy), and on the output their vectors, node, coordinates and module (SPACE-89)."""
    M = _mods()
    G = 25
    U = _unit_rows(G, 4, _rng("reps", G)).astype(np.float32)
    U[7] = U[3]
    rep = np.arange(G)
    rep[7] = 3
    pt = M.RL.partner_table(U, rep, 6)
    ra = pt["col_b"][pt["col_a"] == 3]
    rb = pt["col_b"][pt["col_a"] == 7]
    ok = set(np.where(ra == 7, 3, ra).tolist()) == set(rb.tolist()) and 3 in rb and 7 in ra
    detail = f"toy: rep rows {ra.tolist()}, member rows {rb.tolist()}"
    out = getattr(ctx, "out", "")
    if out and os.path.exists(os.path.join(out, "graph", "nodes.parquet")):
        kg = pd.read_parquet(os.path.join(out, *FX.split("/"), "keys", "genes.parquet"),
                             columns=["col", "gene_key_tie_group"])
        nd = pd.read_parquet(os.path.join(out, "graph", "nodes.parquet"))
        Uo = np.load(os.path.join(out, "embed", "gene_unit.npy"))
        tg = kg["gene_key_tie_group"].to_numpy()
        bad = 0
        n_groups = 0
        for g in np.unique(tg[tg >= 0]):
            mem = np.flatnonzero(tg == g)
            n_groups += 1
            same_u = np.array_equal(Uo[mem], np.repeat(Uo[mem[:1]], mem.size, axis=0), equal_nan=True)
            sub = nd.loc[mem, ["node_col", "x", "y", "xs", "ys", "module"]]
            bad += int(not same_u or len(sub.drop_duplicates()) != 1)
        ok &= bad == 0
        detail += f"; output: {n_groups} tie groups, {bad} with differing vectors, node, coordinates or module"
    return ok, detail


def covariates(ctx):
    """r and rho over every drug-dose with values equal Pearson and Spearman; the null per covariate draws from the
    label-free seed over the dd order; the function reads no flag (SPACE-97, -106)."""
    M = _mods()
    from scipy.stats import pearsonr, spearmanr
    nm, D = 4, 40
    rng = _rng("cov", nm, D)
    pooled = rng.standard_normal((nm, D))
    pooled[1, :5] = np.nan
    cov = rng.standard_normal((D, 4))
    cov[3:6, 2] = np.nan
    cov[:, 0] = pooled[0] * 0.8 + 0.2 * cov[:, 0]
    res = M.GR.module_covariates(pooled, cov)
    err = 0.0
    for m in range(nm):
        for c in range(4):
            s = np.isfinite(pooled[m]) & np.isfinite(cov[:, c])
            err = max(err, abs(pearsonr(pooled[m, s], cov[s, c])[0] - float(res["r"][m, c])),
                      abs(spearmanr(pooled[m, s], cov[s, c])[0] - float(res["rho"][m, c])))
    res2 = M.GR.module_covariates(pooled, cov)
    same_null = res["null_max_r"] == res2["null_max_r"]
    no_flag = "flag" not in inspect.getsource(M.GR.module_covariates)
    ok = err < 1e-6 and same_null and no_flag and all(isinstance(v, float) for v in res["null_max_r"])
    return ok, f"max diff {err:.1e}; null {np.round(res['null_max_r'], 3).tolist()} repeatable {same_null}; " \
               f"reads no flag {no_flag}"


def preservation_self_by_index(ctx):
    """A token whose partner's node sits at the same position counts that partner (self removed by index, not by
    distance); every node at the cut distance is counted (SPACE-112)."""
    M = _mods()
    GR = M.GR
    side = 9
    gx, gy = np.meshgrid(np.arange(side), np.arange(side))
    P = np.c_[gx.ravel(), gy.ravel()].astype(np.float64)
    P = np.r_[P[:1], P]                                               # node 1 duplicates node 0's position
    n = P.shape[0]
    rng = _rng("preserve", n)
    a = rng.integers(0, n, 400)
    b = rng.integers(0, n, 400)
    a = np.r_[0, a]
    b = np.r_[1, b]
    keep = a != b
    a, b = a[keep], b[keep]
    rows = pd.DataFrame({"col_a": a, "col_b": b, "rank": np.ones(a.size, np.int64)})
    res = GR.partner_preservation(rows, {"x": P}, np.arange(n))["x"]
    kk = min(GR.PRESERVE_K, n - 1)
    hit = []
    for x, y in zip(a, b):
        d = np.hypot(*(P - P[x]).T)
        d[x] = np.inf
        cut = np.sort(d)[kk - 1]
        hit.append(d[y] <= cut)
    want = float(np.mean(hit))
    ok = abs(res["share"] - want) < 1e-12 and bool(hit[0])
    return ok, (f"share {res['share']:.4f} (brute force {want:.4f}); the duplicate-position partner counted "
                f"{bool(hit[0])}; rows tied at the cut {res['rows_tied_at_cut']:.0f}")


# the peak resident bytes of a child process itself: /proc VmHWM on Linux (ru_maxrss keeps the parent's peak across
# fork and exec, so a child of a large test process would read the parent's value), else common.peak_rss_mb
# (psutil peak_wset on Windows)
_CHILD_PEAK = r"""
def _peak_bytes(reset=False):
    if reset:                           # Linux: the high-water mark set to the present resident size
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

_CHILD_MODULES = r"""
import json, os, sys
import numpy as np
sys.path.insert(0, sys.argv[1])
from tahoemap import common, graph
""" + _CHILD_PEAK + r"""
out, nm, D, L = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
common._check_array = lambda *a, **k: None          # a toy folder: no keys files resolve the FileSpec dims
members = [np.arange(4, dtype=np.int64)] * nm
arm_rows = [{"arm_code": np.array([1, 1, -1, -1], np.int8), "arms_opposite": True}] * nm
base = _peak_bytes(reset=True)
pooled, pooled_u, spread = graph.module_arrays(out, members, arm_rows, D, L, 1, {})
peak = _peak_bytes()
m = np.load(os.path.join(out, "graph", "module_line_z.npy"), mmap_mode="r")
last = float(m[nm - 1, 0, 0])
common.close_memmap(m)
del m
print(json.dumps({"delta_mb": (peak - base) / 1e6, "last": last, "pooled": float(pooled[nm - 1, 0])}))
"""


def module_arrays_memory(ctx):
    """graph phase M at the real drug-dose x line size: the resident memory added by `module_arrays` does not grow with
    the modules written (the three output arrays are written row by row through BlockWriters; an open map kept every
    written row resident: nm x D x L x 10 bytes). Two child processes write 60 and 240 modules of 4 members from
    G x D x L inputs (D 1,132, L 50); the peak growth between them must stay below a quarter of the 180 extra rows'
    bytes; the values written are the arm means (input 1 at the + arm, 2 at the - arm: 1 - 2 = -1)."""
    M = _mods()
    D, L, G = 1132, 50, 8
    tmp = tempfile.mkdtemp(prefix="space_modmem_")
    try:
        for key, shape, v in (("ddl_z", (G, D, L), None), ("ddl_z_unscaled", (G, D, L), None), ("dd_z", (D, G), None),
                              ("dd_z_unscaled", (D, G), None)):
            p = M.GR._path(tmp, key)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            a = np.ones(shape, np.float32)
            if len(shape) == 3:
                a[2:4] = 2.0
            else:
                a[:, 2:4] = 2.0
            np.save(p, a)
        res = {}
        for nm in (60, 240):
            r = subprocess.run([sys.executable, "-c", _CHILD_MODULES, REPO, tmp, str(nm), str(D), str(L)],
                               capture_output=True, text=True, cwd=REPO)
            if r.returncode != 0:
                return False, f"child nm {nm} failed: {r.stderr[-800:]}"
            res[nm] = json.loads(r.stdout.strip().splitlines()[-1])
            M.common.remove_file(os.path.join(tmp, "graph", "module_line_z.npy"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rows_mb = 180 * D * L * 10 / 1e6
    growth = res[240]["delta_mb"] - res[60]["delta_mb"]
    vals = all(abs(res[n]["last"] + 1.0) < 1e-6 and abs(res[n]["pooled"] + 1.0) < 1e-6 for n in res)
    ok = math.isfinite(growth) and growth < 0.25 * rows_mb and vals
    return ok, (f"peak RSS added by module_arrays: 60 modules {res[60]['delta_mb']:.1f} MB, 240 modules "
                f"{res[240]['delta_mb']:.1f} MB (growth {growth:.1f} MB; the 180 extra rows are {rows_mb:.1f} MB, "
                f"limit a quarter); values {vals}")


def full_list_stated(ctx):
    """--relations-top all holds every row in memory (n_v (n_v - 1) x ROW_BYTES): at the real size need() exceeds
    any PC, so the full partner list is stated to be embed/gene_unit.npy (cos = U_a . U_b) with that memory in the
    doc (section 8, the numbers equal relations.need at REAL_DIMS), the gene_relations FileSpec (README), the option
    help and the G8 note (A4, LOOKUPS-EXPLORER-39, SPACE-N12; review SP-R5)."""
    M = _mods()
    n_all = M.RL.need(M.common.REAL_DIMS, types.SimpleNamespace(relations_top="all"))
    n_1k = M.RL.need(M.common.REAL_DIMS, types.SimpleNamespace(relations_top="1000"))
    mem_all, disk_all = sum(n_all.mem_holds.values()), sum(n_all.disk_bytes.values()) / 1e9
    mem_1k = sum(n_1k.mem_holds.values())
    with open(os.path.join(REPO, "docs", "vector-space-and-nodal-map.md"), encoding="utf-8") as fh:
        doc = fh.read()
    sec = doc[doc.index("## 8."):doc.index("## 9.")]
    def gb(v, what):                     # the doc rounds a value down or to the nearest GB
        return any(f"{x} GB of {what}" in sec for x in {math.floor(v), int(round(v))})
    miss = {"doc 8": [w for w, ok_ in ((f"{mem_all:.1f} GB of memory", gb(mem_all, "memory")),
                                       (f"{disk_all:.1f} GB of disk", gb(disk_all, "disk")),
                                       (f"{mem_1k:.1f} GB of memory", gb(mem_1k, "memory")),
                                       (f"{M.RL.ROW_BYTES} bytes", f"{M.RL.ROW_BYTES} bytes" in sec),
                                       ("gene_unit.npy", "gene_unit.npy" in sec)) if not ok_]}
    spec = next(f for f in M.schema.specs_for_stage("relations") if f.path.endswith("gene_relations.parquet"))
    miss["FileSpec"] = [w for w in ("gene_unit.npy", "ROW_BYTES", f"{int(mem_all)} GB") if w not in spec.definition]
    opt = [o for o in M.schema._merged_parts().options if "--relations-top" in o.flags]
    hlp = opt[0].kwargs.get("help", "") if opt else ""
    miss["option"] = [w for w in (f"{M.RL.ROW_BYTES} bytes",) if w not in hlp]
    from tahoemap.surface_parts import space as SPp
    g8 = inspect.getsource(SPp.g8)
    miss["G8"] = [w for w in ("gene_unit.npy", f"{M.RL.ROW_BYTES} bytes") if w not in g8]
    ok = not any(miss.values())
    return ok, (f"need at REAL_DIMS with --relations-top all: {mem_all:.1f} GB memory, {disk_all:.1f} GB disk "
                f"(1,000 partners: {mem_1k:.1f} GB); missing statements {miss}")


_CHILD_EMBED = r"""
import argparse, json, os, sys
import numpy as np
sys.path.insert(0, sys.argv[1])
from tahoemap import common, embed
""" + _CHILD_PEAK + r"""
out, phase = sys.argv[2], sys.argv[3]
G, D, L, k = (int(x) for x in sys.argv[4:8])
C = D * L
half = np.arange(D) % 2
J = np.arange(C)
Jh = [J[half[J // L] == h] for h in (0, 1)]
dims = common.Dims(G=G, N=0, L=L, D=D, DR=1, P=0, NP=0, VP=0, K=k)
opts = argparse.Namespace(dims=k)
rng = np.random.default_rng(1)
def orth(n, r):
    return np.linalg.qr(rng.standard_normal((n, r)))[0]
if phase == "S2":
    fit, mu, sc = np.arange(G), np.zeros(G), np.ones(G)
    src = embed.TensorSource(out, "DDL", G, C, 1)
    ops = [embed.BlockOperator(src, fit, J, mu, sc), embed.BlockOperator(src, fit, J, mu, sc),
           embed.BlockOperator(src, fit, Jh[0], mu, sc), embed.BlockOperator(src, fit, Jh[1], mu, sc)]
    held = 0.0
    base = _peak_bytes(reset=True)
    embed.lockstep_svd(ops, [k] * 4, [1, 2, 3, 4], n_iter=1)
else:
    ctx = embed.Ctx()
    ctx.out, ctx.G, ctx.D, ctx.L, ctx.C, ctx.memory_gb, ctx.opts, ctx.dims = out, G, D, L, C, 6.0, opts, dims
    ctx.n_blocks, ctx.bpr, ctx.reads = -(-G // embed.GENE_BLOCK), {}, {}
    ctx.fit_cols, ctx.rep_g, ctx.rep_j = np.arange(G), np.arange(G), np.arange(C)
    ctx.J = {"full": J, "h0": Jh[0], "h1": Jh[1]}
    stats = {s: {"mu": np.zeros(G), "sc": np.ones(G), "sd": np.ones(G)} for s in ("full", "h0", "h1")}
    sp = {n: {"U": orth(G, k), "S": np.linspace(100, 10, k), "V": orth(ctx.J[s].size, k), "space": s}
          for n, s in (("full", "full"), ("with_broad", "full"), ("h0", "h0"), ("h1", "h1"))}
    broad = {s: {"U": orth(G, 10), "S": np.linspace(50, 5, 10), "V": orth(ctx.J[s].size, 10),
                 "removed": np.array([True] + [False] * 9)} for s in ("full", "h0", "h1")}
    # the inputs the model counts as held through P (V, U of the spaces and the broad SVDs)
    held = sum(a.nbytes for d in list(sp.values()) + list(broad.values()) for a in (d["U"], d["V"])) / 1e9
    base = _peak_bytes(reset=True)
    embed.projection_pass(ctx, stats, broad, sp)
peak = _peak_bytes()
h = embed._holds(phase, dims, opts)
model = sum(v for x, v in h.items() if x not in ("runtime", "context", "mu_sc", "v", "u"))
print(json.dumps({"delta_gb": (peak - base) / 1e9, "model_gb": model, "held_gb": held}))
"""


def embed_phase_memory(ctx):
    """embed phases S2 (lockstep_svd, 4 operators) and P (projection_pass) at the real drug-dose x line size (D 1,132,
    L 50: C 56,600) with k 64, one block per read, in child processes on a synthetic float32 tensor of 512 tokens:
    the peak RSS a phase adds (over its inputs) against the model's items of that phase (_holds without runtime,
    context, row statistics and the inputs held before it): measured <= 1.10 x model + 0.03 GB and model <= 3 x
    measured + 0.05 GB (the scale rule of 30-space 8.2 item 7 in small). The scale fixture (D 283, L 18) cannot show
    the C-dependent items (review SP-R3)."""
    M = _mods()
    G, D, L, k = 512, 1132, 50, 64
    tmp = tempfile.mkdtemp(prefix="space_phasemem_")
    res = {}
    try:
        p = os.path.join(tmp, *M.EM.INPUTS["DDL"].split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        m = np.lib.format.open_memmap(p, mode="w+", dtype=np.float32, shape=(G, D, L))
        rng = _rng("phase_memory", G, D, L)
        for g0 in range(0, G, 64):
            m[g0:g0 + 64] = rng.standard_normal((min(64, G - g0), D, L), dtype=np.float32) * 3
        m.flush()
        M.common.close_memmap(m)
        del m
        shutil.copyfile(p, os.path.join(tmp, *M.EM.INPUTS["DDL_u"].split("/")))
        env = dict(os.environ, TAHOEMAP_TEST_CHUNKS="min")
        for phase in ("S2", "P"):
            r = subprocess.run([sys.executable, "-c", _CHILD_EMBED, REPO, tmp, phase, str(G), str(D), str(L), str(k)],
                               capture_output=True, text=True, cwd=REPO, env=env)
            if r.returncode != 0:
                return False, f"child {phase} failed: {r.stderr[-800:]}"
            res[phase] = json.loads(r.stdout.strip().splitlines()[-1])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok = all(math.isfinite(v["delta_gb"]) and v["delta_gb"] <= 1.10 * v["model_gb"] + 0.03
             and v["model_gb"] <= 3 * v["delta_gb"] + 0.05 for v in res.values())
    return ok, "; ".join(f"{ph}: measured {v['delta_gb']:.3f} GB over the inputs, model {v['model_gb']:.3f} GB"
                         for ph, v in res.items())


def registry_part(ctx):
    """space.json entries valid; flags.threshold, read_mask and ids_column used only in the stage FLAG_FUNCTIONS and
    their _flag_units; no module constant MAX_SHARE, MIN_JACCARD or MIN_ABS_R (TESTS-49)."""
    import ast
    M = _mods()
    sp_ids = {e for e in M.flags.registry() if M.flags.entry(e).part == "space"}
    probs = [p for p in M.flags.problems() if any(i in p for i in sp_ids) or "space" in p]
    bad, consts = [], []
    for stage, allowed in FLAG_FUNCTIONS.items():
        mod = getattr(M, {"embed": "EM", "relations": "RL", "graph": "GR"}[stage])
        tree = ast.parse(inspect.getsource(mod))
        for node in tree.body:
            if isinstance(node, ast.Assign):
                consts += [t.id for t in node.targets if isinstance(t, ast.Name) and t.id in FORBIDDEN_CONSTANTS]
            if not isinstance(node, ast.FunctionDef):
                continue
            for sub in ast.walk(node):
                if isinstance(sub, ast.Attribute) and sub.attr in ("threshold", "read_mask", "ids_column") and \
                        isinstance(sub.value, ast.Name) and sub.value.id == "flags" and \
                        node.name not in allowed + ("_flag_units",):
                    bad.append(f"{stage}.{node.name}: flags.{sub.attr}")
    ok = not probs and not bad and not consts and len(sp_ids) == 4
    return ok, (f"space entries {sorted(sp_ids)}; problems {probs}; uses outside flag functions {bad}; constants "
                f"{consts}")


def no_vault_filter_expectation(ctx):
    """No check of this file expects the e1e107c 'the vault filters' behaviour (request vault--1; TESTS-94): no
    check reads a vault output."""
    src = inspect.getsource(sys.modules[__name__])
    me = inspect.getsource(no_vault_filter_expectation)
    rest = src.replace(me, "")
    hits = [m.group(0) for m in re.finditer(r"[\"']vault[/\\\"']", rest)]
    return not hits, f"vault reads in the checks: {hits}"


PARAM_RE = re.compile(r"(\+-)?(-?\d[\d.]*(?:e-?\d+)?) \(([A-Z_]+)\)")


def doc_numbers(ctx):
    """Every number the doc quotes as `value (NAME)` equals the parameter NAME (schema.parameters_record of embed,
    relations, graph; GENE_BLOCK and MAD_TO_SD of the code); the doc holds no banned word or sign."""
    M = _mods()
    path = os.path.join(REPO, "docs", "vector-space-and-nodal-map.md")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    P = {}
    for s in STAGES:
        P.update(M.schema.parameters_record(s))
    P["GENE_BLOCK"] = M.EM.GENE_BLOCK
    P["MAD_TO_SD"] = M.tl.MAD_TO_SD
    found, bad = 0, []
    for m in PARAM_RE.finditer(text):
        v, name = float(m.group(2)), m.group(3)
        found += 1
        if name not in P or abs(v - float(P[name])) > 1e-9 * max(1.0, abs(float(P[name]))):
            bad.append(f"{m.group(0)} (code {P.get(name)})")
    banned = M.common.banned_hits(text)
    ok = found >= 30 and not bad and not banned
    return ok, f"{found} numbers named by parameter; differing {bad}; banned {banned}"


# ============================================================================================ output checks
def every_token(ctx):
    """embed/genes, relations/genes and graph/nodes have G rows; gene_vectors, gene_unit (finite where vector_norm
    > 0), context_vectors (D*L rows), drugdoses (D) and drugs (DR) complete; zero-vector tokens are exactly the set
    rows of gene_space_row_zero; no zero-read token is in the fit set (2.4.2). Their projections are written as
    computed and counted, not required to be zero: core writes their z as computed (CORE-63; request space--1,
    amend-r4)."""
    F = _fix(ctx)
    G = F.G()
    D = len(F.pq(f"{FX}/keys/dds.parquet"))
    L = len(F.pq(f"{FX}/keys/lines.parquet"))
    DR = len(F.pq(f"{FX}/keys/drugs.parquet"))
    n = {"embed/genes": len(F.pq("embed/genes.parquet", ["col"])), "relations/genes": len(F.pq(
        "relations/genes.parquet", ["col"])), "graph/nodes": len(F.nodes()),
         "gene_vectors": F.npy("embed/gene_vectors.npy").shape[0], "gene_unit": F.npy("embed/gene_unit.npy").shape[0],
         "context_vectors": F.npy("embed/context_vectors.npy").shape[0],
         "drugdoses": len(F.pq("embed/drugdoses.parquet", ["dd"])), "drugs": len(F.pq("embed/drugs.parquet",
                                                                                       ["drug_rank"]))}
    want = {k: G for k in ("embed/genes", "relations/genes", "graph/nodes", "gene_vectors", "gene_unit")}
    want.update({"context_vectors": D * L, "drugdoses": D, "drugs": DR})
    sizes_ok = n == want
    eg = F.pq("embed/genes.parquet", ["col", "vector_norm"])
    vn = eg["vector_norm"].to_numpy(np.float64)
    Uf = np.isfinite(F.unit()).all(axis=1)
    unit_ok = bool(np.all(Uf[vn > 0]))
    zero = np.flatnonzero(vn == 0)
    flagged = np.flatnonzero(F.mask("gene_space_row_zero"))
    flag_ok = np.array_equal(zero, flagged)
    zr = np.flatnonzero(F.pq("atlas/effects/genes.parquet", ["reads_total"])["reads_total"].to_numpy() == 0) \
        if "reads_total" in F.pq("atlas/effects/genes.parquet").columns else \
        np.flatnonzero(F.keys_genes()["reads_total"].to_numpy() == 0)
    zr_in = np.isin(zr, zero)
    zr_fit = int(F.pq("embed/genes.parquet", ["in_fit"])["in_fit"].to_numpy(bool)[zr].sum())
    ok = sizes_ok and unit_ok and flag_ok and zr_fit == 0
    return ok, (f"rows {n} (expected {want}); unit finite where norm > 0 {unit_ok}; zero-vector tokens {zero.size} = "
                f"flag rows {flagged.size}: {flag_ok}; zero-read tokens {zr.size}, of them in the fit set {zr_fit} "
                f"(2.4.2: 0), zero-vector {int(zr_in.sum())} (not required: their z is written as computed, CORE-63, "
                f"request space--1)")


def _sets(F):
    sp = F.plants()
    return {k: F.cols(v) for k, v in sp["set_tokens"].items()}


def _mean_cos(U, a, b):
    A, B = U[a], U[b]
    A, B = A[np.isfinite(A).all(1)], B[np.isfinite(B).all(1)]
    C = A @ B.T
    if a is b:
        C = C[~np.eye(len(A), dtype=bool)]
    return float(np.mean(C)) if C.size else float("nan")


def planted_modules(ctx):
    """Each synthetic planted set of >= 8 tokens other than COMPOSITION and ONE_DOSE (one drug-dose only: reported,
    not judged; TESTS-38) has mean within-set cosine >= 0.35."""
    F = _fix(ctx)
    sp = F.plants()
    sets = _sets(F)
    U = F.unit()
    res = {k: round(_mean_cos(U, sets[k], sets[k]), 3) for k in sp["synth_set_names"]
           if len(sets[k]) >= 8 and k != "COMPOSITION"}
    one = {k: v for k, v in res.items() if k == "ONE_DOSE"}
    judged = {k: v for k, v in res.items() if k not in one}
    weak = {k: v for k, v in judged.items() if not v >= 0.35}
    return not weak, f"within-set mean cosine {judged}; one drug-dose only (not judged) {one}; below 0.35 {weak}"


def random_pairs_flat(ctx):
    """3,000 random token pairs (label_free_seed('space.test_random', G)): abs mean cosine < 0.05 (TESTS-39)."""
    M = _mods()
    F = _fix(ctx)
    U = F.unit()
    inc = np.flatnonzero(np.isfinite(U).all(1) & (np.abs(U).sum(1) > 0))
    rng = np.random.default_rng(M.keys.label_free_seed("space.test_random", F.G()))
    a, b = rng.choice(inc, 3000), rng.choice(inc, 3000)
    m = float(np.mean(np.einsum("ij,ij->i", U[a], U[b])))
    return abs(m) < 0.05, f"mean cosine of 3,000 random pairs {m:+.4f}"


def opposite_vectors(ctx):
    """Planted opposite sets have cross-set mean cosine <= -0.4."""
    F = _fix(ctx)
    sets = _sets(F)
    U = F.unit()
    res = {f"{a}/{b}": round(_mean_cos(U, sets[a], sets[b]), 3) for a, b in F.plants()["opposite_pairs"]}
    return all(v <= -0.4 for v in res.values()), f"cross-set mean cosine {res}"


def planted_partners(ctx):
    """For the planted NRF2 core token, at least 5 of its 10 first positive partners are planted NRF2 tokens."""
    F = _fix(ctx)
    sp = F.plants()
    c0 = F.col(sp["nrf2_core_token"])
    nrf2 = set(F.cols(sp["nrf2_tokens"]).tolist())
    r = F.rel(["col_a", "col_b", "rank", "cos"])
    top = r[(r["col_a"] == c0) & (r["cos"] > 0)].nsmallest(10, "rank")["col_b"].astype(int).tolist()
    hit = [c for c in top if c in nrf2]
    return len(hit) >= 5, f"first 10 positive partners (cols) {top}; planted NRF2 tokens among them {len(hit)}"


def null_tokens_quiet(ctx):
    """Rows with fdr <= 0.05 and abs_cos >= 0.5 between two un-planted tokens (truth keys) are at most 10 % of such
    rows (warn above)."""
    F = _fix(ctx)
    nul = set(F.cols(F.plants()["unplanted_tokens"]).tolist())
    r = F.rel(["col_a", "col_b", "fdr", "abs_cos"])
    r = r[(r["col_a"] < r["col_b"]) & (r["fdr"] <= 0.05) & (r["abs_cos"] >= 0.5)]
    both = r["col_a"].isin(nul) & r["col_b"].isin(nul)
    frac = float(both.mean()) if len(r) else 0.0
    return ("warn" if frac > 0.1 else True), (f"rows (col_a < col_b) with fdr <= 0.05 and abs_cos >= 0.5: {len(r)}; "
                                              f"between two un-planted tokens {int(both.sum())} ({frac:.1%})")


def opposite_arms(ctx):
    """Each planted opposite pair has one module (the most common of either set) and opposite arm_code."""
    F = _fix(ctx)
    sets = _sets(F)
    nd = F.nodes()
    res, ok = {}, True
    for a, b in F.plants()["opposite_pairs"]:
        ma = nd.loc[sets[a], "module"].mode()[0]
        mb = nd.loc[sets[b], "module"].mode()[0]
        aa = nd.loc[sets[a], "arm_code"].mode()[0]
        ab = nd.loc[sets[b], "arm_code"].mode()[0]
        res[f"{a}/{b}"] = f"modules {ma}/{mb} arms {aa}/{ab}"
        ok &= bool(ma == mb and ma != 0 and aa == -ab and aa != 0)
    return ok, res


def map_mixing(xy, ia, ib, k=MIX_K):
    """validate.map_mixing's rule (copied): per token of either set the share of its k nearest map neighbours among
    the tokens of both sets that belong to the other set, over that share under random labels; mean per set,
    averaged over the two sets."""
    from scipy.spatial import cKDTree
    P = np.asarray(xy, dtype=np.float64)
    ia, ib = ia[np.isfinite(P[ia]).all(1)], ib[np.isfinite(P[ib]).all(1)]
    na, nb = len(ia), len(ib)
    if na < 2 or nb < 2:
        return float("nan")
    lab = np.r_[np.zeros(na, bool), np.ones(nb, bool)]
    pts = P[np.r_[ia, ib]]
    n = na + nb
    kk = min(k, n - 1)
    _, nbr = cKDTree(pts).query(pts, k=kk + 1)
    nbr = nbr[:, 1:]
    other = (lab[nbr] != lab[:, None]).mean(axis=1)
    r = other / (np.where(lab, na, nb) / (n - 1))
    return float((r[~lab].mean() + r[lab].mean()) / 2)


def maps_differ(ctx):
    """For the planted opposite pairs: nodal map mixing >= 0.5, signed map mixing <= 0.1."""
    F = _fix(ctx)
    sets = _sets(F)
    nd = F.nodes()
    xy, xys = nd[["x", "y"]].to_numpy(float), nd[["xs", "ys"]].to_numpy(float)
    res, ok = {}, True
    for a, b in F.plants()["opposite_pairs"]:
        mn, ms = map_mixing(xy, sets[a], sets[b]), map_mixing(xys, sets[a], sets[b])
        res[f"{a}/{b}"] = f"nodal {mn:.2f}, signed {ms:.2f}"
        ok &= mn >= 0.5 and ms <= 0.1
    return ok, res


def _group_mixing(P, groups, k=MIX_K):
    """Mean share of each grouped node's k nearest grouped nodes that belong to another group."""
    from scipy.spatial import cKDTree
    sel = np.flatnonzero(groups != 0)
    pts = P[sel]
    _, nbr = cKDTree(pts).query(pts, k=k + 1)
    g = groups[sel]
    return float((g[nbr[:, 1:]] != g[:, None]).mean())


def spread_layouts(ctx):
    """On both maps the spread layouts lower the mixing of modules (nodal: modules; signed: module arms; module 0
    left out; TESTS-42)."""
    F = _fix(ctx)
    nd = F.nodes()
    first = ~nd.duplicated("node_col")
    nd = nd[first & (nd["module"] > 0)]
    mod = nd["module"].to_numpy(np.int64)
    arm = np.where(nd["arm_code"].to_numpy() < 0, -mod, mod)
    res = {}
    for name, (base, spread, grp) in {"nodal": (("x", "y"), ("xm", "ym"), mod),
                                      "signed": (("xs", "ys"), ("xsm", "ysm"), arm)}.items():
        res[name] = (_group_mixing(nd[list(base)].to_numpy(float), grp),
                     _group_mixing(nd[list(spread)].to_numpy(float), grp))
    ok = all(s < b for b, s in res.values())
    return ok, {k: f"mixing {b:.3f} -> spread {s:.3f}" for k, (b, s) in res.items()}


def similarity_every_pair(ctx):
    """D (D - 1) rows; per dd ranks 1..D-1 in cos_pooled order (NaN last) with ties marked; cos_pooled_all finite
    where the signature norm is nonzero; no salt, class or resemblance column (TESTS-70..73, -147, -148)."""
    F = _fix(ctx)
    s = F.pq("embed/drug_similarity.parquet", ["dd", "other_dd", "rank", "rank_tie_group", "cos_pooled",
                                                "cos_pooled_all"])
    cols = list(F.pq("embed/drug_similarity.parquet").columns)
    D = len(F.pq(f"{FX}/keys/dds.parquet"))
    dd = F.pq("embed/drugdoses.parquet", ["dd", "signature_norm_keep"])
    bad_rank, bad_order, bad_tie = 0, 0, 0
    for d, g in s.groupby("dd", sort=True):
        rk = g["rank"].to_numpy()
        bad_rank += int(not np.array_equal(np.sort(rk), np.arange(1, D)))
        g = g.sort_values("rank")
        v = g["cos_pooled"].to_numpy(np.float64)
        fin = np.isfinite(v)
        bad_order += int(np.any(np.diff(v[fin]) > 0) or (fin.size and np.any(fin[np.argmin(fin):]) and not fin.all()))
        eq = np.r_[False, (v[1:] == v[:-1]) & fin[1:]]
        tg = g["rank_tie_group"].to_numpy()
        bad_tie += int(np.any(tg[eq] < 0))
    nz = set(dd.loc[dd["signature_norm_keep"] > 0, "dd"].astype(int))
    fin_all = s[s["dd"].isin(nz) & s["other_dd"].isin(nz)]["cos_pooled_all"]
    words = [c for c in cols if re.search(r"salt|class|resembl", c)]
    ok = len(s) == D * (D - 1) and not (bad_rank or bad_order or bad_tie) and bool(np.isfinite(fin_all).all()) \
        and not words
    return ok, (f"rows {len(s)} (D (D - 1) = {D * (D - 1)}); dd with bad ranks {bad_rank}, bad order {bad_order}, "
                f"unmarked ties {bad_tie}; cos_pooled_all finite where both norms > 0 "
                f"{bool(np.isfinite(fin_all).all())}; forbidden columns {words}")


def lineage_planted(ctx):
    """Rows between planted lineage-restricted tokens have n_lines_a == n_lines_b == the planted lines, Jaccard 1,
    the pair flag set and finite lineage_p; rows of their broad twin have no pair flag; the info.json tally equals the
    record rows (TESTS-68)."""
    M = _mods()
    F = _fix(ctx)
    sp = F.plants()
    lin = set(F.cols(sp["lineage_tokens"]).tolist())
    twin = set(F.cols(sp["broad_twin_tokens"]).tolist())
    n_lines = len((F.truth.get("lineage_plant") or {}).get("lines") or [])
    r = F.rel(["col_a", "col_b", "n_lines_a", "n_lines_b", "lines_jaccard", "lineage_p", "lineage_pair"])
    rl = r[r["col_a"].isin(lin) & r["col_b"].isin(lin)]
    rt = r[r["col_a"].isin(twin) & r["col_b"].isin(twin)]
    ok_l = len(rl) > 0 and bool((rl["n_lines_a"] == n_lines).all() and (rl["n_lines_b"] == n_lines).all()
                                and (rl["lines_jaccard"] == 1).all() and rl["lineage_pair"].all()
                                and np.isfinite(rl["lineage_p"]).all())
    ok_t = len(rt) > 0 and not bool(rt["lineage_pair"].any())
    tal = F.info("relations")["flag_tallies"][M.RL.PAIR_FLAG]
    rec = M.flags.read_set(F.out, M.RL.PAIR_FLAG)
    n_rec = int(len(rec)) if rec is not None else -1
    ok_tal = int(tal["n_set"]) == int(r["lineage_pair"].sum()) == n_rec
    return ok_l and ok_t and ok_tal, (f"lineage rows {len(rl)} (lines {sorted(set(rl['n_lines_a']))}, planted "
                                      f"{n_lines}; flagged {int(rl['lineage_pair'].sum())}); broad twin rows "
                                      f"{len(rt)}, flagged {int(rt['lineage_pair'].sum())}; tally {tal['n_set']} = "
                                      f"column {int(r['lineage_pair'].sum())} = record rows {n_rec}")


def count_units(ctx):
    """info.json rows_total = rows; pairs_total = distinct unordered pairs; rows_by_half_rule_code sums to
    rows_total; no 'novel', 'known', read-sharing or text key (TESTS-69)."""
    F = _fix(ctx)
    inf = F.info("relations")
    r = F.rel(["col_a", "col_b", "half_rule_code"])
    lo = np.minimum(r["col_a"].to_numpy(np.int64), r["col_b"].to_numpy(np.int64))
    hi = np.maximum(r["col_a"].to_numpy(np.int64), r["col_b"].to_numpy(np.int64))
    pairs = int(np.unique(lo * (F.G() + 1) + hi).size)
    by = {str(k): int(v) for k, v in r["half_rule_code"].value_counts().items()}
    keys_text = json.dumps(inf)
    words = re.findall(r"\"[^\"]*(?:novel|known|read_shar|text)[^\"]*\"\s*:", keys_text)
    ok = (inf["rows_total"] == len(r) and inf["pairs_total"] == pairs
          and sum(int(v) for v in inf["rows_by_half_rule_code"].values()) == inf["rows_total"]
          and {str(k): int(v) for k, v in inf["rows_by_half_rule_code"].items() if int(v)} == by and not words)
    return ok, (f"rows {len(r)} (info {inf['rows_total']}); pairs {pairs} (info {inf['pairs_total']}); by code "
                f"{inf['rows_by_half_rule_code']}; forbidden keys {words}")


def module_dd_lists(ctx):
    """top_dd_up / top_dd_down are dd keys in module_pooled_z order (desc / asc) with ties by dd; the planted
    neighbouring-well copy drug-dose, when in a list, carries its flag only in top_dd_*_n_flagged and the flag files,
    never in a label string (TESTS-54, TESTS-150)."""
    F = _fix(ctx)
    m = F.modules()
    pz = F.npy("graph/module_pooled_z.npy", np.float64)
    bad = 0
    for i, row in m.iterrows():
        v = pz[int(row["module"]) - 1]
        for col, desc in (("top_dd_up", True), ("top_dd_down", False)):
            lst = np.asarray(row[col], dtype=np.int64)
            fin = np.flatnonzero(np.isfinite(v))
            o = fin[np.lexsort((fin, -v[fin] if desc else v[fin]))]
            bad += int(not np.array_equal(lst, o[:lst.size]))
    text_cols = [c for c in ("drugs_up", "drugs_down", "top_plus", "top_minus", "responsive_lines") if c in m]
    flag_words = 0
    for c in text_cols:
        flag_words += int(m[c].astype(str).str.contains(r"flag|neighbour|well", case=False, regex=True).sum())
    nb = ((F.truth.get("plants") or {}).get("tables") or {}).get("nb_copy") or F.truth.get("neighbour_copy") or {}
    return bad == 0 and flag_words == 0, (f"{len(m)} modules; lists out of order {bad}; label strings naming a flag "
                                          f"{flag_words}; planted copy {nb.get('drug', nb.get('dst', '?'))}")


def graph_tables(ctx):
    """cov_<c>_r / rho for the 4 covariates; covariate_null_max_r in info.json; partner preservation for 4 layouts
    in [0, 1]; modules.gmt sets = modules x arms with members; VERSIONs embed 6, relations 6, graph 8 (TESTS-74)."""
    M = _mods()
    F = _fix(ctx)
    m = F.modules()
    gi = F.info("graph")
    cov = [f"cov_{c}_{s}" for c, _x in M.GR.COVARIATES for s in ("r", "rho")]
    miss = [c for c in cov if c not in m.columns]
    null = gi.get("covariate_null_max_r")
    pp = gi.get("partner_preservation") or {}
    lay = {k: (v.get("share") if isinstance(v, dict) else v) for k, v in pp.items()}
    pp_ok = len(lay) == 4 and all(v is not None and 0 <= float(v) <= 1 for v in lay.values())
    with open(F.p("graph/modules.gmt"), encoding="utf-8") as fh:
        gmt = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip()]
    want = int((m["n_plus"] > 0).sum() + ((m["n_minus"] > 0) & m["arms_opposite"]).sum()) if "n_minus" in m else -1
    vers = {}
    for s in STAGES:
        st = M.common.read_stamp(F.out, s) or {}
        vers[s] = st.get("version")
    ok = not miss and isinstance(null, (dict, list)) and pp_ok and len(gmt) == want and \
        vers == {"embed": 7, "relations": 6, "graph": 8}
    return ok, (f"missing covariate columns {miss}; null {null}; preservation {lay}; gmt sets {len(gmt)} (modules x "
                f"arms with members {want}); versions {vers}")


def identical_tokens_one_position(ctx):
    """The planted identical-data tokens share node_col, coordinates and module."""
    F = _fix(ctx)
    c = F.cols(F.plants()["identical_tokens"]["tokens"])
    nd = F.nodes().loc[c, ["node_col", "x", "y", "xs", "ys", "xm", "ym", "xsm", "ysm", "module"]]
    one = len(nd.drop_duplicates()) == 1
    return one and int(nd["module"].iloc[0]) > 0, f"cols {c.tolist()}: {nd.iloc[0].to_dict()}; one position {one}"


def balanced_arms(ctx):
    """The planted balanced module has n_plus == n_minus and the documented orientation (equal counts: the side with
    the larger sum of projections is plus)."""
    F = _fix(ctx)
    sp = F.plants()["balanced_arms"]
    a, b = F.cols(sp["plus"]), F.cols(sp["minus"])
    nd = F.nodes()
    mods = set(nd.loc[np.r_[a, b], "module"].tolist())
    if len(mods) != 1 or 0 in mods:
        return False, f"the balanced tokens are in modules {sorted(mods)}"
    mm = mods.pop()
    row = F.modules().set_index("module").loc[mm]
    mem = nd[nd["module"] == mm]
    s = float(mem["axis_proj"].sum())
    sides = {int(nd.loc[a, "side_code"].mode()[0]), int(nd.loc[b, "side_code"].mode()[0])}
    ok = int(row["n_plus"]) == int(row["n_minus"]) and s >= 0 and sides == {1, -1}
    return ok, (f"module {mm}: n_plus {int(row['n_plus'])}, n_minus {int(row['n_minus'])}, members {len(mem)}; sum of "
                f"projections {s:+.3f}; planted sides {sorted(sides)}")


def legacy_units(ctx):
    """The legacy strings equal their definitions from the new columns: evidence ('half_rule_code <code>' or ''),
    reproducible, arm, top_plus / top_minus, drugs_up / drugs_down."""
    F = _fix(ctx)
    r = F.rel(["half_rule_code", "evidence", "reproducible"])
    code = r["half_rule_code"].to_numpy()
    ev = np.where(code >= 0, np.char.add("half_rule_code ", code.astype(str)), "")
    bad = {"evidence": int((r["evidence"].astype(str).to_numpy() != ev).sum()),
           "reproducible": int((r["reproducible"].to_numpy() != (code == 2)).sum())}
    nd = F.nodes()
    arm = np.where(nd["arm_code"] == 1, "+", np.where(nd["arm_code"] == -1, "-", ""))
    bad["arm"] = int((nd["arm"].astype(str).to_numpy() != arm).sum())
    m = F.modules()
    sym = F.keys_genes()["symbol"].fillna("").astype(str).to_numpy(dtype=object)
    kd = F.pq(f"{FX}/keys/dds.parquet").sort_values("dd")
    lab = (kd["drug"].astype(str) + " " + kd["dose"].astype(str) + " µM").to_numpy(dtype=object)
    M = _mods()
    nb = {"top_plus": 0, "drugs_up": 0}
    for _, row in m.iterrows():
        mem = nd[nd["module"] == row["module"]]
        for sgn, col in ((1, "top_plus"), (-1, "top_minus")):
            t = mem[mem["arm_code"] == sgn].sort_values("member_order")["col"].to_numpy(np.int64)
            nb["top_plus"] += int("; ".join(sym[t[:M.GR.LEGACY_TOP_MEMBERS]]) != row[col])
        for lc, zc, col in (("top_dd_up", "top_dd_up_z", "drugs_up"), ("top_dd_down", "top_dd_down_z", "drugs_down")):
            txt = "; ".join(f"{lab[int(i)]} ({float(z):+.1f})" for i, z in zip(row[lc], row[zc]))
            nb["drugs_up"] += int(txt != row[col])
    bad.update(nb)
    return not any(bad.values()), f"rows differing from the definition {bad}"


def output_relations(ctx):
    """30-space 8.2 item 4: embed fit counts, the squared norms of fit gene vectors = sum of squared singular values
    (1e-4 relative), represented_fraction <= 1 + 1e-6, drug_similarity rows, drug_vectors = drugdose_vectors_pc at
    best_dd; relations rows per token, contiguous ranks, mutual_rank >= rank, fdr range and NaN rule, half_rule_code
    reproduced; graph module sums, arm sums, edges, degree, module_line_z NaN rule."""
    M = _mods()
    F = _fix(ctx)
    res = {}
    fit = F.info("embed")["fit"]
    eg = F.pq("embed/genes.parquet")
    ec = F.pq("embed/contexts.parquet", ["in_fit"])
    res["fit_counts"] = int(eg["in_fit"].sum()) == fit["n_genes_fit"] and int(ec["in_fit"].sum()) == \
        fit["n_contexts_fit"]
    gv = F.npy("embed/gene_vectors.npy", np.float64)
    sv = F.npy("embed/singular_values.npy", np.float64)
    fitm = eg["in_fit"].to_numpy(bool)
    e_norm = _rel_err(np.array([np.sum(gv[fitm] ** 2)]), np.array([np.sum(sv ** 2)]))
    res["norms"] = e_norm <= 1e-4
    cres = F.pq("embed/components.parquet", ["svd_residual"])["svd_residual"].to_numpy(np.float64)
    ires = np.asarray(F.info("embed").get("svd_residual", {}).get("full", []), np.float64)
    res["svd_residual"] = cres.size == sv.size and bool(np.all(np.isfinite(cres) & (cres >= 0))) and \
        np.array_equal(cres, ires)
    rf = eg["represented_fraction"].to_numpy(np.float64)
    res["represented"] = bool(np.all(rf[np.isfinite(rf)] <= 1 + 1e-6))
    D = len(F.pq(f"{FX}/keys/dds.parquet"))
    res["similarity_rows"] = len(F.pq("embed/drug_similarity.parquet", ["dd"])) == D * (D - 1)
    dr = F.pq("embed/drugs.parquet", ["drug_rank", "best_dd"]).sort_values("drug_rank")
    dv, dpc = F.npy("embed/drug_vectors.npy"), F.npy("embed/drugdose_vectors_pc.npy")
    bd = dr["best_dd"].to_numpy(np.int64)
    ok_b = bd >= 0
    res["drug_vectors"] = np.array_equal(dv[dr["drug_rank"].to_numpy(np.int64)[ok_b]], dpc[bd[ok_b]],
                                         equal_nan=True)
    r = F.rel(["col_a", "col_b", "rank", "of_n", "mutual_rank", "fdr", "cos", "cos_half1", "cos_half2",
               "half_rule_code"])
    rg = F.pq("relations/genes.parquet")
    top = int(F.info("relations")["options"].get("relations_top", M.RL.TOP)) \
        if str(F.info("relations")["options"].get("relations_top", "")).isdigit() else M.RL.TOP
    n_rows = r.groupby("col_a").size().reindex(rg["col"], fill_value=0).to_numpy()
    res["rows_per_token"] = np.array_equal(n_rows, np.minimum(top, rg["of_n"].to_numpy()))
    rk = r["rank"].to_numpy(np.int64)
    start = np.r_[True, r["col_a"].to_numpy()[1:] != r["col_a"].to_numpy()[:-1]]
    res["ranks"] = bool(np.all(np.where(start, rk == 1, np.diff(np.r_[0, rk]) == 1)))
    mr = r["mutual_rank"].to_numpy(np.float64)
    res["mutual_rank"] = bool(np.all(mr[np.isfinite(mr)] >= rk[np.isfinite(mr)]))
    fdr = r["fdr"].to_numpy(np.float64)
    hn = np.isnan(r["cos_half1"].to_numpy(np.float64)) | np.isnan(r["cos_half2"].to_numpy(np.float64))
    res["fdr"] = bool(np.all((fdr[~hn] >= 0) & (fdr[~hn] <= 1)) and np.array_equal(np.isnan(fdr), hn))
    code = M.RL.half_rule_code(r["cos"], r["cos_half1"], r["cos_half2"], r["fdr"])
    res["half_rule_code"] = np.array_equal(code, r["half_rule_code"].to_numpy())
    nd, m = F.nodes(), F.modules()
    res["module_sizes"] = int(m["n_genes"].sum()) == int((nd["module"] > 0).sum()) and \
        bool((m["n_plus"] + m["n_minus"] == m["n_genes"]).all())
    e = F.pq("graph/edges.parquet")
    nodes = set(nd["node_col"].astype(int))
    res["edges"] = bool((e["col_a"] < e["col_b"]).all()) and set(e["col_a"]) | set(e["col_b"]) <= nodes
    deg = pd.concat([e["col_a"], e["col_b"]]).value_counts()
    rep_nodes = nd[nd["col"] == nd["node_col"]]
    res["degree"] = np.array_equal(rep_nodes["degree"].to_numpy(),
                                   deg.reindex(rep_nodes["col"]).fillna(0).astype(int).to_numpy())
    lz = F.npy("graph/module_line_z.npy", np.float64)
    res["module_line_z_finite"] = lz.shape[0] == len(m)
    bad = [k for k, v in res.items() if not v]
    return not bad, (f"{len(res)} relations; failing {bad}; squared norms of fit gene vectors vs squared singular "
                     f"values: rel err {e_norm:.1e}; svd_residual of the full space: components 1-10 at most "
                     f"{np.max(cres[:10]) if cres.size else float('nan'):.1e}, largest "
                     f"{np.max(cres) if cres.size else float('nan'):.1e}")


def _link(src, dst):
    try:
        os.symlink(src, dst, target_is_directory=True)
    except (OSError, NotImplementedError, AttributeError):
        shutil.copytree(src, dst)


def relations_top_all(ctx):
    """With --relations-top all every ordered pair of V is a row and the first 100 rows per token equal the default
    run's rows (the relations stage alone on links to the fixture's inputs)."""
    F = _fix(ctx)
    base = os.path.join(ctx.workdir, "relations_rules")
    dest = os.path.join(base, "top_all")
    if os.path.isdir(dest):
        H.remove_tree(dest)
    os.makedirs(dest, exist_ok=True)
    for sub in ("atlas", "tensor", "tables", "embed"):
        if os.path.isdir(F.p(sub)):
            _link(F.p(sub), os.path.join(dest, sub))
    if os.path.isdir(F.p("stages")):
        shutil.copytree(F.p("stages"), os.path.join(dest, "stages"))
    env = {k: v for k, v in os.environ.items() if k not in ENV_CLEAR}
    env["PYTHONPATH"] = REPO + os.pathsep + env.get("PYTHONPATH", "")
    code = ("import argparse, sys; from tahoemap import relations; relations.run_stage(sys.argv[1], "
            "argparse.Namespace(memory_gb=float(sys.argv[2]), relations_top='all'))")
    log = os.path.join(base, "top_all.log")
    with open(log, "w", encoding="utf-8") as fh:
        rr = subprocess.run([sys.executable, "-c", code, dest, str(_mem())], cwd=REPO, env=env, stdout=fh,
                            stderr=subprocess.STDOUT)
    if rr.returncode != 0:
        with open(log, encoding="utf-8", errors="replace") as fh:
            raise RuntimeError(f"relations --relations-top all exit {rr.returncode}: {fh.read()[-1500:]}")
    cols = ["col_a", "col_b", "rank", "cos", "z_gene", "z_ba", "rank_ba", "fdr", "half_rule_code"]
    a = pd.read_parquet(os.path.join(dest, "relations", "gene_relations.parquet"), columns=cols)
    d = F.rel(cols)
    nv = int(F.pq("relations/genes.parquet", ["has_vector"])["has_vector"].sum())
    first = a[a["rank"] <= int(d["rank"].max())].reset_index(drop=True)
    same = first.equals(d.reset_index(drop=True))
    ok = len(a) == nv * (nv - 1) and same
    H.remove_tree(dest)
    return ok, f"rows {len(a)} (n_v (n_v - 1) = {nv * (nv - 1)}); first rows equal the default run {same}"


# ============================================================================================ runner
CHECKS = {
    "krylov_svd_exact": krylov_svd_exact, "block_invariance": block_invariance, "fit_set_rule": fit_set_rule,
    "standardise": standardise, "projection_identity": projection_identity,
    "svd_residual_rule": svd_residual_rule, "broad_rule": broad_rule,
    "similarity_rule": similarity_rule, "partners_median_without_self": partners_median_without_self,
    "partner_ties": partner_ties, "rank_ba_every_row": rank_ba_every_row, "half_rule_code": half_rule_code,
    "fdr_curve": fdr_curve, "lineage_rule": lineage_rule, "edge_rule": edge_rule, "arm_tie_rule": arm_tie_rule,
    "module_numbering": module_numbering, "representatives": representatives, "covariates": covariates,
    "preservation_self_by_index": preservation_self_by_index, "module_arrays_memory": module_arrays_memory,
    "full_list_stated": full_list_stated, "embed_phase_memory": embed_phase_memory, "registry_part": registry_part,
    "pair_cos_equals_table": pair_cos_equals_table, "no_vault_filter_expectation": no_vault_filter_expectation,
    "doc_numbers": doc_numbers,
    "every_token": every_token, "planted_modules": planted_modules, "random_pairs_flat": random_pairs_flat,
    "opposite_vectors": opposite_vectors, "planted_partners": planted_partners, "null_tokens_quiet": null_tokens_quiet,
    "opposite_arms": opposite_arms, "maps_differ": maps_differ, "spread_layouts": spread_layouts,
    "similarity_every_pair": similarity_every_pair, "lineage_planted": lineage_planted, "count_units": count_units,
    "module_dd_lists": module_dd_lists, "graph_tables": graph_tables,
    "identical_tokens_one_position": identical_tokens_one_position, "balanced_arms": balanced_arms,
    "legacy_units": legacy_units, "output_relations": output_relations, "relations_top_all": relations_top_all,
}
ONLY = None

# the checks on toy data (no OUT); module_numbering and representatives add output parts when OUT has a graph stage
UNIT_CHECKS = ("krylov_svd_exact", "block_invariance", "fit_set_rule", "standardise", "projection_identity",
               "svd_residual_rule", "broad_rule", "similarity_rule", "partners_median_without_self", "partner_ties",
               "rank_ba_every_row",
               "half_rule_code", "fdr_curve", "lineage_rule", "edge_rule", "arm_tie_rule", "module_numbering",
               "representatives", "covariates", "preservation_self_by_index", "module_arrays_memory",
               "full_list_stated", "embed_phase_memory", "registry_part",
               "pair_cos_equals_table", "no_vault_filter_expectation", "doc_numbers")


def space_state(out):
    """'' when OUT holds finished, current embed, relations and graph stages (stamps of this VERSION and CONTRACT
    whose recorded inputs name the current stamps' finish times), else why not."""
    M = _mods()
    for s in STAGES:
        if not out or not os.path.isfile(os.path.join(out, s, "info.json")):
            return f"{s}/info.json is missing"
        st = M.common.read_stamp(out, s)
        mod = {"embed": M.EM, "relations": M.RL, "graph": M.GR}[s]
        if st is None:
            return f"stages/{s}.json is missing"
        if st.get("version") != mod.VERSION or st.get("contract") != M.common.CONTRACT:
            return f"stages/{s}.json is version {st.get('version')}, the code {mod.VERSION}"
        for i, rec in (st.get("inputs") or {}).items():
            cur = M.common.read_stamp(out, i)
            if not isinstance(rec, dict) or cur is None or cur.get("finished") != rec.get("finished"):
                return f"stages/{s}.json is older than the current {i} stamp"
    return ""


def run(ctx):
    why = space_state(getattr(ctx, "out", ""))
    res = []
    for name, fn in CHECKS.items():
        if ONLY and name not in ONLY:
            continue
        if why and name not in UNIT_CHECKS:
            r = H.Result("test_relations_rules", f"test_relations_rules::{name}", "SKIP",
                         f"the space stages did not complete: {why}", 0.0, "land", "space")
            H.print_result(r)
            res.append(r)
            continue
        with _Env():
            r = H.run_block(f"test_relations_rules::{name}", fn, ctx, required="land", package="space",
                            test="test_relations_rules")
        H.print_result(r)
        res.append(r)
    return res


def main():
    global ONLY
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--work", default=os.path.join(REPO, "tests", "_work_relations_rules"))
    ap.add_argument("--only", default="", help="comma list of check names")
    ap.add_argument("--reuse", action="store_true", help="keep the data and the run of --work when present")
    ap.add_argument("--out", default="", help="an existing output folder (with its --data) instead of a fresh run")
    ap.add_argument("--data", default="")
    ap.add_argument("--units", action="store_true", help="the toy checks only (no data, no run)")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    t0 = time.time()
    if a.only:
        ONLY = set(a.only.split(","))
    if a.units:
        ONLY = set(UNIT_CHECKS) & (ONLY or set(UNIT_CHECKS))
        ctx = H.Ctx(REPO, work, a.seed, "", "", {}, False)
        res = run(ctx)
        n = H.summary(res)
        print(f"\ntest_relations_rules: {H.summary_text(n)} ({time.time() - t0:.0f} s)")
        sys.exit(1 if n.get("FAIL", 0) else 0)
    if a.out:
        out, data = os.path.abspath(a.out), os.path.abspath(a.data)
    else:
        data = os.path.join(work, f"data_seed{a.seed}")
        out = os.path.join(work, f"out_seed{a.seed}")
        if not (a.reuse and os.path.exists(os.path.join(data, "ground_truth.json"))):
            if os.path.isdir(data):
                H.remove_tree(data)
            r = subprocess.run([sys.executable, os.path.join(HERE, "make_synthetic_tahoe.py"), data, "--seed",
                                str(a.seed)], cwd=REPO, capture_output=True, text=True)
            if r.returncode != 0:
                sys.exit(f"generator failed: {r.stdout[-1500:]}{r.stderr[-1500:]}")
        if not (a.reuse and os.path.exists(os.path.join(out, "graph", "info.json"))):
            if os.path.isdir(out):
                H.remove_tree(out)
            argv = [sys.executable, "-m", "tahoemap", "run", "--data", data, "--out", out, "--to", "graph",
                    "--min-cells", "10", "--offline", "--dims", "32", "--memory-gb", str(_mem())]
            r = subprocess.run(argv, cwd=REPO, capture_output=True, text=True)
            if r.returncode != 0:
                sys.exit(f"pipeline failed: {r.stdout[-2000:]}{r.stderr[-2000:]}")
    with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
        truth = json.load(fh)
    ctx = H.Ctx(REPO, work, a.seed, data, out, truth, False)
    res = run(ctx)
    n = H.summary(res)
    print(f"\ntest_relations_rules: {H.summary_text(n)} ({time.time() - t0:.0f} s)")
    sys.exit(1 if n.get("FAIL", 0) else 0)


if __name__ == "__main__":
    main()
