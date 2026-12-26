# Independent review: package docs (obj/docs, head c3977e74)

Reviewer checks run (all with `TAHOEMAP_TEST_MEMORY_GB=6`, on a `git archive obj/docs` copy and on the worktree):
- `python3 tests/test_docs.py`: 14 PASS (reproduced; also from another cwd, with `TAHOEMAP_TEST_CHUNKS=min` and `=7`,
  and with `common.physical_memory_gb` patched to 4/16/64 GB and `os.cpu_count` to 1/4/32: `generated_current` PASS,
  so the generated blocks do not depend on the machine).
- `python3 tests/test_contract.py --static`: 17 PASS, 1 FAIL (`deprecated_unused`, the same on finalized), 11 LEGACY:
  as delivered.
- Negative controls (a copy of the tree with a sentence "GCLC rises 40% under Bortezomib in A549 cells.", a code block
  with `tahoe gene GCLC`, `tahoe frobnicate`, `similar Bortezomib`, a dead anchor, `vault_seed`, `docs/review.md`,
  "causes a real effect" appended to docs/surfaces.md): no_banned_words, no_deleted_names, links_resolve,
  commands_exist, no_run_results, examples_placeholders each FAIL as they should.
- Own recomputation: every `gen:params` row of method.md (111 rows) equals `schema.param(name)`; every Param of the
  quoted text (PSEUDO_COUNT 0.5, LIB_PSEUDO 1.0, COMP_* , Q_CUT, LFC_MIN = log2(1.2), PLATE_SCALE_BAND 1.3, ...) equals
  its record; docs/files.md contains `schema.readme(stage)` of build, effects, tensor, tables, reference verbatim and all
  11 OUT-top FileSpecs; the options table lists every `--` option of `cli.make_parser()` (none extra); the physics
  formulas and the 11 constants match the page script of `tahoemap/html_map.py` (lines 2464-2631); every sentence of
  the spec analysis texts (10-core 9, 20-tables 8, 30-space 7, 40-comparisons 7, 50-reference-xref 9,
  60-validate-genotype 7, 70-surfaces 7) is in method.md / surfaces.md except the deviations the delivery lists.
- `python3 tests/run_tests.py --seed 0` (worktree, workdir under the reviewer's scratch folder): 178 PASS, 6 FAIL, 261 SKIP,
  16 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. 5 FAIL are the delivery's (pipeline / explorer step D, schema_complete,
  lists_off_on, explorer_command_line, deprecated_unused); the sixth, `test_windows::files`, comes from the reviewer's
  workdir path, which contains the word "review" (the check asserts `"review" not in text.lower()` on a message that
  holds the path): not a docs defect. `test_docs::*` 14 PASS, `test_windows::docs` RETIRED.
- Merge simulation with the round-4 sibling: docs-owned files copied onto `git archive obj/space` (f2be34b1), then
  `--regenerate` (5 files changed) and `test_docs`: 14 PASS.
- Memory: test_docs peak RSS 197 MB; no stage, so no need()/scale check applies.

## Findings

### DOCS-R1 - major - docs/DESIGN.md:223-224, tests/test_docs.py:934
- Rule: contract 8.5 (land checks) and 7.2 (a package changes only its own files): docs text must not break a later
  package's land.
- Problem: DESIGN 8 (hand-written, not a generated block) names `direction.py` and `direction_view.py`.
  `test_docs::no_deleted_names` refuses both names once explorer-data has landed (`DELETED_AFTER`), and explorer-data
  deletes the two modules in round 8 (contract 7.3). explorer-data cannot edit docs/DESIGN.md, so its land check
  (`run_tests` runs `test_docs`, required land) fails until a docs amendment, which only runs after the round. The
  check also matches by substring (`n.lower() in line.lower()`), so `tests/test_direction.py` in the generated
  test-commands blocks (README.md:221, docs/quick-start.md:80) also counts as `direction.py`.
- Check: copy of the tree with `tahoemap/schema_parts/explorer_data.py` added, `tahoemap/direction*.py` and
  `tests/test_direction.py` deleted and their blocks.tsv rows removed: `test_docs --only no_deleted_names` FAIL
  "docs/DESIGN.md:223: direction.py; docs/DESIGN.md:224: direction_view.py; docs/quick-start.md:80: direction.py".
  With only the marker added: 6 problems, among them README.md:221 `tests/test_direction.py`.
- Fix: replace the clause of DESIGN.md:223-224 by a generated status line (for example a `gen:stages explorer-data`
  text in PACKAGES_OF_TEXT: "the e1e107c reader modules of the direction stage: importable until package explorer-data
  lands" / "deleted by package explorer-data"), or drop the file names from the hand text; and match deleted names at
  path boundaries in `c_no_deleted_names` (`re.search(r"(?<![\w/.-])" + re.escape(n) + r"(?![\w-])", line, re.I)`
  for file names) so `test_direction.py` is not a hit of `direction.py`. Add the explorer-data case to the negative
  controls.

### DOCS-R2 - major - tests/test_docs.py:446-484 (gen:sizes; README.md 9, docs/quick-start.md 9)
- Rule: correctness of printed numbers (brief 2: memory targets; contract 2.8 preflight); A4 (nothing hidden).
- Problem: the sizes table prints `need.mem_gb` as the stage's memory. For build that is one worker's memory; the
  Need's own note says the build runs `workers = min(CPUs, (memory_gb - 0.23) / 1.734 GB)` workers at once. The table
  says build 1.75 GB "with default options" while a default build on this 4-CPU machine holds about 7.17 GB (4
  workers), more on a larger PC. Every Need note is dropped (also effects "chunk sizes grow with --memory-gb", tensor
  "R and R_W0 34 GB unless --no-well-tensor; DDL 71 GB float32"), so the reader cannot tell that the memory column is
  a minimum per process.
- Check: `common.mem_need("build", REAL_DIMS, opts)` with `opts = cli.make_parser().parse_args(["run", "--out", X])`:
  `mem_gb = 1.747`, `notes = ["workers = min(CPUs, (memory_gb - 0.23) / 1.734 GB) at these dims: 4 here; memory
  above is one worker's (in this process); 4 workers hold about 7.17 GB"]`; README.md:258 prints `| build | 1.75 |`.
- Fix: in `gen_sizes` add a "notes" column (or a list under the table) with each Need's notes, with the
  machine-dependent part replaced by the formula so the block stays machine-independent (for build: "per worker; the
  build runs min(CPUs, (memory_gb - 0.23) / 1.734) workers"), or print for build `mem_gb x workers` at a stated
  `--memory-gb`; state in the header that the memory column is the need at the smallest chunks (what the preflight
  compares).

### DOCS-R3 - minor - README.md:183, README.md:199, docs/quick-start.md:57, docs/DESIGN.md:20, :195, :230-232; tests/test_docs.py:688 (layout)
- Rule: "DO NOT HIDE INFO"; 11.1 (no deleted module stated); 11.4 (text of a later package "says it is not yet in
  force").
- Problem: these sentences state the converted behaviour as a fact at this commit, without the status line the other
  stage texts carry: "without the option none exists" (suite lists), "Suite lists and their classes appear in a run's
  outputs only when the run is given --with-suite-lists", "classes of the suite lists appear only with
  --with-suite-lists", D3 "removed: no folder ...", "The vault is built from the numbers and the schema", "the seed
  prose of the vault ... were removed". At this commit the legacy vault, validate and mechanisms still read
  `tahoemap/vault_seed/` and `drug_classes.json` on a default run, and the README layout (generated) leaves out the
  two folders that are still in the repository and still feed outputs (`tahoemap/review/`, `tahoemap/vault_seed/`).
- Check: run_tests seed-0 OUT (default options; `run_options.json` = {"min_cells": 10, "dims": 32}, no
  `--with-suite-lists`): `validation/report.md:198` "drugs: TOP1 poison (traps TOP1 on DNA) / TOP2 poison ...
  (tahoemap/data/drug_classes.json)"; `vault/Concepts/The p53 pathway.md` front matter `source:
  "tahoemap/vault_seed/notes/The p53 pathway.md"` (10 notes with a seed-folder source; 1,220 vault files name `vault_seed`). `ls -d tahoemap/*/` lists
  `review/` and `vault_seed/`; README gen:layout has no row for either.
- Fix: put the generated status of the owning package beside each of these sentences (`gen:stages vault`,
  `gen:stages xref`, `gen:stages validate-genotype` lines, as method.md does), e.g. "(in force once package vault
  lands; status: ...)"; let `gen_layout` list `tahoemap/review/` and `tahoemap/vault_seed/` while they exist ("e1e107c
  files, read by the legacy vault until package vault lands; deleted by it") and exempt the layout block from
  `no_deleted_names` until vault has landed (the same mechanism as `DELETED_AFTER`).

### DOCS-R4 - minor - tests/test_docs.py:231 (`tracked`), :688-700 (`_layout_paths`), tests/run_tests.py discover
- Rule: Windows / PC hazard: `tahoe test` (run_tests, required land) must not fail on a user's checkout because of
  local files.
- Problem: `tracked()` is a filesystem glob, not the git index. Any untracked `tahoemap/*.py` or `docs/*.md` on the PC
  (a scratch script, a local `docs/real-size.md` draft) changes the README layout block and fails two land-required
  checks.
- Check: `touch tahoemap/zz_local_scratch.py; python3 tests/test_docs.py --only generated_current,layout_complete`:
  FAIL "README.md: gen:layout differs from its regeneration at block line 36"; FAIL "missing row
  tahoemap/zz_local_scratch.py".
- Fix: list paths with `git ls-files` (`subprocess.run(["git", "-C", REPO, "ls-files", "-z", pattern])`, `/`
  separators on every OS) when REPO is a git checkout, with the glob only as the fallback outside git; the same for
  the `docs/*.md` rows and the folder rows.

### DOCS-R5 - minor - docs/quick-start.md:113, :121-125, :326 (and the generated `--stream` row, :176)
- Rule: correctness; 11.1 quick-start 3 ("include list from `python -m tahoemap sources --list`; source size").
- Problem: the PowerShell `hf.exe download` block is said to be "the same include list" but omits
  `metadata/pseudobulk_differential_expression/*`, which `sources --list` prints; a Windows user who later runs
  `--with-tahoe-de` has no DE table. The page also gives two download sizes: "about 340 GB" in prose (lines 113, 326)
  and "no 430 GB download" in the generated options row of `--stream` (cli help).
- Check: `python3 -m tahoemap sources --list` prints 6 patterns (the 6th:
  `metadata/pseudobulk_differential_expression/*`); quick-start.md:121-125 has 5 `--include`; `grep -n "340 GB\|430
  GB" docs/quick-start.md` gives 113, 176 (430), 326.
- Fix: generate the hf.exe line from `sources --list` (a `gen:` block, or add the sixth `--include` and a test that
  compares the two lists), and state one size with its source (or request cli/launcher owners to align 340 / 430).

### DOCS-R6 - minor - docs/method.md:211
- Rule: 11.1 "Entity names appear only in code examples, as the placeholders SYMBOL, DRUG, LINE, PLATE".
- Problem: "... salt-form names and TP53 status are cross-references" names a gene in prose (copied verbatim from
  20-tables 8). `no_run_results` does not see it (no number in the sentence) and `examples_placeholders` scans code
  blocks only.
- Check: scan of every docs-owned line for the gene symbols, drug labels and line names of
  `tests/tahoe_meta_snapshot.py`: one hit, docs/method.md:211 `TP53`.
- Fix: "... salt-form names and the genotype status columns are cross-references"; optionally extend
  `examples_placeholders` (or a new prose check) to snapshot names outside code blocks.

## Spec conformance (no finding)

All 108 items of `plan/spec/read/docs.md` Part E are done at the places the delivery names (checked by hand for the
by-hand rows: DESIGN 1-9, README 1-11, quick-start 1-9, method 1-6 in 12.1 order, surfaces.md, files.md); the
deletions are done; the deviations of delivery section 9 are reasoned (table rows and headings over 120 characters,
the five added block names, "no genotype value is assigned to it" for a banned word, the reference memory paragraph
pointing to the generated sizes, the physics constants from the page script until map registers Params with
request docs--1). Requests docs--1 and docs--2 are well formed; core--10 is applied (`grep -rn
"test_port\|port_from_old\|PORT_MANIFEST" README.md docs/` returns nothing). No model or vendor name in the docs;
'gpt-notes-approval' appears only as the quoted dataset column (11.3 allows it). test_docs.py: lines <= 120, no
banned word in its strings or comments.

## Answers of the builder (fix step, contract 8.1 step 6)

Branch `obj/docs`, fix commits dc05039f and 56811a54 (and the delivery commit after them). Every finding was reproduced
first (scratch folder `W` = `/tmp/claude-0/s/755430931814/scratchpad/work/docs`, copies under `W/fix/`), then fixed in
docs-owned files; one request filed (`docs--3`). `python3 tests/test_docs.py`: 18 PASS (14 before; 4 checks added:
`no_entity_names`, `download_sources`, `sizes_complete`, `negative_controls`); `--regenerate` leaves no diff.

A change of principle that answers R1, R3 and R4 together: every check except `generated_current` now reads a
docs-owned file as `--regenerate` would write it (`effective_text`: hand text plus regenerated blocks). A block made
stale by another package's land therefore fails only `generated_current` (which the land step clears with
`--regenerate`, contract 8.5 step 5), never `no_deleted_names`, `layout_complete` or `links_resolve`.

### DOCS-R1 - fixed
- Reproduced: on `W/fix/r1` (archive of c3977e74, marker `schema_parts/explorer_data.py`, direction files and their
  blocks.tsv rows removed) `no_deleted_names` FAIL with the reviewer's 3 problems (6 with the marker only). The same
  copy also showed `gen:versions` raising ImportError and `--regenerate` stopping half way.
- Fix: DESIGN 8 comparisons item no longer names the modules (`docs/DESIGN.md:248-251`); their status is the
  generated line `gen:stages direction-modules` (`LATER_DELETIONS`, `tests/test_docs.py:102`), which names
  `tahoemap/direction.py` and `tahoemap/direction_view.py` while they are tracked and says "deleted (package
  explorer-data)" once they are gone (DESIGN 8 and 9). `no_deleted_names` (`c_no_deleted_names`, `deleted_hits`,
  `deleted_names_for`, `name_hits`): hand text refuses every name of `DELETED_NAMES` and of `DELETED_AFTER` whatever
  has landed (hand text cannot change at the deleting package's land); generated blocks, read regenerated, refuse the
  `DELETED_AFTER` names of landed packages only; names match at path boundaries, case-insensitive
  (`(?<![\w.-])NAME(?![\w-])`: `tahoemap/direction.py` is a hit, `tests/test_direction.py` is not; the reviewer's
  `(?<![\w/.-])` would have missed `tahoemap/direction.py`). `DELETED_AFTER["comparisons"]` is now `direction.md`
  (relative links from docs/ included). `--regenerate` keeps a block whose generator fails, writes the others and
  exits 1 naming the block; `gen:versions` reports a module that does not import in its row.
- Test: `negative_controls` (R1 cases: hand text with both names and nothing landed -> 2 hits; generated
  `tests/test_direction.py` and `tahoemap/direction.py` rows -> 0 hits before explorer-data lands, 1 hit
  (`tahoemap/direction.py`) after). Simulation of explorer-data's land on a git copy (`W/fix/r1git`) and a non-git copy
  (`W/fix/r1nogit`) of the fixed tree, before `--regenerate`: `no_deleted_names`, `layout_complete`, `links_resolve`
  PASS; only `generated_current` FAIL (stale blocks), as designed; after `--regenerate` the one remaining FAIL is
  `analysis_inventory` "output explorer/* matches no FileSpec" (the stand-in marker declares no FileSpec; the real
  explorer-data does). Comparisons' land simulated (`W/fix/cmp`, marker + `docs/direction.md` deleted): no FAIL from
  the README layout row of `docs/direction.md` before `--regenerate`.

### DOCS-R2 - fixed
- Reproduced: README.md:258 `| build | 1.75 |` with the need() note dropped.
- Fix: `gen_sizes` (`tests/test_docs.py:631`) states in its header what the memory column is (`need().mem_gb`: one
  process at the smallest chunk sizes, the number the preflight compares with `--memory-gb`; the build runs several
  workers of that size, chunk sizes grow with `--memory-gb`) and lists under the table every note of every estimated
  stage's need(), verbatim (README.md:296-313, docs/quick-start.md:367-384: build workers and their total, effects
  chunk sizes, tensor R / R_W0 34 GB unless `--no-well-tensor` and DDL 71 GB, tables, reference). The one
  machine-dependent part (the build's worker count) is evaluated for a stated reference machine (`REF_MACHINE`: the
  plan's test machine, 4 CPUs and 15 GB, `--memory-gb` default 12; `reference_machine()` also unsets
  `TAHOEMAP_TEST_CHUNKS`), so the block is the same on every machine: "4 here ... 4 workers hold about 7.17 GB", with
  the formula `min(CPUs, (memory_gb - 0.23) / 1.734 GB)` of the note itself.
- Test: `sizes_complete` (both sizes blocks define the memory column and hold every need() note: 10 notes);
  machine independence checked by hand: `generated_current` and `sizes_complete` PASS with `os.cpu_count` /
  `common.physical_memory_gb` patched to 1 / 4 GB and 64 / 256 GB and with `TAHOEMAP_TEST_CHUNKS=min` and `=7`;
  with `REF_MACHINE` changed to 16 CPUs / 64 GB only the header and the build note change (14 workers, 24.51 GB).

### DOCS-R3 - fixed
- Reproduced: the six sentences, the default-run outputs the reviewer quotes, and the layout without
  `tahoemap/review/` and `tahoemap/vault_seed/`.
- Fix: generated status lines beside each sentence: `gen:stages suite-lists` (README 7 and 8, quick-start 2,
  DESIGN 1 and 7 and 9: "the e1e107c modules of packages space, comparisons, xref, validate-genotype, vault, map,
  lookups, explorer-data read `control_sets.json` or `drug_classes.json` with or without `--with-suite-lists` until
  their package lands"; `SUITE_LIST_PACKAGES` lists the packages whose e1e107c modules read the lists: embed,
  direction, mechanisms, validate, vault, html_map, query, explorer); `gen:stages review-seed` (DESIGN 1 below the D3
  row and DESIGN 9: the two folders with their tracked file counts, 3 and 116, "in the repository until package vault
  lands and deletes them; until then the e1e107c vault imports the first and copies the notes into `vault/`");
  `gen:stages vault` (DESIGN 8, "The vault is built from the numbers and the schema"); `gen:stages xref` and
  `validate-genotype` (README 7, DESIGN 7); `gen:stages tables`, `space`, `comparisons` (DESIGN 8 and 9). DESIGN 9
  says "are removed by decision D3" (not "were removed"). The README layout lists every tracked folder under
  `tahoemap/` (`tracked_dirs`), so `tahoemap/review/` and `tahoemap/vault_seed/` have rows ("e1e107c files of the
  review layer, imported by the e1e107c vault; deleted by package vault (decision D3)"; "e1e107c seed notes, copied
  into `vault/` by the e1e107c vault; deleted by package vault"); each module row of a package that has not landed
  ends "(e1e107c module until package P lands)". `tahoemap/review` and `vault_seed` moved from `DELETED_NAMES` to
  `DELETED_AFTER["vault"]`: refused in hand text always, in generated blocks once vault has landed.
- Test: `negative_controls` (R3 cases: a generated `tahoemap/vault_seed/` row is a hit once vault has landed; hand
  text naming it is a hit before); `layout_complete` now requires a row for every tracked `tahoemap/` folder.
  Simulation (`W/fix/cmp`): vault marker with the folders present -> `no_deleted_names` and `layout_complete` FAIL
  (vault must delete them); folders deleted -> both PASS before `--regenerate`.

### DOCS-R4 - fixed
- Reproduced: `touch tahoemap/zz_local_scratch.py` -> `generated_current` and `layout_complete` FAIL as reported.
- Fix: `git_files` / `tracked` / `tracked_dirs` / `is_tracked` (`tests/test_docs.py:276-342`) list paths from
  `git -C REPO ls-files -z` ('/' separators; files present on disk) when REPO is the top folder of a git checkout
  (`git rev-parse --show-toplevel`, compared by normcase/realpath; `TAHOE_GIT` names a git that is not on the PATH),
  and fall back to the file system outside git. Used for the layout's module, folder and docs rows, the
  test-commands block (a discovered test file or legacy script that is not tracked is left out), docs/real-size.md
  for the sizes block, and the integration-mode file list of `no_banned_words`.
- Test: `negative_controls` builds a temporary git repository with one tracked and one untracked module and asserts
  `tracked()` lists only the tracked one. By hand in the worktree: untracked `tahoemap/zz_local_scratch.py`,
  `tests/test_zz_local.py` and a `docs/real-size.md` draft with `status: measured` -> test_docs 18 PASS.

### DOCS-R5 - fixed (include list, one size in the docs' own text); cli help: request docs--3
- Reproduced: `sources --list` prints 6 patterns, the hf.exe block had 5; 340 GB at quick-start.md:113 and :326,
  430 GB in the generated `--stream` options row.
- Fix: the PowerShell command is the generated block `gen:download-windows` (`gen_download_windows`): one `--include`
  per line of `python -m tahoemap sources --list` (run from the repository; the DE pattern included), the dataset id
  and the size from the launcher (`hf download tahoebio/Tahoe-100M`, "the download needs ~340 GB"). The hand text no
  longer states a size (quick-start 3 points to the generated line; quick-start 9 says the download of section 3 needs
  its own disk). The `--stream` help is the contract's (`tahoemap/cli.py:78`); request `plan/requests/docs--3.md` asks
  its owner to use the launcher's figure, and the docs follow at the next `--regenerate`.
- Test: `download_sources`: every `hf download` / `hf.exe download` command in the docs passes exactly the `sources
  --list` patterns in order, and hand text states no download size other than the launcher's; its detail names the
  cli figure while it differs ("cli --stream help names 430 GB (request docs--3)"). `negative_controls` parses a
  planted two-pattern command.

### DOCS-R6 - fixed
- Reproduced: docs/method.md:211 `TP53`, the only hit of the snapshot names in docs-owned lines.
- Fix: "... salt-form names and the genotype status columns are cross-references" (docs/method.md:211).
- Test: `no_entity_names`: no gene symbol, drug label or line name of `tests/tahoe_meta_snapshot.py` in any line of a
  docs-owned file outside its code blocks (code blocks: `examples_placeholders`); 0 hits in 6,165 lines (394 names).
  `negative_controls` plants "salt-form names and TP53 status" in prose (found) and `tahoe gene TP53` in a code block
  (not this check's). The name matching is one compiled pattern per name set (same hits as the per-name search on
  every line of docs/*.md, README.md and the snapshot file; test_docs 12 s -> 4 s).

### Acceptance after the fixes (`TAHOEMAP_TEST_MEMORY_GB=6`)
- `python3 tests/test_docs.py`: 18 PASS (about 4.5 s); `--regenerate`: 0 files changed.
- `python3 tests/test_contract.py --static`: 17 PASS, 1 FAIL (`deprecated_unused`, the same on `finalized`), 11 LEGACY.
- `python3 tests/run_tests.py --seed 0` (commit 56811a54, workdir `W/rt`): 183 PASS, 5 FAIL, 261 SKIP, 0 WARN,
  16 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. Compared block by block with the delivery run (179 PASS): the only changes
  are the 4 new `test_docs` checks (PASS); the 5 FAIL are the delivery's (pipeline / explorer step D, schema_complete,
  lists_off_on, explorer_command_line: `tables--1`; deprecated_unused: `core--final` / `contract--final`).
- Docs-owned files on `obj/space` bc77f580: before `--regenerate` only `generated_current` FAIL; after it 18 PASS.

