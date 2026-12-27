FROM: validate-genotype
TARGET FILE: tahoemap/comparisons.py
OWNER PACKAGE: comparisons
STATUS: open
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
ANSWER:
