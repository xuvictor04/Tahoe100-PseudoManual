"""Surface part of package space (contract 6.2; 30-space 11; 70-surfaces 1.2, 2.2-2.4): the converted readers of the
dossier sections G7-G10, P3, P6 and L7.

Each reader takes (out, key of the entity, list sizes n) and returns a `surfaces.Section` (or a list) built from the
converted space files only, every column required (R10): embed/genes.parquet, embed/drug_similarity.parquet (partition
dd), embed/line_response_vectors.npy and component_line_rank.npy, embed/gene_vectors.npy and component_gene_rank.npy,
relations/gene_relations.parquet (partition col_a), relations/fdr_curve.csv, graph/nodes.parquet, modules.parquet and
module_pooled_z.npy (+ _unscaled). Rows keep the declared order (one value, NaN last, then the key); shown lists are
capped with their k of N (R3); flags are shown by id (R5); labels come from the key tables (R7)."""
import numpy as np
import pandas as pd

from tahoemap import surfaces as S

CONTRACT = "2.0.0"

EMBED_GENES = "embed/genes.parquet"
SIMILARITY = "embed/drug_similarity.parquet"
LRV = "embed/line_response_vectors.npy"
CLR = "embed/component_line_rank.npy"
GV = "embed/gene_vectors.npy"
CGR = "embed/component_gene_rank.npy"
RELATIONS = "relations/gene_relations.parquet"
NODES = "graph/nodes.parquet"
MODULES = "graph/modules.parquet"
POOLED = "graph/module_pooled_z.npy"
POOLED_U = "graph/module_pooled_z_unscaled.npy"

_G7_EMBED = ("in_fit", "n_responsive_contexts", "n_finite_contexts", "n_sig_drugdoses", "n_sig_drugdoses_unscaled",
             "line_evidence", "vector_norm", "vector_norm_unscaled", "vector_norm_with_broad", "represented_fraction",
             "n_sig_dd_flagged", "n_sig_dd_unflagged", "flag_ids")
_G7_NODES = ("module", "side_code", "arm_code", "axis_proj", "member_order", "degree", "x", "y", "xs", "ys")
_G8_COLS = ("rank", "rank_tie_group", "col_b", "cos", "z_gene", "z_ba", "rank_ba", "mutual_rank", "specificity",
            "same_sign_halves", "fdr", "half_rule_code", "lines_shared", "lines_jaccard", "lineage_p", "of_n",
            "flag_ids")
_G9_MODULE = ("n_genes", "n_nodes", "n_plus", "n_minus", "mean_cos_within_plus", "mean_cos_within_minus",
              "mean_cos_between_arms", "arms_opposite", "n_dd_with_value", "flag_ids")
_P6_COLS = ("rank", "rank_tie_group", "other_dd", "cos_pooled", "cos_pooled_unscaled", "cos_pooled_all",
            "cos_pooled_all_unscaled", "cos_contexts", "cos_contexts_unscaled", "n_shared_sig", "n_shared_sig_unscaled",
            "of_n")


# ----------------------------------------------------------------------------- gene sections (70-surfaces 2.2)
def g7(out, col, n):
    """The token's row of embed/genes.parquet and of graph/nodes.parquet."""
    e = S._table(out, EMBED_GENES, need=("col",) + _G7_EMBED, key="col", key_vals=[col])
    g = S._table(out, NODES, need=("col",) + _G7_NODES, key="col", key_vals=[col])
    row = {"col": [int(col)]}
    for c in _G7_EMBED:
        row[c] = [e[c].iloc[0] if len(e) else np.nan]
    for c in _G7_NODES:
        row[c] = [g[c].iloc[0] if len(g) else np.nan]
    df = pd.DataFrame(row)
    nan_xy = [c for c in ("x", "y", "xs", "ys") if pd.isna(df[c].iloc[0])]
    note = f"Sources: {EMBED_GENES}; {NODES}; fit-set rule: {S._embed_params(out)}"
    if nan_xy:
        note += f"; {len(nan_xy)} of 4 coordinates NaN (the token has no node)"
    return S._one_row("Vector space", df, note=note, path=EMBED_GENES, level=("col",), out=out)


def g8(out, col, n):
    """The token's relations rows by rank (abs_cos descending, col_b). N = the rows of the token in the file (R3: the
    path holds all N rows); the note gives of_n (the other tokens with a vector) and relations_top, the stage option
    that sets how many of them are written."""
    t = S._table(out, RELATIONS, need=("col_a",) + _G8_COLS, key="col_a", key_vals=[col])
    t = t.sort_values(["rank", "col_b"], kind="stable").reset_index(drop=True)
    of_n = int(t["of_n"].iloc[0]) if len(t) else 0
    t = S._add_labels(t.rename(columns={"col_a": "col"}), "gene", "col_b", out, prefix="b_")
    shown, k, total = S.cap(np.arange(len(t)), S._nd(n, "partners"))
    rows = t.iloc[shown].reset_index(drop=True).drop(columns=["of_n"])
    info = S._info(out, "relations")
    top = (info.get("options") or {}).get("relations_top")
    note = (f"Rows stored per token: relations_top = {top}; N = {total} rows of col {col} of of_n = {of_n} other "
            f"tokens with a vector; the cos with every one of them is U_a . U_b of embed/gene_unit.npy "
            f"(--relations-top all stores every pair as rows, for small data: it holds n_v (n_v - 1) x 220 bytes of "
            f"memory); " + S._relations_null(out, info))
    sec = S.Section(title="Partners, by relations rank (abs_cos descending, col_b)", rows=rows, k=k, n_total=total,
                    path=RELATIONS, note=note, n_tied=0)
    S._pair_flag_column(sec, out, col, "col_b", ("col", "gene_b"))  # the gene-pair level, both orientations (vault--6)
    sec.rows = sec.rows.drop(columns=["col"])
    return sec


def _node_row(out, col):
    t = S._table(out, NODES, need=("col", "module", "arm_code"), key="col", key_vals=[col])
    if not len(t):
        return None, None
    return int(t["module"].iloc[0]), int(t["arm_code"].iloc[0])


def g9(out, col, n):
    """The module row of the token's module and the members of its arm by member_order."""
    m, arm = _node_row(out, col)
    if m is None:
        return S._absent("Module", "G9", f"{NODES} holds no row of this token")
    if m == 0:
        mm = S._recorded(S._info(out, "graph"), "MIN_MODULE", "parameters")
        return S._absent("Module M0", "G9", f"module 0 (no community of at least {mm} tokens)")
    mt = S._table(out, MODULES, need=("module",) + _G9_MODULE)
    secs = [S._one_row(f"Module M{m}", mt[mt["module"] == m], note=f"Row of {MODULES}", path=MODULES,
                       level=("module",), out=out)]
    nodes = S._table(out, NODES, need=("col", "module", "arm_code", "axis_proj", "member_order"))
    mem = nodes[(nodes["module"] == m) & (nodes["arm_code"] == arm)].reset_index(drop=True)
    order = np.lexsort((mem["col"].to_numpy(), mem["member_order"].to_numpy()))
    shown, k, total = S.cap(order, S._nd(n, "members"))
    rows = mem.iloc[shown][["col", "axis_proj", "member_order"]].reset_index(drop=True)
    rows = S._add_labels(rows, "gene", "col", out)
    secs.append(S.Section(title=f"Members of M{m} with arm_code = {arm}, by member_order", rows=rows, k=k,
                          n_total=total, path=NODES, note="N = n_plus or n_minus of the arm"))
    return secs


def _module_index(out, m):
    mt = S._table(out, MODULES, need=("module",))
    ids = mt["module"].astype(np.int64).tolist()
    return ids.index(m) if m in ids else None


def g10(out, col, n):
    """module_pooled_z of the token's module (and _unscaled): first n descending and ascending."""
    m, _arm = _node_row(out, col)
    if m is None or m == 0:
        return S._absent("Module pooled z", "G10", "no module of this token")
    S.check_inputs(out, POOLED, ())
    S.check_inputs(out, POOLED_U, ())
    r = _module_index(out, m)
    if r is None:
        return S._absent("Module pooled z", "G10", f"{MODULES} has no row of M{m}")
    vec = S.array_rows(out, POOLED, rows=r).astype(np.float64)
    un = S.array_rows(out, POOLED_U, rows=r)
    return S._pooled_z_sections(out, vec, un, np.arange(len(vec)), "dd", S._nd(n, "drugs"),
                                f"Module pooled z of M{m}", POOLED, entity="dd")


# ----------------------------------------------------------------------------- drug-dose sections (2.3)
def p3(out, dd, n):
    """module_pooled_z[:, dd] (and _unscaled) of every module: first n descending and ascending."""
    S.check_inputs(out, POOLED, ())
    S.check_inputs(out, POOLED_U, ())
    mt = S._table(out, MODULES, need=("module",))
    mods = mt["module"].astype(np.int64).to_numpy()
    if not mods.size:
        return S._absent("Modules, by module pooled z", "P3", "the graph stage found no module")
    vec = S.array_rows(out, POOLED, cols=dd).astype(np.float64).reshape(-1)
    un = S.array_rows(out, POOLED_U, cols=dd).reshape(-1)
    return S._pooled_z_sections(out, vec, un, mods, "module", S._nd(n, "modules"), "Modules", POOLED)


def p6(out, dd, n):
    """The drug-dose's rows of embed/drug_similarity.parquet by rank; N = of_n = D - 1."""
    t = S._table(out, SIMILARITY, need=("dd",) + _P6_COLS, want=("flag_ids",), key="dd", key_vals=[dd])
    t = t.sort_values(["rank", "other_dd"], kind="stable").reset_index(drop=True).drop(columns=["dd"])
    of_n = int(t["of_n"].iloc[0]) if len(t) else 0
    t = S._add_labels(t, "dd", "other_dd", out, prefix="other_")
    shown, k, _total = S.cap(np.arange(len(t)), S._nd(n, "near_dd"))
    rows = t.iloc[shown].reset_index(drop=True).drop(columns=["of_n"])
    sec = S.Section(title="Drug-doses by cos_pooled, by rank", rows=rows, k=k, n_total=of_n, path=SIMILARITY,
                    note="Rank ties share rank_tie_group (the file row of the group's first row)")
    S._pair_flag_column(sec, out, dd, "other_dd", ("dd", "dd_b"))   # the drug-dose pair level, both orientations
    return sec


# ----------------------------------------------------------------------------- line sections (2.4)
def l7(out, line, n):
    """line_response_vectors[line, :] with component_line_rank: first n descending and ascending of K; the tokens of
    each component shown by gene_vectors[:, j] with component_gene_rank."""
    S.check_inputs(out, LRV, ())
    S.check_inputs(out, CLR, ())
    v = S.array_rows(out, LRV, rows=line).astype(np.float64).reshape(-1)
    df = pd.DataFrame({"j": np.arange(len(v)), "value": v,
                       "component_line_rank": S.array_rows(out, CLR, rows=line).reshape(-1)})
    secs = []
    for desc in (True, False):
        secs.append(S._ordered_section(f"Components, by line_response_vectors[line, j] "
                                       f"{'descending' if desc else 'ascending'}, then j", df, "value", "j", desc,
                                       S._nd(n, "components"), LRV))
    S.check_inputs(out, GV, ())
    S.check_inputs(out, CGR, ())
    for j in dict.fromkeys(int(x) for s in secs for x in s.rows["j"].tolist()):
        secs += S._component_tokens(out, j, n)
    return secs


SECTIONS = {"G7": g7, "G8": g8, "G9": g9, "G10": g10, "P3": p3, "P6": p6, "L7": l7}
