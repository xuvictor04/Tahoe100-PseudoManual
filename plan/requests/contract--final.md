FROM: contract
TARGET FILE: tahoemap/common.py, tahoemap/cli.py, tests/test_contract.py
OWNER PACKAGE: contract
STATUS: open
ROUND: 1
ITEM: 3.7 deprecated names; 2.7 option alias; 7.2 legacy units (none of the contract); CORE-123, CORE-126
CHANGE: In the round-9 amendment step, once every reader has converted:
  1. tahoemap/common.py: delete the names listed in common.DEPRECATED and the dict itself:
     NB_FLAG, NB_TOP, NB_CLEARED, TL_DD, TL_RISE, ARTIFACT_FLAGS, CAVEAT_FLAGS, FLAG_TEXT, has_artifact, Q_ZERO,
     Q_ZERO_TEXT, ALERT, ALERT_ASCII, ARROW, ARROW_ASCII, LEGACY_SIGNS (the arrow and alert entries of
     ASCII_FALLBACK go with it; SIGNS_ASCII stays), cap_keep, marked_names, stable_seed. Each waits for
     explorer-app (the last of their readers to land: atlas_core, direction, direction_view, embed, explorer,
     graph, html_map, query, relations, tables, validate, vault and the review layer use them at round 1).
  2. tahoemap/cli.py: remove the alias --unreliable-plates of --exclude-plates (cli.ALIASES) and its help line
     "alias of --exclude-plates"; test_contract.identifiers then reports no LEGACY hit for it.
  3. tahoemap/cli.py: delete the legacy call table of _run_stage (build, effects and every stage module without
     CONTRACT), legacy_vehicle_record, LEGACY_OPTIONS and the direction entries of ALL_STAGES, STAGE_MODULE and
     common.LEGACY_STAGES once comparisons and every stage module are converted; common.active_stages() then
     equals common.STAGES.
TEST: python3 tests/test_contract.py with TAHOEMAP_INTEGRATION=1: deprecated_unused, legacy_inventory, identifiers and
  stage_order PASS with zero LEGACY.
ANSWER:
