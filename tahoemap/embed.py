"""The embed stage (contract 2.0.0; 30-space 2): a k-dimensional space of the per-line z of the drug-dose x line
contexts, fitted on a numeric fit set and applied to every token, drug-dose, context and line.

Inputs (`INPUTS`, OUT-relative): the key tables of atlas/effects/keys, core's drugdoses.parquet (n_sig_genes), the
D x G arrays DD_z, DD_z_unscaled, DD_log10_q{up,dn} and their unscaled forms, DD_call, DD_call_unscaled, line_cpm
(L x G), the tensor arrays DDL_z and DDL_z_unscaled (G x D x L), tables/info.json (line_z_threshold),
tables/drugs.parquet (best_dd) and tables/lines.parquet (cell_name, labels only). Flags are read in the flag pass only.

Phases (one process): A hits and finite counts (one read of DDL_z); fit set; B row means and scales of the three
spaces (one read); S1 the broad-component SVDs of the full and half spaces in lockstep; S2 the main SVDs (full,
with_broad, half 0, half 1) in lockstep; P projections of every token and context (one read of DDL_z and
DDL_z_unscaled); M drug-dose projections, line vectors and drug-dose similarity (column blocks of the D x G arrays);
flag pass; tables. X is never materialised: `BlockOperator` reads DDL_z by blocks of GENE_BLOCK tokens and every sum
over blocks is accumulated in float64 in block order, so every value is the same for every --memory-gb.

Every number depends only on counts and the design; every order and tie-break uses the keys of keys.py; every seed is
keys.label_free_seed; no number reads a flag (flags are written by flags.write in `flag_genes` and copied into
flag-role units by `_flag_units`). Corrected values carry their twins (D1)."""

import math
import os
import time

import numpy as np
import pandas as pd

from . import atlas_core, common, flags, keys, schema
from . import tlib as tl

CONTRACT = "2.0.0"
VERSION = 7
GENE_BLOCK = 128

# ----------------------------------------------------------------------------- parameters (30-space 2.3)
Z_CLIP = 8.0
HIT_Z = 3.0
LINE_ACTIVE_Z = 5.0
LINE_ACTIVE_MIN_LINES = 2
LINE_RESP_MIN_LINES = 2
FIT_MIN_DD = 5
FIT_MIN_ROWS = 10
CTX_MIN_FINITE = 10
CTX_MIN_FINITE_FRAC = 0.2
BROAD_EXAMINED = 10
BROAD_MAXPC = 3
BROAD_R = 0.3
BROAD_FRAC = 0.05
BROAD_MIN = 200
SVD_ITER = 24
SVD_OVERSAMPLE = 20
SIM_KEEP_Z = 3.0
SIM_CLIP = 10.0
COMPONENT_TOP_GENES = 15
COMPONENT_TOP_DD = 10
COMPONENT_TOP_LINES = 8
BROAD_TOP_DD = 5

# implementation constants (they change no value; 30-space 1.2, 2.6)
RUNTIME_GB = 0.10                   # pyarrow, pandas, scipy after import (design value of 2.6)
SIM_ROW_GROUP_DD = 64
CONTEXT_BYTES_PER_TOKEN = 1950      # keys frames, labels, fit-set arrays and row statistics held from the context
                                    # load on (measured on the scale fixture: 0.122 GB at G 62,719)
SIM_BYTES_PER_ROW = 45
DD_COLS_PER_READ = GENE_BLOCK       # gene columns of the D x G arrays per step of phase M
ROWS_PER_SUM = 16                   # rows per step of the squared-row sums of pass P (a 16-row temporary)

FX = "atlas/effects"
TD = "tensor"
TB = "tables"
EM = "embed"
INPUTS = {
    "keys_genes": f"{FX}/keys/genes.parquet", "keys_dds": f"{FX}/keys/dds.parquet",
    "keys_lines": f"{FX}/keys/lines.parquet", "keys_drugs": f"{FX}/keys/drugs.parquet",
    "core_dds": f"{FX}/drugdoses.parquet",
    "z": f"{FX}/DD_z.npy", "z_u": f"{FX}/DD_z_unscaled.npy",
    "lq_up": f"{FX}/DD_log10_qup.npy", "lq_dn": f"{FX}/DD_log10_qdn.npy",
    "lq_up_u": f"{FX}/DD_log10_qup_unscaled.npy", "lq_dn_u": f"{FX}/DD_log10_qdn_unscaled.npy",
    "call": f"{FX}/DD_call.npy", "call_u": f"{FX}/DD_call_unscaled.npy", "line_cpm": f"{FX}/line_cpm.npy",
    "DDL": f"{TD}/DDL_z.npy", "DDL_u": f"{TD}/DDL_z_unscaled.npy",
    "tables_info": f"{TB}/info.json", "tables_drugs": f"{TB}/drugs.parquet", "tables_lines": f"{TB}/lines.parquet",
    "tables_genes": f"{TB}/genes.parquet",
}
WRITERS = {FX: "effects", TD: "tensor", TB: "tables"}
SPACE_IDS = {"full": 0, "h0": 1, "h1": 2, "with_broad": 3, "broad_full": 10, "broad_h0": 11, "broad_h1": 12,
             "refit_full": 20, "refit_with_broad": 23, "refit_broad_full": 30}

# ----------------------------------------------------------------------------- deprecated names (30-space 6.3)
DEPRECATED = {"capped": "validate-genotype", "COLUMN_DOCS": "explorer-export"}


def __getattr__(name):
    if name in DEPRECATED:
        from . import space_legacy
        return space_legacy.served("embed", name)
    raise AttributeError(f"module 'tahoemap.embed' has no attribute {name!r}")


def log(msg):
    common.log(msg)


# ----------------------------------------------------------------------------- inputs (2.2; 1.5)
def _path(out, key):
    return os.path.join(out, *INPUTS[key].split("/"))


def _require(out, key):
    p = _path(out, key)
    if not os.path.exists(p):
        rel = INPUTS[key]
        who = next((v for k, v in WRITERS.items() if rel.startswith(k + "/")), "?")
        raise SystemExit(f"embed: input {rel} is missing (written by the {who} stage)")
    return p


def _rows(out, key, r0, r1, dtype=np.float32):
    """Rows r0:r1 of an array input, copied; the map is closed before returning (1.5)."""
    m = np.load(_require(out, key), mmap_mode="r")
    try:
        return np.array(m[r0:r1], dtype=dtype)
    finally:
        common.close_memmap(m)
        del m


def _cols(out, key, c0, c1, dtype=np.float32):
    m = np.load(_require(out, key), mmap_mode="r")
    try:
        return np.array(m[:, c0:c1], dtype=dtype)
    finally:
        common.close_memmap(m)
        del m


def _shape(out, key):
    m = np.load(_require(out, key), mmap_mode="r")
    try:
        return tuple(int(s) for s in m.shape), m.dtype.name
    finally:
        common.close_memmap(m)
        del m


# ----------------------------------------------------------------------------- the matrix-free operator (2.4.4)
class TensorSource:
    """Blocks of GENE_BLOCK tokens of a G x D x L tensor file, read `blocks_per_read` blocks at a time; each block is
    yielded as (g0, g1, float32 array (g1 - g0) x C)."""

    def __init__(self, out, key, G, C, blocks_per_read):
        self.out, self.key, self.G, self.C = out, key, int(G), int(C)
        self.blocks_per_read = max(1, int(blocks_per_read))
        self.n_reads = 0

    def blocks(self):
        nb = -(-self.G // GENE_BLOCK)
        for b0 in range(0, nb, self.blocks_per_read):
            b1 = min(nb, b0 + self.blocks_per_read)
            r0, r1 = b0 * GENE_BLOCK, min(self.G, b1 * GENE_BLOCK)
            slab = _rows(self.out, self.key, r0, r1).reshape(r1 - r0, self.C)
            self.n_reads += 1
            for g0 in range(r0, r1, GENE_BLOCK):
                g1 = min(r1, g0 + GENE_BLOCK)
                yield g0, g1, slab[g0 - r0:g1 - r0]
            del slab


class ArraySource:
    """The same over an in-memory G x C array (tests)."""

    def __init__(self, X):
        self.X = np.asarray(X, dtype=np.float32)
        self.G, self.C = self.X.shape
        self.n_reads = 0

    def blocks(self):
        self.n_reads += 1
        for g0 in range(0, self.G, GENE_BLOCK):
            g1 = min(self.G, g0 + GENE_BLOCK)
            yield g0, g1, self.X[g0:g1]


def _clip(Z):
    return np.clip(np.nan_to_num(np.asarray(Z, dtype=np.float64), nan=0.0, posinf=Z_CLIP, neginf=-Z_CLIP),
                   -Z_CLIP, Z_CLIP)


def _clip64(Z):
    """clip(nan_to_num(Z)) as a new float64 array, the steps done in place (one float64 copy of Z; the values of
    `_clip`)."""
    x = np.array(Z, dtype=np.float64)
    np.nan_to_num(x, copy=False, nan=0.0, posinf=Z_CLIP, neginf=-Z_CLIP)
    np.clip(x, -Z_CLIP, Z_CLIP, out=x)
    return x


def _standardise_(x, mu, sc):
    """t(x) = (x - mu[:, None]) / sc[:, None] in place on a float64 array of clipped rows; returns x."""
    x -= mu[:, None]
    x /= sc[:, None]
    return x


class BlockOperator:
    """X_s (fit tokens x contexts J of space s) of the standardised rows t_s(x) = (clip(x) - mu[g]) / sc[g], never
    materialised; `removal` = (U_r, S_r, V_r) gives X' = X - U_r S_r V_r^T applied implicitly (2.4.4)."""

    def __init__(self, source, fit_cols, J, mu, sc, removal=None):
        self.source = source
        self.fit_cols = np.asarray(fit_cols, dtype=np.int64)
        self.J = np.asarray(J, dtype=np.int64)
        self.mu = np.asarray(mu, dtype=np.float64)
        self.sc = np.asarray(sc, dtype=np.float64)
        self.removal = removal
        self.n_rows, self.n_cols = int(self.fit_cols.size), int(self.J.size)

    def rows_of_block(self, g0, g1):
        a, b = np.searchsorted(self.fit_cols, [g0, g1])
        return int(a), int(b)

    def block(self, g0, g1, Zb):
        """(r0, r1, T): rows r0:r1 of X held by tokens g0..g1-1 and their standardised values (float64)."""
        r0, r1 = self.rows_of_block(g0, g1)
        if r1 <= r0:
            return r0, r1, None
        loc = self.fit_cols[r0:r1] - g0
        cols = self.fit_cols[r0:r1]
        # one float32 copy of the (rows, J) cells and one float64 array, transformed in place (the values of
        # (clip(nan_to_num(x)) - mu) / sc)
        x = _clip64(Zb[np.ix_(loc, self.J)])
        return r0, r1, _standardise_(x, self.mu[cols], self.sc[cols])

    def finish_matmat(self, Y, A):
        if self.removal is not None:
            Ur, Sr, Vr = self.removal
            Y -= Ur @ (Sr[:, None] * (Vr.T @ A))
        return Y

    def finish_rmatmat(self, Z, B):
        if self.removal is not None:
            Ur, Sr, Vr = self.removal
            Z -= Vr @ (Sr[:, None] * (Ur.T @ B))
        return Z


def _matmat(ops, mats):
    """[X_o @ A_o] for every operator in one pass over the shared source (rows of a block, no accumulation)."""
    src = ops[0].source
    Ys = [np.zeros((op.n_rows, A.shape[1]), dtype=np.float64) for op, A in zip(ops, mats)]
    for g0, g1, Zb in src.blocks():
        for op, A, Y in zip(ops, mats, Ys):
            r0, r1, T = op.block(g0, g1, Zb)
            if T is not None:
                Y[r0:r1] = T @ A
            del T                       # one operator's block at a time
        del Zb                          # the slab is freed before the next read
    return [op.finish_matmat(Y, A) for op, A, Y in zip(ops, mats, Ys)]


def _rmatmat(ops, mats):
    """[X_o^T @ B_o] for every operator in one pass: float64 sums over blocks in block order."""
    src = ops[0].source
    Zs = [np.zeros((op.n_cols, B.shape[1]), dtype=np.float64) for op, B in zip(ops, mats)]
    for g0, g1, Zb in src.blocks():
        for op, B, Z in zip(ops, mats, Zs):
            r0, r1, T = op.block(g0, g1, Zb)
            if T is not None:
                Z += T.T @ B[r0:r1]
            del T
        del Zb
    return [op.finish_rmatmat(Z, B) for op, B, Z in zip(ops, mats, Zs)]


def _qr(Y):
    return np.linalg.qr(Y, mode="reduced")[0]


def _sign_rule(U, V):
    """For each component the entry of U[:, j] with the largest absolute value is made positive (U and V flipped
    together); equal absolute values: the smallest row index decides (argmax returns the first)."""
    for j in range(U.shape[1]):
        i = int(np.argmax(np.abs(U[:, j])))
        if U[i, j] < 0:
            U[:, j] *= -1.0
            V[:, j] *= -1.0
    return U, V


def lockstep_svd(ops, ks, seeds, n_iter=SVD_ITER, oversample=SVD_OVERSAMPLE):
    """krylov_svd of several operators of one source, every pass serving all of them (2.4.5)."""
    if len({id(op.source) for op in ops}) != 1:
        raise ValueError("lockstep_svd: the operators must share one source")
    rs = [max(1, min(int(k) + int(oversample), op.n_rows, op.n_cols)) for op, k in zip(ops, ks)]
    om = [np.random.default_rng(int(s)).standard_normal((op.n_cols, r)) for op, r, s in zip(ops, rs, seeds)]
    # each list entry is replaced by its QR factor in place and every input is freed as soon as its last reader is
    # done, so a step holds its input list, its output list and the QR copies of one operator (2.6 phases S1, S2)
    Q = _matmat(ops, om)
    del om
    _qr_list(Q)
    for _ in range(int(n_iter)):
        P = _rmatmat(ops, Q)
        del Q
        _qr_list(P)
        Q = _matmat(ops, P)
        del P
        _qr_list(Q)
    Bt = _rmatmat(ops, Q)
    res = []
    for i, k in enumerate(ks):
        ub, s, wt = np.linalg.svd(Bt[i], full_matrices=False)
        Bt[i] = None
        k = int(min(k, s.size))
        U = Q[i] @ wt.T[:, :k]
        Q[i] = None
        V = ub[:, :k].copy()
        del ub
        U, V = _sign_rule(U, V)
        res.append((U, s[:k].copy(), V))
    return res


def _qr_list(Ys):
    for i in range(len(Ys)):
        Ys[i] = _qr(Ys[i])


def krylov_svd(op, k, seed, n_iter=SVD_ITER, oversample=SVD_OVERSAMPLE):
    """U, S, V (float64) of the k leading components of the operator: block subspace iteration with QR and a
    Rayleigh-Ritz SVD of X^T Q, sign rule of 2.4.5."""
    return lockstep_svd([op], [k], [seed], n_iter, oversample)[0]


# ----------------------------------------------------------------------------- context (2.2)
class Ctx:
    pass


def _memory_gb(opts):
    v = getattr(opts, "memory_gb", None)
    return float(v) if v else common.memory_gb_default()


def load_context(out, opts) -> Ctx:
    ctx = Ctx()
    ctx.out, ctx.opts = out, opts
    ctx.memory_gb = _memory_gb(opts)
    ctx.dims_opt = int(getattr(opts, "dims", 64) or 64)
    ctx.min_active = int(getattr(opts, "min_active", 10))
    ctx.min_responsive = int(getattr(opts, "min_responsive", 5))
    ctx.refit = bool(getattr(opts, "space_uncorrected", False))
    for k in ("keys_genes", "keys_dds", "keys_lines", "keys_drugs", "core_dds", "DDL", "DDL_u", "z", "z_u", "call",
              "call_u", "lq_up", "lq_dn", "lq_up_u", "lq_dn_u", "line_cpm", "tables_info", "tables_drugs"):
        _require(out, k)
    ctx.kg = pd.read_parquet(_path(out, "keys_genes"))
    ctx.kd = pd.read_parquet(_path(out, "keys_dds"))
    ctx.kl = pd.read_parquet(_path(out, "keys_lines"))
    ctx.kr = pd.read_parquet(_path(out, "keys_drugs"))
    ctx.core_dds = pd.read_parquet(_path(out, "core_dds"), columns=["dd", "n_sig_genes"])
    (G, D, L), ctx.tensor_dtype = _shape(out, "DDL")
    ctx.G, ctx.D, ctx.L, ctx.C = G, D, L, D * L
    ctx.DR = len(ctx.kr)
    ctx.inputs_read = {}
    for k in ("DDL", "DDL_u", "z", "z_u", "lq_up", "lq_dn", "lq_up_u", "lq_dn_u", "call", "call_u", "line_cpm"):
        shp, dt = _shape(out, k)
        ctx.inputs_read[INPUTS[k]] = {"shape": list(shp), "dtype": dt}
    if _shape(out, "z")[0] != (D, G) or _shape(out, "DDL_u")[0] != (G, D, L):
        raise SystemExit(f"embed: DD_z {_shape(out, 'z')[0]} or DDL_z_unscaled does not match DDL_z {(G, D, L)}")
    ctx.rep_g = keys.tie_first(ctx.kg["gene_key_tie_group"].to_numpy())
    # reads of each token in the source (count data of the keys; 2.4.2: a token without reads is never fitted)
    ctx.reads_total = pd.to_numeric(ctx.kg["reads_total"], errors="coerce").fillna(0).to_numpy(np.int64)
    ctx.rep_d = keys.tie_first(ctx.kd["dd_key_tie_group"].to_numpy())
    ctx.rep_l = keys.tie_first(ctx.kl["line_key_tie_group"].to_numpy())
    ctx.half = ctx.kd["half"].to_numpy(np.int8)
    tinfo = common.read_json(_path(out, "tables_info")) or {}
    if tinfo.get("line_z_threshold") is None:
        raise SystemExit(f"embed: {INPUTS['tables_info']} has no line_z_threshold (written by the tables stage)")
    ctx.line_z_tables = float(tinfo["line_z_threshold"])
    ctx.line_z = max(LINE_ACTIVE_Z, ctx.line_z_tables)
    td = pd.read_parquet(_path(out, "tables_drugs"), columns=["drug_rank", "best_dd", "best_dd_n_tied"])
    td = td.sort_values("drug_rank")
    ctx.best_dd = td["best_dd"].to_numpy(np.int64)
    ctx.best_dd_n_tied = td["best_dd_n_tied"].to_numpy(np.int64)
    nb = -(-G // GENE_BLOCK)
    ctx.n_blocks = nb
    ctx.bpr = {}
    return ctx


# ----------------------------------------------------------------------------- memory model (2.6)
def _block_bytes(dims, phase):
    """Bytes per block of a read (they scale with the blocks per read): the float32 slab of the tensor rows, twice
    while it is read (the mapped pages and the copy), three slabs in pass P (DDL_z held while DDL_z_unscaled is
    read)."""
    C = int(dims.D) * int(dims.L)
    if phase == "A":
        return GENE_BLOCK * C * 11
    if phase in ("B", "S1", "S2"):
        return 2 * GENE_BLOCK * C * 4
    if phase == "P":
        return 3 * GENE_BLOCK * C * 4
    return int(dims.D) * GENE_BLOCK * 26


def _work_bytes(dims, phase):
    """One block's float64 work (it does not scale with the blocks per read), measured with the code's own copies:
    B the clipped block and one space's column copy (16 bytes per cell); S1, S2 one operator's float32 cell copy
    and its float64 block (12); P the clipped block turned into t_full in place and one copy taken from it (16),
    plus the ROWS_PER_SUM-row temporary of the squared sums."""
    C = int(dims.D) * int(dims.L)
    if phase == "B":
        return GENE_BLOCK * C * 16
    if phase in ("S1", "S2"):
        return GENE_BLOCK * C * 12
    if phase == "P":
        return GENE_BLOCK * C * 16 + ROWS_PER_SUM * C * 8
    return 0


def _r(opts):
    return int(getattr(opts, "dims", 64) or 64) + SVD_OVERSAMPLE


def _krylov(G, cols, r, blk):
    """The largest step of lockstep_svd (2.4.5) over operators with column counts `cols`, n_rows bounded by G, r
    columns: a pass over the blocks (the Q list, the X^T Q accumulators, the product T^T B of one operator and the
    copy of the transposed block that BLAS makes for it, one block), the QR of the Q list (3 copies of one operator's
    n x r) or of the P list (3 copies of c x r), or the Rayleigh-Ritz SVD (the Q and X^T Q lists and 3 c x r copies
    of one operator). The BLAS copy was measured: 51 MB for a 128 x 56,600 float64 block (r 30 or 84), 30 MB at
    28,300 columns."""
    m, sc, cm = len(cols), sum(cols), max(cols)
    steps = {"pass": {"q": m * G * r * 8, "z": sc * r * 8, "product": cm * r * 8 + GENE_BLOCK * cm * 8,
                      "block": blk},
             "qr": {"q": m * G * r * 8, "qr_copies": 3 * G * r * 8},
             "qr_p": {"z": sc * r * 8, "qr_copies": 3 * cm * r * 8},
             "rayleigh_ritz": {"q": m * G * r * 8, "z": sc * r * 8, "svd_copies": 3 * cm * r * 8}}
    step = max(steps, key=lambda x: sum(steps[x].values()))
    return {f"{k} ({step})": v for k, v in steps[step].items()}


def _holds(phase, dims, opts=None):
    """GB held at the peak of a phase with one block per read (2.6). The S and P items are those of the code after
    the review (blocks transformed in place, the Krylov lists replaced entry by entry); measured at the real C = D x L
    with k 64 (benchmarks of lockstep_svd and projection_pass on synthetic tensors: plan/deliveries/space.md 8)."""
    G, D, L = int(dims.G), int(dims.D), int(dims.L)
    C = D * L
    k = int(getattr(opts, "dims", 64) or 64) if opts is not None else 64
    r, rb = k + SVD_OVERSAMPLE, BROAD_EXAMINED + SVD_OVERSAMPLE
    gb = 1e-9
    h = {"runtime": RUNTIME_GB, "context": G * CONTEXT_BYTES_PER_TOKEN * gb}
    slab = GENE_BLOCK * C * 4
    if phase == "A":
        h.update({"hit": G * D * gb, "line_hits_n_finite": (D * L * 8 + C * 8 + G * 12) * gb,
                  "block": _block_bytes(dims, "A") * gb})
    elif phase == "B":
        h.update({"mu_sc": G * 3 * 3 * 8 * gb, "block": max(2 * slab, slab + _work_bytes(dims, "B")) * gb})
    elif phase == "S1":
        blk = max(2 * slab, slab + _work_bytes(dims, "S1"))
        h.update({"mu_sc": G * 9 * 8 * gb})
        h.update({x: v * gb for x, v in _krylov(G, [C, C // 2, C - C // 2], rb, blk).items()})
    elif phase == "S2":
        blk = max(2 * slab, slab + _work_bytes(dims, "S2"))
        h.update({"mu_sc": G * 9 * 8 * gb, "broad": (3 * G + 2 * C) * BROAD_EXAMINED * 8 * gb})
        h.update({x: v * gb for x, v in _krylov(G, [C, C, C // 2, C - C // 2], r, blk).items()})
    elif phase == "P":
        # held through the pass: V and U of the four spaces and the broad SVDs, the gene outputs (4 spaces, the
        # unscaled twin, the broad loadings), the context accumulators; then the larger of one block (two slabs
        # and the block's work) and the end of the pass (one G x k representative copy and one accumulator's
        # C x k quotient and copy)
        blk = max(3 * slab, 2 * slab + _work_bytes(dims, "P"))
        end = G * k * 8 + 2 * C * k * 8
        h.update({"mu_sc": G * 9 * 8 * gb, "v": C * (4 * k + 10) * 8 * gb, "u": G * (4 * k + 30) * 8 * gb,
                  "gene_outputs": G * (5 * k + 10 + 2) * 8 * gb, "context_acc": (3 * k + 30) * C * 8 * gb})
        h.update({"block": blk * gb} if blk >= end else {"end_copies": end * gb})
    elif phase == "M":
        h.update({"gram": 4 * D * D * 8 * gb, "shared": 2 * D * D * 8 * gb, "contexts": 2 * D * L * k * 8 * gb,
                  "dd_slices": D * GENE_BLOCK * 26 * gb, "row_group": SIM_ROW_GROUP_DD * D * 80 * gb,
                  "gene_outputs": G * (5 * k + BROAD_EXAMINED) * 8 * gb, "u": 4 * G * k * 8 * gb})
    return h


def _bpr(ctx, phase, fixed_gb):
    n = common.chunk_size(ctx.memory_gb, _block_bytes(ctx.dims, phase), ctx.n_blocks, fixed_gb=fixed_gb)
    ctx.bpr[phase] = int(n)
    return int(n)


def _fixed(ctx, phase):
    """Everything of the phase but the slabs, which scale with the blocks per read (_block_bytes per block)."""
    h = _holds(phase, ctx.dims, ctx.opts)
    return sum(v for k, v in h.items() if not k.startswith("block")) + _work_bytes(ctx.dims, phase) * 1e-9


# ----------------------------------------------------------------------------- pass A and the fit set (2.4.1-2.4.2)
def phase_a(ctx):
    G, D, L, C = ctx.G, ctx.D, ctx.L, ctx.C
    src = TensorSource(ctx.out, "DDL", G, C, _bpr(ctx, "A", _fixed(ctx, "A")))
    hit = np.zeros((G, D), dtype=np.uint8)
    n_dd_lr = np.zeros(G, dtype=np.int32)
    line_hits = np.zeros((D, L), dtype=np.int64)
    n_finite = np.zeros(C, dtype=np.int64)
    n_fin_tok = np.zeros(G, dtype=np.int32)
    lr_g, lr_d = [], []
    for g0, g1, Zb in src.blocks():
        Z = Zb.reshape(g1 - g0, D, L)
        with np.errstate(invalid="ignore"):
            A = np.abs(Z)
            hit[g0:g1] = np.minimum((A >= HIT_Z).sum(axis=2), 255).astype(np.uint8)
            lr = (A >= ctx.line_z).sum(axis=2) >= LINE_RESP_MIN_LINES
            line_hits += (A >= LINE_ACTIVE_Z).sum(axis=0)
        n_dd_lr[g0:g1] = lr.sum(axis=1)
        gi, di = np.nonzero(lr)
        lr_g.append((gi + g0).astype(np.int32))
        lr_d.append(di.astype(np.int32))
        fin = np.isfinite(Zb)
        n_finite += fin.sum(axis=0)
        n_fin_tok[g0:g1] = fin.sum(axis=1)
    ctx.hit, ctx.n_dd_lr, ctx.line_hits, ctx.n_finite, ctx.n_fin_tok = hit, n_dd_lr, line_hits, n_finite, n_fin_tok
    ctx.lr_g = np.concatenate(lr_g) if lr_g else np.zeros(0, np.int32)
    ctx.lr_d = np.concatenate(lr_d) if lr_d else np.zeros(0, np.int32)
    n_sig = np.zeros(G, dtype=np.int32)
    n_sig_u = np.zeros(G, dtype=np.int32)
    for c0 in range(0, G, DD_COLS_PER_READ * 8):
        c1 = min(G, c0 + DD_COLS_PER_READ * 8)
        n_sig[c0:c1] = (_cols(ctx.out, "call", c0, c1, np.int8) != 0).sum(axis=0)
        n_sig_u[c0:c1] = (_cols(ctx.out, "call_u", c0, c1, np.int8) != 0).sum(axis=0)
    ctx.n_sig, ctx.n_sig_u = n_sig, n_sig_u
    ctx.reads = {"A": src.n_reads}


def fit_set(ctx):
    G, D, L = ctx.G, ctx.D, ctx.L
    nsg = ctx.core_dds.sort_values("dd")["n_sig_genes"].to_numpy(np.int64)
    ctx.nsg = nsg
    ctx.rule_pooled = nsg >= ctx.min_active
    ctx.n_lines_active = (ctx.line_hits >= ctx.min_active).sum(axis=1).astype(np.int16)
    ctx.rule_lines = ctx.n_lines_active >= LINE_ACTIVE_MIN_LINES
    fit_dd = ctx.rule_pooled | ctx.rule_lines
    ctx.fit_set_rule = "rule"
    if int(fit_dd.sum()) < FIT_MIN_DD:
        fit_dd = np.ones(D, dtype=bool)
        ctx.fit_set_rule = "all_dd"
    ctx.fit_dd = fit_dd
    ctx.n_resp = ctx.hit[:, fit_dd].sum(axis=1, dtype=np.int64)
    ctx.line_resp = ctx.n_dd_lr > 0
    hit_rule = (ctx.n_resp >= ctx.min_responsive) & ((ctx.n_sig > 0) | ctx.line_resp)
    # 2.4.2 "zero-read tokens never pass": core writes the z of a token without reads as computed from the
    # pseudocount (finite), so the rule reads the token's read count; such a token is still projected (2.4.7)
    has_reads = ctx.reads_total > 0
    ctx.n_zero_reads = int((~has_reads).sum())
    ctx.n_zero_reads_hit_rule = int((hit_rule & ~has_reads).sum())
    ctx.in_fit = hit_rule & has_reads
    del ctx.hit
    ctx.ctx_min = max(CTX_MIN_FINITE, int(math.ceil(CTX_MIN_FINITE_FRAC * G)))
    ctx.dd_of_j = np.repeat(np.arange(D, dtype=np.int64), L)
    ctx.line_of_j = np.tile(np.arange(L, dtype=np.int64), D)
    ctx.in_fit_ctx = fit_dd[ctx.dd_of_j] & (ctx.n_finite >= ctx.ctx_min)
    ctx.fit_cols = np.flatnonzero(ctx.in_fit).astype(np.int64)
    ctx.J = {"full": np.flatnonzero(ctx.in_fit_ctx)}
    for h in (0, 1):
        ctx.J[f"h{h}"] = np.flatnonzero(ctx.in_fit_ctx & (ctx.half[ctx.dd_of_j] == h))
    nr, nc = int(ctx.fit_cols.size), int(ctx.J["full"].size)
    if nr < FIT_MIN_ROWS or nc < FIT_MIN_ROWS:
        raise SystemExit(f"embed: {nr} fit tokens and {nc} fit contexts; both must be at least FIT_MIN_ROWS "
                         f"({FIT_MIN_ROWS}) (--min-active {ctx.min_active}, --min-responsive {ctx.min_responsive})")
    # contexts: the context of the tie representatives of its drug-dose and line (1.3)
    rep_j = ctx.rep_d[ctx.dd_of_j] * L + ctx.rep_l[ctx.line_of_j]
    tied = (ctx.kd["dd_key_tie_group"].to_numpy()[ctx.dd_of_j] >= 0) | \
        (ctx.kl["line_key_tie_group"].to_numpy()[ctx.line_of_j] >= 0)
    ctx.rep_j = rep_j
    ctx.context_tie_group = np.where(tied, rep_j, -1).astype(np.int32)
    log(f"embed: fit set {nr:,} of {G:,} tokens, {int(fit_dd.sum()):,} of {D:,} drug-doses ({ctx.fit_set_rule}), "
        f"{nc:,} of {ctx.C:,} contexts; line_z {ctx.line_z:g}")


# ----------------------------------------------------------------------------- pass B: standardised rows (2.4.3)
def row_stats(ctx, key, names):
    """mu and sd (G, float64) of every token over the fit contexts of each space in `names` (one read)."""
    G, C = ctx.G, ctx.C
    src = TensorSource(ctx.out, key, G, C, _bpr(ctx, "B", _fixed(ctx, "B")))
    mu = {s: np.zeros(G) for s in names}
    sd = {s: np.zeros(G) for s in names}
    for g0, g1, Zb in src.blocks():
        x = _clip64(Zb)
        del Zb
        for s in names:
            J = ctx.J[s]
            if not J.size:
                continue
            xs = x[:, J]
            m = xs.mean(axis=1)
            mu[s][g0:g1] = m
            xs -= m[:, None]                # in place: the values of (xs - m) ** 2
            xs *= xs
            sd[s][g0:g1] = np.sqrt(xs.mean(axis=1))
            del xs
        del x
    for s in names:                     # identical-data tokens carry their representative's values (1.3)
        mu[s] = mu[s][ctx.rep_g]
        sd[s] = sd[s][ctx.rep_g]
    ctx.reads[f"B_{key}"] = src.n_reads
    res = {}
    for s in names:
        pos = sd[s][ctx.in_fit]
        pos = pos[pos > 0]
        floor = float(np.median(pos)) if pos.size else 1.0
        sc = np.maximum(sd[s], floor)
        ncol = int(ctx.J[s].size)
        ss = float(np.sum(ncol * (sd[s][ctx.in_fit] / sc[ctx.in_fit]) ** 2))
        res[s] = {"mu": mu[s], "sd": sd[s], "sc": sc, "floor": floor, "total_ss": ss}
    return res


# ----------------------------------------------------------------------------- S1, S2: the SVDs (2.4.4-2.4.6)
def _k_of(n_rows, n_cols, k):
    return int(max(0, min(int(k), int(n_rows) - 1, int(n_cols) - 1)))


def broad_step(ctx, key, stats, names, id_of):
    """The broad-component SVD of each space in lockstep and the removal rule (2.4.4)."""
    src = TensorSource(ctx.out, key, ctx.G, ctx.C, _bpr(ctx, "S1", _fixed(ctx, "S1")))
    ops, ks, seeds, use = [], [], [], []
    nr = int(ctx.fit_cols.size)
    for s in names:
        nc = int(ctx.J[s].size)
        kb = _k_of(nr, nc, BROAD_EXAMINED)
        if kb < 1:
            continue
        ops.append(BlockOperator(src, ctx.fit_cols, ctx.J[s], stats[s]["mu"], stats[s]["sc"]))
        ks.append(kb)
        seeds.append(keys.label_free_seed("embed.svd", nr, nc, kb, id_of[s]))
        use.append(s)
    out = {}
    res = lockstep_svd(ops, ks, seeds) if ops else []
    need = max(BROAD_MIN, int(math.ceil(BROAD_FRAC * nr)))
    for s in names:
        nc = int(ctx.J[s].size)
        if s not in use:
            out[s] = {"U": np.zeros((nr, 0)), "S": np.zeros(0), "V": np.zeros((nc, 0)), "removed": np.zeros(0, bool),
                      "n_following": np.zeros(0, np.int64), "need": need, "variance_pct": np.zeros(0),
                      "n_rows": nr, "n_cols": nc}
            continue
        U, S, V = res[use.index(s)]
        st = stats[s]
        fc = ctx.fit_cols
        norms = np.sqrt(nc) * st["sd"][fc] / st["sc"][fc]
        norms = np.where(norms == 0, 1.0, norms)
        r = U * S[None, :] / norms[:, None]
        nf = (np.abs(r) >= BROAD_R).sum(axis=0).astype(np.int64)
        removed = (np.arange(S.size) < BROAD_MAXPC) & (nf >= need)
        with np.errstate(invalid="ignore", divide="ignore"):
            vp = 100.0 * S ** 2 / st["total_ss"]
        out[s] = {"U": U, "S": S, "V": V, "removed": removed, "n_following": nf, "need": need, "variance_pct": vp,
                  "n_rows": nr, "n_cols": nc}
    ctx.reads[f"S1_{key}"] = src.n_reads
    return out


def main_step(ctx, key, stats, broad, specs):
    """The main SVDs in lockstep: specs = [(name, space, remove broad?, space_id)] (2.4.6)."""
    src = TensorSource(ctx.out, key, ctx.G, ctx.C, _bpr(ctx, "S2", _fixed(ctx, "S2")))
    nr = int(ctx.fit_cols.size)
    ops, ks, seeds, use = [], [], [], []
    for name, s, rem, sid in specs:
        nc = int(ctx.J[s].size)
        k = _k_of(nr, nc, ctx.dims_opt)
        if k < 1:
            continue
        removal = None
        b = broad[s]
        if rem and b["removed"].any():
            m = b["removed"]
            removal = (b["U"][:, m], b["S"][m], b["V"][:, m])
        ops.append(BlockOperator(src, ctx.fit_cols, ctx.J[s], stats[s]["mu"], stats[s]["sc"], removal))
        ks.append(k)
        seeds.append(keys.label_free_seed("embed.svd", nr, nc, k, sid))
        use.append(name)
    res = lockstep_svd(ops, ks, seeds) if ops else []
    out = {}
    for name, s, rem, sid in specs:
        nc = int(ctx.J[s].size)
        if name not in use:
            out[name] = {"U": np.zeros((nr, 0)), "S": np.zeros(0), "V": np.zeros((nc, 0)), "space": s,
                         "variance_captured_pct": None}
            continue
        U, S, V = res[use.index(name)]
        b = broad[s]
        remaining = stats[s]["total_ss"] - (float(np.sum(b["S"][b["removed"]] ** 2)) if rem else 0.0)
        vc = float(100.0 * np.sum(S ** 2) / remaining) if remaining > 0 else None
        out[name] = {"U": U, "S": S, "V": V, "space": s, "variance_captured_pct": vc}
    ctx.reads[f"S2_{key}"] = src.n_reads
    return out


# ----------------------------------------------------------------------------- pass P: projections (2.4.7)
def projection_pass(ctx, stats, broad, sp, key="DDL", key_u="DDL_u", names=("full", "with_broad", "h0", "h1")):
    """Gene vectors of every token in each space of `sp`, the context accumulators of full and with_broad (and their
    unscaled twin through the corrected map), the broad loadings of every token and context (2.4.7)."""
    G, C = ctx.G, ctx.C
    bpr = _bpr(ctx, "P", _fixed(ctx, "P"))
    src = TensorSource(ctx.out, key, G, C, bpr)
    srcu = TensorSource(ctx.out, key_u, G, C, bpr) if key_u else None
    fc = ctx.fit_cols
    full = stats["full"]
    Jf = ctx.J["full"]
    kf = sp["full"]["S"].size
    gv = {n: np.zeros((G, sp[n]["S"].size)) for n in names if n in sp}
    gvu = np.zeros((G, kf)) if srcu else None
    bf = broad.get("full")
    kb = bf["S"].size if bf else 0
    bgl = np.zeros((G, kb))
    rem_V = bf["V"][:, bf["removed"]] if bf and bf["removed"].any() else np.zeros((Jf.size, 0))
    tss = np.zeros(G)
    rss = np.zeros(G)
    acc = {n: np.zeros((sp[n]["S"].size, C)) for n in ("full", "with_broad") if n in names and n in sp}
    accu = np.zeros((kf, C)) if srcu else None
    accb = {s: np.zeros((broad[s]["S"].size, C)) for s in broad}
    blocks_u = srcu.blocks() if srcu else None
    for g0, g1, Zb in src.blocks():
        Zu = next(blocks_u)[2] if blocks_u is not None else None
        r0, r1 = np.searchsorted(fc, [g0, g1])
        loc = fc[r0:r1] - g0
        all_rows = loc.size == g1 - g0            # every token of the block is a fit token: loc is 0..g1-g0-1
        # one float64 array of the clipped block; the half spaces read it first, then it becomes t_full in place
        X = _clip64(Zb)
        del Zb
        for n in gv:
            s = sp[n]["space"]
            if s != "full":
                st = stats[s]
                gv[n][g0:g1] = _standardise_(X[:, ctx.J[s]], st["mu"][g0:g1], st["sc"][g0:g1]) @ sp[n]["V"]
        if r1 > r0:
            for s in accb:
                if s != "full":
                    st = stats[s]
                    accb[s] += broad[s]["U"][r0:r1].T @ _standardise_(X[loc], st["mu"][fc[r0:r1]],
                                                                       st["sc"][fc[r0:r1]])
        Tf = _standardise_(X, full["mu"][g0:g1], full["sc"][g0:g1])
        del X
        TfJ = Tf[:, Jf]
        for n in gv:
            if sp[n]["space"] == "full":
                gv[n][g0:g1] = TfJ @ sp[n]["V"]
        if kb:
            bgl[g0:g1] = TfJ @ bf["V"]
        for q0 in range(0, TfJ.shape[0], ROWS_PER_SUM):        # row sums: the same per row in any row step
            tss[g0 + q0:g0 + q0 + ROWS_PER_SUM] = np.sum(TfJ[q0:q0 + ROWS_PER_SUM] ** 2, axis=1)
        rss[g0:g1] = np.sum((TfJ @ rem_V) ** 2, axis=1)
        del TfJ
        if r1 > r0:
            Tfit = Tf if all_rows else Tf[loc]
            for n in acc:
                acc[n] += sp[n]["U"][r0:r1].T @ Tfit
            if "full" in accb:
                accb["full"] += broad["full"]["U"][r0:r1].T @ Tfit
            del Tfit
        del Tf
        if Zu is not None:
            Tu = _standardise_(_clip64(Zu), full["mu"][g0:g1], full["sc"][g0:g1])
            del Zu
            gvu[g0:g1] = Tu[:, Jf] @ sp["full"]["V"]
            if r1 > r0:
                accu += sp["full"]["U"][r0:r1].T @ (Tu if all_rows else Tu[loc])
            del Tu
    ctx.reads[f"P_{key}"] = src.n_reads
    rg = ctx.rep_g
    # the tie-representative copies replace their source one array at a time (one G x k copy held at once)
    for n in list(gv):
        gv[n] = gv[n][rg]
    res = {"gv": gv, "gvu": gvu[rg] if gvu is not None else None}
    del gvu
    res["bgl"] = bgl[rg]
    del bgl
    with np.errstate(invalid="ignore", divide="ignore"):
        den = tss - rss
        res["represented_fraction"] = np.where(den > 0, np.sum(res["gv"]["full"] ** 2, axis=1) / np.where(
            den > 0, den, 1.0), np.nan)[rg]
        res["cvec"] = {}
        for n in list(acc):
            res["cvec"][n] = (acc.pop(n) / sp[n]["S"][:, None]).T[ctx.rep_j]
        res["cvec_u"] = (accu / sp["full"]["S"][:, None]).T[ctx.rep_j] if accu is not None else None
        del accu
        res["bcl"] = {}
        for s in list(accb):
            res["bcl"][s] = (accb.pop(s) / broad[s]["S"][:, None]).T[ctx.rep_j]
    return res


def svd_residuals(ctx, sp, broad, gv):
    """Per space and component j the residual |X'_o v_j - S_j u_j| / S_j over the fit tokens (2.4.5: 0 for an exact
    SVD; the Krylov accuracy of the component): X_o v_j is the fit tokens' column j of the gene vectors (t_o(x_g) @
    V_o, pass P) minus the removed broad part U_r S_r (V_r^T v_j) in the spaces fitted after the removal."""
    fc = ctx.fit_cols
    res = {}
    for n, o in sp.items():
        U, S, V = o["U"], o["S"], o["V"]
        if not S.size:
            res[n] = np.zeros(0)
            continue
        XV = gv[n][fc]
        b = broad.get(o["space"])
        if n != "with_broad" and b is not None and b["removed"].any():
            m = b["removed"]
            XV = XV - b["U"][:, m] @ (b["S"][m][:, None] * (b["V"][:, m].T @ V))
        R = XV - U * S[None, :]
        with np.errstate(invalid="ignore", divide="ignore"):
            res[n] = np.where(S > 0, np.sqrt(np.sum(R ** 2, axis=0)) / np.where(S > 0, S, 1.0), np.nan)
    return res


def unit_rows(V):
    """Rows divided by their norm (float64); NaN rows where the norm is 0."""
    n = np.sqrt(np.sum(V ** 2, axis=1))
    with np.errstate(invalid="ignore", divide="ignore"):
        U = V / n[:, None]
    U[n == 0] = np.nan
    return U, n


# ----------------------------------------------------------------------------- phase M (2.4.8, 2.4.9)
def _sig(z, lq_up, lq_dn):
    """Signatures of a column block: keep rule and every token, clipped to +-SIM_CLIP, NaN -> 0 (2.4.9)."""
    lc = math.log10(atlas_core.Q_CUT)
    with np.errstate(invalid="ignore"):
        keep = (np.abs(z) >= SIM_KEEP_Z) | (lq_up < lc) | (lq_dn < lc)
    s_all = np.clip(np.nan_to_num(z.astype(np.float64), nan=0.0, posinf=SIM_CLIP, neginf=-SIM_CLIP),
                    -SIM_CLIP, SIM_CLIP)
    return np.where(keep, s_all, 0.0), s_all


def _cos_from_gram(M):
    d = np.sqrt(np.diag(M))
    with np.errstate(invalid="ignore", divide="ignore"):
        c = M / np.outer(d, d)
    c[(d == 0)[:, None] | (d == 0)[None, :]] = np.nan
    return c


def phase_m(ctx, stats, sp, refit=None):
    """Drug-dose projections (corrected, unscaled twin, with_broad; refit twin), line baseline vectors, the Gram
    matrices of the signatures and the shared calls, by column blocks of the D x G arrays."""
    G, D, L = ctx.G, ctx.D, ctx.L
    fc = ctx.fit_cols
    full = stats["full"]
    kf = sp["full"]["S"].size
    acc = {"dv": np.zeros((D, kf)), "dvu": np.zeros((D, kf)), "dvw": np.zeros((D, sp["with_broad"]["S"].size)),
           "lb": np.zeros((L, kf))}
    if refit is not None:
        acc["dvr"] = np.zeros((D, refit["sp"]["full"]["S"].size))
    gram = {x: np.zeros((D, D)) for x in ("keep", "all", "keep_u", "all_u")}
    shared = {"n": np.zeros((D, D)), "n_u": np.zeros((D, D))}
    step = DD_COLS_PER_READ
    for c0 in range(0, G, step):
        c1 = min(G, c0 + step)
        z = _cols(ctx.out, "z", c0, c1)
        zu = _cols(ctx.out, "z_u", c0, c1)
        sk, sa = _sig(z, _cols(ctx.out, "lq_up", c0, c1), _cols(ctx.out, "lq_dn", c0, c1))
        sku, sau = _sig(zu, _cols(ctx.out, "lq_up_u", c0, c1), _cols(ctx.out, "lq_dn_u", c0, c1))
        for x, s in (("keep", sk), ("all", sa), ("keep_u", sku), ("all_u", sau)):
            gram[x] += s @ s.T
        for nm, kk in (("n", "call"), ("n_u", "call_u")):
            call = _cols(ctx.out, kk, c0, c1, np.int8)
            up = (call > 0).astype(np.float64)
            dn = (call < 0).astype(np.float64)
            shared[nm] += up @ up.T + dn @ dn.T
        r0, r1 = np.searchsorted(fc, [c0, c1])
        if r1 > r0:
            cols = fc[r0:r1]
            loc = cols - c0
            mu, sc = full["mu"][cols], full["sc"][cols]
            T = (_clip(z[:, loc]) - mu[None, :]) / sc[None, :]
            Tu = (_clip(zu[:, loc]) - mu[None, :]) / sc[None, :]
            acc["dv"] += T @ sp["full"]["U"][r0:r1]
            acc["dvw"] += T @ sp["with_broad"]["U"][r0:r1]
            acc["dvu"] += Tu @ sp["full"]["U"][r0:r1]
            cpm = np.nan_to_num(_cols(ctx.out, "line_cpm", c0, c1)[:, loc].astype(np.float64), nan=0.0)
            y = np.log2(cpm + 1.0)
            yb = y - np.median(y, axis=0)[None, :]
            acc["lb"] += (yb / sc[None, :]) @ sp["full"]["U"][r0:r1]
            if refit is not None:
                rs = refit["stats"]["full"]
                Tr = (_clip(zu[:, loc]) - rs["mu"][cols][None, :]) / rs["sc"][cols][None, :]
                acc["dvr"] += Tr @ refit["sp"]["full"]["U"][r0:r1]
    rd, rl = ctx.rep_d, ctx.rep_l
    S, Sw = sp["full"]["S"], sp["with_broad"]["S"]
    res = {"dvec": (acc["dv"] / S)[rd], "dvec_u": (acc["dvu"] / S)[rd], "dvec_wb": (acc["dvw"] / Sw)[rd],
           "lb": (acc["lb"] / S)[rl]}
    if refit is not None:
        res["dvec_refit"] = (acc["dvr"] / refit["sp"]["full"]["S"])[rd]
    ix = np.ix_(rd, rd)
    res["cos"] = {x: _cos_from_gram(M)[ix] for x, M in gram.items()}
    res["sig_norm_keep"] = np.sqrt(np.diag(gram["keep"]))[rd]
    res["n_shared"] = np.rint(shared["n"]).astype(np.int64)[ix].astype(np.int32)
    res["n_shared_u"] = np.rint(shared["n_u"]).astype(np.int64)[ix].astype(np.int32)
    return res


def line_sensitivity(ctx, cvec):
    """sens (L x k) and fit contexts per line (2.4.8)."""
    D, L = ctx.D, ctx.L
    k = cvec.shape[1]
    fit = ctx.in_fit_ctx.reshape(D, L)
    cv = cvec.reshape(D, L, k)
    nf_d = fit.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        ref = np.where(nf_d[:, None] > 0, np.einsum("dl,dlk->dk", fit.astype(np.float64), np.nan_to_num(cv)) /
                       np.maximum(nf_d, 1)[:, None], np.nan)
        num = np.einsum("dl,dlk,dk->lk", fit.astype(np.float64), np.nan_to_num(cv), np.nan_to_num(ref))
        den = np.einsum("dl,dk->lk", fit.astype(np.float64), np.nan_to_num(ref) ** 2)
        sens = np.where(den > 0, num / np.where(den > 0, den, 1.0), np.nan)
    nfl = fit.sum(axis=0)
    sens[nfl == 0] = np.nan
    return sens[ctx.rep_l], nfl.astype(np.int16)


def rank_desc(v):
    """int32 ranks (1 = largest) of a vector, NaN last, ties by index (keys.sort_with_ties)."""
    order, _tg, _ts = keys.sort_with_ties([np.asarray(v, dtype=np.float64)], [True])
    r = np.empty(order.size, dtype=np.int32)
    r[order] = np.arange(1, order.size + 1, dtype=np.int32)
    return r


def _order(v, descending):
    return keys.sort_with_ties([np.asarray(v, dtype=np.float64)], [descending])[0]


# ----------------------------------------------------------------------------- flag pass (2.4.11; section 5)
def _flag_present(out, fid):
    return os.path.exists(os.path.join(out, *flags.flag_folder(fid).split("/"), f"{fid}.npy"))


DD_FLAG_STAGES = ("effects", "tables")


def flag_genes(out: str, values: dict) -> dict:
    """FLAG_FUNCTION of gene_space_row_zero and gene_calls_only_at_flagged_dd (30-space 5): written with flags.write
    after the numeric outputs; returns the tallies the flag-role units copy. values: vector_norm, n_finite_contexts,
    n_sig, lr_g, lr_d (the (token, drug-dose) pairs of line evidence), G, D."""
    G, D = int(values["G"]), int(values["D"])
    vn = np.asarray(values["vector_norm"])
    flags.write(out, "gene_space_row_zero", vn == 0,
                fields={"n_finite_contexts": np.asarray(values["n_finite_contexts"]).astype(np.int32)})
    dd_any = np.zeros(D, dtype=bool)
    for st in DD_FLAG_STAGES:
        for fid in flags.ids(stage=st, level=("dd",)):
            if _flag_present(out, fid):
                dd_any |= np.asarray(flags.read_mask(out, fid), dtype=bool).reshape(-1)
    dg = np.zeros((D, G), dtype=bool)
    for st in DD_FLAG_STAGES:
        for fid in flags.ids(stage=st, level=("dd", "gene")):
            if _flag_present(out, fid):
                dg |= np.asarray(flags.read_mask(out, fid), dtype=bool)
    dg |= dd_any[:, None]
    n_sig_fl = np.zeros(G, dtype=np.int32)
    for c0 in range(0, G, DD_COLS_PER_READ * 8):
        c1 = min(G, c0 + DD_COLS_PER_READ * 8)
        call = _cols(out, "call", c0, c1, np.int8)
        n_sig_fl[c0:c1] = ((call != 0) & dg[:, c0:c1]).sum(axis=0)
    lr_g, lr_d = np.asarray(values["lr_g"], np.int64), np.asarray(values["lr_d"], np.int64)
    n_le = np.bincount(lr_g, minlength=G).astype(np.int32)
    n_le_fl = np.bincount(lr_g[dg[lr_d, lr_g]], minlength=G).astype(np.int32)
    n_le_unfl_dd = np.bincount(lr_g[~dd_any[lr_d]], minlength=G).astype(np.int32)
    n_sig = np.asarray(values["n_sig"]).astype(np.int32)
    computed = ((n_sig + n_le) > 0) & (n_sig_fl == n_sig) & (n_le_fl == n_le)
    flags.write(out, "gene_calls_only_at_flagged_dd", computed,
                fields={"n_sig_drugdoses": n_sig, "n_sig_dd_flagged": n_sig_fl, "n_dd_line_evidence": n_le,
                        "n_line_dd_flagged": n_le_fl})
    return {"n_sig_dd_flagged": n_sig_fl, "line_evidence_unflagged_dd": n_le_unfl_dd > 0}


def _flag_units(ctx, fv):
    """The flag-role units of the embed tables (2.5): flag_ids of genes (embed gene flags and core's
    no_reads_in_source), of drug-doses and drugs (effects and tables dd flags), the legacy units."""
    out = ctx.out
    gene_masks = {}
    for fid in flags.ids(stage="embed", level=("gene",)) + ["no_reads_in_source"]:
        if _flag_present(out, fid):
            gene_masks[fid] = np.asarray(flags.read_mask(out, fid), dtype=bool).reshape(-1)
    u = {"gene_flag_ids": flags.ids_column(gene_masks) if gene_masks else np.full(ctx.G, "", dtype=object)}
    u["evidence_flagged_only"] = gene_masks.get("gene_calls_only_at_flagged_dd", np.zeros(ctx.G, bool))
    u["n_sig_dd_flagged"] = fv["n_sig_dd_flagged"]
    u["line_evidence_clean"] = fv["line_evidence_unflagged_dd"]
    dd_masks = {}
    for st in DD_FLAG_STAGES:
        for fid in flags.ids(stage=st, level=("dd",)):
            if _flag_present(out, fid):
                dd_masks[fid] = np.asarray(flags.read_mask(out, fid), dtype=bool).reshape(-1)
    u["dd_flag_ids"] = flags.ids_column(dd_masks) if dd_masks else np.full(ctx.D, "", dtype=object)
    tallies = {}
    for fid in flags.ids(stage="embed"):
        m = gene_masks.get(fid)
        if m is not None:
            tallies[fid] = {"n_set": int(m.sum()), "n_positions": int(m.size)}
    u["tallies"] = tallies
    return u


# ----------------------------------------------------------------------------- writing (2.5)
def _nonfinite(ctx, rel, unit, v):
    v = np.asarray(v)
    if v.dtype.kind != "f":
        return
    rec = {"nan": int(np.isnan(v).sum()), "posinf": int(np.isposinf(v).sum()), "neginf": int(np.isneginf(v).sum())}
    ctx.nonfinite.setdefault(rel, {})[unit] = rec


def _arr_out(ctx, name, v, dtype=np.float32):
    rel = f"{EM}/{name}"
    a = np.ascontiguousarray(np.asarray(v).astype(dtype))
    _nonfinite(ctx, rel, "value", a)
    common.write_array(a, ctx.out, rel)


def _table_out(ctx, name, df):
    rel = f"{EM}/{name}"
    for c in df.columns:
        if df[c].dtype.kind == "f":
            _nonfinite(ctx, rel, c, df[c].to_numpy())
    common.write_table(df, ctx.out, rel)
    ctx.rows[name.rsplit(".", 1)[0]] = int(len(df))


def _labels(ctx):
    kd = ctx.kd.sort_values("dd")
    ctx.dd_drug = kd["drug"].fillna("").astype(str).to_numpy(dtype=object)
    ctx.dd_dose = kd["dose"].fillna("").astype(str).to_numpy(dtype=object)
    ctx.dd_conc = kd["conc"].to_numpy(np.float64)
    ctx.dd_label = np.array([f"{a} {b}".strip() for a, b in zip(ctx.dd_drug, ctx.dd_dose)], dtype=object)
    kg = ctx.kg.sort_values("col")
    ctx.symbol = kg["symbol"].fillna("").astype(str).to_numpy(dtype=object)
    tg = _path(ctx.out, "tables_genes")
    lab = None
    if os.path.exists(tg):
        import pyarrow.parquet as pq
        if "label" in pq.ParquetFile(tg).schema_arrow.names:
            lab = pd.read_parquet(tg, columns=["col", "label"]).sort_values("col")["label"]
    ctx.gene_label = (lab.fillna("").astype(str).to_numpy(dtype=object) if lab is not None and len(lab) == ctx.G
                      else ctx.symbol)
    kl = ctx.kl.sort_values("line")
    ctx.cell_line_id = kl["cell_line_id"].fillna("").astype(str).to_numpy(dtype=object)
    tl_ = _path(ctx.out, "tables_lines")
    cn = None
    if os.path.exists(tl_):
        t = pd.read_parquet(tl_)
        if "cell_name" in t.columns and len(t) == ctx.L:
            cn = t.sort_values("line")["cell_name"].fillna("").astype(str).to_numpy(dtype=object)
    ctx.cell_name = cn if cn is not None else ctx.cell_line_id
    kr = ctx.kr.sort_values("drug_rank")
    ctx.drug_label = kr["drug"].fillna("").astype(str).to_numpy(dtype=object)
    ctx.dd_drug_rank = kd["drug_rank"].to_numpy(np.int32)


def _join(xs):
    return "; ".join(str(x) for x in xs)


def write_tables(ctx, u):
    G, D, L = ctx.G, ctx.D, ctx.L
    p, full = ctx.p, ctx.stats["full"]
    n_sig_fl = u["n_sig_dd_flagged"].astype(np.int32)
    genes = pd.DataFrame({
        "col": np.arange(G, dtype=np.int32), "symbol": ctx.symbol, "in_fit": ctx.in_fit,
        "n_responsive_contexts": ctx.n_resp.astype(np.int64), "n_finite_contexts": ctx.n_fin_tok.astype(np.int32),
        "n_sig_drugdoses": ctx.n_sig, "n_sig_drugdoses_unscaled": ctx.n_sig_u, "line_evidence": ctx.line_resp,
        "n_dd_line_evidence": ctx.n_dd_lr.astype(np.int32), "row_mean": full["mu"].astype(np.float32),
        "row_sd": full["sd"].astype(np.float32), "row_scale": full["sc"].astype(np.float32),
        "vector_norm": ctx.vnorm.astype(np.float32), "vector_norm_unscaled": ctx.vnorm_u.astype(np.float32),
        "vector_norm_with_broad": ctx.vnorm_wb.astype(np.float32),
        "represented_fraction": p["represented_fraction"].astype(np.float32),
        "flag_ids": u["gene_flag_ids"], "n_sig_dd_flagged": n_sig_fl,
        "n_sig_dd_unflagged": (ctx.n_sig - n_sig_fl).astype(np.int32), "label": ctx.gene_label,
        "included": ctx.in_fit, "n_sig_drugdoses_clean": (ctx.n_sig - n_sig_fl).astype(np.int32),
        "line_evidence_clean": np.asarray(u["line_evidence_clean"], dtype=bool),
        "evidence_flagged_only": np.asarray(u["evidence_flagged_only"], dtype=bool),
        "noise_rna": np.zeros(len(ctx.in_fit), dtype=bool)})          # neutral legacy unit (contract 7.2 (a))
    _table_out(ctx, "genes.parquet", genes)
    contexts = pd.DataFrame({
        "j": np.arange(ctx.C, dtype=np.int32), "dd": ctx.dd_of_j.astype(np.int32),
        "line": ctx.line_of_j.astype(np.int16), "context_tie_group": ctx.context_tie_group,
        "in_fit": ctx.in_fit_ctx, "n_finite": ctx.n_finite.astype(np.int32),
        "half": (1 + ctx.half[ctx.dd_of_j]).astype(np.int8), "drug": ctx.dd_drug[ctx.dd_of_j],
        "dose": ctx.dd_dose[ctx.dd_of_j], "cell_line_id": ctx.cell_line_id[ctx.line_of_j],
        "cell_name": ctx.cell_name[ctx.line_of_j]})
    _table_out(ctx, "contexts.parquet", contexts)
    fit = ctx.in_fit_ctx.reshape(D, L)
    ddf = u["dd_flag_ids"]
    dds = pd.DataFrame({
        "dd": np.arange(D, dtype=np.int32), "drug_rank": ctx.dd_drug_rank, "half": (1 + ctx.half).astype(np.int8),
        "n_sig_genes": ctx.nsg.astype(np.int32), "n_lines_active": ctx.n_lines_active,
        "rule_pooled": ctx.rule_pooled, "rule_lines": ctx.rule_lines, "in_fit": ctx.fit_dd,
        "n_fit_contexts": fit.sum(axis=1).astype(np.int16),
        "vector_norm": np.sqrt(np.sum(ctx.m["dvec"] ** 2, axis=1)).astype(np.float32),
        "vector_norm_unscaled": np.sqrt(np.sum(ctx.m["dvec_u"] ** 2, axis=1)).astype(np.float32),
        "signature_norm_keep": ctx.m["sig_norm_keep"].astype(np.float64), "flag_ids": ddf,
        "drug": ctx.dd_drug, "dose": ctx.dd_dose, "conc": ctx.dd_conc,
        "flags": np.array([x.replace(";", "; ") for x in ddf], dtype=object), "active_context": ctx.fit_dd})
    _table_out(ctx, "drugdoses.parquet", dds)
    bd = ctx.best_dd
    ok = (bd >= 0) & (bd < D)
    bdc = np.where(ok, bd, 0)
    drugs = pd.DataFrame({
        "drug_rank": np.arange(ctx.DR, dtype=np.int32), "best_dd": bd.astype(np.int32),
        "best_dd_n_tied": ctx.best_dd_n_tied.astype(np.int8),
        "vector_norm": np.sqrt(np.sum(ctx.drug_vec ** 2, axis=1)).astype(np.float32),
        "flag_ids": np.where(ok, ddf[bdc], ""), "drug": ctx.drug_label, "dose": np.where(ok, ctx.dd_dose[bdc], ""),
        "dd": bd.astype(np.int32), "n_sig_genes": np.where(ok, ctx.nsg[bdc], 0).astype(np.int32),
        "flags": np.where(ok, np.array([x.replace(";", "; ") for x in ddf], dtype=object)[bdc], "")})
    for c in ("flag_ids", "drug", "dose", "flags"):
        drugs[c] = drugs[c].astype(object)
    _table_out(ctx, "drugs.parquet", drugs)
    write_similarity(ctx, ddf)
    sens_norm = np.sqrt(np.sum(ctx.sens ** 2, axis=1))
    lines = pd.DataFrame({
        "line": np.arange(L, dtype=np.int16), "n_fit_contexts": ctx.nfl,
        "n_contexts_finite": (ctx.n_finite.reshape(D, L) > 0).sum(axis=0).astype(np.int16),
        "baseline_norm": np.sqrt(np.sum(ctx.m["lb"] ** 2, axis=1)).astype(np.float32),
        "response_norm": sens_norm.astype(np.float32)})
    _table_out(ctx, "lines.parquet", lines)
    write_components(ctx)
    write_broad(ctx)


def write_similarity(ctx, ddf):
    D = ctx.D
    m = ctx.m
    oflags = np.array([x.replace(";", "; ") for x in ddf], dtype=object)
    tied_dd = ctx.kd.sort_values("dd")["dd_key_tie_group"].to_numpy() >= 0
    w = common.PartWriter(ctx.out, f"{EM}/drug_similarity.parquet", key="dd")
    rows = 0
    with w:
        for d0 in range(0, D, SIM_ROW_GROUP_DD):
            parts = []
            for d in range(d0, min(D, d0 + SIM_ROW_GROUP_DD)):
                others = np.r_[np.arange(d), np.arange(d + 1, D)].astype(np.int64)
                # ranks and ties on the stored float32 values (equal written values are one tie group)
                v = m["cos"]["keep"][d, others].astype(np.float32).astype(np.float64)
                order, tg, _ts = keys.sort_with_ties([v], [True])
                e = others[order]
                base = d * (D - 1)
                rtg = np.where(tg >= 0, tg + base, -1).astype(np.int64)
                if tied_dd[d]:
                    rtg[:] = int(ctx.rep_d[d]) * (D - 1)
                parts.append(pd.DataFrame({
                    "dd": np.full(e.size, d, dtype=np.int32), "other_dd": e.astype(np.int32),
                    "rank": np.arange(1, e.size + 1, dtype=np.int16), "rank_tie_group": rtg.astype(np.int32),
                    "of_n": np.full(e.size, D - 1, dtype=np.int32),
                    "cos_pooled": m["cos"]["keep"][d, e].astype(np.float32),
                    "cos_pooled_unscaled": m["cos"]["keep_u"][d, e].astype(np.float32),
                    "cos_pooled_all": m["cos"]["all"][d, e].astype(np.float32),
                    "cos_pooled_all_unscaled": m["cos"]["all_u"][d, e].astype(np.float32),
                    "cos_contexts": ctx.cos_ctx[d, e].astype(np.float32),
                    "cos_contexts_unscaled": ctx.cos_ctx_u[d, e].astype(np.float32),
                    "n_shared_sig": m["n_shared"][d, e].astype(np.int32),
                    "n_shared_sig_unscaled": m["n_shared_u"][d, e].astype(np.int32),
                    "drug": np.full(e.size, ctx.dd_drug[d], dtype=object),
                    "dose": np.full(e.size, ctx.dd_dose[d], dtype=object),
                    "other_drug": ctx.dd_drug[e], "other_dose": ctx.dd_dose[e], "other_flags": oflags[e]}))
            df = pd.concat(parts, ignore_index=True) if parts else None
            if df is not None and len(df):
                for c in df.columns:
                    if df[c].dtype.kind == "f":
                        _nonfinite_acc(ctx, f"{EM}/drug_similarity.parquet", c, df[c].to_numpy())
                w.write(df)
                rows += len(df)
    ctx.rows["drug_similarity"] = rows


def _nonfinite_acc(ctx, rel, unit, v):
    cur = ctx.nonfinite.setdefault(rel, {}).setdefault(unit, {"nan": 0, "posinf": 0, "neginf": 0})
    cur["nan"] += int(np.isnan(v).sum())
    cur["posinf"] += int(np.isposinf(v).sum())
    cur["neginf"] += int(np.isneginf(v).sum())


def write_components(ctx):
    k = ctx.S.size
    gv = ctx.p["gv"]["full"]
    cols = {"component": np.arange(k, dtype=np.int16), "singular_value": ctx.S.astype(np.float32),
            "svd_residual": np.asarray(ctx.residual["full"], dtype=np.float64)}
    with np.errstate(invalid="ignore", divide="ignore"):
        cols["variance_pct_of_space"] = (100.0 * ctx.S ** 2 / np.sum(ctx.S ** 2)).astype(np.float64)
    cols["n_genes_ranked"] = np.array([int(np.isfinite(gv[:, j]).sum()) for j in range(k)], dtype=np.int32)
    cols["n_dd_ranked"] = np.full(k, ctx.D, dtype=np.int32)
    cols["n_lines_ranked"] = np.array([int(np.isfinite(ctx.sens[:, j]).sum()) for j in range(k)], dtype=np.int32)
    tp, tn, dp, dn, ml = [], [], [], [], []
    dv = ctx.m["dvec"]
    for j in range(k):
        tp.append(_join(ctx.symbol[_order(gv[:, j], True)[:COMPONENT_TOP_GENES]]))
        tn.append(_join(ctx.symbol[_order(gv[:, j], False)[:COMPONENT_TOP_GENES]]))
        dp.append(_join(ctx.dd_label[_order(dv[:, j], True)[:COMPONENT_TOP_DD]]))
        dn.append(_join(ctx.dd_label[_order(dv[:, j], False)[:COMPONENT_TOP_DD]]))
        ml.append(_join(ctx.cell_name[_order(ctx.sens[:, j], True)[:COMPONENT_TOP_LINES]]))
    cols.update({"top_pos_genes": np.array(tp, dtype=object), "top_neg_genes": np.array(tn, dtype=object),
                 "top_pos_drugdoses": np.array(dp, dtype=object), "top_neg_drugdoses": np.array(dn, dtype=object),
                 "most_sensitive_lines": np.array(ml, dtype=object)})
    _table_out(ctx, "components.parquet", pd.DataFrame(cols))


def write_broad(ctx):
    rows, csv = [], []
    names = {"full": ("all", 0), "h0": ("half1", 1), "h1": ("half2", 2)}
    for s, (fit_name, sid) in names.items():
        b = ctx.broad.get(s)
        if b is None:
            continue
        kb = b["S"].size
        bcl = ctx.p["bcl"].get(s)
        bdl = bcl.reshape(ctx.D, ctx.L, -1).mean(axis=1) if bcl is not None and kb else np.zeros((ctx.D, 0))
        for j in range(kb):
            rows.append({"space": np.int8(sid), "component": np.int16(j), "singular_value": float(b["S"][j]),
                         "variance_pct": float(b["variance_pct"][j]), "n_genes_following": int(b["n_following"][j]),
                         "n_genes_following_need": int(b["need"]), "removed": bool(b["removed"][j])})
            csv.append({"fit": fit_name, "component": j + 1, "variance_pct": float(b["variance_pct"][j]),
                        "genes_following": int(b["n_following"][j]), "removed": bool(b["removed"][j]),
                        "top_pos_drugdoses": _join(ctx.dd_label[_order(bdl[:, j], True)[:BROAD_TOP_DD]]),
                        "top_neg_drugdoses": _join(ctx.dd_label[_order(bdl[:, j], False)[:BROAD_TOP_DD]])})
    df = pd.DataFrame(rows, columns=["space", "component", "singular_value", "variance_pct", "n_genes_following",
                                     "n_genes_following_need", "removed"])
    df = df.astype({"space": "int8", "component": "int16", "singular_value": "float64", "variance_pct": "float64",
                    "n_genes_following": "int32", "n_genes_following_need": "int32", "removed": "bool"})
    _table_out(ctx, "broad_components.parquet", df)
    dc = pd.DataFrame(csv, columns=["fit", "component", "variance_pct", "genes_following", "removed",
                                    "top_pos_drugdoses", "top_neg_drugdoses"])
    dc = dc.astype({"component": "int64", "variance_pct": "float64", "genes_following": "int64", "removed": "bool"})
    _table_out(ctx, "broad_components.csv", dc)


def _library():
    import importlib.metadata as md
    res = {}
    for name, dist in (("numpy", "numpy"), ("scipy", "scipy"), ("sklearn", "scikit-learn"),
                       ("networkx", "networkx"), ("pyarrow", "pyarrow"), ("pandas", "pandas")):
        try:
            res[name] = md.version(dist)
        except md.PackageNotFoundError:
            res[name] = "not installed"
    return res


def write_arrays(ctx):
    p, m = ctx.p, ctx.m
    gv = p["gv"]
    _arr_out(ctx, "gene_vectors.npy", gv["full"])
    _arr_out(ctx, "gene_vectors_unscaled.npy", p["gvu"])
    _arr_out(ctx, "gene_vectors_with_broad.npy", gv["with_broad"])
    _arr_out(ctx, "gene_unit.npy", ctx.unit)
    _arr_out(ctx, "gene_unit_with_broad.npy", ctx.unit_wb)
    _arr_out(ctx, "gene_unit_half1.npy", unit_rows(gv["h0"])[0])
    _arr_out(ctx, "gene_unit_half2.npy", unit_rows(gv["h1"])[0])
    _arr_out(ctx, "singular_values.npy", ctx.S)
    _arr_out(ctx, "singular_values_with_broad.npy", ctx.sp["with_broad"]["S"])
    _arr_out(ctx, "singular_values_half1.npy", ctx.sp["h0"]["S"])
    _arr_out(ctx, "singular_values_half2.npy", ctx.sp["h1"]["S"])
    _arr_out(ctx, "context_vectors.npy", p["cvec"]["full"])
    _arr_out(ctx, "context_vectors_unscaled.npy", p["cvec_u"])
    _arr_out(ctx, "context_vectors_with_broad.npy", p["cvec"]["with_broad"])
    _arr_out(ctx, "drugdose_vectors.npy", m["dvec"])
    _arr_out(ctx, "drugdose_vectors_unscaled.npy", m["dvec_u"])
    _arr_out(ctx, "drugdose_vectors_with_broad.npy", m["dvec_wb"])
    _arr_out(ctx, "drugdose_vectors_pc.npy", m["dvec"] * ctx.S[None, :])
    _arr_out(ctx, "drug_vectors.npy", ctx.drug_vec)
    _arr_out(ctx, "drug_vectors_unscaled.npy", ctx.drug_vec_u)
    _arr_out(ctx, "line_baseline_vectors.npy", m["lb"])
    _arr_out(ctx, "line_response_vectors.npy", ctx.sens)
    _arr_out(ctx, "broad_gene_loading.npy", p["bgl"])
    bcl = p["bcl"].get("full", np.zeros((ctx.C, 0)))
    _arr_out(ctx, "broad_context_loading.npy", bcl)
    _arr_out(ctx, "broad_dd_loading.npy", bcl.reshape(ctx.D, ctx.L, -1).mean(axis=1))
    k = ctx.S.size
    _arr_out(ctx, "component_gene_rank.npy", np.stack([rank_desc(gv["full"][:, j]) for j in range(k)], axis=1)
             if k else np.zeros((ctx.G, 0)), np.int32)
    _arr_out(ctx, "component_dd_rank.npy", np.stack([rank_desc(m["dvec"][:, j]) for j in range(k)], axis=1)
             if k else np.zeros((ctx.D, 0)), np.int32)
    _arr_out(ctx, "component_line_rank.npy", np.stack([rank_desc(ctx.sens[:, j]) for j in range(k)], axis=1)
             if k else np.zeros((ctx.L, 0)), np.int32)
    fc = ctx.fit_cols
    _arr_out(ctx, "included_cols.npy", fc, np.int64)
    _arr_out(ctx, "gene_row_mean.npy", ctx.stats["full"]["mu"][fc])
    _arr_out(ctx, "gene_row_scale.npy", ctx.stats["full"]["sc"][fc])
    if ctx.refit_res is not None:
        rr = ctx.refit_res
        _arr_out(ctx, "gene_vectors_refit_unscaled.npy", rr["gv"])
        _arr_out(ctx, "gene_unit_refit_unscaled.npy", unit_rows(rr["gv"])[0])
        _arr_out(ctx, "singular_values_refit_unscaled.npy", rr["S"])
        _arr_out(ctx, "context_vectors_refit_unscaled.npy", rr["cvec"])
        _arr_out(ctx, "drugdose_vectors_refit_unscaled.npy", m["dvec_refit"])


def _refit(ctx):
    """The refit twin (2.4.12): the fit of 2.4.3-2.4.7 on DDL_z_unscaled with the same fit set; full space only."""
    stats = row_stats(ctx, "DDL_u", ["full"])
    broad = broad_step(ctx, "DDL_u", stats, ["full"], {"full": SPACE_IDS["refit_broad_full"]})
    sp = main_step(ctx, "DDL_u", stats, broad, [("full", "full", True, SPACE_IDS["refit_full"])])
    p = projection_pass(ctx, stats, broad, sp, key="DDL_u", key_u=None, names=("full",))
    return {"stats": stats, "sp": sp, "gv": p["gv"]["full"], "S": sp["full"]["S"], "cvec": p["cvec"]["full"]}


def _cos_rows(A, rep):
    U, n = unit_rows(A)
    with np.errstate(invalid="ignore"):
        c = U @ U.T
    return c[np.ix_(rep, rep)]


def _info(ctx, t0):
    D, L = ctx.D, ctx.L
    b = ctx.broad
    nm = {"full": "full", "h0": "half0", "h1": "half1"}
    info = {"dims": {"G": ctx.G, "D": D, "L": L, "DR": ctx.DR}, "k": int(ctx.S.size),
            "k_half": {"0": int(ctx.sp["h0"]["S"].size), "1": int(ctx.sp["h1"]["S"].size)},
            "k_broad": {nm[s]: int(v["S"].size) for s, v in b.items()}}
    info.update(common.stage_records("embed"))
    info["options"] = {"dims": ctx.dims_opt, "min_active": ctx.min_active, "min_responsive": ctx.min_responsive,
                       "space_uncorrected": ctx.refit}
    nvz = int(np.sum(ctx.vnorm == 0))
    info["fit"] = {"fit_set_rule": ctx.fit_set_rule, "n_dd_fit": int(ctx.fit_dd.sum()), "n_dd_total": D,
                   "n_dd_rule_pooled": int(ctx.rule_pooled.sum()), "n_dd_rule_lines": int(ctx.rule_lines.sum()),
                   "n_genes_fit": int(ctx.fit_cols.size), "n_genes_total": ctx.G, "n_genes_vector_zero": nvz,
                   "n_genes_zero_reads": ctx.n_zero_reads, "n_genes_zero_reads_hit_rule": ctx.n_zero_reads_hit_rule,
                   "n_contexts_fit": int(ctx.J["full"].size), "n_contexts_total": ctx.C,
                   "n_contexts_fit_half": {"0": int(ctx.J["h0"].size), "1": int(ctx.J["h1"].size)},
                   "line_z": float(ctx.line_z), "line_z_tables": float(ctx.line_z_tables)}
    info["broad"] = {nm[s]: {"removed": [int(i) for i in np.flatnonzero(v["removed"])], "need": int(v["need"]),
                             "n_rows": int(v["n_rows"]), "n_cols": int(v["n_cols"])} for s, v in b.items()}
    info["variance_captured_pct"] = {n if n == "with_broad" else nm[n]: v["variance_captured_pct"]
                                     for n, v in ctx.sp.items()}
    info["singular_values"] = {n if n == "with_broad" else nm[n]: [float(x) for x in v["S"]]
                               for n, v in ctx.sp.items()}
    info["svd_residual"] = {n if n == "with_broad" else nm[n]: [float(x) for x in ctx.residual[n]]
                            for n in ctx.sp}
    info["similarity"] = {"rows": int(ctx.rows.get("drug_similarity", 0)),
                          "n_dd_signature_zero": int(np.sum(ctx.m["sig_norm_keep"] == 0))}
    info["refit_unscaled"] = bool(ctx.refit)
    info["inputs_read"] = ctx.inputs_read
    info["nonfinite"] = ctx.nonfinite
    info["flag_tallies"] = ctx.flag_tallies
    info["library"] = _library()
    info["blocks_per_read"] = {k: int(v) for k, v in sorted(ctx.bpr.items())}
    info["minutes"] = round((time.time() - t0) / 60.0, 3)
    info["peak_rss_mb"] = common.peak_rss_mb()
    return info


def _remove_previous(out):
    root = os.path.join(out, EM)
    if not os.path.isdir(root):
        return
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            common.remove_file(os.path.join(dirpath, f))


def run_stage(out, opts) -> dict:
    """The embed stage: phases A, fit set, B, S1, S2, P, M, flag pass, tables, info (30-space 2.4). Returns the
    stamp info."""
    t0 = time.time()
    _remove_previous(out)
    os.makedirs(os.path.join(out, EM), exist_ok=True)
    ctx = load_context(out, opts)
    ctx.dims = common.Dims(G=ctx.G, N=0, L=ctx.L, D=ctx.D, DR=ctx.DR, P=0, NP=0, VP=0, K=ctx.dims_opt)
    ctx.rows, ctx.nonfinite = {}, {}
    _labels(ctx)
    log(f"embed: {ctx.G:,} tokens, {ctx.D:,} drug-doses, {ctx.L:,} lines")
    phase_a(ctx)
    fit_set(ctx)
    ctx.stats = row_stats(ctx, "DDL", ["full", "h0", "h1"])
    ctx.broad = broad_step(ctx, "DDL", ctx.stats, ["full", "h0", "h1"],
                           {"full": SPACE_IDS["broad_full"], "h0": SPACE_IDS["broad_h0"],
                            "h1": SPACE_IDS["broad_h1"]})
    ctx.sp = main_step(ctx, "DDL", ctx.stats, ctx.broad,
                       [("full", "full", True, SPACE_IDS["full"]), ("with_broad", "full", False,
                                                                   SPACE_IDS["with_broad"]),
                        ("h0", "h0", True, SPACE_IDS["h0"]), ("h1", "h1", True, SPACE_IDS["h1"])])
    ctx.S = ctx.sp["full"]["S"]
    log(f"embed: k {ctx.S.size}, removed broad components {np.flatnonzero(ctx.broad['full']['removed']).tolist()}")
    # dims_of(out).K (the axis dim) is embed/info.json k: written now, replaced by the full record at the end
    common.write_json({"k": int(ctx.S.size)}, os.path.join(out, EM, "info.json"))
    ctx.p = projection_pass(ctx, ctx.stats, ctx.broad, ctx.sp)
    ctx.residual = svd_residuals(ctx, ctx.sp, ctx.broad, ctx.p["gv"])
    log("embed: SVD residual |X v - s u| / s of the full space: components 1-3 " +
        ", ".join(f"{x:.1e}" for x in ctx.residual["full"][:3]) + f"; largest {np.nanmax(ctx.residual['full']):.1e}"
        if ctx.residual["full"].size else "embed: no component")
    ctx.refit_res = _refit(ctx) if ctx.refit else None
    ctx.m = phase_m(ctx, ctx.stats, ctx.sp, refit=ctx.refit_res)
    ctx.unit, ctx.vnorm = unit_rows(ctx.p["gv"]["full"])
    ctx.unit_wb, ctx.vnorm_wb = unit_rows(ctx.p["gv"]["with_broad"])
    ctx.vnorm_u = np.sqrt(np.sum(ctx.p["gvu"] ** 2, axis=1))
    ctx.sens, ctx.nfl = line_sensitivity(ctx, ctx.p["cvec"]["full"])
    ok = (ctx.best_dd >= 0) & (ctx.best_dd < ctx.D)
    bdc = np.where(ok, ctx.best_dd, 0)
    ctx.drug_vec = np.where(ok[:, None], ctx.m["dvec"][bdc] * ctx.S[None, :], np.nan)
    ctx.drug_vec_u = np.where(ok[:, None], ctx.m["dvec_u"][bdc] * ctx.S[None, :], np.nan)
    ctx.cos_ctx = _cos_rows(ctx.p["cvec"]["full"].reshape(ctx.D, -1), ctx.rep_d)
    ctx.cos_ctx_u = _cos_rows(ctx.p["cvec_u"].reshape(ctx.D, -1), ctx.rep_d)
    write_arrays(ctx)
    # flag pass (2.4.11): after every numeric array; the tables with flag-role columns are written after it
    fv = flag_genes(out, {"vector_norm": ctx.vnorm, "n_finite_contexts": ctx.n_fin_tok, "n_sig": ctx.n_sig,
                          "lr_g": ctx.lr_g, "lr_d": ctx.lr_d, "G": ctx.G, "D": ctx.D})
    u = _flag_units(ctx, fv)
    ctx.flag_tallies = u["tallies"]
    write_tables(ctx, u)
    info = _info(ctx, t0)
    common.write_json(info, os.path.join(out, EM, "info.json"))
    tl.write_text_atomic(os.path.join(out, EM, "README.md"), schema.readme("embed"))
    return {"dims": info["dims"], "k": info["k"], "rows": dict(sorted(ctx.rows.items()))}


# ----------------------------------------------------------------------------- need (2.6)
def _disk(dims, opts):
    G, D, L, DR = int(dims.G), int(dims.D), int(dims.L), int(dims.DR)
    k = int(getattr(opts, "dims", 64) or 64) if opts is not None else 64
    C = D * L
    kb = BROAD_EXAMINED
    f4 = 4
    d = {}
    for n in ("gene_vectors", "gene_vectors_unscaled", "gene_vectors_with_broad", "gene_unit", "gene_unit_with_broad",
              "gene_unit_half1", "gene_unit_half2"):
        d[f"{EM}/{n}.npy"] = G * k * f4 + 128
    for n in ("context_vectors", "context_vectors_unscaled", "context_vectors_with_broad"):
        d[f"{EM}/{n}.npy"] = C * k * f4 + 128
    for n in ("drugdose_vectors", "drugdose_vectors_unscaled", "drugdose_vectors_with_broad", "drugdose_vectors_pc",
              "component_dd_rank"):
        d[f"{EM}/{n}.npy"] = D * k * f4 + 128
    for n in ("drug_vectors", "drug_vectors_unscaled"):
        d[f"{EM}/{n}.npy"] = DR * k * f4 + 128
    for n in ("line_baseline_vectors", "line_response_vectors", "component_line_rank"):
        d[f"{EM}/{n}.npy"] = L * k * f4 + 128
    for n in ("singular_values", "singular_values_with_broad", "singular_values_half1", "singular_values_half2"):
        d[f"{EM}/{n}.npy"] = k * f4 + 128
    d[f"{EM}/component_gene_rank.npy"] = G * k * f4 + 128
    d[f"{EM}/broad_gene_loading.npy"] = G * kb * f4 + 128
    d[f"{EM}/broad_context_loading.npy"] = C * kb * f4 + 128
    d[f"{EM}/broad_dd_loading.npy"] = D * kb * f4 + 128
    d[f"{EM}/included_cols.npy"] = G * 8 + 128
    d[f"{EM}/gene_row_mean.npy"] = G * 4 + 128
    d[f"{EM}/gene_row_scale.npy"] = G * 4 + 128
    d[f"{EM}/drug_similarity.parquet"] = D * max(D - 1, 0) * SIM_BYTES_PER_ROW
    d[f"{EM}/drug_similarity_parts.json"] = 100_000
    d[f"{EM}/genes.parquet"] = G * 80
    d[f"{EM}/contexts.parquet"] = C * 30
    d[f"{EM}/drugdoses.parquet"] = D * 200
    d[f"{EM}/drugs.parquet"] = DR * 200
    d[f"{EM}/lines.parquet"] = L * 100
    d[f"{EM}/components.parquet"] = k * 2000
    d[f"{EM}/broad_components.parquet"] = 3 * kb * 60
    d[f"{EM}/broad_components.csv"] = 3 * kb * 400
    d[f"{EM}/info.json"] = 500_000
    d[f"{EM}/README.md"] = 100_000
    if opts is not None and getattr(opts, "space_uncorrected", False):
        d[f"{EM}/gene_vectors_refit_unscaled.npy"] = G * k * f4 + 128
        d[f"{EM}/gene_unit_refit_unscaled.npy"] = G * k * f4 + 128
        d[f"{EM}/singular_values_refit_unscaled.npy"] = k * f4 + 128
        d[f"{EM}/context_vectors_refit_unscaled.npy"] = C * k * f4 + 128
        d[f"{EM}/drugdose_vectors_refit_unscaled.npy"] = D * k * f4 + 128
    return d


def need(dims, opts) -> common.Need:
    holds = {ph: _holds(ph, dims, opts) for ph in ("A", "B", "S1", "S2", "P", "M")}
    peak = max(holds, key=lambda p: sum(holds[p].values()))
    disk = _disk(dims, opts)
    fl = tl.flag_disk_bytes("embed", dims)
    disk.update(fl)
    # flag records hold the set positions only: their formula (one row per position) is an upper bound
    bound = {k: v for k, v in fl.items() if not k.endswith(".npy")}
    return common.Need(stage="embed", mem_holds=holds[peak], disk_bytes=disk, tmp_bytes={}, disk_bound=bound,
                       notes=[f"peak phase {peak}", "X is never materialised (matrix-free operator)",
                              "phases (GB): " + ", ".join(f"{p} {sum(h.values()):.3f}" for p, h in holds.items())])
