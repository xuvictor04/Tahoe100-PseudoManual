# Delivery: harness (round 1)

Branch `obj/harness` from `finalized` cfecd526. Built in parallel with `contract` (which landed first, 28660cba):
every contract module the harness uses (`tahoemap.schema`, `keys`, `flags`, `common.mem_need`,
`tests/test_contract.py`) is imported lazily, and its absence gives SKIP or LEGACY with the reason, never a FAIL of
its own.

Fix step: the review `plan/reviews/harness.md` (H1-H12) is answered there and in section 11; sections 2, 6, 8 and 9
give the numbers after the fixes.

Land repair 1 (section 12): `contract` landed first (28660cba); `finalized` is merged into `obj/harness`, the
requests contract--2 and contract--3 are applied, and section 6 gives the acceptance on the merged tree.

## 1. Files

All within the owned list of `plan/spec/read/harness.md` (0.1); no other package's file is touched.

| Kind | Files |
|---|---|
| changed (12) | `tests/__init__.py`, `tests/run_tests.py`, `tests/pipeline_with_fixtures.py`, `tests/checks.py`, `tests/make_synthetic_tahoe.py`, `tests/tahoe_meta_snapshot.py`, `tests/test_fix_back.py`, `tests/test_surfaces.py`, `tests/test_explorer.py`, `tests/test_explorer_browser.py`, `tests/test_export.py`, `tests/test_windows.py` |
| unchanged (owned) | `tests/fixtures/reference_cache/chembl_drugs.json`, `tests/fixtures/reference_cache/Homo_sapiens.GRCh38.112.gtf.gz` (bytes unchanged, as 10.2 requires) |
| created (16) | `tests/_helpers.py`, `tests/compare_outputs.py`, `tests/relabel_synthetic.py`, `tests/test_invariance.py`, `tests/test_inert.py`, `tests/test_scale.py`, `tests/test_harness.py`, `tests/retire/blocks.tsv`, `tests/requirements-test.txt`, `tests/synth_plants/__init__.py`, `tests/retire/README.md`, `tests/retire/harness.txt`, `tahoemap/schema_parts/harness.py`, `docs/testing.md`, `tools/cut_reference_fixture.py`, `tests/fixtures/reference_cache/README.md` |
| deleted | none |
| plan files | `plan/requests/harness--final.md`, `plan/requests/harness--1.md`, `plan/deliveries/harness.md`, `plan/reviews/harness.md` (the review, with the responses); answers in `plan/requests/contract--2.md` and `contract--3.md` |

`tahoemap/schema_parts/` has no `__init__.py` yet (contract creates it); `harness.py` there holds only
`PACKAGE = "harness"`.

## 2. Audit items (74) and how each was done

| Item | Disposition | Where (file, function) | Test |
|---|---|---|---|
| SPACE-119 | TEST | `compare_outputs`: tie groups (order role), `PairRule` edges as unordered pairs, multisets for module key lists and tied node coordinates | `test_harness::compare_controls` (64 controls, numbers 0-28) |
| DIRECTION-108, VALIDATE-REFERENCE-106, -143, MAP-134 | TEST | `compare_outputs`: run facts excluded only by declared role / exact path (no time pattern of its own); containers decoded by kind (tsf through `tahoemap.tsf_reader`, html `tm-data` block, js call; review H8) | controls 7 and 25-27 of `compare_controls`; `test_invariance --to <stage>` once the stages convert |
| VALIDATE-REFERENCE-05 | TEST | `compare_outputs`: `label_rule` units RULE in N and K, DIFF elsewhere | `compare_controls` |
| VALIDATE-REFERENCE-89, TESTS-17 | TEST / FIX | `_helpers.Planted`; `run_tests` passes `--truth` only while validate is legacy (`H.stage_converted("validate")`) | `truth_identities`; run_tests |
| MAP-151 | TEST | html, js and tsf containers decoded in `compare_outputs` (the inner set from `schema.load().inner_specs`); `test_scale --stages map` supported | invariance / inert / scale when map converts |
| REVIEW-DATA-DOCS-27 | TEST | `test_harness::orphan_helpers` (integration) | integration only: today 5 of 68 functions without a caller (`common.load_npy`, `tlib.py_cmd`, `tlib.mark_unreliable`, `tlib.dose_text`, `tlib.null_threshold`) |
| REVIEW-DATA-DOCS-329 | FIX | `docs/testing.md` section 9 (files in use on Windows and macOS) | text |
| REVIEW-DATA-DOCS-379, TESTS-208, -209, -210 | DELETE | `test_windows`: no `tahoemap.review` import, `keys` and `review_bits` cases and the second HTTP client removed; test_export's review checks one block (`test_export::review_copy`) | test_windows 43 checks |
| TESTS-01, TESTS-02 | TEST | generator `--plants`, `--extra-tokens`, `--zero-read-tokens`, `--low-read-tokens`, truth `added_tokens`; `test_scale::d5_tokens` | `plants_isolated`; `test_scale::generator`; d5_tokens SKIP until core |
| TESTS-03 | TEST | `gen_need`, `--print-need`; `test_scale` generator block | `test_scale::generator` PASS (peak 1.091 GB measured on the child's process tree, need 1.392 GB; data 0.52 GB) |
| TESTS-04, -05, -06, HARNESS-DOCS-N13 | NUMBERS-ONLY | truth sections `generator`, `entities`, `plants`, `added_tokens`, `cell_number_drop_drug_doses` (checks.py reads it); plugin `Plant.description` as data; prose keys kept for their legacy readers and listed in `plan/requests/harness--final.md` | `truth_numbers_only` (integration; 85 prose strings today, all in keys of the final request) |
| TESTS-08 | TEST | `Planted` (label, token, index, key, section, symbol, cell_name) | `truth_identities` PASS (1,047 identities on the base OUT; 2,024 on toy K and P) |
| TESTS-09, -10, -16 | KEEP | seed lists and plant choices unchanged; plug-ins draw from their own streams (`synth_plants.STREAMS`, `GenCtx.rng`) | `generator_unchanged` (data bytes), `plants_isolated` |
| TESTS-11 | KEEP | `docs/testing.md` section 6 | text |
| TESTS-12, -13 | KEEP | `test_invariance --unread` (base data linked without the DE folder, run to comparisons, mode same) | SKIP until a stage up to comparisons converts |
| TESTS-14 | TEST | `test_harness::source_text_not_copied` (`APPROVAL_COLUMN` the one constant naming the column) | PASS: 4,548 OUT files, 0 hold one of the 93 distinct texts |
| TESTS-15 | TEST | relabel variant D, `--vehicle VEH_TF0` | `test_invariance::D` (SKIP: no converted stage; the cli lacks `--vehicle` until contract) |
| TESTS-18, -238 | FIX | `_helpers.to_status` (one rule), `NON_REQUIRED_WARN` holds one block | `status_mapping` (19 return forms; a SystemExit inside a block is its FAIL: `_helpers.BLOCK_ERRORS`), `warn_list` |
| TESTS-20, -83 | FIX | discovery by TEST dict; `LEGACY_SCRIPTS`; `checks.py` split into blocks | run_tests |
| TESTS-21 | FIX | `_helpers.run_streamed` (line-by-line log, process-group timeout, peak memory of the child's process tree, the method named in `peak_how`; review H2) | used by every driver; `test_harness::peak_measure` |
| TESTS-22 | FIX | `pipeline_with_fixtures.py` imports `STAGES` from `tahoemap.common` | run |
| TESTS-23 | FIX | `run_tests.fresh_cache` uses `remove_tree` | run_tests |
| TESTS-26 | FIX | runner maps test_port's "cannot read ... from git" exit to SKIP | run_tests (test_port PASS here) |
| TESTS-28, -110, -189 | NUMBERS-ONLY | docstrings of checks.py, test_fix_back, test_explorer_browser state inputs, rule and bound; blocks named by rule | `test_harness::texts_numbers_only` (docstrings of the owned files, printed texts of the harness modules, harness docs): 0 hits with the landed contract's `common.banned_hits` (review H9) |
| TESTS-29 | TEST | `run_tests --variant N|K` (variant data, `ctx.planted()`); checks.py reads planted entities through `Planted` (symbols, cell names, failed well, null gene) | not run at full width in this round (see 9) |
| TESTS-40, -174, HARNESS-DOCS-N01 | FIX | `_helpers.browser()` (Playwright; installed Chrome when no bundled browser); `tests/requirements-test.txt` | here Playwright is not installed: 24 browser blocks SKIP; with Playwright in a private venv, `test_explorer_browser.py` gave 18 PASS on the seed-0 OUT |
| TESTS-48, -168 | FIX | `checks._planted_null` and the failed well read the truth or raise; no fallback | run_tests |
| TESTS-87 | FIX | `[SKIP]` lines of legacy scripts counted | run_tests |
| TESTS-124 | FIX | test_direction case results through `to_status` | run_tests (25 test_direction blocks) |
| TESTS-129 | TEST | variants `chunks:min`, `chunks:7` | SKIP until a stage converts |
| TESTS-131, -186, -204 | FIX | older-output / missing-input cases give SKIP with the reason | run_tests |
| TESTS-172 | FIX | unreadable peak memory gives SKIP in test_scale | code path |
| TESTS-176 | FIX | `ANN_FIXTURE` neutral placeholders, structure-only checks | run_tests |
| TESTS-205 | FIX | `test_export::publish_ps1_end_to_end` platform windows | platform SKIP here |
| TESTS-212, -213 | TEST / FIX | test_windows real-OS mode (`real_os`, platform windows) | platform SKIP here; runs on the PC |
| TESTS-217 | KEEP | kept cases of test_windows | 43 checks PASS |
| TESTS-222 | TEST | `test_export::duplicate` | run_tests PASS |
| TESTS-229 | TEST | `pipeline_lock` refusal while the lock is held; `launcher_stop` | PASS |
| TESTS-233, REFERENCE-XREF-N11 | FIX / TEST | `tools/cut_reference_fixture.py`, fixture README; test_scale uses the fixture cache offline | `test_harness::reference_fixture` PASS (5 header lines, 295 genes, 94 synthetic drugs; the cutter reproduces the committed text) |
| TESTS-235 | TEST | compare_outputs, relabel_synthetic, test_invariance, test_inert, test_scale built | their runs below |
| TESTS-236 | TEST | `test_harness::rules_tests_present` (integration) | PASS (1 landed package: harness) |
| TESTS-237 | FIX | `tests/_helpers.py` (status helper, remove_tree, link_tree, toy tables); cross-file imports moved into blocks | run_tests |
| HARNESS-DOCS-N02 | TEST | `NON_REQUIRED_WARN` = the validate (c) block only | `warn_list` PASS; the block is the 1 WARN of run_tests |
| HARNESS-DOCS-N03 | KEEP | no CI workflow file | - |
| HARNESS-DOCS-N04 | FIX | run_tests data key hashes the generator, snapshot, every plug-in and the generator arguments | run_tests |
| HARNESS-DOCS-N05 | FIX | `test_inert` min_cells runs 1 and 100000 | code path |
| HARNESS-DOCS-N06 | FIX | plants draw from `GenCtx.rng` (synth_plants API) | `plants_isolated` |
| HARNESS-DOCS-N07 | DELETE | `tests/test_review.py` is not run by run_tests (no TEST dict; not in LEGACY_SCRIPTS) | run_tests |
| HARNESS-DOCS-N08 | TEST | `test_scale --timeout-min` (default 360), minutes printed | code path |

## 3. Contract parts added
None. The schema part `tahoemap/schema_parts/harness.py` is the marker only (no FileSpec, option, parameter, flag,
command, xref record, axis, entity or label rule; harness writes nothing in OUT).

## 4. Retire entries
None: `tests/retire/harness.txt` holds comments only (harness changes no assertion). The inventory
`tests/retire/blocks.tsv` lists 223 legacy blocks (id, file and e1e107c lines, owner, aliases, required, platform);
`run_tests --list-blocks` prints the same 223.

## 5. Deprecated names and legacy units kept
- Truth keys with prose (`planted_drug_effects_top_dose`, `expression_facts`, `extra_not_in_panel_spec`,
  `method_v3.*.expected`, `direction.*`, `neighbour_copy`, `translation_inhibitor`, `lineage_plant`, `broad_twin`,
  `toxic_drug_doses`, `generator_sha1`, `lines[].organ`, `lines[].tp53`): read by legacy `tahoemap/validate.py`,
  `tahoemap/vault.py`, `tests/checks.py` and the direction blocks; deleted by `harness--final` (round 9).
- `run_tests` passes `--truth` while `tahoemap.validate` is legacy (validate-genotype).

## 6. Test results (final head; `TAHOEMAP_TEST_MEMORY_GB=6`)

After land repair 1 (section 12): `finalized` 94764d58 (contract landed) merged into `obj/harness`; code at
ff70391b; logs under the work folder (`repair1/`).

| Command | Result |
|---|---|
| `python3 tests/test_contract.py --static` | 29 checks: 20 PASS, 9 LEGACY (legacy modules of packages not landed: numeric_tree, seeds, deleted, line_length, no_model_names, deprecated_unused, legacy_inventory, numeric_clean:code, lists_off_on:code), 0 FAIL; exit 0 |
| `python3 tests/run_tests.py --seed 0` | 278 PASS, 0 FAIL, 35 SKIP, 1 WARN, 14 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (283 s at 49340c24 with a clean tree, exit 0, summary printed; the same counts at ff70391b). WARN: the listed validate (c) block. SKIP: 24 browser blocks (Playwright absent), 2 platform blocks (`publish_ps1_end_to_end`, `real_os`), 6 test_contract checks of packages not landed (core, tables, xref, explorer-data), 2 integration-only checks of test_harness, the real-ChEMBL case of test_mechanisms. LEGACY: 14 test_contract checks on legacy modules and outputs. RETIRED (contract's entries): `checks::stage order ...` and `test_export::basic` (test_contract::stage_order PASS), `test_windows::files` (test_contract::in_use_text PASS). test_export: the 13 other blocks PASS (one platform SKIP) |
| `python3 tests/test_harness.py` | 19 PASS, 0 FAIL, 2 SKIP (31 s): compare_controls 64 controls (numbers 0-28), 0 wrong; p99_exact 34 arrays, 0 unequal; status_mapping 19 return forms and a SystemExit, 0 wrong; generator_unchanged 44 files 0 differ, 30 of 32 keys 0 changed, 2 keys by their new definition; compare_memory table 0.556 GB / 0.90 (2.3 s), array 0.200 GB / 1.0 (4.5 s); peak_measure 0.006 GB (< 0.1) and 0.330 GB (0.3..0.45); glob_bytes_once 650 B; inert_base_flags 6 bases, 0 wrong; texts_numbers_only (contract's `common.banned_hits`) planted probe 2 hits, 24 files, 0 hits. SKIP: truth_numbers_only and orphan_helpers (integration only; orphan_helpers now lists 6 functions, `common.stage_records` of the contract among them) |
| `python3 tests/run_tests.py --list-blocks` | 223 legacy blocks, equal to `tests/retire/blocks.tsv` |
| `python3 tests/test_invariance.py --to explorer` | 9 SKIP (R, N, K, P, D, S, X, chunks:min, chunks:7): no converted stage up to explorer (contract 8.6 HD-C10) |
| `python3 tests/test_inert.py --to explorer` | 4 SKIP (blank, random:1, extreme, min_cells): no flag unit |
| `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages build,effects --genes 62713 --zero-read-tokens 200 --low-read-tokens 200 --memory-gb 6` | 1 PASS (generator: regenerated in 0.8 min, data 0.52 GB, peak 1.117 GB measured on the child, need 1.392 GB), 2 LEGACY (build, effects: need() missing), 1 SKIP (d5_tokens); 1.6 min |
| `python3 tests/test_windows.py` | 43 checks, 43 PASS; blocks 12 PASS, 1 platform SKIP (`real_os`) |
| line length (characters) of the 31 changed paths; model-name pattern on them | 0 lines over 120; 0 hits |

Before the land (fix step, harness alone at 41e3b130): run_tests 257 PASS, 0 FAIL, 30 SKIP, 1 WARN (251.2 s);
test_harness 18 PASS, 0 FAIL, 3 SKIP; test_contract not on the branch (DEFERRED).

Smoke runs of the paths that round 1 does not reach (forced pipelines, work folder of their own, before the fix
step): `test_invariance --force-run --variants R,chunks:min --to build --unread --dossier` ran the base and both
variants (0 compared units: SKIP; dossier SKIP, the cli has no dossier command; unread SKIP); `test_inert
--force-run --modes blank,min_cells --to build` ran three pipelines (SKIP: no flag unit); a random mode with
`--genes` exits 2. The fix step's comparison paths (arrays, tables, stage-less files, containers, variant X, the
blank rule) are covered by the toy controls and checks above until a stage converts.

## 7. need() at REAL_DIMS
harness owns no stage. `test_scale` writes `need_real.json`; today every stage is legacy (`{"legacy": true}`).

## 8. Measured times
run_tests seed 0 251.2 s (data cached); test_harness 29 s; test_windows 2 s; browser cases (private venv, before the
fix step) 18 PASS. Measured with `run_streamed` (the child's process tree): generator at fixture width 30 s, peak
0.96 GB, 0.34 GB of data; at real width (62,713 tokens) 51 s, peak 1.114 GB, 0.52 GB of data (495 MiB; the 1.59 GB
printed before was the same data counted once per folder above each file, review H10); relabel_synthetic at fixture
width P 0.657 GB (42 s), K 0.610 GB (9 s), at real width P 0.695 GB (52 s), K 0.671 GB (11 s).

## 9. Known limits, deviations and rule-caused failures
- `test_harness::generator_unchanged` (review H1): every file under `data/` and `metadata/` is byte-identical to
  e1e107c (44 files) and 30 of the 32 e1e107c truth keys are equal; the two keys the spec itself changes are checked
  against their new definitions instead of their e1e107c values: `generator.file` equals the e1e107c `generator`
  string (4.3 names a new section `generator`) and `generator_sha1` equals the sha1 of the current generator and
  snapshot (4.1 and 4.2 edit them).
- compare_outputs tables (review H4): rows are aligned with numpy (one id per row, one sort, a binary search); the
  row-group streaming in step of 80 2.2 step 2 is not implemented, because the alignment meets the 2.6 bound without
  it: 5,000,000 rows peak 0.556 GB against 0.90 GB; by linear extrapolation `level_pairs` at 18.4 M rows needs about
  1.8 GB against its 2.5 GB bound (not measured: no converted stage writes it yet).
- compare_outputs arrays (review H3): `.npy` files are read with plain reads in blocks of about 1 Mi elements, not
  through a memory map (every touched page of a map counts as resident memory); Fortran-ordered and object arrays
  fall back to a memory map.
- relabel_synthetic (review H11): peak 0.61 to 0.70 GB (section 8) against the 0.2 GB that 80 10.5 states; the peak
  is the same at both widths (each data file is read whole and rewritten; P shuffles the rows inside each file). It
  fits the 6 GB test budget; not reduced in this round.
- `texts_numbers_only` (review H9): scans the docstrings of every owned file, the owned docs, and the printed texts
  (return values, `print` and `check` arguments) of the harness's own modules; the printed texts of the legacy
  blocks in the shared test files are the e1e107c output words those blocks test, rewritten by the packages that own
  the blocks (`tests/retire/blocks.tsv`). Identifier spans are removed as in contract 1.6, but backticked text with a
  space and headings in capitals are scanned as prose (stricter). Runs with the landed contract's
  `common.banned_hits`: 0 hits, planted probe 2 hits.
- test_inert's blank rule (review H12) reads the base through the FileSpecs (`compare_outputs.flag_units_set`), not
  through `flags.read_mask`, so it works for the toy specs of `inert_base_flags` and for sparse flags too.
- Toy data of test_harness: the spec's `--plates 2 --lines 10 --cells 5 --genes 200` is refused by the e1e107c
  generator (plates 3..12; genes >= 429, and the design asserts fail below about 1,000 genes and 12 lines); the toy
  is `--plates 3 --lines 12 --cells 5 --genes 1000`.
- `truth_identities`: the failed well, its sample and the vehicle are absent from `wells.csv` / `drugdose.csv` of the
  legacy OUT by design; they are matched in `failed_wells.csv` and in the vehicle rows of `wells.csv`, and listed in
  the detail.
- `plants_isolated`: `sample_metadata.parquet` and the DE table summarise the edited cells, so only the edited
  well's rows may change there (1 and 608 rows); every other byte is equal. A real leak was fixed on the way (with a
  plug-in, per-cell UMI means were computed in float64 for every well).
- `test_scale`: the temporaries rule is two-sided (contract 9 item 6, which wins over the area text); legacy stages
  are not run unless a converted stage needs them. The xref `phase_minutes` are printed; the extrapolation of
  60-validate 8.3 step 7 is not computed. The converted-stage path has not run (no stage is converted).
- `--dossier` / `--lookups` (invariance and scale): the command forms for a drug-dose (`dossier dd DRUG DOSE`,
  `similar DRUG DOSE`) are assumed until surfaces-base defines them.
- `run_tests --variant N|K`: implemented, not run in this round.
- `launcher_stop` uses the bash `tahoe` wrapper (there is no `python -m tahoemap stop`); SKIP where bash is absent.
- `tests/tahoe_meta_snapshot.py` was reflowed to 120 characters (values unchanged, checked by comparison).
- Browser blocks SKIP in this environment (Playwright not installed system-wide; installing it would change the
  shared environment of the other builder).

## 10. Requests
- Filed: `plan/requests/harness--final.md` (standing, round 9: the truth's prose keys); `plan/requests/harness--1.md`
  (land repair 1, to contract: delete the `test_windows::files` entry of `tests/retire/contract.txt`, whose block
  passes again on the landed `common.in_use_text`).
- Applied (land repair 1, section 12): contract--2 (test_export's first export as session setup; SystemExit inside
  a block is that block's FAIL), contract--3 (toy outputs never read `tahoemap.keys`; peak of the child, done in H2;
  test_windows files on the new FileInUse text). STATUS and ANSWER set in the request files.
- Depended on contract (`tests/test_contract.py`, `common.mem_need`, `dims_of`, `REAL_DIMS`, `STAGE_DIRS`, `keys`,
  `flags`, the cli options `--memory-gb`, `--vehicle`, `--with-suite-lists`, `--with-tahoe-de`, `--exclude-plates`),
  landed in 28660cba; open: surfaces-base--1 (the `dossier` command). The fix step uses further
  contract names that the spec already defines (no new request): `common.banned_hits`, `common.NUMERIC_STAGES`,
  `schema.load().inner_specs`, `keys.tie_rep`; and explorer-data's `tahoemap.tsf_reader` (`read_shard`, `unwrap`,
  `decode`) for TSF containers.
- Written in the fix step: none (every finding was in harness-owned files).

## 11. Review responses

Every response was reproduced first (the review's probe or check), fixed in owned files and covered by a check that
fails on the old code. Runs with `TAHOEMAP_TEST_MEMORY_GB=6`.

- H1 - fixed (a19990cb). `generator_unchanged` keeps the byte comparison of the 44 files under `data/` and
  `metadata/` and compares 30 of the 32 e1e107c truth keys by value; the two keys the spec changes are checked against
  their new definitions: `truth["generator"]["file"]` equals the e1e107c `generator` string
  (`tests/make_synthetic_tahoe.py`), and `truth["generator_sha1"]` equals the sha1 of the current generator and
  snapshot files, computed by the check itself (`generator_sha1()`). Cached data written by another generator is
  regenerated into `harness/gen_seed0`. Test: the check (PASS: 44 files, 0 differ; 30 of 32 keys, 0 changed; both
  new definitions hold); a probe with `generator.file = "x.py"` gives FAIL.
- H2 - fixed (93d5d088). `_helpers.run_streamed` measures the child's process tree: on Linux VmHWM (per address
  space) and the summed VmRSS of the child's process group from `/proc` every 0.05 s (`_TreePeak`); `wait4`
  `ru_maxrss` is used only when it exceeds the parent's own high-water mark at start; Windows keeps `peak_wset`;
  elsewhere `ru_maxrss` is named an upper bound. `RunInfo.peak_how` names the method in every detail
  (test_scale, compare_memory). `compare_memory` gives SKIP when nothing was compared. Reproduced: parent holding
  1.5 GB, child `pass` -> 1.534 GB before; 0.002 GB after (child at 0.4 GB -> 0.430; grandchild at 0.6 GB -> 0.644).
  Test: new check `test_harness::peak_measure` (parent holding 0.5 GB: child `pass` 0.005 GB < 0.1; child holding
  0.3 GB 0.330 GB in 0.3..0.45).
- H3 - fixed (c7cd6a7f). Arrays are read block by block (`ArraySource`: plain reads of about 1 Mi elements, no
  memory map, whose touched pages count as resident memory); a tied axis other than axis 0 is ordered inside each
  tie group from block passes (the groups of both runs together, `_tie_groups`), a tied axis 0 by its row order; the
  whole array is never materialised; the p99 scale is exact (`scale_source`, multi-level histogram). Reproduced:
  review probe p3 (0.32 GB per run with 200 tied genes: +1.98 GB). Test: `compare_memory` case 2 (4000 x 20000
  float32, 200 tied genes permuted, mode invariance P): peak 0.199 GB against 1.0; controls 21 (tied slices swapped
  SAME; a value inside a tied slice DIFF; untied slices swapped DIFF); `p99_exact` 34 arrays, 0 unequal.
- H4 - fixed (71e360c8, 2fcf2a6b). Tables are aligned with numpy: key columns coded consistently across both runs
  (`_codes_union`), combined into one integer id (mixed radix, or dense codes beyond 2^62), one argsort per side and a
  binary search on (id, occurrence); duplicate keys are ordered by their compared values; values are compared in
  chunks of 1 Mi rows; parquet columns are read row group by row group with the Arrow pool released. Reproduced:
  review probe p2 (3 M rows +1,841 MB). Test: `compare_memory` case 1 (5,000,000 rows, three keys, rows permuted,
  mode same): peak 0.556 GB against the 2.6 bound 0.90 GB. Streaming row groups in step (2.2 step 2) is not
  implemented: the numpy alignment meets the bound (deviation in the delivery).
- H5 - fixed (c7cd6a7f). A unit of role key / key_ref with an entity is mapped through `ctx.rep` (tie_rep) block by
  block, and sorted along the last axis when the Col is `multiset`. Reproduced: probe p1 (`toy/nbr.npy`, DIFF 2 of
  4). Test: controls 22 (tied members exchanged SAME; a member replaced by an untied index DIFF; ordered members
  permuted DIFF; multiset members permuted SAME).
- H6 - fixed (90de72bd). Whenever a stage is compared, the FileSpecs without a stage are compared too (top-level
  files of OUT and the folders of stage-less specs: `run_options.json`, `stages/*.json`); a stamp only with its own
  stage; an undeclared file at the top of OUT is EXTRA. Reproduced: probe p4 (stamps differing, units only
  `toy/x.npy`). Test: controls 23 (a stamp value changed DIFF; `flags_mode.flags` changed in inert EXCLUDED_FLAG
  changed 1; `run_options.json` min_cells OPTION; the stamp of a stage not compared SAME; an undeclared top file
  EXTRA).
- H7 - fixed (8056129a). compare() filters variant X to `common.NUMERIC_STAGES` whether the stage list is given or
  not and lists the others in `Report.schema_only`; `test_invariance` puts them in the block detail with the result of
  `schema_complete`, and a schema_complete FAIL fails the block. Test: control 24 (X with the stage list given: a
  later stage differs -> not compared, `schema_only` lists it).
- H8 - fixed (46f6d54c). The inner set is taken from `inner_specs=` (toys) or `schema.load().inner_specs[name]`
  (list or `{"specs": [...]}`); the decoder is chosen by kind: tsf through `tahoemap.tsf_reader` (`<array>.npy`,
  `<table>.parquet`, `meta.json`, `header.json`), html by the `tm-data` block (`<key>.json`, or `<key>.parquet`
  when declared) with the remaining shell compared by its text rule, js by its `TAHOE_SHARD` line or the JSON
  arguments of its call; the decoded folders are compared as a tree. NOT_COMPARED (with the reason) remains for no
  inner name, an undeclared set, another kind, or a decoder module that is absent. Reproduced: probe p5. Test:
  controls 25 (html: rows permuted and a run_fact changed SAME; a tm-data value DIFF; the shell DIFF), 26 (js call:
  rows permuted SAME; a value DIFF), 27 (tsf: labels relabelled SAME; an array value DIFF; an undeclared set
  NOT_COMPARED).
- H9 - fixed (468c6eba, 889bc594). The docstrings and printed texts name the e1e107c strings by where they are
  written (for example "the e1e107c direction heading vault.py writes", "the e1e107c sentence query.py prints"),
  the printed detail reads "planted cell-number-drop drug-doses shown with the e1e107c alert", the fixture README
  counts "129 action records (ChEMBL `drug_mechanism` rows)", and "driver" became "parent process". Reproduced: 36
  hits with the contract's `banned_hits`, and a 37th (`RAISED BY`) once headings in capitals were scanned. Test: new
  check `test_harness::texts_numbers_only` (docstrings of 24 owned files, printed texts of the harness's own
  modules, the harness docs; identifier spans removed; a planted probe must give 2 hits): with the contract's
  `common.banned_hits` 0 hits, planted probe 2 hits; SKIP on this branch while `banned_hits` is not landed.
- H10 - fixed (82388367). Root cause: `_helpers._glob_bytes("DIR/**")` counted each file once per folder above it
  (glob returns the folders and the files; each folder was walked), so the 0.495 GB of data read 1.59 GB; the same
  helper serves test_scale's disk and temporaries rules and test_invariance's disk precheck. It now counts each file
  once; test_scale regenerates a generator record without `disk_once`. Measured with the fixed helper: real width
  (62,713 tokens) 0.52 GB of data (495 MiB), peak 1.114 GB, 51 s; fixture width 0.34 GB, peak 0.96 GB, 30 s;
  `docs/testing.md` and the delivery print these. Test: new check `test_harness::glob_bytes_once` (files of 50 to
  300 B at depths 1 to 4: `DIR/**` 650 B; the old helper gives 2,700 B).
- H11 - reported, not reduced (deviation). Measured with `run_streamed`: fixture width P 0.657 GB (42 s), K 0.610 GB
  (9 s); real width (62,713 tokens) P 0.695 GB (52 s), K 0.671 GB (11 s). 80 10.5's 0.2 GB is not met: the peak is
  the same at both widths (whole data files are read and rewritten, P shuffles rows inside each file); it fits the
  6 GB test budget. Stated in `docs/testing.md` section 6 and the delivery.
- H12 - fixed (864df1a0). `test_inert._base_has_flag(base, stages)` reads the base itself through the FileSpecs
  (`compare_outputs.flag_units_set`: set positions of units of role flag / flag_tally, rows of flag record tables)
  and the blank block's detail names what it found. Reproduced: `flags.any_set` is not in the contract's flags.py, so
  the old function returned True for every base. Test: new check `test_harness::inert_base_flags` (6 toy bases: all
  unset and values only -> no change required; one mask position, a tally, a record row with fields, a key-only
  record row -> change required; the old function gives True for all 6).

## 12. Land repair 1

The land of round 1 (harness 41e3b130 squashed onto `finalized` 28660cba, where contract had landed) stopped on three
harness-owned failures, the ones the open requests contract--2 and contract--3 describe. All three were in harness
files; none was request-caused or rule-caused once the requests were applied.

| Land check as run by the land step | Root cause | Fix (commit) | Now |
|---|---|---|---|
| test_harness: compare_controls 30 of 62 wrong (NOT_COMPARED "keys of gene missing"); compare_memory table NOT_COMPARED x5 | `compare_outputs.Ctx.rep` called the landed `tahoemap.keys.tie_rep` on toy outputs (specs given), which hold no key tables; before the contract landed the ImportError branch gave the identity | toy outputs take `tie_rep=` or the identity and never read `tahoemap.keys`; real outputs unchanged; control 28 (old code: 31 wrong) (4ff6a762) | 64 controls, 0 wrong; compare_memory PASS |
| test_windows: files FAIL (42 of 43) | the check required "review run" in the FileInUse text, which the contract removed (CORE-11) | the line requires the file, the OS error, "Excel" and no review wording (95539426); request harness--1 to drop the contract's retire entry | 43 of 43 |
| run_tests --seed 0: exit 1, no summary (test_export review_copy, refusals FAIL, then SystemExit in force) | the contract retires `test_export::basic`, which also made the export the later blocks read; a SystemExit inside a block was not caught | `test_export.first_export` in the session setup, `basic` only checks it; `case`, `_helpers.run_block` (`BLOCK_ERRORS`) and run_tests' in-process calls catch SystemExit; status_mapping checks it (95539426, ff70391b) | 278 PASS, 0 FAIL; summary printed |

Steps: `git merge finalized` into `obj/harness` (fd112810, no conflict; only harness-owned files and harness plan
files differ from `finalized`); the three fixes; the answers of contract--2 and contract--3 (98e499cc); the
acceptance of section 6 on the merged tree. contract--2's note on `test_surfaces::lookup_wave3_checks` did not
reproduce (PASS in the land run and here). contract--3 item 2 (the child's peak) was already done by the fix step
(H2, 93d5d088; peak_measure and compare_memory PASS inside run_tests).

Land checks of contract 8.5 on the merged tree: 1. test_contract --static exit 0 (20 PASS, 9 LEGACY); 2. run_tests
--seed 0 exit 0 (0 FAIL); 3. own tests as in section 6 (no FAIL); 4. line length and model names on the changed
paths: 0 hits; 5. docs has not landed (not applicable).
