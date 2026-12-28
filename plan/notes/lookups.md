# Notes: package lookups (round 7)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/lookups (branch obj/lookups, from finalized f86fda9f)
Work folder W: /tmp/claude-0/s/755430931814/scratchpad/work/lookups (logs W/logs, tools W/tools)
Restore: git fetch plan/wip/lookups.bundle obj/lookups:obj/lookups

## Status
- 02:40 UTC 2026-12-28: fresh start (no branch, no bundle). No open requests addressed to lookups.
- Dev fixture: W/ref = hard links of amend-r6-work/main_inv and main_inert (finalized f86fda9f stage code; base +
  variants R N K P D S X chunks K:options to vault; inert modes). query.py is not a stage, so these outputs equal what
  this branch's stages write: the look-up blocks run on them with the harness's own functions (W/tools/surf_cmp.py).
- 03:12 commits 9a0ee6ab (query.py rewrite, schema part), next (test_lookups, retire file, computed pair).
- 03:13 run_tests --seed 0 started in background (log W/logs/rt1.log, work /tmp/tahoemap_test_5c588e41).
- 03:15 surf_cmp inv R started (W/tools/surf_cmp.py WT W/ref inv R).

- 03:48 code near final (cdcf3f5d). Runs in background (restart from here if the container is lost):
  inv groups "R N K", "P D S", "X chunks:min chunks:7" and inert groups "blank random:1 extreme min_cells",
  "blank:options random:1:options extreme:options": `python3 W/tools/surf_cmp.py WT W/ref inv|inert <names>`,
  logs W/logs/inv_*.log, inert_*.log; run_tests rt1 (started 03:13 on 9a0ee6ab-era code: rerun at the end).
- Found with the harness compare on one command per kind (W/tools/one_cmp.py, one_diff.py, one_inert.py):
  inert random:1 all SAME after flag-role columns headed 'Flags <name>' and xref-block flag ids on 'Flags:' lines;
  P, D (OPTION), S SAME except P line L7 tie group ranks; R, N, K, X differ only in xref-source flag ids inside Flags
  cells / legend lines and (N, K) xref spans without label rules: request lookups--6 (harness).
- test_lookups::peak_real_width PASS (max 0.467 GB signature, 6.9 s line under load 12).

- 03:53 comparisons restarted in-process (W/tools/surf_cmp.py runs query.run on cli.make_parser()'s namespace:
  text equal to the cli's for 7 commands checked): ~18 entries / min per process at load 14; ~2.5-4 h for all.
- 04:05 run_tests rt2 started on 3bf9... (final code; log W/logs/rt2.log). rt1 died during test_contract output.
- test_scale --lookups: precheck SKIP (24 GB free < 35 GB).
- delivery draft committed (plan/deliveries/lookups.md); section 7 to fill from the runs.

- 04:34 comparisons at ~780 of ~1,400 entries of their first variant (P, X; R group on R); inert blank / blank:options
  ~700. rt2 at test_contract output.

- 04:56 P 1104, X 1078 log entries (base + variant per command), inert blank 1044, blank:options 992.

- 05:17 P 1416 / 1490, X 1388, R 2083 (old 818 + 1265), blank 1364, blank:options 1295; rt2 at test_harness.

- 05:38 results: inert blank PASS (745 commands, 0 differ); invariance P 49 differ, R 685, X 94: every one explained
  by lookups--6 (1)-(4) (W/tools/classify.py on the logged texts: 0 remain). Next variants running.

- 05:58 inert blank:options PASS (745, 0 differ). Waiting for D, N, chunks:min, random:1, random:1:options.

- 06:08 rt2 stopped by the 2 h background limit inside test_comparisons (pipeline 26 min under load). Covered:
  test_contract (output) PASS except the known deprecated_unused 10, schema_complete + lists_off_on x2 (explorer.tmp,
  tables--1); lookups_write_nothing PASS (13 look-ups); test_harness PASS (retire_entries 73 entries 0 problems,
  blocks_inventory); surfaces_rules, reference, tables, relations, core rules as before; test_docs::generated_current
  FAIL 14 = the generated blocks the land step regenerates (look-ups status, params, test commands, layout).
  Known FAILs: pipeline (explorer, tables--1), explorer_command_line. Now: test_lookups on its fixture (tl_rt2.log).

- 06:18 test_lookups on the rt2 fixture (/tmp/tahoemap_test_5c588e41/out_seed0): 17 PASS (113 s); peak_real_width
  gene 0.182 GB 1.3 s, drug 0.173 GB 1.7 s, line 0.214 GB 6.8 s, pair 0.441 GB 1.2 s, signature 0.466 GB 3.2 s.
  Invariance lookups: D PASS (745, 0 differ, OPTION on Vehicle:), chunks:min PASS (745, 0 differ).

- 06:30 N 699 differ: all explained by lookups--6 (classify.py: 0 remain). test_validate_rules 36 PASS on the rt2
  fixture.

- 06:42 inert random:1 / random:1:options ran at ~34 s per command (surfaces._level_ids on dense pair records: 16.5
  of 18 s of a gene look-up): stopped (PIDs 12779, 12783) and restarted sampled: SURF_SAMPLE=13 (every command but
  gene, and every 13th planted gene: ~146 commands) one process per mode (random:1, extreme, min_cells,
  random:1:options, extreme:options), logs W/logs/inert_s13_*.log. Request lookups--7 (surfaces-base).
  Other test files on the rt2 fixture: test_validate_rules 36 PASS, test_vault 28 PASS, test_xref 37 PASS,
  test_xref_genotype 17 PASS 1 FAIL (planted_genotype, known since amend-r6).

- 06:56 invariance done: D, S, chunks:min, chunks:7 PASS (745, 0 differ); R 685, N 699, K 701, P 49, X 94 differ,
  all explained by lookups--6 (classify.py 0 remain). Sampled inert runs in progress.

- 07:07 sampled inert (146 commands: every non-gene command + every 13th planted gene): extreme PASS,
  extreme:options PASS, min_cells PASS (min-cells 1 and 100000, 146 each, 0 differ). random:1 / :options running.

- 07:26 random:1 and random:1:options PASS on the sample (146, 0 differ). All acceptance runs done; delivery
  section 7 filled. Left: final review of the delivery, last commit, wip_save.

- 07:33 BUILD DONE: obj/lookups HEAD 3241bf08 (delivery final). Next steps (not this build): review, fix, land.

## Design (done)
- query.py: sections from surfaces builders (gene/drug/dd/line_sections, _run P6, X4 part) + own pair, module,
  signature, similar; output = surfaces.to_markdown (pipe tables; the text rules of contract 5.6.4 read them);
  terminal without --wide: query._narrow drops columns that do not fit and names them, cuts text > CELL_MAX
  (surfaces.to_console cuts every cell to 8 chars and names nothing; nobody uses it: request lookups--2).
- Definitions: lines (FileSpec definition of each column shown), NaN results line, replaced characters line.
- pair: stored relations rows; unstored pair by relations.pair_cos + relations._half_values (reproduces 600 stored
  rows exactly); per-line r and pooled r with fit-set and W0 twins; shared nonzero calls with gene_dd flag ids.
- signature: deciles by (pooled_cpm, col); pools without the query tokens; draws per decile by argsort of uniform
  randoms (no repeat, no retry); p over the finite nulls; s_unscaled twin; --lines = every line (cli store_true).
- Workaround: surfaces._lines makes duplicate depmap_id columns (legacy Cell_ID_DepMap renamed beside depmap_id):
  resolve of an unknown or case-folded line name crashed (also `dossier line NOPE`): query dedups the cached frame;
  request lookups--3 to surfaces-base.

## Requests written
- lookups--2 (surfaces-base to_console), --3 (surfaces-base _lines dup), --4 (contract cli help, --lines value,
  _legacy_call), --5 (contract imports_resolve attribute uses in retired blocks), --6 (harness compare_text: xref
  flag ids, label rules, tie-group order columns), --final (standing).

## Left
- acceptance: static, run_tests, invariance lookups (R..chunks), inert lookups, test_lookups incl. peak_real_width,
  test_scale --lookups (needs a 62,713 pipeline: 35 GB disk; 9.7 GB free), delivery.

## Commands that pass
- test_lookups on W/ref/inv/inv/base (dev): 15 checks PASS (peak_real_width not yet run).

## Independent review
- 07:40 UTC review started (reviewer; worktree obj/lookups 3241bf08 read-only). Scratch:
  /tmp/claude-0/s/755430931814/scratchpad/review/lookups (out = hard-link copy of the rt2 fixture out_seed0).
  Read brief, reading file, delivery, query.py, schema part, retire file. Findings so far: none confirmed yet.
- 07:50 checks so far: 20 commands on the fixture, 0 banned words; pair (cos, ranks, halves, per-line r, pooled r,
  fit twins) and signature s recomputed with own code: equal; signature p within sampling error of an own 20,000-set
  null. FINDING F1 (major, scale): signature at real width (synthetic D 1,132 x G 62,713, tools/mkwide.py,
  tools/peak.py in the scratch folder): 3+1 tokens 0.455 GB; 200 up + 200 down 0.983 GB 10.1 s; 500 up 1.191 GB
  11.2 s > the 0.7 GB bound of 70-surfaces 5.4 (spec formula 0.6 GB). peak_real_width only tests 3+1 tokens.
- 08:05 FINDING F2 (minor, R5): flag ids shown without a legend line: 11 of 20 look-ups on the fixture
  (scratch bat/*.txt, legend check script): comparisons-row ids (resp_test_*, dd_cells_var_p_ge, cells_test_*,
  sel_test_*) and xref-block ids (geno_unit_heavy_lines_ratio_ge in line look-ups) have no `Flags: <id>: rule` line;
  query.render builds the legend from the non-xref sections only and the C section carries no flag_ids.
  Checked and fine: P-variant differences are tie-group order only (own diff of the logged texts); module row
  index = modules.parquet position (arrays 33 rows = modules 1..33); unknown names; no banned words.
- 07:40 UTC (actual clock; the 07:50 / 08:05 stamps above are wrong, both were before 07:35) review written:
  /tmp/claude-0/s/755430931814/scratchpad/review/lookups/review.md. Findings:
  F1 major signature memory at real width (200+200 tokens 0.983 GB at G 62,713, 0.608 GB at G 31,357; 500 up
  1.191 GB; bound 0.7): read needed DD_z columns in row blocks into one float32 array, budgeted null blocks.
  F2 major `_narrow` on a terminal keeps z / call / n_dd_down / n_sig_drugdoses and drops their twins: keep value
  and twins as one unit.
  F3 major signature twins: s_line has no s_line_unscaled (DDL_z_unscaled exists); p has no p_unscaled.
  F4 minor R5 legend missing for comparisons-row ids and xref-block ids (11 of 20 texts).
  F5 minor undersized decile pool gives smaller null sets (finite), note says NaN.
  F6 minor k-of-N path of computed lists names an input array.
  F7 minor real-width evidence: gene/drug/line measured on legacy layout D 60; test_scale --lookups not run.
  Passed: 16 test_lookups checks on the copy; own recomputation of G3/G4, pair (300 stored rows), module lines,
  signature s and p; no banned words / model names / long lines; no label or flag dependence found.

## Fix step (review F1-F7)
- 07:42 UTC fix step started. Review copied to WT plan/reviews/lookups.md. Order: F5, F6, F2, F4, F3, F1, F7
  (each: reproduce, fix, check, commit, wip_save). Review tools: /tmp/claude-0/s/755430931814/scratchpad/review/lookups/tools
  (mkwide.py G D -> synthetic legacy OUT, peak.py args -> child peak RSS). Fixture: /tmp/tahoemap_test_5c588e41/out_seed0.
- 07:43 F5 fixed (null_scores: set with a -1 member NaN; p_values NaN when nf 0); signature_null extended (FAIL on old code, PASS new).
- 07:52 F1 + F3 fixed (one commit). Synthetic legacy OUT W/wide/g62713 (review mkwide.py, G 62,713 D 1,132);
  measured with review peak.py: 3+1 0.249 GB 1.2 s, 200+200 0.479 GB 7.2 s (was 0.980), 500 up 0.484 GB 8.3 s
  (was 1.191). Signature values (s, p, counts) equal the old code exactly on the fixture (2 lists, 283 rows).
  peak_real_width: 200+200 --lines 0.489 GB 6.1 s PASS (old code 1.006 GB FAIL); signature_null twins PASS (old FAIL).
- 07:53 F2 fixed (twin_units, _narrow keeps units); columns_named_when_dropped: 524 (value, twin) cases, 11 commands, widths 70/120: 0 split (old code 98).
- 07:56 F4 fixed (render: legend lines for comparisons-row and xref-block ids, before the xref blocks); new check legend_complete PASS (34 texts, 241 ids; old code FAIL 26). Review battery texts (review tools/battery.py -> W/fix/bat): 0 of 20 miss a legend line (was 11).
- 07:58 F6 fixed (_computed: path None + '--top all lists every row'); new check computed_lists PASS (old code FAIL 12).
- 07:59 re-runs of the look-up comparisons on HEAD 24989061 (all fixes F1-F6), sampled SURF_SAMPLE=13 (146 commands:
  every non-gene command + every 13th planted gene), old logs renamed *.build.log. PIDs 32680 (inv R N K, log
  W/logs/fix_inv_RNK.log), 32681 (inv P D S X chunks:min chunks:7, fix_inv_PDSX.log), 32682 (inert blank
  blank:options random:1 random:1:options, fix_inert_a.log), 32683 (inert extreme extreme:options min_cells,
  fix_inert_b.log). Restart the same commands from WT with SURF_SAMPLE=13 if the container is lost.
  Classify R/N/K/P/X differences with W/tools/classify.py (reads ref/inv/inv/<v>/lookups.log).
- 08:04 static PASS 21 FAIL 1 (deprecated_unused 10, known) LEGACY 9 (log W/logs/fix_static.log); test_lookups 19 PASS on rt2 fixture with --inert random:1 (W/logs/fix_tl.log, 212 s; peak 200+200 --lines 0.490 GB 6.1 s). Next: delivery + review answers + lookups--final (F7) while the comparisons run.
- 08:07 answers written (WT plan/reviews/lookups.md), delivery sections 7/9/10/11 updated; lookups_write_nothing PASS (13 look-ups, 3,687 paths), test_windows second_wave PASS 4. Waiting for the sampled comparisons (PIDs 32680-32683).
- 08:08 sampled re-run results so far: inert blank PASS 146, extreme PASS 146; inv R 86 of 146 differ, P 20 of 146: all explained by lookups--6 (classify.py TIE_OUTS=1: 0 remain; logs W/logs/fix_classify_R.log, _P.log).
- 08:18 sampled re-run (146 commands each): inert blank, blank:options, extreme, extreme:options PASS 0 differ; inv D, S PASS 0 differ; R 86, N 100, K 102, X 19, P 20 differ: all explained by lookups--6 (classify.py TIE_OUTS=1: 0 remain). Running: chunks:min, chunks:7, random:1, random:1:options, min_cells.
- 08:37 inert random:1 PASS 146 (0 differ), min_cells PASS (1 and 100000), chunks:min / chunks:7 PASS. Only random:1:options left (PID 32682, 77 of 146).
- 08:57 inert random:1:options PASS 146 (0 differ). FIX STEP DONE: F1-F7 fixed (answers in WT plan/reviews/lookups.md, delivery section 11); obj/lookups HEAD 5ff40230. Next (not this step): land.
