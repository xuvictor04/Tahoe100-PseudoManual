# Delivery: xref (round 5)

Updated in the fix step (contract 8.1 step 6) for the review `plan/reviews/xref.md` (findings XR-1 to XR-9, answered
there and in section 11). Sections 6 and 7 start with the fix step's numbers; the delivery's earlier numbers follow
them where they still hold. Updated again in land repair 1 (section 12: comparisons landed, request `xref--2`
applied, the comparisons fixture rows reported as request-caused, request `xref--10`; the land checks' numbers).

Branch `obj/xref` from `finalized` c9f98272 (contract, harness, core, surfaces-base, tables, reference, space and docs
landed). The package adds stage `xref` (`tahoemap/xref.py`, VERSION 1, CONTRACT 2.0.0) with the parts `effects` and
`crossref` (50-reference-xref sections 3-5), converts `tahoemap/mechanisms.py` (section 6) and adds its schema part,
flag part, surface part (dossier sections X2, X3, X5, X6, X7), rules test, plants, retire file and docs. Every number
below was measured with `TAHOEMAP_TEST_MEMORY_GB=6`, seed 0, from the worktree root, on the shared 4-CPU machine
(load 9-20 with the other builder); logs are in the work folder W (the builder's scratch folder, named in the
notes) under `logs/` (the fix step's under `fix/logs/`).

## 1. Files

Created: `tahoemap/xref.py`, `tahoemap/xref_parts/__init__.py`, `tahoemap/xref_parts/effects.py`,
`tahoemap/xref_parts/crossref.py`, `tahoemap/mechanisms_legacy.py`, `tahoemap/schema_parts/xref.py`,
`tahoemap/surface_parts/xref.py`, `tahoemap/data/gene_set_lists.json`, `tahoemap/data/flags/xref.json`,
`docs/xref.md`, `docs/flags/xref.md`, `tests/test_xref.py`, `tests/retire/xref.txt`, `tests/synth_plants/xref.py`.
Changed: `tahoemap/mechanisms.py`, `tahoemap/data/control_sets.json`, `tahoemap/data/drug_classes.json`.
Deleted: `tests/test_mechanisms.py`.
This is the owned list of `plan/spec/packages.json` exactly. Plan files: `plan/requests/xref--2.md` to `xref--10.md`,
`xref--final.md`, `plan/reviews/xref.md` (the review with the answers), this file.

## 2. Spec items and how each was done

| item | done in | test |
|---|---|---|
| 1.2 label rules (11 `LabelRule` records: the 10 of the spec and `tahoe_de_copy_bytes`), 1.3 suite lists (`_suite_list` key; read only with `--with-suite-lists`) | `schema_parts/xref.py` `LABEL_RULES`; `effects.suite_sets(opts)`, `mechanisms.suite_rules(opts)` | `name_rules_listed`, `suite_off` |
| 1.5 Windows hazards (memmaps closed before rename/delete, normcase cache keys) | `crossref.drug_target_tests` (temporaries in `finally`), `mechanisms_legacy._norm` | `cache_keys_normcase` |
| 3.1 stage interface (`parts_requested`, `run_stage`, `need`; parts in order, skipped part recorded, blocks of parts not run kept) | `tahoemap/xref.py`, `xref_parts/__init__.py` | `need_formula`, `output_fixture` |
| 3.2 inputs through `xref_registry` / keys; no `.csv` fallback (SPACE-62) | both parts; `inputs_used` per part | `tahoe_fallback` |
| 3.3 parameters (12 `Param`) | `schema_parts/xref.py` `PARAMS` | `test_contract::one_definition` |
| 4.1 lists (published S / G2M with HGNC additions; suite sets and PROTEASOME pattern with the option) | `data/gene_set_lists.json`, `effects.published_lists`, `build_lists` | `lists_equal_e1e107c`, `members_every_match` |
| 4.2 algorithm (module columns via core; Huber fit, LOO prediction, share; W0 twins; corr with W2 and its W1 twin; module covariates with label-free seeds) | `effects.run_part`, `cc_fit_block`, `share_rule`, `pearson_block`, `module_covariates` | `module_columns_via_core`, `cc_fit_flag_free`, `cc_uncapped`, `loo_equals_refit`, `share_rule`, `corr_with_w2`, `corr_w0_twins`, `cc_pred_w0`, `module_covariates_null` |
| 4.3 outputs (FileSpecs of `xref/effects/`) and 4.4 `need_part` | `schema_parts/xref.py`, `effects.need_part` (core's `token_set_need`, request xref--1 as spec input; measured bytes per unit) | `output_fixture`, `need_formula`, `phase_memory`, `stage_memory` |
| 5.1 gene pairs (SPACE-60..65, -74..76; unordered, sided columns, distance, 5' token, STRING, sets, Compara, HGNC name rules) | `crossref.write_gene_pairs`, `pseudogene_pairs`, `string_pairs`, `set_matrix`, `read_sharing_table` | `pairs_unordered`, `distance_and_five_prime`, `string_and_sets`, `read_sharing_rules` |
| 5.2 drugs and drug-doses (TABLES-128..130, -135; Tahoe and ChEMBL side by side) | `crossref.drug_table`, `dd_table` | `drug_annotation_view`, `dd_annotation_flags`, `target_comparison_columns`, `moa_unknown_counted` |
| 5.3 drug-dose pairs (D(D-1) rows; same parent, moa text, targets, cosine; suite name rules with the option) | `crossref.write_drug_pairs`, `suite_drug_pair_blocks` | `salt_pairs`, `output_fixture` |
| 5.4 drug-target classes and comparisons (D2; top-j hypergeometric, BH over the table, blocked) | `crossref.target_members`, `topj_tables`, `topj_block`, `bh_counts` (BH from the counts of the finite p values; `bh_sorted`, `bh_lookup` kept as its reference), `drug_target_tests` | `drug_target_topj`, `bh_blocked_equals_full`, `phase_memory` |
| 5.5 suite lists (classes with routes, translation flags, control lines) | `mechanisms.suite_classes`, `crossref.suite_tables` | `suite_classes_fixture`, `translation_flags` |
| 5.6 outputs, 5.7 `need_part`, 5.8 Windows hazards | `schema_parts/xref.py`, `crossref.need_part`, `xref_parts.flag_disk`, `xref_parts.read_block` (maps opened and closed per block) | `output_fixture`, `need_formula`, `phase_memory`, `stage_memory` |
| 6.1 `mechanisms.py` converted (`target_text_split`, `drug_name_keys`, `suite_rules`, `suite_classes`), 6.3 deprecated names from `mechanisms_legacy` | `tahoemap/mechanisms.py`, `tahoemap/mechanisms_legacy.py` | `legacy_readers`, `drug_name_keys` |
| 6.2 data files | `control_sets.json` (`_suite_list`, `name_patterns`), `drug_classes.json` (`_suite_list`) | `suite_off` |
| 7.2 flags (30 entries; computed after the values; dense or sparse storage) | `data/flags/xref.json`, `effects.flag_effects`, `crossref.flag_pairs`, `flag_drugs`, `flag_tests` | `test_contract::flags_*`, `test_inert` |
| 8.2 schema part; 8.3 deprecated names; 8.4 legacy units; 8.6 requests; 8.7 surface part | `schema_parts/xref.py`, `surface_parts/xref.py`, `plan/requests/xref--*.md` | `dossier_sections` |
| 9 docs | `docs/xref.md`, `docs/flags/xref.md` (`flags.doc_markdown("xref")`) | `test_contract::flags_doc` |
| 10.2 tests | `tests/test_xref.py` (37 checks; 33 of 10.2, `planted_xref`, and from the review `phase_memory`, `stage_memory`, `corr_w0_twins`) | section 6 |
| 12.2 retire, 12.3 plants | `tests/retire/xref.txt`, `tests/synth_plants/xref.py` | `planted_xref` |

## 3. Contract parts added

- 93 FileSpecs of stage xref (6 with `when = "with_suite_lists"`), axes `xmodule` and `dt_test`, 3 entities, 12
  `Param`, 2 `XrefPart` (effects order 1, crossref order 2; the slot `genotype` order 3 is validate-genotype's), 6
  `XrefUse`, 11 `LabelRule`, `LEGACY_MODULES = ("tahoemap.mechanisms_legacy",)`, 2 `FLAG_UNIT_WRITERS`, 2
  `SOURCE_IDENTIFIERS`; no option or command (`--xref-parts` and `--with-suite-lists` are contract options).
- 30 flags in `data/flags/xref.json` (source `xref:effects`, `xref:crossref`, `suite_list:drug_classes`,
  `suite_list:control_sets`, `suite_list:name_rules`).
- Surface part `SECTIONS` X2, X3, X5, X6, X7.

## 4. Retire entries

`tests/retire/xref.txt`: `test_fix_back::unknown_mechanism` -> `test_xref::moa_unknown_counted` (12.2).
In `run_tests --seed 0` the fixture pipeline stops at the explorer stage (request `tables--1`), and the runner
gives every block of the output test files SKIP "pipeline failed" before retire entries apply
(`Runner.skip_file_blocks`): this entry shows SKIP; its replacement `test_xref::moa_unknown_counted` PASS.
The entries of other packages that end at xref (`until` xref: `tests/retire/core.txt` `test_fix_back::tahoe_fallback`,
`tests/retire/reference.txt` the two `checks::` translation-inhibitor blocks and `test_fix_back::f1`) are ignored in
this worktree (xref counts as landed from its schema part); those blocks SKIP "pipeline failed" for the same reason,
so whether they pass on the converted output is not observable at this build (to check in the amendment step once
`tables--1` is applied). Conditional entries of 12.2: `test_fix_back::f2` is listed by tables;
`test_fix_back::per_line_rise` runs and passes (called directly: pooled and own signs as expected), so no entry; the
`test_surfaces` and `test_explorer_browser` annotation blocks need the finished pipeline (SKIP), so no entry was
written without an observed failure.

## 5. Deprecated names and legacy units kept

- `mechanisms.DEPRECATED` (20 names, served by `__getattr__` from `mechanisms_legacy`, each with the package whose
  landing ends the need); `mechanisms.SALT_WORDS` and `molecule_key` stay importable until explorer-app (spec
  answer to 40-comparisons 9.3). Deleted by `xref--final` in round 9.
- `tahoemap/mechanisms_legacy.py` (e1e107c copy; LEGACY; readers: direction, html_map, query, tables_legacy, validate,
  vault). It reads `reference/`'s legacy drug units (reference 2.6) and logs a reason when they are absent.
- No legacy unit of stage xref.

## 6. Test results

### Land repair 1 (the land checks of contract 8.5; details in section 12)

- `test_contract.py --static`: 30 checks, PASS 18, FAIL 1 (`deprecated_unused`, request `core--final`), LEGACY 11.
- `run_tests.py --seed 0`: 277 PASS, 10 FAIL, 257 SKIP, 0 WARN, 15 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. Every FAIL
  is request-caused or rule-caused: `run_tests::pipeline`, `test_export::explorer_command_line`,
  `test_contract::schema_complete`, `lists_off_on`, `lists_off_on:with_suite_lists`,
  `test_comparisons::legacy_without_direction` (the explorer's step D: `tables--1`); `test_contract::deprecated_unused`
  (`core--final`); `test_harness::blocks_inventory` (`comparisons--4`: the 26 extra test_direction rows);
  `test_comparisons::fixture_rows` (request `xref--10`: the fixture was written without xref's plants; 60 of its 69
  rows move, e.g. set_tests_response SYNTH0881|SYNTH0313 D 1.841 vs 1.861, T 14.45 vs 14.24, log10_q -6.366 vs
  -6.607; SYNTH0881|SYNTH0033 D 1.742 vs 1.763); `test_docs::generated_current` (rule 8.5 item 5: the land step's
  `--regenerate`; 18 PASS after it). test_xref 37 PASS inside the run.
- `test_xref.py --workdir <the run>`: 37 PASS; with `--with-suite-lists`: 37 PASS.
- `test_docs.py --regenerate` (5 files) then `test_docs.py`: 18 PASS (the regenerated files are docs-owned and were
  not committed).
- Line length <= 120 and `MODEL_NAME_PATTERNS` on the 30 changed files: 0 hits; `py_compile` of the changed `.py`:
  OK; no changed path outside the owned list and the plan files.
- Acceptance for the changed output (`xref--2`): `test_invariance.py --to xref --variants P,chunks:min`: P FAIL only
  on the 8 units of request `xref--6` (gene_pairs sided columns of the zero-read tie group, as delivered; SAME 2,771,
  `in_pair_source` SAME), chunks:min PASS (SAME 2,783, DIFF 0). The other variants and inert modes were not rerun
  (the change adds one statistic bit from a numeric table; no label, flag or option path changed).

### Fix step (review XR-1 to XR-9)

On the fix head (`TAHOEMAP_TEST_MEMORY_GB=6`, `--memory-gb 6`; machine shared with another builder, load 9-15):

- `run_tests.py --seed 0`: 244 PASS, 7 FAIL, 258 SKIP, 0 WARN, 16 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. The FAILs
  are the delivery's (below) without the two space checks: `run_tests::pipeline`,
  `test_export::explorer_command_line`, `test_contract::schema_complete`, `lists_off_on`,
  `lists_off_on:with_suite_lists` (the explorer's step D: `tables--1`), `test_contract::deprecated_unused`
  (`core--final`), `test_docs::generated_current` (the land step's `--regenerate`).
  `test_relations_rules::maps_differ` PASS (HDAC nodal 0.54) and `::balanced_arms` PASS (6 / 6) with the changed
  plant (review XR-6). test_xref 37 PASS, test_reference 26 PASS, test_tables_rules 58 PASS, test_relations_rules 92
  PASS (results printed by the runner), test_harness 19 PASS / 2 SKIP.
- `test_xref.py` 37 PASS, among them the new `phase_memory`, `stage_memory` (stage alone at the fixture width
  through test_scale's rules: peak 0.251 GB, need 0.302 GB, disk 0.014 against 0.016 GB, temporary within its
  need), `corr_w0_twins`, and `planted_xref` (cc flag at the 3 drug-doses; follower slopes S min 0.487, G2M min
  0.156; target class log10 p -4.826, the smallest of 103; bracket flag set on the 5 uM pair in the suite run).
  On the delivered tree the new checks FAIL (`phase_memory`, `stage_memory`: 0.268 GB against 0.114 GB and disk 14.8
  against 160.6 MB; `need_formula` and `bh_blocked_equals_full`: names missing).
- `test_contract.py --static`: 30 checks, PASS 18, FAIL 1 (`deprecated_unused`, as delivered), LEGACY 11.
- `test_invariance.py --to xref --variants R,P,chunks:min` (the variants the fix's changes can reach: new columns,
  row-group sizes, block sizes): R PASS (SAME 2,228, DIFF 0, XREF_LABEL 169), P FAIL only on the 8 units of request
  `xref--6` (gene_pairs sided columns of the zero-read tie group, as delivered), chunks:min PASS (SAME 2,400, DIFF 0).
  The other variants were not rerun (their units are labels and flags the fix does not change).
- `test_inert.py --to xref --modes blank,random:1`: 2 PASS (blank: DIFF 0, 198 flag units changed).
- `stage_memory` repeats the stage run (at most 3) while the polling (every 0.1 s) never saw a temporary: at the
  fixture width `.dt_stats.tmp` (2 MB) lives about one polling interval; one run of the file missed it before the
  repeat was added; after it, 3 of 3 runs and the full file PASS.
- Scale: the contract's command (`test_scale.py --stages xref --genes 62713 ...`) needs 35 GB free disk (this
  machine had 19-25 GB): not run. Instead the stage was measured alone (VmHWM, `TAHOEMAP_TEST_CHUNKS=min`,
  `--memory-gb 6`) at three synthetic widths (section 7), within the scale rules at each, and every phase hold at
  real sizes in child processes (`phase_memory`).

### Delivery (before the review)

All on the seed-0 fixture with the plants of every landed package and xref's (`TAHOEMAP_TEST_MEMORY_GB=6`,
`--memory-gb 6`; machine shared with another builder).

- `test_contract.py --static`: 30 checks, PASS 18, FAIL 1, LEGACY 11. The FAIL is `deprecated_unused`
  (`tahoemap.cli` / `surfaces` uses of names deprecated by core and contract: requests `core--final`,
  `contract--final`; the same on finalized). `xref_uses`, `flags_registry`, `flags_doc`, `retire_entries`, `schema`,
  `keys` PASS; the LEGACY checks hit only legacy modules (`line_length`: html_map; `no_model_names`: review;
  `lists_off_on:code`: the 7 legacy readers of the suite lists, `mechanisms_legacy` among them), no xref file.
- `run_tests.py --seed 0` (HEAD c10d6616, the code of this delivery but for the schema declarations of section 9):
  239 PASS, 9 FAIL, 258 SKIP, 0 WARN, 16 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (52 min). FAILs:
  `run_tests::pipeline` and `test_export::explorer_command_line` (the explorer stops at step D: `tables--1`),
  `test_contract::schema_complete` (explorer.tmp files only), `lists_off_on` (the explorer stamp),
  `lists_off_on:with_suite_lists` (the explorer, rerun from xref) (all `tables--1`); `test_contract::deprecated_unused`
  (`core--final`); `test_docs::generated_current` (22 generated blocks: the land step's `test_docs --regenerate`;
  on an archive copy after the regenerate, 18 PASS); `test_relations_rules::maps_differ` and `::balanced_arms`
  (the space checks' margins with the xref plants: request `xref--7`). test_xref 34 PASS, test_reference 26 PASS,
  test_tables_rules 29 PASS, test_relations_rules 44 PASS / 2 FAIL, test_harness 19 PASS / 2 SKIP; the legacy
  blocks of the output test files SKIP "pipeline failed".
- `test_xref.py` (on the run_tests fixture): 34 PASS; `test_xref.py --with-suite-lists` at HEAD: 34 PASS (12 s).
  `planted_xref`: cc_shift flag at the 3 drug-doses, follower slopes S min 0.576, G2M min 0.201; target_class
  log10 p -4.826, the smallest of the token's 103 up tests; bracket_pair flag set on the pair of 5 uM drug-doses
  (suite run).
- `test_contract.py` output checks (in run_tests): 44 checks, PASS 23, FAIL 4, SKIP 1, LEGACY 16: the four FAILs
  above (`tables--1` x 3, `core--final`); `xref_uses` PASS; `schema_complete` has no xref problem.
- `test_invariance.py --to xref` (base 6.8 min, peak 1.15 GB; each variant 10-16 min):
  - R PASS: SAME 2,226, DIFF 0, XREF_LABEL 169, CERTIFIED 28, EXCLUDED_RUN_FACT 132, EXCLUDED_LABEL 12.
  - N FAIL (request-caused, `xref--4`): SAME 2,288, DIFF 16, RULE 88; the 16 DIFF units are the flag files of
    sources `xref:effects`, `xref:crossref` and `xref:reference`, their flag_ids and tallies.
  - K FAIL (request-caused, `xref--4` 14 units, `xref--5` 6 units): SAME 2,291, DIFF 20, RULE 78.
  - P FAIL (request-caused, `xref--6`): SAME 2,386, DIFF 8 (gene_pairs sided position columns of the zero-read
    tie group).
  - D PASS: SAME 2,372, DIFF 0, OPTION 20 (after the name-rule declaration of section 9; before it DIFF 4).
  - S PASS: SAME 2,398, DIFF 0. X PASS: SAME 1,683, OPTION 1, DIFF 0. chunks:min PASS and chunks:7 PASS: SAME
    2,398, DIFF 0.
  - K:options: FAIL (request-caused: `xref--8`, `xref--4`, `xref--5`): SAME 2,405, DIFF 123, RULE 88 (snapshot of
    HEAD). The harness gives the variant the base's label of plate index 0, which under K names another plate
    (`exclude_plates.0` 'plate1' vs 'plate3'): 92 units of `atlas/effects/` and `tables/` and the xref row count
    of drug_target_members in `stages/xref.json` follow; 24 flag units (xref--4 and the excluded plate); 6 units
    of `chembl_drug_targets.parquet` (xref--5). The manifest bytes and sha256 of the copied DE file (labels inside
    it) are RULE through the label rule `tahoe_de_copy_bytes` (DIFF 2 before it).
- `test_inert.py --to xref`: blank PASS (flag units changed 198; SAME 2,014, DIFF 0), random:1 PASS (283; SAME
  1,987), extreme PASS (209; SAME 2,006), min_cells PASS (11; OPTION 2), blank:options PASS (216; SAME 2,210,
  DIFF 0), random:1:options PASS (305; SAME 2,179, DIFF 0), extreme:options PASS (217; SAME 2,201,
  DIFF 0). The option modes were measured after the manifest key declaration of section 9 (before it, EXTRA 6 in
  the manifest); the first run of random:1:options and extreme:options is void (its option base was rebuilt
  under it by another of my jobs) and was rerun.
- Scale (`TAHOEMAP_TEST_CHUNKS=min test_scale.py --stages xref --genes 62713 --zero-read-tokens 200
  --low-read-tokens 200`): DEFERRED, not run. Its input is a real-width pipeline from build to xref (hours on this
  shared machine; space's scale run took 155 min); `need(REAL_DIMS)` is reported in section 7 and checked by
  `test_xref::need_formula`.
- `test_docs.py` after `--regenerate` (archive copy): 18 PASS, generated_current included.

## 7. Memory, disk and times

### Fix step

`xref.need(REAL_DIMS)` (parts effects and crossref, without suite lists): memory 0.83 GB = 0.08 interpreter + 0.43
process base (IMPORTS_GB 0.15 + 4.5 kB per token, measured) + 0.31 largest phase (F, the sparse pair flags of
6.27 M gene pairs; S 0.30, P 0.29, T 0.20, Q 0.13, V 0.16 GB); output 2.10 GB estimated, 5.97 GB with the bounds
(drug-target table 0.75 / 1.63 GB, gene pairs 0.04 / 2.51 GB, four cell-cycle arrays 4 x 0.28 GB, flag records at 5 %
of their positions with the bound at all); temporary 0.50 GB (`.dt_stats.tmp`). With `--with-suite-lists`:
0.83 GB, 2.19 GB (bound 6.18 GB).

Stage xref alone on pipeline outputs of synthetic data (seed 0, D 283, 206 drug-target tests, offline: no STRING
links), peak = VmHWM of the child as test_scale measures it, need = `xref.need(dims_of(out))`:

| tokens G | gene pairs | delivered code: peak / need (GB) | fix: peak (2 runs) / need (GB) | rule 1.10 x need + 0.10 | disk need / written (MB) |
|---|---|---|---|---|---|
| 1,222 | 76,839 | 0.286 / 0.114 FAIL | 0.249-0.251 / 0.302 | 0.432 PASS | 16.4 / 14.2 PASS |
| 6,222 | 490,968 | 0.510 / 0.188 FAIL | 0.357-0.365 / 0.427 | 0.570 PASS | 228.1 / 225.8 PASS |
| 12,222 | 938,001 | 0.792 / 0.259 FAIL | 0.434-0.446 / 0.670 | 0.837 PASS | 812.0 / 809.8 PASS |

(disk: the keys without a bound, against their written bytes; every bounded key below its bound; no file outside
`need`.) The allocator settings of `run_stage` lower the peak at 6,222 tokens from 0.406 to 0.357-0.365 GB and at
12,222 from 0.499 to 0.434-0.446 GB. Extrapolation to REAL_DIMS: at these widths the largest phase is the gene-pair
block (up to 6,222 tokens) and the dense pair flags (12,222; dense while G^2 <= 2^28, sparse from 16,385 tokens);
the process base at the entry of the crossref phases grows by about 4.5 kB per token (0.211 / 0.236 / 0.259 GB at
the gene-pair phase), which `need` now counts; the phase holds at real sizes are the child-process probes of
`phase_memory` (drug-target tests at D 1,132, 1.5 M STRING links, 0.9 M pairs of G 62,713 with sparse flags). Times:
stage alone 0.1 / 0.2 / 0.3 min at the three widths.

### Delivery (before the review)

`xref.need(REAL_DIMS)` (G 62,713, D 1,132, DR 380, N 1,344; parts effects and crossref, without suite lists):
memory 0.53 GB (the largest hold: the drug-target test block), output 2.55 GB (drug-target table 0.75 GB with
`disk_bound` 1.63 GB, gene pairs 0.38 GB, the four cell-cycle arrays 4 x 0.28 GB), temporaries 1.00 GB (the two
memory-mapped arrays of the drug-target test). With `--with-suite-lists`: 0.53 GB, 2.56 GB. The spec's acceptance
row 7 states 0.61 GB / 2.2 GB (bound 3.1) / 1.0 GB; section 9 states 0.61 / 2.5 / 1.6 / 1.0: the memory differs
because `token_set_need` of core (request xref--1, now available) replaces the plan value TSE_PLAN_GB 0.30, and the
drug-target hold is computed from DT_TESTS_PLAN 1000 tests.
Measured on the seed-0 fixture with the plants (1,222 tokens, 283 drug-doses, 95 drugs; machine shared with
another builder, load 9-20): stage xref 0.035 min, peak RSS 0.65 GB (plan line of the pipeline: 0.11 GB of 6.00 GB;
effects 0.019 min, crossref 0.012 min; 76,839 gene pairs, 103 drug-target classes, 206 tests x 1,222 tokens); with
`--with-suite-lists` (test_xref's suite run, from xref) 0.1 min; the pipeline build..xref 5.8 min; `test_xref.py`
34 checks in 12 s (standalone, on an existing fixture output).

## 8. Requests

- `xref--2` (to xref): applied in land repair 1 (section 12): comparisons' `level_pairs.parquet` is
  `PAIR_SOURCES` bit 1.
- `xref--10` (to comparisons, open, land repair 1): rewrite `tests/fixtures/comparisons_seed0.tsv` with
  `test_comparisons.py --write-fixture` on the seed-0 data with xref's plants once xref lands (section 12).
- `xref--3` (to docs, open, check in the amendment step): README / DESIGN pointer paragraph to docs/xref.md; the
  generated blocks change with `test_docs --regenerate` (the land step's standing action).
- `xref--4` (to harness, open): in variants N and K, the flag files of registry sources `xref:` and `suite_list:`
  (and the flag_ids and tallies written from them) give RULE on difference, as reference--5 gives XREF_LABEL in R
  and X: these flags are computed from label-rule matches (published lists by symbol, the Tahoe target text, the
  name lookups).
- `xref--5` (to reference, open): `chembl_drug_targets.parquet` record-content columns carry the drug-name label
  rules (the record at a key is the record of the parent the name rules found).
- `xref--6` (to harness, open): pair tables with sided columns whose keys hold tied gene tokens (variant P).
- `xref--8` (to harness, open): K:options gives the variant the base's label of plate index 0, which names another
  plate under K.
- `xref--7` (to space): withdrawn by xref in the fix step (review XR-6): the xref plant was changed so that both
  space checks PASS with it; the file holds the measurements and the answer.
- `xref--9` (to reference, open, fix step, review XR-7): add the SUITE_RULES record `pseudogene_name_stem` (kind
  regex, the two regular expressions of crossref's parameter `PSEUDOGENE_NAME_STEM`, e1e107c source
  `tahoemap/relations.py:374, 376, 428-439, 446-448`) to `reference/sources.json['suite_rules']`; until then the rule
  is listed with its values in `xref/info.json` parts.crossref.parameters (`suite_rules_listed` accepts either).
- `xref--final` (to xref, round 9): delete mechanisms_legacy, `DEPRECATED`, `__getattr__`, the `verb` / `why` fields
  and the legacy-only control_sets keys.
- Received as spec input: `xref--1` (core `token_set_need`, used by `effects.need_part`), `validate-genotype--1`
  (`cc_pred_W0.npy`, tested by `cc_pred_w0`). No open request addressed to xref existed at the start.

## 9. Deviations from the spec text

- The `--with-tahoe-de` manifest is written to `xref/effects/tahoe_pseudobulk_de_manifest.json` (spec:
  `xref/effects/tahoe_pseudobulk_de/manifest.json`), because that path overlaps the FileSpec pattern
  `tahoe_pseudobulk_de/*` of the copied table (two FileSpecs would match one file).
- `row_rule` "xref" also on `drug_target_classes.parquet` and `drug_target_comparisons.parquet`: under the N and K
  variants the Tahoe target text changes with the labels, so the class row set changes (the spec names the rule on
  the members table only).
- `suite_drug_classes.parquet` route -1: a `not_members` entry of a class no rule puts the drug in is a note row of
  route -1 (the spec lists routes 0-3 and says not_members "mark"); memberships are routes 0-2 everywhere (route 3,
  the Tahoe moa text, is compared, not a membership).
- 22 xref modules with `--with-suite-lists` (2 published lists, 19 suite sets of control_sets.json, the PROTEASOME
  name-pattern list), as 4.1 defines them; 10.3 says 21.
- The pseudogene name rules 1 and 3 apply to HGNC records with locus type "pseudogene" (as e1e107c); the e1e107c
  pairs of two pseudogenes of one parent are not written (no spec rule code for them).
- Drug-target tests with fewer than 2 members: `log10_p` and `log10_q` NaN, `j_best`, `m_best`, `m_tied` 0 (the spec
  leaves the value of these integer columns open).
- `read_sharing_table` (spec: `read_sharing_pairs`): the spec name is a name of `relations.DEPRECATED`, and
  `test_contract::deprecated_unused` refuses a converted module using it.
- crossref reads `control_sets.json` through `effects.suite_sets(opts)` (one gated reader; `lists_off_on:code`
  refuses a second module naming the file).
- `xref.run_stage` returns `rows` keyed `"<part>/<file>"` (one level), and the part records declare
  `inputs_used.*.*` (the JSON key path of an input path with an extension): `compare_outputs` flattens JSON keys at
  dots and declares records two levels deep (`stages/<stage>.json` `info.*.*`).
- `need(REAL_DIMS)` memory 0.83 GB (spec 0.61 GB): section 7; the holds are measured bytes per unit (phases S, P,
  F, Q, T, V of crossref, E1-E4 of effects) plus a process base of 0.15 GB + 4.5 kB per token (measured at three
  widths), not the spec's formulas of 4.4 / 5.7.
- Fix step (review XR-1): the BH of the drug-target table runs over the counts of the finite set of p values
  (one value per class size N, j_best and m_best: `bh_counts`), not over a sorted copy of every p in a temporary
  `.dt_p.tmp` (spec 5.4 / 5.7 text); the q values are bit-identical (checked), and the only temporary is
  `.dt_stats.tmp` (n_rows x 8 B).
- Fix step (reviews XR-1 to XR-4): block sizes are smaller than the delivered ones (memory only; values identical):
  CC_GENE_BLOCK 512 (was 2,048), PAIR_BLOCK 250,000 (1 M), DD_PAIR_ROWS 250,000 (2 M), DT_WRITE_ROWS 1 M (2 M), and
  STRING links in blocks of STRING_LINK_BLOCK 500,000; the row groups of the parquet tables follow these sizes.
- Fix step (review XR-5): `xref.run_stage` fixes the C library's mapping threshold at 1 MB (glibc, Linux) and lets
  pyarrow allocate from the system allocator during the stage (memory only).
- Fix step (review XR-6): the bracket_pair plant uses the cc_shift drug as the base label and lowers the cc_shift
  tokens at the relabelled drug's 5 uM wells (12.3 asks for "planted dissimilar signatures"; here they are opposite)
  instead of raising 130 + 130 other tokens.
- Fix step (review XR-8): the drug-target table is a statistic of the position-corrected `DD_z` only (no uncorrected
  twin; the spec defines it on `DD_z`); `corr_with_s` / `corr_with_g2m` have the twins `corr_with_s_W0` /
  `corr_with_g2m_W0` on `W1`.
- Fix step (review XR-7): the pseudogene name stems are a registered parameter `PSEUDOGENE_NAME_STEM` of crossref
  (schema part) until reference lists the rule (request `xref--9`).
- `tests/synth_plants/xref.py` bracket_pair: the fixture has no two labels differing by a bracketed suffix, so the
  plant relabels the wells and metadata row of one inert drug (`<label of another inert drug> (citrate)`; its
  biology is kept) at design time; target_class appends the planted symbol to the metadata `targets` of three drugs
  with one moa-fine text (the fixture's drugs without targets are fewer than three after the other plants' picks).
- `tahoe_pseudobulk_de_manifest.json` declares `files.*.*.<field>` besides `files.*.<field>`: a copied file's base
  name with an extension splits at the dot in the compare's JSON key path (as `inputs_used.*.*`).
- Label rule `tahoe_de_copy_bytes` (new, in the xref schema part) on the manifest's `bytes` and `sha256`: the copied
  Tahoe pseudobulk DE files hold labels, so their bytes follow the labels (found by K:options).
- The copied Tahoe `targets` text of `xref/crossref/drugs.parquet` and `dds.parquet` is declared as reference
  declares its own copy (entity gene, label_field symbol, key_list ", "), and the name-rule columns
  `name_without_bracket_suffix` / `salt_words_removed` as reference does (entity drug, label_field drug), so the
  compare maps their labels (found by variants N, K and D).
- `test_xref.py --with-suite-lists` is accepted and changes nothing: the suite checks always run, on a hard-linked
  copy of the fixture output rerun from xref with the option.

## 10. Known limits

- The explorer stage of the fixture pipeline stops at step D (request `tables--1`, open, to explorer-data), so the
  legacy blocks that need a finished pipeline SKIP in `run_tests`, and `test_contract::lists_off_on:with_suite_lists`
  (which reruns from xref to the end with the option) fails at the same step; test_xref's own suite run stops at
  xref and covers the option.
- `xref_parts.effects` runs `atlas_core.token_set_effects` once for all modules; with suite lists (22 modules) its
  memory is core's `token_set_need` for 22 sets.
- No real-width run of the stage (section 6, scale): the contract's scale command needs 35 GB free disk (this
  machine had 19-25 GB); the stage was measured alone at synthetic widths instead (section 7), and each phase's
  hold at real sizes in child processes (`phase_memory`).
- `mechanisms.DEPRECATED` and `mechanisms_legacy` stay until round 9 (`xref--final`).
- Invariance N, K, P and K:options fail only on units named in requests `xref--4`, `xref--5`, `xref--6` and
  `xref--8` (harness and reference files); no DIFF unit is a numeric output of xref.
- The delivered xref plants moved two space planted checks across their bounds; the fix step changed the bracket
  plant (review XR-6, request `xref--7` withdrawn): both PASS on the plant fixture.
- The legacy explorer, with its step-D stop disabled on a scratch copy, stops next at step G (a self-check on a
  list-valued column of a reference/tables source): the legacy blocks that need the finished pipeline stay
  unobserved until explorer-data.

## 11. Review responses

The review is `plan/reviews/xref.md`; each finding is answered there with the reproduction, the fix and the check.

- XR-1 (major) fixed: BH from the counts of the finite p values (`bh_counts`, bit-identical to the sorted copy), no
  `.dt_p.tmp`, the statistics temporary and the inputs read and written per block through maps opened and closed per
  block; `dt_mem.py` 16.0 M rows: 903 MB before, 285-295 MB after (flat in rows). Checks `phase_memory`,
  `bh_blocked_equals_full`.
- XR-2 (major) fixed: `string_pairs` in blocks of 500,000 links reduced to (key, max score, count) into arrays aligned
  to the gene-pair keys; 138 B per link before, no growth with links after (48 / 56 MB at 0.6 / 1.5 M links against a
  74 MB hold). Check `phase_memory`.
- XR-3 (major) fixed: gene-pair row groups of 250,000 pairs (hold measured at 520 B per pair of a block), the pair
  flags read only their own columns row group by row group, one rule at a time; 0.9 M pairs: 412 MB before, 105 MB
  after. Check `phase_memory`.
- XR-4 (minor) fixed: CC_GENE_BLOCK 512, E2 at the measured 175 B per (drug-dose, token), every effects input read
  per block. Check `phase_memory`.
- XR-5 (major) fixed: `need_part` of both parts from measured bytes per unit, allocator settings in `run_stage`,
  flag disk from `flag_disk` (records estimated with their bound), pair tables with an uncompressed bound; the stage
  measured alone at synthetic widths (section 7: every width within the scale rules; the delivered code failed them)
  and at the fixture width by the new check `stage_memory` (test_scale's rules): 1,222 / 6,222 / 12,222 tokens peak
  0.25 / 0.36 / 0.44 GB against need 0.30 / 0.43 / 0.67 GB (delivered: 0.29 / 0.51 / 0.79 against 0.11 / 0.19 /
  0.26), disk within 10 % + 1 MB; need(REAL_DIMS) 0.83 GB. The contract's scale command was not run (35 GB disk
  precheck, 19-25 GB free). Docs print the measured numbers.
- XR-6 (major) fixed: the bracket plant reuses the cc_shift drug and its tokens (lowered at the relabelled drug); on
  the plant fixture `maps_differ` and `balanced_arms` PASS; request `xref--7` withdrawn.
- XR-7 (minor) fixed: parameter `PSEUDOGENE_NAME_STEM` and request `xref--9` to reference; `suite_rules_listed`
  requires the rule.
- XR-8 (minor) fixed: `corr_with_s_W0` / `corr_with_g2m_W0` on W1 (check `corr_w0_twins`); the drug-target table is
  stated as a statistic of the corrected `DD_z` only.
- XR-9 (minor) fixed: the delivery and the notes no longer print the work folder path.

## 12. Land repair 1

The round-5 land of obj/xref (squash of 8e142ada after comparisons landed at 7740d3ca) stopped on
`test_comparisons::fixture_rows`, which the delivery did not report. The repair merged `finalized` 3dcbce1a into
obj/xref (clean; only comparisons' files and plan files came in), applied the open request addressed to xref that
the comparisons land made due, filed the fixture rewrite to comparisons and reran the land checks (section 6).

- Cause of the `fixture_rows` FAIL, measured: on the merged tree the seed-0 data generated with `--plants
  core,tables,space,comparisons` (every plug-in but xref's) and run with `--to comparisons` gives the fixture table
  with no difference; with every plug-in (run_tests) 60 of the 69 rows differ: the 9 set_tests_response rows of the
  gluco partners, the 40 level_pairs rows of NFE2L2 and 11 family rows (m, cut, and one n_q_lt). No comparisons code
  changed; the fixture is a seed-0 snapshot of statistics over the whole fixture (BH families over every test of a
  kind, and the line levels and responses those tests read), and xref's plants (50-reference-xref 12.3: counts of the
  wells of 5 drugs, one relabelled drug) move them. The plants change counts of drug wells by design (the signals
  xref's planted checks read), and the fixture file is comparisons' (rewritten only by its `--write-fixture`,
  40-comparisons 8.1), so the rewrite is filed as request `xref--10` (to comparisons, amendment step after xref lands)
  with the expected table; the check is reported as request-caused. On the same run every other test_comparisons check
  passes except `legacy_without_direction` (`tables--1`, as at the comparisons land): the planted checks
  `planted_lowcount_set` (9 of 9), `planted_absent_sets`, `planted_level_pairs` (30 of 40 rows with r > 0 and
  log10_p_uncalibrated < -3; the comparisons delivery: 29), `random_controls`.
- Request `xref--2` applied (ANSWER in the file): `PAIR_SOURCES` holds relations (bit 0) and
  `comparisons/level_pairs.parquet` (`col_x`, `col_y`; bit 1); `pair_keys` reads the tables one after the other by
  row groups, sets a held pair's bit in place and merges a table's new pairs once it is read, so memory is the held
  keys plus one table's new keys (the relations result is bit-identical to the delivered code). level_pairs holds
  every ordered relations pair, so on the fixture gene_pairs keeps its 75,484 rows and `in_pair_source` is 3 on
  each. `_n_pairs` (need) counts the relations rows only. The crossref XrefPart `reads` names the table; the FileSpec
  definitions of gene_pairs and `in_pair_source` and docs/xref.md name the second source. Checks:
  `test_xref::pairs_unordered` (rows = distinct pairs of both tables; each bit exactly on its table's pairs; no other
  bit) and `::output_fixture`; `stage_memory` unchanged (peak 0.253 GB, need 0.302 GB); invariance P and
  chunks:min as in section 6.
- Deviation from the request text: `xref--2` asked for the read through `xref_registry.read` with an `XrefUse`;
  contract 3.5 gives `read` and `XrefUse` to reference/ and xref/ files only, and comparisons/ is a numeric folder in
  xref's `STAGE_READS`, read like relations/ and declared in the part's `reads`.
- Open requests addressed to xref: `xref--2` applied; `xref--final` stays open (round 9: legacy readers remain).
