"""atlas_core - stage effects: from the build's counts per (well, line) profile to the corrected effect of every well
and drug-dose on every gene token and line.

Steps (10-core section 3): pass 1 streams every profile once (token digests, profile fingerprints, line sums) and
writes the key tables; pass 2a computes, per (plate, line), the log CPM, the plate base (median over the plate's
non-vehicle wells), the composition shift of each profile and the vehicle offset; pass 2b gives the well effects W1
(median over lines) per (plate, column chunk); three column-chunk sweeps give the position effect, the plate factors and
the z values; the drug-dose values pool the used wells; pass 3 fits one slope per (well, line). Every token column is
written (no expression cut), every line, every well and every drug-dose row (the vehicle rows included); flags mark
values, they never remove one. Numbers depend on counts and design only (identities of drug, dose, plate, line and
slot); labels order nothing (key tables, contract 3.3).
"""

import contextlib
import math
import os
import re
import types
import warnings

import numpy as np
import pandas as pd

from . import common, flags, keys
from . import tlib as tl
from .common import log

CONTRACT = "2.0.0"
VERSION = 4
EFFECTS_VERSION = VERSION          # deprecated name (cli imports it until the contract's final request)

# method parameters (registered as Params in schema_parts/core.py; info.json["parameters"])
COMP_POOLED_MIN_CPM = 2.0          # composition genes: pooled CPM at least this
COMP_MIN_CPM = 10.0                # ... the line's CPM at least this
COMP_LINE_FRAC = 0.25              # ... and at least this fraction of the median line's CPM
COMP_MIN_GENES = 200               # composition genes needed (per line and per profile), else shift 0
MIN_SLOT_WELLS = 3                 # position donors needed (per well, and per column with values)
POS_DONOR_Z = 3.0                  # pass-2 donors: |pass-1 z| below this for the column
PLATE_SCALE_MIN_WELLS = 20         # plate-dose groups with fewer non-vehicle wells join their plate's largest
PLATE_SCALE_BAND = 1.3             # a column's own ratio / this widens its factor beyond the group's
PSEUDO_COUNT = 0.5                 # log CPM: counts + this
LIB_PSEUDO = 1.0                   # log CPM: library size + this
ABUND_VAR_FLOOR = 0.25             # abundance z: well variance at least (this x scale)^2
REPLICATE_TOP = 500                # replicate agreement: top tokens by |DD_z|
REPLICATE_MIN_N = 10               # ... values finite in both wells needed for a pair's r
Q_CUT = 0.10                       # calls: BH q below this
LFC_MIN = math.log2(1.2)           # calls: |DD_lfc| at least this

# deprecated names: e1e107c values served to legacy importers until they convert (10-core 7.2)
MIN_LINES = 5
MIN_SIG_BETA = 20
PLATE_SCALE_FLAG = 1.2
NOISE_RNA_RE = re.compile(
    r"^(7SK|RN7SK|RNU|SNOR|SCARNA|MT-|MTND|MTCO|MTATP|MTCY|RP[LS]\d+[A-Z]*P\d|H1-\d|H[2-4]C\d|H2[AB]C\d|ENSG)")
DEPRECATED = {"EFFECTS_VERSION": "contract", "cmd_effects": "contract", "MIN_LINES": "explorer-export",
              "MIN_SIG_BETA": "explorer-export", "PLATE_SCALE_FLAG": "explorer-export", "NOISE_RNA_RE": "lookups",
              "gene_flags": "tables"}

FX = "atlas/effects"
XV = "atlas/effects/exclude_plates"
SHOW = 20


class TotalMismatch(ValueError):
    """A profile's summed counts differ from the total_counts its group file states."""


@contextlib.contextmanager
def quiet_block():
    """All-NaN and division warnings off inside the block only (warnings.catch_warnings and np.errstate)."""
    with warnings.catch_warnings(), np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        yield


def log_cpm(c, tot):
    """Y = log2((c + PSEUDO_COUNT) / (tot + LIB_PSEUDO) * 1e6) in float64, stored float32 (one arithmetic for effects,
    tensor and token_set_effects)."""
    c = np.asarray(c, dtype=np.float64)
    tot = np.asarray(tot, dtype=np.float64)
    return np.log2((c + PSEUDO_COUNT) / (tot.reshape(-1, *([1] * (c.ndim - 1))) + LIB_PSEUDO) * 1e6).astype(np.float32)


def nanmedian_ax(V, axis):
    with quiet_block():
        return np.nanmedian(V, axis=axis)


def nanmean_ax(V, axis=0):
    with quiet_block():
        return np.nanmean(V, axis=axis)


def nonfinite_counts(arr, acc=None):
    """{"nan", "posinf", "neginf", "size"} of an array (added into acc when given)."""
    a = np.asarray(arr)
    acc = acc if acc is not None else {"nan": 0, "posinf": 0, "neginf": 0, "size": 0}
    if a.dtype.kind == "f":
        acc["nan"] += int(np.count_nonzero(np.isnan(a)))
        acc["posinf"] += int(np.count_nonzero(a == np.inf))
        acc["neginf"] += int(np.count_nonzero(a == -np.inf))
    acc["size"] += int(a.size)
    return acc


class Writer:
    """Block writers of one stage run with their non-finite counts (info.json["nonfinite"], 10-core 1.7)."""

    def __init__(self, out):
        self.out = out
        self.open = {}
        self.counts = {}

    def start(self, rel, shape, dtype):
        cm = common.open_array(self.out, rel, shape, dtype, blocks=True)
        w = cm.__enter__()
        self.open[rel] = (cm, w)
        self.counts[rel] = {"nan": 0, "posinf": 0, "neginf": 0, "size": 0}
        return w

    def put(self, rel, index, block):
        cm, w = self.open[rel]
        w[index] = block
        nonfinite_counts(block, self.counts[rel])

    def finish(self, rel):
        cm, w = self.open.pop(rel)
        cm.__exit__(None, None, None)

    def abort(self):
        for rel in list(self.open):
            cm, _ = self.open.pop(rel)
            try:
                cm.__exit__(RuntimeError, RuntimeError("stopped"), None)
            except RuntimeError:
                pass

    def whole(self, rel, arr):
        common.write_array(arr, self.out, rel)
        self.counts[rel] = nonfinite_counts(arr)

    def report(self, folder):
        """info.json["nonfinite"]: {array name (path below folder, without .npy): counts}, sorted."""
        res = {}
        for rel, c in self.counts.items():
            k = rel[len(folder) + 1:] if rel.startswith(folder + "/") else rel
            res[k[:-4] if k.endswith(".npy") else k] = dict(c)
        return dict(sorted(res.items()))


def _read_csvs(pb, n_groups, suffix, dtypes):
    frames = []
    for gid in range(n_groups):
        t = pd.read_csv(os.path.join(pb, f"group{gid:03d}{suffix}"), dtype=dtypes, keep_default_na=False)
        t["gid"] = gid
        frames.append(t)
    return pd.concat(frames, ignore_index=True)


def read_parts(pb, parts, gids, rows, local, n_out, width, toks=None):
    """Counts of n_out profiles from their group-file rows: parts (index array into gids/rows/local) are read group by
    group (rows ascending) and summed into the output row `local` (split profiles). toks: token columns (None:
    every token). float32."""
    out = np.zeros((n_out, width), dtype=np.float32)
    parts = np.asarray(parts, dtype=np.int64)
    for gid in np.unique(gids[parts]):
        sel = parts[gids[parts] == gid]
        order = np.argsort(rows[sel], kind="stable")
        sel = sel[order]
        tl.read_npy_rows(os.path.join(pb, f"group{int(gid):03d}.npy"), rows[sel], toks, into=out, at=local[sel])
    return out


# ----------------------------------------------------------------------------- pass 1 (10-core 3.2)
SM_NUM = ("n_cells", "conc_source", "n_conc_pairs", "mean_gene_count", "mean_tscp_count", "mean_pcnt_mito", "slot",
          "slot_purity", "slot_top_n", "slot_second_n")


def read_sample_map(atl):
    sm = pd.read_csv(os.path.join(atl, "sample_map.csv"), keep_default_na=False,
                     na_values={c: [""] for c in SM_NUM},
                     dtype={"sample": str, "plate": str, "drug": str, "unit": str, "conc_pairs": str, "well": str})
    sm["slot_top_tied"] = sm["slot_top_tied"].astype(str).str.lower().isin(["true", "1"])
    return sm


def _gene_labels(gm, G):
    """symbol and ensembl_id per token: the distinct non-null values of its metadata rows, code-point sorted, ';'-joined
    ('' without a row); and the number of tokens with more than one distinct value in either column."""
    sym = np.full(G, "", dtype=object)
    ens = np.full(G, "", dtype=object)
    n_conf = 0
    if gm is None or "token_id" not in gm:
        return sym, ens, n_conf
    tok = pd.to_numeric(gm["token_id"], errors="coerce")
    ok = tok.notna() & (tok >= 0) & (tok < G)
    conf = np.zeros(G, dtype=bool)
    for col, dest in (("gene_symbol", sym), ("ensembl_id", ens)):
        if col not in gm:
            continue
        v = gm[col]
        keep = ok & v.notna() & (v.astype(str) != "")
        t = pd.DataFrame({"t": tok[keep].astype(np.int64).to_numpy(), "v": v[keep].astype(str).to_numpy()})
        t = t.drop_duplicates().sort_values(["t", "v"], kind="mergesort")
        joined = t.groupby("t")["v"].agg(";".join)
        dest[joined.index.to_numpy()] = joined.to_numpy()
        cnt = t.groupby("t").size()
        conf[cnt.index[cnt.to_numpy() > 1].to_numpy()] = True
    return sym, ens, int(conf.sum())


def pass1(out, opts):
    """Profiles, digests, keys and line levels. Returns the context object of the later passes."""
    atl = os.path.join(out, "atlas")
    pb = os.path.join(atl, "pseudobulk")
    bi = common.read_json(os.path.join(atl, "build_info.json")) or {}
    if "G" not in bi:
        raise SystemExit("effects: atlas/build_info.json is missing: run the build stage first")
    G = int(bi["G"])
    gidx = common.read_json(os.path.join(pb, "group_index.json")) or {}
    n_groups = len(gidx)
    prof = _read_csvs(pb, n_groups, "_profiles.csv", {"sample": str, "cell_line_id": str})
    sm = read_sample_map(atl)
    mem = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())

    pkey = prof["sample"].str.cat(prof["cell_line_id"], sep="\t").to_numpy()
    codes, uniq = pd.factorize(pkey)
    codes = codes.astype(np.int64)
    n_raw = len(uniq)
    gids = prof["gid"].to_numpy(np.int64)
    rows = prof["row"].to_numpy(np.int64)
    r_nc = np.bincount(codes, weights=prof["n_cells"].to_numpy(np.float64), minlength=n_raw).astype(np.int64)
    r_ng = np.bincount(codes, weights=prof["n_genes"].to_numpy(np.float64), minlength=n_raw).astype(np.int64)
    r_tc = np.bincount(codes, weights=prof["total_counts"].to_numpy(np.float64), minlength=n_raw)
    first = np.full(n_raw, -1, dtype=np.int64)
    first[codes[::-1]] = np.arange(len(codes) - 1, -1, -1)
    r_sample = prof["sample"].to_numpy(dtype=object)[first]
    r_line_id = prof["cell_line_id"].to_numpy(dtype=object)[first]
    lcodes, l_uniq = pd.factorize(r_line_id)
    lcodes = lcodes.astype(np.int64)
    n_lraw = len(l_uniq)

    c = common.chunk_size(mem, G * 28, n_raw, fixed_gb=0.15 + (n_lraw * G * 8) / 1e9)
    log(f"Pass 1: {n_raw:,} profiles of {G:,} tokens in chunks of {c:,} profiles ...")
    acc = keys.DigestAccumulator(G)
    pf = np.zeros(n_raw, dtype=np.uint64)
    tot = np.zeros(n_raw, dtype=np.float64)
    line_sum = np.zeros((n_lraw, G), dtype=np.float64)
    order = np.argsort(codes, kind="stable")
    cs = codes[order]
    for a in range(0, n_raw, c):
        b = min(n_raw, a + c)
        sel = order[np.searchsorted(cs, a):np.searchsorted(cs, b)]
        counts = read_parts(pb, sel, gids, rows, codes - a, b - a, G)
        pf[a:b] = acc.add(counts, r_nc[a:b])
        t = counts.sum(axis=1, dtype=np.float64)
        bad = np.flatnonzero(np.abs(t - r_tc[a:b]) > 1e-6 * np.maximum(1.0, t))
        if bad.size:
            i = a + int(bad[0])
            part = sel[codes[sel] == i][0]
            raise TotalMismatch(f"effects: profile ({r_sample[i]}, {r_line_id[i]!r}) in group{gids[part]:03d}.npy row "
                                f"{rows[part]}: counts sum to {t[bad[0]]:.17g}, its _profiles.csv states "
                                f"{r_tc[i]:.17g} ({bad.size} profile(s) of this chunk differ)")
        tot[a:b] = t
        lc = lcodes[a:b]
        for lr in np.unique(lc):
            line_sum[lr] += counts[lc == lr].sum(axis=0, dtype=np.float64)
        del counts
    reads_total, data_digest = acc.tokens()

    # ---- entities and keys (10-core 3.2 step 3)
    rule = common.vehicle_rule(getattr(opts, "vehicle", None))
    drug_labels = sm["drug"].astype(str).to_numpy(dtype=object)
    vrec = common.vehicle_record(pd.unique(drug_labels), rule)
    s_index = pd.Index(sm["sample"].astype(str))
    if not s_index.is_unique:
        raise SystemExit("effects: atlas/sample_map.csv names a sample twice: run the build again")
    w_raw_of_p = s_index.get_indexer(r_sample)
    if (w_raw_of_p < 0).any():
        miss = sorted(set(r_sample[w_raw_of_p < 0]))
        raise SystemExit(f"effects: {len(miss)} profile sample(s) are not in atlas/sample_map.csv: "
                         + ", ".join(miss[:SHOW]))
    N = len(sm)
    pl_codes, pl_uniq = pd.factorize(sm["plate"].astype(str).to_numpy(dtype=object))
    P = len(pl_uniq)
    p_plate_raw = pl_codes[w_raw_of_p]
    plates = keys.plate_ranks(keys.entity_reads(tot, p_plate_raw, P),
                              keys.entity_digests(pf, p_plate_raw, P, keys.C_PLATE), pl_uniq)
    plate_of_raw = pd.Index(plates["plate_label"]).get_indexer(pl_uniq)
    w_plate = plate_of_raw[pl_codes].astype(np.int64)

    no_line = np.array([x == "" for x in l_uniq], dtype=bool)
    l_nc = np.bincount(lcodes, weights=r_nc.astype(np.float64), minlength=n_lraw).astype(np.int64)
    lines = keys.line_keys(keys.entity_reads(tot, lcodes, n_lraw), keys.entity_digests(pf, lcodes, n_lraw, keys.C_LINE),
                           l_uniq, no_line, l_nc)
    line_of_raw = pd.Index(lines["cell_line_id"]).get_indexer(np.where(no_line, "", l_uniq))
    L = len(lines)

    slot = pd.to_numeric(sm["slot"], errors="coerce").fillna(-1).to_numpy(np.int64)
    wells_k = keys.well_keys(w_plate, slot, keys.entity_reads(tot, w_raw_of_p, N),
                             keys.entity_digests(pf, w_raw_of_p, N, keys.C_WELL), sm["sample"].to_numpy(dtype=object),
                             plates["plate_rank_tie_size"].to_numpy())
    w_of_raw = pd.Index(wells_k["sample"]).get_indexer(sm["sample"].astype(str).to_numpy(dtype=object))
    smk = sm.iloc[np.argsort(w_of_raw)].reset_index(drop=True)          # sample map rows in w order

    d_codes, d_uniq = pd.factorize(drug_labels)
    DR = len(d_uniq)
    d_veh = common.is_vehicle(d_uniq, rule)
    p_drug_raw = d_codes[w_raw_of_p]
    drugs = keys.drug_keys(keys.entity_reads(tot, p_drug_raw, DR), keys.entity_digests(pf, p_drug_raw, DR, keys.C_DRUG),
                           d_uniq, d_veh)
    drug_of_raw = pd.Index(drugs["drug"]).get_indexer(d_uniq)
    w_drug = drug_of_raw[d_codes]                                     # raw well order
    w_veh = d_veh[d_codes]
    conc_src = pd.to_numeric(sm["conc_source"], errors="coerce").to_numpy(np.float64)
    w_conc = np.where(w_veh, 0.0, conc_src)
    w_unit = sm["unit"].fillna("").astype(str).to_numpy(dtype=object)
    fin = np.isfinite(w_conc)
    dd_tuple = [(int(dr), float(cv)) if f else (int(dr), "plate", int(pl))
                for dr, cv, f, pl in zip(w_drug, w_conc, fin, w_plate)]
    dd_codes, dd_uniq = pd.factorize(pd.Series(dd_tuple, dtype=object))
    D = len(dd_uniq)
    dd_drug = np.array([t[0] for t in dd_uniq], dtype=np.int64)
    dd_conc = np.array([t[1] if len(t) == 2 else np.nan for t in dd_uniq], dtype=np.float64)
    dd_plate = np.array([t[2] if len(t) == 3 else -1 for t in dd_uniq], dtype=np.int64)
    dd_dose = np.array([f"{c_:.6g}" if np.isfinite(c_) else f"plate {p_}" for c_, p_ in zip(dd_conc, dd_plate)],
                       dtype=object)
    dd_unit = np.full(D, "", dtype=object)
    for i in range(N):
        if w_unit[i] and not dd_unit[dd_codes[i]]:
            dd_unit[dd_codes[i]] = w_unit[i]
    p_dd_raw = dd_codes[w_raw_of_p]
    dds = keys.dd_keys(dd_drug, dd_conc, keys.entity_reads(tot, p_dd_raw, D),
                       keys.entity_digests(pf, p_dd_raw, D, keys.C_DD), drugs["drug"].to_numpy(dtype=object)[dd_drug],
                       dd_dose, dd_unit, drugs["is_vehicle"].to_numpy()[dd_drug],
                       keys.tie_first(drugs["drug_key_tie_group"].to_numpy()))
    dd_key = list(zip(dds["drug_rank"].to_numpy(np.int64), dds["dose"].to_numpy(dtype=object)))
    dd_of_raw = pd.Index(pd.Series(dd_key, dtype=object)).get_indexer(
        pd.Series(list(zip(dd_drug, dd_dose)), dtype=object))

    vp_tuple = [(int(pl), float(cv)) if f else (int(pl), "nan") for pl, cv, f in zip(w_plate, w_conc, fin)]
    vp_codes, vp_uniq = pd.factorize(pd.Series(vp_tuple, dtype=object))
    VP = len(vp_uniq)
    vp_plate = np.array([t[0] for t in vp_uniq], dtype=np.int64)
    vp_conc = np.array([t[1] if t[1] != "nan" else np.nan for t in vp_uniq], dtype=np.float64)
    vp_dose = np.array([f"{c_:.6g}" if np.isfinite(c_) else f"plate {p_}" for c_, p_ in zip(vp_conc, vp_plate)],
                       dtype=object)
    vp_n = np.bincount(vp_codes[~w_veh], minlength=VP)
    vps = keys.vp_keys(vp_plate, vp_conc, vp_dose, vp_n, plates["plate_rank_tie_size"].to_numpy())
    vp_of_raw = pd.Index(pd.Series(list(zip(vps["plate"].to_numpy(np.int64), vps["dose"].to_numpy(dtype=object))),
                                   dtype=object)).get_indexer(pd.Series(list(zip(vp_plate, vp_dose)), dtype=object))

    idx = common.read_json(os.path.join(atl, "file_index.json")) or {}
    gm, gmiss = tl.read_tables_checked(idx.get("gene") or [], ["token_id", "gene_symbol", "ensembl_id"])
    sym, ens, n_conf = _gene_labels(gm, G)
    genes = keys.gene_keys(reads_total, data_digest, np.arange(G, dtype=np.int64), sym, ens)

    p_w = w_of_raw[w_raw_of_p]
    p_line = line_of_raw[lcodes]
    pord = np.lexsort((p_line, p_w))
    profiles = keys.profile_keys(p_w, p_line, r_nc, np.rint(tot).astype(np.int64), pf)
    prof_of_raw = np.empty(n_raw, dtype=np.int64)
    prof_of_raw[pord] = np.arange(n_raw)

    for ent, df in (("gene", genes), ("line", lines), ("plate", plates), ("well", wells_k), ("drug", drugs),
                    ("dd", dds), ("vp", vps), ("profile", profiles)):
        keys.write(out, ent, df)
    dims = common.Dims(G=G, N=N, L=L, D=D, DR=DR, P=P, NP=n_raw, VP=VP, K=64)
    log(f"  keys: G {G:,}, N {N:,}, L {L}, D {D:,}, DR {DR:,}, P {P}, NP {n_raw:,}, VP {VP}")

    # ---- per-well design in w order
    inv_w = np.argsort(w_of_raw)                                       # raw index of each w
    W = types.SimpleNamespace()
    W.sample = wells_k["sample"].to_numpy(dtype=object)
    W.plate = wells_k["plate"].to_numpy(np.int64)
    W.slot = wells_k["slot"].to_numpy(np.int64)
    W.drug = w_drug[inv_w].astype(np.int64)
    W.veh = w_veh[inv_w].astype(bool)
    W.conc = w_conc[inv_w]
    W.conc_source = conc_src[inv_w]
    W.dd = dd_of_raw[dd_codes][inv_w].astype(np.int64)
    W.vp = vp_of_raw[vp_codes][inv_w].astype(np.int64)
    W.sm = smk

    # ---- profiles in key order
    Pn = types.SimpleNamespace()
    Pn.w = profiles["w"].to_numpy(np.int64)
    Pn.line = profiles["line"].to_numpy(np.int64)
    Pn.nc = r_nc[pord]
    Pn.ng = r_ng[pord]
    Pn.tot = tot[pord]
    Pn.tc = r_tc[pord]
    Pn.part_local = prof_of_raw[codes]                                 # per part row: its profile index
    Pn.gids, Pn.rows = gids, rows

    token_of = genes["token_id"].to_numpy(np.int64)
    raw_of_line = np.argsort(line_of_raw)
    ls = line_sum[raw_of_line]
    del line_sum
    line_tot = np.bincount(Pn.line, weights=Pn.tot, minlength=L)
    with quiet_block():
        line_cpm = (1e6 * ls[:, token_of] / line_tot[:, None]).astype(np.float32)
        line_cpm[line_tot == 0] = np.nan
        pooled = (1e6 * ls.sum(axis=0)[token_of] / line_tot.sum()).astype(np.float32)
        med_line = np.median(line_cpm, axis=0).astype(np.float32)
    n_lines_reads = (ls[:, token_of] > 0).sum(axis=0).astype(np.int16)
    line_zero = ls[:, token_of] == 0
    del ls
    comp = (pooled >= COMP_POOLED_MIN_CPM)[None, :] & (line_cpm >= COMP_MIN_CPM) & \
           (line_cpm >= COMP_LINE_FRAC * med_line[None, :])
    ctx = types.SimpleNamespace(
        out=out, atl=atl, pb=pb, bi=bi, opts=opts, mem=mem, G=G, N=N, L=L, D=D, DR=DR, P=P, NP=n_raw, VP=VP,
        dims=dims, genes=genes, lines=lines, plates=plates, wells_k=wells_k, drugs=drugs, dds=dds, vps=vps,
        profiles=profiles, token_of=token_of, W=W, Pn=Pn, line_tot=line_tot, line_cpm=line_cpm, pooled=pooled,
        med_line=med_line, n_lines_reads=n_lines_reads, line_zero=line_zero, comp=comp,
        n_comp_genes=comp.sum(axis=1).astype(np.int32), n_comp_lines=comp.sum(axis=0).astype(np.int16),
        vrec=vrec, rule=rule, gene_meta_missing=gmiss, n_tokens_metadata_conflict=n_conf,
        reads_total=genes["reads_total"].to_numpy(np.int64))
    return ctx


def read_profiles(ctx, prof_idx, toks=None):
    """Counts of the given profiles (key order) for the token columns toks (None: all), in that row order."""
    P = ctx.Pn
    prof_idx = np.asarray(prof_idx, dtype=np.int64)
    local = np.full(ctx.NP, -1, dtype=np.int64)
    local[prof_idx] = np.arange(prof_idx.size)
    loc = local[P.part_local]
    parts = np.flatnonzero(loc >= 0)
    width = ctx.G if toks is None else len(toks)
    return read_parts(ctx.pb, parts, P.gids, P.rows, loc, prof_idx.size, width, toks)


# ----------------------------------------------------------------------------- pass 2 (10-core 3.3, 3.4)
def _plate_ranges(ctx):
    """Per plate: (w0, w1, prof0, prof1): wells and profiles are contiguous per plate in key order."""
    W, P = ctx.W, ctx.Pn
    res = []
    for p in range(ctx.P):
        w0 = int(np.searchsorted(W.plate, p, side="left"))
        w1 = int(np.searchsorted(W.plate, p, side="right"))
        res.append((w0, w1, int(np.searchsorted(P.w, w0, side="left")), int(np.searchsorted(P.w, w1, side="left"))))
    return res


def well_context(ctx):
    """Per well: cells, UMI and genes per cell, their log2 vs the plate's median non-vehicle well, the row peers'
    medians (other non-vehicle wells of the same plate row with a value; NaN without one) and the row difference."""
    W, P = ctx.W, ctx.Pn
    N = ctx.N
    cells = np.bincount(P.w, weights=P.nc.astype(np.float64), minlength=N)
    umi = np.bincount(P.w, weights=P.tot, minlength=N)
    gen = np.bincount(P.w, weights=P.ng.astype(np.float64), minlength=N)
    cx = pd.DataFrame({"cells": cells})
    with quiet_block():
        cx["umi_per_cell"] = umi / cells
        cx["genes_per_cell"] = gen / cells
    row = np.where(W.slot >= 0, W.slot // 12, -1)
    for c in ("cells", "umi_per_cell", "genes_per_cell"):
        v = cx[c].to_numpy(np.float64)
        out = np.full(N, np.nan)
        for p in range(ctx.P):
            m = W.plate == p
            ref = v[m & ~W.veh]
            ref = ref[np.isfinite(ref)]
            if ref.size:
                with quiet_block():
                    out[m] = np.log2(np.maximum(v[m], 1e-9) / np.median(ref))
        cx[f"{c}_log2_vs_plate"] = out
    names = {"cells": "row_cells_log2", "umi_per_cell": "row_umi_per_cell_log2",
             "genes_per_cell": "row_genes_per_cell_log2"}
    peers = np.zeros(N, dtype=np.int16)
    for c, rn in names.items():
        v = cx[f"{c}_log2_vs_plate"].to_numpy(np.float64)
        out = np.full(N, np.nan)
        for i in range(N):
            if row[i] < 0:
                continue
            m = (W.plate == W.plate[i]) & (row == row[i]) & ~W.veh & np.isfinite(v)
            m[i] = False
            if c == "cells":
                peers[i] = int(m.sum())
            if m.any():
                out[i] = float(np.median(v[m]))
        cx[rn] = out
    cx["n_row_peers"] = peers
    cx["cells_log2_minus_row"] = cx["cells_log2_vs_plate"] - cx["row_cells_log2"]
    return cx


def pass2(ctx, wr):
    """Pass 2a (per plate and line: plate base, composition shift, vehicle offset) and pass 2b (per plate and column
    chunk: W1, W1_raw, W1_n_lines); abundance A, VA. Writes plate_base, plate_offset, W1, W1_raw, W1_n_lines."""
    G, L, N = ctx.G, ctx.L, ctx.N
    W, P = ctx.W, ctx.Pn
    tok = ctx.token_of
    ranges = _plate_ranges(ctx)
    ctx.ranges = ranges
    Wp = max(1, max(r[1] - r[0] for r in ranges))
    cb = tl.COL_BLOCK
    n_blocks = math.ceil(G / cb)
    fixed = 0.15 + (L * G * 4 * 2 + Wp * G * 24) / 1e9
    k = common.chunk_size(ctx.mem, Wp * L * cb * 28, n_blocks, fixed_gb=fixed)
    ctx.col_chunks = [(b * cb, min(G, (b + k) * cb)) for b in range(0, n_blocks, k)]
    tok_chunks = tl.token_chunks(tok, k * cb)                    # pass 2b reads runs of token ids (strided reads)
    log(f"Pass 2: per plate and line, then per plate and column chunk ({len(ctx.col_chunks)} chunks of up to "
        f"{k * cb:,} columns) ...")
    shift = np.zeros(ctx.NP, dtype=np.float32)
    A = np.full((N, L), np.nan, dtype=np.float32)
    VA = np.full((N, L), np.nan, dtype=np.float32)
    nc_wl = np.zeros((N, L), dtype=np.float64)
    nc_wl[P.w, P.line] = P.nc
    pb_w = wr.start(f"{FX}/plate_base.npy", (ctx.P, L, G), np.float32)
    po_w = wr.start(f"{FX}/plate_offset.npy", (ctx.P, G), np.float32)
    w1_w = wr.start(f"{FX}/W1.npy", (N, G), np.float32)
    w1r_w = wr.start(f"{FX}/W1_raw.npy", (N, G), np.float32)
    w1n_w = wr.start(f"{FX}/W1_n_lines.npy", (N, G), np.int16)
    _ = (pb_w, po_w, w1_w, w1r_w, w1n_w)
    for p, (w0, w1, q0, q1) in enumerate(ranges):
        n_w = w1 - w0
        nonveh = ~W.veh[w0:w1]
        base_p = np.full((L, G), np.nan, dtype=np.float32)
        diff = np.full((L, G), np.nan, dtype=np.float32)
        pl_prof = np.arange(q0, q1)
        for li in range(L):
            pidx = pl_prof[P.line[q0:q1] == li]
            Y = np.full((n_w, G), np.nan, dtype=np.float32)
            wl = P.w[pidx] - w0
            if pidx.size:
                c = read_profiles(ctx, pidx)[:, tok]
                Y[wl] = log_cpm(c, P.tot[pidx])
            else:
                c = np.zeros((0, G), dtype=np.float32)
            base = nanmedian_ax(Y[nonveh], 0).astype(np.float32) if nonveh.any() else np.full(G, np.nan, np.float32)
            base_p[li] = base
            if pidx.size:
                r1 = Y[wl] - base[None, :]
                if ctx.n_comp_genes[li] >= COMP_MIN_GENES:
                    X = r1[:, ctx.comp[li]]
                    kk = np.isfinite(X).sum(axis=1)
                    v = tl.nanmedian0(np.transpose(X))
                    shift[pidx] = np.where(kk >= COMP_MIN_GENES, v, 0.0).astype(np.float32)
                del r1
            vsel = W.veh[w0 + wl] if pidx.size else np.zeros(0, dtype=bool)
            if vsel.any():
                dc = c[vsel].sum(axis=0, dtype=np.float64)
                dt = float(P.tot[pidx][vsel].sum())
                dn = float(P.nc[pidx][vsel].sum())
                kv = max(int(np.sum(P.tot[pidx][vsel] > 0)), 1)
                if dn >= 1:
                    dy = np.log2((dc + PSEUDO_COUNT * kv) / (dt + LIB_PSEUDO * kv) * 1e6)
                    diff[li] = (base.astype(np.float64) - dy).astype(np.float32)
            del Y, c
        wr.put(f"{FX}/plate_base.npy", p, base_p)
        wr.put(f"{FX}/plate_offset.npy", p, nanmedian_ax(diff, 0).astype(np.float32))
        del diff
        # abundance of the plate's wells (every line)
        nc = nc_wl[w0:w1]
        tot_w = nc.sum(axis=1)
        with quiet_block():
            frac = nc / tot_w[:, None]
            eps = PSEUDO_COUNT / max(float(np.median(tot_w)) if n_w else 1.0, 1.0)
            ref = np.nanmedian(frac[nonveh], axis=0) if nonveh.any() else np.full(L, np.nan)
            A[w0:w1] = np.log2((frac + eps) / (ref[None, :] + eps)).astype(np.float32)
        VA[w0:w1] = (1.0 / ((nc + 0.5) * math.log(2) ** 2)).astype(np.float32)
        # pass 2b: column chunks of this plate
        sh3 = np.zeros((n_w, L), dtype=np.float32)
        sh3[P.w[q0:q1] - w0, P.line[q0:q1]] = shift[q0:q1]
        for cols, tks in tok_chunks:
            cnt = read_profiles(ctx, pl_prof, tks)
            Y3 = np.full((n_w, L, cols.size), np.nan, dtype=np.float32)
            Y3[P.w[q0:q1] - w0, P.line[q0:q1]] = log_cpm(cnt, P.tot[q0:q1])
            del cnt
            r1 = Y3 - base_p[None][:, :, cols]
            del Y3
            r1c = r1 - sh3[:, :, None]
            wr.put(f"{FX}/W1.npy", (slice(w0, w1), cols), nanmedian_ax(r1c, 1).astype(np.float32))
            wr.put(f"{FX}/W1_n_lines.npy", (slice(w0, w1), cols), np.isfinite(r1c).sum(axis=1).astype(np.int16))
            wr.put(f"{FX}/W1_raw.npy", (slice(w0, w1), cols), nanmedian_ax(r1, 1).astype(np.float32))
            del r1, r1c
        log(f"  plate {p + 1}/{ctx.P}: {n_w} wells, {q1 - q0:,} profiles")
    for rel in ("plate_base", "plate_offset", "W1", "W1_raw", "W1_n_lines"):
        wr.finish(f"{FX}/{rel}.npy")
    ctx.shift = shift
    ctx.A, ctx.VA = A, VA
    ctx.cx = well_context(ctx)
    with quiet_block():
        cs = np.full((N, L), np.nan, dtype=np.float32)
        cs[P.w, P.line] = shift
        ctx.cx["composition_shift_log2"] = np.nanmedian(cs, axis=1).astype(np.float64)


# ----------------------------------------------------------------------------- groups and position donors (3.5, 3.6)
def plate_groups(ctx):
    """group_vp per vp (the candidate group it uses; -1 when its plate has no non-vehicle well), group_choice_tied,
    and the candidate vps in vp order."""
    vp_plate = ctx.vps["plate"].to_numpy(np.int64)
    n = ctx.vps["n_drug_wells"].to_numpy(np.int64)
    VP = len(n)
    cand = n >= PLATE_SCALE_MIN_WELLS
    tied = np.zeros(VP, dtype=bool)
    for p in np.unique(vp_plate):
        own = np.flatnonzero(vp_plate == p)
        if not cand[own].any() and (n[own] > 0).any():
            top = n[own].max()
            best = own[n[own] == top]
            cand[best[0]] = True                                # the smaller vp index of a tie
            tied[best[0]] = best.size > 1
    group_vp = np.full(VP, -1, dtype=np.int64)
    group_vp[cand] = np.flatnonzero(cand)
    for v in np.flatnonzero(~cand):
        own = np.flatnonzero((vp_plate == vp_plate[v]) & cand)
        if own.size:
            top = n[own].max()
            best = own[n[own] == top]
            group_vp[v] = best[0]
            tied[v] = best.size > 1
    return group_vp, tied, np.flatnonzero(cand)


def donor_groups(ctx):
    """[(wells sharing (slot, drug), donor wells)] for every slot >= 0: donors = non-vehicle wells at that slot (any
    plate) holding another drug."""
    W = ctx.W
    use = ~W.veh & (W.slot >= 0)
    res = []
    keys_ = pd.DataFrame({"s": W.slot, "d": W.drug, "i": np.arange(ctx.N)})
    keys_ = keys_[keys_["s"] >= 0]
    for (s, d), g in keys_.groupby(["s", "d"], sort=True):
        dn = np.flatnonzero(use & (W.slot == s) & (W.drug != d))
        res.append((g["i"].to_numpy(np.int64), dn))
    return res


def loo(M, groups, n_rows, clean=None):
    """Leave-drug-out position effect per column (10-core 3.6): (eff float32, n_used int16, n_donors int32). Fewer
    than MIN_SLOT_WELLS donors: 0 everywhere; per column fewer than MIN_SLOT_WELLS donors with a value (and `clean`
    when given): 0 for that column."""
    M = np.asarray(M)
    eff = np.zeros(M.shape, dtype=np.float32)
    n_used = np.zeros(M.shape, dtype=np.int16)
    n_donors = np.zeros(n_rows, dtype=np.int32)
    for ii, dn in groups:
        n_donors[ii] = dn.size
        if dn.size < MIN_SLOT_WELLS:
            continue
        V = np.asarray(M[dn], dtype=np.float32)
        ok = np.isfinite(V) if clean is None else np.isfinite(V) & np.asarray(clean[dn], dtype=bool)
        k = ok.sum(axis=0)
        v = tl.nanmedian0(np.where(ok, V, np.nan))
        eff[ii] = np.where(k >= MIN_SLOT_WELLS, v, 0.0).astype(np.float32)
        n_used[ii] = k.astype(np.int16)
    return eff, n_used, n_donors


def _cols(path, c0, c1):
    m = np.load(path, mmap_mode="r")
    try:
        return np.array(m[:, c0:c1])
    finally:
        common.close_memmap(m)
        del m


def _rows(path, r):
    m = np.load(path, mmap_mode="r")
    try:
        return np.array(m[r])
    finally:
        common.close_memmap(m)
        del m


def _p(ctx, rel):
    return os.path.join(ctx.out, *rel.split("/"))


def make_view(ctx, excluded):
    """The sets of one view: ref wells (centre and scale), peers of each candidate group, used wells of each dd."""
    W = ctx.W
    v = types.SimpleNamespace()
    v.excluded = np.asarray(sorted(excluded), dtype=np.int64)
    on_ex = np.isin(W.plate, v.excluded)
    v.on_ex = on_ex
    nonveh = ~W.veh
    v.ref = nonveh & ~on_ex if (nonveh & ~on_ex).any() else nonveh
    v.prefix = XV if len(v.excluded) else FX
    vp_plate = ctx.vps["plate"].to_numpy(np.int64)
    vp_conc = ctx.vps["conc"].to_numpy(np.float64)
    cv = ctx.cand_vps
    v.peers = []
    for g, vp in enumerate(cv):
        pr = [h for h, u in enumerate(cv) if vp_plate[u] != vp_plate[vp] and vp_conc[u] == vp_conc[vp]
              and vp_plate[u] not in set(v.excluded.tolist())]
        v.peers.append(np.asarray(pr, dtype=np.int64))
    v.used = []
    v.all_ex = np.zeros(ctx.D, dtype=bool)
    for d in range(ctx.D):
        ii = np.flatnonzero(W.dd == d)
        keep = ii[~on_ex[ii]]
        if keep.size == 0 and ii.size:
            v.all_ex[d] = True
            keep = ii
        v.used.append(keep)
    v.used_w = np.zeros(ctx.N, dtype=bool)
    for ii in v.used:
        v.used_w[ii] = True
    return v


def _group_mad(W2c, c, cand_rows):
    mad = np.full((len(cand_rows), W2c.shape[1]), np.nan)
    for g, rows in enumerate(cand_rows):
        if rows.size:
            mad[g] = tl.MAD_TO_SD * tl.nanmedian0(np.abs(np.asarray(W2c[rows], dtype=np.float64) - c))
    return mad


def _ratios(mad, peers):
    r = np.full(mad.shape, np.nan)
    for g, pr in enumerate(peers):
        if pr.size:
            ref = tl.nanmedian0(mad[pr])
            with quiet_block():
                r[g] = mad[g] / np.where(ref > 0, ref, np.nan)
    return r


def _raw_fac(ratio, pf_cols):
    raw = np.full(ratio.shape[0], np.nan)
    for g in range(ratio.shape[0]):
        x = ratio[g, pf_cols]
        x = x[np.isfinite(x)]
        if x.size:
            raw[g] = float(np.median(x))
    fac = np.where(np.isfinite(raw), np.maximum(1.0, raw), 1.0)
    return raw, fac


def _hist_median(hist, n):
    """Per row the median of n values given as counts per value 0..k-1 (hist rows sum to n)."""
    cum = np.cumsum(hist, axis=1)
    lo = (cum > (n - 1) // 2).argmax(axis=1)
    hi = (cum > n // 2).argmax(axis=1)
    return ((lo + hi) / 2.0).astype(np.float64)


DD_ARRAYS = ("DD_lfc", "DD_lfc_W0", "DD_lfc_raw", "DD_poseff", "DD_z", "DD_z_unscaled",
             "DD_log10_pup", "DD_log10_pdn", "DD_log10_qup", "DD_log10_qdn", "DD_qup", "DD_qdn",
             "DD_log10_pup_unscaled", "DD_log10_pdn_unscaled", "DD_log10_qup_unscaled", "DD_log10_qdn_unscaled",
             "DD_qup_unscaled", "DD_qdn_unscaled")


def _pool_mean(X, used):
    out = np.full((len(used), X.shape[1]), np.nan, dtype=np.float32)
    for d, ii in enumerate(used):
        if ii.size:
            out[d] = nanmean_ax(X[ii], 0)
    return out


def _pool_z(X, used):
    out = np.full((len(used), X.shape[1]), np.nan, dtype=np.float32)
    for d, ii in enumerate(used):
        if ii.size:
            V = np.asarray(X[ii], dtype=np.float64)
            k = np.isfinite(V).sum(axis=0)
            with quiet_block():
                out[d] = np.where(k > 0, np.nansum(V, axis=0) / np.sqrt(np.maximum(k, 1)), np.nan)
    return out


def _tests(z):
    """log10 p up/down (float64), BH per column over the rows, q (float32)."""
    zz = np.asarray(z, dtype=np.float64)
    lpu = common.log10_p_from_z(zz, "up")
    lpd = common.log10_p_from_z(zz, "down")
    lqu = np.empty_like(lpu)
    lqd = np.empty_like(lpd)
    for j in range(zz.shape[1]):
        lqu[:, j] = common.bh_log10(lpu[:, j])
        lqd[:, j] = common.bh_log10(lpd[:, j])
    return lpu, lpd, lqu, lqd


def _calls(lqu, lqd, lfc):
    cut = math.log10(Q_CUT)
    with quiet_block():
        up = (lqu < cut) & (lfc >= LFC_MIN)
        dn = (lqd < cut) & (lfc <= -LFC_MIN)
    return np.where(up, 1, np.where(dn, -1, 0)).astype(np.int8)


def sweeps(ctx, v, wr):
    """Sweeps A, B, C of one view (10-core 3.6, 3.7 gene arrays). Returns the per-gene and per-group results."""
    N, G, D = ctx.N, ctx.G, ctx.D
    W = ctx.W
    pre = v.prefix
    groups = ctx.donors
    cand = ctx.cand_vps
    g_of_vp = np.full(ctx.VP, -1, dtype=np.int64)
    g_of_vp[cand] = np.arange(cand.size)
    gw = g_of_vp[np.where(ctx.group_vp[W.vp] >= 0, ctx.group_vp[W.vp], 0)]
    gw = np.where(ctx.group_vp[W.vp] >= 0, gw, -1)
    v.g_of_w = gw
    cand_rows = [np.flatnonzero((gw == g) & ~W.veh) for g in range(cand.size)]
    pf_cols = np.flatnonzero(ctx.pooled >= float(getattr(ctx.opts, "plate_factor_min_cpm", 0.0) or 0.0))
    w1p, w1rp = _p(ctx, f"{FX}/W1.npy"), _p(ctx, f"{FX}/W1_raw.npy")
    tmp = _p(ctx, f"{FX}/W2_pass1.npy.tmp")
    bw = common.BlockWriter(tmp, (N, G), np.float32)
    c1 = np.full(G, np.nan, dtype=np.float32)
    s1 = np.full(G, np.nan, dtype=np.float32)
    ratio1 = np.full((cand.size, G), np.nan)
    for c0, cc in ctx.col_chunks:                                       # sweep A
        W1c = _cols(w1p, c0, cc)
        eff1, _, _ = loo(W1c, groups, N)
        W2a = (W1c - eff1).astype(np.float32)
        bw[:, c0:cc] = W2a
        c_, s_, _ = tl.robust_center_scale(W2a, np.flatnonzero(v.ref))
        c1[c0:cc], s1[c0:cc] = c_, s_
        ratio1[:, c0:cc] = _ratios(_group_mad(W2a, c_, cand_rows), v.peers)
    raw1, fac1 = _raw_fac(ratio1, pf_cols)
    f1 = np.where(gw >= 0, fac1[np.maximum(gw, 0)], 1.0)
    c2 = np.full(G, np.nan, dtype=np.float32)
    s2 = np.full(G, np.nan, dtype=np.float32)
    src2 = np.full(G, 2, dtype=np.int8)
    ratio2 = np.full((cand.size, G), np.nan)
    wr.start(f"{pre}/position_effect.npy", (N, G), np.float32)
    wr.start(f"{pre}/position_n_donors_used.npy", (N, G), np.int16)
    wr.start(f"{pre}/W2.npy", (N, G), np.float32)
    sm_rel = f"{FX}/slot_median.npy"
    if pre == FX:
        wr.start(sm_rel, (96, G), np.float32)
    n_donors = np.zeros(N, dtype=np.int32)
    top = max([dn.size for _, dn in groups] + [0]) + 1
    hist = np.zeros((N, top), dtype=np.int64)                          # per well: columns per donor count
    for ci, (c0, cc) in enumerate(ctx.col_chunks):                      # sweep B
        W1c = _cols(w1p, c0, cc)
        W2a = bw[:, c0:cc]
        with quiet_block():
            clean = np.abs((W2a - c1[c0:cc]) / (s1[c0:cc] * f1[:, None])) < POS_DONOR_Z
        eff, n_used, n_donors = loo(W1c, groups, N, clean)
        del clean, W2a
        W2c = (W1c - eff).astype(np.float32)
        wr.put(f"{pre}/position_effect.npy", (slice(None), slice(c0, cc)), eff)
        wr.put(f"{pre}/position_n_donors_used.npy", (slice(None), slice(c0, cc)), n_used)
        wr.put(f"{pre}/W2.npy", (slice(None), slice(c0, cc)), W2c)
        for k_ in range(top):
            hist[:, k_] += (n_used == k_).sum(axis=1)
        c_, s_, src_ = tl.robust_center_scale(W2c, np.flatnonzero(v.ref))
        c2[c0:cc], s2[c0:cc], src2[c0:cc] = c_, s_, src_
        ratio2[:, c0:cc] = _ratios(_group_mad(W2c, c_, cand_rows), v.peers)
        if pre == FX:
            smed = np.full((96, cc - c0), np.nan, dtype=np.float32)
            for s in range(96):
                rows = np.flatnonzero((W.slot == s) & ~W.veh)
                if rows.size:
                    smed[s] = nanmedian_ax(W1c[rows], 0)
            wr.put(sm_rel, (slice(None), slice(c0, cc)), smed)
        del W1c, W2c, eff, n_used
    for rel in ("position_effect", "position_n_donors_used", "W2"):
        wr.finish(f"{pre}/{rel}.npy")
    if pre == FX:
        wr.finish(sm_rel)
    del bw
    common.remove_file(tmp)
    v.n_used_median = _hist_median(hist, G)
    raw2, fac2 = _raw_fac(ratio2, pf_cols)
    VP = ctx.VP
    FG = np.ones((VP, G), dtype=np.float32)
    pr2 = np.full((VP, G), np.nan, dtype=np.float32)
    pr1 = np.full((VP, G), np.nan, dtype=np.float32)
    for vp in range(VP):
        gv = ctx.group_vp[vp]
        if gv < 0:
            continue
        g = g_of_vp[gv]
        r = ratio2[g]
        with quiet_block():
            FG[vp] = np.where(np.isfinite(r), np.maximum(fac2[g], r / PLATE_SCALE_BAND), fac2[g]).astype(np.float32)
    pr2[cand] = ratio2.astype(np.float32)
    pr1[cand] = ratio1.astype(np.float32)
    wr.whole(f"{pre}/plate_scale_gene.npy", FG)
    wr.whole(f"{pre}/plate_ratio_gene.npy", pr2)
    wr.whole(f"{pre}/plate_ratio_gene_pass1.npy", pr1)
    v.c, v.s, v.src = c2, s2, src2
    v.raw1, v.fac1, v.raw2, v.fac2 = raw1, fac1, raw2, fac2
    v.n_donors = n_donors
    v.n_peers = np.array([pr.size for pr in v.peers], dtype=np.int32)
    v.f1_w = f1
    v.f2_w = np.where(gw >= 0, fac2[np.maximum(gw, 0)], 1.0)
    # sweep C: z and the drug-dose arrays
    for name in ("Z", "Z_unscaled"):
        wr.start(f"{pre}/{name}.npy", (N, G), np.float32)
    for name in DD_ARRAYS:
        wr.start(f"{pre}/{name}.npy", (D, G), np.float32)
    for name in ("DD_call", "DD_call_unscaled"):
        wr.start(f"{pre}/{name}.npy", (D, G), np.int8)
    cnt = {k: np.zeros(D, dtype=np.int64) for k in ("up", "dn", "up_u", "dn_u")}
    w2p, effp = _p(ctx, f"{pre}/W2.npy"), _p(ctx, f"{pre}/position_effect.npy")
    for c0, cc in ctx.col_chunks:
        W2c = _cols(w2p, c0, cc)
        with quiet_block():
            Zu = ((W2c - c2[c0:cc]) / s2[c0:cc]).astype(np.float32)
            Z = (Zu / FG[W.vp, c0:cc]).astype(np.float32)
        put = {"Z": Z, "Z_unscaled": Zu}
        lfc = _pool_mean(W2c, v.used)
        put["DD_lfc"] = lfc
        put["DD_lfc_W0"] = _pool_mean(_cols(w1p, c0, cc), v.used)
        put["DD_lfc_raw"] = _pool_mean(_cols(w1rp, c0, cc), v.used)
        put["DD_poseff"] = _pool_mean(_cols(effp, c0, cc), v.used)
        for suf, zsrc in (("", Z), ("_unscaled", Zu)):
            dz = _pool_z(zsrc, v.used)
            put[f"DD_z{suf}"] = dz
            lpu, lpd, lqu, lqd = _tests(dz)
            put[f"DD_log10_pup{suf}"], put[f"DD_log10_pdn{suf}"] = lpu.astype(np.float32), lpd.astype(np.float32)
            put[f"DD_log10_qup{suf}"], put[f"DD_log10_qdn{suf}"] = lqu.astype(np.float32), lqd.astype(np.float32)
            put[f"DD_qup{suf}"], put[f"DD_qdn{suf}"] = common.q_from_log10(lqu), common.q_from_log10(lqd)
            call = _calls(lqu, lqd, lfc)
            put[f"DD_call{suf}"] = call
            cnt["up" + ("_u" if suf else "")] += (call == 1).sum(axis=1)
            cnt["dn" + ("_u" if suf else "")] += (call == -1).sum(axis=1)
        for name, arr in put.items():
            wr.put(f"{pre}/{name}.npy", (slice(None), slice(c0, cc)), arr)
        del put, W2c, Z, Zu
    for name in ("Z", "Z_unscaled") + DD_ARRAYS + ("DD_call", "DD_call_unscaled"):
        wr.finish(f"{pre}/{name}.npy")
    v.n_up, v.n_dn, v.n_up_u, v.n_dn_u = cnt["up"], cnt["dn"], cnt["up_u"], cnt["dn_u"]


# ----------------------------------------------------------------------------- abundance, replicates, slopes (3.7, 3.8)
def abundance(ctx, v, wr):
    pre = v.prefix
    N = ctx.N
    if not hasattr(ctx, "A2"):
        effA, _, _ = loo(ctx.A, ctx.donors, N)
        ctx.A2 = (ctx.A - effA).astype(np.float32)
    A, A2, VA = ctx.A, ctx.A2, ctx.VA
    ref = np.flatnonzero(v.ref)
    with quiet_block():
        cvar = np.nanmedian(VA[ref], axis=0)

        def z_of(M):
            c_, s_, _ = tl.robust_center_scale(M, ref)
            wv = np.maximum(s_.astype(np.float64) ** 2 - cvar, (ABUND_VAR_FLOOR * s_.astype(np.float64)) ** 2)
            return ((M - c_) / np.sqrt(wv[None, :] + VA)).astype(np.float32)
        zA = z_of(A2)
        zA0 = z_of(A)
    if pre == FX:
        wr.whole(f"{FX}/A.npy", A)
        wr.whole(f"{FX}/A2.npy", A2)
        wr.whole(f"{FX}/VA.npy", VA)
    wr.whole(f"{pre}/zA.npy", zA)
    wr.whole(f"{pre}/zA_uncorrected.npy", zA0)
    wr.whole(f"{pre}/DD_A.npy", _pool_mean(A2, v.used))
    wr.whole(f"{pre}/DD_A_uncorrected.npy", _pool_mean(A, v.used))
    wr.whole(f"{pre}/DD_Az.npy", _pool_z(zA, v.used))
    wr.whole(f"{pre}/DD_Az_uncorrected.npy", _pool_z(zA0, v.used))


def replicate(ctx, v):
    """Mean pairwise Pearson r of the used wells' Z over the top REPLICATE_TOP tokens by |DD_z| (ties at the cut by
    col, counted)."""
    D, G = ctx.D, ctx.G
    res = {"replicate_r": np.full(D, np.nan), "replicate_n_genes": np.zeros(D, np.int32),
           "replicate_n_tied_beyond": np.zeros(D, np.int32), "replicate_n_pairs": np.zeros(D, np.int32),
           "replicate_n_pairs_total": np.zeros(D, np.int32)}
    dzp, zp = _p(ctx, f"{v.prefix}/DD_z.npy"), _p(ctx, f"{v.prefix}/Z.npy")
    col = np.arange(G, dtype=np.int64)
    for d, ii in enumerate(v.used):
        if ii.size < 2:
            continue
        dz = _rows(dzp, d).astype(np.float64)
        idx, nt, _n = keys.top_k(np.abs(dz), REPLICATE_TOP, key=col)
        X = tl.read_npy_rows(zp, np.sort(ii), np.sort(idx)).astype(np.float64)
        rs = []
        npair = 0
        for a in range(X.shape[0]):
            for b in range(a + 1, X.shape[0]):
                npair += 1
                ok = np.isfinite(X[a]) & np.isfinite(X[b])
                if ok.sum() >= REPLICATE_MIN_N and X[a, ok].std() > 0 and X[b, ok].std() > 0:
                    rs.append(float(np.corrcoef(X[a, ok], X[b, ok])[0, 1]))
        res["replicate_r"][d] = float(np.mean(rs)) if rs else np.nan
        res["replicate_n_genes"][d] = idx.size
        res["replicate_n_tied_beyond"][d] = nt
        res["replicate_n_pairs"][d] = len(rs)
        res["replicate_n_pairs_total"][d] = npair
    return res


def _fit(X, y):
    """Per row of X: slope through the origin on y, Pearson r, n (finite pairs)."""
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    ok = np.isfinite(X) & np.isfinite(y)[None, :]
    n = ok.sum(axis=1)
    Xf = np.where(ok, X, 0.0)
    Yf = np.where(ok, y[None, :], 0.0)
    sxy, syy, sxx = (Xf * Yf).sum(1), (Yf ** 2).sum(1), (Xf ** 2).sum(1)
    sx, sy = Xf.sum(1), Yf.sum(1)
    nn = np.maximum(n, 1)
    with quiet_block():
        beta = np.where((n >= 1) & (syy > 0), sxy / syy, np.nan)
        vx, vy = sxx - sx ** 2 / nn, syy - sy ** 2 / nn
        r = np.where((n >= 3) & (vx > 0) & (vy > 0), (sxy - sx * sy / nn) / np.sqrt(np.abs(vx * vy)), np.nan)
    return beta.astype(np.float32), r.astype(np.float32), n.astype(np.int32)


def pass3(ctx, v, wr):
    """Per used well of a drug-dose with a called token: one slope and r per line on the called tokens (and the
    uncorrected twin)."""
    N, L = ctx.N, ctx.L
    W, P = ctx.W, ctx.Pn
    pre = v.prefix
    out = {k: np.full((N, L), np.nan, dtype=np.float32) for k in ("beta", "rcor", "beta_uncorrected",
                                                                  "rcor_uncorrected")}
    bn = np.zeros((N, L), dtype=np.int32)
    n_sig = v.n_up + v.n_dn
    todo = sorted(int(w) for d, ii in enumerate(v.used) if n_sig[d] > 0 for w in ii)
    cp, lp, lrp = _p(ctx, f"{pre}/DD_call.npy"), _p(ctx, f"{pre}/DD_lfc.npy"), _p(ctx, f"{pre}/DD_lfc_raw.npy")
    ep, pbp = _p(ctx, f"{pre}/position_effect.npy"), _p(ctx, f"{FX}/plate_base.npy")
    cur_p, base_p = -1, None
    for w in todo:
        p = int(W.plate[w])
        if p != cur_p:
            base_p = _rows(pbp, p)
            cur_p = p
        d = int(W.dd[w])
        sig = np.flatnonzero(_rows(cp, d) != 0)
        if not sig.size:
            continue
        q0 = int(np.searchsorted(P.w, w, side="left"))
        q1 = int(np.searchsorted(P.w, w, side="right"))
        pidx = np.arange(q0, q1)
        if not pidx.size:
            continue
        c = read_profiles(ctx, pidx, ctx.token_of[sig])
        Y = log_cpm(c, P.tot[pidx])
        r1 = Y - base_p[P.line[pidx]][:, sig]
        r1c = r1 - ctx.shift[pidx][:, None]
        x = r1c - _rows(ep, w)[sig][None, :]
        b, r, n = _fit(x, _rows(lp, d)[sig])
        bu, ru, _ = _fit(r1, _rows(lrp, d)[sig])
        ln = P.line[pidx]
        out["beta"][w, ln], out["rcor"][w, ln], bn[w, ln] = b, r, n
        out["beta_uncorrected"][w, ln], out["rcor_uncorrected"][w, ln] = bu, ru
    for k, arr in out.items():
        wr.whole(f"{pre}/{k}.npy", arr)
    wr.whole(f"{pre}/beta_n.npy", bn)
    wr.whole(f"{pre}/DD_beta.npy", _pool_mean(out["beta"], v.used))
    wr.whole(f"{pre}/DD_rcor.npy", _pool_mean(out["rcor"], v.used))
    wr.whole(f"{pre}/DD_beta_uncorrected.npy", _pool_mean(out["beta_uncorrected"], v.used))
    wr.whole(f"{pre}/DD_rcor_uncorrected.npy", _pool_mean(out["rcor_uncorrected"], v.used))
    v.beta_n = bn


CTX_MEAN = ("cells_log2_vs_plate", "umi_per_cell_log2_vs_plate", "genes_per_cell_log2_vs_plate", "row_cells_log2",
            "row_umi_per_cell_log2", "row_genes_per_cell_log2", "cells_log2_minus_row", "composition_shift_log2")


def dd_table(ctx, v, rep):
    """drugdoses.parquet values of one view (flags column added later)."""
    dds = ctx.dds
    D = ctx.D
    W, cx = ctx.W, ctx.cx
    t = pd.DataFrame({"dd": dds["dd"].to_numpy(np.int32), "drug_rank": dds["drug_rank"].to_numpy(np.int32),
                      "drug": dds["drug"].to_numpy(dtype=object), "dose": dds["dose"].to_numpy(dtype=object),
                      "conc": dds["conc"].to_numpy(np.float64), "unit": dds["unit"].to_numpy(dtype=object),
                      "is_vehicle": dds["is_vehicle"].to_numpy(bool)})
    conc = t["conc"].to_numpy(np.float64)
    pl = np.full(D, -1, dtype=np.int16)
    n_all = np.zeros(D, np.int32)
    n_used = np.zeros(D, np.int32)
    n_pl = np.zeros(D, np.int16)
    for d in range(D):
        ii = np.flatnonzero(W.dd == d)
        n_all[d] = ii.size
        n_used[d] = v.used[d].size
        n_pl[d] = np.unique(W.plate[v.used[d]]).size
        if not np.isfinite(conc[d]) and ii.size:
            pl[d] = W.plate[ii[0]]
    t["plate"] = pl
    t["n_wells_all"] = n_all
    t["n_wells"] = n_used
    t["used_w"] = [np.asarray(ii, dtype=np.int32) for ii in v.used]
    t["n_plates"] = n_pl
    for c in CTX_MEAN:
        x = cx[c].to_numpy(np.float64)
        t[c] = [float(np.nanmean(x[ii])) if np.isfinite(x[ii]).any() else np.nan for ii in v.used]
    for c, src in (("cells_log2_vs_plate_max_used_well", "cells_log2_vs_plate"),
                   ("cells_log2_minus_row_max_used_well", "cells_log2_minus_row")):
        x = cx[src].to_numpy(np.float64)
        t[c] = [float(np.nanmax(x[ii])) if np.isfinite(x[ii]).any() else np.nan for ii in v.used]
    hd = np.full(D, np.nan)
    cl = t["cells_log2_vs_plate"].to_numpy(np.float64)
    dr = t["drug_rank"].to_numpy()
    for d in range(D):
        if not np.isfinite(conc[d]):
            continue
        m = (dr == dr[d]) & np.isfinite(conc) & (conc > conc[d]) & np.isfinite(cl)
        if m.any():
            hd[d] = float(cl[m].max())
    t["cells_log2_max_higher_dose"] = hd
    t["plate_factor_pass1"] = [float(np.mean(v.f1_w[ii])) if ii.size else np.nan for ii in v.used]
    t["plate_factor"] = [float(np.mean(v.f2_w[ii])) if ii.size else np.nan for ii in v.used]
    t["position_n_donors_mean"] = [float(np.mean(v.n_donors[ii])) if ii.size else np.nan for ii in v.used]
    t["n_genes_up"] = v.n_up.astype(np.int32)
    t["n_genes_down"] = v.n_dn.astype(np.int32)
    t["n_sig_genes"] = (v.n_up + v.n_dn).astype(np.int32)
    t["n_genes_up_unscaled"] = v.n_up_u.astype(np.int32)
    t["n_genes_down_unscaled"] = v.n_dn_u.astype(np.int32)
    t["n_sig_genes_unscaled"] = (v.n_up_u + v.n_dn_u).astype(np.int32)
    for k in ("replicate_r", "replicate_n_genes", "replicate_n_tied_beyond", "replicate_n_pairs",
              "replicate_n_pairs_total"):
        t[k] = rep[k]
    return t


def run_view(ctx, v, wr):
    log("  sweeps A-C" + (f" (view without plates {', '.join(ctx.plates['plate_label'].to_numpy()[v.excluded])})"
                          if len(v.excluded) else "") + " ...")
    sweeps(ctx, v, wr)
    abundance(ctx, v, wr)
    rep = replicate(ctx, v)
    pass3(ctx, v, wr)
    v.dd = dd_table(ctx, v, rep)
    return v


# ----------------------------------------------------------------------------- flag functions (10-core 3.9, 6)
def flag_genes(out, ctx):
    flags.write(out, "no_reads_in_source", ctx.reads_total == 0)
    t = flags.threshold("gene_pooled_cpm_lt_min", "min_cpm")
    with quiet_block():
        m = ctx.pooled < t
    flags.write(out, "gene_pooled_cpm_lt_min", m, {"pooled_cpm": ctx.pooled})


def flag_lines(out, ctx):
    nc = ctx.lines["n_cells"].to_numpy(np.int64)
    t = flags.threshold("line_cells_lt_min_line_cells", "min_line_cells")
    flags.write(out, "line_cells_lt_min_line_cells", nc < t, {"n_cells": nc})
    flags.write(out, "line_without_line_id", ctx.lines["no_line_id"].to_numpy(bool), {"n_cells": nc})
    med = float(np.median(nc)) if nc.size else np.nan
    frac = flags.threshold("line_cells_lt_frac_median_line", "frac")
    flags.write(out, "line_cells_lt_frac_median_line", nc < frac * med,
                {"n_cells": nc, "median_n_cells": np.full(nc.size, med)})
    ncg = ctx.n_comp_genes.astype(np.int32)
    flags.write(out, "line_composition_shift_not_computed", ncg < COMP_MIN_GENES,
                {"n_comp_genes": ncg, "comp_min_genes": np.full(ncg.size, COMP_MIN_GENES, dtype=np.int32)})


def flag_line_genes(out, ctx):
    frac = flags.threshold("line_cpm_lt_frac_median_line", "frac")
    with quiet_block():
        m = ctx.line_cpm < frac * ctx.med_line[None, :]
    flags.write(out, "line_cpm_lt_frac_median_line", m)
    flags.write(out, "line_no_reads", ctx.line_zero)


def flag_profiles(out, ctx):
    """Returns the threshold min_cells in effect (legacy info.json key)."""
    nc = ctx.profiles["n_cells"].to_numpy(np.int32)
    t = flags.threshold("profile_cells_lt_min_cells", "min_cells")
    flags.write(out, "profile_cells_lt_min_cells", nc < t, {"n_cells": nc})
    return {"min_cells": t}


def flag_wells(out, ctx, v):
    W, cx = ctx.W, ctx.cx
    cl = cx["cells_log2_vs_plate"].to_numpy(np.float64)
    low = flags.threshold("well_cells_lt_low_same_drug_gt_high", "low")
    high = flags.threshold("well_cells_lt_low_same_drug_gt_high", "high")
    mx = np.full(ctx.N, np.nan)
    for i in range(ctx.N):
        m = (W.drug == W.drug[i]) & (W.conc >= W.conc[i]) & np.isfinite(cl)
        m[i] = False
        if m.any():
            mx[i] = float(cl[m].max())
    with quiet_block():
        f = (cl < low) & (mx > high)
    flags.write(out, "well_cells_lt_low_same_drug_gt_high", f, {"cells_log2_vs_plate": cl, "max_other": mx})
    sm = W.sm
    flags.write(out, "well_position_tie", sm["slot_top_tied"].to_numpy(bool),
                {"slot_top_n": pd.to_numeric(sm["slot_top_n"]).fillna(0).to_numpy(np.int64)})
    pur = pd.to_numeric(sm["slot_purity"], errors="coerce").to_numpy(np.float64)
    t = flags.threshold("well_slot_purity_lt_min", "min_purity")
    with quiet_block():
        flags.write(out, "well_slot_purity_lt_min", pur < t, {"slot_purity": pur})
    flags.write(out, "well_position_donors_lt_min", v.n_donors < MIN_SLOT_WELLS,
                {"position_n_donors": v.n_donors.astype(np.int32),
                 "min_slot_wells": np.full(ctx.N, MIN_SLOT_WELLS, dtype=np.int32)})
    return {"failed": f}


def flag_well_genes(out, ctx, v):
    t = flags.threshold("well_gene_lines_lt_n_lines_min", "n_lines_min")
    m1 = np.zeros((ctx.N, ctx.G), dtype=bool)
    m2 = np.zeros((ctx.N, ctx.G), dtype=bool)
    nl_p, nu_p = _p(ctx, f"{FX}/W1_n_lines.npy"), _p(ctx, f"{FX}/position_n_donors_used.npy")
    can = (v.n_donors >= MIN_SLOT_WELLS)[:, None]
    for c0, cc in ctx.col_chunks:
        m1[:, c0:cc] = _cols(nl_p, c0, cc) < t
        m2[:, c0:cc] = can & (_cols(nu_p, c0, cc) < MIN_SLOT_WELLS)
    flags.write(out, "well_gene_lines_lt_n_lines_min", m1)
    del m1
    flags.write(out, "well_gene_position_donors_lt_min", m2)


def flag_well_lines(out, ctx, v):
    t = flags.threshold("well_line_fit_n_lt_min", "n_min")
    flags.write(out, "well_line_fit_n_lt_min", v.beta_n < t)


def _b(c, r, row_shift):
    r0 = np.where(np.isfinite(r), r, 0.0)
    return np.where(np.abs(r0) > row_shift, np.maximum(c, c - r0), c)


def flag_dds(out, ctx, v, vx=None):
    """Drug-dose flags (default view values). Returns the legacy units derived from the row_shift rule:
    cells_log2_beyond_row per well, cells_log2_best_well per dd."""
    t = v.dd
    D = ctx.D
    cells = t["cells_log2_vs_plate"].to_numpy(np.float64)
    row = t["row_cells_log2"].to_numpy(np.float64)
    higher = t["cells_log2_max_higher_dose"].to_numpy(np.float64)
    e = "dd_cells_lt_row_well_dose_rules"
    cmax, rs = flags.threshold(e, "cells_max"), flags.threshold(e, "row_shift")
    hmin, wmin = flags.threshold(e, "higher_min"), flags.threshold(e, "well_min")
    wc = ctx.cx["cells_log2_vs_plate"].to_numpy(np.float64)
    wr_ = ctx.cx["row_cells_log2"].to_numpy(np.float64)
    bw = _b(wc, wr_, rs)
    bmax = np.array([float(np.nanmax(bw[ii])) if np.isfinite(bw[ii]).any() else np.nan for ii in v.used])
    with quiet_block():
        rule = (cells < cmax) & (_b(cells, row, rs) < cmax) & ~(higher >= hmin) & ~(bmax >= wmin)
    flags.write(out, e, rule, {"cells": cells, "row": row, "b_well_max": bmax, "cells_higher": higher})
    cm2 = flags.threshold("dd_cells_lt_other", "cells_max")
    with quiet_block():
        flags.write(out, "dd_cells_lt_other", (cells < cm2) & ~rule, {"cells": cells})
    rs2 = flags.threshold("dd_plate_row_shift", "row_shift")
    rum = flags.threshold("dd_plate_row_shift", "row_umi_max")
    ru = t["row_umi_per_cell_log2"].to_numpy(np.float64)
    with quiet_block():
        flags.write(out, "dd_plate_row_shift", (np.abs(row) > rs2) | (ru < rum),
                    {"row_cells_log2": row, "row_umi_per_cell_log2": ru})
    gmax = flags.threshold("dd_umi_or_genes_per_cell_lt", "gpc_max")
    umax = flags.threshold("dd_umi_or_genes_per_cell_lt", "upc_max")
    gp = t["genes_per_cell_log2_vs_plate"].to_numpy(np.float64)
    up = t["umi_per_cell_log2_vs_plate"].to_numpy(np.float64)
    gr = np.nan_to_num(t["row_genes_per_cell_log2"].to_numpy(np.float64), nan=0.0)
    ur = np.nan_to_num(ru, nan=0.0)
    with quiet_block():
        m = ((gp < gmax) & (gp - gr < gmax)) | ((up < umax) & (up - ur < umax))
    flags.write(out, "dd_umi_or_genes_per_cell_lt", m, {"gpc": gp, "upc": up})
    smin = flags.threshold("dd_composition_shift_abs_ge", "shift_min")
    cs = t["composition_shift_log2"].to_numpy(np.float64)
    with quiet_block():
        flags.write(out, "dd_composition_shift_abs_ge", np.abs(cs) >= smin, {"composition_shift_log2": cs})
    fmax = flags.threshold("dd_plate_factor_gt", "factor_max")
    pf = t["plate_factor"].to_numpy(np.float64)
    with quiet_block():
        flags.write(out, "dd_plate_factor_gt", pf > fmax, {"plate_factor": pf})
    allx = vx.all_ex if vx is not None else np.zeros(D, dtype=bool)
    flags.write(out, "dd_all_wells_on_excluded_plates", allx, {"n_wells_all": t["n_wells_all"].to_numpy(np.int32)})
    wm = flags.read_mask(out, "well_position_donors_lt_min")
    nset = np.array([int(wm[ii].sum()) for ii in v.used], dtype=np.int32)
    flags.write(out, "dd_well_position_donors_lt_min", nset > 0, {"n_wells_set": nset})
    e = "dd_replicate_r_lt"
    mw, ms, rmax = flags.threshold(e, "min_wells"), flags.threshold(e, "min_sig"), flags.threshold(e, "r_max")
    rr = t["replicate_r"].to_numpy(np.float64)
    ns = t["n_sig_genes"].to_numpy(np.int32)
    nw = t["n_wells"].to_numpy(np.int32)
    with quiet_block():
        m = (nw >= mw) & (ns >= ms) & (rr < rmax)
    flags.write(out, e, m, {"replicate_r": rr, "n_sig_genes": ns, "n_wells": nw})
    mc = flags.threshold("dd_called_genes_lt_min", "min_called_genes")
    flags.write(out, "dd_called_genes_lt_min", ns < mc, {"n_sig_genes": ns})
    return {"cells_log2_beyond_row": bw, "cells_log2_best_well": bmax}


def flag_dd_genes(out, ctx, v):
    wm = flags.read_mask(out, "well_gene_position_donors_lt_min")
    m = np.zeros((ctx.D, ctx.G), dtype=bool)
    for d, ii in enumerate(v.used):
        if ii.size:
            m[d] = wm[ii].any(axis=0)
    del wm
    flags.write(out, "dd_gene_position_donors_lt_min", m)


def flag_plates(out, ctx):
    m = np.zeros(ctx.P, dtype=bool)
    m[ctx.excluded] = True
    flags.write(out, "plate_excluded_by_option", m)


def flag_vps(out, ctx, v):
    flags.write(out, "vp_plate_factor_no_peers", v.vp_n_peers == 0)


# ----------------------------------------------------------------------------- tables (10-core 3.10)
def genes_table(ctx, v):
    g = ctx.genes
    return pd.DataFrame({
        "col": g["col"].to_numpy(np.int32), "token_id": g["token_id"].to_numpy(np.int64),
        "symbol": g["symbol"].to_numpy(dtype=object), "ensembl_id": g["ensembl_id"].to_numpy(dtype=object),
        "reads_total": g["reads_total"].to_numpy(np.int64), "pooled_cpm": ctx.pooled.astype(np.float32),
        "median_line_cpm": ctx.med_line.astype(np.float32), "n_lines_with_reads": ctx.n_lines_reads,
        "n_comp_lines": ctx.n_comp_lines, "gene_center": v.c.astype(np.float32),
        "gene_scale": v.s.astype(np.float32), "gene_scale_source": v.src.astype(np.int8)})


def lines_table(ctx):
    P = ctx.Pn
    L = ctx.L
    n_w = np.zeros(L, dtype=np.int32)
    for li in range(L):
        n_w[li] = np.unique(P.w[P.line == li]).size
    return pd.DataFrame({
        "line": ctx.lines["line"].to_numpy(np.int16), "cell_line_id": ctx.lines["cell_line_id"].to_numpy(dtype=object),
        "no_line_id": ctx.lines["no_line_id"].to_numpy(bool), "n_cells": ctx.lines["n_cells"].to_numpy(np.int64),
        "n_profiles": np.bincount(P.line, minlength=L).astype(np.int32), "n_wells": n_w,
        "reads_total": ctx.lines["reads_total"].to_numpy(np.int64), "line_tot": ctx.line_tot.astype(np.float64),
        "n_comp_genes": ctx.n_comp_genes.astype(np.int32)})


def plates_table(ctx):
    W = ctx.W
    cells = ctx.cx["cells"].to_numpy(np.float64)
    return pd.DataFrame({
        "plate": ctx.plates["plate"].to_numpy(np.int16),
        "plate_label": ctx.plates["plate_label"].to_numpy(dtype=object),
        "n_wells": np.bincount(W.plate, minlength=ctx.P).astype(np.int32),
        "n_vehicle_wells": np.bincount(W.plate[W.veh], minlength=ctx.P).astype(np.int32),
        "n_cells": np.bincount(W.plate, weights=cells, minlength=ctx.P).astype(np.int64)})


def vps_table(ctx, v):
    VP = ctx.VP
    cand = ctx.cand_vps
    g_of_vp = np.full(VP, -1, dtype=np.int64)
    g_of_vp[cand] = np.arange(cand.size)
    gvp = ctx.group_vp
    g = np.where(gvp >= 0, g_of_vp[np.maximum(gvp, 0)], -1)
    has = g >= 0
    gi = np.maximum(g, 0)
    v.vp_n_peers = np.where(has, v.n_peers[gi] if cand.size else 0, 0).astype(np.int32)
    return pd.DataFrame({
        "vp": ctx.vps["vp"].to_numpy(np.int32), "plate": ctx.vps["plate"].to_numpy(np.int16),
        "conc": ctx.vps["conc"].to_numpy(np.float64), "dose": ctx.vps["dose"].to_numpy(dtype=object),
        "n_drug_wells": ctx.vps["n_drug_wells"].to_numpy(np.int32), "group_vp": gvp.astype(np.int32),
        "group_choice_tied": ctx.group_tied.astype(bool), "n_peer_groups": v.vp_n_peers,
        "factor_raw_pass1": np.where(has, v.raw1[gi] if cand.size else np.nan, np.nan).astype(np.float64),
        "factor_pass1": np.where(has, v.fac1[gi] if cand.size else 1.0, 1.0).astype(np.float64),
        "factor_raw": np.where(has, v.raw2[gi] if cand.size else np.nan, np.nan).astype(np.float64),
        "factor": np.where(has, v.fac2[gi] if cand.size else 1.0, 1.0).astype(np.float64)})


def wells_table(ctx, v):
    W, cx, sm = ctx.W, ctx.cx, ctx.W.sm
    P = ctx.Pn
    t = pd.DataFrame({
        "w": np.arange(ctx.N, dtype=np.int32), "sample": W.sample, "plate": W.plate.astype(np.int16),
        "slot": W.slot.astype(np.int16), "well": np.array([tl.well_of_slot(s) for s in W.slot], dtype=object),
        "drug_rank": W.drug.astype(np.int32), "dd": W.dd.astype(np.int32), "vp": W.vp.astype(np.int32),
        "group_vp": ctx.group_vp[W.vp].astype(np.int32), "is_vehicle": W.veh.astype(bool),
        "conc": W.conc.astype(np.float64), "conc_source": W.conc_source.astype(np.float64),
        "unit": sm["unit"].fillna("").astype(str).to_numpy(dtype=object),
        "n_conc_pairs": pd.to_numeric(sm["n_conc_pairs"]).fillna(0).to_numpy(np.int16),
        "conc_pairs": sm["conc_pairs"].fillna("").astype(str).to_numpy(dtype=object),
        "n_cells": cx["cells"].to_numpy(np.int64),
        "n_profiles": np.bincount(P.w, minlength=ctx.N).astype(np.int16)})
    for c in ("umi_per_cell", "genes_per_cell", "cells_log2_vs_plate", "umi_per_cell_log2_vs_plate",
              "genes_per_cell_log2_vs_plate", "row_cells_log2", "row_umi_per_cell_log2", "row_genes_per_cell_log2"):
        t[c] = cx[c].to_numpy(np.float64)
    t["n_row_peers"] = cx["n_row_peers"].to_numpy(np.int16)
    t["cells_log2_minus_row"] = cx["cells_log2_minus_row"].to_numpy(np.float64)
    t["composition_shift_log2"] = cx["composition_shift_log2"].to_numpy(np.float64)
    t["slot_purity"] = pd.to_numeric(sm["slot_purity"], errors="coerce").to_numpy(np.float64)
    t["slot_top_tied"] = sm["slot_top_tied"].to_numpy(bool)
    t["position_n_donors"] = v.n_donors.astype(np.int32)
    t["position_n_donors_used_median"] = v.n_used_median.astype(np.float64)
    t["plate_factor_pass1"] = v.f1_w.astype(np.float32)
    t["plate_factor"] = v.f2_w.astype(np.float32)
    t["used_in_dd"] = v.used_w.astype(bool)
    return t


def comp_table(ctx):
    P = ctx.Pn
    pr = ctx.profiles
    return pd.DataFrame({
        "profile": pr["profile"].to_numpy(np.int32), "w": pr["w"].to_numpy(np.int32),
        "line": pr["line"].to_numpy(np.int16), "sample": ctx.W.sample[P.w],
        "cell_line_id": ctx.lines["cell_line_id"].to_numpy(dtype=object)[P.line],
        "n_cells": pr["n_cells"].to_numpy(np.int32), "total_counts": P.tc.astype(np.float64),
        "n_genes": P.ng.astype(np.int64), "shift_log2": ctx.shift.astype(np.float32)})


def write_flag_units(out, ctx, views, extra):
    """The flag-text columns of the stage's tables (flags.ids_column of the final masks), the legacy units derived
    from flags (10-core 3.11) and info.json["flag_counts"]."""
    masks = {}
    for f in flags.ids(stage="effects"):
        if len(flags.entry(f).level) == 1:          # the tables' flag-text columns: one-axis flags only
            masks[f] = flags.read_mask(out, f)
    counts = {f: int(flags.read_mask(out, f).sum()) for f in flags.ids(stage="effects")}
    v0 = views[0]
    for v in views:
        pre = v.prefix
        for rel, df, level in (("genes.parquet", genes_table(ctx, v), ("gene",)),
                               ("wells.parquet", wells_table(ctx, v), ("well",)),
                               ("drugdoses.parquet", v.dd, ("dd",)), ("vps.parquet", vps_table(ctx, v), ("vp",))):
            df = df.copy()
            df["flags"] = flags.ids_column({f: masks[f] for f in flags.ids(stage="effects", level=level)})
            common.write_table(df, out, f"{pre}/{rel}")
    for rel, df, level in (("lines.parquet", lines_table(ctx), ("line",)), ("plates.parquet", plates_table(ctx),
                                                                            ("plate",)),
                           ("composition_shift.parquet", comp_table(ctx), ("profile",))):
        df["flags"] = flags.ids_column({f: masks[f] for f in flags.ids(stage="effects", level=level)})
        common.write_table(df, out, f"{FX}/{rel}")
    # legacy views (until their readers convert); symbol and label from the key table's whole ';'-joined values, as
    # tables' genes label (20-tables 2.6): no part of a token's several symbols is chosen by its text (tables--6)
    g = ctx.genes
    sym = g["symbol"].fillna("").astype(str).to_numpy(dtype=object)
    ens = g["ensembl_id"].fillna("").astype(str).to_numpy(dtype=object)
    dup = pd.Series(sym).duplicated(keep=False).to_numpy() & (sym != "")
    label = np.array([f"{s} ({e})" if d else (s if s else f"token {t}")
                      for s, e, d, t in zip(sym, ens, dup, g["token_id"].to_numpy())], dtype=object)
    # legacy 'expressed': not below the median-line fraction and not without reads in the line (a token without reads
    # is expressed in no line; e1e107c had no column without reads)
    expr = ~(flags.read_mask(out, "line_cpm_lt_frac_median_line") | flags.read_mask(out, "line_no_reads"))
    common.write_table(pd.DataFrame({
        "col": g["col"].to_numpy(np.int32), "kind": np.full(ctx.G, "gene", dtype=object),
        "token": g["token_id"].to_numpy(np.int64),
        "symbol": np.array([s if s else f"token {t}" for s, t in zip(sym, g["token_id"].to_numpy())], dtype=object),
        "label": label,
        "pooled_cpm": ctx.pooled.astype(np.float32), "median_line_cpm": ctx.med_line.astype(np.float32),
        "n_lines_expressing": expr.sum(axis=0).astype(np.int32)}), out, f"{FX}/genes.csv")
    common.write_array(expr, out, f"{FX}/expr_mask.npy")
    common.write_array(flags.read_mask(out, "well_gene_position_donors_lt_min"), out, f"{FX}/posunc.npy")
    common.write_array(flags.read_mask(out, "dd_gene_position_donors_lt_min"), out, f"{FX}/DD_posunc.npy")
    W, cx, sm = ctx.W, ctx.cx, ctx.W.sm
    plate_lab = ctx.plates["plate_label"].to_numpy(dtype=object)
    excl = flags.read_mask(out, "plate_excluded_by_option")
    notcorr = flags.read_mask(out, "well_position_donors_lt_min")
    vps = vps_table(ctx, v0)
    dd_dose = ctx.dds["dose"].to_numpy(dtype=object)
    wl = pd.DataFrame({
        "dd": W.dd.astype(np.int32), "vp": W.vp.astype(np.int32),
        "sample": W.sample, "plate": plate_lab[W.plate], "drug": ctx.drugs["drug"].to_numpy(dtype=object)[W.drug],
        "n_cells": cx["cells"].to_numpy(np.int64), "is_dmso": W.veh.astype(bool), "conc": W.conc.astype(np.float64),
        "unit": sm["unit"].fillna("").astype(str).to_numpy(dtype=object)})
    for c in ("mean_gene_count", "mean_tscp_count", "mean_pcnt_mito"):
        wl[c] = pd.to_numeric(sm[c], errors="coerce").to_numpy(np.float64)
    wl["slot"] = np.where(W.slot >= 0, W.slot + 1.0, np.nan)
    wl["slot_purity"] = pd.to_numeric(sm["slot_purity"], errors="coerce").to_numpy(np.float64)
    wl["well"] = np.array([tl.well_of_slot(s) for s in W.slot], dtype=object)
    wl["dose"] = dd_dose[W.dd]
    wl["cells"] = cx["cells"].to_numpy(np.float64)
    for c in ("umi_per_cell", "genes_per_cell", "cells_log2_vs_plate", "umi_per_cell_log2_vs_plate",
              "genes_per_cell_log2_vs_plate", "row_cells_log2", "row_umi_per_cell_log2", "row_genes_per_cell_log2"):
        wl[c] = cx[c].to_numpy(np.float64)
    wl["cells_log2_beyond_row"] = extra["cells_log2_beyond_row"]
    wl["composition_shift_log2"] = cx["composition_shift_log2"].to_numpy(np.float64)
    wl["unreliable_plate"] = excl[W.plate]
    wl["position_wells_used"] = v0.n_donors.astype(np.int32)
    wl["position_donors_used_median"] = v0.n_used_median.astype(np.float64)
    wl["position_not_correctable"] = notcorr.astype(bool)
    wl["plate_scale_group_id"] = ctx.group_vp[W.vp].astype(np.int32)
    wl["plate_scale_pass1"] = v0.f1_w.astype(np.float64)
    wl["plate_scale"] = v0.f2_w.astype(np.float64)
    wl["drugdose_row"] = np.where(W.veh, -1, W.dd).astype(np.int32)
    wl["used_in_drugdose"] = (~W.veh & v0.used_w).astype(bool)
    common.write_table(wl, out, f"{FX}/wells.csv")
    t = v0.dd
    vx = views[1] if len(views) > 1 else None
    well_name = wl["well"].to_numpy(dtype=object)
    ddf = flags.ids_column({f: flags.read_mask(out, f) for f in flags.ids(stage="effects", level=("dd",))})
    used_l = vx.used if vx is not None else v0.used
    dl = pd.DataFrame({
        "drug": t["drug"].to_numpy(dtype=object), "dose": t["dose"].to_numpy(dtype=object),
        "conc": t["conc"].to_numpy(np.float64), "n_wells": t["n_wells"].to_numpy(np.int32),
        "n_wells_all": t["n_wells_all"].to_numpy(np.int32),
        "wells": [",".join(sorted({str(well_name[i]) for i in ii})) for ii in v0.used],
        "plates": [",".join(str(plate_lab[p]) for p in np.unique(W.plate[np.asarray(ii, dtype=np.int64)]))
                   for ii in v0.used],                      # plate order (label-free, A1), not label order
        "wells_left_out": [",".join(f"{plate_lab[W.plate[i]]}:{well_name[i]}"
                                    for i in np.setdiff1d(np.flatnonzero(W.dd == d), used_l[d]))
                           for d in range(ctx.D)],
        "unreliable_plate_only": flags.read_mask(out, "dd_all_wells_on_excluded_plates").astype(bool)})
    for c in ("cells_log2_vs_plate", "umi_per_cell_log2_vs_plate", "genes_per_cell_log2_vs_plate", "row_cells_log2",
              "row_umi_per_cell_log2", "row_genes_per_cell_log2", "composition_shift_log2"):
        dl[c] = t[c].to_numpy(np.float64)
    dl["cells_log2_best_well"] = extra["cells_log2_best_well"]
    dl["cells_log2_best_higher_dose"] = t["cells_log2_max_higher_dose"].to_numpy(np.float64)
    dl["plate_scale"] = t["plate_factor"].to_numpy(np.float64)
    dl["position_wells_used"] = t["position_n_donors_mean"].to_numpy(np.float64)
    dl["position_not_correctable"] = flags.read_mask(out, "dd_well_position_donors_lt_min").astype(bool)
    dl["flags"] = np.array([s.replace(";", "; ") for s in ddf], dtype=object)
    for c in ("n_genes_up", "n_genes_down", "n_sig_genes"):
        dl[c] = t[c].to_numpy(np.int32)
    dl["replicate_r"] = t["replicate_r"].to_numpy(np.float64)
    common.write_table(dl, out, f"{FX}/drugdose.csv")
    lt = lines_table(ctx)
    cl_meta = _line_labels(ctx)
    prof_ok = ~flags.read_mask(out, "profile_cells_lt_min_cells")
    usable = np.bincount(ctx.Pn.line[prof_ok], minlength=ctx.L).astype(np.int64)
    common.write_table(pd.DataFrame({
        "cell_line_id": lt["cell_line_id"].to_numpy(dtype=object),
        "cell_name": cl_meta[0], "Cell_ID_DepMap": cl_meta[1], "drivers": np.full(ctx.L, "", dtype=object),
        "n_cells_total": lt["n_cells"].to_numpy(np.int64),
        "in_growth_analysis": ~flags.read_mask(out, "line_cells_lt_frac_median_line"),
        "wells_usable": usable, "pct_wells_usable": 100.0 * usable / max(ctx.N, 1)}), out, f"{FX}/lines.csv")
    common.write_table(pd.DataFrame({"plate": plate_lab}), out, f"{FX}/plates.csv")
    gvp = ctx.group_vp
    vdose = ctx.vps["dose"].to_numpy(dtype=object)
    vplate = ctx.vps["plate"].to_numpy(np.int64)
    nwv = ctx.vps["n_drug_wells"].to_numpy(np.int64)
    common.write_table(pd.DataFrame({
        "plate": plate_lab[vplate], "dose": vdose, "n_wells": nwv.astype(np.int32),
        "factor_raw": vps["factor_raw"].to_numpy(np.float64), "factor": vps["factor"].to_numpy(np.float64),
        "conc": ctx.vps["conc"].to_numpy(np.float64),
        "group": np.array([f"{plate_lab[vplate[gv]]} {vdose[gv]}" if gv >= 0 else "" for gv in gvp], dtype=object),
        "group_n_wells": np.array([int(nwv[gvp == gv].sum()) if gv >= 0 else 0 for gv in gvp], dtype=np.int32),
        "n_peer_groups": vps["n_peer_groups"].to_numpy(np.int32),
        "factor_raw_pass1": vps["factor_raw_pass1"].to_numpy(np.float64),
        "factor_pass1": vps["factor_pass1"].to_numpy(np.float64), "unreliable_plate": excl[vplate]}),
        out, f"{FX}/plate_scale.csv")
    fw = flags.read_mask(out, "well_cells_lt_low_same_drug_gt_high")
    common.write_table(pd.DataFrame({
        "sample": W.sample[fw], "plate": plate_lab[W.plate[fw]], "well": well_name[fw],
        "drug": ctx.drugs["drug"].to_numpy(dtype=object)[W.drug[fw]], "n_cells": cx["cells"].to_numpy(np.int64)[fw],
        "conc": W.conc[fw].astype(np.float64),
        "cells_log2_vs_plate": cx["cells_log2_vs_plate"].to_numpy(np.float64)[fw]}), out, f"{FX}/failed_wells.csv")
    return counts


def _line_labels(ctx):
    """cell_name and Cell_ID_DepMap of each line from the cell-line metadata ('' when absent; labels of the legacy
    lines.csv only)."""
    ids = ctx.lines["cell_line_id"].to_numpy(dtype=object)
    name = np.full(len(ids), "", dtype=object)
    dep = np.full(len(ids), "", dtype=object)
    idx = common.read_json(os.path.join(ctx.atl, "file_index.json")) or {}
    cl, _ = tl.read_tables_checked(idx.get("cell_line") or [], ["Cell_ID_Cellosaur", "cell_name", "Cell_ID_DepMap"])
    if cl is None or "Cell_ID_Cellosaur" not in cl:
        return name, dep
    cl = cl.drop_duplicates("Cell_ID_Cellosaur").set_index(cl.drop_duplicates("Cell_ID_Cellosaur")[
        "Cell_ID_Cellosaur"].astype(str))
    for dest, c in ((name, "cell_name"), (dep, "Cell_ID_DepMap")):
        if c in cl:
            s = cl[c].reindex(ids)
            dest[:] = [x if isinstance(x, str) else "" for x in s.to_numpy(dtype=object)]
    return name, dep


# ----------------------------------------------------------------------------- the stage (C2.4)
def _excluded(ctx, spec):
    """Plate indices named by --exclude-plates (comma-separated labels; '', none, no: none)."""
    if spec is None:
        return []
    names = [x.strip() for x in str(spec).split(",") if x.strip()]
    if not names or [n.lower() for n in names] in (["none"], ["no"]):
        return []
    labels = list(ctx.plates["plate_label"].astype(str))
    low = {lab.lower(): i for i, lab in enumerate(labels)}
    res, miss = [], []
    for n in names:
        if n in labels:
            res.append(labels.index(n))
        elif n.lower() in low:
            res.append(low[n.lower()])
        else:
            miss.append(n)
    if miss:
        raise SystemExit(f"effects: --exclude-plates names {', '.join(miss)}, which no plate of the build has "
                         f"(plates: {', '.join(sorted(labels))})")
    return sorted(set(res))


def _info(ctx, extra=None):
    bi = ctx.bi
    info = {"dims": {k: int(getattr(ctx.dims, k)) for k in common.DIM_NAMES},
            "vehicle": ctx.vrec,
            "exclude_plates": [str(x) for x in ctx.plates["plate_label"].to_numpy(dtype=object)[ctx.excluded]],
            "build": {"partial": bool(bi.get("partial", False)), "n_files": int(bi.get("n_files", 0) or 0),
                      "n_files_expected": int(bi.get("n_files_expected", 0) or 0),
                      "limit_files": int(bi.get("limit_files", 0) or 0),
                      "file_list_source": str(bi.get("file_list_source", "")),
                      "n_files_missing": int(bi.get("n_files_missing", 0) or 0)},
            "n_zero_read_tokens": int(np.sum(ctx.reads_total == 0)),
            "n_no_line_id_cells": int(ctx.lines["n_cells"].to_numpy()[ctx.lines["no_line_id"].to_numpy(bool)].sum()),
            "n_tokens_metadata_conflict": int(ctx.n_tokens_metadata_conflict),
            "metadata_columns_missing": dict(ctx.gene_meta_missing)}
    info.update(extra or {})
    return info


def run_stage(out, opts) -> dict:
    """The effects stage: removes complete.json (and OUT/atlas_bundle.zip) first, computes and writes every output of
    10-core 3.10-3.11, writes complete.json last. Returns the record cli puts into the stamp."""
    fxd = os.path.join(out, "atlas", "effects")
    os.makedirs(fxd, exist_ok=True)
    for f in (os.path.join(fxd, "complete.json"), os.path.join(out, "atlas_bundle.zip")):
        if os.path.exists(f):
            common.remove_file(f)
    ctx = pass1(out, opts)
    ctx.excluded = _excluded(ctx, getattr(opts, "exclude_plates", None))
    common.write_json(_info(ctx), os.path.join(fxd, "info.json"))      # dims first: the axis sizes of the writers
    wr = Writer(out)
    wr.whole(f"{FX}/line_cpm.npy", ctx.line_cpm)
    try:
        pass2(ctx, wr)
        ctx.group_vp, ctx.group_tied, ctx.cand_vps = plate_groups(ctx)
        ctx.donors = donor_groups(ctx)
        views = [run_view(ctx, make_view(ctx, []), wr)]
        if ctx.excluded:
            views.append(run_view(ctx, make_view(ctx, ctx.excluded), wr))
    except BaseException:
        wr.abort()
        raise
    v0 = views[0]
    vps_table(ctx, v0)
    log("  flags ...")
    flag_genes(out, ctx)
    flag_lines(out, ctx)
    flag_line_genes(out, ctx)
    rec = flag_profiles(out, ctx)
    flag_wells(out, ctx, v0)
    flag_well_genes(out, ctx, v0)
    flag_well_lines(out, ctx, v0)
    flag_plates(out, ctx)
    flag_vps(out, ctx, v0)
    extra = flag_dds(out, ctx, v0, views[1] if len(views) > 1 else None)
    flag_dd_genes(out, ctx, v0)
    counts = write_flag_units(out, ctx, views, extra)
    src = v0.src
    info = _info(ctx, {
        "nonfinite": wr.report(FX),
        "scale_source_counts": {str(k): int(np.sum(src == k)) for k in (0, 1, 2)},
        "flag_counts": counts, "min_cells": rec["min_cells"],
        "unreliable_plates": [str(x) for x in ctx.plates["plate_label"].to_numpy(dtype=object)[ctx.excluded]],
        "comp_min_cpm": COMP_MIN_CPM, "comp_min_genes": COMP_MIN_GENES, "pos_clean_z": POS_DONOR_Z,
        "plate_scale_min_wells": PLATE_SCALE_MIN_WELLS, "method_version": VERSION})
    info.update(common.stage_records("effects"))
    common.write_json(info, os.path.join(fxd, "info.json"))
    from . import schema
    readme = schema.readme("effects")
    tl.write_text_atomic(os.path.join(fxd, "README.md"), readme)
    common.write_json({"version": VERSION, "exclude_plates": info["exclude_plates"]},
                      os.path.join(fxd, "complete.json"))
    log(f"Effects done: {ctx.G:,} tokens x {ctx.D:,} drug-doses x {ctx.L} lines -> {common.printable(fxd)}")
    return {"dims": info["dims"], "n_zero_read_tokens": info["n_zero_read_tokens"],
            "n_no_line_id_cells": info["n_no_line_id_cells"], "vehicle_labels": int(ctx.vrec["n_labels"]),
            "exclude_plates": info["exclude_plates"]}


def need(dims, opts) -> common.Need:
    """Memory and disk of effects at dims (10-core 3.14)."""
    G, N, L, D, P, NP, VP = (int(dims.G), int(dims.N), int(dims.L), int(dims.D), int(dims.P), int(dims.NP),
                             int(dims.VP))
    Wp = math.ceil(N / max(P, 1))
    holds = {"modules imported (numpy, pandas, pyarrow)": 0.150, "profile and well tables": (NP * 96 + N * 400) / 1e9,
             "line_sum (pass 1)": L * G * 8 / 1e9,
             "line_cpm, pooled, median, comp counts": (L * G * 4 + 4 * G * 8) / 1e9,
             "group arrays (mad1, ratio1, ratio2, FG)": 4 * VP * G * 4 / 1e9,
             "largest step: flag step (dense (well, gene) computed and final mask) or pass 2a (Y, residuals, "
             "base and offsets of one plate and line)": max(2 * N * G, Wp * G * 24 + L * G * 4) / 1e9}
    f4 = 4
    disk = {}
    for a in ("W1", "W1_raw", "position_effect", "W2", "Z", "Z_unscaled"):
        disk[f"{FX}/{a}.npy"] = N * G * f4
    for a in ("W1_n_lines", "position_n_donors_used"):
        disk[f"{FX}/{a}.npy"] = N * G * 2
    for a in DD_ARRAYS:
        disk[f"{FX}/{a}.npy"] = D * G * f4
    for a in ("DD_call", "DD_call_unscaled"):
        disk[f"{FX}/{a}.npy"] = D * G
    disk[f"{FX}/plate_base.npy"] = P * L * G * f4
    for a in ("plate_scale_gene", "plate_ratio_gene", "plate_ratio_gene_pass1"):
        disk[f"{FX}/{a}.npy"] = VP * G * f4
    disk[f"{FX}/slot_median.npy"] = 96 * G * f4
    disk[f"{FX}/plate_offset.npy"] = P * G * f4
    disk[f"{FX}/line_cpm.npy"] = L * G * f4
    disk[f"{FX}/posunc.npy"] = N * G
    disk[f"{FX}/DD_posunc.npy"] = D * G
    disk[f"{FX}/expr_mask.npy"] = L * G
    for a in ("A", "A2", "zA", "VA", "zA_uncorrected", "beta", "rcor", "beta_uncorrected", "rcor_uncorrected",
              "beta_n", "DD_A", "DD_A_uncorrected", "DD_Az", "DD_Az_uncorrected", "DD_beta", "DD_rcor",
              "DD_beta_uncorrected", "DD_rcor_uncorrected"):
        disk[f"{FX}/{a}.npy"] = (N if not a.startswith("DD_") else D) * L * f4
    for k in list(disk):
        disk[k] += tl.NPY_HEADER
    disk.update(tl.flag_disk_bytes("effects", dims))
    # tables, keys, legacy CSV views, info, README (bytes per row measured on the seed-0 fixture; parquet files
    # carry about 4 kB of schema and footer)
    pqf = tl.RECORD_FIXED
    disk.update({f"{FX}/composition_shift.parquet": NP * 26 + pqf, f"{FX}/drugdose.csv": D * 340,
                 f"{FX}/drugdoses.parquet": D * 230 + 2 * pqf, f"{FX}/failed_wells.csv": N * 40 + 200,
                 f"{FX}/genes.csv": G * 60, f"{FX}/genes.parquet": G * 62 + pqf, f"{FX}/lines.csv": L * 70,
                 f"{FX}/lines.parquet": L * 370 + pqf, f"{FX}/plate_scale.csv": VP * 115,
                 f"{FX}/plates.csv": P * 10 + 50,
                 f"{FX}/plates.parquet": P * 560 + pqf, f"{FX}/vps.parquet": VP * 410 + pqf, f"{FX}/wells.csv": N * 400,
                 f"{FX}/wells.parquet": N * 120 + pqf,
                 f"{FX}/keys/*.parquet": (NP * 23 + G * 70 + N * 62 + D * 82 + int(dims.DR) * 110 + L * 350 + P * 650
                                          + VP * 200 + 8 * pqf),
                 f"{FX}/info.json": 12_000, f"{FX}/README.md": 100_000, f"{FX}/complete.json": 100})
    if getattr(opts, "exclude_plates", None):
        disk[f"{XV}/*"] = (4 * N * G * f4 + N * G * 2 + 18 * D * G * f4 + 2 * D * G + 3 * VP * G * f4
                           + 15 * max(N, D) * L * f4 + 10_000_000)
    tmp = {f"tmp:{FX}/W2_pass1.npy.tmp": N * G * f4}
    notes = [f"largest working set of the other steps (pass 2a): {(Wp * G * 24 + L * G * 4) / 1e9:.3f} GB",
             "chunk sizes grow with --memory-gb (common.chunk_size)"]
    return common.Need(stage="effects", mem_holds=holds, disk_bytes=disk, tmp_bytes=tmp, notes=notes)


# ----------------------------------------------------------------------------- API of the xref part (3.12)
def token_set_need(dims, n_sets: int, memory_gb: float) -> dict:
    """Holds of token_set_effects at the smallest chunk, in bytes, by name."""
    N, L, D, P, NP, VP = (int(dims.N), int(dims.L), int(dims.D), int(dims.P), int(dims.NP), int(dims.VP))
    Wp = math.ceil(N / max(P, 1))
    return {"set profile sums": NP * int(n_sets) * 4, "Y and base per (plate, line)": Wp * L * 4 * 3,
            "saved donor and factor tables": N * 96 + VP * 8, "returned arrays": int(n_sets) * (6 * N + 9 * D) * 4,
            "row blocks of the group files (each group read once for every set)": 2 * tl.ROW_READ_BYTES}


def token_set_effects(out: str, sets: dict, memory_gb: float) -> dict:
    """For each named set of token ids, the summed-token column through the pipeline of 3.3-3.7 with the saved
    composition shifts, donor rules, groups and pass factors: W1, W1_raw, Z, Z_unscaled (N per set), DD_lfc,
    DD_lfc_W0, DD_lfc_raw, DD_z, DD_z_unscaled, DD_log10_pup, DD_log10_pdn, DD_log10_qup, DD_log10_qdn (D per set).
    Writes nothing; reads only atlas/."""
    import types as _t
    ctx = _t.SimpleNamespace(out=out, atl=os.path.join(out, "atlas"), pb=os.path.join(out, "atlas", "pseudobulk"))
    gk = keys.read(out, "gene", ["col", "token_id"])
    G = len(gk)
    prof = keys.read(out, "profile")
    wells = pd.read_parquet(_p(ctx, f"{FX}/wells.parquet"))
    vps = pd.read_parquet(_p(ctx, f"{FX}/vps.parquet"))
    comp = pd.read_parquet(_p(ctx, f"{FX}/composition_shift.parquet"), columns=["profile", "total_counts",
                                                                                 "shift_log2"])
    N, NP = len(wells), len(prof)
    L = int(keys.read(out, "line", ["line"])["line"].size)
    D = int(keys.read(out, "dd", ["dd"])["dd"].size)
    # profile parts: the group-file rows of each profile (as pass 1)
    gidx = common.read_json(os.path.join(ctx.pb, "group_index.json")) or {}
    pr = _read_csvs(ctx.pb, len(gidx), "_profiles.csv", {"sample": str, "cell_line_id": str})
    lk = keys.read(out, "line", ["line", "cell_line_id"])
    li = pd.Index(lk["cell_line_id"].astype(str)).get_indexer(pr["cell_line_id"].astype(str))
    wi = pd.Index(wells["sample"].astype(str)).get_indexer(pr["sample"].astype(str))
    pkey = pd.Index(pd.Series(list(zip(prof["w"].to_numpy(np.int64), prof["line"].to_numpy(np.int64))),
                              dtype=object))
    part_prof = pkey.get_indexer(pd.Series(list(zip(wi, li)), dtype=object)).astype(np.int64)
    pw, pl = prof["w"].to_numpy(np.int64), prof["line"].to_numpy(np.int64)
    tot = comp["total_counts"].to_numpy(np.float64)
    shift = comp["shift_log2"].to_numpy(np.float32)
    plate = wells["plate"].to_numpy(np.int64)
    veh = wells["is_vehicle"].to_numpy(bool)
    slot = wells["slot"].to_numpy(np.int64)
    drug = wells["drug_rank"].to_numpy(np.int64)
    W = _t.SimpleNamespace(veh=veh, slot=slot, drug=drug)
    gctx = _t.SimpleNamespace(W=W, N=N)
    donors = donor_groups(gctx)
    ref = np.flatnonzero(~veh)
    dd_of = wells["dd"].to_numpy(np.int64)
    used = [np.flatnonzero(dd_of == d) for d in range(D)]
    gvp = wells["group_vp"].to_numpy(np.int64)
    vp_of = wells["vp"].to_numpy(np.int64)
    f1 = wells["plate_factor_pass1"].to_numpy(np.float64)
    vfac = vps["factor"].to_numpy(np.float64)
    cand = np.flatnonzero(vps["group_vp"].to_numpy(np.int64) == vps["vp"].to_numpy(np.int64))
    vp_plate = vps["plate"].to_numpy(np.int64)
    vp_conc = vps["conc"].to_numpy(np.float64)
    peers = [np.asarray([h for h, u in enumerate(cand) if vp_plate[u] != vp_plate[c_] and vp_conc[u] == vp_conc[c_]],
                        dtype=np.int64) for c_ in cand]
    g_of_vp = np.full(len(vps), -1, dtype=np.int64)
    g_of_vp[cand] = np.arange(cand.size)
    gw = np.where(gvp >= 0, g_of_vp[np.maximum(gvp, 0)], -1)
    cand_rows = [np.flatnonzero((gw == g) & ~veh) for g in range(cand.size)]
    pbase_tok = None
    res = {}
    names = list(sets)
    set_toks = [np.asarray(sets[n], dtype=np.int64) for n in names]
    S = np.zeros((NP, len(names)), dtype=np.float32)          # every set's profile sums from one read of each group
    gid_of, row_of = pr["gid"].to_numpy(), pr["row"].to_numpy()
    for gid in np.unique(gid_of):
        sel = np.flatnonzero(gid_of == gid)
        sel = sel[np.argsort(row_of[sel], kind="stable")]
        for i, j, blk in tl.iter_npy_rows(os.path.join(ctx.pb, f"group{int(gid):03d}.npy"), row_of[sel]):
            for si, toks in enumerate(set_toks):
                np.add.at(S[:, si], part_prof[sel[i:j]], blk[:, toks].sum(axis=1, dtype=np.float32))
    for si, name in enumerate(names):
        s = S[:, si:si + 1]
        Y = log_cpm(s, tot)[:, 0]
        Y3 = np.full((N, L), np.nan, dtype=np.float32)
        Y3[pw, pl] = Y
        base = np.full((int(plate.max()) + 1 if N else 0, L), np.nan, dtype=np.float32)
        for p in range(base.shape[0]):
            m = (plate == p) & ~veh
            base[p] = nanmedian_ax(Y3[m], 0)
        r1 = Y3 - base[plate]
        sh = np.zeros((N, L), dtype=np.float32)
        sh[pw, pl] = shift
        r1c = r1 - sh
        W1 = nanmedian_ax(r1c, 1).astype(np.float32)[:, None]
        W1r = nanmedian_ax(r1, 1).astype(np.float32)[:, None]
        eff1, _, _ = loo(W1, donors, N)
        W2a = (W1 - eff1).astype(np.float32)
        c1, s1, _ = tl.robust_center_scale(W2a, ref)
        with quiet_block():
            clean = np.abs((W2a - c1) / (s1 * f1[:, None])) < POS_DONOR_Z
        eff, _, _ = loo(W1, donors, N, clean)
        W2 = (W1 - eff).astype(np.float32)
        c2, s2, _ = tl.robust_center_scale(W2, ref)
        ratio = _ratios(_group_mad(W2, c2, cand_rows), peers)
        FGw = np.ones(N, dtype=np.float64)
        for w in range(N):
            if gvp[w] >= 0:
                g = g_of_vp[gvp[w]]
                r = ratio[g, 0]
                FGw[w] = max(vfac[vp_of[w]], r / PLATE_SCALE_BAND) if np.isfinite(r) else vfac[vp_of[w]]
        with quiet_block():
            Zu = ((W2 - c2) / s2).astype(np.float32)
            Z = (Zu / FGw.astype(np.float32)[:, None]).astype(np.float32)
        r = {"W1": W1[:, 0], "W1_raw": W1r[:, 0], "Z": Z[:, 0], "Z_unscaled": Zu[:, 0],
             "DD_lfc": _pool_mean(W2, used)[:, 0], "DD_lfc_W0": _pool_mean(W1, used)[:, 0],
             "DD_lfc_raw": _pool_mean(W1r, used)[:, 0], "DD_z": _pool_z(Z, used)[:, 0],
             "DD_z_unscaled": _pool_z(Zu, used)[:, 0]}
        lpu, lpd, lqu, lqd = _tests(r["DD_z"][:, None])
        r.update({"DD_log10_pup": lpu[:, 0].astype(np.float32), "DD_log10_pdn": lpd[:, 0].astype(np.float32),
                  "DD_log10_qup": lqu[:, 0].astype(np.float32), "DD_log10_qdn": lqd[:, 0].astype(np.float32)})
        res[name] = r
    _ = (pbase_tok, G, memory_gb)
    return res


# ----------------------------------------------------------------------------- deprecated (10-core 7.2)
def gene_flags(base, posunc=False, poseff=0.0, notcorr=False, pscale=1.0):
    """e1e107c body, served to the legacy tables module until it converts (its texts are its own)."""
    f = [x for x in str(base or "").split("; ") if x]
    if np.isfinite(pscale) and pscale > PLATE_SCALE_FLAG and "noisy plate (z scaled)" not in f:
        nxt = [i for i, x in enumerate(f) if x in ("unreliable plate only", "position not correctable",
                                                     "wells disagree")]
        f.insert(nxt[0] if nxt else len(f), "noisy plate (z scaled)")
    if notcorr and "position not correctable" not in f:
        f.append("position not correctable")
    if posunc:
        f.append("position correction uncertain")
    if np.isfinite(poseff) and abs(poseff) > 0.2:
        f.append("position effect removed")
    return "; ".join(f)


def cmd_effects(args):
    """Deprecated entry of the legacy cli path: runs the stage on args.out's parent."""
    return run_stage(os.path.dirname(os.path.abspath(args.out)), args)
