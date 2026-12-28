"""The comparisons stage (40-comparisons): groups of cell lines compared and per-line quantities correlated, every
test written as numbers.

Inputs (INPUTS; OUT-relative): the key tables of atlas/effects/keys, DD_z, DD_call, line_cpm, genes.parquet (pooled_cpm,
median_line_cpm), DD_A, DD_A_uncorrected, DD_Az, tensor/DDL_z.npy, tables/drug_line_response.parquet (rel_log2,
rel_log2_unscaled, sel_z) and relations/gene_relations.parquet (col_a, col_b). The flag functions also read the
registry flags of core and tables named in 40-comparisons section 5; no number, row or order reads a flag.

Phases (40-comparisons 1.3):
A selection: per gene the K drug-doses of largest abs(DD_z) (keys.top_k, ties by dd); per drug-dose its reference
  members (DD_call != 0 or abs(DD_z) >= Z_SIG; the first REF_MAX by abs(DD_z), ties by col).
B stream: per gene its D x L slab of DDL_z on its line_used lines: resp_z_unclipped = o x DDL_z at its slots
  (o = sign of the pooled z, +1 when 0 or NaN), resp_z = clip at +-RESP_Z_CLIP; reference values of the members.
C correction: REF[g, k, l] = mean over the members of d (the gene and its relations partners left out) of the clipped
  oriented z; adj_b = mean over lines of resp_z; s = REF / mean(REF) (own reference), the line-wide
  responsiveness w[l], or none; resp_adj = resp_z - adj_b (s - 1); per-line means over the slots.
D sets: per gene its low lines (line_cpm < LOW_FRAC x pooled_cpm) and other lines (not low and line_cpm >=
  OTHER_MEDIAN_FRAC x median_line_cpm); genes with identical sides share one low-count set (>= 2 lines per side);
  N_RANDOM random sets of the same sizes; overlaps of the low sides (Jaccard).
E set tests: per set and target the two-sample contrast D = mean(other) - mean(low), its t with a floored pooled
  variance and its normal score z; the statistic (response: sum over slots of z^2; baseline, cells, selectivity:
  z) over the observed and PERMS (or every) label arrangements; T standardised by the arrangements' mean and SD;
  inflation factor lambda = max(1, IQR(T) / IQR(null)); p from the set's pooled null with a generalized-Pareto
  tail, guarded by the target's own arrangements.
F families: BH in log10 space per family (lowcount, control, random, set), the cut log10_p_cut, the null-control
  counts (controls.json).
G level: covariates C = [ones, PCs of the baseline levels]; residuals of the baseline level and of resp_mean on C;
  r over lines for every directed relations pair and every (gene, drug-dose cell numbers) pair, t with dof n - k - 1,
  calibrated by a Freedman-Lane permutation null; log10_p_r_diff of the pairs at the cut.
H tables, I flags, J info.json and README.md.

Every p and q is stored as log10 (no floor); every seed is keys.label_free_seed of a literal purpose and integers,
or the constant GC_SEED; every order is by keys."""

import argparse
import itertools
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import common, flags, keys, schema
from .common import log

CONTRACT = "2.0.0"
VERSION = 1
STAGE = "comparisons"
CM = "comparisons"

INPUTS = {
    "keys_genes": "atlas/effects/keys/genes.parquet",
    "keys_lines": "atlas/effects/keys/lines.parquet",
    "keys_dds": "atlas/effects/keys/dds.parquet",
    "keys_drugs": "atlas/effects/keys/drugs.parquet",
    "z": "atlas/effects/DD_z.npy",
    "call": "atlas/effects/DD_call.npy",
    "line_cpm": "atlas/effects/line_cpm.npy",
    "gene_table": "atlas/effects/genes.parquet",
    "cells": "atlas/effects/DD_A.npy",
    "cells_uncorrected": "atlas/effects/DD_A_uncorrected.npy",
    "cells_z": "atlas/effects/DD_Az.npy",
    "ddl_z": "tensor/DDL_z.npy",
    "sel": "tables/drug_line_response.parquet",
    "relations": "relations/gene_relations.parquet",
}
INPUT_STAGE = {"keys_genes": "effects", "keys_lines": "effects", "keys_dds": "effects", "keys_drugs": "effects",
               "z": "effects", "call": "effects", "line_cpm": "effects", "gene_table": "effects", "cells": "effects",
               "cells_uncorrected": "effects", "cells_z": "effects", "ddl_z": "tensor", "sel": "tables",
               "relations": "relations"}

# ----------------------------------------------------------------------------- parameters (40-comparisons 1.4)
K_DD = 10
RESP_Z_CLIP = 10.0
Z_SIG = 3.0
REF_MAX = 500
REF_MIN_GENES = 50
REF_MEAN_MIN = 0.5
REF_OWN_SHARE = 0.5
REF_LINE_GENES = 10
REF_LINE_FINITE_SHARE = 0.5
REF_LINE_DD = 20
REF_LINE_DRUGS = 20
REF_LINE_R = 0.5
REF_LINE_SD = 0.1
LOW_FRAC = 0.25
OTHER_MEDIAN_FRAC = 0.25
VAR_FLOOR = 0.1
PERMS = 200
REDRAW_MAX = 20
NULL_MAX = 2_000_000
TAIL_N = 250
TAIL_MIN_COUNT = 10
TAIL_MIN_EXCESSES = 50
TAIL_SHAPE_MAX = 1.0
OWN_ALPHA = 0.01
DISTINCT_MIN = 0.5
FEW_ARRANGEMENTS = 1000
ARR_CAP = 1e12
GC_MIN = 200
GC_SUBSAMPLE = 200_000
GC_SEED = 17
JACCARD_CO = 0.5
N_RANDOM = 60
RANDOM_DRAWS = 200
RANDOM_PHI_MAX = 0.5
RANDOM_REF_SIDE = 5
NULL_CONTROL_SETS = 200
NULL_CONTROL_GENES = 300
NULL_BINS = (10, 50, 200, 600)
CARRY_Z2 = 1.0
LEVEL_PCS = 3
LEVEL_PC_MIN_GENES = 10
CAL_DOF_MIN = 3
LEVEL_NULL_PAIRS = 2000
LEVEL_NULL_PERMS = 100
LEVEL_DD_NULL_GENES = 400
LEVEL_DD_NULL_DD = 50
LEVEL_DD_NULL_PERMS = 50
LEVEL_CAL_MIN = 1000
LEVEL_CAL_PCT = 99
R_CLIP = 0.999999
LEVEL_DIR_BOOT = 1000
LEVEL_DIR_DRAWS = 2000
LEVEL_DIR_GRID = np.linspace(0.0, 0.95, 20)
RESP_BLOCK = 256
SET_BLOCK = 2000
LEVEL_PAIR_BLOCK = 50_000
LEVEL_GENE_BLOCK = 256
PAIR_ROW_GROUP_GENES = 256
ROW_GROUP_ROWS = 250_000      # whole sets per row group; a block of targets decodes only its groups (vault--3)
THREADS = 4

# need() only: parquet bytes per row (calibrated on the scale fixture, 40-comparisons 3.2)
BYTES_RESP_ROW = 143
BYTES_BASE_ROW = 74
BYTES_PAIR_ROW = 62
# I/O blocks of phase A (common.chunk_size): bytes held per (drug-dose, gene) element of one block
A_GENE_COL_BYTES = 48       # a block of gene columns of DD_z (float64 copy, abs, sort keys, order; traced 41)
A_DD_ROW_BYTES = 24         # a block of drug-dose rows of DD_z and DD_call
# need() only: measured per-unit costs of phases E and F and the imported modules (delivery section 8)
MODULES_GB = 0.18           # numpy, pandas, pyarrow, scipy.stats and the schema / registry, beside the interpreter
E_COPIES = 10               # float64 arrays of targets x (PERMS + 1) held at once while one set is tested
E_DD_COPIES = 12            # float64 arrays of drug-doses x (PERMS + 1) held at once by a cells / selectivity test
F_ROW_BYTES = 110           # bytes per set-test row while the families of one gene kind are built
F_GROUP_ROW_BYTES = 850     # bytes per row of a row group of set_tests_response being written (columns, frame, table)
CAL_VALUE_BYTES = 120       # bytes per null value of a level calibration (values, dofs, their scores)
F_DD_BYTES = 30             # bytes per (set, drug-dose) cell of the cells / selectivity families

KIND_CODE = {"response": 0, "baseline": 1, "cells": 2, "selectivity": 3}
KINDS = tuple(KIND_CODE)
TWIN_KINDS = ("response", "cells", "selectivity")
GENE_KINDS = ("response", "baseline")
DD_KINDS = ("cells", "selectivity")
DD_STEM = {"cells": "set_tests_cells", "selectivity": "set_tests_selectivity"}
ROW_STEM = {"response": "set_tests_response", "baseline": "set_tests_baseline"}
BIN_NAMES = ("<=10", "11-50", "51-200", "201-600", ">600")
LINE_FLAGS = ("line_cells_lt_frac_median_line", "line_cells_lt_min_line_cells")
SEL_LINE_FLAG = "dl_sel_z_ge_and_n_genes_ge"
DD_FLAG_STAGES = ("effects", "tensor", "tables")
_LN10 = math.log(10.0)
_FLAG_ROWS = 65536             # rows per call of flag_resp_tests while a row group is written (row-wise: any size)
_CONTRAST_ROWS = 2560          # rows of one contrast / standardisation / own-count block (row-wise: any size, same)
_OVL_ROWS = 256               # rows of a SET_BLOCK product turned into float64 jaccard values at once (any size)
_BH_ROWS = 1 << 14            # values per block of the blocked BH (any size gives the same q; small = 8 B per test)
_MMAP_MAX = 64 << 20          # test hook: no memory map is created for a file larger than this (bytes)


# ============================================================================= I/O (40-comparisons 2.1)
def _path(out, rel):
    return os.path.join(out, *rel.split("/"))


def _npy_header(path):
    """(shape, dtype, data offset, Fortran order) of a .npy file."""
    with open(path, "rb") as fh:
        version = np.lib.format.read_magic(fh)
        if version == (1, 0):
            shape, fortran, dtype = np.lib.format.read_array_header_1_0(fh)
        else:
            shape, fortran, dtype = np.lib.format.read_array_header_2_0(fh)
        return tuple(int(s) for s in shape), np.dtype(dtype), fh.tell(), bool(fortran)


class _NpyBlockReader:
    """Row blocks of a .npy file read with np.fromfile (no memory map; 40-comparisons 2.1)."""

    def __init__(self, path):
        self.path = path
        self.shape, self.dtype, self.offset, self.fortran = _npy_header(path)
        self.row_items = int(np.prod(self.shape[1:], dtype=np.int64)) if len(self.shape) > 1 else 1
        self.nbytes = int(np.prod(self.shape, dtype=np.int64)) * self.dtype.itemsize

    def rows(self, r0, r1):
        if self.fortran:
            return self.all()[int(r0):int(r1)]
        r0, r1 = int(r0), int(min(r1, self.shape[0]))
        n = max(0, r1 - r0)
        with open(self.path, "rb") as fh:
            fh.seek(self.offset + r0 * self.row_items * self.dtype.itemsize)
            a = np.fromfile(fh, dtype=self.dtype, count=n * self.row_items)
        return a.reshape((n,) + self.shape[1:])

    def cols(self, c0, c1):
        """Columns c0..c1 of a 2-D array (one read per row)."""
        if self.fortran:
            return np.ascontiguousarray(self.all()[:, int(c0):int(c1)])
        n0, n1 = self.shape
        c0, c1 = int(c0), int(min(c1, n1))
        res = np.empty((n0, c1 - c0), dtype=self.dtype)
        isz = self.dtype.itemsize
        with open(self.path, "rb") as fh:
            for r in range(n0):
                fh.seek(self.offset + (r * n1 + c0) * isz)
                res[r] = np.fromfile(fh, dtype=self.dtype, count=c1 - c0)
        return res

    def all(self):
        if self.fortran:
            with open(self.path, "rb") as fh:
                fh.seek(self.offset)
                a = np.fromfile(fh, dtype=self.dtype, count=int(np.prod(self.shape, dtype=np.int64)))
            return np.ascontiguousarray(a.reshape(self.shape, order="F"))
        if not self.shape:
            with open(self.path, "rb") as fh:
                fh.seek(self.offset)
                return np.fromfile(fh, dtype=self.dtype, count=1).reshape(())
        return self.rows(0, self.shape[0])


def _load_small(path):
    """A whole array: through a memory map (copied, the map closed at once) when at most _MMAP_MAX bytes, else by
    plain reads."""
    if os.path.getsize(path) <= _MMAP_MAX:
        m = np.load(path, mmap_mode="r")
        try:
            return np.array(m)
        finally:
            common.close_memmap(m)
    return _NpyBlockReader(path).all()


class _NpyBlockWriter:
    """A .npy file written by row blocks with plain file writes into <rel>.tmp, checked against its FileSpec, replaced
    on close (common.replace_file); the tmp file is removed on abort."""

    def __init__(self, out, rel, shape, dtype):
        self.rel = rel
        self.shape = tuple(int(s) for s in shape)
        self.dtype = np.dtype(dtype)
        spec = schema.spec_for(rel)
        if spec is None:
            raise schema.SchemaError(f"{rel}: no FileSpec")
        probs = schema.check_array_shape(spec, self.shape, self.dtype, out)
        if probs:
            raise schema.SchemaError(f"{rel}: " + "; ".join(probs))
        self.path = _path(out, rel)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.tmp = self.path + ".tmp"
        self.fh = open(self.tmp, "wb")
        np.lib.format.write_array_header_1_0(self.fh, {"descr": np.lib.format.dtype_to_descr(self.dtype),
                                                       "fortran_order": False, "shape": self.shape})
        self.rows = 0

    def write(self, block):
        b = np.ascontiguousarray(block, dtype=self.dtype)
        if b.shape[1:] != self.shape[1:]:
            raise ValueError(f"{self.rel}: block shape {b.shape}, file shape {self.shape}")
        self.fh.write(b.tobytes())
        self.rows += b.shape[0] if b.ndim else 1

    def close(self):
        if self.rows != (self.shape[0] if self.shape else 1):
            self.abort()
            raise ValueError(f"{self.rel}: {self.rows} rows written, {self.shape} expected")
        self.fh.flush()
        self.fh.close()
        common.replace_file(self.tmp, self.path)

    def abort(self):
        try:
            self.fh.close()
        except Exception:  # noqa: BLE001
            pass
        if os.path.exists(self.tmp):
            common.remove_file(self.tmp)


def _write_npy(out, rel, arr, dtype=None):
    a = np.asarray(arr) if dtype is None else np.asarray(arr, dtype=dtype)
    w = _NpyBlockWriter(out, rel, a.shape, a.dtype)
    try:
        if a.ndim == 0:
            w.write(a.reshape(1)[:0])
            w.rows = 1
            w.fh.write(a.tobytes())
        else:
            w.write(a)
        w.close()
    except BaseException:
        w.abort()
        raise


class _Cols:
    """Column temporaries comparisons/_tmp/<stem>/<column>.bin (raw values, appended in row order; 2.1)."""

    def __init__(self, out, stem, dtypes):
        self.dir = _path(out, f"{CM}/_tmp/{stem}")
        os.makedirs(self.dir, exist_ok=True)
        self.dtypes = {k: np.dtype(v) for k, v in dtypes.items()}
        self.fh = {k: open(os.path.join(self.dir, f"{k}.bin"), "wb") for k in self.dtypes}
        self.rows = 0

    def append(self, cols):
        n = None
        for k, dt in self.dtypes.items():
            v = np.ascontiguousarray(cols[k], dtype=dt)
            if n is None:
                n = v.shape[0]
            elif v.shape[0] != n:
                raise ValueError(f"column temporary {k}: {v.shape[0]} rows, {n} expected")
            self.fh[k].write(v.tobytes())
        self.rows += int(n or 0)

    def finish(self):
        for f in self.fh.values():
            if not f.closed:
                f.flush()
                f.close()

    def read(self, k, r0, r1):
        dt = self.dtypes[k]
        with open(os.path.join(self.dir, f"{k}.bin"), "rb") as fh:
            fh.seek(int(r0) * dt.itemsize)
            return np.fromfile(fh, dtype=dt, count=int(r1 - r0))

    def rewrite(self, k, values, dtype=None):
        dt = np.dtype(dtype or self.dtypes[k])
        self.dtypes[k] = dt
        p = os.path.join(self.dir, f"{k}.bin")
        with open(p + ".tmp", "wb") as fh:
            fh.write(np.ascontiguousarray(values, dtype=dt).tobytes())
        common.replace_file(p + ".tmp", p)

    def discard(self):
        self.finish()
        for k in list(self.dtypes):
            p = os.path.join(self.dir, f"{k}.bin")
            if os.path.exists(p):
                common.remove_file(p)
        _rmdir_empty(self.dir)


def _rmdir_empty(d):
    try:
        os.rmdir(d)
    except OSError:
        pass
    parent = os.path.dirname(d)
    if os.path.basename(parent) == "_tmp":
        try:
            os.rmdir(parent)
        except OSError:
            pass


def _write_text(out, rel, text):
    p = _path(out, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    common.replace_file(p + ".tmp", p)


def _nan_count(rec, rel, unit, v):
    v = np.asarray(v)
    if v.dtype.kind != "f":
        return
    cur = rec.setdefault(rel, {}).setdefault(unit, {"nan": 0, "posinf": 0, "neginf": 0})
    cur["nan"] += int(np.count_nonzero(np.isnan(v)))
    cur["posinf"] += int(np.count_nonzero(np.isposinf(v)))
    cur["neginf"] += int(np.count_nonzero(np.isneginf(v)))


def _q_cut():
    """Core's Q_CUT (a registered parameter)."""
    return float(schema.param("Q_CUT"))


# ============================================================================= statistics (40-comparisons 2.1, 2.6)
def _n_arr(n, n_a):
    """C(n, n_a) as a float capped at ARR_CAP (0 when n_a < 0 or n_a > n)."""
    n, n_a = int(n), int(n_a)
    if n_a < 0 or n_a > n:
        return 0.0
    return float(min(math.comb(n, n_a), int(ARR_CAP)))


def _n_arr_vec(n_low_used, n_other_used):
    """C(n_low_used + n_other_used, n_low_used) per row, capped at ARR_CAP (2.6 step 7: the arrangements of the
    target's used lines), from a table over the counts present (float64)."""
    a = np.asarray(n_low_used, dtype=np.int64).ravel()
    b = np.asarray(n_other_used, dtype=np.int64).ravel()
    if not a.size:
        return np.zeros(0)
    a, b = np.maximum(a, 0), np.maximum(b, 0)
    tab = np.array([[_n_arr(i + j, i) for j in range(int(b.max()) + 1)] for i in range(int(a.max()) + 1)],
                   dtype=np.float64)
    return tab[a, b]


def _arrangements(lab, seed, perms=None, strata=None):
    """Label arrangements (40-comparisons 2.6 step 1): an n x (1 + P) 0/1 float64 matrix, column 0 = the observed
    labels lab. Exact (every arrangement in itertools order, within strata when given, the observed one left out)
    when the number of arrangements - 1 <= perms; else perms random arrangements from default_rng(seed) (rows equal to
    lab redrawn, up to REDRAW_MAX rounds). Returns (matrix, n_arrangements capped at ARR_CAP, exact)."""
    perms = PERMS if perms is None else int(perms)
    lab = np.asarray(lab, dtype=np.int8)
    n = lab.size
    groups = [np.arange(n)] if strata is None else [np.flatnonzero(strata == s) for s in np.unique(strata)]
    n_arr_exact = 1
    for idx in groups:
        n_arr_exact *= math.comb(int(idx.size), int(lab[idx].sum()))
    n_arr = float(min(n_arr_exact, int(ARR_CAP)))
    if n_arr_exact - 1 <= perms:
        per = [[c for c in itertools.combinations(range(int(idx.size)), int(lab[idx].sum()))] for idx in groups]
        cols = [lab.astype(np.float64)]
        obs = tuple(lab.tolist())
        for combo in itertools.product(*per):
            v = np.zeros(n, dtype=np.int8)
            for idx, c in zip(groups, combo):
                v[idx[list(c)]] = 1
            if tuple(v.tolist()) == obs:
                continue
            cols.append(v.astype(np.float64))
        return np.column_stack(cols), n_arr, True
    rng = np.random.default_rng(seed)
    M = np.empty((perms, n), dtype=np.int8)

    def draw(rows):
        for idx in groups:
            if idx.size == 1:
                M[np.ix_(rows, idx)] = lab[idx]
                continue
            o = np.argsort(rng.random((rows.size, idx.size)), axis=1)
            M[np.ix_(rows, idx)] = lab[idx][o]
    draw(np.arange(perms))
    for _ in range(REDRAW_MAX):
        same = np.flatnonzero((M == lab[None, :]).all(axis=1))
        if not same.size:
            break
        draw(same)
    return np.column_stack([lab.astype(np.float64), M.T.astype(np.float64)]), n_arr, False


def _contrast(V, U, Lab):
    """Two-sample contrast for every row of V (m x n, float) over its used lines U (m x n, bool) and every column of
    Lab (n x C, 1 = low side): D = mean(other) - mean(low), the pooled within-side variance floored at VAR_FLOOR x the
    row's variance over its used lines, t^2 = D^2 / (sp2 (1/n_a + 1/n_b)), z^2 = max(nu - 1/2, 1/2) ln(1 + t^2 / nu)
    (nu = n_a + n_b - 2), z = sign(D) sqrt(z^2); NaN when n_a < 2 or n_b < 2 or z^2 is not finite. float64.
    Returns (D, z) of shape m x C and the observed counts (n_a, n_b) of column 0."""
    U = np.asarray(U, dtype=bool)
    X = np.where(U, np.asarray(V, dtype=np.float64), 0.0)
    Uf = U.astype(np.float64)
    X2 = X * X
    ng = Uf.sum(axis=1)[:, None]
    sg = X.sum(axis=1)[:, None]
    qg = X2.sum(axis=1)[:, None]
    na = Uf @ Lab
    sa = X @ Lab
    qa = X2 @ Lab
    with np.errstate(invalid="ignore", divide="ignore", over="ignore"):
        nb = ng - na
        sb = sg - sa
        vrow = np.maximum(qg - sg * sg / ng, 0.0) / np.maximum(ng - 1.0, 1.0)
        ma = sa / na
        mb = sb / nb
        ss = np.maximum(qa - sa * ma, 0.0) + np.maximum((qg - qa) - sb * mb, 0.0)
        nu = na + nb - 2.0
        sp2 = np.maximum(ss / np.maximum(nu, 1.0), VAR_FLOOR * vrow)
        d = mb - ma
        t2 = d * d / (sp2 * (1.0 / na + 1.0 / nb))
        z2 = np.maximum(nu - 0.5, 0.5) * np.log1p(t2 / np.maximum(nu, 1.0))
        bad = (na < 1.5) | (nb < 1.5) | ~np.isfinite(z2)
        z2[bad] = np.nan
        z = np.sign(d) * np.sqrt(z2)
    d = np.where((na < 1.5) | (nb < 1.5), np.nan, d)
    return d, z, np.rint(na[:, 0]).astype(np.int64), np.rint(nb[:, 0]).astype(np.int64)


def _contrast_rows(V, U, Lab):
    """_contrast of the rows of V in blocks of _CONTRAST_ROWS rows (row-wise: the same values as one call; the
    block temporaries are about 15 x rows x columns float64): (D, z, n_a, n_b)."""
    m, C = V.shape[0], Lab.shape[1]
    if m <= _CONTRAST_ROWS:
        return _contrast(V, U, Lab)
    d = np.empty((m, C))
    z = np.empty((m, C))
    na = np.empty(m, dtype=np.int64)
    nb = np.empty(m, dtype=np.int64)
    for b0 in range(0, m, _CONTRAST_ROWS):
        b1 = min(m, b0 + _CONTRAST_ROWS)
        d[b0:b1], z[b0:b1], na[b0:b1], nb[b0:b1] = _contrast(V[b0:b1], U[b0:b1], Lab)
    return d, z, na, nb


def _mean_diff(V, U, low, other):
    """mean over the other-side used lines - mean over the low-side used lines (NaN when a side has none), and the
    used counts per side. V, U: m x n over the set lines W; low, other: bool over W."""
    U = np.asarray(U, dtype=bool)
    X = np.where(U, np.asarray(V, dtype=np.float64), 0.0)
    na = (U & low[None, :]).sum(axis=1)
    nb = (U & other[None, :]).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        d = (X[:, other].sum(axis=1) / nb) - (X[:, low].sum(axis=1) / na)
    d = np.where((na > 0) & (nb > 0), d, np.nan)
    return d, na, nb


def _standardise(S):
    """T of column 0 and Tp of columns 1.. by each row's mean and SD over columns 1.. (finite values, ddof 0); SD <=
    1e-9 gives NaN. Row-wise, in blocks of _CONTRAST_ROWS rows (the same values as one pass)."""
    m = S.shape[0]
    if m <= _CONTRAST_ROWS:
        return _standardise_block(S)
    T = np.empty(m)
    Tp = np.empty((m, S.shape[1] - 1))
    for b0 in range(0, m, _CONTRAST_ROWS):
        b1 = min(m, b0 + _CONTRAST_ROWS)
        T[b0:b1], Tp[b0:b1] = _standardise_block(S[b0:b1])
    return T, Tp


def _standardise_block(S):
    P = S[:, 1:]
    fin = np.isfinite(P)
    n = fin.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mu = np.where(fin, P, 0.0).sum(axis=1) / n
        var = np.where(fin, (P - mu[:, None]) ** 2, 0.0).sum(axis=1) / n
        sd = np.sqrt(var)
        sd = np.where(sd > 1e-9, sd, np.nan)
        T = (S[:, 0] - mu) / sd
        Tp = (P - mu[:, None]) / sd[:, None]
    return T, Tp


def _finite_values(Tp, rows, two_sided):
    """The finite values of Tp[rows] (abs when two-sided) in target-then-column order, float64."""
    v = np.asarray(Tp[rows], dtype=np.float64).ravel()
    v = v[np.isfinite(v)]
    return np.abs(v) if two_sided else v


def _inflation(T, nv):
    """lambda = max(1, IQR(T) / IQR(null)) over the finite T and the null values subsampled to GC_SUBSAMPLE with
    default_rng(GC_SEED); 1 with fewer than GC_MIN of either or IQR(null) = 0. nv: signed null values."""
    t = np.asarray(T, dtype=np.float64)
    t = t[np.isfinite(t)]
    nv = np.asarray(nv, dtype=np.float64)
    if nv.size > GC_SUBSAMPLE:
        rng = np.random.default_rng(GC_SEED)
        nv = nv[np.sort(rng.choice(nv.size, size=GC_SUBSAMPLE, replace=False))]
    if t.size < GC_MIN or nv.size < GC_MIN:
        return 1.0
    iq = float(np.subtract(*np.percentile(t, [75, 25])))
    iqn = float(np.subtract(*np.percentile(nv, [75, 25])))
    return float(max(1.0, iq / iqn)) if iqn > 0 else 1.0


class _Null:
    """The pooled null of one (set, kind): finite values (abs when two-sided), subsampled to NULL_MAX with
    default_rng(seed), sorted; empirical log10 p (1 + #null >= t) / (1 + n) and, where fewer than TAIL_MIN_COUNT
    null values reach t beyond u, the generalized-Pareto tail (40-comparisons 2.6 step 6)."""

    def __init__(self, values, two_sided, seed, owned=False):
        """owned=True: values is a float64 array the null may sort in place (no copy)."""
        from scipy import stats
        a = np.asarray(values, dtype=np.float64)
        if a.size > NULL_MAX:
            rng = np.random.default_rng(seed)
            a = a[np.sort(rng.choice(a.size, size=NULL_MAX, replace=False))]
        elif not owned:
            a = a.copy()
        a.sort()
        self.a = a
        self.n = int(self.a.size)
        self.two_sided = two_sided
        self.u = self.shape = self.scale = np.nan
        self.pu = np.nan
        if self.n >= 4 * TAIL_N:
            u = float(self.a[self.n - TAIL_N - 1])
            exc = self.a[self.n - TAIL_N:] - u
            exc = exc[exc > 0]
            if exc.size >= TAIL_MIN_EXCESSES:
                try:
                    xi, _, beta = stats.genpareto.fit(exc, floc=0)
                except Exception:  # noqa: BLE001  (a failed fit: the exponential tail)
                    xi, beta = np.nan, np.nan
                if not (np.isfinite(xi) and np.isfinite(beta) and beta > 0) or xi < 0:
                    xi, beta = 0.0, float(exc.mean())
                self.u, self.shape, self.scale = u, float(min(xi, TAIL_SHAPE_MAX)), float(beta)
                self.pu = exc.size / (self.n + 1.0)

    def log10_p(self, T):
        """(log10_p_pooled, log10_p_empirical) of T (abs when two-sided); NaN for a NaN T or an empty null."""
        from scipy import stats
        T = np.asarray(T, dtype=np.float64)
        emp = np.full(T.shape, np.nan)
        pooled = np.full(T.shape, np.nan)
        ok = np.isfinite(T)
        if not self.n or not ok.any():
            return pooled, emp
        t = np.abs(T[ok]) if self.two_sided else T[ok]
        cnt = self.n - np.searchsorted(self.a, t, side="left")
        le = np.log10((1.0 + cnt) / (1.0 + self.n))
        lp = le.copy()
        if np.isfinite(self.u):
            tail = (cnt < TAIL_MIN_COUNT) & (t > self.u)
            if tail.any():
                lt = math.log10(self.pu) + stats.genpareto.logsf(t[tail] - self.u, self.shape,
                                                                  scale=self.scale) / _LN10
                lp[tail] = np.minimum(le[tail], lt)
        emp[ok] = le
        pooled[ok] = lp
        return pooled, emp


def _own_counts(T, Tp, two_sided):
    """Per row against its own arrangement values: k (values >= T - 1e-9 max(1, abs T)), np (finite values), nd
    (distinct values, relative tolerance 1e-7); abs values when two-sided. Row-wise, in blocks of _CONTRAST_ROWS."""
    m = np.shape(Tp)[0]
    if m <= _CONTRAST_ROWS:
        return _own_counts_block(T, Tp, two_sided)
    out = [np.empty(m, dtype=np.int64) for _ in range(3)]
    for b0 in range(0, m, _CONTRAST_ROWS):
        b1 = min(m, b0 + _CONTRAST_ROWS)
        for o, v in zip(out, _own_counts_block(np.asarray(T)[b0:b1], Tp[b0:b1], two_sided)):
            o[b0:b1] = v
    return tuple(out)


def _own_counts_block(T, Tp, two_sided):
    a = np.abs(Tp) if two_sided else np.asarray(Tp, dtype=np.float64)
    t = np.abs(T) if two_sided else np.asarray(T, dtype=np.float64)
    fin = np.isfinite(a)
    n = fin.sum(axis=1)
    with np.errstate(invalid="ignore"):
        k = (np.where(fin, a, -np.inf) >= (t - 1e-9 * np.maximum(1.0, np.abs(t)))[:, None]).sum(axis=1)
    if a.shape[1] > 1:
        srt = np.sort(np.where(fin, a, np.inf), axis=1)
        with np.errstate(invalid="ignore"):            # inf - inf of the padding: NaN, not counted below
            d = np.diff(srt, axis=1)
            tol = 1e-7 * np.maximum(1.0, np.abs(srt[:, :-1]))
            nd = np.minimum(1 + ((d > tol) & np.isfinite(d)).sum(axis=1), n)
    else:
        nd = n.copy()
    nd = np.where(n > 0, nd, 0)
    return k, n, nd


def _guard(T_unscaled, Tp, lp_pooled, n_arr_t, two_sided, own=None):
    """40-comparisons 2.6 step 7: (log10_p, log10_p_own, own_used). own: precomputed _own_counts."""
    from scipy import stats
    k, n, nd = _own_counts(T_unscaled, Tp, two_sided) if own is None else own
    ok = np.isfinite(T_unscaled) & (n > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        lo = np.where(ok, np.log10((1.0 + k) / (1.0 + n)), np.nan)
        pp = np.power(10.0, np.where(np.isfinite(lp_pooled), lp_pooled, 0.0))
        contra = np.zeros(k.shape, dtype=bool)
        sel = ok & np.isfinite(lp_pooled)
        if sel.any():
            contra[sel] = stats.binom.sf(k[sel] - 1, n[sel], np.clip(pp[sel], 0.0, 1.0)) < OWN_ALPHA
        few = ok & ((nd < DISTINCT_MIN * n) | (n_arr_t < FEW_ARRANGEMENTS))
        used = (contra | few) & sel & (lo > lp_pooled)
        lp = np.where(used, lo, lp_pooled)
        floor = np.where(few & (n_arr_t > 0), -np.log10(np.maximum(n_arr_t, 1.0)), -np.inf)
        lp = np.where(sel, np.maximum(lp, floor), lp)
    return lp, lo, used


class _BH:
    """Blocked BH of one family (40-comparisons 2.1): the finite stored float32 log10 p of the family sorted (Sv) and
    Qv[j] = min over i >= j of (Sv[i] + log10(m / (i + 1))) clipped at 0 (float64, stored float32); q(v) =
    Qv[searchsorted(Sv, v, 'right') - 1]. Equal to common.bh_log10 of the stored values cast to float64."""

    def __init__(self, sv, owned=False):
        """sv: the values; owned=True: a float32 array of finite-or-(-inf) values only that _BH may sort in place
        (no copy: the blocked family holds 8 B per test)."""
        if not owned:
            sv = np.asarray(sv, dtype=np.float32)
            sv = sv[~np.isnan(sv) & (sv != np.inf)]
        sv.sort()
        self.Sv = sv
        self.m = m = int(sv.size)
        self.Qv = np.empty(m, dtype=np.float32)
        run = np.inf
        blk = _BH_ROWS
        for b in range(m, 0, -blk):
            a = max(0, b - blk)
            adj = sv[a:b].astype(np.float64) + np.log10(m / np.arange(a + 1, b + 1, dtype=np.float64))
            rev = adj[::-1]
            np.minimum.accumulate(rev, out=rev)
            np.minimum(adj, run, out=adj)
            run = float(adj[0])
            self.Qv[a:b] = np.minimum(adj, 0.0)

    def q(self, v):
        v = np.asarray(v, dtype=np.float32)
        res = np.full(v.shape, np.nan, dtype=np.float32)
        ok = ~np.isnan(v) & (v != np.inf)
        if self.m and ok.any():
            res[ok] = self.Qv[np.searchsorted(self.Sv, v[ok], side="right") - 1]
        return res

    def cut(self, q_cut):
        """log10_p_cut: the largest log10_p with log10_q < log10(q_cut); log10(q_cut / m) when none."""
        lc = math.log10(q_cut)
        below = np.flatnonzero(self.Qv < lc)
        if below.size:
            return float(self.Sv[below[-1]])
        return float(math.log10(q_cut / max(self.m, 1)))


def _bh_log10_blocked(sources, m=None):
    """A _BH over the finite values of several sources (arrays, .npy paths or zero-argument callables yielding
    float32 blocks). m (when given) must equal the number of finite values."""
    def blocks():
        for s in sources:
            if callable(s):
                for b in s():
                    yield np.asarray(b, dtype=np.float32).ravel()
            elif isinstance(s, str):
                r = _NpyBlockReader(s)
                step = max(1, _BH_ROWS // max(1, r.row_items))
                for r0 in range(0, r.shape[0], step):
                    yield r.rows(r0, r0 + step).astype(np.float32, copy=False).ravel()
            else:
                a = np.asarray(s, dtype=np.float32).ravel()
                for r0 in range(0, a.size, _BH_ROWS):
                    yield a[r0:r0 + _BH_ROWS]

    n = 0
    for b in blocks():                       # pass 1: the family size
        n += int(np.count_nonzero(~np.isnan(b) & (b != np.inf)))
    if m is not None and int(m) != n:
        raise ValueError(f"BH family: {n} finite values, {m} expected")
    sv = np.empty(n, dtype=np.float32)
    i = 0
    for b in blocks():                       # pass 2: the values, one block at a time
        v = b[~np.isnan(b) & (b != np.inf)]
        sv[i:i + v.size] = v
        i += v.size
    return _BH(sv, owned=True)


# ============================================================================= inputs (40-comparisons 1.1)
def _require(out, key):
    p = _path(out, INPUTS[key])
    if not os.path.exists(p):
        raise SystemExit(f"comparisons: input {INPUTS[key]} is missing; it is written by the stage "
                         f"{INPUT_STAGE[key]} (run that stage first)")
    return p


def _response_k(opts, D):
    v = getattr(opts, "response_drugdoses", None)
    if v is None or str(v).strip() == "":
        return min(K_DD, D)
    s = str(v).strip().lower()
    if s == "all":
        return D
    try:
        k = int(s)
    except ValueError:
        raise SystemExit(f"comparisons: --response-drugdoses {v!r}: a number 1..D or 'all'") from None
    if k < 1:
        raise SystemExit(f"comparisons: --response-drugdoses {v!r}: a number 1..D or 'all'")
    return min(k, D)


def _partner_csr(out, G):
    """The symmetric partner matrix of relations/gene_relations.parquet (col_a != col_b, both orientations,
    de-duplicated) as CSR (indptr, indices), entries (x, y) ascending."""
    rel = INPUTS["relations"]
    df = common.read_rows(out, rel, columns=["col_a", "col_b"])
    a = df["col_a"].to_numpy(np.int64)
    b = df["col_b"].to_numpy(np.int64)
    del df
    keep = (a != b) & (a >= 0) & (b >= 0) & (a < G) & (b < G)
    a, b = a[keep], b[keep]
    del keep
    key = np.concatenate([a * G + b, b * G + a])          # both orientations as x * G + y
    del a, b
    key.sort()                                            # in place; then the first of each run of equal keys
    if key.size:
        first = np.empty(key.size, dtype=bool)
        first[0] = True
        np.not_equal(key[1:], key[:-1], out=first[1:])
        key = key[first]
        del first
    indptr = np.zeros(G + 1, dtype=np.int64)
    np.cumsum(np.bincount(key // G, minlength=G), out=indptr[1:])
    key %= G
    return indptr, key


class _Ctx:
    """The loaded inputs and the arrays of the phases (key order everywhere)."""


def _load(out, opts):
    for k in INPUTS:
        _require(out, k)
    c = _Ctx()
    c.out = out
    c.chunk_rows = {}
    kg = pd.read_parquet(_path(out, INPUTS["keys_genes"]), columns=["col"]).sort_values("col")
    kl = pd.read_parquet(_path(out, INPUTS["keys_lines"]), columns=["line"]).sort_values("line")
    kd = pd.read_parquet(_path(out, INPUTS["keys_dds"]), columns=["dd", "drug_rank", "half"]).sort_values("dd")
    c.G, c.L, c.D = len(kg), len(kl), len(kd)
    c.dd_drug = kd["drug_rank"].to_numpy(np.int64)
    c.dd_half = kd["half"].to_numpy(np.int64)
    c.K = _response_k(opts, c.D)
    c.mem_gb = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())
    lc = _load_small(_path(out, INPUTS["line_cpm"])).astype(np.float64)        # L x G
    if lc.shape != (c.L, c.G):
        raise SystemExit(f"comparisons: {INPUTS['line_cpm']} has shape {lc.shape}, expected {(c.L, c.G)}")
    gt = pd.read_parquet(_path(out, INPUTS["gene_table"]), columns=["col", "pooled_cpm", "median_line_cpm"])
    gt = gt.sort_values("col")
    c.pooled = gt["pooled_cpm"].to_numpy(np.float64)
    c.median_line = gt["median_line_cpm"].to_numpy(np.float64)
    c.cpm = lc.T.copy()                                                          # G x L
    del lc
    with np.errstate(invalid="ignore"):
        c.B = np.log2(c.cpm + 1.0)
        low = c.cpm < LOW_FRAC * c.pooled[:, None]
        other = ~low & (c.cpm >= OTHER_MEDIAN_FRAC * c.median_line[:, None])
        c.used = (c.cpm >= LOW_FRAC * c.pooled[:, None]) & (c.pooled[:, None] > 0)
    c.side = np.zeros((c.G, c.L), dtype=np.int8)
    c.side[low] = 1
    c.side[other] = 2
    c.indptr, c.indices = _partner_csr(out, c.G)
    c.inputs_used = _inputs_used(out)
    return c


def _inputs_used(out):
    rec = {}
    for k, rel in INPUTS.items():
        p = _path(out, rel)
        st = common.read_stamp(out, INPUT_STAGE[k]) or {}
        if rel.endswith(".npy"):
            shape = list(_npy_header(p)[0])
        else:
            import pyarrow.parquet as pq
            pf = pq.ParquetFile(p)
            shape = [int(pf.metadata.num_rows)]
            del pf
        rec[k] = {"path": rel, "shape": shape, "version": st.get("version"), "finished": st.get("finished")}
    return rec


def _partners(c, g):
    return c.indices[c.indptr[g]:c.indptr[g + 1]]


# ============================================================================= A selection (2.2 steps 1-2)
def _top_rows(A, K):
    """Per column of A (n x m, float64, NaN = no value) the K rows of largest value, ties by row ascending, NaN last
    (keys.top_k per column): (idx K x m with -1 past n, n finite per column, n_tied_beyond per column)."""
    n_rows = A.shape[0]
    fin = np.isfinite(A)
    n = fin.sum(axis=0)
    order = np.argsort(np.where(fin, -A, np.inf), axis=0, kind="stable")
    k = min(K, n_rows)
    idx = order[:k].astype(np.int64)
    pos = np.arange(k)[:, None]
    idx = np.where(pos < n[None, :], idx, -1)
    if k < K:
        idx = np.vstack([idx, np.full((K - k, A.shape[1]), -1, dtype=np.int64)])
    tied = np.zeros(A.shape[1], dtype=np.int64)
    if 0 < k < n_rows:
        cols = np.flatnonzero(n > k)
        if cols.size:
            last = A[order[k - 1, cols], cols]
            rest = A[order[k:, :][:, cols], cols[None, :]]
            tied[cols] = (rest == last[None, :]).sum(axis=0)
    return idx, n, tied


def _phase_select(c):
    G, D, K = c.G, c.D, c.K
    rdr = _NpyBlockReader(_path(c.out, INPUTS["z"]))
    if rdr.shape != (D, G):
        raise SystemExit(f"comparisons: {INPUTS['z']} has shape {rdr.shape}, expected {(D, G)}")
    c.sel_dd = np.full((G, K), -1, dtype=np.int32)
    c.sel_z = np.full((G, K), np.nan, dtype=np.float32)
    c.sel_n = np.zeros(G, dtype=np.int32)
    c.sel_tied = np.zeros(G, dtype=np.int32)
    chunk = common.chunk_size(c.mem_gb, D * A_GENE_COL_BYTES, G)
    c.chunk_rows["A"] = int(chunk)
    for g0 in range(0, G, chunk):
        g1 = min(G, g0 + chunk)
        Zb = rdr.cols(g0, g1).astype(np.float64)                     # D x gb
        idx, n, tied = _top_rows(np.abs(Zb), K)
        c.sel_dd[g0:g1] = idx.T.astype(np.int32)
        val = np.where(idx >= 0, Zb[np.maximum(idx, 0), np.arange(g1 - g0)[None, :]], np.nan)
        c.sel_z[g0:g1] = val.T.astype(np.float32)
        c.sel_n[g0:g1] = n
        c.sel_tied[g0:g1] = tied
    with np.errstate(invalid="ignore"):
        s = np.sign(c.sel_z)
    c.sel_sign = np.where(np.isfinite(s), s, 0).astype(np.int8)
    # reference members per drug-dose (rows of DD_z and DD_call)
    crdr = _NpyBlockReader(_path(c.out, INPUTS["call"]))
    c.ref_cols, c.ref_sign = [], []
    c.n_ref_cand = np.zeros(D, dtype=np.int32)
    c.ref_tied = np.zeros(D, dtype=np.int32)
    gkey = np.arange(G)
    dchunk = common.chunk_size(c.mem_gb, G * A_DD_ROW_BYTES, D)
    for d0 in range(0, D, dchunk):
        d1 = min(D, d0 + dchunk)
        Zr = rdr.rows(d0, d1).astype(np.float64)
        Cr = crdr.rows(d0, d1)
        for i in range(d1 - d0):
            z = Zr[i]
            with np.errstate(invalid="ignore"):
                cand = np.flatnonzero((Cr[i] != 0) | (np.abs(z) >= Z_SIG))
            idx, _tb, _n = keys.top_k(np.abs(z[cand]), REF_MAX, gkey[cand], descending=True)
            mem = cand[idx]
            c.ref_cols.append(mem.astype(np.int64))
            with np.errstate(invalid="ignore"):
                c.ref_sign.append(np.where(z[mem] >= 0, 1.0, -1.0).astype(np.float32))
            c.n_ref_cand[d0 + i] = cand.size
            c.ref_tied[d0 + i] = _tb
    c.ref_off = np.zeros(D + 1, dtype=np.int64)
    np.cumsum([m.size for m in c.ref_cols], out=c.ref_off[1:])
    # gene -> (row of refv, sign) of its memberships
    allc = np.concatenate(c.ref_cols) if D else np.zeros(0, dtype=np.int64)
    o = np.argsort(allc, kind="stable")
    c.mem_rows = o.astype(np.int64)                          # rows of refv sorted by gene
    c.mem_gene = allc[o]
    c.mem_ptr = np.searchsorted(c.mem_gene, np.arange(G + 1), side="left")
    c.mem_dd = (np.searchsorted(c.ref_off, c.mem_rows, side="right") - 1).astype(np.int64)
    c.mem_sgn = (np.concatenate(c.ref_sign) if D else np.zeros(0, np.float32))[c.mem_rows]


# ============================================================================= B stream (2.2 step 3)
def _phase_stream(c):
    G, D, L, K = c.G, c.D, c.L, c.K
    rdr = _NpyBlockReader(_path(c.out, INPUTS["ddl_z"]))
    if rdr.shape != (G, D, L):
        raise SystemExit(f"comparisons: {INPUTS['ddl_z']} has shape {rdr.shape}, expected {(G, D, L)}")
    c.refv = np.full((int(c.ref_off[-1]), L), np.nan, dtype=np.float32)
    c.resp_z = np.full((G, K, L), np.nan, dtype=np.float32)
    c.n_clipped = np.zeros((G, K), dtype=np.int16)
    c.clipped = np.zeros((G, K, L), dtype=bool)
    o = np.where(c.sel_sign == 0, 1, c.sel_sign).astype(np.float32)
    w = _NpyBlockWriter(c.out, f"{CM}/slots/resp_z_unclipped.npy", (G, K, L), np.float32)
    try:
        chunk = common.chunk_size(c.mem_gb, D * L * 8, G)
        c.chunk_rows["B"] = int(chunk)
        for g0 in range(0, G, chunk):
            g1 = min(G, g0 + chunk)
            blk = rdr.rows(g0, g1).astype(np.float32)                 # gb x D x L
            blk[~np.broadcast_to(c.used[g0:g1, None, :], blk.shape)] = np.nan
            gb = g1 - g0
            ds = c.sel_dd[g0:g1]
            ok = ds >= 0
            ru = np.full((gb, K, L), np.nan, dtype=np.float32)
            gi, ki = np.nonzero(ok)
            ru[gi, ki] = o[g0 + gi, ki, None] * blk[gi, ds[gi, ki]]
            with np.errstate(invalid="ignore"):
                cl = np.abs(ru) > RESP_Z_CLIP
            c.clipped[g0:g1] = cl
            c.n_clipped[g0:g1] = cl.sum(axis=2).astype(np.int16)
            c.resp_z[g0:g1] = np.clip(ru, -RESP_Z_CLIP, RESP_Z_CLIP)
            w.write(ru)
            m0, m1 = int(c.mem_ptr[g0]), int(c.mem_ptr[g1])
            if m1 > m0:
                gg = c.mem_gene[m0:m1] - g0
                dd = c.mem_dd[m0:m1]
                c.refv[c.mem_rows[m0:m1]] = c.mem_sgn[m0:m1, None] * np.clip(blk[gg, dd], -RESP_Z_CLIP, RESP_Z_CLIP)
            del blk, ru
        w.close()
    except BaseException:
        w.abort()
        raise
    _write_npy(c.out, f"{CM}/slots/resp_z.npy", c.resp_z)


# ============================================================================= C correction (2.2 steps 4-7)
def _line_wide(c):
    """Line-wide responsiveness (2.2 step 5): md per drug-dose with >= REF_LINE_GENES members, mbar, the median of
    md / mbar over the qualifying drug-doses (w, normalised by its mean), the two drug halves and the check."""
    D, L = c.D, c.L
    c.ref_mean = np.full(D, np.nan, dtype=np.float64)
    c.in_line_wide = np.zeros(D, dtype=bool)
    rows = []
    for d in range(D):
        a, b = int(c.ref_off[d]), int(c.ref_off[d + 1])
        if b - a < REF_LINE_GENES:
            continue
        R = c.refv[a:b].astype(np.float64)
        fin = np.isfinite(R)
        cnt = fin.sum(axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            md = np.where(cnt > 0, np.where(fin, R, 0.0).sum(axis=0) / cnt, np.nan)
        fm = np.isfinite(md)
        if fm.sum() > REF_LINE_FINITE_SHARE * L:
            mbar = float(md[fm].mean())
            c.ref_mean[d] = mbar
            if mbar >= REF_MEAN_MIN:
                c.in_line_wide[d] = True
                rows.append(md / mbar)
    q = np.flatnonzero(c.in_line_wide)
    chk = {"n_dd_qualifying": int(q.size), "n_drugs": int(np.unique(c.dd_drug[q]).size), "sd": None,
           "split_half_r": None, "used": False}
    c.w = np.full(L, np.nan)
    c.w0 = np.full(L, np.nan)
    c.w1 = np.full(L, np.nan)
    c.w_used = False
    if q.size >= REF_LINE_DD:
        Sd = np.vstack(rows)
        w = _nanmedian0(Sd)
        fw = np.isfinite(w)
        if fw.sum() >= 2 and w[fw].mean() > 0:
            w = w / w[fw].mean()
            c.w = w
            sd = float(np.std(w[np.isfinite(w)]))
            h = c.dd_half[q]
            c.w0 = _nanmedian0(Sd[h == 0]) if (h == 0).any() else np.full(L, np.nan)
            c.w1 = _nanmedian0(Sd[h == 1]) if (h == 1).any() else np.full(L, np.nan)
            m = np.isfinite(c.w0) & np.isfinite(c.w1)
            r = np.nan
            if m.sum() >= 3 and np.std(c.w0[m]) > 0 and np.std(c.w1[m]) > 0:
                r = float(np.corrcoef(c.w0[m], c.w1[m])[0, 1])
            chk["sd"] = sd
            chk["split_half_r"] = None if not np.isfinite(r) else r
            c.w_used = bool(chk["n_drugs"] >= REF_LINE_DRUGS and (sd < REF_LINE_SD or
                                                                  (np.isfinite(r) and r >= REF_LINE_R)))
    chk["used"] = c.w_used
    c.line_wide_check = chk


def _nanmedian0(A):
    """Median over axis 0 of the finite values (NaN where none)."""
    A = np.asarray(A, dtype=np.float64)
    out = np.full(A.shape[1], np.nan)
    for j in range(A.shape[1]):
        v = A[:, j]
        v = v[np.isfinite(v)]
        if v.size:
            out[j] = float(np.median(v))
    return out


def _phase_correct(c):
    G, D, L, K = c.G, c.D, c.L, c.K
    _line_wide(c)
    # per drug-dose sums and counts of the members' finite reference values; members sorted by col for look-ups
    S = np.zeros((D, L))
    C = np.zeros((D, L))
    c.ref_sorted = []
    for d in range(D):
        a, b = int(c.ref_off[d]), int(c.ref_off[d + 1])
        R = c.refv[a:b].astype(np.float64)
        fin = np.isfinite(R)
        S[d] = np.where(fin, R, 0.0).sum(axis=0)
        C[d] = fin.sum(axis=0)
        cols = c.ref_cols[d]
        o = np.argsort(cols, kind="stable")
        c.ref_sorted.append((cols[o], o + a))
    c.adj_kind = np.zeros((G, K), dtype=np.int8)
    c.adj_rbar = np.full((G, K), np.nan, dtype=np.float32)
    c.adj_b = np.full((G, K), np.nan, dtype=np.float32)
    c.resp_adj = np.full((G, K, L), np.nan, dtype=np.float32)
    c.resp_s = np.full((G, K, L), np.nan, dtype=np.float32)
    c.resp_mean = np.full((G, L), np.nan, dtype=np.float32)
    c.resp_mean_unc = np.full((G, L), np.nan, dtype=np.float32)
    c.resp_mean_unclipped = np.full((G, L), np.nan, dtype=np.float32)
    rdr = _NpyBlockReader(_path(c.out, f"{CM}/slots/resp_z_unclipped.npy"))
    if True:  # noqa: SIM108 (one block loop)
        chunk = common.chunk_size(c.mem_gb, K * L * 24, G)
        c.chunk_rows["C"] = int(chunk)
        for g0 in range(0, G, chunk):
            g1 = min(G, g0 + chunk)
            unc = rdr.rows(g0, g1).astype(np.float64)
            sblk = c.resp_s[g0:g1]
            for g in range(g0, g1):
                ex = np.concatenate([[g], _partners(c, g)])
                rz = c.resp_z[g].astype(np.float64)
                for k in range(K):
                    d = int(c.sel_dd[g, k])
                    if d < 0:
                        continue
                    sc, rows = c.ref_sorted[d]
                    if sc.size:
                        p = np.minimum(np.searchsorted(sc, ex), sc.size - 1)
                        hit = rows[p[sc[p] == ex]]
                    else:
                        hit = rows[:0]
                    if hit.size:
                        Rx = c.refv[hit].astype(np.float64)
                        fx = np.isfinite(Rx)
                        sx = S[d] - np.where(fx, Rx, 0.0).sum(axis=0)
                        cx = C[d] - fx.sum(axis=0)
                    else:
                        sx, cx = S[d], C[d]
                    with np.errstate(invalid="ignore", divide="ignore"):
                        ref = np.where(cx >= REF_MIN_GENES, sx / cx, np.nan)
                    fr = np.isfinite(ref)
                    rbar = float(ref[fr].mean()) if fr.any() else np.nan
                    fz = np.isfinite(rz[k])
                    b = float(rz[k][fz].mean()) if fz.any() else np.nan
                    c.adj_rbar[g, k] = rbar
                    c.adj_b[g, k] = b
                    if fr.sum() > REF_OWN_SHARE * L and np.isfinite(rbar) and rbar >= REF_MEAN_MIN and np.isfinite(b):
                        kind = 2
                        s = ref / rbar
                    elif c.w_used and np.isfinite(b):
                        kind = 1
                        s = c.w.copy()
                    else:
                        kind = 0
                        s = np.full(L, np.nan)
                    c.adj_kind[g, k] = kind
                    sblk[g - g0, k] = s
                    fs = np.isfinite(s)
                    adj = np.where(fs, rz[k] - (b * (s - 1.0) if np.isfinite(b) else 0.0), rz[k])
                    c.resp_adj[g, k] = adj
                    unc[g - g0, k] = np.where(fs, unc[g - g0, k] - (b * (s - 1.0) if np.isfinite(b) else 0.0),
                                              unc[g - g0, k])
            c.resp_mean[g0:g1] = _slot_mean(c.resp_adj[g0:g1])
            c.resp_mean_unc[g0:g1] = _slot_mean(c.resp_z[g0:g1])
            c.resp_mean_unclipped[g0:g1] = _slot_mean(unc)
    _write_npy(c.out, f"{CM}/slots/resp_s.npy", c.resp_s)
    _write_npy(c.out, f"{CM}/slots/resp_adj.npy", c.resp_adj)
    for name, arr in (("selected_dd", c.sel_dd), ("selected_z", c.sel_z), ("selected_sign", c.sel_sign),
                      ("n_clipped", c.n_clipped), ("adj_kind", c.adj_kind), ("adj_rbar", c.adj_rbar),
                      ("adj_b", c.adj_b)):
        _write_npy(c.out, f"{CM}/slots/{name}.npy", arr)
    for name, arr in (("side", c.side), ("line_used", c.used), ("resp_mean", c.resp_mean),
                      ("resp_mean_uncorrected", c.resp_mean_unc), ("resp_mean_unclipped", c.resp_mean_unclipped)):
        _write_npy(c.out, f"{CM}/gene_line/{name}.npy", arr)
    del c.refv


def _slot_mean(A):
    """Mean over axis 1 (slots) of the finite values; NaN where none (float32)."""
    A = np.asarray(A, dtype=np.float64)
    fin = np.isfinite(A)
    n = fin.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = np.where(fin, A, 0.0).sum(axis=1) / n
    return np.where(n > 0, m, np.nan).astype(np.float32)


# ============================================================================= D sets (2.5, 2.10)
class _Set:
    """One line set: low side A, other side B (line keys ascending), genes, kind (0 low-count, 1 random)."""

    def __init__(self, A, B, genes, kind):
        self.A = np.asarray(A, dtype=np.int64)
        self.B = np.asarray(B, dtype=np.int64)
        self.genes = np.asarray(genes, dtype=np.int64)
        self.kind = int(kind)
        self.random_draw = -1
        self.random_phi = np.nan
        self.control = np.zeros(0, dtype=np.int64)
        self.is_control = False


def lowcount_sets(side):
    """The low-count sets of a G x L side matrix (2.5): genes with >= 2 lines of side 1 and of side 2, grouped by
    identical sides, ordered by (n_low, n_other, low-side keys, other-side keys). Returns (sets, gene_cset)."""
    G = side.shape[0]
    n_low = (side == 1).sum(axis=1)
    n_oth = (side == 2).sum(axis=1)
    gs = np.flatnonzero((n_low >= 2) & (n_oth >= 2))
    gene_cset = np.full(G, -1, dtype=np.int32)
    if not gs.size:
        return [], gene_cset
    uniq, inv = np.unique(side[gs], axis=0, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    items = []
    for u in range(uniq.shape[0]):
        A = np.flatnonzero(uniq[u] == 1)
        B = np.flatnonzero(uniq[u] == 2)
        items.append(((A.size, B.size, tuple(A.tolist()), tuple(B.tolist())), u, A, B))
    items.sort(key=lambda t: t[0])
    sets = []
    for cs, (_k, u, A, B) in enumerate(items):
        genes = np.sort(gs[inv == u])
        gene_cset[genes] = cs
        sets.append(_Set(A, B, genes, 0))
    return sets, gene_cset


def random_sets(low_sets, L):
    """N_RANDOM random line sets (2.5): sizes from the low-count sets at rint(linspace(0, S0 - 1, N_RANDOM)) (or
    (min(5, L // 3), min(10, L - L // 3)) without low-count sets); RANDOM_DRAWS candidate draws each, the first with
    max abs(phi) to the reference sets < RANDOM_PHI_MAX taken, else the smallest. None when L < 4."""
    if L < 4:
        return []
    S0 = len(low_sets)
    if S0:
        pos = np.rint(np.linspace(0, S0 - 1, N_RANDOM)).astype(np.int64)
        sizes = [(low_sets[p].A.size, low_sets[p].B.size) for p in pos]
    else:
        sizes = [(min(5, L // 3), min(10, L - L // 3))] * N_RANDOM
    refs = [s for s in low_sets if s.A.size >= RANDOM_REF_SIDE and s.B.size >= RANDOM_REF_SIDE]
    if refs:
        Ir = np.zeros((len(refs), L))
        for i, s in enumerate(refs):
            Ir[i, s.A] = 1.0
        Irc = Ir - Ir.mean(axis=1, keepdims=True)
        nr = np.sqrt((Irc ** 2).sum(axis=1))
    out = []
    for i, (nl, no) in enumerate(sizes):
        rng = np.random.default_rng(keys.label_free_seed("comparisons.random_sets", L, S0, i))
        perm = np.argsort(rng.random((RANDOM_DRAWS, L)), axis=1)
        if refs:
            X = np.zeros((RANDOM_DRAWS, L))
            np.put_along_axis(X, perm[:, :nl], 1.0, axis=1)
            Xc = X - X.mean(axis=1, keepdims=True)
            nx = np.sqrt((Xc ** 2).sum(axis=1))
            with np.errstate(invalid="ignore", divide="ignore"):
                phi = np.abs(Xc @ Irc.T) / (nx[:, None] * nr[None, :])
            phi = np.where(np.isfinite(phi), phi, 0.0).max(axis=1)
            ok = np.flatnonzero(phi < RANDOM_PHI_MAX)
            j = int(ok[0]) if ok.size else int(np.argmin(phi))
            ph = float(phi[j])
        else:
            j, ph = 0, 0.0
        s = _Set(np.sort(perm[j, :nl]), np.sort(perm[j, nl:nl + no]), [], 1)
        s.random_draw = j
        s.random_phi = ph
        out.append(s)
    return out


def _overlaps(low_sets, L):
    """Per low-count set: n_overlap_sets, max_jaccard, n_sets_sharing_lines; the overlap rows (cset < cset_b,
    jaccard >= JACCARD_CO). Blocks of SET_BLOCK sets."""
    S0 = len(low_sets)
    n_ov = np.zeros(S0, dtype=np.int32)
    mx = np.zeros(S0, dtype=np.float32)
    n_sh = np.zeros(S0, dtype=np.int32)
    rows = {"cset": [], "cset_b": [], "n_shared": [], "jaccard": []}
    if not S0:
        return n_ov, mx, n_sh, rows
    I = np.zeros((S0, L), dtype=np.float32)
    for i, s in enumerate(low_sets):
        I[i, s.A] = 1.0
    n = I.sum(axis=1).astype(np.float64)
    for b0 in range(0, S0, SET_BLOCK):
        b1 = min(S0, b0 + SET_BLOCK)
        prod = I[b0:b1] @ I.T                         # float32 sums of 0/1 products: exact counts
        for a0 in range(b0, b1, _OVL_ROWS):           # the float64 jaccard rows of the block, _OVL_ROWS at a time
            a1 = min(b1, a0 + _OVL_ROWS)
            inter = np.rint(prod[a0 - b0:a1 - b0]).astype(np.float64)
            jac = inter / (n[a0:a1, None] + n[None, :] - inter)
            ii = np.arange(a1 - a0)
            jac[ii, a0 + ii] = -1.0
            inter[ii, a0 + ii] = 0.0
            n_ov[a0:a1] = (jac >= JACCARD_CO).sum(axis=1)
            mx[a0:a1] = np.maximum(jac.max(axis=1), 0.0) if S0 > 1 else 0.0
            n_sh[a0:a1] = (inter >= 1).sum(axis=1)
            r, cc = np.nonzero(jac >= JACCARD_CO)
            keep = (a0 + r) < cc
            rows["cset"].append((a0 + r[keep]).astype(np.int32))
            rows["cset_b"].append(cc[keep].astype(np.int32))
            rows["n_shared"].append(inter[r[keep], cc[keep]].astype(np.int16))
            rows["jaccard"].append(jac[r[keep], cc[keep]].astype(np.float32))
            del inter, jac
        del prod
    rows = {k: np.concatenate(v) for k, v in rows.items()}
    return n_ov, mx, n_sh, rows


def _deciles(pooled):
    v = np.log10(np.maximum(pooled, 0.0) + 1.0)
    return np.digitize(v, np.quantile(v, np.linspace(0.1, 0.9, 9)))


def _set_targets(c, s):
    """Targets of a low-count set (2.7): its genes (role 1) and the union of their partners (role 0), col ascending."""
    parts = [_partners(c, g) for g in s.genes]
    p = np.unique(np.concatenate(parts)) if parts else np.zeros(0, dtype=np.int64)
    p = p[~np.isin(p, s.genes)]
    t = np.union1d(s.genes, p).astype(np.int64)
    role = np.where(np.isin(t, s.genes), 1, 0).astype(np.int8)
    return t, role


def _control_sets(c, sets, S0, bins):
    """Control sets and their control targets (2.10)."""
    G, L = c.G, c.L
    rng = np.random.default_rng(keys.label_free_seed("comparisons.null_controls", G, L, S0))
    per_bin = NULL_CONTROL_SETS // 5
    chosen = []
    for b in range(len(NULL_BINS) + 1):
        mem = np.flatnonzero(bins[:S0] == b)
        if mem.size > per_bin:
            mem = mem[np.sort(rng.choice(mem.size, per_bin, replace=False))]
        chosen.extend(mem.tolist())
    chosen.sort()
    dec = c.deciles
    for cs in chosen:
        s = sets[cs]
        s.is_control = True
        t, _role = s.targets
        excl = np.zeros(G, dtype=bool)
        excl[t] = True
        nl = (c.used[:, s.A]).sum(axis=1)
        no = (c.used[:, s.B]).sum(axis=1)
        elig = ~excl & (nl >= 2) & (no >= 2)
        n = t.size
        pick = []
        for d in range(10):
            nd = int((dec[t] == d).sum())
            want = int(np.rint(nd / n * NULL_CONTROL_GENES)) if n else 0
            cand = np.flatnonzero(elig & (dec == d))
            k = min(want, cand.size)
            if k > 0:
                pick.append(rng.choice(cand, k, replace=False))
        s.control = np.sort(np.concatenate(pick)).astype(np.int64) if pick else np.zeros(0, dtype=np.int64)
    return chosen


def _phase_sets(c):
    G, L = c.G, c.L
    low, c.gene_cset = lowcount_sets(c.side)
    c.S0 = S0 = len(low)
    rnd = random_sets(low, L)
    c.sets = low + rnd
    c.S = len(c.sets)
    c.n_ov, c.max_jac, c.n_share, c.overlap_rows = _overlaps(low, L)
    c.bins = np.searchsorted(np.asarray(NULL_BINS), c.n_ov, side="left").astype(np.int8)
    c.deciles = _deciles(c.pooled)
    for s in low:
        s.targets = _set_targets(c, s)
    for s in rnd:
        s.targets = (np.arange(G, dtype=np.int64), np.full(G, 3, dtype=np.int8))
    c.control_sets = _control_sets(c, c.sets, S0, c.bins)
    c.level_ratio = np.full(c.S, np.nan, dtype=np.float32)
    for i, s in enumerate(low):
        num = c.cpm[s.genes][:, s.A].mean(axis=0)
        den = max(float(c.pooled[s.genes].mean()), 1e-9)
        c.level_ratio[i] = float(np.median(num / den))
    # rows per set (the target rule) and the provisional line_sets.parquet (the cset axis of the later arrays)
    c.set_rows = np.array([s.targets[0].size + s.control.size for s in c.sets], dtype=np.int64)
    _write_line_sets(c, provisional=True)


# ============================================================================= E set tests (2.6-2.9)
def _slot_shares(z, zt, sgn, kind):
    """Per row of observed slot z (m x K; zt: the same on resp_z), the slot numbers of 2.7."""
    m, K = z.shape
    zz = np.where(np.isfinite(z), z, 0.0)
    z2 = zz * zz
    ssum = (zz * np.abs(zz)).sum(axis=1)
    sg = np.sign(ssum)
    sz = np.sign(zz)
    tot = z2.sum(axis=1)
    e = np.where(sz == sg[:, None], z2, 0.0)
    E = e.sum(axis=1)
    ztt = np.where(np.isfinite(zt), zt, 0.0)
    er = np.where(np.sign(ztt) == sg[:, None], ztt * ztt, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        opp = np.where(tot > 0, np.where(sz == -sg[:, None], z2, 0.0).sum(axis=1) / tot, 0.0)
        rise = np.where(E > 0, np.where(sgn > 0, e, 0.0).sum(axis=1) / E, np.nan)
        raw = np.where(E > 0, er.sum(axis=1) / E, np.nan)
        sh0 = np.where(E > 0, np.where(kind == 0, e, 0.0).sum(axis=1) / E, 0.0)
        sh1 = np.where(E > 0, np.where(kind == 1, e, 0.0).sum(axis=1) / E, 0.0)
    carry = e >= CARRY_Z2
    score = np.where(e > 0, np.abs(zz), -1.0)
    kb = np.argmax(score, axis=1)
    kb = np.where(score[np.arange(m), kb] >= 0, kb, -1) if m else kb
    zb = np.where(kb >= 0, z[np.arange(m), np.maximum(kb, 0)], np.nan) if m else np.zeros(0)
    return {"z2_signed_sum": ssum, "opp_share": opp, "rise_share": rise, "raw_share": raw, "sh_none": sh0,
            "sh_line": sh1, "n_carry": carry.sum(axis=1), "n_carry_none": (carry & (kind == 0)).sum(axis=1),
            "n_carry_line": (carry & (kind == 1)).sum(axis=1), "k_best": kb, "z_best": zb}


def _resp_stats(c, t, W, low, other, Lab):
    K, m, C = c.K, t.size, Lab.shape[1]
    stat = np.full((m, C), np.nan)
    stat_t = np.full((m, C), np.nan)
    zobs = np.full((m, K), np.nan)
    zobs_t = np.full((m, K), np.nan)
    for b0 in range(0, m, RESP_BLOCK):
        b1 = min(m, b0 + RESP_BLOCK)
        tb = t[b0:b1]
        for src, st, zo in ((c.resp_adj, stat, zobs), (c.resp_z, stat_t, zobs_t)):
            V = src[tb][:, :, W].reshape(-1, W.size)
            _d, z, _na, _nb = _contrast(V, np.isfinite(V), Lab)
            z = z.reshape(b1 - b0, K, C)
            z2 = z * z
            alln = np.isnan(z2).all(axis=1)
            st[b0:b1] = np.where(alln, np.nan, np.where(np.isnan(z2), 0.0, z2).sum(axis=1))
            zo[b0:b1] = z[:, :, 0]
    cols = {}
    rm = c.resp_mean[t][:, W]
    cols["D"], nl, no = _mean_diff(rm, np.isfinite(rm), low, other)
    cols["n_low_used"], cols["n_other_used"] = nl, no
    for name, src in (("D_uncorrected", c.resp_mean_unc), ("D_unclipped", c.resp_mean_unclipped)):
        v = src[t][:, W]
        cols[name] = _mean_diff(v, np.isfinite(v), low, other)[0]
    cols["n_slots"] = np.isfinite(zobs).sum(axis=1)
    cols["n_clipped"] = c.clipped[t][:, :, W].sum(axis=(1, 2)) if m else np.zeros(0, dtype=np.int64)
    sh = _slot_shares(zobs, zobs_t, c.sel_sign[t], c.adj_kind[t])
    cols.update(sh)
    kb = sh["k_best"]
    rr = np.full(m, np.nan)
    for i in np.flatnonzero(kb >= 0):
        s = c.resp_s[t[i], kb[i]][W].astype(np.float64)
        u = np.asarray(c.used[t[i], W], dtype=bool)        # the target's used lines (2.7)
        fl, fo = np.isfinite(s) & low & u, np.isfinite(s) & other & u
        if fl.any() and fo.any():
            den = s[fo].mean()
            if den != 0:
                rr[i] = s[fl].mean() / den
    cols["ref_ratio_best"] = rr
    bv = c.B[t][:, W]
    cols["base_D"] = _mean_diff(bv, np.ones(bv.shape, dtype=bool), low, other)[0]
    _target_side_cols(c, t, W, low, other, cols)
    return stat, stat_t, zobs, cols, (nl, no), (nl, no)


def _target_side_cols(c, t, W, low, other, cols):
    sw = c.side[t][:, W] == 1
    cols["n_low_target_low"] = (sw & low[None, :]).sum(axis=1)
    cols["n_other_target_low"] = (sw & other[None, :]).sum(axis=1)
    Am = np.zeros(c.L, dtype=bool)
    Am[W[low]] = True
    tl = c.side[t] == 1
    inter = (tl & Am[None, :]).sum(axis=1)
    uni = (tl | Am[None, :]).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        cols["coabsent_jaccard"] = np.where(uni > 0, inter / uni, 0.0)


def _base_stats(c, t, W, low, other, Lab):
    V = c.B[t][:, W]
    U = np.isfinite(V)
    _d, z, na, nb = _contrast_rows(V, U, Lab)
    del _d
    cols = {}
    cols["D"], nl, no = _mean_diff(V, U, low, other)
    cols["n_low_used"], cols["n_other_used"] = nl, no
    _target_side_cols(c, t, W, low, other, cols)
    return z, None, None, cols, (nl, no), None


def _dd_stats(V, Vt, W, low, other, Lab):
    Vw = V[:, W]
    U = np.isfinite(Vw)
    _d, z, na, nb = _contrast_rows(Vw, U, Lab)
    del _d
    cols = {}
    cols["D"], nl, no = _mean_diff(Vw, U, low, other)
    cols["n_low_used"], cols["n_other_used"] = nl, no
    Vtw = Vt[:, W]
    Ut = np.isfinite(Vtw)
    _dt, zt, nat, nbt = _contrast_rows(Vtw, Ut, Lab)
    del _dt
    cols["D_uncorrected"], nlt, not_ = _mean_diff(Vtw, Ut, low, other)
    return z, zt, None, cols, (nl, no), (nlt, not_)


def _p_block(T0, Tp, real, two, seed, n_arr_t):
    """lambda, the pooled null of the real class and the guarded p of every row (2.6 steps 4-8)."""
    nv = np.asarray(Tp[real], dtype=np.float64).ravel()
    nv = nv[np.isfinite(nv)]
    lam = _inflation(T0[real], nv)
    if two:
        np.abs(nv, out=nv)
    null = _Null(nv, two, seed, owned=True)
    del nv
    T = T0 / lam
    own = _own_counts(T0, Tp, two)
    lpp, lpe = null.log10_p(T)
    lp, lo, used = _guard(T0, Tp, lpp, n_arr_t, two, own)
    lpp1, _ = null.log10_p(T0)
    lp1, _, _ = _guard(T0, Tp, lpp1, n_arr_t, two, own)
    return {"T": T, "T_unscaled": T0, "log10_p": lp, "log10_p_unscaled": lp1, "log10_p_pooled": lpp,
            "log10_p_empirical": lpe, "log10_p_own": lo, "own_used": used}, lam, null


def _log10_n_arr(nl, no):
    """(n_arr_t, log10_n_arr) of every row from its used low-side and other-side line counts (2.6 step 7)."""
    n = _n_arr_vec(nl, no)
    with np.errstate(divide="ignore"):
        return n, np.where(n > 0, np.log10(np.maximum(n, 1.0)), np.nan)


def _test_set(c, A, B, kinds, targets, real, seed, null_seed, perms=None, strata=None):
    """The set test of 2.6 for one line set (low side A, other side B): {kind: columns}, {kind: summary} and the
    arrangement facts. targets[kind]: genes (response, baseline) or drug-doses (cells, selectivity); real[kind]: bool
    mask of the rows of the real class (they define lambda and the pooled null)."""
    W = np.union1d(A, B).astype(np.int64)
    low = np.isin(W, A)
    other = np.isin(W, B)
    stw = None if strata is None else np.asarray(strata)[W]
    Lab, n_arr, exact = _arrangements(low.astype(np.int8), seed, perms, stw)
    res, summ = {}, {}
    for kind in kinds:
        t = np.asarray(targets[kind], dtype=np.int64)
        two = kind != "response"
        if kind == "response":
            stat, stat_t, zobs, cols, used, used_t = _resp_stats(c, t, W, low, other, Lab)
        elif kind == "baseline":
            stat, stat_t, zobs, cols, used, used_t = _base_stats(c, t, W, low, other, Lab)
        elif kind == "cells":
            stat, stat_t, zobs, cols, used, used_t = _dd_stats(c.cells, c.cells_unc, W, low, other, Lab)
        else:
            stat, stat_t, zobs, cols, used, used_t = _dd_stats(c.selv, c.selv_unc, W, low, other, Lab)
        if kind != "response" and stat.shape[0] != t.size:
            stat = stat[t]
            stat_t = stat_t[t] if stat_t is not None else None
            cols = {k: np.asarray(v)[t] for k, v in cols.items()}
            used = tuple(np.asarray(u)[t] for u in used)
            used_t = tuple(np.asarray(u)[t] for u in used_t) if used_t is not None else None
        r = np.asarray(real[kind], dtype=bool)
        n_arr_t, cols["log10_n_arr"] = _log10_n_arr(*used)
        T0, Tp = _standardise(stat)
        pc, lam, null = _p_block(T0, Tp, r, two, null_seed(kind), n_arr_t)
        cols.update(pc)
        sm = {"n_tests": int(np.isfinite(pc["T"][r]).sum()), "lambda": lam, "n_null": null.n, "tail_u": null.u,
              "tail_shape": null.shape, "tail_scale": null.scale}
        if stat_t is not None:
            n_arr_tt = _log10_n_arr(*used_t)[0]
            Tt0, Tpt = _standardise(stat_t)
            pt, lam_t, _null_t = _p_block(Tt0, Tpt, r, two, null_seed(kind), n_arr_tt)
            cols["T_uncorrected"] = pt["T"]
            cols["log10_p_uncorrected"] = pt["log10_p"]
            sm["lambda_uncorrected"] = lam_t
        if zobs is not None:
            cols["_z"] = zobs
        res[kind] = cols
        summ[kind] = sm
    return res, summ, {"n_arr": n_arr, "exact": exact, "n_perms": Lab.shape[1] - 1}


def _q_set(lp, classes):
    """log10_q_set: BH over the rows of each class (float32 stored values)."""
    q = np.full(lp.shape, np.nan, dtype=np.float32)
    lp32 = np.asarray(lp, dtype=np.float32)
    for cl in np.unique(classes):
        m = classes == cl
        q[m] = _BH(lp32[m]).q(lp32[m])
    return q


_LATER = {"response": ("partner_of", "log10_q", "log10_q_uncorrected", "flagged_dd_share"),
          "baseline": ("partner_of", "log10_q")}
_DD_LATER = ("log10_q", "other_doses_n_q_lt", "log10_q_uncorrected")


def _spec_dtypes(rel, skip=()):
    sp = schema.spec_for(rel)
    return {cl.name: cl.dtype for cl in sp.columns if cl.name not in skip}


def _ordered_map(fn, items, workers):
    """fn over items in order with up to `workers` threads, a window of 2 x workers items in flight (results in
    item order; nothing depends on thread timing)."""
    items = list(items)
    if workers <= 1 or len(items) <= 1:
        for it in items:
            yield fn(it)
        return
    with ThreadPoolExecutor(max_workers=workers) as ex:
        win = 2 * workers
        futs = [ex.submit(fn, it) for it in items[:win]]
        nxt = win
        for i in range(len(items)):
            r = futs[i].result()
            futs[i] = None
            if nxt < len(items):
                futs.append(ex.submit(fn, items[nxt]))
                nxt += 1
            yield r


def _set_rows(s):
    """(targets, roles, real mask) of one set: its targets and control targets, target ascending."""
    t, role = s.targets
    if s.control.size:
        t = np.concatenate([t, s.control])
        role = np.concatenate([role, np.full(s.control.size, 2, dtype=np.int8)])
        o = np.argsort(t, kind="stable")
        t, role = t[o], role[o]
    return t, role, role != 2


def _run_one_set(c, cs):
    s = c.sets[cs]
    t, role, real = _set_rows(s)
    n_a, n_b = int(s.A.size), int(s.B.size)
    seed = keys.label_free_seed("comparisons.arrangements", cs, n_a, n_b)

    def null_seed(kind):
        return keys.label_free_seed("comparisons.null_subsample", cs, KIND_CODE[kind])
    dd = np.arange(c.D, dtype=np.int64)
    targets = {"response": t, "baseline": t, "cells": dd, "selectivity": dd}
    reals = {"response": real, "baseline": real, "cells": np.ones(c.D, bool), "selectivity": np.ones(c.D, bool)}
    res, summ, arr = _test_set(c, s.A, s.B, KINDS, targets, reals, seed, null_seed)
    cls = role.astype(np.int64)
    for kind in GENE_KINDS:
        res[kind]["log10_q_set"] = _q_set(res[kind]["log10_p"], np.where(cls == 2, 2, 0))
        res[kind]["cset"] = np.full(t.size, cs, dtype=np.int32)
        res[kind]["target"] = t
        res[kind]["target_role"] = role
    for kind in DD_KINDS:
        res[kind]["log10_q_set"] = _q_set(res[kind]["log10_p"], np.zeros(c.D, dtype=np.int64))
    return cs, res, summ, arr


def _phase_set_tests(c):
    G, D, K, S = c.G, c.D, c.K, c.S
    c.R = {k: int(c.set_rows.sum()) for k in GENE_KINDS}
    c.tmp = {k: _Cols(c.out, ROW_STEM[k], _spec_dtypes(f"{CM}/{ROW_STEM[k]}.parquet", _LATER[k]))
             for k in GENE_KINDS}
    zw = _NpyBlockWriter(c.out, f"{CM}/set_tests_response_slots/z.npy", (c.R["response"], K), np.float32)
    ddw = {}
    for kind in DD_KINDS:
        for cl in schema.specs_for_stage(STAGE):
            stem = f"{CM}/{DD_STEM[kind]}/"
            if cl.path.startswith(stem) and cl.path.endswith(".npy"):
                unit = cl.path[len(stem):-4]
                if unit not in _DD_LATER:
                    ddw[(kind, unit)] = _NpyBlockWriter(c.out, cl.path, (S, D), cl.columns[0].dtype)
    c.summ = [None] * S
    c.arr = [None] * S
    try:
        low = range(c.S0)
        rnd = range(c.S0, S)
        it = itertools.chain(_ordered_map(lambda cs: _run_one_set(c, cs), low, THREADS),
                             _ordered_map(lambda cs: _run_one_set(c, cs), rnd, 1))
        for cs, res, summ, arr in it:
            for kind in GENE_KINDS:
                r = res[kind]
                c.tmp[kind].append({k: r[k] for k in c.tmp[kind].dtypes})
            zw.write(res["response"]["_z"])
            for (kind, unit), w in ddw.items():
                w.write(np.asarray(res[kind][unit]).reshape(1, D))
            c.summ[cs] = summ
            c.arr[cs] = arr
        zw.close()
        for w in ddw.values():
            w.close()
    except BaseException:
        zw.abort()
        for w in ddw.values():
            w.abort()
        for t in c.tmp.values():
            t.discard()
        raise
    for t in c.tmp.values():
        t.finish()


# ============================================================================= F families (2.1, 2.10)
_FAM = ("lowcount", "control", "random")


def _fam_record(bh, lp, q, q_cut):
    return {"m": bh.m, "log10_p_cut": bh.cut(q_cut), "n_q_lt": int(np.sum(q < math.log10(q_cut)))}


def _poisson_upper(k):
    from scipy import stats
    return float(stats.chi2.ppf(0.975, 2 * (int(k) + 1)) / 2.0)


def _phase_families(c):
    qc = c.q_cut
    lc = math.log10(qc)
    S, S0, D = c.S, c.S0, c.D
    c.families = {}
    c.cuts = {}
    c.counts = {k: {} for k in KINDS}
    c.fam_rows = {}
    c.target_rows = {}
    for kind in GENE_KINDS:
        tmp = c.tmp[kind]
        R = tmp.rows
        role = tmp.read("target_role", 0, R)
        cset = tmp.read("cset", 0, R).astype(np.int64)
        fam = np.where(role == 2, 1, np.where(role == 3, 2, 0))
        recs = {}
        for col, qcol, suf in (("log10_p", "log10_q", ""), ("log10_p_uncorrected", "log10_q_uncorrected",
                                                              "_uncorrected")):
            if col not in tmp.dtypes:
                continue
            lp = tmp.read(col, 0, R)
            q = np.full(R, np.nan, dtype=np.float32)
            for fi, name in enumerate(_FAM):
                m = fam == fi
                bh = _BH(lp[m])
                q[m] = bh.q(lp[m])
                recs[name + suf] = _fam_record(bh, lp[m], q[m], qc)
            tmp.rewrite(qcol, q, np.float32)
        c.families[ROW_STEM[kind]] = recs
        c.cuts[kind] = {n: recs[n]["log10_p_cut"] for n in _FAM}
        lp = tmp.read("log10_p", 0, R)
        q = tmp.read("log10_q", 0, R)
        qs = tmp.read("log10_q_set", 0, R)
        T = tmp.read("T", 0, R)
        realrow = role != 2
        cut_row = np.where(role == 3, c.cuts[kind]["random"], c.cuts[kind]["lowcount"])
        cnt = c.counts[kind]
        cnt["n_q_lt"] = np.bincount(cset[realrow & (q < lc)], minlength=S)
        cnt["n_q_set_lt"] = np.bincount(cset[realrow & (qs < lc)], minlength=S)
        cnt["n_at_cut"] = np.bincount(cset[realrow & (lp <= cut_row)], minlength=S)
        cnt["n_tests"] = np.bincount(cset[realrow & np.isfinite(T)], minlength=S)
        if kind == "response":
            qu = tmp.read("log10_q_uncorrected", 0, R)
            cnt["n_q_uncorrected_lt"] = np.bincount(cset[realrow & (qu < lc)], minlength=S)
        c.fam_rows[kind] = (role, cset, lp, T)
        c.target_rows[kind] = (tmp.read("target", 0, R).astype(np.int64), q)
    for kind in DD_KINDS:
        stem = f"{CM}/{DD_STEM[kind]}"
        recs = {}
        for col, qcol, suf in (("log10_p", "log10_q", ""), ("log10_p_uncorrected", "log10_q_uncorrected",
                                                              "_uncorrected")):
            lp = _load_small(_path(c.out, f"{stem}/{col}.npy"))
            q = np.full(lp.shape, np.nan, dtype=np.float32)
            for name, sl in (("lowcount", slice(0, S0)), ("random", slice(S0, S))):
                bh = _BH(lp[sl])
                q[sl] = bh.q(lp[sl])
                recs[name + suf] = _fam_record(bh, lp[sl], q[sl], qc)
            _write_npy(c.out, f"{stem}/{qcol}.npy", q)
            if not suf:
                lpm, qm = lp, q
        c.families[DD_STEM[kind]] = recs
        c.cuts[kind] = {"lowcount": recs["lowcount"]["log10_p_cut"], "random": recs["random"]["log10_p_cut"]}
        hit = qm < lc
        other = np.zeros((S, D), dtype=np.int8)
        for i in range(S):
            per = np.bincount(c.dd_drug[hit[i]], minlength=int(c.dd_drug.max()) + 1 if D else 0)
            other[i] = (per[c.dd_drug] - hit[i]).astype(np.int8)
        _write_npy(c.out, f"{stem}/other_doses_n_q_lt.npy", other)
        T = _load_small(_path(c.out, f"{stem}/T.npy"))
        qs = _load_small(_path(c.out, f"{stem}/log10_q_set.npy"))
        qu = _load_small(_path(c.out, f"{stem}/log10_q_uncorrected.npy"))
        cut_row = np.where(np.arange(S) >= S0, c.cuts[kind]["random"], c.cuts[kind]["lowcount"])[:, None]
        cnt = c.counts[kind]
        cnt["n_q_lt"] = hit.sum(axis=1)
        cnt["n_q_set_lt"] = (qs < lc).sum(axis=1)
        cnt["n_at_cut"] = (lpm <= cut_row).sum(axis=1)
        cnt["n_tests"] = np.isfinite(T).sum(axis=1)
        cnt["n_q_uncorrected_lt"] = (qu < lc).sum(axis=1)
        c.fam_rows[kind] = (lpm, T, hit)
    _controls(c)
    _target_counts(c)


def _target_counts(c):
    """The per-gene and per-drug-dose counts of genes.parquet and drugdoses.parquet taken from the family rows,
    which are then released (no set-test row array is held through phase G; 40-comparisons 3.1)."""
    G, S0 = c.G, c.S0
    lc = math.log10(c.q_cut)
    c.dd_q_counts = {"cells_n_q_lt": c.fam_rows["cells"][2][:S0].sum(axis=0).astype(np.int32),
                     "sel_n_q_lt": c.fam_rows["selectivity"][2][:S0].sum(axis=0).astype(np.int32)}
    g = {}
    for kind in GENE_KINDS:
        role, cset, _lp, T = c.fam_rows[kind]
        tgt, q = c.target_rows[kind]
        m = (role <= 1) & np.isfinite(T)
        g[f"{kind}_n_tests_as_target"] = np.bincount(tgt[m], minlength=G).astype(np.int32)
        g[f"{kind}_n_q_lt_as_target"] = np.bincount(tgt[m & (q < lc)], minlength=G).astype(np.int32)
        best = np.full(G, np.nan, dtype=np.float32)
        bcs = np.full(G, -1, dtype=np.int32)
        idx = np.flatnonzero(m & np.isfinite(q))
        if idx.size:
            o = np.lexsort((cset[idx], q[idx], tgt[idx]))
            idx = idx[o]
            first = np.concatenate([[True], tgt[idx][1:] != tgt[idx][:-1]])
            best[tgt[idx][first]] = q[idx][first]
            bcs[tgt[idx][first]] = cset[idx][first]
        g[f"{kind}_best_log10_q_as_target"] = best
        g[f"{kind}_best_cset_as_target"] = bcs
    c.gene_target_cols = g
    c.fam_rows = c.target_rows = None


def _controls(c):
    """controls.json and the per-set expected counts (2.10)."""
    S, S0 = c.S, c.S0
    ctl = {"control_targets": {"bins": list(BIN_NAMES)}, "random_sets": {}}
    for kind in GENE_KINDS:
        role, cset, lp, _T = c.fam_rows[kind]
        cut = c.cuts[kind]["lowcount"]
        rec = {k: [] for k in ("sets", "tests", "at_cut", "rate", "partner_tests", "partner_at_cut", "partner_rate",
                               "nonspecific_share")}
        cs_bin = np.full(S, -1)
        cs_bin[:S0] = c.bins[:S0]
        is_ctl = np.zeros(S, dtype=bool)
        is_ctl[c.control_sets] = True
        fin = np.isfinite(lp)
        at = fin & (lp <= cut)
        for b in range(len(BIN_NAMES)):
            sets_b = is_ctl & (cs_bin == b)
            rb = sets_b[cset]
            ct = rb & (role == 2)
            pt = rb & (role <= 1)
            tests, atc = int((ct & fin).sum()), int((ct & at).sum())
            ptests, patc = int((pt & fin).sum()), int((pt & at).sum())
            rate = atc / tests if tests else None
            prate = patc / ptests if ptests else None
            rec["sets"].append(int(sets_b.sum()))
            rec["tests"].append(tests)
            rec["at_cut"].append(atc)
            rec["rate"].append(rate)
            rec["partner_tests"].append(ptests)
            rec["partner_at_cut"].append(patc)
            rec["partner_rate"].append(prate)
            rec["nonspecific_share"].append(rate / prate if (rate is not None and prate) else None)
        ctl["control_targets"][kind] = rec
    c.expected = {}
    for kind in KINDS:
        if kind in GENE_KINDS:
            role, cset, lp, T = c.fam_rows[kind]
            rr = role == 3
            tests = int((rr & np.isfinite(lp)).sum())
            atc = int((rr & np.isfinite(lp) & (lp <= c.cuts[kind]["lowcount"])).sum())
            low_tested = int(np.unique(cset[(role <= 1) & np.isfinite(T)]).size)
        else:
            lpm, T, _hit = c.fam_rows[kind]
            rl = lpm[S0:]
            tests = int(np.isfinite(rl).sum())
            atc = int((np.isfinite(rl) & (rl <= c.cuts[kind]["lowcount"])).sum())
            low_tested = int((np.isfinite(T[:S0]).sum(axis=1) > 0).sum())
        n_rs = S - S0
        up = _poisson_upper(atc)
        rpt = atc / tests if tests else None
        rps = atc / n_rs if n_rs else None
        ups = up / n_rs if n_rs else None
        ctl["random_sets"][kind] = {
            "sets": n_rs, "tests": tests, "at_cut": atc, "rate_per_test": rpt, "rate_per_set": rps,
            "upper_per_set": ups, "lowcount_sets_tested": low_tested,
            "expected_at_cut": None if rps is None else rps * low_tested,
            "expected_at_cut_upper": None if ups is None else ups * low_tested}
        cnt = c.counts[kind]
        n_t = cnt["n_tests"].astype(np.float64)
        e = np.full(S, np.nan)
        eu = np.full(S, np.nan)
        if rpt is not None:
            e[:S0] = rpt * n_t[:S0]
            eu[:S0] = up / tests * n_t[:S0]
        nac = cnt["n_at_cut"].astype(np.float64)
        with np.errstate(invalid="ignore", divide="ignore"):
            fs = np.where(nac > 0, np.minimum(1.0, e / nac), np.nan)
            fsu = np.where(nac > 0, np.minimum(1.0, eu / nac), np.nan)
        fs[S0:] = np.nan
        fsu[S0:] = np.nan
        c.expected[kind] = (e, eu, fs, fsu)
    c.controls = ctl
    common.write_json(ctl, _path(c.out, f"{CM}/controls.json"))


# ============================================================================= flag functions (section 5)
def _flag_mask(out, fid):
    """The mask of a registry flag of an earlier stage (a flag unit read); its absence stops the stage, naming the
    file and the stage that writes it (no fallback to other flags)."""
    rel = f"{flags.flag_folder(fid)}/{fid}.npy"
    if not os.path.exists(_path(out, rel)):
        raise SystemExit(f"comparisons: flag file {rel} is missing; it is written by the stage "
                         f"{flags.entry(fid).stage} (run that stage first)")
    return np.asarray(flags.read_mask(out, fid), dtype=bool)


def _flagged_dd(out, D):
    """Drug-doses with at least one dd-level registry flag of core or tables set (flags.read_mask)."""
    m = np.zeros(D, dtype=bool)
    for fid, e in sorted(flags.registry().items()):
        if tuple(e.level) == ("dd",) and e.stage in DD_FLAG_STAGES:
            v = _flag_mask(out, fid)
            if v is not None and v.shape == (D,):
                m |= v
    return m


def flag_slots(out, values):
    """F1 slot_pooled_z_zero_or_nan at (gene, kslot): selected_dd >= 0 and (selected_z == 0 or NaN)."""
    sd = np.asarray(values["selected_dd"])
    sz = np.asarray(values["selected_z"], dtype=np.float64)
    with np.errstate(invalid="ignore"):
        return {"slot_pooled_z_zero_or_nan": (sd >= 0) & ((sz == 0) | np.isnan(sz))}


def flag_resp_tests(out, values, cache=None):
    """F2-F11 at cmp_resp_test for a block of rows, and the tally flagged_dd_share (sum of e_k at slots whose
    drug-dose carries a dd-level flag of core or tables / sum of e_k). values: the block's columns, 'z' (rows x K
    observed slot z), 'sel_dd' (rows x K selected drug-doses of the targets), 'n_low', 'n_other' (set sides), 'D'
    (drug-doses). Returns {"masks": {id: bool rows}, "flagged_dd_share": float32 rows}."""
    cache = {} if cache is None else cache
    if "flagged_dd" not in cache:
        cache["flagged_dd"] = _flagged_dd(out, int(values["D"]))
    fdd = cache["flagged_dd"]
    v = {k: np.asarray(x) for k, x in values.items() if k not in ("D", "partner_of")}
    z = np.asarray(v["z"], dtype=np.float64)
    zz = np.where(np.isfinite(z), z, 0.0)
    sg = np.sign((zz * np.abs(zz)).sum(axis=1)) if z.size else np.zeros(z.shape[0])
    e = np.where(np.sign(zz) == sg[:, None], zz * zz, 0.0)
    E = e.sum(axis=1)
    sd = np.asarray(v["sel_dd"])
    fl = np.where(sd >= 0, fdd[np.maximum(sd, 0)], False) if fdd.size else np.zeros(sd.shape, dtype=bool)
    with np.errstate(invalid="ignore", divide="ignore"):
        share = np.where(E > 0, np.where(fl, e, 0.0).sum(axis=1) / E, np.nan).astype(np.float32)
        f = lambda fid, k: flags.threshold(fid, k)  # noqa: E731
        m = {
            "resp_test_ref_ratio_outside": (v["ref_ratio_best"] < f("resp_test_ref_ratio_outside", "ratio_low")) |
            (v["ref_ratio_best"] > f("resp_test_ref_ratio_outside", "ratio_high")),
            "resp_test_uncorrected_share_ge": v["sh_none"] >= f("resp_test_uncorrected_share_ge", "share_min"),
            "resp_test_linewide_share_ge": (v["n_carry_line"] > 0) &
            (v["sh_line"] >= f("resp_test_linewide_share_ge", "share_min")),
            "resp_test_raw_share_lt": v["raw_share"] < f("resp_test_raw_share_lt", "share_max"),
            "resp_test_flagged_dd_share_ge": share >= f("resp_test_flagged_dd_share_ge", "share_min"),
            "resp_test_opposite_share_ge": v["opp_share"] >= f("resp_test_opposite_share_ge", "share_min"),
            "resp_test_rise_share_between": (v["rise_share"] >= f("resp_test_rise_share_between", "mixed")) &
            (v["rise_share"] <= 1 - f("resp_test_rise_share_between", "mixed")),
            "resp_test_base_diff_ge": (v["z2_signed_sum"] > 0) &
            (v["base_D"] >= f("resp_test_base_diff_ge", "log2_min")),
            "resp_test_lines_used_share_lt":
                (v["n_low_used"] < f("resp_test_lines_used_share_lt", "used_frac") * v["n_low"]) |
                (v["n_other_used"] < f("resp_test_lines_used_share_lt", "used_frac") * v["n_other"]),
            "resp_test_side_lines_lt": (v["n_low_used"] < f("resp_test_side_lines_lt", "n_min")) |
            (v["n_other_used"] < f("resp_test_side_lines_lt", "n_min")),
        }
    return {"masks": {k: np.asarray(x, dtype=bool) for k, x in m.items()}, "flagged_dd_share": share}


def flag_base_tests(out, values):
    """F12 base_test_target_low_share_gt at cmp_base_test."""
    with np.errstate(invalid="ignore"):
        return {"base_test_target_low_share_gt": np.asarray(values["n_low_target_low"]) >
                flags.threshold("base_test_target_low_share_gt", "share_max") *
                np.asarray(values["n_low_used"], dtype=np.float64)}


def flag_sets(out, values):
    """F13-F15 at cset and the tallies n_low_lines_cells_flagged / n_other_lines_cells_flagged (core's line flags
    line_cells_lt_frac_median_line, line_cells_lt_min_line_cells). values: n_overlap_sets, level_ratio, n_low,
    n_other, lines_low, lines_other (lists), L."""
    L = int(values["L"])
    lm = np.zeros(L, dtype=bool)
    for fid in LINE_FLAGS:
        v = _flag_mask(out, fid)
        if v is not None and v.shape == (L,):
            lm |= v
    nl = np.array([int(lm[np.asarray(a, dtype=np.int64)].sum()) for a in values["lines_low"]], dtype=np.int16)
    no = np.array([int(lm[np.asarray(a, dtype=np.int64)].sum()) for a in values["lines_other"]], dtype=np.int16)
    f = lambda fid, k: flags.threshold(fid, k)  # noqa: E731
    with np.errstate(invalid="ignore"):
        m = {"set_overlapping_sets_gt": np.asarray(values["n_overlap_sets"]) > f("set_overlapping_sets_gt", "n_max"),
             "set_level_ratio_gt": np.asarray(values["level_ratio"], dtype=np.float64) >
             f("set_level_ratio_gt", "ratio_max"),
             "set_side_lines_lt": (np.asarray(values["n_low"]) < f("set_side_lines_lt", "n_min")) |
             (np.asarray(values["n_other"]) < f("set_side_lines_lt", "n_min"))}
    return {"masks": m, "n_low_lines_cells_flagged": nl, "n_other_lines_cells_flagged": no}


def flag_dd_tests(out, values):
    """F16, F17 at (cset, dd): fewer than n_min used lines on a side in set_tests_cells / set_tests_selectivity."""
    res = {}
    for fid, kind in (("cells_test_side_lines_lt", "cells"), ("sel_test_side_lines_lt", "selectivity")):
        nl = np.asarray(values[f"{kind}_n_low_used"])
        no = np.asarray(values[f"{kind}_n_other_used"])
        res[fid] = (nl < flags.threshold(fid, "n_min")) | (no < flags.threshold(fid, "n_min"))
    return res


def flag_drugdoses(out, values):
    """F18 dd_cells_var_p_ge at dd and the tally n_sel_lines (lines with tables' dl_sel_z_ge_and_n_genes_ge)."""
    D, L = int(values["D"]), int(values["L"])
    v = _flag_mask(out, SEL_LINE_FLAG)
    n_sel = v.reshape(D, L).sum(axis=1).astype(np.int16) if v is not None and v.size == D * L \
        else np.zeros(D, dtype=np.int16)
    with np.errstate(invalid="ignore"):
        m = np.asarray(values["log10_p_cells_var"], dtype=np.float64) >= \
            _log10_thr(flags.threshold("dd_cells_var_p_ge", "p_min"))
    return {"masks": {"dd_cells_var_p_ge": m}, "n_sel_lines": n_sel}


def flag_lines(out, values):
    """The ids of core's line-level flags set per line (lines.parquet flags)."""
    L = int(values["L"])
    masks = {}
    for fid, e in sorted(flags.registry().items()):
        if tuple(e.level) == ("line",) and e.stage in ("build", "effects", "tensor"):
            v = _flag_mask(out, fid)
            if v is not None and v.shape == (L,):
                masks[fid] = v
    return {"ids": _flag_ids(masks, L)}


def flag_level_pairs(out, values):
    """F19, F20 at cmp_level_pair for a block of rows."""
    n = np.asarray(values["n"])
    r = np.asarray(values["r"], dtype=np.float64)
    rs = np.asarray(values["r_swapped"], dtype=np.float64)
    pd_ = np.asarray(values["log10_p_r_diff"], dtype=np.float64)
    with np.errstate(invalid="ignore"):
        return {"level_pair_n_lt": n < flags.threshold("level_pair_n_lt", "n_min"),
                "level_pair_abs_r_gt_swapped_p_lt": (np.abs(r) > np.abs(rs)) &
                (pd_ < _log10_thr(flags.threshold("level_pair_abs_r_gt_swapped_p_lt", "p_max")))}


def flag_level_dd(out, values):
    """F21 level_dd_n_lt at (gene, dd)."""
    return {"level_dd_n_lt": np.asarray(values["n"]) < flags.threshold("level_dd_n_lt", "n_min")}


def _log10_thr(v):
    """log10 of a threshold; NaN for a threshold <= 0 (the extreme test mode), so its comparisons are false."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return float(np.log10(np.float64(v))) if v > 0 else float("nan")


def _flag_ids(masks, n):
    """The flags column (registry ids set per row, ';'-joined) of the masks {id: bool rows} (a flag unit writer)."""
    return flags.ids_column(masks) if masks else np.full(n, "", dtype=object)


def _tally(rec, fid, final):
    final = np.asarray(final, dtype=bool)
    rec[fid] = {"n_set": int(final.sum()), "n_positions": int(final.size)}


# ============================================================================= table writers (F, H)
def _row_groups(set_rows):
    """Whole sets per row group, a new group before a set that would bring it above ROW_GROUP_ROWS (counts only)."""
    groups, cur, n = [], [], 0
    for cs, r in enumerate(np.asarray(set_rows).tolist()):
        if cur and n + r > ROW_GROUP_ROWS:
            groups.append(cur)
            cur, n = [], 0
        cur.append(cs)
        n += r
    if cur:
        groups.append(cur)
    return groups


def _partner_of(c, cs, t):
    s = c.sets[cs]
    if s.kind != 0 or not s.genes.size:
        return [np.zeros(0, dtype=np.int32) for _ in range(t.size)]
    mp = {}
    for g in s.genes.tolist():
        for p in _partners(c, g).tolist():
            mp.setdefault(p, []).append(g)
    return [np.asarray(mp.get(x, []), dtype=np.int32) for x in t.tolist()]


def _write_set_tables(c):
    off = np.concatenate([[0], np.cumsum(c.set_rows)])
    groups = _row_groups(c.set_rows)
    n_low = np.array([s.A.size for s in c.sets])
    n_oth = np.array([s.B.size for s in c.sets])
    cache = {}
    for kind in GENE_KINDS:
        stem = ROW_STEM[kind]
        rel = f"{CM}/{stem}.parquet"
        spec = schema.spec_for(rel)
        names = [cl.name for cl in spec.columns]
        tmp = c.tmp[kind]
        masks = {}
        zr = _NpyBlockReader(_path(c.out, f"{CM}/set_tests_response_slots/z.npy")) if kind == "response" else None
        try:
            with common.PartWriter(c.out, rel, key="cset") as w:
                for grp in groups:
                    r0, r1 = int(off[grp[0]]), int(off[grp[-1] + 1])
                    cols = {k: tmp.read(k, r0, r1) for k in tmp.dtypes}
                    po = []
                    for cs in grp:
                        a, b = int(off[cs]) - r0, int(off[cs + 1]) - r0
                        po.extend(_partner_of(c, cs, cols["target"][a:b].astype(np.int64)))
                    cols["partner_of"] = po
                    cset = cols["cset"].astype(np.int64)
                    if kind == "response":                 # the row flags by blocks of _FLAG_ROWS rows (row-wise)
                        bm, share = {}, []
                        for f0 in range(0, r1 - r0, _FLAG_ROWS):
                            f1 = min(r1 - r0, f0 + _FLAG_ROWS)
                            sub = {k: v[f0:f1] for k, v in cols.items() if k != "partner_of"}
                            fr = flag_resp_tests(c.out, {**sub, "z": zr.rows(r0 + f0, r0 + f1),
                                                         "sel_dd": c.sel_dd[sub["target"].astype(np.int64)],
                                                         "n_low": n_low[cset[f0:f1]], "n_other": n_oth[cset[f0:f1]],
                                                         "D": c.D}, cache)
                            share.append(fr["flagged_dd_share"])
                            for k, v in fr["masks"].items():
                                bm.setdefault(k, []).append(v)
                        cols["flagged_dd_share"] = np.concatenate(share) if share else np.zeros(0, np.float32)
                        bm = {k: np.concatenate(v) for k, v in bm.items()}
                        del share, sub, fr
                    else:
                        bm = flag_base_tests(c.out, cols)
                    for k, v in bm.items():
                        masks.setdefault(k, []).append(v)
                    df = pd.DataFrame({n: (cols[n] if n == "partner_of" else
                                           np.asarray(cols[n]).astype(schema.pandas_dtype(
                                               next(cl.dtype for cl in spec.columns if cl.name == n))))
                                       for n in names})
                    for cl in spec.columns:
                        if cl.role not in schema.FLAG_ROLES:
                            _nan_count(c.nan_counts, rel, cl.name, df[cl.name].to_numpy()) \
                                if df[cl.name].dtype.kind == "f" else None
                    w.write(df)
        finally:
            tmp.discard()
        for fid, parts in masks.items():
            m = np.concatenate(parts) if parts else np.zeros(0, dtype=bool)
            _tally(c.tallies, fid, flags.write(c.out, fid, m))
    c.R_written = {k: int(off[-1]) for k in GENE_KINDS}


def _write_line_sets(c, provisional=False):
    S, S0 = c.S, c.S0
    sets = c.sets
    col = {
        "cset": np.arange(S, dtype=np.int32),
        "set_kind": np.array([s.kind for s in sets], dtype=np.int8),
        "lines_low": [s.A.astype(np.int32) for s in sets],
        "lines_other": [s.B.astype(np.int32) for s in sets],
        "n_low": np.array([s.A.size for s in sets], dtype=np.int16),
        "n_other": np.array([s.B.size for s in sets], dtype=np.int16),
        "n_between": np.array([c.L - s.A.size - s.B.size for s in sets], dtype=np.int16),
        "genes": [s.genes.astype(np.int32) for s in sets],
        "n_genes": np.array([s.genes.size for s in sets], dtype=np.int32),
        "n_partner_targets": np.array([int((s.targets[1] == 0).sum()) for s in sets], dtype=np.int32),
        "level_ratio": c.level_ratio,
        "n_overlap_sets": np.concatenate([c.n_ov, np.zeros(S - S0, np.int32)]).astype(np.int32),
        "max_jaccard": np.concatenate([c.max_jac, np.zeros(S - S0, np.float32)]).astype(np.float32),
        "n_sets_sharing_lines": np.concatenate([c.n_share, np.zeros(S - S0, np.int32)]).astype(np.int32),
        "overlap_bin": np.concatenate([c.bins[:S0], np.zeros(S - S0, np.int8)]).astype(np.int8),
        "is_control_set": np.array([s.is_control for s in sets], dtype=bool),
        "random_draw": np.array([s.random_draw for s in sets], dtype=np.int16),
        "random_max_abs_phi": np.array([s.random_phi for s in sets], dtype=np.float32),
    }
    if provisional:
        n_arr = np.array([_n_arr(s.A.size + s.B.size, s.A.size) for s in sets], dtype=np.float64)
        exact = n_arr - 1 <= PERMS
        n_perms = np.where(exact, n_arr - 1, PERMS)
    else:
        n_arr = np.array([a["n_arr"] for a in c.arr], dtype=np.float64)
        exact = np.array([a["exact"] for a in c.arr], dtype=bool)
        n_perms = np.array([a["n_perms"] for a in c.arr])
    col["n_arrangements"] = n_arr
    col["exact"] = exact
    col["n_perms"] = n_perms.astype(np.int16)
    if provisional:
        col["n_low_lines_cells_flagged"] = np.zeros(S, np.int16)
        col["n_other_lines_cells_flagged"] = np.zeros(S, np.int16)
    else:
        fs = flag_sets(c.out, {**col, "L": c.L})
        col["n_low_lines_cells_flagged"] = fs["n_low_lines_cells_flagged"]
        col["n_other_lines_cells_flagged"] = fs["n_other_lines_cells_flagged"]
    for kind in KINDS:
        if provisional:
            z32 = np.zeros(S, np.int32)
            nan32 = np.full(S, np.nan, np.float32)
            vals = {"n_tests": z32, "lambda": nan32, "n_null": z32, "tail_u": nan32, "tail_shape": nan32,
                    "tail_scale": nan32, "n_q_lt": z32, "n_q_set_lt": z32, "n_at_cut": z32,
                    "expected_at_cut": nan32, "false_share": nan32, "false_share_upper": nan32}
        else:
            sm = [c.summ[i][kind] for i in range(S)]
            cnt = c.counts[kind]
            e, eu, fs_, fsu = c.expected[kind]
            vals = {"n_tests": cnt["n_tests"], "lambda": [x["lambda"] for x in sm],
                    "n_null": [x["n_null"] for x in sm], "tail_u": [x["tail_u"] for x in sm],
                    "tail_shape": [x["tail_shape"] for x in sm], "tail_scale": [x["tail_scale"] for x in sm],
                    "n_q_lt": cnt["n_q_lt"], "n_q_set_lt": cnt["n_q_set_lt"], "n_at_cut": cnt["n_at_cut"],
                    "expected_at_cut": e, "false_share": fs_, "false_share_upper": fsu}
        for k, v in vals.items():
            dt = np.int32 if k in ("n_tests", "n_null", "n_q_lt", "n_q_set_lt", "n_at_cut") else np.float32
            col[f"{kind}_{k}"] = np.asarray(v, dtype=dt)
    for kind in TWIN_KINDS:
        if provisional:
            col[f"{kind}_lambda_uncorrected"] = np.full(S, np.nan, np.float32)
            col[f"{kind}_n_q_uncorrected_lt"] = np.zeros(S, np.int32)
        else:
            col[f"{kind}_lambda_uncorrected"] = np.array([c.summ[i][kind]["lambda_uncorrected"] for i in range(S)],
                                                         dtype=np.float32)
            col[f"{kind}_n_q_uncorrected_lt"] = np.asarray(c.counts[kind]["n_q_uncorrected_lt"], dtype=np.int32)
    if provisional:
        col["flags"] = np.full(S, "", dtype=object)
    else:
        masks = {}
        for fid, m in fs["masks"].items():
            final = flags.write(c.out, fid, m, fields={k: col[k] for k in flags.entry(fid).fields})
            _tally(c.tallies, fid, final)
            masks[fid] = final
        col["flags"] = _flag_ids(masks, S)
    rel = f"{CM}/line_sets.parquet"
    spec = schema.spec_for(rel)
    df = pd.DataFrame({cl.name: col[cl.name] for cl in spec.columns})
    if not provisional:
        for cl in spec.columns:
            if cl.role not in schema.FLAG_ROLES and df[cl.name].dtype.kind == "f":
                _nan_count(c.nan_counts, rel, cl.name, df[cl.name].to_numpy())
    common.write_table(df, c.out, rel)
    if provisional:
        ov = pd.DataFrame(c.overlap_rows)
        ov = ov.astype({"cset": np.int32, "cset_b": np.int32, "n_shared": np.int16, "jaccard": np.float32})
        common.write_table(ov[["cset", "cset_b", "n_shared", "jaccard"]], c.out, f"{CM}/set_overlaps.parquet")


# ============================================================================= G level (2.11, 2.12)
def _covariates(B, used):
    """C = [ones, PCs] (2.11): PCs of the standardised baseline levels of the genes used in every line (every gene
    when fewer than LEVEL_PC_MIN_GENES), each with its largest abs entry positive (smallest line on ties)."""
    G, L = B.shape
    full = used.all(axis=1)
    from_all = int(full.sum()) < LEVEL_PC_MIN_GENES
    X = (B if from_all else B[full]).T.astype(np.float64)
    X = X - X.mean(axis=0)
    sd = X.std(axis=0)
    X = X[:, sd > 0] / sd[sd > 0]
    cols = [np.ones(L)]
    if X.shape[1] >= 1 and L >= 2:
        rk = int(np.linalg.matrix_rank(X))
        npc = max(0, min(LEVEL_PCS, rk - 1))
        if npc:
            U, _s, _vt = np.linalg.svd(X, full_matrices=False)
            for j in range(npc):
                u = U[:, j].copy()
                i = int(np.argmax(np.abs(u)))
                if u[i] < 0:
                    u = -u
                cols.append(u)
    C = np.column_stack(cols)
    return C, int(np.linalg.matrix_rank(C)), (G if from_all else int(full.sum())), from_all


def _residualise(V, M, C):
    """Rows of V residualised on C over each row's lines M (rows with one mask share H = C_s pinv(C_s)); NaN
    elsewhere and for rows with no more lines than rank(C_s)."""
    V = np.asarray(V, dtype=np.float64)
    M = np.asarray(M, dtype=bool)
    out = np.full(V.shape, np.nan)
    if not V.shape[0]:
        return out
    uniq, inv = np.unique(M, axis=0, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    order = np.argsort(inv, kind="stable")
    bounds = np.searchsorted(inv[order], np.arange(uniq.shape[0] + 1))
    for u in range(uniq.shape[0]):
        lines = np.flatnonzero(uniq[u])
        if not lines.size:
            continue
        Cs = C[lines]
        if lines.size <= np.linalg.matrix_rank(Cs):
            continue
        H = Cs @ np.linalg.pinv(Cs)
        rows = order[bounds[u]:bounds[u + 1]]
        Vs = V[np.ix_(rows, lines)]
        out[np.ix_(rows, lines)] = Vs - Vs @ H.T
    return out


def _masked_corr(X, Y):
    """Row-wise Pearson r of X[i] and Y[i] over the lines where both are finite (recentred there), and n."""
    m = np.isfinite(X) & np.isfinite(Y)
    n = m.sum(axis=1)
    x = np.where(m, X, 0.0)
    y = np.where(m, Y, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        mx = x.sum(axis=1) / n
        my = y.sum(axis=1) / n
        xc = np.where(m, x - mx[:, None], 0.0)
        yc = np.where(m, y - my[:, None], 0.0)
        r = (xc * yc).sum(axis=1) / np.sqrt((xc ** 2).sum(axis=1) * (yc ** 2).sum(axis=1))
    return r, n


def _t_of_r(r, dof):
    """(T, log10 p from the t distribution, two-sided) for dof >= 1 and finite r; NaN elsewhere."""
    from scipy import stats
    r = np.asarray(r, dtype=np.float64)
    dof = np.asarray(dof, dtype=np.float64)
    ok = np.isfinite(r) & (dof >= 1)
    T = np.full(r.shape, np.nan)
    lp = np.full(r.shape, np.nan)
    if ok.any():
        rc = np.clip(r[ok], -R_CLIP, R_CLIP)
        T[ok] = rc * np.sqrt(dof[ok] / (1.0 - rc * rc))
        lp[ok] = np.minimum((math.log(2.0) + stats.t.logsf(np.abs(T[ok]), dof[ok])) / _LN10, 0.0)
    return T, lp


def _calibrated(T, dof, lam):
    """log10 p with the calibration factor: the t tail as a normal score divided by lam (lam > 1); else the
    uncalibrated p."""
    from scipy import stats
    from scipy.special import ndtri_exp
    T = np.asarray(T, dtype=np.float64)
    if lam <= 1.0:
        return _t_of_r_p(T, dof)
    ok = np.isfinite(T) & (np.asarray(dof) >= 1)
    out = np.full(T.shape, np.nan)
    if ok.any():
        z = -ndtri_exp(stats.t.logsf(np.abs(T[ok]), np.asarray(dof, dtype=np.float64)[ok]))
        out[ok] = common.log10_p_from_z(z / lam, "two")
    return out


def _t_of_r_p(T, dof):
    from scipy import stats
    T = np.asarray(T, dtype=np.float64)
    ok = np.isfinite(T) & (np.asarray(dof) >= 1)
    out = np.full(T.shape, np.nan)
    if ok.any():
        out[ok] = np.minimum((math.log(2.0) + stats.t.logsf(np.abs(T[ok]),
                                                            np.asarray(dof, dtype=np.float64)[ok])) / _LN10, 0.0)
    return out


def _cal_lambda(tvals, dofs):
    """lambda = max(1, percentile(normal scores, LEVEL_CAL_PCT) / norm.isf((1 - LEVEL_CAL_PCT / 100) / 2)) with at
    least LEVEL_CAL_MIN finite values, else 1; and the null's shares of p below 0.01 and 0.001."""
    from scipy import stats
    from scipy.special import ndtri_exp
    t = np.asarray(tvals, dtype=np.float64)
    d = np.asarray(dofs, dtype=np.float64)
    ok = np.isfinite(t) & (d >= 1)
    rec = {"null_values": int(ok.sum()), "share_null_p_lt_0_01": None, "share_null_p_lt_0_001": None}
    if not ok.any():
        return 1.0, rec
    ls = stats.t.logsf(np.abs(t[ok]), d[ok])
    p = np.exp(math.log(2.0) + ls)
    rec["share_null_p_lt_0_01"] = float(np.mean(p < 0.01))
    rec["share_null_p_lt_0_001"] = float(np.mean(p < 0.001))
    if ok.sum() < LEVEL_CAL_MIN:
        return 1.0, rec
    z = -ndtri_exp(ls)
    lam = float(max(1.0, np.percentile(z, LEVEL_CAL_PCT) / stats.norm.isf((1.0 - LEVEL_CAL_PCT / 100.0) / 2.0)))
    return lam, rec


def _permute_rows(V, rng):
    """Each row's finite values shuffled among its finite positions (one random permutation per row, rows in
    order)."""
    V = np.asarray(V, dtype=np.float64)
    m = np.isfinite(V)
    G, L = V.shape
    kk = rng.random((G, L))
    kk[~m] = np.inf
    order = np.argsort(kk, axis=1)
    pos = np.argsort(np.where(m, np.arange(L)[None, :], L + 1), axis=1, kind="stable")
    vals = np.take_along_axis(V, order, axis=1)
    out = np.full(V.shape, np.nan)
    np.put_along_axis(out, pos, vals, axis=1)
    return out


def _fl_null(Xres, Yres, C, xi, yi, P, rng):
    """Freedman-Lane null t values and dofs of the rows (xi, yi)."""
    vals, dofs = [], []
    for x, y in zip(xi.tolist(), yi.tolist()):
        m = np.isfinite(Xres[x]) & np.isfinite(Yres[y])
        n = int(m.sum())
        Cs = C[m]
        k = int(np.linalg.matrix_rank(Cs)) if n else 0
        if n - k - 1 < 1:
            continue
        H = Cs @ np.linalg.pinv(Cs)
        xv = Xres[x, m]
        yv = Yres[y, m] - Yres[y, m].mean()
        perm = np.argsort(rng.random((P, n)), axis=1)
        xp = xv[perm]
        xp = xp - xp @ H.T
        xp = xp - xp.mean(axis=1, keepdims=True)
        with np.errstate(invalid="ignore", divide="ignore"):
            r = (xp @ yv) / np.sqrt((xp ** 2).sum(axis=1) * (yv ** 2).sum())
        T, _ = _t_of_r(r, np.full(P, n - k - 1.0))
        vals.append(T)
        dofs.append(np.full(P, n - k - 1.0))
    if not vals:
        return np.zeros(0), np.zeros(0)
    return np.concatenate(vals), np.concatenate(dofs)


def _trunc_draws(m, s, a, U, V):
    """Draws of N(m, s) truncated to abs(Z) >= a by the inverse of the normal's tails (U, V uniforms)."""
    from scipy import stats
    lpu = stats.norm.logsf((a - m) / s)
    lpl = stats.norm.logcdf((-a - m) / s)
    mx = np.maximum(lpu, lpl)
    pu, pl = np.exp(lpu - mx), np.exp(lpl - mx)
    up = V < pu / (pu + pl)
    with np.errstate(invalid="ignore", over="ignore", divide="ignore"):
        zu = m + s * stats.norm.isf(np.clip(U * np.exp(lpu), 1e-300, 1.0))
        zl = m + s * stats.norm.ppf(np.clip(U * np.exp(lpl), 1e-300, 1.0))
    zu = np.where(np.isfinite(zu), np.maximum(zu, a), a)
    zl = np.where(np.isfinite(zl), np.minimum(zl, -a), -a)
    return np.where(up, zu, zl)


def r_diff(Xres, Yres, x, y, r_f, r_r, dof_f, dof_r, r_cut, lam):
    """(log10_p_r_diff, kappa) of the directed row (x, y) against its swapped row (2.11)."""
    rng = np.random.default_rng(keys.label_free_seed("comparisons.level_r_diff", int(x), int(y)))
    L = Xres.shape[1]
    idx = rng.integers(0, L, (LEVEL_DIR_BOOT, L))
    bf, _ = _masked_corr(Xres[x][idx], Yres[y][idx])
    br, _ = _masked_corr(Xres[y][idx], Yres[x][idx])
    ok = np.isfinite(bf) & np.isfinite(br)
    kappa = np.nan
    if ok.sum() >= LEVEL_DIR_BOOT / 2:
        zf_ = np.arctanh(np.clip(bf[ok], -R_CLIP, R_CLIP))
        zr_ = np.arctanh(np.clip(br[ok], -R_CLIP, R_CLIP))
        if zf_.std() > 0 and zr_.std() > 0:
            kappa = float(np.corrcoef(zf_, zr_)[0, 1])
    d_obs = abs(r_f) - abs(r_r)
    if d_obs <= 0:
        return 0.0, kappa
    k = float(np.clip(kappa, -0.99, 0.99)) if np.isfinite(kappa) else 0.0
    sf = max(lam, 1.0) / math.sqrt(max(dof_f - 1, 1))
    sr = max(lam, 1.0) / math.sqrt(max(dof_r - 1, 1))
    a = float(np.arctanh(min(max(r_cut, 0.0), R_CLIP)))
    Gn, Bn = LEVEL_DIR_GRID.size, LEVEL_DIR_DRAWS
    U, V, N = rng.random((Gn, Bn)), rng.random((Gn, Bn)), rng.standard_normal((Gn, Bn))
    mu = np.arctanh(np.minimum(LEVEL_DIR_GRID, 0.999))[:, None]
    mf = (1.0 if r_f >= 0 else -1.0) * mu
    zf = _trunc_draws(mf, sf, a, U, V)
    zr = (1.0 if r_r >= 0 else -1.0) * mu + sr * (k * (zf - mf) / sf + math.sqrt(1.0 - k * k) * N)
    d = np.abs(np.tanh(zf)) - np.abs(np.tanh(zr))
    p = (1.0 + (d >= d_obs).sum(axis=1)) / (1.0 + Bn)
    return float(math.log10(min(1.0, p.max()))), kappa


def _r_cut(log10_p_cut, dof, lam):
    """The smallest abs(r) whose calibrated p reaches the cut at dof."""
    from scipy import stats
    from scipy.special import ndtri_exp
    u = -ndtri_exp(log10_p_cut * _LN10 - math.log(2.0)) * max(lam, 1.0)
    p = stats.norm.sf(u)
    if not p > 0:
        return R_CLIP
    t = float(stats.t.isf(p, max(dof, 1)))
    return t / math.sqrt(max(dof, 1) + t * t)


def _phase_level(c):
    """Phase G: covariates and residuals, the level pairs, then level and cells. The pairs return before level_dd
    starts, so no array of the pair axis is held while level_dd runs (40-comparisons 3.1)."""
    _level_resid(c)
    _level_pairs(c)
    log("comparisons: phase G-level_dd")
    _level_dd(c)
    c.Xres = c.Yres = c.Yunc = None


def _level_resid(c):
    C, k_cov, pc_genes, from_all = _covariates(c.B, c.used)
    c.C, c.k_cov = C, k_cov
    c.level = {"n_covariates": int(C.shape[1]), "k_cov": k_cov, "pc_genes": pc_genes,
               "pc_from_all_genes": int(from_all)}
    _provisional_info(c)
    _write_npy(c.out, f"{CM}/level_covariates.npy", C)
    c.Xres = _residualise(c.B, c.used, C)
    rm = c.resp_mean.astype(np.float64)
    rmu = c.resp_mean_unc.astype(np.float64)
    c.Yres = _residualise(rm, np.isfinite(rm), C)
    c.Yunc = _residualise(rmu, np.isfinite(rmu), C)
    for name, arr in (("level_x_resid", c.Xres), ("level_y_resid", c.Yres), ("level_y_resid_uncorrected", c.Yunc)):
        _write_npy(c.out, f"{CM}/gene_line/{name}.npy", arr.astype(np.float32))
    c.level_x_lines = np.isfinite(c.Xres).sum(axis=1)
    c.level_y_lines = np.isfinite(c.Yres).sum(axis=1)


def _pair_rows(c, b0, b1):
    """(col_x, col_y) of the directed rows b0..b1 (CSR order)."""
    xi = np.searchsorted(c.indptr, np.arange(b0, b1, dtype=np.int64), side="right") - 1
    return xi.astype(np.int64), c.indices[b0:b1].astype(np.int64)


def _nth_true(mask, ranks):
    """Positions of the ranks-th True entries of mask (ranks ascending), read by blocks."""
    out = np.empty(ranks.size, dtype=np.int64)
    j, base = 0, 0
    for b0 in range(0, mask.size, LEVEL_PAIR_BLOCK):
        f = np.flatnonzero(mask[b0:b0 + LEVEL_PAIR_BLOCK])
        hi = int(np.searchsorted(ranks, base + f.size, side="left"))
        out[j:hi] = b0 + f[ranks[j:hi] - base]
        j, base = hi, base + f.size
    return out


_PAIR_TMP = {"n": np.int16, "dof": np.int16, "r": np.float64, "T": np.float32, "log10_p": np.float32,
             "log10_p_uncalibrated": np.float32, "r_swapped": np.float64, "dof_swapped": np.int16,
             "r_unadjusted": np.float32, "n_unadjusted": np.int16, "log10_p_unadjusted": np.float32,
             "r_resp_uncorrected": np.float32, "log10_p_resp_uncorrected": np.float32}


def _level_pairs(c):
    """2.11 pairs in three passes over blocks of LEVEL_PAIR_BLOCK directed rows: (1) eligibility for the
    calibration, (2) every column into column temporaries (comparisons/_tmp/level_pairs), the BH copy of log10_p,
    (3) per row group of PAIR_ROW_GROUP_GENES genes: log10_q, log10_p_r_diff, kappa, flags, the parquet part. The
    swapped row (col_y, col_x) exists for every row (the partner matrix is symmetric); its r and dof are computed in
    the same block. Held over the pair axis: the eligibility mask (1 B per row), the BH copy (8 B) and the two
    flag masks (2 B)."""
    G, L = c.G, c.L
    qc = c.q_cut
    lc = math.log10(qc)
    Xres, Yres, Yunc, C, k_cov = c.Xres, c.Yres, c.Yunc, c.C, c.k_cov
    R2 = int(c.indices.size)
    c.R2 = R2
    blocks = [(b0, min(R2, b0 + LEVEL_PAIR_BLOCK)) for b0 in range(0, R2, LEVEL_PAIR_BLOCK)]
    # (1) calibration rows
    elig = np.zeros(R2, dtype=bool)
    for b0, b1 in blocks:
        xi, yi = _pair_rows(c, b0, b1)
        r, n = _masked_corr(Xres[xi], Yres[yi])
        T, _ = _t_of_r(r, n - k_cov - 1)
        elig[b0:b1] = (n - k_cov - 1 >= CAL_DOF_MIN) & np.isfinite(T)
    n_elig = int(elig.sum())
    rng = np.random.default_rng(keys.label_free_seed("comparisons.level_null", R2, n_elig))
    if n_elig:
        pick = _nth_true(elig, np.sort(rng.choice(n_elig, min(LEVEL_NULL_PAIRS, n_elig), replace=False)))
    else:
        pick = np.zeros(0, dtype=np.int64)
    del elig
    px = np.searchsorted(c.indptr, pick, side="right") - 1
    tn, dn = _fl_null(Xres, Yres, C, px, c.indices[pick], LEVEL_NULL_PERMS, rng)
    lam, cal = _cal_lambda(tn, dn)
    # (2) the columns
    rm = c.resp_mean.astype(np.float64)
    Bu = np.where(c.used, c.B, np.nan)
    tmp = _Cols(c.out, "level_pairs", _PAIR_TMP)
    c.tmp["level_pairs"] = tmp
    for b0, b1 in blocks:
        xi, yi = _pair_rows(c, b0, b1)
        r, n = _masked_corr(Xres[xi], Yres[yi])
        dof = n - k_cov - 1
        T, lpu = _t_of_r(r, dof)
        lp = _calibrated(T, dof, lam)
        r_sw, n_sw = _masked_corr(Xres[yi], Yres[xi])
        rr_unc, m_unc = _masked_corr(Xres[xi], Yunc[yi])
        Tunc, _ = _t_of_r(rr_unc, m_unc - k_cov - 1)
        lp_unc = _calibrated(Tunc, m_unc - k_cov - 1, lam)
        r_un, n_un = _masked_corr(Bu[xi], rm[yi])
        _Tun, lp_un = _t_of_r(r_un, n_un - 2)
        tmp.append({"n": n, "dof": dof, "r": r, "T": T, "log10_p": lp, "log10_p_uncalibrated": lpu, "r_swapped": r_sw,
                    "dof_swapped": n_sw - k_cov - 1, "r_unadjusted": r_un, "n_unadjusted": n_un,
                    "log10_p_unadjusted": lp_un, "r_resp_uncorrected": rr_unc, "log10_p_resp_uncorrected": lp_unc})
        del r, n, T, lpu, lp, r_sw, n_sw, rr_unc, m_unc, Tunc, lp_unc, r_un, n_un, _Tun, lp_un
    tmp.finish()
    del Bu, rm

    def lp_blocks():
        for b0, b1 in blocks:
            yield tmp.read("log10_p", b0, b1)
    bh = _bh_log10_blocked([lp_blocks])
    cut = bh.cut(qc)
    # permuted-level control
    rngc = np.random.default_rng(keys.label_free_seed("comparisons.level_ctrl", G, L))
    Xp = _permute_rows(Xres, rngc)
    Xp = _residualise(Xp, np.isfinite(Xp), C)
    ctrl = 0
    for b0, b1 in blocks:
        xi, yi = _pair_rows(c, b0, b1)
        rc_, nc_ = _masked_corr(Xp[xi], Yres[yi])
        Tc, _ = _t_of_r(rc_, nc_ - k_cov - 1)
        lpc = _calibrated(Tc, nc_ - k_cov - 1, lam)
        ctrl += int(np.sum(lpc <= cut))
    del Xp
    # (3) row groups: q, r_diff, flags, the parquet parts
    rel = f"{CM}/level_pairs.parquet"
    spec = schema.spec_for(rel)
    masks = {}
    c.pairs_x = np.zeros(G, dtype=np.int64)
    c.pairs_q_x = np.zeros(G, dtype=np.int64)
    c.pairs_y = np.zeros(G, dtype=np.int64)
    c.pairs_q_y = np.zeros(G, dtype=np.int64)
    n_tested, n_q, n_rd = 0, 0, 0
    gb = np.arange(0, G + PAIR_ROW_GROUP_GENES, PAIR_ROW_GROUP_GENES)
    bounds = c.indptr[np.minimum(gb, G)]
    with common.PartWriter(c.out, rel, key="col_x") as w:
        for gi in range(bounds.size - 1):
            s0, s1 = int(bounds[gi]), int(bounds[gi + 1])
            if s1 <= s0:
                continue
            xi, yi = _pair_rows(c, s0, s1)
            col = {k: tmp.read(k, s0, s1) for k in _PAIR_TMP}
            lp32 = col["log10_p"]
            q = bh.q(lp32)
            r, r_sw, dof = col["r"], col["r_swapped"], col["dof"]
            lprd = np.full(s1 - s0, np.nan)
            kap = np.full(s1 - s0, np.nan)
            rows_rd = np.flatnonzero((q < lc) & np.isfinite(r_sw))
            for i in rows_rd.tolist():
                rcut = _r_cut(cut, int(dof[i]), lam)
                lprd[i], kap[i] = r_diff(Xres, Yres, int(xi[i]), int(yi[i]), float(r[i]), float(r_sw[i]),
                                         int(dof[i]), int(col["dof_swapped"][i]), rcut, lam)
            vals = {"col_x": xi.astype(np.int32), "col_y": yi.astype(np.int32), "log10_q": q,
                    "log10_p_r_diff": lprd.astype(np.float32), "kappa": kap.astype(np.float32)}
            for k, v in col.items():
                vals[k] = v
            df = pd.DataFrame({cl.name: np.asarray(vals[cl.name]).astype(cl.dtype, copy=False)
                               for cl in spec.columns})
            for k, v in flag_level_pairs(c.out, {k: df[k].to_numpy() for k in
                                                 ("n", "r", "r_swapped", "log10_p_r_diff")}).items():
                masks.setdefault(k, []).append(v)
            w.write(df)
            for cl in spec.columns:
                if df[cl.name].dtype.kind == "f":
                    _nan_count(c.nan_counts, rel, cl.name, df[cl.name].to_numpy())
            fin = np.isfinite(lp32)
            hit = q < lc
            c.pairs_x += np.bincount(xi[fin], minlength=G)
            c.pairs_q_x += np.bincount(xi[hit], minlength=G)
            c.pairs_y += np.bincount(yi[fin], minlength=G)
            c.pairs_q_y += np.bincount(yi[hit], minlength=G)
            n_tested += int(fin.sum())
            n_q += int(hit.sum())
            n_rd += int(rows_rd.size)
            del col, df, vals
    for cl in spec.columns:                                 # the entries exist when no row was written
        if np.dtype(cl.dtype).kind == "f":
            _nan_count(c.nan_counts, rel, cl.name, np.zeros(0, dtype=np.float32))
    tmp.discard()
    del c.tmp["level_pairs"]
    c.families["level_pairs"] = {"pairs": {"m": bh.m, "log10_p_cut": cut, "n_q_lt": n_q}}
    del bh
    for fid, parts in masks.items():
        _tally(c.tallies, fid, flags.write(c.out, fid, np.concatenate(parts) if parts else np.zeros(0, bool)))
    c.level.update({"lambda": lam, **cal, "rows": R2, "rows_tested": n_tested, "rows_q_lt": n_q,
                    "rows_r_diff": n_rd, "control_rows_at_cut": ctrl})


def _corr_block(X, A):
    """r and n of every row of X (genes x L, NaN = no value) with every row of A (drug-doses x L), over the lines
    finite in both (float64 sums of masked products)."""
    mx = np.isfinite(X).astype(np.float64)
    ma = np.isfinite(A).astype(np.float64)
    x0 = np.where(mx > 0, X, 0.0)
    a0 = np.where(ma > 0, A, 0.0)
    nn = mx @ ma.T
    sx = x0 @ ma.T
    sa = mx @ a0.T
    with np.errstate(invalid="ignore", divide="ignore"):
        cov = x0 @ a0.T - sx * sa / nn
        vx = (x0 * x0) @ ma.T - sx * sx / nn
        va = mx @ (a0 * a0).T - sa * sa / nn
        r = cov / np.sqrt(np.maximum(vx, 0.0) * np.maximum(va, 0.0))
    r = np.where(np.isfinite(r), np.clip(r, -1.0, 1.0), np.nan)
    return r, nn


def _level_dd(c):
    G, D, L = c.G, c.D, c.L
    Xres, C, k_cov = c.Xres, c.C, c.k_cov
    qc = c.q_cut
    A = c.cells.astype(np.float64)
    Ar = _residualise(A, np.isfinite(A), C)
    Bu = np.where(c.used, c.B, np.nan)
    # calibration
    rng = np.random.default_rng(keys.label_free_seed("comparisons.level_dd_null", G, D))
    fullx = np.flatnonzero(np.isfinite(Xres).all(axis=1))
    pool = fullx if fullx.size >= 20 else np.flatnonzero(np.isfinite(Xres).any(axis=1))
    dpool = np.flatnonzero(np.isfinite(Ar).all(axis=1))
    tn, dn = [], []
    if pool.size and dpool.size:
        gs = rng.choice(pool, min(LEVEL_DD_NULL_GENES, pool.size), replace=False)
        ds = rng.choice(dpool, min(LEVEL_DD_NULL_DD, dpool.size), replace=False)
        H = C @ np.linalg.pinv(C)
        Ac = Ar[ds] - Ar[ds].mean(axis=1, keepdims=True)
        dof0 = L - k_cov - 1
        for g in gs.tolist():
            x = np.where(np.isfinite(Xres[g]), Xres[g], 0.0)
            perm = np.argsort(rng.random((LEVEL_DD_NULL_PERMS, L)), axis=1)
            xp = x[perm]
            xp = xp - xp @ H.T
            xp = xp - xp.mean(axis=1, keepdims=True)
            with np.errstate(invalid="ignore", divide="ignore"):
                rr = (xp @ Ac.T) / np.sqrt((xp ** 2).sum(axis=1)[:, None] * (Ac ** 2).sum(axis=1)[None, :])
            T, _ = _t_of_r(rr.ravel(), np.full(rr.size, float(dof0)))
            tn.append(T)
            dn.append(np.full(rr.size, float(dof0)))
    lam, cal = _cal_lambda(np.concatenate(tn) if tn else np.zeros(0), np.concatenate(dn) if dn else np.zeros(0))
    units = ("r", "n", "log10_p", "log10_p_uncalibrated", "r_unadjusted", "log10_p_unadjusted")
    dts = {"n": np.int16}
    ws = {u: _NpyBlockWriter(c.out, f"{CM}/level_dd/{u}.npy", (G, D), dts.get(u, np.float32)) for u in units}
    lp_all = np.full((G, D), np.nan, dtype=np.float32)
    nmask = np.zeros((G, D), dtype=bool)
    try:
        for g0 in range(0, G, LEVEL_GENE_BLOCK):
            g1 = min(G, g0 + LEVEL_GENE_BLOCK)
            r, nn = _corr_block(Xres[g0:g1], Ar)
            dof = nn - k_cov - 1
            T, lpu = _t_of_r(r, dof)
            lp = _calibrated(T, dof, lam)
            ru, nu = _corr_block(Bu[g0:g1], A)
            _Tu, lpun = _t_of_r(ru, nu - 2)
            vals = {"r": r, "n": nn, "log10_p": lp, "log10_p_uncalibrated": lpu, "r_unadjusted": ru,
                    "log10_p_unadjusted": lpun}
            for u, w in ws.items():
                v = vals[u]
                w.write(np.rint(v).astype(np.int16) if u == "n" else v.astype(np.float32))
                if u != "n":
                    _nan_count(c.nan_counts, f"{CM}/level_dd/{u}.npy", "value", v.astype(np.float32))
            lp_all[g0:g1] = lp.astype(np.float32)
            nmask[g0:g1] = flag_level_dd(c.out, {"n": np.rint(nn)})["level_dd_n_lt"]
        for w in ws.values():
            w.close()
    except BaseException:
        for w in ws.values():
            w.abort()
        raise
    # the `all` family, written and counted before the per-dd family is built (one G x D q array at a time)
    lc = math.log10(qc)
    bh = _BH(lp_all)
    m_all = bh.m
    q = bh.q(lp_all)
    cut_all = bh.cut(qc)
    del bh
    _write_npy(c.out, f"{CM}/level_dd/log10_q.npy", q)
    n_q_all = int(np.sum(q < lc))
    c.level_dd_gene = (q < lc).sum(axis=1)
    c.level_dd_dd = (q < lc).sum(axis=0)
    _nan_count(c.nan_counts, f"{CM}/level_dd/log10_q.npy", "value", q)
    del q
    qd = np.full((G, D), np.nan, dtype=np.float32)
    cut_dd = np.zeros(D)
    for d in range(D):
        b = _BH(lp_all[:, d])
        qd[:, d] = b.q(lp_all[:, d])
        cut_dd[d] = b.cut(qc)
    del lp_all
    _write_npy(c.out, f"{CM}/level_dd/log10_q_dd.npy", qd)
    _nan_count(c.nan_counts, f"{CM}/level_dd/log10_q_dd.npy", "value", qd)
    c.families["level_dd"] = {"all": {"m": m_all, "log10_p_cut": cut_all, "n_q_lt": n_q_all},
                              "dd": {"m": m_all, "log10_p_cut": None, "n_q_lt": int(np.sum(qd < lc))}}
    del qd
    # permuted-level control
    rngc = np.random.default_rng(keys.label_free_seed("comparisons.level_dd_ctrl", G, D))
    Xp = _permute_rows(Xres, rngc)
    Xp = _residualise(Xp, np.isfinite(Xp), C)
    ca, cd = 0, 0
    for g0 in range(0, G, LEVEL_GENE_BLOCK):
        g1 = min(G, g0 + LEVEL_GENE_BLOCK)
        r, nn = _corr_block(Xp[g0:g1], Ar)
        T, _ = _t_of_r(r, nn - k_cov - 1)
        lp = _calibrated(T, nn - k_cov - 1, lam)
        ca += int(np.sum(lp <= cut_all))
        cd += int(np.sum(lp <= cut_dd[None, :]))
    c.level_dd_info = {"lambda": lam, **cal, "tests": int(m_all), "tests_q_lt": int(c.level_dd_gene.sum()),
                       "control_at_cut_all": ca, "control_at_cut_dd": cd}
    _tally(c.tallies, "level_dd_n_lt", flags.write(c.out, "level_dd_n_lt", nmask))


# ============================================================================= H tables, I flags, J text
def _provisional_info(c):
    """info.json with the two sizes the data-dependent axes kslot and cov read, before the final one."""
    rec = {"parameters": {"response_drugdoses_used": int(c.K)}}
    if getattr(c, "level", None):
        rec["level"] = {"n_covariates": int(c.level["n_covariates"])}
    common.write_json(rec, _path(c.out, f"{CM}/info.json"))


def _write_tables(c):
    G, D, L, S0 = c.G, c.D, c.L, c.S0
    # slots flag (F1) and the dd-test flags (F16, F17)
    f1 = flag_slots(c.out, {"selected_dd": c.sel_dd, "selected_z": c.sel_z})
    for fid, m in f1.items():
        _tally(c.tallies, fid, flags.write(c.out, fid, m))
    vals = {}
    for kind in DD_KINDS:
        for u in ("n_low_used", "n_other_used"):
            vals[f"{kind}_{u}"] = _load_small(_path(c.out, f"{CM}/{DD_STEM[kind]}/{u}.npy"))
    for fid, m in flag_dd_tests(c.out, vals).items():
        _tally(c.tallies, fid, flags.write(c.out, fid, m))
    # line_sets (final), lines, drugdoses, genes
    _write_line_sets(c, provisional=False)
    low = c.sets[:S0]
    nsl = np.zeros(L, dtype=np.int32)
    nso = np.zeros(L, dtype=np.int32)
    for s in low:
        nsl[s.A] += 1
        nso[s.B] += 1
    lines = pd.DataFrame({"line": np.arange(L, dtype=np.int16), "line_wide": c.w.astype(np.float32),
                          "line_wide_half0": c.w0.astype(np.float32), "line_wide_half1": c.w1.astype(np.float32),
                          "n_sets_low": nsl, "n_sets_other": nso,
                          "n_sets_between": (S0 - nsl - nso).astype(np.int32),
                          "flags": flag_lines(c.out, {"L": L})["ids"]})
    _table(c, lines, f"{CM}/lines.parquet")
    Az = _load_small(_path(c.out, INPUTS["cells_z"])).astype(np.float64)
    fz = np.isfinite(Az)
    chi2 = np.where(fz, Az * Az, 0.0).sum(axis=1)
    chin = fz.sum(axis=1)
    from scipy import stats
    with np.errstate(invalid="ignore", divide="ignore"):
        lpv = np.where(chin > 0, stats.chi2.logsf(chi2, np.maximum(chin, 1)) / _LN10, np.nan)
    sz = np.sort(np.where(np.isfinite(c.sel_z_dl), c.sel_z_dl, -np.inf), axis=1)[:, ::-1]
    nfin = np.isfinite(c.sel_z_dl).sum(axis=1)
    third = np.where(nfin >= 3, sz[:, 2] if L >= 3 else np.nan, np.nan)
    per_drug = np.bincount(c.dd_drug, minlength=int(c.dd_drug.max()) + 1 if D else 0)
    fd = flag_drugdoses(c.out, {"D": D, "L": L, "log10_p_cells_var": lpv})
    dmask = {}
    for fid, m in fd["masks"].items():
        final = flags.write(c.out, fid, m, fields={"log10_p_cells_var": lpv.astype(np.float32)})
        _tally(c.tallies, fid, final)
        dmask[fid] = final
    dds = pd.DataFrame({
        "dd": np.arange(D, dtype=np.int32), "half": c.dd_half.astype(np.int8),
        "n_other_doses": (per_drug[c.dd_drug] - 1).astype(np.int8),
        "n_genes_selecting": np.bincount(c.sel_dd[c.sel_dd >= 0], minlength=D).astype(np.int32),
        "n_ref_candidates": c.n_ref_cand, "n_ref_members": np.minimum(c.n_ref_cand, REF_MAX).astype(np.int32),
        "ref_n_tied_beyond": c.ref_tied, "ref_mean": c.ref_mean.astype(np.float32), "in_line_wide": c.in_line_wide,
        "cells_chi2": chi2.astype(np.float32), "cells_chi2_n": chin.astype(np.int16),
        "log10_p_cells_var": lpv.astype(np.float32), "sel_z_3rd": third.astype(np.float32),
        "n_sel_lines": fd["n_sel_lines"],
        "cells_n_q_lt": c.dd_q_counts["cells_n_q_lt"], "sel_n_q_lt": c.dd_q_counts["sel_n_q_lt"],
        "level_dd_n_q_lt": c.level_dd_dd.astype(np.int32), "flags": _flag_ids(dmask, D)})
    _table(c, dds, f"{CM}/drugdoses.parquet")
    g = {"col": np.arange(G, dtype=np.int32), "n_low_lines": (c.side == 1).sum(axis=1).astype(np.int16),
         "n_other_lines": (c.side == 2).sum(axis=1).astype(np.int16),
         "n_between_lines": (c.side == 0).sum(axis=1).astype(np.int16), "cset": c.gene_cset.astype(np.int32),
         "selected_n": c.sel_n, "selected_n_tied_beyond": c.sel_tied,
         "n_lines_used": c.used.sum(axis=1).astype(np.int16)}
    sel = c.sel_dd >= 0
    for k in range(3):
        g[f"n_slots_adj_{k}"] = ((c.adj_kind == k) & sel).sum(axis=1).astype(np.int8)
    g["level_x_lines"] = c.level_x_lines.astype(np.int16)
    g["level_y_lines"] = c.level_y_lines.astype(np.int16)
    g.update(c.gene_target_cols)
    g["level_pairs_x"] = c.pairs_x.astype(np.int32)
    g["level_pairs_q_lt_x"] = c.pairs_q_x.astype(np.int32)
    g["level_pairs_y"] = c.pairs_y.astype(np.int32)
    g["level_pairs_q_lt_y"] = c.pairs_q_y.astype(np.int32)
    g["level_dd_n_q_lt"] = c.level_dd_gene.astype(np.int32)
    spec = schema.spec_for(f"{CM}/genes.parquet")
    _table(c, pd.DataFrame({cl.name: g[cl.name] for cl in spec.columns}), f"{CM}/genes.parquet")


def _table(c, df, rel):
    spec = schema.spec_for(rel)
    df = df[[cl.name for cl in spec.columns]]
    for cl in spec.columns:
        if cl.role not in schema.FLAG_ROLES and df[cl.name].dtype.kind == "f":
            _nan_count(c.nan_counts, rel, cl.name, df[cl.name].to_numpy())
    common.write_table(df, c.out, rel)


def _json_value(v):
    if isinstance(v, np.ndarray):
        return [float(x) for x in v.tolist()]
    if isinstance(v, (tuple, list)):
        return [float(x) if isinstance(x, (float, np.floating)) else int(x) for x in v]
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    return v


def _array_nan_counts(c):
    """nan_counts of the float arrays written directly (slots, gene_line, set-test arrays, level covariates)."""
    for spec in schema.specs_for_stage(STAGE):
        if spec.kind != "npy" or not spec.path.startswith(f"{CM}/") or \
                any(cl.role in schema.FLAG_ROLES for cl in spec.columns):
            continue
        if spec.path.startswith(f"{CM}/level_dd/"):
            continue
        p = _path(c.out, spec.path)
        if not os.path.exists(p):
            continue
        r = _NpyBlockReader(p)
        if r.dtype.kind != "f":
            continue
        step = max(1, (64 << 20) // max(1, r.row_items * r.dtype.itemsize))
        for r0 in range(0, r.shape[0], step):
            _nan_count(c.nan_counts, spec.path, "value", r.rows(r0, r0 + step))


def _write_info(c, t0):
    D, S0 = c.D, c.S0
    rec = common.stage_records(STAGE)
    params = {k: _json_value(v) for k, v in rec["parameters"].items()}
    params["response_drugdoses_used"] = int(c.K)
    adj = c.adj_kind[c.sel_dd >= 0]
    info = {
        "dims": {"G": c.G, "D": D, "L": c.L, "K": c.K, "S0": S0, "n_random": c.S - S0,
                 "n_control_sets": len(c.control_sets), "R_resp": c.R_written["response"],
                 "R_base": c.R_written["baseline"], "R2": c.R2},
        "parameters": params,
        "options": {"response_drugdoses": str(c.opt_k)},
        "flag_thresholds": rec["flag_thresholds"],
        "flag_tallies": c.tallies,
        "inputs_used": c.inputs_used,
        "line_wide": c.line_wide_check,
        "correction": {"adj_kind_0": int((adj == 0).sum()), "adj_kind_1": int((adj == 1).sum()),
                       "adj_kind_2": int((adj == 2).sum()), "n_clipped_total": int(c.n_clipped.sum())},
        "sets": {"lowcount": S0, "random": c.S - S0, "control": len(c.control_sets),
                 "exact": int(sum(1 for a in c.arr if a["exact"])), "genes_defining": int((c.gene_cset >= 0).sum())},
        "families": c.families,
        "level": c.level,
        "level_dd": c.level_dd_info,
        "not_written": {"level_dd_cells_uncorrected": "the correlations with DD_A_uncorrected are reproducible from "
                        "gene_line/level_x_resid.npy, level_covariates.npy and DD_A_uncorrected (2.12)"},
        "nan_counts": c.nan_counts,
        "minutes": round((time.time() - t0) / 60.0, 3),
        "phase_minutes": {k: round(v, 3) for k, v in c.phase_minutes.items()},
        "peak_rss_mb": common.peak_rss_mb(),
        "chunk_rows": c.chunk_rows,
        "threads": THREADS,
    }
    common.write_json(info, _path(c.out, f"{CM}/info.json"))
    _write_text(c.out, f"{CM}/README.md", schema.readme(STAGE))
    return info


def _remove_previous(out):
    root = _path(out, CM)
    if not os.path.isdir(root):
        return
    for dirpath, _dirs, files in os.walk(root, topdown=False):
        for f in files:
            common.remove_file(os.path.join(dirpath, f))
        try:
            os.rmdir(dirpath)
        except OSError:
            pass


def _load_dd_inputs(c):
    c.cells = _load_small(_path(c.out, INPUTS["cells"])).astype(np.float64)
    c.cells_unc = _load_small(_path(c.out, INPUTS["cells_uncorrected"])).astype(np.float64)
    df = pd.read_parquet(_path(c.out, INPUTS["sel"]), columns=["dd", "line", "rel_log2", "rel_log2_unscaled",
                                                                "sel_z"])
    dd = df["dd"].to_numpy(np.int64)
    ln = df["line"].to_numpy(np.int64)
    c.selv = np.full((c.D, c.L), np.nan)
    c.selv_unc = np.full((c.D, c.L), np.nan)
    c.sel_z_dl = np.full((c.D, c.L), np.nan)
    c.selv[dd, ln] = df["rel_log2"].to_numpy(np.float64)
    c.selv_unc[dd, ln] = df["rel_log2_unscaled"].to_numpy(np.float64)
    c.sel_z_dl[dd, ln] = df["sel_z"].to_numpy(np.float64)


def run_stage(out: str, opts: argparse.Namespace) -> dict:
    """The comparisons stage (phases A-J of 40-comparisons 1.3). Returns the stamp info."""
    t0 = time.time()
    _remove_previous(out)
    os.makedirs(_path(out, CM), exist_ok=True)
    c = _load(out, opts)
    c.opt_k = getattr(opts, "response_drugdoses", None) or str(K_DD)
    c.q_cut = _q_cut()
    c.nan_counts, c.tallies, c.phase_minutes = {}, {}, {}
    _load_dd_inputs(c)
    _provisional_info(c)
    log(f"comparisons: {c.G:,} genes, {c.D:,} drug-doses, {c.L} lines, K {c.K}")

    def phase(name, fn):
        t = time.time()
        log(f"comparisons: phase {name}")
        fn(c)
        c.phase_minutes[name] = (time.time() - t) / 60.0

    try:
        phase("A", _phase_select)
        phase("B", _phase_stream)
        phase("C", _phase_correct)
        phase("D", _phase_sets)
        log(f"comparisons: {c.S0:,} low-count sets, {c.S - c.S0} random sets, {len(c.control_sets)} control sets, "
            f"{int(c.set_rows.sum()):,} rows per gene-target file")
        phase("E", _phase_set_tests)
        c.resp_adj = c.resp_z = c.resp_s = c.clipped = None     # written in phases B and C; read by phase E only
        phase("F", _phase_families)
        t = time.time()
        _write_set_tables(c)
        c.phase_minutes["F"] = c.phase_minutes.get("F", 0.0) + (time.time() - t) / 60.0
        phase("G", _phase_level)
        phase("H", _write_tables)
        phase("J", _array_nan_counts)
    finally:
        for t in getattr(c, "tmp", {}).values():
            t.discard()
        _rmdir_empty(_path(out, f"{CM}/_tmp/x"))
    info = _write_info(c, t0)
    log(f"comparisons: {c.R_written['response']:,} set-test rows, {c.R2:,} level pairs, level lambda "
        f"{c.level['lambda']:.3f}; {info['minutes']:.1f} min")
    return {"dims": info["dims"], "rows": {"set_tests_response": c.R_written["response"],
                                           "level_pairs": c.R2, "line_sets": c.S}}


# ============================================================================= need (3.2)
def _gb(x):
    return float(x) / 1e9


def _holds(G, D, L, K, S0, T_r, R2):
    """Bytes held at once at each phase's peak (40-comparisons 3.1), I/O blocks at their floor (chunk 1): the arrays
    held through the stage (`base`) and the phase's own arrays. The per-row costs F_ROW_BYTES, F_DD_BYTES and
    E_COPIES are measured (phase peaks under tracemalloc and RSS on tiled inputs; delivery section 8)."""
    n_rand = N_RANDOM if L >= 4 else 0
    R_c = min(NULL_CONTROL_SETS, S0) * NULL_CONTROL_GENES
    R_x = n_rand * G
    R1 = T_r + R_c + R_x
    S = S0 + n_rand
    sel = G * K * 20
    gl = 3 * G * L * 4                                         # resp_mean, resp_mean_uncorrected, resp_mean_unclipped
    slots = 3 * G * K * L * 4 + G * K * L                     # resp_z, resp_adj, resp_s (float32) and clipped
    base = {"modules imported (numpy, pandas, pyarrow, scipy)": MODULES_GB * 1e9,
            "gene_line_inputs": G * L * 18 + G * 64, "partners_csr": R2 * 8 + (G + 1) * 8, "dd_inputs": 5 * D * L * 8}
    refm = D * REF_MAX * 40
    S0b = min(S0, SET_BLOCK)
    rows_grp = min(R2, max(1, 4 * R2 * PAIR_ROW_GROUP_GENES // max(G, 1)))
    C = PERMS + 1                                             # arrangement columns of a set test (at most)
    blk = 16 * max(RESP_BLOCK * K, _CONTRAST_ROWS) * C * 8    # _contrast temporaries of one block of target rows
    t_low = min(G, 2 * (T_r // max(S0, 1) + 1))               # targets of a large low-count set (twice the mean)
    sub = (G * PERMS + 3 * NULL_MAX) * 8 if G * PERMS > NULL_MAX else 0   # null subsample (index draw and sort)
    e_low = THREADS * (blk + C * 8 * max(E_COPIES * t_low, E_DD_COPIES * D))   # THREADS low-count sets at once
    e_rand = blk + C * 8 * max(E_COPIES * G, E_DD_COPIES * D) + sub            # the random sets, one at a time
    cal_pairs = LEVEL_NULL_PAIRS * LEVEL_NULL_PERMS * CAL_VALUE_BYTES           # Freedman-Lane null values
    cal_dd = LEVEL_DD_NULL_GENES * LEVEL_DD_NULL_DD * LEVEL_DD_NULL_PERMS * CAL_VALUE_BYTES
    holds = {
        "load": {**base, "partner_build": R2 * 48},
        "A selection": {**base, "selection": sel, "ref_members": D * REF_MAX * 56, "io_gene_cols": D * A_GENE_COL_BYTES,
                        "io_dd_rows": G * A_DD_ROW_BYTES},
        "B stream": {**base, "selection": sel, "ref_members": refm, "refv": D * REF_MAX * L * 4,
                     "resp_z_clipped": G * K * L * 5, "io_slab": D * L * 9},
        "C correction": {**base, "selection": sel, "ref_members": refm, "refv": D * REF_MAX * L * 4, "slots": slots,
                         "gene_line": gl, "line_wide_rows": D * L * 8},
        "D sets": {**base, "selection": sel, "slots": slots, "gene_line": gl,
                   "overlap_products": S0b * S0 * 4 + _OVL_ROWS * S0 * 40 + S0 * L * 4,
                   "set_targets": (T_r + R_c + R_x) * 9},
        "E set tests": {**base, "selection": sel, "slots": slots, "gene_line": gl, "set_targets": (T_r + R_c + R_x) * 9,
                        "set_tests_in_flight": max(e_low, e_rand), "results_window": 2 * THREADS * t_low * 160},
        "F families": {**base, "selection": sel, "gene_line": gl,
                       "family_rows (BH) or one row group being written": max(
                           F_ROW_BYTES * max(R1, 1) + F_DD_BYTES * S * D,
                           F_GROUP_ROW_BYTES * min(ROW_GROUP_ROWS, max(R1, 1)))},
        "G pairs": {**base, "selection": sel, "gene_line": gl, "gene_line_f64": 9 * G * L * 8,
                    "bh_sorted": R2 * 8, "pair_flag_masks": 3 * R2, "calibration": cal_pairs,
                    "pair_block": min(LEVEL_PAIR_BLOCK, max(R2, 1)) * (L * 96 + 160), "row_group": rows_grp * 300},
        "G level_dd": {**base, "selection": sel, "gene_line": gl, "gene_line_f64": 5 * G * L * 8, "ar": 3 * D * L * 8,
                       "calibration, or lp_all + BH + q": max(cal_dd, G * D * (4 + 1 + 8 + 4),
                                                              G * D * 5 + LEVEL_GENE_BLOCK * D * 160)},
    }
    return holds


def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need:
    """Memory, disk and temporaries of the stage (40-comparisons 3): counts from the inputs under opts.out when they
    exist (S0, targets, R2), else estimates (S0 = round(0.319 G), T_r = 300 S0, R2 = 2 G min(top, G - 1))."""
    G, D, L = int(dims.G), int(dims.D), int(dims.L)
    K = _response_k(opts, D) if D else 0
    out = getattr(opts, "out", None) or ""
    notes, bound = [], {}
    est = True
    S0, T_r, R2 = int(round(0.319 * G)), 0, 0
    top_opt = str(getattr(opts, "relations_top", None) or "100")
    top = G - 1 if top_opt == "all" else min(int(top_opt), max(G - 1, 0))
    try:
        if out and all(os.path.exists(_path(out, INPUTS[k])) for k in ("line_cpm", "gene_table", "relations")):
            lc = _load_small(_path(out, INPUTS["line_cpm"])).astype(np.float64).T
            gt = pd.read_parquet(_path(out, INPUTS["gene_table"]), columns=["col", "pooled_cpm", "median_line_cpm"])
            gt = gt.sort_values("col")
            pooled = gt["pooled_cpm"].to_numpy(np.float64)
            med = gt["median_line_cpm"].to_numpy(np.float64)
            low = lc < LOW_FRAC * pooled[:, None]
            side = np.zeros(lc.shape, dtype=np.int8)
            side[low] = 1
            side[~low & (lc >= OTHER_MEDIAN_FRAC * med[:, None])] = 2
            sets, _gc = lowcount_sets(side)
            indptr, indices = _partner_csr(out, lc.shape[0])
            S0 = len(sets)
            T_r = 0
            for s in sets:
                p = np.unique(np.concatenate([indices[indptr[g]:indptr[g + 1]] for g in s.genes]))
                T_r += int(np.union1d(p, s.genes).size)
            R2 = int(indices.size)
            G = lc.shape[0]
            est = False
    except Exception as e:  # noqa: BLE001  (unreadable inputs: estimates)
        notes.append(f"inputs not read ({type(e).__name__}); estimates used")
    if est:
        T_r = 300 * S0
        R2 = 2 * G * top
        notes.append(f"estimates: S0 = round(0.319 G) = {S0:,}, T_r = 300 S0, R2 = 2 G min(top, G - 1) = {R2:,}")
    n_rand = N_RANDOM if L >= 4 else 0
    R_c = min(NULL_CONTROL_SETS, S0) * NULL_CONTROL_GENES
    R_x = n_rand * G
    R1 = T_r + R_c + R_x
    S = S0 + n_rand
    ov_rows = 50 * S0
    holds = _holds(G, D, L, K, S0, T_r, R2)
    tot = {k: sum(v.values()) for k, v in holds.items()}
    peak = max(tot, key=tot.get)
    notes += [f"{k}: {_gb(v):.3f} GB" for k, v in tot.items()]
    notes.append(f"response_drugdoses {K}: each G x K x L float32 array {_gb(G * K * L * 4):.3f} GB "
                 "(all = D at the real size: about 14 GB each)")
    disk = {
        f"{CM}/slots/*.npy (gene, kslot, line)": 4 * G * K * L * 4,
        f"{CM}/slots/*.npy (gene, kslot)": G * K * 20,
        f"{CM}/gene_line/*.npy": G * L * 26,
        f"{CM}/set_tests_response.parquet": R1 * BYTES_RESP_ROW,
        f"{CM}/set_tests_baseline.parquet": R1 * BYTES_BASE_ROW,
        f"{CM}/set_tests_response_slots/z.npy": R1 * K * 4,
        f"{CM}/set_tests_cells/*.npy": S * D * 66,
        f"{CM}/set_tests_selectivity/*.npy": S * D * 66,
        f"{CM}/level_pairs.parquet": R2 * BYTES_PAIR_ROW,
        f"{CM}/level_dd/*.npy": G * D * 30,
        f"{CM} flag units": 10 * R1 + 2 * R2 + 2 * S * D + G * D + G * K + 3 * S + D,
        f"{CM}/tables and text": G * 60 + S * 400 + ov_rows * 12 + D * 60 + L * 40 + 1_000_000,
    }
    if est:
        S0b = G
        R2b = 2 * G * top
        R1b = 300 * S0b + min(NULL_CONTROL_SETS, S0b) * NULL_CONTROL_GENES + R_x
        bound = {f"{CM}/set_tests_response.parquet": R1b * BYTES_RESP_ROW,
                 f"{CM}/set_tests_baseline.parquet": R1b * BYTES_BASE_ROW,
                 f"{CM}/set_tests_response_slots/z.npy": R1b * K * 4,
                 f"{CM}/level_pairs.parquet": R2b * BYTES_PAIR_ROW,
                 f"{CM}/set_tests_cells/*.npy": (S0b + n_rand) * D * 66,
                 f"{CM}/set_tests_selectivity/*.npy": (S0b + n_rand) * D * 66}
    tmp = {f"tmp:{CM}/_tmp/set_tests_response": R1 * BYTES_RESP_ROW,
           f"tmp:{CM}/_tmp/set_tests_baseline": R1 * BYTES_BASE_ROW,
           f"tmp:{CM}/_tmp/level_pairs": R2 * sum(np.dtype(v).itemsize for v in _PAIR_TMP.values())}
    return common.Need(stage=STAGE, mem_holds={f"{peak}: {k}": _gb(v) for k, v in holds[peak].items()},
                       disk_bytes=disk, tmp_bytes=tmp, notes=notes, disk_bound=bound)


# ============================================================================= test_groups (1.2)
def _ctx_from_outputs(out):
    """The arrays of the set test read from a finished comparisons output."""
    c = _Ctx()
    c.out = out
    kd = pd.read_parquet(_path(out, INPUTS["keys_dds"]), columns=["dd", "drug_rank", "half"]).sort_values("dd")
    c.D = len(kd)
    c.dd_drug = kd["drug_rank"].to_numpy(np.int64)
    rd = lambda rel: _load_small(_path(out, f"{CM}/{rel}"))  # noqa: E731
    c.resp_adj = rd("slots/resp_adj.npy")
    c.resp_z = rd("slots/resp_z.npy")
    c.resp_s = rd("slots/resp_s.npy")
    with np.errstate(invalid="ignore"):
        c.clipped = np.abs(rd("slots/resp_z_unclipped.npy")) > RESP_Z_CLIP
    c.G, c.K, c.L = c.resp_adj.shape
    c.sel_sign = rd("slots/selected_sign.npy")
    c.adj_kind = rd("slots/adj_kind.npy")
    c.side = rd("gene_line/side.npy")
    c.used = rd("gene_line/line_used.npy")
    c.resp_mean = rd("gene_line/resp_mean.npy")
    c.resp_mean_unc = rd("gene_line/resp_mean_uncorrected.npy")
    c.resp_mean_unclipped = rd("gene_line/resp_mean_unclipped.npy")
    lc = _load_small(_path(out, INPUTS["line_cpm"])).astype(np.float64)
    c.B = np.log2(lc.T + 1.0)
    _load_dd_inputs(c)
    return c


def test_context(out: str):
    """The arrays of the set test read once from a finished comparisons output (what `test_groups` loads), for a
    caller that calls `test_groups(..., ctx=...)` several times (request validate-genotype--7; 60-validate-genotype
    4.3: the comparisons arrays are opened once per part run). The context is read only by test_groups."""
    return _ctx_from_outputs(out)


def test_groups(out: str, groups, kinds=KINDS, targets=None, strata=None, seed_parts=(), perms=PERMS,
                ctx=None) -> dict:
    """The set test of 2.6 on the finished comparisons arrays for line groups given by a caller: each group (low-side
    line keys, other-side line keys). targets: {kind: target keys} (default every gene / every drug-dose); strata:
    one stratum code per line (arrangements within strata). Seeds: label_free_seed("comparisons.test_groups",
    *seed_parts, n_low, n_other) for the arrangements and label_free_seed("comparisons.test_groups_null",
    *seed_parts, n_low, n_other, kind code) for the pooled-null subsample: no seed reads the group's position in
    `groups`, so a group's rows do not depend on the order of the list (callers pass key-derived seed_parts).
    Returns {kind: DataFrame} with `group` in place of `cset`; log10_q over every row of the call, log10_q_set over
    the group's rows. ctx: the arrays of `test_context(out)` (read again from `out` when None); the values do not
    depend on it."""
    c = ctx if ctx is not None else _ctx_from_outputs(out)
    targets = dict(targets or {})
    res = {k: [] for k in kinds}
    for gi, (A, B) in enumerate(groups):
        A = np.unique(np.asarray(A, dtype=np.int64))
        B = np.unique(np.asarray(B, dtype=np.int64))
        tg = {k: np.asarray(targets.get(k, np.arange(c.G if k in GENE_KINDS else c.D)), dtype=np.int64)
              for k in kinds}
        real = {k: np.ones(tg[k].size, dtype=bool) for k in kinds}
        seed = keys.label_free_seed("comparisons.test_groups", *[int(x) for x in seed_parts], int(A.size),
                                    int(B.size))

        def null_seed(kind, na=int(A.size), nb=int(B.size)):
            return keys.label_free_seed("comparisons.test_groups_null", *[int(x) for x in seed_parts], na, nb,
                                        KIND_CODE[kind])
        r, _sm, _arr = _test_set(c, A, B, kinds, tg, real, seed, null_seed, perms=perms, strata=strata)
        for k in kinds:
            cols = {kk: v for kk, v in r[k].items() if kk != "_z"}
            n = tg[k].size
            cols["log10_q_set"] = _q_set(cols["log10_p"], np.zeros(n, dtype=np.int64))
            df = pd.DataFrame({kk: np.asarray(v) for kk, v in cols.items() if np.ndim(v) == 1})
            df.insert(0, "target" if k in GENE_KINDS else "dd", tg[k])
            df.insert(0, "group", gi)
            res[k].append(df)
    outd = {}
    for k in kinds:
        df = pd.concat(res[k], ignore_index=True) if res[k] else pd.DataFrame()
        if len(df):
            lp = df["log10_p"].to_numpy(np.float32)
            df["log10_q"] = _BH(lp).q(lp)
        outd[k] = df
    return outd
