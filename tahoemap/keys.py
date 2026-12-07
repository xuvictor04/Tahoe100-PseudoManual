"""keys - label-free keys (contract 2.0.0, section 3.3).

Every entity (gene token, line, plate, well, drug, drug-dose, plate-dose group, profile) gets an index from its data
only: a data digest computed from the counts (order-independent, 128-bit) and the reads it holds, then the design
(plate, slot, concentration). Names, labels and file order never decide an index; rows equal in every key form a tie
group, written beside the index. Seeds come from constants and sizes (label_free_seed)."""

import hashlib
import os
import re

import numpy as np
import pandas as pd

CONTRACT = "2.0.0"

C_PROF = 0x165667B19E3779F9
C_CELLS = 0xD6E8FEB86659FD93
C_TOK_A = 0x9E3779B97F4A7C15
C_TOK_B = 0xC2B2AE3D27D4EB4F
C_PLATE = (0xFF51AFD7ED558CCD, 0xC4CEB9FE1A85EC53)
C_LINE = (0x27D4EB2F165667C5, 0x85EBCA77C2B2AE63)
C_WELL = (0x4CF5AD432745937F, 0x2127599BF4325C37)
C_DRUG = (0x880355F21E6D1965, 0x9FB21C651E98DF25)
C_DD = (0xA0761D6478BD642F, 0xE7037ED1A0B428DB)
_M1 = np.uint64(0xBF58476D1CE4E5B9)
_M2 = np.uint64(0x94D049BB133111EB)
BLOCK_CELLS = 2 ** 22               # matrix cells per block of the digest passes (32 MB of uint64 per temporary)

KEY_FILES = {"gene": "atlas/effects/keys/genes.parquet", "line": "atlas/effects/keys/lines.parquet",
             "plate": "atlas/effects/keys/plates.parquet", "well": "atlas/effects/keys/wells.parquet",
             "drug": "atlas/effects/keys/drugs.parquet", "dd": "atlas/effects/keys/dds.parquet",
             "vp": "atlas/effects/keys/vps.parquet", "profile": "atlas/effects/keys/profiles.parquet"}


class KeysMissing(FileNotFoundError):
    """A key table of a finished run is absent (the effects stage is not converted or has not run)."""


# ----------------------------------------------------------------------------- hash primitives (3.3.1)
def mix64(x: np.ndarray) -> np.ndarray:
    """x ^= x >> 30; x *= 0xBF58476D1CE4E5B9; x ^= x >> 27; x *= 0x94D049BB133111EB; x ^= x >> 31 (uint64, wrapping)."""
    x = np.array(x, dtype=np.uint64, copy=True)
    with np.errstate(over="ignore"):
        x ^= x >> np.uint64(30)
        x *= _M1
        x ^= x >> np.uint64(27)
        x *= _M2
        x ^= x >> np.uint64(31)
    return x


def value_codes(x: np.ndarray) -> np.ndarray:
    """The float32 bit pattern of each value as uint64 (-0.0 written as 0.0)."""
    x = np.asarray(x, np.float32)
    x = np.where(x == 0, np.float32(0), x).astype(np.float32)
    return np.ascontiguousarray(x).view(np.uint32).astype(np.uint64)


def _u64(c):
    return np.uint64(c & 0xFFFFFFFFFFFFFFFF)


def _wsum(a, axis=None):
    """Wrapping uint64 sum."""
    with np.errstate(over="ignore"):
        return np.sum(np.asarray(a, dtype=np.uint64), axis=axis, dtype=np.uint64)


def _hex(a, b):
    return np.array([f"{int(x):016x}{int(y):016x}" for x, y in zip(np.asarray(a).ravel(), np.asarray(b).ravel())],
                    dtype=object)


def profile_fingerprints(counts: np.ndarray, n_cells: np.ndarray) -> np.ndarray:
    """pf(p) = mix64(s(p) ^ mix64(uint64(n_cells[p]) ^ C_CELLS)), s(p) = sum over g of mix64(value_codes(x[p, g]) ^
    C_PROF) (uint64, wrapping); computed in row blocks."""
    counts = np.asarray(counts)
    n_rows, G = counts.shape
    nc = np.asarray(n_cells).astype(np.uint64)
    s = np.zeros(n_rows, dtype=np.uint64)
    step = max(1, BLOCK_CELLS // max(1, G))
    zero_term = mix64(np.array([_u64(C_PROF)], dtype=np.uint64))[0]
    with np.errstate(over="ignore"):
        base = np.uint64(G) * zero_term
        for i in range(0, n_rows, step):
            blk = np.asarray(counts[i:i + step], dtype=np.float32)
            r, g = np.nonzero(blk)
            t = mix64(value_codes(blk[r, g]) ^ _u64(C_PROF)) - zero_term
            acc = np.zeros(blk.shape[0], dtype=np.uint64)
            if r.size:
                starts = np.flatnonzero(np.r_[True, r[1:] != r[:-1]])
                acc[r[starts]] = np.add.reduceat(t, starts, dtype=np.uint64)
            s[i:i + step] = base + acc
        return mix64(s ^ mix64(nc ^ _u64(C_CELLS)))


class DigestAccumulator:
    """Token digests over every profile row (3.3.2): add() the rows of each pseudobulk file in any order; tokens()
    gives reads_total (int64) and data_digest (32 hex characters) per token."""

    def __init__(self, n_tokens: int):
        self.G = int(n_tokens)
        self.acc_a = np.zeros(self.G, dtype=np.uint64)
        self.acc_b = np.zeros(self.G, dtype=np.uint64)
        self.zero_a = np.uint64(0)
        self.zero_b = np.uint64(0)
        self.reads = np.zeros(self.G, dtype=np.float64)
        self.n_rows = 0
        self._ia0 = mix64(np.array([_u64(C_TOK_A)], dtype=np.uint64))[0]
        self._ib0 = mix64(np.array([_u64(C_TOK_B)], dtype=np.uint64))[0]

    def add(self, counts: np.ndarray, n_cells: np.ndarray) -> np.ndarray:
        """Adds rows x G float32 counts with their cell numbers; returns the profile fingerprints of the rows."""
        counts = np.asarray(counts)
        if counts.ndim != 2 or counts.shape[1] != self.G:
            raise ValueError(f"counts must be rows x {self.G}")
        pf = profile_fingerprints(counts, n_cells)
        step = max(1, BLOCK_CELLS // max(1, self.G))
        with np.errstate(over="ignore"):
            self.zero_a += _wsum(mix64(pf ^ self._ia0))
            self.zero_b += _wsum(mix64(pf ^ self._ib0))
            for i in range(0, counts.shape[0], step):
                blk = np.asarray(counts[i:i + step], dtype=np.float32)
                self.reads += blk.sum(axis=0, dtype=np.float64)
                r, g = np.nonzero(blk)
                if not r.size:
                    continue
                vc = value_codes(blk[r, g])
                p = pf[i + r]
                ta = mix64(p ^ mix64(vc ^ _u64(C_TOK_A))) - mix64(p ^ self._ia0)
                tb = mix64(p ^ mix64(vc ^ _u64(C_TOK_B))) - mix64(p ^ self._ib0)
                order = np.argsort(g, kind="stable")
                gs = g[order]
                starts = np.flatnonzero(np.r_[True, gs[1:] != gs[:-1]])
                self.acc_a[gs[starts]] += np.add.reduceat(ta[order], starts, dtype=np.uint64)
                self.acc_b[gs[starts]] += np.add.reduceat(tb[order], starts, dtype=np.uint64)
        self.n_rows += counts.shape[0]
        return pf

    def tokens(self) -> tuple[np.ndarray, np.ndarray]:
        with np.errstate(over="ignore"):
            a = self.acc_a + self.zero_a
            b = self.acc_b + self.zero_b
        return np.rint(self.reads).astype(np.int64), _hex(a, b)


def entity_digests(pf: np.ndarray, group: np.ndarray, n_groups: int, consts: tuple[int, int]) -> np.ndarray:
    """Per group e: a(e) = sum over its profiles of mix64(pf ^ Ca), b(e) with Cb; '%016x%016x' (str)."""
    pf = np.asarray(pf, dtype=np.uint64)
    group = np.asarray(group, dtype=np.int64)
    a = np.zeros(int(n_groups), dtype=np.uint64)
    b = np.zeros(int(n_groups), dtype=np.uint64)
    if pf.size:
        order = np.argsort(group, kind="stable")
        gs = group[order]
        starts = np.flatnonzero(np.r_[True, gs[1:] != gs[:-1]])
        with np.errstate(over="ignore"):
            a[gs[starts]] = np.add.reduceat(mix64(pf[order] ^ _u64(consts[0])), starts, dtype=np.uint64)
            b[gs[starts]] = np.add.reduceat(mix64(pf[order] ^ _u64(consts[1])), starts, dtype=np.uint64)
    return _hex(a, b)


def entity_reads(profile_reads: np.ndarray, group: np.ndarray, n_groups: int) -> np.ndarray:
    """reads_total of each group: int64 rint of the float64 sum of its profiles' reads."""
    s = np.bincount(np.asarray(group, dtype=np.int64), weights=np.asarray(profile_reads, dtype=np.float64),
                    minlength=int(n_groups))
    return np.rint(s).astype(np.int64)


def digest_ranks(digests) -> np.ndarray:
    """int64 rank of each digest in ascending order; equal digests share the lowest rank."""
    d = np.asarray(digests).astype(str)
    order = np.argsort(d, kind="stable")
    sd = d[order]
    first = np.r_[True, sd[1:] != sd[:-1]] if sd.size else np.array([], dtype=bool)
    pos = np.arange(sd.size, dtype=np.int64)
    start = np.maximum.accumulate(np.where(first, pos, 0)) if sd.size else pos
    ranks = np.empty(sd.size, dtype=np.int64)
    ranks[order] = start
    return ranks


# ----------------------------------------------------------------------------- sorting with ties (3.3.3)
def _col_rank(c, descending):
    """(rank key int64, nan key int8) of one sort column: equal values share a rank; NaN gets the nan key 1 (sorts
    last in both directions)."""
    c = np.asarray(c)
    if c.dtype.kind == "f":
        nan = np.isnan(c)
        vals = np.where(nan, 0, c)
    elif c.dtype.kind == "O":
        nan = np.array([x is None or (isinstance(x, float) and x != x) for x in c], dtype=bool)
        vals = np.array(["" if n else str(x) for x, n in zip(c, nan)], dtype=object).astype(str)
    else:
        nan = np.zeros(c.shape, dtype=bool)
        vals = c
    _, inv = np.unique(vals, return_inverse=True)
    inv = inv.astype(np.int64).reshape(-1)
    if descending:
        inv = inv.max(initial=0) - inv
    return inv, nan.astype(np.int8)


def sort_with_ties(cols: list[np.ndarray], descending: list[bool], within: np.ndarray | None = None
                   ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(order, tie_group, tie_size): rows sorted by cols (stable lexsort; NaN last in both directions); rows equal in
    every column form a tie group ordered by `within` ascending (default: input index). tie_group[i] (output order) =
    output position of its group's first row when the group has more than one row, else -1; tie_size[i] = group
    size."""
    if not cols:
        raise ValueError("sort_with_ties: at least one column")
    n = len(cols[0])
    ranks = [_col_rank(c, d) for c, d in zip(cols, descending)]
    w = np.arange(n, dtype=np.int64) if within is None else _col_rank(within, False)[0]
    keys = [w]
    for r, nan in reversed(ranks):
        keys += [r, nan]
    order = np.lexsort(keys)
    tie_group = np.full(n, -1, dtype=np.int64)
    tie_size = np.ones(n, dtype=np.int64)
    if n:
        same = np.ones(n - 1, dtype=bool)
        for r, nan in ranks:
            ro, no = r[order], nan[order]
            same &= (ro[1:] == ro[:-1]) & (no[1:] == no[:-1])
        start = np.r_[True, ~same]
        gid = np.cumsum(start) - 1
        first = np.flatnonzero(start)
        size = np.bincount(gid)
        tie_size = size[gid].astype(np.int64)
        tie_group = np.where(tie_size > 1, first[gid], -1).astype(np.int64)
    return order.astype(np.int64), tie_group, tie_size


# ----------------------------------------------------------------------------- key tables (3.3.4, 3.3.7)
def _arr(x, dtype=None):
    a = np.asarray(x.to_numpy() if hasattr(x, "to_numpy") else x)
    return a.astype(dtype) if dtype is not None else a


def _labels(x):
    return np.array(["" if v is None or (isinstance(v, float) and v != v) else str(v) for v in _arr(x)], dtype=object)


def gene_keys(reads_total, data_digest, token_id, symbol, ensembl_id) -> pd.DataFrame:
    """genes.parquet: tokens sorted by reads_total desc, data_digest; token_id orders members of a tie group."""
    rt, dg, tok = _arr(reads_total, np.int64), _labels(data_digest), _arr(token_id, np.int64)
    order, tg, ts = sort_with_ties([rt, dg], [True, False], within=tok)
    return pd.DataFrame({"col": np.arange(len(order), dtype=np.int32), "token_id": tok[order],
                         "symbol": _labels(symbol)[order], "ensembl_id": _labels(ensembl_id)[order],
                         "reads_total": rt[order], "data_digest": dg[order],
                         "gene_key_tie_group": tg.astype(np.int32), "gene_key_tie_size": ts.astype(np.int32)})


def line_keys(reads_total, data_digest, cell_line_id, no_line_id, n_cells=None) -> pd.DataFrame:
    """lines.parquet: lines (and the no-line-id group) by reads_total desc, data_digest; cell_line_id inside a tie.
    n_cells: cells per line (int64), carried as a statistic column (0 when not given)."""
    rt, dg = _arr(reads_total, np.int64), _labels(data_digest)
    cl = _labels(cell_line_id)
    nl = _arr(no_line_id, bool)
    cl = np.where(nl, "", cl).astype(object)
    nc = np.zeros(len(rt), dtype=np.int64) if n_cells is None else _arr(n_cells, np.int64)
    order, tg, ts = sort_with_ties([rt, dg], [True, False], within=cl)
    return pd.DataFrame({"line": np.arange(len(order), dtype=np.int16), "cell_line_id": cl[order],
                         "no_line_id": nl[order], "n_cells": nc[order], "reads_total": rt[order],
                         "data_digest": dg[order], "line_key_tie_group": tg.astype(np.int16),
                         "line_key_tie_size": ts.astype(np.int16)})


def plate_ranks(reads_total, data_digest, plate_label) -> pd.DataFrame:
    """plates.parquet: plates by reads_total desc, data_digest; the plate label inside a tie."""
    rt, dg, pl = _arr(reads_total, np.int64), _labels(data_digest), _labels(plate_label)
    order, tg, ts = sort_with_ties([rt, dg], [True, False], within=pl)
    return pd.DataFrame({"plate": np.arange(len(order), dtype=np.int16), "plate_label": pl[order],
                         "reads_total": rt[order], "data_digest": dg[order],
                         "plate_rank_tie_group": tg.astype(np.int16), "plate_rank_tie_size": ts.astype(np.int16)})


def _tied_of(index, tie_size):
    if tie_size is None:
        return np.zeros(len(index), dtype=bool)
    ts = np.asarray(tie_size)
    return ts[np.asarray(index, dtype=np.int64)] > 1


def well_keys(plate, slot, reads_total, data_digest, sample, plate_tie_size=None) -> pd.DataFrame:
    """wells.parquet: wells by plate, slot (-1 after 95), reads_total desc, data_digest; the sample label inside a
    tie. plate_tie_size: plate_rank_tie_size per plate index (well_plate_tied; all False when not given)."""
    pl, sl = _arr(plate, np.int64), _arr(slot, np.int64)
    rt, dg, sm = _arr(reads_total, np.int64), _labels(data_digest), _labels(sample)
    slot_key = np.where(sl < 0, 96, sl)
    order, tg, ts = sort_with_ties([pl, slot_key, rt, dg], [False, False, True, False], within=sm)
    return pd.DataFrame({"w": np.arange(len(order), dtype=np.int32), "sample": sm[order],
                         "plate": pl[order].astype(np.int16), "slot": sl[order].astype(np.int16),
                         "reads_total": rt[order], "data_digest": dg[order],
                         "well_key_tie_group": tg.astype(np.int32), "well_key_tie_size": ts.astype(np.int32),
                         "well_plate_tied": _tied_of(pl[order], plate_tie_size)})


def drug_keys(reads_total, data_digest, drug, is_vehicle) -> pd.DataFrame:
    """drugs.parquet: drugs (the vehicle like any other) by reads_total desc, data_digest; the label inside a tie."""
    rt, dg, dr = _arr(reads_total, np.int64), _labels(data_digest), _labels(drug)
    iv = _arr(is_vehicle, bool)
    order, tg, ts = sort_with_ties([rt, dg], [True, False], within=dr)
    return pd.DataFrame({"drug_rank": np.arange(len(order), dtype=np.int32), "drug": dr[order],
                         "is_vehicle": iv[order], "reads_total": rt[order], "data_digest": dg[order],
                         "drug_key_tie_group": tg.astype(np.int32), "drug_key_tie_size": ts.astype(np.int32)})


def tie_first(tie_group) -> np.ndarray:
    """Per index the index of its tie group's first member (itself when untied) from a tie-group column."""
    tg = np.asarray(tie_group, dtype=np.int64)
    idx = np.arange(tg.size, dtype=np.int64)
    rep = idx.copy()
    tied = tg >= 0
    if tied.any():
        groups = {}
        for i in idx[tied]:
            groups.setdefault(int(tg[i]), []).append(int(i))
        for members in groups.values():
            rep[members] = min(members)
    return rep


def dd_keys(drug_rank, conc, reads_total, data_digest, drug, dose, unit, is_vehicle,
            drug_tie_first=None) -> pd.DataFrame:
    """dds.parquet: drug-doses by drug_rank, conc (NaN last), reads_total desc, data_digest; the dose label inside a
    tie. drug_tie_first: per drug rank the rank of its tie group's first member (half and dd_drug_tied; every drug
    untied when not given)."""
    dr, cc = _arr(drug_rank, np.int64), _arr(conc, np.float64)
    rt, dg = _arr(reads_total, np.int64), _labels(data_digest)
    ds, un, dn = _labels(dose), _labels(unit), _labels(drug)
    iv = _arr(is_vehicle, bool)
    n_drugs = int(dr.max()) + 1 if dr.size else 0
    tf = np.arange(n_drugs, dtype=np.int64) if drug_tie_first is None else _arr(drug_tie_first, np.int64)
    n_drugs = max(n_drugs, tf.size)
    size = np.bincount(tf, minlength=n_drugs)
    halves = compound_halves(n_drugs, tf)
    order, tg, ts = sort_with_ties([dr, cc, rt, dg], [False, False, True, False], within=ds)
    o = order
    return pd.DataFrame({"dd": np.arange(len(o), dtype=np.int32), "drug_rank": dr[o].astype(np.int32),
                         "drug": dn[o], "dose": ds[o], "conc": cc[o], "unit": un[o], "is_vehicle": iv[o],
                         "half": halves[dr[o]].astype(np.int8), "reads_total": rt[o], "data_digest": dg[o],
                         "dd_key_tie_group": tg.astype(np.int32), "dd_key_tie_size": ts.astype(np.int32),
                         "dd_drug_tied": size[tf[dr[o]]] > 1})


def vp_keys(plate, conc, dose, n_drug_wells, plate_tie_size=None) -> pd.DataFrame:
    """vps.parquet: plate-dose groups by plate, conc (NaN last); the dose label inside a tie. plate_tie_size: per
    plate index (vp_plate_tied; all False when not given)."""
    pl, cc, ds = _arr(plate, np.int64), _arr(conc, np.float64), _labels(dose)
    nw = _arr(n_drug_wells, np.int64)
    order, _, _ = sort_with_ties([pl, cc], [False, False], within=ds)
    return pd.DataFrame({"vp": np.arange(len(order), dtype=np.int32), "plate": pl[order].astype(np.int16),
                         "conc": cc[order], "dose": ds[order], "n_drug_wells": nw[order].astype(np.int32),
                         "vp_plate_tied": _tied_of(pl[order], plate_tie_size)})


def profile_keys(w, line, n_cells, reads_total, fingerprint) -> pd.DataFrame:
    """profiles.parquet: profiles by w, line."""
    ww, ln = _arr(w, np.int64), _arr(line, np.int64)
    order, _, _ = sort_with_ties([ww, ln], [False, False])
    return pd.DataFrame({"profile": np.arange(len(order), dtype=np.int32), "w": ww[order].astype(np.int32),
                         "line": ln[order].astype(np.int16), "n_cells": _arr(n_cells, np.int64)[order].astype(np.int32),
                         "reads_total": _arr(reads_total, np.int64)[order],
                         "fingerprint": _arr(fingerprint, np.uint64)[order]})


# ----------------------------------------------------------------------------- halves and seeds (3.3.5)
_PURPOSE = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")


def label_free_seed(purpose: str, *parts) -> int:
    """A seed from a purpose (a literal) and integers only (sizes, counts, constants): blake2b of
    'purpose|p1|p2...' (8 bytes, little-endian) & (2**63 - 1). Any part that is not an int, numpy integer or bool
    raises TypeError."""
    if not isinstance(purpose, str) or not _PURPOSE.match(purpose):
        raise ValueError(f"label_free_seed: purpose must match {_PURPOSE.pattern}")
    for p in parts:
        if not isinstance(p, (int, np.integer, bool, np.bool_)):
            raise TypeError(f"label_free_seed: part {p!r} of type {type(p).__name__}; only integers (sizes, counts)")
    text = f"{purpose}|{'|'.join(str(int(p)) for p in parts)}"
    return int.from_bytes(hashlib.blake2b(text.encode(), digest_size=8).digest(), "little") & (2 ** 63 - 1)


def compound_halves(n_drugs: int, drug_tie_first: np.ndarray) -> np.ndarray:
    """int8 half (0 or 1) per drug rank: perm = default_rng(label_free_seed("compound_halves", n_drugs)).permutation(
    n_drugs); half0[r] = perm[r] % 2; half[r] = half0[drug_tie_first[r]] (tied drugs share the first member's)."""
    n = int(n_drugs)
    perm = np.random.default_rng(label_free_seed("compound_halves", n)).permutation(n)
    half0 = (perm % 2).astype(np.int8)
    tf = np.asarray(drug_tie_first, dtype=np.int64)
    return half0[tf] if n else np.zeros(0, dtype=np.int8)


def top_k(values: np.ndarray, k: int, key: np.ndarray, descending: bool = True) -> tuple[np.ndarray, int, int]:
    """(idx, n_tied_beyond, n): the first k rows by (value, key ascending), NaN last; n_tied_beyond = rows after the
    k-th with a value equal to the k-th row's value; n = rows with a finite value."""
    v = np.asarray(values, dtype=np.float64)
    kk = np.asarray(key)
    nan = np.isnan(v)
    vv = np.where(nan, 0.0, -v if descending else v)
    order = np.lexsort((kk, vv, nan))
    k = max(0, min(int(k), v.size))
    idx = order[:k]
    tied = 0
    if 0 < k < v.size and not nan[idx[-1]]:
        last = v[idx[-1]]
        rest = v[order[k:]]
        tied = int(np.sum(rest == last))
    return idx.astype(np.int64), tied, int(np.sum(np.isfinite(v)))


# ----------------------------------------------------------------------------- reading keys (3.3.6)
def _key_path(out, entity):
    if entity in KEY_FILES:
        rel = KEY_FILES[entity]
    else:
        from . import schema
        ent = schema._merged_parts().entities.get(entity)
        if ent is None:
            raise KeyError(f"unknown entity {entity!r}")
        rel = ent.key_file
    return rel, os.path.join(out, *rel.split("/"))


def write(out: str, entity: str, df: pd.DataFrame) -> None:
    """The key table of an entity, through common.write_table (checked against its FileSpec)."""
    from . import common
    rel, _ = _key_path(out, entity)
    common.write_table(df, out, rel)


def read(out: str, entity: str, columns: list[str] | None = None) -> pd.DataFrame:
    """The key table of an entity (KeysMissing when absent)."""
    rel, p = _key_path(out, entity)
    if not os.path.exists(p):
        raise KeysMissing(f"{rel} is not in {out}: the effects stage has not written its key tables")
    if p.endswith(".parquet"):
        return pd.read_parquet(p, columns=columns)
    return pd.read_csv(p, usecols=columns)


def tie_rep(out: str, entity: str) -> np.ndarray:
    """Per index the index of its tie group's first member (itself when untied); the identity for an entity without
    a tie column."""
    from . import schema
    ent = schema._merged_parts().entities.get(entity)
    if ent is None:
        raise KeyError(f"unknown entity {entity!r}")
    rel, p = _key_path(out, entity)
    if not os.path.exists(p):
        raise KeysMissing(f"{rel} is not in {out}")
    if p.endswith(".parquet"):
        import pyarrow.parquet as pq
        n = int(pq.ParquetFile(p).metadata.num_rows)
    else:
        n = len(pd.read_csv(p, usecols=[ent.key_column]))
    if not ent.tie_column:
        return np.arange(n, dtype=np.int64)
    df = read(out, entity, [ent.key_column, ent.tie_column])
    df = df.sort_values(ent.key_column)
    idx = df[ent.key_column].to_numpy(dtype=np.int64)
    tg = df[ent.tie_column].to_numpy(dtype=np.int64)
    rep = np.arange(n, dtype=np.int64)
    groups = {}
    for i, g in zip(idx, tg):
        if g >= 0:
            groups.setdefault(int(g), []).append(int(i))
    for members in groups.values():
        rep[members] = min(members)
    return rep
