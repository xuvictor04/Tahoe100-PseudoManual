# Notes: package surfaces-base (round 2)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/surfaces-base (branch obj/surfaces-base, from finalized 9f9b7eb4)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/surfaces-base

## Status
- 2026-12-07 02:29 started; worktree created from finalized; spec read (brief, read/surfaces-base.md).
- No open requests addressed to surfaces-base.
- 02:30 baseline run_tests --seed 0 on the unchanged tree (W/rt0, log W/logs/rt0_baseline.log): 278 PASS, 2 FAIL,
  36 SKIP, 1 WARN, 12 LEGACY, 2 RETIRED. The 2 FAIL are test_contract::deleted and ::no_model_names, both on the
  review files this package deletes.
- 02:51 commit 0cd451bd (surfaces.py, schema part, surface_parts loader, review files deleted, retire entry,
  standing request); wip_save pushed.
- 02:57 tests/test_surfaces_rules.py written; first run on W/rt0 fixture in progress.
- 03:03 rules test on W/rt0: kinds, values_exact, planted_responder, orders, caps, no_banned_words,
  legacy_and_converted, writes_nothing, cellosaurus_link, cache_invalidation PASS; comparisons SKIP;
  review_remainder_imports FAIL (request surfaces-base--2). Commit 330049b6, wip_save pushed.
- 03:04 test_invariance --dossier (9 variants): 18 SKIP (no converted stage); test_inert 4 modes: 4 SKIP (no flag
  unit). run_tests --seed 0 on a fresh workdir W/rt1 started (log W/logs/rt1.log).

- 03:11 run_tests --seed 0 (W/rt1, HEAD 330049b6, 464 s): 287 PASS, 2 FAIL (imports_resolve and
  review_remainder_imports, both request surfaces-base--2), 36 SKIP, 1 WARN (baseline checks (c)), 14 LEGACY,
  3 RETIRED (test_windows::signals among them).
- 03:14 test_contract fresh run (W/tc1): 43 checks, 22 PASS, 1 FAIL (surfaces-base--2), 6 SKIP, 14 LEGACY;
  --static: 29 checks, 19 PASS, 1 FAIL (same), 9 LEGACY. Dossier commands for every kind on W/rt1: exit 0.
- 03:16 delivery plan/deliveries/surfaces-base.md committed (c119233a); wip_save.

## Decisions
- Legacy G3/G4 read the atlas/effects arrays (every drug-dose with z > 0 / z < 0, label-free, complete) instead of
  tables/drug_effects (rows stored only for abs(z) >= 3 or q < 0.10); the drug_effects columns n_lines_*, n_wells,
  lfc_vs_dmso are joined where stored, and the note says so.
- Legacy entity keys: before core converts, the keys come from atlas/effects/genes.csv, drugdose.csv, lines.csv
  (row = col / dd / line); drug_rank = position in the sorted drug labels (legacy only; core's keys replace it).
- Absent arrays (DD_z_unscaled, DD_lfc_W0, DD_call...) are named in the section note, not printed as empty columns.
  One q form per output: log10_q (converted) with a q text column (R8), or the stored float32 q (legacy).
- Lists whose N is "finite values" (G10, P3, L2, L3) hold the finite rows; the NaN count is on the k-of-N line.
- comparisons_view is imported with importlib inside comparisons_section (R18 behaviour); a `from . import
  comparisons_view` of a module that does not exist yet is a FAIL of test_contract.imports_resolve.
- Cross-reference blocks: `## <title>`, `Cross-reference: <path> (<n> fields)`, table with `Xref <col>` headers,
  then the k-of-N line.
- --json: {"entity": ..., "sections": [...]} (to_json(sections, head=...)); numbers as stored, NaN null, inf "inf".
- main raises SystemExit(1 / 2) for none / several matches (cli's __main__ ignores main's return value).
- Request surfaces-base--2 (contract, tests/test_contract.py): imports_resolve must give LEGACY for
  tahoemap/review/tools.py:701 and RETIRED for tests/test_windows.py:495 (contract 7.2); today both are FAIL.
- Request surfaces-base--3 (harness): test_invariance._name gives an int token id for genes (TypeError in
  subprocess under --dossier --force-run); test_inert has no --dossier mode.
- The truth's vehicle entity (drug DMSO_TF) has no legacy drug row (e1e107c tables/drugs and drugdoses hold none):
  `kinds` checks that the dossier answers exit 1 "no drug matches" while D1 is legacy (common.is_vehicle with the
  effects stamp's rule); with the converted tables/drugs the vehicle must build like any drug.
- caps: no inert random:1 output exists in round 2 (no flag unit), so the "no flag changes rows" part uses a toy dense
  flag (flags.registry / entry / _flag_unit patched in a temp folder).

## Done (item ids)
- 70-surfaces 1.1 API, 1.2 dispatch (surface_parts.section), 2.1 command, 2.2 G1-G10 X1-X4 X11 C, 2.3 D1 D2 P1-P7
  X5-X7 X10 C, 2.4 L1-L7 X8-X10 C, 2.5 (no writes, maps closed, console replace count), 2.6 deletions.
- 12.1 schema part (OPTIONS --json, PARAMS dossier_n_* / summary_n_*, XREF_USES), 12.3 standing request.
- 10 retire entry test_windows::signals.

## Commands that pass (TAHOEMAP_TEST_MEMORY_GB=6)
- python -m tahoemap dossier gene col:434 / drug Bortezomib / dd Bortezomib 5 / line A549 --out W/rt0/out_seed0:
  exit 0; --json exit 0; unknown name exit 1.

## Left
- Nothing for the build step. Open: surfaces-base--2 (contract), surfaces-base--3 (harness), --final (round 9).
  Invariance --dossier and inert of the dossier DEFERRED until a stage converts and surfaces-base--3 is answered.

## Fix step (review round 2: F1-F7)
- 03:30 fix step started. Review copied to the worktree plan/reviews/surfaces-base.md. Fixture for checks:
  W/rt1/out_seed0 (G = 1,201 columns: 1,198 tokens + 3 module columns, D = 282, L = 18). Review tools under
  /tmp/claude-0/s/755430931814/scratchpad/review/surfaces-base/tools (verify.py, synth.py, peak.py).
- 03:36 surfaces.py fixes for F1-F7 written and committed (tests not yet): token-only gene frame (_module_cols,
  _token_pos, _module_note), DD twins (DD_TWINS), L7 component tokens, L3 counts, _baseline per row group + block
  median, G7/G8/G9/D1 notes, source() with E1E107C_VERSION and _run through source(), per-KIND docstring.
- 03:43 tests for F1-F7 written: kinds (+ _tokens_only), twins_beside, line_lists, notes, peak_real_width,
  legacy_and_converted (F7 cases + source() rule). On W/rt1: all 5 new PASS (11 s). Negative control on the delivered
  tree c119233a (W/fix/old_tree with the new test file): all 6 FAIL (line peak 0.504 GB there). Keyed reads of a
  non-partition key now go row group by row group (_scan_rows): line dossier at G = 62,713 peaks 0.26 GB (was 0.48).
  Commit after this line; next: full rules test, test_contract, run_tests fresh (W/rt2), delivery + review answers.
- 03:47 full rules test on W/rt1: 14 PASS, 1 SKIP (comparisons), 1 FAIL (review_remainder_imports, request
  surfaces-base--2). test_contract --static: 19 PASS, 1 FAIL (same request), 9 LEGACY. run_tests --seed 0 on a fresh
  W/rt2 started 03:47 (log W/logs/rt2.log, json W/logs/rt2.json).
- 03:53 review answers appended to plan/reviews/surfaces-base.md (worktree; scratch path written as <scratch>),
  delivery sections 2, 7, 9 (deviations 8-12), 10, 11 updated; D1 legacy note gives the e1e107c best_dd rule (-100);
  -87 wording corrected (no non-stored pair cosine is computed). Left: run_tests numbers into delivery section 6.
- 03:56 run_tests --seed 0 W/rt2 (code changed during the run: 68b32cef added the D1 note at 03:50): 291 PASS,
  2 FAIL (imports_resolve, review_remainder_imports: request surfaces-base--2), 36 SKIP, 1 WARN (checks (c)),
  14 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. 03:57 commit 119a84a2 (_scan_rows statistics skip: IndexError).
  Rules test at 119a84a2 on W/rt2: 14 PASS, 1 SKIP, 1 FAIL (request); peak_real_width line 0.271 GB 3.3 s.
  test_contract --static: 19 PASS, 1 FAIL (request), 9 LEGACY. run_tests on a fresh W/rt3 at 119a84a2 started
  (clean numbers for delivery section 6; log W/logs/rt3.log).
- 04:10 run_tests --seed 0 W/rt3 at 119a84a2 (545 s): 291 PASS, 2 FAIL (imports_resolve, review_remainder_imports:
  request surfaces-base--2), 36 SKIP, 1 WARN (checks (c)), 14 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. Rules test in it:
  14 PASS, 1 SKIP (comparisons), 1 FAIL (request); peak_real_width line 0.263 GB 4.0 s. Static: 0 lines over 120,
  0 model names. Delivery section 6 and the section 7 row updated, commit aa055121; wip_save next.
- Fix step done: F1-F7 all fixed with checks (answers in the worktree's plan/reviews/surfaces-base.md, delivery
  section 11). No new requests; open: surfaces-base--2 (contract), surfaces-base--3 (harness). Invariance --dossier
  and inert of the dossier stay DEFERRED.
