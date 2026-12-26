FROM: tables
TARGET FILE: tests/compare_outputs.py (`compare_table`: the `compared_cols` handed to `_value_order` through
  `align_rows`)
OWNER PACKAGE: harness
STATUS: applied in amend-r3
ROUND: 3
ITEM: contract 4.6 / 5.6.3 (inert mode: flag-role units are EXCLUDED_FLAG, every other unit compared), 5.6 (rows of
  one id after the tie_rep mapping paired in the order of their compared values); A3; 20-tables 9.2 step 6
CHANGE: `python3 tests/test_inert.py --to tables --modes random:1` (seed 0) reports one DIFF: `tables/line_effects
  .parquet` unit `symbol` (role label), "26 of 21744 rows differ; first: (1201, 0): 'ZEROREAD2' vs 'ZEROREAD3'; ...".
  The two files are identical in row order, keys and every non-flag column (checked with `--keep`: col, line and
  symbol equal row by row; only `expressed`, `best_*_flags`, `best_*_flags_all`, `best_*_clean_all`, all flag roles,
  differ). Key 1201 is the tie group of the 7 zero-read tokens, so after the tie_rep mapping the 7 rows of each line
  share one id and `align_rows` pairs them by `_value_order` over `compared_cols`, which include the flag-role columns.
  Under `random:1` those columns differ by design inside the group (blank and extreme set them alike for all 7
  members, which is why those modes pass), so the pairing changes and the label column compares different tokens.
  Change: in inert mode (and wherever a unit is EXCLUDED by role), leave the excluded units (FLAG_ROLES in inert mode,
  run_fact always) out of the columns `_value_order` ranks tied rows by: they are not compared, so they must not pair
  rows either.
TEST: `python3 tests/test_inert.py --to tables --modes random:1` (seed 0): no DIFF in `tables/line_effects.parquet`;
  a toy table in `tests/test_harness.py` with two tied rows whose flag column differs between the runs gives SAME for
  its label column in inert mode.
ANSWER: `tests/compare_outputs.py` `compare_table`: the columns that pair the rows of one id (`_value_order`) leave
  out the units excluded by role (`_excluded_by_role`: run_fact always, flag roles in inert mode); the rows check
  and the compared columns are unchanged. `tests/test_harness.py` control 32: two rows of one tie group whose flag
  column differs (inert): label SAME, flag EXCLUDED_FLAG; a changed label DIFF; the label DIFF without the change.
  `test_inert.py --to reference --seed 0`: random:1 PASS, DIFF 0 (before: line_effects.parquet symbol DIFF).
