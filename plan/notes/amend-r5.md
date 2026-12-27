# amend-r5 notes (amendment step after round 5)

Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r5, branch obj/amend-r5 from finalized 4d997744.
Logs: /tmp/claude-0/s/755430931814/scratchpad/amend-r5-logs (not committed).

Open requests with landed owners: comparisons--2 (docs), comparisons--4 (harness), xref--10 (comparisons),
xref--3 (docs), xref--4 (harness), xref--5 (reference), xref--6 (harness), xref--8 (harness), xref--9 (reference);
standing finals (contract, core, harness, reference, space, surfaces-base, tables, xref) deferred to round 9.
Not landed owners: comparisons--5, -6 (plan), core--4, tables--1 (explorer-data), docs--1 (map), docs--2 (vault).

## Progress
- 00:50 worktree created.
- 00:55 xref--9, xref--5 applied (commit 7f9ee63f); baseline run_tests running (log rt_base.log).
- 00:50 xref--8 (46606026), xref--4 (6b839019, control 35) applied; next xref--6, comparisons--4, xref--10, docs requests.
- 00:56 xref--6 (3fe33416, control 36), comparisons--4 (a8e0dd00) applied. Next: xref--10 (fixture rewrite, needs a run), comparisons--2 and xref--3 (docs).
- 00:58 xref--10 (f1c6d50b), comparisons--2 + xref--3 (0c17c18b) applied. All 9 requests applied; next: checks (test_contract --static, run_tests, invariance/inert to xref, docs).
- 01:01 xref--9 reworked (b0ab67eb: reference.suite_rules() reads crossref's PSEUDOGENE_NAME_STEM; one_definition
  PASS). test_contract --static: 30 checks PASS 18 FAIL 1 (deprecated_unused, standing finals) LEGACY 11.
  Background (logs in scratchpad amend-r5-logs): run_tests rt1.log (default work dir), invariance inv1.log
  (--workdir scratchpad/amend-r5-work/inv, --to xref, default variants + K:options), inert inert1.log
  (--workdir scratchpad/amend-r5-work/inert). If the container restarts: rerun these three.
- 01:14 runs in progress (run_tests at test_contract output checks; invariance and inert bases done 7.3 / 7.1 min). Amendments section drafted in scratchpad amend-r5-logs/amend_section_head.md.
- 01:33 generator_unchanged FAILed in rt1 (truth direction changed by comparisons--4): SPEC_CHANGED_KEYS adds direction (commit above); PASS standalone. rt1 still runs on the old test_harness text loaded? (it imports at run time; rerun test_harness after).
- 01:45 invariance R,N,P PASS (P: 8 gene_pairs tie units EXCLUDED_LABEL, xref--6); inert blank, random:1, extreme PASS. rt1 at test_comparisons.
- 02:02 rt1 done: 279 PASS 8 FAIL 211 SKIP 0 WARN 15 LEGACY 3 RETIRED (FAILs: pipeline, explorer_command_line, deprecated_unused, schema_complete, lists_off_on x2, legacy_without_direction = known; generator_unchanged fixed after rt1 loaded it, PASS standalone). Invariance R N K P D S PASS; inert blank random:1 extreme min_cells blank:options PASS.
- 02:12 main checkout holds the staged squash of obj/amend-r5 (land in progress; main run_tests main_rt.log running). Worktree invariance R N K P D S X? chunks:min PASS; inert 6 PASS.
- 02:45 K:options FAILed DIFF 4 after xref--8 as written (plate label in option records; stamp row count of drug_target_members). Added compare_outputs _plate_option_value + _rows_follow + control 37 (34aa4730 and next); main-checkout runs stopped (stale); K:options rerun: inv_kopt.log. Main squash staged must be redone.
- 02:43 main: squash of obj/amend-r5 at f2bd1515 staged (29 files); test_contract --static 30 checks PASS 18 FAIL 1 LEGACY 11; running main_rt.log, main_inv.log (work main_inv), main_inert.log (work main_inert). Then: fill Land section (LAND_PLACEHOLDER in amendments.md) in worktree, checkout file into main, git rm plan/wip/amend-r5.bundle, commit, push.
- 03:23 container restarted (runs of 02:43 killed: main_inv had R N K P PASS, main_inert blank random:1 extreme PASS,
  main_rt stopped in test_comparisons). Staged squash in main verified equal to obj/amend-r5 f2bd1515 (plus notes,
  bundle). Restarted from main: main2_rt.log (run_tests --seed 0 fresh), main2_inv.log (--reuse-base, variants D,S,X,
  chunks:min,chunks:7,K:options), main2_inert.log (--reuse-base, min_cells, blank/random:1/extreme:options).
  Next: test_docs --regenerate/generated_current, py_compile, fill Land, commit, push.
- 03:43 main: py_compile 93 files 0 errors; test_contract --static PASS 18 FAIL 1 LEGACY 11 (same); test_docs
  --regenerate 0 files changed, generated_current PASS (70 blocks); added lines 572: 0 long, 0 model names.
  main2_inv D, S PASS; main2_inert min_cells PASS; main2_rt at test_harness. Commit message drafted in
  scratchpad amend-r5-logs/commit_msg.txt.
- 04:01 main2_inv D S X chunks:min chunks:7 PASS (K:options running); main2_inert min_cells, blank:options,
  random:1:options PASS (extreme:options running); main2_rt at test_comparisons, 6 known FAILs so far,
  generator_unchanged PASS, compare_controls 140 controls 0 wrong.
- 04:20 main runs done: run_tests 280 PASS 7 FAIL (known) 211 SKIP 15 LEGACY 3 RETIRED; invariance 10 of 10 PASS
  (R N K P before the restart, D S X chunks:min chunks:7 K:options after); inert 7 of 7 PASS. Land section committed
  in the worktree (12d7bcb6); land commit "Objectivity plan: amendments after round 5" on finalized, then push and
  worktree removal.
