# The contract (version 2.0.0)

The contract is the set of rules every module of `tahoemap` follows, the shared code that enforces them
(`tahoemap/common.py`, `flags.py`, `schema.py`, `keys.py`, `xref_registry.py`, `cli.py`) and the checks that test
them (`tests/test_contract.py`). A module follows the contract when it defines `CONTRACT = "2.0.0"` at module level;
a module without it is a legacy module, kept working until the package that owns it converts it.

## The rules

| rule | statement | checked by |
|---|---|---|
| A1 | numbers depend only on the counts and the experimental design (which well holds which line, drug, dose and plate, the well's slot, the vehicle); no name, annotation, curated list or label order changes a number | `tests/test_invariance.py` (relabelled, renamed, permuted runs), `test_contract.numeric_tree` |
| A2 | gene annotations, drug targets, genotype, published lists and (only with `--with-suite-lists`) the lists compiled for this suite are read only by the `reference` and `xref` stages and by registered readers, after the numbers | `test_contract.numeric_tree`, `xref_writes`, `numeric_beside_xref`, `lists_off_on` |
| A3 | flags are computed from finished numbers and written only into flag units; no number depends on a flag or a flag threshold | `tests/test_inert.py`, `test_contract.ft_scan` |
| A4 | every token, drug-dose (the vehicle included), line, well, plate, pair and test is written; a list shown in part says "k of N" and names the file with all N | `test_contract.schema_complete` |
| A5 | outputs and their definitions hold numbers and definitions only: none of the words of `common.BANNED_WORDS` and none of the signs `common.BANNED_SIGNS` | `test_contract.numeric_clean`, `identifiers`, `flags_registry` |
| A6 | seeds come from constants and sizes (`keys.label_free_seed`); every order is by data keys; ties are broken by a key or marked in a tie column | `test_contract.seeds`, `keys` |
| D1 | every corrected value has an uncorrected twin saved beside it (`twin_of`) | `test_contract.twins` |
| D2 | genotype and drug-target comparisons live in the separate `xref/` tables | `test_contract.numeric_tree` |
| D3 | the review layer and its API client are removed | `test_contract.deleted` |
| D4 | the vehicle is every drug label starting with `DMSO`, or the label given with `--vehicle` | `test_contract.vehicle`, invariance variant D |
| D5 | every gene token `0 .. G-1` of the gene metadata is a column of every per-token output | `test_contract.schema_complete` |

## Stages

`common.STAGES`, in run order: `build`, `effects`, `tensor`, `tables`, `embed`, `relations`, `graph`,
`comparisons`, `reference`, `xref`, `validate`, `vault`, `map`, `explorer`. The first eight are the numeric stages
(`common.NUMERIC_STAGES`), `reference` and `xref` the cross-reference stages, the last four the surfaces.

While packages convert their stages, `common.active_stages()` gives the order a run uses: the legacy stage
`direction` stands in for `comparisons` until `tahoemap/comparisons.py` exists; `xref` is left out until
`tahoemap/xref.py` exists; `reference` runs right after `tensor` while any numeric stage of the run is legacy.
`python -m tahoemap status` prints the order in force.

| stage | folder | stage | folder |
|---|---|---|---|
| build | `atlas/` (not `atlas/effects/`) | reference | `reference/` |
| effects | `atlas/effects/` | xref | `xref/effects/`, `xref/crossref/`, `xref/genotype/` |
| tensor | `tensor/` | validate | `validation/` |
| tables | `tables/` | vault | `vault/` |
| embed | `embed/` | map | `map/` |
| relations | `relations/` | explorer | `explorer/` |
| graph | `graph/` | comparisons | `comparisons/` |

Each converted stage writes `info.json` and a `README.md` generated from its file declarations (`schema.readme`).
`common.STAGE_READS` lists the folders each stage may read; the numeric stages never read `reference/` or `xref/`,
by a path literal or through `common.REFERENCE_STAGE`, `XREF_STAGE`, `XREF_STAGES`, `REFERENCE_CACHE`,
`cache_folder` or `xref_registry.read` (`test_contract.numeric_tree`).

The `info.json` of a converted stage holds two records of the run: `parameters` (the values of the stage's
registered parameters) and `flag_thresholds` (`{flag id: {threshold name: value}}`, the thresholds in effect). A stage
writes both with `info.update(common.stage_records("<stage>"))` in its `run_stage`; its FileSpec of `info.json`
declares `parameters.*` and `flag_thresholds.*.*` (a flag role). `common.stage_records` is the one place outside the
flag functions that reads thresholds (`test_contract.ft_scan`); `info["flag_thresholds"] =
flags.thresholds_in_effect("<stage>")` is accepted too, and no other code of a stage reads a threshold.

Memory of shared helpers counted by `need()`: `common.bh_bytes(n, dtype)` is the peak of `common.bh_log10` over `n`
tests (about 20 bytes per test for a float64 input).

## Stamps

After a stage finishes, `OUT/stages/<stage>.json` records it:

| key | content |
|---|---|
| `stage`, `version`, `contract` | the stage, its method version, the contract version |
| `finished`, `minutes`, `peak_rss_mb`, `peak_private_gb` | facts of the run (never compared between runs) |
| `options` | every option that changes the stage's results or that the stage records, with its value in force |
| `vehicle` | `rule` (`prefix` or `name`), `value`, `matched` (the labels taken as the vehicle), `n_labels`; null for build |
| `inputs` | version and finish time of each stage it read; for the build also `partial`, `limit_files`, `file_list_source`, `n_files_missing` |
| `flags_mode` | the flag test modes in force (`flags`, `thresholds`) |
| `skipped`, `info` | the stages skipped with `--skip`; what the stage returned (with `removed_unmatched`: files removed before it ran) |

A stage is run again when it has no stamp, its version or the contract version changed, an option that changes its
results changed, or an earlier stage ran again.

## Options added or changed at 2.0.0

| option | effect |
|---|---|
| `--skip LIST` | the named stages are not run; later stages read the outputs present |
| `--vehicle LABEL` | the vehicle's drug label (default: every label starting with `DMSO`) |
| `--with-suite-lists` | the xref and validate stages also read the lists compiled for this suite (`tahoemap/data/control_sets.json`, `drug_classes.json`, the name rules); these are not published lists; off by default. Published lists (for example `gene_set_lists.json`) are cross-references of source `xref:<part>` |
| `--with-tahoe-de` | the xref stage also reads the dataset's own pseudobulk DE table |
| `--xref-parts LIST` | which parts of the xref stage run (default `effects,crossref,genotype`; `none` allowed) |
| `--memory-gb GB` | the memory the stages may use (default 0.8 x physical memory) |
| `--exclude-plates LIST` | plates whose wells are left out of the reference spread, the plate factor peers and the pooled drug-dose values (default: none; `--unreliable-plates` is its old name, kept as an alias until the last round) |

## Preflight

Before a run starts, `cli.preflight` estimates each converted stage's memory (`need()`) against `--memory-gb`, and
the disk peak of the plan against the free disk: per stage the bytes it will write minus the bytes of its current
files, cumulated in run order, plus its largest temporary files. A run that does not fit stops before any stage
starts and names the stage, the need and what holds it. Legacy stages are listed as not estimated.

## Files and units

Every file a converted stage writes is declared by one `FileSpec` (`tahoemap/schema.py`), in the schema part of the
package that owns it (`tahoemap/schema_parts/<package>.py`). A FileSpec declares the path, the stage, every column
or array axis with its dtype, role, unit and definition, the row count against the run's dimensions, the keys, the
declared order and the tie column. Roles: `key`, `key_ref`, `tie`, `order`, `label`, `design`, `value`, `twin`,
`statistic`, `flag`, `flag_text`, `flag_tally`, `flag_record`, `xref`, `run_fact`, `text`, `option_record`.

## Keys and ties

Rows of every entity are ordered by data, never by name: tokens, lines, plates and drugs by `reads_total`
(descending) and a 32-hex `data_digest` computed from the counts of every profile (`keys.py`); wells by plate, slot,
reads and digest; drug-doses by drug rank, concentration, reads and digest. Rows equal in every sort key form a tie
group: `*_tie_group` holds the position of the group's first row and `*_tie_size` its size; inside a group the label
orders the rows, and comparisons between runs treat a group as one multiset. The key tables are
`atlas/effects/keys/{genes,lines,plates,wells,drugs,dds,vps,profiles}.parquet`.

## Flags

The flag registry, its storage and its test modes are described in `docs/flags.md`.

## Checks

`python3 tests/test_contract.py --static` runs the checks that need no run; `python3 tests/test_contract.py --out OUT`
adds the checks of a finished run; without `--out` it makes the synthetic data and runs the pipeline first. Statuses:
PASS, FAIL, SKIP (with its reason) and LEGACY (a check applied to a module or file of a package that has not
converted it yet; counted; a failure in integration mode, `TAHOEMAP_INTEGRATION=1`).
