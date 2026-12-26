"""Schema part of package core (10-core 7.1): the files of the build, effects and tensor stages, the two plain axes
of the pseudobulk arrays, the options --plate-factor-min-cpm and --allow-token-overflow, the method parameters of
effects and tensor, the label rule of missing cell-line ids and the writers of the flag-derived units."""

from tahoemap.schema import Axis, Col, FileSpec, Option, Param, readme_spec
from tahoemap.xref_registry import LabelRule

PACKAGE = "core"
FX = "atlas/effects"
XV = "atlas/effects/exclude_plates"
PB = "atlas/pseudobulk"
TD = "tensor"
_LEG = "legacy: "

AXES = [
    Axis("build_row", "", "", "rows of one plate group file of the build (one sample x one cell-line id each)"),
    Axis("token", "", "G", "token ids 0..G-1 of the gene metadata (column order of the pseudobulk arrays)"),
]


# ----------------------------------------------------------------------------- helpers
def _c(name, dtype, role, definition, **kw):
    return Col(name, dtype, role, definition, **kw)


def _lb(name, entity, field, definition, dtype="string", **kw):
    return Col(name, dtype, "label", definition, entity=entity, label_field=field, **kw)


def _st(name, dtype, definition, **kw):
    return Col(name, dtype, "statistic", definition, **kw)


def _ds(name, dtype, definition, **kw):
    return Col(name, dtype, "design", definition, **kw)


def _rf(name, dtype, definition, **kw):
    return Col(name, dtype, "run_fact", definition, **kw)


def _fs(path, stage, kind, definition, columns, **kw):
    return FileSpec(path=path, stage=stage, package=PACKAGE, kind=kind, definition=definition,
                    columns=tuple(columns), **kw)


def _arr(path, stage, axes, dtype, role, definition, twin_of="", **kw):
    return FileSpec(path=path, stage=stage, package=PACKAGE, kind="npy", definition=definition,
                    columns=(Col("value", dtype, role, definition, twin_of=twin_of),), axes=tuple(axes), **kw)


_SAMPLE = _lb("sample", "well", "sample", "Tahoe sample label of the well")
_PLATE_LAB = _lb("plate", "plate", "plate_label", "plate label")
_DRUG = _lb("drug", "drug", "drug", "drug label")
_LINE_ID = _lb("cell_line_id", "line", "cell_line_id", "cell-line id of the source ('' for the no-line-id group)")
_FLAGS = _c("flags", "string", "flag", "ids of the flags set on the row, ';'-joined (flags.ids_column)")
_CERT = (f"{FX}/keys/profiles.parquet:fingerprint", f"{FX}/keys/profiles.parquet:n_cells",
         f"{FX}/keys/genes.parquet:data_digest", f"{FX}/keys/genes.parquet:reads_total")

# ----------------------------------------------------------------------------- build (10-core 2.3)
def _ENTRY0(mk):
    """The entry0 record (JSON leaves: list positions and keys are path segments, contract 5.6)."""
    return [mk("entry0", "json", "token ids and values found at entry 0 of the cells' lists (the source's marker)",
               nullable=True),
            mk("entry0.token_ids", "json", "token id -> cells whose list starts with it", nullable=True),
            mk("entry0.token_ids.*", "int64", "cells whose list starts with the token id of the key"),
            mk("entry0.value_min", "float64", "smallest value at entry 0", nullable=True),
            mk("entry0.value_max", "float64", "largest value at entry 0", nullable=True)]


def _MISSING_COLS(what):
    """metadata_columns_missing: {column: [files that lack it]} (CORE-25); {} when none is missing."""
    return [_rf("metadata_columns_missing", "json", f"per asked {what} column: the files that lack it ({{}}: none)",
                nullable=True),
            _rf("metadata_columns_missing.*", "list<string>", f"the files that lack the {what} column of the key",
                nullable=True),
            _rf("metadata_columns_missing.*.*", "string", "one file that lacks the column")]


_PATH_LISTS = ("expression", "pseudobulk", "gene", "sample", "cell_line", "drug", "per_cell_metadata", "other",
               "unreadable")
BUILD = [
    _fs("atlas/file_index.json", "build", "json",
        "the Tahoe tables found under the data folder, by class of their columns (paths; depends on the layout)",
        [_rf("version", "int64", "version of the index format (tlib.INDEX_VERSION)"),
         _rf("data_dir", "string", "the data folder indexed")]
        + [_rf(k, "list<string>", f"paths of the {k.replace('_', ' ')} tables") for k in _PATH_LISTS]
        + [_rf(f"{k}.*", "string", f"one path of the {k.replace('_', ' ')} tables") for k in _PATH_LISTS]
        + [_rf("unreadable_errors", "json", "error text per path whose schema could not be read",
               nullable=True),
           _rf("unreadable_errors.*", "string", "the error text of the path named by the key")]),
    _fs("hf/file_plates.json", "build", "json",
        "expression file name -> plate label of a streamed build, written after each newly read file",
        [_rf("*", "json", "the plate label of the file named by the key")], required=False, when="stream"),
    _fs("hf/metadata/*_metadata.parquet", "build", "parquet",
        "a verbatim copy of a source metadata table downloaded by a streamed build (the drug table without its "
        "approval-notes column, which is never read; the names left out are in the copy's schema metadata key "
        "tahoemap_columns_not_copied)",
        [_rf("*", "json", "every column of the source table, as downloaded")], required=False, when="stream"),
    _arr(f"{PB}/group*.npy", "build", ("build_row", "token"), "float32", "statistic",
         "summed counts of one plate group: one row per (sample, cell-line id), one column per token id",
         certified_by=_CERT),
    _fs(f"{PB}/group*_profiles.csv", "build", "csv", "the rows of the plate group's array",
        [_c("row", "int32", "key", "row of the group array"), _SAMPLE, _LINE_ID,
         _ds("no_line_id", "bool", "True for the cells without a cell-line id"),
         _st("n_cells", "int64", "cells summed in the row", unit="cells"),
         _st("n_genes", "int64", "tokens with a non-zero sum in the row"),
         _st("total_counts", "float64", "sum of the row's counts", unit="reads")],
        keys=("row",), certified_by=_CERT),
    _fs(f"{PB}/group*_barcodes.csv", "build", "csv",
        "cells per (sample, barcode field, value) of the plate group: the evidence of the well positions",
        [_SAMPLE, _ds("field", "int8", "barcode field (0-based)"), _ds("value", "float64", "value of the field"),
         _st("n", "int64", "cells of the sample with that value", unit="cells")],
        keys=("sample", "field", "value"), certified_by=_CERT),
    _fs(f"{PB}/group*_samples.csv", "build", "csv", "the samples of the plate group",
        [_SAMPLE, _PLATE_LAB, _DRUG, _st("n_cells", "int64", "cells of the sample in the group", unit="cells")],
        keys=("sample",), certified_by=_CERT),
    _fs(f"{PB}/group*_files.txt", "build", "txt", "the expression files read for the plate group, one per line",
        [_rf("*", "string", "file paths")], text_rule="exact", certified_by=_CERT),
    _fs(f"{PB}/group*_build.json", "build", "json", "the plate group's counts (the totals are in build_info.json)",
        [_rf("files", "list<string>", "expression files of the group"),
         _rf("files.*", "string", "one expression file of the group"),
         _rf("n_cells", "int64", "cells of the group"), _rf("n_entries", "int64", "list entries read"),
         _rf("n_entries_outside_token_range", "int64", "entries whose token id is outside 0..G-1"),
         _rf("value_outside_token_range", "float64", "sum of their values"),
         *_ENTRY0(_rf),
         _rf("line_id_missing", "json", "cells without a cell-line id: null and missing-text counts"),
         _rf("line_id_missing.*", "int64", "cells without a cell-line id: null and missing-text counts")],
        certified_by=_CERT),
    _fs(f"{PB}/group_index.json", "build", "json", "group number -> plate label",
        [_rf("*", "string", "plate label of the group")]),
    _fs("atlas/sample_map.csv", "build", "csv", "one row per sample (well) of the expression files",
        [_SAMPLE, _PLATE_LAB, _DRUG,
         _st("n_cells", "int64", "cells of the sample in the expression files (every cell-line id, missing ones "
             "included)", unit="cells"),
         _ds("conc_source", "float64", "first parsed concentration of drugname_drugconc", nullable=True),
         _ds("unit", "string", "unit of the first pair"),
         _ds("n_conc_pairs", "int16", "(conc, unit) pairs parsed"),
         _ds("conc_pairs", "string", "every pair, '<conc:.6g> <unit>', ';'-joined"),
         _st("mean_gene_count", "float64", "sample metadata value, as read", nullable=True),
         _st("mean_tscp_count", "float64", "sample metadata value, as read", nullable=True),
         _st("mean_pcnt_mito", "float64", "sample metadata value, as read", nullable=True),
         _ds("slot", "int16", "plate position 0..95 row-major (A1 = 0, H12 = 95), -1 unknown"),
         _ds("well", "string", "A1..H12 from slot, '' when unknown"),
         _st("slot_purity", "float64", "n_top / n_sample of the chosen barcode field", nullable=True),
         _st("slot_top_n", "int64", "cells with the top barcode value", unit="cells"),
         _st("slot_second_n", "int64", "cells with the second barcode value", unit="cells"),
         _st("slot_top_tied", "bool", "slot_top_n == slot_second_n (> 0)")], keys=("sample",)),
    _fs("atlas/well_position_check.csv", "build", "csv", "the barcode fields tried as well positions",
        [_ds("barcode_field", "int8", "1-based barcode field number"),
         _st("median_purity", "float64", "median over samples of the top value's share", nullable=True),
         _st("min_purity", "float64", "smallest share over samples", nullable=True),
         _st("distinct_values", "int32", "distinct top values"),
         _st("max_value", "float64", "largest top value", nullable=True),
         _st("duplicate_positions_within_plate", "int32", "samples sharing a top value with another sample of their "
             "plate"),
         _st("chosen", "bool", "the field whose values give the slots")], keys=("barcode_field",)),
    _fs("atlas/build_info.json", "build", "json", "the build's counts and run facts",
        [_st("version", "int64", "stream.VERSION"), _st("G", "int64", "max token_id + 1 of the gene metadata"),
         _st("cells", "int64", "cells read"), _st("n_profiles", "int64", "distinct (sample, line) pairs"),
         _rf("profile_rows", "int64", "rows over the group files"), _rf("groups", "int64", "plate groups"),
         _rf("how", "string", "'local files' or 'streamed'"), _rf("data", "string", "the data folder"),
         _rf("n_files", "int64", "expression files read"), _rf("n_files_expected", "int64", "files expected"),
         _rf("n_files_missing", "int64", "files expected and not found"),
         _st("partial", "bool", "the build ran with files missing (--allow-partial)"),
         _st("limit_files", "int64", "--limit-files (0: every file)"),
         _st("file_list_source", "string", "where the list of expected files came from"),
         _st("well_position.*", "json", "how the slots were read and the purity of the chosen field",
             nullable=True),
         *_ENTRY0(_st),
         _st("line_id_missing.*", "int64", "cells without a cell-line id: null and missing-text counts"),
         _st("n_entries_outside_token_range", "int64", "list entries whose token id is outside 0..G-1"),
         _st("value_outside_token_range", "float64", "sum of their values"),
         _st("sample_metadata_duplicate_rows", "int64", "duplicate rows of the sample metadata"),
         _rf("source_tables_not_read", "json", "source tables no stage reads: kind, files, reason"),
         _rf("source_tables_not_read.*.kind", "string", "the class of the tables (file_index.json key)"),
         _rf("source_tables_not_read.*.files", "list<string>", "their paths"),
         _rf("source_tables_not_read.*.files.*", "string", "one path"),
         _rf("source_tables_not_read.*.reason", "string", "why no stage reads them"),
         _rf("source_tables_not_read.*.errors", "list<string>", "per path the schema error (unreadable files)"),
         _rf("source_tables_not_read.*.errors.*", "string", "the schema error of one path"),
         _rf("source_columns_not_copied", "list<string>", "source columns the build never reads or copies"),
         _rf("source_columns_not_copied.*", "string", "one source column the build never reads or copies"),
         *_MISSING_COLS("metadata")]),
    readme_spec("build", PACKAGE),
]


# ----------------------------------------------------------------------------- effects tables (10-core 3.10)
def _genes(folder):
    return _fs(f"{folder}/genes.parquet", "effects", "parquet", "one row per gene token in col order", [
        _c("col", "int32", "key", "gene index", entity="gene", order="asc"),
        _lb("token_id", "gene", "token_id", "token id", dtype="int64"),
        _lb("symbol", "gene", "symbol", "gene symbols of the token, ';'-joined", key_list=";", multiset=True),
        _lb("ensembl_id", "gene", "ensembl_id", "Ensembl ids of the token, ';'-joined", key_list=";",
            multiset=True),
        _st("reads_total", "int64", "sum of the token's counts", unit="reads"),
        _st("pooled_cpm", "float32", "counts per million over every profile", unit="CPM"),
        _st("median_line_cpm", "float32", "median over lines of the line CPM", unit="CPM"),
        _st("n_lines_with_reads", "int16", "lines with a count > 0"),
        _st("n_comp_lines", "int16", "lines whose composition genes include the token"),
        _c("gene_center", "float32", "value", "robust centre of W2 over the reference wells"),
        _c("gene_scale", "float32", "value", "robust scale of W2 over the reference wells"),
        _st("gene_scale_source", "int8", "0 MAD, 1 SD, 2 none"), _FLAGS], rows="G", keys=("col",),
        when="exclude_plates" if folder == XV else "")


_CTX_DEF = {"cells_log2_vs_plate": "log2 cells / plate median", "umi_per_cell_log2_vs_plate":
            "log2 UMI per cell / plate median", "genes_per_cell_log2_vs_plate": "log2 genes per cell / plate median",
            "row_cells_log2": "median cells_log2_vs_plate of the plate row's other wells (NaN without peers)",
            "row_umi_per_cell_log2": "the same for umi_per_cell_log2_vs_plate",
            "row_genes_per_cell_log2": "the same for genes_per_cell_log2_vs_plate",
            "cells_log2_minus_row": "cells_log2_vs_plate - row_cells_log2 (row NaN as 0)",
            "composition_shift_log2": "cell-weighted mean of the profiles' shift_log2"}


def _wells(folder):
    cols = [
        _c("w", "int32", "key", "well index", entity="well", order="asc"), _SAMPLE,
        _c("plate", "int16", "key_ref", "plate index", entity="plate"),
        _ds("slot", "int16", "plate position 0..95, -1 unknown"), _ds("well", "string", "A1..H12, '' unknown"),
        _c("drug_rank", "int32", "key_ref", "drug index", entity="drug"),
        _c("dd", "int32", "key_ref", "drug-dose index", entity="dd"),
        _c("vp", "int32", "key_ref", "plate-dose group index", entity="vp"),
        _c("group_vp", "int32", "key_ref", "the plate-dose group whose factor the well takes", entity="vp"),
        _ds("is_vehicle", "bool", "the drug label matches the vehicle rule"),
        _ds("conc", "float64", "concentration (0.0 for the vehicle)", nullable=True),
        _c("conc_source", "float64", "twin", "first parsed concentration of the source", twin_of="conc",
           nullable=True),
        _ds("unit", "string", "unit of conc"), _ds("n_conc_pairs", "int16", "(conc, unit) pairs parsed"),
        _ds("conc_pairs", "string", "every pair parsed"),
        _st("n_cells", "int64", "cells of the well over its profiles", unit="cells"),
        _st("n_profiles", "int16", "profiles of the well"),
        _st("umi_per_cell", "float64", "counts per cell", nullable=True),
        _st("genes_per_cell", "float64", "mean tokens with counts per cell", nullable=True)]
    cols += [_st(k, "float64", d, nullable=True) for k, d in _CTX_DEF.items()
             if k not in ("cells_log2_minus_row", "composition_shift_log2")]
    cols += [_st("n_row_peers", "int16", "wells of the plate row besides the well"),
             _st("cells_log2_minus_row", "float64", _CTX_DEF["cells_log2_minus_row"], nullable=True),
             _c("composition_shift_log2", "float64", "value", _CTX_DEF["composition_shift_log2"]),
             _st("slot_purity", "float64", "share of the top barcode value", nullable=True),
             _st("slot_top_tied", "bool", "top and second barcode value tied"),
             _st("position_n_donors", "int32", "same-slot donor wells of the position correction"),
             _st("position_n_donors_used_median", "float64", "median over columns of position_n_donors_used"),
             _c("plate_factor_pass1", "float32", "value", "pass-1 factor of the well's group"),
             _c("plate_factor", "float32", "value", "factor of the well's group"),
             _ds("used_in_dd", "bool", "the well is a used well of its drug-dose"), _FLAGS]
    return _fs(f"{folder}/wells.parquet", "effects", "parquet", "one row per well in w order", cols, rows="N",
               keys=("w",), when="exclude_plates" if folder == XV else "")


def _dds(folder):
    cols = [
        _c("dd", "int32", "key", "drug-dose index", entity="dd", order="asc"),
        _c("drug_rank", "int32", "key_ref", "drug index", entity="drug"), _DRUG,
        Col("dose", "string", "label", "dose label of the source", entity="dd"),
        _ds("conc", "float64", "concentration (0.0 vehicle; NaN when not parsed)", nullable=True),
        _ds("unit", "string", "unit of conc"), _ds("is_vehicle", "bool", "vehicle drug-dose"),
        _c("plate", "int16", "key_ref", "plate of a drug-dose without a parsed conc, else -1", entity="plate"),
        _ds("n_wells_all", "int32", "wells of the drug-dose"), _ds("n_wells", "int32", "used wells"),
        _c("used_w", "list<int32>", "key_ref", "the used wells", entity="well", multiset=True),
        _ds("n_plates", "int16", "plates of the used wells")]
    cols += [_st(k, "float64", f"mean over used wells of {k}", nullable=True) for k in _CTX_DEF]
    cols += [_st("cells_log2_vs_plate_max_used_well", "float64", "max over used wells of cells_log2_vs_plate",
                 nullable=True),
             _st("cells_log2_minus_row_max_used_well", "float64", "max over used wells of cells_log2_minus_row",
                 nullable=True),
             _st("cells_log2_max_higher_dose", "float64", "max cells_log2_vs_plate over the drug's larger "
                 "concentrations", nullable=True),
             _c("plate_factor_pass1", "float64", "value", "mean pass-1 factor over used wells", nullable=True),
             _c("plate_factor", "float64", "value", "mean factor over used wells", nullable=True),
             _st("position_n_donors_mean", "float64", "mean position_n_donors over used wells", nullable=True),
             _st("n_genes_up", "int32", "tokens called up"), _st("n_genes_down", "int32", "tokens called down"),
             _st("n_sig_genes", "int32", "tokens called")]
    cols += [_c(f"{k}_unscaled", "int32", "twin", f"{k} from the unscaled calls", twin_of=k)
             for k in ("n_genes_up", "n_genes_down", "n_sig_genes")]
    cols += [_st("replicate_r", "float64", "mean Pearson r of the used-well pairs on the top tokens", nullable=True),
             _st("replicate_n_genes", "int32", "top tokens taken"),
             _c("replicate_n_tied_beyond", "int32", "tie", "tokens tied with the last taken, left out"),
             _st("replicate_n_pairs", "int32", "pairs with an r"), _st("replicate_n_pairs_total", "int32", "pairs"),
             _FLAGS]
    return _fs(f"{folder}/drugdoses.parquet", "effects", "parquet", "one row per drug-dose in dd order", cols,
               rows="D", keys=("dd",), when="exclude_plates" if folder == XV else "")


def _vps(folder):
    return _fs(f"{folder}/vps.parquet", "effects", "parquet", "one row per plate-dose group in vp order", [
        _c("vp", "int32", "key", "plate-dose group index", entity="vp", order="asc"),
        _c("plate", "int16", "key_ref", "plate index", entity="plate"),
        _ds("conc", "float64", "concentration of the group", nullable=True),
        Col("dose", "string", "label", "dose label of the group", entity="vp"),
        _ds("n_drug_wells", "int32", "non-vehicle wells of the group"),
        _c("group_vp", "int32", "key_ref", "the group whose factor this group takes (-1: none)", entity="vp"),
        _c("group_choice_tied", "bool", "tie", "the plate's largest group was a tie"),
        _st("n_peer_groups", "int32", "peer groups of the factor"),
        _c("factor_raw_pass1", "float64", "twin", "pass-1 factor before its band", twin_of="factor_pass1",
           nullable=True),
        _c("factor_pass1", "float64", "value", "pass-1 factor"),
        _c("factor_raw", "float64", "twin", "factor before its band", twin_of="factor", nullable=True),
        _c("factor", "float64", "value", "factor"), _FLAGS], rows="VP", keys=("vp",),
        when="exclude_plates" if folder == XV else "")


EFFECTS_TABLES = [
    _genes(FX), _wells(FX), _dds(FX), _vps(FX),
    _fs(f"{FX}/lines.parquet", "effects", "parquet", "one row per cell line in line order", [
        _c("line", "int16", "key", "line index", entity="line", order="asc"), _LINE_ID,
        _ds("no_line_id", "bool", "the group of cells without a line id"),
        _st("n_cells", "int64", "cells of the line", unit="cells"), _st("n_profiles", "int32", "profiles"),
        _st("n_wells", "int32", "wells with a profile of the line"),
        _st("reads_total", "int64", "sum of the line's counts", unit="reads"),
        _st("line_tot", "float64", "library size of the line's summed profile", unit="reads"),
        _st("n_comp_genes", "int32", "composition genes of the line"), _FLAGS], rows="L", keys=("line",)),
    _fs(f"{FX}/plates.parquet", "effects", "parquet", "one row per plate in plate order", [
        _c("plate", "int16", "key", "plate index", entity="plate", order="asc"),
        _lb("plate_label", "plate", "plate_label", "plate label"),
        _ds("n_wells", "int32", "wells of the plate"), _ds("n_vehicle_wells", "int32", "vehicle wells"),
        _st("n_cells", "int64", "cells of the plate", unit="cells"), _FLAGS], rows="P", keys=("plate",)),
    _fs(f"{FX}/composition_shift.parquet", "effects", "parquet", "one row per profile in profile order", [
        _c("profile", "int32", "key", "profile index", entity="profile", order="asc"),
        _c("w", "int32", "key_ref", "well index", entity="well"),
        _c("line", "int16", "key_ref", "line index", entity="line"), _SAMPLE, _LINE_ID,
        _st("n_cells", "int32", "cells of the profile", unit="cells"),
        _st("total_counts", "float64", "library size", unit="reads"),
        _st("n_genes", "int64", "tokens with counts"),
        _c("shift_log2", "float32", "value", "median log2 ratio of the composition genes to the line (0 when too "
           "few)"), _FLAGS], rows="NP", keys=("profile",)),
]

# ----------------------------------------------------------------------------- effects arrays
_WG, _DG, _WL, _DL = ("well", "gene"), ("dd", "gene"), ("well", "line"), ("dd", "line")
_DD_DEF = {
    "DD_lfc": ("value", "", "mean W2 over used wells"),
    "DD_lfc_W0": ("twin", "DD_lfc.npy", "mean W1 over used wells"),
    "DD_lfc_raw": ("twin", "DD_lfc_W0.npy", "mean W1_raw over used wells"),
    "DD_poseff": ("statistic", "", "mean position_effect over used wells"),
    "DD_z": ("value", "", "sum of Z over used wells / sqrt(k)"),
    "DD_z_unscaled": ("twin", "DD_z.npy", "sum of Z_unscaled over used wells / sqrt(k)"),
}
for _s, _w in (("pup", "up"), ("pdn", "down")):
    _DD_DEF[f"DD_log10_{_s}"] = ("statistic", "", f"log10 one-sided p ({_w}) of DD_z")
for _s in ("up", "dn"):
    _DD_DEF[f"DD_log10_q{_s}"] = ("statistic", "", f"log10 BH q of DD_log10_p{_s} per token over drug-doses")
    _DD_DEF[f"DD_q{_s}"] = ("statistic", "", f"q of DD_log10_q{_s}")
for _k in ("DD_log10_pup", "DD_log10_pdn", "DD_log10_qup", "DD_log10_qdn", "DD_qup", "DD_qdn"):
    _DD_DEF[f"{_k}_unscaled"] = ("twin", f"{_k}.npy", f"{_DD_DEF[_k][2]}, from DD_z_unscaled")


def _view_arrays(folder):
    """The arrays computed per view (written again under exclude_plates/ when the option names plates)."""
    w = "exclude_plates" if folder == XV else ""
    A = [
        _arr(f"{folder}/position_effect.npy", "effects", _WG, "float32", "value", "position effect of the well",
             when=w),
        _arr(f"{folder}/position_n_donors_used.npy", "effects", _WG, "int16", "statistic",
             "donor wells with a value used for the position effect", when=w),
        _arr(f"{folder}/W2.npy", "effects", _WG, "float32", "value", "W1 - position_effect", when=w),
        _arr(f"{folder}/Z.npy", "effects", _WG, "float32", "value", "W2 / plate factor, centred and scaled", when=w),
        _arr(f"{folder}/Z_unscaled.npy", "effects", _WG, "float32", "twin", "W2 centred and scaled",
             twin_of="Z.npy", when=w),
        _arr(f"{folder}/plate_scale_gene.npy", "effects", ("vp", "gene"), "float32", "value",
             "factor per plate-dose group and token", when=w),
        _arr(f"{folder}/plate_ratio_gene.npy", "effects", ("vp", "gene"), "float32", "statistic",
             "pass-2 MAD ratio of the group to its peers", when=w),
        _arr(f"{folder}/plate_ratio_gene_pass1.npy", "effects", ("vp", "gene"), "float32", "statistic",
             "pass-1 MAD ratio of the group to its peers", when=w),
        _arr(f"{folder}/zA.npy", "effects", _WL, "float32", "statistic", "abundance z of A2", when=w),
        _arr(f"{folder}/zA_uncorrected.npy", "effects", _WL, "float32", "twin", "abundance z of A",
             twin_of="zA.npy", when=w),
        _arr(f"{folder}/DD_A.npy", "effects", _DL, "float32", "value", "mean A2 over used wells", when=w),
        _arr(f"{folder}/DD_A_uncorrected.npy", "effects", _DL, "float32", "twin", "mean A over used wells",
             twin_of="DD_A.npy", when=w),
        _arr(f"{folder}/DD_Az.npy", "effects", _DL, "float32", "statistic", "sum of zA over used wells / sqrt(k)",
             when=w),
        _arr(f"{folder}/DD_Az_uncorrected.npy", "effects", _DL, "float32", "twin",
             "sum of zA_uncorrected over used wells / sqrt(k)", twin_of="DD_Az.npy", when=w),
        _arr(f"{folder}/beta.npy", "effects", _WL, "float32", "value", "slope of the line's residual on DD_lfc",
             when=w),
        _arr(f"{folder}/rcor.npy", "effects", _WL, "float32", "statistic", "Pearson r of the same pairs", when=w),
        _arr(f"{folder}/beta_uncorrected.npy", "effects", _WL, "float32", "twin",
             "slope of the uncorrected residual on DD_lfc_raw", twin_of="beta.npy", when=w),
        _arr(f"{folder}/rcor_uncorrected.npy", "effects", _WL, "float32", "twin", "Pearson r of the same pairs",
             twin_of="rcor.npy", when=w),
        _arr(f"{folder}/beta_n.npy", "effects", _WL, "int32", "statistic", "finite pairs of the slope", when=w),
        _arr(f"{folder}/DD_beta.npy", "effects", _DL, "float32", "value", "mean beta over used wells", when=w),
        _arr(f"{folder}/DD_rcor.npy", "effects", _DL, "float32", "statistic", "mean rcor over used wells", when=w),
        _arr(f"{folder}/DD_beta_uncorrected.npy", "effects", _DL, "float32", "twin",
             "mean beta_uncorrected over used wells", twin_of="DD_beta.npy", when=w),
        _arr(f"{folder}/DD_rcor_uncorrected.npy", "effects", _DL, "float32", "twin",
             "mean rcor_uncorrected over used wells", twin_of="DD_rcor.npy", when=w),
        _arr(f"{folder}/DD_call.npy", "effects", _DG, "int8", "statistic", "+1 up, -1 down, 0 none (q and lfc rule)",
             when=w),
        _arr(f"{folder}/DD_call_unscaled.npy", "effects", _DG, "int8", "twin", "DD_call from the unscaled q",
             twin_of="DD_call.npy", when=w),
    ]
    A += [_arr(f"{folder}/{k}.npy", "effects", _DG, "float32", r, d, twin_of=t, when=w)
          for k, (r, t, d) in _DD_DEF.items()]
    return A


EFFECTS_ARRAYS = _view_arrays(FX) + _view_arrays(XV) + [
    _arr(f"{FX}/line_cpm.npy", "effects", ("line", "gene"), "float32", "statistic", "CPM of the line's summed "
         "profile"),
    _arr(f"{FX}/plate_base.npy", "effects", ("plate", "line", "gene"), "float32", "value",
         "vehicle-based log CPM base per plate and line"),
    _arr(f"{FX}/plate_offset.npy", "effects", ("plate", "gene"), "float32", "statistic",
         "median over lines of the plate's vehicle offset"),
    _arr(f"{FX}/W1.npy", "effects", _WG, "float32", "twin", "well effect before the position correction",
         twin_of="W2.npy"),
    _arr(f"{FX}/W1_raw.npy", "effects", _WG, "float32", "twin", "well effect without the composition shift",
         twin_of="W1.npy"),
    _arr(f"{FX}/W1_n_lines.npy", "effects", _WG, "int16", "statistic", "lines with a finite residual"),
    _arr(f"{FX}/slot_median.npy", "effects", ("slot", "gene"), "float32", "statistic",
         "median W1 per plate position over the reference wells"),
    _arr(f"{FX}/A.npy", "effects", _WL, "float32", "twin", "abundance: log2 cells of the profile vs the plate",
         twin_of="A2.npy"),
    _arr(f"{FX}/A2.npy", "effects", _WL, "float32", "value", "A minus its same-slot donor effect"),
    _arr(f"{FX}/VA.npy", "effects", _WL, "float32", "statistic", "variance of A from the cell counts"),
]

# ----------------------------------------------------------------------------- legacy units (10-core 3.11)
_R_GENES = "tables, embed, relations, direction, vault, query, explorer-export, checks, reference"
_R_WELLS = "tables, direction, vault, explorer-export, embed, relations"
_R_DD = "tables, embed, graph, direction, direction_view, tahoemap/mech*.py, validate, vault, query, explorer-export"
_R_LINES = "tables, embed, graph, direction, explorer-export, vault, query, checks"
_R_ARR = "tables, direction, embed, explorer-export, checks"


def _L(readers, text):
    return f"{_LEG}{readers}. {text}"


LEGACY = [
    _fs(f"{FX}/genes.csv", "effects", "csv", _L(_R_GENES, "one row per token in col order"), [
        _c("col", "int32", "key", _L(_R_GENES, "gene index"), entity="gene"),
        _ds("kind", "string", _L(_R_GENES, "'gene' for every row")),
        _lb("token", "gene", "token_id", _L(_R_GENES, "token id"), dtype="int64"),
        _lb("symbol", "gene", "*", _L(_R_GENES, "the key table's symbol (several symbols ';'-joined); 'token <id>' "
                                      "without one")),
        _lb("label", "gene", "*", _L(_R_GENES, "symbol; 'symbol (ensembl_id)' when shared (the key table's "
                                     "ensembl_id); 'token <id>' without")),
        _st("pooled_cpm", "float32", _L(_R_GENES, "pooled CPM"), unit="CPM"),
        _st("median_line_cpm", "float32", _L(_R_GENES, "median line CPM"), unit="CPM"),
        _c("n_lines_expressing", "int32", "flag_tally", _L(_R_GENES, "lines set in neither "
           "line_cpm_lt_frac_median_line nor line_no_reads (a token without reads counts 0 lines)"))], rows="G",
        keys=("col",)),
    _fs(f"{FX}/wells.csv", "effects", "csv", _L(_R_WELLS, "one row per well in w order (row i = well i)"), [
        _c("dd", "int32", "key_ref", _L(_R_WELLS, "drug-dose index"), entity="dd"),
        _c("vp", "int32", "key_ref", _L(_R_WELLS, "plate-dose group index"), entity="vp"),
        _lb("sample", "well", "sample", _L(_R_WELLS, "sample label")),
        _lb("plate", "plate", "plate_label", _L(_R_WELLS, "plate label")),
        _lb("drug", "drug", "drug", _L(_R_WELLS, "drug label")),
        _st("n_cells", "int64", _L(_R_WELLS, "cells of the well"), unit="cells"),
        _ds("is_dmso", "bool", _L(_R_WELLS, "= is_vehicle")),
        _ds("conc", "float64", _L(_R_WELLS, "concentration"), nullable=True),
        _ds("unit", "string", _L(_R_WELLS, "unit")),
        _st("mean_gene_count", "float64", _L(_R_WELLS, "sample metadata"), nullable=True),
        _st("mean_tscp_count", "float64", _L(_R_WELLS, "sample metadata"), nullable=True),
        _st("mean_pcnt_mito", "float64", _L(_R_WELLS, "sample metadata"), nullable=True),
        _ds("slot", "float64", _L(_R_WELLS, "1-based slot (slot + 1), NaN unknown"), nullable=True),
        _st("slot_purity", "float64", _L(_R_WELLS, "share of the top barcode value"), nullable=True),
        _ds("well", "string", _L(_R_WELLS, "A1..H12")),
        Col("dose", "string", "label", _L(_R_WELLS, "dose label"), entity="dd"),
        _st("cells", "float64", _L(_R_WELLS, "cells of the well"), unit="cells")]
        + [_st(k, "float64", _L(_R_WELLS, _CTX_DEF.get(k, k)), nullable=True)
           for k in ("umi_per_cell", "genes_per_cell", "cells_log2_vs_plate", "umi_per_cell_log2_vs_plate",
                     "genes_per_cell_log2_vs_plate", "row_cells_log2", "row_umi_per_cell_log2",
                     "row_genes_per_cell_log2")]
        + [_c("cells_log2_beyond_row", "float64", "flag", _L(_R_WELLS, "b(cells, row) with the row_shift threshold "
              "of dd_cells_lt_row_well_dose_rules in effect"), nullable=True),
           _c("composition_shift_log2", "float64", "value", _L(_R_WELLS, "composition shift")),
           _c("unreliable_plate", "bool", "flag", _L(_R_WELLS, "plate set in plate_excluded_by_option")),
           _st("position_wells_used", "int32", _L(_R_WELLS, "= position_n_donors")),
           _st("position_donors_used_median", "float64", _L(_R_WELLS, "= position_n_donors_used_median")),
           _c("position_not_correctable", "bool", "flag", _L(_R_WELLS, "well_position_donors_lt_min")),
           _c("plate_scale_group_id", "int32", "key_ref", _L(_R_WELLS, "= group_vp"), entity="vp"),
           _c("plate_scale_pass1", "float64", "value", _L(_R_WELLS, "pass-1 factor of the well")),
           _c("plate_scale", "float64", "value", _L(_R_WELLS, "factor of the well")),
           _c("drugdose_row", "int32", "key_ref", _L(_R_WELLS, "dd for non-vehicle wells, -1 vehicle"), entity="dd"),
           _ds("used_in_drugdose", "bool", _L(_R_WELLS, "non-vehicle and used"))], rows="N"),
    _fs(f"{FX}/drugdose.csv", "effects", "csv", _L(_R_DD, "one row per drug-dose in dd order"), [
        _lb("drug", "drug", "drug", _L(_R_DD, "drug label")),
        Col("dose", "string", "label", _L(_R_DD, "dose label"), entity="dd"),
        _ds("conc", "float64", _L(_R_DD, "concentration"), nullable=True),
        _ds("n_wells", "int32", _L(_R_DD, "used wells")), _ds("n_wells_all", "int32", _L(_R_DD, "wells")),
        _ds("wells", "string", _L(_R_DD, "sorted distinct well names of used wells, ','-joined")),
        _lb("plates", "plate", "plate_label", _L(_R_DD, "distinct plate labels of used wells, in plate order"),
            key_list=","),
        _lb("wells_left_out", "well", "*", _L(_R_DD, "'plate:well' of the wells not used, ','-joined")),
        _c("unreliable_plate_only", "bool", "flag", _L(_R_DD, "dd_all_wells_on_excluded_plates"))]
        + [_st(k, "float64", _L(_R_DD, f"mean over used wells of {k}"), nullable=True)
           for k in ("cells_log2_vs_plate", "umi_per_cell_log2_vs_plate", "genes_per_cell_log2_vs_plate",
                     "row_cells_log2", "row_umi_per_cell_log2", "row_genes_per_cell_log2",
                     "composition_shift_log2")]
        + [_c("cells_log2_best_well", "float64", "flag", _L(_R_DD, "max over used wells of b(cells, row)"),
              nullable=True),
           _st("cells_log2_best_higher_dose", "float64", _L(_R_DD, "= cells_log2_max_higher_dose"), nullable=True),
           _c("plate_scale", "float64", "value", _L(_R_DD, "= plate_factor"), nullable=True),
           _st("position_wells_used", "float64", _L(_R_DD, "= position_n_donors_mean"), nullable=True),
           _c("position_not_correctable", "bool", "flag", _L(_R_DD, "dd_well_position_donors_lt_min")),
           _c("flags", "string", "flag", _L(_R_DD, "ids of the dd flags, '; '-joined")),
           _st("n_genes_up", "int32", _L(_R_DD, "tokens called up")),
           _st("n_genes_down", "int32", _L(_R_DD, "tokens called down")),
           _st("n_sig_genes", "int32", _L(_R_DD, "tokens called")),
           _st("replicate_r", "float64", _L(_R_DD, "replicate agreement"), nullable=True)], rows="D"),
    _fs(f"{FX}/lines.csv", "effects", "csv", _L(_R_LINES, "one row per line in line order"), [
        _lb("cell_line_id", "line", "cell_line_id", _L(_R_LINES, "cell-line id")),
        _lb("cell_name", "line", "cell_name", _L(_R_LINES, "cell-line name of the metadata ('' when absent)")),
        _lb("Cell_ID_DepMap", "line", "depmap_id", _L(_R_LINES, "DepMap id of the metadata ('' when absent)")),
        Col("drivers", "string", "xref", _L("vault", "'' for every line: genotype annotations are read by the xref "
            "package; the empty column keeps the legacy reader running"), nullable=True),
        _st("n_cells_total", "int64", _L(_R_LINES, "cells of the line"), unit="cells"),
        _c("in_growth_analysis", "bool", "flag", _L(_R_LINES, "not set in line_cells_lt_frac_median_line")),
        _c("wells_usable", "int64", "flag_tally", _L(_R_LINES, "profiles not set in profile_cells_lt_min_cells")),
        _c("pct_wells_usable", "float64", "flag_tally", _L(_R_LINES, "100 x wells_usable / wells"))], rows="L"),
    _fs(f"{FX}/plates.csv", "effects", "csv", _L("common.read_effects_index, explorer-export",
                                                 "one row per plate in plate order"),
        [_lb("plate", "plate", "plate_label", _L("explorer-export", "plate label"))], rows="P"),
    _fs(f"{FX}/plate_scale.csv", "effects", "csv", _L("explorer-export, tables", "one row per plate-dose group"), [
        _lb("plate", "plate", "plate_label", _L("explorer-export, tables", "plate label")),
        Col("dose", "string", "label", _L("explorer-export, tables", "dose label"), entity="vp"),
        _ds("n_wells", "int32", _L("explorer-export, tables", "non-vehicle wells")),
        _c("factor_raw", "float64", "twin", _L("explorer-export, tables", "factor before its band"),
           twin_of="factor", nullable=True),
        _c("factor", "float64", "value", _L("explorer-export, tables", "factor")),
        _ds("conc", "float64", _L("explorer-export, tables", "concentration"), nullable=True),
        _lb("group", "plate", "*", _L("explorer-export, tables", "'<plate label> <dose>' of the group taken")),
        _ds("group_n_wells", "int32", _L("explorer-export, tables", "non-vehicle wells of the groups taking it")),
        _st("n_peer_groups", "int32", _L("explorer-export, tables", "peer groups")),
        _c("factor_raw_pass1", "float64", "twin", _L("explorer-export, tables", "pass-1 factor before its band"),
           twin_of="factor_pass1", nullable=True),
        _c("factor_pass1", "float64", "value", _L("explorer-export, tables", "pass-1 factor")),
        _c("unreliable_plate", "bool", "flag", _L("explorer-export, tables", "plate_excluded_by_option"))],
        rows="VP"),
    _fs(f"{FX}/failed_wells.csv", "effects", "csv", _L("explorer-export, tables",
                                                       "the wells set in well_cells_lt_low_same_drug_gt_high"), [
        Col("sample", "string", "flag", _L("explorer-export, tables", "sample label (rows chosen by a flag)"),
            entity="well", label_field="sample"),
        Col("plate", "string", "flag", _L("explorer-export, tables", "plate label"), entity="plate",
            label_field="plate_label"),
        _c("well", "string", "flag", _L("explorer-export, tables", "A1..H12 ('' unknown)")),
        Col("drug", "string", "flag", _L("explorer-export, tables", "drug label"), entity="drug", label_field="drug"),
        _c("n_cells", "int64", "flag", _L("explorer-export, tables", "cells of the well")),
        _c("conc", "float64", "flag", _L("explorer-export, tables", "concentration"), nullable=True),
        _c("cells_log2_vs_plate", "float64", "flag", _L("explorer-export, tables", "log2 cells / plate median"),
           nullable=True)]),
    _arr(f"{FX}/expr_mask.npy", "effects", ("line", "gene"), "bool", "flag",
         _L(_R_ARR, "set in neither line_cpm_lt_frac_median_line nor line_no_reads")),
    _arr(f"{FX}/posunc.npy", "effects", _WG, "bool", "flag", _L(_R_ARR, "well_gene_position_donors_lt_min")),
    _arr(f"{FX}/DD_posunc.npy", "effects", _DG, "bool", "flag", _L(_R_ARR, "dd_gene_position_donors_lt_min")),
]

_BUILD_KEYS = [_st("build.partial", "bool", "the build ran with files missing"),
               _rf("build.n_files", "int64", "expression files read (depends on the source layout)"),
               _rf("build.n_files_expected", "int64", "files expected (depends on the source layout)"),
               _st("build.limit_files", "int64", "--limit-files of the build"),
               _st("build.file_list_source", "string", "where the build's file list came from"),
               _st("build.n_files_missing", "int64", "files expected and not found")]
_RECORDS = [_c("parameters.*", "json", "statistic", "the stage's method parameters in force (common.stage_records)"),
            _c("flag_thresholds.*.*", "float64", "flag_record", "a flag threshold in effect (flag id, name)",
               nullable=True)]

INFO = [
    _fs(f"{FX}/info.json", "effects", "json", "the effects stage's dimensions, records and counts", [
        _st("dims.*", "int64", "the dimensions of the run (G, N, L, D, DR, P, NP, VP, K)"),
        _lb("vehicle.matched", "drug", "drug", "drug labels the vehicle rule matches", dtype="list<string>"),
        _lb("vehicle.matched.*", "drug", "drug", "one drug label the vehicle rule matches"),
        _c("vehicle.rule", "string", "option_record", "'prefix' or 'name'", option="vehicle"),
        _c("vehicle.value", "string", "option_record", "the prefix or the label of the vehicle rule",
           option="vehicle"),
        _st("vehicle.n_labels", "int64", "labels the vehicle rule matches"),
        _lb("exclude_plates", "plate", "plate_label", "plates named by --exclude-plates", dtype="list<string>"),
        _lb("exclude_plates.*", "plate", "plate_label", "one plate named by --exclude-plates"),
        *_BUILD_KEYS,
        _st("nonfinite.*.*", "int64", "nan, posinf, neginf and size per array written (name below the folder)",
            nullable=True),
        _st("scale_source_counts.*", "int64", "tokens per gene_scale_source"),
        _st("n_zero_read_tokens", "int64", "tokens without reads"),
        _st("n_no_line_id_cells", "int64", "cells without a cell-line id"),
        _st("n_tokens_metadata_conflict", "int64", "tokens with more than one metadata row"),
        *_MISSING_COLS("gene metadata"),
        _c("flag_counts.*", "int64", "flag_tally", "positions set per flag"),
        *_RECORDS,
        _c("min_cells", "int64", "flag_record", "legacy: tables, explorer-export. threshold min_cells in effect"),
        _lb("unreliable_plates", "plate", "plate_label", "legacy: tables, vault, explorer-export. = exclude_plates",
            dtype="list<string>"),
        _lb("unreliable_plates.*", "plate", "plate_label", "legacy: tables, vault, explorer-export. one plate of "
            "exclude_plates"),
        _st("comp_min_cpm", "float64", "legacy: tables. = COMP_MIN_CPM"),
        _st("comp_min_genes", "int64", "legacy: tables. = COMP_MIN_GENES"),
        _st("pos_clean_z", "float64", "legacy: tables. = POS_DONOR_Z"),
        _st("plate_scale_min_wells", "int64", "legacy: tables. = PLATE_SCALE_MIN_WELLS"),
        _st("method_version", "int64", "legacy: tables. = VERSION")]),
    readme_spec("effects", PACKAGE),
    _fs(f"{FX}/complete.json", "effects", "json", "written last by the effects stage", [
        _st("version", "int64", "atlas_core.VERSION"),
        _lb("exclude_plates", "plate", "plate_label", "plates named by --exclude-plates", dtype="list<string>"),
        _lb("exclude_plates.*", "plate", "plate_label", "one plate named by --exclude-plates")]),
]

# ----------------------------------------------------------------------------- tensor (10-core 4.3)
_GWL, _GDL = ("gene", "well", "line"), ("gene", "dd", "line")
_TT = "option:tensor_dtype"
TENSOR = [
    _arr(f"{TD}/R.npy", "tensor", _GWL, _TT, "value", "per well and line: residual minus the position effect",
         when="!no_well_tensor"),
    _arr(f"{TD}/R_W0.npy", "tensor", _GWL, _TT, "twin", "per well and line: residual before the position effect",
         twin_of="R.npy", when="!no_well_tensor"),
    _arr(f"{TD}/DDL_lfc.npy", "tensor", _GDL, _TT, "value", "mean R over the drug-dose's used wells"),
    _arr(f"{TD}/DDL_lfc_W0.npy", "tensor", _GDL, _TT, "twin", "mean R_W0 over used wells", twin_of="DDL_lfc.npy"),
    _arr(f"{TD}/DDL_lfc_raw.npy", "tensor", _GDL, _TT, "twin", "mean uncorrected residual over used wells",
         twin_of="DDL_lfc_W0.npy"),
    _arr(f"{TD}/DDL_z.npy", "tensor", _GDL, _TT, "value", "sum of the line z over used wells / sqrt(k)"),
    _arr(f"{TD}/DDL_z_unscaled.npy", "tensor", _GDL, _TT, "twin", "the same without the plate factor",
         twin_of="DDL_z.npy"),
    _arr(f"{TD}/line_center.npy", "tensor", ("line", "gene"), "float32", "value", "robust centre of R per line"),
    _arr(f"{TD}/line_scale.npy", "tensor", ("line", "gene"), "float32", "value", "robust scale of R per line"),
    _arr(f"{TD}/line_scale_source.npy", "tensor", ("line", "gene"), "int8", "statistic", "0 MAD, 1 SD, 2 none"),
    _arr(f"{TD}/well_counts.npy", "tensor", _WG, "int32", "statistic", "counts of the well over its profiles "
         "(exact in int32: each profile value is at most 2**24, the build's limit, and a well holds at most L "
         "profiles)"),
    _arr(f"{TD}/well_umi.npy", "tensor", ("well",), "float64", "statistic", "library size of the well"),
    _arr(f"{TD}/well_line_cells.npy", "tensor", _WL, "int32", "statistic", "cells per well and line"),
    _arr(f"{TD}/well_line_umi.npy", "tensor", _WL, "float64", "statistic", "library size per well and line"),
    _arr(f"{TD}/plate_base.npy", "tensor", ("plate", "line", "gene"), "float32", "value",
         "legacy: explorer-export. copy of atlas/effects/plate_base.npy"),
    _arr(f"{TD}/line_measured.npy", "tensor", ("line", "gene"), "bool", "flag",
         "legacy: tables, direction, query, explorer-export, checks. set in none of line_cpm_lt_frac_median_line, "
         "line_cpm_lt_frac_pooled_cpm and line_no_reads"),
    _fs(f"{TD}/info.json", "tensor", "json", "the tensor stage's checks and counts", [
        _st("dtype", "string", "storage dtype of the tensors"), _st("keep_well", "bool", "R and R_W0 written"),
        _st("check_W1_max_diff", "float64", "max |difference| of the recomputed W1"),
        _st("check_W1_raw_max_diff", "float64", "max |difference| of the recomputed W1_raw"),
        _st("check_W2_max_diff", "float64", "max |difference| of the recomputed W2"),
        _st("n_clipped.*", "int64", "values beyond the float16 range set to the largest float16"),
        _st("nonfinite.*.*", "int64", "nan, posinf, neginf and size per array written (name below the folder)",
            nullable=True),
        *_BUILD_KEYS,
        _st("scale_source_counts.*", "int64", "line x token pairs per line_scale_source"),
        *_RECORDS,
        _c("min_cells", "int64", "flag_record", "legacy: tables, explorer-export. threshold in effect"),
        _c("e_min", "float64", "flag_record", "legacy: vault, explorer-export. threshold in effect"),
        _c("amb_frac", "float64", "flag_record", "legacy: tables, explorer-export. threshold in effect"),
        _c("n_ambient_line_gene_pairs", "int64", "flag_tally", "legacy: explorer-export. pairs set in "
           "line_cpm_lt_frac_pooled_cpm"),
        _c("n_low_count_values", "int64", "flag_tally", "legacy: explorer-export. values set in "
           "profile_counts_lt_e_min")]),
    readme_spec("tensor", PACKAGE),
]

FILESPECS = BUILD + EFFECTS_TABLES + [_genes(XV), _wells(XV), _dds(XV), _vps(XV)] + EFFECTS_ARRAYS + LEGACY \
    + INFO + TENSOR

# ----------------------------------------------------------------------------- options (10-core 3.13)
OPTIONS = [
    Option(flags=("--plate-factor-min-cpm",), dest="plate_factor_min_cpm",
           kwargs={"type": float, "default": 0.0,
                   "help": "effects: tokens whose pooled CPM is below X are left out of the median ratio that gives "
                           "each plate-dose group's factor (default 0: every token; the e1e107c method used 2)"},
           result=("effects",), package=PACKAGE),
    Option(flags=("--allow-token-overflow",), dest="allow_token_overflow",
           kwargs={"action": "store_true",
                   "help": "build: drop list entries whose token id is outside the gene metadata's range and record "
                           "their count (default: stop)"},
           result=("build",), package=PACKAGE),
]


# ----------------------------------------------------------------------------- parameters (10-core 7.1)
def _pa(name, stage, module, definition, unit="", attr=None):
    return Param(name, stage, f"tahoemap.{module}", attr or name, definition, unit, PACKAGE)


PARAMS = [
    _pa("COMP_POOLED_MIN_CPM", "effects", "atlas_core", "composition genes: pooled CPM at least this", "CPM"),
    _pa("COMP_MIN_CPM", "effects", "atlas_core", "composition genes: the line's CPM at least this", "CPM"),
    _pa("COMP_LINE_FRAC", "effects", "atlas_core", "composition genes: line CPM at least this fraction of the median "
        "line's CPM"),
    _pa("COMP_MIN_GENES", "effects", "atlas_core", "composition genes needed per line and profile, else shift 0",
        "genes"),
    _pa("MIN_SLOT_WELLS", "effects", "atlas_core", "same-slot donor wells needed for a position effect", "wells"),
    _pa("POS_DONOR_Z", "effects", "atlas_core", "pass-2 position donors: |pass-1 z| below this for the token"),
    _pa("PLATE_SCALE_MIN_WELLS", "effects", "atlas_core", "plate-dose groups with fewer non-vehicle wells take the "
        "factor of their plate's largest group", "wells"),
    _pa("PLATE_SCALE_BAND", "effects", "atlas_core", "a token's own ratio divided by this bounds its factor below "
        "the group's"),
    _pa("MAD_SCALE", "effects", "tlib", "the MAD of a normal sample times this is its standard deviation",
        attr="MAD_TO_SD"),
    _pa("PSEUDO_COUNT", "effects", "atlas_core", "log CPM: counts plus this", "reads"),
    _pa("LIB_PSEUDO", "effects", "atlas_core", "log CPM: library size plus this", "reads"),
    _pa("ABUND_VAR_FLOOR", "effects", "atlas_core", "abundance z: well variance at least (this x scale)^2"),
    _pa("REPLICATE_TOP", "effects", "atlas_core", "replicate agreement: top tokens by |DD_z|", "genes"),
    _pa("REPLICATE_MIN_N", "effects", "atlas_core", "replicate agreement: values finite in both wells needed",
        "genes"),
    _pa("Q_CUT", "effects", "atlas_core", "calls: BH q below this"),
    _pa("LFC_MIN", "effects", "atlas_core", "calls: |DD_lfc| at least this (log2 1.2)", "log2"),
    _pa("CHECK_TOL", "tensor", "tensor", "largest |difference| the tensor self-checks accept"),
]

LABEL_RULES = [
    LabelRule("line_id_missing_text", "cell_line_id null, or its stripped lower-case text in {'', 'none', 'nan', "
              "'<na>', 'null'}: the cell joins the no-line-id group", PACKAGE),
]

FLAG_UNIT_WRITERS = {"tahoemap.atlas_core.write_flag_units", "tahoemap.tensor.write_flag_units"}
