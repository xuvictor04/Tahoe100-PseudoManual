# 50 - Packages `reference` (round 3) and `xref` (round 5): stages reference and xref

This file is the specification of two packages. `reference` converts the reference stage (downloads, source
records, the match of source records to Tahoe tokens and drugs). `xref` adds the xref stage (parts `effects` and
`crossref`; part `genotype` belongs to validate-genotype, round 6), converts `tahoemap/mechanisms.py` and labels the
two suite-list data files in place. Every rule of `plan/spec/01-contract.md` (contract 2.0.0) applies; where this
spec needed a contract change it is listed in section 13, now with the contract section that holds it (critique
revision; changes in `90-critique-changes.md`). Words in quotes from e1e107c code
appear only in the disposition entries (section 14), never in a definition.

Item map: section 14 holds one entry per routed item (174) and the new items REFERENCE-XREF-N01..N15. Section 2
is the reference stage, sections 3-5 the xref stage, section 6 the `mechanisms` module and the data files, section 7
the flag registry parts, section 8 schema parts, legacy units, deprecated names and requests, section 9 the analysis
description for the docs, section 10 tests and acceptance, section 11 dependencies, section 12 retire files and
plants, section 13 contract changes (applied), section 8.7 surface parts.

---------------------------------------------------------------------------------------------------------------------

## 0. Scope

### 0.1 Owned files (contract 7.3, including the contract changes of section 13)

**reference** (round 3)
- changed: `tahoemap/reference.py`
- new: `tahoemap/schema_parts/reference.py` (with the `sources` command), `tests/test_reference.py`,
  `tests/retire/reference.txt`, `docs/reference.md`
- new by contract change RX-C1: `tahoemap/data/flags/reference.json`, `docs/flags/reference.md`
- new by FEASIBILITY-3: `tahoemap/surface_parts/reference.py` (`SECTIONS` for dossier section X1 of 70-surfaces 2.2;
  8.7)

**xref** (round 5)
- changed: `tahoemap/mechanisms.py`, `tahoemap/data/control_sets.json`, `tahoemap/data/drug_classes.json` (labelled
  as suite lists in place; not moved; legacy readers keep their paths)
- new: `tahoemap/xref.py`, `tahoemap/xref_parts/__init__.py`, `tahoemap/xref_parts/effects.py`,
  `tahoemap/xref_parts/crossref.py`, `tahoemap/data/gene_set_lists.json`, `tahoemap/schema_parts/xref.py`,
  `tahoemap/data/flags/xref.json`, `docs/flags/xref.md`, `docs/xref.md`, `tests/test_xref.py`,
  `tests/retire/xref.txt`, `tests/synth_plants/xref.py`
- new by contract change RX-C2: `tahoemap/mechanisms_legacy.py` (deleted by `xref--final`, round 9)
- new by FEASIBILITY-3: `tahoemap/surface_parts/xref.py` (`SECTIONS` for dossier sections X2, X3, X5, X6, X7 of
  70-surfaces 2.2-2.4; 8.7)
- deleted: `tests/test_mechanisms.py` (replaced by `tests/test_xref.py`)
- not owned: `tahoemap/xref_parts/genotype.py` (validate-genotype, round 6), `tahoemap/xref_registry.py` (contract).

### 0.2 Stage modules and versions (contract 2.4)

| stage | module | VERSION | CONTRACT | position in `common.active_stages()` |
|---|---|---|---|---|
| reference | `tahoemap/reference.py` | 4 (e1e107c: 3) | "2.0.0" | right after tensor until comparisons lands (contract 2.1 rule 3), then after comparisons |
| xref | `tahoemap/xref.py` | 1 (new stage) | "2.0.0" | after reference; present once `tahoemap/xref.py` exists (round 5) |

`tahoemap/mechanisms.py` sets `CONTRACT = "2.0.0"` from round 5 (a converted helper module; it is in
`xref_registry.NON_NUMERIC_MODULES`). `tahoemap/xref_parts/effects.py` and `crossref.py` set `CONTRACT = "2.0.0"` and
`PART_VERSION = 1` (recorded per part in `xref/info.json`, 3.3).

### 0.3 What every value depends on (A1, A2)

- reference reads `atlas/effects/keys/genes.parquet`, `atlas/effects/keys/drugs.parquet`,
  `atlas/effects/keys/dds.parquet` (tokens, drugs and drug-doses by key, with their labels), `atlas/file_index.json`
  (the paths of Tahoe's drug metadata table; contract change RX-C10), the drug metadata columns of 2.2 (never
  'gpt-notes-approval'), and the source files of its cache. It writes only under `reference/` and the cache folder.
  It reads no numeric value: no file of its output depends on a count.
- xref reads numeric outputs (core, tables, space; section 3.2), `reference/`, `tahoemap/data/gene_set_lists.json`,
  and, only with `--with-suite-lists`, `tahoemap/data/control_sets.json` and `tahoemap/data/drug_classes.json`. It
  writes only under `xref/` (`test_contract.xref_writes`). No numeric stage reads anything either stage writes
  (`xref_registry.check_numeric_tree`, `test_contract.numeric_beside_xref`).
- Every unit whose value depends on label text through a rule carries that rule's `LabelRule` name in
  `Col.label_rule` (section 1.2); in variants N and K such a unit may differ (status RULE). Every unit whose value
  comes from a source record or a match to one has role `xref`.

### 0.4 Rounds and the two packages
reference lands in round 3 beside tables, before xref exists. In rounds 3 and 4 the e1e107c `mechanisms.py` is still
in place; the converted reference stage calls it only for the legacy drug files (2.6) and only inside a function.
xref lands in round 5 beside comparisons and never depends on comparisons' files except through the request of 8.6.

---------------------------------------------------------------------------------------------------------------------

## 1. Conventions shared by both packages

### 1.1 Keys, row sets and orders
- Token tables are indexed by `col` (contract 3.3.4), drug tables by `drug_rank`, drug-dose tables by `dd`. A table
  of tokens has `G` rows, of drugs `DR` rows, of drug-doses `D` rows, whatever any source holds (A4, D5).
- Row-set rule: the rows of every reference and xref table are fixed either by the design (tokens, drugs,
  drug-doses, drug-dose pairs, relations rows) or by the records of one source file (HGNC records are not a table;
  GTF gene rows, gene-set members, STRING links and proteins, Compara pairs, ChEMBL records, the drug metadata rows,
  the entries of a JSON list). A match between a source record and a Tahoe token or drug is a column (an `xref`
  unit, usually a key list `cols` with `entity = "gene"`, contract change RX-C5), never the reason a row exists.
  Exceptions are declared with `FileSpec.row_rule` (contract change RX-C4): `reference/chembl_drug_targets.parquet`,
  `xref/crossref/read_sharing_pairs.parquet`, `xref/crossref/drug_target_members.parquet`,
  `xref/effects/list_members.parquet` rows of name-pattern lists, `xref/crossref/suite_drug_classes.parquet`.
- Orders: tables of the design are ordered by their key ascending. Tables of source records are ordered by a source
  key: the position of the record in its source file (`gtf_row`, `member_index`, `protein`), or a rank of source
  text in code-point order where the source has no position (`set_id`, `class_id`). Source text is not a Tahoe label
  and no relabel variant changes it, except names of Tahoe entities copied into the cache (variants N and K relabel
  them consistently; those units carry a `label_rule`).
- Value ties inside a list are broken by the entity key and counted (`*_n_tied`), as contract 3.3.4 requires.

### 1.2 Label rules (`LabelRule` records)
Registered in the schema part of the package that defines the function (contract 6.1). A unit computed with one of
them names it in `Col.label_rule`.

| name | package | function | definition |
|---|---|---|---|
| `name_without_bracket_suffix` | reference | `reference.name_without_bracket_suffix` | the drug label with one trailing bracketed group removed: `re.sub(r"\s*\((?:[^()]|\([^()]*\))*\)\s*$", "", name).strip()` (the e1e107c `tlib.salt_base` text rule) |
| `salt_words_removed` | reference | `reference.salt_words_removed` | `name_without_bracket_suffix`, then trailing words of `SALT_WORDS` (case-folded, ",." stripped) removed while more than one word remains, Greek letters spelt out by `GREEK`, upper case (the e1e107c `mechanisms.molecule_key`) |
| `cation_first` | reference | `reference.name_variants` | a label `<A> (<B>)` with `B` in `CATIONS` read as `<B> <A>` |
| `greek_spelt` | reference | `reference.name_variants` | each character of `GREEK` replaced by its spelt name |
| `combination_parts` | reference | `reference.combination_parts` | `name_without_bracket_suffix` split at "/" into two or more parts |
| `hgnc_match_steps` | reference | `reference.match_hgnc` | token to HGNC record by the steps of 2.4.2 (Ensembl id, approved symbol, previous symbol, alias symbol) |
| `gtf_gene_name_match` | reference | `reference.match_coords` | token to GTF gene row by gene name when no Ensembl id matches (2.4.3) |
| `uniprot_gene_name_match` | reference | `reference.match_uniprot` | token to UniProt entry by `gene_primary` when no HGNC id matches (2.4.4) |
| `symbol_tokens` | reference | `reference.symbol_tokens` | a gene name to every token carrying it as Tahoe symbol, HGNC approved symbol, or a previous HGNC symbol of exactly one record that is no record's approved symbol (2.4.6) |
| `string_protein_placement` | reference | `reference.place_string_proteins` | a STRING protein to tokens through its Ensembl gene (GTF CDS rows), else its preferred name through `symbol_tokens` (2.4.9) |
| `ensembl_id_choice` | reference | `reference.match_coords` | among a token's Ensembl ids with a GTF gene row, the lowest in code-point order gives `chrom`..`biotype` (2.4.3) |
| `chembl_name_lookup` | reference | `reference.name_variants` | ChEMBL molecules looked up by the drug label and its variants by the rules above (2.4.7) |
| `symbol_match_published_list` | xref | `xref_parts.effects.match_list` | a listed symbol to every token of `symbol_tokens` (4.2.1) |
| `proteasome_name_pattern` | xref | `xref_parts.effects.match_pattern` | suite list: Tahoe symbol matching the `name_patterns.proteasome` regular expression of `control_sets.json`, minus its `exclude` list |
| `noise_rna_name_pattern` | xref | `xref_parts.effects.match_pattern` | suite list: Tahoe symbol matching `name_patterns.noise_rna` of `control_sets.json` |
| `pseudogene_name_stem` | xref | `xref_parts.crossref.pseudogene_pairs` | 5.1 rules 1 and 3 on the HGNC symbol and the HGNC name text "pseudogene" (default on) |
| `pseudogene_one_digit_stem` | xref | `xref_parts.crossref.suite_name_rule_pairs` | suite list (`suite_list:name_rules`, only with `--with-suite-lists`): 5.1 rule 2, the e1e107c one-digit stem `^(.{5,}?)([0-9])$` |
| `readthrough_name_parts` | xref | `xref_parts.crossref.suite_name_rule_pairs` | suite list (`suite_list:name_rules`, only with `--with-suite-lists`): 5.1 read-through rule on HGNC locus type and the "-" parts of the symbol |
| `read_sharing_name_rules` | xref | `xref_parts.crossref.read_sharing_pairs` | Compara pairs plus the pairs of `pseudogene_name_stem` (rules 1 and 3): the row set of `read_sharing_pairs.parquet` |
| `same_name_rule_drug_pair` | xref | `xref_parts.crossref.suite_name_rule_pairs` | suite list (`suite_list:name_rules`, only with `--with-suite-lists`): two drug-doses whose drugs have equal `name_without_bracket_suffix` (resp. `salt_words_removed`) values; the pair columns of `suite_drug_pairs.parquet` and `same_molecule` code 1 |
| `target_text_split` | xref | `mechanisms.target_text_split` | Tahoe `targets` text split at ",", ";", "|", stripped, upper-cased, without "", "NAN", "NONE", "NA", "-" |
| `drug_name_keys` | xref | `mechanisms.drug_name_keys` | the keys a surface finds a drug by: the label and `name_without_bracket_suffix`, lower case |

`SALT_WORDS` (34 words), `CATIONS` (6) and `GREEK` (7 letters) move from `mechanisms.py` to `reference.py` with
their e1e107c values (round 3); from round 5 `mechanisms.py` imports them from `reference` (the same objects).

Default-on and suite name rules (OBJECTIVITY-15; brief 3.6). Rules written for this suite are of two kinds:
- Matching rules for source records stay on by default: `name_without_bracket_suffix`, `salt_words_removed`,
  `cation_first`, `greek_spelt`, `combination_parts` and `chembl_name_lookup` only add ChEMBL candidate rows, each
  row labelled with its rule in `reference/chembl_candidates.parquet` (`route`), and the choice of 2.4.7 ranks the
  structure routes first; `pseudogene_name_stem` (rules 1 and 3) reads the HGNC symbol and the HGNC name text. Each
  of them is listed in `reference/sources.json["suite_rules"]` (2.5): one record per rule with `name`, `kind`
  ("regex" or "word_list"), `value` (the regular expression text, or the word list as a JSON list, verbatim) and
  `e1e107c_source` (`<file>:<line>` of the e1e107c text, e.g. `tlib.py:<line of salt_base>`,
  `mechanisms.py:43-49`). The README of `reference/` names them in its "## Parameters" section.
- Pair rules from name heuristics are suite lists, read only with `--with-suite-lists`, source
  `suite_list:name_rules`: `pseudogene_one_digit_stem`, `readthrough_name_parts`, `same_name_rule_drug_pair`, and
  the three flags `pair_pseudogene_or_readthrough_name_rule`, `dd_pair_same_bracket_base_cos_lt_nsig_ge`,
  `dd_pair_same_bracket_base_nsig_ratio_ge` (7.2). With the option off no unit or flag of source
  `suite_list:name_rules` exists (`test_contract.lists_off_on`, `test_xref::suite_off`).

### 1.3 Suite lists
- Suite lists (brief 3.6): the 19 sets, 2 opposite pairs and 5 line controls of `control_sets.json`, the two name
  patterns moved into it (`name_patterns.proteasome`, `name_patterns.noise_rna`, from the e1e107c
  `tlib.PROTEASOME_RE`, `PROTEASOME_EXCLUDE` and `atlas_core.NOISE_RNA_RE`, texts unchanged), and every key of
  `drug_classes.json`.
- Both files gain a top-level key `"_suite_list": {"label": "suite list", "definition": "compiled for this suite, not
  a published list; read only with --with-suite-lists, by the xref layer"}`; the e1e107c keys stay (legacy readers
  keep their paths and keys until round 9).
- A converted module reads them only through `mechanisms.suite_rules(opts)` and `xref_parts.effects.suite_sets(opts)`,
  which return `None` unless `opts.with_suite_lists` is True. Every file written from them has
  `FileSpec.when = "with_suite_lists"`; every flag computed from them has `source = "suite_list:<list>"`
  (`suite_list:control_sets`, `suite_list:name_patterns`, `suite_list:drug_classes`, `suite_list:name_rules` for the
  pair rules of 1.2).
- With the option off, no suite-list file exists under `xref/` (`test_contract.lists_off_on`).

### 1.4 Source text
Every value copied from a source (HGNC, GTF, UniProt, NCBI, GMT, STRING, Compara, ChEMBL, Tahoe drug metadata) is
written as the source gives it (verbatim string, or a number parsed from it), with role `xref`. No text is shortened
without a second column holding the whole text (`function` and `function_full`). No column holds generated prose.

### 1.5 Writes, memory maps and Windows hazards
- Tables through `common.write_table` (atomic: temp file in the same folder, then `common.replace_file`); JSON through
  `common.write_json` (atomic; NaN -> null); partitioned tables through `common.PartWriter(out, rel, key)` with its
  `_parts.json` sidecar; arrays through `common.open_array` and `common.close_memmap` before any replace or delete.
- Downloads go to `<file>.part`, the handle is closed, then `common.replace_file(part, dest)` (retries the Windows
  sharing violation as contract 3.1 defines); the sidecar `<file>.meta.json` is written with `common.write_json`
  (VALIDATE-REFERENCE-137).
- gzip and zip readers are opened in `with` blocks and closed before the file is replaced or removed.
- Paths compared or used as cache keys are `os.path.normcase(os.path.realpath(p))` (TABLES-133).
- Temporary files (`*.part`, `.bh_*.tmp`) are removed with `common.remove_file` in `finally` blocks; a temporary that
  cannot be removed (file in use) is named in the log and in `info.json["temporaries_left"]` (run_fact), never an
  error.
- No file name holds a label: per-drug or per-gene files are not written.

### 1.6 Run facts
Role `run_fact` (never compared, contract 5.3), by exact path: `reference/sources.json` keys `written`,
`cache_dir`, `sources.*.file`, `sources.*.downloaded`, `sources.*.requests`, `tahoe_annotation.files`; every
`info.json` key `minutes`, `peak_rss_mb`, `temporaries_left`, `library.*`; `xref/info.json` keys
`parts.*.finished`; `xref/effects/tahoe_pseudobulk_de/manifest.json` key `files.*.source_path`.

---------------------------------------------------------------------------------------------------------------------

## 2. Stage reference (`tahoemap/reference.py`, VERSION 4; package `reference`, round 3)

### 2.1 Interface and options
```python
CONTRACT = "2.0.0"
VERSION = 4
INPUTS: dict[str, str]            # key -> OUT-relative path (2.2)
def run_stage(out: str, opts: argparse.Namespace) -> dict
def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need
def sources_main(argv: list[str] | None = None) -> int     # the `sources` command (2.8)
```
- Options read: `offline` (recorded), `refresh_reference`, `reference_cache` (cache folder; default
  `<out>/reference/downloads/`), `memory_gb` (block sizes of 2.4.9 and 2.4.10 through `common.chunk_size`). No option
  changes a value of the stage except through the source files it makes available (contract 2.5: a stage with a
  failed source and network is out of date, as at e1e107c).
- `run(out, offline=False, cache_dir=None, refresh=False, sources=None, min_string_score=400, tries=4, timeout=120)`
  keeps its e1e107c signature for legacy callers and calls `run_stage` with an `argparse.Namespace` built from it;
  `min_string_score` is used only by the legacy unit `reference/string_pairs.parquet` (2.6).
- The stage reads no numeric value: no unit of its output depends on a count, a statistic or a flag of another stage.

### 2.2 Inputs (`reference.INPUTS`)
| key | path | read |
|---|---|---|
| genes | `atlas/effects/keys/genes.parquet` | columns `col`, `token_id`, `symbol`, `ensembl_id`, `reads_total` (G rows) |
| drugs | `atlas/effects/keys/drugs.parquet` | `drug_rank`, `drug`, `is_vehicle` (DR rows) |
| dds | `atlas/effects/keys/dds.parquet` | `dd`, `drug_rank` (the drug of each drug-dose; the legacy drug files of 2.6) |
| file_index | `atlas/file_index.json` | keys `drug` (paths of Tahoe's drug metadata files) and `pseudobulk` (listed in `sources.json` only); contract change RX-C10 |
| cache | `<reference_cache>/` | the files of `SOURCES`, `COMPARA`, `CHEMBL_FILE` and their `.meta.json` sidecars |

A missing `atlas/effects/keys/*.parquet` stops the stage naming the file and stage effects. A missing drug metadata
file is not an error: the metadata columns are empty and `sources.json["tahoe_annotation"]["status"]` is `absent`
(the e1e107c fallback to `drugdose.csv` is deleted; TESTS-117 replacement `test_reference::tahoe_drugs_from_keys`).

Drug metadata columns read (`reference.DRUG_META_COLUMNS`): `drug`, `targets`, `moa-broad`, `moa-fine`,
`human-approved`, `clinical-trials`, `canonical_smiles`, `pubchem_cid` (`pd.read_parquet(path, columns=[...])` with
the subset present in the file; absent ones listed in `sources.json["tahoe_annotation"]["columns_absent"]`).
`reference.DRUG_META_NOT_READ = {"gpt-notes-approval": "AI-written text in the source; contract 2.3"}` is written to
`sources.json["tahoe_annotation"]["columns_not_read"]`; it is the only place the column name appears in code
(`test_reference::no_gpt_column` greps every output of the stage for the name and finds it only in `sources.json`
under that key).

### 2.3 Parameters (module constants, registered as `Param` in `schema_parts/reference.py`)
| name | value | definition |
|---|---|---|
| `SOURCES`, `COMPARA`, `CHEMBL_API`, `PUBCHEM_INCHIKEY`, `UA` | e1e107c values | source URLs and files (HGNC complete set, Ensembl GTF release 112, UniProt reviewed human, NCBI gene_summary, Reactome GMT, MSigDB hallmark 2024.1, STRING 12.0 links and info, Compara 112 human homologies, ChEMBL web services, PubChem InChIKey) |
| `UNIPROT_FIELDS`, `UNIPROT_QUERY`, `COMPARA_KEEP`, `CHEMBL_BATCH`, `CHEMBL_NAME_BATCH`, `CHEMBL_MOL_ONLY` | e1e107c | request fields and batch sizes |
| `PRIMARY_CHROMS` | 1-22, X, Y, MT | chromosome names counted as primary (a column, not a filter) |
| `FUNCTION_MAX` | 1200 | characters of the shortened UniProt function text in `function` (the whole text is `function_full`) |
| `SET_MIN`, `SET_MAX` | 3, 1000 | legacy unit `gene_sets.parquet` only: sets with this many tokens present |
| `STRING_LEGACY_MIN` | 400 | legacy unit `string_pairs.parquet` only: STRING combined_score (0-1000) kept there |
| `STRING_BLOCK_ROWS` | 2,000,000 | STRING link lines per read block |
| `COMPARA_BLOCK_ROWS` | 200,000 | Compara rows per block written to the gzip cache while streaming |
| `HASH_BLOCK` | 1,048,576 | bytes per sha256 update while streaming a download |
| `PROGRESS_STEP` | 10 MiB | e1e107c: compressed bytes between progress lines of the Compara stream |
| `SOURCE_STATUSES` | ("downloaded", "cached", "failed", "offline", "absent") | the one-word statuses of `sources.json` (cli's `RETRY_SOURCES` = failed, offline) |
| `HGNC_RECORDS_PLAN`, `STRING_LINKS_PLAN`, `COMPARA_PAIRS_PLAN`, `DOWNLOAD_BYTES_PLAN` | 45,000; 6,860,000; 1,500,000; per source (2.7) | sizes used by `need` when the cache holds no file yet |

`SALT_WORDS`, `CATIONS`, `GREEK` move here from `mechanisms.py` (values unchanged); `NAME_RULES` becomes
`("name", "name_without_bracket_suffix", "cation_first", "salt_words_removed")` with codes 0-3 (`greek_spelt` is
applied to each, code + 4).

### 2.4 Algorithm

#### 2.4.1 Downloads (`fetch`, unchanged interface; VALIDATE-REFERENCE-137, -141, -147)
- Each source is streamed to `<cache>/<file>.part`; sha256 is updated per `HASH_BLOCK`; the handle is closed, then
  `common.replace_file(part, dest)`; the sidecar `<file>.meta.json` (`url`, `downloaded`, `last_modified`, `bytes`,
  `sha256`, `release`) is written with `common.write_json`. A cached file is used when its sidecar exists, its size
  equals `bytes` and (with `--refresh-reference` off) the source is not probed newer; the sha256 is recomputed only
  when the sidecar lacks it (the first run after e1e107c).
- `release`: HGNC none stated (null; `last_modified` kept); Ensembl GTF and Compara "112" (from the URL); UniProt
  the `X-UniProt-Release` response header; NCBI none (null); Reactome the `Last-Modified` header date; hallmark
  "2024.1"; STRING "12.0"; ChEMBL `chembl_db_version` of the status endpoint (e1e107c `_release`).
- Status per source: one word of `SOURCE_STATUSES`; the reason goes to `error` (string). ChEMBL without PubChem is
  `failed` with `error = "PubChem not reached"` (fetched again on the next run with network; e1e107c PC-5).
- A failed source is recorded (`status`, `error`) and the stage continues (VALIDATE-REFERENCE-145); every table
  built from it is written empty with its schema (VALIDATE-REFERENCE-136: no `os.remove` of an earlier file).
- The GTF parsed cache `<cache>/gtf_genes.parquet` and `<cache>/gtf_proteins.parquet` are reused only when their
  sidecar records the GTF's `bytes` and `sha256` equal to the GTF sidecar's (VALIDATE-REFERENCE-147).

#### 2.4.2 Tokens and HGNC records (rule `hgnc_match_steps`; VALIDATE-REFERENCE-114..118)
- Tokens: every row of `keys/genes.parquet` (G rows; zero-read tokens included). `ensembl_ids` = the token's
  `ensembl_id` values (all distinct values, code-point order, ";"-joined, as the key table holds them).
- HGNC: every record is read (`hgnc_records_read`); records with `status` other than "Approved" (a missing status
  counts as "Approved", e1e107c) are not matched; `hgnc_records_approved` and `hgnc_records_not_approved` go to
  `sources.json`.
- Steps, in order; a token takes the records of the first step that yields any: 0 one of its Ensembl ids equals the
  record's `ensembl_gene_id`; 1 one of its symbols (upper case) equals the approved symbol; 2 a symbol equals a
  previous symbol of exactly one approved record; 3 a symbol equals an alias symbol of exactly one approved record.
  Every record of that step is kept: `hgnc_ids` (";"-joined, numeric order of the HGNC id), `n_hgnc_records`; the
  record whose fields fill the row (`hgnc_id`) is the one with the smallest HGNC id number. A record may be taken by
  several tokens: `hgnc_record_n_tokens` counts them (no one-to-one tie-break by row order).

#### 2.4.3 Coordinates (rules `gtf_gene_name_match`, `ensembl_id_choice`; VALIDATE-REFERENCE-119, -120)
- `reference/gtf_genes.parquet` holds every GTF `gene` row (position `gtf_row`), with `primary_chrom`.
- Candidates per token, by the first step that yields rows: 0 `gene_id` in `ensembl_ids`; 1 `gene_id` equal to the
  HGNC record's `ensembl_gene_id`; 2 `gene_name` equal to a token symbol; 3 `gene_name` equal to `hgnc_symbol`.
  `coords_matched_by` = the step (-1 none); `coords_n_candidates` = rows of that step; the row giving `chrom`, `start`,
  `end`, `strand`, `biotype`, `gtf_gene_id` = the lowest `gene_id` in code-point order, then the lowest `gtf_row`;
  `gtf_rows_for_gene_id` = GTF gene rows with that `gene_id`.

#### 2.4.4 UniProt (rule `uniprot_gene_name_match`; VALIDATE-REFERENCE-121..124)
Candidates by the first step that yields entries: 0 `xref_hgnc` contains the token's `hgnc_id`; 1 accession in the
record's `uniprot_ids` (`hgnc_uniprot`); 2 `gene_primary` equal to a token symbol and unique among entries.
`uniprot` = the lowest accession (code point) of that step; `uniprot_all` = every accession of every step (";",
code point); `uniprot_matched_by` = the step. `protein_name` = the text before the first " (" or " [" at bracket depth
0 (e1e107c `_recommended_name`); `protein_names_full` = the field as given. `function` = `cc_function` with ECO tags
and reference brackets removed, cut at FUNCTION_MAX (e1e107c `clean_function`); `function_full` = the field as given;
`function_chars` = `len(function_full)`.

#### 2.4.5 NCBI (VALIDATE-REFERENCE-125)
`entrez_ids` = the HGNC record's `entrez_id` and every `xref_geneid` of the chosen UniProt entry (";" split, stripped,
numeric order, distinct); `n_entrez_ids`; `entrez_id` = the HGNC value when present, else the smallest;
`ncbi_summary` = the gene_summary text of `entrez_id` as given (REVIEW-DATA-DOCS-60: never cut).

#### 2.4.6 Symbols to tokens (rule `symbol_tokens`; VALIDATE-REFERENCE-07, -126)
`symbol_tokens(name)` returns every token whose Tahoe symbol list holds `name.upper()` (code 0), every token whose
`hgnc_symbol` equals it (code 1), and, when the name is the previous symbol of exactly one approved record and no
record's approved symbol, every token matched to that record (code 2). All matches are returned with the smallest code
per token; nothing is resolved by order. `n_tokens_same_symbol` (genes.parquet) = tokens sharing the token's first
Tahoe symbol.

#### 2.4.7 Drugs, Tahoe metadata and ChEMBL (rules `name_without_bracket_suffix`, `salt_words_removed`, `cation_first`, `greek_spelt`, `combination_parts`, `chembl_name_lookup`; TABLES-119, -120, VALIDATE-REFERENCE-112, -113, -138..140)
- Rows: one per drug of the design (`drug_rank` order, DR rows; vehicle included).
- Metadata: every row of the metadata files whose `drug` equals a design drug label. Distinct tuples of the eight
  columns per drug go to `reference/drug_metadata_variants.parquet`; `reference/drugs.parquet` holds each column's
  distinct values joined with " || " in code-point order (one value when all rows agree) and `n_metadata_rows`.
- ChEMBL: `fetch_chembl(drugs, cache_dir, offline, refresh, tries, timeout)` as at e1e107c (the cached snapshot
  `chembl_drugs.json` is used when it covers every (drug, pubchem_cid); VALIDATE-REFERENCE-139). Routes: structure
  (PubChem CID -> InChIKey -> molecules by the full key, then by its first 14 characters) and names (`name_variants`:
  rules 0-3 and their Greek-spelt forms; for `combination_parts` each part separately), fields `pref_name` (0) and
  synonyms (1). Every hit is a row of `reference/chembl_candidates.parquet` (route, name rule, field, text, molecule,
  parent).
- Choice (label-free, no drop): the chosen parent is the first candidate by (route rank: full InChIKey 0, first-14
  InChIKey 1, name rule 2 + code, field, numeric part of the parent ChEMBL id); `chembl_choice_rule` = that rank. Every
  distinct parent is counted (`n_chembl_parents`). Several parents and structure-versus-name disagreement are flags
  (section 7.1), never a reason to leave the drug without a parent.
- Targets: every record of the ChEMBL `mechanism` resource for every candidate parent is a row of
  `reference/chembl_drug_targets.parquet` with the record's text fields as given (`moa_text` holds ChEMBL's
  `mechanism_of_action`), the target's organism, `human` (organism == "Homo sapiens"), component accessions, the
  HGNC approved symbols of those accessions (HGNC `uniprot_ids` -> symbol, every symbol of a shared accession kept),
  the tokens of those symbols (`symbol_tokens`), every reference (`refs`, "type:id" joined with "|") and `n_refs`.
- The drug name rules are module functions of `reference.py` (1.2); `tlib.salt_base` is not called (core deprecates
  it until explorer-app); `mechanisms` is not imported at module level (2.6).

#### 2.4.8 Gene sets (VALIDATE-REFERENCE-127..129)
Sources in this order: hallmark GMT, Reactome GMT (zip member), HGNC groups (records' `gene_group_id` / `gene_group`,
"|" split; a record whose two lists differ in length is skipped and counted, ids listed in `sources.json`).
`set_id` = rank of (source order, set name in code-point order). Every set is written with `n_listed`, `n_present`
(distinct tokens matched), `n_unplaced`; every listed member is a row (`member_index` = position in the source line,
HGNC groups: record order) with `cols` from `symbol_tokens` (HGNC groups: the tokens matched to the record by 2.4.2).
No size filter (SET_MIN/SET_MAX only in the legacy unit).

#### 2.4.9 STRING (rule `string_protein_placement`; VALIDATE-REFERENCE-130..133)
- Proteins: every row of the info file (`protein` = position); `ensembl_gene_id` from the GTF `protein_id` -> `gene_id`
  map (CDS rows); `cols` = tokens with that gene id in `ensembl_ids` or `hgnc_ensembl` (`placed_by` 0), else
  `symbol_tokens(preferred_name)` (`placed_by` 1), else empty (`placed_by` -1).
- Links: read in blocks of `STRING_BLOCK_ROWS` lines; each line -> (min, max) protein index and `combined_score`;
  after the last block the pairs are sorted (`np.lexsort`) and grouped: `combined_score` = the maximum over the
  directed lines, `n_directed_rows` (1 or 2). Every link is written, whether or not its proteins are placed.

#### 2.4.10 Compara (VALIDATE-REFERENCE-134, -135)
The stream keeps the human paralogue rows (e1e107c `_compara_rows`) and appends them to `<cache>/<COMPARA file>.part`
(gzip, one open handle) every `COMPARA_BLOCK_ROWS` rows; the handle is closed and replaced at the end. Pairs: (gene_a,
gene_b) with gene_a < gene_b in code-point order; `identity_ab` = `identity` of the row whose `gene_stable_id` is gene_a
(NaN if none), `identity_ba` likewise; `homology_types` = distinct types, code-point order, "|"-joined; `n_rows`;
`cols_a`, `cols_b` = tokens with that gene id (`ensembl_ids` or `hgnc_ensembl`).

#### 2.4.11 Flag pass (A3; `tahoemap.reference.flag_genes`, `tahoemap.reference.flag_drugs`)
After every table of 2.5 is written: the flags of section 7.1 from the columns named in their `inputs`; then the
`flag_ids` columns of `reference/genes.parquet` and `reference/drugs.parquet` are filled with `flags.ids_column` and
those two files are rewritten (the flag-role column is the only difference). The legacy units of 2.6 are written last.

### 2.5 Outputs (FileSpecs in `tahoemap/schema_parts/reference.py`, stage reference, package reference)
Role abbreviations as in 10-core.md (K key, KR key_ref, Lb label, Ds design, St statistic, X xref, F flag, RF
run_fact). Every X column with `entity` lists token keys (`list<int32>`, entity gene, sorted ascending, mapped in
variants by RX-C5). `rule:` names the `label_rule` of the unit.

**`reference/genes.parquet`** (rows G; keys `col`; order `col` asc): col int32 K; token_id int64 Lb; symbol string
Lb (key_list ";", multiset); ensembl_ids string Lb (";", multiset); n_ensembl_ids int16 St; hgnc_id string X (rule
hgnc_match_steps); hgnc_ids string X (rule hgnc_match_steps); n_hgnc_records int16 X; hgnc_matched_by int8 X (0-3 of
2.4.2, -1 none; rule hgnc_match_steps); hgnc_record_n_tokens int16 X; hgnc_symbol, hgnc_name, locus_group,
locus_type, location, aliases, prev_symbols, gene_groups, gene_group_ids, hgnc_ensembl, hgnc_uniprot, hgnc_entrez
string X (the record's fields as given); gtf_gene_id string X; chrom string X; start int64 X; end int64 X; strand
int8 X (+1, -1, 0 none); biotype string X; primary_chrom bool X; coords_matched_by int8 X (rule
gtf_gene_name_match); coords_n_candidates int16 X; gtf_rows_for_gene_id int16 X (rule ensembl_id_choice); uniprot
string X; uniprot_all string X (";"); uniprot_matched_by int8 X (rule uniprot_gene_name_match); protein_name string
X; protein_names_full string X; function string X; function_full string X; function_chars int32 X; entrez_id
string X; entrez_ids string X (";"); n_entrez_ids int16 X; ncbi_summary string X; n_tokens_same_symbol int16 X;
flag_ids string F.

**`reference/token_ensembl_ids.parquet`** (rows = sum of n_ensembl_ids; keys (`col`, `position`); order col, position):
col int32 KR (gene); position int16 K (code-point order inside the token); ensembl_id string Lb; n_gtf_gene_rows int16
X; n_hgnc_records int16 X; n_tokens_with_id int16 X (tokens of the run carrying the same id).

**`reference/gtf_genes.parquet`** (rows = GTF gene rows; keys `gtf_row`; order gtf_row): gtf_row int32 X; gene_id,
gene_name, gene_biotype, chrom string X; start, end int64 X; strand int8 X; primary_chrom bool X;
n_rows_same_gene_id int16 X; cols list<int32> X (entity gene; tokens with the gene id); cols_by_name list<int32> X
(entity gene; rule symbol_tokens).

**`reference/gene_set_index.parquet`** (rows = sets; keys `set_id`; order set_id): set_id int32 X; source string X
("hallmark", "reactome", "hgnc_group"); set_name string X; set_source_id string X (Reactome stable id, HGNC group id,
"" for hallmark); n_listed int32 X; n_present int32 X (rule symbol_tokens); n_unplaced int32 X.

**`reference/gene_set_members.parquet`** (rows = listed members; keys (`set_id`, `member_index`); order set_id,
member_index): set_id int32 X; member_index int32 X; listed_symbol string X; cols list<int32> X (entity gene; rule
symbol_tokens); cols_matched_by list<int32> X (parallel to cols; contract DTYPES has no list<int8>, COMPLETENESS-7); placed bool X.

**`reference/hgnc_symbols.parquet`** (rows = symbols of approved HGNC records; keys (`hgnc_id`, `kind`,
`position`); order hgnc_id numeric, kind, position): hgnc_id string X; kind int8 X (0 approved, 1 previous, 2 alias);
position int16 X (order in the record's field); symbol string X; n_records_same_kind int16 X (approved records listing
the same symbol with the same kind); approved_elsewhere bool X (the symbol is another record's approved symbol); cols
list<int32> X (entity gene; tokens matched to the record by 2.4.2; rule hgnc_match_steps). Used by `symbol_tokens`
and by xref (4.2.1).

**`reference/string_proteins.parquet`** (keys `protein`; order protein): protein int32 X; string_protein_id string X;
preferred_name string X; ensembl_gene_id string X; cols list<int32> X (entity gene; rule string_protein_placement);
placed_by int8 X.

**`reference/string_links.parquet`** (keys (`protein_a`, `protein_b`); order protein_a, protein_b): protein_a,
protein_b int32 X (protein_a < protein_b); combined_score int16 X (STRING combined_score, 0-1000; VALIDATE-REFERENCE-144);
n_directed_rows int8 X.

**`reference/compara_pairs.parquet`** (keys (`gene_a`, `gene_b`); order gene_a, gene_b): gene_a, gene_b string X;
identity_ab, identity_ba float32 X (percent); homology_types string X; n_rows int16 X; cols_a, cols_b list<int32> X
(entity gene).

**`reference/drugs.parquet`** (rows DR; keys `drug_rank`; order drug_rank): drug_rank int32 K; drug string Lb;
is_vehicle bool Ds; `targets`, `moa-broad`, `moa-fine`, `human-approved`, `clinical-trials`, `canonical_smiles`,
`pubchem_cid` string X (verbatim; " || " between differing rows); n_metadata_rows int16 X; name_without_bracket_suffix
string X (rule name_without_bracket_suffix); salt_words_removed string X (rule salt_words_removed); cation_first string
X, nullable (rule cation_first); combination_parts string X ("/"-parts, ";"-joined; rule combination_parts);
chembl_parent string X; chembl_choice_rule int8 X (rule chembl_name_lookup); n_chembl_candidates int16 X;
n_chembl_parents int16 X; chembl_pref_name, chembl_molecule_type string X; chembl_max_phase float32 X; inchikey string
X; flag_ids string F.

**`reference/drug_metadata_variants.parquet`** (keys (`drug_rank`, `variant`); order drug_rank, variant; drugs of
the files not in the design follow with drug_rank -1, ordered by the tuple): drug_rank int32 KR; variant int16 X (rank
of the tuple, code point); drug string Lb; the seven metadata columns string X; n_rows int16 X.

**`reference/chembl_candidates.parquet`** (keys (`drug_rank`, `candidate`); order drug_rank, candidate = rank by the
choice order of 2.4.7): drug_rank int32 KR; candidate int16 X; route int8 X (0 structure, 1 name); name_rule int8 X
(-1 structure, codes of 2.3; rule chembl_name_lookup); field int8 X; text string X (the looked-up string or
InChIKey; rule chembl_name_lookup); molecule_chembl_id, parent_chembl_id string X; chosen bool X.

**`reference/chembl_molecules.parquet`** (keys `chembl_id`; order by numeric id): chembl_id string X; pref_name,
molecule_type string X; max_phase float32 X; parent_chembl_id string X; inchikey string X; synonyms string X ("|");
atc_codes string X ("|").

**`reference/chembl_drug_targets.parquet`** (row_rule: rows are ChEMBL records of the candidate parents; keys
(`drug_rank`, `record`); order drug_rank, record = rank by (parent order of 2.4.7, ChEMBL `mec_id`)): drug_rank int32
KR; record int16 X; parent_chembl_id string X; parent_chosen bool X; mec_id int64 X; moa_text string X; action_type
string X; target_chembl_id, target_pref_name, target_type, target_organism string X; human bool X; accessions string X
(";"); target_symbols string X (";"); target_cols list<int32> X (entity gene; rule symbol_tokens); direct_interaction,
binding_site string X; refs string X ("|"); n_refs int16 X.

**`reference/sources.json`** (json): `written` RF; `cache_dir` RF; `sources.<key>` for each source with `url` X,
`file` RF, `status` X, `error` X, `downloaded` RF, `requests` RF, `bytes` X, `sha256` X, `release` X,
`last_modified` X, `n_rows` X, `rows_skipped` X, `skipped_ids` X (list); `hgnc.records_read`, `.approved`,
`.not_approved`, `.group_records_skipped`, `.group_records_skipped_ids` X; `matched.<table>.<code>` X (rows per
matched_by code: hgnc, coords, uniprot, sets, string, compara); `tahoe_annotation` with `files` RF, `status` X,
`columns_read` X, `columns_absent` X, `columns_not_read` X; `chembl.release` X; `suite_rules` X (list of records
`name`, `kind`, `value`, `e1e107c_source` for the default-on matching rules of 1.2; OBJECTIVITY-15); `summary` X
(counts per table). The
e1e107c keys `sources`, `tahoe_annotation`, `summary` keep their names (cli `reference_missing` reads
`sources.<key>.status`).

**`reference/info.json`**: `parameters` (Param records), `flag_thresholds`, `rows` (per file), `minutes` RF,
`peak_rss_mb` RF, `temporaries_left` RF. **`reference/README.md`** = `schema.readme("reference")` (text_rule exact).
Flag files under `reference/flags/` are generated from the registry part (section 7.1).

Downloads under the cache folder: one FileSpec `reference/downloads/*` (kind per contract change RX-C9, every unit
RF, `required=False`); a cache folder outside OUT has no FileSpec.

### 2.6 Legacy units (contract 7.2; `legacy: <readers>` in the definition; deleted by `reference--final`, round 9)
| file | content (e1e107c columns, from the tables of 2.5) | readers |
|---|---|---|
| `reference/annotations.parquet` | `ANN_COLUMNS` (23) from genes.parquet: G rows by col; `matched_by` the e1e107c step words; `function` the shortened text | validate, vault, html_map, query, explorer, relations (round 3), direction |
| `reference/gene_sets.parquet` | `SET_COLUMNS`, sets with SET_MIN <= n_present <= SET_MAX, one row per (set, token) | validate, query, relations (round 3) |
| `reference/string_pairs.parquet` | col_a < col_b, score = max combined_score >= STRING_LEGACY_MIN over placed links | validate, relations (round 3), html_map |
| `reference/gene_coords.parquet` | `COORD_COLUMNS`, GTF gene rows on PRIMARY_CHROMS | direction, validate |
| `reference/paralogues.parquet` | `PARALOGUE_COLUMNS`, token pairs of compara_pairs (empty table with schema when Compara failed) | relations (round 3), validate |
| `reference/drug_annotations.parquet`, `drug_mechanisms.parquet`, `drug_classes.parquet` | `mechanisms.assign_classes(drugs, snapshot, rules=EMPTY_RULES, hgnc=h)` (the e1e107c function; from round 5 `mechanisms_legacy.assign_classes`), then the columns `annotation_status`, `annotation_alert`, `annotation_note`, `direction` set to "" | query, validate, vault, html_map, direction, explorer |

`reference.EMPTY_RULES` = `{"classes": {}, "action_direction": {"up": [], "down": []}, "mechanism_rules": [],
"atc_rules": [], "molecule_classes": {}, "not_members": {}, "tahoe_moa_classes": {}, "linked_targets": []}` (a
non-empty dict, so `rules or load_rules()` does not load `drug_classes.json`): the legacy drug files hold no suite
class and no generated text; their role is xref; the import `from . import mechanisms as MECH` sits inside
`_write_legacy_drug_files` (TABLES-134; no import cycle at module level). `reference.LEGACY_WRITERS =
("_write_legacy_drug_files",)` (contract 3.7, FEASIBILITY-8): `test_contract.deprecated_unused` accepts the use of
the deprecated `mechanisms.assign_classes` inside that function from round 5 on (the name is then served from
`mechanisms_legacy`); no request to reference is needed. `reference--final` deletes the function and
`LEGACY_WRITERS`.

### 2.7 Memory, disk and `reference.need` (VALIDATE-REFERENCE-142)
Holds (bytes; `mem_gb = 0.08 + sum / 1e9`, the largest phase):
- `genes_frame` = G x 1,500 (the genes table with its texts; 94 MB at REAL_DIMS), held to the end;
- `hgnc` = n_hgnc x 1,100 (HGNC_RECORDS_PLAN 45,000: 50 MB), held to the end of 2.4.8;
- `string` (phase 2.4.9) = n_links x 26 (int32 a, int32 b, int16 score, int64 sort key, int64 lexsort index):
  STRING_LINKS_PLAN 6,860,000 -> 178 MB; n_links from the cached link file's sidecar `n_rows` when present;
- `read_block` = `common.chunk_size`-bounded read buffer, at most 64 MB.
At REAL_DIMS: 0.08 + 0.094 + 0.050 + 0.178 + 0.064 = 0.47 GB.
Disk (`disk_bytes`, OUT-relative): genes.parquet G x 900 (56 MB), annotations.parquet G x 850 (53 MB),
string_links n_links x 10 (69 MB), compara_pairs n_pairs x 16 (24 MB), gene_set_members 0.004 GB, gtf_genes 0.004
GB, string_pairs, gene_coords, paralogues, gene_sets 0.03 GB, drug tables < 0.002 GB: 0.24 GB. Downloads (paths under
the cache; contract change RX-C8) are counted only for files not yet cached, at their sidecar size or
`DOWNLOAD_BYTES_PLAN` (hgnc 16 MB, GTF 55 MB, UniProt 15 MB, NCBI 35 MB, Reactome 1 MB, hallmark 0.1 MB, STRING
links 80 MB, STRING info 2 MB, Compara cache 40 MB, ChEMBL 2 MB: 0.25 GB). `tmp_bytes`: `tmp:<cache>/<largest
file>.part` = 0.08 GB. `notes`: "downloads counted only when not cached; STRING and Compara sizes from the cache when
present".

### 2.8 The `sources` command (CORE-143)
`Command("sources", "tahoemap.reference", "sources_main", help="list the Tahoe source files: read, not read,
optional", writes=False)`. `reference.SOURCE_TABLES` is built from `stream.META` (the four metadata files, read),
`EXPRESSION_INCLUDE = "data/*.parquet"` (read) and `TAHOE_DE_INCLUDE` (the pseudobulk DE table, optional: read only
with `--with-tahoe-de`); each entry: include pattern, status, bytes (from the data folder when present).
`python -m tahoemap sources --list` prints one include pattern per line (read and optional entries), nothing else;
without `--list` it prints a table with status and bytes and the total from `common.disk_need`. The launcher `tahoe`
(contract) reads the list for its `hf download --include` arguments and its disk message (request `reference--3`).

### 2.9 Windows hazards (designed in)
- `.part` then `common.replace_file` (retrying sharing violations); gzip and zip handles closed before replace; the
  Compara cache handle closed before its replace; sidecars with `common.write_json`.
- Cache keys and the cache-folder comparison use `os.path.normcase(os.path.realpath(p))`.
- No file name holds a drug or gene label; ChEMBL snapshots keyed inside JSON.
- The `sources` listing prints forward-slash include patterns on every platform.

---------------------------------------------------------------------------------------------------------------------

## 3. Stage xref (`tahoemap/xref.py`, VERSION 1; package `xref`, round 5)

### 3.1 Interface
```python
CONTRACT = "2.0.0"
VERSION = 1
def run_stage(out: str, opts: argparse.Namespace) -> dict
def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need
def parts_requested(opts) -> list[str]     # opts.xref_parts split at ","; "none" -> []; unknown name -> ValueError
```
Each part module (`tahoemap/xref_parts/<name>.py`) defines `CONTRACT = "2.0.0"`, `PART_VERSION: int`,
`run_part(out, opts) -> dict` and `need_part(dims, opts) -> common.Need`. `run_stage` runs the requested parts that
are registered (`xref_registry.parts()`) in their `order`; a requested part whose module does not exist yet
(`genotype` before round 6) is recorded in `xref/info.json["parts_skipped"]` with the reason "module not present"
and is not an error. Between parts every array is released (`del`, `common.close_memmap`).

`xref/info.json` holds `parts.<name>` = the dict `run_part` returned (`part_version`, `contract`, `options` in force,
`rows` per file, `inputs_used` with the read status of each input (SPACE-28, -67: `ok`, `absent`, `error` with the
exception text), `parameters`, `flag_thresholds`, `finished` RF, `minutes` RF). The blocks of parts not run now are
kept from the existing file (contract 2.2 lesson); `xref/README.md` = `schema.readme("xref")` with one section per
part. A part removes, before it writes, only the files of its own FileSpecs (its folder), never another part's.

`need` = the parts requested: `mem_holds` of the part with the largest sum (parts run one after the other),
`disk_bytes` and `disk_bound` summed, `tmp_bytes` the largest.

### 3.2 Inputs (per part; every read of `reference/` or `xref/` through `xref_registry.read(out, rel, consumer)`)
| part | reads |
|---|---|
| effects | `atlas/effects/keys/{genes,dds,drugs}.parquet`, `atlas/effects/wells.parquet` (`w`, `dd`, `is_vehicle`), `atlas/effects/DD_lfc.npy`, `DD_lfc_W0.npy`, `W2.npy`, `atlas/effects/drugdoses.parquet` (`dd`), `atlas_core.token_set_effects` (core 3.12), `tables/flags/nb_touching_higher_doses_below.npy`, `nb_touching_no_higher_dose_lower_below.npy`, `nb_touching_partner_doses_below.npy` (flag function only), `graph/module_pooled_z.npy`, `graph/modules.parquet` (`module`), `reference/genes.parquet`, `reference/hgnc_symbols.parquet`, `data:gene_set_lists.json`; with `--with-suite-lists` `data:control_sets.json`; with `--with-tahoe-de` `atlas/file_index.json` (`pseudobulk`) and the files it lists |
| crossref | `atlas/effects/keys/*.parquet`, `atlas/effects/genes.parquet` (`col`, `pooled_cpm`), `atlas/effects/drugdoses.parquet` (`dd`, `n_sig_genes`, `conc`, `unit`), `atlas/effects/DD_z.npy`, `DD_lfc.npy`, `DD_call.npy`, `relations/gene_relations.parquet` (`col_a`, `col_b`; `common.read_rows`), `embed/drug_similarity.parquet` (`dd`, `other_dd`, `cos_pooled`), every `reference/*.parquet` of 2.5; with `--with-suite-lists` `data:drug_classes.json`, `data:control_sets.json` |

The xref stage reads no `.csv` view of core and no legacy unit (the e1e107c `genes.csv` / `tables/genes.parquet`
fallback for `pooled_cpm` is deleted, SPACE-62: the length of `pooled_cpm` is asserted equal to G and the source path
is recorded in `inputs_used`).

### 3.3 Parameters (module constants of the part modules, registered as `Param` in `schema_parts/xref.py`)
| name | module | value | definition |
|---|---|---|---|
| `CC_LISTS` | effects | ("S_PHASE", "G2M_PHASE") | names of the two lists of `gene_set_lists.json` whose modules enter the cell-cycle fit |
| `CC_HUBER` | effects | 2.5 | Huber cut in robust SDs of the OLS residuals (weights min(1, CC_HUBER sc / abs(R))) |
| `CC_RIDGE` | effects | 1e-9 | added to the diagonal of X'WX before solving |
| `CC_MIN_N` | effects | 3 | drug-doses with a value needed for a fit (the 3 x 3 system) |
| `CC_COND_MAX` | effects | 1e12 | largest condition number of X'WX (without ridge) for which slopes are written |
| `CC_GENE_BLOCK` | effects | 2048 | tokens per fit block (fixed arithmetic unit) |
| `TSE_PLAN_GB` | effects | 0.30 | memory of `token_set_effects` used by `need_part` until core answers request `xref--1` |
| `PAIR_SOURCES` | crossref | (("relations", "relations/gene_relations.parquet", "col_a", "col_b"),) | pair tables whose rows give the gene pairs of 5.3 |
| `PAIR_BLOCK` | crossref | 1,000,000 | gene pairs per computation and write block |
| `DT_MEMBER_TYPES` | crossref | ("SINGLE PROTEIN", "PROTEIN FAMILY", "CHIMERIC PROTEIN") | ChEMBL target types whose genes form drug-target classes (e1e107c `CHEMBL_MEMBER_TYPES`) |
| `DT_GENE_BLOCK` | crossref | 2048 | tokens per block of the drug-target test |
| `DT_TESTS_PLAN` | crossref | 1000 | tests assumed by `need_part` when reference/ is absent |
`graph.COV_PERM` and `graph.COV_NULL_Q` are read as attributes of the graph module (`from . import graph as GR`),
never rebound in an xref module (`one_definition`). Flag thresholds are registry values (section 7.2) only.

---------------------------------------------------------------------------------------------------------------------

## 4. Part effects (`tahoemap/xref_parts/effects.py`, PART_VERSION 1, order 1)

### 4.1 Lists
`tahoemap/data/gene_set_lists.json` (new; published lists only):
```json
{"_about": {"label": "published list",
            "definition": "gene lists copied from publications; read only by the xref layer; each list keeps the symbols as published and records later HGNC symbols as additions"},
 "lists": [
  {"name": "S_PHASE", "source": "Tirosh I et al. 2016, Science 352:189-196, S-phase list",
   "published": ["MCM5", "PCNA", "TYMS", "FEN1", "MCM2", "MCM4", "RRM1", "UNG", "GINS2", "MCM6", "CDCA7", "DTL",
                 "PRIM1", "UHRF1", "MLF1IP", "HELLS", "RFC2", "RPA2", "NASP", "RAD51AP1", "GMNN", "WDR76", "SLBP",
                 "CCNE2", "UBR7", "POLD3", "MSH2", "ATAD2", "RAD51", "RRM2", "CDC45", "CDC6", "EXO1", "TIPIN",
                 "DSCC1", "BLM", "CASP8AP2", "USP1", "CLSPN", "POLA1", "CHAF1B", "BRIP1", "E2F8"],
   "additions": {"CENPU": "MLF1IP"}},
  {"name": "G2M_PHASE", "source": "Tirosh I et al. 2016, Science 352:189-196, G2/M-phase list",
   "published": ["HMGB2", "CDK1", "NUSAP1", "UBE2C", "BIRC5", "TPX2", "TOP2A", "NDC80", "CKS2", "NUF2", "CKS1B",
                 "MKI67", "TMPO", "CENPF", "TACC3", "FAM64A", "SMC4", "CCNB2", "CKAP2L", "CKAP2", "AURKB", "BUB1",
                 "KIF11", "ANP32E", "TUBB4B", "GTSE1", "KIF20B", "HJURP", "CDCA3", "HN1", "CDC20", "TTK", "CDC25C",
                 "KIF2C", "RANGAP1", "NCAPD2", "DLGAP5", "CDCA2", "CDCA8", "ECT2", "KIF23", "HMMR", "AURKA", "PSRC1",
                 "ANLN", "LBR", "CKAP5", "CENPE", "CTCF", "NEK2", "G2E3", "GAS2L3", "CBX5", "CENPA"],
   "additions": {"PIMREG": "FAM64A", "JPT1": "HN1"}}]}
```
43 + 1 and 54 + 2 symbols: the union of the e1e107c `tlib.S_GENES` (44) and `G2M_GENES` (56), split into the
published symbols and the additions (addition -> the published symbol it renames). `test_xref::lists_equal_e1e107c`
checks the unions against the e1e107c constants.

With `--with-suite-lists`, the module lists continue with the 19 `sets` of `control_sets.json` (file order) and the
pattern list `PROTEASOME` (`name_patterns.proteasome`, 1.3).

### 4.2 Algorithm
#### 4.2.1 Members (rule `symbol_match_published_list`; CORE-21, VALIDATE-REFERENCE-07, -67)
`match_list(symbol)`: the listed symbol, upper case, against `reference/hgnc_symbols.parquet` and
`reference/genes.parquet`: tokens whose Tahoe symbol list holds it (code 0), tokens matched to the approved record of
that symbol (code 1), tokens matched to the one approved record that lists it as a previous symbol when no record has
it as approved symbol (code 2). Every token found is kept with its smallest code; nothing is chosen by order. Pattern
lists (suite) take every token whose Tahoe symbol matches the regular expression (rule `proteasome_name_pattern`).
`module_cols[x]` = the sorted distinct tokens of all members of list x.

#### 4.2.2 Module columns (CORE-61)
`res = atlas_core.token_set_effects(out, {str(x): module_cols[x] for x in modules}, opts.memory_gb)`: the summed-token
column of each module through the gene-column pipeline of core (core 3.12). D-shaped arrays go to
`module_drugdoses.parquet`, N-shaped ones to `module_wells.parquet`. A module with no token gets NaN rows. No numeric
file of core changes (gene columns never depended on the e1e107c module columns: plate factors, centres and BH are per
gene column).

#### 4.2.3 Cell-cycle fit, prediction and share (TABLES-11..13; e1e107c `tables.cell_cycle_share`, flag-free)
Inputs: `y[d, g]` = `DD_lfc` (and separately `DD_lfc_W0`); `S[d]`, `G[d]` = `DD_lfc` (resp. `DD_lfc_W0`) of the
modules `S_PHASE`, `G2M_PHASE`. Per block of `CC_GENE_BLOCK` tokens (float64 arithmetic):
1. `ok[d, g]` = finite y, S and G (every drug-dose, the vehicle included; no flag selects a row); `n_fit[g] = sum_d ok`.
2. `X = [1, S, G]` (D x 3); OLS: `A = X' W X + CC_RIDGE I` with `W = ok`, `beta = solve(A, X' W y)`; residuals
   `R = y - X beta`; `sc = 1.4826 median_ok |R|` (1.0 when not finite or <= 0); `W = ok * min(1, CC_HUBER sc /
   max(|R|, 1e-12))`; final `A`, `beta` with these weights (one reweighting, as e1e107c).
3. `cond[g]` = condition number of `X' W X` (final weights, no ridge); `solved = n_fit >= CC_MIN_N and cond <
   CC_COND_MAX`. `cc_slope_s = beta_S`, `cc_slope_g2m = beta_G`, `cc_intercept = beta_0` when solved, else NaN
   (TABLES-13: no 20-row minimum, no dependence on any flagged drug-dose).
4. Prediction at every drug-dose with finite S and G: `pred = S beta_S + G beta_G` (no intercept). For a row k in the
   fit with `w_k > 0`, the leave-one-out slopes by Sherman-Morrison with the final weights kept: `v = A^-1 x_k`,
   `h = x_k . v`, `r_k = y_k - x_k . beta`, `beta_-k = beta - v w_k r_k / (1 - w_k h)` (written when `1 - w_k h > 1e-12`
   and `n_fit - 1 >= CC_MIN_N`, else NaN); `pred[k] = S_k beta_-k,S + G_k beta_-k,G`. This equals the e1e107c rank-1
   downdate (`test_xref::loo_equals_refit`: within 1e-6 of a direct weighted solve without row k).
5. Share (e1e107c `cc_rule`): `share = NaN` where y or pred is not finite; `0` where `y == 0` or `sign(pred) !=
   sign(y)`; else `min(abs(pred) / abs(y), 1)`.
6. The W0 pass repeats 1-5 on `DD_lfc_W0` and the modules' `DD_lfc_W0` (`cc_slope_*_W0`, `cc_pred_W0`,
   `cc_share_W0`).
Written: `cc_pred.npy`, `cc_share.npy`, `cc_pred_W0.npy`, `cc_share_W0.npy` (dd, gene) float32 through
`common.open_array(..., blocks=True)` per block;
per-token columns in `xref/effects/genes.parquet`.

#### 4.2.4 Correlation with the modules (TABLES-59)
For every token g and module x in `CC_LISTS`: Pearson r over the non-vehicle wells (`wells.parquet` is_vehicle False)
of `W2[:, g]` and the module's `Z_unscaled` (an affine map of the module's W2 with its positive scale, so r equals the
e1e107c r on W2; NaN when the module has no scale), over wells finite in both; NaN with fewer than 3 such wells or zero
variance (e1e107c `_corr_with`). `corr_n_wells` = the wells used. Read in blocks of CC_GENE_BLOCK columns of `W2.npy`.

#### 4.2.5 Graph modules and the xref modules (SPACE-104)
For graph module m (rows of `graph/module_pooled_z.npy`) and xref module x: `sel` = drug-doses with a finite
`module_pooled_z[m]` and a finite `DD_lfc` of x; `r` (Pearson), `rho` (Spearman, `scipy.stats.rankdata` average ties)
over sel, NaN with fewer than 3 values or zero spread; `n_dd` = |sel|. Null per x (graph 4.4.9 applied to x):
`Z = module_pooled_z[:, sel_x]` centred per module (NaN -> 0), `sel_x` = drug-doses with a finite x value;
`graph.COV_PERM` permutations of the centred x drawn with `np.random.default_rng(keys.label_free_seed(
"xref.module_covariates", n_sel_x, graph.COV_PERM, x))`; per permutation the largest over modules of
`abs(Z_m . x_perm) / max(|Z_m| |x|, 1e-12)`; `null_max_r[x]` = its `graph.COV_NULL_Q` quantile (linear).

#### 4.2.6 Tahoe's pseudobulk DE table (`--with-tahoe-de`)
The files listed under `atlas/file_index.json["pseudobulk"]` are copied byte for byte into
`xref/effects/tahoe_pseudobulk_de/` under their base names (copy to `.part`, then `common.replace_file`);
`manifest.json` records per file `bytes`, `sha256` (X) and `source_path` (RF). No value of any other file reads them.

#### 4.2.7 Flag pass (`tahoemap.xref_parts.effects.flag_effects`)
After every file of 4.3 is written: the effects flags of section 7.2 (cell-cycle shift of a drug-dose, share rule per
(dd, gene), the module neighbour rule F4 from tables' pair masks, module covariates; with the option the noise-RNA name
pattern); then the `flag_ids` columns of `genes.parquet` and `module_drugdoses.parquet` (`flags.ids_column`).

### 4.3 Outputs (FileSpecs in `schema_parts/xref.py`, stage xref, package xref; folder `xref/effects/`)
New axis `xmodule` (size "", core 11.6) and entity `xmodule` (key `module_x`, no tie column).

**`list_members.parquet`** (keys (`list_id`, `member_index`); order list_id, member_index): list_id int16 X (position
of the list: published lists, then suite sets, then patterns); member_index int32 X (position in the list's
`published` then `additions`; pattern lists: token order, row_rule); list_name string X; list_kind int8 X (0
published, 1 suite list, 2 suite name pattern); listed_symbol string X; is_addition bool X; addition_for string X;
cols list<int32> X (entity gene; rule symbol_match_published_list, pattern lists rule proteasome_name_pattern);
cols_matched_by list<int32> X (COMPLETENESS-7).

**`modules.parquet`** (rows = modules; keys `module_x`; order module_x): module_x int16 K (entity xmodule);
list_id int16 X; list_name string X; list_kind int8 X; source string X (the list's `source` or the suite-list label);
n_listed int16 X; n_tokens int32 X; cols list<int32> X (entity gene).

**`module_drugdoses.parquet`** (rows `n_xmodule*D`, declared `rows = ""` because the module count is data (core 11.6); keys (`module_x`, `dd`); order module_x, dd): module_x int16 KR;
dd int32 KR; `DD_lfc`, `DD_lfc_W0`, `DD_lfc_raw`, `DD_z`, `DD_z_unscaled` and the log10 p and q arrays under the
names `token_set_effects` returns, float32 X (definition: core's definition of the gene array of the same name,
applied to the module's summed-token column; `_W0` / `_raw` / `_unscaled` named as core's twins); flag_ids string F.

**`module_wells.parquet`** (rows `n_xmodule*N`, declared `""`; keys (`module_x`, `w`)): module_x int16 KR; w int32 KR; `W1`,
`W1_raw`, `Z`, `Z_unscaled` float32 X.

**`genes.parquet`** (rows G; keys `col`; order col): col int32 K; cc_slope_s, cc_slope_g2m, cc_intercept float32 X;
cc_n_fit int32 X; cc_solved bool X; cc_cond float32 X; cc_huber_scale float32 X; the same seven with suffix `_W0`
(from DD_lfc_W0); corr_with_s, corr_with_g2m float32 X; corr_n_wells int32 X; flag_ids string F.

**`cc_pred.npy`**, **`cc_share.npy`**, **`cc_share_W0.npy`** (axes dd, gene; float32; role X): 4.2.3 steps 4-6.

**`cc_pred_W0.npy`** (axes dd, gene; float32; role X; `twin_of = "cc_pred"`): the prediction of 4.2.3 step 4 from
the W0 pass (step 6); 283,956,364 B at REAL_DIMS. Request `validate-genotype--1` folded in as spec input
(COMPLETENESS-4, FEASIBILITY-9): validate-genotype reads it for `set_dd_cc_share_w0` (60-validate-genotype 2.5).
Test `test_xref::cc_pred_w0`.

**`module_covariates.parquet`** (keys (`module`, `module_x`); order module, module_x): module int32 KR (graph
module); module_x int16 KR; r, rho float32 X; n_dd int32 X; null_max_r float32 X.

**`tahoe_pseudobulk_de/*`** (`when = "with_tahoe_de"`, `required = False`; every unit `Col("*")` role X, contract
change RX-C6) and **`tahoe_pseudobulk_de/manifest.json`** (`when = "with_tahoe_de"`).

**`info.json`** (the part's dict, also merged into `xref/info.json`).

### 4.4 Memory, disk and `need_part` (effects)
Holds (phases one after the other): E1 `token_set_effects` = `sum(atlas_core.token_set_need(dims, n_sets,
memory_gb).values())` (10-core 3.12; request `xref--1` folded in as spec input; 0.30 GB at REAL_DIMS); E2 fit block = CC_GENE_BLOCK x D x 80 B (y, ok, W, R in float64; v in 3 x
float64; pred, share, pred_W0, share_W0 in float32: 0.190 GB at REAL_DIMS) + correlation block CC_GENE_BLOCK x N x 8 B
(0.022 GB); E3 covariates = nm x D x 8 x 2 (graph module count from `graph/modules.parquet` rows, else G / 30:
0.04 GB). `mem_gb` at REAL_DIMS: 0.08 + 0.30 = 0.38 GB.
Disk: `cc_pred.npy`, `cc_share.npy`, `cc_pred_W0.npy`, `cc_share_W0.npy` 283,956,364 B each (1,135,825,456 B);
flag mask
`dd_gene_cc_share_le_lfc_left_ge.npy` 70,991,116 B; `module_drugdoses.parquet` n_xmodule x D x 60 B; `module_wells`
n_xmodule x N x 20 B; `genes.parquet` G x 70 B (4.4 MB); `module_covariates` nm x n_xmodule x 20 B: 1.21 GB at
REAL_DIMS (2 modules; 21 modules with the suite lists add 2 MB). With `--with-tahoe-de`: plus the bytes of the listed
files (`os.path.getsize`). No temporaries.

---------------------------------------------------------------------------------------------------------------------

## 5. Part crossref (`tahoemap/xref_parts/crossref.py`, PART_VERSION 1, order 2)

### 5.1 Gene pairs (SPACE-60..65, -74..76, DIRECTION-22, -98, MAP-42, -43)
- Rows: every unordered pair {a, b}, a != b, of a row of a `PAIR_SOURCES` table (relations: `col_a`, `col_b`;
  both orders give one pair), `col_lo = min`, `col_hi = max`; order col_lo, col_hi; partition col_lo; written in
  blocks of PAIR_BLOCK pairs with `common.PartWriter`. Request `xref--2` (round-5 amendment) adds comparisons' pair
  table once its name is final.
- Coordinates from `reference/genes.parquet` per token (every coordinate kept there; DIRECTION-22); `distance_bp =
  max(0, max(start_lo, start_hi) - min(end_lo, end_hi))` when both on one chromosome, else -1; `same_strand`;
  `five_prime_col`: on + strand the token with the smaller start, on - strand the one with the larger end; equal
  values: `five_prime_tied = True` and `five_prime_col = col_lo` (key tie-break, marked); -1 when not on one
  chromosome and strand; `cpm_ratio_5p = pooled_cpm[five_prime_col] / max(pooled_cpm[other], 1e-9)` with
  `pooled_cpm` from `atlas/effects/genes.parquet` (SPACE-62).
- Gene sets: a token x set sparse matrix (CSR, from `reference/gene_set_members.parquet`); per pair block the row-wise
  product gives `shared_set_ids` (every shared set, ascending), `n_shared_sets`, `min_shared_set_n_present`
  (SPACE-64: no size cut), `shared_hgnc_group` (a shared set of source hgnc_group).
- STRING: token pairs from every link whose two proteins are placed (`cols` x `cols`), key `lo << 32 | hi`, sorted,
  grouped: `string_score` = max combined_score (-1 none), `string_n_protein_pairs`; looked up per pair by
  `np.searchsorted`.
- `shared_set_or_string_link` = n_shared_sets > 0 or string_score >= 0 (SPACE-65; named by its rule);
  `both_hgnc_matched` = both tokens have `hgnc_matched_by >= 0`.
- Read sharing (rules moved from e1e107c `relations.py:374-474`, every match kept; SPACE-74, -75): `paralogue_identity_max`
  = max over Compara pairs linking the two tokens of max(identity_ab, identity_ba) (NaN none); `pseudogene_name_rule`
  int8 (default on): 1 the HGNC symbol of one token is `<stem>P<digits>` (`^(.+?)P[0-9]*$`) and the other's symbol is
  the stem, 3 the HGNC name is "`<symbol>` pseudogene ..." (`^(\S+) pseudogene\b`) and names the other token's
  symbol; 0 none (lowest code when both). Code 2 is not used by default (OBJECTIVITY-15).
- Suite name rules (only with `--with-suite-lists`, source `suite_list:name_rules`; OBJECTIVITY-15), written to
  `suite_name_rule_gene_pairs.parquet`: `pseudogene_one_digit_stem` (the e1e107c one-digit stem rule
  `^(.{5,}?)([0-9])$`, e1e107c code 2) and `readthrough_name_rule` (one token's HGNC locus type is readthrough and its
  symbol's "-" parts include the other's symbol). Rows: every token pair for which either rule holds, whether or not
  it is a relations pair. Symbols map to tokens through `symbol_tokens` (every token of an ambiguous symbol;
  SPACE-75).
- `read_sharing_pairs.parquet` (row_rule `read_sharing_name_rules`): every token pair linked by a Compara pair or by
  rule 1 or 3, whether or not it is a relations pair, with the same columns (validate-genotype computes
  `independent_overlap` from it; VALIDATE-REFERENCE-44). The suite name-rule pairs are not added to it with the
  option on (the file is the same with and without `--with-suite-lists`).

### 5.2 Drugs and drug-doses (CORE-92, TABLES-83, -84, -128..130, -135, SPACE-27, -43, DIRECTION-88)
- `drugs.parquet` (DR rows): Tahoe metadata verbatim (from `reference/drugs.parquet`); the ChEMBL parent and its
  records (`moa_texts`, `action_types`: distinct values, code point, "|"); ATC codes; target sets:
  `tahoe_targets` = `target_text_split(targets)` (";"), `chembl_human_targets` = HGNC symbols of the parent's records
  with `human` True, `chembl_all_targets` = every target symbol with its organism (`symbol@organism`, ";"; TABLES-135),
  `n_nonhuman_targets`; the comparison of `tahoe_targets` with `chembl_human_targets` (the set used is stated in the
  definitions): `n_targets_both`, `n_tahoe_only`, `n_chembl_only`, `shared_hgnc_groups` (HGNC groups holding a Tahoe
  target and a ChEMBL target, ";"); `n_chembl_records`, `n_chembl_records_moa_unknown` (records whose `moa_text`
  case-folded equals "unknown"; TABLES-129); the name-rule keys; token lists of both target sets.
- `dds.parquet` (D rows): dd, drug_rank, the drug's Tahoe metadata columns and ChEMBL columns repeated per drug-dose
  (the drug-dose view the surfaces read; TABLES-83, TESTS-65), flag_ids.

### 5.3 Drug-dose pairs (SPACE-29, -38, -39, TABLES-17)
Rows: every ordered pair (dd, dd_b), dd != dd_b: D x (D - 1) = 1,280,292 at REAL_DIMS; order dd, dd_b. Columns:
`same_drug` (design: equal drug_rank), `same_chembl_parent` (both have one and they are equal), `same_molecule`
(equal ChEMBL parents when both drugs have one; False otherwise) with `same_molecule_matched_by` (0 parent, -1 a
drug without a parent), `same_tahoe_moa_fine`,
`n_shared_tahoe_targets`, `n_shared_chembl_human_targets`, `same_conc` (design: equal conc and unit), `n_sig_a`,
`n_sig_b` (`atlas/effects/drugdoses.parquet` n_sig_genes), `cos_pooled` (`embed/drug_similarity.parquet` at (dd,
dd_b)), `nsig_ratio = (max(n_sig_a, n_sig_b) + 1) / (min(n_sig_a, n_sig_b) + 1)`. Pairs are keyed and ordered by dd
(SPACE-39); no name order.
With `--with-suite-lists` (source `suite_list:name_rules`, OBJECTIVITY-15) `suite_drug_pairs.parquet` adds, for the
same rows: `same_name_without_bracket_suffix`, `same_salt_words_removed` (rule `same_name_rule_drug_pair`) and
`same_molecule_name_rule` (the e1e107c `same_molecule` with its code-1 fallback: the parents when both have one, else
`same_salt_words_removed`), with `same_molecule_name_rule_matched_by` (0 parent, 1 name rule).

### 5.4 Drug-target classes and their comparisons (D2; DIRECTION-07, -08, -21, -90..97, VAULT-45, REVIEW-DATA-DOCS-233)
- Compound unit: the design drug (`drug_rank`), non-vehicle drugs only; `nC` = their number (DIRECTION-95: no name
  merge; `n_molecule_keys` counts distinct `salt_words_removed` keys among a class's drugs, rule salt_words_removed).
- Class members: `drug_target_members.parquet` rows (drug_rank, source, action text, target symbol): source 0 Tahoe
  (`moa-fine` text as given; target symbols from `target_text_split(targets)`), source 1 ChEMBL (records of the chosen
  parent with `target_type` in DT_MEMBER_TYPES and `human`; `action_type` as given; every HGNC symbol of the record),
  with `--with-suite-lists` source 2 suite list (a class of `suite_drug_classes.parquet`; action text = the class key;
  symbols = the class's `targets`). Every row carries `target_cols` (`symbol_tokens`).
- Classes: distinct (source, action text, target symbol), `class_id` = rank in (source, action text, symbol)
  code-point order; columns `n_compounds` (N), `drug_ranks`, `n_molecule_keys`, `target_cols`. No class is split or
  merged by an action word (DIRECTION-91: the action text is kept as given; no word rule) and no trap or poison class
  exists outside the suite lists (DIRECTION-07).
- Tests: two per class (`direction` 0 up, 1 down), `test = 2 class_id + direction`. Per block of DT_GENE_BLOCK tokens:
  `E[c, g]` = max over the compound's drug-doses of `DD_z` (up) or `-DD_z` (down), NaN when all are NaN;
  `M[c, g]` = `rankdata(-E[:, g], "max")` over the nC compounds (NaN last: M = nC) in int32 (DIRECTION-96);
  `moving[c, g]` = any drug-dose of c with `DD_call == +1` (up) or `-1` (down). For a class with N members:
  `kk` = members moving; `n_screen_moving` = compounds moving; members ordered by (M, drug_rank) (DIRECTION-97:
  ties by key, `m_tied` = members sharing the j_best rank); for j = 2..N `m_j` = M of the j-th member,
  `p_j = hypergeom.sf(j - 1, nC, m_j, N)`; `j_best` = the first j at the minimum, `m_best = m_{j_best}`;
  `p = min(1, (N - 1) min_j p_j)` (e1e107c `topj_p`); N < 2: p NaN. Every (test, token) row is written
  (DIRECTION-92: no K < 2 or kk < 2 cut; the class's own target tokens are rows, marked by the flag
  `dt_gene_is_class_target`).
- BH over every finite p of the table (one family): p is written per block to `tmp:xref/crossref/.dt_p.tmp` (float64
  memmap), the stats to `.dt_stats.tmp` (int16 x 4); then a sorted float64 copy of the finite p, the step-up
  minimum from the largest rank down, and each row's q found by `np.searchsorted(sorted_p, p, "right") - 1`;
  `log10_q` float32. DT_BH_ALL and DT_DEDUP are not carried over (DIRECTION-93).
- No sign, grade, reading, alert or arrow column (DIRECTION-94); the class's action text is the source's text.

### 5.5 Suite lists (with `--with-suite-lists`; CORE-05, TABLES-29, -78, -115, -118, -121, -124..127, -131, DIRECTION-78, REVIEW-DATA-DOCS-148..157)
- `suite_drug_classes.parquet` (row_rule): one row per (drug_rank, class key, route) found by the rules of
  `drug_classes.json` through `mechanisms.suite_classes(reference tables, rules)`: routes 0 `molecule_classes` (by
  `salt_words_removed`), 1 `mechanism_rules` (on the parent's ChEMBL records), 2 `atc_rules`, 3 `tahoe_moa_classes`
  (Tahoe `moa-fine` text); `rule_index`, `matched_text`; a drug matching both tubulin rules keeps both memberships
  and `both_tubulin_rules` is True (TABLES-124); `not_members` entries are rows with `listed_not_member` True and the
  file's reason text in `not_member_text`, never removing a membership (TABLES-125); `linked_targets` pairs are listed
  in `linked_target_note` beside the target comparison, which is unchanged (TABLES-126).
- `suite_class_index.parquet`: class_index (position in `classes`), class_key, label, effect, targets (";"), source
  (the file's citation text); the `verb` and `why` fields are not copied (REVIEW-DATA-DOCS-150).
- `line_controls.parquet`: one row per entry of `line_controls` (5): control_index, name, the line rule and pattern as
  given, drug names and their `drug_ranks` (rule `drug_name_keys`), expect, source text; the genotype part reads it
  (lines by genotype are validate-genotype's).
- Suite flags (section 7.2): translation class per drug-dose and per (dd, gene) with lfc > 0, shared suite class per
  drug-dose pair, both tubulin rules, noise-RNA pattern, Tahoe moa class set disjoint from the drug's suite classes.

### 5.6 Outputs (folder `xref/crossref/`)
New axes: `dt_test` (size "", core 11.6), `drug` exists (contract). Entities: `dt_class` (key `class_id`),
`dt_test` (key `test`).

**`gene_pairs.parquet`** (keys (`col_lo`, `col_hi`); order col_lo, col_hi; partition col_lo; `PairRule("col_lo",
"col_hi", sided=(("chrom_lo","chrom_hi"), ("start_lo","start_hi"), ("end_lo","end_hi"), ("strand_lo","strand_hi"),
("pooled_cpm_lo","pooled_cpm_hi")))`): col_lo, col_hi int32 KR (gene); in_pair_source int8 St (bit 0 relations;
bit 1 after request `xref--2`); chrom_lo, chrom_hi string X; start_lo, start_hi, end_lo, end_hi int64 X; strand_lo,
strand_hi int8 X; pooled_cpm_lo, pooled_cpm_hi float32 St; same_chrom bool X; distance_bp int64 X; same_strand bool
X; five_prime_col int32 X (entity gene); five_prime_tied bool X; cpm_ratio_5p float32 X; shared_set_ids list<int32>
X; n_shared_sets int16 X; min_shared_set_n_present int32 X; shared_hgnc_group bool X; string_score int16 X;
string_n_protein_pairs int16 X; shared_set_or_string_link bool X; both_hgnc_matched bool X; paralogue_identity_max
float32 X; pseudogene_name_rule int8 X (rule pseudogene_name_stem; codes 0, 1, 3).

**`read_sharing_pairs.parquet`** (row_rule; keys (`col_lo`, `col_hi`); the same PairRule without sided columns):
col_lo, col_hi int32 KR; paralogue_identity_max float32 X; homology_types string X; pseudogene_name_rule int8 X
(rule read_sharing_name_rules for the row set).

**`suite_name_rule_gene_pairs.parquet`** (`when = "with_suite_lists"`; row_rule; keys (`col_lo`, `col_hi`); order
col_lo, col_hi; the PairRule of read_sharing_pairs): col_lo, col_hi int32 KR; pseudogene_one_digit_stem bool X (rule
pseudogene_one_digit_stem); readthrough_name_rule bool X (rule readthrough_name_parts); flag_ids string F.

**`drugs.parquet`** (rows DR; keys `drug_rank`): drug_rank int32 K; drug string Lb; `targets`, `moa-broad`,
`moa-fine`, `human-approved`, `clinical-trials`, `pubchem_cid` string X; chembl_parent, chembl_pref_name string X;
moa_texts, action_types, atc_codes string X; tahoe_targets string X (rule target_text_split); tahoe_target_cols
list<int32> X; chembl_human_targets string X; chembl_human_target_cols list<int32> X; chembl_all_targets string X;
n_nonhuman_targets, n_targets_both, n_tahoe_only, n_chembl_only int16 X; shared_hgnc_groups string X; n_chembl_records,
n_chembl_records_moa_unknown int16 X; name_without_bracket_suffix, salt_words_removed string X (rules); flag_ids F.

**`dds.parquet`** (rows D; keys `dd`): dd int32 K; drug_rank int32 KR; the Tahoe and ChEMBL columns of drugs.parquet
for the drug-dose's drug (X); flag_ids F.

**`drug_pairs.parquet`** (rows `D*(D-1)`; keys (`dd`, `dd_b`); order dd, dd_b; partition dd): dd int32 K; dd_b
int32 KR; same_drug bool Ds; same_chembl_parent bool X; same_molecule bool X; same_molecule_matched_by int8 X;
same_tahoe_moa_fine bool X; n_shared_tahoe_targets int16 X (rule target_text_split); n_shared_chembl_human_targets
int16 X; same_conc bool Ds; n_sig_a, n_sig_b int32 St; cos_pooled float32 St; nsig_ratio float32 St.

**`drug_target_members.parquet`** (row_rule; keys (`drug_rank`, `member`); order drug_rank, member = rank by
(source, action text, symbol)): drug_rank int32 KR; member int16 X; source int8 X; action_text string X;
target_symbol string X; target_cols list<int32> X (rule symbol_tokens); class_id int32 X.

**`drug_target_classes.parquet`** (keys `class_id`; order class_id): class_id int32 X; source int8 X; action_text,
target_symbol string X; n_compounds int16 X; drug_ranks list<int32> X (entity drug); n_molecule_keys int16 X (rule
salt_words_removed); target_cols list<int32> X (entity gene).

**`drug_target_comparisons.parquet`** (rows `n_dt_test*G`, declared `""`; keys (`test`, `col`); order test, col; partition test):
test int32 X; col int32 KR (gene); class_id int32 X; direction int8 X (0 up, 1 down); n_class int16 X (N); n_compounds
int16 X (nC); kk int16 X; n_screen_moving int16 X; j_best int16 X; m_best int16 X; m_tied int16 X; log10_p float32 X;
log10_q float32 X.

**`suite_drug_pairs.parquet`** (`when = "with_suite_lists"`; rows `D*(D-1)`; keys (`dd`, `dd_b`); order dd, dd_b;
partition dd): dd int32 K; dd_b int32 KR; same_name_without_bracket_suffix bool X (rule same_name_rule_drug_pair);
same_salt_words_removed bool X (rule same_name_rule_drug_pair); same_molecule_name_rule bool X (rule
same_name_rule_drug_pair); same_molecule_name_rule_matched_by int8 X; flag_ids string F (5.3; OBJECTIVITY-15).

**`suite_drug_classes.parquet`**, **`suite_class_index.parquet`**, **`line_controls.parquet`** (`when =
"with_suite_lists"`; every unit X; row_rule for the first): as 5.5.

**`info.json`** (the part's dict).

### 5.7 Memory, disk and `need_part` (crossref)
Phases: P pairs = n_pairs x 24 B (col_lo, col_hi, key, sort index; n_pairs <= relations rows: 6,271,300 -> 0.15 GB) +
STRING token map n_links x 18 B (0.12 GB) + set block PAIR_BLOCK x 150 B (0.15 GB) = 0.42 GB; Q drug pairs D x D x 24
B (0.03 GB); T drug-target = gene block (D x DT_GENE_BLOCK x 5 B + nC x DT_GENE_BLOCK x 18 B: 0.026 GB) and the BH
copy n_rows x 8 B with n_rows = n_tests x G, n_tests = 2 x classes counted from `reference/drugs.parquet` and
`reference/chembl_drug_targets.parquet` (plus suite classes with the option) when present, else DT_TESTS_PLAN: 0.50
GB at the plan. `mem_gb` at REAL_DIMS (plan) = 0.08 + 0.53 = 0.61 GB.
Disk: gene_pairs n_pairs x 60 B (0.38 GB); read_sharing_pairs < 0.01 GB; drug_pairs 1,280,292 x 30 B (0.04 GB);
drug_target_comparisons n_rows x 12 B (0.75 GB at the plan) with `disk_bound` n_rows x 26 B (1.63 GB; contract change
CS2 of 30-space.md); pair flag records (sparse) n_flagged x 12 B; dense dd-pair masks 5 x 1,281,424 B; dense
`dt_gene_is_class_target` n_rows B (0.06 GB). `tmp_bytes`: `tmp:xref/crossref/.dt_p.tmp` n_rows x 8 and `.dt_stats.tmp`
n_rows x 8: 1.0 GB at the plan.
xref stage at REAL_DIMS (plan): `mem_gb` 0.61; `disk_bytes` 2.5 GB (bound 3.4 GB; `cc_pred_W0.npy` adds 0.28 GB); `tmp_bytes` 1.0 GB.

### 5.8 Windows hazards (xref)
- Every memmap (`cc_*.npy`, `.dt_*.tmp`) is closed with `common.close_memmap` before `common.replace_file` or
  `common.remove_file`; temporaries are removed in `finally`; a temporary that cannot be removed is named in
  `info.json["temporaries_left"]`.
- Partitioned tables through `common.PartWriter` with its `_parts.json` sidecar; readers use `common.read_rows`.
- The Tahoe DE copy is written to `.part` and replaced; the source file is opened read-only and closed before the
  replace.
- Cache keys of `mechanisms` use `os.path.normcase(os.path.realpath(...))` (TABLES-133).

---------------------------------------------------------------------------------------------------------------------

## 6. `tahoemap/mechanisms.py` and the data files (package `xref`, round 5)

### 6.1 `tahoemap/mechanisms.py` (converted; in `NON_NUMERIC_MODULES`)
Real API (module docstring: inputs, rules and outputs by name; no class wording):
```python
CONTRACT = "2.0.0"
from .reference import (SALT_WORDS, CATIONS, GREEK, name_without_bracket_suffix, salt_words_removed, cation_first,
                        name_variants)                     # one definition each (round 3 moved them to reference)
def target_text_split(text: str) -> list[str]      # rule target_text_split (1.2); order of first appearance kept
def drug_name_keys(label: str) -> tuple[str, ...]   # rule drug_name_keys: (label.lower(), name_without_bracket_suffix(label).lower()) distinct
def suite_rules(opts) -> dict | None               # drug_classes.json, only when opts.with_suite_lists; else None
def suite_classes(drugs: pd.DataFrame, chembl_targets: pd.DataFrame, chembl_molecules: pd.DataFrame,
                  rules: dict) -> pd.DataFrame     # rows of suite_drug_classes.parquet (5.5); keeps every membership
DEPRECATED: dict[str, str]                          # 6.3
def __getattr__(name)                               # serves DEPRECATED names from tahoemap.mechanisms_legacy
```
- `suite_classes` applies `molecule_classes` (key `salt_words_removed` of the drug label), `mechanism_rules` (the
  e1e107c `_rule_hits` on the chosen parent's records), `atc_rules` (prefixes of the parent's ATC codes) and
  `tahoe_moa_classes` (Tahoe `moa-fine` text); every hit is a row with its route and rule index. Both tubulin
  memberships are kept (`both_tubulin_rules`); `not_members` and `linked_targets` produce note columns only
  (TABLES-124..126). No action direction is derived (TABLES-117, -123).
- `tahoemap/mechanisms_legacy.py` (new, contract change RX-C2; LEGACY; deleted by `xref--final`): the e1e107c module
  body with three changes: `_tables(out)` returns three empty frames with the e1e107c columns and logs the reason when
  `reference/drug_*.parquet` are missing (no `assign_classes(drugs, None)` fallback; TABLES-132); cache keys
  `os.path.normcase(os.path.realpath(path))` and `(normcase(realpath(out)), stamps)` (TABLES-133); `SALT_WORDS`,
  `CATIONS`, `GREEK` imported from `reference` and `molecule_key = reference.salt_words_removed` (one definition).
  The function-level import `from .reference import tahoe_drugs` stays (TABLES-134; `reference` imports this module
  only inside `_write_legacy_drug_files`, so no module-level cycle exists in either direction).

### 6.2 Data files
- `tahoemap/data/gene_set_lists.json`: new (4.1).
- `tahoemap/data/control_sets.json`: gains `"_suite_list": {"label": "suite list", "definition": "compiled for this
  suite, not a published list; read only with --with-suite-lists by the xref layer"}` and
  `"name_patterns": {"proteasome": {"regex": "^(PSMA[1-7]|PSMB[1-7]|PSMC[1-6]|PSMD[1-9]|PSMD1[0-4])$", "exclude":
  ["PSMD5", "PSMD9", "PSMD10"], "source": "e1e107c tahoemap/tlib.py PROTEASOME_RE, PROTEASOME_EXCLUDE"}, "noise_rna":
  {"regex": "<the e1e107c atlas_core.NOISE_RNA_RE pattern text, unchanged>", "source": "e1e107c
  tahoemap/atlas_core.py NOISE_RNA_RE"}}`. Existing keys are unchanged (legacy readers). Fields copied into xref
  outputs: set names and members, `source`, line-control `name`, `lines.rule`, `lines.pattern`, `drugs.names`, `expect`,
  `source`; never `_about` or `note`.
- `tahoemap/data/drug_classes.json`: gains the same `_suite_list` key. `verb` and `why` of each class are not read by
  any converted module and are deleted by `xref--final` (REVIEW-DATA-DOCS-150; legacy `direction` reads `verb` until
  round 8).
- Neither file is read by a numeric module (`check_numeric_tree` rule 3) nor without `--with-suite-lists` by a
  converted module (`test_contract.lists_off_on`).

### 6.3 Deprecated names of `mechanisms` (served from `mechanisms_legacy`; `DEPRECATED` value = package whose landing ends the need)
| names | importers at e1e107c | until |
|---|---|---|
| `NOT_LOADED`, `drug_annotations` | query, tables (gone at round 3), validate, embed (gone at round 4), vault | lookups |
| `assign_classes`, `known_mechanism`, `NO_MECH_UNKNOWN`, `members` | query, tables, tests/test_fix_back, tests/test_surfaces, validate, reference (`_write_legacy_drug_files`, a `LEGACY_WRITERS` function; FEASIBILITY-8) | integration |
| `class_info`, `classes_by_drug`, `drug_classes`, `drug_mechanisms`, `molecule_key`, `CLASS_COLUMNS`, `MECH_COLUMNS`, `DESTAB`, `action_direction`, `trap_class`, `_targets_match` | direction, validate, query, vault | explorer-app |
| `class_text` | tables, embed, html_map | map |
| `class_order`, `load_rules` | validate, tables | validate-genotype |
`SALT_WORDS` stays a real name (re-exported). `test_contract.imports_resolve` resolves every name above;
`deprecated_unused` checks no converted module uses them outside a function listed in its `LEGACY_WRITERS`
(contract 3.7).

---------------------------------------------------------------------------------------------------------------------

## 7. Flags

Every flag is computed by a FLAG_FUNCTION after the numbers and cross-references of its stage are written, written
with `flags.write`, and enters no value (A3). Thresholds are read with `flags.threshold` only inside these functions;
no reference or xref module defines a constant named like a threshold (`MAX_BP`, `MIN_RATIO`, `CC_SAFETY`,
`CC_SHARE_MAX`, `MIN_SIG`, `MAX_COS`, ...). Templates hold numbers and threshold names only; flags of stage xref are
written under `xref/<part>/flags/` (contract change RX-C7).

### 7.1 `tahoemap/data/flags/reference.json` (part "reference"; contract change RX-C1)
Functions `tahoemap.reference.flag_genes` (level gene) and `tahoemap.reference.flag_drugs` (level drug); stage
reference; source `xref:reference`; storage dense (G or DR) with a record when fields exist.

| id | level | rule | thresholds | fields | template |
|---|---|---|---|---|---|
| `gene_ensembl_ids_ge` | gene | `n_ensembl_ids >= {min_ids}` | min_ids 2 (ids) | n_ensembl_ids int16 | `{n_ensembl_ids} Ensembl ids on the token; flag rule n_ensembl_ids >= {min_ids}` |
| `gene_ensembl_id_on_tokens_ge` | gene | `max(n_tokens_with_id) >= {min_tokens}` over the token's ids | min_tokens 2 | n_tokens_max int16 | `an Ensembl id of the token is on {n_tokens_max} tokens; flag rule >= {min_tokens}` |
| `gene_hgnc_records_ge` | gene | `n_hgnc_records >= {min_records}` | min_records 2 | n_hgnc_records int16 | `{n_hgnc_records} HGNC records at the matching step; flag rule >= {min_records}` |
| `gene_hgnc_record_shared_ge` | gene | `hgnc_record_n_tokens >= {min_tokens}` | min_tokens 2 | hgnc_record_n_tokens int16 | `the token's HGNC record is matched by {hgnc_record_n_tokens} tokens; flag rule >= {min_tokens}` |
| `gene_entrez_ids_ge` | gene | `n_entrez_ids >= {min_ids}` | min_ids 2 | n_entrez_ids int16 | `{n_entrez_ids} NCBI GeneIDs; flag rule >= {min_ids}` |
| `gene_gtf_rows_for_gene_id_ge` | gene | `gtf_rows_for_gene_id >= {min_rows}` | min_rows 2 | gtf_rows_for_gene_id int16 | `{gtf_rows_for_gene_id} GTF gene rows share the chosen gene id; flag rule >= {min_rows}` |
| `gene_symbol_on_tokens_ge` | gene | `n_tokens_same_symbol >= {min_tokens}` | min_tokens 2 | n_tokens_same_symbol int16 | `the symbol is on {n_tokens_same_symbol} tokens; flag rule >= {min_tokens}` |
| `drug_metadata_rows_differ` | drug | `n_variants >= {min_variants}` (distinct metadata tuples of the drug) | min_variants 2 | n_variants int16, n_metadata_rows int16 | `{n_variants} distinct metadata rows of {n_metadata_rows}; flag rule >= {min_variants}` |
| `drug_chembl_parents_ge` | drug | `n_chembl_parents >= {min_parents}` | min_parents 2 | n_chembl_parents int16, n_chembl_candidates int16 | `{n_chembl_parents} ChEMBL parents among {n_chembl_candidates} candidates; flag rule >= {min_parents}` |
| `drug_structure_and_name_parents_differ` | drug | structure-route parents and name-route parents both non-empty and disjoint | - | structure_candidate int16, name_candidate int16, n_structure_parents int16, n_name_parents int16 | `structure route: {n_structure_parents} parents (candidate {structure_candidate}); name route: {n_name_parents} parents (candidate {name_candidate}); no parent in both` |

Definitions (registry `definition` fields) restate the rule with the column definitions of 2.5; `inputs` name the
columns (for example `reference/genes.parquet:n_ensembl_ids`). `reference/genes.parquet:flag_ids` also lists the core
gene flags `no_reads_in_source` and `gene_pooled_cpm_lt_min` of the token (read from `atlas/effects/flags/`;
VALIDATE-REFERENCE-114). `docs/flags/reference.md` = `flags.doc_markdown("reference")`.

### 7.2 `tahoemap/data/flags/xref.json` (part "xref")
Functions: `tahoemap.xref_parts.effects.flag_effects`, `tahoemap.xref_parts.crossref.flag_pairs`,
`tahoemap.xref_parts.crossref.flag_drugs`, `tahoemap.xref_parts.crossref.flag_tests`; stage xref.

```json
{"part": "xref", "flags": [
 {"id": "dd_cc_module_lfc_abs_gt", "level": ["dd"], "stage": "xref", "source": "xref:effects",
  "function": "tahoemap.xref_parts.effects.flag_effects",
  "rule": "abs(s_lfc) > {lfc_abs_gt} or abs(g2m_lfc) > {lfc_abs_gt} or (abs(s_lfc) > {lfc_abs_gt_with_z} and abs(s_z) >= {z_abs_min}) or (abs(g2m_lfc) > {lfc_abs_gt_with_z} and abs(g2m_z) >= {z_abs_min})",
  "definition": "the pooled lfc of the S_PHASE or G2M_PHASE module (published lists, summed-token columns of xref/effects/module_drugdoses.parquet) exceeds lfc_abs_gt in absolute value, or exceeds lfc_abs_gt_with_z with an absolute pooled z of at least z_abs_min (the e1e107c module shift rule)",
  "inputs": ["xref/effects/module_drugdoses.parquet:DD_lfc", "xref/effects/module_drugdoses.parquet:DD_z"],
  "thresholds": {"lfc_abs_gt": {"value": 0.5, "option": null, "unit": "log2", "definition": "absolute module lfc above which the flag is set"},
                 "lfc_abs_gt_with_z": {"value": 0.25, "option": null, "unit": "log2", "definition": "absolute module lfc above which the flag is set when the z condition holds"},
                 "z_abs_min": {"value": 4.0, "option": null, "unit": "z", "definition": "smallest absolute module pooled z for the second condition"}},
  "fields": {"s_lfc": {"dtype": "float32", "definition": "S_PHASE module pooled lfc"}, "s_z": {"dtype": "float32", "definition": "S_PHASE module pooled z"},
             "g2m_lfc": {"dtype": "float32", "definition": "G2M_PHASE module pooled lfc"}, "g2m_z": {"dtype": "float32", "definition": "G2M_PHASE module pooled z"}},
  "template": "S module lfc {s_lfc:+.2f} (z {s_z:+.1f}), G2M module lfc {g2m_lfc:+.2f} (z {g2m_z:+.1f}); flag rule abs lfc > {lfc_abs_gt}, or > {lfc_abs_gt_with_z} with abs z >= {z_abs_min}"},
 {"id": "dd_gene_cc_share_le_lfc_left_ge", "level": ["dd", "gene"], "stage": "xref", "source": "xref:effects",
  "function": "tahoemap.xref_parts.effects.flag_effects",
  "rule": "cc_share <= {cc_share_max} and abs(DD_lfc) * (1 - {cc_safety} * cc_share) >= {lfc_left_min}",
  "definition": "the share of the pooled lfc that the token's cell-cycle slopes predict (xref/effects/cc_share.npy) is at most cc_share_max and the absolute lfc left after removing cc_safety times that share is at least lfc_left_min (the e1e107c cleared rule)",
  "inputs": ["xref/effects/cc_share.npy", "atlas/effects/DD_lfc.npy"],
  "thresholds": {"cc_share_max": {"value": 0.5, "option": null, "unit": "share", "definition": "largest cell-cycle share"},
                 "cc_safety": {"value": 2.0, "option": null, "unit": "factor", "definition": "multiplier of the share removed from the lfc"},
                 "lfc_left_min": {"value": 0.263034, "option": null, "unit": "log2", "definition": "smallest absolute lfc left; log2(1.2)"}},
  "fields": {}, "template": "cell-cycle share at most {cc_share_max} and abs lfc x (1 - {cc_safety} x share) at least {lfc_left_min}"},
 {"id": "dd_module_nb_partner_same_sign", "level": ["dd", "xmodule"], "stage": "xref", "source": "xref:effects",
  "function": "tahoemap.xref_parts.effects.flag_effects",
  "rule": "exists e with (F8 or F9 at (dd, e)) or (F11 and (F8 or F9) at (e, dd)), sign(zm[e]) == sign(zm[dd]) != 0, abs(zm[e]) >= {partner_z_abs_min}",
  "definition": "the tables rule of dd_gene_nb_partner_same_sign applied to the module's pooled z zm (xref/effects/module_drugdoses.parquet DD_z): a drug-dose in a touching pair whose pair flag is set moves the module with the same sign at abs z of at least partner_z_abs_min",
  "inputs": ["xref/effects/module_drugdoses.parquet:DD_z", "tables/flags/nb_touching_higher_doses_below.npy",
             "tables/flags/nb_touching_no_higher_dose_lower_below.npy", "tables/flags/nb_touching_partner_doses_below.npy"],
  "thresholds": {"partner_z_abs_min": {"value": 2.0, "option": null, "unit": "z", "definition": "smallest absolute partner z"}},
  "fields": {}, "template": "a touching drug-dose with a set pair flag moves the module the same way at abs(z) >= {partner_z_abs_min}"},
 {"id": "module_xref_covariate_abs_r_ge", "level": ["module", "xmodule"], "stage": "xref", "source": "xref:effects",
  "function": "tahoemap.xref_parts.effects.flag_effects",
  "rule": "min(abs(r), abs(rho)) >= {min_abs_r}",
  "definition": "the graph module's pooled z over drug-doses and the xref module's pooled lfc have Pearson r and Spearman rho both at least min_abs_r in absolute value (xref/effects/module_covariates.parquet; NaN: not set)",
  "inputs": ["xref/effects/module_covariates.parquet:r", "xref/effects/module_covariates.parquet:rho"],
  "thresholds": {"min_abs_r": {"value": 0.3, "option": null, "unit": "correlation", "definition": "smallest absolute r and rho"}},
  "fields": {"r": {"dtype": "float32", "definition": "Pearson r"}, "rho": {"dtype": "float32", "definition": "Spearman rho"},
             "n_dd": {"dtype": "int32", "definition": "drug-doses used"}, "null_max_r": {"dtype": "float32", "definition": "permutation null quantile of the largest r over modules"}},
  "template": "r {r:+.2f}, rank r {rho:+.2f} over {n_dd} drug-doses (null {null_max_r:.2f}); flag rule min(abs r, abs rho) >= {min_abs_r}"}
]}
```
The remaining entries follow the same format (definition = the rule in words with the columns of 4.3 / 5.6;
`inputs` = those columns; `option` null for every threshold):

| id | level | function | source | rule | thresholds | fields | template |
|---|---|---|---|---|---|---|---|
| `pair_within_bp` | gene, gene_b | flag_pairs | xref:crossref | `same_chrom and distance_bp <= {max_bp}` at gene_pairs rows | max_bp 50,000 (bp) | distance_bp int64 | `{distance_bp} bp apart on one chromosome; flag rule <= {max_bp}` |
| `pair_same_strand_within_bp_cpm_ratio_ge` | gene, gene_b | flag_pairs | xref:crossref | `same_strand and distance_bp <= {max_bp} and cpm_ratio_5p >= {min_ratio} and not five_prime_tied` | max_bp 20,000; min_ratio 8.0 | distance_bp int64, cpm_ratio_5p float32, five_prime_col int32 | `same strand, {distance_bp} bp apart, 5' token {five_prime_col} pooled CPM ratio {cpm_ratio_5p:.1f}; flag rule <= {max_bp} bp and ratio >= {min_ratio}` |
| `pair_paralogue_identity_ge` | gene, gene_b | flag_pairs | xref:crossref | `paralogue_identity_max >= {min_identity}` | min_identity 95.0 (percent) | paralogue_identity_max float32 | `Compara paralogue identity {paralogue_identity_max:.1f} %; flag rule >= {min_identity}` |
| `pair_pseudogene_or_readthrough_name_rule` | gene, gene_b | flag_pairs | suite_list:name_rules | `pseudogene_name_rule > 0 or pseudogene_one_digit_stem or readthrough_name_rule` (gene_pairs joined with suite_name_rule_gene_pairs; only with `--with-suite-lists`, OBJECTIVITY-15) | - | pseudogene_name_rule int8 | `HGNC name rule code {pseudogene_name_rule} (0: read-through rule only)` |
| `pair_shares_set_with_n_present_le` | gene, gene_b | flag_pairs | xref:crossref | `n_shared_sets > 0 and min_shared_set_n_present <= {max_n_present}` | max_n_present 300 (tokens) | n_shared_sets int16, min_shared_set_n_present int32 | `{n_shared_sets} shared gene sets, smallest with {min_shared_set_n_present} tokens; flag rule <= {max_n_present}` |
| `pair_string_score_ge` | gene, gene_b | flag_pairs | xref:crossref | `string_score >= {min_score}` | min_score 700 (combined_score) | string_score int16 | `STRING combined_score {string_score}; flag rule >= {min_score}` |
| `drug_targets_disjoint` | drug | flag_drugs | xref:crossref | `n_tahoe > 0 and n_chembl_human > 0 and n_targets_both == 0` | - | n_tahoe_only, n_chembl_only int16 | `{n_tahoe_only} Tahoe and {n_chembl_only} ChEMBL human targets, none in both` |
| `drug_targets_disjoint_shared_hgnc_group` | drug | flag_drugs | xref:crossref | `drug_targets_disjoint and n_shared_hgnc_groups > 0` | - | n_shared_hgnc_groups int16 | `target sets disjoint; {n_shared_hgnc_groups} HGNC groups hold targets of both` |
| `drug_targets_partial_overlap` | drug | flag_drugs | xref:crossref | `n_targets_both > 0 and n_tahoe_only > 0 and n_chembl_only > 0` | - | n_targets_both, n_tahoe_only, n_chembl_only int16 | `{n_targets_both} targets in both, {n_tahoe_only} only Tahoe, {n_chembl_only} only ChEMBL` |
| `drug_chembl_targets_strict_superset` | drug | flag_drugs | xref:crossref | `n_targets_both > 0 and n_tahoe_only == 0 and n_chembl_only > 0` | - | n_targets_both, n_chembl_only int16 | `every Tahoe target in ChEMBL's set; {n_chembl_only} further ChEMBL targets` |
| `drug_tahoe_targets_strict_superset` | drug | flag_drugs | xref:crossref | `n_targets_both > 0 and n_chembl_only == 0 and n_tahoe_only > 0` | - | n_targets_both, n_tahoe_only int16 | `every ChEMBL human target in Tahoe's set; {n_tahoe_only} further Tahoe targets` |
| `drug_targets_only_chembl` | drug | flag_drugs | xref:crossref | `n_tahoe == 0 and n_chembl_human > 0` | - | n_chembl_only int16 | `no Tahoe target; {n_chembl_only} ChEMBL human targets` |
| `drug_targets_only_tahoe` | drug | flag_drugs | xref:crossref | `n_tahoe > 0 and n_chembl_human == 0` | - | n_tahoe_only int16 | `{n_tahoe_only} Tahoe targets; no ChEMBL human target` |
| `dd_pair_same_bracket_base_cos_lt_nsig_ge` | dd, dd_b | flag_pairs | suite_list:name_rules | (suite_drug_pairs; only with `--with-suite-lists`) `same_name_without_bracket_suffix and not same_drug and same_conc and min(n_sig_a, n_sig_b) >= {min_sig} and cos_pooled < {max_cos}` | min_sig 100 (tokens); max_cos 0.3 | n_sig_a, n_sig_b int32, cos_pooled float32 | `{n_sig_a} and {n_sig_b} called tokens, pooled cosine {cos_pooled:.2f}; flag rule both >= {min_sig}, cosine < {max_cos}` |
| `dd_pair_same_bracket_base_nsig_ratio_ge` | dd, dd_b | flag_pairs | suite_list:name_rules | (suite_drug_pairs; only with `--with-suite-lists`) `same_name_without_bracket_suffix and not same_drug and same_conc and nsig_ratio >= {min_ratio} and max(n_sig_a, n_sig_b) >= {max_sig_min}` | min_ratio 10.0; max_sig_min 30 | n_sig_a, n_sig_b int32, nsig_ratio float32 | `{n_sig_a} and {n_sig_b} called tokens, ratio {nsig_ratio:.1f}; flag rule ratio >= {min_ratio}, larger >= {max_sig_min}` |
| `dd_pair_same_tahoe_moa_fine` | dd, dd_b | flag_pairs | xref:crossref | `not same_drug and same_tahoe_moa_fine` | - | - | `same Tahoe moa-fine text, different drugs` |
| `dd_pair_shared_tahoe_target` | dd, dd_b | flag_pairs | xref:crossref | `not same_drug and n_shared_tahoe_targets >= 1` | - | n_shared_tahoe_targets int16 | `{n_shared_tahoe_targets} shared Tahoe targets, different drugs` |
| `dd_pair_shared_chembl_target` | dd, dd_b | flag_pairs | xref:crossref | `not same_drug and n_shared_chembl_human_targets >= 1` | - | n_shared_chembl_human_targets int16 | `{n_shared_chembl_human_targets} shared ChEMBL human targets, different drugs` |
| `dt_gene_is_class_target` | dt_test, gene | flag_tests | xref:crossref | `col in target_cols of the test's class` | - | - | `the token is a target of the class` |
| `dd_suite_class_translation` | dd | flag_drugs | suite_list:drug_classes | the drug of the drug-dose is a member of a class whose `effect` is "translation" | - | - | `drug in a suite-list class with effect translation` |
| `dd_gene_suite_class_translation_lfc_gt_0` | dd, gene | flag_drugs | suite_list:drug_classes | `dd_suite_class_translation and DD_lfc > 0` | - | - | `drug in a suite-list class with effect translation; pooled lfc > 0` |
| `dd_pair_shared_suite_class` | dd, dd_b | flag_pairs | suite_list:drug_classes | not same_drug and the drugs share a suite class | - | n_shared_classes int16 | `{n_shared_classes} shared suite-list classes, different drugs` |
| `drug_suite_both_tubulin_rules` | drug | flag_drugs | suite_list:drug_classes | `both_tubulin_rules` | - | - | `both tubulin rules of the suite list hit the drug` |
| `drug_suite_moa_classes_disjoint` | drug | flag_drugs | suite_list:drug_classes | the classes `tahoe_moa_classes` gives for the Tahoe moa-fine text and the drug's suite classes are both non-empty and disjoint | - | n_moa_classes, n_suite_classes int16 | `{n_moa_classes} classes from the Tahoe text, {n_suite_classes} suite classes, none in both` |
| `drug_suite_targets_linked` | drug | flag_drugs | suite_list:drug_classes | a `linked_targets` pair has one target in each source's set | - | n_linked_pairs int16 | `{n_linked_pairs} suite-list linked target pairs between the two sets` |
| `gene_symbol_matches_noise_rna_pattern` | gene | flag_effects | suite_list:name_patterns | a Tahoe symbol of the token matches `name_patterns.noise_rna` | - | - | `symbol matches the suite-list noise RNA name pattern` |

Storage: (gene, gene_b) levels are sparse records keyed `col`, `gene_b` (contract change CS6 of 30-space.md);
(dd, gene) masks dense (70,991,116 positions); (dd, dd_b) dense 1,281,424; (dt_test, gene) dense while n_tests x G
<= 268,435,456 (4,280 tests), sparse beyond; drug, dd, gene, (dd, xmodule), (module, xmodule) dense. Suite flags are
computed only with `--with-suite-lists` (absent otherwise; `flags_in_outputs` sees no suite id). `docs/flags/xref.md`
= `flags.doc_markdown("xref")`.

---------------------------------------------------------------------------------------------------------------------

## 8. Schema parts, legacy units, deprecated names, requests

### 8.1 `tahoemap/schema_parts/reference.py` (round 3)
`PACKAGE = "reference"`; `FILESPECS` (2.5, the legacy units of 2.6 with `legacy: <readers>` definitions, the download
spec); `PARAMS` (2.3); `COMMANDS = [Command("sources", ...)]` (2.8); `LABEL_RULES` (the reference rules of 1.2);
`LEGACY_MODULES = ()`. Imports only `tahoemap.schema` and `tahoemap.xref_registry`.

### 8.2 `tahoemap/schema_parts/xref.py` (round 5)
`PACKAGE = "xref"`; `FILESPECS` (4.3, 5.6, `xref/info.json`, `xref/README.md` text_rule exact); `AXES` (`xmodule`,
`dt_test`; `drug` is the contract's axis, 5.4, and is not declared again); `ENTITIES` (`xmodule`,
`dt_class`, `dt_test`); `PARAMS` (3.3);
`XREF_PARTS = [XrefPart("effects", "xref", "tahoemap.xref_parts.effects", 1, reads=(...3.2...), writes=("xref/effects/*",),
options=("with_suite_lists", "with_tahoe_de", "memory_gb")), XrefPart("crossref", "xref", "tahoemap.xref_parts.crossref",
2, reads=(...), writes=("xref/crossref/*",), options=("with_suite_lists", "memory_gb"))]`; `XREF_USES = [XrefUse(
"tahoemap.xref_parts.effects", ...), XrefUse("tahoemap.xref_parts.crossref", ...), XrefUse("tahoemap.mechanisms",
("reference/*", "data:drug_classes.json"))]`; `LABEL_RULES` (the xref rules of 1.2); `LEGACY_MODULES =
("tahoemap.mechanisms_legacy",)`.

### 8.3 Deprecated names
`mechanisms`: 6.3. `reference` keeps every name another module or test imports, with its e1e107c meaning:
`COMPARA` (relations until round 4), `COMPARA_KEEP`, `PROGRESS_STEP`, `_Req`, `_compara_stream`, `_fetch`,
`fetch_chembl`, `log`, `urlopen`, `_retry`, `time` (tests/test_fix_back, tests/test_windows: integration), `read_hgnc`
(tests/test_mechanisms until round 5), `tahoe_drugs` (tests/test_fix_back; it now reads the key tables and the
metadata files of 2.2) and `run`. They are real module attributes (not served by `__getattr__`), listed in
`reference.DEPRECATED` only where the meaning changed: `{"tahoe_genes": "integration", "tahoe_drugs":
"integration"}`.

### 8.4 Legacy units
`reference`: 2.6. `xref`: none (the stage is new). Tables' legacy units holding xref values (`cc_share` NaN, role
xref) stay tables'; the vault, map, lookups and explorer read the xref files once converted (9.2 of this spec).

### 8.5 e1e107c units not written
`reference/drug_annotations.parquet` columns `annotation_status`, `annotation_alert`, `annotation_note` and
`reference/drug_mechanisms.parquet` `direction` hold "" (prose and derived direction: A5, TABLES-117, -123, -128);
`reference/drug_classes.parquet` holds no row by default (classes only from xref with the option; VALIDATE-REFERENCE-110);
`reference/sources.json` e1e107c prose status texts are one word plus `error`.

### 8.6 Requests (files `plan/requests/<from>--<n>.md`)
| file | to (owner) | round | change | items | test |
|---|---|---|---|---|---|
| `reference--1.md` | tables (`tests/retire/tables.txt`) | 3 | the blocks broken by tables C2 that test xref content get retire lines with replacements in test_xref (pending until round 5): `checks::(l) Tahoe and ChEMBL annotations side by side, mechanism classes (offline fixture: 93 of 94 drugs matched)` -> `test_xref::drug_annotation_view`; `checks::(n) drugdoses carries the drug's chembl_mechanisms and annotation_alert (= tables/drugs by drug), documented; the validation README's words for the top-dose tier` -> `test_xref::dd_annotation_flags`; `test_fix_back::f2` and `test_fix_back::per_line_rise` -> `test_xref::translation_flags` (if they fail on tables' output) | TESTS-64, -65, -112 | run_tests: RETIRED_PENDING in rounds 3-4, RETIRED from round 5 |
| `reference--2.md` | harness (`tests/test_scale.py`, `tests/fixtures/reference_cache/README.md`) | 3 | test_scale passes `--offline --reference-cache tests/fixtures/reference_cache` when `reference` is among the stages; the fixture folder gains a README stating how the GTF was cut (its 5 header lines and the 295 gene records of the panel genes taken from the Ensembl 112 GTF, with their transcript and CDS rows) and that `chembl_drugs.json` is the snapshot of the 94 synthetic drugs | TESTS-234, VALIDATE-REFERENCE-142 | `test_scale --stages reference` runs offline |
| `reference--3.md` | - | - | deleted as a duplicate (FEASIBILITY-9): the contract text of `tahoe` (contract 7.3) already takes the download include list from `python -m tahoemap sources --list`, the disk message from `common.disk_need`, and `--with-tahoe-de` adds the DE table's include | CORE-143 | `tahoe download --dry-run` prints the includes of `sources --list` (contract test) |
| `xref--1.md` | core (`tahoemap/atlas_core.py`) | - | STATUS: applied (spec input), 10-core.md 3.12: `token_set_need(dims, n_sets, memory_gb) -> dict[str, int]`, the holds of `token_set_effects`; no amendment | CORE-61, lesson (memory of every call) | `test_core_rules::token_set_need_bound`; `test_scale --stages xref`: mem_need within the scale rule |
| `xref--2.md` | xref (round-5 amendment) | 5 | `PAIR_SOURCES` adds comparisons' gene-pair table (`comparisons/level_pairs.parquet`, keys of 40-comparisons.md) once both packages have landed | SPACE-60 | gene_pairs `in_pair_source` bit 1 set for those rows |
| `xref--3.md` | docs (`README.md`, `docs/DESIGN.md`) | 5 | README.md:232-239, :405, :407 and docs/DESIGN.md:98-124, :421-422: the class and annotation-comparison text is replaced by one paragraph pointing to `docs/xref.md`: Tahoe and ChEMBL annotations are xref tables after the numbers; `control_sets.json` and `drug_classes.json` are suite lists read only with `--with-suite-lists`; the annotation comparison is flag ids | REVIEW-DATA-DOCS-181, -205, -359, -371 | `test_docs` scan: no class wording outside the pointer paragraph |
| `reference--final.md` | reference (round 9) | 3 | delete the legacy units of 2.6, `EMPTY_RULES`, `_write_legacy_drug_files`, `run`, `reference.DEPRECATED` names | - | integration: zero `legacy:` units |
| `xref--final.md` | xref (round 9) | 5 | delete `tahoemap/mechanisms_legacy.py`, `mechanisms.DEPRECATED` and `__getattr__`, the `verb` / `why` fields of `drug_classes.json`, the keys of `control_sets.json` read only by legacy modules | REVIEW-DATA-DOCS-150 | `deprecated_unused`, `legacy_inventory` in integration mode |

Received as spec input (no amendment; FEASIBILITY-9): `validate-genotype--1` (`xref/effects/cc_pred_W0.npy`, 4.3,
`test_xref::cc_pred_w0`).

Answer to the spec input of 40-comparisons.md 9.3 (xref): `mechanisms.SALT_WORDS` and `mechanisms.molecule_key` stay
importable until explorer-app (6.3). The drug-target table groups drugs, not lines, so it does not call
`comparisons.test_groups` (a test of line groups); it uses the e1e107c top-j statistic on the drug-dose z (5.4,
DIRECTION-90). Its classes come from the Tahoe and ChEMBL records (source annotations, written by default as D2
requires); suite-list classes, control lists and the translation class are added only with `--with-suite-lists`.
Tests of control lists on genotype line groups belong to the genotype part (validate-genotype), which reads
`xref/effects/list_members.parquet`.

Spec inputs for later packages (no amendment): validate-genotype reads `list_members`, `modules`,
`read_sharing_pairs`, `gene_set_members`, `crossref/drugs` (`salt_words_removed`, `chembl_parent`), `drug_pairs`
(`same_molecule`), `line_controls` through `xref_registry.read`; vault, map, lookups, explorer-data and
surfaces-base read gene identity from `reference/genes.parquet`, drug annotations from `xref/crossref/drugs.parquet` /
`dds.parquet`, pair cross-references from `xref/crossref/gene_pairs.parquet` and flags by id, and find drugs by
`mechanisms.drug_name_keys` (LOOKUPS-EXPLORER-109).

### 8.7 Surface parts (FEASIBILITY-3; contract 6.2)
- `tahoemap/surface_parts/reference.py` (package reference, round 3): `SECTIONS = {"X1": section_x1}`, where
  `section_x1(out: str, key: int, opts: dict) -> surfaces.Section` builds dossier section X1 of 70-surfaces 2.2 from
  `reference/genes.parquet` (the row of token `key`, columns in FileSpec order) through `xref_registry.read`.
- `tahoemap/surface_parts/xref.py` (package xref, round 5): `SECTIONS` for X2, X3, X5, X6 and X7 of 70-surfaces
  2.2-2.4, each built from the xref files that section names (`xref/effects/genes.parquet`,
  `xref/crossref/gene_pairs.parquet`, `drugs.parquet`, `dds.parquet`, `drug_pairs.parquet`,
  `drug_target_comparisons.parquet`, and `suite_*` files only when they exist) through `xref_registry.read`, rows in
  the declared order and cap of 70-surfaces.
- Both modules import only `tahoemap.surfaces` (for `Section`), `tahoemap.xref_registry`, `tahoemap.flags` and
  `tahoemap.schema`; surfaces-base uses a part when its module exists, else its legacy reader (contract 6.2).
- Tests: `test_reference::dossier_sections` and `test_xref::dossier_sections` (each section built from the seed-0
  fixture OUT equals the rows of its source file in the declared order and cap).

---------------------------------------------------------------------------------------------------------------------

## 9. Analysis description (text of `docs/reference.md` and `docs/xref.md`; definitions and numbers only)

**Where cross-references enter.** The numeric stages (build to comparisons) use counts and the experimental design
only. Public annotation, drug annotation, published gene lists and lists compiled for this suite enter afterwards,
in two stages: `reference` reads the source files and records which Tahoe token or drug each source record matches,
and `xref` joins those records to the finished numbers. Neither stage changes a number of an earlier stage, and no
earlier stage reads their files. Every column holding source text or a value computed from it has the role `xref` in
the README tables; every column whose value depends on a name rule names that rule.

**reference: one row per token and per drug.** `reference/genes.parquet` has one row for every gene token of Tahoe's
gene metadata (62,713), tokens without reads included. For each token it lists the HGNC record found by the first of
four steps that gives one (Ensembl id, approved symbol, a previous symbol of exactly one record, an alias of exactly
one record), the step used, and how many tokens share that record; Ensembl GTF coordinates with the step that found
the GTF row and the number of candidate rows; the UniProt entry with every matching accession; NCBI GeneIDs and the
NCBI summary as given. Shortened texts (`function`) sit beside the full source text (`function_full`). Every source
table is also written whole: every GTF gene row, every gene-set member with the tokens its symbol reaches, every STRING
protein and link with its combined_score (0-1000), every Compara paralogue pair with both identities, every ChEMBL
candidate of every drug with the route that found it. No size, score or chromosome cut removes a record; readers apply
cuts and state them. `reference/drugs.parquet` has one row per drug of the design with Tahoe's drug metadata as given
(differing rows of one drug are kept, joined with " || "), the name-rule keys and the ChEMBL parent chosen by a fixed
route order. The metadata column 'gpt-notes-approval' is not read; `reference/sources.json` records this, and the URL,
status, size, sha256 and release of every source.

**Matching rules.** A Tahoe symbol reaches every token that carries it; a published symbol also reaches the tokens
matched to the HGNC record that has it as approved symbol, or as the previous symbol of one record only. Drug labels
reach ChEMBL by structure (PubChem CID to InChIKey) and by four name rules (the label; the label without a trailing
bracketed group; a cation written first; trailing salt words removed), each also with Greek letters spelt out. Every
match is kept with the rule that made it; where several records match, the row shows the count and a flag.

**xref effects.** The S-phase and G2/M-phase lists of Tirosh et al. (2016), with later HGNC symbols recorded as
additions, are summed into module columns by the same per-column computation core applies to a single token
(`atlas_core.token_set_effects`). For every token the pooled lfc over drug-doses is regressed on the two modules' pooled
lfc (one Huber reweighting at CC_HUBER robust SDs; every drug-dose with values, no flag selects rows); the slopes are
written whenever the 3 x 3 system is solvable, with the number of drug-doses used and the condition number. At every
drug-dose the predicted part `pred = S x slope_S + G x slope_G` uses slopes fitted without that drug-dose, and
`cc_share = min(abs(pred) / abs(lfc), 1)` when pred and lfc have one sign (0 otherwise). The uncorrected pooled lfc
(`DD_lfc_W0`) gives the same columns with suffix `_W0`. `corr_with_s` / `corr_with_g2m` are Pearson r over
non-vehicle wells between the token's well values and the module's. The graph modules' pooled z is correlated with
each xref module over drug-doses, with a permutation null of COV_PERM draws.

**xref crossref.** Each gene pair of the relations table is written once with both tokens' coordinates (columns of the
lower key first, swapped with the pair), the distance between the two genes, which token is 5' on a shared strand,
the pooled CPM ratio, every shared gene set, the STRING score, Compara identity and the HGNC name rules for
pseudogenes and read-through genes. Each drug carries Tahoe's annotation and ChEMBL's records side by side: the target
sets of both sources (human targets for the comparison; every organism listed), their counts in both, only one, and
shared HGNC groups. Each ordered pair of drug-doses carries whether the drugs share a label without bracket suffix, a
ChEMBL parent, a Tahoe moa-fine text or targets, their called-token counts and the pooled cosine.

**Drug-target comparisons (D2).** A class is a (source, action text, target symbol) triple from Tahoe's targets and
moa-fine text or from a ChEMBL record of a single protein, protein family or chimeric protein target; its members are
drugs of the design. For each class, direction (up, down) and token, each drug's value is the largest z (up) or -z
(down) over its drug-doses; drugs are ranked over the screen (ties at the largest rank); for j = 2..N the
hypergeometric tail of finding j members among the top m_j drugs is computed, the smallest is kept, and p = min(1,
(N - 1) x that tail). BH q is computed over every finite p of the table. Every (class, direction, token) row is
written; the class's own target tokens carry the flag `dt_gene_is_class_target`. The table holds counts, p and q; it
holds no sign, grade or reading.

**Suite lists.** `tahoemap/data/control_sets.json` and `tahoemap/data/drug_classes.json` were compiled for this suite
and are not published lists. They are read only with `--with-suite-lists`; every file and flag from them is labelled
`suite list` and has source `suite_list:<list>`. Without the option no such file or flag exists.

**Flags.** Reference and xref flags (`docs/flags/reference.md`, `docs/flags/xref.md`) mark rule results on these
tables (several records for one token, two drugs sharing a label without bracket suffix with a low pooled cosine,
genes within 50 kb, cell-cycle share at most 0.5). They change no value.

**Memory and disk at full size** (from `need`): reference 0.47 GB memory, 0.24 GB output, 0.25 GB downloads when not
cached; xref 0.61 GB memory, 2.5 GB output (drug-target table bound 1.6 GB), 1.0 GB temporary.

---------------------------------------------------------------------------------------------------------------------

## 10. Tests and acceptance

### 10.1 `tests/test_reference.py` (`TEST = {"package": "reference", "kind": "unit", "required": "land"}`; an output part on the fixture run with `kind = "output"`)
| check | what it shows |
|---|---|
| `fetch_atomic` | a fake server: `.part` replaced, sidecar via `write_json` with `sha256`; an interrupted stream leaves the old file and no sidecar change (VALIDATE-REFERENCE-137, -141) |
| `gtf_cache_digest` | the parsed GTF cache is reused only when size and sha256 match (VALIDATE-REFERENCE-147) |
| `compara_blocks` | the stream writes the gzip cache in COMPARA_BLOCK_ROWS blocks, logs every PROGRESS_STEP bytes, keeps every homology type of a pair (VALIDATE-REFERENCE-134, -135; replaces `test_fix_back::compara_progress`) |
| `chembl_requests_logged` | each ChEMBL request is logged (replaces `test_fix_back::chembl_progress`) |
| `chembl_without_pubchem_failed` | status `failed`, `error` "PubChem not reached"; `cli.reference_missing` lists chembl (replaces `test_fix_back::pubchem_failed`) |
| `metadata_absent` | metadata file absent: drugs.parquet DR rows, metadata columns "", `tahoe_annotation.status` absent (replaces `test_fix_back::tahoe_fallback`) |
| `no_gpt_column` | the column name appears in no output except `sources.json` `columns_not_read` (CORE-26, VALIDATE-REFERENCE-112) |
| `every_token` | genes.parquet has G rows, zero-read tokens included, keyed by col (VALIDATE-REFERENCE-114) |
| `hgnc_steps_many_to_one` | toy HGNC: two tokens reach one record (`hgnc_record_n_tokens` 2, flag set); a token with two Ensembl ids reaching two records (`n_hgnc_records` 2); steps 2 and 3 only for unique symbols (VALIDATE-REFERENCE-115, -117, -118) |
| `coords_steps` | toy GTF: steps 0-3, lowest gene_id chosen, PAR-style duplicate gene ids counted, non-primary chromosomes kept (VALIDATE-REFERENCE-119, -120) |
| `uniprot_entrez_all` | every accession and GeneID kept; full texts equal the source (VALIDATE-REFERENCE-121..125) |
| `sets_every_member` | every set and member written, unplaced members rows, skipped HGNC group records counted with ids (VALIDATE-REFERENCE-127..129) |
| `string_every_link` | every link written with the max score of its two lines; proteins placed by gene id, else name (VALIDATE-REFERENCE-130..133) |
| `chembl_candidates_all` | every candidate kept with route and rule; a structure/name disagreement keeps the structure parent and sets the flag; references all kept with n_refs (TABLES-119, -120, VALIDATE-REFERENCE-138, -140) |
| `metadata_variants` | two differing metadata rows of one drug: both in drug_metadata_variants, " || " join, flag (VALIDATE-REFERENCE-113) |
| `empty_on_failure` | a failed source writes its tables empty with their schema and keeps nothing stale (VALIDATE-REFERENCE-136) |
| `name_rules` | the four drug name rules and Greek spelling on fixed strings (the e1e107c `molecule_key` cases) |
| `sources_list` | `sources --list` prints `data/*.parquet`, the four metadata files and the DE include, one per line (CORE-143) |
| `legacy_units` | the legacy files have the e1e107c columns and dtypes; drug files hold no class row and empty prose columns |
| `need_formula` | `need(REAL_DIMS)` equals 2.7 (0.47 GB memory) |
| `legacy_writers` | `reference.LEGACY_WRITERS == ("_write_legacy_drug_files",)`; `deprecated_unused` passes with `mechanisms.assign_classes` used only inside it (FEASIBILITY-8) |
| `dossier_sections` | 8.7 (section X1) |
| output part | on the fixture run: 2.5 files exist with declared rows; `gtf_genes` 295 rows; the offline fixture's sources other than GTF and ChEMBL are `offline` and their tables empty |

### 10.2 `tests/test_xref.py` (`TEST = {"package": "xref", "kind": "unit", "required": "land"}`, output part `kind = "output"`)
| check | what it shows |
|---|---|
| `lists_equal_e1e107c` | the published lists plus additions equal the e1e107c `S_GENES` (44) and `G2M_GENES` (56) (CORE-21) |
| `members_every_match` | toy reference tables: a listed symbol reaching two tokens keeps both; previous-symbol step only when unique (VALIDATE-REFERENCE-07) |
| `module_columns_via_core` | module arrays equal `token_set_effects` output for the same sets (CORE-61) |
| `cc_fit_flag_free` | slopes on a toy screen equal a direct weighted solve over every drug-dose with values; changing every flag file changes no cc value (TABLES-12) |
| `cc_uncapped` | 3 drug-doses with values give slopes and `cc_n_fit` 3; a singular design gives NaN with `cc_solved` False (TABLES-13) |
| `loo_equals_refit` | Sherman-Morrison leave-one-out equals a weighted refit without the row within 1e-6 |
| `share_rule` | the share cases of 4.2.3 step 5 (signs, zero, NaN) |
| `corr_with_w2` | `corr_with_s` equals Pearson on W2 over non-vehicle wells within 1e-6 (TABLES-59) |
| `module_covariates_null` | the null uses `label_free_seed("xref.module_covariates", ...)`; identical under permuted labels (SPACE-104) |
| `pairs_unordered` | each relations pair once; sided columns swap with the pair under a token permutation (SPACE-60) |
| `distance_and_five_prime` | toy coordinates: overlap 0, gap, minus strand, equal starts marked tied (SPACE-61) |
| `string_and_sets` | the max STRING score over protein pairs; every shared set, sizes as numbers (SPACE-63, -64) |
| `read_sharing_rules` | toy HGNC symbols for pseudogene rules 1 and 3 (default) and, with the option, rule 2 and the read-through rule in `suite_name_rule_gene_pairs` only; every match kept (SPACE-74, -75; OBJECTIVITY-15) |
| `cc_pred_w0` | `cc_pred_W0.npy` equals step 4 of 4.2.3 run on `DD_lfc_W0` within 1e-6 on the fixture; shape (D, G) float32; read by validate-genotype (COMPLETENESS-4) |
| `suite_rules_listed` | `reference/sources.json["suite_rules"]` lists every default-on matching rule of 1.2 with its value verbatim and an e1e107c source line; no `suite_list:name_rules` unit or flag without the option (OBJECTIVITY-15) |
| `dossier_sections` | 8.7 |
| `drug_annotation_view` | crossref/drugs: Tahoe columns verbatim, ChEMBL parent for 93 of the 94 fixture drugs (the e1e107c count; reported if the new route order reaches the 94th), target counts, no prose column (replaces `checks::(l)`; TESTS-64) |
| `dd_annotation_flags` | crossref/dds has the drug's columns per drug-dose; comparison results as flag ids only (replaces `checks::(n)`; TESTS-65) |
| `target_comparison_columns` | toy drug: Tahoe {A, B}, ChEMBL human {B, C}, non-human {D}: n_targets_both 1, only 1 / 1, n_nonhuman 1, flags `drug_targets_partial_overlap` (TESTS-86, TABLES-128, -135) |
| `moa_unknown_counted` | a ChEMBL record with text "Unknown" stays as given and is counted in `n_chembl_records_moa_unknown` (replaces `test_fix_back::unknown_mechanism`; TABLES-129) |
| `drug_target_topj` | toy screen: p equals `hypergeom.sf` top-j by hand; ties by drug_rank and `m_tied`; every (test, token) row; N = 1 gives NaN p; BH equals the e1e107c `_bh` on the finite p (DIRECTION-90..97) |
| `bh_blocked_equals_full` | the sorted-copy BH equals a full in-memory BH on 10^6 p values |
| `salt_pairs` | with the option: two labels differing by a bracketed suffix give the two dd-pair flags from n_sig and cosine; without it neither flag nor `suite_drug_pairs.parquet` exists (SPACE-38, -39; OBJECTIVITY-15) |
| `name_rules_listed` | every unit with a name-rule dependence names a registered `LabelRule` (TESTS-88) |
| `suite_off` | no file of `when = with_suite_lists`, no suite flag id, `suite_rules(opts)` None without the option (TABLES-115, -121, REVIEW-DATA-DOCS-148..154) |
| `suite_classes_fixture` | with the option on the fixture: class memberships with routes, both tubulin memberships kept with the flag, not-members as notes, the e1e107c member lists of the nine classes of `test_mechanisms.REAL` reported (TESTS-85) |
| `translation_flags` | with the option: the dd flag on every drug-dose of the translation class; the (dd, gene) flag exactly where lfc > 0; absent without the option (TESTS-56, -112) |
| `legacy_readers` | every name of 6.3 imports; `drug_classes(out)` on a run without `reference/` returns an empty frame and logs the reason (TABLES-132) |
| `cache_keys_normcase` | two spellings of one folder give one cache entry (TABLES-133) |
| `drug_name_keys` | keys of fixed labels (LOOKUPS-EXPLORER-109) |
| `need_formula` | `need(REAL_DIMS)` equals 4.4 and 5.7 |
| output part | on the fixture run: every FileSpec of 4.3 and 5.6 present (suite files only with the option); gene_pairs rows = distinct unordered relations pairs; drug_pairs D(D-1); test rows n_tests x G |

### 10.3 Acceptance commands and expected results
**reference (round 3)**
1. `python3 tests/test_contract.py --static`: no FAIL; reference converted (CONTRACT 2.0.0); the reference part and
   flag part valid; `docs/flags/reference.md` equal to `flags.doc_markdown("reference")`; `imports_resolve` passes for
   the names of 8.3 (relations.py:`COMPARA`, tests/test_fix_back, tests/test_windows, tests/test_mechanisms).
2. `python3 tests/run_tests.py --seed 0`: no FAIL; the entries of 12.1 RETIRED (or RETIRED_PENDING naming xref);
   legacy readers of 2.6 run on the converted output.
3. `python3 tests/test_reference.py`: every check of 10.1 PASS.
4. Fixture run numbers: genes rows = G of the synthetic data; drugs rows = DR (94); gtf_genes 295; ChEMBL parent for
   93 of 94 drugs (reported); sources hgnc, uniprot, ncbi, reactome, hallmark, string_links, string_info, compara
   `offline` with empty tables.
5. `python3 tests/test_invariance.py --to reference --variants R,N,K,P,D,S,X,chunks:min,chunks:7`: `Report.ok()`. R:
   key, label, design and statistic units SAME after mapping; xref units SAME or XREF_LABEL (counted); N, K:
   differences only in units with a `label_rule` (RULE), which includes the GTF name step, the drug name rules and
   `symbol_tokens`; P: SAME (keys mapped; source-record tables keep their source order; metadata variants ordered
   by tuple); D, S, chunks: SAME; X: schema_complete only.
6. `python3 tests/test_inert.py --to reference --modes blank,random:1,extreme,min_cells`: only `reference/flags/*`
   and the `flag_ids` columns differ; the flag layer changed in blank, random:1 and extreme.
7. `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages reference --genes 62713 --zero-read-tokens 200
   --low-read-tokens 200` (offline fixture cache per request `reference--2`): peak RSS <= 1.10 x mem_need + 0.10 GB,
   mem_need <= 3 x measured + 0.5 GB; output bytes within 10 % + 1 MB of `disk_bytes`; `need(REAL_DIMS)` reported:
   0.47 GB memory, 0.24 GB output, 0.25 GB downloads, 0.08 GB temporary. Offline with the fixture cache `need` uses
   the cached sizes (no STRING or HGNC file: those holds are 0), so the measured run checks the genes-frame and GTF
   holds at full G.
8. Line length, model names (only 'gpt-notes-approval' in `DRUG_META_NOT_READ`), no `BANNED_WORDS` in docstrings,
   registry entries, FileSpec definitions and non-xref units.
9. `docs/reference.md` from section 9; `docs/flags/reference.md` regenerated.

**xref (round 5)**
1. `test_contract.py --static`: `xref`, `mechanisms` and both part modules converted; `mechanisms_legacy` LEGACY; the xref part
   and flag part valid; `xref_uses` covers every reference/ and xref/ path literal; `numeric_tree` unchanged.
2. `run_tests.py --seed 0`: no FAIL; 12.2 entries RETIRED; the entries pending on xref in other retire files RETIRED.
3. `python3 tests/test_xref.py`: every check of 10.2 PASS; also with `--with-suite-lists` for the suite checks.
4. `test_contract` output checks on the fixture run: `xref_writes` (only `xref/` and `stages/xref.json` change),
   `numeric_beside_xref`, `lists_off_on`, `flags_in_outputs`, `schema_complete`, `numeric_clean`.
5. `test_invariance.py --to xref --variants R,N,K,P,D,S,X,chunks:min,chunks:7`: R: xref units XREF_LABEL allowed,
   statistic units of drug_pairs, gene_pairs (`pooled_cpm_*`, `in_pair_source`) SAME; N, K: RULE only on `label_rule`
   units and row_rule tables; P: SAME (gene pairs compared as unordered pairs with sided columns; seeds from sizes);
   D: SAME (the vehicle drug is excluded from nC by `is_vehicle`, mapped); S, chunks: SAME (fixed CC_GENE_BLOCK,
   DT_GENE_BLOCK, PAIR_BLOCK arithmetic); X: schema_complete only.
6. `test_inert.py --to xref --modes blank,random:1,extreme,min_cells`: only flag-role units and flag files differ;
   every xref value unchanged (the cc fit and the drug-target test read no flag).
7. `test_scale.py --stages xref --genes 62713 --zero-read-tokens 200 --low-read-tokens 200`: the scale rule; drug-target
   file within `disk_bound`; temporaries within 10 % + 1 MB of `tmp_bytes`; `need(REAL_DIMS)`: 0.61 GB memory, 2.2 GB
   output (bound 3.1), 1.0 GB temporary.
8. Line length, model names, A5 as for reference.
9. `docs/xref.md` from section 9; `docs/flags/xref.md` regenerated; `xref/README.md` from `schema.readme`.
Expected numbers at REAL_DIMS: effects/genes 62,713 rows; module_drugdoses 2,264 rows (23,772 with the suite lists:
21 modules); module_wells 2,688 (28,224); cc arrays 1,132 x 62,713; crossref/drugs 380; dds 1,132; drug_pairs
1,280,292; gene_pairs between 3,135,650 and 6,271,300 rows (unordered pairs of at most 6,271,300 relations rows);
drug_target_comparisons n_tests x 62,713.

### 10.4 Lessons of brief section 4, as designed in
| lesson | where |
|---|---|
| no whole D x G float64 array; chunk by memory | 4.2.3 (CC_GENE_BLOCK), 5.4 (DT_GENE_BLOCK, ranks int32), 5.1 (PAIR_BLOCK) |
| memory of every call counted | 4.4 (`token_set_effects` hold; request `xref--1`), 2.7 (STRING sort keys and index), 5.7 (BH copy) |
| temporaries separate and removed | 5.4 `.dt_*.tmp` as `tmp:` entries; `finally` removal; `temporaries_left` |
| close memory maps before replace/delete | 1.5, 5.8 |
| atomic writes, sidecars | 2.4.1 (`write_json` sidecars), 2.9 |
| tie-breaks by keys, marked | 1.1; HGNC record by id number; GTF row by gene_id then row; drug-target ties by drug_rank with `m_tied`; five_prime ties marked |
| identical-data tokens | X columns with entity gene map through `tie_rep` (RX-C5) |
| name rules listed so K reports RULE | 1.2 LabelRule table; every rule-dependent unit names its rule |
| xref chrom columns sided with the gene pair | 5.6 PairRule of gene_pairs |
| volatile keys exact names | 1.6 run_fact list |
| registry texts without interpretation words; no label glued to a word | 7 (templates hold numbers and threshold names) |
| `xref/info.json` keeps blocks of parts run earlier | 3.1 |
| no fallback computation with constant lists | 6.1 (`_tables` returns empty frames), 2.2 (no drugdose.csv fallback) |
| model-name grep judged; frequent pushes | 10.3 step 8; the build pushes after every WIP save and landing (protocol 8.1) |

---------------------------------------------------------------------------------------------------------------------

## 11. Dependencies

### 11.1 On earlier packages
- contract (round 1): `common.write_table`, `write_json`, `replace_file`, `remove_file`, `open_array`, `close_memmap`,
  `PartWriter`, `read_rows`, `chunk_size`, `Need`, `disk_need`; `keys.label_free_seed`, `tie_rep`; `flags.*`;
  `schema` dataclasses; `xref_registry` (`XrefPart`, `XrefUse`, `LabelRule`, `read`); cli's `sources` command
  dispatch and `reference_missing`.
- core (round 2): `atlas/effects/keys/*.parquet`, `genes.parquet` (`pooled_cpm`), `wells.parquet`, `drugdoses.parquet`
  (`n_sig_genes`, `conc`, `unit`), `DD_lfc`, `DD_lfc_W0`, `DD_z`, `DD_call`, `W2`; `atlas_core.token_set_effects`;
  `atlas/file_index.json`; `stream.META`; the gene flags `no_reads_in_source`, `gene_pooled_cpm_lt_min`.
- tables (round 3): flags F8, F9, F11 masks (xref effects flag function only).
- space (round 4): `relations/gene_relations.parquet` (`col_a`, `col_b`), `embed/drug_similarity.parquet`
  (`cos_pooled`), `graph/module_pooled_z.npy`, `graph/modules.parquet`, `graph.COV_PERM`, `graph.COV_NULL_Q`; CS2, CS6.
- comparisons (round 5, same round): none at build; `level_pairs.parquet` through request `xref--2` after both land.

### 11.2 What later packages get
validate-genotype (round 6): the tables named in 8.6 and the part slot `genotype` (order 3) of the xref stage;
vault, map, lookups, explorer-data, explorer-app, surfaces-base: the reference and xref files, flags by id, `drug_name_keys`.

### 11.3 Legacy readers verified at land (contract 8.5)
The legacy units of 2.6 keep the e1e107c names and dtypes; their content differs where the e1e107c content was
prose or suite classes (8.5). Legacy validate, vault, html_map, query, explorer and direction read them with their
e1e107c code; a reader failing on the converted output is fixed by keeping the unit it needs, never by editing it.

---------------------------------------------------------------------------------------------------------------------

## 12. Retire files and plants

### 12.1 `tests/retire/reference.txt`
```
test_fix_back::compara_progress	test_reference::compara_blocks	-	TESTS-117, VALIDATE-REFERENCE-135
test_fix_back::chembl_progress	test_reference::chembl_requests_logged	-	TESTS-117
test_fix_back::pubchem_failed	test_reference::chembl_without_pubchem_failed	-	TESTS-117
test_fix_back::tahoe_fallback	test_reference::metadata_absent	-	TESTS-117, VALIDATE-REFERENCE-112
```
Conditional (added by the builder only when the block fails on the converted output; reason in the delivery): blocks
of `tests/checks.py` and `tests/test_mechanisms.py` that read drug classes from `reference/drug_classes.parquet`
(empty by default from round 3) -> `test_xref::suite_classes_fixture`, until `xref` (validation class blocks: until
`validate-genotype`); blocks of the legacy direction drug-target families -> `-`, until `comparisons` (deleted feature).

### 12.2 `tests/retire/xref.txt`
```
test_fix_back::unknown_mechanism	test_xref::moa_unknown_counted	-	TESTS-117, TABLES-129
```
Conditional: `test_surfaces` blocks on annotation text and alerts (TESTS-146) -> `test_xref::drug_annotation_view`,
until `vault` / `map`; `test_explorer_browser` blocks on drug annotation fields and the annotation comparison
(TESTS-180, -190) -> `test_xref::drug_annotation_view`, until `explorer-app`; `test_fix_back::f2`,
`test_fix_back::per_line_rise` -> `test_xref::translation_flags` when tables has not listed them (request
`reference--1`).

### 12.3 `tests/synth_plants/xref.py`
Through the harness plug-in API: (1) S- and G2M-list tokens with a planted cell-cycle shift at three drug-doses (truth:
`dd_cc_module_lfc_abs_gt` set there; slopes positive for the planted followers); (2) a drug class: three drugs whose
metadata `targets` share one symbol, planted to raise one token at their top doses (truth: that class's up test has
the smallest p of its token); (3) two drug labels differing by a bracketed suffix at one dose with planted
dissimilar signatures (truth: `dd_pair_same_bracket_base_cos_lt_nsig_ge`, scored only on a plant run with
`--with-suite-lists`, since the flag has source `suite_list:name_rules`); truth keys by token and drug-dose keys,
never by a name prefix.

---------------------------------------------------------------------------------------------------------------------

## 13. Contract changes (RX-C1 - RX-C10): applied in 01-contract.md

Every change asked by this spec is now contract text (contract revision of the critique round); the pointers:
- RX-C1 (`data/flags/reference.json`, `docs/flags/reference.md`; registry `source` `xref:reference`): C4.2, C7.3.
- RX-C2 (`tahoemap/mechanisms_legacy.py` in `LEGACY_MODULES` of the xref part): C3.5, C3.7, C6.1, C7.3.
- RX-C3 (identifier spans skipped before `BANNED_WORDS`; `SOURCE_IDENTIFIERS`): C1.6, C6.1; checked by
  `test_contract.identifiers`.
- RX-C4 (`FileSpec.row_rule`): C5.1, C5.6.2 step 7.
- RX-C5 (xref columns with an `entity` mapped through the key map and `keys.tie_rep`): C5.6.2.
- RX-C6 (`Col("*")` verbatim copies): C5.1, C5.2.
- RX-C7 (flags of stage xref under `xref/<part>/flags/`): C3.2, C4.4.
- RX-C8 (`cache:<file>` disk keys): C2.8.
- RX-C9 (`KINDS` gains `"bin"`): C5.1.
- RX-C10 (`STAGE_READS["reference"]` adds `atlas/file_index.json`): C2.3.
- Also contract text now: `LEGACY_WRITERS` (C3.7; FEASIBILITY-8, used by 2.6), source `suite_list:name_rules` (C4.2;
  OBJECTIVITY-15, used by 1.2, 5.1, 5.3, 7.2), the surface parts (C6.2; FEASIBILITY-3, used by 8.7).
- Not a contract change: `cols_matched_by` is declared `list<int32>` (2.5, 4.3), a dtype of `schema.DTYPES`
  (COMPLETENESS-7).
- Reused without change: 30-space.md CS2 (`disk_bound`, C3.1.5), CS6 (sparse (gene, gene_b) records, C3.2, C4.4);
  10-core.md 11.6 (`Axis.size = ""`, C5.4).

---------------------------------------------------------------------------------------------------------------------

## 14. Dispositions

Each entry says what changes and where in this spec. Where the final disposition or package differs from the routed
one, the entry says so. "Surfaces" call sites (vault, map, lookups, explorer-data, explorer-app, surfaces-base) change in those
packages; the xref side named here is what they read.

### 14.1 Items routed from the core audit

#### CORE-05 — OPTION-OFF — package `xref`
The translation tokens TL_DD / TL_RISE (contract-deprecated names in `common`) are replaced by the suite-list flags
`dd_suite_class_translation` and `dd_gene_suite_class_translation_lfc_gt_0` (7.2), computed only with
`--with-suite-lists`, source `suite_list:drug_classes`, templates with the list name and membership only.

#### CORE-21 — XREF — package `xref`
The lists move to `tahoemap/data/gene_set_lists.json` (4.1) with their source; the renamed symbols are `additions`
(CENPU for MLF1IP; PIMREG for FAM64A; JPT1 for HN1); only the xref effects part reads the file (rule
`symbol_match_published_list`). `test_xref::lists_equal_e1e107c`.

#### CORE-22 — OPTION-OFF — package `xref`
The proteasome pattern and its exclusions move to `control_sets.json` `name_patterns.proteasome` (6.2); the module
`PROTEASOME` exists only with `--with-suite-lists`, labelled suite list (4.1, 4.3 `list_kind` 2).

#### CORE-26 — FIX — package `reference`
Drug metadata is read with the explicit list `DRUG_META_COLUMNS` (2.2); `sources.json["tahoe_annotation"]
["columns_not_read"]` records 'gpt-notes-approval' with its reason; the annotation columns appear only in reference and
xref files (CORE-92). `test_reference::no_gpt_column`.

#### CORE-35 — XREF — package `xref`
The bracket-suffix rule is `reference.name_without_bracket_suffix` (LabelRule, 1.2); its uses are xref columns
(`suite_drug_pairs.same_name_without_bracket_suffix`, only with `--with-suite-lists`; `crossref/drugs.name_without_bracket_suffix`,
a label column used for ChEMBL candidate routes and listed in `reference/sources.json["suite_rules"]`) reported as
RULE in variants N and K; numeric stages use `drug_rank` only (`tlib.salt_base` is core's deprecated name).

#### CORE-61 — XREF — package `xref`
Module columns are computed by the xref effects part through `atlas_core.token_set_effects` (4.2.2) and written to
`xref/effects/module_drugdoses.parquet` / `module_wells.parquet`; PROTEASOME only with the option. No gene column
changes (core 3.12). Memory of the call counted (request `xref--1`).

#### CORE-92 — XREF — package `xref`
Tahoe's targets, moa-fine, moa-broad and approval columns are xref columns of `xref/crossref/drugs.parquet` and
`dds.parquet` (5.2), copied as given from `reference/drugs.parquet`.

#### CORE-102 — OPTION-OFF — package `xref`
The noise-RNA pattern moves to `control_sets.json` `name_patterns.noise_rna`; the flag
`gene_symbol_matches_noise_rna_pattern` (source `suite_list:name_patterns`) exists only with the option.

#### CORE-143 — SCHEMA — package `reference`
One list `reference.SOURCE_TABLES` (from `stream.META`, `EXPRESSION_INCLUDE`, `TAHOE_DE_INCLUDE`) with read / not
read / optional status; the `sources` command prints it (2.8); the launcher takes its includes and disk figure from it
and `common.disk_need` (request `reference--3` to contract). `test_reference::sources_list`.

### 14.2 Items routed from the tables audit

#### TABLES-11 — XREF — package `xref`
Slopes (`cc_slope_s`, `cc_slope_g2m`) and shares (`cc_share.npy`, every drug-dose x token) are computed in the xref
effects part from the finished pooled lfc and the published lists (4.2.3); tables writes no cc column.

#### TABLES-12 — XREF — package `xref`
The fit uses every drug-dose with finite values; no flag and no per-gene position flag selects rows (4.2.3 step 1).
`test_xref::cc_fit_flag_free` (flag files changed, cc values identical).

#### TABLES-13 — UNCAP — package `xref`
Slopes are written whenever the system is solvable (`cc_n_fit >= 3`, condition number below CC_COND_MAX) with
`cc_n_fit`, `cc_cond`, `cc_solved` beside them; the leave-one-out prediction needs `n_fit - 1 >= 3`; nothing depends on
whether any drug-dose is flagged. `test_xref::cc_uncapped`.

#### TABLES-29 — OPTION-OFF — package `xref`
Translation-class membership comes from `drug_classes.json` only with `--with-suite-lists`; the xref flag
`dd_suite_class_translation` is set per drug-dose (7.2); no token in numeric files.

#### TABLES-59 — XREF — package `xref`
`corr_with_s` / `corr_with_g2m` in `xref/effects/genes.parquet` (4.2.4): Pearson over non-vehicle wells of the token's
W2 and the module's Z_unscaled (same r as on the module's W2; REFERENCE-XREF-N03).

#### TABLES-78 — OPTION-OFF — package `xref`
Class columns exist only with the option, as `suite_drug_classes.parquet` and `suite_class_index.parquet`
(`when = "with_suite_lists"`), labelled suite list; no column named with the e1e107c class word.

#### TABLES-83 — XREF — package `xref`
Tahoe's annotation as given in `xref/crossref/drugs.parquet` and `dds.parquet` (5.2); tables holds design and numbers.

#### TABLES-84 — XREF — package `xref`
ChEMBL id, name, records, action types, target sets and match routes are xref columns (5.2) and reference tables
(2.5); the counts and the ChEMBL release are in `xref/info.json` and `reference/sources.json`.

#### TABLES-109 — XREF — package `xref`
The annotation section moves to `xref/README.md` (`schema.readme("xref")`) and `docs/xref.md` (section 9); run counts
come from `xref/info.json`, not README prose.

#### TABLES-115 — OPTION-OFF — package `xref`
`mechanisms.suite_rules(opts)` returns the rules only with `--with-suite-lists`; `suite_classes` writes
`suite_drug_classes.parquet` labelled suite list (6.1, 5.5); the legacy `assign_classes` is called by reference with
`EMPTY_RULES` (2.6).

#### TABLES-116 — KEEP — package `xref`
The name rules stay xref-only: moved to `reference.py` (round 3) and re-exported by `mechanisms` (6.1), each registered
as a LabelRule (1.2) so variant K reports RULE; no numeric module imports them (`check_numeric_tree`).

#### TABLES-117 — DELETE — package `xref`
No derived direction column: ChEMBL `action_type` as given in `reference/chembl_drug_targets.parquet` and
`crossref/drugs.action_types`; the legacy `direction` column holds "" (8.5); `action_direction` only as a deprecated
name for legacy direction (6.3).

#### TABLES-118 — DELETE — package `xref`
`trap_class`, `effect`, `poison`, `verb` have no converted consumer; with the option `suite_class_index` copies
`effect` and `targets` as suite-list fields (no `verb`; REVIEW-DATA-DOCS-150); comparisons reads no class.

#### TABLES-119 — UNCAP — package `reference`
Every candidate ChEMBL molecule per drug is a row of `reference/chembl_candidates.parquet` with route, name rule,
field and parent; the chosen one is marked with its rule (2.4.7); several parents are the flag
`drug_chembl_parents_ge`, never a drop. `test_reference::chembl_candidates_all`.

#### TABLES-120 — NUMBERS-ONLY — package `reference`
The 'identity unsure' text is replaced by the flag `drug_structure_and_name_parents_differ` with the two candidate
indices and parent counts as fields (7.1); the id differs from the routed `xref_identity_two_candidates` (named by its
rule; flag ids carry no package prefix).

#### TABLES-121 — OPTION-OFF — package `xref`
`mechanism_rules` and `atc_rules` apply only inside `suite_classes` with the option (6.1), each hit a labelled row.

#### TABLES-122 — KEEP — package `xref`
Full sets are columns (`tahoe_targets`, `chembl_human_targets`, `chembl_all_targets`, target token lists); no shortened
list text is written by converted code (the legacy `_short` stays in `mechanisms_legacy`).

#### TABLES-123 — DELETE — package `xref`
No parsed Tahoe direction and no 'action differs' text: `moa-fine` and `action_types` side by side as given (5.2).

#### TABLES-124 — OPTION-OFF — package `xref`
With the option both tubulin memberships are kept and `both_tubulin_rules` / flag `drug_suite_both_tubulin_rules` mark
the drug (5.5, 7.2); without it no class exists.

#### TABLES-125 — OPTION-OFF — package `xref`
`not_members` entries are rows with `listed_not_member` and the file's text, only with the option; never an exclusion.

#### TABLES-126 — OPTION-OFF — package `xref`
The target-set comparison is always written (5.2, flags `drug_targets_*`); `linked_targets` gives a note column and the
flag `drug_suite_targets_linked` beside it with the option, never replacing it.

#### TABLES-127 — OPTION-OFF — package `xref`
`tahoe_moa_classes` is used only with the option (route 3 of `suite_classes`, flag `drug_suite_moa_classes_disjoint`);
the default output shows both texts as given.

#### TABLES-128 — NUMBERS-ONLY — package `xref`
Set columns (`n_targets_both`, `n_tahoe_only`, `n_chembl_only`, `shared_hgnc_groups`) and flag ids
(`drug_targets_disjoint`, `_disjoint_shared_hgnc_group`, `_partial_overlap`, `drug_chembl_targets_strict_superset`,
`drug_tahoe_targets_strict_superset`, `drug_targets_only_chembl`, `_only_tahoe`); status words and prose removed.

#### TABLES-129 — KEEP — package `xref`
ChEMBL's text 'Unknown' is kept as given; `n_chembl_records_moa_unknown` counts such records (5.2).
`test_xref::moa_unknown_counted`.

#### TABLES-130 — KEEP — package `xref`
HGNC accession-to-symbol and gene groups are used only by reference (target symbols, 2.4.7) and crossref
(`shared_hgnc_groups`, `shared_hgnc_group`).

#### TABLES-131 — KEEP — package `xref`
Display order inside suite-list tables is the file's class order (`class_index`) and drug_rank; no number depends on
it.

#### TABLES-132 — FIX — package `xref`
`mechanisms_legacy._tables` returns empty frames with a logged reason when `reference/` is missing; no constant-class
fallback (6.1). `test_xref::legacy_readers`.

#### TABLES-133 — FIX — package `xref`
Cache keys `os.path.normcase(os.path.realpath(...))` (6.1). `test_xref::cache_keys_normcase`.

#### TABLES-134 — KEEP — package `xref`
The lazy import stays in `mechanisms_legacy`; `reference` imports `mechanisms` only inside `_write_legacy_drug_files`
and `mechanisms` imports the name rules from `reference` at module level: no module-level cycle (REFERENCE-XREF-N04).

#### TABLES-135 — UNCAP — package `xref`
`chembl_all_targets` (symbol and organism) and `n_nonhuman_targets` beside the human set; the comparison's definitions
state it uses the human set (5.2).

### 14.3 Items routed from the space audit

#### SPACE-27 — XREF — package `xref`
drug_similarity keeps numbers (space); annotation columns are joined by dd in the xref crossref part (`dds.parquet`,
`drug_pairs.parquet`), not in the effects part as routed (the drug tables live in crossref); classes only with the
option.

#### SPACE-28 — FIX — package `xref`
Each part records the read status of every input in `info.json["parts"][part]["inputs_used"]` (3.1).

#### SPACE-29 — OPTION-OFF — package `xref`
`same_name_without_bracket_suffix` keyed by (dd, dd_b) in `suite_drug_pairs.parquet`, rule
`same_name_rule_drug_pair`, RULE in variant K (OBJECTIVITY-15: a suite name rule, only with `--with-suite-lists`, source `suite_list:name_rules`).

#### SPACE-38 — OPTION-OFF — package `xref`
Per drug-dose pair: `n_sig_a`, `n_sig_b`, `cos_pooled`, `nsig_ratio` columns of `drug_pairs.parquet` (5.3, default);
the flags `dd_pair_same_bracket_base_cos_lt_nsig_ge`, `dd_pair_same_bracket_base_nsig_ratio_ge` with the e1e107c
thresholds as registry values (7.2) for pairs with the same label without bracket suffix and the same
concentration (OBJECTIVITY-15: a suite name rule, only with `--with-suite-lists`, source `suite_list:name_rules`); no text.

#### SPACE-39 — LABEL-FREE — package `xref`
Pairs keyed and ordered by (dd, dd_b) (5.3).

#### SPACE-43 — XREF — package `xref`
The drug best-dose view's annotation columns come from `xref/crossref/drugs.parquet` joined by drug_rank.

#### SPACE-60 — XREF — package `xref`
`gene_pairs.parquet` keyed by (col_lo, col_hi) with coordinate columns sided with the pair (PairRule, 5.6); relations
reads nothing under reference/.

#### SPACE-61 — FLAG — package `xref`
Flags `pair_within_bp` (50,000) and `pair_same_strand_within_bp_cpm_ratio_ge` (20,000 bp, ratio 8) with `distance_bp`
and `cpm_ratio_5p` as numbers; equal starts marked by `five_prime_tied` and excluded from the second flag (5.1, 7.2).

#### SPACE-62 — FIX — package `xref`
`pooled_cpm` from `atlas/effects/genes.parquet` (the source), length asserted, path recorded (3.2).

#### SPACE-63 — XREF — package `xref`
`shared_hgnc_group`, `shared_set_ids`, `string_score` are xref pair columns (5.1).

#### SPACE-64 — UNCAP — package `xref`
Every shared set listed (`shared_set_ids`, `n_shared_sets`), the smallest set size as a number; 300 only in the flag
`pair_shares_set_with_n_present_le`.

#### SPACE-65 — XREF — package `xref`
`shared_set_or_string_link` (named by its rule) and `both_hgnc_matched`; the word "known" is not used.

#### SPACE-67 — FIX — package `xref`
Read errors of every source table are recorded in `inputs_used` (3.1).

#### SPACE-74 — XREF — package `xref`
Pair columns `paralogue_identity_max`, `pseudogene_name_rule` (rules 1 and 3, `pseudogene_name_stem`), each name rule
registered; `read_sharing_pairs.parquet` holds every pair linked by Compara or rules 1 and 3 (5.1); rule 2
(`pseudogene_one_digit_stem`) and `readthrough_name_rule` are in `suite_name_rule_gene_pairs.parquet` (OBJECTIVITY-15: a suite name rule, only with `--with-suite-lists`, source `suite_list:name_rules`).

#### SPACE-75 — XREF — package `xref`
Every match is recorded (lowest rule code when several; ambiguous symbols reach every token through `symbol_tokens`);
nothing resolved by order.

#### SPACE-76 — FIX — package `xref`
The Compara release is read from `reference/sources.json` (`sources.compara.release`); a failure is recorded in
`inputs_used`.

#### SPACE-104 — XREF — package `xref`
`xref/effects/module_covariates.parquet` (graph module x xref module r, rho, n_dd, null quantile) and the flag
`module_xref_covariate_abs_r_ge` (4.2.5, 7.2); graph keeps the four technical covariates.

#### SPACE-116 — OPTION-OFF — package `xref`
The space writes no flag text; the translation token exists only as the suite-list flags of the xref layer with the
option (7.2).

### 14.4 Items routed from the direction audit

#### DIRECTION-07 — OPTION-OFF — package `xref`
No trap class outside the suite lists; with the option class membership is the suite source (2) of
`drug_target_members` and its own classes; it never splits a family (one BH family, 5.4) or changes a value.

#### DIRECTION-08 — XREF — package `xref`
`DT_MEMBER_TYPES` (crossref Param, 3.3); literature references belong to the suite-list `line_controls.parquet`
(`source` text) with the option.

#### DIRECTION-21 — XREF — package `xref`
ChEMBL and class data are read only by the crossref part (5.4) through `xref_registry.read`.

#### DIRECTION-22 — XREF — package `xref`
Coordinates are joined in the crossref part from `reference/genes.parquet` (every candidate counted there); no
first-symbol mapping.

#### DIRECTION-78 — OPTION-OFF — package `xref`
Translation-class membership per drug-dose is the suite flag `dd_suite_class_translation` with the option; no share or
text in comparisons.

#### DIRECTION-88 — XREF — package `xref`
Target membership is `dt_gene_is_class_target` and the target token lists of `crossref/drugs.parquet`.

#### DIRECTION-90 — XREF — package `xref`
`drug_target_comparisons.parquet` (5.4, 5.6): class, direction, token, N, nC, kk, K, j_best, m_best, log10_p,
log10_q from core's DD_z and DD_call (the arrays comparisons also reads); `topj_p` kept as the statistic.

#### DIRECTION-91 — XREF — package `xref`
Changed from the routed text: no word rules at all; the class's action text is Tahoe's moa-fine or ChEMBL's action_type
as given, so a drug with two texts is in two classes and nothing is chosen by file order; targets split by the
registered rule `target_text_split`.

#### DIRECTION-92 — UNCAP — package `xref`
Every (class, direction, token) row is written with its counts (N < 2: p NaN); the class's own targets are rows with
the flag `dt_gene_is_class_target`.

#### DIRECTION-93 — DELETE — package `xref`
`DT_BH_ALL`, `DT_DEDUP` and the dedup branch are not carried over (one BH family).

#### DIRECTION-94 — DELETE — package `xref`
No sign, grade, reading or alert column; the action text column and the direction of the test with the numbers.

#### DIRECTION-95 — XREF — package `xref`
The compound unit is the design drug; the salt-word merge is reported only as `n_molecule_keys` (rule
`salt_words_removed`) per class.

#### DIRECTION-96 — FIX — package `xref`
Gene blocks of DT_GENE_BLOCK, ranks int32, p and stats streamed to temporaries, BH on a sorted copy; all counted by
`need_part` (5.4, 5.7).

#### DIRECTION-97 — LABEL-FREE — package `xref`
Members ordered by (M, drug_rank); `m_tied` counts members sharing the j_best rank.

#### DIRECTION-98 — XREF — package `xref`
`distance_bp` and `same_chrom` are gene_pairs columns; comparisons unchanged.

#### DIRECTION-152 — XREF — package `xref`
The drug-target documentation is section 9 of this spec (`docs/xref.md`, "Drug-target comparisons"); suite lists
documented as off by default; `docs/direction.md` is deleted by comparisons.

### 14.5 Items routed from the validate-reference audit

#### VALIDATE-REFERENCE-07 — XREF — package `xref`
One symbol-to-token rule (`reference.symbol_tokens`, xref `match_list`), written as `list_members.parquet` (list,
listed symbol, tokens, matched_by); validate-genotype reads it.

#### VALIDATE-REFERENCE-44 — XREF — package `xref`
`read_sharing_pairs.parquet` gives validate-genotype the pairs for `independent_overlap`, an xref column there.

#### VALIDATE-REFERENCE-55 — XREF — package `xref`
`drug_pairs.same_molecule` with `same_molecule_matched_by` (ChEMBL parent; -1 without one); the e1e107c fallback to
`salt_words_removed` is `suite_drug_pairs.same_molecule_name_rule` (OBJECTIVITY-15: a suite name rule, only with `--with-suite-lists`, source `suite_list:name_rules`).

#### VALIDATE-REFERENCE-67 — XREF — package `xref`
'Listed by name' is `list_members.cols` per list; validate-genotype reads it.

#### VALIDATE-REFERENCE-83 — XREF — package `xref`
Drug sets by name (`drug_name_keys`, `salt_words_removed`), class (suite, with the option) and target (`tahoe_targets`)
come from the crossref drug tables with their rules.

#### VALIDATE-REFERENCE-108 — NUMBERS-ONLY — package `reference`
The module docstring lists the sources fetched, the matching steps and the files written (2.4, 2.5).

#### VALIDATE-REFERENCE-109 — XREF — package `reference`
reference runs after comparisons once comparisons lands (`common.active_stages()`, contract 2.1); every numeric read
of reference/ is gone (tables round 3, space round 4, comparisons round 5); `check_numeric_tree` checks it.

#### VALIDATE-REFERENCE-110 — OPTION-OFF — package `reference`
Changed from the routed text: by default no class at all (the ATC and record rules are part of the compiled file);
ChEMBL records and ATC codes are shown as given; classes only with the option in xref (`suite_drug_classes`, source
suite list). The legacy class file is written empty (2.6).

#### VALIDATE-REFERENCE-111 — FLAG — package `reference`
The log and `sources.json["summary"]` count rows per table and flags by id.

#### VALIDATE-REFERENCE-112 — FIX — package `reference`
Explicit columns (2.2), `columns_not_read` with the reason, `test_reference::no_gpt_column`.

#### VALIDATE-REFERENCE-113 — LABEL-FREE + FLAG — package `reference`
Rows by drug_rank; every distinct metadata tuple in `drug_metadata_variants.parquet`; flag `drug_metadata_rows_differ`.

#### VALIDATE-REFERENCE-114 — UNCAP — package `reference`
`reference/genes.parquet` has G rows; zero-read tokens carry core's `no_reads_in_source` in `flag_ids`.

#### VALIDATE-REFERENCE-115 — FLAG — package `reference`
All ids in `ensembl_ids` and `token_ensembl_ids.parquet`; flag `gene_ensembl_ids_ge`; matching uses each id.

#### VALIDATE-REFERENCE-116 — KEEP — package `reference`
Not-approved records are not matched; counts read / approved / not approved in `sources.json`.

#### VALIDATE-REFERENCE-117 — LABEL-FREE + FLAG — package `reference`
Many-to-one matching with `hgnc_matched_by`, `hgnc_record_n_tokens`, flag `gene_hgnc_record_shared_ge`; no row-order
tie-break.

#### VALIDATE-REFERENCE-118 — XREF — package `reference`
The four steps are the LabelRule `hgnc_match_steps`; `hgnc_matched_by` records the step; the e1e107c qualifying word is
not written.

#### VALIDATE-REFERENCE-119 — XREF — package `reference`
`coords_matched_by` (steps 0-3), `coords_n_candidates`, `gtf_rows_for_gene_id` and flag
`gene_gtf_rows_for_gene_id_ge`.

#### VALIDATE-REFERENCE-120 — UNCAP — package `reference`
`gtf_genes.parquet` has every GTF gene row with `primary_chrom`; genes.parquet carries `primary_chrom`.

#### VALIDATE-REFERENCE-121 — UNCAP — package `reference`
`function_full` as given and `function_chars` beside the shortened `function`.

#### VALIDATE-REFERENCE-122 — UNCAP — package `reference`
`protein_names_full` beside `protein_name`.

#### VALIDATE-REFERENCE-123 — XREF — package `reference`
`uniprot_all` and `uniprot_matched_by`; `uniprot` the chosen accession.

#### VALIDATE-REFERENCE-124 — UNCAP — package `reference`
`hgnc_ensembl`, `hgnc_uniprot` (and `hgnc_entrez`) in genes.parquet and in the legacy annotations file.

#### VALIDATE-REFERENCE-125 — FLAG — package `reference`
`entrez_ids`, `n_entrez_ids` and flag `gene_entrez_ids_ge`.

#### VALIDATE-REFERENCE-126 — LABEL-FREE + UNCAP — package `reference`
`symbol_tokens` returns every token of a symbol; `n_tokens_same_symbol` and flag `gene_symbol_on_tokens_ge`.

#### VALIDATE-REFERENCE-127 — UNCAP — package `reference`
Every set with `n_present` in `gene_set_index.parquet`; SET_MIN / SET_MAX only in the legacy `gene_sets.parquet`.

#### VALIDATE-REFERENCE-128 — UNCAP — package `reference`
Unplaced members are rows of `gene_set_members.parquet` with `placed` False and `n_unplaced` per set.

#### VALIDATE-REFERENCE-129 — FIX — package `reference`
Skipped HGNC group records counted with their ids in `sources.json` (`hgnc.group_records_skipped(_ids)`).

#### VALIDATE-REFERENCE-130 — UNCAP — package `reference`
Every link written (`string_links.parquet`, score as int16: 0-1000 fits); 400 is the legacy unit's parameter
`STRING_LEGACY_MIN` only.

#### VALIDATE-REFERENCE-131 — LABEL-FREE — package `reference`
Ensembl id to every token (`cols` lists in string_proteins, compara_pairs, gtf_genes); token pairs are formed in
xref (gene_pairs); flag `gene_ensembl_id_on_tokens_ge`.

#### VALIDATE-REFERENCE-132 — XREF — package `reference`
`placed_by` on `string_proteins.parquet` (0 gene id, 1 preferred name).

#### VALIDATE-REFERENCE-133 — KEEP — package `reference`
A protein with itself is not a link; `combined_score` is the stated maximum over the directed lines with
`n_directed_rows`.

#### VALIDATE-REFERENCE-134 — LABEL-FREE — package `reference`
`homology_types`: distinct types, code-point order, "|"-joined; both identities kept.

#### VALIDATE-REFERENCE-135 — FIX — package `reference`
Compara rows written to the gzip cache in blocks while streaming; `need` counts the block (2.4.10, 2.7).

#### VALIDATE-REFERENCE-136 — FIX — package `reference`
No `os.remove`: a failed source writes empty tables with schema; the status records the failure (2.4.1).

#### VALIDATE-REFERENCE-137 — FIX — package `reference`
Sidecars through `common.write_json` (2.4.1).

#### VALIDATE-REFERENCE-138 — UNCAP — package `reference`
Every reference of a record (`refs`) with `n_refs` in `chembl_drug_targets.parquet`.

#### VALIDATE-REFERENCE-139 — KEEP — package `reference`
The cached snapshot is used when it covers the drugs; the ChEMBL release is in `sources.json["chembl"]["release"]`.

#### VALIDATE-REFERENCE-140 — XREF — package `reference`
Every hit records route, name rule, field and text (`chembl_candidates.parquet`); the rules are registered LabelRules.

#### VALIDATE-REFERENCE-141 — FIX — package `reference`
`sha256` of every raw file and `release` where the source states one (2.4.1).

#### VALIDATE-REFERENCE-142 — SCHEMA — package `reference`
`reference.need` (2.7) with downloads counted when not cached and `.part` as a `tmp:` entry; preflight runs before the
first download.

#### VALIDATE-REFERENCE-144 — NUMBERS-ONLY — package `reference`
The score is described as STRING's combined_score (0-1000) in definitions and docs; no qualitative band.

#### VALIDATE-REFERENCE-145 — KEEP — package `reference`
A failing source is written (`status`, `error`) and named in the stamp's info; the stage continues.

#### VALIDATE-REFERENCE-146 — KEEP — package `reference`
A log line; matched counts per step in `sources.json["matched"]`.

#### VALIDATE-REFERENCE-147 — FIX — package `reference`
The GTF parsed cache is reused only when the recorded size and sha256 match (2.4.1).

### 14.6 Items routed from the vault audit

#### VAULT-45 — XREF — package `xref`
The drug note links the drug's rows of `drug_target_members` / `drug_target_comparisons` (numbers) and finds the drug
by `drug_rank`; no name matching in the surface (vault converts the call site).

#### VAULT-114 — OPTION-OFF — package `xref`
Class labels only from `suite_drug_classes.parquet` with the option, labelled suite list.

#### VAULT-120 — OPTION-OFF — package `xref`
`suite_drug_pairs.same_name_without_bracket_suffix` is the column the vault shows (by (dd, dd_b)), present only with
`--with-suite-lists` (OBJECTIVITY-15: a suite name rule, only with `--with-suite-lists`, source `suite_list:name_rules`).

### 14.7 Items routed from the map audit

#### MAP-42 — XREF — package `xref`
The pair flags `pair_within_bp`, `pair_same_strand_within_bp_cpm_ratio_ge`, `pair_paralogue_identity_ge`,
`pair_pseudogene_or_readthrough_name_rule` (7.2; the last only with `--with-suite-lists`, OBJECTIVITY-15), read through
`xref_registry` and rendered with `flags.render`; they change no row (map converts the call site).

#### MAP-43 — XREF — package `xref`
`string_score`, `shared_set_ids` (names from `gene_set_index`) and `shared_hgnc_group` with their sources and releases
(`reference/sources.json`); no "known" word.

#### MAP-66 — XREF — package `reference`
Gene identity comes from `reference/genes.parquet` (HGNC name, UniProt function, NCBI summary, aliases) with source
and release from `sources.json`, read through `xref_registry` under a cross-reference heading (map converts).

#### MAP-109 — OPTION-OFF — package `xref`
Classes only with the option from `suite_drug_classes`, labelled suite list; no rule wording.

#### MAP-111 — XREF — package `xref`
The two sources side by side from `crossref/drugs.parquet` with releases; comparison by flag ids (`drug_targets_*`);
the unused columns are not read.

### 14.8 Items routed from the lookups-explorer audit

#### LOOKUPS-EXPLORER-03 — OPTION-OFF — package `xref`
Class columns only with the option (suite tables, read through `xref_registry`); lookups converts the call sites.

#### LOOKUPS-EXPLORER-17 — OPTION-OFF — package `xref`
The `control` set source exists only with the option (`list_members` with `list_kind` 1); hallmark and Reactome sets
are xref (`gene_set_index` / `gene_set_members`).

#### LOOKUPS-EXPLORER-50 — OPTION-OFF — package `xref`
`line_controls.parquet` only with the option (5.5).

#### LOOKUPS-EXPLORER-94 — OPTION-OFF — package `xref`
Control sets and line controls only in xref files with the option; drug moa-fine comparisons are xref columns.

#### LOOKUPS-EXPLORER-109 — FIX — package `xref`
The drug-name keys are `mechanisms.drug_name_keys` (6.1), public in a module xref owns, instead of `xref_registry`
(contract-owned; no contract change needed); explorer-data points both callers to it.

#### LOOKUPS-EXPLORER-111 — OPTION-OFF — package `xref`
Control-set rows come from the suite files with the option.

#### LOOKUPS-EXPLORER-118 — OPTION-OFF — package `xref`
The docs of the class and annotation-comparison columns ship as FileSpec definitions of the suite files (with the
option) and of the crossref tables.

#### LOOKUPS-EXPLORER-185 — XREF — package `xref`
The per-class test numbers are rows of `drug_target_comparisons` (and validate's xref table); no question wording.

### 14.9 Items routed from the review-data-docs audit

#### REVIEW-DATA-DOCS-51 — XREF — package `reference`
The identity block reads `reference/genes.parquet` through `xref_registry` after the numbers (surfaces-base converts
the dossier).

#### REVIEW-DATA-DOCS-52 — XREF — package `xref`
STRING enters the dossier only as `gene_pairs.string_score` and the flag `pair_string_score_ge` (700).

#### REVIEW-DATA-DOCS-53 — XREF — package `xref`
Gene sets from `gene_pairs.shared_set_ids` / `min_shared_set_n_present` and the flag
`pair_shares_set_with_n_present_le`.

#### REVIEW-DATA-DOCS-54 — XREF — package `reference`
Every metadata row is kept (`drug_metadata_variants`), the drug table joins differing values; no first-row choice.

#### REVIEW-DATA-DOCS-56 — FIX — package `reference`
Tahoe values are kept as given, 'unclear' included (reference/drugs, crossref/drugs).

#### REVIEW-DATA-DOCS-59 — FIX — package `reference`
`function_full` holds the UniProt text as given; the shortened `function` is labelled as such.

#### REVIEW-DATA-DOCS-60 — UNCAP — package `reference`
`function_full` and `ncbi_summary` are never cut; readers that shorten state "k of N characters" from
`function_chars`.

#### REVIEW-DATA-DOCS-80 — XREF — package `xref`
Partner-row cross-references come from `gene_pairs` columns and pair flags after the numbers.

#### REVIEW-DATA-DOCS-86 — XREF — package `xref`
A list of high-STRING or shared-set pairs is a query of `gene_pairs` / the pair flags, not computed in the dossier.

#### REVIEW-DATA-DOCS-90 — XREF — package `xref`
No judgement word for pairs without links: `shared_set_or_string_link` False is a column value named by its rule.

#### REVIEW-DATA-DOCS-98 — OPTION-OFF — package `xref`
Drugs sharing a label without bracket suffix come from `suite_drug_pairs.same_name_without_bracket_suffix` (rule
listed) (OBJECTIVITY-15: a suite name rule, only with `--with-suite-lists`, source `suite_list:name_rules`).

#### REVIEW-DATA-DOCS-101 — XREF — package `xref`
Drug annotations from `crossref/drugs.parquet` after the numbers, as given.

#### REVIEW-DATA-DOCS-102 — XREF — package `xref`
The annotation comparison is flag ids (`drug_targets_*`) rendered by `flags.render`.

#### REVIEW-DATA-DOCS-103 — OPTION-OFF — package `xref`
Classes only with the option, labelled suite list.

#### REVIEW-DATA-DOCS-110 — FIX — package `xref`
Targets split by `target_text_split` (",", ";", "|"; LabelRule) and mapped to every token of a symbol
(`tahoe_target_cols`).

#### REVIEW-DATA-DOCS-111 — FIX — package `xref`
Every target is a column value; a shortened display states "k of N" (surfaces).

#### REVIEW-DATA-DOCS-132 — XREF — package `xref`
The pair dossier reads `gene_pairs.string_score` and the flag; no text bands.

#### REVIEW-DATA-DOCS-148 — OPTION-OFF — package `xref`
`drug_classes.json` gains the suite-list label and is read only with the option (6.2).

#### REVIEW-DATA-DOCS-149 — OPTION-OFF — package `xref`
The 16 classes reach only `suite_class_index` / `suite_drug_classes` with the option; tables, embed, comparisons and
validate (converted) read none.

#### REVIEW-DATA-DOCS-150 — NUMBERS-ONLY — package `xref`
`verb` and `why` are not copied to any output and are deleted by `xref--final`.

#### REVIEW-DATA-DOCS-152 — OPTION-OFF — package `xref`
`mechanism_rules` only in `suite_classes` with the option.

#### REVIEW-DATA-DOCS-153 — OPTION-OFF — package `xref`
`atc_rules` only in `suite_classes` with the option.

#### REVIEW-DATA-DOCS-154 — OPTION-OFF — package `xref`
`molecule_classes` by `salt_words_removed` only with the option (route 0, rule listed).

#### REVIEW-DATA-DOCS-156 — XREF — package `xref`
`tahoe_moa_classes` is route 3 of the suite classes with the option; the default drug check compares texts as given.

#### REVIEW-DATA-DOCS-181 — OPTION-OFF — package `xref`
docs/DESIGN.md's class section is replaced by a pointer to `docs/xref.md` (suite lists off by default, labelled):
request `xref--3` to docs.

#### REVIEW-DATA-DOCS-205 — XREF — package `xref`
The annotation comparison is listed under the xref layer (flag ids) in DESIGN.md: request `xref--3`.

#### REVIEW-DATA-DOCS-233 — XREF — package `xref`
The drug-target text is section 9 of this spec; no arrows, signs or grades.

#### REVIEW-DATA-DOCS-359 — OPTION-OFF — package `xref`
README.md:232-239 states classes come only with `--with-suite-lists`: request `xref--3`.

#### REVIEW-DATA-DOCS-371 — OPTION-OFF — package `xref`
README.md:405, :407 describe the data JSON files as suite lists read only with the option: request `xref--3`.

### 14.10 Items routed from the tests audit

#### TESTS-56 — OPTION-OFF — package `xref`
`test_xref::translation_flags` checks the suite flags with the option and their absence without it; the not-member is
a note row (TABLES-125), reported.

#### TESTS-64 — XREF — package `xref`
`test_xref::drug_annotation_view` replaces `checks::(l)` (retire line through request `reference--1`).

#### TESTS-65 — XREF — package `xref`
`test_xref::dd_annotation_flags` replaces `checks::(n)`; README words are flag ids.

#### TESTS-85 — OPTION-OFF — package `xref`
`test_xref::suite_classes_fixture` runs the class cases with the option on the fixture snapshot and reports the
counts with the ChEMBL release of the snapshot; `tests/test_mechanisms.py` is deleted.

#### TESTS-86 — NUMBERS-ONLY — package `xref`
`test_xref::target_comparison_columns` tests set columns, counts and ChEMBL `action_type` as given.

#### TESTS-88 — KEEP — package `xref`
`test_reference::name_rules` (the rule cases) and `test_xref::name_rules_listed` (every dependent unit names the
rule).

#### TESTS-112 — OPTION-OFF — package `xref`
The per-cell rise is the flag `dd_gene_suite_class_translation_lfc_gt_0` with the option (`test_xref::translation_flags`).

#### TESTS-117 — KEEP — package `reference`
PC-1, PC-4, PC-5 and the metadata case move to `test_reference` (12.1); R9 to `test_xref::moa_unknown_counted` (12.2).

#### TESTS-146 — XREF — package `xref`
The surfaces read annotation columns from the xref files; conditional retire lines until vault / map (12.2).

#### TESTS-180 — XREF — package `xref`
Search fields follow `crossref/drugs.parquet`; no presumption text; conditional retire line until explorer-app.

#### TESTS-190 — XREF — package `xref`
Drug-page annotation fields read from xref; conditional retire line until explorer-app.

#### TESTS-234 — KEEP — package `reference`
The fixture stays; request `reference--2` adds its README (how the GTF was cut) and the offline scale run.

### 14.11 New items

#### REFERENCE-XREF-N01 — SCHEMA — package `contract`
Tables whose rows are decided by a match of source records (`chembl_drug_targets`, `read_sharing_pairs`,
`list_members` pattern rows, `suite_drug_classes`, `drug_target_members`) need `FileSpec.row_rule` so variants N, K
and R report RULE / XREF_LABEL rows instead of MISSING (RX-C4).

#### REFERENCE-XREF-N02 — UNCAP — package `xref`
The drug-target BH family is every finite p of the table (the e1e107c family held only rows with at least two moving
compounds), so q values differ from e1e107c; documented in section 9, `test_xref::drug_target_topj`.

#### REFERENCE-XREF-N03 — FIX — package `xref`
`token_set_effects` returns no W2 for a module; `corr_with_*` uses the module's Z_unscaled, equal in r to W2 when the
module's scale is positive and NaN otherwise (4.2.4), `test_xref::corr_with_w2`.

#### REFERENCE-XREF-N04 — FIX — package `reference`
Round-3 import order: the name rules move to `reference.py` (no call of the deprecated `tlib.salt_base`), reference
imports `mechanisms` only inside the legacy writer, `mechanisms` (round 5) imports the rules from reference; no
module-level cycle in any round (`imports_resolve`).

#### REFERENCE-XREF-N05 — FIX — package `reference`
From round 3 the legacy drug files carry no class, so legacy readers (validate, direction, query, vault) show empty
class sections; conditional retire lines (12.1) name the packages that end them.

#### REFERENCE-XREF-N06 — TEST — package `reference`
Variant X empties the cache: every reference and xref table must still be written (design rows with empty xref
values, source tables with zero rows and their schema) so `schema_complete` passes (`test_reference::empty_on_failure`).

#### REFERENCE-XREF-N07 — FIX — package `reference`
`cli.reference_missing` compares `sources.<key>.status` with `RETRY_SOURCES`; statuses are one word of
`SOURCE_STATUSES` and details go to `error`, so the retry rule keeps working (PC-5 case).

#### REFERENCE-XREF-N08 — SCHEMA — package `reference`
`sources --list` prints include patterns one per line, forward slashes, nothing else, so the launcher can read it
(request `reference--3`).

#### REFERENCE-XREF-N09 — FIX — package `xref`
The drug-target table's size depends on the class count; `need_part` counts classes from the reference tables when
present (else DT_TESTS_PLAN), declares `disk_bound` and the two temporaries (5.7).

#### REFERENCE-XREF-N10 — TEST — package `tables`
Blocks `checks::(l)`, `checks::(n)`, `test_fix_back::f2`, `test_fix_back::per_line_rise` fail once tables stops
writing the annotation and translation units (round 3); request `reference--1` gives tables the retire lines with
test_xref replacements (pending until round 5).

#### REFERENCE-XREF-N11 — TEST — package `harness`
`test_scale --stages reference` needs the offline fixture cache (no network in the land checks): request
`reference--2`.

#### REFERENCE-XREF-N12 — SCHEMA — package `core`
`atlas_core.token_set_need` so the xref memory rule covers the core call (request `xref--1`).

#### REFERENCE-XREF-N13 — FIX — package `docs`
README.md and DESIGN.md class and annotation text point to `docs/xref.md` and state the suite lists are off by
default (request `xref--3`; REVIEW-DATA-DOCS-181, -205, -359, -371).

#### REFERENCE-XREF-N14 — XREF — package `xref`
Answer to the comparisons spec input: drug-target classes group drugs, so `comparisons.test_groups` (line groups) does
not apply; source-annotation classes are written by default (D2) and suite classes only with the option (8.6).

#### REFERENCE-XREF-N15 — SCHEMA — package `contract`
reference reads `atlas/file_index.json` for the drug metadata paths (RX-C10), and its downloads need a disk entry
outside OUT (RX-C8) and an opaque kind (RX-C9).
