FROM: explorer-data
TARGET FILE: tests/test_export.py (blocks `too_large`, `explorer_export`, `explorer_command_line`, `publish_end_to_end`,
  `publish_ps1_end_to_end`)
OWNER PACKAGE: harness
STATUS: open
ROUND: 8
ITEM: 70-surfaces 6.2, 6.8 (volumes data_<k>, repositories <repo>-data-<k>), 70-surfaces 14 TESTS-206 and TESTS-207
  (KEEP: test_export.py:328-367, 650-655, 713-717, 774), contract 8.6 (a retired block's replacement implements its
  checks; review ED-R9)
CHANGE: the five blocks read the e1e107c single data folder (`DEST/data`, repository `<repo>-data`, `d/hosts.js`
  key `data`); with the volumes they fail and are retired in tests/retire/explorer-data.txt, their checks run in
  tests/test_explorer_rules.py (export_lists, release_assets, explorer_command_line, publish_end_to_end and
  publish_ps1_end_to_end: two data volumes, publish.sh run twice against local bare repositories, the refs checked).
  Convert the blocks to the volume layout so the KEEP lines of TESTS-206 and -207 run again in test_export.py: the
  data folders `DEST/data_<k>` (export.FOLDER), the repositories `<repo>` + `export.DATA_REPO[volume]`
  (`links.data_repo`), the remotes of publish.sh / publish.ps1 per volume (`push_data <volume> <remote> ...`), hosts
  by volume name in `d/hosts.js` (`{"hosts": {"web": ..., "data_1": ...}}`), `--pin-data VOLUME=SHA`. Then the five
  retire entries can be removed.
TEST: `python3 tests/test_export.py` on the seed-0 OUT with its explorer: the five blocks PASS (publish_ps1 SKIP
  without PowerShell).
ANSWER:
