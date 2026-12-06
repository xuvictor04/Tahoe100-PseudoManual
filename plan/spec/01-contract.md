# 01 - The contract (version 2.0.0)

The foundation every package of the objectivity plan builds on. Base: commit e1e107c plus `plan/` (the pre-plan code).
Inputs: `plan/brief.md` (binding requests, D1-D5, A1-A6, design 3.1-3.8, lessons 4) and the ten audits in
`plan/spec/audit/`. This file fixes: the testable rules (section 1), stages, layout and CLI (section 2), the contract
module APIs (section 3), the flag registry (section 4), the schema and the comparison rules (section 5), the parts
mechanism that lets each package extend the contract without editing contract files (section 6), the packages, rounds
and file owners (section 7), the protocol (section 8), the common acceptance checks (section 9) and the dispositions
of the 49 audit items routed to the contract (section 10).

Revision: this file includes the contract changes the area writers asked for (10-core 11.1-11.11, 20-tables C1-C6,
30-space CS1-CS7, 40-comparisons C1-C2, 50-reference-xref RX-C1..RX-C10, 60-validate-genotype CV1-CV5, 70-surfaces
S1-S6, 80-harness-docs HD-C1..HD-C12) and the critique findings of `plan/spec/critique/`. Each change is listed with
its place in `plan/spec/90-critique-changes.md`; the ids are cited at the places they apply ("(core 11.2)", "(CS6)",
"(FEASIBILITY-5)"). The area files no longer request these changes; they cite this file.

Words used with one meaning throughout:
- OUT: the output folder of a run. Paths written `a/b.parquet` are relative to OUT, with `/` separators.
- converted module: a module of `tahoemap/` that defines `CONTRACT = "2.0.0"` at module level. A module without it is
  a legacy module (pre-plan code still in place). Strict contract checks apply to converted modules; legacy modules are
  counted and reported (status LEGACY) until the integration round, which requires zero.
- landed package: a package whose marker file `tahoemap/schema_parts/<pkg_module>.py` exists (section 6.1).
- part file: a file a package owns that extends a contract registry (schema part, flag part, retire file, plant
  file, flag doc). The contract merges parts; it never needs editing for them.
- status words of every check: PASS, FAIL, SKIP, LEGACY, RETIRED, RETIRED_PENDING (section 8.6). Every check text
  states its counts by status.

---------------------------------------------------------------------------------------------------------------------

## 1. The rules as tests

Each rule is a statement, the test that checks it, what the test compares, and the tolerance. Test file names are
those of section 7. "Numeric outputs" = every file under `atlas/`, `tensor/`, `tables/`, `embed/`, `relations/`,
`graph/`, `comparisons/` (the numeric stages, section 2.1). The comparison machinery is section 5.6.

### 1.1 Tolerances (one definition, used by every comparison)

- Integer, bool, string, key, label (after mapping), design and flag-id values: exact equality.
- float64, float32: `|a - b| <= RTOL * max(|a|, |b|)` or `|a - b| <= ATOL_FRAC * s`, with `RTOL = 1e-6`,
  `ATOL_FRAC = 1e-6`, and `s` = the 99th percentile of the finite `|values|` of that column or array in the base run
  (`s = 1.0` when every value is 0 or the unit has no finite value).
- float16: the same rule with `RTOL = ATOL_FRAC = 2 ** -10` (one float16 unit in the last place).
- NaN equals NaN; +inf equals +inf; -inf equals -inf; NaN never equals a number.
- Numbers inside text (Markdown, HTML, JS text, README rows): equal when they differ by at most one unit in the last
  printed digit; all other characters exact after label mapping (5.6.4).
- Every comparison also records `max_rel_diff` and `n_bit_identical` per unit; reports print them. Bit-identity is
  expected where order of arithmetic is unchanged (same chunking, same platform), but only the tolerance decides PASS.

### 1.2 A1 - numbers depend only on counts and the experimental design

- Statement: no name, annotation, name pattern, curated list or label order influences any number. Design = which well
  holds which line, drug, dose (concentration) and plate, the well's slot, and the vehicle identity (D4).
- Test: `tests/test_invariance.py`, variants R, N, K, P, D, S (definitions in 5.7), each run `--to <stage>` beside a
  base run of the same synthetic data. Compared: every file of every converted stage up to `<stage>`, by
  `tests/compare_outputs.py` with the variant's relabel map. Pass: zero DIFF, MISSING, EXTRA, NOT_COMPARED units in
  numeric outputs; xref and surface units as in the variant table (5.7).
- Static part: `test_contract.numeric_tree` (3.5): converted numeric modules import no annotation module and name no
  cross-reference path, data file or source annotation column.

### 1.3 A2 - cross-references only after the numbers, through the registry

- Statement: gene annotations, ChEMBL targets and mechanisms, genotype, published gene lists and suite lists are read
  only by the `reference` and `xref` stages and by registered consumers (validate, surfaces), never by a numeric stage.
- Tests: `test_contract.numeric_tree` (static), `test_contract.numeric_beside_xref` (a copy of a finished fixture run
  with `reference/` and `xref/` present reruns `--from tables --to comparisons`; every numeric output equals the
  original: compare_outputs mode `same`, run facts excluded), `test_invariance` variant X (reference cache emptied and
  `--with-suite-lists` on: numeric outputs identical), `test_contract.xref_writes` (running the `xref` stage on a copy
  changes only files under `xref/` and `stages/xref.json`: file list with size and sha256 before and after; the OUT-top
  files the contract part declares with role `run_fact` (`run.log`, `console.log`, `.pipeline.lock`, `.job.pid`,
  `.not_tahoe_input`; 7.3) are left out of the file list, and `run_options.json` is compared by content: its `xref`
  RESULT options unchanged) (FEASIBILITY-13).

### 1.4 A3 - flags are inert

- Statement: flags are computed from finished numbers or from cross-references and written only into flag-role units
  (roles `flag`, `flag_text`, `flag_tally`, `flag_record`, section 5.3). No numeric value, row, order, cut or file
  depends on a flag or a flag threshold.
- Test: `tests/test_inert.py`, modes `blank`, `random:1`, `extreme`, `min_cells` (4.6), each run `--to <stage>` beside
  a base run. Compared: every unit of every converted stage up to `<stage>` except units with a flag role (status
  EXCLUDED_FLAG, counted). Pass: zero DIFF/MISSING/EXTRA/NOT_COMPARED, and at least one flag-role unit differs from the
  base run in modes `blank`, `random:1` and `extreme` (else FAIL "mode had no effect").
- Option base (OBJECTIVITY-5): the same modes `blank`, `random:1`, `extreme` also run against a second base with
  `--with-suite-lists --with-tahoe-de --exclude-plates <label of plate index 0>` (block names
  `test_inert::<mode>:options`); at least one unit of a flag with source `suite_list:*` and one with source `option`
  must change, else FAIL. Required in integration and named in the acceptance of the stage packages from xref on.
- Static part: `test_contract.ft_scan` (4.7): flag thresholds read only inside FLAG_FUNCTIONS; flag masks and flag
  records read only inside FLAG_FUNCTIONS and `FLAG_UNIT_WRITERS` (OBJECTIVITY-13); no converted module uses
  `has_artifact`, `ARTIFACT_FLAGS`, `CAVEAT_FLAGS`, `cap_keep` or `marked_names`.

### 1.5 A4 - nothing is removed

- Statement: every token, drug-dose (vehicle included), line (the no-line-id group included), well, plate, pair and
  test is written. A list shown capped states "k of N" and names the file holding all N.
- Tests: `test_contract.schema_complete` checks each FileSpec's declared row count against dims (`rows` field, 5.4:
  for example `rows = "G"` for a per-token table, `rows = "D*G"` for a per drug-dose x token table); surface packages'
  rules tests check every capped list against `common.k_of_n` text and the named full file.

### 1.6 A5 - no interpretation

- Statement: outputs, docstrings, README texts, registry texts and FileSpec definitions carry numbers and their
  definitions only: no arrows, signs used as verdicts, grades, and none of the words in `common.BANNED_WORDS` (3.1.9).
- Test: `test_contract.numeric_clean` scans (a) every string cell and every text file written by converted stages,
  except units with role `label`, `xref` or `run_fact` (source text is quoted verbatim there), (b) docstrings and
  string constants of converted modules, (c) every registry entry and FileSpec definition. Any match of
  `common.BANNED_WORDS` or of the characters `→ ← ↑ ↓ ⚠` is a FAIL naming file, unit and word.
- Prose and identifiers (RX-C3, CS7, OBJECTIVITY-7): before matching, `numeric_clean` and `flags_registry` remove
  identifier spans from prose: backticked text, declared column names and JSON key paths, FileSpec paths, module and
  attribute paths (`tahoemap.mechanisms`, `mechanisms.suite_rules`) and the entries of a part's `SOURCE_IDENTIFIERS`
  (6.1). Part (b) skips the keys of a converted module's `DEPRECATED` dict (attribute names such as
  `relations.DEPRECATED["NOVEL_COS"]`; the values they serve live in a legacy module and are scanned as legacy).
- Identifiers are checked by `test_contract.identifiers` instead: every `Col.name`, JSON key path segment, FileSpec
  path segment, Param name, Option flag and dest, registry id, and every column name found in an output file is split
  at `_`, `.`, `-`, `/` and at lower-to-upper case changes; each part, and each pair of adjacent parts joined by a
  space, is matched against `BANNED_WORDS`. A hit on a unit whose definition starts `legacy:`, or on the option alias
  `--unreliable-plates` (removed by `contract--final`, 2.7), is LEGACY (FAIL in integration mode); a hit on a name
  listed in a part's `SOURCE_IDENTIFIERS` is allowed; every other hit is a FAIL.

### 1.7 A6 - label-free seeds, orders and ties

- Statement: seeds come from constants and sizes (`keys.label_free_seed`); every order is by data keys (`keys.py`,
  3.3); ties are broken by a key or marked in a tie column, never by a name.
- Tests: `test_contract.seeds` (static: every call of `label_free_seed` in a converted module passes a string literal
  as first argument and no other string; no converted module calls `stable_seed`), `test_contract.keys` (3.3.9),
  `test_invariance` variant P (permuted token ids, rows, files) and variant K.

### 1.8 D1 - corrections kept, uncorrected twins saved

- Statement: every corrected value has an uncorrected twin column or array (brief 3.4 list).
- Test: `test_contract.twins`: every FileSpec column or array with `twin_of` set exists beside its corrected unit
  (same file for columns; same folder for arrays) with the same shape; every unit of the table `TWIN_NAMES` below is
  declared by the FileSpecs, with that `twin_of`, once the stage that owns it is converted (the table is in
  `tests/test_contract.py` as `TWIN_NAMES`: tuples (brief name, stage, unit, twin_of)) (OBJECTIVITY-6, -11).

| brief name | stage | unit (FileSpec path or path:column) | `twin_of` |
|---|---|---|---|
| R_W0 | tensor | `tensor/R_W0.npy` | `tensor/R.npy` |
| DDL_lfc_W0 | tensor | `tensor/DDL_lfc_W0.npy` | `tensor/DDL_lfc.npy` |
| DD_lfc_W0 | effects | `atlas/effects/DD_lfc_W0.npy` | `atlas/effects/DD_lfc.npy` |
| z_unscaled | effects | `atlas/effects/Z_unscaled.npy`, `atlas/effects/DD_z_unscaled.npy` | `Z.npy`, `DD_z.npy` |
| z_unscaled | tensor | `tensor/DDL_z_unscaled.npy` | `tensor/DDL_z.npy` |
| call_unscaled | effects | `atlas/effects/DD_call_unscaled.npy` | `atlas/effects/DD_call.npy` |
| q unscaled | effects | `atlas/effects/DD_log10_qup_unscaled.npy`, `DD_log10_qdn_unscaled.npy`, `DD_qup_unscaled.npy`, `DD_qdn_unscaled.npy` | the scaled arrays |
| response_uncorrected | comparisons | `comparisons/gene_line/resp_mean_uncorrected.npy` | `comparisons/gene_line/resp_mean.npy` |
| abundance_uncorrected | effects | `atlas/effects/DD_A_uncorrected.npy` | `atlas/effects/DD_A.npy` |
| abundance z uncorrected | effects | `atlas/effects/zA_uncorrected.npy`, `atlas/effects/DD_Az_uncorrected.npy` (10-core 3.7) | `zA.npy`, `DD_Az.npy` |
| diff_uncorrected | comparisons | `comparisons/set_tests_response.parquet:D_uncorrected` | `D` |
| unadjusted twins | comparisons | `comparisons/level_pairs.parquet:r_unadjusted`, `:log10_p_unadjusted` | `r`, `log10_p` |
| rz / R_raw | tensor | `tensor/DDL_lfc_raw.npy` plus the `R_raw` derivation check of 10-core 4.2 | `tensor/DDL_lfc_W0.npy` |

`VPL_lfc_W0`: dropped; no stage writes a plate-dose x line lfc (a brief 3.4 name of the first attempt). The exact
file names of the q twins are those of the 10-core 3.10 array table; the builder of `TWIN_NAMES` copies them from
there, and a name of this table absent from the owning area spec is a FAIL of the spec, not a silent skip.

### 1.9 D2 - genotype and drug-target comparisons in a separate cross-reference table

- Test: `test_contract.numeric_tree` (no genotype or target column in numeric outputs: no column named in
  `xref_registry.XREF_SOURCE_COLUMNS`), plus `test_contract.numeric_clean` (no arrows, signs or grades). The tables
  themselves are checked by `tests/test_xref.py` (crossref part) and `tests/test_xref_genotype.py`.

### 1.10 D3 - review layer and vault_seed removed

- Test: `test_contract.deleted`: none of these exist in the tree after their owner lands (a folder holding only
  `__pycache__` counts as absent): `tahoemap/review/`, `tahoemap/vault_seed/`, `tests/test_review.py`, `docs/review.md`;
  no tracked file outside `plan/` names the API client package of the review layer or an API key variable; the
  `review` command and its options are absent from `cli.make_parser()`.
- Timing (FEASIBILITY-12): each path, and each tracked file that names the API client package or an API key
  variable, is checked once its owner (7.4) has landed; before that the hit is LEGACY (counted, named). The owner of
  `tahoemap/review/` as a folder is vault (it deletes the last three files in round 6).

### 1.11 D4 - vehicle by the 'DMSO' prefix, with an option to name it

- Test: variant D (5.7): the vehicle label renamed in the data and `--vehicle <new label>` given: every output equal
  after mapping that one label, except units of role `option_record` whose option dest is `vehicle` (status OPTION,
  counted; OBJECTIVITY-2). `test_contract.vehicle`: unit tests of `common.vehicle_rule` / `is_vehicle` (3.1.4).

### 1.12 D5 - every layer, every token

- Statement: every gene token `0 .. G-1` of Tahoe's gene metadata is a column of every per-token output; tokens with
  zero reads carry the flag `no_reads_in_source` (registry, core part).
- Test: `test_contract.schema_complete` (per-token units have `G` rows/columns), `tests/test_scale.py`
  (`--genes 62713 --zero-read-tokens 200 --low-read-tokens 200`), and the core rules test.

---------------------------------------------------------------------------------------------------------------------

## 2. Stages, layout, stamps, versions, CLI

### 2.1 Stage order

`common.STAGES` (a `list`, kept a list because consumers call `.index`):

```
build, effects, tensor, tables, embed, relations, graph, comparisons, reference, xref, validate, vault, map, explorer
```

- `common.NUMERIC_STAGES = STAGES[:8]` (build .. comparisons). `common.XREF_STAGES = ["reference", "xref"]`.
  `common.SURFACE_STAGES = ["validate", "vault", "map", "explorer"]`.
- Not stages: look-ups (`query.py`), `export`, `duplicate`, `dossier` (`surfaces.py`); they read a finished run.
- Legacy substitution while packages land (`common.active_stages()`, the order `cli` runs):
  1. `comparisons` is replaced by the legacy stage `direction` while `tahoemap/comparisons.py` does not exist.
  2. `xref` is left out while `tahoemap/xref.py` does not exist.
  3. `reference` runs right after `tensor` (its pre-plan place) while any module of the numeric stages in the active
     order is not converted (`direction` is never converted, so this holds until comparisons lands).
  When every package has landed, `active_stages() == STAGES`; `test_contract.stage_order` checks `STAGES` against the
  list above at every round and, in integration mode, `active_stages() == STAGES`.
- `common.clear_stamps_from(out, stage)` uses `active_stages()` (it accepts `direction`).

### 2.2 Output layout per stage

| Stage | Folder it writes | Notes |
|---|---|---|
| build | `atlas/` except `atlas/effects/`; `hf/` (streamed build only) | `atlas/pseudobulk/`, `sample_map.csv`, `well_position_check.csv`, `build_info.json`, `file_index.json` |
| effects | `atlas/effects/` | includes `atlas/effects/keys/*.parquet` (3.3.7) and `atlas/effects/flags/` |
| tensor | `tensor/` | |
| tables | `tables/` | |
| embed | `embed/` | |
| relations | `relations/` | |
| graph | `graph/` | |
| comparisons | `comparisons/` | replaces `direction/` |
| reference | `reference/` | downloads stay in the cache folder (`--reference-cache`, default `reference/downloads/`) |
| xref | `xref/` with one folder per part: `xref/effects/`, `xref/crossref/`, `xref/genotype/` | `xref/info.json`, `xref/README.md` keep the blocks of parts run earlier (lesson) |
| validate | `validation/` | |
| vault | `vault/` | |
| map | `map/` | |
| explorer | `explorer/` (`web/`, `data/`, `data_dd/`) | |
| all | `stages/<stage>.json` (stamps), `run_options.json`, `.pipeline.lock`, `.job.pid`, `console.log`, `run.log`, `.not_tahoe_input` | FileSpecs in `schema_parts/contract.py` (7.3; COMPLETENESS-6, HD-C12) |
| build (with `--reuse-atlas`) | `atlas/reused_from.json` | FileSpec in the contract part, `when="reuse_atlas"` |

Each stage folder holds `info.json` and `README.md`; the README of a converted stage is generated by
`schema.readme(stage)` (5.8). Flags computed by a stage are written under `<stage folder>/flags/` (4.4).
`common.STAGE_DIRS` maps each stage to its folder (`build: "atlas"`, `effects: "atlas/effects"`, ...,
`validate: "validation"`, `map: "map"`, `explorer: "explorer"`).

### 2.3 Which stage reads which outputs (`common.STAGE_READS`)

| Stage | May read (OUT folders) | May read (Tahoe source) |
|---|---|---|
| build | - | expression parquet files (columns genes, expressions, sample, cell_line_id, plate, drug, BARCODE_SUB_LIB_ID); sample metadata (sample, drugname_drugconc, plate, mean_gene_count, mean_tscp_count, mean_pcnt_mito); gene metadata (token_id, gene_symbol, ensembl_id as labels); `--layout` CSV |
| effects | atlas | gene metadata (labels); sample metadata (as build); cell line metadata columns `Cell_ID_Cellosaur`, `cell_name`, `Cell_ID_DepMap` (labels only, for the legacy `lines.csv` label columns that `embed.py:738` and `graph.py:644` read without a guard; removed by `core--final`; core 11.10) |
| tensor | atlas, atlas/effects | - |
| tables | atlas, atlas/effects, tensor | cell line metadata columns `cell_name`, `Cell_ID_DepMap`, `Cell_ID_Cellosaur` (labels only) |
| embed | atlas/effects, tensor, tables | - |
| relations | atlas/effects, tensor, tables, embed | - |
| graph | atlas/effects, tensor, tables, embed, relations | - |
| comparisons | atlas, atlas/effects, tensor, tables, embed, relations, graph | - |
| reference | atlas/effects (labels to match), `atlas/file_index.json` (the paths of Tahoe's drug metadata; RX-C10), reference cache | gene and drug metadata (all columns except 'gpt-notes-approval') |
| xref | every numeric folder, reference | all metadata columns except 'gpt-notes-approval'; `tahoemap/data/gene_set_lists.json`; suite lists only with `--with-suite-lists`; Tahoe's pseudobulk DE table only with `--with-tahoe-de` |
| validate | every folder above | as xref, through `xref_registry` |
| vault | every folder above, validation | - |
| map | every folder above, validation, `vault/.tahoemap-paths.json` | - |
| explorer | every folder above, validation, vault, map | - |

Rules: numeric stages never read `reference/`, `xref/`, `tahoemap/data/control_sets.json`,
`tahoemap/data/drug_classes.json`, `tahoemap/data/gene_set_lists.json`, or any column of
`xref_registry.XREF_SOURCE_COLUMNS`. No stage reads or copies the drug metadata column 'gpt-notes-approval'
(`reference/sources.json` records why: AI-written text in the source). Look-ups, `dossier` and `export` write nothing
under OUT.

### 2.4 Stage module interface

A converted stage module (cli's `STAGE_MODULE`, 3.6) defines:

```python
CONTRACT = "2.0.0"
VERSION: int                                   # the stage's method version (stamped)
def run_stage(out: str, opts: argparse.Namespace) -> dict:   # computes the stage; returns the stamp's "info"
def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need:   # memory and disk plan (3.1.5)
```

- `cli` writes the stamp after `run_stage` returns (2.5); a converted stage does not call `stamp_stage` itself.
- A legacy stage module keeps its `run(out, **kw)` and writes its own stamp; `cli` adds the options (as at e1e107c).
- `STAGE_MODULE` (3.6): build -> `stream`, effects -> `atlas_core`, tensor -> `tensor`, tables -> `tables`, embed ->
  `embed`, relations -> `relations`, graph -> `graph`, comparisons -> `comparisons`, reference -> `reference`, xref ->
  `xref`, validate -> `validate`, vault -> `vault`, map -> `html_map`, explorer -> `explorer`; legacy direction ->
  `direction`.
- Versions (CORE-107): build's version is `stream.VERSION` and effects' is `atlas_core.VERSION` once core is converted
  (separate numbers); while legacy, both use `atlas_core.EFFECTS_VERSION` (3), as at e1e107c. Every converted stage
  sets a version above its e1e107c value (`tables` 7, `embed` 5, `relations` 5, `graph` 7, `map` 11, `effects` 3;
  the others: the value of their module at e1e107c), so old outputs are redone. New stages start at 1.

### 2.5 Stamps

`OUT/stages/<stage>.json`, written by `common.stamp_stage(out, stage, version, info)` (3.1.7):

```json
{"stage": "tables", "version": 8, "contract": "2.0.0",
 "finished": "2026-12-06 14:00:00", "minutes": 3.2, "peak_rss_mb": 812.0, "peak_private_gb": null,
 "options": {"vehicle": null, "min_cells": 30, "...": "..."},
 "vehicle": {"rule": "prefix", "value": "DMSO", "matched": ["DMSO_TF"], "n_labels": 1},
 "inputs": {"effects": {"version": 4, "finished": "..."}, "tensor": {"version": 3, "finished": "..."}},
 "flags_mode": {"flags": "normal", "thresholds": "normal"},
 "skipped": [], "info": {}}
```

- Run facts (role `run_fact`, never compared): `finished`, `minutes`, `peak_rss_mb`, `peak_private_gb`,
  `inputs.*.finished`, `info.removed_unmatched`. They are the stamp FileSpec's run-fact keys, by exact path (5.4).
- Roles of the other keys (HD-C4, OBJECTIVITY-2): `options.*` and `vehicle.rule`, `vehicle.value` have role
  `option_record` (5.3) with the option dest of each (`vehicle.rule` and `vehicle.value`: dest `vehicle`);
  `vehicle.matched` is a label (entity drug, label_field `drug`); `vehicle.n_labels` a statistic; `flags_mode.flags`
  and `flags_mode.thresholds` have role `flag`; `inputs.*.version` and `contract` are statistics (compared);
  `inputs.build.partial`, `.limit_files`, `.file_list_source`, `.n_files_missing` are statistics. `run_options.json`
  keys have role `option_record` with their own dest.
- `options`: every RESULT and RECORDED option of the stage (2.7), with its value in force (CORE-133).
- `inputs.build` (core 11.5): besides version and finish time, `stamp_stage` copies `partial`, `limit_files`,
  `file_list_source` and `n_files_missing` from the build stamp's `info` into `inputs.build` of every later stamp;
  `status` and the explorer header print them (CORE-45, CORE-46).
- `info.removed_unmatched` (FEASIBILITY-7): the files cli removed from the stage's folder before it ran (2.8).
- `vehicle`: `common.vehicle_record` of the run (effects and every later stage; `null` for build).
- `inputs`: the version and finish time of each stage in `STAGE_READS` of this stage that has a stamp.
- `flags_mode`: `flags.mode()` and `flags.thresholds_mode()` at the time the stage ran (4.6).
- A stage is out of date (`cli.stage_state`) when: no stamp; version differs; contract differs; a RESULT option
  differs; any earlier stage in the active order ran again (as at e1e107c: the plan runs from the first stale stage
  to the end); `reference` with network and a source that failed (as at e1e107c). The review fingerprint rule is
  deleted (CORE-124, VAULT-30, MAP-119).

### 2.6 Commands

`python -m tahoemap <command>`; `tahoe <command>` passes any command it does not handle itself to it (CORE-145).

| Command | What it does |
|---|---|
| `run` | the stages that are missing or out of date in `active_stages()` order (`--from`, `--to`, `--skip`, `--redo`) |
| `status` | per stage: done / out of date (why) / not run, version, contract, options in force; the build record of `inputs.build` (partial, limit_files, file_list_source, n_files_missing; core 11.5); the legacy substitutions in force; preflight (memory and disk of what remains); what runs next; folders of OUT that no active stage, contract file or FileSpec covers (for example e1e107c `direction/`, `review/`) as "left from an earlier version: <folder> (<GB>)" and, per active stage folder, the count and GB of files no FileSpec matches (HD-C9, FEASIBILITY-7); `status` deletes nothing |
| `<stage>` | one stage (any name of `STAGES`, and `direction` while legacy) |
| `gene`, `drug`, `line`, `pair`, `module`, `similar`, `signature` | look-ups (`query.main`); write nothing |
| `dossier KIND NAME` | the numeric dossier of a gene, drug, drug-dose or line (`surfaces.main`); writes nothing; message "surfaces module not available" while surfaces-base has not landed |
| `duplicate DEST [--repo DIR]` | as at e1e107c without review wording |
| `export DEST ...` | as at e1e107c (export package converts it) |
| commands declared in schema parts | `Command` records (6.1), for example `sources` by reference |

The `review` command, its options and its help are deleted (CORE-123).

### 2.7 Options

`cli.make_parser()` builds the parser from three lists: the contract's global options (below), the legacy stage
options of e1e107c (`cli.LEGACY_OPTIONS`, the review group removed), and the `OPTIONS` of every schema part (6.1). A
part option whose `dest` equals a legacy option's `dest` replaces that legacy option. Each option declares the stages
whose results it changes (`result`) and the stages that only record it (`recorded`); `cli.RESULT_OPTIONS` and
`cli.RECORDED_OPTIONS` are computed from the declarations. An option record may name the commands it applies to
(`Option.commands`, 5.1; S6): one record, one dest, added to the parser of every command named (for example `--json`
of `schema_parts/surfaces_base.py` for `dossier` and the look-ups); two records with one dest remain a `SchemaError`.

Global options of the contract (new or changed at 2.0.0 in bold):

| Option | dest | Default | result | recorded |
|---|---|---|---|---|
| `--data DIR` | data | `$TAHOE_DATA` or `~/Tahoe-100M` | - | - |
| `--out DIR` | out | `<data>/tahoemap` | - | - |
| `--stream`, `--reuse-atlas DIR`, `--reindex`, `--workers N`, `--batch-size N`, `--limit-files N`, `--allow-partial`, `--layout CSV` | as at e1e107c | as at e1e107c | layout: build | limit_files: build |
| `--from STAGE`, `--to STAGE` | start, stop | none | - | - |
| **`--skip LIST`** | skip | none | - | every stage (`skipped`) |
| `--redo` | redo | off | - | - |
| `--offline`, `--refresh-reference`, `--reference-cache DIR` | as at e1e107c | as at e1e107c | - | offline: reference |
| **`--vehicle LABEL`** | vehicle | none (rule: 'DMSO' prefix) | effects | - |
| **`--with-suite-lists`** | with_suite_lists | off | xref, validate | - |
| **`--with-tahoe-de`** | with_tahoe_de | off | xref | - |
| **`--xref-parts LIST`** | xref_parts | `effects,crossref,genotype` (`none` allowed) | xref | - |
| **`--memory-gb GB`** | memory_gb | `common.memory_gb_default()` | - | every stage |
| **`--exclude-plates LIST`** (alias `--unreliable-plates`) | exclude_plates | none: no plate excluded | effects | - |
| `--min-cells N` | min_cells | none (registry value 30) | effects (flags only once core is converted) | - |
| `--tensor-dtype float32\|float16` | tensor_dtype | float32 | tensor | - |
| `--no-well-tensor` / `--well-tensor` | no_well_tensor | keep R and R_W0 | tensor | - |
| `--top`, `--up`, `--down`, `--lines`, `--site-url`, `--data-url`, export options, `--repo` | as at e1e107c | as at e1e107c | as at e1e107c | as at e1e107c |

- `--skip LIST`: the named stages are not run; later stages run and read the outputs present; a stage whose required
  input file is absent stops with a message naming the file and the skipped stage.
- `--exclude-plates`: while effects is legacy, `cli.atlas_args` passes `unreliable_plates = a.exclude_plates` (None
  keeps the legacy default of `tlib`); the converted effects stage reads `opts.exclude_plates` with None meaning no
  plate excluded (CORE-126). Help text: "effects: plates whose wells are left out of the reference spread, the plate
  factor peers and the pooled drug-dose values, written beside the values with every plate (default: none)". The
  alias `--unreliable-plates` is listed in `plan/requests/contract--final.md` and removed in round 9; until then its
  help line reads "alias of --exclude-plates" (OBJECTIVITY-14) and `test_contract.identifiers` reports it as LEGACY
  (1.6).
- `--min-cells`: the flag threshold `min_cells` of the core flags (`flags.threshold`, 4.5); it changes no value once
  core is converted (inert mode `min_cells`).
- `--memory-gb`: the memory the stages may use; `common.chunk_size` and the preflight read it (3.1.5). Default:
  `common.memory_gb_default()` = 0.8 x physical memory (psutil, else `/proc/meminfo`, else Windows
  `GlobalMemoryStatusEx`; 8.0 when none works).
- `run_options.json` keeps remembering RESULT options per output folder (CORE-133, as at e1e107c).

### 2.8 Preflight

Before `run` (and before a single stage), `cli.preflight(a, stages)`:
- memory: for each planned converted stage, `common.mem_need(stage, dims, a).mem_gb <= a.memory_gb`, else stop
  before any stage runs, naming the stage, the need and the holds;
- disk (FEASIBILITY-5): for the planned converted stages `s_1 .. s_n` in run order, `d_j = sum(disk_bytes_j) -
  current_j - unmatched_j` (`current_j` = bytes of the files under OUT that the stage's FileSpecs match now,
  `unmatched_j` = bytes of the files the stage's folder holds that no FileSpec matches, both removed before the stage
  runs, below), and `tmp_k` = `sum(tmp_bytes_k)`; the peak extra disk is `max over k of (d_1 + ... + d_k + tmp_k)`,
  which must be `<= common.free_disk_bytes(out)`, else stop naming the peak, the stage `k` where it occurs and the
  totals. The same peak computed with the bounds (`disk_bound`, 3.1.5) is printed beside it; when free disk lies
  between the two peaks the run starts with a warning naming the files with a bound (CS2, FEASIBILITY-6). Keys
  `cache:<file>` (RX-C8) are summed separately and checked against `common.free_disk_bytes(<cache folder>)` when the
  cache folder is outside OUT (else they join the OUT peak).
- previous outputs (core 11.8, FEASIBILITY-5, -7): after the preflight passed and before `run_stage` of a converted
  stage, cli removes (with `common.remove_file`) every file under OUT that one of the stage's FileSpecs matches, and
  every file under `STAGE_DIRS[stage]` that no FileSpec of the merged schema matches (folders of other stages nested
  in it, such as `atlas/effects/` inside `atlas/`, are left alone). The second list is recorded in the stamp as
  `info.removed_unmatched = [{"path", "bytes"}]` (role `run_fact`). Exception: the stages of
  `common.SWAP_STAGES = ("vault", "map", "explorer")` build `<folder>.tmp/` and swap it in (70-surfaces R14); cli
  removes nothing for them, and their `need()` sets `tmp_bytes = {"tmp:<folder>.old": <bytes of the current
  folder>}` (0 on a first run), computed from `opts.out`. Two more exceptions: the reference cache folder
  (`--reference-cache`, default `reference/downloads/`) is never removed from; for stage `xref`, only the files of the
  parts in `--xref-parts` are removed (the folders and the `xref/info.json` / `README.md` blocks of parts run earlier
  stay, 50-reference-xref 3.1); a stage module that defines `RESUMABLE = True` (build: finished group files are kept
  and reused after a stop, 10-core 2.4) is not cleaned by cli unless `--redo` or `--reindex` is given; it removes its
  own stale files and its preflight subtracts the kept files as current outputs. `tmp_bytes` of every stage lists
  only temporaries that are not outputs.
- legacy stages: "not estimated (legacy module)" in the status text; they do not stop the run; cli removes nothing
  for them (a legacy module replaces its own files, as at e1e107c).
- dims: `common.dims_of(out)` when `atlas/effects/info.json` holds `dims`, else `common.dims_from_build(out)` (counts
  of `atlas/sample_map.csv` and the gene metadata), else `common.REAL_DIMS`.

---------------------------------------------------------------------------------------------------------------------

## 3. Contract module APIs

Every function below is public and its signature is pinned by `test_contract.signatures` (the table
`SIGNATURES` in `tests/test_contract.py` holds `str(inspect.signature(f))` for each). Behaviour stated here is tested
by `test_contract` unless another test is named.

### 3.1 `tahoemap/common.py`

#### 3.1.1 Constants
- `CONTRACT = "2.0.0"`; `STAGES`, `NUMERIC_STAGES`, `XREF_STAGES`, `SURFACE_STAGES` (2.1); `STAGE_DIRS`,
  `STAGE_READS` (2.2, 2.3); `LEGACY_STAGES = {"comparisons": "direction"}`.
- `VEHICLE_PREFIX = "DMSO"`; `INTERPRETER_GB = 0.08`; `TEST_CHUNKS_ENV = "TAHOEMAP_TEST_CHUNKS"`.
- `CITATION`: the dict now in `explorer.CITATION` (keys dataset, licence, url, paper, doi; same text). `explorer` and
  `export` read it from here once converted (LOOKUPS-EXPLORER-114).
- `REAL_DIMS = Dims(G=62713, N=1344, L=50, D=1132, DR=380, P=14, NP=67200, VP=42, K=64)` (sizes for estimates only;
  `DR`, `NP` and `VP` are upper bounds: 379 drugs plus the vehicle, 1,344 wells x 50 lines, 14 plates x 3 doses).
- `BANNED_WORDS`: tuple of case-insensitive regular expressions, each matched with word boundaries:
  `probabl\w*`, `likely`, `unlikely`, `mechanism\w*`, `clean\w*`, `novel\w*`, `driver\w*`, `artifact\w*`,
  `artefact\w*`, `toxic\w*`, `unreliable`, `trust\w*`, `untrust\w*`, `suspicio\w*`, `caveat\w*`, `verdict\w*`,
  `explain\w*`, `cause[sd]?`, `causal\w*`, `acts on`, `upstream`, `downstream`, `activat\w*`, `repress\w*`,
  `killed`, `healthy`, `real effect`, `read with care`, `grade [abc]\b`, `evidence grade`, `strong evidence`,
  `weak evidence`, `confirm\w*`, `proof`, `proves?`, `presum\w*`, `wild[- ]type`, `knock-?out`, `raised by`,
  `lowered by` (the last five added by OBJECTIVITY-7). One definition, used by every A5 check, `identifiers` included.
- `SWAP_STAGES = ("vault", "map", "explorer")` (2.8).

#### 3.1.2 Stage helpers
```python
def active_stages() -> list[str]                       # 2.1
def stage_dir(out: str, stage: str) -> str             # os.path.join(out, STAGE_DIRS[stage]), created
def is_converted(module) -> bool                       # getattr(module, "CONTRACT", None) == CONTRACT
def clear_stamps_from(out: str, stage: str) -> None    # as at e1e107c, over active_stages()
```

#### 3.1.3 Dims
```python
@dataclass(frozen=True)
class Dims:
    G: int      # gene tokens: max(token_id) + 1 of Tahoe's gene metadata (every token, D5)
    N: int      # wells (every well, failed ones included)
    L: int      # lines (every cell_line_id, plus 1 for the no-line-id group when present)
    D: int      # drug-dose rows, vehicle rows included
    DR: int     # drugs, vehicle included
    P: int      # plates
    NP: int     # profiles: (well, line) pairs with >= 1 cell
    VP: int     # (plate, dose) groups
    K: int = 64 # embedding dimensions
def dims_of(out: str) -> Dims                 # atlas/effects/info.json["dims"]; KeyError when absent; K from
                                              # embed/info.json["k"] when that file exists (the k in force; CS4)
def dims_from_build(out: str) -> Dims | None  # counts of atlas/sample_map.csv, atlas/pseudobulk profiles, gene metadata
```

#### 3.1.4 Vehicle rule (D4, CORE-16)
```python
@dataclass(frozen=True)
class VehicleRule:
    kind: str     # "prefix" (default) or "name" (--vehicle)
    value: str    # "DMSO" or the label given
def vehicle_rule(option: str | None) -> VehicleRule
    # None or "" -> VehicleRule("prefix", VEHICLE_PREFIX); else VehicleRule("name", option.strip())
def is_vehicle(labels, rule: VehicleRule) -> np.ndarray   # bool per label
    # prefix: str(label).upper().startswith(rule.value.upper()); name: str(label) == rule.value
def vehicle_record(labels, rule: VehicleRule) -> dict
    # {"rule": kind, "value": value, "matched": sorted distinct matched labels, "n_labels": len(matched)};
    # raises VehicleError("no drug label matches the vehicle rule ...") when nothing matches
class VehicleError(ValueError)
```
The vehicle identity is a design column `is_vehicle` (role `design`), not a flag. `tlib.DMSO_PREFIX` stays until core
converts; the converted build and effects use only these functions.

#### 3.1.5 Chunks, memory and disk (CORE-14)
```python
def chunk_size(memory_gb: float, bytes_per_unit: int, n_units: int,
               fixed_gb: float = 0.0, share: float = 0.5, floor: int = 1) -> int
```
- With `TAHOEMAP_TEST_CHUNKS=min`: returns `min(floor, n_units)` (HD-C11: a call site whose per-unit loop would take
  hours at real width passes a `floor` such as 64 and its `need()` counts the holds at that floor). With
  `TAHOEMAP_TEST_CHUNKS=<k>` (an integer >= 1): `min(max(k, floor), n_units)`.
- Else: `avail = memory_gb - INTERPRETER_GB - fixed_gb`; `c = floor(share * avail * 1e9 / bytes_per_unit)`;
  returns `min(max(c, 1), n_units)`.
- Results never depend on the chunk size: `test_invariance` runs every variant set also with `min` and `7` and
  compares with the base (TESTS-129).

```python
@dataclass
class Need:
    stage: str
    mem_holds: dict[str, float]   # name -> GB of each array or table held at the peak, with chunk size at the floor
    disk_bytes: dict[str, int]    # final output file (OUT-relative path or glob, or "cache:<file>") -> bytes
    tmp_bytes: dict[str, int]     # "tmp:<OUT-relative path>" -> bytes of each temporary at its largest
    notes: list[str]
    disk_bound: dict[str, int] = field(default_factory=dict)   # upper bound for keys also in disk_bytes
    @property
    def mem_gb(self) -> float     # INTERPRETER_GB + sum(mem_holds.values())
def mem_need(stage: str, dims: Dims, opts) -> Need | None   # the stage module's need(); None for a legacy module
def disk_need(stages: list[str], dims: Dims, opts) -> dict  # {"stages": {stage: Need}, "outputs_bytes": int,
                                                            #  "outputs_bound_bytes": int, "cache_bytes": int,
                                                            #  "peak_bytes": int, "peak_bound_bytes": int,
                                                            #  "tmp_peak_bytes": int, "legacy": [stage, ...]}
def free_disk_bytes(path: str) -> int                       # shutil.disk_usage of the nearest existing folder
def memory_gb_default() -> float                            # 2.7
def peak_rss_mb() -> float | None                           # resource.getrusage (POSIX) or psutil; None if neither
```
Lessons built in: `mem_holds` lists every array held at once at the stage's peak, Krylov SVD Rayleigh-Ritz copies
and sorted BH copies included; `tmp_bytes` is separate from `disk_bytes`; no stage builds a whole `D x G` float64
array (`test_scale` measures).

`disk_bound` (CS2 as revised by FEASIBILITY-6): for a file whose size depends on the data (graph module arrays;
comparisons and validate files sized from estimates of S0, T_r, R1, R2 before their inputs exist), `disk_bytes[k]`
holds the estimate and `disk_bound[k]` an upper bound (for example R2 with `top` from both ends, S0 = G for set
counts). `disk_need` returns `outputs_bytes = sum(disk_bytes)` (keys `cache:` excluded, in `cache_bytes`) and
`outputs_bound_bytes = sum over keys of max(disk_bytes[k], disk_bound.get(k, 0))`; `peak_bytes` and
`peak_bound_bytes` are the 2.8 peaks with each. Nothing is summed twice. `test_scale` checks keys with a bound by
`measured <= disk_bound[k]` and every other key by the 10 % + 1 MB rule.

#### 3.1.6 Writers and readers (atomic; Windows-safe)
Kept from e1e107c with unchanged behaviour: `folder`, `mark_output`, `replace_file`, `remove_file`, `retry_io`,
`save_npy`, `open_memmap`, `load_npy`, `write_parquet`, `write_csv`, `read_effects_index`, `read_stamp`,
`read_text_file`, `safe_filename`, `ascii_signs`, `encodable`, `printable`, `https_context`, `urlopen`,
`describe_url_error`, `is_link`, `find_git`, `git_out`, `proc_start`, `pid_alive`, `lock_state`, `PipelineLock`,
`note_children`, `FileInUse`, `GIT_MISSING`, `PIPELINE_LOCK`. Changed or new:

```python
def write_json(obj, path: str) -> None
```
- numpy integer -> int, numpy floating -> float, numpy bool -> bool, numpy array -> list (recursively), `os.PathLike`
  -> `os.fspath`, `datetime.date`/`datetime.datetime` -> ISO 8601 string, tuple -> list; float NaN, +inf, -inf ->
  `null` (the FileSpec of the file declares such keys `nullable`); any other type raises `TypeError` naming the key
  path and the type (CORE-13, VALIDATE-REFERENCE-105). `json.dump(..., allow_nan=False, indent=1)`; tmp file then
  `replace_file`.
```python
def read_json(path: str, default=None)                       # None/default on a missing or unreadable file
def in_use_text(path, cause=None, verb="replace") -> str     # wording without review runs (CORE-11)
def close_memmap(arr) -> None        # closes the mmap of an np.memmap (or of its base); no-op otherwise
@contextmanager
def open_array(out: str, rel: str, shape: tuple, dtype, blocks: bool = False) -> Iterator[np.memmap | BlockWriter]
    # validates rel against its FileSpec (dtype, axes, shape from schema.axis_size); writes <rel>.tmp; on exit:
    # flush, close_memmap, replace_file. On error: close and remove the tmp.
    # blocks=True (core 11.2; request core--1 folded in): yields a BlockWriter; each `w[rows, cols] = block` maps the
    # tmp file, writes the block, flushes and closes the map, so resident memory stays at one block and no map is
    # open at the replace (Windows). Validates and replaces on exit.
class BlockWriter:
    def __setitem__(self, index, block) -> None
    shape: tuple; dtype: np.dtype
def write_array(arr, out: str, rel: str) -> None             # validated save_npy
def write_table(df, out: str, rel: str, row_group_rows: int | None = None) -> None
    # validates columns, dtypes, roles and order (schema.validate_frame) then writes parquet or csv by FileSpec.kind
class PartWriter:                                            # partitioned tables (lesson: _parts.json)
    def __init__(self, out: str, rel: str, key: str): ...
    def write(self, df) -> None      # one row group; df sorted by `key`; key ranges of row groups must not overlap
    def close(self) -> None          # writes <stem>_parts.json and replaces the file atomically
def read_rows(out: str, rel: str, columns: list[str] | None = None,
              key_range: tuple[int, int] | None = None, keys=None) -> pd.DataFrame
    # reads only row groups overlapping key_range (inclusive) or holding keys; filters rows by the key column even
    # when `columns` leaves it out (lesson); returns columns in the order asked
```
```python
def safe_filename(name: str, max_len: int = 80) -> str
    # S1: characters invalid on Windows (<>:"/\|?* and control characters) -> "_"; trailing dots and spaces removed;
    # a Windows reserved stem (CON, PRN, AUX, NUL, COM1-9, LPT1-9, case-insensitive, with or without an extension)
    # -> "_" + name; cut to max_len characters; "" -> "_". Deterministic, no label-dependent order.
def unique_names(titles: list[str], keys: list[str]) -> list[str]
    # S1, CORE-12: safe_filename of each title; titles whose results are equal after casefold form a collision group,
    # and every member of a group (not only the later ones) gets the suffix " (<key>)"; a cut title also gets it.
```
`<stem>_parts.json` (sidecar of a partitioned table, same format for toy fixtures and real stages):
`{"format": 1, "key": "col", "rows": <int>, "row_groups": [{"rows": <int>, "key_lo": <int>, "key_hi": <int>}, ...]}`
(`key_hi` inclusive; row groups in file order).

Every writer closes memory maps before `os.replace` or delete, in flush loops too (lesson); `remove_file` keeps its
Windows retries.

#### 3.1.7 Stamps
```python
def stamp_stage(out: str, stage: str, version: int, info: dict | None = None, *, options: dict | None = None,
                vehicle: dict | None = None, minutes: float | None = None) -> None
```
Writes the record of 2.5 (`contract`, `inputs` and `flags_mode` filled in by the function; `peak_rss_mb` from
`peak_rss_mb()`; `inputs.build` with the build record of core 11.5), through `write_json`. Legacy callers passing
only `(out, stage, version, info)` keep working.

#### 3.1.8 q, p and numbers in text (CORE-06)
```python
def log10_p_from_z(z: np.ndarray, sided: str = "two") -> np.ndarray
    # float64; "two": log10(2) + log_ndtr(-|z|)/ln 10; "up": log_ndtr(-z)/ln 10; "down": log_ndtr(z)/ln 10
def bh_log10(log10_p: np.ndarray) -> np.ndarray
    # Benjamini-Hochberg in log space over the finite entries: log10_q(i) = min over j with rank >= rank(i) of
    # (log10_p(j) + log10(m / rank(j))), clipped at 0; NaN stays NaN; m = number of finite p. float64.
def q_from_log10(log10_q: np.ndarray, dtype=np.float32) -> np.ndarray   # 10 ** log10_q cast (underflow -> 0)
def fmt_q(q=None, fmt="{:.0e}", log10_q=None) -> str
    # log10_q given: m x 10^e text from it ("3e-52"), never the float32 underflow; else as at e1e107c (deprecated
    # path: Q_ZERO for an exact 0)
def fmt_num(x, digits: int = 6) -> str   # '' for None/NaN; '{:.{digits}g}'; ints without a decimal point
```
Every stored q and p has a float64-computed `log10_q` / `log10_p` twin (role `statistic`) written beside it; surfaces
print q through `fmt_q(log10_q=...)`.

#### 3.1.9 Lists and caps (A4, REVIEW-DATA-DOCS-180)
```python
def cap_rows(n_rows: int, n: int | None) -> np.ndarray   # np.arange(min(n_rows, n)) (all when n is None)
def k_of_n(k: int, n: int, path: str | None = None) -> str
    # "k of N" text, e.g. "15 of 1,132 (all: tables/drugdoses.parquet)"; k == n -> "all 1,132"
```
A shown list is the first n rows of the list's declared order (value, then the key of 3.3); no row is added, removed
or moved because of a flag. `cap_keep` and `marked_names` are deprecated (3.7).

#### 3.1.10 Parameters a surface prints (LOOKUPS-EXPLORER-04, -38, -122, -154)
```python
def parameters(out: str, stage: str) -> dict   # info.json["parameters"] of the stage (the run's values)
```
Each converted stage writes `info.json["parameters"] = schema.parameters_record(stage)` and
`info.json["flag_thresholds"] = flags.thresholds_in_effect(stage)`. Surfaces print those records (or `schema.param`
for a surface-only parameter, 5.9); no surface module and no explorer JS file defines its own copy or fallback.

### 3.2 `tahoemap/flags.py` and the registry

Section 4 gives the registry format. API:
```python
REGISTRY_FILE = "tahoemap/data/flags_registry.json"; PARTS_DIR = "tahoemap/data/flags"
@dataclass(frozen=True)
class FlagEntry:
    id: str; level: tuple[str, ...]; stage: str; source: str; function: str; rule: str; definition: str
    inputs: tuple[str, ...]; thresholds: dict; fields: dict; template: str; part: str
def registry() -> dict[str, FlagEntry]       # merged header + parts; cached; RegistryError on any invalid entry
def entry(flag_id: str) -> FlagEntry
def ids(stage: str | None = None, level: tuple | None = None, source: str | None = None) -> list[str]  # sorted
FLAG_FUNCTIONS: frozenset[str]               # "module.qualname" of every entry's `function`
def configure(opts) -> None                  # cli calls it before each stage (option values for thresholds)
def mode() -> str                            # "normal" | "blank" | "random:<seed>" (TAHOEMAP_FLAGS_TEST)
def thresholds_mode() -> str                 # "normal" | "extreme" (TAHOEMAP_FLAG_THRESHOLDS)
def threshold(flag_id: str, name: str) -> float      # 4.5; callable only inside FLAG_FUNCTIONS (ft_scan)
def thresholds_in_effect(stage: str) -> dict         # {flag_id: {name: value}} for the stage's flags
def mask(flag_id: str, computed: np.ndarray, evaluated=None) -> np.ndarray   # applies mode() (4.6); bool, same shape
def write(out: str, flag_id: str, computed, fields: dict | None = None, evaluated=None) -> np.ndarray
    # dense level: computed = bool array of the level's shape (length of an axis from schema.axis_size, C1 of
    #   40-comparisons); final = mask(flag_id, computed); writes 4.4 storage; returns final
    # sparse level (product > storage_dense_max; OBJECTIVITY-12, CS6): evaluated = index tuple (one int array per
    #   axis) of every position the rule was evaluated at, sorted by key; computed = bool vector over `evaluated`
    #   (an index tuple of the set positions is also accepted and turned into that vector); fields are vectors over
    #   `evaluated`; only the record of the set positions is written
    # folder: <STAGE_DIRS[stage]>/flags/; for stage xref: xref/<part>/flags/, part = the XrefPart whose module
    #   defines the entry's function (RX-C7)
def read_mask(out: str, flag_id: str) -> np.ndarray          # dense bool (dense storage only)
def read_set(out: str, flag_id: str, columns=None) -> pd.DataFrame   # key columns (+ fields) of set positions; key
    # column names of 4.4 (two axes of one entity: entity key column, then <axis> of the second; C4 of 20-tables)
def ids_column(masks: dict[str, np.ndarray]) -> np.ndarray   # per row the ids set, sorted, joined by ";" ("" none)
def render(flag_id: str, values: Mapping[str, object]) -> str   # template text; 4.3
def doc_markdown(part: str) -> str                           # the text of docs/flags/<part>.md
class RegistryError(ValueError)
```

### 3.3 `tahoemap/keys.py` - label-free keys

#### 3.3.1 Hash primitives (exact; every implementation must reproduce them bit for bit)
- All arithmetic in `numpy.uint64`, wrapping modulo 2^64.
- `mix64(x)`: `x ^= x >> 30; x *= 0xBF58476D1CE4E5B9; x ^= x >> 27; x *= 0x94D049BB133111EB; x ^= x >> 31`.
- `value_codes(x)`: `x = np.asarray(x, np.float32)`; `x = np.where(x == 0, np.float32(0), x)` (no -0.0);
  `x.view(np.uint32).astype(np.uint64)`.
- Constants: `C_PROF = 0x165667B19E3779F9`, `C_CELLS = 0xD6E8FEB86659FD93`, `C_TOK_A = 0x9E3779B97F4A7C15`,
  `C_TOK_B = 0xC2B2AE3D27D4EB4F`, `C_PLATE = (0xFF51AFD7ED558CCD, 0xC4CEB9FE1A85EC53)`,
  `C_LINE = (0x27D4EB2F165667C5, 0x85EBCA77C2B2AE63)`, `C_WELL = (0x4CF5AD432745937F, 0x2127599BF4325C37)`,
  `C_DRUG = (0x880355F21E6D1965, 0x9FB21C651E98DF25)`, `C_DD = (0xA0761D6478BD642F, 0xE7037ED1A0B428DB)`.

#### 3.3.2 Data digests (computed by effects in its first pass over the build's profile rows)
Inputs: every row of every `atlas/pseudobulk/group*.npy` (a profile: one well x one cell_line_id, including the
cells with no line id), its counts `x[p, 0..G-1]` (float32 sums of integer counts) and its `n_cells[p]`.
- Profile fingerprint: `s(p) = sum over g of mix64(value_codes(x[p, g]) ^ C_PROF)`;
  `pf(p) = mix64(s(p) ^ mix64(uint64(n_cells[p]) ^ C_CELLS))`.
- Token digest lanes: `A[g] = sum over p of mix64(pf(p) ^ mix64(value_codes(x[p, g]) ^ C_TOK_A))`, `B[g]` the same with
  `C_TOK_B`. `data_digest[g] = "%016x%016x" % (A[g], B[g])` (32 lowercase hex characters).
- `reads_total[g] = int64(rint(sum over p of float64(x[p, g])))`.
- Entity digest of a line, plate, well, drug or drug-dose `e` with constants `(Ca, Cb)`: `a(e) = sum over its
  profiles p of mix64(pf(p) ^ Ca)`, `b(e)` with `Cb`; its `data_digest` as above; its `reads_total` = sum of its
  profiles' totals (int64, rint of the float64 sum).
- Allowed shortcut (identical results): zero entries contribute `mix64(pf(p) ^ mix64(value_codes(0) ^ C))` for every
  token, so `A[g] = Z_A + sum over p with x[p, g] != 0 of (term(x) - term(0))` with `Z_A = sum over p of term(0)`.
- Properties (tested, 3.3.9): independent of profile order, file layout, token order and every label; two tokens with
  identical counts in every profile have equal digests and equal reads_total; all zero-read tokens share one digest.

```python
class DigestAccumulator:
    def __init__(self, n_tokens: int): ...
    def add(self, counts: np.ndarray, n_cells: np.ndarray) -> np.ndarray   # rows x G float32; returns pf of rows
    def tokens(self) -> tuple[np.ndarray, np.ndarray]                      # reads_total int64[G], data_digest str[G]
def mix64(x: np.ndarray) -> np.ndarray
def value_codes(x: np.ndarray) -> np.ndarray
def profile_fingerprints(counts: np.ndarray, n_cells: np.ndarray) -> np.ndarray
def entity_digests(pf: np.ndarray, group: np.ndarray, n_groups: int, consts: tuple[int, int]) -> np.ndarray  # str
def digest_ranks(digests) -> np.ndarray   # int64: rank of each digest in ascending order; equal digests share the
                                          # lowest rank
```

#### 3.3.3 Sorting with ties
```python
def sort_with_ties(cols: list[np.ndarray], descending: list[bool], within: np.ndarray | None = None)
        -> tuple[np.ndarray, np.ndarray, np.ndarray]
```
Returns `(order, tie_group, tie_size)`: `order` = row indices sorted by `cols` (stable, `np.lexsort`; NaN last in
both directions); rows equal in every column of `cols` form a tie group; inside a tie group rows follow `within`
ascending (default: input index). `tie_group[i]` (in output order) = output position of the group's first row when the
group has more than one row, else -1; `tie_size[i]` = group size (1 when alone). Every key below uses it.

#### 3.3.4 The keys (exact definitions, tie marks included)
Key tables are written by effects to `atlas/effects/keys/<entity>.parquet` (3.3.7). Positions are 0-based int ranks
and are the indices of every axis of that entity in every output (D5 / A6).

| Entity | Index column (dtype) | Sort (ascending unless marked) | Within a tie (marked) | Tie columns |
|---|---|---|---|---|
| gene | `col` (int32) | `reads_total` desc, `data_digest` | `token_id` | `gene_key_tie_group` (int32), `gene_key_tie_size` (int32) |
| line | `line` (int16) | `reads_total` desc, `data_digest` | `cell_line_id` ('' for the no-line-id group) | `line_key_tie_group` (int16), `line_key_tie_size` (int16) |
| plate | `plate` (int16) | `reads_total` desc, `data_digest` | plate label | `plate_rank_tie_group` (int16), `plate_rank_tie_size` (int16) |
| well | `w` (int32) | `plate`, `slot` (-1 sorts after 95), `reads_total` desc, `data_digest` | sample label | `well_key_tie_group` (int32), `well_key_tie_size` (int32), `well_plate_tied` (bool: its plate's `plate_rank_tie_size > 1`) |
| drug | `drug_rank` (int32) | `reads_total` desc, `data_digest` | drug label | `drug_key_tie_group` (int32), `drug_key_tie_size` (int32) |
| drug-dose | `dd` (int32) | `drug_rank`, `conc` (NaN last), `reads_total` desc, `data_digest` | dose label | `dd_key_tie_group` (int32), `dd_key_tie_size` (int32), `dd_drug_tied` (bool: its drug's `drug_key_tie_size > 1`) |
| plate-dose group | `vp` (int32) | `plate`, `conc` (NaN last) | dose label | `vp_plate_tied` (bool: its plate's `plate_rank_tie_size > 1`) |
| profile | `profile` (int32) | `w`, `line` | - | - |

- `gene_key` = (`reads_total` desc, `data_digest`). Tokens with identical data form one `gene_key_tie_group`; all
  zero-read tokens form one tie group (CORE-63). `token_id` orders members only inside a group, and only labels
  differ between members.
- `slot` = 0..95, row-major (`A01` = 0, `A12` = 11, `H12` = 95), from the build's position rule or `--layout`; -1 when
  unknown.
- `conc` = the parsed concentration (float64) of the dose; the vehicle's conc is 0.0. The vehicle is a drug like any
  other in these orders (no special place), so its rank follows its data.
- Marks propagate: every well of a tied plate has `well_plate_tied = True`; every dose of a tied drug has
  `dd_drug_tied = True`; every group of a tied plate has `vp_plate_tied = True` (brief 3.2).
- Rule for every later order (REVIEW-DATA-DOCS-302): a list ordered by a value breaks value ties by the entity key
  (`col`, `dd`, `line`, `w`, `plate`, `drug_rank`, `vp`, ascending) and writes a tie column when rows remain equal on
  value and key (only possible inside a key tie group).

```python
def gene_keys(reads_total, data_digest, token_id, symbol, ensembl_id) -> pd.DataFrame
def line_keys(reads_total, data_digest, cell_line_id, no_line_id) -> pd.DataFrame
def plate_ranks(reads_total, data_digest, plate_label) -> pd.DataFrame
def well_keys(plate, slot, reads_total, data_digest, sample) -> pd.DataFrame
def drug_keys(reads_total, data_digest, drug, is_vehicle) -> pd.DataFrame
def dd_keys(drug_rank, conc, reads_total, data_digest, drug, dose, unit, is_vehicle) -> pd.DataFrame
def vp_keys(plate, conc, dose, n_drug_wells) -> pd.DataFrame
def tie_rep(out: str, entity: str) -> np.ndarray   # per index: the index of its tie group's first member (itself
                                                   # when untied); used by compare_outputs (5.6)
```
`tie_rep` (CS3, CV2) works for every entity of `KEY_ENTITY` that has a `tie_column`, part entities included (for
example `context` with `embed/contexts.parquet` `context_tie_group`; `geno_def` with its `def_tie` group, giving the
smallest `geno_def` of the group); for an entity without one (`module`, `component`, `community`, `cset`, `vlist`,
`vclass`, `geno_unit`, `organ`) it returns the identity `np.arange(n)`.
Each builder returns the key table of 3.3.7 sorted by its index column.

#### 3.3.5 Halves and seeds
```python
def compound_halves(n_drugs: int, drug_tie_first: np.ndarray) -> np.ndarray   # int8[n_drugs], 0 or 1
```
`perm = np.random.default_rng(label_free_seed("compound_halves", n_drugs)).permutation(n_drugs)`;
`half0[r] = perm[r] % 2` for drug rank r; `half[r] = half0[drug_tie_first[r]]` (tied drugs share the half of the
group's first member). Every dose of a drug is in its drug's half (`dds.parquet` column `half`).

```python
def label_free_seed(purpose: str, *parts) -> int
```
- `purpose` must match `^[a-z][a-z0-9_.]{0,63}$`; every other part must be `int`, `numpy.integer` or `bool`; any other
  type (str, float, bytes, None) raises `TypeError`.
- `int.from_bytes(blake2b(f"{purpose}|{'|'.join(str(int(p)) for p in parts)}".encode(), digest_size=8).digest(),
  "little") & (2 ** 63 - 1)`.
- `test_contract.seeds` (static) checks that each call in a converted module passes a string literal as `purpose`.

```python
def top_k(values: np.ndarray, k: int, key: np.ndarray, descending: bool = True) -> tuple[np.ndarray, int, int]
```
Returns `(idx, n_tied_beyond, n)`: the first k rows by (value, key ascending), NaN last; `n_tied_beyond` = rows after
the k-th with a value equal to the k-th row's value; `n` = rows with a finite value. Callers write `n_tied_beyond`
and `n` beside the list.

#### 3.3.6 Reading keys
```python
KEY_FILES = {"gene": "atlas/effects/keys/genes.parquet", "line": "atlas/effects/keys/lines.parquet",
             "plate": "atlas/effects/keys/plates.parquet", "well": "atlas/effects/keys/wells.parquet",
             "drug": "atlas/effects/keys/drugs.parquet", "dd": "atlas/effects/keys/dds.parquet",
             "vp": "atlas/effects/keys/vps.parquet", "profile": "atlas/effects/keys/profiles.parquet"}
def write(out: str, entity: str, df: pd.DataFrame) -> None   # validated write_table
def read(out: str, entity: str, columns: list[str] | None = None) -> pd.DataFrame   # KeysMissing when absent
class KeysMissing(FileNotFoundError)
```

#### 3.3.7 Key table columns (FileSpecs in `schema_parts/contract.py`; written by core)
- `genes.parquet`: col int32 (key), token_id int64 (label), symbol string (label), ensembl_id string (label),
  reads_total int64 (statistic), data_digest string (key), gene_key_tie_group int32 (tie), gene_key_tie_size int32
  (tie). `G` rows.
- `lines.parquet`: line int16, cell_line_id string (label), no_line_id bool (design), n_cells int64 (statistic),
  reads_total int64, data_digest string, line_key_tie_group int16, line_key_tie_size int16. `L` rows.
- `plates.parquet`: plate int16, plate_label string (label), reads_total int64, data_digest string,
  plate_rank_tie_group int16, plate_rank_tie_size int16. `P` rows.
- `wells.parquet`: w int32, sample string (label), plate int16 (key ref plate), slot int16 (design), reads_total int64,
  data_digest string, well_key_tie_group int32, well_key_tie_size int32, well_plate_tied bool. `N` rows.
- `drugs.parquet`: drug_rank int32, drug string (label), is_vehicle bool (design), reads_total int64, data_digest
  string, drug_key_tie_group int32, drug_key_tie_size int32. `DR` rows.
- `dds.parquet`: dd int32, drug_rank int32 (key ref drug), drug string (label), dose string (label), conc float64
  (design), unit string (design), is_vehicle bool (design), half int8 (design), reads_total int64, data_digest string,
  dd_key_tie_group int32, dd_key_tie_size int32, dd_drug_tied bool. `D` rows.
- `vps.parquet`: vp int32, plate int16, conc float64, dose string (label), n_drug_wells int32 (statistic),
  vp_plate_tied bool. `VP` rows.
- `profiles.parquet`: profile int32, w int32, line int16, n_cells int32, reads_total int64, fingerprint uint64 (key:
  `pf`). `NP` rows.

#### 3.3.8 Entities (`schema.KEY_ENTITY`)
`gene`, `line`, `plate`, `well`, `drug`, `dd`, `vp`, `profile`, each with its key file, index column, tie-group column
(none for vp and profile) and label columns (gene: token_id, symbol, ensembl_id; line: cell_line_id, cell_name,
depmap_id, cellosaurus_id; plate: plate_label; well: sample; drug: drug; dd: drug; vp: none; profile: none). Packages
add entities (for example `module`, `component`) in their schema part (6.1) with the same fields.
- Line labels (tables C3, OBJECTIVITY-1): `cell_name`, `depmap_id`, `cellosaurus_id` come from the cell-line metadata
  columns `cell_name`, `Cell_ID_DepMap`, `Cell_ID_Cellosaur`, joined on `Cell_ID_Cellosaur == cell_line_id`. In the
  source the line's `cell_line_id` is its Cellosaurus id, so `cell_line_id` and `cellosaurus_id` are one label: every
  variant writes one new string to both, and their relabel maps are equal (5.7).

#### 3.3.9 `test_contract.keys`
Unit part (toy data written by the test): (a) relabel genes, drugs, lines, plates and samples (random and permuted)
-> identical key tables except label columns, which map; (b) permute profile rows, file split and token ids -> identical
indices for untied entities and identical tie groups; (c) negative controls: change one count of one token -> its
`data_digest` changes and only its rank moves; swap the data of two drugs -> their `drug_rank` swap; rename two drugs
and include the vehicle -> `dd` order unchanged (the dd check renames drugs, lesson); (d) two identical tokens and all
zero-read tokens -> one tie group each, `gene_key_tie_size` right; (e) a tied pair of plates -> `well_plate_tied` and
`vp_plate_tied` set; (f) `top_k` with ties at the cut; (g) `label_free_seed` refuses a str part; (h) `compound_halves`
gives tied drugs one half. Output part (a finished run): each key table exists once core is converted, its index is
`0..n-1`, its rows satisfy the sort of 3.3.4 and its tie columns match a recount.

### 3.4 `tahoemap/schema.py`

Section 5 gives the dataclasses and rules. API:
```python
ROLES: tuple[str, ...]; FLAG_ROLES: tuple[str, ...]; DTYPES: tuple[str, ...]; KINDS: tuple[str, ...]
def load() -> Schema          # merged parts; cached; SchemaError naming both parts on any duplicate
def spec_for(rel: str) -> FileSpec | None      # the one FileSpec matching an OUT-relative path
def specs_for_stage(stage: str) -> list[FileSpec]
def validate_frame(df, spec: FileSpec) -> list[str]     # problems (missing, extra, dtype, order); [] when valid
def validate_array(arr, spec: FileSpec, dims: Dims) -> list[str]
def readme(stage: str) -> str                  # 5.8
def param(name: str)                           # a registered parameter's value (5.9)
def parameters_record(stage: str) -> dict      # {name: value} of the stage's parameters
def ft_columns(rel: str) -> dict[str, str]     # flag-role units of a file: {column or key path: role}
def axis_size(out: str, name: str) -> int | None   # resolves Axis.size of any form (5.1) on a finished run; None for ""
def legacy_modules() -> set[str]               # merged LEGACY_MODULES of the parts (6.1)
AXES: dict[str, Axis]; KEY_ENTITY: dict[str, Entity]   # merged (module attributes filled by load())
def landed_packages() -> set[str]              # package names of the marker parts present
class SchemaError(ValueError)
```

### 3.5 `tahoemap/xref_registry.py`
```python
@dataclass(frozen=True)
class XrefPart:
    name: str               # "effects", "crossref", "genotype"
    package: str            # owner package
    module: str             # "tahoemap.xref_parts.crossref"
    order: int              # run order inside the xref stage (effects 1, crossref 2, genotype 3)
    reads: tuple[str, ...]  # OUT-relative globs, "source:<metadata table>:<column>", "data:<file in tahoemap/data>"
    writes: tuple[str, ...] # OUT-relative globs, all under xref/<name>/
    options: tuple[str, ...]  # option dests it reads (e.g. "with_suite_lists")
@dataclass(frozen=True)
class XrefUse:
    consumer: str           # module, e.g. "tahoemap.validate"
    reads: tuple[str, ...]  # OUT-relative globs under reference/ or xref/, and "data:<file>"
    columns: tuple[str, ...] = ()   # columns read ("*" for all)
@dataclass(frozen=True)
class LabelRule:
    name: str               # e.g. "name_without_bracket_suffix", "symbol_match_published_list"
    definition: str         # what label text it reads and how
    package: str
NUMERIC_MODULES = ("stream", "tlib", "atlas_core", "tensor", "tables", "embed", "relations", "graph", "comparisons",
                   "common", "keys", "flags", "schema")
NON_NUMERIC_MODULES = ("mechanisms", "reference", "xref", "xref_parts", "validate", "vault", "html_map", "query",
                       "explorer", "export", "surfaces", "links", "direction", "direction_view", "comparisons_view")
XREF_DATA_FILES = ("control_sets.json", "drug_classes.json", "gene_set_lists.json")
XREF_SOURCE_COLUMNS = {"cell_line": ("Organ", "Driver_Gene_Symbol", "Driver_VarZyg", "Driver_VarType",
                       "Driver_ProtEffect_or_CdnaEffect", "Driver_Mech_InferDM", "Driver_GeneType_DM"),
                       "drug": ("targets", "moa-broad", "moa-fine", "human-approved", "clinical-trials",
                                "canonical_smiles", "pubchem_cid", "gpt-notes-approval"),
                       "expression": ("moa-fine", "canonical_smiles", "pubchem_cid")}
def parts() -> dict[str, XrefPart]          # merged from schema parts (XREF_PARTS)
def uses() -> list[XrefUse]                 # merged from schema parts (XREF_USES)
def label_rules() -> dict[str, LabelRule]   # merged from schema parts (LABEL_RULES)
def check_numeric_tree(root: str | None = None) -> list[str]
def read(out: str, rel: str, consumer: str, columns=None)   # reads a reference/ or xref/ file after checking that
                                                            # `consumer` registered it; UnregisteredRead otherwise
class UnregisteredRead(PermissionError)
```
`check_numeric_tree` (static, AST over `tahoemap/`): for every converted module named in `NUMERIC_MODULES`, a problem
for (1) an import of any module in `NON_NUMERIC_MODULES` (any form: `import`, `from . import`, `importlib`
with a literal), (2) a string literal equal to `"reference"` or `"xref"` or containing `reference/`, `xref/`,
`reference\\`, `xref\\`, (3) a string literal naming a file of `XREF_DATA_FILES` or `sources.json`, (4) a string
literal equal to a column of `XREF_SOURCE_COLUMNS`, (5) a stage in `STAGE_READS` of a numeric stage outside the numeric
folders. Legacy numeric modules are reported as LEGACY with their problem count. A module listed in a part's
`LEGACY_MODULES` (6.1; `tahoemap.tables_legacy`, `tahoemap.space_legacy`, `tahoemap.mechanisms_legacy`) is scanned
as legacy (hits LEGACY, never FAIL), and `check_numeric_tree` does not follow imports into it (a converted numeric
module that serves deprecated names from it through `__getattr__` is not charged with its imports; tables C1, CS1,
RX-C2); integration requires each such module deleted. Validate and the surfaces are
registered consumers (`XrefUse`, VALIDATE-REFERENCE-04); `test_contract.xref_uses` scans converted non-numeric modules
for path literals under `reference/` or `xref/` and fails on any path no `XrefUse` of that module covers.

### 3.6 `tahoemap/cli.py`
```python
STAGE_MODULE: dict[str, str]            # 2.4
LOOKUPS = ("gene", "drug", "line", "pair", "module", "similar", "signature")
EXTRA_COMMANDS = ("dossier", "duplicate", "export")    # review deleted
LEGACY_OPTIONS: list[schema.Option]     # stage options of e1e107c, review group removed
GLOBAL_OPTIONS: list[schema.Option]     # 2.7
def make_parser() -> argparse.ArgumentParser
def result_options() -> dict[str, tuple[str, ...]]    # stage -> dests (computed; RESULT_OPTIONS kept as a name)
def recorded_options() -> dict[str, tuple[str, ...]]
def stage_version(stage: str) -> int
def stage_state(a, stage: str, assets: bool = True) -> str     # '' when current, else why (2.5)
def plan(a, start=None, stop=None, redo=False, skip=()) -> tuple[list[str], str]
def preflight(a, stages: list[str]) -> list[str]               # problems; [] when the run may start (2.8)
def run_stage(stage: str, a) -> None
def main(argv=None) -> None
```
- `run_stage` for a converted module: `flags.configure(a)`, the removal of previous outputs (2.8; core 11.8,
  FEASIBILITY-7), `info = mod.run_stage(out, a)`, then `common.stamp_stage(out, stage, mod.VERSION, info,
  options=..., vehicle=..., minutes=...)`. For a legacy module: the e1e107c call table.
- No process-wide warnings filter (core 11.11, CORE-52): `cli.py` drops `warnings.filterwarnings("ignore",
  category=RuntimeWarning)` (e1e107c `cli.py:840`). Converted stages silence all-NaN warnings at their call sites
  (`np.errstate`, `warnings.catch_warnings` around the call) and count non-finite results in `info.json`
  (`nan_counts.<name>`); a legacy stage module that needs the filter sets it inside its own entry function.
- `HARDLINK_DIRS` (40-comparisons C2, request `comparisons--1` folded in; CORE-125): computed as the `STAGE_DIRS`
  folders of the numeric stages in `common.active_stages()` (so `duplicate` hard-links `comparisons/` once it replaces
  `direction/`, and `direction/` before).
- The explorer stale check reads `explorer.run_id` (name unchanged; it returns `surfaces.run_id` once explorer-data
  converts; S4); no other cli change for the surfaces beyond VAULT-30 / MAP-119.
- `--reuse-atlas` adopts the build only, never effects (CORE-107).
- `LOOKUP_DONE` and `__main__.py`'s `os._exit(0)` after a look-up stay (CORE-134); `test_contract.lookups_write_nothing`
  checks that a look-up changes no file.
- `_inside`, `stage_version`, `duplicate`, `explorer_status` keep their names (export and tests import them).

### 3.7 Deprecated names (import compatibility)
These names stay importable from `common` with their e1e107c meaning until the last consumer converts; converted
modules must not use them (`test_contract.ft_scan`, `test_contract.deprecated_unused`); the contract's standing request
`plan/requests/contract--final.md` deletes them in the round-9 amendment step:
`NB_FLAG`, `NB_TOP`, `NB_CLEARED`, `TL_DD`, `TL_RISE`, `ARTIFACT_FLAGS`, `CAVEAT_FLAGS`, `FLAG_TEXT`, `has_artifact`,
`Q_ZERO`, `Q_ZERO_TEXT`, `ALERT`, `ALERT_ASCII`, `ARROW`, `ARROW_ASCII`, `ASCII_FALLBACK` entries for the arrow and
alert signs, `cap_keep`, `marked_names`, `stable_seed`. Each module that keeps deprecated names lists them in a
module-level `DEPRECATED = {"name": "<package whose landing ends the need>", ...}`.
- Serving from a legacy module (tables C5, CS1, RX-C2): a converted module may serve its deprecated names from its
  legacy module (`tables_legacy`, `space_legacy`, `mechanisms_legacy`) through a module-level `__getattr__(name)`;
  `test_contract.imports_resolve` accepts a name imported from a module that defines `__getattr__` and lists the name
  in its `DEPRECATED` dict.
- Legacy writers (FEASIBILITY-8): `deprecated_unused` accepts a deprecated name used inside a function listed in the
  using module's `LEGACY_WRITERS: tuple[str, ...]` (functions that only write `legacy:` units; for example
  `reference.LEGACY_WRITERS = ("_write_legacy_drug_files",)`, which calls `mechanisms_legacy.assign_classes`). The
  owner's `--final` request deletes each listed function and the tuple.

---------------------------------------------------------------------------------------------------------------------

## 4. The flag registry

### 4.1 Files
- `tahoemap/data/flags_registry.json` (contract): the header `{"format": 1, "sources": [...], "storage_dense_max":
  268435456, "flags": []}`. The contract defines no flag of its own.
- `tahoemap/data/flags/<pkg_module>.json` (one per package that computes flags): `{"part": "<package>", "flags":
  [<entry>, ...]}`.
- `flags.registry()` merges the header and every part; a duplicate id, an unknown key, or an invalid field raises
  `RegistryError` naming the part.

### 4.2 Entry format
```json
{"id": "profile_cells_lt_min_cells",
 "level": ["profile"],
 "stage": "effects",
 "source": "numeric",
 "function": "tahoemap.atlas_core.flag_profiles",
 "rule": "n_cells < {min_cells}",
 "definition": "the profile (one well, one line) holds fewer cells than min_cells",
 "inputs": ["atlas/effects/keys/profiles.parquet:n_cells"],
 "thresholds": {"min_cells": {"value": 30, "option": "min_cells", "unit": "cells",
                              "definition": "cells per profile below which the flag is set"}},
 "fields": {"n_cells": {"dtype": "int32", "definition": "cells in the profile"}},
 "template": "{n_cells} cells in the profile; flag rule n_cells < {min_cells}"}
```
- `id`: `^[a-z][a-z0-9_]{2,63}$`, named by the rule (A5): never a verdict word of `BANNED_WORDS`.
- `level`: list of axis names of `schema.AXES` (the entity the flag is about; for example `["dd", "gene"]`).
- `stage`: a stage of `STAGES`; the flag is written under that stage's folder (xref flags: `xref/<part>/flags/`).
- `source`: `numeric` (from finished numbers), `design` (from the design only), `option` (from an option value, for
  example a plate excluded by `--exclude-plates`), `xref:<part>` (from a cross-reference), `xref:reference` (from
  source records, computed by the reference stage; RX-C1), `suite_list:<list>` (only with `--with-suite-lists`;
  `suite_list:name_rules` for the heuristic name rules of 50-reference-xref 1.2, OBJECTIVITY-15).
- `function`: `module.qualname` of the FLAG_FUNCTION that computes it.
- `rule`: the formula, with threshold names in braces; `definition`: plain definition text.
- `inputs`: `<OUT-relative file>:<column or array>` units it reads.
- `thresholds`: name -> `{value: number, option: dest or null, unit, definition}`.
- `fields`: the numbers a flag record carries (name -> dtype and definition); dtypes from `schema.DTYPES`, numeric or
  key only (no label, no text).
- `template`: `str.format` text over `fields` and `thresholds` names (format specs allowed, e.g. `{share:.3f}`); at
  most 300 characters; numbers and definitions only.
Registry checks (`test_contract.flags_registry`, TESTS-25, TESTS-50): every rule above; no `BANNED_WORDS` match in
`id`, `rule`, `definition`, `template`, threshold or field definitions; template fields declared; the `function` exists
once its module is converted (else LEGACY); levels exist in `AXES`; ids unique across parts.

### 4.3 Rendering (TABLES-112, LOOKUPS-EXPLORER-78, TESTS-139, TESTS-145, TESTS-157)
`flags.render(flag_id, values)` fills the template from `values` (record fields) and the thresholds in effect; it
raises `KeyError` for a missing field and `TypeError` for a str value (a template never glues a label to a word).
Every flag text in every output and surface (flag text columns, vault notes, map panels, explorer pages, look-ups) is
`flags.render` output, or the flag id itself; no module holds flag words of its own. The explorer's data carry the
registry (ids, rules, templates, thresholds in effect), not a `FLAG_WORDS` dictionary. A flag id found in an output
but absent from the registry is a FAIL of `test_contract.flags_in_outputs` (LOOKUPS-EXPLORER-102).

### 4.4 Storage
- Dense: when the product of the level's axis sizes is at most `storage_dense_max` (268,435,456), the final mask is
  `<stage folder>/flags/<id>.npy` (bool, axes = `level`, key order), and, when `fields` is non-empty,
  `<stage folder>/flags/<id>_record.parquet` with the key columns of the level and the fields, one row per set
  position, sorted by the key columns.
- Sparse: above that size, only `<id>_record.parquet` (key columns of the set positions and the fields), written from
  the `evaluated` index tuple and the final bool vector over it (3.2; OBJECTIVITY-12, CS6).
- Key column names of a record (tables C4): one column per axis of the level; the column of an axis is its entity's
  key column (`col`, `dd`, `line`, `w`, `plate`, ...); for a level with two axes of one entity, the first axis's column
  is the entity's key column and the second is named by its axis (`dd`, `dd_b`; `plate`, `plate_b`; `col`, `gene_b`).
  `read_set` returns these names.
- Length of a dense mask at an axis whose size is data-dependent (`rows:` / `json:` forms, 5.1): `schema.axis_size`;
  an axis with size `""` takes its length from the mask written.
- Folder: `<stage folder>/flags/`; for stage `xref`: `xref/<part>/flags/` (RX-C7).
- `schema.load()` generates the FileSpecs of these files from the registry (roles: mask `flag`; record key columns
  `key`, field columns `flag_record`), so packages write no FileSpec for them.
- A table may also carry a convenience column `flags` (string, `flags.ids_column`, role `flag`), flag text columns
  (role `flag_text`) and counts of flags (role `flag_tally`); each declared in the table's FileSpec.

### 4.5 Thresholds
- `flags.threshold(flag_id, name)` returns, in this order: the extreme value in mode `extreme` (4.6); the option value
  when the threshold names an `option` and `flags.configure` received a non-None value; the registry `value`.
- Thresholds are read only inside FLAG_FUNCTIONS (`test_contract.ft_scan`, 4.7); no converted module holds a literal
  copy of a registry threshold (`test_contract.one_definition`: a module-level constant in a converted module whose name
  equals a registry threshold name, upper-cased, is a FAIL).
- The thresholds in effect are written to each stage's `info.json["flag_thresholds"]`.

### 4.6 Test modes (environment variables, read at each call)
- `TAHOEMAP_FLAGS_TEST=blank`: `mask()` returns all False.
- `TAHOEMAP_FLAGS_TEST=random:<seed>`: dense level: `mask()` draws in C order, in blocks of at most `2**24`
  positions, `rng.random(n, dtype=np.float32) < 0.5` written into the bool output (no float64 array of the level's
  size; FEASIBILITY-15), with `rng = np.random.default_rng(int.from_bytes(blake2b(f"{seed}|{flag_id}|
  {','.join(level)}|{shape}".encode(), digest_size=8).digest(), "little"))` (seeded per id and level, label-free).
  Sparse level (OBJECTIVITY-12): `rng.random(len(evaluated), dtype=np.float32) < 0.5` over the evaluated positions, the
  rng seeded by `f"{seed}|{flag_id}|{','.join(level)}|{len(evaluated)}"`; positions that were not evaluated are never
  set. `blank` sets nothing at a sparse level; `extreme` acts through the thresholds as for dense levels. Inert runs in
  random mode at real width are not required (fixture width only; 80-harness-docs 6).
- `TAHOEMAP_FLAG_THRESHOLDS=extreme`: `threshold()` returns `-1000.0 * (k + 1)` where `k` is the position of
  `(flag_id, name)` in the sorted list of all `(id, threshold name)` pairs of the merged registry.
- Inert mode `min_cells`: a run with `--min-cells 1` and one with `--min-cells 100000`, each compared with the base.
- Unset or empty: normal. Any other value raises `ValueError` at the first call. The stamp records the modes (2.5).

### 4.7 FLAG_FUNCTIONS and ft_scan (TESTS-49)
`test_contract.ft_scan` parses every module under `tahoemap/` (converted and legacy; legacy hits are LEGACY, converted
hits FAIL):
- a call of `threshold`, `thresholds_in_effect` or `configure` of `tahoemap.flags`, reached by any spelling (`from
  .flags import threshold as t`, `from . import flags as F; F.threshold`, `import tahoemap.flags`, `getattr(F,
  "threshold")` with a literal), outside a function whose `module.qualname` is in `FLAG_FUNCTIONS` (cli's call of
  `configure` is listed in the scan's allow list);
- any read of `registry()[...]["thresholds"]`, `entry(...).thresholds` or the registry JSON files outside
  FLAG_FUNCTIONS and `flags.py` itself;
- any use of `has_artifact`, `ARTIFACT_FLAGS`, `CAVEAT_FLAGS`, `cap_keep`, `marked_names` (imports, attributes,
  aliases) in a converted module;
- (OBJECTIVITY-13) in a converted stage module, outside a function in `FLAG_FUNCTIONS` or in the part's
  `FLAG_UNIT_WRITERS` (6.1: functions that only write flag-role units): a call of `read_mask`, `read_set`, `mask` or
  `ids_column` of `tahoemap.flags` by any spelling, and a string literal containing `/flags/` or ending
  `_record.parquet`. Surface modules (`NON_NUMERIC_MODULES` that show flags: surfaces, vault, html_map, query,
  explorer) are exempt: they show flag-role units and never compute a number from them (their inert runs check it).
- Modules listed in a part's `LEGACY_MODULES` are scanned as legacy (LEGACY, never FAIL; tables C1).

### 4.8 Docs
`docs/flags.md` (contract) states the format, sources, storage, test modes and render rule, and lists the part docs.
`docs/flags/<package>.md` (each flag-owning package) = `flags.doc_markdown(<package>)` exactly; `test_contract.
flags_doc` regenerates and compares each.

---------------------------------------------------------------------------------------------------------------------

## 5. The schema

### 5.1 Dataclasses
```python
@dataclass(frozen=True)
class Axis:
    name: str            # unique across all parts (lesson: one axis name, one meaning)
    entity: str          # an entity of KEY_ENTITY, or "" for a plain index axis (e.g. "dim")
    size: str            # a Dims field ("G", "D", ...), a product ("D*L"), a decimal number,
                         # "" (not fixed: checked for consistency between files only; core 11.6),
                         # "rows:<OUT-relative table>" (that table's row count) or
                         # "json:<OUT-relative json>:<dotted key>" (an integer in a JSON file) (40-comparisons C1)
    definition: str

@dataclass(frozen=True)
class Entity:
    name: str; key_file: str; key_column: str; tie_column: str | None; labels: tuple[str, ...]; package: str

@dataclass(frozen=True)
class Col:
    name: str                       # exact name (JSON: dotted key path; "*" = one whole segment); Col("*") alone in a
                                    # parquet / csv / tsv FileSpec = a verbatim copy of a source table (RX-C6)
    dtype: str                      # schema.DTYPES, or "option:<dest>" (the value of that option in force, read
                                    # from the stage stamp by schema_complete; tensor R, R_W0, DDL_*; core 11.3)
    role: str                       # schema.ROLES (5.3)
    definition: str                 # formula / meaning, numbers only (A5)
    unit: str = ""
    nullable: bool = False
    entity: str = ""                # role key / key_ref / label / tie / design / xref: the entity concerned
    label_field: str = ""           # which label of the entity ("symbol", "drug", ...), in any role (tables C3);
                                    # "*" = composed from several labels of one entity by a rule stated in the
                                    # definition (core 11.4)
    key_list: str = ""              # separator when the cell holds a list of keys or labels (e.g. ";")
    multiset: bool = False          # list compared as a sorted multiset (included-column lists)
    entity_by: tuple = ()           # (column, {value: entity, ...}): key_ref whose entity depends on another column
    twin_of: str = ""               # role twin: the corrected unit it twins
    label_rule: str | tuple = ""    # a LabelRule name, or a tuple of names of one family (CV4), when the values
                                    # depend on label text by that rule
    order: str = ""                 # "asc" / "desc" when the file's rows are sorted by this column (5.5)
    option: str = ""                # role option_record: the option dest the unit records (OBJECTIVITY-2); "*" for a
                                    # unit computed from every option in force (`surfaces.run_id`; OBJECTIVITY-4)

@dataclass(frozen=True)
class PairRule:
    a: str; b: str                  # key_ref columns of one unordered pair (e.g. "col_a", "col_b")
    sided: tuple[tuple[str, str], ...] = ()   # columns that swap with the pair (e.g. ("chrom_a", "chrom_b"))

@dataclass(frozen=True)
class FileSpec:
    path: str                       # OUT-relative; "*" globs one segment part; "{gene}" / "{drug}" ... = a label of
                                    # that entity inside a file name (mapped in variants); "{gene_key}" = an index
    stage: str
    package: str
    kind: str                       # schema.KINDS
    definition: str
    columns: tuple[Col, ...] = ()   # tables and JSON; arrays: one Col describing the values
    axes: tuple[str, ...] = ()      # arrays: axis names in dimension order
    rows: str = ""                  # tables: expected row count as a Dims expression ("G", "D*G", "" = not fixed)
    keys: tuple[str, ...] = ()      # columns that identify a row (unique together)
    tie_group: str = ""             # column holding the tie group of the row order
    pairs: tuple[PairRule, ...] = ()
    partition: str = ""             # key column of a partitioned table (PartWriter / read_rows)
    required: bool = True           # must exist after the stage ran with default options
    when: str = ""                  # option dest that makes the file exist (e.g. "with_suite_lists"); "!<dest>" =
                                    # the file exists unless that option is set ("!no_well_tensor"; core 11.7)
    text_rule: str = ""             # text kinds: 5.6.4
    flag_text_marks: tuple[str, ...] = ()   # text kinds: regexes of the spans holding flag-derived text
    xref_text_marks: tuple[str, ...] = ()   # text kinds: regexes of the spans holding xref-derived text
    option_text_marks: tuple[str, ...] = () # text kinds: regexes of spans holding an option value (OBJECTIVITY-2)
    text_label_rules: tuple[str, ...] = ()  # text kinds: LabelRule names of the xref units the text shows (CV5,
                                    # COMPLETENESS-8); test_contract.schema checks each is a LabelRule
    inner: str = ""                 # containers (tsf shards, map data block): name of the inner spec set
    certified_by: tuple[str, ...] = ()      # units ("path:column") whose equality certifies this file's content;
                                    # compare_outputs compares those instead of the file (core 11.1)
    row_rule: str = ""              # a LabelRule name or "xref": the row set is decided by a match of source
                                    # records (RX-C4; 5.6.3)

@dataclass(frozen=True)
class Option:
    flags: tuple[str, ...]; dest: str; kwargs: dict; result: tuple[str, ...] = (); recorded: tuple[str, ...] = ()
    switch: tuple[str, str] | None = None; package: str = ""
    commands: tuple[str, ...] = ()  # commands whose parser gets the option ("" = the global parser; S6)

@dataclass(frozen=True)
class Param:
    name: str; stage: str; module: str; attr: str; definition: str; unit: str = ""; package: str = ""
    kind: str = "method"            # "method" (a stage's constant, in info.json["parameters"]) or "display"
                                    # (a surface's list size or layout constant; no stage record; S3)
    # value = getattr(import_module(module), attr); stage "" for a surface-only parameter

@dataclass(frozen=True)
class Command:
    name: str; module: str; function: str; help: str; writes: bool = False; package: str = ""
```
`DTYPES = ("bool", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64", "float16", "float32",
"float64", "string", "list<int32>", "list<int64>", "list<float32>", "list<string>", "json")`.
`KINDS = ("parquet", "csv", "npy", "npz", "json", "md", "txt", "tsv", "gmt", "html", "js", "css", "tsf", "canvas",
"bin")`; `bin` (RX-C9) = an opaque source download: no column, every key `run_fact`, never compared.
`DTYPES` is unchanged: list columns of small integers are declared `list<int32>` (COMPLETENESS-7).

### 5.2 Rules every FileSpec obeys (`test_contract.schema`)
- Exactly one FileSpec matches each file a converted stage writes; `path` patterns of all parts never overlap.
- Every column of a table, every key path of a JSON file, every array of an `.npz`, is declared; an `.npy` declares
  its axes and dtype; dtypes match exactly (DIRECTION-109, `schema_complete` fails on any undeclared unit).
- Every `Col` has a role of 5.3 and a non-empty definition without a `BANNED_WORDS` match; `twin_of` names a unit of
  the same FileSpec (columns) or a FileSpec in the same folder (arrays); `entity` names an entity of `KEY_ENTITY`;
  `label_rule` names a `LabelRule` (each name of a tuple); `axes` name axes of `AXES`; `option` is set exactly for
  role `option_record` and names an option dest or `"*"`.
- `rows` and axis sizes are checked against `common.dims_of(out)` and `schema.axis_size` on a finished run (A4); an
  axis of size `""` is checked for consistency between the files that use it; a `dtype` of form `option:<dest>` is
  checked against the stamp's option value.
- A FileSpec with `Col("*")` (RX-C6) is checked for presence and row count against the source manifest only.
- Files of `kind` md/html/js/txt/canvas declare `text_rule`.
- Every file the contract or a stage writes at the top of OUT has a FileSpec (7.3 contract part); an undeclared
  top-level file is EXTRA in every comparison (HD-C12).

### 5.3 Roles (`schema.ROLES`; compare rule per mode in 5.6.3)

| Role | Meaning |
|---|---|
| `key` | an index of an entity (`col`, `dd`, `line`, `w`, `plate`, `drug_rank`, `vp`, `profile`, entity indices added by parts) or a data digest |
| `key_ref` | a value holding another entity's index (`other_dd`, `col_a`, `partner`, included-column lists) |
| `tie` | tie group / tie size / tie mark columns (`*_tie_group`, `*_tie_size`, `*_tied`, `n_tied_beyond`) |
| `order` | a rank or position inside a declared order (`rank`) |
| `label` | a source label (symbol, token_id, ensembl_id, drug, dose label, cell_line_id, cell_name, plate label, sample) |
| `design` | the experimental design (conc, unit, slot, is_vehicle, no_line_id, half, n of wells by design) |
| `value` | a corrected number |
| `twin` | the uncorrected twin of a value (`twin_of` set) |
| `statistic` | a test statistic, p, q, `log10_p`, `log10_q`, n, count, call by rule, correlation, rank statistic |
| `flag` | a flag mask or a flag-id list |
| `flag_text` | text rendered from flag templates |
| `flag_tally` | counts of flags |
| `flag_record` | numbers carried by a flag record |
| `xref` | a value from a cross-reference (annotation, target, genotype, published or suite list) or computed from one |
| `run_fact` | a fact of the run, not of the data: time, duration, memory, paths, host, versions of libraries; digests of a file that is compared unit by unit through its own FileSpec (manifest `bytes`, `sha256`; OBJECTIVITY-4) |
| `text` | generated text that is neither flag nor xref text (README rows, page chrome) |
| `option_record` | a unit that records an option value or a value set by one (stamp `options.*`, `vehicle.rule`, `vehicle.value`, `run_options.json` keys, `surfaces.run_id`); `Col.option` names the dest (OBJECTIVITY-2, -4) |

`FLAG_ROLES = ("flag", "flag_text", "flag_tally", "flag_record")`. A unit with `label_field` set has its values mapped
as labels whatever its role (tables C3: legacy flag-role units holding masked label lists, such as tables
`drug_effects.lines_up`, `drugdoses.selective_lines`). "Volatile keys" are exactly the units with role
`run_fact`, named by exact path (never by suffix or by a word such as "flag"); JSON flag keys are excluded in inert
modes by their role only (lesson).

### 5.4 Axes and arrays (initial `AXES`, contract part)
`gene` (gene, G), `well` (well, N), `line` (line, L), `dd` (dd, D), `drug` (drug, DR), `plate` (plate, P), `vp` (vp,
VP), `profile` (profile, NP), `slot` ("", 96), `lane` ("", 2). Packages add axes in their parts (for example `dim`,
`module`, `component`, `context`; sizes in any form of 5.1, for example `build_row` "" in core, `cset`
"rows:comparisons/line_sets.parquet" in comparisons); a name already used by another part is a `SchemaError`. An array's values have one
role (usually `value`, `twin` or `statistic`); its axes give the key roles by entity, so `compare_outputs` knows which
positions belong to a tie group (5.6.2).

### 5.5 Keys, orders and ties of tables
- `keys`: the columns that identify a row; rows are aligned on them after mapping (5.6.2).
- `Col.order`: the declared row order; rows must be sorted by the `order` columns in declaration order with ties broken
  by the `keys` (`test_contract.schema_complete` checks the order on a finished run).
- `tie_group`: rows sharing a non-negative value of this column are one tie group; inside a tie group rows are compared
  as a multiset of whole rows, all compared columns except the `order`-role column(s) (lesson: tie groups relax only
  their order column; an (entity, rank) tie is a whole-row multiset).

### 5.6 `tests/compare_outputs.py` (owned by harness, generic over FileSpecs)

#### 5.6.1 API
```python
def compare(base_out: str, var_out: str, mode: str, relabel: dict | None = None,
            stages: list[str] | None = None, variant: str = "", *,
            specs: list | None = None, inner_specs: dict | None = None) -> Report
# mode: "invariance" | "inert" | "same"; variant: "R", "N", "K", "P", "D", "S", "X", "K:options", "chunks:min",
# "chunks:7", "" (inert modes pass variant "min_cells" for the min_cells runs); specs / inner_specs: toy FileSpecs
# for the negative controls (HD-C3), default the merged schema
def compare_text(path_a: str, path_b: str, label_map: dict, text_rule: str = "labels_mapped",
                 flag_text_marks=(), xref_text_marks=(), option_text_marks=(), variant: str = "", mode: str = "")
        -> Report                          # console text of dossier and look-ups (HD-C3)
@dataclass
class Unit:
    file: str; unit: str; role: str; status: str; detail: str; max_rel_diff: float; n_bit_identical: int
@dataclass
class Report:
    units: list[Unit]
    flag_units_changed: int                # flag-role units that differ (inert "mode had no effect" check; HD-C3)
    legacy_stages: list[str]               # stages compared while legacy (not counted as converted)
    def counts(self) -> dict[str, int]     # per status
    def ok(self) -> bool                   # 5.6.5
    def text(self) -> str                  # counts by status first, then every non-SAME unit
```

#### 5.6.2 Procedure
1. List the files of both runs under the stage folders of `stages` (default: every converted stage present); match
   each to its FileSpec (`schema.spec_for`). A file with no FileSpec is EXTRA; a required file present on one side
   only is MISSING_BASE or MISSING_VARIANT; file names holding labels (`{gene}` ...) are mapped through `relabel`.
   A FileSpec with `certified_by` (core 11.1) is not loaded: its certifying units are compared instead and the file
   gets status CERTIFIED (counted; it never counts as NOT_COMPARED or as SAME). Used by the build's pseudobulk group
   files, which depend on the source layout (variants S, P).
2. Load by kind (parquet, csv, npy, npz, json, text; `tsf` and map data blocks through their `inner` spec sets; `bin`
   never loaded: EXCLUDED_RUN_FACT).
3. Map the variant to base labels: every unit with `label_field` set (any role; tables C3) through the inverse
   relabel map of its entity and label field (list cells split at `key_list`); `label_field = "*"` (core 11.4) is
   mapped component by component by the rule its definition states when the variant maps every component, else the
   unit is EXCLUDED_LABEL (counted, listed).
4. Map keys: every `key_ref` value (and every element of a key list) is replaced by `keys.tie_rep(out, entity)` of its
   run (so tie-group members are interchangeable); `entity_by` chooses the entity per row (genotype `target` by
   `kind`); `multiset` lists are sorted. `list<int32>` columns with role `key_ref` are mapped element by element
   (order kept unless `multiset`), without `key_list` (tables C6). A `Col` of role `xref` with an `entity` (an int or a
   `list<int32>` of keys) is mapped the same way and its lists are compared as sorted sets (RX-C5).
5. Pairs: for each `PairRule`, a row whose mapped `a > b` swaps `a`/`b` and every `sided` column pair; rows are then
   aligned on the sorted pair (graph edges as unordered pairs; xref chrom columns sided with the gene pair).
6. Align rows on `keys` (after mapping); with no `keys`, by position. Tie groups (`tie_group`, and positions of an array
   axis whose entity has tie groups) are compared as multisets of whole rows / slices, paired by sorting on their
   compared values (lesson: identical-data tokens paired by a data order). After the key mapping of step 4, rows whose
   keys coincide inside one declared tie group (for example `relations/gene_relations` rows of members of one
   gene_key tie group) are compared as a multiset of whole rows (CS5).
7. A FileSpec with `row_rule` (RX-C4): rows present on one side only are RULE in variants N and K (listed with the
   rule) and XREF_LABEL in R, DIFF in every other variant and mode; rows present on both sides are compared by role.
8. Compare each unit by its role and the mode (5.6.3) with the tolerances of 1.1.

#### 5.6.3 Statuses per role and mode

| Role | invariance | inert | same |
|---|---|---|---|
| key, key_ref, tie, order, design, value, twin, statistic, text | compared (DIFF fails) | compared | compared |
| label | compared after mapping | compared | compared |
| flag, flag_text, flag_tally, flag_record | compared | EXCLUDED_FLAG (counted) | compared |
| xref | per variant table 5.7 (every file that holds xref-role units, validate's included: CV1) | compared | compared |
| any unit with `label_rule` | K and N: a difference is RULE (counted, listed with the rule name, every name of a tuple: CV4); else compared | compared | compared |
| option_record | compared; in variant D a difference in a unit whose option is `vehicle` or `"*"` is OPTION (counted, listed); K:options runs both sides with the same options, so its option units are compared | compared; in inert mode `min_cells` a difference in a unit whose option is `min_cells` or `"*"` is OPTION | compared |
| run_fact | EXCLUDED_RUN_FACT (counted) | EXCLUDED_RUN_FACT | EXCLUDED_RUN_FACT |

Statuses: SAME, DIFF, RULE, XREF_LABEL (an xref unit that differs in variant R, counted), OPTION (an option_record
unit that differs where its option differs by design, counted), CERTIFIED (a file compared through its `certified_by`
units, counted), EXCLUDED_FLAG, EXCLUDED_RUN_FACT, EXCLUDED_LABEL (a `label_field = "*"` unit whose components the
variant does not all map, counted), NOT_COMPARED (reason required), MISSING_BASE, MISSING_VARIANT, EXTRA.

#### 5.6.4 Text files (`FileSpec.text_rule`)
- `exact`: compared character by character after label mapping (README files generated from the schema).
- `labels_mapped`: tokens compared after replacing each variant label by its base label (whole-token match, longest
  label first); numbers by the text tolerance of 1.1.
- In inert mode, spans matching `flag_text_marks` are removed from both sides first; in variants R and X, spans matching
  `xref_text_marks` are compared with status XREF_LABEL on difference; in variants N and K, a difference inside a span
  matching `xref_text_marks` is RULE when the FileSpec declares `text_label_rules` (listed with those rules; CV5),
  else DIFF. Spans matching `option_text_marks` (a Markdown line starting `Vehicle:`, an HTML element of class
  `tm-option`) are OPTION on difference in the variant that changes that option by design (D; inert `min_cells`) and
  compared elsewhere (OBJECTIVITY-2). Every surface that writes text therefore marks its flag-derived, xref-derived
  and option text in a fixed way it declares (HTML: an element class such as `tm-flag` / `tm-xref` / `tm-option`;
  Markdown: lines starting with `Flags:` / `Cross-reference:` / `Vehicle:`, or table columns whose header starts with
  `Flags` / `Xref`).
- `decoded`: the file is decoded (map data block, explorer shard) and compared as units of its `inner` spec set.
- Surface kinds (S2): `md` with `labels_mapped`; `canvas`: JSON Canvas nodes and edges compared as multisets keyed by
  the entity key in the node id (labels in node text mapped); `html`: the JSON of `<script id="tm-data">` (or of the
  part files) compared by its INNER_SPECS, and the page shell with `exact` after removing that block; `js` parts:
  the JSON argument of the part call decoded and compared by INNER_SPECS; `tsf`: decoded (TSF1), then INNER_SPECS.
  A surface file whose kind has no such rule, or whose FileSpec gives none, is NOT_COMPARED (a FAIL), never SAME.
- There is no "not compared" text rule; a file that cannot be compared is NOT_COMPARED and fails (lesson).

#### 5.6.5 Pass rule
`Report.ok()` is True only when DIFF, MISSING_BASE, MISSING_VARIANT, EXTRA and NOT_COMPARED are all zero, and at
least one unit was compared (a surface passes only when every unit was compared; files not compared never count as
identical). Every check text starts with the counts by status.

### 5.7 Variants and what each must leave unchanged

| Variant | What `tests/relabel_synthetic.py` changes | Options | Numeric stages | reference, xref | validate, vault, map, explorer |
|---|---|---|---|---|---|
| R | random labels for genes (symbol, ensembl_id), drugs (vehicle kept), lines (cell_line_id = Cell_ID_Cellosaur as one label, cell_name, DepMap id), plates, samples, in the data and the cell-line metadata only | - | all SAME after mapping | non-xref roles SAME; xref units SAME or XREF_LABEL | non-xref units SAME after mapping; xref-role units of validate's tables, arrays and JSON keys SAME or XREF_LABEL (CV1); xref-marked text XREF_LABEL allowed |
| N | new names for the same entities (one new string for cell_line_id and Cell_ID_Cellosaur), consistently in the data, the metadata, the reference cache copy and the truth file | - | all SAME | SAME except RULE units | SAME except RULE |
| K | existing names permuted among entities of one kind (vehicle kept; cell_line_id and Cell_ID_Cellosaur permuted together), consistently in data, metadata, reference cache and truth | - | all SAME | SAME except RULE units | SAME except RULE |
| K:options | as K | `--with-suite-lists --with-tahoe-de --exclude-plates <label of plate index 0>` on both sides (OBJECTIVITY-5) | all SAME | SAME except RULE units | SAME except RULE (every stage, xref and surfaces included) |
| P | token ids permuted (gene metadata and every expression row), rows inside files shuffled, file order, sample order and metadata row order permuted | - | all SAME (token_id mapped) | all SAME | all SAME |
| D | the vehicle label renamed | `--vehicle <new>` | all SAME (that label mapped) except `option_record` units of dest `vehicle`: OPTION | as numeric | as numeric; spans of `option_text_marks` OPTION |
| S | the same rows in a different number of files and row groups; one plate's files split over two build groups | - | all SAME | all SAME | all SAME |
| X | reference cache emptied of its gene and drug records (files kept, no rows) | `--with-suite-lists` | all SAME | not compared beyond schema_complete (by design) | not compared beyond schema_complete |
| chunks:min, chunks:7 | none | `TAHOEMAP_TEST_CHUNKS=min` / `7` | all SAME | all SAME | all SAME |

- In K, a difference is allowed only in a unit with a `label_rule` (status RULE, listed beside the rule), a row of a
  FileSpec with `row_rule`, or a span of a text with `text_label_rules`; every other K difference is a FAIL (lesson).
  In N the same rule holds.
- The vehicle label stays fixed in R, N and K; only D renames it.
- The relabel map of a line holds `cell_line_id` and `cellosaurus_id` with equal maps (OBJECTIVITY-1); the harness
  asserts it (`test_harness::relabel_maps`).
- Inert mode `min_cells` compares `option_record` units by the OPTION rule of 5.6.3; the inert option base (1.4) runs
  base and mode with the same options, so their option units are compared.
- The xref layer is evaluated by role in every variant (it is never "always PASS": its non-xref units must be SAME).

### 5.8 Generated READMEs (CORE-93, VALIDATE-REFERENCE-103)
`schema.readme(stage)`: `# <stage> (version V, contract 2.0.0)`, the stage definition, then per FileSpec of the stage
`## <path> - <definition>` and a table `| column | definition | dtype | role | unit |` with one row
`| \`name\` | definition | dtype | role | unit |` per unit (the first two cells keep the format the explorer's
`validation_docs` parses). Then `## Parameters` with a table `| parameter | value | unit | definition |`, then (last)
the section `## Flag thresholds in effect` with the table header `| Flags: flag id | threshold | value | option |`.
Every converted stage writes its `README.md` with it; `text_rule = "exact"`, and every README FileSpec declares
`flag_text_marks = (r"(?ms)^## Flag thresholds in effect$.*?(?=^## |\Z)",)`, so inert modes remove that section from
both sides before comparing (OBJECTIVITY-3). The same holds for every surface that prints thresholds in effect: R5
legend lines start with `Flags:` (Markdown, console) or sit in an element of class `tm-flag` (HTML); the map
`stamp.thresholds` key and the explorer `d/flags.js` thresholds are role `flag_record` in their INNER_SPECS.

### 5.9 Parameters (one definition of every constant a surface prints)
A numeric parameter (for example `LFC_MIN`, `Q_CUT`, `REPRO_FDR`, `MIN_SIG_BETA`, `PAIR_Z`, `SPECIFIC_MIN_CPM`) is
defined once as a module constant of the module that uses it and registered as a `Param` in that package's schema
part. Stages write `info.json["parameters"]`; surfaces read that record (or `schema.param(name)` for a surface-only
parameter); the explorer's `d/core.js` meta carries the records; JS pages show an error box naming a missing parameter
instead of using a fallback. `test_contract.one_definition`: a converted module that assigns a module-level name equal
to a registered parameter it does not own, or a JS file of `tahoemap/explorer_app/js/` (once explorer-app lands)
that writes `constants.<NAME> ||` / `?? <number>` fallbacks or a numeric literal for a registered parameter name, is a
FAIL. Display parameters (`Param.kind = "display"`, S3: list sizes and layout constants of surfaces) have no stage
record; non-stage modules (surfaces, query) read them with `schema.param(name)`, which `one_definition` accepts.
Modules in `LEGACY_MODULES` are scanned as legacy.

---------------------------------------------------------------------------------------------------------------------

## 6. Parts: each package extends the contract without editing contract files

The first attempt needed about 60 cross-package requests, most for schema, flag-registry and compare_outputs gaps.
Decision: every package owns its FileSpecs, flag entries, options, parameters, commands, xref declarations, entities,
axes, label rules, test plants, retire entries and flag docs, in part files the contract modules merge. The generic
`compare_outputs` needs no per-file code: every per-file rule is a FileSpec field (5.1). A package passes every
contract check without editing a contract-owned file.

### 6.1 Schema part: `tahoemap/schema_parts/<pkg_module>.py` (one per package; its existence marks the package landed)
`<pkg_module>` = package name with `-` replaced by `_` (`surfaces_base`, `validate_genotype`, `explorer_data`). The
module defines, each optional except `PACKAGE`:
```python
PACKAGE = "tables"
FILESPECS: list[FileSpec]        # the files its stages write
INNER_SPECS: dict[str, list[FileSpec]]   # inner spec sets of containers it writes (tsf, data blocks)
AXES: list[Axis]; ENTITIES: list[Entity]
OPTIONS: list[Option]            # stage options (a dest equal to a legacy option replaces it)
PARAMS: list[Param]
COMMANDS: list[Command]
XREF_PARTS: list[XrefPart]; XREF_USES: list[XrefUse]; LABEL_RULES: list[LabelRule]
LEGACY_MODULES: tuple[str, ...]  # legacy modules the package owns and deletes by its --final request (tables C1,
                                 # CS1, RX-C2): "tahoemap.tables_legacy", "tahoemap.space_legacy",
                                 # "tahoemap.mechanisms_legacy"
SOURCE_IDENTIFIERS: tuple[str, ...]   # source column, field and file names and suite rule names that hold a banned
                                 # word (RX-C3; e.g. "mechanism_of_action", "Driver_Gene_Symbol"); allowed by
                                 # numeric_clean and identifiers
FLAG_UNIT_WRITERS: tuple[str, ...]    # "module.qualname" of functions that only write flag-role units (ft_scan,
                                 # OBJECTIVITY-13)
```
`schema.load()` imports every module of `tahoemap/schema_parts/` (pkgutil, sorted by name), validates each record and
merges; two records with the same path, axis, entity, option flag or dest, parameter, command, xref part or label rule
name raise `SchemaError` naming both parts. A part must import only `tahoemap.schema` and `tahoemap.xref_registry`
(dataclasses) and constants of its own package's modules (lazy: by `Param.module`/`attr`, not at import), so
importing schema never imports a stage.

### 6.2 Other part files
| Part | Owner | Merged by |
|---|---|---|
| `tahoemap/data/flags/<pkg_module>.json` | flag-owning package | `flags.registry()` |
| `docs/flags/<package>.md` | flag-owning package | `test_contract.flags_doc` checks it |
| `tests/retire/<package>.txt` | each package | `tests/run_tests.py` (8.6) |
| `tests/synth_plants/<pkg_module>.py` | package needing planted signals | `tests/make_synthetic_tahoe.py` (plug-in API defined by harness) |
| `tests/test_<name>.py` with a module-level `TEST = {"package": ..., "kind": "unit"\|"output"\|"pipeline", "required": "land"\|"integration", "platform": "any"\|"windows"\|"posix"}` (`platform` optional, default "any"; HD-C5) and `run(ctx) -> list` | each package | `tests/run_tests.py` discovers every such file; no registry edit |
| `tahoemap/surface_parts/<pkg_module>.py` (FEASIBILITY-3) | each source package whose files a dossier section reads: tables (G2-G6, D1-D2, P4-P5, P7, L1-L6), space (G7-G10, P3, P6, L7), reference (X1), xref (X2, X3, X5-X7), validate-genotype (X4, X8-X11); comparisons serves C through `comparisons_view` (unchanged) | `surfaces.py` (surfaces-base): `SECTIONS: dict[str, Callable[[str, int, dict], Section]]` keyed by the section ids of 70-surfaces 2.2-2.4 the package serves; a section uses the part's reader when the part module exists, else the legacy reader |

### 6.3 What still needs a request
A request (8.3) is needed only to change a module, test or data file another package owns: a function signature or
behaviour in another package's module, a route in `links.py`, a generator plug-in API change, a legacy shared test
file (none should be needed: retire instead, 8.6). Requests for packages that have not started are added to their spec
input and cost no amendment. Applied to the area specs before round 1 (FEASIBILITY-9): `core--1` and
`comparisons--1` (this file, core 11.2 and 40-comparisons C2), `xref--1` (10-core 3.12 `token_set_need`),
`validate-genotype--1` (50-reference-xref 4.3 `cc_pred_W0.npy`), `lookups--1` (30-space 3.1 `pair_cos`, `fdr_at`),
`validate-genotype--4`, `map--1` and `vault--1` (30-space 7 and 8.1), `explorer-export--1` (replaced by the rule of
7.2 and 40-comparisons 6.2); `comparisons--3` and `reference--3` are deleted as duplicates (70-surfaces 1.1
`CV.dossier_section`; 7.3 `tahoe` download list). Their request files are written with "STATUS: applied (spec
input)". True amendments that remain: `xref--2`, `comparisons--4`, `validate-genotype--2`, the docs requests of
80-harness-docs 11.4, and the `--final` requests.

---------------------------------------------------------------------------------------------------------------------

## 7. Packages, rounds and owned files

### 7.1 Rounds (brief 3.8; round 8 split into two packages, FEASIBILITY-10)

| Round | Packages |
|---|---|
| 1 | contract, harness |
| 2 | core, surfaces-base |
| 3 | tables, reference |
| 4 | space, docs |
| 5 | comparisons, xref |
| 6 | validate-genotype, vault |
| 7 | map, lookups |
| 8 | explorer-data, explorer-app (explorer-data lands first) |
| 9 | integration |

The first attempt's package explorer-export (one build of about 0.9 MB of code and 244 dispositions) is split in two
with the data format of 70-surfaces 6.2-6.4 as their interface: explorer-data owns the stage, the data files, links,
the TSF reader and the export; explorer-app owns the pages. The name `explorer-export` remains only as a label for
the pair in texts written before the split: a `DEPRECATED` value, a retire `until` field or a `landed_packages()` check
naming `explorer-export` means explorer-app (the second of the two to land, so it is never early); a piece of work
assigned to explorer-export belongs to the package that owns the file it changes (7.3). Disposition headings name
the package (explorer-data: findings in `explorer.py`, `export.py`, `links.py`, `tsf_reader.py`,
`direction*.py`, `docs/explorer-data.md`, `test_explorer.py`, `test_export.py`; explorer-app: findings in
`tahoemap/explorer_app/**`, `docs/explorer.md`, `test_explorer_browser.py`).

### 7.2 Ownership rules
- Every file of the suite (everything tracked outside `plan/`) that is changed, created or deleted by the plan has
  exactly one owner package (7.3). Files no package changes have no owner and stay as at e1e107c. Only the owner edits
  a file; any other change is a request (8.3).
- Import compatibility: a name another module or test imports from a module (any spelling, function-level imports
  included) stays importable with its e1e107c meaning until every importing module's owner has landed. The owner lists
  such names in its module's `DEPRECATED` dict and its standing request `plan/requests/<package>--final.md` (applied
  in the round-9 amendment step). `test_contract.imports_resolve`: every module of `tahoemap/` imports, and every name
  any module or test imports from a `tahoemap` module exists there (AST over `tahoemap/` and `tests/`); a name served
  through `__getattr__` and listed in `DEPRECATED` counts as existing (tables C5).
- Unresolved imports in legacy code (FEASIBILITY-1, -2): an import whose target module was deleted by a landed package
  is status LEGACY (counted, named with file and line) when it sits inside a function body of a legacy module (no
  `CONTRACT`; for example `tahoemap/review/tools.py:701` `from . import dossier` until vault deletes `tools.py`), and
  status RETIRED when it sits inside a legacy test block that has a retire entry in force (8.6; for example the blocks
  of `tests/test_surfaces.py`, `tests/test_explorer.py`, `tests/checks.py` and `tests/test_fix_back.py` that import
  `direction` / `direction_view` after explorer-data deletes them in round 8). Integration mode keeps FAIL: the
  round-9 `--final` requests delete that code. A module-level import of a deleted module stays a FAIL everywhere.
- File compatibility: a stage package that removes, renames or retypes a file or column read by a legacy consumer
  (the readers named in the audits' Dependencies sections) keeps writing the old unit under its old name until that
  reader's owner lands. The old unit is declared with `Col.role` of the unit's true kind (never `run_fact`) and a
  `definition` beginning `legacy:` plus the reader package that still needs it; `test_contract.legacy_units` lists them; compare_outputs compares them like any unit
  except that a legacy unit derived from flags (for example tables `clean`) is declared with role `flag` (it is a flag
  consequence, excluded in inert mode). Integration requires zero `legacy:` units.
- Exceptions to file compatibility (tables C2 as stated by meaning, OBJECTIVITY-8; CV3):
  (a) a legacy unit whose e1e107c content would break A1, A2 or A5 in the converted stage is not written: xref source
  values, name-rule results, words chosen by a threshold rule (for example tables `drug_effects.pattern_up` /
  `pattern_down`, relations `evidence`), banned words, labels glued to words. When a legacy reader needs the column to
  exist, it is written with the neutral value `""` (text) or the flag-free meaning (the unit keeps its name; role
  `flag` when the e1e107c readers treat it as a mark). Each area spec lists such units, and the land pipeline (8.5
  step 2) runs their legacy readers;
  (b) a legacy unit may be written with its e1e107c header and zero rows when the converted stage computes no value
  with that meaning (labels, verdict rows, the "novel" tables); its definition starts `legacy:`, names its readers and
  says "header only"; `legacy_units` lists it, and its readers must run on zero rows.
- Legacy stages keep running between rounds: every land check runs the full fixture pipeline (8.5).

### 7.3 Owned files per package
`(new)` = created; `(delete)` = deleted; others are changed. Every package also owns its part files of 6.1-6.2 and
its `plan/` files (spec input, notes, delivery, wip bundle, requests it files).

**contract** (round 1)
- `tahoemap/__init__.py` (`__version__ = "2.0.0"`), `tahoemap/__main__.py`, `tahoemap/common.py`, `tahoemap/cli.py`,
  `tahoe`, `requirements.txt` (the review layer's API client removed; psutil kept), `.gitignore`, `.gitattributes`
- `tahoemap/flags.py` (new), `tahoemap/data/flags_registry.json` (new), `tahoemap/schema.py` (new),
  `tahoemap/schema_parts/__init__.py` (new), `tahoemap/schema_parts/contract.py` (new: stamps, `run_options.json`, key
  tables of 3.3.7, initial axes and entities, and the OUT-top files below), `tahoemap/keys.py` (new),
  `tahoemap/xref_registry.py` (new)
- FileSpecs of the contract part for files cli and the launcher write (COMPLETENESS-6, HD-C12): `run.log` and
  `console.log` (kind txt, `text_rule = "exact"`, every unit `run_fact`, excluded from every comparison),
  `.not_tahoe_input` (txt, written by `common.mark_output`, `text_rule = "exact"`, run_fact), `.job.pid` and
  `.pipeline.lock` (txt, run_fact, `required=False`), `atlas/reused_from.json` (json; `source`, `how`: run_fact;
  `required=False`, `when="reuse_atlas"`), `run_options.json` (keys `option_record`, 2.5), `stages/*.json` (2.5).
  `RUN_REPORT.md` is not an OUT file (e1e107c never writes it into OUT; it is an `export --include` file of the test
  base) and gets no FileSpec.
- `tests/test_contract.py` (new), `tests/retire/contract.txt` (new), `docs/flags.md` (new), `docs/contract.md` (new:
  this API in user-facing form, numbers and definitions only)
- In `tahoe`: delete the review command, its key handling and log/stop/status branches (CORE-138..140); `cmd_test`
  runs `tests/run_tests.py` only (CORE-141, its area spec); help without "probable" (CORE-142); `update` prints the
  branch and incoming commits (CORE-144); any unknown command is passed to `python -m tahoemap` (CORE-145); the
  download include list reads `python -m tahoemap sources --list` when that command exists, else its built-in list
  (CORE-143's launcher part, so the reference package needs no request); `update` pulls `finalized` only when the
  remote `plan/deliveries/integration.md` starts with `STATUS: PASS`, else prints why and pulls nothing; `--force`
  overrides (HD-C8; brief 2: the PC does not pull `finalized` before integration passes).

**harness** (round 1)
- `tests/_helpers.py` (new: status helper, `remove_tree` with the read-only handler, link tree, toy fixture writer
  copied from `test_tables_rules.toy`), `tests/compare_outputs.py` (new), `tests/relabel_synthetic.py` (new),
  `tests/test_invariance.py` (new), `tests/test_inert.py` (new), `tests/test_scale.py` (new),
  `tests/test_harness.py` (new: rules test with the compare_outputs negative controls; HD-C1), `tests/retire/blocks.tsv`
  (new: block inventory; HD-C1, HD-C6), `tests/requirements-test.txt` (new: Playwright, psutil; HD-C1),
  `tests/synth_plants/__init__.py` (new: plug-in API), `tests/retire/README.md` (new: format), `tests/retire/harness.txt`
  (new), `tahoemap/schema_parts/harness.py` (new, marker), `docs/testing.md` (new: test protocol, statuses, the Windows
  file-in-use lesson moved from `docs/review.md`), `tools/cut_reference_fixture.py` (new, TESTS-233),
  `tests/fixtures/reference_cache/README.md` (new: how the fixture was cut; request reference--2, 80-harness-docs 10.2)
- changed: `tests/__init__.py`, `tests/run_tests.py`, `tests/pipeline_with_fixtures.py`, `tests/checks.py`,
  `tests/make_synthetic_tahoe.py`, `tests/tahoe_meta_snapshot.py`, `tests/test_fix_back.py`, `tests/test_surfaces.py`,
  `tests/test_explorer.py`, `tests/test_explorer_browser.py`, `tests/test_export.py`, `tests/test_windows.py`,
  `tests/fixtures/reference_cache/chembl_drugs.json`, `tests/fixtures/reference_cache/Homo_sapiens.GRCh38.112.gtf.gz`
- Round-1 conversion of the legacy shared test files: split into retirable blocks (8.6) without changing what they
  assert; move every cross-file test import into the block that uses it; `test_windows.py` drops the review cases and
  its import of `tahoemap.review` (TESTS-208..210); statuses PASS/FAIL/SKIP with counts.
- Spec input from core (core 11.9): `tests/test_windows.py::files` asserts `dst` and "Excel" in the FileInUse text
  without "review run" (TESTS-211, CORE-11); `make_synthetic_tahoe.py` loads `tests/synth_plants/core.py` through the
  plug-in API; `test_scale.py` measures build with `workers == 1` in one process (CORE-N12).

**core** (round 2)
- `tahoemap/stream.py`, `tahoemap/tlib.py`, `tahoemap/atlas_core.py`, `tahoemap/tensor.py`
- (delete) `tahoemap/PORT_MANIFEST.tsv`, `tools/port_from_old.py`, `tests/test_port.py`
- (new) `tahoemap/schema_parts/core.py`, `tahoemap/data/flags/core.json`, `docs/flags/core.md`,
  `tests/test_core_rules.py`, `tests/retire/core.txt`, `tests/synth_plants/core.py`

**surfaces-base** (round 2)
- (new) `tahoemap/surfaces.py` (numeric dossiers `build`/`summary` from `review/dossier.py`; shared surface helpers:
  labels by key, `k_of_n` lists, flag rendering through `flags.render`, xref reads through `xref_registry.read`;
  imports `comparisons_view` inside the function that renders comparisons, ImportError -> "0 of 0 rows: comparisons
  not available"), `tahoemap/schema_parts/surfaces_base.py`, `tahoemap/surface_parts/__init__.py` (the part
  loader, FEASIBILITY-3), `tests/test_surfaces_rules.py`, `tests/retire/surfaces-base.txt`
- (delete) `tahoemap/review/dossier.py`, `tahoemap/review/runner.py`, `tahoemap/review/fake.py`,
  `tahoemap/review/keys.py`, `tahoemap/review/history.py`, `tahoemap/review/definitions.py`,
  `tahoemap/review/agents/` (4 files), `tahoemap/review/skills/` (5 files), `tests/test_review.py`

**tables** (round 3)
- `tahoemap/tables.py`, `tests/test_tables_rules.py`
- (new) `tahoemap/schema_parts/tables.py`, `tahoemap/data/flags/tables.json`, `docs/flags/tables.md`,
  `tests/retire/tables.txt`, `tests/synth_plants/tables.py`, `tahoemap/tables_legacy.py` (legacy module, deleted by
  `tables--final`; tables C1), `tahoemap/surface_parts/tables.py` (FEASIBILITY-3)

**reference** (round 3)
- `tahoemap/reference.py`
- (new) `tahoemap/schema_parts/reference.py` (with the `sources` command), `tests/test_reference.py`,
  `tests/retire/reference.txt`, `docs/reference.md`, `tahoemap/data/flags/reference.json`, `docs/flags/reference.md`
  (RX-C1), `tahoemap/surface_parts/reference.py` (FEASIBILITY-3)

**space** (round 4)
- `tahoemap/embed.py`, `tahoemap/relations.py`, `tahoemap/graph.py`, `tests/test_relations_rules.py`,
  `docs/vector-space-and-nodal-map.md`
- (new) `tahoemap/schema_parts/space.py`, `tahoemap/data/flags/space.json`, `docs/flags/space.md`,
  `tests/retire/space.txt`, `tests/synth_plants/space.py`, `tahoemap/space_legacy.py` (legacy module, deleted by
  `space--final`; CS1), `tahoemap/surface_parts/space.py` (FEASIBILITY-3)

**docs** (round 4)
- `README.md`, `docs/DESIGN.md`, `docs/method.md`, `docs/quick-start.md`
- (delete) `docs/review.md`, `docs/DESIGN-review-and-physics.md`; (new) `docs/DESIGN-physics.md` (generated from the
  map parameters and the 70-surfaces 4.3 page rules, not copied; OBJECTIVITY-9), `docs/surfaces.md` (70-surfaces 7
  text) and `docs/files.md` (generated from the schema) (HD-C2), `tahoemap/schema_parts/docs.py` (marker),
  `tests/test_docs.py`, `tests/retire/docs.txt`

**comparisons** (round 5)
- (new) `tahoemap/comparisons.py`, `tahoemap/comparisons_view.py`, `tahoemap/schema_parts/comparisons.py`,
  `tahoemap/data/flags/comparisons.json`, `docs/flags/comparisons.md`, `docs/comparisons.md`,
  `tests/test_comparisons.py`, `tests/fixtures/comparisons_seed0.tsv`, `tests/retire/comparisons.txt`,
  `tests/synth_plants/comparisons.py`
- (delete) `tests/test_direction.py`, `tests/fixtures/direction_v2_seed0.tsv`, `tests/fixtures/direction_v5_seed0.tsv`,
  `tests/fixtures/direction_v6_seed0.tsv`, `docs/direction.md`

**xref** (round 5)
- `tahoemap/mechanisms.py`, `tahoemap/data/control_sets.json`, `tahoemap/data/drug_classes.json` (labelled as suite
  lists in place; not moved, legacy readers keep their paths)
- (new) `tahoemap/xref.py`, `tahoemap/xref_parts/__init__.py`, `tahoemap/xref_parts/effects.py`,
  `tahoemap/xref_parts/crossref.py`, `tahoemap/data/gene_set_lists.json`, `tahoemap/schema_parts/xref.py`,
  `tahoemap/data/flags/xref.json`, `docs/flags/xref.md`, `docs/xref.md`, `tests/test_xref.py`,
  `tests/retire/xref.txt`, `tests/synth_plants/xref.py`, `tahoemap/mechanisms_legacy.py` (legacy module, deleted by
  `xref--final`; RX-C2), `tahoemap/surface_parts/xref.py` (FEASIBILITY-3)
- (delete) `tests/test_mechanisms.py` (replaced by `tests/test_xref.py`)

**validate-genotype** (round 6)
- `tahoemap/validate.py`, `tests/test_validate_rules.py`
- (new) `tahoemap/xref_parts/genotype.py`, `tahoemap/schema_parts/validate_genotype.py`,
  `tahoemap/data/flags/validate_genotype.json`, `docs/flags/validate-genotype.md`, `docs/validation.md`,
  `tests/test_xref_genotype.py`, `tests/retire/validate-genotype.txt`, `tests/synth_plants/validate_genotype.py`,
  `tahoemap/surface_parts/validate_genotype.py` (FEASIBILITY-3)

**vault** (round 6)
- `tahoemap/vault.py`
- (delete) `tahoemap/review/__init__.py`, `tahoemap/review/tools.py`, `tahoemap/review/verify.py` (after `vault.py`
  stops importing `review.verify`), `tahoemap/vault_seed/` (116 files)
- (new) `tahoemap/schema_parts/vault.py`, `tests/test_vault.py`, `tests/retire/vault.txt`

**map** (round 7)
- `tahoemap/html_map.py`
- (new) `tahoemap/schema_parts/map.py`, `tests/test_map.py`, `tests/retire/map.txt`

**lookups** (round 7)
- `tahoemap/query.py`
- (new) `tahoemap/schema_parts/lookups.py`, `tests/test_lookups.py`, `tests/retire/lookups.txt`

**explorer-data** (round 8, lands first; FEASIBILITY-10)
- `tahoemap/explorer.py`, `tahoemap/export.py`, `tahoemap/links.py`, `tahoemap/tsf_reader.py`, `docs/explorer-data.md`
- (delete) `tahoemap/direction.py`, `tahoemap/direction_view.py` (unchanged until then; every other consumer has
  converted by round 7)
- (new) `tahoemap/schema_parts/explorer_data.py` (FileSpecs and INNER_SPECS of the explorer files, with the explorer
  path scheme record `EXPLORER_PATHS`), `tests/test_explorer_rules.py` (data checks), `tests/retire/explorer-data.txt`

**explorer-app** (round 8, lands second)
- `tahoemap/explorer_app/index.html`, `tahoemap/explorer_app/app.css`, `tahoemap/explorer_app/js/*.js` (14 files),
  `docs/explorer.md`
- (new) `tahoemap/schema_parts/explorer_app.py` (marker), `tests/test_explorer_app.py` (browser and JS checks: the JS
  part of `one_definition`, routes, flag texts, path scheme in JS), `tests/retire/explorer-app.txt`
- Its tests run on the explorer-data fixture OUT once explorer-data has landed (8.2 order).

**integration** (round 9)
- (new) `tests/test_upgrade.py` (an e1e107c-style output folder upgraded by `run`: the plan redoes exactly the stages
  whose versions changed, `--reuse-atlas` adopts the build only), `docs/real-size.md` (measured sizes, times, memory at
  real width; the numbers docs cite), `tahoemap/schema_parts/integration.py` (marker), `tests/retire/integration.txt`
  (must be empty)
- applies, in the round-9 amendment step, the standing `--final` requests of every owner (deprecated names, retired
  blocks and dead legacy test files deleted by their owners' rules).

### 7.4 Files of e1e107c and their owners (complete)
| Files | Owner |
|---|---|
| `.gitattributes`, `.gitignore`, `requirements.txt`, `tahoe`, `tahoemap/__init__.py`, `tahoemap/__main__.py`, `tahoemap/common.py`, `tahoemap/cli.py` | contract |
| `README.md`, `docs/DESIGN.md`, `docs/method.md`, `docs/quick-start.md`, `docs/review.md`, `docs/DESIGN-review-and-physics.md` | docs |
| `docs/direction.md` | comparisons |
| `docs/explorer-data.md` | explorer-data |
| `docs/explorer.md` | explorer-app |
| `docs/vector-space-and-nodal-map.md` | space |
| `tahoemap/PORT_MANIFEST.tsv`, `tools/port_from_old.py`, `tahoemap/atlas_core.py`, `tahoemap/stream.py`, `tahoemap/tlib.py`, `tahoemap/tensor.py` | core |
| `tahoemap/tables.py` | tables |
| `tahoemap/reference.py` | reference |
| `tahoemap/embed.py`, `tahoemap/relations.py`, `tahoemap/graph.py` | space |
| `tahoemap/mechanisms.py`, `tahoemap/data/control_sets.json`, `tahoemap/data/drug_classes.json` | xref |
| `tahoemap/validate.py` | validate-genotype |
| `tahoemap/vault.py`, `tahoemap/vault_seed/**`, `tahoemap/review/__init__.py`, `tahoemap/review/tools.py`, `tahoemap/review/verify.py` | vault |
| `tahoemap/review/dossier.py`, `runner.py`, `fake.py`, `keys.py`, `history.py`, `definitions.py`, `agents/**`, `skills/**` | surfaces-base |
| `tahoemap/html_map.py` | map |
| `tahoemap/query.py` | lookups |
| `tahoemap/explorer.py`, `tahoemap/export.py`, `tahoemap/links.py`, `tahoemap/tsf_reader.py`, `tahoemap/direction.py`, `tahoemap/direction_view.py` | explorer-data |
| `tahoemap/explorer_app/**` | explorer-app |
| `tests/test_port.py` | core |
| `tests/test_review.py` | surfaces-base |
| `tests/test_direction.py`, `tests/fixtures/direction_v*_seed0.tsv` | comparisons |
| `tests/test_tables_rules.py` | tables |
| `tests/test_relations_rules.py` | space |
| `tests/test_validate_rules.py` | validate-genotype |
| `tests/test_mechanisms.py` | xref |
| `tests/__init__.py`, `tests/checks.py`, `tests/run_tests.py`, `tests/pipeline_with_fixtures.py`, `tests/make_synthetic_tahoe.py`, `tests/tahoe_meta_snapshot.py`, `tests/test_fix_back.py`, `tests/test_surfaces.py`, `tests/test_explorer.py`, `tests/test_explorer_browser.py`, `tests/test_export.py`, `tests/test_windows.py`, `tests/fixtures/reference_cache/*` | harness |

---------------------------------------------------------------------------------------------------------------------

## 8. Protocol

### 8.1 Steps per package
1. Spec: `plan/spec/<nn>-<package>.md` (written before round 1 by the plan; open requests addressed to a package that
   has not started are appended to its spec input). A package's spec input is its area file section plus every
   disposition, in any area file, whose heading names the package; the split step copies the latter into
   `plan/spec/<nn>-<package>.md` under "Dispositions written in other area files" (COMPLETENESS-10). Where an area file
   and the contract differ, the contract holds.
2. Build: a worktree on local branch `obj/<package>` from the current `finalized`. Only owned files change. Progress
   log `plan/notes/<package>.md` (what is done, what runs, what remains, last test counts).
3. Saving work (lesson: a container restart lost the first attempt): at least every 45 minutes of work and at every
   milestone, `git bundle create plan/wip/<package>.bundle finalized..obj/<package>` and the notes are committed on
   `finalized` (only `plan/` files) and pushed. Restore: `git fetch plan/wip/<package>.bundle
   obj/<package>:obj/<package>`. Background runs log to files under the work directory and are restarted from notes.
4. Delivery: `plan/deliveries/<package>.md` (8.4).
5. Review: an independent review checks the delivery and the diff against A1-A6, D1-D5, this contract and the
   package spec; it writes `plan/reviews/<package>.md` (findings, each with file, line, rule, and the check that shows
   it).
6. Fix: the builder answers every finding (fixed, with the test; or rejected, with the reason) in the review file.
7. Land: squash-merge `obj/<package>` into `finalized`; run the land checks (8.5); commit; push `finalized`; delete
   `plan/wip/<package>.bundle` in the same push. A failing land check stops the land (nothing pushed except notes).
8. After each round: the amendment step applies the open requests addressed to landed packages (as their owners),
   runs the land checks, commits, pushes.
Pushes: after every landing, every amendment, every WIP save; only to `finalized`; never a model name in a commit
message; never an API key. The user's PC does not pull `finalized` before integration passes.

### 8.2 Order inside a round
The two packages of a round build in parallel; they land one after the other (the second rebases on the first's land
and reruns its land checks). A package never depends on the other package of its own round except through this
contract; round 8 is the stated exception (explorer-app uses the explorer-data fixture OUT, 7.3).

Shared machine (FEASIBILITY-4): the two builders run on one machine (4 CPUs, 15 GB, no swap). Each builder runs with
`TAHOEMAP_TEST_MEMORY_GB=6` (the harness passes `--memory-gb min(common.memory_gb_default(),
TAHOEMAP_TEST_MEMORY_GB)` to every pipeline it runs, the unmeasured prerequisite stages of `test_scale` included); every
harness driver defaults its work folder to `<tempdir>/tahoemap_test_<first 8 hex of sha1(normcase(realpath(repo
root)))>`, so worktrees never share one; and `test_scale` and every real-width (`--genes` given) `test_invariance` /
`test_inert` run hold the machine-wide lock `<tempdir>/tahoemap_heavy.lock` (`common.PipelineLock` semantics), so only
one real-width run exists at a time (the second waits and prints who holds it).

### 8.3 Requests
File `plan/requests/<from>--<n>.md` (`<n>` = 1, 2, ... per requesting package):
```
FROM: <package>
TARGET FILE: <path>
OWNER PACKAGE: <package>
STATUS: open | applied | rejected
ROUND: <round in which it was filed>
ITEM: <audit item ids or rule>
CHANGE: <the exact change: function, signature, behaviour, columns>
TEST: <the check that shows it done>
ANSWER: <filled by the owner or the amendment step>
```
Standing final requests: `plan/requests/<package>--final.md` (STATUS open until round 9) list deprecated names and
legacy units to delete once unused.

### 8.4 Delivery file `plan/deliveries/<package>.md`
Sections: files changed / created / deleted (must equal the owned list or name the request that allowed more);
audit items with their disposition and how each was done (file, function, test); contract parts added (FileSpecs,
flags, options, params, commands, xref records, axes, entities, label rules); retire entries with replacements;
deprecated names kept and the package each waits for; legacy units kept and their readers; test results with counts
by status (test_contract, run_tests, own rules tests, invariance per variant, inert per mode, scale); `need()` at
`common.REAL_DIMS` (memory GB, disk GB, temporaries GB) per owned stage; measured times; open requests filed; known
limits.

### 8.5 Land checks (fast; run by the land step and the amendment step)
1. `python3 tests/test_contract.py --static` (no run needed).
2. `python3 tests/run_tests.py --seed 0` (fresh synthetic run of every active stage; every discovered test with
   `required = "land"`; legacy blocks not retired). Includes `test_contract` output checks on that run.
3. The landing package's own tests.
4. Line length <= 120 and the model-name check (`test_contract.line_length`, `test_contract.no_model_names`); every
   hit of the model-name check is judged: only the dataset column name 'gpt-notes-approval' in code that names it to
   exclude it, and the test's own pattern list, are allowed (lesson).
5. Once docs has landed: `python3 tests/test_docs.py --regenerate` (the generated `<!-- gen:NAME -->` blocks of
   docs-owned files, as the docs owner's standing action) and `test_docs::generated_current` (HD-C7).

### 8.6 Statuses, retire files and the test runner
- Statuses: PASS, FAIL, SKIP (a check that could not run: reason required; counted; FAIL in integration mode for
  required checks), LEGACY (a strict check applied to an unconverted module: counted; FAIL in integration mode),
  RETIRED, RETIRED_PENDING. WARN only for checks the harness lists by name as non-required.
- Platform (HD-C5): a check declared platform-conditional (`TEST["platform"]` = "windows" | "posix", or a block's
  `platform`) gives SKIP "platform: <p> only" on the other platform; that SKIP is not a required SKIP in integration
  mode.
- Round 1 (HD-C10): with no converted stage and no flag unit, `test_invariance` and `test_inert` give SKIP (not FAIL)
  outside integration mode; this SKIP is not required before the round that converts the first stage.
- Blocks: the harness gives every check of the legacy shared test files a block id `<file stem>::<block name>` and
  writes the inventory `tests/retire/blocks.tsv` (id, aliases = the e1e107c printed labels, owner, platform; HD-C6).
  A retire entry matches a block id or alias exactly, or as a unique prefix of at least 20 characters after `::`; an
  entry matching no block or several blocks is a FAIL.
- `tests/retire/<package>.txt`, one entry per line, tab separated:
  `<block id>` `<replacement test id or ->` `<until package or ->` `<reason: audit item ids>`.
  A replacement test id is `<test file stem>::<check name>`; `-` is allowed only for a block that tests a deleted
  feature (D3, direction). `until` = the package whose landing ends the entry (for a block of a test file that package
  owns and will fix itself).
- The runner: a retired block is not executed. Its status is RETIRED when the replacement exists and passed in the
  same run, FAIL when the replacement exists and failed, RETIRED_PENDING when the replacement's file does not exist yet.
  An entry whose `until` package has landed is ignored (the block runs). Integration mode: RETIRED_PENDING is a FAIL.
- Integration mode: `TAHOEMAP_INTEGRATION=1` or `run_tests.py --integration`.

---------------------------------------------------------------------------------------------------------------------

## 9. Common acceptance expectations of every package

Each package's acceptance (build step, before delivery) includes, besides its own spec's tests:
1. `tests/test_contract.py` (static and on a fresh fixture run): no FAIL; LEGACY and SKIP only for modules and checks
   of packages not yet landed.
2. `tests/run_tests.py --seed 0`: no FAIL; every block the package broke is retired with a replacement in its own
   tests (or pending, naming the package); counts printed in the delivery.
3. Its own rules tests (named in its spec): PASS.
4. Invariance up to its stage: `tests/test_invariance.py --to <last stage it owns, or for surface packages its own
   stage>` with variants R, N, K, P, D, S, X and `chunks:min`, `chunks:7` (plus `K:options` for the packages from
   xref on: xref, validate-genotype, vault, map, lookups, explorer-data, explorer-app; OBJECTIVITY-5): `Report.ok()` for the files of every
   converted stage up to that stage, its own included. Packages with no stage (harness, docs, lookups, integration):
   lookups runs every look-up on the base and each variant and compares the printed text (`labels_mapped`).
5. Inert up to its stage: `tests/test_inert.py --to <same stage>` modes `blank`, `random:1`, `extreme`, `min_cells`:
   `Report.ok()` and the flag layer changed; for the packages from xref on also the option base of 1.4
   (`<mode>:options`).
6. Scale: `tests/test_scale.py --stages <owned stages>` with `--genes 62713 --zero-read-tokens 200
   --low-read-tokens 200` and `TAHOEMAP_TEST_CHUNKS=min`: measured peak RSS `<= 1.10 x mem_need + 0.10 GB` and
   `mem_need <= 3 x measured + 0.5 GB`; final output bytes within 10 % + 1 MB of `disk_bytes` (temporaries excluded;
   keys with a `disk_bound`: measured <= bound, 3.1.5);
   largest temporary within 10 % + 1 MB of its `tmp_bytes` entry; `need()` at `REAL_DIMS` reported.
7. Line length <= 120 (`*.py`, `tahoe`, `tahoemap/explorer_app/**`), no model names (8.5), no `BANNED_WORDS` in its
   outputs, docstrings, registry entries and FileSpec definitions.
8. Import compatibility (`test_contract.imports_resolve`) and file compatibility (legacy units declared, 7.2).
9. Its docs: `docs/flags/<package>.md` regenerated; its stage READMEs generated by `schema.readme`.
10. Its delivery file complete (8.4).
Integration (round 9) runs all of them for every stage at real width where the machine allows (4 CPUs, 15 GB here;
`test_scale` at `--genes 62713`), with integration mode on (zero SKIP for required checks, zero LEGACY,
zero RETIRED_PENDING, zero `legacy:` units, empty `DEPRECATED` dicts after the final requests), plus the PC upgrade test.

---------------------------------------------------------------------------------------------------------------------

## 10. Dispositions of the items routed to the contract

#### CORE-01 — SCHEMA — package `contract`
`common.STAGES` = build, effects, tensor, tables, embed, relations, graph, comparisons, reference, xref, validate,
vault, map, explorer (2.1); the layout comment is rewritten without "probable" or "acts on"; `active_stages()` applies
the legacy substitutions until the packages land. Test: `test_contract.stage_order`.

#### CORE-02 — FLAG — package `contract`
Every flag is a registry entry (id, level, stage, source, function, rule, definition, inputs, thresholds, fields,
template; section 4) in `tahoemap/data/flags_registry.json` plus parts; there is no artifact/caveat class. The legacy
tuples stay importable as deprecated names (3.7) until their consumers convert. Test: `test_contract.flags_registry`.

#### CORE-03 — FLAG — package `contract`
`has_artifact` is no longer a selector: converted modules must not use it (`test_contract.ft_scan`); flags exist only
as flag-role units (4.4); consumers convert in their own packages (tables writes every row and value). It stays
importable, deprecated, until the last legacy consumer lands.

#### CORE-06 — SCHEMA — package `contract`
`common.log10_p_from_z`, `common.bh_log10`, `common.q_from_log10` give float64 `log10_p` / `log10_q` twins computed
before any cast; `fmt_q(log10_q=...)` prints from the log form (3.1.8). Stage packages write the twins (role
`statistic`); `Q_ZERO` is deprecated.

#### CORE-10 — LABEL-FREE — package `contract`
`keys.label_free_seed(purpose, *ints)` (3.3.5) refuses str/float parts; `test_contract.seeds` checks literal purposes
and that converted modules do not call `stable_seed`. Callers convert in space, comparisons, validate-genotype,
lookups.

#### CORE-11 — DELETE — package `contract`
`in_use_text` names no review run; `lock_state`'s docstring names only `OUT/.pipeline.lock`; the review-lock case is
removed.

#### CORE-13 — FIX — package `contract`
`common.write_json` converts the listed types and raises `TypeError` on any other type, naming the key path (3.1.6).
Test: `test_contract.write_json` (a set, an object and a NaN case).

#### CORE-14 — SCHEMA — package `contract`
`common.Dims`, `dims_of`, `chunk_size` (with `TAHOEMAP_TEST_CHUNKS=min|<k>`), `Need`, `mem_need`, `disk_need`
(temporaries separate), `free_disk_bytes`, `memory_gb_default`, `peak_rss_mb`, `open_array`, `write_array`,
`write_table`, `PartWriter`, `read_rows`, the vehicle rule, key and registry helpers in `keys.py`, `flags.py`,
`schema.py` (section 3). Converted stages use them; `test_scale` measures them.

#### CORE-16 — KEEP + SCHEMA — package `contract`
The 'DMSO' prefix stays the default rule; `--vehicle LABEL` names the vehicle; one implementation
(`common.vehicle_rule`, `is_vehicle`, `vehicle_record`, 3.1.4); recorded in `build_info.json` (by core) and every stamp
(`vehicle`, 2.5). Tests: variant D, `test_contract.vehicle`.

#### CORE-17 — FIX — package `contract`
One definition per constant: numeric parameters are module constants registered once as `Param` (5.9); flag
thresholds exist only in the registry and are read only by FLAG_FUNCTIONS through `flags.threshold` (4.5).
`test_contract.one_definition` and `ft_scan` enforce it; core removes the duplicate `MIN_CELLS`, `LFC_MIN` and the
`getattr(T, "COMP_MIN_CPM", 10.0)` fallbacks in its own files.

#### CORE-107 — FIX — package `contract`
Build and effects have separate versions (`stream.VERSION`, `atlas_core.VERSION`, 2.4) once core converts; core bumps
the effects version; `--reuse-atlas` adopts the build only, never effects (`cli.adopt_reused`). Test:
`tests/test_upgrade.py` (integration) and a `test_contract.cli` unit case.

#### CORE-123 — DELETE — package `contract`
The `review` command, its options (`--kinds` .. `--tables`) and help are removed from `cli.py`; `duplicate` stays with
neutral wording. Test: `test_contract.deleted` (parser has no `review`).

#### CORE-124 — DELETE — package `contract`
The vault/map stale rule through `vault.review_fingerprint` is removed from `cli.stage_state`.

#### CORE-126 — FLAG + OPTION-OFF — package `contract`
`--min-cells` stays a RESULT option of effects whose value is the flag threshold `min_cells` (4.5; inert mode
`min_cells`); `--exclude-plates` (alias `--unreliable-plates`) defaults to no plate once effects is converted, help text
without "unreliable" (2.7).

#### CORE-131 — SCHEMA — package `contract`
`--vehicle` (effects and later), `--with-suite-lists` (xref, validate), `--with-tahoe-de` (xref), `--xref-parts` (xref),
`--memory-gb` (recorded only), `--skip` (recorded), each with its RESULT/RECORDED declaration (2.7); parser choices
follow `STAGES` plus legacy `direction`.

#### CORE-133 — KEEP — package `contract`
Remembered options stay; every stamp records the options in force (2.5 `options`); the explorer header (explorer-data)
and `docs/method.md` (docs) list them from the stamps.

#### CORE-134 — KEEP + TEST — package `contract`
`os._exit(0)` after a look-up stays; `test_contract.lookups_write_nothing` runs every look-up and `dossier` (every
KIND, with and without `--json`; S5) on the fixture run and checks that no file under OUT or the working folder is
created or changed (path, size, mtime listing; the OUT-top run-fact files included: look-ups take no pipeline lock and
start no run log, FEASIBILITY-13) and the exit code is 0; a second pass runs on a read-only copy of OUT (files and
folders without write permission), where any write raises.

#### CORE-138 — DELETE — package `contract`
The review layer's API client leaves `PKGS` in `tahoe` and `requirements.txt`.

#### CORE-139 — DELETE — package `contract`
`tahoe review`, `job_is_review`, `review_lock_pid`, `not_a_key`, `cmd_review` and the API-key handling are deleted;
`abs_paths` stays for `duplicate --repo`.

#### CORE-140 — DELETE — package `contract`
The review branches of `log`, `stop` and `status` in `tahoe` are deleted.

#### TABLES-112 — NUMBERS-ONLY — package `contract`
The `FLAG_TEXT` sentences are replaced by registry templates with numbers and definitions only (4.2, 4.3); the tables
package writes its neighbour-well and translation entries in its own part; `FLAG_TEXT` is deprecated.

#### TABLES-113 — FLAG — package `contract`
No grade of flags: entries carry id, rule, source and level as data; nothing outside the flag layer reads levels or
sources to select values (`ft_scan`).

#### TABLES-114 — XREF — package `contract`
Reference runs after comparisons (2.1); `xref_registry.check_numeric_tree` proves tables (and every numeric module)
reads no reference/ or xref/ path; `numeric_beside_xref` proves it on a run.

#### DIRECTION-109 — TEST — package `contract`
`test_contract.schema_complete` fails on any column, key or array a converted stage writes without a FileSpec entry
(5.2); a README generated by `schema.readme` cannot omit a column.

#### VALIDATE-REFERENCE-04 — SCHEMA — package `contract`
Validate is a registered consumer: its `XrefUse` records (in `schema_parts/validate_genotype.py`) list each
reference/xref file and column it reads; it reads them through `xref_registry.read`; its outputs' FileSpecs give xref /
statistic roles. Test: `test_contract.xref_uses`.

#### VALIDATE-REFERENCE-105 — FIX — package `contract`
`write_json` writes NaN and infinities as `null` (`allow_nan=False` after conversion); FileSpecs declare such keys
`nullable`.

#### VAULT-30 — DELETE — package `contract`
`cli` no longer imports `vault.review_fingerprint`; the vault package deletes the function in round 6.

#### MAP-119 — DELETE — package `contract`
The stale rule goes from `cli.py` in round 1; the map package removes the stamp key `review` in round 7 (no reader is
left after round 1).

#### LOOKUPS-EXPLORER-04 — SCHEMA — package `contract`
Run constants a surface prints come from the stage's `info.json["parameters"]` / `flag_thresholds` or from
`schema.param` (surface-only parameters such as `SPECIFIC_MIN_CPM`, registered once by lookups); no re-declaration in
`query.py` or JS (5.9, `test_contract.one_definition`).

#### LOOKUPS-EXPLORER-38 — SCHEMA — package `contract`
The count printed beside `REPRO_FDR` uses a registered relations parameter from `relations/info.json["parameters"]`,
never a literal 0.05 (5.9).

#### LOOKUPS-EXPLORER-78 — NUMBERS-ONLY — package `contract`
The flag dictionary is the registry: per id its rule, inputs, thresholds and template (4.2); `explorer.FLAG_WORDS` is
replaced by registry data in the explorer's meta (explorer-data); no verdict words (A5 check on the registry).

#### LOOKUPS-EXPLORER-102 — KEEP — package `contract`
The "token without words" check becomes `test_contract.flags_in_outputs`: every flag id in a flag-role unit exists in
the registry and renders; a missing id is a FAIL (not a warning).

#### LOOKUPS-EXPLORER-114 — SCHEMA — package `contract`
One citation record, `common.CITATION`; explorer and export read it once explorer-data converts (`CITE` and the
fallback deleted).

#### LOOKUPS-EXPLORER-122 — SCHEMA — package `contract`
`d/core.js` meta is generated from the parameter and threshold records (5.9); the pages stop with an error box when a
constant is missing.

#### LOOKUPS-EXPLORER-154 — SCHEMA — package `contract`
The page copies (REPRO_*, z clip 8, MIN_LINES 5, MIN_SIG_BETA 20, min_active 10, PAIR_*) are deleted by
explorer-app; every value comes from the meta record; `test_contract.one_definition` scans the JS files.

#### LOOKUPS-EXPLORER-214 — TEST — package `contract`
`test_contract.explorer_paths`: the path scheme is one record (`EXPLORER_PATHS` in `schema_parts/explorer_data.py`);
for each kind, `links.data_path(kind, key)` equals the record's template, the explorer writes the record into its JS
data (`d/paths.js`) and the JS files contain no path templates of their own (scan); explorer-app's browser test
decodes one file per kind through the page. SKIP before explorer-data lands (the JS part before explorer-app lands;
required in integration).

#### REVIEW-DATA-DOCS-147 — TEST — package `contract`
`test_contract.lists_off_on`: on the fixture run (suite lists off by default) every stage finishes and every reader of
`control_sets.json` outputs (validation control sets, line controls, comparisons, explorer, vault) completes with
empty sections, and no unit or flag of source `suite_list:*` (the heuristic name rules `suite_list:name_rules`
included, OBJECTIVITY-15) exists; then `--from xref --with-suite-lists` on a copy: the suite-list files exist,
labelled `source = suite_list:<list>`, and every later stage finishes.

#### REVIEW-DATA-DOCS-160 — TEST — package `contract`
The same check covers `drug_classes.json` readers: with classes off, class columns are empty (or absent per
FileSpec `when`), no suite-list flag ids appear, and every stage and look-up finishes.

#### REVIEW-DATA-DOCS-180 — FLAG — package `contract`
The cap rule is `common.cap_rows` / `common.k_of_n` (3.1.9): the first n rows of the declared order, no flag-dependent
additions; `cap_keep` is deprecated.

#### REVIEW-DATA-DOCS-302 — TEST — package `contract`
The tie rule beyond the value is the entity key (3.3.4); `test_contract.keys` (top_k with ties) and variants P and K
check it.

#### REVIEW-DATA-DOCS-380 — TEST — package `contract`
`surfaces.py` keeps `build()` and `summary()` and imports `comparisons_view` lazily; `test_contract.imports_resolve`
covers the import; `tests/test_surfaces_rules.py` (surfaces-base) checks build/summary output, with the comparisons
section SKIP until comparisons lands and required in integration.

#### TESTS-25 — FIX — package `contract`
The ARTIFACT_FLAGS assertion is replaced by `test_contract.flags_registry`; `tests/test_port.py` is deleted by core
in round 2 (it holds the old assertion until then).

#### TESTS-49 — TEST — package `contract`
`checks.atlas_flag_users` becomes `test_contract.ft_scan` over every module (4.7); the harness retires the old block
with that replacement.

#### TESTS-50 — FIX — package `contract`
`checks.code_flags` becomes `test_contract.flags_registry`; retired by the harness with that replacement.

#### TESTS-67 — FIX — package `contract`
`test_contract.stage_order` compares `STAGES` with 2.1 and `check_numeric_tree` proves no numeric stage reads
reference or xref; the checks.py stage-order block is retired with that replacement.

#### TESTS-139 — FIX — package `contract`
Neighbour-note checks read the text through `flags.render` of the tables entry; the old block of `test_surfaces.py` is
retired by the vault package with `test_vault::flag_text` as replacement.

#### TESTS-145 — FIX — package `contract`
Map flag texts are checked against `flags.render`; class lines only with `--with-suite-lists`; the old block is retired
by the map package with `test_map::flag_text`.

#### TESTS-157 — FIX — package `contract`
Explorer flag checks compare flag ids and rendered templates from the registry, no `clean`; the old block is retired by
explorer-data with `test_explorer_rules::flags`.

#### TESTS-202 — FIX — package `contract`
The README stage-stamp order is checked against `common.STAGES`; the old `test_export` block is retired by
explorer-data with `test_explorer_rules::readme_stage_order`, and `test_contract.stage_order` covers the list.

---------------------------------------------------------------------------------------------------------------------

## 11. `tests/test_contract.py` checks (summary)

Static (`--static`): `stage_order`, `signatures`, `flags_registry`, `flags_doc`, `schema`, `ft_scan`, `numeric_tree`,
`xref_uses`, `imports_resolve`, `seeds`, `one_definition`, `deleted`, `vehicle`, `write_json`, `keys` (unit part),
`cli` (parser: options, choices, no review, reuse adopts build only, option records shared by commands, no
process-wide warnings filter), `line_length`, `no_model_names`, `deprecated_unused`, `legacy_inventory`,
`identifiers` (schema part: Col names, Param names, options, registry ids; 1.6), `flags_random_blocks` (4.6: random
mode on a dense level of 2**25 positions allocates no float64 array; on a sparse level it sets only evaluated
positions).
On a finished fixture run (`--out OUT`): `schema_complete`, `twins`, `keys` (output part), `flags_in_outputs`,
`numeric_clean`, `identifiers` (column names and JSON keys found in outputs), `legacy_units`, `stamps` (2.5 fields
present; options in force; vehicle; build record), `xref_writes`, `numeric_beside_xref`, `lookups_write_nothing`,
`lists_off_on`, `explorer_paths`, `preflight_peak` (2.8: removed files recorded in `info.removed_unmatched`; the peak
formula on a two-stage toy plan with a shrinking stage).
Every check prints its counts by status; `TEST = {"package": "contract", "kind": "output", "required": "land"}`.
