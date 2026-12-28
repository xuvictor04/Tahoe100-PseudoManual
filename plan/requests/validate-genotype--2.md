FROM: validate-genotype
TARGET FILE: tests/checks.py, tests/test_fix_back.py, tests/test_surfaces.py, tests/test_explorer.py
OWNER PACKAGE: harness
STATUS: applied in amend-r6
ROUND: 6 (amendment step after validate-genotype lands)
ITEM: TESTS-53, -58, -62, -75, -76, -77, -78, -79, -80, -81, -115, -120, -163 (60-validate-genotype 8.5, 9.2)
CHANGE: delete the legacy blocks retired by tests/retire/validate-genotype.txt and every helper only they use
  (checks.py `_validation_checks` keeps its 'report written' check): checks::(a) .. (f), checks::report: sections
  1-10 then Caveats and Files..., checks::section 8: line-selective positive controls..., checks::novel_edges.csv has
  the lineage and read-sharing columns..., checks::section 4 (neighbouring wells)..., checks::sections 1 and 9...,
  checks::(j) TP53 'not recorded' (never 'wild type'), test_fix_back::class_plural, test_fix_back::report_words,
  test_fix_back::report, test_surfaces::validation_full_checks, test_explorer::t_drivers; then delete the entries of
  tests/retire/validate-genotype.txt with them (the file keeps its header comment) and rewrite tests/retire/blocks.tsv
  (`python3 tests/run_tests.py --list-blocks --write`).
TEST: `python3 tests/run_tests.py --seed 0`: no RETIRED entry of package validate-genotype left; no FAIL.
ANSWER: applied in amend-r6 as written. Deleted: tests/checks.py `_validation_checks` (checks (a)-(f),
  'report: sections 1-10 ...', 'section 8: ...', 'novel_edges.csv ...') and its call, `nb_validation` ('section 4
  (neighbouring wells) ...'), `tl_validation` ('sections 1 and 9 ...'), `tp53` ('(j) TP53 ...'); the 'report written'
  check stays. tests/test_fix_back.py `class_plural`, `report_words` and the output check `report` (with their list
  entries and the module docstring's sentences). tests/test_surfaces.py `validation_full_checks` and its entry;
  tests/test_explorer.py `t_drivers` and its entry. tests/retire/validate-genotype.txt: its 17 entries deleted (the
  header kept, one comment line added). Entries of other owners that named only deleted blocks deleted with them
  (else test_harness::retire_entries FAILs, 7 entries matching 0 blocks): core.txt `checks::(f) ...` (until
  validate-genotype) and `test_explorer::t_drivers` (until explorer-data: the block it retired is gone);
  reference.txt the three validate blocks; tables.txt `checks::(j) TP53 ...`, `section 4 ...`, `sections 1 and 9 ...`,
  `section 8 ...`. tests/retire/blocks.tsv rewritten (`run_tests.py --list-blocks --write`): 176 -> 159 rows.
  test_harness: blocks_inventory PASS (159 rows), retire_entries PASS (66 entries, 0 problems). run_tests --seed 0:
  no RETIRED entry of validate-genotype (numbers in plan/deliveries/amendments.md, amend-r6).
