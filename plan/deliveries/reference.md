# Delivery: reference (round 3)

Branch `obj/reference` from `finalized` ee668e8d (contract, harness, core and surfaces-base landed). The package
converts stage `reference` (`tahoemap/reference.py`, VERSION 4, CONTRACT 2.0.0; 50-reference-xref section 2), adds its
schema part, flag part, surface part (dossier section X1), its rules test, retire file and docs. Every number below was
measured with `TAHOEMAP_TEST_MEMORY_GB=6`, seed 0, from the worktree root; logs are in `<work folder>/logs`, named
after each row. The fix step after the review (`plan/reviews/reference.md`, findings REF-R1..R5) is summarised in
section 11; its numbers replace the earlier ones in sections 6, 7 and 9.

## 1. Files

All within the owned list of `plan/spec/read/reference.md` (Part A); no other package's file is touched.

| Kind | Files |
|---|---|
| changed (1) | `tahoemap/reference.py` (rewritten: 2,878 lines after the fix step) |
| created (7) | `tahoemap/schema_parts/reference.py`, `tests/test_reference.py`, `tests/retire/reference.txt`, `docs/reference.md`, `tahoemap/data/flags/reference.json`, `docs/flags/reference.md` (= `flags.doc_markdown("reference")`), `tahoemap/surface_parts/reference.py` |
| deleted | none |
| plan files | this file; `plan/requests/reference--1.md`, `--4.md`, `--5.md`, `--6.md`, `--7.md`, `--final.md`; notes in `plan/notes/reference.md` (main checkout) |

## 2. Audit items (56) and how each was done

`R.` is `tahoemap/reference.py`, `SP.` is `tahoemap/schema_parts/reference.py`, `TR::` is `tests/test_reference.py`.

| Item | Disposition | Where (file, function) | Test |
|---|---|---|---|
| CORE-26 | FIX | `R.DRUG_META_COLUMNS` (explicit list read from `drug_metadata.parquet`, `R._drug_tables`); `R.DRUG_META_NOT_READ` = the drug columns of `xref_registry.XREF_SOURCE_COLUMNS` not in that list, with the reason; written to `sources.json["tahoe_annotation"]["columns_not_read"]` | `TR::no_gpt_column` (45 files: the name only in `sources.json` under `columns_not_read`), `test_harness::source_text_not_copied` |
| CORE-143 | SCHEMA | `R.SOURCE_TABLES` (from `stream.META`, `EXPRESSION_INCLUDE`, `TAHOE_DE_INCLUDE`; status read / optional), `R.sources_main` (`python -m tahoemap sources [--list]`; `SP.COMMANDS`, `SP.OPTIONS`), with `common.disk_need` for the disk figure | `TR::sources_list` |
| TABLES-119 | UNCAP | `R._candidates`, `R._drug_frames`: every candidate a row of `chembl_candidates.parquet` (route, name_rule, field, text, molecule, parent, chosen); several parents give flag `drug_chembl_parents_ge`, no drop | `TR::chembl_candidates_all` |
| TABLES-120 | NUMBERS-ONLY | flag `drug_structure_and_name_parents_differ` (fields: the two candidate indices and parent counts) in `R.flag_drugs`; no prose | `TR::chembl_candidates_all` |
| VALIDATE-REFERENCE-108 | NUMBERS-ONLY | module docstring of `R` (sources, matching steps, files written) | review (text) |
| VALIDATE-REFERENCE-109 | XREF | `R.INPUTS` reads only the key tables of effects and the build's metadata files; no numeric file of a later stage is read; the stage order is `common.active_stages()` (contract) | `test_contract::numeric_tree` (reference: 0 problems) |
| VALIDATE-REFERENCE-110 | OPTION-OFF | no class: `R.EMPTY_RULES` given to `mechanisms.assign_classes` inside `R._write_legacy_drug_files`; legacy `drug_classes.parquet` written with no row | `TR::legacy_units` (`drug_classes.parquet` 0 rows) |
| VALIDATE-REFERENCE-111 | FLAG | `R.write_flag_ids` returns the set positions per reference flag id; `sources.json["flags"]` (role `flag_tally`) and the log line `flags set: ...`; rows per table in `sources.json["summary"]` | `TR::hgnc_steps_many_to_one` (`flags.gene_hgnc_records_ge` 1, `gene_hgnc_record_shared_ge` 2) |
| VALIDATE-REFERENCE-112 | FIX | as CORE-26 | `TR::no_gpt_column`, `TR::metadata_absent` |
| VALIDATE-REFERENCE-113 | LABEL-FREE + FLAG | `R._drug_tables`, `R._drug_frames`: rows by drug_rank; every distinct metadata tuple in `drug_metadata_variants.parquet`; differing values joined " \|\| " in `drugs.parquet`; flag `drug_metadata_rows_differ` | `TR::metadata_variants` |
| VALIDATE-REFERENCE-114 | UNCAP | `R._gene_tables`: `genes.parquet` has G rows keyed by col; core's `no_reads_in_source` / `gene_pooled_cpm_lt_min` in `flag_ids` (`R.CORE_GENE_FLAGS`) | `TR::every_token`, `TR::output_fixture` (1,208 = G) |
| VALIDATE-REFERENCE-115 | FLAG | `R._tokens`, `R.match_hgnc`: every id in `ensembl_ids` and `token_ensembl_ids.parquet`; matching uses each id; flag `gene_ensembl_ids_ge` | `TR::hgnc_steps_many_to_one` (c7: two ids, two records, flag on c7 only) |
| VALIDATE-REFERENCE-116 | KEEP | `R._read_hgnc_all`: approved records only are matched; `sources.json["hgnc"]` counts read / approved / not approved | `TR::hgnc_steps_many_to_one` (10 / 9 / 1; the withdrawn record matches no token) |
| VALIDATE-REFERENCE-117 | LABEL-FREE + FLAG | `R.match_hgnc` many-to-one: `hgnc_matched_by`, `hgnc_record_n_tokens`, flag `gene_hgnc_record_shared_ge`; no row-order tie-break | `TR::hgnc_steps_many_to_one` (c5/c6 share one record, flag set on both) |
| VALIDATE-REFERENCE-118 | XREF | LabelRule `hgnc_match_steps` (`SP.LABEL_RULES`); `hgnc_matched_by` holds the step; no qualifying word | `TR::hgnc_steps_many_to_one` (steps 0-3) |
| VALIDATE-REFERENCE-119 | XREF | `R.match_coords`: `coords_matched_by` (0-3), `coords_n_candidates`, `gtf_rows_for_gene_id`, flag `gene_gtf_rows_for_gene_id_ge`; LabelRules `gtf_gene_name_match`, `ensembl_id_choice` | `TR::coords_steps` |
| VALIDATE-REFERENCE-120 | UNCAP | `R._parse_gtf`, `R.read_gtf`: `gtf_genes.parquet` every GTF gene row with `primary_chrom`; `genes.parquet` carries `primary_chrom` | `TR::coords_steps` (a KI270728.1 gene kept, primary False), `TR::output_fixture` (295 rows) |
| VALIDATE-REFERENCE-121 | UNCAP | `R.read_uniprot`, `R.shorten_function`: `function_full` as given, `function_chars`, `function` shortened and defined as such | `TR::uniprot_entrez_all` |
| VALIDATE-REFERENCE-122 | UNCAP | `protein_names_full` beside `protein_name` (`R._recommended_name`) | `TR::uniprot_entrez_all` |
| VALIDATE-REFERENCE-123 | XREF | `R.match_uniprot`: `uniprot_all`, `uniprot_matched_by`, `uniprot` the chosen accession; LabelRule `uniprot_gene_name_match` | `TR::uniprot_entrez_all` |
| VALIDATE-REFERENCE-124 | UNCAP | `hgnc_ensembl`, `hgnc_uniprot`, `hgnc_entrez` in `genes.parquet` and in the legacy `annotations.parquet` | `TR::uniprot_entrez_all`, `TR::legacy_units` |
| VALIDATE-REFERENCE-125 | FLAG | `R._entrez_order`, `R._gene_tables`: `entrez_ids`, `n_entrez_ids`, flag `gene_entrez_ids_ge` | `TR::uniprot_entrez_all` (101;201, flag set) |
| VALIDATE-REFERENCE-126 | LABEL-FREE + UNCAP | `R.SymbolIndex`, `R.symbol_tokens` (every token of a symbol; LabelRule `symbol_tokens`); `n_tokens_same_symbol`, flag `gene_symbol_on_tokens_ge` | `TR::sets_every_member` (`symbol_tokens` of a symbol on two tokens returns both; set members placed on every token), invariance N/K (RULE units) |
| VALIDATE-REFERENCE-127 | UNCAP | `R._set_tables`: every set with `n_present` in `gene_set_index.parquet`; `SET_MIN` / `SET_MAX` only in the legacy `gene_sets.parquet` | `TR::sets_every_member` |
| VALIDATE-REFERENCE-128 | UNCAP | unplaced members are rows of `gene_set_members.parquet` (`placed` False) with `n_unplaced` per set | `TR::sets_every_member` (NOTAGENE row) |
| VALIDATE-REFERENCE-129 | FIX | `R._hgnc_group_sets`: skipped HGNC group records counted with their ids (`sources.json` `hgnc.group_records_skipped`, `_ids`) | `TR::sets_every_member` (skipped `['HGNC:6']`) |
| VALIDATE-REFERENCE-130 | UNCAP | `R.string_links`: every link (`string_links.parquet`, score int16); 400 only as `STRING_LEGACY_MIN` of the legacy `string_pairs.parquet` | `TR::string_every_link` |
| VALIDATE-REFERENCE-131 | LABEL-FREE | Ensembl id to every token: `cols` lists in `string_proteins`, `compara_pairs` (`cols_a`, `cols_b`), `gtf_genes`, `hgnc_symbols`, `gene_set_members`; flag `gene_ensembl_id_on_tokens_ge`; token pairs are xref's | `TR::hgnc_steps_many_to_one` (ENSG05 on c5 and c6: flag on both), `TR::string_every_link`, `TR::sets_every_member` |
| VALIDATE-REFERENCE-132 | XREF | `R.place_string_proteins`: `placed_by` (0 gene id, 1 preferred name, -1 none); LabelRule `string_protein_placement` | `TR::string_every_link` (placed_by [0, 1, -1]) |
| VALIDATE-REFERENCE-133 | KEEP | `R.string_links`: no self link; `combined_score` the maximum over the directed lines with `n_directed_rows` | `TR::string_every_link` ((0, 1, 700, 2)) |
| VALIDATE-REFERENCE-134 | LABEL-FREE | `R.compara_pairs`: `homology_types` distinct, code-point order, "\|"-joined; both identities | `TR::compara_blocks` |
| VALIDATE-REFERENCE-135 | FIX | `R._compara_stream`, `R._Counted`, `R.fetch_compara`: rows written to the gzip cache in `COMPARA_BLOCK_ROWS` blocks while streaming, progress every `PROGRESS_STEP` bytes; `need` counts the block | `TR::compara_blocks` (writes of 500 rows) |
| VALIDATE-REFERENCE-136 | FIX | `R._empty`, `R._guard`: no `os.remove`; a failed source writes its tables empty with their schema and the status records the failure | `TR::empty_on_failure`, invariance X |
| VALIDATE-REFERENCE-137 | FIX | `R.fetch`, `R._cached_record`: `.part` then `replace_file`; sidecar `<file>.meta.json` through `common.write_json` | `TR::fetch_atomic` |
| VALIDATE-REFERENCE-138 | UNCAP | `chembl_drug_targets.parquet`: every reference of a record (`refs`) with `n_refs` | `TR::chembl_candidates_all` |
| VALIDATE-REFERENCE-139 | KEEP | `R.fetch_chembl`, `R._covers`: the cached snapshot is used when it covers the drugs; `sources.json["chembl"]["release"]` | `TR::chembl_without_pubchem_failed`, `TR::output_fixture` (snapshot covers 94 of 95 drugs) |
| VALIDATE-REFERENCE-140 | XREF | `R._candidates`: route, name rule, field and text of every hit; the rules are registered LabelRules (`name_without_bracket_suffix`, `salt_words_removed`, `cation_first`, `greek_spelt`, `combination_parts`, `chembl_name_lookup`) | `TR::chembl_candidates_all`, `TR::name_rules` |
| VALIDATE-REFERENCE-141 | FIX | `R.file_sha256`, `R._release`: sha256 of every raw file, `release` where the source states one | `TR::fetch_atomic` |
| VALIDATE-REFERENCE-142 | SCHEMA | `R.need` (2.7): holds per step, downloads counted when not cached, `.part` as `tmp:` entries; preflight (`common`) before the first download; the phases and per-unit holds measured on a full synthetic cache (`need_phases`, `MEM_BYTES`; deviation 13) | `TR::need_formula`, `TR::memory_rule`, the by-hand scale run (section 7) |
| VALIDATE-REFERENCE-144 | NUMBERS-ONLY | STRING score defined as STRING's combined_score (0-1000) in `SP` and `docs/reference.md`; no band | `test_contract::identifiers` (no BANNED_WORDS in reference definitions) |
| VALIDATE-REFERENCE-145 | KEEP | `R._guard`: a failing source keeps `status` (one of `SOURCE_STATUSES`) and `error`; `run_stage` returns `sources` (key -> status) into the stamp info; the stage continues | `TR::empty_on_failure`, `TR::chembl_without_pubchem_failed` |
| VALIDATE-REFERENCE-146 | KEEP | matched counts per step in `sources.json["matched"]` and a log line | `TR::hgnc_steps_many_to_one`, fixture log (`{'-1': 1208} by HGNC step`) |
| VALIDATE-REFERENCE-147 | FIX | `R.read_gtf(path, gtf_meta)`: the parsed cache reused only when the recorded size and sha256 match | `TR::gtf_cache_digest` |
| MAP-66 | XREF | gene identity columns of `genes.parquet` (HGNC name, UniProt function, NCBI summary, aliases) with source and release in `sources.json`; `SP.XREF_USES` for the consumers; map converts in round 7 | `TR::dossier_sections` (read through `xref_registry`) |
| REVIEW-DATA-DOCS-51 | XREF | `tahoemap/surface_parts/reference.py` `section_x1` (dossier X1 from `genes.parquet` through `xref_registry.read`, FileSpec column order) | `TR::dossier_sections` (toy 11 tokens, fixture 21 tokens, 0 different) |
| REVIEW-DATA-DOCS-54 | XREF | every metadata row kept (`drug_metadata_variants`), differing values joined; no first-row choice | `TR::metadata_variants` |
| REVIEW-DATA-DOCS-56 | FIX | Tahoe values kept as given ('unclear' included) in `drugs.parquet` (`R._meta_text`) | `TR::metadata_variants` |
| REVIEW-DATA-DOCS-59 | FIX | `function_full` as given; `function` defined as shortened | `TR::uniprot_entrez_all` |
| REVIEW-DATA-DOCS-60 | UNCAP | `function_full`, `ncbi_summary` never cut; `function_chars` for "k of N characters" (X1 shows it) | `TR::uniprot_entrez_all`, `TR::dossier_sections` |
| TESTS-117 | KEEP | PC-1, PC-4, PC-5 and the metadata case are `TR::compara_blocks`, `chembl_requests_logged`, `chembl_without_pubchem_failed`, `metadata_absent`; retire entries (section 4) | `TR` (22 PASS) |
| TESTS-234 | KEEP | the fixture cache stays; request `reference--2` not filed (section 8): `test_scale` already passes `--offline --reference-cache tests/fixtures/reference_cache` and the fixture README states the GTF cut | `test_scale --stages reference` (offline) |
| REFERENCE-XREF-N04 | FIX | the name rules live in `R` (`name_without_bracket_suffix`, `salt_words_removed`, `cation_first`, `greek_spelt`, `combination_parts`, `name_variants`); no call of `tlib.salt_base`; `mechanisms` imported only inside `R._write_legacy_drug_files` | `TR::name_rules`, `TR::legacy_writers`, `test_contract::imports_resolve` |
| REFERENCE-XREF-N05 | FIX | legacy drug files carry no class (`drug_classes.parquet` 0 rows, prose columns ""); conditional retire lines: nine, each for a block that passes at ee668e8d and fails on the converted output (section 4) | `TR::legacy_units`, the probe pair of section 6 |
| REFERENCE-XREF-N06 | TEST | every reference table written in variant X (design rows with empty xref values, source tables with zero rows and their schema); `R._write` gives pyarrow the declared types | `TR::empty_on_failure`; invariance X (request `reference--4`) |
| REFERENCE-XREF-N07 | FIX | statuses are one word of `R.SOURCE_STATUSES`, details in `error`, so `cli.reference_missing` keeps working (PC-5) | `TR::chembl_without_pubchem_failed` (`reference_missing` lists chembl) |
| REFERENCE-XREF-N08 | SCHEMA | `sources --list` prints include patterns one per line, forward slashes, nothing else | `TR::sources_list` |

## 3. Contract parts added

`tahoemap/schema_parts/reference.py` (imports only `tahoemap.schema` and `tahoemap.xref_registry`):
- FILESPECS (26): 18 of 2.5 (`genes` 46 columns, `token_ensembl_ids` (keys `col`, `ensembl_id`), `gtf_genes`,
  `gene_set_index`, `gene_set_members`, `hgnc_symbols`, `string_proteins`, `string_links`, `compara_pairs`, `drugs`
  24 columns, `drug_metadata_variants`, `chembl_candidates`, `chembl_molecules`, `chembl_drug_targets`, `sources.json`
  (52 units, `flags` / `flags.*` role `flag_tally`), `info.json`, `downloads/*`, `README.md`) and the 8 legacy units
  of 2.6 (section 5). Flag files are generated from the registry (contract 4.4).
- PARAMS (37): the constants of 2.3 (`SOURCES`, `COMPARA`, `CHEMBL_API`, ..., `STRING_LEGACY_MIN`,
  `COMPARA_BLOCK_ROWS`, `SOURCE_STATUSES`, `DOWNLOAD_BYTES_PLAN`, `SALT_WORDS`, `CATIONS`, `GREEK`, `NAME_RULES`), the
  read-block constants of deviation 14 and the `need` tables `NEED_PLAN`, `MEM_BYTES`, `OUT_BYTES`,
  `EMPTY_PARQUET_BYTES` (deviation 13).
- COMMANDS: `sources`; OPTIONS: `--list` (dest `list_sources`, command `sources`).
- LABEL_RULES (12): `name_without_bracket_suffix`, `salt_words_removed`, `cation_first`, `greek_spelt`,
  `combination_parts`, `hgnc_match_steps`, `gtf_gene_name_match`, `uniprot_gene_name_match`, `symbol_tokens`,
  `string_protein_placement`, `ensembl_id_choice`, `chembl_name_lookup`.
- XREF_USES: `tahoemap.reference` (`reference/*`, `reference/flags/*`, `reference/downloads/*`),
  `tahoemap.surface_parts.reference` (`reference/genes.parquet`).
- FLAG_UNIT_WRITERS: `tahoemap.reference.write_flag_ids` (the only reader of the masks it writes into `flag_ids`).
- SOURCE_IDENTIFIERS (RX-C3): `mechanism_of_action`, `mechanism_refs`, `mechanism_rules` (ChEMBL field names),
  `drug_mechanisms.parquet`, `drug_mechanisms` (the legacy table name in the summary keys) and `chembl mechanisms`
  (the request-count key of the e1e107c ChEMBL snapshot).
- LEGACY_MODULES: (); no axes or entities (contract has them).

`tahoemap/data/flags/reference.json` (part `reference`, 10 flags, source `xref:reference`): gene level
`gene_ensembl_ids_ge`, `gene_ensembl_id_on_tokens_ge`, `gene_hgnc_records_ge`, `gene_hgnc_record_shared_ge`,
`gene_entrez_ids_ge`, `gene_gtf_rows_for_gene_id_ge`, `gene_symbol_on_tokens_ge` (function `R.flag_genes`); drug level
`drug_metadata_rows_differ`, `drug_chembl_parents_ge`, `drug_structure_and_name_parents_differ` (function
`R.flag_drugs`). `docs/flags/reference.md` is `flags.doc_markdown("reference")` (`test_contract::flags_doc` PASS).

`tahoemap/surface_parts/reference.py`: `SECTIONS = {"X1": section_x1}` (8.7).

## 4. Retire entries

`tests/retire/reference.txt`, the four lines of 12.1:
`test_fix_back::compara_progress` -> `TR::compara_blocks`; `test_fix_back::chembl_progress` ->
`TR::chembl_requests_logged`; `test_fix_back::pubchem_failed` -> `TR::chembl_without_pubchem_failed`;
`test_fix_back::tahoe_fallback` -> `TR::metadata_absent` (core's `tests/retire/core.txt` already retires this block
to `test_xref::tahoe_fallback` until xref; the runner takes the first entry by file name, so core's entry stands).
The replacements pass (section 6). In the build-step `run_tests` the four blocks print SKIP "pipeline failed" (the
legacy explorer stage stops: request `core--4`, open, to explorer-data), so RETIRED is shown only in the probe run of
section 6.

Conditional lines of 12.1 (nine, added after a probe pair: `run_tests --seed 0` with core's explorer fix of
`core--4` applied by hand, at ee668e8d and at this package's HEAD; each block below PASSes at ee668e8d and FAILs on
the converted output, because `reference/drug_classes.parquet` holds no row by default from round 3,
REFERENCE-XREF-N05, VALIDATE-REFERENCE-110):
- `tests/checks.py` class blocks -> `test_xref::suite_classes_fixture`: `(g) translation inhibitor ...` (tables) and
  `the translation inhibitor's drug note shows its class line ...` (vault), until `xref`; the validation blocks
  `sections 1 and 9: the translation-inhibitor caveat words ...`, `(a) the HDAC module is named by its driving class
  ...` and `report: sections 1-10 then Caveats and Files; section 3 by Tahoe and by ChEMBL classes`, until
  `validate-genotype`. No `tests/test_mechanisms.py` block failed.
- `test_fix_back::f1` (vault's 'At a glance' caveat of a rise under a translation inhibitor; 0 such gene notes) ->
  `test_xref::translation_flags`, until `xref` (deviation 12: 12.1 names checks.py and test_mechanisms.py only; f1
  reads the same empty class file, and 12.2 gives its sibling f2 the same replacement).
- the legacy direction blocks -> `-`, until `comparisons` (deleted feature: `tests/test_direction.py` is deleted by
  comparisons): `D1: TOP1 / TOP2 poisons are trap classes ...`, `D1: TOP2A -> CDKN1A or MDM2 from the planted
  poisons` (the drug-target families) and `D17: translation inhibitors' share of the evidence and their alert` (the
  class share of the same legacy module).
- `test_fix_back::f2` (0 per-line cells of translation inhibitors) is not listed here: 12.2 and request `reference--1`
  give it to `tests/retire/tables.txt` (or `xref.txt`) with `test_xref::translation_flags`; until tables applies the
  request it FAILs (request-caused, `reference--1`).
The block ids are the full ids of `tests/retire/blocks.tsv` (`run_tests.read_retire` and `match_entries`: 0
problems); the replacements are not written yet, so the class blocks show RETIRED_PENDING (naming xref) and the
direction blocks RETIRED (deleted feature).

## 5. Deprecated names and legacy units kept

- `reference.DEPRECATED = {"tahoe_genes": "integration", "tahoe_drugs": "integration"}`; the other names of 8.3 stay
  real module attributes with their e1e107c meaning (`COMPARA`, `COMPARA_KEEP`, `PROGRESS_STEP`, `_Req`,
  `_compara_stream`, `_fetch`, `fetch_chembl`, `log`, `urlopen`, `_retry`, `time`, `read_hgnc`, `run`);
  `test_contract::deprecated_unused` names none of them.
- Legacy units (2.6; FileSpecs with `legacy: <readers>` definitions; deleted by `reference--final`):
  `annotations.parquet` (validate, vault, html_map, query, explorer, relations, direction), `gene_sets.parquet`
  (validate, query, relations), `string_pairs.parquet` (validate, relations, html_map), `gene_coords.parquet`
  (direction, validate), `paralogues.parquet` (relations, validate; written only when the Compara rows were read,
  as at e1e107c, because `relations.read_sharing_source` reads its presence as "paralogues loaded"),
  `drug_annotations.parquet`,
  `drug_mechanisms.parquet`, `drug_classes.parquet` (query, validate, vault, html_map, direction, explorer). The
  legacy readers ran on the converted output: in the fixture pipeline direction, validate, vault and map finish; the
  explorer stage stops on columns of core's files only (request `core--4`).
- Kept for the legacy units only: `EMPTY_RULES`, `_legacy_gene_units`, `_write_legacy_drug_files`
  (`LEGACY_WRITERS`), `run` (e1e107c entry point).

## 6. Test results

Every command from the worktree root with `TAHOEMAP_TEST_MEMORY_GB=6`, seed 0. The rows marked "fix step" were run
again after the review fixes, at HEAD 6c393281 (code; the later commits change plan files only); the probe rows are
from the delivery (HEAD f62c87c8) and were not repeated. "probe" is the same `run_tests` on a copy of the tree with
core's explorer change of request `core--4` applied by hand (not committed), so that the legacy blocks run; the probe
baseline is ee668e8d with the same change.

| Check | Command | Result | Numbers |
|---|---|---|---|
| contract 9.1 static (fix step) | `python3 tests/test_contract.py --static` (log `static_fix2.log`) | PASS for this package | 29 checks: 17 PASS, 1 FAIL, 11 LEGACY. The FAIL `deprecated_unused` (10 problems) names cli and surfaces uses only (pre-existing; `core--final`, `contract--final`); the LEGACY hits naming reference are legacy readers (`mechanisms.py` re-declaring `SALT_WORDS`, `CATIONS`, `GREEK`, `NAME_RULES`) and the legacy unit `drug_annotations.parquet` column `chembl_n_mechanisms`. `ft_scan` PASS (a first draft of the flag-record bound named the record-file suffix: fixed in 54b6d990) |
| run_tests (fix step) | `python3 tests/run_tests.py --seed 0` (log `rt_fix2.log`) | 7 FAIL, none caused by this package's code | 149 PASS, 7 FAIL, 262 SKIP, 0 WARN, 15 LEGACY, 2 RETIRED, 0 RETIRED_PENDING (about 10 min; at delivery 146 PASS, 7 FAIL; baseline ee668e8d: 125 PASS, 5 FAIL, 262 SKIP, 15 LEGACY, 2 RETIRED). The same FAILs as at delivery: `run_tests::pipeline`, `test_export::explorer_command_line`, `test_contract::lists_off_on` (the legacy explorer stage stops: `core--4`, pre-existing); `deprecated_unused` (pre-existing); `schema_complete` 1761 problems = 1755 explorer.tmp (pre-existing, `core--4`) + 6 empty `list<int32>` columns (`reference--4`); `test_surfaces_rules::legacy_and_converted` (`reference--6`); `test_reference::output_fixture` (`reference--4`: the same 6 columns of 4 files). A first run of the fix step (log `rt_fix.log`, HEAD a8b4f4b7) had an eighth FAIL, `test_harness::compare_memory`: EXTRA 21 because the `OUT_BYTES` keys ending in `.parquet` gave info.json units of 5 segments, beyond `parameters.*.*.*`. Fixed in 6c393281 (keys are file stems); `compare_outputs` OUT OUT on the re-run stage then gave no EXTRA. The 262 SKIPs are the legacy blocks after the explorer stage stops (`core--4`), the four 12.1 blocks among them |
| run_tests probe | the same on the probe copy (log `probe_rt_final.log`) | 6 FAIL: request-caused or pre-existing | 328 PASS, 6 FAIL, 36 SKIP, 1 WARN, 16 LEGACY, 17 RETIRED, 21 RETIRED_PENDING (probe baseline: 319 PASS, 3 FAIL, 36 SKIP, 1 WARN, 17 LEGACY, 11 RETIRED, 15 RETIRED_PENDING). FAILs: `test_fix_back::f2` (`reference--1`), `schema_complete` 6 problems and `test_reference::output_fixture` (`reference--4`), `legacy_and_converted` (`reference--6`), `test_export::duplicate` and `deprecated_unused` (FAIL at the baseline too); WARN `checks::(c)` as at the baseline. 12.1: `compara_progress`, `chembl_progress`, `pubchem_failed` RETIRED (replacements PASS), `tahoe_fallback` RETIRED_PENDING through core's earlier entry; conditional lines: 6 RETIRED_PENDING (xref, validate-genotype), 3 RETIRED (deleted feature). The read-sharing block PASSes ("not assessed (HGNC and the Compara paralogues not loaded)"); the legacy readers direction, validate, vault, map, query, explorer ran on the converted output |
| reference 9.3 (fix step) | `python3 tests/test_reference.py` (log `tr_fix1.log`) | 25 PASS, 1 SKIP | 26 checks in 19 s (new: `symbol_count_any_position`, `source_rows_counted`, `memory_rule`; `need_formula`, `string_every_link` rewritten); `output_fixture` SKIPs standalone and FAILs inside run_tests only on the empty `list<int32>` columns (`reference--4`) |
| reference 9.4 fixture | `output_fixture` | numbers as the spec | genes 1,208 rows = G 1,208; drugs 95 rows = DR 95 (94 drugs and the vehicle); gtf_genes 295; ChEMBL parent for 93 of 94 drugs (chembl offline, snapshot 94 of 95); hgnc, uniprot, ncbi, reactome, hallmark, string_links, string_info, compara `offline`, their tables 0 rows |
| reference 9.5 invariance (fix step) | `python3 tests/test_invariance.py --to reference --variants R,N,K,P,D,S,X,chunks:min,chunks:7` (log `inv_fix.log`) | 7 PASS, 2 FAIL (request-caused) | base 0.3 min, peak 1.16 GB. R FAIL: SAME 912, DIFF 1, XREF_LABEL 47, CERTIFIED 28, EXCLUDED_RUN_FACT 69, EXCLUDED_LABEL 4 (the same DIFF as at delivery: `reference/flags/drug_chembl_parents_ge_record.parquet:n_chembl_candidates`, the ChEMBL name candidates of relabelled drugs; `reference--5`). N PASS: SAME 943, RULE 14. K PASS: SAME 942, RULE 15. P PASS: SAME 959 (79 s). D PASS: SAME 951, OPTION 10. S PASS: SAME 961. X FAIL: SAME 600, OPTION 1, schema_complete 9 empty `list<int32>` columns (`reference--4`) read through `H.to_status` as "unrecognised" (`reference--7`). chunks:min, chunks:7 PASS: SAME 961. 22-40 s per variant |
| reference 9.6 inert (fix step) | `python3 tests/test_inert.py --to reference --modes blank,random:1,extreme,min_cells` (log `inert_fix.log`) | 4 PASS | base 0.3 min, peak 1.20 GB; DIFF 0 in every mode. blank: SAME 814, EXCLUDED_FLAG 164 (changed 63); random:1: SAME 797, EXCLUDED_FLAG 181 (changed 114); extreme: SAME 807, EXCLUDED_FLAG 169 (changed 75); min_cells 1 and 100000: SAME 812, OPTION 2, EXCLUDED_FLAG 148 (changed 9) |
| reference 9.7 scale (fix step) | `tests/test_scale.py --stages reference --genes 62713 --zero-read-tokens 200 --low-read-tokens 200` | DEFERRED (machine); by hand: memory PASS, disk PASS, d5 FAIL (request-caused) | test_scale SKIPs here (35 GB free asked; 3-8 GB free on the shared disk). By hand with test_scale's own steps (section 7, run scale3): peak 0.323 GB against need 0.638 GB; output 4,730,381 B, 22 bounded keys within their bounds, the others 0.002 GB against 0.002 GB; d5_tokens: `reference--4`, `reference--7` |
| reference 9.8 (fix step) | line length, model names, words | PASS | the files of the package diff: 0 Python lines over 120; the model-name grep over the added lines of `git diff finalized...HEAD` finds no hit; the approval-note column is named in code once, in `xref_registry`; no scratch path in a committed file (REF-R5) |
| reference 9.9 docs | `docs/reference.md`, `docs/flags/reference.md` | PASS | `docs/flags/reference.md` = `flags.doc_markdown("reference")` (`flags_doc` PASS); `docs/reference.md` from section 9 of the spec, memory figure from `need` |

## 7. Memory, disk and times

`need(common.REAL_DIMS)` with nothing cached (`TR::need_formula`; deviation 13):
- memory 1.267 GB, the phase `legacy`: interpreter 0.08 + libraries 0.100 + HGNC 0.059 + GTF 0.044 + genes 0.232 +
  gene sets 0.088 + STRING links 0.110 + Compara pairs 0.188 + legacy units 0.367 (paralogue token pairs); the other
  phases: gene tables 0.766, STRING read 0.902, Compara read 1.156 GB;
- output disk 0.208 GB (0.571 GB with the `disk_bound`s); downloads 0.246 GB when nothing is cached; temporaries 0.08
  GB (the largest `.part` file);
- offline with nothing cached: 0.594 GB (the gene tables at G x 6,600 bytes; no source read).

Full synthetic cache (review REF-R1; the review's generator and caches at size factors 0.25 and 1.0: every source of
the stage, STRING lines and Compara rows in both directions; per-phase peaks from VmHWM reset before each function;
logs `fix_phases025_h.log`, `fix_phases100_h.log`, `fix_phases100nc_h.log`; outputs at 0.25 equal to those of the
code before the fix, table by table):

| size | G | STRING lines | Compara rows | peak RSS before the fix | peak RSS | need | 1.1 x need + 0.1 | rule |
|---|---|---|---|---|---|---|---|---|
| 0.25 | 15,678 | 3.43 M | 0.75 M | 1.139 GB | 0.463 GB | 0.468 GB (Compara) | 0.615 | PASS |
| 1.00 | 62,713 | 13.72 M | 3.00 M | 3.881 GB | 1.103 GB | 1.259 GB (legacy) | 1.485 | PASS |
| 1.00, no Compara file | 62,713 | 13.72 M | 0 | - | 0.859 GB | 0.978 GB (legacy) | 1.176 | PASS |

- Phase peaks at size 1.0 against `need_phases`: gene tables 0.668 / 0.764, STRING read 0.788 / 0.893, Compara read
  0.965 / 1.148, legacy units 1.103 / 1.259 GB. Before its first run the cache has no counts for HGNC, GTF, UniProt,
  NCBI and the gene sets and `need` is 1.267 GB.
- Fits (two sizes; `MEM_BYTES` adds about 15 %): STRING read 0.075 GB + 12.1 B per line; Compara read 0.054 GB +
  110.7 B per row; legacy paralogues 213 B per pair; legacy string_pairs 35 B per link; per gene 3,160 B held and
  5,710 B at the gene-table peak; HGNC 1,090 B per record, GTF 590 B per row, UniProt 1,990 B per entry, NCBI 400 B
  per row, gene sets 145 B per member.
- Output per row (size 1.0, measured against `OUT_BYTES`): string_links 21,626,150 B (3.15 B per link) against
  21,952,000; string_pairs 15,701,974 against 15,778,000; compara_pairs 20,330,533 (13.6 B per pair) against
  21,000,000; paralogues 20,447,313 against 21,000,000; gene_set_members 2,425,788 against 2,806,962; gtf_genes
  2,726,280 against 2,884,798; hgnc_symbols 1,229,091 against 1,350,000; token_ensembl_ids 798,315 against 877,982.
  genes.parquet (6.2 MB) and annotations.parquet (3.7 MB) hold the synthetic texts (repeated; the real texts are
  longer): estimates G x 900 and G x 850, bounds G x 3,000.
- `TR::memory_rule` (every run of test_reference): a cache at 0.1 x every source (G 6,271, 1.37 M STRING lines, 0.3 M
  Compara rows), the stage twice in a fresh interpreter: run 1 (plan counts) peak 0.320 GB against need 1.058; run 2
  (sidecar counts) peak 0.324 GB against need 0.343 GB (limit 0.477); with `TAHOEMAP_TEST_CHUNKS=min` 0.307 against
  0.300 (limit 0.430); every output within its bound or 10 % + 1 MB.

Scale (acceptance 7). `tests/test_scale.py --stages reference --genes 62713 --zero-read-tokens 200
--low-read-tokens 200` SKIPs on this machine: its precheck asks 35 GB free and the shared disk had 4-10 GB. The same
steps were run by hand (`<work folder>/tools/scale_ref.py`: test_scale's own `generator_block`, `stage_options`,
`get_need`, `run_streamed` with its /proc peak sampling, `measure_checks`, `d5_block`, under its heavy lock; inputs
build and effects only, the expression files removed after build for disk), `TAHOEMAP_TEST_CHUNKS=min`, offline with
a copy of the fixture cache (a 295-gene GTF and the ChEMBL snapshot; no HGNC, STRING or Compara file), seed 0, G
62,719 (G_base 1,202 + 61,111 extra + 200 zero-read + 200 low-read; DR 95, D 283):

| run | HEAD | peak RSS | mem need | memory rule | output bytes | disk rule | d5_tokens |
|---|---|---|---|---|---|---|---|
| scale1 | 27fd01f5 | 0.372 GB | 0.238 GB | FAIL (limit 1.1 x 0.238 + 0.1 = 0.362) | 4,724,158 | FAIL | FAIL |
| scale2 | 61267ee7 | 0.375 GB | 0.370 GB | PASS (limit 0.507) | 4,724,339 | FAIL (2.7 formula) | FAIL (request-caused) |
| scale3 (fix step) | 6c393281 | 0.323 GB | 0.638 GB (phase gene tables) | PASS (limit 0.802; 0.638 <= 3 x 0.323 + 0.5) | 4,730,381 | PASS: 22 keys with a bound within it; the others 0.002 GB against 0.002 GB | FAIL (request-caused) |

- scale3 (log `scale3.log`, `by_hand_reference.json`): stage 0.1 min, exit 0, 44 files; inputs (unmeasured):
  generator PASS (1.3 min, data 0.52 GB, peak 1.109 GB against need 1.392), build 0.6 min (peak 0.72 GB), effects
  13.9 min (peak 0.46 GB). A first attempt stopped in effects (exit -7) when the shared disk filled.
- Memory: offline with the fixture cache only the GTF (295 genes; counted at `NEED_PLAN` 63,000 before the first
  run) and the gene tables are read; `need` counts the gene-table phase at G x 6,600 bytes, measured with every
  source present, so it is above the offline peak (0.638 against 0.323 GB; at delivery 0.370 against 0.375).
- Disk: the files whose size depends on the data carry a `disk_bound` (deviation 13): genes and annotations at G x
  3,000 bytes, the GTF tables, the empty STRING, Compara, HGNC and gene-set tables, and the flag record files (tlib
  sizes them at one row per position). The other files (token_ensembl_ids, the flag masks, the drug tables, the json
  and README files) are within 10 % + 1 MB: 0.002 GB against 0.002 GB. At delivery the 2.7 formula gave 124 MB
  against 4.7 MB (FAIL).
- After the run the GTF sidecar records its 295 rows; `need(REAL_DIMS)` with the same options is then 0.594 GB.
- `d5_tokens` (request-caused): schema_complete has the 6 empty `list<int32>` columns of `reference--4`, and
  `test_scale.d5_block` reads schema_complete's status string as "unrecognised" (FAIL even with 0 problems; request
  `reference--7` to harness). The 200 zero-read tokens all carry `no_reads_in_source`.

Times: the reference stage at the full synthetic size 28 s (offline cache; 25 s without Compara), at 0.25 8 s; on
the fixture (G 1,208, DR 95) 2 s; `TR` 26 checks in 19 s (`memory_rule` 11 s).

## 8. Requests

| File | To (owner) | Change | Status |
|---|---|---|---|
| `reference--1.md` | tables (`tests/retire/tables.txt`) | retire lines `checks::(l)`, `checks::(n)` -> `test_xref::drug_annotation_view`, `dd_annotation_flags`; `test_fix_back::f2`, `per_line_rise` -> `test_xref::translation_flags` (if they fail on tables' output) | open |
| `reference--4.md` | contract (`tahoemap/schema.py`) | an object column with no value (empty table) has dtype "empty", matching a declared `list<...>`/string/json; 6 such columns in the fixture run, 9 in variant X | open |
| `reference--5.md` | harness (`tests/compare_outputs.py`) | units of flag files whose registry source is `xref:*` give XREF_LABEL in R and X | open |
| `reference--6.md` | surfaces-base (`tests/test_surfaces_rules.py`) | `legacy_and_converted` expects "converted" for the sections whose part has landed (X1 from round 3) | open |
| `reference--7.md` | harness (`tests/test_scale.py`, `tests/test_invariance.py`) | `d5_block` and `schema_complete_after` take schema_complete's (status, detail) as is (now `H.to_status` reads the status string as unrecognised: FAIL even with 0 problems; variant X and `d5_tokens`) | open |
| `reference--final.md` | reference (round 9) | delete the legacy units, `EMPTY_RULES`, `_legacy_gene_units`, `_write_legacy_drug_files`, `run`, the `DEPRECATED` names | open (standing) |

Not filed: `reference--2` (spec 8.6): its change is already in the tree; `tests/test_scale.py` passes `--offline
--reference-cache tests/fixtures/reference_cache` through `H.BASE_OPTIONS` and
`tests/fixtures/reference_cache/README.md` states the GTF cut (5 header lines, 295 genes) and the ChEMBL snapshot.
`reference--3` is deleted in the spec (duplicate).

## 9. Deviations from the spec text

1. `DRUG_META_NOT_READ` holds no literal: it is derived from `xref_registry.XREF_SOURCE_COLUMNS["drug"]` minus
   `DRUG_META_COLUMNS`, because `test_harness::source_text_not_copied` allows one module naming the column, and
   xref_registry already does. The model-name scan therefore finds the column name in xref_registry only.
2. Legacy `annotations.parquet` `start`, `end`, `entrez_id` and `drug_mechanisms.parquet` `direct_interaction`: the
   e1e107c files held nullable Int64 / boolean; the schema module has no nullable integer, so they are float64 with
   NaN for "none" (values equal; readers compare numbers).
3. `token_ensembl_ids.parquet`: spec 2.5 gives keys (`col`, `position`) with `position` a key. The position is the
   code-point order of the token's Ensembl id strings, a label order: variant K relabels the ids and reorders them,
   so with that key the ids of a two-id token were compared crosswise (DIFF). Keys are (`col`, `ensembl_id`) (the id
   is mapped by the harness) and `position` is an xref unit with label rule `ensembl_id_choice` (whose text now
   names the code-point order of a token's ids): RULE in N/K, XREF_LABEL in R/X, SAME elsewhere. A first attempt
   (keys `col`, `tie_group = "col"`) failed variant P: tie groups are compared by their raw ids, and P permutes the
   cols inside core's zero-read key tie group (DIFF on 4 rows).
4. The legacy `annotations.parquet` `ensembl_id` holds all ids of a token joined (e1e107c held the first).
5. Cached files: the sidecar is recomputed when the file size differs or the file is newer than its sidecar (a
   copied cache without sidecars, as the fixture's, works offline).
6. Name-key columns (`text` of `chembl_candidates`, the drug name columns) carry `label_field drug`, so R/N/K map
   them; the legacy drug files carry `row_rule chembl_name_lookup`.
7. Output disk 0.208 GB (0.571 GB with the bounds) against the spec's 0.24 GB: `need` sizes every file of 2.5 and
   the flag files per row as measured on the synthetic full cache (`OUT_BYTES`; deviation 13); `docs/reference.md`
   states 0.21 GB.
8. `drugs.parquet` has DR = 95 rows on the fixture (94 drugs and the vehicle); the spec's "(94)" counts drugs without
   the vehicle. ChEMBL parent for 93 of 94 non-vehicle drugs, as the spec says.
9. Added beyond the text (items -111, -145): `sources.json["flags"]` counts per flag id (role `flag_tally`) and the
   source statuses in the stamp info (`cli.reference_missing` reads them).
10. `SOURCE_IDENTIFIERS` gains the legacy table names `drug_mechanisms`, `drug_mechanisms.parquet` and the snapshot
    key `chembl mechanisms` (identifiers of sources, not words of this package).
11. The legacy `paralogues.parquet` is optional (`required=False`): it is written only when the Compara rows were
    read, as at e1e107c. An always-written empty file made `relations.read_sharing_source` report "Compara
    paralogues" offline, and `checks::"counts in two units ... read-sharing copies not assessed"` failed in the
    probe run; `TR::legacy_units` now checks both cases (file and rows with Compara; no file, "HGNC only"
    without).
12. `test_fix_back::f1` has a conditional retire line (section 4) though 12.1 names the class blocks of
    `tests/checks.py` and `tests/test_mechanisms.py` only: it fails for the same reason (no class rows by
    default) and 12.2 retires its sibling `f2` to `test_xref::translation_flags`.
13. `need` (review REF-R1, REF-R3): the holds of 2.7 (genes frame G x 1,500, HGNC x 1,100, STRING n_links x 26, a
    64 MB read block: 0.47 GB) left the Compara phase out and counted the STRING links, not the lines; the measured
    peak at full synthetic size was 3.88 GB. `need` now counts four phases with everything held in each
    (`need_phases`: gene tables, STRING lines, Compara rows, legacy units), per unit as measured at two sizes
    (`MEM_BYTES`), with the counts from the cache sidecars (`NEED_PLAN` when a file has none): 1.27 GB at REAL_DIMS
    with nothing cached, 0.59 GB offline with nothing cached. Output bytes per row (`OUT_BYTES`) with a
    `disk_bound` for the data-dependent files (deviation 7). `HGNC_RECORDS_PLAN`, `STRING_LINKS_PLAN`,
    `COMPARA_PAIRS_PLAN` and `GENE_PEAK_BYTES` are replaced by the dicts `NEED_PLAN`, `MEM_BYTES`, `OUT_BYTES`
    (parameters; `TR::need_formula`, `TR::memory_rule`, `docs/reference.md`).
14. Read blocks (review REF-R1): `STRING_BLOCK_ROWS` is 40,000 lines, not 2,000,000: pyarrow's CSV reader holds a pool
    that grows with the block (about 22 MB at 1 MB blocks, 217 MB at 24 MB blocks, measured). The Compara cache is
    read in blocks of `COMPARA_READ_ROWS` (25,000). Both are bounded by `common.chunk_size` with the per-line holds
    `STRING_ROW_HOLD` / `COMPARA_ROW_HOLD`; `STRING_LINE_BYTES`, `COMPARA_LINE_BYTES`, `STRING_GZ_BYTES_PER_LINE`
    and `LEGACY_BLOCK_ROWS` are new parameters. The links are sorted as one int64 key per line (lower index, higher
    index, score) in place instead of `np.lexsort`: the same links, scores and counts.
15. `string_proteins.parquet` (review REF-R4): a protein of the links file that the info file lacks gets a row after
    the info rows (`placed_by` -1, empty preferred name, in the order of its first line), so every line is part of a
    written link (2.4.9 lists the info rows only). `sources.json` gains `proteins_not_in_info` (string_links) and
    `skipped_reason` (every source); UniProt, NCBI and Compara rows not written are counted in `rows_skipped` with
    their ids (`TR::source_rows_counted`).
16. The cache sidecars record the row counts of a file after it is read (`n_rows`, `n_links`, `n_pairs`,
    `n_members`; `ROW_COUNT_KEYS`), and drop them when the file no longer matches its sidecar. `need` reads them
    (2.7 named the STRING `n_rows` only).
17. `n_tokens_same_symbol` (review REF-R2) counts the tokens whose ';' list holds the token's first symbol at any
    position (the FileSpec definition; equal to the `symbol_tokens` hits with code 0), not only first symbols.

## 10. Known limits

- Request-caused FAILs at delivery: `test_reference::output_fixture` and `schema_complete` (`reference--4`),
  invariance R (`reference--5`), invariance X (`reference--4`, then `reference--7`),
  `test_surfaces_rules::legacy_and_converted` (`reference--6`), `test_fix_back::f2` in the probe (`reference--1`),
  the by-hand `d5_tokens` (`reference--4`, `reference--7`); in the plain run the legacy blocks SKIP after the
  explorer stage stops (`core--4`). Pre-existing FAILs not caused by this package: `deprecated_unused` (cli and
  surfaces names, `core--final` / `contract--final`), `schema_complete` explorer.tmp problems, `lists_off_on`,
  `run_tests::pipeline` and `test_export::explorer_command_line` (explorer stage, `core--4`), `test_export::duplicate`
  (probe, FAIL at the baseline too).
- `test_scale` itself SKIPs on this machine (35 GB free asked); its steps were run by hand (section 7).
- The online paths (HGNC, UniProt, NCBI, Reactome, hallmark, STRING, Compara, ChEMBL, PubChem) are tested with a local
  fake server (`TR`); no real download was made on this machine (no network for these hosts).
- The fixture run is offline: HGNC, STRING and Compara tables are empty there. Their memory is measured on the
  synthetic full cache (section 7; `TR::memory_rule` at 0.1 x every source), whose texts are synthetic: the real
  HGNC, UniProt and NCBI texts are longer, and `MEM_BYTES` for them carries the measured value plus about 15 %
  only. The output files that hold those texts (genes, annotations) carry a `disk_bound` of 3,000 B per gene.

## 11. Review responses

The review (`plan/reviews/reference.md`, head d4aba045) found five problems; each is answered there in full
("Responses (fix step)") with the commands and numbers.

| Finding | Answer | Fix (commits) | Check that would have caught it |
|---|---|---|---|
| REF-R1 (major) need 6.5 x below the peak | fixed | Compara and STRING read as pyarrow blocks into integer codes and one int64 key per line, sorted in place; `list<int32>` columns as Arrow ListArrays; legacy units in blocks with int32 crosses; heap trimmed between phases (e4828405..ba1eb227). `need` by phases from the sidecar counts (a9f61a74). Peak at full synthetic size 3.881 -> 1.103 GB, need 0.598 -> 1.259 GB; outputs unchanged | `TR::memory_rule` (9.6 rule on a 0.1 x full cache, both runs), `TR::need_formula` |
| REF-R2 (major) n_tokens_same_symbol on first symbols only | fixed | count over every symbol of every token (e4828405) | `TR::symbol_count_any_position` |
| REF-R3 (minor) disk sizes 3 x off | fixed | `OUT_BYTES` per measured unit, `disk_bound` for data-dependent files, Compara pairs from the sidecar (a9f61a74, ac35bb39) | `TR::need_formula`; the disk part of `TR::memory_rule`; section 7 per-file numbers |
| REF-R4 (minor) rows dropped uncounted | fixed | unknown STRING proteins as extra `string_proteins` rows (placed_by -1); UniProt, NCBI, Compara drops in `rows_skipped` / `skipped_ids` / `skipped_reason` (b87eb5f3) | `TR::string_every_link`, `TR::source_rows_counted` |
| REF-R5 (minor) scratch path with a model name | fixed | line 7 names `<work folder>/logs`; no scratch path in a committed file | the model-name grep over the package diff (section 6, row 9.8) |

