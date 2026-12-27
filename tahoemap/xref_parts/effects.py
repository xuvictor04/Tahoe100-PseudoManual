"""Part effects of the xref stage (50-reference-xref 4): published gene lists as modules, the module columns through
core's per-column computation, the cell-cycle fit of every token on the S_PHASE and G2M_PHASE modules, the Pearson r
of every token's well values with those modules, the correlation of the graph modules with the xref modules, and the
copy of Tahoe's pseudobulk DE files (--with-tahoe-de).

Inputs: atlas/effects keys, wells, drug-dose arrays (DD_lfc, DD_lfc_W0) and W2; graph/module_pooled_z.npy;
reference/genes.parquet and hgnc_symbols.parquet (symbol matches); tahoemap/data/gene_set_lists.json; with
--with-suite-lists the sets and name patterns of tahoemap/data/control_sets.json. No value reads a flag: the flag pass
(flag_effects) runs after every number is computed. Outputs under xref/effects/ (FileSpecs in
tahoemap/schema_parts/xref.py)."""

import contextlib
import hashlib
import json
import os
import re
import sys
import time
import warnings

import numpy as np
import pandas as pd

from .. import atlas_core, common, flags, keys, xref_registry
from .. import graph as GR
from .. import tlib as tl
from . import flag_disk, info_base, info_finish, read_block

CONTRACT = "2.0.0"
PART_VERSION = 1
PART = "effects"
EF = "xref/effects"
_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
LISTS_FILE = os.path.join(_DATA, "gene_set_lists.json")
SUITE_SETS_FILE = os.path.join(_DATA, "control_sets.json")

CC_LISTS = ("S_PHASE", "G2M_PHASE")
CC_HUBER = 2.5
CC_RIDGE = 1e-9
CC_MIN_N = 3
CC_COND_MAX = 1e12
CC_GENE_BLOCK = 512              # tokens per block of the fit and correlations (memory only; same values)
TSE_PLAN_GB = 0.30
# resident bytes measured in the fix step (review XR-4, XR-5): per (drug-dose, token) of a fit block with its input
# copy and float32 outputs; per (well, token) of a correlation block; the imported libraries above INTERPRETER_GB
CC_FIT_BYTES = 175
CC_CORR_BYTES = 50
# the stage process before its largest hold, beyond INTERPRETER_GB: the imported libraries and registries, and what
# earlier phases leave resident (freed small blocks the C library keeps; the stage's allocator settings in
# xref.run_stage), which grows with the tokens: resident size at the entry of the crossref phases measured 0.211-0.239
# GB at 1,222 tokens, 0.236-0.280 at 6,222 and 0.259-0.288 at 12,222 (W/fix/scripts/phase_prof.py)
IMPORTS_GB = 0.15
BASE_GENE_BYTES = 4500
IMPORTS_HOLD = "process base: imported libraries, registries, memory kept by earlier phases (beyond INTERPRETER_GB)"


def base_hold_gb(G: int) -> float:
    """The process base of both parts (GB): IMPORTS_GB + G x BASE_GENE_BYTES."""
    return IMPORTS_GB + int(G) * BASE_GENE_BYTES / 1e9

DD_ARRAYS = ("DD_lfc", "DD_lfc_W0", "DD_lfc_raw", "DD_z", "DD_z_unscaled", "DD_log10_pup", "DD_log10_pdn",
             "DD_log10_qup", "DD_log10_qdn")
W_ARRAYS = ("W1", "W1_raw", "Z", "Z_unscaled")
CC_COLS = ("cc_slope_s", "cc_slope_g2m", "cc_intercept", "cc_n_fit", "cc_solved", "cc_cond", "cc_huber_scale")
LIST_KIND = {"published": 0, "suite": 1, "pattern": 2}
SUITE_LABEL = "suite list"


def log(msg):
    tl.log(msg)


# ----------------------------------------------------------------------------- lists (4.1)
def published_lists() -> list:
    """The lists of tahoemap/data/gene_set_lists.json (published lists only)."""
    with open(LISTS_FILE, encoding="utf-8") as fh:
        return list(json.load(fh)["lists"])


def suite_sets(opts):
    """The suite list control_sets.json (parsed), only when opts.with_suite_lists is True; None otherwise."""
    if not bool(getattr(opts, "with_suite_lists", False)):
        return None
    with open(SUITE_SETS_FILE, encoding="utf-8") as fh:
        return json.load(fh)


class SymbolLookup:
    """The lookups of match_list from reference/genes.parquet (col, symbol, hgnc_symbol) and
    reference/hgnc_symbols.parquet (hgnc_id, kind, symbol, cols)."""

    def __init__(self, genes: pd.DataFrame, hgnc_symbols: pd.DataFrame | None = None):
        self.tahoe, self.approved, self.prev = {}, {}, {}
        self.symbols = {}
        for c, s in zip(genes["col"].to_numpy(np.int64), genes["symbol"].fillna("").astype(str)):
            parts = [x.strip() for x in s.split(";") if x.strip()]
            self.symbols[int(c)] = parts
            for x in parts:
                self.tahoe.setdefault(x.upper(), set()).add(int(c))
        if "hgnc_symbol" in genes:
            for c, s in zip(genes["col"].to_numpy(np.int64), genes["hgnc_symbol"].fillna("").astype(str)):
                if s.strip():
                    self.approved.setdefault(s.strip().upper(), set()).add(int(c))
        approved_any = set(self.approved)
        prev = {}
        hs = hgnc_symbols if hgnc_symbols is not None else pd.DataFrame(columns=["hgnc_id", "kind", "symbol", "cols"])
        for hid, kind, sym, cols in zip(hs["hgnc_id"].astype(str), hs["kind"].to_numpy(np.int64),
                                        hs["symbol"].fillna("").astype(str), hs["cols"]):
            u = sym.strip().upper()
            if not u:
                continue
            cs = {int(x) for x in (cols if cols is not None else [])}
            if kind == 0:
                approved_any.add(u)
                self.approved.setdefault(u, set()).update(cs)
            elif kind == 1:
                prev.setdefault(u, {}).setdefault(hid, set()).update(cs)
        self.prev = {u: next(iter(recs.values())) for u, recs in prev.items()
                     if len(recs) == 1 and u not in approved_any}


def match_list(symbol, lookup: SymbolLookup) -> list:
    """Rule symbol_match_published_list: [(col, code)] of every token the listed symbol reaches, the smallest code per
    token, cols ascending: 0 a Tahoe symbol of the token, 1 the token is matched to the HGNC record with that approved
    symbol, 2 the token is matched to the one approved record listing it as a previous symbol (no record has it as
    approved symbol)."""
    u = str(symbol or "").strip().upper()
    if not u:
        return []
    best = {}
    for code, cs in ((0, lookup.tahoe.get(u, ())), (1, lookup.approved.get(u, ())), (2, lookup.prev.get(u, ()))):
        for c in cs:
            best.setdefault(int(c), code)
    return sorted(best.items())


def match_pattern(regex, exclude, lookup: SymbolLookup) -> list:
    """Rules proteasome_name_pattern / noise_rna_name_pattern: [(col, symbol)] of every token with a Tahoe symbol
    matching the regular expression (the first such symbol), symbols of `exclude` left out; cols ascending."""
    rx = re.compile(regex)
    ex = {str(x).upper() for x in (exclude or ())}
    res = []
    for c in sorted(lookup.symbols):
        hit = [s for s in lookup.symbols[c] if rx.search(s) and s.upper() not in ex]
        if hit:
            res.append((c, hit[0]))
    return res


def build_lists(lookup, opts):
    """(members rows, modules rows): published lists, then with --with-suite-lists the suite sets (file order) and
    the pattern list PROTEASOME."""
    entries = []                    # (name, kind, source, [(symbol, is_addition, addition_for)] or pattern rows)
    for li in published_lists():
        syms = [(s, False, "") for s in li["published"]] + [(a, True, p) for a, p in li.get("additions", {}).items()]
        entries.append((li["name"], LIST_KIND["published"], li["source"], syms, None))
    suite = suite_sets(opts)
    if suite is not None:
        for name, st in suite["sets"].items():
            entries.append((name, LIST_KIND["suite"], SUITE_LABEL, [(s, False, "") for s in st["genes"]], None))
        pr = suite["name_patterns"]["proteasome"]
        entries.append(("PROTEASOME", LIST_KIND["pattern"], SUITE_LABEL, None,
                        match_pattern(pr["regex"], pr.get("exclude", ()), lookup)))
    mem, mods = [], []
    for lid, (name, kind, source, syms, pat) in enumerate(entries):
        allc = set()
        if pat is None:
            for i, (s, add, af) in enumerate(syms):
                m = match_list(s, lookup)
                allc.update(c for c, _ in m)
                mem.append({"list_id": lid, "member_index": i, "list_name": name, "list_kind": kind,
                            "listed_symbol": s, "is_addition": add, "addition_for": af,
                            "cols": [c for c, _ in m], "cols_matched_by": [k for _, k in m]})
            n_listed = len(syms)
        else:
            for i, (c, s) in enumerate(pat):
                allc.add(c)
                mem.append({"list_id": lid, "member_index": i, "list_name": name, "list_kind": kind,
                            "listed_symbol": s, "is_addition": False, "addition_for": "", "cols": [c],
                            "cols_matched_by": [0]})
            n_listed = len(pat)
        mods.append({"module_x": lid, "list_id": lid, "list_name": name, "list_kind": kind, "source": source,
                     "n_listed": n_listed, "n_tokens": len(allc), "cols": sorted(allc)})
    return mem, mods


def _list_col(values, dtype=np.int32):
    import pyarrow as pa
    return pa.array([np.asarray(v, dtype=dtype) for v in values], type=pa.list_(pa.from_numpy_dtype(dtype)))


def _frame_with_lists(df, list_cols):
    """A frame whose list columns hold numpy int32 arrays (written as list<int32>)."""
    for c in list_cols:
        df[c] = pd.Series([np.asarray(v, dtype=np.int32) for v in df[c]], index=df.index, dtype=object)
    return df


# ----------------------------------------------------------------------------- the cell-cycle fit (4.2.3)
def share_rule(y, pred):
    """cc_share: NaN where y or pred is not finite; 0 where y == 0 or sign(pred) != sign(y); else
    min(abs(pred) / abs(y), 1)."""
    y = np.asarray(y, dtype=np.float64)
    pred = np.asarray(pred, dtype=np.float64)
    out = np.full(np.broadcast(y, pred).shape, np.nan)
    fin = np.isfinite(y) & np.isfinite(pred)
    same = fin & (y != 0) & (np.sign(pred) == np.sign(y))
    out[fin] = 0.0
    with np.errstate(divide="ignore", invalid="ignore"):
        out[same] = np.minimum(np.abs(pred[same]) / np.abs(y[same]), 1.0)
    return out


def _solve(A, b):
    """Batched solve of (B, 3, 3) systems; a system numpy cannot solve gives NaN."""
    try:
        return np.linalg.solve(A, b[..., None])[..., 0]
    except np.linalg.LinAlgError:
        res = np.full(b.shape, np.nan)
        for i in range(A.shape[0]):
            try:
                res[i] = np.linalg.solve(A[i], b[i])
            except np.linalg.LinAlgError:
                pass
        return res


def _inv(A):
    try:
        return np.linalg.inv(A)
    except np.linalg.LinAlgError:
        res = np.full(A.shape, np.nan)
        for i in range(A.shape[0]):
            try:
                res[i] = np.linalg.inv(A[i])
            except np.linalg.LinAlgError:
                pass
        return res


def cc_fit_block(y, s, g):
    """The fit of 4.2.3 steps 1-5 for a block of tokens: y (D x B) pooled lfc, s and g (D) the modules' pooled lfc.
    Returns {cc columns (B each), 'pred' (D x B), 'share' (D x B)} in float64."""
    y = np.asarray(y, dtype=np.float64)
    s = np.asarray(s, dtype=np.float64)
    g = np.asarray(g, dtype=np.float64)
    D, B = y.shape
    fsg = np.isfinite(s) & np.isfinite(g)
    ok = np.isfinite(y) & fsg[:, None]
    n_fit = ok.sum(axis=0)
    X = np.stack([np.ones(D), np.where(fsg, s, 0.0), np.where(fsg, g, 0.0)], axis=1)        # D x 3
    y0 = np.where(ok, y, 0.0)
    W = ok.astype(np.float64)
    eye = np.eye(3) * CC_RIDGE

    def fit(Wt):
        A0 = np.einsum("dg,di,dj->gij", Wt, X, X)
        b = np.einsum("dg,di,dg->gi", Wt, X, y0)
        return A0, A0 + eye, _solve(A0 + eye, b)
    _A0, _A, beta = fit(W)
    R = y0 - X @ beta.T
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        sc = 1.4826 * np.nanmedian(np.where(ok, np.abs(R), np.nan), axis=0)
    sc = np.where(np.isfinite(sc) & (sc > 0), sc, 1.0)
    W = ok * np.minimum(1.0, CC_HUBER * sc[None, :] / np.maximum(np.abs(R), 1e-12))
    A0, A, beta = fit(W)
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        cond = np.linalg.cond(A0)
    cond = np.where(np.isnan(cond), np.inf, cond)
    solved = (n_fit >= CC_MIN_N) & (cond < CC_COND_MAX)
    beta = np.where(solved[:, None], beta, np.nan)
    pred = np.full((D, B), np.nan)
    pred_full = s[:, None] * beta[None, :, 1] + g[:, None] * beta[None, :, 2]
    pred[fsg] = pred_full[fsg]
    # leave-one-out slopes of the rows in the fit (Sherman-Morrison, final weights kept)
    Ai = _inv(A)
    V = np.einsum("gij,dj->dgi", Ai, X)                       # D x B x 3
    h = np.einsum("dgi,di->dg", V, X)
    r = y0 - X @ np.nan_to_num(beta).T
    den = 1.0 - W * h
    use = ok & (W > 0) & solved[None, :]
    valid = use & (den > 1e-12) & ((n_fit - 1) >= CC_MIN_N)[None, :]
    with np.errstate(all="ignore"):
        coef = np.where(valid, W * r / np.where(valid, den, 1.0), 0.0)
        bl = beta[None, :, :] - V * coef[..., None]
        p_loo = s[:, None] * bl[..., 1] + g[:, None] * bl[..., 2]
    pred = np.where(use, np.where(valid, p_loo, np.nan), pred)
    del V, bl, p_loo
    share = share_rule(y, pred)
    return {"cc_slope_s": beta[:, 1], "cc_slope_g2m": beta[:, 2], "cc_intercept": beta[:, 0], "cc_n_fit": n_fit,
            "cc_solved": solved, "cc_cond": cond, "cc_huber_scale": sc, "pred": pred, "share": share}


def pearson_block(X, z):
    """Pearson r of every column of X (n x B) with z (n) over the rows finite in both; NaN with fewer than 3 such
    rows or zero variance. Returns (r, n_rows)."""
    X = np.asarray(X, dtype=np.float64)
    z = np.asarray(z, dtype=np.float64)
    m = np.isfinite(X) & np.isfinite(z)[:, None]
    n = m.sum(axis=0)
    with np.errstate(all="ignore"):
        Xm = np.where(m, X, 0.0)
        Zm = np.where(m, z[:, None], 0.0)
        mx = Xm.sum(axis=0) / n
        mz = Zm.sum(axis=0) / n
        dx = np.where(m, X - mx, 0.0)
        dz = np.where(m, z[:, None] - mz, 0.0)
        sxy = (dx * dz).sum(axis=0)
        d = np.sqrt((dx * dx).sum(axis=0) * (dz * dz).sum(axis=0))
        r = np.where((n >= 3) & (d > 0), sxy / np.where(d > 0, d, 1.0), np.nan)
    return r, n


# ----------------------------------------------------------------------------- module covariates (4.2.5)
def module_covariates(pooled, xv):
    """pooled: nm x D graph module_pooled_z; xv: D x nx xref module values (DD_lfc). Returns r, rho, n_dd (nm x nx)
    and null_max_r (nx): graph 4.4.9 applied to each xref module, seeds label_free_seed('xref.module_covariates',
    n_sel_x, COV_PERM, x)."""
    from scipy.stats import rankdata
    pooled = np.asarray(pooled, dtype=np.float64)
    xv = np.asarray(xv, dtype=np.float64)
    nm, nx = pooled.shape[0], xv.shape[1]
    r = np.full((nm, nx), np.nan)
    rho = np.full((nm, nx), np.nan)
    n_dd = np.zeros((nm, nx), dtype=np.int64)
    null = np.full(nx, np.nan)
    for x in range(nx):
        v = xv[:, x]
        fx = np.isfinite(v)
        for m in range(nm):
            sel = fx & np.isfinite(pooled[m])
            n_dd[m, x] = int(sel.sum())
            if sel.sum() >= 3:
                r[m, x] = GR._pearson(pooled[m, sel], v[sel])
                rho[m, x] = GR._pearson(rankdata(pooled[m, sel]), rankdata(v[sel]))
        sc = np.flatnonzero(fx)
        if nm and sc.size >= 3 and GR.COV_PERM:
            Z = pooled[:, sc]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                Z = Z - np.nanmean(Z, axis=1, keepdims=True)
            Z = np.nan_to_num(Z, nan=0.0)
            zn = np.sqrt((Z ** 2).sum(axis=1))
            xs = v[sc] - v[sc].mean()
            xn = float(np.sqrt(xs @ xs))
            rng = np.random.default_rng(keys.label_free_seed("xref.module_covariates", int(sc.size), GR.COV_PERM,
                                                             int(x)))
            mx = np.empty(GR.COV_PERM)
            for t in range(GR.COV_PERM):
                xp = rng.permutation(xs)
                mx[t] = float(np.max(np.abs(Z @ xp) / np.maximum(zn * xn, 1e-12)))
            null[x] = float(np.quantile(mx, GR.COV_NULL_Q))
    return {"r": r, "rho": rho, "n_dd": n_dd, "null_max_r": null}


# ----------------------------------------------------------------------------- run
def _p(out, rel):
    return os.path.join(out, *rel.split("/"))


def _read_ref(out, rel, columns=None):
    return xref_registry.read(out, rel, __name__, columns)


def lookup_of(out, info=None):
    """SymbolLookup from reference/genes.parquet and reference/hgnc_symbols.parquet (an absent table: no rows)."""
    genes = _read_ref(out, "reference/genes.parquet", ["col", "symbol", "hgnc_symbol"])
    hp = "reference/hgnc_symbols.parquet"
    hs = _read_ref(out, hp, ["hgnc_id", "kind", "symbol", "cols"]) if os.path.exists(_p(out, hp)) else None
    if info is not None:
        info["inputs_used"]["reference/genes.parquet"] = "ok"
        info["inputs_used"][hp] = "ok" if hs is not None else "absent"
    return SymbolLookup(genes, hs)


def _copy_tahoe_de(out, info):
    """--with-tahoe-de: the files of atlas/file_index.json['pseudobulk'] copied byte for byte (4.2.6)."""
    fi = common.read_json(_p(out, "atlas/file_index.json")) or {}
    files = fi.get("pseudobulk") or []
    if isinstance(files, dict):
        files = list(files.values())
    files = [str(f) for f in files if f]
    dest = _p(out, f"{EF}/tahoe_pseudobulk_de")
    os.makedirs(dest, exist_ok=True)
    man = {}
    for src in files:
        name = os.path.basename(src)
        part = os.path.join(dest, name + ".part")
        h = hashlib.sha256()
        with open(src, "rb") as fi_, open(part, "wb") as fo:
            while True:
                b = fi_.read(1 << 20)
                if not b:
                    break
                h.update(b)
                fo.write(b)
        common.replace_file(part, os.path.join(dest, name))
        man[name] = {"bytes": os.path.getsize(os.path.join(dest, name)), "sha256": h.hexdigest(),
                     "source_path": src}
    common.write_json({"files": man}, _p(out, f"{EF}/tahoe_pseudobulk_de_manifest.json"))
    info["inputs_used"]["atlas/file_index.json"] = "ok" if fi else "absent"
    info["rows"]["tahoe_pseudobulk_de"] = len(man)


def run_part(out, opts) -> dict:
    """The effects part (4.2): lists, module columns, the cell-cycle fit, correlations, module covariates, the flag
    pass, then the tables with their flag_ids. Returns the part's info dict."""
    t0 = time.time()
    info = info_base(PART, sys.modules[__name__], opts)
    os.makedirs(_p(out, EF), exist_ok=True)
    mem_gb = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())
    gk = keys.read(out, "gene", ["col", "token_id"])
    G = len(gk)
    tok_of = gk.sort_values("col")["token_id"].to_numpy(np.int64)
    D = int(keys.read(out, "dd", ["dd"])["dd"].size)
    wells = pd.read_parquet(_p(out, "atlas/effects/wells.parquet"), columns=["w", "dd", "is_vehicle"])
    N = len(wells)
    lookup = lookup_of(out, info)
    mem, mods = build_lists(lookup, opts)
    nx = len(mods)
    log(f"xref effects: {nx} modules ({sum(m['n_tokens'] > 0 for m in mods)} with tokens), {G:,} tokens, "
        f"{D:,} drug-doses")
    # token_set_effects takes token ids (core 3.12); the modules hold cols
    sets = {str(m["module_x"]): [int(tok_of[c]) for c in m["cols"]] for m in mods if m["n_tokens"] > 0}
    res = atlas_core.token_set_effects(out, sets, mem_gb) if sets else {}
    DDm = {a: np.full((nx, D), np.nan, dtype=np.float32) for a in DD_ARRAYS}
    Wm = {a: np.full((nx, N), np.nan, dtype=np.float32) for a in W_ARRAYS}
    for k, r in res.items():
        x = int(k)
        for a in DD_ARRAYS:
            DDm[a][x] = np.asarray(r[a], dtype=np.float32)
        for a in W_ARRAYS:
            Wm[a][x] = np.asarray(r[a], dtype=np.float32)
    del res
    # list_members, modules, module_wells
    lm = _frame_with_lists(pd.DataFrame(mem, columns=["list_id", "member_index", "list_name", "list_kind",
                                                      "listed_symbol", "is_addition", "addition_for", "cols",
                                                      "cols_matched_by"]), ["cols", "cols_matched_by"])
    lm = lm.astype({"list_id": np.int16, "member_index": np.int32, "list_kind": np.int8, "is_addition": bool})
    common.write_table(lm, out, f"{EF}/list_members.parquet")
    md = _frame_with_lists(pd.DataFrame(mods), ["cols"]).astype({"module_x": np.int16, "list_id": np.int16,
                                                                 "list_kind": np.int8, "n_listed": np.int16,
                                                                 "n_tokens": np.int32})
    md = md[["module_x", "list_id", "list_name", "list_kind", "source", "n_listed", "n_tokens", "cols"]]
    common.write_table(md, out, f"{EF}/modules.parquet")
    mw = pd.DataFrame({"module_x": np.repeat(np.arange(nx, dtype=np.int16), N),
                       "w": np.tile(np.arange(N, dtype=np.int32), nx)})
    for a in W_ARRAYS:
        mw[a] = Wm[a].reshape(-1)
    common.write_table(mw, out, f"{EF}/module_wells.parquet")
    info["rows"].update({"list_members": len(lm), "modules": nx, "module_wells": len(mw)})
    # the cell-cycle fit (4.2.3) and the correlations (4.2.4)
    names = [m["list_name"] for m in mods]
    xs, xg = (names.index(n) if n in names else -1 for n in CC_LISTS)
    cols = {c: np.full(G, np.nan) for c in CC_COLS}
    cols.update({f"{c}_W0": np.full(G, np.nan) for c in CC_COLS})
    corr = {"corr_with_s": np.full(G, np.nan), "corr_with_g2m": np.full(G, np.nan), "corr_n_wells": np.zeros(G)}
    nan_d = np.full(D, np.nan)
    sv = {k: (DDm[k][xs] if xs >= 0 else nan_d) for k in ("DD_lfc", "DD_lfc_W0")}
    gv = {k: (DDm[k][xg] if xg >= 0 else nan_d) for k in ("DD_lfc", "DD_lfc_W0")}
    nv = np.flatnonzero(~wells["is_vehicle"].to_numpy(bool))
    zs = Wm["Z_unscaled"][xs][nv] if xs >= 0 else np.full(nv.size, np.nan)
    zg = Wm["Z_unscaled"][xg][nv] if xg >= 0 else np.full(nv.size, np.nan)
    ws = Wm["W1"][xs][nv] if xs >= 0 else np.full(nv.size, np.nan)
    wg = Wm["W1"][xg][nv] if xg >= 0 else np.full(nv.size, np.nan)
    corr.update({"corr_with_s_W0": np.full(G, np.nan), "corr_with_g2m_W0": np.full(G, np.nan)})
    paths = {n: _p(out, f"atlas/effects/{n}.npy") for n in ("DD_lfc", "DD_lfc_W0", "W2", "W1")}
    # every input block is read through a map opened and closed for that block (read_block): no page of the
    # inputs stays resident across the loop (review XR-4)
    with contextlib.ExitStack() as st:
        wr = {n: st.enter_context(common.open_array(out, f"{EF}/{n}.npy", (D, G), np.float32, blocks=True))
              for n in ("cc_pred", "cc_share", "cc_pred_W0", "cc_share_W0")}
        for b0 in range(0, G, CC_GENE_BLOCK):
            b1 = min(G, b0 + CC_GENE_BLOCK)
            for key, suf in (("DD_lfc", ""), ("DD_lfc_W0", "_W0")):
                f = cc_fit_block(read_block(paths[key], (slice(None), slice(b0, b1))), sv[key], gv[key])
                for c in CC_COLS:
                    cols[f"{c}{suf}"][b0:b1] = f[c]
                wr[f"cc_pred{suf}"][:, b0:b1] = f["pred"].astype(np.float32)
                wr[f"cc_share{suf}"][:, b0:b1] = f["share"].astype(np.float32)
                del f
            Xb = read_block(paths["W2"], (nv, slice(b0, b1))).astype(np.float64)
            corr["corr_with_s"][b0:b1], n_s = pearson_block(Xb, zs)
            corr["corr_with_g2m"][b0:b1], _n = pearson_block(Xb, zg)
            corr["corr_n_wells"][b0:b1] = n_s
            Xb = read_block(paths["W1"], (nv, slice(b0, b1))).astype(np.float64)
            corr["corr_with_s_W0"][b0:b1], _n = pearson_block(Xb, ws)
            corr["corr_with_g2m_W0"][b0:b1], _n = pearson_block(Xb, wg)
            del Xb
    info["rows"].update({n: D * G for n in ("cc_pred", "cc_share", "cc_pred_W0", "cc_share_W0")})
    info["counts"]["cc_solved"] = int(np.sum(cols["cc_solved"] == 1))
    info["counts"]["cc_solved_W0"] = int(np.sum(cols["cc_solved_W0"] == 1))
    # graph modules x xref modules (4.2.5)
    mpz_p = _p(out, "graph/module_pooled_z.npy")
    if os.path.exists(mpz_p):
        mpz = np.load(mpz_p)
        gm = pd.read_parquet(_p(out, "graph/modules.parquet"), columns=["module"])["module"].to_numpy(np.int64)
        cov = module_covariates(mpz, DDm["DD_lfc"].T)
        info["inputs_used"]["graph/module_pooled_z.npy"] = "ok"
    else:
        gm = np.zeros(0, dtype=np.int64)
        cov = {"r": np.zeros((0, nx)), "rho": np.zeros((0, nx)), "n_dd": np.zeros((0, nx), np.int64),
               "null_max_r": np.full(nx, np.nan)}
        info["inputs_used"]["graph/module_pooled_z.npy"] = "absent"
    nm = gm.size
    mc = pd.DataFrame({"module": np.repeat(gm, nx).astype(np.int32),
                       "module_x": np.tile(np.arange(nx, dtype=np.int16), nm),
                       "r": cov["r"].reshape(-1).astype(np.float32), "rho": cov["rho"].reshape(-1).astype(np.float32),
                       "n_dd": cov["n_dd"].reshape(-1).astype(np.int32),
                       "null_max_r": np.tile(cov["null_max_r"], nm).astype(np.float32)})
    common.write_table(mc, out, f"{EF}/module_covariates.parquet")
    info["rows"]["module_covariates"] = len(mc)
    if getattr(opts, "with_tahoe_de", False):
        _copy_tahoe_de(out, info)
    # flags (4.2.7), then the tables with flag_ids
    ctx = {"names": names, "DD_lfc": DDm["DD_lfc"], "DD_z": DDm["DD_z"], "G": G, "D": D, "nx": nx,
           "cov": cov, "nm": nm, "lookup": lookup}
    fr = flag_effects(out, opts, ctx)
    info["flag_thresholds"] = fr["thresholds"]
    info["flags"] = fr["tallies"]
    gdf = pd.DataFrame({"col": np.arange(G, dtype=np.int32)})
    for c in CC_COLS:
        for suf in ("", "_W0"):
            v = cols[f"{c}{suf}"]
            gdf[f"{c}{suf}"] = (v.astype(np.int32) if c == "cc_n_fit" else v.astype(bool) if c == "cc_solved"
                                else v.astype(np.float32))
    gdf = gdf[["col"] + list(CC_COLS) + [f"{c}_W0" for c in CC_COLS]]
    gdf["corr_with_s"] = corr["corr_with_s"].astype(np.float32)
    gdf["corr_with_g2m"] = corr["corr_with_g2m"].astype(np.float32)
    gdf["corr_n_wells"] = corr["corr_n_wells"].astype(np.int32)
    gdf["corr_with_s_W0"] = corr["corr_with_s_W0"].astype(np.float32)
    gdf["corr_with_g2m_W0"] = corr["corr_with_g2m_W0"].astype(np.float32)
    mdd = pd.DataFrame({"module_x": np.repeat(np.arange(nx, dtype=np.int16), D),
                        "dd": np.tile(np.arange(D, dtype=np.int32), nx)})
    for a in DD_ARRAYS:
        mdd[a] = DDm[a].reshape(-1)
    write_flag_ids(out, gdf, mdd, fr)
    info["rows"].update({"genes": len(gdf), "module_drugdoses": len(mdd)})
    log(f"xref effects: cell-cycle fit solved for {info['counts']['cc_solved']:,} of {G:,} tokens")
    return info_finish(info, t0)


def write_flag_ids(out, gdf, mdd, fr):
    """The flag_ids columns of genes.parquet and module_drugdoses.parquet (flags.ids_column), then both tables."""
    gdf["flag_ids"] = flags.ids_column(fr["gene_masks"]) if fr["gene_masks"] else np.full(len(gdf), "", object)
    nx = int(mdd["module_x"].max()) + 1 if len(mdd) else 0
    D = int(len(mdd) // nx) if nx else 0
    mm = {}
    for fid, m in fr["dd_x_masks"].items():          # (dd, xmodule) -> rows (module_x, dd)
        mm[fid] = np.asarray(m, dtype=bool).T.reshape(-1)
    for fid, (m, xrows) in fr["dd_masks"].items():   # (dd) set on the rows of the named modules
        v = np.zeros((nx, D), dtype=bool)
        for x in xrows:
            v[x] = m
        mm[fid] = v.reshape(-1)
    mdd["flag_ids"] = flags.ids_column(mm) if mm else np.full(len(mdd), "", object)
    common.write_table(gdf, out, f"{EF}/genes.parquet")
    common.write_table(mdd, out, f"{EF}/module_drugdoses.parquet")


def flag_effects(out, opts, ctx) -> dict:
    """The effects flags of the registry (7.2): computed from the part's values after they are written; return the
    tallies, the thresholds in effect and the masks for the flag_ids columns."""
    names, D, G, nx = ctx["names"], ctx["D"], ctx["G"], ctx["nx"]
    tallies, ths = {}, {}
    xs, xg = (names.index(n) if n in names else -1 for n in CC_LISTS)
    lfc, z = ctx["DD_lfc"], ctx["DD_z"]
    nan_d = np.full(D, np.nan, dtype=np.float32)
    s_l, g_l = (lfc[xs] if xs >= 0 else nan_d), (lfc[xg] if xg >= 0 else nan_d)
    s_z, g_z = (z[xs] if xs >= 0 else nan_d), (z[xg] if xg >= 0 else nan_d)
    fid = "dd_cc_module_lfc_abs_gt"
    t1, t2, t3 = (flags.threshold(fid, n) for n in ("lfc_abs_gt", "lfc_abs_gt_with_z", "z_abs_min"))
    ths[fid] = {"lfc_abs_gt": t1, "lfc_abs_gt_with_z": t2, "z_abs_min": t3}
    with np.errstate(invalid="ignore"):
        comp = ((np.abs(s_l) > t1) | (np.abs(g_l) > t1) | ((np.abs(s_l) > t2) & (np.abs(s_z) >= t3))
                | ((np.abs(g_l) > t2) & (np.abs(g_z) >= t3)))
    m1 = flags.write(out, fid, comp, fields={"s_lfc": s_l, "s_z": s_z, "g2m_lfc": g_l, "g2m_z": g_z})
    tallies[fid] = int(m1.sum())
    # (dd, gene) share rule, by blocks of cc_share.npy and DD_lfc.npy
    fid = "dd_gene_cc_share_le_lfc_left_ge"
    smax, safe, left = (flags.threshold(fid, n) for n in ("cc_share_max", "cc_safety", "lfc_left_min"))
    ths[fid] = {"cc_share_max": smax, "cc_safety": safe, "lfc_left_min": left}
    comp = np.zeros((D, G), dtype=bool)
    for b0 in range(0, G, CC_GENE_BLOCK):
        b1 = min(G, b0 + CC_GENE_BLOCK)
        s_ = read_block(_p(out, f"{EF}/cc_share.npy"), (slice(None), slice(b0, b1))).astype(np.float64)
        l_ = read_block(_p(out, "atlas/effects/DD_lfc.npy"), (slice(None), slice(b0, b1))).astype(np.float64)
        with np.errstate(invalid="ignore"):
            comp[:, b0:b1] = (s_ <= smax) & (np.abs(l_) * (1.0 - safe * s_) >= left)
        del s_, l_
    m2 = flags.write(out, fid, comp)
    tallies[fid] = int(m2.sum())
    del comp, m2
    # (dd, xmodule) partner rule with tables' pair masks
    fid = "dd_module_nb_partner_same_sign"
    zmin = flags.threshold(fid, "partner_z_abs_min")
    ths[fid] = {"partner_z_abs_min": zmin}
    pair = {}
    for k in ("nb_touching_higher_doses_below", "nb_touching_no_higher_dose_lower_below",
              "nb_touching_partner_doses_below"):
        try:
            pair[k] = np.asarray(flags.read_mask(out, k), dtype=bool)
        except FileNotFoundError:
            pair[k] = np.zeros((D, D), dtype=bool)
    f89 = pair["nb_touching_higher_doses_below"] | pair["nb_touching_no_higher_dose_lower_below"]
    part = f89 | (pair["nb_touching_partner_doses_below"] & f89).T
    comp = np.zeros((D, nx), dtype=bool)
    zz = np.nan_to_num(np.asarray(z, dtype=np.float64).T)          # D x nx
    for d in np.flatnonzero(part.any(axis=1)):
        es = np.flatnonzero(part[d])
        sd = np.sign(zz[d])
        ze = zz[es]
        hit = ((np.sign(ze) == sd[None, :]) & (np.abs(ze) >= zmin)).any(axis=0)
        comp[d] = hit & (sd != 0)
    m3 = flags.write(out, fid, comp)
    tallies[fid] = int(m3.sum())
    # (module, xmodule) covariates
    fid = "module_xref_covariate_abs_r_ge"
    rmin = flags.threshold(fid, "min_abs_r")
    ths[fid] = {"min_abs_r": rmin}
    cov = ctx["cov"]
    nm = ctx["nm"]
    with np.errstate(invalid="ignore"):
        comp = np.minimum(np.abs(cov["r"]), np.abs(cov["rho"])) >= rmin
    comp = np.asarray(comp, dtype=bool).reshape(nm, nx)
    m4 = flags.write(out, fid, comp, fields={"r": cov["r"].reshape(nm, nx), "rho": cov["rho"].reshape(nm, nx),
                                             "n_dd": cov["n_dd"].reshape(nm, nx),
                                             "null_max_r": np.broadcast_to(cov["null_max_r"], (nm, nx))})
    tallies[fid] = int(m4.sum())
    gene_masks = {}
    if suite_sets(opts) is not None:
        fid = "gene_symbol_matches_noise_rna_pattern"
        pat = suite_sets(opts)["name_patterns"]["noise_rna"]
        hit = np.zeros(G, dtype=bool)
        for c, _s in match_pattern(pat["regex"], (), ctx["lookup"]):
            hit[c] = True
        m5 = flags.write(out, fid, hit)
        tallies[fid] = int(m5.sum())
        gene_masks[fid] = m5
    xrows = [x for x in (xs, xg) if x >= 0]
    return {"tallies": tallies, "thresholds": ths, "gene_masks": gene_masks,
            "dd_masks": {"dd_cc_module_lfc_abs_gt": (m1, xrows)},
            "dd_x_masks": {"dd_module_nb_partner_same_sign": m3}}


# ----------------------------------------------------------------------------- need (4.4)
def _n_modules(opts):
    n = len(published_lists())
    if bool(getattr(opts, "with_suite_lists", False)):
        with open(SUITE_SETS_FILE, encoding="utf-8") as fh:
            n += len(json.load(fh)["sets"]) + 1
    return n


def need_part(dims, opts) -> common.Need:
    """Holds E1 (token_set_effects), E2 (fit and correlation blocks), E3 (covariates), E4 (the dense (dd, gene) flag
    pass), each with the imported libraries (IMPORTS_GB); disk of 4.4. The bytes per element are the resident sizes
    measured in the fix step of review XR-4 / XR-5 (tracemalloc and VmHWM probes)."""
    G, N, D = int(dims.G), int(dims.N), int(dims.D)
    nx = _n_modules(opts)
    mem_gb = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())
    fn = getattr(atlas_core, "token_set_need", None)
    e1 = sum(fn(dims, nx, mem_gb).values()) / 1e9 if callable(fn) else TSE_PLAN_GB
    blk = min(CC_GENE_BLOCK, max(G, 1))
    e2 = (blk * D * CC_FIT_BYTES + blk * N * CC_CORR_BYTES + G * 14 * 8) / 1e9
    out = getattr(opts, "out", None)
    nm = None
    if out and os.path.exists(_p(out, "graph/modules.parquet")):
        try:
            import pyarrow.parquet as pq
            nm = int(pq.ParquetFile(_p(out, "graph/modules.parquet")).metadata.num_rows)
        except Exception:  # noqa: BLE001
            nm = None
    if nm is None:
        nm = max(G // 30, 1)
    e3 = nm * D * 8 * 2 / 1e9
    e4 = (2 * D * G + blk * D * 24) / 1e9
    holds = {"E1 token_set_effects": e1, "E2 fit and correlation blocks": e2, "E3 covariates": e3,
             "E4 dense (dd, gene) flag pass": e4}
    peak = max(holds, key=holds.get)
    arr = D * G * 4 + 128
    disk = {f"{EF}/{n}.npy": arr for n in ("cc_pred", "cc_share", "cc_pred_W0", "cc_share_W0")}
    disk.update({f"{EF}/module_drugdoses.parquet": nx * D * 60, f"{EF}/module_wells.parquet": nx * N * 20,
                 f"{EF}/genes.parquet": G * 88, f"{EF}/module_covariates.parquet": nm * nx * 20 + 4096,
                 f"{EF}/list_members.parquet": 200_000, f"{EF}/modules.parquet": 50_000,
                 f"{EF}/info.json": 20_000})
    fdisk, fbound = flag_disk(dims, PART, opts, sizes={"xmodule": nx, "module": nm})
    disk.update(fdisk)
    if bool(getattr(opts, "with_tahoe_de", False)) and out:
        fi = common.read_json(_p(out, "atlas/file_index.json")) or {}
        files = fi.get("pseudobulk") or []
        if isinstance(files, dict):
            files = list(files.values())
        disk[f"{EF}/tahoe_pseudobulk_de/*"] = sum(os.path.getsize(f) for f in files if os.path.exists(str(f)))
    return common.Need(stage="xref", mem_holds={peak: holds[peak], IMPORTS_HOLD: base_hold_gb(G)}, disk_bytes=disk,
                       tmp_bytes={}, disk_bound=fbound,
                       notes=[f"effects: peak hold {peak}", f"{nx} modules, {nm} graph modules"])

