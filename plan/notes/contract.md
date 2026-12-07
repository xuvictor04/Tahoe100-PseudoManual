# Notes: package contract (round 1)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/contract (branch obj/contract, from finalized cfecd526)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/contract

## Status
- 2026-12-06 22:47 started; worktree created; spec read (brief, read/contract.md).
- No open requests addressed to contract.
- 23:05 milestones 1, 2, 4 written (common.py, flags.py + registry header, schema.py, keys.py); keys checked
  bit-exact against a brute-force digest; committed and saved.
- 23:15 milestones 3, 5, 6, 7 (schema parts, xref_registry, cli, launcher, __init__, requirements, .gitignore,
  .gitattributes); committed a23f90a9, saved.
- 23:37 milestones 8, 9 (tests/test_contract.py, tests/retire/contract.txt, docs/flags.md, docs/contract.md,
  plan/requests/contract--final.md); committed f0135bc9, saved (c71f28f5).
- 23:38 acceptance runs started in the background: test_contract fresh fixture run (W/tc_fresh, log
  W/logs/tc_fresh.log), then run_tests --seed 0 (W/run2, log W/logs/run2_tests.log).

## Decisions
- common.write_json is strict (NaN/inf -> null, TypeError names the key path); watch legacy stages.
- CERT_HINT keeps the word 'truststore' (package name): listed in contract SOURCE_IDENTIFIERS.
- Deprecated names kept in common.DEPRECATED (all -> explorer-app).
- STAGES = new list (2.1); legacy consumers that test the old order are retired (contract.txt).
- SIGNATURES pins str(inspect.signature) of the implementation; keys.line_keys/well_keys/dd_keys/vp_keys carry
  optional trailing parameters (n_cells, plate_tie_size, drug_tie_first) beyond the spec's list.
- ft_scan allow list: cli._run_converted (configure) and schema.readme (thresholds in effect, 5.8 README section).
- Legacy effects: the stamp's vehicle record is the rule that module applies (prefix DMSO over sample_map labels);
  --vehicle with legacy effects logs that it is applied once core converts effects.
- stamp_stage inputs: a STAGE_READS stage replaced by its legacy stage (comparisons -> direction) reads that stamp.
- abs_paths removed from the launcher: its only caller was cmd_review; duplicate --repo is made absolute by
  cmd_duplicate's own loop (as at e1e107c), which CORE-139 keeps.
- docs/flags.md names the part docs by the rule docs/flags/<package>.md (flags_doc accepts the rule), so packages
  adding parts need no request to edit a contract file.
- lookups_write_nothing read-only pass: not informative as root (permissions do not bind); the manifest of OUT and
  of an empty working folder is compared instead.
- tahoemap/__init__.py and __main__.py define CONTRACT (contract-owned; strict checks apply to them).

## Retire entries (tests/retire/contract.txt)
- checks::stage order ... -> test_contract::stage_order, until -, TESTS-67
- test_export::basic -> test_contract::stage_order, until explorer-data, TESTS-202 (README rows from STAGES)
- test_windows::files -> test_contract::in_use_text, until harness, CORE-11 ("review run" in FileInUse text)

## Done (item ids)
CORE-01 02 03 06 07 10 11 13 14 16 17 107 123 124 125 126 131 133 134 138 139 140 141 142 144 145;
TABLES-112 113 114; DIRECTION-109; VALIDATE-REFERENCE-04 105; VAULT-30; MAP-119; LOOKUPS-EXPLORER-04 38 78 102
114 122 154 214 (SKIP until explorer-data); REVIEW-DATA-DOCS-147 160 180 302 376 380; TESTS-25 49 50 67 139 145
157 202; REFERENCE-XREF-N01 N15; HARNESS-DOCS-N09.

- 23:50 acceptance done; delivery written (plan/deliveries/contract.md); committed 7ff00d84.

## Commands that pass (TAHOEMAP_TEST_MEMORY_GB=6)
- python3 tests/test_contract.py --static: 25 checks, PASS 17, LEGACY 8, FAIL 0 (23:49)
- python3 tests/test_contract.py --workdir W/tc_fresh (fresh fixture run, pipeline 0.8 min): 39 checks, PASS 21,
  SKIP 6, LEGACY 12, FAIL 0
- python3 tests/test_contract.py --out W/run2/out_seed0: 39 checks, PASS 21, SKIP 6, LEGACY 12, FAIL 0
- python3 tests/run_tests.py --seed 0 (W/run2): 167 passed, 9 warnings, 1 failed (checks stage-order block, retired
  in tests/retire/contract.txt; baseline cfecd526: 168 passed, 9 warnings)
- test_windows.py: 48 checks, 1 failed (files, retired); test_export.py: 71 checks, 2 failed (basic, retired);
  test_port.py: PASS; test_direction.py --no-scale: 58 passed; test_review.py: fails (API client absent; D3)
- invariance / inert / scale: DEFERRED (harness files absent; contract owns no stage)

## Left
- nothing for round 1; contract--final.md stays open until round 9.

## Fix step (review plan/reviews/contract.md, R1-R9)
- 00:04 fix step started. Review copied to plan/reviews/contract.md (worktree).
- 00:20 R1 R2 R3 R6 R7 fixed, committed; branch commits reworded without the model-naming trailer (R9;
  filter-branch over finalized..obj/contract, content unchanged: old head 090cedfa = new 27c11816 tree).
  Request plan/requests/contract--1.md (wip_save.sh trailer, plan tooling).
  - R1: common.stage_records(stage) (FT_ALLOW, SIGNATURES); ft_scan also accepts thresholds_in_effect() whose value
    goes straight into a 'flag_thresholds' record (dict key, x['flag_thresholds'] =, keyword); reading a threshold
    back out of such a record in a stage module is a hit. STAMP: info.flag_thresholds.*.* flag_record.
  - R2: tests/test_contract.py FlagsRefs + ft_scan_tree; 19 negative controls (FT_CONTROLS) inside ft_scan.
  - R3: xref_registry.scan_module_source, XREF_NAMES, XREF_NAME_USES (flags.flag_folder, schema.check_records);
    10 negative controls (NT_CONTROLS) inside numeric_tree.
  - R6: docs reworded; flags_doc checks the wording (suite_list_wording).
  - R7: bh_log10 rewritten (bit-identical; ~20 B/test float64), common.bh_bytes, BH_BLOCK; check bh_memory.
- Next: R5 (lists_off), R4 (xref_writes, numeric_beside_xref, lists_on, explorer_paths), R8 (delivery), acceptance.
- 00:25 R5 fixed (lists_off_on: legacy readers + outputs, FileSpec when, suite units, controls; new static check
  lists_off_on:code); R4 fixed (xref_writes, numeric_beside_xref, lists_on, explorer_paths implemented, gated).
  Probe trees: W/fix/p2 (toy converted xref + comparisons + explorer_data part + links.data_path):
  xref_writes PASS / FAIL with TOY_XREF_BAD; lists_on PASS / FAIL with TOY_NO_SUITE; lists_off FAIL with a
  suite.parquet planted; numeric_beside_xref LEGACY (comparisons SAME 2) / FAIL with TOY_CMP_BAD; explorer_paths PASS
  / FAIL with a second width. xref_writes allows the later stamps cli clears (removal only).
  Docs updated (stage_records, XREF names, bh_bytes). Commits 5e7f3def, 215914c9.
- 00:26 R8: combined tree contract+harness (W/fix/combined, branch heads 5e7f3def + obj/harness fb99ae0d), harness
  runner run_tests.py --seed 0 started in the background (log W/fix/combined_run.log).
- 00:31 combined harness runner killed by the kernel (OOM, exit 137) during the legacy checks block (after
  "tahoe gene HMOX1"); memory free afterwards (another process vp.py of the shared machine was running). Restarted
  with --reuse (log W/fix/combined_run.log; first log W/fix/combined_run.oom.log). Review responses written into
  plan/reviews/contract.md (worktree); delivery decisions and audit rows updated (numbers pending).
- 00:40 R8 investigation: harness runner on contract+harness: retired test_export::basic holds the shared first
  export -> review_copy/refusals FAIL, force SystemExit ends the runner (no summary). Harness alone: PASS; with the
  entry removed: only basic's 2 README lines FAIL. Request plan/requests/contract--2.md (harness: setup outside
  basic, SystemExit in run_block). Also harness test_surfaces lookup_wave3 FAILs on the combined output (harness-only
  tree too; contract's e1e107c test_surfaces passes) - noted in the request.
  Full combined run with a scratch patch (setup outside basic) running: log W/fix/combined_run.full.log.
- 01:00 full combined run 1 (scratch patch): 246 PASS, 47 FAIL. 41 FAILs were "unrecognised item": test_contract.run
  returned Results of tests._helpers (a second module object; the runner imports `_helpers`) with block '' and the
  block id in `test`; so the retire replacements test_contract::stage_order "did not run". test_windows::files ran
  and failed: its retire entry had until=harness (harness lands first -> entry ignored). Harness-only checks failing
  only with contract present: compare_controls (compare_outputs toy mode calls keys.tie_rep -> KeysMissing -> 24
  NOT_COMPARED), compare_memory (wait4 ru_maxrss of a child includes the runner's resident pages; measured
  python -c pass 0.019 GB fresh vs 0.361 GB after 0.35 GB in the parent).
- 01:10 fixed in contract files (commit af02f762): runner_items (sys.modules['_helpers'].Result, test
  'test_contract', block 'test_contract::<check>'), child_rows (checks in a child process, --json), new static checks
  runner_items and retire_entries (until must be a later round than the contract, packages.json; negative controls);
  test_windows::files until '-'. Request plan/requests/contract--3.md (harness: compare_outputs toy keys, child peak
  RSS, test_windows files line).
- 01:15 full combined run 2: 269 PASS, 3 FAIL, 37 SKIP, 1 WARN, 14 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (226 s);
  contract rows PASS 23 SKIP 6 LEGACY 14; FAILs: compare_controls, compare_memory (1.053 GB), lookup_wave3.
  Harness alone full run: 250 PASS, 1 FAIL (lookup_wave3), 32 SKIP, 1 WARN; compare_memory SKIP at 0.998 GB.
- 01:40 acceptance on the worktree: static 29 checks PASS 20 LEGACY 9; fresh W/tc_fix 43 checks PASS 23 SKIP 6
  LEGACY 14; legacy run_tests 167 passed 9 warnings 1 failed (stage order, retired); test_windows 48/1 (files,
  retired); test_export 71/2 (basic README lines, retired); test_port 2/2; test_direction 58/0. Delivery: test
  results, requests, decisions, Review responses section; review file R8 updated.
