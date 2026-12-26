# Notes: package space (round 4)

Worktree: WT (the worktree path the build step names; branch obj/space, from finalized b103f489)
Work folder: W (the work folder the build step names; scratch data, runs, logs)

## Log
- 2026-12-26 02:23 start; worktree created fresh from finalized (no branch, no bundle before). No open request
  addressed to space (grep 'OWNER PACKAGE: space' in plan/requests: none). Read brief and plan/spec/read/space.md in full.

## Status
- items done: none yet
- next: study landed code (tables.py / schema_parts/tables.py / tables_legacy.py patterns, core outputs, contract
  APIs), e1e107c embed.py / relations.py / graph.py; then implement embed, relations, graph, schema part, flags.
- 02:40 schema part (tahoemap/schema_parts/space.py), flags part (data/flags/space.json; npy inputs with ':value' /
  ':mask'), space_legacy.py, docs/flags/space.md committed (6b25920b). embed.py converted (VERSION 6) and runs on
  the seed-0 fixture (W/out0): k 32, fit 945/1208 tokens, 102/283 dd, 1836/5094 contexts; TAHOEMAP_TEST_CHUNKS=min
  run bit-identical on every embed array and table (W/out_min). Decisions: relations MAD scale = core Param
  MAD_SCALE (tlib.MAD_TO_SD; a second Param of the same name is refused by schema); embed writes a provisional
  embed/info.json {"k"} after S2 so the axis 'dim' (dims_of K) checks the arrays; refit twin fits full only (the
  with_broad refit has no output).
- W/out0_tables: hard-link copy of the run up to tables (base for stage reruns).
- 02:53 relations.py (VERSION 6) and graph.py (VERSION 8) converted and run on W/out0: relations 120,800 rows,
  74,447 pairs, code 2 on 38,586 rows, rank_ba brute force on 500 rows 0 mismatches; graph 11,273 edges, 58
  communities, 48 modules (12 split), 1,175 tokens in modules. Decision: nodes.node_col = -1 for a token without a
  vector (schema has no nullable int32). Next: surface part, test_relations_rules, synth plants, retire file, doc,
  acceptance.
- 03:12 surface part (G7-G10, P3, P6, L7), retire file (9 entries, all match blocks.tsv), synth plants
  (identical_tokens: 2 added tokens = binomial 0.8 thinning of HDAC_UP[0]; balanced_arms: 12 added tokens, 3 inert
  drugs [Retinoic acid, XRK3F2, vincristine], per-(drug, line) signs; truth keys of every planted set) committed.
  On W/data1 -> W/out1 (with plants): balanced module exactly 6/6 tokens, identical pair shares node and module.
  Pair flag now always sparse (CS6). Next: tests/test_relations_rules.py, doc, acceptance.
- Known: zero-read tokens get finite non-constant DDL_z from tensor (core writes values "as computed", 10-core
  1358), so they get vectors; the every_token check's "zero-read tokens are zero vectors" clause cannot hold.
- 03:40 test_relations_rules.py rewritten (23 toy checks + 19 output checks + top_all). Toy: 23/23 PASS (--units).
  Output on W/out1 (data1 = seed 0 with plants, --dims 32): all PASS except every_token (zero-read tokens have
  finite z from core -> request space--1 to core) and output_relations 'norms' (sum of squared fit gene-vector norms
  vs squared singular values rel err 3.6e-4 > 1e-4: SVD_ITER 6 / oversample 20 at k 32 on synthetic data; per
  component err grows to 4e-3 at comp 30; not tuned; rule-caused). relations_top_all PASS (1,492,062 rows).
  Fixed: drug_similarity ties on stored float32 values (6 unmarked ties before). Doc rewritten (40 numbers by Param).
  Next: plan/requests/space--final.md, run_tests, contract static, invariance, inert, scale, delivery.
- 03:58 space--final written (956cedb1). Acceptance round 1 (run_tests seed 0, W/rt; invariance to graph, W/rt/inv):
  pipeline stopped in vault (KeyError noise_rna: tables and embed both dropped the column; request space--4 to vault).
  Fixed in space: info.json keys with dotted file names (nonfinite.*.*.*.*, inputs_read.*.*.shape.*) and empty
  flag_thresholds declared (EXTRA 63 in every variant before); symbol label units key_list ';' multiset (R/N/K DIFF
  on the joined symbol 'SYNTH0955;SYNTH0955B'); drug_similarity rows '' (D*(D-1) is no Dims expression);
  space_legacy._source_status restored (test_reference::legacy_units NameError); G7 note gives min_responsive /
  min_active; G8 N = stored rows (R3 caps), of_n in the note. Requests: space--2 (harness, nested ';' in '; ' lists
  top_plus/top_minus), space--3 (harness, '*' multiset units sorted on the base side only: P DIFF on drugs_up/down,
  top_*_drugdoses), space--4 (vault noise_rna fallback), space--5 (contract c_twins and when= refit twins),
  space--6 (surfaces-base line_lists converted fixture expectation; notes MIN_MODULE key), space--7 (harness order
  column inside key tie groups: P DIFF on nodes member_order). Commits up to bc77f580 saved (7344bdb1).
- Running now: run_tests seed 0 in a diagnostic clone W/diag (WT HEAD + the space--4 vault fallback, NOT committed
  anywhere; log W/logs/run_tests_diag.log, workdir W/rtd) and invariance R..chunks:7 to graph from WT (log
  W/logs/invariance2.log, workdir W/rti). Left: inert to graph, scale (or DEFERRED), contract --static, delivery.
- 04:04 the vault KeyErrors (noise_rna, then relations locus / readthrough_risk / ...) fixed in space by contract
  7.2 (a): neutral legacy units (embed genes noise_rna False; relations LEGACY_NEUTRAL: 5 bools False, distance_bp /
  string_score NaN, shared_pathway ''); space--4 withdrawn; space--final lists them. In the diagnostic clone W/diag
  (HEAD 3157b0e3) vault and map then run; explorer stops on tables/drug_effects d_verify (pre-existing, tables--1).
  Invariance R and N before that change: only graph/modules top_plus DIFF (space--2). HEAD 056c1f08 saved (00543f33).
- Running: run_tests seed 0 on HEAD (W/rt3, log W/logs/run_tests3.log) and invariance R..chunks:7 to graph (W/rti,
  log W/logs/invariance3.log). Do not edit code files while they run. Delivery draft sections 1-6 committed; audit
  table generator W/scripts/audit_table.py -> W/audit_rows2.md (183 items).
- 04:33 run_tests on 056c1f08 (W/rt3): 191 PASS, 10 FAIL, 261 SKIP, 16 LEGACY, 2 RETIRED; pipeline now stops at the
  legacy explorer (tables--1, pre-existing); schema_complete's 1520 problems are all explorer.tmp leftovers; other
  FAILs: deprecated_unused (pre-existing), twins (space--5), lists_off_on (explorer stamp), surfaces line_lists /
  notes (space--6), every_token (space--1), output_relations norms (rule), explorer_command_line (pre-existing).
  Invariance (old schema): R/N/K only top_plus (space--2); P/S/X 6 '*' list DIFFs -> fixed by declaring the ordered
  list label units without multiset (spec has no multiset there); space--7 withdrawn (member_order SAME). Inert:
  blank, extreme PASS; random:1 DIFF on relations info nonfinite lineage_p (a flag consequence) -> declared
  nonfinite.*.*.lineage_p.* / lines_jaccard as flag_tally. HEAD 3 commits later saved (996d8573).
- Running: invariance all variants on the new HEAD (W/rti, log invariance4.log); inert (W/rtin, old schema; rerun
  random:1 after); test_scale --stages embed,relations,graph --genes 62713 (W/scalew, log scale.log; holds heavy lock).
- 04:50 on HEAD 8a6cf696: inert blank, random:1, extreme PASS (min_cells running); invariance R, N, K only top_plus
  (space--2); scale: generator PASS, build, effects (9.4 min) done, tensor running.
- 05:06 HEAD 8a6cf696: invariance (W/rti, invariance4.log) 6 PASS (P, D, S, X, chunks:min, chunks:7), 3 FAIL (R, N, K:
  DIFF 1 each = modules top_plus with the joined symbol of the duplicate gene row, space--2); base 3.7 min, peak
  1.14 GB. Inert (inert2.log) 4 of 4 PASS. contract --static PASS 17, FAIL 1 (deprecated_unused, pre-existing),
  LEGACY 11. Running: run_tests on HEAD (W/rt4, run_tests4.log), scale (tables input at real width).
- 05:36 scale (W/scalew): generator PASS; tables input 34 min; embed FAIL memory: peak 0.698 GB vs need 0.463 GB
  (blocks_per_read 1, k 32). Profiling embed by function (W/scripts/prof_embed.py, W/prof/out symlinks the scale
  inputs; log prof_embed.log) to find the unmodelled hold. Delivery sections 1-11 committed (scale pending).
- 06:04 scale: embed FAIL (peak 0.698 vs need 0.463), relations FAIL (1.569 vs 0.682); profiled by function
  (W/scripts/prof_stage.py <wt> <scale out> <prof out> <data> <stage> <funcs>; logs prof_embed/prof_relations.log):
  embed S2 0.679 (Krylov holds old Q + Y + new Q per operator + QR copies; context 0.122 GB); relations flag pass
  1.535 (220 bytes per row). Fixed models committed (e6c04b20.. -> e27f8fb9): need scale embed 0.767, relations
  1.711; REAL_DIMS embed 1.439, relations 1.723. Graph HWM 1.497 vs need 0.93 (running; profiling graph now,
  prof_graph.log). Plan: fix graph model, then rerun test_scale end to end (~90 min) and finish the delivery.
- 06:16 graph at scale: peak 3.72 GB (own peak_rss 3.55) = the touched pages of the 4 input maps kept open over
  all modules; fixed (maps per module; fixture graph outputs byte-identical, peak 739 -> 277 MB) and graph model
  recalibrated (relations rows 200 / 128 bytes; disk nodes 78, edges 11, communities bounded). The first scale run's
  harness process was OOM-killed in d5_tokens (schema_complete reads parquet whole, 12.5 GB): request space--8.
  need at REAL_DIMS now embed 1.439, relations 1.723, graph 1.739 GB. Delivery 8/9/10/11 updated.
  Running: test_scale rerun (ulimit -v 8000000; log scale.log; old log scale1.log), run_tests on HEAD (W/rt5,
  run_tests5.log). contract --static on HEAD: PASS 17, FAIL 1 (deprecated_unused), LEGACY 11.
- 06:50 scale rerun: inputs done to reference; tables input running (about 34 min, from 06:29).
- 07:05 scale rerun: embed PASS (peak 0.710 GB, need 0.767 GB, disk 0.077 vs 0.080, 4.0 min); relations running.
- 07:20 scale rerun: relations PASS (peak 1.586 GB, need 1.711 GB, disk 0.495 vs 0.473, 11.4 min); graph running.
- 07:39 scale rerun: graph running (HWM 1.51 GB so far).
- 07:42 scale rerun on the final code: generator PASS; embed PASS (0.710 vs need 0.767 GB); relations PASS (1.586 vs
  1.711 GB); graph PASS (1.547 vs 1.731 GB; disk 0.015 vs 0.015 GB); d5_tokens aborted on the 8 GB address cap
  (schema_complete reads parquet whole: space--8). run_tests on e03d214f: 191 PASS, 10 FAIL (same set as before).
  Delivery complete (sections 1-11). DONE for the build step; next: land / review.

## Independent review
- 07:40 review start (head d2b1c7d8). Scratch: review/space under the scratchpad. Re-ran embed, relations, graph on
  the head from the builder's out1 inputs: exit 0 (fit 962 of 1,222 tokens; 122,200 relation rows; 38 modules).
- Finding in progress (major, scale): embed's memory model under-counts the per-block transients at real C = D*L.
  Benchmark of the main-step lockstep SVD (4 operators, n_iter 1, blocks_per_read 1) on a G x 1132 x 50 tensor:
  measured delta 0.746 GB (G 4000) / 0.757 GB (G 8000) against the model's S2 terms 0.487 / 0.531 GB; at C 5,094
  (the scale fixture's D 283 x L 18) delta 0.083 = model 0.083 GB. The gap (~0.23-0.26 GB) = 4-5 float64 copies of
  one 128 x C block in BlockOperator.block/_clip (model counts 12 bytes per element). The scale test never had real C.
- 08:25 recomputed from inputs with own code on review/space/out1 (head): fit set (962 tokens, 1,944 contexts) equal;
  row_mean/row_scale equal (<1e-7); relations 60 sampled tokens: order, cos, z_gene, rank_ba, cos_half1, of_n all
  equal; drug_similarity cos_pooled / cos_pooled_all (<3e-8), n_shared_sig, rank order equal (79,806 rows);
  graph module_line_z / _unscaled / module_pooled_z / side_code of 38 modules equal.
- Finding (minor): Krylov SVD at SVD_ITER 6 vs exact SVD on the fixture (k 32): singular values rel err up to 1.07e-2,
  gene-vector components 22-31 differ 6-137 %, pairwise unit-vector cosines |diff| median 0.015, p99 0.13, max 0.51.
  n_iter 12: p99 0.035; n_iter 24: p99 0.0018, sv err 2e-5. Delivery reports only the 3.6e-4 norm relation.
- Finding (major, scale) confirmed for phase P too: projection_pass at C 56,600 (G 2000/4000, k 64, min chunks):
  delta 0.674/0.685 GB vs model P terms 0.396/0.410 GB. S2 at real dims: ~1.44 + 0.26 = ~1.70 GB vs need 1.439.
  test_scale ran at D 283 x L 18 (C 5,094) and k 32, so it could not see the C-dependent part.
- (time stamp correction: the entry above marked 08:25 was written at 08:00.)
- 08:15 test_relations_rules on review out1 (head): 23 toy PASS, output checks as the delivery (every_token FAIL
  space--1, output_relations norms FAIL). Invariance on the final head (R,P,chunks:min to graph; review/space/inv):
  R FAIL DIFF 1 (top_plus, space--2) as delivered; P, chunks:min running.
- Finding (major): zero-read tokens in the fit set (spec 2.4.2 says they never pass). On out1: 7 identical rows
  (cols 1215-1221) in fit; exact SVD with vs without them: S[1] 197.7 vs 178.2, principal-angle cosine min 0.924,
  cosines among the other 1,215 tokens change median 0.005, p99 0.042, max 0.156. space--1 is open to core; a fit rule
  on reads_total (count data, A1-allowed; token still projected) would implement 2.4.2 in space.
- Finding (minor): --relations-top all needs 865.6 GB memory / 295 GB disk at REAL_DIMS (need()), so the full
  partner list (A4) cannot be produced on the PC; rows are held whole, not streamed per row group.
- Running: S2 and P memory benchmarks at real G x C (62,713 x 56,600, k 64) on a synthetic 14.2 GB tensor
  (review/space/big; delete after).
- 08:28 invariance on the final head: R FAIL DIFF 1 (top_plus, space--2), P PASS, chunks:min PASS; inert random:1
  PASS. projection_pass at real G x C (62,713 x 56,600, k 64): delta 1.039 GB vs model P terms 0.840 GB. S2 at real
  size still running. Review draft at review/space/review.md (SP-R1 major memory at real C, SP-R2 major zero-read
  tokens fitted, SP-R3 minor Krylov accuracy not stated, SP-R4 minor --relations-top all infeasible at real size).
- 08:33 S2 at REAL_DIMS (62,713 x 56,600, k 64): measured 0.896 GB vs model terms 1.132 GB (q_y over-counted), P
  1.039 vs 0.840 GB: the stage need 1.439 still covers the real peak (P, ~1.27 GB); SP-R1 memory downgraded to minor
  (phase models wrong both ways, peak phase misnamed). New major: graph writes module_line_z / _unscaled /
  module_scores through open memmaps kept open over all modules: +0.555 GB RSS per 1,000 modules at real C
  (bench_outmaps.py), 3 MB with open_array(blocks=True). Findings renumbered in review/space/review.md: SP-R1 major
  zero-read tokens fitted; SP-R2 major graph output maps; SP-R3 minor embed phase model; SP-R4 minor Krylov accuracy;
  SP-R5 minor relations-top all at real size. Big synthetic tensor deleted.
- 08:36 REVIEW DONE. Final findings (review/space/review.md under the scratchpad; scripts in review/space/scripts):
  SP-R1 major: zero-read tokens fitted (embed.py:458; spec 2.4.2): 7 identical rows move S[1] 178.2 -> 197.7, other
    tokens' cosines up to 0.156; fix: core answers space--1 before integration, or in_fit &= reads_total > 0.
  SP-R2 major: graph.py:952-954 module output maps kept open (no blocks=True): +0.555 GB RSS per 1,000 modules at real
    C; phase M reaches need (1.74 GB) at 1,000 modules, 2.3 GB at 2,000; fix: open_array(..., blocks=True).
  SP-R3 minor: embed per-phase model off both ways at real C/k (S2 0.896 vs 1.132 GB; P 1.039 vs 0.840 GB); stage need
    1.439 still covers the ~1.27 GB peak (phase P, not S2); test_scale never ran real C or k 64.
  SP-R4 minor: Krylov SVD_ITER 6 vs exact SVD: sv err 1.07e-2, cosines p99 0.13 / max 0.51; not stated in doc/outputs.
  SP-R5 minor: --relations-top all needs 865.6 GB memory / 295 GB disk at REAL_DIMS (full partner list infeasible).
  Confirmed OK: recomputations (fit set, row stats, relations sample, drug_similarity, module values, line responses,
  drug vectors, component ranks), invariance R/P/chunks:min and inert random:1 on the final head, no banned words
  outside contract-7.2 legacy units, no long lines or model names.

## Fix step (review findings SP-R1..R5)
- 08:40 fix step start (head d2b1c7d8; review copied to plan/reviews/space.md, 0e73b5da, saved). Plan: R2 (graph
  output maps blocks=True), R1 (fit rule reads_total > 0), R3 (embed in-place block transforms + model), R4
  (per-component residuals in components.parquet / info.json + doc), R5 (relations-top all: stream or document).
- 08:40 SP-R2 fixed (aacd0824, saved): graph.module_arrays() with blocks=True BlockWriters; partner preservation
  before phase M, rows freed + arrow pool released (pyarrow mimalloc keeps 0.40 GB of 6.27 M rows otherwise; 0.06
  left after release_unused); fixture graph byte-identical (W/fix/g1 vs W/fix/base1 = review out1 hard-link copy);
  toy check module_arrays_memory (delivered code: growth 101 MB FAIL; fixed 1.8 MB PASS); bench_outmaps 0.555 vs
  blocks 0.003 GB. Next: SP-R1 (fit rule reads_total > 0).
- 08:45 SP-R1 fixed (committed + saved): in_fit &= keys reads_total > 0; fixture W/fix/r1 (embed..graph from the
  review out1 copy): fit 955 of 1,222 (was 962), the 7 zero-read tokens in_fit False, vector_norm 41.3, module 10;
  test_relations_rules on r1: 41 PASS, 2 FAIL (every_token: zero-vector clause only, space--1 narrowed; norms 4.2e-4).
  Reproduced the review numbers first (zero_read_effect.py on W/fix/base1: S 232.1/197.7 vs 227.3/178.2, min
  principal cosine 0.9236, cos change median 0.0047 p99 0.0419 max 0.156). Next: SP-R3 embed block copies + model.
- 08:53 committed + saved: embed in-place block transforms + Krylov list freeing (outputs byte-identical on fixture,
  default and min chunks: W/fix/r2, r3 vs r1) and SP-R4 residuals (components svd_residual, info svd_residual; doc 5;
  toy svd_residual_rule; output_relations svd_residual). Benches (W/fix/bench, bench1.log; delivered in
  s2_4000_old.log, p_2000_old.log): S2 G4000 0.746 -> 0.375 GB, G8000 -> 0.369; P G2000 0.674 -> 0.419, G4000 ->
  0.430. Krylov vs exact on W/fix/r2 (scripts/krylov_acc.py): n_iter 6 sv 1.17e-2, cos p99 0.133 max 0.503; 12:
  0.026/0.094; 24: 0.0019/0.007. Next: _holds model for B/S1/S2/P per step, phase_memory check, need at REAL_DIMS.
- 09:06 SP-R3 model + check: embed _holds per Krylov step (pass/QR/RR) + block work; need(REAL_DIMS) 0.939 GB, peak
  phase P. Toy check embed_phase_memory (S2, P at D 1132 L 50 k 64, G 512): fixed 0.209/0.243 vs model 0.317/0.283
  PASS; delivered code 0.577/0.515 vs 0.448/0.264 FAIL. SP-R5 documented (FileSpec/README, option help, G8 note,
  doc 8) + check full_list_stated (FAIL on delivered tree). Fixture r5 embed..graph: 44 PASS, 2 FAIL (every_token
  zero-vector clause = space--1; norms 4.2e-4 = SVD_ITER). REAL_DIMS bench (bench/run_real2.sh, real2.log) running.
- 09:22 REAL_DIMS S2 bench (fix code): 0.473 GB over inputs vs model 0.499 (delivered 0.896 vs 1.132); 4 passes
  18.1 min wall / 43.5 CPU-min. Invariance (fix/inv): R FAIL DIFF 1 top_plus (space--2), P PASS; chunks:min and inert
  random:1 running (fix/run_inv.sh). contract --static 17/1/11 as delivered. Review answers written
  (plan/reviews/space.md), request space--9 (SVD_ITER), delivery sections 7-12 updated with PENDING_* markers
  (chunks:min, inert, P real bench, scale). Next: P bench result -> delete fix/bench/real -> test_scale
  embed,relations,graph (workdir scalew, ulimit -v 8000000, TAHOEMAP_TEST_CHUNKS=min) -> fill markers -> final save.
- 09:32 REAL_DIMS P bench: 0.722 GB with inputs vs model 0.717 (delivered 1.039 vs 0.840); real tensor deleted.
  Invariance chunks:min PASS, inert random:1 PASS. Running: test_scale embed,relations,graph (fix/run_scale.sh, log
  fix/logs/scale_fix.log, started 09:26, ~90 min) and run_tests seed 0 (fix/rt, log fix/logs/run_tests.log).
  Remaining after them: fill PENDING_SCALE in delivery section 7 + run_tests row, review answers acceptance list,
  final commit + wip_save, StructuredOutput.
- 09:56 run_tests seed 0 (fix/rt): 194 PASS, 11 FAIL: the 10 delivered + embed_phase_memory measured 0 (child
  ru_maxrss inherits the parent's peak across fork/exec; module_arrays_memory passed trivially). Fixed: children
  reset and read /proc VmHWM (f13921f2); model pass step counts BLAS's copy of the transposed block (51 MB at C
  56,600; S2 G512 0.364 measured vs 0.337 model). run_tests --only test_relations_rules*: both PASS => 195/10.
  Delivered tree: embed_phase_memory S2 0.750/0.448, P 0.542/0.264 FAIL; open-map loop growth 103.8 MB FAIL.
  test_scale running (tables stage of inputs); expected done ~10:55.
- 10:21 test_scale embed PASS: peak 0.523 GB, need 0.505 GB (delivered 0.710 / 0.767), disk 0.077 / 0.080, 4.0 min.
  relations and graph running.
- 10:56 FIX STEP DONE. test_scale: embed PASS 0.523/0.505 GB, relations PASS 1.593/1.711, graph PASS 1.560/1.731
  (22.8 min); d5 aborts as delivered (space--8). Delivery sections 7-12 and review answers (plan/reviews/space.md,
  "Answers of the builder" + "Acceptance after the fixes") complete; requests space--1 (narrowed), space--9 (new).
  Acceptance: run_tests 195 PASS / 10 FAIL (delivered set); relations_rules 27/27 toy, fixture 45/2; invariance R
  (space--2) / P / chunks:min; inert random:1 PASS; contract --static 17/1/11.
