FROM: contract
TARGET FILE: tests/test_export.py, tests/_helpers.py
OWNER PACKAGE: harness
STATUS: open
ROUND: 1
ITEM: contract 8.6 (a retired block is not executed), 8.5 step 2; tests/retire/contract.txt entry test_export::basic
  (TESTS-202, until explorer-data); review of contract, R8
CHANGE: With contract's retire entry for test_export::basic, the harness runner does not execute block basic, but
  basic also makes the shared first export (WORKDIR/export_test/dest with RUN_REPORT.md) that the blocks review_copy,
  refusals and force use. On a tree of obj/contract + obj/harness (fb99ae0d), `run_tests.py --seed 0 --only
  "test_export::*"` gives review_copy FAIL (dest/README.md missing), refusals FAIL (a non-empty DEST without --force
  is refused), then force raises SystemExit ("export --include: .../export_test/RUN_REPORT.md does not exist"), which
  ends the runner with exit 1 and no summary. With the entry removed the same blocks pass (basic FAILs on its two
  README lines only, the retired ones); on harness alone they pass.
  1. tests/test_export.py block_session: make the first export (RUN_REPORT.md written, X.export(out, dest,
     include=[RUN_REPORT.md])) part of the session setup, before the blocks, so each block runs without basic;
     basic then only checks that export.
  2. tests/_helpers.py run_block (and the runner's in-process calls): a SystemExit raised inside a block is a FAIL of
     that block (its message as detail), not the end of the run.
TEST: on obj/contract + obj/harness: TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/run_tests.py --seed 0 --only
  "test_export::*" gives test_export::basic RETIRED_PENDING (or RETIRED once test_contract::stage_order ran) and the
  other test_export blocks PASS; the full run prints its summary.
NOTE: in the same combined run, test_surfaces::lookup_wave3_checks FAILs ('similar (no signature)': False) with the
  harness's tests/test_surfaces.py; the contract tree's e1e107c test_surfaces.py passes on the same output, and the
  harness-only tree's test_surfaces.py fails on it too (so not caused by contract; for the harness's own check).
ANSWER:
