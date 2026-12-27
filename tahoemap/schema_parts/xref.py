"""Schema part of package xref (50-reference-xref 3-8): the files of the xref stage (parts effects and crossref),
the axes and entities they add, the method parameters of the part modules, the label rules of the published-list,
pair and drug-name rules, and the reference/ and xref/ files each consumer reads through xref_registry."""

from tahoemap.schema import Axis, Col, Entity, FileSpec, PairRule, Param, readme_spec
from tahoemap.xref_registry import LabelRule, XrefPart, XrefUse

PACKAGE = "xref"
XR = "xref"
EF = "xref/effects"
CR = "xref/crossref"

# label rules of this package (1.2)
R_LIST = "symbol_match_published_list"
R_PROT = "proteasome_name_pattern"
R_NOISE = "noise_rna_name_pattern"
R_PSEUDO = "pseudogene_name_stem"
R_ONE_DIGIT = "pseudogene_one_digit_stem"
R_READTHROUGH = "readthrough_name_parts"
R_READ_SHARING = "read_sharing_name_rules"
R_SAME_NAME = "same_name_rule_drug_pair"
R_TARGET = "target_text_split"
R_NAME_KEYS = "drug_name_keys"
R_DE_COPY = "tahoe_de_copy_bytes"
# label rules of reference (registered in schema_parts/reference.py)
R_BRACKET, R_SALT, R_CATION = "name_without_bracket_suffix", "salt_words_removed", "cation_first"
R_GREEK, R_PARTS, R_CHEMBL = "greek_spelt", "combination_parts", "chembl_name_lookup"
R_HGNC, R_GTF_NAME, R_ENS = "hgnc_match_steps", "gtf_gene_name_match", "ensembl_id_choice"
R_SYMBOL, R_STRING = "symbol_tokens", "string_protein_placement"
_MODULE_RULES = (R_LIST, R_SYMBOL, R_HGNC, R_PROT)
_COORD_RULES = (R_HGNC, R_GTF_NAME, R_ENS)
_DRUG_RULES = (R_BRACKET, R_SALT, R_CATION, R_GREEK, R_PARTS, R_CHEMBL)
_TARGET_RULES = (R_TARGET, R_SYMBOL, R_HGNC) + _DRUG_RULES
_SET_RULES = (R_SYMBOL, R_HGNC)
_PAIR_RULES = (R_PSEUDO, R_HGNC, R_SYMBOL)

AXES = (
    Axis("xmodule", "xmodule", "", "xref module number (xref/effects/modules.parquet module_x): the published lists, "
         "then with --with-suite-lists the suite sets and the suite name patterns"),
    Axis("dt_test", "dt_test", "", "drug-target test number test = 2 class_id + direction "
         "(xref/crossref/drug_target_comparisons.parquet)"),
)
ENTITIES = (
    Entity("xmodule", f"{EF}/modules.parquet", "module_x", None, (), PACKAGE),
    Entity("dt_class", f"{CR}/drug_target_classes.parquet", "class_id", None, (), PACKAGE),
    Entity("dt_test", f"{CR}/drug_target_comparisons.parquet", "test", None, (), PACKAGE),
)


# ----------------------------------------------------------------------------- helpers
def _c(name, dtype, role, definition, **kw):
    return Col(name, dtype, role, definition, **kw)


def _x(name, dtype, definition, **kw):
    """An xref unit: a value copied from a source record, computed from a match to one, or computed from a list."""
    return Col(name, dtype, "xref", definition, **kw)


def _cols(name, definition, rule=()):
    return Col(name, "list<int32>", "xref", definition, entity="gene", label_rule=rule)


def _st(name, dtype, definition, **kw):
    return Col(name, dtype, "statistic", definition, **kw)


def _ds(name, dtype, definition, **kw):
    return Col(name, dtype, "design", definition, **kw)


def _rf(name, dtype, definition, **kw):
    return Col(name, dtype, "run_fact", definition, **kw)


def _fl(definition):
    return Col("flag_ids", "string", "flag", f"ids of the flags set at the row, ';'-joined (flags.ids_column): "
               f"{definition}")


def _k(name, dtype, entity, definition):
    return Col(name, dtype, "key", definition, entity=entity, order="asc")


def _kr(name, dtype, entity, definition, **kw):
    return Col(name, dtype, "key_ref", definition, entity=entity, **kw)


def _fs(path, definition, columns, **kw):
    return FileSpec(path=path, stage=XR, package=PACKAGE, kind=kw.pop("kind", "parquet"), definition=definition,
                    columns=tuple(columns), **kw)


def _arr(path, definition, rule=(), twin_of=""):
    return FileSpec(path=path, stage=XR, package=PACKAGE, kind="npy", definition=definition,
                    columns=(Col("value", "float32", "xref", definition, label_rule=rule, twin_of=twin_of),),
                    axes=("dd", "gene"))


def _parts_spec(stem, key, entity, when=""):
    return _fs(f"{CR}/{stem}_parts.json", f"row groups of the partitioned table {CR}/{stem}.parquet "
               "(common.PartWriter)", [
                   _ds("format", "int64", "sidecar format (1)"),
                   _ds("key", "string", f"the partition key column ('{key}')"),
                   _st("rows", "int64", "rows of the table"),
                   _st("row_groups", "json", "one record per row group, in file order"),
                   _st("row_groups.*", "json", "one row group: rows and key range"),
                   _st("row_groups.*.rows", "int64", "rows of the row group"),
                   _kr("row_groups.*.key_lo", "int64", entity, f"smallest {key} of the row group"),
                   _kr("row_groups.*.key_hi", "int64", entity, f"largest {key} of the row group")],
               kind="json", when=when)


def _part_info(prefix, rules):
    """The keys of a part's info dict (3.1), under prefix ('' for xref/<part>/info.json, 'parts.*.' in
    xref/info.json)."""
    p = prefix
    return [
        _ds(f"{p}part", "string", "the part name"),
        _ds(f"{p}part_version", "int64", "PART_VERSION of the part module"),
        _ds(f"{p}contract", "string", "CONTRACT of the part module"),
        _c(f"{p}options.with_suite_lists", "bool", "option_record", "--with-suite-lists in force",
           option="with_suite_lists"),
        _c(f"{p}options.with_tahoe_de", "bool", "option_record", "--with-tahoe-de in force", option="with_tahoe_de"),
        _rf(f"{p}options.memory_gb", "float64", "--memory-gb in force", nullable=True),
        _x(f"{p}rows", "json", "rows written per file of the part"),
        _x(f"{p}rows.*", "int64", "rows (tables) or values (arrays) of the file", label_rule=rules),
        _rf(f"{p}inputs_used", "json", "read status of each input: ok, absent, or error with the exception text"),
        _rf(f"{p}inputs_used.*", "string", "read status of one input"),
        _rf(f"{p}inputs_used.*.*", "string", "read status of one input whose path has an extension (the JSON key "
            "path splits '<path>.<extension>' at the dot)"),
        _st(f"{p}parameters", "json", "the part's method parameters in force (schema.parameters_record)"),
        _st(f"{p}parameters.*", "json", "one parameter value"),
        _st(f"{p}parameters.*.*", "json", "an element of a list or tuple parameter"),
        _st(f"{p}parameters.*.*.*", "json", "an element of a nested tuple parameter"),
        _c(f"{p}flag_thresholds", "json", "flag_record", "the flag thresholds in effect of the part's flags"),
        _c(f"{p}flag_thresholds.*.*", "float64", "flag_record", "a flag threshold in effect (flag id, name)",
           nullable=True),
        _c(f"{p}flags", "json", "flag_tally", "set positions per flag id of the part"),
        _c(f"{p}flags.*", "int64", "flag_tally", "positions where the flag is set"),
        _x(f"{p}counts", "json", "counts of the part's tables (named by their key)"),
        _x(f"{p}counts.*", "int64", "one count", label_rule=rules),
        _rf(f"{p}finished", "string", "time the part finished (UTC, ISO 8601)"),
        _rf(f"{p}minutes", "float64", "minutes the part ran"),
        _rf(f"{p}peak_rss_mb", "float64", "peak resident memory of the process (MB)", nullable=True),
        _rf(f"{p}temporaries_left", "list<string>", "temporary files that could not be removed"),
        _rf(f"{p}temporaries_left.*", "string", "one path"),
    ]


_EF_RULES = _MODULE_RULES + (R_NOISE,)
_CR_RULES = _TARGET_RULES + _COORD_RULES + _PAIR_RULES + (R_STRING, R_READ_SHARING, R_ONE_DIGIT, R_READTHROUGH,
                                                           R_SAME_NAME)

# ============================================================================= effects (4.3)
_MOD_KEY_REF = _kr("module_x", "int16", "xmodule", "xref module number (modules.parquet)")
_DD_ARR = {
    "DD_lfc": "pooled lfc of the module's summed-token column over the drug-dose's wells (core's DD_lfc applied to "
              "the module column)",
    "DD_lfc_W0": "the pooled lfc before the donor correction (core's DD_lfc_W0 of the module column)",
    "DD_lfc_raw": "the pooled lfc before the composition shift (core's DD_lfc_raw of the module column)",
    "DD_z": "pooled z of the module column (core's DD_z)",
    "DD_z_unscaled": "pooled z without the plate-dose scale factor (core's DD_z_unscaled)",
    "DD_log10_pup": "log10 of the upward p of the module's pooled z (core's DD_log10_pup)",
    "DD_log10_pdn": "log10 of the downward p of the module's pooled z (core's DD_log10_pdn)",
    "DD_log10_qup": "log10 of the BH q of DD_log10_pup over the drug-doses (core's DD_log10_qup)",
    "DD_log10_qdn": "log10 of the BH q of DD_log10_pdn over the drug-doses (core's DD_log10_qdn)",
}
_W_ARR = {
    "W1": "per-well median over lines of the module column's centred log CPM minus the composition shift (core's W1)",
    "W1_raw": "W1 without the composition shift (core's W1_raw)",
    "Z": "per-well z of the donor-corrected module column with the plate-dose scale (core's Z)",
    "Z_unscaled": "per-well z without the plate-dose scale factor (core's Z_unscaled)",
}
_CC = [("cc_slope_s", "float32", "slope of the S_PHASE module's pooled lfc in the Huber fit (NaN when not solved)"),
       ("cc_slope_g2m", "float32", "slope of the G2M_PHASE module's pooled lfc in the Huber fit (NaN when not solved)"),
       ("cc_intercept", "float32", "intercept of the Huber fit (NaN when not solved)"),
       ("cc_n_fit", "int32", "drug-doses with finite lfc, S and G2M values (every drug-dose, the vehicle included)"),
       ("cc_solved", "bool", "cc_n_fit >= CC_MIN_N and cc_cond < CC_COND_MAX"),
       ("cc_cond", "float32", "condition number of X'WX with the final weights, without the ridge"),
       ("cc_huber_scale", "float32", "1.4826 x median abs OLS residual (1.0 when not finite or <= 0)")]

EFFECTS = [
    _fs(f"{EF}/list_members.parquet", "one row per listed symbol of every list (published lists; with "
        "--with-suite-lists the suite sets and one row per token of a suite name pattern) with every token it reaches",
        [_x("list_id", "int16", "position of the list: published lists, then suite sets, then suite name patterns"),
         _x("member_index", "int32", "position of the symbol in the list's published then additions entries; pattern "
            "lists: position of the token in col order"),
         _x("list_name", "string", "name of the list as the file gives it"),
         _x("list_kind", "int8", "0 published list, 1 suite list, 2 suite name pattern"),
         _x("listed_symbol", "string", "the symbol as listed (pattern lists: the token's Tahoe symbol)",
            label_rule=(R_PROT,)),
         _x("is_addition", "bool", "the symbol is a later HGNC symbol recorded as an addition"),
         _x("addition_for", "string", "the published symbol the addition renames ('' otherwise)"),
         _cols("cols", "every token the symbol reaches, ascending", rule=_MODULE_RULES),
         Col("cols_matched_by", "list<int32>", "xref", "match code per token of cols: 0 Tahoe symbol, 1 HGNC "
             "approved symbol of the matched record, 2 previous symbol of exactly one approved record",
             label_rule=_MODULE_RULES)],
        keys=("list_id", "member_index"), row_rule=R_PROT),
    _fs(f"{EF}/modules.parquet", "one row per xref module (a list): its tokens", [
        _k("module_x", "int16", "xmodule", "xref module number"),
        _x("list_id", "int16", "list_members.parquet list_id"),
        _x("list_name", "string", "name of the list"),
        _x("list_kind", "int8", "0 published list, 1 suite list, 2 suite name pattern"),
        _x("source", "string", "the list's source text (suite lists: the suite-list label)"),
        _x("n_listed", "int16", "entries of the list (pattern lists: tokens matched)", label_rule=(R_PROT,)),
        _x("n_tokens", "int32", "distinct tokens of the module", label_rule=_MODULE_RULES),
        _cols("cols", "the module's distinct tokens, ascending", rule=_MODULE_RULES)],
        keys=("module_x",)),
    _fs(f"{EF}/module_drugdoses.parquet", "per (xref module, drug-dose): the drug-dose arrays of the module's "
        "summed-token column computed by core (atlas_core.token_set_effects); NaN for a module without tokens", [
            _kr("module_x", "int16", "xmodule", "xref module number"),
            _kr("dd", "int32", "dd", "drug-dose index"),
            *[_x(n, "float32", d, label_rule=_MODULE_RULES, nullable=True) for n, d in _DD_ARR.items()],
            _fl("dd_cc_module_lfc_abs_gt (published cell-cycle modules) and dd_module_nb_partner_same_sign")],
        keys=("module_x", "dd")),
    _fs(f"{EF}/module_wells.parquet", "per (xref module, well): the well arrays of the module's summed-token column "
        "(atlas_core.token_set_effects)", [
            _kr("module_x", "int16", "xmodule", "xref module number"),
            _kr("w", "int32", "well", "well index"),
            *[_x(n, "float32", d, label_rule=_MODULE_RULES, nullable=True) for n, d in _W_ARR.items()]],
        keys=("module_x", "w")),
    _fs(f"{EF}/genes.parquet", "one row per token: the cell-cycle fit of its pooled lfc on the S_PHASE and G2M_PHASE "
        "modules' pooled lfc (one Huber reweighting, every drug-dose with values), the same on DD_lfc_W0 (suffix "
        "_W0), and Pearson r of its well values with the two modules over non-vehicle wells", [
            _k("col", "int32", "gene", "gene index (atlas/effects/keys/genes.parquet col)"),
            *[_x(n, t, d, label_rule=_MODULE_RULES, nullable=t.startswith("float")) for n, t, d in _CC],
            *[_x(f"{n}_W0", t, f"{d}; from DD_lfc_W0 and the modules' DD_lfc_W0", label_rule=_MODULE_RULES,
                 nullable=t.startswith("float")) for n, t, d in _CC],
            _x("corr_with_s", "float32", "Pearson r of W2 of the token and Z_unscaled of the S_PHASE module over "
               "non-vehicle wells finite in both (NaN below 3 wells or without spread)", label_rule=_MODULE_RULES,
               nullable=True),
            _x("corr_with_g2m", "float32", "the same with the G2M_PHASE module", label_rule=_MODULE_RULES,
               nullable=True),
            _x("corr_n_wells", "int32", "wells used by corr_with_s", label_rule=_MODULE_RULES),
            _x("corr_with_s_W0", "float32", "Pearson r of W1 (before the position correction) of the token and W1 of "
               "the S_PHASE module over non-vehicle wells finite in both (NaN below 3 wells or without spread)",
               label_rule=_MODULE_RULES, nullable=True, twin_of="corr_with_s"),
            _x("corr_with_g2m_W0", "float32", "the same with the G2M_PHASE module", label_rule=_MODULE_RULES,
               nullable=True, twin_of="corr_with_g2m"),
            _fl("gene_symbol_matches_noise_rna_pattern (with --with-suite-lists)")],
        rows="G", keys=("col",)),
    _arr(f"{EF}/cc_pred.npy", "S x slope_S + G x slope_G at each drug-dose with finite module values, the slopes "
         "fitted without that drug-dose when it is in the fit (Sherman-Morrison with the final weights)",
         rule=_MODULE_RULES),
    _arr(f"{EF}/cc_share.npy", "min(abs(cc_pred) / abs(DD_lfc), 1) where they have one sign; 0 where the signs "
         "differ or DD_lfc is 0; NaN where either is not finite", rule=_MODULE_RULES),
    _arr(f"{EF}/cc_pred_W0.npy", "cc_pred of the fit on DD_lfc_W0 and the modules' DD_lfc_W0", rule=_MODULE_RULES,
         twin_of="cc_pred.npy"),
    _arr(f"{EF}/cc_share_W0.npy", "the share rule of cc_share on cc_pred_W0 and DD_lfc_W0", rule=_MODULE_RULES),
    _fs(f"{EF}/module_covariates.parquet", "per (graph module, xref module): Pearson r and Spearman rho of the graph "
        "module's pooled z and the xref module's pooled lfc over drug-doses with both finite, and the permutation "
        "null quantile of the largest r over graph modules", [
            _kr("module", "int32", "module", "graph module number (graph/modules.parquet)"),
            _kr("module_x", "int16", "xmodule", "xref module number"),
            _x("r", "float32", "Pearson r (NaN below 3 values or without spread)", label_rule=_MODULE_RULES,
               nullable=True),
            _x("rho", "float32", "Spearman rho, average ranks for ties (NaN below 3 values or without spread)",
               label_rule=_MODULE_RULES, nullable=True),
            _x("n_dd", "int32", "drug-doses used", label_rule=_MODULE_RULES),
            _x("null_max_r", "float32", "COV_NULL_Q quantile of the largest abs r over graph modules in COV_PERM "
               "permutations of the xref module's centred values (seed keys.label_free_seed('xref.module_covariates', "
               "n, COV_PERM, module_x))", label_rule=_MODULE_RULES, nullable=True)],
        keys=("module", "module_x")),
    _fs(f"{EF}/tahoe_pseudobulk_de/*", "bin", [Col("*", "string", "xref", "the bytes of Tahoe's pseudobulk "
                                                    "differential expression file, copied as given")],
        when="with_tahoe_de", required=False),
    _fs(f"{EF}/tahoe_pseudobulk_de_manifest.json", "the Tahoe pseudobulk DE files copied into "
        "tahoe_pseudobulk_de/ (a file beside the folder: a pattern of the folder holds every copied file)", [
        _x("files", "json", "per copied file (base name)"),
        _x("files.*.bytes", "int64", "bytes of the file", label_rule=(R_DE_COPY,)),
        _x("files.*.sha256", "string", "sha256 of the file", label_rule=(R_DE_COPY,)),
        _rf("files.*.source_path", "string", "the path it was copied from"),
        # a base name with an extension: the JSON key path splits '<name>.<extension>' at the dot
        _x("files.*.*.bytes", "int64", "bytes of a file whose base name has an extension", label_rule=(R_DE_COPY,)),
        _x("files.*.*.sha256", "string", "sha256 of a file whose base name has an extension",
           label_rule=(R_DE_COPY,)),
        _rf("files.*.*.source_path", "string", "the path a file whose base name has an extension was copied from")],
        kind="json", when="with_tahoe_de"),
    _fs(f"{EF}/info.json", "the effects part's records", _part_info("", _EF_RULES), kind="json"),
]

# ============================================================================= crossref (5.6)
_SIDED = (("chrom_lo", "chrom_hi"), ("start_lo", "start_hi"), ("end_lo", "end_hi"), ("strand_lo", "strand_hi"),
          ("pooled_cpm_lo", "pooled_cpm_hi"))
_PAIR_KEYS = [_kr("col_lo", "int32", "gene", "the lower token col of the pair"),
              _kr("col_hi", "int32", "gene", "the higher token col of the pair")]


def _side(n, dtype, what, **kw):
    return [_x(f"{n}_lo", dtype, f"{what} of col_lo", **kw), _x(f"{n}_hi", dtype, f"{what} of col_hi", **kw)]


_TAHOE_META = ("targets", "moa-broad", "moa-fine", "human-approved", "clinical-trials", "pubchem_cid")
_DRUG_COLS = [
    *[Col(m, "string", "xref", f"Tahoe drug metadata column {m} as given (reference/drugs.parquet)", entity="gene",
          label_field="symbol", key_list=", ") if m == "targets" else
      _x(m, "string", f"Tahoe drug metadata column {m} as given (reference/drugs.parquet)") for m in _TAHOE_META],
    _x("chembl_parent", "string", "ChEMBL parent molecule chosen by reference ('' none)", label_rule=_DRUG_RULES),
    _x("chembl_pref_name", "string", "its ChEMBL pref_name", label_rule=_DRUG_RULES),
    _x("moa_texts", "string", "distinct moa_text of the parent's ChEMBL records, code-point order, '|'-joined",
       label_rule=_DRUG_RULES),
    _x("action_types", "string", "distinct action_type of the parent's ChEMBL records, code-point order, '|'-joined",
       label_rule=_DRUG_RULES),
    _x("atc_codes", "string", "ATC codes of the parent (reference/chembl_molecules.parquet), as given",
       label_rule=_DRUG_RULES),
    _x("tahoe_targets", "string", "target_text_split of targets, ';'-joined", label_rule=(R_TARGET,)),
    _cols("tahoe_target_cols", "tokens of the Tahoe targets (symbol_tokens), ascending", rule=(R_TARGET, R_SYMBOL,
                                                                                               R_HGNC)),
    _x("chembl_human_targets", "string", "distinct HGNC symbols of the parent's records with human True, "
       "code-point order, ';'-joined", label_rule=_DRUG_RULES + (R_HGNC,)),
    _cols("chembl_human_target_cols", "tokens of chembl_human_targets (symbol_tokens), ascending",
          rule=_DRUG_RULES + (R_SYMBOL, R_HGNC)),
    _x("chembl_all_targets", "string", "every target symbol of the parent's records with its organism "
       "('symbol@organism'; the target pref_name where the record has no symbol), ';'-joined",
       label_rule=_DRUG_RULES + (R_HGNC,)),
    _x("n_nonhuman_targets", "int16", "records of the parent with human False", label_rule=_DRUG_RULES),
    _x("n_targets_both", "int16", "symbols in tahoe_targets and in chembl_human_targets", label_rule=_TARGET_RULES),
    _x("n_tahoe_only", "int16", "symbols only in tahoe_targets", label_rule=_TARGET_RULES),
    _x("n_chembl_only", "int16", "symbols only in chembl_human_targets", label_rule=_TARGET_RULES),
    _x("shared_hgnc_groups", "string", "HGNC gene groups (reference/genes.parquet gene_groups) holding a token of "
       "tahoe_targets and a token of chembl_human_targets, ';'-joined", label_rule=_TARGET_RULES),
    _x("n_chembl_records", "int16", "ChEMBL records of the parent", label_rule=_DRUG_RULES),
    _x("n_chembl_records_moa_unknown", "int16", "records whose moa_text, case-folded, equals 'unknown'",
       label_rule=_DRUG_RULES),
    _x("name_without_bracket_suffix", "string", "the drug label without a trailing bracketed group",
       label_rule=(R_BRACKET,), entity="drug", label_field="drug"),
    _x("salt_words_removed", "string", "the drug label without trailing salt words, upper case",
       label_rule=(R_SALT,), entity="drug", label_field="drug"),
]
_DT_RULES = _TARGET_RULES

CROSSREF = [
    _fs(f"{CR}/gene_pairs.parquet", "every unordered token pair of a PAIR_SOURCES table (relations: "
        "gene_relations col_a, col_b; comparisons: level_pairs col_x, col_y) once, with both tokens' coordinates "
        "(lower col first), distance, strand, the pooled CPM ratio of the 5' token, shared gene sets, STRING and "
        "Compara values and the HGNC pseudogene name rules", [
            *_PAIR_KEYS,
            _st("in_pair_source", "int8", "bit 0: a row of relations/gene_relations.parquet; bit 1: a row of "
                "comparisons/level_pairs.parquet"),
            *_side("chrom", "string", "GTF chromosome (reference/genes.parquet; '' none)", label_rule=_COORD_RULES),
            *_side("start", "int64", "GTF start as reference/genes.parquet gives it", label_rule=_COORD_RULES),
            *_side("end", "int64", "GTF end as reference/genes.parquet gives it", label_rule=_COORD_RULES),
            *_side("strand", "int8", "GTF strand 1, -1 (0 none)", label_rule=_COORD_RULES),
            _st("pooled_cpm_lo", "float32", "pooled CPM of col_lo (atlas/effects/genes.parquet)"),
            _st("pooled_cpm_hi", "float32", "pooled CPM of col_hi (atlas/effects/genes.parquet)"),
            _x("same_chrom", "bool", "both on one chromosome", label_rule=_COORD_RULES),
            _x("distance_bp", "int64", "max(0, max(start_lo, start_hi) - min(end_lo, end_hi)) on one chromosome, "
               "else -1", label_rule=_COORD_RULES),
            _x("same_strand", "bool", "same_chrom and equal non-zero strands", label_rule=_COORD_RULES),
            _x("five_prime_col", "int32", "on a shared + strand the token with the smaller start, on - the one with "
               "the larger end; col_lo at equal values; -1 when not on one chromosome and strand", entity="gene",
               label_rule=_COORD_RULES),
            _x("five_prime_tied", "bool", "the two values compared for five_prime_col are equal",
               label_rule=_COORD_RULES),
            _x("cpm_ratio_5p", "float32", "pooled_cpm of five_prime_col / max(pooled_cpm of the other, 1e-9) (NaN "
               "when five_prime_col is -1)", label_rule=_COORD_RULES, nullable=True),
            Col("shared_set_ids", "list<int32>", "xref", "every set_id of reference/gene_set_index.parquet holding "
                "both tokens, ascending", label_rule=_SET_RULES),
            _x("n_shared_sets", "int16", "sets holding both tokens", label_rule=_SET_RULES),
            _x("min_shared_set_n_present", "int32", "the smallest n_present of the shared sets (-1 none)",
               label_rule=_SET_RULES),
            _x("shared_hgnc_group", "bool", "a shared set has source hgnc_group", label_rule=_SET_RULES),
            _x("string_score", "int16", "largest STRING combined_score of a link between proteins placed on the two "
               "tokens (-1 none)", label_rule=(R_STRING,)),
            _x("string_n_protein_pairs", "int16", "STRING links between proteins placed on the two tokens",
               label_rule=(R_STRING,)),
            _x("shared_set_or_string_link", "bool", "n_shared_sets > 0 or string_score >= 0",
               label_rule=_SET_RULES + (R_STRING,)),
            _x("both_hgnc_matched", "bool", "both tokens have hgnc_matched_by >= 0", label_rule=(R_HGNC,)),
            _x("paralogue_identity_max", "float32", "largest max(identity_ab, identity_ba) of the Compara pairs "
               "linking the two tokens (NaN none)", nullable=True),
            _x("pseudogene_name_rule", "int8", "1: one token's HGNC symbol is <stem>P<digits> and the other's symbol "
               "is the stem; 3: one token's HGNC name is '<symbol> pseudogene ...' naming the other's symbol; 0 none "
               "(the lower code when both)", label_rule=_PAIR_RULES)],
        keys=("col_lo", "col_hi"), partition="col_lo", pairs=(PairRule("col_lo", "col_hi", sided=_SIDED),)),
    _parts_spec("gene_pairs", "col_lo", "gene"),
    _fs(f"{CR}/read_sharing_pairs.parquet", "every token pair linked by a Compara pair or by pseudogene name rule 1 "
        "or 3, whether or not it is a relations pair", [
            *_PAIR_KEYS,
            _x("paralogue_identity_max", "float32", "largest max(identity_ab, identity_ba) of the Compara pairs "
               "linking the two tokens (NaN none)", nullable=True),
            _x("homology_types", "string", "distinct Compara homology types of those pairs, '|'-joined"),
            _x("pseudogene_name_rule", "int8", "as gene_pairs.parquet pseudogene_name_rule", label_rule=_PAIR_RULES)],
        keys=("col_lo", "col_hi"), pairs=(PairRule("col_lo", "col_hi"),), row_rule=R_READ_SHARING),
    _fs(f"{CR}/suite_name_rule_gene_pairs.parquet", "suite list (suite_list:name_rules): every token pair for which "
        "the one-digit stem rule or the read-through name rule holds", [
            *_PAIR_KEYS,
            _x("pseudogene_one_digit_stem", "bool", "one token's HGNC symbol is a pseudogene stem of 5 or more "
               "characters plus one digit and the other's symbol is the stem plus another digit",
               label_rule=(R_ONE_DIGIT, R_HGNC, R_SYMBOL)),
            _x("readthrough_name_rule", "bool", "one token's HGNC locus type is readthrough and the '-' parts of its "
               "symbol include the other's symbol", label_rule=(R_READTHROUGH, R_HGNC, R_SYMBOL)),
            _fl("pair_pseudogene_or_readthrough_name_rule")],
        keys=("col_lo", "col_hi"), pairs=(PairRule("col_lo", "col_hi"),), row_rule=R_ONE_DIGIT,
        when="with_suite_lists"),
    _fs(f"{CR}/drugs.parquet", "one row per drug of the design: Tahoe's metadata as given and the ChEMBL parent's "
        "records side by side, with the comparison of the two target sets", [
            _k("drug_rank", "int32", "drug", "drug index (atlas/effects/keys/drugs.parquet drug_rank)"),
            Col("drug", "string", "label", "drug label", entity="drug", label_field="drug"),
            *_DRUG_COLS,
            _fl("drug flags of xref:crossref (with --with-suite-lists also the drug flags of the suite classes)")],
        rows="DR", keys=("drug_rank",)),
    _fs(f"{CR}/dds.parquet", "one row per drug-dose with its drug's columns of drugs.parquet", [
        _k("dd", "int32", "dd", "drug-dose index (atlas/effects/keys/dds.parquet dd)"),
        _kr("drug_rank", "int32", "drug", "drug index of the drug-dose"),
        *_DRUG_COLS,
        _fl("drug-dose flags of xref (dd_suite_class_translation with --with-suite-lists)")],
        rows="D", keys=("dd",)),
    _fs(f"{CR}/drug_pairs.parquet", "every ordered pair of distinct drug-doses (D x (D - 1) rows): design, "
        "annotation and count columns", [
            _k("dd", "int32", "dd", "first drug-dose"),
            _kr("dd_b", "int32", "dd", "second drug-dose"),
            _ds("same_drug", "bool", "equal drug_rank"),
            _x("same_chembl_parent", "bool", "both drugs have a ChEMBL parent and they are equal",
               label_rule=_DRUG_RULES),
            _x("same_molecule", "bool", "equal ChEMBL parents when both drugs have one; False otherwise",
               label_rule=_DRUG_RULES),
            _x("same_molecule_matched_by", "int8", "0 both drugs have a parent; -1 a drug without a parent",
               label_rule=_DRUG_RULES),
            _x("same_tahoe_moa_fine", "bool", "equal non-empty Tahoe moa-fine texts"),
            _x("n_shared_tahoe_targets", "int16", "symbols in both drugs' tahoe_targets", label_rule=(R_TARGET,)),
            _x("n_shared_chembl_human_targets", "int16", "symbols in both drugs' chembl_human_targets",
               label_rule=_DRUG_RULES + (R_HGNC,)),
            _ds("same_conc", "bool", "equal conc and unit (atlas/effects/drugdoses.parquet)"),
            _st("n_sig_a", "int32", "n_sig_genes of dd (atlas/effects/drugdoses.parquet)"),
            _st("n_sig_b", "int32", "n_sig_genes of dd_b"),
            _st("cos_pooled", "float32", "embed/drug_similarity.parquet cos_pooled at (dd, dd_b) (NaN where absent)",
                nullable=True),
            _st("nsig_ratio", "float32", "(max(n_sig_a, n_sig_b) + 1) / (min(n_sig_a, n_sig_b) + 1)")],
        keys=("dd", "dd_b"), partition="dd"),
    _parts_spec("drug_pairs", "dd", "dd"),
    _fs(f"{CR}/drug_target_members.parquet", "one row per (drug, source, action text, target symbol) of a drug's "
        "records: Tahoe (moa-fine and targets), ChEMBL (records of the chosen parent with a member target type and "
        "human True), and with --with-suite-lists the suite classes", [
            _kr("drug_rank", "int32", "drug", "drug index"),
            _x("member", "int16", "rank of the row among the drug's rows by (source, action text, symbol)",
               label_rule=_DT_RULES),
            _x("source", "int8", "0 Tahoe metadata, 1 ChEMBL record, 2 suite list"),
            _x("action_text", "string", "Tahoe moa-fine text, ChEMBL action_type or suite class key, as given",
               label_rule=_DT_RULES),
            _x("target_symbol", "string", "the target symbol", label_rule=_DT_RULES),
            _cols("target_cols", "tokens of the symbol (symbol_tokens), ascending", rule=_DT_RULES),
            _x("class_id", "int32", "the class of drug_target_classes.parquet", entity="dt_class",
               label_rule=_DT_RULES)],
        keys=("drug_rank", "member"), row_rule="xref"),
    _fs(f"{CR}/drug_target_classes.parquet", "one row per distinct (source, action text, target symbol) of "
        "drug_target_members", [
            Col("class_id", "int32", "xref", "rank by (source, action text, symbol) in code-point order",
                entity="dt_class", order="asc", label_rule=_DT_RULES),
            _x("source", "int8", "0 Tahoe, 1 ChEMBL, 2 suite list"),
            _x("action_text", "string", "the action text as given", label_rule=_DT_RULES),
            _x("target_symbol", "string", "the target symbol", label_rule=_DT_RULES),
            _x("n_compounds", "int16", "member drugs (N)", label_rule=_DT_RULES),
            Col("drug_ranks", "list<int32>", "xref", "member drugs, ascending", entity="drug", label_rule=_DT_RULES),
            _x("n_molecule_keys", "int16", "distinct salt_words_removed keys of the member drugs",
               label_rule=_DT_RULES + (R_SALT,)),
            _cols("target_cols", "tokens of the symbol (symbol_tokens), ascending", rule=_DT_RULES)],
        keys=("class_id",), row_rule="xref"),
    _fs(f"{CR}/drug_target_comparisons.parquet", "one row per (test, token): the top-j test of the class's member "
        "drugs among the screen's non-vehicle drugs ranked by their largest pooled z (up) or -z (down) over their "
        "drug-doses; BH q over every finite p of the table", [
            _x("test", "int32", "2 class_id + direction", entity="dt_test", label_rule=_DT_RULES),
            _kr("col", "int32", "gene", "gene index"),
            _x("class_id", "int32", "the class", entity="dt_class", label_rule=_DT_RULES),
            _x("direction", "int8", "0 up (DD_z), 1 down (-DD_z)"),
            _x("n_class", "int16", "member drugs N", label_rule=_DT_RULES),
            _x("n_compounds", "int16", "non-vehicle drugs of the screen nC"),
            _x("kk", "int16", "member drugs with a drug-dose called that way (DD_call +1 up, -1 down)",
               label_rule=_DT_RULES),
            _x("n_screen_moving", "int16", "drugs of the screen with a drug-dose called that way"),
            _x("j_best", "int16", "the first j at the smallest p_j (0 when N < 2)", label_rule=_DT_RULES),
            _x("m_best", "int16", "m_j at j_best: the rank of the j-th member (ties at the largest rank)",
               label_rule=_DT_RULES),
            _x("m_tied", "int16", "members sharing the rank m_best", label_rule=_DT_RULES),
            _x("log10_p", "float32", "log10 of p = min(1, (N - 1) min_j hypergeom.sf(j - 1, nC, m_j, N)) (NaN when "
               "N < 2)", label_rule=_DT_RULES, nullable=True),
            _x("log10_q", "float32", "log10 of the BH q over every finite p of the table", label_rule=_DT_RULES,
               nullable=True)],
        keys=("test", "col"), partition="test", row_rule="xref"),
    _parts_spec("drug_target_comparisons", "test", "dt_test"),
    _fs(f"{CR}/suite_drug_pairs.parquet", "suite list (suite_list:name_rules): name-rule columns of every ordered "
        "pair of distinct drug-doses", [
            _k("dd", "int32", "dd", "first drug-dose"),
            _kr("dd_b", "int32", "dd", "second drug-dose"),
            _x("same_name_without_bracket_suffix", "bool", "equal name_without_bracket_suffix of the two drugs",
               label_rule=(R_SAME_NAME, R_BRACKET)),
            _x("same_salt_words_removed", "bool", "equal salt_words_removed of the two drugs",
               label_rule=(R_SAME_NAME, R_SALT)),
            _x("same_molecule_name_rule", "bool", "equal ChEMBL parents when both drugs have one, else "
               "same_salt_words_removed", label_rule=(R_SAME_NAME, R_SALT) + _DRUG_RULES),
            _x("same_molecule_name_rule_matched_by", "int8", "0 ChEMBL parents, 1 name rule",
               label_rule=(R_SAME_NAME,) + _DRUG_RULES),
            _fl("dd_pair_same_bracket_base_cos_lt_nsig_ge, dd_pair_same_bracket_base_nsig_ratio_ge")],
        keys=("dd", "dd_b"), partition="dd", when="with_suite_lists"),
    _parts_spec("suite_drug_pairs", "dd", "dd", when="with_suite_lists"),
    _fs(f"{CR}/suite_drug_classes.parquet", "suite list (suite_list:drug_classes): one row per (drug, class, route) "
        "found by the rules of tahoemap/data/drug_classes.json; every membership kept", [
            _kr("drug_rank", "int32", "drug", "drug index"),
            _x("class_key", "string", "class key of drug_classes.json"),
            _x("route", "int8", "0 molecule_classes (salt_words_removed key), 1 the rules on ChEMBL records, 2 "
               "atc_rules, 3 tahoe_moa_classes (Tahoe moa-fine text; compared, not a membership), -1 a not_members "
               "entry of a class the drug is not in by a rule (a note row)", label_rule=_DRUG_RULES),
            _x("rule_index", "int16", "position of the rule in its list of the file (-1 for molecule_classes and "
               "tahoe_moa_classes)", label_rule=_DRUG_RULES),
            _x("matched_text", "string", "the key, record text, ATC code or moa-fine text matched",
               label_rule=_DRUG_RULES),
            _x("both_tubulin_rules", "bool", "the drug is in both tubulin classes", label_rule=_DRUG_RULES),
            _x("listed_not_member", "bool", "the drug's key is listed under not_members of the class",
               label_rule=(R_SALT,)),
            _x("not_member_text", "string", "the file's text of that not_members entry", label_rule=(R_SALT,)),
            _x("linked_target_note", "string", "linked_targets entries with a target in each source's set: "
               "'chembl -> tahoe', ';'-joined", label_rule=_TARGET_RULES)],
        keys=("drug_rank", "class_key", "route", "rule_index", "matched_text"), row_rule="xref",
        when="with_suite_lists"),
    _fs(f"{CR}/suite_class_index.parquet", "suite list: one row per class of drug_classes.json", [
        _x("class_index", "int16", "position of the class in the file"),
        _x("class_key", "string", "class key"),
        _x("label", "string", "the class label as given"),
        _x("effect", "string", "the class effect field as given"),
        _x("targets", "string", "the class targets (';'-joined list, or the regular expression)"),
        _x("source", "string", "the file's citation text")], keys=("class_index",), when="with_suite_lists"),
    _fs(f"{CR}/line_controls.parquet", "suite list: one row per entry of line_controls of control_sets.json", [
        _x("control_index", "int16", "position of the entry"),
        _x("name", "string", "entry name as given"),
        _x("line_rule", "string", "lines.rule as given"),
        _x("line_pattern", "string", "lines.pattern as given"),
        _x("drug_names", "string", "drugs.names as given, ';'-joined"),
        Col("drug_ranks", "list<int32>", "xref", "design drugs whose drug_name_keys meet a key of a listed name",
            entity="drug", label_rule=(R_NAME_KEYS, R_BRACKET)),
        _x("expect", "string", "expect as given"),
        _x("source", "string", "source as given")], keys=("control_index",), when="with_suite_lists"),
    _fs(f"{CR}/info.json", "the crossref part's records", _part_info("", _CR_RULES), kind="json"),
]

STAGE = [
    _fs(f"{XR}/info.json", "the xref stage's parts: the dict each part returned, the parts skipped", [
        _ds("version", "int64", "VERSION of tahoemap/xref.py"),
        _c("parts_requested", "list<string>", "option_record", "--xref-parts in force", option="xref_parts"),
        _c("parts_requested.*", "string", "option_record", "one part", option="xref_parts"),
        _ds("parts_skipped", "json", "requested parts not run, with the reason"),
        _ds("parts_skipped.*", "string", "the reason"),
        _ds("parts", "json", "per part run now or earlier: its record"),
        *_part_info("parts.*.", _EF_RULES + _CR_RULES)], kind="json"),
    readme_spec(XR, PACKAGE),
]

FILESPECS = EFFECTS + CROSSREF + STAGE


def _pa(module, name, definition, unit=""):
    return Param(name, XR, f"tahoemap.xref_parts.{module}", name, definition, unit, PACKAGE)


PARAMS = (
    _pa("effects", "CC_LISTS", "names of the two lists of gene_set_lists.json whose modules enter the cell-cycle "
        "fit"),
    _pa("effects", "CC_HUBER", "Huber cut in robust SDs of the OLS residuals (weights min(1, CC_HUBER sc / "
        "abs(R)))", "robust SD"),
    _pa("effects", "CC_RIDGE", "added to the diagonal of X'WX before solving"),
    _pa("effects", "CC_MIN_N", "drug-doses with a value needed for a fit (the 3 x 3 system)", "drug-doses"),
    _pa("effects", "CC_COND_MAX", "largest condition number of X'WX (without ridge) for which slopes are written"),
    _pa("effects", "CC_GENE_BLOCK", "tokens per block of the fit and the correlations (memory only: every "
        "column is computed on its own)", "tokens"),
    _pa("effects", "TSE_PLAN_GB", "memory of token_set_effects assumed by need_part when core gives no "
        "token_set_need", "GB"),
    _pa("crossref", "PAIR_SOURCES", "pair tables whose rows give the gene pairs: (name, path, column a, column b)"),
    _pa("crossref", "PAIR_BLOCK", "gene pairs per computation and write block (memory only)", "pairs"),
    _pa("crossref", "DT_MEMBER_TYPES", "ChEMBL target types whose genes form drug-target classes"),
    _pa("crossref", "DT_GENE_BLOCK", "tokens per block of the drug-target test", "tokens"),
    _pa("crossref", "DT_TESTS_PLAN", "tests assumed by need_part when reference/ is absent", "tests"),
    _pa("crossref", "PSEUDOGENE_NAME_STEM", "rule pseudogene_name_stem (default on; e1e107c tahoemap/relations.py:374, "
        "376, 428-439, 446-448): the regular expressions of rule 1 (HGNC symbol <stem>P<digits>) and rule 3 (HGNC "
        "name '<symbol> pseudogene ...', case ignored), applied to tokens of HGNC locus type 'pseudogene'"),
)

OPTIONS = ()
COMMANDS = ()

_EF_READS = ("atlas/effects/keys/*.parquet", "atlas/effects/wells.parquet", "atlas/effects/DD_lfc.npy",
             "atlas/effects/DD_lfc_W0.npy", "atlas/effects/W2.npy", "atlas/effects/W1.npy",
             "atlas/effects/drugdoses.parquet",
             "tables/flags/nb_touching_higher_doses_below.npy",
             "tables/flags/nb_touching_no_higher_dose_lower_below.npy",
             "tables/flags/nb_touching_partner_doses_below.npy", "graph/module_pooled_z.npy",
             "graph/modules.parquet", "reference/genes.parquet", "reference/hgnc_symbols.parquet",
             "data:gene_set_lists.json", "data:control_sets.json", "atlas/file_index.json")
_CR_READS = ("atlas/effects/keys/*.parquet", "atlas/effects/genes.parquet", "atlas/effects/drugdoses.parquet",
             "atlas/effects/DD_z.npy", "atlas/effects/DD_lfc.npy", "atlas/effects/DD_call.npy",
             "relations/gene_relations.parquet", "comparisons/level_pairs.parquet", "embed/drug_similarity.parquet",
             "reference/*.parquet", "data:drug_classes.json", "data:control_sets.json")

XREF_PARTS = (
    XrefPart("effects", PACKAGE, "tahoemap.xref_parts.effects", 1, reads=_EF_READS, writes=(f"{EF}/*",),
             options=("with_suite_lists", "with_tahoe_de", "memory_gb")),
    XrefPart("crossref", PACKAGE, "tahoemap.xref_parts.crossref", 2, reads=_CR_READS, writes=(f"{CR}/*",),
             options=("with_suite_lists", "memory_gb")),
)

XREF_USES = (
    XrefUse("tahoemap.xref", (f"{XR}/*",), ("*",)),
    XrefUse("tahoemap.xref_parts.effects", ("reference/genes.parquet", "reference/hgnc_symbols.parquet",
                                            EF, f"{EF}/*", "data:gene_set_lists.json", "data:control_sets.json"),
            ("*",)),
    XrefUse("tahoemap.xref_parts.crossref", ("reference/*", CR, f"{CR}/*", f"{EF}/*", "data:drug_classes.json",
                                             "data:control_sets.json"), ("*",)),
    XrefUse("tahoemap.mechanisms", ("reference/*", "data:drug_classes.json"), ("*",)),
    XrefUse("tahoemap.mechanisms_legacy", ("reference/*", "data:drug_classes.json"), ("*",)),
    XrefUse("tahoemap.surface_parts.xref", (EF, f"{EF}/*", CR, f"{CR}/*"), ("*",)),
)

LABEL_RULES = (
    LabelRule(R_LIST, "a listed symbol (upper case) to every token of symbol_tokens: Tahoe symbol (code 0), the "
              "token of the HGNC record with that approved symbol (1), the token of the one approved record listing "
              "it as a previous symbol when no record has it as approved symbol (2); every token kept", PACKAGE),
    LabelRule(R_PROT, "suite list: every token whose Tahoe symbol matches name_patterns.proteasome of "
              "control_sets.json, minus its exclude list", PACKAGE),
    LabelRule(R_NOISE, "suite list: a Tahoe symbol matching name_patterns.noise_rna of control_sets.json", PACKAGE),
    LabelRule(R_PSEUDO, "pair rules 1 and 3 on HGNC text: the symbol '<stem>P<digits>' (^(.+?)P[0-9]*$) with the "
              "other token's symbol equal to the stem; the HGNC name '<symbol> pseudogene ...' (^(\\S+) "
              "pseudogene\\b) naming the other token's symbol", PACKAGE),
    LabelRule(R_ONE_DIGIT, "suite list (suite_list:name_rules): a pseudogene stem of 5 or more characters ending in "
              "one digit (^(.{5,}?)([0-9])$) paired with the stem ending in another digit", PACKAGE),
    LabelRule(R_READTHROUGH, "suite list (suite_list:name_rules): a token with HGNC locus type readthrough paired "
              "with each token whose symbol is a '-' part of its symbol", PACKAGE),
    LabelRule(R_READ_SHARING, "the row set of read_sharing_pairs.parquet: Compara pairs plus the pairs of "
              "pseudogene_name_stem rules 1 and 3", PACKAGE),
    LabelRule(R_SAME_NAME, "suite list (suite_list:name_rules): two drug-doses whose drugs have equal "
              "name_without_bracket_suffix (resp. salt_words_removed) values", PACKAGE),
    LabelRule(R_TARGET, "Tahoe targets text split at ',', ';', '|', stripped, upper-cased, without '', 'NAN', "
              "'NONE', 'NA', '-'", PACKAGE),
    LabelRule(R_NAME_KEYS, "the keys a drug is found by: its label and name_without_bracket_suffix, lower case",
              PACKAGE),
    LabelRule(R_DE_COPY, "the Tahoe pseudobulk DE files are copied as the source writes them: their bytes and sha256 "
              "follow the drug, cell-line and gene labels they hold", PACKAGE),
)

LEGACY_MODULES = ("tahoemap.mechanisms_legacy",)
FLAG_UNIT_WRITERS = ("tahoemap.xref_parts.effects.write_flag_ids", "tahoemap.xref_parts.crossref.write_flag_ids")
# source field and key names holding a word of BANNED_WORDS (RX-C3): the ChEMBL record and drug_classes.json names
# read by the converted mechanisms module and the crossref part
SOURCE_IDENTIFIERS = ("mechanism_rules", "mechanism_of_action")
