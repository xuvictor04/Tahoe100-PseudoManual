# Review: package contract (round 1)

Branch `obj/contract`, head 7ff00d84. The review read `plan/brief.md`, `plan/spec/read/contract.md` (contract sections
1-9 and 11, items of Part E), `plan/deliveries/contract.md` and the diff `finalized...obj/contract`. It ran the
acceptance commands with `TAHOEMAP_TEST_MEMORY_GB=6` and checked the code with negative-control probes. Each probe ran
in a throw-away copy of the tree (`git archive HEAD` under the scratch folder). The worktree was not changed.

Re-run results (same as the delivery):
- `python3 tests/test_contract.py --workdir <scratch>/tc_fresh`: 39 checks, PASS 21, SKIP 6, LEGACY 12, FAIL 0
  (pipeline 1.8 min).
- `python3 tests/run_tests.py --seed 0 --workdir <scratch>/rt`: 167 passed, 9 warnings, 1 failed (the `checks`
  stage-order block), exit 1.

Recomputed by the review with its own code:
- The hash primitives of 3.3.1-3.3.2, written in pure Python integers: `mix64`, `value_codes`, the profile
  fingerprints, the token digests (rows split and permuted, with `-0.0`, zero-read tokens and identical tokens), the
  entity digests and `label_free_seed`. All are bit-identical to `keys.py`.
- `bh_log10` matches a plain Benjamini-Hochberg run on 1,000 p values with one NaN.
- The random flag mask of 4.6 reproduces the spec's seed text.
- `common.CITATION` equals `explorer.CITATION`.
- `dims_from_build` on the fixture run gives G 1205, N 672, L 18, D 283, DR 95, P 7, NP 12083, VP 20.

Scale: `DigestAccumulator` at G = 62,713 ran 2,000 profile rows in 8.7 s with a 612 MB peak RSS. At NP = 67,200
that is about 4.9 min, and the memory is bounded by the 2**22-cell blocks. `flags_random_blocks`: 117 MB traced on
2**25 positions. Windows: `close_memmap` closes the map with numpy 1.26.4 (Python 3.11) and with numpy 2.5.3.

Nine problems were found.

## R1 - major - ft_scan fails on the call that contract 3.1.10 requires of every converted stage

- File and line: `tests/test_contract.py:262` (`FT_THRESHOLD_CALLS` holds `thresholds_in_effect`) and `:266` (`FT_ALLOW`
  lists only `cli._run_converted` and `schema.readme`).
- Rule: contract 3.1.10. Each converted stage writes `info.json["flag_thresholds"] = flags.thresholds_in_effect(stage)`.
  Contract 4.7 and 1.4 make every `thresholds_in_effect` call outside FLAG_FUNCTIONS an ft_scan FAIL. The spec
  contradicts itself here and the package gives no reasoned resolution.
- Problem: the first converted stage (core, round 2) that follows 3.1.10 fails the land check `test_contract --static`.
  It would need a request to a contract-owned file.
- Check: in a copy of the tree, a converted module `tahoemap/zz_probe.py` whose `run_stage` returns
  `{"flag_thresholds": flags.thresholds_in_effect("effects")}` gives
  `[FAIL] test_contract::ft_scan -- tahoemap.zz_probe:9 flags.thresholds_in_effect() outside FLAG_FUNCTIONS`.
- Fix:
  1. Add one contract helper, for example `common.stage_records(stage) -> {"parameters": schema.parameters_record(stage),
     "flag_thresholds": flags.thresholds_in_effect(stage)}`.
  2. Put `tahoemap.common.stage_records` in `FT_ALLOW` and pin it in `SIGNATURES`.
  3. Tell the stage packages (docs/contract.md, 3.1.10) to write it into `info.json`.
  4. In the STAMP FileSpec, declare `info.flag_thresholds.*` with role `flag_record` (nullable). Otherwise a stage that
     also returns the record in its stamp `info` gets an inert `extreme` DIFF through `info.*` (role `statistic`).

## R2 - major - ft_scan misses attribute reads and import aliases (brief 4 lesson)

- File and line: `tests/test_contract.py:827-881` (`c_ft_scan`), `:473-517` (`flags_aliases`, `flags_call_name`).
- Rule: A3, contract 4.7, brief section 4 ("ft_scan must catch attribute and import-alias reads and scan every module").
- Problem: only Call nodes are matched, plus a `Subscript` with the constant `"thresholds"`. The following go through
  unseen:
  - `GET = F.threshold` (an attribute read) followed by `GET(...)`.
  - `importlib.import_module("tahoemap.flags").threshold(...)`.
  - `F.registry()[fid].thresholds`. `registry()` returns `FlagEntry` objects, so `.thresholds` on its items is the
    real access path. The `registry()[...]["thresholds"]` rule cannot fire on working code.
- Check: a converted probe module holding the three spellings above (outside any FLAG_FUNCTION) gives
  `[PASS] test_contract::ft_scan -- 0 problems; 39 modules`.
- Fix:
  - Report any `ast.Attribute` in Load context whose attribute is in `FT_THRESHOLD_CALLS` (and, in stage modules,
    `FT_UNIT_CALLS`) and whose base resolves to the flags module, called or not.
  - Treat `importlib.import_module` / `__import__` with the literal `"tahoemap.flags"` or `".flags"` as a flags module
    alias.
  - Report `.thresholds` on any expression that contains a `registry()` or `entry()` call of flags, or on a name bound
    from one, outside FLAG_FUNCTIONS.
  - Add the three spellings as negative controls inside `c_ft_scan`, so a check that passes on nothing is visible.

## R3 - major - numeric_tree misses reads of reference/ and xref/ through common's named constants

- File and line: `tahoemap/xref_registry.py:181-228` (`scan_module_file`), `:52-56` (`DECLARATIONS`).
- Rule: A2, contract 1.3 and 3.5. Numeric stages never read `reference/` or `xref/`.
- Problem: only string literals are checked. common exports `REFERENCE_STAGE`, `XREF_STAGE`, `XREF_STAGES`,
  `REFERENCE_CACHE`, `STAGE_DIRS` and `cache_folder()`. A converted numeric module can build a reference path from
  them with no literal. The run-time guard `numeric_beside_xref` is a permanent SKIP (R4), so nothing catches it.
- Check: appending
  `os.path.join(out, common.STAGE_DIRS[common.REFERENCE_STAGE], "genes.parquet")` and
  `os.path.join(out, common.REFERENCE_CACHE)` to the converted module `tahoemap/keys.py` in a copy gives
  `[LEGACY] test_contract::numeric_tree -- ... (5 converted)`, with no problem for keys.
- Fix: in converted numeric modules other than the declarations of common itself, report:
  - attribute uses and `from .common import` of `REFERENCE_STAGE`, `XREF_STAGE`, `XREF_STAGES`, `REFERENCE_CACHE`,
    `cache_folder`;
  - `STAGE_DIRS[...]` / `STAGE_READS[...]` indexed by one of them;
  - any use of `xref_registry.read`.

  Add this probe as a negative control.

## R4 - major - four contract checks are SKIP stubs that never run, also after their owners land

- File and line: `tests/test_contract.py:2203` (`c_xref_writes`), `:2209` (`c_numeric_beside_xref`), `:2305`
  (`c_lists_on`), `:2311` (`c_explorer_paths`).
- Rule: contract 1.3 (`xref_writes`, `numeric_beside_xref`), REVIEW-DATA-DOCS-147 (the `--with-suite-lists` half),
  LOOKUPS-EXPLORER-214 (`explorer_paths`, SKIP only before explorer-data), 8.6 (a required SKIP is a FAIL in
  integration mode).
- Problem: each function returns SKIP in every branch. Once `tahoemap/xref.py`, `compare_outputs.py` or explorer-data
  exists, they return texts such as "the rerun ... is run by the integration step" or "the path record check is not
  written yet in this version". Only contract may edit `test_contract.py`, so xref (round 5), explorer-data (round 8)
  and integration inherit checks that cannot pass. The delivery says "SKIP until xref", "SKIP until explorer-data",
  which misreports this.
- Check: `grep -n "return \"SKIP\"" tests/test_contract.py` at 2205-2215, 2307-2314. No branch computes anything.
- Fix: implement the four checks as the spec states, each gated on its precondition:
  - `xref_writes`: run `xref` on a copy and compare the file lists (size, sha256) before and after, leaving out the
    run_fact top files; `run_options.json` is compared by content.
  - `numeric_beside_xref`: `--from tables --to comparisons` on a copy that holds `reference/` and `xref/`, then
    `compare_outputs.compare(mode="same")`.
  - The `--with-suite-lists` half: `--from xref --with-suite-lists` on a copy; the suite-list files exist with source
    `suite_list:*`.
  - `explorer_paths`: `EXPLORER_PATHS` against `links.data_path` and `d/paths.js`.

  Where an input does not exist yet, keep SKIP with that reason. If a check cannot be written now, file
  `plan/requests/contract--<n>.md` and state it in the delivery.

## R5 - major - lists_off_on passes while the default run writes AI-compiled list results

- File and line: `tests/test_contract.py:2287-2302` (`c_lists_off`).
- Rule: brief 3.6 and D-defaults ("the AI-compiled lists are off by default"), REVIEW-DATA-DOCS-147 and -160 (every
  reader completes with empty sections; no unit or flag of source `suite_list:*`), 8.6 (a strict check on an
  unconverted module is LEGACY, counted and named, not PASS).
- Problem: the check looks only for flag files whose id has source `suite_list:*`. The registry is empty, so this is
  always true. On the fixture run (no `--with-suite-lists`), the legacy validate stage writes the results of the 19
  AI-compiled `control_sets.json` lists and the line controls. The check reports
  `[PASS] lists_off_on -- 0 problems; 13 active stages finished, 0 suite-list flags in the registry`. A user rule that
  does not hold yet is shown as met. At integration the check would still not look at units: FileSpecs with
  `when="with_suite_lists"`, and columns or files built from `control_sets.json`, `drug_classes.json` or
  `NAME_PATTERN_RE`.
- Check: `wc -l <scratch>/tc_fresh/out_seed0/validation/control_sets.csv validation/line_controls.csv` gives 42 and 43
  lines (41 and 42 rows from the suite lists, for example `control,NRF2,...,n_listed 21`), next to the PASS above.
- Fix:
  1. FAIL when any file exists whose FileSpec has `when` = `with_suite_lists` (or a unit whose definition or `row_rule`
     names a suite list) in a run without the option.
  2. Report LEGACY, naming the modules and output files, for every legacy module that reads `control_sets.json`,
     `drug_classes.json` or `NAME_PATTERN_RE`. Today these are direction, embed, explorer, mechanisms, query,
     reference, tables, validate and vault. Their outputs include `validation/control_sets.csv` and
     `validation/line_controls.csv`.
  3. Keep the `--with-suite-lists` half (R4).

## R6 - minor - docs call the AI-compiled suite lists "published"

- File and line: `docs/contract.md:71` ("the xref and validate stages also read the published suite lists") and
  `docs/flags.md:59` (`suite_list:<list>` = "a published list").
- Rule: brief 3.6. Suite lists are the AI-compiled lists (`control_sets.json`, the line controls, the proteasome rule,
  `drug_classes.json`, `NAME_PATTERN_RE`), off by default and labelled as suite lists. Published lists (Tirosh 2016,
  `gene_set_lists.json`) are cross-references. The docs give the AI-compiled lists the wrong source in the user's flag
  dictionary.
- Check: `grep -n published docs/contract.md docs/flags.md`.
- Fix: "the lists compiled for this suite (`tahoemap/data/control_sets.json`, `drug_classes.json`, the name rules);
  not published lists; off unless `--with-suite-lists`". In docs/flags.md: "`suite_list:<list>`: a list compiled
  for this suite (not a published list), only with `--with-suite-lists`". Published lists use source `xref:<part>`.

## R7 - minor - bh_log10 holds 64 bytes per test, undocumented

- File and line: `tahoemap/common.py:1116-1134`.
- Rule: brief 4 (comparisons level_pairs, 18.4 M tests: "BH via a sorted copy in blocks (~8 B/test); mem_need must
  match"), contract 3.1.5 (`mem_holds` lists every array held at the peak, sorted BH copies included).
- Problem: one call holds float64 input, result, values, `order` int64, `fin` int64, `adj` and the reversed
  accumulate. The docstring does not say so. A stage `need()` that counts "~8 B/test" from the brief under-reports
  memory by about 8x.
- Check: `tracemalloc` peak of `common.bh_log10` on 1 M and 4 M tests is 64.0 B/test both times. At 18.4 M tests that
  is 1.18 GB (`scripts/bh_mem.py` in the review folder).
- Fix: state the holds in the docstring ("peak about 64 bytes per finite test, float64") and export
  `common.BH_BYTES_PER_TEST = 64` for `need()` functions. Or add a blockwise variant (sorted float32/float64 copy plus
  an int32 order: about 12-16 B/test) for families above a size.

## R8 - minor - the land check fails if contract lands before harness

- File and line: `tests/retire/contract.txt:1`, `plan/deliveries/contract.md` (test results).
- Rule: contract 8.5 step 2 (`run_tests.py --seed 0`: no FAIL; legacy blocks not retired), 8.2 (land order "either").
- Problem: the stage-order block of `tests/checks.py` fails. Its retire entry only takes effect through the harness's
  runner. With the legacy `run_tests.py` the land check exits 1, so contract cannot land first. The delivery calls
  the failure "retired above" and does not name the order.
- Check: `TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/run_tests.py --seed 0` gives `167 passed, 9 warnings, 1 failed`,
  `EXIT 1`. The failure is `[FAIL] run: stage order: reference right after tensor ...`.
- Fix: write in the delivery (Decisions) that contract lands after harness, whose runner applies
  `tests/retire/contract.txt`. Or, at the land step, run the harness runner from `obj/harness` and record the RETIRED
  count.

## R9 - minor - model names in the package's commit messages

- File and line: the commits `finalized..obj/contract` (6 commits) and the WIP commits on `finalized` made by
  `plan/tools/wip_save.sh` (line with `Co-Authored-By`).
- Rule: brief 2 ("No model identifiers in code, commits, docs or artifacts"), contract 8.1 ("never a model name in a
  commit message").
- Problem: every commit message ends with a `Co-Authored-By: ...` trailer that names a model. The bundle
  `plan/wip/contract.bundle` that is pushed to the public `finalized` carries these messages, and the WIP commits on
  `finalized` carry the same trailer.
- Check: `git log --format=%B finalized..obj/contract | grep -ic "opus"` gives 6. `git log --format=%B -8 finalized`
  has 16 matching lines.
- Fix: the land step's squash commit message leaves out the model-naming trailer. `wip_save.sh` (plan tooling)
  writes a trailer without a model name. The brief's rule takes precedence over the default attribution trailer.

---

# Responses of the fix step (package contract)

Each finding was reproduced first on a copy of the tree (`W/fix/probe`, `W/fix/p2`; W = the fix step's
work folder, outside the repository), then fixed in contract-owned files, with a check that fails on
the reviewer's probe. Commits on `obj/contract` after the review: `27c11816` (R1 R2 R3 R6 R7), `175afbc9` (R9
request), `d5b87bb4` (R5), `5e7f3def` (R4), `215914c9` (docs), `c3c86c0a` (responses, delivery), `d703c7c9` and
`ead53e80` (R8 request), `af02f762` (R8: runner items, retire until, request contract--3), and the final delivery
commit.

## R1 - fixed

- Reproduced: with the round-1 `tests/test_contract.py`, a converted probe whose `run_stage` returns
  `{"flag_thresholds": flags.thresholds_in_effect("effects")}` gives `[FAIL] ft_scan -- tahoemap.zz_probe:7
  flags.thresholds_in_effect() outside FLAG_FUNCTIONS`.
- Resolution of 3.1.10 against 4.7: the record of 3.1.10 is the one threshold read allowed outside FLAG_FUNCTIONS,
  in two spellings:
  1. `common.stage_records(stage) -> {"parameters": schema.parameters_record(stage), "flag_thresholds":
     flags.thresholds_in_effect(stage)}` (new; in `FT_ALLOW` and `SIGNATURES`; documented in `docs/contract.md`
     (Stages) and `docs/flags.md` (Thresholds)). Stage packages write `info.update(common.stage_records(stage))`.
  2. `flags.thresholds_in_effect(stage)` whose value goes straight into the record: a dict literal value under the
     key `"flag_thresholds"`, `x["flag_thresholds"] = ...`, or the keyword `flag_thresholds=`. This is the spelling
     the area specs (10-core, 20-tables, 30-space, 40-comparisons, 50-reference-xref) write, so their packages pass
     without a request. Any other use (`t = flags.thresholds_in_effect(s)`) is a hit, and in a stage module a
     threshold read back out of such a record (`info["flag_thresholds"][fid][name]`) is a hit.
- STAMP FileSpec: `info.flag_thresholds.*.*` (float64, role `flag_record`, nullable) before `info.*`, so a stage that
  returns the record in its stamp `info` has it compared as a flag record.
- Check: `ft_scan` negative controls 14 (`t = flags.thresholds_in_effect(...)`: hit), 16 (read back: hit), 17-19
  (the three allowed spellings: 0 hits). The same probe now gives `[PASS] ft_scan`.

## R2 - fixed

- Reproduced: the probe with `GET = F.threshold`, `importlib.import_module("tahoemap.flags").threshold(...)` and
  `F.registry()[fid].thresholds` gave 0 hits for the probe with the round-1 scan.
- Fix (`tests/test_contract.py`): `FlagsRefs` resolves every spelling of the flags module (imports and aliases,
  `import tahoemap as T; T.flags`, `importlib.import_module` / `__import__` with `tahoemap.flags` or `.flags`,
  `sys.modules["tahoemap.flags"]`, names assigned from any of these) and of its attributes (attribute reads called or
  not, `from .flags import threshold as t`, star import, `getattr(F, "...")`, `vars(F)[...]`, `F.__dict__[...]`).
  `ft_scan_tree` reports any Load of a threshold attribute (and, in stage modules, of a unit reader) outside
  FLAG_FUNCTIONS, and `.thresholds` / `["thresholds"]` / `getattr(x, "thresholds")` on an expression that holds a
  `registry()` or `entry()` call or a name bound from one (assignments, for loops, comprehensions, with, walrus).
- Check: 19 negative controls (`FT_CONTROLS`) run inside `ft_scan`; each spelling of the review is one of them. The
  review's probe now gives `[FAIL] ft_scan -- 4 problem(s)` (lines 6, 10, 11, 12 of the probe).

## R3 - fixed

- Reproduced: appending the review's two `os.path.join` lines to `tahoemap/keys.py` left `keys` with 0 problems
  under the round-1 `xref_registry`.
- Fix (`tahoemap/xref_registry.py`): `scan_module_source` (new, pinned) charges, in converted numeric modules other
  than `common`, every attribute, name, `getattr` literal and from-import of `XREF_NAMES` (`REFERENCE_STAGE`,
  `XREF_STAGE`, `XREF_STAGES`, `REFERENCE_CACHE`, `cache_folder`; so `STAGE_DIRS[common.REFERENCE_STAGE]` and
  `STAGE_READS[...]` indexed by them are covered) and every use or import of `xref_registry.read`. Two contract
  functions that name the stages for the machinery and read no file of theirs are listed with their reason in
  `XREF_NAME_USES` (`flags.flag_folder`, `schema.check_records`).
- Check: 10 negative controls (`NT_CONTROLS`) inside `numeric_tree`, the review's probe first. The probe in a copy now
  gives `[FAIL] numeric_tree -- keys (keys.py:477): reaches a cross-reference stage through .REFERENCE_STAGE ...;
  (keys.py:478) ... .REFERENCE_CACHE`. Legacy counts unchanged (atlas_core 4, embed 2, relations 13, tables 18,
  tlib 17).

## R4 - fixed

The four checks now compute their result once their input exists; SKIP is kept only while it does not, with that
reason:
- `xref_writes`: when `tahoemap/xref.py` exists: copies OUT, runs `--from xref --to xref` (data, cache and truth of
  the command in `run.log`, `--offline`, the test memory), compares size and sha256 of every file before and after
  (run-fact files at OUT's top left out), `run_options.json` by content (the xref RESULT options of cli and the
  parts). The stamps of later stages that cli clears before running a stage (their inputs changed) are counted as
  removals, not writes.
- `numeric_beside_xref`: when a numeric stage after effects is converted and `tests/compare_outputs.py` exists:
  copies OUT (reference/ and, when xref is active, xref/ must be present), runs `--from tables --to comparisons`,
  `compare_outputs.compare(out, copy, "same", stages=<converted>)`; legacy numeric stages are rerun and named
  (LEGACY).
- `lists_off_on:with_suite_lists`: when xref exists: copies OUT, runs `--from xref --with-suite-lists`; every stage
  from xref on must finish (new stamps), each required FileSpec with `when="with_suite_lists"` must have a file, at
  least one such file must exist, `source` columns must hold `suite_list:<list>`.
- `explorer_paths`: when explorer-data landed: `links.data_path(kind, key)` against `EXPLORER_PATHS` for every kind
  (sample keys 0, 7, 1234 or a name; both readings of the `b = col // 16` keys), `d/paths.js` of a converted
  explorer output against the record, and (once explorer-app landed) the JS files for path patterns of their own.
  Two negative controls of the comparison run in every state.
- Tested on toy stages in a probe tree (W/fix/p2: converted toy `xref` and `comparisons`, the spec's
  `EXPLORER_PATHS`, a toy `links.data_path`), positive and negative:
  `xref_writes` PASS / FAIL (`tables/zz_written_by_xref.txt` named); `lists_off_on:with_suite_lists` PASS / FAIL
  ("no effect" when the toy writes no suite file); `numeric_beside_xref` LEGACY (comparisons SAME 2; tables, embed,
  relations, graph named) / FAIL (DIFF 1 with a noisy toy); `explorer_paths` PASS / FAIL (`l/00.js` against
  `l/000.js`). No request was needed.
- The delivery no longer says "SKIP until": it names each precondition.

## R5 - fixed

- Reproduced: the round-1 file gives `[PASS] lists_off_on -- 0 problems` on the fixture run, beside
  `validation/control_sets.csv` (41 rows) and `validation/line_controls.csv` (42 rows).
- Fix: `lists_off_on` (and the new static `lists_off_on:code`) scans every module for suite-list reads (a path
  literal of `control_sets.json` / `drug_classes.json`, the name patterns `PROTEASOME_RE`, `PROTEASOME_EXCLUDE`,
  `NOISE_RNA_RE`, and in legacy modules an import of `mechanisms`). Converted modules other than the gated readers
  (`mechanisms`, `xref_parts.effects`) FAIL; legacy readers are LEGACY, named with their spellings and the files they
  built in the run (validate: `control_sets.csv` 41 rows, `opposite_pairs.csv` 5, `line_controls.csv` 42,
  `module_enrichment.csv` 15, `module_labels.csv` 31, `drug_moa.csv` 34). On the run: FAIL for any file of a FileSpec
  with `when="with_suite_lists"`, any filled unit whose definition or rule names a suite list in a converted table,
  any suite-list flag file or flag id.
- Check: negative controls inside the check (a toy run folder with a when-file, a filled suite unit and a suite flag
  file: 3 problems; a converted module naming `control_sets.json` and `NOISE_RNA_RE`). On the fixture run the check is
  now LEGACY with 11 legacy readers; with a `when="with_suite_lists"` file planted it FAILs.

## R6 - fixed

- `docs/flags.md`: "`suite_list:<list>` | a list compiled for this suite (`tahoemap/data/control_sets.json`: the gene
  and drug sets, the line controls and the proteasome rule; `drug_classes.json`; `suite_list:name_rules` ...); not a
  published list (published lists are cross-references, source `xref:<part>`); only with `--with-suite-lists`, off by
  default". `docs/contract.md` (option table and rule A2) reworded the same way.
- Check: `flags_doc` now fails on "published suite list(s)" and on a `suite_list:<list>` row without "compiled for
  this suite", "not a published list", "off by default" (on the round-1 docs: 2 problems).

## R7 - fixed

- Reproduced: tracemalloc peak 58.9 B/test (1 M and 4 M tests, 9 % NaN) with the round-1 `bh_log10`.
- Fix: `bh_log10` rewritten: one stable argsort of the whole input (NaN and +inf sort last), int32 order, the sorted
  copy adjusted in place in blocks of `BH_BLOCK` (2**20), in-place reversed minimum, the result filled last. The
  result is bit-identical to the round-1 function (sizes 0 to 2.5 M, NaN, +-inf, ties, 2-D, float32 input). Peak
  about 19.5 B/test for float64 input (27.5 for float32). `common.bh_bytes(n, dtype)` (new, pinned) is the upper bound
  for `need()`: 20 B/test (+8 for a non-float64 input, +8 above 2**31 tests) plus three blocks; the docstrings state
  it. At 18.4 M tests: 0.37 GB (was 1.18 GB).
- Check: `bh_memory` (static): plain BH equality on 1,000 p values, tracemalloc peak <= `bh_bytes` on 2 M float64, 2 M
  float32 and 0.3 M float64 tests (0.59-0.68 of the bound).

## R8 - fixed (delivery and two contract defects the land run found); harness interactions filed

- Reproduced: the legacy `tests/run_tests.py --seed 0` exits 1 on the `checks` stage-order block (167 passed, 9
  warnings, 1 failed).
- The delivery now states the land order: contract lands after harness (or with it), because only the harness
  runner applies `tests/retire/contract.txt`.
- Running the harness runner on a tree of `obj/contract` + `obj/harness` (fb99ae0d) showed a second interaction:
  the retired block `test_export::basic` also makes the first export that `review_copy`, `refusals` and `force` use;
  the runner does not execute a retired block (8.6), so those blocks fail and `force`'s SystemExit ends the runner
  without its summary. With the entry removed they pass (only `basic`'s two README lines fail, the retired ones); on
  harness alone they pass. The fix is in harness files (the session setup of `tests/test_export.py`, SystemExit in
  `_helpers.run_block`): request `plan/requests/contract--2.md`.
- The full harness run on that tree (with the setup of `contract--2.md` as a scratch patch, not in any branch) found
  two contract defects, both fixed in `tests/test_contract.py` and `tests/retire/contract.txt` (commit `af02f762`):
  1. `test_contract.run(ctx)` returned Results of a second module object (`from tests import _helpers`, not the
     runner's `_helpers`) with the block id in the `test` field: 41 "unrecognised item" FAILs, and the entries naming
     `test_contract::stage_order` failed as "did not run". Now `runner_items` builds Results of
     `sys.modules["_helpers"]` with block `test_contract::<check>`, and the checks run in a child process. Check:
     `runner_items` (isinstance against the runner's class; negative control: a second module object of the file).
  2. `test_windows::files` was retired `until harness`; harness lands first, so the entry was ignored and the block
     failed. Now `until -`. Check: `retire_entries` (`until` must be a package of a later round; negative control: the
     round-1 line).
  And three harness checks that fail only with the contract present, filed as `plan/requests/contract--3.md`:
  `compare_controls` (toy compares call `keys.tie_rep`, which raises `KeysMissing` without key tables: 24 of 41
  controls NOT_COMPARED), `compare_memory` (the child's wait4 peak includes the runner's own pages: 0.998 GB on harness
  alone, 1.053 GB here, bound 1.0) and the `files` line of `test_windows.py`.
- Result after the fixes: 269 PASS, 3 FAIL, 37 SKIP, 1 WARN, 14 LEGACY, 3 RETIRED, 0 RETIRED_PENDING; the contract's
  43 rows have no FAIL and its 3 retire entries are RETIRED; the FAILs are `compare_controls`, `compare_memory`
  (`contract--3.md`) and `test_surfaces::lookup_wave3_checks`, which fails on harness alone as well.

## R9 - fixed for this branch; request filed for the tool

- The 6 commits of `finalized..obj/contract` were reworded without the trailer (`git filter-branch --msg-filter`,
  trees unchanged); every later commit of this package carries no trailer. A case-insensitive search of `git log
  --format=%B finalized..obj/contract` for the model and vendor words of the trailer gives 0 lines.
- `plan/tools/wip_save.sh` is plan tooling, not a contract file: request `plan/requests/contract--1.md` asks to drop
  its trailer paragraph and to leave it out of the land and amendment squash messages. WIP commits already on
  `finalized` keep theirs (no force-push).
