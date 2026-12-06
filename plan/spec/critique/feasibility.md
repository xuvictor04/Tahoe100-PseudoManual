# Critique: feasibility (lens 'feasibility')

Scope: memory and disk at real size, Windows hazards, test runtime and resources on the 4-CPU / 15 GB machine
(58 GB free on `/`, measured 2026-12-06), round order and import dependencies, request flow, and whether each
package can be built and accepted on its own. Every claim about code was checked against e1e107c. GB = 1e9 bytes.

---------------------------------------------------------------------------------------------------------------------

## FEASIBILITY-1 - blocker - 70-surfaces.md 2.6 and 0 (lines 50-55, 320-326); 01-contract.md 7.2 (`imports_resolve`)

Problem. surfaces-base deletes `tahoemap/review/dossier.py` in round 2 and keeps `review/__init__.py`, `tools.py`,
`verify.py` until vault deletes them in round 6, stating that the three "import nothing deleted". That is false:
`tahoemap/review/tools.py:701` holds a function-level `from . import dossier` (in `tahoe_lookup`, which also does
`from .. import query as Q` at :702). Contract 7.2 defines `test_contract.imports_resolve` over every import "any
spelling, function-level imports included", and it is part of `test_contract --static`, land check 1 (C8.5). From the
moment surfaces-base deletes `dossier.py`, `imports_resolve` reports a missing module for `review/tools.py:701`, and
`review/tools.py` is owned by vault (C7.4), so surfaces-base cannot edit it. surfaces-base cannot land in round 2,
and core (same round, landing second) inherits the FAIL. `test_surfaces_rules.review_remainder_imports` only imports
the three modules, which succeeds, so the spec's own test does not see it.

Fix. In 01-contract.md 7.2 add to `imports_resolve`: "An import inside a function body of a legacy module (no
`CONTRACT`) whose target module was deleted by a landed package is status LEGACY (counted, named with file and line),
FAIL only in integration mode." In 70-surfaces.md 2.6 replace "(which import nothing deleted: checked by
`test_surfaces_rules.review_remainder_imports`)" by "(their module-level imports resolve; `tools.py:701` imports the
deleted `dossier` inside `tahoe_lookup`, reported LEGACY by `imports_resolve` until vault deletes `tools.py` in round
6)". Alternative without a contract change: move the deletion of `tahoemap/review/dossier.py` to vault (round 6); this
is worse, because `dossier.py` imports `direction_view`, `relations.REPRO_FDR` and `common.cap_keep` at module level,
which would then have to stay importable for it.

## FEASIBILITY-2 - blocker - 70-surfaces.md 6 / 13.1 (explorer-export deletes `direction.py`, `direction_view.py` in round 8); 40-comparisons.md 6.2 (`legacy_imports`); 01-contract.md 7.2, 8.5

Problem. explorer-export deletes `tahoemap/direction.py` and `tahoemap/direction_view.py` in round 8. At that land
these function-level imports of the deleted modules are still in the tree:
- `tests/test_comparisons.py::legacy_imports` (comparisons, landed round 5) imports `tahoemap.direction` and
  `tahoemap.direction_view` and "fails on an ImportError" (40-comparisons.md 6.2). The spec fixes it by request
  `explorer-export--1`, applied in the amendment step after round 8, i.e. after the land check that fails.
- harness-owned legacy test files whose blocks are retired but whose code stays until the round-9 final requests:
  `tests/test_surfaces.py:401` (`map_direction_checks`) and `:455` (`map_panel_checks`) import `direction_view`;
  `tests/test_explorer.py:387` (`t_drug_pages`) imports `direction_view`; `tests/checks.py:1396`
  (`vault_direction`) imports `direction_view` (vault retires it; comparisons--4 deletes only the blocks of 40 8.4,
  which hold `checks.py:763`, `:957`, `:1114`, `:1769` and the test_fix_back blocks at :109-:142); the helper
  `test_fix_back._toy_direction` (:86-:107, `from tahoemap import direction` at :90) is named by no request.
`imports_resolve` scans `tests/` (C7.2) and `run_tests` runs `test_comparisons`, so land checks 1 and 2 fail and
explorer-export cannot land; the same holds for every later land and amendment until round 9.

Fix. (a) 40-comparisons.md 6.2: `test_comparisons.legacy_imports` takes its module list from the files present:
it imports `tahoemap.direction` and `tahoemap.direction_view` through `importlib.import_module(name)` with `name`
taken from a tuple, only when `"explorer-export" not in schema.landed_packages()`, else it reports SKIP "direction
modules deleted by explorer-export" (not required). Delete request `explorer-export--1` from 70-surfaces.md 13.1.
(b) 01-contract.md 7.2: `imports_resolve` reports an import inside a legacy test block that has a retire entry in
force (C8.6) as RETIRED (counted), not FAIL; integration mode keeps FAIL (the round-9 final requests delete the code).
With (b), FEASIBILITY-1's rule and this one are one rule: "unresolved imports in legacy code (legacy modules and
retired legacy test blocks) are LEGACY/RETIRED outside integration mode".

## FEASIBILITY-3 - major - 70-surfaces.md 1.2 (converted and legacy sources), 3.1 (vault inputs); 01-contract.md 8.2

Problem. surfaces-base (round 2) writes, for every dossier section, a "converted" reader of files that do not exist
until later rounds: `tables/gene_dd.parquet` and the new columns of tables (round 3), `embed/`, `relations/`,
`graph/` new columns (round 4), `xref/crossref/*`, `xref/effects/*` (round 5), `xref/genotype/*` and the converted
`validation/modules.csv` (round 6); `surfaces.source()` switches to them when the source package lands. These readers
cannot be run during the surfaces-base build or acceptance (the files and their FileSpecs do not exist; schema parts
of later packages are absent). They run for the first time inside the land check of the source package (tables,
space, comparisons, xref, validate-genotype), through `test_surfaces_rules` and the dossier blocks; any mismatch
fails that land in a file the landing package does not own, and the fix waits for an amendment step that runs only
after the land. In round 2 the same holds for the core readers (core and surfaces-base land in the same round).
vault (round 6) reads `validation/modules.csv`, `module_organs.parquet` and `xref/genotype/*`, all written by
validate-genotype in the same round, which C8.2 forbids ("A package never depends on the other package of its own
round except through this contract").

Fix. Give each source package the reader of its own files, as a part file, the same mechanism as schema parts:
`tahoemap/surface_parts/<pkg_module>.py` (owned by the source package, new in its round) defines
`SECTIONS: dict[str, Callable[[str, int, int], Section]]` for the section ids of 70-surfaces 2.2-2.4 it serves
(tables: G2-G6, D1-D2, P4-P5, P7, L1-L6; space: G7-G10, P3, P6, L7; reference/xref: X1-X3, X5-X7; validate-genotype:
X4, X8). `surfaces.py` (surfaces-base) keeps the legacy readers, the rendering, `k_of_n`, flags and the dispatch:
a section uses the part's reader when the part module exists, else the legacy reader. Each source package tests its
reader in its own acceptance (`test_<pkg>_rules::dossier_sections`, run on its fixture OUT, plus
`test_invariance --dossier`). In 70-surfaces.md 3.1 vault reads validation and genotype files only through those
parts (written by validate-genotype in round 6, used by vault from the round-6 amendment step; until then the
sections print "0 of 0 rows: validate not converted"). Add `tahoemap/surface_parts/__init__.py` to contract C7.3
(surfaces-base) and the part files to each source package's owned files.

## FEASIBILITY-4 - major - 01-contract.md 8.1-8.2 (two packages build in parallel); 80-harness-docs.md 5.3, 7.2, 7.3, 8.1

Problem. The two packages of a round build at the same time on one machine (4 CPUs, 15 GB RAM, no swap, 58 GB free),
and the harness has no resource rule for that:
- Work folders collide. `run_tests.py --workdir` defaults to `$TAHOE_TEST_DIR` else `<tempdir>/tahoemap_test`
  (80 8.1); the invariance, inert and scale drivers use the same default work folder. Two worktrees running
  `run_tests --seed 0` at once write and `remove_tree` the same `<W>/out_seed0`.
- Disk. One real-width `test_scale` OUT is about 30 GB (80 7.3, precheck "free disk >= 35 GB"); two at once need
  60-70 GB of the 58 GB free.
- Memory. The unmeasured prerequisite stages of `test_scale` (80 7.2 step 2) and every harness pipeline run use the
  default `--memory-gb` = 0.8 x 15 GB = 12 GB (C2.7), and stages size chunks to half of it plus fixed holds
  (20-tables 3.1: 6.2 GB peaks at 12 GB). Two such runs at once exceed 15 GB; with no swap the kernel kills one.
- CPU. Timings of 80 5.3 / 6 (30-45 min invariance, 15-20 min inert) double when both builders run them.

Fix. In 80-harness-docs.md 1.2 and 8.1: (a) the default work folder is
`<tempdir>/tahoemap_test_<first 8 hex of sha1(normcase(realpath(repo root)))>` for every driver, so worktrees never
share one; (b) a machine-wide lock `<tempdir>/tahoemap_heavy.lock` (`common.PipelineLock` semantics) is held by
`test_scale` and by every real-width (`--genes` given) `test_invariance` / `test_inert` run, so only one real-width
run exists at a time; the second waits and prints who holds it; (c) `BASE_OPTIONS` gains `--memory-gb` =
`min(common.memory_gb_default(), float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB", "6")))`, and 01-contract.md 8.2
states that each parallel builder runs with `TAHOEMAP_TEST_MEMORY_GB=6`; test_scale passes its own `--memory-gb` to
the unmeasured prerequisite stages too. Add the three rules to `docs/testing.md` (80 9.3).

## FEASIBILITY-5 - major - 01-contract.md 2.8 (preflight formula); 10-core.md 11.8; 70-surfaces.md 1 (R14), 3.5, 4.4, 6.7; 80-harness-docs.md 13.3

Problem. Two rules for previous outputs contradict each other, and the published disk figure is inflated by one of
them.
- Core's contract change 11.8: cli removes every file matched by a stage's FileSpecs after the preflight and before
  `run_stage`, and `tmp_bytes` lists only temporaries that are not outputs.
- R14 (70-surfaces): vault, map and explorer build `<folder>.tmp/` and swap it with the old folder, and their need()
  sets `tmp_bytes = disk_bytes` ("explorer.tmp and the old explorer coexist until the swap").
With 11.8 applied, cli deletes the old `explorer/` before the stage runs, so the swap never holds two trees and
`tmp_bytes = disk_bytes` double counts. Without 11.8, the C2.8 formula `sum(disk_bytes - current) + max(tmp_bytes)`
still double counts on a first run (current = 0): explorer gives 20.7 + 20.7 GB while the peak is 20.7 GB. 80 13.3
publishes this: "Preflight of a first full run: 198.4 GB" = 177.4 GB outputs + 20.7 GB (explorer as the largest
temporary). The honest first-run figure is 177.4 + 1.405 (comparisons `_tmp/set_tests_response`, the largest
temporary that is not an output) = 178.8 GB (+0.25 GB downloads). A preflight that refuses at 198.4 GB on a PC with
about 190 GB free refuses a run that fits.
In addition the C2.8 formula is not the peak when a later stage shrinks: the peak is the largest prefix sum. For
stages `s_1 .. s_n` in run order with `d_j = disk_j - current_j`, the peak extra disk is
`max_k (d_1 + ... + d_k + tmp_k)`, not `d_1 + ... + d_n + max tmp`.

Fix. 01-contract.md 2.8: disk check = `max over k of (sum_{j<=k} (disk_bytes_j - current_j) + tmp_k) <=
free_disk_bytes(out)`, with `tmp_k` the stage's `tmp_bytes` sum. Adopt 11.8 with an exception list
`common.SWAP_STAGES = ("vault", "map", "explorer")`: cli does not remove their outputs; their need() sets
`tmp_bytes = {"tmp:<folder>.old": <bytes of the current folder>}` (the old tree kept until the swap; 0 on a first
run), computed by need() from `opts.out`. 70-surfaces.md 3.5, 4.4, 6.7: replace "`tmp_bytes` = the same / =
disk_bytes" by that entry. 80-harness-docs.md 13.3: recompute "Preflight of a first full run" as 178.8 GB (graph
bound instead of estimate: 185.3 GB; `--line-dd`: 194.0 GB) and say that a rerun over an existing OUT needs the old
explorer tree (20.7 GB) on top while the swap runs.

## FEASIBILITY-6 - major - 40-comparisons.md 3.2 (`disk_bound` use); 30-space.md 9 (contract change CS2)

Problem. CS2 says preflight "refuses only below `disk_bytes`" and that `disk_need` "sums both", and 40-comparisons
3.2 puts "entries computed from estimates ... to `disk_bound` instead of `disk_bytes`". On the PC's first full run
the preflight runs before `relations/gene_relations.parquet`, `atlas/effects/line_cpm.npy` and `genes.parquet`
exist, so S0, T_r, R1, R2 are estimates and these comparisons entries leave `disk_bytes`:
`set_tests_response` 1.405, `set_tests_baseline` 0.727, `set_tests_response_slots` 0.393, `set_tests_cells` 1.499,
`set_tests_selectivity` 1.499, `level_pairs` 0.778, flags 0.240: 6.54 GB of the 9.3 GB that 80 13.3 counts. The
preflight then refuses only below a total that is 6.5 GB short. "disk_need sums both" double counts graph (0.60 +
7.1 GB). The two statements of CS2 cannot both hold.

Fix. CS2 (contract 3.1.5): `Need.disk_bound: dict[str, int]` holds an upper bound for keys that are also in
`disk_bytes` (which holds the estimate); `disk_need` returns `outputs_bytes = sum(disk_bytes)` and
`outputs_bound_bytes = sum over keys of max(disk_bytes[k], disk_bound.get(k, 0))`; preflight refuses when free <
the C2.8 peak computed with `disk_bytes`, and prints a warning naming the bound when free < the peak computed with
`outputs_bound_bytes`; test_scale checks keys with a bound by `measured <= disk_bound[k]`, others by the 10 % rule.
40-comparisons.md 3.2: "Entries computed from estimates keep their estimate in `disk_bytes` and add an upper bound
in `disk_bound` (R2 with `top` from both ends, S0 = G for set counts)".

## FEASIBILITY-7 - major - 01-contract.md 2.2 / 10-core.md 11.8 (removal of previous outputs); 80-harness-docs.md 13.2 (`test_upgrade` steps 2-4), 14

Problem. The user's PC holds an e1e107c OUT (about 36 GB). Converted stages stop writing several e1e107c files in
their own folders, for example `atlas/effects/r2_modules.npy`, `DD_r2_modules.npy`, `modules.json`,
`README_effects.md` (10-core.md 3.10 "Deleted e1e107c outputs"; written at `atlas_core.py:1191-1202`), and the legacy
units every package removes in round 9. 11.8 removes only files matched by the stage's FileSpecs; HD-C9 lists only
leftover folders (`direction/`, `review/`). Nothing removes or reports e1e107c files inside current stage folders.
Consequences: (1) `test_upgrade` step 4 `compare(FRESH, UP, "same")` lists those files of UP as EXTRA (C5.6.2 step 1:
a file with no FileSpec is EXTRA; EXTRA fails in mode `same`), so the integration gate fails; (2) on the PC the
files stay on disk, uncounted by the preflight and unlisted by `status`.

Fix. 01-contract.md 2.8 / 11.8 text: before `run_stage` of a converted stage, cli also removes every file under the
stage's folder (`STAGE_DIRS[stage]`, excluding the folders of other stages nested in it, e.g. `atlas/effects/` for
build) that no FileSpec of the merged schema matches, and records them in the stamp as
`info.removed_unmatched = [{"path", "bytes"}]` (role `run_fact`); the preflight counts their bytes as freed. HD-C9:
`status` lists such files (count, GB) per stage folder beside the leftover folders. 80-harness-docs.md 13.2 step 4:
add "UP holds no file of an active stage folder that no FileSpec matches".

## FEASIBILITY-8 - major - 50-reference-xref.md 2.6, 6.3; 01-contract.md 3.7, 4.7 (`deprecated_unused`)

Problem. The converted reference stage (round 3) writes its legacy drug files by calling
`mechanisms.assign_classes(drugs, snapshot, rules=EMPTY_RULES, hgnc=h)` inside `_write_legacy_drug_files`
(e1e107c `reference.py:1420`, `:1425`). From round 5 xref converts `mechanisms.py` and lists `assign_classes` in
`mechanisms.DEPRECATED` (50 6.3: until integration), served from `mechanisms_legacy`. C3.7 and
`test_contract.deprecated_unused` forbid any converted module to use a deprecated name, so the xref land in round 5
fails on `reference.py` (owned by reference, landed round 3). 50 2.6 says "from round 5
`mechanisms_legacy.assign_classes`", but no request asks reference to change its call, and 6.3's importer list of
`assign_classes` omits reference.

Fix. 50-reference-xref.md 6.3: add `reference (_write_legacy_drug_files)` to the importers of `assign_classes`.
01-contract.md 3.7: `deprecated_unused` accepts a deprecated name used inside a function listed in the using
module's `LEGACY_WRITERS: tuple[str, ...]` (functions that only write `legacy:` units); `reference.LEGACY_WRITERS =
("_write_legacy_drug_files",)`, deleted by `reference--final`. No request across packages is then needed.

## FEASIBILITY-9 - major - 01-contract.md 6.3, 8.3; request tables of 10-core 11, 40-comparisons 9.3, 50-reference-xref 8.6, 60-validate-genotype 9.2, 70-surfaces 13

Problem. C6.3: "Requests for packages that have not started are added to their spec input and cost no amendment."
All specs are written before round 1, so no target package has started, yet several requests are planned as
amendments after the target has landed. Two of them leave a requester unable to pass its own acceptance at its land:
- `validate-genotype--1` (to xref, round-6 amendment): `xref/effects/cc_pred_W0.npy`. 50-reference-xref.md does not
  define it, so during validate-genotype's build `set_dd_cc_share_w0` is all NaN (60 2.5) and VALIDATE-REFERENCE-27's
  test cannot pass before the amendment step after the land.
- `lookups--1` (to space, round 7): `relations.pair_cos`, `relations.fdr_at`; 30-space.md defines neither, so
  `test_lookups::pair_equals_relations` runs in its degraded form at the lookups land (70-surfaces SURFACES-N08).
Others are amendments that only cost an extra round: `xref--1` (core: `atlas_core.token_set_need`),
`validate-genotype--4`, `map--1`, `vault--1` (space docs and test), `core--1` and `comparisons--1` (contract;
listed as contract changes 11.2 and C2), `comparisons--3` (surfaces-base; already in 70-surfaces 1.1 / 2.2 as
`CV.dossier_section`), and `reference--3` (contract `tahoe`; already in C7.3 "the download include list reads
`python -m tahoemap sources --list`").

Fix. Before the split, fold each into the target spec and mark the request file "STATUS: applied (spec input)":
50-reference-xref.md 4.2.3 adds `xref/effects/cc_pred_W0.npy` (FileSpec, role xref, axes dd, gene, float32) and
`test_xref::cc_pred_w0`; 30-space.md 3.4 adds `relations.pair_cos(unit_a, unit_b) -> float` and
`relations.fdr_at(curve, abs_cos) -> float` to the public API with the formulas of 3.4.1 / 3.4.4 and a unit test;
10-core.md 3.x adds `atlas_core.token_set_need(dims, n_sets, memory_gb) -> dict[str, int]`; 30-space.md docs
section takes the texts of `validate-genotype--4` and `map--1` and the test change of `vault--1`; the contract
revision applies 11.2 and C2; `comparisons--3` and `reference--3` are deleted as duplicates. Remaining true
amendments after this: `xref--2` (needs both round-5 packages), `comparisons--4`, `validate-genotype--2`
(blocks that must run until their package lands), the `--final` requests.

## FEASIBILITY-10 - major - 70-surfaces.md 6 (explorer-export), 0 (package table); 01-contract.md 7.1, 7.3

Problem. explorer-export is one package in round 8 that converts `tahoemap/explorer.py` (195,602 bytes),
`tahoemap/explorer_app/js/*.js` (14 files, 562,355 bytes), `explorer_app/index.html` and `app.css`, `export.py`
(98,028 bytes), `links.py`, `tsf_reader.py` (with the html/css: 329,091 bytes besides the JS), two docs files, and
disposes 224 audit items (70-surfaces 14) plus 7 from 60, 6 from 80, 4 from 20 and 3 from 40. That is about 0.9 MB
of code to read and change, plus its part of the 320 KB 70-surfaces.md and the 118 KB contract, in one build, one
review and one fix step. The brief records that rounds 6-7 of the first attempt used about 5 M tokens and 8 h and then
hit the weekly limit. One package of this size is the most likely place for the plan to stall, and nothing else
builds in round 8.

Fix. Split it into two packages of round 8, with the data format as their interface (70-surfaces 6.2-6.4 already
fix it: TSF1 shards, volumes, `d/*.js` meta): `explorer-data` owns `tahoemap/explorer.py`, `tahoemap/tsf_reader.py`,
`tahoemap/links.py`, `tahoemap/export.py`, `docs/explorer-data.md`, the deletion of `direction.py` /
`direction_view.py`, `schema_parts/explorer_data.py` (FileSpecs and INNER_SPECS), `tests/test_explorer_rules.py`
(data checks); `explorer-app` owns `tahoemap/explorer_app/**`, `docs/explorer.md`, `schema_parts/explorer_app.py`
(marker), `tests/test_explorer_app.py` (browser and JS checks: `one_definition` JS part, routes, flag texts).
explorer-app's tests run on the explorer-data fixture OUT once explorer-data lands first (C8.2 order). Update C7.1,
C7.3, 7.4 and 70-surfaces 0 / 6 / 10 / 13 accordingly; the area spec gives each its own disposition list.

## FEASIBILITY-11 - minor - 70-surfaces.md 8 (explorer-export acceptance row); 80-harness-docs.md 7.1, 13.1 step 6; 01-contract.md 9 item 6

Problem. 70-surfaces 8 accepts explorer-export with "`test_scale --stages explorer` (default and `--line-dd` on a
2,000-token cut of the scale fixture, extrapolated by the need formula)". `test_scale.py` (80 7.1) has no cut option
and no extrapolation check: its checks compare measured bytes with `disk_bytes` at the run's own dims. C9 item 6 and
80 13.1 step 6 require `--genes 62713`. At synthetic real width the explorer is small (B_GENE_DATA scales with D x L:
about 25.6 KB per token at D = 283, L = 18, so about 1.6 GB; `--line-dd` 283 x 62,713 x 18 x 4.28 B = 1.37 GB), so
the cut is not needed for disk.

Fix. 70-surfaces.md 8 explorer-export row: "`test_scale --stages explorer --genes 62713 --zero-read-tokens 200
--low-read-tokens 200`, default and `--line-dd`", as C9 item 6; delete "on a 2,000-token cut ... extrapolated by
the need formula".

## FEASIBILITY-12 - minor - 01-contract.md 1.10 (`test_contract.deleted`)

Problem. `deleted` says the four paths must be absent "after their owner lands", then adds without a condition "no
tracked file outside `plan/` names the API client package of the review layer or an API key variable". At e1e107c
these names occur in `README.md:272`, `docs/quick-start.md:148, :153` (docs, round 4), `docs/review.md`,
`docs/DESIGN-review-and-physics.md` (docs), `tahoemap/review/__init__.py`, `fake.py`, `keys.py`, `runner.py`
(surfaces-base, round 2), `tahoemap/review/tools.py` (vault, round 6), `tests/test_review.py` (surfaces-base) and
`tests/test_windows.py` (harness). Read literally, the check fails at the contract land in round 1 and keeps failing
until round 6. `tahoemap/review/` also has two owners (surfaces-base deletes part in round 2, vault the rest in round
6), so "after their owner lands" is undefined for it.

Fix. 01-contract.md 1.10: "Each path and each file that names the API client package or an API key variable is
checked once its owner (C7.4) has landed; before that the hit is LEGACY (counted). The owner of
`tahoemap/review/` as a folder is vault." 

## FEASIBILITY-13 - minor - 01-contract.md 1.3 (`test_contract.xref_writes`); 80-harness-docs.md HD-C12

Problem. `xref_writes` requires that running the `xref` stage on a copy changes only files under `xref/` and
`stages/xref.json`. Every cli command that computes writes at the top of OUT: `mark_output(a.out)`, the
`.pipeline.lock`, `job_setup` (`.job.pid`), and `T.start_run_log(os.path.join(a.out, "run.log"), ...)`
(`cli.py:869-876`); `run_options.json` and `console.log` are also OUT-top files (C2.2). The check fails on the
first run of it.

Fix. 01-contract.md 1.3: `xref_writes` compares the file lists excluding the OUT-top files declared by the contract
part with role `run_fact` (`run.log`, `console.log`, `.pipeline.lock`, `.job.pid`, the output marker; HD-C12) and
compares `run_options.json` by content (its `xref` RESULT options unchanged). The same exclusion applies to
`lookups_write_nothing` (S5), which must also see no change in these files: look-ups do not take the pipeline lock
or start the run log (as at e1e107c, `LOOKUP_DONE`); state that it fails on any change, run-log included.

## FEASIBILITY-14 - minor - 70-surfaces.md 1 (R14), 3.5, 3.6

Problem. The vault spec gives two write strategies: R14 and 3.5 build `vault.tmp/` and swap folders (old to
`vault.old/`, new in place), while 3.6 keeps the e1e107c in-place method ("The stale cleanup removes files one at a
time with `common.remove_file`, counts `OSError`s per path"), which `vault.py:594-626` implements with a manifest. On
Windows a folder cannot be renamed while another program holds a handle to a file or folder inside it (an open
Obsidian vault, an Explorer window, a virus scanner), so the first rename of the swap (`vault` -> `vault.old`) fails
and R14's recovery ("on failure the old folder is moved back") has nothing to move back. The same holds for
`explorer/` opened in a browser from `file://` only when a file is held open, so mostly for the vault.

Fix. 70-surfaces.md R14: "Folder swap: rename `<folder>` to `<folder>.old`; if that rename raises `OSError`, fall back
to the in-place update: each file of `<folder>.tmp/` is moved over its target with `common.replace_file`, files of
the old manifest absent from the new one are removed with `common.remove_file`, failures are counted per path in the
stage info, and `<folder>.tmp/` is removed." 3.6 then describes this fallback, not a second method.

## FEASIBILITY-15 - minor - 01-contract.md 4.6 (random mode); 30-space.md CS6 (sparse (gene, gene_b) records)

Problem. `TAHOEMAP_FLAGS_TEST=random:<seed>` defines `mask()` as `rng.random(shape) < 0.5`. That allocates a float64
array of the level's full size: 8 B per position, 0.67 GB for (well, gene) and 0.57 GB for (dd, gene) at REAL_DIMS,
which no need() counts. For a sparse level (CS6, (gene, gene_b): 62,713^2 = 3.9e9 positions) it is 31 GB and the
record would hold about 2e9 rows. Inert tests run random mode only at fixture width (80 13.1 step 7 runs `blank` at
real width), so tests pass, but the mode is undefined for sparse levels and unbounded in memory.

Fix. 01-contract.md 4.6: random mode draws per block of at most `2**24` positions in C order with
`rng.random(n, dtype=np.float32) < 0.5` written into the bool output; for a sparse level (product >
`storage_dense_max`) random mode is a FAIL "random mode not defined for sparse level <id>" unless the product is at
most `2**28`, and inert random runs are fixture-width only (stated in 80 6).

---------------------------------------------------------------------------------------------------------------------

## Checked and found feasible (no finding)

- Memory at REAL_DIMS: every converted stage's `mem_need` is below 2 GB (build 1.67 GB per worker process); the
  formulas in 10-core 2.4 / 3.14 / 4.4, 20-tables 3.1, 30-space 2.6 / 3.6 / 4.6, 40-comparisons 3.1, 50 2.7 / 4.4 /
  5.7, 60 4, 70 3.5 / 4.4 / 6.7 were recomputed and add up (for example tensor 0.08 + 0.206 + 0.145 + 0.010 + 0.010 +
  0.150 = 0.60 GB; tables phase C 0.353 GB; comparisons phase G level_dd 0.678 + 0.08 GB). Library RSS measured here
  after importing numpy, pandas, pyarrow, scipy, sklearn, networkx and one parquet round trip: 0.215 GB, within the
  0.08 + 0.10-0.15 GB the specs reserve plus the 10 % + 0.10 GB tolerance.
- Disk at REAL_DIMS: the 13.3 output total of 177.4 GB is the sum of the per-stage figures; tensor 105.6 GB =
  2 x 16.857 + 5 x 14.198 + 0.674 + small arrays, as stated (float16 52.9 GB, `--no-well-tensor` 71.9 GB).
- Synthetic real width (G 62,713, N 672, L 18, D 283): build 3.03 GB, tensor 12.8 GB, about 25 GB to comparisons,
  matching 80 13.3; one such OUT fits the 58 GB free when runs are serialized (FEASIBILITY-4).
- Windows: memory maps closed before replace/delete (core 1.2, tables 3.1, comparisons 4: `np.fromfile` blocks),
  normcase/realpath path comparison, build workers by spawn with `taskkill /T`, `psutil` peak working set in the
  harness, path-length stop in the vault (115 characters under OUT).
- Import compatibility of the numeric modules: every name other modules import from `atlas_core`, `tensor`, `tlib`,
  `stream`, `tables`, `relations`, `embed`, `reference` at e1e107c (checked with grep over `tahoemap/` and `tests/`)
  is in the corresponding `DEPRECATED` table or kept as a real name (10-core 7.2, 20-tables 6.1, 30-space 6.3, 50 8.3).
