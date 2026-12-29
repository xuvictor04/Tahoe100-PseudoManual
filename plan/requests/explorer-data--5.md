FROM: explorer-data
TARGET FILE: tahoemap/schema_parts/contract.py (the stamp FileSpec `stages/*.json`: the columns of `info`)
OWNER PACKAGE: contract
STATUS: open
ROUND: 8
ITEM: R13 (the explorer's run id), contract 9 (test_inert min_cells), 5.6 (roles of option-dependent values)
CHANGE: the explorer stamp's `info.run` is surfaces.run_id over the stamps of the stages before it: a hash of every
  stage's options (vehicle by drug keys, plates by keys), so it changes with every option by design; cli.py (stale
  check, line 436) and export.py read it from the stamp. The stamp FileSpec declares `info.*` as statistic, so
  `test_inert::min_cells` (final fixture run of obj/explorer-data) reports one DIFF, `stages/explorer.json info.run`
  ('2a22ae9455b6c215' vs '62c65b1e8a317f00' at --min-cells 1, vs '857690472bf06136' at 100000), beside SAME 245,897,
  OPTION 2,042 and no other difference. Add, before `info.*`:
  `Col("info.run", "string", "option_record", "the explorer's run id (surfaces.run_id over the stamps of the stages
  before it: it follows every option of those stages)", option="*", nullable=True)`.
TEST: `python3 tests/test_inert.py --to explorer --modes min_cells`: PASS (info.run OPTION).
ANSWER:
