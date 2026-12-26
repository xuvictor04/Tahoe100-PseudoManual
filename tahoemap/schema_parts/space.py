"""Schema part of package space (30-space 2.5, 3.5, 4.5, 6.1): the files of the stages embed, relations and graph,
the axes and entities they add, their options and method parameters, and the legacy units of the e1e107c files
(definitions starting 'legacy:'), which the standing request plan/requests/space--final.md removes."""

from tahoemap.schema import Axis, Col, Entity, FileSpec, Option, PairRule, Param, readme_spec

PACKAGE = "space"
EM, RE, GR = "embed", "relations", "graph"

AXES = (
    Axis("dim", "", "K", "embedding component index 0..k-1 of the full space"),
    Axis("dim_half", "", "", "component index of a half space (k_half components)"),
    Axis("dim_broad", "", "", "component index of the broad-component SVD (k_broad components)"),
    Axis("context", "context", "D*L", "drug-dose x line context, index j = dd * L + line"),
    Axis("gene_b", "gene", "G", "second token of an ordered token pair"),
    Axis("module", "module", "", "graph module number 1..nm (row m-1)"),
    Axis("covariate", "", "4", "position in graph.COVARIATES"),
    Axis("fit_gene", "", "", "position in embed/included_cols.npy (legacy arrays of the fit tokens)"),
)
ENTITIES = (
    Entity("context", "embed/contexts.parquet", "j", "context_tie_group", (), PACKAGE),
    Entity("module", "graph/modules.parquet", "module", None, (), PACKAGE),
    Entity("component", "embed/components.parquet", "component", None, (), PACKAGE),
    Entity("community", "graph/communities.parquet", "community", None, (), PACKAGE),
)
LEGACY_MODULES = ("tahoemap.space_legacy",)
FLAG_UNIT_WRITERS = ("tahoemap.embed._flag_units", "tahoemap.relations._flag_units", "tahoemap.graph._flag_units")
LABEL_RULES = ()
COMMANDS = ()

# readers of the legacy units (30-space 6.4)
_R_EG = "map, lookups, vault, validate-genotype, explorer-export"
_R_EC = "explorer-export"
_R_ED = "vault, lookups, explorer-export"
_R_EDR = "lookups, explorer-export"
_R_EC2 = "map, explorer-export"
_R_BC = "explorer-export, harness checks"
_R_FIT = "validate-genotype, map, lookups, explorer-export"
_R_REL = "validate-genotype, vault, lookups, map, explorer-export, harness checks"
_R_NODE = "validate-genotype, vault, lookups, map, explorer-export, harness checks"
_R_MOD = "validate-genotype, vault, lookups, map, explorer-export"
_R_MS = "explorer-export, map"


def _L(readers, rest):
    """A legacy unit's definition: 'legacy: <reader packages>; <rule>'."""
    return f"legacy: {readers}; {rest}"


def _c(name, dtype, role, definition, **kw):
    return Col(name, dtype, role, definition, **kw)


def _k(name, dtype, entity, definition):
    return Col(name, dtype, "key", definition, entity=entity, order="asc")


def _kr(name, dtype, entity, definition, **kw):
    return Col(name, dtype, "key_ref", definition, entity=entity, **kw)


def _lb(name, entity, field, definition, dtype="string", **kw):
    return Col(name, dtype, "label", definition, entity=entity, label_field=field, **kw)


def _st(name, dtype, definition, **kw):
    return Col(name, dtype, "statistic", definition, **kw)


def _ds(name, dtype, definition, **kw):
    return Col(name, dtype, "design", definition, **kw)


def _va(name, dtype, definition, **kw):
    return Col(name, dtype, "value", definition, **kw)


def _tw(name, dtype, twin_of, definition, **kw):
    return Col(name, dtype, "twin", definition, twin_of=twin_of, **kw)


def _rf(name, dtype, definition, **kw):
    return Col(name, dtype, "run_fact", definition, **kw)


def _fl(name, dtype, definition, **kw):
    return Col(name, dtype, "flag", definition, **kw)


def _ft(name, dtype, definition, **kw):
    return Col(name, dtype, "flag_tally", definition, **kw)


def _fs(stage, path, definition, columns, **kw):
    return FileSpec(path=f"{stage}/{path}", stage=stage, package=PACKAGE, kind=kw.pop("kind", "parquet"),
                    definition=definition, columns=tuple(columns), **kw)


def _arr(stage, path, axes, dtype, role, definition, twin_of="", **kw):
    twin_of = f"{twin_of}.npy" if twin_of else ""
    return FileSpec(path=f"{stage}/{path}", stage=stage, package=PACKAGE, kind="npy", definition=definition,
                    columns=(Col("value", dtype, role, definition, twin_of=twin_of),), axes=tuple(axes), **kw)


def _parts_spec(stage, stem, key, entity):
    return _fs(stage, f"{stem}_parts.json", f"row groups of the partitioned table {stage}/{stem}.parquet "
               "(common.PartWriter)", [
                   _ds("format", "int64", "sidecar format (1)"),
                   _ds("key", "string", f"the partition key column ('{key}')"),
                   _st("rows", "int64", "rows of the table"),
                   _st("row_groups", "json", "one record per row group, in file order"),
                   _st("row_groups.*", "json", "one row group: rows and key range"),
                   _st("row_groups.*.rows", "int64", "rows of the row group"),
                   _kr("row_groups.*.key_lo", "int64", entity, f"smallest {key} of the row group"),
                   _kr("row_groups.*.key_hi", "int64", entity, f"largest {key} of the row group")], kind="json")


_FLAG_IDS = "ids of the flags set at the row, ';'-joined (flags.ids_column)"
_COMMON_INFO = [
    _ds("dims.*", "int64", "sizes of the run (common.Dims fields)"),
    _st("parameters.*", "json", "the stage's method parameters in force (common.stage_records)"),
    _c("flag_thresholds", "json", "flag_record", "the flag thresholds in effect ({} when no flag of the stage has a "
       "threshold)"),
    _c("flag_thresholds.*.*", "float64", "flag_record", "a flag threshold in effect (flag id, name)", nullable=True),
    _c("flag_tallies.*.*", "int64", "flag_tally", "per flag id of the stage: set positions and positions"),
    _st("nonfinite.*.*.*.*", "int64", "per written file, float column and kind: nan, posinf and neginf counts (the "
        "file key '<stage>/<name>.<ext>' gives two key segments)"),
    _rf("library.*", "string", "versions of numpy, scipy, sklearn, networkx, pyarrow and pandas"),
    _rf("blocks_per_read", "json", "gene blocks per read of each phase (from --memory-gb)"),
    _rf("blocks_per_read.*", "int64", "gene blocks per read of one phase"),
    _rf("minutes", "float64", "minutes of the stage"),
    _rf("peak_rss_mb", "float64", "peak resident memory of the process (MB); null when not measurable",
        nullable=True),
]

# ============================================================================= embed (2.5)
_GV = "t_full(row) @ V_full"
EMBED_ARRAYS = [
    _arr(EM, "gene_vectors.npy", ("gene", "dim"), "float32", "value",
         f"gvec_full: {_GV} for every token (members of a gene_key tie group copy their rep)"),
    _arr(EM, "gene_vectors_unscaled.npy", ("gene", "dim"), "float32", "twin",
         "the same map (mu_full, sc_full, V_full) applied to DDL_z_unscaled", twin_of="gene_vectors"),
    _arr(EM, "gene_vectors_with_broad.npy", ("gene", "dim"), "float32", "twin",
         "gvec of the space fitted without broad-component removal", twin_of="gene_vectors"),
    _arr(EM, "gene_unit.npy", ("gene", "dim"), "float32", "value", "gene_vectors / norm; NaN row when the norm is 0"),
    _arr(EM, "gene_unit_with_broad.npy", ("gene", "dim"), "float32", "twin", "unit rows of gene_vectors_with_broad",
         twin_of="gene_unit"),
    _arr(EM, "gene_unit_half1.npy", ("gene", "dim_half"), "float32", "statistic",
         "unit rows of the half-0 space projections (file name keeps the e1e107c 1-based number)"),
    _arr(EM, "gene_unit_half2.npy", ("gene", "dim_half"), "float32", "statistic",
         "unit rows of the half-1 space projections"),
    _arr(EM, "singular_values.npy", ("dim",), "float32", "value", "S_full"),
    _arr(EM, "singular_values_with_broad.npy", ("dim",), "float32", "twin", "S_with_broad",
         twin_of="singular_values"),
    _arr(EM, "singular_values_half1.npy", ("dim_half",), "float32", "statistic", "S of the half-0 space"),
    _arr(EM, "singular_values_half2.npy", ("dim_half",), "float32", "statistic", "S of the half-1 space"),
    _arr(EM, "context_vectors.npy", ("context", "dim"), "float32", "value",
         "cvec_full[j] = (U_full^T t_full(column j)) / S_full for every context (row j = dd * L + line)"),
    _arr(EM, "context_vectors_unscaled.npy", ("context", "dim"), "float32", "twin",
         "the same map on DDL_z_unscaled", twin_of="context_vectors"),
    _arr(EM, "context_vectors_with_broad.npy", ("context", "dim"), "float32", "twin", "cvec in the with_broad space",
         twin_of="context_vectors"),
    _arr(EM, "drugdose_vectors.npy", ("dd", "dim"), "float32", "value",
         "dvec[d] = (t_full(DD_z[d, fit tokens]) @ U_full) / S_full"),
    _arr(EM, "drugdose_vectors_unscaled.npy", ("dd", "dim"), "float32", "twin", "dvec from DD_z_unscaled",
         twin_of="drugdose_vectors"),
    _arr(EM, "drugdose_vectors_with_broad.npy", ("dd", "dim"), "float32", "twin", "dvec in the with_broad space",
         twin_of="drugdose_vectors"),
    _arr(EM, "drugdose_vectors_pc.npy", ("dd", "dim"), "float32", "value", "dvec x S_full (principal coordinates)"),
    _arr(EM, "drug_vectors.npy", ("drug", "dim"), "float32", "value",
         "dvec_pc of the drug's best_dd (tables/drugs.parquet), drug_rank order"),
    _arr(EM, "drug_vectors_unscaled.npy", ("drug", "dim"), "float32", "twin", "dvec_unscaled x S_full of best_dd",
         twin_of="drug_vectors"),
    _arr(EM, "line_baseline_vectors.npy", ("line", "dim"), "float32", "value",
         "lb[l] = ((yb[l] / sc_full[fit]) @ U_full) / S_full, yb = log2(line_cpm + 1) minus the median over lines"),
    _arr(EM, "line_response_vectors.npy", ("line", "dim"), "float32", "statistic",
         "sens[l, m] = sum over fit contexts j of line l of cvec_full[j, m] ref_j[m] / sum of ref_j[m]^2; NaN when "
         "undefined"),
    _arr(EM, "broad_gene_loading.npy", ("gene", "dim_broad"), "float32", "statistic",
         "t_full(row) @ V_b for every token"),
    _arr(EM, "broad_context_loading.npy", ("context", "dim_broad"), "float32", "statistic",
         "(U_b^T t_full(column)) / S_b for every context"),
    _arr(EM, "broad_dd_loading.npy", ("dd", "dim_broad"), "float32", "statistic",
         "mean over the drug-dose's L contexts of broad_context_loading"),
    _arr(EM, "component_gene_rank.npy", ("gene", "dim"), "int32", "order",
         "rank of the token by gene_vectors[:, j] descending (1 = largest), NaN last, ties by col"),
    _arr(EM, "component_dd_rank.npy", ("dd", "dim"), "int32", "order",
         "rank by drugdose_vectors[:, j] descending, NaN last, ties by dd"),
    _arr(EM, "component_line_rank.npy", ("line", "dim"), "int32", "order",
         "rank by line_response_vectors[:, j] descending, NaN last, ties by line"),
]
for _stem, _ax, _tw_of in (("gene_vectors", ("gene", "dim"), "gene_vectors"),
                           ("gene_unit", ("gene", "dim"), "gene_unit"),
                           ("singular_values", ("dim",), "singular_values"),
                           ("context_vectors", ("context", "dim"), "context_vectors"),
                           ("drugdose_vectors", ("dd", "dim"), "drugdose_vectors")):
    EMBED_ARRAYS.append(_arr(EM, f"{_stem}_refit_unscaled.npy", _ax, "float32", "twin",
                             f"{_stem} of the space refitted on the uncorrected input (DDL_z_unscaled, DD_z_unscaled) "
                             "with the same fit set (--space-uncorrected)", twin_of=_tw_of, required=False,
                             when="space_uncorrected"))
EMBED_ARRAYS += [
    FileSpec(path=f"{EM}/included_cols.npy", stage=EM, package=PACKAGE, kind="npy",
             definition=_L(_R_FIT, "cols with in_fit, ascending"),
             columns=(Col("value", "int64", "key_ref", _L(_R_FIT, "cols with in_fit, ascending"), entity="gene",
                          multiset=True),), axes=("fit_gene",)),
    _arr(EM, "gene_row_mean.npy", ("fit_gene",), "float32", "value",
         _L("explorer-export", "mu_full of the fit tokens in included_cols order")),
    _arr(EM, "gene_row_scale.npy", ("fit_gene",), "float32", "value",
         _L("explorer-export", "sc_full of the fit tokens in included_cols order")),
]

EMBED_GENES = [
    _k("col", "int32", "gene", "token index"),
    _lb("symbol", "gene", "symbol", "keys symbol (a token's distinct symbols ';'-joined)", key_list=";", multiset=True),
    _st("in_fit", "bool", "fit-set rule: reads_total > 0 (keys genes) and n_responsive_contexts >= min_responsive "
        "and (n_sig_drugdoses > 0 or line_evidence)"),
    _st("n_responsive_contexts", "int64", "n_resp: hits (abs per-line z >= HIT_Z) over the lines of the fit "
        "drug-doses"),
    _st("n_finite_contexts", "int32", "contexts with a finite per-line z"),
    _st("n_sig_drugdoses", "int32", "drug-doses with DD_call != 0"),
    _tw("n_sig_drugdoses_unscaled", "int32", "n_sig_drugdoses", "drug-doses with DD_call_unscaled != 0"),
    _st("line_evidence", "bool", "some drug-dose with >= LINE_RESP_MIN_LINES lines at abs(per-line z) >= line_z"),
    _st("n_dd_line_evidence", "int32", "drug-doses meeting that rule"),
    _va("row_mean", "float32", "mu_full: mean of the clipped per-line z over the fit contexts (NaN as 0)"),
    _va("row_sd", "float32", "sd_full: standard deviation of those values"),
    _va("row_scale", "float32", "sc_full = max(sd_full, median sd_full of the fit tokens with sd > 0)"),
    _va("vector_norm", "float32", "norm of gene_vectors"),
    _tw("vector_norm_unscaled", "float32", "vector_norm", "norm of gene_vectors_unscaled"),
    _tw("vector_norm_with_broad", "float32", "vector_norm", "norm of gene_vectors_with_broad"),
    _st("represented_fraction", "float32", "norm(gvec_full)^2 / (norm(t_full(row))^2 - sum over removed components r "
        "of (t_full(row) . V_r)^2); NaN when the denominator is 0"),
    _fl("flag_ids", "string", f"{_FLAG_IDS}: the embed gene flags and core's no_reads_in_source"),
    _ft("n_sig_dd_flagged", "int32", "drug-doses with DD_call != 0 where an effects or tables flag of level dd or "
        "(dd, gene) is set"),
    _ft("n_sig_dd_unflagged", "int32", "n_sig_drugdoses - n_sig_dd_flagged"),
    _lb("label", "gene", "*", _L("map, lookups, explorer-export", "symbol; 'symbol (ensembl_id)' when the symbol is "
                                 "shared; 'token <token_id>' when empty (core 3.11 rule)")),
    _st("included", "bool", _L("vault, validate-genotype, explorer-export", "= in_fit")),
    _ft("n_sig_drugdoses_clean", "int32", _L("vault, explorer-export", "= n_sig_dd_unflagged")),
    _fl("line_evidence_clean", "bool", _L("explorer-export", "line evidence at a drug-dose without an effects or "
                                          "tables flag of level dd")),
    _fl("evidence_flagged_only", "bool", _L("validate-genotype, vault, map, explorer-export",
                                            "final mask of gene_calls_only_at_flagged_dd")),
    _c("noise_rna", "bool", "xref", _L("vault", "False in every row (a name rule of the cross-reference layer, round "
                                       "5; contract 7.2 (a): the legacy vault reads the column without a presence "
                                       "check)")),
]
EMBED_CONTEXTS = [
    _k("j", "int32", "context", "dd * L + line"),
    _kr("dd", "int32", "dd", "drug-dose"),
    _kr("line", "int16", "line", "line"),
    _c("context_tie_group", "int32", "tie", "j of (tie_rep dd) * L + (tie_rep line) when the drug-dose or the line is "
       "in a key tie group, else -1"),
    _st("in_fit", "bool", "fit context: fit drug-dose and n_finite >= max(CTX_MIN_FINITE, ceil(CTX_MIN_FINITE_FRAC "
        "x G))"),
    _st("n_finite", "int32", "tokens with a finite per-line z at the context"),
    _ds("half", "int8", "1 + dds.parquet half of the drug-dose (e1e107c 1-based numbering)"),
    _lb("drug", "dd", "drug", _L(_R_EC, "keys drug label")),
    _lb("dose", "dd", "dose", _L(_R_EC, "keys dose label")),
    _lb("cell_line_id", "line", "cell_line_id", _L(_R_EC, "keys cell_line_id")),
    _lb("cell_name", "line", "cell_name", _L(_R_EC, "tables/lines.parquet cell_name"), nullable=True),
]
EMBED_DDS = [
    _k("dd", "int32", "dd", "drug-dose"),
    _kr("drug_rank", "int32", "drug", "drug"),
    _ds("half", "int8", "1 + keys half"),
    _st("n_sig_genes", "int32", "core n_sig_genes"),
    _st("n_lines_active", "int16", "lines with line_hits >= min_active"),
    _st("rule_pooled", "bool", "n_sig_genes >= min_active"),
    _st("rule_lines", "bool", "n_lines_active >= LINE_ACTIVE_MIN_LINES"),
    _st("in_fit", "bool", "fit_dd: rule_pooled or rule_lines; every drug-dose when fewer than FIT_MIN_DD pass "
        "(fit_set_rule all_dd)"),
    _st("n_fit_contexts", "int16", "fit contexts of the drug-dose"),
    _va("vector_norm", "float32", "norm of drugdose_vectors"),
    _tw("vector_norm_unscaled", "float32", "vector_norm", "norm of drugdose_vectors_unscaled"),
    _st("signature_norm_keep", "float64", "sqrt(M_keep[d, d]); 0 when no token passes the keep rule"),
    _fl("flag_ids", "string", f"{_FLAG_IDS}: effects and tables flags of level dd"),
    _lb("drug", "dd", "drug", _L(_R_ED, "keys drug label")),
    _lb("dose", "dd", "dose", _L(_R_ED, "keys dose label")),
    _ds("conc", "float64", _L(_R_ED, "keys conc")),
    _fl("flags", "string", _L(_R_ED, "= flag_ids joined by '; '")),
    _st("active_context", "bool", _L("lookups, explorer-export", "= in_fit")),
]
EMBED_DRUGS = [
    _k("drug_rank", "int32", "drug", "drug"),
    _kr("best_dd", "int32", "dd", "tables/drugs.parquet best_dd"),
    _c("best_dd_n_tied", "int8", "tie", "tables/drugs.parquet best_dd_n_tied"),
    _va("vector_norm", "float32", "norm of drug_vectors"),
    _fl("flag_ids", "string", f"{_FLAG_IDS}: dd flags of best_dd"),
    _lb("drug", "drug", "drug", _L(_R_EDR, "drug label")),
    _lb("dose", "dd", "dose", _L(_R_EDR, "dose label of best_dd")),
    _kr("dd", "int32", "dd", _L(_R_EDR, "= best_dd")),
    _st("n_sig_genes", "int32", _L(_R_EDR, "core n_sig_genes of best_dd")),
    _fl("flags", "string", _L(_R_EDR, "flag_ids joined by '; '")),
]
EMBED_SIM = [
    _kr("dd", "int32", "dd", "drug-dose"),
    _kr("other_dd", "int32", "dd", "another drug-dose"),
    _c("rank", "int16", "order", "1..D-1 by cos_pooled descending, NaN last, ties by other_dd"),
    _c("rank_tie_group", "int32", "tie", "rows of one dd with equal cos_pooled (float64, NaN equal to NaN) share the "
       "output position of the group's first row; all rows of the drug-doses of one dd_key tie group share one "
       "group; else -1"),
    _st("of_n", "int32", "D - 1"),
    _st("cos_pooled", "float32", "cos_keep[dd, other_dd]: cosine of the signatures clipped to +-SIM_CLIP where "
        "abs(DD_z) >= SIM_KEEP_Z or a log10 q < log10(Q_CUT), 0 elsewhere"),
    _tw("cos_pooled_unscaled", "float32", "cos_pooled", "the same from DD_z_unscaled and the unscaled log10 q"),
    _st("cos_pooled_all", "float32", "cosine of clip(DD_z, +-SIM_CLIP) over every token, no keep rule"),
    _tw("cos_pooled_all_unscaled", "float32", "cos_pooled_all", "the same from DD_z_unscaled"),
    _st("cos_contexts", "float32", "cosine of the concatenated context vectors of the two drug-doses"),
    _tw("cos_contexts_unscaled", "float32", "cos_contexts", "from context_vectors_unscaled"),
    _st("n_shared_sig", "int32", "tokens called in the same direction in both (DD_call)"),
    _tw("n_shared_sig_unscaled", "int32", "n_shared_sig", "the same with DD_call_unscaled"),
    _lb("drug", "dd", "drug", _L(_R_ED, "keys drug label of dd")),
    _lb("dose", "dd", "dose", _L(_R_ED, "keys dose label of dd")),
    _lb("other_drug", "dd", "drug", _L(_R_ED, "keys drug label of other_dd")),
    _lb("other_dose", "dd", "dose", _L(_R_ED, "keys dose label of other_dd")),
    _fl("other_flags", "string", _L(_R_ED, "dd flag ids of other_dd joined by '; '")),
]
EMBED_LINES = [
    _k("line", "int16", "line", "line"),
    _st("n_fit_contexts", "int16", "fit contexts of the line"),
    _st("n_contexts_finite", "int16", "contexts of the line with n_finite > 0"),
    _va("baseline_norm", "float32", "norm of line_baseline_vectors"),
    _st("response_norm", "float32", "norm of line_response_vectors; NaN when undefined"),
]
EMBED_COMPONENTS = [
    _k("component", "int16", "component", "0..k-1 (the dim index)"),
    _va("singular_value", "float32", "S_full[j]"),
    _st("svd_residual", "float64", "|X' v_j - S_j u_j| / S_j over the fit tokens (X' the standardised fit matrix after "
        "the broad removal; 0 for an exact SVD): the accuracy of the Krylov SVD (SVD_ITER, SVD_OVERSAMPLE) at "
        "component j"),
    _st("variance_pct_of_space", "float64", "100 S_j^2 / sum S^2"),
    _st("n_genes_ranked", "int32", "tokens with a finite gene vector (N of component_gene_rank)"),
    _st("n_dd_ranked", "int32", "D (N of component_dd_rank)"),
    _st("n_lines_ranked", "int32", "lines with a finite line_response_vectors value (N of component_line_rank)"),
    _lb("top_pos_genes", "gene", "symbol", _L(_R_EC2, "symbols of the first COMPONENT_TOP_GENES tokens by "
                                          "component_gene_rank, no marks"), key_list="; "),
    _lb("top_neg_genes", "gene", "symbol", _L(_R_EC2, "symbols of the last COMPONENT_TOP_GENES tokens by "
                                          "component_gene_rank (reverse order), no marks"), key_list="; "),
    _lb("top_pos_drugdoses", "dd", "*", _L(_R_EC2, "'drug dose' labels of the first COMPONENT_TOP_DD drug-doses by "
                                       "component_dd_rank"), key_list="; "),
    _lb("top_neg_drugdoses", "dd", "*", _L(_R_EC2, "'drug dose' labels of the last COMPONENT_TOP_DD drug-doses by "
                                       "component_dd_rank"), key_list="; "),
    _lb("most_sensitive_lines", "line", "cell_name", _L(_R_EC2, "cell names of the first COMPONENT_TOP_LINES lines "
                                                    "by component_line_rank"), key_list="; "),
]
EMBED_BROAD = [
    _ds("space", "int8", "0 full, 1 half 0, 2 half 1"),
    _ds("component", "int16", "dim_broad index"),
    _va("singular_value", "float64", "S_b[j]"),
    _st("variance_pct", "float64", "100 S_b[j]^2 / sum over fit tokens of the squared standardised row"),
    _st("n_genes_following", "int32", "fit tokens with abs(U_b[i, j] S_b[j] / norm(row i)) >= BROAD_R"),
    _st("n_genes_following_need", "int32", "max(BROAD_MIN, ceil(BROAD_FRAC x n_fit_genes))"),
    _st("removed", "bool", "j < BROAD_MAXPC and n_genes_following >= n_genes_following_need"),
]
EMBED_BROAD_CSV = [
    _ds("fit", "string", _L(_R_BC, "'all', 'half1' or 'half2'")),
    _ds("component", "int64", _L(_R_BC, "1-based component")),
    _st("variance_pct", "float64", _L(_R_BC, "= broad_components.parquet variance_pct")),
    _st("genes_following", "int64", _L(_R_BC, "= n_genes_following")),
    _st("removed", "bool", _L(_R_BC, "= removed")),
    _lb("top_pos_drugdoses", "dd", "*", _L(_R_BC, "'drug dose' labels of the BROAD_TOP_DD drug-doses with the "
                                      "largest broad_dd_loading (ties by dd), no marks"), key_list="; ", nullable=True),
    _lb("top_neg_drugdoses", "dd", "*", _L(_R_BC, "the BROAD_TOP_DD drug-doses with the smallest broad_dd_loading"),
        key_list="; ", nullable=True),
]
EMBED_INFO = _COMMON_INFO + [
    _st("k", "int64", "components of the full space (k in force)"),
    _st("k_half.*", "int64", "components of each half space"),
    _st("k_broad.*", "int64", "components of each broad SVD"),
    _ds("options.*", "json", "dims, min_active, min_responsive, space_uncorrected"),
    _st("fit.fit_set_rule", "string", "'rule' or 'all_dd'"),
    _st("fit.*", "json", "counts of the fit set (k of N for drug-doses, tokens and contexts; n_genes_zero_reads: "
        "tokens with reads_total 0, never fitted; n_genes_zero_reads_hit_rule: those of them the hit rule passes)"),
    _st("fit.n_contexts_fit_half.*", "int64", "fit contexts of each half"),
    _st("broad.*.removed", "list<int64>", "removed components (0-based)"),
    _st("broad.*.removed.*", "int64", "one removed component"),
    _st("broad.*.need", "int64", "n_genes_following_need"),
    _st("broad.*.n_rows", "int64", "fit tokens"),
    _st("broad.*.n_cols", "int64", "fit contexts of the space"),
    _st("variance_captured_pct.*", "float64", "per space: 100 sum(S^2) / remaining sum of squares", nullable=True),
    _st("singular_values.*", "json", "per space: S"),
    _st("singular_values.*.*", "float64", "one singular value"),
    _st("svd_residual.*", "json", "per space: |X' v_j - S_j u_j| / S_j over the fit tokens for each component j"),
    _st("svd_residual.*.*", "float64", "the residual of one component"),
    _st("similarity.rows", "int64", "rows of drug_similarity"),
    _st("similarity.n_dd_signature_zero", "int64", "drug-doses with signature_norm_keep 0"),
    _ds("refit_unscaled", "bool", "--space-uncorrected"),
    _ds("inputs_read.*", "json", "path -> shape and dtype of every array read"),
    _ds("inputs_read.*.*.shape.*", "int64", "one axis size (the path key '<folder>/<name>.npy' gives two key "
        "segments)"),
    _ds("inputs_read.*.*.dtype", "string", "dtype"),
]
EMBED_FILES = EMBED_ARRAYS + [
    _fs(EM, "genes.parquet", "one row per gene token (every token): fit-set counts, row scale, vector norms",
        EMBED_GENES, rows="G", keys=("col",)),
    _fs(EM, "contexts.parquet", "one row per drug-dose x line context: fit rule and finite counts", EMBED_CONTEXTS,
        rows="D*L", keys=("j",), tie_group="context_tie_group"),
    _fs(EM, "drugdoses.parquet", "one row per drug-dose: fit rule, vector norms, signature norm", EMBED_DDS, rows="D",
        keys=("dd",)),
    _fs(EM, "drugs.parquet", "one row per drug: the drug-dose whose vector the drug gets", EMBED_DRUGS, rows="DR",
        keys=("drug_rank",)),
    _fs(EM, "drug_similarity.parquet", "every ordered pair of two drug-doses: signature and context cosines and "
        "shared calls, ranked per drug-dose; D*(D-1) rows (a Dims expression has no '-': rows is left unfixed and the "
        "count is checked by test_relations_rules::similarity_every_pair)", EMBED_SIM, rows="", keys=("dd", "other_dd"),
        tie_group="rank_tie_group", partition="dd"),
    _parts_spec(EM, "drug_similarity", "dd", "dd"),
    _fs(EM, "lines.parquet", "one row per line: fit contexts and vector norms", EMBED_LINES, rows="L", keys=("line",)),
    _fs(EM, "components.parquet", "one row per component of the full space", EMBED_COMPONENTS, rows="K",
        keys=("component",)),
    _fs(EM, "broad_components.parquet", "one row per space and examined component of the broad SVD", EMBED_BROAD,
        keys=("space", "component")),
    _fs(EM, "broad_components.csv", _L(_R_BC, "the e1e107c table of the broad components"), EMBED_BROAD_CSV,
        kind="csv", keys=("fit", "component")),
    _fs(EM, "info.json", "the embed stage's sizes, fit-set counts, broad components and run facts", EMBED_INFO,
        kind="json"),
    readme_spec(EM, PACKAGE),
]

# ============================================================================= relations (3.5)
REL_ROWS = [
    _kr("col_a", "int32", "gene", "token"),
    _kr("col_b", "int32", "gene", "partner token"),
    _c("rank", "int32", "order", "position of col_b among the n_v - 1 others of col_a by (abs_cos desc, col_b asc)"),
    _c("rank_tie_group", "int64", "tie", "rows of one col_a with equal abs_cos, and every row of the tokens of one "
       "gene_key tie group, form one group (merged when they share a row); file row index of the group's first row; "
       "-1 otherwise"),
    _st("of_n", "int32", "n_v - 1: tokens col_b could be"),
    _st("cos", "float32", "gene_unit[col_a] . gene_unit[col_b]"),
    _st("abs_cos", "float32", "abs(cos)"),
    _st("z_gene", "float32", "(cos - median_cos[col_a]) / max(mad_cos[col_a], MAD_FLOOR) over the n_v - 1 others of "
        "col_a"),
    _st("z_ba", "float32", "the same scaled by col_b's median and MAD"),
    _c("rank_ba", "int32", "order", "position of col_a among the others of col_b by (abs_cos desc, col asc)"),
    _c("mutual_rank", "int32", "order", "max(rank, rank_ba)"),
    _st("specificity", "float32", "min(abs(z_gene), abs(z_ba))"),
    _st("cos_half1", "float32", "cosine in the half-0 space"),
    _st("cos_half2", "float32", "cosine in the half-1 space"),
    _st("min_abs_half_cos", "float32", "min of abs(cos_half1), abs(cos_half2)"),
    _st("max_abs_half_cos", "float32", "max of abs(cos_half1), abs(cos_half2)"),
    _st("same_sign_halves", "bool", "sign(cos_half1) == sign(cos_half2) == sign(cos) != 0"),
    _st("fdr", "float32", "the sign-concordance FDR curve at min_abs_half_cos when the half signs agree; 1 when they "
        "differ or one is 0; NaN when a half is NaN"),
    _st("half_rule_code", "int8", "2: same_sign_halves, min_abs_half_cos >= REPRO_MIN and fdr <= REPRO_FDR; 1: not 2, "
        "max_abs_half_cos >= ONE_HALF and min_abs_half_cos < REPRO_MIN; 0: neither; -1: a half cosine is NaN"),
    _ft("n_lines_a", "int16", "lines not set in either core line flag for col_a"),
    _ft("n_lines_b", "int16", "lines not set in either core line flag for col_b"),
    _ft("lines_shared", "int16", "lines counted for both"),
    _c("lines_jaccard", "float32", "flag_record", "lines_shared / lines counted for either (0 when none)"),
    _c("lineage_p", "float32", "flag_record", "(1 + null pairs of the row's Jaccard bin with abs cos >= the row's "
       "abs_cos - LINEAGE_TIE) / (1 + null pairs of the bin)", nullable=True),
    _fl("flag_ids", "string", f"{_FLAG_IDS}: the relations pair flags"),
    _lb("symbol_a", "gene", "symbol", _L(_R_REL, "keys symbol of col_a"), key_list=";", multiset=True),
    _lb("symbol_b", "gene", "symbol", _L(_R_REL, "keys symbol of col_b"), key_list=";", multiset=True),
    _st("evidence", "string", _L(_R_REL, "'half_rule_code <code>' for codes 0, 1, 2; '' for -1")),
    _st("reproducible", "bool", _L(_R_REL, "half_rule_code == 2")),
    _fl("lineage_pair", "bool", _L(_R_REL, "final mask of pair_lines_restricted_jaccard_ge at the row")),
    _c("alert", "string", "flag_text", _L(_R_REL, "flags.render of each flag set at the row, joined by '; '; '' when "
                                                  "none")),
]
_NEUTRAL = ("the value e1e107c wrote when its sources were not loaded, in every row (a cross-reference value, round "
            "5; contract 7.2 (a): the legacy vault reads the column without a presence check)")
REL_ROWS += [_c(_n, _d, "xref", _L("vault", f"{_v}: {_NEUTRAL}"), nullable=_d == "float64")
             for _n, _d, _v in (("locus", "bool", "False"), ("readthrough_risk", "bool", "False"),
                                ("distance_bp", "float64", "NaN"), ("same_strand", "bool", "False"),
                                ("shared_gene_group", "bool", "False"), ("shared_pathway", "string", "''"),
                                ("string_score", "float64", "NaN"), ("novel_candidate", "bool", "False"))]
REL_GENES = [
    _k("col", "int32", "gene", "token"),
    _st("has_vector", "bool", "gene_unit row finite (the token is in the population V)"),
    _kr("rep_col", "int32", "gene", "the token whose values are copied (first member of its gene_key tie group)"),
    _st("of_n", "int32", "n_v - 1; 0 without a vector"),
    _st("n_rows", "int32", "rows written for the token"),
    _c("n_tied_beyond", "int32", "tie", "tokens after the last written partner with its abs_cos"),
    _st("median_cos", "float32", "weighted median of cos over the n_v - 1 others"),
    _st("mad_cos", "float32", "MAD_SCALE x weighted median of abs(cos - median_cos) (before the floor)"),
    _st("n_code_2", "int32", "rows with half_rule_code 2"),
    _st("n_code_1", "int32", "rows with half_rule_code 1"),
]
REL_FDR = [
    _ds("t", "float64", "grid value of min abs half cos"),
    _st("pairs_agree", "int64", "partner pairs with agreeing half signs and abs cos in the other half >= t"),
    _st("pairs_disagree", "int64", "the same with differing signs"),
    _st("fdr", "float64", "running minimum over increasing t of min(1, (pairs_disagree + 1) / pairs_agree)"),
]
REL_INFO = _COMMON_INFO + [
    *[_c(f"nonfinite.*.*.{_fc}.*", "int64", "flag_tally", f"nan, posinf and neginf counts of the flag-record column "
         f"{_fc} (a flag consequence, like the column)") for _fc in ("lines_jaccard", "lineage_p")],
    _ds("options.relations_top", "string", "--relations-top"),
    _st("population.n_tokens", "int64", "G"),
    _st("population.n_with_vector", "int64", "n_v"),
    _st("population.n_reps", "int64", "n_r"),
    _st("rows_total", "int64", "rows of gene_relations"),
    _st("pairs_total", "int64", "distinct unordered pairs of gene_relations"),
    _st("rows_by_half_rule_code.*", "int64", "rows per code"),
    _st("pairs_by_half_rule_code.*", "int64", "unordered pairs per code (the code of the pair's first row)"),
    _st("rows_fdr_le_repro_fdr", "int64", "rows with fdr <= REPRO_FDR"),
    _st("share_rows_code_2", "float64", "rows with code 2 / rows", nullable=True),
    _st("fdr_curve.n_tokens", "int64", "tokens with finite rows in both halves"),
    _st("fdr_curve.pairs", "int64", "partner pairs counted by the curve"),
    _c("lineage.*", "json", "flag_record", "lineage null of the flag pass: n_lines, null_tokens, null_sampled, "
       "null_pairs"),
    _c("lineage.pairs_per_bin", "list<int64>", "flag_record", "null pairs per Jaccard bin"),
    _c("lineage.pairs_per_bin.*", "int64", "flag_record", "null pairs of one bin"),
    _c("lineage.share_abs_cos_ge_lineage_cos_per_bin", "json", "flag_record",
       "share of the bin's null pairs with abs cos >= LINEAGE_COS (null for an empty bin)"),
    _c("lineage.share_abs_cos_ge_lineage_cos_per_bin.*", "float64", "flag_record", "one bin", nullable=True),
]
REL_FILES = [
    _fs(RE, "gene_relations.parquet", "for each token with a vector its first partners by abs cos (--relations-top): "
        "cosines, robust z, reverse rank, half-space cosines, FDR and half rule code. The cos of every pair is "
        "embed/gene_unit.npy (cos(a, b) = U_a . U_b, the full list); --relations-top all writes every ordered pair "
        "as a row and holds them all in memory, n_v (n_v - 1) x ROW_BYTES bytes (865 GB of memory and 295 GB of "
        "disk at the real size: an option for small data)", REL_ROWS,
        keys=("col_a", "col_b"), tie_group="rank_tie_group", partition="col_a"),
    _parts_spec(RE, "gene_relations", "col_a", "gene"),
    _fs(RE, "genes.parquet", "one row per token: population, rows written, robust scale", REL_GENES, rows="G",
        keys=("col",)),
    _fs(RE, "fdr_curve.csv", "the sign-concordance FDR curve over t = 0.00 .. 1.00", REL_FDR, kind="csv",
        rows="101", keys=("t",)),
    _fs(RE, "info.json", "the relations stage's counts, lineage null and run facts", REL_INFO, kind="json"),
    readme_spec(RE, PACKAGE),
]

# ============================================================================= graph (4.5)
COV_KEYS = ("umi_per_cell", "genes_per_cell", "cells", "composition")
GR_NODES = [
    _k("col", "int32", "gene", "token"),
    _kr("node_col", "int32", "gene", "rep col whose node the token shares; -1 when the token has no vector (no "
        "nullable int32 column in the schema dtypes)"),
    _st("community", "int32", "community number (1.. by tokens desc, smallest col); 0 without a node"),
    _st("module", "int32", "community number when its tokens >= MIN_MODULE, else 0"),
    _st("side_code", "int8", "1 / -1 by the sign of axis_proj (modules only; 0 elsewhere)"),
    _st("arm_code", "int8", "side_code when arms_opposite, else 1 (modules); 0 elsewhere"),
    _st("axis_proj", "float32", "projection on the module's first right singular vector (NaN outside modules)"),
    _c("member_order", "int32", "order", "1-based position in the arm by (abs axis_proj desc, col asc); 0 outside "
       "modules"),
    _st("x", "float32", "t-SNE nodal map (distance 1 - abs cos)"),
    _st("y", "float32", "t-SNE nodal map"),
    _st("xs", "float32", "t-SNE signed map (distance 1 - cos)"),
    _st("ys", "float32", "t-SNE signed map"),
    _st("xm", "float32", "spread layout of the nodal map"),
    _st("ym", "float32", "spread layout of the nodal map"),
    _st("xsm", "float32", "spread layout of the signed map"),
    _st("ysm", "float32", "spread layout of the signed map"),
    _st("degree", "int32", "edges of the node"),
    _fl("flag_ids", "string", f"{_FLAG_IDS}: the embed gene flags and core's no_reads_in_source"),
    _lb("symbol", "gene", "symbol", _L(_R_NODE, "keys symbol"), key_list=";", multiset=True),
    _st("arm", "string", _L(_R_NODE, "'+' for arm_code 1, '-' for -1, '' for 0")),
]
GR_EDGES = [
    _kr("col_a", "int32", "gene", "the smaller rep col"),
    _kr("col_b", "int32", "gene", "the larger rep col"),
    _st("cos", "float32", "cosine of the kept relations row"),
    _st("abs_cos", "float32", "abs(cos): the edge weight"),
    _st("sign", "int8", "sign of cos"),
    _st("half_rule_code", "int8", "half_rule_code of the kept relations row"),
]
GR_COMM = [
    _k("community", "int32", "community", "community number"),
    _st("n_tokens", "int32", "member tokens (tie members counted)"),
    _st("n_nodes", "int32", "member nodes"),
    _kr("smallest_col", "int32", "gene", "smallest member col"),
    _st("depth", "int8", "refinement level that formed it"),
    _st("module", "int32", "= community when n_tokens >= MIN_MODULE, else 0"),
]
GR_MODULES = [
    _k("module", "int32", "module", "module number"),
    _st("n_genes", "int32", "member tokens"),
    _st("n_nodes", "int32", "member nodes"),
    _st("n_plus", "int32", "members with side_code 1"),
    _st("n_minus", "int32", "members with side_code -1"),
    _st("x", "float32", "mean member x (tokens)"),
    _st("y", "float32", "mean member y"),
    _st("xs", "float32", "mean member xs"),
    _st("ys", "float32", "mean member ys"),
    _st("mean_cos_within_plus", "float32", "mean off-diagonal cosine among side 1 members (NaN with < 2 values)",
        nullable=True),
    _st("mean_cos_within_minus", "float32", "the same among side -1 members", nullable=True),
    _st("mean_cos_between_arms", "float32", "mean cosine between side 1 and side -1 members", nullable=True),
    _st("arms_opposite", "bool", "n_minus >= MIN_MODULE and mean_cos_between_arms <= ARMS_OPPOSITE"),
    _kr("top_dd_up", "list<int32>", "dd", "first N_MOD_DRUGS drug-doses by (module_pooled_z desc, dd asc) among "
        "finite values"),
    _kr("top_dd_down", "list<int32>", "dd", "first N_MOD_DRUGS drug-doses by (module_pooled_z asc, dd asc)"),
    _st("top_dd_up_z", "list<float32>", "module_pooled_z at top_dd_up"),
    _st("top_dd_down_z", "list<float32>", "module_pooled_z at top_dd_down"),
    _st("n_dd_with_value", "int32", "drug-doses with a finite module_pooled_z (k of N with D)"),
    _c("top_dd_up_n_tied_beyond", "int32", "tie", "drug-doses after the cut with the cut value"),
    _c("top_dd_down_n_tied_beyond", "int32", "tie", "drug-doses after the cut with the cut value"),
]
for _ck in COV_KEYS:
    GR_MODULES += [_st(f"cov_{_ck}_r", "float32", f"Pearson r of module_pooled_z with covariate {_ck} over the "
                       "drug-doses with both values finite (NaN with < 3 values or zero spread)", nullable=True),
                   _st(f"cov_{_ck}_rho", "float32", "Spearman rank correlation over the same drug-doses",
                       nullable=True),
                   _st(f"cov_{_ck}_n_dd", "int32", "drug-doses used")]
GR_MODULES += [
    _ft("top_dd_up_n_flagged", "int32", "drug-doses of top_dd_up with an effects or tables dd flag set"),
    _ft("top_dd_down_n_flagged", "int32", "drug-doses of top_dd_down with an effects or tables dd flag set"),
    _fl("flag_ids", "string", f"{_FLAG_IDS}: the module flags (a two-axis flag counted when set at any covariate)"),
    _ft("n_covariates_flagged", "int8", "covariates at which module_covariate_abs_r_ge is set"),
    _lb("top_plus", "gene", "symbol", _L(_R_MOD, "symbols of the first 15 members of arm 1 by member_order"),
        key_list="; "),
    _lb("top_minus", "gene", "symbol", _L(_R_MOD, "symbols of the first 15 members of arm -1 by member_order"),
        key_list="; "),
    _lb("drugs_up", "dd", "*", _L(_R_MOD, "'<drug> <dose> µM (<z:+.1f>)' for top_dd_up"), key_list="; "),
    _lb("drugs_down", "dd", "*", _L(_R_MOD, "'<drug> <dose> µM (<z:+.1f>)' for top_dd_down"), key_list="; "),
    _lb("responsive_lines", "line", "cell_name", _L(_R_MOD, "cell names of the 8 lines with the largest "
                                                    "module_line_spread (ties by line)"), key_list="; "),
]
GR_INFO = _COMMON_INFO + [
    _st("counts.*", "int64", "n_tokens, n_tokens_with_node, n_nodes, n_communities, n_modules, n_tokens_in_modules, "
        "modules_split, edges, edges_tied_at_cut"),
    _st("spread.*.*", "float64", "per map: groups, mixing_tsne, mixing_spread, free_nodes, free_sim_tsne, "
        "free_sim_spread", nullable=True),
    _st("covariate_null_max_r.*", "float64", "per covariate: COV_NULL_Q quantile of the permutation maximum",
        nullable=True),
    _st("covariates.*.n_dd", "int64", "drug-doses with a finite covariate"),
    _st("partner_preservation.*.*", "float64", "per layout: share, chance, rows, rows_same_node, rows_tied_at_cut",
        nullable=True),
    _st("gmt.sets", "int64", "sets of modules.gmt"),
    _rf("tsne_argument", "string", "'max_iter' or 'n_iter'"),
    _rf("tsne_method", "string", "t-SNE method"),
]
GR_ARRAYS = [
    _arr(GR, "module_line_z.npy", ("module", "dd", "line"), "float32", "value",
         "mean per-line z of arm 1 minus arm -1 members (arms_opposite) or of every member; NaN where a count is 0"),
    _arr(GR, "module_line_z_unscaled.npy", ("module", "dd", "line"), "float32", "twin", "from DDL_z_unscaled",
         twin_of="module_line_z"),
    _arr(GR, "module_pooled_z.npy", ("module", "dd"), "float32", "value", "the same from DD_z"),
    _arr(GR, "module_pooled_z_unscaled.npy", ("module", "dd"), "float32", "twin", "from DD_z_unscaled",
         twin_of="module_pooled_z"),
    _arr(GR, "module_line_spread.npy", ("module", "line"), "float32", "statistic",
         "mean over the N_SPREAD_DD drug-doses with the largest abs module_pooled_z of abs module_line_z"),
    _arr(GR, "module_scores.npy", ("module", "dd", "line"), "float16", "value",
         _L(_R_MS, "float16 of module_line_z")),
]
GR_FILES = GR_ARRAYS + [
    _fs(GR, "nodes.parquet", "one row per token (every token): node, community, module, arm, map coordinates",
        GR_NODES, rows="G", keys=("col",)),
    _fs(GR, "edges.parquet", "the undirected edges between nodes", GR_EDGES, keys=("col_a", "col_b"),
        pairs=(PairRule("col_a", "col_b"),)),
    _fs(GR, "communities.parquet", "one row per community", GR_COMM, keys=("community",)),
    _fs(GR, "modules.parquet", "one row per module (community with >= MIN_MODULE tokens)", GR_MODULES,
        keys=("module",)),
    _fs(GR, "modules.gmt", "one token set per module arm: 'module <m> +' / 'module <m> -', a description, the "
        "symbols in member_order", [_c("*", "string", "text", "GMT lines (labels mapped)")], kind="gmt",
        text_rule="labels_mapped"),
    _fs(GR, "info.json", "the graph stage's counts, layouts, covariate null and run facts", GR_INFO, kind="json"),
    readme_spec(GR, PACKAGE),
]

FILESPECS = EMBED_FILES + REL_FILES + GR_FILES

OPTIONS = (
    Option(("--dims",), "dims", {"type": int, "default": 64,
                                 "help": "embed: embedding dimensions requested (k in force = min(dims, fit tokens - "
                                         "1, fit contexts - 1))"},
           result=("embed",), recorded=("embed",), package=PACKAGE),
    Option(("--min-active",), "min_active", {"type": int, "default": 10,
                                             "help": "embed: fit-set rule of the drug-doses: called tokens >= N, or "
                                                     ">= 2 lines with N tokens at abs per-line z >= 5"},
           result=("embed",), recorded=("embed",), package=PACKAGE),
    Option(("--min-responsive",), "min_responsive", {"type": int, "default": 5,
                                                     "help": "embed: fit-set rule of the tokens: hits (abs per-line z "
                                                             ">= 3) at the lines of the fit drug-doses >= N"},
           result=("embed",), recorded=("embed",), package=PACKAGE),
    Option(("--space-uncorrected",), "space_uncorrected", {"action": "store_true",
                                                           "help": "embed: also refit the space on the uncorrected "
                                                                   "input (files *_refit_unscaled)"},
           result=("embed",), recorded=("embed",), package=PACKAGE),
    Option(("--relations-top",), "relations_top", {"type": str, "default": "100",
                                                   "help": "relations: partners written per token (a number, or "
                                                           "'all' for every ordered pair: every row is held in "
                                                           "memory, n_v (n_v - 1) x 220 bytes; small data only)"},
           result=("relations",), recorded=("relations",), package=PACKAGE),
)


def _pa(stage, name, definition, unit=""):
    return Param(name, stage, f"tahoemap.{stage}", name, definition, unit, PACKAGE)


PARAMS = (
    _pa(EM, "Z_CLIP", "per-line z clipped to +-Z_CLIP in X and every projection input", "z"),
    _pa(EM, "HIT_Z", "a (token, drug-dose, line) value counts as a hit when abs(per-line z) >= HIT_Z", "z"),
    _pa(EM, "LINE_ACTIVE_Z", "line_hits count tokens with abs(per-line z) >= LINE_ACTIVE_Z; also the floor of line_z",
        "z"),
    _pa(EM, "LINE_ACTIVE_MIN_LINES", "drug-dose fit rule: lines with line_hits >= min_active", "lines"),
    _pa(EM, "LINE_RESP_MIN_LINES", "token line evidence: lines with abs(per-line z) >= line_z at one drug-dose",
        "lines"),
    _pa(EM, "FIT_MIN_DD", "fewer fit drug-doses by the rule: every drug-dose is fitted (fit_set_rule all_dd)",
        "drug-doses"),
    _pa(EM, "FIT_MIN_ROWS", "fewer fit tokens or fit contexts: the stage stops with the counts", "rows"),
    _pa(EM, "CTX_MIN_FINITE", "context rule: finite tokens >= max(CTX_MIN_FINITE, CTX_MIN_FINITE_FRAC x G)",
        "tokens"),
    _pa(EM, "CTX_MIN_FINITE_FRAC", "context rule (share of G)", "share"),
    _pa(EM, "BROAD_EXAMINED", "components of the first SVD examined for removal", "components"),
    _pa(EM, "BROAD_MAXPC", "only the first BROAD_MAXPC components may be removed", "components"),
    _pa(EM, "BROAD_R", "a token follows a component when abs(cosine of its row with the component) >= BROAD_R",
        "cosine"),
    _pa(EM, "BROAD_FRAC", "removal needs max(BROAD_MIN, BROAD_FRAC x n_fit_genes) following tokens", "share"),
    _pa(EM, "BROAD_MIN", "as BROAD_FRAC", "tokens"),
    _pa(EM, "SVD_ITER", "subspace iterations of the Krylov SVD", "iterations"),
    _pa(EM, "SVD_OVERSAMPLE", "oversampling of the Krylov SVD", "columns"),
    _pa(EM, "SIM_KEEP_Z", "keep rule of the pooled signature: abs(DD_z) >= SIM_KEEP_Z or log10 q below log10(Q_CUT)",
        "z"),
    _pa(EM, "SIM_CLIP", "signatures clipped to +-SIM_CLIP", "z"),
    _pa(EM, "COMPONENT_TOP_GENES", "length of the legacy gene label lists of components.parquet", "rows"),
    _pa(EM, "COMPONENT_TOP_DD", "length of the legacy drug-dose label lists of components.parquet", "rows"),
    _pa(EM, "COMPONENT_TOP_LINES", "length of the legacy line label list of components.parquet", "rows"),
    _pa(EM, "BROAD_TOP_DD", "length of the legacy drug-dose label lists of broad_components.csv", "rows"),
    _pa(RE, "TOP", "default partners per token (option --relations-top)", "rows"),
    _pa(RE, "MAD_FLOOR", "lower bound of the MAD in z_gene and z_ba", "cosine"),
    _pa(RE, "FDR_TOP", "partners per token in half A used by the FDR curve", "rows"),
    _pa(RE, "FDR_GRID_STEP", "grid of the FDR curve: t = 0.00, 0.01, ..., 1.00", "cosine"),
    _pa(RE, "REPRO_MIN", "half_rule_code 2 needs min_abs_half_cos >= REPRO_MIN", "cosine"),
    _pa(RE, "REPRO_FDR", "half_rule_code 2 needs fdr <= REPRO_FDR", "share"),
    _pa(RE, "ONE_HALF", "half_rule_code 1 needs max_abs_half_cos >= ONE_HALF and min_abs_half_cos < REPRO_MIN",
        "cosine"),
    _pa(RE, "LINEAGE_BIN_WIDTH", "Jaccard bins of the lineage null: [0, 0.1), ..., [0.9, 1.0]", "Jaccard index"),
    _pa(RE, "LINEAGE_NULL_MAX", "tokens in the lineage null sample", "tokens"),
    _pa(RE, "LINEAGE_TIE", "abs(cos) tolerance of the lineage p count", "cosine"),
    _pa(RE, "LINEAGE_COS", "abs(cos) cut of the per-bin share written to info.json", "cosine"),
    _pa(GR, "K_EDGES", "edges per node (plus ties at the cut)", "edges"),
    _pa(GR, "MIN_EDGE", "an edge needs abs_cos >= MIN_EDGE", "cosine"),
    _pa(GR, "ONE_HALF_EDGE", "half_rule_code 1 rows need abs_cos >= ONE_HALF_EDGE", "cosine"),
    _pa(GR, "RESOLUTION", "Louvain resolution", ""),
    _pa(GR, "MIN_MODULE", "communities with >= MIN_MODULE tokens are modules", "tokens"),
    _pa(GR, "MAX_MODULE", "communities with more tokens are split again", "tokens"),
    _pa(GR, "LOOSE_COS", "communities with > 2 MIN_MODULE tokens and mean off-diagonal abs cos < LOOSE_COS are "
        "split again", "cosine"),
    _pa(GR, "SPLIT_DEPTH", "refinement levels", "levels"),
    _pa(GR, "ARMS_OPPOSITE", "arms_opposite needs mean_cos_between_arms <= ARMS_OPPOSITE and n_minus >= MIN_MODULE",
        "cosine"),
    _pa(GR, "K_LAYOUT", "neighbours per node for t-SNE", "nodes"),
    _pa(GR, "TSNE_PERPLEXITY_MAX", "perplexity = max(2, min(TSNE_PERPLEXITY_MAX, (min neighbours per row - 2) / 3))",
        ""),
    _pa(GR, "TSNE_ITER", "t-SNE iterations", "iterations"),
    _pa(GR, "TSNE_INIT_SD", "standard deviation of each t-SNE init axis", ""),
    _pa(GR, "SPREAD_LINK", "spread layouts: link length", ""),
    _pa(GR, "SPREAD_GAP", "spread layouts: gap between groups", ""),
    _pa(GR, "SPREAD_FILL", "spread layouts: fill of a group's disc", "share"),
    _pa(GR, "SPREAD_FILL_ISLANDS", "spread layouts: fill of the islands", "share"),
    _pa(GR, "SPREAD_NEAR", "spread layouts: grouped nodes a free node is placed among", "nodes"),
    _pa(GR, "N_MOD_DRUGS", "length of the top_dd lists of modules.parquet", "drug-doses"),
    _pa(GR, "N_SPREAD_DD", "drug-doses by abs module_pooled_z entering module_line_spread", "drug-doses"),
    _pa(GR, "COV_PERM", "permutations of the covariate null", "permutations"),
    _pa(GR, "COV_NULL_Q", "quantile of the permutation maximum written per covariate", "share"),
    _pa(GR, "PRESERVE_TOP", "partner preservation: relations rows with rank <= PRESERVE_TOP", "rows"),
    _pa(GR, "PRESERVE_K", "partner preservation: nearest nodes on a layout", "nodes"),
)
