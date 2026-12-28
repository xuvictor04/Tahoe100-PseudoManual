# Testing

How the tests of this repository run, what their statuses mean, and the rules for running them on a shared machine
and on Windows. The contract (`plan/spec/01-contract.md`, sections 5.7, 4.6, 8.6 and 9) is the reference; this page
states the same rules for someone running the tests.

## 1. Commands and times

Times are from `test_results.json` of a seed-0 run on a 4-CPU Linux machine (fixture width: 6 plates of 96 wells, 18
lines, 1,202 gene tokens), with `TAHOEMAP_TEST_MEMORY_GB=6`.

| Command | What it runs | Time |
|---|---|---|
| `python3 tests/run_tests.py --seed 0` | generates the synthetic data (cached), runs the pipeline once, then every legacy block and every discovered test | 4 to 7 min (data about 0.5 min when not cached, pipeline 0.8 to 1.7 min, checks 3 to 5 min) |
| `python3 tests/run_tests.py --list-blocks` | prints every legacy block id with its file, owner, platform and aliases | seconds |
| `python3 tests/run_tests.py --list-tests` | the discovered tests and their `TEST` dicts | seconds |
| `python3 tests/test_harness.py` | the harness's own rules test (comparison controls, relabelling, statuses, retire entries, generator, the memory of a comparison, the peak measure, the inert blank rule, the words of the harness's texts) | about 0.5 min (29 s at seed 0) |
| `python3 tests/test_invariance.py --to <stage>` | the variants of section 6 against the base run | one pipeline run per variant; SKIP while no stage up to `<stage>` is converted |
| `python3 tests/test_inert.py --to <stage>` | the inert modes of section 6 against the base run | one pipeline run per mode; SKIP while no flag unit exists |
| `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages <list> --genes 62713 --zero-read-tokens 200 --low-read-tokens 200` | each stage at real width against its `need()` (section 7) | generator about 1 min (peak 1.11 GB, 0.52 GB of data); each stage its own time |
| `python3 tests/test_windows.py` | the Windows cases (simulated on POSIX, real on Windows) | under 1 min |
| `python3 tests/test_export.py`, `tests/test_explorer.py`, `tests/test_explorer_browser.py` | the export and explorer cases alone | 0.5 to 2 min each |

Each command takes `--workdir W`; without it the work folder is `$TAHOE_TEST_DIR`, else
`<system temp folder>/tahoemap_test_<8 hex>`, one folder per checkout (section 8).

Optional packages for the browser tests and for peak memory on Windows:
`python -m pip install -r tests/requirements-test.txt` and `python -m playwright install chromium`.

## 2. Statuses

Every check has one block id, `<file stem>::<name>`, and one status:

| Status | Meaning |
|---|---|
| PASS | the check ran and held |
| FAIL | the check ran and did not hold, raised an exception (the traceback is printed), or returned `None` |
| SKIP | the check could not run; a reason is required (a SKIP without one is a FAIL). Counted. In integration mode a SKIP of a required check is a FAIL |
| WARN | only for checks the harness lists by name as not required (`_helpers.NON_REQUIRED_WARN`); a WARN of any other check is a FAIL |
| LEGACY | a strict check applied to a module that is not converted yet; counted; a FAIL in integration mode |
| RETIRED | the block has a retire entry and its replacement passed in the same run (the block is not executed) |
| RETIRED_PENDING | the block has a retire entry and the replacement's file does not exist yet; a FAIL in integration mode |

One rule maps every return form to a status (`_helpers.to_status`): `True` PASS; `False` FAIL; `("skip", reason)` or
`raise _helpers.Skip(reason)` SKIP; `(bool, detail)` PASS or FAIL with the detail; `"warn"` or `("warn", detail)`
WARN for a listed block (FAIL for any other); an exception FAIL with its traceback. A `SystemExit` raised inside a
block (a command called in process that exits) is that block's FAIL with its message, not the end of the run.
A check declared for one platform (`TEST["platform"]` or a block's platform: `windows` or `posix`) gives SKIP
"platform: <p> only" on the other one; that SKIP is not required in integration mode.

`run_tests` prints one line per check, then the counts of every status, and writes `W/test_results.json` (format 2:
seed, variant, integration, commit, landed packages, counts, seconds, and every result). Its exit code is 1 when any
check is FAIL.

## 3. Integration mode

`python3 tests/run_tests.py --integration` or `TAHOEMAP_INTEGRATION=1`. Required SKIP, LEGACY and RETIRED_PENDING
become FAIL, and the tests with `required = "integration"` run (in normal mode they run only when named with
`--only`). Before the round that converts the first stage, `test_invariance` and `test_inert` give SKIP outside
integration mode (there is no converted unit to compare).

## 4. Retire files

A package that changes what a legacy block asserts retires the block in `tests/retire/<package>.txt` (the format is
in `tests/retire/README.md`). One entry per line, four tab-separated fields:

```
<block id>	<replacement test id or ->	<until package or ->	<reason: audit item ids>
```

- Matching: an entry names a block id or one of its aliases (the printed labels of the block at e1e107c) exactly, or
  a unique prefix of at least 20 characters after `::`. An entry that matches no block, or several, is a FAIL.
- The replacement is `<test file stem>::<check name>`; `-` only for a block that tests a deleted feature.
- `until`: the package whose landing ends the entry; from then on the block runs again.
- Status of a retired block: RETIRED when the replacement passed in the same run, FAIL when it ran and did not pass,
  RETIRED_PENDING when its file does not exist yet.
- The inventory of legacy blocks is `tests/retire/blocks.tsv` (id, aliases, owner, platform), written by
  `run_tests.py --list-blocks --write` and checked by `test_harness::blocks_inventory`.
- A legacy test file that its owner deletes needs a retire entry for each of its blocks.

## 5. Discovery

`run_tests` runs every `tests/test_*.py` file that has a module-level `TEST` dict and a `run(ctx)` function:

```python
TEST = {"package": "tables", "kind": "unit", "required": "land"}    # kind: unit | output | pipeline
def run(ctx):                                                       # ctx: _helpers.Ctx
    return [("name", True), ("other", (False, "detail")), ...]      # or a list of _helpers.Result
```

`required` is `land` (runs in every run), `integration` (runs in integration mode or when named) or `none`. Optional
keys: `platform` (`any`, `windows`, `posix`). `ctx` carries the repository, the work folder, the seed, the data folder,
the seed's finished OUT, the truth file, the integration flag, the variant and the landed packages; `ctx.planted()`
maps base identities of the truth to the labels and indices of the run (`_helpers.Planted`).

## 6. Variants and inert modes

`tests/relabel_synthetic.py` writes each variant of the synthetic data; `tests/compare_outputs.py` compares the
variant's OUT with the base OUT, unit by unit, after mapping the labels back. relabel_synthetic reads whole columns
of the data files: measured peak at fixture width P 0.66 GB (42 s), K 0.61 GB (9 s), at real width (62,713 tokens)
P 0.70 GB (52 s), K 0.67 GB (11 s); 80 10.5 expects under 0.2 GB, which is not met (it fits the 6 GB budget). The
generator writes 0.34 GB of data at fixture width (peak 0.96 GB, 30 s) and 0.52 GB at real width (peak 1.11 GB,
51 s).

| Variant | What changes | Options | Numeric stages | reference, xref | validate, vault, map, explorer |
|---|---|---|---|---|---|
| R | random labels for genes, drugs (vehicle kept), lines, plates and samples, in the data and the cell-line metadata only | - | all SAME after mapping | non-xref roles SAME; xref units SAME or XREF_LABEL | non-xref units SAME after mapping; xref-role units SAME or XREF_LABEL |
| N | new names for the same entities, consistently in data, metadata, reference cache copy and truth | - | all SAME | SAME except RULE units | SAME except RULE |
| K | existing names permuted among entities of one kind (vehicle kept), consistently everywhere | - | all SAME | SAME except RULE units | SAME except RULE |
| K:options | as K | `--with-suite-lists --with-tahoe-de --exclude-plates <label of plate index 0>` on both sides (the variant names the same plate by its variant label) | all SAME | SAME except RULE units | SAME except RULE |
| P | token ids permuted, rows inside files shuffled, file, sample and metadata row order permuted | - | all SAME (token_id mapped) | all SAME | all SAME |
| D | the vehicle label renamed | `--vehicle <new>` | all SAME except option units of the vehicle (OPTION) | as numeric | as numeric |
| S | the same rows in a different number of files and row groups | - | all SAME | all SAME | all SAME |
| X | reference cache emptied of its gene and drug records (files kept) | `--with-suite-lists` | all SAME | schema only | schema only |
| chunks:min, chunks:7 | none | `TAHOEMAP_TEST_CHUNKS=min` / `7` | all SAME | all SAME | all SAME |

In K and N a difference is allowed only in a unit with a label rule (status RULE), a row of a file with a row rule,
or a span of a text with a text label rule; any other difference is a FAIL. Three further rules (amend-r5):

- In N and K the files of a flag whose registry source starts with `xref:` or `suite_list:` (mask, record columns
  and rows) and the flag-role columns of its package's files are RULE on difference, the rule naming the flag
  (in R and X: XREF_LABEL; request xref--4; control 35).
- In every invariance variant an xref-role column whose differing rows all have a gene key that is, in either run,
  the representative of a gene tie group of more than one token is EXCLUDED_LABEL (counted and listed, not
  failing; the detail names the tie groups): which member represents the group follows the labels (request
  xref--6; control 36).
- With a plate map (K) the plate labels of `--exclude-plates` (and its legacy alias) in `run_options.json`, a
  stamp's options and the record a stage returned are compared mapped variant -> base; a stamp's row count
  `info.rows.<file>` takes the status of the rows of that file when they are RULE or XREF_LABEL; the stamps are
  compared after the stage's files (request xref--8; control 37).

Rules for the Markdown notes and canvases of stage vault (amend-r6, request vault--1; controls 38-41):

- A file named by a label placeholder (`{gene}`, `{line}`, `{drug}`) is paired through every label field of its
  entity (a line note is titled by cell_name), the part before a key suffix ` (col <n>)`, ` (drug <n>)`,
  ` (line <n>)`, and each part of a `;` run of symbols (the parts sorted on both sides).
- In a labels_mapped Markdown text, token ids (a column headed `token_id`, a line `token_id: <n>`) are mapped
  through the token_id map (variant P permutes them); consecutive table rows of one gene_key tie group (a
  `gene_key_tie_group` column, or a tie-group note `[[T<col>]]` in a `note` column) are compared as a multiset with
  their col cells replaced by the group.
- Canvas node and edge texts are normalised as labels_mapped text (`;` runs of symbols sorted, labels of tied tokens
  replaced by their group) before the multiset compare.

Rules for the console texts of the dossier and look-ups (amend-r7, request lookups--6; controls 43-44):

- In R, X, N and K the ids of flags whose registry source starts with `xref:` or `suite_list:` (flags computed from
  cross-references) are removed from every cell of a Markdown column headed `Flags` or `Flags <name>` and from
  every line starting `Flags:` (a legend line `Flags: <id>: ...` of such an id whole) in both texts, Markdown files
  included; when the removed ids differ the text gets a unit `xref flag ids`: XREF_LABEL in R and X, RULE in N and
  K (the rule names the ids).
- Inside a run of one gene_key tie group (a `gene_key_tie_group` column) the cells of the order-role columns
  (FileSpec role `order`: rank, rank_ba, mutual_rank, member_order; an array of that role by its name, e.g.
  component_gene_rank) are relaxed like the col cells: a stored order follows col inside the group.
- `test_invariance --dossier / --lookups` compares the texts with the label rules of `xref_registry` (a differing
  cross-reference span is RULE in N and K) and with both OUT folders, so the labels of tied tokens map to their group
  (request tables--4); `test_inert` passes the OUT folders too.

Inert modes (environment variables read by `tahoemap.flags` at each call) change only the flag layer; every unit
that is not a flag must stay SAME, and the flag layer must change:

| Mode | Setting | Effect |
|---|---|---|
| blank | `TAHOEMAP_FLAGS_TEST=blank` | every flag mask is all False; a change is required only when a flag unit of the compared stages holds a set value in the base (`compare_outputs.flag_units_set`: units of role flag or flag_tally, rows of flag record tables) |
| random:1 | `TAHOEMAP_FLAGS_TEST=random:1` | each mask drawn at random, seeded per flag id and level (fixture width only) |
| extreme | `TAHOEMAP_FLAG_THRESHOLDS=extreme` | every threshold set to a distinct large negative value |
| min_cells | `--min-cells 1` and `--min-cells 100000` | two runs, each compared with the base; option units by the OPTION rule |
| `<mode>:options` | as the mode, with the option base on both sides | from the xref package on |

The generator's choices (which genes, drugs, lines and wells carry each planted signal) are fixed for a seed. They
are not part of the label test: the variants rename and reorder the same data, they do not draw new data.

How `compare_outputs` reads the two runs:

- Files: the FileSpecs of the compared stages, plus the FileSpecs without a stage (`run_options.json`, the stamps
  `stages/<stage>.json`) whenever a stage is compared; a stamp only with its own stage. A file no FileSpec matches is
  EXTRA. Variant X compares the numeric stages (`common.NUMERIC_STAGES`) and lists the others in the report as
  `schema_only`; `test_invariance` then runs `schema_complete` on them.
- Tables: rows are aligned by the key columns (integer keys combined into one number, other keys coded), one sort and
  a binary search per side; values are compared in chunks of 1,048,576 rows; rows of a tie group are compared as
  multisets. Parquet columns are read row group by row group.
- Arrays (`.npy`, `.npz` members): read block by block with plain reads (a memory map would count every touched page
  as resident memory); key-holding arrays are mapped through `keys.tie_rep` (toy outputs of the controls, which hold
  no key tables: the `tie_rep=` they pass, or the identity); an axis with a tie group is ordered
  inside each group (the groups of both runs together) before the blocks are compared; the scale `s` of 80 2.3 is the
  exact 99th percentile of `|base|`.
- Containers (a FileSpec with an `inner` set, kind `tsf`, `html` or `js`): each side is decoded into a folder and the
  inner set (`schema.load().inner_specs[<inner>]`) is compared as a tree: a TSF shard gives `<array>.npy` per array,
  `<table>.parquet` per table, `meta.json` and `header.json`; a page gives the keys of its `tm-data` block as
  `<key>.json` (or `<key>.parquet` when the set declares it), and the page without the block is compared by its text
  rule; a script holding a `TAHOE_SHARD` line is decoded as a TSF shard, any other script by the JSON arguments of its
  call. No inner set, an undeclared set, another kind or a missing decoder: NOT_COMPARED with the reason.
- Memory (80 2.6), checked by `test_harness::compare_memory`, each case in a child process: a table of 5,000,000 rows
  with three key columns, rows permuted (bound 0.3 + 3 x rows x 8 B x (keys + 2) = 0.90 GB; measured 0.556 GB, 2.3 s),
  and a 4000 x 20000 float32 array with a tie group of 200 genes, slices permuted (bound 1.0 GB; measured 0.199 GB,
  3.3 s).

## 7. The scale rule

`test_scale` runs each requested stage alone at real width (`--genes 62713`, of which 200 tokens have no read and
200 have 1 to 10 reads) with `TAHOEMAP_TEST_CHUNKS=min` and one worker, and checks it against the stage's own
`need()` (`common.mem_need`):

- memory: measured peak `<= 1.10 x need + 0.10 GB` and `need <= 3 x peak + 0.5 GB`;
- disk: final output bytes within 10 % + 1 MB of `disk_bytes` (keys with a `disk_bound`: measured `<=` bound);
  every file the stage writes must be covered by a `disk_bytes` key;
- temporaries: the largest size of each `tmp_bytes` entry within 10 % + 1 MB of it (polled every 0.1 s);
- time: minutes printed; over `--timeout-min` (default 360) is a FAIL;
- tokens: every added token is a row or column of every per-token unit, and the tokens without reads carry
  `no_reads_in_source` (block `test_scale::d5_tokens`).

Peak memory is measured on the child process tree (`_helpers.run_streamed`): on Linux VmHWM and the summed VmRSS of
the child's process group from `/proc` every 0.05 s (the parent's own memory is never counted: `wait4`'s
`ru_maxrss` keeps the high-water mark of the forked copy of the parent, so it is used only when it exceeds the
parent's mark); on Windows `psutil` `peak_wset`; elsewhere `ru_maxrss`, an upper bound. Each result names its method;
`test_harness::peak_measure` checks it (a parent holding 0.5 GB, a child running `pass`: under 0.1 GB).

A stage whose module is not converted has no `need()`: its block is LEGACY "need() missing". The generator itself is
checked against `gen_need` by the same memory rule (block `test_scale::generator`). `need()` at the real size
(`common.REAL_DIMS`) of every stage is written to `W/scale/need_real.json`. The run needs 35 GB of free disk (one
real-width OUT to comparisons is about 25 GB), else SKIP.

## 8. Shared machine

- One work folder per checkout: `<system temp folder>/tahoemap_test_<first 8 hex of sha1 of the checkout path>`, so
  two worktrees never share data or OUT.
- One real-width run at a time: `test_scale` and every `test_invariance` / `test_inert` run with `--genes` hold
  `<system temp folder>/tahoemap_heavy.lock` for their whole duration; a second one waits and prints every 60 s who
  holds the lock and since when.
- Memory budget: every pipeline run of a test passes `--memory-gb` from `TAHOEMAP_TEST_MEMORY_GB` (default 6). On a
  machine shared by two test runs, keep the sum of the budgets below the physical memory.
- Process trees of a run that times out are ended as a group (POSIX: the process group gets SIGTERM, then SIGKILL
  after 10 s; Windows: `taskkill /T /F`).
- `_helpers.remove_tree` removes only paths inside the work folder or the system temp folder.

## 9. Windows and macOS: files in use

Windows (and, for some operations, macOS) keeps a file open while it is memory-mapped or read by another program,
and an open file cannot be replaced or deleted there. The code and the tests follow these rules:

- Close every memory map (`common.close_memmap`) before `os.replace` or a delete of its file, including inside loops
  that flush and reopen arrays; an unreferenced `np.memmap` stays open until it is collected.
- Write a new file as `<name>.tmp` and then `os.replace` it (`common.replace_file`); `replace_file` and
  `remove_file` retry for a few seconds and then stop with a message that names the file and says that another
  program has it open (a spreadsheet, an editor, a sync or antivirus tool). Nothing is lost: run the command again
  once the file is closed.
- Hard links: `duplicate` and the test variants link files instead of copying them when the copy is on the same
  volume. A hard-linked file is the same file in both places, so it is never written to: a changed file is written
  as `<name>.tmp` and replaced, which breaks the link. Do not rerun a stage in one copy while a look-up reads the
  other.
- Paths are compared after `os.path.normcase(os.path.realpath(...))`; both `/` and `\` are accepted on Windows.
- Read-only files (git objects) are made writable before a delete (`remove_tree`).
- `tests/test_windows.py` simulates these cases on POSIX (it patches `os.name`) and runs them on the real system on
  Windows, where a memory map that blocks `os.replace`, a file held open by a second process, a 250-character path,
  a junction and read-only files are exercised.
