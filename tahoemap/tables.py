"""The tables stage (contract 2.0.0; 20-tables): per-entity tables of the pooled values of atlas/effects and the
per-line values of tensor/.

Inputs (`INPUTS`, OUT-relative): the key tables of atlas/effects/keys, the D x G arrays of effects (DD_lfc, DD_lfc_W0,
DD_z, DD_z_unscaled, DD_qup, DD_qdn and their log10 and unscaled forms, DD_call, DD_call_unscaled, DD_poseff),
plate_offset (P x G), plate_scale_gene (VP x G), line_cpm (L x G), the D x L arrays DD_A, DD_Az, DD_beta, DD_rcor and
their uncorrected twins, the core tables genes, lines, plates, wells, drugdoses and vps, the tensor arrays DDL_z,
DDL_z_unscaled, DDL_lfc, DDL_lfc_W0 (G x D x L), tensor/well_umi.npy (optional) and the cell-line metadata columns
cell_name, Cell_ID_DepMap, Cell_ID_Cellosaur (optional, labels only). Core's flags are read for flag-role units only.

Phases (one process, in order): A calibration of the per-line cut t; B0 the int8 sign matrix s3 = sign(z) where
abs(z) >= NB_Z; C well pairs, drug-dose pairs and their count matrices; D1 the flags of the plate pairs, the
drug-dose pairs and the (drug-dose, gene) pairs; B the gene pass (gene_dd, line_effects, drug_line_top and the legacy
drug_effects, written by row groups of ROW_GROUP_GENES genes, and the accumulators of the other tables); D2 the
(drug-dose, line) flags; E the per-entity views and the GMT files; F info.json and README.md.

Every number depends only on counts and the design; every order and tie-break uses the keys of keys.py; no number,
row, order or cut reads a flag (flags are written by flags.write in the four FLAG_FUNCTIONS and copied into flag-role
units). Corrected values carry their twins (D1). No random number is drawn. The legacy units of the e1e107c files are
built by `_legacy_units` with the functions of tahoemap.tables_legacy (until plan/requests/tables--final.md)."""

import importlib
import math
import os
import time

import numpy as np
import pandas as pd

from . import atlas_core, common, flags, keys, schema
from . import tlib as tl

CONTRACT = "2.0.0"
VERSION = 8

# ----------------------------------------------------------------------------- parameters (20-tables 1.4)
LINE_Z = 2.0
STRONG_LFC = math.log2(1.5)
NULL_POOLED_Z = 2.0
LINE_Z_FLOOR = 4.0
LINE_CHANCE_MAX = 0.05
CAL_STEP = 0.05
CAL_Z_MAX = 50.0
RMS_CLIP = 10.0
SEL_MAD_FLOOR = 0.25
TOP_CELLS = 15
TOP_GENES = 15
MIN_ACTIVE_GENES = 10
NB_Z = 3.0
NB_TOPK = 30
NB_DOSE_TOPK = 10
ROW_GROUP_GENES = 256
MAX_LINES_LISTED = 12

# implementation constants (they change no value; 20-tables 3.1)
DOSEK_BATCH = 64
# pyarrow and pandas heap beyond common.INTERPRETER_GB, measured as 3.1 says: RSS after importing pyarrow and pandas
# and writing one gene_dd row group (256 genes x 283 drug-doses) 0.133 GB, minus 0.08, rounded up (design value 0.10)
RUNTIME_GB = 0.06
MAD_SD = 1.4826
TAIL_POINTS = (2, 3, 4, 5, 6, 8, 10)
# file bytes per row (3.2), measured on the seed-0 fixture (G 1,208) and its 4,006-gene scale data with float
# columns written without dictionary pages (TABLES-R1): gene_dd 54.4 / 55.2, line_effects 27.0 / 23.0, legacy
# drug_effects 61.0 / 41.3 B per row
GENE_DD_BYTES_PER_ROW = 56
LE_BYTES_PER_ROW = 27
DLT_BYTES_PER_ROW = 90
LEGACY_DE_BYTES_PER_ROW = 60
KEEP_ABS_Z = 3.0                    # legacy drug_effects rows: abs(z) >= this or q < Q_CUT (e1e107c KEEP_Z)

FX = "atlas/effects"
TD = "tensor"
TB = "tables"
# core's line x gene flags: `expressed` (2.3) and n_lines_expressing (2.6) are set where none of them is
LINE_FLAGS = ("line_cpm_lt_frac_median_line", "line_cpm_lt_frac_pooled_cpm", "line_no_reads")
INPUTS = {
    "keys_genes": f"{FX}/keys/genes.parquet", "keys_lines": f"{FX}/keys/lines.parquet",
    "keys_plates": f"{FX}/keys/plates.parquet", "keys_wells": f"{FX}/keys/wells.parquet",
    "keys_drugs": f"{FX}/keys/drugs.parquet", "keys_dds": f"{FX}/keys/dds.parquet",
    "keys_vps": f"{FX}/keys/vps.parquet",
    "lfc": f"{FX}/DD_lfc.npy", "lfc_W0": f"{FX}/DD_lfc_W0.npy", "z": f"{FX}/DD_z.npy",
    "z_unscaled": f"{FX}/DD_z_unscaled.npy", "q_up": f"{FX}/DD_qup.npy", "q_down": f"{FX}/DD_qdn.npy",
    "q_up_u": f"{FX}/DD_qup_unscaled.npy", "q_down_u": f"{FX}/DD_qdn_unscaled.npy",
    "lq_up": f"{FX}/DD_log10_qup.npy", "lq_down": f"{FX}/DD_log10_qdn.npy",
    "lq_up_u": f"{FX}/DD_log10_qup_unscaled.npy", "lq_down_u": f"{FX}/DD_log10_qdn_unscaled.npy",
    "call": f"{FX}/DD_call.npy", "call_u": f"{FX}/DD_call_unscaled.npy", "poseff": f"{FX}/DD_poseff.npy",
    "plate_offset": f"{FX}/plate_offset.npy", "plate_scale_gene": f"{FX}/plate_scale_gene.npy",
    "line_cpm": f"{FX}/line_cpm.npy",
    "DD_A": f"{FX}/DD_A.npy", "DD_A_uncorrected": f"{FX}/DD_A_uncorrected.npy", "DD_Az": f"{FX}/DD_Az.npy",
    "DD_Az_uncorrected": f"{FX}/DD_Az_uncorrected.npy", "DD_beta": f"{FX}/DD_beta.npy",
    "DD_beta_uncorrected": f"{FX}/DD_beta_uncorrected.npy", "DD_rcor": f"{FX}/DD_rcor.npy",
    "DD_rcor_uncorrected": f"{FX}/DD_rcor_uncorrected.npy",
    "core_genes": f"{FX}/genes.parquet", "core_lines": f"{FX}/lines.parquet", "core_plates": f"{FX}/plates.parquet",
    "core_wells": f"{FX}/wells.parquet", "core_dds": f"{FX}/drugdoses.parquet", "core_vps": f"{FX}/vps.parquet",
    "DDL_z": f"{TD}/DDL_z.npy", "DDL_z_unscaled": f"{TD}/DDL_z_unscaled.npy", "DDL_lfc": f"{TD}/DDL_lfc.npy",
    "DDL_lfc_W0": f"{TD}/DDL_lfc_W0.npy", "well_umi": f"{TD}/well_umi.npy",
    "file_index": "atlas/file_index.json",
    # legacy inputs (tables_legacy, legacy units only)
    "legacy_drugdose_csv": f"{FX}/drugdose.csv", "legacy_line_measured": f"{TD}/line_measured.npy",
    "legacy_posunc": f"{FX}/DD_posunc.npy", "legacy_lines_csv": f"{FX}/lines.csv",
    "legacy_wells_csv": f"{FX}/wells.csv",
}
WRITERS = {"atlas": "build", FX: "effects", TD: "tensor"}
LINE_META = {"cell_name": "cell_name", "depmap_id": "Cell_ID_DepMap", "cellosaurus_id": "Cell_ID_Cellosaur"}

# ----------------------------------------------------------------------------- deprecated names (20-tables 6.1)
DEPRECATED = {n: "explorer-export" for n in (
    "KEEP_Z", "PATTERNS", "ABUNDANCE_UNTRUSTED", "CC_CLEARED", "DEPLETE_Z", "DOCS", "_dd_gene_scale", "_dmso_offset",
    "_line_lists", "_tables_v5", "cc_pct", "dose_patterns", "drug_grid", "flag_strings", "gene_flag_inputs",
    "line_counts", "nb_gene_mask", "parse_partners", "CC_FLAG", "cc_rule", "dd_flags_of_record", "line_selectivity",
    "selective_mask", "neighbour_wells", "flags_of_record", "dose_plates_text", "_tp53_status", "DD_FROM_DRUGS",
    "SEL_Z", "SEL_MIN_GENES", "NB_SHARE", "NB_TIERS", "LFC_MIN", "Q_CUT")}


def __getattr__(name):
    if name in DEPRECATED:
        return getattr(importlib.import_module("tahoemap.tables_legacy"), name)
    raise AttributeError(f"module 'tahoemap.tables' has no attribute {name!r}")


def log(msg):
    common.log(msg)


# ----------------------------------------------------------------------------- inputs (1.1; 4)
def _path(out, key):
    return os.path.join(out, *INPUTS[key].split("/"))


def _writer_of(rel):
    for pre in (FX, TD, "atlas"):
        if rel.startswith(pre + "/"):
            return WRITERS[pre]
    return "?"


def _require(out, key):
    p = _path(out, key)
    if not os.path.exists(p):
        rel = INPUTS[key]
        raise SystemExit(f"tables: {rel} is missing (written by the {_writer_of(rel)} stage); run that stage first")
    return p


def _cols(out, key, g0, g1, dtype=np.float32):
    """Columns g0:g1 of a D x G (or P x G, VP x G, L x G) array, copied; the memory map is closed."""
    m = np.load(_require(out, key), mmap_mode="r")
    try:
        a = np.array(m[:, g0:g1], dtype=dtype)
    finally:
        common.close_memmap(m)
        del m
    return a


def _rows(out, key, r0, r1, dtype=np.float32):
    m = np.load(_require(out, key), mmap_mode="r")
    try:
        a = np.array(m[r0:r1], dtype=dtype)
    finally:
        common.close_memmap(m)
        del m
    return a


def _rows_at(out, key, idx, dtype=np.float32):
    m = np.load(_require(out, key), mmap_mode="r")
    try:
        a = np.array(m[np.asarray(idx, dtype=np.int64)], dtype=dtype)
    finally:
        common.close_memmap(m)
        del m
    return a


def _whole(out, key, dtype=np.float32):
    m = np.load(_require(out, key), mmap_mode="r")
    try:
        a = np.array(m, dtype=dtype)
    finally:
        common.close_memmap(m)
        del m
    return a


def _shape(out, key):
    m = np.load(_require(out, key), mmap_mode="r")
    try:
        return tuple(m.shape)
    finally:
        common.close_memmap(m)
        del m


def _mask_cols(out, fid, g0, g1):
    """Columns g0:g1 of a dense (dd, gene) flag mask (the final mask as written)."""
    p = os.path.join(out, *flags.flag_folder(fid).split("/"), f"{fid}.npy")
    m = np.load(p, mmap_mode="r")
    try:
        return np.array(m[:, g0:g1], dtype=bool)
    finally:
        common.close_memmap(m)
        del m


def _mask_rows(out, fid, d0, d1):
    """Rows d0:d1 of a dense (dd, gene) flag mask (the final mask as written)."""
    p = os.path.join(out, *flags.flag_folder(fid).split("/"), f"{fid}.npy")
    m = np.load(p, mmap_mode="r")
    try:
        return np.array(m[d0:d1], dtype=bool)
    finally:
        common.close_memmap(m)
        del m


def _table(out, key, columns=None):
    _require(out, key)
    return pd.read_parquet(_path(out, key), columns=columns)


class Ctx:
    """Inputs and running results of one run."""


def _metadata_lines(out, ctx):
    """Labels cell_name, depmap_id, cellosaurus_id per line from the Tahoe cell-line metadata (file_index.json);
    '' when absent (recorded in missing_inputs)."""
    L = ctx.L
    res = {k: np.full(L, "", dtype=object) for k in LINE_META}
    fi = common.read_json(_path(out, "file_index"), {}) or {}
    paths = [os.path.normpath(str(p).replace("\\", "/")) for p in (fi.get("cell_line") or [])]
    base = os.path.dirname(_path(out, "file_index"))
    data_dir = str(fi.get("data_dir") or "")
    found = None
    for p in paths:
        for cand in (p, os.path.join(data_dir, p), os.path.join(base, p)):
            if cand and os.path.exists(cand):
                found = cand
                break
        if found:
            break
    if found is None:
        ctx.missing.append({"path": "cell-line metadata (atlas/file_index.json cell_line)",
                            "columns_left_empty": ["lines.cell_name", "lines.depmap_id", "lines.cellosaurus_id"]})
        return res
    import pyarrow.parquet as pq
    names = set(pq.read_schema(found).names)
    want = [c for c in ("cell_line_id", "Cell_ID_Cellosaur", *LINE_META.values()) if c in names]
    meta = pd.read_parquet(found, columns=list(dict.fromkeys(want)))
    idc = "cell_line_id" if "cell_line_id" in meta.columns else ("Cell_ID_Cellosaur" if "Cell_ID_Cellosaur" in
                                                                 meta.columns else None)
    left = [f"lines.{k}" for k, src in LINE_META.items() if src not in meta.columns]
    if idc is None:
        left = [f"lines.{k}" for k in LINE_META]
    if left:
        ctx.missing.append({"path": common.printable(os.path.basename(found)), "columns_left_empty": left})
    if idc is None:
        return res
    meta = meta.dropna(subset=[idc]).drop_duplicates(subset=[idc], keep="first")
    meta[idc] = meta[idc].astype(str)
    lid = ctx.lines["cell_line_id"].fillna("").astype(str).to_numpy(dtype=object)
    for k, src in LINE_META.items():
        if src in meta.columns:
            mp = dict(zip(meta[idc], meta[src].fillna("").astype(str)))
            res[k] = np.array([mp.get(x, "") if x else "" for x in lid], dtype=object)
    return res


def load_context(out, opts) -> Ctx:
    """Keys, core tables and the shapes of the inputs."""
    ctx = Ctx()
    ctx.out = out
    ctx.missing = []
    ctx.memory_gb = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())
    ctx.vehicle_rule = common.vehicle_rule(getattr(opts, "vehicle", None))
    for k in ("keys_genes", "keys_lines", "keys_plates", "keys_wells", "keys_drugs", "keys_dds", "keys_vps"):
        _require(out, k)
    ctx.genes = keys.read(out, "gene").sort_values("col").reset_index(drop=True)
    ctx.lines = keys.read(out, "line").sort_values("line").reset_index(drop=True)
    ctx.plates = keys.read(out, "plate").sort_values("plate").reset_index(drop=True)
    ctx.wells_k = keys.read(out, "well").sort_values("w").reset_index(drop=True)
    ctx.drugs = keys.read(out, "drug").sort_values("drug_rank").reset_index(drop=True)
    ctx.dds = keys.read(out, "dd").sort_values("dd").reset_index(drop=True)
    ctx.vps = keys.read(out, "vp").sort_values("vp").reset_index(drop=True)
    ctx.G, ctx.L, ctx.P, ctx.N = len(ctx.genes), len(ctx.lines), len(ctx.plates), len(ctx.wells_k)
    ctx.DR, ctx.D, ctx.VP = len(ctx.drugs), len(ctx.dds), len(ctx.vps)
    ctx.core_genes = _table(out, "core_genes").sort_values("col").reset_index(drop=True)
    ctx.core_lines = _table(out, "core_lines").sort_values("line").reset_index(drop=True)
    ctx.core_plates = _table(out, "core_plates").sort_values("plate").reset_index(drop=True)
    ctx.core_wells = _table(out, "core_wells").sort_values("w").reset_index(drop=True)
    ctx.core_dds = _table(out, "core_dds").sort_values("dd").reset_index(drop=True)
    ctx.core_vps = _table(out, "core_vps").sort_values("vp").reset_index(drop=True)
    D, G, L = ctx.D, ctx.G, ctx.L
    for k in ("lfc", "lfc_W0", "z", "z_unscaled", "q_up", "q_down", "q_up_u", "q_down_u", "lq_up", "lq_down",
              "lq_up_u", "lq_down_u", "call", "call_u", "poseff"):
        if _shape(out, k) != (D, G):
            raise SystemExit(f"tables: {INPUTS[k]} has shape {_shape(out, k)}, the keys give ({D}, {G}); rerun effects")
    for k in ("DDL_z", "DDL_z_unscaled", "DDL_lfc", "DDL_lfc_W0"):
        if _shape(out, k) != (G, D, L):
            raise SystemExit(f"tables: {INPUTS[k]} has shape {_shape(out, k)}, the keys give ({G}, {D}, {L}); rerun "
                             "tensor")
    for k in ("DD_A", "DD_A_uncorrected", "DD_Az", "DD_Az_uncorrected", "DD_beta", "DD_beta_uncorrected", "DD_rcor",
              "DD_rcor_uncorrected"):
        if _shape(out, k) != (D, L):
            raise SystemExit(f"tables: {INPUTS[k]} has shape {_shape(out, k)}, not ({D}, {L}); rerun effects")
    # design vectors
    ctx.dd_drug = ctx.dds["drug_rank"].to_numpy(np.int64)
    ctx.dd_conc = ctx.dds["conc"].to_numpy(np.float64)
    ctx.is_vehicle_dd = common.is_vehicle(ctx.dds["drug"].astype(str).tolist(), ctx.vehicle_rule)
    ctx.is_vehicle_drug = common.is_vehicle(ctx.drugs["drug"].astype(str).tolist(), ctx.vehicle_rule)
    ctx.drug_dds = [np.flatnonzero(ctx.dd_drug == r) for r in range(ctx.DR)]       # ascending dd
    ctx.n_doses = np.array([len(ctx.drug_dds[r]) for r in ctx.dd_drug], dtype=np.int64)
    ctx.dose_index = np.zeros(D, dtype=np.int64)
    for r in range(ctx.DR):
        ctx.dose_index[ctx.drug_dds[r]] = np.arange(len(ctx.drug_dds[r]))
    ctx.K_o = max([len(x) - 1 for x in ctx.drug_dds] + [0])
    # wells: plate, slot from the keys; dd, vp, used from core
    cw = ctx.core_wells
    ctx.w_plate = ctx.wells_k["plate"].to_numpy(np.int64)
    ctx.w_slot = ctx.wells_k["slot"].to_numpy(np.int64)
    ctx.w_dd = cw["dd"].to_numpy(np.int64)
    ctx.w_vp = cw["vp"].to_numpy(np.int64)
    ctx.w_used = cw["used_in_dd"].to_numpy(bool) & (ctx.w_dd >= 0)
    ctx.used_w = [np.asarray(x, dtype=np.int64) if x is not None else np.zeros(0, np.int64)
                  for x in ctx.core_dds["used_w"]]
    # used-well count matrices (D x P per plate, D x VP per group)
    ctx.A_plate = np.zeros((D, ctx.P), dtype=np.float64)
    ctx.A_vp = np.zeros((D, ctx.VP), dtype=np.float64)
    for d, ws in enumerate(ctx.used_w):
        if ws.size:
            np.add.at(ctx.A_plate[d], ctx.w_plate[ws], 1.0)
            v = ctx.w_vp[ws]
            v = v[v >= 0]
            np.add.at(ctx.A_vp[d], v, 1.0)
    ctx.n_used = np.array([x.size for x in ctx.used_w], dtype=np.int64)
    return ctx


# ----------------------------------------------------------------------------- small numeric helpers
def _median_last(V):
    """Median over the last axis ignoring NaN (sort-based; NaN sorts last; all-NaN -> NaN) and the counts."""
    k = np.isfinite(V).sum(axis=-1)
    S = np.sort(V, axis=-1)
    lo = np.take_along_axis(S, np.maximum((k - 1) // 2, 0)[..., None], axis=-1)[..., 0]
    hi = np.take_along_axis(S, np.maximum(k // 2, 0)[..., None], axis=-1)[..., 0]
    with np.errstate(invalid="ignore"):
        med = np.where(k > 0, (lo.astype(np.float64) + hi) / 2, np.nan)
    return med, k


def _robust_sd(V, kmin=2):
    """1.4826 x median of abs(v - median) over the last axis (finite values), NaN when fewer than kmin; and n."""
    med, k = _median_last(V)
    dev = np.abs(V - med[..., None])
    mad, _ = _median_last(dev)
    return np.where(k >= kmin, MAD_SD * mad, np.nan), k


class _Lists:
    """A list column of one chunk (20-tables 2.2): the length of every row's list and the flattened values; written
    as a pyarrow ListArray from offsets cumsum(counts) (no Python object per row)."""
    __slots__ = ("counts", "values")

    def __init__(self, counts, values):
        self.counts = np.asarray(counts).ravel().astype(np.int32)
        self.values = np.asarray(values)

    def __len__(self):
        return int(self.counts.size)

    def slice(self, i0, i1):
        v0 = int(self.counts[:i0].sum(dtype=np.int64))
        v1 = v0 + int(self.counts[i0:i1].sum(dtype=np.int64))
        return _Lists(self.counts[i0:i1], self.values[v0:v1])

    def row(self, i):
        v0 = int(self.counts[:i].sum(dtype=np.int64))
        return self.values[v0:v0 + int(self.counts[i])]


def _best(S, axis):
    """(index of the first maximum along axis, n_tied = other members equal to the maximum, has); S holds -inf where
    a member is not eligible."""
    b = np.argmax(S, axis=axis)
    mx = np.max(S, axis=axis)
    has = np.isfinite(mx)
    tied = (S == np.expand_dims(mx, axis)).sum(axis=axis) - 1
    return np.where(has, b, -1), np.where(has, tied, 0), has


def _take(V, b, axis):
    """V at index b along axis (b = -1 gives NaN)."""
    bb = np.maximum(b, 0)
    v = np.take_along_axis(V, np.expand_dims(bb, axis), axis=axis).squeeze(axis)
    return np.where(b >= 0, v, np.nan)


def _code_ids(masks: dict, n):
    """flags.ids_column of several masks, coded: bit k = mask k (ids sorted), mapped through the 2^k id strings."""
    items = sorted(masks.items())
    code = np.zeros(n, dtype=np.int64)
    for k, (_, m) in enumerate(items):
        code |= np.asarray(m, dtype=bool).ravel().astype(np.int64) << k
    table = np.array([";".join(fid for k, (fid, _) in enumerate(items) if (c >> k) & 1)
                      for c in range(1 << len(items))], dtype=object)
    return table[code]


def _flag_ids_of(out, level):
    """Ids of the registry flags of one level whose files exist (stages effects, tensor, tables)."""
    res = []
    for fid in flags.ids(level=tuple(level)):
        e = flags.entry(fid)
        if e.stage not in ("effects", "tensor", "tables"):
            continue
        p = os.path.join(out, *flags.flag_folder(fid).split("/"), f"{fid}.npy")
        if os.path.exists(p):
            res.append(fid)
    return res


# ----------------------------------------------------------------------------- memory (3.1)
def bytes_per_gene_a(dims):
    """Phase A per gene: the float32 slab and cal_hist_add's selection, float64 values, bin index and sign (measured
    28-32 B per (dd, line) cell at chunk 8, TABLES-R1)."""
    return 32 * int(dims.D) * int(dims.L)


def bytes_per_gene_b(dims):
    return 72 * int(dims.D) * int(dims.L) + 200 * int(dims.D)


def bytes_per_gene_c(dims, k_o=2):
    return 4 * int(dims.D) * (4 + 4 * int(k_o))


def bytes_per_dd_d(dims):
    return 26 * int(dims.G)


# bytes per unit of what the phases hold besides their chunk (20-tables 3.1), measured at chunk 1 (TABLES-R1): on the
# seed-0 fixture (TAHOEMAP_TEST_CHUNKS=min) and at D 1,132, L 50 on synthetic inputs (phase B, D1 and A benches)
CTX_BYTES_PER_GENE = 340            # load_context and _labels: keys, core genes, symbols, labels (330 on the fixture)
CTX_BYTES_PER_DD = 800              # drug-dose keys, core drugdoses, labels, design matrices
CTX_BYTES_PER_WELL = 300            # well keys and core wells
PAIR_FRAME_BYTES = 100              # well_pairs (24 B per row) and dd_pairs (73 B) per well pair, C to _write_pairs
GENE_DD_BUFFER_BYTES = 180          # buffered gene_dd row: 119-121 B on the fixture, 161 B at D 1,132
ROW_GROUP_WRITE_BYTES = 80          # per row of a row group being written: arrow arrays and column chunk (55-79 B)
LE_BUFFER_BYTES = 260               # buffered line_effects row (253 B)
DLT_BUFFER_BYTES = 120              # buffered drug_line_top row (113 B)
DE_BUFFER_BYTES = 120               # buffered legacy drug_effects row (116 B)
GENES_TABLE_BYTES = 2500            # genes.parquet: its columns, the frame and the arrow table while written, per gene
PAIR_WRITE_BYTES = 140             # well_pairs and dd_pairs written (_write_pairs): columns, frames, per well pair
LEGACY_IMPORTS_GB = 0.008          # tables_legacy and scipy.sparse, imported by _legacy_dd (RSS +8 MB)


def _ctx_gb(G, D, N):
    return (CTX_BYTES_PER_GENE * G + CTX_BYTES_PER_DD * D + CTX_BYTES_PER_WELL * N) / 1e9


def _holds(phase, dims, k_o=2, kept_per_gene=None, members=None):
    """GB held through a phase at chunk 1 (20-tables 3.1), by name; every phase holds the context. kept_per_gene:
    legacy drug_effects rows per gene (default 0.10 x D); members: GMT members of the scaled sets (default
    0.05 x D x G). Within D1 the largest step is counted: F1-F4 (computed and final D x G masks; for F1-F3 the plate
    arrays and one drug-dose block), F7-F11 (the dense D x D fields of one flag, about 26 B per pair) or the writing
    of well_pairs and dd_pairs."""
    G, D, L, N, P, VP = (int(dims.G), int(dims.D), int(dims.L), int(dims.N), int(dims.P), int(dims.VP))
    kept = 0.10 * D if kept_per_gene is None else float(kept_per_gene)
    members = 0.05 * D * G if members is None else float(members)
    s3 = D * G / 1e9
    pairs = N * min(max(N - 1, 0), 95)
    h = {"runtime": RUNTIME_GB, "context": _ctx_gb(G, D, N)}
    if phase == "A":
        h.update({"histograms": 2 * 1001 * 8 / 1e9, "gene_slab": bytes_per_gene_a(dims) / 1e9})
    elif phase == "B0":
        h.update({"s3": s3, "column_block": ROW_GROUP_GENES * D * 4 * 2 / 1e9})
    elif phase == "C":
        h.update({"s3": s3, "count_matrices": (2 + 2 * k_o) * D * D * 4 / 1e9,
                  "pair_frames": pairs * 400 / 1e9,
                  "dose_k_batch": min(max(D - 1, 0), DOSEK_BATCH) * G * 5 / 1e9,
                  "product_chunk": bytes_per_gene_c(dims, k_o) / 1e9})
    elif phase == "D1":
        h.update({"pair_frames": pairs * PAIR_FRAME_BYTES / 1e9, "nb_masks": 5 * D * D / 1e9,
                  "legacy_imports": LEGACY_IMPORTS_GB})
        steps = {"dd_gene_flags": {"masks": 2 * D * G / 1e9, "plate_arrays": (P + VP) * G * 8 / 1e9,
                                   "dd_block": bytes_per_dd_d(dims) / 1e9},
                 "pair_flags": {"pair_fields": 26 * D * D / 1e9},
                 "pair_files": {"pair_write": pairs * PAIR_WRITE_BYTES / 1e9}}
        h.update(max(steps.values(), key=lambda x: sum(x.values())))
    elif phase == "B":
        h.update({"nb_masks": 5 * D * D / 1e9, "legacy_imports": LEGACY_IMPORTS_GB,
                  "gene_dd_buffer": ROW_GROUP_GENES * D * GENE_DD_BUFFER_BYTES / 1e9,
                  "row_group_write": ROW_GROUP_GENES * D * ROW_GROUP_WRITE_BYTES / 1e9,
                  "drug_effects_buffer": ROW_GROUP_GENES * kept * DE_BUFFER_BYTES / 1e9,
                  "line_effects_buffer": ROW_GROUP_GENES * L * LE_BUFFER_BYTES / 1e9,
                  "drug_line_top_buffer": ROW_GROUP_GENES * 2 * TOP_CELLS * DLT_BUFFER_BYTES / 1e9,
                  "gene_columns": G * 70 * 8 / 1e9, "dl_accumulators": D * L * 16 * 8 / 1e9,
                  "gene_chunk": bytes_per_gene_b(dims) / 1e9})
    elif phase == "E":
        h.update({"nb_masks": 5 * D * D / 1e9, "legacy_imports": LEGACY_IMPORTS_GB, "gene_columns": G * 70 * 8 / 1e9,
                  "dd_rows": DD_ROWS * G * 18 / 1e9, "gmt_members": (2 * members * 4 + 4 * D * 112) / 1e9,
                  "genes_table": G * GENES_TABLE_BYTES / 1e9, "small_tables": (D * 3000 + N * 1500) / 1e9 + 0.005,
                  "z_row": G * 4 * 4 / 1e9})
    return h


def _chunk(ctx, per_unit, n, fixed_gb):
    return common.chunk_size(ctx.memory_gb, per_unit, n, fixed_gb=fixed_gb + RUNTIME_GB)


# ----------------------------------------------------------------------------- phase A: calibration (2.18)
N_BINS = int(round(CAL_Z_MAX / CAL_STEP)) + 1


def cal_hist_add(hist_pos, hist_neg, Z, zpool):
    """Adds the null values of one gene chunk: Z (c, D, L) per-line z, zpool (c, D) pooled z; null = finite per-line
    z at drug-doses with abs(pooled z) < NULL_POOLED_Z. Bins of CAL_STEP (last bin = CAL_Z_MAX and above)."""
    with np.errstate(invalid="ignore"):
        sel = (np.abs(zpool) < NULL_POOLED_Z)[:, :, None] & np.isfinite(Z)
    v = Z[sel].astype(np.float64)
    idx = np.minimum(np.floor(np.abs(v) / CAL_STEP), N_BINS - 1).astype(np.int64)
    pos = v >= 0
    hist_pos += np.bincount(idx[pos], minlength=N_BINS).astype(np.int64)
    hist_neg += np.bincount(idx[~pos], minlength=N_BINS).astype(np.int64)


def calibrate(hist_pos, hist_neg, n_ref, D):
    """t and the calibration record from the null histograms (20-tables 2.18)."""
    hp = np.asarray(hist_pos, dtype=np.int64)
    hn = np.asarray(hist_neg, dtype=np.int64)
    n = int(hp.sum() + hn.sum())
    rec = {"line_fold_min": STRONG_LFC, "null_values": n, "n_dd_reference": float(n_ref),
           "reached_grid_end": False, "null_empty": n == 0}
    if n == 0:
        t = LINE_Z_FLOOR
        rec.update({"line_z_threshold": t, "expected_chance": None, "expected_chance_all_dd": None,
                    "null_tail": {f"{x:g}": None for x in TAIL_POINTS},
                    "null_tail_up": {f"{x:g}": None for x in TAIL_POINTS},
                    "null_tail_down": {f"{x:g}": None for x in TAIL_POINTS},
                    "lines_up_chance_rate": None, "lines_down_chance_rate": None})
        return t, rec
    tail_all = np.cumsum((hp + hn)[::-1])[::-1] / n
    tail_up = np.cumsum(hp[::-1])[::-1] / n
    tail_dn = np.cumsum(hn[::-1])[::-1] / n
    k0 = int(round(LINE_Z_FLOOR / CAL_STEP))
    ok = np.flatnonzero(tail_all[k0:] * float(n_ref) <= LINE_CHANCE_MAX)
    if ok.size:
        k = k0 + int(ok[0])
        t = round(k * CAL_STEP, 10)
    else:
        k = N_BINS - 1
        t = CAL_Z_MAX
        rec["reached_grid_end"] = True
        log(f"  WARNING: no per-line cut up to {CAL_Z_MAX:g} meets the chance rule; t = {CAL_Z_MAX:g}")
    kx = {x: min(int(round(x / CAL_STEP)), N_BINS - 1) for x in TAIL_POINTS}
    kz = min(int(round(LINE_Z / CAL_STEP)), N_BINS - 1)
    rec.update({"line_z_threshold": t, "expected_chance": float(tail_all[k] * n_ref),
                "expected_chance_all_dd": float(tail_all[k] * D),
                "null_tail": {f"{x:g}": float(tail_all[kx[x]]) for x in TAIL_POINTS},
                "null_tail_up": {f"{x:g}": float(tail_up[kx[x]]) for x in TAIL_POINTS},
                "null_tail_down": {f"{x:g}": float(tail_dn[kx[x]]) for x in TAIL_POINTS},
                "lines_up_chance_rate": float(tail_up[kz]), "lines_down_chance_rate": float(tail_dn[kz])})
    return t, rec


def phase_a(ctx):
    out, G, D = ctx.out, ctx.G, ctx.D
    dims = common.Dims(G=G, N=ctx.N, L=ctx.L, D=D, DR=ctx.DR, P=ctx.P, NP=0, VP=ctx.VP, K=0)
    c = _chunk(ctx, bytes_per_gene_a(dims), G, 2 * N_BINS * 8 / 1e9)
    ctx.chunk_a = c
    hp = np.zeros(N_BINS, dtype=np.int64)
    hn = np.zeros(N_BINS, dtype=np.int64)
    n_fin = np.zeros(G, dtype=np.int64)
    for g0 in range(0, G, c):
        g1 = min(G, g0 + c)
        zp = _cols(out, "z", g0, g1).T
        n_fin[g0:g1] = np.isfinite(zp).sum(axis=1)
        Z = _rows(out, "DDL_z", g0, g1)
        cal_hist_add(hp, hn, Z, zp)
        del Z, zp
    n_ref = float(np.median(n_fin)) if G else 0.0
    t, rec = calibrate(hp, hn, n_ref, D)
    rec["null_genes"] = int(G)
    ctx.t = float(t)
    ctx.cal = rec
    log(f"  per-line cut t = {t:g} (null values {rec['null_values']:,}; expected chance {rec['expected_chance']})")


# ----------------------------------------------------------------------------- phase B0: signs (2.16)
def phase_b0(ctx):
    out, G, D = ctx.out, ctx.G, ctx.D
    s3 = np.zeros((D, G), dtype=np.int8)
    nsig = np.zeros(D, dtype=np.int64)
    for g0 in range(0, G, ROW_GROUP_GENES):
        g1 = min(G, g0 + ROW_GROUP_GENES)
        z = _cols(out, "z", g0, g1)
        with np.errstate(invalid="ignore"):
            s3[:, g0:g1] = np.where(np.abs(z) >= NB_Z, np.sign(z), 0).astype(np.int8)
        call = _cols(out, "call", g0, g1, np.int8)
        nsig += (call != 0).sum(axis=1)
        del z, call
    ctx.s3 = s3
    ctx.nsig = nsig


# ----------------------------------------------------------------------------- phase C: neighbour statistics
def well_pairs(w_plate, w_slot, w_dd, dd_drug):
    """Every ordered pair of two different wells on one plate (plates in key order, wells ascending): geometry and
    drug-doses (20-tables 2.15). Returns a DataFrame in (w_a, w_b) order."""
    w_plate = np.asarray(w_plate, dtype=np.int64)
    w_slot = np.asarray(w_slot, dtype=np.int64)
    w_dd = np.asarray(w_dd, dtype=np.int64)
    known = w_slot >= 0
    row = np.where(known, w_slot // 12, -1)
    colm = np.where(known, w_slot % 12, -1)
    A, B = [], []
    for p in np.unique(w_plate):
        ws = np.flatnonzero(w_plate == p)
        n = ws.size
        if n < 2:
            continue
        a = np.repeat(ws, n)
        b = np.tile(ws, n)
        m = a != b
        A.append(a[m])
        B.append(b[m])
    a = np.concatenate(A) if A else np.zeros(0, np.int64)
    b = np.concatenate(B) if B else np.zeros(0, np.int64)
    o = np.lexsort((b, a))
    a, b = a[o], b[o]
    kn = known[a] & known[b]
    dr = np.where(kn, np.abs(row[a] - row[b]), -1)
    dc = np.where(kn, np.abs(colm[a] - colm[b]), -1)
    cheb = np.where(kn, np.maximum(dr, dc), -1)
    orient = np.full(a.size, -1, dtype=np.int64)
    orient[kn & (cheb >= 3)] = 4
    orient[kn & (cheb == 2)] = 3
    one = kn & (cheb == 1)
    orient[one & (dr == 0)] = 0
    orient[one & (dr != 0) & (dc == 0)] = 1
    orient[one & (dr != 0) & (dc != 0)] = 2
    da, db = w_dd[a], w_dd[b]
    dd_drug = np.asarray(dd_drug, dtype=np.int64)
    ra = np.where(da >= 0, dd_drug[np.maximum(da, 0)], -1)
    rb = np.where(db >= 0, dd_drug[np.maximum(db, 0)], -2)
    return pd.DataFrame({"w_a": a.astype(np.int32), "w_b": b.astype(np.int32),
                         "plate": w_plate[a].astype(np.int16), "dd_a": da.astype(np.int32),
                         "dd_b": db.astype(np.int32), "same_dd": (da == db) & (da >= 0),
                         "same_drug": ra == rb, "dr": dr.astype(np.int8), "dc": dc.astype(np.int8),
                         "cheb": cheb.astype(np.int8), "orient": orient.astype(np.int8)})


def pair_geometry(wp):
    """Per ordered drug-dose pair with wells on a common plate: geometry columns of dd_pairs (2.16 step 4)."""
    m = (wp["dd_a"].to_numpy() >= 0) & (wp["dd_b"].to_numpy() >= 0) & (wp["dd_a"].to_numpy() != wp["dd_b"].to_numpy())
    f = wp.loc[m, ["dd_a", "dd_b", "plate", "cheb", "orient"]]
    a = f["dd_a"].to_numpy(np.int64)
    b = f["dd_b"].to_numpy(np.int64)
    pl = f["plate"].to_numpy(np.int64)
    ch = f["cheb"].to_numpy(np.int64)
    orr = f["orient"].to_numpy(np.int64)
    big = 1 << 20
    chk = np.where(ch >= 0, ch, big)
    ork = np.where(orr >= 0, orr, big)
    o = np.lexsort((pl, ork, chk, b, a))
    a, b, pl, ch, orr, chk, ork = (x[o] for x in (a, b, pl, ch, orr, chk, ork))
    start = np.r_[True, (a[1:] != a[:-1]) | (b[1:] != b[:-1])] if a.size else np.zeros(0, bool)
    gid = np.cumsum(start) - 1
    first = np.flatnonzero(start)
    n_g = first.size
    cm = chk[first]
    om = ork[first]
    at_min = (chk == cm[gid]) & (ork == om[gid])
    plates_pairs = pd.DataFrame({"g": gid, "p": pl}).drop_duplicates()
    n_pl = np.bincount(plates_pairs["g"].to_numpy(), minlength=n_g)
    return pd.DataFrame({
        "dd": a[first].astype(np.int32), "dd_b": b[first].astype(np.int32),
        "n_shared_plates": n_pl.astype(np.int8),
        "cheb_min": np.where(cm == big, -1, cm).astype(np.int8),
        "orient_at_min": np.where(om == big, -1, om).astype(np.int8),
        "plate_at_min": np.where(cm == big, -1, pl[first]).astype(np.int16),
        "n_well_pairs_at_min": np.bincount(gid[at_min], minlength=n_g).astype(np.int16),
        "n_touching_well_pairs": np.bincount(gid[ch == 1], minlength=n_g).astype(np.int16)})


def _other_doses(ctx):
    """o[k, d]: the k-th other drug-dose of d's drug in dd order (-1 when none), k < K_o."""
    K = max(ctx.K_o, 0)
    o = np.full((K, ctx.D), -1, dtype=np.int64)
    for r in range(ctx.DR):
        ds = ctx.drug_dds[r]
        for d in ds:
            others = ds[ds != d]
            o[:len(others), d] = others
    return o


def _top_called(ctx):
    """Per drug-dose b: its top called tokens by abs(z) descending, then col (keys.top_k, NB_TOPK), the tied count."""
    out, D, G = ctx.out, ctx.D, ctx.G
    cols = np.arange(G, dtype=np.int64)
    tops, tied = [], np.zeros(D, dtype=np.int64)
    for d0 in range(0, D, 64):
        d1 = min(D, d0 + 64)
        zr = _rows(out, "z", d0, d1)
        cr = _rows(out, "call", d0, d1, np.int8)
        for i in range(d1 - d0):
            called = np.flatnonzero(cr[i] != 0)
            if called.size == 0:
                tops.append(np.zeros(0, np.int64))
                continue
            idx, tb, _ = keys.top_k(np.abs(zr[i, called].astype(np.float64)), NB_TOPK, key=cols[called])
            tops.append(called[idx])
            tied[d0 + i] = tb
    return tops, tied


def phase_c(ctx):
    """well_pairs, the count matrices of 2.16 step 2 and the dd_pairs table."""
    out, D, G = ctx.out, ctx.D, ctx.G
    wp = well_pairs(ctx.w_plate, ctx.w_slot, ctx.w_dd, ctx.dd_drug)
    ctx.well_pairs = wp
    geo = pair_geometry(wp)
    o = _other_doses(ctx)
    K = o.shape[0]
    tops, tied_b = _top_called(ctx)
    ctx.top_called = tops
    dims = common.Dims(G=G, N=ctx.N, L=ctx.L, D=D, DR=ctx.DR, P=ctx.P, NP=0, VP=ctx.VP, K=0)
    fixed = (D * G + (2 + 2 * K) * D * D * 4) / 1e9
    c = _chunk(ctx, bytes_per_gene_c(dims, K), G, fixed)
    ctx.chunk_c = c
    SH = np.zeros((D, D), dtype=np.float32)
    TM = np.zeros((D, D), dtype=np.float32)
    Ck = [np.zeros((D, D), dtype=np.float32) for _ in range(K)]
    Rk = [np.zeros((D, D), dtype=np.float32) for _ in range(K)]
    top_rows = np.repeat(np.arange(D), [t.size for t in tops])
    top_cols = np.concatenate(tops) if tops else np.zeros(0, np.int64)
    s3 = ctx.s3
    for g0 in range(0, G, c):
        g1 = min(G, g0 + c)
        sig = _cols(out, "call", g0, g1, np.int8)
        s = s3[:, g0:g1]
        Pf = (sig > 0).astype(np.float32)
        Nf = (sig < 0).astype(np.float32)
        P3 = (s > 0).astype(np.float32)
        N3 = (s < 0).astype(np.float32)
        SH += Pf @ P3.T + Nf @ N3.T
        sel = (top_cols >= g0) & (top_cols < g1)
        T = np.zeros((D, g1 - g0), dtype=np.int8)
        T[top_rows[sel], top_cols[sel] - g0] = sig[top_rows[sel], top_cols[sel] - g0]
        TM += P3 @ (T > 0).astype(np.float32).T + N3 @ (T < 0).astype(np.float32).T
        for k in range(K):
            ok = (o[k] >= 0)[:, None]
            ok_k = np.maximum(o[k], 0)
            P3o = P3[ok_k] * ok
            N3o = N3[ok_k] * ok
            Ck[k] += (Pf * P3o) @ P3.T + (Nf * N3o) @ N3.T
            Rk[k] += Pf @ (P3 * P3o).T + Nf @ (N3 * N3o).T
        del sig, Pf, Nf, P3, N3, T
    a = geo["dd"].to_numpy(np.int64)
    b = geo["dd_b"].to_numpy(np.int64)
    shared = SH[a, b].astype(np.int64)
    nsig = ctx.nsig
    ntop = np.array([t.size for t in tops], dtype=np.int64)
    conc = ctx.dd_conc
    dr = ctx.dd_drug
    n_higher = np.array([int(np.sum(conc[ctx.drug_dds[dr[d]]] > conc[d])) for d in range(D)], dtype=np.int64)
    n_lower = np.array([int(np.sum(conc[ctx.drug_dds[dr[d]]] < conc[d])) for d in range(D)], dtype=np.int64)
    with np.errstate(invalid="ignore", divide="ignore"):
        share = np.where(nsig[a] > 0, shared / np.maximum(nsig[a], 1), np.nan)
        top_share = np.where(ntop[b] > 0, TM[a, b] / np.maximum(ntop[b], 1), np.nan)
    # other_share over the comparison doses of a; partner_own_share over the other doses of b
    other = np.full(a.size, np.nan)
    other_dd = np.full(a.size, -1, dtype=np.int64)
    partner = np.full(a.size, np.nan)
    for k in range(K):
        y = o[k][a]
        okk = y >= 0
        cmp_ok = okk & np.where(n_higher[a] > 0, conc[np.maximum(y, 0)] > conc[a], conc[np.maximum(y, 0)] < conc[a])
        with np.errstate(invalid="ignore", divide="ignore"):
            v = np.where(cmp_ok & (shared > 0), Ck[k][a, b] / np.maximum(shared, 1), np.nan)
        better = np.isfinite(v) & (~np.isfinite(other) | (v > other) | ((v == other) & (y < other_dd)))
        other = np.where(better, v, other)
        other_dd = np.where(better, y, other_dd)
        yb = o[k][b]
        with np.errstate(invalid="ignore", divide="ignore"):
            vb = np.where((yb >= 0) & (shared > 0), Rk[k][a, b] / np.maximum(shared, 1), np.nan)
        partner = np.where(np.isfinite(vb) & (~np.isfinite(partner) | (vb > partner)), vb, partner)
    dose_top_n, dose_k, dose_k_dd, dose_tied = _dose_k(ctx, a, b, shared, n_higher, n_lower)
    dp = pd.DataFrame({
        "dd": a.astype(np.int32), "dd_b": b.astype(np.int32), "same_drug": dr[a] == dr[b],
        "n_shared_plates": geo["n_shared_plates"].to_numpy(np.int8), "cheb_min": geo["cheb_min"].to_numpy(np.int8),
        "orient_at_min": geo["orient_at_min"].to_numpy(np.int8),
        "plate_at_min": geo["plate_at_min"].to_numpy(np.int16),
        "n_well_pairs_at_min": geo["n_well_pairs_at_min"].to_numpy(np.int16),
        "n_touching_well_pairs": geo["n_touching_well_pairs"].to_numpy(np.int16),
        "nsig_a": nsig[a].astype(np.int32), "nsig_b": nsig[b].astype(np.int32), "ntop_b": ntop[b].astype(np.int32),
        "top_tied_beyond_b": tied_b[b].astype(np.int32), "shared": shared.astype(np.int32),
        "share": share.astype(np.float32), "top_share": top_share.astype(np.float32),
        "n_higher_doses": n_higher[a].astype(np.int8), "n_lower_doses": n_lower[a].astype(np.int8),
        "n_partner_other_doses": (ctx.n_doses[b] - 1).astype(np.int8), "other_share": other.astype(np.float32),
        "other_share_dd": other_dd.astype(np.int32), "partner_own_share": partner.astype(np.float32),
        "dose_top_n": dose_top_n.astype(np.int16), "dose_k": dose_k.astype(np.int16),
        "dose_k_dd": dose_k_dd.astype(np.int32), "dose_top_tied_beyond": dose_tied.astype(np.int32)})
    ctx.dd_pairs = dp
    ctx.n_higher, ctx.n_lower = n_higher, n_lower
    del SH, TM, Ck, Rk
    log(f"  neighbour: {len(wp):,} well pairs, {len(dp):,} drug-dose pairs "
        f"({int((dp['cheb_min'] == 1).sum()):,} touching)")


def _dose_k(ctx, a, b, shared, n_higher, n_lower):
    """dose_top_n, dose_k, dose_k_dd and dose_top_tied_beyond per pair (2.16 step 3)."""
    out, G = ctx.out, ctx.G
    n = a.size
    top_n = np.zeros(n, dtype=np.int64)
    dk = np.full(n, -1, dtype=np.int64)
    dk_dd = np.full(n, -1, dtype=np.int64)
    tied = np.zeros(n, dtype=np.int64)
    defined = (n_higher[a] == 0) & (n_lower[a] > 0)
    top_n[defined] = np.minimum(NB_DOSE_TOPK, shared[defined])
    run = defined & (shared > 0)
    s3 = ctx.s3
    for d in np.unique(a[run]):
        rows = np.flatnonzero(run & (a == d))
        zr = _rows_at(out, "z", [d])[0].astype(np.float64)
        cr = _rows_at(out, "call", [d], np.int8)[0]
        called = np.flatnonzero(cr != 0)
        order = called[np.lexsort((called, -np.abs(zr[called])))]
        absz = np.abs(zr[order])
        sgn = cr[order]
        lower = [y for y in ctx.drug_dds[ctx.dd_drug[d]] if ctx.dd_conc[y] < ctx.dd_conc[d]]
        match_y = np.stack([s3[y, order] == sgn for y in lower]) if lower else np.zeros((0, order.size), bool)
        for r0 in range(0, rows.size, DOSEK_BATCH):
            rr = rows[r0:r0 + DOSEK_BATCH]
            sh = s3[b[rr]][:, order] == sgn[None, :]                     # partners x called tokens of d
            cs = np.cumsum(sh, axis=1)
            sel = sh & (cs <= NB_DOSE_TOPK)
            for i, r in enumerate(rr):
                cnt = (match_y & sel[i][None, :]).sum(axis=1) if lower else np.zeros(0, np.int64)
                if cnt.size:
                    j = int(np.argmax(cnt))                              # lowest dd on equal counts (dd order)
                    dk[r] = int(cnt[j])
                    dk_dd[r] = int(lower[j])
                pos = np.flatnonzero(sh[i])
                if pos.size > NB_DOSE_TOPK:
                    kth = absz[pos[NB_DOSE_TOPK - 1]]
                    tied[r] = int(np.sum(absz[pos[NB_DOSE_TOPK:]] == kth))
    return top_n, dk, dk_dd, tied


# ----------------------------------------------------------------------------- plate pairs (2.13)
def plate_pairs(ctx):
    """Every pair of plates (a < b): drug-doses and drugs with wells on both (design)."""
    P = ctx.P
    m = ctx.w_dd >= 0
    inc = np.zeros((P, ctx.D), dtype=np.int64)
    inc[ctx.w_plate[m], ctx.w_dd[m]] = 1
    incr = np.zeros((P, ctx.DR), dtype=np.int64)
    incr[ctx.w_plate[m], ctx.dd_drug[ctx.w_dd[m]]] = 1
    shd = inc @ inc.T
    shr = incr @ incr.T
    n_dd = inc.sum(axis=1)
    a, b = np.triu_indices(P, k=1)
    ctx.plate_n_dd, ctx.plate_shared_dd = n_dd, shd
    ctx.plate_n_drugs = incr.sum(axis=1)
    return pd.DataFrame({"plate_a": a.astype(np.int16), "plate_b": b.astype(np.int16),
                         "n_dd_a": n_dd[a].astype(np.int32), "n_dd_b": n_dd[b].astype(np.int32),
                         "n_shared_dd": shd[a, b].astype(np.int32), "n_shared_drugs": shr[a, b].astype(np.int32)})


# ----------------------------------------------------------------------------- flag functions (FLAG_FUNCTIONS; 5)
def flag_plate_pairs(out, n_dd, shared_dd):
    """F12 plate_pair_shared_dd_share_ge at (plate, plate_b), both orders; n_dd per plate, shared_dd P x P."""
    fid = "plate_pair_shared_dd_share_ge"
    th = flags.threshold(fid, "dd_share_min")
    P = len(n_dd)
    na = np.repeat(np.asarray(n_dd)[:, None], P, axis=1)
    nb = na.T
    sh = np.asarray(shared_dd, dtype=np.int64).copy()
    np.fill_diagonal(sh, 0)
    comp = (sh > 0) & (sh >= th * np.minimum(na, nb))
    np.fill_diagonal(comp, False)
    final = flags.write(out, fid, comp, fields={"n_shared_dd": sh, "n_dd_a": na, "n_dd_b": nb})
    return {fid: {"n_set": int(final.sum()), "n_positions": int(final.size)}}, final


_NB_IDS = ("nb_touching_resembles", "nb_touching_higher_doses_below", "nb_touching_no_higher_dose_lower_below",
           "nb_touching_no_higher_dose_dose_k_ge", "nb_touching_partner_doses_below")


def _nb_rules(dp, geo_ok, th, resembles=None):
    """The F7-F11 rules on the dd_pairs columns, with the geometry condition geo_ok in the place of cheb_min == 1;
    resembles: the F7 mask the others use (default: the F7 rule computed here)."""
    g = lambda c: dp[c].to_numpy()      # noqa: E731
    with np.errstate(invalid="ignore"):
        f7 = (geo_ok & ~g("same_drug") & (g("nsig_a") >= th["nsig_min"]) & (g("nsig_b") >= g("nsig_a"))
              & (g("ntop_b") >= th["ntop_min"]) & (g("shared") >= th["shared_min"]) & (g("share") >= th["share_min"])
              & (g("top_share") >= th["top_share_min"]))
        r = f7 if resembles is None else resembles
        osh = g("other_share")
        hi, lo = g("n_higher_doses"), g("n_lower_doses")
        f8 = r & (hi > 0) & (osh < th["osm8"])
        f9 = r & (hi == 0) & ((lo == 0) | (osh < th["osm9"])) & (g("dose_k") < th["dkm9"])
        f10 = r & (hi == 0) & (lo > 0) & (osh < th["osm10"]) & (g("dose_k") >= th["dkm10"])
        f11 = r & ((g("n_partner_other_doses") == 0) | (g("partner_own_share") < th["osm11"]))
    return dict(zip(_NB_IDS, (f7, f8, f9, f10, f11)))


def flag_neighbour(out, dp, D, z_rows):
    """F7-F11 on the drug-dose pairs (dense (dd, dd_b) masks with records) and F4 dd_gene_nb_partner_same_sign on
    (dd, gene); z_rows(idx) -> rows of DD_z. Returns (tallies, neighbour tallies, masks of the pair flags)."""
    th = {"nsig_min": flags.threshold(_NB_IDS[0], "nsig_min"), "ntop_min": flags.threshold(_NB_IDS[0], "ntop_min"),
          "shared_min": flags.threshold(_NB_IDS[0], "shared_min"),
          "share_min": flags.threshold(_NB_IDS[0], "share_min"),
          "top_share_min": flags.threshold(_NB_IDS[0], "top_share_min"),
          "osm8": flags.threshold(_NB_IDS[1], "other_share_max"),
          "osm9": flags.threshold(_NB_IDS[2], "other_share_max"),
          "dkm9": flags.threshold(_NB_IDS[2], "dose_k_min"), "osm10": flags.threshold(_NB_IDS[3], "other_share_max"),
          "dkm10": flags.threshold(_NB_IDS[3], "dose_k_min"), "osm11": flags.threshold(_NB_IDS[4], "other_share_max")}
    a = dp["dd"].to_numpy(np.int64)
    b = dp["dd_b"].to_numpy(np.int64)
    cheb = dp["cheb_min"].to_numpy(np.int64)
    orient = dp["orient_at_min"].to_numpy(np.int64)
    comp = _nb_rules(dp, cheb == 1, th)

    def dense(v, dtype, fill):
        m = np.full((D, D), fill, dtype=dtype)
        m[a, b] = v
        return m

    spec = {
        _NB_IDS[0]: (("shared", np.int32, 0), ("nsig_a", np.int32, 0), ("nsig_b", np.int32, 0),
                     ("ntop_b", np.int32, 0), ("share", np.float32, np.nan), ("top_share", np.float32, np.nan)),
        _NB_IDS[1]: (("other_share", np.float32, np.nan), ("other_share_dd", np.int32, -1),
                     ("n_higher_doses", np.int8, 0)),
        _NB_IDS[2]: (("other_share", np.float32, np.nan), ("n_lower_doses", np.int8, 0), ("dose_k", np.int16, -1),
                     ("dose_top_n", np.int16, 0)),
        _NB_IDS[3]: (("dose_k", np.int16, -1), ("dose_top_n", np.int16, 0), ("dose_k_dd", np.int32, -1)),
        _NB_IDS[4]: (("partner_own_share", np.float32, np.nan), ("n_partner_other_doses", np.int8, 0))}

    def write(fid, c):
        # the dense D x D field arrays of one flag at a time (20-tables 3.1; TABLES-R1)
        fields = {k: dense(dp[k].to_numpy(), dt, f) for k, dt, f in spec[fid]}
        return flags.write(out, fid, dense(c, bool, False), fields=fields)

    finals = {_NB_IDS[0]: write(_NB_IDS[0], comp[_NB_IDS[0]])}
    comp2 = _nb_rules(dp, cheb == 1, th, resembles=finals[_NB_IDS[0]][a, b])
    for fid in _NB_IDS[1:]:
        finals[fid] = write(fid, comp2[fid])
    # tallies: touching pairs judged and set; far pairs (orient 4) by the same rule; per orient
    far = _nb_rules(dp, orient == 4, th)
    nb_tally = {}
    for fid in _NB_IDS:
        n_t = int(np.sum(cheb == 1))
        n_f = int(np.sum(orient == 4))
        n_sf = int(np.sum(far[fid]))
        rec = {"n_judged_touching": n_t, "n_set": int(finals[fid].sum()), "n_judged_far": n_f, "n_set_far": n_sf,
               "expected_from_far": (n_sf / n_f * n_t) if n_f else None, "by_orient": {}}
        for o in range(5):
            ro = _nb_rules(dp, orient == o, th)
            rec["by_orient"][str(o)] = {"judged": int(np.sum(orient == o)), "set": int(np.sum(ro[fid]))}
        nb_tally[fid] = rec
    # F4: partners e of dd: (F8 or F9 at (dd, e)) or (F11 and (F8 or F9) at (e, dd))
    f89 = finals[_NB_IDS[1]] | finals[_NB_IDS[2]]
    part = f89 | (finals[_NB_IDS[4]] & f89).T
    fid4 = "dd_gene_nb_partner_same_sign"
    zmin = flags.threshold(fid4, "partner_z_abs_min")
    ds = np.flatnonzero(part.any(axis=1))
    G = None
    comp4 = None
    for d in ds:
        es = np.flatnonzero(part[d])
        zz = z_rows(np.r_[d, es]).astype(np.float64)
        if comp4 is None:
            G = zz.shape[1]
            comp4 = np.zeros((D, G), dtype=bool)
        sd = np.sign(np.nan_to_num(zz[0]))
        ze = np.nan_to_num(zz[1:])
        hit = ((np.sign(ze) == sd[None, :]) & (np.abs(ze) >= zmin)).any(axis=0)
        comp4[d] = hit & (sd != 0)
    if comp4 is None:
        G = z_rows(np.zeros(0, np.int64)).shape[1]
        comp4 = np.zeros((D, G), dtype=bool)
    f4 = flags.write(out, fid4, comp4)
    tallies = {fid: {"n_set": int(finals[fid].sum()), "n_positions": int(finals[fid].size)} for fid in _NB_IDS}
    tallies[fid4] = {"n_set": int(f4.sum()), "n_positions": int(f4.size)}
    return tallies, nb_tally, finals


def flag_dd_gene(out, ctx, block_cols):
    """F1-F3 on (dd, gene), one flag at a time (one computed and one final D x G mask held, 20-tables 3.1):
    block_cols(d0, d1, what) -> the D x G row block of 'scale' (mean plate scale over the used wells), 'poseff', or
    'lfc' and 'vs' (lfc_vs_dmso). Returns the tallies (F3 also by plate)."""
    ids = ("dd_gene_plate_scale_mean_gt", "dd_gene_position_effect_abs_gt", "dd_gene_vehicle_ref_sign_differs")
    smax = flags.threshold(ids[0], "scale_max")
    pmax = flags.threshold(ids[1], "poseff_abs_max")
    lmin = flags.threshold(ids[2], "lfc_abs_min")
    D, G = ctx.D, ctx.G
    tallies = {}
    for k, fid in enumerate(ids):
        comp = np.zeros((D, G), dtype=bool)
        for d0, d1 in ctx.dd_blocks:
            with np.errstate(invalid="ignore"):
                if k == 0:
                    comp[d0:d1] = block_cols(d0, d1, "scale")["scale"] > smax
                elif k == 1:
                    comp[d0:d1] = np.abs(block_cols(d0, d1, "poseff")["poseff"]) > pmax
                else:
                    v = block_cols(d0, d1, "vs")
                    lf, vd = v["lfc"], v["vs"]
                    comp[d0:d1] = (lf != 0) & np.isfinite(lf) & np.isfinite(vd) & (np.sign(vd) != np.sign(lf)) \
                        & (np.abs(vd) >= lmin)
        fin = flags.write(out, fid, comp)
        del comp
        tallies[fid] = {"n_set": int(fin.sum()), "n_positions": int(fin.size)}
        if k == 2:
            per_dd = fin.sum(axis=1)
            on = ctx.A_plate > 0
            tallies[fid]["by_plate"] = {str(p): int(per_dd[on[:, p]].sum()) for p in range(ctx.P)}
        del fin
    return tallies


def flag_dd_line(out, dl):
    """F5 dl_sel_z_ge_and_n_genes_ge and F6 dl_abundance_z_le on (dd, line) from the drug_line_response arrays."""
    f5, f6 = "dl_sel_z_ge_and_n_genes_ge", "dl_abundance_z_le"
    sz = flags.threshold(f5, "sel_z_min")
    ng = flags.threshold(f5, "n_genes_min")
    az = flags.threshold(f6, "abundance_z_max")
    with np.errstate(invalid="ignore"):
        c5 = dl["measured"] & (dl["sel_z"] >= sz) & (dl["n_genes"] >= ng)
        c6 = dl["abundance_z"] <= az
    m5 = flags.write(out, f5, c5, fields={"sel_z": dl["sel_z"].astype(np.float32),
                                          "n_genes": dl["n_genes"].astype(np.int32)})
    m6 = flags.write(out, f6, c6, fields={"abundance_z": dl["abundance_z"].astype(np.float32)})
    tallies = {f5: {"n_set": int(m5.sum()), "n_positions": int(m5.size)},
               f6: {"n_set": int(m6.sum()), "n_positions": int(m6.size)}}
    return tallies, m5, m6


DD_ROWS = 16                        # drug-dose rows per step of _dd_rows (its z, lfc and call rows)
MEAN_COLS = 4096                    # gene columns per step of _mean_over_used (bounds its float64 temporaries)


def _mean_over_used(A, n, V):
    """Mean over the used wells of each drug-dose with a finite value of V[group(w)] (A: drug-doses x groups,
    used-well counts; n: used wells of each drug-dose); NaN when no used well has a value (float64; 20-tables 9.3
    'means over wells with a value'). Computed MEAN_COLS columns at a time: the zero-filled copy and the finite
    indicator of V are never made for all columns at once (TABLES-R1)."""
    V = np.asarray(V)
    m = np.empty((A.shape[0], V.shape[1]), dtype=np.float64)
    for j0 in range(0, V.shape[1], MEAN_COLS):
        v = V[:, j0:j0 + MEAN_COLS]
        fin = np.isfinite(v)
        with np.errstate(invalid="ignore", divide="ignore"):
            m[:, j0:j0 + MEAN_COLS] = (A @ np.where(fin, v, 0.0)) / (A @ fin.astype(np.float64))
    m[np.asarray(n) == 0] = np.nan
    return m


def _offset_cols(ctx, g0, g1):
    """off[:, g0:g1] = mean over the drug-dose's used wells of plate_offset[plate(w), g] (2.2; float64)."""
    return _mean_over_used(ctx.A_plate, ctx.n_used, _cols(ctx.out, "plate_offset", g0, g1, np.float64))


def _scale_cols(ctx, g0, g1):
    """mean over the used wells w of plate_scale_gene[vp(w), g] (F1's number; float64)."""
    return _mean_over_used(ctx.A_vp, ctx.A_vp.sum(axis=1), _cols(ctx.out, "plate_scale_gene", g0, g1, np.float64))


def phase_d1(ctx):
    out, D, G = ctx.out, ctx.D, ctx.G
    ctx.tallies = {}
    ctx.plate_pairs = plate_pairs(ctx)
    t12, ctx.f12 = flag_plate_pairs(out, ctx.plate_n_dd, ctx.plate_shared_dd)
    ctx.tallies.update(t12)
    t_nb, ctx.nb_tally, ctx.nb_finals = flag_neighbour(out, ctx.dd_pairs, D, lambda idx: _rows_at(out, "z", idx))
    ctx.tallies.update(t_nb)
    dims = common.Dims(G=G, N=ctx.N, L=ctx.L, D=D, DR=ctx.DR, P=ctx.P, NP=0, VP=ctx.VP, K=0)
    bs = _chunk(ctx, bytes_per_dd_d(dims), D, 2 * D * G / 1e9)
    ctx.chunk_d = bs
    ctx.dd_blocks = [(d0, min(D, d0 + bs)) for d0 in range(0, D, bs)]
    PO = _whole(out, "plate_offset", np.float64)
    FS = _whole(out, "plate_scale_gene", np.float64)
    n_vp = ctx.A_vp.sum(axis=1)

    def block(d0, d1, what):
        if what == "scale":
            return {"scale": _mean_over_used(ctx.A_vp[d0:d1], n_vp[d0:d1], FS)}
        if what == "poseff":
            return {"poseff": _rows(out, "poseff", d0, d1)}
        lf = _rows(out, "lfc", d0, d1)
        return {"lfc": lf, "vs": lf + _mean_over_used(ctx.A_plate[d0:d1], ctx.n_used[d0:d1], PO)}

    ctx.tallies.update(flag_dd_gene(out, ctx, block))
    del PO, FS


# ----------------------------------------------------------------------------- legacy units (20-tables 6.2, 6.3)
def _legacy():
    return importlib.import_module("tahoemap.tables_legacy")


def _legacy_dd(ctx):
    """The legacy drug-dose record of 6.3: tier (registry id of the main pair flag), main partner, partners, the
    legacy flags of record (core's legacy drugdose.csv flags plus the tier token), and the e1e107c scale design."""
    TL = _legacy()
    D = ctx.D
    fin = ctx.nb_finals
    f8, f9, f10, f11 = (fin[x] for x in _NB_IDS[1:])
    dp = ctx.dd_pairs
    shared = np.zeros((D, D), dtype=np.int64)
    shared[dp["dd"].to_numpy(np.int64), dp["dd_b"].to_numpy(np.int64)] = dp["shared"].to_numpy(np.int64)
    tier = np.full(D, "", dtype=object)
    main = np.full(D, -1, dtype=np.int64)
    for d in range(D):
        for fid, m in ((_NB_IDS[1], f8), (_NB_IDS[2], f9), (_NB_IDS[3], f10)):
            es = np.flatnonzero(m[d])
            if es.size:
                o = np.lexsort((es, -shared[d, es]))
                tier[d] = fid
                main[d] = int(es[o[0]])
                break
    f89 = f8 | f9
    part = (f8 | f9 | f10) | (f11 & f89).T
    partners = {d: [int(e) for e in np.flatnonzero(part[d])] for d in range(D) if part[d].any()}
    p = _path(ctx.out, "legacy_drugdose_csv")
    if os.path.exists(p):
        csv = pd.read_csv(p, usecols=["flags"], dtype={"flags": str}, keep_default_na=False, na_values=[""])
        atlas_flags = csv["flags"].fillna("").astype(str).to_numpy(dtype=object)
        if len(atlas_flags) != D:
            raise SystemExit(f"tables: {INPUTS['legacy_drugdose_csv']} has {len(atlas_flags)} rows, the keys {D}")
    else:
        atlas_flags = np.full(D, "", dtype=object)
        ctx.missing.append({"path": INPUTS["legacy_drugdose_csv"],
                            "columns_left_empty": ["drugdoses.atlas_flags"]})
    ctx.lg_tier, ctx.lg_main, ctx.lg_partners = tier, main, partners
    ctx.lg_main_shared = np.where(main >= 0, shared[np.arange(D), np.maximum(main, 0)], -1)
    del shared
    ctx.lg_atlas_flags = atlas_flags
    ctx.lg_dd_flags = TL.legacy_dd_flags(atlas_flags, tier)
    ctx.lg_scale = TL.scale_design(ctx.out, D)
    pm = _path(ctx.out, "legacy_line_measured")
    ctx.lg_measured_path = pm if os.path.exists(pm) else None


def _legacy_flag_fn(ctx, g0, g1, z, poseff):
    """f(d, gl) -> the legacy flag text and its boolean of 6.2 at drug-doses d and chunk-local gene columns gl."""
    TL = _legacy()
    F = TL.flag_input_cols(ctx.out, g0, g1, ctx.lg_partners, ctx.lg_scale, z=z, poseff=poseff)

    def fn(d, gl):
        d = np.asarray(d, dtype=np.int64)
        gl = np.asarray(gl, dtype=np.int64)
        if d.size == 0:
            return np.zeros(0, dtype=object), np.zeros(0, dtype=bool)
        return TL.flag_strings(ctx.lg_dd_flags, d, F["posunc"][d, gl], F["poseff"][d, gl], F["pscale"][d, gl], None,
                               F["nb"][d, gl], None)
    return fn


# ----------------------------------------------------------------------------- phase B: the gene pass (2.2-2.6, 2.9)
def _nrows(cols):
    return len(cols["col"])


def _slice_cols(cols, i0, i1):
    return {k: (v.slice(i0, i1) if isinstance(v, _Lists) else v[i0:i1]) for k, v in cols.items()}


def _row0(v):
    """The first row of a column as a one-row array (a list cell as an object array holding its values)."""
    if isinstance(v, _Lists):
        a = np.empty(1, dtype=object)
        a[0] = v.row(0)
        return a
    return v[:1]


def _arrow_col(parts, typ):
    """One column of a row group from its chunk parts, without a concatenated copy: a ChunkedArray of one arrow array
    per part (numeric parts wrap the numpy buffer; _Lists parts are ListArrays from their offsets and values, 20-tables
    2.2)."""
    import pyarrow as pa
    arrs = []
    for p in parts:
        if isinstance(p, _Lists):
            off = np.zeros(p.counts.size + 1, dtype=np.int32)
            np.cumsum(p.counts, out=off[1:])
            arrs.append(pa.ListArray.from_arrays(pa.array(off), pa.array(p.values, type=typ.value_type), type=typ))
        else:
            arrs.append(pa.array(p, type=typ, from_pandas=True))     # NaN stored as null, as PartWriter.write
    return pa.chunked_array(arrs, type=typ)


class _ArrowParts(common.PartWriter):
    """common.PartWriter writing each row group from column arrays through pyarrow (no pandas frame of the row group;
    list columns as ListArrays from offsets, 20-tables 2.2). The file, its row groups and _parts.json are those of
    PartWriter.write: the arrow schema (with its pandas metadata) is that of a one-row frame of the first group, which
    schema.validate_frame checks against the FileSpec; every later group must have the same numpy dtypes."""

    def write_cols(self, blocks):
        import pyarrow as pa
        import pyarrow.parquet as pq
        names = [c.name for c in self.spec.columns]
        n = sum(_nrows(b) for b in blocks)
        if n == 0:
            return
        for b in blocks:
            if list(b) != names:
                raise schema.SchemaError(f"{self.rel}: columns {list(b)} differ from the declared {names}")
        if self._w is None:
            df1 = pd.DataFrame({k: _row0(v) for k, v in blocks[0].items()})
            probs = schema.validate_frame(df1, self.spec)
            if probs:
                raise schema.SchemaError(f"{self.rel}: " + "; ".join(probs))
            self._schema = pa.Schema.from_pandas(df1, preserve_index=False)
            self._dtypes = {k: (v.values.dtype if isinstance(v, _Lists) else v.dtype) for k, v in blocks[0].items()}
            # dictionary pages for the non-float columns only: a float column's dictionary (distinct values)
            # costs about the column's size while the row group is written and saves no space (TABLES-R1)
            dict_cols = [f.name for f in self._schema if not pa.types.is_floating(f.type)]
            self._w = pq.ParquetWriter(self.tmp, self._schema, use_dictionary=dict_cols)
        for b in blocks:
            for k, v in b.items():
                dt = v.values.dtype if isinstance(v, _Lists) else v.dtype
                if dt != self._dtypes[k] and not (isinstance(v, _Lists) and v.values.size == 0):
                    raise schema.SchemaError(f"{self.rel}: column {k}: dtype {dt}, first row group "
                                             f"{self._dtypes[k]}")
        k = np.concatenate([b[self.key] for b in blocks])
        if np.any(k[1:] < k[:-1]):
            raise ValueError(f"{self.rel}: a row group must be sorted by {self.key}")
        lo, hi = int(k[0]), int(k[-1])
        if self.groups and lo <= self.groups[-1]["key_hi"]:
            raise ValueError(f"{self.rel}: key range {lo}..{hi} overlaps the previous row group "
                             f"(up to {self.groups[-1]['key_hi']})")
        del k
        arrays = []
        for name, field in zip(names, self._schema):
            parts = [b.pop(name) for b in blocks]          # the chunk's arrays are released column by column
            arrays.append(_arrow_col(parts, field.type))
            del parts
        tbl = pa.Table.from_arrays(arrays, schema=self._schema)
        del arrays
        self._w.write_table(tbl, row_group_size=max(1, n))
        del tbl
        self.groups.append({"rows": int(n), "key_lo": lo, "key_hi": hi})
        self.rows += int(n)


class _RowGroups:
    """Buffers the rows of one gene-partitioned file (column dicts of the chunks, col ascending) until a row group of
    ROW_GROUP_GENES genes is complete, so the row groups do not depend on the compute chunk (2.1); a complete row
    group is written from the buffered blocks directly (_ArrowParts.write_cols: no concatenated frame, no copies of
    the pending blocks)."""

    def __init__(self, writer, G):
        self.w, self.G, self.pending, self.next_b = writer, G, [], ROW_GROUP_GENES

    def push(self, cols, g_done):
        if cols is not None and _nrows(cols):
            self.pending.append(cols)
        while self.next_b <= g_done or (g_done >= self.G and self.pending):
            if self.pending:
                head, tail = [], []
                for blk in self.pending:
                    n = _nrows(blk)
                    k = int(np.searchsorted(blk["col"], self.next_b, side="left"))
                    if k >= n:
                        head.append(blk)
                    elif k == 0:
                        tail.append(blk)
                    else:
                        head.append(_slice_cols(blk, 0, k))
                        tail.append(_slice_cols(blk, k, n))
                self.pending = tail
                if head:
                    self.w.write_cols(head)
                del head
            self.next_b += ROW_GROUP_GENES


_LEGACY_UNITS = {}


def _legacy_units_of(file):
    """Column names of the legacy units of tables/<file> (definition 'legacy: ...'); every column of the legacy
    file drug_effects.parquet."""
    if file not in _LEGACY_UNITS:
        sp = schema.spec_for(f"{TB}/{file}")
        _LEGACY_UNITS[file] = {c.name for c in sp.columns if file == "drug_effects.parquet"
                               or str(c.definition).startswith("legacy:")} if sp is not None else set()
    return _LEGACY_UNITS[file]


def _nan_add(rec, file, cols: dict):
    """info.json nan_counts: NaN, +inf, -inf per float column of a written file (key: the file stem; legacy units
    are not counted)."""
    skip = _legacy_units_of(file)
    if file == "drug_effects.parquet":
        return
    for name, v in cols.items():
        if isinstance(v, _Lists):
            continue
        v = np.asarray(v)
        if v.dtype.kind != "f" or name in skip:
            continue
        f = rec.setdefault(file.rsplit(".", 1)[0], {})
        c = f.setdefault(name, {"nan": 0, "posinf": 0, "neginf": 0})
        c["nan"] += int(np.isnan(v).sum())
        c["posinf"] += int(np.isposinf(v).sum())
        c["neginf"] += int(np.isneginf(v).sum())


def _frame(cols: dict, nan_rec=None, file=None):
    """The column dict of one chunk of a gene-partitioned file in its FileSpec's column order (NaN counted)."""
    if nan_rec is not None:
        _nan_add(nan_rec, file, cols)
    spec = schema.spec_for(f"{TB}/{file}")
    names = [c.name for c in spec.columns]
    miss = [c for c in names if c not in cols]
    extra = [c for c in cols if c not in names]
    if miss or extra:
        raise schema.SchemaError(f"{TB}/{file}: missing columns {miss}, undeclared columns {extra}")
    return {c: cols[c] for c in names}


class _Acc:
    """Accumulators of the gene pass."""

    def __init__(self, ctx):
        D, L, G = ctx.D, ctx.L, ctx.G
        z = lambda dt: np.zeros((D, L), dtype=dt)      # noqa: E731
        self.dl = {k: z(np.int64) for k in ("nval", "nup", "ndn", "nupu", "ndnu")}
        self.dl_ss = z(np.float64)
        self.dl_ssc = z(np.float64)
        self.dd_nval = np.zeros(D, dtype=np.int64)
        self.n_pairs_up = 0
        self.n_pairs_down = 0
        self.genes = {}
        self.nan = ctx.__dict__.setdefault("nan_rec", {})
        self.pairs = {m: {k: np.zeros(len(ctx.ddp_a), dtype=(np.int64 if k == "n" else np.float64))
                          for k in ("n", "sab", "saa", "sbb")} for m in ("z", "z_unscaled", "lfc", "lfc_W0")}
        self.de_rows = 0
        self.dlt_rows = 0
        self.G = G

    def gene_col(self, name, g0, values, dtype):
        a = self.genes.get(name)
        if a is None:
            a = np.zeros(self.G, dtype=dtype) if dtype != object else np.full(self.G, "", dtype=object)
            self.genes[name] = a
        a[g0:g0 + len(values)] = values


def _drug_dose_pairs_index(ctx):
    a, b, r = [], [], []
    for dr in range(ctx.DR):
        ds = ctx.drug_dds[dr]
        for i in range(len(ds)):
            for j in range(i + 1, len(ds)):
                a.append(int(ds[i]))
                b.append(int(ds[j]))
                r.append(dr)
    ctx.ddp_a = np.array(a, dtype=np.int64)
    ctx.ddp_b = np.array(b, dtype=np.int64)
    ctx.ddp_r = np.array(r, dtype=np.int64)


def _lists_of(order, n):
    """Per (gene, drug-dose) the first n entries of order (c, D, L) along the last axis: a _Lists of int32 keys."""
    L = order.shape[-1]
    keep = np.arange(L)[None, None, :] < n[..., None]
    return _Lists(n, order[keep].astype(np.int32))


def _line_keys(mask, S):
    """Lines with mask, ordered by S ascending then line (stable argsort; S = -z for descending): (counts, _Lists)."""
    n = mask.sum(axis=2)
    with np.errstate(invalid="ignore"):
        order = np.argsort(np.where(mask, S, np.inf), axis=2, kind="stable")
    return n, _lists_of(order, n)


def _gene_chunk(ctx, g0, g1, acc, bufs):
    out, D, L, t = ctx.out, ctx.D, ctx.L, ctx.t
    c = g1 - g0
    cols = np.arange(g0, g1, dtype=np.int64)
    LFC_MIN = atlas_core.LFC_MIN

    def rd(k, dt=np.float32):
        return np.ascontiguousarray(_cols(out, k, g0, g1, dt).T)        # (c, D)
    lfc, lfc0, z, zu = rd("lfc"), rd("lfc_W0"), rd("z"), rd("z_unscaled")
    qup, qdn, lqup, lqdn = rd("q_up"), rd("q_down"), rd("lq_up"), rd("lq_down")
    qupu, qdnu, lqupu, lqdnu = rd("q_up_u"), rd("q_down_u"), rd("lq_up_u"), rd("lq_down_u")
    call, callu = rd("call", np.int8), rd("call_u", np.int8)
    off = _offset_cols(ctx, g0, g1).T                                   # (c, D) float64
    Z = _rows(out, "DDL_z", g0, g1)
    Zu = _rows(out, "DDL_z_unscaled", g0, g1)
    X = _rows(out, "DDL_lfc", g0, g1)
    X0 = _rows(out, "DDL_lfc_W0", g0, g1)
    with np.errstate(invalid="ignore"):
        fin = np.isfinite(Z)
        up2 = (Z >= LINE_Z) & (X >= LFC_MIN)
        dn2 = (Z <= -LINE_Z) & (X <= -LFC_MIN)
        up2u = (Zu >= LINE_Z) & (X >= LFC_MIN)
        dn2u = (Zu <= -LINE_Z) & (X <= -LFC_MIN)
        upT = (Z >= t) & (X >= STRONG_LFC)
        dnT = (-Z >= t) & (-X >= STRONG_LFC)
        upTu = (Zu >= t) & (X >= STRONG_LFC)
        dnTu = (-Zu >= t) & (-X >= STRONG_LFC)
        pT, nT = Z >= t, Z <= -t
        pTu, nTu = Zu >= t, Zu <= -t
    # ---- gene_dd (2.2)
    n_up, up_keys = _line_keys(up2, -Z)
    n_dn, dn_keys = _line_keys(dn2, Z)
    n_upu, up_keys_u = _line_keys(up2u, -Zu)                         # twins chosen by z_unscaled (2.1 rule 3)
    n_dnu, dn_keys_u = _line_keys(dn2u, Zu)
    masks = {fid: _mask_cols(out, fid, g0, g1).T.ravel() for fid in ctx.ddg_flag_ids}
    with np.errstate(over="ignore"):
        fold = np.exp2(lfc.astype(np.float64)).astype(np.float32)
        fold0 = np.exp2(lfc0.astype(np.float64)).astype(np.float32)
    vs = (lfc.astype(np.float64) + off).astype(np.float32)
    vs0 = (lfc0.astype(np.float64) + off).astype(np.float32)
    rv = lambda a: a.ravel()        # noqa: E731
    gd = _frame({
        "col": np.repeat(cols, D).astype(np.int32), "dd": np.tile(np.arange(D), c).astype(np.int32),
        "lfc": rv(lfc), "lfc_W0": rv(lfc0), "fold": rv(fold), "fold_W0": rv(fold0), "z": rv(z),
        "z_unscaled": rv(zu), "q_up": rv(qup), "q_down": rv(qdn), "log10_q_up": rv(lqup), "log10_q_down": rv(lqdn),
        "q_up_unscaled": rv(qupu), "q_down_unscaled": rv(qdnu), "log10_q_up_unscaled": rv(lqupu),
        "log10_q_down_unscaled": rv(lqdnu), "call": rv(call), "call_unscaled": rv(callu),
        "n_lines_with_value": rv(fin.sum(axis=2)).astype(np.int16), "n_lines_up": rv(n_up).astype(np.int16),
        "n_lines_down": rv(n_dn).astype(np.int16), "n_lines_up_unscaled": rv(n_upu).astype(np.int16),
        "n_lines_down_unscaled": rv(n_dnu).astype(np.int16), "lines_up_keys": up_keys,
        "lines_down_keys": dn_keys, "lines_up_keys_unscaled": up_keys_u, "lines_down_keys_unscaled": dn_keys_u,
        "lfc_vs_dmso": rv(vs), "lfc_vs_dmso_W0": rv(vs0),
        "n_wells": np.tile(ctx.core_dds["n_wells"].to_numpy(np.int16), c),
        "flag_ids": _code_ids(masks, c * D) if masks else np.full(c * D, "", dtype=object)},
        acc.nan, "gene_dd.parquet")
    bufs["gene_dd"].push(gd, g1)
    del gd, up_keys, dn_keys, up_keys_u, dn_keys_u, masks
    # ---- line_effects (2.3)
    bu, tu, _ = _best(np.where(upT, Z, -np.inf), axis=1)
    bd, td, _ = _best(np.where(dnT, -Z, -np.inf), axis=1)
    buu, tuu, _ = _best(np.where(upTu, Zu, -np.inf), axis=1)            # twins chosen by z_unscaled (2.1 rule 3)
    bdu, tdu, _ = _best(np.where(dnTu, -Zu, -np.inf), axis=1)
    rsd, rsn = _robust_sd(np.swapaxes(X, 1, 2))
    rsd0, _ = _robust_sd(np.swapaxes(X0, 1, 2))
    # core's three line x gene flags (the tensor's line_measured is their complement); line_no_reads is the one a
    # token without reads in every line carries (its median and pooled CPM are 0, so the two CPM rules never fire)
    lm = [_mask_cols(out, fid, g0, g1) for fid in LINE_FLAGS]
    expressed = ~(lm[0] | lm[1] | lm[2]).T                              # (c, L)
    base_cpm = _cols(out, "line_cpm", g0, g1).T
    le = {"col": np.repeat(cols, L).astype(np.int32), "line": np.tile(np.arange(L), c).astype(np.int16),
          "baseline_cpm": rv(base_cpm).astype(np.float32), "n_dd_with_value": rv(fin.sum(axis=1)).astype(np.int16),
          "n_dd_up": rv(upT.sum(axis=1)).astype(np.int16), "n_dd_down": rv(dnT.sum(axis=1)).astype(np.int16),
          "n_dd_up_unscaled": rv(upTu.sum(axis=1)).astype(np.int16),
          "n_dd_down_unscaled": rv(dnTu.sum(axis=1)).astype(np.int16)}
    for side, b, tt, bq, tq in (("up", bu, tu, buu, tuu), ("down", bd, td, bdu, tdu)):
        le[f"best_{side}_dd"] = rv(b).astype(np.int32)
        le[f"best_{side}_n_tied"] = rv(tt).astype(np.int16)
        le[f"best_{side}_lfc"] = rv(_take(X, b, 1)).astype(np.float32)
        le[f"best_{side}_lfc_W0"] = rv(_take(X0, b, 1)).astype(np.float32)
        le[f"best_{side}_z"] = rv(_take(Z, b, 1)).astype(np.float32)
        le[f"best_{side}_z_unscaled"] = rv(_take(Zu, b, 1)).astype(np.float32)
        le[f"best_{side}_unscaled_dd"] = rv(bq).astype(np.int32)
        le[f"best_{side}_unscaled_n_tied"] = rv(tq).astype(np.int16)
        le[f"best_{side}_unscaled_z"] = rv(_take(Zu, bq, 1)).astype(np.float32)
    le.update({"response_sd": rv(rsd).astype(np.float32), "response_sd_n": rv(rsn).astype(np.int16),
               "response_sd_W0": rv(rsd0).astype(np.float32), "expressed": rv(expressed)})
    # ---- drug_line_top (2.4)
    keyflat = (np.arange(D, dtype=np.int64)[:, None] * L + np.arange(L, dtype=np.int64)[None, :]).ravel()
    tops = {k: [] for k in ("gi", "dir", "rank", "rank_n_tied", "d", "l", "n", "tb", "nu")}
    for i in range(c):
        zi = Z[i].ravel().astype(np.float64)
        zui = Zu[i].ravel().astype(np.float64)
        for s, name in ((1.0, "up"), (-1.0, "down")):
            with np.errstate(invalid="ignore"):
                v = s * zi
                cand = np.flatnonzero(v >= t)
                n_u = int(np.sum(s * zui >= t))                       # N of the same rule on z_unscaled (twin)
            if cand.size == 0:
                continue
            vv = v[cand]
            idx, tb, n = keys.top_k(vv, TOP_CELLS, key=keyflat[cand])
            val = vv[idx]
            srt = np.sort(vv)
            hi_ = np.searchsorted(srt, val, side="right")
            lo_ = np.searchsorted(srt, val, side="left")
            sel = cand[idx]
            k = idx.size
            tops["gi"].append(np.full(k, i))
            tops["dir"].append(np.full(k, name, dtype=object))
            tops["rank"].append(1 + (vv.size - hi_))
            tops["rank_n_tied"].append(hi_ - lo_ - 1)
            tops["d"].append(sel // L)
            tops["l"].append(sel % L)
            tops["n"].append(np.full(k, n))
            tops["tb"].append(np.full(k, tb))
            tops["nu"].append(np.full(k, n_u))
    cat = {k: (np.concatenate(v) if v else np.zeros(0, dtype=(object if k == "dir" else np.int64)))
           for k, v in tops.items()}
    gi, di, li = cat["gi"].astype(np.int64), cat["d"].astype(np.int64), cat["l"].astype(np.int64)
    dlt = {"col": cols[gi].astype(np.int32), "direction": cat["dir"].astype(object),
           "rank": cat["rank"].astype(np.int16), "rank_n_tied": cat["rank_n_tied"].astype(np.int32),
           "dd": di.astype(np.int32), "line": li.astype(np.int16),
           "lfc": X[gi, di, li].astype(np.float32), "lfc_W0": X0[gi, di, li].astype(np.float32),
           "z": Z[gi, di, li].astype(np.float32), "z_unscaled": Zu[gi, di, li].astype(np.float32),
           "pooled_lfc": lfc[gi, di], "pooled_lfc_W0": lfc0[gi, di], "pooled_z": z[gi, di],
           "pooled_z_unscaled": zu[gi, di], "n_cells_passing": cat["n"].astype(np.int32),
           "n_cells_passing_unscaled": cat["nu"].astype(np.int32), "n_tied_beyond": cat["tb"].astype(np.int32)}
    # ---- drug_line_response accumulators (2.5)
    acc.dl["nval"] += fin.sum(axis=0)
    acc.dl["nup"] += pT.sum(axis=0)
    acc.dl["ndn"] += nT.sum(axis=0)
    acc.dl["nupu"] += pTu.sum(axis=0)
    acc.dl["ndnu"] += nTu.sum(axis=0)
    Zf = np.where(fin, Z, 0.0).astype(np.float64)
    acc.dl_ss += np.square(Zf).sum(axis=0)
    acc.dl_ssc += np.square(np.clip(Zf, -RMS_CLIP, RMS_CLIP)).sum(axis=0)
    del Zf
    # ---- drug_dose_pairs accumulators (2.9)
    if ctx.ddp_a.size:
        for m, V in (("z", z), ("z_unscaled", zu), ("lfc", lfc), ("lfc_W0", lfc0)):
            Va = V[:, ctx.ddp_a].astype(np.float64)
            Vb = V[:, ctx.ddp_b].astype(np.float64)
            ok = np.isfinite(Va) & np.isfinite(Vb)
            Va = np.where(ok, Va, 0.0)
            Vb = np.where(ok, Vb, 0.0)
            a = acc.pairs[m]
            a["n"] += ok.sum(axis=0)
            a["sab"] += (Va * Vb).sum(axis=0)
            a["saa"] += (Va * Va).sum(axis=0)
            a["sbb"] += (Vb * Vb).sum(axis=0)
    # ---- genes, per-gene columns (2.6)
    zfin = np.isfinite(z)
    acc.dd_nval += zfin.sum(axis=0)
    acc.n_pairs_up += int((call == 1).sum())
    acc.n_pairs_down += int((call == -1).sum())
    acc.gene_col("n_dd_with_value", g0, zfin.sum(axis=1), np.int32)
    acc.gene_col("n_dd_up", g0, (call == 1).sum(axis=1), np.int32)
    acc.gene_col("n_dd_down", g0, (call == -1).sum(axis=1), np.int32)
    acc.gene_col("n_dd_up_unscaled", g0, (callu == 1).sum(axis=1), np.int32)
    acc.gene_col("n_dd_down_unscaled", g0, (callu == -1).sum(axis=1), np.int32)
    zufin = np.isfinite(zu)
    best = {}
    for side, sg, lq in (("up", 1.0, lqup), ("down", -1.0, lqdn)):
        b, tt, _ = _best(np.where(zfin, sg * z, -np.inf), axis=1)
        bu_, tu_, _ = _best(np.where(zufin, sg * zu, -np.inf), axis=1)
        best[side] = b
        acc.gene_col(f"best_{side}_dd", g0, b, np.int32)
        acc.gene_col(f"best_{side}_n_tied", g0, tt, np.int32)
        acc.gene_col(f"best_{side}_z", g0, _take(z, b, 1), np.float32)
        acc.gene_col(f"best_{side}_lfc", g0, _take(lfc, b, 1), np.float32)
        acc.gene_col(f"best_{side}_lfc_W0", g0, _take(lfc0, b, 1), np.float32)
        acc.gene_col(f"best_{side}_log10_q", g0, _take(lq, b, 1), np.float32)
        acc.gene_col(f"best_{side}_unscaled_dd", g0, bu_, np.int32)
        acc.gene_col(f"best_{side}_unscaled_n_tied", g0, tu_, np.int32)
        acc.gene_col(f"best_{side}_unscaled_z", g0, _take(zu, bu_, 1), np.float32)
        acc.gene_col(f"best_{side}_q", g0, _take(qup if side == "up" else qdn, b, 1), np.float32)
        S = np.where(zfin, sg * z, -np.inf)
        Mr = np.stack([S[:, ctx.drug_dds[r]].max(axis=1) if ctx.drug_dds[r].size else np.full(c, -np.inf)
                       for r in range(ctx.DR)], axis=0)                 # (DR, c)
        Ms = -np.sort(-Mr, axis=0)
        nd = np.isfinite(Mr).sum(axis=0)
        gap = np.where(nd >= 2, Ms[0] - Ms[1] if ctx.DR >= 2 else np.nan, np.nan) if ctx.DR >= 2 \
            else np.full(c, np.nan)
        acc.gene_col(f"{side}_z_gap_between_drugs", g0, gap, np.float32)
    acc.gene_col("n_lines_expressing", g0, expressed.sum(axis=1), np.int16)
    # ---- legacy units of the gene pass (6.2)
    dlt_extra, le_extra = {}, {}
    if ctx.legacy:
        _legacy_chunk(ctx, g0, g1, acc, bufs, dict(z=z, lfc=lfc, qup=qup, qdn=qdn, vs=vs, call=call, Z=Z, X=X,
                                                     fold=fold, upT=upT, dnT=dnT, bu=bu, bd=bd, best=best,
                                                     gi=gi, di=di, li=li), le_extra, dlt_extra)
    le.update(le_extra)
    bufs["line_effects"].push(_frame(le, acc.nan, "line_effects.parquet"), g1)
    dlt.update(dlt_extra)
    acc.dlt_rows += len(dlt["col"])
    bufs["drug_line_top"].push(_frame(dlt, acc.nan, "drug_line_top.parquet"), g1)


def _legacy_chunk(ctx, g0, g1, acc, bufs, v, le_extra, dlt_extra):
    TL = _legacy()
    out, D, L, t = ctx.out, ctx.D, ctx.L, ctx.t
    c = g1 - g0
    cols = np.arange(g0, g1, dtype=np.int64)
    pe = _cols(out, "poseff", g0, g1)
    fl = _legacy_flag_fn(ctx, g0, g1, np.ascontiguousarray(v["z"].T), pe)
    sym, ddrug, ddose = ctx.sym, ctx.dd_drug_lab, ctx.dd_dose_lab
    cname = ctx.meta["cell_name"]
    gl_l = np.repeat(np.arange(c), L)
    # line_effects legacy units
    le_extra.update({"symbol": sym[np.repeat(cols, L)], "cell_line_id": np.tile(ctx.line_id, c),
                     "cell_name": np.tile(cname, c)})
    for side, b in (("up", v["bu"]), ("down", v["bd"])):
        bb = b.ravel()
        ok = bb >= 0
        lab_d = np.where(ok, ddrug[np.maximum(bb, 0)], "").astype(object)
        lab_s = np.where(ok, ddose[np.maximum(bb, 0)], "").astype(object)
        fs = np.full(bb.size, "", dtype=object)
        cl = np.zeros(bb.size, dtype=bool)
        if ok.any():
            fs[ok], cl[ok] = fl(bb[ok], gl_l[ok])
        le_extra.update({f"best_{side}_drug": lab_d, f"best_{side}_dose": lab_s, f"best_{side}_drug_all": lab_d,
                         f"best_{side}_dose_all": lab_s, f"best_{side}_flags": fs})
        n_all = (v["upT"] if side == "up" else v["dnT"]).sum(axis=1).ravel().astype(np.int16)
        X, Z = v["X"], v["Z"]
        le_extra.update({f"best_{side}_flags": fs, f"n_dd_{side}_all": n_all,
                         f"best_{side}_dd_all": bb.astype(np.int32),
                         f"best_{side}_lfc_all": _take(X, b, 1).ravel().astype(np.float32),
                         f"best_{side}_z_all": _take(Z, b, 1).ravel().astype(np.float32),
                         f"best_{side}_flags_all": fs, f"best_{side}_clean_all": cl,
                         f"best_{side}_cc_share_all": np.full(bb.size, np.nan, dtype=np.float32)})
    # drug_line_top legacy units
    gi, di, li = v["gi"], v["di"], v["li"]
    fs, cl = fl(di, gi)
    dlt_extra.update({"symbol": sym[cols[gi]] if gi.size else np.zeros(0, object),
                      "drug": ddrug[di] if di.size else np.zeros(0, object),
                      "dose": ddose[di] if di.size else np.zeros(0, object),
                      "cell_name": cname[li] if li.size else np.zeros(0, object),
                      "flags": fs.astype(object), "clean": cl.astype(bool),
                      "cc_share": np.full(gi.size, np.nan, dtype=np.float32)})
    # genes legacy units
    call = v["call"]
    for side, sgn in (("up", 1), ("down", -1)):
        b = v["best"][side]
        ok = b >= 0
        fs_g = np.full(c, "", dtype=object)
        if ok.any():
            fs_g[ok] = fl(b[ok], np.flatnonzero(ok))[0]
        acc.gene_col(f"best_{side}_flags", g0, fs_g, object)
        gi2, di2 = np.nonzero(call == sgn)
        n_clean = np.zeros(c, dtype=np.int64)
        if gi2.size:
            _, cl2 = fl(di2, gi2)
            np.add.at(n_clean, gi2[cl2], 1)
        acc.gene_col(f"n_dd_{side}_clean", g0, n_clean, np.int32)
    # drug_effects (legacy file)
    z, qup, qdn = v["z"], v["qup"], v["qdn"]
    with np.errstate(invalid="ignore"):
        keep = (np.abs(z) >= KEEP_ABS_Z) | (qup < atlas_core.Q_CUT) | (qdn < atlas_core.Q_CUT)
    gk, dk = np.nonzero(keep)
    if gk.size:
        meas = None
        if ctx.lg_measured_path is not None:
            m = np.load(ctx.lg_measured_path, mmap_mode="r")
            try:
                meas = np.array(m[:, g0:g1], dtype=bool)
            finally:
                common.close_memmap(m)
                del m
        Zk, Xk = v["Z"][gk, dk], v["X"][gk, dk]                         # (k, L)
        mz, mu, md, _, _ = (m[:, 0, :] for m in TL.line_counts(
            Zk[:, None, :], Xk[:, None, :], t, measured=None if meas is None else meas[:, gk], masks=True))
        Zm = Zk if meas is None else np.where(meas[:, gk].T, Zk, np.nan)
        fs, cl = fl(dk, gk)
        de = {"col": cols[gk].astype(np.int32), "symbol": sym[cols[gk]], "dd": dk.astype(np.int32),
              "drug": ddrug[dk], "dose": ddose[dk], "conc": ctx.dd_conc[dk].astype(np.float64),
              "lfc": v["lfc"][gk, dk], "fold": v["fold"][gk, dk], "z": z[gk, dk], "q_up": qup[gk, dk],
              "q_down": qdn[gk, dk], "flags": fs.astype(object), "clean": cl.astype(bool),
              "n_lines_measured": mz.sum(axis=1).astype(np.int16), "n_lines_up": mu.sum(axis=1).astype(np.int16),
              "n_lines_down": md.sum(axis=1).astype(np.int16),
              "lines_up": TL._line_lists(cname, Zm, mu, 1.0), "lines_down": TL._line_lists(cname, Zm, md, -1.0),
              "pattern_up": np.full(gk.size, "", dtype=object), "pattern_down": np.full(gk.size, "", dtype=object),
              "cc_share": np.full(gk.size, np.nan, dtype=np.float32),
              "n_wells": np.clip(ctx.core_dds["n_wells"].to_numpy(np.int64)[dk], -128, 127).astype(np.int8),
              "lfc_vs_dmso": v["vs"][gk, dk]}
        acc.de_rows += gk.size
        bufs["drug_effects"].push(_frame(de, acc.nan, "drug_effects.parquet"), g1)
    else:
        bufs["drug_effects"].push(None, g1)


def phase_b(ctx):
    out, G, D = ctx.out, ctx.G, ctx.D
    dims = common.Dims(G=G, N=ctx.N, L=ctx.L, D=D, DR=ctx.DR, P=ctx.P, NP=0, VP=ctx.VP, K=0)
    fixed = sum(v for k, v in _holds("B", dims).items() if k not in ("gene_chunk", "runtime"))
    c = _chunk(ctx, bytes_per_gene_b(dims), G, fixed)
    ctx.chunk_b = c
    _drug_dose_pairs_index(ctx)
    ctx.ddg_flag_ids = _flag_ids_of(out, ("dd", "gene"))
    acc = _Acc(ctx)
    names = {"gene_dd": "gene_dd", "line_effects": "line_effects", "drug_line_top": "drug_line_top"}
    if ctx.legacy:
        names["drug_effects"] = "drug_effects"
    writers = {k: _ArrowParts(out, f"{TB}/{v}.parquet", key="col") for k, v in names.items()}
    bufs = {k: _RowGroups(w, G) for k, w in writers.items()}
    try:
        for g0 in range(0, G, c):
            g1 = min(G, g0 + c)
            _gene_chunk(ctx, g0, g1, acc, bufs)
        for b in bufs.values():
            b.push(None, G)
        for w in writers.values():
            w.close()
    except BaseException:
        for w in writers.values():
            w.__exit__(RuntimeError, None, None)
        raise
    ctx.rows["gene_dd"] = writers["gene_dd"].rows
    ctx.rows["line_effects"] = writers["line_effects"].rows
    ctx.rows["drug_line_top"] = writers["drug_line_top"].rows
    if ctx.legacy:
        ctx.rows["drug_effects"] = writers["drug_effects"].rows
    ctx.acc = acc
    log(f"  gene pass: {G:,} genes in chunks of {c:,}; gene_dd {writers['gene_dd'].rows:,} rows")


# ----------------------------------------------------------------------------- phase D2: dd x line flags (2.5)
def _relative_counts(n_genes, measured):
    """rel_log2 and sel_z of drug_line_response (e1e107c line_selectivity without the threshold part), float64."""
    ng = np.where(measured, np.asarray(n_genes, dtype=np.float64), np.nan)
    line_med, _ = _median_last(ng.T)
    with np.errstate(invalid="ignore", divide="ignore"):
        rel = np.log2((ng + 1.0) / (line_med[None, :] + 1.0))
    med, _ = _median_last(rel)
    mad, _ = _median_last(np.abs(rel - med[:, None]))
    with np.errstate(invalid="ignore", divide="ignore"):
        sel = (rel - med[:, None]) / np.maximum(MAD_SD * np.nan_to_num(mad), SEL_MAD_FLOOR)[:, None]
    return rel, np.where(measured, sel, np.nan)


def phase_d2(ctx):
    a = ctx.acc
    nval = a.dl["nval"]
    measured = nval > 0
    ng = a.dl["nup"] + a.dl["ndn"]
    ngu = a.dl["nupu"] + a.dl["ndnu"]
    with np.errstate(invalid="ignore", divide="ignore"):
        rms = np.where(measured, np.sqrt(a.dl_ssc / np.maximum(nval, 1)), np.nan)
        rmsu = np.where(measured, np.sqrt(a.dl_ss / np.maximum(nval, 1)), np.nan)
    rel, sel = _relative_counts(ng, measured)
    relu, selu = _relative_counts(ngu, measured)
    dl = {"measured": measured, "n_genes": ng, "n_genes_u": ngu, "rms": rms, "rmsu": rmsu, "rel": rel, "sel_z": sel,
          "relu": relu, "selu": selu}
    for k in ("DD_A", "DD_A_uncorrected", "DD_Az", "DD_Az_uncorrected", "DD_beta", "DD_beta_uncorrected", "DD_rcor",
              "DD_rcor_uncorrected"):
        dl[k] = _whole(ctx.out, k)
    dl["abundance_z"] = dl["DD_Az"]
    t, ctx.m5, ctx.m6 = flag_dd_line(ctx.out, dl)
    ctx.tallies.update(t)
    ctx.dl = dl


# ----------------------------------------------------------------------------- phase E: the small tables
def _cast(values, dtype, n):
    v = values
    if dtype in ("string",):
        s = pd.Series(v, dtype=object) if not isinstance(v, pd.Series) else v.astype(object)
        return s.where(s.notna(), "").astype(str).to_numpy(dtype=object) if len(s) else np.zeros(0, dtype=object)
    if dtype.startswith("list<"):
        inner = dtype[5:-1]
        npd = np.dtype(inner) if inner != "string" else object
        arr = np.empty(n, dtype=object)
        for i, x in enumerate(list(v)):
            arr[i] = np.asarray([] if x is None else x, dtype=npd)
        return arr
    if dtype == "bool":
        s = pd.Series(v)
        if s.dtype == object:
            s = s.map(lambda x: str(x).strip().lower() in ("true", "1") if isinstance(x, str) else bool(x)
                      if x is not None and x == x else False)
        return s.to_numpy(dtype=bool)
    if dtype in ("json",):
        return np.asarray(v, dtype=object)
    return np.asarray(v).astype(dtype)


def _assemble(ctx, name, computed: dict, sources=()):
    """The frame of tables/<name> in the FileSpec's column order: each column from `computed`, else from the first
    source frame holding it (core's columns copied under their name), cast to the declared dtype."""
    spec = schema.spec_for(f"{TB}/{name}")
    n = None
    for v in computed.values():
        n = len(v)
        break
    cols = {}
    for c in spec.columns:
        if c.name in computed:
            v = computed[c.name]
        else:
            src = next((s for s in sources if s is not None and c.name in s.columns), None)
            if src is None:
                raise SystemExit(f"tables: no value for {name} column {c.name} (its input file lacks it); rerun the "
                                 "stage that writes it")
            v = src[c.name].to_numpy()
        cols[c.name] = _cast(v, c.dtype, len(v))
        n = len(cols[c.name])
    df = pd.DataFrame(cols)
    _nan_add(ctx.nan_rec, name, {k: v for k, v in cols.items()})
    return df


def _write(ctx, name, df):
    common.write_table(df, ctx.out, f"{TB}/{name}")
    ctx.rows[name.rsplit(".", 1)[0]] = int(len(df))


def _level_ids(out, level, n):
    ids_ = _flag_ids_of(out, level)
    if not ids_:
        return np.full(n, "", dtype=object)
    return flags.ids_column({f: flags.read_mask(out, f).reshape(-1) for f in ids_})


def _flag_units_dd(ctx):
    """The legacy flag units of drugdoses (6.3): nb_genes (tokens with dd_gene_nb_partner_same_sign set, per
    drug-dose), nb_shared (shared of the main record, -1 when none) and nb_alert (flags.render of the main record's
    flag, '' when none). The alert is rendered from the flag's own record (one row per set position, the fields at that
    position): under the flag test modes (4.6) a set position need not be a dd_pairs record."""
    D = ctx.D
    nb_genes = np.zeros(D, dtype=np.int64)
    for d0 in range(0, D, 64):                 # row blocks of the D x G mask (not the whole mask, TABLES-R1)
        nb_genes[d0:d0 + 64] = _mask_rows(ctx.out, "dd_gene_nb_partner_same_sign", d0, d0 + 64).sum(axis=1)
    alert = np.full(D, "", dtype=object)
    nb_sh = np.full(D, -1, dtype=np.int64)
    recs = {}
    for d in np.flatnonzero(ctx.lg_main >= 0):
        e = int(ctx.lg_main[d])
        nb_sh[d] = int(ctx.lg_main_shared[d])
        fid = ctx.lg_tier[d]
        if fid not in recs:
            rs = flags.read_set(ctx.out, fid)
            kc = flags.key_columns(flags.entry(fid).level)
            recs[fid] = (rs, {(int(x), int(y)): i for i, (x, y) in enumerate(zip(rs[kc[0]], rs[kc[1]]))})
        rs, at = recs[fid]
        i = at[(int(d), e)]
        # value by column (a row of mixed dtypes would turn the int fields into floats: '2.0 lower doses')
        alert[d] = flags.render(fid, {k: rs[k].iat[i] for k in flags.entry(fid).fields})
    return nb_genes, nb_sh, alert


def _flag_present(out, fid):
    return fid in flags.registry() and os.path.exists(os.path.join(out, *flags.flag_folder(fid).split("/"),
                                                                   f"{fid}.npy"))


def _flag_units_plates(ctx):
    """The two legacy flag units of plates.parquet of 6.2: core's plate_excluded_by_option per plate and
    well_cells_lt_low_same_drug_gt_high per well."""
    out = ctx.out
    excl = flags.read_mask(out, "plate_excluded_by_option").reshape(-1) \
        if _flag_present(out, "plate_excluded_by_option") else np.zeros(ctx.P, bool)
    fw_id = "well_cells_lt_low_same_drug_gt_high"
    fw = flags.read_mask(out, fw_id).reshape(-1) if _flag_present(out, fw_id) else np.zeros(ctx.N, bool)
    return excl.astype(bool), fw.astype(bool)


def _flag_units_plate_pairs(ctx, pa_, pb_):
    """plate_pairs flag_ids: F12 at (plate_a, plate_b)."""
    if not len(pa_):
        return np.zeros(0, dtype=object)
    return flags.ids_column({"plate_pair_shared_dd_share_ge": ctx.f12[pa_, pb_]})


def _labels(ctx):
    g = ctx.genes
    sym = g["symbol"].fillna("").astype(str).to_numpy(dtype=object)
    ens = g["ensembl_id"].fillna("").astype(str).to_numpy(dtype=object)
    dup = pd.Series(sym).duplicated(keep=False).to_numpy() & (sym != "")
    ctx.sym = sym
    ctx.gene_label = np.array([f"{s} ({e})" if d else (s if s else f"token {t}")
                               for s, e, d, t in zip(sym, ens, dup, g["token_id"].to_numpy())], dtype=object)
    ctx.dd_drug_lab = ctx.dds["drug"].astype(str).to_numpy(dtype=object)
    ctx.dd_dose_lab = ctx.dds["dose"].astype(str).to_numpy(dtype=object)
    ctx.line_id = ctx.lines["cell_line_id"].fillna("").astype(str).to_numpy(dtype=object)
    ctx.meta = _metadata_lines(ctx.out, ctx)


def _dd_rows(ctx):
    """One pass over the drug-dose rows: top lists of drugdoses and the GMT members (2.7, 2.17). Twins (2.1 rules 1
    and 3): z_unscaled and lfc_W0 at the top cols, and the top lists chosen by call_unscaled and z_unscaled."""
    out, D, G = ctx.out, ctx.D, ctx.G
    cols = np.arange(G, dtype=np.int64)
    res = {f"{pre}_{k}": [] for pre in ("up", "dn", "upu", "dnu") for k in ("cols", "z", "lfc", "zu", "l0", "tb")}
    gmt = {"scaled": [], "unscaled": []}
    for d0 in range(0, D, DD_ROWS):
        d1 = min(D, d0 + DD_ROWS)
        zr, lr = _rows(out, "z", d0, d1), _rows(out, "lfc", d0, d1)
        zur, l0r = _rows(out, "z_unscaled", d0, d1), _rows(out, "lfc_W0", d0, d1)
        cr, cu = _rows(out, "call", d0, d1, np.int8), _rows(out, "call_u", d0, d1, np.int8)
        for i in range(d1 - d0):
            for sg, pre, desc in ((1, "up", True), (-1, "dn", False)):
                for cc, vv, p in ((cr, zr, pre), (cu, zur, pre + "u")):
                    called = np.flatnonzero(cc[i] == sg)
                    idx, tb, _ = keys.top_k(vv[i, called].astype(np.float64), TOP_GENES, key=cols[called],
                                            descending=desc)
                    sel = called[idx]
                    res[f"{p}_cols"].append(sel.astype(np.int32))
                    res[f"{p}_z"].append(zr[i, sel].astype(np.float32))
                    res[f"{p}_lfc"].append(lr[i, sel].astype(np.float32))
                    res[f"{p}_zu"].append(zur[i, sel].astype(np.float32))
                    res[f"{p}_l0"].append(l0r[i, sel].astype(np.float32))
                    res[f"{p}_tb"].append(tb)
            for k, c in (("scaled", cr[i]), ("unscaled", cu[i])):        # int32 members (3.1)
                gmt[k].append((np.flatnonzero(c == 1).astype(np.int32),
                               np.flatnonzero(c == -1).astype(np.int32)))
    return res, gmt


def _dose_summary(ds, nc, conc):
    """(max_called, best_dd, best_dd_n_tied, n_doses_active, lowest_active_dose_index) of one drug from the call
    counts nc of its drug-doses ds (dd order = conc order; 2.8; TABLES-44, -81)."""
    if not ds.size:
        return 0, -1, 0, 0, -1
    mx = int(nc.max())
    at = ds[nc == mx]
    o = np.lexsort((at, conc[at]))
    act = nc >= MIN_ACTIVE_GENES
    low = -1
    if act[-1]:
        k = ds.size - 1
        while k > 0 and act[k - 1]:
            k -= 1
        low = k
    return mx, int(at[o[-1]]), max(int(at.size) - 1, 0), int(np.sum(act)), low


def _write_gmt(ctx, gmt):
    rec = {}
    names = {"scaled": "drugdose_signatures.gmt", "unscaled": "drugdose_signatures_unscaled.gmt"}
    unit = ctx.dds["unit"].fillna("").astype(str).to_numpy(dtype=object)
    for kind, sets in gmt.items():
        n_empty, total = 0, 0
        path = os.path.join(ctx.out, TB, names[kind])
        tmp = path + ".tmp"
        # written line by line through a temporary file (the text is never held whole, 20-tables 3.1; TABLES-R1)
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            for d, (up, dn) in enumerate(sets):
                for sign, mem in (("up", up), ("down", dn)):
                    cs = "+1" if sign == "up" else "-1"
                    desc = f"{ctx.dd_drug_lab[d]} | {ctx.dd_dose_lab[d]} {unit[d]} | call {cs} | {mem.size} tokens"
                    fh.write("\t".join([f"dd{d:05d}_{sign}", desc] + [str(x) for x in ctx.gene_label[mem]]) + "\n")
                    n_empty += int(mem.size == 0)
                    total += int(mem.size)
        common.replace_file(tmp, path)
        rec[names[kind].rsplit(".", 1)[0]] = {"sets": 2 * ctx.D, "sets_empty": n_empty, "members_total": total}
    ctx.gmt_rec = rec
    D = ctx.D
    dd = np.repeat(np.arange(D), 2)
    sign = np.tile(np.array([1, -1], dtype=np.int8), D)
    nm = np.array([f"dd{d:05d}_{'up' if s == 1 else 'down'}" for d, s in zip(dd, sign)], dtype=object)
    n_s = np.array([x.size for pair in gmt["scaled"] for x in pair], dtype=np.int32)
    n_u = np.array([x.size for pair in gmt["unscaled"] for x in pair], dtype=np.int32)
    _write(ctx, "gmt_sets.parquet", _assemble(ctx, "gmt_sets.parquet", {
        "dd": dd.astype(np.int32), "call_sign": sign, "set_name": nm, "n_members": n_s, "n_members_unscaled": n_u}))


def phase_e(ctx):
    TL = _legacy() if ctx.legacy else None
    out, D, L, G, P, N = ctx.out, ctx.D, ctx.L, ctx.G, ctx.P, ctx.N
    a = ctx.acc
    dl = ctx.dl
    # ---- drug_line_response (2.5)
    dd_r = np.repeat(np.arange(D), L)
    ln_r = np.tile(np.arange(L), D)
    rv = lambda x: np.asarray(x).ravel()      # noqa: E731
    comp = {"dd": dd_r.astype(np.int32), "line": ln_r.astype(np.int16), "n_genes_with_value": rv(a.dl["nval"]),
            "measured": rv(dl["measured"]), "n_up": rv(a.dl["nup"]), "n_down": rv(a.dl["ndn"]),
            "n_genes": rv(dl["n_genes"]), "n_up_unscaled": rv(a.dl["nupu"]), "n_down_unscaled": rv(a.dl["ndnu"]),
            "n_genes_unscaled": rv(dl["n_genes_u"]), "rms_z": rv(dl["rms"]), "rms_z_unclipped": rv(dl["rmsu"]),
            "rel_log2": rv(dl["rel"]), "sel_z": rv(dl["sel_z"]), "rel_log2_unscaled": rv(dl["relu"]),
            "sel_z_unscaled": rv(dl["selu"]), "log2_rel_abundance": rv(dl["DD_A"]), "abundance_z": rv(dl["DD_Az"]),
            "response_strength": rv(dl["DD_beta"]), "response_r": rv(dl["DD_rcor"]),
            "log2_rel_abundance_uncorrected": rv(dl["DD_A_uncorrected"]),
            "abundance_z_uncorrected": rv(dl["DD_Az_uncorrected"]),
            "response_strength_uncorrected": rv(dl["DD_beta_uncorrected"]),
            "response_r_uncorrected": rv(dl["DD_rcor_uncorrected"])}
    if ctx.legacy:
        lgf = ctx.lg_dd_flags
        trusted, clean = TL.legacy_trusted(lgf)
        comp.update({"drug": ctx.dd_drug_lab[dd_r], "dose": ctx.dd_dose_lab[dd_r], "conc": ctx.dd_conc[dd_r],
                     "cell_line_id": ctx.line_id[ln_r], "cell_name": ctx.meta["cell_name"][ln_r],
                     "selective": rv(ctx.m5), "depleted": rv(ctx.m6), "abundance_trusted": trusted[dd_r],
                     "in_growth_analysis": rv(dl["measured"]) & trusted[dd_r], "flags": lgf[dd_r],
                     "clean": clean[dd_r]})
        ctx.lg_trusted = trusted
    _write(ctx, "drug_line_response.parquet", _assemble(ctx, "drug_line_response.parquet", comp))
    # ---- per-drug-dose row pass: top lists and GMT members
    tops, gmt = _dd_rows(ctx)
    _write_gmt(ctx, gmt)
    del gmt
    # ---- drugdoses (2.7)
    cw = ctx.core_wells
    wdd = cw["dd"].to_numpy(np.int64)
    wells_of = [np.flatnonzero(wdd == d).astype(np.int32) for d in range(D)]
    plates_of = [np.unique(ctx.w_plate[w]).astype(np.int32) for w in wells_of]
    n_touch = ctx.n_touch
    f7 = ctx.nb_finals[_NB_IDS[0]]
    comp = {"dd": np.arange(D, dtype=np.int32), "dose_index": ctx.dose_index.astype(np.int8),
            "n_doses": ctx.n_doses.astype(np.int8), "n_wells": ctx.core_dds["n_wells"].to_numpy(),
            "wells": wells_of, "plates": plates_of, "n_genes_with_value": a.dd_nval.astype(np.int32),
            "n_touching_dd": n_touch.astype(np.int16)}
    for side, pre in (("up", "up"), ("down", "dn")):
        comp.update({f"top_{side}_cols": tops[f"{pre}_cols"], f"top_{side}_z": tops[f"{pre}_z"],
                     f"top_{side}_lfc": tops[f"{pre}_lfc"],
                     f"top_{side}_n_tied_beyond": np.array(tops[f"{pre}_tb"], dtype=np.int32),
                     f"top_{side}_z_unscaled": tops[f"{pre}_zu"], f"top_{side}_lfc_W0": tops[f"{pre}_l0"],
                     f"top_{side}_unscaled_cols": tops[f"{pre}u_cols"], f"top_{side}_unscaled_z": tops[f"{pre}u_zu"],
                     f"top_{side}_unscaled_n_tied_beyond": np.array(tops[f"{pre}u_tb"], dtype=np.int32)})
    comp.update({"n_lines_sel_flag": ctx.m5.sum(axis=1).astype(np.int16),
                 "n_touching_flagged": f7.sum(axis=1).astype(np.int16)})
    if ctx.legacy:
        f4_n, nb_sh, alert = _flag_units_dd(ctx)
        cn = ctx.meta["cell_name"]
        comp.update({
            "flags": ctx.lg_dd_flags, "atlas_flags": ctx.lg_atlas_flags,
            "top_up": np.array(["; ".join(ctx.sym[x]) for x in tops["up_cols"]], dtype=object),
            "top_down": np.array(["; ".join(ctx.sym[x]) for x in tops["dn_cols"]], dtype=object),
            "nb_tier": ctx.lg_tier, "nb_partners": np.array([",".join(str(e) for e in ctx.lg_partners.get(d, []))
                                                             for d in range(D)], dtype=object),
            "nb_partner_dd": ctx.lg_main.astype(np.int32), "nb_shared": nb_sh.astype(np.int32),
            "nb_genes": f4_n.astype(np.int32), "nb_alert": alert,
            "n_selective_lines": ctx.m5.sum(axis=1).astype(np.int32),
            "selective_lines": np.array([", ".join(cn[np.flatnonzero(ctx.m5[d])]) for d in range(D)], dtype=object),
            "salt_base": np.full(D, "", dtype=object)})
    _write(ctx, "drugdoses.parquet", _assemble(ctx, "drugdoses.parquet", comp, (ctx.dds, ctx.core_dds)))
    # ---- drugs (2.8)
    DR = ctx.DR
    cd = ctx.core_dds
    ncall = (cd["n_genes_up"].to_numpy(np.int64) + cd["n_genes_down"].to_numpy(np.int64))
    ncallu = (cd["n_genes_up_unscaled"].to_numpy(np.int64) + cd["n_genes_down_unscaled"].to_numpy(np.int64))
    dr_rows = {k: [] for k in ("dds", "nc", "ncu", "npl", "share")}
    summ = {"": {k: [] for k in ("max", "best", "tied", "act", "low")}}
    summ["_unscaled"] = {k: [] for k in summ[""]}
    w_dr = np.where(wdd >= 0, ctx.dd_drug[np.maximum(wdd, 0)], -1)
    for r in range(DR):
        ds = ctx.drug_dds[r]
        dr_rows["dds"].append(ds.astype(np.int32))
        dr_rows["nc"].append(ncall[ds].astype(np.int32))
        dr_rows["ncu"].append(ncallu[ds].astype(np.int32))
        for sfx, nc in (("", ncall[ds]), ("_unscaled", ncallu[ds])):       # the twin from the unscaled counts
            for k, v in zip(("max", "best", "tied", "act", "low"), _dose_summary(ds, nc, ctx.dd_conc)):
                summ[sfx][k].append(v)
        wr = np.flatnonzero(w_dr == r)
        dr_rows["npl"].append(int(np.unique(ctx.w_plate[wr]).size))
        share = False
        for i in range(len(ds)):
            for j in range(i + 1, len(ds)):
                if np.intersect1d(plates_of[ds[i]], plates_of[ds[j]]).size:
                    share = True
        dr_rows["share"].append(share)
    comp = {"drug_rank": np.arange(DR, dtype=np.int32), "is_vehicle": ctx.is_vehicle_drug,
            "n_doses": np.array([x.size for x in ctx.drug_dds], dtype=np.int8), "dds": dr_rows["dds"],
            "n_called_by_dose": dr_rows["nc"], "n_called_by_dose_unscaled": dr_rows["ncu"]}
    for sfx, sm in summ.items():
        comp.update({f"max_called{sfx}": np.array(sm["max"], dtype=np.int32),
                     f"best_dd{sfx}": np.array(sm["best"], dtype=np.int32),
                     f"best_dd{sfx}_n_tied": np.array(sm["tied"], dtype=np.int8),
                     f"n_doses_active{sfx}": np.array(sm["act"], dtype=np.int8),
                     f"lowest_active_dose_index{sfx}": np.array(sm["low"], dtype=np.int8)})
    comp.update({"n_plates": np.array(dr_rows["npl"], dtype=np.int16),
                 "doses_share_a_plate": np.array(dr_rows["share"], dtype=bool)})
    if ctx.legacy:
        lab = ctx.dd_dose_lab
        comp.update({"doses": np.array([" / ".join(lab[x]) for x in dr_rows["dds"]], dtype=object),
                     "n_sig_by_dose": np.array([" / ".join(str(int(v)) for v in x) for x in dr_rows["nc"]],
                                               dtype=object),
                     "max_sig": comp["max_called"],
                     "best_dose": np.array([lab[b] if b >= 0 else "" for b in summ[""]["best"]], dtype=object),
                     "lowest_active_dose": np.array([lab[x[k]] if k >= 0 else "" for x, k in
                                                     zip(dr_rows["dds"], summ[""]["low"])], dtype=object),
                     "flags_by_dose": np.full(DR, "", dtype=object),
                     "signature_r_between_doses": np.full(DR, "", dtype=object),
                     "dose_plates": np.full(DR, "", dtype=object)})
    _write(ctx, "drugs.parquet", _assemble(ctx, "drugs.parquet", comp, (ctx.drugs,)))
    ctx.drug_share = np.array(dr_rows["share"], dtype=bool)
    ctx.drug_npl = np.array(dr_rows["npl"], dtype=np.int64)
    # ---- drug_dose_pairs (2.9)
    pr = a.pairs
    with np.errstate(invalid="ignore", divide="ignore"):
        cos = {m: np.where((pr[m]["saa"] > 0) & (pr[m]["sbb"] > 0),
                           pr[m]["sab"] / np.sqrt(pr[m]["saa"] * pr[m]["sbb"]), np.nan) for m in pr}
    _write(ctx, "drug_dose_pairs.parquet", _assemble(ctx, "drug_dose_pairs.parquet", {
        "drug_rank": ctx.ddp_r.astype(np.int32), "dd_a": ctx.ddp_a.astype(np.int32),
        "dd_b": ctx.ddp_b.astype(np.int32), "n_genes": pr["z"]["n"].astype(np.int32),
        "cosine_z": cos["z"].astype(np.float32), "cosine_z_unscaled": cos["z_unscaled"].astype(np.float32),
        "n_genes_lfc": pr["lfc"]["n"].astype(np.int32), "cosine_lfc": cos["lfc"].astype(np.float32),
        "cosine_lfc_W0": cos["lfc_W0"].astype(np.float32)}))
    # ---- genes (2.6)
    g = a.genes
    comp = {"label": ctx.gene_label, "flag_ids": _level_ids(out, ("gene",), G)}
    for k in ("n_dd_with_value", "n_dd_up", "n_dd_down", "n_dd_up_unscaled", "n_dd_down_unscaled",
              "up_z_gap_between_drugs", "down_z_gap_between_drugs", "n_lines_expressing"):
        comp[k] = g[k]
    for side in ("up", "down"):
        for k in ("dd", "n_tied", "z", "lfc", "lfc_W0", "log10_q", "unscaled_dd", "unscaled_n_tied", "unscaled_z"):
            comp[f"best_{side}_{k}"] = g[f"best_{side}_{k}"]
    if ctx.legacy:
        comp.update({"token": ctx.genes["token_id"].to_numpy(np.int64), "kind": np.full(G, "gene", dtype=object)})
        for side in ("up", "down"):
            b = g[f"best_{side}_dd"].astype(np.int64)
            ok = b >= 0
            comp[f"best_{side}_drug"] = np.where(ok, ctx.dd_drug_lab[np.maximum(b, 0)], "").astype(object)
            comp[f"best_{side}_dose"] = np.where(ok, ctx.dd_dose_lab[np.maximum(b, 0)], "").astype(object)
            with np.errstate(over="ignore", invalid="ignore"):
                comp[f"best_{side}_fold"] = np.exp2(g[f"best_{side}_lfc"].astype(np.float64)).astype(np.float32)
            comp[f"best_{side}_q"] = g[f"best_{side}_q"]
            comp[f"best_{side}_flags"] = g[f"best_{side}_flags"]
            comp[f"n_dd_{side}_clean"] = g[f"n_dd_{side}_clean"]
            nl = "n_lines_up" if side == "up" else "n_lines_down"
            for k, v in (("dd", np.full(G, -1, np.int32)), ("drug", np.full(G, "", object)),
                         ("dose", np.full(G, "", object)), ("fold", np.full(G, np.nan, np.float32)),
                         ("z", np.full(G, np.nan, np.float32)), ("q", np.full(G, np.nan, np.float32)),
                         ("flags", np.full(G, "", object)), (nl, np.full(G, -1, np.int32)),
                         ("pattern", np.full(G, "", object))):
                comp[f"best_clean_{side}_{k}"] = v
        comp["up_specificity_z_gap"] = g["up_z_gap_between_drugs"]
        comp["down_specificity_z_gap"] = g["down_z_gap_between_drugs"]
    _write(ctx, "genes.parquet", _assemble(ctx, "genes.parquet", comp, (ctx.genes, ctx.core_genes)))
    # ---- lines (2.10)
    with np.errstate(invalid="ignore"):
        n_ab = np.isfinite(dl["DD_Az"]).sum(axis=0)
    mr, _ = _median_last(dl["DD_beta"].T)
    mru, _ = _median_last(dl["DD_beta_uncorrected"].T)
    comp = {"cell_name": ctx.meta["cell_name"], "depmap_id": ctx.meta["depmap_id"],
            "cellosaurus_id": ctx.meta["cellosaurus_id"], "n_dd_with_abundance": n_ab.astype(np.int32),
            "median_response": mr.astype(np.float32), "median_response_uncorrected": mru.astype(np.float32),
            "n_dd_abundance_flag": ctx.m6.sum(axis=0).astype(np.int32),
            "n_dd_sel_flag": ctx.m5.sum(axis=0).astype(np.int32), "flag_ids": _level_ids(out, ("line",), L)}
    srcs = [ctx.lines, ctx.core_lines]
    if ctx.legacy:
        lcsv = None
        p = _path(out, "legacy_lines_csv")
        if os.path.exists(p):
            lcsv = pd.read_csv(p)
            if len(lcsv) != L:
                lcsv = None
        if lcsv is None:
            ctx.missing.append({"path": INPUTS["legacy_lines_csv"], "columns_left_empty": [
                "lines.n_cells_total", "lines.in_growth_analysis", "lines.wells_usable", "lines.pct_wells_usable"]})
            lcsv = pd.DataFrame({"n_cells_total": np.zeros(L, np.int64), "in_growth_analysis": np.zeros(L, bool),
                                 "wells_usable": np.zeros(L, np.int64), "pct_wells_usable": np.full(L, np.nan)})
        trusted = ctx.lg_trusted
        comp.update({"Cell_ID_DepMap": ctx.meta["depmap_id"], "tp53_status": np.full(L, "", dtype=object),
                     "drivers": np.full(L, "", dtype=object),
                     "n_dd_depleted": comp["n_dd_abundance_flag"],
                     "n_dd_depleted_clean": (ctx.m6 & trusted[:, None]).sum(axis=0).astype(np.int32)})
        srcs.append(lcsv[["n_cells_total", "in_growth_analysis", "wells_usable", "pct_wells_usable"]])
    _write(ctx, "lines.parquet", _assemble(ctx, "lines.parquet", comp, srcs))
    # ---- plate_dose_groups (2.12)
    vpf = ctx.core_vps
    comp = {"flag_ids": _level_ids(out, ("vp",), ctx.VP)}
    _write(ctx, "plate_dose_groups.parquet", _assemble(ctx, "plate_dose_groups.parquet", comp, (ctx.vps, vpf)))
    # ---- plates (2.11)
    veh_w = common.is_vehicle(cw["drug"].astype(str).tolist(), ctx.vehicle_rule) if "drug" in cw.columns \
        else cw["is_vehicle"].to_numpy(bool)
    cells = cw["n_cells"].to_numpy(np.float64)
    vp_plate = ctx.vps["plate"].to_numpy(np.int64)
    fac = vpf["factor"].to_numpy(np.float64)
    pf_max = np.array([np.max(fac[vp_plate == p]) if np.any(vp_plate == p) else np.nan for p in range(P)])
    vw = [np.flatnonzero((ctx.w_plate == p) & veh_w).astype(np.int32) for p in range(P)]
    comp = {"n_wells": np.bincount(ctx.w_plate, minlength=P).astype(np.int16),
            "n_vehicle_wells": np.array([x.size for x in vw], dtype=np.int16), "vehicle_wells": vw,
            "n_dd": ctx.plate_n_dd.astype(np.int16), "n_drugs": ctx.plate_n_drugs.astype(np.int16),
            "median_cells_per_well": np.array([np.median(cells[ctx.w_plate == p]) if np.any(ctx.w_plate == p)
                                               else np.nan for p in range(P)], dtype=np.float32),
            "n_dose_groups": np.bincount(vp_plate, minlength=P).astype(np.int16),
            "plate_factor_max": pf_max.astype(np.float32), "flag_ids": _level_ids(out, ("plate",), P)}
    if ctx.legacy:
        wname = cw["well"].fillna("").astype(str).to_numpy(dtype=object)
        excl, fw = _flag_units_plates(ctx)
        vdose = ctx.vps["dose"].astype(str).to_numpy(dtype=object)
        failed = [np.flatnonzero((ctx.w_plate == p) & fw) for p in range(P)]
        comp.update({"n_drug_wells": np.array([int(np.sum((ctx.w_plate == p) & ~veh_w)) for p in range(P)],
                                              dtype=np.int64),
                     "doses": np.array([" / ".join(vdose[vp_plate == p]) for p in range(P)], dtype=object),
                     "unreliable": excl.astype(bool), "plate_factor": pf_max.astype(np.float64),
                     "dmso_wells": np.array([", ".join(wname[x]) for x in vw], dtype=object),
                     "n_dmso_wells": np.array([x.size for x in vw], dtype=np.int64),
                     "failed_wells": np.array([", ".join(wname[x]) for x in failed], dtype=object),
                     "n_failed_wells": np.array([x.size for x in failed], dtype=np.int64)})
    _write(ctx, "plates.parquet", _assemble(ctx, "plates.parquet", comp, (ctx.plates, ctx.core_plates)))
    # ---- plate_pairs (2.13)
    pp = ctx.plate_pairs.copy()
    pa_, pb_ = pp["plate_a"].to_numpy(np.int64), pp["plate_b"].to_numpy(np.int64)
    pp["flag_ids"] = _flag_units_plate_pairs(ctx, pa_, pb_)
    _write(ctx, "plate_pairs.parquet", _assemble(ctx, "plate_pairs.parquet", {k: pp[k].to_numpy() for k in pp}))
    # ---- wells (2.14)
    umi = np.full(N, np.nan)
    pu = _path(out, "well_umi")
    if os.path.exists(pu):
        u = _whole(out, "well_umi", np.float64)
        if u.shape != (N,):
            raise SystemExit(f"tables: {INPUTS['well_umi']} has shape {u.shape}, the keys give ({N},); rerun tensor")
        umi = u
    else:
        ctx.missing.append({"path": INPUTS["well_umi"], "columns_left_empty": ["wells.umi_total"]})
    slot = ctx.w_slot
    comp = {"slot": slot.astype(np.int16), "slot_row": np.where(slot >= 0, slot // 12, -1).astype(np.int8),
            "slot_col": np.where(slot >= 0, slot % 12, -1).astype(np.int8), "umi_total": umi,
            "flag_ids": _level_ids(out, ("well",), N)}
    srcs = [ctx.wells_k, cw]
    if ctx.legacy:
        p = _path(out, "legacy_wells_csv")
        wcsv = pd.read_csv(p) if os.path.exists(p) else None
        if wcsv is None or len(wcsv) != N:
            raise SystemExit(f"tables: {INPUTS['legacy_wells_csv']} is missing or has another row count than the "
                             "keys (written by the effects stage); rerun effects")
        srcs.append(wcsv.drop(columns=[c for c in wcsv.columns if c in ("dd", "vp", "sample", "plate", "slot",
                                                                         "well", "conc", "unit", "n_cells")]))
    _write(ctx, "wells.parquet", _assemble(ctx, "wells.parquet", comp, srcs))


# ----------------------------------------------------------------------------- phase F: info.json, README (2.18)
def _write_pairs(ctx):
    """well_pairs and dd_pairs (2.15, 2.16), written once phase D1 and the legacy record have read them; the frames
    are then released (not held through phase B, TABLES-R1), keeping what phases E and F read: the touching count per
    drug-dose and the neighbour record of info.json."""
    wp, dp = ctx.well_pairs, ctx.dd_pairs
    a_ = dp["dd"].to_numpy(np.int64)
    cheb = dp["cheb_min"].to_numpy(np.int64)
    touch = (cheb == 1) & ~dp["same_drug"].to_numpy(bool)
    ctx.n_touch = np.bincount(a_[touch], minlength=ctx.D)
    ctx.nb_info = {"n_well_pairs": int(len(wp)), "n_dd_pairs": int(len(dp)),
                   "n_dd_pairs_touching": int(np.sum(cheb == 1)),
                   "wells_without_slot": int(np.sum(ctx.w_slot < 0)),
                   "n_dd_pairs_by_cheb": {str(k): int(np.sum(cheb == k)) for k in sorted(set(cheb.tolist()))}}
    _write(ctx, "well_pairs.parquet", _assemble(ctx, "well_pairs.parquet", {k: wp[k].to_numpy() for k in wp}))
    _write(ctx, "dd_pairs.parquet", _assemble(ctx, "dd_pairs.parquet", {k: dp[k].to_numpy() for k in dp}))
    del ctx.well_pairs, ctx.dd_pairs, wp, dp


def phase_f(ctx, t0):
    a = ctx.acc
    D, G = ctx.D, ctx.G
    g = a.genes
    nw = ctx.core_dds["n_wells"].to_numpy(np.int64)
    n_dose = np.array([x.size for x in ctx.drug_dds], dtype=np.int64)
    info = {"dims": {"G": G, "D": D, "L": ctx.L, "N": ctx.N, "P": ctx.P, "DR": ctx.DR, "VP": ctx.VP},
            "rows": {k: int(v) for k, v in sorted(ctx.rows.items())}}
    info.update(common.stage_records("tables"))
    info["line_z_threshold"] = ctx.t
    info["calibration"] = ctx.cal
    info["counts"] = {"n_genes_with_up_call_dd": int(np.sum(g["n_dd_up"] > 0)),
                      "n_genes_with_down_call_dd": int(np.sum(g["n_dd_down"] > 0)),
                      "n_genes_with_up_call_dd_unscaled": int(np.sum(g["n_dd_up_unscaled"] > 0)),
                      "n_genes_with_down_call_dd_unscaled": int(np.sum(g["n_dd_down_unscaled"] > 0)),
                      "n_pairs_call_up": int(a.n_pairs_up), "n_pairs_call_down": int(a.n_pairs_down)}
    info["nan_counts"] = a.nan
    info["missing_inputs"] = ctx.missing
    info["neighbour"] = ctx.nb_info
    info["neighbour_flags"] = ctx.nb_tally
    info["flag_tallies"] = ctx.tallies
    hist = np.bincount(np.maximum(nw, 0))
    info["dose_and_plate"] = {"n_wells_hist": {str(k): int(v) for k, v in enumerate(hist) if v},
                              "drugs": int(ctx.DR), "drugs_with_3_or_more_doses": int(np.sum(n_dose >= 3)),
                              "drugs_doses_on_3_or_more_plates": int(np.sum(ctx.drug_npl >= 3)),
                              "drugs_with_doses_sharing_a_plate": int(np.sum(ctx.drug_share))}
    info["gmt"] = ctx.gmt_rec
    info.update({"chunk_genes_a": int(ctx.chunk_a), "chunk_genes_b": int(ctx.chunk_b),
                 "chunk_genes_c": int(ctx.chunk_c),
                 "chunk_dd_d": int(ctx.chunk_d), "minutes": round((time.time() - t0) / 60.0, 3),
                 "peak_rss_mb": common.peak_rss_mb()})
    if ctx.legacy:
        info["line_fold_min"] = STRONG_LFC
        info["line_z_expected_chance"] = ctx.cal.get("expected_chance")
    common.write_json(info, os.path.join(ctx.out, TB, "info.json"))
    tl.write_text_atomic(os.path.join(ctx.out, TB, "README.md"), schema.readme("tables"))
    return info


# ----------------------------------------------------------------------------- the stage (1.2)
def _remove_previous(out):
    root = os.path.join(out, TB)
    if not os.path.isdir(root):
        return
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            common.remove_file(os.path.join(dirpath, f))


def run_stage(out, opts) -> dict:
    """The tables stage: phases A, B0, C, D1, B, D2, E, F of 20-tables 1.3. Returns the stamp info."""
    t0 = time.time()
    _remove_previous(out)
    os.makedirs(os.path.join(out, TB), exist_ok=True)
    ctx = load_context(out, opts)
    ctx.legacy = True
    ctx.rows = {}
    ctx.nan_rec = {}                    # info.json nan_counts of every written file
    _labels(ctx)
    log(f"tables: {ctx.G:,} genes, {ctx.D:,} drug-doses, {ctx.L:,} lines, {ctx.N:,} wells")
    phase_a(ctx)
    phase_b0(ctx)
    phase_c(ctx)
    del ctx.s3                          # read by phase C only (B0 builds it); not held through D1 (TABLES-R1)
    phase_d1(ctx)
    if ctx.legacy:
        _legacy_dd(ctx)
    _write_pairs(ctx)                   # well_pairs, dd_pairs written; the frames are not held through B
    phase_b(ctx)
    phase_d2(ctx)
    phase_e(ctx)
    info = phase_f(ctx, t0)
    # the stamp's top-level minutes (a run fact, contract 2.5) holds the time; info.minutes would be a compared
    # statistic of the stamp (info.*), different in every run
    return {"dims": info["dims"], "rows": info["rows"]}


# ----------------------------------------------------------------------------- need (3.2)
def _k_o(dims, opts=None):
    out = getattr(opts, "out", None) if opts is not None else None
    if out:
        p = os.path.join(out, *INPUTS["keys_dds"].split("/"))
        if os.path.exists(p):
            try:
                d = pd.read_parquet(p, columns=["drug_rank"])
                return int(d["drug_rank"].value_counts().max()) - 1 if len(d) else 0
            except (OSError, ValueError, KeyError):
                pass
    return 2


def _n_kept(dims, opts=None):
    out = getattr(opts, "out", None) if opts is not None else None
    if out and all(os.path.exists(_path(out, k)) for k in ("z", "q_up", "q_down")):
        try:
            n = 0
            G = _shape(out, "z")[1]
            for g0 in range(0, G, 4096):
                g1 = min(G, g0 + 4096)
                z, qu, qd = (_cols(out, k, g0, g1) for k in ("z", "q_up", "q_down"))
                with np.errstate(invalid="ignore"):
                    n += int(np.sum((np.abs(z) >= KEEP_ABS_Z) | (qu < atlas_core.Q_CUT) | (qd < atlas_core.Q_CUT)))
            return n
        except (OSError, ValueError, SystemExit):
            pass
    return int(0.10 * int(dims.D) * int(dims.G))


def _gmt_members(dims, opts=None):
    out = getattr(opts, "out", None) if opts is not None else None
    if out and os.path.exists(_path(out, "core_dds")):
        try:
            d = pd.read_parquet(_path(out, "core_dds"), columns=["n_genes_up", "n_genes_down"])
            return int(d["n_genes_up"].sum() + d["n_genes_down"].sum())
        except (OSError, ValueError, KeyError):
            pass
    return int(0.05 * int(dims.D) * int(dims.G))


def need(dims, opts) -> common.Need:
    k_o = _k_o(dims, opts)
    G, D, L, N, P, DR, VP = (int(dims.G), int(dims.D), int(dims.L), int(dims.N), int(dims.P), int(dims.DR),
                             int(dims.VP))
    n_kept, members = _n_kept(dims, opts), _gmt_members(dims, opts)
    phases = {name: _holds(name, dims, k_o, n_kept / max(G, 1), members) for name in ("A", "B0", "C", "D1", "B", "E")}
    peak = max(phases, key=lambda k: sum(phases[k].values()))
    disk = {f"{TB}/gene_dd.parquet": D * G * GENE_DD_BYTES_PER_ROW,
            f"{TB}/line_effects.parquet": G * L * LE_BYTES_PER_ROW,
            f"{TB}/drug_line_top.parquet": G * 2 * TOP_CELLS * DLT_BYTES_PER_ROW,
            f"{TB}/drug_effects.parquet": n_kept * LEGACY_DE_BYTES_PER_ROW,
            f"{TB}/drugdose_signatures.gmt": members * 12,
            f"{TB}/drugdose_signatures_unscaled.gmt": members * 12,
            f"{TB}/genes.parquet": G * 240, f"{TB}/drugdoses.parquet": D * 1500, f"{TB}/drugs.parquet": DR * 400,
            f"{TB}/lines.parquet": L * 400, f"{TB}/plates.parquet": P * 2000,
            f"{TB}/plate_dose_groups.parquet": VP * 100,
            f"{TB}/plate_pairs.parquet": P * P * 40, f"{TB}/wells.parquet": N * 240,
            f"{TB}/well_pairs.parquet": N * min(max(N - 1, 0), 95) * 2,
            f"{TB}/dd_pairs.parquet": N * min(max(N - 1, 0), 95) * 4,
            f"{TB}/drug_dose_pairs.parquet": D * max(k_o, 1) * 40, f"{TB}/drug_line_response.parquet": D * L * 70,
            f"{TB}/gmt_sets.parquet": 2 * D * 40, f"{TB}/info.json": 200_000, f"{TB}/README.md": 100_000,
            f"{TB}/gene_dd_parts.json": 100_000, f"{TB}/line_effects_parts.json": 100_000,
            f"{TB}/drug_line_top_parts.json": 100_000, f"{TB}/drug_effects_parts.json": 100_000}
    fl = tl.flag_disk_bytes("tables", dims)
    disk.update(fl)
    # drug_line_top's rows depend on the data (at most TOP_CELLS cells per token and direction): its formula is an
    # upper bound (3.2), declared as such (contract 3.1.5 disk_bound), as are the flag records (every flag file but
    # the dense .npy masks), sized one row per position: they hold the set positions only
    bound = {k: v for k, v in disk.items()
             if k == f"{TB}/drug_line_top.parquet" or (k in fl and not k.endswith(".npy"))}
    return common.Need(stage="tables", mem_holds=phases[peak], disk_bytes=disk, tmp_bytes={}, disk_bound=bound,
                       notes=[f"peak phase {peak}", "legacy drug_effects.parquet counted while legacy units exist"])
