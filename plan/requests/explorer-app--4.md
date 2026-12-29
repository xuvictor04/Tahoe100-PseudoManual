FROM: explorer-app
TARGET FILE: tests/run_tests.py (`browser_blocks`) or tests/test_explorer_browser.py (`check`) and
  tests/retire/blocks.tsv
OWNER PACKAGE: harness
STATUS: open
ROUND: 8
ITEM: contract 8.6 (retired blocks are not executed), 70-surfaces 10 (explorer-app retires every block of
  test_explorer_browser.py), TESTS-175..-197
CHANGE: where a browser is installed, `test_explorer_browser.check` runs its set-up before the blocks and reports it
  as the block `test_explorer_browser::setup`, which is not in blocks.tsv and so cannot be retired; the set-up calls
  `tahoemap.explorer.write_app(dir)`, the e1e107c module function that explorer-data replaced by
  `explorer.Builder.write_app` (round 8), so it FAILs (AttributeError) on every machine with Playwright since
  explorer-data landed, whatever the pages are. Either (a) `browser_blocks` does not call `check` when every block of
  the file's inventory is retired (the 17 blocks are, in tests/retire/explorer-app.txt), or (b) the set-up becomes a
  block of blocks.tsv (`test_explorer_browser::setup`, owner explorer-app, as `test_explorer::setup` is for
  explorer-data), which explorer-app then retires to test_explorer_app::browser_links.
TEST: `python3 tests/run_tests.py --seed 0` with Playwright installed: no test_explorer_browser::setup FAIL; the 17
  blocks RETIRED.
ANSWER:
