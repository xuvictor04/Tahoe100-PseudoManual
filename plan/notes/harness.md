# Notes: package harness (round 1)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/harness (branch obj/harness, from finalized cfecd526)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/harness

## Status log
- 2026-12-06 22:47 started; worktree created; spec read (plan/spec/read/harness.md, 3590 lines).
- 2026-12-06 23:02 commit c5558a58: tests/_helpers.py, tests/synth_plants/, generator options (GENERATOR_VERSION 2).
- 2026-12-06 23:19 commit 762ae453: relabel_synthetic.py (7 variants verified on gen_new), compare_outputs.py.
- 2026-12-06 23:3x commit a8f1fc7e: legacy files as blocks; 9ff8c07c: docstrings, snapshot, pipeline_with_fixtures,
  blocks.tsv (223 blocks), retire README + harness.txt.
- 2026-12-07 00:0x commit 8db9b1f5: test_harness, test_invariance, test_inert, test_scale, docs/testing.md,
  schema_parts/harness.py, requirements-test.txt.

## Decisions
- contract is not landed (round 1, parallel build): harness imports contract modules lazily; missing ->
  SKIP "contract module missing" (80-harness-docs 18.1). test_contract.py absent -> DEFERRED (request-caused).
- Options the legacy cli lacks (--memory-gb, --vehicle, --with-suite-lists, --with-tahoe-de, --exclude-plates)
  are detected via cli.make_parser() and dropped; variants needing them (D, X, K:options) -> SKIP, request-caused.
- Toy data of test_harness: the spec's `--plates 2 --genes 200` is refused by the e1e107c generator (plates 3..12,
  genes >= 429, and design asserts below ~1000 genes / 12 lines); toy = --plates 3 --lines 12 --cells 5 --genes 1000.
- generator_unchanged: data/ and metadata/ byte-identical to e1e107c (44 files); truth keys `generator` and
  `generator_sha1` differ: 4.3 defines a new section named `generator` and the sha1 is of the changed script. Spec
  rule conflict -> FAIL kept (rule-caused), not hidden.
- truth_identities: the failed well/sample and the vehicle are absent from wells.csv / drugdose.csv of the legacy OUT
  by design; they are checked against failed_wells.csv / wells.csv is_dmso and listed in the detail.
- plants_isolated: sample_metadata and the DE table summarise the edited cells; only the edited well's rows may differ
  (fixed a real leak: plug-in path computed per-cell UMI means in float64 for every well).
- test_scale: legacy stages are LEGACY "need() missing" and not run unless a converted stage needs them; temporaries
  rule two-sided (contract 9 item 6 wins over area 7.2).
- Baseline must use the short default workdir (/tmp/tahoemap_test_<hash8>).

## Left
- cut_reference_fixture.py + fixture README; harness--final.md request; acceptance runs; delivery.

## Commands that pass (with counts)
- run_tests --seed 0 at 9ff8c07c: 246 PASS, 6 FAIL (test_harness, fixed since except generator_unchanged), 30 SKIP,
  1 WARN, 401.7 s.
- test_windows standalone: 44 checks, 44 PASS.
- test_scale --stages build,effects --genes 62713: generator PASS (peak 1.096 GB, need 1.392 GB, 0.8 min, 1.59 GB),
  build/effects LEGACY, d5_tokens SKIP.
