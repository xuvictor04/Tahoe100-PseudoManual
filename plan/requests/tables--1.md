FROM: tables
TARGET FILE: tahoemap/explorer.py (`Builder.d_verify`, `lfc_vs_dmso`)
OWNER PACKAGE: explorer-data
STATUS: applied in obj/explorer-data
ROUND: 3
ITEM: contract 7.2 (legacy readers keep working until they land) and 7.2 exception (a) (a unit that would break
  A1/A2/A5 is written with the neutral value); 20-tables 2.2 (gene_dd `fold` = 2 ** lfc, `lfc_vs_dmso` = lfc + the
  mean plate offset over the used wells), 6.2 (legacy `tables/drug_effects.parquet`: values bit-identical to gene_dd),
  6.4 (the e1e107c drug patterns are not written: `pattern_up` / `pattern_down` hold "")
CHANGE: With the converted tables stage, `python3 tests/run_tests.py --seed 0` stops at the explorer stage: "explorer:
  tables/drug_effects.parquet is not reproduced exactly by the explorer's arrays (rows differing per column: fold
  817, lfc_vs_dmso 181, pattern_up 3,647, pattern_down 3,647); the explorer is not written". Every stage before it
  (tables, vault, map) passes. Three differences, none of them a tables error:
  (1) `fold`: tables computes `np.exp2(lfc.astype(np.float64)).astype(np.float32)` (the float64 rule of 20-tables
  2.2, the same in gene_dd and drug_effects); d_verify compares with `(2.0 ** self.LFC[d, c]).astype(np.float32)`
  computed in float32, which differs in the last bit for 817 of 3,647 rows. Change: compute the reference as
  `np.exp2(self.LFC[d, c].astype(np.float64)).astype(np.float32)`.
  (2) `lfc_vs_dmso`: tables computes `(lfc.astype(np.float64) + off).astype(np.float32)` with `off` the float64 mean
  over the drug-dose's used wells (core drugdoses `used_w`) of `plate_offset[plate(w), col]`; `explorer.lfc_vs_dmso`
  adds the float32 offset of `tables_legacy._dmso_offset` in float32 (181 rows differ in the last bit). Change: in
  `lfc_vs_dmso(S)`, add in float64 (`np.asarray(lfc[:, :S.gK], np.float64) + off.astype(np.float64)`) and round
  once to float32; or read the column from `tables/gene_dd.parquet` (one row per (col, dd), `common.read_rows`).
  (3) `pattern_up`, `pattern_down`: the e1e107c dose-pattern words are interpretation words (A5) and are written ""
  in every row (20-tables 6.4, contract 7.2 exception (a)). Change: leave the two columns out of d_verify's
  comparison (or compare them with "" when every row of the file holds ""); the explorer's own `PAT` arrays are the
  explorer's business until explorer-export lands.
TEST: `python3 tests/run_tests.py --seed 0` with the converted tables stage: the explorer stage finishes; the d_verify
  record `checks["drug_effects"]["different"]` holds 0 for every compared column.
ANSWER: applied in obj/explorer-data by the conversion of the stage: d_verify and the explorer's own
  lfc_vs_dmso / PAT arrays are deleted with the e1e107c explorer. The converted stage writes the stored rows of
  tables/gene_dd.parquet (fold, lfc_vs_dmso and every column as tables computed them) into the gdd parts and checks
  every part against its source (step G row counts; self-check of every 97th data file bit for bit;
  test_explorer_rules::rows_complete compares every decoded part with its source table or array). The legacy
  tables/drug_effects.parquet is not read (12.2: explorer-data stops reading the legacy units in round 8). TEST: the
  explorer stage finishes on the converted tables output; rows_complete PASS (numbers in the delivery).
