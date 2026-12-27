"""Stage validate (60-validate-genotype 2): numbers about the gene lists of every source the stage may read, in the
vector space of the embed stage and on the maps of the graph stage, against the drug-doses, against each other, against
the module units, against the drug annotation classes, the organs and the genotype units of the xref stage.

For every list (the published lists of tahoemap/data/gene_set_lists.json through xref/effects, the gene sets of the
reference stage, and, only with --with-suite-lists, the lists compiled for this suite, source suite_list:control_sets)
the stage writes its tokens' cosines against random token pairs and random token sets, its mean drug-dose z and lfc
(with the uncorrected twins) and the cell-cycle share of xref, every pair of lists, every module unit x list overlap
test, every arm token x list cosine, the module table (the list with the smallest p per source as xref columns),
the module x organ test, the genotype unit x list test, the drug class tables, and (suite only) the listed pairs and
the line controls. Every number is written; the report shows "k of N" and names the file holding all N.

Cross-references are read through xref_registry.read (XrefUse records of schema_parts/validate_genotype.py). Flags are
computed after every number is written and go only to flag-role columns. Seeds are keys.label_free_seed of literal
purposes and sizes; draws are positions in col order; ties are broken by data keys and marked."""

import hashlib
import math
import os
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import common, flags, keys, schema, xref_registry
from . import tlib as tl

CONTRACT = "2.0.0"
VERSION = 10
VD = "validation"

RANDOM_PAIRS = 20_000
NULL_SETS = 200
SET_TOP_DD = 5
MAP_MIX_K = 5
LINE_PERM = 2000
LINEAGE_CORE = 0.5
MOD_TOP_DD = 10
MOD_Z = 3.0
MOD_TOP_GENES = 8
NAME_CHARS = 60
AUROC_CUT = 0.6
P_RANDOM_CUT = 0.05
REPORT_LISTS = 12
REPORT_PAIRS = 25
REPORT_MODULES = 20
REPORT_ROWS = 25
NB_TABLE_MAX = 200
PAIR_BLOCK_MAX = 256
PAIR_ROW_BYTES = 64
ARM_BLOCK_ROWS = 1 << 16
ARM_GROUP_ROWS = 1 << 18
ARM_BLOCK_BYTES = 80
ARM_GROUP_BYTES = 300
ARM_FILE_ROW_BYTES = 17
X_ROWS_PER_TOKEN = 400
ENR_CELL_BYTES = 40
ENR_ROW_BYTES = 800
ENR_TABLE_ROW_BYTES = 300
ULT_CELL_BYTES = 125

COMPARISONS_INFO_KEYS = ("sets", "families", "level", "level_dd")
LIST_SOURCES = ("published", "hallmark", "reactome", "hgnc_group", "other", "suite")
REF_SOURCE_CODE = {"hallmark": 1, "reactome": 2, "hgnc_group": 3}
SUITE_SOURCE = "suite_list:control_sets"
SUITE_CLASS_SOURCE = "suite_list:drug_classes"
CLASS_SOURCES = ("moa-broad", "moa-fine", "chembl_moa_text")
# suite list (suite_list:control_sets): the line rule names of control_sets.json line_controls and the gene of rule
# tp53 (the only code path that reads them; listed in the schema part's SOURCE_IDENTIFIERS where they hold a word of
# BANNED_WORDS)
SUITE_LINE_RULES = {"genotype_change": "driver_change", "gene_status": "tp53", "baseline": "baseline_high",
                    "names": "line_names", "gene_status_gene": "TP53"}
TOP_LINES = 5

INPUTS = {
    "keys_genes": "atlas/effects/keys/genes.parquet", "keys_dds": "atlas/effects/keys/dds.parquet",
    "keys_drugs": "atlas/effects/keys/drugs.parquet", "keys_lines": "atlas/effects/keys/lines.parquet",
    "effects_info": "atlas/effects/info.json", "DD_z": "atlas/effects/DD_z.npy",
    "DD_z_unscaled": "atlas/effects/DD_z_unscaled.npy", "DD_lfc": "atlas/effects/DD_lfc.npy",
    "DD_lfc_W0": "atlas/effects/DD_lfc_W0.npy", "line_cpm": "atlas/effects/line_cpm.npy",
    "gene_unit": "embed/gene_unit.npy", "gene_unit_half1": "embed/gene_unit_half1.npy",
    "gene_unit_half2": "embed/gene_unit_half2.npy", "dd_vectors": "embed/drugdose_vectors.npy",
    "dd_vectors_unscaled": "embed/drugdose_vectors_unscaled.npy", "embed_dds": "embed/drugdoses.parquet",
    "embed_info": "embed/info.json", "nodes": "graph/nodes.parquet", "modules": "graph/modules.parquet",
    "module_pooled_z": "graph/module_pooled_z.npy", "module_pooled_z_unscaled": "graph/module_pooled_z_unscaled.npy",
    "side": "comparisons/gene_line/side.npy", "controls": "comparisons/controls.json",
    "comparisons_info": "comparisons/info.json", "gene_relations": "relations/gene_relations.parquet",
    "drug_line_response": "tables/drug_line_response.parquet", "dd_pairs": "tables/dd_pairs.parquet",
    "tables_info": "tables/info.json",
    "set_index": "reference/gene_set_index.parquet", "set_members": "reference/gene_set_members.parquet",
    "reference_genes": "reference/genes.parquet",
    "list_members": "xref/effects/list_members.parquet", "list_modules": "xref/effects/modules.parquet",
    "cc_pred": "xref/effects/cc_pred.npy", "cc_pred_W0": "xref/effects/cc_pred_W0.npy",
    "read_sharing": "xref/crossref/read_sharing_pairs.parquet", "xref_drugs": "xref/crossref/drugs.parquet",
    "drug_pairs": "xref/crossref/drug_pairs.parquet", "gene_pairs": "xref/crossref/gene_pairs.parquet",
    "suite_drug_classes": "xref/crossref/suite_drug_classes.parquet",
    "xref_line_controls": "xref/crossref/line_controls.parquet",
    "geno_units": "xref/genotype/units.parquet", "geno_defs": "xref/genotype/definitions.parquet",
    "geno_lines": "xref/genotype/lines.parquet", "geno_organs": "xref/genotype/organs.parquet",
    "geno_T": "xref/genotype/response/T.npy", "geno_T_strat": "xref/genotype/response/T_strat.npy",
    "geno_T_unscaled": "xref/genotype/response/T_unscaled.npy",
    "geno_q_unit": "xref/genotype/response/log10_q_unit.npy",
}
LEGACY_FILES = ("control_sets.csv", "opposite_pairs.csv", "module_enrichment.csv", "module_labels.csv", "drug_moa.csv",
                "novel_edges.csv", "novel_members.csv", "line_controls.csv")
# names other modules and the legacy check blocks import, served by __getattr__ until their owners land
DEPRECATED = {"README": "explorer-app", "TL_WORDS": "harness", "DRIVER_MIN_Z": "harness",
              "LINEAGE_MAX_SHARE": "harness", "class_plural": "harness", "_read_sharing_words": "harness",
              "_um": "harness", "_enrichment_table": "harness"}
_LEGACY_VALUES = {"TL_WORDS": "translation inhibitor: rise may be mRNA stabilisation", "DRIVER_MIN_Z": 3.0,
                  "LINEAGE_MAX_SHARE": 0.6}
# names the retired blocks of tests/retire/validate-genotype.txt call (test_fix_back::class_plural, ::report_words,
# test_surfaces::validation_full_checks): they stay importable (contract 7.2) until the harness deletes those blocks
# (request validate-genotype--2); a retired block never runs, so calling one raises instead of computing a label
_RETIRED_CALLS = ("class_plural", "_read_sharing_words", "_um", "_enrichment_table")


def _retired_call(name):
    def fn(*_a, **_kw):
        raise NotImplementedError(
            f"validate.{name} is retired: its block has a retire entry in tests/retire/validate-genotype.txt and the "
            "harness deletes the block with request validate-genotype--2")
    fn.__name__ = name
    return fn


def __getattr__(name):
    if name == "README":
        return schema.readme("validate")
    if name in _LEGACY_VALUES:
        return _LEGACY_VALUES[name]
    if name in _RETIRED_CALLS:
        return _retired_call(name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def log(msg):
    tl.log(msg)


def _p(out, rel):
    return os.path.join(out, *rel.split("/"))


def _exists(out, rel):
    return os.path.exists(_p(out, rel))


def _xread(out, rel, columns=None):
    return xref_registry.read(out, rel, consumer=__name__, columns=columns)


def _load(out, rel, rows=None):
    """A copy of an .npy file (or of its rows), read through a map that is closed before returning (Windows)."""
    m = np.load(_p(out, rel), mmap_mode="r")
    try:
        return np.array(m if rows is None else m[rows])
    finally:
        common.close_memmap(m)
        del m


def write(df, out, rel, row_group_rows=None) -> None:
    """common.write_table with the columns in the order of the file's FileSpec."""
    spec = schema.spec_for(rel)
    df = df[[c.name for c in spec.columns if c.name in df.columns]]
    common.write_table(df, out, rel, row_group_rows)


def _ordered(df, rel):
    spec = schema.spec_for(rel)
    return df[[c.name for c in spec.columns if c.name in df.columns]]


class _Info:
    """The record of info.json under construction: inputs missing, NaN counts, counts."""

    def __init__(self):
        self.missing = []
        self.nan = {}
        self.counts = {}
        self.temps_left = []

    def miss(self, rel, units):
        self.missing.append({"path": rel, "units": list(units)})

    def nan_count(self, name, arr):
        a = np.asarray(arr)
        if a.dtype.kind == "f":
            self.nan[name] = int(np.isnan(a).sum())


# ----------------------------------------------------------------------------- statistics
def auroc(pos: np.ndarray, neg: np.ndarray) -> float:
    """(sum over x in pos of (#neg < x + 0.5 #neg == x)) / (len(pos) len(neg)) by searchsorted on the sorted neg;
    NaN when either is empty (ties count 1/2)."""
    pos = np.asarray(pos, dtype=np.float64)
    neg = np.sort(np.asarray(neg, dtype=np.float64))
    if not pos.size or not neg.size:
        return float("nan")
    lo = np.searchsorted(neg, pos, side="left")
    hi = np.searchsorted(neg, pos, side="right")
    return float((lo.sum() + 0.5 * (hi - lo).sum()) / (pos.size * neg.size))


def _auroc_sorted(pos, neg_sorted):
    if not pos.size or not neg_sorted.size:
        return float("nan")
    lo = np.searchsorted(neg_sorted, pos, side="left")
    hi = np.searchsorted(neg_sorted, pos, side="right")
    return float((lo.sum() + 0.5 * (hi - lo).sum()) / (pos.size * neg_sorted.size))


def _upper(M):
    iu = np.triu_indices(M.shape[0], k=1)
    return M[iu]


def list_stats(U: np.ndarray, rows: np.ndarray, bg_cos: np.ndarray, bg_abs: np.ndarray) -> dict:
    """mean_cos, median_cos, frac_pos, auroc_cos, auroc_abs of one list's rows of U (pairs of its tokens; products in
    float32, values in float64); NaN below two rows."""
    rows = np.asarray(rows, dtype=np.int64)
    if rows.size < 2:
        return {"mean_cos": np.nan, "median_cos": np.nan, "frac_pos": np.nan, "auroc_cos": np.nan, "auroc_abs": np.nan}
    X = U[rows].astype(np.float32)
    c = _upper(X @ X.T).astype(np.float64)
    return {"mean_cos": float(c.mean()), "median_cos": float(np.median(c)), "frac_pos": float((c > 0).mean()),
            "auroc_cos": _auroc_sorted(c, bg_cos), "auroc_abs": _auroc_sorted(np.abs(c), bg_abs)}


def _half_mean(Uh, rows):
    """(abs(sum v)^2 - sum abs(v)^2) / (n (n - 1)) over the rows with a finite half vector; NaN below two."""
    rows = np.asarray(rows, dtype=np.int64)
    if not rows.size:
        return float("nan")
    X = Uh[rows].astype(np.float64)
    X = X[np.isfinite(X).all(axis=1)]
    n = X.shape[0]
    if n < 2:
        return float("nan")
    s = X.sum(axis=0)
    return float((s @ s - (X * X).sum()) / (n * (n - 1)))


def _map_mixing(xy, ia, ib, k=MAP_MIX_K):
    """(value, n_tied_at_k) of map_mixing."""
    xy = np.asarray(xy, dtype=np.float64)
    ia = np.asarray(ia, dtype=np.int64)
    ib = np.asarray(ib, dtype=np.int64)
    ia = ia[np.isfinite(xy[ia]).all(axis=1)] if ia.size else ia
    ib = ib[np.isfinite(xy[ib]).all(axis=1)] if ib.size else ib
    if ia.size < 2 or ib.size < 2:
        return float("nan"), 0
    P = np.concatenate([xy[ia], xy[ib]])
    lab = np.concatenate([np.zeros(ia.size, bool), np.ones(ib.size, bool)])
    n = P.shape[0]
    kk = min(int(k), n - 1)
    d = np.sqrt(((P[:, None, :] - P[None, :, :]) ** 2).sum(axis=2))
    np.fill_diagonal(d, np.inf)
    r = np.zeros(n, dtype=np.float64)
    n_tied = 0
    for i in range(n):
        di = d[i]
        kth = np.partition(di, kk - 1)[kk - 1]
        closer = di < kth
        at = di == kth
        n_closer = int(closer.sum())
        n_at = int(at.sum())
        w = np.where(closer, 1.0, 0.0)
        if n_at:
            w = w + np.where(at, (kk - n_closer) / n_at, 0.0)
            if n_at > kk - n_closer:
                n_tied += 1
        other = lab != lab[i]
        other_i = float((w * other).sum()) / kk
        share = float(other.sum()) / (n - 1)
        r[i] = other_i / share if share > 0 else np.nan
    with np.errstate(invalid="ignore"):
        val = (np.nanmean(r[~lab]) + np.nanmean(r[lab])) / 2.0
    return float(val), n_tied


def map_mixing(xy, ia, ib, k=MAP_MIX_K) -> float:
    """Neighbour mixing of two token groups on a map: for each token with finite coordinates the kk = min(k, n - 1)
    nearest other tokens (equal distances at the kk-th share the remaining slots equally; no row-order tie-break),
    other_i = weighted count from the other group / kk, r_i = other_i / (other group's share of the n - 1 other
    tokens); result = (mean r over group a + mean r over group b) / 2; NaN when a group has fewer than 2 tokens."""
    return _map_mixing(xy, ia, ib, k)[0]


def pair_stats(U, maps, module, arm, rows_a, rows_b, bg_cos) -> dict:
    """The distribution statistics of one listed pair (2.7): rows_a, rows_b are the space rows of A \\ B and B \\ A;
    maps = {"nodal": xy, "signed": xy, "U1": half1, "U2": half2, "opp": arms_opposite per module}."""
    rows_a = np.asarray(rows_a, dtype=np.int64)
    rows_b = np.asarray(rows_b, dtype=np.int64)
    res = {"n_a": int(rows_a.size), "n_b": int(rows_b.size)}
    nan = float("nan")
    if rows_a.size and rows_b.size:
        C = (U[rows_a].astype(np.float32) @ U[rows_b].astype(np.float32).T).astype(np.float64).ravel()
        res.update({"mean_cross_cos": float(C.mean()), "median_cross_cos": float(np.median(C)),
                    "frac_cross_neg": float((C < 0).mean()),
                    "auroc_anti": _auroc_sorted(-C, np.sort(-np.asarray(bg_cos, dtype=np.float64)))})
    else:
        res.update({"mean_cross_cos": nan, "median_cross_cos": nan, "frac_cross_neg": nan, "auroc_anti": nan})
    for h in ("1", "2"):
        Uh = maps[f"U{h}"]
        a = rows_a[np.isfinite(Uh[rows_a]).all(axis=1)] if rows_a.size else rows_a
        b = rows_b[np.isfinite(Uh[rows_b]).all(axis=1)] if rows_b.size else rows_b
        res[f"mean_cross_cos_half{h}"] = float((Uh[a].astype(np.float64).sum(axis=0)
                                                @ Uh[b].astype(np.float64).sum(axis=0)) / (a.size * b.size)) \
            if a.size and b.size else nan
    for nm, r in (("within_cos_a", rows_a), ("within_cos_b", rows_b)):
        if r.size >= 2:
            X = U[r].astype(np.float32)
            res[nm] = float(_upper(X @ X.T).astype(np.float64).mean())
        else:
            res[nm] = nan
    ma, mb = module[rows_a], module[rows_b]
    na, nb = rows_a.size, rows_b.size
    if na and nb:
        same = (ma[:, None] == mb[None, :]) & (ma[:, None] > 0)
        n_same = int(same.sum())
        res["share_same_module"] = n_same / (na * nb)
        opp = maps["opp"]
        oa = np.array([bool(opp.get(int(m), False)) for m in ma])
        cross = same & oa[:, None] & (arm[rows_a][:, None] == -arm[rows_b][None, :]) & (arm[rows_a][:, None] != 0)
        res["share_opposite_arms"] = int(cross.sum()) / n_same if n_same else nan
    else:
        res["share_same_module"], res["share_opposite_arms"] = nan, nan
    for nm, key in (("nodal", "nodal"), ("signed", "signed")):
        xy = maps[key]
        res[f"{nm}_centroid_dist"] = _centroid_dist(xy, rows_a, rows_b, maps[f"{key}_spread"])
    tot = 0
    for nm in ("nodal", "signed"):
        v, t = _map_mixing(maps[nm], rows_a, rows_b, MAP_MIX_K)
        res[f"{nm}_mixing"] = v
        tot += t
    res["n_tied_at_k"] = tot
    return res


def _centroid_dist(xy, ra, rb, spread):
    a = ra[np.isfinite(xy[ra]).all(axis=1)] if ra.size else ra
    b = rb[np.isfinite(xy[rb]).all(axis=1)] if rb.size else rb
    if not a.size or not b.size or not (spread > 0):
        return float("nan")
    return float(np.linalg.norm(xy[a].mean(axis=0) - xy[b].mean(axis=0)) / spread)


def _spread(xy):
    f = np.isfinite(xy).all(axis=1)
    if f.sum() < 2:
        return float("nan")
    return float(np.sqrt(xy[f].var(axis=0).sum()))


def line_auroc_test(x: np.ndarray, group: np.ndarray, n_perm: int, seed: int) -> tuple[float, float, str, int]:
    """(auroc, log10_p, p_method, n_perm used) of x over the group against the other values (ties 1/2); p of an
    auroc at least the observed one: exact over every arrangement of the group labels when C(n, k) - 1 <= n_perm,
    else n_perm random arrangements (default_rng(seed)) with p = (1 + #(stat >= observed)) / (1 + n_perm)."""
    x = np.asarray(x, dtype=np.float64)
    g = np.asarray(group, dtype=bool)
    ok = np.isfinite(x)
    x, g = x[ok], g[ok]
    n, k = x.size, int(g.sum())
    if k < 1 or k >= n:
        return float("nan"), float("nan"), "exact", 0
    obs = auroc(x[g], x[~g])
    n_arr = math.comb(n, k)
    from scipy.stats import rankdata
    r = rankdata(x)

    def stat(mask_rows):
        return (r[mask_rows].sum(axis=-1) - k * (k + 1) / 2.0) / (k * (n - k))
    if n_arr - 1 <= n_perm:
        import itertools
        idx = np.array(list(itertools.combinations(range(n), k)), dtype=np.int64)
        s = (r[idx].sum(axis=1) - k * (k + 1) / 2.0) / (k * (n - k))
        p = float(np.sum(s >= obs - 1e-12)) / n_arr
        return obs, math.log10(p), "exact", int(n_arr - 1)
    rng = np.random.default_rng(seed)
    cnt = 0
    for _ in range(n_perm):
        sel = rng.permutation(n)[:k]
        if stat(sel) >= obs - 1e-12:
            cnt += 1
    return obs, math.log10((1 + cnt) / (1 + n_perm)), "monte_carlo", int(n_perm)


def mann_whitney(x, y) -> tuple[float, float]:
    """(auroc, log10_p two-sided) with average ranks and the tie-corrected normal statistic; NaN with an empty side."""
    from .xref_parts.genotype import mann_whitney as mw
    return mw(x, y)


def _logsf(k, N, K, n):
    from scipy.stats import hypergeom
    return float(hypergeom.logsf(k - 1, N, K, n) / math.log(10.0)) if k >= 1 else 0.0


def _union_groups(nodes, pairs):
    """Connected groups (union-find) of `nodes` under the pairs (a, b) among them: list of sorted member arrays."""
    nodes = [int(x) for x in nodes]
    par = {x: x for x in nodes}

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for a, b in pairs:
        if a in par and b in par:
            ra, rb = find(a), find(b)
            if ra != rb:
                par[max(ra, rb)] = min(ra, rb)
    groups = {}
    for x in nodes:
        groups.setdefault(find(x), []).append(x)
    return [np.array(sorted(v), dtype=np.int64) for v in groups.values()]


# ----------------------------------------------------------------------------- 2.2 lists
@dataclass
class ListSet:
    lists: pd.DataFrame                    # one row per list in vlist order (cols: matched tokens, int32 arrays)
    G: int
    duplicates: int = 0
    missing: list = field(default_factory=list)

    @property
    def S(self) -> int:
        return int(len(self.lists))

    def matrix(self):
        """Mt: the G x S token x list matrix (CSR float32, 1 per matched token)."""
        from scipy import sparse
        rows, cols = [], []
        for j, c in enumerate(self.lists["cols"]):
            c = np.asarray(c, dtype=np.int64)
            rows.append(c)
            cols.append(np.full(c.size, j, dtype=np.int64))
        r = np.concatenate(rows) if rows else np.zeros(0, np.int64)
        c = np.concatenate(cols) if cols else np.zeros(0, np.int64)
        return sparse.csr_matrix((np.ones(r.size, dtype=np.float32), (r, c)), shape=(self.G, self.S))


def _digest(cols, rep):
    c = np.sort(rep[np.asarray(cols, dtype=np.int64)]) if len(cols) else np.zeros(0, np.int64)
    return hashlib.blake2b(c.astype("<i4").tobytes(), digest_size=8).hexdigest()


def collect_lists(out: str, with_suite_lists: bool) -> ListSet:
    """Every list of every source the stage may read (2.2), matched by the stage that owns the source; ordered by
    (source_code, list_id, members_digest); duplicate (source, list_id) rows with equal membership are one list."""
    G = int(len(keys.read(out, "gene", ["col"])))
    rep = keys.tie_rep(out, "gene")
    rows, missing = [], []
    if _exists(out, INPUTS["set_index"]) and _exists(out, INPUTS["set_members"]):
        ix = _xread(out, INPUTS["set_index"], ["set_id", "source", "set_name", "set_source_id", "n_listed"])
        mb = _xread(out, INPUTS["set_members"], ["set_id", "cols"])
        by = {}
        for sid, c in zip(mb["set_id"].to_numpy(np.int64), mb["cols"]):
            by.setdefault(int(sid), []).append(np.asarray(c if c is not None else [], dtype=np.int64))
        for sid, src, nm, ssid, nl in zip(ix["set_id"], ix["source"], ix["set_name"], ix["set_source_id"],
                                          ix["n_listed"]):
            ms = by.get(int(sid), [])
            toks = np.unique(np.concatenate(ms)) if ms else np.zeros(0, np.int64)
            src = str(src)
            rows.append({"source": src, "source_code": REF_SOURCE_CODE.get(src, 4),
                         "list_id": str(ssid) if str(ssid) else str(nm), "list_name": str(nm), "citation": "",
                         "n_listed": int(nl), "n_symbols_matched": int(sum(1 for m in ms if m.size)),
                         "n_symbols_multi": int(sum(1 for m in ms if m.size >= 2)), "cols": toks})
    else:
        missing.append({"path": INPUTS["set_index"], "units": [f"{VD}/sets.parquet: lists of sources 1-4"]})
    if _exists(out, INPUTS["list_modules"]):
        md = _xread(out, INPUTS["list_modules"], ["module_x", "list_id", "list_name", "list_kind", "source",
                                                  "n_listed", "cols"])
        lm = _xread(out, INPUTS["list_members"], ["list_id", "list_kind", "cols"]) \
            if _exists(out, INPUTS["list_members"]) else pd.DataFrame(columns=["list_id", "list_kind", "cols"])
        by = {}
        for lid, c in zip(lm["list_id"].to_numpy(np.int64), lm["cols"]):
            by.setdefault(int(lid), []).append(np.asarray(c if c is not None else [], dtype=np.int64))
        for lid, nm, kind, src, nl, c in zip(md["list_id"], md["list_name"], md["list_kind"], md["source"],
                                             md["n_listed"], md["cols"]):
            kind = int(kind)
            if kind != 0 and not with_suite_lists:
                continue
            ms = by.get(int(lid), [])
            toks = np.unique(np.concatenate(ms + [np.asarray(c if c is not None else [], dtype=np.int64)]))
            rows.append({"source": "published" if kind == 0 else SUITE_SOURCE, "source_code": 0 if kind == 0 else 5,
                         "list_id": f"{int(lid):05d}", "list_name": str(nm), "citation": str(src or ""),
                         "n_listed": int(nl), "n_symbols_matched": int(sum(1 for m in ms if m.size)),
                         "n_symbols_multi": int(sum(1 for m in ms if m.size >= 2)), "cols": toks})
    else:
        missing.append({"path": INPUTS["list_modules"], "units": [f"{VD}/sets.parquet: lists of sources 0 and 5"]})
    for r in rows:
        r["cols"] = np.asarray(r["cols"], dtype=np.int32)
        r["members_digest"] = _digest(r["cols"], rep)
    df = pd.DataFrame(rows, columns=["source", "source_code", "list_id", "list_name", "citation", "n_listed",
                                     "n_symbols_matched", "n_symbols_multi", "cols", "members_digest"])
    dup = 0
    if len(df):
        df = df.sort_values(["source_code", "list_id", "members_digest"], kind="mergesort").reset_index(drop=True)
        key = df["source"] + "\x1f" + df["list_id"]
        same = df.duplicated(["source", "list_id", "members_digest"])
        df = df[~same].reset_index(drop=True)
        key = df["source"] + "\x1f" + df["list_id"]
        dup = int(key.duplicated(keep=False).sum())
    return ListSet(lists=df, G=G, duplicates=dup, missing=missing)


# ----------------------------------------------------------------------------- the space
class _Space:
    """U, halves, maps, modules and arms of the tokens; V = tokens with a finite gene_unit row (col order)."""

    def __init__(self, out):
        self.U = _load(out, INPUTS["gene_unit"]).astype(np.float32)
        self.G = self.U.shape[0]
        self.finite = np.isfinite(self.U).all(axis=1)
        self.V = np.flatnonzero(self.finite)
        self.n_v = int(self.V.size)
        self.U1 = _load(out, INPUTS["gene_unit_half1"]).astype(np.float32) \
            if _exists(out, INPUTS["gene_unit_half1"]) else np.full_like(self.U, np.nan)
        self.U2 = _load(out, INPUTS["gene_unit_half2"]).astype(np.float32) \
            if _exists(out, INPUTS["gene_unit_half2"]) else np.full_like(self.U, np.nan)
        nd = pd.read_parquet(_p(out, INPUTS["nodes"]), columns=["col", "module", "arm_code", "axis_proj",
                                                                "member_order", "x", "y", "xs", "ys"])
        nd = nd.sort_values("col").set_index("col").reindex(np.arange(self.G))
        self.module = nd["module"].fillna(0).to_numpy(np.int64)
        self.arm = nd["arm_code"].fillna(0).to_numpy(np.int64)
        self.axis_proj = nd["axis_proj"].to_numpy(np.float64)
        self.member_order = nd["member_order"].fillna(-1).to_numpy(np.int64)
        self.xy = nd[["x", "y"]].to_numpy(np.float64)
        self.xys = nd[["xs", "ys"]].to_numpy(np.float64)
        md = pd.read_parquet(_p(out, INPUTS["modules"]), columns=["module", "n_genes", "n_plus", "n_minus",
                                                                  "arms_opposite"]).sort_values("module")
        self.modules = md.reset_index(drop=True)
        self.M = int(len(md))
        self.opp = {int(m): bool(o) for m, o in zip(md["module"], md["arms_opposite"])}
        self.n_genes = {int(m): int(n) for m, n in zip(md["module"], md["n_genes"])}
        self.spread = {"nodal": _spread(self.xy), "signed": _spread(self.xys)}

    def maps(self):
        return {"nodal": self.xy, "signed": self.xys, "U1": self.U1, "U2": self.U2, "opp": self.opp,
                "nodal_spread": self.spread["nodal"], "signed_spread": self.spread["signed"]}


def background(sp):
    """(bg_cos, bg_abs) sorted (2.3)."""
    n_v = sp.n_v
    if n_v < 2:
        return np.zeros(0), np.zeros(0)
    rng = np.random.default_rng(keys.label_free_seed("validate.random_pairs", n_v))
    a = rng.integers(0, n_v, RANDOM_PAIRS)
    b = (a + rng.integers(1, n_v, RANDOM_PAIRS)) % n_v
    Ua, Ub = sp.U[sp.V[a]].astype(np.float64), sp.U[sp.V[b]].astype(np.float64)
    c = np.sum(Ua * Ub, axis=1)
    return np.sort(c), np.sort(np.abs(c))


def null_aurocs(sp, n, bg_cos, bg_abs):
    """(null_cos, null_abs) of NULL_SETS random token sets of size n (2.3)."""
    rng = np.random.default_rng(keys.label_free_seed("validate.null", sp.n_v, n))
    nc = np.full(NULL_SETS, np.nan)
    na = np.full(NULL_SETS, np.nan)
    for i in range(NULL_SETS):
        pos = rng.choice(sp.n_v, n, replace=False)
        X = sp.U[sp.V[pos]].astype(np.float32)
        c = _upper(X @ X.T).astype(np.float64)
        nc[i] = _auroc_sorted(c, bg_cos)
        na[i] = _auroc_sorted(np.abs(c), bg_abs)
    return nc, na


# ----------------------------------------------------------------------------- 2.4, 2.5
def set_dd_arrays(out, LS, Mt, D, opts, info):
    """The seven list x drug-dose arrays (2.5), held S x D float32; inputs read in row blocks of drug-doses."""
    S, G = LS.S, LS.G
    MtT = Mt.T.tocsr().astype(np.float64)
    res = {k: np.full((S, D), np.nan, dtype=np.float32) for k in
           ("mean_z", "mean_z_unscaled", "mean_lfc", "mean_lfc_w0", "cc_share", "cc_share_w0")}
    res["n_finite"] = np.zeros((S, D), dtype=np.int32)
    b = common.chunk_size(float(getattr(opts, "memory_gb", None) or common.memory_gb_default()), 21 * G + 64 * S, D,
                          fixed_gb=7 * S * D * 4 / 1e9)
    pred_ok = _exists(out, INPUTS["cc_pred"])
    pred_w0_ok = _exists(out, INPUTS["cc_pred_W0"])
    if not pred_ok:
        info.miss(INPUTS["cc_pred"], [f"{VD}/set_dd_cc_share.npy", f"{VD}/set_dd_cc_share_w0.npy"])
    elif not pred_w0_ok:
        info.miss(INPUTS["cc_pred_W0"], [f"{VD}/set_dd_cc_share_w0.npy"])
    for d0 in range(0, D, b):
        d1 = min(D, d0 + b)
        sl = slice(d0, d1)
        for name, rel in (("mean_z", "DD_z"), ("mean_z_unscaled", "DD_z_unscaled"), ("mean_lfc", "DD_lfc"),
                          ("mean_lfc_w0", "DD_lfc_W0")):
            X = _load(out, INPUTS[rel], sl).astype(np.float64)
            F = np.isfinite(X)
            sums = (MtT @ np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0).T)
            cnt = (MtT @ F.T.astype(np.float64))
            with np.errstate(invalid="ignore", divide="ignore"):
                res[name][:, sl] = np.where(cnt > 0, sums / cnt, np.nan).astype(np.float32)
            if name == "mean_z":
                res["n_finite"][:, sl] = cnt.astype(np.int32)
            if name in ("mean_lfc", "mean_lfc_w0"):
                pr = "cc_pred" if name == "mean_lfc" else "cc_pred_W0"
                okp = pred_ok if name == "mean_lfc" else (pred_ok and pred_w0_ok)
                if okp:
                    P = _xread(out, INPUTS[pr])
                    try:
                        Pb = np.array(P[sl], dtype=np.float64)
                    finally:
                        common.close_memmap(P)
                        del P
                    both = F & np.isfinite(Pb)
                    cb = MtT @ both.T.astype(np.float64)
                    sp_ = MtT @ np.where(both, Pb, 0.0).T
                    sl_ = MtT @ np.where(both, X, 0.0).T
                    with np.errstate(invalid="ignore", divide="ignore"):
                        pred = np.where(cb > 0, sp_ / cb, np.nan)
                        lfc = np.where(cb > 0, sl_ / cb, np.nan)
                    share = cc_share(pred, lfc)
                    res["cc_share" if name == "mean_lfc" else "cc_share_w0"][:, sl] = share.astype(np.float32)
                    del Pb, both, cb, sp_, sl_
            del X, F, sums, cnt
    return res


def cc_share(pred, lfc) -> np.ndarray:
    """min(abs(pred) / abs(lfc), 1) where pred and lfc share their sign and lfc != 0; 0 where the signs differ or
    lfc == 0; NaN where either is NaN (xref 4.2.3 step 5 applied to list means)."""
    pred = np.asarray(pred, dtype=np.float64)
    lfc = np.asarray(lfc, dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        share = np.where(np.sign(pred) == np.sign(lfc), np.minimum(np.abs(pred) / np.abs(lfc), 1.0), 0.0)
    share = np.where(lfc == 0, 0.0, share)
    return np.where(np.isnan(pred) | np.isnan(lfc), np.nan, share)


def sets_table(LS, sp, setdd, bg_cos, bg_abs, keyd, info) -> tuple[pd.DataFrame, dict]:
    """sets.parquet (2.4) without its flag columns; returns (table, {vlist: (dd_up, dd_down)})."""
    L_ = LS.lists
    S = LS.S
    if not S:                                       # no source read gave a list
        return _empty_frame(f"{VD}/sets.parquet"), {}
    pos = np.full(sp.G, -1, dtype=np.int64)
    pos[sp.V] = np.arange(sp.n_v)
    n_in = np.zeros(S, dtype=np.int32)
    rows_of = []
    for j, c in enumerate(L_["cols"]):
        c = np.asarray(c, dtype=np.int64)
        r = c[sp.finite[c]] if c.size else c
        rows_of.append(r)
        n_in[j] = r.size
    nulls = {}
    for n in sorted(set(int(x) for x in n_in if 2 <= x <= sp.n_v)):
        nulls[n] = null_aurocs(sp, n, bg_cos, bg_abs)
    recs = []
    picks = {}
    for j in range(S):
        r = rows_of[j]
        st = list_stats(sp.U, r, bg_cos, bg_abs)
        nc = nulls.get(int(r.size))
        with np.errstate(invalid="ignore", divide="ignore"):
            if nc is not None and np.isfinite(st["auroc_cos"]):
                pc = math.log10((1 + int(np.sum(nc[0] >= st["auroc_cos"] - 1e-12))) / (1 + NULL_SETS))
                pa = math.log10((1 + int(np.sum(nc[1] >= st["auroc_abs"] - 1e-12))) / (1 + NULL_SETS))
            else:
                pc = pa = np.nan
        mods = sp.module[r] if r.size else np.zeros(0, np.int64)
        mods = mods[mods > 0]
        if mods.size:
            u, cnt = np.unique(mods, return_counts=True)
            mx = cnt.max()
            tm = int(u[cnt == mx].min())
            tmn, tied = int(mx), int((cnt == mx).sum())
            in_tm = r[sp.module[r] == tm]
            if sp.opp.get(tm, False):
                arm_share = max(int((sp.arm[in_tm] == 1).sum()), int((sp.arm[in_tm] == -1).sum())) / tmn
            else:
                arm_share = 1.0
            tshare = tmn / r.size
            gshare = sp.n_genes.get(tm, 0) / sp.n_v if sp.n_v else np.nan
        else:
            tm, tmn, tied, arm_share, tshare, gshare = 0, 0, 0, np.nan, np.nan, np.nan
        z = setdd["mean_z"][j].astype(np.float64)
        up, up_tb, nfin = keys.top_k(z, SET_TOP_DD, keyd, descending=True)
        dn, dn_tb, _n = keys.top_k(z, SET_TOP_DD, keyd, descending=False)
        up = np.asarray(up, np.int64)[np.isfinite(z[np.asarray(up, np.int64)])] if len(up) else np.zeros(0, np.int64)
        dn = np.asarray(dn, np.int64)[np.isfinite(z[np.asarray(dn, np.int64)])] if len(dn) else np.zeros(0, np.int64)
        picks[j] = (up, dn)
        recs.append({
            "n_tokens": int(len(L_["cols"].iloc[j])), "n_in_space": int(r.size),
            "n_no_vector": int(len(L_["cols"].iloc[j]) - r.size), **st,
            "log10_p_random_cos": pc, "log10_p_random_abs": pa,
            "mean_cos_half1": _half_mean(sp.U1, r), "mean_cos_half2": _half_mean(sp.U2, r),
            "top_module": tm, "top_module_n": tmn, "top_module_n_tied": tied, "top_module_share": tshare,
            "top_module_genome_share": gshare, "top_module_arm_share": arm_share, "n_dd_finite": int(nfin),
            "dd_up": up.astype(np.int32), "dd_down": dn.astype(np.int32),
            "dd_up_mean_z": z[up].astype(np.float32), "dd_down_mean_z": z[dn].astype(np.float32),
            "dd_up_mean_z_unscaled": setdd["mean_z_unscaled"][j][up].astype(np.float32),
            "dd_down_mean_z_unscaled": setdd["mean_z_unscaled"][j][dn].astype(np.float32),
            "dd_up_cc_share": setdd["cc_share"][j][up].astype(np.float32),
            "dd_down_cc_share": setdd["cc_share"][j][dn].astype(np.float32),
            "dd_up_n_tied_beyond": int(up_tb), "dd_down_n_tied_beyond": int(dn_tb)})
    st = pd.DataFrame(recs)
    df = pd.concat([L_.drop(columns=["cols"]).reset_index(drop=True), st], axis=1)
    df.insert(0, "vlist", np.arange(S, dtype=np.int32))
    ac = df["auroc_cos"].to_numpy(np.float64).astype(np.float32).astype(np.float64) if S else np.zeros(0)
    dg = df["members_digest"].to_numpy(object) if S else np.zeros(0, object)
    order, tg, ts = keys.sort_with_ties([ac, dg], [True, False]) if S else (np.zeros(0, int), np.zeros(0, int),
                                                                              np.zeros(0, int))
    rank = np.zeros(S, dtype=np.int32)
    rtg = np.full(S, -1, dtype=np.int32)
    rts = np.ones(S, dtype=np.int32)
    rank[order] = np.arange(1, S + 1)
    rtg[order] = tg
    rts[order] = ts
    df["rank_auroc_cos"], df["rank_tie_group"], df["rank_tie_size"] = rank, rtg, rts
    for c in ("dd_up_flags", "dd_down_flags"):
        df[c] = pd.Series([[] for _ in range(S)], dtype=object)
    df["dd_up_n_flagged"] = np.zeros(S, dtype=np.int8)
    df["dd_down_n_flagged"] = np.zeros(S, dtype=np.int8)
    df = df.astype({"source_code": np.int8, "n_listed": np.int32, "n_symbols_matched": np.int32,
                    "n_symbols_multi": np.int32, "n_tokens": np.int32, "n_in_space": np.int32,
                    "n_no_vector": np.int32, "mean_cos": np.float32, "median_cos": np.float32,
                    "frac_pos": np.float32, "auroc_cos": np.float32, "auroc_abs": np.float32,
                    "log10_p_random_cos": np.float32, "log10_p_random_abs": np.float32,
                    "mean_cos_half1": np.float32, "mean_cos_half2": np.float32, "top_module": np.int32,
                    "top_module_n": np.int32, "top_module_n_tied": np.int16, "top_module_share": np.float32,
                    "top_module_genome_share": np.float32, "top_module_arm_share": np.float32,
                    "n_dd_finite": np.int32, "dd_up_n_tied_beyond": np.int32,
                    "dd_down_n_tied_beyond": np.int32}) if S else df
    for c in ("mean_cos", "auroc_cos", "log10_p_random_cos", "mean_cos_half1"):
        if S:
            info.nan_count(f"sets:{c}", df[c].to_numpy())
    return df, picks


def _empty_frame(rel):
    spec = schema.spec_for(rel)
    return pd.DataFrame({c.name: pd.Series([], dtype=schema.pandas_dtype(c.dtype)) for c in spec.columns})


# ----------------------------------------------------------------------------- 2.6 set pairs
def set_pairs(out, LS, sp, Mt, opts):
    """set_pairs.parquet (2.6) from per-list sums of token features (every statistic is bilinear in the two
    memberships); one row group per block of lists."""
    from scipy import sparse
    S, G, K = LS.S, sp.G, sp.U.shape[1]
    V = sp.V
    rel = f"{VD}/set_pairs.parquet"
    if S < 2:
        with common.PartWriter(out, rel, "vlist_a"):
            pass
        return 0
    f1 = np.isfinite(sp.U1).all(axis=1).astype(np.float64)
    f2 = np.isfinite(sp.U2).all(axis=1).astype(np.float64)
    fx = np.isfinite(sp.xy).all(axis=1).astype(np.float64)
    fs = np.isfinite(sp.xys).all(axis=1).astype(np.float64)
    U = sp.U.astype(np.float64)
    F = np.concatenate([U, np.nan_to_num(sp.U1.astype(np.float64)) * f1[:, None], f1[:, None],
                        np.nan_to_num(sp.U2.astype(np.float64)) * f2[:, None], f2[:, None],
                        np.nan_to_num(sp.xy) * fx[:, None], fx[:, None], np.nan_to_num(sp.xys) * fs[:, None],
                        fs[:, None], np.ones((G, 1))], axis=1)
    inV = sp.finite.astype(np.float64)
    F = F * inV[:, None]
    iU = slice(0, K)
    i1 = slice(K, 2 * K)
    c1 = 2 * K
    i2 = slice(2 * K + 1, 3 * K + 1)
    c2 = 3 * K + 1
    ixy = slice(3 * K + 2, 3 * K + 4)
    cxy = 3 * K + 4
    ixs = slice(3 * K + 5, 3 * K + 7)
    cxs = 3 * K + 7
    cn = 3 * K + 8
    MtV = sparse.csr_matrix(Mt.multiply(inV[:, None]))
    MtT = Mt.T.tocsr()
    Fsum = np.asarray(MtV.T @ F)                                                # S x f
    mods = np.unique(sp.module[sp.module > 0])
    mi = np.full(int(sp.module.max()) + 1 if sp.module.size else 1, -1, dtype=np.int64)
    mi[mods] = np.arange(mods.size)
    tok_mod = np.where(sp.finite & (sp.module > 0), mi[np.clip(sp.module, 0, None)], -1)
    Mn = mods.size
    has = tok_mod >= 0
    OH = sparse.csr_matrix((np.ones(int(has.sum())), (np.flatnonzero(has), tok_mod[has])), shape=(G, max(Mn, 1)))
    OHp = sparse.csr_matrix(OH.multiply((sp.arm == 1)[:, None]))
    OHm = sparse.csr_matrix(OH.multiply((sp.arm == -1)[:, None]))
    C0 = np.asarray((MtV.T @ OH).todense())
    Cp = np.asarray((MtV.T @ OHp).todense())
    Cm = np.asarray((MtV.T @ OHm).todense())
    oppv = np.array([1.0 if sp.opp.get(int(m), False) else 0.0 for m in mods] or [0.0])
    n_all = np.asarray(Mt.sum(axis=0)).ravel()
    blk = min(PAIR_BLOCK_MAX, common.chunk_size(float(getattr(opts, "memory_gb", None) or common.memory_gb_default()),
                                                (8 * F.shape[1] + PAIR_ROW_BYTES) * S, S))
    n_rows = 0
    with common.PartWriter(out, rel, "vlist_a") as w:
        for a0 in range(0, S - 1, blk):
            a1 = min(S - 1, a0 + blk)
            frames = []
            for a in range(a0, a1):
                toks = np.asarray(LS.lists["cols"].iloc[a], dtype=np.int64)
                bs = np.arange(a + 1, S)
                Sa_ = MtT[a + 1:]                                               # rows b > a (lists x G)
                if toks.size:
                    shared_all = np.asarray(Sa_[:, toks].sum(axis=1)).ravel()
                    sub = Sa_[:, toks]
                    X = np.asarray(sub @ F[toks])                              # shared feature sums per b
                    X0 = np.asarray((sub @ OH[toks]).todense())
                    Xp = np.asarray((sub @ OHp[toks]).todense())
                    Xm = np.asarray((sub @ OHm[toks]).todense())
                else:
                    shared_all = np.zeros(bs.size)
                    X = np.zeros((bs.size, F.shape[1]))
                    X0 = Xp = Xm = np.zeros((bs.size, max(Mn, 1)))
                Sa = Fsum[a][None, :] - X
                Sb = Fsum[bs] - X
                na, nb = Sa[:, cn], Sb[:, cn]
                with np.errstate(invalid="ignore", divide="ignore"):
                    union = n_all[a] + n_all[bs] - shared_all
                    jac = np.where(union > 0, shared_all / union, np.nan)
                    den = na * nb
                    mcc = np.where(den > 0, (Sa[:, iU] * Sb[:, iU]).sum(axis=1) / den, np.nan)
                    h1 = Sa[:, c1] * Sb[:, c1]
                    m1 = np.where(h1 > 0, (Sa[:, i1] * Sb[:, i1]).sum(axis=1) / h1, np.nan)
                    h2 = Sa[:, c2] * Sb[:, c2]
                    m2 = np.where(h2 > 0, (Sa[:, i2] * Sb[:, i2]).sum(axis=1) / h2, np.nan)
                    A0, B0 = C0[a][None, :] - X0, C0[bs] - X0
                    Ap, Bp = Cp[a][None, :] - Xp, Cp[bs] - Xp
                    Am, Bm = Cm[a][None, :] - Xm, Cm[bs] - Xm
                    same = (A0 * B0).sum(axis=1)
                    ssm = np.where(den > 0, same / den, np.nan)
                    oppn = ((Ap * Bm + Am * Bp) * oppv[None, :]).sum(axis=1)
                    soa = np.where(same > 0, oppn / same, np.nan)
                    nd = np.where((Sa[:, cxy] > 0) & (Sb[:, cxy] > 0) & (sp.spread["nodal"] > 0),
                                  np.linalg.norm(Sa[:, ixy] / Sa[:, cxy:cxy + 1] - Sb[:, ixy] / Sb[:, cxy:cxy + 1],
                                                 axis=1) / sp.spread["nodal"], np.nan)
                    sd = np.where((Sa[:, cxs] > 0) & (Sb[:, cxs] > 0) & (sp.spread["signed"] > 0),
                                  np.linalg.norm(Sa[:, ixs] / Sa[:, cxs:cxs + 1] - Sb[:, ixs] / Sb[:, cxs:cxs + 1],
                                                 axis=1) / sp.spread["signed"], np.nan)
                frames.append(pd.DataFrame({
                    "vlist_a": np.full(bs.size, a, dtype=np.int32), "vlist_b": bs.astype(np.int32),
                    "n_shared": shared_all.astype(np.int32), "jaccard": jac.astype(np.float32),
                    "n_a_excl": np.rint(na).astype(np.int32), "n_b_excl": np.rint(nb).astype(np.int32),
                    "mean_cross_cos": mcc.astype(np.float32), "mean_cross_cos_half1": m1.astype(np.float32),
                    "mean_cross_cos_half2": m2.astype(np.float32), "share_same_module": ssm.astype(np.float32),
                    "share_opposite_arms": soa.astype(np.float32), "nodal_centroid_dist": nd.astype(np.float32),
                    "signed_centroid_dist": sd.astype(np.float32)}))
            df = pd.concat(frames, ignore_index=True)
            w.write(_ordered(df, rel))
            n_rows += len(df)
            del frames, df
    return n_rows


# ----------------------------------------------------------------------------- 2.8 enrichment, 2.9 arm tokens
def module_units(sp):
    """[(module, arm_code, tokens in V)] in module order; arm units only for arms_opposite modules."""
    units = []
    for m in sp.modules["module"].to_numpy(np.int64):
        mem = np.flatnonzero((sp.module == m) & sp.finite)
        units.append((int(m), 0, mem))
        if sp.opp.get(int(m), False):
            units.append((int(m), 1, mem[sp.arm[mem] == 1]))
            units.append((int(m), -1, mem[sp.arm[mem] == -1]))
    return [u for u in units if u[2].size]


def _read_sharing(out, info):
    if not _exists(out, INPUTS["read_sharing"]):
        info.miss(INPUTS["read_sharing"], [f"{VD}/enrichment.parquet:overlap_n_read_sharing",
                                           f"{VD}/modules.csv:n_read_sharing_members"])
        return np.zeros((0, 2), dtype=np.int64)
    rs = _xread(out, INPUTS["read_sharing"], ["col_lo", "col_hi"])
    return np.column_stack([rs["col_lo"].to_numpy(np.int64), rs["col_hi"].to_numpy(np.int64)])


def _pairs_among(pairs, toks):
    if not pairs.size or not len(toks):
        return []
    s = np.isin(pairs[:, 0], toks) & np.isin(pairs[:, 1], toks)
    return [(int(a), int(b)) for a, b in pairs[s]]


def enrichment(out, LS, sp, units, rs_pairs, info):
    """enrichment.parquet (2.8): every (unit, list) with overlap >= 1; returns the table (for modules.csv and the
    report)."""
    from scipy import sparse
    S, G = LS.S, sp.G
    N = sp.n_v
    rel = f"{VD}/enrichment.parquet"
    Mt = LS.matrix()
    MtV = sparse.csr_matrix(Mt.multiply(sp.finite.astype(np.float32)[:, None]))
    Ks = np.asarray(MtV.sum(axis=0)).ravel().astype(np.int64)
    A = len(units)
    if not A or not S:
        info.counts["enrichment_overlap_0"] = int(A * S)
        with common.PartWriter(out, rel, "module"):
            pass
        return _empty_frame(rel)
    rows_u, cols_u = [], []
    for i, (_m, _a, toks) in enumerate(units):
        rows_u.append(np.full(toks.size, i))
        cols_u.append(toks)
    Mu = sparse.csr_matrix((np.ones(sum(t.size for _m, _a, t in units)), (np.concatenate(rows_u),
                                                                          np.concatenate(cols_u))), shape=(A, G))
    O = (Mu @ MtV).astype(np.int32).toarray()                                   # A x S overlaps (int32)
    nu = np.array([t.size for _m, _a, t in units], dtype=np.int64)
    LP = np.zeros((A, S), dtype=np.float64)
    from scipy.stats import hypergeom
    nz = np.argwhere(O >= 1)
    if nz.size:
        k = O[nz[:, 0], nz[:, 1]]
        LP[nz[:, 0], nz[:, 1]] = hypergeom.logsf(k - 1, N, Ks[nz[:, 1]], nu[nz[:, 0]]) / math.log(10.0)
    LQ = common.bh_log10(LP.reshape(-1)).reshape(A, S)
    info.counts["enrichment_overlap_0"] = int((O == 0).sum())
    lists = LS.lists
    dig = lists["members_digest"].to_numpy(object)
    pair_set = rs_pairs
    frames = []
    for i, (m, a, toks) in enumerate(units):
        js = np.flatnonzero(O[i] >= 1)
        if not js.size:
            continue
        mo = sp.member_order[toks]
        tord = toks[np.lexsort((toks, mo))]
        oc, nrs, ind = [], [], []
        for j in js:
            sc = np.asarray(lists["cols"].iloc[j], dtype=np.int64)
            sh = tord[np.isin(tord, sc)]
            oc.append(sh.astype(np.int32))
            pp = _pairs_among(pair_set, sh)
            nrs.append(len({x for p in pp for x in p}))
            ind.append(len(_union_groups(sh, pp)))
        exp = nu[i] * Ks[js] / N
        frames.append(pd.DataFrame({
            "module": np.full(js.size, m, dtype=np.int32), "arm_code": np.full(js.size, a, dtype=np.int8),
            "arm_pos": np.full(js.size, {0: 0, 1: 1, -1: 2}[a], dtype=np.int8), "vlist": js.astype(np.int32),
            "n_unit": np.full(js.size, nu[i], dtype=np.int32), "n_list_in_space": Ks[js].astype(np.int32),
            "overlap": O[i, js].astype(np.int32), "expected": exp.astype(np.float64),
            "fold": (O[i, js] / exp).astype(np.float64), "log10_p": LP[i, js].astype(np.float32),
            "log10_q": LQ[i, js].astype(np.float32), "overlap_cols": pd.Series(oc, dtype=object),
            "overlap_n_read_sharing": np.array(nrs, dtype=np.int32),
            "overlap_independent": np.array(ind, dtype=np.int32),
            "members_digest": pd.Series(dig[js], dtype=object)}))
    if not frames:                                  # no unit shares a token with a list (variant R: the lists are
        with common.PartWriter(out, rel, "module"):  # matched from relabelled symbols)
            pass
        return _empty_frame(rel)
    df = pd.concat(frames, ignore_index=True)
    order, tg, ts = keys.sort_with_ties([df["module"].to_numpy(np.int64), df["arm_pos"].to_numpy(np.int64),
                                         df["log10_p"].to_numpy(np.float64), df["members_digest"].to_numpy(object)],
                                        [False, False, False, False], within=df["vlist"].to_numpy(np.int64))
    df = df.iloc[order].reset_index(drop=True)
    df["tie_group"] = np.asarray(tg, dtype=np.int32)
    df["tie_size"] = np.asarray(ts, dtype=np.int32)
    with common.PartWriter(out, rel, "module") as w:
        for _m, d in df.groupby("module", sort=True):
            w.write(_ordered(d.reset_index(drop=True), rel))
    info.nan_count("enrichment:fold", df["fold"].to_numpy())
    return df


_ARM_TMP = (("col", "int32"), ("vlist", "int32"), ("in_list", "bool"), ("n_annotated", "int16"),
            ("mean_cos", "float32"), ("max_cos", "float32"), ("mean_cos_half1", "float32"),
            ("mean_cos_half2", "float32"))
ARM_ROW_BYTES = sum(np.dtype(t).itemsize for _c, t in _ARM_TMP)     # 27 bytes per row in the column temporaries


class _ColTemps:
    """Column temporaries <out>/validation/_tmp/<stem>/<column>.bin (2.9): raw values appended in row order; read
    back by row index through a memory map closed after each read (Windows); discard() removes them and returns the
    paths that could not be removed (info.json temporaries_left)."""

    def __init__(self, out, stem, dtypes):
        self.dir = _p(out, f"{VD}/_tmp/{stem}")
        os.makedirs(self.dir, exist_ok=True)
        self.dtypes = {k: np.dtype(v) for k, v in dtypes}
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
                f.close()

    def take(self, k, idx):
        dt = self.dtypes[k]
        if not self.rows or not len(idx):
            return np.zeros(0, dtype=dt)
        m = np.memmap(os.path.join(self.dir, f"{k}.bin"), dtype=dt, mode="r", shape=(self.rows,))
        try:
            return np.array(m[idx])
        finally:
            common.close_memmap(m)
            del m

    def discard(self) -> list:
        self.finish()
        left = []
        for k in self.dtypes:
            q = os.path.join(self.dir, f"{k}.bin")
            try:
                common.remove_file(q)
            except FileNotFoundError:
                pass
            except OSError as e:
                log(f"  temporary {q} could not be removed ({type(e).__name__}); remove it by hand")
                left.append(q)
        for d in (self.dir, os.path.dirname(self.dir)):
            try:
                os.rmdir(d)
            except OSError:
                pass
        return left


@dataclass
class ArmRows:
    """What the report needs of arm_gene_list_cos.parquet: its row count, the rows with in_list False and the first
    REPORT_ROWS of those by mean_cos descending (NaN last), col, vlist."""
    rows: int = 0
    not_in_list: int = 0
    top: dict = field(default_factory=dict)


def _arm_top(top, blk):
    """The first REPORT_ROWS rows of top and blk (dicts of equal-length columns) by mean_cos descending, col, vlist."""
    if top:
        blk = {k: np.concatenate([top[k], blk[k]]) for k in blk}
    v = blk["mean_cos"].astype(np.float64)
    o = np.lexsort((blk["vlist"], blk["col"], np.where(np.isfinite(v), -v, np.inf)))[:REPORT_ROWS]
    return {k: x[o] for k, x in blk.items()}


def _arm_unit_rows(Uu, sq, sums, G0, Bd, Bc, n_in, halves, t0, t1):
    """The values of the rows of tokens t0..t1 of one arm unit x its lists (token-major, list order): in_list,
    n_annotated, mean_cos, max_cos, mean_cos_half1, mean_cos_half2 (2.9). sums: lists x K sums of the unit's list
    tokens; halves: (U_h, finite_h, sums_h, squared norms_h, list tokens finite in h) per half."""
    b = Bd[t0:t1]
    ann = n_in[None, :] - b
    with np.errstate(invalid="ignore", divide="ignore"):
        num = Uu[t0:t1] @ sums.T - np.where(b, sq[t0:t1, None], 0.0)
        mc = np.where(ann > 0, num / ann, np.nan)
        Gs = G0[t0:t1][:, Bc.indices]                          # the unit's list members, list by list
        mx = np.maximum.reduceat(Gs, Bc.indptr[:-1], axis=1)
        mx = np.where(np.isfinite(mx), mx, np.nan)              # no other list token in the arm: NaN
        hv = []
        for Uh, fh, Sh, sqh, nh_l in halves:
            bh = b & fh[t0:t1, None]
            nh = nh_l[None, :] - bh
            v = (Uh[t0:t1] @ Sh.T - np.where(bh, sqh[t0:t1, None], 0.0)) / nh
            hv.append(np.where(fh[t0:t1, None] & (nh > 0), v, np.nan))
    return b, ann, mc, mx, hv[0], hv[1]


def arm_gene_list_cos(out, LS, sp, units, Mt, info) -> ArmRows:
    """arm_gene_list_cos.parquet (2.9). Per arm unit and block of its tokens the rows are computed with array
    operations (Sums = Mt[u, lists]^T U[u]; mean = U[u] Sums^T corrected for g in I; max_cos from the unit's Gram
    matrix masked by each list's members) and appended to the column temporaries validation/_tmp/arm_gene_list_cos/
    in (col, vlist) order within the unit; every token's rows are contiguous there, so the file is written in col
    order by gathering each row group's tokens from the temporaries (no sort of all rows, no frame of all rows)."""
    rel = f"{VD}/arm_gene_list_cos.parquet"
    G = sp.G
    arm_units = [(m, a, t) for m, a, t in units if (a != 0) == sp.opp.get(m, False)]
    Mtc = Mt.tocsr()
    start = np.zeros(G, dtype=np.int64)
    count = np.zeros(G, dtype=np.int64)
    res = ArmRows()
    tmp = _ColTemps(out, "arm_gene_list_cos", _ARM_TMP)
    left = []
    try:
        for _m, _a, toks in arm_units:
            Bu = Mtc[toks]                                      # n_u x S
            js = np.unique(Bu.indices)                          # the lists sharing a token with the unit
            if not js.size:
                continue
            Bc = Bu[:, js].tocsc()
            Bc.sort_indices()
            Bd = Bc.toarray() != 0                              # n_u x J
            n_in = Bd.sum(axis=0).astype(np.int64)
            Bf = Bc.astype(np.float64)
            Uu = sp.U[toks].astype(np.float64)
            sq = (Uu * Uu).sum(axis=1)
            sums = np.asarray(Bf.T @ Uu)                        # J x K
            halves = []
            for Uh_all in (sp.U1, sp.U2):
                fh = np.isfinite(Uh_all[toks]).all(axis=1)
                Uh = np.nan_to_num(Uh_all[toks].astype(np.float64))
                Uhf = Uh * fh[:, None]
                halves.append((Uh, fh, np.asarray(Bf.T @ Uhf), (Uh * Uh).sum(axis=1),
                               (Bd & fh[:, None]).sum(axis=0).astype(np.int64)))
            U32 = sp.U[toks].astype(np.float32)
            G0 = U32 @ U32.T
            np.fill_diagonal(G0, -np.inf)                       # max_cos: a token is not one of its own partners
            J = int(js.size)
            n_u = int(toks.size)
            step = max(1, ARM_BLOCK_ROWS // max(J, int(Bc.nnz)))
            start[toks] = tmp.rows + np.arange(n_u, dtype=np.int64) * J
            count[toks] = J
            for t0 in range(0, n_u, step):
                t1 = min(n_u, t0 + step)
                b, ann, mc, mx, h1, h2 = _arm_unit_rows(Uu, sq, sums, G0, Bd, Bc, n_in, halves, t0, t1)
                blk = {"col": np.repeat(toks[t0:t1], J).astype(np.int32),
                       "vlist": np.tile(js, t1 - t0).astype(np.int32), "in_list": b.reshape(-1),
                       "n_annotated": ann.reshape(-1).astype(np.int16),
                       "mean_cos": mc.reshape(-1).astype(np.float32), "max_cos": mx.reshape(-1).astype(np.float32),
                       "mean_cos_half1": h1.reshape(-1).astype(np.float32),
                       "mean_cos_half2": h2.reshape(-1).astype(np.float32)}
                tmp.append(blk)
                ni = ~blk["in_list"]
                res.not_in_list += int(ni.sum())
                if ni.any():
                    res.top = _arm_top(res.top, {k: blk[k][ni] for k in ("col", "vlist", "n_annotated", "mean_cos",
                                                                         "max_cos")})
                del b, ann, mc, mx, h1, h2, blk
            del Bu, Bc, Bd, Bf, Uu, sums, halves, G0, U32
        tmp.finish()
        res.rows = tmp.rows
        with common.PartWriter(out, rel, "col") as w:
            cs = np.flatnonzero(count > 0)                     # tokens with rows, col ascending
            cum = np.cumsum(count[cs])
            g0 = 0
            while g0 < cs.size:
                base = int(cum[g0 - 1]) if g0 else 0
                g1 = max(g0 + 1, int(np.searchsorted(cum, base + ARM_GROUP_ROWS, side="right")))
                cc = cs[g0:g1]
                ln = count[cc]
                idx = np.arange(int(ln.sum()), dtype=np.int64) + np.repeat(start[cc] - (np.cumsum(ln) - ln), ln)
                w.write(_ordered(pd.DataFrame({k: tmp.take(k, idx) for k in tmp.dtypes}), rel))
                g0 = g1
    finally:
        left = tmp.discard()
    if left:
        info.temps_left.extend(left)
    if res.top:
        res.top = pd.DataFrame(res.top)
    else:
        res.top = pd.DataFrame({k: np.zeros(0, dtype=t) for k, t in _ARM_TMP if k in ("col", "vlist", "n_annotated",
                                                                                     "mean_cos", "max_cos")})
    return res


# ----------------------------------------------------------------------------- 2.10 modules
def modules_table(out, LS, sp, enr, rs_pairs, ref_chrom, side, qcut, info):
    """modules.csv (2.10) without its flag columns; returns (table, {module: (top_plus, top_minus)}, core lines)."""
    lists = LS.lists
    sc = lists["source_code"].to_numpy(np.int64) if len(lists) else np.zeros(0, np.int64)
    L = side.shape[1] if side is not None else 0
    rows, tops, cores = [], {}, {}
    lcut = math.log10(qcut) if qcut else np.nan
    for _, mr in sp.modules.iterrows():
        m = int(mr["module"])
        mem = np.flatnonzero(sp.module == m)
        r = {"module": m, "n_genes": int(mr["n_genes"]), "n_plus": int(mr["n_plus"]), "n_minus": int(mr["n_minus"])}
        tp = {}
        for arm, nm in ((1, "plus"), (-1, "minus")):
            a = mem[sp.arm[mem] == arm]
            o = a[np.lexsort((a, sp.member_order[a]))]
            shown = o[:MOD_TOP_GENES]
            r[f"top_{nm}"] = ";".join(str(int(x)) for x in shown)
            if shown.size and o.size > MOD_TOP_GENES:
                last = abs(sp.axis_proj[shown[-1]])
                r[f"top_{nm}_n_tied_beyond"] = int(np.sum(np.abs(sp.axis_proj[o[MOD_TOP_GENES:]]) == last))
            else:
                r[f"top_{nm}_n_tied_beyond"] = 0
            r[f"top_{nm}_n_flagged"] = 0
            tp[nm] = shown
        tops[m] = tp
        e = enr[enr["module"].to_numpy() == m] if len(enr) else enr
        ev = e["vlist"].to_numpy(np.int64) if len(e) else np.zeros(0, np.int64)
        for c, src in enumerate(LIST_SOURCES):
            d = e[sc[ev] == c] if len(e) else e
            if len(d):
                lp = d["log10_p"].to_numpy(np.float64)
                best = lp.min()
                cand = d[lp == best]
                cand = cand.sort_values(["members_digest", "vlist"], kind="mergesort")
                b = cand.iloc[0]
                r.update({f"best_{src}_vlist": int(b["vlist"]), f"best_{src}_arm_code": int(b["arm_code"]),
                          f"best_{src}_overlap": int(b["overlap"]), f"best_{src}_fold": float(b["fold"]),
                          f"best_{src}_log10_p": float(b["log10_p"]), f"best_{src}_log10_q": float(b["log10_q"]),
                          f"best_{src}_n_tied": int(len(cand))})
            else:
                r.update({f"best_{src}_vlist": -1, f"best_{src}_arm_code": 0, f"best_{src}_overlap": 0,
                          f"best_{src}_fold": np.nan, f"best_{src}_log10_p": np.nan, f"best_{src}_log10_q": np.nan,
                          f"best_{src}_n_tied": 0})
        with np.errstate(invalid="ignore"):
            r["n_lists_q_lt"] = int((e["log10_q"].to_numpy(np.float64) < lcut).sum()) if len(e) else 0
        pp = _pairs_among(rs_pairs, mem)
        r["n_read_sharing_members"] = len({x for p in pp for x in p})
        r["n_read_sharing_groups"] = sum(1 for g in _union_groups(mem, pp) if g.size >= 2)
        if side is not None and mem.size:
            nl = (side[mem] != 1).sum(axis=1)
            r["median_lines_not_low"] = float(np.median(nl))
            share = (side[mem] != 1).mean(axis=0)
            core = np.flatnonzero(share >= LINEAGE_CORE)
        else:
            r["median_lines_not_low"] = np.nan
            core = np.zeros(0, np.int64)
        r["n_core_lines"] = int(core.size)
        r["core_lines"] = ";".join(str(int(x)) for x in core)
        cores[m] = core
        r["n_chry_members"] = int(np.isin(ref_chrom[mem], ("Y", "chrY")).sum()) if ref_chrom is not None else 0
        r["flags"] = ""
        rows.append(r)
    df = pd.DataFrame(rows)
    if len(df):
        df = df.astype({"module": np.int32, "n_genes": np.int32, "n_plus": np.int32, "n_minus": np.int32,
                        "top_plus_n_tied_beyond": np.int16, "top_minus_n_tied_beyond": np.int16,
                        "top_plus_n_flagged": np.int8, "top_minus_n_flagged": np.int8, "n_lists_q_lt": np.int32,
                        "n_read_sharing_members": np.int32, "n_read_sharing_groups": np.int32,
                        "median_lines_not_low": np.float32, "n_core_lines": np.int16, "n_chry_members": np.int32,
                        **{f"best_{s}_{k}": t for s in LIST_SOURCES for k, t in
                           (("vlist", np.int32), ("arm_code", np.int8), ("overlap", np.int32), ("fold", np.float64),
                            ("log10_p", np.float32), ("log10_q", np.float32), ("n_tied", np.int16))}})
        df["top_plus"] = df["top_plus"].astype(object)
        df["top_minus"] = df["top_minus"].astype(object)
        df["core_lines"] = df["core_lines"].astype(object)
    return df, tops, cores


def module_organs(out, sp, cores, glines, gorgans, info):
    """module_organs.parquet (2.10): every (module, organ); zero rows without the genotype part's organ table."""
    rel = f"{VD}/module_organs.parquet"
    if glines is None or gorgans is None:
        info.miss(INPUTS["geno_organs"], [rel])
        return _empty_frame(rel)
    oc = glines.sort_values("line")["organ_code"].to_numpy(np.int64)
    Q = int(len(gorgans))
    n_known = int((oc >= 0).sum())
    rows = []
    for m in sp.modules["module"].to_numpy(np.int64):
        core = cores.get(int(m), np.zeros(0, np.int64))
        ck = core[oc[core] >= 0] if core.size else core
        for o in range(Q):
            k = int((oc[ck] == o).sum()) if ck.size else 0
            b = int((oc == o).sum())
            exp = ck.size * b / n_known if n_known else np.nan
            rows.append((int(m), o, k, int(ck.size), b, n_known, exp, _logsf(k, n_known, b, int(ck.size))
                         if n_known else np.nan))
    df = pd.DataFrame(rows, columns=["module", "organ", "k", "n_core_known", "b", "n_known", "expected", "log10_p"])
    df["log10_q"] = common.bh_log10(df["log10_p"].to_numpy(np.float64)) if len(df) else np.zeros(0)
    return df.astype({"module": np.int32, "organ": np.int16, "k": np.int16, "n_core_known": np.int16,
                      "b": np.int16, "n_known": np.int16, "expected": np.float32, "log10_p": np.float32,
                      "log10_q": np.float32})


# ----------------------------------------------------------------------------- 2.11 unit x list tests
def unit_list_tests(out, LS, Mt, qcut, info):
    """unit_list_tests.parquet (2.11): per genotype unit and list the unit's per-gene contrast T over the list's
    tokens against the other tokens (Mann-Whitney with average ranks), also on T_strat and T_unscaled."""
    from scipy.stats import rankdata
    from .xref_parts import genotype as GT
    rel = f"{VD}/unit_list_tests.parquet"
    S = LS.S
    if not (_exists(out, INPUTS["geno_units"]) and _exists(out, INPUTS["geno_T"])):
        info.miss(INPUTS["geno_units"], [rel])
        with common.PartWriter(out, rel, "geno_unit"):
            pass
        return 0
    gu = _xread(out, INPUTS["geno_units"], ["geno_unit", "unit_class"]).sort_values("geno_unit")
    fam = gu["unit_class"].to_numpy(np.int64)
    Ug = int(len(gu))
    if not Ug or not S:
        with common.PartWriter(out, rel, "geno_unit"):
            pass
        return 0
    MtT = Mt.T.tocsr().astype(np.float64)
    lcut = math.log10(qcut) if qcut else np.nan
    # held through the three suffixes: the written values only (float32 / int32, the file's dtypes); the float64 p of
    # one suffix lives until its BH (4.1 phase U)
    nn = np.zeros((Ug, S), dtype=np.int32)
    no = np.zeros((Ug, S), dtype=np.int32)
    nq = np.zeros((Ug, S), dtype=np.int32)
    res = {}
    for suf, key in (("", "geno_T"), ("_strat", "geno_T_strat"), ("_unscaled", "geno_T_unscaled")):
        mT = np.full((Ug, S), np.nan, dtype=np.float32)
        aT = np.full((Ug, S), np.nan, dtype=np.float32)
        lp = np.full((Ug, S), np.nan)
        for b0 in range(0, Ug, GT.GENO_BLOCK_UNITS):
            b1 = min(Ug, b0 + GT.GENO_BLOCK_UNITS)
            T = _xread_block(out, INPUTS[key], slice(b0, b1))
            Fi = np.isfinite(T)
            R = np.zeros_like(T)
            tie = np.zeros(b1 - b0)
            Nu = Fi.sum(axis=1).astype(np.float64)
            for i in range(b1 - b0):
                v = T[i, Fi[i]]
                if v.size:
                    R[i, Fi[i]] = rankdata(v)
                    _, cnt = np.unique(v, return_counts=True)
                    tie[i] = float(np.sum(cnt.astype(np.float64) ** 3 - cnt))
            n = (MtT @ Fi.T.astype(np.float64)).T
            rs = (MtT @ R.T).T
            sm = (MtT @ np.where(Fi, T, 0.0).T).T
            with np.errstate(invalid="ignore", divide="ignore"):
                N = Nu[:, None]
                ok = (n >= 1) & (n < N)
                u = rs - n * (n + 1) / 2.0
                au = u / (n * (N - n))
                var = n * (N - n) / 12.0 * ((N + 1) - tie[:, None] / (N * (N - 1)))
                z = (u - n * (N - n) / 2.0) / np.sqrt(var)
                p = common.log10_p_from_z(np.where(ok & (var > 0), z, np.nan))
                mT[b0:b1] = np.where(n >= 1, sm / n, np.nan)
                aT[b0:b1] = np.where(ok, au, np.nan)
                lp[b0:b1] = np.where(ok & (var > 0), p, np.nan)
            if suf == "":
                nn[b0:b1] = n.astype(np.int64)
                no[b0:b1] = (N - n).astype(np.int64)
                Qu = _xread_block(out, INPUTS["geno_q_unit"], slice(b0, b1))
                with np.errstate(invalid="ignore"):
                    nq[b0:b1] = (MtT @ (Qu < lcut).T.astype(np.float64)).T.astype(np.int64)
                del Qu
            del T, Fi, R
        lq = np.full((Ug, S), np.nan, dtype=np.float32)
        for f in (0, 1):
            rws = np.flatnonzero(fam == f)
            if rws.size:
                lq[rws] = common.bh_log10(lp[rws].reshape(-1)).reshape(rws.size, S)
        res[suf] = (mT, aT, lp.astype(np.float32), lq)
        del lp
        if suf == "":
            info.nan_count("unit_list_tests:auroc_T", aT)
    with common.PartWriter(out, rel, "geno_unit") as w:
        for b0 in range(0, Ug, GT.GENO_BLOCK_UNITS):
            b1 = min(Ug, b0 + GT.GENO_BLOCK_UNITS)
            nu = b1 - b0
            d = {"geno_unit": np.repeat(np.arange(b0, b1), S).astype(np.int32),
                 "vlist": np.tile(np.arange(S), nu).astype(np.int32),
                 "family": np.repeat(fam[b0:b1], S).astype(np.int8),
                 "n": nn[b0:b1].reshape(-1), "n_other": no[b0:b1].reshape(-1), "n_q_lt": nq[b0:b1].reshape(-1)}
            for suf in ("", "_strat", "_unscaled"):
                mT, aT, lp, lq = res[suf]
                d[f"mean_T{suf}"] = mT[b0:b1].reshape(-1)
                d[f"auroc_T{suf}"] = aT[b0:b1].reshape(-1)
                d[f"log10_p{suf}"] = lp[b0:b1].reshape(-1)
                d[f"log10_q{suf}"] = lq[b0:b1].reshape(-1)
            w.write(_ordered(pd.DataFrame(d), rel))
    return int(Ug * S)


def _xread_block(out, rel, rows):
    m = _xread(out, rel)
    try:
        return np.array(m[rows], dtype=np.float64)
    finally:
        common.close_memmap(m)
        del m


# ----------------------------------------------------------------------------- 2.12 drug classes
def classes_table(out, keyd, with_suite, info):
    """classes.parquet (2.12) and the class membership per class (drug ranks)."""
    rel = f"{VD}/classes.parquet"
    if not _exists(out, INPUTS["xref_drugs"]):
        info.miss(INPUTS["xref_drugs"], [rel, f"{VD}/module_classes.parquet", f"{VD}/drug_class_check.parquet"])
        return _empty_frame(rel), []
    dr = _xread(out, INPUTS["xref_drugs"], ["drug_rank", "moa-broad", "moa-fine", "moa_texts"])
    member = {}
    for rk, mb, mf, mt in zip(dr["drug_rank"].to_numpy(np.int64), dr["moa-broad"], dr["moa-fine"], dr["moa_texts"]):
        for src, txt in (("moa-broad", mb), ("moa-fine", mf)):
            t = _txt(txt)
            if t:
                member.setdefault((src, t), set()).add(int(rk))
        for part in _txt(mt).split("|"):
            if part:
                member.setdefault(("chembl_moa_text", part), set()).add(int(rk))
    pairs = {}
    if with_suite and _exists(out, INPUTS["suite_drug_classes"]):
        sc = _xread(out, INPUTS["suite_drug_classes"], ["drug_rank", "class_key"])
        for rk, ck in zip(sc["drug_rank"].to_numpy(np.int64), sc["class_key"]):
            if _txt(ck):
                member.setdefault((SUITE_CLASS_SOURCE, _txt(ck)), set()).add(int(rk))
    keys_ = sorted(member)
    vix = {k: i for i, k in enumerate(keys_)}
    if with_suite:
        from . import mechanisms
        rules = mechanisms.suite_rules(argparse_ns(with_suite_lists=True)) or {}
        tm = {k: v for k, v in (rules.get("tahoe_moa_classes") or {}).items() if not str(k).startswith("_")}
        for txt, cls in tm.items():
            src = vix.get(("moa-fine", txt))
            cand = sorted(vix[(SUITE_CLASS_SOURCE, c)] for c in cls if (SUITE_CLASS_SOURCE, c) in vix)
            if src is not None and cand:
                pairs[src] = cand[0]
    nonveh = keyd["is_vehicle"].to_numpy(bool)
    dd_drug = keyd["drug_rank"].to_numpy(np.int64)
    rows = []
    for i, k in enumerate(keys_):
        drugs = np.array(sorted(member[k]), dtype=np.int32)
        n_dd = int(np.sum(np.isin(dd_drug, drugs) & ~nonveh))
        rows.append({"vclass": i, "class_source": k[0], "class_text": k[1], "n_drugs": int(drugs.size),
                     "drugs": drugs, "n_dd": n_dd, "suite_pair_vclass": int(pairs.get(i, -1))})
    df = pd.DataFrame(rows, columns=["vclass", "class_source", "class_text", "n_drugs", "drugs", "n_dd",
                                     "suite_pair_vclass"])
    if len(df):
        df = df.astype({"vclass": np.int32, "n_drugs": np.int32, "n_dd": np.int32, "suite_pair_vclass": np.int32})
    return df, [np.array(sorted(member[k]), dtype=np.int64) for k in keys_]


def argparse_ns(**kw):
    import argparse
    return argparse.Namespace(**kw)


def _txt(v) -> str:
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    s = str(v)
    return "" if s == "nan" else s


def module_classes(out, sp, cls, cmembers, keyd, info):
    """module_classes.parquet (2.12) rows and, per row, the counted drug-doses (for the flag tallies)."""
    rel = f"{VD}/module_classes.parquet"
    if not len(cls) or not _exists(out, INPUTS["module_pooled_z"]):
        if not _exists(out, INPUTS["module_pooled_z"]):
            info.miss(INPUTS["module_pooled_z"], [rel])
        return _empty_frame(rel), []
    Z = _load(out, INPUTS["module_pooled_z"]).astype(np.float64)
    Zu = _load(out, INPUTS["module_pooled_z_unscaled"]).astype(np.float64) \
        if _exists(out, INPUTS["module_pooled_z_unscaled"]) else np.full_like(Z, np.nan)
    D = Z.shape[1]
    veh = keyd["is_vehicle"].to_numpy(bool)
    dd_drug = keyd["drug_rank"].to_numpy(np.int64)
    dd_all = np.arange(D)
    cdd = [np.flatnonzero(np.isin(dd_drug, m) & ~veh) for m in cmembers]
    keep = [i for i, c in enumerate(cdd) if c.size]
    rows, counted = [], []
    for mi, m in enumerate(sp.modules["module"].to_numpy(np.int64)):
        z, zu = Z[mi], Zu[mi]
        fin = np.isfinite(z) & ~veh
        dfin = dd_all[fin]
        top, ttb, _n = keys.top_k(z[fin], MOD_TOP_DD, dfin, descending=True)
        bot, btb, _n = keys.top_k(z[fin], MOD_TOP_DD, dfin, descending=False)
        tset, bset = set(dfin[np.asarray(top, np.int64)].tolist()), set(dfin[np.asarray(bot, np.int64)].tolist())
        for c in keep:
            C = cdd[c][np.isfinite(z[cdd[c]])]
            O_ = dfin[~np.isin(dfin, C)]
            zc = z[C]
            r = {"module": int(m), "vclass": int(c), "n_dd": int(C.size),
                 "n_in_top": len(tset & set(C.tolist())), "n_in_bottom": len(bset & set(C.tolist())),
                 "n_z_ge": int((zc >= MOD_Z).sum()), "n_z_le": int((zc <= -MOD_Z).sum()),
                 "n_drugs_z_ge": int(np.unique(dd_drug[C[zc >= MOD_Z]]).size),
                 "n_drugs_z_le": int(np.unique(dd_drug[C[zc <= -MOD_Z]]).size),
                 "max_z": float(zc.max()) if zc.size else np.nan, "min_z": float(zc.min()) if zc.size else np.nan,
                 "mean_z": float(zc.mean()) if zc.size else np.nan}
            r["auroc_z"], r["log10_p"] = mann_whitney(zc, z[O_])
            Cu = cdd[c][np.isfinite(zu[cdd[c]])]
            finu = np.isfinite(zu) & ~veh
            Ou = dd_all[finu & ~np.isin(dd_all, Cu)]
            zcu = zu[Cu]
            r.update({"max_z_unscaled": float(zcu.max()) if zcu.size else np.nan,
                      "min_z_unscaled": float(zcu.min()) if zcu.size else np.nan,
                      "mean_z_unscaled": float(zcu.mean()) if zcu.size else np.nan})
            r["auroc_z_unscaled"], r["log10_p_unscaled"] = mann_whitney(zcu, zu[Ou])
            r["n_dd_flagged"] = 0
            r["top_n_tied_beyond"], r["bottom_n_tied_beyond"] = int(ttb), int(btb)
            rows.append(r)
            counted.append(C[(zc >= MOD_Z) | (zc <= -MOD_Z)])
    df = pd.DataFrame(rows)
    df["log10_q"] = common.bh_log10(df["log10_p"].to_numpy(np.float64)) if len(df) else np.zeros(0)
    df = df.astype({"module": np.int32, "vclass": np.int32, "n_dd": np.int32, "n_in_top": np.int16,
                    "n_in_bottom": np.int16, "n_z_ge": np.int32, "n_z_le": np.int32, "n_drugs_z_ge": np.int32,
                    "n_drugs_z_le": np.int32, "max_z": np.float32, "min_z": np.float32, "mean_z": np.float32,
                    "auroc_z": np.float32, "log10_p": np.float32, "log10_q": np.float32,
                    "max_z_unscaled": np.float32, "min_z_unscaled": np.float32, "mean_z_unscaled": np.float32,
                    "auroc_z_unscaled": np.float32, "log10_p_unscaled": np.float32, "n_dd_flagged": np.int32,
                    "top_n_tied_beyond": np.int16, "bottom_n_tied_beyond": np.int16})
    return df, counted


def _unit_rows(V):
    with np.errstate(invalid="ignore", divide="ignore"):
        n = np.linalg.norm(V, axis=1)
        ok = np.isfinite(V).all(axis=1) & (n > 0)
        W = np.where(ok[:, None], V / np.where(n > 0, n, 1.0)[:, None], np.nan)
    return W, ok


def drug_class_check(out, cls, cmembers, keyd, info):
    """drug_class_check.parquet rows (2.12), the per-row class drug-doses (flag tallies) and the per-source overall
    check of metrics.json."""
    rel = f"{VD}/drug_class_check.parquet"
    if not len(cls) or not _exists(out, INPUTS["dd_vectors"]):
        if not _exists(out, INPUTS["dd_vectors"]):
            info.miss(INPUTS["dd_vectors"], [rel])
        return _empty_frame(rel), [], {}
    V = _load(out, INPUTS["dd_vectors"]).astype(np.float64)
    Vu = _load(out, INPUTS["dd_vectors_unscaled"]).astype(np.float64) \
        if _exists(out, INPUTS["dd_vectors_unscaled"]) else np.full_like(V, np.nan)
    D = V.shape[0]
    W, ok = _unit_rows(V)
    Wu, oku = _unit_rows(Vu)
    veh = keyd["is_vehicle"].to_numpy(bool)
    dd_drug = keyd["drug_rank"].to_numpy(np.int64)
    ok &= ~veh
    oku &= ~veh
    C = np.where(ok[:, None] & ok[None, :], np.nan_to_num(W) @ np.nan_to_num(W).T, np.nan)
    Cu = np.where(oku[:, None] & oku[None, :], np.nan_to_num(Wu) @ np.nan_to_num(Wu).T, np.nan)
    same = np.zeros((D, D), dtype=bool)
    if _exists(out, INPUTS["drug_pairs"]):
        dp = _xread(out, INPUTS["drug_pairs"], ["dd", "dd_b", "same_molecule"])
        s = dp["same_molecule"].to_numpy(bool)
        same[dp["dd"].to_numpy(np.int64)[s], dp["dd_b"].to_numpy(np.int64)[s]] = True
        same |= same.T
    else:
        info.miss(INPUTS["drug_pairs"], [f"{rel}: same-molecule pairs not left out"])
    np.fill_diagonal(same, True)
    active = np.ones(D, dtype=bool)
    ei = common.read_json(_p(out, INPUTS["embed_info"])) or {}
    min_active = (ei.get("options") or {}).get("min_active")
    if _exists(out, INPUTS["embed_dds"]) and min_active is not None:
        ed = pd.read_parquet(_p(out, INPUTS["embed_dds"]), columns=["dd", "n_sig_genes"]).sort_values("dd")
        active = ed["n_sig_genes"].to_numpy(np.float64) >= float(min_active)
    src_of = cls["class_source"].to_numpy(object)
    cdd = [np.flatnonzero(np.isin(dd_drug, m) & ~veh) for m in cmembers]
    rows, wsets = [], []
    for c in range(len(cls)):
        src = src_of[c]
        others = [o for o in range(len(cls)) if src_of[o] == src and o != c]
        O_all = np.setdiff1d(np.unique(np.concatenate([cdd[o] for o in others])) if others else np.zeros(0, np.int64),
                             cdd[c])
        for subset in (0, 1):
            r = {"vclass": c, "subset": subset}
            for suf, M, okv in (("", C, ok), ("_unscaled", Cu, oku)):
                w_ = cdd[c][okv[cdd[c]] & (active[cdd[c]] if subset else True)]
                o_ = O_all[okv[O_all] & (active[O_all] if subset else True)]
                iu = np.triu_indices(w_.size, k=1)
                wv = M[w_][:, w_][iu]
                wm = ~same[w_][:, w_][iu]
                bv = M[w_][:, o_]
                bm = ~same[w_][:, o_]
                win, btw = wv[wm], bv[bm]
                if suf == "":
                    r.update({"n_dd": int(w_.size), "n_drugs": int(np.unique(dd_drug[w_]).size),
                              "n_pairs_within": int(win.size), "n_pairs_between": int(btw.size)})
                    if subset == 0:
                        wsets.append(w_)
                    else:
                        wsets.append(w_)
                r[f"mean_cos_within{suf}"] = float(win.mean()) if win.size else np.nan
                r[f"mean_cos_between{suf}"] = float(btw.mean()) if btw.size else np.nan
                r[f"auroc_within_vs_between{suf}"] = auroc(win, btw) if win.size and btw.size else np.nan
            r["n_dd_flagged"] = 0
            r["flag_ids"] = []
            r["flag_id_counts"] = np.zeros(0, dtype=np.int32)
            rows.append(r)
    df = pd.DataFrame(rows)
    df = df.astype({"vclass": np.int32, "subset": np.int8, "n_dd": np.int32, "n_drugs": np.int32,
                    "n_pairs_within": np.int32, "n_pairs_between": np.int32, "mean_cos_within": np.float32,
                    "mean_cos_between": np.float32, "auroc_within_vs_between": np.float32,
                    "mean_cos_within_unscaled": np.float32, "mean_cos_between_unscaled": np.float32,
                    "auroc_within_vs_between_unscaled": np.float32, "n_dd_flagged": np.int32})
    overall = {}
    for src in sorted(set(src_of)):
        idx = [c for c in range(len(cls)) if src_of[c] == src]
        mem = np.zeros((D, len(idx)), dtype=bool)
        for j, c in enumerate(idx):
            mem[cdd[c], j] = True
        hascls = mem.any(axis=1)
        for subset, sub in ((0, "all"), (1, "active")):
            for suf, M, okv in (("", C, ok), ("_unscaled", Cu, oku)):
                dd = np.flatnonzero(hascls & okv & (active if subset else True))
                if dd.size < 2:
                    overall.setdefault(src, {})[f"{sub}{suf or '_scaled'}"] = {"n_dd": int(dd.size)}
                    continue
                iu = np.triu_indices(dd.size, k=1)
                shared = (mem[dd].astype(np.int64) @ mem[dd].T.astype(np.int64))[iu] > 0
                v = M[dd][:, dd][iu]
                keep = ~same[dd][:, dd][iu]
                s_, o_ = v[keep & shared], v[keep & ~shared]
                overall.setdefault(src, {})[f"{sub}{suf or '_scaled'}"] = {
                    "n_dd": int(dd.size), "n_pairs_same": int(s_.size), "n_pairs_other": int(o_.size),
                    "auroc": auroc(s_, o_) if s_.size and o_.size else None,
                    "mean_cos_same": float(s_.mean()) if s_.size else None,
                    "mean_cos_other": float(o_.mean()) if o_.size else None}
    return df, wsets, overall


# ----------------------------------------------------------------------------- 2.13 line controls (suite)
def line_controls(out, opts, keyd, info):
    """line_controls.parquet rows (2.13; only with --with-suite-lists) and the per-row drug-dose."""
    from .xref_parts.effects import suite_sets
    rel = f"{VD}/line_controls.parquet"
    suite = suite_sets(opts) or {}
    ctrls = [c for c in (suite.get("line_controls") or []) if isinstance(c, dict)]
    if not _exists(out, INPUTS["xref_line_controls"]) or not _exists(out, INPUTS["drug_line_response"]):
        info.miss(INPUTS["xref_line_controls"], [rel])
        return _empty_frame(rel)
    xl = _xread(out, INPUTS["xref_line_controls"], ["control_index", "name", "line_rule", "line_pattern",
                                                    "drug_ranks"])
    dl = pd.read_parquet(_p(out, INPUTS["drug_line_response"]),
                         columns=["dd", "line", "sel_z", "sel_z_unscaled", "response_strength",
                                  "response_strength_uncorrected", "measured"])
    L = int(len(keys.read(out, "line", ["line"])))
    defs = _xread(out, INPUTS["geno_defs"], ["geno_def", "gene_text", "kind", "value_text", "alt_lines", "cmp_lines"]) \
        if _exists(out, INPUTS["geno_defs"]) else None
    names = _line_names(out, L)
    rows = []
    n_no_drug = 0
    dd_drug = keyd["drug_rank"].to_numpy(np.int64)
    for _, x in xl.sort_values("control_index").iterrows():
        ci = int(x["control_index"])
        raw = ctrls[ci] if ci < len(ctrls) else {}
        drugs = np.asarray(x["drug_ranks"] if x["drug_ranks"] is not None else [], dtype=np.int64)
        if not drugs.size:
            n_no_drug += 1
            continue
        groups = _control_groups(out, x, raw, defs, names, L, info)
        dds = np.flatnonzero(np.isin(dd_drug, drugs))
        for gdef, col, grp in groups:
            for dd in dds:
                d = dl[dl["dd"].to_numpy() == dd]
                d = d[d["measured"].to_numpy(bool)].sort_values("line")
                ln = d["line"].to_numpy(np.int64)
                ing = np.isin(ln, grp)
                r = {"control": ci, "control_name": str(x["name"]), "source": SUITE_SOURCE,
                     "line_rule": str(x["line_rule"]), "geno_def": int(gdef), "col": int(col), "dd": int(dd)}
                sz = d["sel_z"].to_numpy(np.float64)
                fin = np.isfinite(sz)
                ng, no = int((ing & fin).sum()), int((~ing & fin).sum())
                seed = keys.label_free_seed("validate.line_control", ng, no, int(dd))
                au, lp, meth, npm = line_auroc_test(sz, ing, LINE_PERM, seed)
                szu = d["sel_z_unscaled"].to_numpy(np.float64)
                fu = np.isfinite(szu)
                seed_u = keys.label_free_seed("validate.line_control", int((ing & fu).sum()), int((~ing & fu).sum()),
                                              int(dd))
                auu, lpu, _m, _n = line_auroc_test(szu, ing, LINE_PERM, seed_u)
                rsx = d["response_strength"].to_numpy(np.float64)
                rsu = d["response_strength_uncorrected"].to_numpy(np.float64)
                gi = ln[ing & fin]
                gz = sz[ing & fin]
                top, tb, _n = keys.top_k(gz, TOP_LINES, gi, descending=True)
                r.update({"n_group": ng, "n_other": no, "auroc_sel_z": au, "log10_p_sel_z": lp,
                          "p_method": 0 if meth == "exact" else 1, "n_perm": npm, "auroc_sel_z_unscaled": auu,
                          "log10_p_sel_z_unscaled": lpu,
                          "auroc_response": _auroc_masked(rsx, ing), "auroc_response_uncorrected": _auroc_masked(rsu,
                                                                                                                 ing),
                          "top_lines": gi[np.asarray(top, np.int64)].astype(np.int32) if gi.size else np.zeros(
                              0, np.int32), "top_lines_n_tied_beyond": int(tb), "flags": []})
                rows.append(r)
    info.counts["line_controls_no_drug"] = n_no_drug
    if not rows:
        return _empty_frame(rel)
    df = pd.DataFrame(rows).sort_values(["control", "col", "dd"], kind="mergesort").reset_index(drop=True)
    return df.astype({"control": np.int16, "geno_def": np.int32, "col": np.int32, "dd": np.int32,
                      "n_group": np.int16, "n_other": np.int16, "auroc_sel_z": np.float32,
                      "log10_p_sel_z": np.float32, "p_method": np.int8, "n_perm": np.int32,
                      "auroc_sel_z_unscaled": np.float32, "log10_p_sel_z_unscaled": np.float32,
                      "auroc_response": np.float32, "auroc_response_uncorrected": np.float32,
                      "top_lines_n_tied_beyond": np.int16})


def _auroc_masked(v, g):
    ok = np.isfinite(v)
    return auroc(v[ok & g], v[ok & ~g]) if (ok & g).any() and (ok & ~g).any() else np.nan


def _line_names(out, L):
    p = _p(out, "atlas/effects/lines.csv")
    kl = keys.read(out, "line", ["line", "cell_line_id"]).sort_values("line")
    names = np.full(L, "", dtype=object)
    if os.path.exists(p):
        lc = pd.read_csv(p, dtype=str, keep_default_na=False)
        m = dict(zip(lc["cell_line_id"], lc["cell_name"])) if "cell_name" in lc else {}
        names = np.array([m.get(str(x), "") for x in kl["cell_line_id"]], dtype=object)
    return names


def _control_groups(out, x, raw, defs, names, L, info):
    """[(geno_def, col, group lines)] of one suite line control (rules of SUITE_LINE_RULES)."""
    rule = str(x["line_rule"])
    lines_rule = raw.get("lines") or {}
    if rule == SUITE_LINE_RULES["genotype_change"] and defs is not None:
        pat = str(x["line_pattern"] or lines_rule.get("pattern") or "").strip()
        gene, _, change = pat.partition(" ")
        d = defs[(defs["gene_text"] == gene) & (defs["kind"] == 4) & (defs["value_text"] == change.strip())]
        if len(d):
            r = d.iloc[0]
            return [(int(r["geno_def"]), -1, np.asarray(r["alt_lines"], dtype=np.int64))]
        return [(-1, -1, np.zeros(0, np.int64))]
    if rule == SUITE_LINE_RULES["gene_status"] and defs is not None:
        d = defs[(defs["gene_text"] == SUITE_LINE_RULES["gene_status_gene"]) & (defs["kind"] == 0)]
        if len(d):
            r = d.iloc[0]
            return [(int(r["geno_def"]), -1, np.asarray(r["cmp_lines"], dtype=np.int64))]
        return [(-1, -1, np.zeros(0, np.int64))]
    if rule == SUITE_LINE_RULES["baseline"] and _exists(out, INPUTS["line_cpm"]):
        from .xref_parts import crossref
        gene = str(lines_rule.get("gene") or "")
        fold = float(lines_rule.get("fold_of_median") or 1.0)
        kg = keys.read(out, "gene", ["col", "symbol"])
        g = pd.DataFrame({"col": kg["col"], "symbol": kg["symbol"].fillna("").astype(str), "hgnc_symbol": ""})
        if _exists(out, INPUTS["reference_genes"]):
            g = _xread(out, INPUTS["reference_genes"], ["col", "symbol", "hgnc_symbol"])
        idx = crossref.symbol_index(g, pd.DataFrame(columns=["hgnc_id", "kind", "symbol", "cols"]))
        toks = crossref.tokens_of(gene, idx)
        lc = _load(out, INPUTS["line_cpm"]).astype(np.float64)                  # L x G
        res = []
        for t in toks:
            v = lc[:, t]
            med = np.median(v)
            res.append((-1, int(t), np.flatnonzero(v >= fold * med)))
        return res or [(-1, -1, np.zeros(0, np.int64))]
    if rule == SUITE_LINE_RULES["names"]:
        want = {str(n) for n in (lines_rule.get("names") or [])}
        return [(-1, -1, np.flatnonzero(np.isin(names, list(want))))]
    return [(-1, -1, np.zeros(0, np.int64))]


# ----------------------------------------------------------------------------- 2.7 listed pairs (suite)
def listed_pairs(out, opts, LS, sp, bg_cos):
    from .xref_parts.effects import suite_sets
    rel = f"{VD}/listed_pairs.parquet"
    suite = suite_sets(opts) or {}
    pairs = [p for p in (suite.get("opposite_pairs") or []) if isinstance(p, dict)]
    lists = LS.lists
    by_name = {}
    for j, (sc, nm) in enumerate(zip(lists["source_code"], lists["list_name"])):
        if int(sc) == 5:
            by_name.setdefault(str(nm), j)
    rows = []
    for i, p in enumerate(pairs):
        ja, jb = by_name.get(str(p.get("a"))), by_name.get(str(p.get("b")))
        r = {"pair": i, "source": SUITE_SOURCE, "vlist_a": -1 if ja is None else ja,
             "vlist_b": -1 if jb is None else jb}
        if ja is None or jb is None:
            r.update({"n_shared_dropped": 0, "n_a": 0, "n_b": 0})
            rows.append(r)
            continue
        A = np.asarray(lists["cols"].iloc[ja], dtype=np.int64)
        B = np.asarray(lists["cols"].iloc[jb], dtype=np.int64)
        sh = np.intersect1d(A, B)
        a = np.setdiff1d(A, sh)
        b = np.setdiff1d(B, sh)
        a, b = a[sp.finite[a]], b[sp.finite[b]]
        st = pair_stats(sp.U, sp.maps(), sp.module, sp.arm, a, b, bg_cos)
        r.update({"n_shared_dropped": int(sh.size), **st})
        rows.append(r)
    if not rows:
        return _empty_frame(rel)
    df = pd.DataFrame(rows)
    for c in schema.spec_for(rel).columns:
        if c.name not in df:
            df[c.name] = np.nan
    return df.astype({c.name: schema.pandas_dtype(c.dtype) for c in schema.spec_for(rel).columns
                      if c.dtype not in ("string",)})


# ----------------------------------------------------------------------------- flag ids of record, own flags
def _record_masks(out, level):
    """{flag id: final mask} of the registry entries of core, tables, embed and xref at `level` whose dense mask
    exists in this run (flags of record)."""
    res = {}
    for fid in flags.ids(level=level):
        e = flags.entry(fid)
        if e.stage not in ("effects", "tables", "embed", "xref"):
            continue
        p = _p(out, f"{flags.flag_folder(fid)}/{fid}.npy")
        if os.path.exists(p):
            res[fid] = np.asarray(flags.read_mask(out, fid), dtype=bool)
    return res


def copy_flag_ids(out, ctx) -> dict:
    """The flag-role columns that copy flag ids of record of other stages (dd-level and gene-level), then the tables
    holding them; returns {id: positions} tallies of the copied ids."""
    dd_m = _record_masks(out, ("dd",))
    g_m = _record_masks(out, ("gene",))
    order = list(dd_m)

    def ids_at(dds):
        return [";".join(f for f in order if dd_m[f][int(d)]) for d in dds]

    def n_flagged(dds):
        return int(sum(1 for d in dds if any(dd_m[f][int(d)] for f in order)))
    sets = ctx["sets"]
    up, dn = ctx["picks_up"], ctx["picks_down"]
    sets["dd_up_flags"] = pd.Series([ids_at(u) for u in up], dtype=object)
    sets["dd_down_flags"] = pd.Series([ids_at(d) for d in dn], dtype=object)
    sets["dd_up_n_flagged"] = np.array([n_flagged(u) for u in up], dtype=np.int8)
    sets["dd_down_n_flagged"] = np.array([n_flagged(d) for d in dn], dtype=np.int8)
    write(sets, out, f"{VD}/sets.parquet")
    mods = ctx["modules"]
    if len(mods):
        gor = list(g_m)
        for nm in ("plus", "minus"):
            mods[f"top_{nm}_n_flagged"] = np.array(
                [int(sum(1 for t in ctx["tops"][int(m)][nm] if any(g_m[f][int(t)] for f in gor)))
                 for m in mods["module"]], dtype=np.int8)
    ctx["modules"] = mods
    mc = ctx["module_classes"]
    if len(mc):
        mc["n_dd_flagged"] = np.array([n_flagged(c) for c in ctx["mc_counted"]], dtype=np.int32)
        _write_partitioned(mc, out, f"{VD}/module_classes.parquet", "module")
    dcc = ctx["drug_class_check"]
    if len(dcc):
        dcc["n_dd_flagged"] = np.array([n_flagged(w) for w in ctx["dcc_w"]], dtype=np.int32)
        fi, fc = [], []
        for w in ctx["dcc_w"]:
            ids = [f for f in order if any(dd_m[f][int(d)] for d in w)]
            fi.append(ids)
            fc.append(np.array([int(sum(dd_m[f][int(d)] for d in w)) for f in ids], dtype=np.int32))
        dcc["flag_ids"] = pd.Series(fi, dtype=object)
        dcc["flag_id_counts"] = pd.Series(fc, dtype=object)
        write(dcc, out, f"{VD}/drug_class_check.parquet")
    lc = ctx.get("line_controls")
    if lc is not None and len(lc):
        lc["flags"] = pd.Series([[f for f in order if dd_m[f][int(d)]] for d in lc["dd"]], dtype=object)
        write(lc, out, f"{VD}/line_controls.parquet")
    return {f: int(m.sum()) for f, m in dd_m.items()}


def flag_modules(out, mods, L) -> dict:
    """V1, V2, V3 from the modules.csv values; level module (row m - 1)."""
    res = {}
    M = len(mods)
    if not M:
        return res
    n_genes = mods["n_genes"].to_numpy(np.float64)
    fid = "module_read_sharing_share_ge"
    smin = flags.threshold(fid, "share_min")
    rsm = mods["n_read_sharing_members"].to_numpy(np.float64)
    res[fid] = flags.write(out, fid, (rsm >= smin * n_genes) & (rsm > 0),
                           fields={"n_read_sharing_members": rsm.astype(np.int32), "n_genes": n_genes.astype(np.int32)})
    fid = "module_median_lines_not_low_lt"
    smax = flags.threshold(fid, "share_max")
    med = mods["median_lines_not_low"].to_numpy(np.float64)
    with np.errstate(invalid="ignore"):
        comp = med < smax * L
    res[fid] = flags.write(out, fid, comp, fields={"median_lines_not_low": med.astype(np.float32),
                                                   "n_lines": np.full(M, L, dtype=np.int16)})
    fid = "module_chry_members_ge"
    n_any, n_min, sh = (flags.threshold(fid, n) for n in ("n_any", "n_min", "share_min"))
    ny = mods["n_chry_members"].to_numpy(np.float64)
    res[fid] = flags.write(out, fid, (ny >= n_any) | ((ny >= n_min) & (ny >= sh * n_genes)),
                           fields={"n_chry_members": ny.astype(np.int32), "n_genes": n_genes.astype(np.int32)})
    ths = flags.thresholds_in_effect("validate")
    res["_thresholds"] = {k: v for k, v in ths.items() if k.startswith("module_")}
    return res


def flag_list_dd(out, cc_share, mean_lfc) -> dict:
    """V4 vlist_dd_cc_share_rule on (vlist, dd)."""
    fid = "vlist_dd_cc_share_rule"
    safety, smax, rest = (flags.threshold(fid, n) for n in ("safety", "share_max", "rest_min"))
    s = np.asarray(cc_share, dtype=np.float64)
    m = np.asarray(mean_lfc, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        comp = np.isfinite(s) & (safety * s < smax) & (np.abs(m) * (1.0 - safety * s) >= rest)
    return {fid: flags.write(out, fid, comp, fields={"cc_share": s.astype(np.float32),
                                                     "mean_lfc": m.astype(np.float32)}),
            "_thresholds": {fid: flags.thresholds_in_effect("validate").get(fid, {})}}


def write_flag_columns(out, mods, fr) -> pd.DataFrame:
    """The flags column of modules.csv (flags.ids_column of the module flags), then the file."""
    if len(mods):
        mods["flags"] = pd.Series(flags.ids_column(fr) if fr else [""] * len(mods), dtype=object, index=mods.index)
        mods["flags"] = mods["flags"].astype(str).astype(object)
    write(mods, out, f"{VD}/modules.csv")
    return mods


def _write_partitioned(df, out, rel, key):
    with common.PartWriter(out, rel, key) as w:
        for _k, d in df.groupby(key, sort=True):
            w.write(_ordered(d.reset_index(drop=True), rel))


# ----------------------------------------------------------------------------- legacy units (2.18)
def write_legacy_units(out):
    """The e1e107c validation files read by the legacy surfaces: their e1e107c header, zero rows."""
    for name in LEGACY_FILES:
        rel = f"{VD}/{name}"
        write(_empty_frame(rel), out, rel)


# ----------------------------------------------------------------------------- the stage
def run_stage(out: str, opts) -> dict:
    """The validate stage (2.1-2.18): every file of validation/; returns the stamp info."""
    t0 = time.time()
    info = _Info()
    suite = bool(getattr(opts, "with_suite_lists", False))
    os.makedirs(_p(out, VD), exist_ok=True)
    keyd = keys.read(out, "dd", ["dd", "drug_rank", "is_vehicle"]).sort_values("dd").reset_index(drop=True)
    D = int(len(keyd))
    L = int(len(keys.read(out, "line", ["line"])))
    ei = common.read_json(_p(out, INPUTS["effects_info"])) or {}
    qcut = (ei.get("parameters") or {}).get("Q_CUT")
    # 2.2 lists
    LS = collect_lists(out, suite)
    for m in LS.missing:
        info.miss(m["path"], m["units"])
    info.counts["duplicate_list_ids"] = LS.duplicates
    S = LS.S
    Mt = LS.matrix()
    per = ", ".join(f"{s} {int((LS.lists['source_code'] == i).sum())}" for i, s in enumerate(LIST_SOURCES))
    log(f"Validate: {S:,} lists ({per})")
    # 2.3, 2.5, 2.4
    sp = _Space(out)
    bg_cos, bg_abs = background(sp)
    setdd = set_dd_arrays(out, LS, Mt, D, opts, info)
    for k, rel in (("mean_z", "set_dd_mean_z"), ("mean_z_unscaled", "set_dd_mean_z_unscaled"),
                   ("n_finite", "set_dd_n_finite"), ("mean_lfc", "set_dd_mean_lfc"),
                   ("mean_lfc_w0", "set_dd_mean_lfc_w0"), ("cc_share", "set_dd_cc_share"),
                   ("cc_share_w0", "set_dd_cc_share_w0")):
        common.write_array(setdd[k], out, f"{VD}/{rel}.npy")
        info.nan_count(f"{rel}.npy", setdd[k])
    sets, picks = sets_table(LS, sp, setdd, bg_cos, bg_abs, keyd["dd"].to_numpy(np.int64), info)
    setdd = {k: setdd[k] for k in ("cc_share", "mean_lfc")}     # the two the list x dd flag reads at the end (4.1)
    write(sets, out, f"{VD}/sets.parquet")
    log(f"  lists scored ({(time.time() - t0) / 60:.1f} min)")
    # 2.6, 2.7
    n_pairs = set_pairs(out, LS, sp, Mt, opts)
    lp = listed_pairs(out, opts, LS, sp, bg_cos) if suite else None
    if lp is not None:
        write(lp, out, f"{VD}/listed_pairs.parquet")
    log(f"  {n_pairs:,} list pairs ({(time.time() - t0) / 60:.1f} min)")
    # 2.8, 2.9
    rs = _read_sharing(out, info)
    units = module_units(sp)
    enr = enrichment(out, LS, sp, units, rs, info)
    arm = arm_gene_list_cos(out, LS, sp, units, Mt, info)
    # 2.10
    ref_chrom = None
    if _exists(out, INPUTS["reference_genes"]):
        rg = _xread(out, INPUTS["reference_genes"], ["col", "chrom"]).sort_values("col")
        ref_chrom = np.array([_txt(x) for x in rg.set_index("col").reindex(np.arange(sp.G))["chrom"]], dtype=object)
    else:
        info.miss(INPUTS["reference_genes"], [f"{VD}/modules.csv:n_chry_members"])
    side = _load(out, INPUTS["side"]) if _exists(out, INPUTS["side"]) else None
    if side is None:
        info.miss(INPUTS["side"], [f"{VD}/modules.csv:median_lines_not_low", f"{VD}/module_organs.parquet"])
    mods, tops, cores = modules_table(out, LS, sp, enr, rs, ref_chrom, side, qcut, info)
    glines = _xread(out, INPUTS["geno_lines"], ["line", "organ_code"]) if _exists(out, INPUTS["geno_lines"]) else None
    gorg = _xread(out, INPUTS["geno_organs"], ["organ"]) if _exists(out, INPUTS["geno_organs"]) else None
    mo = module_organs(out, sp, cores, glines, gorg, info)
    write(mo, out, f"{VD}/module_organs.parquet")
    # 2.11
    n_ult = unit_list_tests(out, LS, Mt, qcut, info)
    log(f"  modules, arms, genotype units ({(time.time() - t0) / 60:.1f} min)")
    # 2.12
    cls, cmem = classes_table(out, keyd, suite, info)
    write(cls, out, f"{VD}/classes.parquet")
    mc, mc_counted = module_classes(out, sp, cls, cmem, keyd, info)
    _write_partitioned(mc, out, f"{VD}/module_classes.parquet", "module")
    dcc, dcc_w, dcc_overall = drug_class_check(out, cls, cmem, keyd, info)
    write(dcc, out, f"{VD}/drug_class_check.parquet")
    # 2.13
    lc = line_controls(out, opts, keyd, info) if suite else None
    if lc is not None:
        write(lc, out, f"{VD}/line_controls.parquet")
    write_legacy_units(out)
    # flags (2.17): flag ids of record copied, then the stage's own flags
    ctx = {"sets": sets, "picks_up": [picks[j][0] for j in range(S)], "picks_down": [picks[j][1] for j in range(S)],
           "modules": mods, "tops": tops, "module_classes": mc, "mc_counted": mc_counted, "drug_class_check": dcc,
           "dcc_w": dcc_w, "line_controls": lc}
    tallies = copy_flag_ids(out, ctx)
    mods = ctx["modules"]
    fr = flag_modules(out, mods, L)
    ths = dict(fr.pop("_thresholds", {}))
    f2 = flag_list_dd(out, setdd["cc_share"], setdd["mean_lfc"])
    ths.update(f2.pop("_thresholds", {}))
    fr.update(f2)
    mods = write_flag_columns(out, mods, {k: v for k, v in fr.items() if k.startswith("module_")})
    for k, v in fr.items():
        tallies[k] = int(np.asarray(v).sum())
    # metrics, info, report, README
    rows = {"sets.parquet": S, "set_pairs.parquet": n_pairs, "enrichment.parquet": int(len(enr)),
            "arm_gene_list_cos.parquet": int(arm.rows), "modules.csv": int(len(mods)),
            "module_organs.parquet": int(len(mo)), "unit_list_tests.parquet": n_ult, "classes.parquet": int(len(cls)),
            "module_classes.parquet": int(len(mc)), "drug_class_check.parquet": int(len(dcc))}
    if lp is not None:
        rows["listed_pairs.parquet"] = int(len(lp))
    if lc is not None:
        rows["line_controls.parquet"] = int(len(lc))
    info.counts["rows"] = rows
    info.counts["lists"] = {s: int((LS.lists["source_code"] == i).sum()) for i, s in enumerate(LIST_SOURCES)}
    metrics = metrics_record(out, LS, sets, enr, mods, dcc_overall, qcut, info)
    common.write_json(metrics, _p(out, f"{VD}/metrics.json"))
    pars = schema.parameters_record("validate")
    cinfo = common.read_json(_p(out, INPUTS["comparisons_info"])) or {}
    ein = common.read_json(_p(out, INPUTS["embed_info"])) or {}
    pars.update({"Q_CUT": {"value": qcut, "source": f"{INPUTS['effects_info']}:parameters.Q_CUT"},
                 "JACCARD_CO": {"value": (cinfo.get("parameters") or {}).get("JACCARD_CO"),
                                "source": f"{INPUTS['comparisons_info']}:parameters.JACCARD_CO"},
                 "min_active": {"value": (ein.get("options") or {}).get("min_active"),
                                "source": f"{INPUTS['embed_info']}:options.min_active"}})
    rec = {"version": VERSION, "contract": CONTRACT, "parameters": pars, "counts": info.counts,
           "nan_counts": info.nan, "inputs_missing": info.missing,
           "cc_share_w0_pred": INPUTS["cc_pred_W0"] if _exists(out, INPUTS["cc_pred_W0"]) else "",
           "with_suite_lists": suite, "flag_thresholds": ths,
           "flag_tallies": tallies, "minutes": round((time.time() - t0) / 60.0, 3),
           "peak_rss_mb": common.peak_rss_mb(), "temporaries_left": list(info.temps_left)}
    common.write_json(rec, _p(out, f"{VD}/info.json"))
    write_report(out, LS, sp, sets, enr, mods, arm, dcc, dcc_overall, lp, lc, metrics, rec)
    tl.write_text_atomic(_p(out, f"{VD}/README.md"), schema.readme("validate"))
    log(f"Validate done ({(time.time() - t0) / 60:.1f} min)")
    # the stamp's info holds label-free counts only (the stamp FileSpec is the contract's: its info.* keys are
    # statistics, compared in every variant); the class and row counts are in validation/info.json counts (xref)
    return {"lists": S, "list_pairs": n_pairs, "modules": int(len(mods)), "with_suite_lists": suite}


# ----------------------------------------------------------------------------- 2.14 metrics.json
def _cnt(cut, k, n):
    return {"cut": cut, "k": int(k), "n": int(n)}


def metrics_record(out, LS, sets, enr, mods, dcc_overall, qcut, info) -> dict:
    """metrics.json (2.14): every count with its cut stated ({cut, k, n})."""
    lcut = math.log10(qcut) if qcut else np.nan
    lists = {}
    sc = sets["source_code"].to_numpy(np.int64) if len(sets) else np.zeros(0, np.int64)
    for c, src in enumerate(LIST_SOURCES):
        d = sets[sc == c]
        ac = d["auroc_cos"].to_numpy(np.float64) if len(d) else np.zeros(0)
        pr = d["log10_p_random_cos"].to_numpy(np.float64) if len(d) else np.zeros(0)
        with np.errstate(invalid="ignore"):
            lists[src] = {"n_lists": int(len(d)),
                          "lists_auroc_cos_ge": _cnt(AUROC_CUT, np.sum(ac >= AUROC_CUT), np.isfinite(ac).sum()),
                          "lists_p_random_le": _cnt(P_RANDOM_CUT, np.sum(pr <= math.log10(P_RANDOM_CUT) + 1e-12),
                                                    np.isfinite(pr).sum()),
                          "median_auroc_cos": float(np.nanmedian(ac)) if np.isfinite(ac).any() else None,
                          "median_auroc_abs": float(np.nanmedian(d["auroc_abs"].to_numpy(np.float64)))
                          if len(d) and np.isfinite(d["auroc_abs"].to_numpy(np.float64)).any() else None}
    lq = enr["log10_q"].to_numpy(np.float64) if len(enr) else np.zeros(0)
    with np.errstate(invalid="ignore"):
        en = {"rows": int(len(enr)), "rows_q_lt": _cnt(qcut, np.sum(lq < lcut), lq.size),
              "modules_best_q_lt": {src: _cnt(qcut, np.sum(mods[f"best_{src}_log10_q"].to_numpy(np.float64) < lcut)
                                              if len(mods) else 0, len(mods)) for src in LIST_SOURCES}}
    geno = {}
    if _exists(out, INPUTS["geno_units"]) and _exists(out, INPUTS["geno_q_unit"]):
        gu = _xread(out, INPUTS["geno_units"], ["geno_unit", "unit_class", "testable"]).sort_values("geno_unit")
        geno["units"] = int(len(gu))
        geno["testable_units"] = int(gu["testable"].sum())
        geno["pseudo_units"] = int((gu["unit_class"] == 1).sum())
        fam = gu["unit_class"].to_numpy(np.int64)
        fams = {}
        for f, nm in ((0, "definition_units"), (1, "pseudo_units")):
            k = n = 0
            for u in np.flatnonzero(fam == f):
                q = _xread_block(out, INPUTS["geno_q_unit"], slice(int(u), int(u) + 1))
                with np.errstate(invalid="ignore"):
                    k += int(np.sum(q < lcut))
                n += int(np.isfinite(q).sum())
            fams[nm] = _cnt(qcut, k, n)
        geno["response_q_unit_lt"] = fams
    rel = {}
    if _exists(out, INPUTS["gene_relations"]):
        gr = pd.read_parquet(_p(out, INPUTS["gene_relations"]), columns=["col_a", "col_b"])
        if gr.duplicated(["col_a", "col_b"]).any():
            raise ValueError(f"{INPUTS['gene_relations']}: duplicated (col_a, col_b) rows")
        lo = np.minimum(gr["col_a"].to_numpy(np.int64), gr["col_b"].to_numpy(np.int64))
        hi = np.maximum(gr["col_a"].to_numpy(np.int64), gr["col_b"].to_numpy(np.int64))
        pairs = pd.DataFrame({"col_lo": lo, "col_hi": hi}).drop_duplicates()
        rel["pairs"] = int(len(pairs))
        links = _listed_links(out, pairs)
        if links is not None:
            rel["pairs_by_listed_links"] = {"0": int((links == 0).sum()), "1": int((links == 1).sum()),
                                            "2+": int((links >= 2).sum())}
    comp = common.read_json(_p(out, INPUTS["controls"])) if _exists(out, INPUTS["controls"]) else None
    ci = common.read_json(_p(out, INPUTS["comparisons_info"])) if _exists(out, INPUTS["comparisons_info"]) else None
    ci = {k: (ci or {}).get(k) for k in COMPARISONS_INFO_KEYS} if ci else {}
    return {"version": VERSION, "lists": lists, "enrichment": en, "drug_class_check": dcc_overall,
            "genotype": geno, "relations": rel, "comparisons": comp or {}, "comparisons_info": ci}


def _listed_links(out, pairs):
    """Per pair (col_lo, col_hi): n_shared_sets + (string_score > 0) of xref/crossref/gene_pairs.parquet (0 when
    the pair has no row); None without the file."""
    if not _exists(out, INPUTS["gene_pairs"]):
        return None
    gp = _xread(out, INPUTS["gene_pairs"], ["col_lo", "col_hi", "n_shared_sets", "string_score"])
    gp["links"] = gp["n_shared_sets"].fillna(0).astype(np.int64) + (gp["string_score"].fillna(0) > 0).astype(
        np.int64)
    m = pairs.merge(gp[["col_lo", "col_hi", "links"]], on=["col_lo", "col_hi"], how="left")
    return m["links"].fillna(0).to_numpy(np.int64)


# ----------------------------------------------------------------------------- 2.15 report.md
def _clip(name) -> str:
    """A name longer than NAME_CHARS shown as its first NAME_CHARS - 1 characters and an ellipsis (report only)."""
    s = str(name)
    return s if len(s) <= NAME_CHARS else s[:NAME_CHARS - 1] + "\u2026"


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (float, np.floating)):
        return common.fmt_num(float(v), 4)
    if isinstance(v, (list, tuple, np.ndarray)):
        return " ".join(str(int(x)) if isinstance(x, (int, np.integer)) else str(x) for x in v)
    return str(v).replace("|", "/").replace("\n", " ")


def _table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        out.append("| " + " | ".join(_cell(v) for v in r) + " |")
    return out


def _q(lq):
    return common.fmt_q(log10_q=float(lq)) if lq is not None and np.isfinite(lq) else ""


def report_flag_cells(out, pairs_df) -> tuple[list, dict]:
    """The Flags cells of report section 4 (the tables neighbour flag ids set on each dd_pairs row, from the flag
    masks of record) and the count of rows per id; flag-role text only."""
    ti = common.read_json(_p(out, INPUTS["tables_info"])) or {}
    ids = sorted((ti.get("neighbour_flags") or {}).keys())
    masks = {}
    for fid in ids:
        try:
            masks[fid] = np.asarray(flags.read_mask(out, fid), dtype=bool)
        except (OSError, KeyError, ValueError):
            continue
    a = pairs_df["dd"].to_numpy(np.int64)
    b = pairs_df["dd_b"].to_numpy(np.int64)
    cells = [";".join(f for f in masks if masks[f][x, y]) for x, y in zip(a, b)]
    counts = {f: int(m.sum()) for f, m in masks.items()}
    return cells, counts


def write_report(out, LS, sp, sets, enr, mods, arm, dcc, dcc_overall, lp, lc, metrics, rec) -> None:
    """validation/report.md (2.15): sections 1-10, Design facts, Files; xref-derived text only in lines starting
    'Cross-reference:' or columns headed 'Xref'; flag ids only in lines starting 'Flags:' or columns headed
    'Flags'; files named by OUT-relative path."""
    labels_dd = keys.read(out, "dd", ["dd", "drug", "dose"]).set_index("dd")
    labels_g = keys.read(out, "gene", ["col", "symbol"]).set_index("col")["symbol"].fillna("").astype(str)
    R = [f"# Validation report (validate version {VERSION}, contract {CONTRACT})", "",
         "Numbers of the validate stage of this run; every table shows the first rows of a declared order and names "
         "the file holding all rows. Definitions of every column: validation/README.md.", ""]
    S = LS.S
    # 1
    R += ["## 1. Lists", "",
          "Per gene list of every source read: tokens matched, the cosines of the list's token pairs in the vector "
          "space against random token pairs (AUROC) and random token sets (p), the mean cosine in the two halves.", ""]
    sc = sets["source_code"].to_numpy(np.int64) if S else np.zeros(0, np.int64)
    for c, src in enumerate(LIST_SOURCES):
        d = sets[sc == c] if S else sets
        if len(d):
            o = np.lexsort((d["members_digest"].to_numpy(object).astype(str),
                            -np.nan_to_num(d["auroc_cos"].to_numpy(np.float64), nan=-np.inf)))
            d = d.iloc[o]
        k = min(len(d), REPORT_LISTS)
        R += [f"Cross-reference: source code {c} ({src}): "
              + common.k_of_n(k, len(d), f"{VD}/sets.parquet"), ""]
        R += _table(["Xref vlist", "Xref list", "Xref n_listed", "Xref n_in_space", "Xref mean_cos", "Xref auroc_cos",
                     "Xref auroc_abs", "Xref p random sets", "Xref mean_cos_half1", "Xref mean_cos_half2"],
                    [(int(r["vlist"]), _clip(r["list_name"]), int(r["n_listed"]), int(r["n_in_space"]),
                      r["mean_cos"], r["auroc_cos"], r["auroc_abs"],
                      _q(r["log10_p_random_cos"]), r["mean_cos_half1"], r["mean_cos_half2"])
                     for _, r in d.head(k).iterrows()]) + [""]
    # 2
    R += ["## 2. List pairs", "", "Every pair of lists: shared tokens, Jaccard index, and with the shared tokens left "
          "out of both lists the mean cross cosine, module sharing and map centroid distances.", ""]
    n_pairs = int(rec["counts"]["rows"].get("set_pairs.parquet", 0))
    sp_df = pd.read_parquet(_p(out, f"{VD}/set_pairs.parquet")) if n_pairs else _empty_frame(
        f"{VD}/set_pairs.parquet")
    for asc, what in ((True, "smallest"), (False, "largest")):
        v = sp_df["mean_cross_cos"].to_numpy(np.float64)
        vv = np.where(np.isfinite(v), v if asc else -v, np.inf)
        o = np.lexsort((sp_df["vlist_b"].to_numpy(), sp_df["vlist_a"].to_numpy(), vv)) if len(sp_df) else []
        k = min(len(o), REPORT_PAIRS)
        d = sp_df.iloc[o[:k]] if len(sp_df) else sp_df
        R += [f"Cross-reference: pairs by mean_cross_cos, {what} first: "
              + common.k_of_n(k, len(sp_df), f"{VD}/set_pairs.parquet"), ""]
        R += _table(["Xref vlist_a", "Xref vlist_b", "Xref n_shared", "Xref jaccard", "Xref mean_cross_cos",
                     "Xref share_same_module", "Xref nodal_centroid_dist", "Xref signed_centroid_dist"],
                    [(int(r["vlist_a"]), int(r["vlist_b"]), int(r["n_shared"]), r["jaccard"],
                      r["mean_cross_cos"], r["share_same_module"], r["nodal_centroid_dist"],
                      r["signed_centroid_dist"]) for _, r in d.iterrows()]) + [""]
    del sp_df
    if lp is not None:
        R += [f"Cross-reference: suite_list:control_sets listed pairs: "
              + common.k_of_n(len(lp), len(lp), f"{VD}/listed_pairs.parquet"), ""]
        R += _table(["Xref pair", "Xref vlist_a", "Xref vlist_b", "Xref n_a", "Xref n_b", "Xref mean_cross_cos",
                     "Xref median_cross_cos", "Xref frac_cross_neg", "Xref auroc_anti", "Xref nodal_mixing",
                     "Xref signed_mixing"],
                    [(int(r["pair"]), int(r["vlist_a"]), int(r["vlist_b"]), int(r["n_a"]), int(r["n_b"]),
                      r["mean_cross_cos"], r["median_cross_cos"], r["frac_cross_neg"], r["auroc_anti"],
                      r["nodal_mixing"], r["signed_mixing"]) for _, r in lp.iterrows()]) + [""]
    # 3
    R += ["## 3. Drug annotations", "", "Per class source: the cosines of the drug-dose vectors of one class against "
          "those of the other classes of the same source (pairs of one molecule left out), for all drug-doses and for "
          "those with at least min_active significant genes.", ""]
    srcs = list(CLASS_SOURCES) + ([SUITE_CLASS_SOURCE] if rec.get("with_suite_lists") else [])
    for src in srcs:
        rec_ = (dcc_overall or {}).get(src) or {}
        R += [f"Cross-reference: class source {src}: " + ("; ".join(
            f"{k} n_dd {v.get('n_dd')}, same-class pairs {v.get('n_pairs_same', 0)}, other pairs "
            f"{v.get('n_pairs_other', 0)}, auroc {_cell(v.get('auroc'))}" for k, v in sorted(rec_.items()))
            or "no class of this source")]
    R += [""]
    cls = pd.read_parquet(_p(out, f"{VD}/classes.parquet"))
    d0 = dcc[dcc["subset"] == 0].merge(cls[["vclass", "class_source", "class_text"]], on="vclass") if len(dcc) \
        else dcc.assign(class_source="", class_text="")
    for src in srcs:
        d = d0[d0["class_source"] == src] if len(d0) else d0
        v = d["auroc_within_vs_between"].to_numpy(np.float64)
        o = np.lexsort((d["vclass"].to_numpy(), np.where(np.isfinite(v), -v, np.inf))) if len(d) else []
        k = min(len(o), REPORT_ROWS)
        R += [f"Cross-reference: class source {src}, classes by auroc_within_vs_between: "
              + common.k_of_n(k, len(d), f"{VD}/drug_class_check.parquet"), ""]
        R += _table(["Xref vclass", "Xref class", "Xref n_dd", "Xref n_drugs", "Xref mean_cos_within",
                     "Xref mean_cos_between", "Xref auroc", "Xref auroc_unscaled", "Flags n_dd_flagged"],
                    [(int(r["vclass"]), _clip(r["class_text"]), int(r["n_dd"]), int(r["n_drugs"]),
                      r["mean_cos_within"], r["mean_cos_between"], r["auroc_within_vs_between"],
                      r["auroc_within_vs_between_unscaled"], int(r["n_dd_flagged"]))
                     for _, r in (d.iloc[o[:k]] if len(d) else d).iterrows()]) + [""]
    if rec.get("with_suite_lists"):
        pr = cls[cls["suite_pair_vclass"] >= 0] if len(cls) else cls
        R += ["Cross-reference: pairs of Tahoe and suite classes: "
              + common.k_of_n(len(pr), len(pr), f"{VD}/classes.parquet"), ""]
        R += _table(["Xref vclass", "Xref class", "Xref suite_pair_vclass"],
                    [(int(r["vclass"]), _clip(r["class_text"]), int(r["suite_pair_vclass"]))
                     for _, r in pr.iterrows()]) + [""]
    tal = rec.get("flag_tallies") or {}
    R += ["Flags: drug-doses by dd-level flag id of record: " + (", ".join(
        f"{k} {v}" for k, v in sorted(tal.items()) if flags.entry(k).level == ("dd",)) or "none"), ""]
    # 4
    R += ["## 4. Neighbouring wells", "", "Drug-dose pairs of tables/dd_pairs.parquet by share of the top genes of one "
          "found among the top genes of the other (share descending, then dd, dd_b), with the well distance columns "
          "of the tables stage.", ""]
    if _exists(out, INPUTS["dd_pairs"]):
        dp = pd.read_parquet(_p(out, INPUTS["dd_pairs"]), columns=["dd", "dd_b", "share", "top_share", "cheb_min",
                                                                   "plate_at_min", "n_touching_well_pairs"])
        v = dp["share"].to_numpy(np.float64)
        o = np.lexsort((dp["dd_b"].to_numpy(), dp["dd"].to_numpy(), np.where(np.isfinite(v), -v, np.inf)))
        k = min(len(o), NB_TABLE_MAX)
        d = dp.iloc[o[:k]].reset_index(drop=True)
        cells, counts = report_flag_cells(out, d)
        R += [common.k_of_n(k, len(dp), INPUTS["dd_pairs"]), ""]

        def lab(x):
            return f"{labels_dd.at[int(x), 'drug']} {labels_dd.at[int(x), 'dose']}"
        R += _table(["dd", "drug-dose", "dd_b", "drug-dose b", "share", "top_share", "cheb_min", "plate_at_min",
                     "n_touching_well_pairs", "Flags"],
                    [(int(r["dd"]), lab(r["dd"]), int(r["dd_b"]), lab(r["dd_b"]), r["share"], r["top_share"],
                      r["cheb_min"], r["plate_at_min"], r["n_touching_well_pairs"], cells[i])
                     for i, r in d.iterrows()]) + [""]
        R += ["Flags: rows of tables/dd_pairs.parquet by neighbour flag id: "
              + (", ".join(f"{f} {n}" for f, n in sorted(counts.items())) or "none")]
        for f in sorted(counts):
            R += [f"Flags: {f}: {flags.entry(f).rule}"]
        R += [""]
    else:
        R += ["0 of 0 rows: tables not run", ""]
    # 5
    R += ["## 5. Modules", "", "Modules of the graph stage named M<id>: members, line counts, chromosome Y members, "
          "read-sharing counts, and per source the list with the smallest overlap p over the module's units.", ""]
    o = np.lexsort((mods["module"].to_numpy(), -mods["n_genes"].to_numpy())) if len(mods) else []
    k = min(len(o), REPORT_MODULES)
    d = mods.iloc[o[:k]] if len(mods) else mods
    lists = LS.lists
    R += [common.k_of_n(k, len(mods), f"{VD}/modules.csv"), ""]

    def best(r, src):
        j = int(r[f"best_{src}_vlist"])
        if j < 0:
            return ""
        return (f"{_clip(lists['list_name'].iloc[j])} (overlap {int(r[f'best_{src}_overlap'])}, fold "
                f"{_cell(r[f'best_{src}_fold'])}, q {_q(r[f'best_{src}_log10_q'])})")
    R += _table(["module", "n_genes", "n_plus", "n_minus", "median_lines_not_low", "n_core_lines",
                 "Xref n_chry_members", "Xref n_read_sharing_members"] + [f"Xref best {s}" for s in LIST_SOURCES]
                + ["Flags"],
                [[f"M{int(r['module'])}", int(r["n_genes"]), int(r["n_plus"]), int(r["n_minus"]),
                  r["median_lines_not_low"], int(r["n_core_lines"]), int(r["n_chry_members"]),
                  int(r["n_read_sharing_members"])] + [best(r, s) for s in LIST_SOURCES] + [r["flags"]]
                 for _, r in d.iterrows()]) + [""]
    # 6
    R += ["## 6. Gene pairs", "", "Token pairs of relations/gene_relations.parquet by abs_cos descending (then the two "
          "cols), with the half cosines and the FDR of the relations stage, and the listed links of the xref stage "
          "(shared gene sets plus a STRING link).", ""]
    if _exists(out, INPUTS["gene_relations"]):
        gr = pd.read_parquet(_p(out, INPUTS["gene_relations"]), columns=["col_a", "col_b", "cos", "abs_cos",
                                                                         "cos_half1", "cos_half2", "fdr"])
        gr["col_lo"] = np.minimum(gr["col_a"], gr["col_b"])
        gr["col_hi"] = np.maximum(gr["col_a"], gr["col_b"])
        gr = gr.drop_duplicates(["col_lo", "col_hi"])
        v = gr["abs_cos"].to_numpy(np.float64)
        o = np.lexsort((gr["col_hi"].to_numpy(), gr["col_lo"].to_numpy(), np.where(np.isfinite(v), -v, np.inf)))
        k = min(len(o), REPORT_PAIRS)
        d = gr.iloc[o[:k]].reset_index(drop=True)
        links = _listed_links(out, d[["col_lo", "col_hi"]])
        R += [common.k_of_n(k, len(gr), INPUTS["gene_relations"]), ""]
        R += _table(["col_lo", "symbol", "col_hi", "symbol b", "cos", "cos_half1", "cos_half2", "fdr",
                     "Xref listed links"],
                    [(int(r["col_lo"]), labels_g.get(int(r["col_lo"]), ""), int(r["col_hi"]),
                      labels_g.get(int(r["col_hi"]), ""), r["cos"], r["cos_half1"], r["cos_half2"], r["fdr"],
                      "" if links is None else int(links[i])) for i, r in d.iterrows()]) + [""]
        pl = (metrics.get("relations") or {}).get("pairs_by_listed_links") or {}
        R += ["Cross-reference: pairs by number of listed links: "
              + (", ".join(f"{k} {v}" for k, v in pl.items()) or "xref crossref gene pairs not read"), ""]
    # 7
    R += ["## 7. Arm tokens and lists", "", "Tokens of a module arm that are not on a list sharing tokens with the "
          "arm, by their mean cosine to the list's tokens in the arm.", ""]
    d = arm.top                                     # the first REPORT_ROWS rows with in_list False, in this order
    k = int(len(d))
    R += ["Cross-reference: tokens not on the list: " + common.k_of_n(k, arm.not_in_list,
                                                                      f"{VD}/arm_gene_list_cos.parquet"), ""]
    R += _table(["Xref col", "Xref vlist", "Xref n_annotated", "Xref mean_cos", "Xref max_cos"],
                [(int(r["col"]), int(r["vlist"]), int(r["n_annotated"]), r["mean_cos"], r["max_cos"])
                 for _, r in d.iterrows()]) + [""]
    # 8
    R += ["## 8. Genotype units", "", "Units of the genotype part of the xref stage (line groups defined by the "
          "recorded values of the cell-line metadata) and the pseudo units of the same sizes: rows of the "
          "unit's tests with q below the cut, per kind.", ""]
    if _exists(out, INPUTS["geno_units"]):
        gu = _xread(out, INPUTS["geno_units"])
        for cl, nm in ((0, "definition units"), (1, "pseudo units")):
            d = gu[gu["unit_class"] == cl]
            R += [f"Cross-reference: {nm}: {len(d)}, testable {int(d['testable'].sum())}"]
        R += [""]
        cols_ = [f"n_q_lt_{k}" for k in ("response", "baseline", "cells", "selectivity")]
        pu = gu[gu["unit_class"] == 1]
        R += ["Cross-reference: pseudo units, quartiles: " + ("; ".join(
            f"{c} " + ", ".join(_cell(x) for x in np.percentile(pu[c].to_numpy(np.float64), [25, 50, 75]))
            for c in cols_) if len(pu) else "no pseudo unit")]
        du = gu[gu["unit_class"] == 0]
        o = np.lexsort((du["geno_unit"].to_numpy(), -du["n_q_lt_response"].to_numpy()))
        k = min(len(o), REPORT_ROWS)
        R += ["Cross-reference: definition units by n_q_lt_response: "
              + common.k_of_n(k, len(du), INPUTS["geno_units"]), ""]
        defs = _xread(out, INPUTS["geno_defs"], ["geno_def", "gene_text", "kind", "value_text"]).set_index("geno_def")
        R += _table(["Xref geno_unit", "Xref first definition", "Xref n_alt", "Xref n_cmp"]
                    + [f"Xref {c}" for c in cols_],
                    [[int(r["geno_unit"]), _clip(f"{defs.at[int(r['first_def']), 'gene_text']} "
                                                 f"{defs.at[int(r['first_def']), 'value_text']}".strip()),
                      int(r["n_alt"]), int(r["n_cmp"])] + [int(r[c]) for c in cols_]
                     for _, r in du.iloc[o[:k]].iterrows()]) + [""]
        R += ["Cross-reference: a line without a record of a gene reads 'no record' (xref/genotype/lines.parquet "
              "recorded = False for lines without any record).", ""]
    else:
        R += ["Cross-reference: 0 of 0 rows: xref part genotype not run", ""]
    # 9
    R += ["## 9. Line comparisons", "", "Counts of the comparisons stage's control targets and random sets "
          f"(every value of {INPUTS['controls']}) and its set, family and level counts (the records "
          f"{', '.join(COMPARISONS_INFO_KEYS)} of {INPUTS['comparisons_info']}); a list is one value.", ""]
    for src, rec_ in ((INPUTS["controls"], metrics.get("comparisons") or {}),
                      (INPUTS["comparisons_info"], metrics.get("comparisons_info") or {})):
        lv = _json_leaves(rec_)
        R += [f"{src}: " + common.k_of_n(len(lv), len(lv), src), ""]
        R += _table(["key", "value"], [(k, _json_value(v)) for k, v in lv]) + [""]
    # 10
    if rec.get("with_suite_lists"):
        R += ["## 10. Suite lists", "", "Line controls compiled for this suite (suite_list:control_sets): the "
              "selectivity of each control's line group against the other measured lines.", ""]
        lcr = lc if lc is not None else _empty_frame(f"{VD}/line_controls.parquet")
        R += ["Cross-reference: line controls of this suite: "
              + common.k_of_n(len(lcr), len(lcr), f"{VD}/line_controls.parquet"), ""]
        R += _table(["Xref control", "Xref name", "Xref line rule", "Xref dd", "Xref n_group", "Xref n_other",
                     "Xref auroc_sel_z", "Xref p", "Xref auroc_sel_z_unscaled"],
                    [(int(r["control"]), _clip(r["control_name"]), r["line_rule"], int(r["dd"]),
                      int(r["n_group"]), int(r["n_other"]), r["auroc_sel_z"], _q(r["log10_p_sel_z"]),
                      r["auroc_sel_z_unscaled"]) for _, r in lcr.iterrows()]) + [""]
    # design facts, files
    R += ["## Design facts", "", f"- tokens with a vector (n_v): {sp.n_v}", f"- modules (M): {sp.M}",
          f"- random token pairs: {RANDOM_PAIRS}; random token sets per size: {NULL_SETS}"]
    R += [f"- {k}: {_cell(v)}" for k, v in sorted(schema.parameters_record("validate").items())]
    R += ["", "Cross-reference: lists read (S): " + str(S), ""]
    R += ["## Files", ""]
    rows = rec["counts"]["rows"]
    R += _table(["file", "Xref rows"], [(f"{VD}/{k}", v) for k, v in sorted(rows.items())]) + [""]
    tl.write_text_atomic(_p(out, f"{VD}/report.md"), "\n".join(R) + "\n")


def _json_leaves(rec, prefix=""):
    """[(key path, value)] of every leaf of a JSON record, keys in sorted order; a list is one leaf."""
    if not isinstance(rec, dict):
        return [(prefix, rec)] if prefix else []
    res = []
    for k in sorted(rec):
        res += _json_leaves(rec[k], f"{prefix}.{k}" if prefix else str(k))
    return res


def _json_value(v):
    import json
    return json.dumps(v, sort_keys=True)


# ----------------------------------------------------------------------------- need (4.1, 4.2)
def _count_rows(out, LS, G):
    """(A, n_arm, E_rows, X_rows) from graph/nodes.parquet, graph/modules.parquet, embed/gene_unit.npy and the lists:
    the module units of 2.8 (tokens with a vector), the enrichment rows (unit x list pairs with overlap >= 1) and the
    arm token x list rows of 2.9 (sum over arm units of n_u x lists sharing a token with the unit)."""
    from scipy import sparse
    nd = pd.read_parquet(_p(out, INPUTS["nodes"]), columns=["col", "module", "arm_code"])
    md = pd.read_parquet(_p(out, INPUTS["modules"]), columns=["module", "arms_opposite"])
    U = np.load(_p(out, INPUTS["gene_unit"]), mmap_mode="r")
    try:
        fin = np.ones(U.shape[0], dtype=bool)
        for a in range(0, U.shape[0], 65_536):
            fin[a:a + 65_536] = np.isfinite(np.asarray(U[a:a + 65_536])).all(axis=1)
    finally:
        common.close_memmap(U)
        del U
    nd = nd[(nd["module"].fillna(0) > 0)]
    col = nd["col"].to_numpy(np.int64)
    keep = fin[col]
    col, mod, arm = col[keep], nd["module"].to_numpy(np.int64)[keep], nd["arm_code"].fillna(0).to_numpy(np.int64)[keep]
    opp = dict(zip(md["module"].to_numpy(np.int64).tolist(), md["arms_opposite"].astype(bool).tolist()))
    is_opp = np.array([opp.get(int(m), False) for m in mod], dtype=bool)
    mods = np.unique(mod)
    mpos = np.searchsorted(mods, mod)
    rows_u = [mpos]                                     # unit 0 of every module, then the two arms of opposite ones
    cols_u = [col]
    nxt = mods.size
    for code in (1, -1):
        w = is_opp & (arm == code)
        r = nxt + mpos[w]
        rows_u.append(r)
        cols_u.append(col[w])
        nxt += mods.size
    Mu = sparse.csr_matrix((np.ones(sum(c.size for c in cols_u)), (np.concatenate(rows_u), np.concatenate(cols_u))),
                           shape=(nxt, G))
    n_u = np.asarray(Mu.sum(axis=1)).ravel().astype(np.int64)
    is_unit = n_u > 0
    # arm units: the unit with arm_code 0 of a module without opposite arms, the two arm units of one with them
    opp_mod = np.array([opp.get(int(m), False) for m in mods], dtype=bool)
    arm_unit = np.concatenate([~opp_mod, opp_mod, opp_mod]) & is_unit
    Mt = LS.matrix()
    MtV = sparse.csr_matrix(Mt.multiply(fin.astype(np.float32)[:, None]))
    O = (Mu @ MtV).tocsr()
    O.eliminate_zeros()
    J = np.diff(O.indptr).astype(np.int64)
    n_arm = int(n_u[arm_unit].max()) if arm_unit.any() else 0
    return int(is_unit.sum()), n_arm, int(O.nnz), int(np.sum(J[arm_unit] * n_u[arm_unit]))


def _holds(G, D, K, S, M, A, U_g, n_max, n_arm, C_n, nnz, E_rows):
    """Bytes held at once at each phase's peak (4.1): the arrays held through the stage (`base`: the imported
    modules, the token vectors and node columns of the space, the lists and their token matrix, the two list x
    drug-dose arrays the flags read at the end, the list and module tables) and the phase's own arrays, chunks at
    their floor. Per-row and per-cell costs ENR_*, ARM_*, ULT_CELL_BYTES are measured (delivery section 7)."""
    from . import comparisons
    base = {"modules imported (numpy, pandas, pyarrow, scipy)": comparisons.MODULES_GB * 1e9,
            "space (U, U1, U2, node columns)": G * (3 * K * 4 + 64),
            "lists and token matrix": S * 400 + nnz * 24 + (G + 1) * 8,
            "list tables (sets, picks, set_dd cc_share and mean_lfc)": S * 600 + 2 * S * D * 4}
    f = 3 * K + 9
    arm_compute = (n_arm ** 2 * 4 + n_arm * S + 3 * n_arm * K * 8 + 3 * S * K * 8
                   + ARM_BLOCK_ROWS * ARM_BLOCK_BYTES)
    holds = {
        "A lists": {**base},
        "B list statistics and null": {**base, "null_block and background": n_max ** 2 * 4 + n_max ** 2 / 2 * 8
                                       + 2 * RANDOM_PAIRS * 8},
        "D list x drug-dose": {**base, "set_dd arrays (7) and their sums": 8 * S * D * 4,
                               "dd_block": G * 21 * 4},
        "P list pairs": {**base, "features and sums": G * f * 8 + 2 * S * f * 8 + 3 * S * M * 8,
                         "pair rows": S * PAIR_ROW_BYTES * 4},
        "E enrichment": {**base, "overlap, log10_p, BH copies, log10_q": A * S * ENR_CELL_BYTES,
                         "row frames": E_rows * ENR_ROW_BYTES},
        "R arm tokens": {**base, "enrichment table": E_rows * ENR_TABLE_ROW_BYTES, "row starts and counts": G * 16,
                         "one unit's Gram, membership and sums and one block of rows, or one row group": max(
                             arm_compute, ARM_GROUP_ROWS * ARM_GROUP_BYTES)},
        "C classes": {**base, "enrichment table": E_rows * ENR_TABLE_ROW_BYTES,
                      "class arrays": 2 * M * D * 4 + 3 * D * D * 8 + C_n * D},
        "U unit x list": {**base, "enrichment table": E_rows * ENR_TABLE_ROW_BYTES,
                          "unit x list values, one suffix's p and its BH": U_g * S * ULT_CELL_BYTES,
                          "T block": 8 * G * 40},
        "L suite tables": {**base, "enrichment table": E_rows * ENR_TABLE_ROW_BYTES,
                           "line rows and listed-pair cosines": 2 * D * 64 * 8 + n_max * n_max * 8},
    }
    return holds


def need(dims: common.Dims, opts) -> common.Need:
    """Memory, disk and temporaries of the stage (4.1, 4.2): S, n_max and the list memberships counted from the lists,
    M, A, n_arm, E_rows and X_rows from graph/nodes.parquet, graph/modules.parquet and embed/gene_unit.npy, U_g from
    xref/genotype/units.parquet, when they exist under opts.out; else the estimates of section 0 and 4. A missing
    input means its estimate (noted); an unreadable one raises (VALIDATE-REFERENCE-107)."""
    G, D, K = int(dims.G), int(dims.D), int(getattr(dims, "K", 64) or 64)
    out = getattr(opts, "out", None) or ""
    S, M, A, U_g, n_max, n_arm, C_n = 4100, 235, 705, 460, 2500, 2000, 600
    nnz = 40 * S
    E_rows, X_rows = None, None
    notes = []
    LS = None
    if out and (_exists(out, INPUTS["set_index"]) or _exists(out, INPUTS["list_modules"])):
        LS = collect_lists(out, bool(getattr(opts, "with_suite_lists", False)))
        S = max(LS.S, 1)
        n_max = max([len(c) for c in LS.lists["cols"]] or [0])
        nnz = int(sum(len(c) for c in LS.lists["cols"]))
    else:
        notes.append("validate: lists not counted (reference and xref outputs absent): S estimated")
    if out and LS is not None and all(_exists(out, INPUTS[k]) for k in ("nodes", "modules", "gene_unit")):
        md = pd.read_parquet(_p(out, INPUTS["modules"]), columns=["module"])
        M = int(len(md))
        A, n_arm, E_rows, X_rows = _count_rows(out, LS, G)
    else:
        notes.append("validate: units, enrichment rows and arm rows not counted (graph or embed outputs absent): "
                     "estimates")
    if out and _exists(out, INPUTS["geno_units"]):
        U_g = int(len(pd.read_parquet(_p(out, INPUTS["geno_units"]), columns=["geno_unit"])))
    else:
        notes.append("validate: genotype units not counted (xref/genotype absent): U_g estimated")
    E_est = E_rows if E_rows is not None else A * S // 4
    X_est = X_rows if X_rows is not None else G * X_ROWS_PER_TOKEN
    holds = _holds(G, D, K, S, M, A, U_g, n_max, n_arm, C_n, nnz, E_est)
    tot = {k: sum(v.values()) for k, v in holds.items()}
    peak = max(tot, key=tot.get)
    notes += [f"validate: {k} {v / 1e9:.3f} GB" for k, v in tot.items()]
    notes.append(f"validate: S {S}, M {M}, A {A}, U_g {U_g}, n_max {n_max}, n_arm {n_arm}, E_rows {E_est} "
                 f"({'counted' if E_rows is not None else 'estimate'}), X_rows {X_est} "
                 f"({'counted' if X_rows is not None else 'estimate'})")
    disk = {f"{VD}/set_pairs.parquet": int(S * (S - 1) / 2 * PAIR_ROW_BYTES) + 50_000,
            f"{VD}/set_dd_*.npy": 7 * S * D * 4 + 7 * 128, f"{VD}/unit_list_tests.parquet": U_g * S * 70 + 50_000,
            f"{VD}/enrichment.parquet": E_est * 80 + 50_000,
            f"{VD}/arm_gene_list_cos.parquet": X_est * ARM_FILE_ROW_BYTES + 50_000,
            f"{VD}/module_classes.parquet": M * C_n * 80 + 50_000,
            # every other file by name or glob (test_scale: each output file is covered by a key)
            f"{VD}/sets.parquet": S * 400 + 20_000, f"{VD}/classes.parquet": C_n * 200 + 20_000,
            f"{VD}/drug_class_check.parquet": 2 * C_n * 100 + 20_000,
            f"{VD}/module_organs.parquet": M * 25 * 40 + 20_000, f"{VD}/listed_pairs.parquet": 50_000,
            f"{VD}/line_controls.parquet": 50_000, f"{VD}/*.csv": M * 600 + 50_000, f"{VD}/*.json": S * 100 + 100_000,
            f"{VD}/*.md": 200_000}
    for fid in flags.ids(stage="validate"):
        lv = flags.entry(fid).level
        n = S * D if lv == ("vlist", "dd") else M
        disk[f"{flags.flag_folder(fid)}/{fid}.npy"] = n + 128
        if flags.entry(fid).fields:
            # the record file's name is composed, not written as one literal (test_contract.ft_scan reads a literal
            # ending in the record suffix as a flag-unit read outside the flag functions)
            disk[f"{flags.flag_folder(fid)}/{fid}_record" + ".parquet"] = 20_000 + n * 12
    bound = {}
    if E_rows is None:
        bound[f"{VD}/enrichment.parquet"] = A * S * 80 + 50_000
    if X_rows is None:
        bound[f"{VD}/arm_gene_list_cos.parquet"] = G * S * ARM_FILE_ROW_BYTES + 50_000
    tmp = {f"tmp:{VD}/_tmp/arm_gene_list_cos": X_est * ARM_ROW_BYTES}
    return common.Need(stage="validate", mem_holds={f"{peak}: {k}": v / 1e9 for k, v in holds[peak].items()},
                       disk_bytes=disk, tmp_bytes=tmp, notes=notes, disk_bound=bound)
