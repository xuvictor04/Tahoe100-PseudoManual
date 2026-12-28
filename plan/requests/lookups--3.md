FROM: lookups
TARGET FILE: tahoemap/surfaces.py (`_lines`)
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r7
ROUND: 7
ITEM: R7 (names resolved by `surfaces.resolve`), R10; LOOKUPS-EXPLORER-19 (an unknown line lists the lines)
CHANGE: on a converted output tables/lines.parquet holds both `depmap_id` and the legacy `Cell_ID_DepMap`; `_lines`
  reads both and renames `Cell_ID_DepMap` to `depmap_id`, then merges with the key table, so the line frame holds
  `depmap_id` four times. `resolve(out, "line", name)` reaches `f["depmap_id"]` for any name that is not an exact cell
  name or cell_line_id (an unknown name, a case-folded name such as `hct116`) and raises AttributeError ('DataFrame'
  object has no attribute 'str'): `python -m tahoemap dossier line NOPE --out <fixture OUT>` ends with a traceback
  (exit 1) instead of `no line matches 'NOPE'`. Requested: rename `Cell_ID_DepMap` only when the file has no
  `depmap_id` column (and drop it otherwise), so every column name of the frame is unique. query.py dedups the cached
  frame until then (`query._frame`); the dedup goes when this is applied.
TEST: `python -m tahoemap dossier line NOPE --out <fixture OUT>` exits 1 with `no line matches 'NOPE'`; `dossier line
  hct116` (case folded) builds; `test_surfaces_rules` PASS.
ANSWER: applied in amend-r7 as written. tahoemap/surfaces.py `_lines`: `Cell_ID_DepMap` is renamed to
  `depmap_id` only when the file has no `depmap_id` column, else dropped (and any repeated column name dropped), so
  the line frame holds each column once. TEST on a seed-0 fixture (tables/lines.parquet with both columns):
  `dossier line NOPE` gives `no line matches 'NOPE'`, exit 1 (finalized: AttributeError traceback); `dossier line
  hct116` builds (706 lines). The dedup of query._frame goes with lookups--final.
