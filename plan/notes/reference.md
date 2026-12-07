# Notes: package reference (round 3)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/reference (branch obj/reference, from finalized ee668e8d)
Work folder W: /tmp/claude-0/s/755430931814/scratchpad/work/reference

## Status
- 2026-12-07 07:48 started; worktree created from finalized ee668e8d; spec read (brief, read/reference.md).
- No open requests addressed to reference (plan/requests: none with OWNER PACKAGE: reference).
- 08:10 baseline run_tests --seed 0 on the unchanged tree (W/rt0, log W/logs/rt0_baseline.log):
  125 PASS, 5 FAIL, 262 SKIP, 15 LEGACY, 2 RETIRED. Baseline FAILs (not reference): run_tests::pipeline (legacy
  explorer stage: column docs missing for core's new columns), test_export::explorer_command_line,
  test_contract::deprecated_unused (cli uses), schema_complete (explorer.tmp), lists_off_on (explorer stamp).
- 08:21 commit 3e648681: first full draft of reference.py, schema part, flag part.
- 08:24 resumed (new context). Smoke run W/smoke (log W/logs/smoke1.log) failed: legacy annotations.parquet dtypes
  (start/end/entrez_id float64 vs int64).
- 08:30 commit 66ba2018: legacy annotations start/end/entrez_id declared float64 (schema has no nullable int);
  text identifiers backticked; docs/flags/reference.md generated. Smoke run passes (genes 1208, drugs 95).
- 08:34 commit 55a41c11: invariance fixes (sidecar staleness by size/mtime, token ensembl ids order role, name-key
  columns label-mapped (label_field drug), legacy drug files row_rule R_CHEMBL, legacy annotations key col,
  nested parameters records). surface_parts/reference.py (X1) added.
- inv1 (before 55a41c11): all 9 variants FAIL; rerun pending.

## Decisions
- Legacy annotations start/end/entrez_id: float64 with NaN for none (e1e107c wrote nullable Int64; the schema
  module cannot declare a nullable int). Deviation in the delivery.
- token_ensembl_ids: key col; position has role order (ids of one token compared as a set).
- Cached files: sidecar recomputed when the file size differs or the file is newer than its sidecar.

## Done (item ids)

## Commands that pass (TAHOEMAP_TEST_MEMORY_GB=6)

## Left
- debug the draft on the fixture run; tests/test_reference.py, tests/retire/reference.txt, docs/reference.md,
  docs/flags/reference.md, surface_parts/reference.py, requests reference--1, reference--2, reference--final;
  acceptance runs; delivery.
