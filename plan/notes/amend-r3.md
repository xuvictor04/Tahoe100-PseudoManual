# amend-r3 notes (amendment step after round 3)

- 00:23 started. Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r3, branch obj/amend-r3 from finalized bc0b8414.
- Landed: contract, harness, core, surfaces-base, tables, reference.
- Open requests with a landed owner: amend-r2--2 (surfaces-base), reference--1 (tables), reference--4 (contract),
  reference--5 (harness), reference--6 (surfaces-base), reference--7 (harness), tables--2..5, tables--7 (harness),
  tables--3 (surfaces-base), tables--6 (core); standing finals (deferred to round 9): contract--final, core--final,
  harness--final, reference--final, surfaces-base--final, tables--final. Not landed owners: core--4, tables--1
  (explorer-data), core--10 (docs).
- 00:26 committed reference--4 (schema "empty" dtype; reference._write keeps declared Arrow types for empty tables
  with list columns, pandas would write Arrow null), reference--7 + tables--7 (_helpers.status_pair; test_scale
  d5_block, test_invariance schema_complete_after; stub test OK).
- 00:40 committed reference--6 + tables--3 (test_surfaces_rules.legacy_and_converted: per-section source from
  source() and the landed parts; case (a) with a forced e1e107c tables stamp): PASS on the rt1 fixture (converted
  G2-G6, X1). reference--5 (compare_outputs: xref-sourced flag files and the flag-role columns of their part's files
  give XREF_LABEL in R/X; test_harness control 29). tables--2/-4/-5 (compare_outputs: Ctx.norm_runs, tie markers
  map_tie_labels/_tie_text, pair_cols without excluded roles; controls 30-32, non-vacuous). compare_controls 83 OK.
- rt1 (run_tests --seed 0, baseline with the first changes) running: log ../amend-r3-logs/rt1.log, work
  ../amend-r3-work. Left: tables--6 (core genes.csv label), reference--1 (tables retire lines), amend-r2--2
  (cellosaurus), then checks (static, run_tests, invariance/inert --to reference), amendments.md, land.
- (times above after 00:26 were written wrong; real times: 00:36 tables--6 committed, 00:38 amend-r2--2 committed)
- 00:41 rt1 (intermediate tree): 166 PASS, 5 FAIL (core--4 x4, deprecated_unused), 261 SKIP, 16 LEGACY, 2 RETIRED;
  schema_complete 0 problems outside explorer.tmp (reference--4). test_surfaces_rules on rt1 OUT: 15 PASS 1 SKIP
  (legacy_and_converted, cellosaurus_link PASS). reference--1: entries (l), (n), f2 already in tests/retire/tables.txt
  (tables wrote them); per_line_rise PASS as a unit block -> no entry needed.
- 00:42 started rt2 (run_tests, final tree 6a0c0255, log rt2.log) and inv1 (invariance --to reference, all variants,
  workdir ../amend-r3-inv, log inv1.log). Next: inert --to reference; invariance --dossier R,N,K (amend-r2--2 TEST).
- 00:52 inv1 (invariance --to reference, final tree): 9 of 9 PASS, DIFF 0 everywhere (R XREF_LABEL 48; N RULE 14; K RULE
  15; P SAME 959; D OPTION 10; S SAME 961; X schema_complete PASS 0 problems 254 files). inert1: 4 of 4 PASS (changed
  63/114/75/9). static (worktree): 29 checks PASS 17, FAIL 1 (deprecated_unused, same 10), LEGACY 11. Added lines:
  0 model-name hits, 0 over 120. Answers script ../amend-r3-answers.py (placeholders RESULT_REF/LABEL/DOS).
  Running: rt2, dos1 (invariance --to tensor --dossier --variants R,N,K --force-run, log dos1.log).
- 00:57 rt2 (final tree 6a0c0255): 166 PASS, 5 FAIL (pipeline, explorer_command_line, schema_complete explorer.tmp,
  lists_off_on: core--4; deprecated_unused: finals), 261 SKIP, 0 WARN, 16 LEGACY, 2 RETIRED, 0 RETIRED_PENDING.
  test_reference 26 PASS (output_fixture PASS), test_harness 19 PASS 2 SKIP (compare_controls 83, 0 wrong),
  test_tables_rules 29 PASS (label_rule: core col 182 'SYNTH0955;SYNTH0955B'), test_surfaces_rules 15 PASS 1 SKIP.
  Started probes (stand-in worktrees standin-fin = finalized, standin-amd = obj/amend-r3, explorer stop off; not
  committed; logs probe-*.log) and dos2 (invariance --to reference --dossier --variants R). dos1 still running.
  Stand-in worktrees to remove before the land: git worktree remove --force ../standin-fin ../standin-amd.
- 01:07 first probes useless: after tables landed the legacy explorer also stops at step D (tables--1), so the
  explorer-stop patch is not enough. Probes restarted with run_tests patched to run every block on the OUT through
  map (pipeline_ok forced; stand-ins only). Compare fin vs amd statuses -> effect of tables--6 / amend-r2--2 on legacy
  blocks. amendments.md section drafted (placeholders DOS1_RESULT, DOS2_RESULT, PROBE_RESULT) in the worktree.
- 01:19 dos1 (--to tensor --dossier R,N,K): R PASS, dossier:R 706 commands 0 differ (amend-r2: 18 line dossiers
  differ); N, K running. dos2 (--to reference --dossier R): R PASS, dossier:R 706 commands, 0 differ. Probes: block
  statuses identical between finalized and amend so far (266 lines compared, legacy blocks run on the OUT through map).
- 01:25 dos1 dossier:N FAIL 56 differ: harness bug (variant named with base names: Planted mapping off when truth
  labels_of 'variant'). Filed + applied amend-r3--1 (harness, tests/test_invariance.py surface_compare: pv.mapping =
  pv.relabel is not None), commit 6b8b9647. dos3 rerun started (log dos3.log). amendments.md needs an amend-r3--1 row.
- 01:40 probes done (legacy blocks forced to run on the OUT through map; stand-ins removed): finalized 308 PASS
  21 FAIL 32 SKIP 1 WARN 16 LEGACY 28 RETIRED 18 RETIRED_PENDING; amend 310 PASS 19 FAIL (same otherwise). Only
  status changes: test_reference::output_fixture FAIL->PASS, test_surfaces_rules::legacy_and_converted FAIL->PASS.
  label_rule col 182 core 'SYNTH0955' -> 'SYNTH0955;SYNTH0955B'. The 19 FAIL are the same in both (direction/map/
  explorer legacy blocks, core--4, finals). dos3 still running.
- 01:50 dos3: R PASS, dossier:R PASS (706, 0 differ); N, K running (~17 min each). Land message prepared in
  scratchpad wt/amend-r3-landmsg.txt; answers script wt/amend-r3-answers.py has RESULT_DOS / RESULT_DOS3 left.
  amendments.md has DOS1_RESULT (tensor R,N,K) and DOS2_RESULT (reference R: PASS, dossier:R 706 0 differ) left.
- 01:52 dos3: N PASS, dossier:N 706 commands 0 differ (amend-r3--1 fixed it); K dossier running.
- 02:03 answers committed bb338e38 (13 applied). Landing now: squash staged in main; do NOT run wip_save while staged.
- 02:04 LAND staged in main (not committed): py_compile 75 OK; static 29: PASS 17 FAIL 1 (deprecated_unused) LEGACY 11; staged diff 574 added lines, 0 py over 120, 0 model names. Running rt/inv/inert from main, logs wt/land-r3-logs. If lost: redo merge --squash obj/amend-r3 (bundle pushed eb0aaa5c).
- 02:14 land inert 4 PASS (63/114/75/9, DIFF 0); land inv 9 PASS (same numbers as worktree). rt running.
- 02:23 LANDED aaf19e37 (pushed). Land checks: static PASS 17 FAIL 1 LEGACY 11; run_tests 166 PASS 5 FAIL (core--4 x4, finals); inv --to reference 9 PASS; inert 4 PASS. Worktree removed. Step done.
