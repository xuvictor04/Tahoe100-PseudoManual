FROM: explorer-data
TARGET FILE: tahoemap/cli.py (`explorer_status`)
OWNER PACKAGE: contract
STATUS: open
ROUND: 8
ITEM: 70-surfaces 6.2, 6.7 (volumes data_<k>; step G checks), contract 2.5 (the stamp FileSpec declares `info.*` and
  `info.*.*` as statistics)
CHANGE: the converted explorer (VERSION 5) keeps its stamp's `info` within the stamp FileSpec of the contract part
  (two levels, statistics: compared in every variant), so it no longer writes the nested e1e107c keys
  `info.volumes.<name>.{files,bytes}`, `info.complete.<src>.views`, `info.checks.self_check.*`, `info.moves` (records)
  and `info.warnings` (texts) that `cli.explorer_status` reads; the bytes of the volumes depend on label lengths (web:
  keys.js, search shards) and are run facts of `OUT/explorer/manifest.json`. Change `explorer_status(out)` to read:
  the volumes from `OUT/explorer/manifest.json` (`volumes`: name -> [{path, bytes, sha256}]: files and the sum of
  bytes per volume), and from the stamp's info the flat keys `rows_sources` (sources whose rows were checked),
  `rows_short` (parts short of rows, 0 when complete), `self_check_files`, `self_check_of`, `self_check_problems`,
  `n_moves` (the moves themselves: manifest.json `moves`), `n_warnings`, `volume_names`; drop the
  `tables/drug_effects` line (no longer checked: request tables--1). Until then `tahoe status` prints the explorer's
  first line without volumes, "rows: 0 source tables ..." and "size guard: no part moved" (no error).
TEST: `python -m tahoemap status --out <fixture OUT>` prints per volume its files and MB, "rows: N source tables ...
  every row", the self-check counts; test_explorer_rules::assets_refresh still PASS.
ANSWER:
