FROM: harness
TARGET FILE: tests/retire/contract.txt
OWNER PACKAGE: contract
STATUS: applied in amend-r1
ROUND: 1
ITEM: CORE-11; contract 8.6 (retire entries); request contract--3 item 3 ("once it passes, ask the contract to drop
  the entry")
CHANGE: Delete the entry `test_windows::files	test_contract::in_use_text	-	CORE-11 (the owner harness rewrites the
  text check: plan/requests/contract--3.md)` from tests/retire/contract.txt. The harness rewrote the block's
  FileInUse line to the landed `common.in_use_text` (land repair 1 of harness): it now requires the file name, the
  OS error (`PermissionError`, "being used by another process"), "Excel" among the likely holders and no "review"
  word in the message, so the block passes on the contract's common.py and should run again instead of being
  retired (with until `-` the entry never ends on its own).
TEST: on finalized with harness landed: `python3 tests/test_windows.py` gives files PASS (43 checks, 43 PASS); after
  the entry is deleted, `TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/run_tests.py --seed 0 --only "test_windows::*"`
  gives test_windows::files PASS (not RETIRED) and test_contract::in_use_text still PASS.
ANSWER: applied by the amendment step after round 1 (amend-r1), as the contract's owner action.
  tests/retire/contract.txt: the line `test_windows::files	test_contract::in_use_text	-	CORE-11 ...` deleted; the
  file keeps 2 entries (checks::stage order ..., test_export::basic). Before the change `python3 tests/test_windows.py`
  gave files PASS (43 checks, 43 passed). Checks after the change: plan/deliveries/amendments.md (amend-r1).
