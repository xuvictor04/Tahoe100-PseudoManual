#!/usr/bin/env python3
"""test_comparisons.py - the rules of the comparisons stage (plan/spec/40-comparisons.md 8.1).

    python tests/test_comparisons.py [--seed 0] [--work DIR] [--reuse] [--only NAME] [--out OUT --data DATA]
    python tests/test_comparisons.py --units                 the toy checks only (no data, no run)
    python tests/test_comparisons.py --write-fixture         rewrite tests/fixtures/comparisons_seed0.tsv (seed 0)

Unit checks build toy arrays (every seed from keys.label_free_seed): the contrast, the exact enumeration, the blocked
BH, the p without floor, the label-free seeds, the top-k ties, the set identity, the random-set rule, the guard, the
level formulas, the registry part and the legacy imports. Output checks read the fixture run (ctx.out inside
run_tests.py; standalone: the synthetic data run to the comparisons stage in --work): row counts, every test
written, the families, the planted sets and level pairs (identities from the truth file through the key tables),
the random controls, the twins, the absence of interpretation columns, the view, the output relations, test_groups,
the stage reruns (memory maps, chunks, inert flags), the legacy surfaces without direction/ and the fixture rows.
"""

import argparse
import ast
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import tracemalloc
import types

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (REPO, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "comparisons", "kind": "unit", "required": "land"}

CM = "comparisons"
FX = "atlas/effects"
ENV_CLEAR = ("TAHOEMAP_FLAGS_TEST", "TAHOEMAP_FLAG_THRESHOLDS", "TAHOEMAP_TEST_CHUNKS")
FIXTURE = os.path.join(HERE, "fixtures", "comparisons_seed0.tsv")
CACHE_FIXTURE = os.path.join(HERE, "fixtures", "reference_cache")
LEGACY_MODULES = ("tahoemap.direction", "tahoemap.direction_view", "tahoemap.vault", "tahoemap.html_map",
                  "tahoemap.query", "tahoemap.validate", "tahoemap.explorer")
LEGACY_NAMES = {"tahoemap.common": ("folder", "has_artifact", "log", "replace_file", "stable_seed", "stamp_stage",
                                    "write_json", "write_parquet"),
                "tahoemap.mechanisms": ("SALT_WORDS", "molecule_key"), "tahoemap.tensor": ("AMB_FRAC",)}
INTERP_NAMES = re.compile(r"^(grade|sign|reading|alerts?|notes?|tier|arrow|direction.*)$")


def _mem():
    return float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB") or 6)


def _mods():
    from tahoemap import common, comparisons, flags, keys, schema
    return types.SimpleNamespace(common=common, CP=comparisons, flags=flags, keys=keys, schema=schema)


def _rng(name, *sizes):
    return np.random.default_rng(_mods().keys.label_free_seed(f"comparisons.test_{name}", *sizes))


class _Env:
    """Clears the flag and chunk test variables for a check (restored afterwards)."""

    def __enter__(self):
        self.saved = {k: os.environ.pop(k) for k in ENV_CLEAR if k in os.environ}
        return self

    def __exit__(self, *a):
        for k in ENV_CLEAR:
            os.environ.pop(k, None)
        os.environ.update(self.saved)


def _p(out, rel):
    return os.path.join(out, *rel.split("/"))


def _npy(out, rel):
    return np.load(_p(out, rel), allow_pickle=False)


def _info(out):
    with open(_p(out, f"{CM}/info.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _f32eq(a, b):
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    return a.shape == b.shape and bool(np.all((a == b) | (np.isnan(a) & np.isnan(b))))


# ============================================================================= unit checks (toy arrays)
def contrast_formula(ctx):
    M = _mods()
    rng = _rng("contrast", 12, 30)
    L, R = 12, 30
    V = rng.normal(size=(R, L))
    V[rng.random((R, L)) < 0.1] = np.nan
    lab = np.zeros(L, dtype=np.int8)
    lab[:4] = 1
    V[3, :] = 1.5                                   # within-side variance 0: the floor applies
    V[4, lab == 1] = np.nan                         # n_a = 0 -> NaN
    V[5, np.flatnonzero(lab == 1)[1:]] = np.nan     # n_a = 1 -> NaN
    d, z, na, nb = M.CP._contrast(V, np.isfinite(V), lab[:, None].astype(np.float64))
    bad = []
    for i in range(R):
        a = V[i, lab == 1]
        b = V[i, lab == 0]
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        if a.size < 2 or b.size < 2:
            if np.isfinite(np.ravel(z)[i]):
                bad.append(f"row {i}: n_a {a.size}, z {np.ravel(z)[i]} not NaN")
            continue
        D = b.mean() - a.mean()
        allv = np.concatenate([a, b])
        sw = (((a - a.mean()) ** 2).sum() + ((b - b.mean()) ** 2).sum()) / (a.size + b.size - 2)
        sw = max(sw, M.CP.VAR_FLOOR * allv.var(ddof=1))
        nu = a.size + b.size - 2
        t = D / math.sqrt(sw * (1.0 / a.size + 1.0 / b.size)) if sw > 0 else np.nan
        zz = math.copysign(math.sqrt((nu - 0.5) * math.log1p(t * t / nu)), t) if np.isfinite(t) else np.nan
        if abs(np.ravel(d)[i] - D) > 1e-9 * max(1.0, abs(D)):
            bad.append(f"row {i}: D {np.ravel(d)[i]} vs {D}")
        if np.isfinite(zz) and abs(np.ravel(z)[i] - zz) > 1e-7 * max(1.0, abs(zz)):
            bad.append(f"row {i}: z {np.ravel(z)[i]} vs {zz}")
    return not bad, "; ".join(bad[:5]) or f"{R} toy rows: D, z equal the direct formula; n_a < 2 NaN; floor row 3"


def exact_enumeration(ctx):
    M = _mods()
    lab = np.array([1, 1, 0, 0, 0, 0], dtype=np.int8)
    arr, n_arr, exact = M.CP._arrangements(lab, 7, M.CP.PERMS, None)
    combos = list(itertools.combinations(range(6), 2))
    exp = []
    for c in combos:
        v = np.zeros(6)
        v[list(c)] = 1
        exp.append(v)
    exp = np.array(exp)
    got = arr.T
    msgs = []
    obs_rows = [i for i in range(got.shape[0]) if np.array_equal(got[i], lab.astype(float))]
    perm = got[[i for i in range(got.shape[0]) if i not in obs_rows[:1]]]
    if not exact or int(round(n_arr)) != 15 or perm.shape[0] != 14:
        msgs.append(f"n=6, n_a=2: exact {exact}, n_arr {n_arr}, permutations {perm.shape[0]} (14 expected)")
    rest = [tuple(np.flatnonzero(r).tolist()) for r in perm]
    if sorted(rest) != sorted(c for c in combos if c != (0, 1)):
        msgs.append("the 14 arrangements are not the combinations other than the observed one")
    floor = math.log10(1.0 / 15.0)
    lab12 = np.array([1] * 6 + [0] * 6, dtype=np.int8)
    arr12, n12, ex12 = M.CP._arrangements(lab12, 11, M.CP.PERMS, None)
    same = sum(np.array_equal(arr12[:, j], lab12.astype(float)) for j in range(1, arr12.shape[1]))
    if ex12 or arr12.shape[1] - 1 != M.CP.PERMS or same:
        msgs.append(f"n=12, n_a=6: exact {ex12}, {arr12.shape[1] - 1} draws, {same} equal to the observed labels")
    return not msgs, "; ".join(msgs) or f"14 combinations in order (floor log10 p {floor:.4f}); n=12: " \
                                       f"{M.CP.PERMS} draws, none observed"


def bh_blocked_equal(ctx):
    M = _mods()
    rng = _rng("bh", 3)
    m = 1_000_000
    v = -rng.exponential(2.0, m).astype(np.float32)
    v[rng.random(m) < 0.01] = np.nan
    v[:500] = -400.0
    v[500:1000] = v[1000]
    work = os.path.join(ctx.workdir, "bh_blocked")
    os.makedirs(work, exist_ok=True)
    parts = np.array_split(v, 3)
    paths = []
    for i, a in enumerate(parts):
        p = os.path.join(work, f"part{i}.npy")
        np.save(p, a)
        paths.append(p)
    ref = M.common.bh_log10(v.astype(np.float64)).astype(np.float32)
    m_fin = int(np.isfinite(v).sum())
    tracemalloc.start()
    bh = M.CP._bh_log10_blocked(paths, m=m_fin)
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    got = bh.q(v)
    shutil.rmtree(work, ignore_errors=True)
    lim = 8 * m + (1 << 20)
    ok = _f32eq(got, ref) and peak <= lim
    return ok, f"m {m:,}: equal {_f32eq(got, ref)}; tracemalloc peak {peak / 1e6:.2f} MB (limit {lim / 1e6:.2f})"


def no_p_floor(ctx):
    M = _mods()
    rng = _rng("nullfloor", 2000)
    vals = 0.1 * np.abs(rng.standard_normal(200_000))          # a null with a light tail
    nl = M.CP._Null(vals, False, M.keys.label_free_seed("comparisons.test_null", 1))
    lp, _emp = nl.log10_p(np.array([60.0]))
    v = float(np.ravel(lp)[0])
    return math.isfinite(v) and v < -300, f"T 60: log10_p {v:.1f} (finite, below -300: no floor)"


def seeds_label_free(ctx):
    path = os.path.join(REPO, "tahoemap", "comparisons.py")
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    bad = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
            if name in ("stable_seed", "hash"):
                bad.append(f"line {n.lineno}: {name}(")
            if name == "default_rng":
                if not n.args:
                    bad.append(f"line {n.lineno}: unseeded default_rng()")
                else:
                    a = n.args[0]
                    ok = (isinstance(a, ast.Call) and getattr(a.func, "attr", "") == "label_free_seed"
                          and a.args and isinstance(a.args[0], ast.Constant) and isinstance(a.args[0].value, str)) \
                        or (isinstance(a, ast.Name) and a.id in ("GC_SEED", "seed", "s")) \
                        or (isinstance(a, ast.Call) and getattr(a.func, "id", "") in ("int",))
                    if not ok:
                        bad.append(f"line {n.lineno}: default_rng({ast.unparse(a)[:60]})")
            if name == "label_free_seed" and not (n.args and isinstance(n.args[0], ast.Constant)
                                                   and isinstance(n.args[0].value, str)):
                bad.append(f"line {n.lineno}: label_free_seed without a string literal")
    n_seeds = sum(1 for n in ast.walk(tree) if isinstance(n, ast.Call)
                  and getattr(n.func, "attr", "") == "label_free_seed")
    return not bad, "; ".join(bad[:5]) or f"{n_seeds} label_free_seed calls with literals; no stable_seed, hash( " \
                                         "or unseeded default_rng (the permuted-keys run: test_invariance P)"


def selection_ties(ctx):
    M = _mods()
    A = np.array([[0.5, 3.0, 2.0, 3.0, 1.0]], dtype=np.float64).T        # one gene (column), 5 drug-doses
    idx, n, tied = M.CP._top_rows(np.abs(A), 2)
    msgs = []
    if idx[:, 0].tolist() != [1, 3]:
        msgs.append(f"top 2: {idx[:, 0].tolist()} (1, 3 expected)")
    idx1, n1, tied1 = M.CP._top_rows(np.abs(A), 1)
    if idx1[:, 0].tolist() != [1] or int(tied1[0]) != 1:
        msgs.append(f"K = 1: {idx1[:, 0].tolist()}, tied beyond {int(tied1[0])} (1 expected)")
    f1 = M.CP.flag_slots("", {"selected_dd": np.array([[0]]), "selected_z": np.array([[0.0]])})
    if not bool(f1["slot_pooled_z_zero_or_nan"][0, 0]):
        msgs.append("a pooled z of 0 does not set F1")
    return not msgs, "; ".join(msgs) or "lower dd first among ties; tied beyond 1; pooled z 0 sets F1"


def set_identity(ctx):
    M = _mods()
    side = np.zeros((6, 8), dtype=np.int8)
    side[:] = 2
    side[0, :2] = 1
    side[1, :2] = 1                  # same sides as gene 0
    side[2, 3:6] = 1
    side[3, 0] = 1                   # one low line: no set
    side[4, :2] = 1
    side[4, 7] = 0                   # differs from gene 0 by a between line
    sets, gc = M.CP.lowcount_sets(side)
    msgs = []
    g0 = [s for s in sets if 0 in s.genes.tolist()]
    if len(g0) != 1 or sorted(g0[0].genes.tolist()) != [0, 1]:
        msgs.append(f"genes 0 and 1 share {len(g0)} set(s)")
    if gc[3] != -1:
        msgs.append("a gene with one low line has a set")
    if len(sets) != 3:
        msgs.append(f"{len(sets)} sets (3 expected)")
    return not msgs, "; ".join(msgs) or f"{len(sets)} sets; identical sides share one set; cset of each gene"


def random_sets_rule(ctx):
    M = _mods()
    side = np.full((4, 12), 2, dtype=np.int8)
    side[0, :3] = 1
    side[1, 5:9] = 1
    low, _gc = M.CP.lowcount_sets(side)
    rs = M.CP.random_sets(low, 12)
    msgs = []
    if len(rs) != M.CP.N_RANDOM:
        msgs.append(f"{len(rs)} random sets ({M.CP.N_RANDOM} expected)")
    for s in rs:
        if s.A.size < 2 or s.B.size < 2 or s.A.size + s.B.size != 12:
            msgs.append(f"random set sides {s.A.size}/{s.B.size}")
            break
    for s in rs:
        if np.isfinite(s.random_phi) and s.random_phi >= M.CP.RANDOM_PHI_MAX and s.random_draw < M.CP.RANDOM_DRAWS:
            msgs.append(f"draw {s.random_draw} kept with abs(phi) {s.random_phi:.3f}")
            break
    r0 = M.CP.random_sets([], 12)
    r3 = M.CP.random_sets(low, 3)
    if len(r0) != M.CP.N_RANDOM:
        msgs.append(f"S0 = 0 gives {len(r0)} random sets")
    if r3:
        msgs.append(f"L = 3 gives {len(r3)} random sets")
    return not msgs, "; ".join(msgs) or f"{len(rs)} sets, phi rule, S0 = 0 default sizes, L < 4 none"


def guard_rule(ctx):
    M = _mods()
    rng = _rng("guard", 8)
    T0 = np.array([3.0, 3.0])
    Tp = np.vstack([rng.normal(size=200), np.r_[np.full(150, 3.5), rng.normal(size=50)]])
    lp_pooled = np.array([-3.0, -3.0])
    own = M.CP._own_counts(T0, Tp, False)
    lp, lo, used = M.CP._guard(T0, Tp, lp_pooled, np.array([1e6, 1e6]), False, own)
    msgs = []
    if not bool(used[1]) or abs(float(lp[1]) - float(lo[1])) > 1e-12:
        msgs.append(f"target 1: own_used {bool(used[1])}, log10_p {float(lp[1]):.3f}, own {float(lo[1]):.3f}")
    lp2, _lo2, _u2 = M.CP._guard(T0, Tp, np.array([-9.0, -9.0]), np.array([15.0, 15.0]), False, own)
    if np.any(lp2 < -math.log10(15.0) - 1e-9):
        msgs.append(f"few arrangements: log10_p {lp2.tolist()} below -log10(15)")
    # padded rows (NaN arrangement values) give no numeric warning (spec 1.2)
    Tn = Tp.copy()
    Tn[0, :120] = np.nan
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            M.CP._own_counts(T0, Tn, True)
        except Warning as w:
            msgs.append(f"_own_counts warns: {w}")
    msgs += _guard_through_test_set(M)
    return not msgs, "; ".join(msgs) or ("own permutations above the pooled prediction: own p used; floor 1/n_arr; "
                                         "through _test_set (3 + 3 lines, one target with 2 + 3 used): log10_n_arr "
                                         "log10 C(6, 3) and log10 C(5, 2), log10_p >= -log10(n_arr_t), floor reached")


def _guard_through_test_set(M):
    """The guard of a toy baseline test run by _test_set (not a hand-given n_arr_t): 6 lines (3 low, 3 other), 400
    null targets and one target far beyond them; target 1 has one low line unused (2 + 3 used lines). log10_n_arr
    must be log10 C(n_low_used + n_other_used, n_low_used) and log10_p >= -log10 of it (few arrangements)."""
    rng = _rng("guard_set", 401, 6)
    G, L = 402, 6
    c = types.SimpleNamespace(L=L, G=G)
    c.B = rng.normal(size=(G, L))
    c.B[0] = [0.0, 0.1, 0.2, 9.0, 9.1, 9.2]                    # far beyond every null target: few-rule floor
    c.B[1] = [0.0, 0.1, np.nan, 9.0, 9.1, 9.2]
    c.side = np.full((G, L), 2, dtype=np.int8)
    A, B = np.array([0, 1, 2]), np.array([3, 4, 5])
    t = np.arange(G)
    real = {"baseline": np.ones(G, dtype=bool)}
    res, _sm, arr = M.CP._test_set(c, A, B, ("baseline",), {"baseline": t}, real, 5, lambda kind: 7)
    cols = res["baseline"]
    nl = np.asarray(cols["n_low_used"], dtype=np.int64)
    no = np.asarray(cols["n_other_used"], dtype=np.int64)
    exp = np.array([math.log10(math.comb(int(a) + int(b), int(a))) for a, b in zip(nl, no)])
    got = np.asarray(cols["log10_n_arr"], dtype=np.float64)
    msgs = []
    if not np.allclose(got, exp, rtol=0, atol=1e-9):
        bad = np.flatnonzero(~np.isclose(got, exp, rtol=0, atol=1e-9))
        msgs.append(f"_test_set log10_n_arr {got[bad[:3]].tolist()} vs log10 C(nl + no, nl) {exp[bad[:3]].tolist()}")
    lp = np.asarray(cols["log10_p"], dtype=np.float64)
    fin = np.isfinite(lp)
    if np.any(lp[fin] < -exp[fin] - 1e-9):
        msgs.append(f"_test_set log10_p below -log10(n_arr_t): {lp[fin][lp[fin] < -exp[fin] - 1e-9][:3].tolist()}")
    if not (abs(lp[0] + math.log10(20.0)) < 1e-9 and nl[1] == 2 and no[1] == 3):
        msgs.append(f"target 0: log10_p {lp[0]:.4f} (floor -log10(20) expected); target 1 lines {nl[1]}/{no[1]}")
    if not arr["exact"] or int(round(arr["n_arr"])) != 20:
        msgs.append(f"arrangements exact {arr['exact']}, n_arr {arr['n_arr']}")
    return msgs


def level_formulas(ctx):
    M = _mods()
    rng = _rng("level", 48)
    x = rng.normal(size=48)
    y = 0.5 * x + rng.normal(size=48)
    r, n = M.CP._masked_corr(x[None, :], y[None, :])
    rr = np.corrcoef(x, y)[0, 1]
    dof = 48 - 3 - 1
    T, _lp = M.CP._t_of_r(r, np.array([dof]))
    msgs = []
    if abs(r[0] - rr) > 1e-12 or int(n[0]) != 48:
        msgs.append(f"r {r[0]} vs {rr}")
    if abs(T[0] - rr * math.sqrt(dof / (1 - rr * rr))) > 1e-9:
        msgs.append("T differs from r sqrt(dof / (1 - r^2))")
    X = np.vstack([np.linspace(-1, 1, 42), np.linspace(1, -1, 42)])
    Y = X.copy()
    lp0, _k = M.CP.r_diff(X, Y, 0, 1, 0.1, 0.8, 40, 40, 0.3, 1.0)
    lp1, _k = M.CP.r_diff(X, Y, 0, 1, 0.8, 0.1, 40, 40, 0.3, 1.0)
    if lp0 != 0.0:
        msgs.append(f"abs(r) <= abs(r_swapped): log10_p_r_diff {lp0}")
    if not lp1 < math.log10(0.05):
        msgs.append(f"r 0.8, r_swapped 0.1, dof 40: log10_p_r_diff {lp1:.3f}")
    return not msgs, "; ".join(msgs) or f"r, n, T direct; r_diff 0 and {lp1:.2f}"


def flags_registry_part(ctx):
    M = _mods()
    reg = {k: e for k, e in M.flags.registry().items() if e.stage == CM}
    msgs = []
    for fid, e in reg.items():
        tpl = getattr(e, "template", "") or ""
        if len(tpl) > 300:
            msgs.append(f"{fid}: template of {len(tpl)} characters")
        if M.common.banned_hits(tpl) or M.common.banned_hits(getattr(e, "description", "") or ""):
            msgs.append(f"{fid}: banned word")
    with open(os.path.join(REPO, "docs", "flags", "comparisons.md"), encoding="utf-8") as fh:
        if fh.read() != M.flags.doc_markdown(CM):
            msgs.append("docs/flags/comparisons.md differs from flags.doc_markdown('comparisons')")
    v = {"n_low_target_low": np.array([3, 1, 2]), "n_low_used": np.array([4, 4, 2])}
    f12 = M.CP.flag_base_tests("", v)["base_test_target_low_share_gt"]
    thr = M.flags.threshold("base_test_target_low_share_gt", "share_max")
    if f12.tolist() != (v["n_low_target_low"] > thr * v["n_low_used"]).tolist():
        msgs.append("F12 differs from its recomputation")
    lp = M.CP.flag_level_pairs("", {"n": np.array([20, 4]), "r": np.array([0.8, 0.1]),
                                     "r_swapped": np.array([0.1, 0.5]), "log10_p_r_diff": np.array([-3.0, 0.0])})
    p_max = M.flags.threshold("level_pair_abs_r_gt_swapped_p_lt", "p_max")
    exp20 = [0.8 > 0.1 and -3.0 < math.log10(p_max), False]
    if lp["level_pair_abs_r_gt_swapped_p_lt"].tolist() != exp20:
        msgs.append("F20 differs from its recomputation")
    return not msgs, "; ".join(msgs) or f"{len(reg)} entries; doc equal; F12, F20 recomputed (ft_scan: test_contract)"


def legacy_imports(ctx):
    import importlib
    from tahoemap import schema
    landed = schema.landed_packages() if hasattr(schema, "landed_packages") else set()
    mods = [m for m in LEGACY_MODULES if not (m.startswith("tahoemap.direction") and "explorer-data" in landed)]
    bad = []
    for m in mods:
        try:
            importlib.import_module(m)
        except ImportError as e:
            bad.append(f"{m}: {e}")
    if "explorer-data" not in landed:
        for m, names in LEGACY_NAMES.items():
            mod = importlib.import_module(m)
            bad += [f"{m}.{n} missing" for n in names if not hasattr(mod, n)]
        importlib.import_module("tahoemap.tlib")
    note = "" if "explorer-data" not in landed else "; direction modules deleted by explorer-data"
    return not bad, "; ".join(bad) or f"{len(mods)} legacy modules import; their names resolve{note}"


# ============================================================================= output checks (the fixture run)
class Fix:
    """Keys of the planted entities (truth file through the key tables) and the main tables of one OUT."""

    def __init__(self, ctx):
        self.out, self.data, self.truth = ctx.out, ctx.data, ctx.truth
        g = pd.read_parquet(_p(self.out, f"{FX}/keys/genes.parquet"), columns=["col", "symbol"])
        self.sym = dict(zip(g["symbol"].astype(str), g["col"].astype(int)))
        ln = pd.read_parquet(_p(self.out, f"{FX}/keys/lines.parquet"), columns=["line", "cell_line_id"])
        self.cv = dict(zip(ln["cell_line_id"].astype(str), ln["line"].astype(int)))
        self.name2cv = {r["cell_name"]: r["cell_line_id"] for r in self.truth.get("lines", [])}
        self.info = _info(self.out)
        self.sets = pd.read_parquet(_p(self.out, f"{CM}/line_sets.parquet"))
        self.genes = pd.read_parquet(_p(self.out, f"{CM}/genes.parquet"))
        self.S0 = int(self.info["dims"]["S0"])

    def line_keys(self, names=None, cvcl=None):
        if cvcl is not None:
            return {self.cv[c] for c in cvcl if c in self.cv}
        return {self.cv[self.name2cv[n]] for n in names if n in self.name2cv and self.name2cv[n] in self.cv}

    def set_of(self, col):
        r = self.sets[(self.sets["set_kind"] == 0) & self.sets["genes"].map(lambda a: int(col) in set(a.tolist()))]
        return r.iloc[0] if len(r) else None


_FIX = {}


def _plant(F, name):
    """A planted record: truth plants.comparisons.<name> (tests/synth_plants/comparisons.py), else the generator's
    direction.<name> record; keys source, lines, partners, targets."""
    p = (F.truth.get("plants", {}) or {}).get("comparisons", {}).get(name)
    if p:
        return {"source": p["gene"], "lines": p.get("lines", []), "partners": p.get("partners", []),
                "targets": p.get("targets", [])}
    return F.truth.get("direction", {}).get(name)


def _fix(ctx):
    if ctx.out not in _FIX:
        _FIX.clear()
        _FIX[ctx.out] = Fix(ctx)
    return _FIX[ctx.out]


def _lc():
    return math.log10(_mods().schema.param("Q_CUT"))


def _targets(F, kind):
    """(cset, target, role) of the target rule of 2.7 recounted from line_sets, relations and the control draw."""
    return pd.read_parquet(_p(F.out, f"{CM}/set_tests_{kind}.parquet"), columns=["cset", "target", "target_role"])


def row_counts(ctx):
    F = _fix(ctx)
    M = _mods()
    d = F.info["dims"]
    G, D, L, K = d["G"], d["D"], d["L"], d["K"]
    msgs = []
    if len(F.sets) != F.S0 + d["n_random"]:
        msgs.append(f"line_sets {len(F.sets)} rows, S0 + random {F.S0 + d['n_random']}")
    rels = M.common.read_rows(F.out, M.CP.INPUTS["relations"], columns=["col_a", "col_b"])
    a, b = rels["col_a"].to_numpy(np.int64), rels["col_b"].to_numpy(np.int64)
    pairs = {(int(x), int(y)) for x, y in zip(a, b) if x != y} | {(int(y), int(x)) for x, y in zip(a, b) if x != y}
    adj = {}
    for x, y in pairs:
        adj.setdefault(x, set()).add(y)
    lp = pd.read_parquet(_p(F.out, f"{CM}/level_pairs.parquet"), columns=["col_x", "col_y"])
    if len(lp) != len(pairs) or len(lp) != d["R2"]:
        msgs.append(f"level_pairs {len(lp)} rows, relations pairs x 2 = {len(pairs)}, dims R2 {d['R2']}")
    for rel, shape in ((f"{CM}/slots/selected_dd.npy", (G, K)), (f"{CM}/slots/resp_z.npy", (G, K, L)),
                       (f"{CM}/level_dd/r.npy", (G, D)), (f"{CM}/set_tests_cells/T.npy", (len(F.sets), D)),
                       (f"{CM}/set_tests_selectivity/T.npy", (len(F.sets), D))):
        sh = np.load(_p(F.out, rel), mmap_mode="r").shape
        if tuple(sh) != shape:
            msgs.append(f"{rel} shape {sh}, {shape} expected")
    for kind, dk in (("response", "R_resp"), ("baseline", "R_base")):
        t = _targets(F, kind)
        if len(t) != d[dk]:
            msgs.append(f"set_tests_{kind} {len(t)} rows, dims {d[dk]}")
        low = t[t["target_role"].isin([0, 1])]
        part = 0
        for s in F.sets[F.sets["set_kind"] == 0].itertuples():
            gs = set(np.asarray(s.genes).tolist())
            p = set()
            for g in gs:
                p |= adj.get(g, set())
            part += len(p | gs)
        if len(low) != part:
            msgs.append(f"{kind}: {len(low)} low-count rows, {part} from the target rule")
        rnd = t[t["target_role"] == 3]
        if len(rnd) != d["n_random"] * G:
            msgs.append(f"{kind}: {len(rnd)} random rows, {d['n_random'] * G} expected")
    return not msgs, "; ".join(msgs) or (f"line_sets {len(F.sets)}, level_pairs {len(lp):,}, response rows "
                                         f"{d['R_resp']:,}, arrays G x K x L, G x D, S x D; dims equal")


def every_test_written(ctx):
    F = _fix(ctx)
    msgs = []
    for kind in ("response", "baseline"):
        t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_{kind}.parquet"),
                            columns=["cset", "target", "n_low_used", "n_other_used", "T"])
        few = (t["n_low_used"] < 2) | (t["n_other_used"] < 2)
        if t.loc[few, "T"].notna().any():
            msgs.append(f"{kind}: {int(t.loc[few, 'T'].notna().sum())} rows with < 2 lines on a side have a T")
        dup = t.duplicated(["cset", "target"]).sum()
        if dup:
            msgs.append(f"{kind}: {dup} duplicated (cset, target)")
        nan_other = int((t["T"].isna() & ~few).sum())
        cnt = F.info["nan_counts"].get(f"{CM}/set_tests_{kind}.parquet", {}).get("T")
        if nan_other and cnt is None:
            msgs.append(f"{kind}: {nan_other} NaN T with lines on both sides and no nan_counts entry")
    for kind in ("cells", "selectivity"):
        T = np.load(_p(F.out, f"{CM}/set_tests_{kind}/T.npy"))
        nl = np.load(_p(F.out, f"{CM}/set_tests_{kind}/n_low_used.npy"))
        no = np.load(_p(F.out, f"{CM}/set_tests_{kind}/n_other_used.npy"))
        if np.isfinite(T[(nl < 2) | (no < 2)]).any():
            msgs.append(f"{kind}: a T with < 2 lines on a side")
    return not msgs, "; ".join(msgs) or "every (set, target) one row; every (set, dd) one cell; NaN T only as counted"


def families(ctx):
    F = _fix(ctx)
    M = _mods()
    msgs = []
    for kind in ("response", "baseline"):
        t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_{kind}.parquet"))
        for fam, roles in (("lowcount", (0, 1)), ("control", (2,)), ("random", (3,))):
            m = t["target_role"].isin(roles).to_numpy()
            for pc, qc in (("log10_p", "log10_q"),) + ((("log10_p_uncorrected", "log10_q_uncorrected"),)
                                                       if "log10_q_uncorrected" in t.columns else ()):
                q = M.common.bh_log10(t.loc[m, pc].to_numpy(np.float64))
                if not _f32eq(q.astype(np.float32), t.loc[m, qc].to_numpy(np.float32)):
                    msgs.append(f"{kind} {fam} {qc} differs from bh_log10")
        cls = np.where(t["target_role"].isin([0, 1]), 0, t["target_role"].to_numpy())
        for (cs, _c), sub in t.groupby([t["cset"], cls]):
            q = M.common.bh_log10(sub["log10_p"].to_numpy(np.float64))
            if not _f32eq(q.astype(np.float32), sub["log10_q_set"].to_numpy(np.float32)):
                msgs.append(f"{kind} cset {cs} log10_q_set differs")
                break
    lp = pd.read_parquet(_p(F.out, f"{CM}/level_pairs.parquet"), columns=["log10_p", "log10_q"])
    if not _f32eq(M.common.bh_log10(lp["log10_p"].to_numpy(np.float64)).astype(np.float32), lp["log10_q"]):
        msgs.append("level_pairs log10_q differs")
    for kind in ("cells", "selectivity"):
        p = np.load(_p(F.out, f"{CM}/set_tests_{kind}/log10_p.npy"))
        q = np.load(_p(F.out, f"{CM}/set_tests_{kind}/log10_q.npy"))
        for rows in (slice(0, F.S0), slice(F.S0, None)):
            ref = M.common.bh_log10(p[rows].astype(np.float64).ravel()).astype(np.float32).reshape(p[rows].shape)
            if not _f32eq(ref, q[rows]):
                msgs.append(f"{kind} rows {rows} log10_q differs")
    p = np.load(_p(F.out, f"{CM}/level_dd/log10_p.npy"))
    q = np.load(_p(F.out, f"{CM}/level_dd/log10_q.npy"))
    if not _f32eq(M.common.bh_log10(p.astype(np.float64).ravel()).astype(np.float32).reshape(p.shape), q):
        msgs.append("level_dd log10_q differs")
    qd = np.load(_p(F.out, f"{CM}/level_dd/log10_q_dd.npy"))
    for d in range(0, p.shape[1], max(1, p.shape[1] // 20)):
        if not _f32eq(M.common.bh_log10(p[:, d].astype(np.float64)).astype(np.float32), qd[:, d]):
            msgs.append(f"level_dd log10_q_dd column {d} differs")
            break
    return not msgs, "; ".join(msgs[:6]) or "every family's q (and twin q, q_set) equals common.bh_log10 (float32)"


def planted_lowcount_set(ctx):
    F = _fix(ctx)
    gc = _plant(F, "gluco_coactivator_null")
    if not gc:
        return "skip", "the truth file has no direction.gluco_coactivator_null plant"
    src = F.sym[gc["source"]]
    lines = F.line_keys(names=gc["lines"])
    row = F.set_of(src)
    if row is None:
        return False, f"no low-count set lists {gc['source']}"
    low = set(np.asarray(row["lines_low"]).tolist())
    if not lines <= low:
        return False, f"set {int(row['cset'])}: truth lines {sorted(lines - low)} not on the low side"
    t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_response.parquet"), filters=[("cset", "==", int(row["cset"]))])
    parts = {F.sym[p] for p in gc["partners"] if p in F.sym}
    rr = t[t["target"].isin(parts)]
    ok = int(((rr["D"] > 0) & (rr["log10_q"] < _lc())).sum())
    return ok * 2 >= len(parts) and len(rr) == len(parts), \
        f"set {int(row['cset'])}: {len(lines)} truth lines low; {ok} of {len(parts)} partner rows D > 0 and q < Q_CUT"


def planted_absent_sets(ctx):
    F = _fix(ctx)
    msgs, done = [], []
    for grp, gene in (("mtap_null", "MTAP"), ("gsdme_silenced", "GSDME"), ("casp1_absent", "CASP1")):
        ids = F.truth.get("group_ids", {}).get(grp)
        if ids is None or gene not in F.sym:
            msgs.append(f"{grp}: not in the truth file or {gene} not a key")
            continue
        lines = F.line_keys(cvcl=ids)
        row = F.set_of(F.sym[gene])
        if row is None:
            msgs.append(f"{gene}: no low-count set")
            continue
        low = set(np.asarray(row["lines_low"]).tolist())
        if not lines <= low:
            msgs.append(f"{gene}: lines {sorted(lines - low)} not low")
        done.append(f"{gene} set {int(row['cset'])} ({len(lines)} lines)")
    return not msgs, "; ".join(msgs) or "; ".join(done)


def planted_level_pairs(ctx):
    F = _fix(ctx)
    nf = _plant(F, "nfe2l2_level")
    if not nf:
        return "skip", "the truth file has no direction.nfe2l2_level plant"
    x = F.sym[nf["source"]]
    ys = {F.sym[s] for s in nf["targets"] if s in F.sym}
    P = pd.read_parquet(_p(F.out, f"{CM}/level_pairs.parquet"), filters=[("col_x", "==", x)])
    pp = P[P["col_y"].isin(ys)]
    # the fixture rule (request comparisons--5): at L = 18 the planted rows have dof 10-13 and cannot reach the BH
    # cut of the whole pairs family; the q count is reported, the q rule belongs to a real-width run
    good = pp[(pp["r"] > 0) & (pp["log10_p_uncalibrated"] < math.log10(0.001))]
    sw = int((good["r_swapped"].abs() < good["r"].abs()).sum())
    npos = int((pp["r"] > 0).sum())
    nq = int(((pp["r"] > 0) & (pp["log10_q"] < _lc())).sum())
    det = (f"{len(pp)} rows (NFE2L2, truth target); r > 0 in {npos}; r > 0 and log10_p_uncalibrated < -3 in "
           f"{len(good)} (half: {(len(ys) + 1) // 2}); abs(r_swapped) < abs(r) in {sw} of them; r > 0 and q < Q_CUT "
           f"in {nq} (level family BH cut log10 p "
           f"{F.info['families'].get('level_pairs', {}).get('pairs', {}).get('log10_p_cut'):.3f}; dof "
           f"{int(pp['dof'].min()) if len(pp) else 0}-{int(pp['dof'].max()) if len(pp) else 0})")
    return len(good) * 2 >= len(ys) and sw == len(good), det


def random_controls(ctx):
    F = _fix(ctx)
    with open(_p(F.out, f"{CM}/controls.json"), encoding="utf-8") as fh:
        c = json.load(fh)
    msgs, det = [], []
    for kind, rec in c.get("random_sets", {}).items():
        # the rate of controls.json is at the BH cut of the low-count family it estimates false tests for
        cut = F.info["families"].get(f"set_tests_{kind}", {}).get("lowcount", {}).get("log10_p_cut")
        if cut is None or not rec.get("tests"):
            det.append(f"{kind}: no cut")
            continue
        lim = 2 * 10 ** cut + 3 / rec["tests"]
        det.append(f"{kind} {rec['rate_per_test']:.2e} (limit {lim:.2e})")
        if rec["rate_per_test"] > lim:
            msgs.append(f"{kind}: rate {rec['rate_per_test']:.3e} above {lim:.3e}")
    lv = F.info["level"]
    cut = F.info["families"]["level_pairs"]["pairs"]["log10_p_cut"]
    lim = 2 * lv["rows"] * 10 ** cut + 3
    det.append(f"level control rows {lv['control_rows_at_cut']} (limit {lim:.1f})")
    if lv["control_rows_at_cut"] > lim:
        msgs.append(f"level control rows {lv['control_rows_at_cut']} above {lim:.1f}")
    return not msgs, "; ".join(msgs + det)


def twins_present(ctx):
    F = _fix(ctx)
    M = _mods()
    msgs = []
    for spec in M.schema.specs_for_stage(CM):
        for cl in spec.columns:
            tw = getattr(cl, "twin_of", None)
            if not tw:
                continue
            if spec.kind == "npy" and not os.path.exists(_p(F.out, spec.path)):
                msgs.append(f"{spec.path} missing")
    t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_response.parquet"), columns=["D", "D_uncorrected", "T",
                                                                                "T_unscaled", "cset"])
    ak = np.load(_p(F.out, f"{CM}/slots/adj_kind.npy"))
    if (ak != 0).any() and not (np.abs(t["D"] - t["D_uncorrected"]) > 1e-6).any():
        msgs.append("D_uncorrected equals D everywhere though slots are corrected")
    lam = F.sets["response_lambda"].to_numpy(np.float64)
    big = np.flatnonzero(lam > 1)
    if big.size:
        sub = t[t["cset"].isin(big)]
        if not (np.abs(sub["T"] - sub["T_unscaled"]) > 1e-6).any():
            msgs.append("T_unscaled equals T in the sets with lambda > 1")
        note = f"{big.size} sets with lambda > 1"
    else:
        note = "no set with lambda > 1 (T_unscaled part not exercised)"
    return not msgs, "; ".join(msgs) or f"twin units present; D_uncorrected differs; {note}"


def no_interpretation_columns(ctx):
    F = _fix(ctx)
    M = _mods()
    msgs = []
    for root, _d, files in os.walk(_p(F.out, CM)):
        for f in files:
            p = os.path.join(root, f)
            if f.endswith(".parquet"):
                import pyarrow.parquet as pq
                for name in pq.ParquetFile(p).schema_arrow.names:
                    if INTERP_NAMES.match(name):
                        msgs.append(f"{f}: column {name}")
            elif f.endswith(".json"):
                with open(p, encoding="utf-8") as fh:
                    obj = json.load(fh)
                stack = [obj]
                while stack:
                    o = stack.pop()
                    if isinstance(o, dict):
                        for k, v in o.items():
                            if INTERP_NAMES.match(str(k)):
                                msgs.append(f"{f}: key {k}")
                            stack.append(v)
                    elif isinstance(o, list):
                        stack.extend(o)
    texts = {"README": open(_p(F.out, f"{CM}/README.md"), encoding="utf-8").read(),
             "docs/comparisons.md": open(os.path.join(REPO, "docs", "comparisons.md"), encoding="utf-8").read(),
             "schema part": open(os.path.join(REPO, "tahoemap", "schema_parts", "comparisons.py"),
                                 encoding="utf-8").read()}
    for k, v in texts.items():
        if M.common.banned_hits(v):
            msgs.append(f"{k}: {M.common.banned_hits(v)[:3]}")
        if "->" in v or "\u2192" in v:
            msgs.append(f"{k}: an arrow")
    return not msgs, "; ".join(msgs[:6]) or "no interpretation column or key; README, docs, FileSpecs free of A5"


def view_rows(ctx):
    F = _fix(ctx)
    from tahoemap import comparisons_view as V
    msgs = []
    gc = (_plant(F, "gluco_coactivator_null") or {}).get("source")
    genes = [F.sym[x] for x in (gc, "NFE2L2") if x in F.sym]
    for col in genes:
        lines = V.dossier_section(F.out, "gene", col, 20)
        heads = [ln for ln in lines if not ln.startswith(("  ", "Flags: "))]
        for h in heads:
            if not re.search(r"(all [\d,]+|[\d,]+ of [\d,]+)", h):
                msgs.append(f"gene {col}: heading without k of N: {h[:80]}")
        g = F.genes[F.genes["col"] == col].iloc[0]
        df, N = V.gene_rows(F.out, col, "response", "target", None)
        nlow = int(df["target_role"].isin([0, 1]).sum()) if len(df) else 0
        fin = int((df["target_role"].isin([0, 1]) & df["T"].notna()).sum()) if len(df) else 0
        if fin != int(g["response_n_tests_as_target"]):
            msgs.append(f"gene {col}: {fin} finite low-count target rows, genes.parquet "
                        f"{int(g['response_n_tests_as_target'])}")
        q = df["log10_q"].to_numpy(np.float64)
        qq = np.where(np.isnan(q), np.inf, q)
        if len(qq) and np.any(np.diff(qq) < 0):
            msgs.append(f"gene {col}: rows not in log10_q order")
        for ln in lines:
            if M_banned(ln):
                msgs.append(f"banned text: {ln[:80]}")
        del nlow
    msgs += _capped_name_file(V, F)
    dd = 0
    lines = V.dossier_section(F.out, "dd", dd, 20)
    if not lines or "of" not in lines[0] and "all" not in lines[0]:
        msgs.append("dd block without k of N")
    lines = V.dossier_section(F.out, "line", 0, 20)
    nl = int(pd.read_parquet(_p(F.out, f"{CM}/lines.parquet")).iloc[0]["n_sets_low"])
    first = lines[0] if lines else ""
    m = re.search(r"(?:([\d,]+) of ([\d,]+)|all ([\d,]+))", first)
    n_tot = int((m.group(2) or m.group(3)).replace(",", "")) if m else -1
    if n_tot != nl:
        msgs.append(f"line 0: first block N {n_tot}, lines.parquet n_sets_low {nl}")
    return not msgs, "; ".join(msgs[:6]) or f"{len(genes)} genes, dd 0, line 0: k of N, order, counts equal"


def _capped_name_file(V, F):
    """A4: every capped list ('k of N' with k < N) names the file with the full list ('(all: <path>)'); the set
    heading of a set with more than 5 genes included."""
    msgs = []
    big = F.sets[F.sets["n_genes"] > 5]
    cols = [int(np.asarray(big.iloc[0]["genes"])[0])] if len(big) else []
    for col in cols + [int(F.genes["col"].iloc[0])]:
        for ln in V.dossier_section(F.out, "gene", col, 3):
            for m in re.finditer(r"(\d[\d,]*) of (\d[\d,]*)(.{0,8})", ln):
                if int(m.group(1).replace(",", "")) < int(m.group(2).replace(",", "")) \
                        and not m.group(3).startswith(" (all: "):
                    msgs.append(f"gene {col}: capped list without its file: {ln.strip()[:100]}")
                    break
    if not len(big):
        msgs.append("no set with more than 5 genes in this run (capped gene list not exercised)")
    return msgs[:3]


def view_blocks(ctx):
    """Request vault--3 (b): comparisons_view.dossier_sections of blocks of 256 genes (one read of each file per
    block) equals dossier_section of each key, for every gene of the fixture; for every drug-dose and every line the
    same; the per-run index of the test tables lists every row once."""
    import pyarrow.parquet as pq
    F = _fix(ctx)
    from tahoemap import comparisons_view as V
    msgs = []
    cols = sorted(F.genes["col"].astype(int).tolist())
    t0 = time.time()
    blk = {}
    for i in range(0, len(cols), 256):
        blk.update(V.dossier_sections(F.out, "gene", cols[i:i + 256], 20))
    t1 = time.time()
    n_bad = sum(1 for c in cols if V.dossier_section(F.out, "gene", c, 20) != blk.get(c))
    t2 = time.time()
    if n_bad:
        msgs.append(f"{n_bad} of {len(cols)} genes: block text differs from the single-key text")
    D, L = F.info["dims"]["D"], F.info["dims"]["L"]
    for ent, ks in (("dd", list(range(D))), ("line", list(range(L)))):
        b = V.dossier_sections(F.out, ent, ks, 20)
        nb = sum(1 for k in ks if V.dossier_section(F.out, ent, k, 20) != b.get(k))
        if nb:
            msgs.append(f"{ent}: {nb} of {len(ks)} keys differ")
    for kind in ("response", "baseline"):
        idx = V._test_index(F.out, kind)
        n = int(pq.ParquetFile(_p(F.out, f"{CM}/set_tests_{kind}.parquet")).metadata.num_rows)
        if sorted(idx.tgt_pos.tolist()) != list(range(n)):
            msgs.append(f"{kind}: the target index does not list every row once")
    return not msgs, "; ".join(msgs[:4]) or (f"{len(cols)} genes in {-(-len(cols) // 256)} blocks equal to the "
                                              f"single-key texts ({t1 - t0:.1f} s blocks, {t2 - t1:.1f} s single), "
                                              f"{D} drug-doses, {L} lines")


def view_flags_twins(ctx):
    """Request vault--3 (a), (c): each shown C row whose test key (row position, or (cset, dd), (col, dd), dd) has
    comparisons registry flags set is followed by the line 'Flags: <ids>' with exactly those ids (read here from the
    masks with flags.read_set), the row line holds no flag text, and each corrected value of a row is followed by its
    stored twins in parentheses."""
    import pyarrow.parquet as pq
    F = _fix(ctx)
    M = _mods()
    from tahoemap import comparisons_view as V
    reg = M.flags.registry()
    at = {}
    for fid in sorted(reg):
        e = reg[fid]
        if e.stage != CM:
            continue
        kc = tuple(M.flags.key_columns(e.level))
        df = M.flags.read_set(F.out, fid)
        for t in zip(*[df[c].astype(np.int64).tolist() for c in kc]):
            at.setdefault((kc, t), set()).add(fid)
    msgs, n_rows, n_flag_lines = [], 0, 0
    cols = sorted(F.genes["col"].astype(int).tolist())
    blocks = {}
    for i in range(0, len(cols), 256):
        blocks.update(V.dossier_sections(F.out, "gene", cols[i:i + 256], 20))
    ids_all = set(reg)
    for c, lines in blocks.items():
        for j, ln in enumerate(lines):
            if not ln.startswith("  "):
                continue
            n_rows += 1
            if any(fid in ln for fid in ids_all):
                msgs.append(f"gene {c}: a flag id in a row line: {ln[:80]}")
            if ln.startswith("  set ") and " | D " in ln and " | T " in ln:
                if "T " in ln and "(unscaled " not in ln.split(" | T ")[1].split(" | ")[0]:
                    msgs.append(f"gene {c}: T without its twins: {ln[:120]}")
            if ln.startswith("  level of ") and "with response of" in ln and "(unadjusted " not in ln:
                msgs.append(f"gene {c}: level-pair r without its twins: {ln[:120]}")
    # the ids of the shown test rows against the masks: the rows read with their positions
    for kind, ax in (("response", "cmp_resp_test"), ("baseline", "cmp_base_test"), ("level_pairs", "cmp_level_pair")):
        rel = V.ROW_FILES[kind]
        n = int(pq.ParquetFile(_p(F.out, rel)).metadata.num_rows)
        pos = np.arange(0, n, max(1, n // 400))
        df = V._read_at(F.out, rel, pos, V.ROW_COLS[kind])
        got = V._row_flag_ids(F.out, kind, df)
        for p_, g in zip(df["_pos"].tolist(), got):
            want = at.get(((ax,), (int(p_),)), set())
            if g != want:
                msgs.append(f"{kind} row {p_}: ids {sorted(g)}, the masks {sorted(want)}")
        n_flag_lines += sum(1 for g in got if g)
    shown = sum(1 for lines in blocks.values() for ln in lines if ln.startswith("Flags: "))
    D = F.info["dims"]["D"]
    for dd in range(min(D, 40)):
        for kind in ("cells", "selectivity", "level_dd"):
            df, _N = V.dd_rows(F.out, dd, kind, 20)
            got = V._row_flag_ids(F.out, kind, df)
            for r, g in zip(df.to_dict("records"), got):
                want = set()
                for lv in V.ROW_LEVELS[kind]:
                    want |= at.get((lv, tuple(int(r[c]) for c in lv)), set())
                if g != want:
                    msgs.append(f"{kind} dd {dd}: ids {sorted(g)}, the masks {sorted(want)}")
    if not shown:
        msgs.append("no Flags: line in any gene section of the fixture")
    return not msgs, "; ".join(msgs[:5]) or (f"{n_rows} row lines without flag text, twins in parentheses; "
                                              f"{shown} Flags: lines in the gene sections; sampled test rows with "
                                              f"ids {n_flag_lines}, every id equal to the masks")


def M_banned(text):
    return bool(_mods().common.banned_hits(text)) or "->" in text or "\u2192" in text


def output_relations(ctx):
    F = _fix(ctx)
    msgs = []
    low = F.sets[F.sets["set_kind"] == 0]
    in_sets = set()
    for a in low["genes"]:
        in_sets |= set(np.asarray(a).tolist())
    has = set(F.genes.loc[F.genes["cset"] >= 0, "col"].astype(int))
    if has != in_sets:
        msgs.append(f"genes.cset >= 0 for {len(has)} genes, {len(in_sets)} in sets")
    if int(low["n_genes"].sum()) != F.info["sets"]["genes_defining"]:
        msgs.append("sum n_genes differs from info sets.genes_defining")
    L = F.info["dims"]["L"]
    if not (F.sets["n_low"] + F.sets["n_other"] + F.sets["n_between"] == L).all():
        msgs.append("n_low + n_other + n_between != L")
    ex = F.sets["exact"].to_numpy(bool)
    np_ = F.sets["n_perms"].to_numpy(np.int64)
    na = F.sets["n_arrangements"].to_numpy(np.float64)
    from tahoemap import comparisons as CP
    if not (np.all(np_[ex] == na[ex] - 1) and np.all(np_[~ex] == CP.PERMS)):
        msgs.append("n_perms rule")
    t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_response.parquet"), columns=["cset", "target_role", "T"])
    real = t[t["target_role"].isin([0, 1, 3]) & t["T"].notna()].groupby("cset").size()
    nt = F.sets.set_index("cset")["response_n_tests"]
    if not all(int(nt.get(cs, 0)) == int(real.get(cs, 0)) for cs in F.sets["cset"]):
        msgs.append("response_n_tests differs from the rows with finite T")
    if int(F.genes["response_n_tests_as_target"].sum()) != int((t["target_role"].isin([0, 1]) & t["T"].notna()).sum()):
        msgs.append("sum response_n_tests_as_target differs")
    lp = pd.read_parquet(_p(F.out, f"{CM}/level_pairs.parquet"), columns=["col_x", "col_y", "r", "r_swapped", "n",
                                                                          "dof"])
    rr = lp.set_index(["col_x", "col_y"])["r"]
    sw = rr.reindex(list(zip(lp["col_y"], lp["col_x"]))).to_numpy(np.float32)
    if not _f32eq(sw, lp["r_swapped"]):
        msgs.append("r_swapped differs from r of the swapped row")
    k_cov = F.info["level"]["k_cov"]
    ok = lp["n"] - k_cov - 1 == lp["dof"]
    if not ok.all():
        msgs.append(f"dof != n - k_cov - 1 in {int((~ok).sum())} rows")
    sel = np.load(_p(F.out, f"{CM}/slots/selected_dd.npy"))
    dds = pd.read_parquet(_p(F.out, f"{CM}/drugdoses.parquet"), columns=["n_genes_selecting"])
    if int(dds["n_genes_selecting"].sum()) != int((sel >= 0).sum()):
        msgs.append("n_genes_selecting sum differs")
    return not msgs, "; ".join(msgs) or "8.2 item 4 relations hold"


def correction_kinds(ctx):
    F = _fix(ctx)
    z = np.load(_p(F.out, f"{CM}/slots/resp_z.npy")).astype(np.float64)
    adj = np.load(_p(F.out, f"{CM}/slots/resp_adj.npy")).astype(np.float64)
    s = np.load(_p(F.out, f"{CM}/slots/resp_s.npy")).astype(np.float64)
    b = np.load(_p(F.out, f"{CM}/slots/adj_b.npy")).astype(np.float64)
    ak = np.load(_p(F.out, f"{CM}/slots/adj_kind.npy"))
    with np.errstate(invalid="ignore"):
        exp = np.where(np.isfinite(s), z - b[..., None] * (s - 1.0), z)
    m = np.isfinite(adj) & np.isfinite(exp)
    err = np.abs(adj[m] - exp[m])
    tol = 1e-5 * np.maximum(1.0, np.abs(exp[m]))
    kinds = {int(k): int((ak == k).sum()) for k in (0, 1, 2)}
    return bool(np.all(err <= tol)), f"resp_adj = resp_z - adj_b (resp_s - 1) on {int(m.sum()):,} values; kinds {kinds}"


def slot_shares(ctx):
    """The slot z rows of set_tests_response_slots/z.npy: one row per response row, n_slots = finite slots, k_best
    the slot of the largest z^2 among the slots of the row's sign, z_best its z."""
    F = _fix(ctx)
    z = np.load(_p(F.out, f"{CM}/set_tests_response_slots/z.npy")).astype(np.float64)
    t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_response.parquet"),
                        columns=["n_slots", "k_best", "z_best", "z2_signed_sum"])
    msgs = []
    if z.shape[0] != len(t):
        return False, f"z.npy {z.shape[0]} rows, set_tests_response {len(t)}"
    nf = np.isfinite(z).sum(axis=1)
    if not np.array_equal(nf, t["n_slots"].to_numpy(np.int64)):
        msgs.append(f"n_slots differs in {int((nf != t['n_slots']).sum())} rows")
    zz = np.where(np.isfinite(z), z, 0.0)
    ssum = (zz * np.abs(zz)).sum(axis=1)
    if not np.allclose(ssum, t["z2_signed_sum"].to_numpy(np.float64), rtol=1e-4, atol=1e-4, equal_nan=True):
        msgs.append("z2_signed_sum differs from the sum of z abs(z)")
    kb = t["k_best"].to_numpy(np.int64)
    has = kb >= 0
    zb = z[np.flatnonzero(has), kb[has]]
    if not _f32eq(zb, t.loc[has, "z_best"]):
        msgs.append("z_best differs from z at k_best")
    return not msgs, "; ".join(msgs) or f"{len(t):,} rows: n_slots, z2_signed_sum, z_best recomputed from z.npy"


def n_arr_rows(ctx):
    """log10_n_arr of every row of the four kinds = log10 C(n_low_used + n_other_used, n_low_used) (capped at
    ARR_CAP; 2.6 step 7), and no guarded log10_p below -log10 of it where the arrangements are few."""
    F = _fix(ctx)
    from tahoemap import comparisons as CP
    msgs, det = [], []
    cap = math.log10(CP.ARR_CAP)

    def expected(nl, no):
        nl, no = np.asarray(nl, dtype=np.int64).ravel(), np.asarray(no, dtype=np.int64).ravel()
        tab = {}
        out = np.empty(nl.size)
        for i, (a, b) in enumerate(zip(nl.tolist(), no.tolist())):
            if (a, b) not in tab:
                tab[(a, b)] = min(math.log10(math.comb(a + b, a)), cap) if a >= 0 and b >= 0 else np.nan
            out[i] = tab[(a, b)]
        return out
    for kind in ("response", "baseline", "cells", "selectivity"):
        if kind in ("response", "baseline"):
            t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_{kind}.parquet"),
                                columns=["n_low_used", "n_other_used", "log10_n_arr", "log10_p"])
            nl, no, got, lp = (t[c].to_numpy() for c in ("n_low_used", "n_other_used", "log10_n_arr", "log10_p"))
        else:
            nl, no, got, lp = (np.load(_p(F.out, f"{CM}/set_tests_{kind}/{u}.npy")).ravel()
                               for u in ("n_low_used", "n_other_used", "log10_n_arr", "log10_p"))
        exp = expected(nl, no).astype(np.float32)
        got = np.asarray(got, dtype=np.float32)
        bad = ~((np.abs(got - exp) <= 1e-6 * np.maximum(1.0, np.abs(exp))) | (np.isnan(got) & np.isnan(exp)))
        if bad.any():
            i = int(np.flatnonzero(bad)[0])
            msgs.append(f"{kind}: {int(bad.sum()):,} of {bad.size:,} rows differ (row {i}: n_low_used {int(nl[i])}, "
                        f"n_other_used {int(no[i])}, log10_n_arr {got[i]:.4f}, expected {exp[i]:.4f})")
        lp = np.asarray(lp, dtype=np.float64)
        few = np.isfinite(lp) & (exp < math.log10(CP.FEW_ARRANGEMENTS))
        below = few & (lp < -exp.astype(np.float64) - 1e-5)
        if below.any():
            msgs.append(f"{kind}: {int(below.sum()):,} rows with few arrangements have log10_p below -log10_n_arr")
        det.append(f"{kind} {bad.size:,}")
    return not msgs, "; ".join(msgs) or ("log10_n_arr = log10 C(n_low_used + n_other_used, n_low_used) and the "
                                         "few-arrangement floor hold on every row: " + ", ".join(det))


def ref_ratio_used_lines(ctx):
    """ref_ratio_best recomputed from slots/resp_s.npy at k_best over the target's used lines (line_used) of each
    side of the set (2.7)."""
    F = _fix(ctx)
    s_arr = np.load(_p(F.out, f"{CM}/slots/resp_s.npy")).astype(np.float64)
    used = np.load(_p(F.out, f"{CM}/gene_line/line_used.npy")).astype(bool)
    t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_response.parquet"),
                        columns=["cset", "target", "k_best", "ref_ratio_best"])
    sets = F.sets.set_index("cset")
    n_bad, n_rows, first = 0, 0, ""
    for cs, sub in t[t["k_best"] >= 0].groupby("cset"):
        A = np.asarray(sets.loc[cs, "lines_low"], dtype=np.int64)
        B = np.asarray(sets.loc[cs, "lines_other"], dtype=np.int64)
        tg = sub["target"].to_numpy(np.int64)
        kb = sub["k_best"].to_numpy(np.int64)
        sv = s_arr[tg, kb]                                 # rows x L
        fa = np.isfinite(sv[:, A]) & used[tg][:, A]
        fb = np.isfinite(sv[:, B]) & used[tg][:, B]
        with np.errstate(invalid="ignore", divide="ignore"):
            ma = np.where(fa, sv[:, A], 0.0).sum(axis=1) / fa.sum(axis=1)
            mb = np.where(fb, sv[:, B], 0.0).sum(axis=1) / fb.sum(axis=1)
            exp = np.where(fa.any(axis=1) & fb.any(axis=1) & (mb != 0), ma / mb, np.nan)
        got = sub["ref_ratio_best"].to_numpy(np.float64)
        bad = ~((np.abs(got - exp) <= 1e-5 * np.maximum(1.0, np.abs(exp))) | (np.isnan(got) & np.isnan(exp)))
        n_bad += int(bad.sum())
        n_rows += len(sub)
        if bad.any() and not first:
            i = int(np.flatnonzero(bad)[0])
            first = f" (cset {cs}, target {int(tg[i])}: {got[i]:.4f}, used lines {exp[i]:.4f})"
    return n_bad == 0, f"{n_bad:,} of {n_rows:,} rows with k_best >= 0 differ{first}" if n_bad else \
        f"{n_rows:,} rows with k_best >= 0: ref_ratio_best equals the ratio over the target's used lines"


def test_groups_api(ctx):
    F = _fix(ctx)
    from tahoemap import comparisons as CP
    ex = F.sets[(F.sets["set_kind"] == 0) & F.sets["exact"]]
    if not len(ex):
        return "skip", "no low-count set with exact enumeration in this run"
    row = ex.iloc[0]
    cs = int(row["cset"])
    t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_baseline.parquet"), filters=[("cset", "==", cs)])
    t = t[t["target_role"].isin([0, 1])]
    res = CP.test_groups(F.out, [(np.asarray(row["lines_low"]), np.asarray(row["lines_other"]))],
                         kinds=("baseline",), targets={"baseline": t["target"].to_numpy(np.int64)})
    g = res["baseline"]
    a = t.sort_values("target").reset_index(drop=True)
    b = g.sort_values("target").reset_index(drop=True)
    msgs = []
    if a["target"].tolist() != b["target"].tolist():
        msgs.append("targets differ")
    else:
        for c in ("D", "T", "log10_p"):
            if not np.allclose(a[c].to_numpy(np.float64), b[c].to_numpy(np.float64), rtol=1e-5, atol=1e-6,
                               equal_nan=True):
                msgs.append(f"{c} differs (max {np.nanmax(np.abs(a[c] - b[c])):.3g})")
    msgs += _groups_order_free(F, CP)
    return not msgs, "; ".join(msgs) or (f"set {cs} (exact, {len(a)} targets): test_groups equals run_stage rows; "
                                         "two groups in both orders (pooled null subsampled): identical rows")


def _groups_order_free(F, CP):
    """A group's rows do not depend on its position in the list (A1 / A6): two low-count sets' sides in both orders,
    with NULL_MAX lowered below G x PERMS so that the pooled null is subsampled as at the real size."""
    low = F.sets[F.sets["set_kind"] == 0].head(2)
    if len(low) < 2:
        return []
    g = [(np.asarray(r["lines_low"]), np.asarray(r["lines_other"])) for _i, r in low.iterrows()]
    saved = CP.NULL_MAX
    CP.NULL_MAX = max(1000, (F.info["dims"]["G"] * CP.PERMS) // 3)
    try:
        ab = CP.test_groups(F.out, g, kinds=("response", "baseline"), seed_parts=(5,))
        ba = CP.test_groups(F.out, g[::-1], kinds=("response", "baseline"), seed_parts=(5,))
    finally:
        CP.NULL_MAX = saved
    msgs = []
    for kind in ("response", "baseline"):
        for i, j in ((0, 1), (1, 0)):
            x = ab[kind][ab[kind]["group"] == i].drop(columns=["group"]).reset_index(drop=True)
            y = ba[kind][ba[kind]["group"] == j].drop(columns=["group"]).reset_index(drop=True)
            diff = [c for c in x.columns if not np.array_equal(x[c].to_numpy(), y[c].to_numpy(), equal_nan=True)
                    if x[c].dtype.kind == "f"] + [c for c in x.columns if x[c].dtype.kind != "f"
                                                   and not np.array_equal(x[c].to_numpy(), y[c].to_numpy())]
            if diff:
                msgs.append(f"{kind}: group at position {i} vs {j}: columns {diff[:4]} differ")
    return msgs


# ----------------------------------------------------------------------------- stage reruns on a copy of OUT
INPUT_DIRS = ("atlas", "tensor", "tables", "embed", "relations", "graph", "reference")


def _cache_copy(workdir, name):
    """A fresh copy of tests/fixtures/reference_cache in the work folder (None when the fixture folder is absent).
    The reference stage writes sidecars and derived tables into its cache folder: a run never gets the fixture
    folder itself, so no run writes into the repository."""
    if not os.path.isdir(CACHE_FIXTURE):
        return None
    dst = os.path.join(workdir, name)
    if os.path.lexists(dst):
        H.remove_tree(dst)
    shutil.copytree(CACHE_FIXTURE, dst)
    return dst


def _dir_state(path):
    """{name: (bytes, mtime_ns)} of the files directly in a folder ({} when it is absent)."""
    if not os.path.isdir(path):
        return {}
    out = {}
    for e in os.scandir(path):
        st = e.stat(follow_symlinks=False)
        out[e.name] = (st.st_size, st.st_mtime_ns)
    return out


def _copy_inputs(ctx, name):
    """A copy of OUT for a stage rerun: the folders of the stages before comparisons hard-linked (copied where links
    fail; no later stage writes into them), the stamps and run files copied; comparisons/ and later folders left
    out, so no write of the rerun reaches the fixture run."""
    dst = os.path.join(ctx.workdir, f"cmp_{name}")
    if os.path.isdir(dst):
        H.remove_tree(dst)
    H.link_tree(ctx.out, dst, exclude=lambda rel: rel.split("/", 1)[0] not in INPUT_DIRS[:-1])
    if os.path.isdir(os.path.join(ctx.out, "reference")):      # a later stage of the run order: copied
        shutil.copytree(os.path.join(ctx.out, "reference"), os.path.join(dst, "reference"))
    st = os.path.join(ctx.out, "stages")
    os.makedirs(os.path.join(dst, "stages"), exist_ok=True)
    for f in os.listdir(st) if os.path.isdir(st) else ():
        if f.split(".")[0] in ("build", "effects", "tensor", "tables", "embed", "relations", "graph", "reference"):
            shutil.copy2(os.path.join(st, f), os.path.join(dst, "stages", f))
    for f in ("run_options.json",):
        if os.path.exists(os.path.join(ctx.out, f)):
            shutil.copy2(os.path.join(ctx.out, f), os.path.join(dst, f))
    return dst


def _run_stage(ctx, out, env_extra=None, code=None, log_name="stage", extra_args=()):
    env = dict(os.environ)
    for k in ENV_CLEAR:
        env.pop(k, None)
    env.update(env_extra or {})
    log = os.path.join(ctx.workdir, f"cmp_{log_name}.log")
    if code is None:
        argv = [sys.executable, "-m", "tahoemap", "comparisons", "--out", out, "--memory-gb", str(_mem())]
    else:
        argv = [sys.executable, "-c", code, out, *extra_args]
    r = subprocess.run(argv, cwd=REPO, env=env, capture_output=True, text=True)
    with open(log, "w", encoding="utf-8") as fh:
        fh.write(r.stdout + r.stderr)
    if r.returncode != 0:
        raise AssertionError(f"stage run failed ({log}): {(r.stdout + r.stderr)[-1500:]}")
    return r


def _files(root):
    res = {}
    for d, _s, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f)
            res[os.path.relpath(p, root).replace(os.sep, "/")] = p
    return res


def _bytes_equal(a, b):
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


RUN_FACT_FILES = {"info.json", "README.md"}

_MEMMAP_CODE = r'''
import sys, numpy as np
from tahoemap import common, comparisons as CP
CP._MMAP_MAX = 1024
opened, bad, order = [], [], []
_orig = np.memmap.__new__
def _new(cls, filename, *a, **k):
    m = _orig(cls, filename, *a, **k)
    import os
    if isinstance(filename, str) and os.path.getsize(filename) > 1024:
        bad.append(filename)
    opened.append(m)
    return m
np.memmap.__new__ = _new
_rf = common.replace_file
def _replace(src, dst, *a, **k):
    live = [m for m in opened if getattr(m, "_mmap", None) is not None]
    if live:
        order.append(dst)
    return _rf(src, dst, *a, **k)
common.replace_file = _replace
CP.common.replace_file = _replace
import argparse
o = argparse.Namespace(out=sys.argv[1], memory_gb=6.0, response_drugdoses=None, relations_top=None)
CP.run_stage(sys.argv[1], o)
print("MEMMAP", len(opened), "LARGE", len(bad), "OPEN_AT_REPLACE", len(order))
'''


_TRACED_CODE = r'''
import sys, json, argparse, tracemalloc
import numpy as np, pandas as pd, pyarrow.parquet, scipy.stats, scipy.special  # imported before tracing
from tahoemap import comparisons as CP, schema, flags
schema.load(); flags.registry()
peaks = {}
def wrap(name, fn):
    def w(*a, **k):
        tracemalloc.reset_peak()
        try:
            return fn(*a, **k)
        finally:
            peaks[name] = max(peaks.get(name, 0), tracemalloc.get_traced_memory()[1])
    return w
for name, attr in (("load", "_load"), ("A selection", "_phase_select"), ("B stream", "_phase_stream"),
                   ("C correction", "_phase_correct"), ("D sets", "_phase_sets"), ("E set tests", "_phase_set_tests"),
                   ("F families", "_phase_families"), ("F families", "_write_set_tables"),
                   ("G pairs", "_level_resid"), ("G pairs", "_level_pairs"), ("G level_dd", "_level_dd")):
    setattr(CP, attr, wrap(name, getattr(CP, attr)))
tracemalloc.start()
o = argparse.Namespace(out=sys.argv[1], memory_gb=6.0, response_drugdoses=None, relations_top=None)
CP.run_stage(sys.argv[1], o)
json.dump(peaks, open(sys.argv[2], "w"))
'''
TRACED_SLACK_MB = 8.0


def phase_memory(ctx):
    """CMP-R4: each phase's holds (comparisons._holds at the run's counts, as need() counts them) cover what the phase
    holds: the stage alone at chunk 1 (TAHOEMAP_TEST_CHUNKS=min) under tracemalloc, the traced peak of every phase
    (numpy and Python allocations since the stage started: the context, what earlier phases left, the phase's own
    arrays) <= its holds without the imported modules + TRACED_SLACK_MB. Catches arrays held past their phase (the
    level-pair columns through level_dd, the family rows through phase G) and per-row costs counted too low."""
    M = _mods()
    dst = _copy_inputs(ctx, "phase_memory")
    res_json = os.path.join(ctx.workdir, "cmp_phase_memory.json")
    _run_stage(ctx, dst, {"TAHOEMAP_TEST_CHUNKS": "min"}, code=_TRACED_CODE + "\n", log_name="phase_memory",
               extra_args=(res_json,))
    with open(res_json, encoding="utf-8") as fh:
        peaks = json.load(fh)
    d = _info(dst)["dims"]
    S0 = int(d["S0"])
    T_r = int(pd.read_parquet(_p(dst, f"{CM}/set_tests_response.parquet"), columns=["target_role"])
              ["target_role"].isin([0, 1]).sum())
    holds = M.CP._holds(d["G"], d["D"], d["L"], d["K"], S0, T_r, d["R2"])
    rows, ok = [], True
    for ph, h in holds.items():
        want = sum(v for k, v in h.items() if not k.startswith("modules imported")) / 1e6
        got = float(peaks.get(ph, 0)) / 1e6
        ok &= got <= want + TRACED_SLACK_MB
        rows.append(f"{ph} {got:.1f} MB vs {want:.1f}")
    H.remove_tree(dst)
    return ok, f"traced peak vs holds without the modules (+{TRACED_SLACK_MB:.0f} MB): " + "; ".join(rows)


def no_large_memmap(ctx):
    dst = _copy_inputs(ctx, "memmap")
    r = _run_stage(ctx, dst, code=_MEMMAP_CODE, log_name="memmap")
    line = [ln for ln in r.stdout.splitlines() if ln.startswith("MEMMAP")]
    H.remove_tree(dst)
    if not line:
        return False, "no MEMMAP line"
    _m, n, _l, large, _o, open_at = line[-1].split()
    return int(large) == 0 and int(open_at) == 0, \
        f"_MMAP_MAX 1 KB: {n} maps opened, {large} on larger files, {open_at} open at a replace_file"


def row_groups_fixed(ctx):
    base = os.path.join(ctx.out, CM)
    msgs, n_cmp = [], 0
    for chunks in ("1", "7"):
        dst = _copy_inputs(ctx, f"chunks{chunks}")
        r = _run_stage(ctx, dst, {"TAHOEMAP_TEST_CHUNKS": chunks}, log_name=f"chunks{chunks}")
        warn = [ln for ln in (r.stdout + r.stderr).splitlines() if "Warning" in ln]
        if warn:
            msgs.append(f"chunks {chunks}: stage log holds a warning (spec 1.2): {warn[0][-160:]}")
        a, b = _files(base), _files(os.path.join(dst, CM))
        if set(a) != set(b):
            msgs.append(f"chunks {chunks}: file sets differ {sorted(set(a) ^ set(b))[:4]}")
        for rel in sorted(set(a) & set(b)):
            if rel.split("/")[-1] in RUN_FACT_FILES:
                continue
            n_cmp += 1
            if not _bytes_equal(a[rel], b[rel]):
                msgs.append(f"chunks {chunks}: {rel} differs")
        H.remove_tree(dst)
    return not msgs, "; ".join(msgs[:6]) or f"{n_cmp} file comparisons byte-identical for chunks 1 and 7 vs the run"


def flags_inert_toy(ctx):
    M = _mods()
    flag_paths = set()
    for spec in M.schema.specs_for_stage(CM):
        roles = {cl.name: cl.role for cl in spec.columns}
        if any(r in M.schema.FLAG_ROLES for r in roles.values()):
            flag_paths.add(spec.path)
    base = os.path.join(ctx.out, CM)
    msgs, det = [], []
    for mode, env in (("blank", {"TAHOEMAP_FLAGS_TEST": "blank"}),
                      ("extreme", {"TAHOEMAP_FLAG_THRESHOLDS": "extreme"})):
        dst = _copy_inputs(ctx, f"flags_{mode}")
        _run_stage(ctx, dst, env, log_name=f"flags_{mode}")
        a, b = _files(base), _files(os.path.join(dst, CM))
        nd = 0
        for rel in sorted(set(a) & set(b)):
            full = f"{CM}/{rel}"
            if rel.split("/")[-1] in RUN_FACT_FILES or rel.startswith("flags/") or full in flag_paths:
                continue
            if not _bytes_equal(a[rel], b[rel]):
                msgs.append(f"{mode}: {rel} differs")
        for rel in sorted(set(a) & set(b)):
            if (rel.startswith("flags/") or f"{CM}/{rel}" in flag_paths) and not _bytes_equal(a[rel], b[rel]):
                nd += 1
        det.append(f"{mode}: {nd} flag-role files changed")
        H.remove_tree(dst)
    return not msgs, "; ".join(msgs[:6] + det) if msgs else "every non-flag file identical; " + "; ".join(det)


def legacy_without_direction(ctx):
    if not ctx.data:
        return "skip", "no --data for the legacy stages"
    dst = _copy_inputs(ctx, "legacy")
    env = dict(os.environ)
    for k in ENV_CLEAR:
        env.pop(k, None)
    argv = [sys.executable, "-m", "tahoemap", "run", "--from", CM, "--data", ctx.data, "--out", dst,
            "--min-cells", "10", "--offline", "--dims", "32", "--memory-gb", str(_mem())]
    cache = _cache_copy(ctx.workdir, "cmp_legacy_reference_cache")
    if cache:
        argv += ["--reference-cache", cache]
    fixture_before = _dir_state(CACHE_FIXTURE)
    r = subprocess.run(argv, cwd=REPO, env=env, capture_output=True, text=True)
    log = os.path.join(ctx.workdir, "cmp_legacy.log")
    with open(log, "w", encoding="utf-8") as fh:
        fh.write(r.stdout + r.stderr)
    msgs = []
    if r.returncode != 0 or "Traceback" in r.stdout + r.stderr:
        text = r.stdout + r.stderr
        started = re.findall(r"===== stage (\S+) =====", text)
        done = re.findall(r"stage (\S+) finished in", text)
        last = [x for x in text.splitlines() if x.strip()][-1:] or [""]
        msgs.append(f"run --from comparisons: exit {r.returncode}; stages finished {done}; stopped in "
                    f"{started[-1] if started else '-'}: {last[0][-300:]} ({log})")
    if os.path.isdir(os.path.join(dst, "direction")):
        msgs.append("direction/ written")
    fixture_after = _dir_state(CACHE_FIXTURE)
    written = sorted(k for k in fixture_after if fixture_before.get(k) != fixture_after[k])
    if written or set(fixture_before) - set(fixture_after):
        msgs.append(f"tests/fixtures/reference_cache changed by the run: {len(written)} files written {written[:5]}, "
                    f"{len(set(fixture_before) - set(fixture_after))} removed")
    gene = "NFE2L2"
    r2 = subprocess.run([sys.executable, "-m", "tahoemap", "gene", gene, "--out", dst], cwd=REPO, env=env,
                        capture_output=True, text=True)
    if r2.returncode != 0 or "Traceback" in r2.stdout + r2.stderr:
        msgs.append(f"gene {gene}: exit {r2.returncode}: {(r2.stdout + r2.stderr)[-400:]}")
    H.remove_tree(dst)
    return not msgs, "; ".join(msgs) or "run --from comparisons (legacy stages included) and gene NFE2L2: no " \
                                       "traceback, no direction/, no file written into the fixture cache"


# ----------------------------------------------------------------------------- fixture rows (TESTS-130)
def _sig4(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if not math.isfinite(v):
        return "nan" if math.isnan(v) else ("inf" if v > 0 else "-inf")
    return f"{v:.4g}"


def fixture_table(ctx):
    """The rows of the planted checks and the counts per family of one run (text, 4 significant digits)."""
    F = _fix(ctx)
    rows = []
    gc = (_plant(F, "gluco_coactivator_null") or {})
    if gc:
        row = F.set_of(F.sym[gc["source"]])
        if row is not None:
            t = pd.read_parquet(_p(F.out, f"{CM}/set_tests_response.parquet"),
                                filters=[("cset", "==", int(row["cset"]))])
            parts = {F.sym[p]: p for p in gc["partners"] if p in F.sym}
            for r in t[t["target"].isin(parts)].sort_values("target").itertuples():
                rows.append(("set_tests_response", f"{gc['source']}|{parts[r.target]}", _sig4(r.D), _sig4(r.T),
                             _sig4(r.log10_p), _sig4(r.log10_q)))
    nf = (_plant(F, "nfe2l2_level") or {})
    if nf:
        x = F.sym[nf["source"]]
        ys = {F.sym[s]: s for s in nf["targets"] if s in F.sym}
        P = pd.read_parquet(_p(F.out, f"{CM}/level_pairs.parquet"), filters=[("col_x", "==", x)])
        for r in P[P["col_y"].isin(ys)].sort_values("col_y").itertuples():
            rows.append(("level_pairs", f"{nf['source']}|{ys[r.col_y]}", _sig4(r.r), _sig4(r.T), _sig4(r.log10_p),
                         _sig4(r.log10_q)))
    for kind, fams in sorted(F.info["families"].items()):
        for fam, rec in sorted(fams.items()):
            if isinstance(rec, dict):
                rows.append(("family", f"{kind}|{fam}", str(rec.get("m")), _sig4(rec.get("log10_p_cut")),
                             str(rec.get("n_q_lt")), ""))
    return pd.DataFrame(rows, columns=["file", "keys", "value", "T", "log10_p", "log10_q"])


def _num_close(a, b):
    """Numbers as text: equal, or within one unit in the last printed digit (contract 1.1 text rule)."""
    if a == b:
        return True
    try:
        fa, fb = float(a), float(b)
    except ValueError:
        return False
    if not (math.isfinite(fa) and math.isfinite(fb)):
        return False
    m = re.match(r"-?(\d+)(?:\.(\d+))?(?:e([-+]\d+))?$", a.strip())
    if not m:
        return False
    dec = len(m.group(2) or "")
    ex = int(m.group(3) or 0)
    return abs(fa - fb) <= 10.0 ** (ex - dec) * 1.000001


def fixture_rows(ctx):
    if ctx.seed != 0:
        return "skip", f"the fixture is for seed 0 (this run: seed {ctx.seed})"
    if not os.path.exists(FIXTURE):
        return False, f"{FIXTURE} is missing (python3 tests/test_comparisons.py --write-fixture)"
    exp = pd.read_csv(FIXTURE, sep="\t", dtype=str, keep_default_na=False)
    got = fixture_table(ctx).astype(str)
    msgs = []
    ek = list(zip(exp["file"], exp["keys"]))
    gk = list(zip(got["file"], got["keys"]))
    if ek != gk:
        msgs.append(f"row keys differ: {sorted(set(ek) ^ set(gk))[:4]}")
    else:
        for (i, a), (_j, b) in zip(exp.iterrows(), got.iterrows()):
            for c in ("value", "T", "log10_p", "log10_q"):
                if not _num_close(str(a[c]), str(b[c])):
                    msgs.append(f"{a['file']} {a['keys']} {c}: {a[c]} vs {b[c]}")
    return not msgs, "; ".join(msgs[:6]) or f"{len(exp)} fixture rows equal (4 significant digits)"


CHECKS = {
    "contrast_formula": contrast_formula, "exact_enumeration": exact_enumeration,
    "bh_blocked_equal": bh_blocked_equal, "no_p_floor": no_p_floor, "seeds_label_free": seeds_label_free,
    "selection_ties": selection_ties, "set_identity": set_identity, "random_sets_rule": random_sets_rule,
    "guard_rule": guard_rule, "level_formulas": level_formulas, "flags_registry_part": flags_registry_part,
    "legacy_imports": legacy_imports,
    "row_counts": row_counts, "every_test_written": every_test_written, "families": families,
    "planted_lowcount_set": planted_lowcount_set, "planted_absent_sets": planted_absent_sets,
    "planted_level_pairs": planted_level_pairs, "random_controls": random_controls, "twins_present": twins_present,
    "no_interpretation_columns": no_interpretation_columns, "view_rows": view_rows,
    "output_relations": output_relations, "correction_kinds": correction_kinds, "slot_shares": slot_shares,
    "n_arr_rows": n_arr_rows, "ref_ratio_used_lines": ref_ratio_used_lines,
    "test_groups_api": test_groups_api, "phase_memory": phase_memory, "no_large_memmap": no_large_memmap,
    "row_groups_fixed": row_groups_fixed, "view_blocks": view_blocks, "view_flags_twins": view_flags_twins,
    "flags_inert_toy": flags_inert_toy, "legacy_without_direction": legacy_without_direction,
    "fixture_rows": fixture_rows,
}
UNIT_CHECKS = ("contrast_formula", "exact_enumeration", "bh_blocked_equal", "no_p_floor", "seeds_label_free",
               "selection_ties", "set_identity", "random_sets_rule", "guard_rule", "level_formulas",
               "flags_registry_part", "legacy_imports")
ONLY = None


def comparisons_state(out):
    """'' when OUT holds a finished comparisons stage of this VERSION, else why not."""
    from tahoemap import common, comparisons
    if not out or not os.path.isfile(_p(out, f"{CM}/info.json")):
        return "comparisons/info.json is missing"
    st = common.read_stamp(out, CM)
    if st is None:
        return "stages/comparisons.json is missing"
    if st.get("version") != comparisons.VERSION:
        return f"stages/comparisons.json is version {st.get('version')}, the code {comparisons.VERSION}"
    return ""


def run(ctx):
    why = comparisons_state(getattr(ctx, "out", ""))
    res = []
    for name, fn in CHECKS.items():
        if ONLY and name not in ONLY:
            continue
        if why and name not in UNIT_CHECKS:
            r = H.Result("test_comparisons", f"test_comparisons::{name}", "SKIP",
                         f"the comparisons stage did not complete: {why}", 0.0, "land", "comparisons")
            H.print_result(r)
            res.append(r)
            continue
        with _Env():
            r = H.run_block(f"test_comparisons::{name}", fn, ctx, required="land", package="comparisons",
                            test="test_comparisons")
        H.print_result(r)
        res.append(r)
    return res


def main():
    global ONLY
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--work", default="", help="work folder (default: <harness work folder>/comparisons, outside "
                                                "the repository; contract 8.2)")
    ap.add_argument("--only", default="", help="comma list of check names")
    ap.add_argument("--reuse", action="store_true", help="keep the data and the run of --work when present")
    ap.add_argument("--out", default="", help="an existing output folder (with its --data) instead of a fresh run")
    ap.add_argument("--data", default="")
    ap.add_argument("--units", action="store_true", help="the toy checks only (no data, no run)")
    ap.add_argument("--write-fixture", action="store_true", help="rewrite tests/fixtures/comparisons_seed0.tsv")
    a = ap.parse_args()
    work = os.path.abspath(a.work) if a.work else os.path.join(H.workdir_from(), CM)
    os.makedirs(work, exist_ok=True)
    H.add_work_root(work)
    t0 = time.time()
    if a.only:
        ONLY = set(a.only.split(","))
    if a.units:
        ONLY = set(UNIT_CHECKS) & (ONLY or set(UNIT_CHECKS))
        ctx = H.Ctx(REPO, work, a.seed, "", "", {}, False)
        res = run(ctx)
        n = H.summary(res)
        print(f"\ntest_comparisons: {H.summary_text(n)} ({time.time() - t0:.0f} s)")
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
        if not (a.reuse and os.path.exists(_p(out, f"{CM}/info.json"))):
            if os.path.isdir(out):
                H.remove_tree(out)
            argv = [sys.executable, "-m", "tahoemap", "run", "--data", data, "--out", out, "--to", CM,
                    "--min-cells", "10", "--offline", "--dims", "32", "--memory-gb", str(_mem())]
            cache = _cache_copy(work, f"reference_cache_cmp_seed{a.seed}")
            if cache:
                argv += ["--reference-cache", cache]
            r = subprocess.run(argv, cwd=REPO, capture_output=True, text=True)
            if r.returncode != 0:
                sys.exit(f"pipeline failed: {r.stdout[-2000:]}{r.stderr[-2000:]}")
    with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
        truth = json.load(fh)
    ctx = H.Ctx(REPO, work, a.seed, data, out, truth, False)
    if a.write_fixture:
        if a.seed != 0:
            sys.exit("--write-fixture: seed 0 only")
        import difflib
        new = os.path.join(work, os.path.basename(FIXTURE))
        fixture_table(ctx).to_csv(new, sep="\t", index=False, lineterminator="\n")
        old = open(FIXTURE, encoding="utf-8").read().splitlines() if os.path.exists(FIXTURE) else []
        diff = list(difflib.unified_diff(old, open(new, encoding="utf-8").read().splitlines(), FIXTURE, new,
                                         lineterm=""))
        print("\n".join(diff) if diff else "no difference")
        shutil.copyfile(new, FIXTURE)
        print(f"wrote {new} and {FIXTURE} (review the diff in the delivery)")
        return
    res = run(ctx)
    n = H.summary(res)
    print(f"\ntest_comparisons: {H.summary_text(n)} ({time.time() - t0:.0f} s)")
    sys.exit(1 if n.get("FAIL", 0) else 0)


if __name__ == "__main__":
    main()
