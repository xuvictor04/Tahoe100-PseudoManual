# 60 - Package `validate-genotype` (round 6)

Binding inputs: `plan/brief.md` (A1-A6, D1-D5, section 4 lessons), `plan/spec/01-contract.md` (version 2.0.0; nothing
here contradicts it; the changes this package needs are listed in section 10 and returned as contract_changes),
`plan/spec/audit/validate-reference.md` (inventory AV-01..AV-29, items VALIDATE-REFERENCE-*),
`plan/spec/audit/direction.md` (inventories AN-10..AN-16, AN-38, AN-40; the genotype, organ and control items), the
routed items of the core, tables, vault, map, lookups-explorer, review-data-docs and tests audits, and the specs of the
packages this one reads: `10-core.md`, `20-tables.md`, `30-space.md`, `40-comparisons.md`. Code replaced:
`tahoemap/validate.py` (VERSION 9, 3,157 lines) and the genotype parts of `tahoemap/direction.py` (`_cell_line_meta`
866-889, `_records` 1590-1627, `allele_change` / `_allele_groups` 1630-1798, `_genotype_groups` 1801-1935,
`_null_groups` 1938-2021 for the overlap columns, `_pseudo_groups` 2024-2076, the genotype parts of `_run` 3965-4046,
the controls 4842-5038), all at e1e107c; `tables._tp53_status` (tables.py:1390-1409) and the cell-line joins of
`tlib.load_cell_lines` / `atlas_core.line_driver_changes` (removed by core and tables; their content arrives here).

## 0. Summary

This package converts the `validate` stage and adds the `genotype` part of the `xref` stage (D2). After it lands:

- `validate` (folder `validation/`, `common.STAGES[10]`, a surface stage, `VERSION = 10`) computes, for every gene
  list of every source it may read, numbers about the list's tokens in the vector space and on the maps, the list's
  mean drug-dose response, every pair of lists, every module unit against every list, every arm token against every
  list it overlaps, every module against every drug-annotation class and organ, the drug-annotation check of the
  drug-dose vectors, the genotype units against every list, and (only with `--with-suite-lists`) the suite's line
  controls and listed pairs. Every number is written; the report shows "k of N" and names the file holding all N.
- There are no labels, label precedence, strong / weak grades, "raised by" / "lowered by" names, driving classes,
  "too general" rule, readings, verdict words, "novel" tables, alert tags (`⚠`), arrows or expectation texts (A5).
  A module is named `M<id>` by every surface; the best list per source is an xref column beside the numbers.
- Cross-references are read only through `xref_registry.read` with this package's `XrefUse` records (A2); the
  AI-compiled lists of `tahoemap/data/control_sets.json` and `drug_classes.json` are read only with
  `--with-suite-lists` and every row they produce carries `source = "suite_list:<file>"` (brief 3.6).
- Flags are registry entries of this package's part computed after the numbers and written only to flag-role units;
  no number, row, order or cut reads a flag (A3). Validate copies flag ids of record of other stages into `flags`
  columns; it computes no alert.
- Seeds are `keys.label_free_seed` of literal purposes and sizes; draws are positions in `gene_key` (col) order; every
  order breaks value ties by a data key and writes tie columns (A6). No process-wide warning filter
  (VALIDATE-REFERENCE-104); a missing input is recorded in `info.json["inputs_missing"]`; any other error is raised
  (VALIDATE-REFERENCE-107).
- The `genotype` xref part (`tahoemap/xref_parts/genotype.py`, folder `xref/genotype/`, order 3) reads the cell-line
  metadata (located through `atlas/file_index.json` with normalised paths, or `--data`), writes every metadata record
  verbatim, joins records to lines by a listed label rule, defines line groups from every recorded field value,
  merges identical line sets into test units, tests every unit on every gene (response, baseline) and every drug-dose
  (cells, selectivity) through `comparisons.test_groups`, with an organ-stratified twin of every test, tests
  label-free pseudo units of the same sizes as the negative control, and writes organ x line-group tables for the
  genotype units and the comparisons line sets and an organ x drug-dose test on `sel_z`. No arrows, signs used
  as verdicts, grades, mechanism texts, "presumed wild type" or "natural knockout" words (D2, A5).
- The e1e107c validation files read by the legacy surfaces are written as header-only legacy units until their last
  reader converts (section 2.18); the standing request `validate-genotype--final` deletes them in round 9.

Owned files (contract 7.3):
- changed: `tahoemap/validate.py`, `tests/test_validate_rules.py` (rewritten);
- new: `tahoemap/xref_parts/genotype.py`, `tahoemap/schema_parts/validate_genotype.py`,
  `tahoemap/surface_parts/validate_genotype.py` (dossier sections X4, X8-X11; FEASIBILITY-3, 9.3),
  `tahoemap/data/flags/validate_genotype.json`, `docs/flags/validate-genotype.md`, `docs/validation.md`,
  `tests/test_xref_genotype.py`, `tests/retire/validate-genotype.txt`, `tests/synth_plants/validate_genotype.py`,
  `plan/notes/validate-genotype.md`, `plan/deliveries/validate-genotype.md`, `plan/requests/validate-genotype--2.md`,
  `--3.md`, `--5.md` (`--1` and `--4` are applied as spec input) and `plan/requests/validate-genotype--final.md` (section 9.2).

Versions: `validate.VERSION = 10` (e1e107c: 9; contract 2.4), `validate.CONTRACT = "2.0.0"`;
`xref_parts.genotype.PART_VERSION = 1`, `xref_parts.genotype.CONTRACT = "2.0.0"` (non-numeric module: `xref_parts`
is in `xref_registry.NON_NUMERIC_MODULES`).

Symbols used below: G, D, L, DR, P, K = `common.Dims` fields; n_v = tokens with a finite `embed/gene_unit.npy` row;
S = lists collected by validate; M = modules (`graph/modules.parquet` rows); A = module units (2.8); U_d = genotype
definition units; U_p = pseudo units (`N_PSEUDO`); U_g = U_d + U_p; S0 = comparisons low-count sets; Q = organs with at
least one line. Real-size estimates (REAL_DIMS, brief section 2): G = 62,713, D = 1,132, L = 50, DR = 380, P = 14,
K = 64; S = 4,100 (19 suite + 50 Hallmark + about 2,600 Reactome + about 1,400 HGNC groups + 2 published lists; the
exact number is counted from `reference/gene_set_index.parquet` when it exists), M = 235, A = 705, U_d = 400, U_p = 60,
S0 = 20,000, Q = 25.

---------------------------------------------------------------------------------------------------------------------

## 1. Inputs, interfaces, parameters, options

### 1.1 Inputs of `validate` (`validate.INPUTS`, read with `common` readers or `xref_registry.read`)

| Input | Units read | Use |
|---|---|---|
| `atlas/effects/keys/genes.parquet` | col, gene_key_tie_group, gene_key_tie_size | token order, tie representatives |
| `atlas/effects/keys/dds.parquet`, `keys/drugs.parquet`, `keys/lines.parquet` | dd, drug_rank, conc, is_vehicle; drug_rank; line, cell_line_id | keys and ties |
| `atlas/effects/info.json` | `parameters.Q_CUT` | the count cut of family q values (no copy of core's constant) |
| `atlas/effects/DD_z.npy`, `DD_z_unscaled.npy`, `DD_lfc.npy`, `DD_lfc_W0.npy` | D x G float32, row blocks | list x drug-dose means (2.5) |
| `embed/gene_unit.npy`, `gene_unit_half1.npy`, `gene_unit_half2.npy` | G x K float32 (NaN rows: no vector) | cosines |
| `embed/drugdose_vectors.npy`, `drugdose_vectors_unscaled.npy`, `embed/drugdoses.parquet` (n_sig_genes), `embed/info.json` (`parameters.min_active`) | D x K | drug-annotation check (2.12) |
| `graph/nodes.parquet` | col, module, arm_code, axis_proj, member_order, x, y, xs, ys | modules, arms, maps |
| `graph/modules.parquet`, `graph/module_pooled_z.npy`, `module_pooled_z_unscaled.npy` | module, n_genes, n_plus, n_minus, arms_opposite; M x D | module tables (2.10, 2.12) |
| `comparisons/gene_line/side.npy` | G x L int8 | lines where a token is not low (lineage numbers, 2.10) |
| `comparisons/controls.json`, `comparisons/info.json` | every key | report section 9 (numbers only) |
| `relations/gene_relations.parquet` | col_a, col_b, cos, abs_cos, half_rule_code, fdr | report section 6 counts (2.15) |
| `tables/drug_line_response.parquet` | dd, line, sel_z, sel_z_unscaled, response_strength, response_strength_uncorrected, measured | line controls (2.13) |
| `tables/dd_pairs.parquet`, `tables/info.json` | dd, dd_b, share, top_share, cheb_min, plate_at_min, n_touching_well_pairs; `neighbour`, `neighbour_flags` | report section 4 |
| flags of record | `<stage>/flags/<id>.npy` / `_record.parquet` of the dd-level and gene-level registry entries of core, tables, embed, xref (`flags.read_mask`, `flags.read_set`) | `flags` columns (copied ids) |
| `reference/gene_set_index.parquet`, `reference/gene_set_members.parquet` (XrefUse) | set_id, source, set_name, set_source_id, n_listed; set_id, member_index, cols | reference lists (every source present; 2.2) |
| `reference/genes.parquet` (XrefUse) | col, chrom | chromosome Y counts (2.10) |
| `xref/effects/list_members.parquet`, `xref/effects/modules.parquet` (XrefUse) | list_id, member_index, list_kind, cols; module_x, list_id, list_name, list_kind, source, n_listed | published lists (list_kind 0) and, with the option, suite lists (list_kind 1, 2) (2.2) |
| `control_sets.json` through `xref_parts.effects.suite_sets(opts)` / `mechanisms.suite_rules(opts)` (only with `--with-suite-lists`; `None` otherwise) | `opposite_pairs`, `line_controls` | listed pairs (2.7), line controls (2.13) |
| `xref/effects/cc_pred.npy` (dd, gene) and `cc_pred_W0.npy` (50 4.3) (XrefUse) | the cell-cycle prediction per (drug-dose, token) | list cell-cycle share (2.5) |
| `xref/crossref/read_sharing_pairs.parquet` (XrefUse) | col_lo, col_hi | read-sharing counts (2.8, 2.10) |
| `xref/crossref/drugs.parquet`, `xref/crossref/drug_pairs.parquet` (XrefUse) | drug_rank, `moa-broad`, `moa-fine`, moa_texts; dd, dd_b, same_molecule | drug classes and molecule pairs (2.12) |
| `xref/crossref/gene_pairs.parquet` (XrefUse) | col_lo, col_hi, n_shared_sets, string_score, shared_set_or_string_link | listed-link counts of relations pairs (report section 6) |
| `xref/crossref/suite_drug_classes.parquet`, `suite_class_index.parquet`, `line_controls.parquet` (XrefUse; only with `--with-suite-lists`) | drug_rank, class_key; class_index, class_key; control_index, name, line rule fields, drug_ranks | suite classes (2.12), line controls (2.13) |
| `xref/genotype/*` (XrefUse; this package) | units, definitions, records, lines, organs, response arrays (`T`, `log10_q_unit`) | 2.11, 2.14, report section 8 |

A missing optional input (reference not run, xref part not run, comparisons absent on a legacy run) leaves the units
that need it written with NaN / empty values and is listed in `info.json["inputs_missing"]` as
`{"path": ..., "units": [...]}`; a missing required input (`embed/gene_unit.npy`, `graph/nodes.parquet`,
`atlas/effects/keys/*`) stops the stage with a message naming the file (`common.read_*` raise). No `try/except
Exception: pass` remains (VALIDATE-REFERENCE-107).

### 1.2 Inputs of the genotype part (`genotype.INPUTS`)

| Input | Units read | Use |
|---|---|---|
| cell-line metadata (Tahoe `cell_line_metadata*.parquet`) | `cell_name`, `Cell_ID_DepMap`, `Cell_ID_Cellosaur` and the seven columns of `xref_registry.XREF_SOURCE_COLUMNS["cell_line"]` (the organ and the six alteration columns), every row; other columns are counted, not read | records (3.2) |
| `atlas/file_index.json` | `cell_line` (list of paths), `data_dir` | metadata location (3.1) |
| `atlas/effects/keys/lines.parquet`, `atlas/effects/lines.csv` | line, cell_line_id, no_line_id; cell_name | line join (3.2) |
| `atlas/effects/keys/genes.parquet` | col, symbol | symbol rule (3.2) |
| `comparisons/gene_line/side.npy`, `comparisons/line_sets.parquet`, `comparisons/info.json` | G x L; cset, set_kind, lines_low, lines_other, genes; parameters | x_low columns (3.4), set overlaps and records (3.5, 3.7), pseudo-unit rule (3.5) |
| `tables/drug_line_response.parquet` | dd, line, sel_z, sel_z_unscaled, measured | organ x drug-dose tests (3.7) |
| comparisons arrays through `comparisons.test_groups` | as comparisons 1.2 | the tests (3.6) |
| `reference/genes.parquet` | col, symbol fields used by `reference.symbol_tokens` | record gene text to tokens (3.2) |

`genotype.INPUTS` is the dict of these paths; `XREF_PARTS` declares them in `reads` (`"source:cell_line:<column>"`
entries for the metadata columns, written from `xref_registry.XREF_SOURCE_COLUMNS` by position; RX-C3 of 50-xref).

### 1.3 Interfaces

```python
# tahoemap/validate.py
CONTRACT = "2.0.0"
VERSION = 10
INPUTS: dict[str, str]
def run_stage(out: str, opts: argparse.Namespace) -> dict      # the stamp "info": dims, counts, minutes
def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need
def collect_lists(out: str, with_suite_lists: bool) -> ListSet  # 2.2 (public for tests)
def auroc(pos: np.ndarray, neg: np.ndarray) -> float            # ties count 1/2 (VALIDATE-REFERENCE-17 KEEP)
def list_stats(U: np.ndarray, rows: np.ndarray, bg_cos: np.ndarray, bg_abs: np.ndarray) -> dict   # 2.4 per list
def pair_stats(U, maps, module, arm, rows_a, rows_b, bg_cos) -> dict   # 2.7 distribution statistics of one pair
def map_mixing(xy, ia, ib, k=MIX_K) -> float                    # kept name (checks.py imports it); tie rule of 2.7
def line_auroc_test(x: np.ndarray, group: np.ndarray, n_perm: int, seed: int) -> tuple[float, float, str, int]
    # (auroc, log10_p, p_method "exact" | "monte_carlo", n_perm used); 2.13
DEPRECATED = {"README": "explorer-app", "TL_WORDS": "harness", "DRIVER_MIN_Z": "harness",
              "LINEAGE_MAX_SHARE": "harness"}   # served by module __getattr__ (section 6.3 of space precedent)
```
- `run_stage` reads `opts.with_suite_lists`, `opts.memory_gb`; no other option changes a validate value. It does not
  read `site_url` (the report links files under OUT by relative path) or `truth` (planted answers are checked by the
  tests, VALIDATE-REFERENCE-99).
- `validate.README` (deprecated, for `explorer._column_docs` until explorer-app) returns `schema.readme("validate")`
  (same meaning: the column documentation; the "## <file> - <what>" / "| `col` | definition |" format the explorer's
  `validation_docs` parses is the contract's README format, 5.8). `TL_WORDS`, `DRIVER_MIN_Z`, `LINEAGE_MAX_SHARE` return
  their e1e107c values for the legacy check blocks until the harness deletes those blocks (section 8.6); converted
  code never reads them.

```python
# tahoemap/xref_parts/genotype.py
CONTRACT = "2.0.0"
PART_VERSION = 1
INPUTS: dict[str, str]
def run_part(out: str, opts: argparse.Namespace) -> dict       # writes xref/genotype/*; returns the part's info block
def need_part(dims: common.Dims, opts: argparse.Namespace) -> common.Need
def locate_metadata(out: str, data: str | None) -> dict        # 3.1: {"status", "paths", "candidates", ...}
def join_lines(meta: pd.DataFrame, lines: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]   # 3.2: line, matched_by
def change_codon(text: str) -> tuple[str, int, str] | None     # 3.4 codon rule
def definitions(records: pd.DataFrame, recorded: np.ndarray, L: int, with_suite_lists: bool) -> pd.DataFrame  # 3.4
def units(defs: pd.DataFrame) -> pd.DataFrame                  # 3.5 (definition units)
def pseudo_units(units: pd.DataFrame, csets: pd.DataFrame, L: int) -> pd.DataFrame   # 3.5
```
- The xref stage (`tahoemap/xref.py`, owned by xref) calls `run_part` when `genotype` is in `opts.xref_parts`, after
  the effects and crossref parts, and merges the returned block into `xref/info.json["parts"]["genotype"]` and the
  part's README block into `xref/README.md`, keeping the blocks of parts run earlier (lesson; spec input to xref,
  9.3). `xref.need` combines the parts' `need_part` (xref 3.1: largest memory, summed disk).
- `run_part` reads `opts.data` (metadata location), `opts.with_suite_lists` (the suite hotspot definitions, 3.4) and
  `opts.memory_gb`; nothing else.

### 1.4 Parameters (module constants registered as `Param` in `schema_parts/validate_genotype.py`)

`tahoemap/validate.py` (stage `validate`; written to `validation/info.json["parameters"]`):

| Name | Value | Unit | Definition |
|---|---|---|---|
| `RANDOM_PAIRS` | 20,000 | pairs | random token pairs of the background distribution of cosines (e1e107c N_RANDOM) |
| `NULL_SETS` | 200 | sets | random token sets per list size for the random-set p of a list (e1e107c N_NULL) |
| `SET_TOP_DD` | 5 | drug-doses | drug-doses per list in the `dd_up` / `dd_down` columns ("5 of N"; e1e107c TOP_DD) |
| `MIX_K` | 5 | tokens | nearest map neighbours per token in map_mixing |
| `LINE_PERM` | 2,000 | arrangements | line controls: exact enumeration when C(n, k) - 1 <= LINE_PERM, else LINE_PERM random arrangements |
| `LINEAGE_CORE` | 0.5 | share | a line is a core line of a module when at least this share of the members are not low there (2.10) |
| `MOD_TOP_DD` | 10 | drug-doses | module x class: drug-doses counted among the module's MOD_TOP_DD strongest by signed module_pooled_z |
| `MOD_Z` | 3.0 | z | module x class: drug-doses of the class with signed module_pooled_z >= MOD_Z are counted |
| `MOD_TOP_GENES` | 8 | tokens | members per arm in the `top_plus` / `top_minus` columns of modules.csv ("8 of N") |
| `NAME_CHARS` | 60 | characters | report: list and class names longer than this are shown as their first NAME_CHARS - 1 characters and "…" |
| `AUROC_CUT` | 0.6 | AUROC | metrics counts: lists with auroc_cos >= AUROC_CUT (key names state the cut; VALIDATE-REFERENCE-92) |
| `P_RANDOM_CUT` | 0.05 | p | metrics counts: lists with random-set p <= P_RANDOM_CUT |
| `REPORT_LISTS` | 12 | rows | report section 1: lists shown per source ("12 of N") |
| `REPORT_PAIRS` | 25 | rows | report sections 2 and 6: pairs shown ("25 of N") |
| `REPORT_MODULES` | 20 | rows | report section 5: modules shown by n_genes ("20 of N") |
| `REPORT_ROWS` | 25 | rows | report sections 3, 7, 8: rows shown per table ("25 of N") |
| `NB_TABLE_MAX` | 200 | rows | report section 4: drug-dose pairs shown by share ("200 of N") |
| `PAIR_BLOCK_MAX` | 256 | lists | lists per compute block of set_pairs (the block is `min(PAIR_BLOCK_MAX, chunk_size(...))`) |
| `BYTES_PAIR_ROW` | 64 | bytes | need(): bytes per set_pairs row (raw column widths; calibrated once on the scale fixture) |

Removed from validate (no replacement): `N_RANDOM` (renamed), `N_NULL` (renamed), `NULL_SOURCES`, `NULL_POOL`
(random sets are drawn from all n_v tokens), `MIN_SET`, `LABEL_*`, `CURATED_FIRST`, `LABEL_STRONG_*`, `LABEL_GENES`,
`DRIVER_TOP_DD`, `DRIVER_MIN_Z`, `DRIVER_MIN_DRUGS`, `DRIVER_MAX_SHARE` (replaced by the module x class table),
`READSHARE_MODULE_SHARE`, `LINEAGE_MAX_SHARE`, `CHRY_*` (registry thresholds, section 6), `ORGAN_P`, `TAG_*`,
`TL_WORDS`, `TL_CANDIDATE`, `TL_NOT`, `TL_TAHOE`, `NOVEL_TOP`, `NOVEL_LINEAGE`, `LINEAGE_P_STRONG`, `GBA_*`, `OPP_COS`,
`TOGETHER`, `MIX_APART`, `ENRICH_KEEP_P`, `ALERT`, `CC_FLAG`, `NO_MOA`, `CONTROL_JSON` (read through the registry),
`SYNTH_OPPOSITE`, `SOURCES_ORDER`, `PLURAL_NOUNS`, `SET_SOURCES`, `DIR_KIND_WORDS`, `DIR_GRADES`, `RULE_CHANGE`,
`NB_CAVEAT`, `short_name`, `class_plural`, every function of AV-14, AV-16, AV-18, AV-19, AV-26, AV-27.

`tahoemap/xref_parts/genotype.py` (stage `xref`; written to the part block `parameters`):

| Name | Value | Unit | Definition |
|---|---|---|---|
| `N_PSEUDO` | 60 | units | pseudo units (label-free negative control of the genotype units) |
| `PSEUDO_DRAWS` | 200 | draws | candidate draws per pseudo unit |
| `PSEUDO_PHI` | 0.3 | abs(phi) | a draw is accepted when abs(phi) to every testable definition unit is below this ... |
| `PSEUDO_PHI_CSET` | 0.5 | abs(phi) | ... and abs(phi) to every comparisons low-count set with both sides >= PSEUDO_CSET_SIDE lines is below this |
| `PSEUDO_CSET_SIDE` | 5 | lines | the low-count sets entering that rule |
| `ORGAN_PERMS` | 2,000 | permutations | Monte Carlo permutations of the organ x side chi-square statistic per line group |
| `ANTI_MIN_LINES` | 6 | lines | the phi of two definitions is computed over the lines both compare when there are at least this many |
| `GENO_BLOCK_UNITS` | 8 | units | units passed to one `comparisons.test_groups` call |

`JACCARD_CO` (0.5), `PERMS` (200), `Q_CUT` are read from `comparisons/info.json["parameters"]` and
`atlas/effects/info.json["parameters"]` (contract 5.9; no copy). Removed from the old code with no replacement:
`MIN_SIDE` (every definition is written; a unit with fewer than 2 lines on a side has NaN tests: the contrast needs 2),
`TRUNCATING` (definitions use the verbatim variant-type values), `sign_factor`, `TISSUE_P`, `HYPERMUT_MIN_GENES`
(registry threshold, section 6), `ADAGRASIB_REF`, `P53_TARGETS`, `NRF2_TARGETS`, `DNA_DAMAGE_TARGETS` (suite lists in
`control_sets.json`, request 9.3), `HOTSPOTS` (kept only as the suite constant `SUITE_HOTSPOTS`, 3.4).

### 1.5 Options
- `--with-suite-lists` (contract option; result: xref, validate): suite lists, listed pairs, line controls, suite
  classes and suite hotspot definitions.
- `--truth FILE`: the part `OPTIONS` of `schema_parts/validate_genotype.py` redeclares dest `truth` (replacing the
  legacy option) with `result = ()`, `recorded = ()` and help "ground_truth.json of synthetic test data: read by the
  tests, not by any stage", so `tests/run_tests.py` command lines stay valid (VALIDATE-REFERENCE-99).
- No new option.

---------------------------------------------------------------------------------------------------------------------

## 2. The `validate` stage: output files, FileSpecs and algorithms

### 2.1 Conventions used by every validation file
- Entity `vlist` (schema part `ENTITIES`): key file `validation/sets.parquet`, key column `vlist`, no tie column, no
  labels (list ids are cross-reference ids, renamed by no variant), package validate-genotype. Axis `vlist` (entity
  `vlist`, size `rows:validation/sets.parquet`, 40-comparisons C1). `keys.tie_rep(out, "vlist")` is the identity
  (CV2). Entity and axis `vclass` likewise (2.12). Axis `module` and entity `module` are graph's; entities and axes
  `organ`, `geno_unit`, `geno_def` are the genotype part's (section 3; `records.parquet` has no key index, CV2).
- `vlist` = position of the list in the order (source_code asc, list_id asc, members_digest asc). The order uses
  cross-reference identifiers that no variant renames, so `vlist` is the same in every variant (only lists sharing a
  source and list id, ordered by digest, can swap; counted in `duplicate_list_ids`); no number, cut or tie reads it.
- `members_digest` (string, 16 lowercase hex): `blake2b(np.sort(tie_rep(cols)).astype("<i4").tobytes(),
  digest_size=8).hexdigest()` over the list's matched tokens (`keys.tie_rep(out, "gene")`); a list with no token has
  the digest of the empty array. It is a label-free key of the list's membership, used to break value ties.
- Roles: a unit computed from list membership, an annotation, an organ or a genotype record is `xref`; a unit computed
  from numeric inputs only is `statistic` / `value`; flag ids copied from other stages are `flag`; counts of flags
  `flag_tally`. In variant R the xref units may differ (XREF_LABEL; contract change CV1), in N and K they must be SAME
  except the units with a `label_rule` (RULE).
- Every float unit holds NaN where its definition is not computable (fewer than 2 values, zero denominator); the
  counts of NaN per unit go to `info.json["nan_counts"]` (statistic). Every expression where NaN is the defined result
  is wrapped in its own `np.errstate(invalid="ignore", divide="ignore")` block (VALIDATE-REFERENCE-104).
- Every q is computed as `common.bh_log10` of float64 log10 p values and stored as `log10_q` (float32); no stored
  plain p or q (VALIDATE-REFERENCE-38; contract 3.1.8). The report prints p and q with `common.fmt_q(log10_q=...)`.
- A list shown capped in the report states `common.k_of_n(k, n, path)`; lists inside table cells (`dd_up`, ...) are
  the first k of a declared value order and carry `n_*` and `*_n_tied_beyond` columns (A4).
- Files are written with `common.write_table` / `PartWriter` / `open_array` (validated against the FileSpecs);
  `validation/` keeps no file the FileSpecs do not declare (`schema_complete`).

### 2.2 Lists: collection (`collect_lists`; AV-02, AV-03)
Validate defines no symbol match of its own: every list arrives with its tokens matched by the stage that owns the
source (reference rule `symbol_tokens`; xref rule `symbol_match_published_list`), and the units counting matches name
that rule in `Col.label_rule`. Sources and `source_code` (int8): 0 `published` (every list of `xref/effects/modules.parquet` with list_kind
0, from `data:gene_set_lists.json`), 1 `hallmark`, 2 `reactome`, 3 `hgnc_group` (sets of
`reference/gene_set_index.parquet` with that `source`), 4 any other `source` value of that file (source text kept),
5 `suite_list:control_sets` (list_kind 1 and 2, only with `--with-suite-lists`).
Every list of every source is collected and scored (VALIDATE-REFERENCE-10, -11): no minimum size, no source left
out, nothing synthetic (the planted sets are checked by the tests from the truth file, VALIDATE-REFERENCE-99).
- Reference lists: one list per `set_id` of `reference/gene_set_index.parquet`; `list_id` = `set_source_id` (the
  set name when empty), `list_name` = `set_name`, `n_listed` = `n_listed`; tokens = the union of `cols` of the
  set's rows in `reference/gene_set_members.parquet`; `n_symbols_matched` = rows with a non-empty `cols`;
  `n_symbols_multi` = rows with 2 or more `cols` (VALIDATE-REFERENCE-06: a symbol on several tokens adds all of
  them; no lowest-col choice).
- Published and suite lists: one list per row of `xref/effects/modules.parquet` (list_kind 0 published; 1 suite set
  and 2 suite name pattern, present only with the option): `list_id` = the xref `list_id` as 5-digit text (`f"{list_id:05d}"`), `list_name`,
  `citation` = `source`, `n_listed`; tokens = union of `cols` of its `list_members.parquet` rows (pattern lists: the
  rule `proteasome_name_pattern`, named in `label_rule`).
- A source whose file is absent (reference not run, xref part not run) contributes no list and is named in
  `info.json["inputs_missing"]`; `sets.parquet` then has the lists of the other sources.
- Duplicate (source, list_id) rows with equal membership are one list; with different membership both are kept and
  ordered by `members_digest` (the case is counted in `info.json["counts"]["duplicate_list_ids"]`).
- `V` = tokens with a finite `embed/gene_unit.npy` row, in col order (n_v). A list's space rows are its tokens in V
  (`n_in_space`); tokens without a finite row are left out of every cosine and counted in `n_no_vector`
  (VALIDATE-REFERENCE-13: no zero vector, no silent cosine 0).

### 2.3 Background and random-set null (AV-04, AV-06; VALIDATE-REFERENCE-14, -15, -16, -18)
- Background: `rng = np.random.default_rng(keys.label_free_seed("validate.random_pairs", n_v))`;
  `a = rng.integers(0, n_v, RANDOM_PAIRS)`, `b = (a + rng.integers(1, n_v, RANDOM_PAIRS)) % n_v` (positions in V, col
  order); `bg_cos = sort(sum(U[V[a]] * U[V[b]], axis=1))` in float64, `bg_abs = sort(abs(...))`. With n_v < 2 both are
  empty and every AUROC is NaN.
- `auroc(pos, neg)` = (sum over x in pos of (#neg < x + 0.5 #neg == x)) / (len(pos) len(neg)), by `searchsorted` on
  the sorted neg (left and right); NaN when either is empty (VALIDATE-REFERENCE-17 KEEP: ties count 1/2).
- Random-set null for size n (2 <= n <= n_v), computed once per distinct `n_in_space` of the lists, sizes ascending:
  `rng = default_rng(label_free_seed("validate.null", n_v, n))`; for i in 0..NULL_SETS-1: `pos = rng.choice(n_v, n,
  replace=False)`; c = upper-triangle cosines of U[V[pos]] (float32 products of an n x n block, values in float64);
  `null_cos[i] = auroc(c, bg_cos)`, `null_abs[i] = auroc(abs(c), bg_abs)`. A list's `log10_p_random_cos =
  log10((1 + #(null_cos >= auroc_cos - 1e-12)) / (1 + NULL_SETS))` (abs likewise); NaN when auroc_cos is NaN. Every
  list of every source gets the p (no 2,000-token or source limit); the n x n block of the largest list is the
  phase's memory peak (4.1).

### 2.4 `validation/sets.parquet` (AV-07, AV-10; VALIDATE-REFERENCE-10..-22, -26, -29)
FileSpec: kind parquet; rows `""` (S, checked against the vlist axis); keys (`vlist`); order `vlist` asc. Definition:
"one row per gene list of every source read: its tokens, their cosines in the vector space against random token
pairs and random token sets, its halves, its top module and its drug-doses with the largest and smallest mean z".

| column | dtype | role | definition |
|---|---|---|---|
| vlist | int32 | key (vlist) | list index (2.1) |
| source | string | xref | source name (2.2) |
| source_code | int8 | xref | 0 published, 1 hallmark, 2 reactome, 3 hgnc_group, 4 other reference source, 5 suite list |
| list_id, list_name, citation | string | xref | identifier, name and citation text of the source ("" when the source gives none) |
| n_listed | int32 | xref | symbols (or set_size) the source lists |
| n_symbols_matched, n_symbols_multi | int32 | xref | listed names matched to >= 1 token / >= 2 tokens (`label_rule` symbol_tokens for source codes 1-4, symbol_match_published_list for 0 and 5; the FileSpec names both, contract 6.1) |
| n_tokens | int32 | xref | matched tokens (same label rules) |
| n_in_space, n_no_vector | int32 | xref | matched tokens with / without a finite gene_unit row |
| members_digest | string | xref | 2.1 |
| mean_cos, median_cos | float32 | xref | mean / median of the cosines of the n_in_space (n_in_space - 1) / 2 token pairs |
| frac_pos | float32 | xref | share of those cosines > 0 |
| auroc_cos, auroc_abs | float32 | xref | auroc(pair cosines, bg_cos); auroc(abs pair cosines, bg_abs) |
| log10_p_random_cos, log10_p_random_abs | float32 | xref | 2.3 |
| mean_cos_half1, mean_cos_half2 | float32 | xref | (abs(sum v)^2 - sum abs(v)^2) / (n (n - 1)) over the list tokens with a finite gene_unit_half1 (half2) row |
| top_module | int32 | xref | module (graph) holding the most list tokens; the smallest module number among equal counts; 0 when none |
| top_module_n | int32 | xref | list tokens in top_module |
| top_module_n_tied | int16 | tie | modules with the same count as top_module (1 when alone; VALIDATE-REFERENCE-19) |
| top_module_share, top_module_genome_share | float32 | xref | top_module_n / n_in_space; top_module's n_genes / n_v |
| top_module_arm_share | float32 | xref | max(list tokens on arm_code 1, on arm_code -1) / top_module_n within top_module (1 for single-armed modules) |
| n_dd_finite | int32 | xref | drug-doses with a finite set_dd_mean_z |
| dd_up, dd_down | list<int32> | key_ref (dd) | the first SET_TOP_DD drug-doses by set_dd_mean_z desc (asc), ties by dd asc, finite values only (`keys.top_k`; VALIDATE-REFERENCE-21, -22, -29) |
| dd_up_mean_z, dd_down_mean_z | list<float32> | xref | set_dd_mean_z at those drug-doses |
| dd_up_mean_z_unscaled, dd_down_mean_z_unscaled | list<float32> | xref | set_dd_mean_z_unscaled at the same drug-doses (VALIDATE-REFERENCE-26) |
| dd_up_cc_share, dd_down_cc_share | list<float32> | xref | set_dd_cc_share at the same drug-doses (VALIDATE-REFERENCE-25) |
| dd_up_n_tied_beyond, dd_down_n_tied_beyond | int32 | tie | `keys.top_k` n_tied_beyond |
| dd_up_flags, dd_down_flags | list<string> | flag | per listed drug-dose: the dd-level flag ids of record set there (core, tables, embed, xref registry entries at level ["dd"], `flags.ids_column`; VALIDATE-REFERENCE-23, -24) |
| dd_up_n_flagged, dd_down_n_flagged | int8 | flag_tally | listed drug-doses with at least one such flag |
| rank_auroc_cos | int32 | order | 1-based rank by (auroc_cos desc, NaN last, members_digest asc) |
| rank_tie_group, rank_tie_size | int32 | tie | `keys.sort_with_ties` group and size over (auroc_cos, members_digest) |

### 2.5 List x drug-dose arrays (AV-08, AV-09; VALIDATE-REFERENCE-21, -25, -26, -27, -30)
FileSpecs (kind npy, axes (`vlist`, `dd`)):

| file | dtype | role | definition |
|---|---|---|---|
| `validation/set_dd_mean_z.npy` | float32 | xref | mean of DD_z[d, t] over the list's matched tokens t with a finite value |
| `validation/set_dd_mean_z_unscaled.npy` | float32 | xref | the same of DD_z_unscaled (the uncorrected counterpart, D1) |
| `validation/set_dd_n_finite.npy` | int32 | xref | tokens entering set_dd_mean_z |
| `validation/set_dd_mean_lfc.npy` | float32 | xref | mean of DD_lfc[d, t] over the matched tokens with a finite value |
| `validation/set_dd_mean_lfc_w0.npy` | float32 | xref | the same of DD_lfc_W0 (D1) |
| `validation/set_dd_cc_share.npy` | float32 | xref | share of the list's mean change that the cell-cycle model predicts (below) |
| `validation/set_dd_cc_share_w0.npy` | float32 | xref | the same with set_dd_mean_lfc_w0 (D1) |

Algorithm: `Mt` = the G x S token x list matrix (CSR float32, 1 per matched token, all matched tokens). Row blocks of
`b = chunk_size(memory_gb, 16 G, D, fixed_gb=<holds of 4.1 phase D>)` drug-doses (contiguous rows of the D x G
memory maps, sliced, copied, `close_memmap` after the phase): for each input X in (DD_z, DD_z_unscaled, DD_lfc,
DD_lfc_W0): `F = isfinite(X)`, `sums = nan_to_num(X) @ Mt` and `cnt = F @ Mt` (float64 accumulation in CSR column
order, so every output element is the same sum whatever b), `mean = sums / cnt` (NaN where cnt = 0), written into the
held S x D float32 outputs at the block's columns. Cell-cycle share (every list and drug-dose, no flag selects;
VALIDATE-REFERENCE-25, -27): `pred[s, d]` = mean of xref's `cc_pred[d, t]` over the list's tokens t where both
`cc_pred` and `DD_lfc` are finite (the same block sums as above; `cc_pred_W0` with `DD_lfc_W0` for the w0 array);
`share = min(abs(pred) / abs(lfc), 1)` where `sign(pred) == sign(lfc)` and `lfc != 0`, `0` where the signs differ or
`lfc == 0`, NaN where either is NaN (xref 4.2.3 step 5 applied to the list means; `lfc` here is the mean over the
same tokens). The cleared / not-cleared outcome is the registry flag `vlist_dd_cc_share_rule` (section 6). Without
`cc_pred.npy` both share arrays are NaN; without `cc_pred_W0.npy` the w0 array is NaN; `inputs_missing` names them.

### 2.6 `validation/set_pairs.parquet`: every pair of lists (VALIDATE-REFERENCE-31, -32, -35; brief 4 lesson)
FileSpec: kind parquet; rows `S*(S-1)/2` (with S from the vlist axis); keys (`vlist_a`, `vlist_b`); pairs
`PairRule("vlist_a", "vlist_b")`; partition `vlist_a`; order (`vlist_a`, `vlist_b`) asc. Definition: "every pair of
lists once (vlist_a < vlist_b): shared tokens and, with the shared tokens left out of both lists, the mean cross
cosine, module sharing and map centroid distances".

| column | dtype | role | definition |
|---|---|---|---|
| vlist_a, vlist_b | int32 | key_ref (vlist) | the two lists, vlist_a < vlist_b |
| n_shared | int32 | xref | matched tokens in both lists |
| jaccard | float32 | xref | n_shared / matched tokens in either list (NaN when both are empty) |
| n_a_excl, n_b_excl | int32 | xref | space rows of A \ B and of B \ A (the shared tokens dropped from both; VALIDATE-REFERENCE-32 KEEP) |
| mean_cross_cos | float32 | xref | (sum U over A \ B) . (sum U over B \ A) / (n_a_excl n_b_excl) |
| mean_cross_cos_half1, mean_cross_cos_half2 | float32 | xref | the same on gene_unit_half1 / half2 (tokens finite in the half) |
| share_same_module | float32 | xref | cross pairs (a in A \ B, b in B \ A) with module(a) == module(b) > 0, / (n_a_excl n_b_excl) |
| share_opposite_arms | float32 | xref | of those same-module pairs, the share in an arms_opposite module with arm_code(a) = -arm_code(b) (NaN when none) |
| nodal_centroid_dist, signed_centroid_dist | float32 | xref | distance of the mean (x, y) (resp. (xs, ys)) of A \ B and of B \ A over tokens with finite coordinates, / the map spread (sqrt of the summed variances of the two coordinates over every token with finite coordinates) |

Algorithm (streamed in blocks; the first attempt held the cross-cosine blocks of every pair and needed ~19.8 GB at
3,000 lists): every statistic above is bilinear in the two memberships, so it is computed from per-list sums.
1. Per token t in V the dense feature row `f(t)` = [U[t] (K), U1[t] and its finite indicator (K + 1), U2[t] and
   indicator (K + 1), (x, y) and indicator (3), (xs, ys) and indicator (3)] (float64, NaN replaced by 0 where the
   indicator is 0); per list j `Fsum[j] = sum over A_j ∩ V of f(t)` (S x f, f = 3K + 8) and module count vectors
   `C0[j, m]`, `Cp[j, m]`, `Cm[j, m]` (tokens of A_j in module m; on arm_code 1; on arm_code -1; sparse int32).
2. For each list a in vlist order (blocks of `b = min(PAIR_BLOCK_MAX, chunk_size(memory_gb, (8 f + BYTES_PAIR_ROW) S,
   S, fixed))` lists
   form one PartWriter row group): the shared sums `X_a = Mt[A_a, :]^T f(A_a)` (S x f, sparse rows of the tokens of
   a; the row for list b is the sum of f over A_a ∩ A_b) and shared module counts likewise; for every b > a:
   `Sa = Fsum[a] - X_a[b]`, `Sb = Fsum[b] - X_a[b]`, dot products of the corresponding blocks, counts from the
   indicators, module statistics from `(C0[a] - X0_a[b]) . (C0[b] - X0_a[b])` and the arm products. Rows b with
   n_shared = 0 need no correction (X_a[b] = 0). float64 throughout; cast to float32 at the write.
3. Rows are written in (vlist_a, vlist_b) order, one row group per block, `_parts.json` sidecar (contract 3.1.6).
Distribution statistics (median, share negative, AUROC against random pairs, map mixing) need every cross cosine of a
pair (about 1e10 values over all pairs at real size) and are computed only for listed pairs (2.7).

### 2.7 `validation/listed_pairs.parquet` (suite only; AV-11; VALIDATE-REFERENCE-31..-35)
FileSpec: kind parquet; `required = False`; `when = "with_suite_lists"`; rows `""`; keys (`pair`); order `pair` asc.
Definition: "one row per pair listed in the suite file's opposite_pairs: the distribution statistics
of the cross cosines of the two lists, shared tokens left out". Every listed pair has a row; a pair naming a list
that is absent has vlist -1 and NaN statistics (VALIDATE-REFERENCE-35). No reading, no expectation column, no note
text (VALIDATE-REFERENCE-34).

| column | dtype | role | definition |
|---|---|---|---|
| pair | int16 | xref | position of the pair in the suite file's list |
| source | string | xref | "suite_list:control_sets" |
| vlist_a, vlist_b | int32 | key_ref (vlist) | the two lists (-1 when absent) |
| n_shared_dropped, n_a, n_b | int32 | xref | as n_shared, n_a_excl, n_b_excl of 2.6 |
| mean_cross_cos, median_cross_cos | float32 | xref | mean and median of the n_a n_b cross cosines |
| frac_cross_neg | float32 | xref | share of cross cosines < 0 |
| auroc_anti | float32 | xref | auroc(-cross cosines, -bg_cos): P(cross cos < random-pair cos), ties 1/2 |
| mean_cross_cos_half1, mean_cross_cos_half2, within_cos_a, within_cos_b | float32 | xref | as 2.6 and 2.4 (within: mean pair cosine of A \ B, of B \ A) |
| share_same_module, share_opposite_arms, nodal_centroid_dist, signed_centroid_dist | float32 | xref | as 2.6 |
| nodal_mixing, signed_mixing | float32 | xref | `map_mixing` on (x, y) / (xs, ys) (below) |
| n_tied_at_k | int32 | tie | neighbour slots shared fractionally at the k-th distance (below) |

`map_mixing(xy, ia, ib, k)`: tokens of A \ B and B \ A with finite coordinates (NaN when a side has < 2); kk =
min(k, n - 1); for each token i the distances to the other n - 1 tokens (Euclidean, float64); the tokens strictly
closer than the kk-th smallest distance count 1, the tokens at exactly that distance share the remaining
kk - (#closer) slots equally (VALIDATE-REFERENCE-33: no row-order tie-break; `n_tied_at_k` counts tokens i with such a
tie); other_i = weighted count from the other list / kk; r_i = other_i / (|other list| / (n - 1)); result = (mean r
over A \ B + mean r over B \ A) / 2. The e1e107c name and signature are kept (checks.py imports it).

### 2.8 `validation/enrichment.parquet`: module units x lists (AV-12; VALIDATE-REFERENCE-36..-40)
Units: for each module m of `graph/modules.parquet` (module order): (m, 0) every member; and when `arms_opposite`:
(m, 1) members with arm_code 1, (m, -1) members with arm_code -1. Every unit with at least one member is tested,
one-member arms included (VALIDATE-REFERENCE-36); A = number of units. Universe N = n_v. For unit u (n_u tokens) and
list s (K_s = n_in_space): `O = |u ∩ s|`; `log10_p = hypergeom.logsf(O - 1, N, K_s, n_u) / ln 10` for O >= 1 and 0
for O = 0; `log10_q = common.bh_log10` over all A x S entries (the O = 0 entries enter with log10_p = 0, as the
e1e107c family did). Rows written: every entry with O >= 1 (VALIDATE-REFERENCE-37); the A x S - rows entries with
O = 0 are counted in `info.json["counts"]["enrichment_overlap_0"]`.

FileSpec: kind parquet; rows `""`; keys (`module`, `arm_code`, `vlist`); partition `module`; order (`module`,
`arm_pos`, `log10_p`, `members_digest`) asc; tie_group `tie_group`. Definition: "one row per (module unit, list)
with at least one shared token: hypergeometric overlap test over the tokens with a vector".

| column | dtype | role | definition |
|---|---|---|---|
| module | int32 | key_ref (module) | module |
| arm_code | int8 | statistic | 0 every member, 1 / -1 an arm of an arms_opposite module |
| arm_pos | int8 | statistic | 0, 1, 2 for arm_code 0, 1, -1 (the row order) |
| vlist | int32 | key_ref (vlist) | list |
| n_unit | int32 | statistic | members of the unit |
| n_list_in_space | int32 | xref | K_s |
| overlap | int32 | xref | O |
| expected | float64 | xref | n_unit K_s / N (unrounded; VALIDATE-REFERENCE-38) |
| fold | float64 | xref | O / expected |
| log10_p, log10_q | float32 | xref | above |
| overlap_cols | list<int32> | key_ref (gene) | the shared tokens in graph `member_order` (abs axis_proj desc, col asc; VALIDATE-REFERENCE-39) |
| overlap_n_read_sharing | int32 | xref | shared tokens in a `read_sharing_pairs` row with another shared token |
| overlap_independent | int32 | xref | connected groups of the shared tokens under the `read_sharing_pairs` rows among them (a token without such a pair is its own group; the count xref 5.1 names `independent_overlap`) |
| members_digest | string | xref | the list's digest (2.1) |
| tie_group, tie_size | int32 | tie | `keys.sort_with_ties` over (module, arm_pos, log10_p, members_digest): rows equal on all four (identical memberships), within a group by vlist |

Memory: the overlap counts are `Mu^T Mt` (A x S, sparse products), log10_p and the BH copy are dense A x S float64
(4.1 phase E).

### 2.9 `validation/arm_gene_list_cos.parquet`: arm tokens against overlapping lists (AV-21; VALIDATE-REFERENCE-65..-68)
For every arm unit (arm_code 1 / -1 of arms_opposite modules; the unit with arm_code 0 of the other modules) and every
list s with O >= 1 on it, for every token g of the unit: I = shared tokens of the unit and s except g; `n_annotated =
|I|`; `mean_cos = U[g] . (sum U[I]) / n_annotated`; `max_cos = max over I of U[g] . U[i]`; half cosines likewise on
the half units (tokens finite in the half); `in_list` = g is a token of s. NaN when n_annotated = 0. No q cut, set
size cut, annotated minimum, cosine cut or per-gene cap (VALIDATE-REFERENCE-66); no membership claim
(VALIDATE-REFERENCE-65).

FileSpec: kind parquet; rows `""`; keys (`col`, `vlist`); partition `col`; order (`col`, `vlist`) asc. Definition:
"one row per (token of a module arm, list sharing tokens with that arm): the token's mean and largest cosine to the
list's other tokens in the arm".

| column | dtype | role | definition |
|---|---|---|---|
| col | int32 | key_ref (gene) | the token |
| vlist | int32 | key_ref (vlist) | the list |
| in_list | bool | xref | the token is one of the list's tokens |
| n_annotated | int16 | xref | |I| |
| mean_cos, max_cos | float32 | xref | above |
| mean_cos_half1, mean_cos_half2 | float32 | xref | above on the half units |

Algorithm per arm unit (module order): `Sums = Mt[u, s_list]^T U[u]` (lists x K), `mean = U[u] @ Sums^T` corrected
for g in I (subtract 1, divide by n_annotated); `max_cos` from `U[u] @ U[u]^T` (n_u x n_u, float32, the largest arm
is the phase peak) masked by each list's members. Rows of all arms are sorted by (col, vlist) through column
temporaries `validation/_tmp/arm_gene_list_cos/` (closed and deleted after the write; counted in `tmp_bytes`).

### 2.10 `validation/modules.csv` and `validation/module_organs.parquet` (AV-13, AV-17, AV-18, AV-19)
`modules.csv` FileSpec: kind csv; rows `""` (M); keys (`module`); order `module` asc. Definition: "one row per
module: its members, the overlap test of each source's list with the smallest p over the module's units, read-sharing
counts, line counts and chromosome Y counts". No label, label_source, display text, alert, grade or drug-class name
(VALIDATE-REFERENCE-41..-43, -49, -59); every surface names the module `M<id>` (MAP-19).

| column | dtype | role | definition |
|---|---|---|---|
| module | int32 | key (module) | module |
| n_genes, n_plus, n_minus | int32 | statistic | graph/modules.parquet |
| top_plus, top_minus | list<int32> | key_ref (gene) | the first MOD_TOP_GENES members of arm_code 1 (-1) in graph `member_order` (abs axis_proj desc, col asc; "8 of n_plus"; VALIDATE-REFERENCE-47, -48) |
| top_plus_n_tied_beyond, top_minus_n_tied_beyond | int16 | tie | members beyond the cut with the same abs axis_proj as the last listed one |
| top_plus_n_flagged, top_minus_n_flagged | int8 | flag_tally | listed members with >= 1 gene-level flag of record (marks moved to a count, CORE-09) |
| `best_<c>_vlist` (c in published, hallmark, reactome, hgnc_group, other, suite) | int32 | key_ref (vlist) | the list of source code c with the smallest log10_p among the module's enrichment rows (ties: members_digest asc, then vlist asc); -1 when none |
| `best_<c>_arm_code` | int8 | xref | its unit's arm_code |
| `best_<c>_overlap` | int32 | xref | its overlap |
| `best_<c>_fold` | float64 | xref | its fold |
| `best_<c>_log10_p`, `best_<c>_log10_q` | float32 | xref | its log10 p and q |
| `best_<c>_n_tied` | int16 | tie | rows of source c of the module with the same log10_p (1 when alone) |
| n_lists_q_lt | int32 | xref | enrichment rows of the module with log10_q < log10(Q_CUT) |
| n_read_sharing_members | int32 | xref | members in a `read_sharing_pairs` row with another member (VALIDATE-REFERENCE-45) |
| n_read_sharing_groups | int32 | xref | connected groups (>= 2 members) of those pairs |
| median_lines_not_low | float32 | statistic | median over members of the lines where comparisons `gene_line/side` != 1 |
| n_core_lines | int16 | statistic | lines where at least LINEAGE_CORE of the members have side != 1 |
| core_lines | list<int32> | key_ref (line) | those lines, line asc |
| n_chry_members | int32 | xref | members whose reference `chrom` is "Y" or "chrY" |
| flags | string | flag | ids of the module flags of section 6 set (`flags.ids_column`) |

The FileSpec lists each `best_<c>_*` column by its full name (6 sources x 7 columns). Read-sharing groups are the
connected components (union-find) of the pairs whose two tokens are members; listed in `info.json` per module only as
counts; a group's order is (size desc, smallest member col asc) wherever a surface lists them (VALIDATE-REFERENCE-46).

`module_organs.parquet` FileSpec: kind parquet; rows `""` (M x Q); keys (`module`, `organ`); order (`module`,
`organ`) asc. Definition: "one row per (module, organ): the module's core lines in the organ, hypergeometric test over
the lines with a recorded organ". Every organ of `xref/genotype/organs.parquet`, k = 0 included
(VALIDATE-REFERENCE-58: no p cut, ties marked by the organ key, which is label-free).

| column | dtype | role | definition |
|---|---|---|---|
| module | int32 | key_ref (module) | module |
| organ | int16 | key_ref (organ) | organ code (3.3) |
| k | int16 | xref | core lines of the module in the organ |
| n_core_known | int16 | xref | core lines with a recorded organ |
| b | int16 | xref | lines of the organ |
| n_known | int16 | xref | lines with a recorded organ |
| expected | float32 | xref | n_core_known b / n_known |
| log10_p | float32 | xref | hypergeom.logsf(k - 1, n_known, b, n_core_known) / ln 10 (0 for k = 0) |
| log10_q | float32 | xref | BH over every row of the file |

Without the genotype part's organ table the file has zero rows and `inputs_missing` names it.

### 2.11 `validation/unit_list_tests.parquet`: genotype units x lists (AV-25; DIRECTION-113, VALIDATE-REFERENCE-82)
The named controls of e1e107c (TP53 / KEAP1 / KRAS G12C / adagrasib selected by name, with verdict words) are
replaced by one table over every genotype unit and every list, computed from the genotype part's per-gene contrast
`T` (3.6): does the list's tokens' contrast differ from the other tokens'? No unit, gene, list or drug is selected by
name; no expected sign is stored.

For unit u (all U_g units of `xref/genotype/units.parquet`, pseudo units included) and list s: over the tokens with
a finite `T[u, t]` (N_u of them), `n` = list tokens among them; `mean_T` = mean of T over those n; `auroc_T` = (rank
sum of the list tokens - n (n + 1) / 2) / (n (N_u - n)) with average ranks (ties count 1/2); `z` = the Mann-Whitney
normal statistic with the tie-corrected variance `n (N_u - n) / 12 x ((N_u + 1) - sum_g (t_g^3 - t_g) / (N_u (N_u -
1)))`; `log10_p` = `common.log10_p_from_z(z)` (two-sided); `n_q_lt` = list tokens with `log10_q_unit[u, t] <
log10(Q_CUT)`; NaN / 0 when n < 1 or n = N_u. `log10_q` = `common.bh_log10` over the rows of the definition units and,
separately, over the rows of the pseudo units (two families, `family` column). The same on `T_strat` (organ-stratified
twin) and on `T_unscaled` (the uncorrected counterpart).

Algorithm: per block of `GENO_BLOCK_UNITS` units: average ranks of the finite T values per unit (`scipy.stats.rankdata`
on the finite subset), `R @ Mt` (unit x list rank sums, sparse), `isfinite(T) @ Mt` (counts), `(T < cut) @ Mt`;
tie-correction sums per unit from the sorted values.

FileSpec: kind parquet; rows `"U_g*S"` (`rows:xref/genotype/units.parquet` x `rows:validation/sets.parquet`, 40-comparisons C1);
keys (`geno_unit`, `vlist`); partition `geno_unit`; order (`geno_unit`, `vlist`) asc. Definition: "one row per
(genotype unit, list): the unit's per-gene contrast over the list's tokens against the other tokens".

| column | dtype | role | definition |
|---|---|---|---|
| geno_unit | int32 | key_ref (geno_unit) | genotype unit (3.5) |
| vlist | int32 | key_ref (vlist) | list |
| family | int8 | xref | 0 definition unit, 1 pseudo unit (the BH family) |
| n, n_other | int32 | xref | list tokens / other tokens with a finite T |
| mean_T, auroc_T, log10_p, log10_q | float32 | xref | above |
| n_q_lt | int32 | xref | list tokens with log10_q_unit < log10(Q_CUT) |
| mean_T_strat, auroc_T_strat, log10_p_strat, log10_q_strat | float32 | xref | the same on T_strat |
| mean_T_unscaled, auroc_T_unscaled, log10_p_unscaled, log10_q_unscaled | float32 | xref | the same on T_unscaled (D1) |

Without the genotype part's output the file has zero rows and `inputs_missing` names it.

### 2.12 Drug annotations: `classes.parquet`, `module_classes.parquet`, `drug_class_check.parquet` (AV-15, AV-20; VALIDATE-REFERENCE-49..-56, -70..-76)
Classes: every (class source, class text) pair read from `xref/crossref/drugs.parquet`: source `moa-broad` and
`moa-fine` (Tahoe's texts as recorded; only "" and NaN mean no class: "unclear", "unknown", "none" are classes,
VALIDATE-REFERENCE-53), source `chembl_moa_text` (each "|" part of `moa_texts`, the ChEMBL records of the drug's
parent), and, only with `--with-suite-lists`, source `suite_list:drug_classes` (`class_key` of
`suite_drug_classes.parquet`; VALIDATE-REFERENCE-52). No plural, no noun
phrase, no pairing of Tahoe and ChEMBL texts by casefold or a curated map without the option (VALIDATE-REFERENCE-54,
-74); with the option the suite map's pairs are a column of `classes.parquet` (`suite_pair_vclass`).

Entity `vclass` (key file `validation/classes.parquet`, key `vclass`, package validate-genotype): `vclass` = position
in (class_source asc, class_text asc) code-point order (source text; no variant renames it).

`validation/classes.parquet` FileSpec: kind parquet; rows `""`; keys (`vclass`); order `vclass`. Definition: "one row
per drug class of every class source read".

| column | dtype | role | definition |
|---|---|---|---|
| vclass | int32 | key (vclass) | class index |
| class_source, class_text | string | xref | source and text as recorded |
| n_drugs | int32 | xref | drugs with the class |
| drugs | list<int32> | key_ref (drug) | those drugs, drug_rank asc |
| n_dd | int32 | xref | non-vehicle drug-doses of those drugs |
| suite_pair_vclass | int32 | xref | with the option: the vclass the suite map pairs this class with (-1 none; column of -1 without the option) |

`validation/module_classes.parquet` (VALIDATE-REFERENCE-49..-51, -56): every module x every class with >= 1
drug-dose (no top-10 / z >= 3 / >= 3 compounds / 25 % pass; no second pass). Per module m: `z[d] =
module_pooled_z[m, d]` over non-vehicle drug-doses with a finite value; the top set = `keys.top_k(z, MOD_TOP_DD,
desc, tie by dd)` and the bottom set likewise ascending. For class c (its drug-doses C with finite z, n_c):

| column | dtype | role | definition |
|---|---|---|---|
| module | int32 | key_ref (module) | module |
| vclass | int32 | key_ref (vclass) | class |
| n_dd | int32 | xref | n_c |
| n_in_top, n_in_bottom | int16 | xref | class drug-doses in the module's top / bottom MOD_TOP_DD |
| n_z_ge, n_z_le | int32 | xref | class drug-doses with z >= MOD_Z / z <= -MOD_Z |
| n_drugs_z_ge, n_drugs_z_le | int32 | xref | distinct drugs among them |
| max_z, min_z, mean_z | float32 | xref | over C |
| auroc_z | float32 | xref | auroc(z over C, z over the other drug-doses) |
| log10_p, log10_q | float32 | xref | Mann-Whitney two-sided (tie-corrected normal statistic, `log10_p_from_z`); BH over every row of the file |
| max_z_unscaled, min_z_unscaled, mean_z_unscaled, auroc_z_unscaled, log10_p_unscaled | float32 | xref | the same on module_pooled_z_unscaled (D1) |
| n_dd_flagged | int32 | flag_tally | class drug-doses among the counted ones (z >= MOD_Z or <= -MOD_Z) with >= 1 dd-level flag of record (VALIDATE-REFERENCE-56) |
| top_n_tied_beyond, bottom_n_tied_beyond | int16 | tie | `keys.top_k` n_tied_beyond of the module's top / bottom set |

FileSpec: rows `""`; keys (`module`, `vclass`); partition `module`; order (`module`, `vclass`). Classes of equal
statistics are all listed, ordered by vclass (VALIDATE-REFERENCE-50).

`validation/drug_class_check.parquet` (VALIDATE-REFERENCE-70..-72): drug-dose vectors `embed/drugdose_vectors.npy`
(and `_unscaled`), unit-normalised, non-vehicle drug-doses with a non-zero finite vector (no flag chooses a vector);
`active` = `n_sig_genes >= min_active` (embed's parameter, recorded; VALIDATE-REFERENCE-72 KEEP). Pairs of
drug-doses with `same_molecule` False in `xref/crossref/drug_pairs.parquet` only (two doses of one drug, or of two
salts of one ChEMBL parent, are never paired; `same_molecule` comes from ChEMBL parents only, 50 5.3, and its
name-rule fallback is a suite list, OBJECTIVITY-15). For class c (drug-doses W with the class) and its source (drug-doses O
of drugs with any class of the same source and not c): within = cosines of pairs in W, between = cosines W x O; one
row per class and subset (`all`, `active`), NaN when a side is empty (VALIDATE-REFERENCE-71). Rows ordered (vclass,
subset); ties need no mark (keys unique). Columns: vclass (key_ref), subset (int8: 0 all, 1 active; key), n_dd,
n_drugs, n_pairs_within, n_pairs_between (int32, xref), mean_cos_within, mean_cos_between, auroc_within_vs_between
(float32, xref), the three float columns again with `_unscaled` (xref, D1), n_dd_flagged (flag_tally: drug-doses of
W with >= 1 dd-level flag of record), flag_ids (list<string>, flag: those flag ids, registry order), flag_id_counts
(list<int32>, flag_tally) (VALIDATE-REFERENCE-70, -76: annotation-disagreement flags of reference / xref counted by
id, no alert text). The per-source overall check (same-class pairs vs other pairs over every drug-dose with a class
of the source; all / active; scaled / unscaled) is in `metrics.json["drug_class_check"]` (2.14).

Memory: D x D float64 cosines (10 MB at real size); module_pooled_z M x D.

### 2.13 `validation/line_controls.parquet` (suite only; AV-22, AV-23; VALIDATE-REFERENCE-81..-88)
FileSpec: kind parquet; `required = False`; `when = "with_suite_lists"`; rows `""`; keys (`control`, `dd`); order
(`control`, `dd`) asc. Definition: "one row per (suite line control, drug-dose of a drug it names): the selectivity of
the control's line group against the other lines". Read only with `--with-suite-lists` (VALIDATE-REFERENCE-81);
the control's `expect` and `note` fields are not read (no expectation column).
- Line groups from recorded values only (VALIDATE-REFERENCE-82; xref genotype part 3.4): rule `driver_change` = the
  definition unit of the named gene and change text (kind 4 of 3.4); rule `tp53` status "not recorded" = recorded
  lines without any record of the gene against recorded lines with one (the kind-0 definition, sides swapped; lines
  without metadata are in neither side); rule `baseline_high` = lines with `line_cpm[line, token] >= fold x median`
  over lines (token by `symbol_tokens`, every matched token a separate row group, `label_rule` symbol_tokens); rule
  `line_names` = lines whose `cell_name` equals a listed name (`label_rule` line_name_exact, a LabelRule of this
  package). Other lines = the other measured lines of the drug-dose. The suite file's rule names and the gene text of
  rule `tp53` are entries of the suite constant `SUITE_LINE_RULES` of `validate.py` (source
  `suite_list:control_sets`, listed in the part's `SOURCE_IDENTIFIERS`, RX-C3); no other code path reads them.
- Controls and drugs: the rows of `xref/crossref/line_controls.parquet` (control_index, name, line rule fields,
  `drug_ranks` resolved by xref with rule `drug_name_keys`; a control whose drug rule xref resolves to no drug has no
  row here and is counted in `info.json["counts"]["line_controls_no_drug"]`). Every drug-dose of every listed drug is
  a row.
- Per row: x = `sel_z[dd, line]` over measured lines; `line_auroc_test(x, in_group, LINE_PERM, seed)` with seed
  `keys.label_free_seed("validate.line_control", n_group, n_other, dd)` (VALIDATE-REFERENCE-84): auroc (ties 1/2);
  exact enumeration of all C(n, k) arrangements when C(n, k) - 1 <= LINE_PERM, else LINE_PERM random arrangements
  with p = (1 + #(stat >= observed)) / (1 + LINE_PERM) (VALIDATE-REFERENCE-85); `p_method` and `n_perm` written.

| column | dtype | role | definition |
|---|---|---|---|
| control | int16 | key | position of the control in the suite file |
| control_name | string | xref | the suite file's name text |
| source | string | xref | "suite_list:control_sets" |
| line_rule | string | xref | the control's line rule name as written in the suite file |
| geno_def | int32 | key_ref (geno_def) | the definition used (-1 for baseline_high and line_names) |
| col | int32 | key_ref (gene) | baseline_high: the token (-1 otherwise) |
| dd | int32 | key_ref (dd) | drug-dose |
| n_group, n_other | int16 | xref | lines in the group / other measured lines |
| auroc_sel_z, log10_p_sel_z | float32 | xref | above |
| p_method | int8 | xref | 0 exact, 1 Monte Carlo |
| n_perm | int32 | xref | arrangements used |
| auroc_sel_z_unscaled, log10_p_sel_z_unscaled | float32 | xref | the same on sel_z_unscaled (VALIDATE-REFERENCE-86) |
| auroc_response, auroc_response_uncorrected | float32 | xref | auroc of response_strength / response_strength_uncorrected |
| top_lines | list<int32> | key_ref (line) | the first 5 group lines by sel_z desc, ties by line asc ("5 of n_group"; VALIDATE-REFERENCE-87) |
| top_lines_n_tied_beyond | int16 | tie | `keys.top_k` n_tied_beyond |
| flags | list<string> | flag | dd-level flag ids of record set at dd (VALIDATE-REFERENCE-88: ids copied, no prefix) |

### 2.14 `validation/metrics.json` (AV-24; VALIDATE-REFERENCE-92)
FileSpec: kind json; keys with roles (`JsonKey` records of the FileSpec, contract 5.1). Every count states its cut:
`{"cut": value, "k": count, "n": of}` objects. Content: per source, `n_lists`, `lists_auroc_cos_ge` (cut
AUROC_CUT), `lists_p_random_le` (cut P_RANDOM_CUT), median auroc_cos, median auroc_abs (xref); enrichment rows and
rows with log10_q < log10(Q_CUT) (xref); modules with a best list at q < Q_CUT per source (xref); `drug_class_check`
per class source: all / active x scaled / unscaled: n_dd, n_pairs_same, n_pairs_other, auroc, mean cos same / other
(xref); genotype: units, testable units, pseudo units, and per family the share of unit x gene response tests with
log10_q_unit < log10(Q_CUT) (xref; the pseudo family's share is the label-free reference beside the definition
family's); relations: pairs, pairs by number of listed links (0, 1, 2+; xref); comparisons: the counts of
`comparisons/controls.json` copied (statistic). No grade, sign summary, arrow or "direction" key
(VALIDATE-REFERENCE-100).

### 2.15 `validation/report.md` (AV-26, AV-27; VALIDATE-REFERENCE-91..-103; brief section 4 lessons)
FileSpec: kind md; `text_rule = "labels_mapped"`; marks: every line holding xref-derived text starts with
`Cross-reference:` or sits in a table column whose header starts with `Xref`; every flag-derived line starts with
`Flags:` or sits in a column whose header starts with `Flags` (contract 5.6.4). Sections in this order, each a
heading, a one-paragraph statement of what is computed (from the FileSpec definitions; no reading), and tables of
numbers. Every capped table starts with the `common.k_of_n` line naming the file holding all N rows.

1. Lists: per source a table of the first REPORT_LISTS lists by (auroc_cos desc, members_digest) with n_listed,
   n_in_space, mean_cos, auroc_cos, auroc_abs, p (random sets), half means; list names in an `Xref list` column;
   suite lists only with the option, in their own table headed by the source `suite_list:control_sets`
   (VALIDATE-REFERENCE-91, -93).
2. List pairs: the first REPORT_PAIRS rows of `set_pairs.parquet` by mean_cross_cos asc (ties: vlist_a, vlist_b) and
   by mean_cross_cos desc; with the option, every row of `listed_pairs.parquet` (statistics only;
   VALIDATE-REFERENCE-94).
3. Drug annotations: the overall check per class source (metrics), the first REPORT_ROWS classes per source of
   `drug_class_check.parquet` by auroc desc (ties vclass); counts of drug-doses by dd-level flag id
   (VALIDATE-REFERENCE-73, -76). With the option a table pairs suite-mapped Tahoe and ChEMBL classes (TESTS-78 KEEP:
   the section stays in this place).
4. Neighbouring wells: rows of `tables/dd_pairs.parquet` ordered by (share desc, dd, dd_b) (VALIDATE-REFERENCE-79),
   the first NB_TABLE_MAX, columns dd, dd_b (keys and labels), share, top_share, cheb_min, plate_at_min,
   n_touching_well_pairs (VALIDATE-REFERENCE-80: tables' structured columns, no text parsing); a `Flags` column with
   the ids of `tables/info.json["neighbour_flags"]` set on the row; counts of rows by flag id; the rule text of each
   flag id from the registry (`flags.render`), no cause or tier words (VALIDATE-REFERENCE-77, -78; TESTS-53).
5. Modules: the first REPORT_MODULES modules by (n_genes desc, module) as `M<id>` with n_genes, n_plus, n_minus,
   median_lines_not_low, n_core_lines, n_chry_members, read-sharing counts; an `Xref best list` column per source
   (list name, overlap, fold, q); a `Flags` column (VALIDATE-REFERENCE-97 KEEP).
6. Gene pairs: the first REPORT_PAIRS rows of `relations/gene_relations.parquet` by (abs_cos desc, col_a, col_b) with
   cos, half cosines and fdr; `Xref` columns with the listed-link counts of xref crossref; counts of pairs by number
   of listed links (VALIDATE-REFERENCE-61, -69, -95). Validate asserts that relations' pairs are unique with col_a <
   col_b and raises otherwise (VALIDATE-REFERENCE-63).
7. Arm tokens and lists: the first REPORT_ROWS rows of `arm_gene_list_cos.parquet` with `in_list` false by (mean_cos
   desc, col, vlist) (VALIDATE-REFERENCE-96).
8. Genotype units: per unit class the counts of units, testable units, and for the first REPORT_ROWS definition
   units by (n_q_lt desc, geno_unit) the response numbers of `xref/genotype/units.parquet`, beside the pseudo units'
   distribution of the same numbers (quartiles); every record text in `Xref` columns; "no record" for lines without a
   record (MAP-112, TABLES-43).
9. Line comparisons: numbers of `comparisons/controls.json` and `comparisons/info.json` (counts, shares), no
   expectation text (VALIDATE-REFERENCE-100).
10. Suite lists (only with `--with-suite-lists`): `line_controls.parquet` rows; source stated as
    `suite_list:control_sets` (compiled for this suite).
Names longer than NAME_CHARS are shortened in the report only (`_clip`, kept: VALIDATE-REFERENCE-40); each
section's `k of N` line names the file holding the full text. Then "Design facts" (the counts of this run that define each table: n_v, S, M, A, RANDOM_PAIRS, NULL_SETS, the
parameters; no "correlation is not ..." sentence, no hard-coded run result: VALIDATE-REFERENCE-101, -102) and
"Files" (each file of `validation/` with its row count). The report contains no `site_url` link: files are named by
OUT-relative path (VALIDATE-GENOTYPE-N09). Labels (drug, gene symbol, line name) appear only beside their key.

### 2.16 `validation/info.json` and `validation/README.md`
- `info.json` (kind json): `version`, `contract`, `parameters` (every Param of 1.4 plus the read parameters Q_CUT,
  JACCARD_CO, min_active, with their source path), `counts` (lists per source, duplicate_list_ids, rows per file,
  enrichment_overlap_0), `nan_counts` (per unit), `inputs_missing` (list of {path, units}), `cc_share_w0_pred`,
  `with_suite_lists` (bool), `minutes`, `peak_rss_mb`, `temporaries_left` (run_fact).
- `README.md` = `schema.readme("validate")` (text_rule exact; contract 5.8). No version text of its own
  (VALIDATE-REFERENCE-103).

### 2.17 Validate flags
Flags of this package's registry part at levels `module` and `vlist_dd` (section 6), computed after every number of
2.4-2.13 is written, by `flags.compute` from the files; they write `validation/flags/<id>.npy` (dense masks) and the
`flags` columns of `modules.csv`. No number, row, order or cut reads them.

### 2.18 Legacy units (contract 7.2)
The e1e107c files below are still read by legacy surfaces (vault until round 6 converts it, map and lookups round 7,
explorer-data round 8, harness checks until their retire entries apply). Validate writes each with its e1e107c
header and zero rows, `legacy: <readers>` in the FileSpec definition, role `xref` for every column (contract change
CV3 states that a header-only legacy unit is allowed when the converted stage computes no value with that meaning):

| file | e1e107c columns (header only) | readers |
|---|---|---|
| `validation/control_sets.csv` | the e1e107c columns | vault, query, explorer |
| `validation/opposite_pairs.csv` | the e1e107c columns | vault, explorer |
| `validation/module_enrichment.csv` | the e1e107c columns | vault, html_map, query, explorer |
| `validation/module_labels.csv` | module, label, label_source, label_display, ... (e1e107c) | vault, html_map, query (`query` opens it without an existence check), explorer |
| `validation/drug_moa.csv` | the e1e107c columns | vault, explorer |
| `validation/novel_edges.csv`, `validation/novel_members.csv` | the e1e107c columns | vault, query, explorer |
| `validation/line_controls.csv` | the e1e107c columns | vault, explorer |

The legacy readers handle zero rows (checked by the round-6 acceptance: vault, map, lookups and explorer run on the
synthetic data). `validate-genotype--final` (round 9) deletes the units, their FileSpecs and the `DEPRECATED` names.

---------------------------------------------------------------------------------------------------------------------

## 3. The `genotype` xref part (`tahoemap/xref_parts/genotype.py`, folder `xref/genotype/`; D2)

`XREF_PARTS` entry (schema part, contract 3.5): `XrefPart(name="genotype", package="validate-genotype",
module="tahoemap.xref_parts.genotype", order=3, reads=(...1.2...), writes=("xref/genotype/",),
options=("data", "with_suite_lists", "memory_gb"))`. Every value under `xref/genotype/` comes from the cell-line
metadata or is computed from a line group defined by it, so every unit has role `xref` except the keys, ties and the
flag units of 3.9; the numbers inside a test are computed by `comparisons.test_groups` (one implementation of the
test, contract 1.9 D2).

### 3.1 Locating the metadata (`locate_metadata`; DIRECTION-19, -20)
1. Candidates from `atlas/file_index.json["cell_line"]`: each path p normalised as
   `os.path.normpath(p.replace("\\", "/"))` (both separators), then: if it exists as given, use it; else, when
   `file_index["data_dir"]` is a prefix of p (compared as `os.path.normcase` strings after normalisation), the same
   relative path under `--data` (re-rooted; paths written on another machine); else the base name searched under
   `--data` by the globs below.
2. When `--data` is given and step 1 found nothing: `sorted(glob(<data>/cell_line_metadata*.parquet))`, then
   `<data>/metadata/...`, then `<data>/*/...` (the e1e107c patterns).
3. Duplicates removed by `os.path.normcase(os.path.realpath(p))`; files read in that normalised order.
4. Result `{"status": "read" | "not_found" | "unreadable", "paths": [...], "candidates": [...], "error": "..."}`.
   `not_found`: no file; `unreadable`: a file exists but `pd.read_parquet` raises (the exception class and message
   recorded, nothing else caught). Both write every file of 3.2-3.7 with zero rows (arrays with U_g = 0: pseudo units need recorded
   lines), and the status in
   `xref/info.json["parts"]["genotype"]["metadata"]` (the paths there are run_fact). There is no fallback to the
   `drivers` text of `lines.csv` (VALIDATE-GENOTYPE-N07).

### 3.2 Records and the line join (`xref/genotype/records.parquet`; CORE-37, CORE-91, DIRECTION-44)
Every row of every metadata file is a record; nothing is filtered, rewritten or dropped (CORE-91: the e1e107c driver
filter is not applied; an empty gene field is a record with an empty gene). Columns are read by position from
`xref_registry.XREF_SOURCE_COLUMNS["cell_line"]` (organ, then the six alteration fields; no column name literal in
the module, RX-C3) plus the three line-identity columns. Line join (LabelRule `line_metadata_join`, this package):
`line` = the line whose `cell_line_id` equals the record's Cellosaurus id exactly; else the unique line whose
`cell_name.strip().upper()` equals the record's `cell_name.strip().upper()`; else -1 (`matched_by` 1, 2, 0). Token
match of the record's gene text: reference rule `symbol_tokens` (`cols`, all tokens).

FileSpec: kind parquet; rows `""` (records); `row_rule = "records of the source file"` (RX-C4); keys (`line`,
`record_digest`); order (`line`, `record_digest`); tie_group `line_tie` (records of one line are compared as a
multiset of whole rows: no source text decides a key; contract 5.5). Definition: "one row per record of the Tahoe
cell-line metadata, fields as recorded, with the line it is joined to".

| column | dtype | role | definition |
|---|---|---|---|
| line | int32 | key_ref (line) | joined line (-1 none; `label_rule` line_metadata_join) |
| line_tie | int32 | tie | = line (the tie group of the line's records) |
| matched_by | int8 | xref | 1 Cellosaurus id, 2 cell name, 0 none (`label_rule` line_metadata_join) |
| record_digest | string | xref | blake2b (8 bytes, hex) of the seven recorded fields joined by U+001F |
| n_identical | int16 | xref | records of the line with the same digest |
| meta_cell_name, meta_cellosaurus_id, meta_depmap_id | string | label | the record's line identity fields as recorded |
| organ | string | xref | the organ field as recorded ("" when empty) |
| rec_gene | string | xref | the gene field as recorded |
| rec_zygosity, rec_variant_type, rec_change, rec_infer_dm, rec_gene_type_dm | string | xref | the other alteration fields as recorded, in `XREF_SOURCE_COLUMNS["cell_line"]` order |
| cols | list<int32> | xref | tokens of rec_gene (`label_rule` symbol_tokens; entity gene) |

`info.json` part block `source_columns` maps each output column to its position in
`XREF_SOURCE_COLUMNS["cell_line"]` (`"cell_line:<i>"`; the README definitions say the same), so no source column name
is written into an output; `metadata_columns_not_read` is a count.

### 3.3 `xref/genotype/lines.parquet` and `xref/genotype/organs.parquet` (DIRECTION-14, -42, TABLES-43)
`lines.parquet` (rows L; keys `line`; order `line`): line (key); recorded (bool, xref: the line has >= 1 joined
record); n_records, n_genes_recorded (int16, xref: joined records; distinct non-empty rec_gene texts); organ (string,
xref: the organ text of its records; when records disagree, "" and `n_organ_texts` > 1); n_organ_texts (int8, xref);
organ_code (int16, key_ref organ; -1 none). Lines without a record have recorded = False and empty fields: every
surface writes "no record" for them, never a genotype word (TABLES-43, MAP-112, REVIEW-DATA-DOCS-211, -362).

`organs.parquet` (entity and axis `organ`; rows Q; keys `organ`; order `organ`): organ (int16, key: position in the
order of each organ's smallest line key, the rule comparisons uses for strata codes; DIRECTION-42); organ_text
(string, xref); n_lines (int16, xref); lines (list<int32>, key_ref line, asc).

### 3.4 Definitions (`xref/genotype/definitions.parquet`; DIRECTION-06, -43, -45..-48, -51)
For each distinct non-empty `rec_gene` text g (case and spaces kept as recorded; two texts differing only in case are
two genes and counted in `info.json` `gene_texts_case_variants`):
- alt(g, kind, value) = recorded lines with a record of g matching the rule; cmp(g) = recorded lines with no record of
  g (the same for every kind of g); lines with a non-matching record of g are on neither side; lines without a
  record are on neither side.
- kinds (int8): 0 any record of g; 1 rec_infer_dm == value; 2 rec_variant_type == value; 3 rec_zygosity == value; 4
  rec_change == value (verbatim, stripped); 5 codon: `change_codon(rec_change)` (regex
  `^(?:p\.)?([A-Z])(\d+)([A-Z*])$`, reference and alternative residue different; value = reference residue +
  position, e.g. the codon of a substitution) groups the substitutions at one position; 6 rec_gene_type_dm == value;
  7 suite hotspot (only with `--with-suite-lists`; `SUITE_HOTSPOTS`, the e1e107c `HOTSPOTS` dict moved as a suite
  constant with `source = "suite_list:genotype_hotspots"`; DIRECTION-06, REVIEW-DATA-DOCS-226). Every value present
  is a definition (no minimum lines; DIRECTION-46); the empty value is not.
- Co-occurrence numbers (DIRECTION-48: values, no grade): `max_jaccard_other` = max Jaccard of alt with the alt of the
  kind-0 definition of any other gene (over all L lines), `max_jaccard_def` its geno_def (ties: smallest geno_def),
  `n_tied_jaccard`; `min_phi_other` = min phi of (alt vs cmp) with another gene's kind-0 (alt vs cmp) over the lines
  both compare, computed when they share >= ANTI_MIN_LINES lines, `min_phi_def`, `n_tied_phi`.
- Own-token numbers (the e1e107c "deletion or silencing" alert as numbers): for the tokens of g (`cols`): `x_low_alt`
  = share of alt lines where comparisons `gene_line/side` == 1 for the token (list, one per token), `x_kept_cmp` =
  share of cmp lines where it is != 1; the token's baseline contrast is in the baseline arrays (3.6) at the unit.
- Heavy lines (DIRECTION-49): `n_alt_heavy`, `n_cmp_heavy` = lines of each side with n_genes_recorded >= the
  `line_gene_records_ge` threshold of the registry (read through `flags.threshold`, a flag_record unit).

Order (DIRECTION-45; label-free first): (n_alt, n_cmp, alt line keys lexicographic, cmp line keys lexicographic, kind,
value text, gene text); `geno_def` = position; `def_tie` = the geno_unit (definitions of one line partition form a
tie group and are compared as a multiset; `keys.tie_rep(out, "geno_def")` = the smallest geno_def of the group, CV2).

| column | dtype | role | definition |
|---|---|---|---|
| geno_def | int32 | key (geno_def) | definition index |
| def_tie | int32 | tie | the definition's geno_unit |
| geno_unit | int32 | key_ref (geno_unit) | the unit with the same (alt, cmp) (3.5) |
| gene_text | string | xref | g as recorded |
| cols | list<int32> | xref | tokens of g (`label_rule` symbol_tokens) |
| kind | int8 | xref | 0-7 above |
| value_text | string | xref | the recorded value ("" for kind 0) |
| source | string | xref | "cell_line_metadata", or "suite_list:genotype_hotspots" for kind 7 |
| n_alt, n_cmp | int16 | xref | lines of each side |
| n_neither | int16 | xref | recorded lines with a non-matching record of g |
| alt_lines, cmp_lines | list<int32> | key_ref (line) | the sides, line asc |
| n_alt_organs | int16 | xref | distinct organ codes among alt lines |
| max_jaccard_other, min_phi_other | float32 | xref | above |
| max_jaccard_def, min_phi_def | int32 | key_ref (geno_def) | above (-1 none) |
| n_tied_jaccard, n_tied_phi | int16 | tie | definitions sharing the extreme value |
| x_low_alt, x_kept_cmp | list<float32> | xref | per token of cols |
| n_alt_heavy, n_cmp_heavy | int16 | flag_record | above |
| flags | string | flag | ids of the definition-level flags set (3.9) |

### 3.5 Units and pseudo units (`xref/genotype/units.parquet`; DIRECTION-46, -51)
- Definition units: distinct (alt, cmp) pairs of the definitions; `unit_class` 0. Order: (unit_class, n_alt, n_cmp,
  alt line keys lexicographic, cmp line keys lexicographic); `geno_unit` = position. A unit is `testable` when n_alt
  >= 2 and n_cmp >= 2; untestable units are written with NaN tests (the contrast needs 2 lines per side).
- Pseudo units (`pseudo_units`; unit_class 1; the label-free negative control): for i in 0..N_PSEUDO-1: the sizes
  (n_alt, n_cmp) of testable definition unit number `i mod n_testable` (unit order); `rng =
  default_rng(label_free_seed("genotype.pseudo", L, n_testable, i))`; up to PSEUDO_DRAWS draws `perm =
  rng.permutation(recorded lines in line order)`, alt = first n_alt, cmp = next n_cmp; accepted when abs(phi) <
  PSEUDO_PHI to every testable definition unit (over the lines both compare) and abs(phi) < PSEUDO_PHI_CSET to every
  comparisons low-count set with both sides >= PSEUDO_CSET_SIDE lines; the first accepted draw is used, else the draw
  with the smallest max abs(phi) (`accepted` False). No testable definition unit: no pseudo unit.
- Every unit is tested on every kind (3.6); the units' per-kind counts are columns.

| column | dtype | role | definition |
|---|---|---|---|
| geno_unit | int32 | key (geno_unit) | unit index |
| unit_class | int8 | xref | 0 definition unit, 1 pseudo unit |
| n_alt, n_cmp | int16 | xref | lines of each side |
| alt_lines, cmp_lines | list<int32> | key_ref (line) | sides, line asc |
| testable | bool | xref | both sides >= 2 lines |
| n_defs | int16 | xref | definitions with this partition (0 for pseudo units) |
| first_def | int32 | key_ref (geno_def) | the smallest of them (-1 for pseudo units) |
| pseudo_draw, accepted, max_abs_phi | int16, bool, float32 | xref | pseudo units: the draw used, accepted, its largest abs(phi) (NaN / -1 for definition units) |
| n_strata | int16 | xref | organ strata among the unit's lines (3.6) |
| n_alt_heavy, n_cmp_heavy | int16 | flag_record | as 3.4 |
| cset_best, cset_best_jaccard | int32, float32 | xref | comparisons low-count set whose low side has the largest Jaccard with alt (ties: smallest cset), and the value (-1 / NaN none) |
| cset_n_tied | int16 | tie | low-count sets sharing that Jaccard |
| n_csets_jaccard_ge | int32 | xref | low-count sets with Jaccard >= JACCARD_CO with alt |
| `n_q_lt_<kind>` (response, baseline, cells, selectivity) | int32 | xref | rows of the unit with log10_q < log10(Q_CUT) |
| `n_q_lt_<kind>_strat` | int32 | xref | the same on the stratified q |
| flags | string | flag | ids of the unit-level flags set |

### 3.6 Test arrays (DIRECTION-43; the genotype comparisons table of D2)
For each block of GENO_BLOCK_UNITS units (unit order): `comparisons.test_groups(out, groups=[(alt, cmp) ...],
kinds=("response", "baseline", "cells", "selectivity"), targets={"response": all cols, "baseline": all cols},
strata=None, seed_parts=(1,))` and again with `strata = organ_code`, `seed_parts=(2,)` (lines without an organ code
each their own stratum, code = L + line; DIRECTION-39 via comparisons); the DataFrames are scattered into the arrays
below at (unit, target) / (unit, dd) (seeds depend on the call kind and the side sizes only, so the arrangements of a
unit do not depend on which units share its block); then q per family: `log10_q` = BH over the definition units' finite values of
the kind (one family) and over the pseudo units' (another), `log10_q_unit` = BH over the unit's row, likewise for the
stratified and uncorrected p. Untestable units: NaN rows (comparisons returns NaN for sides < 2).

Arrays (`common.open_array`, float32 unless stated; axes (`geno_unit`, `gene`) for `response/` and `baseline/`,
(`geno_unit`, `dd`) for `cells/` and `selectivity/`; definitions as comparisons 2.7-2.9 with "unit" in place of
"set"):

| folder | units (file `<unit>.npy`) |
|---|---|
| `xref/genotype/response/` | D, D_uncorrected, n_alt_used (int16), n_cmp_used (int16), T, T_unscaled, log10_p, log10_p_unscaled, log10_p_pooled, log10_p_empirical, log10_p_own, own_used (bool), log10_n_arr, log10_q, log10_q_unit, T_uncorrected, log10_p_uncorrected, log10_q_uncorrected, T_strat, log10_p_strat, log10_q_strat, log10_n_arr_strat |
| `xref/genotype/baseline/` | D, n_alt_used, n_cmp_used, T, T_unscaled, log10_p, log10_p_unscaled, log10_p_pooled, log10_p_empirical, log10_p_own, own_used, log10_n_arr, log10_q, log10_q_unit, T_strat, log10_p_strat, log10_q_strat, log10_n_arr_strat |
| `xref/genotype/cells/`, `xref/genotype/selectivity/` | D, D_uncorrected, n_alt_used, n_cmp_used, T, T_unscaled, log10_p, log10_p_unscaled, log10_p_pooled, log10_p_empirical, log10_p_own, own_used, log10_n_arr, log10_q, log10_q_unit, T_uncorrected, log10_p_uncorrected, log10_q_uncorrected, T_strat, log10_p_strat, log10_q_strat |

Roles: all `xref`; `twin_of` as comparisons (D_uncorrected of D, T_unscaled of T, ...). Arrays are written per unit
block in unit order (`open_array` mode r+ on the preallocated file, `close_memmap` after each block) so every value is
independent of the block size (`chunks:min`, `chunks:7`).

### 3.7 Organ tables (`xref/genotype/organ_groups.parquet`, `xref/genotype/organ_dd.parquet`; VAULT-117)
- `organ_groups.parquet`: one row per (group_kind, group, organ) for group_kind 0 = every geno_unit (side = alt among
  alt and cmp) and 1 = every comparisons low-count set (side = low among low and other), every organ (k = 0 included).
  Over the group's lines with an organ code: `k` = side lines in the organ, `n_side`, `b` = group lines in the organ,
  `n_known`; `expected = n_side b / n_known`; `log10_p` = hypergeom.logsf(k - 1, n_known, b, n_side) / ln 10 (0 for k
  = 0); `log10_q` BH per group_kind over all rows; per group the chi-square statistic of the side x organ table and
  its Monte Carlo p over ORGAN_PERMS label permutations (`default_rng(label_free_seed("genotype.organ_chi2",
  group_kind, group, n_side, n_known - n_side))`; p = (1 + #(chi2_perm >= chi2_obs - 1e-12)) / (1 + ORGAN_PERMS)),
  written on every row of the group (`chi2`, `log10_p_chi2`). Keys (group_kind, group, organ); order the same.
- `cset_records.parquet` (DIRECTION-51): one row per comparisons low-count set: `n_low_recorded`,
  `n_other_recorded` (side lines with metadata), `n_low_gene_record`, `n_other_gene_record` (side lines with a record
  of at least one of the set's genes, through the records' `cols`), `n_low_gene_record_by_type` /
  `n_other_gene_record_by_type` (list<int32>, a dtype of `schema.DTYPES`; COMPLETENESS-7; counts per distinct rec_variant_type text, the texts in
  `variant_types` (list<string>, code-point order)); keys `cset`; order `cset`. The comparisons rows hold no
  genotype value (D2).
- `organ_dd.parquet`: one row per (dd, organ): `auroc_sel_z` of the organ's measured lines against the other measured
  lines with an organ, Mann-Whitney `log10_p` (tie-corrected), `log10_q` (BH over every row), the same on
  `sel_z_unscaled`, `n_organ`, `n_other`. This replaces the organ count among a drug-dose's selective lines (a flag
  selection) by a test on the numbers (A3).

### 3.8 Part info and README
`xref/info.json["parts"]["genotype"]`: version, contract, parameters (1.4 plus the read JACCARD_CO, PERMS, Q_CUT),
`metadata` (3.1; paths run_fact), `source_columns`, counts (records, joined, by matched_by, recorded lines, genes,
definitions by kind, units by class, testable units, pseudo units accepted), `nan_counts`, `inputs_missing`,
`finished` (run_fact). README block: `schema.readme` restricted to the part's FileSpecs, merged by xref.

### 3.9 Genotype flags
Registry part entries at levels `line`, `geno_def`, `geno_unit` (section 6), computed after 3.2-3.7 are written,
from those files; they write `xref/genotype/flags/<id>.npy` and the `flags` columns. No unit, test, order or cut
reads them; the thresholds are only in the registry (contract 4.5).

---------------------------------------------------------------------------------------------------------------------

## 4. Memory, disk and `need()`

Symbols of section 0; f = 3K + 8 (pair features, 2.6); n_max = the largest `n_in_space` (counted from the lists when
the inputs exist, else 2,500); n_arm = the largest arm unit (counted from `graph/nodes.parquet`, else 2,000); C_n =
classes (counted, else 600); E_rows = enrichment rows (counted as the A x S overlap matrix's non-zeros when the inputs
exist, else the bound A S); X_rows = arm x list token rows (counted, else 50 G). Every hold is held at once at its
phase's peak with chunk 1 (contract 3.1.5 lesson: sorted BH copies included).

### 4.1 `validate` memory per phase (REAL_DIMS, S = 4,100, M = 235, A = 705, U_g = 460)

| Phase | Holds (bytes) | GB |
|---|---|---|
| A lists | `Mt` CSR (nnz 8 + (G + 1) 8, nnz ~ 1.6e5); list index S 400 | 0.003 |
| B list statistics and null | `U`, `U1`, `U2` 3 G K 4; `null_block` n_max^2 4 + n_max^2 / 2 x 8; `bg` 2 RANDOM_PAIRS 8 | 0.098 |
| D list x drug-dose | `set_dd_out` 7 S D 4; `Mt`; `dd_block` G 21 (one row: float32 copy, float64 values, finite mask) | 0.133 |
| P list pairs | `features` G f 8; `Fsum` S f 8; `X_a` S f 8; `module_counts` 3 (nnz 4); `pair_rows` S BYTES_PAIR_ROW | 0.115 |
| E enrichment | `overlap` A S 4; `log10_p` A S 8; `bh_sorted` A S 16 (copy and order) | 0.081 |
| R arm tokens | `U` G K 4; `arm_gram` n_arm^2 4; `arm_rows` n_arm S 4 | 0.065 |
| C classes | `module_pooled_z` 2 M D 4; `dd_cos` 2 D^2 8; class membership C_n D 1 | 0.023 |
| U unit x list | `table` U_g S 70; `bh_sorted` 3 U_g S 16; `T_block` GENO_BLOCK_UNITS G 12 | 0.228 |
| L suite tables | `xref line rows`, `sel_z` D L 8 x 2; listed-pair cross cosines (largest pair, product of sizes x 8) | 0.002 |

`validate.need`: `mem_holds` = the holds of phase U (the largest), `notes` the other phases' totals; mem_need =
INTERPRETER_GB + 0.228 = 0.31 GB at REAL_DIMS. The first attempt's failure (every pair's cross cosines held: about
19.8 GB at 3,000 lists) is designed out by the sums of 2.6.

### 4.2 `validate` disk (`disk_bytes`, OUT-relative; estimates in `disk_bound`, space CS2)

| entry | bytes | REAL_DIMS GB |
|---|---|---|
| `validation/set_pairs.parquet` | S (S - 1) / 2 x BYTES_PAIR_ROW | 0.538 |
| `validation/set_dd_*.npy` (7) | 7 S D 4 | 0.130 |
| `validation/unit_list_tests.parquet` | U_g S x 70 | 0.132 |
| `validation/enrichment.parquet` | E_rows x 80 (bound A S x 80) | 0.231 (bound) |
| `validation/arm_gene_list_cos.parquet` | X_rows x 24 (bound 50 G x 24) | 0.075 (bound) |
| `validation/module_classes.parquet` | M C_n x 80 | 0.011 |
| `validation/flags/*` | S D + 3 M | 0.005 |
| other files (sets, classes, drug_class_check, modules.csv, module_organs, listed_pairs, line_controls, metrics, info, README, report, legacy units) | S 400 + M Q 30 + C_n 200 + 1 MB | 0.004 |

Total at REAL_DIMS about 1.13 GB (0.31 GB of it bounds). `tmp_bytes`: `tmp:validation/_tmp/arm_gene_list_cos`
X_rows x 24 (0.075 GB bound); deleted after the write. `BYTES_PAIR_ROW` starts at the raw column widths (52 B + 12 B
for parquet overhead) and is calibrated once on the scale fixture (8.3), as tables did.

### 4.3 Genotype part memory, disk and time (`need_part`)

| Phase | Holds (bytes) | GB |
|---|---|---|
| R records and definitions | metadata rows x 300; definitions x (L 4 x 2 + 200); `side` G L 1 | 0.004 |
| T tests (per block of GENO_BLOCK_UNITS units) | the holds of `comparisons.test_groups` (its own need: comparisons phase E, 0.550 GB); returned frames 2 GENO_BLOCK_UNITS G 150 + 2 GENO_BLOCK_UNITS D 100; output block GENO_BLOCK_UNITS G 146 | 0.773 |
| Q families | per kind and family: `log10_p` U_d G 8, `bh_sorted` U_d G 16 (the response and baseline families of the definition units; one at a time) | 0.602 |
| O organ tables | permutation block ORGAN_PERMS L 1 + ORGAN_PERMS Q 8; organ_groups rows (U_g + S0) Q 40 | 0.021 |

`need_part.mem_holds` = phase T; mem_need = INTERPRETER_GB + 0.773 = 0.85 GB at REAL_DIMS. `test_groups` exposes
its holds through `comparisons.need` (phase E); `need_part` reads them from there (no copy of comparisons'
formula).

Disk (`disk_bytes`): `xref/genotype/response/*.npy` U_g G 81 (2.337 GB); `baseline/*.npy` U_g G 65 (1.875 GB);
`cells/*.npy`, `selectivity/*.npy` 2 U_g D 85 (0.089 GB); `organ_groups.parquet` (U_g + S0) Q 40 (0.020 GB); records,
lines, organs, definitions, units, cset_records, organ_dd, info, README, flags (< 0.005 GB). Total about 4.33 GB at
REAL_DIMS (U_d = 400 is an estimate until the metadata is read: `disk_bound`). No temporary beyond the `.tmp` of
each final file.

Time: each unit costs one `test_groups` call over every gene (the cost of one comparisons random set of the same
sizes). `info.json["parts"]["genotype"]["phase_minutes"]` (run_fact) records it; acceptance (8.3) extrapolates the
per-unit minutes of the scale fixture to U_g = 460 and expects at most 60 minutes on the 4-CPU test machine
(VALIDATE-GENOTYPE-N06). The comparisons arrays are opened once per part run, not once per block.

---------------------------------------------------------------------------------------------------------------------

## 5. Windows hazards (designed in)

- Memory maps: every `DD_*.npy`, `embed/gene_unit*.npy` and `xref/effects/cc_pred*.npy` map is sliced and copied per
  block and closed with `common.close_memmap` before the next phase; the output arrays (`set_dd_*`, genotype test
  arrays) are opened with `common.open_array` and closed after each block, so a rerun's replace or delete never meets
  a live map (lesson).
- Every final file is written as `<rel>.tmp` and replaced with `common.replace_file` (retries on sharing violations);
  temporaries under `validation/_tmp/` are deleted with `common.remove_file` in `finally` blocks; one that cannot be
  removed is named in `info.json["temporaries_left"]` (run_fact).
- Metadata paths (3.1): both separators normalised, comparisons by `os.path.normcase(os.path.realpath(p))`, re-rooting
  on `--data` for paths written on another machine (DIRECTION-20).
- The report names files by OUT-relative paths with forward slashes on every platform (no `site_url`, no absolute
  path; VALIDATE-GENOTYPE-N09).
- Text is written with `encoding="utf-8"` and `\n` line ends through the common writers; log lines are ASCII (a
  Windows console code page prints them); no `⚠` is written anywhere (the e1e107c `ALERT` constant is gone).
- No file name holds a label: per-list or per-module files are not written (lists are rows keyed by `vlist`).

---------------------------------------------------------------------------------------------------------------------

## 6. Flags (registry part `tahoemap/data/flags/validate_genotype.json`)

Flag functions (`FLAG_FUNCTIONS`): `tahoemap.validate.flag_modules`, `tahoemap.validate.flag_list_dd`,
`tahoemap.xref_parts.genotype.flag_lines`, `flag_definitions`, `flag_units`. They are the only functions of the
package that call `flags.threshold`, `flags.read_mask` or `flags.ids_column`; they read finished files and return
masks, records and tallies; nothing they return enters a number, row, order or cut (A3). The e1e107c alert texts,
`⚠` tags, `TAG_*`, "deletion or silencing", "heavily mutated ... could be the cause", "natural knockout" and grade
words are gone (VALIDATE-REFERENCE-45, -56, -57, DIRECTION-47..-49, VAULT-139).

| # | id | level | stage | source | rule (thresholds in braces) | e1e107c source |
|---|---|---|---|---|---|---|
| V1 | `module_read_sharing_share_ge` | module | validate | xref:crossref | n_read_sharing_members >= {share_min} x n_genes and n_read_sharing_members > 0 | READSHARE_MODULE_SHARE 0.2 |
| V2 | `module_median_lines_not_low_lt` | module | validate | numeric | median_lines_not_low < {share_max} x n_lines | LINEAGE_MAX_SHARE 0.6 |
| V3 | `module_chry_members_ge` | module | validate | xref:reference | n_chry_members >= {n_any} or (n_chry_members >= {n_min} and n_chry_members >= {share_min} x n_genes) | CHRY_ANY 3, CHRY_MIN 2, CHRY_SHARE 0.1 |
| V4 | `vlist_dd_cc_share_rule` | vlist, dd | validate | xref:effects | isfinite(cc_share) and {safety} x cc_share < {share_max} and abs(mean_lfc) x (1 - {safety} x cc_share) >= {rest_min} | tables.cc_cleared: CC_SAFETY 2.0, CC_SHARE_MAX 0.5, LFC_MIN log2(1.2) |
| G1 | `line_gene_records_ge` | line | xref | xref:genotype | n_genes_recorded >= {n_min} | HYPERMUT_MIN_GENES 15 |
| G2 | `geno_unit_heavy_lines_ratio_ge` | geno_unit | xref | xref:genotype | n_alt_heavy >= {k_min} and n_alt_heavy / n_alt >= {ratio_min} x n_cmp_heavy / n_cmp | the hypermutation block of the genotype grades |
| G3 | `geno_def_other_gene_jaccard_ge` | geno_def | xref | xref:genotype | max_jaccard_other >= {jaccard_min} | the co-occurrence grade block |
| G4 | `geno_def_other_gene_phi_le` | geno_def | xref | xref:genotype | min_phi_other <= {phi_max} | the anti-occurrence grade block |
| G5 | `geno_def_gene_low_in_alt_share_ge` | geno_def | xref | xref:genotype | for a token of cols: x_low_alt >= {low_min} and x_kept_cmp >= {kept_min} | the "(deletion or silencing)" alert |

NaN compares False in every rule. V4 is "the cell-cycle prediction is not the larger part of the list's mean change"
by the e1e107c rule, stated as a rule; it is not a verdict. Tallies (flag_tally): `dd_up_n_flagged`,
`dd_down_n_flagged` (sets), `n_dd_flagged` (module_classes, drug_class_check), `flag_id_counts`, and
`info.json["flag_tallies"][id]`. Thresholds without a flag here: `READSHARE_*` named-gene branch (labels gone),
`DRIVER_*` (classes as numbers, 2.12), `ORGAN_P`, `TISSUE_P` (tables of every organ), `MIN_SIDE` (comparisons'
`set_side_lines_lt` covers the test's sides).

Registry part (exact content):
```json
{"part": "validate_genotype", "flags": [
 {"id": "module_read_sharing_share_ge", "level": ["module"], "stage": "validate", "source": "xref:crossref",
  "function": "tahoemap.validate.flag_modules",
  "rule": "n_read_sharing_members >= {share_min} x n_genes and n_read_sharing_members > 0",
  "definition": "at least share_min of the module's members are in a read_sharing_pairs row with another member",
  "inputs": ["validation/modules.csv:n_read_sharing_members", "validation/modules.csv:n_genes"],
  "thresholds": {"share_min": {"value": 0.2, "option": null, "unit": "share",
                               "definition": "share of the members at or above which the flag is set"}},
  "fields": {"n_read_sharing_members": {"dtype": "int32", "definition": "members in a read_sharing_pairs row with another member"},
             "n_genes": {"dtype": "int32", "definition": "members of the module"}},
  "template": "{n_read_sharing_members} of {n_genes} members in read_sharing_pairs rows; flag rule share >= {share_min}"},
 {"id": "module_median_lines_not_low_lt", "level": ["module"], "stage": "validate", "source": "numeric",
  "function": "tahoemap.validate.flag_modules",
  "rule": "median_lines_not_low < {share_max} x n_lines",
  "definition": "the median over members of the lines where the member is not on the low side is below share_max of the lines",
  "inputs": ["validation/modules.csv:median_lines_not_low"],
  "thresholds": {"share_max": {"value": 0.6, "option": null, "unit": "share of lines",
                               "definition": "share of the lines below which the flag is set"}},
  "fields": {"median_lines_not_low": {"dtype": "float32", "definition": "median over members of the lines where comparisons side is not 1"},
             "n_lines": {"dtype": "int16", "definition": "lines L"}},
  "template": "median member not low in {median_lines_not_low:.1f} of {n_lines} lines; flag rule < {share_max} x lines"},
 {"id": "module_chry_members_ge", "level": ["module"], "stage": "validate", "source": "xref:reference",
  "function": "tahoemap.validate.flag_modules",
  "rule": "n_chry_members >= {n_any} or (n_chry_members >= {n_min} and n_chry_members >= {share_min} x n_genes)",
  "definition": "members on chromosome Y (reference chrom Y or chrY) reach n_any, or n_min and share_min of the members",
  "inputs": ["validation/modules.csv:n_chry_members", "validation/modules.csv:n_genes"],
  "thresholds": {"n_any": {"value": 3, "option": null, "unit": "members", "definition": "members on chromosome Y that set the flag alone"},
                 "n_min": {"value": 2, "option": null, "unit": "members", "definition": "members on chromosome Y needed with share_min"},
                 "share_min": {"value": 0.1, "option": null, "unit": "share", "definition": "share of the members needed with n_min"}},
  "fields": {"n_chry_members": {"dtype": "int32", "definition": "members on chromosome Y"},
             "n_genes": {"dtype": "int32", "definition": "members of the module"}},
  "template": "{n_chry_members} of {n_genes} members on chromosome Y; flag rule >= {n_any}, or >= {n_min} and >= {share_min} of members"},
 {"id": "vlist_dd_cc_share_rule", "level": ["vlist", "dd"], "stage": "validate", "source": "xref:effects",
  "function": "tahoemap.validate.flag_list_dd",
  "rule": "isfinite(cc_share) and {safety} x cc_share < {share_max} and abs(mean_lfc) x (1 - {safety} x cc_share) >= {rest_min}",
  "definition": "the cell-cycle prediction scaled by safety is below share_max of the list's mean change and the change left after it is at least rest_min",
  "inputs": ["validation/set_dd_cc_share.npy", "validation/set_dd_mean_lfc.npy"],
  "thresholds": {"safety": {"value": 2.0, "option": null, "unit": "factor", "definition": "factor applied to the share before the rule"},
                 "share_max": {"value": 0.5, "option": null, "unit": "share", "definition": "scaled share below which the first condition holds"},
                 "rest_min": {"value": 0.263034, "option": null, "unit": "log2", "definition": "log2(1.2): change left after the scaled prediction needed for the second condition"}},
  "fields": {"cc_share": {"dtype": "float32", "definition": "set_dd_cc_share at (vlist, dd)"},
             "mean_lfc": {"dtype": "float32", "definition": "set_dd_mean_lfc at (vlist, dd)"}},
  "template": "cell-cycle share {cc_share:.2f} of mean lfc {mean_lfc:.3f}; flag rule {safety} x share < {share_max} and rest >= {rest_min}"},
 {"id": "line_gene_records_ge", "level": ["line"], "stage": "xref", "source": "xref:genotype",
  "function": "tahoemap.xref_parts.genotype.flag_lines",
  "rule": "n_genes_recorded >= {n_min}",
  "definition": "the line's metadata records name at least n_min distinct genes",
  "inputs": ["xref/genotype/lines.parquet:n_genes_recorded"],
  "thresholds": {"n_min": {"value": 15, "option": null, "unit": "genes", "definition": "distinct recorded genes at or above which the flag is set"}},
  "fields": {"n_genes_recorded": {"dtype": "int16", "definition": "distinct recorded genes of the line"}},
  "template": "{n_genes_recorded} genes recorded for the line; flag rule >= {n_min}"},
 {"id": "geno_unit_heavy_lines_ratio_ge", "level": ["geno_unit"], "stage": "xref", "source": "xref:genotype",
  "function": "tahoemap.xref_parts.genotype.flag_units",
  "rule": "n_alt_heavy >= {k_min} and n_alt_heavy / n_alt >= {ratio_min} x n_cmp_heavy / n_cmp",
  "definition": "lines with line_gene_records_ge set are at least k_min on the alt side and their share there is at least ratio_min times their share on the cmp side",
  "inputs": ["xref/genotype/units.parquet:n_alt_heavy", "xref/genotype/units.parquet:n_cmp_heavy"],
  "thresholds": {"k_min": {"value": 2, "option": null, "unit": "lines", "definition": "alt lines with the line flag needed"},
                 "ratio_min": {"value": 2.0, "option": null, "unit": "ratio", "definition": "ratio of the two shares needed"}},
  "fields": {"n_alt_heavy": {"dtype": "int16", "definition": "alt lines with the line flag"},
             "n_alt": {"dtype": "int16", "definition": "alt lines"},
             "n_cmp_heavy": {"dtype": "int16", "definition": "cmp lines with the line flag"},
             "n_cmp": {"dtype": "int16", "definition": "cmp lines"}},
  "template": "{n_alt_heavy} of {n_alt} alt lines and {n_cmp_heavy} of {n_cmp} cmp lines have line_gene_records_ge; flag rule >= {k_min} and share ratio >= {ratio_min}"},
 {"id": "geno_def_other_gene_jaccard_ge", "level": ["geno_def"], "stage": "xref", "source": "xref:genotype",
  "function": "tahoemap.xref_parts.genotype.flag_definitions",
  "rule": "max_jaccard_other >= {jaccard_min}",
  "definition": "the alt lines overlap the lines with a record of another gene with a Jaccard index of at least jaccard_min",
  "inputs": ["xref/genotype/definitions.parquet:max_jaccard_other"],
  "thresholds": {"jaccard_min": {"value": 0.5, "option": null, "unit": "Jaccard", "definition": "Jaccard index at or above which the flag is set"}},
  "fields": {"max_jaccard_other": {"dtype": "float32", "definition": "largest Jaccard index with another gene's any-record lines"},
             "max_jaccard_def": {"dtype": "int32", "definition": "the definition reaching it"}},
  "template": "Jaccard {max_jaccard_other:.2f} with definition {max_jaccard_def}; flag rule >= {jaccard_min}"},
 {"id": "geno_def_other_gene_phi_le", "level": ["geno_def"], "stage": "xref", "source": "xref:genotype",
  "function": "tahoemap.xref_parts.genotype.flag_definitions",
  "rule": "min_phi_other <= {phi_max}",
  "definition": "the phi coefficient of the definition's sides with another gene's any-record sides is at most phi_max",
  "inputs": ["xref/genotype/definitions.parquet:min_phi_other"],
  "thresholds": {"phi_max": {"value": -0.5, "option": null, "unit": "phi", "definition": "phi at or below which the flag is set"}},
  "fields": {"min_phi_other": {"dtype": "float32", "definition": "smallest phi with another gene's any-record sides"},
             "min_phi_def": {"dtype": "int32", "definition": "the definition reaching it"}},
  "template": "phi {min_phi_other:.2f} with definition {min_phi_def}; flag rule <= {phi_max}"},
 {"id": "geno_def_gene_low_in_alt_share_ge", "level": ["geno_def"], "stage": "xref", "source": "xref:genotype",
  "function": "tahoemap.xref_parts.genotype.flag_definitions",
  "rule": "for a token of cols: x_low_alt >= {low_min} and x_kept_cmp >= {kept_min}",
  "definition": "a token of the recorded gene is on the low side in at least low_min of the alt lines and not on it in at least kept_min of the cmp lines",
  "inputs": ["xref/genotype/definitions.parquet:x_low_alt", "xref/genotype/definitions.parquet:x_kept_cmp"],
  "thresholds": {"low_min": {"value": 0.5, "option": null, "unit": "share", "definition": "share of alt lines with the token low"},
                 "kept_min": {"value": 0.5, "option": null, "unit": "share", "definition": "share of cmp lines with the token not low"}},
  "fields": {"col": {"dtype": "int32", "definition": "the token with the largest x_low_alt among those meeting the rule"},
             "x_low_alt": {"dtype": "float32", "definition": "share of alt lines with the token low"},
             "x_kept_cmp": {"dtype": "float32", "definition": "share of cmp lines with the token not low"}},
  "template": "token {col}: low in {x_low_alt:.2f} of alt lines, not low in {x_kept_cmp:.2f} of cmp lines; flag rule >= {low_min} and >= {kept_min}"}
]}
```
Storage: dense masks (`module`: M; `vlist, dd`: S x D = 4.6 M; `line`: L; `geno_def`, `geno_unit`: rows) with
records for entries with fields (contract 4.4). The module constants of `validate.py` and `genotype.py` include no
name equal to a threshold name upper-cased (`SHARE_MIN`, `SHARE_MAX`, `N_ANY`, `N_MIN`, `SAFETY`, `REST_MIN`, `K_MIN`,
`RATIO_MIN`, `JACCARD_MIN`, `PHI_MAX`, `LOW_MIN`, `KEPT_MIN`; `one_definition`). Docs: `docs/flags/validate-genotype.md`
generated by `flags.docs("validate_genotype")`.

---------------------------------------------------------------------------------------------------------------------

## 7. Analysis description (text of `docs/validation.md`; definitions and numbers only)

`docs/validation.md` (owned by this package) consists of the paragraphs below, then `schema.readme("validate")` and
the genotype part's README block, then `docs/flags/validate-genotype.md` by reference. It replaces the validation
and genotype paragraphs of `docs/direction.md` (deleted by comparisons), and the docs package points to it from
`docs/DESIGN.md`, `docs/method.md` and `README.md` (request `validate-genotype--5`).

**What the validate stage computes.** For every gene list read from a published source (the lists of
`tahoemap/data/gene_set_lists.json`, MSigDB Hallmark, Reactome, HGNC gene groups, and any other source of the
reference stage) the stage writes how the list's tokens lie in the vector space of the embed stage: the mean and
median cosine of the token pairs, the share of positive cosines, the AUROC of the pair cosines against 20,000 random
token pairs, and a p value from 200 random token sets of the same size. Every list is scored, whatever its size;
tokens without a vector are counted and left out. The lists compiled for this suite (`control_sets.json`) are read
only with `--with-suite-lists` and every row from them names the source `suite_list:control_sets`.

**Lists and drug-doses.** For every list and every drug-dose the stage writes the mean z (corrected and uncorrected)
and the mean log2 fold change of the list's tokens, and the share of the mean change that the cell-cycle model of
the xref stage predicts. Each list row names the 5 drug-doses with the largest and the 5 with the smallest mean z
("5 of N"), with their flag ids of record.

**Pairs of lists.** Every pair of lists is a row: shared tokens, Jaccard index, and, with the shared tokens left out
of both lists, the mean cross cosine, the share of cross pairs in one module, and the distance of the two lists'
centroids on the nodal and signed maps. The pairs listed in the suite file additionally get the median cross
cosine, the share of negative cross cosines, the AUROC against random pairs and a map neighbour-mixing number.

**Modules and lists.** Each module of the graph stage, and each arm of a module with two opposite arms, is tested
against every list by the hypergeometric overlap test over the tokens with a vector; every test with at least one
shared token is a row with overlap, expected overlap, fold, log10 p and the Benjamini-Hochberg log10 q over all
tests. The module table names the list with the smallest p per source beside its numbers; a module is named
`M<id>` on every page. The table of arm tokens gives, for every token of an arm and every list sharing tokens with
that arm, the token's mean and largest cosine to the list's other tokens in the arm, and whether the token is on
the list.

**Lines.** For each module the stage counts the lines where its members are not on the low side of the comparisons
stage, the lines where at least half of the members are not low (core lines), and their organs (hypergeometric test
per organ over the lines with a recorded organ, every organ written).

**Drug annotations.** For every class text of the Tahoe metadata (`moa-broad`, `moa-fine`; "unclear" and "unknown"
are texts like any other) and of the ChEMBL records, the stage writes per module the class's drug-doses among the
module's 10 largest and 10 smallest module z, the counts at z >= 3 and z <= -3, the AUROC and a Mann-Whitney p of
the class's z against the other drug-doses. The drug-dose vectors of one class are compared with those of other
classes of the same source (pairs of one molecule left out): mean cosines and the AUROC, for all drug-doses and for
those with at least `min_active` significant genes.

**Genotype (xref part `genotype`).** Every record of the Tahoe cell-line metadata is written as recorded and joined
to a line by its Cellosaurus id, else by its cell name. For every recorded gene and every recorded value of each
field (any record, inferred effect, variant type, zygosity, protein change, codon of a substitution, gene type) the
lines with such a record (alt) are compared with the recorded lines without any record of the gene (cmp); lines with
another record of the gene, and lines without metadata, are on neither side. Definitions with the same two line sets
form one test unit. Each unit is tested on every gene (drug response and baseline level) and every drug-dose (cell
counts and selectivity) by the set test of the comparisons stage, once over all lines and once with arrangements
inside organs. 60 pseudo units of the same sizes, drawn without regard to any record, give the rate of small q
values when no record defines the sides. A line without a record of a gene reads "no record"; no genotype is
presumed. The validate stage then compares, for every unit and every list, the unit's per-gene contrast on the
list's tokens with that on the other tokens.

**Flags.** Flags are rule outcomes of the registry (`docs/flags/validate-genotype.md`), computed after the numbers and
shown as ids beside them; no number, row, order or cut uses them.

**Numbers of the run.** `validation/report.md` shows the first rows of each table ("k of N", the file with all N
rows named); `validation/metrics.json` holds the counts with their cuts stated in each entry.

---------------------------------------------------------------------------------------------------------------------

## 8. Tests and acceptance

### 8.1 `tests/test_validate_rules.py` (rewritten; `TEST = {"package": "validate-genotype", "kind": "unit", "required": "land"}`, output part `kind = "output"`)
Unit checks on toy inputs:
- `auroc_ties`: auroc counts ties 1/2; equals the Mann-Whitney U / (n1 n2) of scipy on random data (VALIDATE-REFERENCE-17).
- `list_collection`: reference sets, published and suite lists from toy `gene_set_index` / `list_members`; every list
  kept (sizes 0, 1, 2 included); `n_symbols_multi` counts names on 2 tokens; suite lists absent without the option
  (VALIDATE-REFERENCE-06, -08, -10, -11).
- `vlist_order_label_free`: permuting list rows of the inputs and token ids (variant P on the toy) leaves `vlist`,
  `members_digest` and every number unchanged.
- `background_seeds`: background and null draws depend only on n_v and n; two lists of equal size get the same null;
  `log10_p_random_*` formula (VALIDATE-REFERENCE-14..16, -18).
- `nan_vectors_left_out`: a token with a NaN unit row is counted in `n_no_vector`, never a cosine 0 (VALIDATE-REFERENCE-13).
- `set_dd_means_chunks`: set_dd arrays equal a direct mean for b = 1, 7, D; the unscaled twin and the w0 arrays
  (VALIDATE-REFERENCE-21, -26, -27, -30).
- `cc_share_formula`: the list share equals `min(|pred|/|lfc|, 1)` with sign rules; V4 flag mask equals the e1e107c
  `tables.cc_cleared` on the same values (golden values copied into the test) (VALIDATE-REFERENCE-25).
- `top_dd_ties`: equal means ordered by dd, `n_tied_beyond` counted (VALIDATE-REFERENCE-22, -29).
- `pair_sums_equal_direct`: every column of `set_pairs` equals the direct computation (explicit cross cosine blocks)
  on 30 random lists with shared tokens (VALIDATE-REFERENCE-32).
- `map_mixing_ties`: equal distances share the k-th slot fractionally; row order does not change the value
  (VALIDATE-REFERENCE-33).
- `enrichment_rows`: every (unit, list) with overlap >= 1 written, one-member arms included, log10 p equals
  `hypergeom.logsf` (no underflow at p < 1e-300), BH over all A x S entries, unrounded expected and fold, overlap
  cols in member order (VALIDATE-REFERENCE-36..-39); `overlap_independent` on a toy read-sharing pair.
- `lineage_numbers`: `median_lines_not_low`, `n_core_lines`, `core_lines` from a toy side array; V2 set from the
  values only (VALIDATE-REFERENCE-57; TESTS-77, -106).
- `modules_no_labels`: `modules.csv` has no column named label*, display, alert, grade, raised, lowered; best list
  ties by digest then vlist (VALIDATE-REFERENCE-41..-43, -59; TESTS-76, -104).
- `module_classes_every_class`: every class with >= 1 drug-dose has a row per module; a class leading every module is
  still written (no 25 % rule); "unclear" is a class (VALIDATE-REFERENCE-49..-51, -53; TESTS-105, -107).
- `drug_class_check_pairs`: same-molecule pairs left out; one row per class and subset, NaN when not computable
  (VALIDATE-REFERENCE-70..-72).
- `line_auroc_exact`: exact enumeration when C(n, k) - 1 <= LINE_PERM (p equals the exact permutation p), Monte Carlo
  otherwise with `p_method`; seed from sizes and dd (VALIDATE-REFERENCE-84, -85; TESTS-108 KEEP: 2,000).
- `report_marks`: every capped table has a `k of N` line naming the file; xref text only in `Cross-reference:` lines
  or `Xref` columns; flag ids only in `Flags` lines or columns; no `BANNED_WORDS`, no `⚠`, no arrow characters, no
  "novel", "raised by", "lowered by", "wild type", "presumed", "natural knockout" (VALIDATE-REFERENCE-91..-103;
  TESTS-120).
- `report_neighbour_section`: section 4 rows ordered by (share desc, dd, dd_b), the first NB_TABLE_MAX, counts by
  flag id equal to the counts of the dd_pairs flag masks (TESTS-53, VALIDATE-REFERENCE-77..-80; TESTS-109: no
  `_split_where`, the well columns read as tables writes them).
- `suite_flags_in_lists`: with the option, the suite translation-class flag id appears in `dd_up_flags` where xref
  sets it; no list filtered by it exists (VALIDATE-REFERENCE-28; TESTS-58).
- `no_global_warning_filter`: importing and running validate leaves `warnings.filters` unchanged (VALIDATE-REFERENCE-104).
- `inputs_missing_recorded`: removing `reference/` or `xref/genotype/` gives zero-row tables with `inputs_missing`
  entries; any other exception propagates (VALIDATE-REFERENCE-107).
- `legacy_units_header_only`: each legacy unit of 2.18 exists with its e1e107c header and zero rows; the legacy
  readers (`vault`, `query`, `html_map`, `explorer` functions reading them, called on the toy output) do not raise.
- `deprecated_names`: `validate.README`, `TL_WORDS`, `DRIVER_MIN_Z`, `LINEAGE_MAX_SHARE` resolve through `__getattr__`.
Output checks on the fixture run (`kind = "output"`): `row_counts` (rows of every file as 4.2's formulas with the
run's S, A, M, U_g; `set_pairs` = S (S - 1) / 2), `planted_lists` (the planted lists of `ground_truth.json`, read by
the test: their `auroc_cos` ranks among the top quarter of their source; the planted module x list overlap has
log10_q < log10(Q_CUT)), `planted_classes` (the planted class of the synthetic data has `auroc_z` >= 0.8 with the
planted module), `metrics_cuts` (every count object states cut, k, n; TESTS-81), `report_order` (sections 1-10 then
Design facts and Files; section 3 present: TESTS-78 KEEP), `dossier_sections` (each of X4, X8, X9, X10, X11 built
from the seed-0 fixture OUT through `surface_parts/validate_genotype.py` equals the rows of its source file in the
declared order and cap; FEASIBILITY-3, COMPLETENESS-3, -9).

### 8.2 `tests/test_xref_genotype.py` (new; `TEST = {"package": "validate-genotype", "kind": "unit", "required": "land"}`, output part `kind = "output"`)
- `locate_paths`: `file_index.json` with Windows paths (`C:\\data\\metadata\\x.parquet`) and a `data_dir` re-rooted on
  `--data`; duplicates by normcase/realpath; statuses `not_found` and `unreadable` recorded with zero-row outputs; no
  `drivers` fallback (DIRECTION-19, -20).
- `records_verbatim`: every metadata row is a record (empty gene included); no value rewritten (CORE-91); the join by
  Cellosaurus id, then by cell name, `matched_by` (DIRECTION-44); column names written from `XREF_SOURCE_COLUMNS`.
- `lines_no_record`: lines without a record have recorded False and no status word; no "wild type" anywhere under
  `xref/genotype/` (TABLES-43, TESTS-62, -93).
- `definitions_all_values`: every field value is a definition, sizes 1 included; codon rule on `p.G12C`, `G12C`,
  `p.T125T` (no codon), `p.S90fs` (no codon) (DIRECTION-06, -46; TESTS-127); suite hotspots only with the option.
- `definition_order_label_free`: renaming genes and permuting metadata rows leaves `geno_unit` and the line sets
  unchanged; definitions of one unit compare as a multiset (DIRECTION-42, -45).
- `cooccurrence_values`: Jaccard and phi on a toy with two genes recorded in the same lines; flags G3, G4 set from the
  values only (DIRECTION-48).
- `pseudo_units`: seeds from sizes and index; accepted draws below the phi cuts; same draws whatever the gene names.
- `test_groups_rows`: the response row of a unit equals `comparisons.test_groups` called directly on its sides; the
  stratified call keeps arrangements inside organs (strata codes by smallest line key).
- `families`: definition and pseudo families have separate BH; `log10_q_unit` per row.
- `organ_tables`: every organ row of every group, k = 0 included; chi-square Monte Carlo p seeded by sizes.
- `cset_records`: low-side record counts equal a direct count.
- `heavy_lines_flag`: G1, G2 on a toy with one line of 20 recorded genes (DIRECTION-49, VAULT-139).
Output checks on the fixture run: `planted_genotype` (the synthetic KRAS codon-12 plant of `ground_truth.json`, read
by the test: the unit of the KRAS codon definition (kind 5) has log10_q < log10(Q_CUT) in `selectivity/` at the
planted drug-doses; the TP53 any-record unit at the planted response targets in `response/`), `pseudo_rate` (the pseudo family's share of q < Q_CUT is at most 2 x Q_CUT on the fixture), and
`no_interpretation` (no `BANNED_WORDS` in any text unit of `xref/genotype/`).

### 8.3 Acceptance commands and expected results
1. `python3 tests/test_contract.py --static`: no FAIL; `validate.py`, `xref_parts/genotype.py` converted (CONTRACT
   2.0.0); the registry part valid; `docs/flags/validate-genotype.md` equal to `flags.doc_markdown("validate_genotype")`.
2. `python3 tests/run_tests.py --seed 0`: no FAIL; the blocks of 8.5 RETIRED with their replacements PASS; the
   `test_contract` output checks pass (`schema_complete`: every validation and xref/genotype file declared, axis
   sizes consistent, row orders as declared).
3. `python3 tests/test_validate_rules.py` and `python3 tests/test_xref_genotype.py`: every check PASS.
4. Output relations on the fixture run: `sets` rows = lists of all sources read; `n_in_space + n_no_vector = n_tokens`;
   `set_pairs` rows = S (S - 1) / 2; `enrichment` rows + `info.counts.enrichment_overlap_0` = A x S; `module_classes`
   rows = M x classes with >= 1 drug-dose; `unit_list_tests` rows = U_g x S; `xref/genotype/records.parquet` rows =
   metadata rows; every definition's geno_unit has the same alt and cmp lines; `organ_groups` rows = (U_g + S0) x Q;
   the legacy units have zero rows.
5. Invariance: `python3 tests/test_invariance.py --to validate --variants R,N,K,P,D,S,X,chunks:min,chunks:7`:
   `Report.ok()`. Design facts: R: validate's xref units (lists matched from relabelled symbols against the unchanged
   reference cache) may differ, status XREF_LABEL (CV1); every non-xref unit SAME; genotype records join by the
   relabelled ids consistently (metadata relabelled with the data), so record rows align; definition texts are xref.
   N, K: units with a `label_rule` (symbol_tokens, symbol_match_published_list, line_metadata_join, line_name_exact)
   may differ as RULE; nothing else. P: draws are positions in col order; `vlist`, `vclass`, `geno_unit`, `organ`
   orders depend on keys and source text only; records and definitions of one line or unit are multisets. D: the
   vehicle is a drug-dose (excluded from classes by `is_vehicle`, a design unit). S: no file layout is read. X:
   schema_complete only (reference empty: reference lists absent, recorded in inputs_missing). chunks: the set_dd
   sums, pair blocks and genotype blocks are fixed arithmetic units; byte-identical except run facts.
6. Inert: `python3 tests/test_inert.py --to validate --modes blank,random:1,extreme,min_cells`: `Report.ok()`; units
   allowed to differ: flag-role units only (`flags` columns, `dd_up_flags`, `dd_down_flags`, `*_n_flagged`,
   `n_dd_flagged`, `flag_ids`, `flag_id_counts`, `n_alt_heavy`, `n_cmp_heavy` (flag_record), report `Flags` lines and
   columns, `validation/flags/*`, `xref/genotype/flags/*`, `info.json` flag keys).
7. Scale: `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages validate,xref --xref-parts genotype --genes
   62713`: peak RSS <= 1.10 x `mem_need` + 0.10 GB and `mem_need` <= 3 x measured + 0.5 GB per stage; final bytes
   within 10 % + 1 MB of the counted `disk_bytes` entries (BYTES_PAIR_ROW calibrated here); the genotype part's
   per-unit minutes x U_g(REAL) <= 60 minutes on the 4-CPU, 15 GB test machine; `need()` at REAL_DIMS reported:
   validate 0.31 GB memory, 1.13 GB disk (0.31 GB bounds); genotype 0.85 GB memory, 4.33 GB disk.
8. Line length <= 120 in every owned `.py`; the model-name check judged; no `BANNED_WORDS` in outputs, docstrings,
   registry entries, FileSpec definitions, `docs/validation.md`; identifiers exempt by RX-C3 (the e1e107c names of
   the legacy units of 2.18 and their headers, the `DEPRECATED` attribute names, `SOURCE_IDENTIFIERS`: the metadata
   column names and the suite rule names such as the line rule of the KRAS control).
9. `test_contract.imports_resolve` (DEPRECATED names of 1.3 present) and `test_contract.legacy_units` (2.18 listed).
10. Legacy surfaces on the fixture run: vault, map, lookups and explorer (legacy until rounds 6-8) run on the
    header-only legacy units without error (contract 8.5 step 2).

### 8.4 Lessons of brief section 4, as designed in
| lesson | where |
|---|---|
| every array held at once is in `mem_holds`, BH copies included; no stage builds a pair table in memory | 2.6 sums, 4.1, 4.3 |
| no flag selects a row, an order or a cut; a filtered list is never written | 2.4 (`dd_up` by value), 2.12, 3.7 (`organ_dd` replaces the selective-line flag groups), section 6 |
| label-free seeds and draws in key order; ties marked | 2.3, 2.13, 3.5, 3.7 |
| a missing input is recorded, an error is raised | 1.1, 3.1, VALIDATE-REFERENCE-107 |
| xref blocks of earlier parts kept when a part reruns | 1.3 (xref merges the part block) |
| Windows: memmaps closed before replace, both separators, normcase / realpath | section 5, 3.1 |
| one implementation of a test | `comparisons.test_groups` for every genotype test |
| a check that cannot compare fails | report marks (2.15), CV1, CV5 |
| generated README, no version text | 2.16 |
| cuts printed with "k of N" and the file of all N | 2.1, 2.15 |

### 8.5 Retired legacy test blocks (`tests/retire/validate-genotype.txt`)
Block ids as the harness names them (contract 8.6). The harness deletes these blocks when it applies
`validate-genotype--2` (round-6 amendment step); the entries go with them.

| block | replacement | until | reasons |
|---|---|---|---|
| `checks::(a) the HDAC module is named by its driving class (HDAC inhibitors), not by Carbamazepine (Tahoe calls it an HDAC inhibitor; ChEMBL does not)` | `test_validate_rules::module_classes_every_class` | - | TESTS-75, -76, -105 |
| `checks::(b) the glucocorticoid module: 'raised by glucocorticoid receptor agonist' (>= 3 of the 4)` | `test_validate_rules::planted_classes` | - | TESTS-75, -76 |
| `checks::(c) the ribosome-biogenesis module: 'lowered by' an mTOR class (>= 3 of the 5)` | `test_validate_rules::planted_classes` | - | TESTS-75, -76 |
| `checks::(d) curated control sets keep their labels (NRF2, DREAM, E2F, proteasome)` | `test_validate_rules::planted_lists` | - | TESTS-75, -103 |
| `checks::(e) every label row has label_weak, label_drugs, label_display, label_alert` | `test_validate_rules::modules_no_labels` | - | TESTS-76, -104 |
| `checks::(f) the lineage-restricted module carries its alert and tag; the others do not` | `test_validate_rules::lineage_numbers` | - | TESTS-77, -106 |
| `checks::report: sections 1-10 then Caveats and Files; section 3 by Tahoe and by ChEMBL classes` | `test_validate_rules::report_order` | - | TESTS-78 |
| `checks::section 8: line-selective positive controls (KRAS plant by sel_z, TP53 by response strength or sel_z)` | `test_xref_genotype::planted_genotype` | - | TESTS-79 |
| `checks::novel_edges.csv has the lineage and read-sharing columns; metrics.json counts them` | `test_validate_rules::metrics_cuts` | - | TESTS-81 |
| `checks::section 4 (neighbouring wells): the planted artifact and top-dose tiers, one row per drug-dose with a tier, the counts of tables/info.json` | `test_validate_rules::report_neighbour_section` | - | TESTS-53 |
| `checks::sections 1 and 9: the translation-inhibitor caveat words and the raisers without translation inhibitors` | `test_validate_rules::suite_flags_in_lists` | - | TESTS-58 |
| `checks::(j) TP53 'not recorded' (never 'wild type')` | `test_xref_genotype::lines_no_record` | - | TESTS-62 |
| `test_fix_back::F7 class names as plural noun phrases` | `test_validate_rules::module_classes_every_class` | - | TESTS-115 |
| `test_fix_back::R11 the validation report's words` | `test_validate_rules::report_marks` | - | TESTS-120 |
| `test_fix_back::R11 F7 the validation report's wording and the module labels` | `test_validate_rules::report_marks` | - | TESTS-120 |
| `test_surfaces::validation_full_checks` | `test_validate_rules::enrichment_rows` | - | VALIDATE-REFERENCE-40, -39 |
| `test_explorer::3 drivers: one row per line and gene` | `test_xref_genotype::records_verbatim` | - | TESTS-163 |

`(f)`'s replacement `lineage_numbers` (unit check: `median_lines_not_low`, `n_core_lines`, V2 from the values) is in
8.1's list by this name. The TP53 parts of `test_surfaces::vault_wave2_checks`, `lookup_wave2_checks`,
`map_wave2_checks` and the group contrast of `test_explorer_browser::_reasons` test surface wording; they stay until
the surface package that converts the page retires them (vault round 6, map and lookups round 7, explorer-app
round 8 for `test_explorer_browser`), with replacement checks in those packages' tests reading `xref/genotype/` (spec inputs 9.3; TESTS-137,
-195). If one of these blocks fails at this package's land because a legacy surface reads a header-only legacy unit,
the block gets an entry here with replacement `test_validate_rules::legacy_units_header_only` and until = that
surface package (decided at land, recorded in the delivery file).

---------------------------------------------------------------------------------------------------------------------

## 9. Dependencies, requests and spec inputs

### 9.1 On earlier packages
- contract and harness (round 1): `common` (`write_table`, `write_json`, `PartWriter`, `open_array`, `close_memmap`,
  `replace_file`, `remove_file`, `read_rows`, `chunk_size`, `Need`, `bh_log10`, `fmt_q`, `log10_p_from_z`, `k_of_n`,
  `cap_rows`), `keys` (`top_k`, `sort_with_ties`, `label_free_seed`, `tie_rep`), `flags`, `schema`, `xref_registry`
  (`XrefPart`, `XrefUse`, `LabelRule`, `read`, `XREF_SOURCE_COLUMNS`), the variant and inert runners.
- core (round 2): `atlas/effects/keys/*`, `DD_z`, `DD_z_unscaled`, `DD_lfc`, `DD_lfc_W0`, `lines.csv`, `info.json`
  (`Q_CUT`), the dd-level and gene-level flags of record; the removal of the metadata join from `lines.csv` (CORE-37,
  CORE-91 arrive here).
- tables (round 3): `drug_line_response.parquet` (`sel_z`, `sel_z_unscaled`, `response_strength`,
  `response_strength_uncorrected`, `measured`), `dd_pairs.parquet` and `info.json["neighbour_flags"]`, the legacy
  `lines.tp53_status` = "" (TABLES-43 arrives here).
- reference (round 3): `gene_set_index.parquet`, `gene_set_members.parquet`, `genes.parquet` (`chrom`), rule
  `symbol_tokens` (`reference.symbol_tokens`).
- space (round 4): `embed/gene_unit*.npy`, `drugdose_vectors*.npy`, `embed/drugdoses.parquet` (`n_sig_genes`),
  `embed/info.json` (`min_active`), `graph/nodes.parquet` (module, arm_code, axis_proj, member_order, x, y, xs, ys),
  `graph/modules.parquet` (arms_opposite), `module_pooled_z*.npy`, `relations/gene_relations.parquet`; space 30
  section 9.3 asks validate-genotype to replace `embed.capped` by `common.cap_rows` / `k_of_n` and to take read sharing
  from xref: done (2.8, 2.10, 2.15).
- comparisons (round 5): `test_groups` (1.2 of 40), `gene_line/side.npy`, `line_sets.parquet`, `controls.json`,
  `info.json` (JACCARD_CO, PERMS), `comparisons.need` (phase E holds for `need_part`).
- xref (round 5): the files named in 8.6 of 50 (`list_members`, `modules`, `read_sharing_pairs`, `drugs`,
  `drug_pairs`, `gene_pairs`, `cc_pred`, `cc_pred_W0` (50 4.3, request validate-genotype--1 folded in), suite files,
  `line_controls`), the part slot `genotype` (order 3), part
  options, `XrefPart.run_part` / `need_part`, merging of part blocks into `xref/info.json` and `xref/README.md`.

### 9.2 Requests (files `plan/requests/validate-genotype--<n>.md`)
| file | to (owner) | round | change | items | test |
|---|---|---|---|---|---|
| `validate-genotype--1.md` | xref (`tahoemap/xref_parts/effects.py`, `schema_parts/xref.py`) | - | STATUS: applied (spec input), 50-reference-xref.md 4.2.3 step 6 and 4.3: `xref/effects/cc_pred_W0.npy` (dd, gene; float32; role xref; `twin_of = "cc_pred"`), written by xref in round 5, so `set_dd_cc_share_w0` (2.5) has values at this package's land (COMPLETENESS-4, FEASIBILITY-9) | VALIDATE-REFERENCE-27 | `test_xref::cc_pred_w0` |
| `validate-genotype--2.md` | harness (`tests/checks.py`, `tests/test_fix_back.py`, `tests/test_surfaces.py`, `tests/test_explorer.py`) | 6 (amendment) | delete the blocks of 8.5 and every helper only they use (`_validation_checks` keeps `report written`); the entries of `tests/retire/validate-genotype.txt` are deleted with them | TESTS-53, -58, -62, -75..-81, -115, -120, -163 | `run_tests --seed 0`: no RETIRED entry of this package left |
| `validate-genotype--3.md` | docs (`docs/DESIGN.md`, `docs/method.md`, `docs/quick-start.md`, `README.md`) | 6 (amendment) | replace the module-label, compiled-list, presumed-genotype and causal texts named by the items with the definitions of section 7 and a link to `docs/validation.md`; the compiled lists are described as suite lists read only with `--with-suite-lists`; the test example of quick-start uses a class text of the Tahoe metadata | REVIEW-DATA-DOCS-188, -204, -207, -208, -211, -287, -298, -299, -313, -354, -362, -367 | `test_contract` docs scan: no `BANNED_WORDS`, no "presumed" |
| `validate-genotype--4.md` | space (`docs/vector-space-and-nodal-map.md`) | - | STATUS: applied (spec input), 30-space.md 7 item 0: the two paragraphs naming modules by compiled sets and the class-check paragraph replaced by a link to `docs/validation.md` and the sentence "modules are named M<id>; list overlaps are xref columns of validation/modules.csv" | REVIEW-DATA-DOCS-333, -336, -339 | the docs scan of `test_contract` |
| `validate-genotype--5.md` | harness (`tests/test_scale.py`) | 6 (amendment) | `--xref-parts LIST` passed to the run; the per-part `phase_minutes` of `xref/info.json` printed and the extrapolation of 8.3 step 7 checked when `genotype` runs | VALIDATE-GENOTYPE-N06 | `test_scale --stages xref --xref-parts genotype` prints the extrapolated minutes |
| `validate-genotype--final.md` | validate-genotype (round 9) | 6 | delete the legacy units of 2.18 and their FileSpecs, `validate.DEPRECATED` and `__getattr__`, the part option `--truth` (once `tests/run_tests.py` no longer passes it) | VALIDATE-GENOTYPE-N01 | integration: zero `legacy:` units, `deprecated_unused` |

### 9.3 Spec inputs (no request; the package named does the work in its own round)
- vault (round 6, parallel): module notes name modules `M<id>`; the list overlaps, best list per source, read-sharing
  counts, chrY counts and module x class rows are an xref block with source names and numbers (VAULT-152, -155,
  -156; MAP-19 rule); arm tokens x lists come from `arm_gene_list_cos.parquet` first N by mean_cos with "k of N"
  (VAULT-103, -154); line notes take organ, records and units from `xref/genotype/` (records verbatim, "no record"
  for a gene without one; the count of recorded genes as a number, flag `line_gene_records_ge` by id; VAULT-47, -91,
  -138, -139); organ tables from `module_organs.parquet`, `organ_groups.parquet`, `organ_dd.parquet` (VAULT-117); the
  suite-list blocks (control lists, line controls, home validation lines) only when `validation/info.json`
  `with_suite_lists` is true, labelled `suite_list:control_sets` (VAULT-08, -115, -121, -167); line controls are keyed
  by `dd`, not matched by text.
- map (round 7): module names `M<id>`; best list per source as an xref field of the module panel (MAP-19); suite
  lists only with the option, marked (MAP-20); module flags by id with their numbers from `flags.render` (MAP-22);
  genotype shown as recorded from `xref/genotype/records.parquet` and "no record" otherwise (MAP-112).
- lookups (round 7): the line header prints organ and records from `xref/genotype/` and flag ids; no TP53 status word
  (LOOKUPS-EXPLORER-54).
- explorer-data (round 8): the line files take records, units and organ from `xref/genotype/` by line key (no
  cell-name matching, LOOKUPS-EXPLORER-106; no text parsing, -121, TESTS-163); the `xg` / `xl` parts carry the
  genotype units of 70-surfaces 6.3 (X9, X10, X11; COMPLETENESS-3); `docs/explorer-data.md` refers to
  `docs/validation.md`.
- explorer-app (round 8): TP53 shown as its records or "no record" (-129); group contrasts on the gene page come from
  the `xref/genotype/response/` and `baseline/` rows of the unit in the data files (-172, TESTS-195 replaced by a check
  reading them); the Genetics tab lists units and their numbers, no "natural knockout" column (-202); `docs/explorer.md`
  refers to `docs/validation.md`.
- surfaces-base (round 2) and the source parts (FEASIBILITY-3, COMPLETENESS-9): the numeric dossier moves to
  `tahoemap/surfaces.py` (70-surfaces 2; brief D3, 3.5); only `tahoemap/review/dossier.py` is deleted. Its TP53 /
  genotype / organ text leaves the numeric rows and is shown as the cross-reference blocks X8 (line genotype records)
  and X9 (genotype definitions and units of the line) after the numbers, read from `xref/genotype/`; X10 shows the
  organ tables (`organ_groups`, `organ_dd`), X4 and X11 the validation files (`modules.csv`,
  `arm_gene_list_cos.parquet`). This package owns `tahoemap/surface_parts/validate_genotype.py` (`SECTIONS` for X4, X8, X9, X10,
  X11 of 70-surfaces 2.2-2.4; each built from the validation or `xref/genotype/` file the section names through
  `xref_registry.read`), with test `test_validate_rules::dossier_sections`. The vault (round 6) reads validation and
  genotype files through these sections from its round-6 amendment on (70-surfaces 3.1; FEASIBILITY-3).
- integration (round 9): applies `validate-genotype--final`.

### 9.4 What later packages get
`validation/` files of section 2 (FileSpecs, `M<id>` naming, `k of N` rules), `xref/genotype/` files of section 3,
the registry part of section 6, `docs/validation.md`, and the legacy units until round 9.

---------------------------------------------------------------------------------------------------------------------

## 10. Contract changes (CV1 - CV5): applied in 01-contract.md

Every change asked by this spec is now contract text; the pointers:
- CV1 (variant R compares the xref-role units of validate's files as SAME or XREF_LABEL; every non-xref unit SAME
  after mapping): C5.6.3, C5.7 (row R).
- CV2 (`keys.tie_rep` identity for `vlist`, `vclass`, `geno_unit`, `organ`; smallest `geno_def` of its `def_tie`
  group; `geno_record` rows keyed by (`line`, `record_digest`), tie group `line`): C3.3.4.
- CV3 (legacy units with the e1e107c header and zero rows, "header only" in the definition): C7.2.
- CV4 (`Col.label_rule` accepts a tuple of rule names of one family): C5.1, C5.6.3.
- CV5 (text spans inside `xref_text_marks` are RULE in N and K when the FileSpec declares `text_label_rules`):
  C5.1 (`FileSpec.text_label_rules: tuple[str, ...] = ()`, LabelRule names, text kinds only; `test_contract.schema`
  checks each name is a LabelRule; COMPLETENESS-8), C5.6.4. `validation/report.md` declares `text_label_rules =
  ("symbol_tokens", "symbol_match_published_list", "proteasome_name_pattern", "line_metadata_join")`.
- Not a contract change: `n_low_gene_record_by_type`, `n_other_gene_record_by_type` are `list<int32>` (3.7;
  COMPLETENESS-7).
- Also contract text now: the surface parts (C6.2; FEASIBILITY-3): `tahoemap/surface_parts/validate_genotype.py`
  (9.3).
- Reused without change: 40-comparisons C1 (`rows:<table>` axis sizes: `vlist`, `vclass`, `geno_unit`, `geno_def`,
  `organ`; C5.4), 50-xref RX-C1 (`xref:reference` flag source), RX-C3 (`SOURCE_IDENTIFIERS`: the metadata column names
  and the suite rule names), RX-C4 (`row_rule` of `records.parquet`), RX-C5 (xref key lists `cols`, `alt_lines`), RX-C7
  (xref flags under `xref/genotype/flags/`), 30-space CS2 (`disk_bound`), CS5 (tie-group rows as multisets), 20-tables
  C4 (flag records of the two-axis level `vlist, dd`), C6 (`list<int32>` key_ref columns).

---------------------------------------------------------------------------------------------------------------------

## 11. Dispositions

One entry per routed item (197), with the routed disposition and the package doing the work; surface items are
carried by the spec inputs of 9.3 or the requests of 9.2. New items follow in 11.9.

### 11.1 Items routed from the core and tables audits

#### CORE-37 — XREF — package `validate-genotype`
The cell-line metadata is read only by the genotype xref part (3.1-3.3); core's `lines.csv` carries no metadata
column. Records are rows of `xref/genotype/records.parquet`, joined to lines by the listed rule `line_metadata_join`.

#### CORE-91 — XREF + UNCAP — package `validate-genotype`
Every metadata row is a record, nothing filtered or rewritten (3.2); every recorded value of every field is a
definition (3.4). Check `test_xref_genotype::records_verbatim`.

#### TABLES-43 — XREF — package `validate-genotype`
TP53 records are rows of `records.parquet` like any gene's; a line without a record has `recorded` False or no TP53
row and every surface writes "no record" (3.3). Tables writes the legacy `tp53_status` as "" until round 9. Check
`test_xref_genotype::lines_no_record`.

### 11.2 Items routed from the direction audit

#### DIRECTION-05 — OPTION-OFF — package `validate-genotype`
The p53 / NRF2 / DNA-damage symbol lists leave the code (`P53_TARGETS`, `NRF2_TARGETS`, `DNA_DAMAGE_TARGETS`, 1.4);
as suite lists of `control_sets.json` they are read only with `--with-suite-lists` through xref and enter
`unit_list_tests` like any list (2.11), source `suite_list:control_sets`.

#### DIRECTION-06 — XREF — package `validate-genotype`
Variant types are definitions by their recorded values (kind 2), no truncating list; the hotspot dict is the suite
constant `SUITE_HOTSPOTS` (kind 7, source `suite_list:genotype_hotspots`) used only with the option (3.4).

#### DIRECTION-14 — XREF — package `validate-genotype`
The organ is joined in the genotype part by `line_metadata_join` and written in `lines.parquet` / `organs.parquet`
(3.3); no numeric stage reads it; organ strata reach comparisons only through `test_groups(strata=...)` called by the
part.

#### DIRECTION-19 — FIX — package `validate-genotype`
`locate_metadata` records `read`, `not_found` or `unreadable` with the exception text in the part block; the outputs
are written with zero rows; there is no fallback to the `drivers` text (3.1). Check
`test_xref_genotype::locate_paths`.

#### DIRECTION-20 — FIX — package `validate-genotype`
Paths from `file_index.json` are normalised for both separators, re-rooted on `--data` through `data_dir`, and
compared by `os.path.normcase(os.path.realpath(p))` (3.1, section 5).

#### DIRECTION-41 — DELETE — package `validate-genotype`
No sign factor and no tissue prose: the organ-stratified twin of every test (3.6) and the organ tables (3.7) are
numbers.

#### DIRECTION-42 — LABEL-FREE — package `validate-genotype`
Organ codes are ordered by each organ's smallest line key; the co-occurrence extremes break ties by `geno_def` and
write `n_tied_*` (3.3, 3.4).

#### DIRECTION-43 — XREF — package `validate-genotype`
Genotype definitions, units and their tests are the xref part's files (3.4-3.6), computed with
`comparisons.test_groups`; no comparisons row holds a genotype value (D2).

#### DIRECTION-44 — XREF — package `validate-genotype`
Records join lines by the listed LabelRule `line_metadata_join` (Cellosaurus id, then cell name), `matched_by`
written (3.2); no drivers text is parsed.

#### DIRECTION-45 — LABEL-FREE — package `validate-genotype`
Units are ordered by sizes and line-key lists (3.5); definitions by their line sets first, then kind and recorded
text, with the definitions of one unit compared as a multiset (`def_tie`, CV2).

#### DIRECTION-46 — UNCAP — package `validate-genotype`
Every recorded value is a definition and every distinct line partition a unit, one-line sides included; units with a
side below 2 lines are written with NaN tests and `testable` False (3.4, 3.5).

#### DIRECTION-47 — NUMBERS-ONLY — package `validate-genotype`
No alert text: the recorded values are written verbatim and counted (`n_alt`, `n_cmp`, `n_neither`, `n_alt_organs`;
3.4); `rec_infer_dm` is a recorded field, not a reading.

#### DIRECTION-48 — FLAG — package `validate-genotype`
Co- and anti-occurrence are the xref columns `max_jaccard_other`, `min_phi_other` with the definition reaching them;
flags G3 and G4 (section 6) are set from them; no grade is blocked.

#### DIRECTION-49 — FLAG — package `validate-genotype`
`n_genes_recorded` per line and `n_alt_heavy` / `n_cmp_heavy` per unit are numbers; flags G1 and G2 (section 6); no
cause text.

#### DIRECTION-51 — XREF — package `validate-genotype`
Overlap of units with comparisons low-count sets is in `units.parquet` (`cset_best`, `cset_best_jaccard`,
`n_csets_jaccard_ge`) and record counts per set in `cset_records.parquet` (3.5, 3.7); comparisons rows hold none.

#### DIRECTION-113 — XREF — package `validate-genotype`
The named controls (TP53, KEAP1, KRAS G12C, adagrasib) are replaced by `unit_list_tests.parquet` over every unit and
every list (2.11) and, only with the option, the suite line controls (2.13); no name selects a row; numbers only.

#### DIRECTION-140 — XREF — package `explorer-data`
`direction_view.control_alerts` goes with the direction views (explorer-data deletes them, round 8); the pages read
`validation/unit_list_tests.parquet` and, with the option, `validation/line_controls.parquet` by key (spec input
9.3).

#### DIRECTION-149 — NUMBERS-ONLY — package `validate-genotype`
`docs/direction.md` is deleted by comparisons; the genotype description is the paragraph of section 7 in
`docs/validation.md` (definitions and numbers, no examples of readings).

#### DIRECTION-158 — XREF — package `validate-genotype`
The controls documentation becomes the unit x list and suite line-control paragraphs of `docs/validation.md` (section
7): no named genes, no expected sign, no synthetic results.

### 11.3 Items routed from the validate-reference audit

#### VALIDATE-REFERENCE-01 — NUMBERS-ONLY — package `validate-genotype`
The module docstring lists the computations and the files of section 2 in the words of their FileSpec definitions.

#### VALIDATE-REFERENCE-02 — FLAG — package `validate-genotype`
`dd_up` / `dd_down` are the first SET_TOP_DD by value (`keys.top_k`, `n_tied_beyond`); flag ids are columns beside
them (2.4); `embed.capped` is not called.

#### VALIDATE-REFERENCE-03 — NUMBERS-ONLY — package `validate-genotype`
The version note of VERSION 10 names computations and columns only; the older notes are removed.

#### VALIDATE-REFERENCE-06 — LABEL-FREE — package `validate-genotype`
A listed name on several tokens adds all of them through the owner stage's rule, counted in `n_symbols_multi` (2.2);
no lowest-col choice.

#### VALIDATE-REFERENCE-08 — OPTION-OFF — package `validate-genotype`
`control_sets.json` (sets, opposite pairs, line controls) is read only with `--with-suite-lists`, through xref's
files; every row from it carries `suite_list:control_sets` (2.2, 2.7, 2.13).

#### VALIDATE-REFERENCE-09 — DELETE — package `validate-genotype`
`short_name` is gone; lists are shown by source, `list_id` and `list_name` as recorded (2.4), shortened in the report
only by NAME_CHARS with the full text in `sets.parquet`.

#### VALIDATE-REFERENCE-10 — UNCAP — package `validate-genotype`
Every list is scored whatever its size; `n_in_space` is written; no synthetic set is added (2.2-2.4).

#### VALIDATE-REFERENCE-11 — UNCAP — package `validate-genotype`
HGNC gene groups and every other source of `gene_set_index.parquet` are scored and tested (2.2, 2.8).

#### VALIDATE-REFERENCE-12 — LABEL-FREE — package `validate-genotype`
`vlist` order is (source code, list id, members_digest); report tables order by auroc_cos then members_digest; ties
marked (`rank_tie_group`, `rank_tie_size`; 2.1, 2.4).

#### VALIDATE-REFERENCE-13 — FIX — package `validate-genotype`
Tokens without a finite vector are left out of every cosine and counted in `n_no_vector` (2.2).

#### VALIDATE-REFERENCE-14 — LABEL-FREE — package `validate-genotype`
Background pairs are positions in V in col (gene_key) order with `label_free_seed("validate.random_pairs", n_v)`
(2.3).

#### VALIDATE-REFERENCE-15 — LABEL-FREE — package `validate-genotype`
Random sets are drawn over V in col order with `label_free_seed("validate.null", n_v, n)`; `NULL_POOL` is gone (2.3).

#### VALIDATE-REFERENCE-16 — KEEP — package `validate-genotype`
Seeds stay functions of literal purposes and sizes, now through `keys.label_free_seed` (2.3).

#### VALIDATE-REFERENCE-17 — KEEP — package `validate-genotype`
Ties count 1/2 in `auroc` and in the line-control statistic (2.3, 2.13); stated in the FileSpec definitions.

#### VALIDATE-REFERENCE-18 — UNCAP — package `validate-genotype`
The random-set p is computed for every list, once per distinct size (2.3); memory of the largest block in 4.1.

#### VALIDATE-REFERENCE-19 — LABEL-FREE — package `validate-genotype`
`top_module` ties go to the smallest module number and `top_module_n_tied` is written (2.4).

#### VALIDATE-REFERENCE-21 — UNCAP — package `validate-genotype`
`set_dd_mean_z` and its twins hold every list x drug-dose (2.5); `dd_up` / `dd_down` state "5 of N" through
`n_dd_finite`.

#### VALIDATE-REFERENCE-22 — UNCAP — package `validate-genotype`
The first SET_TOP_DD by value with `n_tied_beyond`; the whole order is in the set_dd arrays (2.4).

#### VALIDATE-REFERENCE-23 — FLAG — package `validate-genotype`
The dd-level flag ids of record are copied into `dd_up_flags` / `dd_down_flags`; no alert is computed (2.4).

#### VALIDATE-REFERENCE-24 — NUMBERS-ONLY — package `validate-genotype`
Drug-dose key, mean z, unscaled mean, cell-cycle share and flag ids are separate columns (2.4); no glued text.

#### VALIDATE-REFERENCE-25 — FLAG — package `validate-genotype`
The cell-cycle share is computed for every list and drug-dose (2.5); the clearance rule is the registry flag
`vlist_dd_cc_share_rule` (V4, section 6).

#### VALIDATE-REFERENCE-26 — TWIN — package `validate-genotype`
`set_dd_mean_z_unscaled` beside `set_dd_mean_z`; `dd_*_mean_z_unscaled` in sets.parquet (2.4, 2.5).

#### VALIDATE-REFERENCE-27 — TWIN — package `validate-genotype`
`set_dd_cc_share` on DD_lfc and `set_dd_cc_share_w0` on DD_lfc_W0 (2.5); the W0 prediction `xref/effects/cc_pred_W0.npy` is written
by xref (50 4.3; request `validate-genotype--1` applied as spec input).

#### VALIDATE-REFERENCE-28 — OPTION-OFF — package `validate-genotype`
The translation class is an xref suite flag that exists only with the option; it appears as an id in `dd_up_flags`;
no list without those drug-doses is written (`best_dd_up_without_tl` deleted; 2.4).

#### VALIDATE-REFERENCE-29 — LABEL-FREE — package `validate-genotype`
Equal list means are ordered by dd and counted (`n_tied_beyond`; 2.4).

#### VALIDATE-REFERENCE-30 — FIX — package `validate-genotype`
set_dd sums in drug-dose row blocks sized by `common.chunk_size`, results independent of the block (2.5); memory and
disk in `validate.need` (4.1, 4.2).

#### VALIDATE-REFERENCE-31 — OPTION-OFF — package `validate-genotype`
Listed opposite pairs are read only with the option (`listed_pairs.parquet`, 2.7); every pair of lists is in
`set_pairs.parquet` by default (2.6).

#### VALIDATE-REFERENCE-32 — KEEP — package `validate-genotype`
Shared tokens are left out of both lists of a pair, and `n_shared` / `n_shared_dropped` are written (2.6, 2.7).

#### VALIDATE-REFERENCE-33 — FIX — package `validate-genotype`
`map_mixing` shares the k-th neighbour slot fractionally among tied distances and writes `n_tied_at_k` (2.7).

#### VALIDATE-REFERENCE-34 — DELETE — package `validate-genotype`
No reading column; `OPP_COS`, `TOGETHER`, `MIX_APART` are gone (1.4, 2.7).

#### VALIDATE-REFERENCE-35 — UNCAP — package `validate-genotype`
One row per listed pair; an absent list gives vlist -1 and NaN statistics (2.7).

#### VALIDATE-REFERENCE-36 — UNCAP — package `validate-genotype`
Every non-empty arm unit is tested, one-member arms included (2.8).

#### VALIDATE-REFERENCE-37 — UNCAP — package `validate-genotype`
Every (unit, list) with overlap >= 1 is a row; overlap-0 entries enter BH and are counted (2.8).

#### VALIDATE-REFERENCE-38 — SCHEMA — package `validate-genotype`
`log10_p` from `hypergeom.logsf`, `log10_q` by `common.bh_log10`; `expected` and `fold` float64 unrounded (2.8).

#### VALIDATE-REFERENCE-39 — LABEL-FREE — package `validate-genotype`
Ties by members_digest, marked (`tie_group`, `tie_size`); `overlap_cols` in graph member order (2.8).

#### VALIDATE-REFERENCE-40 — KEEP — package `validate-genotype`
The report shortens names longer than NAME_CHARS (`_clip`) and names the file holding the full text (2.15).

#### VALIDATE-REFERENCE-41 — DELETE — package `validate-genotype`
No label columns; `enrichment.parquet` and the best list per source as xref numbers stay (2.8, 2.10).

#### VALIDATE-REFERENCE-42 — DELETE — package `validate-genotype`
`CURATED_FIRST` is gone with the label.

#### VALIDATE-REFERENCE-43 — DELETE — package `validate-genotype`
The chosen-set precedence is gone; the best list per source is chosen by log10_p with ties by digest and vlist, and
`best_*_n_tied` is written (2.10).

#### VALIDATE-REFERENCE-45 — FLAG — package `validate-genotype`
Read-sharing members and groups are counts in modules.csv; flag V1 `module_read_sharing_share_ge` (section 6); no
text.

#### VALIDATE-REFERENCE-46 — LABEL-FREE — package `validate-genotype`
Read-sharing groups are ordered by size desc, then smallest member col (gene_key order) (2.10).

#### VALIDATE-REFERENCE-47 — UNCAP — package `validate-genotype`
`top_plus` / `top_minus` hold the first MOD_TOP_GENES by member order with `n_plus` / `n_minus` as N and
`n_tied_beyond`; marks become `top_*_n_flagged` (2.10).

#### VALIDATE-REFERENCE-48 — LABEL-FREE — package `validate-genotype`
Equal abs axis_proj are ordered by col (graph `member_order`) and counted in `top_*_n_tied_beyond` (2.10).

#### VALIDATE-REFERENCE-49 — NUMBERS-ONLY — package `validate-genotype`
`module_classes.parquet`: counts, z and Mann-Whitney numbers per module and class (2.12); no driving class, no
"raised by".

#### VALIDATE-REFERENCE-50 — LABEL-FREE — package `validate-genotype`
Classes are keyed by `vclass` (source text order); every class is listed; report ties by vclass (2.12, 2.15).

#### VALIDATE-REFERENCE-51 — UNCAP — package `validate-genotype`
Every class with at least one drug-dose has a row per module; no top-10 / z / compound / 25 % pass (2.12).

#### VALIDATE-REFERENCE-52 — OPTION-OFF — package `validate-genotype`
`drug_classes.json` classes (source `suite_list:drug_classes`) only with the option (2.12).

#### VALIDATE-REFERENCE-53 — UNCAP — package `validate-genotype`
Only "" and NaN mean no class; "unclear", "unknown", "none" are class texts (2.12).

#### VALIDATE-REFERENCE-54 — DELETE — package `validate-genotype`
`class_plural` and `PLURAL_NOUNS` are gone; classes are shown by their recorded text.

#### VALIDATE-REFERENCE-56 — FLAG — package `validate-genotype`
`n_dd_flagged` (flag_tally) counts flagged drug-doses of a class; names carry no mark (2.12).

#### VALIDATE-REFERENCE-57 — FLAG — package `validate-genotype`
Lineage and chromosome Y are numbers in modules.csv and flags V2, V3 (section 6); the texts are deleted.

#### VALIDATE-REFERENCE-58 — UNCAP — package `validate-genotype`
`module_organs.parquet` holds every module x organ, k = 0 included, BH over all rows; the organ key is label-free
(2.10).

#### VALIDATE-REFERENCE-59 — DELETE — package `validate-genotype`
`module_labels.csv` is a header-only legacy unit until round 9 (2.18); label counts leave the stamp and metrics;
modules.csv holds numbers.

#### VALIDATE-REFERENCE-60 — DELETE — package `validate-genotype`
`RULE_CHANGE` text and constant are gone.

#### VALIDATE-REFERENCE-61 — XREF + NUMBERS-ONLY — package `validate-genotype`
No "novel" file, column or count: report section 6 lists relations pairs with xref listed-link counts from
`xref/crossref/gene_pairs.parquet` and counts pairs by number of listed links (2.14, 2.15); `novel_edges.csv` is a
header-only legacy unit.

#### VALIDATE-REFERENCE-62 — UNCAP — package `validate-genotype`
No pair is dropped; same-locus and read-through are xref columns and flags of `gene_pairs.parquet`, shown as ids in
the report's Flags column.

#### VALIDATE-REFERENCE-63 — FIX — package `validate-genotype`
Validate asserts that relations' pairs are unique with col_a < col_b and raises otherwise (2.15); relations writes
unique pairs.

#### VALIDATE-REFERENCE-64 — FLAG — package `validate-genotype`
No gene alert: gene-level flag ids of record appear in the report's Flags columns (sections 6, 7).

#### VALIDATE-REFERENCE-65 — NUMBERS-ONLY — package `validate-genotype`
`arm_gene_list_cos.parquet` gives mean and largest cosine with `in_list`; no membership claim (2.9).

#### VALIDATE-REFERENCE-66 — UNCAP — package `validate-genotype`
No q, size, annotated-count, cosine or per-gene cut; the report shows "k of N" (2.9, 2.15).

#### VALIDATE-REFERENCE-68 — LABEL-FREE — package `validate-genotype`
Rows ordered by (col, vlist); report ties by col then vlist (2.9, 2.15).

#### VALIDATE-REFERENCE-69 — NUMBERS-ONLY — package `validate-genotype`
Lineage numbers are columns (relations' and modules.csv's); no fixed-cut sentence (2.10, 2.15).

#### VALIDATE-REFERENCE-70 — FLAG — package `validate-genotype`
The check uses drug-dose vectors (no flag chooses a vector); flag counts are columns (2.12).

#### VALIDATE-REFERENCE-71 — UNCAP — package `validate-genotype`
One row per class and subset; NaN when not computable (2.12).

#### VALIDATE-REFERENCE-72 — KEEP — package `validate-genotype`
The `active` subset (n_sig_genes >= min_active) beside `all`; the parameter recorded (2.12).

#### VALIDATE-REFERENCE-73 — NUMBERS-ONLY — package `validate-genotype`
Report section 3 states the definition and the numbers (2.15).

#### VALIDATE-REFERENCE-74 — OPTION-OFF — package `validate-genotype`
Tahoe / ChEMBL class pairing exists only with the option (`suite_pair_vclass`, 2.12).

#### VALIDATE-REFERENCE-75 — LABEL-FREE — package `validate-genotype`
Rows keyed and ordered by (vclass, subset); report ties by vclass (2.12, 2.15).

#### VALIDATE-REFERENCE-76 — FLAG — package `validate-genotype`
Annotation-disagreement flags of record (xref, after TABLES-128) are counted by id (`flag_ids`, `flag_id_counts`); no
alert text (2.12).

#### VALIDATE-REFERENCE-77 — NUMBERS-ONLY — package `validate-genotype`
Section 4 prints the registry rule of each flag id and the numbers (2.15).

#### VALIDATE-REFERENCE-78 — DELETE — package `validate-genotype`
`NB_CAVEAT` text and constant are gone.

#### VALIDATE-REFERENCE-79 — FLAG — package `validate-genotype`
Rows ordered by (share desc, dd, dd_b); tiers are flag ids in a Flags column (2.15).

#### VALIDATE-REFERENCE-80 — SCHEMA — package `validate-genotype`
Tables' structured columns (`cheb_min`, `plate_at_min`, `n_touching_well_pairs`) are read; `_split_where` is gone
(2.15).

#### VALIDATE-REFERENCE-81 — OPTION-OFF — package `validate-genotype`
Line controls run only with `--with-suite-lists` (2.13).

#### VALIDATE-REFERENCE-82 — XREF — package `validate-genotype`
Line groups come from the genotype part's definitions (2.13, 3.4); "no record" is never "wild type".

#### VALIDATE-REFERENCE-84 — LABEL-FREE — package `validate-genotype`
Seed `label_free_seed("validate.line_control", n_group, n_other, dd)` (2.13).

#### VALIDATE-REFERENCE-85 — FIX — package `validate-genotype`
Exact enumeration when C(n, k) - 1 <= LINE_PERM, else Monte Carlo; `p_method`, `n_perm` written (2.13).

#### VALIDATE-REFERENCE-86 — TWIN — package `validate-genotype`
AUROC and p also on `sel_z_unscaled`; `auroc_response_uncorrected` (2.13).

#### VALIDATE-REFERENCE-87 — UNCAP — package `validate-genotype`
`top_lines` is "5 of n_group" with ties by line and `top_lines_n_tied_beyond` (2.13).

#### VALIDATE-REFERENCE-88 — FLAG — package `validate-genotype`
Flag ids copied as a list column, no prefix (2.13).

#### VALIDATE-REFERENCE-90 — OPTION-OFF — package `validate-genotype`
No regex on mechanism text in validate; the translation class is an xref suite flag only with the option (2.4).

#### VALIDATE-REFERENCE-91 — NUMBERS-ONLY — package `validate-genotype`
Section 1 states the definition; suite lists are a separate table under the source `suite_list:control_sets`
(compiled for this suite) (2.15).

#### VALIDATE-REFERENCE-92 — KEEP — package `validate-genotype`
Counts at AUROC_CUT and P_RANDOM_CUT stay, each metrics entry stating its cut (2.14).

#### VALIDATE-REFERENCE-93 — UNCAP — package `validate-genotype`
"12 of N" with the file of all N named (2.15).

#### VALIDATE-REFERENCE-94 — NUMBERS-ONLY — package `validate-genotype`
Section 2 gives statistic definitions and numbers (2.15).

#### VALIDATE-REFERENCE-95 — UNCAP — package `validate-genotype`
One table by value (abs_cos desc), "25 of N", Flags and Xref columns (2.15 section 6).

#### VALIDATE-REFERENCE-96 — UNCAP — package `validate-genotype`
"25 of N" by value, Flags column (2.15 section 7).

#### VALIDATE-REFERENCE-97 — KEEP — package `validate-genotype`
"20 of N" modules by size stays (2.15 section 5).

#### VALIDATE-REFERENCE-98 — DELETE — package `validate-genotype`
`DIR_KIND_WORDS`, `DIR_GRADES` and their texts are gone.

#### VALIDATE-REFERENCE-99 — DELETE — package `validate-genotype`
`_planted_direction` is gone; planted answers are checked by the tests from the truth file (8.1, 8.2); validate does
not read `--truth` (1.5).

#### VALIDATE-REFERENCE-100 — DELETE — package `validate-genotype`
Section 10 and the `direction` metrics are replaced by comparisons numbers (report section 9) and genotype numbers
(section 8); no `direction_view` import (2.14, 2.15).

#### VALIDATE-REFERENCE-101 — NUMBERS-ONLY — package `validate-genotype`
"Design facts" lists the counts and parameters of the run; no interpretive sentence (2.15).

#### VALIDATE-REFERENCE-102 — FIX — package `validate-genotype`
No hard-coded run result; every number of the report is computed in the run (2.15).

#### VALIDATE-REFERENCE-103 — NUMBERS-ONLY — package `validate-genotype`
`README.md` = `schema.readme("validate")`; `validate.README` (deprecated) returns it for the explorer (1.3, 2.16).

#### VALIDATE-REFERENCE-104 — FIX — package `validate-genotype`
No `warnings.filterwarnings`; each NaN-defined expression has its own `np.errstate` (2.1). Check
`no_global_warning_filter`.

#### VALIDATE-REFERENCE-107 — FIX — package `validate-genotype`
Missing inputs are recorded in `inputs_missing`; every other error is raised; no `except Exception: pass` (1.1, 3.1).

### 11.4 Items routed from the vault audit

#### VAULT-08 — OPTION-OFF — package `vault`
No module labels exist; suite lists appear in vault notes only when `validation/info.json` `with_suite_lists` is
true, marked `suite_list:control_sets` (spec input 9.3).

#### VAULT-47 — XREF — package `vault`
The line note links the line's rows of `xref/genotype/records.parquet`, `definitions.parquet` and `units.parquet` by
line key; no "natural knockout" group (spec input 9.3).

#### VAULT-91 — XREF — package `vault`
The TP53 column leaves the gene's lines table; the line note's xref block shows the line's records as recorded, or
"no record" (spec input 9.3).

#### VAULT-103 — XREF — package `vault`
Membership numbers come from `arm_gene_list_cos.parquet` (`mean_cos`, `max_cos`, `n_annotated`, `in_list`) in an xref
block; no "candidate new member" (spec input 9.3).

#### VAULT-115 — OPTION-OFF — package `vault`
Line controls and suite lists are read only when validate ran with `--with-suite-lists`; else the blocks are absent
(spec input 9.3).

#### VAULT-117 — XREF — package `vault`
Organ tables come from `validation/module_organs.parquet`, `xref/genotype/organ_groups.parquet` and
`organ_dd.parquet`, in xref blocks with every organ (spec input 9.3).

#### VAULT-121 — OPTION-OFF — package `vault`
The line-control block exists only with the option; rows are keyed by `dd` from `validation/line_controls.parquet`,
no text-prefix match (spec input 9.3).

#### VAULT-138 — XREF — package `vault`
Organ and records sit in the line note's xref block with source `cell_line_metadata`; the field names are the record
columns of 3.2 (spec input 9.3).

#### VAULT-139 — DELETE — package `vault`
The cause sentence goes; `n_genes_recorded` is a number in the xref block and `line_gene_records_ge` a flag id (G1;
spec input 9.3).

#### VAULT-152 — XREF — package `vault`
The module note's xref block lists `enrichment.parquet` rows of the module, the first 8 by log10_q with "8 of N"
(spec input 9.3).

#### VAULT-154 — XREF — package `vault`
The xref block lists `arm_gene_list_cos.parquet` rows with `in_list` False, first N by mean_cos with "k of N", ties
by col (spec input 9.3).

#### VAULT-155 — XREF — package `vault`
No label words: the best list per source with overlap, fold, q and source in the xref block; module flags by id
(V1-V3) with their numbers (spec input 9.3).

#### VAULT-156 — XREF — package `vault`
Modules are named `M<id>` in links, canvas titles and Home; list names only in xref fields (spec input 9.3).

#### VAULT-167 — OPTION-OFF — package `vault`
Home validation lines for suite lists only with the option; the other lines are numbers from `metrics.json` without
expectations or "novel" (spec input 9.3).

### 11.5 Items routed from the map audit

#### MAP-19 — XREF — package `map`
The module's name is `M<id>`; the best list per source of `modules.csv` is an xref field of the module panel (spec
input 9.3).

#### MAP-20 — OPTION-OFF — package `map`
A suite list appears only with `--with-suite-lists`, marked `suite_list:control_sets` (spec input 9.3).

#### MAP-22 — FLAG — package `map`
Module flags V1-V3 are shown as ids with their numbers through `flags.render`; no tag glued to a name (spec input
9.3).

#### MAP-112 — XREF + NUMBERS-ONLY — package `map`
Genotype is shown as recorded from `xref/genotype/records.parquet`, "no record" otherwise, under a cross-reference
mark (spec input 9.3).

### 11.6 Items routed from the lookups-explorer audit

#### LOOKUPS-EXPLORER-54 — XREF — package `lookups`
The line header prints organ, records and flag ids from `xref/genotype/`; no TP53 status word, no cause sentence
(spec input 9.3).

#### LOOKUPS-EXPLORER-106 — XREF — package `explorer-data`
Line pages join genotype rows by line key from `xref/genotype/`; no cell-name text match (spec input 9.3).

#### LOOKUPS-EXPLORER-121 — XREF — package `explorer-data`
`_drivers` text parsing is replaced by the structured record columns of `records.parquet` (spec input 9.3).

#### LOOKUPS-EXPLORER-129 — XREF — package `explorer-app`
TP53 is shown as its records or "no record" (spec input 9.3).

#### LOOKUPS-EXPLORER-172 — XREF — package `explorer-app`
The gene page's group contrasts come from the unit rows of `xref/genotype/response/` and `baseline/` (spec input
9.3); the page computes no group mean of its own.

#### LOOKUPS-EXPLORER-202 — XREF — package `explorer-app`
Line pages list records, definitions and units with their numbers; no "natural knockout" column; the Genetics tab
reads `xref/genotype/` (spec input 9.3).

### 11.7 Items routed from the review-data-docs audit

#### REVIEW-DATA-DOCS-58 — XREF — package `surfaces-base`
The numeric dossier moves to `tahoemap/surfaces.py` (70-surfaces 2); its TP53 / genotype / organ text leaves the
numeric rows and is shown as the cross-reference block X8 (and X9, COMPLETENESS-3) after the numbers, read from
`xref/genotype/` through `tahoemap/surface_parts/validate_genotype.py` (9.3; COMPLETENESS-9).

#### REVIEW-DATA-DOCS-77 — XREF — package `surfaces-base`
The numeric dossier moves to `tahoemap/surfaces.py` (70-surfaces 2); its TP53 / genotype / organ text leaves the
numeric rows and is shown as the cross-reference block X8 (and X9, COMPLETENESS-3) after the numbers, read from
`xref/genotype/` through `tahoemap/surface_parts/validate_genotype.py` (9.3; COMPLETENESS-9).

#### REVIEW-DATA-DOCS-115 — XREF — package `surfaces-base`
The numeric dossier moves to `tahoemap/surfaces.py` (70-surfaces 2); its TP53 / genotype / organ text leaves the
numeric rows and is shown as the cross-reference block X8 (and X9, COMPLETENESS-3) after the numbers, read from
`xref/genotype/` through `tahoemap/surface_parts/validate_genotype.py` (9.3; COMPLETENESS-9).

#### REVIEW-DATA-DOCS-119 — XREF — package `surfaces-base`
The numeric dossier moves to `tahoemap/surfaces.py` (70-surfaces 2); its TP53 / genotype / organ text leaves the
numeric rows and is shown as the cross-reference block X8 (and X9, COMPLETENESS-3) after the numbers, read from
`xref/genotype/` through `tahoemap/surface_parts/validate_genotype.py` (9.3; COMPLETENESS-9).

#### REVIEW-DATA-DOCS-120 — XREF — package `surfaces-base`
The numeric dossier moves to `tahoemap/surfaces.py` (70-surfaces 2); its TP53 / genotype / organ text leaves the
numeric rows and is shown as the cross-reference block X8 (and X9, COMPLETENESS-3) after the numbers, read from
`xref/genotype/` through `tahoemap/surface_parts/validate_genotype.py` (9.3; COMPLETENESS-9).

#### REVIEW-DATA-DOCS-137 — OPTION-OFF — package `validate-genotype`
`control_sets.json` is read only with `--with-suite-lists` (xref labels the file as a suite list, 50-xref 1.3);
validate reads it only through xref's files (2.2, 2.7, 2.13).

#### REVIEW-DATA-DOCS-138 — OPTION-OFF — package `validate-genotype`
Behind `--with-suite-lists`, through the xref layer only: validate's suite tables have `when = "with_suite_lists"`
(2.7, 2.13) and suite lists are source code 5 (2.2).

#### REVIEW-DATA-DOCS-139 — OPTION-OFF — package `validate-genotype`
No module label exists; suite lists only enter the best-list column `best_suite_*` with the option (2.10).

#### REVIEW-DATA-DOCS-140 — OPTION-OFF — package `validate-genotype`
The `expect` / `note` predictions of the file are never read (2.7, 2.13); the file itself is read only with the
option.

#### REVIEW-DATA-DOCS-141 — OPTION-OFF — package `validate-genotype`
The compiler's verification text (`_about`) is never read or printed; the file is read only with the option.

#### REVIEW-DATA-DOCS-142 — OPTION-OFF — package `validate-genotype`
The genotype x drug-name rule runs only with the option: lines from the genotype part's definitions, drugs from
xref's `drug_ranks` (2.13).

#### REVIEW-DATA-DOCS-143 — OPTION-OFF — package `validate-genotype`
As REVIEW-DATA-DOCS-142 (the second genotype x drug-name control): option only, lines from recorded definitions
(2.13).

#### REVIEW-DATA-DOCS-144 — OPTION-OFF — package `validate-genotype`
The symbol and class rule (`baseline_high` with a class) runs only with the option; the token by `symbol_tokens`, the
class from xref's suite classes (2.13).

#### REVIEW-DATA-DOCS-145 — OPTION-OFF — package `validate-genotype`
The line-name and target-text rule runs only with the option (`line_names` by the LabelRule `line_name_exact`, drugs
from xref) (2.13).

#### REVIEW-DATA-DOCS-146 — OPTION-OFF — package `validate-genotype`
The interpretive note is not read; the genotype rule (TP53 without a record) runs only with the option, wording "no
record" (2.13).

#### REVIEW-DATA-DOCS-188 — XREF — package `docs`
`docs/DESIGN.md` states that genotype lives in `xref/genotype/` and links `docs/validation.md` (request
`validate-genotype--3`).

#### REVIEW-DATA-DOCS-204 — FIX — package `docs`
The causal word and the compiled-list priority of module labels are replaced by the definition of the best list per
source and `M<id>` naming (request `validate-genotype--3`).

#### REVIEW-DATA-DOCS-207 — FIX — package `docs`
Expected outcomes are removed from the method text; the numbers' definitions remain (request `validate-genotype--3`).

#### REVIEW-DATA-DOCS-208 — FIX — package `docs`
The interpretive name of the set-membership gap becomes "arm tokens x lists: mean cosine to the list's tokens in the
arm" (request `validate-genotype--3`).

#### REVIEW-DATA-DOCS-211 — FIX — package `docs`
"Presumed" genotype text is replaced by "no record" (request `validate-genotype--3`).

#### REVIEW-DATA-DOCS-225 — XREF — package `validate-genotype`
`docs/direction.md` is deleted by comparisons; the genotype comparisons are described in `docs/validation.md` as the
separate xref table (section 7).

#### REVIEW-DATA-DOCS-226 — OPTION-OFF — package `validate-genotype`
The hotspot list is the suite constant `SUITE_HOTSPOTS`, used only with the option and described as such in
`docs/validation.md` (3.4, section 7).

#### REVIEW-DATA-DOCS-287 — XREF — package `docs`
`docs/method.md` names `xref/genotype/` as the place of genotype data (request `validate-genotype--3`).

#### REVIEW-DATA-DOCS-298 — OPTION-OFF — package `docs`
Compiled lists are described as suite lists read only with `--with-suite-lists`, not as validation (request
`validate-genotype--3`).

#### REVIEW-DATA-DOCS-299 — FIX — package `docs`
The causal word is replaced by the definition (request `validate-genotype--3`).

#### REVIEW-DATA-DOCS-313 — OPTION-OFF — package `docs`
The quick-start test example uses a class text of the Tahoe metadata, not a suite class (request
`validate-genotype--3`).

#### REVIEW-DATA-DOCS-333 — OPTION-OFF — package `space`
`docs/vector-space-and-nodal-map.md` names modules `M<id>`; compiled sets name nothing (request
`validate-genotype--4`).

#### REVIEW-DATA-DOCS-336 — OPTION-OFF — package `space`
The claim about compiled sets is replaced by a link to `docs/validation.md` (request `validate-genotype--4`).

#### REVIEW-DATA-DOCS-339 — XREF — package `space`
The class check is described in `docs/validation.md` as an xref table, linked from the space document (request
`validate-genotype--4`).

#### REVIEW-DATA-DOCS-354 — OPTION-OFF — package `docs`
README names the compiled lists as suite lists behind `--with-suite-lists` (request `validate-genotype--3`).

#### REVIEW-DATA-DOCS-362 — FIX — package `docs`
README's presumed genotype becomes "no record" (request `validate-genotype--3`).

#### REVIEW-DATA-DOCS-367 — OPTION-OFF — package `docs`
README's test description names suite lists and classes only for runs with the option (request
`validate-genotype--3`).

### 11.8 Items routed from the tests audit

#### TESTS-53 — NUMBERS-ONLY — package `validate-genotype`
Retired (8.5) with replacement `test_validate_rules::report_neighbour_section`: rows ordered by value with flag-id
columns and counts by id.

#### TESTS-58 — OPTION-OFF — package `validate-genotype`
Retired (8.5) with replacement `test_validate_rules::suite_flags_in_lists`: with the option the suite translation
flag id appears in `dd_up_flags`; no second list (VALIDATE-REFERENCE-28 governs).

#### TESTS-62 — XREF — package `validate-genotype`
Retired (8.5) with replacement `test_xref_genotype::lines_no_record`: genotype lives in `xref/genotype/`.

#### TESTS-75 — OPTION-OFF — package `validate-genotype`
Label checks are retired (8.5); suite-dependent checks run only with the option (`planted_lists` reads suite lists
only when the run had it).

#### TESTS-76 — NUMBERS-ONLY — package `validate-genotype`
Retired (8.5); `modules_no_labels` and `planted_classes` check numbers (overlap, fold, q, class z) instead of "raised
by" / "lowered by".

#### TESTS-77 — NUMBERS-ONLY — package `validate-genotype`
Retired (8.5); `lineage_numbers` checks `median_lines_not_low`, `n_core_lines` and flag V2 from the values.

#### TESTS-78 — KEEP — package `validate-genotype`
`report_order` keeps section 3 (drug annotations) in its place (8.1, 2.15).

#### TESTS-79 — OPTION-OFF — package `validate-genotype`
Retired (8.5); `planted_genotype` checks the genotype units on the fixture; suite line controls are checked only in
runs with the option.

#### TESTS-81 — NUMBERS-ONLY — package `validate-genotype`
Retired (8.5); `metrics_cuts` checks the counts and their stated cuts; no "novel" file.

#### TESTS-93 — XREF — package `validate-genotype`
The TP53 status test moves to `test_xref_genotype::lines_no_record` (records, "no record").

#### TESTS-103 — OPTION-OFF — package `validate-genotype`
No label exists; `list_collection` checks that suite lists are present only with the option.

#### TESTS-104 — NUMBERS-ONLY — package `validate-genotype`
`enrichment_rows` and `modules_no_labels` check every list with overlap, fold and q; no grade words.

#### TESTS-105 — OPTION-OFF — package `validate-genotype`
`module_classes_every_class` checks Tahoe and ChEMBL class texts as recorded; suite classes only with the option.

#### TESTS-106 — NUMBERS-ONLY — package `validate-genotype`
`lineage_numbers` checks line counts as numbers; organs in `module_organs.parquet`.

#### TESTS-107 — UNCAP — package `validate-genotype`
`module_classes_every_class` checks that a class leading every module is written for every module.

#### TESTS-108 — KEEP — package `validate-genotype`
LINE_PERM stays 2,000; `line_auroc_exact` checks it; the seed is `label_free_seed` of sizes and dd (A6).

#### TESTS-109 — FIX — package `validate-genotype`
`_split_where` is gone; `report_neighbour_section` reads tables' structured well columns.

#### TESTS-115 — OPTION-OFF — package `validate-genotype`
Retired (8.5); `class_plural` is gone; class texts as recorded (`module_classes_every_class`).

#### TESTS-120 — NUMBERS-ONLY — package `validate-genotype`
Retired (8.5); `report_marks` checks that no "raised by" / "lowered by" text exists.

#### TESTS-127 — XREF — package `validate-genotype`
Allele parsing moves to `test_xref_genotype::definitions_all_values` (codon rule); `test_direction.py` is deleted by
comparisons.

#### TESTS-137 — XREF — package `vault`
The TP53 wording checks of `test_surfaces` are replaced by checks reading `xref/genotype/` in the converting surface
packages (vault round 6, map and lookups round 7; 8.5, spec input 9.3).

#### TESTS-163 — XREF — package `validate-genotype`
Retired (8.5) with replacement `test_xref_genotype::records_verbatim` (structured record columns); explorer-data
reads them (9.3).

#### TESTS-195 — XREF — package `explorer-app`
The heatmap group contrast reads the unit rows of `xref/genotype/`; explorer-app retires the block with its
replacement (8.5, 9.3).

### 11.9 New items

#### VALIDATE-GENOTYPE-N01 — SCHEMA — package `validate-genotype`
Header-only legacy units: the e1e107c validation files whose meaning is gone (labels, novel tables, label-driven
controls) are written with their header and zero rows, `legacy:` definitions naming their readers, until
`validate-genotype--final` (2.18, CV3).

#### VALIDATE-GENOTYPE-N02 — FIX — package `validate-genotype`
`--truth` is redeclared by the part with `result = ()`: validate reads no truth file; planted answers are test checks
(1.5).

#### VALIDATE-GENOTYPE-N03 — FIX — package `validate-genotype`
Module lineage numbers come from comparisons `gene_line/side` (a statistic), not from tables' `n_lines_expressing` (a
flag tally) (2.10).

#### VALIDATE-GENOTYPE-N04 — LABEL-FREE — package `validate-genotype`
Entity `vlist` with `members_digest`: lists are keyed by source code, list id and membership digest, never by display
order (2.1).

#### VALIDATE-GENOTYPE-N05 — UNCAP — package `validate-genotype`
`unit_list_tests.parquet`: every genotype unit (pseudo units included) against every list, two BH families (2.11).

#### VALIDATE-GENOTYPE-N06 — FIX — package `validate-genotype`
Genotype tests over every gene and drug-dose: disk 4.3 GB and memory 0.85 GB at real size in `need_part`, time
measured per unit and extrapolated by test_scale (4.3, request `validate-genotype--5`).

#### VALIDATE-GENOTYPE-N07 — FIX — package `validate-genotype`
Metadata status (`read`, `not_found`, `unreadable`) recorded; the part writes zero-row outputs instead of a text
fallback (3.1).

#### VALIDATE-GENOTYPE-N08 — SCHEMA — package `validate-genotype`
Comparison rules for validate's xref units in variants R, N and K (CV1, CV4, CV5): without them a correct run would
report DIFF on list matches that legitimately depend on relabelled symbols.

#### VALIDATE-GENOTYPE-N09 — FIX — package `validate-genotype`
The report links files by OUT-relative path, never by `site_url` or an absolute path (2.15, section 5).

#### VALIDATE-GENOTYPE-N10 — LABEL-FREE — package `validate-genotype`
Validate defines no symbol match: lists arrive matched by the owner stage's listed rule (reference `symbol_tokens`,
xref `symbol_match_published_list`) through `xref_registry.read` (2.2).

#### VALIDATE-GENOTYPE-N11 — FLAG — package `validate-genotype`
Organ x drug-dose tests on `sel_z` (`organ_dd.parquet`) replace organ counts among the lines a flag marks selective
(3.7, A3).

