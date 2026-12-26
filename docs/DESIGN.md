# Design

The suite turns the gene-token counts of Tahoe-100M and its experimental design into numbers, and writes every number
with its definition. This page states the rules every stage follows, the test of each rule, the contract modules that
carry them, and the layers built on the numbers. The spec of contract 2.0.0 is `plan/spec/01-contract.md`; its
user-facing form is [contract.md](contract.md).

## 1. Rules and decisions, each with its test

| Rule | Statement | Test |
|---|---|---|
| A1 | No name, annotation, name pattern, curated list or label order enters a number. The design is which well holds which line, drug, dose and plate, the well's slot, and the vehicle identity. | `tests/test_invariance.py` variants R, N, K, P, D, S (relabelled, renamed, permuted, re-split data: numeric outputs equal after mapping); `test_contract.numeric_tree` (numeric modules import no annotation module and name no cross-reference file or column) |
| A2 | Gene annotations, drug targets, genotype records, published gene lists and suite lists are read only by the `reference` and `xref` stages and by registered readers (validate, surfaces), after the numbers. | `test_contract.numeric_tree`, `test_contract.numeric_beside_xref` (numeric outputs unchanged with `reference/` and `xref/` present), `test_invariance` variant X, `test_contract.xref_writes` (the xref stage changes only `xref/`) |
| A3 | Flags are computed from finished numbers or cross-references and written only into flag-role units; no value, row, order, cut or file depends on a flag or a flag threshold. | `tests/test_inert.py` modes `blank`, `random:1`, `extreme`, `min_cells` (every unit outside the flag roles equal; flag units change); `test_contract.ft_scan` (thresholds read only inside the registered flag functions) |
| A4 | Every token, drug-dose (vehicle included), line (the no-line-id group included), well, plate, pair and test is written; a capped list states "k of N" and names the file with all N rows. | `test_contract.schema_complete` (row counts against the dims); the rules tests of the surface packages (`common.k_of_n` text and the named file) |
| A5 | Outputs, docstrings, README texts, registry texts and FileSpec definitions carry numbers and their definitions only: no arrow or warning sign, no grade, no word of `common.BANNED_WORDS`. | `test_contract.numeric_clean`, `test_contract.identifiers`, `test_docs::no_banned_words` |
| A6 | Seeds come from a purpose and sizes (`keys.label_free_seed`); orders are by data keys; ties are broken by a key or marked in a tie column, never by a name. | `test_contract.seeds`, `test_contract.keys`, `test_invariance` variants P and K |
| D1 | Every corrected value has its uncorrected twin beside it (`twin_of` in the FileSpec). | `test_contract.twins` (the twin table `TWIN_NAMES` of `tests/test_contract.py`) |
| D2 | Genotype and drug-target comparisons are separate cross-reference tables (`xref/genotype/`, `xref/crossref/`). | `test_contract.numeric_tree` (no genotype or target column in numeric outputs); `tests/test_xref.py`, `tests/test_xref_genotype.py` |
| D3 | The review layer and the seed prose of the vault are removed: no folder, test, command or API client of them (status below the table). | `test_contract.deleted` |
| D4 | The vehicle is the drug whose label starts with 'DMSO', or the label given with `--vehicle`. | `test_invariance` variant D (vehicle renamed and named with `--vehicle`: outputs equal after mapping); `test_contract.vehicle` |
| D5 | Every gene token `0 .. G-1` of the gene metadata is a column of every per-token output; tokens with zero reads carry the flag `no_reads_in_source`. | `test_contract.schema_complete`, `tests/test_scale.py` at the real width (62,713 tokens with 200 zero-read and 200 low-read tokens) |

<!-- gen:stages review-seed -->
Status of the review layer's last files and the seed notes of the vault (decision D3): `tahoemap/review/` (3 files),
`tahoemap/vault_seed/` (116 files) are in the repository until package vault lands and deletes them; until then the
e1e107c vault imports the first and copies the notes into `vault/`.
<!-- /gen:stages -->

<!-- gen:stages suite-lists -->
Status of the suite-list rule: in force in packages space; the e1e107c modules of packages comparisons, xref,
validate-genotype, vault, map, lookups, explorer-data read `tahoemap/data/control_sets.json` or
`tahoemap/data/drug_classes.json` with or without `--with-suite-lists` until their package lands.
<!-- /gen:stages -->

Numbers are compared with one tolerance (contract 1.1): integers, strings, keys, labels and flag ids exactly; float64
and float32 within a relative 1e-6 of the larger value or 1e-6 of the column's 99th percentile of absolute values;
float16 within 2^-10; NaN equals NaN.

## 2. Contract modules

| Module | What it holds |
|---|---|
| `tahoemap/common.py` | `CONTRACT`, `STAGES`, `STAGE_DIRS`, `STAGE_READS`, `REAL_DIMS`, `BANNED_WORDS`, `CITATION`; stage helpers and `active_stages()`; dims; the vehicle rule (`is_vehicle`, `vehicle_record`); chunk sizes, the memory and disk estimate `Need` and `mem_need`; atomic writers and readers; stamps; q and p in log10 form; `k_of_n` and `cap_rows` |
| `tahoemap/flags.py` | the flag registry (`registry`, `entry`, `ids`), thresholds, test modes, storage (`write`, `read_mask`, `read_set`) and the render rule (`render`) |
| `tahoemap/keys.py` | hash primitives and data digests, `sort_with_ties`, the key builders of every entity, `compound_halves`, `label_free_seed`, `top_k`, `tie_rep` |
| `tahoemap/schema.py` | the dataclasses (FileSpec, Col, Axis, Entity, Option, Param, Command), `ROLES`, `load()`, `spec_for`, `readme(stage)`, `param(name)`, `parameters_record(stage)`, `landed_packages()` |
| `tahoemap/xref_registry.py` | the xref parts, the registered readers (`XrefUse`), the label rules, `check_numeric_tree`, `read` (a read of `reference/` or `xref/` by a consumer that did not register it raises `UnregisteredRead`) |
| `tahoemap/cli.py` | commands, options (each with the stages whose results it changes and those that record it), the run plan, stamps, the preflight, `run_stage` and `status` |

Each package extends the contract through its own part files (`tahoemap/schema_parts/<package>.py`,
`tahoemap/data/flags/<package>.json`, `tahoemap/xref_parts/`, `tahoemap/surface_parts/`); the presence of a schema
part marks the package as landed.

## 3. Stage order and reads

<!-- gen:stages -->
1. `build`: per (well, line) token counts summed over the cells; the well position of each sample. Writes `atlas/`;
   reads no OUT folder; reads from the Tahoe source: expression parquet files (genes, expressions, sample, cell_line_id,
   plate, drug, BARCODE_SUB_LIB_ID); sample metadata (sample, drugname_drugconc, plate, mean_gene_count,
   mean_tscp_count, mean_pcnt_mito); gene metadata (token_id, gene_symbol, ensembl_id as labels); --layout CSV; status:
   converted (package core, contract 2.0.0).
2. `effects`: log CPM, plate baseline, composition shift, well effect, position correction, z, plate-dose factors; per
   drug-dose lfc, z, p and BH q, calls; relative abundance; per-line slope; label-free keys; every corrected value with
   its uncorrected twin. Writes `atlas/effects/`; reads `atlas/`; reads from the Tahoe source: gene metadata (labels);
   sample metadata (as build); cell line metadata Cell_ID_Cellosaur, cell_name, Cell_ID_DepMap (labels only, legacy
   lines.csv); status: converted (package core, contract 2.0.0).
3. `tensor`: per (token, well, line) and per (token, drug-dose, line) values. Writes `tensor/`; reads `atlas/`,
   `atlas/effects/`; reads from the Tahoe source: none; status: converted (package core, contract 2.0.0).
4. `tables`: per-entity tables of the pooled and per-line values; calls and counts; lists as k of N. Writes `tables/`;
   reads `atlas/`, `atlas/effects/`, `tensor/`; reads from the Tahoe source: cell line metadata cell_name,
   Cell_ID_DepMap, Cell_ID_Cellosaur (labels only); status: converted (package tables, contract 2.0.0).
5. `embed`: the vector space: fit set, standardising, broad components, SVD, half spaces, drug-dose similarity. Writes
   `embed/`; reads `atlas/effects/`, `tensor/`, `tables/`; reads from the Tahoe source: none; status: converted (package
   space, contract 2.0.0).
6. `relations`: gene relations by cosine with FDR curves and the half rule; lines shared by a pair. Writes `relations/`;
   reads `atlas/effects/`, `tensor/`, `tables/`, `embed/`; reads from the Tahoe source: none; status: converted (package
   space, contract 2.0.0).
7. `graph`: gene graph, modules and arms, the nodal and signed maps, module values. Writes `graph/`; reads
   `atlas/effects/`, `tensor/`, `tables/`, `embed/`, `relations/`; reads from the Tahoe source: none; status: converted
   (package space, contract 2.0.0).
8. `comparisons`: groups of lines compared and per-line values correlated; every test with its p and q. Writes
   `comparisons/`; reads `atlas/`, `atlas/effects/`, `tensor/`, `tables/`, `embed/`, `relations/`, `graph/`; reads from
   the Tahoe source: none; status: e1e107c behaviour until package comparisons lands.
9. `reference`: source records (HGNC, Ensembl, UniProt, NCBI, gene sets, STRING, Compara, ChEMBL, Tahoe metadata)
   matched to tokens and drugs. Writes `reference/`; reads `atlas/`, `atlas/effects/`; reads from the Tahoe source: gene
   and drug metadata (every column except the AI-written approval-notes column); status: converted (package reference,
   contract 2.0.0).
10. `xref`: cross-references joined to the finished numbers; suite lists only with `--with-suite-lists`. Writes `xref/`;
    reads `atlas/`, `atlas/effects/`, `tensor/`, `tables/`, `embed/`, `relations/`, `graph/`, `comparisons/`,
    `reference/`; reads from the Tahoe source: every metadata column except the AI-written approval-notes column;
    tahoemap/data/gene_set_lists.json; suite lists with --with-suite-lists; Tahoe's pseudobulk DE table with
    --with-tahoe-de; status: e1e107c behaviour until package xref lands.
11. `validate`: published gene lists in the vector space, per drug-dose and against the modules. Writes `validation/`;
    reads `atlas/`, `atlas/effects/`, `tensor/`, `tables/`, `embed/`, `relations/`, `graph/`, `comparisons/`,
    `reference/`, `xref/`; reads from the Tahoe source: as xref, through xref_registry; status: e1e107c behaviour until
    package validate-genotype lands.
12. `vault`: Obsidian notes built from the numbers and the schema. Writes `vault/`; reads `atlas/`, `atlas/effects/`,
    `tensor/`, `tables/`, `embed/`, `relations/`, `graph/`, `comparisons/`, `reference/`, `xref/`, `validation/`; reads
    from the Tahoe source: none; status: e1e107c behaviour until package vault lands.
13. `map`: the gene map page: nodal map, signed map, tour, physics tabs. Writes `map/`; reads `atlas/`,
    `atlas/effects/`, `tensor/`, `tables/`, `embed/`, `relations/`, `graph/`, `comparisons/`, `reference/`, `xref/`,
    `validation/`, `vault/`; reads from the Tahoe source: none; status: e1e107c behaviour until package map lands.
14. `explorer`: the explorer: a static site and its data volumes. Writes `explorer/`; reads `atlas/`, `atlas/effects/`,
    `tensor/`, `tables/`, `embed/`, `relations/`, `graph/`, `comparisons/`, `reference/`, `xref/`, `validation/`,
    `vault/`, `map/`; reads from the Tahoe source: none; status: e1e107c behaviour until package explorer-data lands.

Order a run uses at this commit (`common.active_stages()`): build, effects, tensor, reference, tables, embed, relations,
graph, direction, validate, vault, map, explorer.

Substitutions in force while packages land:

- direction runs in the place of comparisons (tahoemap/comparisons.py does not exist yet).
- xref is left out (tahoemap/xref.py does not exist yet).
- reference runs right after tensor (a numeric stage module is not converted yet).
<!-- /gen:stages -->

Each stage writes `stages/<stage>.json` (version, contract, options in force, minutes) and `<folder>/info.json`
(`parameters`, `flag_thresholds`, counts). A stage is out of date when its version, the contract, a RESULT option or
an earlier stage it reads changed; `status` says which and why.

## 4. Schema, roles and FileSpecs

Every file a converted stage writes is matched by exactly one FileSpec of the merged schema (`schema.load()`). A
FileSpec declares the path pattern, the kind, the rows (for example `G` for a per-token table, `D*G` for a drug-dose x
token table), the keys, the declared order, the tie column, and every column, JSON key path or array with its dtype,
role, unit and definition. Arrays declare their axes (`gene`, `well`, `line`, `dd`, `drug`, `plate`, `vp`, `profile`,
`slot`, `lane`, and the axes packages add). Every file and column: [files.md](files.md), generated from the schema;
each stage folder holds the same text as `README.md` (`schema.readme(stage)`).

| Role | Meaning |
|---|---|
| `key` | an index of an entity or a data digest |
| `key_ref` | a value holding another entity's index |
| `tie` | tie group, tie size and tie mark columns |
| `order` | a rank or position inside a declared order |
| `label` | a source label (symbol, token id, Ensembl id, drug, dose label, cell line id, cell name, plate label, sample) |
| `design` | the experimental design (conc, unit, slot, `is_vehicle`, `no_line_id`, half, number of wells by design) |
| `value` | a corrected number |
| `twin` | the uncorrected twin of a value |
| `statistic` | a test statistic, p, q, their log10 forms, n, count, call by rule, correlation, rank statistic |
| `flag`, `flag_text`, `flag_tally`, `flag_record` | flag masks and id lists, text rendered from flag templates, flag counts, numbers carried by a flag record |
| `xref` | a value from a cross-reference or computed from one |
| `run_fact` | a fact of the run (time, memory, paths, host, library versions, file digests) |
| `text` | generated text that is neither flag nor xref text |
| `option_record` | a unit that records an option value or a value set by one |

Parameters are registered once (`Param` records) and read by value: each stage writes
`info.json["parameters"] = schema.parameters_record(stage)`, and every page prints those records. The values at this
commit are in [method.md](method.md).

## 5. Keys and ties

Every entity has a label-free index, written by effects to `atlas/effects/keys/<entity>.parquet` and used as the index
of every axis of that entity in every output.

| Entity | Index | Order | Within a tie |
|---|---|---|---|
| gene token | `col` | `reads_total` descending, then a 128-bit data digest | `token_id` |
| line | `line` | `reads_total` descending, then the data digest | `cell_line_id` |
| plate | `plate` | `reads_total` descending, then the data digest | plate label |
| well | `w` | `plate`, `slot` (unknown slots last), `reads_total` descending, the data digest | sample label |
| drug | `drug_rank` | `reads_total` descending, then the data digest | drug label |
| drug-dose | `dd` | `drug_rank`, `conc` (NaN last), `reads_total` descending, the data digest | dose label |
| plate-dose group | `vp` | `plate`, `conc` (NaN last) | dose label |
| profile | `profile` | `w`, `line` | - |

Entities with identical data form a tie group (`*_tie_group`, `*_tie_size`); every zero-read token is in one tie
group. A list ordered by a value breaks value ties by the entity key and writes a tie column where rows remain equal.
The compound halves (`keys.compound_halves`) split the drugs by a permutation seeded with
`label_free_seed("compound_halves", n_drugs)`; every dose of a drug is in its drug's half. Every seed is
`label_free_seed(purpose, sizes...)`: a purpose string and integers only.

## 6. Flags

A flag is an entry of the registry (`tahoemap/data/flags_registry.json` and one part per package in
`tahoemap/data/flags/`): id, level (the axes it is set on), stage, source, the function that computes it, its rule,
inputs, thresholds and render template. Flags are written into flag-role units only (A3). Every reader shows them as
ids beside the numbers with the rule and the thresholds in effect: the vault, the map, the explorer, the look-ups, the
dossier and the validation report. Format, storage, thresholds and test modes: [flags.md](flags.md).

<!-- gen:flags-index -->
Flag ids in the merged registry: 59, in 4 package parts:

- [docs/flags/core.md](flags/core.md): 33 flag ids
- [docs/flags/reference.md](flags/reference.md): 10 flag ids
- [docs/flags/space.md](flags/space.md): 4 flag ids
- [docs/flags/tables.md](flags/tables.md): 12 flag ids
<!-- /gen:flags-index -->

## 7. The xref layer

The numeric stages (build to comparisons) read counts and the design only. Cross-references enter afterwards in two
stages: `reference` records which Tahoe token or drug each source record matches, and `xref` joins those records to
the finished numbers in three parts: `effects` (the published S-phase and G2/M-phase lists summed into module columns,
the regression of each token's pooled lfc on them and `cc_share`, the predicted share of the pooled lfc, written with
the pooled lfc and the slopes beside it), `crossref` (gene pairs with coordinates, STRING, Compara and gene sets;
drugs with the Tahoe and ChEMBL annotations side by side; the drug-target comparison of decision D2) and `genotype`
(the Tahoe cell-line records joined to lines and the genotype comparisons of D2, in `xref/genotype/`; definitions in
[validation.md](validation.md)). Tahoe and ChEMBL annotations are xref tables after the numbers;
`tahoemap/data/control_sets.json` and `tahoemap/data/drug_classes.json` are suite lists read only with
`--with-suite-lists`, and the comparison of the two annotations is shown as flag ids. The definitions are in
[xref.md](xref.md) and [reference.md](reference.md).

<!-- gen:stages xref -->
Status of `xref`: e1e107c behaviour until package xref lands.
<!-- /gen:stages -->

<!-- gen:stages suite-lists -->
Status of the suite-list rule: in force in packages space; the e1e107c modules of packages comparisons, xref,
validate-genotype, vault, map, lookups, explorer-data read `tahoemap/data/control_sets.json` or
`tahoemap/data/drug_classes.json` with or without `--with-suite-lists` until their package lands.
<!-- /gen:stages -->

## 8. Surfaces

The vault, the gene map, the explorer, the look-ups and the dossier select, order and show the stored numbers; the
few values they compute on display are defined in [surfaces.md](surfaces.md), with the status of each surface. The
vault is built from the numbers and the schema. The physics tabs of the map: [DESIGN-physics.md](DESIGN-physics.md).

<!-- gen:stages vault -->
Status of `vault`: e1e107c behaviour until package vault lands.
<!-- /gen:stages -->

The stages whose numbers the surfaces show, as definitions (the full text is in [method.md](method.md)):

- tables: one row per gene token and drug-dose in `tables/gene_dd.parquet` (every pair); `lines_up_keys` holds every
  line that passes the per-line rule; `drug_line_top` holds the first TOP_CELLS (drug-dose, line) cells per token and
  direction by per-line z beyond the calibrated cut, with N (`n_cells_passing`) and `n_tied_beyond`; no flag adds or
  removes a row; `drugdoses.top_up_cols` holds the first TOP_GENES called tokens by z with N = `n_genes_up`.
  `lfc_vs_dmso` = pooled lfc + the mean over the drug-dose's used wells of the plate's vehicle offset; the vehicle is
  found by `common.is_vehicle`, and the number of vehicle wells per plate is the column `n_vehicle_wells` of
  `tables/plates.parquet`.
- embed: the space is fitted on the numeric fit set (counts of called tokens and per-line hits); flags enter no number
  of the space. Twins: the `*_unscaled` projections, the `*_with_broad` space fitted without removing the broad
  components, and the removed components themselves. The vector of a drug is the vector of its `best_dd` (tables: the
  drug-dose with the most called tokens, the higher conc on equal counts; no flag is read); every dose has its own
  vector. The compound halves come from `keys.compound_halves`; seeds from purposes and sizes. Drug classes are not in
  the space tables; class comparisons are xref units.
- relations: partners by absolute cosine, the robust z of the cosine, the two half-space cosines, the sign-concordance
  FDR and the half rule code; joins to published pairs, name-derived pairs and gene coordinates are xref units.
- graph: the nodal map is t-SNE with distance 1 - abs(cos) (opposite vectors near), the signed map with 1 - cos
  (opposite vectors apart); partner preservation is the share of each token's 15 strongest partners among its 50
  nearest map neighbours, beside the chance level. A module's two arms are its members split by the sign of their
  projection on the module's first singular vector, when the smaller side has at least 5 tokens and the mean cosine
  between the sides is at most -0.2. Module lists are cut by value with ties by key and state k of N; flags appear as
  counts beside them. Modules are named `M<id>`; the list with the smallest overlap p per source is a column beside
  the module's numbers (`validation/modules.csv`).
- comparisons: groups of lines compared and per-line values correlated; every test with its p and q. Every surface
  reads the comparisons tables through `tahoemap/comparisons_view.py`. A comparisons row is shown as its numbers with
  their column names (contrast or r, statistic, log10 p, log10 q, the number of lines on each side); it carries no
  arrow, grade or sign word. Definitions: [comparisons.md](comparisons.md).

The status of each part at this commit:

<!-- gen:stages tables -->
Status of `tables`: converted (package tables, contract 2.0.0).
<!-- /gen:stages -->

<!-- gen:stages space -->
Status of the space stages (`embed`, `relations`, `graph`): converted (package space, contract 2.0.0).
<!-- /gen:stages -->

<!-- gen:stages comparisons -->
Status of `comparisons`: e1e107c behaviour until package comparisons lands.
<!-- /gen:stages -->

<!-- gen:stages direction-modules -->
Status of the e1e107c modules of the direction stage: `tahoemap/direction.py`, `tahoemap/direction_view.py` are in the
repository until package explorer-data lands and deletes them; until then e1e107c surfaces import them, and a run uses
the direction stage in the place of comparisons until package comparisons lands.
<!-- /gen:stages -->

## 9. What was removed and why

- The review layer (its folder, command, options, tests and documents) and the seed prose of the vault (written notes
  copied into the vault) are removed by decision D3: they held text about genes, drugs and lines that did not come
  from the counts and the design.
- The e1e107c direction stage (arrows between genes, grades, readings) is replaced by the comparisons stage, which
  writes each test with its numbers and no reading (rule A5).
- The lists compiled for this suite (drug classes, control sets, line controls, the translation-inhibitor list) are
  off by default: they are read only with `--with-suite-lists`, and every unit made from them names its source.
- Commands come from `cli.make_parser()`; the list of every command with its Windows form is in
  [quick-start.md](quick-start.md#6-windows-commands).

The status of each removal at this commit:

<!-- gen:stages review-seed -->
Status of the review layer's last files and the seed notes of the vault (decision D3): `tahoemap/review/` (3 files),
`tahoemap/vault_seed/` (116 files) are in the repository until package vault lands and deletes them; until then the
e1e107c vault imports the first and copies the notes into `vault/`.
<!-- /gen:stages -->

<!-- gen:stages comparisons -->
Status of `comparisons`: e1e107c behaviour until package comparisons lands.
<!-- /gen:stages -->

<!-- gen:stages direction-modules -->
Status of the e1e107c modules of the direction stage: `tahoemap/direction.py`, `tahoemap/direction_view.py` are in the
repository until package explorer-data lands and deletes them; until then e1e107c surfaces import them, and a run uses
the direction stage in the place of comparisons until package comparisons lands.
<!-- /gen:stages -->

<!-- gen:stages suite-lists -->
Status of the suite-list rule: in force in packages space; the e1e107c modules of packages comparisons, xref,
validate-genotype, vault, map, lookups, explorer-data read `tahoemap/data/control_sets.json` or
`tahoemap/data/drug_classes.json` with or without `--with-suite-lists` until their package lands.
<!-- /gen:stages -->
