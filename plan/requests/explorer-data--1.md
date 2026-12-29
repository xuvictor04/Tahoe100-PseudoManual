FROM: explorer-data
TARGET FILE: tahoemap/cli.py (LEGACY_OPTIONS `--with-pooled-r`; the explorer branch of the legacy stage call)
OWNER PACKAGE: contract
STATUS: open
ROUND: 8
ITEM: LOOKUPS-EXPLORER-100 (d/pooledr.js deleted; pooled values are float32 in the p/ parts)
CHANGE: delete the legacy option `--with-pooled-r` / `--no-pooled-r` (dest pooled_r, result ("explorer",)) from
  cli.LEGACY_OPTIONS, and the explorer branch of the legacy stage call (`kw = {"site_url": ..., "pooled_r":
  a.pooled_r, ...}` in cli: the converted explorer runs through run_stage and never reads it). The converted explorer
  (VERSION 5) writes no pooled-r helper, so the option changes no output while it is still a RESULT option of the
  explorer (giving it marks the explorer out of date for nothing). The other explorer options (`--with-line-dd`,
  `--data-url`) are declared by schema_parts/explorer_data.py (part options replace the legacy ones of the same
  dest); `--site-url` and `--pages-max-mb` stay as they are.
TEST: test_contract::cli: the parser has no `--with-pooled-r`; `python3 tests/run_tests.py --seed 0`: no FAIL.
ANSWER:
