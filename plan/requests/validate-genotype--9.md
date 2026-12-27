FROM: validate-genotype
TARGET FILE: plan/spec/60-validate-genotype.md (3.5 pseudo units: PSEUDO_PHI, `accepted`)
OWNER PACKAGE: plan (the spec owner; no package of 7.3 owns plan/spec)
STATUS: open
ROUND: 6 (fix step, review VG-R4)
ITEM: 3.5; review VG-R4 (plan/reviews/validate-genotype.md)
CHANGE: Decide whether pseudo units should be able to reach `accepted`. As specified, a draw is accepted when
  abs(phi) < PSEUDO_PHI (0.3) to every testable definition unit. The pseudo sizes are those of the first testable
  units (units sorted by n_alt), so with real metadata every pseudo unit has 2 alt lines, and a 2-line draw sharing
  one line with a testable definition unit of 2 alt lines over R recorded lines has phi = (R - 4) / (2 (R - 2))
  (0.478 at R = 47; above 0.3 for every R >= 8); sharing one line with a 3-line unit gives 0.376, with a 4-line unit
  0.31. Simulated metadata of 50 lines (3 seeds; 270-280 testable units): 0 of 60 accepted in each, max_abs_phi
  min 0.375-0.476, median 0.477-0.478; the seed-0 fixture (18 lines): 0 of 60, median 0.429. So `accepted` is False
  for every pseudo unit whenever the testable 2-4-line units cover the recorded lines, at fixture and real size.
  Nothing else depends on `accepted` (the pseudo units are tested and written either way; 3.5 already says the
  draw with the smallest max abs(phi) is used). Options: (a) keep the rule and its documentation as is (the
  delivery now states the above); (b) compare phi only against definition units with both sides >= PSEUDO_CSET_SIDE
  lines (as for the low-count sets), so small definition units do not decide acceptance; (c) draw pseudo sizes from
  every testable unit (not the first N_PSEUDO by size). No number of the stage changes under (a).
TEST: `tests/test_xref_genotype.py --only pseudo_phi_floor` (the phi formula and the simulated acceptance counts).
ANSWER:
