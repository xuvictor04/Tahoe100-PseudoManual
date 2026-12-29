# Quick start

Install, test, download, run, update and export. Commands use the placeholders `SYMBOL` (a gene symbol), `DRUG` (a
drug label), `LINE` (a cell line), `PLATE` (a plate label), `DOSE` and `N`; the Windows form of every command is in
section 6.

## 1. Install

It needs Python 3.10 or newer and git.

Linux / macOS:

```bash
git clone -b finalized https://github.com/xuvictor04/Tahoe100-PseudoManual ~/tahoemap-repo
~/tahoemap-repo/tahoe setup
```

`tahoe setup` makes the Python environment `~/tahoe-venv` (`TAHOE_VENV` sets another), runs
`pip install -r requirements.txt` in it and puts the `tahoe` command on the PATH.

Windows (PowerShell; Python from python.org with *Add python.exe to PATH*; git from git-scm.com or a portable
MinGit in `C:\tahoe\mingit`):

```powershell
git clone -b finalized https://github.com/xuvictor04/Tahoe100-PseudoManual C:\tahoe\repo
cd C:\tahoe\repo
python -m venv C:\tahoe\.venv
C:\tahoe\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

There is no `tahoe` launcher on Windows: every command runs as `C:\tahoe\.venv\Scripts\python.exe -m tahoemap ...`
from `C:\tahoe\repo` (section 6). With a portable MinGit that is not on the PATH, git is
`C:\tahoe\mingit\cmd\git.exe`; set `$env:TAHOE_GIT` to that path for the commands that call git (`duplicate --repo`,
`export`). On Windows `requirements.txt` installs `truststore`, so downloads are verified by the Windows certificate
store.

The tests need more packages: `pip install -r tests/requirements-test.txt` (Windows:
`C:\tahoe\.venv\Scripts\python.exe -m pip install -r tests\requirements-test.txt`); the browser checks also need
`python -m playwright install chromium`.

## 2. Test first

```bash
tahoe test
```

```powershell
C:\tahoe\.venv\Scripts\python.exe tests\run_tests.py --workdir C:\tahoe\test
```

The test run makes synthetic Tahoe-100M data with planted effects (no download), runs the pipeline once and then
every test. It prints one line per check with its status and ends with the count of each status (PASS, FAIL, SKIP,
WARN, LEGACY, RETIRED, RETIRED_PENDING); the exit code is 1 when any check is FAIL. A SKIP states its reason (for
example the browser checks without Playwright); LEGACY counts strict checks applied to code that is not converted
yet. The synthetic data reuse the metadata rows of 94 drugs and 18 lines of Tahoe-100M
(`tests/tahoe_meta_snapshot.py`), so the drug classes of the test outputs are `moa-broad` and `moa-fine` texts of
that metadata (for example `Glucocorticoid receptor agonist`, `inhibitor/antagonist`); classes of the suite lists
appear only with `--with-suite-lists`, once the rule is in force (status below). The times of each command are in
[testing.md](testing.md#1-commands-and-times).

<!-- gen:stages suite-lists -->
Status of the suite-list rule: in force (every package whose e1e107c modules read the suite lists has landed: space,
comparisons, xref, validate-genotype, vault, map, lookups, explorer-data).
<!-- /gen:stages -->

<!-- gen:test-commands -->
- `python3 tests/test_contract.py`: package contract, kind output, required land
- `python3 tests/test_harness.py`: package harness, kind unit, required land
- `python3 tests/test_inert.py`: package harness, kind pipeline, required integration
- `python3 tests/test_invariance.py`: package harness, kind pipeline, required integration
- `python3 tests/test_scale.py`: package harness, kind pipeline, required integration
- `python3 tests/test_core_rules.py`: package core, kind pipeline, required land
- `python3 tests/test_surfaces_rules.py`: package surfaces-base, kind unit, required land
- `python3 tests/test_reference.py`: package reference, kind unit, required land
- `python3 tests/test_tables_rules.py`: package tables, kind unit, required land
- `python3 tests/test_docs.py`: package docs, kind unit, required land
- `python3 tests/test_relations_rules.py`: package space, kind unit, required land
- `python3 tests/test_comparisons.py`: package comparisons, kind unit, required land
- `python3 tests/test_xref.py`: package xref, kind unit, required land
- `python3 tests/test_validate_rules.py`: package validate-genotype, kind unit, required land
- `python3 tests/test_vault.py`: package vault, kind unit, required land
- `python3 tests/test_xref_genotype.py`: package validate-genotype, kind unit, required land
- `python3 tests/test_lookups.py`: package lookups, kind unit, required land
- `python3 tests/test_map.py`: package map, kind unit, required land
- `python3 tests/test_explorer_app.py`: package explorer-app, kind unit, required land
- `python3 tests/test_explorer_rules.py`: package explorer-data, kind unit, required land

Legacy scripts without a TEST dict, run by `tests/run_tests.py` as one block each: `tests/test_export.py`,
`tests/test_windows.py`.

Legacy block files (block ids, owners and e1e107c lines: `tests/retire/blocks.tsv`; a retired block is replaced by the
check its retire entry names):

- `tests/checks.py`: 65 blocks (owners: core, explorer-data, harness, lookups, map, space, tables, validate-genotype,
  vault)
- `tests/test_explorer.py`: 18 blocks (owners: explorer-data): `setup`, `t_exact_pooled`, `t_exact_lines`, `t_flags`,
  `t_drug_effects`, `t_nl_counts`, `t_records`, `t_drug_pages`, `t_new_tables`, `t_docs`, `t_complete`, `t_inventory`,
  `t_planted`, `t_determinism`, `t_sizes`, `t_memory`, `t_guard`, `t_options`
- `tests/test_explorer_browser.py`: 17 blocks (owners: explorer-app): `t_modes`, `t_search`, `t_alias`, `t_routes`,
  `t_complete`, `t_downloads`, `t_filters`, `t_corr`, `t_mg53`, `t_moved`, `t_map`, `t_perline`, `t_pages`, `t_wave2`,
  `t_review`, `t_layout`, `t_timings`
- `tests/test_export.py`: 14 blocks (owners: explorer-data): `basic`, `review_copy`, `too_large`, `refusals`, `force`,
  `with_effects`, `command_line`, `git_commit`, `explorer_export`, `results_readme_explorer`, `publish_end_to_end`,
  `publish_ps1_end_to_end`, `explorer_command_line`, `duplicate`
- `tests/test_fix_back.py`: 12 blocks (owners: map, reference, tables, vault, xref): `value_marks`, `per_line_rise`,
  `dose_response_tier`, `selective_lines`, `unknown_mechanism`, `compara_progress`, `chembl_progress`, `pubchem_failed`,
  `f2`, `f1`, `map_page`, `tahoe_fallback`
- `tests/test_surfaces.py`: 20 blocks (owners: explorer-data, lookups, map, vault): `links_checks`, `map_stamp_checks`,
  `map_base_checks`, `map_snippet_checks`, `map_line_checks`, `map_values_checks`, `map_explorer_order_checks`,
  `map_direction_checks`, `map_panel_checks`, `vault_paths_checks`, `vault_link_checks`, `vault_nosite_checks`,
  `vault_home_checks`, `query_checks`, `vault_wave2_checks`, `lookup_wave2_checks`, `map_wave2_checks`,
  `lookup_wave3_checks`, `vault_wave3_checks`, `map_wave3_checks`
- `tests/test_windows.py`: 13 blocks (owners: harness): `files`, `stream_build`, `pipeline_lock`, `git`, `links`,
  `signals`, `query`, `second_wave`, `https`, `explorer`, `docs`, `launcher_stop`, `real_os`
<!-- /gen:test-commands -->

## 3. Download

```bash
tahoe download
python -m tahoemap sources --list
```

`tahoe download` downloads into `~/Tahoe-100M` (`--data DIR` or `TAHOE_DATA` sets another folder) the files that
`python -m tahoemap sources --list` prints, one include pattern per line: the expression files `data/*.parquet`, the
metadata tables of genes, samples, cell lines and drugs, and the pseudobulk DE tables (the size is below the Windows
command).
`python -m tahoemap sources` without `--list` gives each pattern's status (read or optional), its bytes when present
and the output disk plan of the stages. No stage reads the DE tables; a run with `--with-tahoe-de` copies them into
`xref/`. The download works in the background and resumes when restarted; `tahoe log download` follows it.
Without a download, `tahoe run --stream` reads the expression files from Hugging Face one at a time (the build then
needs about 17 GB of disk for its own files). On Windows the same include list goes to `hf.exe`:

<!-- gen:download-windows -->
```powershell
C:\tahoe\.venv\Scripts\hf.exe download tahoebio/Tahoe-100M --repo-type dataset --local-dir C:\tahoe\Tahoe-100M `
  --include "data/*.parquet" --include "metadata/gene_metadata.parquet" --include "metadata/sample_metadata.parquet" `
  --include "metadata/cell_line_metadata.parquet" --include "metadata/drug_metadata.parquet" `
  --include "metadata/pseudobulk_differential_expression/*"
```

The 6 include patterns are those `python -m tahoemap sources --list` prints at this commit, the list `tahoe download`
passes to `hf download`; the launcher states that the download needs about 340 GB of disk.
<!-- /gen:download-windows -->

The reference stage downloads its sources the first time it runs (HGNC, the Ensembl GTF, UniProt, NCBI, Reactome,
Hallmark, STRING, ChEMBL, Compara) into `reference/downloads/`; later runs read that cache, `--offline` downloads
nothing and `--refresh-reference` downloads again.

## 4. Run and status

```bash
tahoe run
tahoe run --stream
tahoe status
tahoe log
tahoe stop
tahoe run --to tables
tahoe run --skip vault,map --memory-gb 12
tahoe run --redo
```

`tahoe run` (`python -m tahoemap run`) runs the stages that are missing or out of date, in the order of
[README.md](../README.md#3-stages), in the background; `tahoe log` follows the log and `tahoe stop` stops the job
(finished stages and the build's finished plates are kept). `tahoe status` (`python -m tahoemap status`) prints per
stage: done, out of date with the reason, or not run; its version and contract; the options in force; the memory and
disk of what remains; what runs next; and folders of the output that no active stage covers, with their size
(`status` deletes nothing).

Before any stage starts, the preflight compares each planned stage's memory estimate with `--memory-gb` (default 0.8
x the physical memory) and the peak extra disk of the planned stages with the free disk, and stops naming the stage
and the numbers when one does not fit. `--to STAGE` stops after a stage, `--from STAGE` starts at one, `--skip LIST`
leaves stages out (later stages read the outputs present) and `--redo` runs every stage again. `--data DIR` and
`--out DIR` choose the folders of one command; `TAHOE_DATA` and `TAHOE_OUT` set them for the session.

The look-ups (`tahoe gene SYMBOL`, `drug DRUG`, `line LINE`, `pair SYMBOL SYMBOL`, `module N`, `similar DRUG DOSE`,
`signature --up SYMBOL,SYMBOL`; section 6 for Windows) print stored numbers and write nothing;
[README.md](../README.md#4-install-and-first-run) says what each prints. The comparisons stage compares groups of cell
lines (low-count line sets of a token, random sets of the same sizes) and correlates per-line values over lines; it
writes every test with its contrast or correlation, the standardised statistic, p and BH q as log10 values, the number
of lines on each side and the same numbers without each correction. Once package comparisons has landed, the look-ups
show a token's, drug-dose's or line's comparisons rows as these numbers with their column names, read through
`tahoemap/comparisons_view.py`. Definitions: [comparisons.md](comparisons.md).

## 5. Options that change results

The options of `python -m tahoemap --help`, generated from the option records: the stages whose results each
changes, and the stages that only record it. A RESULT option is remembered per output folder
(`run_options.json`): a later run without it keeps the value, and a run with another value reruns the stage it
changes and every stage after it.

<!-- gen:options -->
| option | default | changes results of | recorded by | help |
|---|---|---|---|---|
| `--data` | none | - | - | Tahoe-100M folder (default $TAHOE_DATA or ~/Tahoe-100M) |
| `--out` | none | - | - | output folder (default <data>/tahoemap) |
| `--stream` | off | - | - | build: read the expression files straight from Hugging Face, one at a time (no ~340 GB download; ~17 GB of disk for the build). A stopped streamed build continues streaming. |
| `--reuse-atlas` | none | - | - | an old tahoe_atlas.py output folder whose build to adopt (the build only; effects runs here) |
| `--reindex` | off | - | - | build: index the expression files again |
| `--workers` | 0 | - | - | build: plates at once (default: from CPUs and memory) |
| `--batch-size` | 20000 | - | - | build: rows read at once |
| `--limit-files` | 0 | - | build | trial build on the first N files (own --out!) |
| `--allow-partial` | off | - | - | build: build from a download with files missing (else the build stops and names them) |
| `--layout` | none | build | - | CSV sample,well overriding the well positions |
| `--from` | none | - | - | run: start at this stage |
| `--to` | none | - | - | run: stop after this stage |
| `--skip` | none | - | every stage | run: a comma list of stages not to run; later stages run and read the outputs present |
| `--redo` | off | - | - | run: redo every stage (the build sums every plate again: its finished plates are removed first) |
| `--offline` | off | - | reference | no downloads: the reference stage uses only its cache |
| `--refresh-reference` | off | - | - | run: download the public annotations again even if cached (and redo the stages after) |
| `--reference-cache` | none | - | - | folder that keeps the reference downloads (default OUT/reference/downloads) |
| `--vehicle` | none | effects | - | effects: the vehicle's drug label (default: every label starting with 'DMSO') |
| `--with-suite-lists` | off | xref, validate | - | xref, validate: also the suite lists of the gene and drug sets |
| `--with-tahoe-de` | off | xref | - | xref: also Tahoe's pseudobulk DE table beside the effects |
| `--xref-parts` | effects,crossref,genotype | xref | - | xref: the parts to run, a comma list or 'none' (default effects,crossref,genotype) |
| `--memory-gb` | none | - | every stage | the memory the stages may use, in GB (default: 0.8 x physical memory) |
| `--exclude-plates` (alias `--unreliable-plates`) | none | effects | - | effects: plates whose wells are left out of the reference spread, the plate factor peers and the pooled drug-dose values, written beside the values with every plate (default: none) |
| `--min-cells` | none | effects | - | effects: cells per line per well of the flag min_cells (default: the registry value, 30) |
| `--tensor-dtype` | float32 | tensor | - | tensor: storage of the per-well x line values R (float16 halves its 4.4 GB) |
| `--no-well-tensor` / `--well-tensor` | off | tensor | - | tensor: do not keep R (per well x line) |
| `--top` | none | - | - | look-ups: rows of every list (default 15; similar 10; signature 25); --top all (or 0) shows every row |
| `--up` | none | - | - | signature: the genes of the signature's up part (comma list, or @FILE with one name a line or comma separated) |
| `--down` | none | - | - | signature: the genes of the signature's down part (comma list, or @FILE) |
| `--lines` | off | - | - | signature: also the score per line on tensor/DDL_z, first sig_lines_top drug-doses per line both ways (every line, or the lines of a comma list) |
| `--repo` | none | - | - | duplicate: also clone this code repository into DIR (git clone) |
| `--with-effects` | off | - | - | export: also atlas/effects (the pooled gene x drug-dose matrices, CSV tables) and atlas/reports |
| `--include` | none | - | - | export: also these files or folders, at the top of DEST (e.g. a RUN_REPORT.md) |
| `--force` | off | - | - | export: update an earlier export in DEST (only the files its MANIFEST.tsv lists are replaced or removed) |
| `--max-file-mb` | 95.0 | - | - | export: files larger than this many MiB are not copied (GitHub refuses files over 100 MB); export --explorer: such a file stops the export |
| `--explorer` | off | - | - | export: the explorer instead of the results: DEST/site (the pages, for GitHub Pages), DEST/data (the data repository; hard links when on the same disk), the upload lists, publish.ps1 / publish.sh and PUBLISH.md (the one-time GitHub steps). It never runs git push |
| `--github` | none | - | - | export --explorer: the GitHub repository of the pages (branch 'site'); the data go to OWNER/REPO-data (default: this code's repository, from `git remote get-url origin`) |
| `--pin-data` | none | - | - | export DEST --explorer --pin-data SHA: point DEST/site at this commit of the data repository (rewrites site/d/hosts.js and its MANIFEST.tsv line; publish.ps1 does it) |
| `--pin-data-dd` | none | - | - | export DEST --explorer --pin-data-dd SHA: the same for the optional data_dd repository |
| `--site-url` | none | validate, vault, map, explorer | - | the explorer's web address, which the validation report, the vault, the map, the look-ups and the explorer link to (default: the GitHub Pages address of this code's repository, https://OWNER.github.io/REPO/, read from `git remote get-url origin`; 'none': no site, the links name the local files) |
| `--with-pooled-r` / `--no-pooled-r` | off | explorer | - | explorer: also d/pooledr.js, a helper that ranks every gene by pooled-profile correlation (about 40 MB on the real data) |
| `--pages-max-mb` | none | - | explorer | explorer: the most the web volume may hold, in MiB of 1,048,576 bytes (default 905 MiB = 0.949 GB: GitHub Pages publishes sites up to 1 GB, so the default leaves about 50 MB to spare). Above it, parts move to the data volume; nothing is dropped. If moving is not enough, the stage stops and says what is too large |
| `--response-drugdoses` | 10 | comparisons | comparisons | comparisons: drug-doses selected per gene for its responses (a number 1..D, or 'all' = D) |
| `--plate-factor-min-cpm` | 0.0 | effects | - | effects: tokens whose pooled CPM is below X are left out of the median ratio that gives each plate-dose group's factor (default 0: every token; the e1e107c method used 2) |
| `--allow-token-overflow` | off | build | - | build: drop list entries whose token id is outside the gene metadata's range and record their count (default: stop) |
| `--with-line-dd` / `--line-dd` / `--no-line-dd` | off | explorer | - | explorer: also the y/ files (per drug-dose, every token's lfc and z in every line with their twins lfc_W0, lfc_raw, z_unscaled, float16) in the volumes data_dd_<k>; export --explorer: publish them too |
| `--data-url` | none | explorer | - | explorer: the base URL of the data volumes, with {volume} for the volume name (default: https://raw.githubusercontent.com/OWNER/REPO-data-<k>/main/ for volume data_<k> of this code's repository: the repositories export --explorer names) |
| `--no-split` | off | - | - | export: list files above --max-file-mb as left out (with bytes and reason) instead of splitting them into <name>.part<k> files (commands: export) |
| `--hash` | off | - | - | export: compare unchanged files by sha256 too (not only size and time) and hash the release assets (commands: export) |
| `--wide` | off | - | - | look-ups: every column and every character (no column left out for the terminal width, no text cut); the default when the output is not a terminal (commands: gene, drug, line, pair, module, similar, signature) |
| `--single-lines` | off | - | - | gene: also the single (drug-dose, line) cells of tables/drug_line_top.parquet by stored rank, first --top rows (commands: gene) |
| `--list` | off | - | - | sources: print only the include patterns of the Tahoe files to download, one per line (commands: sources) |
| `--dims` | 64 | embed | embed | embed: embedding dimensions requested (k in force = min(dims, fit tokens - 1, fit contexts - 1)) |
| `--min-active` | 10 | embed | embed | embed: fit-set rule of the drug-doses: called tokens >= N, or >= 2 lines with N tokens at abs per-line z >= 5 |
| `--min-responsive` | 5 | embed | embed | embed: fit-set rule of the tokens: hits (abs per-line z >= 3) at the lines of the fit drug-doses >= N |
| `--space-uncorrected` | off | embed | embed | embed: also refit the space on the uncorrected input (files *_refit_unscaled) |
| `--relations-top` | 100 | relations | relations | relations: partners written per token (a number, or 'all' for every ordered pair: every row is held in memory, n_v (n_v - 1) x 220 bytes; small data only) |
| `--json` | off | - | - | dossier and look-ups: print the sections as JSON (numbers as stored; NaN as null, infinities as the strings 'inf' and '-inf') (commands: dossier, gene, drug, line, pair, module, similar, signature) |
| `--truth` | none | - | - | ground_truth.json of synthetic test data: read by the tests, not by any stage |
<!-- /gen:options -->

## 6. Windows commands

<!-- gen:windows-commands -->
```powershell
C:\tahoe\.venv\Scripts\python.exe -m tahoemap run --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap status --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap build --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap effects --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap tensor --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap tables --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap embed --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap relations --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap graph --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap comparisons --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap reference --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap xref --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap validate --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap vault --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap map --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap explorer --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap gene SYMBOL --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap drug DRUG --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap line LINE --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap pair SYMBOL SYMBOL --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap module N --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap similar DRUG DOSE --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap signature --up SYMBOL,SYMBOL --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap dossier gene SYMBOL --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap duplicate C:\tahoe\copy --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap export C:\tahoe\results --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe -m tahoemap sources --list --out C:\tahoe\out
C:\tahoe\.venv\Scripts\python.exe tests\run_tests.py --workdir C:\tahoe\test
& "C:\tahoe\mingit\cmd\git.exe" -C C:\tahoe\repo pull
```

The lines run from `C:\tahoe\repo`. The test line is the launcher's `test`; the git line is its `update` (MinGit's
`git.exe`, which is not on PATH; check the integration status first, as the section Update says). The stages, look-ups
and commands are those of `python -m tahoemap --help` at this commit.
<!-- /gen:windows-commands -->

A run works in its PowerShell window (Ctrl-C stops it; the same command continues from the finished stages). One
computing command at a time per output folder: a second `run` on the same `--out` stops while the first is alive
(`C:\tahoe\out\.pipeline.lock`; the message names the process). Windows cannot replace a file another program has
open: close what reads the output before a stage runs again on it. The explorer's web volume is limited by
`--pages-max-mb 905` (in MiB of 1,048,576 bytes: 905 MiB = 0.949 GB); above it, parts move to the data volume. Files
in use, interrupted runs and the other Windows cases: [testing.md](testing.md#9-windows-and-macos-files-in-use).

## 7. Update

```bash
tahoe update
```

`tahoe update` prints the branch and the commits that would come in, then runs `git pull --ff-only`. On the branch
`finalized` it pulls only when the integration delivery of the remote branch (`plan/deliveries/integration.md`) starts
with `STATUS: PASS`, and otherwise prints that file's first line; `--force` pulls without that gate. On Windows the pull
is the MinGit line of section 6 (or `git -C C:\tahoe\repo pull` with git on the PATH), run after checking the same
delivery file. After an update, `tahoe status` names the stages whose version changed; `tahoe run` reruns them and the
stages after them.

## 8. Export and publish

```bash
tahoe export DEST
tahoe export DEST --explorer
tahoe duplicate DEST --repo DIR
```

`export DEST` copies the shareable results of a finished run into a new folder: the stage outputs that are not the
build or the per-line arrays, with a `README.md` (folders, code version and commit, date, sizes, what was not copied),
`MANIFEST.tsv` (size and sha256 of every file) and `.gitattributes`. Files over 95 MiB are listed, not copied; paths
of the computer are written as `<out>`, `<data>` and `<cache>`. The folder can then be committed and pushed as a
branch of a repository (`git init`, `git checkout --orphan results`, `git add -A`, `git commit`, `git push`); the
command prints these steps with the folder in them.

`export DEST --explorer` prepares the explorer for GitHub Pages: `site/` (the pages), `data/` (hard links to the
output's data volumes), `publish.sh` and `publish.ps1` (the upload) and `PUBLISH.md` (the one-time settings: a public
data repository named after the code repository with `-data`, and GitHub Pages on the branch `site`). The export
checks that the files fit GitHub's limits and the disk; it uploads nothing. `publish.sh` (Windows:
`powershell -ExecutionPolicy Bypass -File DEST\publish.ps1`) uploads the data in parts, pins the pages to that data
commit and uploads the pages. After a later run, `export DEST --explorer --force` replaces only what changed.

| publishing the explorer (optional) | disk |
|---|---|
| page copies | the size of the web volume |
| data | hard links: no extra disk until a later run replaces the output's files |
| the upload's git folders (`data/.git`, `site/.git`) | about the size of the data and pages; they can be deleted once the pages are live |

`duplicate DEST` copies an output folder: the large arrays of the numeric stages are hard-linked when on the same file
system (else copied), everything else is copied, and `DEST/duplicated_from.json` records the copy; `--repo DIR` also
clones this code repository into `DIR`. A stage run on the copy replaces its own files and leaves the original's
unchanged.

## 9. Resources

Memory, disk and the largest temporary file per stage at the real width with default options, from each converted
stage's `need()` (the same numbers the preflight uses), or measured in [real-size.md](real-size.md) once recorded
there. Times come from [real-size.md](real-size.md); the download of section 3 needs its own disk unless the build
streams.

<!-- gen:sizes -->
At `common.REAL_DIMS` (G=62,713, N=1,344, L=50, D=1,132, DR=380, P=14, NP=67,200, VP=42, K=64) with default options; GB
= 1e9 bytes. The memory column is `need().mem_gb`: the memory one process holds at the smallest chunk sizes, the number
the preflight compares with `--memory-gb`. A stage can hold more: the build runs several worker processes of that size
at once, and chunk sizes grow with `--memory-gb`; the notes of each estimate below say where.

| stage | memory GB | disk GB | largest temporary GB | minutes | source |
|---|---|---|---|---|---|
| build | 1.75 | 16.88 | 0.00 | not measured | need() estimate |
| effects | 0.49 | 8.29 | 0.34 | not measured | need() estimate |
| tensor | 0.66 | 105.26 | 0.00 | not measured | need() estimate |
| tables | 0.43 | 5.18 | 0.00 | not measured | need() estimate |
| embed | 1.02 | 0.25 | 0.00 | not measured | need() estimate |
| relations | 1.72 | 0.47 (bound 0.62) | 0.00 | not measured | need() estimate |
| graph | 1.74 | 0.59 (bound 7.26) | 0.00 | not measured | need() estimate |
| comparisons | 2.24 | 9.29 (bound 18.97) | 1.40 | not measured | need() estimate |
| reference | 1.27 | 0.21 (bound 0.57) | 0.08 | not measured | need() estimate; downloads cache 0.25 GB |
| xref | 2.42 | 6.43 (bound 18.90) | 0.50 | not measured | need() estimate |
| validate | 1.05 | 1.36 (bound 5.48) | 0.68 | not measured | need() estimate |
| vault | 0.97 | 2.81 | 0.00 | not measured | need() estimate |
| map | 1.02 | 0.27 | 0.00 | not measured | need() estimate |
| explorer | 2.29 | 61.25 (bound 132.11) | 0.00 | not measured | need() estimate |
| 14 estimated stages | 2.42 (largest) | 218.54 (sum; bound 322.83) | - | - | sum of the rows above |

Notes of the estimates (each stage's `need()` notes; counts that depend on the machine are evaluated for 4 CPUs and 15
GB of physical memory, `--memory-gb` default 12; "here" in a note means that machine):

- build: workers = min(CPUs, (memory_gb - 0.23) / 1.734 GB) at these dims: 4 here; memory above is one worker's (in this
  process); 4 workers hold about 7.17 GB
- effects: largest working set of the other steps (pass 2a): 0.157 GB
- effects: chunk sizes grow with --memory-gb (common.chunk_size)
- tensor: R and R_W0 34 GB (float32) unless --no-well-tensor; DDL 71 GB float32 (35.5 GB float16)
- tensor: dense float16-clipping masks at these dims: 0 of 2 (levels of at most 268,435,456 positions are stored dense,
  C4.4)
- tables: peak phase E
- tables: legacy drug_effects.parquet counted while legacy units exist
- embed: peak phase P
- embed: X is never materialised (matrix-free operator)
- embed: phases (GB): A 0.375, B 0.372, S1 0.487, S2 0.746, P 0.939, M 0.645
- relations: peak phase F
- relations: rows bound 6,271,300 (every token with a vector)
- graph: peak phase T
- graph: module arrays at NM_DESIGN = 1000 modules (design estimate); bound at floor(G / MIN_MODULE) = 12,542
- comparisons: estimates: S0 = round(0.319 G) = 20,005, T_r = 300 S0, R2 = 2 G min(top, G - 1) = 12,542,600
- comparisons: load: 0.946 GB
- comparisons: A selection: 0.389 GB
- comparisons: B stream: 0.649 GB
- comparisons: C correction: 0.938 GB
- comparisons: D sets: 1.259 GB
- comparisons: E set tests: 2.113 GB
- comparisons: F families: 2.156 GB
- comparisons: G pairs: 1.091 GB
- comparisons: G level_dd: 1.727 GB
- comparisons: response_drugdoses 10: each G x K x L float32 array 0.125 GB (all = D at the real size: about 14 GB each)
- reference: downloads counted only when not cached; row counts from the cache sidecars when present, else NEED_PLAN
- reference: phases (GB, with the interpreter): gene_tables 0.766, string 0.902, compara 1.156, legacy 1.267; peak
  legacy
- reference: counts: gtf 63,000 (plan), hallmark 10,000 (plan), hgnc 45,000 (plan), lines 13,720,000 (plan), links
  6,860,000 (plan), members 515,000 (sum), ncbi 45,000 (plan), pairs 1,500,000 (plan), proteins 19,622 (plan), reactome
  460,000 (plan), rows 3,000,000 (plan), uniprot 20,500 (plan)
- xref: effects: peak hold E4 dense (dd, gene) flag pass
- xref: 2 modules, 2090 graph modules
- xref: crossref: peak hold F pair flags
- xref: 6,271,300 gene pairs, 1,000 tests
- xref: genotype: xref/genotype/units.parquet absent: U_d is the plan value
- xref: genotype: comparisons/line_sets.parquet absent: S0 is the plan value
- xref: genotype: phase T reads comparisons.need: E set tests: 2.113 GB
- xref: genotype: R records and definitions 0.184 GB
- xref: genotype: T tests (one block) 2.339 GB
- xref: genotype: Q families 1.028 GB
- xref: genotype: O organ tables 0.201 GB
- xref: genotype: U_d 400 (plan), pseudo units 60, S0 20005, Q 25
- validate: validate: lists not counted (reference and xref outputs absent): S estimated
- validate: validate: units, enrichment rows and arm rows not counted (graph or embed outputs absent): estimates
- validate: validate: genotype units not counted (xref/genotype absent): U_g estimated
- validate: validate: A lists 0.278 GB
- validate: validate: B list statistics and null 0.328 GB
- validate: validate: D list x drug-dose 0.432 GB
- validate: validate: P list pairs 0.416 GB
- validate: validate: E enrichment 0.972 GB
- validate: validate: R arm tokens 0.574 GB
- validate: validate: C classes 0.528 GB
- validate: validate: U unit x list 0.750 GB
- validate: validate: L suite tables 0.546 GB
- validate: validate: S 4100, M 235, A 705, U_g 460, n_max 2500, n_arm 2000, E_rows 722625 (estimate), X_rows 25085200
  (estimate)
- vault: 62713 gene notes, 0 tie-group notes, 235 modules
- map: 235 modules, 600000 graph edges, 0 record flag positions
- explorer: data volumes of at most DATA_VOLUME_MAX_MB MiB; bytes from the routed sources
- explorer: passes (GB): step B, pass g: a block of tokens (0 B per token) x 3: 0.000; step B, pass x: a block of tokens
  (1,431,893 B per token) x 3: 1.100; step B, pass xg: a block of tokens (396,662 B per token) x 3: 0.750; step C: 16
  drug-doses of every dd-first array and table x 3: 0.461; one part written from rows read lazily (32 MiB x 10): 0.336;
  the map data parsed for the copy (at most 20 MiB x 9): 0.189; the cross-reference search terms (G x 20 x 200 B): 0.251
<!-- /gen:sizes -->
