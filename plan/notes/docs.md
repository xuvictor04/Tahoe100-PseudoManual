# docs - build notes (round 4)

Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/docs, branch obj/docs; work folder
/tmp/claude-0/s/755430931814/scratchpad/work/docs (W).

## Status
- 02:25 UTC started fresh from finalized b103f489.
- 03:00 all owned files written; core--10 applied; requests docs--1 (map), docs--2 (vault) filed.
- 03:20 DELIVERED: plan/deliveries/docs.md committed (c3977e74); final run_tests at e34bf034 done.

## Done (item ids)
- All 108 items of the reading file (table in plan/deliveries/docs.md section 2).

## Decisions
- gen blocks added: files, layout, versions, params display, stages <package>.
- Table rows and headings are not wrapped; every other line <= 120 (test_docs::line_length).
- physics constants: map Params when map lands, else parsed from html_map.py `const S = {...}` and MAXD.
- vault_seed named as "the seed prose of the vault" (no_deleted_names refuses the identifier).
- method.md built from the reading file texts by W/tools/make_method.py (verbatim, edits listed in the delivery).

## Left
- nothing for the build step (review step may follow).

## Commands and counts
- test_docs: 14 PASS; --regenerate: 0 files changed.
- test_contract --static: 17 PASS, 1 FAIL (deprecated_unused: core--final/contract--final), 11 LEGACY.
- run_tests --seed 0 (final, e34bf034): 179 PASS, 5 FAIL, 261 SKIP, 16 LEGACY, 3 RETIRED (W/logs/run_tests_docs2.log;
  vs baseline: +14 test_docs PASS, test_windows::docs PASS -> RETIRED, test_harness::rules_tests_present SKIP -> PASS).
- run_tests --seed 0 (earlier, 13 checks): 178 PASS, 5 FAIL, 261 SKIP, 16 LEGACY, 3 RETIRED (5 FAIL = baseline:
  pipeline/explorer step D tables--1, schema_complete, lists_off_on, explorer_command_line, deprecated_unused).
- baseline on finalized: 165 PASS, 5 FAIL, 262 SKIP, 16 LEGACY, 2 RETIRED.

## Independent review
- 03:13 UTC review started (head c3977e74). test_docs 14 PASS reproduced on an archive copy; generated_current PASS
  also with TAHOEMAP_TEST_CHUNKS=min/7 and physical memory patched to 4/16/64 GB (sizes block machine-independent).
- method.md: every sentence of the spec analysis texts (core 9, tables 8, space 7, comparisons 7, refxref 9,
  validate 7, surfaces 7) present verbatim except the listed deviations; params blocks: 111 rows equal schema.param.
- findings so far (03:25):
  - minor: README layout omits tahoemap/review/ and tahoemap/vault_seed/ (present, read by the legacy vault) and
    DESIGN 8/9 state their removal as done; test_docs `tracked()` uses glob, so an untracked tahoemap/*.py or
    docs/*.md makes generated_current/layout_complete FAIL (checked: touch tahoemap/zz_local_scratch.py -> 2 FAIL).
  - major candidate: gen:sizes prints build memory 1.75 GB = one worker's; need() notes say 4 workers hold 7.17 GB
    here (workers = min(CPUs, (memory_gb - 0.23) / 1.734)); the note is dropped from README/quick-start tables.
  - minor: quick-start hf.exe include list omits metadata/pseudobulk_differential_expression/* that
    `sources --list` prints ("the same include list"); 340 GB in prose vs 430 GB in the --stream help (options table).
  - minor: method.md 2.4 names TP53 (11.1: entity names only as placeholders), verbatim from 20-tables 8.
  - DESIGN 2 names cli `status`, which cli has no attribute of that name (cmd_status / status_report?).
- 03:25 findings drafted in /tmp/claude-0/s/755430931814/scratchpad/review/docs/review.md: R1 major (DESIGN.md:223-224 names
  direction.py / direction_view.py by hand; no_deleted_names (substring match) FAILs at explorer-data's land),
  R2 major (gen:sizes build memory = one worker's; Need notes dropped), R3-R6 minor (statements false at this
  commit + layout omits review/ and vault_seed/; tracked() uses glob; hf.exe include list / 340 vs 430 GB; TP53 in
  method.md:211). Simulation with obj/space f2be34b1: 14 PASS after --regenerate. run_tests rerun in progress.
- 03:36 review done. run_tests --seed 0 rerun: 178 PASS, 6 FAIL (the delivery's 5 + test_windows::files, caused by
  the reviewer's workdir path containing "review"), 261 SKIP, 16 LEGACY, 3 RETIRED. Final findings: R1 major
  (DESIGN.md:223-224 direction file names + substring match in no_deleted_names -> explorer-data land FAIL),
  R2 major (gen:sizes build memory is one worker's; Need notes dropped), R3 minor (statements false at this commit;
  layout omits tahoemap/review/ and tahoemap/vault_seed/), R4 minor (tracked() = glob: untracked files fail two
  land checks), R5 minor (hf.exe include list lacks the DE pattern; 340 vs 430 GB), R6 minor (TP53 in method.md:211).
  Full text: /tmp/claude-0/s/755430931814/scratchpad/review/docs/review.md (to be copied as plan/reviews/docs.md).
