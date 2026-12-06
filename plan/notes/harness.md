# Notes: package harness (round 1)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/harness (branch obj/harness, from finalized cfecd526)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/harness

## Status log
- 2026-12-06 22:47 started; worktree created; spec read (plan/spec/read/harness.md, 3590 lines).
- 2026-12-06 23:02 commit c5558a58: tests/_helpers.py, tests/synth_plants/, generator options (GENERATOR_VERSION 2).

- 2026-12-06 23:19 commit 762ae453: relabel_synthetic.py (7 variants verified on gen_new), compare_outputs.py
  (20 negative controls pass in a draft kept at work/harness/controls_draft.py; p99 exact on 30 arrays).

## Decisions
- contract is not landed (round 1, parallel build): harness imports contract modules lazily; missing ->
  SKIP "contract module missing" (80-harness-docs 18.1).
- Options the legacy cli lacks (--memory-gb, --vehicle, --with-suite-lists, --with-tahoe-de, --exclude-plates)
  are detected via cli.make_parser() and dropped; variants needing them (D, X, K:options) -> SKIP, request-caused.
- Baseline must use the short default workdir (/tmp/tahoemap_test_<hash8>): a long path wraps the explorer URL in
  look-up text and fails "no similarity ranking" (not a code bug).

## Done (item ids)
- _helpers (statuses, run_block, run_streamed, workdir, heavy lock, options, Planted, toy tables, e1e107c tree)
- synth_plants API v1
- generator: --plants, --extra-tokens, --zero-read-tokens, --low-read-tokens, --print-need; truth entities,
  added_tokens, cell_number_drop_drug_doses, generator dict. Byte-identical data at defaults vs e1e107c.

## Left
- (done a8f1fc7e) legacy files as blocks: run_tests rewrite, checks.py block ids + Planted, test_surfaces per-function
  blocks (worst status), test_explorer/_browser block ids + skips + ANN_FIXTURE placeholders, test_export blocks
  (review_copy, duplicate, publish_ps1_end_to_end windows), test_windows (keys/review_bits deleted, lock subprocess
  refusal, launcher_stop, real_os, block_session). test_windows standalone: 44 checks, 44 PASS.
- next: docstrings numbers-only/banned words, test_fix_back toy import, pipeline_with_fixtures STAGES/remove_tree,
  tests/__init__.py, blocks.tsv --write, retire README + harness.txt, test_harness.py, test_invariance/inert/scale,
  requirements-test.txt, schema_parts/harness.py, docs/testing.md, cut_reference_fixture.py + fixture README,
  requests, full run_tests --seed 0, delivery.

## Commands that pass (with counts)
- baseline old runner (short workdir): 168 PASS / 9 WARN / 0 FAIL (177 checks), ~4 min.
