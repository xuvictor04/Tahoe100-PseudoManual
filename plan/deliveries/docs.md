# Delivery: docs (round 4)

Branch `obj/docs` from `finalized` b103f489 (contract, harness, core, surfaces-base, tables and reference landed). The
docs package owns no stage. It rewrites README.md, docs/DESIGN.md, docs/method.md and docs/quick-start.md from the
spec texts, deletes docs/review.md and docs/DESIGN-review-and-physics.md, adds docs/DESIGN-physics.md (generated),
docs/surfaces.md and docs/files.md (generated), and adds tests/test_docs.py: 18 checks (14 at delivery, 4 added by
the fix step) and the generator of every generated block (`python3 tests/test_docs.py --regenerate`).

STATUS SUMMARY (after the fix step, section 12): every item of `plan/spec/read/docs.md` is implemented in the owned
files; the six review findings are fixed (one with request `docs--3` for the contract's cli help); test_docs 18 PASS and
`--regenerate` leaves no diff; `run_tests --seed 0` has 5 FAIL, the same 5 as `finalized` before this branch, all
caused by open requests of other packages (section 7); `test_contract --static` has 1 FAIL (`deprecated_unused`,
standing final requests `core--final` / `contract--final`, also on `finalized`). Request `core--10` is applied. Two
requests filed at delivery (`docs--1` to map, `docs--2` to vault), one at the fix step (`docs--3` to contract).

## 1. Files

| File | Change |
|---|---|
| `README.md` | rewritten: 11 sections of 80-harness-docs 11.1 (what the suite computes; outputs `gen:outputs`; stages `gen:stages`; install and first run with the look-ups; lists; flags `gen:flags-index`; cross-references and suite lists (the `xref--3` pointer paragraph); tests `gen:test-commands`; sizes `gen:sizes`; cite `gen:citation`; repository layout `gen:layout`) |
| `docs/DESIGN.md` | rewritten: 9 sections (rules A1-A6 and D1-D5 with their tests; contract modules; stage order `gen:stages`; schema and roles; keys and ties; flags `gen:flags-index`; the xref layer; surfaces with the tables / space / comparisons definitions; what was removed) |
| `docs/method.md` | rewritten: scope; the analysis text of every stage in `common.STAGES` order (10-core 9, 20-tables 8, 30-space 7 items 1-15, 40-comparisons 7, 50-reference-xref 9, 60-validate-genotype 7, 70-surfaces 7), each part opening with `gen:stages <stage>` and closing with `gen:params <stage>`; `gen:params display`; inventory (12.2); controlled table (12.3); source tables not read; provenance with `gen:versions` |
| `docs/quick-start.md` | rewritten: 9 sections (install; test first with `gen:test-commands`; download; run and status; options `gen:options`; Windows commands `gen:windows-commands`; update; export and publish; resources `gen:sizes`) |
| `docs/DESIGN-physics.md` | new, one `gen:physics` block (no text of the deleted file) |
| `docs/surfaces.md` | new: 70-surfaces 7 items 1-6 verbatim, status lines of vault, map, explorer and the look-ups, links to explorer.md and explorer-data.md |
| `docs/files.md` | new, one `gen:files` block: the OUT-top FileSpecs of the contract part, then `schema.readme(stage)` per stage; legacy stages one line |
| `docs/review.md`, `docs/DESIGN-review-and-physics.md` | deleted |
| `tahoemap/schema_parts/docs.py` | new: marker, `PACKAGE = "docs"` |
| `tests/test_docs.py` | new: `TEST = {"package": "docs", "kind": "unit", "required": "land"}`; 18 checks; generators; `--regenerate`, `--only`, `--integration` |
| `tests/retire/docs.txt` | new: one entry, `test_windows::docs` (TAB) `test_docs::windows_commands` (TAB) `-` (TAB) `TESTS-216` |
| `plan/requests/core--10.md` | STATUS "applied in obj/docs", ANSWER filled |
| `plan/requests/docs--1.md`, `docs--2.md`, `docs--3.md` | new requests (section 10) |
| `plan/reviews/docs.md` | the independent review with the builder's answers (section 12) |

No file of another package was changed.

## 2. Audit items (108) and how each was done

| Items | Done in | Test |
|---|---|---|
| DIRECTION-143 | stage order and reads only as `gen:stages` blocks (README 3, DESIGN 3, method part status lines) | `generated_current` |
| DIRECTION-159 | column lists only in the generated `docs/files.md` | `generated_current` |
| VAULT-192 | README stage row and DESIGN 8: the vault is built from the numbers and the schema, with its status line (`gen:stages vault`); no seed prose, no literature; comparisons in place of direction | `no_deleted_names`, `no_banned_words` |
| REVIEW-DATA-DOCS-36 | numeric definitions from the owning stages' Params: `gen:params <stage>` in method.md | `generated_current` |
| REVIEW-DATA-DOCS-161 | DESIGN-physics.md generated (`gen:physics`): tabs, forces with formulas and constants, sign switch | `physics_generated` |
| REVIEW-DATA-DOCS-162, -163, -171, -172, -173, -174, -176 | `docs/DESIGN-review-and-physics.md` deleted; Part 2 not moved | `deleted_files`, `no_deleted_names` |
| REVIEW-DATA-DOCS-178, -328 | quick-start 8: `duplicate DEST [--repo DIR]` as a copy command (hard links, `duplicated_from.json`, `--repo` clones the code) | by hand; `commands_exist` |
| REVIEW-DATA-DOCS-179 | DESIGN intro and section 1: the goal as rules and outputs | `no_banned_words` |
| REVIEW-DATA-DOCS-182 | DESIGN 6: readers of flags are the vault, map, explorer, look-ups, dossier, validation report | by hand |
| REVIEW-DATA-DOCS-183, -282 | DESIGN 7 and method xref part: `cc_share` with the pooled lfc and slopes beside it; no reading | `no_banned_words` |
| REVIEW-DATA-DOCS-185, -186, -187, -189 | DESIGN 8 tables item: gene_dd every pair, `lines_up_keys` every line, `drug_line_top` k of N with ties, `top_up_cols` k of N, `lfc_vs_dmso` with `common.is_vehicle` and `n_vehicle_wells` | by hand |
| REVIEW-DATA-DOCS-188, -287 | DESIGN 7: genotype in `xref/genotype/`, link validation.md; method 2.11 names `xref/genotype/` | `links_resolve` |
| REVIEW-DATA-DOCS-190 - -198 | DESIGN 8 embed / relations / graph items: fit set, flags enter no number, twins (`*_unscaled`, `*_with_broad`, removed components), drug vector of `best_dd`, halves and seeds, classes and reference joins as xref units, layouts by their distances and partner preservation, module lists k of N | by hand |
| REVIEW-DATA-DOCS-199, -200, -201, -203 | DESIGN 8 comparisons item (short form of 40-comparisons 7; reader `comparisons_view.py`; row text: numbers with column names, no arrow, grade or sign word); control lists only as suite lists (DESIGN 7, 9) | `no_banned_words` |
| REVIEW-DATA-DOCS-204, -207, -208, -211, -298, -299 | method 2.11 (60-validate-genotype 7): best list per source, `M<id>`, arm-token cosine definition, "no record", suite lists with `--with-suite-lists`, no expected outcomes | `no_banned_words` |
| REVIEW-DATA-DOCS-206 | DESIGN names no control set; pointer to xref.md | by hand |
| REVIEW-DATA-DOCS-215 | no `review` command anywhere; commands from cli (`gen:windows-commands`) | `commands_exist`, `no_deleted_names` |
| REVIEW-DATA-DOCS-276 | method 2.12 item 3: flags shown as ids with their rule | by hand |
| REVIEW-DATA-DOCS-279, -284, -360 | translation-inhibitor class only as an xref suite list with `--with-suite-lists` (method 2.4, README 7) | by hand |
| REVIEW-DATA-DOCS-283, -285, -286 | method 2.4 (20-tables 8): neighbouring wells, annotations as xref, vehicle paragraph | by hand |
| REVIEW-DATA-DOCS-288 - -293, -295 | method 2.5-2.7 (30-space 7): no name exclusion, definitions in place of cause words, best dose, principal coordinates, no classes, halves, no literature join | `no_banned_words` |
| REVIEW-DATA-DOCS-294 | method 2.6: the lineage null seed `label_free_seed("relations.lineage_null", |P|, LINEAGE_NULL_MAX)` | by hand |
| REVIEW-DATA-DOCS-296, -301, -303 | method 2.8 (40-comparisons 7): set tests, random sets and control targets; no upstream / downstream | `no_banned_words` |
| REVIEW-DATA-DOCS-297, -304, -364 | method 6: commit ids only (e1e107c, land commits by `git log`), stage versions by number (`gen:versions`) | `generated_current` |
| REVIEW-DATA-DOCS-308 | quick-start 4: short form of 40-comparisons 7 and the look-up rows through `comparisons_view` | by hand |
| REVIEW-DATA-DOCS-309, -312, -365 | review section and test_review lines gone; tests listed by `gen:test-commands` | `no_deleted_names` |
| REVIEW-DATA-DOCS-313 | quick-start 2: classes of the test outputs are Tahoe `moa-broad` / `moa-fine` texts (example `inhibitor/antagonist`) | by hand |
| REVIEW-DATA-DOCS-314, -315 | quick-start 8: export lists what it copies; no review or key records | `no_deleted_names` |
| REVIEW-DATA-DOCS-316, -317, -319 - -326 | `docs/review.md` deleted | `deleted_files` |
| REVIEW-DATA-DOCS-346 | README 1: numbers only; STRING, Reactome, Hallmark, HGNC groups named as xref columns | `no_banned_words` |
| REVIEW-DATA-DOCS-347, -348 | README 2 `gen:outputs` from FileSpecs; no `review/` row | `generated_current` |
| REVIEW-DATA-DOCS-349 | README 4: drug-doses ordered by signature score, with its definition | by hand |
| REVIEW-DATA-DOCS-350 | README 5, 6: flags mark and never select; k of N | by hand |
| REVIEW-DATA-DOCS-351, -352, -353 | stage rows of `gen:stages` (STAGE_TEXT of test_docs): tables without annotations, relations without known / novel, comparisons row verbatim | `generated_current` |
| REVIEW-DATA-DOCS-354, -367 | README 7, 8: suite lists behind `--with-suite-lists` | by hand |
| REVIEW-DATA-DOCS-355 | DESIGN 8 graph item: arms by the sign rule | by hand |
| REVIEW-DATA-DOCS-356 | README 4: similarity defined by cosine; no example result | `no_run_results`, `examples_placeholders` |
| REVIEW-DATA-DOCS-357 | no direction section; README 7 links comparisons.md | `no_banned_words` |
| REVIEW-DATA-DOCS-358 | README 4: the gene look-up by what it prints | by hand |
| REVIEW-DATA-DOCS-361 | README 7: `lfc_vs_dmso` against the vehicle wells of the vehicle rule; count per plate is `n_vehicle_wells` | by hand |
| REVIEW-DATA-DOCS-362 | README 7: "no record" | `no_banned_words` |
| REVIEW-DATA-DOCS-363 | README review section gone | `no_deleted_names` |
| REVIEW-DATA-DOCS-366 | `gen:test-commands`: legacy block files with their block names (test_fix_back's 19 names) | `generated_current` |
| REVIEW-DATA-DOCS-368 | method 4 (12.3 table); README 1 links it | by hand |
| REVIEW-DATA-DOCS-369 | layout rows of deleted parts gone | `layout_complete` |
| REVIEW-DATA-DOCS-370 | layout rows: `comparisons.py`, `comparisons_view.py` once present; `direction.py` / `direction_view.py` importable until explorer-data (generated rows and the `gen:stages direction-modules` line; hand text names neither) | `layout_complete`, `no_deleted_names` |
| REFERENCE-XREF-N13 | README 7 and DESIGN 7: pointer paragraph of `xref--3` | by hand |
| TESTS-216 | retire entry; `windows_commands`; stage order and sizes generated | `windows_commands`; run_tests: `test_windows::docs` RETIRED |
| HARNESS-DOCS-N10 | no check count in the docs; times from testing.md / real-size.md | by hand |
| HARNESS-DOCS-N11 | quick-start 9 and README 9 `gen:sizes` (need() estimates; 135.80 GB summed over the 5 converted stages at this commit, legacy stages not estimated; the memory column defined and every need() note listed, DOCS-R2) | `generated_current`, `sizes_complete` |

## 3. Contract parts added

The marker `tahoemap/schema_parts/docs.py` only: no FileSpec, option, Param, flag, command, axis, entity or label rule.

## 4. Retire entries

`tests/retire/docs.txt`: `test_windows::docs` -> `test_docs::windows_commands` (until `-`, TESTS-216). Status in the
run: RETIRED (replacement PASS).

## 5. Deprecated names kept / 6. Legacy units kept

None.

## 7. Test results (`TAHOEMAP_TEST_MEMORY_GB=6`; W = the work folder of the build step)

| Command | Result |
|---|---|
| `python3 tests/test_docs.py` (fix step, head 56811a54 and later) | 18 PASS (about 4.5 s) |
| `python3 tests/test_docs.py` (delivery, c3977e74) | 14 PASS (about 3 s) |
| `python3 tests/test_docs.py --regenerate` | 0 files changed (no diff) |
| `python3 tests/test_contract.py --static` (delivery and fix step, the same counts) | 29 checks: 17 PASS, 1 FAIL, 11 LEGACY. FAIL `deprecated_unused` (cli uses deprecated core names): request-caused, `core--final` / `contract--final` (standing, open until round 9); the same FAIL on `finalized`. `line_length` and `no_model_names` PASS on the new docs and test file |
| `python3 tests/run_tests.py --seed 0` (fix step, commit 56811a54; W/logs/run_tests_fix.log) | 183 PASS, 5 FAIL, 261 SKIP, 0 WARN, 16 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (about 20 min on the shared machine; `test_docs::*` 18 PASS; the only status changes from the delivery run are the 4 new `test_docs` checks, PASS) |
| `python3 tests/run_tests.py --seed 0` (delivery, commit e34bf034) | 179 PASS, 5 FAIL, 261 SKIP, 0 WARN, 16 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (848 s; `test_docs::*` 14 PASS) |
| the same run on `finalized` b103f489 (baseline, same work folder) | 165 PASS, 5 FAIL, 262 SKIP, 0 WARN, 16 LEGACY, 2 RETIRED, 0 RETIRED_PENDING |

The 5 FAIL of `run_tests` are the same on `finalized`; none is in a docs-owned file:
- `run_tests::pipeline`: the explorer stage stops at step D ("tables/drug_effects.parquet is not reproduced exactly
  by the explorer's arrays"): request-caused, `tables--1` (explorer-data). The pipeline's other stages finish; the
  blocks that need a finished pipeline report SKIP "pipeline failed" (261).
- `test_contract::schema_complete` (files of the unfinished `explorer.tmp/`), `test_contract::lists_off_on`
  ("stages without a stamp: ['explorer']") and `test_export::explorer_command_line`: the same explorer stop,
  request-caused `tables--1`.
- `test_contract::deprecated_unused`: request-caused, `core--final` / `contract--final`.

Differences from the baseline (statuses compared block by block): + 14 PASS `test_docs::*`; `test_windows::docs` PASS
-> RETIRED (replacement PASS); `test_harness::rules_tests_present` SKIP -> PASS (baseline: "7 landed packages
[...]; 1 without a rules test ['docs: test_docs']", reported as SKIP outside integration mode; with the branch: "7
landed packages [...]; 0 without a rules test"). No other status changed.

Invariance, inert modes and scale: none (docs has no stage; contract 9 item 4, 17.2 item 4).

Negative controls run by hand: a changed number in README's `gen:sizes` block gives `generated_current` FAIL; a
banned word appended to docs/surfaces.md gives `no_banned_words` FAIL; docs/DESIGN.md with `\r\n` line ends passes
`generated_current` and `links_resolve`. Since the fix step, `test_docs::negative_controls` runs the review findings
as planted inputs on every run (section 12).

Land simulations of the fix step (copies under `W/fix/`; `W` = `/tmp/claude-0/s/755430931814/scratchpad/work/docs`):
explorer-data's land (marker, direction modules and `tests/test_direction.py` deleted) on a git and a non-git copy:
before `--regenerate` only `generated_current` FAIL; comparisons' land (marker, `docs/direction.md` deleted): no FAIL
from the stale layout row; vault's land: FAIL while `tahoemap/review/` and `tahoemap/vault_seed/` exist, PASS once
deleted; the docs-owned files on `obj/space` bc77f580: before `--regenerate` only `generated_current` FAIL, after it
18 PASS.

## 8. need() and measured times

No stage. test_docs runs in about 3 s; `--regenerate` about 2.5 s.

## 9. Deviations from the spec

- Generated blocks: lines are at most 120 characters except Markdown table rows and headings, which Markdown cannot
  break (`schema.readme` rows of docs/files.md, the option and parameter tables). The check `test_docs::line_length`
  states the same rule for every docs-owned file.
- Generated block names added to the 11.2 list: `files` (docs/files.md), `layout` (README 11), `versions` (method 6),
  `params display` (the surface display Params), `download-windows` (quick-start 3: the `hf.exe download` command
  from `sources --list` and the launcher, DOCS-R5) and `stages <name>` (one status line of a part that is not a
  stage: the look-ups, surfaces-base, explorer-app, comparisons, xref, validate-genotype, space; of e1e107c files a
  later package deletes: `review-seed`, `direction-modules`; of the suite-list rule: `suite-lists`; DOCS-R1, R3).
- Status lines beside converted behaviour stated as fact (DOCS-R3): README 7 and 8, quick-start 2, DESIGN 1, 7, 8
  and 9 carry the generated status of the packages that make each statement true.
- `no_deleted_names` (11.3 lists `tahoemap/review` and `vault_seed` without a timing): hand text refuses them, and
  every other name a later package deletes (`DELETED_AFTER`: vault, comparisons, explorer-data), whatever has
  landed; a generated block may name them while they exist and is refused them once the deleting package has landed
  (read regenerated). So the README layout lists `tahoemap/review/` and `tahoemap/vault_seed/` until vault lands
  (DOCS-R3, A4). Names match at path boundaries, not as substrings (DOCS-R1).
- Every check except `generated_current` reads a docs-owned file as `--regenerate` would write it (hand text plus
  regenerated blocks): a block made stale by another package's land fails only `generated_current` until the land
  step's `--regenerate`. `--regenerate` keeps a block whose generator fails, writes the rest and exits 1.
- The generators list repository files from the git index (`git ls-files`) in a git checkout, else from the file
  system (DOCS-R4).
- The sizes block evaluates the machine-dependent part of the need() notes (the build's worker count) for a stated
  reference machine, the plan's test machine (4 CPUs, 15 GB), so the block is the same on every machine (DOCS-R2).
- method.md quotes the spec texts verbatim except: the validate text's "no genotype is presumed" reads "no genotype
  value is assigned to it" (`presum\w*` is a banned word); 30-space 7 item 0 (doc instructions) is not carried and
  item 15 keeps the version numbers only; the reference-xref "Memory and disk at full size" numbers (0.47 GB for
  reference) differ from reference's `need()` at this commit (1.27 GB), so the paragraph points to the generated
  sizes table instead of stating numbers; the core part's paragraphs are grouped per stage (build: Build; tensor:
  Tensor; the rest under effects); the lineage null seed sentence (REVIEW-DATA-DOCS-294) is added after item 9.
- DESIGN 9 names the removed seed notes of the vault as "the seed prose of the vault": `test_docs::no_deleted_names`
  refuses the identifier `vault_seed` in docs-owned files (11.3), while 11.1 asks for names.
- The physics constants come from the page script of `tahoemap/html_map.py` (`const S = {...}`, `MAXD`) until map
  registers them as Params (request `docs--1` states the name rule `test_docs.physics_params` reads).
- docs/surfaces.md starts with the status lines of vault, map, explorer and the look-ups (generated) before the
  verbatim 70-surfaces 7 text.
- `test_docs` adds the checks `line_length` and `deleted_files` (the deleted docs absent, the owned docs present)
  to the 12 of 11.3, and at the fix step `no_entity_names` (11.1 for prose: no snapshot entity name outside code
  blocks, DOCS-R6), `download_sources` (DOCS-R5), `sizes_complete` (DOCS-R2) and `negative_controls` (the review
  findings as planted inputs to the checks' functions); `no_deleted_names` also refuses `test_port`,
  `port_from_old` and `PORT_MANIFEST` (core--10).

## 10. Requests

- Applied: `core--10` (the docs name none of the port files; the replacement check is named in README 8 and method 6).
- Filed: `docs--1` (map, `tahoemap/html_map.py`: the docstring names the deleted DESIGN-review-and-physics.md; the
  Param name rule for the physics constants); `docs--2` (vault, `tahoemap/vault.py`: three mentions of the deleted
  docs/review.md go with the review code in round 6); `docs--3` (contract, `tahoemap/cli.py`: the `--stream` help
  says "no 430 GB download" while the launcher says ~340 GB; one figure in both, DOCS-R5).
- No `docs--final`: docs keeps no deprecated name or legacy unit.

## 11. Known limits

- The text of each stage describes the converted stage of its spec; while a stage's package has not landed its
  generated status line says "e1e107c behaviour until package P lands" (README, DESIGN, method, surfaces). The
  amendment steps of rounds 5-8 compare the text with each landed delivery (11.4: `comparisons--2`, `xref--3`,
  `validate-genotype--3`).
- `generated_current` fails after any package lands until `python3 tests/test_docs.py --regenerate` runs (the land
  and amendment steps run it, HD-C7); it is the only check a stale block fails (the others read the regenerated
  text).
- Outside a git checkout, or without git (`TAHOE_GIT` unset and no git on the PATH), the generators list the file
  system, so untracked files there enter the layout and test-commands blocks.
- `SUITE_LIST_PACKAGES` is a fixed list of the packages whose e1e107c modules read the suite lists (found by reading
  the modules at the docs build); the status line counts the rule in force for a package once it has landed.
- The quick-start options table shows the cli's `--stream` help ("no 430 GB download") until request `docs--3` is
  applied; the generated download line states the launcher's 340 GB.
- `links_resolve` accepts links to the files of unlanded packages listed in `UNLANDED_TARGETS` (docs/comparisons.md,
  docs/xref.md, docs/validation.md, docs/real-size.md, docs/flags/<part>.md of space, comparisons, xref,
  validate-genotype); once the owner lands the file must exist.
- The README layout rows of modules not named in `LAYOUT_TEXT` read "a file of package P" (owner from
  `test_contract.owner_of`) until the text is added.
- `gen:sizes` reads docs/real-size.md only when it holds a line `status: measured` and a table whose header starts
  `| stage | memory GB |` (integration writes it).

## 12. Review responses (plan/reviews/docs.md; full answers there)

| Finding | Answer | Evidence and test |
|---|---|---|
| DOCS-R1 (major) DESIGN 8 names `direction.py` / `direction_view.py`; substring match | fixed | hand text names neither (status in `gen:stages direction-modules`); `no_deleted_names` refuses every later-deleted name in hand text, in generated blocks (read regenerated) only after the deleting package lands; path-boundary match. explorer-data land simulated: `no_deleted_names` PASS before `--regenerate`. Test: `negative_controls` (4 R1 cases) |
| DOCS-R2 (major) sizes table: build memory is one worker's; notes dropped | fixed | header defines the memory column (`need().mem_gb`, one process at the smallest chunks, compared by the preflight); every need() note listed under the table, the build's worker count for a stated reference machine (4 CPUs, 15 GB: "4 workers hold about 7.17 GB"); block equal under other machine patches. Test: `sizes_complete` (10 notes) |
| DOCS-R3 (minor) converted behaviour stated as fact; layout omits review/ and vault_seed/ | fixed | generated status lines (`suite-lists`, `review-seed`, `vault`, `xref`, `validate-genotype`, `tables`, `space`, `comparisons`, `direction-modules`) beside README 7, 8, quick-start 2, DESIGN 1, 7, 8, 9; layout rows for every tracked `tahoemap/` folder (review/, vault_seed/ with their status) and "(e1e107c module until package P lands)" on module rows; the two names refused in generated blocks once vault lands. Test: `negative_controls` (2 R3 cases), `layout_complete` (every tracked folder) |
| DOCS-R4 (minor) `tracked()` is a glob | fixed | git index (`git ls-files -z`, top folder checked) in a git checkout, file system otherwise; also the test-commands block and docs/real-size.md. Untracked scratch module, test file and real-size draft in the worktree: 18 PASS. Test: `negative_controls` (temporary git repository) |
| DOCS-R5 (minor) hf.exe include list lacks the DE pattern; 340 vs 430 GB | fixed; request `docs--3` | `gen:download-windows` from `sources --list` (6 patterns) and the launcher (id, ~340 GB); hand text states no size; the cli `--stream` help (contract's file) is request `docs--3`. Test: `download_sources` |
| DOCS-R6 (minor) TP53 in method.md prose | fixed | "the genotype status columns"; 0 snapshot names outside code blocks. Test: `no_entity_names` |
