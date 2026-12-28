FROM: validate-genotype
TARGET FILE: tahoemap/comparisons.py
OWNER PACKAGE: comparisons
STATUS: applied in amend-r6
ROUND: 6 (amendment step after validate-genotype lands)
ITEM: 60-validate-genotype 4.3 ("The comparisons arrays are opened once per part run, not once per block"),
  40-comparisons 1.2 (`test_groups`)
CHANGE: let a caller reuse the loaded arrays across calls: add `def test_context(out: str)` (public; returns what
  `_ctx_from_outputs` returns) and a `ctx=None` keyword to `test_groups(out, groups, ..., ctx=None)` that uses it
  instead of loading again (values unchanged; `test_groups` keeps its signature's other parameters and its
  behaviour). Why: the genotype part calls `test_groups` twice per block of GENO_BLOCK_UNITS units (plain and
  organ-stratified), so it reloads every comparisons array per call: 2 x ceil(U_g / 8) = 72 loads at fixture width
  (284 units) and 116 at REAL_DIMS (460 units) of the `load: 0.946 GB` arrays. (Fix step, review VG-R2: measured,
  a load costs 0.016 s at fixture width, about 1 s of the part's 2.5 minutes; the part's time is the set tests
  themselves, see validate-genotype--8. At REAL_DIMS the loads cost minutes and 0.946 GB each time.) With the
  keyword the part loads them once per run, as 60-validate-genotype 4.3 requires.
TEST: `python3 tests/test_comparisons.py` (the set-test checks unchanged) and
  `python3 tests/test_xref_genotype.py --only test_groups_rows` (the rows of a unit equal a direct call, with and
  without `ctx`); the part's `phase_minutes.tests` falls (reported in the delivery).
ANSWER: applied in amend-r6 as written. tahoemap/comparisons.py: `test_context(out)` (public; returns
  `_ctx_from_outputs(out)`) and `test_groups(..., perms=PERMS, ctx=None)` (uses ctx when given; values unchanged).
  tahoemap/xref_parts/genotype.py `_run_tests`: the context read once per run (`comparisons.test_context` before the
  first block) and passed to both calls of every block. tests/test_xref_genotype.py `test_groups_rows`: the rows with
  ctx, with ctx reused by a second call, and the stratified call with ctx equal the rows without ctx: PASS.
  Measured on the seed-0 fixture (U_g 284, 72 calls per run): one load 0.009 s, so 0.68 s of loads per run before and
  0.009 s after; the part's phase 'tests' minutes are the set tests themselves (validate-genotype--8), the load share
  is about 1 % at this width.
