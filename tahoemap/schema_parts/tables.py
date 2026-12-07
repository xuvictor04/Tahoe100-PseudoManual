"""Schema part of package tables (20-tables 2, 5, 6): the files of the tables stage (per-entity tables of the pooled
and per-line values of effects and tensor), the axes dd_b and plate_b of the two-axis pair flags, the method
parameters of the stage, and the legacy units of the e1e107c tables files (definitions starting 'legacy:'), which
the standing request plan/requests/tables--final.md removes."""

from tahoemap.schema import Axis, Col, FileSpec, PairRule, Param, readme_spec

PACKAGE = "tables"
TB = "tables"
STAGE_DEFINITION = ("tables: per-entity tables of the pooled and per-line values of effects and tensor. Every gene "
                    "token, drug-dose, line, well, plate and pair is a row. Values depend only on counts and the "
                    "experimental design; flags are in flag columns and in tables/flags/.")

AXES = [
    Axis("dd_b", "dd", "D", "the second drug-dose of an ordered drug-dose pair"),
    Axis("plate_b", "plate", "P", "the second plate of a plate pair"),
]

LEGACY_MODULES = {"tahoemap.tables_legacy"}
FLAG_UNIT_WRITERS = {"tahoemap.tables._level_ids", "tahoemap.tables._flag_units_dd",
                     "tahoemap.tables._flag_units_plates", "tahoemap.tables._flag_units_plate_pairs",
                     "tahoemap.tables._mask_cols"}

# readers of the legacy units (20-tables 6.2, from the audits' Dependencies sections)
_R_DE = "space, vault, map, lookups, explorer-export"
_R_LE = "vault, query, map, explorer-export, checks"
_R_DLT = "vault, query, explorer-export, checks"
_R_DLR = "direction, vault, query, map, explorer-export, checks"
_R_GN = "embed, relations, direction, vault, query, map, explorer-export, checks"
_R_DD = "embed, graph, direction, validate, vault, query, map, explorer-export, checks"
_R_DR = "vault, query, map, explorer-export, checks"
_R_LN = "direction, vault, query, map, explorer-export, checks"
_R_PL = "vault, explorer-export, checks"
_R_WE = "vault, explorer-export, checks"


def _c(name, dtype, role, definition, **kw):
    return Col(name, dtype, role, definition, **kw)


def _k(name, dtype, entity, definition, order="asc"):
    return Col(name, dtype, "key", definition, entity=entity, order=order)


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


def _ti(name, dtype, definition, **kw):
    return Col(name, dtype, "tie", definition, **kw)


def _rf(name, dtype, definition, **kw):
    return Col(name, dtype, "run_fact", definition, **kw)


def _L(readers, rest):
    """A legacy unit's definition: 'legacy: <reader packages>; <rule>'."""
    return f"legacy: {readers}; {rest}"


def _fs(path, definition, columns, **kw):
    return FileSpec(path=f"{TB}/{path}", stage="tables", package=PACKAGE, kind=kw.pop("kind", "parquet"),
                    definition=definition, columns=tuple(columns), **kw)


def _parts_spec(stem, legacy=""):
    pre = f"legacy: {legacy}; " if legacy else ""
    return _fs(f"{stem}_parts.json", f"{pre}row groups of the partitioned table tables/{stem}.parquet "
               "(common.PartWriter)", [
                   _ds("format", "int64", "sidecar format (1)"),
                   _ds("key", "string", "the partition key column ('col')"),
                   _st("rows", "int64", "rows of the table"),
                   _c("row_groups", "json", "statistic", "one record per row group, in file order"),
                   _st("row_groups.*", "json", "one row group: rows and key range"),
                   _st("row_groups.*.rows", "int64", "rows of the row group"),
                   _kr("row_groups.*.key_lo", "int64", "gene", "smallest col of the row group"),
                   _kr("row_groups.*.key_hi", "int64", "gene", "largest col of the row group")], kind="json")


_FLAG_IDS = "ids of the flags set on the row, ';'-joined (flags.ids_column)"


def _flag_ids(what):
    return _c("flag_ids", "string", "flag", f"{_FLAG_IDS}: {what}")


# ----------------------------------------------------------------------------- core columns copied (TABLES-75, -86)
_COPY_ROLES = ("statistic", "value", "twin", "design", "key_ref")


def _core_cols(rel, named):
    """Every column of core's FileSpec of `rel` with a role of _COPY_ROLES not in `named`, in core's order (an explicit
    list generated from core's schema part at load)."""
    from tahoemap.schema_parts import core as _core
    spec = next(s for s in _core.FILESPECS if s.path == rel)
    cols = []
    for c in spec.columns:
        if c.role in _COPY_ROLES and c.name not in named:
            cols.append(Col(c.name, c.dtype, c.role, f"{c.definition} (copied from {rel})", unit=c.unit,
                            nullable=c.nullable, entity=c.entity, label_field=c.label_field, key_list=c.key_list,
                            multiset=c.multiset, twin_of=c.twin_of))
    return cols


def _names(cols):
    return {c.name for c in cols}


# ----------------------------------------------------------------------------- gene_dd (2.2)
GENE_DD = [
    _k("col", "int32", "gene", "gene index"),
    _k("dd", "int32", "dd", "drug-dose index"),
    _va("lfc", "float32", "DD_lfc[dd, col]: pooled log2 fold change (effects)", unit="log2"),
    _tw("lfc_W0", "float32", "lfc", "DD_lfc_W0[dd, col]: the same without the well-position correction", unit="log2"),
    _va("fold", "float32", "2 ** lfc"),
    _tw("fold_W0", "float32", "fold", "2 ** lfc_W0"),
    _va("z", "float32", "DD_z[dd, col]: pooled z after the plate factor", unit="z"),
    _tw("z_unscaled", "float32", "z", "DD_z_unscaled[dd, col]: pooled z without the plate factor", unit="z"),
    _st("q_up", "float32", "DD_qup: BH q of the one-sided test z > 0 (effects); 0 where the float32 underflows"),
    _st("q_down", "float32", "DD_qdn: BH q of the one-sided test z < 0"),
    _st("log10_q_up", "float32", "log10 of q_up computed in float64 (effects)"),
    _st("log10_q_down", "float32", "log10 of q_down computed in float64"),
    _tw("q_up_unscaled", "float32", "q_up", "DD_qup_unscaled: the up test's q on z_unscaled"),
    _tw("q_down_unscaled", "float32", "q_down", "DD_qdn_unscaled"),
    _tw("log10_q_up_unscaled", "float32", "log10_q_up", "DD_log10_qup_unscaled"),
    _tw("log10_q_down_unscaled", "float32", "log10_q_down", "DD_log10_qdn_unscaled"),
    _st("call", "int8", "DD_call[dd, col]: +1 / -1 / 0 (effects: q < Q_CUT and abs(lfc) >= LFC_MIN)"),
    _tw("call_unscaled", "int8", "call", "DD_call_unscaled[dd, col]"),
    _st("n_lines_with_value", "int16", "lines l with a finite DDL_z[col, dd, l]", unit="lines"),
    _st("n_lines_up", "int16", "lines with per-line z >= LINE_Z and per-line lfc >= LFC_MIN", unit="lines"),
    _st("n_lines_down", "int16", "lines with per-line z <= -LINE_Z and per-line lfc <= -LFC_MIN", unit="lines"),
    _tw("n_lines_up_unscaled", "int16", "n_lines_up", "the n_lines_up rule on DDL_z_unscaled", unit="lines"),
    _tw("n_lines_down_unscaled", "int16", "n_lines_down", "the n_lines_down rule on DDL_z_unscaled", unit="lines"),
    _kr("lines_up_keys", "list<int32>", "line", "every line counted in n_lines_up, ordered by per-line z descending, "
        "then line ascending; length n_lines_up"),
    _kr("lines_down_keys", "list<int32>", "line", "every line counted in n_lines_down, ordered by per-line z "
        "ascending, then line ascending"),
    _kr("lines_up_keys_unscaled", "list<int32>", "line", "the twin of lines_up_keys chosen on DDL_z_unscaled: every "
        "line counted in n_lines_up_unscaled, ordered by per-line z_unscaled descending, then line ascending"),
    _kr("lines_down_keys_unscaled", "list<int32>", "line", "the twin of lines_down_keys chosen on DDL_z_unscaled: "
        "every line counted in n_lines_down_unscaled, ordered by per-line z_unscaled ascending, then line ascending"),
    _va("lfc_vs_dmso", "float32", "lfc + off[dd, col], off = mean over the drug-dose's used wells w (core drugdoses "
        "used_w) of plate_offset[plate(w), col] (the per-plate vehicle offset of effects); NaN when used_w is empty",
        unit="log2"),
    _tw("lfc_vs_dmso_W0", "float32", "lfc_vs_dmso", "lfc_W0 + off[dd, col]", unit="log2"),
    _ds("n_wells", "int16", "core drugdoses n_wells of the drug-dose (its used wells)", unit="wells"),
    _flag_ids("the (dd, gene) flags at (dd, col): tables dd_gene_* and core dd_gene_position_donors_lt_min"),
]

# ----------------------------------------------------------------------------- line_effects (2.3)
_BEST_LE = []
for _s, _rule, _ext in (("up", "upT", "largest"), ("down", "dnT", "smallest")):
    _BEST_LE += [
        _kr(f"best_{_s}_dd", "int32", "dd", f"among the drug-doses with {_rule}, the one with the {_ext} per-line z "
            "(first in dd order); -1 when none"),
        _ti(f"best_{_s}_n_tied", "int16", f"other drug-doses with {_rule} and the same per-line z"),
        _va(f"best_{_s}_lfc", "float32", f"per-line lfc at best_{_s}_dd (NaN when none)", unit="log2"),
        _tw(f"best_{_s}_lfc_W0", "float32", f"best_{_s}_lfc", f"DDL_lfc_W0 at best_{_s}_dd", unit="log2"),
        _va(f"best_{_s}_z", "float32", f"per-line z at best_{_s}_dd", unit="z"),
        _tw(f"best_{_s}_z_unscaled", "float32", f"best_{_s}_z", f"DDL_z_unscaled at best_{_s}_dd", unit="z"),
        _kr(f"best_{_s}_unscaled_dd", "int32", "dd", f"the twin of best_{_s}_dd chosen on DDL_z_unscaled: among the "
            f"drug-doses with {_rule} on DDL_z_unscaled (the same t), the one with the {_ext} per-line z_unscaled "
            "(first in dd order); -1 when none"),
        _ti(f"best_{_s}_unscaled_n_tied", "int16", f"other drug-doses with {_rule} on DDL_z_unscaled and the same "
            "per-line z_unscaled"),
        _tw(f"best_{_s}_unscaled_z", "float32", f"best_{_s}_z", f"DDL_z_unscaled at best_{_s}_unscaled_dd",
            unit="z")]
LINE_EFFECTS = [
    _k("col", "int32", "gene", "gene index"),
    _k("line", "int16", "line", "line index"),
    _st("baseline_cpm", "float32", "line_cpm[line, col] (effects)", unit="CPM"),
    _st("n_dd_with_value", "int16", "drug-doses with a finite per-line z"),
    _st("n_dd_up", "int16", "drug-doses with upT: per-line z >= t and per-line lfc >= STRONG_LFC (t = info.json "
        "line_z_threshold)"),
    _st("n_dd_down", "int16", "drug-doses with dnT: per-line z <= -t and per-line lfc <= -STRONG_LFC"),
    _tw("n_dd_up_unscaled", "int16", "n_dd_up", "upT on DDL_z_unscaled with the same t"),
    _tw("n_dd_down_unscaled", "int16", "n_dd_down", "dnT on DDL_z_unscaled"),
    *_BEST_LE,
    _st("response_sd", "float32", "1.4826 x median over drug-doses with a finite per-line lfc of abs(lfc - their "
        "median); NaN when fewer than 2", unit="log2"),
    _st("response_sd_n", "int16", "the number of drug-doses used by response_sd"),
    _tw("response_sd_W0", "float32", "response_sd", "the same on DDL_lfc_W0 (its own finite set)", unit="log2"),
    _c("expressed", "bool", "flag", "none of line_cpm_lt_frac_median_line, line_cpm_lt_frac_pooled_cpm and "
       "line_no_reads (core) is set at (line, col): the tensor's line_measured"),
]
_LE_LEG = [
    _lb("symbol", "gene", "symbol", _L(_R_LE, "keys genes symbol"), key_list=";", multiset=True),
    _lb("cell_line_id", "line", "cell_line_id", _L(_R_LE, "keys lines cell_line_id")),
    _lb("cell_name", "line", "cell_name", _L(_R_LE, "cell-line metadata cell_name ('' when absent)")),
]
for _s in ("up", "down"):
    for _sfx, _src in (("", f"best_{_s}_dd"), ("_all", f"best_{_s}_dd")):
        _LE_LEG += [_lb(f"best_{_s}_drug{_sfx}", "drug", "drug", _L(_R_LE, f"drug label of {_src} ('' when -1)")),
                    _lb(f"best_{_s}_dose{_sfx}", "dd", "dose", _L(_R_LE, f"dose label of {_src} ('' when -1)"))]
    _LE_LEG += [
        _c(f"best_{_s}_flags", "string", "flag", _L(_R_LE, f"e1e107c flag text at (best_{_s}_dd, col) "
           "(tables_legacy.flag_strings; '' when -1)"), nullable=True),
        _c(f"n_dd_{_s}_all", "int16", "statistic", _L(_R_LE, f"copy of n_dd_{_s}")),
        _kr(f"best_{_s}_dd_all", "int32", "dd", _L(_R_LE, f"copy of best_{_s}_dd")),
        _va(f"best_{_s}_lfc_all", "float32", _L(_R_LE, f"copy of best_{_s}_lfc")),
        _va(f"best_{_s}_z_all", "float32", _L(_R_LE, f"copy of best_{_s}_z")),
        _c(f"best_{_s}_flags_all", "string", "flag", _L(_R_LE, f"copy of best_{_s}_flags"), nullable=True),
        _c(f"best_{_s}_clean_all", "bool", "flag", _L(_R_LE, f"the e1e107c rule at (best_{_s}_dd, col): no token of "
           "tables_legacy.TOKENS_A in best_flags")),
        _c(f"best_{_s}_cc_share_all", "float32", "xref", _L(_R_LE, "NaN (a cross-reference value, round 5)"))]
LINE_EFFECTS += _LE_LEG

# ----------------------------------------------------------------------------- drug_line_top (2.4)
DRUG_LINE_TOP = [
    _k("col", "int32", "gene", "gene index"),
    _c("direction", "string", "statistic", "'up': cells ranked by +z; 'down': by -z (the sign of the ranked number)",
       order="desc"),
    _c("rank", "int16", "order", "1 + number of cells of this gene and direction with a strictly larger ranked "
       "value (competition rank)", order="asc"),
    _ti("rank_n_tied", "int32", "other passing cells of this gene and direction with the same ranked value"),
    _k("dd", "int32", "dd", "drug-dose of the cell"),
    _k("line", "int16", "line", "line of the cell"),
    _va("lfc", "float32", "DDL_lfc[col, dd, line]", unit="log2"),
    _tw("lfc_W0", "float32", "lfc", "DDL_lfc_W0[col, dd, line]", unit="log2"),
    _va("z", "float32", "DDL_z[col, dd, line]", unit="z"),
    _tw("z_unscaled", "float32", "z", "DDL_z_unscaled[col, dd, line]", unit="z"),
    _va("pooled_lfc", "float32", "DD_lfc[dd, col]", unit="log2"),
    _tw("pooled_lfc_W0", "float32", "pooled_lfc", "DD_lfc_W0[dd, col]", unit="log2"),
    _va("pooled_z", "float32", "DD_z[dd, col]", unit="z"),
    _tw("pooled_z_unscaled", "float32", "pooled_z", "DD_z_unscaled[dd, col]", unit="z"),
    _st("n_cells_passing", "int32", "N: cells (dd, line) of this gene with direction x per-line z >= t"),
    _tw("n_cells_passing_unscaled", "int32", "n_cells_passing", "cells (dd, line) of this gene with direction x "
        "per-line z_unscaled >= t (the same t)"),
    _ti("n_tied_beyond", "int32", "passing cells after the TOP_CELLS-th with the same value as it (keys.top_k)"),
    _lb("symbol", "gene", "symbol", _L(_R_DLT, "keys genes symbol"), key_list=";", multiset=True),
    _lb("drug", "drug", "drug", _L(_R_DLT, "drug label of dd")),
    _lb("dose", "dd", "dose", _L(_R_DLT, "dose label of dd")),
    _lb("cell_name", "line", "cell_name", _L(_R_DLT, "cell-line metadata cell_name ('' when absent)")),
    _c("flags", "string", "flag", _L(_R_DLT, "e1e107c flag text at (dd, col) (tables_legacy.flag_strings)"),
       nullable=True),
    _c("clean", "bool", "flag", _L(_R_DLT, "no token of tables_legacy.TOKENS_A in flags")),
    _c("cc_share", "float32", "xref", _L(_R_DLT, "NaN (a cross-reference value, round 5)")),
]

# ----------------------------------------------------------------------------- drug_line_response (2.5)
DRUG_LINE_RESPONSE = [
    _k("dd", "int32", "dd", "drug-dose index"),
    _k("line", "int16", "line", "line index"),
    _st("n_genes_with_value", "int32", "gene tokens with a finite per-line z"),
    _st("measured", "bool", "n_genes_with_value > 0"),
    _st("n_up", "int32", "gene tokens with per-line z >= t"),
    _st("n_down", "int32", "gene tokens with per-line z <= -t"),
    _st("n_genes", "int32", "n_up + n_down"),
    _tw("n_up_unscaled", "int32", "n_up", "n_up on DDL_z_unscaled"),
    _tw("n_down_unscaled", "int32", "n_down", "n_down on DDL_z_unscaled"),
    _tw("n_genes_unscaled", "int32", "n_genes", "n_genes on DDL_z_unscaled"),
    _st("rms_z", "float32", "sqrt(sum of clip(per-line z, -RMS_CLIP, RMS_CLIP)^2 / n_genes_with_value); NaN when 0"),
    _tw("rms_z_unclipped", "float32", "rms_z", "the same without clipping"),
    _st("rel_log2", "float32", "log2((n_genes + 1) / (m_line + 1)), m_line = median of n_genes over the measured "
        "drug-doses of the line; NaN when not measured"),
    _st("sel_z", "float32", "(rel_log2 - median over the drug-dose's measured lines) / max(1.4826 x MAD over those "
        "lines, SEL_MAD_FLOOR); NaN when not measured"),
    _tw("rel_log2_unscaled", "float32", "rel_log2", "rel_log2 from n_genes_unscaled"),
    _tw("sel_z_unscaled", "float32", "sel_z", "sel_z from n_genes_unscaled"),
    _va("log2_rel_abundance", "float32", "DD_A[dd, line] (effects)", unit="log2"),
    _st("abundance_z", "float32", "DD_Az[dd, line]", unit="z"),
    _va("response_strength", "float32", "DD_beta[dd, line]"),
    _st("response_r", "float32", "DD_rcor[dd, line]"),
    _tw("log2_rel_abundance_uncorrected", "float32", "log2_rel_abundance", "DD_A_uncorrected[dd, line]", unit="log2"),
    _tw("abundance_z_uncorrected", "float32", "abundance_z", "DD_Az_uncorrected[dd, line]", unit="z"),
    _tw("response_strength_uncorrected", "float32", "response_strength", "DD_beta_uncorrected[dd, line]"),
    _tw("response_r_uncorrected", "float32", "response_r", "DD_rcor_uncorrected[dd, line]"),
    _lb("drug", "drug", "drug", _L(_R_DLR, "drug label of dd")),
    _lb("dose", "dd", "dose", _L(_R_DLR, "dose label of dd")),
    _ds("conc", "float64", _L(_R_DLR, "keys dds conc")),
    _lb("cell_line_id", "line", "cell_line_id", _L(_R_DLR, "keys lines cell_line_id")),
    _lb("cell_name", "line", "cell_name", _L(_R_DLR, "cell-line metadata cell_name ('' when absent)")),
    _c("selective", "bool", "flag", _L(_R_DLR, "the final mask of dl_sel_z_ge_and_n_genes_ge")),
    _c("depleted", "bool", "flag", _L(_R_DLR, "the final mask of dl_abundance_z_le")),
    _c("abundance_trusted", "bool", "flag", _L(_R_DLR, "the drug-dose's legacy flags hold no token of the e1e107c "
       "abundance list")),
    _c("in_growth_analysis", "bool", "flag", _L(_R_DLR, "measured and abundance_trusted")),
    _c("flags", "string", "flag", _L(_R_DLR, "the drug-dose's legacy drugdoses flags"), nullable=True),
    _c("clean", "bool", "flag", _L(_R_DLR, "no token of tables_legacy.TOKENS_A in flags")),
]

# ----------------------------------------------------------------------------- genes (2.6)
_BEST_G = []
for _s, _ext, _q in (("up", "largest", "log10_q_up"), ("down", "smallest", "log10_q_down")):
    _BEST_G += [
        _kr(f"best_{_s}_dd", "int32", "dd", f"drug-dose with the {_ext} finite z (first in dd order); -1 when none"),
        _ti(f"best_{_s}_n_tied", "int32", "other drug-doses with that z"),
        _va(f"best_{_s}_z", "float32", f"z at best_{_s}_dd", unit="z"),
        _va(f"best_{_s}_lfc", "float32", f"lfc at best_{_s}_dd", unit="log2"),
        _tw(f"best_{_s}_lfc_W0", "float32", f"best_{_s}_lfc", f"lfc_W0 at best_{_s}_dd", unit="log2"),
        _st(f"best_{_s}_log10_q", "float32", f"{_q} at best_{_s}_dd"),
        _kr(f"best_{_s}_unscaled_dd", "int32", "dd", f"drug-dose with the {_ext} finite z_unscaled; -1 when none"),
        _ti(f"best_{_s}_unscaled_n_tied", "int32", "other drug-doses with that z_unscaled"),
        _tw(f"best_{_s}_unscaled_z", "float32", f"best_{_s}_z", f"z_unscaled at best_{_s}_unscaled_dd", unit="z")]
GENES = [
    _k("col", "int32", "gene", "gene index"),
    _lb("token_id", "gene", "token_id", "source token id", dtype="int64"),
    _lb("symbol", "gene", "symbol", "gene symbol ('' allowed; distinct values ';'-joined as in the key table)",
        key_list=";", multiset=True),
    _lb("label", "gene", "*", "symbol; 'symbol (ensembl_id)' where the symbol is shared by several tokens; 'token "
        "<token_id>' for an empty symbol (core's rule of genes.csv label)"),
    _lb("ensembl_id", "gene", "ensembl_id", "source Ensembl id (distinct values ';'-joined)", key_list=";",
        multiset=True),
    _st("reads_total", "int64", "keys genes.parquet reads_total", unit="reads"),
    _c("data_digest", "string", "key", "keys genes.parquet data_digest", entity="gene"),
    _ti("gene_key_tie_group", "int32", "keys"),
    _ti("gene_key_tie_size", "int32", "keys"),
    _st("pooled_cpm", "float32", "core genes.parquet pooled_cpm", unit="CPM"),
    _st("median_line_cpm", "float32", "core genes.parquet median_line_cpm", unit="CPM"),
    _st("n_dd_with_value", "int32", "drug-doses with a finite z"),
    _st("n_dd_up", "int32", "drug-doses with call +1 (DD_call)"),
    _st("n_dd_down", "int32", "drug-doses with call -1"),
    _tw("n_dd_up_unscaled", "int32", "n_dd_up", "drug-doses with call_unscaled +1"),
    _tw("n_dd_down_unscaled", "int32", "n_dd_down", "drug-doses with call_unscaled -1"),
    *_BEST_G,
    _st("up_z_gap_between_drugs", "float32", "M_r = max z over drug r's drug-doses (finite); largest M_r minus second "
        "largest M_r over drugs; NaN unless 2 drugs have a value (design drug key)", unit="z"),
    _st("down_z_gap_between_drugs", "float32", "the same with -z", unit="z"),
    _c("n_lines_expressing", "int16", "flag_tally", "lines where none of line_cpm_lt_frac_median_line, "
       "line_cpm_lt_frac_pooled_cpm and line_no_reads (core) is set for the token (lines with expressed)"),
    _flag_ids("core's gene-level flags"),
    _lb("token", "gene", "token_id", _L(_R_GN, "keys token_id"), dtype="int64"),
    _ds("kind", "string", _L(_R_GN, "'gene'")),
]
for _s in ("up", "down"):
    _q = "q_up" if _s == "up" else "q_down"
    GENES += [_lb(f"best_{_s}_drug", "drug", "drug", _L(_R_GN, f"drug label of best_{_s}_dd ('' when -1)")),
              _lb(f"best_{_s}_dose", "dd", "dose", _L(_R_GN, f"dose label of best_{_s}_dd ('' when -1)")),
              _va(f"best_{_s}_fold", "float32", _L(_R_GN, f"2 ** best_{_s}_lfc")),
              _st(f"best_{_s}_q", "float32", _L(_R_GN, f"{_q} at best_{_s}_dd")),
              _c(f"best_{_s}_flags", "string", "flag", _L(_R_GN, f"e1e107c flag text at (best_{_s}_dd, col)"),
                 nullable=True)]
GENES += [_c("n_dd_up_clean", "int32", "flag_tally", _L(_R_GN, "drug-doses with call +1 and no token of "
                                                         "tables_legacy.TOKENS_A in the legacy flag text")),
          _c("n_dd_down_clean", "int32", "flag_tally", _L(_R_GN, "drug-doses with call -1 and no token of "
                                                           "tables_legacy.TOKENS_A in the legacy flag text"))]
for _s, _nl in (("up", "n_lines_up"), ("down", "n_lines_down")):
    _p = f"best_clean_{_s}"
    GENES += [_kr(f"{_p}_dd", "int32", "dd", _L(_R_GN, "neutral: -1")),
              _lb(f"{_p}_drug", "drug", "drug", _L(_R_GN, "neutral: ''")),
              _lb(f"{_p}_dose", "dd", "dose", _L(_R_GN, "neutral: ''")),
              _c(f"{_p}_fold", "float32", "flag", _L(_R_GN, "neutral: NaN")),
              _c(f"{_p}_z", "float32", "flag", _L(_R_GN, "neutral: NaN")),
              _c(f"{_p}_q", "float32", "flag", _L(_R_GN, "neutral: NaN")),
              _c(f"{_p}_flags", "string", "flag", _L(_R_GN, "neutral: ''")),
              _c(f"{_p}_{_nl}", "int32", "flag", _L(_R_GN, "neutral: -1")),
              _c(f"{_p}_pattern", "string", "flag", _L(_R_GN, "neutral: ''"))]
GENES += [_st("up_specificity_z_gap", "float32", _L(_R_GN, "copy of up_z_gap_between_drugs")),
          _st("down_specificity_z_gap", "float32", _L(_R_GN, "copy of down_z_gap_between_drugs"))]

# ----------------------------------------------------------------------------- drugdoses (2.7)
_DD_NEW = [
    _k("dd", "int32", "dd", "drug-dose index"),
    _kr("drug_rank", "int32", "drug", "drug index"),
    _lb("drug", "drug", "drug", "drug label"),
    _lb("dose", "dd", "dose", "dose label"),
    _ds("conc", "float64", "parsed concentration (keys dds.parquet)"),
    _ds("unit", "string", "concentration unit"),
    _ds("is_vehicle", "bool", "common.is_vehicle of the drug label"),
    _ds("half", "int8", "keys.compound_halves of the drug (keys dds.parquet half)"),
    _ds("dose_index", "int8", "position of the drug-dose among its drug's drug-doses in dd order (0 = lowest conc)"),
    _ds("n_doses", "int8", "drug-doses of the drug"),
    _ds("n_wells", "int16", "core drugdoses n_wells (its used wells)", unit="wells"),
    _kr("wells", "list<int32>", "well", "its wells, ascending w"),
    _kr("plates", "list<int32>", "plate", "distinct plates of its wells, ascending"),
    _st("n_genes_with_value", "int32", "gene tokens with a finite z"),
    _kr("top_up_cols", "list<int32>", "gene", "the first TOP_GENES gene tokens with call +1, by z descending then col "
        "(k of N, N = n_genes_up)"),
    _va("top_up_z", "list<float32>", "z of top_up_cols, same order"),
    _va("top_up_lfc", "list<float32>", "lfc of top_up_cols, same order"),
    _ti("top_up_n_tied_beyond", "int32", "keys.top_k n_tied_beyond of top_up_cols"),
    _tw("top_up_z_unscaled", "list<float32>", "top_up_z", "z_unscaled of top_up_cols, same order"),
    _tw("top_up_lfc_W0", "list<float32>", "top_up_lfc", "lfc_W0 of top_up_cols, same order"),
    _kr("top_up_unscaled_cols", "list<int32>", "gene", "the twin of top_up_cols chosen on the unscaled values: "
        "the first TOP_GENES gene tokens with call_unscaled +1, by z_unscaled descending then col (k of N, N = "
        "n_genes_up_unscaled)"),
    _tw("top_up_unscaled_z", "list<float32>", "top_up_z", "z_unscaled of top_up_unscaled_cols, same order"),
    _ti("top_up_unscaled_n_tied_beyond", "int32", "keys.top_k n_tied_beyond of top_up_unscaled_cols"),
    _kr("top_down_cols", "list<int32>", "gene", "the first TOP_GENES gene tokens with call -1, by z ascending then "
        "col (k of N, N = n_genes_down)"),
    _va("top_down_z", "list<float32>", "z of top_down_cols, same order"),
    _va("top_down_lfc", "list<float32>", "lfc of top_down_cols, same order"),
    _ti("top_down_n_tied_beyond", "int32", "keys.top_k n_tied_beyond of top_down_cols"),
    _tw("top_down_z_unscaled", "list<float32>", "top_down_z", "z_unscaled of top_down_cols, same order"),
    _tw("top_down_lfc_W0", "list<float32>", "top_down_lfc", "lfc_W0 of top_down_cols, same order"),
    _kr("top_down_unscaled_cols", "list<int32>", "gene", "the twin of top_down_cols chosen on the unscaled values: "
        "the first TOP_GENES gene tokens with call_unscaled -1, by z_unscaled ascending then col (k of N, N = "
        "n_genes_down_unscaled)"),
    _tw("top_down_unscaled_z", "list<float32>", "top_down_z", "z_unscaled of top_down_unscaled_cols, same order"),
    _ti("top_down_unscaled_n_tied_beyond", "int32", "keys.top_k n_tied_beyond of top_down_unscaled_cols"),
    _st("n_touching_dd", "int16", "drug-doses of other drugs with cheb_min == 1 in dd_pairs"),
    _c("n_lines_sel_flag", "int16", "flag_tally", "lines with dl_sel_z_ge_and_n_genes_ge set"),
    _c("n_touching_flagged", "int16", "flag_tally", "dd_b with nb_touching_resembles set at (dd, dd_b)"),
]
DRUGDOSES = _DD_NEW + _core_cols("atlas/effects/drugdoses.parquet", _names(_DD_NEW)) + [
    _c("flags", "string", "flag", _L(_R_DD, "e1e107c flags_of_record: core's legacy drugdose.csv flags plus the "
       "neighbour token of the main pair record"), nullable=True),
    _c("atlas_flags", "string", "flag", _L(_R_DD, "core's legacy drugdose.csv flags"), nullable=True),
    _lb("top_up", "gene", "symbol", _L(_R_DD, "symbols of top_up_cols, '; '-joined"), key_list="; "),
    _lb("top_down", "gene", "symbol", _L(_R_DD, "symbols of top_down_cols, '; '-joined"), key_list="; "),
    _c("nb_tier", "string", "flag", _L(_R_DD, "the registry id of the main pair flag; '' when none")),
    # nb_partners / nb_partner_dd: flag consequences, so role flag (contract 7.2: a legacy unit derived from flags is
    # declared with role flag; 20-tables 9.2 step 6 lists nb_* among the units that may differ in inert mode)
    _c("nb_partners", "string", "flag", _L(_R_DD, "dd_b of every pair with a pair flag of the main record kinds, "
       "ascending, ','-joined"), entity="dd", key_list=","),
    _c("nb_partner_dd", "int32", "flag", _L(_R_DD, "the main record's dd_b; -1 when none"), entity="dd"),
    _c("nb_shared", "int32", "flag_record", _L(_R_DD, "shared of the main record; -1 when none")),
    _c("nb_genes", "int32", "flag_tally", _L(_R_DD, "tokens set in dd_gene_nb_partner_same_sign for the drug-dose")),
    _c("nb_alert", "string", "flag_text", _L(_R_DD, "flags.render of the main record's flag; '' when none")),
    _c("n_selective_lines", "int32", "flag_tally", _L(_R_DD, "lines with dl_sel_z_ge_and_n_genes_ge set")),
    _c("selective_lines", "string", "flag", _L(_R_DD, "cell names of those lines, line order, ', '-joined"),
       entity="line", label_field="cell_name", key_list=", "),
    _c("salt_base", "string", "xref", _L("lookups", "'' in every row (a name-rule value of the cross-reference "
                                         "layer, round 5; 20-tables 6.4 fallback: the legacy drug look-up reads it)")),
]

# ----------------------------------------------------------------------------- drugs (2.8)
DRUGS = [
    _k("drug_rank", "int32", "drug", "drug index"),
    _lb("drug", "drug", "drug", "drug label"),
    _ds("is_vehicle", "bool", "common.is_vehicle"),
    _ds("n_doses", "int8", "its drug-doses"),
    _kr("dds", "list<int32>", "dd", "its drug-doses, ascending dd (ascending conc)"),
    _st("n_called_by_dose", "list<int32>", "n_genes_up + n_genes_down of each drug-dose of dds"),
    _tw("n_called_by_dose_unscaled", "list<int32>", "n_called_by_dose", "the same with call_unscaled"),
    _st("max_called", "int32", "max of n_called_by_dose"),
    _kr("best_dd", "int32", "dd", "the drug-dose with max_called; on equal counts the one with the higher conc"),
    _ti("best_dd_n_tied", "int8", "other drug-doses of the drug with max_called"),
    _st("n_doses_active", "int8", "drug-doses with n_called >= MIN_ACTIVE_GENES"),
    _st("lowest_active_dose_index", "int8", "smallest k such that every drug-dose k..n_doses-1 (dd order) has "
        "n_called >= MIN_ACTIVE_GENES; -1 when the highest has fewer"),
    _tw("max_called_unscaled", "int32", "max_called", "max of n_called_by_dose_unscaled"),
    _kr("best_dd_unscaled", "int32", "dd", "the twin of best_dd chosen on n_called_by_dose_unscaled: the drug-dose "
        "with max_called_unscaled; on equal counts the one with the higher conc"),
    _ti("best_dd_unscaled_n_tied", "int8", "other drug-doses of the drug with max_called_unscaled"),
    _tw("n_doses_active_unscaled", "int8", "n_doses_active", "drug-doses with n_called_unscaled >= MIN_ACTIVE_GENES"),
    _tw("lowest_active_dose_index_unscaled", "int8", "lowest_active_dose_index", "lowest_active_dose_index from "
        "n_called_by_dose_unscaled; -1 when the highest has fewer"),
    _ds("n_plates", "int16", "distinct plates over the drug's wells"),
    _ds("doses_share_a_plate", "bool", "two of its drug-doses have wells on one plate"),
    _lb("doses", "dd", "dose", _L(_R_DR, "dose labels of dds, ' / '-joined"), key_list=" / "),
    _st("n_sig_by_dose", "string", _L(_R_DR, "n_called_by_dose, ' / '-joined")),
    _st("max_sig", "int32", _L(_R_DR, "copy of max_called")),
    _lb("best_dose", "dd", "dose", _L(_R_DR, "dose label of best_dd")),
    _lb("lowest_active_dose", "dd", "dose", _L(_R_DR, "dose label of the drug-dose at lowest_active_dose_index ('' "
        "when -1)")),
    _c("flags_by_dose", "string", "text", _L(_R_DR, "'' (the content is in wells, plates and drug_dose_pairs)")),
    _c("signature_r_between_doses", "string", "text", _L(_R_DR, "'' (drug_dose_pairs holds the cosines)")),
    _c("dose_plates", "string", "text", _L(_R_DR, "'' (drugdoses wells and plates hold the layout)")),
]

# ----------------------------------------------------------------------------- drug_dose_pairs (2.9)
DRUG_DOSE_PAIRS = [
    _kr("drug_rank", "int32", "drug", "the drug", order="asc"),
    _kr("dd_a", "int32", "dd", "the lower drug-dose index", order="asc"),
    _kr("dd_b", "int32", "dd", "the higher drug-dose index", order="asc"),
    _st("n_genes", "int32", "gene tokens with finite z at dd_a and dd_b"),
    _st("cosine_z", "float32", "sum(z_a z_b) / sqrt(sum(z_a^2) sum(z_b^2)) over those tokens (float64); NaN when a "
        "norm is 0"),
    _tw("cosine_z_unscaled", "float32", "cosine_z", "the same on z_unscaled (tokens finite in both z_unscaled)"),
    _st("n_genes_lfc", "int32", "gene tokens with finite lfc at both"),
    _st("cosine_lfc", "float32", "the same on lfc"),
    _tw("cosine_lfc_W0", "float32", "cosine_lfc", "the same on lfc_W0 (tokens finite in both lfc_W0)"),
]

# ----------------------------------------------------------------------------- lines (2.10)
_LN_NEW = [
    _k("line", "int16", "line", "line index"),
    _lb("cell_line_id", "line", "cell_line_id", "source line id ('' for the no-line-id group)"),
    _lb("cell_name", "line", "cell_name", "Tahoe cell-line metadata cell_name ('' when absent)"),
    _lb("depmap_id", "line", "depmap_id", "metadata Cell_ID_DepMap ('' when absent)"),
    _lb("cellosaurus_id", "line", "cellosaurus_id", "metadata Cell_ID_Cellosaur ('' when absent)"),
    _ds("no_line_id", "bool", "keys"),
    _st("n_cells", "int64", "keys", unit="cells"),
    _st("reads_total", "int64", "keys", unit="reads"),
    _c("data_digest", "string", "key", "keys", entity="line"),
    _ti("line_key_tie_group", "int16", "keys"),
    _ti("line_key_tie_size", "int16", "keys"),
    _st("n_dd_with_abundance", "int32", "drug-doses with a finite abundance_z in the line"),
    _st("median_response", "float32", "median over drug-doses of a finite DD_beta[:, line]"),
    _tw("median_response_uncorrected", "float32", "median_response", "the same on DD_beta_uncorrected"),
    _c("n_dd_abundance_flag", "int32", "flag_tally", "drug-doses with dl_abundance_z_le set in the line"),
    _c("n_dd_sel_flag", "int32", "flag_tally", "drug-doses with dl_sel_z_ge_and_n_genes_ge set in the line"),
    _flag_ids("core's line-level flags"),
]
LINES = _LN_NEW + _core_cols("atlas/effects/lines.parquet", _names(_LN_NEW)) + [
    _lb("Cell_ID_DepMap", "line", "depmap_id", _L(_R_LN, "copy of depmap_id")),
    _st("n_cells_total", "int64", _L(_R_LN, "core's legacy lines.csv n_cells_total")),
    _c("in_growth_analysis", "bool", "flag", _L(_R_LN, "core's legacy lines.csv in_growth_analysis")),
    _c("wells_usable", "int64", "flag_tally", _L(_R_LN, "core's legacy lines.csv wells_usable")),
    _c("pct_wells_usable", "float64", "flag_tally", _L(_R_LN, "core's legacy lines.csv pct_wells_usable")),
    _c("tp53_status", "string", "xref", _L(_R_LN, "'' (genotype cross-reference, round 6)")),
    _c("drivers", "string", "xref", _L("vault", "'' in every row (a genotype cross-reference value, round 6; "
                                       "20-tables 6.4 fallback: the legacy vault reads it)")),
    _c("n_dd_depleted", "int32", "flag_tally", _L(_R_LN, "copy of n_dd_abundance_flag")),
    _c("n_dd_depleted_clean", "int32", "flag_tally", _L(_R_LN, "drug-doses with dl_abundance_z_le set and the legacy "
       "abundance_trusted rule")),
]

# ----------------------------------------------------------------------------- plates (2.11)
_PL_NEW = [
    _k("plate", "int16", "plate", "plate index (keys.plate_rank)"),
    _lb("plate_label", "plate", "plate_label", "source plate label"),
    _st("reads_total", "int64", "keys", unit="reads"),
    _c("data_digest", "string", "key", "keys", entity="plate"),
    _ti("plate_rank_tie_group", "int16", "keys"),
    _ti("plate_rank_tie_size", "int16", "keys"),
    _ds("n_wells", "int16", "wells of the plate (every well, keys wells.parquet)", unit="wells"),
    _ds("n_vehicle_wells", "int16", "wells whose drug is the vehicle", unit="wells"),
    _kr("vehicle_wells", "list<int32>", "well", "those wells, ascending w"),
    _ds("n_dd", "int16", "distinct drug-doses on the plate"),
    _ds("n_drugs", "int16", "distinct drugs on the plate"),
    _st("median_cells_per_well", "float32", "median of n_cells over the plate's wells", unit="cells"),
    _ds("n_dose_groups", "int16", "plate-dose groups (vp) of the plate"),
    _st("plate_factor_max", "float32", "max of factor over the plate's rows of plate_dose_groups.parquet"),
    _flag_ids("core's plate-level flags"),
]
PLATES = _PL_NEW + _core_cols("atlas/effects/plates.parquet", _names(_PL_NEW)) + [
    _ds("n_drug_wells", "int64", _L(_R_PL, "wells whose drug is not the vehicle")),
    _lb("doses", "vp", "dose", _L(_R_PL, "dose labels of the plate's plate-dose groups, ' / '-joined"),
        key_list=" / "),
    _c("unreliable", "bool", "flag", _L(_R_PL, "core's plate_excluded_by_option")),
    _st("plate_factor", "float64", _L(_R_PL, "copy of plate_factor_max")),
    _ds("dmso_wells", "string", _L(_R_PL, "well names of vehicle_wells, ', '-joined")),
    _ds("n_dmso_wells", "int64", _L(_R_PL, "copy of n_vehicle_wells")),
    _c("failed_wells", "string", "flag", _L(_R_PL, "well names with core's well_cells_lt_low_same_drug_gt_high set, "
       "', '-joined")),
    _c("n_failed_wells", "int64", "flag_tally", _L(_R_PL, "count of failed_wells")),
]

# ----------------------------------------------------------------------------- plate_dose_groups (2.12)
PLATE_DOSE_GROUPS = [
    _k("vp", "int32", "vp", "group index"),
    _kr("plate", "int16", "plate", "its plate"),
    _ds("conc", "float64", "its concentration"),
    _lb("dose", "vp", "dose", "dose label"),
    _ds("n_drug_wells", "int32", "keys vps.parquet", unit="wells"),
    _ti("vp_plate_tied", "bool", "keys"),
    _va("factor", "float64", "core vps.parquet factor (the z divisor of the group)"),
    _tw("factor_raw", "float64", "factor", "core vps.parquet factor_raw"),
    _st("n_peer_groups", "int32", "core vps.parquet n_peer_groups"),
    _flag_ids("core's vp-level flags"),
]

# ----------------------------------------------------------------------------- plate_pairs (2.13)
PLATE_PAIRS = [
    _kr("plate_a", "int16", "plate", "lower plate index", order="asc"),
    _kr("plate_b", "int16", "plate", "higher plate index", order="asc"),
    _ds("n_dd_a", "int32", "distinct drug-doses with a well on plate_a"),
    _ds("n_dd_b", "int32", "distinct drug-doses with a well on plate_b"),
    _ds("n_shared_dd", "int32", "drug-doses with wells on both"),
    _ds("n_shared_drugs", "int32", "drugs with wells on both"),
    _flag_ids("the set flags at (plate_a, plate_b) (plate_pair_shared_dd_share_ge)"),
]

# ----------------------------------------------------------------------------- wells (2.14)
_WE_NEW = [
    _k("w", "int32", "well", "well index"),
    _lb("sample", "well", "sample", "source sample label"),
    _kr("plate", "int16", "plate", "its plate"),
    _ds("slot", "int16", "0..95 row-major (A01 = 0, H12 = 95); -1 unknown"),
    _ds("slot_row", "int8", "slot // 12 (0 = A); -1 when slot is -1"),
    _ds("slot_col", "int8", "slot % 12 (0 = column 1); -1 when slot is -1"),
    _st("reads_total", "int64", "keys", unit="reads"),
    _c("data_digest", "string", "key", "keys", entity="well"),
    _ti("well_key_tie_group", "int32", "keys"),
    _ti("well_key_tie_size", "int32", "keys"),
    _ti("well_plate_tied", "bool", "keys"),
    _st("umi_total", "float64", "tensor/well_umi.npy[w]; NaN when the file is absent", unit="reads"),
    _flag_ids("core's well-level flags"),
]
_WE_CORE = _core_cols("atlas/effects/wells.parquet", _names(_WE_NEW))
_WE_LEGACY_CSV = (("drug", "drug label of the well"), ("is_dmso", "is_vehicle"), ("mean_gene_count", "source mean"),
                  ("mean_tscp_count", "source mean"), ("mean_pcnt_mito", "source mean"), ("dose", "dose label"),
                  ("cells", "cells of the well"), ("cells_log2_beyond_row", "core legacy column"),
                  ("unreliable_plate", "core's plate flag"), ("position_wells_used", "core legacy column"),
                  ("position_not_correctable", "core legacy column"), ("plate_scale_group_id", "core legacy column"),
                  ("plate_scale_pass1", "core legacy column"), ("plate_scale", "core legacy column"),
                  ("drugdose_row", "dd for non-vehicle wells else -1"), ("used_in_drugdose", "copy of used_in_dd"))


def _we_legacy():
    """The e1e107c wells.parquet columns not defined above: copies of core's legacy wells.csv units (same dtype, role,
    entity and label field), definitions 'legacy: ...'."""
    from tahoemap.schema_parts import core as _core
    spec = next(s for s in _core.FILESPECS if s.path == "atlas/effects/wells.csv")
    by = {c.name: c for c in spec.columns}
    cols = []
    for nm, what in _WE_LEGACY_CSV:
        c = by[nm]
        cols.append(Col(nm, c.dtype, c.role, _L(_R_WE, f"core's legacy wells.csv {nm} ({what})"),
                        nullable=c.nullable, entity=c.entity, label_field=c.label_field, key_list=c.key_list))
    return cols


WELLS = _WE_NEW + _WE_CORE + _we_legacy()

# ----------------------------------------------------------------------------- well_pairs (2.15), dd_pairs (2.16)
WELL_PAIRS = [
    _kr("w_a", "int32", "well", "first well", order="asc"),
    _kr("w_b", "int32", "well", "second well (same plate)", order="asc"),
    _kr("plate", "int16", "plate", "the plate"),
    _kr("dd_a", "int32", "dd", "drug-dose of w_a"),
    _kr("dd_b", "int32", "dd", "drug-dose of w_b"),
    _ds("same_dd", "bool", "dd_a == dd_b"),
    _ds("same_drug", "bool", "drug_rank of dd_a == drug_rank of dd_b"),
    _ds("dr", "int8", "abs(slot_row_a - slot_row_b); -1 when a slot is -1"),
    _ds("dc", "int8", "abs(slot_col_a - slot_col_b); -1 when a slot is -1"),
    _ds("cheb", "int8", "max(dr, dc) (1 = the wells touch: side by side, above / below or at a corner); -1 unknown"),
    _ds("orient", "int8", "-1 unknown; 4 when cheb >= 3; 3 when cheb == 2; at cheb == 1: 0 when dr == 0, 1 when dc "
        "== 0, 2 otherwise"),
]
DD_PAIRS = [
    _k("dd", "int32", "dd", "the drug-dose a"),
    _kr("dd_b", "int32", "dd", "the drug-dose b", order="asc"),
    _ds("same_drug", "bool", "drug_rank equal"),
    _ds("n_shared_plates", "int8", "plates holding wells of both"),
    _ds("cheb_min", "int8", "min cheb over their well pairs with known slots; -1 when none"),
    _ds("orient_at_min", "int8", "min orient over the well pairs at cheb_min; -1 when none"),
    _kr("plate_at_min", "int16", "plate", "min plate over the well pairs at (cheb_min, orient_at_min); -1 when none"),
    _ds("n_well_pairs_at_min", "int16", "well pairs at (cheb_min, orient_at_min) on any plate"),
    _ds("n_touching_well_pairs", "int16", "well pairs with cheb == 1"),
    _st("nsig_a", "int32", "gene tokens with call != 0 at a"),
    _st("nsig_b", "int32", "gene tokens with call != 0 at b"),
    _st("ntop_b", "int32", "min(NB_TOPK, nsig_b): b's top called tokens by abs(z) descending, then col"),
    _ti("top_tied_beyond_b", "int32", "keys.top_k n_tied_beyond of that list"),
    _st("shared", "int32", "tokens with call[a] != 0 and s3[b] == call[a] (s3 = sign(z) where abs(z) >= NB_Z, else "
        "0)"),
    _st("share", "float32", "shared / nsig_a; NaN when nsig_a == 0"),
    _st("top_share", "float32", "b's top tokens t with s3[a, t] == call[b, t], divided by ntop_b; NaN when ntop_b == "
        "0"),
    _ds("n_higher_doses", "int8", "other drug-doses of a's drug with a higher conc"),
    _ds("n_lower_doses", "int8", "other drug-doses of a's drug with a lower conc"),
    _ds("n_partner_other_doses", "int8", "other drug-doses of b's drug"),
    _st("other_share", "float32", "max over the comparison doses y of (tokens counted in shared with s3[y] == "
        "call[a]) / shared; comparison doses = the higher doses when n_higher_doses > 0, else the lower doses; NaN "
        "when none or shared == 0"),
    _kr("other_share_dd", "int32", "dd", "the y of the maximum (lowest dd on equal values); -1 when none"),
    _st("partner_own_share", "float32", "max over b's other drug-doses y' of (tokens counted in shared with s3[y'] "
        "== call[a]) / shared; NaN when none or shared == 0"),
    _st("dose_top_n", "int16", "min(NB_DOSE_TOPK, shared) when n_higher_doses == 0 and n_lower_doses > 0, else 0"),
    _st("dose_k", "int16", "when n_higher_doses == 0, n_lower_doses > 0 and shared > 0: max over a's lower doses y "
        "of the count of a's top NB_DOSE_TOPK shared tokens (abs(z[a]) descending, then col) with s3[y] == call[a]; "
        "-1 otherwise"),
    _kr("dose_k_dd", "int32", "dd", "the y of that maximum (lowest dd on equal counts); -1 otherwise"),
    _ti("dose_top_tied_beyond", "int32", "keys.top_k n_tied_beyond of the top shared list"),
]

# ----------------------------------------------------------------------------- legacy drug_effects (6.2)
DRUG_EFFECTS = [
    _k("col", "int32", "gene", _L(_R_DE, "gene index")),
    _lb("symbol", "gene", "symbol", _L(_R_DE, "keys genes symbol"), key_list=";", multiset=True),
    _k("dd", "int32", "dd", _L(_R_DE, "drug-dose index")),
    _lb("drug", "drug", "drug", _L(_R_DE, "drug label of dd")),
    _lb("dose", "dd", "dose", _L(_R_DE, "dose label of dd")),
    _ds("conc", "float64", _L(_R_DE, "keys dds conc")),
    _va("lfc", "float32", _L(_R_DE, "gene_dd lfc"), unit="log2"),
    _va("fold", "float32", _L(_R_DE, "gene_dd fold")),
    _va("z", "float32", _L(_R_DE, "gene_dd z"), unit="z"),
    _st("q_up", "float32", _L(_R_DE, "gene_dd q_up")),
    _st("q_down", "float32", _L(_R_DE, "gene_dd q_down")),
    _c("flags", "string", "flag", _L(_R_DE, "e1e107c flag text at (dd, col) (tables_legacy.flag_strings)"),
       nullable=True),
    _c("clean", "bool", "flag", _L(_R_DE, "no token of tables_legacy.TOKENS_A in flags")),
    _c("n_lines_measured", "int16", "flag", _L(_R_DE, "e1e107c line_counts with tensor/line_measured.npy: lines "
       "with a value")),
    _c("n_lines_up", "int16", "flag", _L(_R_DE, "e1e107c line_counts with tensor/line_measured.npy: up2 lines")),
    _c("n_lines_down", "int16", "flag", _L(_R_DE, "e1e107c line_counts with tensor/line_measured.npy: dn2 lines")),
    _c("lines_up", "string", "flag", _L(_R_DE, "cell names of the counted up2 lines by per-line z, at most "
       "MAX_LINES_LISTED, ', '-joined"), entity="line", label_field="cell_name", key_list=", "),
    _c("lines_down", "string", "flag", _L(_R_DE, "the same for the dn2 lines"), entity="line",
       label_field="cell_name", key_list=", "),
    _c("pattern_up", "string", "flag", _L(_R_DE, "'' in every row (the e1e107c rule is not computed)")),
    _c("pattern_down", "string", "flag", _L(_R_DE, "'' in every row")),
    _c("cc_share", "float32", "xref", _L(_R_DE, "NaN (a cross-reference value, round 5)")),
    _ds("n_wells", "int8", _L(_R_DE, "gene_dd n_wells")),
    _va("lfc_vs_dmso", "float32", _L(_R_DE, "gene_dd lfc_vs_dmso")),
]

# ----------------------------------------------------------------------------- GMT (2.17)
_GMT_DEF = ("per drug-dose two lines (call +1 set, then call -1 set), dd order: name dd<dd:05d>_up / _down, TAB, "
            "'<drug> | <dose> <unit> | call +1 | <n> tokens', TAB, the genes.parquet label of every token with that "
            "call, col order")
GMT_SETS = [
    _kr("dd", "int32", "dd", "drug-dose index", order="asc"),
    _ds("call_sign", "int8", "+1 / -1", order="desc"),
    _ds("set_name", "string", "dd<dd:05d>_up or dd<dd:05d>_down"),
    _st("n_members", "int32", "tokens with that call (DD_call)"),
    _tw("n_members_unscaled", "int32", "n_members", "tokens with that call_unscaled"),
]

# ----------------------------------------------------------------------------- info.json (2.18)
INFO = [
    _ds("dims.*", "int64", "G, D, L, N, P, DR, VP of this run"),
    _st("rows.*", "int64", "rows written per file name"),
    _st("parameters.*", "json", "the stage's method parameters in force (common.stage_records)"),
    _c("flag_thresholds.*.*", "float64", "flag_record", "a flag threshold in effect (flag id, name)", nullable=True),
    _st("line_z_threshold", "float64", "t (the calibrated per-line cut)", unit="z"),
    _st("calibration.line_z_threshold", "float64", "t", unit="z"),
    _ds("calibration.line_fold_min", "float64", "STRONG_LFC", unit="log2"),
    _st("calibration.null_values", "int64", "per-line z values in the null (every gene token, every drug-dose with "
        "pooled abs(z) < NULL_POOLED_Z, every line with a finite value)"),
    _st("calibration.null_genes", "int64", "G"),
    _st("calibration.n_dd_reference", "float64", "median over gene tokens of the drug-doses with a finite pooled z"),
    _st("calibration.expected_chance", "float64", "tail(t) x n_dd_reference (null when the null is empty)",
        nullable=True),
    _st("calibration.expected_chance_all_dd", "float64", "tail(t) x D", nullable=True),
    _st("calibration.null_tail.*", "float64", "P(abs z >= x) in the null at x = 2, 3, 4, 5, 6, 8, 10", nullable=True),
    _st("calibration.null_tail_up.*", "float64", "P(z >= x) in the null", nullable=True),
    _st("calibration.null_tail_down.*", "float64", "P(-z >= x) in the null", nullable=True),
    _st("calibration.lines_up_chance_rate", "float64", "P(z >= LINE_Z) in the null", nullable=True),
    _st("calibration.lines_down_chance_rate", "float64", "P(z <= -LINE_Z) in the null", nullable=True),
    _st("calibration.reached_grid_end", "bool", "true when no grid value met the rule and t = CAL_Z_MAX"),
    _st("calibration.null_empty", "bool", "true when the null holds no value (t = LINE_Z_FLOOR)"),
    _st("counts.n_genes_with_up_call_dd", "int64", "tokens with n_dd_up > 0"),
    _st("counts.n_genes_with_down_call_dd", "int64", "tokens with n_dd_down > 0"),
    _tw("counts.n_genes_with_up_call_dd_unscaled", "int64", "counts.n_genes_with_up_call_dd",
        "tokens with n_dd_up_unscaled > 0"),
    _tw("counts.n_genes_with_down_call_dd_unscaled", "int64", "counts.n_genes_with_down_call_dd",
        "tokens with n_dd_down_unscaled > 0"),
    _st("counts.n_pairs_call_up", "int64", "(gene, drug-dose) pairs with call +1"),
    _st("counts.n_pairs_call_down", "int64", "(gene, drug-dose) pairs with call -1"),
    _st("nan_counts.*.*.*", "int64", "per file and float column: nan, posinf and neginf counts",
        nullable=True),
    _ds("missing_inputs", "json", "list of {path, columns_left_empty} for the optional inputs absent"),
    _ds("missing_inputs.*", "json", "one optional input absent"),
    _ds("missing_inputs.*.path", "string", "OUT-relative path or source table of the input"),
    _ds("missing_inputs.*.columns_left_empty", "list<string>", "the columns written empty"),
    _ds("missing_inputs.*.columns_left_empty.*", "string", "one column written empty"),
    _st("neighbour.n_well_pairs", "int64", "rows of well_pairs.parquet"),
    _st("neighbour.n_dd_pairs", "int64", "rows of dd_pairs.parquet"),
    _st("neighbour.n_dd_pairs_touching", "int64", "dd_pairs rows with cheb_min == 1"),
    _ds("neighbour.wells_without_slot", "int64", "wells with slot -1"),
    _st("neighbour.n_dd_pairs_by_cheb.*", "int64", "dd_pairs rows per cheb_min (key: the value; -1 unknown)",
        nullable=True),
    _c("neighbour_flags.*.*", "json", "flag_tally", "per touching-pair flag id: n_judged_touching, n_set, "
       "n_judged_far, n_set_far, expected_from_far (null without far pairs), by_orient"),
    _c("neighbour_flags.*.by_orient.*.*", "int64", "flag_tally", "per orient 0..4: judged, set"),
    _c("flag_tallies.*.*", "json", "flag_tally", "per tables flag id: n_set, n_positions (by_plate for "
       "dd_gene_vehicle_ref_sign_differs)"),
    _c("flag_tallies.*.by_plate.*", "int64", "flag_tally", "set positions of drug-doses with a used well on the "
       "plate (key: plate index)"),
    _ds("dose_and_plate.n_wells_hist.*", "int64", "drug-doses per n_wells (key: n_wells)", nullable=True),
    _ds("dose_and_plate.drugs", "int64", "drugs"),
    _ds("dose_and_plate.drugs_with_3_or_more_doses", "int64", "drugs with 3 or more drug-doses"),
    _ds("dose_and_plate.drugs_doses_on_3_or_more_plates", "int64", "of those, drugs whose drug-doses span 3 or more "
        "plates"),
    _ds("dose_and_plate.drugs_with_doses_sharing_a_plate", "int64", "drugs with doses_share_a_plate"),
    _st("gmt.*.sets", "int64", "sets written (2 x D) per GMT file stem"),
    _st("gmt.*.sets_empty", "int64", "sets without a member"),
    _st("gmt.*.members_total", "int64", "members over every set"),
    _rf("chunk_genes_a", "int64", "genes per chunk of phase A (from --memory-gb)"),
    _rf("chunk_genes_b", "int64", "genes per chunk of phase B"),
    _rf("chunk_genes_c", "int64", "genes per chunk of phase C"),
    _rf("chunk_dd_d", "int64", "drug-doses per block of phase D1"),
    _rf("minutes", "float64", "minutes of the stage"),
    _rf("peak_rss_mb", "float64", "peak resident memory of the process (MB); null when not measurable",
        nullable=True),
    _ds("line_fold_min", "float64", _L("vault", "= STRONG_LFC")),
    _st("line_z_expected_chance", "float64", _L("map", "= calibration.expected_chance"), nullable=True),
]

FILESPECS = [
    _fs("gene_dd.parquet", "one row per gene token and drug-dose (every pair): pooled values from atlas/effects, "
        "per-line counts from the tensor", GENE_DD, rows="D*G", keys=("col", "dd"), partition="col"),
    _parts_spec("gene_dd"),
    _fs("line_effects.parquet", "one row per gene token and line: counts and best drug-dose over every drug-dose, "
        "from tensor DDL_*", LINE_EFFECTS, rows="G*L", keys=("col", "line"), partition="col"),
    _parts_spec("line_effects"),
    _fs("drug_line_top.parquet", "per gene and direction, the first TOP_CELLS (drug-dose, line) cells with direction "
        "x per-line z >= t, ordered by that value, then dd, then line; the full list of cells is tensor/DDL_z.npy (k "
        "of N: rows per gene and direction of N = n_cells_passing)", DRUG_LINE_TOP,
        keys=("col", "direction", "dd", "line"), partition="col"),
    _parts_spec("drug_line_top"),
    _fs("drug_line_response.parquet", "one row per drug-dose and line: per-line response counts over every gene "
        "token, relative counts, and the abundance and response values of effects", DRUG_LINE_RESPONSE, rows="D*L",
        keys=("dd", "line")),
    _fs("genes.parquet", "one row per gene token of the source vocabulary (every token, zero-read tokens included): "
        "keys, labels, and counts and bests over every drug-dose", GENES, rows="G", keys=("col",)),
    _fs("drugdoses.parquet", "one row per drug-dose (the vehicle's included): design, wells, call counts, top called "
        "genes (k of N), and the drug-dose columns of effects", DRUGDOSES, rows="D", keys=("dd",)),
    _fs("drugs.parquet", "one row per drug: its drug-doses and call counts per dose", DRUGS, rows="DR",
        keys=("drug_rank",)),
    _fs("drug_dose_pairs.parquet", "every pair of two drug-doses of one drug: cosine of the pooled values over the "
        "gene tokens with a value at both", DRUG_DOSE_PAIRS, keys=("dd_a", "dd_b"), pairs=(PairRule("dd_a", "dd_b"),)),
    _fs("lines.parquet", "one row per line (the cells without a line id are one line, no_line_id): labels, keys and "
        "counts over every drug-dose", LINES, rows="L", keys=("line",)),
    _fs("plates.parquet", "one row per plate: wells by design, vehicle wells, plate factor summary", PLATES, rows="P",
        keys=("plate",)),
    _fs("plate_dose_groups.parquet", "one row per plate-dose group (vp): the plate factor of effects",
        PLATE_DOSE_GROUPS, rows="VP", keys=("vp",)),
    _fs("plate_pairs.parquet", "every pair of plates: drug-doses and drugs present on both", PLATE_PAIRS,
        keys=("plate_a", "plate_b"), pairs=(PairRule("plate_a", "plate_b"),)),
    _fs("wells.parquet", "one row per well of every plate (wells flagged by core included)", WELLS, rows="N",
        keys=("w",)),
    _fs("well_pairs.parquet", "every ordered pair of two different wells on one plate (vehicle wells included): "
        "drug-doses and distance on the plate", WELL_PAIRS, keys=("w_a", "w_b")),
    _fs("dd_pairs.parquet", "every ordered pair of two different drug-doses with wells on a common plate: distance, "
        "and how many of the first drug-dose's called gene tokens the second moves with the same sign; the inputs "
        "of the touching-pair flags", DD_PAIRS, keys=("dd", "dd_b")),
    _fs("drug_effects.parquet", f"legacy: {_R_DE}; the e1e107c table of the (gene, drug-dose) pairs with abs(z) >= "
        "KEEP_Z or q_up < Q_CUT or q_down < Q_CUT; every pair is in tables/gene_dd.parquet", DRUG_EFFECTS,
        keys=("col", "dd"), partition="col"),
    _parts_spec("drug_effects", legacy=_R_DE),
    _fs("drugdose_signatures.gmt", _GMT_DEF, [_c("*", "string", "text", "GMT lines (labels mapped)")], kind="gmt",
        text_rule="labels_mapped"),
    _fs("drugdose_signatures_unscaled.gmt", _GMT_DEF.replace("call", "call_unscaled", 1),
        [_c("*", "string", "text", "GMT lines from call_unscaled (labels mapped)")], kind="gmt",
        text_rule="labels_mapped"),
    _fs("gmt_sets.parquet", "the sets of the two GMT files: one row per drug-dose and call sign", GMT_SETS, rows="2*D",
        keys=("dd", "call_sign")),
    _fs("info.json", "the tables stage's dimensions, calibration, counts and tallies", INFO, kind="json"),
    readme_spec("tables", PACKAGE),
]


# ----------------------------------------------------------------------------- parameters (1.4)
def _pa(name, definition, unit=""):
    return Param(name, "tables", "tahoemap.tables", name, definition, unit, PACKAGE)


PARAMS = [
    _pa("LINE_Z", "per-line count rule of gene_dd n_lines_up / n_lines_down: per-line z >= LINE_Z and lfc >= "
        "LFC_MIN (and the mirror)", "z"),
    _pa("STRONG_LFC", "per-line count rule of line_effects: per-line z >= t and lfc >= STRONG_LFC (and the mirror)",
        "log2"),
    _pa("NULL_POOLED_Z", "calibration null: per-line z of (gene, drug-dose) pairs with pooled abs(z) < this", "z"),
    _pa("LINE_Z_FLOOR", "calibration: t is the smallest grid value >= this with expected chance count <= "
        "LINE_CHANCE_MAX", "z"),
    _pa("LINE_CHANCE_MAX", "calibration: tail(t) x n_dd_reference <= this", "count"),
    _pa("CAL_STEP", "calibration grid step and histogram bin width", "z"),
    _pa("CAL_Z_MAX", "calibration grid end; abs(z) above it fall in the last bin", "z"),
    _pa("RMS_CLIP", "drug_line_response rms_z clips per-line z at +-this (rms_z_unclipped beside it)", "z"),
    _pa("SEL_MAD_FLOOR", "sel_z denominator floor", "log2"),
    _pa("TOP_CELLS", "drug_line_top rows per gene and direction (k of N, N = n_cells_passing)", "rows"),
    _pa("TOP_GENES", "drugdoses top_up_cols / top_down_cols length (k of N, N = n_genes_up / n_genes_down)", "genes"),
    _pa("MIN_ACTIVE_GENES", "drugs lowest_active_dose_index and n_doses_active: a dose counts when its called genes "
        ">= this", "genes"),
    _pa("NB_Z", "neighbour statistics: s3 = sign(z) where abs(z) >= NB_Z", "z"),
    _pa("NB_TOPK", "neighbour statistics: the partner's top called genes for top_share", "genes"),
    _pa("NB_DOSE_TOPK", "neighbour statistics: the top shared genes for dose_k", "genes"),
    _pa("ROW_GROUP_GENES", "genes per row group of the partitioned tables (fixed; never from memory)", "genes"),
    _pa("MAX_LINES_LISTED", "legacy units only (drug_effects lines_up / lines_down text)", "lines"),
]
