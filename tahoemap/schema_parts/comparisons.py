"""Schema part of package comparisons (40-comparisons 1.4, 2.1-2.16, 5): the files of the stage comparisons, the axes
and the entity it adds, its option and its method parameters."""

from tahoemap.schema import Axis, Col, Entity, FileSpec, Option, PairRule, Param, readme_spec

PACKAGE = "comparisons"
CM = "comparisons"
KINDS = ("response", "baseline", "cells", "selectivity")
TWIN_KINDS = ("response", "cells", "selectivity")

AXES = (
    Axis("kslot", "", "json:comparisons/info.json:parameters.response_drugdoses_used",
         "position in a gene's list of selected drug-doses, 0 = largest abs(pooled z)"),
    Axis("cset", "cset", "rows:comparisons/line_sets.parquet", "line set index (comparisons/line_sets.parquet)"),
    Axis("cov", "", "json:comparisons/info.json:level.n_covariates",
         "column of the level covariate matrix C = [ones, PCs]"),
    Axis("cmp_resp_test", "", "rows:comparisons/set_tests_response.parquet", "row of set_tests_response.parquet"),
    Axis("cmp_base_test", "", "rows:comparisons/set_tests_baseline.parquet", "row of set_tests_baseline.parquet"),
    Axis("cmp_level_pair", "", "rows:comparisons/level_pairs.parquet", "row of level_pairs.parquet"),
)
ENTITIES = (Entity("cset", "comparisons/line_sets.parquet", "cset", None, (), PACKAGE),)
LEGACY_MODULES = ()
FLAG_UNIT_WRITERS = ("tahoemap.comparisons._flag_mask", "tahoemap.comparisons._flag_ids",
                     "tahoemap.comparisons.flag_lines")
LABEL_RULES = ()
COMMANDS = ()


def _c(name, dtype, role, definition, **kw):
    return Col(name, dtype, role, definition, **kw)


def _k(name, dtype, entity, definition):
    return Col(name, dtype, "key", definition, entity=entity, order="asc")


def _kr(name, dtype, entity, definition, **kw):
    return Col(name, dtype, "key_ref", definition, entity=entity, **kw)


def _kl(name, entity, definition):
    return Col(name, "list<int32>", "key_ref", definition, entity=entity, multiset=True)


def _st(name, dtype, definition, **kw):
    return Col(name, dtype, "statistic", definition, **kw)


def _ds(name, dtype, definition, **kw):
    return Col(name, dtype, "design", definition, **kw)


def _va(name, dtype, definition, **kw):
    return Col(name, dtype, "value", definition, **kw)


def _tw(name, dtype, twin_of, definition, **kw):
    return Col(name, dtype, "twin", definition, twin_of=twin_of, **kw)


def _ti(name, dtype, definition, **kw):
    return Col(name, dtype, "tie", definition, **kw)


def _rf(name, dtype, definition, **kw):
    return Col(name, dtype, "run_fact", definition, **kw)


def _fl(name, dtype, definition, **kw):
    return Col(name, dtype, "flag", definition, **kw)


def _ft(name, dtype, definition, **kw):
    return Col(name, dtype, "flag_tally", definition, **kw)


def _fs(path, definition, columns, **kw):
    return FileSpec(path=f"{CM}/{path}", stage=CM, package=PACKAGE, kind=kw.pop("kind", "parquet"),
                    definition=definition, columns=tuple(columns), **kw)


def _arr(path, axes, dtype, role, definition, twin_of="", **kw):
    twin_of = f"{CM}/{twin_of}" if twin_of else ""
    return FileSpec(path=f"{CM}/{path}", stage=CM, package=PACKAGE, kind="npy", definition=definition,
                    columns=(Col("value", dtype, role, definition, twin_of=twin_of),), axes=tuple(axes), **kw)


def _parts_spec(stem, key, entity):
    return _fs(f"{stem}_parts.json", f"row groups of the partitioned table {CM}/{stem}.parquet (common.PartWriter)", [
        _ds("format", "int64", "sidecar format (1)"),
        _ds("key", "string", f"the partition key column ('{key}')"),
        _st("rows", "int64", "rows of the table"),
        _st("row_groups", "json", "one record per row group, in file order"),
        _st("row_groups.*", "json", "one row group: rows and key range"),
        _st("row_groups.*.rows", "int64", "rows of the row group"),
        _kr("row_groups.*.key_lo", "int64", entity, f"smallest {key} of the row group"),
        _kr("row_groups.*.key_hi", "int64", entity, f"largest {key} of the row group")], kind="json")


_FLAG_IDS = "ids of the flags set at the row, ';'-joined (flags.ids_column)"
_SIDES = "1 low (line_cpm < LOW_FRAC x pooled_cpm), 2 other (not low and line_cpm >= OTHER_MEDIAN_FRAC x " \
         "median_line_cpm), 0 between"

# ============================================================================= slots and gene_line (2.2)
SLOT_FILES = [
    _arr("slots/selected_dd.npy", ("gene", "kslot"), "int32", "key_ref",
         "the k-th drug-dose of keys.top_k(abs(DD_z[:, g]), K, key=dd) over the finite values; -1 past n"),
    _arr("slots/selected_z.npy", ("gene", "kslot"), "float32", "value", "DD_z[selected_dd, g]; NaN past n"),
    _arr("slots/selected_sign.npy", ("gene", "kslot"), "int8", "statistic",
         "sign(selected_z): -1, +1, 0 when selected_z is 0 or NaN"),
    _arr("slots/n_clipped.npy", ("gene", "kslot"), "int16", "statistic",
         "lines with abs(resp_z_unclipped) > RESP_Z_CLIP"),
    _arr("slots/adj_kind.npy", ("gene", "kslot"), "int8", "statistic",
         "correction used: 2 own reference, 1 line-wide, 0 none"),
    _arr("slots/adj_rbar.npy", ("gene", "kslot"), "float32", "statistic",
         "mean over lines of the reference value REF (NaN without one)"),
    _arr("slots/adj_b.npy", ("gene", "kslot"), "float32", "statistic", "b = mean over lines of resp_z"),
    _arr("slots/resp_z_unclipped.npy", ("gene", "kslot", "line"), "float32", "twin",
         "o x DDL_z[g, selected_dd, l] where line_used[g, l], else NaN (o = sign of the pooled z, +1 when 0 or NaN)",
         twin_of="slots/resp_z.npy"),
    _arr("slots/resp_z.npy", ("gene", "kslot", "line"), "float32", "twin",
         "clip(resp_z_unclipped, -RESP_Z_CLIP, RESP_Z_CLIP)", twin_of="slots/resp_adj.npy"),
    _arr("slots/resp_s.npy", ("gene", "kslot", "line"), "float32", "statistic",
         "s: REF / adj_rbar (kind 2), line_wide[l] (kind 1), NaN (kind 0)"),
    _arr("slots/resp_adj.npy", ("gene", "kslot", "line"), "float32", "value",
         "resp_z - adj_b x (s - 1) where s is finite, else resp_z (NaN where resp_z is NaN)"),
    _arr("gene_line/side.npy", ("gene", "line"), "int8", "statistic", _SIDES),
    _arr("gene_line/line_used.npy", ("gene", "line"), "bool", "statistic",
         "line_cpm >= LOW_FRAC x pooled_cpm and pooled_cpm > 0 (the lines where the gene's per-line responses are "
         "used)"),
    _arr("gene_line/resp_mean.npy", ("gene", "line"), "float32", "value",
         "mean over the slots with a finite resp_adj"),
    _arr("gene_line/resp_mean_uncorrected.npy", ("gene", "line"), "float32", "twin", "the same over resp_z",
         twin_of="gene_line/resp_mean.npy"),
    _arr("gene_line/resp_mean_unclipped.npy", ("gene", "line"), "float32", "twin",
         "the same over resp_z_unclipped - adj_b x (s - 1)", twin_of="gene_line/resp_mean.npy"),
    _arr("gene_line/level_x_resid.npy", ("gene", "line"), "float32", "value",
         "B[g] - H B[g] over the gene's line_used lines (B = log2(line_cpm + 1), H = C_s pinv(C_s)); NaN elsewhere"),
    _arr("gene_line/level_y_resid.npy", ("gene", "line"), "float32", "value",
         "resp_mean[g] - H resp_mean[g] over its finite lines; NaN elsewhere"),
    _arr("gene_line/level_y_resid_uncorrected.npy", ("gene", "line"), "float32", "twin",
         "the same from resp_mean_uncorrected", twin_of="gene_line/level_y_resid.npy"),
]

# ============================================================================= lines, drugdoses (2.3, 2.4)
LINES_COLS = [
    _k("line", "int16", "line", "line index"),
    _va("line_wide", "float32", "w[l]: median over the qualifying drug-doses of md[l] / mbar, divided by its mean over "
        "lines (NaN when fewer than REF_LINE_DD drug-doses qualify)", nullable=True),
    _st("line_wide_half0", "float32", "the same median over the qualifying drug-doses of half 0", nullable=True),
    _st("line_wide_half1", "float32", "the same median over the qualifying drug-doses of half 1", nullable=True),
    _st("n_sets_low", "int32", "low-count sets with the line on the low side"),
    _st("n_sets_other", "int32", "low-count sets with the line on the other side"),
    _st("n_sets_between", "int32", "low-count sets with the line on neither side"),
    _fl("flags", "string", "ids of core's line-level flags set for the line (flags.ids_column)"),
]
DD_COLS = [
    _k("dd", "int32", "dd", "drug-dose index"),
    _ds("half", "int8", "dds.parquet half (copied)"),
    _ds("n_other_doses", "int8", "other drug-doses of the same drug (dds.parquet drug_rank)"),
    _st("n_genes_selecting", "int32", "genes with this drug-dose among their K slots"),
    _st("n_ref_candidates", "int32", "reference candidates: genes with DD_call != 0 or abs(DD_z) >= Z_SIG"),
    _st("n_ref_members", "int32", "members, min(REF_MAX, n_ref_candidates)"),
    _ti("ref_n_tied_beyond", "int32", "candidates after the REF_MAX-th with its abs(DD_z)"),
    _st("ref_mean", "float32", "mbar: mean over lines of md (NaN when below REF_LINE_GENES members)", nullable=True),
    _st("in_line_wide", "bool", "the drug-dose entered the line-wide median (mbar >= REF_MEAN_MIN)"),
    _st("cells_chi2", "float32", "sum over lines with a finite DD_Az of DD_Az^2"),
    _st("cells_chi2_n", "int16", "lines with a finite DD_Az"),
    _st("log10_p_cells_var", "float32", "log10 of chi2.sf(cells_chi2, cells_chi2_n) (logsf); NaN when cells_chi2_n "
        "= 0", nullable=True),
    _st("sel_z_3rd", "float32", "third largest sel_z over the lines with a finite sel_z; NaN with fewer than 3",
        nullable=True),
    _ft("n_sel_lines", "int16", "lines with tables' flag dl_sel_z_ge_and_n_genes_ge set"),
    _st("cells_n_q_lt", "int32", "low-count sets with log10_q < log10(Q_CUT) in set_tests_cells"),
    _st("sel_n_q_lt", "int32", "low-count sets with log10_q < log10(Q_CUT) in set_tests_selectivity"),
    _st("level_dd_n_q_lt", "int32", "genes with level_dd log10_q < log10(Q_CUT)"),
    _fl("flags", "string", "ids of comparisons' dd-level flags set"),
]

# ============================================================================= line sets (2.5)
_KIND_COLS = []
for _k_ in KINDS:
    _KIND_COLS += [
        _st(f"{_k_}_n_tests", "int32", f"tests of kind {_k_} with a finite T in the set's real class"),
        _st(f"{_k_}_lambda", "float32", f"inflation factor of kind {_k_}: max(1, IQR(T) / IQR(null)), 1 with fewer "
            "than GC_MIN values", nullable=True),
        _st(f"{_k_}_n_null", "int32", f"pooled-null values of kind {_k_} (after subsampling)"),
        _st(f"{_k_}_tail_u", "float32", f"threshold of the fitted generalized-Pareto tail of kind {_k_} (NaN without "
            "a tail)", nullable=True),
        _st(f"{_k_}_tail_shape", "float32", f"shape of that tail (NaN without a tail)", nullable=True),
        _st(f"{_k_}_tail_scale", "float32", f"scale of that tail (NaN without a tail)", nullable=True),
        _st(f"{_k_}_n_q_lt", "int32", f"real-class tests of kind {_k_} with log10_q < log10(Q_CUT)"),
        _st(f"{_k_}_n_q_set_lt", "int32", f"real-class tests of kind {_k_} with log10_q_set < log10(Q_CUT)"),
        _st(f"{_k_}_n_at_cut", "int32", f"real-class tests of kind {_k_} with log10_p <= the family's log10_p_cut"),
        _st(f"{_k_}_expected_at_cut", "float32", f"random-set rate per test at the cut x {_k_}_n_tests",
            nullable=True),
        _st(f"{_k_}_false_share", "float32", f"min(1, {_k_}_expected_at_cut / {_k_}_n_at_cut); NaN when n_at_cut = 0",
            nullable=True),
        _st(f"{_k_}_false_share_upper", "float32", f"min(1, Poisson 95 % upper bound of the random at_cut / random "
            f"tests x {_k_}_n_tests / {_k_}_n_at_cut); NaN when n_at_cut = 0", nullable=True),
    ]
for _k_ in TWIN_KINDS:
    _KIND_COLS += [
        _tw(f"{_k_}_lambda_uncorrected", "float32", f"{_k_}_lambda", "the inflation factor of the twin test",
            nullable=True),
        _tw(f"{_k_}_n_q_uncorrected_lt", "int32", f"{_k_}_n_q_lt",
            "real-class tests with log10_q_uncorrected < log10(Q_CUT)"),
    ]
SET_COLS = [
    _k("cset", "int32", "cset", "set index"),
    _ds("set_kind", "int8", "0 low-count set, 1 random set"),
    _kl("lines_low", "line", "the low side, line keys ascending"),
    _kl("lines_other", "line", "the other side, line keys ascending"),
    _st("n_low", "int16", "lines on the low side"),
    _st("n_other", "int16", "lines on the other side"),
    _st("n_between", "int16", "L - n_low - n_other"),
    _kl("genes", "gene", "genes whose sides equal the set's (col ascending); empty for random sets"),
    _st("n_genes", "int32", "len(genes)"),
    _st("n_partner_targets", "int32", "targets with target_role 0"),
    _st("level_ratio", "float32", "median over the low-side lines of (mean over genes of line_cpm) / max(mean over "
        "genes of pooled_cpm, 1e-9)", nullable=True),
    _st("n_overlap_sets", "int32", "other low-count sets with jaccard of the low sides >= JACCARD_CO"),
    _st("max_jaccard", "float32", "largest jaccard to another low-count set (0 when none share a line)"),
    _st("n_sets_sharing_lines", "int32", "other low-count sets with n_shared >= 1"),
    _st("overlap_bin", "int8", "0..4 by NULL_BINS of n_overlap_sets"),
    _st("is_control_set", "bool", "drawn as a control set"),
    _st("random_draw", "int16", "draw j of the random set (-1 for low-count sets)"),
    _st("random_max_abs_phi", "float32", "phi_j of the taken draw (NaN for low-count sets)", nullable=True),
    _st("n_arrangements", "float64", "C(n_low + n_other, n_low), capped at ARR_CAP"),
    _st("exact", "bool", "the arrangements were enumerated (n_arrangements - 1 <= PERMS)"),
    _st("n_perms", "int16", "arrangements used besides the observed one: n_arrangements - 1 when exact, else PERMS"),
    _ft("n_low_lines_cells_flagged", "int16", "low-side lines with core's line_cells_lt_frac_median_line or "
        "line_cells_lt_min_line_cells set"),
    _ft("n_other_lines_cells_flagged", "int16", "other-side lines with those flags set"),
    *_KIND_COLS,
    _fl("flags", "string", "ids of comparisons' set-level flags set (flags.ids_column)"),
]
OVERLAP_COLS = [
    _kr("cset", "int32", "cset", "the first set (cset < cset_b)", order="asc"),
    _kr("cset_b", "int32", "cset", "the second set", order="asc"),
    _st("n_shared", "int16", "lines in both low sides"),
    _st("jaccard", "float32", "n_shared / lines in either low side"),
]

# ============================================================================= set tests (2.6-2.9)
_TEST_HEAD = [
    _kr("cset", "int32", "cset", "the set", order="asc"),
    _kr("target", "int32", "gene", "the target gene", order="asc"),
    _st("target_role", "int8", "0 partner of a set gene, 1 gene of the set, 2 control target, 3 target of a random "
        "set"),
    _kl("partner_of", "gene", "genes of the set that have the target as a relations partner (col ascending; empty "
        "when none)"),
]
_TEST_P = [
    _st("T", "float32", "T_unscaled / lambda", nullable=True),
    _tw("T_unscaled", "float32", "T", "(stat_0 - mean) / SD of the statistic over the arrangements", nullable=True),
    _st("log10_p", "float32", "guarded p: log10_p_own where own_used, else log10_p_pooled; at least -log10(n_arr_t) "
        "where the arrangements are few", nullable=True),
    _tw("log10_p_unscaled", "float32", "log10_p", "the same with lambda = 1", nullable=True),
    _tw("log10_p_pooled", "float32", "log10_p", "pooled-null p with the generalized-Pareto tail (before the guard)",
        nullable=True),
    _tw("log10_p_empirical", "float32", "log10_p_pooled", "log10((1 + cnt) / (1 + n)) of the pooled null (before "
        "the tail)", nullable=True),
    _st("log10_p_own", "float32", "log10((1 + k) / (1 + np)) of the target's own arrangements", nullable=True),
    _st("own_used", "bool", "the guard replaced the pooled p by the own p"),
    _st("log10_n_arr", "float32", "log10 of the arrangements over the target's used lines (capped at ARR_CAP)",
        nullable=True),
    _st("log10_q", "float32", "BH over the row's family", nullable=True),
    _st("log10_q_set", "float32", "BH over the set's rows of the same class", nullable=True),
]
RESP_COLS = _TEST_HEAD + [
    _st("n_low_used", "int16", "low-side lines where the target's resp_mean is finite"),
    _st("n_other_used", "int16", "other-side lines where the target's resp_mean is finite"),
    _st("n_slots", "int8", "slots with a finite observed z_k"),
    _va("D", "float32", "contrast of resp_mean over the used lines (other minus low)", nullable=True),
    _tw("D_uncorrected", "float32", "D", "the same of resp_mean_uncorrected", nullable=True),
    _tw("D_unclipped", "float32", "D", "the same of resp_mean_unclipped", nullable=True),
    _st("n_clipped", "int32", "values beyond RESP_Z_CLIP among the target's slots on the set's used lines"),
    _st("z2_signed_sum", "float32", "sum over slots of z_k abs(z_k) of the observed labels"),
    _st("opp_share", "float32", "sum of z_k^2 over slots with sign(z_k) = -sign(z2_signed_sum) / sum of z_k^2 (0 when "
        "both are 0)"),
    _st("rise_share", "float32", "sum of e_k at slots with selected_sign > 0 / sum of e_k (NaN when 0); e_k = z_k^2 "
        "where sign(z_k) = sign(z2_signed_sum), else 0", nullable=True),
    _st("raw_share", "float32", "the same e_k sum computed on resp_z / sum of e_k (NaN when 0)", nullable=True),
    _st("sh_none", "float32", "sum of e_k at slots with adj_kind 0 / sum of e_k (0 when the sum is 0)"),
    _st("sh_line", "float32", "sum of e_k at slots with adj_kind 1 / sum of e_k (0 when the sum is 0)"),
    _st("n_carry", "int8", "slots with e_k >= CARRY_Z2"),
    _st("n_carry_none", "int8", "of those, slots with adj_kind 0"),
    _st("n_carry_line", "int8", "of those, slots with adj_kind 1"),
    _st("k_best", "int8", "the slot with the largest abs(z_k) among slots with e_k > 0 (smallest slot on ties; -1 "
        "when none)"),
    _st("z_best", "float32", "z_k at k_best", nullable=True),
    _st("ref_ratio_best", "float32", "at k_best: mean of resp_s over the used low-side lines / mean over the used "
        "other-side lines", nullable=True),
    _st("base_D", "float32", "contrast of log2(line_cpm + 1) of the target over the set lines", nullable=True),
    _st("n_low_target_low", "int16", "low-side lines where the target's own side value is 1"),
    _st("n_other_target_low", "int16", "other-side lines where the target's own side value is 1"),
    _st("coabsent_jaccard", "float32", "jaccard of the set's low side and the target's own low lines over all lines"),
    *_TEST_P,
    _tw("T_uncorrected", "float32", "T", "the test on resp_z", nullable=True),
    _tw("log10_p_uncorrected", "float32", "log10_p", "its guarded p", nullable=True),
    _tw("log10_q_uncorrected", "float32", "log10_q", "BH of log10_p_uncorrected over the family", nullable=True),
    _ft("flagged_dd_share", "float32", "sum of e_k at slots whose drug-dose has at least one dd-level registry flag "
        "of core or tables set / sum of e_k", nullable=True),
]
BASE_COLS = _TEST_HEAD + [
    _st("n_low_used", "int16", "set lines of the low side"),
    _st("n_other_used", "int16", "set lines of the other side"),
    _va("D", "float32", "contrast of log2(line_cpm + 1) (other minus low)", nullable=True),
    _st("n_low_target_low", "int16", "low-side lines where the target's own side value is 1"),
    _st("n_other_target_low", "int16", "other-side lines where the target's own side value is 1"),
    _st("coabsent_jaccard", "float32", "jaccard of the set's low side and the target's own low lines over all lines"),
    *_TEST_P,
]


def _dd_test_files(stem, what, twin_what):
    ax = ("cset", "dd")
    role_d = "value" if stem == "set_tests_cells" else "statistic"
    a = [
        _arr(f"{stem}/D.npy", ax, "float32", role_d, f"contrast of {what} (other minus low) over the lines with a "
             "finite value"),
        _arr(f"{stem}/D_uncorrected.npy", ax, "float32", "twin", f"the same of {twin_what}", twin_of=f"{stem}/D.npy"),
        _arr(f"{stem}/n_low_used.npy", ax, "int16", "statistic", "low-side lines with a finite value"),
        _arr(f"{stem}/n_other_used.npy", ax, "int16", "statistic", "other-side lines with a finite value"),
        _arr(f"{stem}/T.npy", ax, "float32", "statistic", "T_unscaled / lambda (two-sided)"),
        _arr(f"{stem}/T_unscaled.npy", ax, "float32", "twin", "the standardised statistic before the division",
             twin_of=f"{stem}/T.npy"),
        _arr(f"{stem}/log10_p.npy", ax, "float32", "statistic", "guarded p (2.6 step 7)"),
        _arr(f"{stem}/log10_p_unscaled.npy", ax, "float32", "twin", "the same with lambda = 1",
             twin_of=f"{stem}/log10_p.npy"),
        _arr(f"{stem}/log10_p_pooled.npy", ax, "float32", "twin", "pooled-null p (before the guard)",
             twin_of=f"{stem}/log10_p.npy"),
        _arr(f"{stem}/log10_p_empirical.npy", ax, "float32", "twin", "pooled-null p before the tail",
             twin_of=f"{stem}/log10_p_pooled.npy"),
        _arr(f"{stem}/log10_p_own.npy", ax, "float32", "statistic", "p of the cell's own arrangements"),
        _arr(f"{stem}/own_used.npy", ax, "bool", "statistic", "the guard replaced the pooled p by the own p"),
        _arr(f"{stem}/log10_n_arr.npy", ax, "float32", "statistic", "log10 of the arrangements over the used lines"),
        _arr(f"{stem}/log10_q.npy", ax, "float32", "statistic", "BH over the family (low-count or random sets)"),
        _arr(f"{stem}/log10_q_set.npy", ax, "float32", "statistic", "BH over the set's row"),
        _arr(f"{stem}/other_doses_n_q_lt.npy", ax, "int8", "statistic", "other drug-doses of the same drug whose "
             "log10_q in the same set is < log10(Q_CUT)"),
        _arr(f"{stem}/T_uncorrected.npy", ax, "float32", "twin", f"the test on {twin_what}",
             twin_of=f"{stem}/T.npy"),
        _arr(f"{stem}/log10_p_uncorrected.npy", ax, "float32", "twin", "its guarded p",
             twin_of=f"{stem}/log10_p.npy"),
        _arr(f"{stem}/log10_q_uncorrected.npy", ax, "float32", "twin", "BH of log10_p_uncorrected over the family",
             twin_of=f"{stem}/log10_q.npy"),
    ]
    return a


_CT_STATS = ("sets", "tests", "at_cut", "rate", "partner_tests", "partner_at_cut", "partner_rate", "nonspecific_share")
_RS_STATS = ("sets", "tests", "at_cut", "rate_per_test", "rate_per_set", "upper_per_set", "lowcount_sets_tested",
             "expected_at_cut", "expected_at_cut_upper")
CONTROLS_COLS = [
    _ds("control_targets.bins", "list<string>", "overlap bins of n_overlap_sets"),
    _ds("control_targets.bins.*", "string", "one bin"),
    *[_st(f"control_targets.*.{s}", "json", f"{s} per overlap bin (kind response or baseline)")
      for s in _CT_STATS],
    *[_st(f"control_targets.*.{s}.*", "float64", f"{s} of one bin", nullable=True) for s in _CT_STATS],
    *[_st(f"random_sets.*.{s}", "float64", f"{s} of the random sets of the kind", nullable=True) for s in _RS_STATS],
]

# ============================================================================= level (2.11, 2.12)
PAIR_COLS = [
    _kr("col_x", "int32", "gene", "the gene whose level is used", order="asc"),
    _kr("col_y", "int32", "gene", "the gene whose response (resp_mean) is used", order="asc"),
    _st("n", "int16", "lines with both residuals finite"),
    _st("dof", "int16", "n - k_cov - 1"),
    _st("r", "float32", "Pearson r of Xres[x] and Yres[y] over those lines", nullable=True),
    _st("T", "float32", "r_c sqrt(dof / (1 - r_c^2)), r_c = clip(r, -R_CLIP, R_CLIP)", nullable=True),
    _st("log10_p", "float32", "calibrated two-sided p", nullable=True),
    _tw("log10_p_uncalibrated", "float32", "log10_p", "t-distribution p without the calibration factor",
        nullable=True),
    _st("log10_q", "float32", "BH over every row with a finite log10_p", nullable=True),
    _st("r_swapped", "float32", "r of the row (col_y, col_x)", nullable=True),
    _tw("r_unadjusted", "float32", "r", "r of B[x] and resp_mean[y] without covariates", nullable=True),
    _st("n_unadjusted", "int16", "lines of r_unadjusted"),
    _tw("log10_p_unadjusted", "float32", "log10_p", "its t p with dof n_unadjusted - 2", nullable=True),
    _tw("r_resp_uncorrected", "float32", "r", "r of Xres[x] and Yres_unc[y]", nullable=True),
    _tw("log10_p_resp_uncorrected", "float32", "log10_p", "its calibrated p", nullable=True),
    _st("log10_p_r_diff", "float32", "selection-aware p of abs(r) - abs(r_swapped) (rows with log10_q < log10(Q_CUT) "
        "and a finite r_swapped; NaN elsewhere)", nullable=True),
    _st("kappa", "float32", "bootstrap correlation of the Fisher z of r and r_swapped (rows of log10_p_r_diff)",
        nullable=True),
]
LEVEL_DD_FILES = [
    _arr("level_dd/r.npy", ("gene", "dd"), "float32", "statistic",
         "Pearson r of Xres[g] and Ar[d] over the lines finite in both"),
    _arr("level_dd/n.npy", ("gene", "dd"), "int16", "statistic", "those lines"),
    _arr("level_dd/log10_p.npy", ("gene", "dd"), "float32", "statistic", "calibrated p (dof n - k_cov - 1)"),
    _arr("level_dd/log10_p_uncalibrated.npy", ("gene", "dd"), "float32", "twin", "without the calibration factor",
         twin_of="level_dd/log10_p.npy"),
    _arr("level_dd/log10_q.npy", ("gene", "dd"), "float32", "statistic", "BH over every test"),
    _arr("level_dd/log10_q_dd.npy", ("gene", "dd"), "float32", "statistic", "BH over the drug-dose's tests"),
    _arr("level_dd/r_unadjusted.npy", ("gene", "dd"), "float32", "twin", "r of B[g] and DD_A[d] without covariates",
         twin_of="level_dd/r.npy"),
    _arr("level_dd/log10_p_unadjusted.npy", ("gene", "dd"), "float32", "twin", "its t p (dof n_u - 2)",
         twin_of="level_dd/log10_p.npy"),
]

# ============================================================================= genes (2.13)
GENE_COLS = [
    _k("col", "int32", "gene", "gene index"),
    _st("n_low_lines", "int16", "lines with side 1"),
    _st("n_other_lines", "int16", "lines with side 2"),
    _st("n_between_lines", "int16", "lines with side 0"),
    _kr("cset", "int32", "cset", "the low-count set the gene defines; -1 when n_low < 2 or n_other < 2"),
    _st("selected_n", "int32", "drug-doses with a finite DD_z (the N of the slot list)"),
    _ti("selected_n_tied_beyond", "int32", "drug-doses after the K-th with its abs(DD_z)"),
    _st("n_lines_used", "int16", "lines with line_used"),
    _st("n_slots_adj_0", "int8", "slots with adj_kind 0"),
    _st("n_slots_adj_1", "int8", "slots with adj_kind 1"),
    _st("n_slots_adj_2", "int8", "slots with adj_kind 2"),
    _st("level_x_lines", "int16", "finite entries of Xres[g]"),
    _st("level_y_lines", "int16", "finite entries of Yres[g]"),
    *[c for k in ("response", "baseline") for c in (
        _st(f"{k}_n_tests_as_target", "int32", f"low-count-family rows (roles 0, 1) of set_tests_{k} with target = col "
            "and a finite T"),
        _st(f"{k}_n_q_lt_as_target", "int32", "of those, rows with log10_q < log10(Q_CUT)"),
        _st(f"{k}_best_log10_q_as_target", "float32", "smallest log10_q of those rows (NaN when none)", nullable=True),
        _kr(f"{k}_best_cset_as_target", "int32", "cset", "the set of that row (smallest cset on ties; -1 when none)"))],
    _st("level_pairs_x", "int32", "level_pairs rows with col_x = col and a finite log10_p"),
    _st("level_pairs_q_lt_x", "int32", "of those, rows with log10_q < log10(Q_CUT)"),
    _st("level_pairs_y", "int32", "level_pairs rows with col_y = col and a finite log10_p"),
    _st("level_pairs_q_lt_y", "int32", "of those, rows with log10_q < log10(Q_CUT)"),
    _st("level_dd_n_q_lt", "int32", "drug-doses with level_dd log10_q < log10(Q_CUT) for the gene"),
]

# ============================================================================= info.json (2.14)
INFO_COLS = [
    _st("dims.*", "int64", "sizes of the run: G, D, L, K, S0, n_random, n_control_sets, R_resp, R_base, R2"),
    _c("parameters", "json", "design", "the stage's method parameters in force (common.stage_records)"),
    _c("parameters.*", "json", "design", "one method parameter of 40-comparisons 1.4", nullable=True),
    _c("parameters.*.*", "float64", "design", "an element of a list-valued parameter"),
    _c("parameters.response_drugdoses_used", "int64", "design", "K = min(response_drugdoses, D)"),
    _c("options.response_drugdoses", "string", "design", "--response-drugdoses"),
    _c("flag_thresholds", "json", "flag_record", "the flag thresholds in effect"),
    _c("flag_thresholds.*.*", "float64", "flag_record", "a flag threshold in effect (flag id, name)", nullable=True),
    _c("flag_tallies.*.*", "int64", "flag_tally", "per flag id of the stage: set positions and positions"),
    _ds("inputs_used.*.path", "string", "OUT-relative path of the input"),
    _st("inputs_used.*.shape", "list<int64>", "shape of an array input (rows of a table: one element)"),
    _st("inputs_used.*.shape.*", "int64", "one dimension"),
    _st("inputs_used.*.version", "int64", "VERSION of the writing stage (its stamp)", nullable=True),
    _rf("inputs_used.*.finished", "string", "finished time of the writing stage (its stamp)", nullable=True),
    _st("line_wide.*", "float64", "line-wide responsiveness check: n_dd_qualifying, n_drugs, sd, split_half_r, used",
        nullable=True),
    _st("correction.*", "int64", "slots by adj_kind (adj_kind_0, adj_kind_1, adj_kind_2) and n_clipped_total"),
    _st("sets.*", "int64", "lowcount, random, control, exact, genes_defining"),
    _st("families.*.*.*", "float64", "per file and family: m, log10_p_cut, n_q_lt", nullable=True),
    _st("level.*", "float64", "level pairs: n_covariates, k_cov, pc_genes, pc_from_all_genes, lambda, null_values, "
        "share_null_p_lt_0_01, share_null_p_lt_0_001, rows, rows_tested, rows_q_lt, rows_r_diff, "
        "control_rows_at_cut", nullable=True),
    _st("level_dd.*", "float64", "level and cells: lambda, null_values, share_null_p_lt_0_01, share_null_p_lt_0_001, "
        "tests, tests_q_lt, control_at_cut_all, control_at_cut_dd", nullable=True),
    _st("not_written.*", "string", "units not written, with the reason"),
    _st("nan_counts.*.*.*.*", "int64", "per written file (OUT-relative path; the extension is a key segment), unit "
        "and kind: nan, posinf and neginf counts"),
    _rf("minutes", "float64", "minutes of the stage"),
    _rf("phase_minutes.*", "float64", "minutes of one phase"),
    _rf("peak_rss_mb", "float64", "peak resident memory of the process (MB); null when not measurable",
        nullable=True),
    _rf("chunk_rows.*", "int64", "rows per I/O read of one phase (from --memory-gb)"),
    _rf("threads", "int64", "worker threads"),
]

FILESPECS = SLOT_FILES + [
    _fs("lines.parquet", "one row per line: line-wide responsiveness and line-set counts", LINES_COLS, rows="L",
        keys=("line",)),
    _fs("drugdoses.parquet", "one row per drug-dose: reference members, cell-number variance, selectivity summary, "
        "test counts", DD_COLS, rows="D", keys=("dd",)),
    _fs("line_sets.parquet", "one row per line set: its lines, its genes, overlap counts, arrangement counts and "
        "per-kind family numbers", SET_COLS, keys=("cset",)),
    _fs("set_overlaps.parquet", "every pair of low-count sets whose low sides overlap with jaccard >= JACCARD_CO, "
        "once (cset < cset_b)", OVERLAP_COLS, keys=("cset", "cset_b"), pairs=(PairRule("cset", "cset_b"),)),
    _fs("set_tests_response.parquet", "one row per (line set, target gene): the permutation test of the target's "
        "per-line drug responses between the set's low side and other side", RESP_COLS, keys=("cset", "target"),
        partition="cset"),
    _parts_spec("set_tests_response", "cset", "cset"),
    _arr("set_tests_response_slots/z.npy", ("cmp_resp_test", "kslot"), "float32", "statistic",
         "z_k of the contrast (observed labels, on resp_adj) of the row's target at slot k; NaN for a slot without a "
         "value"),
    _fs("set_tests_baseline.parquet", "one row per (line set, target gene): the permutation test of the target's "
        "baseline level log2(line_cpm + 1) between the set's sides", BASE_COLS, keys=("cset", "target"),
        partition="cset"),
    _parts_spec("set_tests_baseline", "cset", "cset"),
    *_dd_test_files("set_tests_cells", "DD_A[dd, :]", "DD_A_uncorrected"),
    *_dd_test_files("set_tests_selectivity", "rel_log2[dd, :]", "rel_log2_unscaled"),
    _fs("controls.json", "null controls: control targets of control sets per overlap bin and random line sets per "
        "kind, counted at the low-count family's cut", CONTROLS_COLS, kind="json"),
    _arr("level_covariates.npy", ("line", "cov"), "float64", "statistic",
         "C = [ones, the first min(LEVEL_PCS, rank - 1) principal components of the standardised baseline levels]"),
    _fs("level_pairs.parquet", "one row per ordered relations pair: correlation over lines of the first gene's "
        "covariate-adjusted baseline level with the second gene's covariate-adjusted response", PAIR_COLS,
        keys=("col_x", "col_y"), partition="col_x"),
    _parts_spec("level_pairs", "col_x", "gene"),
    *LEVEL_DD_FILES,
    _fs("genes.parquet", "one row per gene token: its sides, selection and correction counts, and the counts of its "
        "tests", GENE_COLS, rows="G", keys=("col",)),
    _fs("info.json", "the comparisons stage's sizes, parameters, inputs, checks, families, level calibration and run "
        "facts", INFO_COLS, kind="json"),
    readme_spec(CM, PACKAGE),
]

OPTIONS = (
    Option(("--response-drugdoses",), "response_drugdoses",
           {"type": str, "default": "10",
            "help": "comparisons: drug-doses selected per gene for its responses (a number 1..D, or 'all' = D)"},
           result=("comparisons",), recorded=("comparisons",), package=PACKAGE),
)


def _pa(name, definition, unit=""):
    return Param(name, CM, f"tahoemap.{CM}", name, definition, unit, PACKAGE)


PARAMS = (
    _pa("K_DD", "default of --response-drugdoses: drug-doses selected per gene for its responses", "drug-doses"),
    _pa("RESP_Z_CLIP", "per-line z clipped at +-RESP_Z_CLIP in resp_z (unclipped twin kept)", "z"),
    _pa("Z_SIG", "reference candidates: DD_call != 0 or abs(DD_z) >= Z_SIG", "z"),
    _pa("REF_MAX", "reference members per drug-dose: the first REF_MAX candidates by abs(DD_z) desc, col asc",
        "genes"),
    _pa("REF_MIN_GENES", "a reference value needs this many members with a value in the line (gene and partners left "
        "out)", "genes"),
    _pa("REF_MEAN_MIN", "own reference used when its mean over lines is >= REF_MEAN_MIN; also the line-wide row rule",
        "z"),
    _pa("REF_OWN_SHARE", "own reference used when finite in more than this share of lines", "share"),
    _pa("REF_LINE_GENES", "line-wide responsiveness: drug-doses with >= REF_LINE_GENES members enter", "genes"),
    _pa("REF_LINE_FINITE_SHARE", "line-wide row mean taken when the row is finite in more than this share of lines",
        "share"),
    _pa("REF_LINE_DD", "line-wide responsiveness used only with >= REF_LINE_DD qualifying drug-doses", "drug-doses"),
    _pa("REF_LINE_DRUGS", "... from >= REF_LINE_DRUGS distinct drugs", "drugs"),
    _pa("REF_LINE_R", "... and split-half r over the two compound halves >= REF_LINE_R ...", "r"),
    _pa("REF_LINE_SD", "... or its SD over lines < REF_LINE_SD", "ratio"),
    _pa("LOW_FRAC", "low-count line of a gene: line_cpm < LOW_FRAC x pooled_cpm", "fraction"),
    _pa("OTHER_MEDIAN_FRAC", "other line of a gene: not low and line_cpm >= OTHER_MEDIAN_FRAC x median_line_cpm",
        "fraction"),
    _pa("VAR_FLOOR", "contrast: pooled within-side variance >= VAR_FLOOR x the row's variance over its used lines",
        "share"),
    _pa("PERMS", "label arrangements per line set when the set has more than PERMS + 1 arrangements",
        "arrangements"),
    _pa("REDRAW_MAX", "random arrangements equal to the observed one are redrawn up to this many rounds", "rounds"),
    _pa("NULL_MAX", "pooled-null values kept per (set, kind) (subsample)", "values"),
    _pa("TAIL_N", "pooled null: generalized-Pareto tail fitted to the TAIL_N largest values", "values"),
    _pa("TAIL_MIN_COUNT", "the tail is used where fewer than this many null values reach the statistic", "values"),
    _pa("TAIL_MIN_EXCESSES", "the tail is fitted only with this many positive excesses", "values"),
    _pa("TAIL_SHAPE_MAX", "fitted shape capped at this", "shape"),
    _pa("OWN_ALPHA", "guard: binomial P(X >= k) of the own exceedances under the pooled p below this",
        "probability"),
    _pa("DISTINCT_MIN", "guard: own permutation values with fewer than this share of distinct values", "share"),
    _pa("FEW_ARRANGEMENTS", "guard: fewer arrangements over the target's used lines than this", "arrangements"),
    _pa("ARR_CAP", "arrangement counts capped at this", "arrangements"),
    _pa("GC_MIN", "inflation factor needs this many finite T and null values (else 1)", "tests"),
    _pa("GC_SUBSAMPLE", "null values subsampled for the inflation factor", "values"),
    _pa("GC_SEED", "seed of that subsample (a constant)", "seed"),
    _pa("JACCARD_CO", "two low-count sets overlap when the Jaccard index of their low sides is >= this", "Jaccard"),
    _pa("N_RANDOM", "random line sets", "sets"),
    _pa("RANDOM_DRAWS", "candidate draws per random set", "draws"),
    _pa("RANDOM_PHI_MAX", "a random set is accepted when abs(phi) to every reference low-count set is below this",
        "abs(phi)"),
    _pa("RANDOM_REF_SIDE", "reference low-count sets for that rule: n_low >= this and n_other >= this", "lines"),
    _pa("NULL_CONTROL_SETS", "control sets drawn evenly over the overlap bins", "sets"),
    _pa("NULL_CONTROL_GENES", "control targets per control set", "genes"),
    _pa("NULL_BINS", "overlap bins of n_overlap_sets: <= 10, 11-50, 51-200, 201-600, > 600", "sets"),
    _pa("CARRY_Z2", "a slot carries the response contrast when its same-direction z^2 is >= this", "z^2"),
    _pa("LEVEL_PCS", "principal components of the baseline levels used as covariates", "components"),
    _pa("LEVEL_PC_MIN_GENES", "PCs from the genes used in every line when at least this many, else from every gene",
        "genes"),
    _pa("CAL_DOF_MIN", "calibration samples pairs (and genes) with dof >= this", "dof"),
    _pa("LEVEL_NULL_PAIRS", "level-pair calibration: pairs sampled", "pairs"),
    _pa("LEVEL_NULL_PERMS", "level-pair calibration: Freedman-Lane permutations per sampled pair", "permutations"),
    _pa("LEVEL_DD_NULL_GENES", "level-cells calibration: genes sampled", "genes"),
    _pa("LEVEL_DD_NULL_DD", "level-cells calibration: drug-doses sampled", "drug-doses"),
    _pa("LEVEL_DD_NULL_PERMS", "level-cells calibration: permutations per gene", "permutations"),
    _pa("LEVEL_CAL_MIN", "calibration factor computed only from this many null values (else 1)", "values"),
    _pa("LEVEL_CAL_PCT", "calibration factor = this percentile of null normal scores / norm.isf((1 - pct / 100) / 2)",
        "percentile"),
    _pa("R_CLIP", "r clipped at +-R_CLIP before t = r sqrt(dof / (1 - r^2))", "r"),
    _pa("LEVEL_DIR_BOOT", "p_r_diff: bootstrap resamples of lines for kappa", "resamples"),
    _pa("LEVEL_DIR_DRAWS", "p_r_diff: draws per grid value", "draws"),
    _pa("LEVEL_DIR_GRID", "p_r_diff: common strengths evaluated (linspace(0, 0.95, 20))", "abs(rho)"),
    _pa("RESP_BLOCK", "targets per compute block of a set test", "targets"),
    _pa("SET_BLOCK", "sets per block of the overlap products", "sets"),
    _pa("LEVEL_PAIR_BLOCK", "directed pairs per compute block", "pairs"),
    _pa("LEVEL_GENE_BLOCK", "genes per compute block of level_dd", "genes"),
    _pa("PAIR_ROW_GROUP_GENES", "genes per row group of level_pairs.parquet", "genes"),
    _pa("ROW_GROUP_ROWS", "most rows per row group of the set-test tables (whole sets per row group)", "rows"),
    _pa("THREADS", "workers over compute units", "threads"),
)
