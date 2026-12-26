"""The graph stage (contract 2.0.0; 30-space 4): an edge graph of tokens from relations rows, Louvain communities,
module arms, t-SNE and spread layouts, and per-module mean per-line z over every drug-dose and line.

Nodes: one node per representative token (first member of a gene_key tie group) with a vector, in col order; the
other members of the tie group share the node (one position per tie group). Edges: each node's K_EDGES strongest
relations rows by abs cosine (ties at the cut kept) with abs_cos >= MIN_EDGE and half_rule_code 2, or half_rule_code 1
with abs_cos >= ONE_HALF_EDGE. Communities: networkx Louvain (seed keys.label_free_seed), refined by Louvain on the
community's own subgraph when it holds more than MAX_MODULE tokens or is loose (mean off-diagonal abs cos below
LOOSE_COS), at most SPLIT_DEPTH levels, processed in order of the smallest member col. Modules: communities of at least
MIN_MODULE tokens. Arms: the sign of each member's projection on the module's first right singular vector; a module
has two arms when at least MIN_MODULE members sit on the minus side and the mean cosine between the sides is at most
ARMS_OPPOSITE. Maps: t-SNE of the K_LAYOUT nearest nodes by abs cos (nodal map, x y) and by cos (signed map, xs ys);
spread layouts (xm ym, xsm ysm) move the groups apart as blocks. Module values: arm-1 mean minus arm-(-1) mean of the
per-line z (DDL_z) and pooled z (DD_z) over every drug-dose and line, with the unscaled twins. Covariates: Pearson and
Spearman correlation of each module's pooled z with four per-drug-dose measures of core, with a permutation null. No
number reads a flag: flag columns come from the flag pass after every numeric file is written."""

import gc
import heapq
import os
import time
import warnings

import numpy as np
import pandas as pd
import pyarrow as pa

from . import common, flags, keys, schema
from . import tlib as tl
from .embed import GENE_BLOCK
from .relations import Pop, _tile

CONTRACT = "2.0.0"
VERSION = 8

# ----------------------------------------------------------------------------- parameters (30-space 4.3)
K_EDGES = 15
MIN_EDGE = 0.3
ONE_HALF_EDGE = 0.5
RESOLUTION = 1.0
MIN_MODULE = 5
MAX_MODULE = 300
LOOSE_COS = 0.3
SPLIT_DEPTH = 4
ARMS_OPPOSITE = -0.2
K_LAYOUT = 90
TSNE_PERPLEXITY_MAX = 30
TSNE_ITER = 1000
TSNE_INIT_SD = 1e-4
SPREAD_LINK = 3.0
SPREAD_GAP = 0.3
SPREAD_FILL = 0.4
SPREAD_FILL_ISLANDS = 0.6
SPREAD_NEAR = 5
N_MOD_DRUGS = 8
N_SPREAD_DD = 8
COV_PERM = 200
COV_NULL_Q = 0.99
PRESERVE_TOP = 15
PRESERVE_K = 50
NX_BYTES_PER_EDGE = 600
NX_BYTES_PER_NODE = 500
TSNE_BYTES_PER_NODE = 10000
# relations rows (measured on the scale fixture, G 62,719, 6,271,900 rows): REL_ROW_BYTES_READ while the edges are
# selected (the parquet read and select_edges' int64 and reordered copies: 1.23 GB above the inputs), and
# REL_ROW_BYTES_HELD from then on (the six columns kept for partner_preservation and the read's retained pools:
# 0.80 GB)
REL_ROW_BYTES_READ = 200
REL_ROW_BYTES_HELD = 128
# left after the rows are freed and the arrow pool released (6,271,300 rows of the six columns read with
# pd.read_parquet: 0.397 GB held, 0.061 GB left)
REL_ROW_BYTES_LEFT = 10

COVARIATES = (("umi_per_cell", "umi_per_cell_log2_vs_plate"), ("genes_per_cell", "genes_per_cell_log2_vs_plate"),
              ("cells", "cells_log2_vs_plate"), ("composition", "composition_shift_log2"))
LAYOUTS = (("x", "y"), ("xs", "ys"), ("xm", "ym"), ("xsm", "ysm"))
MAPS = ("nodal", "signed")

# implementation constants (4.6; legacy label units)
RUNTIME_GB = 0.10
NM_DESIGN = 1000
LEGACY_TOP_MEMBERS = 15
LEGACY_RESPONSIVE_LINES = 8
MIX_K = 5

EM, RE, GR = "embed", "relations", "graph"
FX = "atlas/effects"
INPUTS = {"unit": f"{EM}/gene_unit.npy", "relations": f"{RE}/gene_relations.parquet",
          "keys_genes": f"{FX}/keys/genes.parquet", "keys_dds": f"{FX}/keys/dds.parquet",
          "keys_lines": f"{FX}/keys/lines.parquet", "ddl_z": "tensor/DDL_z.npy",
          "ddl_z_unscaled": "tensor/DDL_z_unscaled.npy", "dd_z": f"{FX}/DD_z.npy",
          "dd_z_unscaled": f"{FX}/DD_z_unscaled.npy", "covariates": f"{FX}/drugdoses.parquet"}
LINE_LABELS = "tables/lines.parquet"          # cell_name for the legacy responsive_lines label unit
DD_FLAG_STAGES = ("effects", "tables")
MODULE_FLAG = "module_covariate_abs_r_ge"

DEPRECATED = {"COLUMN_DOCS": "explorer-export", "FILE_DOCS": "explorer-export"}


def __getattr__(name):
    if name in DEPRECATED:
        from . import space_legacy
        return space_legacy.served("graph", name)
    raise AttributeError(f"module 'tahoemap.graph' has no attribute {name!r}")


def log(msg):
    common.log(msg)


def _path(out, key):
    return os.path.join(out, *INPUTS[key].split("/"))


def _require(out, key):
    p = _path(out, key)
    if not os.path.exists(p):
        raise SystemExit(f"graph: input {INPUTS[key]} is missing")
    return p


# ----------------------------------------------------------------------------- edges (4.4.1)
def select_edges(rows: pd.DataFrame, rep: np.ndarray) -> pd.DataFrame:
    """The undirected edges of 4.4.1 from relations rows (col_a, col_b, rank, cos, abs_cos, half_rule_code; file
    order: col_a asc, rank asc). rep: per token the col of its tie group's representative. Returns col_a < col_b
    (rep cols), cos, abs_cos, sign, half_rule_code, sorted by (col_a, col_b); attrs edges_tied_at_cut."""
    rep = np.asarray(rep, dtype=np.int64)
    ca = rows["col_a"].to_numpy(np.int64)
    cb = rows["col_b"].to_numpy(np.int64)
    rk = rows["rank"].to_numpy(np.int64)
    ac = rows["abs_cos"].to_numpy(np.float32)
    co = rows["cos"].to_numpy(np.float32)
    hc = rows["half_rule_code"].to_numpy(np.int8)
    o = np.lexsort((rk, ca))
    ca, cb, rk, ac, co, hc = ca[o], cb[o], rk[o], ac[o], co[o], hc[o]
    keep = (ac >= np.float32(MIN_EDGE)) & ((hc == 2) | ((hc == 1) & (ac >= np.float32(ONE_HALF_EDGE))))
    keep &= rep[ca] == ca
    bp = rep[cb]
    keep &= bp != ca
    ca, bp, rk, ac, co, hc = ca[keep], bp[keep], rk[keep], ac[keep], co[keep], hc[keep]
    # first row per (col_a, b') in rank order (rows are in (col_a, rank) order)
    _, first = np.unique(np.stack([ca, bp], axis=1), axis=0, return_index=True)
    first = np.sort(first)
    ca, bp, rk, ac, co, hc = ca[first], bp[first], rk[first], ac[first], co[first], hc[first]
    # per col_a: (abs_cos desc, b' asc); the first K_EDGES plus rows equal to the K_EDGES-th
    o = np.lexsort((bp, -ac.astype(np.float64), ca))
    ca, bp, rk, ac, co, hc = ca[o], bp[o], rk[o], ac[o], co[o], hc[o]
    start = np.r_[0, np.flatnonzero(ca[1:] != ca[:-1]) + 1] if ca.size else np.zeros(0, np.int64)
    pos = np.arange(ca.size) - np.repeat(start, np.diff(np.r_[start, ca.size])) if ca.size else np.zeros(0, np.int64)
    sel = pos < K_EDGES
    cut_idx = start + K_EDGES - 1
    grp = np.repeat(np.arange(start.size), np.diff(np.r_[start, ca.size])) if ca.size else np.zeros(0, np.int64)
    ends = np.r_[start[1:], ca.size] if ca.size else np.zeros(0, np.int64)
    has_cut = cut_idx < ends
    cutv = np.full(start.size, np.nan, dtype=np.float32)
    cutv[has_cut] = ac[cut_idx[has_cut]]
    extra = ~sel & has_cut[grp] & (ac == cutv[grp]) if ca.size else np.zeros(0, bool)
    tied = int(extra.sum())
    sel |= extra
    ca, bp, rk, ac, co, hc = ca[sel], bp[sel], rk[sel], ac[sel], co[sel], hc[sel]
    # undirected: first occurrence in (col_a, rank) order
    o = np.lexsort((rk, ca))
    ca, bp, rk, ac, co, hc = ca[o], bp[o], rk[o], ac[o], co[o], hc[o]
    lo, hi = np.minimum(ca, bp), np.maximum(ca, bp)
    _, first = np.unique(np.stack([lo, hi], axis=1), axis=0, return_index=True) if lo.size else (None, np.zeros(0, int))
    first = np.sort(first)
    e = pd.DataFrame({"col_a": lo[first].astype(np.int32), "col_b": hi[first].astype(np.int32), "cos": co[first],
                      "abs_cos": ac[first], "sign": np.sign(co[first]).astype(np.int8), "half_rule_code": hc[first]})
    e = e.sort_values(["col_a", "col_b"], kind="stable").reset_index(drop=True)
    e.attrs["edges_tied_at_cut"] = tied
    return e


# ----------------------------------------------------------------------------- communities (4.4.2)
def _mean_abs_cos(U, idx, w):
    """Mean off-diagonal abs cos over the tokens of the nodes idx (w tokens per node; a tie group's tokens are
    identical, cosine 1); NaN with fewer than 2 tokens."""
    idx = np.asarray(idx, dtype=np.int64)
    ww = np.asarray(w, dtype=np.float64)[idx]
    T = float(ww.sum())
    if T < 2:
        return float("nan")
    M = np.asarray(U[idx], dtype=np.float64)
    tot = 0.0
    for r0 in range(0, idx.size, GENE_BLOCK):
        r1 = min(idx.size, r0 + GENE_BLOCK)
        C = np.abs(M[r0:r1] @ M.T)
        tot += float(ww[r0:r1] @ C @ ww)
    tot -= float(ww @ ww)                     # the diagonal: each token with itself
    return tot / (T * (T - 1.0))


def communities(nodes: np.ndarray, edges: pd.DataFrame, U: np.ndarray, w=None, stats=None):
    """Louvain communities of the node graph and their refinement (4.4.2). nodes: node cols (col order); edges:
    select_edges output; U: unit rows of the nodes; w: tokens per node (1 when None). Returns (community per node,
    numbered 1..nc by (tokens desc, smallest col asc); depth per community); stats receives modules_split."""
    import networkx as nx
    nodes = np.asarray(nodes, dtype=np.int64)
    n = nodes.size
    w = np.ones(n, dtype=np.int64) if w is None else np.asarray(w, dtype=np.int64)
    pos = {int(c): i for i, c in enumerate(nodes)}
    Gx = nx.Graph()
    Gx.add_nodes_from(int(c) for c in nodes)
    Gx.add_weighted_edges_from(zip(edges["col_a"].astype(int).tolist(), edges["col_b"].astype(int).tolist(),
                                   edges["abs_cos"].astype(float).tolist()))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        first = nx.community.louvain_communities(Gx, weight="weight", resolution=RESOLUTION,
                                                 seed=keys.label_free_seed("graph.louvain", 0) % 2 ** 31) if n \
            else []
    heap = []
    for c in first:
        idx = np.sort(np.array([pos[int(x)] for x in c], dtype=np.int64))
        heapq.heappush(heap, (int(idx[0]), 0, idx.tolist()))
    final, n_split = [], 0
    while heap:
        _, depth, idx = heapq.heappop(heap)
        idx = np.asarray(idx, dtype=np.int64)
        tokens = int(w[idx].sum())
        loose = tokens > MAX_MODULE or (tokens > 2 * MIN_MODULE and _mean_abs_cos(U, idx, w) < LOOSE_COS)
        if not loose or depth >= SPLIT_DEPTH:
            final.append((idx, depth))
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parts = nx.community.louvain_communities(Gx.subgraph([int(nodes[i]) for i in idx]), weight="weight",
                                                     resolution=RESOLUTION,
                                                     seed=keys.label_free_seed("graph.louvain", depth + 1) % 2 ** 31)
        if len(parts) <= 1:
            final.append((idx, depth))
            continue
        n_split += 1
        for p in parts:
            pi = np.sort(np.array([pos[int(x)] for x in p], dtype=np.int64))
            heapq.heappush(heap, (int(pi[0]), depth + 1, pi.tolist()))
    final.sort(key=lambda t: (-int(w[t[0]].sum()), int(t[0][0])))
    comm = np.zeros(n, dtype=np.int64)
    depth = np.zeros(len(final), dtype=np.int64)
    for k, (idx, d) in enumerate(final, 1):
        comm[idx] = k
        depth[k - 1] = d
    if stats is not None:
        stats["modules_split"] = n_split
    return comm, depth


# ----------------------------------------------------------------------------- arms (4.4.3)
def _mean_cos(M, a, b, same):
    if same:
        n = a.size
        if n * (n - 1) < 2:
            return float("nan")
        S = M[a] @ M[a].T
        return float((S.sum() - np.trace(S)) / (n * (n - 1)))
    if a.size * b.size < 2:
        return float("nan")
    return float((M[a] @ M[b].T).mean())


def arms(U_members: np.ndarray, cols: np.ndarray) -> dict:
    """The arms of one module (4.4.3). U_members: unit rows of the member tokens; cols: their cols. Returns p
    (axis_proj), vt0, side_code, arm_code, member_order and the arm statistics."""
    M = np.asarray(U_members, dtype=np.float64)
    cols = np.asarray(cols, dtype=np.int64)
    _, _, vt = np.linalg.svd(M, full_matrices=False)
    vt0 = vt[0].copy()
    p = M @ vt0
    npos, nneg = int((p > 0).sum()), int((p < 0).sum())
    flip = npos < nneg
    if npos == nneg:
        s = float(p.sum())
        if s != 0.0:
            flip = s < 0
        else:
            nz = np.flatnonzero(p != 0)
            flip = bool(nz.size) and bool(p[nz[np.argmin(cols[nz])]] < 0)
    if flip:
        p, vt0 = -p, -vt0
    side = np.where(p >= 0, 1, -1).astype(np.int8)
    plus, minus = np.flatnonzero(side == 1), np.flatnonzero(side == -1)
    between = _mean_cos(M, plus, minus, False)
    opposite = bool(minus.size >= MIN_MODULE and np.isfinite(between) and between <= ARMS_OPPOSITE)
    arm = side.copy() if opposite else np.ones_like(side)
    order = np.zeros(cols.size, dtype=np.int64)
    for a in (1, -1):
        idx = np.flatnonzero(arm == a)
        o = idx[np.lexsort((cols[idx], -np.abs(p[idx])))]
        order[o] = np.arange(1, o.size + 1)
    return {"p": p, "vt0": vt0, "side_code": side, "arm_code": arm, "member_order": order,
            "n_plus": int(plus.size), "n_minus": int(minus.size),
            "mean_cos_within_plus": _mean_cos(M, plus, plus, True),
            "mean_cos_within_minus": _mean_cos(M, minus, minus, True),
            "mean_cos_between_arms": between, "arms_opposite": opposite}


# ----------------------------------------------------------------------------- layout neighbours and t-SNE (4.4.4-5)
def _knn(U, signed):
    """Per node the kk = min(K_LAYOUT, n - 1) most similar other nodes by (similarity desc, col asc) (keys.top_k on
    the candidates at or above the kk-th value), distance max(1 - S, 1e-6); S = cos (signed) or abs cos."""
    n = U.shape[0]
    kk = min(K_LAYOUT, n - 1)
    rows, cols, dist = [], [], []
    if kk < 1:
        return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0, np.float64)
    nb = -(-n // GENE_BLOCK)
    allc = np.arange(n, dtype=np.int64)
    for i in range(nb):
        C = np.concatenate([_tile(U, i, j) for j in range(nb)], axis=1)
        r0 = i * GENE_BLOCK
        S = C if signed else np.abs(C)
        for k in range(S.shape[0]):
            s = S[k].copy()
            s[r0 + k] = -np.inf
            kth = -np.partition(-s, kk - 1)[kk - 1]
            cand = np.flatnonzero(s >= kth)
            idx, _t, _n = keys.top_k(s[cand], kk, allc[cand], descending=True)
            sel = cand[idx]
            rows.append(np.full(sel.size, r0 + k, dtype=np.int64))
            cols.append(sel)
            dist.append(np.maximum(1.0 - s[sel], 1e-6))
    return np.concatenate(rows), np.concatenate(cols), np.concatenate(dist)


def _tsne_init(U):
    """The first two left singular vectors of U - mean, sign fixed (largest abs entry positive; ties: smallest
    index), scaled to standard deviation TSNE_INIT_SD."""
    n = U.shape[0]
    X = np.asarray(U, dtype=np.float64) - np.asarray(U, dtype=np.float64).mean(axis=0)
    u = np.linalg.svd(X, full_matrices=False)[0]
    init = np.zeros((n, 2), dtype=np.float64)
    for c in range(min(2, u.shape[1])):
        v = u[:, c]
        a = np.abs(v)
        j = int(np.flatnonzero(a == a.max())[0])
        v = -v if v[j] < 0 else v
        sd = float(v.std())
        init[:, c] = v / sd * TSNE_INIT_SD if sd > 0 else 0.0
    return init.astype(np.float32)


def _tsne(n, rows, cols, dist, init, map_id, facts):
    from scipy.sparse import csr_matrix
    from sklearn.manifold import TSNE
    if n < 4 or rows.size == 0:
        facts.setdefault("tsne_argument", "")
        facts.setdefault("tsne_method", "")
        return np.asarray(init, dtype=np.float32).copy()
    Dm = csr_matrix((dist, (rows, cols)), shape=(n, n))
    kmin = int(np.diff(Dm.indptr).min())
    perp = float(max(2.0, min(float(TSNE_PERPLEXITY_MAX), (kmin - 2) / 3.0)))
    kw = dict(n_components=2, metric="precomputed", init=init, learning_rate="auto", perplexity=perp,
              random_state=keys.label_free_seed("graph.tsne", map_id) % 2 ** 31, method="barnes_hut")
    try:
        ts = TSNE(max_iter=TSNE_ITER, **kw)
        facts["tsne_argument"] = "max_iter"
    except TypeError:
        ts = TSNE(n_iter=TSNE_ITER, **kw)
        facts["tsne_argument"] = "n_iter"
    facts["tsne_method"] = "barnes_hut"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        Y = ts.fit_transform(Dm)
    return np.asarray(Y, dtype=np.float32)


# ----------------------------------------------------------------------------- spread layouts (4.4.6; GI-07)
def _mds2(Dm, iters=300):
    """2D points whose distances fit the dissimilarities Dm: classical MDS refined by SMACOF; eigenvector signs fixed
    (largest entry positive); deterministic."""
    from scipy.linalg import eigh
    n = len(Dm)
    if n == 1:
        return np.zeros((1, 2))
    if n == 2:
        return np.array([[0.0, 0.0], [float(Dm[0, 1]), 0.0]])
    J = np.eye(n) - 1.0 / n
    B = -0.5 * J @ (Dm ** 2) @ J
    w, V = eigh(B, subset_by_index=[n - 2, n - 1])
    X = V[:, ::-1] * np.sqrt(np.maximum(w[::-1], 0.0))
    for c in range(2):
        a = np.abs(X[:, c])
        j = int(np.flatnonzero(a == a.max())[0])
        if X[j, c] < 0:
            X[:, c] = -X[:, c]
    t = np.arange(n, dtype=np.float64)
    X = X + 1e-6 * max(float(Dm.max()), 1e-9) * np.column_stack([np.cos(t), np.sin(t)])
    for _ in range(iters):
        d = np.sqrt(((X[:, None, :] - X[None, :, :]) ** 2).sum(-1))
        with np.errstate(divide="ignore", invalid="ignore"):
            Bm = np.where(d > 1e-12, -Dm / d, 0.0)
        np.fill_diagonal(Bm, 0.0)
        np.fill_diagonal(Bm, -Bm.sum(axis=1))
        Xn = Bm @ X / n
        done = np.abs(Xn - X).max() <= 1e-7 * max(float(np.abs(Xn).max()), 1e-12)
        X = Xn
        if done:
            break
    return X


def _collide(P, R, gap, iters=3000):
    """Discs (centres P, radii R) pushed apart until no two overlap; coincident centres part along the angle
    (7 a + 3 b) radians, a and b the group numbers (index + 1)."""
    from scipy.spatial import cKDTree
    P = np.array(P, dtype=np.float64)
    w = R.astype(np.float64) ** 2
    reach = 2.0 * float(R.max()) + gap
    tol = 1e-3 * max(gap, 1e-12)
    for _ in range(iters):
        pr = cKDTree(P).query_pairs(reach, output_type="ndarray")
        if not len(pr):
            break
        pr = pr[np.lexsort((pr[:, 1], pr[:, 0]))]
        a, b = pr[:, 0], pr[:, 1]
        dv = P[b] - P[a]
        d = np.hypot(dv[:, 0], dv[:, 1])
        ov = R[a] + R[b] + gap - d
        m = ov > tol
        if not m.any():
            break
        a, b, dv, d, ov = a[m], b[m], dv[m], d[m], ov[m]
        z = d < 1e-12
        if z.any():
            ang = ((a[z] + 1) * 7 + (b[z] + 1) * 3).astype(np.float64)
            dv[z] = np.column_stack([np.cos(ang), np.sin(ang)])
            d[z] = 1.0
        u = dv / d[:, None]
        fa = w[b] / (w[a] + w[b])
        mv = np.zeros_like(P)
        np.add.at(mv, a, -u * (ov * fa)[:, None])
        np.add.at(mv, b, u * (ov * (1.0 - fa))[:, None])
        P += 0.5 * mv
    return P


def _near(tree_pts, query, k, exclude_self=False):
    """The k nearest points of tree_pts to each query point in (distance, index) order (self removed by index when
    exclude_self: query point i is tree point i)."""
    from scipy.spatial import cKDTree
    n = tree_pts.shape[0]
    kq = min(n, k + (1 if exclude_self else 0))
    d, j = cKDTree(tree_pts).query(query, k=kq)
    d, j = d.reshape(len(query), -1), j.reshape(len(query), -1)
    if exclude_self:
        selfm = j == np.arange(len(query))[:, None]
        drop = np.where(selfm.any(axis=1), np.argmax(selfm, axis=1), kq - 1)
        keep = np.ones_like(j, dtype=bool)
        keep[np.arange(len(query)), drop] = False
        d, j = d[keep].reshape(len(query), -1), j[keep].reshape(len(query), -1)
    o = np.lexsort((j, d), axis=1) if d.size else np.zeros_like(j)
    return np.take_along_axis(d, o, axis=1)[:, :k], np.take_along_axis(j, o, axis=1)[:, :k]


def _mixing(xy, t_of, k=MIX_K):
    """Share of the k nearest grouped nodes of every grouped node (self removed by index) in another group."""
    g = t_of >= 0
    if g.sum() <= k or len(np.unique(t_of[g])) < 2:
        return 0.0
    _, j = _near(xy[g], xy[g], k, exclude_self=True)
    return float((t_of[g][j] != t_of[g][:, None]).mean())


def _pack(P, R, gap, fill):
    P = _collide(P, R, gap)
    w = R.astype(np.float64) ** 2
    area = float(np.pi * w.sum())

    def bound(Q):
        c = (Q * w[:, None]).sum(axis=0) / w.sum()
        return c, float((np.hypot(Q[:, 0] - c[0], Q[:, 1] - c[1]) + R).max())
    for _ in range(400):
        c, b = bound(P)
        if area >= fill * np.pi * b * b:
            break
        Q = _collide(c + (P - c) * 0.95, R, gap, iters=80)
        if bound(Q)[1] > 0.995 * b:
            break
        P = Q
    return _collide(P, R, gap)


def _block(p, spacing):
    """A group's members as one block: islands (single linkage within SPREAD_LINK x spacing) packed together."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    m = len(p)
    pr = cKDTree(p).query_pairs(SPREAD_LINK * spacing, output_type="ndarray") if m > 1 else np.zeros((0, 2), int)
    nc, lab = connected_components(coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(m, m)),
                                   directed=False)
    cen = np.array([p[lab == t].mean(axis=0) for t in range(nc)])
    if nc > 1:
        rad = np.array([max(float(np.hypot(*(p[lab == t] - cen[t]).T).max()), 0.5 * spacing) for t in range(nc)])
        size = np.bincount(lab, minlength=nc).astype(np.float64)
        c0 = (cen * size[:, None]).sum(axis=0) / size.sum()
        P = _pack(cen - c0, rad, 0.5 * spacing, SPREAD_FILL_ISLANDS)
        off = p - cen[lab] + P[lab]
    else:
        off = p - cen[0]
    off = off - np.median(off, axis=0)
    return off, float(np.hypot(off[:, 0], off[:, 1]).max()) + 0.5 * spacing


def _free_sim(xy, unit, vecs, signed, k=MIX_K):
    g, f = unit >= 0, unit < 0
    if vecs is None or not f.any() or g.sum() < k:
        return None
    _, j = _near(xy[g], xy[f], k)
    c = np.einsum("fk,fjk->fj", vecs[f], vecs[g][j])
    return float((c if signed else np.abs(c)).mean())


def spread_layout(xy, groups, directions, sim, signed: bool):
    """The spread layout of one map (GI-07): xy the t-SNE coordinates of the nodes; groups: group index per node
    (0.., -1 = none; index order = group number order); directions: unit direction per group; sim: node unit vectors;
    signed: distance 1 - cos (else 1 - abs cos). Returns (nodes x 2 float32, stats)."""
    from scipy.spatial import cKDTree
    xy = np.asarray(xy, dtype=np.float64)
    unit = np.asarray(groups, dtype=np.int64)
    out = xy.copy()
    G = len(directions)
    grouped = unit >= 0
    base = {"groups": float(G), "mixing_tsne": 0.0, "mixing_spread": 0.0, "free_nodes": float((~grouped).sum()),
            "free_sim_tsne": None, "free_sim_spread": None}
    if G < 2 or not grouped.any():
        return out.astype(np.float32), base
    spacing = float(np.median(cKDTree(xy).query(xy, k=2)[0][:, 1])) if len(xy) > 1 else 1.0
    spacing = spacing if spacing > 0 else 1e-3
    R, off = np.full(G, 0.5 * spacing), np.zeros_like(xy)
    for t in range(G):
        m = np.flatnonzero(unit == t)
        if len(m):
            off[m], R[t] = _block(xy[m], spacing)
    dirs = np.asarray(directions, dtype=np.float64)
    C = np.clip(dirs @ dirs.T, -1.0, 1.0)
    Dm = (1.0 - C) if signed else (1.0 - np.abs(C))
    Dm = np.clip((Dm + Dm.T) / 2.0, 0.0, 2.0)
    np.fill_diagonal(Dm, 0.0)
    Aa = _mds2(Dm)
    gap = SPREAD_GAP * float(np.median(R))
    dA = np.sqrt(((Aa[:, None, :] - Aa[None, :, :]) ** 2).sum(-1))
    np.fill_diagonal(dA, np.inf)
    nn = np.argmin(dA, axis=1)                             # ties: the smaller group number
    dnn = dA[np.arange(G), nn]
    ok = np.isfinite(dnn) & (dnn > 1e-9)
    s = float(np.median((R + R[nn] + gap)[ok] / dnn[ok])) if ok.any() else 1.0
    P = _pack(Aa * s, R, gap, SPREAD_FILL)
    out[grouped] = P[unit[grouped]] + off[grouped]
    free = ~grouped
    vecs = None if sim is None else np.asarray(sim, dtype=np.float64)
    if free.any():
        gi, fi = np.flatnonzero(grouped), np.flatnonzero(free)
        kk = int(min(SPREAD_NEAR, gi.size))
        _, j = _near(xy[gi], xy[fi], kk)                   # (distance, node) order
        anchor = j[:, 0]
        if vecs is not None and kk > 1:
            sv = np.einsum("fk,fjk->fj", vecs[fi], vecs[gi][j])
            sv = np.clip(sv, 0.0, None) if signed else np.abs(sv)
            tj = unit[gi][j]
            score = (sv[:, :, None] * (tj[:, :, None] == tj[:, None, :])).sum(axis=1)
            best = np.empty(fi.size, dtype=np.int64)
            for r in range(fi.size):                       # the largest score; ties: the smaller group number
                mx = score[r].max()
                best[r] = tj[r][score[r] == mx].min()
            anchor = j[np.arange(fi.size), np.argmax(tj == best[:, None], axis=1)]
        out[fi] = xy[fi] + (out[gi][anchor] - xy[gi][anchor])
    st = {"groups": float(G), "mixing_tsne": _mixing(xy, unit), "mixing_spread": _mixing(out, unit),
          "free_nodes": float(free.sum()), "free_sim_tsne": _free_sim(xy, unit, vecs, signed),
          "free_sim_spread": _free_sim(out, unit, vecs, signed)}
    return out.astype(np.float32), st


# ----------------------------------------------------------------------------- module values (4.4.8)
def _accumulate(X3, X2, cols, arm, D, L, bpr):
    """Sums and finite counts per arm (1, -1) of X3[cols] (tokens x D x L) and X2[:, cols] (D x tokens), float64,
    added per block of GENE_BLOCK member cols in col order (the read size bpr does not change a value)."""
    acc = {a: [np.zeros((D, L)), np.zeros((D, L), np.int64), np.zeros(D), np.zeros(D, np.int64)] for a in (1, -1)}
    step = GENE_BLOCK * max(1, int(bpr))
    for r0 in range(0, cols.size, step):
        ch = cols[r0:r0 + step]
        X = np.asarray(X3[ch], dtype=np.float32)
        P = np.asarray(X2[:, ch], dtype=np.float32)
        for s0 in range(0, ch.size, GENE_BLOCK):
            s1 = min(ch.size, s0 + GENE_BLOCK)
            a = arm[r0 + s0:r0 + s1]
            for sgn in (1, -1):
                sel = np.flatnonzero(a == sgn)
                if not sel.size:
                    continue
                x = X[s0:s1][sel].astype(np.float64)
                fin = np.isfinite(x)
                acc[sgn][0] += np.where(fin, x, 0.0).sum(axis=0)
                acc[sgn][1] += fin.sum(axis=0)
                p = P[:, s0:s1][:, sel].astype(np.float64)
                pf = np.isfinite(p)
                acc[sgn][2] += np.where(pf, p, 0.0).sum(axis=1)
                acc[sgn][3] += pf.sum(axis=1)
    return acc


def module_arrays(out, members, arm_rows, D, L, bpr, nonfinite):
    """Phase M (4.4.8): per module (members[m], arm_rows[m]) the line z, its unscaled twin and the float16 legacy copy
    written row by row into graph/module_line_z.npy, module_line_z_unscaled.npy and module_scores.npy; returns the
    pooled z, its unscaled twin and the line spread (nm x D, nm x D, nm x L); nonfinite counts are added to
    `nonfinite`. Resident memory: one module's input pages and one output row, whatever the number of modules."""
    nm = len(members)
    pooled = np.full((nm, D), np.nan, np.float32)
    pooled_u = np.full((nm, D), np.nan, np.float32)
    spread = np.full((nm, L), np.nan, np.float32)
    # the input maps are opened per module and closed after it (1.5): the pages a module touched leave the process;
    # the three output arrays are BlockWriters (each row mapped, written, flushed and closed), so the written rows do
    # not stay resident (an open map keeps nm x D x L x 10 bytes: 0.57 GB per 1,000 modules at the real D x L)
    with common.open_array(out, f"{GR}/module_line_z.npy", (nm, D, L), np.float32, blocks=True) as A, \
            common.open_array(out, f"{GR}/module_line_z_unscaled.npy", (nm, D, L), np.float32, blocks=True) as Au, \
            common.open_array(out, f"{GR}/module_scores.npy", (nm, D, L), np.float16, blocks=True) as S16:
        for m in range(nm):
            T, a = members[m], arm_rows[m]
            armc = a["arm_code"].astype(np.int64)
            maps = {}
            try:
                for key in ("ddl_z", "ddl_z_unscaled", "dd_z", "dd_z_unscaled"):
                    maps[key] = np.load(_path(out, key), mmap_mode="r")
                acc = _accumulate(maps["ddl_z"], maps["dd_z"], T, armc, D, L, bpr)
                lz, pz = module_values(acc, a["arms_opposite"])
                acc = _accumulate(maps["ddl_z_unscaled"], maps["dd_z_unscaled"], T, armc, D, L, bpr)
                lzu, pzu = module_values(acc, a["arms_opposite"])
            finally:
                for key in list(maps):
                    common.close_memmap(maps[key])
                maps.clear()
            A[m], Au[m], S16[m] = lz, lzu, lz.astype(np.float16)
            pooled[m], pooled_u[m] = pz, pzu
            spread[m] = _spread_row(lz, pz)
            for rel_, v in (("module_line_z.npy", lz), ("module_line_z_unscaled.npy", lzu)):
                _nonfinite(nonfinite, f"{GR}/{rel_}", "value", v)
    return pooled, pooled_u, spread


def _arm_mean(s, c):
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(c > 0, s / np.maximum(c, 1), np.nan)


def module_values(acc, opposite):
    """(line z D x L, pooled z D) of one module from the arm sums (4.4.8)."""
    lz = _arm_mean(acc[1][0], acc[1][1])
    pz = _arm_mean(acc[1][2], acc[1][3])
    if opposite:
        lz = lz - _arm_mean(acc[-1][0], acc[-1][1])
        pz = pz - _arm_mean(acc[-1][2], acc[-1][3])
    return lz.astype(np.float32), pz.astype(np.float32)


def _spread_row(lz, pz):
    """module_line_spread of one module: over the N_SPREAD_DD drug-doses with the largest abs pooled z (finite; ties
    by dd), the mean of abs line z per line (NaN excluded; NaN when none)."""
    D, L = lz.shape
    idx, _t, _n = keys.top_k(np.abs(pz.astype(np.float64)), N_SPREAD_DD, np.arange(D), descending=True)
    idx = idx[np.isfinite(pz[idx])]
    if not idx.size:
        return np.full(L, np.nan, np.float32)
    v = np.abs(lz[idx].astype(np.float64))
    fin = np.isfinite(v)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where(fin.sum(axis=0) > 0, np.where(fin, v, 0.0).sum(axis=0) / np.maximum(fin.sum(axis=0), 1), np.nan)
    return r.astype(np.float32)


def _top_dd(pz, descending):
    D = pz.size
    idx, tied, n = keys.top_k(pz.astype(np.float64), N_MOD_DRUGS, np.arange(D), descending=descending)
    idx = idx[np.isfinite(pz[idx])]
    return idx.astype(np.int32), int(tied), int(n)


# ----------------------------------------------------------------------------- covariates (4.4.9)
def _pearson(a, b):
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    if a.size < 3:
        return float("nan")
    x, y = a - a.mean(), b - b.mean()
    d = np.sqrt((x @ x) * (y @ y))
    return float(x @ y / d) if d > 0 else float("nan")


def module_covariates(pooled, cov) -> dict:
    """Per module and covariate (COVARIATES order): Pearson r, Spearman rho and n_dd over the drug-doses with a
    finite covariate and a finite module_pooled_z; the permutation null per covariate (4.4.9). pooled: nm x D;
    cov: D x 4."""
    from scipy.stats import rankdata
    pooled = np.asarray(pooled, dtype=np.float64)
    cov = np.asarray(cov, dtype=np.float64)
    nm = pooled.shape[0]
    nc = cov.shape[1]
    r = np.full((nm, nc), np.nan)
    rho = np.full((nm, nc), np.nan)
    n_dd = np.zeros((nm, nc), dtype=np.int64)
    null, n_cov = [], []
    for c in range(nc):
        x = cov[:, c]
        fx = np.isfinite(x)
        n_cov.append(int(fx.sum()))
        for m in range(nm):
            sel = fx & np.isfinite(pooled[m])
            n_dd[m, c] = int(sel.sum())
            if sel.sum() >= 3:
                r[m, c] = _pearson(pooled[m, sel], x[sel])
                rho[m, c] = _pearson(rankdata(pooled[m, sel]), rankdata(x[sel]))
        sc = np.flatnonzero(fx)
        if nm and sc.size >= 3 and COV_PERM:
            Z = pooled[:, sc]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                Z = Z - np.nanmean(Z, axis=1, keepdims=True)
            Z = np.nan_to_num(Z, nan=0.0)
            zn = np.sqrt((Z ** 2).sum(axis=1))
            xs = x[sc] - x[sc].mean()
            xn = float(np.sqrt(xs @ xs))
            rng = np.random.default_rng(keys.label_free_seed("graph.covariates", int(sc.size), COV_PERM, c))
            mx = np.empty(COV_PERM)
            for t in range(COV_PERM):
                xp = rng.permutation(xs)
                mx[t] = float(np.max(np.abs(Z @ xp) / np.maximum(zn * xn, 1e-12)))
            null.append(float(np.quantile(mx, COV_NULL_Q)))
        else:
            null.append(None)
    return {"r": r.astype(np.float32), "rho": rho.astype(np.float32), "n_dd": n_dd, "null_max_r": null,
            "n_dd_covariate": n_cov}


# ----------------------------------------------------------------------------- partner preservation (4.4.11)
def _neighbour_sets(P, kk):
    """Per node the other nodes within the kk-th smallest distance (self removed by index; every node at the kk-th
    distance included); returns (node, neighbour) arrays, the cut distance per node and the distance per pair."""
    from scipy.spatial import cKDTree
    n = P.shape[0]
    tree = cKDTree(P)
    kq = min(n, kk + 1 + 8)
    while True:
        d, j = tree.query(P, k=kq)
        d, j = d.reshape(n, -1), j.reshape(n, -1)
        selfm = j == np.arange(n)[:, None]
        has_self = selfm.any(axis=1)
        drop = np.where(has_self, np.argmax(selfm, axis=1), kq - 1)
        keep = np.ones_like(j, dtype=bool)
        keep[np.arange(n), drop] = False
        d2, j2 = d[keep].reshape(n, -1), j[keep].reshape(n, -1)
        cut = d2[:, kk - 1]
        if kq >= n or np.all(d2[:, -1] > cut):
            break
        kq = min(n, kq * 2)
    m = d2 <= cut[:, None]
    rows = np.repeat(np.arange(n), m.sum(axis=1))
    return rows, j2[m], cut, d2[m]


def partner_preservation(rows, xy, node_of) -> dict:
    """Per layout: the share of relations rows with rank <= PRESERVE_TOP (two tokens with different nodes) whose
    partner's node is among the token's node's kk = min(PRESERVE_K, n_nodes - 1) nearest other nodes (ties at the
    cut included); chance = kk / (n_nodes - 1). xy: {layout: nodes x 2}; node_of: node index per token (-1 none)."""
    node_of = np.asarray(node_of, dtype=np.int64)
    r = rows[rows["rank"] <= PRESERVE_TOP]
    a = node_of[r["col_a"].to_numpy(np.int64)]
    b = node_of[r["col_b"].to_numpy(np.int64)]
    valid = (a >= 0) & (b >= 0)
    same = valid & (a == b)
    use = valid & (a != b)
    a, b = a[use], b[use]
    res = {}
    for name, P in xy.items():
        P = np.asarray(P, dtype=np.float64)
        n = P.shape[0]
        kk = int(min(PRESERVE_K, n - 1))
        out = {"share": None, "chance": (kk / (n - 1)) if n > 1 else None, "rows": float(a.size),
               "rows_same_node": float(same.sum()), "rows_tied_at_cut": 0.0}
        if kk >= 1 and a.size and np.all(np.isfinite(P)):
            nr, nj, cut, dd = _neighbour_sets(P, kk)
            key = nr * n + nj
            o = np.argsort(key, kind="stable")
            key, dd = key[o], dd[o]
            q = a * n + b
            pos = np.minimum(np.searchsorted(key, q), key.size - 1)
            hit = key[pos] == q
            size = np.bincount(nr, minlength=n)
            tied = hit & (size[a] > kk) & (dd[pos] == cut[a])
            out["share"] = float(hit.mean())
            out["rows_tied_at_cut"] = float(tied.sum())
        res[name] = out
    return res


def write_gmt(path, sets) -> None:
    """graph/modules.gmt: one line per (name, description, symbols) with symbols; LF; atomic."""
    text = "".join("\t".join([nm, desc] + list(g)) + "\n" for nm, desc, g in sets if len(g))
    tl.write_text_atomic(path, text)


# ----------------------------------------------------------------------------- flag pass (4.4.10)
def _flag_present(out, fid):
    return os.path.exists(os.path.join(out, *flags.flag_folder(fid).split("/"), f"{fid}.npy"))


def flag_modules(out: str, values: dict) -> dict:
    """FLAG_FUNCTION of module_covariate_abs_r_ge (30-space 5): computed from r and rho (module x covariate), written
    with flags.write after every numeric file of the stage. values: r, rho, n_dd (nm x 4)."""
    r = np.asarray(values["r"], dtype=np.float64)
    rho = np.asarray(values["rho"], dtype=np.float64)
    thr = flags.threshold(MODULE_FLAG, "min_abs_r")
    with np.errstate(invalid="ignore"):
        computed = np.minimum(np.abs(r), np.abs(rho)) >= thr
    computed &= np.isfinite(r) & np.isfinite(rho)
    final = flags.write(out, MODULE_FLAG, computed,
                        fields={"r": r.astype(np.float32), "rho": rho.astype(np.float32),
                                "n_dd": np.asarray(values["n_dd"]).astype(np.int32),
                                "covariate_index": np.broadcast_to(np.arange(r.shape[1], dtype=np.int8),
                                                                   r.shape).copy()})
    return {"module_mask": np.asarray(final, dtype=bool)}


def _flag_units(out, fv, top_up, top_down, G):
    """The flag-role units of nodes.parquet and modules.parquet (4.4.10): flag_ids of tokens (embed gene flags and
    core's no_reads_in_source) and of modules (the module flag set at any covariate), top_dd_*_n_flagged (effects and
    tables dd flags), n_covariates_flagged; the tallies."""
    gene_masks = {}
    for fid in flags.ids(stage="embed", level=("gene",)) + ["no_reads_in_source"]:
        if _flag_present(out, fid):
            gene_masks[fid] = np.asarray(flags.read_mask(out, fid), dtype=bool).reshape(-1)
    node_ids = flags.ids_column(gene_masks) if gene_masks else np.full(G, "", dtype=object)
    dd_any = None
    for st in DD_FLAG_STAGES:
        for fid in flags.ids(stage=st, level=("dd",)):
            if _flag_present(out, fid):
                m = np.asarray(flags.read_mask(out, fid), dtype=bool).reshape(-1)
                dd_any = m if dd_any is None else (dd_any | m)
    mm = fv["module_mask"]
    nm = mm.shape[0]
    any_cov = mm.any(axis=1) if nm else np.zeros(0, dtype=bool)
    mod_ids = flags.ids_column({MODULE_FLAG: any_cov}) if nm else np.zeros(0, dtype=object)

    def n_fl(lists):
        if dd_any is None:
            return np.zeros(len(lists), dtype=np.int32)
        return np.array([int(dd_any[np.asarray(x, dtype=np.int64)].sum()) for x in lists], dtype=np.int32)
    return {"node_flag_ids": node_ids, "module_flag_ids": mod_ids,
            "n_covariates_flagged": mm.sum(axis=1).astype(np.int8) if nm else np.zeros(0, np.int8),
            "top_dd_up_n_flagged": n_fl(top_up), "top_dd_down_n_flagged": n_fl(top_down),
            "tallies": {MODULE_FLAG: {"n_set": int(mm.sum()), "n_positions": int(mm.size),
                                      "n_modules_set": int(any_cov.sum())}}}


# ----------------------------------------------------------------------------- the stage (4.4)
def _remove_previous(out):
    root = os.path.join(out, GR)
    if not os.path.isdir(root):
        return
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            common.remove_file(os.path.join(dirpath, f))


def _nonfinite(rec, rel, unit, v):
    v = np.asarray(v)
    if v.dtype.kind != "f":
        return
    cur = rec.setdefault(rel, {}).setdefault(unit, {"nan": 0, "posinf": 0, "neginf": 0})
    cur["nan"] += int(np.isnan(v).sum())
    cur["posinf"] += int(np.isposinf(v).sum())
    cur["neginf"] += int(np.isneginf(v).sum())


def _load_unit(out):
    m = np.load(_require(out, "unit"), mmap_mode="r")
    try:
        return np.array(m)
    finally:
        common.close_memmap(m)
        del m


def _covariates(out, D):
    df = pd.read_parquet(_require(out, "covariates"))
    if "dd" in df:
        df = df.sort_values("dd", kind="stable").reset_index(drop=True)
    if len(df) != D:
        raise SystemExit(f"graph: {INPUTS['covariates']} has {len(df)} rows, the drug-dose keys {D}")
    miss = [c for _k, c in COVARIATES if c not in df]
    if miss:
        raise SystemExit(f"graph: {INPUTS['covariates']} has no column " + ", ".join(miss))
    return np.column_stack([pd.to_numeric(df[c], errors="coerce").to_numpy(np.float64) for _k, c in COVARIATES])


def _cell_names(out, L):
    kl = pd.read_parquet(_require(out, "keys_lines")).sort_values("line").reset_index(drop=True)
    names = kl["cell_line_id"].astype(str).to_numpy(dtype=object) if "cell_line_id" in kl else \
        np.array([str(i) for i in range(L)], dtype=object)
    p = os.path.join(out, *LINE_LABELS.split("/"))
    if os.path.exists(p):
        tl_ = pd.read_parquet(p)
        if "cell_name" in tl_ and "line" in tl_ and len(tl_) == L:
            tl_ = tl_.sort_values("line").reset_index(drop=True)
            cn = tl_["cell_name"]
            names = np.where(cn.notna() & (cn.astype(str) != ""), cn.astype(str), names).astype(object)
    return names


def run_stage(out, opts) -> dict:
    """The graph stage (4.4): nodes, edges, communities, arms, maps, module values and covariates; the flag pass;
    then the tables with flag columns. Returns the stamp info."""
    t0 = time.time()
    _remove_previous(out)
    os.makedirs(os.path.join(out, GR), exist_ok=True)
    for k in INPUTS:
        _require(out, k)
    U = _load_unit(out)
    G, k = U.shape
    kg = pd.read_parquet(_path(out, "keys_genes"), columns=["col", "symbol", "gene_key_tie_group"]).sort_values("col")
    kd = pd.read_parquet(_path(out, "keys_dds"), columns=["dd", "drug", "dose"]).sort_values("dd")
    D = len(kd)
    L = len(pd.read_parquet(_path(out, "keys_lines"), columns=["line"]))
    rep = keys.tie_first(kg["gene_key_tie_group"].to_numpy()).astype(np.int64)
    sym = kg["symbol"].fillna("").astype(str).to_numpy(dtype=object)
    pop = Pop(U, rep)
    nodes, n_nodes = pop.R, pop.n_r
    node_of = pop.ridx                                    # token -> node index (-1 outside V)
    Un, w = pop.U, pop.w
    log(f"graph: {G:,} tokens, {pop.n_v:,} with a vector, {n_nodes:,} nodes")
    rel = pd.read_parquet(_path(out, "relations"), columns=["col_a", "col_b", "rank", "cos", "abs_cos",
                                                             "half_rule_code"])
    edges = select_edges(rel, rep)
    stats = {}
    comm_n, depth = communities(nodes, edges, Un, w, stats)
    nc = depth.size
    tok_c = np.bincount(comm_n, weights=w, minlength=nc + 1).astype(np.int64)[1:] if n_nodes else np.zeros(0, int)
    nod_c = np.bincount(comm_n, minlength=nc + 1)[1:] if n_nodes else np.zeros(0, int)
    mod_c = np.where(tok_c >= MIN_MODULE, np.arange(1, nc + 1), 0)
    nm = int((mod_c > 0).sum())
    has = node_of >= 0
    comm_t = np.zeros(G, dtype=np.int64)
    comm_t[has] = comm_n[node_of[has]]
    mod_t = np.where(comm_t > 0, mod_c[np.maximum(comm_t - 1, 0)], 0)
    mod_n = np.where(comm_n > 0, mod_c[np.maximum(comm_n - 1, 0)], 0)
    # arms per module
    side_t = np.zeros(G, np.int8)
    arm_t = np.zeros(G, np.int8)
    proj_t = np.full(G, np.nan, np.float32)
    order_t = np.zeros(G, np.int32)
    vt0 = np.zeros((nm, k))
    arm_rows, members = [], []
    for m in range(1, nm + 1):
        T = np.flatnonzero(mod_t == m)
        a = arms(U[T], T)
        side_t[T], arm_t[T], proj_t[T], order_t[T] = a["side_code"], a["arm_code"], a["p"], a["member_order"]
        vt0[m - 1] = a["vt0"]
        arm_rows.append(a)
        members.append(T)
    log(f"graph: {len(edges):,} edges, {nc:,} communities, {nm:,} modules ({stats.get('modules_split', 0)} split)")
    # maps
    facts = {}
    init = _tsne_init(Un) if n_nodes else np.zeros((0, 2), np.float32)
    r_, c_, d_ = _knn(Un, signed=False)
    xy = _tsne(n_nodes, r_, c_, d_, init, 0, facts)
    r_, c_, d_ = _knn(Un, signed=True)
    xys = _tsne(n_nodes, r_, c_, d_, init, 1, facts)
    del r_, c_, d_
    arm_n = np.zeros(n_nodes, dtype=np.int64)
    arm_n[node_of[pop.R]] = arm_t[pop.R]
    g_nodal = np.where(mod_n > 0, mod_n - 1, -1)
    key_s = np.where(mod_n > 0, 2 * mod_n + (arm_n == -1), -1)
    skeys = np.unique(key_s[key_s >= 0])
    g_signed = np.where(key_s >= 0, np.searchsorted(skeys, key_s), -1)
    sdir = np.zeros((skeys.size, k))
    for t, kv in enumerate(skeys):
        mtok = np.flatnonzero((mod_t == kv // 2) & (arm_t == (-1 if kv % 2 else 1)))
        v = U[mtok].astype(np.float64).mean(axis=0)
        sdir[t] = v / max(float(np.linalg.norm(v)), 1e-12)
    xym, st_n = spread_layout(xy, g_nodal, vt0, Un, signed=False)
    xysm, st_s = spread_layout(xys, g_signed, sdir, Un, signed=True)
    log(f"graph: maps laid out ({(time.time() - t0) / 60:.1f} min)")
    # partner preservation is the last reader of the relations rows: computed here, the rows are freed before the
    # module values (phase M holds no relations row)
    pres = partner_preservation(rel[["col_a", "col_b", "rank"]], {f"{a_},{b_}": np.column_stack([v1, v2]) for
                                                                   (a_, b_), (v1, v2) in
                                                                   zip(LAYOUTS, ((xy[:, 0], xy[:, 1]),
                                                                                 (xys[:, 0], xys[:, 1]),
                                                                                 (xym[:, 0], xym[:, 1]),
                                                                                 (xysm[:, 0], xysm[:, 1])))},
                                node_of)
    del rel
    gc.collect()
    pa.default_memory_pool().release_unused()     # the parquet read's pool pages (0.4 GB at 6.3 M rows)
    deg_n = np.bincount(np.r_[node_of[edges["col_a"].to_numpy(np.int64)], node_of[edges["col_b"].to_numpy(np.int64)]],
                        minlength=n_nodes) if len(edges) else np.zeros(n_nodes, np.int64)
    # module values
    mem_gb = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())
    dims = common.Dims(G=G, N=0, L=L, D=D, DR=0, P=0, NP=0, VP=0, K=k)
    bpr = common.chunk_size(mem_gb, GENE_BLOCK * D * L * 4 * 2, max(1, -(-G // GENE_BLOCK)),
                            fixed_gb=sum(_holds("M", dims, opts).values()) + common.INTERPRETER_GB)
    need_bytes = nm * D * L * (4 * 2 + 2) + nm * D * 4 * 2 + nm * L * 4
    free = common.free_disk_bytes(os.path.join(out, GR))
    if need_bytes > free:
        raise SystemExit(f"graph: the module arrays need {need_bytes:,} bytes; {free:,} bytes are free")
    nonfinite = {}
    pooled, pooled_u, spread = module_arrays(out, members, arm_rows, D, L, bpr, nonfinite)
    common.write_array(pooled, out, f"{GR}/module_pooled_z.npy")
    common.write_array(pooled_u, out, f"{GR}/module_pooled_z_unscaled.npy")
    common.write_array(spread, out, f"{GR}/module_line_spread.npy")
    for rel_, v in (("module_pooled_z.npy", pooled), ("module_pooled_z_unscaled.npy", pooled_u),
                    ("module_line_spread.npy", spread)):
        _nonfinite(nonfinite, f"{GR}/{rel_}", "value", v)
    cov = module_covariates(pooled, _covariates(out, D))
    tops = [(_top_dd(pooled[m], True), _top_dd(pooled[m], False)) for m in range(nm)]
    # edges and communities (no flag column)
    common.write_table(edges, out, f"{GR}/edges.parquet")
    comm_df = pd.DataFrame({"community": np.arange(1, nc + 1, dtype=np.int32), "n_tokens": tok_c.astype(np.int32),
                            "n_nodes": nod_c.astype(np.int32),
                            "smallest_col": np.array([int(nodes[np.flatnonzero(comm_n == c)[0]])
                                                      for c in range(1, nc + 1)], dtype=np.int32),
                            "depth": depth.astype(np.int8), "module": mod_c.astype(np.int32)})
    common.write_table(comm_df, out, f"{GR}/communities.parquet")
    # flag pass
    fv = flag_modules(out, {"r": cov["r"], "rho": cov["rho"], "n_dd": cov["n_dd"]})
    fu = _flag_units(out, fv, [t[0][0] for t in tops], [t[1][0] for t in tops], G)
    # nodes
    def tok(v, fill):
        o = np.full(G, fill, dtype=np.asarray(v).dtype if np.asarray(v).dtype.kind != "f" else np.float32)
        o[has] = np.asarray(v)[node_of[has]]
        return o
    X = {nmn: tok(c.astype(np.float32), np.nan) for nmn, c in (("x", xy[:, 0]), ("y", xy[:, 1]), ("xs", xys[:, 0]),
                                                                ("ys", xys[:, 1]), ("xm", xym[:, 0]),
                                                                ("ym", xym[:, 1]), ("xsm", xysm[:, 0]),
                                                                ("ysm", xysm[:, 1]))}
    node_col = np.where(has, nodes[np.maximum(node_of, 0)], -1).astype(np.int32)
    nd = pd.DataFrame({"col": np.arange(G, dtype=np.int32), "node_col": node_col,
                       "community": comm_t.astype(np.int32), "module": mod_t.astype(np.int32),
                       "side_code": side_t, "arm_code": arm_t, "axis_proj": proj_t, "member_order": order_t,
                       **X, "degree": tok(deg_n.astype(np.int32), 0).astype(np.int32),
                       "flag_ids": fu["node_flag_ids"], "symbol": sym,
                       "arm": np.where(arm_t == 1, "+", np.where(arm_t == -1, "-", "")).astype(object)})
    for c in ("axis_proj", "x", "y", "xs", "ys", "xm", "ym", "xsm", "ysm"):
        _nonfinite(nonfinite, f"{GR}/nodes.parquet", c, nd[c].to_numpy())
    common.write_table(nd, out, f"{GR}/nodes.parquet")
    # modules
    dlabel = (kd["drug"].astype(str) + " " + kd["dose"].astype(str) + " µM").to_numpy(dtype=object)
    cells = _cell_names(out, L)
    mrows = []
    gmt = []
    for m in range(1, nm + 1):
        T, a = members[m - 1], arm_rows[m - 1]
        (up, up_t, n_up), (dn, dn_t, _n) = tops[m - 1]
        pz = pooled[m - 1]
        lines_idx, _t, _n = keys.top_k(spread[m - 1].astype(np.float64), LEGACY_RESPONSIVE_LINES, np.arange(L))
        lines_idx = lines_idx[np.isfinite(spread[m - 1][lines_idx])]
        row = {"module": m, "n_genes": T.size, "n_nodes": int(np.unique(node_of[T]).size),
               "n_plus": a["n_plus"], "n_minus": a["n_minus"]}
        for c in ("x", "y", "xs", "ys"):
            v = X[c][T].astype(np.float64)
            row[c] = float(np.mean(v)) if np.all(np.isfinite(v)) else float("nan")
        row.update({"mean_cos_within_plus": a["mean_cos_within_plus"],
                    "mean_cos_within_minus": a["mean_cos_within_minus"],
                    "mean_cos_between_arms": a["mean_cos_between_arms"], "arms_opposite": a["arms_opposite"],
                    "top_dd_up": up, "top_dd_down": dn, "top_dd_up_z": pz[up].astype(np.float32),
                    "top_dd_down_z": pz[dn].astype(np.float32), "n_dd_with_value": int(np.isfinite(pz).sum()),
                    "top_dd_up_n_tied_beyond": up_t, "top_dd_down_n_tied_beyond": dn_t})
        for ci, (ck, _c) in enumerate(COVARIATES):
            row[f"cov_{ck}_r"] = cov["r"][m - 1, ci]
            row[f"cov_{ck}_rho"] = cov["rho"][m - 1, ci]
            row[f"cov_{ck}_n_dd"] = int(cov["n_dd"][m - 1, ci])
        row.update({"top_dd_up_n_flagged": int(fu["top_dd_up_n_flagged"][m - 1]),
                    "top_dd_down_n_flagged": int(fu["top_dd_down_n_flagged"][m - 1]),
                    "flag_ids": fu["module_flag_ids"][m - 1],
                    "n_covariates_flagged": int(fu["n_covariates_flagged"][m - 1])})
        arm_lists = {}
        for sgn in (1, -1):
            idx = np.flatnonzero(a["arm_code"] == sgn)
            idx = idx[np.argsort(a["member_order"][idx], kind="stable")]
            arm_lists[sgn] = T[idx]
        row["top_plus"] = "; ".join(sym[arm_lists[1][:LEGACY_TOP_MEMBERS]])
        row["top_minus"] = "; ".join(sym[arm_lists[-1][:LEGACY_TOP_MEMBERS]])
        row["drugs_up"] = "; ".join(f"{dlabel[i]} ({pz[i]:+.1f})" for i in up)
        row["drugs_down"] = "; ".join(f"{dlabel[i]} ({pz[i]:+.1f})" for i in dn)
        row["responsive_lines"] = "; ".join(str(cells[i]) for i in lines_idx)
        mrows.append(row)
        for sgn, word in ((1, "+"), (-1, "-")):
            mem = arm_lists[sgn]
            if mem.size:
                gmt.append((f"module {m} {word}", f"graph module {m}, arm {word}: {mem.size} tokens ordered by abs "
                            "axis_proj", [str(x) for x in sym[mem]]))
    md = _modules_frame(mrows)
    common.write_table(md, out, f"{GR}/modules.parquet")
    write_gmt(os.path.join(out, GR, "modules.gmt"), gmt)
    info = {"dims": {"G": G, "D": D, "L": L, "K": int(k), "NM": nm}}
    info.update(common.stage_records("graph"))
    info["counts"] = {"n_tokens": G, "n_tokens_with_node": int(has.sum()), "n_nodes": int(n_nodes),
                      "n_communities": int(nc), "n_modules": nm, "n_tokens_in_modules": int((mod_t > 0).sum()),
                      "modules_split": int(stats.get("modules_split", 0)), "edges": int(len(edges)),
                      "edges_tied_at_cut": int(edges.attrs.get("edges_tied_at_cut", 0))}
    info["spread"] = {"nodal": st_n, "signed": st_s}
    info["covariate_null_max_r"] = {ck: cov["null_max_r"][i] for i, (ck, _c) in enumerate(COVARIATES)}
    info["covariates"] = {ck: {"n_dd": int(cov["n_dd_covariate"][i])} for i, (ck, _c) in enumerate(COVARIATES)}
    info["partner_preservation"] = pres
    info["gmt"] = {"sets": len(gmt)}
    info["flag_tallies"] = fu["tallies"]
    info["nonfinite"] = nonfinite
    from .embed import _library
    info["library"] = _library()
    info["blocks_per_read"] = {"M": int(bpr)}
    info["tsne_argument"] = facts.get("tsne_argument", "")
    info["tsne_method"] = facts.get("tsne_method", "")
    info["minutes"] = round((time.time() - t0) / 60.0, 3)
    info["peak_rss_mb"] = common.peak_rss_mb()
    common.write_json(info, os.path.join(out, GR, "info.json"))
    tl.write_text_atomic(os.path.join(out, GR, "README.md"), schema.readme("graph"))
    log(f"graph: {nm} modules, {int((mod_t > 0).sum()):,} tokens in modules; partner preservation " +
        ", ".join(f"{k_} {v['share']}" for k_, v in pres.items()))
    return {"dims": info["dims"], "rows": {"nodes": G, "edges": int(len(edges)), "modules": nm}}


def _modules_frame(rows):
    from .schema_parts.space import GR_MODULES
    cols = [c.name for c in GR_MODULES]
    if not rows:
        return pd.DataFrame({c.name: pd.Series([], dtype=schema.pandas_dtype(c.dtype)) for c in GR_MODULES})
    df = pd.DataFrame(rows)[cols]
    for c in GR_MODULES:
        if c.dtype in schema.NUMERIC_DTYPES:
            df[c.name] = df[c.name].astype(c.dtype)
    return df


# ----------------------------------------------------------------------------- need (4.6)
def _holds(phase, dims, opts):
    G, D, L = int(dims.G), int(dims.D), int(dims.L)
    k = int(getattr(dims, "K", 64) or 64)
    rows = G * TOP_ROWS
    gb = 1e-9
    h = {"runtime": RUNTIME_GB}
    if phase == "E":
        h.update({"relations_rows": rows * REL_ROW_BYTES_READ * gb, "u": G * k * 4 * gb})
    elif phase == "L":
        h.update({"graph": (G * K_EDGES * NX_BYTES_PER_EDGE + G * NX_BYTES_PER_NODE) * gb, "u": G * k * 4 * gb,
                  "preservation_rows": G * PRESERVE_TOP * 8 * gb, "relations_rows": rows * REL_ROW_BYTES_HELD * gb})
    elif phase == "T":
        h.update({"tsne": G * TSNE_BYTES_PER_NODE * gb, "knn": G * K_LAYOUT * 20 * gb, "u": G * k * 4 * gb,
                  "relations_rows": rows * REL_ROW_BYTES_HELD * gb})
    else:
        # the mapped input pages of one module (closed after it): MAX_MODULE member rows of the two G x D x L maps;
        # one output row of the three BlockWriters; the relations rows are freed before phase M (partner preservation
        # is computed after the layouts) and the arrow pool released: REL_ROW_BYTES_LEFT per row stay
        h.update({"accumulators": 4 * D * L * 8 * 2 * gb, "member_block": GENE_BLOCK * D * L * 4 * 2 * gb,
                  "output_row": D * L * 10 * gb, "relations_rows_left": rows * REL_ROW_BYTES_LEFT * gb,
                  "module_pages": MAX_MODULE * (D * L + D) * 4 * 2 * gb})
    return h


TOP_ROWS = 100      # relations rows per token at the default --relations-top (relations.TOP)


def _disk(dims, nm):
    G, D, L = int(dims.G), int(dims.D), int(dims.L)
    return {f"{GR}/module_line_z.npy": nm * D * L * 4, f"{GR}/module_line_z_unscaled.npy": nm * D * L * 4,
            f"{GR}/module_scores.npy": nm * D * L * 2, f"{GR}/module_pooled_z.npy": nm * D * 4,
            f"{GR}/module_pooled_z_unscaled.npy": nm * D * 4, f"{GR}/module_line_spread.npy": nm * L * 4,
            f"{GR}/nodes.parquet": G * 78, f"{GR}/edges.parquet": G * K_EDGES * 11,
            f"{GR}/communities.parquet": nm * 26, f"{GR}/modules.parquet": nm * 2000,
            f"{GR}/modules.gmt": G * 12 + nm * 100, f"{GR}/info.json": 100_000, f"{GR}/README.md": 100_000}


def need(dims, opts) -> common.Need:
    holds = {ph: _holds(ph, dims, opts) for ph in ("E", "L", "T", "M")}
    peak = max(holds, key=lambda p: sum(holds[p].values()))
    disk = _disk(dims, NM_DESIGN)
    nm_max = int(dims.G) // MIN_MODULE
    bound = {k_: v for k_, v in _disk(dims, nm_max).items() if "module" in k_}
    bound[f"{GR}/communities.parquet"] = int(dims.G) * 26      # one row per community: at most one per node
    fl = tl.flag_disk_bytes("graph", dims)
    disk.update(fl)
    return common.Need(stage="graph", mem_holds=holds[peak], disk_bytes=disk, tmp_bytes={}, disk_bound=bound,
                       notes=[f"peak phase {peak}", f"module arrays at NM_DESIGN = {NM_DESIGN} modules (design "
                              f"estimate); bound at floor(G / MIN_MODULE) = {nm_max:,}"])
