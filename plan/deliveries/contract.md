# Delivery: package contract (round 1)

Branch `obj/contract`, from `finalized` cfecd526. Contract version 2.0.0.

## Files

Changed (8, the owned list): `tahoemap/__init__.py`, `tahoemap/__main__.py`, `tahoemap/common.py`, `tahoemap/cli.py`,
`tahoe`, `requirements.txt`, `.gitignore`, `.gitattributes`.

Created (11, the owned list): `tahoemap/flags.py`, `tahoemap/data/flags_registry.json`, `tahoemap/schema.py`,
`tahoemap/schema_parts/__init__.py`, `tahoemap/schema_parts/contract.py`, `tahoemap/keys.py`,
`tahoemap/xref_registry.py`, `tests/test_contract.py`, `tests/retire/contract.txt`, `docs/flags.md`,
`docs/contract.md`.

Plan files: `plan/requests/contract--final.md` (standing final request), `plan/requests/contract--1.md` (fix step:
the commit trailer of `plan/tools/wip_save.sh`, plan tooling), `plan/requests/contract--2.md` and `contract--3.md`
(fix step: harness files that fail on a tree with both packages), `plan/reviews/contract.md` (the review with the
responses of the fix step), this file. Deleted: none. No file owned by another package was changed.

## Audit items (59) and how each was done

| item | done in | test |
|---|---|---|
| CORE-01 | `common.STAGES` (new order), `NUMERIC_STAGES`, `XREF_STAGES`, `SURFACE_STAGES`, `active_stages()` with the three substitutions of 2.1, `legacy_substitutions()`; layout comment rewritten | `test_contract::stage_order` |
| CORE-02 | `flags.py` (registry, entry, ids, configure, mode, thresholds_mode, threshold, thresholds_in_effect, mask, write, read_mask, read_set, ids_column, render, doc_markdown, file_specs, registry_record); `data/flags_registry.json` header (format 1, sources, storage_dense_max 268435456, flags []) | `flags_registry`, `flags_doc`, `flags_random_blocks` |
| CORE-03 | `has_artifact` kept only in `common.DEPRECATED`; converted modules may not use it | `ft_scan`, `deprecated_unused` |
| CORE-06 | `common.log10_p_from_z`, `bh_log10` (about 20 B/test at its peak), `bh_bytes` (its memory for `need()`), `q_from_log10`, `fmt_q(log10_q=...)`, `fmt_num`; `Q_ZERO` deprecated | `signatures`, `bh_memory` |
| CORE-07 | `ARROW`, `ARROW_ASCII` and the other names of 3.7 in `common.DEPRECATED`; converted modules (comparisons once written) checked | `deprecated_unused` |
| CORE-10 | `keys.label_free_seed` (literal purpose, int parts only; TypeError otherwise); `stable_seed` deprecated | `seeds`, `keys` (g) |
| CORE-11 | `common.in_use_text` without review wording; `lock_state` docstring names only `OUT/.pipeline.lock` | `in_use_text` |
| CORE-13 | `common.write_json` strict: numpy scalars and arrays, tuples, paths, dates converted; NaN and infinities to null (`allow_nan=False`); TypeError naming the key path | `write_json` |
| CORE-14 | `common.Dims`, `dims_of`, `dims_from_build`, `chunk_size` (`TAHOEMAP_TEST_CHUNKS`), `Need`, `mem_need`, `disk_need`, `stage_cleanup`, `free_disk_bytes`, `memory_gb_default`, `peak_rss_mb`, `open_array` / `BlockWriter`, `write_array`, `write_table`, `PartWriter`, `read_rows` | `signatures`, `preflight_peak` |
| CORE-16 | `common.vehicle_rule`, `is_vehicle`, `vehicle_record`, `VehicleError`; `--vehicle`; stamps carry `vehicle` | `vehicle`, `stamps` |
| CORE-17 | one definition: thresholds only in the registry, read through `flags.threshold` inside FLAG_FUNCTIONS; parameters as `schema.Param`; `common.stage_records(stage)` writes the `parameters` and `flag_thresholds` records of 3.1.10 | `one_definition`, `ft_scan` |
| CORE-107 | `cli.stage_version` (legacy build/effects: `atlas_core.EFFECTS_VERSION`; converted: module VERSION); `adopt_reused` stamps the build only | `cli` (reuse case) |
| CORE-123 | review command, options and help removed from `cli.py`; `duplicate` wording neutral | `deleted`, `cli` |
| CORE-124 | the vault/map review-fingerprint rule removed from `cli.stage_state` | `cli` |
| CORE-125 | `cli.HARDLINK_DIRS` computed from the numeric folders of `active_stages()`; `STAGE_MODULE` maps comparisons to `comparisons` | `stage_order` |
| CORE-126 | `--exclude-plates` (alias `--unreliable-plates`, help "alias of --exclude-plates"); `atlas_args` passes it as `unreliable_plates` while effects is legacy; `--min-cells` default None (registry value) | `cli`, `identifiers` (alias LEGACY) |
| CORE-131 | `--vehicle`, `--with-suite-lists`, `--with-tahoe-de`, `--xref-parts`, `--memory-gb`, `--skip` with RESULT / RECORDED declarations; parser choices `STAGES` plus `direction` | `cli` |
| CORE-133 | `run_options.json` remembered options kept; every stamp records every RESULT and RECORDED option in force | `stamps` |
| CORE-134 | `LOOKUP_DONE` and `os._exit(0)` kept | `lookups_write_nothing` |
| CORE-138, 139, 140 | launcher: `tahoe review`, `cmd_review`, `review_lock_pid`, `job_is_review`, `not_a_key`, the key handling and the review branches of log / stop / status deleted | `cli` (launcher), `deleted` |
| CORE-141 | `tahoe test` runs `tests/run_tests.py` only | `cli` (launcher) |
| CORE-142 | launcher help without the review command or verdict words | `cli`, `numeric_clean` (launcher text) |
| CORE-144 | `tahoe update [--force]`: branch, incoming commits, gate file `plan/deliveries/integration.md` must start `STATUS: PASS` on `finalized` | `cli` (temporary git repositories: refused, then pulled) |
| CORE-145 | unknown launcher commands passed to `python -m tahoemap`; help lists the stages from `common.active_stages()` | `cli` (launcher) |
| TABLES-112 | `flags.render` (KeyError, TypeError for text); `FLAG_TEXT` deprecated | `flags_registry` |
| TABLES-113 | ft_scan forbids flag-unit reads in converted stage modules outside FLAG_FUNCTIONS / FLAG_UNIT_WRITERS | `ft_scan` |
| TABLES-114 | numeric modules name no reference/xref path, by literal or through `common.REFERENCE_STAGE`, `XREF_STAGE(S)`, `REFERENCE_CACHE`, `cache_folder` or `xref_registry.read` | `numeric_tree` (10 negative controls); `numeric_beside_xref` (runs once a numeric stage after effects is converted and `tests/compare_outputs.py` exists) |
| DIRECTION-109 | every top-level file and every file of a converted stage must match one FileSpec; tables, arrays and JSON keys checked | `schema_complete` |
| VALIDATE-REFERENCE-04 | `xref_registry.XrefUse`, `read()` with `UnregisteredRead` | `xref_uses` |
| VALIDATE-REFERENCE-105 | `write_json` writes NaN / inf as null; stamp keys declared nullable | `write_json`, `schema_complete` |
| VAULT-30, MAP-119 | review fingerprint stale rule removed from cli | `cli` |
| LOOKUPS-EXPLORER-04, 38, 122, 154 | `schema.Param`, `schema.param`, `parameters_record`, `common.parameters` | `one_definition` (JS part once explorer-app lands) |
| LOOKUPS-EXPLORER-78 | the registry is the flag dictionary | `flags_registry` |
| LOOKUPS-EXPLORER-102 | flag ids in outputs must be registry ids | `flags_in_outputs` |
| LOOKUPS-EXPLORER-114 | `common.CITATION` | `signatures` (name) |
| LOOKUPS-EXPLORER-214 | `links.data_path` against `EXPLORER_PATHS` for every kind, `d/paths.js` against the record, the JS files without path patterns of their own; runs once explorer-data lands (the JS part once explorer-app lands); 2 negative controls always | `explorer_paths` |
| REVIEW-DATA-DOCS-147, 160 | suite lists off by default: no file of a `when="with_suite_lists"` FileSpec, no filled suite-list unit, no suite-list flag in a default run; legacy readers of `control_sets.json`, `drug_classes.json` and the name patterns named with their outputs (LEGACY); `--from xref --with-suite-lists` on a copy once xref exists | `lists_off_on`, `lists_off_on:code`, `lists_off_on:with_suite_lists` |
| REVIEW-DATA-DOCS-180 | `common.cap_rows`, `k_of_n`; `cap_keep` deprecated | `signatures`, `ft_scan` |
| REVIEW-DATA-DOCS-302 | `keys.top_k` with `n_tied_beyond` | `keys` (f) |
| REVIEW-DATA-DOCS-376 | cli's review command, options and import removed | `deleted` |
| REVIEW-DATA-DOCS-380 | `cli.cmd_dossier` imports `tahoemap.surfaces` when it exists, else "dossier: surfaces module not available" | `imports_resolve` |
| TESTS-25, 50 | registry checks replace the old ARTIFACT_FLAGS / code-flags assertions | `flags_registry` |
| TESTS-49 | `ft_scan` over every module (any spelling: aliases, attribute reads called or not, `importlib` / `__import__` / `sys.modules`, `getattr`, `vars`, `.thresholds` of a registry entry or a name bound from one); 19 negative controls inside the check | `ft_scan` |
| TESTS-67 | stage order checked against 2.1; checks.py stage-order block retired | `stage_order`; retire entry |
| TESTS-139, 145, 157 | `flags.render` is the one text source; the old blocks are retired by vault, map and explorer-data (their packages) | `flags_registry` |
| TESTS-202 | README stage order follows `common.STAGES`; `test_export::basic` retired until explorer-data | `stage_order`; retire entry |
| REFERENCE-XREF-N01 | `FileSpec.row_rule` (`schema.ROW_RULE_XREF` or a LabelRule name) | `schema` |
| REFERENCE-XREF-N15 | `cache:<file>` disk keys summed apart, `common.cache_folder`, `REFERENCE_CACHE`; the opaque kind `bin` in `schema.KINDS` | `preflight_peak`, `schema` |
| HARNESS-DOCS-N09 | FileSpecs for every top-level OUT file cli and the launcher write (`run.log`, `console.log`, `console.log.prev`, `download.log`, `.not_tahoe_input`, `.job.pid`, `.pipeline.lock`, `run_options.json`, `stages/*.json`, `atlas/reused_from.json`, `duplicated_from.json`) | `schema`, `schema_complete` |

## Contract parts added (`tahoemap/schema_parts/contract.py`)

- FileSpecs (19): the 8 key tables of 3.3.7 (`atlas/effects/keys/*.parquet`, stage effects, written by core), the
  stamp `stages/*.json` (2.5 key paths and roles; `info.flag_thresholds.*.*` role flag_record), `run_options.json`, `run.log`, `console.log`, `console.log.prev`,
  `download.log`, `.not_tahoe_input`, `.job.pid`, `.pipeline.lock`, `atlas/reused_from.json` (when `reuse_atlas`),
  `duplicated_from.json`.
- Axes (10): gene, well, line, dd, drug, plate, vp, profile, slot (96), lane (2). Entities (8): gene, line, plate,
  well, drug, dd, vp, profile.
- Options: the global options of 2.7 live in `cli.GLOBAL_OPTIONS`; the e1e107c stage options in
  `cli.LEGACY_OPTIONS` (review group removed). Flags: none (the registry header only). Params, commands, xref records,
  label rules: none. `SOURCE_IDENTIFIERS`: `truststore` (a package name in `common.CERT_HINT`) and the
  `Driver_*` source column names.

## Retire entries (`tests/retire/contract.txt`)

| block | replacement | until | reason |
|---|---|---|---|
| `checks::stage order: reference right after tensor; without it every later stage runs again (tables reads its drug annotations)` | `test_contract::stage_order` | - | TESTS-67 |
| `test_export::basic` (README rows and stage order from the old STAGES) | `test_contract::stage_order` | explorer-data | TESTS-202 |
| `test_windows::files` (expects "review run" in the FileInUse text) | `test_contract::in_use_text` | - | CORE-11; the owner (harness) rewrites the line: `plan/requests/contract--3.md`; entry deleted by the amendment step amend-r1 (`plan/requests/harness--1.md`) |

## Deprecated names kept (`common.DEPRECATED`)

`NB_FLAG`, `NB_TOP`, `NB_CLEARED`, `TL_DD`, `TL_RISE`, `ARTIFACT_FLAGS`, `CAVEAT_FLAGS`, `FLAG_TEXT`, `has_artifact`,
`Q_ZERO`, `Q_ZERO_TEXT`, `ALERT`, `ALERT_ASCII`, `ARROW`, `ARROW_ASCII`, `LEGACY_SIGNS`, `cap_keep`, `marked_names`,
`stable_seed`: each waits for explorer-app (the last reader to land; 464 uses in 13 legacy modules at round 1). The
standing request `plan/requests/contract--final.md` deletes them, the `--unreliable-plates` alias and the legacy call
table in round 9.

## Legacy units kept

None (the contract writes no stage file).

## Test results (TAHOEMAP_TEST_MEMORY_GB=6)

Fix step, at the head of `obj/contract` (W = the fix step's work folder, outside the repository):

| run | result |
|---|---|
| `python3 tests/test_contract.py --static` | 29 checks: PASS 20, LEGACY 9, FAIL 0, SKIP 0 |
| `python3 tests/test_contract.py --workdir W/tc_fix` (fresh synthetic data, seed 0; pipeline 0.8 min with `--memory-gb 6`) | 43 checks: PASS 23, SKIP 6, LEGACY 14, FAIL 0 |
| `python3 tests/test_contract.py --out W/run_fix/out_seed0` (the run of run_tests below) | 43 checks: PASS 23, SKIP 6, LEGACY 14, FAIL 0 |
| `python3 tests/run_tests.py --seed 0` (the legacy runner of this tree; pipeline 0.9 min) | 167 passed, 9 warnings, 1 failed: the `checks` stage-order block, retired above (TESTS-67; the legacy runner does not read `tests/retire/`); the 9 warnings are the browser checks without Playwright and one validate warning, as at cfecd526 (168 passed, 9 warnings, 0 failed there) |
| the harness runner on `obj/contract` + `obj/harness` fb99ae0d, with the setup change of `contract--2.md` as a scratch patch: `python3 tests/run_tests.py --seed 0` (226 s) | 269 PASS, 3 FAIL, 37 SKIP, 1 WARN, 14 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. The 3 retire entries are RETIRED (their replacements `test_contract::stage_order` and `in_use_text` PASS). test_contract: PASS 23, SKIP 6, LEGACY 14, FAIL 0. The 3 FAILs are harness checks: `test_surfaces::lookup_wave3_checks` (fails on harness alone too), `test_harness::compare_controls` and `compare_memory` (`contract--3.md`) |
| the same runner on `obj/harness` alone (for comparison) | 250 PASS, 1 FAIL (`lookup_wave3_checks`), 32 SKIP, 1 WARN; `compare_memory` SKIP at 0.998 GB (bound 1.0) |
| `python3 tests/test_windows.py` | 48 checks, 1 failed: `files` (retired above, CORE-11) |
| `python3 tests/test_export.py --out W/run_fix/out_seed0` | 71 checks, 2 failed, both README lines of `basic` (retired above, TESTS-202) |
| `python3 tests/test_port.py` | PASS (2 of 2) |
| `python3 tests/test_direction.py --no-scale` | 58 passed, 0 failed |
| `python3 tests/test_review.py` | fails: the API client package is absent (D3; not run by run_tests; surfaces-base deletes the file) |
| invariance, inert, scale | DEFERRED: `tests/test_invariance.py`, `test_inert.py`, `test_scale.py` come with the harness; the contract owns no stage, so nothing of its own is measured (HD-C10) |

LEGACY of test_contract (counted; each names files or modules of packages not landed): `numeric_tree` (atlas_core 4,
embed 2, relations 13, tables 18, tlib 17 problems), `seeds` (25 `stable_seed` calls in legacy modules), `deleted`
(4 paths, 7 files naming the API client: owners vault, surfaces-base, docs), `line_length` (atlas_core, html_map,
tests/tahoe_meta_snapshot.py, tools/port_from_old.py), `no_model_names` (20 files of docs, vault, core and the
review layer), `deprecated_unused` (464 uses in 13 legacy modules), `legacy_inventory` (29 legacy modules, 3
substitutions, 19 deprecated names), `numeric_clean:code` (the e1e107c values of deprecated names in `common.py`),
`lists_off_on:code` (11 legacy readers of the suite lists), and on the run `schema_complete`, `flags_in_outputs`,
`numeric_clean`, `identifiers:output` (files of legacy stages; `info.*` keys of legacy stamps), `lists_off_on` (the
suite-list files the legacy validate stage writes: `control_sets.csv` 41 rows, `line_controls.csv` 42 and four more).
SKIP, each while its input does not exist: `twins` (no stage of `TWIN_NAMES` converted: core, space, comparisons),
`keys:output` (effects not converted: no key tables), `xref_writes` and `lists_off_on:with_suite_lists` (no
`tahoemap/xref.py`), `numeric_beside_xref` (no numeric stage after effects converted, or no
`tests/compare_outputs.py`), `explorer_paths` (explorer-data not landed; its 2 negative controls run always).

Measured times: `test_contract --static` 19 s; the output checks on a fixture run 9 s (the seven look-ups 6 s);
the fixture pipeline 0.8 to 0.9 min.

## need() at REAL_DIMS

The contract owns no stage: no `need()`. `common.REAL_DIMS = Dims(G=62713, N=1344, L=50, D=1132, DR=380, P=14,
NP=67200, VP=42, K=64)`.

## Open requests filed

- `plan/requests/contract--1.md` (plan tooling, `plan/tools/wip_save.sh`): no model-naming trailer in WIP, land and
  amendment commits (review R9).
- `plan/requests/contract--2.md` (harness, `tests/test_export.py`, `tests/_helpers.py`): the first export moves into
  the session setup, so the blocks after the retired `basic` run; a SystemExit in a block is that block's FAIL.
- `plan/requests/contract--3.md` (harness, `tests/compare_outputs.py`, `tests/_helpers.py`, `tests/test_windows.py`):
  toy compares treat a missing key table as identity; the peak RSS of a child is measured without the runner's
  pages; the `files` FileInUse line follows CORE-11.
- Standing: `plan/requests/contract--final.md` (STATUS open until round 9).

## Decisions and known limits

- Land order (review R8): contract lands after harness, or in the same land step. Only the harness's
  `tests/run_tests.py` applies `tests/retire/contract.txt`; the legacy runner of `finalized` does not, and its
  `checks` stage-order block fails on the new `common.STAGES` (TESTS-67). The land check 8.5 step 2 is therefore run
  with the harness runner (results above). On that tree the contract's checks and its 3 retire entries pass; the run
  is clean once the harness answers `contract--2.md` (test_export setup) and `contract--3.md` (compare_outputs toy
  keys, child peak RSS); `lookup_wave3_checks` fails on harness alone too.
- `test_contract.run(ctx)` runs the checks in a child process (`--json`; its log in `<workdir>/contract/`) and returns
  Results of the runner's own `_helpers` module (`sys.modules["_helpers"]`), block `test_contract::<check>`; tuples
  while the harness is absent. Round 1 returned Results of a second module object (`from tests import _helpers`)
  with the block id in the `test` field: the harness runner counted 41 "unrecognised item" FAILs and the retire
  entries naming `test_contract::stage_order` failed as "did not run". Checked by `runner_items`.
- Retire `until`: an entry is ignored once its `until` package has landed, so `until` must name a package of a later
  round than the contract (`retire_entries`, rounds from `plan/spec/packages.json`). `test_windows::files` had `until
  harness` (round 1, lands first): it is now `-`.
- Flag thresholds in `info.json` (review R1; 3.1.10 against 4.7): the record of 3.1.10 is the one threshold read
  allowed outside FLAG_FUNCTIONS: `common.stage_records(stage)` (in the ft_scan allow list), or
  `flags.thresholds_in_effect(stage)` assigned straight to a `"flag_thresholds"` key (the spelling of the area specs).
  Reading a threshold back out of such a record in a stage module is an ft_scan hit.
- `xref_writes` counts the stamps of later stages that cli clears before it runs xref (their inputs changed) as
  removals, not as writes; any other change outside `xref/` and `stages/xref.json` fails.
- The checks that rerun stages (`xref_writes`, `numeric_beside_xref`, `lists_off_on:with_suite_lists`) copy OUT into
  a temporary folder (under `$TAHOEMAP_TEST_WORKDIR` when set) and take the data, cache and truth paths from the first
  command line in `OUT/run.log`.
- Commit messages (review R9): the branch's commits were reworded without the model-naming trailer; the trailer of
  `plan/tools/wip_save.sh` is the subject of `plan/requests/contract--1.md`.

- `SIGNATURES` pins `str(inspect.signature(f))` of the implementation (101 functions, 70 names).
  `keys.line_keys`, `well_keys`, `dd_keys` and `vp_keys` take optional trailing parameters beyond the spec's list
  (`n_cells`, `plate_tie_size`, `drug_tie_first`): they carry the tie inputs of 3.3.4 (`well_plate_tied`,
  `vp_plate_tied`, `dd_drug_tied`, `half`) and the `n_cells` statistic; the spec's positional calls work unchanged.
- `ft_scan` allow list: `cli._run_converted` (`flags.configure`) and `schema.readme` (the "Flag thresholds in effect"
  section that 5.8 requires; it is flag text by `flag_text_marks`).
- Legacy effects: its stamp's `vehicle` is the rule that module applies (labels starting with `DMSO`, over the
  labels of `atlas/sample_map.csv`); with `--vehicle` given, cli logs that the option takes effect once core converts
  effects. Later stamps copy the effects record.
- `stamp_stage` `inputs`: a `STAGE_READS` stage replaced by its legacy stage (comparisons by direction) is read under
  the legacy name.
- Launcher: `abs_paths` was removed with `cmd_review` (its only caller); `duplicate --repo` keeps its absolute path
  through `cmd_duplicate`'s own loop, as at e1e107c (CORE-139's intent).
- `docs/flags.md` names the part docs by the rule `docs/flags/<package>.md`, so a package adding a registry part needs
  no request to edit a contract file; `flags_doc` checks every part doc and that the folder holds no other file.
- `lookups_write_nothing`: the read-only-copy pass gives no information when the tests run as root (file permissions
  do not bind root); the check then compares the manifest (path, size, mtime) of OUT and of an empty working folder
  before and after the look-ups. `dossier` and `--json` cases join once surfaces-base lands.
- `tahoemap/__init__.py` and `__main__.py` define `CONTRACT` (contract-owned files under the strict checks).
- `test_review.py` (not run by `run_tests.py`) fails at round 1 because the API client package is not installed and no
  longer in `requirements.txt` (D3); surfaces-base deletes the file.
- The legacy `export.py` (explorer-data) lists the README stage rows from `common.STAGES`: until explorer-data
  converts it, an export README shows `comparisons` and `xref` without stamps and no `direction` row
  (`test_export::basic`, retired until explorer-data).
- Invariance, inert and scale tests (`tests/test_invariance.py`, `test_inert.py`, `test_scale.py`) belong to the
  harness and do not exist yet; the contract owns no stage, so they have nothing of its own to measure (HD-C10).

## Review responses (`plan/reviews/contract.md`, details there)

- R1 (ft_scan against the 3.1.10 record) - fixed: `common.stage_records(stage)` (allow-listed) and
  `flags.thresholds_in_effect(stage)` straight into a `"flag_thresholds"` record are the allowed spellings; any other
  use, or a threshold read back out of a record, is a hit (`ft_scan` controls 14, 16-19). STAMP FileSpec declares
  `info.flag_thresholds.*.*` as a flag record.
- R2 (ft_scan misses attribute and import-alias reads) - fixed: `FlagsRefs` / `ft_scan_tree` resolve every spelling;
  19 negative controls inside `ft_scan`; the review's probe gives 4 hits (was 0).
- R3 (numeric_tree misses `common`'s named constants) - fixed: `xref_registry.scan_module_source` charges
  `XREF_NAMES` and `xref_registry.read`; 10 negative controls inside `numeric_tree`; the probe gives 2 problems
  (was 0).
- R4 (four stub checks) - fixed: `xref_writes`, `numeric_beside_xref`, `lists_off_on:with_suite_lists`,
  `explorer_paths` compute their result once their input exists (PASS and FAIL shown on toy stages); SKIP names the
  precondition.
- R5 (lists_off_on passes beside legacy suite-list outputs) - fixed: legacy readers and the files they write are
  LEGACY (11 readers; validate's six files named); converted readers outside the gated ones and suite-list files,
  units or flags in a default run FAIL; static `lists_off_on:code`.
- R6 (docs call suite lists "published") - fixed: `docs/flags.md` and `docs/contract.md` reworded; `flags_doc` fails
  on the old wording (2 problems on the round-1 docs).
- R7 (bh_log10 64 B/test, undocumented) - fixed: about 19.5 B/test, bit-identical results; `common.bh_bytes` for
  `need()`; static `bh_memory`.
- R8 (land check fails if the contract lands before the harness) - fixed in the delivery (land order: after the
  harness) and verified with the harness runner on both packages; that run found two contract defects, fixed
  (`runner_items`, `retire_entries`), and harness interactions, filed (`contract--2.md`, `contract--3.md`).
- R9 (model names in commit trailers) - fixed for the branch (reworded, 0 matches); the tool's trailer is
  `contract--1.md`.
