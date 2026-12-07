# Review of package `harness` (branch obj/harness, head fb99ae0d)

Reviewer runs used `TAHOEMAP_TEST_MEMORY_GB=6`, work folders under the review scratch folder; probe scripts in
`probes/` beside this file. Re-run and confirmed: test_harness (11 PASS, 1 FAIL, 5 SKIP), run_tests --seed 0
(252 PASS, **2 FAIL**, 29 SKIP, 1 WARN), block parity against a fresh e1e107c run_tests (177 e1e107c checks: none that
PASSed there is non-PASS now), relabel variants K, P, D recomputed from the inputs (cell labels, metadata rows, the
1,776,728-row DE table and every cell's (token, expression) multiset map back exactly), generator extra / zero / low
tokens recomputed from the data (base-token entries of all 288,678 cells unchanged, extra share 0.100, truth totals
equal the data, zero-read tokens have no read, low-read totals 1..10), gen_need honest at three widths (peak
0.907 / 1.084 / 1.114 GB against need 1.319 / 1.391 / 1.392 GB). No model names, no line over 120 characters.

## H1 - major - tests/test_harness.py:601 (`generator_unchanged`) - contract 8.5, 9 item 2
Problem: a required-land check FAILs by construction, so `run_tests --seed 0` exits 1 for this and every later
package (C9 item 2 and the land check require no FAIL). The two keys it reports (`generator`, `generator_sha1`)
change because the spec itself changes them (4.3 names a new section `generator`; `generator_sha1` is the sha1 of the
generator file, which 4.1/4.2 edit).
Check: `python3 tests/test_harness.py --workdir W` -> `[FAIL] test_harness::generator_unchanged -- 44 files ... 0
differ ...; 2 changed ['generator', 'generator_sha1']`; the same FAIL in run_tests.
Fix: keep the byte comparison of all 44 data/metadata files and of every other e1e107c key; for the two keys assert
what the spec makes them: `truth["generator"]["file"]` equals the e1e107c `generator` string, and
`truth["generator_sha1"]` equals sha1 of the current `tests/make_synthetic_tahoe.py`; list both in the PASS detail
("changed by spec 4.3 / by the edited generator, checked against their new definitions") and record the deviation in
the delivery.

## H2 - major - tests/_helpers.py:359 (`run_streamed` peak) and tests/test_harness.py:904 (`compare_memory`) - 80 1.2, C9 item 6
Problem: the child's peak RSS is `wait4().ru_maxrss`, which on Linux keeps the high-water mark of the forked copy of
the parent (fork, then exec). Every measured peak is inflated by the driver's own RSS: test_scale's memory rule
(`peak <= 1.10 x need + 0.10`) and the generator block measure the driver plus the stage, and `compare_memory` FAILs
inside run_tests (the run_tests process is about 1 GB by then), although compare compared nothing.
Check: probe `python3 -c` with `_helpers.run_streamed([python, '-c', 'pass'])`: parent small -> child peak 0.033 GB;
parent holding 1.5 GB -> child peak **1.534 GB**. run_tests here: `[FAIL] test_harness::compare_memory -- exit 1;
ok() False; counts {all 0}; peak RSS 1.001 GB (bound 1.0)` (the delivery reports 1 FAIL; this run gives 2).
Fix: measure the child itself: on Linux poll `/proc/<pid>/status` `VmHWM` (per address space, reset at exec) every
0.1 s, for the child and its descendants (psutil `children(recursive=True)` when available), keeping the largest
value seen before exit; keep `peak_wset` on Windows; use `ru_maxrss` only as a fallback and say so in the detail.
In `compare_memory`, a report with 0 compared units and only legacy stages is SKIP whatever the peak.

## H3 - major - tests/compare_outputs.py:924-962 (`_array_canon`), 258 (`float_compare`), 985 (block size) - 80 2.6, C9 item 6
Problem: (a) when an axis entity has a tie group (the zero-read tokens always form one, D5), `_array_canon` does
`np.array(out)` on each side: two full in-memory copies of the array (the real-size R tensor is 16.9 GB; the
real-width synthetic one about 3 GB per side). (b) a "64 MiB block" is 16.7 M elements of the source dtype, and
`float_compare` makes about ten float64/bool temporaries of that length: about 1 GB per block, so even the fixture
bound of 2.6 (under 1.0 GB) fails as soon as one array of about 80 MB is compared.
Check: probe p3 (synthetic memmaps, mode invariance P, tie_rep with 200 tied genes): 2000x20000 float32 (0.16 GB):
+1.17 GB without ties, +1.50 GB with ties; 4000x20000 (0.32 GB): +1.30 GB without, +1.98 GB with ties (tie cost =
2 x array bytes); 1000x20000 (0.08 GB, the fixture tensor size): peak 1.24 GB > 1.0 GB.
Fix: compare arrays block by block along axis 0 with blocks sized so all temporaries fit the budget (elements per
block = 64 MiB / (8 B x 8 temporaries)); apply the tie canonicalisation inside each block: for a tied axis other than
axis 0, reorder only the tied columns of the block (sort the tied slices of the block by their values), for a tied
axis 0 read the group's rows only; never materialise the whole array.

## H4 - major - tests/compare_outputs.py:785-787 (`row_keys`), 868 (`_align`), 765-783 - 80 2.2 steps 2 and 6, 2.6
Problem: tables are aligned with Python tuples per row, dicts and `repr` sorts, and every column is loaded whole
(no row-group streaming); about 600 B per row. comparisons `level_pairs` has 18.4 M rows at real size: about
11 GB, against the 2.6 bound `0.3 + 3 x rows x 8 B x (n_keys + 2)` = 2.5 GB and the 6 GB test budget.
Check: probe p2 (three int key_ref keys, a float32 and a float64 column, mode same): 0.25 M rows +138 MB 2.0 s;
1 M rows +559 MB 9.1 s; 3 M rows +1,841 MB 25.9 s (linear, ~614 B/row -> ~11.3 GB at 18.4 M rows).
Fix: align with numpy: `np.lexsort` of the mapped key arrays on each side, vectorised equality of the sorted key
arrays to find rows on one side only, duplicate keys found with `np.diff` on the sorted keys and only those groups
sorted by their compared values; above 2,000,000 rows stream row groups in step when both files carry the declared
`Col.order` (2.2 step 2); add a 5 M-row case to `compare_memory` with the 2.6 bound.

## H5 - major - tests/compare_outputs.py:965 (`compare_array`) - C5.6.2 step 4; brief 4 lesson "key-holding arrays"
Problem: arrays whose unit has role `key` / `key_ref` (neighbour indices, member lists) are compared raw: their
values are never mapped through `tie_rep`, so two tie members exchanged between runs give a DIFF (false FAIL in P,
S, chunks for every key-holding array that points at a tied token).
Check: probe p1: `toy/nbr.npy` base [[1,2],[0,3]], variant [[2,1],[0,3]], tie_rep {1,2} -> 1, invariance P ->
`DIFF 2 of 4 values differ` (after mapping both sides are [[1,1],[0,3]]). No control of 2.7 covers arrays.
Fix: in `compare_array`, when the unit's role is key / key_ref with an entity, map each block through `ctx.rep`
(`rep[v]` for 0 <= v < len(rep)) before comparing, and sort along the last axis when the Col is `multiset`; add a
control (array key_ref with tied members swapped: SAME; a member replaced by an untied index: DIFF).

## H6 - major - tests/compare_outputs.py:1347 and 1379-1404 (`compare`, `_compare_tree`) - 80 2.2 step 1; HD-C4
Problem: in a real run (no `specs=`) only stage folders are walked and only FileSpecs whose `stage` is a converted
stage are kept, so the contract part's files (`stages/*.json` stamps, `run_options.json`, FileSpecs with stage "")
are never compared. The stamp roles of HD-C4 (`flags_mode.*` flag, `options.min_cells` option_record) are therefore
never seen, and any value written into a stamp can differ silently.
Check: probe p4 (the real-run path with `_converted_stages`, `_stage_dirs`, `_load_specs` stood in by the toy stage
and the contract's stamp FileSpec): stamps differing in a value key, `flags_mode.flags` and `options.min_cells`,
mode inert -> units `[('toy/x.npy', 'values', 'SAME')]`, ok True, flag_units_changed 0.
Fix: whenever at least one stage is compared, also compare every FileSpec with an empty stage that is present in
either run (walk their paths at the OUT root: `stages/*.json`, `run_options.json`, ...); for the stamps compare only
the stamps of the compared stages; add a control (a stamp value changed: DIFF; `flags_mode.flags` changed in inert:
EXCLUDED_FLAG changed 1).

## H7 - major - tests/test_invariance.py:160 with tests/compare_outputs.py:1338-1345 - 80 2.4, C5.7 row X
Problem: variant X must compare the numeric stages only (reference to explorer: schema_complete only). compare()
restricts X to `NUMERIC_STAGES` only when `stages is None`, but `run_variant` always passes `stages` (every stage up
to `--to`). From round 3 on (reference converted), X compares the reference/xref/validate/surface files built from
an emptied cache and FAILs by design.
Check: code: `rep = CO.compare(base, vout, "invariance", relabel=relabel, stages=stages, variant=variant)`
(test_invariance.py:160); the X filter sits inside `if stages is None:` (compare_outputs.py:1338-1345).
Fix: apply the X filter to the given list too (`stages = [s for s in stages if s in NUMERIC_STAGES]` when
`variant == "X"`, in compare() after the default is chosen), or pass the numeric part from `run_variant` for X; list
the stages left to schema_complete in the block detail.

## H8 - major - tests/compare_outputs.py:1482-1495 (`_compare_container`) - 80 2.2 step 2, 2.5; contract 6.1
Problem: containers are decoded only if the inner spec record carries a `decode` callable
(`inner.get("decode")` / `_g(inner, "decode")`) found in `tahoemap.schema.INNER_SPECS`. The contract defines
`INNER_SPECS: dict[str, list[FileSpec]]` (no decoder) and exposes it as `schema.load().inner_specs` (the module has
no `INNER_SPECS` attribute; its `__getattr__` raises). So every tsf shard, html data block and js part is
NOT_COMPARED for ever: map and explorer invariance can never pass. The html `tm-data` extraction and the js part
decoding of 2.5 are not implemented at all.
Check: probe p5: a tsf FileSpec with `inner_specs={"box": [FileSpec(...)]}` (contract form) -> `NOT_COMPARED
"decoder missing for inner spec set 'box'"`, ok False.
Fix: take the inner FileSpec list from `schema.load().inner_specs[name]` (or `specs=`/`inner_specs=` for toys) and
the decoder by kind: tsf -> `tahoemap.tsf_reader` (its decode-to-folder function), html -> extract the JSON of
`<script id="tm-data" type="application/json">` in compare_outputs and compare the remaining shell `exact`, js ->
the JSON argument of the part call; keep NOT_COMPARED "decoder missing" only when the owner module is absent; add
controls for an html and a js container.

## H9 - minor - docstrings and printed texts of tests/checks.py, tests/test_surfaces.py, tests/test_explorer_browser.py, tests/test_windows.py, tests/fixtures/reference_cache/README.md - A5, C9 item 7, 80 17.1 item 7
Problem: the delivery states "0 BANNED_WORDS in owned docstrings"; `common.banned_hits` (contract list) finds, outside
identifiers: checks.py:1395 `Direction (probable)`, checks.py:510 and the printed detail at checks.py:550 `toxic`
and the sign `⚠` ("planted toxic drug-doses shown with '⚠ toxic'"), test_surfaces.py:43 and `lookup_wave2_checks`
`presumed wild type, not confirmed`, `query_checks` `RAISED BY`, `dd_annotations` `artifact`, the signs `⚠ →` in
test_surfaces / test_explorer_browser / test_windows docstrings, the fixture README `129 mechanisms`.
Check: probe scan.py / scan2.py (AST docstrings and the changed .md files through `banned_hits`).
Fix: name the legacy strings by where they are written (for example "the e1e107c heading of vault.py line N",
"the e1e107c cell-number-drop alert") instead of quoting them; printed text "planted cell-number-drop drug-doses";
README "129 ChEMBL `mechanism` records" as a quoted table name.

## H10 - minor - docs/testing.md:20, plan/deliveries/harness.md section 8 - numbers
Problem: both state the real-width generator writes 1.6 GB of data; measured 0.495 GB (apparent size the same),
consistent with 80 10.5 (0.4-0.6 GB).
Check: `make_synthetic_tahoe.py --extra-tokens 61111 --zero-read-tokens 200 --low-read-tokens 200`:
`du -sh --apparent-size` 495M (fixture width 326M); peak 1.114 GB, 62 s.
Fix: print the measured size (0.50 GB) in both.

## H11 - minor - tests/relabel_synthetic.py - 80 10.5
Problem: 10.5 states relabel_synthetic needs under 0.2 GB at real width; measured 0.64-0.67 GB (P and K at 62,713
tokens), 0.56-0.59 GB at fixture width; not reported in the delivery and not checked.
Check: child peak (RUSAGE_CHILDREN) of `relabel_synthetic.py SRC DST --variant P` on the real-width data: 0.672 GB,
52 s; K 0.638 GB, 11 s.
Fix: report the measured figures in the delivery and docs/testing.md (they fit the 6 GB budget), or read the
whole-file columns of `label_sets` (DE `drug` column, data label columns) per row group to meet 0.2 GB.

## H12 - minor - tests/test_inert.py:94 (`_base_has_flag`) - 80 6 step 3
Problem: uses `flags.any_set`, which the contract's `tahoemap/flags.py` does not define, so it always returns True:
mode `blank` then requires `flag_units_changed >= 1` even when the base has no flag set, a FAIL the spec excludes.
Check: `grep -n '^def ' tahoemap/flags.py` in the contract worktree: no `any_set`; the function returns True when the
attribute is missing.
Fix: decide from the base itself: any non-zero value in a unit of role `flag` / `flag_tally` of the compared stages
(read through the FileSpecs, or `flags.read_mask(out, id)` for every registry id of the converted stages).

## Responses (fix step)

Every response was reproduced first (the review's probe or check), fixed in owned files and covered by a check that
fails on the old code. Runs with `TAHOEMAP_TEST_MEMORY_GB=6`.

- H1 - fixed (a19990cb). `generator_unchanged` keeps the byte comparison of the 44 files under `data/` and
  `metadata/` and compares 30 of the 32 e1e107c truth keys by value; the two keys the spec changes are checked against
  their new definitions: `truth["generator"]["file"]` equals the e1e107c `generator` string
  (`tests/make_synthetic_tahoe.py`), and `truth["generator_sha1"]` equals the sha1 of the current generator and
  snapshot files, computed by the check itself (`generator_sha1()`). Cached data written by another generator is
  regenerated into `harness/gen_seed0`. Test: the check (PASS: 44 files, 0 differ; 30 of 32 keys, 0 changed; both
  new definitions hold); a probe with `generator.file = "x.py"` gives FAIL.
- H2 - fixed (93d5d088). `_helpers.run_streamed` measures the child's process tree: on Linux VmHWM (per address
  space) and the summed VmRSS of the child's process group from `/proc` every 0.05 s (`_TreePeak`); `wait4`
  `ru_maxrss` is used only when it exceeds the parent's own high-water mark at start; Windows keeps `peak_wset`;
  elsewhere `ru_maxrss` is named an upper bound. `RunInfo.peak_how` names the method in every detail
  (test_scale, compare_memory). `compare_memory` gives SKIP when nothing was compared. Reproduced: parent holding
  1.5 GB, child `pass` -> 1.534 GB before; 0.002 GB after (child at 0.4 GB -> 0.430; grandchild at 0.6 GB -> 0.644).
  Test: new check `test_harness::peak_measure` (parent holding 0.5 GB: child `pass` 0.005 GB < 0.1; child holding
  0.3 GB 0.330 GB in 0.3..0.45).
- H3 - fixed (c7cd6a7f). Arrays are read block by block (`ArraySource`: plain reads of about 1 Mi elements, no
  memory map, whose touched pages count as resident memory); a tied axis other than axis 0 is ordered inside each
  tie group from block passes (the groups of both runs together, `_tie_groups`), a tied axis 0 by its row order; the
  whole array is never materialised; the p99 scale is exact (`scale_source`, multi-level histogram). Reproduced:
  review probe p3 (0.32 GB per run with 200 tied genes: +1.98 GB). Test: `compare_memory` case 2 (4000 x 20000
  float32, 200 tied genes permuted, mode invariance P): peak 0.199 GB against 1.0; controls 21 (tied slices swapped
  SAME; a value inside a tied slice DIFF; untied slices swapped DIFF); `p99_exact` 34 arrays, 0 unequal.
- H4 - fixed (71e360c8, 2fcf2a6b). Tables are aligned with numpy: key columns coded consistently across both runs
  (`_codes_union`), combined into one integer id (mixed radix, or dense codes beyond 2^62), one argsort per side and a
  binary search on (id, occurrence); duplicate keys are ordered by their compared values; values are compared in
  chunks of 1 Mi rows; parquet columns are read row group by row group with the Arrow pool released. Reproduced:
  review probe p2 (3 M rows +1,841 MB). Test: `compare_memory` case 1 (5,000,000 rows, three keys, rows permuted,
  mode same): peak 0.556 GB against the 2.6 bound 0.90 GB. Streaming row groups in step (2.2 step 2) is not
  implemented: the numpy alignment meets the bound (deviation in the delivery).
- H5 - fixed (c7cd6a7f). A unit of role key / key_ref with an entity is mapped through `ctx.rep` (tie_rep) block by
  block, and sorted along the last axis when the Col is `multiset`. Reproduced: probe p1 (`toy/nbr.npy`, DIFF 2 of
  4). Test: controls 22 (tied members exchanged SAME; a member replaced by an untied index DIFF; ordered members
  permuted DIFF; multiset members permuted SAME).
- H6 - fixed (90de72bd). Whenever a stage is compared, the FileSpecs without a stage are compared too (top-level
  files of OUT and the folders of stage-less specs: `run_options.json`, `stages/*.json`); a stamp only with its own
  stage; an undeclared file at the top of OUT is EXTRA. Reproduced: probe p4 (stamps differing, units only
  `toy/x.npy`). Test: controls 23 (a stamp value changed DIFF; `flags_mode.flags` changed in inert EXCLUDED_FLAG
  changed 1; `run_options.json` min_cells OPTION; the stamp of a stage not compared SAME; an undeclared top file
  EXTRA).
- H7 - fixed (8056129a). compare() filters variant X to `common.NUMERIC_STAGES` whether the stage list is given or
  not and lists the others in `Report.schema_only`; `test_invariance` puts them in the block detail with the result of
  `schema_complete`, and a schema_complete FAIL fails the block. Test: control 24 (X with the stage list given: a
  later stage differs -> not compared, `schema_only` lists it).
- H8 - fixed (46f6d54c). The inner set is taken from `inner_specs=` (toys) or `schema.load().inner_specs[name]`
  (list or `{"specs": [...]}`); the decoder is chosen by kind: tsf through `tahoemap.tsf_reader` (`<array>.npy`,
  `<table>.parquet`, `meta.json`, `header.json`), html by the `tm-data` block (`<key>.json`, or `<key>.parquet`
  when declared) with the remaining shell compared by its text rule, js by its `TAHOE_SHARD` line or the JSON
  arguments of its call; the decoded folders are compared as a tree. NOT_COMPARED (with the reason) remains for no
  inner name, an undeclared set, another kind, or a decoder module that is absent. Reproduced: probe p5. Test:
  controls 25 (html: rows permuted and a run_fact changed SAME; a tm-data value DIFF; the shell DIFF), 26 (js call:
  rows permuted SAME; a value DIFF), 27 (tsf: labels relabelled SAME; an array value DIFF; an undeclared set
  NOT_COMPARED).
- H9 - fixed (468c6eba, 889bc594). The docstrings and printed texts name the e1e107c strings by where they are
  written (for example "the e1e107c direction heading vault.py writes", "the e1e107c sentence query.py prints"),
  the printed detail reads "planted cell-number-drop drug-doses shown with the e1e107c alert", the fixture README
  counts "129 action records (ChEMBL `drug_mechanism` rows)", and "driver" became "parent process". Reproduced: 36
  hits with the contract's `banned_hits`, and a 37th (`RAISED BY`) once headings in capitals were scanned. Test: new
  check `test_harness::texts_numbers_only` (docstrings of 24 owned files, printed texts of the harness's own
  modules, the harness docs; identifier spans removed; a planted probe must give 2 hits): with the contract's
  `common.banned_hits` 0 hits, planted probe 2 hits; SKIP on this branch while `banned_hits` is not landed.
- H10 - fixed (82388367). Root cause: `_helpers._glob_bytes("DIR/**")` counted each file once per folder above it
  (glob returns the folders and the files; each folder was walked), so the 0.495 GB of data read 1.59 GB; the same
  helper serves test_scale's disk and temporaries rules and test_invariance's disk precheck. It now counts each file
  once; test_scale regenerates a generator record without `disk_once`. Measured with the fixed helper: real width
  (62,713 tokens) 0.52 GB of data (495 MiB), peak 1.114 GB, 51 s; fixture width 0.34 GB, peak 0.96 GB, 30 s;
  `docs/testing.md` and the delivery print these. Test: new check `test_harness::glob_bytes_once` (files of 50 to
  300 B at depths 1 to 4: `DIR/**` 650 B; the old helper gives 2,700 B).
- H11 - reported, not reduced (deviation). Measured with `run_streamed`: fixture width P 0.657 GB (42 s), K 0.610 GB
  (9 s); real width (62,713 tokens) P 0.695 GB (52 s), K 0.671 GB (11 s). 80 10.5's 0.2 GB is not met: the peak is
  the same at both widths (whole data files are read and rewritten, P shuffles rows inside each file); it fits the
  6 GB test budget. Stated in `docs/testing.md` section 6 and the delivery.
- H12 - fixed (864df1a0). `test_inert._base_has_flag(base, stages)` reads the base itself through the FileSpecs
  (`compare_outputs.flag_units_set`: set positions of units of role flag / flag_tally, rows of flag record tables)
  and the blank block's detail names what it found. Reproduced: `flags.any_set` is not in the contract's flags.py, so
  the old function returned True for every base. Test: new check `test_harness::inert_base_flags` (6 toy bases: all
  unset and values only -> no change required; one mask position, a tally, a record row with fields, a key-only
  record row -> change required; the old function gives True for all 6).
