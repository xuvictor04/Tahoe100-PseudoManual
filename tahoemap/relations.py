"""The relations stage (contract 2.0.0; 30-space 3): for each token with a vector, its partners by absolute cosine in
the embed space, with robust z, reverse rank, half-space cosines, a sign-concordance FDR and a half rule code.

Inputs (`INPUTS`): embed/gene_unit.npy and the two half-space unit arrays, the gene and line key tables. The core line
flags line_cpm_lt_frac_median_line and line_cpm_lt_frac_pooled_cpm are read in the flag pass only (`flag_pairs`).

Population: V = tokens with a finite gene_unit row; values are computed for the representatives R (first member of a
gene_key tie group) and copied to the members (30-space 1.3). Cosines come from fixed GENE_BLOCK x GENE_BLOCK tiles of
the unit rows, each unordered tile computed once in one orientation, so cos(a, b) == cos(b, a) bit for bit and every
value is the same for every --memory-gb. Every order is (abs_cos desc, col asc); every tie is counted or marked; the
lineage null sample uses keys.label_free_seed. No number reads a flag: the lineage columns are flag consequences of the
flag pass (flag roles)."""

import math
import os
import time

import numpy as np
import pandas as pd

from . import common, flags, keys, schema
from . import tlib as tl
from .embed import GENE_BLOCK

CONTRACT = "2.0.0"
VERSION = 6

# ----------------------------------------------------------------------------- parameters (30-space 3.3)
TOP = 100
MAD_FLOOR = 1e-6
FDR_TOP = 50
FDR_GRID_STEP = 0.01
REPRO_MIN = 0.2
REPRO_FDR = 0.10
ONE_HALF = 0.5
LINEAGE_BIN_WIDTH = 0.1
LINEAGE_NULL_MAX = 8000
LINEAGE_TIE = 1e-6
LINEAGE_COS = 0.5

# implementation constants (3.6)
RUNTIME_GB = 0.10
# bytes held per row (measured on the scale fixture, G 62,719, top 100, 6,271,900 rows, above the loaded inputs):
# ROW_BYTES at the flag pass (the peak: partner columns col_a, col_b, rank, rank_ba, rank_tie_group, of_n int64,
# cos, abs_cos, z_gene, z_ba float32, the half values, the flag-pass columns and their temporaries; 1.36 GB),
# ROW_BYTES_PASS1 at the end of pass 1 (the per-token row lists, the partner columns and the tie-group
# temporaries; 1.04 GB)
ROW_BYTES = 220
ROW_BYTES_PASS1 = 170
ROW_DISK_BYTES = 75
ROW_GROUP_COLS = 256
# the e1e107c cross-reference columns of gene_relations that the legacy vault reads without a presence check: written
# with the value e1e107c wrote when its sources were not loaded (30-space 6.5; contract 7.2 (a)); removed by
# space--final
LEGACY_NEUTRAL = {"locus": False, "readthrough_risk": False, "distance_bp": np.nan, "same_strand": False,
                  "shared_gene_group": False, "shared_pathway": "", "string_score": np.nan, "novel_candidate": False}

EM, RE = "embed", "relations"
FX = "atlas/effects"
INPUTS = {"unit": f"{EM}/gene_unit.npy", "unit_h1": f"{EM}/gene_unit_half1.npy", "unit_h2": f"{EM}/gene_unit_half2.npy",
          "keys_genes": f"{FX}/keys/genes.parquet", "keys_lines": f"{FX}/keys/lines.parquet",
          "embed_info": f"{EM}/info.json"}
LINE_FLAGS = ("line_cpm_lt_frac_median_line", "line_cpm_lt_frac_pooled_cpm")
PAIR_FLAG = "pair_lines_restricted_jaccard_ge"

# ----------------------------------------------------------------------------- deprecated names (30-space 6.3)
DEPRECATED = {"expressed_mask": "validate-genotype", "read_sharing_pairs": "validate-genotype",
              "read_sharing_source": "validate-genotype", "SAME_SIGN": "lookups", "SAME_SIGN_NOTE": "lookups",
              "NOVEL_COS": "vault", "NOVEL_FDR": "vault", "UNITS": "explorer-export", "COLUMN_DOCS": "explorer-export"}


def __getattr__(name):
    if name in DEPRECATED:
        from . import space_legacy
        return space_legacy.served("relations", name)
    raise AttributeError(f"module 'tahoemap.relations' has no attribute {name!r}")


def log(msg):
    common.log(msg)


def _path(out, key):
    return os.path.join(out, *INPUTS[key].split("/"))


def _require(out, key):
    p = _path(out, key)
    if not os.path.exists(p):
        raise SystemExit(f"relations: input {INPUTS[key]} is missing (written by the embed stage or by effects)")
    return p


def _load(out, key):
    m = np.load(_require(out, key), mmap_mode="r")
    try:
        return np.array(m)
    finally:
        common.close_memmap(m)
        del m


# ----------------------------------------------------------------------------- pure functions (3.1)
def pair_cos(unit_a: np.ndarray, unit_b: np.ndarray) -> float:
    """The cosine of two stored float32 unit rows (3.4.1): float64 dot, stored float32; NaN when a row is NaN."""
    return float(np.float32(np.dot(np.asarray(unit_a, np.float64), np.asarray(unit_b, np.float64))))


def fdr_at(curve: pd.DataFrame, abs_cos: float) -> float:
    """The FDR curve at abs_cos (linear interpolation on the grid; 3.4.4)."""
    return float(np.interp(abs_cos, np.asarray(curve["t"], np.float64), np.asarray(curve["fdr"], np.float64)))


class Pop:
    """The population V of a unit array and its representatives (3.4)."""

    def __init__(self, U, rep):
        U = np.asarray(U)
        rep = np.asarray(rep, dtype=np.int64)
        fin = np.all(np.isfinite(U), axis=1) if U.shape[1] else np.zeros(U.shape[0], bool)
        self.G = U.shape[0]
        self.has = fin
        self.V = np.flatnonzero(fin).astype(np.int64)
        self.R = np.unique(rep[self.V]).astype(np.int64)
        self.rep = rep
        self.ridx = np.full(self.G, -1, dtype=np.int64)           # token -> index into R
        self.ridx[self.V] = np.searchsorted(self.R, rep[self.V])
        self.vpos = np.full(self.G, -1, dtype=np.int64)           # token -> position in V
        self.vpos[self.V] = np.arange(self.V.size)
        self.rov = self.ridx[self.V]                              # rep index of each token of V
        self.w = np.bincount(self.rov, minlength=self.R.size).astype(np.int64)
        self.U = np.asarray(U[self.R], dtype=np.float64)
        self.n_v, self.n_r = int(self.V.size), int(self.R.size)
        self.members = {}
        for i in np.flatnonzero(self.w > 1):
            self.members[int(i)] = self.V[self.rov == i]


def _tile(U, i, j):
    """float64 cosines of row block i x column block j of U (GENE_BLOCK tiles); the unordered tile is computed in the
    orientation (min, max) and transposed, the diagonal tile symmetrised, so the matrix is exactly symmetric."""
    a0, a1 = i * GENE_BLOCK, min(U.shape[0], (i + 1) * GENE_BLOCK)
    b0, b1 = j * GENE_BLOCK, min(U.shape[0], (j + 1) * GENE_BLOCK)
    if i < j:
        return U[a0:a1] @ U[b0:b1].T
    if i > j:
        return (U[b0:b1] @ U[a0:a1].T).T
    C = U[a0:a1] @ U[a0:a1].T
    return np.triu(C) + np.triu(C, 1).T


def _cos_block(U, i):
    """float32 cosines of the reps of block i with every rep (rows of the block x n_r)."""
    nb = -(-U.shape[0] // GENE_BLOCK)
    return np.concatenate([_tile(U, i, j) for j in range(nb)], axis=1).astype(np.float32) if nb else \
        np.zeros((0, 0), np.float32)


def _wmedian(sorted_vals, n):
    """Median of n sorted values (mean of the two middle values when n is even); NaN when n == 0."""
    if n == 0:
        return np.nan
    if n % 2:
        return float(sorted_vals[n // 2])
    return 0.5 * (float(sorted_vals[n // 2 - 1]) + float(sorted_vals[n // 2]))


def _median_mad(v):
    """Median and MAD_SCALE x median abs deviation of the values v (float32 multiset)."""
    n = v.size
    if n == 0:
        return np.nan, np.nan
    m1 = (n - 1) // 2
    m2 = n // 2
    p = np.partition(v, [m1, m2])
    med = float(p[m1]) if n % 2 else 0.5 * (float(p[m1]) + float(p[m2]))
    d = np.abs(v.astype(np.float64) - med)
    q = np.partition(d, [m1, m2])
    mad = float(q[m1]) if n % 2 else 0.5 * (float(q[m1]) + float(q[m2]))
    return med, tl.MAD_TO_SD * mad


def _top_rows(av, cols, self_pos, N):
    """(positions, n_tied_beyond): the first N of av (float32, token level) by (value desc, col asc) without the
    position self_pos; n_tied_beyond = later positions with the N-th value."""
    n = av.size
    keep = np.ones(n, dtype=bool)
    keep[self_pos] = False
    idx = np.flatnonzero(keep)
    vals = av[idx]
    if N <= 0:
        return np.zeros(0, np.int64), 0
    if N >= idx.size:
        o = np.lexsort((cols[idx], -vals.astype(np.float64)))
        return idx[o], 0
    vn = -np.partition(-vals, N - 1)[N - 1]
    cand = np.flatnonzero(vals >= vn)
    o = np.lexsort((cols[idx[cand]], -vals[cand].astype(np.float64)))
    sel = cand[o][:N]
    tied = int(np.sum(vals == vn)) - int(np.sum(vals[sel] == vn))
    return idx[sel], tied


def partner_table(U: np.ndarray, rep: np.ndarray, top: int | None) -> dict:
    """Rows (col_a, col_b, rank, cos, abs_cos, z_gene, z_ba, rank_ba, rank_tie_group, of_n) and the per-token values
    (median_cos, mad_cos, n_tied_beyond, n_rows) of 3.4.1-3.4.3; top None = every other token."""
    pop = Pop(U, rep)
    G, n_v = pop.G, pop.n_v
    Vc = pop.V
    N = (n_v - 1) if top is None else max(0, min(int(top), n_v - 1))
    med = np.full(G, np.nan)
    mad = np.full(G, np.nan)
    n_tied = np.zeros(G, dtype=np.int64)
    rows_a, rows_b, rows_c = [], [], []
    rep_rows = {}
    nb = -(-pop.n_r // GENE_BLOCK)
    for i in range(nb):
        cb = _cos_block(pop.U, i)
        for k in range(cb.shape[0]):
            ri = i * GENE_BLOCK + k
            a = int(pop.R[ri])
            ct = cb[k][pop.rov]                            # cos of a with every token of V (float32)
            sp = int(pop.vpos[a])
            others = np.delete(ct, sp)
            m, d = _median_mad(others)
            sel, tied = _top_rows(np.abs(ct), Vc, sp, N)
            rep_rows[a] = (Vc[sel], ct[sel], tied, m, d)
    # every token of V: the rep's rows; a member's rows swap the self row (col_b = member) for the rep, re-sorted
    for a in Vc:
        a = int(a)
        r = int(pop.R[pop.ridx[a]])
        cb_, cc, tied, m, d = rep_rows[r]
        if a != r:
            cb_ = np.where(cb_ == a, r, cb_)
            o = np.lexsort((cb_, -np.abs(cc).astype(np.float64)))
            cb_, cc = cb_[o], cc[o]
        rows_a.append(np.full(cb_.size, a, dtype=np.int64))
        rows_b.append(cb_.astype(np.int64))
        rows_c.append(cc.astype(np.float32))
        med[a], mad[a], n_tied[a] = m, d, tied
    ca = np.concatenate(rows_a) if rows_a else np.zeros(0, np.int64)
    cbv = np.concatenate(rows_b) if rows_b else np.zeros(0, np.int64)
    cos = np.concatenate(rows_c) if rows_c else np.zeros(0, np.float32)
    acs = np.abs(cos)
    n_rows = np.bincount(ca, minlength=G).astype(np.int64)
    start = np.zeros(G + 1, dtype=np.int64)
    start[1:] = np.cumsum(n_rows)
    rank = (np.arange(ca.size, dtype=np.int64) - start[ca] + 1) if ca.size else np.zeros(0, np.int64)
    rank_ba = _reverse_ranks(pop, ca, cbv, acs)
    with np.errstate(invalid="ignore", divide="ignore"):
        z_gene = (cos.astype(np.float64) - med[ca]) / np.maximum(mad[ca], MAD_FLOOR)
        z_ba = (cos.astype(np.float64) - med[cbv]) / np.maximum(mad[cbv], MAD_FLOOR)
    rtg = _rank_tie_groups(pop, ca, acs, start)
    of_n = np.where(pop.has, n_v - 1, 0).astype(np.int64)
    return {"col_a": ca, "col_b": cbv, "rank": rank, "rank_tie_group": rtg, "of_n": of_n[ca], "cos": cos,
            "abs_cos": acs, "z_gene": z_gene.astype(np.float32), "z_ba": z_ba.astype(np.float32),
            "rank_ba": rank_ba, "median_cos": med.astype(np.float32), "mad_cos": mad.astype(np.float32),
            "n_tied_beyond": n_tied, "n_rows": n_rows, "token_of_n": of_n, "pop": pop, "N": N}


def _reverse_ranks(pop, ca, cb, acs):
    """rank_ba of every row (3.4.3): 1 + others of b with abs_cos above + others of b with equal abs_cos and a
    smaller col than col_a (exact; one sorted array per rep of b)."""
    res = np.zeros(ca.size, dtype=np.int64)
    if not ca.size:
        return res
    rb = pop.ridx[cb]
    order = np.argsort(rb, kind="stable")
    bounds = np.searchsorted(rb[order], np.arange(pop.n_r + 1))
    Vc = pop.V
    nb = -(-pop.n_r // GENE_BLOCK)
    for i in range(nb):
        cbk = _cos_block(pop.U, i)
        for k in range(cbk.shape[0]):
            ri = i * GENE_BLOCK + k
            lo, hi = bounds[ri], bounds[ri + 1]
            if hi <= lo:
                continue
            vt = np.abs(cbk[k][pop.rov])               # abs cos of the rep with every token of V
            o = np.lexsort((Vc, vt))
            S, Cs = vt[o], Vc[o]
            rows = order[lo:hi]
            x = acs[rows]
            colb = cb[rows]
            cola = ca[rows]
            vself = vt[pop.vpos[colb]]
            right = np.searchsorted(S, x, side="right")
            left = np.searchsorted(S, x, side="left")
            greater = (S.size - right) - (vself > x).astype(np.int64)
            eq = np.zeros(rows.size, dtype=np.int64)
            for t in range(rows.size):
                seg = Cs[left[t]:right[t]]
                e = int(np.searchsorted(seg, cola[t]))
                if vself[t] == x[t] and colb[t] < cola[t]:
                    e -= 1
                eq[t] = e
            res[rows] = 1 + greater + eq
    return res


def _rank_tie_groups(pop, ca, acs, start):
    """rank_tie_group (3.4.2): equal float32 abs_cos among the rows of one col_a, and every row of the tokens of one
    gene_key tie group, form one group; the value is the file row index of its first row; -1 for a single row."""
    n = ca.size
    tg = np.full(n, -1, dtype=np.int64)
    if not n:
        return tg
    same = np.r_[False, (ca[1:] == ca[:-1]) & (acs[1:] == acs[:-1])]
    gstart = np.flatnonzero(~same)
    gid = np.cumsum(~same) - 1
    size = np.bincount(gid)
    first = gstart[gid]
    tg = np.where(size[gid] > 1, first, -1).astype(np.int64)
    for ri, mem in pop.members.items():
        r = int(pop.R[ri])
        f = int(start[r]) if start[r + 1] > start[r] else int(min(start[m] for m in mem))
        for m in mem:
            tg[start[m]:start[m + 1]] = f
    return tg


def fdr_curve(U1: np.ndarray, U2: np.ndarray, rep: np.ndarray) -> pd.DataFrame:
    """The sign-concordance FDR curve (3.4.4) over t = 0.00 .. 1.00."""
    U1, U2 = np.asarray(U1), np.asarray(U2)
    fin = np.all(np.isfinite(U1), axis=1) & np.all(np.isfinite(U2), axis=1) if U1.shape[1] and U2.shape[1] \
        else np.zeros(U1.shape[0], bool)
    grid = np.round(np.arange(0, int(round(1 / FDR_GRID_STEP)) + 1) * FDR_GRID_STEP, 10)
    hist_a = np.zeros(grid.size, dtype=np.int64)
    hist_d = np.zeros(grid.size, dtype=np.int64)
    n_tok, n_pairs = int(fin.sum()), 0
    if n_tok >= 2:
        rep = np.asarray(rep, dtype=np.int64).copy()
        T = np.flatnonzero(fin)
        rep_t = rep[T]
        for A, B in ((U1, U2), (U2, U1)):
            UA = np.where(fin[:, None], A, 0.0)
            UA = np.asarray(UA[T], dtype=np.float64)
            UB = np.asarray(np.where(fin[:, None], B, 0.0)[T], dtype=np.float64)
            pop = Pop(UA, np.searchsorted(T, rep_t))
            N = min(FDR_TOP, pop.n_v - 1)
            nb = -(-pop.n_r // GENE_BLOCK)
            for i in range(nb):
                cb = _cos_block(pop.U, i)
                for k in range(cb.shape[0]):
                    ri = i * GENE_BLOCK + k
                    a = int(pop.R[ri])
                    ct = cb[k][pop.rov]
                    sel, _tied = _top_rows(np.abs(ct), pop.V, int(pop.vpos[a]), N)
                    b = pop.V[sel]
                    cA = ct[sel].astype(np.float64)
                    cB = (UB[b] @ UB[a]).astype(np.float32).astype(np.float64)
                    agree = (np.sign(cA) == np.sign(cB)) & (cA != 0) & (cB != 0)
                    s = np.abs(cB)
                    idx = np.minimum(np.floor(s / FDR_GRID_STEP + 1e-9).astype(np.int64), grid.size - 1)
                    wgt = int(pop.w[ri])
                    hist_a += wgt * np.bincount(idx[agree], minlength=grid.size)
                    hist_d += wgt * np.bincount(idx[~agree], minlength=grid.size)
                    n_pairs += wgt * int(b.size)
    pa = np.cumsum(hist_a[::-1])[::-1]
    pdis = np.cumsum(hist_d[::-1])[::-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        raw = np.where(pa > 0, np.minimum(1.0, (pdis + 1.0) / np.maximum(pa, 1)), 1.0)
    fdr = np.minimum.accumulate(raw)
    df = pd.DataFrame({"t": grid.astype(np.float64), "pairs_agree": pa.astype(np.int64),
                       "pairs_disagree": pdis.astype(np.int64), "fdr": fdr.astype(np.float64)})
    df.attrs["n_tokens"], df.attrs["pairs"] = n_tok, n_pairs
    return df


def half_rule_code(cos, h1, h2, fdr) -> np.ndarray:
    """int8 code of 3.4.5: 2, 1, 0, or -1 when a half cosine is NaN."""
    cos, h1, h2, fdr = (np.asarray(x, dtype=np.float64) for x in (cos, h1, h2, fdr))
    mn = np.minimum(np.abs(h1), np.abs(h2))
    mx = np.maximum(np.abs(h1), np.abs(h2))
    same = (np.sign(h1) == np.sign(h2)) & (np.sign(h1) == np.sign(cos)) & (np.sign(cos) != 0)
    with np.errstate(invalid="ignore"):
        c2 = same & (mn >= REPRO_MIN) & (fdr <= REPRO_FDR)
        c1 = ~c2 & (mx >= ONE_HALF) & (mn < REPRO_MIN)
    code = np.where(c2, 2, np.where(c1, 1, 0)).astype(np.int8)
    code[np.isnan(h1) | np.isnan(h2)] = -1
    return code


def _half_values(U1, U2, ca, cb, cos, curve):
    def dots(H):
        if not H.shape[1]:
            return np.full(ca.size, np.nan, np.float32)
        out = np.empty(ca.size, np.float32)
        for s in range(0, ca.size, 1 << 18):
            e = min(ca.size, s + (1 << 18))
            out[s:e] = np.einsum("ij,ij->i", H[ca[s:e]].astype(np.float64), H[cb[s:e]].astype(np.float64))
        return out
    h1, h2 = dots(U1), dots(U2)
    a1, a2 = np.abs(h1.astype(np.float64)), np.abs(h2.astype(np.float64))
    mn, mx = np.minimum(a1, a2), np.maximum(a1, a2)
    s1, s2 = np.sign(h1), np.sign(h2)
    with np.errstate(invalid="ignore"):
        agree = (s1 == s2) & (s1 != 0)
        fdr = np.where(agree, np.interp(np.nan_to_num(mn), curve["t"].to_numpy(), curve["fdr"].to_numpy()), 1.0)
    fdr[np.isnan(h1) | np.isnan(h2)] = np.nan
    same = (s1 == s2) & (s1 == np.sign(cos)) & (np.sign(cos) != 0)
    code = half_rule_code(cos, h1, h2, fdr)
    return {"cos_half1": h1, "cos_half2": h2, "min_abs_half_cos": mn.astype(np.float32),
            "max_abs_half_cos": mx.astype(np.float32), "same_sign_halves": same, "fdr": fdr.astype(np.float32),
            "half_rule_code": code}


# ----------------------------------------------------------------------------- flag pass (3.4.6)
_POP8 = np.array([bin(i).count("1") for i in range(256)], dtype=np.int16)


def _shared(bits, a, b):
    out = np.empty(a.size, dtype=np.int64)
    for s in range(0, a.size, 1 << 18):
        e = min(a.size, s + (1 << 18))
        out[s:e] = _POP8[np.bitwise_and(bits[a[s:e]], bits[b[s:e]])].sum(axis=1)
    return out


def _jaccard(na, nb, sh):
    un = na + nb - sh
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(un > 0, sh / np.where(un > 0, un, 1), 0.0)


def _bin(sh, na, nb, nbins):
    un = na + nb - sh
    with np.errstate(invalid="ignore", divide="ignore"):
        j = np.where(un > 0, sh / np.where(un > 0, un, 1), 0.0)
    return np.minimum(np.floor(j / LINEAGE_BIN_WIDTH + 1e-9).astype(np.int64), nbins - 1)


def _lineage_null(U, P, bits, n_lines, nbins):
    """The null sample and the sorted abs cosines of its pairs per Jaccard bin (3.4.6)."""
    nP = int(P.size)
    if nP > LINEAGE_NULL_MAX:
        rng = np.random.default_rng(keys.label_free_seed("relations.lineage_null", nP, LINEAGE_NULL_MAX))
        S = np.sort(P[np.sort(rng.choice(nP, LINEAGE_NULL_MAX, replace=False))])
    else:
        S = P
    per = [[] for _ in range(nbins)]
    US = np.asarray(U[S], dtype=np.float64)
    for i0 in range(0, S.size, GENE_BLOCK):
        i1 = min(S.size, i0 + GENE_BLOCK)
        C = np.abs(US[i0:i1] @ US.T).astype(np.float32)
        ii, jj = np.nonzero(np.arange(i0, i1)[:, None] < np.arange(S.size)[None, :])
        a, b = S[i0 + ii], S[jj]
        bn = _bin(_shared(bits, a, b), n_lines[a], n_lines[b], nbins)
        v = C[ii, jj]
        for k in range(nbins):
            per[k].append(v[bn == k])
    null = [np.sort(np.concatenate(x)) if x else np.zeros(0, np.float32) for x in per]
    return S, null


def flag_pairs(out: str, values: dict) -> dict:
    """FLAG_FUNCTION of pair_lines_restricted_jaccard_ge (30-space 5): the lineage numbers of every row from the core
    line flags (final masks) and the flag written with flags.write as a sparse record at every size (the evaluated
    positions are the rows' (col_a, col_b) pairs sorted by key). values: col_a, col_b, abs_cos (rows),
    U (G x k unit rows), V (tokens with a vector), G, L."""
    ca, cb = np.asarray(values["col_a"], np.int64), np.asarray(values["col_b"], np.int64)
    acs = np.asarray(values["abs_cos"], np.float32)
    G, L = int(values["G"]), int(values["L"])
    masked = np.zeros((L, G), dtype=bool)
    for fid in LINE_FLAGS:
        p = os.path.join(out, *flags.flag_folder(fid).split("/"), f"{fid}.npy")
        if os.path.exists(p):
            masked |= np.asarray(flags.read_mask(out, fid), dtype=bool).reshape(L, G)
    E = ~masked.T                                                    # G x L: lines counted for each token
    n_lines = E.sum(axis=1).astype(np.int64)
    bits = np.packbits(E, axis=1)
    nbins = int(round(1.0 / LINEAGE_BIN_WIDTH))
    V = np.asarray(values["V"], np.int64)
    U = values["U"]
    P = V[n_lines[V] >= 1]
    S, null = _lineage_null(U, P, bits, n_lines, nbins)

    def fields(a, b, x):
        na, nb_, sh = n_lines[a], n_lines[b], _shared(bits, a, b)
        bn = _bin(sh, na, nb_, nbins)
        p = np.full(a.size, np.nan)
        for k in range(nbins):
            sel = np.flatnonzero(bn == k)
            if sel.size:
                arr = null[k]
                cnt = arr.size - np.searchsorted(arr, x[sel] - LINEAGE_TIE, side="left")
                p[sel] = (1.0 + cnt) / (1.0 + arr.size)
        p[(na == 0) | (nb_ == 0)] = np.nan
        return {"n_lines_a": na.astype(np.int16), "n_lines_b": nb_.astype(np.int16),
                "lines_shared": sh.astype(np.int16), "lines_jaccard": _jaccard(na, nb_, sh).astype(np.float32),
                "lineage_p": p.astype(np.float32), "n_lines": np.full(a.size, L, dtype=np.int16)}

    rows = fields(ca, cb, acs)
    lim = math.floor(flags.threshold(PAIR_FLAG, "max_share") * L + 1e-9)
    computed = (rows["n_lines_a"] <= lim) & (rows["n_lines_b"] <= lim) & \
        (rows["lines_jaccard"] >= flags.threshold(PAIR_FLAG, "min_jaccard"))
    # sparse record at every size (CS6): the rows' index pairs sorted by key are the evaluated positions
    o = np.lexsort((cb, ca))
    ev = (ca[o], cb[o])
    fin = flags.write(out, PAIR_FLAG, computed[o], fields={k: v[o] for k, v in rows.items()}, evaluated=ev)
    row_set = np.zeros(ca.size, dtype=bool)
    row_set[o] = np.asarray(fin, dtype=bool)
    key = np.minimum(ca, cb) * G + np.maximum(ca, cb)
    share = [float(np.mean(a >= LINEAGE_COS)) if a.size else None for a in null]
    info = {"n_lines": L, "null_tokens": int(P.size), "null_sampled": int(S.size),
            "null_pairs": int(sum(a.size for a in null)), "pairs_per_bin": [int(a.size) for a in null],
            "share_abs_cos_ge_lineage_cos_per_bin": share}
    tally = {PAIR_FLAG: {"n_set": int(row_set.sum()), "n_set_pairs": int(np.unique(key[row_set]).size),
                         "n_positions": int(ca.size)}}
    rows.update({"row_set": row_set, "lineage_info": info, "tallies": tally})
    return rows


def _flag_units(fr, sl):
    """The flag-role text units of the rows sl of one row group (3.4.7): flag_ids, legacy lineage_pair and alert
    (flags.render once per set row, from the row's own record values)."""
    m = np.asarray(fr["row_set"][sl], dtype=bool)
    ids = flags.ids_column({PAIR_FLAG: m}) if m.size else np.zeros(0, dtype=object)
    alert = np.full(m.size, "", dtype=object)
    for i in np.flatnonzero(m):
        alert[i] = flags.render(PAIR_FLAG, {k: fr[k][sl][i] for k in ("n_lines_a", "n_lines_b", "lines_shared",
                                                                       "lines_jaccard", "lineage_p", "n_lines")})
    return ids, m, alert


# ----------------------------------------------------------------------------- the stage (3.4.7)
def _top_option(opts):
    v = str(getattr(opts, "relations_top", None) or TOP).strip().lower()
    if v == "all":
        return None, "all"
    try:
        n = int(v)
    except ValueError:
        raise SystemExit(f"relations: --relations-top {v!r}: a whole number or 'all'") from None
    if n < 1:
        raise SystemExit(f"relations: --relations-top {v!r}: at least 1")
    return n, str(n)


def _nonfinite(rec, rel, unit, v):
    v = np.asarray(v)
    if v.dtype.kind != "f":
        return
    cur = rec.setdefault(rel, {}).setdefault(unit, {"nan": 0, "posinf": 0, "neginf": 0})
    cur["nan"] += int(np.isnan(v).sum())
    cur["posinf"] += int(np.isposinf(v).sum())
    cur["neginf"] += int(np.isneginf(v).sum())


def _remove_previous(out):
    root = os.path.join(out, RE)
    if not os.path.isdir(root):
        return
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            common.remove_file(os.path.join(dirpath, f))


def run_stage(out, opts) -> dict:
    """The relations stage (3.4): partners, reverse values, half cosines and the FDR curve, the flag pass, then the
    rows written by row groups of ROW_GROUP_COLS col_a. Returns the stamp info."""
    t0 = time.time()
    _remove_previous(out)
    os.makedirs(os.path.join(out, RE), exist_ok=True)
    top, top_txt = _top_option(opts)
    for k in INPUTS:
        _require(out, k)
    U = _load(out, "unit")
    U1, U2 = _load(out, "unit_h1"), _load(out, "unit_h2")
    kg = pd.read_parquet(_path(out, "keys_genes"), columns=["col", "symbol", "gene_key_tie_group"]).sort_values("col")
    L = len(pd.read_parquet(_path(out, "keys_lines"), columns=["line"]))
    G = U.shape[0]
    rep = keys.tie_first(kg["gene_key_tie_group"].to_numpy())
    mem_gb = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())
    bpr = common.chunk_size(mem_gb, GENE_BLOCK * G * 24, -(-G // GENE_BLOCK),
                            fixed_gb=sum(_holds("1", common.Dims(G=G, N=0, L=L, D=0, DR=0, P=0, NP=0, VP=0,
                                                                 K=U.shape[1]), opts).values()))
    log(f"relations: {G:,} tokens, k {U.shape[1]}, top {top_txt}")
    pt = partner_table(U, rep, top)
    pop = pt["pop"]
    curve = fdr_curve(U1, U2, rep)
    hv = _half_values(U1, U2, pt["col_a"], pt["col_b"], pt["cos"], curve)
    rank, rank_ba = pt["rank"], pt["rank_ba"]
    z_gene, z_ba = pt["z_gene"], pt["z_ba"]
    spec = np.minimum(np.abs(z_gene), np.abs(z_ba)).astype(np.float32)
    fr = flag_pairs(out, {"col_a": pt["col_a"], "col_b": pt["col_b"], "abs_cos": pt["abs_cos"], "U": U,
                          "V": pop.V, "G": G, "L": L})
    sym = kg["symbol"].fillna("").astype(str).to_numpy(dtype=object)
    nonfinite = {}
    ca = pt["col_a"]
    n = ca.size
    code = hv["half_rule_code"]
    rel = f"{RE}/gene_relations.parquet"
    with common.PartWriter(out, rel, key="col_a") as w:
        bounds = np.searchsorted(ca, np.arange(0, G + ROW_GROUP_COLS, ROW_GROUP_COLS))
        for gi in range(bounds.size - 1):
            s, e = int(bounds[gi]), int(bounds[gi + 1])
            if e <= s:
                continue
            sl = slice(s, e)
            ids, lp, alert = _flag_units(fr, sl)
            df = pd.DataFrame({
                "col_a": ca[sl].astype(np.int32), "col_b": pt["col_b"][sl].astype(np.int32),
                "rank": rank[sl].astype(np.int32), "rank_tie_group": pt["rank_tie_group"][sl].astype(np.int64),
                "of_n": pt["of_n"][sl].astype(np.int32), "cos": pt["cos"][sl], "abs_cos": pt["abs_cos"][sl],
                "z_gene": z_gene[sl], "z_ba": z_ba[sl], "rank_ba": rank_ba[sl].astype(np.int32),
                "mutual_rank": np.maximum(rank[sl], rank_ba[sl]).astype(np.int32), "specificity": spec[sl],
                "cos_half1": hv["cos_half1"][sl], "cos_half2": hv["cos_half2"][sl],
                "min_abs_half_cos": hv["min_abs_half_cos"][sl], "max_abs_half_cos": hv["max_abs_half_cos"][sl],
                "same_sign_halves": hv["same_sign_halves"][sl], "fdr": hv["fdr"][sl],
                "half_rule_code": code[sl], "n_lines_a": fr["n_lines_a"][sl], "n_lines_b": fr["n_lines_b"][sl],
                "lines_shared": fr["lines_shared"][sl], "lines_jaccard": fr["lines_jaccard"][sl],
                "lineage_p": fr["lineage_p"][sl], "flag_ids": ids, "symbol_a": sym[ca[sl]],
                "symbol_b": sym[pt["col_b"][sl]],
                "evidence": np.where(code[sl] >= 0, np.char.add("half_rule_code ", code[sl].astype(str)), "")
                .astype(object),
                "reproducible": code[sl] == 2, "lineage_pair": lp, "alert": alert})
            for c, v in LEGACY_NEUTRAL.items():         # neutral legacy units (contract 7.2 (a); 3.5.1)
                df[c] = np.full(len(df), v, dtype=object if isinstance(v, str) else type(v))
            for c in df.columns:
                if df[c].dtype.kind == "f":
                    _nonfinite(nonfinite, rel, c, df[c].to_numpy())
            w.write(df)
    n_code = {c: np.bincount(ca[code == c], minlength=G) for c in (1, 2)}
    genes = pd.DataFrame({"col": np.arange(G, dtype=np.int32), "has_vector": pop.has, "rep_col": rep.astype(np.int32),
                          "of_n": pt["token_of_n"].astype(np.int32), "n_rows": pt["n_rows"].astype(np.int32),
                          "n_tied_beyond": pt["n_tied_beyond"].astype(np.int32), "median_cos": pt["median_cos"],
                          "mad_cos": pt["mad_cos"], "n_code_2": n_code[2].astype(np.int32),
                          "n_code_1": n_code[1].astype(np.int32)})
    for c in ("median_cos", "mad_cos"):
        _nonfinite(nonfinite, f"{RE}/genes.parquet", c, genes[c].to_numpy())
    common.write_table(genes, out, f"{RE}/genes.parquet")
    common.write_table(curve.reset_index(drop=True), out, f"{RE}/fdr_curve.csv")
    key = np.minimum(ca, pt["col_b"]) * G + np.maximum(ca, pt["col_b"])
    ukey, first = np.unique(key, return_index=True)
    info = {"dims": {"G": G, "L": L, "K": int(U.shape[1])}}
    info.update(common.stage_records("relations"))
    info["options"] = {"relations_top": top_txt}
    info["population"] = {"n_tokens": G, "n_with_vector": pop.n_v, "n_reps": pop.n_r}
    info["rows_total"] = int(n)
    info["pairs_total"] = int(ukey.size)
    info["rows_by_half_rule_code"] = {str(c): int(np.sum(code == c)) for c in (-1, 0, 1, 2)}
    info["pairs_by_half_rule_code"] = {str(c): int(np.sum(code[first] == c)) for c in (-1, 0, 1, 2)}
    with np.errstate(invalid="ignore"):
        info["rows_fdr_le_repro_fdr"] = int(np.sum(hv["fdr"] <= REPRO_FDR))
    info["share_rows_code_2"] = float(np.sum(code == 2) / n) if n else None
    info["fdr_curve"] = {"n_tokens": int(curve.attrs.get("n_tokens", 0)), "pairs": int(curve.attrs.get("pairs", 0))}
    info["lineage"] = fr["lineage_info"]
    info["flag_tallies"] = fr["tallies"]
    info["nonfinite"] = nonfinite
    from .embed import _library
    info["library"] = _library()
    info["blocks_per_read"] = {"1": int(bpr)}
    info["minutes"] = round((time.time() - t0) / 60.0, 3)
    info["peak_rss_mb"] = common.peak_rss_mb()
    common.write_json(info, os.path.join(out, RE, "info.json"))
    tl.write_text_atomic(os.path.join(out, RE, "README.md"), schema.readme("relations"))
    log(f"relations: {n:,} rows, {ukey.size:,} pairs; half_rule_code 2 on {info['rows_by_half_rule_code']['2']:,} "
        "rows")
    return {"dims": info["dims"], "rows": {"gene_relations": int(n), "genes": G}}


# ----------------------------------------------------------------------------- need (3.6)
def _rows_bound(dims, opts):
    G = int(dims.G)
    top, _ = _top_option(opts) if opts is not None else (TOP, str(TOP))
    return G * (max(G - 1, 0) if top is None else min(int(top), max(G - 1, 0)))


def _holds(phase, dims, opts):
    G, L, k = int(dims.G), int(dims.L), int(getattr(dims, "K", 64) or 64)
    rows = _rows_bound(dims, opts)
    gb = 1e-9
    h = {"runtime": RUNTIME_GB}
    if phase == "1":
        h.update({"u": G * k * 8 * gb, "halves": 2 * G * k * 4 * gb,
                  "tiles": GENE_BLOCK * G * (8 + 4 + 4 + 8) * gb, "rows": rows * ROW_BYTES_PASS1 * gb,
                  "medians": G * 16 * gb})
    elif phase == "2":
        h.update({"u_halves": (G * k * 8 + 2 * G * k * 4) * gb, "rows": rows * ROW_BYTES * gb,
                  "sorted": GENE_BLOCK * G * 4 * gb})
    elif phase == "F":
        nm = min(G, LINEAGE_NULL_MAX)
        h.update({"rows": rows * ROW_BYTES * gb, "e_masks": (G * 8 + 2 * L * G) * gb,
                  "null": nm * nm / 2 * 4 * gb,
                  "null_block": GENE_BLOCK * nm * 12 * gb, "u": G * k * 4 * gb})
    else:
        h.update({"rows": rows * ROW_BYTES * gb, "row_group": ROW_GROUP_COLS * TOP * 150 * gb})
    return h


def need(dims, opts) -> common.Need:
    holds = {ph: _holds(ph, dims, opts) for ph in ("1", "2", "F", "W")}
    peak = max(holds, key=lambda p: sum(holds[p].values()))
    G = int(dims.G)
    rows = _rows_bound(dims, opts)
    disk = {f"{RE}/gene_relations.parquet": rows * ROW_DISK_BYTES, f"{RE}/gene_relations_parts.json": 200_000,
            f"{RE}/genes.parquet": G * 40, f"{RE}/fdr_curve.csv": 4096, f"{RE}/info.json": 200_000,
            f"{RE}/README.md": 100_000}
    fl = tl.flag_disk_bytes("relations", dims)
    disk.update(fl)
    bound = {k: max(v, rows * 24) for k, v in fl.items() if not k.endswith(".npy")}
    return common.Need(stage="relations", mem_holds=holds[peak], disk_bytes=disk, tmp_bytes={}, disk_bound=bound,
                       notes=[f"peak phase {peak}", f"rows bound {rows:,} (every token with a vector)"])
