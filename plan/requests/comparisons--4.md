FROM: comparisons
TARGET FILE: tests/make_synthetic_tahoe.py, tests/checks.py, tests/test_fix_back.py, tests/retire/blocks.tsv
OWNER PACKAGE: harness
STATUS: open
ROUND: 5
ITEM: TESTS-07, -44, -45, -46, -55, -66, -80, -113
CHANGE: (1) Delete the legacy blocks of 40-comparisons 8.4 (listed in tests/retire/comparisons.txt: 15 blocks of
  tests/checks.py, 4 of tests/test_fix_back.py; the 27 blocks of the deleted tests/test_direction.py leave
  blocks.tsv) and their retire entries. (2) make_synthetic_tahoe.py:1690-1705 and second_wave_truth: drop the
  `expected` texts of the `direction` truth section (numbers and identities only), keep the keys read by blocks still
  running. (3) tests/synth_plants/comparisons.py (added in obj/comparisons) is loaded by the generator's plug-in
  loader with --plants all already (no change needed there); it writes plants.comparisons (nfe2l2_level,
  gluco_coactivator_null: genes, tokens, lines, factors), which test_comparisons reads first. (4) tests/retire/
  blocks.tsv: the 27 rows of the deleted tests/test_direction.py leave it (python3 tests/run_tests.py --list-blocks
  --write) in the same change that deletes their entries of tests/retire/comparisons.txt (until then
  test_harness::blocks_inventory FAILs: 223 rows, 196 found; the orphan rule needs the entries while the rows
  exist).
TEST: python3 tests/run_tests.py --seed 0: no RETIRED entry of comparisons left; test_harness::blocks_inventory PASS;
  the truth file's direction section holds no `expected` key.
ANSWER:
