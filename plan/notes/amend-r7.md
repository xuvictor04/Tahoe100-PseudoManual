# amend-r7 notes (amendment step after round 7)

Worktree <session scratchpad>/wt/amend-r7, branch obj/amend-r7 from finalized cb9fcfb7.
Logs: <session scratchpad>/amend-r7-logs, work folders amend-r7-work (not committed).
Restore: git fetch plan/wip/amend-r7.bundle obj/amend-r7:obj/amend-r7

Open requests with landed owners: lookups--2, -3, -7 (surfaces-base), lookups--4, -5 (contract), lookups--6 (harness).
Standing finals (contract, core, harness, reference, space, surfaces-base, tables, xref, validate-genotype, vault,
map, lookups): deferred to round 9 (contract 8.3). Not landed owners: comparisons--5, -6, validate-genotype--8, -9
(plan), core--4, tables--1, map--1 (explorer-data).

## Progress
- 12:16 worktree created.
- 12:20 lookups--3 applied (2f77ee1d): dossier line NOPE on the amend-r6 dev OUT: finalized AttributeError traceback,
  now 'no line matches' exit 1; dossier line hct116 builds (706 lines).
- 12:22 lookups--7 applied: surfaces._level_ids through _scan_rows (first keys shown) + _keys_in (packed int64 isin,
  np.unique fallback). On amend-r6 main_inert random_1 OUT: gene MTAP 18.7 s -> 1.6 s, CDKN1A 17.9 -> 1.6, NQO1 18.1
  -> 1.6, dossier gene MTAP 17.4 -> 1.6; texts byte-identical old/new on random_1 and base (gene x3, line, drug, pair,
  dossier). Logs amend-r7-logs/l7.
- 12:25 lookups--5 applied (bace9571): attribute uses inside retired blocks, and inside module-level helpers used only
  from retired blocks (checks.lookup_direction: Q.Out at checks.py:927), are RETIRED. With query.DEPRECATED emptied
  (temporary, not committed): imports_resolve LEGACY only (the known test_windows.py:495 tahoemap.review), RETIRED 17
  in 4 blocks; without the helper rule 1 FAIL (checks.py:927).
- 12:26 lookups--4 applied: cli docstring lines, --top / --lines help, --lines nargs='?' const=True, query.main called
  directly when converted. signature --up MTAP,CDKN1A --lines A549,HCT116 on dev OUT: per-line sections 'all 10'
  (2 lines x 5); bare --lines 'all 90' (18 lines). cli, line_length, no_model_names PASS. Docs regenerate pending.
- 12:28 lookups--2 applied: surfaces.to_console(sections, width, wide=False, out=None) = to_markdown of narrow(s, width)
  (narrow, twin_units, TWIN_MARKS, CELL_MAX moved from query into surfaces; param console_cell_max in
  schema_parts/surfaces_base.py; query keeps its copies until lookups--final, round 9). Scratch check
  amend-r7-tools/tl_console.py (query.render through S.to_console in memory) on dev OUT: test_lookups
  columns_named_when_dropped, every_command, top_all PASS; 46 texts, 0 differ from query.render.
- 12:31 lookups--6 applied (9fffaae9): compare_outputs _cut_flag_ids (xref:/suite_list: ids out of Flags cells,
  Flags: lines, legend lines; unit 'xref flag ids' XREF_LABEL R/X, RULE N/K; blank runs squeezed), _tie_rows order
  heads (Ctx.order_heads from role 'order': rank, rank_ba, mutual_rank, member_order, component_*_rank),
  compare_text(outs=...) builds a real Ctx; flag sources from the registry always. test_invariance passes label rules
  + outs, test_inert outs. Controls 43-44 (test_harness lookup_text_controls): 165 controls, 0 wrong. docs/testing.md.
  Scratch amend-r7-tools/surf_cmp.py on amend-r6 main_inv R (30 of 745 look-ups): old rules 26 differ, new 0.
- 12:32 docs regenerated (method.md console_cell_max; quick-start options --top/--lines); test_docs _option_default
  shows 'off' for a False default (--lines nargs='?').
- 12:33 long runs started on dd38714d (detached with setsid; a container restart kills them: rerun the same
  commands): inv1 = test_invariance --to map --seed 0 --variants R,N,K --lookups --keep --workdir amend-r7-work/inv
  (log amend-r7-logs/inv1.log); inert1 = test_inert --to map --seed 0 --keep --workdir amend-r7-work/inert
  (inert1.log). To start once inv/base exists: inv2 = --reuse-base --variants P,X --lookups --keep (same workdir);
  inv3 = --reuse-base --variants D,S,K:options,chunks:min,chunks:7 --keep; then run_tests --seed 0 (rt1.log).
- 12:43 rt1 started (run_tests --seed 0, worktree, log rt1.log, work /tmp/tahoemap_test_934353d5). static
  (worktree): 31 checks PASS 21 FAIL 2 LEGACY 8 -> line_length fixed (b26ac48e, a comment); finalized static PASS 22
  FAIL 1 (deprecated_unused 10) LEGACY 8: same set after the fix. Answers of lookups--2..7 committed (25361f56).
  Scratch surf_cmp on amend-r6 main_inv: P 25 + 40 + 18 lines 0 differ; N 25: old 22 differ, new 0.
- 12:53 inv1 restarted on 25361f56 (the first inv1 started on dd38714d; inv2 with --reuse-base found another git HEAD
  in the base key and re-ran the shared base under inv1's R: both killed, logs in amend-r7-logs/old). DO NOT COMMIT
  IN THE WORKTREE until inv2 (P,X --lookups) and inv3 (D,S,K:options,chunks:min,chunks:7) have started with
  --reuse-base after the base of inv1 is done. inert1 (dd38714d; own workdir) and rt1 unaffected.
- 13:01 regression (stage outputs unchanged by the surfaces changes): the inert base (dd38714d) copied, vault and map
  re-run there with finalized code (main checkout): compare 'same' vault+map: SAME 1839, CERTIFIED 3,
  EXCLUDED_RUN_FACT 20, DIFF 0 (amend-r7-work/regress/fin; logs regress_vault.log, regress_map.log).
- 13:10 inv1 base done (12.6 min, 25361f56); inv2 (P,X --lookups) and inv3 (D,S,K:options,chunks:min,chunks:7)
  started with --reuse-base: 'base: reused'. Commits in the worktree are safe again (plan files only; no code edits
  until the runs end).
- 13:46 so far: inert blank PASS (changed 276, SAME 4834), random:1 PASS (changed 386, SAME 4803); invariance D PASS
  (SAME 5315, OPTION 42, EXCLUDED_LABEL 11). inv1 and inv2 computing the base look-up texts (745 commands each,
  ~2 s each at load 12-16). rt1 in test_contract output checks.
- 14:15 inv R PASS (SAME 5043, XREF_LABEL 1687, EXCLUDED_LABEL 22, DIFF 0) and lookups:R PASS (745 commands, 0
  differ); S PASS (SAME 5358); inert extreme PASS (changed 306). rt1 FAILs so far = the known six (pipeline,
  explorer_command_line, deprecated_unused, schema_complete, lists_off_on x2).
- 14:35 inv P PASS (SAME 5343, EXCLUDED_LABEL 15) and lookups:P PASS (745, 0 differ); inert min_cells PASS (changed
  11). Remaining: inv N, K (+ look-ups), X (+ look-ups), K:options, chunks:min, chunks:7; inert 3 options modes;
  rt1 in test_comparisons.
- 14:55 K:options PASS (SAME 5180, RULE 1833). Waiting: N, K (+ look-ups), X (+ look-ups), chunks:min, chunks:7,
  inert options modes, rt1.
- 15:04 N PASS (SAME 5146, RULE 1578, EXCLUDED_LABEL 22) and lookups:N PASS (745, 0 differ).
- 15:16 worktree: X PASS (SAME 2066, OPTION 1) and lookups:X PASS (745, 0 differ); inv2 done. LAND STARTED: main
  checkout = finalized 1600f141 + 'git merge --squash obj/amend-r7' (staged; code equal to the branch; py_compile 101
  files 0 errors). Land runs from main (own workdirs, no --keep, no shared base): land_inv1 R,N,K,P; land_inv2 X,D,S
  (logs land_inv1.log, land_inv2.log); to start: land_inv3 K:options,chunks:min,chunks:7, land_inert, land_rt
  (run_tests --seed 0), static, test_docs. wip_save commits only notes/bundle paths: the staged merge stays staged.
- 15:28 worktree rt1 done (25361f56, 150 min): 392 PASS, 8 FAIL, 194 SKIP, 0 WARN, 12 LEGACY, 4 RETIRED; FAILs the
  known 8 (pipeline, explorer_command_line, deprecated_unused, schema_complete, lists_off_on x2,
  legacy_without_direction, planted_genotype); harness 19 PASS 2 SKIP (controls 165, 0-44, 0 wrong; blocks 159;
  retire 92 entries 0 problems); surfaces_rules 18, docs 18, lookups 19, vault 28, map 17 PASS. chunks:min PASS,
  inert blank:options PASS. Land static (main): PASS 22 FAIL 1 LEGACY 8 (= finalized); test_docs --regenerate 0
  files; added lines 387 (non-plan): 0 Python lines > 120, 0 model-name hits. land_rt started (log land_rt.log).
- 15:54 worktree: chunks:7 PASS (SAME 5358), inv3 done; inert random:1:options PASS (changed 409). land bases done
  (27-29 min at load ~19). land_inv3 started (K:options, chunks:min, chunks:7; log land_inv3.log). +13 SAME in every
  variant vs the map delivery's numbers are map units (S: map 340 vs 327 there); the finalized-code map stage gives
  the same output (regression check), so not caused by this step.
- 16:04 worktree invariance complete: 15 PASS (R, N, K, P, X, D, S, K:options, chunks:min, chunks:7; lookups:R, N, K,
  P, X: 745 commands each, 0 differ). K: SAME 5148, RULE 1574, EXCLUDED_LABEL 22. Inert: extreme:options left.
- 16:22 worktree inert complete: 7 PASS (extreme:options changed 317, SAME 5073; blank:options 298 SAME 5082;
  random:1:options 409 SAME 5049); all worktree checks done. Section (requests + worktree checks) committed in the
  branch (92813edf). land_inert started (log land_inert.log). Land runs: land_inv1 R PASS, land_inv2 X PASS so far;
  land_rt in test_contract output. Next: land numbers into the section (main), stage plan files from the branch,
  delete plan/wip/amend-r7.bundle in the land commit, commit, push, remove the worktree.
- 16:43 land so far: R PASS (SAME 5043, XREF_LABEL 1687), N PASS (5146, RULE 1578), X PASS (2066, OPTION 1), D PASS
  (5315, OPTION 42): equal to the worktree's. land_rt past test_contract output checks; land_inert base running.
- 17:10 land: K PASS (5148, RULE 1574), S PASS (5358); land_inv2 done (X, D, S). Left: P (land_inv1), K:options,
  chunks:min, chunks:7 (land_inv3), inert 7 modes (land_inert), land_rt (595 result lines).
- 17:29 land: P PASS (5343), K:options PASS (5180, RULE 1833), inert blank PASS (276); land_inv1 done (R, N, K, P).
- 17:47 land: chunks:min PASS, inert random:1 PASS (386), extreme PASS (306). land_rt at test_validate_rules.
- 17:58 land: invariance 10 of 10 PASS (chunks:7 last; numbers equal to the worktree's); land_rt 392 PASS, 8 FAIL
  (the known 8), 194 SKIP, 0 WARN, 12 LEGACY, 4 RETIRED (150.5 min). Waiting for land_inert (4 modes left).
- 18:16 land inert: blank, random:1, extreme, min_cells, blank:options PASS (276, 386, 306, 11, 298); 2 left. The
  section is staged in main (git checkout obj/amend-r7 -- plan/deliveries/amendments.md); land part drafted in
  amend-r7-logs/amend_section_land.md (fill LAND_INERT, append, git add, git rm plan/wip/amend-r7.bundle, commit).
- 18:33 land inert 7 of 7 PASS (equal to the worktree's). Land section appended and staged; plan/wip/amend-r7.bundle
  removed; landing commit next.
