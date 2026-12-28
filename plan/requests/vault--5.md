FROM: vault
TARGET FILE: tahoemap/surfaces.py
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r6
ROUND: 6
ITEM: R13 (run_id of the vault manifest, map stamp, explorer meta), A1 / A6 (label-free identity), contract 5.7
  variant K:options (both sides run with the same options; the option units are compared)
CHANGE: `surfaces.run_id(out)` hashes the stamps' options as written; `--exclude-plates` holds plate labels, so in
  K:options (the variant's label of the base's plate 0) the run_id of every surface differs (vault
  `.tahoemap-manifest.json:run_id`, map `stamp.run_id`, explorer meta) though the runs are the same up to labels.
  Requested: before hashing, replace each plate label in the value of `exclude_plates` (and its legacy alias
  `unreliable_plates`) by the plate key of `atlas/effects/keys/plates.parquet` (plate index), so run_id is label-free.
TEST: `python3 tests/test_invariance.py --to vault --variants K:options`: `vault/.tahoemap-manifest.json:run_id` SAME.
ANSWER: applied in amend-r6 as written. tahoemap/surfaces.py `run_id`: before hashing, the values of the
  stamp options `exclude_plates` and `unreliable_plates` (PLATE_OPTIONS) have each plate label replaced by
  'plate:<index>' of atlas/effects/keys/plates.parquet (exact label, else case-insensitive as effects resolves it;
  'none' / 'no' / '' -> []), sorted (`_plate_keys_value`, `_label_free_options`). Invariance K:options to vault: see
  amendments.md.
