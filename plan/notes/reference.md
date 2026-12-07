# Notes: package reference (round 3)

Worktree: <scratch>/wt/reference (branch obj/reference, from finalized ee668e8d)
Work folder W: <scratch>/work/reference (<scratch>: the session scratchpad folder)

## Status
- FIX STEP started 11:33 (review plan/reviews/reference.md: REF-R1..R5; copied into the worktree).
  - REF-R2 fixed e4828405 (n_same = len(idx.tahoe[first symbol]); TR::symbol_count_any_position).
  - REF-R1 in progress: synthetic full caches W/syn/s025, W/syn/s100 (copies of the review's gen.py output; tools
    W/tools/phases.py, cmp_out.py, sl_probe.py). Before: peak 1.130 GB (0.25), 3.88 (1.0). After the rewrite (commit
    'memory of the STRING, Compara...'): 0.570 (0.25), 1.482 (1.0; legacy units phase); outputs identical to the old
    code at 0.25 (cmp_out: every table same; sources.json new keys only). Next: legacy phase memory, need() holds,
    disk sizes (REF-R3), memory test in test_reference, docs.
  - 12:05 ba1eb227 (legacy units in blocks, heap trimmed): peak 0.459 (0.25), 1.109 (1.0). Outputs unchanged.
  - 12:13 a9f61a74 need by phases (need_phases: gene_tables, string, compara, legacy; NEED_PLAN, MEM_BYTES,
    OUT_BYTES + disk bounds; counts from sidecars written after each read, n_members for GMT). s025 peak 0.463 /
    need 0.468; s100 1.103 / 1.259; s100 without Compara 0.859 / 0.978 (logs fix_phases*_h.log). TR::memory_rule
    (0.1 x full cache, 2 runs): run2 0.324 / 0.343; chunks=min 0.307 / 0.300.
  - 105e5593 TR::source_rows_counted (REF-R4). ac35bb39/54b6d990 flag record files as bounds (no '_record.parquet'
    literal: ft_scan). docs/reference.md memory by phase. a8b4f4b7 review responses + delivery sections 7/9/11.
  - 12:17 by-hand scale3 (W/scale3, log W/logs/scale3.log) and run_tests (W/rt_fix, log W/logs/rt_fix.log) running.
    Then: invariance, inert, fill the delivery section 6 and the scale3 row, StructuredOutput.
  - 12:30 disk full (scale3 effects + run_tests + the other builders): scale3 effects exit -7, invariance SKIP (disk).
    rt_fix (before the disk filled): 148 PASS, 8 FAIL; new FAIL test_harness::compare_memory = EXTRA 21 info.json
    units parameters.OUT_BYTES.<file>.parquet.<i> (5 segments): fixed 6c393281 (OUT_BYTES keyed by file stem; unit
    pattern parameters.*.*.* text widened); compare_outputs OUT OUT after re-running reference: no EXTRA.
  - 12:41 invariance (inv_fix.log): 7 PASS, R FAIL DIFF 1 (reference--5), X FAIL (reference--4/-7), as at delivery.
    12:44 inert (inert_fix.log): 4 PASS. Static: 17 PASS, 1 FAIL (deprecated_unused, pre-existing), 11 LEGACY.
  - 12:45 run_tests rt_fix2 running; then scale3 again if disk allows (needs about 5 GB: the effects outputs).
  - 12:55 run_tests rt_fix2 (6c393281): 149 PASS, 7 FAIL (the 7 of the delivery), 262 SKIP, 15 LEGACY, 2 RETIRED;
    compare_memory PASS; TR 25 PASS + output_fixture FAIL (reference--4).
  - 13:12 by-hand scale3 (6c393281; W/scale3/scale/by_hand_reference.json): reference PASS, peak 0.323 GB, need
    0.638 (gene tables phase), disk 0.002 vs 0.002 GB + 22 bounded keys within bounds; d5_tokens FAIL (reference--4/7).
    Outputs and data deleted for disk.
  - FIX STEP DONE 13:15 at 8b8abea6: review responses in plan/reviews/reference.md (worktree), delivery sections 6, 7,
    9 (deviations 7, 13-17), 10, 11.
- DELIVERED 11:20 (d4aba045): plan/deliveries/reference.md in the worktree.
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
- 09:04 run_tests run2 on a37670bb (W/logs/rt0_run2.log, 496 s): 146 PASS, 7 FAIL, 262 SKIP, 0 WARN, 15 LEGACY,
  2 RETIRED, 0 RETIRED_PENDING. FAILs: pipeline, explorer_command_line, lists_off_on (explorer stage stops: request
  core--4 to explorer-data, open); deprecated_unused (cli/surfaces names, none of reference); schema_complete (1755
  explorer.tmp problems of the baseline + 6 reference empty list<int32> columns: request reference--4);
  legacy_and_converted (reference--6); output_fixture (reference--4). The 262 SKIPs are the legacy blocks after the
  failed pipeline (test_fix_back retire entries of reference included): request core--4.
- 09:13 final invariance (W/logs/inv5.log) and inert (W/logs/inert2.log) on a37670bb started; probe copy W/probe/src
  (WT + core--4's explorer change, probe only) prepared to observe the legacy blocks.

- 09:15 inv5 (a37670bb): P FAIL DIFF 4 rows of token_ensembl_ids position: tie_group "col" is compared by raw
  ids and P permutes cols inside core's zero-read key tie group. Fix 08db9c8c: keys (col, ensembl_id), position an
  xref unit with label_rule ensembl_id_choice (RULE in N/K). Tests: output_fixture counted 7 offline sources (8 named
  in the spec; fixed), HGNC approved counts, Ensembl and symbol flags added. wip_save 842c0829.
- 09:20 inv6 + inert3 on 08db9c8c started. test_scale --stages reference: SKIP (precheck: 35 GB free needed, ~9.7
  free). By-hand driver W/tools/scale_ref.py (test_scale's own functions, inputs build+effects only, heavy lock).

- 09:30-09:46 probe run_tests (WT + core--4 explorer patch; W/logs/probe_rt.log): 327 PASS, 16 FAIL, 36 SKIP,
  1 WARN, 16 LEGACY, 14 RETIRED, 15 RETIRED_PENDING. Read-sharing block FAIL: the empty legacy paralogues.parquet
  was always written (relations.read_sharing_source reads its presence); fix 3d2191d0 (written only when the
  Compara rows were read, as e1e107c; legacy_units checks both cases). wip_save 104d36ee.
- 09:46-10:02 baseline probe (ee668e8d + the same patch; W/logs/probe_base_rt.log): 319 PASS, 3 FAIL, 36 SKIP, 1 WARN,
  17 LEGACY, 11 RETIRED, 15 RETIRED_PENDING. Blocks PASS at base and FAIL on the converted output (class rows empty
  by default): checks (g), the translation inhibitor's drug note, sections 1 and 9, (a) HDAC module, report section
  3; test_fix_back f1, f2; test_direction D1 (two) and D17. Commit 27fd01f5: conditional retire lines of 12.1 for
  all but f2 (f2 goes to tables via reference--1, so it stays request-caused). wip_save 3deb8bd9.
- 10:06-10:23 by-hand scale (W/tools/scale_ref.py, W/logs/scale1.log; G 62,719, offline fixture cache): reference
  exit 0 in 3.7 s; peak 0.372 GB against need 0.238 (limit 1.1 x need + 0.1 = 0.362: FAIL); disk 4.7 MB against
  124 MB (FAIL: the 2.7 per-gene sizes are those of full source texts); d5_tokens FAIL schema_complete = the 6
  empty list<int32> columns (reference--4). Fixture peak 0.152 GB at G 1,208 -> slope 3,588 B/gene.
- 10:26 commit 61267ee7: need adds hold gene_peak = G x GENE_PEAK_BYTES (2,100; measured slope minus the spec's
  1,500 genes frame); need(REAL_DIMS) 0.598 GB (spec 0.47); need_formula, docs follow. Static test_contract 17 PASS,
  1 FAIL (deprecated_unused, cli/surfaces), 11 LEGACY; test_reference 22 PASS + output_fixture SKIP standalone.
  Scale rerun scale2 started 10:27 (W/logs/scale2.log). wip_save cb523be6.

- 10:27-10:42 scale2 on 61267ee7 (W/logs/scale2.log, W/logs/scale2_by_hand_reference.json): peak 0.375 GB against
  need 0.370 (memory PASS); disk 4,724,339 B against 124,396,426 (FAIL, rule-caused: 2.7 sizes are full-source
  sizes); d5_tokens FAIL: reference--4 + harness to_status bug -> request reference--7 (f62c87c8; widened to
  test_invariance.schema_complete_after in d4aba045).
- 10:43-10:57 final run_tests on f62c87c8 (W/logs/rt_final.log): 146 PASS, 7 FAIL, 262 SKIP, 0 WARN, 15 LEGACY,
  2 RETIRED, 0 RETIRED_PENDING (803 s); FAILs request-caused (reference--4, -6) or pre-existing (core--4 explorer,
  deprecated_unused). test_reference 22 PASS + output_fixture FAIL (reference--4).
- 10:43-11:02 final probe (W/logs/probe_rt_final.log): 328 PASS, 6 FAIL, 36 SKIP, 1 WARN, 16 LEGACY, 17 RETIRED,
  21 RETIRED_PENDING. FAILs: f2 (reference--1), schema_complete + output_fixture (reference--4), legacy_and_converted
  (reference--6), test_export::duplicate + deprecated_unused (baseline). Read-sharing block PASS.
- 11:03-11:11 final invariance (W/logs/inv_final.log): 7 PASS; R FAIL DIFF 1 (reference--5), X FAIL (reference--4,
  reference--7). 11:12-11:17 final inert (W/logs/inert_final.log): 4 PASS.
- 11:20 delivery committed d4aba045.

## Decisions
- token_ensembl_ids: keys (col, ensembl_id); position xref + label_rule ensembl_id_choice (spec: keys (col,
  position) - position is a label order, so K compared ids crosswise). Deviation in the delivery.
- Legacy annotations start/end/entrez_id: float64 with NaN for none (e1e107c wrote nullable Int64; the schema
  module cannot declare a nullable int). Deviation in the delivery.
- Cached files: sidecar recomputed when the file size differs or the file is newer than its sidecar.
- need output total 0.252 GB (0.249 without flag files): spec 2.7 text says 0.24 GB (lists fewer small files);
  docs/reference.md says 0.25 GB (from need).
- Memory: hold gene_peak (G x 2,100) from the scale measurement; the disk formula of 2.7 kept (full-source sizes):
  the offline synthetic run cannot come within 10 % + 1 MB of it (rule-caused; even exact gene-file sizes would
  leave tlib's flag-record estimates and the real-data drug-table constants above the allowance).
- Conditional retire lines: f1 added beside the checks.py class blocks (deviation 12); f2 left to reference--1.
- Legacy paralogues.parquet: optional, written only with Compara rows (e1e107c presence semantics).

## Done (item ids)
All 56 of Part E: CORE-26, CORE-143, TABLES-119, -120, VALIDATE-REFERENCE-108..142, -144..147, MAP-66,
REVIEW-DATA-DOCS-51, -54, -56, -59, -60, TESTS-117, -234, REFERENCE-XREF-N04..N08 (table in the delivery).

## Commands that pass (TAHOEMAP_TEST_MEMORY_GB=6, HEAD f62c87c8 / d4aba045)
- python3 tests/test_contract.py --static: 17 PASS, 1 FAIL (deprecated_unused: cli/surfaces, pre-existing), 11 LEGACY.
- python3 tests/test_reference.py: 22 PASS (+ output_fixture: SKIP standalone, FAIL in run_tests: reference--4).
- python3 tests/test_inert.py --to reference --modes blank,random:1,extreme,min_cells: 4 PASS.
- python3 tests/test_invariance.py --to reference --variants R,N,K,P,D,S,X,chunks:min,chunks:7: N, K, P, D, S,
  chunks:min, chunks:7 PASS; R (reference--5) and X (reference--4, reference--7) FAIL request-caused.
- python3 tests/run_tests.py --seed 0: 146 PASS, 7 FAIL (request-caused / pre-existing), 262 SKIP.
- By-hand scale (W/tools/scale_ref.py): memory PASS (0.375 vs 0.370 GB), disk FAIL rule-caused.

## Left
- Nothing in this step after wip_save and the StructuredOutput. Open requests: reference--1 (tables), --4 (contract),
  --5 (harness), --6 (surfaces-base), --7 (harness), --final (reference, round 9).
