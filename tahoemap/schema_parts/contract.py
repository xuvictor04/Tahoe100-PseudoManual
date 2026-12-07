"""Schema part of the contract package: the initial axes and entities, the key tables of atlas/effects/keys/ (written
by the effects stage once core is converted), the stage stamps, run_options.json and the files the command line and
the `tahoe` launcher write at the top of OUT (contract 2.0.0, sections 2.2, 2.5, 3.3.7, 5.4, 7.3)."""

from tahoemap.schema import Axis, Col, Entity, FileSpec

PACKAGE = "contract"

AXES = [
    Axis("gene", "gene", "G", "gene tokens in gene_key order (atlas/effects/keys/genes.parquet, column col)"),
    Axis("well", "well", "N", "wells in well key order (atlas/effects/keys/wells.parquet, column w)"),
    Axis("line", "line", "L", "cell lines in line key order, the no-line-id group included (keys/lines.parquet)"),
    Axis("dd", "dd", "D", "drug-doses in dd key order (atlas/effects/keys/dds.parquet)"),
    Axis("drug", "drug", "DR", "drugs in drug_rank order, the vehicle included (atlas/effects/keys/drugs.parquet)"),
    Axis("plate", "plate", "P", "plates in plate rank order (atlas/effects/keys/plates.parquet)"),
    Axis("vp", "vp", "VP", "plate-dose groups in vp order (atlas/effects/keys/vps.parquet)"),
    Axis("profile", "profile", "NP", "profiles (one well x one line) in profile order (keys/profiles.parquet)"),
    Axis("slot", "", "96", "plate positions 0..95, row-major (A01 = 0, A12 = 11, H12 = 95)"),
    Axis("lane", "", "2", "two lanes of one value (0 and 1), as the file's definition states"),
]

ENTITIES = [
    Entity("gene", "atlas/effects/keys/genes.parquet", "col", "gene_key_tie_group",
           ("token_id", "symbol", "ensembl_id"), PACKAGE),
    Entity("line", "atlas/effects/keys/lines.parquet", "line", "line_key_tie_group",
           ("cell_line_id", "cell_name", "depmap_id", "cellosaurus_id"), PACKAGE),
    Entity("plate", "atlas/effects/keys/plates.parquet", "plate", "plate_rank_tie_group", ("plate_label",), PACKAGE),
    Entity("well", "atlas/effects/keys/wells.parquet", "w", "well_key_tie_group", ("sample",), PACKAGE),
    Entity("drug", "atlas/effects/keys/drugs.parquet", "drug_rank", "drug_key_tie_group", ("drug",), PACKAGE),
    Entity("dd", "atlas/effects/keys/dds.parquet", "dd", "dd_key_tie_group", ("drug",), PACKAGE),
    Entity("vp", "atlas/effects/keys/vps.parquet", "vp", None, (), PACKAGE),
    Entity("profile", "atlas/effects/keys/profiles.parquet", "profile", None, (), PACKAGE),
]

_RT = "sum of the entity's counts over every profile it holds (int64, rint of the float64 sum)"
_DG = ("data digest: 32 hex characters of two uint64 lanes summed over the entity's profiles (keys.entity_digests; "
       "for genes keys.DigestAccumulator)")


def _key(name, dtype, entity, definition):
    return Col(name, dtype, "key", definition, entity=entity, order="asc")


def _tie(name, dtype, definition):
    return Col(name, dtype, "tie", definition)


def _keytable(path, rows, definition, columns, keys, tie_group=""):
    return FileSpec(path=path, stage="effects", package=PACKAGE, kind="parquet", definition=definition,
                    columns=tuple(columns), rows=rows, keys=keys, tie_group=tie_group)


_GROUP = "output position of the tie group's first row when the group holds more than one row, else -1"
_SIZE = "rows in the tie group (1 when alone)"

KEY_FILESPECS = [
    _keytable("atlas/effects/keys/genes.parquet", "G",
              "gene tokens sorted by reads_total descending, then data_digest; token_id orders a tie group", [
                  _key("col", "int32", "gene", "gene index: position in gene_key order (0-based)"),
                  Col("token_id", "int64", "label", "the token's id in Tahoe's gene metadata", entity="gene",
                      label_field="token_id"),
                  Col("symbol", "string", "label", "gene symbol from Tahoe's gene metadata; the distinct values "
                      "';'-joined when the token has several metadata rows", entity="gene", label_field="symbol",
                      key_list=";", multiset=True),
                  Col("ensembl_id", "string", "label", "Ensembl id from Tahoe's gene metadata; the distinct values "
                      "';'-joined when the token has several metadata rows", entity="gene", label_field="ensembl_id",
                      key_list=";", multiset=True),
                  Col("reads_total", "int64", "statistic", _RT, unit="reads"),
                  Col("data_digest", "string", "key", _DG, entity="gene"),
                  _tie("gene_key_tie_group", "int32", _GROUP),
                  _tie("gene_key_tie_size", "int32", _SIZE)], ("col",), "gene_key_tie_group"),
    _keytable("atlas/effects/keys/lines.parquet", "L",
              "cell lines (and the group of cells with no line id) sorted by reads_total descending, then "
              "data_digest; cell_line_id orders a tie group", [
                  _key("line", "int16", "line", "line index: position in line key order (0-based)"),
                  Col("cell_line_id", "string", "label", "the line's id in the source ('' for the no-line-id group)",
                      entity="line", label_field="cell_line_id"),
                  Col("no_line_id", "bool", "design", "True for the group of cells without a line id"),
                  Col("n_cells", "int64", "statistic", "cells of the line over every profile", unit="cells"),
                  Col("reads_total", "int64", "statistic", _RT, unit="reads"),
                  Col("data_digest", "string", "key", _DG, entity="line"),
                  _tie("line_key_tie_group", "int16", _GROUP),
                  _tie("line_key_tie_size", "int16", _SIZE)], ("line",), "line_key_tie_group"),
    _keytable("atlas/effects/keys/plates.parquet", "P",
              "plates sorted by reads_total descending, then data_digest; the plate label orders a tie group", [
                  _key("plate", "int16", "plate", "plate index: position in plate rank order (0-based)"),
                  Col("plate_label", "string", "label", "the plate's label in the source", entity="plate",
                      label_field="plate_label"),
                  Col("reads_total", "int64", "statistic", _RT, unit="reads"),
                  Col("data_digest", "string", "key", _DG, entity="plate"),
                  _tie("plate_rank_tie_group", "int16", _GROUP),
                  _tie("plate_rank_tie_size", "int16", _SIZE)], ("plate",), "plate_rank_tie_group"),
    _keytable("atlas/effects/keys/wells.parquet", "N",
              "wells sorted by plate, slot (-1 after 95), reads_total descending, data_digest; the sample label "
              "orders a tie group", [
                  _key("w", "int32", "well", "well index: position in well key order (0-based)"),
                  Col("sample", "string", "label", "the well's sample label in the source", entity="well",
                      label_field="sample"),
                  Col("plate", "int16", "key_ref", "plate index of the well", entity="plate"),
                  Col("slot", "int16", "design", "plate position 0..95, row-major (A01 = 0, H12 = 95); -1 when "
                      "unknown"),
                  Col("reads_total", "int64", "statistic", _RT, unit="reads"),
                  Col("data_digest", "string", "key", _DG, entity="well"),
                  _tie("well_key_tie_group", "int32", _GROUP),
                  _tie("well_key_tie_size", "int32", _SIZE),
                  _tie("well_plate_tied", "bool", "True when the well's plate has plate_rank_tie_size > 1")],
              ("w",), "well_key_tie_group"),
    _keytable("atlas/effects/keys/drugs.parquet", "DR",
              "drugs (the vehicle among them) sorted by reads_total descending, then data_digest; the drug label "
              "orders a tie group", [
                  _key("drug_rank", "int32", "drug", "drug index: position in drug key order (0-based)"),
                  Col("drug", "string", "label", "the drug's label in the source", entity="drug", label_field="drug"),
                  Col("is_vehicle", "bool", "design", "True for the labels the vehicle rule matches (D4)"),
                  Col("reads_total", "int64", "statistic", _RT, unit="reads"),
                  Col("data_digest", "string", "key", _DG, entity="drug"),
                  _tie("drug_key_tie_group", "int32", _GROUP),
                  _tie("drug_key_tie_size", "int32", _SIZE)], ("drug_rank",), "drug_key_tie_group"),
    _keytable("atlas/effects/keys/dds.parquet", "D",
              "drug-doses sorted by drug_rank, conc (NaN last), reads_total descending, data_digest; the dose label "
              "orders a tie group", [
                  _key("dd", "int32", "dd", "drug-dose index: position in dd key order (0-based)"),
                  Col("drug_rank", "int32", "key_ref", "drug index of the drug-dose", entity="drug"),
                  Col("drug", "string", "label", "the drug's label in the source", entity="drug", label_field="drug"),
                  Col("dose", "string", "label", "the dose label in the source (text of drugname_drugconc)",
                      entity="dd"),
                  Col("conc", "float64", "design", "the parsed concentration of the dose; 0.0 for the vehicle",
                      nullable=True),
                  Col("unit", "string", "design", "the unit of conc as written in the source"),
                  Col("is_vehicle", "bool", "design", "True for the vehicle's doses (D4)"),
                  Col("half", "int8", "design", "compound half 0 or 1 of the drug (keys.compound_halves)"),
                  Col("reads_total", "int64", "statistic", _RT, unit="reads"),
                  Col("data_digest", "string", "key", _DG, entity="dd"),
                  _tie("dd_key_tie_group", "int32", _GROUP),
                  _tie("dd_key_tie_size", "int32", _SIZE),
                  _tie("dd_drug_tied", "bool", "True when the drug has drug_key_tie_size > 1")],
              ("dd",), "dd_key_tie_group"),
    _keytable("atlas/effects/keys/vps.parquet", "VP",
              "plate-dose groups sorted by plate, conc (NaN last); the dose label orders equal rows", [
                  _key("vp", "int32", "vp", "plate-dose group index: position in vp order (0-based)"),
                  Col("plate", "int16", "key_ref", "plate index of the group", entity="plate"),
                  Col("conc", "float64", "design", "the parsed concentration of the group's dose", nullable=True),
                  Col("dose", "string", "label", "the dose label in the source", entity="vp"),
                  Col("n_drug_wells", "int32", "statistic", "wells of the group that hold a drug other than the "
                      "vehicle", unit="wells"),
                  _tie("vp_plate_tied", "bool", "True when the group's plate has plate_rank_tie_size > 1")],
              ("vp",)),
    _keytable("atlas/effects/keys/profiles.parquet", "NP",
              "profiles (one well x one line, the no-line-id group included) sorted by w, line", [
                  _key("profile", "int32", "profile", "profile index: position in profile order (0-based)"),
                  Col("w", "int32", "key_ref", "well index of the profile", entity="well", order="asc"),
                  Col("line", "int16", "key_ref", "line index of the profile", entity="line", order="asc"),
                  Col("n_cells", "int32", "statistic", "cells summed in the profile", unit="cells"),
                  Col("reads_total", "int64", "statistic", "sum of the profile's counts (int64, rint of the float64 "
                      "sum)", unit="reads"),
                  Col("fingerprint", "uint64", "key", "profile fingerprint pf of keys.profile_fingerprints")],
              ("profile",)),
]

_RF = "run_fact"
STAMP = FileSpec(
    path="stages/*.json", stage="", package=PACKAGE, kind="json",
    definition="the stamp of one stage, written by common.stamp_stage after the stage ran (2.5)",
    columns=(
        Col("stage", "string", "text", "the stage name of the record"),
        Col("version", "int64", "statistic", "the stage's method version"),
        Col("contract", "string", "statistic", "the contract version the stage ran under"),
        Col("finished", "string", _RF, "local time the stage finished (YYYY-MM-DD HH:MM:SS)"),
        Col("minutes", "float64", _RF, "wall time of the stage", unit="minutes", nullable=True),
        Col("peak_rss_mb", "float64", _RF, "peak resident memory of the process", unit="MB", nullable=True),
        Col("peak_private_gb", "float64", _RF, "peak private memory of the process", unit="GB", nullable=True),
        Col("options.*", "json", "option_record", "the value in force of the option whose dest is the key "
            "(every RESULT and RECORDED option of the stage)", nullable=True, option="*"),
        Col("vehicle.rule", "string", "option_record", "'prefix' (labels starting with DMSO) or 'name' (--vehicle)",
            nullable=True, option="vehicle"),
        Col("vehicle.value", "string", "option_record", "the prefix or the label of the vehicle rule", nullable=True,
            option="vehicle"),
        Col("vehicle.matched", "list<string>", "label", "the drug labels the vehicle rule matches, sorted",
            nullable=True, entity="drug", label_field="drug"),
        Col("vehicle.n_labels", "int64", "statistic", "number of drug labels the vehicle rule matches",
            nullable=True),
        Col("inputs.*.version", "int64", "statistic", "version of an input stage when this stage ran",
            nullable=True),
        Col("inputs.*.finished", "string", _RF, "finish time of an input stage when this stage ran", nullable=True),
        Col("inputs.build.partial", "bool", "statistic", "the build ran on a download with files missing",
            nullable=True),
        Col("inputs.build.limit_files", "int64", "statistic", "--limit-files of the build (0: every file)",
            nullable=True),
        Col("inputs.build.file_list_source", "string", "statistic", "where the build read its list of files",
            nullable=True),
        Col("inputs.build.n_files_missing", "int64", "statistic", "expression files the build did not find",
            nullable=True),
        Col("flags_mode.flags", "string", "flag", "flags.mode() when the stage ran (normal, blank, random:<seed>)"),
        Col("flags_mode.thresholds", "string", "flag", "flags.thresholds_mode() when the stage ran"),
        Col("skipped", "list<string>", "option_record", "stages named by --skip in the run", option="skip"),
        Col("info.removed_unmatched", "json", _RF, "files cli removed from the stage folder before the stage ran "
            "because no FileSpec matches them: [{path, bytes}]", nullable=True),
        Col("info.flag_thresholds.*.*", "float64", "flag_record", "a flag threshold in effect when the stage ran "
            "(flag id, threshold name; common.stage_records, 3.1.10), when the stage returned that record",
            nullable=True),
        Col("info.*", "json", "statistic", "the record the stage returned (numbers and counts of the stage)",
            nullable=True),
        Col("info.*.*", "json", "statistic", "a value of a nested record the stage returned", nullable=True),
        Col("info.data", "string", _RF, "the data folder the build read (build stamp only)", nullable=True),
        Col("info.n_files", "int64", _RF, "expression files the build read (depends on the source layout; build "
            "stamp only)", nullable=True),
        Col("info.n_files_expected", "int64", _RF, "expression files the build expected (depends on the source "
            "layout; build stamp only)", nullable=True),
        Col("vehicle.matched.*", "string", "label", "one drug label the vehicle rule matches", nullable=True,
            entity="drug", label_field="drug"),
        Col("vehicle", "json", "option_record", "null for a stage without a vehicle rule", nullable=True,
            option="vehicle"),
        Col("inputs", "json", "statistic", "{} for a stage without input stages", nullable=True),
    ))

_TOP = [
    FileSpec(path="run_options.json", stage="", package=PACKAGE, kind="json",
             definition="the result options given to earlier runs on this output folder, remembered by cli",
             columns=(Col("*", "json", "option_record", "the value of the option whose dest is the key",
                          nullable=True, option="*"),), required=False),
    FileSpec(path="run.log", stage="", package=PACKAGE, kind="txt", text_rule="exact", required=False,
             definition="the log of the pipeline commands on this output (cli)",
             columns=(Col("*", "string", _RF, "log lines with times"),)),
    FileSpec(path="console.log", stage="", package=PACKAGE, kind="txt", text_rule="exact", required=False,
             definition="the console of the last background job of the tahoe launcher",
             columns=(Col("*", "string", _RF, "console lines"),)),
    FileSpec(path="console.log.prev", stage="", package=PACKAGE, kind="txt", text_rule="exact", required=False,
             definition="the console of the background job before the last one (tahoe launcher)",
             columns=(Col("*", "string", _RF, "console lines"),)),
    FileSpec(path="download.log", stage="", package=PACKAGE, kind="txt", text_rule="exact", required=False,
             definition="the log of the last download of the tahoe launcher",
             columns=(Col("*", "string", _RF, "log lines"),)),
    FileSpec(path=".not_tahoe_input", stage="", package=PACKAGE, kind="txt", text_rule="exact", required=False,
             definition="marker written by common.mark_output: the folder is an output, not Tahoe input data",
             columns=(Col("*", "string", _RF, "one fixed line"),)),
    FileSpec(path=".job.pid", stage="", package=PACKAGE, kind="txt", text_rule="exact", required=False,
             definition="process id of the running background job (tahoe launcher)",
             columns=(Col("*", "string", _RF, "a process id"),)),
    FileSpec(path=".pipeline.lock", stage="", package=PACKAGE, kind="txt", text_rule="exact", required=False,
             definition="lock held by the pipeline command computing on this output (common.PipelineLock)",
             columns=(Col("*", "string", _RF, "process id, start time and command"),)),
    FileSpec(path="atlas/reused_from.json", stage="", package=PACKAGE, kind="json", required=False,
             when="reuse_atlas", definition="the build folder adopted with --reuse-atlas and how it is linked",
             columns=(Col("source", "string", _RF, "the folder the build was adopted from"),
                      Col("how", "string", _RF, "symlink, junction or copy"))),
    FileSpec(path="duplicated_from.json", stage="", package=PACKAGE, kind="json", required=False,
             definition="the record of the duplicate command (source, destination, code, stamps, counts)",
             columns=(Col("*", "json", _RF, "a key of the duplicate record"),)),
]

FILESPECS = KEY_FILESPECS + [STAMP] + _TOP

# Names of source columns, packages and fields that hold a word of BANNED_WORDS; numeric_clean and identifiers allow
# them as identifiers (RX-C3).
SOURCE_IDENTIFIERS = ("truststore", "Driver_Gene_Symbol", "Driver_VarZyg", "Driver_VarType",
                      "Driver_ProtEffect_or_CdnaEffect", "Driver_Mech_InferDM", "Driver_GeneType_DM")
