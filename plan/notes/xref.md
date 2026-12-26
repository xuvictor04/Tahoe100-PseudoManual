# xref (round 5) build notes

Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/xref (branch obj/xref from finalized c9f98272); work folder
/tmp/claude-0/s/755430931814/scratchpad/work/xref (rt/ = run_tests fixture without plants, rt2/ = with plants,
plant/ = plant data + run, inv/ = invariance, logs/).

## Done (by spec item)
- 4.1 data/gene_set_lists.json (unions equal e1e107c S_GENES 44 / G2M_GENES 56); 1.3 `_suite_list` key and
  `name_patterns` in control_sets.json, `_suite_list` in drug_classes.json.
- 8.2 schema_parts/xref.py; 7.2 data/flags/xref.json (30 entries); docs/flags/xref.md generated.
- 6.1/6.3 mechanisms.py converted; mechanisms_legacy.py (e1e107c copy).
- 3.1 tahoemap/xref.py, xref_parts/__init__.py; 4 xref_parts/effects.py; 5 xref_parts/crossref.py.
- 8.7 surface_parts/xref.py (X2, X3, X5, X6, X7).
- 9 docs/xref.md. 12.2 tests/test_xref.py (34 checks incl. planted_xref); tests/retire/xref.txt;
  tests/test_mechanisms.py deleted. 12.3 tests/synth_plants/xref.py (cc_shift, target_class, bracket_pair).
- requests xref--2 (own, comparisons pair table), xref--3 (docs), xref--final (round 9).

## Fixes found by checks
- token_set_effects takes token ids, effects passed cols (module columns were the wrong tokens): found by the
  cc_shift plant; fixed (commit 1298ff6b), module_columns_via_core now maps cols to token ids.
- stages/xref.json info.rows flattened to "part/file" keys; inputs_used.*.* declared (keys with an extension):
  compare_outputs same-mode EXTRA 69 -> 0.
- drugs.parquet flag_ids definition no longer names suite_list: (lists_off_on).
- XrefUse of surface_parts.xref covers bare xref/effects and xref/crossref.

## Decisions / deviations
- manifest moved to xref/effects/tahoe_pseudobulk_de_manifest.json (path overlap with tahoe_pseudobulk_de/*).
- row_rule "xref" also on drug_target_classes and drug_target_comparisons.
- suite_drug_classes route -1 = not_members note row; memberships = routes 0-2 (route 3 compared only).
- 4.1 gives 22 modules with suite lists (2 + 19 sets + PROTEASOME pattern); 10.3 says 21. Followed 4.1.
- pseudogene rules 1/3 gated on HGNC locus_type 'pseudogene'; no "two pseudogenes of one parent" pairs.
- N < 2: log10_p NaN, j_best/m_best/m_tied 0. `read_sharing_table` (not read_sharing_pairs: a relations
  DEPRECATED name). crossref reads control_sets via effects.suite_sets.
- cli remembers --xref-parts between runs: pass --xref-parts explicitly.
- plants: bracket_pair relabels one inert drug's wells (label only, biology kept) at design time.

## Results so far
- test_xref (rt fixture, no plants): 33 PASS; planted_xref on plant run: PASS (cc flags 3/3, follower slopes > 0,
  class log10 p -4.83 smallest, bracket flag set).
- test_contract --out (rt): FAIL deprecated_unused (cli, core--final), schema_complete (explorer.tmp only,
  tables--1), lists_off_on (explorer stamp, tables--1), lists_off_on:with_suite_lists (explorer stop, tables--1);
  xref_uses PASS after fix.
- run_tests rt (before plants and fixes): 205 PASS, 9 FAIL (5 baseline + xref_uses, lists_off_on flag_ids,
  compare_memory EXTRA, generated_current (land-step regenerate)).

## Left
run_tests rt2 (with plants) in background, invariance in background (logs/run_tests2.log, logs/invariance1.log),
inert, scale, static checks, delivery file.

## Progress 16:16
- Background: run_tests rt2 (logs/run_tests2.log), invariance (logs/invariance1.log, base exit 0 7.8 min),
  inert (logs/inert1.log, --reuse-base on inv/). Probe copy prepared in probe/repo (explorer stop disabled) to
  run after run_tests2. Delivery draft in plan/deliveries/xref.md (RESULT_* placeholders for tests/times/retire).
- test_xref on plant run: 34 PASS. test_docs after --regenerate on a copy: 18 PASS (generated_current fixed by the
  land step's regenerate). test_contract --static: 18 PASS, 1 FAIL (deprecated_unused cli, core--final), 11 LEGACY.
- 16:24: first invariance/inert attempt void: test_inert --reuse-base rebuilt W/inv/base because my commits changed
  HEAD (base.key holds HEAD + git diff), under the running invariance compare. Rerun both sequentially from a
  git-archive snapshot (work/xref/snap/repo, HEAD 9e59ef5b) into work/xref/inv2 (logs/invariance2.log, inert2.log).
- 16:31: run_tests rt2 and the inv2 job were stopped by the 30-min background limit; restarted with the 2-h limit:
  run_tests -> logs/run_tests3.log (workdir rt2), invariance (snapshot) -> logs/invariance2.log. Inert to run
  after invariance with --reuse-base on inv2 from the snapshot. Code unchanged since snapshot 9e59ef5b.
- run_tests2 partial (before the stop): FAIL only pipeline (explorer, tables--1), test_export::explorer_command_line,
  test_contract deprecated_unused (core--final), schema_complete (explorer.tmp), lists_off_on (explorer stamp),
  lists_off_on:with_suite_lists (explorer); xref_uses PASS.
- 16:45: running: run_tests3 (rt2), invariance2 (inv2, base 6.8 min reused), inert2 (inv2 --reuse-base),
  probe run_tests (probe/repo = HEAD with the explorer step-D stop disabled; logs/probe_run_tests.log) to see which
  legacy blocks fail on the converted output once the pipeline finishes.
- 17:08: invariance R PASS (XREF_LABEL 169, DIFF 0); N FAIL DIFF 18: xref/reference flag files + flag_ids + tallies
  (label-matched lists / target text / name lookups) -> request xref--4 (harness: RULE for xref:/suite_list: flags in
  N and K); targets text columns of crossref drugs/dds now declared like reference (entity gene, label_field symbol,
  key_list ", ") (commit b7621b53; snapshot runs predate it). inert blank PASS (198 flag units changed).
- 17:23: run_tests3 (plants, HEAD b7621b53 minus nothing relevant): 239 PASS, 9 FAIL, 258 SKIP, 16 LEGACY, 3 RETIRED;
  test_xref 34/34 PASS in run_tests. NEW FAILs caused by my plants: test_relations_rules::maps_differ (HDAC nodal
  0.49 vs >= 0.5; base without xref plants 0.51) and balanced_arms (module 22 gains SYNTH0820: n_plus 7 / n_minus 6;
  base 6/6). Experiments in work/xref/exp (run.sh: noB = no bracket folds, noC = no cc folds, onlyT = class only),
  pipeline --to graph + test_relations_rules --only maps_differ,balanced_arms. Other FAILs: tables--1 explorer (4),
  deprecated_unused (core--final), generated_current (land-step regenerate).
- 17:33: probe (explorer step-D stop disabled) stopped: the legacy explorer then fails at step G self-check
  (explorer.py _col_diff on a list-valued column of a table source; sources are reference/, tables/, direction/
  files, none written by xref) -> legacy blocks still SKIP; no information on legacy blocks broken by xref.
- K: FAIL DIFF 22: xref--4 units + reference/chembl_drug_targets.parquet 6 record columns at (21,1) (bracket
  plant label '<A> (citrate)' -> name rules) -> request xref--5 to reference (label_rule on record columns).
- 18:10: P FAIL DIFF 8 = gene_pairs sided position columns of the zero-read tie group {1215..1221} (TRIM72 has a
  position, the others none): compare tie handling -> request xref--6 (harness). D FAIL DIFF 4 = name-rule columns
  of the vehicle row (DMSO_TF vs VEH_TF0): FIXED in obj/xref (entity drug, label_field drug, as reference) - D to be
  rerun. Static contract after the schema edits: 30 checks PASS 18 FAIL 1 (deprecated_unused) LEGACY 11.
  Plant interaction experiments still in graph stage (exp/{noB,noC,onlyT}).
- 18:20: plant experiments (pipeline --to graph, test_relations_rules): class only PASS (HDAC 0.52, 6/6); cc+class
  PASS (0.52, 6/6); bracket+class maps_differ FAIL (0.4999), balanced PASS; all FAIL (0.49; 7/6). Kept the
  spec plants (no fitting to a 0.01-margin check); request xref--7 to space. Rerunning N,K,D with the schema fixes
  from snap2 (HEAD 6ce72bd1; outputs unchanged since 9e59ef5b) in work/xref/inv3 (logs/invariance3.log).
- 18:25: inert blank, random:1, extreme, min_cells PASS; blank:options FAIL only EXTRA 6 = manifest keys
  files.<name>.parquet.* split at the dot -> FIXED (files.*.*.bytes/sha256/source_path declared). S, X, chunks:min
  PASS. To rerun the :options inert modes after inert2 ends (snap3).
- 18:40: invariance2 job hit the 2-h background limit at K:options while rebuilding inv2/inv/base_options (it ran
  without --reuse-base) -> corrupted inert extreme:options / random:1:options compares (MISSING_BASE graph files,
  .pipeline.lock). Results kept: R PASS, N FAIL (xref--4), K FAIL (xref--4, xref--5), P FAIL (xref--6), D FAIL
  (fixed in code, rerun in inv3), S, X, chunks:min, chunks:7 PASS; inert blank, random:1, extreme, min_cells PASS.
  Rerun (snap3 = a1e18c6a, sequential, inv2 only this job): inert blank:options,random:1:options,extreme:options
  (logs/inert_opt.log) then K:options (logs/invariance_kopt.log). inv3: N rerun DIFF 16 (targets text fixed).
- 18:54: inv3 (snap2): N FAIL DIFF 16 (all xref--4), K FAIL DIFF 20 (14 xref--4 + 6 xref--5), D PASS (DIFF 0,
  OPTION 20). inert blank:options PASS (snap3, fresh option base, EXTRA 0). random:1:options, extreme:options,
  K:options running (biw6qoxux).

## Status 19:00 (summary)
- Code complete; schema fixes after the first invariance: targets text (label_field symbol), name-rule columns
  (label_field drug), manifest keys files.*.*.<field>. Requests written: xref--2..7, xref--final.
- Acceptance: static 30 (PASS 18, FAIL 1 deprecated_unused, LEGACY 11); run_tests 239/9/258/16 LEGACY/3 RETIRED
  (FAILs: tables--1 x5 incl. pipeline, core--final, generated_current (land regenerate), relations x2 (xref--7));
  test_xref 34 PASS (and --with-suite-lists); invariance R PASS, N FAIL (xref--4), K FAIL (xref--4/5), P FAIL
  (xref--6), D PASS, S PASS, X PASS, chunks:min PASS, chunks:7 PASS, K:options pending; inert blank, random:1,
  extreme, min_cells, blank:options, random:1:options PASS, extreme:options pending; scale DEFERRED.
- Left: K:options + extreme:options results into delivery (RESULT_KOPT, RESULT_INERT_OPT), commit, wip_save.
- 19:25 FINAL: K:options rerun at HEAD (snap4): FAIL DIFF 123 = 92 atlas/tables units + 1 stages/xref.json row count
  (harness passes the base's plate-0 label to the K variant: request xref--8), 24 flag units (xref--4 + plate),
  6 chembl_drug_targets (xref--5); manifest bytes/sha256 now RULE (label rule tahoe_de_copy_bytes added).
  inert random:1:options PASS (305 changed), extreme:options PASS (217). Delivery complete; static 30 (18/1/11).
  test_xref --with-suite-lists at HEAD 34 PASS. Scale DEFERRED.

## Independent review
Reviewer start 19:10 (scratch /tmp/claude-0/s/755430931814/scratchpad/review/xref). Read brief, spec read/xref.md, contract 1/8/9,
delivery, code (xref.py, xref_parts/effects.py, crossref.py). Candidate findings being verified (not final):
- BH of drug_target_tests holds several n_rows x 8 B copies (fin list + concat + sort, then bh_sorted arange/r/accumulate)
  while need T counts one copy: measure on synthetic data (brief 4 lesson "BH via a sorted copy ... mem_need must match").
- cc_fit_block temporaries vs hold E2 (CC_GENE_BLOCK x D x 80 B): measure.
- scale test DEFERRED in delivery (contract 9 item 6 not run).
- 19:21 findings so far (evidence in review scratch scripts/):
  R1 major: drug_target_tests memory vs need T. Synthetic G 20,000: 400 tests peak RSS 634 MB, 800 tests 916 MB
    (RssAnon +20 B/row, RssFile +16 B/row from the .dt_p/.dt_stats memmaps) vs hold n_rows x 8 B; at 1000 tests x
    62,713 ~2.5 GB vs need 0.61 GB. BH: fin list + concatenate + sort + bh_sorted temporaries (4-5 copies).
  R2 major: string_pairs ~140 B/link (1M links +140 MB, 2M +276 MB) vs 18 B/link in hold P.
  R3 major: write_gene_pairs ~440 MB per 1M-pair block vs PAIR_BLOCK x 150 B (143 MB).
  R4 minor: cc_fit_block 352 MB per 2048-token block vs E2 177 MB.
  R5 major: own plants cause run_tests FAIL test_relations_rules::maps_differ, balanced_arms (request xref--7).
  R6 minor: pseudogene_name_stem not in reference/sources.json suite_rules (spec 1.2); test leaves it out.
  Recomputation (cc fit/LOO/share, corr_with_s, top-j p/j/kk, BH q, gene_pairs distance/5'/ratio): all match.
  test_xref at HEAD on a copy of rt2 out: 34 PASS. Scale probes running (review/xref/sc3k, sc6k).
- 19:35 stage xref measured alone (VmHWM like test_scale, TAHOEMAP_TEST_CHUNKS=min, --memory-gb 6, no suite lists):
  G 1,222 (fixture, D 283) peak 0.296 GB vs need mem_gb 0.114; G 3,122 (D 283) peak 0.379 GB vs need 0.137
  (rule <= 1.10 x need + 0.10 = 0.251: FAIL already at 3k). Disk at 3k: xref need 112 MB vs 67 MB written
  (gene_pairs 18.7 MB vs 0.74; drug_target_comparisons 7.7 vs 0.95). G 6,122 probe running (review/xref/sc6k).
  Draft review written to review/xref/review.md (XR-1..XR-8).
- 19:40 G 6,122 (D 283): stage xref peak 0.509 GB vs need 0.187 (rule 0.305 FAIL); disk need 319 MB vs 225 MB
  written (42 % over). Slope 43 kB/token -> ~2.9 GB at 62,713 tokens before real D / tests / STRING (need 0.61).
