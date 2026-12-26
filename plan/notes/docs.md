# docs - build notes (round 4)

Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/docs, branch obj/docs; work folder
/tmp/claude-0/s/755430931814/scratchpad/work/docs.

## Status
- 02:25 UTC started fresh from finalized b103f489; read brief and reading file; open request core--10.
- 02:45 commit 1: marker tahoemap/schema_parts/docs.py, tests/retire/docs.txt, tests/test_docs.py (13 checks,
  generators stages/outputs/options/params/flags-index/citation/sizes/windows-commands/test-commands/physics/files/
  layout). Docs not yet rewritten.

## Done (item ids)
- TESTS-216 (retire entry + windows_commands check)

## Decisions
- gen blocks extended with `files` (docs/files.md, whole file) and `layout` (README layout table) and
  `params display` (surface display Params).
- Table rows of generated blocks are not wrapped (Markdown cannot break a row); every other generated line <= 120.
- physics constants: map Params when map lands, else parsed from html_map.py `const S = {...}` and MAXD.

## Left (as of commit 2)
- rewrite README, DESIGN, method, quick-start; new surfaces.md; generated DESIGN-physics.md, files.md;
  git rm review.md, DESIGN-review-and-physics.md; core--10 status; acceptance; delivery.

## Commands and counts
- baseline run_tests (unchanged code) log: W/logs/run_tests_baseline.log
- 03:05 commit 2: README rewritten (11 sections, gen blocks), docs/review.md and DESIGN-review-and-physics.md
  removed, DESIGN-physics.md / files.md generated, surfaces.md written. Next: DESIGN.md, method.md, quick-start.md.
- 02:50 commit 3: DESIGN.md (9 sections), method.md (stage texts extracted verbatim from the reading file by
  W/tools/make_method.py, inventory, controlled table, source tables, provenance + gen:versions). Only quick-start
  left before acceptance. test_docs: 5 PASS, 8 FAIL (all in old quick-start.md).
- 02:58 commit 4: quick-start.md rewritten. test_docs 13 PASS. Next: core--10 status, acceptance runs, delivery.
