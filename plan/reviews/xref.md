# Independent review: package `xref` (round 5)

Branch `obj/xref` at bf1b7938 (worktree of the build), reviewed against `plan/brief.md`, `plan/spec/read/xref.md`,
contract sections 1, 8 and 9 and the delivery `plan/deliveries/xref.md`. Every run used `TAHOEMAP_TEST_MEMORY_GB=6`
and `--memory-gb 6`. `<scratch>` = the review scratch folder; the probe scripts named below are in `<scratch>/scripts/`.

## What was re-checked and holds

- `tests/test_xref.py` at HEAD on a copy of the build's seed-0 fixture output (plants included) with the xref stage
  rerun at HEAD: 34 PASS (14 s), the planted checks included.
- Own recomputation from the inputs (`scripts/recompute.py`, independent code): for 8 random tokens, both passes
  (`DD_lfc`, `DD_lfc_W0`), the Huber-reweighted fit, the Huber scale, `cc_n_fit`, the leave-one-out prediction by
  direct refit without the row (not Sherman-Morrison) and `cc_share`: largest differences 1.3e-8 (pred), 2.9e-8
  (share), slopes equal to float32 rounding; `corr_with_s` for 6 tokens over the non-vehicle wells: equal to float32
  rounding, same well counts; the top-j drug-target statistic for 24 (test, token) rows of classes with N >= 2
  (hypergeometric tails by hand, ranks with ties at the largest rank): `log10_p`, `j_best` and `kk` equal; BH over the
  85,540 finite p of the table: largest |log10 q difference| 2.5e-7; `gene_pairs` (76,839 rows): row set equal to the
  distinct unordered relations pairs, `distance_bp`, `five_prime_col` and `cpm_ratio_5p` equal on every row;
  `drug_pairs` rows = D(D-1).
- A1/A2/A6: no numeric stage reads `xref/`; seeds come from `label_free_seed("xref.module_covariates", n, COV_PERM,
  x)`; the drug-target member order and ties use `drug_rank` and are counted (`m_tied`); the five-prime tie uses
  `col_lo` and is marked. A3: every flag is computed after the values of its part are written; only `flag_ids`
  columns, flag files and the flag tallies/thresholds of `info.json` depend on flags (the build's inert runs, all
  seven modes PASS, agree). A5: no word of `common.BANNED_WORDS` in the docs, docstrings, registry entries or
  FileSpec definitions of the package (scan of the 11 owned text files: identifier hits only). Suite lists are read
  only through `effects.suite_sets(opts)` / `mechanisms.suite_rules(opts)` (off by default).
- The invariance and inert results of the delivery agree with the build's logs; the K DIFF units are flag units of
  sources `xref:*` (request `xref--4`) and `reference/chembl_drug_targets.parquet` record columns (request `xref--5`).

## Findings

### XR-1 - major - drug-target test memory far above `need` (BH copies and mapped temporaries)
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

### XR-2 - major - STRING token-pair map about 8x its hold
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

### XR-3 - major - gene-pair blocks and the pair flags exceed their holds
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

### XR-4 - minor - cell-cycle fit block about 2x hold E2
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

### XR-5 - major - scale acceptance not run; `need` and docs state 0.53 / 0.61 GB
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

### XR-6 - major - the package's plants make two land-required checks of space FAIL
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

### XR-7 - minor - default-on rule `pseudogene_name_stem` not listed with its regular expressions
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

### XR-8 - minor - well correlations and the drug-target table have no uncorrected twin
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

### XR-9 - minor - the delivery prints the work folder path, which matches the model-name patterns
- File: `plan/deliveries/xref.md` line 8 (the work folder path under the system's temporary folder).
- Rule: general rule "no model or model-vendor names in code, docs or outputs" (`MODEL_NAME_PATTERNS`,
  `\bclaude\b`); `plan/` is outside `c_no_model_names`, so no check catches it, but the delivery is copied into the
  package record.
- Check: `grep -nE "\bclaude\b" plan/deliveries/xref.md` -> line 8.
- Fix: write the path as `W` (or "the work folder") and define it once without the path text.

## Other checks run in this review (no finding)
- `test_contract.py --out <copy of the fixture run> --only xref_writes,xref_uses,twins,ft_scan,seeds,identifiers,
  numeric_clean,flags_in_outputs,schema_complete`: xref_writes, xref_uses, twins, ft_scan PASS; the others LEGACY only
  (hits in packages not yet landed). schema_complete first FAILed on an `explorer.tmp/` folder left in the build's
  fixture run by an interrupted explorer stage (not xref); with it moved aside: LEGACY only.
- Stale suite files: `cli.stage_cleanup` removes the requested parts' FileSpec files before the stage runs, so a run
  without `--with-suite-lists` after one with it leaves no suite files (test_xref::suite_off PASS).
- `common.close_memmap` releases the map (a view used after it crashes the process, as expected); xref does not use
  views after closing them, and every temporary is closed before `remove_temp` (Windows).

## Answers of the builder (fix step, contract 8.1 step 6)

Fix commits on `obj/xref` after the review copy (each saved with `wip_save.sh xref`). Every finding was reproduced
first, on the delivered tree (copied to the work folder `fix/before_tree`), with the reviewer's scripts (copied to
`fix/scripts`, sampler threads made daemon threads; log `fix/logs/probes_before.log`), then fixed at the root in
xref's files, with a check in `tests/test_xref.py`. The new memory check `phase_memory` runs each phase in a child
process from a reset high-water mark (VmHWM, as `test_scale`) and compares it with the phase's hold in `need`
(1.10 x hold + 10 MB); on the delivered tree it FAILs (its probes there: drug-target tests 254 MB at 1,200 tests x
G 3,000 against the hold's 171 MB, `string_pairs` 172 MB at 1.5 M links against 74 MB, `write_gene_pairs` 412 MB at
0.9 M pairs against 149 MB). Outputs of the rewritten functions equal the delivered ones bit for bit
(`fix/scripts/dt_equal.py`, `sp_equal.py`; cc and correlation blocks compared on sub-blocks).

### XR-1 - fixed
- Reproduced: `dt_mem.py` on the delivered code, 800 tests x G 20,000 (16.0 M rows), D 1,132: peak 903 MB (RssAnon
  573, RssFile 428), the BH copies and the two mapped temporaries.
- Fix (`crossref.drug_target_tests`, `bh_counts`, `_dt_cells`): every p of a class of N members is one of the
  finite set of values min(1, (N - 1) x tail(j, m)) of its top-j table, so the gene-block pass counts how often each
  (N, j_best, m_best) cell occurs (`np.bincount`), and BH runs once over the cells with their counts (`bh_counts`:
  the q at the largest rank of each value, as the sorted copy plus `bh_lookup` gives it). No p array, no sorted
  copy and no `.dt_p.tmp` exist; the statistics temporary `.dt_stats.tmp` is written and read per block through
  `common.BlockWriter` (a map opened and closed per write), the inputs `DD_z` / `DD_call` per gene block through
  `read_block`. The output table is identical to the delivered one (`dt_equal.py`: G 4,500, 60 classes, ties and
  NaN; every column `array_equal` with the same dtype). DT_WRITE_ROWS 2 M -> 1 M rows per written frame. Hold T =
  max(D x blk x 30 + nC x blk x 80, min(per, tests) x G x 160) + tests x blk x 16 (the int16 block of statistics and
  its mapped written pages); temporary `.dt_stats.tmp` = n_rows x 8 + 128 B (was two n_rows x 8 files).
- After: `dt_mem.py` 400 / 1,000 tests x G 20,000: peak 285 / 295 MB (flat in rows; was 35 B per row).
- Check: `test_xref::phase_memory` (120 and 1,200 tests x G 3,000: 115 / 156 MB against the hold's 136 / 171 MB;
  growth 42 MB against 35 + 10); `bh_blocked_equals_full` now also asserts `bh_counts` equals the sorted copy bit for
  bit (1,200 cells of 4 table sizes with ties across them, 28,449 p values).

### XR-2 - fixed
- Reproduced: `string_mem.py` on the delivered code: 1 M links +140 MB, 2 M links +276 MB (138 B per link).
- Fix (`crossref.string_pairs`, `_string_block`): links are converted and expanded per block of STRING_LINK_BLOCK
  (500,000) links; each block is reduced to (int64 key, max score, protein-pair count) by one sort; with the stage's
  pair keys (`run_part` passes them) the block results go straight into arrays aligned to the gene-pair keys, so
  nothing grows with the links beyond the input frame. Identical output to the delivered function with and without
  pair keys over several blocks (`sp_equal.py`, 1.2 M links). Hold S = pairs x 15 + links x 16 + block x 140 B
  (140 B per link of a block measured with tracemalloc: 67 MB at 500,000 links).
- Check: `phase_memory` (0.3 M pairs; 0.6 M and 1.5 M links: 48 / 56 MB against the hold's 74 MB).

### XR-3 - fixed
- Reproduced: `gp_mem.py` on the delivered code (G 62,713, 2,600 sets): 0.5 M pairs +232 MB, 1 M pairs +438 MB;
  `flag_pairs` read every column of every pair.
- Fix: PAIR_BLOCK 1 M -> 250,000 pairs per row group (memory only; same values); `flag_pairs` reads only each rule's
  columns of `gene_pairs.parquet` row group by row group into arrays of the file's length (`gene_pair_columns`),
  one rule after the other (each rule's arrays freed before the next), and uses the stage's pair keys for the pair
  positions (int32); without them it reads the written keys. The sets and STRING context are dropped after
  `write_gene_pairs`. Holds: P = pairs x 21 + block x 520 B; F = pairs x 40 B + the dense masks (2 x G^2 while dense)
  + 32 MB (all measured: 504 B per pair of a block, 36 B per pair of the sparse pair flags).
- After: `gp_mem.py` 0.5 M / 1 M pairs +118 / +89 MB; pair flags (sparse, G 62,713) 1 M pairs +66 MB.
- Check: `phase_memory` (0.3 M / 0.9 M pairs: `write_gene_pairs` 134 / 105 MB against 136 / 149 MB; pair flags 23 /
  41 MB against 44 / 68 MB).

### XR-4 - fixed
- Reproduced: `cc_mem.py` on the delivered code, D 1,132: B 1,024 +177 MB, B 2,048 +356 MB (about 172 B per
  (drug-dose, token)) against 80 B in E2; `DD_lfc`, `DD_lfc_W0` and `W2` mapped over the whole token loop.
- Fix: CC_GENE_BLOCK 2,048 -> 512 tokens (memory only; `cc_fit_block` on 2,048 columns equals 4 x 512 bit for bit);
  E2 counts the measured 175 B per (drug-dose, token) of a fit block and 50 B per (well, token) of a correlation
  block; every input (`DD_lfc`, `DD_lfc_W0`, `W2`, `W1`) is read per token block through `read_block` (a map opened,
  copied from and closed), also in `flag_effects`; new hold E4 for the dense (dd, gene) flag pass (2 x D x G +
  blk x D x 24).
- Check: `phase_memory` (`cc_fit_block` at the gene block: 96 MB against the hold's 101 MB).

### XR-6 - fixed
- Reproduced: the delivered plants on the shared fixture (`exp/` runs of the build, request `xref--7`): HDAC nodal
  mixing 0.49 and balanced module 7 / 6; embed fit set 1,060 tokens against 955 without xref plants. A first change
  (the bracket base on the cc_shift drug, the relabelled drug raising 110 own tokens x 8: fit set 1,013) still
  failed `balanced_arms` (SYNTH0246 joined the module; `exp/xr6`).
- Fix (`tests/synth_plants/xref.py`): the bracket pair now reuses the cc_shift drug as the base label and the
  relabelled drug (`<cc_shift drug> (citrate)`) lowers the same tokens (S and G2M list tokens, the 10 followers) to
  1/8 of their counts at 5 uM (binomial thinning): the two 5 uM signatures are opposite (pooled cosine below 0.3,
  both with at least 100 called tokens), one drug-dose becomes active and no new token becomes responsive (fit set
  971 tokens).
- Check (`exp/xr6b`: generator seed 0 with every plug-in, pipeline `--to graph`, then `test_relations_rules.py --only
  maps_differ,balanced_arms`): maps_differ PASS (HDAC nodal 0.54, COLOC 0.81, COLOC2 0.91), balanced_arms PASS
  (n_plus 6, n_minus 6, 12 members). The same fixture continued to xref: `test_xref.py` 36 PASS, `planted_xref` with
  the bracket flag set on the pair of 5 uM drug-doses (suite run), follower slopes S min 0.487, G2M min 0.156.
  Request `xref--7` withdrawn (answered in the file). `run_tests --seed 0` on the fix head: section "Acceptance
  after the fixes".

### XR-7 - fixed
- Reproduced: `reference/sources.json['suite_rules']` on the fixture has no `pseudogene_name_stem`; `suite_rules_listed`
  left it out of `want`.
- Fix: the two regular expressions are a registered parameter `PSEUDOGENE_NAME_STEM` of crossref (schema part,
  written to `xref/info.json` parts.crossref.parameters; `_PSEUDO_STEM` / `_PSEUDO_NAME` compiled from it), and
  request `xref--9` to reference adds the SUITE_RULES record `{name: pseudogene_name_stem, kind: regex, value: [the
  two regexes], e1e107c_source: tahoemap/relations.py:374, 376, 428-439, 446-448}`.
- Check: `suite_rules_listed` requires the rule in `reference/sources.json` with these values, or, while `xref--9` is
  open, in `xref/info.json` parameters (PASS on the fixture through the second).

### XR-8 - fixed
- Reproduced: `xref/effects/genes.parquet` of the fixture has no `corr_with_*_W0`.
- Fix: `corr_with_s_W0` / `corr_with_g2m_W0` (float32, `twin_of` the corrected columns; schema, surface X3 columns,
  docs): Pearson r of `W1[:, g]` with the module's `W1` over the same non-vehicle wells, read per token block. The
  drug-target table is a statistic of the corrected `DD_z` only; this is stated in `docs/xref.md` and the delivery
  (no uncorrected pass: the spec defines the table on `DD_z`).
- Check: `test_xref::corr_w0_twins` (82 token values; largest difference 1.2e-08 against `np.corrcoef` on W1).

### XR-9 - fixed
- Reproduced: `grep -nE "\bclaude\b" plan/deliveries/xref.md` -> line 8.
- Fix: the delivery names the work folder `W` (the builder's scratch folder, named in the notes); the notes write the
  scratch root as `S` without the path text. `grep -nE "\bclaude\b"` over the delivery, this review, the requests,
  the notes and the package's files: no hit.

### XR-5 - fixed
- Reproduced: stage xref alone on the delivered code (`before_tree`, VmHWM of the child as test_scale measures it,
  `TAHOEMAP_TEST_CHUNKS=min`, `--memory-gb 6`, pipeline outputs of synthetic data, D 283, 206 tests): G 1,222 peak
  0.286 GB against `mem_gb` 0.114; G 6,222 0.510 against 0.188 and disk need 312.8 MB against 228.1 MB written; G
  12,222 (938,001 gene pairs) 0.792 against 0.259 and disk 1,043.8 against 813.7 MB. The new check
  `test_xref::stage_memory` FAILs on the delivered tree at the fixture width (0.268 GB against 0.114; disk 14.8 MB
  against need 160.6 MB).
- Fix: XR-1 to XR-4 (each phase in blocks, maps opened and closed per block); `need_part` of both parts rewritten
  from measured bytes per unit (phases S, P, F, Q, T, V of crossref, E1-E4 of effects; the largest one counts) plus
  a process base of IMPORTS_GB 0.15 GB + 4.5 kB per token (the imported libraries and what earlier phases leave
  resident; measured at the entry of the crossref phases: 0.211 / 0.236 / 0.259 GB at the three widths); the flag
  files' disk from `xref_parts.flag_disk` (dense flags at n + header bytes; record files at 5 % of their positions
  with the bound at all positions); the pair tables' disk at measured compressed bytes per row with an uncompressed
  bound; `xref.run_stage` fixes glibc's mapping threshold at 1 MB and lets pyarrow use the system allocator during
  the stage (both lower the retained memory, values unchanged).
- Measured after the fix (same method, two runs each):

  | tokens | delivered peak / need (GB) | fix peak / need (GB) | rule 1.10 x need + 0.10 | disk need / written (MB) |
  |---|---|---|---|---|
  | 1,222 | 0.286 / 0.114 FAIL | 0.249-0.251 / 0.302 | 0.432 PASS | 16.4 / 14.2 PASS |
  | 6,222 | 0.510 / 0.188 FAIL | 0.357-0.365 / 0.427 | 0.570 PASS | 228.1 / 225.8 PASS |
  | 12,222 | 0.792 / 0.259 FAIL | 0.434-0.446 / 0.670 | 0.837 PASS | 812.0 / 809.8 PASS |

  need <= 3 x peak + 0.5 holds at each width; every bounded disk key is below its bound; no file outside `need`.
- Extrapolation to REAL_DIMS: the scale command was not run (its 35 GB disk precheck; the machine had 19-25 GB
  free). The phase holds at real sizes were measured in child processes (`test_xref::phase_memory`: drug-target
  tests at D 1,132 and 120 / 1,200 tests, 0.6 / 1.5 M STRING links, gene pairs of G 62,713 at 0.3 / 0.9 M pairs,
  sparse pair flags, a cell-cycle block of 512 tokens; each within 1.10 x its hold + 10 MB). `need(REAL_DIMS)`:
  0.83 GB memory (largest phase F 0.31 GB, base 0.43 GB), 2.10 GB output (bound 5.97 GB), 0.50 GB temporary.
- Checks: `test_xref::stage_memory` (stage alone through test_scale's `measure_checks`: memory both ways, disk,
  temporaries, loose files), `::phase_memory`, `::need_formula`. docs/xref.md and delivery section 7 print the
  measured peaks and bytes.
- Correction during the fix: a helper run with `--xref-parts crossref` stored that option in two measured outputs'
  `run_options.json`, so some interim numbers in the notes were crossref only; the table above is of both parts
  (the option was removed and every width remeasured).

### Acceptance after the fixes
- `run_tests.py --seed 0`: 244 PASS, 7 FAIL, 258 SKIP, 16 LEGACY, 3 RETIRED. The FAILs are the delivery's without
  the two space checks (pipeline, explorer_command_line, schema_complete, lists_off_on x 2: `tables--1`;
  deprecated_unused: `core--final`; test_docs::generated_current: the land step's regenerate);
  `test_relations_rules::maps_differ` and `::balanced_arms` PASS.
- `test_xref.py`: 37 PASS (fixture and the plant fixture).
- `test_contract.py --static`: PASS 18, FAIL 1 (deprecated_unused, pre-existing), LEGACY 11.
- `test_invariance.py --to xref`: R PASS (SAME 2,228), P FAIL only on request `xref--6`'s 8 units (as delivered),
  chunks:min PASS (SAME 2,400).
- `test_inert.py --to xref --modes blank,random:1`: 2 PASS.
