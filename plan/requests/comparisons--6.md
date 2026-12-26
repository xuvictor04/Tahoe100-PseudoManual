FROM: comparisons
TARGET FILE: plan/spec/40-comparisons.md (3.1, the table of holds per phase and `mem_need` at REAL_DIMS)
OWNER PACKAGE: plan (the spec owner; no package of 7.3 owns plan/spec)
STATUS: open
ROUND: 5
ITEM: review CMP-R4 (plan/reviews/comparisons.md); contract 3 (need() honest), 8.2
CHANGE: Replace the per-phase holds of 3.1 by the measured ones, as `comparisons._holds()` now states them (delivery
  deviation 8, section 8): a `modules imported` hold (0.18 GB) in every phase; phase A I/O blocks at 48 B per gene x
  drug-dose element (traced 41.4); a `D sets` phase (SET_BLOCK x S0 float32 products, 256-row float64 sub-blocks, the
  set x line masks, the set targets); phase E = max(THREADS x (16 x RESP_BLOCK K (PERMS + 1) x 8 `_contrast`
  temporaries + about 10 float64 arrays of targets x (PERMS + 1) of a low-count set), one random set: the same with
  every gene as a target, plus the null subsample's index draw); phase F = max(110 B per set-test row of one gene
  kind while its families are built, 850 B per row of the response row group being written); G pairs: the pair
  block (L x 96 + 160 B per row), the BH copy and flag masks per row, the calibration's null values (120 B each); G
  level_dd: max(the calibration's 1,000,000 null values x 120 B, the G x D lp, BH and q arrays). `mem_need` at
  REAL_DIMS is then 2.236 GB (peak phase F families), not 0.76 GB.
  Confirmed by peak RSS on two tiled sizes of the seed-0 inputs (x10: 1.207 GB vs need 1.174; x40: 1.213 GB vs need
  1.240) and by `test_comparisons::phase_memory` (traced peak per phase <= its holds, fixture). The spec owner may
  instead ask for lower holds (for example the families by blocks of rows), which would change the code, not only
  the table.
TEST: python3 tests/test_comparisons.py --only phase_memory (seed 0); need(common.REAL_DIMS).mem_gb = 2.236.
ANSWER:
