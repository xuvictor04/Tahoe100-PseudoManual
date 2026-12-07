FROM: core
TARGET FILE: tests/test_contract.py (the run-mode check that stamps a toy converted `embed` stage through
  `cli._run_converted`: "removed files recorded in info.removed_unmatched")
OWNER PACKAGE: contract
STATUS: open
ROUND: 2
ITEM: 10-core 2.8 (cli: required inputs of converted input stages, `cli.missing_inputs`); contract 2.5
  (`info.removed_unmatched`, FEASIBILITY-7)
CHANGE: The check runs a toy converted `embed` stage in an empty temporary OUT. Before core landed, no input stage
  of `embed` was converted, so `cli.missing_inputs` returned nothing. With core, `effects` is converted and
  `missing_inputs(a, "embed")` lists `atlas/effects/keys/genes.parquet`; `_run_converted` then calls
  `sys.exit("embed: its input atlas/effects/keys/genes.parquet is missing (stage effects has not written it)")`, and
  the test_contract child exits 1 with no rows: `test_contract::run` FAILs, and `test_contract::stage_order` never
  runs, so the contract retire entries naming it (`checks::stage order ...`, `test_export::basic`) FAIL too.
  Change: patch `cli.missing_inputs` to `lambda a, stage: []` (next to the `stage_module` / `is_converted`
  patches) for the toy call, so the check tests what it names (the removed files recorded in the stamp).
TEST: `python3 tests/run_tests.py --seed 0` after core: `test_contract::run` leaves its rows; `test_contract::stage_order`
  PASS; the two retire entries of tests/retire/contract.txt RETIRED.
ANSWER:
