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
- 08:40-08:55: tests/test_reference.py (23 checks: 22 PASS, output_fixture SKIP until the fixture run is converted),
  tests/retire/reference.txt (4 lines of 12.1), docs/reference.md; requests reference--1 (tables retire),
  reference--4 (contract: empty list columns read as string), reference--5 (harness: xref-sourced flag units
  XREF_LABEL in R/X), reference--final. reference--2 not filed: test_scale already passes --offline
  --reference-cache (H.BASE_OPTIONS) and tests/fixtures/reference_cache/README.md already states the cut.
- token_ensembl_ids: tie_group="col" (ids of one token = one tie group; position relaxed); K now PASS.
- invariance (inv3/inv4): N PASS (RULE 14), K PASS (RULE 14), P, D (OPTION 10), S, chunks:min, chunks:7 PASS;
  R FAIL DIFF 1 (drug_chembl_parents_ge_record n_chembl_candidates; request reference--5); X FAIL schema_complete
  9 empty list<int32> columns (request reference--4).
- rt0/harness deleted (1.5 GB) for disk (invariance needs base + 5 GB free).
- 08:58 test_inert --to reference: 4 of 4 PASS (blank changed 62, random:1 113, extreme 74, min_cells 9; DIFF 0);
  reference flag files and flag_ids columns among the changed units in blank, random:1, extreme.
- 09:03 run_tests run1 (W/logs/rt0_run1.log): 143 PASS, 11 FAIL, 262 SKIP, 14 LEGACY, 2 RETIRED. New FAILs fixed in
  a37670bb: ft_scan (flags.read_mask outside the flag-unit writer), identifiers:output ('drug_mechanisms',
  'chembl mechanisms' now SOURCE_IDENTIFIERS), source_text_not_copied (DRUG_META_NOT_READ derived from
  xref_registry.XREF_SOURCE_COLUMNS: the column named once), test_reference::hgnc_steps (stale import in the run).
  Request-caused: test_surfaces_rules::legacy_and_converted (reference--6, surfaces-base), test_reference::
  output_fixture (reference--4). Pre-existing (baseline): pipeline (explorer), explorer_command_line,
  deprecated_unused, schema_complete (explorer.tmp), lists_off_on.
- 09:04 run_tests run2 started (W/logs/rt0_run2.log).

## Decisions
- Legacy annotations start/end/entrez_id: float64 with NaN for none (e1e107c wrote nullable Int64; the schema
  module cannot declare a nullable int). Deviation in the delivery.
- token_ensembl_ids: key col; position has role order (ids of one token compared as a set).
- Cached files: sidecar recomputed when the file size differs or the file is newer than its sidecar.
- need output total 0.252 GB (0.249 without flag files): spec 2.7 text says 0.24 GB (lists fewer small files);
  docs/reference.md says 0.25 GB (from need).

## Done (item ids)

## Commands that pass (TAHOEMAP_TEST_MEMORY_GB=6)

## Left
- run_tests run2 result; test_scale; final invariance R..chunks on the final code; delivery file.
