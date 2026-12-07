# Notes: package harness (round 1)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/harness (branch obj/harness, from finalized cfecd526)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/harness

## Status log
- 2026-12-06 22:47 started; worktree created; spec read (plan/spec/read/harness.md, 3590 lines).
- 2026-12-06 23:02 commit c5558a58: tests/_helpers.py, tests/synth_plants/, generator options (GENERATOR_VERSION 2).
- 2026-12-06 23:19 commit 762ae453: relabel_synthetic.py (7 variants verified on gen_new), compare_outputs.py.
- 2026-12-06 23:3x commit a8f1fc7e: legacy files as blocks; 9ff8c07c: docstrings, snapshot, pipeline_with_fixtures,
  blocks.tsv (223 blocks), retire README + harness.txt.
- 2026-12-07 00:0x commit 8db9b1f5: test_harness, test_invariance, test_inert, test_scale, docs/testing.md,
  schema_parts/harness.py, requirements-test.txt.

- 2026-12-07 00:46 FIX STEP started (review plan/reviews/harness.md, H1-H12).
- 00:47 a19990cb H1 fixed (generator_unchanged checks generator.file / generator_sha1 by their new definition).
- 00:49 93d5d088 H2 fixed (run_streamed: /proc VmHWM/VmRSS of the child's tree; peak_measure check; compare_memory
  SKIP when nothing compared).
- 00:56 c7cd6a7f H3+H5 (array blocks, tie orders, key arrays); 01:02 71e360c8 H4 (numpy table alignment, row-group
  reads); 01:03 2fcf2a6b compare_memory synthetic cases (table 5M rows peak 0.555 GB / bound 0.90; array 0.32 GB tied
  peak 0.198 GB / bound 1.0).
- 01:04 90de72bd H6 (stage-less FileSpecs: stamps, run_options.json); 01:05 8056129a H7 (X filter on given stages);
  01:06 46f6d54c H8 (containers decoded by kind: tsf, html tm-data, js call; controls 25-27).
- 01:13 468c6eba + 01:14 889bc594 H9 (docstrings / printed texts reworded; texts_numbers_only with a planted probe;
  0 hits with the contract's banned_hits).
- 01:16 864df1a0 H12 (test_inert blank rule reads the base: compare_outputs.flag_units_set; check inert_base_flags).
- 01:18 measured H10/H11 with run_streamed: generator fixture 0.96 GB 30 s 0.34 GB data, real 1.114 GB 51 s
  0.52 GB data; relabel fixture P 0.657 / K 0.610 GB, real P 0.695 / K 0.671 GB (80 10.5's 0.2 GB not met: deviation).
- 01:19 82388367 H10 root cause: _helpers._glob_bytes counted each file once per folder above it (DIR/** -> 1.59 GB
  for 0.495 GB); fixed, check glob_bytes_once; test_scale regenerates records without disk_once.
- 01:27 41e3b130 delivery (sections 2, 6, 8, 9, 10, 11 review responses), docs/testing.md (how compare_outputs reads
  runs, peak method, measured sizes), review copy with responses. FIX STEP DONE.

## Decisions
- contract is not landed (round 1, parallel build): harness imports contract modules lazily; missing ->
  SKIP "contract module missing" (80-harness-docs 18.1). test_contract.py absent -> DEFERRED (request-caused).
- Options the legacy cli lacks (--memory-gb, --vehicle, --with-suite-lists, --with-tahoe-de, --exclude-plates)
  are detected via cli.make_parser() and dropped; variants needing them (D, X, K:options) -> SKIP, request-caused.
- Toy data of test_harness: the spec's `--plates 2 --genes 200` is refused by the e1e107c generator (plates 3..12,
  genes >= 429, and design asserts below ~1000 genes / 12 lines); toy = --plates 3 --lines 12 --cells 5 --genes 1000.
- generator_unchanged: data/ and metadata/ byte-identical to e1e107c (44 files); truth keys `generator` and
  `generator_sha1` differ: 4.3 defines a new section named `generator` and the sha1 is of the changed script. Spec
  rule conflict -> FAIL kept (rule-caused), not hidden.
- truth_identities: the failed well/sample and the vehicle are absent from wells.csv / drugdose.csv of the legacy OUT
  by design; they are checked against failed_wells.csv / wells.csv is_dmso and listed in the detail.
- plants_isolated: sample_metadata and the DE table summarise the edited cells; only the edited well's rows may differ
  (fixed a real leak: plug-in path computed per-cell UMI means in float64 for every well).
- test_scale: legacy stages are LEGACY "need() missing" and not run unless a converted stage needs them; temporaries
  rule two-sided (contract 9 item 6 wins over area 7.2).
- Baseline must use the short default workdir (/tmp/tahoemap_test_<hash8>).

- 2026-12-07 00:1x commits 87518073 (cutter, fixture README, harness--final, reference_fixture check), ad5fddef
  (real_os windows block), 6619973e (invariance dossier/lookups/unread, disk precheck, heavy lock), 26e24c71
  (launcher_stop reaper), fb99ae0d (delivery). DELIVERED.

## Left
- nothing for round 1; open: harness--final in round 9; relabel_synthetic peak 0.6-0.7 GB vs 80 10.5's 0.2 GB
  (deviation); texts_numbers_only SKIP until contract's common.banned_hits lands (0 hits against the contract wt).

## Commands that pass (with counts)
- FIX STEP FINAL (code at 82388367, head 41e3b130 docs/plan only): run_tests --seed 0: 257 PASS, 0 FAIL, 30 SKIP,
  1 WARN, 251.2 s. test_harness 18 PASS / 0 FAIL / 3 SKIP (29 s; 62 controls 0 wrong). list-blocks 223. invariance
  9 SKIP, inert 4 SKIP. test_scale generator PASS (peak 1.091 GB, need 1.392, data 0.52 GB), build/effects LEGACY,
  d5 SKIP. test_windows 43/43. texts_numbers_only vs contract wt: 0 hits, probe 2. Logs: work/harness/fix/acc/.
- FINAL (head 26e24c71): run_tests --seed 0: 252 PASS, 1 FAIL (generator_unchanged, rule-caused), 30 SKIP, 1 WARN,
  257.8 s. test_harness 13 PASS / 1 FAIL / 3 SKIP. list-blocks 223. invariance 9 SKIP, inert 4 SKIP. test_scale
  generator PASS, build/effects LEGACY, d5 SKIP. test_windows 43/43. Browser (private venv) 18 PASS.
- run_tests --seed 0 at 9ff8c07c: 246 PASS, 6 FAIL (test_harness, fixed since except generator_unchanged), 30 SKIP,
  1 WARN, 401.7 s.
- test_windows standalone: 44 checks, 44 PASS.
- test_scale --stages build,effects --genes 62713: generator PASS (peak 1.096 GB, need 1.392 GB, 0.8 min, 1.59 GB),
  build/effects LEGACY, d5_tokens SKIP.

## Land attempt round 1 (2026-12-07): NOT landed
Squash of obj/harness 41e3b130 onto finalized 28660cba (contract landed) failed land checks; finalized reset.
Logs: /tmp/claude-0/s/755430931814/scratchpad/work/harness/land/*.log (scratch, may be lost).
- test_contract --static: 29 checks, PASS 20, LEGACY 9 (exit 0) - fine.
- test_harness: 15 PASS, 2 FAIL, 4 SKIP. compare_controls: 30 of 62 wrong, mostly NOT_COMPARED "keys of gene
  missing": with tahoemap.keys now importable, CompareCtx.rep() calls keys.tie_rep on the toy OUT, gets
  FileNotFoundError and raises LookupError; before contract landed ImportError gave identity (r=None) in toy mode.
  Fix: in toy mode (specs given) treat the missing keys file as identity, or give the toy controls a tie_rep.
  Also control 5 (edge stored (b,a), sided cols swapped) gave DIFF instead of SAME. compare_memory: table side
  NOT_COMPARED x5 (same cause).
- test_windows: 42 of 43; files: FileInUse message check wants "review run" and "Excel"; contract's
  tahoemap/common.py message no longer contains "review run". Update the expectation to the landed wording.
- run_tests --seed 0: exit 1 without a summary, stopped in test_export "force" (export --include: RUN_REPORT.md
  does not exist); before it test_export::review_copy and ::refusals FAIL (DEST/README.md missing; non-empty
  DEST without --force not refused). Check whether these follow contract's changes or the harness's test edits.
- --list-blocks: 223 blocks, exit 0.

## Land repair 1 (2026-12-07)
- 01:44 started; merged finalized (28660cba + 94764d58) into obj/harness: fd112810, clean. Requests contract--2,
  contract--3 open for harness. Work folder: work/harness/repair1/.
- 01:46 4ff6a762 contract--3 item 1: compare_outputs Ctx.rep: toy outputs use tie_rep= or the identity, never
  tahoemap.keys; control 28 added (64 controls, 0 wrong; old code 31 wrong). compare_memory PASS (table SAME x5).
- 01:47 95539426 contract--2 (test_export first export in session setup; SystemExit in a block = FAIL via
  _helpers.BLOCK_ERRORS in run_block and run_tests' in-process calls) and contract--3 item 3 (test_windows files
  expects the landed in_use_text: file, OS error, Excel, no review wording): test_windows 43/43.
  contract--3 item 2 (ru_maxrss) was already fixed by H2 (93d5d088). Next: request to contract to drop the
  test_windows::files retire entry; full run_tests (log work/harness/repair1/run_tests_1.log, default workdir).
- 01:58 ff70391b status_mapping checks SystemExit -> FAIL; plan/requests/harness--1.md (to contract: drop the
  test_windows::files retire entry). Then answers of contract--2/--3 committed (STATUS applied).
  Acceptance at ff70391b (logs work/harness/repair1/): test_contract --static PASS 20 LEGACY 9 exit 0; run_tests
  --seed 0 278 PASS 0 FAIL 35 SKIP 1 WARN 14 LEGACY 3 RETIRED 0 PENDING (279 s; test_export all PASS, basic and
  test_windows::files RETIRED); test_harness (default workdir) 19 PASS 0 FAIL 2 SKIP (integration only);
  test_windows 43/43; list-blocks 223; invariance 9 SKIP; inert 4 SKIP; test_scale generator PASS (peak 1.117,
  need 1.392, 0.52 GB, 0.8 min) build/effects LEGACY d5 SKIP. Next: delivery 'Land repair 1', final run_tests.
- 02:1x 49340c24 delivery (section 6 acceptance on the merged tree, section 10 requests, section 12 land repair 1),
  docs/testing.md (SystemExit in a block, toy tie_rep); texts_numbers_only PASS 0 hits. Final run_tests at 49340c24
  (clean): 278 PASS 0 FAIL 35 SKIP 1 WARN 14 LEGACY 3 RETIRED 0 PENDING, 283 s, exit 0. da3982bb delivery numbers.
  LAND REPAIR 1 DONE. Open: harness--1 (to contract, drop test_windows::files retire entry; amendment step).

## Commands that pass (land repair 1, head da3982bb; logs work/harness/repair1/)
- test_contract --static: 29 checks, 20 PASS, 9 LEGACY, exit 0.
- run_tests --seed 0: 278 PASS, 0 FAIL, 35 SKIP, 1 WARN, 14 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (283 s).
- test_harness (default workdir): 19 PASS, 0 FAIL, 2 SKIP (integration-only). compare_controls 64 (0-28), 0 wrong.
- test_windows 43/43; --list-blocks 223; test_invariance --to explorer 9 SKIP; test_inert --to explorer 4 SKIP;
  test_scale build,effects at 62713: generator PASS (peak 1.117 GB, need 1.392), build/effects LEGACY, d5 SKIP.
