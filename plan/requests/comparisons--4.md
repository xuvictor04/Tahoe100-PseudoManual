FROM: comparisons
TARGET FILE: tests/make_synthetic_tahoe.py, tests/checks.py, tests/test_fix_back.py, tests/retire/blocks.tsv
OWNER PACKAGE: harness
STATUS: applied in amend-r5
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
ANSWER: amend-r5: (1) tests/checks.py: `direction_checks` (11 blocks), `_table_wide`, `DNA_DAMAGE_5UM`, `NFE2L2_MIN` and
  its call, `nb_direction` (drug-dose lists), the direction VERSION 5 block (`test_direction.v5_checks`) and
  `dt_classes`, `p53_counting` (section 10) and the test_direction part of `package_checks` deleted (16 blocks);
  tests/test_fix_back.py: `_toy_direction`, `baseline_absent`, `coabsent_distance`, `changed_notes` and the output
  check `direction_notes` deleted (4 blocks); docstrings say so. tests/retire/comparisons.txt deleted (its 46 entries
  matched only these blocks and the 27 test_direction rows); the entries of other owners that matched only deleted
  blocks (`until` comparisons, so already ignored) deleted with them: 7 in tests/retire/core.txt, 3 and their comment
  in tests/retire/reference.txt (else `test_harness::retire_entries` FAILs: 10 entries matching 0 blocks).
  tests/retire/README.md no longer lists test_direction.py. (2) tests/make_synthetic_tahoe.py: the `expected` texts of
  the 8 records of the truth's `direction` section deleted (second_wave_truth: top2_poisons, promiscuous_gr_gene,
  kras_g12_selectivity, one_dose_selective, programme, p53_fall_target; ground_truth: nfe2l2_level,
  gluco_coactivator_null); the keys read by blocks and modules still running stay (`source`, `kind`, `sign`, lines,
  partners, targets, genes, drugs, doses, folds; legacy validate reads `expected` with a default ''). (3) no change.
  (4) tests/retire/blocks.tsv rewritten (`run_tests.py --list-blocks --write`): 223 -> 176 rows (47 left: 16 checks,
  4 test_fix_back, 27 test_direction). Consequence in the owner's check: tests/test_harness.py SPEC_CHANGED_KEYS
  adds `direction` (it must equal the e1e107c section with every `expected` removed; generator_unchanged FAILed
  with 'direction' changed before). Check: plan/deliveries/amendments.md, amend-r5.
