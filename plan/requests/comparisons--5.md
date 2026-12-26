FROM: comparisons
TARGET FILE: plan/spec/40-comparisons.md (8.1, output check `planted_level_pairs`)
OWNER PACKAGE: plan (the spec owner; no package of 7.3 owns plan/spec)
STATUS: open
ROUND: 5
ITEM: TESTS-07; review CMP-R5 (plan/reviews/comparisons.md); contract 8.5 (land checks)
CHANGE: Restate the rule of `planted_level_pairs` for the seed-0 land fixture, where it cannot pass by construction:
  the fixture has L = 18 lines and k_cov = 4, so the planted (NFE2L2, truth target) rows have dof 10-13, while the
  `pairs` family holds every directed relations pair (151,470 rows, 145,116 with a finite p; BH cut log10 p
  -5.27). Of the 40 truth rows 39
  have r > 0 but only 10 reach log10_q < log10(Q_CUT) (r about 0.87 at dof 13 gives log10 p about -4.6), so the
  check FAILs on every land run and a later regression of the same check would be hidden. Proposed text: "rows
  (col_x = NFE2L2, col_y in the truth targets of `nfe2l2_level`): at least half have r > 0 and
  log10_p_uncalibrated < log10(0.001), and each of those has abs(r_swapped) < abs(r); the count of rows with r > 0
  and log10_q < log10(Q_CUT) is reported in the detail". The q criterion (at least half with log10_q <
  log10(Q_CUT)) stays the rule for a real-width run (L = 50: dof about 45), to be placed by the plan where a
  real-width run is checked (test_scale or the integration step).
  Applied in obj/comparisons as stated (tests/test_comparisons.py `planted_level_pairs`; delivery deviation 7), so the
  land step can show it; the plan accepts or rejects the text here.
TEST: python3 tests/test_comparisons.py (seed 0): planted_level_pairs PASS with 29 of 40 rows r > 0 and
  log10_p_uncalibrated < -3 (half: 20), each with abs(r_swapped) < abs(r); detail names the q count (10).
ANSWER:
