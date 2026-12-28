# amend-r6 notes (amendment step after round 6)

Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r6, branch obj/amend-r6 from finalized 9902acf9.
Logs: /tmp/claude-0/s/755430931814/scratchpad/amend-r6-logs (not committed).
Restore: git fetch plan/wip/amend-r6.bundle obj/amend-r6:obj/amend-r6

Open requests with landed owners: validate-genotype--2 (harness), validate-genotype--3 (docs), validate-genotype--5
(harness), validate-genotype--6 (surfaces-base), validate-genotype--7 (comparisons), vault--1 (harness), vault--2
(contract), vault--3 (comparisons), vault--4, -5, -6, -7 (surfaces-base).
Standing finals (contract, core, harness, reference, space, surfaces-base, tables, xref, validate-genotype, vault):
deferred to round 9. Not landed owners: comparisons--5, -6, validate-genotype--8, -9 (plan), core--4, tables--1
(explorer-data), docs--1 (map).

## Progress
- 19:05 worktree created.
- 19:20 vault--4 applied (abca8fa4, PASS). vault--5 + validate-genotype--6 code committed (tests pending on the dev
  fixture: run_tests --only zz in amend-r6-work/dev, log dev_rt.log).
- 19:35 vault--6 (surfaces._pair_flag_column; space part p6/g8) and vault--7 (surfaces.with_twins; tables part and
  legacy readers) committed; checks pair_flags, twins_all_kinds added to test_surfaces_rules (to run on dev OUT).
- 19:16 validate-genotype--7 (9be71b8a; test_groups_rows PASS with ctx), vault--2 (numeric_clean xref_cut; static
  numeric_clean:xref_marks PASS) committed. Dev OUT vault stage crashed (code edited mid-run): rerun vault later.
- 19:24 vault--3 WIP committed (comparisons_view dossier_sections, Flags lines, twins); verifying against the old
  module (scratch tools amend-r6-tools/cv_compare.py; tahoemap/_cv_old_tmp.py in the worktree is a scratch copy, never commit).
- 19:28 vault--3: block text equals the old module's (row_text of the old module): 1222 genes, 283 dd, 18 lines,
  0 differ; blocks 26.2 s vs old 157.3 s. Checks view_blocks, view_flags_twins added (running).
- 19:33 vault--3 checks PASS (view_rows, view_blocks 1222 genes, view_flags_twins); vault--1 applied (controls 38-41,
  152 controls 0 wrong; 7 wrong with the old compare_outputs). Dev OUT was rebuilt by test_comparisons (to comparisons);
  next: run reference..vault on it, then validate-genotype--2, --3, --5.
- 19:35 validate-genotype--2 applied (cb323da8): blocks.tsv 176 -> 159; retire entries 66, 0 problems. Dev rerun
  reference..vault in progress (rerun_dev.log).
- 19:36 validate-genotype--5 (edc02598), --3 (quick-start example; the other texts already in place) committed.
  All 12 requests have code; remaining: answers in plan/requests, docs regenerate, checks (static, run_tests,
  invariance/inert to vault), amendments section, land.
- 19:39 checks started on 2b789b4e (code final unless a check fails): inv1.log (test_invariance --to vault R,N,K,P,
  --workdir amend-r6-work/inv --keep), inert1.log (test_inert --to vault, amend-r6-work/inert --keep), rt1.log
  (run_tests --seed 0, default work dir /tmp/tahoemap_test_447b9a90). After the inv base: inv2 with --reuse-base
  D,S,X,chunks:min,chunks:7,K:options. static: 31 checks (numeric_clean:xref_marks new) PASS 21 FAIL 1 (deprecated
  10, the standing finals) LEGACY 9 after fixes. If the container restarts: rerun these.
- 19:45 dev fixture (code 2b789b4e, vault rerun 3.2 min): test_vault 28 PASS (twins_surfaces PASS: 3814 tables, 9369
  values; row_flags 152584 rows). genotype tests 2.969 min / 284 units x 460 = 4.8 min PASS (loaded machine); ctx
  bench: one load 0.009 s, 72 per run. inv2.log started 19:41 (D,S,X,chunks:min,chunks:7,K:options, workdir
  amend-r6-work/inv2, own base: HEAD changed by the answers commit). Section draft: amend-r6-logs/amend_section_head.md.
- 20:04 dev checks: numeric_clean on the dev OUT LEGACY only (2102 files; vault--2 FAIL gone); test_surfaces_rules 6 PASS
  (pair_flags, twins_all_kinds, review_remainder_imports, ...); test_validate_rules dossier_sections PASS (X10L). The 4
  base pipelines of inv1/inv2/inert1/rt1 run in parallel (load ~15): bases at vault ~20:04.
- 20:28 first inert blank FAILed: DIFF 1310 vault notes, all the 'all N' count of the C section (N counted the new
  Flags lines). Fixed (2f6dcc55: surfaces.comparisons_lines_count, used by surfaces._c and vault._comparisons). All
  runs killed and restarted at 20:28 on 2f6dcc55: inv1 (R,P,N,K; work inv), inv2 (K:options,D,S,X,chunks:min,
  chunks:7; work inv2), inert1 (work inert), rt1 (run_tests). Old logs in amend-r6-logs/old.
- 21:07 runs in progress (bases done ~20:53; first variants running). run_tests: pipeline, explorer_command_line FAIL (known).
- 21:21 inert blank PASS on 2f6dcc55 (SAME 4524, DIFF 0); invariance R FAIL DIFF 134: an xref section (X4 lists of
  the module) with 1 row in the base and 0 in R left '||' lines and its 'all N' line outside the cut. Fixed
  (40a0f0c5): vault.xref_lines marks the count line 'Cross-reference: ', compare_outputs._md_columns removes a table
  whose every column is cut; control 42. All runs killed and restarted 21:21 on 40a0f0c5: inv1 (P,R,N,K; work inv),
  inert1, rt1; inv2 to start with --reuse-base in work inv (K:options,D,X,S,chunks:min,chunks:7) once the inv base
  exists (do not commit in the worktree until then). Old logs amend-r6-logs/old2.
- 22:04 on 40a0f0c5: inert blank PASS (SAME 4524, DIFF 0, EXCLUDED_FLAG 520 changed 257); invariance P PASS (SAME 4987,
  DIFF 0, EXCLUDED_LABEL 13).
- 22:25 inert random:1 PASS (SAME 4493, changed 358); invariance K:options PASS (SAME 4836, RULE 1807, DIFF 0; manifest
  run_id SAME; 18 line notes SAME). run_tests FAILs so far: pipeline, explorer_command_line, deprecated_unused (10,
  pre-existing), schema_complete (explorer.tmp), lists_off_on x2 (known).
- 22:45 invariance R PASS (SAME 4710, XREF_LABEL 1663, DIFF 0), D PASS (OPTION 37), N PASS (RULE 1561); inert extreme
  PASS (changed 276). Remaining: K, X, S, chunks:min, chunks:7; inert min_cells and the :options modes; run_tests.
- 22:50 run_tests showed test_harness::warn_list FAIL (NON_REQUIRED_WARN named the deleted RIBI block): emptied
  (8975d50c), status_mapping uses a toy entry; both PASS standalone.
- 23:09 inv1 done: P, R, N, K PASS; X PASS (schema_complete 0 problems, 2126 files). Main checkout: squash of
  obj/amend-r6 (8975d50c) staged on finalized 06b13c7f (59 files); py_compile 97 files 0 errors; main run_tests
  started (main_rt.log, work /tmp/tahoemap_test_86dd6940). Worktree runs left: S, chunks:min, chunks:7, inert
  min_cells and :options modes, rt1 tail.
- 23:48 worktree: S PASS (SAME 5000), inert min_cells PASS. Main (staged squash): static 31 checks PASS 21 FAIL 1
  (deprecated 10) LEGACY 9; test_docs --regenerate 0 changed; added lines 1565: 0 long, 0 model names; main_rt
  (pipeline + explorer_command_line known FAILs so far); main_inv1 (R,N,K,P,K:options; work amend-r6-work/main_inv),
  main_inv2 (--reuse-base, D,X,S,chunks:min,chunks:7; base reused), main_inert (work main_inert).
- 23:52 worktree run_tests (40a0f0c5 tests; warn_list fixed after): 355 PASS, 9 FAIL, 194 SKIP, 0 WARN, 13 LEGACY, 3 RETIRED;
  FAILs: pipeline, explorer_command_line, deprecated_unused (10), schema_complete (explorer.tmp), lists_off_on x2,
  legacy_without_direction, planted_genotype (known) + warn_list (fixed 8975d50c). Per file: comparisons 35/1,
  contract 27 P 4 F 13 L 1 S, harness 18/1/2, surfaces_rules 18, vault 28, validate_rules 36, xref_genotype 17/1,
  xref 37, reference 26, relations 46, tables 29, docs 18. test_harness rerun: harness_wt.log.
- 00:21 worktree chunks:min PASS (SAME 5000); harness rerun 19 PASS 0 FAIL (154 controls 0 wrong). Main: inert blank
  PASS, invariance R PASS (XREF_LABEL 1663), D PASS (OPTION 37). Section drafts in amend-r6-logs/amend_section_*.md.
- 00:49 worktree invariance 10 of 10 PASS (chunks:7 PASS); worktree inert blank:options PASS. Main: N, X PASS, inert
  random:1 PASS; main run_tests known FAILs so far (pipeline, explorer_command_line, deprecated 10, schema_complete,
  lists_off_on x2).
- 01:16 worktree inert random:1:options PASS; main: S, K PASS, inert extreme PASS.
- 01:46 worktree checks complete: invariance 10/10, inert 7/7 PASS; section committed in the worktree (1065afe4, Land
  placeholder). Main so far: invariance R N K X D S P chunks:min PASS; inert blank random:1 extreme PASS; run_tests
  known FAILs. Remaining main: K:options, chunks:7, inert min_cells + 3 :options, run_tests tail.
- 02:05 main run_tests: 356 PASS, 8 FAIL (known), 194 SKIP, 0 WARN, 13 LEGACY, 3 RETIRED; main inv2 5/5 PASS; main inv1
  waits for K:options; main inert 4 of 7 done (PASS).
- 02:39 main checks complete: run_tests 356 PASS 8 FAIL (known) 194 SKIP 0 WARN 13 LEGACY 3 RETIRED; invariance 10/10;
  inert 7/7; static, docs, py_compile as in the worktree. Land commit next.
