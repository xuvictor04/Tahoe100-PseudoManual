FROM: reference
TARGET FILE: tests/test_scale.py (`d5_block`) and tests/test_invariance.py (`schema_complete_after`, variant X)
OWNER PACKAGE: harness
STATUS: applied in amend-r3
ROUND: 3
ITEM: contract 5.7 (X: schema_complete only), 9 item 4 (invariance) and item 6 (D5 at real width), 80-harness-docs 5
  and 7; found by the reference acceptance items 5 (variant X) and 7 (`test_scale --stages reference`)
CHANGE: both functions pass `test_contract.schema_complete(out)` to `H.to_status`. That function returns the
  (status, detail) pair of `test_contract.verdict`, with the status as a string ("PASS", "FAIL", "LEGACY", "SKIP"),
  and `to_status` reads a string first element other than "skip" or "warn" as "unrecognised first element of type
  str": FAIL. So variant X and `test_scale::d5_tokens` FAIL even when schema_complete finds 0 problems
  (`H.to_status("x", ("PASS", "0 problems"))` gives ("FAIL", "unrecognised first element of type str: 0
  problems")). The path is taken from round 3 on, the first round with a converted stage in `SCHEMA_AFTER`.
  Measured (seed 0): `test_invariance.py --to reference --variants X`: "schema_complete: FAIL unrecognised first
  element of type str: 9 problem(s); 254 files, ..."; by-hand test_scale steps (G 62,719, stages build, effects,
  reference): "schema_complete: FAIL unrecognised first element of type str: 6 problem(s); 228 files, ...". (The
  problems themselves are the empty `list<int32>` columns of request `reference--4`.) Change: take the pair's status
  as it is (`st, det = TC.schema_complete(out)`), with LEGACY read as the harness decides for these blocks (not a
  FAIL of the package whose stage is checked), then the zero-read check of `d5_block` as now.
TEST: with a stub `test_contract.schema_complete` returning ("PASS", "0 problems"), `schema_complete_after` gives
  "PASS 0 problems" and variant X is not failed by it, and `d5_block` gives PASS; with ("FAIL", "1 problem(s): x")
  both give FAIL.
ANSWER: New `tests/_helpers.py` `status_pair(block, value, integration)`: test_contract's (status string, detail)
  pair taken as it is (PASS, FAIL, SKIP with a reason, LEGACY; LEGACY a FAIL in integration mode, contract 8.6); any
  other value through `to_status`. `tests/test_scale.py` `d5_block(out, data, ran_converted, integration)` and
  `tests/test_invariance.py` `schema_complete_after(out, stages, integration)` (run_variant passes `a.integration`)
  use it; the zero-read check of `d5_block` as before. Stub test: ("PASS", "0 problems") gives "PASS 0 problems" in
  schema_complete_after and PASS in d5_block; ("FAIL", "1 problem(s): x") FAIL in both; ("LEGACY", ...) LEGACY (FAIL
  in integration mode). `test_invariance.py --to reference` variant X: PASS ("schema_complete: PASS 0 problems; 254
  files"). test_scale itself was not run (it asks 35 GB free for real width).
