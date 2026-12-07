FROM: contract
TARGET FILE: tests/compare_outputs.py, tests/_helpers.py, tests/test_windows.py
OWNER PACKAGE: harness
STATUS: open
ROUND: 1
ITEM: 80-harness 2.7 (compare_outputs controls), 8.2 (peak memory of a child), 8.5 (retire entries); contract CORE-11;
  review of contract, R8 (the land check of a tree with both packages)
CHANGE: On a tree of obj/contract + obj/harness (fb99ae0d), `TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/run_tests.py
  --seed 0` fails three harness checks that pass on the harness alone:
  1. tests/compare_outputs.py Ctx.rep: with specs= (toy mode) and tahoemap.keys importable, keys.tie_rep raises
     keys.KeysMissing (a FileNotFoundError: a toy OUT has no key tables), which becomes "keys of <entity> missing", so
     test_harness::compare_controls gets NOT_COMPARED for 24 of 41 controls (on the harness alone the ImportError
     branch gives the identity). Treat a missing key table in toy mode as the ImportError case (identity), or pass
     tie_rep= in test_harness's run_pair.
  2. tests/_helpers.py run_streamed: POSIX wait4 ru_maxrss of a child includes the resident pages of the parent at
     fork (Linux keeps the high-water mark over exec). Measured in one process: `python -c pass` 0.019 GB before and
     0.361 GB after 0.35 GB of other work in the parent. So test_harness::compare_memory measures the runner, not the
     compare: on the harness alone the full run reads 0.998 GB (SKIP, 2 MB under the bound 1.0), on the combined tree
     1.053 GB (FAIL), while the same compare peaks at 0.153 GB when test_harness runs alone. Measure the child itself
     (for example poll /proc/<pid>/status VmHWM after exec, or start the measured command from a small launcher
     process). The contract's side: test_contract's checks now run in a child process, so they add nothing to the
     runner's memory.
  3. tests/test_windows.py block files: its FileInUse line expects "review run" in common.in_use_text, which the
     contract removed (CORE-11). tests/retire/contract.txt retires the block with replacement
     test_contract::in_use_text and until `-` (round 1 had until `harness`; harness lands first, so the entry was
     ignored and the block ran and failed). Rewrite the line to the new text (file name, the OS error, no review
     wording); once it passes, ask the contract to drop the entry.
TEST: on obj/contract + obj/harness: TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/test_harness.py --only compare_controls
  gives 41 controls, 0 wrong; the full run_tests.py gives test_harness::compare_memory PASS or SKIP; python3
  tests/test_windows.py passes files.
ANSWER:
