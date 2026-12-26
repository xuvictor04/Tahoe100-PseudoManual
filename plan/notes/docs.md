# docs - build notes (round 4)

Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/docs, branch obj/docs; work folder
/tmp/claude-0/s/755430931814/scratchpad/work/docs (W).

## Status
- 02:25 UTC started fresh from finalized b103f489.
- 03:00 all owned files written; core--10 applied; requests docs--1 (map), docs--2 (vault) filed; delivery drafted
  (plan/deliveries/docs.md, run_tests counts of the final head pending: run in W/logs/run_tests_docs2.log).

## Done (item ids)
- All 108 items of the reading file (table in plan/deliveries/docs.md section 2).

## Decisions
- gen blocks added: files, layout, versions, params display, stages <package>.
- Table rows and headings are not wrapped; every other line <= 120 (test_docs::line_length).
- physics constants: map Params when map lands, else parsed from html_map.py `const S = {...}` and MAXD.
- vault_seed named as "the seed prose of the vault" (no_deleted_names refuses the identifier).
- method.md built from the reading file texts by W/tools/make_method.py (verbatim, edits listed in the delivery).

## Left
- fill RUN2_COUNTS in the delivery from W/rt/test_results.json; commit; wip_save; return.

## Commands and counts
- test_docs: 14 PASS; --regenerate: 0 files changed.
- test_contract --static: 17 PASS, 1 FAIL (deprecated_unused: core--final/contract--final), 11 LEGACY.
- run_tests --seed 0 (head 22ee2400 + lint): 178 PASS, 5 FAIL, 261 SKIP, 16 LEGACY, 3 RETIRED (5 FAIL = baseline:
  pipeline/explorer step D tables--1, schema_complete, lists_off_on, explorer_command_line, deprecated_unused).
- baseline on finalized: 165 PASS, 5 FAIL, 262 SKIP, 16 LEGACY, 2 RETIRED.
