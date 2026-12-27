"""Part crossref of the xref stage (50-reference-xref 5): the token pairs of the pair tables with coordinates, shared
gene sets, STRING and Compara values and the HGNC pseudogene name rules; the drugs and drug-doses with their Tahoe and
ChEMBL annotation; the drug-dose pairs; the drug-target classes and their top-j comparisons with BH q values; with
--with-suite-lists the suite-list files (name-rule pairs, suite classes, line controls).

Inputs: atlas/effects keys, genes (pooled_cpm), drugdoses (n_sig_genes, conc, unit), DD_z, DD_lfc and DD_call;
relations/gene_relations.parquet; embed/drug_similarity.parquet; the reference/ tables through xref_registry.read.
No value reads a flag: flag_pairs, flag_drugs and flag_tests run after the tables are written. Outputs under
xref/crossref/ (FileSpecs in tahoemap/schema_parts/xref.py)."""

import os
import re
import sys
import time

import numpy as np
import pandas as pd

from .. import common, flags, keys, mechanisms, xref_registry
from .. import reference as R
from .. import tlib as tl
from . import flag_disk, info_base, info_finish, read_block, remove_temp
from .effects import IMPORTS_HOLD, base_hold_gb, suite_sets

CONTRACT = "2.0.0"
PART_VERSION = 1
PART = "crossref"
CR = "xref/crossref"

# bit i of gene_pairs.in_pair_source: a row of PAIR_SOURCES[i]; comparisons/level_pairs holds every ordered pair of
# the relations table (40-comparisons 2.11), so it marks pairs and adds none (request xref--2)
PAIR_SOURCES = (("relations", "relations/gene_relations.parquet", "col_a", "col_b"),
                ("comparisons", "comparisons/level_pairs.parquet", "col_x", "col_y"))
PAIR_BLOCK = 250_000             # token pairs per row group of gene_pairs (memory only; same values)
DT_MEMBER_TYPES = ("SINGLE PROTEIN", "PROTEIN FAMILY", "CHIMERIC PROTEIN")
DT_GENE_BLOCK = 2048
DT_TESTS_PLAN = 1000

SET_SUB_BLOCK = 131_072          # pairs per sparse set product inside a PAIR_BLOCK (memory only; same values)
DD_PAIR_ROWS = 250_000           # drug-dose pair rows per row group (memory only)
DT_WRITE_ROWS = 1_000_000        # drug-target rows per row group (memory only)
STRING_LINK_BLOCK = 500_000      # STRING links per block of string_pairs (memory only; same values)
STRING_LINKS_PLAN = 6_700_000    # STRING links assumed by need_part without an OUT (reference/string_links rows)
# resident bytes measured in the fix step (review XR-1..XR-5): per pair of a gene-pair block (frame, shared-set id
# arrays, arrow table); per pair while one pair rule is evaluated; per link of a STRING block; per drug-dose pair
# row of a frame; per drug-target row of a write frame; per token of the part's context (reference genes text,
# symbol index)
GP_BLOCK_BYTES = 520
PAIR_FLAG_BYTES = 40
STRING_BLOCK_BYTES = 140
DD_PAIR_BYTES = 270
DT_ROW_BYTES = 160
CTX_GENE_BYTES = 400
# disk (review XR-5): written bytes per row of the pair tables measured on the synthetic widths (the estimate) and
# the uncompressed row width (the bound: fixed-width columns, string and list offsets, validity bits; chromosome names
# up to 16 characters; a mean of at most GP_SHARED_SETS_BOUND shared set ids of 4 bytes per gene pair)
GP_DISK_BYTES = 6
DDP_DISK_BYTES = 3
GP_ROW_FIXED = 144
GP_SHARED_SETS_BOUND = 64
DDP_ROW_FIXED = 40

# rule pseudogene_name_stem (default on): rule 1 on the HGNC symbol, rule 3 on the HGNC name (case ignored);
# e1e107c tahoemap/relations.py:374, 376, 428-439, 446-448
PSEUDOGENE_NAME_STEM = (r"^(.+?)P[0-9]*$", r"^(\S+) pseudogene\b")
_PSEUDO_STEM = re.compile(PSEUDOGENE_NAME_STEM[0])
_ONE_DIGIT = re.compile(r"^(.{5,}?)([0-9])$")
_PSEUDO_NAME = re.compile(PSEUDOGENE_NAME_STEM[1], re.I)

DRUG_TEXT = ["targets", "moa-broad", "moa-fine", "human-approved", "clinical-trials", "pubchem_cid"]
DRUG_COLS = DRUG_TEXT + ["chembl_parent", "chembl_pref_name", "moa_texts", "action_types", "atc_codes",
                         "tahoe_targets", "tahoe_target_cols", "chembl_human_targets", "chembl_human_target_cols",
                         "chembl_all_targets", "n_nonhuman_targets", "n_targets_both", "n_tahoe_only",
                         "n_chembl_only", "shared_hgnc_groups", "n_chembl_records", "n_chembl_records_moa_unknown",
                         "name_without_bracket_suffix", "salt_words_removed"]
I16 = ("n_nonhuman_targets", "n_targets_both", "n_tahoe_only", "n_chembl_only", "n_chembl_records",
       "n_chembl_records_moa_unknown")


def log(msg):
    tl.log(msg)


def _p(out, rel):
    return os.path.join(out, *rel.split("/"))


def _ref(out, name, columns, info):
    """A reference/ table through xref_registry.read; an absent table gives an empty frame with `columns`."""
    rel = f"reference/{name}"
    if not os.path.exists(_p(out, rel)):
        info["inputs_used"][rel] = "absent"
        return pd.DataFrame({c: pd.Series([], dtype=object) for c in columns})
    try:
        df = xref_registry.read(out, rel, __name__, columns)
    except Exception as e:  # noqa: BLE001
        info["inputs_used"][rel] = f"error: {type(e).__name__}: {e}"
        raise
    info["inputs_used"][rel] = "ok"
    return df


def _text(s):
    return pd.Series(s).fillna("").astype(str).to_numpy(dtype=object)


def _ilist(values):
    return pd.Series([np.asarray(v, dtype=np.int32) for v in values], dtype=object)


def _uniq_join(values, sep):
    return sep.join(sorted({str(v) for v in values if str(v)}))


# ----------------------------------------------------------------------------- symbols
def symbol_index(genes: pd.DataFrame, hgnc_symbols: pd.DataFrame) -> R.SymbolIndex:
    """The SymbolIndex of reference.symbol_tokens from reference/genes.parquet (col, symbol, hgnc_symbol) and
    reference/hgnc_symbols.parquet: previous symbols of exactly one approved record that are no record's approved
    symbol reach the tokens matched to that record."""
    cols = genes["col"].to_numpy(np.int64)
    sym = [[x.strip() for x in s.split(";") if x.strip()] for s in _text(genes["symbol"])]
    hg = [s.strip() for s in _text(genes["hgnc_symbol"])]
    idx = R.SymbolIndex(cols, sym, hg)
    if len(hgnc_symbols):
        kind = hgnc_symbols["kind"].to_numpy(np.int64)
        hid = _text(hgnc_symbols["hgnc_id"])
        sy = [s.strip().upper() for s in _text(hgnc_symbols["symbol"])]
        approved = {s for s, k in zip(sy, kind) if k == 0 and s}
        rec_tokens, prev = {}, {}
        for h, s, k, cs in zip(hid, sy, kind, hgnc_symbols["cols"]):
            if k == 0:
                rec_tokens.setdefault(h, set()).update(int(c) for c in (cs if cs is not None else []))
            elif k == 1 and s:
                prev.setdefault(s, set()).add(h)
        idx.prev = {s: next(iter(hs)) for s, hs in prev.items() if len(hs) == 1 and s not in approved}
        idx.rec_tokens = rec_tokens
    return idx


def tokens_of(name, idx) -> list:
    """Every token of a gene name (rule symbol_tokens), cols ascending."""
    return [c for c, _k in R.symbol_tokens(name, idx)]


# ----------------------------------------------------------------------------- read-sharing name rules (5.1)
def _gene_text(genes):
    return {"col": genes["col"].to_numpy(np.int64), "sym": _text(genes["symbol"]),
            "hs": _text(genes["hgnc_symbol"]), "lt": _text(genes["locus_type"]), "name": _text(genes["hgnc_name"])}


def pseudogene_pairs(genes: pd.DataFrame, idx) -> dict:
    """Rule pseudogene_name_stem (default on; e1e107c relations.py rules for tokens of HGNC locus type 'pseudogene'):
    {(lo, hi): code}: 1 the token's HGNC symbol is <stem>P<digits> and the stem reaches the other token
    (symbol_tokens); 3 the token's HGNC name is '<symbol> pseudogene ...' and that symbol reaches the other token.
    Every match kept; the lower code when both."""
    g = _gene_text(genes)
    res = {}
    for i in np.flatnonzero(g["lt"] == "pseudogene"):
        c = int(g["col"][i])
        hits = []
        s_ = g["hs"][i].upper()
        m = _PSEUDO_STEM.match(s_) if s_ else None
        if m:
            hits += [(q, 1) for q in tokens_of(m.group(1), idx)]
        m3 = _PSEUDO_NAME.match(g["name"][i])
        if m3:
            hits += [(q, 3) for q in tokens_of(m3.group(1), idx)]
        for q, code in hits:
            if q != c:
                k = (min(c, q), max(c, q))
                res[k] = min(res.get(k, code), code)
    return res


def suite_name_rule_pairs(genes: pd.DataFrame, idx) -> dict:
    """Suite list (suite_list:name_rules): {(lo, hi): (one_digit_stem, readthrough)}. pseudogene_one_digit_stem: a
    token of HGNC locus type 'pseudogene' whose HGNC symbol is <stem>P<digits> with a stem of 5 or more characters
    ending in one digit (not two) pairs with every token of a sibling stem differing in that digit (the e1e107c code
    2). readthrough_name_parts: a token of HGNC locus type 'readthrough' pairs with every token of a '-' part of its
    symbols."""
    g = _gene_text(genes)
    res = {}

    def add(c, q, which):
        if q == c:
            return
        k = (min(c, q), max(c, q))
        a, b = res.get(k, (False, False))
        res[k] = (a or which == 0, b or which == 1)
    for i in np.flatnonzero(g["lt"] == "pseudogene"):
        c = int(g["col"][i])
        s_ = g["hs"][i].upper()
        m = _PSEUDO_STEM.match(s_) if s_ else None
        m2 = _ONE_DIGIT.match(m.group(1)) if m else None
        if m2 and not m2.group(1)[-1].isdigit():
            for d in "0123456789":
                if d != m2.group(2):
                    for q in tokens_of(m2.group(1) + d, idx):
                        add(c, q, 0)
    for i in np.flatnonzero(g["lt"] == "readthrough"):
        c = int(g["col"][i])
        names = [x for x in g["sym"][i].split(";") if x.strip()] + ([g["hs"][i]] if g["hs"][i] else [])
        for nm in dict.fromkeys(names):
            if "-" not in nm:
                continue
            for part in nm.split("-"):
                for q in tokens_of(part, idx):
                    add(c, q, 1)
    return res


def _product_pairs(left_cols, right_cols):
    """(row index, col_a, col_b) of every element of left x right per row (lists of token lists)."""
    la = np.array([len(x) for x in left_cols], dtype=np.int64)
    lb = np.array([len(x) for x in right_cols], dtype=np.int64)
    rep = la * lb
    n = int(rep.sum())
    if n == 0:
        z = np.zeros(0, dtype=np.int64)
        return z, z, z
    fa = np.concatenate([np.asarray(x, dtype=np.int64) for x in left_cols if len(x)] or [np.zeros(0, np.int64)])
    fb = np.concatenate([np.asarray(x, dtype=np.int64) for x in right_cols if len(x)] or [np.zeros(0, np.int64)])
    oa = np.concatenate([[0], np.cumsum(la)[:-1]])
    ob = np.concatenate([[0], np.cumsum(lb)[:-1]])
    row = np.repeat(np.arange(len(la)), rep)
    start = np.concatenate([[0], np.cumsum(rep)[:-1]])
    k = np.arange(n) - np.repeat(start, rep)
    lbr = lb[row]
    return row, fa[oa[row] + k // lbr], fb[ob[row] + k % lbr]


def _key(lo, hi):
    return (np.asarray(lo, dtype=np.int64) << 32) | np.asarray(hi, dtype=np.int64)


def read_sharing_table(compara: pd.DataFrame, pseudo: dict) -> pd.DataFrame:
    """Rule read_sharing_name_rules: every token pair linked by a Compara pair (cols_a x cols_b) or by
    pseudogene_name_stem, with paralogue_identity_max, homology_types and pseudogene_name_rule; sorted by key."""
    recs = {}
    if len(compara):
        row, a, b = _product_pairs(list(compara["cols_a"]), list(compara["cols_b"]))
        ida = pd.to_numeric(compara["identity_ab"], errors="coerce").to_numpy(np.float64)
        idb = pd.to_numeric(compara["identity_ba"], errors="coerce").to_numpy(np.float64)
        ident = np.fmax(ida, idb)
        types = _text(compara["homology_types"])
        for r, x, y in zip(row, a, b):
            if x == y:
                continue
            k = (int(min(x, y)), int(max(x, y)))
            v, t = recs.get(k, (np.nan, set()))
            recs[k] = (np.fmax(v, ident[r]), t | {s for s in str(types[r]).split("|") if s})
    allk = sorted(set(recs) | set(pseudo))
    lo = np.array([k[0] for k in allk], dtype=np.int32)
    hi = np.array([k[1] for k in allk], dtype=np.int32)
    return pd.DataFrame({"col_lo": lo, "col_hi": hi,
                         "paralogue_identity_max": np.array([recs.get(k, (np.nan, ()))[0] for k in allk],
                                                            dtype=np.float32),
                         "homology_types": pd.Series(["|".join(sorted(recs.get(k, (0, ()))[1])) for k in allk],
                                                     dtype=object),
                         "pseudogene_name_rule": np.array([pseudo.get(k, 0) for k in allk], dtype=np.int8)})


# ----------------------------------------------------------------------------- gene pairs (5.1)
def _source_keys(pf, ca, cb):
    """Per row group of one pair table: the sorted unique keys lo << 32 | hi of its pairs (a != b, both >= 0)."""
    for rg in range(pf.num_row_groups):
        t = pf.read_row_group(rg, columns=[ca, cb])
        a = t.column(ca).to_numpy().astype(np.int64)
        b = t.column(cb).to_numpy().astype(np.int64)
        del t
        ok = (a != b) & (a >= 0) & (b >= 0)
        k = np.unique(_key(np.minimum(a[ok], b[ok]), np.maximum(a[ok], b[ok])))
        del a, b, ok
        yield k


def _merge_keys(k, b, ks, bit):
    """(sorted unique keys, bits) of k with the keys of the blocks ks added under bit (OR of the bits per key)."""
    if not any(x.size for x in ks):
        return k, b
    nk = np.concatenate([k] + ks)
    nb = np.concatenate([b, np.full(nk.size - k.size, 1 << bit, dtype=np.int8)])
    o = np.argsort(nk, kind="stable")
    nk, nb = nk[o], nb[o]
    del o
    starts = np.flatnonzero(np.r_[True, nk[1:] != nk[:-1]])
    return nk[starts], np.bitwise_or.reduceat(nb, starts).astype(np.int8)


def pair_keys(out, info):
    """Sorted unique keys lo << 32 | hi of the pairs of every PAIR_SOURCES table, and in_pair_source bits. The tables
    are read one after the other: a pair already held gets the table's bit in place, the new pairs of a table are
    merged once it is read (memory: the held keys and one table's new keys)."""
    import pyarrow.parquet as pq
    k, b = np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int8)
    for bit, (_name, rel, ca, cb) in enumerate(PAIR_SOURCES):
        p = _p(out, rel)
        if not os.path.exists(p):
            info["inputs_used"][rel] = "absent"
            continue
        pf = pq.ParquetFile(p)
        new = []
        try:
            for kb in _source_keys(pf, ca, cb):
                if k.size and kb.size:
                    pos = np.minimum(np.searchsorted(k, kb), k.size - 1)
                    held = k[pos] == kb
                    b[pos[held]] |= np.int8(1 << bit)
                    kb = kb[~held]
                    del pos, held
                if kb.size:
                    new.append(kb)
        finally:
            pf.close() if hasattr(pf, "close") else None
        k, b = _merge_keys(k, b, new, bit)
        del new
        info["inputs_used"][rel] = "ok"
    return k, b


def _string_block(pc, pa_, pb_, sc_):
    """One block of links: (sorted unique keys, max combined_score int64, protein-pair count int64), one count per
    (link, token pair)."""
    empty = np.zeros(0, np.int64)
    row, a, b = _product_pairs([pc.get(int(x), empty) for x in pa_], [pc.get(int(x), empty) for x in pb_])
    ok = a != b
    row, a, b = row[ok], a[ok], b[ok]
    k = _key(np.minimum(a, b), np.maximum(a, b))
    del a, b, ok
    if not k.size:
        return empty, empty, empty
    o = np.lexsort((row, k))
    k, row = k[o], row[o]
    del o
    keep = np.r_[True, (k[1:] != k[:-1]) | (row[1:] != row[:-1])]
    k, row = k[keep], row[keep]
    sc = sc_[row]
    del row, keep
    st = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
    return k[st], np.maximum.reduceat(sc, st), np.diff(np.r_[st, k.size])


def string_pairs(proteins: pd.DataFrame, links: pd.DataFrame, pair_keys=None):
    """(sorted keys, max combined_score int16, protein pairs int16) of the token pairs of the STRING links whose two
    proteins are placed; with `pair_keys` (sorted unique) only the pairs among them. Links are read in blocks of
    STRING_LINK_BLOCK; with pair_keys each block is reduced into arrays aligned to pair_keys (6 B per pair), so the
    memory is the block and those arrays (review XR-2)."""
    z = np.zeros(0, dtype=np.int64)
    if not len(links) or not len(proteins):
        return z, z.astype(np.int16), z.astype(np.int16)
    pc = {int(p): (np.asarray(c, dtype=np.int64) if c is not None else np.zeros(0, np.int64))
          for p, c in zip(proteins["protein"].to_numpy(np.int64), proteins["cols"])}
    if pair_keys is not None:
        best = np.full(pair_keys.size, -1, dtype=np.int16)
        cnt = np.zeros(pair_keys.size, dtype=np.int32)
    parts = []
    for l0 in range(0, len(links), STRING_LINK_BLOCK):
        lb = links.iloc[l0:l0 + STRING_LINK_BLOCK]
        k, s, n = _string_block(pc, lb["protein_a"].to_numpy(np.int64), lb["protein_b"].to_numpy(np.int64),
                                lb["combined_score"].to_numpy(np.int64))
        del lb
        if pair_keys is None:
            parts.append((k, s, n))
            continue
        pos, found = _lookup(pair_keys, k)
        pos = pos[found]
        best[pos] = np.maximum(best[pos], s[found].astype(np.int16))      # keys unique within a block
        cnt[pos] += n[found].astype(np.int32)
        del k, s, n, pos, found
    if pair_keys is not None:
        sel = np.flatnonzero(cnt > 0)
        return pair_keys[sel], best[sel], cnt[sel].astype(np.int16)
    k = np.concatenate([x[0] for x in parts]) if parts else z
    s = np.concatenate([x[1] for x in parts]) if parts else z
    n = np.concatenate([x[2] for x in parts]) if parts else z
    o = np.argsort(k, kind="stable")
    k, s, n = k[o], s[o], n[o]
    st = np.flatnonzero(np.r_[True, k[1:] != k[:-1]]) if k.size else z
    return k[st], (np.maximum.reduceat(s, st) if k.size else z).astype(np.int16), \
        (np.add.reduceat(n, st) if k.size else z).astype(np.int16)


def set_matrix(members: pd.DataFrame, index: pd.DataFrame, G: int):
    """(token x set CSR matrix of int8 ones, n_present per set, is hgnc_group per set)."""
    from scipy import sparse
    S = int(index["set_id"].max()) + 1 if len(index) else 0
    npres = np.zeros(S, dtype=np.int64)
    hg = np.zeros(S, dtype=bool)
    if S:
        sid = index["set_id"].to_numpy(np.int64)
        npres[sid] = index["n_present"].to_numpy(np.int64)
        hg[sid] = _text(index["source"]) == "hgnc_group"
    if len(members) and S:
        row, a, _b = _product_pairs(list(members["cols"]), [[0]] * len(members))
        s = members["set_id"].to_numpy(np.int64)[row]
        m = sparse.csr_matrix((np.ones(a.size, dtype=np.int8), (a, s)), shape=(G, S))
        m.data[:] = 1
        m.sort_indices()
    else:
        m = sparse.csr_matrix((G, max(S, 1)), dtype=np.int8)
    return m, npres, hg


def _shared_sets(A, lo, hi, npres, hg):
    """Per pair: shared set ids (list of int32 arrays), n_shared, min n_present (-1 none), any hgnc_group set."""
    n = lo.size
    ids_out, n_sh = [], np.zeros(n, dtype=np.int64)
    mn = np.full(n, -1, dtype=np.int64)
    anyhg = np.zeros(n, dtype=bool)
    for s0 in range(0, n, SET_SUB_BLOCK):
        s1 = min(n, s0 + SET_SUB_BLOCK)
        P = A[lo[s0:s1]].multiply(A[hi[s0:s1]]).tocsr()
        P.eliminate_zeros()
        P.sort_indices()
        ip, ix = P.indptr, P.indices.astype(np.int32)
        cnt = np.diff(ip)
        n_sh[s0:s1] = cnt
        if ix.size:
            nz = np.flatnonzero(cnt)
            mn[s0 + nz] = np.minimum.reduceat(npres[ix], ip[nz])
            anyhg[s0 + nz] = np.maximum.reduceat(hg[ix].astype(np.int8), ip[nz]) > 0
        ids_out += np.split(ix, ip[1:-1]) if s1 - s0 > 1 else [ix]
        del P
    return ids_out, n_sh, mn, anyhg


def _lookup(keys_sorted, k):
    pos = np.searchsorted(keys_sorted, k)
    pos_c = np.minimum(pos, max(keys_sorted.size - 1, 0))
    found = (pos < keys_sorted.size) & (keys_sorted[pos_c] == k) if keys_sorted.size else np.zeros(k.size, bool)
    return pos_c, found


def write_gene_pairs(out, ctx, info):
    """gene_pairs.parquet in blocks of PAIR_BLOCK pairs (extended to the end of the last col_lo)."""
    keys_, bits = ctx["pair_keys"], ctx["pair_bits"]
    g = ctx["genes"]
    chrom = _text(g["chrom"])
    start = g["start"].to_numpy(np.int64)
    end = g["end"].to_numpy(np.int64)
    strand = g["strand"].to_numpy(np.int8)
    hmatch = g["hgnc_matched_by"].to_numpy(np.int64) >= 0
    cpm = ctx["pooled_cpm"]
    A, npres, hg = ctx["sets"]
    sk, ss, sn = ctx["string"]
    rs = ctx["read_sharing"]
    rk = _key(rs["col_lo"].to_numpy(), rs["col_hi"].to_numpy())
    r_id = rs["paralogue_identity_max"].to_numpy(np.float32)
    r_ps = rs["pseudogene_name_rule"].to_numpy(np.int8)
    w = common.PartWriter(out, f"{CR}/gene_pairs.parquet", "col_lo")
    n = keys_.size
    i0 = 0
    los = (keys_ >> 32)
    while i0 < n:
        i1 = min(n, i0 + PAIR_BLOCK)
        if i1 < n:
            i1 = int(np.searchsorted(los, los[i1 - 1], side="right"))
        k = keys_[i0:i1]
        lo = (k >> 32).astype(np.int64)
        hi = (k & 0xFFFFFFFF).astype(np.int64)
        placed = (chrom[lo] != "") & (chrom[hi] != "")
        same_chrom = placed & (chrom[lo] == chrom[hi])
        dist = np.where(same_chrom, np.maximum(0, np.maximum(start[lo], start[hi]) - np.minimum(end[lo], end[hi])),
                        -1).astype(np.int64)
        same_strand = same_chrom & (strand[lo] == strand[hi]) & (strand[lo] != 0)
        plus = same_strand & (strand[lo] > 0)
        minus = same_strand & (strand[lo] < 0)
        tied = (plus & (start[lo] == start[hi])) | (minus & (end[lo] == end[hi]))
        lo_first = (plus & (start[lo] < start[hi])) | (minus & (end[lo] > end[hi])) | tied
        five = np.where(same_strand, np.where(lo_first, lo, hi), -1).astype(np.int32)
        other = np.where(lo_first, hi, lo)
        with np.errstate(invalid="ignore", divide="ignore"):
            ratio = np.where(same_strand, cpm[np.where(five >= 0, five, 0)] / np.maximum(cpm[other], 1e-9), np.nan)
        ids, n_sh, mn, anyhg = _shared_sets(A, lo, hi, npres, hg)
        pos, found = _lookup(sk, k)
        s_score = np.where(found, ss[pos] if ss.size else -1, -1).astype(np.int16)
        s_n = np.where(found, sn[pos] if sn.size else 0, 0).astype(np.int16)
        pos, found = _lookup(rk, k)
        ident = np.where(found, r_id[pos] if r_id.size else np.nan, np.nan).astype(np.float32)
        pcode = np.where(found, r_ps[pos] if r_ps.size else 0, 0).astype(np.int8)
        df = pd.DataFrame({
            "col_lo": lo.astype(np.int32), "col_hi": hi.astype(np.int32), "in_pair_source": bits[i0:i1],
            "chrom_lo": chrom[lo], "chrom_hi": chrom[hi], "start_lo": start[lo], "start_hi": start[hi],
            "end_lo": end[lo], "end_hi": end[hi], "strand_lo": strand[lo], "strand_hi": strand[hi],
            "pooled_cpm_lo": cpm[lo].astype(np.float32), "pooled_cpm_hi": cpm[hi].astype(np.float32),
            "same_chrom": same_chrom, "distance_bp": dist, "same_strand": same_strand, "five_prime_col": five,
            "five_prime_tied": tied, "cpm_ratio_5p": ratio.astype(np.float32)})
        df["shared_set_ids"] = pd.Series(ids, dtype=object)
        df["n_shared_sets"] = n_sh.astype(np.int16)
        df["min_shared_set_n_present"] = mn.astype(np.int32)
        df["shared_hgnc_group"] = anyhg
        df["string_score"] = s_score
        df["string_n_protein_pairs"] = s_n
        df["shared_set_or_string_link"] = (n_sh > 0) | (s_score >= 0)
        df["both_hgnc_matched"] = hmatch[lo] & hmatch[hi]
        df["paralogue_identity_max"] = ident
        df["pseudogene_name_rule"] = pcode
        w.write(df)
        del df, ids
        i0 = i1
    w.close()
    info["rows"]["gene_pairs"] = int(n)


# ----------------------------------------------------------------------------- drugs and drug-doses (5.2)
def drug_table(drugs: pd.DataFrame, chembl_targets: pd.DataFrame, chembl_molecules: pd.DataFrame,
               genes: pd.DataFrame, idx) -> pd.DataFrame:
    """crossref/drugs.parquet without flag_ids: one row per drug of reference/drugs.parquet."""
    ct = chembl_targets
    if len(ct):
        ct = ct[ct["parent_chosen"].astype(bool)]
    by = {int(k): g for k, g in ct.groupby("drug_rank", sort=True)} if len(ct) else {}
    atc = {str(c): str(a or "") for c, a in zip(chembl_molecules.get("chembl_id", []),
                                                chembl_molecules.get("atc_codes", []))}
    groups = {int(c): {x for x in str(s or "").split("|") if x}
              for c, s in zip(genes["col"].to_numpy(np.int64), _text(genes["gene_groups"]))}
    rows = []
    for r in drugs.to_dict("records"):
        dr = int(r["drug_rank"])
        tt = mechanisms.target_text_split(r.get("targets"))
        tcols = sorted({c for s in tt for c in tokens_of(s, idx)})
        g = by.get(dr)
        recs = g.to_dict("records") if g is not None else []
        human = [x for x in recs if bool(x.get("human"))]
        hsym = sorted({s.strip() for x in human for s in str(x.get("target_symbols") or "").split(";") if s.strip()})
        hcols = sorted({int(c) for x in human for c in (x.get("target_cols") if x.get("target_cols") is not None
                                                        else [])})
        alls = set()
        for x in recs:
            syms = [s.strip() for s in str(x.get("target_symbols") or "").split(";") if s.strip()]
            for s in syms or [str(x.get("target_pref_name") or "")]:
                if s:
                    alls.add(f"{s}@{x.get('target_organism') or ''}")
        nonhuman = {str(x.get("target_chembl_id") or "") for x in recs if not bool(x.get("human"))}
        T, C = {s.upper() for s in tt}, {s.upper() for s in hsym}
        gt = set().union(*[groups.get(c, set()) for c in tcols]) if tcols else set()
        gc = set().union(*[groups.get(c, set()) for c in hcols]) if hcols else set()
        parent = str(r.get("chembl_parent") or "")
        row = {"drug_rank": dr, "drug": r.get("drug")}
        for c in DRUG_TEXT:
            row[c] = r.get(c)
        row.update({
            "chembl_parent": r.get("chembl_parent"), "chembl_pref_name": r.get("chembl_pref_name"),
            "moa_texts": _uniq_join((x.get("moa_text") or "" for x in recs), "|"),
            "action_types": _uniq_join((x.get("action_type") or "" for x in recs), "|"),
            "atc_codes": atc.get(parent, "") if parent else "",
            "tahoe_targets": ";".join(tt), "tahoe_target_cols": tcols,
            "chembl_human_targets": ";".join(hsym), "chembl_human_target_cols": hcols,
            "chembl_all_targets": ";".join(sorted(alls)), "n_nonhuman_targets": len(nonhuman - {""}),
            "n_targets_both": len(T & C), "n_tahoe_only": len(T - C), "n_chembl_only": len(C - T),
            "shared_hgnc_groups": ";".join(sorted(gt & gc)), "n_chembl_records": len(recs),
            "n_chembl_records_moa_unknown": sum(str(x.get("moa_text") or "").casefold() == "unknown" for x in recs),
            "name_without_bracket_suffix": r.get("name_without_bracket_suffix"),
            "salt_words_removed": r.get("salt_words_removed")})
        rows.append(row)
    df = pd.DataFrame(rows, columns=["drug_rank", "drug"] + DRUG_COLS)
    df["drug_rank"] = df["drug_rank"].astype(np.int32)
    for c in I16:
        df[c] = df[c].astype(np.int16)
    for c in ("tahoe_target_cols", "chembl_human_target_cols"):
        df[c] = _ilist(df[c])
    for c in ["drug"] + DRUG_TEXT + ["chembl_parent", "chembl_pref_name", "name_without_bracket_suffix",
                                     "salt_words_removed"]:
        df[c] = df[c].astype(object).where(df[c].notna(), None)
    return df.sort_values("drug_rank", kind="stable").reset_index(drop=True)


def dd_table(drug_df: pd.DataFrame, dd_keys: pd.DataFrame) -> pd.DataFrame:
    """crossref/dds.parquet without flag_ids: the drug's columns per drug-dose."""
    pos = pd.Series(np.arange(len(drug_df)), index=drug_df["drug_rank"].to_numpy(np.int64))
    dr = dd_keys["drug_rank"].to_numpy(np.int64)
    take = pos.reindex(dr).to_numpy()
    if np.isnan(take.astype(np.float64)).any():
        raise ValueError("crossref: a drug-dose's drug_rank is not in reference/drugs.parquet")
    sub = drug_df.iloc[take.astype(np.int64)][DRUG_COLS].reset_index(drop=True)
    df = pd.DataFrame({"dd": dd_keys["dd"].to_numpy(np.int32), "drug_rank": dr.astype(np.int32)})
    return pd.concat([df, sub], axis=1)


# ----------------------------------------------------------------------------- drug-dose pairs (5.3)
def _membership(sets_by_drug, DR):
    """Drug x item 0/1 CSR matrix of the sets per drug row."""
    from scipy import sparse
    items = sorted({x for s in sets_by_drug for x in s})
    ix = {x: i for i, x in enumerate(items)}
    r = [i for i, s in enumerate(sets_by_drug) for _ in s]
    c = [ix[x] for s in sets_by_drug for x in s]
    return sparse.csr_matrix((np.ones(len(r), dtype=np.int32), (r, c)), shape=(DR, max(len(items), 1)))


def drug_pair_values(ctx):
    """The drug-level pair matrices (DR x DR) of drug_pairs.parquet."""
    d = ctx["drug_df"]
    DR = len(d)
    par = _text(d["chembl_parent"])
    has = par != ""
    fine = _text(d["moa-fine"])
    tt = [set(x.split(";")) - {""} for x in _text(d["tahoe_targets"])]
    ch = [{s.upper() for s in x.split(";")} - {""} for x in _text(d["chembl_human_targets"])]
    Mt, Mc = _membership(tt, DR), _membership(ch, DR)
    return {"row_of": pd.Series(np.arange(DR), index=d["drug_rank"].to_numpy(np.int64)),
            "same_parent": has[:, None] & has[None, :] & (par[:, None] == par[None, :]),
            "both_parent": has[:, None] & has[None, :],
            "same_fine": (fine[:, None] == fine[None, :]) & (fine[:, None] != ""),
            "n_t": (Mt @ Mt.T).toarray().astype(np.int16), "n_c": (Mc @ Mc.T).toarray().astype(np.int16)}


def write_drug_pairs(out, ctx, info):
    """drug_pairs.parquet: every ordered (dd, dd_b), dd != dd_b, in rows groups of whole dd."""
    D = ctx["D"]
    v = drug_pair_values(ctx)
    ddk = ctx["dd_keys"]
    drow = v["row_of"].reindex(ddk["drug_rank"].to_numpy(np.int64)).to_numpy().astype(np.int64)
    drank = ddk["drug_rank"].to_numpy(np.int64)
    ddp = ctx["dd_atlas"]
    conc = ddp["conc"].to_numpy(np.float64)
    unit = _text(ddp["unit"])
    nsig = ddp["n_sig_genes"].to_numpy(np.int64)
    cos = ctx["cos"]
    per = max(1, DD_PAIR_ROWS // max(D - 1, 1))
    w = common.PartWriter(out, f"{CR}/drug_pairs.parquet", "dd")
    for a0 in range(0, D, per):
        a1 = min(D, a0 + per)
        a = np.repeat(np.arange(a0, a1), D)
        b = np.tile(np.arange(D), a1 - a0)
        keep = a != b
        a, b = a[keep], b[keep]
        ra, rb = drow[a], drow[b]
        na, nb = nsig[a], nsig[b]
        with np.errstate(invalid="ignore", divide="ignore"):
            ratio = (np.maximum(na, nb) + 1.0) / (np.minimum(na, nb) + 1.0)
        df = pd.DataFrame({
            "dd": a.astype(np.int32), "dd_b": b.astype(np.int32), "same_drug": drank[a] == drank[b],
            "same_chembl_parent": v["same_parent"][ra, rb], "same_molecule": v["same_parent"][ra, rb],
            "same_molecule_matched_by": np.where(v["both_parent"][ra, rb], 0, -1).astype(np.int8),
            "same_tahoe_moa_fine": v["same_fine"][ra, rb], "n_shared_tahoe_targets": v["n_t"][ra, rb],
            "n_shared_chembl_human_targets": v["n_c"][ra, rb],
            "same_conc": (conc[a] == conc[b]) & (unit[a] == unit[b]),
            "n_sig_a": na.astype(np.int32), "n_sig_b": nb.astype(np.int32),
            "cos_pooled": cos[a, b].astype(np.float32), "nsig_ratio": ratio.astype(np.float32)})
        w.write(df)
        del df
    w.close()
    info["rows"]["drug_pairs"] = D * (D - 1)


def suite_name_keys(ctx):
    """Per drug-dose: name_without_bracket_suffix, salt_words_removed and chembl_parent of its drug (text arrays)."""
    d = ctx["drug_df"]
    row_of = pd.Series(np.arange(len(d)), index=d["drug_rank"].to_numpy(np.int64))
    drow = row_of.reindex(ctx["dd_keys"]["drug_rank"].to_numpy(np.int64)).to_numpy().astype(np.int64)
    return (_text(d["name_without_bracket_suffix"])[drow], _text(d["salt_words_removed"])[drow],
            _text(d["chembl_parent"])[drow])


def same_bracket_matrix(ctx):
    """D x D: the drugs of the two drug-doses have equal, non-empty name_without_bracket_suffix values."""
    nb_ = suite_name_keys(ctx)[0]
    return (nb_[:, None] == nb_[None, :]) & (nb_[:, None] != "")


def suite_drug_pair_blocks(ctx):
    """suite_drug_pairs.parquet blocks (suite list name rules) without flag_ids: (a, b, frame) with equal
    name_without_bracket_suffix / salt_words_removed and the e1e107c same_molecule with its name-rule fallback, for
    every ordered (dd, dd_b), whole dd per block."""
    D = ctx["D"]
    nb_, sw, par = suite_name_keys(ctx)
    per = max(1, DD_PAIR_ROWS // max(D - 1, 1))
    for a0 in range(0, D, per):
        a1 = min(D, a0 + per)
        a = np.repeat(np.arange(a0, a1), D)
        b = np.tile(np.arange(D), a1 - a0)
        keep = a != b
        a, b = a[keep], b[keep]
        same_s = (sw[a] == sw[b]) & (sw[a] != "")
        both = (par[a] != "") & (par[b] != "")
        yield a, b, pd.DataFrame({"dd": a.astype(np.int32), "dd_b": b.astype(np.int32),
                                  "same_name_without_bracket_suffix": (nb_[a] == nb_[b]) & (nb_[a] != ""),
                                  "same_salt_words_removed": same_s,
                                  "same_molecule_name_rule": np.where(both, par[a] == par[b], same_s),
                                  "same_molecule_name_rule_matched_by": np.where(both, 0, 1).astype(np.int8)})


# ----------------------------------------------------------------------------- drug-target classes (5.4)
def target_members(drug_df, chembl_targets, suite_rows, suite_index, compounds, idx):
    """(members frame, classes frame): members of the compounds (non-vehicle design drugs) by source 0 Tahoe
    (moa-fine text, target_text_split symbols), 1 ChEMBL (chosen parent's records with target_type in DT_MEMBER_TYPES
    and human; action_type; every HGNC symbol), 2 suite list classes (class key; the class's targets)."""
    comp = set(int(x) for x in compounds)
    rows = []
    for r in drug_df.to_dict("records"):
        dr = int(r["drug_rank"])
        if dr not in comp:
            continue
        fine = "" if r.get("moa-fine") is None else str(r.get("moa-fine"))
        for s in mechanisms.target_text_split(r.get("targets")):
            rows.append((dr, 0, fine, s))
    ct = chembl_targets
    if len(ct):
        ct = ct[ct["parent_chosen"].astype(bool) & ct["human"].astype(bool)
                & ct["target_type"].fillna("").astype(str).isin(DT_MEMBER_TYPES)]
        for dr, act, syms in zip(ct["drug_rank"].to_numpy(np.int64), _text(ct["action_type"]),
                                 _text(ct["target_symbols"])):
            if int(dr) in comp:
                for s in syms.split(";"):
                    if s.strip():
                        rows.append((int(dr), 1, act, s.strip()))
    if suite_rows is not None and len(suite_rows):
        tg = {str(k): [x for x in str(v or "").split(";") if x] for k, v in
              zip(suite_index["class_key"], suite_index["targets"])}
        mem = suite_rows[suite_rows["route"].isin([0, 1, 2])]
        for dr, key in zip(mem["drug_rank"].to_numpy(np.int64), mem["class_key"].astype(str)):
            if int(dr) in comp:
                for s in tg.get(key, []):
                    rows.append((int(dr), 2, key, s))
    m = pd.DataFrame(sorted(set(rows)), columns=["drug_rank", "source", "action_text", "target_symbol"])
    m["drug_rank"] = m["drug_rank"].astype(np.int32)
    m["source"] = m["source"].astype(np.int8)
    cl = m[["source", "action_text", "target_symbol"]].drop_duplicates().sort_values(
        ["source", "action_text", "target_symbol"], kind="stable").reset_index(drop=True)
    cl["class_id"] = np.arange(len(cl), dtype=np.int32)
    m = m.merge(cl, on=["source", "action_text", "target_symbol"], how="left")
    m = m.sort_values(["drug_rank", "source", "action_text", "target_symbol"], kind="stable").reset_index(drop=True)
    m["member"] = m.groupby("drug_rank").cumcount().astype(np.int16)
    tc = {s: tokens_of(s, idx) for s in set(m["target_symbol"])}
    m["target_cols"] = _ilist([tc[s] for s in m["target_symbol"]])
    m = m[["drug_rank", "member", "source", "action_text", "target_symbol", "target_cols", "class_id"]]
    salt = dict(zip(drug_df["drug_rank"].to_numpy(np.int64), _text(drug_df["salt_words_removed"])))
    grp = m.groupby("class_id")["drug_rank"].apply(lambda s: sorted({int(x) for x in s}))
    drs = [grp.get(c, []) for c in cl["class_id"]]
    cl["n_compounds"] = np.array([len(x) for x in drs], dtype=np.int16)
    cl["drug_ranks"] = _ilist(drs)
    cl["n_molecule_keys"] = np.array([len({salt.get(x, "") for x in d} - {""}) for d in drs], dtype=np.int16)
    cl["target_cols"] = _ilist([tc[s] for s in cl["target_symbol"]])
    cl = cl[["class_id", "source", "action_text", "target_symbol", "n_compounds", "drug_ranks", "n_molecule_keys",
             "target_cols"]]
    return m, cl


def topj_tables(nC, Ns):
    """{N: (N - 1) x nC array of hypergeom.sf(j - 1, nC, m, N), j = 2..N, m = 1..nC} for every N >= 2 of Ns."""
    from scipy.stats import hypergeom
    out = {}
    m = np.arange(1, nC + 1)
    for N in sorted({int(x) for x in Ns if int(x) >= 2}):
        j = np.arange(2, N + 1)[:, None]
        out[N] = hypergeom.sf(j - 1, nC, m[None, :], N)
    return out


def topj_block(Mb, tab, N):
    """The top-j statistics of one class on a block: Mb (N x B) int ranks of the members (rows in drug_rank order).
    Returns (p, j_best, m_best, m_tied); N < 2 gives NaN p and zeros."""
    B = Mb.shape[1]
    if N < 2:
        z = np.zeros(B, dtype=np.int64)
        return np.full(B, np.nan), z, z, z
    o = np.argsort(Mb, axis=0, kind="stable")
    ms = np.take_along_axis(Mb, o, axis=0)
    pj = tab[np.arange(N - 1)[:, None], ms[1:] - 1]
    jb = np.argmin(pj, axis=0)
    pmin = pj[jb, np.arange(B)]
    mb = ms[jb + 1, np.arange(B)]
    tied = (Mb == mb[None, :]).sum(axis=0)
    return np.minimum(1.0, (N - 1) * pmin), jb + 2, mb, tied


def bh_sorted(p_sorted):
    """BH q values of an ascending array of finite p (the step-up minimum from the largest rank down)."""
    n = p_sorted.size
    if not n:
        return np.zeros(0)
    r = p_sorted * n / np.arange(1, n + 1)
    return np.minimum(np.minimum.accumulate(r[::-1])[::-1], 1.0)


def bh_lookup(p, p_sorted, q_sorted):
    """q of each p through its position in the sorted copy (searchsorted 'right' - 1); NaN stays NaN."""
    q = np.full(p.shape, np.nan)
    ok = np.isfinite(p)
    if ok.any():
        q[ok] = q_sorted[np.searchsorted(p_sorted, p[ok], side="right") - 1]
    return q


def bh_counts(vals, counts):
    """BH q of a multiset of finite p held as distinct cells (`vals` float64 with their `counts`): q per cell equals
    bh_lookup(p, sorted copy, bh_sorted(sorted copy)) on the expanded multiset (the step-up minimum taken at the
    largest rank of each value), bit for bit; a cell with count 0 gets NaN. Memory: the cells only."""
    vals = np.asarray(vals, dtype=np.float64)
    counts = np.asarray(counts, dtype=np.int64)
    q = np.full(vals.shape, np.nan)
    keep = np.flatnonzero(counts > 0)
    if not keep.size:
        return q
    o = keep[np.argsort(vals[keep], kind="stable")]
    vs, cs = vals[o], counts[o]
    new = np.r_[True, vs[1:] != vs[:-1]]
    st = np.flatnonzero(new)
    last_rank = np.cumsum(np.add.reduceat(cs, st))
    n = int(last_rank[-1])
    r = vs[st] * n / last_rank
    qg = np.minimum(np.minimum.accumulate(r[::-1])[::-1], 1.0)
    q[o] = qg[np.cumsum(new) - 1]
    return q


def _dt_cells(tabs):
    """{N: flat cell values min(1, (N - 1) x tab[j - 2, m - 1])} (cell (j - 2) x nC + m - 1): every p of a class of N
    members is one of these values (topj_block)."""
    return {N: np.minimum(1.0, (N - 1) * t).reshape(-1) for N, t in tabs.items()}


def drug_target_tests(out, ctx, info):
    """drug_target_comparisons.parquet: per class and direction every token (5.4). The per-block statistics go to the
    temporary .dt_stats.tmp (int16 x 4: kk, j_best, m_best, m_tied) through a map opened per block; p is the cell
    value of (N, j_best, m_best) and BH runs over the counts of those cells (bh_counts: equal to the sorted copy of
    every finite p, without holding it; review XR-1)."""
    from scipy.stats import rankdata
    cl, members = ctx["dt_classes"], ctx["dt_members"]
    G = ctx["G"]
    comp = np.asarray(ctx["compounds"], dtype=np.int64)
    nC = comp.size
    n_cls = len(cl)
    n_tests = 2 * n_cls
    cpos = {int(d): i for i, d in enumerate(comp)}
    dd_dr = ctx["dd_keys"]["drug_rank"].to_numpy(np.int64)
    dd_c = np.array([cpos.get(int(x), -1) for x in dd_dr], dtype=np.int64)
    rows_dd = np.flatnonzero(dd_c >= 0)
    rows_dd = rows_dd[np.argsort(dd_c[rows_dd], kind="stable")]
    cs = dd_c[rows_dd]
    starts = np.flatnonzero(np.r_[True, cs[1:] != cs[:-1]]) if cs.size else np.zeros(0, np.int64)
    present = cs[starts] if cs.size else np.zeros(0, np.int64)
    mem_of = {}
    for c, d in zip(members["class_id"].to_numpy(np.int64), members["drug_rank"].to_numpy(np.int64)):
        mem_of.setdefault(int(c), set()).add(cpos[int(d)])
    mem_of = {c: np.array(sorted(v, key=lambda i: comp[i]), dtype=np.int64) for c, v in mem_of.items()}
    Ncl = cl["n_compounds"].to_numpy(np.int64)
    tabs = topj_tables(nC, Ncl)
    cells = _dt_cells(tabs)
    counts = {N: np.zeros(v.size, dtype=np.int64) for N, v in cells.items()}
    s_path = _p(out, f"{CR}/.dt_stats.tmp")
    info["counts"]["dt_tests"] = n_tests
    info["counts"]["dt_compounds"] = int(nC)
    nsm = np.zeros((2, G), dtype=np.int16)
    zf = _p(out, "atlas/effects/DD_z.npy")
    kf = _p(out, "atlas/effects/DD_call.npy")
    try:
        S = common.BlockWriter(s_path, (max(n_tests, 1), G, 4), np.int16)
        for b0 in range(0, G, DT_GENE_BLOCK):
            b1 = min(G, b0 + DT_GENE_BLOCK)
            B = b1 - b0
            zb = read_block(zf, (rows_dd, slice(b0, b1))).astype(np.float64)
            kb = read_block(kf, (rows_dd, slice(b0, b1)))
            sb = np.zeros((max(n_tests, 1), B, 4), dtype=np.int16)
            for direction in (0, 1):
                E = np.full((nC, B), np.nan)
                mv = np.zeros((nC, B), dtype=bool)
                if cs.size:
                    if direction:
                        np.negative(zb, out=zb)
                    with np.errstate(invalid="ignore"):
                        E[present] = np.fmax.reduceat(zb, starts, axis=0)
                    mv[present] = np.maximum.reduceat((kb == (1 if direction == 0 else -1)).astype(np.int8),
                                                      starts, axis=0) > 0
                np.negative(E, out=E)
                E[~np.isfinite(E)] = np.inf
                M = rankdata(E, method="max", axis=0).astype(np.int64)
                del E
                nsm[direction, b0:b1] = mv.sum(axis=0)
                for c in range(n_cls):
                    t = 2 * c + direction
                    mi = mem_of.get(c, np.zeros(0, np.int64))
                    N = int(mi.size)
                    _p_, jb, mb, tied = topj_block(M[mi], tabs.get(N), N)
                    sb[t, :, 0] = mv[mi].sum(axis=0)
                    sb[t, :, 1] = jb
                    sb[t, :, 2] = mb
                    sb[t, :, 3] = tied
                    if N >= 2:
                        counts[N] += np.bincount((jb - 2) * nC + (mb - 1), minlength=counts[N].size)
                del mv, M
            S[:, b0:b1, :] = sb
            del zb, kb, sb
        # BH over every finite p (one family) from the cell counts
        Ns = sorted(cells)
        q_all = bh_counts(np.concatenate([cells[N] for N in Ns] or [np.zeros(0)]),
                          np.concatenate([counts[N] for N in Ns] or [np.zeros(0, np.int64)]))
        cut = np.cumsum([0] + [cells[N].size for N in Ns])
        q_cells = {N: q_all[cut[i]:cut[i + 1]] for i, N in enumerate(Ns)}
        del q_all
        info["counts"]["dt_p_finite"] = int(sum(int(v.sum()) for v in counts.values()))
        per = max(1, DT_WRITE_ROWS // max(G, 1))
        w = common.PartWriter(out, f"{CR}/drug_target_comparisons.parquet", "test")
        col = np.arange(G, dtype=np.int32)
        for t0 in range(0, n_tests, per):
            t1 = min(n_tests, t0 + per)
            nb = t1 - t0
            st = S[t0:t1]
            lp = np.full((nb, G), np.nan, dtype=np.float32)
            lq = np.full((nb, G), np.nan, dtype=np.float32)
            for i, t in enumerate(range(t0, t1)):
                N = int(Ncl[t // 2])
                if N >= 2:
                    k = (st[i, :, 1].astype(np.int64) - 2) * nC + (st[i, :, 2].astype(np.int64) - 1)
                    with np.errstate(divide="ignore"):
                        lp[i] = np.log10(cells[N][k])
                        lq[i] = np.log10(q_cells[N][k])
            tt = np.arange(t0, t1, dtype=np.int32)
            dr = (tt % 2).astype(np.int8)
            c = tt // 2
            df = pd.DataFrame({
                "test": np.repeat(tt, G), "col": np.tile(col, nb),
                "class_id": np.repeat(c, G), "direction": np.repeat(dr, G),
                "n_class": np.repeat(Ncl[c].astype(np.int16), G),
                "n_compounds": np.full(nb * G, nC, dtype=np.int16),
                "kk": st[:, :, 0].reshape(-1), "n_screen_moving": nsm[dr].reshape(-1),
                "j_best": st[:, :, 1].reshape(-1), "m_best": st[:, :, 2].reshape(-1),
                "m_tied": st[:, :, 3].reshape(-1), "log10_p": lp.reshape(-1), "log10_q": lq.reshape(-1)})
            del st, lp, lq
            w.write(df)
            del df
        w.close()
    finally:
        remove_temp(s_path, info)
    info["rows"]["drug_target_comparisons"] = n_tests * G


# ----------------------------------------------------------------------------- suite lists (5.5)
def suite_tables(rules, sets, drug_df):
    """(suite_class_index, line_controls) frames from drug_classes.json and control_sets.json."""
    cls = [(k, v) for k, v in (rules.get("classes") or {}).items() if not str(k).startswith("_")]
    ci = pd.DataFrame({"class_index": np.arange(len(cls), dtype=np.int16),
                       "class_key": [k for k, _ in cls],
                       "label": [str(v.get("label") or "") for _, v in cls],
                       "effect": [str(v.get("effect") or "") for _, v in cls],
                       "targets": [";".join(v.get("targets") or []) for _, v in cls],
                       "source": [str(v.get("source") or "") for _, v in cls]})
    keys_of = {}
    for dr, label in zip(drug_df["drug_rank"].to_numpy(np.int64), _text(drug_df["drug"])):
        for k in mechanisms.drug_name_keys(label):
            keys_of.setdefault(k, set()).add(int(dr))
    rows = []
    for i, e in enumerate((sets or {}).get("line_controls") or []):
        names = list((e.get("drugs") or {}).get("names") or [])
        drs = sorted({d for n in names for k in mechanisms.drug_name_keys(n) for d in keys_of.get(k, ())})
        lines = e.get("lines") or {}
        rows.append({"control_index": i, "name": str(e.get("name") or ""), "line_rule": str(lines.get("rule") or ""),
                     "line_pattern": str(lines.get("pattern") or ""), "drug_names": ";".join(names),
                     "drug_ranks": drs, "expect": str(e.get("expect") or ""), "source": str(e.get("source") or "")})
    lc = pd.DataFrame(rows, columns=["control_index", "name", "line_rule", "line_pattern", "drug_names",
                                     "drug_ranks", "expect", "source"])
    lc["control_index"] = lc["control_index"].astype(np.int16)
    lc["drug_ranks"] = _ilist(lc["drug_ranks"])
    return ci, lc


def _suite_control_sets(opts):
    """The suite list of the control sets (line_controls) through effects.suite_sets: None without the option."""
    return suite_sets(opts)


# ----------------------------------------------------------------------------- flags (7.2)
def _pair_flag(out, fid, lo, hi, comp, fields, G):
    """Writes a (gene, gene_b) flag over the evaluated pairs (lo, hi sorted by key): dense G x G mask (set at
    (col_lo, col_hi)) with the record fields of the set positions, or the sparse record. Returns the number set."""
    if flags.is_dense(fid, out):
        m = np.zeros((G, G), dtype=bool)
        m[lo[comp], hi[comp]] = True
        final = flags.mask(fid, m)
        fi, fj = np.nonzero(final)
        del final
        k = _key(lo, hi)
        pos, found = _lookup(k, _key(fi, fj))
        del k
        rec = {}
        for n, v in fields.items():
            v = np.asarray(v)
            fill = np.nan if v.dtype.kind == "f" else -1
            rec[n] = np.where(found, v[pos] if v.size else fill, fill)
        flags.write(out, fid, m, fields=rec)
        return int(fi.size)
    final = flags.write(out, fid, comp, fields=fields, evaluated=(lo, hi))
    return int(np.sum(final))


def gene_pair_columns(out, columns) -> dict:
    """Columns of gene_pairs.parquet as numpy arrays, read row group by row group into arrays of the file's length
    (no table of every column is held; review XR-3)."""
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(_p(out, f"{CR}/gene_pairs.parquet"))
    try:
        n = pf.metadata.num_rows
        res, i = {}, 0
        for rg in range(pf.num_row_groups):
            t = pf.read_row_group(rg, columns=list(columns))
            m = t.num_rows
            for c in columns:
                v = t.column(c).to_numpy()
                if c not in res:
                    res[c] = np.empty(n, dtype=v.dtype)
                res[c][i:i + m] = v
                del v
            i += m
            del t
        for c in columns:
            if c not in res:
                try:
                    dt = np.dtype(pf.schema_arrow.field(c).type.to_pandas_dtype())
                except (KeyError, NotImplementedError, TypeError):
                    dt = np.dtype(np.float64)
                res[c] = np.zeros(0, dtype=dt)
        return res
    finally:
        pf.close() if hasattr(pf, "close") else None


def flag_pairs(out, ctx) -> dict:
    """The (gene, gene_b) and (dd, dd_b) flags of 7.2 from the written pair tables and the drug pair values. The pair
    rules read only their own columns of gene_pairs.parquet, one rule after the other."""
    G, D = ctx["G"], ctx["D"]
    tallies, ths, dd_masks = {}, {}, {}
    pk = ctx.pop("pair_keys", None)
    ctx.pop("pair_bits", None)
    if pk is None:                                      # standalone use: the keys of the written table
        c = gene_pair_columns(out, ["col_lo", "col_hi"])
        lo, hi = c["col_lo"].astype(np.int32), c["col_hi"].astype(np.int32)
        del c
    else:
        lo = (pk >> 32).astype(np.int32)
        hi = (pk & 0xFFFFFFFF).astype(np.int32)
    del pk
    fid = "pair_within_bp"
    mx = flags.threshold(fid, "max_bp")
    ths[fid] = {"max_bp": mx}
    c = gene_pair_columns(out, ["same_chrom", "distance_bp"])
    tallies[fid] = _pair_flag(out, fid, lo, hi, c["same_chrom"] & (c["distance_bp"] <= mx),
                              {"distance_bp": c["distance_bp"]}, G)
    del c
    fid = "pair_same_strand_within_bp_cpm_ratio_ge"
    mx, mr = flags.threshold(fid, "max_bp"), flags.threshold(fid, "min_ratio")
    ths[fid] = {"max_bp": mx, "min_ratio": mr}
    c = gene_pair_columns(out, ["same_strand", "distance_bp", "cpm_ratio_5p", "five_prime_tied", "five_prime_col"])
    comp = c.pop("same_strand")
    comp &= c["distance_bp"] <= mx
    with np.errstate(invalid="ignore"):
        comp &= c["cpm_ratio_5p"] >= mr
    comp &= ~c.pop("five_prime_tied")
    tallies[fid] = _pair_flag(out, fid, lo, hi, comp, {"distance_bp": c["distance_bp"],
                                                       "cpm_ratio_5p": c["cpm_ratio_5p"],
                                                       "five_prime_col": c["five_prime_col"]}, G)
    del comp, c
    fid = "pair_paralogue_identity_ge"
    mi = flags.threshold(fid, "min_identity")
    ths[fid] = {"min_identity": mi}
    c = gene_pair_columns(out, ["paralogue_identity_max"])
    ident = c["paralogue_identity_max"]
    with np.errstate(invalid="ignore"):
        tallies[fid] = _pair_flag(out, fid, lo, hi, ident >= mi, {"paralogue_identity_max": ident}, G)
    del ident, c
    fid = "pair_shares_set_with_n_present_le"
    mp = flags.threshold(fid, "max_n_present")
    ths[fid] = {"max_n_present": mp}
    c = gene_pair_columns(out, ["n_shared_sets", "min_shared_set_n_present"])
    tallies[fid] = _pair_flag(out, fid, lo, hi, (c["n_shared_sets"] > 0) & (c["min_shared_set_n_present"] <= mp),
                              {"n_shared_sets": c["n_shared_sets"],
                               "min_shared_set_n_present": c["min_shared_set_n_present"]}, G)
    del c
    fid = "pair_string_score_ge"
    ms = flags.threshold(fid, "min_score")
    ths[fid] = {"min_score": ms}
    c = gene_pair_columns(out, ["string_score"])
    tallies[fid] = _pair_flag(out, fid, lo, hi, c["string_score"] >= ms, {"string_score": c["string_score"]}, G)
    del c
    if ctx.get("suite_name_pairs") is not None:
        fid = "pair_pseudogene_or_readthrough_name_rule"
        sn = ctx["suite_name_pairs"]
        k = np.union1d(_key(lo, hi), _key(sn["col_lo"].to_numpy(), sn["col_hi"].to_numpy()))
        elo, ehi = k >> 32, k & 0xFFFFFFFF
        rs = ctx["read_sharing"]
        pos, found = _lookup(_key(rs["col_lo"].to_numpy(), rs["col_hi"].to_numpy()), k)
        code = np.where(found, rs["pseudogene_name_rule"].to_numpy(np.int8)[pos] if len(rs) else 0, 0)
        pos2, found2 = _lookup(_key(sn["col_lo"].to_numpy(), sn["col_hi"].to_numpy()), k)
        one = sn["pseudogene_one_digit_stem"].to_numpy(bool)
        rt = sn["readthrough_name_rule"].to_numpy(bool)
        sflag = found2 & ((one[pos2] if one.size else False) | (rt[pos2] if rt.size else False))
        tallies[fid] = _pair_flag(out, fid, elo, ehi, (code > 0) | sflag,
                                  {"pseudogene_name_rule": code.astype(np.int8)}, G)
        ctx["suite_pair_flag_keys"] = (k, (code > 0) | sflag)
    del lo, hi
    # (dd, dd_b)
    v = drug_pair_values(ctx)
    drow = v["row_of"].reindex(ctx["dd_keys"]["drug_rank"].to_numpy(np.int64)).to_numpy().astype(np.int64)
    drank = ctx["dd_keys"]["drug_rank"].to_numpy(np.int64)
    same_drug = drank[:, None] == drank[None, :]
    ddp = ctx["dd_atlas"]
    nsig = ddp["n_sig_genes"].to_numpy(np.int64)
    conc, unit = ddp["conc"].to_numpy(np.float64), _text(ddp["unit"])
    same_conc = (conc[:, None] == conc[None, :]) & (unit[:, None] == unit[None, :])
    na = np.broadcast_to(nsig[:, None], (D, D))
    nb = np.broadcast_to(nsig[None, :], (D, D))
    cos = ctx["cos"]
    fid = "dd_pair_same_tahoe_moa_fine"
    dd_masks[fid] = flags.write(out, fid, ~same_drug & v["same_fine"][np.ix_(drow, drow)])
    fid = "dd_pair_shared_tahoe_target"
    nt = v["n_t"][np.ix_(drow, drow)]
    dd_masks[fid] = flags.write(out, fid, ~same_drug & (nt >= 1), fields={"n_shared_tahoe_targets": nt})
    fid = "dd_pair_shared_chembl_target"
    nc = v["n_c"][np.ix_(drow, drow)]
    dd_masks[fid] = flags.write(out, fid, ~same_drug & (nc >= 1), fields={"n_shared_chembl_human_targets": nc})
    suite_masks = {}
    if ctx.get("suite_rows") is not None:
        sbr = same_bracket_matrix(ctx)
        fid = "dd_pair_same_bracket_base_cos_lt_nsig_ge"
        msig, mcos = flags.threshold(fid, "min_sig"), flags.threshold(fid, "max_cos")
        ths[fid] = {"min_sig": msig, "max_cos": mcos}
        with np.errstate(invalid="ignore"):
            comp = sbr & ~same_drug & same_conc & (np.minimum(na, nb) >= msig) & (cos < mcos)
        suite_masks[fid] = flags.write(out, fid, comp, fields={"n_sig_a": na, "n_sig_b": nb, "cos_pooled": cos})
        fid = "dd_pair_same_bracket_base_nsig_ratio_ge"
        mr, mmax = flags.threshold(fid, "min_ratio"), flags.threshold(fid, "max_sig_min")
        ths[fid] = {"min_ratio": mr, "max_sig_min": mmax}
        rat = ((np.maximum(na, nb) + 1.0) / (np.minimum(na, nb) + 1.0)).astype(np.float32)
        comp = sbr & ~same_drug & same_conc & (rat >= mr) & (np.maximum(na, nb) >= mmax)
        suite_masks[fid] = flags.write(out, fid, comp, fields={"n_sig_a": na, "n_sig_b": nb, "nsig_ratio": rat})
        fid = "dd_pair_shared_suite_class"
        sr = ctx["suite_rows"]
        mem = sr[sr["route"].isin([0, 1, 2])]
        sets_by = [set() for _ in range(len(ctx["drug_df"]))]
        for dr, key in zip(mem["drug_rank"].to_numpy(np.int64), mem["class_key"].astype(str)):
            sets_by[int(v["row_of"][int(dr)])].add(key)
        Ms = _membership(sets_by, len(sets_by))
        nsc = (Ms @ Ms.T).toarray().astype(np.int16)[np.ix_(drow, drow)]
        suite_masks[fid] = flags.write(out, fid, ~same_drug & (nsc >= 1), fields={"n_shared_classes": nsc})
    for f, m in list(dd_masks.items()) + list(suite_masks.items()):
        tallies[f] = int(np.sum(m))
    return {"tallies": tallies, "thresholds": ths, "dd_pair_masks": dd_masks, "suite_dd_pair_masks": suite_masks}


def flag_drugs(out, ctx) -> dict:
    """The drug, dd and (dd, gene) flags of 7.2 from crossref/drugs values and the suite classes."""
    d = ctx["drug_df"]
    tallies, masks, dd_masks = {}, {}, {}
    nb_ = d["n_targets_both"].to_numpy(np.int64)
    nt = d["n_tahoe_only"].to_numpy(np.int64)
    nc = d["n_chembl_only"].to_numpy(np.int64)
    n_tahoe, n_ch = nb_ + nt, nb_ + nc
    ngr = np.array([len([x for x in s.split(";") if x]) for s in _text(d["shared_hgnc_groups"])], dtype=np.int16)
    i16 = {"n_tahoe_only": nt.astype(np.int16), "n_chembl_only": nc.astype(np.int16),
           "n_targets_both": nb_.astype(np.int16)}
    disjoint = (n_tahoe > 0) & (n_ch > 0) & (nb_ == 0)
    specs = (("drug_targets_disjoint", disjoint, ("n_tahoe_only", "n_chembl_only")),
             ("drug_targets_partial_overlap", (nb_ > 0) & (nt > 0) & (nc > 0),
              ("n_targets_both", "n_tahoe_only", "n_chembl_only")),
             ("drug_chembl_targets_strict_superset", (nb_ > 0) & (nt == 0) & (nc > 0), ("n_targets_both",
                                                                                     "n_chembl_only")),
             ("drug_tahoe_targets_strict_superset", (nb_ > 0) & (nc == 0) & (nt > 0), ("n_targets_both",
                                                                                    "n_tahoe_only")),
             ("drug_targets_only_chembl", (n_tahoe == 0) & (n_ch > 0), ("n_chembl_only",)),
             ("drug_targets_only_tahoe", (n_tahoe > 0) & (n_ch == 0), ("n_tahoe_only",)))
    for fid, comp, fl in specs:
        masks[fid] = flags.write(out, fid, comp, fields={f: i16[f] for f in fl})
    fid = "drug_targets_disjoint_shared_hgnc_group"
    masks[fid] = flags.write(out, fid, disjoint & (ngr > 0), fields={"n_shared_hgnc_groups": ngr})
    sr = ctx.get("suite_rows")
    if sr is not None:
        rules = ctx["suite_rules"]
        row_of = pd.Series(np.arange(len(d)), index=d["drug_rank"].to_numpy(np.int64))
        DR = len(d)
        both = np.zeros(DR, dtype=bool)
        moa, cls = [set() for _ in range(DR)], [set() for _ in range(DR)]
        for dr, key, route, bt in zip(sr["drug_rank"].to_numpy(np.int64), sr["class_key"].astype(str),
                                      sr["route"].to_numpy(np.int64), sr["both_tubulin_rules"].to_numpy(bool)):
            i = int(row_of[int(dr)])
            both[i] |= bool(bt) and route in (0, 1, 2)
            if route == 3:
                moa[i].add(key)
            elif route in (0, 1, 2):
                cls[i].add(key)
        masks["drug_suite_both_tubulin_rules"] = flags.write(out, "drug_suite_both_tubulin_rules", both)
        n_m = np.array([len(x) for x in moa], dtype=np.int16)
        n_s = np.array([len(x) for x in cls], dtype=np.int16)
        comp = np.array([bool(a) and bool(b) and not (a & b) for a, b in zip(moa, cls)], dtype=bool)
        masks["drug_suite_moa_classes_disjoint"] = flags.write(out, "drug_suite_moa_classes_disjoint", comp,
                                                               fields={"n_moa_classes": n_m, "n_suite_classes": n_s})
        T = [set(x.split(";")) - {""} for x in _text(d["tahoe_targets"])]
        C = [{s.upper() for s in x.split(";")} - {""} for x in _text(d["chembl_human_targets"])]
        linked = list(rules.get("linked_targets") or [])
        nl = np.array([sum(bool(set(x.get("chembl") or ()) & c) and bool(set(x.get("tahoe") or ()) & t)
                           for x in linked) for t, c in zip(T, C)], dtype=np.int16)
        masks["drug_suite_targets_linked"] = flags.write(out, "drug_suite_targets_linked", nl > 0,
                                                         fields={"n_linked_pairs": nl})
        effect = {str(k): str(v.get("effect") or "") for k, v in (rules.get("classes") or {}).items()
                  if not str(k).startswith("_")}
        trans = np.array([any(effect.get(k) == "translation" for k in c) for c in cls], dtype=bool)
        drow = row_of.reindex(ctx["dd_keys"]["drug_rank"].to_numpy(np.int64)).to_numpy().astype(np.int64)
        fid = "dd_suite_class_translation"
        dd_masks[fid] = flags.write(out, fid, trans[drow])
        fid = "dd_gene_suite_class_translation_lfc_gt_0"
        G, D = ctx["G"], ctx["D"]
        comp = np.zeros((D, G), dtype=bool)
        rows = np.flatnonzero(dd_masks["dd_suite_class_translation"])
        if rows.size:
            for b0 in range(0, G, DT_GENE_BLOCK):
                b1 = min(G, b0 + DT_GENE_BLOCK)
                with np.errstate(invalid="ignore"):
                    comp[rows, b0:b1] = read_block(_p(out, "atlas/effects/DD_lfc.npy"), (rows, slice(b0, b1))) > 0
        m = flags.write(out, fid, comp)
        tallies[fid] = int(m.sum())
        del comp, m
    for f, m in list(masks.items()) + list(dd_masks.items()):
        tallies[f] = int(np.sum(m))
    return {"tallies": tallies, "drug_masks": masks, "dd_masks": dd_masks}


def flag_tests(out, ctx) -> dict:
    """dt_gene_is_class_target: the token is a target of the test's class (dense while n_tests x G fits the dense
    storage, sparse record beyond)."""
    fid = "dt_gene_is_class_target"
    cl = ctx["dt_classes"]
    G = ctx["G"]
    n_tests = 2 * len(cl)
    tl_, cl_ = [], []
    for c, cols in zip(cl["class_id"].to_numpy(np.int64), cl["target_cols"]):
        cols = np.asarray(cols if cols is not None else [], dtype=np.int64)
        for d in (0, 1):
            tl_.append(np.full(cols.size, 2 * c + d, dtype=np.int64))
            cl_.append(cols)
    t = np.concatenate(tl_) if tl_ else np.zeros(0, np.int64)
    g = np.concatenate(cl_) if cl_ else np.zeros(0, np.int64)
    o = np.lexsort((g, t))
    t, g = t[o], g[o]
    if n_tests * G <= flags.storage_dense_max():
        m = np.zeros((n_tests, G), dtype=bool)
        m[t, g] = True
        final = flags.write(out, fid, m)
        n = int(final.sum())
    else:
        final = flags.write(out, fid, np.ones(t.size, dtype=bool), evaluated=(t, g))
        n = int(np.sum(final))
    return {"tallies": {fid: n}}


def write_flag_ids(out, ctx, fr) -> None:
    """The flag_ids columns of drugs, dds, suite_name_rule_gene_pairs and suite_drug_pairs, then those tables."""
    d = ctx["drug_df"].copy()
    dm = fr["drug_masks"]
    d["flag_ids"] = flags.ids_column(dm) if dm else ""
    common.write_table(d, out, f"{CR}/drugs.parquet")
    dds = dd_table(ctx["drug_df"], ctx["dd_keys"])
    row_of = pd.Series(np.arange(len(d)), index=d["drug_rank"].to_numpy(np.int64))
    drow = row_of.reindex(ctx["dd_keys"]["drug_rank"].to_numpy(np.int64)).to_numpy().astype(np.int64)
    mm = {f: np.asarray(m, dtype=bool)[drow] for f, m in dm.items()}
    mm.update({f: np.asarray(m, dtype=bool) for f, m in fr["dd_masks"].items()})
    dds["flag_ids"] = flags.ids_column(mm) if mm else ""
    common.write_table(dds, out, f"{CR}/dds.parquet")
    sn = ctx.get("suite_name_pairs")
    if sn is not None:
        sn = sn.copy()
        k, m = ctx.get("suite_pair_flag_keys", (np.zeros(0, np.int64), np.zeros(0, bool)))
        pos, found = _lookup(k, _key(sn["col_lo"].to_numpy(), sn["col_hi"].to_numpy()))
        hit = found & (m[pos] if m.size else False)
        sn["flag_ids"] = flags.ids_column({"pair_pseudogene_or_readthrough_name_rule": hit}) if len(sn) else ""
        common.write_table(sn, out, f"{CR}/suite_name_rule_gene_pairs.parquet")
    if ctx.get("suite_rows") is not None:
        sm = fr.get("suite_dd_pair_masks") or {}
        w = common.PartWriter(out, f"{CR}/suite_drug_pairs.parquet", "dd")
        for a, b, df in suite_drug_pair_blocks(ctx):
            df["flag_ids"] = flags.ids_column({f: np.asarray(x)[a, b] for f, x in sm.items()}) if sm else ""
            w.write(df)
        w.close()


# ----------------------------------------------------------------------------- run
GENE_COLS = ["col", "symbol", "hgnc_matched_by", "hgnc_symbol", "hgnc_name", "locus_type", "gene_groups", "chrom",
             "start", "end", "strand"]
DRUG_REF_COLS = ["drug_rank", "drug", "is_vehicle", "targets", "moa-broad", "moa-fine", "human-approved",
                 "clinical-trials", "pubchem_cid", "name_without_bracket_suffix", "salt_words_removed", "chembl_parent",
                 "chembl_pref_name"]
CT_COLS = ["drug_rank", "record", "parent_chembl_id", "parent_chosen", "moa_text", "action_type", "target_chembl_id",
           "target_pref_name", "target_type", "target_organism", "human", "target_symbols", "target_cols"]


def _atlas(out, rel, columns, info):
    p = _p(out, rel)
    df = pd.read_parquet(p, columns=columns)
    info["inputs_used"][rel] = "ok"
    return df


def run_part(out, opts) -> dict:
    """The crossref part (5): gene pairs, read-sharing pairs, drugs, drug-doses, drug-dose pairs, drug-target classes
    and comparisons, the suite-list files with the option, then the flag pass and the tables with flag_ids."""
    t0 = time.time()
    info = info_base(PART, sys.modules[__name__], opts)
    os.makedirs(_p(out, CR), exist_ok=True)
    gk = keys.read(out, "gene", ["col"])
    G = len(gk)
    ddk = keys.read(out, "dd", ["dd", "drug_rank"]).sort_values("dd").reset_index(drop=True)
    D = len(ddk)
    drk = keys.read(out, "drug", ["drug_rank", "is_vehicle"])
    genes = _ref(out, "genes.parquet", GENE_COLS, info).sort_values("col").reset_index(drop=True)
    if len(genes) != G:
        raise ValueError(f"crossref: reference/genes.parquet has {len(genes)} rows, the run {G} tokens")
    hs = _ref(out, "hgnc_symbols.parquet", ["hgnc_id", "kind", "symbol", "cols"], info)
    idx = symbol_index(genes, hs)
    del hs
    eg = _atlas(out, "atlas/effects/genes.parquet", ["col", "pooled_cpm"], info).sort_values("col")
    cpm = eg["pooled_cpm"].to_numpy(np.float64)
    if cpm.size != G:
        raise ValueError(f"crossref: atlas/effects/genes.parquet pooled_cpm has {cpm.size} values, not G = {G}")
    ctx = {"G": G, "D": D, "genes": genes, "pooled_cpm": cpm, "dd_keys": ddk}
    # gene pairs (5.1)
    ctx["pair_keys"], ctx["pair_bits"] = pair_keys(out, info)
    members = _ref(out, "gene_set_members.parquet", ["set_id", "cols"], info)
    sindex = _ref(out, "gene_set_index.parquet", ["set_id", "source", "n_present"], info)
    ctx["sets"] = set_matrix(members, sindex, G)
    del members
    ctx["string"] = string_pairs(_ref(out, "string_proteins.parquet", ["protein", "cols"], info),
                                 _ref(out, "string_links.parquet", ["protein_a", "protein_b", "combined_score"],
                                      info), ctx["pair_keys"])
    compara = _ref(out, "compara_pairs.parquet", ["identity_ab", "identity_ba", "homology_types", "cols_a",
                                                   "cols_b"], info)
    rs = read_sharing_table(compara, pseudogene_pairs(genes, idx))
    del compara
    ctx["read_sharing"] = rs
    common.write_table(rs, out, f"{CR}/read_sharing_pairs.parquet")
    info["rows"]["read_sharing_pairs"] = len(rs)
    write_gene_pairs(out, ctx, info)
    ctx.pop("sets")
    ctx.pop("string")
    log(f"xref crossref: {info['rows']['gene_pairs']:,} gene pairs, {len(rs):,} read-sharing pairs")
    rules = mechanisms.suite_rules(opts)
    if rules is not None:
        sp = suite_name_rule_pairs(genes, idx)
        ks = sorted(sp)
        ctx["suite_name_pairs"] = pd.DataFrame({
            "col_lo": np.array([k[0] for k in ks], dtype=np.int32), "col_hi": np.array([k[1] for k in ks],
                                                                                        dtype=np.int32),
            "pseudogene_one_digit_stem": np.array([sp[k][0] for k in ks], dtype=bool),
            "readthrough_name_rule": np.array([sp[k][1] for k in ks], dtype=bool)})
        info["rows"]["suite_name_rule_gene_pairs"] = len(ks)
    # drugs and drug-doses (5.2)
    drugs = _ref(out, "drugs.parquet", DRUG_REF_COLS, info).sort_values("drug_rank").reset_index(drop=True)
    ct = _ref(out, "chembl_drug_targets.parquet", CT_COLS, info)
    mol = _ref(out, "chembl_molecules.parquet", ["chembl_id", "atc_codes"], info)
    drug_df = drug_table(drugs, ct, mol, genes, idx)
    ctx["drug_df"] = drug_df
    info["rows"]["drugs"] = len(drug_df)
    info["rows"]["dds"] = D
    info["counts"]["drugs_with_chembl_parent"] = int((_text(drug_df["chembl_parent"]) != "").sum())
    # drug-dose pairs (5.3)
    dda = _atlas(out, "atlas/effects/drugdoses.parquet", ["dd", "n_sig_genes", "conc", "unit"], info)
    ctx["dd_atlas"] = dda.sort_values("dd").reset_index(drop=True)
    cos = np.full((D, D), np.nan, dtype=np.float32)
    sim_rel = "embed/drug_similarity.parquet"
    if os.path.exists(_p(out, sim_rel)):
        sim = _atlas(out, sim_rel, ["dd", "other_dd", "cos_pooled"], info)
        cos[sim["dd"].to_numpy(np.int64), sim["other_dd"].to_numpy(np.int64)] = sim["cos_pooled"].to_numpy(
            np.float32)
        del sim
    else:
        info["inputs_used"][sim_rel] = "absent"
    ctx["cos"] = cos
    write_drug_pairs(out, ctx, info)
    # suite lists (5.5)
    suite_rows = None
    if rules is not None:
        suite_rows = mechanisms.suite_classes(drugs, ct, mol, rules)
        for c, dt in (("drug_rank", np.int32), ("route", np.int8), ("rule_index", np.int16)):
            suite_rows[c] = suite_rows[c].astype(dt)
        for c in ("both_tubulin_rules", "listed_not_member"):
            suite_rows[c] = suite_rows[c].astype(bool)
        ci, lc = suite_tables(rules, _suite_control_sets(opts), drug_df)
        common.write_table(suite_rows, out, f"{CR}/suite_drug_classes.parquet")
        common.write_table(ci, out, f"{CR}/suite_class_index.parquet")
        common.write_table(lc, out, f"{CR}/line_controls.parquet")
        info["rows"].update({"suite_drug_classes": len(suite_rows), "suite_class_index": len(ci),
                             "line_controls": len(lc)})
        ctx["suite_index"] = ci
        ctx["suite_rules"] = rules
    ctx["suite_rows"] = suite_rows
    # drug-target classes and comparisons (5.4)
    comp = np.sort(drk.loc[~drk["is_vehicle"].astype(bool), "drug_rank"].to_numpy(np.int64))
    ctx["compounds"] = comp
    mem, cl = target_members(drug_df, ct, suite_rows, ctx.get("suite_index"), comp, idx)
    ctx["dt_members"], ctx["dt_classes"] = mem, cl
    common.write_table(mem, out, f"{CR}/drug_target_members.parquet")
    common.write_table(cl, out, f"{CR}/drug_target_classes.parquet")
    info["rows"].update({"drug_target_members": len(mem), "drug_target_classes": len(cl)})
    drug_target_tests(out, ctx, info)
    log(f"xref crossref: {len(cl):,} drug-target classes, {2 * len(cl):,} tests x {G:,} tokens")
    # flags (7.2), then the tables with flag_ids
    fr = {}
    tallies, ths = {}, {}
    for fn in (flag_pairs, flag_drugs, flag_tests):
        r = fn(out, ctx)
        tallies.update(r.pop("tallies"))
        ths.update(r.pop("thresholds", {}))
        fr.update(r)
    write_flag_ids(out, ctx, fr)
    info["flag_thresholds"] = ths
    info["flags"] = tallies
    return info_finish(info, t0)


# ----------------------------------------------------------------------------- need (5.7)
def _count_tests(out, opts):
    """2 x classes counted from reference/drugs.parquet and chembl_drug_targets.parquet (suite classes with the
    option), or DT_TESTS_PLAN when reference/ is absent."""
    if not out or not os.path.exists(_p(out, "reference/drugs.parquet")):
        return DT_TESTS_PLAN
    try:
        dr = xref_registry.read(out, "reference/drugs.parquet", __name__, ["is_vehicle", "targets", "moa-fine"])
        cls = set()
        for v, t, f in zip(dr["is_vehicle"].astype(bool), dr["targets"], dr["moa-fine"]):
            if not v:
                cls |= {(0, "" if f is None else str(f), s) for s in mechanisms.target_text_split(t)}
        rel = "reference/chembl_drug_targets.parquet"
        if os.path.exists(_p(out, rel)):
            ct = xref_registry.read(out, rel, __name__, ["parent_chosen", "human", "target_type", "action_type",
                                                          "target_symbols"])
            ct = ct[ct["parent_chosen"].astype(bool) & ct["human"].astype(bool)
                    & ct["target_type"].fillna("").astype(str).isin(DT_MEMBER_TYPES)]
            for a, s in zip(_text(ct["action_type"]), _text(ct["target_symbols"])):
                cls |= {(1, a, x.strip()) for x in s.split(";") if x.strip()}
        n = 2 * len(cls)
        rules = mechanisms.suite_rules(opts)
        if rules is not None:
            n += 2 * sum(len(v.get("targets") or []) for k, v in (rules.get("classes") or {}).items()
                         if not str(k).startswith("_"))
        return n
    except Exception:  # noqa: BLE001
        return DT_TESTS_PLAN


def _n_pairs(out):
    """Rows of the relations table, the planning count of gene pairs (an upper bound of its unordered pairs). The
    other PAIR_SOURCES tables add none: comparisons/level_pairs holds the ordered relations pairs (request xref--2)."""
    import pyarrow.parquet as pq
    p = _p(out, PAIR_SOURCES[0][1]) if out else ""
    return int(pq.ParquetFile(p).metadata.num_rows) if p and os.path.exists(p) else 0


def need_part(dims, opts) -> common.Need:
    """Phases (one after the other, each with the part's context and the imported libraries): S STRING token pairs,
    P gene-pair blocks, F pair flags, Q drug-dose pairs, T drug-target tests (gene blocks, then write frames), V the
    dense (test, gene) and (dd, gene) flags; disk and temporaries of 5.7. Bytes per unit are the resident sizes
    measured in the fix step of review XR-1..XR-5 (W/fix/scripts probes)."""
    G, D, DR = int(dims.G), int(dims.D), int(getattr(dims, "DR", 0) or 0)
    out = getattr(opts, "out", None)
    n_pairs = _n_pairs(out) if out else 0
    if not n_pairs:
        n_pairs = 100 * G
    n_links = STRING_LINKS_PLAN if not out else 0
    if out and os.path.exists(_p(out, "reference/string_links.parquet")):
        import pyarrow.parquet as pq
        n_links = int(pq.ParquetFile(_p(out, "reference/string_links.parquet")).metadata.num_rows)
    n_tests = _count_tests(out, opts)
    n_rows = n_tests * G
    nC = max(DR - 1, 1) if DR else max(D // 3, 1)
    blk = min(DT_GENE_BLOCK, max(G, 1))
    ctx_b = G * CTX_GENE_BYTES + D * D * 4
    per = max(1, DT_WRITE_ROWS // max(G, 1))
    dense_pairs = 2 * G * G if G * G <= flags.storage_dense_max() else 0
    dense_tests = 2 * n_rows if n_rows <= flags.storage_dense_max() else n_tests * 64 * 16
    suite = bool(getattr(opts, "with_suite_lists", False))
    holds = {"S STRING token pairs": n_pairs * 15 + n_links * 16 + min(STRING_LINK_BLOCK, n_links) * STRING_BLOCK_BYTES,
             "P gene-pair blocks": n_pairs * 21 + min(PAIR_BLOCK, n_pairs) * GP_BLOCK_BYTES,
             "F pair flags": n_pairs * PAIR_FLAG_BYTES + dense_pairs + 32_000_000,
             "Q drug-dose pairs": min(DD_PAIR_ROWS, D * D) * DD_PAIR_BYTES + D * D * 30,
             "T drug-target tests": max(D * blk * 30 + nC * blk * 80, min(per, n_tests) * G * DT_ROW_BYTES)
             + n_tests * blk * 16,
             "V dense test and dd-gene flags": max(dense_tests, 2 * D * G if suite else 0)}
    holds = {k: (v + ctx_b) / 1e9 for k, v in holds.items()}
    peak = max(holds, key=holds.get)
    n_dd = D * (D - 1)
    disk = {f"{CR}/gene_pairs.parquet": 50_000 + n_pairs * GP_DISK_BYTES,
            f"{CR}/read_sharing_pairs.parquet": 1_000_000,
            f"{CR}/drug_pairs.parquet": 50_000 + n_dd * DDP_DISK_BYTES,
            f"{CR}/drug_target_comparisons.parquet": n_rows * 12,
            f"{CR}/drugs.parquet": max(DR, 1) * 600 + 50_000, f"{CR}/dds.parquet": D * 300 + 50_000,
            f"{CR}/drug_target_members.parquet": 200_000, f"{CR}/drug_target_classes.parquet": 200_000,
            f"{CR}/info.json": 20_000}
    for n in ("gene_pairs", "drug_pairs", "drug_target_comparisons"):
        disk[f"{CR}/{n}_parts.json"] = 50_000
    bound = {f"{CR}/drug_target_comparisons.parquet": n_rows * 26,
             f"{CR}/gene_pairs.parquet": 50_000 + n_pairs * (GP_ROW_FIXED + 4 * GP_SHARED_SETS_BOUND),
             f"{CR}/drug_pairs.parquet": 50_000 + n_dd * DDP_ROW_FIXED}
    if bool(getattr(opts, "with_suite_lists", False)):
        disk.update({f"{CR}/suite_drug_pairs.parquet": n_dd * 4, f"{CR}/suite_drug_pairs_parts.json": 50_000,
                     f"{CR}/suite_name_rule_gene_pairs.parquet": 200_000,
                     f"{CR}/suite_drug_classes.parquet": 100_000, f"{CR}/suite_class_index.parquet": 20_000,
                     f"{CR}/line_controls.parquet": 20_000})
    fdisk, fbound = flag_disk(dims, PART, opts, sizes={"dt_test": n_tests},
                              evaluated={("gene", "gene_b"): n_pairs})
    disk.update(fdisk)
    bound.update(fbound)
    tmp = {f"tmp:{CR}/.dt_stats.tmp": n_rows * 8 + 128}
    return common.Need(stage="xref", mem_holds={peak: holds[peak], IMPORTS_HOLD: base_hold_gb(G)}, disk_bytes=disk,
                       tmp_bytes=tmp,
                       notes=[f"crossref: peak hold {peak}", f"{n_pairs:,} gene pairs, {n_tests:,} tests"],
                       disk_bound=bound)
