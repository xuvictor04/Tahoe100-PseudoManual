FROM: validate-genotype
TARGET FILE: tests/test_scale.py
OWNER PACKAGE: harness
STATUS: applied in amend-r6
ROUND: 6 (amendment step after validate-genotype lands)
ITEM: VALIDATE-GENOTYPE-N06 (60-validate-genotype 4.3, 8.3 step 7)
CHANGE: `--xref-parts LIST` passed to the measured xref run (default every part); after an xref run with the part
  genotype, print the per-phase minutes of the part (xref/info.json parts.genotype.inputs_used.phase_minutes; the
  key sits under inputs_used because the xref stage file declares no part-specific key, see the delivery of
  validate-genotype) and the extrapolation per_unit_minutes x U_g(REAL) with per_unit_minutes = phase 'tests' minutes
  / units of xref/genotype/units.parquet and U_g(REAL) = 460; report PASS when it is at most 60 minutes.
TEST: `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages xref --xref-parts genotype --genes 62713`
  prints the extrapolated minutes and its status.
ANSWER: applied in amend-r6. tests/test_scale.py: `--xref-parts LIST` was already passed to the
  measured xref run (stage_options; default every part); added `genotype_minutes_block` (block
  `test_scale::xref_genotype_minutes`, after an xref run with the part genotype): the phase minutes of
  parts.genotype (`_part_phase_minutes`: its own key, else inputs_used.phase_minutes; `xref_minutes` reads it there
  too), per_unit_minutes = 'tests' minutes / rows of xref/genotype/units.parquet, x U_g(REAL) = GENO_UNITS_REAL 460;
  PASS at most GENO_MINUTES_MAX 60 minutes. On the seed-0 fixture (this step's dev run, machine shared with three
  other runs): tests 2.969 min / 284 units = 0.01045 min per unit, x 460 = 4.8 min: PASS. The real-width command of
  the TEST (--genes 62713) was not run in this step (it builds every stage to xref at 62,713 tokens: hours; contract
  9 item 6 runs it in integration).
