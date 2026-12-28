# 40 - Package `comparisons` (round 5)

Binding inputs: `plan/brief.md` (A1-A6, D1-D5, section 4 lessons), `plan/spec/01-contract.md` (version 2.0.0; nothing
here contradicts it; the changes this package needs are listed in section 10 and returned as contract_changes),
`plan/spec/audit/direction.md` (inventories AN-01..AN-48, items DIRECTION-01..138), the routed items of the core,
vault, lookups-explorer, review-data-docs and tests audits, `plan/spec/10-core.md` (core outputs) and
`plan/spec/20-tables.md` (tables outputs). Code replaced: `tahoemap/direction.py` (VERSION 6, 5,545 lines) and, for its
readers, `tahoemap/direction_view.py` (1,211 lines), both at e1e107c.

## 0. Summary

The comparisons stage replaces the direction stage (brief 3.5). It compares groups of cell lines and correlates
per-line quantities, and writes every test it computes as numbers. After this package:
- a new numeric stage `comparisons` (folder `comparisons/`, `common.STAGES[7]`) reads only `atlas/`, `atlas/effects/`,
  `tensor/`, `tables/` and `relations/` (contract 2.3); it imports `common`, `keys`, `schema` and `flags` only (no
  `mechanisms`, `reference`, `xref`, `tlib`, `tables`, `tensor` import; DIRECTION-03); it reads no Tahoe source file,
  no cell-line metadata column, no organ, no genotype record, no drug annotation and no file of `tahoemap/data/`
  (A2; DIRECTION-14, -21, -22, -43);
- the comparisons it computes are: (1) low-count line sets: for each gene, the lines where its counts are low against
  the lines where they are not, tested on the per-line drug responses (`response`) and baseline levels (`baseline`) of
  the gene's relations partners and of its own genes, and on the cell numbers (`cells`) and per-line response counts
  (`selectivity`) of every drug-dose; (2) random line sets of the same sizes, tested on everything, as the negative
  control; (3) null controls: random non-partner genes tested on real sets; (4) level pairs: the correlation, over
  lines, of one gene's covariate-adjusted baseline level with another gene's covariate-adjusted drug response, for
  every relations pair in both orientations; (5) level and cells: the same correlation of every gene's level with
  every drug-dose's cell numbers;
- every test computed is written (A4): no q cut, no minimum side size, no 'variable drug-dose' or 'selective drug-dose'
  pre-selection, no withheld kind; a statistic that is not defined (fewer than 2 lines on a side, dof < 1) is NaN;
- there are no arrows, signs used as verdicts, grades, readings, reason tiers, alerts or notes (A5, D2); a contrast
  keeps its arithmetic sign (other lines minus low-count lines) with its definition;
- every correction keeps its twin (D1): clipped per-line z (unclipped twin), the global-sensitivity correction of
  responses (uncorrected twin test), the inflation factor (unscaled T and p), the pooled-null tail (empirical p), the
  per-target guard (pooled and own p), the level calibration (uncalibrated p), the covariate adjustment (unadjusted
  r), DD_A (DD_A_uncorrected twin test), rel_log2 (rel_log2_unscaled twin test);
- flags are registry entries (section 5) computed after the numbers; no number, row or order reads a flag (A3);
- every order and tie-break uses `keys.py` keys; every seed is `keys.label_free_seed` of sizes and keys, or a constant
  (A6); no number depends on a label (A1);
- genotype groups, organ strata and enrichment, drug-target classes, coordinates and published or compiled control
  lists are not in this stage: they are xref parts (genotype: validate-genotype, round 6; crossref and suite lists:
  xref, round 5), which call the public test function of section 1.2 on the comparisons arrays;
- `tahoemap/comparisons_view.py` (new) reads the outputs for the surfaces (numbers only, every row, "k of N");
  `tahoemap/direction.py` and `tahoemap/direction_view.py` stay unchanged and importable (owned and deleted by
  explorer-export in round 8); once `comparisons.py` exists the legacy `direction` stage no longer runs
  (`common.active_stages()`), so on a fresh run `direction_view.load(out)` returns None and the unconverted surfaces
  print no direction rows.

Owned files (contract 7.3):
- new: `tahoemap/comparisons.py`, `tahoemap/comparisons_view.py`, `tahoemap/schema_parts/comparisons.py`,
  `tahoemap/data/flags/comparisons.json`, `docs/flags/comparisons.md`, `docs/comparisons.md`,
  `tests/test_comparisons.py`, `tests/fixtures/comparisons_seed0.tsv`, `tests/retire/comparisons.txt`,
  `tests/synth_plants/comparisons.py`, `plan/notes/comparisons.md`, `plan/deliveries/comparisons.md`,
  `plan/requests/comparisons--1.md` .. `--4.md` (section 9.3);
- deleted: `tests/test_direction.py`, `tests/fixtures/direction_v2_seed0.tsv`, `tests/fixtures/direction_v5_seed0.tsv`,
  `tests/fixtures/direction_v6_seed0.tsv`, `docs/direction.md`.

Stage version: `comparisons.VERSION = 1` (a new stage, contract 2.4). `comparisons.CONTRACT = "2.0.0"`.
`comparisons_view.CONTRACT = "2.0.0"` (non-numeric module, `xref_registry.NON_NUMERIC`).

---------------------------------------------------------------------------------------------------------------------

## 1. Inputs and the stage plan

### 1.1 Inputs

Every input is named once, in the module dict `comparisons.INPUTS` (key -> OUT-relative path), so a name chosen by
core's, tables' or space's spec is one edit. Large arrays are read by row blocks with plain file reads (section 2.1,
I/O); small arrays with `np.load(mmap_mode="r")`, the slice copied and `common.close_memmap` called at once. A missing
or unreadable required input stops the stage with a message naming the file and the stage that writes it
(DIRECTION-13, -18, -23, -24); no input has a fallback computation. What was read is recorded in
`info.json["inputs_used"]` (path, shape or rows, the writing stage's version from its stamp).

| Key | Path (others' names may differ; see 9.1) | Shape / columns | Required |
|---|---|---|---|
| keys | `atlas/effects/keys/{genes,lines,dds,drugs}.parquet` | contract 3.3.7 (`col`, `line`, `dd`, `drug_rank`, `half`, tie columns) | yes |
| z | `atlas/effects/DD_z.npy` | D x G float32 | yes |
| call | `atlas/effects/DD_call.npy` | D x G int8 (core's call: q < Q_CUT and abs(lfc) >= LFC_MIN, signed) | yes |
| line_cpm | `atlas/effects/line_cpm.npy` | L x G float32 | yes |
| gene table | `atlas/effects/genes.parquet` columns `col`, `pooled_cpm`, `median_line_cpm` | G rows | yes |
| cells | `atlas/effects/DD_A.npy`, `atlas/effects/DD_A_uncorrected.npy`, `atlas/effects/DD_Az.npy` | D x L float32 | yes |
| DDL_z | `tensor/DDL_z.npy` | G x D x L float32 or float16 (`--tensor-dtype`) | yes |
| sel | `tables/drug_line_response.parquet` columns `dd`, `line`, `rel_log2`, `rel_log2_unscaled`, `sel_z` | D*L rows | yes |
| relations | `relations/gene_relations.parquet` columns `col_a`, `col_b` | pairs of gene keys | yes |
| flags (flag functions only) | dd-level flags of core and tables (every registry entry with `level == ["dd"]` and stage effects, tensor or tables), the line-level flags of core (`line_cells_lt_frac_median_line`, `line_cells_lt_min_line_cells`), tables' `dl_sel_z_ge_and_n_genes_ge` (dd, line); read with `flags.read_mask` | registry levels | yes for the flag functions; no number reads them |

Not read any more (e1e107c inputs of direction): `tensor/line_measured.npy`, `atlas/effects/expr_mask.npy`,
`DD_qup` / `DD_qdn` (the call of core replaces the q-and-lfc rule), `DDL_lfc` (no per-line lfc output), lines.csv
`Organ`, `in_growth_analysis`, `drivers`, the cell-line metadata, `reference/annotations.parquet`,
`reference/gene_coords.parquet`, the drug classes, ChEMBL mechanisms, drugdose.csv `targets` and `flags`,
`tables/info.json` line cut (DIRECTION-24: selectivity comes from the tables file only).

### 1.2 Stage interface and public functions

```python
CONTRACT = "2.0.0"
VERSION = 1
INPUTS: dict[str, str]
def run_stage(out: str, opts: argparse.Namespace) -> dict      # returns the stamp "info" (dims, rows, minutes)
def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need
def test_groups(out: str, groups: list[tuple[np.ndarray, np.ndarray]], kinds: tuple[str, ...],
                targets: dict[str, np.ndarray] | None = None, strata: np.ndarray | None = None,
                seed_parts: tuple[int, ...] = (), perms: int = PERMS) -> dict[str, pd.DataFrame]
```
- `run_stage` reads `opts.memory_gb` (I/O block sizes through `common.chunk_size`) and `opts.response_drugdoses`
  (section 1.4); no other option changes a comparisons value. It takes no data folder argument (CORE-125,
  DIRECTION-111): `cli.run_stage` calls it like every converted stage.
- `test_groups` runs the set test of section 2.6 on the finished comparisons arrays for line groups given by a caller
  (each group: low-side line keys, other-side line keys) and returns one DataFrame per kind with the columns of 2.7-2.9
  (`group` = position in `groups` instead of `cset`). It is the one implementation of the test; the genotype xref part
  (validate-genotype) calls it for genotype groups (DIRECTION-43) and, with `strata` (one stratum code per line, codes
  ordered by the smallest line key of each stratum), for organ-stratified variants (DIRECTION-39). Its seeds are
  `label_free_seed("comparisons.test_groups", *seed_parts, n_low, n_other)`. `run_stage` never passes `strata`.
- Numeric warnings: no global `np.errstate`; the expressions where NaN is the defined result are wrapped one by one;
  `info.json["nan_counts"]` counts NaN per written float unit.
- `THREADS = 4` workers compute fixed compute units (gene blocks of `RESP_BLOCK` genes, one line set, blocks of
  `LEVEL_PAIR_BLOCK` pairs, blocks of `LEVEL_GENE_BLOCK` genes); each unit has its own seed; results are written in
  key order by one writer, so nothing depends on thread timing (DIRECTION-114 KEEP).

### 1.3 Phases

All phases run in one process in this order; each frees its arrays before the next (`del`, `common.close_memmap`).

| Phase | Reads | Writes | Compute unit (fixed) / I/O blocks |
|---|---|---|---|
| A selection | keys, z, call (dd rows and gene column blocks) | `slots/selected_*.npy`; reference member lists (memory) | per gene / per dd; I/O blocks `chunk_size(memory_gb, D*12, G)` |
| B stream | DDL_z (gene row blocks), line_cpm, gene table | `slots/resp_z*.npy`, `slots/n_clipped.npy`; reference values `refv` (memory) | per gene; I/O blocks `chunk_size(memory_gb, D*L*8, G)` |
| C correction | relations (partner matrix), refv, `slots/resp_z*.npy`, keys (`half`, `drug_rank`) | `slots/adj_*.npy`, `slots/resp_s.npy`, `slots/resp_adj*.npy`, `gene_line/resp_*.npy`, `lines.parquet` (line-wide columns) | per dd (reference), per gene (correction) |
| D sets | line_cpm, gene table, relations | `line_sets.parquet` (set columns), `set_overlaps.parquet` | whole (L x G masks); overlaps per block of `SET_BLOCK` sets |
| E set tests | `slots/resp_adj.npy`, `slots/resp_z.npy`, `gene_line/*`, cells, sel | column temporaries of `set_tests_response` / `set_tests_baseline`; `set_tests_cells/*.npy`, `set_tests_selectivity/*.npy` (p columns) | one line set; targets in blocks of `RESP_BLOCK` |
| F families | the column temporaries and p arrays of E | log10_q columns; the parquet files from the temporaries (PartWriter); `controls.json`; per-set family columns of `line_sets.parquet` | blocked BH (2.1) |
| G level | `gene_line/*`, relations, cells | `level_covariates.npy`, `gene_line/level_*.npy`, `level_pairs.parquet` (via column temporaries), `level_dd/*.npy` | `LEVEL_PAIR_BLOCK` pairs; `LEVEL_GENE_BLOCK` genes |
| H tables | everything above | `genes.parquet`, `drugdoses.parquet`, `lines.parquet` (remaining columns) | whole (small) |
| I flags | finished numbers, upstream flags | `comparisons/flags/*` and the flag-role columns (written into the H files before they are written) | per file block |
| J text | everything above | `info.json`, `README.md` | - |

Phase I runs before H writes its files (H's tables carry flag tallies), but after every number is final; the
parquet files of F and G carry no flag-role column (their flags are dense masks at their row axes, 2.16), so nothing
is written twice.

### 1.4 Parameters, thresholds and the option

Numeric parameters (module constants of `tahoemap/comparisons.py`, registered as `Param` in
`tahoemap/schema_parts/comparisons.py`, written to `info.json["parameters"]`; they define statistics, never flags):

| Name | Value | Unit | Definition |
|---|---|---|---|
| `K_DD` | 10 | drug-doses | default of `--response-drugdoses`: drug-doses selected per gene for its responses |
| `Z_CLIP` | 10.0 | z | per-line z clipped at +-this in `resp_z` (unclipped twin kept) |
| `Z_SIG` | 3.0 | z | reference candidates: DD_call != 0 or abs(DD_z) >= Z_SIG |
| `REF_MAX` | 500 | genes | reference members per drug-dose: the first REF_MAX candidates by abs(DD_z) desc, col asc |
| `REF_MIN_GENES` | 50 | genes | a reference value needs this many members with a value in the line (after the gene and its partners are left out) |
| `REF_MEAN_MIN` | 0.5 | z | a drug-dose's own reference is used when its mean over lines is >= this; also the line-wide row rule |
| `REF_OWN_SHARE` | 0.5 | share | a drug-dose's own reference is used when finite in more than this share of lines |
| `REF_LINE_GENES` | 10 | genes | line-wide responsiveness: drug-doses with >= this many reference members enter |
| `REF_LINE_FINITE_SHARE` | 0.5 | share | line-wide row mean taken when the row is finite in more than this share of lines |
| `REF_LINE_DD` | 20 | drug-doses | line-wide responsiveness used only with >= this many qualifying drug-doses |
| `REF_LINE_DRUGS` | 20 | drugs | ... from >= this many distinct drugs (`drug_rank`; DIRECTION-12) |
| `REF_LINE_R` | 0.5 | r | ... and split-half r over the two compound halves >= this ... |
| `REF_LINE_SD` | 0.1 | ratio | ... or its SD over lines < this |
| `LOW_FRAC` | 0.25 | fraction | low-count line of a gene: line_cpm < LOW_FRAC x pooled_cpm (the e1e107c AMB_FRAC) |
| `OTHER_MEDIAN_FRAC` | 0.25 | fraction | other line of a gene: not low and line_cpm >= OTHER_MEDIAN_FRAC x median_line_cpm |
| `VAR_FLOOR` | 0.1 | share | contrast: pooled within-side variance >= VAR_FLOOR x the row's variance over its used lines |
| `PERMS` | 200 | arrangements | label arrangements per line set when the set has more than PERMS + 1 arrangements |
| `REDRAW_MAX` | 20 | rounds | random arrangements equal to the observed one are redrawn up to this many rounds |
| `NULL_MAX` | 2,000,000 | values | pooled-null values kept per (set, kind) (subsample) |
| `TAIL_N` | 250 | values | pooled null: generalized-Pareto tail fitted to the TAIL_N largest values ... |
| `TAIL_MIN_COUNT` | 10 | values | ... used where fewer than this many null values reach the statistic |
| `TAIL_MIN_EXCESSES` | 50 | values | ... fitted only with this many positive excesses (else no tail) |
| `TAIL_SHAPE_MAX` | 1.0 | shape | fitted shape capped at this; a negative or failed fit gives the exponential tail (shape 0, scale = mean excess) |
| `OWN_ALPHA` | 0.01 | probability | guard: binomial P(X >= k) of the own exceedances under the pooled p below this |
| `DISTINCT_MIN` | 0.5 | share | guard: own permutation values with fewer than this share of distinct values |
| `FEW_ARRANGEMENTS` | 1000 | arrangements | guard: fewer arrangements over the target's used lines than this |
| `ARR_CAP` | 1e12 | arrangements | arrangement counts capped at this |
| `GC_MIN` | 200 | tests | inflation factor needs this many finite T and null values (else 1) |
| `GC_SUBSAMPLE` | 200,000 | values | null values subsampled for the inflation factor ... |
| `GC_SEED` | 17 | seed | ... with `np.random.default_rng(GC_SEED)` (a constant; DIRECTION-62 KEEP) |
| `JACCARD_CO` | 0.5 | Jaccard | two low-count sets overlap when the Jaccard index of their low sides is >= this |
| `N_RANDOM` | 60 | sets | random line sets |
| `RANDOM_DRAWS` | 200 | draws | candidate draws per random set |
| `RANDOM_PHI_MAX` | 0.5 | abs(phi) | a random set is accepted when abs(phi) to every reference low-count set is below this |
| `RANDOM_REF_SIDE` | 5 | lines | reference low-count sets for that rule: n_low >= this and n_other >= this |
| `NULL_CONTROL_SETS` | 200 | sets | control sets drawn evenly over the overlap bins |
| `NULL_CONTROL_GENES` | 300 | genes | control targets per control set |
| `NULL_BINS` | (10, 50, 200, 600) | sets | overlap bins of n_overlap_sets: <= 10, 11-50, 51-200, 201-600, > 600 |
| `CARRY_Z2` | 1.0 | z^2 | a slot carries the response contrast when its z^2 in the direction of the signed sum is >= this |
| `LEVEL_PCS` | 3 | components | principal components of the baseline levels used as covariates |
| `LEVEL_PC_MIN_GENES` | 10 | genes | PCs from the genes not low in any line when at least this many, else from every gene |
| `CAL_DOF_MIN` | 3 | dof | calibration samples pairs (and genes) with dof >= this |
| `LEVEL_NULL_PAIRS` | 2000 | pairs | level-pair calibration: pairs sampled ... |
| `LEVEL_NULL_PERMS` | 100 | permutations | ... and Freedman-Lane permutations per sampled pair |
| `LEVEL_DD_NULL_GENES` | 400 | genes | level-cells calibration: genes sampled ... |
| `LEVEL_DD_NULL_DD` | 50 | drug-doses | ... drug-doses sampled ... |
| `LEVEL_DD_NULL_PERMS` | 50 | permutations | ... permutations per gene |
| `LEVEL_CAL_MIN` | 1000 | values | calibration factor computed only from this many null values (else 1) |
| `LEVEL_CAL_PCT` | 99 | percentile | calibration factor = this percentile of null normal scores / norm.isf((1 - LEVEL_CAL_PCT/100)/2) |
| `R_CLIP` | 0.999999 | r | r clipped at +-this before t = r sqrt(dof / (1 - r^2)) |
| `LEVEL_DIR_BOOT` | 1000 | resamples | p_r_diff: bootstrap resamples of lines for kappa |
| `LEVEL_DIR_DRAWS` | 2000 | draws | p_r_diff: draws per grid value |
| `LEVEL_DIR_GRID` | linspace(0, 0.95, 20) | abs(rho) | p_r_diff: common strengths evaluated |
| `RESP_BLOCK` | 256 | targets | targets per compute block of a set test |
| `SET_BLOCK` | 2000 | sets | sets per block of the overlap products |
| `LEVEL_PAIR_BLOCK` | 50,000 | pairs | directed pairs per compute block |
| `LEVEL_GENE_BLOCK` | 256 | genes | genes per compute block of level_dd |
| `ROW_GROUP_GENES` | 256 | genes | genes per row group of `level_pairs.parquet` |
| `ROW_GROUP_ROWS` | 250,000 | rows | most rows per row group of the set-test tables (whole sets per row group; 1,048,576 before request vault--3) |
| `THREADS` | 4 | threads | workers over compute units |

`Q_CUT` (0.10) is core's parameter, read as `atlas_core.Q_CUT`; comparisons uses it only to count tests and to define
the BH cut of a family (2.1) and the rows that get `log10_p_r_diff` (2.11); no row, order or other value depends on it.

Option (schema part `OPTIONS`, DIRECTION-25):

| Option | dest | Default | result | recorded |
|---|---|---|---|---|
| `--response-drugdoses N` | response_drugdoses | `K_DD` (10); `N` in 1..D; `all` = D | comparisons | comparisons |

`K = min(response_drugdoses, D)` is written to `info.json["parameters"]["response_drugdoses_used"]`; `need()` scales
with it and `cli.preflight` stops a run whose `mem_need` exceeds `--memory-gb` (at REAL_DIMS, `all` needs about 14 GB
per G x K x L float32 array, so it does not fit the test machine; the default does).

Flag thresholds (registry only, read with `flags.threshold` inside FLAG_FUNCTIONS; section 5): the e1e107c constants
`NOTE_MEASURED_FRAC` 0.75, `NOTE_ART_SHARE` 0.5, `NOTE_COABSENT_SETS` 10, `MIN_SIDE` 3, `LEVEL_MIN_LINES` 8, `VAR_P`
0.05, `LEVEL_DIR_P` 0.05, `RAW_SHARE_MIN` 0.25, `UNCHECKED_MAX` 0.5, `BOTH_WAYS_A` 0.5, `MIXED` 0.25, `BASE_LOW` 1.0,
`BASE_ABSENT_A` 0.25, and the literals 0.15 (level ratio), 0.8 / 1.25 (reference ratio), 0.5 (line-wide share).
Registry threshold names are lower-case words (`share_min`, `n_min`, ...) that no comparisons module constant equals
upper-cased (`test_contract.one_definition`).

Removed with no replacement in comparisons (the items routed here are in section 11; the others belong to the packages
the rules move to): `Q_A`, `FULL_SIDE` (grades), `MEASURED_A` (only blocked grade A), `FALSE_SHARE_ALERT`,
`HYPERMUT_MIN_GENES`, `SAME_LOCUS_BP`, `CODELETION_BP`, `TISSUE_P`, `TISSUE_PERMS`, `MIN_ARRANGEMENTS` (organ strata),
`PSEUDO_PHI`, `N_PSEUDO` (genotype pseudo-groups move to the genotype part), `N_PSEUDO_NULL` (replaced by `N_RANDOM`),
`TOP_DD` (a display cap: the surfaces show k of K), `NOTE_TI_SHARE`, `NOTE_WITHIN_ORGAN_FRAC`, `NOTE_NOT_EXPRESSED_FRAC`
(genotype part), `HOTSPOTS`, `TRUNCATING`, `TRAP_*`, `DESTAB_CLASS`, `CHEMBL_MEMBER_TYPES`, `ADAGRASIB_REF`,
`P53_TARGETS`, `NRF2_TARGETS`, `DNA_DAMAGE_TARGETS`, `KINDS`, `TISSUE_ALERT`, `DRUG_ALERT`, `PRECISION_ALERT`,
`KIND_CAVEATS`, `MECH_WORDS`, `TIERS`, `ALERT`, `CHANGED`, `LOCUS_*`, `EDGE_DOCS`, `GROUP_DOCS`, `SELECTIVITY_DOCS`,
`GENE_TESTS_DOCS`, `DT_BH_ALL`, `DT_DEDUP`, `Z_SIG` as an edge rule (kept only as the reference-candidate rule above),
`LFC_MIN` copy (core's call is read).

---------------------------------------------------------------------------------------------------------------------

## 2. Output files: FileSpecs and algorithms

All FileSpecs below live in `tahoemap/schema_parts/comparisons.py` (`PACKAGE = "comparisons"`, `stage =
"comparisons"`, `package = "comparisons"`). Column tables give `name | dtype | role | definition`; `key`/`key_ref`
columns name their entity in brackets; `twin` units name the unit they twin. Array FileSpecs give axes and dtype.
Every definition is a formula or a count; no definition holds a word of `common.BANNED_WORDS`. No comparisons file
holds a label column (symbols, drug names, line names): the surfaces map keys to labels through the key tables.

### 2.1 Conventions used by every file
- Keys: `col` (gene), `dd` (drug-dose), `line`, `drug_rank` (drug) of `atlas/effects/keys/*.parquet`, and `cset` (line
  set, new entity, 2.5). Every array axis is in key order; every list of keys is ascending; comparisons never orders by
  a label or by file order (DIRECTION-11, -26, -33, -35, -45, -50, -57, -100, -101).
- Sides: a line set has a low side (`low`, the lines where the defining genes' counts are low) and an other side
  (`other`); lines of neither side (`between`) take no part. Every contrast is `D = mean over other-side lines - mean
  over low-side lines` of the values used (its arithmetic sign is the definition; there is no sign column;
  DIRECTION-71).
- Orientation of responses: the per-line z of gene g at its selected drug-dose d is multiplied by `o = sign(DD_z[d, g])`
  so that a positive value is a response in the drug-dose's pooled direction; `o = +1` where `DD_z[d, g]` is 0 or NaN
  (the slot keeps `selected_sign = 0` and flag `slot_pooled_z_zero_or_nan` is set; DIRECTION-27).
- I/O of large arrays and column temporaries (DIRECTION-17, -64, -89, -115; lessons): `_NpyBlockWriter(out, rel,
  shape, dtype)` checks `rel` against its FileSpec (dtype, axes, shape from the run's dims; the same check
  `common.open_array` makes), writes the `.npy` header and then rows in axis-0 order with plain `file.write` of
  C-contiguous blocks into `<rel>.tmp`, and on close flushes, closes the file and calls `common.replace_file`; on an
  error the tmp file is removed. `_NpyBlockReader(path)` parses the header and reads row blocks with `np.fromfile`
  (offset, count): no memory map is created or kept for any file larger than 64 MB, so resident memory holds only the
  blocks in use and no open map blocks a later replace or delete (Windows). Column temporaries are raw files
  `comparisons/_tmp/<file stem>/<column>.bin` written and read the same way, deleted (with the folder) after the final
  file is written, also on error (`try/finally`).
- p and q are stored as log10 values only: `log10_p` and `log10_q` computed in float64 and stored as float32; there is
  no stored p or q float (so no underflow; readers use `common.q_from_log10` and print `common.fmt_q(log10_q=...)`).
  No p has a floor: the t-distribution and the generalized-Pareto tail are evaluated with `logsf` (the e1e107c floor
  1e-300 is gone, COMPARISONS-N03).
- BH (`_bh_log10_blocked(sources, m)`): for a family of `m` tests whose stored float32 `log10_p` sit in one or more
  files: (1) copy every finite value of the family into one float32 array `Sv` (4 B per test) and sort it in place;
  (2) `Qv[j] = min over i >= j of (Sv[i] + log10(m) - log10(i + 1))` computed in float64 by reverse blocks and stored
  as float32 (4 B per test), clipped at 0; (3) read the sources again by blocks; for each value `v`,
  `log10_q = Qv[searchsorted(Sv, v, side="right") - 1]`; NaN stays NaN. Memory: 8 B per test of the largest family;
  `mem_need` counts it (lesson). The result equals `common.bh_log10` applied to the stored values cast to float64
  (check `bh_blocked_equal`, 8.1); equal p give equal q, so the order of tied tests is irrelevant (DIRECTION-65 KEEP).
- BH cut of a family: `log10_p_cut` = the largest `log10_p` of the family with `log10_q < log10(Q_CUT)`; when none,
  `log10(Q_CUT / m)`. Written per family in `info.json["families"]`; used for the counts "at the cut" (2.10) and for
  `r_cut` (2.11).
- Families (fixed by kind and set kind, never by a value; DIRECTION-39, -65):

| File | Family | Members |
|---|---|---|
| set_tests_response, set_tests_baseline | `lowcount` | rows of low-count sets with `target_role` 0 or 1 |
| same | `control` | rows with `target_role` 2 (control targets of control sets) |
| same | `random` | rows of random sets (`target_role` 3) |
| set_tests_cells, set_tests_selectivity | `lowcount` / `random` | cells (cset, dd) of low-count / random sets |
| every set-test file | `set` (column `log10_q_set`) | the rows of one set, one kind and one of the classes above |
| level_pairs | `pairs` | every directed row with a finite log10_p |
| level_dd | `all` (`log10_q`) and `dd` (`log10_q_dd`: the G tests of one drug-dose) | every finite (gene, dd) test |

  Each twin p (`log10_p_uncorrected`, ...) has its own BH over the same members (`log10_q_uncorrected`, ...).
- Seeds (all `keys.label_free_seed` with a literal purpose and integer parts, DIRECTION-38, -57, -86; or a constant):

| Purpose | Parts | Draws |
|---|---|---|
| `comparisons.arrangements` | cset, n_low, n_other | random label arrangements of one set (2.6) |
| `comparisons.null_subsample` | cset, kind code | subsample of the pooled null to NULL_MAX |
| `comparisons.random_sets` | L, S0, i | candidate draws of random set i (2.5) |
| `comparisons.null_controls` | G, L, S0 | control sets and control targets (2.10) |
| `comparisons.level_null` | n_rows, n_eligible | level-pair calibration sample and permutations (2.11) |
| `comparisons.level_ctrl` | G, L | permuted-level control of the pairs (2.11) |
| `comparisons.level_r_diff` | col_x, col_y | bootstrap and draws of `log10_p_r_diff` (2.11) |
| `comparisons.level_dd_null` | G, D | level-cells calibration sample and permutations (2.12) |
| `comparisons.level_dd_ctrl` | G, D | permuted-level control of level_dd (2.12) |
| `comparisons.test_groups` | caller's parts, n_low, n_other | `test_groups` arrangements (1.2) |
| constant `GC_SEED` (17) | - | inflation-factor subsample (2.6) |

  Kind codes: response 0, baseline 1, cells 2, selectivity 3. Draws are taken over positions in key order (lines in
  line order, genes in col order, sets in cset order, rows in file order), so a relabelled or reordered input gives
  the same draws (lesson: arrays in key order).
- Row groups: the set-test tables are written with `common.PartWriter(out, rel, key="cset")`, each row group holding
  whole sets, a new row group starting before a set whose rows would bring the group above `ROW_GROUP_ROWS`; the
  grouping depends on the row counts only (not on memory or chunks). `level_pairs.parquet` uses `key="col_x"` with
  row groups of `ROW_GROUP_GENES` consecutive col_x values. `_parts.json` in the contract format (lesson).
- Compute units are fixed (1.2): every matrix product is done on a block whose shape depends only on the data and the
  constants of 1.4, never on `chunk_size`; `chunk_size(memory_gb, ...)` sets only how many rows are read per I/O call
  (a compute block is assembled from as many reads as needed), so `chunks:min` and `chunks:7` give byte-identical
  files (COMPARISONS-N06).
- Floats are computed in float64 wherever a sum, product, ratio, log or power is formed and stored with the declared
  dtype; DDL_z is cast to float32 per block (float16 tensors included).

### 2.2 Selection, per-line responses and the global-sensitivity correction (`slots/`, `gene_line/`)

FileSpecs (kind npy). New axis `kslot` (entity "", size `json:comparisons/info.json:parameters.response_drugdoses_used`,
"position in a gene's list of selected drug-doses, 0 = largest abs(pooled z)"; contract change C1).

| file | dtype | axes | role | definition |
|---|---|---|---|---|
| `slots/selected_dd.npy` | int32 | gene, kslot | key_ref (dd) | the k-th drug-dose of `keys.top_k(abs(DD_z[:, g]), K, key=dd)` over the finite values; -1 past n |
| `slots/selected_z.npy` | float32 | gene, kslot | value | DD_z[selected_dd, g]; NaN past n |
| `slots/selected_sign.npy` | int8 | gene, kslot | statistic | sign(selected_z): -1, +1, 0 when selected_z is 0 or NaN |
| `slots/n_clipped.npy` | int16 | gene, kslot | statistic | lines with abs(resp_z_unclipped) > Z_CLIP |
| `slots/adj_kind.npy` | int8 | gene, kslot | statistic | correction used: 2 own reference, 1 line-wide, 0 none |
| `slots/adj_rbar.npy` | float32 | gene, kslot | statistic | mean over lines of the reference value REF (NaN without one) |
| `slots/adj_b.npy` | float32 | gene, kslot | statistic | b = mean over lines of resp_z |
| `slots/resp_z_unclipped.npy` | float32 | gene, kslot, line | twin (`slots/resp_z.npy`) | o x DDL_z[g, selected_dd, l] where line_used[g, l], else NaN |
| `slots/resp_z.npy` | float32 | gene, kslot, line | twin (`slots/resp_adj.npy`) | clip(resp_z_unclipped, -Z_CLIP, Z_CLIP) |
| `slots/resp_s.npy` | float32 | gene, kslot, line | statistic | s: REF / adj_rbar (kind 2), line_wide[l] (kind 1), NaN (kind 0) |
| `slots/resp_adj.npy` | float32 | gene, kslot, line | value | resp_z - adj_b x (s - 1) where s is finite, else resp_z (NaN where resp_z is NaN) |
| `gene_line/side.npy` | int8 | gene, line | statistic | 1 low (line_cpm < LOW_FRAC x pooled_cpm), 2 other (not low and line_cpm >= OTHER_MEDIAN_FRAC x median_line_cpm), 0 between |
| `gene_line/line_used.npy` | bool | gene, line | statistic | line_cpm >= LOW_FRAC x pooled_cpm and pooled_cpm > 0 (the lines where the gene's per-line responses are used) |
| `gene_line/resp_mean.npy` | float32 | gene, line | value | mean over the slots with a finite resp_adj |
| `gene_line/resp_mean_uncorrected.npy` | float32 | gene, line | twin (`gene_line/resp_mean.npy`) | the same over resp_z |
| `gene_line/resp_mean_unclipped.npy` | float32 | gene, line | twin (`gene_line/resp_mean.npy`) | the same over resp_z_unclipped - adj_b x (s - 1) |
| `gene_line/level_x_resid.npy` | float32 | gene, line | value | baseline level residual (2.11) |
| `gene_line/level_y_resid.npy` | float32 | gene, line | value | response residual (2.11) |
| `gene_line/level_y_resid_uncorrected.npy` | float32 | gene, line | twin (`gene_line/level_y_resid.npy`) | the same from resp_mean_uncorrected |

Algorithm:
1. Selection (phase A; DIRECTION-25, -26): for every gene (all G tokens, zero-read tokens included; DIRECTION-10),
   `keys.top_k(abs(DD_z[:, g]), K, key=np.arange(D))` over the drug-doses with a finite DD_z: the K largest abs(z),
   ties by `dd` ascending (a full stable order, not `argpartition`); `genes.parquet` gets `selected_n` (n) and
   `selected_n_tied_beyond`. Slots past n hold -1 / NaN.
2. Reference candidates and members per drug-dose d (phase A; DIRECTION-33): candidates = genes with
   `DD_call[d, g] != 0` or `abs(DD_z[d, g]) >= Z_SIG`; members = `keys.top_k(abs(DD_z[d, cand]), REF_MAX,
   key=cand)` (ties by col); member sign `m = +1` where DD_z >= 0 else -1. `drugdoses.parquet` gets
   `n_ref_candidates`, `n_ref_members`, `ref_n_tied_beyond`.
3. Stream (phase B): per gene, the D x L slab of DDL_z (float32), masked to `line_used[g, :]`: the slots' rows give
   `resp_z_unclipped`, `resp_z`, `n_clipped`; for each dd where g is a member, the row `refv[member] = m x
   clip(slab[d], -Z_CLIP, Z_CLIP)` (kept in memory: at most D x REF_MAX rows of L float32).
4. Reference value (phase C): for gene g at slot k with drug-dose d: `REF[g, k, l]` = mean over the members of d,
   excluding g and every relations partner of g, of the finite `refv[., l]`; NaN when fewer than `REF_MIN_GENES`
   remain. Computed per d with the sparse partner-plus-identity matrix (sum and count products), float64 sums.
5. Line-wide responsiveness (phase C): for each d with at least `REF_LINE_GENES` members, `md[l]` = mean over members
   of the finite `refv[., l]`; `mbar` = mean over l of md when md is finite in more than `REF_LINE_FINITE_SHARE` of the
   lines, else NaN; d qualifies when `mbar >= REF_MEAN_MIN` (`drugdoses.in_line_wide`, `ref_mean = mbar`). With at
   least `REF_LINE_DD` qualifying drug-doses: `w[l]` = median over them of md[l] / mbar, divided by its mean over lines;
   `sd` = SD of w over lines; the two halves of the drug-doses by `dds.parquet` column `half` (`keys.compound_halves`,
   DIRECTION-12, -32) give medians w0, w1 (`lines.line_wide_half0/1`) and `r` = their correlation over lines finite in
   both (NaN with fewer than 3 lines or zero SD); `n_drugs` = distinct `drug_rank` of the qualifying drug-doses. The
   line-wide responsiveness is used when `n_drugs >= REF_LINE_DRUGS` and (`sd < REF_LINE_SD` or `r >= REF_LINE_R`).
   w is written in `lines.parquet` whether used or not; the check (counts, sd, r, used) goes to
   `info.json["line_wide"]`.
6. Correction (phase C; DIRECTION-29, -30, -31 KEEP): per (g, k): `adj_rbar` = mean over lines of finite REF, `adj_b` =
   mean over lines of finite resp_z; kind 2 when REF is finite in more than `REF_OWN_SHARE` of the lines,
   `adj_rbar >= REF_MEAN_MIN` and adj_b finite; else kind 1 when the line-wide responsiveness is used and adj_b is
   finite; else 0. Then `resp_s` and `resp_adj` as in the table (the multiplicative model: line l's relative
   sensitivity to d is s; the gene's expected response there is b x s, so b x (s - 1) is removed). The counts of kinds
   go to `info.json["correction"]`.
7. Per-line means (phase C): `resp_mean`, `resp_mean_uncorrected`, `resp_mean_unclipped` as in the table.

### 2.3 `comparisons/lines.parquet`
FileSpec: kind parquet; rows `L`; keys (`line`); order `line` asc. Definition: "one row per line: line-wide
responsiveness and line-set counts".

| column | dtype | role | definition |
|---|---|---|---|
| line | int16 | key (line) | line index |
| line_wide | float32 | value | w[l] of 2.2 step 5 (NaN when fewer than REF_LINE_DD drug-doses qualify) |
| line_wide_half0, line_wide_half1 | float32 | statistic | the medians of the two drug halves (2.2 step 5) |
| n_sets_low, n_sets_other, n_sets_between | int32 | statistic | low-count sets with the line on the low side / other side / neither |
| flags | string | flag | ids of core's line-level flags set for the line (`flags.ids_column`; DIRECTION-16) |

### 2.4 `comparisons/drugdoses.parquet`
FileSpec: kind parquet; rows `D`; keys (`dd`); order `dd` asc. Definition: "one row per drug-dose: reference members,
cell-number variance, selectivity summary, test counts".

| column | dtype | role | definition |
|---|---|---|---|
| dd | int32 | key (dd) | drug-dose index |
| half | int8 | design | `dds.parquet` half (copied) |
| n_other_doses | int8 | design | other drug-doses of the same drug (`dds.parquet` drug_rank; DIRECTION-82) |
| n_genes_selecting | int32 | statistic | genes with this drug-dose among their K slots |
| n_ref_candidates | int32 | statistic | reference candidates (2.2 step 2): the N of the member list |
| n_ref_members | int32 | statistic | members, min(REF_MAX, n_ref_candidates) |
| ref_n_tied_beyond | int32 | tie | candidates after the REF_MAX-th with its abs(DD_z) |
| ref_mean | float32 | statistic | mbar of 2.2 step 5 (NaN when below REF_LINE_GENES members) |
| in_line_wide | bool | statistic | the drug-dose entered the line-wide median |
| cells_chi2 | float32 | statistic | sum over lines with a finite DD_Az of DD_Az^2 |
| cells_chi2_n | int16 | statistic | lines with a finite DD_Az |
| log10_p_cells_var | float32 | statistic | log10 of chi2.sf(cells_chi2, cells_chi2_n) (logsf); NaN when cells_chi2_n = 0 (DIRECTION-68) |
| sel_z_3rd | float32 | statistic | third largest sel_z over the lines with a finite sel_z (tables); NaN with fewer than 3 (DIRECTION-103) |
| n_sel_lines | int16 | flag_tally | lines with tables' flag `dl_sel_z_ge_and_n_genes_ge` set (DIRECTION-34) |
| cells_n_q_lt, sel_n_q_lt | int32 | statistic | low-count sets with log10_q < log10(Q_CUT) in set_tests_cells / set_tests_selectivity |
| level_dd_n_q_lt | int32 | statistic | genes with level_dd log10_q < log10(Q_CUT) |
| flags | string | flag | ids of comparisons' dd-level flags set (`dd_cells_var_p_ge`) |

### 2.5 Line sets: `comparisons/line_sets.parquet`, `comparisons/set_overlaps.parquet`

New entity `cset` (key file `comparisons/line_sets.parquet`, key column `cset`, no tie column, no labels, package
comparisons) and axis `cset` (entity `cset`, size `rows:comparisons/line_sets.parquet`; contract change C1).

Low-count sets (phase D; DIRECTION-15, -50, -54): for each gene with `side` of 2.2 (`gene_line/side.npy`), its low
side A = lines with side 1 and other side B = lines with side 2. A gene defines a set when `|A| >= 2` and `|B| >= 2`
(the contrast needs 2 lines per side; no larger minimum: DIRECTION-58). Genes with identical (A, B) share one set; the
set's `genes` is their key list (col ascending); no gene is its representative. Sets are ordered by (n_low asc,
n_other asc, lines_low as a sorted key list compared lexicographically, lines_other likewise); `cset` = position. S0 =
number of low-count sets.

Random sets (phase D; DIRECTION-56, COMPARISONS-N04): `N_RANDOM` sets get sizes from the low-count sets in cset order:
set i takes (n_low, n_other) of the set at position `rint(linspace(0, S0 - 1, N_RANDOM))[i]`; with S0 = 0 every
random set takes (min(5, L // 3), min(10, L - L // 3)); with L < 4 there are none. Reference sets = low-count sets
with n_low >= RANDOM_REF_SIDE and n_other >= RANDOM_REF_SIDE. For set i: `rng = default_rng(label_free_seed(
"comparisons.random_sets", L, S0, i))`; `perm = argsort(rng.random((RANDOM_DRAWS, L)), axis=1)`; candidate j has low
side `perm[j, :n_low]` and other side `perm[j, n_low:n_low + n_other]`; `phi_j` = max over reference sets of
abs(Pearson correlation of the 0/1 low-side indicators over the L lines) (0 when an indicator is constant). The first
j with `phi_j < RANDOM_PHI_MAX` is taken (j = 0 without reference sets), else the j with the smallest phi_j (first on
ties). Random sets follow the low-count sets in cset order, by i. Random sets use no genotype group, organ or label.

Overlaps (phase D; DIRECTION-52, -55): for two low-count sets, `n_shared` = lines in both low sides and `jaccard` =
n_shared / |A_s union A_t|; they overlap when `jaccard >= JACCARD_CO`. Computed by blocks of `SET_BLOCK` sets
(float32 indicator products of exact integer counts).

`line_sets.parquet` FileSpec: kind parquet; rows `""` (S0 + N_RANDOM, checked against the cset axis); keys (`cset`);
order `cset` asc. Definition: "one row per line set: its lines, its genes, overlap counts, arrangement counts and
per-kind family numbers".

| column | dtype | role | definition |
|---|---|---|---|
| cset | int32 | key (cset) | set index |
| set_kind | int8 | design | 0 low-count set, 1 random set |
| lines_low, lines_other | list<int32> | key_ref (line) | the low side and the other side, line keys ascending (VAULT-42) |
| n_low, n_other, n_between | int16 | statistic | side sizes; n_between = L - n_low - n_other |
| genes | list<int32> | key_ref (gene) | genes whose sides equal the set's (col ascending); empty for random sets |
| n_genes | int32 | statistic | len(genes) |
| n_partner_targets | int32 | statistic | targets with target_role 0 (2.7) |
| level_ratio | float32 | statistic | median over the low-side lines of (mean over genes of line_cpm) / max(mean over genes of pooled_cpm, 1e-9) (DIRECTION-53) |
| n_overlap_sets | int32 | statistic | other low-count sets that overlap this one (jaccard >= JACCARD_CO); every one is a row of set_overlaps |
| max_jaccard | float32 | statistic | largest jaccard to another low-count set (0 when none share a line) |
| n_sets_sharing_lines | int32 | statistic | other low-count sets with n_shared >= 1 |
| overlap_bin | int8 | statistic | 0..4 by NULL_BINS of n_overlap_sets |
| is_control_set | bool | statistic | drawn as a control set (2.10) |
| random_draw | int16 | statistic | j of the random set (-1 for low-count sets) |
| random_max_abs_phi | float32 | statistic | phi_j of the taken draw (NaN for low-count sets) |
| n_arrangements | float64 | statistic | C(n_low + n_other, n_low), capped at ARR_CAP |
| exact | bool | statistic | the arrangements were enumerated (n_arrangements - 1 <= PERMS) |
| n_perms | int16 | statistic | arrangements used besides the observed one: n_arrangements - 1 when exact, else PERMS |
| n_low_lines_cells_flagged, n_other_lines_cells_flagged | int16 | flag_tally | lines of the side with core's `line_cells_lt_frac_median_line` or `line_cells_lt_min_line_cells` set (DIRECTION-16) |
| `<k>_n_tests` | int32 | statistic | tests of kind k with a finite T in the set's real class (k in response, baseline, cells, selectivity) |
| `<k>_lambda` | float32 | statistic | inflation factor of kind k (2.6) |
| `<k>_n_null` | int32 | statistic | pooled-null values (after subsampling) |
| `<k>_tail_u`, `<k>_tail_shape`, `<k>_tail_scale` | float32 | statistic | the fitted tail (NaN without a tail; DIRECTION-61) |
| `<k>_n_q_lt`, `<k>_n_q_set_lt` | int32 | statistic | real-class tests with log10_q (resp. log10_q_set) < log10(Q_CUT) |
| `<k>_n_at_cut` | int32 | statistic | real-class tests with log10_p <= the family's log10_p_cut |
| `<k>_expected_at_cut` | float32 | statistic | random-set rate at the cut x `<k>_n_tests` (2.10) |
| `<k>_false_share`, `<k>_false_share_upper` | float32 | statistic | min(1, expected / n_at_cut) and min(1, upper / n_at_cut) (2.10); NaN when n_at_cut = 0 |
| `<k>_lambda_uncorrected`, `<k>_n_q_uncorrected_lt` | float32, int32 | twin (`<k>_lambda`, `<k>_n_q_lt`) | the same for the twin test (k in response, cells, selectivity) |
| flags | string | flag | ids of comparisons' set-level flags set (`flags.ids_column`) |

The FileSpec lists each `<k>_` column by its full name (4 kinds x 12 columns plus 3 x 2 twins).

`set_overlaps.parquet` FileSpec: kind parquet; rows `""`; keys (`cset`, `cset_b`); pairs `PairRule("cset",
"cset_b")`; order (`cset`, `cset_b`) asc. Definition: "every pair of low-count sets whose low sides overlap with
jaccard >= JACCARD_CO, once (cset < cset_b)".

| column | dtype | role | definition |
|---|---|---|---|
| cset, cset_b | int32 | key_ref (cset) | the two sets, cset < cset_b |
| n_shared | int16 | statistic | lines in both low sides |
| jaccard | float32 | statistic | n_shared / lines in either low side |

### 2.6 The set test (one algorithm for every kind; `test_groups` runs the same code)

For a set with low side A and other side B: W = the lines of A and B in line-key order, n = |W|, n_a = |A|, label
vector `lab[i] = 1` when W[i] is in A.
1. Arrangements (COMPARISONS-N02; DIRECTION-35, -36): `n_arr = C(n, n_a)`. When `n_arr - 1 <= PERMS` (exact): every
   arrangement of n_a ones over n positions in `itertools.combinations(range(n), n_a)` order, the observed one left
   out: P = n_arr - 1 columns. Else: `rng = default_rng(label_free_seed("comparisons.arrangements", cset, n_a, n -
   n_a))`, `lab[argsort(rng.random((PERMS, n)), axis=1)]`; rows equal to `lab` are redrawn from the same rng (all of
   them at once, up to `REDRAW_MAX` rounds); P = PERMS. Column 0 is the observed labels. No strata (organ strata are an
   xref variant through `test_groups(strata=...)`, DIRECTION-39).
2. Contrast (DIRECTION-37 KEEP): for a row v over W and its used mask u (finite, and for responses the target's
   `line_used`): per column c, with `n_a(c)`, `n_b(c)` the used lines on each side, means `ma`, `mb`, `D_c = mb - ma`,
   `vrow` = variance of v over the used lines (ddof 1), `ss` = within-side sums of squares, `nu = n_a + n_b - 2`,
   `sp2 = max(ss / max(nu, 1), VAR_FLOOR x vrow)`, `t2 = D_c^2 / (sp2 (1 / n_a + 1 / n_b))`, `z2 = max(nu - 0.5, 0.5)
   ln(1 + t2 / max(nu, 1))`, `z = sign(D_c) sqrt(z2)`; NaN when n_a < 2 or n_b < 2. Sums are products of the masked
   values with the arrangement matrix (float32 products of a fixed-shape block, sums in float64).
3. Statistic per kind: response (one-sided): rows = the target's K slots of `resp_adj`; `S_c` = sum over slots of
   z2 (a NaN slot adds 0); NaN when every slot is NaN. Baseline (two-sided): v = log2(line_cpm + 1) of the target.
   Cells (two-sided): v = DD_A[dd]. Selectivity (two-sided): v = rel_log2[dd, :] of tables.
4. Standardisation: per target, `mu` and `sd` = mean and SD of the statistic over the P columns (finite values);
   `sd <= 1e-9` -> NaN; `T = (stat_0 - mu) / sd`, `Tp_c = (stat_c - mu) / sd` (two-sided kinds use the signed z).
5. Inflation (D1 twin; DIRECTION-59): over the set's real-class targets of the kind: `t` = finite T, `nv` = finite Tp
   subsampled to GC_SUBSAMPLE values with `default_rng(GC_SEED)` in target-then-column order; `lambda = 1` when
   `len(t) < GC_MIN` or `len(nv) < GC_MIN`, else `max(1, IQR(t) / IQR(nv))` (1 when IQR(nv) = 0). `T_unscaled = T`;
   the written `T = T_unscaled / lambda`.
6. Pooled null (DIRECTION-61): the real-class targets' Tp (absolute for two-sided kinds), finite, subsampled to
   NULL_MAX with `default_rng(label_free_seed("comparisons.null_subsample", cset, kind))`, sorted: `a`, size `n`. For a
   value t (abs for two-sided): `cnt = n - searchsorted(a, t, "left")`; `log10_p_empirical = log10((1 + cnt) / (1 +
   n))`. Tail: when `n >= 4 x TAIL_N`, `u = a[n - TAIL_N - 1]`, excesses `a[n - TAIL_N:] - u` that are > 0; with at
   least TAIL_MIN_EXCESSES of them a generalized-Pareto fit (`genpareto.fit(exc, floc=0)`; shape capped at
   TAIL_SHAPE_MAX; a failed or negative-shape fit -> shape 0, scale = mean excess), `pu = len(exc) / (n + 1)`. Where
   `cnt < TAIL_MIN_COUNT` and `t > u`: `log10_p_pooled = min(log10_p_empirical, log10(pu) + genpareto.logsf(t - u,
   shape, scale=scale) / ln 10)`; elsewhere `log10_p_pooled = log10_p_empirical`. Control-class and random-class
   targets are tested against the same null and lambda as the set's real class (random sets: their own targets are the
   real class).
7. Own permutations and guard (DIRECTION-60, every test): per target, against its own Tp and its T before division by
   lambda: `k` = columns with value >= T - 1e-9 max(1, abs(T)) (abs values for two-sided kinds), `np` = finite
   columns, `nd` = distinct values (relative tolerance 1e-7); `log10_p_own = log10((1 + k) / (1 + np))` (in exact mode
   this is the exact permutation p, smallest value 1 / n_arr; else its floor is 1 / (PERMS + 1)); `n_arr_t` = C(used
   lines, used low lines) capped at ARR_CAP (`log10_n_arr`). `contra = binom.sf(k - 1, np, p_pooled) < OWN_ALPHA`;
   `few = nd < DISTINCT_MIN x np or n_arr_t < FEW_ARRANGEMENTS`; `own_used = (contra or few) and p_own > p_pooled`;
   `log10_p = log10_p_own` where own_used, else `log10_p_pooled`; where few, `log10_p = max(log10_p, -log10(n_arr_t))`.
8. Twins: `log10_p_unscaled` = steps 6-7 with lambda = 1 (D1 twin of the inflation); the uncorrected twin test
   (response on `resp_z`, cells on `DD_A_uncorrected`, selectivity on `rel_log2_unscaled`) runs steps 2-7 with the same
   arrangements and its own lambda (`T_uncorrected`, `log10_p_uncorrected`, `D_uncorrected`; DIRECTION-29).
9. q: `log10_q` over the family, `log10_q_set` over the set's rows of the class, `log10_q_uncorrected` over the
   family of the twin p (2.1).

### 2.7 `comparisons/set_tests_response.parquet`

Targets of a set (phase E; DIRECTION-69, -74, COMPARISONS-N05): for a low-count set, its own genes (`target_role` 1)
and the union over its genes of their relations partners in either orientation, own genes left out (`target_role` 0);
for a control set (2.10) also its control targets (`target_role` 2); for a random set every gene (`target_role` 3).
Every target is tested and written, the set's own genes included (with their role). A target's partner relation is
the column `partner_of` (which genes of the set list it), so a row is written once per (set, target), whichever gene
brought it in.

FileSpec: kind parquet; rows `""` (counted in `info.json["dims"]["R_resp"]`); keys (`cset`, `target`); partition
`cset`; order (`cset`, `target`) asc. Definition: "one row per (line set, target gene): the permutation test of the
target's per-line drug responses between the set's low side and other side". New axis `cmp_resp_test` (entity "",
size `rows:comparisons/set_tests_response.parquet`, "row of set_tests_response.parquet").

| column | dtype | role | definition |
|---|---|---|---|
| cset | int32 | key (cset) | the set |
| target | int32 | key_ref (gene) | the target gene |
| target_role | int8 | statistic | 0 partner of a set gene, 1 gene of the set, 2 control target, 3 target of a random set |
| partner_of | list<int32> | key_ref (gene) | genes of the set that have the target as a relations partner (col ascending; empty when none) |
| n_low_used, n_other_used | int16 | statistic | lines of each side where the target's resp_mean is finite (its line_used lines) |
| n_slots | int8 | statistic | slots with a finite observed z_k |
| D | float32 | value | contrast of resp_mean over the used lines (other minus low) |
| D_uncorrected | float32 | twin (D) | the same of resp_mean_uncorrected |
| D_unclipped | float32 | twin (D) | the same of resp_mean_unclipped (DIRECTION-28) |
| n_clipped | int32 | statistic | values beyond Z_CLIP among the target's slots on the set's used lines (DIRECTION-28) |
| z2_signed_sum | float32 | statistic | sum over slots of z_k abs(z_k) of the observed labels (z_k of 2.6 step 2 per slot) |
| opp_share | float32 | statistic | sum of z_k^2 over slots with sign(z_k) = -sign(z2_signed_sum) / sum of z_k^2 (0 when both are 0) |
| rise_share | float32 | statistic | e_k = z_k^2 where sign(z_k) = sign(z2_signed_sum), else 0; sum of e_k at slots with selected_sign > 0 / sum of e_k (NaN when 0) |
| raw_share | float32 | statistic | the same e_k sum computed on resp_z (no correction) / sum of e_k (NaN when 0) |
| sh_none, sh_line | float32 | statistic | sum of e_k at slots with adj_kind 0 (resp. 1) / sum of e_k (0 when the sum is 0) |
| n_carry | int8 | statistic | slots with e_k >= CARRY_Z2 |
| n_carry_none, n_carry_line | int8 | statistic | of those, slots with adj_kind 0 (resp. 1) |
| k_best | int8 | statistic | the slot with the largest abs(z_k) among slots with e_k > 0 (smallest slot on ties; -1 when none) |
| z_best | float32 | statistic | z_k at k_best |
| ref_ratio_best | float32 | statistic | at k_best: mean of resp_s over the used low-side lines / mean over the used other-side lines; NaN without a finite s on both sides or with a zero denominator |
| base_D | float32 | statistic | contrast of log2(line_cpm + 1) of the target over the set lines |
| n_low_target_low, n_other_target_low | int16 | statistic | set lines of each side where the target's own side value (gene_line/side) is 1 |
| coabsent_jaccard | float32 | statistic | jaccard of the set's low side and the target's own low lines over all L lines (DIRECTION-80) |
| T | float32 | statistic | T_unscaled / lambda (2.6 steps 4-5) |
| T_unscaled | float32 | twin (T) | the standardised statistic before the division |
| log10_p | float32 | statistic | 2.6 step 7 |
| log10_p_unscaled | float32 | twin (log10_p) | 2.6 step 8 |
| log10_p_pooled | float32 | twin (log10_p) | 2.6 step 6 (before the guard) |
| log10_p_empirical | float32 | twin (log10_p_pooled) | 2.6 step 6 (before the tail) |
| log10_p_own | float32 | statistic | 2.6 step 7 |
| own_used | bool | statistic | the guard replaced the pooled p by the own p |
| log10_n_arr | float32 | statistic | log10 of the arrangements over the target's used lines (capped at ARR_CAP) |
| log10_q | float32 | statistic | BH over the row's family (2.1) |
| log10_q_set | float32 | statistic | BH over the set's rows of the same class |
| T_uncorrected | float32 | twin (T) | the test on resp_z (2.6 step 8) |
| log10_p_uncorrected | float32 | twin (log10_p) | its guarded p |
| log10_q_uncorrected | float32 | twin (log10_q) | BH of log10_p_uncorrected over the family |
| flagged_dd_share | float32 | flag_tally | sum of e_k at slots whose drug-dose has at least one dd-level registry flag of core or tables set / sum of e_k (computed in `flag_resp_tests`; DIRECTION-77) |

Per-slot contributions (DIRECTION-79): `comparisons/set_tests_response_slots/z.npy`, float32, axes (`cmp_resp_test`,
`kslot`): z_k of 2.6 step 2 (observed labels, on `resp_adj`) of the row's target at slot k; NaN for a slot without a
value. The slot's drug-dose is `slots/selected_dd.npy[target, k]`. Written in row order by `_NpyBlockWriter` in phase
E (rows are produced in (cset, target) order, the order of the parquet file). e_k, `opp_share`, `rise_share`,
`sh_none`, `sh_line`, `n_carry*` and `k_best` are reproducible from it and the slot arrays; comparisons_view lists
the K slots of a row ("K of K", ordered by z_k^2 descending, slot ascending on ties).

### 2.8 `comparisons/set_tests_baseline.parquet`

The same targets and rows as 2.7 (one row per (set, target)). FileSpec: kind parquet; rows `""`; keys (`cset`,
`target`); partition `cset`; order (`cset`, `target`) asc. Definition: "one row per (line set, target gene): the
permutation test of the target's baseline level log2(line_cpm + 1) between the set's sides". New axis
`cmp_base_test` (size `rows:comparisons/set_tests_baseline.parquet`).

| column | dtype | role | definition |
|---|---|---|---|
| cset, target, target_role, partner_of | as 2.7 | as 2.7 | as 2.7 |
| n_low_used, n_other_used | int16 | statistic | set lines of each side (every line has a finite level) |
| D | float32 | value | contrast of log2(line_cpm + 1) (other minus low) |
| n_low_target_low, n_other_target_low, coabsent_jaccard | as 2.7 | statistic | as 2.7 |
| T, T_unscaled, log10_p, log10_p_unscaled, log10_p_pooled, log10_p_empirical, log10_p_own, own_used, log10_n_arr, log10_q, log10_q_set | as 2.7 | as 2.7 | 2.6 on the baseline level (two-sided) |

The baseline level carries no correction, so this file has no uncorrected twin test.

### 2.9 `comparisons/set_tests_cells/*.npy`, `comparisons/set_tests_selectivity/*.npy`

One array per unit, axes (`cset`, `dd`), every set and every drug-dose (DIRECTION-34, -68 UNCAP; no 'variable' or
'selective' pre-selection). Cells: v = `DD_A[dd, :]` (twin `DD_A_uncorrected`); selectivity: v = `rel_log2` of
`tables/drug_line_response.parquet` as a D x L array (twin `rel_log2_unscaled`); every line enters (DIRECTION-16).
Rows of a set are written as one block (`_NpyBlockWriter`); the q arrays are written in phase F.

| unit (file `<unit>.npy`) | dtype | role | definition |
|---|---|---|---|
| D | float32 | value (cells) / statistic (selectivity) | contrast (other minus low) over the lines with a finite value |
| D_uncorrected | float32 | twin (D) | the same of the twin values |
| n_low_used, n_other_used | int16 | statistic | lines of each side with a finite value |
| T, T_unscaled | float32 | statistic, twin (T) | 2.6 steps 4-5 (two-sided) |
| log10_p, log10_p_unscaled, log10_p_pooled, log10_p_empirical, log10_p_own | float32 | as 2.7 | 2.6 steps 6-8 |
| own_used | bool | statistic | as 2.7 |
| log10_n_arr | float32 | statistic | as 2.7 |
| log10_q, log10_q_set | float32 | statistic | BH over the family (low-count or random sets of the kind) and over the set's row |
| other_doses_n_q_lt | int8 | statistic | other drug-doses of the same drug (`dds.parquet` drug_rank) whose log10_q in the same set is < log10(Q_CUT) (DIRECTION-82) |
| T_uncorrected, log10_p_uncorrected, log10_q_uncorrected | float32 | twin (T, log10_p, log10_q) | the twin test |

19 arrays per kind; `other_doses_n_q_lt` is written in phase F after the q arrays. Flags at level (`cset`, `dd`)
are dense masks (2.16).

### 2.10 Null controls and `comparisons/controls.json` (DIRECTION-54, -66, -67, -70)

Control sets: the low-count sets are split by `overlap_bin`; per bin, when it holds more than `NULL_CONTROL_SETS // 5`
(= 40) sets, `sorted(rng.choice(n_bin, 40, replace=False))` positions of the bin (cset order) are taken, else all;
`rng = default_rng(label_free_seed("comparisons.null_controls", G, L, S0))`, consumed bin by bin, then set by set in
cset order, then decile by decile. Control targets of a control set: deciles `dec` of `log10(pooled_cpm + 1)` over all
genes (`np.quantile` at 0.1..0.9, `np.digitize`); eligible genes = neither genes of the set nor partners of its genes,
with at least 2 `line_used` lines on each side; per decile d, `want_d = rint(n_d / n x NULL_CONTROL_GENES)` with n_d the
set's role-0/1 targets in decile d; `rng.choice` of min(want_d, eligible in d) genes of decile d (col order) without
replacement. They are rows with `target_role` 2 of both set-test tables, tested with the set's arrangements, null and
lambda (2.6 step 6), in their own family.

`controls.json` FileSpec: kind json; every key declared (role statistic unless named). Content:
- `control_targets.bins`: `["<=10", "11-50", "51-200", "201-600", ">600"]` (role design);
- `control_targets.<kind>` for response and baseline, lists over the bins: `sets`, `tests` (control rows with a finite
  log10_p), `at_cut` (control rows with log10_p <= log10_p_cut of the kind's `lowcount` family), `rate` = at_cut /
  tests, `partner_tests`, `partner_at_cut`, `partner_rate` (the same counts over the role-0/1 rows of the same sets),
  `nonspecific_share` = rate / partner_rate (null when partner_rate is 0);
- `random_sets.<kind>` for the four kinds: `sets`, `tests`, `at_cut` (random-set tests with log10_p <= the `lowcount`
  family's cut), `rate_per_test` = at_cut / tests, `rate_per_set` = at_cut / sets, `upper_per_set` = Poisson 95 % upper
  bound of at_cut (`chi2.ppf(0.975, 2 (at_cut + 1)) / 2`) / sets, `lowcount_sets_tested`, `expected_at_cut` =
  rate_per_set x lowcount_sets_tested, `expected_at_cut_upper` = upper_per_set x lowcount_sets_tested.
Per low-count set and kind (columns of `line_sets.parquet`): `<k>_expected_at_cut = rate_per_test x <k>_n_tests`,
upper = Poisson upper bound of the random at_cut / random tests x `<k>_n_tests`, `<k>_false_share = min(1,
expected / <k>_n_at_cut)`, `<k>_false_share_upper = min(1, upper / <k>_n_at_cut)` (NaN when n_at_cut is 0). These
are numbers with their definitions; nothing changes a q, a row or an order.

### 2.11 Level pairs: `comparisons/level_covariates.npy`, `comparisons/level_pairs.parquet`

Covariates (phase G; DIRECTION-84 LABEL-FREE): B = log2(line_cpm + 1) (G x L). F = genes with `line_used` in every
line; when |F| >= LEVEL_PC_MIN_GENES, X = B[F] transposed (L x |F|), else every gene; columns centred, divided by their
SD (columns with SD 0 dropped); `numpy.linalg.svd(X, full_matrices=False)`; PCs = the first `min(LEVEL_PCS, rank(X) -
1)` left singular vectors, each with the sign that makes its largest abs entry positive (smallest line on ties). C =
[ones, PCs] (L x m float64), `k_cov = rank(C)`. No organ indicator and no label enters (DIRECTION-39, -84).
`level_covariates.npy`: float64, axes (`line`, `cov`), new axis `cov` (size `json:comparisons/info.json:level.
n_covariates`), role statistic.

Residuals: for each gene g, over its lines with `line_used[g, l]`: when their count n_g > rank(C[lines]), `Xres[g] =
B[g] - H B[g]` with `H = C_s pinv(C_s)` on those lines, NaN elsewhere; else a NaN row. `Yres[g]` the same from
`resp_mean[g]` over its finite lines; `Yres_unc[g]` from `resp_mean_uncorrected` (twin). Rows with one line mask share
one H. Written as `gene_line/level_x_resid.npy`, `level_y_resid.npy`, `level_y_resid_uncorrected.npy` (float32); the
float64 values in memory are used below.

Pairs (DIRECTION-87, -89): the rows of `relations/gene_relations.parquet` with col_a != col_b, symmetrised (both
orientations) and de-duplicated: the symmetric partner matrix (CSR). Directed rows (x, y) = its entries in CSR order,
which is (col_x, col_y) ascending; R2 rows (both orientations of every pair).

Per row (blocks of LEVEL_PAIR_BLOCK rows): lines m = finite `Xres[x]` and finite `Yres[y]`, `n = |m|`, `r` = Pearson
correlation over m (recentred on m), `dof = n - k_cov - 1`; when dof >= 1 and r finite: `r_c = clip(r, -R_CLIP,
R_CLIP)`, `T = r_c sqrt(dof / (1 - r_c^2))`, `log10_p_uncalibrated = (ln 2 + t.logsf(abs(T), dof)) / ln 10`; else NaN.
Calibration (D1 twin; DIRECTION-85): eligible rows = dof >= CAL_DOF_MIN and finite T; `rng =
default_rng(label_free_seed("comparisons.level_null", R2, n_eligible))`; `min(LEVEL_NULL_PAIRS, n_eligible)` eligible
positions drawn without replacement (sorted); per drawn row, Freedman-Lane: on its lines, `x = Xres[x, m]`, `y =
Yres[y, m] - mean`, LEVEL_NULL_PERMS permutations `x[argsort(rng.random((P, n)))]`, each residualised on C[m] and
centred, r, t with dof `n - rank(C[m]) - 1`; normal scores `zn = -ndtri_exp(t.logsf(abs(t), dof))`; `lambda =
max(1, percentile(zn, LEVEL_CAL_PCT) / norm.isf(0.005))` with at least LEVEL_CAL_MIN finite values, else 1. Then
`log10_p = common.log10_p_from_z(-ndtri_exp(t.logsf(abs(T), dof)) / lambda, "two")` when lambda > 1, else
log10_p_uncalibrated. `log10_q`: BH over every row with a finite log10_p (family `pairs`).

`log10_p_r_diff` and `kappa` (DIRECTION-87; REVIEW-DATA-DOCS-234): computed for the rows with `log10_q < log10(Q_CUT)`
and a finite r on the swapped row; NaN elsewhere. The statistic asks whether abs(r) exceeds abs(r_swapped) beyond what
the selection of the row at the family's BH cut gives: `r_cut` = the smallest abs(r) whose calibrated p reaches the
family's cut at the row's dof (`u = norm.isf(p_cut / 2) x lambda`, `t = t.isf(norm.sf(u), dof)`, `r_cut = t / sqrt(dof +
t^2)`); `rng = default_rng(label_free_seed("comparisons.level_r_diff", col_x, col_y))`; kappa = correlation of the
Fisher z of the forward and swapped r over LEVEL_DIR_BOOT bootstrap resamples of the L lines (`rng.integers(0, L,
(LEVEL_DIR_BOOT, L))`; NaN with fewer than half finite or a zero SD; 0 is used then); `d_obs = abs(r) - abs(r_swapped)`;
when d_obs <= 0, p = 1; else for each grid value rho of LEVEL_DIR_GRID, LEVEL_DIR_DRAWS draws of the forward Fisher z
from N(sign(r) atanh(rho), lambda / sqrt(max(dof - 1, 1))) truncated to abs >= atanh(r_cut) and of the swapped Fisher z
with correlation kappa (the e1e107c `_trunc_draws` construction), `p(rho) = (1 + #(abs(tanh zf) - abs(tanh zr) >=
d_obs)) / (1 + LEVEL_DIR_DRAWS)`; `log10_p_r_diff = log10(max over rho of p(rho))`. The count of rows computed (k of N)
is `info.json["level"]["rows_r_diff"]` of `rows_q_lt`. There is no boolean and no reading: the flag
`level_pair_abs_r_gt_swapped_p_lt` (section 5) marks rows by its rule.

Twins: `r_unadjusted` = correlation of B[x] (its line_used lines) and resp_mean[y] (finite lines) over the common
lines, `n_unadjusted`, `log10_p_unadjusted` from t with dof n_unadjusted - 2 (no covariates, no calibration);
`r_resp_uncorrected`, `log10_p_resp_uncorrected` = the main procedure with Yres_unc (same dof rule, same lambda).

Permuted-level control (DIRECTION-67 NUMBERS-ONLY): each gene's Xres values permuted among its finite lines (one
permutation per gene in col order, `rng = default_rng(label_free_seed("comparisons.level_ctrl", G, L))`) and
residualised again; the same r, T and calibrated log10_p for every row; `info.json["level"]["control_rows_at_cut"]` =
rows with log10_p <= the family's log10_p_cut.

`level_pairs.parquet` FileSpec: kind parquet; rows `""` (R2); keys (`col_x`, `col_y`); partition `col_x`; order
(`col_x`, `col_y`) asc. Definition: "one row per ordered relations pair: correlation over lines of the first gene's
covariate-adjusted baseline level with the second gene's covariate-adjusted response". New axis `cmp_level_pair`
(size `rows:comparisons/level_pairs.parquet`).

| column | dtype | role | definition |
|---|---|---|---|
| col_x | int32 | key_ref (gene) | the gene whose level is used |
| col_y | int32 | key_ref (gene) | the gene whose response (resp_mean) is used |
| n | int16 | statistic | lines with both residuals finite |
| dof | int16 | statistic | n - k_cov - 1 |
| r | float32 | statistic | Pearson r of Xres[x] and Yres[y] over those lines |
| T | float32 | statistic | r_c sqrt(dof / (1 - r_c^2)) |
| log10_p | float32 | statistic | calibrated two-sided p |
| log10_p_uncalibrated | float32 | twin (log10_p) | t-distribution p without the calibration factor |
| log10_q | float32 | statistic | BH over every row |
| r_swapped | float32 | statistic | r of the row (col_y, col_x) |
| r_unadjusted | float32 | twin (r) | r of B[x] and resp_mean[y] without covariates |
| n_unadjusted | int16 | statistic | lines of r_unadjusted |
| log10_p_unadjusted | float32 | twin (log10_p) | its t p with dof n_unadjusted - 2 |
| r_resp_uncorrected | float32 | twin (r) | r of Xres[x] and Yres_unc[y] |
| log10_p_resp_uncorrected | float32 | twin (log10_p) | its calibrated p |
| log10_p_r_diff | float32 | statistic | as above; NaN for rows not computed |
| kappa | float32 | statistic | as above; NaN for rows not computed |

### 2.12 Level and cells: `comparisons/level_dd/*.npy`

Every gene against every drug-dose (DIRECTION-68 UNCAP; e1e107c tested only 'variable' drug-doses). `Ar[d]` = DD_A[d]
residualised on C over its finite lines (NaN row when too few lines). Per block of LEVEL_GENE_BLOCK genes (fixed), with
masks `mx` (finite Xres), `ma` (finite Ar) and zero-filled values x0, a0, in float64: `nn = mx @ ma.T`, `sx = x0 @
ma.T`, `sa = mx @ a0.T`, `cov = x0 @ a0.T - sx sa / nn`, `vx = (x0^2) @ ma.T - sx^2 / nn`, `va = mx @ (a0^2).T -
sa^2 / nn`, `r = cov / sqrt(vx va)`, `n = nn`, dof = n - k_cov - 1, T and p as 2.11. Calibration (Freedman-Lane):
`rng = default_rng(label_free_seed("comparisons.level_dd_null", G, D))`; gene pool = genes with Xres finite in every
line when at least 20, else genes with a finite Xres; LEVEL_DD_NULL_GENES genes and LEVEL_DD_NULL_DD drug-doses (Ar
finite in every line) drawn without replacement; per gene LEVEL_DD_NULL_PERMS permutations of its zero-filled
residuals, residualised on C, centred, r with the centred Ar rows, t with dof L - k_cov - 1; lambda_dd as 2.11.
`log10_q` = BH over every finite test (family `all`); `log10_q_dd` = BH over the G tests of each drug-dose (the whole
log10_p array held as float32 for this pass, one column at a time). Twin `r_unadjusted`, `log10_p_unadjusted`: B[g]
over line_used lines with DD_A[d] over finite lines, dof n_u - 2 (n_u is reproducible from `gene_line/line_used.npy`
and DD_A; not stored). Control: the same tests with permuted Xres (`label_free_seed("comparisons.level_dd_ctrl", G,
D)`): `info.json["level_dd"]["control_at_cut_all"]` and `["control_at_cut_dd"]` (tests at or below the `all` cut and at
or below their drug-dose's cut).

| unit (file `level_dd/<unit>.npy`, axes gene, dd) | dtype | role | definition |
|---|---|---|---|
| r | float32 | statistic | Pearson r of Xres[g] and Ar[d] over the lines finite in both |
| n | int16 | statistic | those lines |
| log10_p | float32 | statistic | calibrated p (dof n - k_cov - 1) |
| log10_p_uncalibrated | float32 | twin (log10_p) | without the calibration factor |
| log10_q | float32 | statistic | BH over every test |
| log10_q_dd | float32 | statistic | BH over the drug-dose's tests |
| r_unadjusted | float32 | twin (r) | r of B[g] and DD_A[d] without covariates |
| log10_p_unadjusted | float32 | twin (log10_p) | its t p (dof n_u - 2) |

Not written: the same correlations with `DD_A_uncorrected` (568 MB at REAL_DIMS); they are reproducible from
`gene_line/level_x_resid.npy`, `level_covariates.npy` and `DD_A_uncorrected` by the formulas above (listed in
`info.json["not_written"]` with this reason).

### 2.13 `comparisons/genes.parquet`
FileSpec: kind parquet; rows `G`; keys (`col`); order `col` asc. Definition: "one row per gene token: its sides,
selection and correction counts, and the counts of its tests (DIRECTION-102)".

| column | dtype | role | definition |
|---|---|---|---|
| col | int32 | key (gene) | gene index |
| n_low_lines, n_other_lines, n_between_lines | int16 | statistic | lines with side 1 / 2 / 0 (2.2) |
| cset | int32 | key_ref (cset) | the low-count set the gene defines; -1 when n_low < 2 or n_other < 2 |
| selected_n | int32 | statistic | drug-doses with a finite DD_z (the N of the slot list) |
| selected_n_tied_beyond | int32 | tie | drug-doses after the K-th with its abs(DD_z) |
| n_lines_used | int16 | statistic | lines with line_used |
| n_slots_adj_0, n_slots_adj_1, n_slots_adj_2 | int8 | statistic | slots by adj_kind |
| level_x_lines, level_y_lines | int16 | statistic | finite entries of Xres[g], Yres[g] |
| response_n_tests_as_target, baseline_n_tests_as_target | int32 | statistic | low-count-family rows (roles 0, 1) with target = col and a finite T |
| response_n_q_lt_as_target, baseline_n_q_lt_as_target | int32 | statistic | of those, rows with log10_q < log10(Q_CUT) |
| response_best_log10_q_as_target, baseline_best_log10_q_as_target | float32 | statistic | smallest log10_q of those rows (NaN when none) |
| response_best_cset_as_target, baseline_best_cset_as_target | int32 | key_ref (cset) | the set of that row (smallest cset on ties; -1 when none) |
| level_pairs_x, level_pairs_q_lt_x | int32 | statistic | level_pairs rows with col_x = col (with a finite log10_p), and of those with log10_q < log10(Q_CUT) |
| level_pairs_y, level_pairs_q_lt_y | int32 | statistic | the same with col_y = col |
| level_dd_n_q_lt | int32 | statistic | drug-doses with level_dd log10_q < log10(Q_CUT) for the gene |

### 2.14 `comparisons/info.json`
FileSpec: kind json; every key path declared. Keys (role statistic unless named):
- `dims`: G, D, L, K, S0, n_random, n_control_sets, R_resp, R_base, R2 (row counts);
- `parameters` (role design): every Param of 1.4 with its value, `response_drugdoses_used`; `options` (role design):
  `response_drugdoses`;
- `flag_thresholds` (role flag): `flags.thresholds_in_effect("comparisons")`;
- `inputs_used`: per INPUTS key: path, shape or rows, the writing stage's version and finished time from its stamp;
- `line_wide`: n_dd_qualifying, n_drugs, sd, split_half_r, used (bool);
- `correction`: adj_kind counts (0, 1, 2), n_clipped_total;
- `sets`: lowcount, random, control, exact (sets enumerated), genes_defining (genes with cset >= 0);
- `families`: per file and family: m, log10_p_cut, n_q_lt (and the twin families);
- `level`: n_covariates, k_cov, pc_genes, pc_from_all_genes, lambda, null_values, share_null_p_lt_0_01,
  share_null_p_lt_0_001, rows, rows_tested, rows_q_lt, rows_r_diff, control_rows_at_cut;
- `level_dd`: lambda, null_values, share_null_p_lt_0_01, share_null_p_lt_0_001, tests, tests_q_lt,
  control_at_cut_all, control_at_cut_dd;
- `not_written`: unit names with the reason (2.12);
- `nan_counts`: per float unit of every written file, NaN, +inf, -inf counts;
- run facts (role run_fact, exact names): `minutes`, `phase_minutes.<phase>`, `peak_rss_mb`, `chunk_rows.<phase>`,
  `threads`.

### 2.15 `comparisons/README.md`
`schema.readme("comparisons")` (generated from the FileSpecs: files, columns, definitions, counts); `text_rule =
"exact"`. No hand-written text (DIRECTION-106).

### 2.16 `comparisons/flags/`
Written by `flags.write` from the masks of section 5; FileSpecs generated by `schema.load` from the registry. Dense
masks at REAL_DIMS: (gene, kslot) 0.6 MB; cset 0.02 MB; (cset, dd) 22.7 MB; cmp_resp_test and cmp_base_test 9.8 MB
each; cmp_level_pair 12.5 MB; (gene, dd) 71 MB; dd 1 KB; all below `storage_dense_max`. Record files only for the
cset- and dd-level entries (their fields); row-level flags carry no fields (their numbers are columns of the row).

---------------------------------------------------------------------------------------------------------------------

## 3. Memory, disk and `need()`

### 3.1 Memory per phase (holds at chunk 1; REAL_DIMS, K = 10, S0 = 20,000, R1 = 9,822,780, R2 = 12,542,600)

S0 (low-count sets), T_r (role-0/1 rows, the sum over low-count sets of their targets), R_c (control rows), R_x =
N_RANDOM x G (random-set rows), R1 = T_r + R_c + R_x, R2 (directed level pairs) are counted by `need()` from the
inputs when they exist (3.2). Every hold below is an array held at once at that phase's peak (lesson); I/O blocks of
one row (chunk 1) are negligible and listed for completeness.

| Phase | Holds (bytes) | GB |
|---|---|---|
| A selection | `selection` G K 20 (selected_dd, z, sign, adj arrays); `ref_members` D REF_MAX 20; `io_dd_row` G 4; `io_gene_cols` D 12 | 0.024 |
| B stream | `refv` D REF_MAX L 4; `selection`; `io_slab` D L 8 | 0.126 |
| C correction | `refv`; `REF` G K L 4; `partners_csr` (R2 + G) 8 + (G + 1) 8; `line_wide_rows` D L 8; `selection` | 0.353 |
| E set tests | `resp_adj`, `resp_z` 2 G K L 4; `gene_line` 4 G L 4 + 2 G L; `partners_csr`; `null_values` G PERMS 8 (a random set: every gene x 200 columns, corrected and twin); `null_sorted` 2 NULL_MAX 8; `block` RESP_BLOCK K (PERMS + 1) 16; `dd_inputs` 4 D L 4 | 0.550 |
| F families | `bh_sorted` 8 max(T_r, R_x, S0 D, N_RANDOM D); `row_flag_masks` 11 R1; `row_group` ROW_GROUP_ROWS x 143 | 0.439 |
| G pairs | `gene_line_f64` 5 G L 8; `partners_csr`; `pair_block` LEVEL_PAIR_BLOCK L 48; `bh_sorted` R2 8; `pair_flag_masks` 2 R2 | 0.472 |
| G level_dd | `bh_sorted` G D 8 (the `all` family; the later per-dd pass holds G D 4 + G 8, less); `level_dd_flag_mask` G D; `xres_f64` G L 8; `gene_block` LEVEL_GENE_BLOCK D 48; `ar` D L 8 | 0.678 |

`mem_need` = INTERPRETER_GB + the largest phase = 0.08 + 0.678 = 0.76 GB at REAL_DIMS. `mem_holds` lists the holds of
that phase by name; `notes` give the other phases' totals. The first attempt's failure (level pairs held whole: about
8 arrays x 18.4 M rows x 8 B with the relations of that run, while reporting 1.6 GB) is designed out: pairs are
processed in blocks into column temporaries and the only per-row hold is the 8 B/test BH copy (DIRECTION-64, -89,
-112).

### 3.2 `comparisons.need(dims, opts)`

```python
def need(dims, opts) -> common.Need
```
- K = min(opts.response_drugdoses or K_DD, D).
- Counts from inputs when the files exist under `opts.out`: S0, T_r and the targets per set from
  `atlas/effects/line_cpm.npy`, `atlas/effects/genes.parquet` and `relations/gene_relations.parquet` (the set
  definition of 2.5 run on the L x G array: about 1 s and 0.03 GB at REAL_DIMS); R2 = 2 x the de-duplicated unordered
  pairs of the relations file (read with `common.read_rows`, columns col_a, col_b). Otherwise estimates: S0 =
  round(0.319 G), T_r = 300 S0, R2 = 2 G min(top, G - 1) with top = `opts.relations_top` (space's option, default
  100; `all` = G - 1): the bound when no pair is listed from both ends; noted as estimates in `notes`. With
  `--relations-top all` R2 = G (G - 1) (3.9e9 at REAL_DIMS) and preflight refuses the run on memory and disk.
  Entries computed from estimates keep their estimate in `disk_bytes` and add an upper bound in `disk_bound` (R2
  with `top` from both ends, S0 = G for set counts; C3.1.5, CS2 as revised by FEASIBILITY-6), so the preflight peak
  counts them (refusal below the estimate peak, warning below the bound peak) and `test_scale` checks `measured <=
  disk_bound` for them.
- R_c = min(NULL_CONTROL_SETS, S0) x NULL_CONTROL_GENES; R_x = N_RANDOM G (0 when L < 4); S = S0 + N_RANDOM.
- `mem_holds`: the formulas of 3.1, the largest phase.
- `disk_bytes` (final files):

| entry | bytes | REAL_DIMS GB |
|---|---|---|
| `comparisons/slots/*.npy` (gene, kslot, line) | 4 x G K L 4 | 0.502 |
| `comparisons/slots/*.npy` (gene, kslot) | G K 20 | 0.013 |
| `comparisons/gene_line/*.npy` | G L 26 | 0.082 |
| `comparisons/set_tests_response.parquet` | R1 x BYTES_RESP_ROW (143) | 1.405 |
| `comparisons/set_tests_baseline.parquet` | R1 x BYTES_BASE_ROW (74) | 0.727 |
| `comparisons/set_tests_response_slots/z.npy` | R1 K 4 | 0.393 |
| `comparisons/set_tests_cells/*.npy` | S D 66 | 1.499 |
| `comparisons/set_tests_selectivity/*.npy` | S D 66 | 1.499 |
| `comparisons/level_pairs.parquet` | R2 x BYTES_PAIR_ROW (62) | 0.778 |
| `comparisons/level_dd/*.npy` | G D 30 | 2.130 |
| `comparisons/flags/*` | 10 R1 + 2 R2 + 2 S D + G D + G K + 3 S + D | 0.240 |
| `comparisons/{genes,lines,drugdoses,line_sets,set_overlaps}.parquet`, `controls.json`, `level_covariates.npy`, `info.json`, `README.md` | G 60 + S 400 + overlap rows 12 + D 60 + L 40 + 1 MB | 0.013 |

  Total at REAL_DIMS about 9.3 GB. The parquet bytes-per-row constants (`BYTES_RESP_ROW`, `BYTES_BASE_ROW`,
  `BYTES_PAIR_ROW`, module constants of comparisons used only by `need`) start at the raw column widths above and
  are calibrated once on the scale fixture (8.2 step 7), as tables did; overlap rows are estimated as 50 S0.
- `tmp_bytes`: `tmp:comparisons/_tmp/set_tests_response` R1 x 143 (1.405 GB), `tmp:comparisons/_tmp/
  set_tests_baseline` R1 x 74 (0.727 GB), `tmp:comparisons/_tmp/level_pairs` R2 x 62 (0.778 GB); they do not coexist
  (each folder is deleted after its parquet file is written), so the temporary peak is 1.405 GB. The `.tmp` of a final
  file becomes that file and is not counted again.
- `notes`: the phase totals, the estimates used, `response_drugdoses` and its effect ("all" at REAL_DIMS: about 14 GB
  per G x D x L float32 array).

---------------------------------------------------------------------------------------------------------------------

## 4. Windows hazards (designed in)

- No memory map is kept on any large file (2.1, I/O): reads are `np.fromfile` blocks, writes are `file.write` blocks;
  small inputs read with `mmap_mode="r"` are sliced, copied and closed with `common.close_memmap` before the next
  phase (DIRECTION-17). So no replace or delete of a comparisons file, or of an input by a rerun, meets a live map.
- Every final file is written as `<rel>.tmp` and replaced with `common.replace_file` (retries on Windows sharing
  violations); temporaries under `comparisons/_tmp/` are closed before deletion and deleted with `common.remove_file`
  in `finally` blocks; a folder holding only `__pycache__` or nothing counts as absent (lesson).
- Paths are built with `os.path.join` from OUT-relative names of INPUTS and FileSpecs; no path from another machine is
  read (comparisons reads no `file_index.json`); comparisons_view caches by `os.path.normcase(os.path.realpath(out))`.
- The peak RSS of the run is `common.peak_rss_mb()` (psutil or resource), the same meter for every stage; no write to
  `/proc/self/clear_refs` (DIRECTION-110).
- Threads: the 4 workers share no file handle; one writer thread owns each output file.
- Text files (README, JSON) are written with `encoding="utf-8"` and `\n` line ends through the common writers.

---------------------------------------------------------------------------------------------------------------------

## 5. Flags (registry part `tahoemap/data/flags/comparisons.json`)

Flag functions (`FLAG_FUNCTIONS`): `tahoemap.comparisons.flag_slots`, `flag_resp_tests`, `flag_base_tests`,
`flag_sets`, `flag_dd_tests`, `flag_drugdoses`, `flag_lines`, `flag_level_pairs`, `flag_level_dd`. They are the only
functions of the package that call `flags.threshold`, `flags.read_mask` or `flags.ids_column`; each takes finished
numbers and returns masks, record fields and tallies; `flags.write` applies the test modes. They run as soon as their
inputs are final (the row-level ones per row group in phases F and G, the others in phase I), and nothing they return
enters a number, a row or an order (A3). Every e1e107c alert / note / caveat / support text, `reason_tier`,
`tier_columns`, `has_artifact` and the 'artifact flags' text are gone (DIRECTION-77, -83).

| # | id | level | function | rule (thresholds in braces) | e1e107c source |
|---|---|---|---|---|---|
| F1 | `slot_pooled_z_zero_or_nan` | gene, kslot | flag_slots | selected_dd >= 0 and (selected_z == 0 or selected_z is NaN) | sign +1 for z = 0 (DIRECTION-27) |
| F2 | `resp_test_ref_ratio_outside` | cmp_resp_test | flag_resp_tests | ref_ratio_best < {ratio_low} or ref_ratio_best > {ratio_high} | literal 0.8 / 1.25 (DIRECTION-76) |
| F3 | `resp_test_uncorrected_share_ge` | cmp_resp_test | flag_resp_tests | sh_none >= {share_min} | UNCHECKED_MAX |
| F4 | `resp_test_linewide_share_ge` | cmp_resp_test | flag_resp_tests | n_carry_line > 0 and sh_line >= {share_min} | literal 0.5 |
| F5 | `resp_test_raw_share_lt` | cmp_resp_test | flag_resp_tests | raw_share < {share_max} | RAW_SHARE_MIN |
| F6 | `resp_test_flagged_dd_share_ge` | cmp_resp_test | flag_resp_tests | flagged_dd_share >= {share_min} | NOTE_ART_SHARE (DIRECTION-77) |
| F7 | `resp_test_opposite_share_ge` | cmp_resp_test | flag_resp_tests | opp_share >= {share_min} | BOTH_WAYS_A |
| F8 | `resp_test_rise_share_between` | cmp_resp_test | flag_resp_tests | rise_share >= {mixed} and rise_share <= 1 - {mixed} | MIXED |
| F9 | `resp_test_base_diff_ge` | cmp_resp_test | flag_resp_tests | z2_signed_sum > 0 and base_D >= {log2_min} | BASE_LOW |
| F10 | `resp_test_lines_used_share_lt` | cmp_resp_test | flag_resp_tests | n_low_used < {used_frac} x n_low or n_other_used < {used_frac} x n_other | NOTE_MEASURED_FRAC |
| F11 | `resp_test_side_lines_lt` | cmp_resp_test | flag_resp_tests | n_low_used < {n_min} or n_other_used < {n_min} | MIN_SIDE (DIRECTION-58) |
| F12 | `base_test_target_low_share_gt` | cmp_base_test | flag_base_tests | n_low_target_low > {share_max} x n_low_used | BASE_ABSENT_A (DIRECTION-80) |
| F13 | `set_overlapping_sets_gt` | cset | flag_sets | n_overlap_sets > {n_max} | NOTE_COABSENT_SETS (DIRECTION-55) |
| F14 | `set_level_ratio_gt` | cset | flag_sets | level_ratio > {ratio_max} | literal 0.15 (DIRECTION-53) |
| F15 | `set_side_lines_lt` | cset | flag_sets | n_low < {n_min} or n_other < {n_min} | MIN_SIDE |
| F16 | `cells_test_side_lines_lt` | cset, dd | flag_dd_tests | n_low_used < {n_min} or n_other_used < {n_min} (set_tests_cells) | MIN_SIDE |
| F17 | `sel_test_side_lines_lt` | cset, dd | flag_dd_tests | the same on set_tests_selectivity | MIN_SIDE |
| F18 | `dd_cells_var_p_ge` | dd | flag_drugdoses | log10_p_cells_var >= log10({p_min}) | VAR_P (DIRECTION-68) |
| F19 | `level_pair_n_lt` | cmp_level_pair | flag_level_pairs | n < {n_min} | LEVEL_MIN_LINES |
| F20 | `level_pair_abs_r_gt_swapped_p_lt` | cmp_level_pair | flag_level_pairs | abs(r) > abs(r_swapped) and log10_p_r_diff < log10({p_max}) | LEVEL_DIR_P, direction_clear (DIRECTION-87) |
| F21 | `level_dd_n_lt` | gene, dd | flag_level_dd | n < {n_min} | LEVEL_MIN_LINES |

NaN compares False in every rule. Tallies computed inside the flag functions (role flag_tally): `flagged_dd_share`
(set_tests_response, F6's input: the dd-level registry flags of core and tables read with `flags.read_mask`),
`line_sets.n_low_lines_cells_flagged` / `n_other_lines_cells_flagged` (`flag_sets`), `drugdoses.n_sel_lines`
(`flag_drugdoses`), the `flags` id columns of lines (`flag_lines`), drugdoses and line_sets, and
`info.json["flag_tallies"][id]` (n_set, n_positions). The e1e107c thresholds without a flag here: NOTE_TI_SHARE (xref
suite list), NOTE_WITHIN_ORGAN_FRAC, NOTE_NOT_EXPRESSED_FRAC, HYPERMUT_MIN_GENES, JACCARD_CO for genotype groups
(genotype part), MEASURED_A, FALSE_SHARE_ALERT, Q_A, FULL_SIDE (only grade rules; gone).

Registry part (exact content):
```json
{"part": "comparisons", "flags": [
 {"id": "slot_pooled_z_zero_or_nan", "level": ["gene", "kslot"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_slots",
  "rule": "selected_dd >= 0 and (selected_z == 0 or selected_z is NaN)",
  "definition": "the pooled z of the selected drug-dose is 0 or not finite; its per-line z are used with orientation +1",
  "inputs": ["comparisons/slots/selected_dd.npy", "comparisons/slots/selected_z.npy"], "thresholds": {}, "fields": {},
  "template": "pooled z of the selected drug-dose is 0 or NaN; orientation +1 used"},
 {"id": "resp_test_ref_ratio_outside", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "ref_ratio_best < {ratio_low} or ref_ratio_best > {ratio_high}",
  "definition": "at the slot with the largest same-direction z, the mean correction factor s of the low side over that of the other side is outside the interval",
  "inputs": ["comparisons/set_tests_response.parquet:ref_ratio_best"],
  "thresholds": {"ratio_low": {"value": 0.8, "option": null, "unit": "ratio", "definition": "lower end of the interval"},
                 "ratio_high": {"value": 1.25, "option": null, "unit": "ratio", "definition": "upper end of the interval"}},
  "fields": {}, "template": "s ratio (low side / other side) at the best slot outside [{ratio_low}, {ratio_high}]"},
 {"id": "resp_test_uncorrected_share_ge", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "sh_none >= {share_min}",
  "definition": "share of the same-direction z^2 from slots with no global-sensitivity correction (adj_kind 0) is at least share_min",
  "inputs": ["comparisons/set_tests_response.parquet:sh_none"],
  "thresholds": {"share_min": {"value": 0.5, "option": null, "unit": "share", "definition": "share at or above which the flag is set"}},
  "fields": {}, "template": "share of z^2 from uncorrected slots >= {share_min}"},
 {"id": "resp_test_linewide_share_ge", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "n_carry_line > 0 and sh_line >= {share_min}",
  "definition": "share of the same-direction z^2 from slots corrected by the line-wide responsiveness only (adj_kind 1) is at least share_min",
  "inputs": ["comparisons/set_tests_response.parquet:sh_line", "comparisons/set_tests_response.parquet:n_carry_line"],
  "thresholds": {"share_min": {"value": 0.5, "option": null, "unit": "share", "definition": "share at or above which the flag is set"}},
  "fields": {}, "template": "share of z^2 from line-wide-corrected slots >= {share_min}"},
 {"id": "resp_test_raw_share_lt", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "raw_share < {share_max}",
  "definition": "same-direction z^2 without the correction over the same with it is below share_max",
  "inputs": ["comparisons/set_tests_response.parquet:raw_share"],
  "thresholds": {"share_max": {"value": 0.25, "option": null, "unit": "ratio", "definition": "ratio below which the flag is set"}},
  "fields": {}, "template": "uncorrected / corrected z^2 < {share_max}"},
 {"id": "resp_test_flagged_dd_share_ge", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "flagged_dd_share >= {share_min}",
  "definition": "share of the same-direction z^2 from slots whose drug-dose carries at least one dd-level registry flag of core or tables",
  "inputs": ["comparisons/set_tests_response.parquet:flagged_dd_share"],
  "thresholds": {"share_min": {"value": 0.5, "option": null, "unit": "share", "definition": "share at or above which the flag is set"}},
  "fields": {}, "template": "share of z^2 from flagged drug-doses >= {share_min}"},
 {"id": "resp_test_opposite_share_ge", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "opp_share >= {share_min}",
  "definition": "share of z^2 from slots whose contrast sign is opposite to the sign of the signed sum",
  "inputs": ["comparisons/set_tests_response.parquet:opp_share"],
  "thresholds": {"share_min": {"value": 0.5, "option": null, "unit": "share", "definition": "share at or above which the flag is set"}},
  "fields": {}, "template": "share of z^2 with the opposite sign >= {share_min}"},
 {"id": "resp_test_rise_share_between", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "rise_share >= {mixed} and rise_share <= 1 - {mixed}",
  "definition": "share of the same-direction z^2 from slots with a positive pooled z lies between mixed and 1 - mixed",
  "inputs": ["comparisons/set_tests_response.parquet:rise_share"],
  "thresholds": {"mixed": {"value": 0.25, "option": null, "unit": "share", "definition": "distance of the interval from 0 and 1"}},
  "fields": {}, "template": "share of z^2 at slots with positive pooled z within [{mixed}, 1 - {mixed}]"},
 {"id": "resp_test_base_diff_ge", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "z2_signed_sum > 0 and base_D >= {log2_min}",
  "definition": "the signed sum is positive and the target's baseline log2 level is at least log2_min higher on the other side than on the low side",
  "inputs": ["comparisons/set_tests_response.parquet:z2_signed_sum", "comparisons/set_tests_response.parquet:base_D"],
  "thresholds": {"log2_min": {"value": 1.0, "option": null, "unit": "log2", "definition": "baseline contrast at or above which the flag is set"}},
  "fields": {}, "template": "signed sum > 0 and baseline contrast >= {log2_min} log2"},
 {"id": "resp_test_lines_used_share_lt", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "n_low_used < {used_frac} * n_low or n_other_used < {used_frac} * n_other",
  "definition": "the target's used lines on a side are fewer than used_frac of the side's lines",
  "inputs": ["comparisons/set_tests_response.parquet:n_low_used", "comparisons/set_tests_response.parquet:n_other_used", "comparisons/line_sets.parquet:n_low", "comparisons/line_sets.parquet:n_other"],
  "thresholds": {"used_frac": {"value": 0.75, "option": null, "unit": "fraction", "definition": "fraction of a side's lines below which the flag is set"}},
  "fields": {}, "template": "used lines < {used_frac} x the side's lines on a side"},
 {"id": "resp_test_side_lines_lt", "level": ["cmp_resp_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_resp_tests",
  "rule": "n_low_used < {n_min} or n_other_used < {n_min}",
  "definition": "fewer than n_min used lines on a side",
  "inputs": ["comparisons/set_tests_response.parquet:n_low_used", "comparisons/set_tests_response.parquet:n_other_used"],
  "thresholds": {"n_min": {"value": 3, "option": null, "unit": "lines", "definition": "lines per side below which the flag is set"}},
  "fields": {}, "template": "fewer than {n_min} used lines on a side"},
 {"id": "base_test_target_low_share_gt", "level": ["cmp_base_test"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_base_tests",
  "rule": "n_low_target_low > {share_max} * n_low_used",
  "definition": "the target itself is a low-count line in more than share_max of the set's low-side lines",
  "inputs": ["comparisons/set_tests_baseline.parquet:n_low_target_low", "comparisons/set_tests_baseline.parquet:n_low_used"],
  "thresholds": {"share_max": {"value": 0.25, "option": null, "unit": "share", "definition": "share above which the flag is set"}},
  "fields": {}, "template": "target low in > {share_max} of the low-side lines"},
 {"id": "set_overlapping_sets_gt", "level": ["cset"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_sets",
  "rule": "n_overlap_sets > {n_max}",
  "definition": "more than n_max other low-count sets overlap the set (jaccard of low sides >= JACCARD_CO)",
  "inputs": ["comparisons/line_sets.parquet:n_overlap_sets"],
  "thresholds": {"n_max": {"value": 10, "option": null, "unit": "sets", "definition": "overlapping sets above which the flag is set"}},
  "fields": {"n_overlap_sets": {"dtype": "int32", "definition": "overlapping low-count sets"}},
  "template": "{n_overlap_sets} overlapping low-count sets > {n_max}"},
 {"id": "set_level_ratio_gt", "level": ["cset"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_sets",
  "rule": "level_ratio > {ratio_max}",
  "definition": "median over the low-side lines of the genes' mean line CPM over their mean pooled CPM exceeds ratio_max",
  "inputs": ["comparisons/line_sets.parquet:level_ratio"],
  "thresholds": {"ratio_max": {"value": 0.15, "option": null, "unit": "ratio", "definition": "ratio above which the flag is set"}},
  "fields": {"level_ratio": {"dtype": "float32", "definition": "the set's level_ratio"}},
  "template": "level ratio {level_ratio:.3f} > {ratio_max}"},
 {"id": "set_side_lines_lt", "level": ["cset"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_sets",
  "rule": "n_low < {n_min} or n_other < {n_min}",
  "definition": "fewer than n_min lines on a side of the set",
  "inputs": ["comparisons/line_sets.parquet:n_low", "comparisons/line_sets.parquet:n_other"],
  "thresholds": {"n_min": {"value": 3, "option": null, "unit": "lines", "definition": "lines per side below which the flag is set"}},
  "fields": {"n_low": {"dtype": "int16", "definition": "low-side lines"}, "n_other": {"dtype": "int16", "definition": "other-side lines"}},
  "template": "{n_low} low-side and {n_other} other-side lines; flag rule < {n_min}"},
 {"id": "cells_test_side_lines_lt", "level": ["cset", "dd"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_dd_tests",
  "rule": "n_low_used < {n_min} or n_other_used < {n_min}",
  "definition": "fewer than n_min lines with a finite DD_A on a side",
  "inputs": ["comparisons/set_tests_cells/n_low_used.npy", "comparisons/set_tests_cells/n_other_used.npy"],
  "thresholds": {"n_min": {"value": 3, "option": null, "unit": "lines", "definition": "lines per side below which the flag is set"}},
  "fields": {}, "template": "fewer than {n_min} lines with a cell value on a side"},
 {"id": "sel_test_side_lines_lt", "level": ["cset", "dd"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_dd_tests",
  "rule": "n_low_used < {n_min} or n_other_used < {n_min}",
  "definition": "fewer than n_min lines with a finite rel_log2 on a side",
  "inputs": ["comparisons/set_tests_selectivity/n_low_used.npy", "comparisons/set_tests_selectivity/n_other_used.npy"],
  "thresholds": {"n_min": {"value": 3, "option": null, "unit": "lines", "definition": "lines per side below which the flag is set"}},
  "fields": {}, "template": "fewer than {n_min} lines with a rel_log2 value on a side"},
 {"id": "dd_cells_var_p_ge", "level": ["dd"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_drugdoses",
  "rule": "log10_p_cells_var >= log10({p_min})",
  "definition": "chi-square p of the sum of DD_Az^2 over lines is at least p_min",
  "inputs": ["comparisons/drugdoses.parquet:log10_p_cells_var"],
  "thresholds": {"p_min": {"value": 0.05, "option": null, "unit": "p", "definition": "p at or above which the flag is set"}},
  "fields": {"log10_p_cells_var": {"dtype": "float32", "definition": "log10 chi-square p"}},
  "template": "log10 p of the cell-number chi-square {log10_p_cells_var:.2f} >= log10({p_min})"},
 {"id": "level_pair_n_lt", "level": ["cmp_level_pair"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_level_pairs",
  "rule": "n < {n_min}", "definition": "fewer than n_min lines with both residuals",
  "inputs": ["comparisons/level_pairs.parquet:n"],
  "thresholds": {"n_min": {"value": 8, "option": null, "unit": "lines", "definition": "lines below which the flag is set"}},
  "fields": {}, "template": "fewer than {n_min} lines in the correlation"},
 {"id": "level_pair_abs_r_gt_swapped_p_lt", "level": ["cmp_level_pair"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_level_pairs",
  "rule": "abs(r) > abs(r_swapped) and log10_p_r_diff < log10({p_max})",
  "definition": "abs(r) exceeds abs(r) of the swapped pair and the selection-aware p of that difference is below p_max",
  "inputs": ["comparisons/level_pairs.parquet:r", "comparisons/level_pairs.parquet:r_swapped", "comparisons/level_pairs.parquet:log10_p_r_diff"],
  "thresholds": {"p_max": {"value": 0.05, "option": null, "unit": "p", "definition": "p below which the flag is set"}},
  "fields": {}, "template": "abs(r) > abs(r swapped) with p_r_diff < {p_max}"},
 {"id": "level_dd_n_lt", "level": ["gene", "dd"], "stage": "comparisons", "source": "numeric",
  "function": "tahoemap.comparisons.flag_level_dd",
  "rule": "n < {n_min}", "definition": "fewer than n_min lines with both residuals",
  "inputs": ["comparisons/level_dd/n.npy"],
  "thresholds": {"n_min": {"value": 8, "option": null, "unit": "lines", "definition": "lines below which the flag is set"}},
  "fields": {}, "template": "fewer than {n_min} lines in the correlation"}
]}
```
`docs/flags/comparisons.md` = `flags.doc_markdown("comparisons")` exactly.

---------------------------------------------------------------------------------------------------------------------

## 6. `comparisons_view` and the legacy direction modules

### 6.1 `tahoemap/comparisons_view.py` (new; non-numeric; D3 reader of comparisons for every surface)

```python
CONTRACT = "2.0.0"
KINDS = ("response", "baseline", "cells", "selectivity", "level_pairs", "level_dd")
@dataclass
class View:
    out: str; info: dict; n_sets: int; n_lowcount: int
def load(out: str) -> View | None          # None when comparisons/info.json is absent or the stage stamp is missing
def gene_rows(out: str, col: int, kind: str, as_: str = "target", n: int | None = None) -> tuple[pd.DataFrame, int]
    # as_: "target" (rows with target == col), "set_gene" (rows of the set the gene defines), "x" / "y" (level pairs)
def set_rows(out: str, cset: int, kind: str, n: int | None = None) -> tuple[pd.DataFrame, int]
def dd_rows(out: str, dd: int, kind: str, n: int | None = None) -> tuple[pd.DataFrame, int]
    # kind: cells, selectivity, level_dd
def line_rows(out: str, line: int, n: int | None = None) -> tuple[pd.DataFrame, int]
    # the sets with the line on a side
def pair_rows(out: str, col_a: int, col_b: int) -> pd.DataFrame   # level_pairs rows of both orientations, and the
                                                                   # response / baseline rows linking the two genes
def row_text(row, kind: str, labels: "keys label maps") -> str    # numbers-only text of one row
def block_text(out: str, entity: str, key: int, n: int = 20) -> list[str]   # a section: heading, "k of N", rows
def dossier_section(out: str, entity: str, key: int, n: int = 20) -> list[str]   # what surfaces.build calls
```
- Order of every list (the declared order; DIRECTION-101, REVIEW-DATA-DOCS-96): `log10_q` ascending (NaN last), then
  `log10_p` ascending, then the row keys ascending; the first n rows are shown (`common.cap_rows`) with
  `common.k_of_n(k, N, path)` naming the file that holds all N (REVIEW-DATA-DOCS-97); no row is added, dropped or
  moved because of a flag or a q value.
- Reads: `common.read_rows` (row groups by `keys=` on the partition key `cset` or `col_x`; columns asked plus keys;
  lesson); a look-up by target reads the `cset` and `target` columns (8 B per row, about 79 MB at REAL_DIMS) and then
  the row groups of the matching sets with `keys=`; arrays by `comparisons._NpyBlockReader` rows. Labels (symbols, drug
  and dose labels, cell_line_id) come from `keys.read` only, keyed by index; a gene with several symbols, or a symbol of
  several tokens, is resolved by the caller to keys before the call (no name rule here).
- Row texts hold numbers and their names only, e.g. response: `set 812 (lines 3 low / 41 other; genes MTAP, CDKN2A:
  2 of 2) | target CDKN2B (partner) | D -1.204 (uncorrected -1.377) | T 6.81 | q 3e-07 (uncorrected 2e-08) | lines
  3/39`; level pair: `level of X with response of Y: r 0.52 (n 48, dof 44) | q 2e-04 | r swapped 0.18 | p_r_diff
  0.03`. Flags of the row are appended as `flags.render` texts. No arrow, sign word, grade, reading or verdict
  (A5, D2; REVIEW-DATA-DOCS-94, -95, -134, -203).
- `block_text` / `dossier_section` for entity gene: (1) the set the gene defines (sizes, genes k of N) and its rows
  by kind (top n), (2) its rows as a target (top n per kind), (3) its level pairs as x and as y (top n), (4) its
  level_dd rows (top n); for dd: its cells and selectivity rows and level_dd rows; for line: the sets with the line
  on each side (counts and top n by size); every block starts with `common.k_of_n`. Random and control rows are
  shown only in a block of their own headed by their family name.
- Volatile values: none (it reads finished files).

### 6.2 The legacy modules (brief 3.5 lesson)
- `tahoemap/direction.py` and `tahoemap/direction_view.py` are not edited (explorer-export owns them and deletes them
  in round 8). Their import-time dependencies must stay importable until then: `common` deprecated names (`ARROW`,
  `ARROW_ASCII`, `ALERT`, `ALERT_ASCII`, `Q_ZERO`, `cap_keep`, `has_artifact`, `stable_seed`; contract 3.7, deleted by
  `contract--final` in round 9), `tlib`, `tensor.AMB_FRAC` (core), `mechanisms.SALT_WORDS` and
  `mechanisms.molecule_key` (xref, same round: spec input in section 9.3). `test_comparisons.legacy_imports` imports
  `tahoemap.direction`, `tahoemap.direction_view`, `tahoemap.vault`, `tahoemap.html_map`, `tahoemap.query`,
  `tahoemap.validate`, `tahoemap.explorer` and fails on an ImportError; it also resolves every name the two legacy
  modules import (`from .common import folder, has_artifact, log, replace_file, stable_seed, stamp_stage, write_json,
  write_parquet`, `from .mechanisms import SALT_WORDS, molecule_key`, `from .tensor import AMB_FRAC`, `tlib`).
  FEASIBILITY-2 (a): the module list is a tuple, and each module is imported with `importlib.import_module(name)`;
  `tahoemap.direction` and `tahoemap.direction_view` (and the name checks of their imports) are imported only while
  `"explorer-data" not in schema.landed_packages()`; after that the check reports SKIP "direction modules deleted by
  explorer-data" (not required). Request `explorer-export--1` is not needed and is not filed.
- Once `tahoemap/comparisons.py` exists, `common.active_stages()` runs `comparisons` instead of `direction`
  (contract 2.1); a fresh run has no `direction/` folder; `direction_view.load(out)` returns None there (it checks
  `direction/edges.parquet`); the unconverted vault, map, look-ups and explorer then show no direction rows. An old
  OUT that still holds `direction/` keeps it (comparisons deletes nothing outside `comparisons/`); its rows are those
  of the old run and the legacy surfaces may show them until they convert (vault round 6, map and look-ups round 7,
  explorer round 8). `test_comparisons.legacy_without_direction` runs `tahoe run --from comparisons` on the fixture
  (vault, map and explorer stages included, legacy) and `tahoe gene <planted gene>` and checks that each finishes
  with no direction rows and no traceback.
- `cli` `duplicate` hard-links the numeric folders; `HARDLINK_DIRS` is computed from `active_stages()` and names
  `comparisons` (C2, applied in contract 3.6; request `comparisons--1` folded in).

---------------------------------------------------------------------------------------------------------------------

## 7. Analysis description (for `docs/comparisons.md` and the docs package)

`docs/comparisons.md` (owned by comparisons; replaces `docs/direction.md`, which is deleted) consists of the paragraphs
below, then a link to `comparisons/README.md` (the generated column list) and to `docs/flags/comparisons.md`. The docs
package replaces its direction text with the same paragraphs or a short form of them (request `comparisons--2`,
section 9.3). The text holds definitions and numbers only; where a page shows a parameter it prints the value from
`comparisons/info.json["parameters"]` (defaults below).

**The comparisons stage.** The comparisons stage compares groups of cell lines and correlates per-line values over
lines. It reads the outputs of the effects, tensor, tables and relations stages and writes every test it computes:
its contrast or correlation, the standardised statistic, p and BH q as log10 values, the number of lines used on each
side, and the same numbers computed without each correction (the twins). Groups of lines are defined from the counts
only; no genotype record, organ, drug annotation or gene name enters any number. Comparisons of genotype groups,
organ strata and drug-target classes are cross-references, written by the xref layer with the same test
(`comparisons.test_groups`).

**Low-count line sets.** For a gene token, a line is on the low side when the token's CPM in the line is below
LOW_FRAC (0.25) x its pooled CPM, and on the other side when it is not low and its CPM is at least OTHER_MEDIAN_FRAC
(0.25) x the token's median line CPM; the remaining lines take no part. A token with at least 2 lines on each side
defines a line set; tokens with the same two sides share one set, which lists all of them (`genes`).
`comparisons/line_sets.parquet` gives each set's sides as lists of line keys, their sizes, the number of other sets
whose low sides overlap (Jaccard index of the low sides at least JACCARD_CO, 0.5) and the per-kind counts;
`set_overlaps.parquet` lists every overlapping pair.

**Per-line responses.** For each gene token the K drug-doses with the largest abs(pooled z) are selected (K = 10 by
default, `--response-drugdoses`; ties by drug-dose key; `slots/selected_dd.npy`, with N, the drug-doses with a
value). The token's per-line z at a selected drug-dose, multiplied by the sign of its pooled z (+1 when the pooled z
is 0) and clipped at +-Z_CLIP (10), is its per-line response there (`slots/resp_z.npy`; `resp_z_unclipped.npy` and
`n_clipped.npy` are kept).

**Global-sensitivity correction.** For each drug-dose a reference of up to REF_MAX (500) genes (core's call is not 0,
or abs(pooled z) >= Z_SIG, 3; by abs(pooled z), ties by gene key) gives per line the mean oriented per-line z of the
reference members, leaving out the gene and its relations partners. The ratio s of that line mean to its mean over
lines is the line's relative response to the drug-dose; b x (s - 1), with b the gene's mean response over lines, is
subtracted from the gene's per-line response (`slots/resp_adj.npy`). When a drug-dose's own reference does not meet
REF_MEAN_MIN and REF_OWN_SHARE, the line-wide responsiveness is used instead (the median over drug-doses with at least
REF_LINE_GENES reference members, used only with at least REF_LINE_DD drug-doses of REF_LINE_DRUGS drugs and a
split-half r of at least REF_LINE_R between the two halves of the drugs, or an SD over lines below REF_LINE_SD);
otherwise the response is not corrected. `slots/adj_kind.npy` records which (2 own reference, 1 line-wide, 0 none);
`adj_rbar`, `adj_b` and `resp_s` give the numbers. Every test on responses is also computed on the uncorrected
responses (`D_uncorrected`, `T_uncorrected`, `log10_p_uncorrected`, `log10_q_uncorrected`).

**The set test.** For a line set and one value per line, the contrast D is the mean over the other side minus the
mean over the low side, over the lines with a value; t uses the pooled within-side variance, floored at VAR_FLOOR
(0.1) x the variance over the used lines, and is converted to a signed z (`z^2 = (nu - 0.5) ln(1 + t^2 / nu)`). The
values tested are: a target gene's responses at its K drug-doses (statistic: the sum of z^2 over the K slots; upper
tail), its baseline level log2(CPM + 1), a drug-dose's cell number DD_A, and a drug-dose's per-line response count
rel_log2 of the tables stage (two-sided). The statistic is standardised by its mean and SD over arrangements of the
side labels: every arrangement when there are at most PERMS + 1 (201), else PERMS random arrangements drawn with a
seed made from the set key and the side sizes; the observed arrangement is not among the random ones. T is divided by
the set's inflation factor lambda (interquartile range of the observed T over that of the permutation values, at
least 1; `T_unscaled` keeps T before the division). p comes from the permutation values of every target of the set
pooled (`log10_p_empirical`), with a generalised-Pareto tail fitted to the TAIL_N largest values where fewer than
TAIL_MIN_COUNT values reach T (`log10_p_pooled`). Where the target's own permutations give significantly more values
at or above T than the pooled p predicts (binomial p below OWN_ALPHA), or the target's values take few distinct
values or arrangements, the larger of the pooled and the own permutation p is used (`own_used`, `log10_p_own`); with
few arrangements p is at least 1 / (number of arrangements). Each of these p values is written.

**Families and q.** BH q is computed per family: the partner and own-gene targets of the low-count sets, the control
targets, the random sets; for cells and selectivity, every (set, drug-dose) cell of the low-count sets, and of the
random sets; every directed level pair; every (gene, drug-dose) level test, and the tests of each drug-dose.
`log10_q_set` is BH within one set's rows. No test leaves a family because of its q, its side sizes or a flag. Counts
of tests with q below Q_CUT (0.10) are columns (per set, per gene, per drug-dose); the cut changes no row and no
order.

**Random sets and control targets.** N_RANDOM (60) random line sets take the side sizes of low-count sets spread over
the size range; each is the first of RANDOM_DRAWS draws (seeded by the sizes) whose low side has abs(phi) below
RANDOM_PHI_MAX (0.5) with every low-count set of at least RANDOM_REF_SIDE lines per side. They are tested on every gene
and every drug-dose. Their rate of tests at the family's BH cut gives, per low-count set and kind, the expected count
at the cut and a false share with a Poisson 95 % upper bound (`line_sets.parquet`, `controls.json`). Control targets:
for up to NULL_CONTROL_SETS (200) low-count sets spread over five overlap bins, about NULL_CONTROL_GENES (300) genes
that are neither genes of the set nor partners of them, matched to the set's targets by deciles of pooled CPM, are
tested like partners in their own family; `controls.json` gives their rate at the cut beside the partners' rate.

**Level pairs.** For every pair of the relations stage in both orientations (x, y): the Pearson r over lines of x's
baseline level log2(CPM + 1) and y's mean response over its K slots, both residualised on an intercept and the first
LEVEL_PCS (3) principal components of the baseline levels (no organ or label covariate). p from t with n - k_cov - 1
degrees of freedom, divided by a calibration factor of at least 1 estimated by Freedman-Lane permutations of sampled
pairs (`log10_p_uncalibrated` keeps p without it). `r_swapped` is r of the row (y, x). For rows below the family's BH
cut, `log10_p_r_diff` is the p of abs(r) - abs(r_swapped) when both correlations are drawn from a common strength
truncated at the selection threshold (the largest p over a grid of strengths). Twins: r without covariates
(`r_unadjusted`), r with the uncorrected responses (`r_resp_uncorrected`). A permuted-level control gives the number
of rows at the cut when the levels are permuted among lines.

**Level and cells.** Every gene token against every drug-dose: r over lines of the residualised level and the
residualised cell number DD_A, calibrated in the same way (`level_dd/`), with the twins without covariates; q over all
tests and over the tests of each drug-dose.

**What the stage does not write.** It writes no direction between genes, no sign used as a reading, no grade, alert
or note, and no genotype group, organ stratum or enrichment, drug-target class, gene coordinate or compiled control
list. The direction stage of e1e107c (version 6) is replaced as follows:

| e1e107c `direction/` | comparisons |
|---|---|
| edges, kind `null_response` | `set_tests_response.parquet` (target_role 0 and 1) |
| kind `null_baseline` | `set_tests_baseline.parquet` |
| kind `null_sensitivity` | `set_tests_cells/` |
| kind `null_selectivity` | `set_tests_selectivity/` |
| kind `level` | `level_pairs.parquet` |
| kind `level_sensitivity` | `level_dd/` |
| kinds `genotype_*`, `drug_target` | xref parts (genotype: validate-genotype; drug-target classes: xref crossref, suite lists only with `--with-suite-lists`) |
| `groups.parquet` (null sets) | `line_sets.parquet`, `set_overlaps.parquet` |
| `gene_tests.parquet` | `genes.parquet` |
| `controls.json` | `controls.json` (numbers only) |
| `top_drugdoses`, `drugdoses_all` | `set_tests_response_slots/z.npy` with `slots/selected_dd.npy` |
| grade, sign, reading, alerts, notes, reason tiers, `direction_clear` | none; flags in `comparisons/flags/` (section 5) |

---------------------------------------------------------------------------------------------------------------------

## 8. Tests and acceptance

### 8.1 `tests/test_comparisons.py`
`TEST = {"package": "comparisons", "kind": "unit", "required": "land"}`: toy checks, and an output part run on
the land pipeline's output.

Toy inputs are written with the harness's toy fixture writer (`tests/_helpers.py`): the real file set of atlas,
tensor, tables and relations (with `_parts.json` sidecars in the contract format and every memory map closed before
the writer returns; TESTS-123), at L = 12, G = 40, D = 9.
Unit checks:
- `contrast_formula`: D, t, z of 2.6 step 2 equal a direct float64 formula on random toy rows; n_a < 2 gives NaN; the
  VAR_FLOOR floor applies where the within-side variance is 0.
- `exact_enumeration` (COMPARISONS-N02): n = 6, n_a = 2: 14 arrangements in `itertools.combinations` order,
  `exact` true, `n_perms` 14, the smallest `log10_p_own` = log10(1 / 15); n = 12, n_a = 6: PERMS arrangements, none
  equal to the observed labels.
- `bh_blocked_equal`: `_bh_log10_blocked` over values spread over 3 files (ties, NaN, log10_p down to -400) equals
  `common.bh_log10` of the stored values cast to float64 (exact equality of the float32 results); tracemalloc peak
  <= 8 m + 1 MB for m = 10^6.
- `no_p_floor` (COMPARISONS-N03): a T of 60 against a toy null with a tail gives a finite log10_p below -300.
- `seeds_label_free` (TESTS-128, REVIEW-DATA-DOCS-227): every seed in `comparisons.py` is `keys.label_free_seed`
  with a string literal and integer parts, or `GC_SEED` (AST scan: no `stable_seed`, no `hash(`, no unseeded
  `default_rng()`); the toy run with line rows and gene rows permuted (keys rebuilt) gives identical arrangements,
  random sets and control draws after mapping.
- `selection_ties`: two drug-doses tied at the K-th abs(z): the lower dd is selected and `selected_n_tied_beyond` = 1;
  a pooled z of 0 gives `selected_sign` 0, orientation +1 and flag F1.
- `correction_kinds`: a toy drug-dose with an own reference gives kind 2, one with only the line-wide responsiveness
  kind 1, none kind 0; `resp_adj = resp_z - adj_b (resp_s - 1)` on every finite value; the gene and its partners are
  left out of its reference values.
- `set_identity`: two tokens with identical sides share one set with both in `genes`; set order follows 2.5.
- `random_sets_rule`: sizes from the cset positions of 2.5; the phi rule; S0 = 0 gives the default sizes; L < 4
  gives none.
- `guard_rule`: a toy target whose own permutations exceed the pooled prediction gets `own_used` and `log10_p =
  log10_p_own`; with few arrangements log10_p >= -log10(n_arr_t).
- `slot_shares`: `opp_share`, `rise_share`, `raw_share`, `sh_none`, `sh_line`, `n_carry*`, `k_best` recomputed from
  `set_tests_response_slots/z.npy` and the slot arrays equal the columns.
- `level_formulas`: level_pairs r, dof, T equal a direct computation with numpy on two toy rows; `log10_p_r_diff` is
  0 when abs(r) <= abs(r_swapped) and below log10(0.05) for r = 0.8, r_swapped = 0.1, dof 40.
- `test_groups_api` (COMPARISONS-N08): `test_groups` on the sides of a toy set gives the rows of `run_stage` for that
  set (keys, T, log10_p; `group` in place of `cset`).
- `no_large_memmap` (DIRECTION-17): with the test hook `comparisons._MMAP_MAX` set to 1 KB, a toy run creates no
  `np.memmap` for a file above it, and every map opened is closed before any `replace_file` (counted by patching).
- `flags_registry_part`: every entry valid; thresholds read only in FLAG_FUNCTIONS (ft_scan); templates <= 300
  characters with numbers and ids only; no `BANNED_WORDS`; F12's and F20's rules equal a recomputation on the toy.
- `flags_inert_toy`: the toy run with `TAHOEMAP_FLAGS_TEST=blank` and `extreme` gives identical files except
  flag-role units.
- `row_groups_fixed` (COMPARISONS-N06): set-test and level-pair parquet files, their `_parts.json` and every array are
  byte-identical for I/O chunks 1, 7 and all.
- `legacy_imports` (COMPARISONS-N10): section 6.2.
Output checks (on the land pipeline output; planted genes and lines found by keys from the generator's truth file
through the key tables, TESTS-126):
- `row_counts`: line_sets rows = S0 + N_RANDOM; set_tests_response and set_tests_baseline rows = the targets of 2.7
  recounted; slots arrays G x K (x L); level_pairs rows = 2 x the de-duplicated relations pairs; level_dd G x D;
  cells and selectivity arrays S x D; `info.json["dims"]` equal to these.
- `every_test_written` (A4): every (set, target) of the target rule has a row and every (set, dd) a cell; rows with
  n_low_used < 2 or n_other_used < 2 have NaN T; no other NaN T without a reason counted in `nan_counts`.
- `families`: `log10_q`, `log10_q_set`, the twin q and level q recomputed with `common.bh_log10` per family equal the
  stored values (float32 equality).
- `planted_lowcount_set`: the set whose `genes` include the planted glucocorticoid co-factor gene (truth
  `direction.gluco_coactivator_null.source`) has every truth line of that plant on its low side; among its
  response rows with targets = the truth partners, at least half have D > 0 and log10_q < log10(Q_CUT).
- `planted_absent_sets`: for the truth groups mtap_null, gsdme_silenced and casp1_absent, the set defined by MTAP,
  GSDME and CASP1 has every truth line of the group on its low side.
- `planted_level_pairs` (TESTS-07): rows (col_x = NFE2L2, col_y in the truth targets of `nfe2l2_level`): at least
  half have r > 0 and log10_q < log10(Q_CUT), and each of those has abs(r_swapped) < abs(r).
- `random_controls`: per kind, `controls.json` `random_sets.<kind>.rate_per_test` <= 2 x 10^log10_p_cut + 3 / tests
  (the nominal rate at the cut is 10^log10_p_cut); `info.json["level"]["control_rows_at_cut"]` <= 2 x R2 x
  10^log10_p_cut + 3.
- `twins_present` (D1): every twin unit exists; D_uncorrected differs from D in some row with adj_kind != 0 slots;
  T_unscaled differs from T in some set with lambda > 1 (when one exists; else SKIP with the reason).
- `no_interpretation_columns` (REVIEW-DATA-DOCS-244): no comparisons file has a column or JSON key named grade, sign,
  reading, alerts, notes, tier, arrow or direction*; no FileSpec definition, README line or `docs/comparisons.md` line
  holds a `BANNED_WORDS` match or the characters "->" or the arrow sign.
- `view_rows` (TESTS-44, COMPARISONS-N09): `comparisons_view.dossier_section` for the planted co-factor gene, NFE2L2,
  one drug-dose and one line: every block starts with "k of N" where N equals the count in `genes.parquet`,
  `drugdoses.parquet` or `lines.parquet`; rows in the order of 6.1; texts with numbers, labels from the key tables and
  column names only.
- `legacy_without_direction` (COMPARISONS-N10): section 6.2.
- `fixture_rows` (TESTS-130): `tests/fixtures/comparisons_seed0.tsv` holds, for the seed-0 run, the rows of the
  planted checks (file, keys, D or r, T, log10_p, log10_q, 4 significant digits) and the counts per family; the
  run's values equal it within the contract tolerances (1.1). It is rewritten only by `python3
  tests/test_comparisons.py --write-fixture`, reviewed in the delivery.
`tests/synth_plants/comparisons.py` re-declares the existing plants the checks use (`nfe2l2_level`,
`gluco_coactivator_null`) through the harness plug-in API under a truth section `comparisons` with numbers only (gene,
lines, factors; no `expected` text; TESTS-07); it adds no plant.

### 8.2 Acceptance commands and expected results
1. `python3 tests/test_contract.py --static`: no FAIL; `comparisons.py` and `comparisons_view.py` converted (CONTRACT
   2.0.0); `direction.py`, `direction_view.py` LEGACY; the registry part valid; `docs/flags/comparisons.md` equal to
   `flags.doc_markdown("comparisons")`; `active_stages()` lists comparisons where direction was, and (every numeric
   module converted) reference after comparisons (contract 2.1).
2. `python3 tests/run_tests.py --seed 0`: no FAIL; the blocks of 8.4 RETIRED (or still passing) with their
   replacements PASS; `test_contract` output checks pass on the run (`schema_complete`: every comparisons file and
   unit declared, axis sizes consistent).
3. `python3 tests/test_comparisons.py`: every check of 8.1 PASS.
4. Output relations on the fixture run (checks of `test_comparisons` or `test_contract`):
   - `genes.cset` >= 0 exactly for the genes in some low-count set's `genes`; sum over low-count sets of `n_genes` =
     `info.json["sets"]["genes_defining"]`;
   - `line_sets.n_low + n_other + n_between = L`; `n_perms = n_arrangements - 1` when `exact`, else PERMS;
   - `<k>_n_tests` of a set = rows of the set's real class with finite T; `genes.response_n_tests_as_target` summed
     over genes = the low-count family rows with finite T;
   - `level_pairs`: for every row, `r_swapped` equals `r` of the row (col_y, col_x); `dof = n - k_cov - 1`;
   - `drugdoses.n_genes_selecting` summed = the count of `slots/selected_dd >= 0`.
5. Invariance: `python3 tests/test_invariance.py --to comparisons --variants R,N,K,P,D,S,X,chunks:min,chunks:7`:
   `Report.ok()` for every converted stage's files up to comparisons. Design facts: R, N, K: comparisons writes no
   label; every key and key list (`target`, `partner_of`, `genes`, `lines_low`, `lines_other`, `col_x`, `col_y`,
   `selected_dd`, `cset` references) maps through the entity maps; no unit has a `label_rule`, so a K difference is a
   FAIL. P: every order and seed uses keys and sizes; draws are over positions in key order; `cset` order depends on
   line keys and sizes only, so its map is the identity (`tie_rep` identity, space CS3); tokens of one gene_key tie
   group have identical sides and responses (one set, multiset comparison). D: the vehicle is a drug-dose like any
   other; no vehicle rule is read. S: no input file name or row-group layout is read (row groups by keys). X:
   comparisons reads nothing under `reference/` or `xref/`. chunks: fixed compute units (2.1), so every file is
   byte-identical except the run-fact units of 2.14.
6. Inert: `python3 tests/test_inert.py --to comparisons --modes blank,random:1,extreme,min_cells`: `Report.ok()` and
   the flag layer changed. Units allowed to differ: flag-role units only (`flags` columns, `flagged_dd_share`,
   `n_low_lines_cells_flagged`, `n_other_lines_cells_flagged`, `n_sel_lines`, `info.json["flag_thresholds"]`,
   `info.json["flag_tallies"]`, `comparisons/flags/*`).
7. Scale (TESTS-122): `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages comparisons --genes 62713
   --zero-read-tokens 200 --low-read-tokens 200`: peak RSS <= 1.10 x `mem_need` + 0.10 GB and `mem_need` <= 3 x
   measured + 0.5 GB; final bytes within 10 % + 1 MB of `disk_bytes` (BYTES_RESP_ROW, BYTES_BASE_ROW, BYTES_PAIR_ROW
   calibrated on this fixture); the largest temporary within 10 % + 1 MB of its `tmp_bytes` entry; `need()` at
   REAL_DIMS reported: mem 0.76 GB, disk about 9.3 GB (estimates: S0 20,000, R1 9.8 M, R2 12.5 M), tmp 1.405 GB.
8. Line length <= 120 in every owned `.py`; the model-name check judged; no `BANNED_WORDS` in comparisons outputs,
   docstrings, registry entries, FileSpec definitions and `docs/comparisons.md`.
9. `test_contract.imports_resolve` and `test_comparisons.legacy_imports`.
Expected numbers at REAL_DIMS (for the delivery; from the formulas): slots 627,130 (gene, kslot) positions;
`level_dd` 70,991,116 tests; level_pairs at most 12,542,600 rows with the default relations; set tests about 9.8 M
rows per file and about 22.7 M (set, dd) cells per kind (S0 counted on the data).

### 8.3 Lessons of brief section 4, as designed in
| lesson | where |
|---|---|
| tie groups relax only their order column | no rank column; every file ordered by keys; tie columns only for top-k cuts (`selected_n_tied_beyond`, `ref_n_tied_beyond`) |
| volatile keys exact names | run facts by exact path: `minutes`, `phase_minutes.*`, `peak_rss_mb`, `chunk_rows.*`, `threads` (2.14) |
| key lists mapped | `lines_low`, `lines_other`, `genes`, `partner_of` are `list<int32>` key_ref columns (tables C6) |
| identical-data tokens | one set for identical sides; level pairs of tie-group members compared as multisets (space CS5) |
| ft_scan | thresholds read only in the nine flag functions; registry names never equal a module constant upper-cased (1.4) |
| test_scale without temporaries | `tmp_bytes` entries `tmp:comparisons/_tmp/*` listed apart (3.2) |
| toy fixtures write `_parts.json` | the harness toy writer; `row_groups_fixed` (8.1) |
| close memory maps (Windows), flush loops too | no map on large files; small maps closed at once (2.1, 4); `no_large_memmap` |
| no whole D x G float64 array; chunk by memory_gb; slice columns before rows | gene blocks and dd rows (3.1); only the BH copy of level_dd is G x D (8 B/test, counted) |
| means over values present | every mean and contrast over the lines with a value (2.6 step 2) |
| tie-breaks by keys | 2.1 (selection, reference members, sets, pairs, view order) |
| mem_need from arrays held with the smallest chunks | 3.1 (holds per phase at chunk 1) |
| readers of partitioned tables filter rows | relations and the set-test tables read with `common.read_rows` (6.1) |
| q underflow | log10 p and q only, no floor (2.1) |
| no interpretation words in docstrings or READMEs | `schema.readme`; the docstring states inputs, formulas, constants, outputs (DIRECTION-01) |
| level_pairs at real size: blocks, BH by a sorted copy, mem_need matching | 2.1, 2.11, 3.1 |
| own-permutation floor 1/(perms+1); exact enumeration when arrangements are few | exact enumeration when n_arr - 1 <= PERMS (2.6 step 1; decided here) |
| flag text built per chunk; no label glued to a word | flag columns per row group; templates of numbers (5) |
| model-name grep judged at land | 8.2 step 8 |
| NOTES.md and frequent commits | `plan/notes/comparisons.md` updated after each phase of the build; the build commits and pushes after each passing step |
| old modules importable when comparisons lands | 6.2, `legacy_imports`, `legacy_without_direction` |

### 8.4 Retired legacy test blocks (`tests/retire/comparisons.txt`)
Block ids as the harness names them (contract 8.6: check texts for `check(...)` calls, function names otherwise).
Replacement `-` marks a block of the deleted direction feature. The harness deletes these blocks when it applies
`comparisons--4` (section 9.3); the entries are deleted with them.
| block | replacement | until | reasons |
|---|---|---|---|
| `checks::lookup_direction` | `test_comparisons::view_rows` | - | TESTS-44 |
| `checks::map_direction` | - | - | TESTS-45 |
| `checks::stage stamp and outputs (edges, groups, controls, info, README with every column)` | `test_comparisons::row_counts` | - | TESTS-46 |
| `checks::every edge has p, q, grade, kind, sign and alerts in the right format (and the grade rules)` | `test_comparisons::no_interpretation_columns` | - | TESTS-46 |
| `checks::rise or fall: rise_share, the mixed alert, a one-way target's headline drug-dose in its main direction` | `test_comparisons::slot_shares` | - | TESTS-46 |
| `checks::TP53 -> CDKN1A and other p53 targets (sign +1, grade A or B)` | - | - | TESTS-46 |
| `checks::TP53 -> cells under the DNA-damaging drugs (sign -1)` | - | - | TESTS-46 |
| `checks::a gene's natural level -> its partners' response (NFE2L2 -> NRF2 targets; no reverse or unplanted edge called 'direction clear')` | `test_comparisons::planted_level_pairs` | - | TESTS-46, TESTS-07 |
| `checks::a natural knockout -> its partners respond less (null_response, sign +1, grade B)` | `test_comparisons::planted_lowcount_set` | - | TESTS-46 |
| `checks::negative controls (random pseudo-groups, permuted levels) are not above what is expected` | `test_comparisons::random_controls` | - | TESTS-46 |
| `checks::direction_view: every edge in one display row, in order, look-ups, cap rule, wording` | `test_comparisons::view_rows` | - | TESTS-46 |
| `checks::registered after graph: a finished older output runs direction, validate, vault, map, explorer` | `test_comparisons::legacy_without_direction` | - | TESTS-46 |
| `checks::validation report: the Direction section (controls, expected false edges, planted answers)` | - | - | TESTS-46 |
| `checks::the direction drug-dose lists name 'like a neighbouring well' (artifact flags) for the copy` | - | - | TESTS-55 |
| `checks::the VERSION 5 rules (tests/test_direction.py v5_checks)` and every check named by `test_direction.v5_checks` | - | - | TESTS-121 |
| `checks::drug-target classes: NR3C1 -> GLUCO and HMGCR -> CHOL >= 40%, MTOR -> RIBI >= 7; readings say 'compounds annotated to ...'` | - | - | TESTS-66 |
| `checks::section 10: the p53 control counts rises only (the planted falling target is not counted); the natural knockouts' random-gene rates` | - | - | TESTS-80 |
| `test_fix_back::baseline_absent` | - | - | TESTS-113 |
| `test_fix_back::coabsent_distance` | - | - | TESTS-113 |
| `test_fix_back::changed_notes` | - | - | TESTS-113 |
| `test_fix_back::direction_notes` (output check "F5 trap-class arrows say what they read before") | - | - | TESTS-113 |
Any other legacy block that fails only because `direction/` is no longer written (the vault's, map's, look-ups',
explorer's and validation report's direction sections) is retired by the builder with replacement `-`, `until` the
package that converts that surface (vault, map, lookups, explorer-export, validate-genotype) and the reason ids of that
block's audit item, and listed in the delivery; no block that still passes is retired.

---------------------------------------------------------------------------------------------------------------------

## 9. Dependencies

### 9.1 On core, tables and space (rounds 2-4; specs 10-core.md, 20-tables.md, 30-space.md)
- core: key tables `atlas/effects/keys/{genes,lines,dds,drugs}.parquet` (`col`, `line`, `dd`, `drug_rank`, `half`);
  `DD_z`, `DD_call`, `line_cpm`, `genes.parquet` (`pooled_cpm`, `median_line_cpm`), `DD_A`, `DD_A_uncorrected`,
  `DD_Az`; `tensor/DDL_z.npy` (float32 or float16); `atlas_core.Q_CUT`; the dd-level flags and the line flags
  `line_cells_lt_frac_median_line`, `line_cells_lt_min_line_cells` (flag functions only).
- tables: `drug_line_response.parquet` (`rel_log2`, `rel_log2_unscaled`, `sel_z`); flag `dl_sel_z_ge_and_n_genes_ge`
  and the dd-level flags of tables (flag functions only).
- space: `relations/gene_relations.parquet` (`col_a`, `col_b`; read with `common.read_rows`); the option dest
  `relations_top` (need() estimate); contract changes CS2 (`Need.disk_bound`), CS3 (`tie_rep` identity), CS5
  (multiset comparison of tie-group rows) as requested there.
- If a name differs in those packages' landed code, only `comparisons.INPUTS` changes.

### 9.2 On contract and harness (round 1)
`common` (chunk_size, Need, PartWriter, read_rows, close_memmap, replace_file, remove_file, write_json,
log10_p_from_z, bh_log10, q_from_log10, fmt_q, cap_rows, k_of_n, peak_rss_mb, BANNED_WORDS, active_stages),
`keys` (top_k, label_free_seed, read, tie_rep), `flags` (threshold, write, read_mask, ids_column, render,
thresholds_in_effect, doc_markdown), `schema` (load, readme, Param, Option, FileSpec, Axis, Entity, PairRule); the
harness toy fixture writer, plug-in API, retire runner, `compare_outputs`, `test_invariance`, `test_inert`,
`test_scale`; the contract changes of section 10.

### 9.3 Requests and spec inputs
| file | to | content | items |
|---|---|---|---|
| `plan/requests/comparisons--1.md` (STATUS: applied (spec input); contract 3.6) | contract | `cli.HARDLINK_DIRS` derived from the folders of the numeric stages in `active_stages()` (`comparisons` once it replaces `direction`, `direction` before); no data-folder argument for comparisons (already in 2.4) | CORE-125 |
| `plan/requests/comparisons--2.md` | docs | replace the direction text with section 7: README.md:93 (stage row), README.md:404 (package row: comparisons.py, comparisons_view.py; the old modules stay importable until round 8), docs/DESIGN.md:332-408 (section, without 355-357's control lists, which move to the xref suite-list text), :390 (comparisons_view is the reader), :402-405 (row format of 6.1); docs/method.md:292-327, :356-359, :388; docs/quick-start.md:134-144 | REVIEW-DATA-DOCS-199, -200, -201, -203, -296, -301, -303, -308, -353, -370 |
| `plan/requests/comparisons--3.md` (deleted as a duplicate: 70-surfaces 1.1 `comparisons_section` already calls `CV.dossier_section`; FEASIBILITY-9) | surfaces-base | `surfaces.build` renders the comparisons section with `comparisons_view.dossier_section(out, entity, key, n)` (lazy import as the contract states); no direction words, arrows, grades or cap rule | REVIEW-DATA-DOCS-94, -95, -96, -97, -134 |
| `plan/requests/comparisons--4.md` | harness | delete the blocks of 8.4 and their retire entries; `make_synthetic_tahoe.py:1690-1705` and `second_wave_truth`: drop the `expected` texts of the `direction` truth section (numbers only), keep the keys read by blocks still running; load `tests/synth_plants/comparisons.py` | TESTS-07, -44, -45, -46, -55, -66, -80, -113 |
| spec input `xref` (same round) | xref | keep `mechanisms.SALT_WORDS` and `mechanisms.molecule_key` importable until explorer-export deletes `direction.py` (round 8); the D2 tables (drug-target classes, control lists, the translation-inhibitor list) call `comparisons.test_groups` and are written only with `--with-suite-lists` | VAULT-48, REVIEW-DATA-DOCS-151, -157, -159, -200, -236, -242 |
| spec input `validate-genotype` | validate-genotype | genotype groups and organ-stratified variants through `comparisons.test_groups` (strata); the report's comparisons section reads `controls.json` and `info.json` numbers | DIRECTION-39, -40, -103 |
| spec input `vault` | vault | the vault reads `line_sets.lines_low` / `lines_other` key lists (no line names split from text) and every comparisons row through `comparisons_view`; control results only from the xref suite lists | VAULT-42, VAULT-48 |
| spec input `lookups` | lookups | `query` replaces `_dir_rows`, `_dir_legend`, `_is_direction_source`, `_unmeasured_source`, `_dir_drug`, `_dir_groups_block`, `_dir_pair` by `comparisons_view` blocks | LOOKUPS-EXPLORER-25, -40, -53, -61 |
| spec input `explorer-data` | explorer-data | `export.FOLDERS` and `FOLDER_STAGE` name `comparisons` instead of `direction`; the explorer's comparisons data file reads the comparisons files (numbers only, in key order) with no exception fallback; delete `direction.py` and `direction_view.py` in round 8 | LOOKUPS-EXPLORER-93, -110, -219, CORE-07 |

### 9.4 What later packages need from comparisons
- xref and validate-genotype: `test_groups` (1.2), the arrays of 2.2, `controls.json`, `line_sets.parquet`.
- vault, map, lookups, explorer-export, surfaces: `comparisons_view` (6.1) only; flags through `flags.render`.
- docs: section 7.

---------------------------------------------------------------------------------------------------------------------

## 10. Contract changes (C1-C2): applied in `01-contract.md`

- C1 (data-dependent axis sizes `"rows:<table>"` and `"json:<file>:<key>"`, `schema.axis_size`, dense mask length):
  C5.1, C3.4, C4.4, C3.2. The axes `cset`, `kslot`, `cov`, `cmp_resp_test`, `cmp_base_test`, `cmp_level_pair` use the
  `rows:` form; the fallback to `""` is not needed.
- C2 (`cli.HARDLINK_DIRS` from the numeric stages of `active_stages()`): C3.6 (request `comparisons--1` folded in).
- Reused: core 11.2 (comparisons keeps its own plain-file block writer of 2.1, which needs no map), 11.6; tables C4,
  C6; space CS2 (with the FEASIBILITY-6 meaning of 3.2), CS3, CS5 (all contract text now).

---------------------------------------------------------------------------------------------------------------------

## 11. Dispositions

Each entry: what is done and where in this spec. The package named is the one that does the work; entries of
other packages are carried by the requests and spec inputs of 9.3. Every routed disposition is kept as routed.

### 11.1 Items routed from the direction audit

#### DIRECTION-01 — NUMBERS-ONLY — package `comparisons`
The `comparisons.py` docstring states the inputs (1.1), phases (1.3), the formulas of section 2 and the constants of 1.4
by name; every direction word, gene, drug or line name and every reading is dropped. Checked by the A5 docstring scan
(8.2 step 8).

#### DIRECTION-02 — DELETE — package `comparisons`
No version history comment, `CHANGED`, `_changed_note` or `_blocked_note`; no row holds a version note. The stage
version (`VERSION = 1`) is in the stamp and `info.json` only.

#### DIRECTION-03 — SCHEMA — package `comparisons`
comparisons imports `common`, `keys`, `schema` and `flags` only (section 0); `mechanisms`, `tlib`, `tables` and `tensor`
are not imported; flags are read with `flags.read_mask` inside the flag functions (5).
`xref_registry.check_numeric_tree` enforces the import rule.

#### DIRECTION-04 — DELETE — package `comparisons`
`TISSUE_ALERT`, `DRUG_ALERT`, `PRECISION_ALERT`, `KIND_CAVEATS` and `TIERS` are not carried over; each kind is named by
its file and statistic (section 7 table).

#### DIRECTION-09 — FLAG — package `comparisons`
`NOTE_MEASURED_FRAC` -> F10 `used_frac`, `NOTE_ART_SHARE` -> F6 `share_min`, `NOTE_COABSENT_SETS` -> F13 `n_max`
(registry thresholds, section 5); `NOTE_WITHIN_ORGAN_FRAC`, `NOTE_NOT_EXPRESSED_FRAC` and `NOTE_TI_SHARE` concern
genotype groups and suite lists and leave the stage (1.4). The quantities are columns: `n_low_used`, `n_other_used`,
`flagged_dd_share`, `n_overlap_sets`. No alert/note split, no cap rule, no sign or grade.

#### DIRECTION-10 — UNCAP — package `comparisons`
Every token of the G axis is selected, streamed and tested (2.2 step 1): rows of `genes.parquet`, slots and gene_line
arrays for all G; a token without counts has no low side and no set, and as a target its rows hold NaN statistics with
`n_slots` 0. Module columns are not tokens (xref module-score part).

#### DIRECTION-11 — LABEL-FREE — package `comparisons`
Genes are keyed by `col` everywhere; there is no symbol map in the stage; symbols appear only in comparisons_view
through the key tables (6.1).

#### DIRECTION-12 — LABEL-FREE — package `comparisons`
A drug is its design key `drug_rank` from `dds.parquet`; the line-wide halves come from `dds.parquet` `half`
(`keys.compound_halves`); other doses of a drug are found by `drug_rank` (2.4, 2.9). No salt-form name rule.

#### DIRECTION-13 — FIX — package `comparisons`
One input reader (1.1): a missing or unreadable required input stops the stage with the file and the stage that writes
it; there is no fallback computation and no silent `except`; `info.json["inputs_used"]` records what was read.

#### DIRECTION-15 — NUMBERS-ONLY — package `comparisons`
The set definition is kept as a rule on counts and named by it: low side `line_cpm < LOW_FRAC x pooled_cpm`, other side
`not low and line_cpm >= OTHER_MEDIAN_FRAC x median_line_cpm` (2.2 `side`, 2.5). The text 'reads ambient only' and the
`measured` mask are gone; the definition is in the FileSpec and section 7.

#### DIRECTION-16 — FLAG — package `comparisons`
Every line enters every test (cells on `DD_A` of every line, selectivity on every line; 2.9). The e1e107c
`in_growth_analysis` is core's flags `line_cells_lt_frac_median_line` and `line_cells_lt_min_line_cells`; their counts
per side are the flag_tally columns `n_low_lines_cells_flagged`, `n_other_lines_cells_flagged` (2.5) and `lines.flags`
(2.3).

#### DIRECTION-17 — FIX — package `comparisons`
Large arrays are read in row blocks with `np.fromfile` (`_NpyBlockReader`); small arrays are sliced, copied and closed
with `common.close_memmap` at once (1.1, 2.1, 4). Check `no_large_memmap` (8.1).

#### DIRECTION-18 — FIX — package `comparisons`
`relations/gene_relations.parquet` is a required input (1.1): unreadable -> the stage stops; nothing is skipped with a
log line.

#### DIRECTION-23 — FIX — package `comparisons`
Upstream flags are read with `flags.read_mask` in the flag functions only (5); a missing flag file is an error naming
it; no fallback to other flags.

#### DIRECTION-24 — FIX — package `comparisons`
Selectivity values come from `tables/drug_line_response.parquet` only (1.1); there is no second computation; the stage
order guarantees the file, and its absence stops the stage.

#### DIRECTION-25 — SCHEMA — package `comparisons`
`slots/selected_dd.npy` and `selected_z.npy` give each gene's K drug-doses with N in `genes.selected_n` ("K of N"; 2.2);
`--response-drugdoses N|all` sets K (1.4), recorded in `info.json["parameters"]`.

#### DIRECTION-26 — LABEL-FREE — package `comparisons`
`keys.top_k` with key `dd`: abs(z) descending, dd ascending, a full stable order; drug-doses tied at the cut are counted
in `genes.selected_n_tied_beyond` (2.2 step 1). Check `selection_ties`.

#### DIRECTION-27 — FLAG — package `comparisons`
`selected_sign` keeps 0 for a pooled z of 0 or NaN; the orientation is +1 there and flag F1 `slot_pooled_z_zero_or_nan`
is set (2.1, 5); `rise_share` counts slots with `selected_sign > 0` only.

#### DIRECTION-28 — TWIN — package `comparisons`
`slots/resp_z_unclipped.npy`, `slots/n_clipped.npy`, `gene_line/resp_mean_unclipped.npy` and, per row, `D_unclipped` and
`n_clipped` (2.2, 2.7).

#### DIRECTION-29 — TWIN — package `comparisons`
The response test is run again on `resp_z` with the same arrangements and its own lambda: `D_uncorrected`,
`T_uncorrected`, `log10_p_uncorrected`, `log10_q_uncorrected` (2.6 step 8, 2.7), `<k>_lambda_uncorrected` and
`<k>_n_q_uncorrected_lt` per set (2.5).

#### DIRECTION-30 — SCHEMA — package `comparisons`
Per (gene, slot) `adj_kind`, `adj_rbar`, `adj_b`; per (gene, slot, line) `resp_s` and `resp_adj` (2.2); counts by kind
in `genes.n_slots_adj_*` and `info.json["correction"]`.

#### DIRECTION-31 — KEEP — package `comparisons`
REF_MAX, REF_MIN_GENES, REF_MEAN_MIN, REF_OWN_SHARE (the literal 0.5 named), REF_LINE_GENES, REF_LINE_FINITE_SHARE,
REF_LINE_DD, REF_LINE_DRUGS, REF_LINE_R, REF_LINE_SD are Params (1.4) written to `info.json["parameters"]`; the
uncorrected twin is DIRECTION-29.

#### DIRECTION-32 — LABEL-FREE — package `comparisons`
The two halves of the drugs are `dds.parquet` `half` from `keys.compound_halves` (2.2 step 5); no name sort, no unseeded
permutation.

#### DIRECTION-33 — LABEL-FREE — package `comparisons`
Reference members by (abs(DD_z) desc, col asc) with `drugdoses.ref_n_tied_beyond`; `k_best` takes the smallest slot on
ties; sets, pairs and rows are ordered by keys (2.1, 2.2 step 2, 2.7).

#### DIRECTION-34 — UNCAP — package `comparisons`
Every (set, drug-dose) cell is tested for cells and selectivity (2.9); the count of selective lines per drug-dose is the
flag_tally column `drugdoses.n_sel_lines` and `sel_z_3rd` a statistic (2.4).

#### DIRECTION-35 — LABEL-FREE — package `comparisons`
run_stage uses no strata; the lines of a set are in line-key order and the arrangement seed is
`label_free_seed("comparisons.arrangements", cset, n_low, n_other)` (2.6 step 1); `test_groups` orders strata codes by
the smallest line key of each stratum (1.2).

#### DIRECTION-36 — KEEP — package `comparisons`
Random arrangements equal to the observed labels are redrawn (up to REDRAW_MAX rounds; 2.6 step 1); in exact mode the
observed arrangement is left out by construction; both stated in section 7.

#### DIRECTION-37 — KEEP — package `comparisons`
VAR_FLOOR and the t-to-z conversion are part of the statistic (2.6 step 2, section 7); the raw contrast D is a column of
every set-test file.

#### DIRECTION-38 — LABEL-FREE — package `comparisons`
Every seed is `keys.label_free_seed` with a literal purpose and integer parts (2.1 seeds table) or `GC_SEED`. Check
`seeds_label_free`, variant P.

#### DIRECTION-39 — XREF — package `comparisons`
One family per kind and set class over all lines (2.1); organ-stratified variants are calls of `test_groups(strata=...)`
by the xref genotype part (spec input validate-genotype, 9.3); `TISSUE_P`, `TISSUE_PERMS`, `MIN_ARRANGEMENTS` leave the
stage (1.4).

#### DIRECTION-40 — UNCAP — package `comparisons`
Every set is tested on every kind (2.6-2.9); no partners are withheld; the organ-enrichment p of a group is an xref
genotype column (9.3).

#### DIRECTION-50 — LABEL-FREE — package `comparisons`
A set is keyed by `cset`, ordered by sizes and sorted line-key lists (2.5); its genes are a key list in col order; no
representative gene and no name.

#### DIRECTION-52 — UNCAP — package `comparisons`
`set_overlaps.parquet` holds every overlapping pair with `n_shared` and `jaccard` (2.5); `n_overlap_sets`,
`max_jaccard`, `n_sets_sharing_lines` are columns; comparisons_view states "k of N" (6.1).

#### DIRECTION-53 — FLAG — package `comparisons`
`line_sets.level_ratio` is a statistic (2.5); flag F14 `set_level_ratio_gt` with `ratio_max` 0.15 (5).

#### DIRECTION-54 — NUMBERS-ONLY — package `comparisons`
The set's genes (`genes`, `n_genes`) and the control-target rates with `nonspecific_share` (2.10) are numbers; no text
names a gene as a possible origin of a result.

#### DIRECTION-55 — DELETE — package `comparisons`
No sign or grade is set from overlaps; `n_overlap_sets` stays a column and F13 `set_overlapping_sets_gt` a flag (2.5,
5).

#### DIRECTION-56 — LABEL-FREE — package `comparisons`
Random sets take sizes from the low-count sets' positions and are drawn from a seed of sizes; candidates are rejected by
abs(phi) to low-count sets only (2.5); no genotype group enters; `PSEUDO_PHI`, `N_PSEUDO` leave the stage.

#### DIRECTION-57 — LABEL-FREE — package `comparisons`
All draws are over positions in key order (2.1): lines in line order, genes in col order within pooled-CPM deciles
(2.10), sets in cset order.

#### DIRECTION-58 — FLAG — package `comparisons`
A test is computed wherever it is defined (2 lines per side, nu >= 1; 2.6 step 2); there is no `dirn != 0` condition;
the side counts are columns and F11, F15, F16, F17 flag fewer than `n_min` 3 lines (MIN_SIDE) per side.

#### DIRECTION-59 — TWIN — package `comparisons`
`T_unscaled` and `log10_p_unscaled` beside `T` and `log10_p` (2.6 steps 5 and 8); `<k>_lambda` per set (2.5).

#### DIRECTION-60 — TWIN — package `comparisons`
`log10_p_pooled`, `log10_p_own`, `own_used` and `log10_n_arr` beside `log10_p` (2.6 step 7); the own p has the floor 1 /
(PERMS + 1) only in random mode; in exact mode (n_arr - 1 <= PERMS) it is the exact permutation p (COMPARISONS-N02).

#### DIRECTION-61 — TWIN — package `comparisons`
`log10_p_empirical` beside `log10_p_pooled` (2.6 step 6); the tail (u, shape, scale) per set and kind in
`line_sets.parquet` (2.5); no 1e-300 floor (COMPARISONS-N03).

#### DIRECTION-62 — KEEP — package `comparisons`
`GC_SEED` (17) subsamples the null values for lambda, in target-then-column order of key-ordered targets (2.6 step 5).

#### DIRECTION-63 — UNCAP — package `comparisons`
Every test of every kind is written (section 0; 2.7-2.12) with T, p, q, n per side and the twins; Q_CUT only counts rows
(`*_n_q_lt` columns) and limits `log10_p_r_diff` to the rows below the cut (2.11).

#### DIRECTION-64 — FIX — package `comparisons`
Rows are produced in key order into column temporaries and written with `common.PartWriter`; BH by the blocked sorted
copy at 8 B per test (2.1); `need()` counts it (3.1).

#### DIRECTION-65 — KEEP — package `comparisons`
BH over fixed families (2.1); equal p give equal q, so tied p need no order. Check `bh_blocked_equal`.

#### DIRECTION-66 — DELETE — package `comparisons`
`_pct_alert` and `FALSE_SHARE_ALERT` are not carried over; `<k>_expected_at_cut`, `<k>_false_share` and
`<k>_false_share_upper` are numbers with definitions (2.5, 2.10).

#### DIRECTION-67 — NUMBERS-ONLY — package `comparisons`
`controls.json` holds counts, rates and Poisson 95 % upper bounds with their definitions (2.10); the permuted-level
controls are counts in `info.json` (2.11, 2.12); `EXPECTED_FALSE_HOW` and the prose of controls.json are gone.

#### DIRECTION-68 — UNCAP — package `comparisons`
Every drug-dose is tested in `set_tests_cells/` (2.9) and `level_dd/` (2.12); the chi-square p of the cell-number
variance is `drugdoses.log10_p_cells_var` (2.4) and F18 `dd_cells_var_p_ge` flags it.

#### DIRECTION-69 — SCHEMA — package `comparisons`
One row per (set, target) with `partner_of` (the set's genes that list the target, a key list) and `target_role` (2.7).

#### DIRECTION-70 — KEEP — package `comparisons`
Control sets and targets are drawn with `label_free_seed("comparisons.null_controls", G, L, S0)` over positions in key
order (2.10).

#### DIRECTION-71 — DELETE — package `comparisons`
No sign column; D keeps its arithmetic sign (other side minus low side) and r its own, with the definitions (2.1, 2.11).

#### DIRECTION-72 — DELETE — package `comparisons`
No grade column; `log10_q`, `log10_q_set`, the side counts and the twins are the numbers; `Q_A`, `FULL_SIDE` and
`MEASURED_A` leave the stage (1.4).

#### DIRECTION-73 — DELETE — package `comparisons`
No `reading` column, `_sides` or `_activity_words`; comparisons_view row texts give numbers and column names only (6.1).

#### DIRECTION-74 — UNCAP — package `comparisons`
The set's own genes are rows with `target_role` 1 (2.7); genotype own-gene rows are the xref genotype part's.

#### DIRECTION-75 — SCHEMA — package `comparisons`
`n_low_used`, `n_other_used`, `base_D`, `opp_share`, `rise_share` are columns (2.7); flags F7-F11 come from the
registry; nothing blocks or moves a row.

#### DIRECTION-76 — FLAG — package `comparisons`
`ref_ratio_best`, `sh_line`, `sh_none`, `n_carry`, `n_carry_none`, `n_carry_line` and `raw_share` are columns (2.7); F2
(`ratio_low` 0.8, `ratio_high` 1.25), F3, F4 (`share_min` 0.5) and F5 (`share_max` 0.25) are registry flags; `CARRY_Z2`
defines the `n_carry` counts (a statistic Param, not a flag).

#### DIRECTION-77 — FLAG — package `comparisons`
`flagged_dd_share` is a flag_tally column computed in `flag_resp_tests` from `flags.read_mask` of the dd-level flags of
core and tables (2.7); F6 flags it; there is no 'artifact flags' text and no `has_artifact` call.

#### DIRECTION-79 — SCHEMA — package `comparisons`
The per-drug-dose contributions are `set_tests_response_slots/z.npy` (cmp_resp_test x kslot), with the drug-dose of each
slot in `slots/selected_dd.npy` (2.7); comparisons_view lists the K slots of a row as "K of K" (6.1); `TOP_DD` leaves
the stage.

#### DIRECTION-80 — SCHEMA — package `comparisons`
`n_low_target_low`, `n_other_target_low` and `coabsent_jaccard` are columns of both set-test tables (2.7, 2.8); F12
`base_test_target_low_share_gt` (`share_max` 0.25, the e1e107c BASE_ABSENT_A) is a flag; no grade or block.

#### DIRECTION-81 — FLAG — package `comparisons`
The drug-dose's core and tables flags are shown by id and registry template through `flags.render` in comparisons_view
for cells and selectivity rows (6.1); `drugdoses.flags` holds comparisons' own dd flag; no reading and no subset of
flags picked by name.

#### DIRECTION-82 — SCHEMA — package `comparisons`
`set_tests_cells/other_doses_n_q_lt.npy` and `set_tests_selectivity/other_doses_n_q_lt.npy` (2.9) with
`drugdoses.n_other_doses` (2.4), the drug by `drug_rank`; the q of every other dose is the same set's cell of that
drug-dose, listed by comparisons_view beside the row.

#### DIRECTION-83 — DELETE — package `comparisons`
`reason_tier` and its regular expressions are not carried over; flag ids, registry templates and flag tallies replace
them (5).

#### DIRECTION-84 — LABEL-FREE — package `comparisons`
Covariates are an intercept and the first LEVEL_PCS principal components of the baseline levels, each PC's sign fixed by
its largest entry (2.11); an organ-adjusted variant is an xref genotype-part computation.

#### DIRECTION-85 — TWIN — package `comparisons`
`log10_p_uncalibrated` beside `log10_p` in `level_pairs.parquet` and `level_dd/` (2.11, 2.12); the factors and null
counts are in `info.json["level"]` and `["level_dd"]`.

#### DIRECTION-86 — LABEL-FREE — package `comparisons`
The seed of `log10_p_r_diff` is `label_free_seed("comparisons.level_r_diff", col_x, col_y)` from the gene keys (2.11).

#### DIRECTION-87 — FLAG — package `comparisons`
`r`, `r_swapped`, `log10_p_r_diff` and `kappa` are statistics (2.11); `direction_clear` is replaced by flag F20
`level_pair_abs_r_gt_swapped_p_lt` (`p_max` 0.05, the e1e107c LEVEL_DIR_P); `PRECISION_ALERT` is not carried over.

#### DIRECTION-89 — FIX — package `comparisons`
Pairs are computed in blocks of LEVEL_PAIR_BLOCK into column temporaries, BH by the blocked sorted copy, the swapped r
read from the CSR position of (y, x) (2.11); `need()` counts the holds (3.1).

#### DIRECTION-99 — DELETE — package `comparisons`
`LOCUS_ENRICHMENT` and every `LOCUS_*` constant are not carried over; gene coordinates are xref data.

#### DIRECTION-100 — LABEL-FREE — package `comparisons`
No test id column; rows are keyed by (cset, target), (col_x, col_y), and arrays by (cset, dd), (gene, dd) (2.7-2.12).

#### DIRECTION-101 — LABEL-FREE — package `comparisons`
Every file is sorted by its keys (2.1); the q order exists only in comparisons_view displays, with keys as the tie-break
(6.1).

#### DIRECTION-102 — SCHEMA — package `comparisons`
`genes.parquet` (2.13): sides, selection and correction counts, test counts as target and as level-pair gene, the counts
at the q cut; keyed by col; no symbol, no `n_edges_ab`.

#### DIRECTION-103 — XREF — package `comparisons`
Organ enrichment of any line group is an xref genotype-part table (9.3); comparisons writes per drug-dose `sel_z_3rd`
and `n_sel_lines` (2.4); the selective lines are the tables flag mask, read by comparisons_view by line key.

#### DIRECTION-104 — SCHEMA — package `comparisons`
`line_sets.parquet` (2.5) holds set keys, sizes and line-key lists; genotype descriptions and columns are in the xref
genotype table.

#### DIRECTION-105 — SCHEMA — package `comparisons`
Every column definition is in the FileSpecs of `tahoemap/schema_parts/comparisons.py` (section 2); `EDGE_DOCS`,
`GROUP_DOCS`, `SELECTIVITY_DOCS`, `GENE_TESTS_DOCS` are not carried over; explorer-export reads the schema.

#### DIRECTION-106 — DELETE — package `comparisons`
`comparisons/README.md` is `schema.readme("comparisons")` (2.15); no hand-written README text.

#### DIRECTION-107 — SCHEMA — package `comparisons`
`info.json` (2.14): dims, counts per family and q cut, inputs_used, parameters, flag thresholds and tallies; no grade
counts, tier thresholds or line-name keyed values.

#### DIRECTION-110 — FIX — package `comparisons`
Peak memory is `common.peak_rss_mb()` as in every stage; nothing is written to `/proc` (4).

#### DIRECTION-111 — FIX — package `comparisons`
`run_stage(out, opts)` reads `opts.memory_gb` (I/O blocks through `common.chunk_size`) and is called by cli like every
converted stage (1.2); preflight uses `need()` (3.2).

#### DIRECTION-112 — FIX — package `comparisons`
Selection reads dd rows and gene column blocks; no D x G float array is held except the BH copy of level_dd (8 B per
test, counted); reads are float32 (3.1).

#### DIRECTION-114 — KEEP — package `comparisons`
THREADS workers over fixed compute units with one writer in key order (1.2).

#### DIRECTION-115 — KEEP — package `comparisons`
Text and JSON through the common writers (tmp file and `replace_file`); `_NpyRows` becomes `_NpyBlockReader` (2.1).

### 11.2 Items routed from the core audit

#### CORE-07 — DELETE — package `contract`
comparisons and comparisons_view use none of `common.ARROW`, `ARROW_ASCII` or the other deprecated names of contract 3.7
(`test_contract.deprecated_unused` on both modules). The names stay importable while `direction.py`, `direction_view.py`
and the unconverted surfaces import them (6.2, `legacy_imports`); `contract--final` deletes them in round 9, after
explorer-export deletes the legacy modules in round 8.

#### CORE-125 — XREF — package `contract`
`comparisons.run_stage(out, opts)` takes no data folder (1.2) and reads no cell-line metadata or genotype record;
genotype groups are tested by the xref genotype part through `comparisons.test_groups` (9.3). `STAGE_MODULE` already
maps comparisons -> `comparisons` (contract 2.4); `HARDLINK_DIRS` is derived from the stage folders: request
`comparisons--1`, contract change C2.

### 11.3 Items routed from the vault audit

#### VAULT-42 — LABEL-FREE — package `comparisons`
`line_sets.lines_low` and `lines_other` are `list<int32>` key_ref columns of line keys (2.5); the vault reads them
through comparisons_view when it converts in round 6 (spec input vault, 9.3) and splits no text into line names.

#### VAULT-48 — OPTION-OFF — package `xref`
comparisons holds no positive-control list and no label family rule; control results appear only in the xref layer as
numbers with `--with-suite-lists` (spec input xref, 9.3); the vault drops `_dir_label_family` and `_dir_positive` when
it converts.

### 11.4 Items routed from the lookups-explorer audit

#### LOOKUPS-EXPLORER-25 — DELETE — package `lookups`
`_dir_rows`, `_dir_legend`, `_gene_tests_text` and their `cap_keep` are replaced in round 7 by comparisons_view
`block_text` / `gene_rows` (6.1; spec input lookups, 9.3). Until then the legacy query prints no direction rows on an
output without `direction/`.

#### LOOKUPS-EXPLORER-40 — DELETE — package `lookups`
`_is_direction_source` and `_unmeasured_source` are replaced by the comparisons_view gene block (the set the gene
defines and its rows as a target; 6.1).

#### LOOKUPS-EXPLORER-53 — DELETE — package `lookups`
`_dir_drug` and `_dir_groups_block` are replaced by `comparisons_view.dd_rows` (cells, selectivity, level_dd; 6.1);
drug-target classes are xref tables.

#### LOOKUPS-EXPLORER-61 — DELETE — package `lookups`
`_dir_pair` is replaced by `comparisons_view.pair_rows` (6.1), every row, order of 6.1.

#### LOOKUPS-EXPLORER-93 — DELETE — package `explorer-data`
`a_groups` and `e_dg` are replaced by a comparisons data file built from `line_sets.parquet` and the set-test files in
key order (numbers only; spec input explorer-export, 9.3).

#### LOOKUPS-EXPLORER-110 — DELETE — package `explorer-data`
The exception fallback is removed: when the comparisons stamp exists its files are read; an output without comparisons
is reported by the stage state, not by a caught exception.

#### LOOKUPS-EXPLORER-219 — DELETE — package `explorer-data`
`export.FOLDERS` and `FOLDER_STAGE` name `comparisons` instead of `direction` (spec input explorer-export, 9.3).

### 11.5 Items routed from the review-data-docs audit

#### REVIEW-DATA-DOCS-94 — FIX — package `comparisons`
`review/dossier.py` is deleted by surfaces-base (round 2); the dossier's comparisons section is
`comparisons_view.dossier_section` (6.1), headed by the file and kind, with no direction words (request
`comparisons--3`).

#### REVIEW-DATA-DOCS-95 — FIX — package `comparisons`
No arrow, grade or sign text: `comparisons_view.row_text` gives numbers and column names only (6.1); surfaces renders it
(request `comparisons--3`).

#### REVIEW-DATA-DOCS-96 — FLAG — package `comparisons`
No `cap_keep`: comparisons_view orders by log10_q, log10_p, keys and shows the first n with `common.cap_rows` and
`common.k_of_n` (6.1); no flag or alert changes which rows are shown.

#### REVIEW-DATA-DOCS-97 — FIX — package `comparisons`
Every block lists rows of every q with "k of N tests" (N from `genes.parquet`, `drugdoses.parquet`, `lines.parquet` or
the file) and the path of the file holding all N (6.1); no q gate.

#### REVIEW-DATA-DOCS-134 — FIX — package `comparisons`
The unmeasured-source and pair tails are replaced by the gene and pair blocks of comparisons_view (6.1), numbers only;
request `comparisons--3`.

#### REVIEW-DATA-DOCS-151 — OPTION-OFF — package `xref`
comparisons reads no `drug_classes.json` field; drug-target comparisons are an xref table written only with
`--with-suite-lists`, without a sign (spec input xref, 9.3).

#### REVIEW-DATA-DOCS-157 — OPTION-OFF — package `xref`
`linked_targets` is read only by the xref suite-list part with `--with-suite-lists`; no comparisons number uses it.

#### REVIEW-DATA-DOCS-159 — OPTION-OFF — package `xref`
Trap classes change no comparisons number (no class is read); the xref suite-list part may list them with
`--with-suite-lists`.

#### REVIEW-DATA-DOCS-199 — FIX — package `docs`
docs/DESIGN.md:332-408 is replaced by the comparisons text of section 7 (request `comparisons--2`).

#### REVIEW-DATA-DOCS-200 — OPTION-OFF — package `docs`
DESIGN.md:355-357 control list lines removed by request `comparisons--2`; the lists are xref suite lists written with
`--with-suite-lists` (COMPLETENESS-10: the change is a docs edit, as 80-harness-docs 11.4 states).

#### REVIEW-DATA-DOCS-201 — FIX — package `docs`
DESIGN.md:390 names `comparisons_view` as the reader of comparisons for every surface; the old modules stay importable
until round 8 (request `comparisons--2`).

#### REVIEW-DATA-DOCS-203 — FIX — package `docs`
DESIGN.md:402-405 shows the row text of 6.1 (numbers and column names; no arrow, grade or sign word) (request
`comparisons--2`).

#### REVIEW-DATA-DOCS-217 — FIX — package `comparisons`
`docs/direction.md` is deleted; `docs/comparisons.md` (section 7) describes the comparisons with no arrows.

#### REVIEW-DATA-DOCS-218 — FIX — package `comparisons`
`docs/comparisons.md` has no grades or tiers; flags are described in `docs/flags/comparisons.md`.

#### REVIEW-DATA-DOCS-223 — FIX — package `comparisons`
No reading guide and no sign words; `docs/comparisons.md` defines each column's arithmetic (section 7).

#### REVIEW-DATA-DOCS-224 — FIX — package `comparisons`
No text about what a result means; section 7 gives definitions and counts only.

#### REVIEW-DATA-DOCS-227 — TEST — package `comparisons`
Arrangement, subsample and control seeds are `label_free_seed` of keys and sizes (2.1); `seeds_label_free` (8.1) and
invariance variant P (8.2 step 5) test them; organ shuffles are not in the stage.

#### REVIEW-DATA-DOCS-228 — TWIN — package `comparisons`
Every response test has its uncorrected twin test (2.6 step 8; DIRECTION-29); section 7 describes both.

#### REVIEW-DATA-DOCS-229 — FIX — package `comparisons`
No sign column in any comparisons file and no sign text in `docs/comparisons.md`; xref's D2 tables carry no sign either
(xref spec).

#### REVIEW-DATA-DOCS-230 — FIX — package `comparisons`
No heavily-mutated-line handling, expected-false-share alert or same-locus constant: every line and row is kept, with
counts and k of N (2.5-2.10).

#### REVIEW-DATA-DOCS-231 — FIX — package `comparisons`
No synthetic example with a reading; `docs/comparisons.md` gives definitions only.

#### REVIEW-DATA-DOCS-232 — FIX — package `comparisons`
The low-count set paragraph of section 7 defines the sets by the count rule; no 'may raise' wording, no programme
threshold (overlaps are counts and flag F13).

#### REVIEW-DATA-DOCS-234 — NUMBERS-ONLY — package `comparisons`
`r_swapped`, `log10_p_r_diff` and `kappa` are kept (2.11); no clear/unclear reading; flag F20 marks rows by its rule.

#### REVIEW-DATA-DOCS-236 — OPTION-OFF — package `xref`
`P53_TARGETS`, `NRF2_TARGETS` and the KRAS reference leave the stage (1.4); any such list is an xref suite list written
with `--with-suite-lists`.

#### REVIEW-DATA-DOCS-237 — FIX — package `comparisons`
No grade wording anywhere in comparisons files, docs or view texts (`no_interpretation_columns`).

#### REVIEW-DATA-DOCS-238 — FLAG — package `comparisons`
`flagged_dd_share` is a flag_tally and F6 `resp_test_flagged_dd_share_ge` a registry flag (5); no alert or grade depends
on it.

#### REVIEW-DATA-DOCS-241 — FIX — package `comparisons`
Every tested row is written with `log10_q` and `log10_q_set`; no q gate (section 0, 2.7-2.12).

#### REVIEW-DATA-DOCS-242 — OPTION-OFF — package `xref`
The compiled controls (TP53 targets, KEAP1 targets, the KRAS G12C drug, TOP2 poisons) are xref suite lists with
`--with-suite-lists`; comparisons' controls are random sets and control targets (2.10).

#### REVIEW-DATA-DOCS-243 — FIX — package `comparisons`
No results text in the docs; the delivery reports the numbers of 8.2.

#### REVIEW-DATA-DOCS-244 — SCHEMA — package `comparisons`
No comparisons file has a grade, sign or reading column (`no_interpretation_columns`, 8.1); old `direction/` files stay
readable by the legacy `direction_view` until round 8 (6.2).

#### REVIEW-DATA-DOCS-296 — FIX — package `docs`
docs/method.md:292-327 is replaced by the method paragraphs of section 7 (request `comparisons--2`).

#### REVIEW-DATA-DOCS-301 — FIX — package `docs`
docs/method.md:356-359: 'upstream' and 'downstream' are removed; the comparisons are named by their files (request
`comparisons--2`).

#### REVIEW-DATA-DOCS-303 — FIX — package `docs`
docs/method.md:388: the control-table row becomes the random sets and control targets of 2.10 with their counts (request
`comparisons--2`).

#### REVIEW-DATA-DOCS-308 — FIX — package `docs`
docs/quick-start.md:134-144 is replaced by a short form of section 7 and the look-up blocks of 6.1 (request
`comparisons--2`).

#### REVIEW-DATA-DOCS-353 — FIX — package `docs`
README.md:93 stage row: "comparisons - groups of lines compared and per-line values correlated; every test with its p
and q" (request `comparisons--2`).

#### REVIEW-DATA-DOCS-370 — FIX — package `docs`
README.md:404 package row names `comparisons.py` and `comparisons_view.py`, with the old modules importable until round
8 (request `comparisons--2`).

### 11.6 Items routed from the tests audit

#### TESTS-07 — NUMBERS-ONLY — package `comparisons`
`tests/synth_plants/comparisons.py` declares the plants the checks use under a truth section `comparisons` with numbers
only (gene, lines, factors); request `comparisons--4` asks the harness to drop the `expected` texts of
`make_synthetic_tahoe.py:1690-1705` and `second_wave_truth`.

#### TESTS-44 — DELETE — package `comparisons`
`checks::lookup_direction` is retired (8.4) with replacement `test_comparisons::view_rows` (numbers, keys, k of N) and
deleted by the harness (request `comparisons--4`).

#### TESTS-45 — DELETE — package `comparisons`
`checks::map_direction` (which wrote beside OUT/map) is retired with replacement `-` (8.4) and deleted by the harness;
checks write only under their work directory.

#### TESTS-46 — DELETE — package `comparisons`
The `direction_checks` blocks are retired (8.4) with the replacements named there and deleted by the harness; genotype
comparisons are tested by validate-genotype's `test_xref_genotype`.

#### TESTS-55 — DELETE — package `comparisons`
The drug-dose list block (`_flags_text`, 'artifact flags') is retired with `-` and deleted (8.4).

#### TESTS-66 — DELETE — package `comparisons`
The drug-target class block is retired with `-` and deleted (8.4); the D2 drug-target table is tested in `test_xref`.

#### TESTS-80 — DELETE — package `comparisons`
The section-10 p53 counting block is retired with `-` and deleted (8.4); `P53_TARGETS` leaves the stage.

#### TESTS-113 — DELETE — package `comparisons`
`test_fix_back::baseline_absent`, `coabsent_distance`, `changed_notes` and the output check `direction_notes` are
retired with `-` and deleted (8.4).

#### TESTS-121 — DELETE — package `comparisons`
`tests/test_direction.py` is deleted; `tests/test_comparisons.py` (8.1) checks p, q, contrasts, counts, keys and k of N;
the `v5_checks` blocks of `checks.py` are retired (8.4).

#### TESTS-122 — FIX — package `comparisons`
`test_scale --stages comparisons --genes 62713` measures the stage at full width against `need()` (8.2 step 7); no
linear extrapolation and no fixed `MEM_LIMIT_GB`.

#### TESTS-123 — TEST — package `comparisons`
Toy inputs come from the harness toy fixture writer, which writes the real file set with `_parts.json` and closes its
memory maps (8.1); `row_groups_fixed` compares the stage's own parts files.

#### TESTS-126 — TEST — package `comparisons`
Planted genes and lines are read from the truth file and mapped to keys through the key tables (8.1 output checks); no
name or line list is written in the test.

#### TESTS-128 — TEST — package `comparisons`
`seeds_label_free` (8.1) and invariance variant P (8.2 step 5).

#### TESTS-130 — DELETE — package `comparisons`
`tests/fixtures/direction_v2_seed0.tsv`, `direction_v5_seed0.tsv`, `direction_v6_seed0.tsv` are deleted;
`tests/fixtures/comparisons_seed0.tsv` (keys, contrasts, p, q) is written by `test_comparisons.py --write-fixture` (8.1
`fixture_rows`).

### 11.7 New items

#### COMPARISONS-N01 — FIX — package `comparisons`
Plain-file block I/O. Arrays and column temporaries larger than 64 MB are written and read in row blocks with plain file
calls (`_NpyBlockWriter`, `_NpyBlockReader`; 2.1): no memory map is created for them, so resident memory holds only the
blocks in use and no map blocks a replace or delete on Windows. Check `no_large_memmap`.

#### COMPARISONS-N02 — FIX — package `comparisons`
Exact enumeration of arrangements. When a set has at most PERMS + 1 arrangements of its side labels, every arrangement
is used (2.6 step 1): the own permutation p is exact (smallest value 1 / n_arr) and has no 1 / (PERMS + 1) floor;
`line_sets.exact` and `n_perms` record it. Decides the brief's open question (section 4). Check `exact_enumeration`.

#### COMPARISONS-N03 — FIX — package `comparisons`
log10 p and q without a floor. p and q are stored as log10 values only, computed with `logsf` (t, chi-square,
generalised Pareto), with no 1e-300 floor (2.1, 2.6). Check `no_p_floor`.

#### COMPARISONS-N04 — FIX — package `comparisons`
Random sets tested on every kind. The random line sets are tested on responses, baselines, cells and selectivity against
every gene and drug-dose (2.5, 2.7-2.9), so every kind has a negative-control rate at its family's cut (2.10).

#### COMPARISONS-N05 — FIX — package `comparisons`
Own BH families for controls and random sets. Control-target rows and random-set rows are BH families of their own
(2.1), so they change no q of the low-count family.

#### COMPARISONS-N06 — FIX — package `comparisons`
Fixed compute units. Compute blocks depend only on the data and the constants of 1.4; `chunk_size` sets only I/O block
sizes, so every file is byte-identical for any `--memory-gb` and `TAHOEMAP_TEST_CHUNKS` (2.1). Check `row_groups_fixed`,
variants chunks:min and chunks:7.

#### COMPARISONS-N07 — TWIN — package `comparisons`
Level twins. Level pairs and level-cells tests keep `log10_p_uncalibrated`, `r_unadjusted` / `log10_p_unadjusted` (no
covariates) and, for pairs, `r_resp_uncorrected` / `log10_p_resp_uncorrected` (2.11, 2.12).

#### COMPARISONS-N08 — SCHEMA — package `comparisons`
`comparisons.test_groups`. One public implementation of the set test for line groups given by a caller, with optional
strata (1.2); the xref genotype part uses it for genotype groups and organ-stratified variants. Check `test_groups_api`.

#### COMPARISONS-N09 — SCHEMA — package `comparisons`
`comparisons_view`. The reader of comparisons for every surface: row look-ups by gene, set, drug-dose, line and pair,
numbers-only row texts, "k of N", the order of 6.1, and `dossier_section` for surfaces (6.1). Check `view_rows`.

#### COMPARISONS-N10 — FIX — package `comparisons`
Legacy direction modules and old outputs. `direction.py` and `direction_view.py` stay unchanged and importable with
every name they import; once comparisons lands a fresh run writes no `direction/`, and the legacy surfaces show no
direction rows; an old `direction/` folder is left in place (6.2). Checks `legacy_imports`, `legacy_without_direction`.

#### COMPARISONS-N11 — FIX — package `comparisons`
`need()` counted from the inputs. S0, the target rows and the level-pair rows are counted from the inputs when they
exist, else estimated (with `--relations-top` for R2) and reported as `disk_bound` (3.2).

#### COMPARISONS-N12 — LABEL-FREE — package `comparisons`
Random set sizes and acceptance rule. Random sets take the side sizes of the low-count sets at evenly spaced positions
of the cset order and are accepted by abs(phi) to the low-count sets only (2.5); no genotype group or organ enters.

