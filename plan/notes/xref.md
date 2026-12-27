# xref (round 5) build notes

S = the session's scratch folder (under the system temporary folder; review XR-9: the path text is not written
here). Worktree S/wt/xref (branch obj/xref from finalized c9f98272); work folder
S/work/xref (rt/ = run_tests fixture without plants, rt2/ = with plants,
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
Reviewer start 19:10 (scratch S/review/xref). Read brief, spec read/xref.md, contract 1/8/9,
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

### Independent review (final, 19:45)
#### Findings

#### XR-1 - major - drug-target test memory far above `need` (BH copies and mapped temporaries)
- File: `tahoemap/xref_parts/crossref.py` lines 775-781 (BH), 685-691 (`bh_sorted`), 735-736 / 786-790 (memmaps P,
  S read whole through one map), 1312 (hold `T drug-target tests`).
- Rule: contract 3.1.5 (`mem_holds` lists every array held at once, "sorted BH copies included"), contract 9 item 6,
  brief section 4 ("BH via a sorted copy in blocks (~8 B/test); mem_need must match (the first version needed 5-7.5
  GB while reporting 1.6 GB)").
- Problem: the BH step keeps the list `fin` of finite p blocks, their `np.concatenate`, and the `np.sort` copy at
  once (3 x 8 B per row), then `bh_sorted` allocates `np.arange(1, n+1)`, `p_sorted * n`, `r`, the reversed
  `minimum.accumulate` and the final `minimum` (up to 4-5 x 8 B per row). The two temporaries `.dt_p.tmp` and
  `.dt_stats.tmp` stay mapped for the whole stage, so every page written or read is resident (VmHWM, which
  `test_scale` measures, counts them). `need` counts `n_rows x 8 B` once.
- Check: `scripts/dt_mem.py` calls `crossref.drug_target_tests` on synthetic DD_z / DD_call (D 1,132, 379 compounds,
  G 20,000): 400 tests (8.0 M rows) peak RSS 634 MB (RssAnon 432 MB, RssFile 306 MB); 800 tests (16.0 M rows) peak
  916 MB (RssAnon 586, RssFile 428). Slope 35 B per row (anonymous 20 B, mapped temporaries 16 B) against 8 B in the
  hold. Extrapolated to REAL_DIMS with the plan's 1,000 tests (62.7 M rows): about 2.5 GB, against `mem_gb` 0.61 GB
  (rule: peak <= 1.10 x 0.61 + 0.10 = 0.77 GB): the scale rule fails by about 3x.
- Fix: (1) count the finite p in a first pass over P blocks, allocate one float64 array of that length, fill it block
  by block, sort it in place (`a.sort()`), and compute q in place (`a *= n / rank` in blocks with a block `arange`,
  then `np.minimum.accumulate(a[::-1], out=a[::-1])`, `np.minimum(a, 1.0, out=a)`): one copy of 8 B per finite p;
  (2) read and write P and S per block through a map opened and closed per block (or `np.fromfile` / file seeks), so
  the mapped pages do not accumulate in the process; (3) set the T hold to what remains (the sorted copy, the block
  arrays, the per-block frame of DT_WRITE_ROWS rows) and show it with `scripts/dt_mem.py`-style probes at two sizes
  in `test_xref::need_formula` or a new check.

#### XR-2 - major - STRING token-pair map about 8x its hold
- File: `tahoemap/xref_parts/crossref.py` lines 273-297 (`string_pairs`), 1310 (hold `P gene pairs`: `n_links x 18 B`).
- Rule: contract 3.1.5, contract 9 item 6.
- Problem: `string_pairs` builds two Python lists of per-link arrays, `_product_pairs` (6 int64 arrays per pair), then
  `np.unique(np.stack([k, row]), axis=1)` (a structured sort of 16 B per pair with its copies).
- Check: `scripts/string_mem.py` (19,600 proteins, 1 token each, every 20th 2 tokens): 1.0 M links +140 MB RssAnon,
  2.0 M links +276 MB: 138 B per link against 18 B in the hold. At the spec's 6.7 M links (0.12 GB in the hold) the
  step needs about 0.93 GB, more than the whole P hold (0.42 GB) and the stage's `mem_gb` (0.61 GB).
- Fix: process the links in blocks (e.g. 1 M), keep per block only (key, score) after the product, reduce per block
  to (key, max score, count) with `np.unique(k, return_index/return_counts)` on the int64 key (dropping repeated
  (link, pair) by sorting `k * n_links_block + row` within a block, which fits int64 for G < 2^31 and blocks < 2^16
  links... or with a per-block `lexsort`), merge the block results by key; count the hold as block x measured bytes
  plus the result arrays.

#### XR-3 - major - gene-pair blocks and the pair flags exceed their holds
- File: `tahoemap/xref_parts/crossref.py` lines 351-419 (`write_gene_pairs`), 321-341 (`_shared_sets`: one numpy
  array object per pair), 876-918 (`flag_pairs` reads all of `gene_pairs.parquet` at once), 1310.
- Rule: contract 3.1.5, contract 9 item 6.
- Problem: a PAIR_BLOCK of 1 M pairs builds a 27-column frame plus 1 M per-pair numpy arrays for `shared_set_ids`
  (about 100 B of object overhead each) and the arrow conversion of `PartWriter`; `flag_pairs` then holds 12 columns
  of every pair (up to 6.27 M) plus the int64 `lo`, `hi` and per-flag masks and records, which no hold counts.
- Check: `scripts/gp_mem.py` (G 62,713; 2,600 synthetic gene sets; no STRING): 0.5 M pairs +232 MB RssAnon, 1.0 M
  pairs +438 MB, against `PAIR_BLOCK x 150 B` = 143 MB in the hold (about 3x).
- Fix: build `shared_set_ids` as a pyarrow `ListArray` from `P.indptr` / `P.indices` (offsets and values, no per-pair
  objects) and write the block as an arrow table; read `gene_pairs.parquet` in `flag_pairs` by row group (the needed
  columns) and evaluate the five rules per row group (the sparse `flags.write` takes the concatenated evaluated keys
  and the masks only); count both phases in the P hold.

#### XR-4 - minor - cell-cycle fit block about 2x hold E2
- File: `tahoemap/xref_parts/effects.py` lines 225-277 (`cc_fit_block`), 652 (E2 = `CC_GENE_BLOCK x D x 80 B` +
  correlation block); 453-474 (the inputs `DD_lfc`, `DD_lfc_W0`, `W2` stay mapped over the whole loop).
- Rule: contract 3.1.5, contract 9 item 6.
- Problem: `cc_fit_block` holds about 17 D x B float64 arrays at once (y, y0, ok, W, R, pred, pred_full, h, r, den,
  use, valid, coef, p_loo, share and the D x B x 3 arrays V and bl). The three input maps are read across the whole G
  loop and stay mapped, so their pages (DD_lfc and DD_lfc_W0 0.28 GB each, W2 0.34 GB at REAL_DIMS) count in VmHWM.
- Check: `scripts/cc_mem.py` (D 1,132): B 1,024 +175 MB RssAnon, B 2,048 +352 MB, against 177 MB for the fit part of
  E2 at B 2,048.
- Fix: drop the D x B x 3 arrays (compute `h` and the leave-one-out prediction from the 3 x 3 inverse entries with
  einsum per component), reuse buffers, or set E2 to the measured 172 B x D x B; open the input maps per block (or read
  the block with `np.load(mmap_mode="r")` inside the loop and close it) so the mapped pages are released.

#### XR-5 - major - scale acceptance not run; `need` and docs state 0.53 / 0.61 GB
- File: `plan/deliveries/xref.md` section 6 ("Scale ... DEFERRED, not run"), `docs/xref.md` last paragraph,
  `tahoemap/xref_parts/*.py` `need_part`.
- Rule: contract 9 item 6 (every package: `test_scale --stages <owned stages>` at `--genes 62713`, peak <= 1.10 x
  mem_need + 0.10 GB, need <= 3 x peak + 0.5 GB, disk within 10 % + 1 MB); spec 10.3 xref item 7.
- Problem: the only measured memory number of the delivery is the fixture's (0.65 GB peak at 1,222 tokens); XR-1 to
  XR-4 show the stage at real width needs several times the stated 0.53 GB (holds) / 0.61 GB (`mem_gb`), and the
  docs print those numbers to the user. Disk: the fixture's files are far below `disk_bytes` per row (gene_pairs 5.0 B
  per row vs 60; drug_pairs 2.1 vs 30; drug_target_comparisons 1.7 vs 12), so the 10 % rule is unverified as well.
- Check: stage `xref` alone (`scripts/measure_xref.py`: `python -m tahoemap xref` measured with
  `_helpers.run_streamed`, the VmHWM of `test_scale`; `TAHOEMAP_TEST_CHUNKS=min`, `--memory-gb 6`, no options) on
  pipeline outputs of synthetic data at three widths (`scripts/scale_run.py`, extra tokens added to the fixture
  generator), `need` from `xref.need(common.dims_of(out), args)`:

  | tokens G | D | peak (GB) | need mem_gb (GB) | rule 1.10 x need + 0.10 | disk need (MB) | written (MB) |
  |---|---|---|---|---|---|---|
  | 1,222 | 283 | 0.296 | 0.114 | 0.226 FAIL | - | - |
  | 3,122 | 283 | 0.379 | 0.137 | 0.251 FAIL | 112 | 67 |
  | 6,122 | 283 | 0.509 | 0.187 | 0.305 FAIL | 319 | 225 |

  Slope 43 kB per token at D 283 with 206 drug-target tests and no STRING links (offline): linear extrapolation to
  62,713 tokens gives about 2.9 GB before the real D (1,132), the 1,000 tests and the 6.7 M STRING links are added
  (XR-1 to XR-3), against `mem_gb` 0.61 GB at REAL_DIMS. The scale rule fails at every measured width. Disk: 42 %
  above the written bytes at 6,122 tokens (rule: 10 % + 1 MB), from `gene_pairs.parquet` (need 36.7 MB, written
  1.7 MB), `drug_target_comparisons.parquet` (15.1 vs 3.6 MB) and sparse flag records counted at their dense size.
- Fix: fix XR-1 to XR-4, then run the contract's scale command (or, if the machine's free disk is below the 35 GB
  precheck, the stage alone at two widths with `scripts/scale_run.py`-style probes and extrapolate) and print the
  measured peaks and bytes in the delivery and in `docs/xref.md`.

#### XR-6 - major - the package's plants make two land-required checks of space FAIL
- File: `tests/synth_plants/xref.py` (`bracket_pair`: 130 + 130 tokens x 8 at two 5 uM drug-doses); request
  `plan/requests/xref--7.md`.
- Rule: contract 9 item 2 (`run_tests.py --seed 0`: no FAIL; "every block the package broke is retired with a
  replacement in its own tests"), contract 8.5 step 2 (a failing land check stops the land).
- Problem: with the xref plants on the shared fixture `test_relations_rules::maps_differ` (HDAC nodal mixing 0.49 <
  0.5) and `::balanced_arms` (7 / 6) FAIL; finalized has them PASS. The delivery lists them as caused by space's
  margins and leaves them open; the land step and every later land / amendment would carry the two FAILs.
- Check: the build's own measurements in `xref--7` (bracket_pair + target_class alone already gives 0.4999; all three
  plants 0.49 and 7 / 6); run_tests of the delivery: 9 FAIL, 2 of them these.
- Fix: change the xref plant, not space's bounds: put the bracket pair's planted tokens on tokens already in the embed
  fit set of the base fixture (so the fit set does not grow from 955 to 1,060 tokens) or reduce it to the minimum the
  flag needs (e.g. 101 + 101 tokens on one plate pair), and rerun `test_relations_rules --only
  maps_differ,balanced_arms` on the plant fixture; land only when both PASS (or when space has answered `xref--7`).

#### XR-7 - minor - default-on rule `pseudogene_name_stem` not listed with its regular expressions
- File: `tests/test_xref.py` lines 767-786 (`suite_rules_listed` leaves the rule out of `want` and only reports
  "pseudogene_name_stem listed: False"); `tahoemap/xref_parts/crossref.py` lines 40-42 (`_PSEUDO_STEM`,
  `_PSEUDO_NAME`).
- Rule: spec 1.2 ("`pseudogene_name_stem` (rules 1 and 3) reads the HGNC symbol and the HGNC name text. Each of them
  is listed in `reference/sources.json["suite_rules"]` ... `value` (the regular expression text ...)").
- Problem: a name rule written for this suite that stays on by default is not listed with its regular expressions
  in `reference/sources.json` (nor in `xref/info.json`), and no request to reference asks for it.
- Check: `test_xref.py` output on the fixture: "listed [name_without_bracket_suffix, salt_words_removed, cation_first,
  greek_spelt, combination_parts, chembl_name_lookup] (pseudogene_name_stem listed: False)".
- Fix: file a request to reference to add the record `{"name": "pseudogene_name_stem", "kind": "regex", "value":
  ["^(.+?)P[0-9]*$", "^(\\S+) pseudogene\\b"], "e1e107c_source": "relations.py:<lines of the two rules>"}` (or write
  it into `xref/info.json["parts"]["crossref"]["parameters"]` meanwhile) and add the name to `want`.

#### XR-8 - minor - well correlations and the drug-target table have no uncorrected twin
- File: `tahoemap/xref_parts/effects.py` lines 447-469 (`corr_with_s`, `corr_with_g2m` on `W2` and the modules'
  `Z_unscaled`, both after the position correction); `crossref.drug_target_tests` (on `DD_z` only).
- Rule: D1 ("save the uncorrected value beside each corrected one"); 70-surfaces X3 lists the genes row "(+ _W0)".
- Problem: the cell-cycle fit has `_W0` twins, but `corr_with_s` / `corr_with_g2m` (from W2 = W1 - position effect)
  have none, although the twin input exists (`W1.npy`, `module_wells.parquet:W1`).
- Check: `xref/effects/genes.parquet` columns on the fixture: no `corr_with_*_W0`.
- Fix: add `corr_with_s_W0`, `corr_with_g2m_W0` (Pearson r of `W1[:, g]` with the module's `W1` over the same
  non-vehicle wells; `twin_of` the corrected columns), one more read of `W1.npy` per block; state in the delivery
  that the drug-target table on `DD_z` is a statistic of the corrected value only (or add a `DD_z_unscaled` pass if
  the spec owner asks for it).

#### XR-9 - minor - the delivery prints the work folder path, which matches the model-name patterns
- File: `plan/deliveries/xref.md` line 8 (the work folder path under the system's temporary folder).
- Rule: general rule "no model or model-vendor names in code, docs or outputs" (`MODEL_NAME_PATTERNS`,
  `\bclaude\b`); `plan/` is outside `c_no_model_names`, so no check catches it, but the delivery is copied into the
  package record.
- Check: `grep -nE "\bclaude\b" plan/deliveries/xref.md` -> line 8.
- Fix: write the path as `W` (or "the work folder") and define it once without the path text.

#### Other checks run in this review (no finding)
- `test_contract.py --out <copy of the fixture run> --only xref_writes,xref_uses,twins,ft_scan,seeds,identifiers,
  numeric_clean,flags_in_outputs,schema_complete`: xref_writes, xref_uses, twins, ft_scan PASS; the others LEGACY only
  (hits in packages not yet landed). schema_complete first FAILed on an `explorer.tmp/` folder left in the build's
  fixture run by an interrupted explorer stage (not xref); with it moved aside: LEGACY only.
- Stale suite files: `cli.stage_cleanup` removes the requested parts' FileSpec files before the stage runs, so a run
  without `--with-suite-lists` after one with it leaves no suite files (test_xref::suite_off PASS).
- `common.close_memmap` releases the map (a view used after it crashes the process, as expected); xref does not use
  views after closing them, and every temporary is closed before `remove_temp` (Windows).

## Fix step (contract 8.1 step 6), started 19:45
- Review copied to obj/xref plan/reviews/xref.md (commit). Findings XR-1..XR-9 to answer there.
- 19:55 fix work folder W/fix (scripts/ = review probes + own; logs/). Before-probes (delivered tree, logs/probes_before.log)
  reproduce XR-1..4: dt 800 tests peak 903 MB; string 1M/2M links +140/+276 MB; gp 0.5M/1M pairs +232/+438 MB;
  cc B 1024/2048 +177/+356 MB. After the first fixes (logs/probes_after1.log): dt 400/800 tests 350/349 MB (flat),
  string block ~1 MB growth, gp 0.5M/1M +118/+89 MB (PAIR_BLOCK 250k), pair flags 1M sparse +66 MB (36 B/pair slope),
  cc B 512 +84 MB. drug_target_tests output bit-identical to the delivered code (scripts/dt_equal.py: BH from cell
  counts over the whole family), string_pairs identical (scripts/sp_equal.py), cc_fit_block / pearson identical with
  sub-blocks. Background: scale_widths.sh (pipeline to xref at extra 4,900 and 10,900 tokens from snapshot snapA,
  logs/scale_widths.log, work W/fix/sc4900, sc10900); then rerun xref alone measured with the final code.
- 20:10 committed and saved (wip 3c4c7c58, 687339f0, 71540845): need_part phases S/P/F/Q/T/V with measured bytes
  (GP_BLOCK_BYTES 520, PAIR_FLAG_BYTES 40, STRING_BLOCK_BYTES 140, DD_PAIR_BYTES 220, DT_ROW_BYTES 160, T counts
  n_tests x blk x 16: the sb block plus its mapped written pages; CC_FIT_BYTES 175, CC_CORR_BYTES 50; IMPORTS 0.09 GB);
  flag disk from xref_parts.flag_disk (dense masks exact; record files estimate 5 % of positions, bound every evaluated
  position; suite flags only with --with-suite-lists); gene_pairs / drug_pairs estimate 6 / 3 B per row + 50 kB,
  bound uncompressed (144 + 4 x 64 B / 40 B). Fixture fx/out: unbounded disk 16.41 MB need vs 14.20 meas (OK), no
  loose files. New checks in test_xref: phase_memory (child probes, PASS; delivered tree measured over: dt 1,200 tests
  254 MB, string 1.5 M links 172 MB, gp 0.9 M pairs 412 MB, cc 2048 376 MB), bh_blocked_equals_full extended with
  bh_counts (bit-identical), corr_w0_twins (PASS 1.2e-08), need_formula rewritten (PASS; REAL_DIMS 0.48 GB).
- XR-6: bracket plant now reuses the cc_shift drug as the bracket base (1 relabelled drug, 110 tokens x 8 at 5 uM; was
  2 drugs, 130 + 130 tokens). Experiment W/exp/xr6 (run.sh: generate, pipeline --to graph, relations checks) started
  20:01, result in W/exp/xr6.res.
- 20:25 test_xref on fx/out (final code): 35 PASS, salt_pairs FAILed (KeyError pair_keys: toy ctx), fixed (flag_pairs
  falls back to the written table's keys) -> PASS. Width G 6,222 (sc4900, D 283): stage peak 0.408 GB vs need 0.339
  (rule 0.473 PASS); disk unbounded 228.0 vs 225.8 MB OK, no loose file. G 1,222: 0.283 vs 0.237. Profile
  (scripts/phase_prof.py): effects leaves ~70-80 MB resident (constant), crossref base 0.235-0.25 GB; peak phase
  write_gene_pairs (+129 MB at 491k pairs). XR-6 v2 (bracket b lowers the cc tokens /8): experiment W/exp/xr6b running.
  v1 (110 own tokens x8): maps_differ PASS 0.54, balanced_arms FAIL (SYNTH0246 joined; fit set 1,013).
- 20:30 XR-6 v2 result (W/exp/xr6b: generate seed 0 with every plug-in, pipeline --to graph, relations checks):
  maps_differ PASS (HDAC nodal 0.54, COLOC 0.81, COLOC2 0.91), balanced_arms PASS (6/6, 12 members); embed fit set
  971 tokens, 109 drug-doses (delivered plants: 1,060; no xref plants: 955). Continuing that fixture to xref
  (pipe2.log) for planted_xref (bracket flag with --with-suite-lists).
- 20:33 xr6b continued to xref; test_xref on it: 36 PASS (35 s); planted_xref: cc flag at 3 dds, follower slopes S min
  0.487 / G2M min 0.156; target_class log10 p -4.826 smallest of 103; bracket_pair flag set on dds 135/114 (suite
  run). IMPORTS_GB 0.17 committed (74c28b4d). run_tests --seed 0 started 20:32 (W/fix/rt3, log fix/logs/run_tests.log,
  json fix/rt3_results.json). sc10900 (G 12,222) pipeline still running (embed).
- 20:39 started test_invariance --to xref --variants R,P,chunks:min (W/fix/inv, log fix/logs/invariance.log).
  Answers draft for XR-1..4, 6..9 in W/fix/answers_a.md (to append to plan/reviews/xref.md with XR-5 and acceptance).
  New checks FAIL on the delivered tree (bt2 = before_tree + new test file): phase_memory, bh_blocked_equals_full,
  need_formula (missing constants / bh_counts).
- 20:45 stage alone, delivered code (before_tree): G 1,222 peak 0.286 GB (need 0.114, FAIL); G 6,222 0.510 (need
  0.188, FAIL), disk unbounded 312.8 MB need vs 228.1 written (FAIL). Final code (2 runs each): G 1,222 0.278 / 0.283
  (need 0.317; rule 0.449 PASS), G 6,222 0.407 / 0.407 (need 0.419; rule 0.561 PASS); disk 16.41 vs 14.20 MB and
  227.99 vs 225.81 MB (PASS), no loose file.
- 20:5x allocator settings in xref.run_stage (fixed glibc mmap threshold 1 MB; pyarrow system pool during the stage;
  memory only): stage peaks G 1,222 0.234 / 0.233 GB (need 0.297), G 6,222 0.316 / 0.316 (need 0.399); with
  env ARROW_DEFAULT_MEMORY_POOL=system for the whole process 0.283. IMPORTS_GB 0.15. New check stage_memory
  (test_scale.measure_checks at fixture width): PASS 0.237 vs 0.297; delivered code FAIL (0.268 vs 0.114; disk 14.8
  vs 160.6 MB). Committed + saved.
- 21:2x CAUTION: ctx_sizes.py ran `xref --xref-parts crossref` on fx/out and sc4900/out, which stored xref_parts in
  their run_options.json, so later stage runs there ran crossref only (the 0.334/0.316/0.283/0.234 numbers were
  crossref only). Removed the key; remeasured the full stage (final code): G 1,222 0.249-0.251 GB, G 6,222
  0.357-0.365, G 12,222 (sc10900, 938,001 pairs) 0.434-0.446. Without the allocator settings (var_none): 6,222
  0.406-0.407, 12,222 0.499; threshold only (var_thr): 6,222 0.386-0.389. Delivered code: 12,222 0.792 (need 0.259),
  disk 1,043.8 vs 813.7 MB. Phase profile (logs/phase_prof3.log): base at crossref phase entries grows ~4.5 kB per
  token (effects leaves 0.205/0.213/0.226; pair_keys keeps ~10 B per relation row). need base now IMPORTS_GB 0.15 +
  G x 4.5 kB: need 0.302 / 0.427 / 0.670 at the widths, 0.83 GB at REAL_DIMS. Disk OK at all three widths.
- 21:22 run_tests --seed 0 (fix head, W/fix/rt3): 244 PASS, 7 FAIL, 258 SKIP, 16 LEGACY, 3 RETIRED; FAILs = the
  delivered ones minus the two space checks (pipeline + explorer_command_line + schema_complete + lists_off_on x2:
  tables--1; deprecated_unused: core--final; test_docs::generated_current: land regenerate). maps_differ PASS 0.54,
  balanced_arms PASS 6/6; test_xref 37 PASS (stage_memory 0.251 vs 0.302, planted_xref with bracket flag).
  test_contract --static: PASS 18, FAIL 1 (deprecated_unused), LEGACY 11. Invariance --to xref: R PASS (SAME 2,228),
  P FAIL DIFF 8 (gene_pairs sided columns, xref--6, as delivered), chunks:min PASS (SAME 2,400). Inert blank,random:1
  started 21:22 (W/fix/inert, logs/inert.log). Remaining: delivery sections 6/7, review XR-5 + acceptance, final save.
- 21:3x test_xref at HEAD on fx/out: one run had stage_memory FAIL on the temporary only (.dt_stats.tmp 0 B: polling
  every 0.1 s missed the 2 MB file); stage_memory now repeats the run (at most 3) while a temporary was never seen,
  keeping the largest size seen. Then 3/3 PASS alone and the full file 37 PASS. Delivery 6/7, review XR-5 answer and
  "Acceptance after the fixes" written; delivery section 11 XR-5 with the widths. Inert blank,random:1 running.
- 21:3x FIX STEP DONE at obj/xref 8e142ada: inert blank,random:1 2 PASS; delivery and review complete (XR-1..XR-9
  answered fixed; acceptance after the fixes recorded). Returned the structured result.

## Land attempt, round 5 (2026-12-26 23:50 UTC, after comparisons landed at 7740d3ca): NOT LANDED
- Squash of obj/xref 8e142ada clean; diff all within owns; py_compile OK; line length and model names: 0 hits.
- test_contract --static: only deprecated_unused (core--final), as delivered. test_docs --regenerate + test_docs: 18 PASS.
- test_xref.py and --with-suite-lists on the land fixture: 37 PASS each.
- run_tests --seed 0: 278 PASS, 9 FAIL. Request-caused/standing: pipeline, explorer_command_line, schema_complete,
  lists_off_on, lists_off_on:with_suite_lists, test_comparisons::legacy_without_direction (tables--1),
  deprecated_unused (core--final), test_harness::blocks_inventory (comparisons--4).
- BLOCKING: test_comparisons::fixture_rows FAIL, not reported by the delivery: set_tests_response
  SYNTH0881|SYNTH0313 value 1.841 vs 1.861, T 14.45 vs 14.24, log10_q -6.366 vs -6.607; SYNTH0881|SYNTH0033 value
  1.742 vs 1.763 (first problems only). Cause: xref's plants (tests/synth_plants/xref.py) change the shared seed-0
  data; tests/fixtures/comparisons_seed0.tsv (owned by comparisons) was written without them. It passed at the
  comparisons land. Needed: comparisons fixture rewritten with xref's plants (request to comparisons:
  test_comparisons.py --write-fixture after xref lands), or xref plants that leave the comparisons planted rows unchanged.

## Land repair 1 (started 2026-12-26 23:26 UTC)
- Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/xref; merged finalized 3dcbce1a into obj/xref (9fa11706, clean).
- Plan: (1) apply xref--2 now that comparisons has landed (PAIR_SOURCES + comparisons/level_pairs.parquet, bit 1);
  (2) request xref--10 to comparisons: rewrite tests/fixtures/comparisons_seed0.tsv with xref's plants (the fixture
  is a seed-0 snapshot of the shared data; xref's expression plants change library sizes and the BH families, so no
  plant change can keep all 69 rows); (3) report fixture_rows as request-caused; (4) land checks from the worktree.
- 23:3x xref--2 applied (e38eb798): PAIR_SOURCES + comparisons/level_pairs (bit 1), pair_keys merges per table,
  _n_pairs = relations rows; tests pairs_unordered / output_fixture check both bits. Static: as land (deprecated_unused
  only). run_tests --seed 0 started 23:30 (work W/rep1/rt, log W/rep1/logs/rt.log). On its run: gene_pairs 75,484
  rows, in_pair_source 3 on all (level_pairs = ordered relations pairs).
- Fixture cause confirmed: generator --plants core,tables,space,comparisons + run --to comparisons (W/rep1/noxref):
  fixture table "no difference"; with every plug-in 60 of 69 rows differ (49 planted, 11 family). Request xref--10
  (to comparisons: --write-fixture after xref lands; expected table in the request) written and committed.
- 00:0x land checks from the worktree: static PASS 18 / FAIL 1 (deprecated_unused) / LEGACY 11; run_tests --seed 0
  277 PASS, 10 FAIL (land's 9 incl. fixture_rows [now request xref--10] + test_docs::generated_current before the
  land's regenerate), 257 SKIP, 15 LEGACY, 3 RETIRED; test_xref 37 PASS, --with-suite-lists 37 PASS; test_docs
  --regenerate (5 files, reverted) then 18 PASS; line length / model names 0 hits on 30 changed files; py_compile OK.
  Delivery section 6 "Land repair 1" + section 12 written, committed. Invariance --to xref P,chunks:min running
  (W/rep1/logs/inv.log, workdir W/rep1/rt).
- 00:09 invariance --to xref: P FAIL only the 8 xref--6 units (SAME 2,771; in_pair_source SAME), chunks:min PASS
  (SAME 2,783). test_docs after the docs/xref.md edit: 18 PASS (regenerated files reverted). Static at head: as before.
  LAND REPAIR 1 DONE: obj/xref head after this note's commit; delivered (only request- or rule-caused FAILs).
  (obj/xref head d452a8bd)
