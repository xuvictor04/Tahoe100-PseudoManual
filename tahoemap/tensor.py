"""tensor - stage tensor: the per-line layer of the effects. For every gene token column, well and line the residual
R (log CPM minus the line's plate base, minus the profile's composition shift, minus the well's position effect) and
its twin R_W0 (without the position effect); per drug-dose and line the means over the used wells (DDL_lfc, the twins
DDL_lfc_W0 and DDL_lfc_raw) and the pooled z over the wells (DDL_z, DDL_z_unscaled) with each line's own centre and
scale; the raw layer of counts per well. Computed in gene-column chunks from the build's counts and the effects
outputs; no temporary R (10-core section 4). The stage checks itself: the median over lines of R_W0 equals the saved
W1 (and of the uncorrected residual the saved W1_raw), and W1 minus the position effect equals W2.
"""

import math
import os

import numpy as np
import pandas as pd

from . import atlas_core as A
from . import common, flags, keys
from . import tlib as tl
from .common import log

CONTRACT = "2.0.0"
VERSION = 3
CHECK_TOL = 1e-4                   # largest |difference| the self-checks accept
F16_MAX = 65504.0                  # largest finite float16

# deprecated names: e1e107c values served to legacy importers until they convert (10-core 7.2)
AMB_FRAC = 0.25
E_MIN = 2.0
DEPRECATED = {"AMB_FRAC": "explorer-export", "measured_mask": "explorer-export", "E_MIN": "vault"}

TD = "tensor"
FX = A.FX
DDL = ("DDL_lfc", "DDL_lfc_W0", "DDL_lfc_raw", "DDL_z", "DDL_z_unscaled")


class TensorCheck(ValueError):
    """A recomputed value differs from the saved effects output (the stage stops)."""


def measured_mask(expr_mask, line_cpm, pooled_cpm):
    """e1e107c rule for legacy importers: expr_mask and line_cpm >= AMB_FRAC x pooled_cpm."""
    lc = np.asarray(line_cpm, dtype=np.float64)
    pc = np.asarray(pooled_cpm, dtype=np.float64)
    return np.asarray(expr_mask, dtype=bool) & (lc >= AMB_FRAC * pc[None, :])


def _p(out, rel):
    return os.path.join(out, *rel.split("/"))


def _load(out):
    import types
    ctx = types.SimpleNamespace(out=out, atl=os.path.join(out, "atlas"), pb=os.path.join(out, "atlas", "pseudobulk"))
    gk = keys.read(out, "gene", ["col", "token_id"])
    ctx.token_of = gk["token_id"].to_numpy(np.int64)
    ctx.G = len(gk)
    prof = keys.read(out, "profile")
    wells = pd.read_parquet(_p(out, f"{FX}/wells.parquet"))
    comp = pd.read_parquet(_p(out, f"{FX}/composition_shift.parquet"),
                           columns=["profile", "total_counts", "shift_log2", "n_cells"])
    ctx.N, ctx.NP = len(wells), len(prof)
    ctx.L = len(keys.read(out, "line", ["line"]))
    ctx.D = len(keys.read(out, "dd", ["dd"]))
    ctx.P = len(keys.read(out, "plate", ["plate"]))
    ctx.pw = prof["w"].to_numpy(np.int64)
    ctx.pl = prof["line"].to_numpy(np.int64)
    ctx.tot = comp["total_counts"].to_numpy(np.float64)
    ctx.nc = comp["n_cells"].to_numpy(np.int64)
    ctx.shift = comp["shift_log2"].to_numpy(np.float32)
    ctx.plate = wells["plate"].to_numpy(np.int64)
    ctx.veh = wells["is_vehicle"].to_numpy(bool)
    ctx.vp = wells["vp"].to_numpy(np.int64)
    dd = wells["dd"].to_numpy(np.int64)
    u = wells["used_in_dd"].to_numpy(bool)
    ctx.used = [np.flatnonzero((dd == d) & u) for d in range(ctx.D)]
    gidx = common.read_json(os.path.join(ctx.pb, "group_index.json")) or {}
    pr = A._read_csvs(ctx.pb, len(gidx), "_profiles.csv", {"sample": str, "cell_line_id": str})
    lk = keys.read(out, "line", ["line", "cell_line_id"])
    li = pd.Index(lk["cell_line_id"].astype(str)).get_indexer(pr["cell_line_id"].astype(str))
    wi = pd.Index(wells["sample"].astype(str)).get_indexer(pr["sample"].astype(str))
    pkey = pd.Index(pd.Series(list(zip(ctx.pw, ctx.pl)), dtype=object))
    ctx.Pn = types.SimpleNamespace(part_local=pkey.get_indexer(pd.Series(list(zip(wi, li)), dtype=object)).astype(
        np.int64), gids=pr["gid"].to_numpy(np.int64), rows=pr["row"].to_numpy(np.int64))
    ctx.ranges = []
    for p in range(ctx.P):
        w0 = int(np.searchsorted(ctx.plate, p, side="left"))
        w1 = int(np.searchsorted(ctx.plate, p, side="right"))
        ctx.ranges.append((w0, w1, int(np.searchsorted(ctx.pw, w0)), int(np.searchsorted(ctx.pw, w1))))
    ctx.bi = common.read_json(os.path.join(ctx.atl, "build_info.json")) or {}
    return ctx


def _max_diff(a, b, name, cols):
    """(max |a - b| over pairs finite in both); stops naming the column (gene key order, `cols` maps the block's
    columns) of the first finiteness difference or of the largest difference above CHECK_TOL."""
    fa, fb = np.isfinite(a), np.isfinite(b)
    neq = fa != fb
    if neq.any():
        col = int(cols[int(np.argwhere(neq)[0][-1])])
        raise TensorCheck(f"tensor: {name} differs in which values are finite at column {col} (the effects outputs "
                          "and this recomputation disagree; run effects again)")
    both = fa & fb
    d = float(np.max(np.abs(a[both].astype(np.float64) - b[both]))) if both.any() else 0.0
    if d > CHECK_TOL:
        diff = np.where(both, np.abs(a.astype(np.float64) - b), 0.0)
        col = int(cols[int(np.argwhere(diff == diff.max())[0][-1])])
        raise TensorCheck(f"tensor: {name} differs from the recomputation by {d:.3g} at column {col} (tolerance "
                          f"{CHECK_TOL:g}; run effects again)")
    return d


def _cols_at(path, cols):
    """Columns `cols` (any order) of a 2-D array file, every row, float32 (plain reads)."""
    shape = tl.npy_layout(path)[0]
    order = np.argsort(cols, kind="stable")
    got = tl.read_npy_rows(path, np.arange(shape[0]), np.asarray(cols)[order])
    res = np.empty_like(got)
    res[:, order] = got
    return res


def well_counts_pass(ctx, wr):
    """tensor/well_counts.npy: per plate and line the profiles' counts of every token (whole rows, read once), summed
    per well, written as the plate's rows in gene-key column order."""
    for p, (w0, w1, q0, q1) in enumerate(ctx.ranges):
        if w1 <= w0:
            continue
        wc = np.zeros((w1 - w0, ctx.G), dtype=np.float64)
        for li in np.unique(ctx.pl[q0:q1]):
            pidx = q0 + np.flatnonzero(ctx.pl[q0:q1] == li)
            cnt = A.read_profiles(ctx, pidx)
            np.add.at(wc, ctx.pw[pidx] - w0, cnt.astype(np.float64))
            del cnt
        if wc.size and float(np.max(wc)) > np.iinfo(np.int32).max:
            raise SystemExit("tensor: a well's summed count is above the int32 range of well_counts.npy")
        wr.put(f"{TD}/well_counts.npy", slice(w0, w1), np.rint(wc[:, ctx.token_of]).astype(np.int32))
        del wc


def _clip16(arr, dtype):
    """(stored array, clipped positions) for the tensor dtype: float16 values beyond the range become +-F16_MAX."""
    if np.dtype(dtype) != np.float16:
        return arr.astype(np.float32), None
    a = np.asarray(arr, dtype=np.float32)
    big = np.isfinite(a) & (np.abs(a) > F16_MAX)
    if big.any():
        idx = np.nonzero(big)
        vals = a[idx].astype(np.float64)
        a = np.where(big, np.sign(a) * F16_MAX, a)
        return a.astype(np.float16), (idx, vals)
    return a.astype(np.float16), None


def run_stage(out, opts) -> dict:
    """The tensor stage (10-core 4.2): per column chunk and plate the per-line residuals, the self-checks, line centre
    and scale, the drug-dose pooling and the raw layer; then the flags and the legacy units."""
    ctx = _load(out)
    G, N, L, D = ctx.G, ctx.N, ctx.L, ctx.D
    td = os.path.join(out, TD)
    os.makedirs(td, exist_ok=True)
    dtype = np.float16 if str(getattr(opts, "tensor_dtype", "float32")) == "float16" else np.float32
    keep = not bool(getattr(opts, "no_well_tensor", False))
    mem = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())
    cb = tl.COL_BLOCK
    Wp = max(1, max(r[1] - r[0] for r in ctx.ranges))
    n_blocks = math.ceil(G / cb)
    k = common.chunk_size(mem, N * L * cb * 24 + D * L * cb * 20 + Wp * L * cb * 16, n_blocks,
                          fixed_gb=0.16 + 2 * tl.ROW_READ_BYTES / 1e9)
    chunks = tl.token_chunks(ctx.token_of, k * cb)
    log(f"Tensor: {G:,} tokens x {N:,} wells x {L} lines ({D:,} drug-doses), {len(chunks)} column chunks; dtype "
        f"{np.dtype(dtype).name}" + ("" if keep else "; no per-well tensor (--no-well-tensor)"))
    ref = np.flatnonzero(~ctx.veh)
    wr = A.Writer(out)
    if keep:
        wr.start(f"{TD}/R.npy", (G, N, L), dtype)
        wr.start(f"{TD}/R_W0.npy", (G, N, L), dtype)
    for name in DDL:
        wr.start(f"{TD}/{name}.npy", (G, D, L), dtype)
    wr.start(f"{TD}/well_counts.npy", (N, G), np.int32)     # exact: values <= 2**24 x L (build limit)
    lc_all = np.full((L, G), np.nan, dtype=np.float32)
    ls_all = np.full((L, G), np.nan, dtype=np.float32)
    src_all = np.full((L, G), 2, dtype=np.int8)
    chk = {"W1": 0.0, "W1_raw": 0.0, "W2": 0.0}
    clipped = {"r": [], "ddl": []}
    fx = lambda rel: _p(out, f"{FX}/{rel}")  # noqa: E731
    try:
        well_counts_pass(ctx, wr)
        for cols, toks in chunks:
            k_ = cols.size
            R0 = np.full((N, L, k_), np.nan, dtype=np.float32)
            Rr = np.full((N, L, k_), np.nan, dtype=np.float32)
            for p, (w0, w1, q0, q1) in enumerate(ctx.ranges):
                pidx = np.arange(q0, q1)
                if not pidx.size:
                    continue
                cnt = A.read_profiles(ctx, pidx, toks)
                Y = A.log_cpm(cnt, ctx.tot[pidx])
                base = A._rows(fx("plate_base.npy"), p)[:, cols]
                r1 = Y - base[ctx.pl[pidx]]
                Rr[ctx.pw[pidx], ctx.pl[pidx]] = r1
                R0[ctx.pw[pidx], ctx.pl[pidx]] = r1 - ctx.shift[pidx][:, None]
                del cnt, Y, r1
            eff = _cols_at(fx("position_effect.npy"), cols)
            w1s = _cols_at(fx("W1.npy"), cols)
            chk["W1"] = max(chk["W1"], _max_diff(A.nanmedian_ax(R0, 1), w1s, "W1", cols))
            chk["W1_raw"] = max(chk["W1_raw"], _max_diff(A.nanmedian_ax(Rr, 1), _cols_at(fx("W1_raw.npy"), cols),
                                                         "W1_raw", cols))
            chk["W2"] = max(chk["W2"], _max_diff(w1s - eff, _cols_at(fx("W2.npy"), cols), "W2", cols))
            del w1s
            R = R0 - eff[:, None, :]
            flat = R.reshape(N, L * k_)
            c_, s_, src_ = tl.robust_center_scale(flat, ref)
            lc = c_.reshape(L, k_)
            ls = s_.reshape(L, k_)
            lc_all[:, cols], ls_all[:, cols], src_all[:, cols] = lc, ls, src_.reshape(L, k_)
            FG = _cols_at(fx("plate_scale_gene.npy"), cols)
            with A.quiet_block():
                Zu = ((R - lc[None]) / ls[None]).astype(np.float32)
                Z = (Zu / FG[ctx.vp][:, None, :]).astype(np.float32)
            pooled = {"DDL_lfc": A._pool_mean(R.reshape(N, -1), ctx.used),
                      "DDL_lfc_W0": A._pool_mean(R0.reshape(N, -1), ctx.used),
                      "DDL_lfc_raw": A._pool_mean(Rr.reshape(N, -1), ctx.used),
                      "DDL_z": A._pool_z(Z.reshape(N, -1), ctx.used),
                      "DDL_z_unscaled": A._pool_z(Zu.reshape(N, -1), ctx.used)}
            del Z, Zu
            for ai, name in enumerate(DDL):
                blk = pooled[name].reshape(D, L, k_).transpose(2, 0, 1)
                st, cl = _clip16(blk, dtype)
                if cl is not None:
                    clipped["ddl"].append((ai, (cols[cl[0][0]], cl[0][1], cl[0][2]), cl[1]))
                wr.put(f"{TD}/{name}.npy", cols, st)
            if keep:
                for ai, (name, arr) in enumerate((("R", R), ("R_W0", R0))):
                    st, cl = _clip16(arr.transpose(2, 0, 1), dtype)
                    if cl is not None:
                        clipped["r"].append((ai, (cols[cl[0][0]], cl[0][1], cl[0][2]), cl[1]))
                    wr.put(f"{TD}/{name}.npy", cols, st)
            del R, R0, Rr, pooled
        for name in (("R", "R_W0") if keep else ()) + DDL + ("well_counts",):
            wr.finish(f"{TD}/{name}.npy")
    except BaseException:
        wr.abort()
        raise
    nc_wl = np.zeros((N, L), dtype=np.int32)
    nc_wl[ctx.pw, ctx.pl] = ctx.nc
    umi_wl = np.zeros((N, L), dtype=np.float64)
    umi_wl[ctx.pw, ctx.pl] = ctx.tot
    wr.whole(f"{TD}/line_center.npy", lc_all)
    wr.whole(f"{TD}/line_scale.npy", ls_all)
    wr.whole(f"{TD}/line_scale_source.npy", src_all)
    wr.whole(f"{TD}/well_umi.npy", np.bincount(ctx.pw, weights=ctx.tot, minlength=N).astype(np.float64))
    wr.whole(f"{TD}/well_line_cells.npy", nc_wl)
    wr.whole(f"{TD}/well_line_umi.npy", umi_wl)
    pb = np.load(_p(out, f"{FX}/plate_base.npy"))
    common.write_array(pb, out, f"{TD}/plate_base.npy")
    del pb
    ctx.clipped = clipped
    ctx.dtype = np.dtype(dtype).name
    flag_line_genes(out, ctx)
    rec = flag_profiles(out, ctx, umi_wl)
    flag_clipped(out, ctx)
    tallies = write_flag_units(out, ctx)
    n_clip = {"ddl": int(sum(len(v) for _, _, v in clipped["ddl"])), "r": int(sum(len(v) for _, _, v in clipped["r"]))}
    info = {"dtype": ctx.dtype, "keep_well": keep, "check_W1_max_diff": chk["W1"],
            "check_W1_raw_max_diff": chk["W1_raw"], "check_W2_max_diff": chk["W2"], "n_clipped": n_clip,
            "nonfinite": wr.report(TD),
            "build": {"partial": bool(ctx.bi.get("partial", False)), "n_files": int(ctx.bi.get("n_files", 0) or 0),
                      "n_files_expected": int(ctx.bi.get("n_files_expected", 0) or 0),
                      "limit_files": int(ctx.bi.get("limit_files", 0) or 0),
                      "file_list_source": str(ctx.bi.get("file_list_source", "")),
                      "n_files_missing": int(ctx.bi.get("n_files_missing", 0) or 0)},
            "scale_source_counts": {str(k_): int(np.sum(src_all == k_)) for k_ in (0, 1, 2)}}
    info.update(rec)
    info.update(tallies)
    info.update(common.stage_records("tensor"))
    common.write_json(info, os.path.join(td, "info.json"))
    from . import schema
    tl.write_text_atomic(os.path.join(td, "README.md"), schema.readme("tensor"))
    log(f"  checks: W1 {chk['W1']:.2e}, W1_raw {chk['W1_raw']:.2e}, W2 {chk['W2']:.2e} (max |difference|)")
    return {"dtype": ctx.dtype, "keep_well": keep, "check_W1_max_diff": chk["W1"],
            "check_W1_raw_max_diff": chk["W1_raw"], "check_W2_max_diff": chk["W2"], "n_clipped": n_clip}


# ----------------------------------------------------------------------------- flags (10-core 4.2 step 8)
def flag_line_genes(out, ctx):
    lc = np.load(_p(out, f"{FX}/line_cpm.npy"))
    pooled = pd.read_parquet(_p(out, f"{FX}/genes.parquet"), columns=["pooled_cpm"])["pooled_cpm"].to_numpy()
    frac = flags.threshold("line_cpm_lt_frac_pooled_cpm", "frac")
    with A.quiet_block():
        m = lc < frac * pooled[None, :].astype(np.float64)
    flags.write(out, "line_cpm_lt_frac_pooled_cpm", m)


def flag_profiles(out, ctx, umi_wl):
    """Returns the legacy info keys of the thresholds in effect (min_cells, e_min, amb_frac)."""
    lc = np.load(_p(out, f"{FX}/line_cpm.npy")).astype(np.float64)
    emin = flags.threshold("profile_expected_count_lt_expected_min", "expected_min")
    umi = umi_wl[ctx.pw, ctx.pl].astype(np.float64)
    with A.quiet_block():
        cut = np.where(umi > 0, emin * 1e6 / umi, np.inf)
    srt = np.sort(np.where(np.isfinite(lc), lc, np.inf), axis=1)
    nb = np.zeros(ctx.NP, dtype=np.int32)
    for li in range(ctx.L):
        m = ctx.pl == li
        nb[m] = np.searchsorted(srt[li], cut[m], side="left")
    flags.write(out, "profile_expected_count_lt_expected_min", nb > 0, {"umi": umi, "cpm_cut": cut,
                                                                         "n_tokens_below": nb})
    return {"min_cells": flags.threshold("profile_cells_lt_min_cells", "min_cells"), "e_min": emin,
            "amb_frac": flags.threshold("line_cpm_lt_frac_pooled_cpm", "frac"),
            "n_low_count_values": int(nb.sum())}


def flag_clipped(out, ctx):
    """The float16 clipping flags (C4.4 storage by level size). A dense level gets its mask; with float32 (or no value
    beyond the range) the mask and its fields are zero-stride all-unset views, so the only full-size array is the copy
    flags.write saves (one byte per position, counted in need())."""
    shapes = {"ddl_value_clipped_float16": (ctx.G, ctx.D, ctx.L), "r_value_clipped_float16": (ctx.G, ctx.N, ctx.L)}
    for fid, key in (("ddl_value_clipped_float16", "ddl"), ("r_value_clipped_float16", "r")):
        items = ctx.clipped[key]
        shape = shapes[fid]
        if flags.is_dense(fid, out):
            if items:
                comp = np.zeros(shape, dtype=bool)
                code = np.zeros(shape, dtype=np.int8)
                val = np.full(shape, np.nan, dtype=np.float32)     # the values before the cast are float32: exact
                for ai, idx, v in reversed(items):
                    comp[idx] = True
                    code[idx] = ai
                    val[idx] = v
            else:
                comp = np.broadcast_to(np.False_, shape)
                code = np.broadcast_to(np.int8(0), shape)
                val = np.broadcast_to(np.float32(np.nan), shape)
            flags.write(out, fid, comp, {"array": code, "value": val})
            del comp, code, val
            continue
        if items:
            idx = tuple(np.concatenate([it[1][a] for it in items]).astype(np.int64) for a in range(3))
            codes = np.concatenate([np.full(len(it[2]), it[0], dtype=np.int8) for it in items])
            vals = np.concatenate([it[2] for it in items])
            order = np.lexsort((idx[2], idx[1], idx[0]))
            idx = tuple(a[order] for a in idx)
            key3 = np.stack(idx, axis=1)
            first = np.r_[True, np.any(key3[1:] != key3[:-1], axis=1)]
            idx = tuple(a[first] for a in idx)
            codes, vals = codes[order][first], vals[order][first]
        else:
            idx = tuple(np.zeros(0, dtype=np.int64) for _ in range(3))
            codes, vals = np.zeros(0, dtype=np.int8), np.zeros(0)
        flags.write(out, fid, np.ones(idx[0].size, dtype=bool), {"array": codes, "value": vals}, evaluated=idx)


def write_flag_units(out, ctx):
    """Legacy units derived from flags: tensor/line_measured.npy and the tallies of info.json."""
    a = flags.read_mask(out, "line_cpm_lt_frac_median_line")
    b = flags.read_mask(out, "line_cpm_lt_frac_pooled_cpm")
    z = flags.read_mask(out, "line_no_reads")
    common.write_array(~(a | b | z), out, f"{TD}/line_measured.npy")
    return {"n_ambient_line_gene_pairs": int((~a & b).sum())}


def need_steps(dims, opts) -> dict:
    """Bytes held by each step of the stage beyond the tables (need() takes the largest): `chunk` = one column chunk
    at the smallest chunk (R, R_W0, R_raw, Z, Z_unscaled of a block, the dd pools, one plate's counts and Y, two read
    buffers); `wells` = the well-count pass (one plate's wells x every token: float64 sums, float32 counts, int32
    copy); `flag` = the flag step (the copy flags.write saves of the larger dense clipping mask, and with float16 the
    computed mask, code and float32 value arrays; the line x gene copies of the line flags)."""
    G, N, L, D, P = int(dims.G), int(dims.N), int(dims.L), int(dims.D), int(dims.P)
    Wp = math.ceil(N / max(P, 1))
    cb = tl.COL_BLOCK
    f16 = str(getattr(opts, "tensor_dtype", "float32")) == "float16"
    clip = [n for n in (G * N * L, G * D * L) if n <= flags.storage_dense_max()]
    return {"chunk": N * L * cb * 24 + D * L * cb * 20 + Wp * L * cb * 16 + 2 * tl.ROW_READ_BYTES,
            "wells": Wp * G * 16,
            "flag": ((max(clip) * (7 if f16 else 1)) if clip else 0) + L * G * 25}


def need(dims, opts) -> common.Need:
    """Memory and disk of tensor at dims (10-core 4.4). The peak is the largest of three steps (they do not overlap):
    a column chunk at the smallest chunk, the well-count pass (one plate's wells x every token) and the flag step
    (the dense float16-clipping mask that flags.write saves, with the mask, code and value arrays a float16 run builds
    when a value is clipped; the line x gene copies of the line flags). Disk: every file the stage writes, the flag
    files from the registry (tlib.flag_disk_bytes)."""
    G, N, L, D, P, NP = int(dims.G), int(dims.N), int(dims.L), int(dims.D), int(dims.P), int(dims.NP)
    f16 = str(getattr(opts, "tensor_dtype", "float32")) == "float16"
    f = 2 if f16 else 4
    keep = not bool(getattr(opts, "no_well_tensor", False))
    hdr = tl.NPY_HEADER
    dense_max = flags.storage_dense_max()
    clip = [n for n in (G * N * L, G * D * L) if n <= dense_max]
    st = need_steps(dims, opts)
    chunk, wells, flag = st["chunk"] / 1e9, st["wells"] / 1e9, st["flag"] / 1e9
    holds = {"modules imported (numpy, pandas, pyarrow)": 0.150, "tables": 0.010 + NP * 40 / 1e9,
             "line centre, scale and source (line x gene)": L * G * 9 / 1e9,
             "largest step: column chunk (R, R_W0, R_raw, Z, Z_unscaled of a block; dd pools; one plate's counts and "
             "Y; read buffers), well-count pass (one plate's wells x every token) or flag step (dense clipping mask "
             "copy; with float16 also mask, code and value arrays; line x gene copies)": max(chunk, wells, flag)}
    disk = {}
    if keep:
        disk[f"{TD}/R.npy"] = G * N * L * f + hdr
        disk[f"{TD}/R_W0.npy"] = G * N * L * f + hdr
    for n in DDL:
        disk[f"{TD}/{n}.npy"] = G * D * L * f + hdr
    disk[f"{TD}/well_counts.npy"] = N * G * 4 + hdr
    disk[f"{TD}/plate_base.npy"] = P * L * G * 4 + hdr
    disk[f"{TD}/line_center.npy"] = L * G * 4 + hdr
    disk[f"{TD}/line_scale.npy"] = L * G * 4 + hdr
    disk[f"{TD}/line_scale_source.npy"] = L * G + hdr
    disk[f"{TD}/line_measured.npy"] = L * G + hdr
    disk[f"{TD}/well_umi.npy"] = N * 8 + hdr
    disk[f"{TD}/well_line_cells.npy"] = N * L * 4 + hdr
    disk[f"{TD}/well_line_umi.npy"] = N * L * 8 + hdr
    disk[f"{TD}/info.json"] = 4_000
    disk[f"{TD}/README.md"] = 12_000
    disk.update(tl.flag_disk_bytes("tensor", dims))
    notes = ["R and R_W0 34 GB (float32) unless --no-well-tensor; DDL 71 GB float32 (35.5 GB float16)",
             f"dense float16-clipping masks at these dims: {len(clip)} of 2 (levels of at most {dense_max:,} "
             "positions are stored dense, C4.4)"]
    return common.Need(stage="tensor", mem_holds=holds, disk_bytes=disk, tmp_bytes={}, notes=notes)
