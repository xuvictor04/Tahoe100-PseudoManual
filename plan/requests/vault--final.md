FROM: vault
TARGET FILE: tahoemap/vault.py
OWNER PACKAGE: vault
STATUS: open
ROUND: 6
ITEM: contract 7.2 (import compatibility), 70-surfaces 12.2 (vault.review_fingerprint deleted once no reader is left),
  VAULT-29, MAP-05, MAP-119
CHANGE: in round 9, delete `vault.DEPRECATED` and `vault.__getattr__` with the neutral values they serve:
  review_fingerprint, review_connections, verdict_label (read by the legacy html_map until map lands; `_no_review`,
  `_no_review_rows`, `_no_review_label`) and DIR_NOTE, DIR_NOT_RUN, direction_positions, N_DIRECTION, cap_keep,
  value_marks, after_value, N_SIMILAR, fdmso, LK (read only by the legacy test blocks tests/retire/vault.txt retires,
  in tests/checks.py vault_direction, test_fix_back value_marks, test_surfaces vault_wave3_checks and
  vault_nosite_checks; deleted by harness--final; `_empty_text`, `_no_positions`, `_all_rows`).
TEST: `python3 tests/test_contract.py --static --only deprecated_unused,imports_resolve,legacy_inventory`: no vault
  DEPRECATED name.
ANSWER:
