FROM: core
TARGET FILE: tests/test_harness.py (generator_unchanged), tests/relabel_synthetic.py (_p_token_map)
OWNER PACKAGE: harness
STATUS: open
ROUND: 2
ITEM: 10-core 12.2 (core plants in the shared fixture), CORE-60 (two gene metadata rows for one token); 80-harness-docs
  4.2 (plug-in API), TESTS-09
CHANGE: With tests/synth_plants/core.py present, the generator's default `--plants all` loads the core plants
  (extra_zero_tokens, duplicate_gene_row, two_conc_pairs; metadata edits only). Two harness checks assume no plug-in:
  (1) `test_harness::generator_unchanged` states "at defaults (seed 0, no plug-in ...)" but compares the e1e107c
  generator's files with `ctx.data` (made with every plug-in) or with a generator run without `--plants none`, so
  gene_metadata.parquet and sample_metadata.parquet differ (2 of 44 files). Change: make its own data with
  `--plants none` and never use `ctx.data` unless that folder was made with `--plants none`.
  (2) `relabel_synthetic._p_token_map` builds the token permutation from the gene metadata rows; a token with two
  rows (planted duplicate_gene_row; the real source can hold such rows, CORE-60) enters the permutation twice and the
  map is not one-to-one (`test_harness::relabel_maps`: "P: gene.token_id not one-to-one"; variant P of
  test_invariance stops the same way). Change: `toks = sorted({int(t) for ... })` (distinct token ids).
TEST: `python3 tests/run_tests.py --seed 0`: test_harness::generator_unchanged and ::relabel_maps PASS with
  tests/synth_plants/core.py present; `python3 tests/test_invariance.py --to tensor` variant P runs.
ANSWER:
