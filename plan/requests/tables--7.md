FROM: tables
TARGET FILE: tests/test_scale.py (`d5_block`: `H.to_status("test_scale::d5_tokens", tc.schema_complete(out))`)
OWNER PACKAGE: harness
STATUS: open
ROUND: 3
ITEM: 80-harness-docs 1.1 (block return values) and 7 (test_scale step 4, `test_scale::d5_tokens`); brief section 4
  (a check's status must say what it found)
CHANGE: `python3 tests/test_scale.py --stages tables --genes 4000` (seed 0, run for review finding TABLES-R1) gives
  `[FAIL] test_scale::d5_tokens -- 2,798 added tokens; schema_complete: FAIL unrecognised first element of type str:
  1 hit(s) in legacy code; 264 files, 256 checked against FileSpecs, 4 converted stages: reference: 8 files of a
  legacy stage; 200 zero-read tokens, 0 without no_reads_in_source []`. `test_contract.schema_complete(out)` returned
  `('LEGACY', '1 hit(s) in legacy code; ...')` (the reference stage is legacy in this round), and `H.to_status` knows
  no 'LEGACY' head, so the block FAILs although every checked file conforms and every zero-read token carries its
  flag. Change: map schema_complete's ('LEGACY', detail) to LEGACY (or to PASS with the detail) in `d5_block`, as
  `test_contract` itself reports it, and keep FAIL for a FAIL head.
TEST: the same command: `test_scale::d5_tokens` is not FAIL while the only finding of schema_complete is a legacy
  stage's files.
ANSWER:
