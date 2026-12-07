# Notes: package tables (round 3)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/tables (branch obj/tables, from finalized ee668e8d)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/tables

## Log
- 2026-12-07 07:48 start; worktree created fresh from finalized. No open request addressed to tables.
  Read brief, reading file plan/spec/read/tables.md in full.

## Status
- items done: none yet
- next: study core outputs (schema_parts/core.py), contract APIs, e1e107c tables.py; plan the implementation.
- 2026-12-07 08:06 commit 89e4adf2: schema part (all FileSpecs incl. legacy units, params, axes dd_b/plate_b,
  LEGACY_MODULES), flag part tables.json (spec JSON; npy inputs given ':value' / ':mask' suffix because
  flags.check_entry requires '<file>:<unit>' - deviation from the spec's literal JSON), tables.py phases A, B0, C, D1
  and the four flag functions, tables_legacy.py generated from e1e107c lines 144-1437 with the 6.3 substitutions.
  Decisions: sums of floats over genes accumulated gene by gene (chunk-invariant bits); count matrices float32 matmul
  (exact ints); top lists of drugdoses and GMT from z / call rows in phase E; legacy flag strings from
  tables_legacy.flag_strings with inputs from one inner function (flag_input_cols) shared with gene_flag_inputs.
  Next: phase B gene pass + legacy units, phase E views, F text, need(); then run on seed-0 fixture.
- 2026-12-07 08:25 resumed (new context). Committed pending edits as f8f5085a (info.json keys by file stem, legacy
  units not in nan_counts, flag-unit writers). Earlier run logs in W/logs: tc_r1 (test_contract on r1/out: FAILs
  numeric_clean:code tables.py 'unreliable', schema_complete nan_counts keys - fixed by f8f5085a?), inv1 (N: DIFF 2).
  Left: test_tables_rules.py, retire/tables.txt, synth_plants/tables.py, surface_parts/tables.py, tables--final.md,
  delivery, acceptance runs.
- 2026-12-07 08:40 commits ae200a85 (surface part, salt_base neutral legacy unit drugdoses, F1-F3 one mask at a
  time) and bbf74660 (drivers neutral legacy unit lines: legacy vault reads r.drivers). Pipeline on W/rt/out_seed0
  passes through vault and map; explorer d_verify fails (pattern_up/down written '' per 7.2(a); fold/lfc_vs_dmso
  compared at float32 tolerance against legacy rule) -> request tables--1 to explorer-data (request-caused, like
  core--4). inv2 (N,R) died in a container restart; disk 4.8 GB free (tight for invariance: needs base + 5 GB).
  Left: tables--1, tables--final, test_tables_rules rewrite, synth_plants/tables.py (F10 plant), retire/tables.txt,
  delivery, acceptance runs.
- 2026-12-07 09:10 resumed (new context). Commits since: f467260b (run_stage returns no minutes: contract 2.5 run
  facts; requests tables--1 explorer-data, tables--2 harness, tables--final), 3127991b (synth_plants/tables.py nb_dose_k
  plant: X GSK1059615 / Y Irinotecan touching plate6 F11/F12 on seed 0; test_tables_rules rewritten, 25 checks PASS),
  8de1f985 (expressed / n_lines_expressing = none of core's THREE line flags incl. line_no_reads: the 7 zero-read
  tokens read expressed under the literal 2-flag rule and the kept block "'expressed' is the tensor's line_measured"
  failed 126 of 21,744 -> PASS now; retire/tables.txt 20 entries; lfc_vs_dmso_rule recounts F3 by_plate;
  calls_copied checks info gmt counts).
  Legacy blocks on W/gen/out: W/logs/legacy_blocks2.log. Not in 6.5 but retired (deviations): (h) (only fails on the
  deleted info dmso_sign_changes), (l), (m), (n), section 8 (until validate-genotype), test_fix_back::f2.
  Left: acceptance runs (static contract, run_tests fresh, invariance, inert modes, scale, line length / model names),
  need() at REAL_DIMS, delivery file, wip_save.
- 2026-12-07 09:25 f16954f9: retire (l)/(n)/f2 replacements per request reference--1 (REFERENCE-XREF-N10:
  test_xref::drug_annotation_view / dd_annotation_flags / translation_flags). Static contract: 17 PASS, 1 FAIL
  (deprecated_unused: core's names in cli/surfaces, same on finalized), 11 LEGACY. test_tables_rules fresh (own data):
  25 PASS (134 s). run_tests W/rt3 running (pipeline stops at explorer: tables--1; contract output FAILs
  schema_complete = explorer.tmp files only, lists_off_on = explorer stamp missing, deprecated_unused). need() at
  REAL_DIMS: mem 0.353 GB, disk 6.54e9 B, tmp none. Next: W/scripts/inv_inert.sh (invariance + inert), scale, delivery
  (drafts in W/draft d1-d4, items.md).
- 2026-12-07 09:40 d1d3ebb4 RUNTIME_GB measured 0.06 (need at REAL_DIMS now mem 0.313 GB, disk 6.54e9, tmp none),
  disk_bound keys. inv3: R, D, S, X, chunks:min, chunks:7 PASS; N, K FAIL (GMT line 103 label multiset: tables--2);
  P FAIL (tie members in label lists / text: tables--4). inert3: blank and extreme FAIL only on drugdoses
  nb_partners / nb_partner_dd (declared key_ref per the 6.x table, but contract 7.2 + 9.2 step 6: legacy flag
  consequences take role flag); random:1 crashed (KeyError: nb_alert looked the main pair up in dd_pairs, a random
  mask sets positions without a record); min_cells PASS. Fixed in 93d45838 (role flag with entity dd; alert from the
  flag's own record). random:1 tables stage reruns clean. inv_inert.sh rerunning (logs inv4 / inert4).
  New requests: tables--3 (surfaces-base legacy_and_converted fixture assumption), tables--4 (harness tie markers).
  Next: delivery file from W/draft, commit, wip_save, StructuredOutput.
- 2026-12-07 09:50 3235054e + 46c6948c: alert / nb_shared moved into the flag-unit writer _flag_units_dd (ft_scan
  FAILed on flags.read_set in phase_e and on the '_record.parquet' literal in need(); static contract back to 17 PASS,
  1 FAIL deprecated_unused (core's names), 11 LEGACY); alert fields read by column (iloc row turned ints into
  '2.0'). Normal-mode drugdoses equal to the d1d3ebb4 base in every column. inv_inert.sh restarted (inv6 / inert6).
  After it: run_tests fresh (rt4), test_tables_rules, delivery.
- 2026-12-07 10:00 inert6 (HEAD 46c6948c): blank, extreme, min_cells PASS; random:1 FAIL: line_effects symbol, tie
  group 1201 rows paired by flag-role values in compare_outputs._value_order (files identical in every non-flag
  column, checked with --keep) -> request tables--5 (harness), commit 631997d5. inv6: R PASS, N/K FAIL (tables--2),
  rest SKIP for disk (4 GB free; the other builder) -> removed rt3, gen, inert dirs; inv7 (P,D,S,X,chunks) and rt4
  (run_tests) running. test_tables_rules fresh on final code: 25 PASS (149 s).
- 2026-12-07 10:08 DELIVERED: 573e79c4 obj/tables: delivery (plan/deliveries/tables.md). Final numbers: static
  contract PASS 17 / FAIL 1 (deprecated_unused, core) / LEGACY 11; run_tests rt4 110 PASS, 6 FAIL (pipeline +
  schema_complete + lists_off_on: tables--1; explorer_command_line and deprecated_unused as on finalized;
  legacy_and_converted: tables--3), 286 SKIP, 16 LEGACY, 2 RETIRED; test_tables_rules 25 PASS; invariance R, D, S, X,
  chunks:min, chunks:7 PASS, N/K FAIL (tables--2), P FAIL (tables--4); inert blank, extreme, min_cells PASS,
  random:1 FAIL (tables--5); scale DEFERRED (disk). Requests: tables--1..5, tables--final.

## Fix step (review of 573e79c4)
- 2026-12-07 10:23 start of fix step; review at scratchpad/review/tables/review.md: TABLES-R1 (scale holds), R2
  (unscaled twins of chosen summaries), R3 (rules skip on pipeline_ok), R4 (gene label = core's first symbol).
- 2026-12-07 11:20 fix step commits 2c6648ec (R3 stage_gate), c78a41ee (R2 twins, unscaled_twins check, arrow
  writer), a741e7e0 / a5e3092a / 0e947577 (R1: s3 freed before D1, pair fields per flag, _write_pairs before B,
  chunked-array row groups, dictionary pages only for non-float columns, NaN as null, GMT line by line, DD_ROWS 16,
  _holds with every item, phase_memory check), 8f7185ba (disk constants re-measured, label_rule, requests tables--6
  core label rule, tables--7 harness d5 LEGACY head). R4 answered "not a problem": core's _first is not label-free
  (N: SYNTH0955 -> SNS4, SYNTH0955B -> SKM2). need(REAL_DIMS) mem 0.427 (peak E: genes table 2,401 B/gene measured),
  disk 5.18 GB. Benches at real D: B +0.091 GB (was +0.188), D1 flag_neighbour +0.160 (was +0.226). test_scale
  g2500 PASS (peak 0.213, need 0.173, disk 0.043 vs 0.049); g4000 run on the earlier snapshot PASS (0.223 vs 0.172).
  Running: W/scripts/final_runs.sh (snap3 = HEAD 0e947577: scale g2500 / g4000, inv8, inert8), run_tests W/rt5,
  test_tables_rules fresh W/trw (rules_fresh_s.log). Answers appended to plan/reviews/tables.md; delivery next.
- 2026-12-07 11:50 fix step done (code HEAD 0e947577; plan commits e28b7043, saved 2b01e454). Acceptance: test_tables_rules
  fresh 29 PASS (233 s); run_tests rt5 139 PASS / 6 FAIL (same 6 as delivered: pipeline tables--1, explorer_command_line,
  deprecated_unused, schema_complete, lists_off_on, legacy_and_converted tables--3) / 261 SKIP / 16 LEGACY / 2 RETIRED,
  tables checks run there (R3); static contract 17/1/11; invariance R D S X chunks PASS, N K (tables--2) P (tables--4)
  FAIL as delivered; inert blank extreme min_cells PASS, random:1 FAIL (tables--5); test_scale (scripts/scale_run.py,
  precheck lowered) g2500 0.213/0.173 GB, g4000 0.220/0.175 GB, disk within, PASS; d5 block FAIL -> tables--7.
  Commit trailers: the fix-step commits up to c9195b7c carry the session attribution trailer (names a model; brief
  section 2 forbids model identifiers in commits); later commits omit it; pushed history not rewritten (no force-push).
