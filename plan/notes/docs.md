# docs - build notes (round 4)

Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/docs, branch obj/docs; work folder
/tmp/claude-0/s/755430931814/scratchpad/work/docs (W).

## Status
- 02:25 UTC started fresh from finalized b103f489.
- 03:00 all owned files written; core--10 applied; requests docs--1 (map), docs--2 (vault) filed.
- 03:20 DELIVERED: plan/deliveries/docs.md committed (c3977e74); final run_tests at e34bf034 done.
- 04:16 fix step done (head 7971a0d4): review answered in plan/reviews/docs.md, delivery section 12.

## Done (item ids)
- All 108 items of the reading file (table in plan/deliveries/docs.md section 2).

## Decisions
- gen blocks added: files, layout, versions, params display, stages <package>.
- Table rows and headings are not wrapped; every other line <= 120 (test_docs::line_length).
- physics constants: map Params when map lands, else parsed from html_map.py `const S = {...}` and MAXD.
- vault_seed named as "the seed prose of the vault" (no_deleted_names refuses the identifier).
- method.md built from the reading file texts by W/tools/make_method.py (verbatim, edits listed in the delivery).

## Left
- nothing for the build step (review step may follow).

## Commands and counts
- test_docs: 14 PASS; --regenerate: 0 files changed.
- test_contract --static: 17 PASS, 1 FAIL (deprecated_unused: core--final/contract--final), 11 LEGACY.
- run_tests --seed 0 (final, e34bf034): 179 PASS, 5 FAIL, 261 SKIP, 16 LEGACY, 3 RETIRED (W/logs/run_tests_docs2.log;
  vs baseline: +14 test_docs PASS, test_windows::docs PASS -> RETIRED, test_harness::rules_tests_present SKIP -> PASS).
- run_tests --seed 0 (earlier, 13 checks): 178 PASS, 5 FAIL, 261 SKIP, 16 LEGACY, 3 RETIRED (5 FAIL = baseline:
  pipeline/explorer step D tables--1, schema_complete, lists_off_on, explorer_command_line, deprecated_unused).
- baseline on finalized: 165 PASS, 5 FAIL, 262 SKIP, 16 LEGACY, 2 RETIRED.

## Fix step (after the independent review)
- 03:36 UTC fix step started at obj/docs c3977e74; review copied to plan/reviews/docs.md in the worktree.
  Plan: reproduce R1-R6 on archive copies under W/fix/, fix in test_docs.py / owned docs, add negative controls,
  rerun test_docs, test_contract --static, run_tests --seed 0; answer in plan/reviews/docs.md; update delivery.
- 03:55 reproduced: R1 (archive copy W/fix/r1, marker explorer_data.py + direction files deleted: no_deleted_names
  FAIL DESIGN.md:223/224 + quick-start/README test_direction.py substring; also gen_versions crashes when
  direction.py is gone and comparisons has not landed), R6 (method.md:211 TP53, only hit). Design decided:
  hand text refuses every name a later package deletes; generated blocks are checked on their regeneration with the
  names of landed deleters (DELETED_AFTER gains vault: tahoemap/review, vault_seed); boundary matching;
  tracked() from git ls-files; gen:stages status lines for suite-lists / review-seed / direction-modules;
  sizes notes at a stated reference machine; hf.exe block generated from `sources --list`; request docs--3 (cli
  --stream help 430 GB vs launcher 340 GB); new checks negative_controls, sizes_complete, download_sources,
  no_entity_names.
- 03:52 fixes committed (dc05039f, 56811a54; pushed by wip_save): test_docs 18 PASS (4.5 s), --regenerate clean;
  simulations W/fix/r1git, r1nogit (explorer-data land: no_deleted_names PASS before regenerate), W/fix/cmp
  (comparisons + vault lands); untracked scratch files in the worktree: 18 PASS; sizes block equal under 1/4 GB and
  64/256 GB machine patches and TAHOEMAP_TEST_CHUNKS=min/7. test_contract --static: 17 PASS, 1 FAIL
  (deprecated_unused, as before), 11 LEGACY (W/logs/test_contract_static3.log).
- 03:53 run_tests --seed 0 started in background (W/logs/run_tests_fix.log, workdir W/rt; ~14 min). If the container
  restarts: rerun it. Left: review answers in plan/reviews/docs.md, delivery update, final save.
- 04:00 review answers (plan/reviews/docs.md "Answers of the builder") and delivery sections 1, 2, 9, 10, 11 updated
  and committed; left: run_tests numbers into delivery 7 + new section 12 and the review's acceptance paragraph.
- 04:14 run_tests --seed 0 (56811a54): 183 PASS, 5 FAIL, 261 SKIP, 0 WARN, 16 LEGACY, 3 RETIRED, 0 RETIRED_PENDING;
  vs the delivery run only the 4 new test_docs checks (PASS). obj/space bc77f580 + docs files: 18 PASS after
  --regenerate (before: only generated_current FAIL).
- 04:16 FIX STEP DONE: delivery sections 7, 9-12 and review answers committed (52a259eb, 7971a0d4); test_docs 18 PASS,
  --regenerate 0 changed. Responses: R1-R6 fixed (R5 with request docs--3 to contract for the cli --stream help).

## Independent review
- 03:13 UTC review started (head c3977e74). test_docs 14 PASS reproduced on an archive copy; generated_current PASS
  also with TAHOEMAP_TEST_CHUNKS=min/7 and physical memory patched to 4/16/64 GB (sizes block machine-independent).
- method.md: every sentence of the spec analysis texts (core 9, tables 8, space 7, comparisons 7, refxref 9,
  validate 7, surfaces 7) present verbatim except the listed deviations; params blocks: 111 rows equal schema.param.
- findings so far (03:25):
  - minor: README layout omits tahoemap/review/ and tahoemap/vault_seed/ (present, read by the legacy vault) and
    DESIGN 8/9 state their removal as done; test_docs `tracked()` uses glob, so an untracked tahoemap/*.py or
    docs/*.md makes generated_current/layout_complete FAIL (checked: touch tahoemap/zz_local_scratch.py -> 2 FAIL).
  - major candidate: gen:sizes prints build memory 1.75 GB = one worker's; need() notes say 4 workers hold 7.17 GB
    here (workers = min(CPUs, (memory_gb - 0.23) / 1.734)); the note is dropped from README/quick-start tables.
  - minor: quick-start hf.exe include list omits metadata/pseudobulk_differential_expression/* that
    `sources --list` prints ("the same include list"); 340 GB in prose vs 430 GB in the --stream help (options table).
  - minor: method.md 2.4 names TP53 (11.1: entity names only as placeholders), verbatim from 20-tables 8.
  - DESIGN 2 names cli `status`, which cli has no attribute of that name (cmd_status / status_report?).
- 03:25 findings drafted in /tmp/claude-0/s/755430931814/scratchpad/review/docs/review.md: R1 major (DESIGN.md:223-224 names
  direction.py / direction_view.py by hand; no_deleted_names (substring match) FAILs at explorer-data's land),
  R2 major (gen:sizes build memory = one worker's; Need notes dropped), R3-R6 minor (statements false at this
  commit + layout omits review/ and vault_seed/; tracked() uses glob; hf.exe include list / 340 vs 430 GB; TP53 in
  method.md:211). Simulation with obj/space f2be34b1: 14 PASS after --regenerate. run_tests rerun in progress.
- 03:36 review done. run_tests --seed 0 rerun: 178 PASS, 6 FAIL (the delivery's 5 + test_windows::files, caused by
  the reviewer's workdir path containing "review"), 261 SKIP, 16 LEGACY, 3 RETIRED. Final findings: R1 major
  (DESIGN.md:223-224 direction file names + substring match in no_deleted_names -> explorer-data land FAIL),
  R2 major (gen:sizes build memory is one worker's; Need notes dropped), R3 minor (statements false at this commit;
  layout omits tahoemap/review/ and tahoemap/vault_seed/), R4 minor (tracked() = glob: untracked files fail two
  land checks), R5 minor (hf.exe include list lacks the DE pattern; 340 vs 430 GB), R6 minor (TP53 in method.md:211).
  Full text: /tmp/claude-0/s/755430931814/scratchpad/review/docs/review.md (to be copied as plan/reviews/docs.md).

### Full review text (copy of review.md, for durability)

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
