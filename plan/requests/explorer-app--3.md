FROM: explorer-app
TARGET FILE: tests/run_tests.py (`retired_status`)
OWNER PACKAGE: harness
STATUS: open
ROUND: 8
ITEM: contract 8.6 (statuses of retired blocks), TESTS-175..-197 (the browser blocks of test_explorer_browser.py are
  retired with replacements in test_explorer_app.py, which SKIP with the reason where no browser is installed)
CHANGE: in `retired_status`, a replacement that ran with status SKIP gives the retired block the status SKIP with
  the detail "replacement <id> is SKIP: <its reason>" (today: FAIL "replacement ... is SKIP"). The browser blocks of
  test_explorer_browser.py themselves SKIP without a browser (run_tests.browser_blocks), so retiring them must not
  turn a machine without a browser from SKIP to FAIL; integration mode keeps a required SKIP a FAIL as for every
  check (contract 8.6).
TEST: `python3 tests/run_tests.py --seed 0` on a machine without Playwright: the test_explorer_browser blocks are SKIP
  (not FAIL); with Playwright they are RETIRED (replacements PASS).
ANSWER:
