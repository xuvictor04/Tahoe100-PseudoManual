FROM: validate-genotype
TARGET FILE: tests/test_scale.py
OWNER PACKAGE: harness
STATUS: open
ROUND: 6 (amendment step after validate-genotype lands)
ITEM: VALIDATE-GENOTYPE-N06 (60-validate-genotype 4.3, 8.3 step 7)
CHANGE: `--xref-parts LIST` passed to the measured xref run (default every part); after an xref run with the part
  genotype, print the per-phase minutes of the part (xref/info.json parts.genotype.inputs_used.phase_minutes; the
  key sits under inputs_used because the xref stage file declares no part-specific key, see the delivery of
  validate-genotype) and the extrapolation per_unit_minutes x U_g(REAL) with per_unit_minutes = phase 'tests' minutes
  / units of xref/genotype/units.parquet and U_g(REAL) = 460; report PASS when it is at most 60 minutes.
TEST: `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages xref --xref-parts genotype --genes 62713`
  prints the extrapolated minutes and its status.
ANSWER:
