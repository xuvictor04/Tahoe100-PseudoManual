"""Schema part of package validate-genotype (60-validate-genotype 1-3, 6): the files of the validate stage
(validation/), the files of the genotype part of the xref stage (xref/genotype/), the entities and axes they add
(vlist, vclass, organ, geno_unit, geno_def), the method parameters of tahoemap/validate.py and
tahoemap/xref_parts/genotype.py, the --truth option record, the genotype part slot, the reference/ and xref/ files each
consumer of the package reads, its label rules, and the header-only legacy units of the e1e107c validation files
(definitions starting 'legacy:')."""

from tahoemap.schema import Axis, Col, Entity, FileSpec, Option, PairRule, Param, readme_spec
from tahoemap.xref_registry import LabelRule, XrefPart, XrefUse

PACKAGE = "validate-genotype"
VD = "validation"
GT = "xref/genotype"
XR = "xref"

# label rules: this package's, and the rules of reference and xref its units depend on
R_JOIN = "line_metadata_join"
R_LINE_NAME = "line_name_exact"
R_HOTSPOT = "genotype_hotspot_names"
R_SYMBOL = "symbol_tokens"
R_LIST = "symbol_match_published_list"
R_PROT = "proteasome_name_pattern"
R_NAME_KEYS = "drug_name_keys"
R_BRACKET = "name_without_bracket_suffix"
_LIST_RULES = (R_SYMBOL, R_LIST, R_PROT)
_CLASS_RULES = (R_NAME_KEYS, R_BRACKET)        # the suite drug classes are matched by the drug's name keys
_JL = (R_JOIN, R_HOTSPOT)                      # the genotype rules: the line join and the suite hotspot names
KINDS = ("response", "baseline", "cells", "selectivity")
SOURCE_CODES = ("published", "hallmark", "reactome", "hgnc_group", "other", "suite")


# ----------------------------------------------------------------------------- helpers
def _c(name, dtype, role, definition, **kw):
    return Col(name, dtype, role, definition, **kw)


def _k(name, dtype, entity, definition):
    return Col(name, dtype, "key", definition, entity=entity, order="asc")


def _kr(name, dtype, entity, definition, **kw):
    return Col(name, dtype, "key_ref", definition, entity=entity, **kw)


def _kl(name, entity, definition, **kw):
    return Col(name, "list<int32>", "key_ref", definition, entity=entity, **kw)


def _x(name, dtype, definition, **kw):
    """An xref unit: computed from list membership, an annotation, an organ or a genotype record."""
    return Col(name, dtype, "xref", definition, **kw)


def _xk(name, dtype, entity, definition, **kw):
    """An xref unit holding keys of `entity` (RX-C5: mapped like a key_ref, lists compared as sorted sets): every
    value of it follows a cross-reference match, so variant R compares it as XREF_LABEL (CV1)."""
    return Col(name, dtype, "xref", definition, entity=entity, **kw)


def _xt(name, dtype, definition, **kw):
    """A tie mark of an order that a cross-reference decides (role xref for the same reason as _xk)."""
    return Col(name, dtype, "xref", definition, **kw)


def _st(name, dtype, definition, **kw):
    return Col(name, dtype, "statistic", definition, **kw)


def _ds(name, dtype, definition, **kw):
    return Col(name, dtype, "design", definition, **kw)


def _ti(name, dtype, definition, **kw):
    return Col(name, dtype, "tie", definition, **kw)


def _rf(name, dtype, definition, **kw):
    return Col(name, dtype, "run_fact", definition, **kw)


def _fl(name, dtype, definition, **kw):
    return Col(name, dtype, "flag", definition, **kw)


def _ft(name, dtype, definition, **kw):
    return Col(name, dtype, "flag_tally", definition, **kw)


def _fr(name, dtype, definition, **kw):
    return Col(name, dtype, "flag_record", definition, **kw)


def _vfs(path, definition, columns, **kw):
    return FileSpec(path=f"{VD}/{path}", stage="validate", package=PACKAGE, kind=kw.pop("kind", "parquet"),
                    definition=definition, columns=tuple(columns), **kw)


def _gfs(path, definition, columns, **kw):
    return FileSpec(path=f"{GT}/{path}", stage=XR, package=PACKAGE, kind=kw.pop("kind", "parquet"),
                    definition=definition, columns=tuple(columns), **kw)


def _varr(path, axes, dtype, definition, role="xref", twin_of="", rule=_LIST_RULES):
    """An array of the validate stage. `rule`: the label rules its values depend on (the list match: variants N and K
    rename the symbols the lists are matched by, so a difference there is RULE, contract 5.6.3)."""
    return FileSpec(path=f"{VD}/{path}", stage="validate", package=PACKAGE, kind="npy", definition=definition,
                    columns=(Col("value", dtype, role, definition, twin_of=f"{VD}/{twin_of}" if twin_of else "",
                                 label_rule=rule),),
                    axes=tuple(axes))


def _garr(path, axes, dtype, definition, twin_of=""):
    """An array of the genotype part: its unit rows follow the metadata join and, with --with-suite-lists, the
    hotspot rule (a renamed gene moves a kind-7 definition, and the unit order moves with it)."""
    return FileSpec(path=f"{GT}/{path}", stage=XR, package=PACKAGE, kind="npy", definition=definition,
                    columns=(Col("value", dtype, "xref", definition, twin_of=f"{GT}/{twin_of}" if twin_of else "",
                                 label_rule=(R_JOIN, R_HOTSPOT)),),
                    axes=tuple(axes))


def _with_rule(cols, rule):
    """The same columns with `rule` as their label_rule where they have none (a difference in them is then RULE in
    variants N and K, listed with the rule; contract 5.6.3, CV4)."""
    import dataclasses
    return [c if c.label_rule else dataclasses.replace(c, label_rule=rule) for c in cols]


def _parts_spec(fs, stem, key, entity, rule=None):
    """The sidecar of a partitioned table. `rule`: the table's row set follows that label rule (or "xref"), so the
    row counts and key ranges are xref units (they change with the match, as the table's rows do)."""
    def u(name, dtype, definition, ent=""):
        if rule is None:
            return (_kr(name, dtype, ent, definition) if ent else _st(name, dtype, definition))
        kw = {"label_rule": (rule,)} if rule != "xref" else {}
        return _xk(name, dtype, ent, definition, **kw) if ent else _x(name, dtype, definition, **kw)
    return fs(f"{stem}_parts.json", f"row groups of the partitioned table {stem}.parquet (common.PartWriter)", [
        _ds("format", "int64", "sidecar format (1)"),
        _ds("key", "string", f"the partition key column ('{key}')"),
        u("rows", "int64", "rows of the table"),
        u("row_groups", "json", "one record per row group, in file order"),
        u("row_groups.*", "json", "one row group: rows and key range"),
        u("row_groups.*.rows", "int64", "rows of the row group"),
        u("row_groups.*.key_lo", "int64", f"smallest {key} of the row group", entity),
        u("row_groups.*.key_hi", "int64", f"largest {key} of the row group", entity)], kind="json")


def _L(readers, rest="header only: the converted stage computes no value with this meaning (contract 7.2 (b))"):
    return f"legacy: {readers}; {rest}"


# ============================================================================= axes and entities (2.1, 3)
AXES = (
    Axis("vlist", "vlist", f"rows:{VD}/sets.parquet",
         "gene list index of the validate stage (validation/sets.parquet)"),
    Axis("vclass", "vclass", f"rows:{VD}/classes.parquet", "drug class index (validation/classes.parquet)"),
    Axis("organ", "organ", f"rows:{GT}/organs.parquet", "organ code (xref/genotype/organs.parquet)"),
    Axis("geno_unit", "geno_unit", f"rows:{GT}/units.parquet", "genotype test unit (xref/genotype/units.parquet)"),
    Axis("geno_def", "geno_def", f"rows:{GT}/definitions.parquet",
         "genotype definition (xref/genotype/definitions.parquet)"),
)
ENTITIES = (
    Entity("vlist", f"{VD}/sets.parquet", "vlist", None, (), PACKAGE),
    Entity("vclass", f"{VD}/classes.parquet", "vclass", None, (), PACKAGE),
    Entity("organ", f"{GT}/organs.parquet", "organ", None, (), PACKAGE),
    Entity("geno_unit", f"{GT}/units.parquet", "geno_unit", None, (), PACKAGE),
    Entity("geno_def", f"{GT}/definitions.parquet", "geno_def", "def_tie", (), PACKAGE),
)

# ============================================================================= validation/sets.parquet (2.4)
_MEMBER = "(label_rule symbol_tokens for source codes 1-4, symbol_match_published_list for 0 and 5)"
SETS_COLS = [
    _k("vlist", "int32", "vlist", "list index: position in the order (source_code, list_id, members_digest)"),
    _x("source", "string", "the source's name as the stage records it: published, hallmark, reactome, hgnc_group, "
       "the reference source text, or (only with --with-suite-lists) the name of the lists compiled for this suite"),
    _x("source_code", "int8", "0 published, 1 hallmark, 2 reactome, 3 hgnc_group, 4 other reference source, 5 a "
       "list compiled for this suite (only with --with-suite-lists)"),
    _x("list_id", "string", "identifier of the list in its source"),
    _x("list_name", "string", "name of the list in its source ('' when the source gives none)"),
    _x("citation", "string", "citation text of the source ('' when the source gives none)"),
    _x("n_listed", "int32", "symbols (or set size) the source lists"),
    _x("n_symbols_matched", "int32", f"listed names matched to at least one token {_MEMBER}", label_rule=_LIST_RULES),
    _x("n_symbols_multi", "int32", f"listed names matched to two or more tokens {_MEMBER}", label_rule=_LIST_RULES),
    _x("n_tokens", "int32", f"matched tokens {_MEMBER}", label_rule=_LIST_RULES),
    _x("n_in_space", "int32", "matched tokens with a finite embed/gene_unit row", label_rule=_LIST_RULES),
    _x("n_no_vector", "int32", "matched tokens without a finite embed/gene_unit row", label_rule=_LIST_RULES),
    _x("members_digest", "string", "blake2b (8 bytes, hex) of the sorted tie representatives of the matched tokens "
       "(int32 little-endian)", label_rule=_LIST_RULES),
    _x("mean_cos", "float32", "mean of the cosines of the n_in_space (n_in_space - 1) / 2 token pairs",
       nullable=True, label_rule=_LIST_RULES),
    _x("median_cos", "float32", "median of those cosines", nullable=True, label_rule=_LIST_RULES),
    _x("frac_pos", "float32", "share of those cosines > 0", nullable=True, label_rule=_LIST_RULES),
    _x("auroc_cos", "float32", "auroc(pair cosines, cosines of RANDOM_PAIRS random token pairs); ties count 1/2",
       nullable=True, label_rule=_LIST_RULES),
    _x("auroc_abs", "float32", "auroc(abs pair cosines, abs random-pair cosines)", nullable=True,
       label_rule=_LIST_RULES),
    _x("log10_p_random_cos", "float32", "log10((1 + #(null auroc_cos >= auroc_cos)) / (1 + NULL_SETS)) over "
       "NULL_SETS random token sets of the list's n_in_space", nullable=True, label_rule=_LIST_RULES),
    _x("log10_p_random_abs", "float32", "the same for auroc_abs", nullable=True, label_rule=_LIST_RULES),
    _x("mean_cos_half1", "float32", "(abs(sum v)^2 - sum abs(v)^2) / (n (n - 1)) over the list tokens with a finite "
       "gene_unit_half1 row", nullable=True, label_rule=_LIST_RULES),
    _x("mean_cos_half2", "float32", "the same on gene_unit_half2", nullable=True, label_rule=_LIST_RULES),
    _xk("top_module", "int32", "module", "module holding the most list tokens; the smallest module among equal "
        "counts; 0 when none", label_rule=_LIST_RULES),
    _x("top_module_n", "int32", "list tokens in top_module", label_rule=_LIST_RULES),
    _xt("top_module_n_tied", "int16", "modules with the same count as top_module (1 when alone)",
        label_rule=_LIST_RULES),
    _x("top_module_share", "float32", "top_module_n / n_in_space", nullable=True, label_rule=_LIST_RULES),
    _x("top_module_genome_share", "float32", "n_genes of top_module / n_v", nullable=True, label_rule=_LIST_RULES),
    _x("top_module_arm_share", "float32", "max(list tokens on arm_code 1, on arm_code -1) / top_module_n within "
       "top_module (1 for single-armed modules)", nullable=True, label_rule=_LIST_RULES),
    _x("n_dd_finite", "int32", "drug-doses with a finite set_dd_mean_z", label_rule=_LIST_RULES),
    _xk("dd_up", "list<int32>", "dd", "the first SET_TOP_DD drug-doses by set_dd_mean_z descending, ties by dd "
        "(keys.top_k; finite values only)", label_rule=_LIST_RULES),
    _xk("dd_down", "list<int32>", "dd", "the first SET_TOP_DD drug-doses by set_dd_mean_z ascending, ties by dd",
        label_rule=_LIST_RULES),
    _x("dd_up_mean_z", "list<float32>", "set_dd_mean_z at dd_up", label_rule=_LIST_RULES),
    _x("dd_down_mean_z", "list<float32>", "set_dd_mean_z at dd_down", label_rule=_LIST_RULES),
    _x("dd_up_mean_z_unscaled", "list<float32>", "set_dd_mean_z_unscaled at dd_up", label_rule=_LIST_RULES),
    _x("dd_down_mean_z_unscaled", "list<float32>", "set_dd_mean_z_unscaled at dd_down", label_rule=_LIST_RULES),
    _x("dd_up_cc_share", "list<float32>", "set_dd_cc_share at dd_up", label_rule=_LIST_RULES),
    _x("dd_down_cc_share", "list<float32>", "set_dd_cc_share at dd_down", label_rule=_LIST_RULES),
    _xt("dd_up_n_tied_beyond", "int32", "drug-doses after the last of dd_up with its set_dd_mean_z",
        label_rule=_LIST_RULES),
    _xt("dd_down_n_tied_beyond", "int32", "drug-doses after the last of dd_down with its set_dd_mean_z",
        label_rule=_LIST_RULES),
    _fl("dd_up_flags", "list<string>", "per drug-dose of dd_up: the dd-level flag ids of record set there "
        "(';'-joined, flags.ids_column)"),
    _fl("dd_down_flags", "list<string>", "per drug-dose of dd_down: the dd-level flag ids of record set there"),
    _ft("dd_up_n_flagged", "int8", "drug-doses of dd_up with at least one dd-level flag of record"),
    _ft("dd_down_n_flagged", "int8", "drug-doses of dd_down with at least one dd-level flag of record"),
    _x("rank_auroc_cos", "int32", "1-based rank by (auroc_cos descending, NaN last, members_digest)",
       label_rule=_LIST_RULES),
    _xt("rank_tie_group", "int32", "keys.sort_with_ties group over (auroc_cos, members_digest) (-1 when alone)",
        label_rule=_LIST_RULES),
    _xt("rank_tie_size", "int32", "size of that group (1 when alone)", label_rule=_LIST_RULES),
]

# ============================================================================= set_pairs, listed_pairs (2.6, 2.7)
_PAIR_STATS = [
    _x("mean_cross_cos", "float32", "(sum U over A \\ B) . (sum U over B \\ A) / (n_a n_b)", nullable=True,
       label_rule=_LIST_RULES),
    _x("mean_cross_cos_half1", "float32", "the same on gene_unit_half1 (tokens finite in the half)", nullable=True,
       label_rule=_LIST_RULES),
    _x("mean_cross_cos_half2", "float32", "the same on gene_unit_half2", nullable=True, label_rule=_LIST_RULES),
]
_PAIR_MAP = [
    _x("share_same_module", "float32", "cross pairs (a in A \\ B, b in B \\ A) with module(a) == module(b) > 0, / "
       "(n_a n_b)", nullable=True, label_rule=_LIST_RULES),
    _x("share_opposite_arms", "float32", "of those same-module pairs, the share in an arms_opposite module with "
       "arm_code(a) = -arm_code(b) (NaN when none)", nullable=True, label_rule=_LIST_RULES),
    _x("nodal_centroid_dist", "float32", "distance of the mean (x, y) of A \\ B and of B \\ A over tokens with finite "
       "coordinates / the map spread (sqrt of the summed variances of x and y over every token with finite "
       "coordinates)", nullable=True, label_rule=_LIST_RULES),
    _x("signed_centroid_dist", "float32", "the same on (xs, ys)", nullable=True, label_rule=_LIST_RULES),
]
SET_PAIRS_COLS = [
    _kr("vlist_a", "int32", "vlist", "the first list (vlist_a < vlist_b)", order="asc"),
    _kr("vlist_b", "int32", "vlist", "the second list", order="asc"),
    _x("n_shared", "int32", "matched tokens in both lists", label_rule=_LIST_RULES),
    _x("jaccard", "float32", "n_shared / matched tokens in either list (NaN when both are empty)", nullable=True,
       label_rule=_LIST_RULES),
    _x("n_a_excl", "int32", "space rows of A \\ B (shared tokens dropped from both lists)", label_rule=_LIST_RULES),
    _x("n_b_excl", "int32", "space rows of B \\ A", label_rule=_LIST_RULES),
    *_PAIR_STATS, *_PAIR_MAP,
]
LISTED_PAIRS_COLS = [
    _k("pair", "int16", "", "position of the pair in the suite file's opposite_pairs list"),
    _x("source", "string", "suite_list:control_sets"),
    _kr("vlist_a", "int32", "vlist", "the first list (-1 when absent)"),
    _kr("vlist_b", "int32", "vlist", "the second list (-1 when absent)"),
    _x("n_shared_dropped", "int32", "matched tokens in both lists (dropped from both)", label_rule=_LIST_RULES),
    _x("n_a", "int32", "space rows of A \\ B", label_rule=_LIST_RULES),
    _x("n_b", "int32", "space rows of B \\ A", label_rule=_LIST_RULES),
    _x("median_cross_cos", "float32", "median of the n_a n_b cross cosines", nullable=True, label_rule=_LIST_RULES),
    _x("frac_cross_neg", "float32", "share of cross cosines < 0", nullable=True, label_rule=_LIST_RULES),
    _x("auroc_anti", "float32", "auroc(-cross cosines, -random-pair cosines): P(cross cos < random-pair cos), ties "
       "1/2", nullable=True, label_rule=_LIST_RULES),
    *_PAIR_STATS,
    _x("within_cos_a", "float32", "mean pair cosine of A \\ B", nullable=True, label_rule=_LIST_RULES),
    _x("within_cos_b", "float32", "mean pair cosine of B \\ A", nullable=True, label_rule=_LIST_RULES),
    *_PAIR_MAP,
    _x("nodal_mixing", "float32", "map_mixing on (x, y): mean over both sides of (share of the MAP_MIX_K nearest "
       "tokens from the other list) / (other list's share of the n - 1 other tokens)", nullable=True,
       label_rule=_LIST_RULES),
    _x("signed_mixing", "float32", "map_mixing on (xs, ys)", nullable=True, label_rule=_LIST_RULES),
    _ti("n_tied_at_k", "int32", "tokens whose k-th nearest distance is shared by several tokens (slots shared "
        "fractionally)"),
]
# Entity of listed pairs: plain positions (no entity); the key column uses entity "" (a plain index)
LISTED_PAIRS_COLS[0] = _c("pair", "int16", "key", "position of the pair in the suite file's opposite_pairs list",
                          order="asc")

# ============================================================================= enrichment, arm tokens (2.8, 2.9)
ENRICH_COLS = [
    _kr("module", "int32", "module", "module", order="asc"),
    _st("arm_code", "int8", "0 every member, 1 / -1 an arm of an arms_opposite module"),
    _st("arm_pos", "int8", "0, 1, 2 for arm_code 0, 1, -1 (the row order)", order="asc"),
    _kr("vlist", "int32", "vlist", "list"),
    _st("n_unit", "int32", "members of the unit"),
    _x("n_list_in_space", "int32", "K_s: the list's n_in_space", label_rule=_LIST_RULES),
    _x("overlap", "int32", "O: tokens of both the unit and the list", label_rule=_LIST_RULES),
    _x("expected", "float64", "n_unit K_s / n_v (unrounded)", label_rule=_LIST_RULES),
    _x("fold", "float64", "overlap / expected", nullable=True, label_rule=_LIST_RULES),
    _x("log10_p", "float32", "hypergeom.logsf(O - 1, n_v, K_s, n_unit) / ln 10", label_rule=_LIST_RULES,
       order="asc"),
    _x("log10_q", "float32", "Benjamini-Hochberg (common.bh_log10) over every (unit, list) entry, O = 0 entries "
       "with log10_p 0 included", label_rule=_LIST_RULES),
    _kl("overlap_cols", "gene", "the shared tokens in graph member_order (abs axis_proj descending, col)",
        label_rule=_LIST_RULES),
    _x("overlap_n_read_sharing", "int32", "shared tokens in a read_sharing_pairs row with another shared token",
       label_rule=_LIST_RULES),
    _x("overlap_independent", "int32", "connected groups of the shared tokens under the read_sharing_pairs rows "
       "among them (a token without such a pair is its own group)", label_rule=_LIST_RULES),
    _x("members_digest", "string", "the list's members_digest", label_rule=_LIST_RULES, order="asc"),
    _ti("tie_group", "int32", "keys.sort_with_ties group over (module, arm_pos, log10_p, members_digest), within a "
        "group by vlist (-1 when alone)", label_rule=_LIST_RULES),
    _ti("tie_size", "int32", "size of that group", label_rule=_LIST_RULES),
]
ARM_COLS = [
    _kr("col", "int32", "gene", "the token", order="asc"),
    _kr("vlist", "int32", "vlist", "the list", order="asc"),
    _x("in_list", "bool", "the token is one of the list's tokens", label_rule=_LIST_RULES),
    _x("n_annotated", "int16", "|I|: tokens of the list in the unit except the token", label_rule=_LIST_RULES),
    _x("mean_cos", "float32", "U[g] . (sum U[I]) / n_annotated", nullable=True, label_rule=_LIST_RULES),
    _x("max_cos", "float32", "max over I of U[g] . U[i]", nullable=True, label_rule=_LIST_RULES),
    _x("mean_cos_half1", "float32", "the same as mean_cos on gene_unit_half1 (tokens finite in the half)",
       nullable=True, label_rule=_LIST_RULES),
    _x("mean_cos_half2", "float32", "the same on gene_unit_half2", nullable=True, label_rule=_LIST_RULES),
]

# ============================================================================= modules (2.10)
MODULES_COLS = [
    _k("module", "int32", "module", "module"),
    _st("n_genes", "int32", "members (graph/modules.parquet)"),
    _st("n_plus", "int32", "members on arm_code 1 (graph/modules.parquet)"),
    _st("n_minus", "int32", "members on arm_code -1 (graph/modules.parquet)"),
    _kr("top_plus", "string", "gene", "the first MOD_TOP_GENES members of arm_code 1 in graph member_order (abs "
        "axis_proj descending, col), ';'-joined", key_list=";"),
    _kr("top_minus", "string", "gene", "the first MOD_TOP_GENES members of arm_code -1 in graph member_order, "
        "';'-joined", key_list=";"),
    _ti("top_plus_n_tied_beyond", "int16", "members beyond the cut with the abs axis_proj of the last listed one"),
    _ti("top_minus_n_tied_beyond", "int16", "members beyond the cut with the abs axis_proj of the last listed one"),
    _ft("top_plus_n_flagged", "int8", "listed members with at least one gene-level flag of record"),
    _ft("top_minus_n_flagged", "int8", "listed members with at least one gene-level flag of record"),
]
for _s in SOURCE_CODES:
    MODULES_COLS += [
        _xk(f"best_{_s}_vlist", "int32", "vlist", f"the list of source {_s} with the smallest log10_p among the "
            "module's enrichment rows (ties: members_digest, then vlist); -1 when none", label_rule=_LIST_RULES),
        _x(f"best_{_s}_arm_code", "int8", "its unit's arm_code (0 when none)", label_rule=_LIST_RULES),
        _x(f"best_{_s}_overlap", "int32", "its overlap (0 when none)", label_rule=_LIST_RULES),
        _x(f"best_{_s}_fold", "float64", "its fold (NaN when none)", nullable=True, label_rule=_LIST_RULES),
        _x(f"best_{_s}_log10_p", "float32", "its log10 p (NaN when none)", nullable=True, label_rule=_LIST_RULES),
        _x(f"best_{_s}_log10_q", "float32", "its log10 q (NaN when none)", nullable=True, label_rule=_LIST_RULES),
        _xt(f"best_{_s}_n_tied", "int16", f"enrichment rows of source {_s} of the module with the same log10_p (0 "
            "when none)", label_rule=_LIST_RULES),
    ]
MODULES_COLS += [
    _x("n_lists_q_lt", "int32", "enrichment rows of the module with log10_q < log10(Q_CUT)", label_rule=_LIST_RULES),
    _x("n_read_sharing_members", "int32", "members in a read_sharing_pairs row with another member"),
    _x("n_read_sharing_groups", "int32", "connected groups (2 or more members) of those pairs"),
    _st("median_lines_not_low", "float32", "median over members of the lines where comparisons gene_line/side != 1",
        nullable=True),
    _st("n_core_lines", "int16", "lines where at least LINEAGE_CORE of the members have side != 1"),
    _kr("core_lines", "string", "line", "those lines, line ascending, ';'-joined", key_list=";"),
    _x("n_chry_members", "int32", "members whose reference chrom is Y or chrY"),
    _fl("flags", "string", "ids of the module flags set (flags.ids_column)"),
]
MODULE_ORGANS_COLS = [
    _kr("module", "int32", "module", "module", order="asc"),
    _kr("organ", "int16", "organ", "organ code", order="asc"),
    _x("k", "int16", "core lines of the module in the organ"),
    _x("n_core_known", "int16", "core lines with a recorded organ"),
    _x("b", "int16", "lines of the organ"),
    _x("n_known", "int16", "lines with a recorded organ"),
    _x("expected", "float32", "n_core_known b / n_known", nullable=True),
    _x("log10_p", "float32", "hypergeom.logsf(k - 1, n_known, b, n_core_known) / ln 10 (0 for k = 0)",
       nullable=True),
    _x("log10_q", "float32", "Benjamini-Hochberg over every row of the file", nullable=True),
]

# ============================================================================= unit x list tests (2.11)
_ULT = []
for _suf, _what in (("", "T"), ("_strat", "T_strat (the organ-stratified twin)"),
                    ("_unscaled", "T_unscaled (the uncorrected counterpart)")):
    _ULT += [
        _x(f"mean_T{_suf}", "float32", f"mean of {_what} over the list tokens with a finite value", nullable=True,
           label_rule=_LIST_RULES),
        _x(f"auroc_T{_suf}", "float32", f"(rank sum of the list tokens - n (n + 1) / 2) / (n (N_u - n)) of {_what}, "
           "average ranks", nullable=True, label_rule=_LIST_RULES),
        _x(f"log10_p{_suf}", "float32", "two-sided Mann-Whitney normal statistic with the tie-corrected variance "
           "(common.log10_p_from_z)", nullable=True, label_rule=_LIST_RULES),
        _x(f"log10_q{_suf}", "float32", "Benjamini-Hochberg over the rows of the row's family", nullable=True,
           label_rule=_LIST_RULES),
    ]
UNIT_LIST_COLS = [
    _kr("geno_unit", "int32", "geno_unit", "genotype unit", order="asc"),
    _kr("vlist", "int32", "vlist", "list", order="asc"),
    _x("family", "int8", "0 definition unit, 1 pseudo unit (the BH family)"),
    _x("n", "int32", "list tokens with a finite T", label_rule=_LIST_RULES),
    _x("n_other", "int32", "other tokens with a finite T", label_rule=_LIST_RULES),
    *_ULT[:4],
    _x("n_q_lt", "int32", "list tokens with log10_q_unit < log10(Q_CUT)", label_rule=_LIST_RULES),
    *_ULT[4:],
]

# ============================================================================= classes (2.12)
CLASSES_COLS = [
    _k("vclass", "int32", "vclass", "class index: position in (class_source, class_text) code-point order"),
    _x("class_source", "string", "source of the class text: moa-broad, moa-fine, chembl_moa_text, or (only with "
       "--with-suite-lists) the drug classes compiled for this suite"),
    _x("class_text", "string", "the class text as recorded"),
    _x("n_drugs", "int32", "drugs with the class"),
    _xk("drugs", "list<int32>", "drug", "those drugs, drug_rank ascending"),
    _x("n_dd", "int32", "non-vehicle drug-doses of those drugs"),
    _kr("suite_pair_vclass", "int32", "vclass", "with --with-suite-lists: the vclass the suite map pairs this class "
        "with (-1 none; -1 in every row without the option)"),
]
MODULE_CLASSES_COLS = [
    _kr("module", "int32", "module", "module", order="asc"),
    _kr("vclass", "int32", "vclass", "class", order="asc"),
    _x("n_dd", "int32", "n_c: class drug-doses with a finite module_pooled_z"),
    _x("n_in_top", "int16", "class drug-doses among the module's first MOD_TOP_DD by module_pooled_z descending"),
    _x("n_in_bottom", "int16", "class drug-doses among the module's first MOD_TOP_DD by module_pooled_z ascending"),
    _x("n_z_ge", "int32", "class drug-doses with z >= MOD_Z"),
    _x("n_z_le", "int32", "class drug-doses with z <= -MOD_Z"),
    _x("n_drugs_z_ge", "int32", "distinct drugs among the n_z_ge drug-doses"),
    _x("n_drugs_z_le", "int32", "distinct drugs among the n_z_le drug-doses"),
    _x("max_z", "float32", "largest z over the class drug-doses", nullable=True),
    _x("min_z", "float32", "smallest z over the class drug-doses", nullable=True),
    _x("mean_z", "float32", "mean z over the class drug-doses", nullable=True),
    _x("auroc_z", "float32", "auroc(z over the class, z over the other drug-doses); ties 1/2", nullable=True),
    _x("log10_p", "float32", "Mann-Whitney two-sided (tie-corrected normal statistic, common.log10_p_from_z)",
       nullable=True),
    _x("log10_q", "float32", "Benjamini-Hochberg over every row of the file", nullable=True),
    _x("max_z_unscaled", "float32", "max_z on module_pooled_z_unscaled", nullable=True),
    _x("min_z_unscaled", "float32", "min_z on module_pooled_z_unscaled", nullable=True),
    _x("mean_z_unscaled", "float32", "mean_z on module_pooled_z_unscaled", nullable=True),
    _x("auroc_z_unscaled", "float32", "auroc_z on module_pooled_z_unscaled", nullable=True),
    _x("log10_p_unscaled", "float32", "log10_p on module_pooled_z_unscaled", nullable=True),
    _ft("n_dd_flagged", "int32", "class drug-doses with z >= MOD_Z or z <= -MOD_Z and at least one dd-level flag of "
        "record"),
    _ti("top_n_tied_beyond", "int16", "keys.top_k n_tied_beyond of the module's top set"),
    _ti("bottom_n_tied_beyond", "int16", "keys.top_k n_tied_beyond of the module's bottom set"),
]
DRUG_CLASS_CHECK_COLS = [
    _kr("vclass", "int32", "vclass", "class", order="asc"),
    _c("subset", "int8", "key", "0 every non-vehicle drug-dose with a vector, 1 those with n_sig_genes >= min_active",
       order="asc"),
    _x("n_dd", "int32", "drug-doses of the class with a non-zero finite vector in the subset"),
    _x("n_drugs", "int32", "distinct drugs among them"),
    _x("n_pairs_within", "int32", "pairs of those drug-doses with same_molecule False"),
    _x("n_pairs_between", "int32", "pairs (class drug-dose, drug-dose of another class of the same source) with "
       "same_molecule False"),
    _x("mean_cos_within", "float32", "mean cosine of the within pairs", nullable=True),
    _x("mean_cos_between", "float32", "mean cosine of the between pairs", nullable=True),
    _x("auroc_within_vs_between", "float32", "auroc(within cosines, between cosines); ties 1/2", nullable=True),
    _x("mean_cos_within_unscaled", "float32", "mean_cos_within on drugdose_vectors_unscaled", nullable=True),
    _x("mean_cos_between_unscaled", "float32", "mean_cos_between on drugdose_vectors_unscaled", nullable=True),
    _x("auroc_within_vs_between_unscaled", "float32", "auroc_within_vs_between on drugdose_vectors_unscaled",
       nullable=True),
    _ft("n_dd_flagged", "int32", "drug-doses of the class with at least one dd-level flag of record"),
    _fl("flag_ids", "list<string>", "the dd-level flag ids of record set at a drug-dose of the class, registry order"),
    _ft("flag_id_counts", "list<int32>", "per id of flag_ids: drug-doses of the class with it"),
]

# ============================================================================= line controls (2.13)
LINE_CONTROLS_COLS = [
    _c("control", "int16", "key", "position of the control in the suite file", order="asc"),
    _x("control_name", "string", "the suite file's name text"),
    _x("source", "string", "suite_list:control_sets"),
    _x("line_rule", "string", "the control's line rule name as written in the suite file"),
    _kr("geno_def", "int32", "geno_def", "the genotype definition used (-1 for baseline_high and line_names)"),
    _kr("col", "int32", "gene", "baseline_high: the token (-1 otherwise; a rule matching several tokens writes one "
        "row per token, so the keys are (control, col, dd))", order="asc", label_rule=(R_SYMBOL,)),
    _kr("dd", "int32", "dd", "drug-dose of a drug the control names", order="asc",
        label_rule=(R_NAME_KEYS, R_BRACKET)),
    _x("n_group", "int16", "lines in the group", label_rule=(R_JOIN, R_LINE_NAME, R_SYMBOL)),
    _x("n_other", "int16", "other measured lines", label_rule=(R_JOIN, R_LINE_NAME, R_SYMBOL)),
    _x("auroc_sel_z", "float32", "auroc of sel_z of the group lines against the other measured lines; ties 1/2",
       nullable=True, label_rule=(R_JOIN, R_LINE_NAME, R_SYMBOL)),
    _x("log10_p_sel_z", "float32", "log10 of the permutation p (exact or Monte Carlo)", nullable=True,
       label_rule=(R_JOIN, R_LINE_NAME, R_SYMBOL)),
    _x("p_method", "int8", "0 exact enumeration, 1 Monte Carlo"),
    _x("n_perm", "int32", "arrangements used"),
    _x("auroc_sel_z_unscaled", "float32", "the same on sel_z_unscaled", nullable=True,
       label_rule=(R_JOIN, R_LINE_NAME, R_SYMBOL)),
    _x("log10_p_sel_z_unscaled", "float32", "the same on sel_z_unscaled", nullable=True,
       label_rule=(R_JOIN, R_LINE_NAME, R_SYMBOL)),
    _x("auroc_response", "float32", "auroc of response_strength", nullable=True,
       label_rule=(R_JOIN, R_LINE_NAME, R_SYMBOL)),
    _x("auroc_response_uncorrected", "float32", "auroc of response_strength_uncorrected", nullable=True,
       label_rule=(R_JOIN, R_LINE_NAME, R_SYMBOL)),
    _kl("top_lines", "line", "the first 5 group lines by sel_z descending, ties by line",
        label_rule=(R_JOIN, R_LINE_NAME, R_SYMBOL)),
    _ti("top_lines_n_tied_beyond", "int16", "keys.top_k n_tied_beyond"),
    _fl("flags", "list<string>", "dd-level flag ids of record set at dd"),
]

# ============================================================================= metrics.json, info.json (2.14, 2.16)
METRICS_COLS = [
    _ds("version", "int64", "VERSION of tahoemap/validate.py"),
    _x("lists", "json", "per source: n_lists, counts with their cut ({cut, k, n}), medians of auroc_cos / auroc_abs",
       label_rule=_LIST_RULES),
    _x("lists.*", "json", "one source's record", label_rule=_LIST_RULES),
    _x("lists.*.*", "json", "one number or count object of that source", label_rule=_LIST_RULES, nullable=True),
    _x("lists.*.*.*", "float64", "cut, k or n of a count object", label_rule=_LIST_RULES, nullable=True),
    _x("enrichment", "json", "enrichment rows and rows with log10_q < log10(Q_CUT) ({cut, k, n}); modules with a best "
       "list at q < Q_CUT per source", label_rule=_LIST_RULES),
    _x("enrichment.*", "json", "one number or count object", label_rule=_LIST_RULES, nullable=True),
    _x("enrichment.*.*", "json", "cut, k or n of a count object, or one source's record", label_rule=_LIST_RULES,
       nullable=True),
    _x("enrichment.*.*.*", "float64", "cut, k or n of a source's count object", label_rule=_LIST_RULES,
       nullable=True),
    _x("drug_class_check", "json", "per class source, subset (all, active) and vectors (scaled, unscaled): n_dd, "
       "n_pairs_same, n_pairs_other, auroc, mean cosines of same-class and other pairs", label_rule=_CLASS_RULES),
    _x("drug_class_check.*", "json", "one class source's record", label_rule=_CLASS_RULES),
    _x("drug_class_check.*.*", "json", "one subset and vector pair of that source", label_rule=_CLASS_RULES),
    _x("drug_class_check.*.*.*", "float64", "one number of that subset", nullable=True, label_rule=_CLASS_RULES),
    _x("genotype", "json", "units, testable units, pseudo units and per family the share of unit x gene response "
       "tests with log10_q_unit < log10(Q_CUT) ({cut, k, n})", label_rule=_JL),
    _x("genotype.*", "json", "one number or record", nullable=True, label_rule=_JL),
    _x("genotype.*.*", "json", "one family's count object", nullable=True, label_rule=_JL),
    _x("genotype.*.*.*", "float64", "cut, k or n of it", nullable=True, label_rule=_JL),
    _x("relations", "json", "relations pairs, and pairs by number of listed links (0, 1, 2 or more)"),
    _x("relations.*", "json", "one number or record", nullable=True),
    _x("relations.*.*", "int64", "pairs with that number of listed links", nullable=True),
    _st("comparisons", "json", "the counts of comparisons/controls.json (copied)"),
    _st("comparisons.*", "json", "one record of that file"),
    _st("comparisons.*.*", "json", "one record or list of it", nullable=True),
    _st("comparisons.*.*.*", "json", "one value or list of it", nullable=True),
    _st("comparisons.*.*.*.*", "json", "one value of a list", nullable=True),
    _st("comparisons_info", "json", "the records sets, families, level and level_dd of comparisons/info.json "
        "(copied)"),
    _st("comparisons_info.*", "json", "one record of that file", nullable=True),
    _st("comparisons_info.*.*", "json", "one value or record of it", nullable=True),
    _st("comparisons_info.*.*.*", "json", "one value or record of it", nullable=True),
    _st("comparisons_info.*.*.*.*", "json", "one value", nullable=True),
]
INFO_COLS = [
    _ds("version", "int64", "VERSION of tahoemap/validate.py"),
    _ds("contract", "string", "CONTRACT of tahoemap/validate.py"),
    _st("parameters", "json", "the stage's parameters (schema.parameters_record) and the read parameters Q_CUT, "
        "JACCARD_CO, min_active with their source path"),
    _st("parameters.*", "json", "one parameter value", nullable=True),
    _st("parameters.*.*", "json", "the value or the source path of a read parameter", nullable=True),
    _x("counts", "json", "lists per source, duplicate_list_ids, rows per file, enrichment_overlap_0, "
       "line_controls_no_drug", label_rule=_LIST_RULES),
    _x("counts.*", "json", "one count or record", label_rule=_LIST_RULES, nullable=True),
    _x("counts.*.*", "json", "one count of that record (a file name with an extension splits at its dot)",
       label_rule=_LIST_RULES, nullable=True),
    _x("counts.*.*.*", "int64", "rows of a file whose name holds a dot", label_rule=_LIST_RULES),
    _x("nan_counts", "json", "values not computable (NaN) per unit"),
    _x("nan_counts.*", "json", "NaN values of one unit (a unit name with an extension splits at its dot)",
       label_rule=_LIST_RULES, nullable=True),
    _x("nan_counts.*.*", "int64", "NaN values of a unit whose name holds a dot", label_rule=_LIST_RULES),
    _x("inputs_missing", "json", "optional inputs absent: path and the units written empty"),
    _x("inputs_missing.*", "json", "one absent input"),
    _x("inputs_missing.*.*", "json", "its path or its units", nullable=True),
    _x("inputs_missing.*.*.*", "string", "one unit written empty"),
    _x("cc_share_w0_pred", "string", "the prediction array used for set_dd_cc_share_w0 (xref/effects/cc_pred_W0.npy, "
       "or '' when absent)"),
    _c("with_suite_lists", "bool", "option_record", "--with-suite-lists in force", option="with_suite_lists"),
    _c("flag_thresholds", "json", "flag_record", "the flag thresholds in effect of the stage's flags"),
    _c("flag_thresholds.*", "json", "flag_record", "the thresholds of one flag"),
    _c("flag_thresholds.*.*", "float64", "flag_record", "one threshold in effect", nullable=True),
    _c("flag_tallies", "json", "flag_tally", "set positions per flag id of the stage"),
    _c("flag_tallies.*", "int64", "flag_tally", "positions where that flag is set"),
    _rf("minutes", "float64", "minutes the stage ran"),
    _rf("peak_rss_mb", "float64", "peak resident memory of the process (MB)", nullable=True),
    _rf("temporaries_left", "json", "temporary files that could not be removed"),
    _rf("temporaries_left.*", "string", "one path"),
]

# ============================================================================= report (2.15)
# the report's xref spans: a line starting "Cross-reference:" and a whole Markdown table whose first column is an
# Xref column (its rows follow a cross-reference match: the lists, classes and genotype units read, 2.15)
REPORT_MARKS = dict(text_rule="labels_mapped",
                    xref_text_marks=(r"(?m)^Cross-reference:.*$", r"(?m)^\| Xref [^\n]*\n(?:\|[^\n]*\n)+",
                                     r"(?m)^Flags: drug-doses by dd-level flag id of record:.*$"),
                    flag_text_marks=(r"(?m)^Flags:.*$",),
                    text_label_rules=(R_SYMBOL, R_LIST, R_PROT, R_JOIN))

# ============================================================================= legacy units (2.18)
_LEG_READERS = {
    "control_sets.csv": "vault, query, explorer",
    "opposite_pairs.csv": "vault, explorer",
    "module_enrichment.csv": "vault, html_map, query, explorer",
    "module_labels.csv": "vault, html_map, query, explorer",
    "drug_moa.csv": "vault, explorer",
    "novel_edges.csv": "vault, query, explorer",
    "novel_members.csv": "vault, query, explorer",
    "line_controls.csv": "vault, explorer",
}
# the e1e107c headers (written by tahoemap/validate.py at e1e107c on the seed-0 fixture)
LEGACY_HEADERS = {
    "control_sets.csv": ("source", "set", "label", "note", "n_listed", "n_found", "n_in_space", "mean_cos",
        "median_cos", "frac_pos", "auroc_cos", "auroc_abs", "p_random_sets_cos", "p_random_sets_abs",
        "mean_cos_half1", "mean_cos_half2", "top_module", "top_module_share", "top_module_genome_share",
        "top_module_arm_share", "best_dd_up", "best_dd_down", "best_dd_up_n_alert", "best_dd_down_n_alert",
        "best_dd_up_without_tl"),
    "drug_moa.csv": ("class_source", "class", "moa_fine", "n_drugs", "drugs", "n_drugs_flagged_dose",
        "n_drugs_no_trustworthy_dose", "n_pairs", "mean_cos_within", "mean_cos_to_other_classes",
        "auroc_within_vs_other"),
    "line_controls.csv": ("control", "dd", "drug", "dose", "group_lines_measured", "group_lines", "auroc", "p",
        "auroc_response_strength", "p_response_strength", "group_lines_with_response_strength", "top_lines",
        "selective_lines", "flags", "note"),
    "module_enrichment.csv": ("module", "arm", "n_unit", "source", "set", "set_label", "n_set", "overlap",
        "expected", "fold", "p", "q", "genes"),
    "module_labels.csv": ("module", "n_genes", "n_plus", "n_minus", "label", "label_source", "label_display",
        "label_alert", "label_weak", "label_weak_why", "set_label", "label_set", "label_arm", "label_overlap",
        "label_independent_overlap", "label_n_set", "label_fold", "label_p", "label_q", "plus_label", "plus_set",
        "plus_q", "minus_label", "minus_set", "minus_q", "label_drugs", "drivers_up_class", "drivers_up_drugs",
        "drivers_up_source", "drivers_down_class", "drivers_down_drugs", "drivers_down_source",
        "drivers_class_modules", "lineage_label", "median_lines_expressing", "lines_core", "lineage_organs",
        "chrY_genes", "read_sharing_genes", "read_sharing_n", "covariate_tag", "top_plus", "top_minus"),
    "novel_edges.csv": ("col_a", "symbol_a", "name_a", "module_a", "arm_a", "col_b", "symbol_b", "name_b",
        "module_b", "arm_b", "same_module", "cos", "cos_half1", "cos_half2", "evidence", "fdr", "same_chrom",
        "distance_bp", "n_lines_a", "n_lines_b", "lines_shared", "lines_jaccard", "lineage_pair", "lineage_p",
        "read_sharing", "read_sharing_risk", "alert"),
    "novel_members.csv": ("col", "symbol", "name", "module", "arm", "source", "set", "set_label", "set_q",
        "n_annotated_in_arm", "n_arm", "mean_cos", "max_cos", "mean_cos_half1", "mean_cos_half2", "n_reference_sets",
        "alert"),
    "opposite_pairs.csv": ("source", "a", "b", "note", "n_a", "n_b", "n_shared_dropped", "mean_cross_cos",
        "median_cross_cos", "frac_cross_neg", "auroc_anti", "mean_cross_cos_half1", "mean_cross_cos_half2",
        "within_cos_a", "within_cos_b", "share_same_module", "random_same_module",
        "share_opposite_arms_in_same_module", "nodal_centroid_dist", "signed_centroid_dist", "nodal_mixing",
        "signed_mixing", "reading"),
}


def _legacy_specs():
    out = []
    for name, readers in _LEG_READERS.items():
        cols = LEGACY_HEADERS.get(name, ())
        out.append(_vfs(name, _L(readers), [_x(c, "string", _L(readers, "header only (no rows)")) for c in cols],
                        kind="csv"))
    return out


# ============================================================================= genotype part (3)
RECORDS_COLS = [
    _kr("line", "int32", "line", "joined line (-1 none)", label_rule=_JL, order="asc"),
    _ti("line_tie", "int32", "= line (the tie group of the line's records)"),
    _x("matched_by", "int8", "1 Cellosaurus id, 2 cell name, 0 none", label_rule=_JL),
    _x("record_digest", "string", "blake2b (8 bytes, hex) of the seven recorded fields joined by U+001F",
       label_rule=_JL, order="asc"),
    _x("n_identical", "int16", "records of the line with the same digest", label_rule=_JL),
    _c("meta_cell_name", "string", "label", "the record's cell name field as recorded", entity="line",
       label_field="cell_name"),
    _c("meta_cellosaurus_id", "string", "label", "the record's Cellosaurus id field as recorded", entity="line",
       label_field="cellosaurus_id"),
    _c("meta_depmap_id", "string", "label", "the record's DepMap id field as recorded", entity="line",
       label_field="depmap_id"),
    _x("organ", "string", "the organ field as recorded (cell_line:0; '' when empty)"),
    _x("rec_gene", "string", "the gene field as recorded (cell_line:1)", entity="gene", label_field="symbol"),
    _x("rec_zygosity", "string", "the zygosity field as recorded (cell_line:2)"),
    _x("rec_variant_type", "string", "the variant type field as recorded (cell_line:3)"),
    _x("rec_change", "string", "the protein or cDNA change field as recorded (cell_line:4)"),
    _x("rec_infer_dm", "string", "the inferred effect field as recorded (cell_line:5)"),
    _x("rec_gene_type_dm", "string", "the gene type field as recorded (cell_line:6)"),
    Col("cols", "list<int32>", "xref", "tokens of rec_gene (symbol_tokens)", entity="gene", label_rule=(R_SYMBOL,)),
]
LINES_COLS = [
    _k("line", "int32", "line", "line"),
    _x("recorded", "bool", "the line has at least one joined record", label_rule=_JL),
    _x("n_records", "int16", "joined records", label_rule=_JL),
    _x("n_genes_recorded", "int16", "distinct non-empty rec_gene texts of the joined records", label_rule=_JL),
    _x("organ", "string", "the organ text of its records ('' when none, or when they disagree)", label_rule=_JL),
    _x("n_organ_texts", "int8", "distinct non-empty organ texts of its records", label_rule=_JL),
    _kr("organ_code", "int16", "organ", "organ code (-1 none)", label_rule=_JL),
    _fl("flags", "string", "ids of the line-level flags of the part set (flags.ids_column)"),
]
ORGANS_COLS = [
    _k("organ", "int16", "organ", "position in the order of each organ's smallest line key"),
    _x("organ_text", "string", "the organ text as recorded"),
    _x("n_lines", "int16", "lines of the organ", label_rule=_JL),
    _kl("lines", "line", "those lines, ascending", label_rule=_JL),
]
_SD = "(gene_text, kind, value) rule of 3.4"
DEFS_COLS = [
    _k("geno_def", "int32", "geno_def", "definition index: position in (n_alt, n_cmp, alt line keys, cmp line keys, "
       "kind, value text, gene text)"),
    _ti("def_tie", "int32", "the definition's geno_unit (definitions of one line partition form a tie group)"),
    _kr("geno_unit", "int32", "geno_unit", "the unit with the same (alt, cmp)", label_rule=_JL),
    _x("gene_text", "string", "the gene text as recorded", entity="gene", label_field="symbol"),
    Col("cols", "list<int32>", "xref", "tokens of gene_text (symbol_tokens)", entity="gene", label_rule=(R_SYMBOL,)),
    _x("kind", "int8", "0 any record, 1 inferred effect, 2 variant type, 3 zygosity, 4 change, 5 codon of a "
       "substitution, 6 gene type, 7 suite hotspot"),
    _x("value_text", "string", "the recorded value ('' for kind 0)"),
    _x("source", "string", "cell_line_metadata, or (only with --with-suite-lists, kind 7) the name of the hotspot "
       "list compiled for this suite"),
    _x("n_alt", "int16", "lines with a record of the gene matching the rule", label_rule=_JL),
    _x("n_cmp", "int16", "recorded lines with no record of the gene", label_rule=_JL),
    _x("n_neither", "int16", "recorded lines with a record of the gene not matching the rule", label_rule=_JL),
    _kl("alt_lines", "line", "the alt side, line ascending", label_rule=_JL),
    _kl("cmp_lines", "line", "the cmp side, line ascending", label_rule=_JL),
    _x("n_alt_organs", "int16", "distinct organ codes among alt lines", label_rule=_JL),
    _x("max_jaccard_other", "float32", "largest Jaccard index of alt with the alt lines of the kind-0 definition of "
       "another gene (over all lines)", nullable=True, label_rule=_JL),
    _x("min_phi_other", "float32", "smallest phi of (alt vs cmp) with another gene's kind-0 (alt vs cmp) over the "
       "lines both compare (at least ANTI_MIN_LINES)", nullable=True, label_rule=_JL),
    _kr("max_jaccard_def", "int32", "geno_def", "the definition reaching max_jaccard_other (smallest geno_def on "
        "ties; -1 none)", label_rule=_JL),
    _kr("min_phi_def", "int32", "geno_def", "the definition reaching min_phi_other (-1 none)", label_rule=_JL),
    _ti("n_tied_jaccard", "int16", "definitions sharing max_jaccard_other"),
    _ti("n_tied_phi", "int16", "definitions sharing min_phi_other"),
    _x("x_low_alt", "list<float32>", "per token of cols: share of alt lines where comparisons gene_line/side == 1",
       label_rule=(R_SYMBOL, R_JOIN)),
    _x("x_kept_cmp", "list<float32>", "per token of cols: share of cmp lines where comparisons gene_line/side != 1",
       label_rule=(R_SYMBOL, R_JOIN)),
    _fr("n_alt_heavy", "int16", "alt lines with n_genes_recorded >= the line_gene_records_ge threshold"),
    _fr("n_cmp_heavy", "int16", "cmp lines with n_genes_recorded >= the line_gene_records_ge threshold"),
    _fl("flags", "string", "ids of the definition-level flags set (flags.ids_column)"),
]
UNITS_COLS = [
    _k("geno_unit", "int32", "geno_unit", "unit index: position in (unit_class, n_alt, n_cmp, alt line keys, cmp "
       "line keys)"),
    _x("unit_class", "int8", "0 definition unit, 1 pseudo unit"),
    _x("n_alt", "int16", "lines of the alt side", label_rule=_JL),
    _x("n_cmp", "int16", "lines of the cmp side", label_rule=_JL),
    _kl("alt_lines", "line", "the alt side, line ascending", label_rule=_JL),
    _kl("cmp_lines", "line", "the cmp side, line ascending", label_rule=_JL),
    _x("testable", "bool", "both sides hold at least 2 lines", label_rule=_JL),
    _x("n_defs", "int16", "definitions with this partition (0 for pseudo units)", label_rule=_JL),
    _kr("first_def", "int32", "geno_def", "the smallest of them (-1 for pseudo units)", label_rule=_JL),
    _x("pseudo_draw", "int16", "pseudo units: the draw used (-1 for definition units)", label_rule=_JL),
    _x("accepted", "bool", "pseudo units: the draw met both phi rules (False for definition units)", label_rule=_JL),
    _x("max_abs_phi", "float32", "pseudo units: the draw's largest abs(phi) (NaN for definition units)",
       nullable=True, label_rule=_JL),
    _x("n_strata", "int16", "organ strata among the unit's lines", label_rule=_JL),
    _fr("n_alt_heavy", "int16", "alt lines with n_genes_recorded >= the line_gene_records_ge threshold"),
    _fr("n_cmp_heavy", "int16", "cmp lines with n_genes_recorded >= the line_gene_records_ge threshold"),
    _kr("cset_best", "int32", "cset", "comparisons low-count set whose low side has the largest Jaccard with alt "
        "(ties: smallest cset; -1 none)", label_rule=_JL),
    _x("cset_best_jaccard", "float32", "that Jaccard (NaN none)", nullable=True, label_rule=_JL),
    _ti("cset_n_tied", "int16", "low-count sets sharing that Jaccard"),
    _x("n_csets_jaccard_ge", "int32", "low-count sets with Jaccard >= JACCARD_CO with alt", label_rule=_JL),
]
for _kind in KINDS:
    UNITS_COLS += [_x(f"n_q_lt_{_kind}", "int32", f"{_kind} rows of the unit with log10_q < log10(Q_CUT)",
                      label_rule=_JL),
                   _x(f"n_q_lt_{_kind}_strat", "int32", f"{_kind} rows of the unit with log10_q_strat < "
                      "log10(Q_CUT)", label_rule=_JL)]
UNITS_COLS += [_fl("flags", "string", "ids of the unit-level flags set (flags.ids_column)")]

_ARR_DEF = {
    "D": "contrast of the kind's values (other minus low: cmp minus alt) over the lines with a finite value",
    "D_uncorrected": "the same of the uncorrected values",
    "n_alt_used": "alt lines with a finite value",
    "n_cmp_used": "cmp lines with a finite value",
    "T": "T_unscaled / lambda",
    "T_unscaled": "(stat_0 - mean) / SD of the statistic over the arrangements",
    "log10_p": "guarded p: log10_p_own where own_used, else log10_p_pooled",
    "log10_p_unscaled": "the same with lambda = 1",
    "log10_p_pooled": "pooled-null p with the generalized-Pareto tail",
    "log10_p_empirical": "log10((1 + cnt) / (1 + n)) of the pooled null",
    "log10_p_own": "log10((1 + k) / (1 + np)) of the target's own arrangements",
    "own_used": "the guard replaced the pooled p by the own p",
    "log10_n_arr": "log10 of the arrangements over the target's used lines",
    "log10_q": "Benjamini-Hochberg over the finite values of the kind of the unit's family (definition units, pseudo "
               "units)",
    "log10_q_unit": "Benjamini-Hochberg over the unit's row",
    "T_uncorrected": "the test on the uncorrected values",
    "log10_p_uncorrected": "its guarded p",
    "log10_q_uncorrected": "Benjamini-Hochberg of log10_p_uncorrected over the family",
    "T_strat": "T with arrangements inside organ strata (lines without an organ each their own stratum)",
    "log10_p_strat": "guarded p of the stratified test",
    "log10_q_strat": "Benjamini-Hochberg of log10_p_strat over the family",
    "log10_n_arr_strat": "log10 of the stratified arrangements over the target's used lines",
}
_ARR_DTYPE = {"n_alt_used": "int16", "n_cmp_used": "int16", "own_used": "bool"}
_ARR_TWIN = {"D_uncorrected": "D", "T_unscaled": "T", "log10_p_unscaled": "log10_p", "T_uncorrected": "T",
             "log10_p_uncorrected": "log10_p", "log10_q_uncorrected": "log10_q"}
ARRAY_UNITS = {
    "response": ("D", "D_uncorrected", "n_alt_used", "n_cmp_used", "T", "T_unscaled", "log10_p", "log10_p_unscaled",
                 "log10_p_pooled", "log10_p_empirical", "log10_p_own", "own_used", "log10_n_arr", "log10_q",
                 "log10_q_unit", "T_uncorrected", "log10_p_uncorrected", "log10_q_uncorrected", "T_strat",
                 "log10_p_strat", "log10_q_strat", "log10_n_arr_strat"),
    "baseline": ("D", "n_alt_used", "n_cmp_used", "T", "T_unscaled", "log10_p", "log10_p_unscaled", "log10_p_pooled",
                 "log10_p_empirical", "log10_p_own", "own_used", "log10_n_arr", "log10_q", "log10_q_unit", "T_strat",
                 "log10_p_strat", "log10_q_strat", "log10_n_arr_strat"),
}
for _kind in ("cells", "selectivity"):
    ARRAY_UNITS[_kind] = ("D", "D_uncorrected", "n_alt_used", "n_cmp_used", "T", "T_unscaled", "log10_p",
                          "log10_p_unscaled", "log10_p_pooled", "log10_p_empirical", "log10_p_own", "own_used",
                          "log10_n_arr", "log10_q", "log10_q_unit", "T_uncorrected", "log10_p_uncorrected",
                          "log10_q_uncorrected", "T_strat", "log10_p_strat", "log10_q_strat")
TEST_ARRAYS = []
for _kind, _units in ARRAY_UNITS.items():
    _ax = ("geno_unit", "gene") if _kind in ("response", "baseline") else ("geno_unit", "dd")
    for _u in _units:
        _tw = _ARR_TWIN.get(_u, "")
        TEST_ARRAYS.append(_garr(f"{_kind}/{_u}.npy", _ax, _ARR_DTYPE.get(_u, "float32"),
                                 f"{_kind} test of the unit: {_ARR_DEF[_u]} (comparisons.test_groups)",
                                 twin_of=f"{_kind}/{_tw}.npy" if _tw else ""))

ORGAN_GROUPS_COLS = [
    _x("group_kind", "int8", "0 genotype unit (side = alt among alt and cmp), 1 comparisons low-count set (side = low "
       "among low and other)", order="asc"),
    _x("group", "int32", "the geno_unit (group_kind 0) or the cset (group_kind 1)", order="asc", label_rule=_JL),
    _kr("organ", "int16", "organ", "organ code", order="asc"),
    _x("k", "int16", "side lines in the organ", label_rule=_JL),
    _x("n_side", "int16", "side lines with an organ code", label_rule=_JL),
    _x("b", "int16", "group lines in the organ", label_rule=_JL),
    _x("n_known", "int16", "group lines with an organ code", label_rule=_JL),
    _x("expected", "float32", "n_side b / n_known", nullable=True, label_rule=_JL),
    _x("log10_p", "float32", "hypergeom.logsf(k - 1, n_known, b, n_side) / ln 10 (0 for k = 0)", nullable=True,
       label_rule=_JL),
    _x("log10_q", "float32", "Benjamini-Hochberg per group_kind over all rows", nullable=True, label_rule=_JL),
    _x("chi2", "float32", "chi-square statistic of the side x organ table of the group", nullable=True,
       label_rule=_JL),
    _x("log10_p_chi2", "float32", "log10 of the Monte Carlo p over ORGAN_PERMS label permutations: (1 + #(chi2_perm "
       ">= chi2 - 1e-12)) / (1 + ORGAN_PERMS)", nullable=True, label_rule=_JL),
]
CSET_RECORDS_COLS = [
    _k("cset", "int32", "cset", "comparisons low-count set"),
    _x("n_low_recorded", "int16", "low-side lines with metadata", label_rule=_JL),
    _x("n_other_recorded", "int16", "other-side lines with metadata", label_rule=_JL),
    _x("n_low_gene_record", "int16", "low-side lines with a record of at least one of the set's genes (through the "
       "records' cols)", label_rule=(R_JOIN, R_SYMBOL)),
    _x("n_other_gene_record", "int16", "other-side lines with a record of at least one of the set's genes",
       label_rule=(R_JOIN, R_SYMBOL)),
    _x("variant_types", "list<string>", "the distinct rec_variant_type texts of those records, code-point order",
       label_rule=(R_JOIN, R_SYMBOL)),
    _x("n_low_gene_record_by_type", "list<int32>", "per text of variant_types: low-side lines with such a record",
       label_rule=(R_JOIN, R_SYMBOL)),
    _x("n_other_gene_record_by_type", "list<int32>", "per text of variant_types: other-side lines with such a "
       "record", label_rule=(R_JOIN, R_SYMBOL)),
]
ORGAN_DD_COLS = [
    _kr("dd", "int32", "dd", "drug-dose", order="asc"),
    _kr("organ", "int16", "organ", "organ code", order="asc"),
    _x("n_organ", "int16", "measured lines of the organ with a finite sel_z", label_rule=_JL),
    _x("n_other", "int16", "other measured lines with an organ code and a finite sel_z", label_rule=_JL),
    _x("auroc_sel_z", "float32", "auroc of sel_z of the organ's lines against the other lines; ties 1/2",
       nullable=True, label_rule=_JL),
    _x("log10_p", "float32", "Mann-Whitney two-sided (tie-corrected normal statistic)", nullable=True,
       label_rule=_JL),
    _x("log10_q", "float32", "Benjamini-Hochberg over every row", nullable=True, label_rule=_JL),
    _x("auroc_sel_z_unscaled", "float32", "the same on sel_z_unscaled", nullable=True, label_rule=_JL),
    _x("log10_p_unscaled", "float32", "the same on sel_z_unscaled", nullable=True, label_rule=_JL),
    _x("log10_q_unscaled", "float32", "the same on sel_z_unscaled", nullable=True, label_rule=_JL),
]


def _part_info(p):
    """The keys of the genotype part's info record (xref 3.1 keys; the part's own blocks nested as the xref stage
    file declares them)."""
    rules = (R_JOIN, R_SYMBOL)
    return [
        _ds(f"{p}part", "string", "the part name"),
        _ds(f"{p}part_version", "int64", "PART_VERSION of the part module"),
        _ds(f"{p}contract", "string", "CONTRACT of the part module"),
        _c(f"{p}options.with_suite_lists", "bool", "option_record", "--with-suite-lists in force",
           option="with_suite_lists"),
        _c(f"{p}options.with_tahoe_de", "bool", "option_record", "--with-tahoe-de in force", option="with_tahoe_de"),
        _rf(f"{p}options.memory_gb", "float64", "--memory-gb in force", nullable=True),
        _x(f"{p}rows", "json", "rows written per file of the part"),
        _x(f"{p}rows.*", "int64", "rows (tables) or units (arrays) of the file", label_rule=rules),
        _rf(f"{p}inputs_used", "json", "read status of each input (ok, absent), the metadata location record (status, "
            "paths, candidates, error), the inputs missing and the minutes per phase"),
        _rf(f"{p}inputs_used.*", "string", "read status of one input"),
        _rf(f"{p}inputs_used.*.*", "string", "read status of one input whose path has an extension"),
        _st(f"{p}parameters", "json", "the part's method parameters in force, the read parameters JACCARD_CO, PERMS, "
            "Q_CUT and the source column positions of the output columns"),
        _st(f"{p}parameters.*", "json", "one parameter value"),
        _st(f"{p}parameters.*.*", "json", "an element of a list or tuple parameter"),
        _st(f"{p}parameters.*.*.*", "json", "an element of a nested tuple parameter"),
        _c(f"{p}flag_thresholds", "json", "flag_record", "the flag thresholds in effect of the part's flags"),
        _c(f"{p}flag_thresholds.*.*", "float64", "flag_record", "a flag threshold in effect (flag id, name)",
           nullable=True),
        _c(f"{p}flags", "json", "flag_tally", "set positions per flag id of the part"),
        _c(f"{p}flags.*", "int64", "flag_tally", "positions where the flag is set"),
        _x(f"{p}counts", "json", "counts of the part (records, joins, lines, genes, definitions by kind, units by "
           "class) and the values not computable per unit (nan_counts)"),
        _x(f"{p}counts.*", "int64", "one count", label_rule=rules),
        _rf(f"{p}finished", "string", "time the part finished (UTC, ISO 8601)"),
        _rf(f"{p}minutes", "float64", "minutes the part ran"),
        _rf(f"{p}peak_rss_mb", "float64", "peak resident memory of the process (MB)", nullable=True),
        _rf(f"{p}temporaries_left", "list<string>", "temporary files that could not be removed"),
        _rf(f"{p}temporaries_left.*", "string", "one path"),
    ]


GENOTYPE = [
    _gfs("records.parquet", "one row per record of the Tahoe cell-line metadata, fields as recorded, with the line it "
         "is joined to", _with_rule(RECORDS_COLS, _JL), keys=("line", "record_digest"), tie_group="line_tie",
         row_rule=R_JOIN),
    _gfs("lines.parquet", "one row per line: its joined records counted, its organ", _with_rule(LINES_COLS, _JL),
         keys=("line",)),
    _gfs("organs.parquet", "one row per organ text of the joined records: its lines", ORGANS_COLS, keys=("organ",)),
    _gfs("definitions.parquet", "one row per (recorded gene, kind, recorded value): the lines with such a record "
         "(alt) and the recorded lines without any record of the gene (cmp)", _with_rule(DEFS_COLS, _JL),
         keys=("geno_def",), tie_group="def_tie", row_rule=R_HOTSPOT),
    _gfs("units.parquet", "one row per distinct (alt, cmp) line partition of the definitions (definition units), then "
         "the pseudo units of the same sizes drawn without regard to any record", _with_rule(UNITS_COLS, _JL),
         keys=("geno_unit",), row_rule=R_HOTSPOT),
    *TEST_ARRAYS,
    _gfs("organ_groups.parquet", "one row per (group kind, group, organ): side lines in the organ, hypergeometric "
         "test over the group's lines with an organ code, and the group's chi-square of side x organ",
         _with_rule(ORGAN_GROUPS_COLS, _JL), keys=("group_kind", "group", "organ"), partition="group_kind",
         row_rule=R_HOTSPOT),
    _parts_spec(_gfs, "organ_groups", "group_kind", "", rule=R_HOTSPOT),
    _gfs("cset_records.parquet", "one row per comparisons low-count set: its side lines with metadata and with a "
         "record of one of its genes", CSET_RECORDS_COLS, keys=("cset",)),
    _gfs("organ_dd.parquet", "one row per (drug-dose, organ): sel_z of the organ's measured lines against the other "
         "measured lines with an organ code", ORGAN_DD_COLS, keys=("dd", "organ")),
    _gfs("info.json", "the genotype part's record", _part_info(""), kind="json"),
]

# ============================================================================= the validate stage's files
VALIDATE = [
    _vfs("sets.parquet", "one row per gene list of every source read: its tokens, their cosines in the vector space "
         "against random token pairs and random token sets, its halves, its top module and its drug-doses with the "
         "largest and smallest mean z", SETS_COLS, keys=("vlist",)),
    _varr("set_dd_mean_z.npy", ("vlist", "dd"), "float32", "mean of DD_z[d, t] over the list's matched tokens with a "
          "finite value"),
    _varr("set_dd_mean_z_unscaled.npy", ("vlist", "dd"), "float32", "the same of DD_z_unscaled (the uncorrected "
          "counterpart)", twin_of="set_dd_mean_z.npy"),
    _varr("set_dd_n_finite.npy", ("vlist", "dd"), "int32", "tokens entering set_dd_mean_z"),
    _varr("set_dd_mean_lfc.npy", ("vlist", "dd"), "float32", "mean of DD_lfc[d, t] over the matched tokens with a "
          "finite value"),
    _varr("set_dd_mean_lfc_w0.npy", ("vlist", "dd"), "float32", "the same of DD_lfc_W0",
          twin_of="set_dd_mean_lfc.npy"),
    _varr("set_dd_cc_share.npy", ("vlist", "dd"), "float32", "min(abs(pred) / abs(lfc), 1) where pred and lfc share "
          "their sign and lfc != 0, 0 where the signs differ or lfc == 0; pred = mean of xref cc_pred over the list "
          "tokens where cc_pred and DD_lfc are finite, lfc = mean of DD_lfc over the same tokens"),
    _varr("set_dd_cc_share_w0.npy", ("vlist", "dd"), "float32", "the same with cc_pred_W0 and DD_lfc_W0",
          twin_of="set_dd_cc_share.npy"),
    _vfs("set_pairs.parquet", "every pair of lists once (vlist_a < vlist_b): shared tokens and, with the shared "
         "tokens left out of both lists, the mean cross cosine, module sharing and map centroid distances",
         SET_PAIRS_COLS, keys=("vlist_a", "vlist_b"), pairs=(PairRule("vlist_a", "vlist_b"),), partition="vlist_a"),
    _parts_spec(_vfs, "set_pairs", "vlist_a", "vlist"),
    _vfs("listed_pairs.parquet", "suite list: one row per pair listed in the suite file's opposite_pairs: the "
         "distribution statistics of the cross cosines of the two lists, shared tokens left out", LISTED_PAIRS_COLS,
         keys=("pair",), required=False, when="with_suite_lists"),
    _vfs("enrichment.parquet", "one row per (module unit, list) with at least one shared token: hypergeometric "
         "overlap test over the tokens with a vector", ENRICH_COLS, keys=("module", "arm_code", "vlist"),
         partition="module", tie_group="tie_group", row_rule=R_SYMBOL),
    _parts_spec(_vfs, "enrichment", "module", "module", rule=R_SYMBOL),
    _vfs("arm_gene_list_cos.parquet", "one row per (token of a module arm, list sharing tokens with that arm): the "
         "token's mean and largest cosine to the list's other tokens in the arm", ARM_COLS, keys=("col", "vlist"),
         partition="col", row_rule=R_SYMBOL),
    _parts_spec(_vfs, "arm_gene_list_cos", "col", "gene", rule=R_SYMBOL),
    _vfs("modules.csv", "one row per module: its members, the overlap test of each source's list with the smallest "
         "p over the module's units, read-sharing counts, line counts and chromosome Y counts", MODULES_COLS,
         keys=("module",), kind="csv"),
    _vfs("module_organs.parquet", "one row per (module, organ): the module's core lines in the organ, hypergeometric "
         "test over the lines with a recorded organ", MODULE_ORGANS_COLS, keys=("module", "organ")),
    _vfs("unit_list_tests.parquet", "one row per (genotype unit, list): the unit's per-gene contrast over the list's "
         "tokens against the other tokens", _with_rule(UNIT_LIST_COLS, _LIST_RULES + _JL),
         keys=("geno_unit", "vlist"), partition="geno_unit", row_rule=R_HOTSPOT),
    _parts_spec(_vfs, "unit_list_tests", "geno_unit", "geno_unit", rule=R_HOTSPOT),
    _vfs("classes.parquet", "one row per drug class of every class source read", _with_rule(CLASSES_COLS,
         _CLASS_RULES), keys=("vclass",), row_rule="xref"),
    _vfs("module_classes.parquet", "one row per (module, class with at least one drug-dose): the class's drug-doses "
         "among the module's largest and smallest module_pooled_z and a Mann-Whitney test of their z",
         _with_rule(MODULE_CLASSES_COLS, _CLASS_RULES), keys=("module", "vclass"), partition="module",
         row_rule="xref"),
    _parts_spec(_vfs, "module_classes", "module", "module", rule="xref"),
    _vfs("drug_class_check.parquet", "one row per (class, subset): cosines of the drug-dose vectors within the class "
         "against those to the other classes of the same source, pairs of one molecule left out",
         _with_rule(DRUG_CLASS_CHECK_COLS, _CLASS_RULES), keys=("vclass", "subset"), row_rule="xref"),
    _vfs("line_controls.parquet", "suite list: one row per (suite line control, token of its gene rule, drug-dose of "
         "a drug it names): the selectivity of the control's line group against the other lines", LINE_CONTROLS_COLS,
         keys=("control", "col", "dd"), required=False, when="with_suite_lists", row_rule=R_NAME_KEYS),
    _vfs("metrics.json", "counts of the run with their cuts stated in each entry ({cut, k, n})", METRICS_COLS,
         kind="json"),
    _vfs("info.json", "the validate stage's record", INFO_COLS, kind="json"),
    _vfs("report.md", "the first rows of each validation table (k of N, the file holding all N named), the design "
         "facts and the files", (Col("*", "string", "xref", "generated report text; the list, class and record texts "
                                     "it shows sit in Cross-reference lines and Xref columns (role xref: source text "
                                     "quoted verbatim), the suite's own words outside them are checked by "
                                     "test_validate_rules::report_marks"),), kind="md", **REPORT_MARKS),
    readme_spec("validate", PACKAGE),
]

FILESPECS = VALIDATE + _legacy_specs() + GENOTYPE


# ============================================================================= parameters (1.4)
def _pv(name, definition, unit=""):
    return Param(name, "validate", "tahoemap.validate", name, definition, unit, PACKAGE)


def _pg(name, definition, unit=""):
    return Param(name, XR, "tahoemap.xref_parts.genotype", name, definition, unit, PACKAGE)


PARAMS = (
    _pv("RANDOM_PAIRS", "random token pairs of the background distribution of cosines", "pairs"),
    _pv("NULL_SETS", "random token sets per list size for the random-set p of a list", "sets"),
    _pv("SET_TOP_DD", "drug-doses per list in the dd_up / dd_down columns", "drug-doses"),
    _pv("MAP_MIX_K", "nearest map neighbours per token in map_mixing", "tokens"),
    _pv("LINE_PERM", "line controls: exact enumeration when C(n, k) - 1 <= LINE_PERM, else LINE_PERM random "
        "arrangements", "arrangements"),
    _pv("LINEAGE_CORE", "a line is a core line of a module when at least this share of the members are not low there",
        "share"),
    _pv("MOD_TOP_DD", "module x class: drug-doses counted among the module's MOD_TOP_DD largest (smallest) "
        "module_pooled_z", "drug-doses"),
    _pv("MOD_Z", "module x class: drug-doses of the class with module_pooled_z >= MOD_Z (<= -MOD_Z) are counted", "z"),
    _pv("MOD_TOP_GENES", "members per arm in the top_plus / top_minus columns of modules.csv", "tokens"),
    _pv("NAME_CHARS", "report: list and class names longer than this are shown as their first NAME_CHARS - 1 "
        "characters and an ellipsis", "characters"),
    _pv("AUROC_CUT", "metrics counts: lists with auroc_cos >= AUROC_CUT", "AUROC"),
    _pv("P_RANDOM_CUT", "metrics counts: lists with random-set p <= P_RANDOM_CUT", "p"),
    _pv("REPORT_LISTS", "report section 1: lists shown per source", "rows"),
    _pv("REPORT_PAIRS", "report sections 2 and 6: pairs shown", "rows"),
    _pv("REPORT_MODULES", "report section 5: modules shown by n_genes", "rows"),
    _pv("REPORT_ROWS", "report sections 3, 7, 8: rows shown per table", "rows"),
    _pv("NB_TABLE_MAX", "report section 4: drug-dose pairs shown by share", "rows"),
    _pv("PAIR_BLOCK_MAX", "lists per compute block of set_pairs (memory only)", "lists"),
    _pv("PAIR_ROW_BYTES", "need(): bytes per set_pairs row", "bytes"),
    _pv("ARM_BLOCK_ROWS", "arm_gene_list_cos: rows computed at once (memory only)", "rows"),
    _pv("ARM_GROUP_ROWS", "arm_gene_list_cos: rows per row group of the file (at least one token's rows)", "rows"),
    _pv("ARM_BLOCK_BYTES", "need(): bytes held per row of an arm_gene_list_cos compute block (measured)", "bytes"),
    _pv("ARM_GROUP_BYTES", "need(): bytes held per row of an arm_gene_list_cos row group being written: the frame, "
        "the Arrow table and the parquet writer's buffers (measured RSS)", "bytes"),
    _pv("ARM_FILE_ROW_BYTES", "need(): bytes per arm_gene_list_cos row in the file (measured)", "bytes"),
    _pv("X_ROWS_PER_TOKEN", "need(): arm_gene_list_cos rows per token when the inputs are not there to count them",
        "rows"),
    _pv("ENR_CELL_BYTES", "need(): bytes per module unit x list of the enrichment phase (overlap, log10_p, BH copies, "
        "log10_q)", "bytes"),
    _pv("ENR_ROW_BYTES", "need(): bytes per enrichment row while the rows are built and sorted (measured)", "bytes"),
    _pv("ENR_TABLE_ROW_BYTES", "need(): bytes per enrichment row of the table kept for the later phases", "bytes"),
    _pv("ULT_CELL_BYTES", "need(): bytes per genotype unit x list of the unit_list_tests phase (measured)", "bytes"),
    _pg("N_PSEUDO", "pseudo units (label-free negative control of the genotype units)", "units"),
    _pg("PSEUDO_DRAWS", "candidate draws per pseudo unit", "draws"),
    _pg("PSEUDO_PHI", "a draw is accepted when abs(phi) to every testable definition unit is below this", "abs(phi)"),
    _pg("PSEUDO_PHI_CSET", "and abs(phi) to every comparisons low-count set with both sides >= PSEUDO_CSET_SIDE lines "
        "is below this", "abs(phi)"),
    _pg("PSEUDO_CSET_SIDE", "the low-count sets entering the PSEUDO_PHI_CSET rule", "lines"),
    _pg("ORGAN_PERMS", "Monte Carlo permutations of the organ x side chi-square statistic per line group",
        "permutations"),
    _pg("ANTI_MIN_LINES", "the phi of two definitions is computed over the lines both compare when there are at "
        "least this many", "lines"),
    _pg("GENO_BLOCK_UNITS", "units passed to one comparisons.test_groups call (memory only)", "units"),
    _pg("Q_BH_BYTES", "need_part(): bytes per test of a q family's BH copies", "bytes"),
)

OPTIONS = (
    Option(flags=("--truth",), dest="truth",
           kwargs={"default": None,
                   "help": "ground_truth.json of synthetic test data: read by the tests, not by any stage"},
           result=(), recorded=(), package=PACKAGE),
)
COMMANDS = ()

# ============================================================================= xref records (1.1, 1.2, 3)
_GT_READS = ("source:cell_line:cell_name", "source:cell_line:Cell_ID_DepMap", "source:cell_line:Cell_ID_Cellosaur",
             "source:cell_line:Organ", "source:cell_line:Driver_Gene_Symbol", "source:cell_line:Driver_VarZyg",
             "source:cell_line:Driver_VarType", "source:cell_line:Driver_ProtEffect_or_CdnaEffect",
             "source:cell_line:Driver_Mech_InferDM", "source:cell_line:Driver_GeneType_DM",
             "atlas/file_index.json", "atlas/effects/keys/lines.parquet", "atlas/effects/lines.csv",
             "atlas/effects/keys/genes.parquet", "comparisons/gene_line/side.npy", "comparisons/line_sets.parquet",
             "comparisons/info.json", "comparisons/slots/*", "comparisons/gene_line/*",
             "tables/drug_line_response.parquet", "reference/genes.parquet", "atlas/effects/info.json",
             "data:control_sets.json")
XREF_PARTS = (
    XrefPart("genotype", PACKAGE, "tahoemap.xref_parts.genotype", 3, reads=_GT_READS, writes=(f"{GT}/*",),
             options=("data", "with_suite_lists", "memory_gb")),
)
XREF_USES = (
    XrefUse("tahoemap.xref_parts.genotype", ("reference/genes.parquet", "reference/hgnc_symbols.parquet", GT,
                                             f"{GT}/*", "data:control_sets.json"), ("*",)),
    XrefUse("tahoemap.validate", ("reference/gene_set_index.parquet", "reference/gene_set_members.parquet",
                                  "reference/genes.parquet", "xref/effects/*", "xref/crossref/*", "xref/genotype",
                                  f"{GT}/*", "xref/info.json", "data:control_sets.json", "data:drug_classes.json"),
            ("*",)),
    XrefUse("tahoemap.surface_parts.validate_genotype", (GT, f"{GT}/*"), ("*",)),
)
LABEL_RULES = (
    LabelRule(R_HOTSPOT, "suite list (suite_list:genotype_hotspots): the gene texts and the change values of the "
              "hotspot constant of tahoemap/xref_parts/genotype.py, matched to the recorded gene text and protein "
              "change (kind 7 definitions, written only with --with-suite-lists)", PACKAGE),
    LabelRule(R_JOIN, "a metadata record to the line whose cell_line_id equals the record's Cellosaurus id field "
              "exactly; else to the one line whose cell_name (stripped, upper case) equals the record's cell name "
              "field (stripped, upper case); else to no line", PACKAGE),
    LabelRule(R_LINE_NAME, "suite list (suite_list:control_sets): the lines whose cell_name equals a name listed by a "
              "line control", PACKAGE),
)
LEGACY_MODULES = ()
FLAG_UNIT_WRITERS = ("tahoemap.validate.write_flag_columns", "tahoemap.validate.copy_flag_ids",
                     "tahoemap.validate._record_masks", "tahoemap.validate.report_flag_cells",
                     "tahoemap.xref_parts.genotype.write_flag_columns")
# source column names, suite rule names and the e1e107c names of the legacy units (2.18) holding a word of
# BANNED_WORDS (RX-C3)
SOURCE_IDENTIFIERS = ("novel_edges.csv", "novel_members.csv", "novel_edges", "novel_members",
                      "Driver_Gene_Symbol", "Driver_VarZyg", "Driver_VarType", "Driver_ProtEffect_or_CdnaEffect",
                      "Driver_Mech_InferDM", "Driver_GeneType_DM", "driver_change")
