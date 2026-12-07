#!/usr/bin/env python3
"""test_tables_rules.py - the rules of the tables stage (plan/spec/20-tables.md 9.1).

    python tests/test_tables_rules.py [--seed 0] [--work DIR] [--reuse] [--only NAME]

Unit checks build toy arrays: the calibration of the per-line cut, keys.top_k at the cut, the best drug-dose ties, the
neighbouring-well toy (phase B0 and C on a toy output folder, then flag_neighbour), the registry part, the
selectivity formula. Output checks read the fixture run (ctx.out inside run_tests.py; standalone: the synthetic data
with every plant, run to the tables stage in --work): row counts, copied calls, line counts, planted raisers and
lowerers, the per-line top cells, the neighbour plants (truth "neighbour_copy" and plants.tables.nb_dose_k), the KRAS
line drug, the dose and plate design, lfc_vs_dmso, the legacy flag strings. row_groups_fixed and the blank-flags
values re-run the tables stage alone (chunks 1 and 7; TAHOEMAP_FLAGS_TEST=blank) on links to the fixture's atlas and
tensor folders under <work>/tables_rules. Planted identities come from the truth file through _helpers.Planted; no
planted count is written here.
"""

import argparse
import ast
import json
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
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (REPO, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "tables", "kind": "unit", "required": "land"}

TB = "tables"
FX = "atlas/effects"
NB_IDS = ("nb_touching_resembles", "nb_touching_higher_doses_below", "nb_touching_no_higher_dose_lower_below",
          "nb_touching_no_higher_dose_dose_k_ge", "nb_touching_partner_doses_below")
F4 = "dd_gene_nb_partner_same_sign"
F5 = "dl_sel_z_ge_and_n_genes_ge"
F6 = "dl_abundance_z_le"
FLAG_FUNCTIONS = ("flag_dd_gene", "flag_neighbour", "flag_dd_line", "flag_plate_pairs")
PARTITIONED = ("gene_dd", "line_effects", "drug_line_top", "drug_effects")
ENV_CLEAR = ("TAHOEMAP_FLAGS_TEST", "TAHOEMAP_FLAG_THRESHOLDS", "TAHOEMAP_TEST_CHUNKS")


def _mem():
    return float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB") or 6)


def _mods():
    from tahoemap import common, flags, keys, schema, tables, tables_legacy
    return types.SimpleNamespace(common=common, flags=flags, keys=keys, schema=schema, T=tables, TL=tables_legacy)


class _Env:
    """Clears the flag and chunk test variables for a toy check (restored afterwards)."""

    def __enter__(self):
        self.saved = {k: os.environ.pop(k) for k in ENV_CLEAR if k in os.environ}
        return self

    def __exit__(self, *a):
        for k in ENV_CLEAR:
            os.environ.pop(k, None)
        os.environ.update(self.saved)


# ============================================================================================ the fixture
class Fix:
    """Lazy reads of one output folder."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.out = ctx.out
        self.data = ctx.data
        self.truth = ctx.truth or {}
        self.planted = ctx.planted()
        self._c = {}
        if not os.path.exists(self.p(f"{TB}/info.json")):
            raise H.Skip(f"no tables output in {self.out} (the tables stage did not run)")

    def p(self, rel):
        return os.path.join(self.out, *rel.split("/"))

    def pq(self, rel, columns=None):
        k = (rel, tuple(columns) if columns else None)
        if k not in self._c:
            self._c[k] = pd.read_parquet(self.p(rel), columns=list(columns) if columns else None)
        return self._c[k]

    def npy(self, rel, dtype=None):
        m = np.load(self.p(rel), mmap_mode="r")
        try:
            return np.array(m, dtype=dtype if dtype is not None else m.dtype)
        finally:
            _mods().common.close_memmap(m)
            del m

    def info(self):
        if "info" not in self._c:
            with open(self.p(f"{TB}/info.json"), encoding="utf-8") as fh:
                self._c["info"] = json.load(fh)
        return self._c["info"]

    def mask(self, fid):
        return np.asarray(_mods().flags.read_mask(self.out, fid), dtype=bool)

    def dds(self):
        return self.pq(f"{TB}/drugdoses.parquet", ["dd", "drug", "conc"])

    def dd_of(self, drug, conc):
        d = self.dds()
        lab = self.planted.label("drug", "drug", drug)
        m = (d["drug"].astype(str) == str(lab)) & np.isclose(d["conc"].to_numpy(np.float64), float(conc))
        if int(m.sum()) != 1:
            raise KeyError(f"drug-dose ({drug}, {conc}): {int(m.sum())} rows in tables/drugdoses.parquet")
        return int(d.loc[m, "dd"].iloc[0])

    def dd_name(self, d):
        r = self.dds().set_index("dd").loc[int(d)]
        return f"{r['drug']} {float(r['conc']):g}"

    def col_of(self, symbol):
        g = self.pq(f"{TB}/genes.parquet", ["col", "symbol"])
        lab = self.planted.label("gene", "symbol", symbol)
        m = g["symbol"].astype(str) == str(lab)
        if int(m.sum()) != 1:
            raise KeyError(f"gene {symbol}: {int(m.sum())} rows in tables/genes.parquet")
        return int(g.loc[m, "col"].iloc[0])

    def line_of(self, cell_name):
        ln = self.pq(f"{TB}/lines.parquet", ["line", "cell_name"])
        lab = self.planted.label("line", "cell_name", cell_name)
        m = ln["cell_name"].astype(str) == str(lab)
        return int(ln.loc[m, "line"].iloc[0]) if m.any() else None

    def dims(self):
        return self.info()["dims"]


def _fix(ctx):
    if not hasattr(ctx, "_tables_fix"):
        ctx._tables_fix = Fix(ctx)
    return ctx._tables_fix


# ============================================================================================ unit checks
def calibration(ctx):
    """Empty null -> t = LINE_Z_FLOOR, null_empty; no grid value meeting the rule -> CAL_Z_MAX, reached_grid_end; the
    histograms (so t) are the same for permuted genes and for chunks of 1, 7 and all genes."""
    M = _mods()
    T = M.T
    hp, hn = np.zeros(T.N_BINS, np.int64), np.zeros(T.N_BINS, np.int64)
    t0, r0 = T.calibrate(hp, hn, 10, 10)
    ok_empty = t0 == T.LINE_Z_FLOOR and r0["null_empty"] and r0["expected_chance"] is None
    hp2 = hp.copy()
    hp2[-1] = 1000
    t1, r1 = T.calibrate(hp2, hn, 10, 10)
    ok_end = t1 == T.CAL_Z_MAX and r1["reached_grid_end"]
    rng = np.random.default_rng(7)
    G, D, L = 53, 11, 5
    Z = rng.standard_normal((G, D, L)).astype(np.float32) * 3
    Z[rng.random((G, D, L)) < 0.05] = np.nan
    zp = rng.standard_normal((G, D)).astype(np.float32) * 2

    def hist(order, chunk):
        a, b = np.zeros(T.N_BINS, np.int64), np.zeros(T.N_BINS, np.int64)
        for i in range(0, G, chunk):
            idx = order[i:i + chunk]
            T.cal_hist_add(a, b, Z[idx], zp[idx])
        return a, b
    base = hist(np.arange(G), G)
    same = []
    for order, ch in ((rng.permutation(G), G), (np.arange(G), 1), (rng.permutation(G), 7)):
        h = hist(order, ch)
        same.append(bool(np.array_equal(h[0], base[0]) and np.array_equal(h[1], base[1])))
    tb, _ = T.calibrate(base[0], base[1], D, D)
    return ok_empty and ok_end and all(same), (
        f"empty null: t {t0:g}, null_empty {r0['null_empty']}; no grid value: t {t1:g}, reached_grid_end "
        f"{r1['reached_grid_end']}; histograms equal for permuted / chunk 1 / chunk 7: {same} (t {tb:g})")


def top_k_cells(ctx):
    """TOP_CELLS + 3 cells tied at the cut: TOP_CELLS rows, n_tied_beyond 3, n = all finite cells."""
    M = _mods()
    k = M.T.TOP_CELLS
    v = np.r_[np.full(2, 9.0), np.full(k + 3 - 2, 7.0), np.full(5, 6.9), [np.nan]]
    key = np.arange(v.size)[::-1].copy()
    idx, tied, n = M.keys.top_k(v, k, key=key)
    first = idx[:2]
    ok = idx.size == k and tied == 3 and n == v.size - 1 and set(first.tolist()) == {0, 1}
    # the k-th cell is the tied one with the smallest key: tied cells are taken in key order
    tied_cells = np.flatnonzero(v == 7.0)
    want = tied_cells[np.argsort(key[tied_cells], kind="stable")][:k - 2]
    ok = ok and set(idx[2:].tolist()) == set(want.tolist()) and tied == tied_cells.size - (k - 2)
    return ok, f"{idx.size} rows of {n} finite; n_tied_beyond {tied} (tied cells {tied_cells.size}, taken {k - 2})"


def best_ties(ctx):
    """Two drug-doses with equal z: best = the lower dd, n_tied = 1; no member eligible: -1; relabelling the drugs
    (the same arrays, other names) changes nothing, reordering the drug-doses moves best with its row."""
    M = _mods()
    S = np.array([[1.0, 5.0, 5.0, -np.inf], [-np.inf] * 4, [2.0, 1.0, -np.inf, 2.0]])
    b, n, has = M.T._best(S, axis=1)
    ok = b.tolist() == [1, -1, 0] and n.tolist() == [1, 0, 1] and has.tolist() == [True, False, True]
    perm = np.array([3, 2, 1, 0])
    b2, n2, _ = M.T._best(S[:, perm], axis=1)
    moved = [int(perm[x]) if x >= 0 else -1 for x in b2]
    ok2 = n2.tolist() == n.tolist() and moved[1] == -1 and S[0, moved[0]] == 5.0 and S[2, moved[2]] == 2.0
    return ok and ok2, f"best {b.tolist()} n_tied {n.tolist()}; reordered: best {moved} n_tied {n2.tolist()}"


# ---------------------------------------------------------------------------------- the neighbouring-well toy
# Drugs at three doses (0.05, 0.5, 5 uM), each dose on its own plate (plate 0, 1, 2), each drug in the same well on
# the three plates (0-based slots: row * 12 + column). Sources show their tokens at every dose (z 8); the others
# copy where planted. The e1e107c toy of test_tables_rules (kept as data) plus P / Q for F10.
TOY_G = 400
TOY_DRUGS = {   # drug: slot
    "Adrug": 0, "Bsource": 1,              # A 0.5 copies 40 of B's 60 tokens: F7, F8
    "Cfar": 95,                            # C 0.5 copies B from far away: no flag
    "Ddrug": 24, "Fsource": 25,            # D 5 copies F at its top dose: F7, F9
    "Edrug": 48, "Gsource": 49,            # E 5 copies G at its top dose: F7, F9
    "Hdrug": 72, "Kdrug": 73,              # H 0.5 and K 0.5 share a local signal: F7, F8, F11 at (H, K)
    "Mdrug": 10, "Nsource": 11,            # M 0.05 copies N: F7, F8
    "Pdrug": 34, "Qsource": 35,            # P 5 copies Q; P 0.5 moves 4 of the top 10 shared tokens: F7, F10
}
TOY_DOSES = (0.05, 0.5, 5.0)
TOY_SIG = {"Bsource": range(0, 60), "Fsource": range(60, 120), "Gsource": range(120, 180),
           "Nsource": range(260, 320), "Qsource": range(330, 390)}
TOY_DMSO_SLOT = 94
TOY_WANT = {
    NB_IDS[0]: {("Adrug", 0.5, "Bsource", 0.5), ("Ddrug", 5.0, "Fsource", 5.0), ("Edrug", 5.0, "Gsource", 5.0),
                ("Hdrug", 0.5, "Kdrug", 0.5), ("Mdrug", 0.05, "Nsource", 0.05), ("Pdrug", 5.0, "Qsource", 5.0)},
    NB_IDS[1]: {("Adrug", 0.5, "Bsource", 0.5), ("Hdrug", 0.5, "Kdrug", 0.5), ("Mdrug", 0.05, "Nsource", 0.05)},
    NB_IDS[2]: {("Ddrug", 5.0, "Fsource", 5.0), ("Edrug", 5.0, "Gsource", 5.0)},
    NB_IDS[3]: {("Pdrug", 5.0, "Qsource", 5.0)},
    NB_IDS[4]: {("Hdrug", 0.5, "Kdrug", 0.5)},
}
TOY_F4 = {("Adrug", 0.5): 60, ("Ddrug", 5.0): 40, ("Edrug", 5.0): 40, ("Hdrug", 0.5): 40, ("Kdrug", 0.5): 40,
          ("Mdrug", 0.05): 40}


def _toy_arrays(order):
    """dd rows (drug, conc) in drug order `order` then dose; z (D x G)."""
    rows = [(name, c) for name in order for c in TOY_DOSES]
    ix = {r: i for i, r in enumerate(rows)}
    z = np.zeros((len(rows), TOY_G), dtype=np.float32)
    for src, gs in TOY_SIG.items():
        for c in TOY_DOSES:
            z[ix[(src, c)], list(gs)] = 8.0
    z[ix[("Adrug", 0.5)], 0:40] = 4.0
    z[ix[("Adrug", 0.5)], 40:60] = 0.5                 # weak, same sign: F4 reads it (the source moves them)
    z[ix[("Adrug", 0.5)], 300] = -0.5                  # a token the source does not move: no F4
    z[ix[("Cfar", 0.5)], 0:40] = 4.0
    z[ix[("Ddrug", 5.0)], 60:100] = 4.0
    z[ix[("Edrug", 5.0)], 120:160] = 4.0
    z[ix[("Hdrug", 0.5)], 180:220] = 4.0
    z[ix[("Kdrug", 0.5)], 180:230] = 8.0
    z[ix[("Mdrug", 0.05)], 260:300] = 4.0
    z[ix[("Pdrug", 5.0)], 330:340] = 6.0               # P's top 10 shared tokens
    z[ix[("Pdrug", 5.0)], 340:370] = 4.0
    z[ix[("Pdrug", 0.5)], 330:334] = 4.0               # 4 of them at the lower dose
    call = np.where(np.abs(z) >= 3.0, np.sign(z), 0).astype(np.int8)
    return rows, z, call


def _toy_run(tmp, order):
    """Phases B0 and C and flag_neighbour on a toy output folder; returns (rows, dd_pairs, finals, tallies)."""
    M = _mods()
    T = M.T
    rows, z, call = _toy_arrays(order)
    D, G = len(rows), TOY_G
    out = tempfile.mkdtemp(prefix="nb_toy_", dir=tmp)
    fx = os.path.join(out, *FX.split("/"))
    os.makedirs(fx, exist_ok=True)
    np.save(os.path.join(fx, "DD_z.npy"), z)
    np.save(os.path.join(fx, "DD_call.npy"), call)
    drugs = list(order)
    w_plate, w_slot, w_dd = [], [], []
    for k in range(len(TOY_DOSES)):
        for d, (name, c) in enumerate(rows):
            if c == TOY_DOSES[k]:
                w_plate.append(k)
                w_slot.append(TOY_DRUGS[name])
                w_dd.append(d)
        w_plate.append(k)
        w_slot.append(TOY_DMSO_SLOT)
        w_dd.append(-1)
    N = len(w_plate)
    with open(os.path.join(fx, "info.json"), "w", encoding="utf-8") as fh:
        json.dump({"dims": {"G": G, "N": N, "L": 1, "D": D, "DR": len(drugs), "P": 3, "NP": 0, "VP": 0, "K": 0}},
                  fh)
    ctx = T.Ctx()
    ctx.out, ctx.G, ctx.D, ctx.N, ctx.L, ctx.DR, ctx.P, ctx.VP = out, G, D, N, 1, len(drugs), 3, 0
    ctx.memory_gb = 1.0
    ctx.dd_drug = np.array([drugs.index(n) for n, _c in rows], dtype=np.int64)
    ctx.dd_conc = np.array([c for _n, c in rows], dtype=np.float64)
    ctx.drug_dds = [np.flatnonzero(ctx.dd_drug == r) for r in range(len(drugs))]
    ctx.n_doses = np.array([len(ctx.drug_dds[r]) for r in ctx.dd_drug], dtype=np.int64)
    ctx.K_o = max(len(x) - 1 for x in ctx.drug_dds)
    ctx.w_plate = np.array(w_plate, np.int64)
    ctx.w_slot = np.array(w_slot, np.int64)
    ctx.w_dd = np.array(w_dd, np.int64)
    T.phase_b0(ctx)
    T.phase_c(ctx)
    tallies, nb_tally, finals = T.flag_neighbour(out, ctx.dd_pairs, D, lambda idx: T._rows_at(out, "z", idx))
    f4 = np.asarray(M.flags.read_mask(out, F4), dtype=bool)
    recs = {fid: M.flags.read_set(out, fid) for fid in NB_IDS}
    return rows, ctx.dd_pairs, finals, f4, recs, nb_tally


def _named_sets(rows, finals):
    got = {}
    for fid, m in finals.items():
        a, b = np.nonzero(m)
        got[fid] = {(rows[i][0], rows[i][1], rows[j][0], rows[j][1]) for i, j in zip(a, b)}
    return got


def nb_toy(ctx):
    """The copy pair sets F7 and F8, the top-dose copies F7 and F9, the lower dose moving 4 of the top 10 shared
    tokens F7 and F10 (dose_k 4), the local pair F11 at (H, K); F4 on the copied tokens the partner moves the same way;
    reordering the drugs (other drug keys) and renaming them changes no named result; every set record renders with
    numbers only (no banned word)."""
    M = _mods()
    with _Env():
        tmp = tempfile.mkdtemp(prefix="tables_rules_", dir=ctx.workdir if os.path.isdir(ctx.workdir) else None)
        try:
            order = list(TOY_DRUGS)
            rows, dp, finals, f4, recs, tal = _toy_run(tmp, order)
            got = _named_sets(rows, finals)
            bad = {fid: sorted(got[fid] ^ TOY_WANT[fid]) for fid in NB_IDS if got[fid] != TOY_WANT[fid]}
            f4n = {rows[d]: int(f4[d].sum()) for d in range(len(rows)) if f4[d].any()}
            ok_f4 = f4n == TOY_F4
            ia, ib = rows.index(("Adrug", 0.5)), rows.index(("Bsource", 0.5))
            ok_f4_rule = bool(f4[ia, 0:60].all()) and not bool(f4[ia, 300])
            ip, iq = rows.index(("Pdrug", 5.0)), rows.index(("Qsource", 5.0))
            r = dp[(dp["dd"] == ip) & (dp["dd_b"] == iq)].iloc[0]
            ok_dk = int(r["dose_k"]) == 4 and rows[int(r["dose_k_dd"])] == ("Pdrug", 0.5) and int(r["dose_top_n"]) == 10
            ra = dp[(dp["dd"] == ia) & (dp["dd_b"] == ib)].iloc[0]
            ok_a = (int(ra["shared"]) == 40 and float(ra["share"]) == 1.0 and float(ra["top_share"]) == 1.0
                    and float(ra["other_share"]) == 0.0 and int(ra["cheb_min"]) == 1)
            ic = rows.index(("Cfar", 0.5))
            rc = dp[(dp["dd"] == ic) & (dp["dd_b"] == ib)].iloc[0]
            ok_far = int(rc["cheb_min"]) >= 3 and int(rc["orient_at_min"]) == 4 and tal[NB_IDS[0]]["n_set_far"] >= 1
            # reordered and renamed drugs: the same named sets
            rename = {n: f"X{i:02d}" for i, n in enumerate(sorted(TOY_DRUGS, reverse=True))}
            rows2, _dp2, finals2, f42, _r2, _t2 = _toy_run(tmp, list(reversed(order)))
            got2 = _named_sets(rows2, finals2)
            same = all(got2[fid] == got[fid] for fid in NB_IDS) and \
                {rows2[d]: int(f42[d].sum()) for d in range(len(rows2)) if f42[d].any()} == f4n
            renamed = {fid: {(rename[a], c, rename[b], e) for a, c, b, e in s} for fid, s in got.items()}
            same_renamed = all(len(renamed[fid]) == len(got[fid]) for fid in NB_IDS)
            # templates: every set record renders with numbers only
            texts, render_bad = 0, []
            for fid in NB_IDS:
                rec = recs[fid]
                fields = [c for c in rec.columns if c not in ("dd", "dd_b")]
                for _i, row in rec.iterrows():
                    txt = M.flags.render(fid, {c: row[c] for c in fields})
                    texts += 1
                    if M.common.banned_hits(txt) or re.search(r"[A-Za-z]{2,}\s*=\s*[A-Za-z]", txt):
                        render_bad.append(txt)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    ok = not bad and ok_f4 and ok_f4_rule and ok_dk and ok_a and ok_far and same and same_renamed and not render_bad
    return ok, (f"pair flags as planted: {not bad} {bad if bad else ''}; F4 tokens {f4n} (want {TOY_F4}); "
                f"dose_k at (P 5, Q 5) {int(r['dose_k'])} from {rows[int(r['dose_k_dd'])]}; copy pair shared "
                f"{int(ra['shared'])} share {float(ra['share']):g}; far pair cheb {int(rc['cheb_min'])} (far set "
                f"{tal[NB_IDS[0]]['n_set_far']}); reordered drugs same: {same}; {texts} records rendered, "
                f"bad texts {render_bad[:2]}")


def flags_registry_part(ctx):
    """Every entry of the tables registry part valid (flags.check_entry), templates <= 300 characters, no banned word
    in templates and definitions; flags.threshold is called only inside the four flag functions."""
    M = _mods()
    path = os.path.join(REPO, "tahoemap", "data", "flags", "tables.json")
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    entries = raw if isinstance(raw, list) else raw.get("flags", raw)
    entries = list(entries.values()) if isinstance(entries, dict) else list(entries)
    probs, long_t, words = [], [], []
    for e in entries:
        probs += M.flags.check_entry(e, "tables")
        t = str(e.get("template", ""))
        if len(t) > 300:
            long_t.append(e.get("id"))
        texts = [t, str(e.get("definition", "")), str(e.get("rule", ""))]
        texts += [str(v.get("definition", "")) for v in (e.get("thresholds") or {}).values() if isinstance(v, dict)]
        texts += [str(v.get("definition", "")) for v in (e.get("fields") or {}).values() if isinstance(v, dict)]
        for x in texts:
            words += [h[0] for h in M.common.banned_hits(x)]
    src = open(os.path.join(REPO, "tahoemap", "tables.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    outside = []

    def visit(node, fn):
        for ch in ast.iter_child_nodes(node):
            f = ch.name if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
            if isinstance(ch, ast.Call) and isinstance(ch.func, ast.Attribute) and ch.func.attr == "threshold" and \
                    isinstance(ch.func.value, ast.Name) and ch.func.value.id == "flags" and fn not in FLAG_FUNCTIONS:
                outside.append((fn, ch.lineno))
            visit(ch, f)
    visit(tree, None)
    ids = M.flags.ids(stage="tables")
    ok = not probs and not long_t and not words and not outside and len(entries) == 12
    return ok, (f"{len(entries)} entries; problems {probs[:3]}; templates over 300: {long_t}; banned words "
                f"{words[:5]}; flags.threshold outside the flag functions: {outside}; registry ids of stage tables "
                f"{len(ids)}")


# ============================================================================================ output checks
def row_counts(ctx):
    """rows = D*G, G*L, D*L, G, D, DR, L, P, VP, N, P*(P-1)/2, sum n_p*(n_p - 1), 2*D (TESTS-34)."""
    F = _fix(ctx)
    d = F.dims()
    G, D, L, P, N, DR, VP = (int(d[k]) for k in ("G", "D", "L", "P", "N", "DR", "VP"))
    wells = F.pq(f"{TB}/wells.parquet", ["w", "plate"])
    n_p = wells.groupby("plate").size().to_numpy(np.int64)
    want = {"gene_dd": D * G, "line_effects": G * L, "drug_line_response": D * L, "genes": G, "drugdoses": D,
            "drugs": DR, "lines": L, "plates": P, "plate_dose_groups": VP, "wells": N,
            "plate_pairs": P * (P - 1) // 2, "well_pairs": int((n_p * (n_p - 1)).sum()), "gmt_sets": 2 * D}
    got = {k: int(pq.ParquetFile(F.p(f"{TB}/{k}.parquet")).metadata.num_rows) for k in want}
    bad = {k: (got[k], want[k]) for k in want if got[k] != want[k]}
    return not bad, f"{len(want)} files; differing (got, want): {bad}; G {G} D {D} L {L} P {P} N {N}"


def calls_copied(ctx):
    """gene_dd call / call_unscaled equal DD_call / DD_call_unscaled; genes n_dd_up / n_dd_down and core's
    drugdoses n_genes_up / n_genes_down equal the column / row sums; each GMT set has that many members; info.json
    gmt counts the sets, members and empty sets of each file."""
    F = _fix(ctx)
    gd = F.pq(f"{TB}/gene_dd.parquet", ["col", "dd", "call", "call_unscaled"])
    c = gd["col"].to_numpy(np.int64)
    d = gd["dd"].to_numpy(np.int64)
    call = F.npy(f"{FX}/DD_call.npy", np.int8)
    callu = F.npy(f"{FX}/DD_call_unscaled.npy", np.int8)
    ok_c = bool((gd["call"].to_numpy(np.int8) == call[d, c]).all()) and \
        bool((gd["call_unscaled"].to_numpy(np.int8) == callu[d, c]).all())
    g = F.pq(f"{TB}/genes.parquet", ["col", "n_dd_up", "n_dd_down", "n_dd_up_unscaled", "n_dd_down_unscaled"])
    gc = g["col"].to_numpy(np.int64)
    ok_g = bool((g["n_dd_up"].to_numpy() == (call == 1).sum(axis=0)[gc]).all()) and \
        bool((g["n_dd_down"].to_numpy() == (call == -1).sum(axis=0)[gc]).all()) and \
        bool((g["n_dd_up_unscaled"].to_numpy() == (callu == 1).sum(axis=0)[gc]).all()) and \
        bool((g["n_dd_down_unscaled"].to_numpy() == (callu == -1).sum(axis=0)[gc]).all())
    core = pd.read_parquet(F.p(f"{FX}/drugdoses.parquet"), columns=["dd", "n_genes_up", "n_genes_down"])
    cd = core["dd"].to_numpy(np.int64)
    ok_d = bool((core["n_genes_up"].to_numpy() == (call == 1).sum(axis=1)[cd]).all()) and \
        bool((core["n_genes_down"].to_numpy() == (call == -1).sum(axis=1)[cd]).all())
    bad_gmt = 0
    gmt_info = F.info().get("gmt") or {}
    bad_info = []
    for name, arr in (("drugdose_signatures.gmt", call), ("drugdose_signatures_unscaled.gmt", callu)):
        with open(F.p(f"{TB}/{name}"), encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        lines = [x for x in lines if x]
        gi = gmt_info.get(name[:-4]) or {}
        n_mem_all = sum(len(x.split("\t")) - 2 for x in lines)
        n_empty = sum(1 for x in lines if len(x.split("\t")) == 2)
        if (gi.get("sets"), gi.get("members_total"), gi.get("sets_empty")) != (len(lines), n_mem_all, n_empty):
            bad_info.append((name, gi, len(lines), n_mem_all, n_empty))
        for i, ln in enumerate(lines):
            parts = ln.split("\t")
            dd_, sign = i // 2, (1 if i % 2 == 0 else -1)
            want_name = f"dd{dd_:05d}_{'up' if sign == 1 else 'down'}"
            n_mem = len(parts) - 2
            if parts[0] != want_name or n_mem != int((arr[dd_] == sign).sum()):
                bad_gmt += 1
    gs = F.pq(f"{TB}/gmt_sets.parquet", ["dd", "call_sign", "n_members", "n_members_unscaled"])
    gsd = gs["dd"].to_numpy(np.int64)
    sg = gs["call_sign"].to_numpy(np.int64)
    ok_s = bool((gs["n_members"].to_numpy() == (call[gsd] == sg[:, None]).sum(axis=1)).all()) and \
        bool((gs["n_members_unscaled"].to_numpy() == (callu[gsd] == sg[:, None]).sum(axis=1)).all())
    ok = ok_c and ok_g and ok_d and bad_gmt == 0 and ok_s and not bad_info
    return ok, (f"calls copied {ok_c}; genes counts {ok_g}; core drugdoses counts {ok_d}; GMT lines with another "
                f"name or size {bad_gmt}; info.json gmt sets / members_total / sets_empty differing from the files "
                f"{bad_info}; gmt_sets sizes {ok_s}; {len(gd):,} gene_dd rows")


def line_counts_unmasked(ctx):
    """n_lines_with_value = finite per-line z of the slab (no line masked by core's line flags); len(lines_up_keys)
    = n_lines_up; the lists in per-line z order (up: descending, down: ascending), ties by line key; sum over lines
    of line_effects n_dd_with_value = sum over dd of gene_dd n_lines_with_value; the same for drug_line_response."""
    F = _fix(ctx)
    M = _mods()
    Z = F.npy("tensor/DDL_z.npy", np.float32)          # G x D x L
    X = F.npy("tensor/DDL_lfc.npy", np.float32)
    gd = F.pq(f"{TB}/gene_dd.parquet", ["col", "dd", "n_lines_with_value", "n_lines_up", "n_lines_down",
                                        "lines_up_keys", "lines_down_keys"])
    c = gd["col"].to_numpy(np.int64)
    d = gd["dd"].to_numpy(np.int64)
    fin = np.isfinite(Z)
    ok_n = bool((gd["n_lines_with_value"].to_numpy(np.int64) == fin.sum(axis=2)[c, d]).all())
    with np.errstate(invalid="ignore"):
        up2 = (Z >= M.T.LINE_Z) & (X >= M.T.LFC_MIN)
        dn2 = (Z <= -M.T.LINE_Z) & (X <= -M.T.LFC_MIN)
    ok_up = bool((gd["n_lines_up"].to_numpy(np.int64) == up2.sum(axis=2)[c, d]).all())
    ok_dn = bool((gd["n_lines_down"].to_numpy(np.int64) == dn2.sum(axis=2)[c, d]).all())
    lens = np.array([len(x) for x in gd["lines_up_keys"]])
    ok_len = bool((lens == gd["n_lines_up"].to_numpy()).all())
    bad_order = 0
    sel = np.flatnonzero(lens > 1)
    for i in sel[:5000]:
        ks = np.asarray(gd["lines_up_keys"].iloc[i], dtype=np.int64)
        zz = Z[c[i], d[i], ks].astype(np.float64)
        want = np.lexsort((ks, -zz))
        if not np.array_equal(want, np.arange(ks.size)):
            bad_order += 1
    le = F.pq(f"{TB}/line_effects.parquet", ["n_dd_with_value"])
    dl = F.pq(f"{TB}/drug_line_response.parquet", ["n_genes_with_value"])
    tot = int(gd["n_lines_with_value"].sum())
    ok_sum = int(le["n_dd_with_value"].sum()) == tot and int(dl["n_genes_with_value"].sum()) == tot
    ok = ok_n and ok_up and ok_dn and ok_len and bad_order == 0 and ok_sum
    return ok, (f"n_lines_with_value = finite values {ok_n}; n_lines_up / down by the rule {ok_up} / {ok_dn}; list "
                f"lengths {ok_len}; lists out of z / key order {bad_order} of {min(sel.size, 5000)}; sums over lines "
                f"and genes equal ({tot:,}): {ok_sum}")


# D1 twin rules 2 and 3 (20-tables 2.1): every count of calls and every summary chosen by value has an unscaled twin
TWIN_RULE_UNITS = {
    "gene_dd": ("lines_up_keys", "lines_down_keys", "n_lines_up", "n_lines_down"),
    "line_effects": ("best_up_dd", "best_down_dd", "best_up_z", "best_down_z", "n_dd_up", "n_dd_down"),
    "drug_line_top": ("n_cells_passing",),
    "drugdoses": ("top_up_cols", "top_down_cols", "top_up_z", "top_down_z", "top_up_lfc", "top_down_lfc"),
    "drugs": ("max_called", "best_dd", "n_doses_active", "lowest_active_dose_index", "n_called_by_dose"),
    "genes": ("best_up_dd", "best_down_dd", "n_dd_up", "n_dd_down"),
    "drug_line_response": ("n_up", "n_down", "n_genes", "sel_z"),
}


def _twin_names(c):
    """Accepted names of the unscaled / W0 twin of a column."""
    out = {f"{c}_unscaled", f"{c}_W0"}
    for stem in ("_dd", "_cols", "_z"):
        if c.endswith(stem):
            out.add(c[:-len(stem)] + "_unscaled" + stem)
    if c.endswith("_lfc"):
        out.add(c + "_W0")
    return out


def unscaled_twins(ctx):
    """TABLES-R2 (D1; 20-tables 2.1 twin rules 1-3): (a) the schema declares a twin beside every unit of
    TWIN_RULE_UNITS; (b) on the fixture, the twins are recomputed from the unscaled inputs: line_effects
    best_*_unscaled_* (argmax of DDL_z_unscaled over upTu / dnTu, first in dd order), gene_dd
    lines_*_keys_unscaled (up2u / dn2u in z_unscaled order, then line), drug_line_top n_cells_passing_unscaled,
    drugdoses top_*_unscaled_cols (keys.top_k of z_unscaled over call_unscaled) and the twin values at top_*_cols,
    drugs *_unscaled from n_called_by_dose_unscaled."""
    M = _mods()
    probs = []
    for f, units in TWIN_RULE_UNITS.items():
        sp = M.schema.spec_for(f"{TB}/{f}.parquet")
        names = {c.name for c in sp.columns}
        for u in units:
            if u in names and not (_twin_names(u) & names):
                probs.append(f"{f}.{u}: no twin among {sorted(_twin_names(u))}")
    F = _fix(ctx)
    t = float(F.info()["line_z_threshold"])
    Zu = F.npy("tensor/DDL_z_unscaled.npy", np.float32)
    X = F.npy("tensor/DDL_lfc.npy", np.float32)
    G, D, L = Zu.shape
    le = F.pq(f"{TB}/line_effects.parquet")
    n_diff = {}
    with np.errstate(invalid="ignore"):
        for side, sg in (("up", 1.0), ("down", -1.0)):
            m = (sg * Zu >= t) & (sg * X >= M.T.STRONG_LFC)                   # (G, D, L)
            S = np.where(m, sg * Zu, -np.inf)
            b = np.argmax(S, axis=1)                                         # (G, L)
            mx = np.max(S, axis=1)
            has = np.isfinite(mx)
            want = np.where(has, b, -1).ravel()
            tied = np.where(has, (S == mx[:, None, :]).sum(axis=1) - 1, 0).ravel()
            got = le[f"best_{side}_unscaled_dd"].to_numpy(np.int64)
            if not np.array_equal(got, want):
                probs.append(f"line_effects best_{side}_unscaled_dd: {int((got != want).sum())} rows differ")
            if not np.array_equal(le[f"best_{side}_unscaled_n_tied"].to_numpy(np.int64), tied):
                probs.append(f"line_effects best_{side}_unscaled_n_tied differs")
            zz = np.where(has, np.take_along_axis(Zu, np.maximum(b, 0)[:, None, :], axis=1)[:, 0, :], np.nan).ravel()
            if not np.array_equal(le[f"best_{side}_unscaled_z"].to_numpy(np.float32), zz.astype(np.float32),
                                  equal_nan=True):
                probs.append(f"line_effects best_{side}_unscaled_z differs")
            n_diff[f"line_effects best_{side}"] = int((le[f"best_{side}_dd"].to_numpy(np.int64) != got).sum())
    gd = F.pq(f"{TB}/gene_dd.parquet", ["col", "dd", "n_lines_up_unscaled", "n_lines_down_unscaled",
                                        "lines_up_keys", "lines_up_keys_unscaled", "lines_down_keys_unscaled"])
    c, d = gd["col"].to_numpy(np.int64), gd["dd"].to_numpy(np.int64)
    rng = np.random.default_rng(0)
    for side, sg in (("up", 1.0), ("down", -1.0)):
        lens = np.array([len(x) for x in gd[f"lines_{side}_keys_unscaled"]])
        if not np.array_equal(lens, gd[f"n_lines_{side}_unscaled"].to_numpy(np.int64)):
            probs.append(f"gene_dd lines_{side}_keys_unscaled: lengths differ from n_lines_{side}_unscaled")
        idx = np.flatnonzero(lens > 0)
        for i in rng.choice(idx, size=min(idx.size, 4000), replace=False) if idx.size else []:
            with np.errstate(invalid="ignore"):
                zz = Zu[c[i], d[i]].astype(np.float64)
                ok = (sg * zz >= M.T.LINE_Z) & (sg * X[c[i], d[i]] >= M.T.LFC_MIN)
            ks = np.flatnonzero(ok)
            want = ks[np.lexsort((ks, -sg * zz[ks]))]
            if not np.array_equal(np.asarray(gd[f"lines_{side}_keys_unscaled"].iloc[i]), want):
                probs.append(f"gene_dd lines_{side}_keys_unscaled at row {i}: "
                             f"{list(gd[f'lines_{side}_keys_unscaled'].iloc[i])} vs {list(want)}")
                break
    n_diff["gene_dd lines_up_keys"] = int(sum(not np.array_equal(a, b) for a, b in
                                              zip(gd["lines_up_keys"], gd["lines_up_keys_unscaled"])))
    dlt = F.pq(f"{TB}/drug_line_top.parquet", ["col", "direction", "n_cells_passing", "n_cells_passing_unscaled"])
    with np.errstate(invalid="ignore"):
        Zf = Zu.reshape(G, D * L).astype(np.float64)
        nu = {"up": (Zf >= t).sum(axis=1), "down": (-Zf >= t).sum(axis=1)}
    want = np.array([nu[r][g] for g, r in zip(dlt["col"].to_numpy(np.int64), dlt["direction"].astype(str))])
    if not np.array_equal(dlt["n_cells_passing_unscaled"].to_numpy(np.int64), want):
        probs.append("drug_line_top n_cells_passing_unscaled differs from the count on DDL_z_unscaled")
    n_diff["drug_line_top n_cells_passing"] = int((dlt["n_cells_passing"] != dlt["n_cells_passing_unscaled"]).sum())
    zu = F.npy(f"{FX}/DD_z_unscaled.npy", np.float32)
    l0 = F.npy(f"{FX}/DD_lfc_W0.npy", np.float32)
    cu = F.npy(f"{FX}/DD_call_unscaled.npy", np.int8)
    dd = F.pq(f"{TB}/drugdoses.parquet")
    cols = np.arange(zu.shape[1], dtype=np.int64)
    bad_dd = 0
    for i in range(len(dd)):
        for side, sg in (("up", 1), ("down", -1)):
            tc = np.asarray(dd[f"top_{side}_cols"].iloc[i], dtype=np.int64)
            if not (np.array_equal(np.asarray(dd[f"top_{side}_z_unscaled"].iloc[i]), zu[i, tc])
                    and np.array_equal(np.asarray(dd[f"top_{side}_lfc_W0"].iloc[i]), l0[i, tc])):
                bad_dd += 1
            called = np.flatnonzero(cu[i] == sg)
            ix, tb, _ = M.keys.top_k(zu[i, called].astype(np.float64), M.T.TOP_GENES, key=cols[called],
                                     descending=sg > 0)
            if not (np.array_equal(np.asarray(dd[f"top_{side}_unscaled_cols"].iloc[i]), called[ix])
                    and int(dd[f"top_{side}_unscaled_n_tied_beyond"].iloc[i]) == int(tb)
                    and np.array_equal(np.asarray(dd[f"top_{side}_unscaled_z"].iloc[i]), zu[i, called[ix]])):
                bad_dd += 1
    if bad_dd:
        probs.append(f"drugdoses: {bad_dd} top lists differ from the unscaled rule")
    n_diff["drugdoses first top_up col"] = int(sum(
        len(a) > 0 and len(b) > 0 and a[0] != b[0] for a, b in zip(dd["top_up_cols"], dd["top_up_unscaled_cols"])))
    dr = F.pq(f"{TB}/drugs.parquet")
    conc = dd["conc"].to_numpy(np.float64)
    bad_dr = 0
    for i in range(len(dr)):
        ds = np.asarray(dr["dds"].iloc[i], dtype=np.int64)
        want = M.T._dose_summary(ds, np.asarray(dr["n_called_by_dose_unscaled"].iloc[i], dtype=np.int64), conc)
        got = tuple(int(dr[k].iloc[i]) for k in ("max_called_unscaled", "best_dd_unscaled", "best_dd_unscaled_n_tied",
                                                 "n_doses_active_unscaled", "lowest_active_dose_index_unscaled"))
        bad_dr += int(got != tuple(int(x) for x in want))
    if bad_dr:
        probs.append(f"drugs: {bad_dr} rows differ from the summary of n_called_by_dose_unscaled")
    n_diff["drugs max_called"] = int((dr["max_called"] != dr["max_called_unscaled"]).sum())
    return not probs, f"{probs[:6]}; twins that differ from the corrected choice (rows): {n_diff}"


def _raisers(truth, symbol):
    """Planted raisers of a token at the top dose (truth planted_drug_effects_top_dose, gene sets, TOP2 poisons)."""
    sets = (truth.get("extra_not_in_panel_spec") or {}).get("synthetic gene sets") or {}
    gsets = dict(truth.get("gene_sets") or {})
    in_sets = [k for k, v in {**gsets, **sets}.items() if isinstance(v, (list, tuple)) and symbol in v]
    out = set()
    for k, v in (truth.get("planted_drug_effects_top_dose") or {}).items():
        text = str(v)
        if re.search(rf"(?<![A-Za-z0-9_]){re.escape(symbol)}(?![A-Za-z0-9_])", text) or \
                any(re.search(rf"(?<![A-Za-z0-9_]){re.escape(s)}(?![A-Za-z0-9_])", text) for s in in_sets):
            out |= set(k.split("|"))
    t2 = (truth.get("direction") or {}).get("top2_poisons") or {}
    if symbol in (t2.get("genes") or []):
        out |= set(t2.get("drugs") or [])
    return out


def planted_best_raiser(ctx):
    """CDKN1A and HMOX1: genes best_up_dd is a planted raiser at the top dose, and best_up_z is the largest z over the
    token's drug-doses with call +1 (TESTS-32)."""
    F = _fix(ctx)
    g = F.pq(f"{TB}/genes.parquet", ["col", "best_up_dd", "best_up_z"]).set_index("col")
    gd = F.pq(f"{TB}/gene_dd.parquet", ["col", "dd", "z", "call"])
    res, ok = [], True
    for sym in ("CDKN1A", "HMOX1"):
        c = F.col_of(sym)
        allowed = {str(F.planted.label("drug", "drug", x)) for x in _raisers(F.truth, sym)}
        b = int(g.loc[c, "best_up_dd"])
        rows = gd[(gd["col"] == c) & (gd["call"] == 1)]
        zmax = float(rows["z"].max()) if len(rows) else float("nan")
        name = F.dd_name(b) if b >= 0 else "-"
        drug = name.rsplit(" ", 1)[0]
        good = b >= 0 and drug in allowed and float(F.dds().set_index("dd").loc[b, "conc"]) == 5.0 and \
            float(g.loc[c, "best_up_z"]) == zmax
        ok &= good
        res.append(f"{sym}: best_up_dd {name} (z {float(g.loc[c, 'best_up_z']):.3g}, max {zmax:.3g}); planted "
                   f"raisers {len(allowed)}")
    return ok, "; ".join(res)


def planted_lowered_rank(ctx):
    """FTH1 and FTL: the planted lowering drug-dose (Ciclopirox 5 uM) ranks first by z among all gene_dd rows of the
    token (TESTS-33)."""
    F = _fix(ctx)
    gd = F.pq(f"{TB}/gene_dd.parquet", ["col", "dd", "z"])
    d0 = F.dd_of("Ciclopirox", 5.0)
    res, ok = [], True
    for sym in ("FTH1", "FTL"):
        c = F.col_of(sym)
        r = gd[gd["col"] == c].sort_values(["z", "dd"])
        first = int(r["dd"].iloc[0])
        ok &= first == d0
        res.append(f"{sym}: first {F.dd_name(first)} (z {float(r['z'].iloc[0]):.3g}); second "
                   f"{F.dd_name(int(r['dd'].iloc[1]))} ({float(r['z'].iloc[1]):.3g})")
    return ok, "; ".join(res)


def drug_line_top_k_of_n(ctx):
    """Per (token, direction): min(TOP_CELLS, N) rows with N = cells with direction x per-line z >= t; the rows are
    the first by (value desc, dd * L + line); every omitted passing cell has a smaller value or a larger key; rank is
    the competition rank (TESTS-35)."""
    F = _fix(ctx)
    M = _mods()
    t = float(F.info()["line_z_threshold"])
    Z = F.npy("tensor/DDL_z.npy", np.float32)
    G, D, L = Z.shape
    top = F.pq(f"{TB}/drug_line_top.parquet", ["col", "direction", "rank", "dd", "line", "n_cells_passing",
                                               "n_tied_beyond"])
    K = M.T.TOP_CELLS
    bad, n_groups = [], 0
    grp = {k: v for k, v in top.groupby(["col", "direction"], sort=False)}
    for col in range(G):
        for direction, s in (("up", 1.0), ("down", -1.0)):
            v = (s * Z[col].astype(np.float64)).reshape(-1)
            with np.errstate(invalid="ignore"):
                cand = np.flatnonzero(v >= t)
            sub = grp.get((col, direction))
            if cand.size == 0:
                if sub is not None and len(sub):
                    bad.append((col, direction, "rows without a passing cell"))
                continue
            n_groups += 1
            order = cand[np.lexsort((cand, -v[cand]))]
            k = min(K, cand.size)
            want = order[:k]
            if sub is None or len(sub) != k:
                bad.append((col, direction, f"{0 if sub is None else len(sub)} rows, want {k}"))
                continue
            gotk = sub["dd"].to_numpy(np.int64) * L + sub["line"].to_numpy(np.int64)
            if set(gotk.tolist()) != set(want.tolist()) or int(sub["n_cells_passing"].iloc[0]) != cand.size:
                bad.append((col, direction, "cells differ"))
                continue
            vals = v[gotk]
            rank = 1 + np.array([(v[cand] > x).sum() for x in vals])
            if not np.array_equal(rank, sub["rank"].to_numpy(np.int64)):
                bad.append((col, direction, "rank"))
            if k < cand.size:
                kth = v[order[k - 1]]
                if int(sub["n_tied_beyond"].iloc[0]) != int((v[order[k:]] == kth).sum()):
                    bad.append((col, direction, "n_tied_beyond"))
    return not bad, f"{n_groups} (token, direction) groups with passing cells, t {t:g}; problems {bad[:4]}"


def abundance_flag_counts(ctx):
    """lines n_dd_abundance_flag and n_dd_sel_flag = the column sums of the F6 / F5 masks; F6 = abundance_z <=
    abundance_z_max on drug_line_response (no other flag enters) (TESTS-37)."""
    F = _fix(ctx)
    M = _mods()
    m6, m5 = F.mask(F6), F.mask(F5)
    ln = F.pq(f"{TB}/lines.parquet", ["line", "n_dd_abundance_flag", "n_dd_sel_flag"]).sort_values("line")
    ok_c = bool((ln["n_dd_abundance_flag"].to_numpy() == m6.sum(axis=0)).all()) and \
        bool((ln["n_dd_sel_flag"].to_numpy() == m5.sum(axis=0)).all())
    dl = F.pq(f"{TB}/drug_line_response.parquet", ["dd", "line", "abundance_z"])
    D, L = m6.shape
    az = np.full((D, L), np.nan)
    az[dl["dd"].to_numpy(np.int64), dl["line"].to_numpy(np.int64)] = dl["abundance_z"].to_numpy(np.float64)
    th = M.flags.threshold(F6, "abundance_z_max")
    with np.errstate(invalid="ignore"):
        rule = az <= th
    mode = M.flags.mode()
    ok_r = bool(np.array_equal(rule, m6)) if mode == "normal" else True
    return ok_c and ok_r, (f"line counts = mask column sums {ok_c} (F6 set {int(m6.sum())}, F5 set {int(m5.sum())}); "
                           f"F6 = abundance_z <= {th:g}: {ok_r} (flags mode {mode})")


def _nb_truth(F):
    nb = F.planted.section("neighbour_copy")
    return nb


def _pair_flags(F, a, b):
    out = {}
    for fid in NB_IDS:
        m = F.mask(fid)
        out[fid] = bool(m[a, b])
    return out


def nb_planted_copy(ctx):
    """The planted copy (truth neighbour_copy: dst at 0.5 uM next to src at 0.5 uM) has F7 and F8 at (dst, src) with
    shared and share in the F7 record; the source (as dd) and the copy drugs' other doses set no F8, F9 or F10 (the
    e1e107c tiers) and the copies' other doses no pair flag (TESTS-52)."""
    F = _fix(ctx)
    nb = _nb_truth(F)
    dose, top = float(nb["dose_dst"]), float(nb["dose_top"])
    dst, src = F.dd_of(nb["dst"], dose), F.dd_of(nb["src"], dose)
    pf = _pair_flags(F, dst, src)
    rec = _mods().flags.read_set(F.out, NB_IDS[0])
    r = rec[(rec["dd"] == dst) & (rec["dd_b"] == src)]
    ok_rec = len(r) == 1 and int(r["shared"].iloc[0]) >= 10 and float(r["share"].iloc[0]) >= 0.5
    masks = {fid: F.mask(fid) for fid in NB_IDS}
    dds = F.dds()
    src_rows = dds.index[dds["drug"].astype(str) == str(F.planted.label("drug", "drug", nb["src"]))].tolist()
    src_dd = dds.loc[src_rows, "dd"].astype(int).tolist()
    tiers = NB_IDS[1:4]
    src_bad = [(F.dd_name(d), fid) for d in src_dd for fid in tiers if masks[fid][d].any()]
    other = []
    for drug, keep in ((nb["dst"], dose), (nb["top_dst"], top)):
        lab = str(F.planted.label("drug", "drug", drug))
        for _i, row in dds[dds["drug"].astype(str) == lab].iterrows():
            if float(row["conc"]) != keep:
                d = int(row["dd"])
                other += [(F.dd_name(d), fid) for fid in NB_IDS if masks[fid][d].any()]
    src_any = [(F.dd_name(d), fid) for d in src_dd for fid in (NB_IDS[0], NB_IDS[4]) if masks[fid][d].any()]
    ok = pf[NB_IDS[0]] and pf[NB_IDS[1]] and ok_rec and not src_bad and not other
    return ok, (f"({F.dd_name(dst)}, {F.dd_name(src)}): {[k for k, v in pf.items() if v]}; record shared "
                f"{int(r['shared'].iloc[0]) if len(r) else '-'} share {float(r['share'].iloc[0]) if len(r) else '-'}; "
                f"source with F8-F10: {src_bad}; copies' other doses with a pair flag: {other}; source with F7 / F11 "
                f"(the F7 rule with nsig_b == nsig_a, both orders): {src_any}")


def nb_gene_flag(ctx):
    """F4 at the planted copy (dst 0.5 uM): set exactly on the tokens where a partner of F8 / F9 (or F11 and F8 / F9
    reversed) moves the token the same way with abs(z) >= partner_z_abs_min; set on copied tokens (truth genes_up /
    genes_down) and on no other token of that row that the source does not move (TESTS-52)."""
    F = _fix(ctx)
    M = _mods()
    nb = _nb_truth(F)
    dst = F.dd_of(nb["dst"], float(nb["dose_dst"]))
    f4 = F.mask(F4)
    f8, f9, f11 = F.mask(NB_IDS[1]), F.mask(NB_IDS[2]), F.mask(NB_IDS[4])
    f89 = f8 | f9
    part = f89 | (f11 & f89).T
    z = F.npy(f"{FX}/DD_z.npy", np.float64)
    zmin = M.flags.threshold(F4, "partner_z_abs_min")
    bad_rows = 0
    for d in np.flatnonzero(part.any(axis=1) | f4.any(axis=1)):
        es = np.flatnonzero(part[d])
        sd = np.sign(np.nan_to_num(z[d]))
        if es.size:
            ze = np.nan_to_num(z[es])
            want = ((np.sign(ze) == sd[None, :]) & (np.abs(ze) >= zmin)).any(axis=0) & (sd != 0)
        else:
            want = np.zeros(z.shape[1], bool)
        if M.flags.mode() == "normal" and not np.array_equal(want, f4[d]):
            bad_rows += 1
    copied = [F.col_of(s) for s in list(nb["genes_up"]) + list(nb["genes_down"])]
    n_copied = int(f4[dst, copied].sum())
    return bad_rows == 0 and n_copied >= len(copied) // 2, (
        f"F4 rows differing from the rule {bad_rows}; at {F.dd_name(dst)}: {int(f4[dst].sum())} tokens set, "
        f"{n_copied} of the {len(copied)} copied tokens")


def nb_top_dose(ctx):
    """The top-dose copy (truth top_dst at 5 uM next to src at 5 uM) has F7 and F9 (TESTS-52)."""
    F = _fix(ctx)
    nb = _nb_truth(F)
    top = float(nb["dose_top"])
    a, b = F.dd_of(nb["top_dst"], top), F.dd_of(nb["src"], top)
    pf = _pair_flags(F, a, b)
    return pf[NB_IDS[0]] and pf[NB_IDS[2]] and not pf[NB_IDS[3]], \
        f"({F.dd_name(a)}, {F.dd_name(b)}): {[k for k, v in pf.items() if v]}"


def nb_tallies(ctx):
    """info.json neighbour_flags: n_set = the mask sums, n_judged_touching = dd_pairs with cheb_min 1, by_orient sums
    to the pairs judged; drugdoses n_touching_flagged counts the F7 partners."""
    F = _fix(ctx)
    inf = F.info().get("neighbour_flags") or {}
    dp = F.pq(f"{TB}/dd_pairs.parquet", ["dd", "dd_b", "cheb_min", "orient_at_min"])
    n_t = int((dp["cheb_min"] == 1).sum())
    bad = []
    for fid in NB_IDS:
        rec = inf.get(fid) or {}
        m = F.mask(fid)
        if rec.get("n_set") != int(m.sum()) or rec.get("n_judged_touching") != n_t:
            bad.append(fid)
        bo = rec.get("by_orient") or {}
        if sum(int(v["judged"]) for v in bo.values()) != int((dp["orient_at_min"] >= 0).sum()):
            bad.append(fid + ":by_orient")
    return not bad, f"{len(NB_IDS)} pair flags; touching pairs {n_t}; problems {bad}"


def nb_dose_k(ctx):
    """The tables plant nb_dose_k (truth plants.tables.nb_dose_k): (X 5 uM, Y 5 uM) has F7 and F10 with dose_k >=
    dose_k_min from X's lower dose, and no F9 (TESTS-114)."""
    F = _fix(ctx)
    pl = ((F.truth.get("plants") or {}).get("tables") or {}).get("nb_dose_k") or {}
    if not pl:
        raise H.Skip("the truth file has no plants.tables.nb_dose_k (data made without tests/synth_plants/tables.py)")
    sec = F.planted.section("plants")["tables"]["nb_dose_k"]
    a, b = F.dd_of(sec["drug"], float(sec["dose_top"])), F.dd_of(sec["src"], float(sec["dose_top"]))
    low = F.dd_of(sec["drug"], float(sec["dose_low"]))
    pf = _pair_flags(F, a, b)
    dp = F.pq(f"{TB}/dd_pairs.parquet", ["dd", "dd_b", "dose_k", "dose_k_dd", "dose_top_n", "other_share"])
    r = dp[(dp["dd"] == a) & (dp["dd_b"] == b)]
    k = int(r["dose_k"].iloc[0]) if len(r) else -1
    kmin = _mods().flags.threshold(NB_IDS[3], "dose_k_min")
    ok = pf[NB_IDS[0]] and pf[NB_IDS[3]] and not pf[NB_IDS[2]] and k >= kmin and len(r) and \
        int(r["dose_k_dd"].iloc[0]) == low
    return bool(ok), (f"({F.dd_name(a)}, {F.dd_name(b)}): {[x for x, v in pf.items() if v]}; dose_k {k} (planted "
                      f"{sec.get('expected_dose_k')}) from {F.dd_name(int(r['dose_k_dd'].iloc[0])) if len(r) else '-'};"
                      f" other_share {float(r['other_share'].iloc[0]) if len(r) else '-'}")


def selectivity_rule(ctx):
    """drug_line_response rel_log2 = log2((n_genes + 1) / (line median + 1)), sel_z = (rel - dd median) /
    max(1.4826 MAD, SEL_MAD_FLOOR) over measured lines (an independent np.nanmedian computation); F5 = measured and
    sel_z >= sel_z_min and n_genes >= n_genes_min (TESTS-92)."""
    F = _fix(ctx)
    M = _mods()
    dl = F.pq(f"{TB}/drug_line_response.parquet", ["dd", "line", "measured", "n_genes", "rel_log2", "sel_z"])
    D, L = int(F.dims()["D"]), int(F.dims()["L"])
    meas = np.zeros((D, L), bool)
    ng = np.full((D, L), np.nan)
    d, ln = dl["dd"].to_numpy(np.int64), dl["line"].to_numpy(np.int64)
    meas[d, ln] = dl["measured"].to_numpy(bool)
    ng[d, ln] = np.where(meas[d, ln], dl["n_genes"].to_numpy(np.float64), np.nan)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        lmed = np.nanmedian(ng, axis=0)
        rel = np.log2((ng + 1.0) / (lmed[None, :] + 1.0))
        med = np.nanmedian(rel, axis=1)
        mad = np.nanmedian(np.abs(rel - med[:, None]), axis=1)
        sel = (rel - med[:, None]) / np.maximum(1.4826 * np.nan_to_num(mad), M.T.SEL_MAD_FLOOR)[:, None]
    sel = np.where(meas, sel, np.nan)
    got_rel = np.full((D, L), np.nan)
    got_sel = np.full((D, L), np.nan)
    got_rel[d, ln] = dl["rel_log2"].to_numpy(np.float64)
    got_sel[d, ln] = dl["sel_z"].to_numpy(np.float64)
    ok_r = bool(np.allclose(np.where(meas, got_rel, 0), np.where(meas, rel, 0), atol=1e-5, equal_nan=True))
    ok_s = bool(np.allclose(np.nan_to_num(got_sel, nan=-999), np.nan_to_num(sel, nan=-999), atol=1e-4))
    sz = M.flags.threshold(F5, "sel_z_min")
    ngm = M.flags.threshold(F5, "n_genes_min")
    ngw = np.zeros((D, L))
    ngw[d, ln] = dl["n_genes"].to_numpy(np.float64)
    with np.errstate(invalid="ignore"):
        rule = meas & (got_sel >= sz) & (ngw >= ngm)
    m5 = F.mask(F5)
    ok_f = bool(np.array_equal(rule, m5)) if M.flags.mode() == "normal" else True
    return ok_r and ok_s and ok_f, (f"rel_log2 by the formula {ok_r}; sel_z {ok_s}; F5 = its rule {ok_f} "
                                    f"({int(m5.sum())} set)")


def selectivity_planted(ctx):
    """The planted KRAS-line drug (truth direction.kras_g12_selectivity) at each planted dose: F5 set in at least 4
    of the planted lines and in at most 1 other line (TESTS-60, TESTS-61)."""
    F = _fix(ctx)
    kr = (F.planted.section("direction") or {}).get("kras_g12_selectivity")
    if not kr:
        raise H.Skip("the truth file has no direction.kras_g12_selectivity")
    m5 = F.mask(F5)
    klines = {F.line_of(n) for n in kr["lines"]} - {None}
    res, ok = [], True
    for dose in kr["doses"]:
        d = F.dd_of(kr["drug"], float(dose))
        on = set(np.flatnonzero(m5[d]).tolist())
        nk, no = len(on & klines), len(on - klines)
        ok &= nk >= 4 and no <= 1
        res.append(f"{F.dd_name(d)}: F5 in {nk} of {len(klines)} planted lines, {no} other")
    return ok, "; ".join(res)


def dose_plate_design(ctx):
    """wells (plate label, slot, drug, conc) and drugdoses.plates reproduce the generator's layout (truth layout);
    drugs.doses_share_a_plate = some plate holds two doses of the drug (TESTS-63)."""
    F = _fix(ctx)
    lay = pd.DataFrame(F.planted.section("layout"))
    w = F.pq(f"{TB}/wells.parquet", ["w", "plate", "slot", "dd", "drug", "conc"])
    pl = F.pq(f"{TB}/plates.parquet", ["plate", "plate_label"]).set_index("plate")["plate_label"].astype(str)
    w = w.assign(plate_label=pl.reindex(w["plate"].to_numpy()).to_numpy(), slot1=w["slot"].to_numpy() + 1)
    m = lay.merge(w, left_on=["plate", "slot"], right_on=["plate_label", "slot1"], how="left", suffixes=("_t", ""))
    miss = int(m["w"].isna().sum())
    vehicle = m["dd"].fillna(-1).to_numpy(np.int64) < 0
    lay_drug = m["drug_t"].astype(str).to_numpy()
    out_drug = m["drug"].astype(str).to_numpy()
    bad_drug = int((lay_drug != out_drug).sum())
    c1 = pd.to_numeric(m["conc_t"], errors="coerce").to_numpy(np.float64)
    c2 = pd.to_numeric(m["conc"], errors="coerce").to_numpy(np.float64)
    bad_conc = int((~np.isclose(c1, c2) & ~(np.isnan(c1) & np.isnan(c2)) & ~vehicle).sum())
    dd = F.pq(f"{TB}/drugdoses.parquet", ["dd", "drug", "conc", "plates"])
    want_pl = {}
    for (drug, conc), s in lay.groupby(["drug", "conc"]):
        want_pl[(str(drug), round(float(conc), 9))] = set(s["plate"].astype(str))
    bad_pl = 0
    for _i, r in dd.iterrows():
        k = (str(r["drug"]), round(float(r["conc"]), 9))
        if k in want_pl:
            got = {str(pl.get(int(p), "?")) for p in np.asarray(r["plates"]).tolist()}
            bad_pl += int(got != want_pl[k])
    dr = F.pq(f"{TB}/drugs.parquet", ["drug", "doses_share_a_plate"])
    share = lay.groupby(["drug", "plate"])["conc"].nunique().groupby(level=0).max() > 1
    bad_share = 0
    for _i, r in dr.iterrows():
        if str(r["drug"]) in share.index:
            bad_share += int(bool(r["doses_share_a_plate"]) != bool(share[str(r["drug"])]))
    ok = miss == 0 and bad_drug == 0 and bad_conc == 0 and bad_pl == 0 and bad_share == 0
    return ok, (f"{len(lay)} layout wells: not found {miss}, other drug {bad_drug}, other conc {bad_conc}; drug-doses "
                f"with other plates {bad_pl}; drugs with another doses_share_a_plate {bad_share}")


def lfc_vs_dmso_rule(ctx):
    """gene_dd lfc_vs_dmso - lfc = the mean of plate_offset[plate(w), col] over the drug-dose's used wells (core
    drugdoses used_w), atol 1e-5; NaN where no used well (TESTS-59). The per-plate count that e1e107c wrote as info
    dmso_sign_changes is info flag_tallies.dd_gene_vehicle_ref_sign_differs.by_plate (20-tables 5.1): per plate, the
    set positions of the drug-doses with a used well on it, recounted from the written mask."""
    F = _fix(ctx)
    off = F.npy(f"{FX}/plate_offset.npy", np.float64)            # P x G
    core = pd.read_parquet(F.p(f"{FX}/drugdoses.parquet"), columns=["dd", "used_w"]).sort_values("dd")
    wk = pd.read_parquet(F.p(f"{FX}/keys/wells.parquet"), columns=["w", "plate"]).sort_values("w")
    wpl = wk["plate"].to_numpy(np.int64)
    D, G = int(F.dims()["D"]), off.shape[1]
    mean = np.full((D, G), np.nan)
    for d, ws in zip(core["dd"].to_numpy(np.int64), core["used_w"]):
        ws = np.asarray(ws if ws is not None else [], dtype=np.int64)
        if ws.size:
            with np.errstate(invalid="ignore"):
                v = off[wpl[ws]]
                n = np.isfinite(v).sum(axis=0)
                mean[d] = np.where(n > 0, np.nansum(v, axis=0) / np.maximum(n, 1), np.nan)
    gd = F.pq(f"{TB}/gene_dd.parquet", ["col", "dd", "lfc", "lfc_vs_dmso"])
    c, d = gd["col"].to_numpy(np.int64), gd["dd"].to_numpy(np.int64)
    diff = gd["lfc_vs_dmso"].to_numpy(np.float64) - gd["lfc"].to_numpy(np.float64)
    want = mean[d, c]
    fin = np.isfinite(want) & np.isfinite(diff)
    ok_v = bool(np.allclose(diff[fin], want[fin], atol=1e-5))
    ok_nan = bool((np.isnan(diff) == (np.isnan(want) | np.isnan(gd["lfc"].to_numpy()))).all())
    mx = float(np.max(np.abs(diff[fin] - want[fin]))) if fin.any() else 0.0
    per_dd = F.mask("dd_gene_vehicle_ref_sign_differs").sum(axis=1)
    P = off.shape[0]
    on = np.zeros((D, P), dtype=bool)
    for d_, ws in zip(core["dd"].to_numpy(np.int64), core["used_w"]):
        ws = np.asarray(ws if ws is not None else [], dtype=np.int64)
        on[d_, wpl[ws]] = True
    want_bp = {str(p): int(per_dd[on[:, p]].sum()) for p in range(P)}
    got_bp = (F.info().get("flag_tallies", {}).get("dd_gene_vehicle_ref_sign_differs") or {}).get("by_plate")
    ok_bp = got_bp == want_bp
    return ok_v and ok_nan and ok_bp, (
        f"{int(fin.sum()):,} values; max abs difference {mx:.2e}; NaN where no offset: {ok_nan}; sign-difference "
        f"positions per plate (flag_tallies by_plate) equal the recount from the mask: {ok_bp} ({want_bp})")


def output_relations(ctx):
    """20-tables 9.2 step 4: n_up + n_down = n_genes in drug_line_response; share = shared / nsig_a and shared <=
    nsig_a in dd_pairs; calibration t >= LINE_Z_FLOOR and expected_chance <= LINE_CHANCE_MAX unless reached_grid_end;
    wells_without_slot = wells with slot -1; legacy drug_effects rows = pairs with abs(z) >= 3 or q < Q_CUT, values
    bit-identical to gene_dd."""
    F = _fix(ctx)
    M = _mods()
    dl = F.pq(f"{TB}/drug_line_response.parquet", ["n_up", "n_down", "n_genes"])
    ok1 = bool((dl["n_up"] + dl["n_down"] == dl["n_genes"]).all())
    dp = F.pq(f"{TB}/dd_pairs.parquet", ["shared", "nsig_a", "share"])
    with np.errstate(invalid="ignore", divide="ignore"):
        sh = np.where(dp["nsig_a"] > 0, dp["shared"] / dp["nsig_a"].clip(lower=1), np.nan).astype(np.float32)
    ok2 = bool(np.allclose(np.nan_to_num(sh, nan=-1), np.nan_to_num(dp["share"].to_numpy(np.float32), nan=-1))) and \
        bool((dp["shared"] <= dp["nsig_a"]).all())
    cal = F.info()["calibration"]
    ok3 = cal["line_z_threshold"] >= M.T.LINE_Z_FLOOR and (cal["reached_grid_end"] or cal["null_empty"] or
                                                          cal["expected_chance"] <= M.T.LINE_CHANCE_MAX)
    w = F.pq(f"{TB}/wells.parquet", ["slot"])
    ok4 = int(F.info()["neighbour"]["wells_without_slot"]) == int((w["slot"] < 0).sum())
    ok5, n5 = True, "-"
    if os.path.exists(F.p(f"{TB}/drug_effects.parquet")):
        de = F.pq(f"{TB}/drug_effects.parquet", ["col", "dd", "lfc", "z", "q_up", "q_down"])
        gd = F.pq(f"{TB}/gene_dd.parquet", ["col", "dd", "lfc", "z", "q_up", "q_down"])
        qc = M.T.Q_CUT
        with np.errstate(invalid="ignore"):
            keep = (gd["z"].abs() >= M.T.KEEP_ABS_Z) | (gd["q_up"] < qc) | (gd["q_down"] < qc)
        k = gd[keep.to_numpy()]
        mg = de.merge(k, on=["col", "dd"], how="outer", suffixes=("_l", ""), indicator=True)
        both = mg["_merge"] == "both"
        same = all(bool((mg.loc[both, f"{c}_l"].to_numpy(np.float32).view(np.uint32)
                         == mg.loc[both, c].to_numpy(np.float32).view(np.uint32)).all()) for c in ("lfc", "z"))
        ok5 = bool(both.all()) and same
        n5 = f"{len(de):,} rows, {int((~both).sum())} unmatched, values equal {same}"
    ok = ok1 and ok2 and ok3 and ok4 and ok5
    return ok, (f"n_up + n_down = n_genes {ok1}; share = shared / nsig_a {ok2}; calibration t "
                f"{cal['line_z_threshold']:g} chance {cal['expected_chance']} {ok3}; wells_without_slot {ok4}; legacy "
                f"drug_effects {n5}")


def legacy_equal(ctx):
    """tables_legacy.gene_flag_inputs(out) and flag_strings give the legacy drug_effects flags and clean that
    _legacy_units wrote (every row)."""
    F = _fix(ctx)
    M = _mods()
    p = F.p(f"{TB}/drug_effects.parquet")
    if not os.path.exists(p):
        raise H.Skip("no legacy tables/drug_effects.parquet (removed by tables--final)")
    de = F.pq(f"{TB}/drug_effects.parquet", ["col", "dd", "flags", "clean"])
    inp = M.TL.gene_flag_inputs(F.out)
    c, d = de["col"].to_numpy(np.int64), de["dd"].to_numpy(np.int64)
    fs, cl = M.TL.flag_strings(inp["dd_flags"], d, inp["posunc"][d, c], inp["poseff"][d, c], inp["pscale"][d, c],
                               M.TL.cc_pct(inp["cc_share"][d, c], inp["cc_cleared"][d, c]), inp["nb"][d, c],
                               inp["rise"][d, c])
    got = de["flags"].fillna("").astype(str).to_numpy(dtype=object)
    nf = int((np.asarray(fs, dtype=object) != got).sum())
    nc = int((np.asarray(cl, dtype=bool) != de["clean"].to_numpy(bool)).sum())
    return nf == 0 and nc == 0, f"{len(de):,} rows; flags differing {nf}; clean differing {nc}"


# ---------------------------------------------------------------------------------- re-runs of the tables stage
def _link(src, dst):
    try:
        os.symlink(src, dst, target_is_directory=True)
    except (OSError, NotImplementedError, AttributeError):
        shutil.copytree(src, dst)


def _rerun(ctx, name, env_extra, code=None, args=()):
    """The tables stage alone on links to the fixture's atlas and tensor (stamps copied); returns the folder. code:
    the Python run instead of run_stage (argv: folder, memory GB, *args)."""
    F = _fix(ctx)
    base = os.path.join(ctx.workdir, "tables_rules")
    dest = os.path.join(base, name)
    if os.path.isdir(dest):
        H.remove_tree(dest)
    os.makedirs(dest, exist_ok=True)
    for sub in ("atlas", "tensor"):
        _link(os.path.join(F.out, sub), os.path.join(dest, sub))
    if os.path.isdir(F.p("stages")):
        shutil.copytree(F.p("stages"), os.path.join(dest, "stages"))
    env = {k: v for k, v in os.environ.items() if k not in ENV_CLEAR}
    env.update(env_extra)
    env["PYTHONPATH"] = REPO + os.pathsep + env.get("PYTHONPATH", "")
    code = code or ("import argparse, sys; from tahoemap import tables; "
                    "tables.run_stage(sys.argv[1], argparse.Namespace(memory_gb=float(sys.argv[2]), vehicle=None))")
    log = os.path.join(base, f"{name}.log")
    with open(log, "w", encoding="utf-8") as fh:
        r = subprocess.run([sys.executable, "-c", code, dest, str(_mem()), *args], cwd=REPO, env=env, stdout=fh,
                           stderr=subprocess.STDOUT)
    if r.returncode != 0:
        with open(log, encoding="utf-8", errors="replace") as fh:
            tail = fh.read()[-1500:]
        raise RuntimeError(f"tables re-run {name} exit {r.returncode}: {tail}")
    return dest


def _same_row_groups(a, b):
    fa, fb = pq.ParquetFile(a), pq.ParquetFile(b)
    if fa.num_row_groups != fb.num_row_groups:
        return False, f"{fa.num_row_groups} vs {fb.num_row_groups} row groups"
    for i in range(fa.num_row_groups):
        if not fa.read_row_group(i).equals(fb.read_row_group(i)):
            return False, f"row group {i} differs"
    return True, ""


def row_groups_fixed(ctx):
    """The partitioned files (gene_dd, line_effects, drug_line_top, legacy drug_effects) have the same row groups
    (rows, content) and the same _parts.json for chunk 1 (TAHOEMAP_TEST_CHUNKS=min), 7 and all (the fixture)."""
    F = _fix(ctx)
    res, ok = [], True
    for tag, env in (("chunks_min", {"TAHOEMAP_TEST_CHUNKS": "min"}), ("chunks_7", {"TAHOEMAP_TEST_CHUNKS": "7"})):
        dest = _rerun(ctx, tag, env)
        for stem in PARTITIONED:
            pa_, pb_ = F.p(f"{TB}/{stem}.parquet"), os.path.join(dest, TB, f"{stem}.parquet")
            if not os.path.exists(pa_):
                continue
            same, why = _same_row_groups(pa_, pb_)
            ja, jb = F.p(f"{TB}/{stem}_parts.json"), os.path.join(dest, TB, f"{stem}_parts.json")
            with open(ja, encoding="utf-8") as fh:
                x = json.load(fh)
            with open(jb, encoding="utf-8") as fh:
                y = json.load(fh)
            if not same or x != y:
                ok = False
                res.append(f"{tag} {stem}: {why or '_parts.json differs'}")
        if ok:
            res.append(f"{tag}: {len(PARTITIONED)} files equal")
        H.remove_tree(dest)
    return ok, "; ".join(res)


# the stage under tracemalloc: the traced peak of each phase (functions of run_stage, by the phase whose holds cover
# them); argv: folder, memory GB, result json
_TRACED = """
import argparse, json, sys, tracemalloc
from tahoemap import tables
PH = {"phase_a": "A", "phase_b0": "B0", "phase_c": "C", "phase_d1": "D1", "_legacy_dd": "D1", "_write_pairs": "D1",
      "phase_b": "B", "phase_d2": "B", "phase_e": "E", "phase_f": "E"}
peaks = {}
def wrap(name):
    f = getattr(tables, name)
    def g(*a, **k):
        tracemalloc.reset_peak()
        r = f(*a, **k)
        peaks[PH[name]] = max(peaks.get(PH[name], 0), tracemalloc.get_traced_memory()[1])
        return r
    setattr(tables, name, g)
for n in PH:
    wrap(n)
tracemalloc.start()
tables.run_stage(sys.argv[1], argparse.Namespace(memory_gb=float(sys.argv[2]), vehicle=None))
with open(sys.argv[3], "w", encoding="utf-8") as fh:
    json.dump(peaks, fh)
"""
TRACED_SLACK_GB = 0.002


def phase_memory(ctx):
    """Each phase's holds (tables._holds at the fixture's dims, as need() counts them) cover what the phase allocates:
    the stage alone at chunk 1 (TAHOEMAP_TEST_CHUNKS=min) under tracemalloc, the traced peak of every phase (numpy and
    Python allocations since the stage started: the context, what earlier phases left, the phase's own arrays)
    <= its holds without `runtime` (the untraced pyarrow / pandas heap) + TRACED_SLACK_GB (TABLES-R1: s3 and the
    pair-flag fields held through D1 and the row-group buffers of B were not counted)."""
    M = _mods()
    res_json = os.path.join(ctx.workdir, "tables_rules", "phase_memory.json")
    dest = _rerun(ctx, "phase_memory", {"TAHOEMAP_TEST_CHUNKS": "min"}, code=_TRACED, args=(res_json,))
    with open(res_json, encoding="utf-8") as fh:
        peaks = json.load(fh)
    dims = M.common.dims_of(dest)
    ns = types.SimpleNamespace(out=dest)
    k_o = M.T._k_o(dims, ns)
    kept, members = M.T._n_kept(dims, ns) / max(int(dims.G), 1), M.T._gmt_members(dims, ns)
    rows, ok = [], True
    for ph in ("A", "B0", "C", "D1", "B", "E"):
        h = M.T._holds(ph, dims, k_o, kept, members)
        want = sum(v for k, v in h.items() if k != "runtime")
        got = float(peaks.get(ph, 0)) / 1e9
        ok &= got <= want + TRACED_SLACK_GB
        rows.append(f"{ph} {got * 1e3:.1f} MB vs {want * 1e3:.1f}")
    H.remove_tree(dest)
    return ok, f"traced peak vs holds without runtime (+{TRACED_SLACK_GB * 1e3:.0f} MB): " + "; ".join(rows)


def nb_values_blank(ctx):
    """With TAHOEMAP_FLAGS_TEST=blank the values and ranks are identical: gene_dd values, genes bests, line_effects
    bests, drug_line_top cells, dd_pairs (TESTS-52: flags never change a value)."""
    F = _fix(ctx)
    dest = _rerun(ctx, "flags_blank", {"TAHOEMAP_FLAGS_TEST": "blank"})
    comp = {"gene_dd.parquet": ["col", "dd", "lfc", "z", "call", "n_lines_up", "lfc_vs_dmso"],
            "genes.parquet": ["col", "best_up_dd", "best_up_z", "best_down_dd", "best_down_z", "n_dd_up"],
            "line_effects.parquet": ["col", "line", "best_up_dd", "best_down_dd", "n_dd_up"],
            "drug_line_top.parquet": ["col", "direction", "rank", "dd", "line", "z"],
            "dd_pairs.parquet": ["dd", "dd_b", "shared", "share", "dose_k", "other_share"],
            "drug_line_response.parquet": ["dd", "line", "n_genes", "sel_z", "abundance_z"]}
    bad = []
    for f, cols in comp.items():
        a = pd.read_parquet(F.p(f"{TB}/{f}"), columns=cols)
        b = pd.read_parquet(os.path.join(dest, TB, f), columns=cols)
        if not a.equals(b):
            bad.append(f)
    blank_set = sum(int(np.asarray(_mods().flags.read_mask(dest, fid)).sum()) for fid in NB_IDS + (F4, F5, F6))
    H.remove_tree(dest)
    return not bad and blank_set == 0, f"files with other values {bad}; flags set in the blank run {blank_set}"


def label_rule(ctx):
    """genes.label by 20-tables 2.6 from the key table (symbol; "symbol (ensembl_id)" where several tokens share the
    symbol; "token <token_id>" for an empty symbol), on every token; and equal to core's legacy genes.csv label on
    every token whose key symbol is one symbol. A token with several symbols (core's keys join them with ';') keeps
    the joined symbol: core's genes.csv takes the first in code-point order, which is not label-free (TABLES-R4;
    request tables--6)."""
    F = _fix(ctx)
    k = pd.read_parquet(F.p("atlas/effects/keys/genes.parquet"), columns=["col", "token_id", "symbol", "ensembl_id"])
    k = k.sort_values("col")
    sym = k["symbol"].fillna("").astype(str).to_numpy(dtype=object)
    ens = k["ensembl_id"].fillna("").astype(str).to_numpy(dtype=object)
    dup = pd.Series(sym).duplicated(keep=False).to_numpy() & (sym != "")
    want = np.array([f"{s} ({e})" if d else (s if s else f"token {t}")
                     for s, e, d, t in zip(sym, ens, dup, k["token_id"].to_numpy())], dtype=object)
    g = F.pq(f"{TB}/genes.parquet", ["col", "label"]).sort_values("col")
    got = g["label"].astype(str).to_numpy(dtype=object)
    if len(got) != len(want) or not np.array_equal(g["col"].to_numpy(), k["col"].to_numpy()):
        return False, f"genes.parquet has {len(got)} rows, the key table {len(want)}"
    bad = np.flatnonzero(got != want)
    core = pd.read_csv(F.p("atlas/effects/genes.csv"), usecols=["col", "label"], keep_default_na=False,
                       dtype={"label": str}).sort_values("col")
    one = np.array([";" not in s for s in sym])
    cl = core["label"].astype(str).to_numpy(dtype=object)
    bad_core = np.flatnonzero(one & (cl != got))
    multi = np.flatnonzero(~one)
    ex = [f"col {int(k['col'].iloc[i])}: {got[i]!r} vs {want[i]!r}" for i in bad[:3]]
    exc = [f"col {int(core['col'].iloc[i])}: {got[i]!r} vs core {cl[i]!r}" for i in bad_core[:3]]
    exm = [f"col {int(k['col'].iloc[i])}: {got[i]!r} (core {cl[i]!r})" for i in multi[:3]]
    return (bad.size == 0 and bad_core.size == 0,
            f"{len(got)} tokens: rule differs {bad.size} {ex}; single-symbol tokens differing from core's genes.csv "
            f"label {bad_core.size} of {int(one.sum())} {exc}; several-symbol tokens {multi.size} {exm}")


def stage_gate(ctx):
    """The output checks run whenever the tables stage finished, whatever a later stage did (TABLES-R3): on a toy OUT
    with stamps, tables_state is '' for a finished current stage with a failed later stage, and names the reason for
    a missing info.json, an old VERSION and an input stamp newer than the one tables recorded."""
    M = _mods()
    tmp = tempfile.mkdtemp(prefix="tables_gate_")
    try:
        os.makedirs(os.path.join(tmp, "stages"))
        os.makedirs(os.path.join(tmp, TB))

        def stamp(stage, rec):
            with open(os.path.join(tmp, "stages", f"{stage}.json"), "w", encoding="utf-8") as fh:
                json.dump(rec, fh)
        stamp("tensor", {"stage": "tensor", "finished": "2026-01-01 00:00:01"})
        stamp("effects", {"stage": "effects", "finished": "2026-01-01 00:00:00"})
        tab = {"stage": "tables", "version": M.T.VERSION, "contract": M.common.CONTRACT,
               "inputs": {"tensor": {"finished": "2026-01-01 00:00:01"},
                          "effects": {"finished": "2026-01-01 00:00:00"}}}
        stamp("tables", tab)
        got = {"no info.json": tables_state(tmp)}
        with open(os.path.join(tmp, TB, "info.json"), "w", encoding="utf-8") as fh:
            fh.write("{}")
        stamp("explorer", {"stage": "explorer", "finished": "broken"})       # a later stage that failed
        got["finished"] = tables_state(tmp)
        stamp("tables", dict(tab, version=M.T.VERSION - 1))
        got["old version"] = tables_state(tmp)
        stamp("tables", tab)
        stamp("tensor", {"stage": "tensor", "finished": "2026-01-01 00:00:02"})
        got["stale"] = tables_state(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok = got["finished"] == "" and all(got[k] for k in ("no info.json", "old version", "stale"))
    here = tables_state(getattr(ctx, "out", ""))
    return ok, f"{got}; this run's OUT: {here or 'finished'} (pipeline_ok {getattr(ctx, 'pipeline_ok', None)})"


CHECKS = {
    "stage_gate": stage_gate,
    "calibration": calibration, "top_k_cells": top_k_cells, "best_ties": best_ties, "nb_toy": nb_toy,
    "flags_registry_part": flags_registry_part, "row_counts": row_counts, "calls_copied": calls_copied,
    "line_counts_unmasked": line_counts_unmasked, "planted_best_raiser": planted_best_raiser,
    "planted_lowered_rank": planted_lowered_rank, "drug_line_top_k_of_n": drug_line_top_k_of_n,
    "abundance_flag_counts": abundance_flag_counts, "nb_planted_copy": nb_planted_copy, "nb_gene_flag": nb_gene_flag,
    "nb_top_dose": nb_top_dose, "nb_tallies": nb_tallies, "nb_dose_k": nb_dose_k, "selectivity_rule": selectivity_rule,
    "selectivity_planted": selectivity_planted, "dose_plate_design": dose_plate_design,
    "lfc_vs_dmso_rule": lfc_vs_dmso_rule, "output_relations": output_relations, "legacy_equal": legacy_equal,
    "row_groups_fixed": row_groups_fixed, "nb_values_blank": nb_values_blank, "unscaled_twins": unscaled_twins,
    "label_rule": label_rule, "phase_memory": phase_memory,
}
ONLY = None


# the checks on toy data (no OUT); they run whatever state the tables stage is in
UNIT_CHECKS = ("stage_gate", "calibration", "top_k_cells", "best_ties", "nb_toy", "flags_registry_part")


def tables_state(out):
    """'' when OUT holds a finished, current tables stage, else why not: tables/info.json present and a stamp
    stages/tables.json of this VERSION and CONTRACT whose recorded inputs (contract 2.5 'inputs') name the finish
    times of the input stages' current stamps. A failure of a later stage (run_tests' pipeline_ok) does not matter:
    the tables outputs are complete once their stamp is written."""
    M = _mods()
    if not out or not os.path.isfile(os.path.join(out, TB, "info.json")):
        return "tables/info.json is missing"
    st = M.common.read_stamp(out, "tables")
    if st is None:
        return "stages/tables.json is missing"
    if st.get("version") != M.T.VERSION or st.get("contract") != M.common.CONTRACT:
        return (f"stages/tables.json is version {st.get('version')} / contract {st.get('contract')}, the code "
                f"{M.T.VERSION} / {M.common.CONTRACT}")
    for s, rec in (st.get("inputs") or {}).items():
        cur = M.common.read_stamp(out, s)
        if not isinstance(rec, dict) or cur is None or cur.get("finished") != rec.get("finished"):
            return f"stages/tables.json is older than the current {s} stamp"
    return ""


def run(ctx):
    why = tables_state(getattr(ctx, "out", ""))
    res = []
    for name, fn in CHECKS.items():
        if ONLY and name not in ONLY:
            continue
        if why and name not in UNIT_CHECKS:
            r = H.Result("test_tables_rules", f"test_tables_rules::{name}", "SKIP",
                         f"the tables stage did not complete: {why}", 0.0, "land", "tables")
            H.print_result(r)
            res.append(r)
            continue
        r = H.run_block(f"test_tables_rules::{name}", fn, ctx, required="land", package="tables",
                        test="test_tables_rules")
        H.print_result(r)
        res.append(r)
    return res


def main():
    global ONLY
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--work", default=os.path.join(REPO, "tests", "_work_tables_rules"))
    ap.add_argument("--only", default="", help="comma list of check names")
    ap.add_argument("--reuse", action="store_true", help="keep the data and the run of --work when present")
    ap.add_argument("--out", default="", help="an existing output folder (with its --data) instead of a fresh run")
    ap.add_argument("--data", default="")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    t0 = time.time()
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
        if not (a.reuse and os.path.exists(os.path.join(out, TB, "info.json"))):
            if os.path.isdir(out):
                H.remove_tree(out)
            argv = [sys.executable, "-m", "tahoemap", "run", "--data", data, "--out", out, "--to", "tables",
                    "--min-cells", "10", "--offline", "--memory-gb", str(_mem())]
            r = subprocess.run(argv, cwd=REPO, capture_output=True, text=True)
            if r.returncode != 0:
                sys.exit(f"pipeline failed: {r.stdout[-2000:]}{r.stderr[-2000:]}")
    with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
        truth = json.load(fh)
    ctx = H.Ctx(REPO, work, a.seed, data, out, truth, False)
    if a.only:
        ONLY = set(a.only.split(","))
    res = run(ctx)
    n = H.summary(res)
    print(f"\ntest_tables_rules: {H.summary_text(n)} ({time.time() - t0:.0f} s)")
    sys.exit(1 if n.get("FAIL", 0) else 0)


if __name__ == "__main__":
    main()
