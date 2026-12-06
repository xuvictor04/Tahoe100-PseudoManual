# 20 - Package `tables` (round 3)

Binding inputs: `plan/brief.md` (A1-A6, D1-D5, section 4 lessons), `plan/spec/01-contract.md` (version 2.0.0; nothing
here contradicts it; the changes this package needs are listed in section 11 and returned as contract_changes),
`plan/spec/audit/tables.md` (inventories TI-01..TI-26, MI-01..MI-08, items TABLES-01..135) and the routed items of the
other audits. Code converted: `tahoemap/tables.py` at e1e107c (VERSION 7, 2,746 lines).

## 0. Summary

The tables stage turns the finished numbers of effects and tensor into per-entity tables. After this package:
- it reads only `atlas/`, `atlas/effects/`, `tensor/` and three label columns of the cell-line metadata
  (`cell_name`, `Cell_ID_DepMap`, `Cell_ID_Cellosaur`); it imports nothing from `mechanisms`, `reference`, `xref`,
  reads nothing under `reference/` or `xref/` and no file of `tahoemap/data/` (A2, TABLES-03, TABLES-114);
- every number depends only on counts and the design (A1); every row order and tie-break uses `keys.py` keys (A6);
- every (gene, drug-dose) pair (new file `tables/gene_dd.parquet`), every (gene, line) pair, every (drug-dose, line)
  pair, every well pair on a plate, every drug-dose pair sharing a plate, every plate pair and every dose pair of a
  drug is written (A4, D5); `tables/drug_effects.parquet` stays, as a legacy file in its e1e107c form, until its last
  reader lands (section 6.2);
- no number, row, order or cut depends on a flag or a flag threshold (A3); flags are registry entries written under
  `tables/flags/` and in flag-role columns; the 'clean' matrix, the tiers, `has_artifact`, `FLAG_TEXT` and every
  pattern or verdict word are gone from the numeric code (A5);
- corrected values carry their uncorrected twins (D1); the vehicle is whatever `common.is_vehicle` says (D4);
- the cell-cycle share, slopes and module correlations, the translation-inhibitor token, the noise-RNA name class,
  `salt_base`, Tahoe and ChEMBL annotations, mechanism classes and TP53 status leave the stage (xref, round 5;
  genotype, round 6);
- the touching-well rule (neighbouring wells) becomes numeric pair tables (`tables/well_pairs.parquet`,
  `tables/dd_pairs.parquet`) plus inert pair-level flags;
- the deprecated e1e107c names other modules import stay importable from a legacy module `tahoemap/tables_legacy.py`
  until their importers land (section 6).

Owned files (contract 7.3):
- `tahoemap/tables.py` (converted), `tests/test_tables_rules.py` (rewritten);
- new: `tahoemap/schema_parts/tables.py`, `tahoemap/data/flags/tables.json`, `docs/flags/tables.md`,
  `tests/retire/tables.txt`, `tests/synth_plants/tables.py`, `tahoemap/tables_legacy.py` (C1, contract 7.3),
  `tahoemap/surface_parts/tables.py` (dossier section readers, FEASIBILITY-3; section 11),
  `plan/requests/tables--final.md` (standing final request), `plan/notes/tables.md`, `plan/deliveries/tables.md`.

Stage version: `tables.VERSION = 8` (above 7, contract 2.4). `tables.CONTRACT = "2.0.0"`.

---------------------------------------------------------------------------------------------------------------------

## 1. Inputs and the stage plan

### 1.1 Inputs

Every input is named once, in the module dict `tables.INPUTS` (key -> OUT-relative path), so a name chosen by core's
spec is one edit. Arrays are opened with `np.load(mmap_mode="r")` per chunk and closed after the slice is copied
(section 4). A missing required input stops the stage with a message naming the file and the stage that writes it
(TABLES-42, TABLES-49); no input has a fallback computation. Axes: `gene` (G, key order `col`), `dd` (D, key order
`dd`, vehicle drug-doses included, CORE-81), `line` (L), `well` (N), `plate` (P), `vp` (VP), `drug` (DR).

| Key | Path (core's names may differ; see 10.1) | Shape / columns | Required |
|---|---|---|---|
| keys | `atlas/effects/keys/{genes,lines,plates,wells,drugs,dds,vps}.parquet` | contract 3.3.7 | yes |
| lfc, lfc_W0 | `atlas/effects/DD_lfc.npy`, `DD_lfc_W0.npy` | D x G float32 | yes |
| z, z_unscaled | `atlas/effects/DD_z.npy`, `DD_z_unscaled.npy` | D x G float32 | yes |
| q_up, q_down, q_up_u, q_down_u | `atlas/effects/DD_qup.npy`, `DD_qdn.npy`, `DD_qup_unscaled.npy`, `DD_qdn_unscaled.npy` | D x G float32 | yes |
| lq_up, lq_down | `atlas/effects/DD_log10_qup.npy`, `DD_log10_qdn.npy` (log10 q computed in float64 by effects) | D x G float32 | yes |
| lq_up_u, lq_down_u | `atlas/effects/DD_log10_qup_unscaled.npy`, `DD_log10_qdn_unscaled.npy` | D x G float32 | yes |
| call, call_u | `atlas/effects/DD_call.npy`, `DD_call_unscaled.npy` (core's call rule, Q_CUT and LFC_MIN) | D x G int8 | yes |
| poseff | `atlas/effects/DD_poseff.npy` | D x G float32 | yes |
| plate_offset | `atlas/effects/plate_offset.npy` (vehicle offset per plate and gene) | P x G float32 | yes |
| plate_scale_gene | `atlas/effects/plate_scale_gene.npy` (z divisor per plate-dose group and gene) | VP x G float32 | yes |
| plate factors | `atlas/effects/vps.parquet` (factor_raw, factor, n_peer_groups per plate-dose group) | VP rows | yes |
| line_cpm | `atlas/effects/line_cpm.npy` | L x G float32 | yes |
| dl arrays | `atlas/effects/DD_A.npy`, `DD_Az.npy`, `DD_beta.npy`, `DD_rcor.npy` and every array core's FileSpecs mark `twin_of` one of them (`DD_A_uncorrected`, `DD_beta_uncorrected`, `DD_rcor_uncorrected`, ...) | D x L float32 | yes |
| core tables | `atlas/effects/{genes,lines,plates,wells,drugdoses}.parquet` (core 3.10: pooled_cpm, median_line_cpm; wells `dd`, `vp`, `slot`, `well`, `n_cells`, `used_in_dd`; drugdoses `used_w`, `n_wells`, `n_wells_all`, `n_genes_up` ...) | as written by core | yes |
| DDL | `tensor/DDL_z.npy`, `DDL_lfc.npy`, `DDL_lfc_W0.npy`, `DDL_z_unscaled.npy` | G x D x L, float32 or float16 (`--tensor-dtype`) | yes |
| well_umi | `tensor/well_umi.npy` | N float | no: absence recorded in `info.json["missing_inputs"]`, `wells.umi_total` NaN; a length other than N is an error (TABLES-92) |
| core flags | `atlas/effects/flags/*`, `tensor/flags/*` (read with `flags.read_mask` / `flags.read_set`): `line_cpm_lt_frac_median_line`, `line_cpm_lt_frac_pooled_cpm` (line, gene), `dd_gene_position_donors_lt_min` (dd, gene), the gene, line, well, plate, dd and vp flags | registry levels | for flag-role and legacy units only |
| legacy inputs | `atlas/effects/drugdose.csv` `flags`, `tensor/line_measured.npy`, `atlas/effects/DD_posunc.npy` (core legacy units) | as core 3.11 | for legacy units only (6.3) |
| line labels | Tahoe cell-line metadata columns `cell_name`, `Cell_ID_DepMap`, `Cell_ID_Cellosaur` through `atlas/file_index.json` | label columns | no: absence recorded in `missing_inputs`; label columns '' |

Not read any more by the numeric code: `atlas/effects/W2.npy`, `modules.json` (deleted by core), `failed_wells.csv`
(core flags failed wells, `well_cells_low_same_drug_high`), `expr_mask.npy`, `plate_scale.csv`, the legacy CSV views
of core (only `tables_legacy` reads `drugdose.csv` flags, `tensor/line_measured.npy` and `DD_posunc.npy`, for legacy
units), every `reference/` file, `tahoemap/data/drug_classes.json`, the gene metadata beyond the key table labels.

### 1.2 Stage interface

```python
CONTRACT = "2.0.0"
VERSION = 8
def run_stage(out: str, opts: argparse.Namespace) -> dict      # returns the stamp "info" (dims, rows, minutes)
def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need
```
- `run_stage` does not call `stamp_stage` (cli stamps). It reads `opts.memory_gb`; no other option changes a tables
  value. tables declares no `Option` of its own; the legacy `chunk` / `mem_gb` arguments of `tables.run` are gone
  (`cli.LEGACY_OPTIONS` entries for tables are replaced by nothing: `--memory-gb` drives the chunks).
- No random number is drawn anywhere in the stage (no seed). Every order is a key order (section 2.1).
- Numeric warnings: no global `np.errstate` / `warnings.simplefilter` (TABLES-27). The functions where NaN is the
  defined result (division by a zero count, log of zero, median of no value) wrap only that expression in
  `np.errstate(invalid="ignore", divide="ignore")`; `info.json["nan_counts"]` counts NaN, +inf and -inf per written
  float column (2.18).

### 1.3 Phases

All phases run in one process, in this order; each phase frees its arrays before the next (`del` and
`common.close_memmap`).

| Phase | Reads | Writes | Chunking |
|---|---|---|---|
| A calibration | DDL_z, z | the per-line cut t (kept; info.json block 2.18) | genes, `chunk_size(memory_gb, BYTES_PER_GENE_A, G, FIXED_A)` |
| B0 signs | DD_call (memory map, never copied whole), z | `s3` (int8 D x G: sign of z where abs(z) >= NB_Z) | genes, column blocks of `ROW_GROUP_GENES` |
| C neighbour | keys and core wells, DD_call, `s3`, z rows | well_pairs, dd_pairs | genes, `chunk_size(memory_gb, BYTES_PER_GENE_C, G, FIXED_C)` for the products |
| D1 flags | dd_pairs, plate pairs, D x G inputs by dd row blocks | F12 (plate, plate_b), then F7-F11 (dd, dd_b), then F1-F4 (dd, gene) through `flags.write` (section 5) | dd blocks, `chunk_size(memory_gb, BYTES_PER_DD_D, D, FIXED_D)` |
| B gene pass | DDL_* (4 arrays), every D x G input by column slices, line_cpm, the dd x gene flag masks (flag-role and legacy units only) | gene_dd, line_effects, drug_line_top and the legacy drug_effects (PartWriters); per-gene columns of genes; accumulators of drug_line_response, drug_dose_pairs, drugdoses | genes, `chunk_size(memory_gb, BYTES_PER_GENE_B, G, FIXED_B)`; row groups of `ROW_GROUP_GENES` genes independent of the chunk (2.1) |
| D2 flags | the drug_line_response accumulators | F5, F6 (dd, line) | whole (D x L) |
| E views | keys, core tables, accumulators, flag masks | genes, drugdoses, drugs, drug_dose_pairs, lines, plates, plate_dose_groups, plate_pairs, wells, drug_line_response, GMT files and gmt_sets, legacy units of these files | whole tables (small) |
| F text | everything above | info.json, README.md | - |

The flags that rows of the gene pass carry (flag-role and legacy units) are computed before it (D1), so no gene-pass
file is written twice; no number of the gene pass reads a flag (A3). Flags 6 and 7 need the gene pass's counts and
are computed after it (D2); no gene-pass unit carries them. Flag numbers F1-F12 are those of section 5.

### 1.4 Parameters and thresholds

Numeric parameters (module constants of `tahoemap/tables.py`, registered as `Param` in
`tahoemap/schema_parts/tables.py`, written to `info.json["parameters"]`; they define statistics, never flags):

| Name | Value | Unit | Definition |
|---|---|---|---|
| `LINE_Z` | 2.0 | z | per-line count rule of gene_dd n_lines_up / n_lines_down: per-line z >= LINE_Z and lfc >= LFC_MIN (and the mirror) |
| `STRONG_LFC` | log2(1.5) = 0.5849625 | log2 | per-line count rule of line_effects: per-line z >= t and lfc >= STRONG_LFC (and the mirror) |
| `NULL_POOLED_Z` | 2.0 | z | calibration null: per-line z of (gene, drug-dose) pairs with pooled |z| < this |
| `LINE_Z_FLOOR` | 4.0 | z | calibration: t is the smallest grid value >= this with expected chance count <= LINE_CHANCE_MAX |
| `LINE_CHANCE_MAX` | 0.05 | count | calibration: tail(t) x n_ref <= this |
| `CAL_STEP` | 0.05 | z | calibration grid step and histogram bin width |
| `CAL_Z_MAX` | 50.0 | z | calibration grid end; |z| above it fall in the last bin |
| `RMS_CLIP` | 10.0 | z | drug_line_response rms_z clips per-line z at +-this (rms_z_unclipped beside it) |
| `SEL_MAD_FLOOR` | 0.25 | log2 | sel_z denominator floor |
| `TOP_CELLS` | 15 | rows | drug_line_top rows per gene and direction (k of N, N = n_cells_passing) |
| `TOP_GENES` | 15 | genes | drugdoses top_up_cols / top_down_cols length (k of N, N = n_genes_up / n_genes_down) |
| `MIN_ACTIVE_GENES` | 10 | genes | drugs lowest_active_dose_index: a dose counts when its called genes >= this |
| `NB_Z` | 3.0 | z | neighbour statistics: s3 = sign(z) where |z| >= NB_Z |
| `NB_TOPK` | 30 | genes | neighbour statistics: the partner's top called genes for top_share |
| `NB_DOSE_TOPK` | 10 | genes | neighbour statistics: the top shared genes for dose_k |
| `ROW_GROUP_GENES` | 256 | genes | genes per row group of the partitioned tables (fixed; never from memory) |
| `MAX_LINES_LISTED` | 12 | lines | legacy units only (drug_effects lines_up / lines_down text); deprecated |

`LFC_MIN` (log2 1.2) and `Q_CUT` (0.10) are core's parameters (`atlas_core.LFC_MIN`, `atlas_core.Q_CUT`); tables
reads them as `atlas_core.LFC_MIN` / `atlas_core.Q_CUT` and assigns no module-level copy (contract 5.9; the
deprecated aliases `tables.LFC_MIN` / `tables.Q_CUT` are served by `tables_legacy`, section 6).

Flag thresholds (registry only, read with `flags.threshold` inside FLAG_FUNCTIONS; section 5): the e1e107c constants
`PLATE_SCALE_FLAG` 1.2, the poseff limit 0.2, `SEL_Z` 3.0, `SEL_MIN_GENES` 20, `DEPLETE_Z` -3.0, `NB_MIN_SIG` 30, the
literal 10 (`ntop >= 10`, TABLES-20), `NB_MIN_SHARED` 10, `NB_SHARE` 0.5, `NB_TOP_SHARE` 0.3, `NB_OTHER` 0.2,
`NB_DOSE_MIN` 3, `NB_GENE_Z` 2.0, the replicate-plate share 0.5 and the vehicle-sign limit log2(1.2). Registry
threshold names (section 5) are chosen so that no tables module constant equals a threshold name upper-cased
(`test_contract.one_definition`).

Removed (no replacement in tables): `KEEP_Z` (no keep rule; deprecated alias only), `CAL_MAX_GENES` (every gene
enters the calibration), `MIN_SD_DD` (response_sd for k >= 2), `RESPONSIVE_MIN_DD` (cosines over every gene),
`CC_*`, `PATTERNS`, `NB_TIERS`, `NB_ORIENT` words, `ABUNDANCE_UNTRUSTED`, `T_UNREL`, `DD_FROM_DRUGS`, `UM` (all
deprecated aliases in `tables_legacy`).

---------------------------------------------------------------------------------------------------------------------

## 2. Output files: FileSpecs and algorithms

All FileSpecs below live in `tahoemap/schema_parts/tables.py` (`PACKAGE = "tables"`, `stage = "tables"`,
`package = "tables"`). Column tables give `name | dtype | role | definition`; `key`/`key_ref` columns name their
entity in brackets; `twin` columns name the unit they twin (`twin_of`). Units marked (L) are legacy units (contract
7.2; definition starts `legacy:`; section 6 lists their content, readers and removal). Every definition is a formula
or a count; no definition holds a word of `common.BANNED_WORDS`.

### 2.1 Conventions used by every file
- Keys: `col` (gene), `dd` (drug-dose), `line`, `w` (well), `plate`, `drug_rank` (drug), `vp`: the indices of
  `atlas/effects/keys/*.parquet`. Every array axis of core is already in key order (CORE-77..80); tables never
  reorders by a label.
- Call (TABLES-04 KEEP; TABLES-47 twin): `call = DD_call[d, g]` of effects (+1 when q_up < Q_CUT and lfc >= LFC_MIN,
  -1 for the mirror, else 0; core's one definition, computed from log10 q); `call_unscaled = DD_call_unscaled[d, g]`
  (the same rule on the unscaled q; lfc is shared because the plate factor changes z and q only). tables copies the
  calls and counts them; it does not restate the rule.
- Per-line masks for one gene chunk, with `Z = DDL_z`, `Zu = DDL_z_unscaled`, `X = DDL_lfc`, `X0 = DDL_lfc_W0`
  (cast to float32 per chunk), shape (c, D, L): `fin = isfinite(Z)`; `up2 = (Z >= LINE_Z) & (X >= LFC_MIN)`,
  `dn2 = (Z <= -LINE_Z) & (X <= -LFC_MIN)`; `upT = (Z >= t) & (X >= STRONG_LFC)`,
  `dnT = (-Z >= t) & (-X >= STRONG_LFC)`; `pT = Z >= t`, `nT = Z <= -t`; the `_u` masks are the same with `Zu`.
  No per-line value is set to NaN by core's line flags (`line_cpm_lt_frac_median_line`,
  `line_cpm_lt_frac_pooled_cpm`) or any other flag (TABLES-N02): counts run over the lines with a finite value.
- Best of a set (TABLES-55, -65): `argmax` over the key-ordered axis returns the first maximum, which is the smallest
  key; the column `<best>_n_tied` (role tie) = number of other members with a value equal to the maximum. No best is
  chosen over a flag-defined subset (TABLES-56, -64).
- Top-k lists (TABLES-41, -67, -76): `keys.top_k(values, k, key)` with the entity index as key: rows ordered by value
  then key; `n_tied_beyond` (role tie) and the population size N (role statistic) are written beside the list.
- Twin rule (D1) in tables: (1) every column that copies a corrected input value has a twin column copying the
  input's twin (`lfc` / `lfc_W0`, `z` / `z_unscaled`, `log10_q_*` / `log10_q_*_unscaled`, abundance and response
  arrays / their `_uncorrected` arrays); (2) every call and every count of calls has an `_unscaled` twin computed by
  the same rule from the unscaled z or q; (3) a summary chosen by value (best drug-dose of a gene) has an
  `_unscaled` twin chosen by the twin value; (4) clipping has an unclipped twin (`rms_z_unclipped`). Statistics built
  from many values (cosines, sel_z, response_sd, gaps) are written from the corrected values and, where listed, from
  the twins.
- Floats are computed in float64 where a sum, a ratio, a power or a log is formed, then stored with the declared
  dtype. q is printed only through `common.fmt_q(log10_q=...)`.
- Row groups: the gene-partitioned tables are written through `common.PartWriter(out, rel, key="col")`, one
  row group per `ROW_GROUP_GENES` consecutive genes (the last one shorter). The writer buffers chunk output until a
  row group is complete, so row groups and `_parts.json` do not depend on the compute chunk (TABLES-N05; variants
  chunks:min and chunks:7).
- Labels written for convenience (role `label`) come from the key tables; they never decide a row, an order or a
  value.

### 2.2 `tables/gene_dd.parquet` (new; TI-13; TABLES-05, -06, -32, -40, -45..-48, -53, -95)
The every-pair successor of `drug_effects.parquet`. It has a new name because the legacy explorer stops when
`drug_effects.parquet` holds rows outside its e1e107c rule (`explorer.d_verify`, "notable_pairs"); the e1e107c file
stays as a legacy file until explorer-export lands (6.2, TABLES-N09). FileSpec: kind parquet; rows `D*G`; keys (`col`,
`dd`); partition `col`; order `col` asc, `dd` asc; required. Definition: "one row per gene token and drug-dose (every
pair): pooled values from atlas/effects, per-line counts from the tensor".

| column | dtype | role | definition |
|---|---|---|---|
| col | int32 | key (gene) | gene index |
| dd | int32 | key (dd) | drug-dose index |
| lfc | float32 | value | DD_lfc[dd, col]: pooled log2 fold change (effects) |
| lfc_W0 | float32 | twin (lfc) | DD_lfc_W0[dd, col]: the same without the well-position correction |
| fold | float32 | value | 2 ** lfc |
| fold_W0 | float32 | twin (fold) | 2 ** lfc_W0 |
| z | float32 | value | DD_z[dd, col]: pooled z after the plate factor |
| z_unscaled | float32 | twin (z) | DD_z_unscaled[dd, col]: pooled z without the plate factor |
| q_up | float32 | statistic | DD_qup: BH q of the one-sided test z > 0 (effects); 0 where the float32 underflows |
| q_down | float32 | statistic | DD_qdn: BH q of the one-sided test z < 0 |
| log10_q_up | float32 | statistic | log10 of q_up computed in float64 (effects) |
| log10_q_down | float32 | statistic | log10 of q_down computed in float64 |
| q_up_unscaled | float32 | twin (q_up) | DD_qup_unscaled: the up test's q on z_unscaled |
| q_down_unscaled | float32 | twin (q_down) | DD_qdn_unscaled |
| log10_q_up_unscaled | float32 | twin (log10_q_up) | DD_log10_qup_unscaled |
| log10_q_down_unscaled | float32 | twin (log10_q_down) | DD_log10_qdn_unscaled |
| call | int8 | statistic | DD_call[dd, col]: +1 / -1 / 0 (effects' rule, 2.1) |
| call_unscaled | int8 | twin (call) | DD_call_unscaled[dd, col] |
| n_lines_with_value | int16 | statistic | lines l with a finite DDL_z[col, dd, l] |
| n_lines_up | int16 | statistic | lines with up2 (per-line z >= LINE_Z and per-line lfc >= LFC_MIN) |
| n_lines_down | int16 | statistic | lines with dn2 |
| n_lines_up_unscaled | int16 | twin (n_lines_up) | lines with up2 on DDL_z_unscaled |
| n_lines_down_unscaled | int16 | twin (n_lines_down) | lines with dn2 on DDL_z_unscaled |
| lines_up_keys | list<int32> | key_ref (line) | every line with up2, ordered by per-line z descending, then line ascending; length n_lines_up |
| lines_down_keys | list<int32> | key_ref (line) | every line with dn2, ordered by per-line z ascending, then line ascending |
| lfc_vs_dmso | float32 | value | lfc + off[dd, col], off = mean over the drug-dose's used wells w (core drugdoses `used_w`) of plate_offset[plate(w), col] (the per-plate vehicle offset of effects; vehicle = common.is_vehicle); NaN when used_w is empty |
| lfc_vs_dmso_W0 | float32 | twin (lfc_vs_dmso) | lfc_W0 + off[dd, col] |
| n_wells | int16 | design | core drugdoses n_wells of the drug-dose (its used wells) |
| flag_ids | string | flag | `flags.ids_column` of the (dd, gene) flags at (dd, col): F1-F4 and core's `dd_gene_position_donors_lt_min` |

Algorithm (phase B, per gene chunk g0:g1): copy the column slices `[:, g0:g1]` of every D x G input and transpose to
(c, D); compute the masks of 2.1 on the tensor slabs `[g0:g1]`; counts are `mask.sum(axis=2)`; the key lists use
`order = np.argsort(np.where(up2, -Z, np.inf), axis=2, kind="stable")` (stable, so equal z keep line order), the first
`n_lines_up[g, d]` entries of each row, assembled as a `pyarrow.ListArray` from offsets `cumsum(n)` and the flattened
values (no Python loop over rows). `off` is `A @ plate_offset[:, g0:g1]` with `A` the D x P matrix of used-well
counts per plate divided by the used-well count. Rows of the chunk are emitted gene-major (`np.repeat(cols, D)`,
`np.tile(dd, c)`). `flag_ids`: the masks are read per chunk from `tables/flags/<id>.npy` and core's flag file (memory
maps of the column slice, closed after the copy); the set of ids per row is coded as an integer (bit k = mask k) and
mapped through a table of the 2^k id strings, so no Python loop runs over rows.

Sidecar `tables/gene_dd_parts.json` (FileSpec kind json, written by `PartWriter.close`): `format` int64 design;
`key` string design ("col"); `rows` int64 statistic (= D*G); `row_groups.*.rows` int64 statistic;
`row_groups.*.key_lo`, `row_groups.*.key_hi` int64 key_ref (gene). The same sidecar FileSpec form is declared for
`tables/line_effects_parts.json`, `tables/drug_line_top_parts.json` and the legacy `tables/drug_effects_parts.json`.

### 2.3 `tables/line_effects.parquet` (TI-15; TABLES-62..65, -69)
FileSpec: kind parquet; rows `G*L`; keys (`col`, `line`); partition `col`; order `col` asc, `line` asc. Definition:
"one row per gene token and line: counts and best drug-dose over every drug-dose, from tensor DDL_*".

| column | dtype | role | definition |
|---|---|---|---|
| col | int32 | key (gene) | gene index |
| line | int16 | key (line) | line index |
| baseline_cpm | float32 | statistic | line_cpm[line, col] (effects) |
| n_dd_with_value | int16 | statistic | drug-doses with a finite per-line z |
| n_dd_up | int16 | statistic | drug-doses with upT (per-line z >= t and per-line lfc >= STRONG_LFC; t = info.json line_z_threshold) |
| n_dd_down | int16 | statistic | drug-doses with dnT |
| n_dd_up_unscaled | int16 | twin (n_dd_up) | upT on DDL_z_unscaled with the same t |
| n_dd_down_unscaled | int16 | twin (n_dd_down) | dnT on DDL_z_unscaled |
| best_up_dd | int32 | key_ref (dd) | among the drug-doses with upT, the one with the largest per-line z (first in dd order); -1 when none |
| best_up_n_tied | int16 | tie | other drug-doses with upT and the same per-line z |
| best_up_lfc | float32 | value | per-line lfc at best_up_dd (NaN when none) |
| best_up_lfc_W0 | float32 | twin (best_up_lfc) | DDL_lfc_W0 at best_up_dd |
| best_up_z | float32 | value | per-line z at best_up_dd |
| best_up_z_unscaled | float32 | twin (best_up_z) | DDL_z_unscaled at best_up_dd |
| best_down_dd, best_down_n_tied, best_down_lfc, best_down_lfc_W0, best_down_z, best_down_z_unscaled | as up | as up | the mirror with dnT and the smallest per-line z |
| response_sd | float32 | statistic | 1.4826 x median over drug-doses with a finite per-line lfc of abs(lfc - their median); NaN when fewer than 2 |
| response_sd_n | int16 | statistic | the number of drug-doses used by response_sd |
| response_sd_W0 | float32 | twin (response_sd) | the same on DDL_lfc_W0 (its own finite set) |
| expressed | bool | flag | neither `line_cpm_lt_frac_median_line` nor `line_cpm_lt_frac_pooled_cpm` (core) is set at (line, col) |
| e1e107c columns not defined above | (L) | (L) | section 6.2 (symbol, cell_line_id, cell_name, best_*_drug, best_*_dose, best_*_flags, n_dd_*_all, best_*_*_all) |

Algorithm (phase B): counts by `mask.sum(axis=1)` over the dd axis of the (c, D, L) slab; bests by
`np.argmax(np.where(upT, Z, -np.inf), axis=1)` with `-1` where no upT; ties by comparing with the maximum;
`response_sd` by `np.sort` along the dd axis of a (c, L, D) copy (NaN last), the lower and upper middle elements
taken at `(k - 1) // 2` and `k // 2` (`_nanmedian_last` of e1e107c, kept as `tables._median_last`).

### 2.4 `tables/drug_line_top.parquet` (TI-16; TABLES-41, -66..-70; the scope's "drug_line_cells")
The file name stays `drug_line_top.parquet` (file compatibility: query, vault read it). FileSpec: kind parquet; rows
"" (at most `2*TOP_CELLS*G`); keys (`col`, `direction`, `dd`, `line`); partition `col`; order `col` asc,
`direction` desc ("up" before "down"), `rank` asc, `dd` asc, `line` asc. Definition: "per gene and direction, the
first TOP_CELLS (drug-dose, line) cells with direction x per-line z >= t, ordered by that value, then dd, then line;
the full list of cells is tensor/DDL_z.npy (k of N: rows per gene and direction of N = n_cells_passing)".

| column | dtype | role | definition |
|---|---|---|---|
| col | int32 | key (gene) | gene index |
| direction | string | statistic | "up": cells ranked by +z; "down": by -z (the sign of the ranked number, TABLES-70) |
| rank | int16 | order | 1 + number of cells of this gene and direction with a strictly larger ranked value (competition rank) |
| rank_n_tied | int32 | tie | other passing cells of this gene and direction with the same ranked value |
| dd | int32 | key (dd) | drug-dose of the cell |
| line | int16 | key (line) | line of the cell |
| lfc | float32 | value | DDL_lfc[col, dd, line] |
| lfc_W0 | float32 | twin (lfc) | DDL_lfc_W0[col, dd, line] |
| z | float32 | value | DDL_z[col, dd, line] |
| z_unscaled | float32 | twin (z) | DDL_z_unscaled[col, dd, line] |
| pooled_lfc | float32 | value | DD_lfc[dd, col] |
| pooled_lfc_W0 | float32 | twin (pooled_lfc) | DD_lfc_W0[dd, col] |
| pooled_z | float32 | value | DD_z[dd, col] |
| pooled_z_unscaled | float32 | twin (pooled_z) | DD_z_unscaled[dd, col] |
| n_cells_passing | int32 | statistic | N: cells (dd, line) of this gene with direction x per-line z >= t |
| n_tied_beyond | int32 | tie | passing cells after the TOP_CELLS-th with the same value as it (keys.top_k) |
| e1e107c columns not defined above | (L) | (L) | section 6.2 (symbol, drug, dose, cell_name, flags, clean, cc_share) |

Algorithm (phase B): per gene and direction s, `v = s * Z` reshaped to (D*L,), candidates `v >= t`; `keys.top_k(v,
TOP_CELLS, key=dd * L + line)`; one rule for every row (TABLES-68): no row is added or dropped because of a flag
(TABLES-66). Vectorised over the chunk with `np.lexsort((key, -v))` per gene on the candidate cells only.

### 2.5 `tables/drug_line_response.parquet` (TI-17; TABLES-33, -61, -71..-74)
FileSpec: kind parquet; rows `D*L`; keys (`dd`, `line`); order `dd` asc, `line` asc. Definition: "one row per
drug-dose and line: per-line response counts over every gene token, relative counts, and the abundance and response
values of effects".

| column | dtype | role | definition |
|---|---|---|---|
| dd | int32 | key (dd) | drug-dose index |
| line | int16 | key (line) | line index |
| n_genes_with_value | int32 | statistic | gene tokens with a finite per-line z |
| measured | bool | statistic | n_genes_with_value > 0 |
| n_up | int32 | statistic | gene tokens with per-line z >= t |
| n_down | int32 | statistic | gene tokens with per-line z <= -t |
| n_genes | int32 | statistic | n_up + n_down |
| n_up_unscaled, n_down_unscaled, n_genes_unscaled | int32 | twin (n_up, n_down, n_genes) | the same on DDL_z_unscaled |
| rms_z | float32 | statistic | sqrt(sum of clip(per-line z, -RMS_CLIP, RMS_CLIP)^2 / n_genes_with_value); NaN when 0 |
| rms_z_unclipped | float32 | twin (rms_z) | the same without clipping (TABLES-61) |
| rel_log2 | float32 | statistic | log2((n_genes + 1) / (m_line + 1)), m_line = median of n_genes over the measured drug-doses of the line; NaN when not measured |
| sel_z | float32 | statistic | (rel_log2 - median over the drug-dose's measured lines) / max(1.4826 x MAD over those lines, SEL_MAD_FLOOR); NaN when not measured |
| rel_log2_unscaled, sel_z_unscaled | float32 | twin (rel_log2, sel_z) | the same from n_genes_unscaled |
| log2_rel_abundance | float32 | value | DD_A[dd, line] (effects) |
| abundance_z | float32 | statistic | DD_Az[dd, line] |
| response_strength | float32 | value | DD_beta[dd, line] |
| response_r | float32 | statistic | DD_rcor[dd, line] |
| `<column>_uncorrected` | float32 | twin (`<column>`) | for each of the four columns above, the core array its FileSpec marks as twin: `log2_rel_abundance_uncorrected` = DD_A_uncorrected, `abundance_z_uncorrected` = DD_Az_uncorrected (10-core 3.7, OBJECTIVITY-11), `response_strength_uncorrected` = DD_beta_uncorrected, `response_r_uncorrected` = DD_rcor_uncorrected |
| e1e107c columns not defined above | (L) | (L) | section 6.2 (in_growth_analysis, depleted, abundance_trusted, selective, flags, clean, cell_line_id, cell_name, drug, dose, conc) |

Algorithm: accumulators per (d, l) over the gene chunks of phase B (float64 sums, int64 counts); rel_log2 and sel_z
in phase E (`line_selectivity` of e1e107c without the threshold part, kept as `tables._relative_counts`).

### 2.6 `tables/genes.parquet` (TI-10; TABLES-39, -53..-58, -95)
FileSpec: kind parquet; rows `G`; keys (`col`); order `col` asc. Definition: "one row per gene token of the source
vocabulary (every token, zero-read tokens included): keys, labels, and counts and bests over every drug-dose".

| column | dtype | role | definition |
|---|---|---|---|
| col | int32 | key (gene) | gene index |
| token_id | int64 | label (gene, token_id) | source token id |
| symbol | string | label (gene, symbol) | gene symbol ('' allowed) |
| label | string | label (gene, `*`) | symbol; "symbol (ensembl_id)" where the symbol is shared by several tokens; "token <token_id>" for an empty symbol (core's rule and `label_field "*"`, as core's genes.csv label) |
| ensembl_id | string | label (gene, ensembl_id) | source Ensembl id |
| reads_total | int64 | statistic | keys genes.parquet reads_total |
| data_digest | string | key | keys genes.parquet data_digest |
| gene_key_tie_group | int32 | tie | keys |
| gene_key_tie_size | int32 | tie | keys |
| pooled_cpm | float32 | statistic | core genes.parquet pooled_cpm |
| median_line_cpm | float32 | statistic | core genes.parquet median_line_cpm |
| n_dd_with_value | int32 | statistic | drug-doses with a finite z |
| n_dd_up, n_dd_down | int32 | statistic | drug-doses with call +1 / -1 (DD_call) |
| n_dd_up_unscaled, n_dd_down_unscaled | int32 | twin | drug-doses with call_unscaled +1 / -1 |
| best_up_dd | int32 | key_ref (dd) | drug-dose with the largest finite z (first in dd order); -1 when none |
| best_up_n_tied | int32 | tie | other drug-doses with that z |
| best_up_z | float32 | value | z at best_up_dd |
| best_up_lfc | float32 | value | lfc at best_up_dd |
| best_up_lfc_W0 | float32 | twin (best_up_lfc) | lfc_W0 at best_up_dd |
| best_up_log10_q | float32 | statistic | log10_q_up at best_up_dd |
| best_up_unscaled_dd | int32 | key_ref (dd) | drug-dose with the largest finite z_unscaled; -1 when none |
| best_up_unscaled_n_tied | int32 | tie | other drug-doses with that z_unscaled |
| best_up_unscaled_z | float32 | twin (best_up_z) | z_unscaled at best_up_unscaled_dd |
| best_down_* (the nine columns above) | as up | as up | the mirror with the smallest z / z_unscaled and log10_q_down |
| up_z_gap_between_drugs | float32 | statistic | M_r = max z over drug r's drug-doses (finite); largest M_r minus second largest M_r over drugs; NaN unless 2 drugs have a value (design drug key, TABLES-39) |
| down_z_gap_between_drugs | float32 | statistic | the same with -z |
| n_lines_expressing | int16 | flag_tally | lines where neither core line flag of 2.3 `expressed` is set for the token |
| flag_ids | string | flag | `flags.ids_column` of core's gene-level flags (for example `no_reads_in_source`, D5) |
| e1e107c columns not defined above | (L) | (L) | section 6.2 (token, kind, best_*_drug, best_*_dose, best_*_fold, best_*_q, best_*_flags, best_clean_*, n_dd_*_clean, *_specificity_z_gap, noise_rna, corr_with_*, cc_slope_*) |

Not written any more: noise_rna (xref name rule, TABLES-50), corr_with_S / corr_with_G2M, cc_slope_S / cc_slope_G2M
(xref, TABLES-11, -59), best_clean_* (TABLES-56; LOOKUPS-EXPLORER-213).

### 2.7 `tables/drugdoses.parquet` (TI-18; TABLES-75, -76; VAULT-27; MAP-105)
FileSpec: kind parquet; rows `D`; keys (`dd`); order `dd` asc. Definition: "one row per drug-dose (the vehicle's
included): design, wells, call counts, top called genes (k of N), and the drug-dose columns of effects".

| column | dtype | role | definition |
|---|---|---|---|
| dd | int32 | key (dd) | drug-dose index |
| drug_rank | int32 | key_ref (drug) | drug index |
| drug | string | label (dd, drug) | drug label |
| dose | string | label (dd, dose) | dose label |
| conc | float64 | design | parsed concentration (keys dds.parquet) |
| unit | string | design | concentration unit |
| is_vehicle | bool | design | common.is_vehicle of the drug label |
| half | int8 | design | keys.compound_halves of the drug |
| dose_index | int8 | design | position of the drug-dose among its drug's drug-doses in dd order (0 = lowest conc) |
| n_doses | int8 | design | drug-doses of the drug |
| n_wells | int16 | design | core drugdoses n_wells (its used wells; core's n_wells_all is copied below) |
| wells | list<int32> | key_ref (well) | its wells, ascending w |
| plates | list<int32> | key_ref (plate) | distinct plates of its wells, ascending |
| n_genes_with_value | int32 | statistic | gene tokens with a finite z |
| top_up_cols | list<int32> | key_ref (gene) | the first TOP_GENES gene tokens with call +1, by z descending then col (k of N, N = core's n_genes_up) |
| top_up_z | list<float32> | value | z of top_up_cols, same order |
| top_up_lfc | list<float32> | value | lfc of top_up_cols |
| top_up_n_tied_beyond | int32 | tie | keys.top_k n_tied_beyond |
| top_down_cols, top_down_z, top_down_lfc, top_down_n_tied_beyond | as up | as up | call -1, by z ascending then col |
| n_touching_dd | int16 | statistic | drug-doses of other drugs with cheb_min == 1 in dd_pairs |
| core drug-dose columns | as core | as core | every column of core's `atlas/effects/drugdoses.parquet` FileSpec (among them n_genes_up, n_genes_down and their `_unscaled` twins, n_sig_genes, n_wells_all, used_w, replicate_r) with role statistic, value, twin, design or key_ref that is not named above, copied under its name, dtype and role, in core's order (TABLES-75: an explicit list generated from core's FileSpec at schema load; xref, label-rule and flag columns of core are not copied) |
| e1e107c columns not defined above | (L) | (L) | section 6.2 (flags, atlas_flags, top_up, top_down, nb_tier, nb_partners, nb_partner_dd, nb_shared, nb_genes, nb_alert, n_selective_lines, selective_lines, salt_base) |

Not written any more: salt_base (TABLES-77), mechanism_classes, chembl_mechanisms, annotation_alert (TABLES-78, -85),
Tahoe annotation columns (TABLES-83), the module columns S_PHASE_* / G2M_PHASE_* / PROTEASOME_* (TABLES-87, core and
xref), nb_* statistics of a main record (replaced by dd_pairs, 2.16).

### 2.8 `tables/drugs.parquet` (TI-19; TABLES-44, -80, -81)
FileSpec: kind parquet; rows `DR`; keys (`drug_rank`); order `drug_rank` asc (TABLES-80). Definition: "one row per
drug: its drug-doses and call counts per dose".

| column | dtype | role | definition |
|---|---|---|---|
| drug_rank | int32 | key (drug) | drug index |
| drug | string | label (drug, drug) | drug label |
| is_vehicle | bool | design | common.is_vehicle |
| n_doses | int8 | design | its drug-doses |
| dds | list<int32> | key_ref (dd) | its drug-doses, ascending dd (ascending conc) |
| n_called_by_dose | list<int32> | statistic | n_genes_up + n_genes_down of each drug-dose of dds |
| n_called_by_dose_unscaled | list<int32> | twin (n_called_by_dose) | the same with call_unscaled |
| max_called | int32 | statistic | max of n_called_by_dose |
| best_dd | int32 | key_ref (dd) | the drug-dose with max_called; on equal counts the one with the higher conc (design tie-break, TABLES-81) |
| best_dd_n_tied | int8 | tie | other drug-doses of the drug with max_called |
| n_doses_active | int8 | statistic | drug-doses with n_called >= MIN_ACTIVE_GENES |
| lowest_active_dose_index | int8 | statistic | smallest k such that every drug-dose k..n_doses-1 (dd order) has n_called >= MIN_ACTIVE_GENES; -1 when the highest has fewer (TABLES-44) |
| n_plates | int16 | design | distinct plates over the drug's wells |
| doses_share_a_plate | bool | design | two of its drug-doses have wells on one plate (TABLES-110) |
| e1e107c columns not defined above | (L) | (L) | section 6.2 (doses, n_sig_by_dose, max_sig, best_dose, lowest_active_dose, dose_plates, flags_by_dose) |

Not written any more: targets, moa_fine, moa_broad, approved, mechanism_classes, chembl_*, annotation_* (xref,
TABLES-83, -84), dose_plates (display text; replaced by drugdoses `wells` / `plates` and wells.parquet, VAULT-27,
TESTS-63), salt_base (TABLES-77).

### 2.9 `tables/drug_dose_pairs.parquet` (TABLES-79, -82)
FileSpec: kind parquet; rows "" (sum over drugs of n_doses x (n_doses - 1) / 2); keys (`dd_a`, `dd_b`); pairs
`PairRule(a="dd_a", b="dd_b")`; order `drug_rank`, `dd_a`, `dd_b` asc. Definition: "every pair of two drug-doses of
one drug: cosine of the pooled values over the gene tokens with a value at both".

| column | dtype | role | definition |
|---|---|---|---|
| drug_rank | int32 | key_ref (drug) | the drug |
| dd_a | int32 | key_ref (dd) | the lower drug-dose index |
| dd_b | int32 | key_ref (dd) | the higher drug-dose index |
| n_genes | int32 | statistic | gene tokens with finite z at dd_a and dd_b |
| cosine_z | float32 | statistic | sum(z_a z_b) / sqrt(sum(z_a^2) sum(z_b^2)) over those tokens (float64); NaN when a norm is 0 |
| cosine_z_unscaled | float32 | twin (cosine_z) | the same on z_unscaled (tokens finite in both z_unscaled) |
| n_genes_lfc | int32 | statistic | gene tokens with finite lfc at both |
| cosine_lfc | float32 | statistic | the same on lfc |
| cosine_lfc_W0 | float32 | twin (cosine_lfc) | the same on lfc_W0 |

Algorithm: float64 accumulators (n, sum ab, sum a^2, sum b^2) per pair and measure, summed over the gene chunks of
phase B. No gene subset, no threshold, no NaN-to-0 imputation (TABLES-79).

### 2.10 `tables/lines.parquet` (TI-20; TABLES-71..-73, -86, -102)
FileSpec: kind parquet; rows `L`; keys (`line`); order `line` asc. Definition: "one row per line (the cells without
a line id are one line, no_line_id): labels, keys and counts over every drug-dose".

| column | dtype | role | definition |
|---|---|---|---|
| line | int16 | key (line) | line index |
| cell_line_id | string | label (line, cell_line_id) | source line id ('' for the no-line-id group) |
| cell_name | string | label (line, cell_name) | Tahoe cell-line metadata cell_name ('' when absent) |
| depmap_id | string | label (line, depmap_id) | metadata Cell_ID_DepMap |
| cellosaurus_id | string | label (line, cellosaurus_id) | metadata Cell_ID_Cellosaur |
| no_line_id | bool | design | keys |
| n_cells | int64 | statistic | keys |
| reads_total | int64 | statistic | keys |
| data_digest | string | key | keys |
| line_key_tie_group, line_key_tie_size | int16 | tie | keys |
| n_dd_with_abundance | int32 | statistic | drug-doses with a finite abundance_z in the line |
| median_response | float32 | statistic | median over drug-doses of a finite DD_beta[:, line] |
| median_response_uncorrected | float32 | twin (median_response) | the same on core's twin of DD_beta |
| n_dd_abundance_flag | int32 | flag_tally | drug-doses with flag dl_abundance_z_le set in the line |
| n_dd_sel_flag | int32 | flag_tally | drug-doses with flag dl_sel_z_ge_and_n_genes_ge set in the line |
| flag_ids | string | flag | ids of core's line-level flags set for the line |
| core line columns | as core | as core | every column of core's `atlas/effects/lines.parquet` FileSpec with role statistic, value, twin or design not named above (TABLES-86: annotation columns are xref in core's FileSpec and are not copied) |
| e1e107c columns not defined above | (L) | (L) | section 6.2 (cell_name, n_dd_depleted, n_dd_depleted_clean, tp53_status) |

### 2.11 `tables/plates.parquet` (TI-21; TABLES-88, -91, -97, -104)
FileSpec: kind parquet; rows `P`; keys (`plate`); order `plate` asc. Definition: "one row per plate: wells by
design, vehicle wells, plate factor summary".

| column | dtype | role | definition |
|---|---|---|---|
| plate | int16 | key (plate) | plate index (keys.plate_rank) |
| plate_label | string | label (plate, plate_label) | source plate label |
| reads_total | int64 | statistic | keys |
| data_digest | string | key | keys |
| plate_rank_tie_group, plate_rank_tie_size | int16 | tie | keys |
| n_wells | int16 | design | wells of the plate (every well, keys wells.parquet) |
| n_vehicle_wells | int16 | design | wells whose drug is the vehicle |
| vehicle_wells | list<int32> | key_ref (well) | those wells, ascending w (TABLES-97: the positions are their slots in wells.parquet) |
| n_dd | int16 | design | distinct drug-doses on the plate |
| n_drugs | int16 | design | distinct drugs on the plate |
| median_cells_per_well | float32 | statistic | median of n_cells over the plate's wells |
| n_dose_groups | int16 | design | plate-dose groups (vp) of the plate |
| plate_factor_max | float32 | statistic | max of `factor` over the plate's rows of plate_dose_groups.parquet (the full list) |
| flag_ids | string | flag | ids of core's plate-level flags (for example `plate_excluded_by_option`) |
| core plate columns | as core | as core | core plates.parquet by the role rule of 2.7 |
| e1e107c columns not defined above | (L) | (L) | section 6.2 (plate_factor, dmso wells, unreliable, failed wells) |

### 2.12 `tables/plate_dose_groups.parquet` (TABLES-88)
FileSpec: kind parquet; rows `VP`; keys (`vp`); order `vp` asc. Definition: "one row per plate-dose group (vp): the
plate factor of effects".

| column | dtype | role | definition |
|---|---|---|---|
| vp | int32 | key (vp) | group index |
| plate | int16 | key_ref (plate) | its plate |
| conc | float64 | design | its concentration |
| dose | string | label (vp, dose) | dose label |
| n_drug_wells | int32 | design | keys vps.parquet |
| vp_plate_tied | bool | tie | keys |
| factor | float64 | value | core vps.parquet factor (the z divisor of the group) |
| factor_raw | float64 | twin (factor) | core vps.parquet factor_raw |
| n_peer_groups | int32 | statistic | core vps.parquet n_peer_groups |
| flag_ids | string | flag | ids of core's vp-level flags (for example `vp_plate_factor_no_peers`) |

### 2.13 `tables/plate_pairs.parquet` (TABLES-34)
FileSpec: kind parquet; rows `P*(P-1)/2` (91 at real size); keys (`plate_a`, `plate_b`); pairs
`PairRule(a="plate_a", b="plate_b")`; order `plate_a`, `plate_b` asc. Definition: "every pair of plates: drug-doses
and drugs present on both".

| column | dtype | role | definition |
|---|---|---|---|
| plate_a | int16 | key_ref (plate) | lower plate index |
| plate_b | int16 | key_ref (plate) | higher plate index |
| n_dd_a, n_dd_b | int32 | design | distinct drug-doses with a well on plate_a / plate_b |
| n_shared_dd | int32 | design | drug-doses with wells on both |
| n_shared_drugs | int32 | design | drugs with wells on both |
| flag_ids | string | flag | ids of the set flags at (plate_a, plate_b) (F12) |

### 2.14 `tables/wells.parquet` (TI-22; TABLES-91, -92; VAULT-27; TESTS-63)
FileSpec: kind parquet; rows `N`; keys (`w`); order `w` asc. Definition: "one row per well of every plate (failed
wells included, flagged by core)".

| column | dtype | role | definition |
|---|---|---|---|
| w | int32 | key (well) | well index |
| sample | string | label (well, sample) | source sample label |
| plate | int16 | key_ref (plate) | its plate |
| slot | int16 | design | 0..95 row-major (A01 = 0, H12 = 95); -1 unknown |
| slot_row | int8 | design | slot // 12 (0 = A); -1 when slot is -1 |
| slot_col | int8 | design | slot % 12 (0 = column 1); -1 when slot is -1 |
| reads_total | int64 | statistic | keys |
| data_digest | string | key | keys |
| well_key_tie_group, well_key_tie_size | int32 | tie | keys |
| well_plate_tied | bool | tie | keys |
| umi_total | float64 | statistic | tensor/well_umi.npy[w]; NaN when the file is absent (info.json missing_inputs); a length other than N stops the stage (TABLES-92) |
| flag_ids | string | flag | ids of core's well-level flags (for example `well_cells_low_same_drug_high`) |
| core well columns | as core | as core | core wells.parquet by the role rule of 2.7 (dd, vp, well, is_vehicle, n_cells, used_in_dd, ...; TABLES-91: a column the FileSpec requires is required; no `KeyError` path) |
| e1e107c columns not defined above | (L) | (L) | section 6.2 (well, drugdose_row, is_dmso, unreliable_plate) |

### 2.15 `tables/well_pairs.parquet` (TI-05 a; TABLES-14, -15, -19)
FileSpec: kind parquet; rows "" (sum over plates of n_p x (n_p - 1); at most 127,680 at real size); keys (`w_a`,
`w_b`); order `w_a`, `w_b` asc. Definition: "every ordered pair of two different wells on one plate (vehicle wells
included): drug-doses and distance on the plate".

| column | dtype | role | definition |
|---|---|---|---|
| w_a | int32 | key_ref (well) | first well |
| w_b | int32 | key_ref (well) | second well (same plate) |
| plate | int16 | key_ref (plate) | the plate |
| dd_a, dd_b | int32 | key_ref (dd) | their drug-doses |
| same_dd | bool | design | dd_a == dd_b |
| same_drug | bool | design | drug_rank of dd_a == drug_rank of dd_b |
| dr | int8 | design | abs(slot_row_a - slot_row_b); -1 when a slot is -1 |
| dc | int8 | design | abs(slot_col_a - slot_col_b); -1 when a slot is -1 |
| cheb | int8 | design | max(dr, dc) (1 = the wells touch: side by side, above / below or at a corner); -1 unknown |
| orient | int8 | design | -1 unknown; 4 when cheb >= 3; 3 when cheb == 2; at cheb == 1: 0 when dr == 0, 1 when dc == 0, 2 otherwise |

Wells with slot -1 (unknown position, contract 3.3.4) stay in the table with -1 geometry and never touch another
well; `info.json["neighbour"]["wells_without_slot"]` counts them (TABLES-N04; the e1e107c code dropped wells whose
name did not parse, TABLES-14). Plates are visited in plate key order; nothing depends on plate labels (TABLES-15).

### 2.16 `tables/dd_pairs.parquet`: neighbouring-well statistics (TI-05 b-e; TABLES-14..-25)
FileSpec: kind parquet; rows "" (ordered drug-dose pairs with wells on a common plate; at most 127,680 at real size);
keys (`dd`, `dd_b`); order `dd`, `dd_b` asc. Definition: "every ordered pair of two different drug-doses with wells on
a common plate: distance, and how many of the first drug-dose's called gene tokens the second moves with the same
sign; the inputs of the touching-pair flags (section 5)".

| column | dtype | role | definition |
|---|---|---|---|
| dd | int32 | key (dd) | the drug-dose a |
| dd_b | int32 | key_ref (dd) | the drug-dose b |
| same_drug | bool | design | drug_rank equal |
| n_shared_plates | int8 | design | plates holding wells of both |
| cheb_min | int8 | design | min cheb over their well pairs with known slots; -1 when none |
| orient_at_min | int8 | design | min orient over the well pairs at cheb_min |
| plate_at_min | int16 | key_ref (plate) | min plate over the well pairs at (cheb_min, orient_at_min); -1 when none |
| n_well_pairs_at_min | int16 | design | well pairs at (cheb_min, orient_at_min) on any plate |
| n_touching_well_pairs | int16 | design | well pairs with cheb == 1 |
| nsig_a | int32 | statistic | gene tokens with call != 0 at a |
| nsig_b | int32 | statistic | the same at b |
| ntop_b | int32 | statistic | min(NB_TOPK, nsig_b): b's top called tokens by abs(z) descending, then col |
| top_tied_beyond_b | int32 | tie | keys.top_k n_tied_beyond of that list |
| shared | int32 | statistic | SH[a, b]: tokens with call[a] != 0 and s3[b] == call[a] (s3 = sign(z) where abs(z) >= NB_Z, else 0) |
| share | float32 | statistic | shared / nsig_a; NaN when nsig_a == 0 |
| top_share | float32 | statistic | TM[a, b] / ntop_b: b's top tokens t with s3[a, t] == call[b, t]; NaN when ntop_b == 0 |
| n_higher_doses | int8 | design | other drug-doses of a's drug with a higher conc |
| n_lower_doses | int8 | design | other drug-doses of a's drug with a lower conc |
| n_partner_other_doses | int8 | design | other drug-doses of b's drug |
| other_share | float32 | statistic | max over the comparison doses y of share_y = (tokens counted in shared with s3[y] == call[a]) / shared; comparison doses = the higher doses when n_higher_doses > 0, else the lower doses; NaN when none or shared == 0 |
| other_share_dd | int32 | key_ref (dd) | the y of the maximum (lowest dd on equal values); -1 when none |
| partner_own_share | float32 | statistic | max over b's other drug-doses y' of (tokens counted in shared with s3[y'] == call[a]) / shared; NaN when none or shared == 0 |
| dose_top_n | int16 | statistic | min(NB_DOSE_TOPK, shared) when n_higher_doses == 0 and n_lower_doses > 0, else 0 |
| dose_k | int16 | statistic | when n_higher_doses == 0, n_lower_doses > 0 and shared > 0: max over a's lower doses y of the count of a's top NB_DOSE_TOPK shared tokens (abs(z[a]) descending, then col) with s3[y] == call[a]; -1 otherwise |
| dose_k_dd | int32 | key_ref (dd) | the y of that maximum (lowest dd on equal counts); -1 otherwise |
| dose_top_tied_beyond | int32 | tie | keys.top_k n_tied_beyond of the top shared list |

Algorithm (phase C):
1. `sig` = call (int8 D x G) and `s3` (int8 D x G) are filled during phase B. Every token counts (no noise-RNA
   zeroing, TABLES-51); the vehicle's drug-doses are drug-doses like the others (TABLES-14, TABLES-N03).
2. Count matrices (float32 accumulation over gene chunks; exact, counts < 2^24): with `Pf = [sig > 0]`,
   `Nf = [sig < 0]`, `P3 = [s3 > 0]`, `N3 = [s3 < 0]` per chunk:
   `SH += Pf @ P3.T + Nf @ N3.T`; `TM += P3 @ TP.T + N3 @ TN.T` (TP, TN: b's top tokens by sign);
   for each other-dose slot k (the k-th other drug-dose o_k of the row's drug in dd order; K = max n_doses - 1):
   `C_k += Qp_k @ P3.T + Qn_k @ N3.T` with `Qp_k[a] = Pf[a] & P3[o_k(a)]`, `Qn_k[a] = Nf[a] & N3[o_k(a)]`, and
   `R_k += Pf @ Bp_k.T + Nf @ Bn_k.T` with `Bp_k[b] = P3[b] & P3[o_k(b)]`, `Bn_k[b] = N3[b] & N3[o_k(b)]` (rows without
   a k-th other dose are 0). share_y for y = o_k(a) is `C_k[a, b] / SH[a, b]`; the partner's for y' = o_k(b) is
   `R_k[a, b] / SH[a, b]`. All D x D (5.1 MB each at real size).
3. Top lists: `keys.top_k(abs(z[b, called]), NB_TOPK, key=col)` per b (z rows read from the memory map one row at a
   time); dose lists per (a, b) only where defined: for each a, one order of a's tokens by (abs(z[a]) desc, col),
   then for its pair partners b at once a (n_b x G) bool matrix of shared tokens, the first NB_DOSE_TOPK shared
   tokens of the order taken by a cumulative sum, counted at each lower dose y.
4. Geometry columns from well_pairs (group by (dd_a, dd_b); min / argmin by `np.lexsort`).
Every pair is scored whatever its sizes (TABLES-19); no annotation, label, salt-form rule or flag enters
(TABLES-16, -17, -22, -51). Compound identity is the design drug key (`same_drug`).

### 2.17 GMT files (TI-23; TABLES-35)
- `tables/drugdose_signatures.gmt` (kind gmt, text_rule `labels_mapped`): 2 x D lines, dd order, the +1 set before
  the -1 set. Line: `dd{dd:05d}_up` or `dd{dd:05d}_down`, TAB, description `{drug} | {dose} {unit} | call +1 |
  {n} tokens` (or `call -1`), TAB, the genes.parquet `label` of every token with that call, col order, TAB-joined.
  One entry per token (labels are unique per token); sets with no member are written with an empty member list; no
  flag text.
- `tables/drugdose_signatures_unscaled.gmt`: the same from call_unscaled (twin file, D1).
- `tables/gmt_sets.parquet`: rows `2*D`; keys (`dd`, `call_sign`); order `dd` asc, `call_sign` desc. Columns: dd int32
  key_ref (dd); call_sign int8 design (+1 / -1); set_name string design; n_members int32 statistic;
  n_members_unscaled int32 twin (n_members).

### 2.18 `tables/info.json`
FileSpec kind json; every key path declared (`*` = one segment). Roles:

| key path | role | content |
|---|---|---|
| `dims.*` | design | G, D, L, N, P, DR, VP of this run |
| `rows.*` | statistic | rows written per file name |
| `parameters.*` | design | `schema.parameters_record("tables")` |
| `flag_thresholds.*.*` | flag | `flags.thresholds_in_effect("tables")` |
| `line_z_threshold` | statistic | t (top-level key kept for embed, comparisons and legacy direction) |
| `calibration.line_z_threshold` | statistic | t |
| `calibration.line_fold_min` | design | STRONG_LFC |
| `calibration.null_values` | statistic | per-line z values in the null (every gene token, every drug-dose with pooled abs(z) < NULL_POOLED_Z, every line with a finite value) |
| `calibration.null_genes` | statistic | G |
| `calibration.n_dd_reference` | statistic | median over gene tokens of the drug-doses with a finite pooled z |
| `calibration.expected_chance` | statistic, nullable | tail(t) x n_dd_reference (null when the null is empty) |
| `calibration.expected_chance_all_dd` | statistic, nullable | tail(t) x D |
| `calibration.null_tail.*`, `null_tail_up.*`, `null_tail_down.*` | statistic, nullable | P(abs z >= x), P(z >= x), P(-z >= x) at x = 2, 3, 4, 5, 6, 8, 10 |
| `calibration.lines_up_chance_rate`, `lines_down_chance_rate` | statistic, nullable | P(z >= LINE_Z), P(z <= -LINE_Z) in the null |
| `calibration.reached_grid_end` | statistic | true when no grid value met the rule and t = CAL_Z_MAX (TABLES-38) |
| `calibration.null_empty` | statistic | true when the null holds no value (t = LINE_Z_FLOOR) |
| `counts.*` | statistic | n_genes_with_up_call_dd (tokens with n_dd_up > 0), n_genes_with_down_call_dd, their `_unscaled` twins (twin), n_pairs_call_up, n_pairs_call_down (TABLES-93) |
| `nan_counts.*.*.*` | statistic | per file and float column: nan, posinf, neginf counts (TABLES-27) |
| `missing_inputs` | design | list of {path, columns_left_empty} for the optional inputs absent (TABLES-42) |
| `neighbour.n_well_pairs`, `n_dd_pairs`, `n_dd_pairs_touching`, `wells_without_slot`, `n_dd_pairs_by_cheb.*` | statistic / design | counts of well_pairs and dd_pairs |
| `neighbour_flags.*.*` | flag_tally | per touching-pair flag id: n_judged_touching, n_set, n_judged_far, n_set_far, expected_from_far = n_set_far / n_judged_far x n_judged_touching (null without far pairs), and per orient 0..4: judged, set (section 5.3) |
| `flag_tallies.*.*` | flag_tally | per tables flag id: n_set, n_positions; for dd_gene_vehicle_ref_sign_differs also per plate (the drug-doses with a well on it) |
| `dose_and_plate.*` | design | n_wells histogram of drug-doses, drugs, drugs with 3 or more doses, those whose doses span 3 or more plates, drugs_with_doses_sharing_a_plate (TABLES-110) |
| `gmt.*` | statistic | sets (2 x D), sets_empty, members_total, and the same for the unscaled file |
| `chunk_genes_b`, `chunk_genes_a`, `chunk_genes_c`, `chunk_dd_d`, `minutes`, `peak_rss_mb` | run_fact | chunk sizes chosen from `--memory-gb`, time, memory |
| `line_fold_min` | design | (L) legacy: vault; = STRONG_LFC |
| `line_z_expected_chance` | statistic, nullable | (L) legacy: map; = calibration.expected_chance |

Not written any more: drug_effects_clean, tp53_source, tp53_counts, genes_with_clean_inducer/repressor,
cell_cycle_rule, neighbour_rule prose keys, translation_inhibitors, annotations, chembl_release,
undocumented_columns, dmso_sign_changes (now flag_tallies of dd_gene_vehicle_ref_sign_differs).

Calibration algorithm (phase A; TI-11 with TABLES-36..-38): over every gene token (no sample), every drug-dose with
`abs(z[d, g]) < NULL_POOLED_Z` (no flag condition) and every line with a finite DDL_z: histograms of `|v|` in
`CAL_STEP` bins (index `min(floor(|v| / CAL_STEP), nb - 1)`, `nb = round(CAL_Z_MAX / CAL_STEP) + 1 = 1001`), separately
for v >= 0 and v < 0 (int64 bincount). `tail(k) = reverse cumsum / n`. `t` = the smallest grid value `>= LINE_Z_FLOOR`
with `tail x n_dd_reference <= LINE_CHANCE_MAX`; when none, `CAL_Z_MAX` and `reached_grid_end = true` (a WARNING line
in the log); when n = 0, `LINE_Z_FLOOR` and `null_empty = true`. The histogram is a sum of counts, so it is
independent of the gene order and of the chunk size.

### 2.19 `tables/README.md`
`schema.readme("tables")` (contract 5.8), text_rule `exact`: the stage definition, one section per FileSpec with the
column table, the parameters and the flag thresholds in effect. No prose section, no example, no flag word, no
hard-coded well position (TABLES-96..-111). The stage definition string (in the schema part) is:
"tables: per-entity tables of the pooled and per-line values of effects and tensor. Every gene token, drug-dose,
line, well, plate and pair is a row. Values depend only on counts and the experimental design; flags are in flag
columns and in tables/flags/."

### 2.20 `tables/flags/`
`<id>.npy` (dense bool, axes = level) and `<id>_record.parquet` (key columns of the level named by its axis names,
then the fields) for every tables flag of section 5, written by `flags.write`; their FileSpecs are generated from the
registry (contract 4.4).

---------------------------------------------------------------------------------------------------------------------

## 3. Memory, disk and `need()`

### 3.1 Memory per phase
Module constants of `tahoemap/tables.py` (implementation constants, not Params: they change no value):
`BYTES_PER_GENE_A = 24 * D * L`, `BYTES_PER_GENE_B = 72 * D * L + 200 * D`, `BYTES_PER_GENE_C = 4 * D * (4 + 4 * K_o)`,
`BYTES_PER_DD_D = 26 * G`, `DOSEK_BATCH = 64` (partners per dose_k batch), `RUNTIME_GB = 0.10` (pyarrow and pandas
heap beyond `common.INTERPRETER_GB`; the builder measures it on the scale fixture as the RSS after importing pyarrow and
pandas and writing one row group, minus 0.08 GB, rounded up to 0.01 GB, and writes the measured value here). `K_o` =
largest number of other doses of one drug (keys `dds.parquet`; `need()` uses 2 when the keys are absent: Tahoe has 3
doses per drug). The functions take `dims` and return bytes; the constants are formulas over `dims`, not numbers.

| Phase | Held through the phase (FIXED_x) | Per unit | At chunk 1, REAL_DIMS | At `--memory-gb 12`, REAL_DIMS |
|---|---|---|---|---|
| A | histograms (2 x 1001 int64) | 24 B per (dd, line) cell of a gene: the float32 slab, abs, sign, null mask, bin index | 0.181 GB | 4,387 genes per chunk, 15 chunks, 6.1 GB |
| B0 | `s3` int8 D x G (0.071 GB) | a column block of z (`ROW_GROUP_GENES` columns) | 0.251 GB | blocks of 256, 0.25 GB |
| C | `s3` (0.071); `2 + 2 K_o` float32 D x D count matrices (0.031); well_pairs and dd_pairs frames `N x min(N - 1, 95) x 400 B` (0.051); dose_k batch `min(D - 1, DOSEK_BATCH) x G x 5 B` (0.020) | `BYTES_PER_GENE_C` (54,336 B) | 0.353 GB | one chunk, 3.8 GB |
| D1 | the computed mask and the final mask of one (dd, gene) flag (2 x 0.071) | `BYTES_PER_DD_D` (1.63 MB) per dd row | 0.324 GB | one block, 2.2 GB |
| B | row-group buffers: gene_dd `256 x D x 120 B` (0.035), legacy drug_effects `256 x D x 200 B` (0.058), line_effects `256 x L x 400 B` (0.005), drug_line_top `256 x 2 x TOP_CELLS x 150 B` (0.001); per-gene columns of genes `G x 70 x 8 B` (0.035); drug_line_response accumulators `D x L x 16 x 8 B` (0.007) | `BYTES_PER_GENE_B` (4.30 MB) | 0.326 GB | 1,369 genes, 46 chunks, 6.2 GB |
| D2, E, F | small tables (< 0.05 GB) and one z row per dd for the top lists | - | < 0.25 GB | < 0.3 GB |

All figures include `INTERPRETER_GB` (0.08) and `RUNTIME_GB` (0.10). The chunk of a phase is
`common.chunk_size(memory_gb, BYTES_PER_x, n_units, fixed_gb=FIXED_x + RUNTIME_GB)` (share 0.5), so each phase peaks
near half of `--memory-gb` plus its fixed holds; at 12 GB the largest peak is 6.2 GB, at 8 GB 4.2 GB, at 4 GB 2.2 GB,
at the default 2.7 GB 1.6 GB.

Memory maps (lesson: pages of a map count in RSS until it is closed): every D x G and G x D x L input is opened per
chunk (`np.load(mmap_mode="r")`), the slice is copied, and the map is closed with `common.close_memmap` before the next
chunk (TABLES-N06). No phase holds a whole D x G float array: the largest held array is `s3` (int8); the float
D x G inputs are read by column slices (phases A, B0, B) or row blocks (D1). No D x G float64 array is built.

### 3.2 `tables.need(dims, opts)`
```python
def need(dims, opts) -> common.Need:
    phases = {name: holds(name, dims) for name in ("A", "B0", "C", "D1", "B", "E")}   # GB per held array, chunk 1
    peak = max(phases, key=lambda k: sum(phases[k].values()))                        # first on equal totals
    return Need(stage="tables", mem_holds=phases[peak], disk_bytes=disk(dims), tmp_bytes={},
                notes=[f"peak phase {peak}", "legacy drug_effects.parquet counted while legacy units exist"])
```
- `mem_holds` of the peak phase at REAL_DIMS (phase C): `runtime` 0.100, `s3` 0.071, `count_matrices` 0.031,
  `pair_frames` 0.051, `dose_k_batch` 0.020, `product_chunk` 0.0001; `mem_gb = 0.08 + 0.273 = 0.353` GB.
- `disk_bytes` (per output file; bytes per row are module constants the builder calibrates on the scale fixture, the
  values here are the design estimates):
  | file | formula | REAL_DIMS |
  |---|---|---|
  | `tables/gene_dd.parquet` | `D * G * GENE_DD_BYTES_PER_ROW` (64) | 4.54 GB |
  | `tables/line_effects.parquet` | `G * L * LE_BYTES_PER_ROW` (130, legacy units included) | 0.41 GB |
  | `tables/drug_line_top.parquet` | `G * 2 * TOP_CELLS * DLT_BYTES_PER_ROW` (90; an upper bound) | 0.17 GB |
  | `tables/drug_effects.parquet` (legacy) | `n_kept * LEGACY_DE_BYTES_PER_ROW` (120); `n_kept` = pairs with abs(z) >= 3 or q < Q_CUT, counted from DD_z, DD_qup, DD_qdn by column blocks when `atlas/effects` exists, else `0.10 * D * G` | 0.85 GB (estimate) |
  | `tables/flags/*` | dense masks `4 * D * G + 5 * D * D + 2 * D * L + P * P` bytes plus records | 0.29 GB |
  | genes, drugdoses, drugs, lines, plates, plate_dose_groups, plate_pairs, wells, well_pairs, dd_pairs, drug_dose_pairs, drug_line_response, gmt_sets | rows x bytes per row of each FileSpec | 0.04 GB |
  | GMT files (2) | `2 x (sum of n_genes_up + n_genes_down over dd) x 12 B` (core's counts when present, else `0.05 * D * G`) | 0.1 GB |
  | `_parts.json`, info.json, README.md | 1 MB | - |
  | total | | 6.4 GB (5.6 GB without the legacy file) |
- `tmp_bytes = {}`: as core (core 4.4), the stage removes its previous outputs at start (`common.remove_file`, Windows
  retries) and each writer's `<rel>.tmp` becomes the output by `replace_file`; the `.tmp` is counted in `disk_bytes`.
- Time at REAL_DIMS (estimate for the delivery to replace with a measurement): phase A reads DDL_z (14.2 GB float32),
  phase B reads four DDL arrays (57 GB); about 20-40 minutes on the 4-CPU machine, dominated by reading the tensor and
  writing 71 million gene_dd rows.

---------------------------------------------------------------------------------------------------------------------

## 4. Windows hazards (designed in)

- Memory maps: every `np.load(mmap_mode="r")` is closed with `common.close_memmap` before the next chunk and before
  any write, rename or delete of the same path; `flags.write` and the PartWriters are the only writers; the stage
  never deletes or replaces a file it holds a map of (lesson). Flag masks read in phase B are opened per chunk and
  closed.
- Atomic writes: the PartWriters write `<rel>.tmp` and call `common.replace_file` after `ParquetWriter.close()`; the
  `pyarrow` writer is closed in a `finally` block before the replace and before `remove_file` of a failed tmp.
- Previous outputs are removed at start with `common.remove_file` (retries for files the explorer server or an editor
  holds open; `common.FileInUse` names the file and the holder hint).
- Paths: every input path comes from `tables.INPUTS` joined with `os.path.join`; the cell-line metadata path read from
  `atlas/file_index.json` may hold `/` or `\`: it is normalised with `os.path.normpath(p.replace("\\", "/"))` and
  compared with `os.path.normcase(os.path.realpath(...))`.
- Text files (README.md, GMT files, info.json) are written with `newline="\n"` and UTF-8; labels that cannot be
  encoded in the console are printed through `common.printable`.
- File names hold no label (`dd{dd:05d}` set names in the GMT files, flag ids as file names); the longest output path
  (`tables/flags/nb_touching_no_higher_dose_lower_below_record.parquet`) is 66 characters.
- Memory on Windows: `common.peak_rss_mb` uses psutil when `resource` is absent; `info.json["peak_rss_mb"]` is null
  when neither exists (run_fact).

---------------------------------------------------------------------------------------------------------------------

## 5. Flags (registry part `tahoemap/data/flags/tables.json`)

New axes in the tables schema part (contract 5.4): `dd_b` (entity `dd`, size `D`, "the second drug-dose of an ordered
drug-dose pair") and `plate_b` (entity `plate`, size `P`, "the second plate of a plate pair"). Flag functions
(`FLAG_FUNCTIONS`): `tahoemap.tables.flag_dd_gene` (F1-F3), `tahoemap.tables.flag_neighbour` (F4, F7-F11),
`tahoemap.tables.flag_dd_line` (F5, F6), `tahoemap.tables.flag_plate_pairs` (F12). They are the only functions of the
package that call `flags.threshold`; each takes finished numbers (arrays of phases B-C or the written tables) and
returns the computed mask and record fields; `flags.write` applies the test mode. A flag computed from another flag
uses the other flag's final mask (as written), inside the flag function.

Removed: the e1e107c tokens 'noisy plate (z scaled)', 'position effect removed', 'like a neighbouring well' (and its
'top dose' / 'not this gene' variants), the tiers, the 'selective' / 'depleted' / 'abundance trusted' booleans, the
replicate-plate list and the vehicle-sign count become the entries below; 'position correction uncertain' is core's
`dd_gene_position_donors_lt_min` (tables registers no copy: TABLES-N08); the cell-cycle and translation-inhibitor
tokens leave the stage (xref, round 5).

| # | id | level | function | rule (thresholds in braces) |
|---|---|---|---|---|
| F1 | `dd_gene_plate_scale_mean_gt` | dd, gene | flag_dd_gene | mean over the used wells of plate_scale_gene[vp(w), gene] > {scale_max} |
| F2 | `dd_gene_position_effect_abs_gt` | dd, gene | flag_dd_gene | abs(DD_poseff) > {poseff_abs_max} |
| F3 | `dd_gene_vehicle_ref_sign_differs` | dd, gene | flag_dd_gene | lfc != 0, sign(lfc_vs_dmso) != sign(lfc), abs(lfc_vs_dmso) >= {lfc_abs_min} |
| F4 | `dd_gene_nb_partner_same_sign` | dd, gene | flag_neighbour | a partner e (F8 or F9 set at (dd, e), or F11 and (F8 or F9) set at (e, dd)) has sign(z[e]) == sign(z[dd]) != 0 and abs(z[e]) >= {partner_z_abs_min} |
| F5 | `dl_sel_z_ge_and_n_genes_ge` | dd, line | flag_dd_line | measured and sel_z >= {sel_z_min} and n_genes >= {n_genes_min} |
| F6 | `dl_abundance_z_le` | dd, line | flag_dd_line | abundance_z <= {abundance_z_max} |
| F7 | `nb_touching_resembles` | dd, dd_b | flag_neighbour | cheb_min == 1, not same_drug, nsig_a >= {nsig_min}, nsig_b >= nsig_a, ntop_b >= {ntop_min}, shared >= {shared_min}, share >= {share_min}, top_share >= {top_share_min} |
| F8 | `nb_touching_higher_doses_below` | dd, dd_b | flag_neighbour | F7 and n_higher_doses > 0 and other_share < {other_share_max} |
| F9 | `nb_touching_no_higher_dose_lower_below` | dd, dd_b | flag_neighbour | F7 and n_higher_doses == 0 and (n_lower_doses == 0 or other_share < {other_share_max}) and dose_k < {dose_k_min} |
| F10 | `nb_touching_no_higher_dose_dose_k_ge` | dd, dd_b | flag_neighbour | F7 and n_higher_doses == 0 and n_lower_doses > 0 and other_share < {other_share_max} and dose_k >= {dose_k_min} |
| F11 | `nb_touching_partner_doses_below` | dd, dd_b | flag_neighbour | F7 and (n_partner_other_doses == 0 or partner_own_share < {other_share_max}) |
| F12 | `plate_pair_shared_dd_share_ge` | plate, plate_b | flag_plate_pairs | n_shared_dd > 0 and n_shared_dd >= {dd_share_min} x min(n_dd_a, n_dd_b); set at (a, b) and (b, a) |

NaN compares False in every rule. F8-F10 split the e1e107c tiers 'artifact', 'top dose' and 'dose response' by their
numeric conditions; the e1e107c 'same mechanism' tier has no tables flag (an xref pair flag, TABLES-17, -22). F11 is the
e1e107c partner rule ("neither drug-dose shows the shared genes at its other doses"). F4 is the e1e107c gene mask
(`nb_gene_mask`) of the drug-doses with a pair flag.

The part file (JSON; `option` null for every threshold; dtypes of `schema.DTYPES`):
```json
{"part": "tables", "flags": [
 {"id": "dd_gene_plate_scale_mean_gt", "level": ["dd", "gene"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_dd_gene",
  "rule": "mean over the used wells w of the drug-dose of plate_scale_gene[vp(w), gene] > {scale_max}",
  "definition": "the mean z divisor of the token over the plate-dose groups of the drug-dose's used wells is above scale_max",
  "inputs": ["atlas/effects/plate_scale_gene.npy", "atlas/effects/wells.parquet:vp",
             "atlas/effects/drugdoses.parquet:used_w"],
  "thresholds": {"scale_max": {"value": 1.2, "option": null, "unit": "ratio",
                               "definition": "mean z divisor above which the flag is set"}},
  "fields": {}, "template": "mean z divisor of the token over the used wells > {scale_max}"},
 {"id": "dd_gene_position_effect_abs_gt", "level": ["dd", "gene"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_dd_gene", "rule": "abs(DD_poseff[dd, gene]) > {poseff_abs_max}",
  "definition": "the absolute well-position term removed from the drug-dose's pooled lfc of the token is above poseff_abs_max",
  "inputs": ["atlas/effects/DD_poseff.npy"],
  "thresholds": {"poseff_abs_max": {"value": 0.2, "option": null, "unit": "log2",
                                    "definition": "absolute position term above which the flag is set"}},
  "fields": {}, "template": "abs(position term removed) > {poseff_abs_max} log2"},
 {"id": "dd_gene_vehicle_ref_sign_differs", "level": ["dd", "gene"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_dd_gene",
  "rule": "lfc != 0 and sign(lfc_vs_dmso) != sign(lfc) and abs(lfc_vs_dmso) >= {lfc_abs_min}",
  "definition": "the lfc referenced to the plate vehicle offset (gene_dd lfc_vs_dmso) has the other sign than the pooled lfc and an absolute value of at least lfc_abs_min",
  "inputs": ["atlas/effects/DD_lfc.npy", "atlas/effects/plate_offset.npy", "atlas/effects/drugdoses.parquet:used_w",
             "atlas/effects/wells.parquet:plate"],
  "thresholds": {"lfc_abs_min": {"value": 0.263034, "option": null, "unit": "log2",
                                 "definition": "smallest absolute lfc_vs_dmso at which a sign difference sets the flag (log2 1.2)"}},
  "fields": {}, "template": "lfc_vs_dmso has the other sign than lfc; abs(lfc_vs_dmso) >= {lfc_abs_min}"},
 {"id": "dd_gene_nb_partner_same_sign", "level": ["dd", "gene"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_neighbour",
  "rule": "exists e with (F8 or F9 at (dd, e)) or (F11 and (F8 or F9) at (e, dd)), sign(z[e, gene]) == sign(z[dd, gene]) != 0, abs(z[e, gene]) >= {partner_z_abs_min}",
  "definition": "a drug-dose in a touching pair whose pair flag is set moves the token with the same sign as this drug-dose, at abs(z) of at least partner_z_abs_min",
  "inputs": ["atlas/effects/DD_z.npy", "tables/flags/nb_touching_higher_doses_below.npy",
             "tables/flags/nb_touching_no_higher_dose_lower_below.npy", "tables/flags/nb_touching_partner_doses_below.npy"],
  "thresholds": {"partner_z_abs_min": {"value": 2.0, "option": null, "unit": "z",
                                       "definition": "smallest abs(z) of the partner for the token"}},
  "fields": {}, "template": "a touching drug-dose with a set pair flag moves the token the same way at abs(z) >= {partner_z_abs_min}"},
 {"id": "dl_sel_z_ge_and_n_genes_ge", "level": ["dd", "line"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_dd_line",
  "rule": "measured and sel_z >= {sel_z_min} and n_genes >= {n_genes_min}",
  "definition": "the line's relative count of tokens beyond the per-line cut is at least sel_z_min robust z above the drug-dose's other lines, with at least n_genes_min tokens",
  "inputs": ["tables/drug_line_response.parquet:sel_z", "tables/drug_line_response.parquet:n_genes",
             "tables/drug_line_response.parquet:measured"],
  "thresholds": {"sel_z_min": {"value": 3.0, "option": null, "unit": "z", "definition": "smallest sel_z"},
                 "n_genes_min": {"value": 20, "option": null, "unit": "gene tokens",
                                 "definition": "smallest count of tokens beyond the per-line cut"}},
  "fields": {"sel_z": {"dtype": "float32", "definition": "sel_z of the (drug-dose, line)"},
             "n_genes": {"dtype": "int32", "definition": "tokens beyond the per-line cut"}},
  "template": "sel_z {sel_z:.2f} >= {sel_z_min}; {n_genes} tokens beyond the per-line cut >= {n_genes_min}"},
 {"id": "dl_abundance_z_le", "level": ["dd", "line"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_dd_line", "rule": "abundance_z <= {abundance_z_max}",
  "definition": "the line's relative cell abundance z under the drug-dose (DD_Az) is at most abundance_z_max",
  "inputs": ["atlas/effects/DD_Az.npy"],
  "thresholds": {"abundance_z_max": {"value": -3.0, "option": null, "unit": "z", "definition": "largest abundance_z"}},
  "fields": {"abundance_z": {"dtype": "float32", "definition": "DD_Az of the (drug-dose, line)"}},
  "template": "abundance_z {abundance_z:.2f} <= {abundance_z_max}"},
 {"id": "nb_touching_resembles", "level": ["dd", "dd_b"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_neighbour",
  "rule": "cheb_min == 1 and not same_drug and nsig_a >= {nsig_min} and nsig_b >= nsig_a and ntop_b >= {ntop_min} and shared >= {shared_min} and share >= {share_min} and top_share >= {top_share_min}",
  "definition": "a well of drug-dose dd_b touches a well of drug-dose dd (side or corner, one plate), the drugs differ, and dd_b moves with the same sign a share of dd's called tokens and of its own top tokens of at least the thresholds",
  "inputs": ["tables/dd_pairs.parquet:cheb_min", "tables/dd_pairs.parquet:same_drug", "tables/dd_pairs.parquet:nsig_a",
             "tables/dd_pairs.parquet:nsig_b", "tables/dd_pairs.parquet:ntop_b", "tables/dd_pairs.parquet:shared",
             "tables/dd_pairs.parquet:share", "tables/dd_pairs.parquet:top_share"],
  "thresholds": {"nsig_min": {"value": 30, "option": null, "unit": "gene tokens", "definition": "smallest nsig_a"},
                 "ntop_min": {"value": 10, "option": null, "unit": "gene tokens", "definition": "smallest ntop_b"},
                 "shared_min": {"value": 10, "option": null, "unit": "gene tokens", "definition": "smallest shared"},
                 "share_min": {"value": 0.5, "option": null, "unit": "fraction", "definition": "smallest share"},
                 "top_share_min": {"value": 0.3, "option": null, "unit": "fraction", "definition": "smallest top_share"}},
  "fields": {"shared": {"dtype": "int32", "definition": "dd's called tokens moved the same way by dd_b"},
             "nsig_a": {"dtype": "int32", "definition": "called tokens of dd"},
             "nsig_b": {"dtype": "int32", "definition": "called tokens of dd_b"},
             "ntop_b": {"dtype": "int32", "definition": "top tokens of dd_b compared"},
             "share": {"dtype": "float32", "definition": "shared / nsig_a"},
             "top_share": {"dtype": "float32", "definition": "share of dd_b's top tokens moved the same way by dd"}},
  "template": "{shared} of {nsig_a} called tokens move the same way in a touching drug-dose with {nsig_b} called; share {share:.3f} >= {share_min}; {top_share:.3f} of its top {ntop_b} >= {top_share_min}"},
 {"id": "nb_touching_higher_doses_below", "level": ["dd", "dd_b"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_neighbour",
  "rule": "nb_touching_resembles and n_higher_doses > 0 and other_share < {other_share_max}",
  "definition": "the pair is set in nb_touching_resembles and every higher dose of dd's drug moves less than other_share_max of the shared tokens the same way",
  "inputs": ["tables/flags/nb_touching_resembles.npy", "tables/dd_pairs.parquet:n_higher_doses",
             "tables/dd_pairs.parquet:other_share"],
  "thresholds": {"other_share_max": {"value": 0.2, "option": null, "unit": "fraction",
                                     "definition": "share of the shared tokens below which the other doses count as not moving them"}},
  "fields": {"other_share": {"dtype": "float32", "definition": "largest share over the higher doses"},
             "other_share_dd": {"dtype": "int32", "definition": "the higher dose of that share"},
             "n_higher_doses": {"dtype": "int8", "definition": "higher doses of dd's drug"}},
  "template": "the drug's {n_higher_doses} higher doses move at most {other_share:.3f} of the shared tokens; rule < {other_share_max}"},
 {"id": "nb_touching_no_higher_dose_lower_below", "level": ["dd", "dd_b"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_neighbour",
  "rule": "nb_touching_resembles and n_higher_doses == 0 and (n_lower_doses == 0 or other_share < {other_share_max}) and dose_k < {dose_k_min}",
  "definition": "the pair is set in nb_touching_resembles, dd is its drug's highest dose, its lower doses move less than other_share_max of the shared tokens, and none of them moves dose_k_min of its top shared tokens",
  "inputs": ["tables/flags/nb_touching_resembles.npy", "tables/dd_pairs.parquet:n_higher_doses",
             "tables/dd_pairs.parquet:n_lower_doses", "tables/dd_pairs.parquet:other_share",
             "tables/dd_pairs.parquet:dose_k"],
  "thresholds": {"other_share_max": {"value": 0.2, "option": null, "unit": "fraction",
                                     "definition": "share of the shared tokens below which the lower doses count as not moving them"},
                 "dose_k_min": {"value": 3, "option": null, "unit": "gene tokens",
                                "definition": "smallest dose_k of the companion flag nb_touching_no_higher_dose_dose_k_ge"}},
  "fields": {"other_share": {"dtype": "float32", "definition": "largest share over the lower doses (NaN without one)"},
             "n_lower_doses": {"dtype": "int8", "definition": "lower doses of dd's drug"},
             "dose_k": {"dtype": "int16", "definition": "largest count of top shared tokens moved at one lower dose (-1 without one)"},
             "dose_top_n": {"dtype": "int16", "definition": "top shared tokens compared"}},
  "template": "no higher dose; {n_lower_doses} lower doses move at most {other_share:.3f} of the shared tokens (rule < {other_share_max}); {dose_k} of the top {dose_top_n} at one lower dose (rule < {dose_k_min})"},
 {"id": "nb_touching_no_higher_dose_dose_k_ge", "level": ["dd", "dd_b"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_neighbour",
  "rule": "nb_touching_resembles and n_higher_doses == 0 and n_lower_doses > 0 and other_share < {other_share_max} and dose_k >= {dose_k_min}",
  "definition": "as nb_touching_no_higher_dose_lower_below, but one lower dose moves at least dose_k_min of dd's top shared tokens the same way",
  "inputs": ["tables/flags/nb_touching_resembles.npy", "tables/dd_pairs.parquet:n_higher_doses",
             "tables/dd_pairs.parquet:n_lower_doses", "tables/dd_pairs.parquet:other_share",
             "tables/dd_pairs.parquet:dose_k"],
  "thresholds": {"other_share_max": {"value": 0.2, "option": null, "unit": "fraction",
                                     "definition": "share of the shared tokens below which the lower doses count as not moving them"},
                 "dose_k_min": {"value": 3, "option": null, "unit": "gene tokens", "definition": "smallest dose_k"}},
  "fields": {"dose_k": {"dtype": "int16", "definition": "largest count of top shared tokens moved at one lower dose"},
             "dose_top_n": {"dtype": "int16", "definition": "top shared tokens compared"},
             "dose_k_dd": {"dtype": "int32", "definition": "the lower dose of dose_k"}},
  "template": "no higher dose; drug-dose {dose_k_dd} of the drug moves {dose_k} of the top {dose_top_n} shared tokens the same way (rule >= {dose_k_min})"},
 {"id": "nb_touching_partner_doses_below", "level": ["dd", "dd_b"], "stage": "tables", "source": "numeric",
  "function": "tahoemap.tables.flag_neighbour",
  "rule": "nb_touching_resembles and (n_partner_other_doses == 0 or partner_own_share < {other_share_max})",
  "definition": "the pair is set in nb_touching_resembles and the other doses of dd_b's drug move less than other_share_max of the shared tokens the same way",
  "inputs": ["tables/flags/nb_touching_resembles.npy", "tables/dd_pairs.parquet:n_partner_other_doses",
             "tables/dd_pairs.parquet:partner_own_share"],
  "thresholds": {"other_share_max": {"value": 0.2, "option": null, "unit": "fraction",
                                     "definition": "share of the shared tokens below which the partner's other doses count as not moving them"}},
  "fields": {"partner_own_share": {"dtype": "float32", "definition": "largest share over dd_b's other doses (NaN without one)"},
             "n_partner_other_doses": {"dtype": "int8", "definition": "other doses of dd_b's drug"}},
  "template": "the touching drug-dose's {n_partner_other_doses} other doses move at most {partner_own_share:.3f} of the shared tokens; rule < {other_share_max}"},
 {"id": "plate_pair_shared_dd_share_ge", "level": ["plate", "plate_b"], "stage": "tables", "source": "design",
  "function": "tahoemap.tables.flag_plate_pairs",
  "rule": "n_shared_dd > 0 and n_shared_dd >= {dd_share_min} * min(n_dd_a, n_dd_b)",
  "definition": "the two plates hold wells of the same drug-doses for at least dd_share_min of the smaller plate's drug-doses",
  "inputs": ["tables/plate_pairs.parquet:n_shared_dd", "tables/plate_pairs.parquet:n_dd_a",
             "tables/plate_pairs.parquet:n_dd_b"],
  "thresholds": {"dd_share_min": {"value": 0.5, "option": null, "unit": "fraction",
                                  "definition": "smallest shared fraction of the smaller plate's drug-doses"}},
  "fields": {"n_shared_dd": {"dtype": "int32", "definition": "drug-doses with wells on both plates"},
             "n_dd_a": {"dtype": "int32", "definition": "drug-doses on plate"},
             "n_dd_b": {"dtype": "int32", "definition": "drug-doses on plate_b"}},
  "template": "{n_shared_dd} drug-doses on both plates ({n_dd_a} and {n_dd_b}); rule >= {dd_share_min} x the smaller"}
]}
```
Record files: F5, F6 and F7-F12 have fields, so `<id>_record.parquet` holds one row per set position with the key
columns of the level (C4: `dd`, `line`; `dd`, `dd_b`; `plate`, `plate_b`) and the fields. F1-F4 have none (their
set positions are in the dense masks; at REAL_DIMS a record per set (dd, gene) would add up to 1 GB).

### 5.1 Tallies (role flag_tally; computed inside the flag functions)
- `info.json["flag_tallies"][id]`: n_set, n_positions; for F3 also `by_plate` (set positions of drug-doses with a used
  well on each plate, plate order).
- `info.json["neighbour_flags"][id]` for F7-F11: `n_judged_touching` (pairs with cheb_min == 1), `n_set`,
  `n_judged_far` (pairs with orient_at_min == 4), `n_set_far` (the same rule with `cheb_min == 1` replaced by
  `orient_at_min == 4`, computed in `flag_neighbour` with the same thresholds), `expected_from_far` =
  `n_set_far / n_judged_far * n_judged_touching` (null without far pairs; TABLES-26), and `by_orient` (orient 0-4:
  judged, set).
- Table columns: genes `n_lines_expressing`; lines `n_dd_abundance_flag`, `n_dd_sel_flag`; drugdoses
  `n_lines_sel_flag` (lines with F5 set), `n_touching_flagged` (dd_b with F7 set at (dd, dd_b)).

### 5.2 `docs/flags/tables.md`
`flags.doc_markdown("tables")` exactly (contract 4.8), regenerated by the builder.

---------------------------------------------------------------------------------------------------------------------

## 6. Compatibility with the legacy modules (contract 7.2, 3.7)

### 6.1 Import compatibility: `tahoemap/tables_legacy.py` (new, contract change C1) and `tables.DEPRECATED`
- Names other modules and tests import from `tahoemap.tables` (audit "Later code that imports tahoemap/tables.py")
  that the converted module no longer defines are served by a module-level `__getattr__` of `tables.py`:
  ```python
  DEPRECATED = {"KEEP_Z": "explorer-export", "PATTERNS": "explorer-export", ...}   # name -> last importer's package
  def __getattr__(name):
      if name in DEPRECATED:
          return getattr(importlib.import_module("tahoemap.tables_legacy"), name)
      raise AttributeError(f"module 'tahoemap.tables' has no attribute {name!r}")
  ```
  `tables.py` has no module-level import of `tables_legacy` (it imports it inside `__getattr__` and inside
  `_legacy_units`, the phase B/E helper that builds the legacy units).
- `DEPRECATED` (name -> the package whose landing ends the need; every name keeps its e1e107c meaning):
  | names | importers (audit) | until |
  |---|---|---|
  | `KEEP_Z`, `PATTERNS`, `ABUNDANCE_UNTRUSTED`, `CC_CLEARED`, `DEPLETE_Z`, `DOCS`, `_dd_gene_scale`, `_dmso_offset`, `_line_lists`, `_tables_v5`, `cc_pct`, `dose_patterns`, `drug_grid`, `flag_strings`, `gene_flag_inputs`, `line_counts`, `nb_gene_mask`, `parse_partners` | explorer.py, tests/test_explorer.py | explorer-export |
  | `CC_FLAG`, `cc_rule`, `dd_flags_of_record` | query.py, validate.py, graph.py, embed.py, direction.py | explorer-export (the last of lookups, validate-genotype, space, comparisons, explorer-export) |
  | `line_selectivity`, `selective_mask` | direction.py, tests/checks.py | explorer-export |
  | `neighbour_wells`, `flags_of_record`, `dose_plates_text`, `_tp53_status`, `DD_FROM_DRUGS`, `SEL_Z`, `SEL_MIN_GENES`, `NB_SHARE`, `NB_TIERS` | tests/checks.py, tests/test_fix_back.py, tests/test_explorer.py | explorer-export |
  | `LFC_MIN`, `Q_CUT` (aliases of `atlas_core.LFC_MIN`, `atlas_core.Q_CUT`) | explorer.py, tests | explorer-export |
  Kept as real constants of `tables.py` with their e1e107c values (not deprecated): `VERSION` (now 8), `LINE_Z`,
  `LINE_Z_FLOOR`, `STRONG_LFC`, `TOP_CELLS`, `MAX_LINES_LISTED`, `SEL_MAD_FLOOR`.
- `tables_legacy.py` holds the e1e107c implementations of these names, unchanged except: inputs come from the new
  files (6.3); `DOCS` is built from the tables FileSpecs (`{file name: {column: definition}}`, legacy units included,
  so the legacy explorer's `_column_docs` finds every column); `NB_TIERS` / the tier mapping use registry ids (6.3);
  `same_mechanism` imports `mechanisms` inside the function (only `neighbour_wells` of the legacy tests calls it);
  `gene_flags` and `NOISE_RNA_RE` are copied from e1e107c `atlas_core` so the module needs no deprecated name of
  another package. It has no `CONTRACT` constant: it is a legacy module (ft_scan, check_numeric_tree, one_definition
  and deprecated_unused hits are LEGACY, C1). `plan/requests/tables--final.md` (standing) deletes it, the `DEPRECATED`
  dict, `__getattr__`, `_legacy_units` and every legacy unit in the round-9 amendment step.

### 6.2 Legacy units (file compatibility)
Every legacy unit is declared in the tables FileSpecs with its true role and a definition starting
`legacy: <reader packages>;`. The rule column says how it is computed now. "e1e107c rule" means: computed by the
e1e107c function of `tables_legacy` from the inputs of 6.3, so a legacy reader that recomputes the unit with the same
`tables_legacy` function (the legacy explorer's `d_verify`, `lines_up_down` and `d_flag_tables` checks) finds it
equal (TABLES-N09).

**`tables/drug_effects.parquet`: a legacy file.** FileSpec definition "legacy: space, vault, map, lookups,
explorer-export; the e1e107c table of the (gene, drug-dose) pairs with abs(z) >= KEEP_Z or q_up < Q_CUT or
q_down < Q_CUT; every pair is in tables/gene_dd.parquet"; rows "" (that count); keys (`col`, `dd`); order `col`, `dd`;
partition `col` (PartWriter; sidecar `drug_effects_parts.json`). Columns, in the e1e107c order:
| unit | role | rule |
|---|---|---|
| col, dd | key | as gene_dd |
| symbol | label (gene, symbol) | keys symbol |
| drug, dose | label (dd) | keys dds |
| conc | design | keys dds conc |
| lfc, fold, z, q_up, q_down, lfc_vs_dmso, n_wells | value / statistic / design as gene_dd | the gene_dd value of the same (col, dd), bit-identical |
| flags | flag | e1e107c rule: `flag_strings` (tokens of 6.3) |
| clean | flag | e1e107c rule: no token of `ARTIFACT_FLAGS` in flags |
| n_lines_measured, n_lines_up, n_lines_down | flag | e1e107c rule: `line_counts` with the `tensor/line_measured.npy` mask (a flag consequence) |
| lines_up, lines_down | flag (label_field cell_name; key_list ", ") | e1e107c rule: `_line_lists` (masked, at most MAX_LINES_LISTED names) |
| pattern_up, pattern_down | flag | e1e107c rule not computed; "" in every row (TABLES-06: a dose-shape word chosen by the thresholds 2.0 / 1.0 / 0.5 grades the numbers; contract 7.2 exception (a), OBJECTIVITY-8). The legacy explorer reads it with `.get` |
| cc_share | xref | NaN (the share is an xref value from round 5) |

**Legacy units of the other files** (all `legacy: <readers>`; readers from the audits' Dependencies sections):
| file | units | role | rule |
|---|---|---|---|
| line_effects | symbol, cell_line_id, cell_name | label | keys / metadata labels |
| line_effects | best_up_drug, best_up_dose, best_down_drug, best_down_dose (and the `_all` copies) | label (dd) | labels of best_*_dd |
| line_effects | n_dd_up_all, n_dd_down_all, best_*_dd_all, best_*_lfc_all, best_*_z_all | as the new column | copies of n_dd_up, n_dd_down, best_*_dd, best_*_lfc, best_*_z |
| line_effects | best_*_flags, best_*_flags_all, best_*_clean_all | flag | e1e107c rule at (best dd, col), per-line sign |
| line_effects | best_*_cc_share_all | xref | NaN |
| drug_line_top | symbol, drug, dose, cell_name | label | keys / metadata labels |
| drug_line_top | flags, clean | flag | e1e107c rule at (dd, col), per-line sign |
| drug_line_top | cc_share | xref | NaN |
| drug_line_response | cell_line_id, cell_name, drug, dose, conc | label / design | keys and metadata |
| drug_line_response | selective | flag | the final F5 mask |
| drug_line_response | depleted | flag | the final F6 mask |
| drug_line_response | abundance_trusted, in_growth_analysis | flag | e1e107c rule: the dd's legacy flags hold no `ABUNDANCE_UNTRUSTED` token; measured and abundance_trusted |
| drug_line_response | flags, clean | flag | the dd's legacy drugdoses `flags`; no `ARTIFACT_FLAGS` token |
| genes | token | label (gene, token_id) | keys token_id |
| genes | kind | design | "gene" |
| genes | best_*_drug, best_*_dose | label (dd) | labels of best_*_dd |
| genes | best_*_fold, best_*_q | value, statistic | 2 ** best_*_lfc; q at best_*_dd |
| genes | best_*_flags | flag | e1e107c rule at (best dd, col) |
| genes | n_dd_up_clean, n_dd_down_clean | flag_tally | drug-doses with call +1 / -1 and legacy clean |
| genes | best_clean_* (every e1e107c column of that prefix) | flag | neutral: -1 for dd columns, NaN for numbers, "" for text |
| genes | up_specificity_z_gap, down_specificity_z_gap | statistic | copies of up / down_z_gap_between_drugs |
| drugdoses | flags | flag | e1e107c `flags_of_record`: core's legacy drugdose.csv `flags` plus the neighbour token of 6.3 |
| drugdoses | atlas_flags | flag | core's legacy drugdose.csv `flags` |
| drugdoses | top_up, top_down | label (gene, symbol; key_list "; ") | symbols of top_up_cols / top_down_cols (no number glued to a label) |
| drugdoses | nb_tier | flag | the registry id of the main pair flag (6.3); "" when none |
| drugdoses | nb_partners | key_ref (dd; key_list ",") | dd_b of every pair with F8, F9 or F10 set (and partners by F11), ascending |
| drugdoses | nb_partner_dd | key_ref (dd) | the main record's dd_b (6.3); -1 when none |
| drugdoses | nb_shared, nb_genes | flag_record, flag_tally | shared of the main record; tokens set in F4 for the dd |
| drugdoses | nb_alert | flag_text | `flags.render` of the main record's flag; "" when none |
| drugdoses | n_selective_lines | flag_tally | lines with F5 set |
| drugdoses | selective_lines | flag (label_field cell_name; key_list ", ") | cell names of those lines, line order |
| drugs | doses | label (dd, dose; key_list ", ") | dose labels of dds |
| drugs | n_sig_by_dose, max_sig | as the new column | copies of n_called_by_dose, max_called |
| drugs | best_dose, lowest_active_dose | label (dd, dose) | dose labels of best_dd and of the lowest active dose ("" when none) |
| drugs | dose_plates, flags_by_dose, signature_r_between_doses | text | "" (the content is in wells, plates and drug_dose_pairs) |
| lines | cell_name | label | metadata |
| lines | n_dd_depleted | flag_tally | copy of n_dd_abundance_flag |
| lines | n_dd_depleted_clean | flag_tally | drug-doses with F6 set and legacy abundance_trusted |
| lines | tp53_status | xref | "" (validate-genotype, round 6) |
| plates | plate_factor | statistic | copy of plate_factor_max |
| plates | unreliable | flag | core's `plate_excluded_by_option` |
| plates | dmso and failed-well columns of e1e107c | design / flag | vehicle wells by `is_vehicle`; failed wells = core's `well_cells_low_same_drug_high` |
| wells | drugdose_row, is_dmso, unreliable_plate | key_ref / design / flag | dd for non-vehicle wells else -1; is_vehicle; core's plate flag |
| info.json | line_fold_min, line_z_expected_chance | design, statistic | 2.18 |

The builder enumerates the exact e1e107c column names of each file from e1e107c's writer code (the lists above name
them; `tables_legacy.LEGACY_COLUMNS[file]` holds them as literals) and declares each one not defined by the new
FileSpec. Legacy units whose e1e107c content would break A1 or A5 are written in the neutral form shown (labels
without glued words or numbers, registry ids instead of tier words).

### 6.3 Inputs of the e1e107c rules (the substitutions)
| e1e107c input | now |
|---|---|
| drug-dose flags of record (`drugdose.csv` flags) | core's legacy `drugdose.csv` `flags` (registry ids of core's dd flags joined by "; ") |
| 'noisy plate (z scaled)' per (dd, gene) | the F1 rule on the same numbers (`_dd_gene_scale`, `PLATE_SCALE_FLAG` 1.2 of e1e107c) |
| 'position correction uncertain' | core's legacy `DD_posunc.npy` |
| 'position effect removed' | abs(DD_poseff) > 0.2 (e1e107c) |
| neighbour tier and partners | from the final masks of F7-F11: per dd, its pair records with F8 (e1e107c 'artifact'), F9 ('top dose') or F10 ('dose response'), and the partners of a record with F11; the main record = the first by (flag F8, F9, F10), then shared descending, then dd_b; the tier is written as the registry id; `tables_legacy.NB_TOKEN = {F8 id: NB_FLAG, F9 id: NB_TOP}` |
| cell-cycle share and token | none (NaN share, no token: modules left the numeric layer) |
| translation-inhibitor token | none (A2: tables reads no class list) |
| line_measured | core's legacy `tensor/line_measured.npy` |
| t | the new calibration (2.18) |
`tables_legacy.gene_flag_inputs(out)` reads these from the written files; `_legacy_units` calls the same inner
function with the in-memory values before the files exist, so both give the same strings.

### 6.4 Units dropped without a legacy copy (tables C2, now contract 7.2 exception (a))
A unit whose e1e107c content is an xref source value, a name-rule result, text with `BANNED_WORDS`, or a label glued
to words is not written (a legacy unit holding it would fail A1, A2 or A5 checks of the converted stage): genes
`noise_rna`, `corr_with_S`, `corr_with_G2M`, `cc_slope_S`, `cc_slope_G2M`; drugdoses `salt_base`,
`mechanism_classes`, `chembl_mechanisms`, `annotation_alert`, the Tahoe annotation columns, the module columns
`S_PHASE_*`, `G2M_PHASE_*`, `PROTEASOME_*`, the e1e107c `nb_where`; drugs `targets`, `moa_fine`, `moa_broad`,
`approved`, `mechanism_classes`, `chembl_*`, `annotation_*`, `salt_base`; lines annotation columns (`Organ`,
drivers); info.json `neighbour_rule`, `translation_inhibitors`, `annotations`, `chembl_release`, `tp53_*`,
`cell_cycle_rule`, `drug_effects_clean`, `genes_with_clean_*`. The readers checked at e1e107c test for their presence
(graph 685-690 `if c in tdd`, validate 454 / 1258, direction 942 optional file, embed 486, query 2658, html_map
`.get`); the land pipeline (8.5) is the check. Fallback, decided at land: if a legacy stage fails on a dropped unit,
add it as a neutral legacy unit (NaN, -1 or "") unless its name is a `check_numeric_tree` literal (then file a
contract question). Units whose name stays but whose e1e107c meaning was a flag consequence change meaning to the
flag-free rule (line_effects `n_dd_up`, `n_dd_down`, `best_*`: over every drug-dose; drug_line_top rows: values only;
TABLES-64, -66); this is the second part of C2. Units written with the neutral value "" because their e1e107c values
were words chosen by a threshold rule: drug_effects `pattern_up`, `pattern_down` (6.2; OBJECTIVITY-8).

### 6.5 Retired legacy test blocks (`tests/retire/tables.txt`)
Block ids are `<file stem>::<block name>` as the harness names the checks (contract 8.6); the names below are the
check texts of e1e107c. The builder retires exactly the listed blocks that fail on the converted stage; a listed block
that still passes keeps running.
| block (check text) | replacement | until | reasons |
|---|---|---|---|
| `checks::CDKN1A best clean raiser is a DNA-damage drug` | `test_tables_rules::planted_best_raiser` | - | TESTS-32 |
| `checks::HMOX1 best clean raiser is an NRF2 / proteotoxic drug` | `test_tables_rules::planted_best_raiser` | - | TESTS-32 |
| `checks::FTH1 / FTL lowered by ciclopirox` | `test_tables_rules::planted_lowered_rank` | - | TESTS-33 |
| `checks::line_effects has every gene x line` | `test_tables_rules::row_counts` | - | TESTS-34 |
| `checks::per-line |z| cut is calibrated and used` | `test_tables_rules::calibration` | - | TESTS-35 |
| `checks::per-line p53 response is in drug_line_top, TP53-WT lines only` | `test_tables_rules::drug_line_top_k_of_n` | - | TESTS-35 |
| `checks::lines.n_dd_depleted: abundance-trusted drug-doses` | `test_tables_rules::abundance_flag_counts` | - | TESTS-37 |
| `checks::clean == not common.has_artifact(flags) on every drug_effects row` | - | - | TESTS-51 |
| `checks::(a) neighbouring wells: the planted copy is tier 'artifact' with its partner` | `test_tables_rules::nb_planted_copy` | - | TESTS-52 |
| `checks::(b) the per-gene reading` | `test_tables_rules::nb_gene_flag` | - | TESTS-52 |
| `checks::(c) a copy at the drug's top dose is tier 'top dose'` | `test_tables_rules::nb_top_dose` | - | TESTS-52 |
| `checks::(d) the source well and the copy's other doses have no tier` | `test_tables_rules::nb_planted_copy` | - | TESTS-52 |
| `checks::(e) the flagged copy is never a planted gene's best clean raiser` | - | - | TESTS-52 |
| `checks::(f) tables VERSION 5: info.json neighbour_rule names the same tiers` | `test_tables_rules::nb_tallies` | - | TESTS-52 |
| `checks::neighbouring wells: planted answers` | `test_tables_rules::nb_planted_copy` | - | TESTS-52 |
| `checks::section 4 (neighbouring wells): the planted artifact and top-dose tiers` | `test_tables_rules::nb_tallies` | validate-genotype | TABLES-23 |
| `checks::(g) translation inhibitor: the drug-dose token` | - | - | REVIEW-DATA-DOCS-158 |
| `checks::the translation inhibitor's drug note shows its class line` | - | vault | REVIEW-DATA-DOCS-158, VAULT-68 |
| `checks::sections 1 and 9: the translation-inhibitor caveat words` | - | validate-genotype | REVIEW-DATA-DOCS-158 |
| `checks::(i) KRAS codon-12 selectivity` | `test_tables_rules::selectivity_planted` | - | TESTS-60, TESTS-61 |
| `checks::(j) TP53 'not recorded' (never 'wild type')` | - | validate-genotype | TABLES-43 |
| `checks::(k) dose = plate: dose_plates` | `test_tables_rules::dose_plate_design` | - | TESTS-63 |
| `test_fix_back::dose_response_tier` | `test_tables_rules::nb_dose_k` | - | TESTS-114 |
The blocks "(h) lfc_vs_dmso = lfc + the plates' DMSO offset" (TESTS-59 KEEP: the legacy drug_effects and gene_dd keep
the rule), "'expressed' is the tensor's line_measured", "un-planted genes rarely pass the per-line cut" and "(i)
drug_line_response: growth and response strength bit for bit" are expected to pass and are not retired.

### 6.6 Standing request `plan/requests/tables--final.md`
Applied in the round-9 amendment step: delete `tahoemap/tables_legacy.py`, `DEPRECATED`, `__getattr__`,
`_legacy_units`, every legacy unit and the legacy file `tables/drug_effects.parquet` with its FileSpecs; delete the
retire entries whose blocks were deleted by the harness's final request; regenerate `docs/flags/tables.md` and the
README; bump `VERSION` to 9.

---------------------------------------------------------------------------------------------------------------------

## 7. `tahoemap/mechanisms.py`

tables stops importing `mechanisms` (TABLES-03); `check_numeric_tree` enforces it for `tables.py` (no import of
mechanisms, reference or xref; no literal equal to an `XREF_SOURCE_COLUMNS` entry such as "targets", "moa-fine",
"Organ", "Driver_Gene_Symbol"). The module itself is owned by xref (contract 7.4) and its items (TABLES-115..135) are
disposed in the reference/xref spec; `mechanisms.class_info` and the other names legacy readers import stay importable
until round 9 (xref's standing request). The only remaining caller inside the tables package is
`tables_legacy.same_mechanism` (function-level import), used only by the legacy tests through `neighbour_wells`. The
e1e107c uses inside tables go as follows: drug classes, Tahoe and ChEMBL annotations, `chembl_release`, the class text
and the translation-inhibitor class move to xref (round 5; the suite-list ones only with `--with-suite-lists`); the
'same mechanism' tier becomes an xref pair flag beside `tables/dd_pairs.parquet` (TABLES-17, LOOKUPS-EXPLORER-181).

---------------------------------------------------------------------------------------------------------------------

## 8. Analysis description (for the docs package and explorer-export)

The docs package (round 4: README.md, docs/DESIGN.md, docs/method.md) and explorer-export (round 8: docs/explorer.md,
docs/explorer-data.md) replace their tables text with the paragraphs below (the REVIEW-DATA-DOCS items of section 12
name the places). The text holds definitions and numbers only; parameter values are printed from
`tables/info.json["parameters"]` where a page shows them.

**The tables stage.** The tables stage writes per-entity tables of the pooled values of the effects stage and the
per-line values of the tensor stage. It writes one row per gene token and drug-dose (`tables/gene_dd.parquet`), per
gene token and line (`line_effects.parquet`), per drug-dose and line (`drug_line_response.parquet`), and one row per
gene token, drug-dose, drug, line, plate, plate-dose group and well. It writes every pair of wells on one plate, every
pair of drug-doses with wells on a common plate, every pair of plates and every pair of doses of one drug. Every value
depends only on the counts and the experimental design; rows are ordered by the label-free keys of `keys.py`. Flags
are written in flag columns and under `tables/flags/`; no value, row, order or cut depends on a flag.

**Calls and counts.** A gene token is called up at a drug-dose when the effects stage's q of the one-sided test is
below Q_CUT and the pooled log2 fold change is at least LFC_MIN (down: the mirror); `call_unscaled` applies the same
rule to the q computed without the plate factor. Per line, a gene token counts toward `n_lines_up` when its per-line z
is at least LINE_Z and its per-line log2 fold change is at least LFC_MIN; `lines_up_keys` lists every such line by
per-line z (ties by line key), so `n_lines_up` is its length. The per-line cut t of line_effects, drug_line_top and
drug_line_response is calibrated on the per-line z of every (gene token, drug-dose) pair with pooled abs(z) below
NULL_POOLED_Z: t is the smallest value from LINE_Z_FLOOR upward, on a grid of CAL_STEP, at which the expected count of
chance values beyond t over the drug-doses of a token (the tail fraction times the median count of drug-doses with a
value) is at most LINE_CHANCE_MAX. `info.json["calibration"]` records the tails, t and whether the grid end was
reached.

**Vehicle-referenced fold change.** `lfc_vs_dmso` = pooled lfc + the mean, over the drug-dose's used wells, of the
plate's vehicle offset (`atlas/effects/plate_offset.npy`, defined by core 3.3 step 5: the median over lines of the
plate baseline minus the vehicle log CPM of the plate); the vehicle is the drug whose label starts with
VEHICLE_PREFIX ("DMSO") or the label given with `--vehicle`, and the number of vehicle wells per plate is in
`tables/plates.parquet` (`n_vehicle_wells`). `lfc_vs_dmso_W0` is the same from the pooled lfc without the
well-position correction. The flag `dd_gene_vehicle_ref_sign_differs` marks a sign difference of at least
its threshold.

**Lists of k of N.** Every capped list states its population: `drug_line_top` holds the first TOP_CELLS (drug-dose,
line) cells per gene token and direction by per-line z beyond t, with `n_cells_passing` (N) and `n_tied_beyond`; the
full set is `tensor/DDL_z.npy`. `drugdoses.top_up_cols` holds the first TOP_GENES called tokens by z, with N =
`n_genes_up`; the full set is `gene_dd.parquet` rows with `call == 1`.

**Line selectivity and abundance.** For a drug-dose and line, `n_genes` counts the gene tokens with abs(per-line z)
at least t; `rel_log2 = log2((n_genes + 1) / (m + 1))` with m the line's median n_genes over drug-doses; `sel_z` is
rel_log2 minus its median over the drug-dose's lines, divided by max(1.4826 x MAD, SEL_MAD_FLOOR). The abundance and
response values are the effects stage's, with their uncorrected twins. The flags `dl_sel_z_ge_and_n_genes_ge` and
`dl_abundance_z_le` mark sel_z and abundance_z beyond their thresholds.

**Neighbouring wells.** For every ordered pair of drug-doses with wells on a common plate, `dd_pairs.parquet` gives
the smallest distance between their wells (Chebyshev distance on the 8 x 12 grid; 1 = side or corner contact) and how
many of the first drug-dose's called gene tokens the second moves with the same sign at abs(z) >= NB_Z (`shared`,
`share`, `top_share`), and the same shares at the first drug's other doses (`other_share`), at the second drug's
other doses (`partner_own_share`) and at its lower doses (`dose_k`). The drug identity is the design drug key; no
annotation enters. The flags `nb_touching_*` mark touching pairs beyond the share thresholds and split them by the
other-dose shares; `info.json["neighbour_flags"]` gives, per flag, the touching pairs set and the count expected from
the pairs three or more wells apart (far pairs set / far pairs judged x touching pairs judged).

**Dose and plate.** `drugs.parquet` gives per drug the drug-doses (ascending conc), the called tokens per dose, and
whether two of its doses share a plate; `wells.parquet` and `drugdoses.plates` give the plate and well of every dose.

**Signatures.** `drugdose_signatures.gmt` holds, per drug-dose, the set of gene tokens with call +1 and the set with
call -1 (members: the token label; one entry per token; empty sets written); `drugdose_signatures_unscaled.gmt` uses
`call_unscaled`.

**What the tables stage does not write.** Drug annotations (Tahoe moa_fine classes and targets), cell-cycle shares
and slopes, module correlations, name-pattern classes, salt-form names and TP53 status are cross-references (xref, round 5; genotype,
round 6). The translation-inhibitor class is a suite list, written by xref only with `--with-suite-lists`.

---------------------------------------------------------------------------------------------------------------------

## 9. Tests and acceptance

### 9.1 `tests/test_tables_rules.py` (rewritten; `TEST = {"package": "tables", "kind": "unit", "required": "land"}`
for the toy checks, and an output part run on the land pipeline's output)
Unit checks on toy arrays (no run):
- `calls_copied`: gene_dd `call` equals DD_call; genes and GMT counts equal the column sums.
- `line_counts_unmasked`: a value in a line set in core's line flags still counts (TABLES-N02); lists in z order with
  ties by line key; `len(lines_up_keys) == n_lines_up`.
- `best_ties`: two drug-doses with equal z: best = lower dd, `n_tied = 1`; relabelling drugs changes nothing.
- `top_k_cells`: TOP_CELLS + 3 cells tied at the cut: k rows, `n_tied_beyond = 3`, `n_cells_passing` = N.
- `calibration`: a histogram with no grid value meeting the rule gives t = CAL_Z_MAX and `reached_grid_end`; an empty
  null gives t = LINE_Z_FLOOR and `null_empty`; the result is the same for gene order permuted and chunk 1, 7, all.
- `nb_toy` (the e1e107c toy of test_tables_rules, kept as data): the copy pair sets F7 and F8; the top-dose copy sets
  F7 and F9; a lower dose moving 4 of the top 10 shared tokens sets F10 (`nb_dose_k`); renaming the drugs or giving
  them one annotation changes nothing (TESTS-89); every template renders with numbers only (TESTS-90).
- `flags_registry_part`: every entry valid (ids, levels, thresholds, templates <= 300 characters, no `BANNED_WORDS`),
  every threshold read only in the four flag functions (TESTS-91).
- `selectivity_rule`: sel_z and rel_log2 equal the formula for every (dd, line); F5 equals its rule (TESTS-92).
- `row_groups_fixed`: PartWriter output identical (bytes of every row group, `_parts.json`) for chunk 1, 7 and all.
- `legacy_equal`: `tables_legacy.gene_flag_inputs(out)` gives the strings `_legacy_units` wrote.
Output checks (on the land pipeline output; planted signals found by keys from the generator's truth file):
- `row_counts`: rows = D*G, G*L, D*L, G, D, DR, L, P, VP, N, P*(P-1)/2, sum of n_p*(n_p-1), 2*D (TESTS-34).
- `planted_best_raiser`: the planted raiser drug-dose of each planted token is `best_up_dd` by value (TESTS-32).
- `planted_lowered_rank`: the planted lowering drug-dose ranks first by z among all rows of the token (TESTS-33).
- `drug_line_top_k_of_n`: per (token, direction) `min(TOP_CELLS, N)` rows; every omitted passing cell has a smaller
  value or a larger (dd, line) key (TESTS-35).
- `abundance_flag_counts`: lines `n_dd_abundance_flag` equals the F6 mask column sums; no count depends on another
  flag (TESTS-37).
- `nb_planted_copy`, `nb_gene_flag`, `nb_top_dose`, `nb_tallies`: the planted copy pair (keys of the truth file) has
  F7 and F8 set with `shared`, `share` in the record; F4 is set on the copied tokens only where the source moves them
  the same way; the top-dose copy has F9; the source and the copy's other doses have no pair flag; their values and
  ranks are identical in a run with `TAHOEMAP_FLAGS_TEST=blank` (TESTS-52).
- `selectivity_planted`: the planted MEK-type drug-dose has F5 set in at least 4 of the planted lines (keys) and in at
  most 1 other line; FAIL below the bound (TESTS-60, TESTS-61).
- `dose_plate_design`: `drugs.doses_share_a_plate` and `wells` / `drugdoses.plates` reproduce the generator's layout
  (TESTS-63).
- `lfc_vs_dmso_rule`: `lfc_vs_dmso - lfc` equals the mean plate offset over the used wells (atol 1e-5) (TESTS-59).
`tests/synth_plants/tables.py` re-declares through the harness plug-in API the existing plants the checks use (the
neighbouring-well copy at 0.5 uM and the top-dose copy at 5 uM, the KRAS-line drug at two doses, the raiser and
lowering drug-doses) and adds one: a lower dose of the top-dose-copy drug that moves 4 of the copy's top 10 shared
tokens (for F10).

### 9.2 Acceptance commands and expected results
1. `python3 tests/test_contract.py --static`: no FAIL; `tables.py` converted (CONTRACT 2.0.0); `tables_legacy.py`
   LEGACY; the registry part valid; `docs/flags/tables.md` equal to `flags.doc_markdown("tables")`.
2. `python3 tests/run_tests.py --seed 0`: no FAIL; the blocks of 6.5 RETIRED (or still passing), the replacements
   PASS; `test_contract` output checks pass on the run (schema_complete: every unit of every tables file declared;
   rows and orders as declared; `legacy_units` lists the units of 6.2).
3. `python3 tests/test_tables_rules.py`: every check of 9.1 PASS.
4. Output relations on the fixture run (each a check of `test_tables_rules` or `test_contract`):
   - `genes.n_dd_up[g] == sum_d (gene_dd.call == 1)`; core's `drugdoses.n_genes_up[d] == sum_g (gene_dd.call == 1)`;
     the GMT set `dd{d:05d}_up` has `n_genes_up[d]` members; the same for down and for the unscaled twins.
   - `sum_l line_effects.n_dd_with_value[g, l] == sum_d gene_dd.n_lines_with_value[g, d]` (both count the finite
     values of the token's slab); `sum_l drug_line_response.n_genes_with_value[d, l] == sum_g
     gene_dd.n_lines_with_value[g, d]`.
   - `n_up + n_down == n_genes` in drug_line_response; `share == shared / nsig_a` in dd_pairs; `shared <= nsig_a`.
   - `info.json["calibration"]`: t >= LINE_Z_FLOOR; `expected_chance <= LINE_CHANCE_MAX` unless `reached_grid_end`.
   - plate_pairs rows = P(P-1)/2; well_pairs rows = sum over plates of n_p(n_p - 1); wells_without_slot = wells
     with slot -1.
   - legacy drug_effects rows = pairs with abs(z) >= 3 or q < Q_CUT; its values bit-identical to gene_dd's.
5. Invariance: `python3 tests/test_invariance.py --to tables --variants R,N,K,P,D,S,X,chunks:min,chunks:7`:
   `Report.ok()` for atlas, tensor and tables files in each variant. Design facts per variant: R, N, K: label units
   (symbol, drug, dose, cell_name, label, GMT members, legacy label units) map through the entity maps; no tables unit
   has a `label_rule`, so a K difference is a FAIL; P: every key and order is a `keys.py` key, token ids map; D: the
   vehicle by `common.is_vehicle` with `--vehicle`; S: no input file name is read; X: tables reads nothing of the
   reference cache; chunks: row groups of ROW_GROUP_GENES genes, histograms of counts, products summed in float32 over
   exact integer counts, so every file is byte-identical except run_fact units.
6. Inert: `python3 tests/test_inert.py --to tables --modes blank,random:1,extreme,min_cells`: `Report.ok()` and the
   flag layer changed (blank: every tables flag empty; random:1: masks differ from the base; extreme: thresholds at
   -1000 x (k + 1)). Only units with flag roles may differ: flag_ids, expressed, n_lines_expressing, the tallies, the
   legacy flag units (clean, flags, the masked legacy counts and lists, nb_*), info.json flag keys.
7. Scale: `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages tables --genes 62713 --zero-read-tokens 200
   --low-read-tokens 200`: peak RSS <= 1.10 x `mem_need` + 0.10 GB and `mem_need` <= 3 x measured + 0.5 GB; final
   bytes within 10 % + 1 MB of `disk_bytes` (bytes-per-row constants calibrated on this fixture); `need()` at
   REAL_DIMS reported: mem 0.353 GB, disk 6.4 GB (5.6 GB without legacy units), tmp none.
8. Line length <= 120 in every owned `.py`; the model-name check judged; no `BANNED_WORDS` in tables outputs,
   docstrings, registry entries and FileSpec definitions (legacy units included: tier words replaced by ids).
9. `test_contract.imports_resolve`: every name of 6.1 resolves through `__getattr__` (C5).
Expected numbers at REAL_DIMS (for the delivery, from the formulas): rows gene_dd 70,991,116; line_effects 3,135,650;
drug_line_response 56,600; genes 62,713; drugdoses 1,132; drugs 380; lines 50; plates 14; plate_dose_groups 42;
plate_pairs 91; wells 1,344; well_pairs and dd_pairs at most 127,680; GMT sets 2,264 per file; drug_line_top at most
1,881,390.

### 9.3 Lessons of brief section 4, as designed in
| lesson | where |
|---|---|
| tie groups relax only their order column | drug_line_top `rank` (order) with `rank_n_tied`; no `tie_group` file-level relaxation beyond keys (2.4) |
| volatile keys exact names | run_fact units by exact path: `chunk_genes_*`, `minutes`, `peak_rss_mb` (2.18) |
| key lists mapped | `lines_up_keys`, `top_*_cols`, `dds`, `wells`, `plates`, `vehicle_wells` declared key_ref lists (C6) |
| identical-data tokens | tokens of one gene_key tie group compared as multisets by compare_outputs; tables orders by `col` only |
| ft_scan | thresholds read only in the four flag functions; module constants never equal a threshold name upper-cased (1.4) |
| test_scale without temporaries | `tmp_bytes` empty with the reason in `notes` (3.2) |
| toy fixtures write `_parts.json` | the PartWriter sidecar format of the contract; `row_groups_fixed` check (9.1) |
| close memory maps (Windows), flush loops too | 3.1, 4 |
| no whole D x G float64 array; chunk by memory_gb; slice columns before rows | 3.1 (column slices of D x G inputs, `s3` int8) |
| means over wells with a value | lfc_vs_dmso mean over used wells with a finite offset; F1 mean over wells with a finite factor |
| tie-breaks by keys | 2.1 (best, top-k, ranks, pairs: `col`, `dd`, `line`, `plate` keys; plates by `keys.plate_rank`) |
| mem_need from arrays held with the smallest chunks | 3.2 (phase holds at chunk 1, max over phases) |
| readers of partitioned tables filter rows | tables reads no partitioned table; consumers use `common.read_rows` |
| q underflow | `log10_q_*` beside q in gene_dd and genes; q printed through `fmt_q(log10_q=...)` |
| no interpretation words in docstrings or README | `schema.readme`; the docstring states inputs, formulas, constants, outputs (TABLES-01) |
| flag text built per chunk | `flag_ids` and legacy flag strings coded per row group (2.2) |
| registry texts without interpretation words; no label glued to a word | 5 (templates of numbers; tier words replaced by ids in legacy units) |
| model-name grep judged at land | 9.2 step 8 |
| NOTES.md and frequent commits | `plan/notes/tables.md` updated after each phase of the build; the build commits after each passing step |

---------------------------------------------------------------------------------------------------------------------

## 10. Dependencies

### 10.1 On core (round 2; its spec 10-core.md)
- Arrays with every token and every drug-dose (vehicle included), key order: DD_lfc, DD_lfc_W0, DD_z,
  DD_z_unscaled, DD_qup, DD_qdn, their `_unscaled`, DD_log10_q* and their `_unscaled`, DD_call, DD_call_unscaled,
  DD_poseff, plate_offset, plate_scale_gene, line_cpm, DD_A, DD_A_uncorrected, DD_Az, DD_beta, DD_rcor and their
  `_uncorrected`; tensor DDL_z, DDL_z_unscaled, DDL_lfc, DDL_lfc_W0 (no masking), well_umi.
- Tables genes, lines, plates, vps, wells, drugdoses parquet (core 3.10) with `used_w`, `n_wells`, `slot`, `vp`.
- Flags `line_cpm_lt_frac_median_line`, `line_cpm_lt_frac_pooled_cpm`, `dd_gene_position_donors_lt_min`, and the
  gene, line, well, plate, vp, dd flags (for `flag_ids` columns).
- Legacy units read by `tables_legacy` until round 9: `drugdose.csv` flags, `tensor/line_measured.npy`,
  `DD_posunc.npy`, `atlas_core.PLATE_SCALE_FLAG` (or the copied value).
- If core's FileSpec names differ from those above, only `tables.INPUTS` changes.
### 10.2 On contract and harness (round 1)
- `common.PartWriter`, `read_rows`, `chunk_size`, `close_memmap`, `Need`; `keys.top_k`; `flags.*`; `schema.readme`.
- The contract changes of section 11; the harness block ids of 6.5 and its plant plug-in API (9.1).
### 10.3 What later packages need from tables
- space (round 4): embed reads `gene_dd` (every pair; no `clean`, no `salt_base`) and `info.json["line_z_threshold"]`.
- comparisons (round 5): `drug_line_response` sel_z / rel_log2 and twins, `gene_dd`, the flags as flags only.
- xref (round 5): writes cc_share, cc slopes, corr_with, noise-RNA name rule, salt_base, annotations, the
  translation-inhibitor suite flag (VAULT-68, REVIEW-DATA-DOCS-155, -158), the same-annotation pair flag beside
  `dd_pairs` (TABLES-17, LOOKUPS-EXPLORER-181) and the module-column neighbour flags (LOOKUPS-EXPLORER-105).
- validate-genotype (round 6): TP53 rows (TABLES-43); reads `info.json["neighbour_flags"]` and dd_pairs.
- vault, map, lookups, explorer-export: read `gene_dd` (k of N), `lines_up_keys`, `top_*_cols`, the structured dose /
  plate / well columns, flags through `flags.render`; drop every legacy unit read.
- docs (round 4) and explorer-export (round 8): the text of section 8.

---------------------------------------------------------------------------------------------------------------------

## 11. Contract changes (C1-C6): applied in `01-contract.md`

- C1 (`tahoemap/tables_legacy.py`, `LEGACY_MODULES`, legacy scanning, deletion required at integration): C7.3
  (tables owned files), C6.1 (`LEGACY_MODULES`), C3.5 (`check_numeric_tree`), C4.7 (`ft_scan`), C5.9
  (`one_definition`), C3.7 (`deprecated_unused` through `DEPRECATED`).
- C2 (legacy units that would break A1, A2 or A5 are not written; flag consequences keep the name with the flag-free
  meaning): C7.2 exception (a), stated by meaning (words chosen by a threshold rule included; OBJECTIVITY-8); listed
  in 6.4.
- C3 (labels mapped in every unit with `label_field`; line labels `cell_name`, `depmap_id`, `cellosaurus_id`): C5.3,
  C5.6.2 step 3, C3.3.8 (with `cell_line_id` = `cellosaurus_id` as one label, OBJECTIVITY-1).
- C4 (key columns of two-axis flag records: `dd`, `dd_b`; `plate`, `plate_b`): C4.4, C3.2 `read_set`.
- C5 (`__getattr__` + `DEPRECATED` in `imports_resolve`): C3.7, C7.2.
- C6 (`list<int32>` key_ref columns mapped element by element): C5.6.2 step 4.

Also owned now (FEASIBILITY-3): `tahoemap/surface_parts/tables.py` with `SECTIONS` for the dossier sections G2-G6,
D1-D2, P4-P5, P7 and L1-L6 of 70-surfaces 2.2-2.4 (the converted readers of 70-surfaces 1.2 move here from
surfaces-base); test `test_tables_rules::dossier_sections` (each section built from the seed-0 fixture OUT equals the
rows of its source file in the declared order and cap) and `test_invariance --dossier` in the acceptance.

---------------------------------------------------------------------------------------------------------------------

## 12. Dispositions

Each entry: what is done and where in this spec. "Legacy" units are those of 6.2, removed by `tables--final`.

### 12.1 Items routed from the tables audit

#### TABLES-01 — NUMBERS-ONLY — package `tables`
The module docstring states inputs (1.1), phases (1.3), formulas (2) and constants (1.4) only; every example with a
drug, gene, line or plate name and every reading of meaning is dropped. Checked by the A5 docstring scan (9.2 step 8).

#### TABLES-02 — FIX — package `tables`
`tables.need(dims, opts)` lists the arrays held at the peak phase with chunk size 1 (3.2); each phase's chunk comes
from `common.chunk_size(memory_gb, BYTES_PER_x, n, FIXED_x + RUNTIME_GB)`, so the held arrays are subtracted before
sizing the chunk (3.1); no memory figure is hard-coded in a docstring. `test_scale` measures it (9.2 step 7).

#### TABLES-03 — XREF — package `tables`
tables imports nothing from `mechanisms`, `reference` or `xref` and reads nothing under `reference/` or `xref/`
(1.1, 7); every annotation column leaves the stage (6.4); `check_numeric_tree` enforces it.

#### TABLES-04 — KEEP — package `tables`
The call rule (q < Q_CUT and abs(lfc) >= LFC_MIN) and the per-line rules (LINE_Z, STRONG_LFC, t) stay, applied
uniformly to every token and drug-dose. The call is core's `DD_call` (one definition, TABLES-N10); LINE_Z and
STRONG_LFC are tables Params printed from `info.json["parameters"]`; the unscaled call is TABLES-47.

#### TABLES-05 — UNCAP — package `tables`
`tables/gene_dd.parquet` holds every (gene token, drug-dose) pair, partitioned by `col` in fixed row groups with
`gene_dd_parts.json` (2.2). The keep rule survives only as the row rule of the legacy `drug_effects.parquet`, whose
FileSpec names gene_dd as the full set (6.2, TABLES-N09); converted consumers read every row.

#### TABLES-06 — NUMBERS-ONLY — package `tables`
No pattern words and no pattern code in new units: the per-dose values are the gene_dd rows of the drug's drug-doses
(`drugs.dds` gives them in ascending conc), and `drug_dose_pairs.parquet` gives every dose pair's cosine. An integer
code with thresholds 2.0 / 1.0 / 0.75 x thr / 0.5 would grade the same numbers, so none is written. The e1e107c words
remain only in the legacy drug_effects `pattern_*` units until explorer-export lands.

#### TABLES-07 — FLAG — package `tables`
Flag composition leaves the numeric code: the registry part (5) defines the tables flags, `flags.write` stores them,
`flag_ids` columns (`flags.ids_column`) carry them; no numeric code path reads a mask (A3; inert tests 9.2 step 6). The
e1e107c `flag_strings` survives in `tables_legacy` for legacy units only.

#### TABLES-08 — FLAG — package `tables`
tables writes no translation-inhibitor token and rewrites no flag per item. The suite-list flag (xref, only with
`--with-suite-lists`) is a drug-dose flag set on every item of the drug-dose; the per-item sign is the `lfc` column.

#### TABLES-09 — NUMBERS-ONLY — package `tables`
`CC_CLEARED` ("explains ~N% here") is gone from the stage; the share is the number `cc_share` written by xref
(round 5); no per-item rewrite of a flag. The deprecated constant stays importable from `tables_legacy` (6.1).

#### TABLES-10 — FLAG — package `tables`
The cleared / not-cleared cell-cycle result is not computed in tables; the xref part that computes `cc_share` writes
it as an inert flag with its registry thresholds (CC_SAFETY, CC_SHARE_MAX). No tables number reads it (10.3).

#### TABLES-14 — FLAG — package `tables`
Every well pair on every plate is in `well_pairs.parquet` (vehicle wells and excluded plates included) and every
drug-dose pair sharing a plate in `dd_pairs.parquet` (2.15, 2.16); an excluded plate is core's
`plate_excluded_by_option` flag on the plate, readable beside `plate_at_min`. Wells whose position is unknown (slot
-1, allowed by contract 3.3.4) stay with -1 geometry and are counted in `info.json["neighbour"]["wells_without_slot"]`
instead of stopping the stage (TABLES-N04).

#### TABLES-15 — LABEL-FREE — package `tables`
Plates are visited in `plate` key order; the placement of a pair is the minimum (cheb, orient, plate key) with
`n_well_pairs_at_min` counting the placements at that minimum; every placement is a row of well_pairs (2.16).

#### TABLES-16 — LABEL-FREE — package `tables`
"Different compounds" = different design drug keys (`same_drug` from `drug_rank`); the salt-form name rule is an xref
column (TABLES-77).

#### TABLES-17 — XREF — package `tables`
The tables flags F7-F11 use no annotation; xref (round 5) writes the same-annotation pair flag (Tahoe moa_fine /
targets; a suite class only with `--with-suite-lists`) keyed by (`dd`, `dd_b`) beside `dd_pairs` (10.3).

#### TABLES-18 — NUMBERS-ONLY — package `tables`
`nb_alert` prose is replaced by the F7-F11 templates (shared, nsig, share, top_share, other_share, dose_k with their
thresholds); plate and well appear as keys in dd_pairs columns, never glued into text (5).

#### TABLES-19 — FLAG — package `tables`
Every pair is scored whatever its sizes (dd_pairs holds nsig_a, nsig_b, ntop_b, shared, share, top_share for every
pair); the size conditions are F7 thresholds (`nsig_min`, `ntop_min`, `shared_min`), so a pair without a flag shows
which number is below its threshold.

#### TABLES-20 — FIX — package `tables`
The literal 10 is the registry threshold `ntop_min` of F7, read only in `flag_neighbour`.

#### TABLES-21 — LABEL-FREE — package `tables`
Top lists use `keys.top_k(abs(z), k, key=col)`: ties by the gene key order, `top_tied_beyond_b` and
`dose_top_tied_beyond` written (2.16).

#### TABLES-22 — KEEP — package `tables`
A flag computed from another flag stays allowed inside the flag layer: F8-F11 read F7's final mask and F4 reads
F8, F9, F11, each listed in the entry's `inputs` (5). The e1e107c usable-dose filter read the token 'unreliable plate
only', which no longer exists (core writes ids); the other-dose shares are over every other dose (numbers, 2.16).

#### TABLES-23 — NUMBERS-ONLY — package `tables`
The tiers become flag ids F8 (higher doses below), F9 (no higher dose, lower doses below), F10 (no higher dose,
dose_k at or above) with the dd_pairs numbers that define them; no grade order in a cell. Legacy `nb_tier` holds the
id (6.2).

#### TABLES-24 — LABEL-FREE — package `tables`
Every partner has its own row in dd_pairs and in the flag records; the "main record" exists only for legacy units
and is the first by (F8, F9, F10), shared descending, then `dd_b` key (6.3).

#### TABLES-25 — UNCAP — package `tables`
`tables/dd_pairs.parquet` is the full pair table (every ordered pair sharing a plate, judged or not), with the flag
records of F7-F11 beside it (2.16, 5).

#### TABLES-26 — NUMBERS-ONLY — package `tables`
`expected_from_far = n_set_far / n_judged_far x n_judged_touching`, stated as the formula with its counts (5.1).

#### TABLES-27 — FIX — package `tables`
No global `np.errstate` or warning filter; local `errstate` only where NaN is the defined result; NaN / +inf / -inf
counts per written float column in `info.json["nan_counts"]` (1.2, 2.18).

#### TABLES-28 — FLAG — package `tables`
The neighbouring-well flag is inert: F4 and F7-F11 are registry flags; no 'clean' matrix exists in the numeric code;
legacy `clean` units are role `flag`.

#### TABLES-30 — FIX — package `tables`
Converted code reads flags with `flags.read_mask` / `read_set`; a missing flag file raises naming the stage to rerun.
`_tables_v5` and `dd_flags_of_record` exist only in `tables_legacy` for legacy importers (6.1).

#### TABLES-31 — FLAG — package `tables`
`dd_flags_of_record` and `gene_flag_inputs` leave the numeric API: they live in `tables_legacy` (legacy importers
only) and are deleted in round 9; converted stages (space, comparisons) read no flag for their numbers; surfaces read
flags through `flags.read_set` and `flags.render`.

#### TABLES-32 — TWIN — package `tables`
`lfc_vs_dmso_W0 = lfc_W0 + off` beside `lfc_vs_dmso` (2.2); the sign check is F3 with its tallies per plate (5.1).

#### TABLES-33 — FLAG — package `tables`
'selective' is F5 (`dl_sel_z_ge_and_n_genes_ge`) with registry thresholds; `n_dd_sel_flag` / `n_lines_sel_flag`
are flag tallies; `sel_z`, `rel_log2` and their twins are numbers for every (drug-dose, line) (2.5).

#### TABLES-34 — UNCAP — package `tables`
`tables/plate_pairs.parquet` holds all P(P-1)/2 plate pairs (91 at real size) with shared drug-doses and drugs; the
0.5 rule is F12 (2.13, 5).

#### TABLES-35 — FIX — package `tables`
GMT members are the per-token `label` (one entry per token, empty symbols kept as "token <id>"); empty sets are written;
the description holds numbers only; `gmt_sets.parquet` lists every set with its size; the unscaled twin file is
TABLES-N07 (2.17).

#### TABLES-36 — LABEL-FREE — package `tables`
The calibration histogram runs over every gene token (sums of counts; independent of order and chunk) (2.18).

#### TABLES-37 — FIX — package `tables`
The null uses every drug-dose with pooled abs(z) < NULL_POOLED_Z and a finite per-line value; `n_dd_reference` is the
median count of drug-doses with a value; no flag enters (2.18).

#### TABLES-38 — FIX — package `tables`
`calibration.reached_grid_end` and `calibration.null_empty` in info.json and a WARNING log line; LINE_Z_FLOOR stays a
Param (2.18, 1.4).

#### TABLES-39 — LABEL-FREE — package `tables`
`up_z_gap_between_drugs` / `down_z_gap_between_drugs` group drug-doses by `drug_rank` over every drug-dose with a
value (2.6); no flag-restricted gap is written.

#### TABLES-40 — UNCAP — package `tables`
`lines_up_keys` / `lines_down_keys` list every line (keys, ordered by per-line z then line key); `n_lines_up` is their
length (2.2).

#### TABLES-41 — LABEL-FREE — package `tables`
Every top list uses `keys.top_k` (value, then the entity key) with `n_tied_beyond`; drug_line_top ranks are
competition ranks with `rank_n_tied` (2.1, 2.4).

#### TABLES-42 — FIX — package `tables`
Required inputs missing stop the stage naming the file and its stage; optional inputs missing are listed in
`info.json["missing_inputs"]` with the columns left empty; a mis-shaped numeric input is an error (1.1, 2.18).

#### TABLES-44 — NUMBERS-ONLY — package `tables`
`drugs.lowest_active_dose_index` (-1 when the highest dose has fewer than MIN_ACTIVE_GENES called tokens) and
`n_doses_active` replace "low dose only (noise?)" (2.8).

#### TABLES-45 — SCHEMA — package `tables`
`n_wells` is int16 in the FileSpecs (2.2, 2.7); `schema.validate_frame` checks dtypes at write.

#### TABLES-46 — TWIN — package `tables`
`lfc_W0` and `fold_W0` (role twin) beside `lfc` and `fold` in gene_dd (2.2).

#### TABLES-47 — TWIN — package `tables`
gene_dd: `z_unscaled`, `q_*_unscaled`, `log10_q_*_unscaled`, `call_unscaled`, `n_lines_*_unscaled`; genes and
line_effects: unscaled counts and bests; GMT unscaled file (2.2-2.6, 2.17).

#### TABLES-48 — SCHEMA — package `tables`
`log10_q_up` / `log10_q_down` (from core's float64-computed log10 q) beside q in gene_dd and `best_*_log10_q` in genes;
q is printed through `common.fmt_q(log10_q=...)` (2.1).

#### TABLES-49 — FIX — package `tables`
No `measured_mask` fallback: core's line flags are required inputs for the flag-role units; numbers use no mask
(TABLES-N02, TABLES-N11).

#### TABLES-50 — XREF — package `tables`
`noise_rna` is not written by tables (6.4); xref writes the NOISE_RNA_RE name rule as an xref flag (10.3).

#### TABLES-51 — LABEL-FREE — package `tables`
The neighbour statistics count every gene token; no name pattern zeroes a token (2.16).

#### TABLES-52 — FLAG — package `tables`
The numeric code receives no 'clean' matrix; flags live in `tables/flags/` and flag columns; the legacy `clean` units
are computed only by `tables_legacy` for legacy readers (6.2).

#### TABLES-53 — NUMBERS-ONLY — package `tables`
New flag columns are named by what they hold (`flag_ids`, `n_dd_abundance_flag`, `n_dd_sel_flag`); 'clean' names exist
only as legacy units until round 9 (C2 of contract 7.2 allows the name; the values are flag consequences).

#### TABLES-54 — FLAG — package `tables`
genes `n_dd_up` / `n_dd_down` count every drug-dose; `n_dd_up_clean` survives only as a legacy flag_tally; per-flag
tallies are in `info.json["flag_tallies"]` (5.1).

#### TABLES-55 — LABEL-FREE — package `tables`
Bests take the first maximum in `dd` key order and write `best_*_n_tied` (2.1, 2.6).

#### TABLES-56 — DELETE — package `tables`
No best over a flag-defined subset is computed (A3); the flags at a best cell are read from the masks at
(best_*_dd, col). The legacy `best_clean_*` units are neutral constants until explorer-export (6.2).

#### TABLES-57 — TWIN — package `tables`
genes `best_*_lfc_W0` and the unscaled best (`best_*_unscaled_dd`, `best_*_unscaled_z`, ties) beside the scaled ones;
unscaled counts (2.6).

#### TABLES-58 — SCHEMA — package `tables`
genes.parquet has G rows (every source token, zero-read tokens included) with the key table's reads_total,
data_digest and tie columns (2.6).

#### TABLES-61 — TWIN — package `tables`
`rms_z_unclipped` (role twin of `rms_z`) in drug_line_response (2.5).

#### TABLES-62 — FIX — package `tables`
`response_sd` over every drug-dose with a finite per-line lfc, with `response_sd_n` and the `_W0` twin (2.3).

#### TABLES-63 — UNCAP — package `tables`
`response_sd` is written for k >= 2 values, with k in `response_sd_n`; MIN_SD_DD is removed (2.3, 1.4).

#### TABLES-64 — FLAG — package `tables`
line_effects counts and bests run over every drug-dose; no clean-scope column is computed; the e1e107c `_all` names are
legacy copies of the same numbers (6.2; C2 for the changed meaning of the un-suffixed names).

#### TABLES-65 — LABEL-FREE — package `tables`
Per (token, line) bests take the first maximum in dd key order with `best_*_n_tied` (2.3).

#### TABLES-66 — FLAG — package `tables`
drug_line_top rows depend on values only (no clean rows beyond the top); the flags of a cell are read from the
(dd, gene) masks at its (dd, col) (2.4).

#### TABLES-67 — UNCAP — package `tables`
`n_cells_passing` (N) per row and `n_tied_beyond`; the FileSpec names `tensor/DDL_z.npy` as the full set (2.4).

#### TABLES-68 — TEST — package `tables`
One rank rule: competition rank on the ranked value with `rank_n_tied`; `test_tables_rules::top_k_cells` and the
invariance variants P and chunks check it (9.1, 9.2).

#### TABLES-69 — TWIN — package `tables`
line_effects `best_*_lfc_W0`, `best_*_z_unscaled`; drug_line_top `lfc_W0`, `z_unscaled`, `pooled_lfc_W0`,
`pooled_z_unscaled` (2.3, 2.4).

#### TABLES-70 — KEEP — package `tables`
`direction` ("up" / "down") states which sign of the per-line z was ranked; the FileSpec defines it so (2.4).

#### TABLES-71 — FLAG — package `tables`
`abundance_trusted` exists only as a legacy flag unit; lines `n_dd_abundance_flag` counts F6 over every drug-dose;
the trusted-only count is the legacy flag tally `n_dd_depleted_clean` (6.2).

#### TABLES-72 — FLAG — package `tables`
`n_dd_depleted_clean` is a legacy flag_tally; no new unit counts over a flag-defined subset (6.2).

#### TABLES-73 — FLAG — package `tables`
'depleted' is F6 (`dl_abundance_z_le`, threshold -3.0); `abundance_z` stays a number; lines carries the tally (2.10).

#### TABLES-74 — TWIN — package `tables`
drug_line_response copies core's `_uncorrected` twins beside log2_rel_abundance, response_strength and response_r
(abundance_z has no twin in core) (2.5).

#### TABLES-75 — SCHEMA — package `tables`
drugdoses copies only the core drugdoses columns whose roles are statistic, value, twin, design or key_ref, by an
explicit list generated from core's FileSpec at schema load; xref, label-rule and flag columns are not copied (2.7).

#### TABLES-76 — UNCAP — package `tables`
`top_up_cols` / `top_down_cols` with z and lfc lists, N = core's `n_genes_up` / `n_genes_down`, `n_tied_beyond`; the
full set is gene_dd rows with `call` +1 / -1 (2.7).

#### TABLES-77 — XREF — package `tables`
`salt_base` is not written by tables (6.4); xref writes it as a name-rule column; numeric consumers use `drug_rank`.

#### TABLES-79 — UNCAP — package `tables`
`drug_dose_pairs.parquet`: cosine over every token finite at both doses (pairwise complete) with `n_genes`, for z,
z_unscaled, lfc and lfc_W0 (2.9).

#### TABLES-80 — LABEL-FREE — package `tables`
drugs.parquet rows in `drug_rank` order; the drug name is a label column (2.8).

#### TABLES-81 — KEEP — package `tables`
`best_dd`: most called tokens, ties to the higher conc (design); `best_dd_n_tied` added (2.8).

#### TABLES-82 — UNCAP — package `tables`
Every dose pair of a drug (3 pairs for 3 doses), keyed by (`dd_a`, `dd_b`) with `PairRule` (2.9).

#### TABLES-85 — XREF — package `tables`
`DD_FROM_DRUGS` columns (chembl_mechanisms, annotation_alert) are not written (6.4); the name stays importable from
`tables_legacy` for `tests/checks.py` until explorer-export (6.1); xref's drug-dose view carries the annotations.

#### TABLES-86 — XREF — package `tables`
lines.parquet copies only numeric and design columns of core's lines table and the three metadata label columns;
annotation columns (Organ, drivers) are xref's line view (2.10, 6.4).

#### TABLES-88 — UNCAP — package `tables`
`tables/plate_dose_groups.parquet`: one row per plate-dose group with factor and factor_raw (2.12); plates keeps
`plate_factor_max` as a summary.

#### TABLES-91 — FIX — package `tables`
Columns a FileSpec of core requires are read as required; no `KeyError` path; a missing column stops the stage naming
it (2.14).

#### TABLES-92 — FIX — package `tables`
`well_umi.npy` of the wrong length is an error; a missing file is listed in `missing_inputs` and `umi_total` is NaN
(2.14).

#### TABLES-93 — NUMBERS-ONLY — package `tables`
`info.json["counts"]`: `n_genes_with_up_call_dd`, `n_genes_with_down_call_dd` over every drug-dose, with twins; no
'inducer' / 'repressor' words (2.18).

#### TABLES-94 — TEST — package `tables`
Every written unit has a FileSpec entry and definition; `test_contract.schema_complete` fails otherwise; the README is
`schema.readme` (2.19).

#### TABLES-95 — LABEL-FREE — package `tables`
Every row order is a key order (`col`, `dd`, `line`, `w`, `plate`, `drug_rank`, `vp`, pair keys) declared with
`Col.order`; key tie columns copied from the key tables (2.1-2.16).

#### TABLES-96 — NUMBERS-ONLY — package `tables`
The shared doc strings become FileSpec definitions (formula, baseline, unit); `DOCS` for legacy readers is built from
them (6.1).

#### TABLES-97 — FIX — package `tables`
No fixed well positions in text: vehicle wells per plate are `plates.vehicle_wells` (keys) and `wells.parquet` slot
columns (2.11, 2.14).

#### TABLES-98 — NUMBERS-ONLY — package `tables`
genes column definitions are formulas and units; corr_with and noise_rna leave the stage (6.4).

#### TABLES-99 — NUMBERS-ONLY — package `tables`
gene_dd, line_effects and drug_line_top definitions are formulas (2.2-2.4).

#### TABLES-100 — NUMBERS-ONLY — package `tables`
drugdoses definitions are formulas; annotation columns are documented in the xref README (2.7).

#### TABLES-101 — NUMBERS-ONLY — package `tables`
drugs definitions are formulas (2.8).

#### TABLES-102 — NUMBERS-ONLY — package `tables`
lines definitions are formulas; genotype text only in the xref genotype README (2.10).

#### TABLES-103 — NUMBERS-ONLY — package `tables`
drug_line_response definitions are formulas (2.5).

#### TABLES-104 — NUMBERS-ONLY — package `tables`
plates and wells definitions; failed wells are core's flag with its registry rule (2.11, 2.14).

#### TABLES-105 — NUMBERS-ONLY — package `tables`
The calibration is stated by its formula, constants and this run's tails in info.json and the generated README (2.18).

#### TABLES-106 — DELETE — package `tables`
The cell-cycle README paragraph is deleted; the definition of cc_share is xref's README text.

#### TABLES-107 — NUMBERS-ONLY — package `tables`
The neighbour rule is stated by the registry entries (`docs/flags/tables.md`) and the dd_pairs definitions; the
explanatory paragraph is deleted (5, 5.2).

#### TABLES-108 — DELETE — package `tables`
The classes text leaves the tables README; with `--with-suite-lists` the xref README lists the suite lists as such.

#### TABLES-110 — KEEP — package `tables`
The dose-and-plate design fact stays, computed from the wells table with counts (`info.json["dose_and_plate"]`,
`drugs.doses_share_a_plate`, `n_plates`) (2.8, 2.18).

#### TABLES-111 — NUMBERS-ONLY — package `tables`
The README header states keys, baseline and units (`schema.readme`); no 'clean' / 'caveat' text (2.19).

### 12.2 Items routed from the core audit

#### CORE-04 — NUMBERS-ONLY — package `tables`
The neighbouring-well texts (FLAG_TEXT of NB_FLAG, NB_CLEARED, NB_TOP) are replaced by the templates of F4 and F7-F11
(numbers and thresholds only); the deprecated common names stay until contract--final (contract 3.7).

#### CORE-96 — NUMBERS-ONLY — package `tables`
tables writes the per-dose values (gene_dd rows of the drug's doses, drug_dose_pairs cosines) and no pattern word or
code (TABLES-06); `atlas_core.dose_shape` is deleted by core.

#### CORE-97 — FLAG — package `tables`
The per-gene flags of `gene_flags` are registry flags: F1 (`dd_gene_plate_scale_mean_gt`), F2
(`dd_gene_position_effect_abs_gt`) and core's `dd_gene_position_donors_lt_min`; `gene_flags` survives as a copy in
`tables_legacy` for legacy units only.

### 12.3 Items routed from the vault audit

#### VAULT-27 — SCHEMA — package `tables`
Dose, plate and well are structured: `drugdoses.wells`, `drugdoses.plates` (key lists), `wells.parquet` (plate, slot,
slot_row, slot_col, dd) and `drugs.dds`; the legacy `dose_plates` text is "" (6.2), so no text is parsed.

#### VAULT-68 — FLAG — package `xref`
The translation-inhibitor flag is a drug-dose flag of xref's suite-list part (source `suite_list:...`, only with
`--with-suite-lists`), because its membership comes from a compiled list (brief 3.6); tables writes no such flag; the
vault reads the flag and the per-line lfc as separate values (10.3).

#### VAULT-80 — UNCAP — package `tables`
gene_dd holds every (token, drug-dose) row; the vault shows the first N by z with "k of N" once converted (10.3).

#### VAULT-85 — UNCAP — package `tables`
`lines_up_keys` / `lines_down_keys` hold every line (keys), with `n_lines_up` / `n_lines_down` as N (2.2).

#### VAULT-86 — NUMBERS-ONLY — package `tables`
The per-dose z and lfc are gene_dd rows in `drugs.dds` order; `drugs.doses_share_a_plate` states the design; no
category words in new units (TABLES-06).

#### VAULT-87 — FLAG — package `tables`
The neighbouring-well result is dd_pairs numbers plus F7-F11; the same-annotation comparison is xref's pair flag
(TABLES-17).

### 12.4 Items routed from the map audit

#### MAP-15 — FLAG — package `tables`
F3 `dd_gene_vehicle_ref_sign_differs` with its registry threshold `lfc_abs_min` (log2 1.2); the map embeds
`lfc_vs_dmso` as a number and the flag in its flag cell, with no literal threshold (5).

#### MAP-27 — XREF — package `tables`
`cc_share` leaves the tables numbers (legacy units hold NaN, role xref, until explorer-export); xref writes it.

#### MAP-68 — UNCAP — package `tables`
gene_dd holds every row, so N = D per token for the map's lists (2.2).

#### MAP-77 — FLAG — package `tables`
No best without a flag is computed; line_effects `best_*` run over every drug-dose, and the flags at that cell are read
from the (dd, gene) masks for the flag cell (TABLES-56, -64).

#### MAP-104 — LABEL-FREE — package `tables`
`drugdoses.top_*_cols` are key lists, so no label join is needed (2.7).

#### MAP-105 — LABEL-FREE — package `tables`
Per drug-dose gene lists are `top_up_cols` / `top_down_cols` with z and lfc lists, N = `n_genes_up` / `n_genes_down`
and `n_tied_beyond` (k of N); the legacy `top_up` text holds symbols only (6.2).

#### MAP-106 — FLAG — package `tables`
The neighbouring-well result is numbers (dd_pairs: share, cheb_min, orient_at_min, plate_at_min) and flag ids F7-F11;
the annotation comparison is xref's flag.

#### MAP-113 — UNCAP — package `tables`
`sel_z` is written for every (drug-dose, line); F5 is the flag; the map lists drug-doses by sel_z with k of D.

### 12.5 Items routed from the lookups-explorer audit

#### LOOKUPS-EXPLORER-33 — UNCAP — package `tables`
gene_dd holds every pair; the look-up lists read all rows with k of N once converted (lookups, round 7).

#### LOOKUPS-EXPLORER-58 — UNCAP — package `tables`
drug_line_top states N (`n_cells_passing`) and ties; line_effects holds every (token, line) row; the words are the
look-up's to drop (lookups).

#### LOOKUPS-EXPLORER-98 — UNCAP — package `tables`
gene_dd writes the counts and the full line key lists; the explorer check follows them once converted; the legacy
check runs on the legacy units until then (6.2).

#### LOOKUPS-EXPLORER-101 — DELETE — package `tables`
No new tables unit holds 'clean'; the legacy `clean` units end with explorer-export's landing and `tables--final`.

#### LOOKUPS-EXPLORER-105 — FIX — package `xref`
Module columns left the numeric layer (core); the neighbouring-well flag for a module score is computed by xref's
module part from tables' pair masks (F8, F9, F11) and the F4 rule, as a registry flag of xref; the explorer reads it.

#### LOOKUPS-EXPLORER-163 — KEEP — package `tables`
The explorer's statement of the storage cut stays true for the legacy drug_effects file until explorer-export lands;
the cut leaves the numeric output (gene_dd has every pair), so the converted explorer drops the banner.

#### LOOKUPS-EXPLORER-181 — LABEL-FREE — package `tables`
The neighbour flags use numbers only (F7-F11); the MoA comparison is xref's pair flag (TABLES-17).

#### LOOKUPS-EXPLORER-213 — DELETE — package `tables`
`best_clean_*` are not computed; neutral legacy units remain until explorer-export (6.2).

### 12.6 Items routed from the review-data-docs audit

#### REVIEW-DATA-DOCS-76 — FLAG — package `tables`
drug_line_top rows are chosen by value only (no clean rows beyond the top); the dossier reader is deleted (D3).

#### REVIEW-DATA-DOCS-107 — LABEL-FREE — package `tables`
No tier depends on annotations: F7-F11 are numeric; the annotation comparison is xref's flag.

#### REVIEW-DATA-DOCS-155 — OPTION-OFF — package `xref`
tables reads no `drug_classes.json`; the class list, its not_members and their reasons are used only by xref's suite-
list part with `--with-suite-lists`, labelled as a suite list.

#### REVIEW-DATA-DOCS-158 — OPTION-OFF — package `xref`
No translation-inhibitor token on numeric rows; xref's suite-list flag only with `--with-suite-lists`.

#### REVIEW-DATA-DOCS-183 — FIX — package `docs`
docs/DESIGN.md: the cell-cycle reading becomes xref's definition of cc_share with both values (the share and the
pooled lfc); no reading of causes.

#### REVIEW-DATA-DOCS-185 — FIX — package `docs`
docs/DESIGN.md: drug_effects rows text replaced by section 8 "The tables stage" and "Lists of k of N": gene_dd holds
every pair; `lines_up_keys` hold every line.

#### REVIEW-DATA-DOCS-186 — FLAG — package `docs`
docs/DESIGN.md: drug_line_top is the first TOP_CELLS cells by value with N and ties (section 8); no flag adds rows.

#### REVIEW-DATA-DOCS-187 — FIX — package `docs`
docs/DESIGN.md: top_up / top_down text becomes `top_up_cols` k of N (section 8).

#### REVIEW-DATA-DOCS-189 — FIX — package `docs`
docs/DESIGN.md: the vehicle-referenced fold change paragraph of section 8 (vehicle by `common.is_vehicle`; number of
vehicle wells per plate from plates.parquet).

#### REVIEW-DATA-DOCS-253 — FIX — package `explorer-data`
docs/explorer-data.md: `lvd` defined by the section 8 vehicle paragraph.

#### REVIEW-DATA-DOCS-254 — FIX — package `explorer-data`
docs/explorer-data.md: the line lists are full key lists with N (section 8).

#### REVIEW-DATA-DOCS-256 — FIX — package `explorer-app`
docs/explorer.md: 'vs DMSO (rough)' becomes the section 8 definition of lfc_vs_dmso.

#### REVIEW-DATA-DOCS-266 — LABEL-FREE — package `explorer-app`
docs/explorer.md: the tier text becomes the flag ids F7-F11 and their numbers (section 8 "Neighbouring wells"); the
annotation comparison is named as an xref flag.

#### REVIEW-DATA-DOCS-279 — OPTION-OFF — package `docs`
docs/method.md: translation-inhibitor flags are described as an xref suite-list flag written only with
`--with-suite-lists`.

#### REVIEW-DATA-DOCS-282 — FIX — package `docs`
docs/method.md: the cell-cycle paragraph states the regression share and both values only (xref definition).

#### REVIEW-DATA-DOCS-283 — LABEL-FREE — package `docs`
docs/method.md: the neighbour paragraph becomes section 8 "Neighbouring wells"; no label decides a flag.

#### REVIEW-DATA-DOCS-284 — OPTION-OFF — package `docs`
docs/method.md: the class and its not_members appear only as the suite list of `--with-suite-lists` (xref).

#### REVIEW-DATA-DOCS-285 — XREF — package `docs`
docs/method.md: annotations are described as xref tables, not drugs.parquet columns (section 8 last paragraph).

#### REVIEW-DATA-DOCS-286 — FIX — package `docs`
docs/method.md: the DMSO fold paragraph becomes the section 8 vehicle paragraph.

#### REVIEW-DATA-DOCS-351 — XREF — package `docs`
README.md: the tables stage line no longer names annotations (section 8 first and last paragraphs).

#### REVIEW-DATA-DOCS-360 — OPTION-OFF — package `docs`
README.md: the translation-inhibitor text is replaced by the suite-list option text (xref).

#### REVIEW-DATA-DOCS-361 — FIX — package `docs`
README.md: lfc_vs_dmso against the plate's vehicle wells found by the vehicle rule; the count per plate is a column,
not a fixed two (section 8).

### 12.7 Items routed from the tests audit

#### TESTS-32 — FIX — package `tables`
Retired (6.5); replacement `test_tables_rules::planted_best_raiser`: the planted raiser (by keys) is `best_up_dd` by
value; flags are checked in their own columns.

#### TESTS-33 — FIX — package `tables`
Retired; `test_tables_rules::planted_lowered_rank` ranks all rows of the token by z, no clean filter.

#### TESTS-34 — FIX — package `tables`
Retired; `test_tables_rules::row_counts` expects G x L line_effects rows (every token) with `expressed` as a flag.

#### TESTS-35 — TEST — package `tables`
`test_tables_rules::drug_line_top_k_of_n` and `calibration`: k of N per (token, direction), every omitted passing cell
ranked after the kept ones, t >= LINE_Z_FLOOR with the chance bound.

#### TESTS-37 — FIX — package `tables`
Retired; `test_tables_rules::abundance_flag_counts`: counts over every drug-dose; flag tallies per flag id.

#### TESTS-51 — DELETE — package `tables`
Retired with no replacement (a deleted feature); the inert tests show every non-flag unit unchanged (9.2 step 6).

#### TESTS-52 — FIX — package `tables`
Retired; `nb_planted_copy`, `nb_gene_flag`, `nb_top_dose`, `nb_tallies`: flag ids and their record numbers, values
and ranks unchanged under blank flags; no best-clean assertion.

#### TESTS-59 — KEEP — package `tables`
The lfc_vs_dmso block keeps running (the rule holds in gene_dd and the legacy file);
`test_tables_rules::lfc_vs_dmso_rule` repeats it for gene_dd.

#### TESTS-60 — FIX — package `tables`
Counts flag-free; sel_z and n_genes stay statistics; 'selective' is F5 (`selectivity_rule`, `selectivity_planted`).

#### TESTS-61 — TEST — package `tables`
`test_tables_rules::selectivity_planted`: planted lines by key, FAIL below the bound (no WARN).

#### TESTS-63 — FIX — package `tables`
Retired; `test_tables_rules::dose_plate_design` reads the structured columns (dose, plate key, well key).

#### TESTS-89 — XREF — package `tables`
The rewritten `nb_toy` check shows the numeric flags ignore annotations (one annotation for both drugs changes
nothing); the same-annotation flag is tested by xref's tests.

#### TESTS-90 — NUMBERS-ONLY — package `tables`
`nb_toy` renders every template and checks it holds numbers and thresholds only (no prose such as "local problem").

#### TESTS-91 — FIX — package `tables`
`flags_registry_part`: flag ids and templates from the registry, no clean, no 'explains' (the share is xref's number).

#### TESTS-92 — FLAG — package `tables`
`selectivity_rule`: rel_log2 and sel_z for every (drug-dose, line); F5 is the flag id with registry thresholds.

#### TESTS-114 — FIX — package `tables`
Retired; `test_tables_rules::nb_dose_k`: F9 without the lower-dose movement and F10 with it, with dose_k and dose_top_n
in the records; the chance rate from `neighbour_flags.expected_from_far`.

### 12.8 New items

#### TABLES-N01 — FIX — package `tables`
Converting tables removes names that explorer, query, vault, direction, validate, graph, embed and four test files
import at module top. They are served unchanged by `tahoemap/tables_legacy.py` through `tables.__getattr__` and the
`DEPRECATED` dict until round 9 (6.1; C1, C5).

#### TABLES-N02 — FIX — package `tables`
e1e107c set per-line values of lines outside `line_measured` to NaN before counting (a flag changed numbers). The
converted counts use every finite per-line value; the line flags are copied as the flag column `expressed` (2.1).

#### TABLES-N03 — FIX — package `tables`
The pair tables include vehicle wells, same-drug pairs and same-dd well pairs (A4); the flags exclude same-drug pairs
by their rule (`not same_drug` in F7) rather than by dropping rows (2.15, 2.16, 5).

#### TABLES-N04 — FIX — package `tables`
Wells with slot -1 (unknown position) are kept with -1 geometry and counted in `wells_without_slot`; e1e107c dropped
them silently and TABLES-14's suggested error would stop runs with unknown layouts (2.15).

#### TABLES-N05 — FIX — package `tables`
Row groups of the partitioned tables have a fixed size of ROW_GROUP_GENES genes, independent of the compute chunk, so
files and `_parts.json` are identical for chunks:min, chunks:7 and the default (2.1).

#### TABLES-N06 — FIX — package `tables`
Memory maps are opened per chunk and closed after the copy: pages of an open map count in RSS (so `mem_need` would be
wrong) and an open map blocks replace and delete on Windows (3.1, 4).

#### TABLES-N07 — TWIN — package `tables`
`drugdose_signatures_unscaled.gmt` (sets from `call_unscaled`) and `gmt_sets.parquet` with both counts; set names are
`dd{dd:05d}_up` / `_down`, label-free (2.17).

#### TABLES-N08 — KEEP — package `tables`
'position correction uncertain' per (dd, gene) is core's flag `dd_gene_position_donors_lt_min`; tables registers no
copy and lists core's flag in `flag_ids` (5).

#### TABLES-N09 — FIX — package `tables`
The legacy explorer (until round 8) stops unless `tables/drug_effects.parquet` holds exactly the e1e107c rows and
strings (`d_verify` "notable_pairs", `lines_up_down`, `d_flag_tables`). The every-pair table is therefore a new file,
`tables/gene_dd.parquet`; `drug_effects.parquet` stays a legacy file computed by the e1e107c functions of
`tables_legacy` from the new inputs, and the other legacy flag units use the same functions (6.2, 6.3).

#### TABLES-N10 — FIX — package `tables`
The call is read from core's `DD_call` / `DD_call_unscaled` and core's `n_genes_up` counts are copied, not recomputed
from q and lfc (one definition of the rule, contract 5.9) (2.1, 2.7).

#### TABLES-N11 — FLAG — package `tables`
line_effects `expressed` and genes `n_lines_expressing` are flag-role copies of core's two line flags (2.3, 2.6).

#### TABLES-N12 — KEEP — package `tables`
`drug_line_top.parquet` keeps its name (the scope's "drug_line_cells"); its readers (query, vault, explorer) keep
working; the rows follow the value-only rule (2.4).

#### TABLES-N13 — FIX — package `tables`
Phase order A, B0, C, D1, B, D2, E, F: the flags carried by gene-pass rows (flag_ids, legacy flag units) exist before
the gene pass, so no partitioned file is written twice; flags needing gene-pass counts (F5, F6) come after (1.3).

#### TABLES-N14 — NUMBERS-ONLY — package `tables`
Legacy units whose e1e107c content held `BANNED_WORDS` or glued labels (nb_tier 'artifact', nb_alert prose,
top_up "SYM (2.16x)", dose_plates text) are written in neutral form: registry ids, rendered templates, plain label
lists, "" (6.2).
