# Independent review: package comparisons (round 5)

Reviewed: branch `obj/comparisons`, head 80739da11a083b2101ab14c15ec4f36afaf4be50, against `plan/brief.md`,
`plan/spec/read/comparisons.md`, contract sections 1, 8, 9 and `plan/deliveries/comparisons.md`.
Every run below used `TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6`. Scratch folder: the session scratchpad
`review/comparisons/` (`outf` = a rerun of the stage at the head on the hard-linked seed-0 inputs of the build's work
folder; `outp` = the same with the fix of CMP-R1 applied to a copy of the package; `out_t10`, `out_t40` = the
seed-0 inputs with every gene-axis input of comparisons tiled 10 x / 40 x; scripts in `tools/`).

## What was re-checked and holds

Recomputed with independent code (`tools/rc1.py`, `rc2.py`, `rc3.py`) on `outf`: K-slot selection (top-k abs(DD_z),
ties by dd; 1,222 genes, 0 mismatches); `side` and `line_used` (0 mismatches); the 26 low-count sets (sides, genes,
order of 2.5); the target rule, roles and `partner_of` of every low-count set (0 mismatches); D, base_D and the
baseline D of 3,000 sampled rows (max abs error 1.1e-7); `cells_chi2` and `log10_p_cells_var`; `n_genes_selecting`;
T_unscaled and `log10_p_own` of 200 baseline rows of the 4 exact sets by full enumeration (max error 6e-8); BH of
every family of both row files, of `log10_q_set` and of the cells / selectivity arrays (max abs error 2.4e-7);
`level_covariates.npy` (exact), the residuals of 200 genes (max error 2.2e-7); r, n, dof and
`log10_p_uncalibrated` of 3,000 level pairs (max error 1.9e-7); `r_swapped` equal to r of the swapped row in every
row. Registry part equal to the spec's except the contract's `:value` unit suffix; `docs/flags/comparisons.md` equals
`flags.doc_markdown("comparisons")`; 0 Python lines over 120 characters and 0 model-name hits in the owned files;
the `BANNED_WORDS` hits in owned files are the substring `cause` of `because` (docs/comparisons.md:60) and retire-file
block ids of deleted blocks. No number, row or order was found to read a label, a flag or a flag threshold
(flag reads only in the nine flag functions; flag outputs only flag-role columns and flag files).

## CMP-R1 - major - wrong arrangement count feeds the p guard (wrong p values)

- File and line: `tahoemap/comparisons.py` 1412-1415 (`_log10_n_arr`), with `_n_arr_vec` at 388-391.
- Rule: spec 2.6 step 7 (`n_arr_t` = C(used lines, used low lines); `few` rule and the floor
  `log10_p >= -log10(n_arr_t)`); 2.7 `log10_n_arr`; correctness.
- Problem: `_log10_n_arr(nl, no)` calls `_n_arr_vec(nl + no, nl)`, but `_n_arr_vec(n_used, n_low_used)` builds
  `_n_arr(a + b, a)` with `a` = n_low_used and `b` = n_used, so it computes C(2 n_low + n_other, n_low) instead of
  C(n_low + n_other, n_low). The inflated count is written as `log10_n_arr` in all four kinds and is the `n_arr_t` of
  `_guard`: the `few` test (n_arr_t < FEW_ARRANGEMENTS) misses targets and the floor 1 / n_arr_t is too low, so
  `own_used` and `log10_p` (and every q of the family) are wrong; p values below the smallest attainable
  permutation p are written.
- Check: `outf` baseline file, 84,503 rows: `log10_n_arr` equals log10 C(2 n_low_used + n_other_used, n_low_used) in
  100 % of rows and log10 C(n_low_used + n_other_used, n_low_used) in 0 %; true n_arr < 1000 in 25,728 rows, stored
  < 1000 in 8,647. Rerun with only this line fixed (`outp`): log10_p changes in 9,446 of 84,503 response rows
  (own_used in 9,444), 8,525 baseline rows, 1,885 of 24,338 cells tests; log10_q changes in 81,420 / 83,504 rows.
  Worst row: baseline cset 25, target 1211, n_low_used 16, n_other_used 2 (C(18, 16) = 153 arrangements): built
  log10_p -6.59 (pooled tail, log10_n_arr 9.34), fixed -2.18 = log10(1 / 153).
- Fix: in `_log10_n_arr` compute `n = np.array([_n_arr(a + b, a) for a, b in zip(nl, no)])` (or call
  `_n_arr_vec(nl + no, nl)` with a helper whose loop is `_n_arr(b, a)` for (a = n_low_used, b = n_used)); add a unit
  check that `log10_n_arr == log10 C(n_low_used + n_other_used, n_low_used)` on every row of the four kinds, and a
  `guard_rule` case that goes through `_test_set` (not a hand-given n_arr_t); rewrite the fixture
  (`--write-fixture`) and rerun the acceptance.

## CMP-R2 - major - test_groups seeds the pooled-null subsample by the caller's list position

- File and line: `tahoemap/comparisons.py` 2958-2959 (`null_seed` in `test_groups`).
- Rule: A1 / A6 (no number depends on a label order or file order), spec 1.2 (seeds of test_groups are
  `label_free_seed("comparisons.test_groups", *seed_parts, n_low, n_other)`); breaks a later package
  (validate-genotype calls test_groups; its invariance variant K renames genes, which can reorder name-ordered groups).
- Problem: the pooled null of a group is subsampled to NULL_MAX with `label_free_seed("comparisons.null_subsample",
  gi, kind)`, `gi` = position of the group in the caller's list. With the default targets (every gene) the null has
  G x PERMS = 12.5 M values at real size > NULL_MAX = 2 M, so the subsample is active and every pooled / guarded p of
  a group depends on where the caller put it in its list (and collides with the run_stage seed of cset = gi).
- Check: `test_groups(outf, [g1, g2])` vs `[g2, g1]` with `NULL_MAX = 100_000` (to stand for the real-size case):
  for the same group g1, `log10_p_pooled` differs in 1,208 of 1,222 rows (max 0.073 log10).
- Fix: `null_seed(kind) = keys.label_free_seed("comparisons.test_groups_null", *seed_parts, n_low, n_other,
  KIND_CODE[kind])` (no position); document in the docstring that callers pass key-derived seed_parts; add a unit
  check that reversing the group list gives identical rows per group.

## CMP-R3 - minor - ref_ratio_best uses lines where the target is not used

- File and line: `tahoemap/comparisons.py` 1343-1351 (`_resp_stats`).
- Rule: spec 2.7 (`ref_ratio_best`: mean of resp_s over the used low-side lines / mean over the used other-side lines).
- Problem: the masks are `np.isfinite(s) & low` / `& other`; resp_s is finite on lines where the target has no
  response (kind 1: `w` on every line; kind 2: wherever the reference is finite), so lines outside the target's
  `line_used` enter the ratio (and flag F2).
- Check: recomputed on `outf` from `slots/resp_s.npy`, `gene_line/line_used.npy` and `k_best`: the stored column equals
  the all-lines ratio; the used-lines ratio differs in 1,478 of 83,137 rows with k_best >= 0 (e.g. cset 0, target
  739: 1.2264 stored, 1.2657 over the used lines).
- Fix: `u = c.used[t[i], W]`; `fl, fo = np.isfinite(s) & low & u, np.isfinite(s) & other & u`.

## CMP-R4 - major - mem_need is about half the measured peak (level phase held arrays, phase A block, phase D)

- File and line: `tahoemap/comparisons.py` 2328-2439 (`_phase_level` calls `_level_dd` at 2439 with its R2-length
  locals alive), 2812-2909 (`need`), 832 (`chunk_size(c.mem_gb, D * 12, G)` of phase A), 1175-1206 (`_overlaps`, no
  need() entry).
- Rule: brief section 4 lesson ("comparisons level_pairs ... mem_need must match"), contract 3.1.5 / 9 (mem_need from
  the arrays held at once; test_scale rule peak <= 1.10 x mem_need + 0.10 GB), spec 3.1; preflight honesty.
- Problem: (a) `need()` counts the pairs at 128 B per directed row (`pair_columns` R2 x 120 + `bh_sorted` R2 x 8) and
  counts `G pairs` and `G level_dd` as separate phases, but `_phase_level` holds about 17 float64 / int64 arrays of
  length R2 (n, r, rr_unc, r_un, n_un, dof, T, lpu, lp, m_unc, Tunc, lp_unc, lp_un, key, sw, r_sw, lprd, kap, plus
  the float32 `cols` copies) and, after `del cols, r, n, T, lp, lpu, q`, still holds xi, rr_unc, r_un, n_un, dof, elig,
  m_unc, Tunc, lp_unc, _Tun, lp_un, key, sw, has_sw, r_sw, lprd, kap, the pairs `_BH` and the flag mask lists while
  `_level_dd` runs; `c.fam_rows` / `c.target_rows` of phase F (about 58 B per set-test row) are also alive through G.
  (b) Phase A reads all G gene columns of DD_z in one block at any --memory-gb >= 3 (declared D x 12 B per gene;
  measured 45 B per element: 3.2 GB at REAL_DIMS), so `--memory-gb` does not bound it. (c) Phase D (`_overlaps`) has
  no entry: SET_BLOCK x S0 float64 products, 1.29 GB traced at S0 = 20,000.
- Check: `tools/memrun.py` (RSS every 0.2 s) and `tools/need.py` (need() on the same OUT):
  - x10 tile (G 12,220, R2 1,514,700, S0 735, R1 1,046,812, every constant as built): peak RSS 1.412 GB (info.json
    peak_rss_mb 1,426) vs need() mem_gb 0.615 GB (1.10 x need + 0.10 = 0.78: FAIL);
  - x40 tile (G 48,880, R2 6,058,800; PERMS 10, N_RANDOM 2, NULL_CONTROL_SETS 5 in a copy, so phase E is short; phase
    G code unchanged): peak 2.22 GB (peak_rss_mb 2,280) vs need() 1.053 GB (rule bound 1.26: FAIL). RSS 0.59 GB
    before phase G, 2.20 GB during the pairs (266 B per R2 row; need counts 128), 1.74 GB held through level_dd
    (190 B per R2 row still held after the pairs file was written);
  - phase A block on toy D 1,132 x 5,000 (`tracemalloc`): 41 B per element beyond the float32 read;
  - `_overlaps` at S0 5,000 / 20,000, L 50: 0.32 / 1.29 GB traced.
  Extrapolated to REAL_DIMS (R2 12.54 M, G x D 71 M): pairs about 3.3 GB above the base, level_dd about 2.4 GB of held
  pair arrays + 1.5 GB of its own, i.e. a peak of about 4.5-5 GB against the reported 2.314 GB; the preflight
  passes runs with --memory-gb 3-4 that will exceed it, and on the 6 GB test budget the margin is about 1 GB.
- Fix: (1) split `_phase_level` into `_level_pairs(c)` (returns only the small per-gene counts it needs) and
  `_level_dd(c)` called from `run_stage`, so no R2 array outlives the pairs file; inside the pairs, compute r, n, T,
  p, r_unadjusted, r_resp_uncorrected per LEVEL_PAIR_BLOCK and write them to column temporaries (the designed 2.1 /
  3.1 path) or keep only float32 columns, then BH by the blocked `_bh_log10_blocked`; free `c.fam_rows` /
  `c.target_rows` after the genes.parquet counts are taken (move those counts before phase G); (2) phase A:
  declare the real bytes per unit (about D x 48 per gene column) in `chunk_size`; (3) add `D sets` (5 x SET_BLOCK x
  S0 x 8 B + S0 x L x 4) and the held F arrays to need(); (4) recalibrate need() on the measured holds and confirm
  with `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages comparisons --genes 62713 ...` (DEFERRED in
  the delivery) once disk allows, or on a tiled OUT as above at two sizes.

## CMP-R5 - minor - a required land check fails by construction on the seed-0 fixture

- File and line: `tests/test_comparisons.py` 597-612 (`planted_level_pairs`); delivery section 11.
- Rule: spec 8.2 step 3 ("every check of 8.1 PASS"); contract 8.5 (land checks).
- Problem: with L = 18 lines and k_cov = 4 the planted rows have dof 13; r 0.80-0.96 gives log10 p about -4.6 while
  the BH cut of the 145,116-row pair family is log10 p -5.27, so 10 of 40 rows reach q < Q_CUT and the check (half of
  the truth targets) FAILs on every land run. The delivery reports it as rule-caused, but a required check that cannot
  pass on the land fixture blocks the land step and hides a later regression of the same check.
- Check: delivery section 11 numbers; `outf` level_pairs rows (col_x = NFE2L2): r > 0 in 39 of 40, q < Q_CUT in 10.
- Fix: the fix step asks the spec owner (request to the plan) and, once agreed, tests what the fixture can show:
  e.g. at least half of the truth rows have r > 0 and `log10_p_uncalibrated` < log10(0.001) and each such row
  abs(r_swapped) < abs(r); keep the q criterion for the real-width run (test_scale / integration).

## CMP-R6 - minor - numeric warning not wrapped (spec 1.2 "Numeric warnings")

- File and line: `tahoemap/comparisons.py` 589-593 (`_own_counts`: `np.diff` of rows padded with +inf is outside the
  `np.errstate` block).
- Problem: every run prints `RuntimeWarning: invalid value encountered in subtract` (inf - inf) to the stage log.
- Check: `run_fix.log` line 6, `run_t10.log`, `run_t40f.log`.
- Fix: move `d = np.diff(srt, axis=1)` inside the `with np.errstate(invalid="ignore")` block.

## CMP-R7 - minor - a capped gene list in comparisons_view does not name the file with the full list

- File and line: `tahoemap/comparisons_view.py` 255-260 (`_set_head`: `common.k_of_n(min(len(gs), 5), len(gs))`).
- Rule: A4 (a capped list states "k of N" and where the full list is), spec 6.1 (k_of_n naming the file,
  REVIEW-DATA-DOCS-97).
- Problem: a set with more than 5 genes is shown as "genes A, B, C, D, E: 5 of 12" with no file; every other block
  passes the path.
- Check: `common.k_of_n(5, 12)` gives "5 of 12" (no "(all: ...)"); `dossier_section` output on `outf`.
- Fix: pass `f"{CM}/line_sets.parquet"` (column `genes`) as the path.

## Scale notes (not findings)

- Disk: need() disk_bytes on `outf` 51.8 MB vs 44.4 MB written; on the x10 tile 567 MB vs 455 MB (the parquet
  bytes-per-row constants are not yet calibrated on the scale fixture, as the delivery says).
- Time: phase E took 16.4 of 17.1 min on the x10 tile (1.05 M set-test rows, L 18, D 283, load about 14 on 4 CPUs);
  random sets run on one thread. At REAL_DIMS (R1 about 9.8 M rows, L 50, S x D about 22.7 M cells per kind) this
  suggests several hours for phase E; the deferred test_scale run should record it.

## Answers of the builder (fix step, contract 8.1 step 6)

Fixes on `obj/comparisons` after 80739da1: e7bae5f6 (R1, R2, R3, R6, R7 and their checks), the R5 commit (request
`comparisons--5` and the restated check), the R4 commits (level pairs in blocks, released arrays, phase E blocks,
need() holds per phase, `phase_memory`), and the delivery commit of this step. Every run used
`TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6`; work folder `work/comparisons` of the session scratchpad (`out0` =
the build's seed-0 run, `out1` = the stage rerun on its inputs with R1 / R3 fixed, `out2`, `out3`, `out4` = the same after the
R4 code changes, `mem/t10`, `mem/t40` = the reviewer's tiles of the seed-0 inputs, built with the reviewer's
`tile.py`).

### CMP-R1 - fixed

- Reproduced: on `out0` the new check `n_arr_rows` FAILs: `log10_n_arr` differs from log10 C(n_low_used +
  n_other_used, n_low_used) in 83,783 / 84,503 response rows, 84,503 / 84,503 baseline rows, 24,338 / 24,338 cells
  and selectivity cells (row 0: n_low_used 2, n_other_used 16: 2.2788 stored, 2.1847 = log10 153 expected), and rows
  with few arrangements have log10_p below -log10_n_arr (47 response, 61 baseline, 6 cells).
- Fix at the root: `_n_arr_vec(n_low_used, n_other_used)` computes C(n_low_used + n_other_used, n_low_used) (capped
  at ARR_CAP) from a table over the counts present; `_log10_n_arr(nl, no)` calls it with the two counts.
- Effect (stage rerun on the same inputs, `out0` vs `out1`, `tools/diff_runs.py`): log10_p changes in 9,446 response
  rows (own_used 9,444), 8,525 baseline rows, 1,885 cells and 4 selectivity cells; log10_q in 81,420 response and
  83,504 baseline rows and 7,393 cells - the review's counts. The review's worst row (baseline cset 25, target 1211,
  n_low_used 16, n_other_used 2): log10_n_arr 9.34 -> 2.18, log10_p -6.59 -> -2.18 = log10(1 / 153), own_used true.
- Checks that would have caught it: `test_comparisons::n_arr_rows` (every row of the four kinds: log10_n_arr = log10
  C(n_low_used + n_other_used, n_low_used), and no log10_p below -log10_n_arr where the arrangements are few) and a
  `guard_rule` case that runs `_test_set` on a toy baseline set (3 + 3 lines, 402 targets; one target with 2 + 3 used
  lines): log10_n_arr = log10 C(6, 3) and log10 C(5, 2), log10_p >= -log10(n_arr_t), the far target at the floor
  -log10(20). With the delivered `_log10_n_arr` patched back in, the case FAILs (log10_n_arr 1.92 vs 1.30). The
  fixture `tests/fixtures/comparisons_seed0.tsv` is rewritten (`--write-fixture`; diff in the delivery).

### CMP-R2 - fixed

- Reproduced: `test_groups` with two low-count sets' sides in both orders, `NULL_MAX` lowered to G x PERMS / 3 so the
  pooled null is subsampled as at the real size: with the delivered seed, log10_p, log10_p_unscaled, log10_p_pooled
  and log10_p_empirical of the same group differ between positions 0 and 1 (response and baseline).
- Fix: the pooled-null seed of `test_groups` is `label_free_seed("comparisons.test_groups_null", *seed_parts, n_low,
  n_other, KIND_CODE[kind])` (no position; a purpose of its own, so it cannot equal a run_stage seed); the docstring
  states both seeds and that callers pass key-derived seed_parts.
- Check: `test_comparisons::test_groups_api` now also runs the two-order case and requires identical rows per group
  (every column but `group`): PASS with the fix, FAIL with the delivered seed.

### CMP-R4 - fixed

- Reproduced: the delivered need() against peak RSS (`tools/memrun2.py`: RSS every 0.2 s, per-phase peaks from the
  phase log lines; `TAHOEMAP_TEST_CHUNKS=min`, `--memory-gb 6`) on the review's tiles: x10 (G 12,220, all constants)
  and x40 (G 48,880, PERMS 10, N_RANDOM 2, NULL_CONTROL_SETS 5) - the review's numbers (x10 1.41 GB vs need 0.615,
  x40 2.22 GB vs 1.053). A new check `phase_memory` (stage at chunk 1 under tracemalloc; each phase's traced peak
  against its holds) on the delivered code: E 228 MB traced vs 53 MB held, F 80 vs 44, G pairs 144 vs 24, G level_dd
  144 vs 15 (FAIL).
- Fixes, at the root:
  1. Level pairs (`_level_pairs`): three passes over LEVEL_PAIR_BLOCK rows (eligibility mask and the calibration draw,
     equal to the delivered draw; then every pair column of a block into column temporaries
     `comparisons/_tmp/level_pairs`, 52 B per row, and BH in blocks from the temporary; then each row group read back,
     flagged and written). `_phase_level` = `_level_resid`, `_level_pairs`, `_level_dd`: no array of the pair axis
     outlives the pairs file. `_level_dd` holds one G x D q array at a time. `_target_counts` takes the per-gene counts
     at the end of phase F and frees `fam_rows` / `target_rows`; phase E's slot arrays are released after phase E.
  2. Phase A: `chunk_size(memory_gb, D * A_GENE_COL_BYTES, G)` with A_GENE_COL_BYTES = 48 (traced 41.4 B per element
     on the fixture), so `--memory-gb` bounds the gene block; the drug-dose rows likewise (A_DD_ROW_BYTES 24).
  3. Phase D: `_overlaps` turns each SET_BLOCK product into float64 jaccard values by 256-row sub-blocks; need() has a
     `D sets` phase (products, sub-block, set x line masks, set targets).
  4. Phase E: `_contrast`, `_standardise` and `_own_counts` by row blocks (`_CONTRAST_ROWS` = RESP_BLOCK x K_DD), the
     pooled null sorted in place; the response row flags by 65,536-row sub-blocks; the partner CSR built by an
     in-place sort (equal arrays).
  5. need() = INTERPRETER_GB + the largest phase of `_holds()`: each phase's arrays at chunk 1 plus a `modules
     imported` hold (MODULES_GB 0.18, measured), per-unit costs measured under tracemalloc (a set test: 16 x
     RESP_BLOCK K (PERMS + 1) float64 of `_contrast` temporaries per thread and about 10 float64 arrays of targets x
     (PERMS + 1); the families 110 B per row; a response row group 850 B per row; a level calibration 120 B per null
     value), THREADS low-count sets at once against one random set at a time.
  All outputs are byte-identical to the stage rerun with R1 / R3 fixed (`out1` vs `out2`, `out3`, `out4`: 105 files
  equal, `info.json` differs in run facts only).
- Confirmed on the two tiles with the final code (memrun2, chunks min; need() from the same package on the same
  output):

  | Tile | Peak RSS (sampled / ru_maxrss) | need() mem_gb | 1.10 x need + 0.10 | Peak phase (RSS; need of the phase) |
  |---|---|---|---|---|
  | x10, G 12,220, R2 1.51 M, all constants | 1.185 / 1.207 GB (was 1.412) | 1.174 GB (was 0.615) | 1.391 | F 1.185; F 1.174 |
  | x40, G 48,880, R2 6.06 M, reduced constants | 1.165 / 1.213 GB (was 2.22) | 1.240 GB (was 1.053) | 1.464 | F 1.165; F 1.240 |

  Per phase (x10 / x40, RSS vs need + interpreter): load 0.263 / 0.417 vs 0.350 / 0.619; E 0.655 / 0.615 vs 0.651 /
  0.523; F above; level_dd 0.669 / 0.94 vs 0.411 / 0.619. After phase F the RSS stays at 0.67-0.70 GB to the end of
  both runs (freed heap kept by the allocator, 0.3-0.4 GB above the stage base); level_dd peaks 0.27 GB above that
  floor, which its holds cover. `phase_memory` PASSes on the fixture (traced vs holds: E 244 vs 292 MB, F 71 vs 74,
  G pairs 70 vs 162, G level_dd 109 vs 123).
- need() at REAL_DIMS: 2.236 GB (was 2.314; peak F families 2.156, E 2.113, G level_dd 1.727, D 1.259); request
  `comparisons--6` asks the plan to restate the holds table of 3.1; delivery
  deviation 8 states where the holds exceed the design table of 3.1. The real-width `test_scale` stays DEFERRED
  (disk precheck 35 GB; delivery section 11).
- Checks: `phase_memory` (new); `row_groups_fixed` (chunks 1 and 7 byte-identical) and the identity of the reruns
  show the blocked code computes the same values.

### CMP-R3 - fixed

- Reproduced: new check `ref_ratio_used_lines` (ref_ratio_best recomputed from `slots/resp_s.npy` at k_best over the
  target's `line_used` lines of each side) FAILs on `out0`: 1,478 of 83,137 rows with k_best >= 0 differ.
- Fix: `_resp_stats` masks both sides with `c.used[target, W]`.
- Check: `ref_ratio_used_lines` PASS on the rerun (83,137 rows equal).

### CMP-R5 - fixed (rule restated by request to the plan)

- Reproduced on `out1`: of the 40 (NFE2L2, truth target) rows, 39 have r > 0, 10 reach log10_q < log10(Q_CUT) (BH
  cut of the pairs family log10 p -5.272; dof 10-13); 29 have r > 0 and log10_p_uncalibrated < -3, each with
  abs(r_swapped) < abs(r).
- Request `plan/requests/comparisons--5.md` (to the plan, the spec owner) restates the fixture rule as the review
  proposes and keeps the q rule for a real-width run; `planted_level_pairs` applies the restated rule now (delivery
  deviation 7) and reports the q count in its detail, so a regression of either part is visible. PASS on the rerun:
  29 of 40 (half: 20), all with abs(r_swapped) < abs(r); q count 10.

### CMP-R6 - fixed

- Reproduced: `RuntimeWarning: invalid value encountered in subtract` in every stage log (`out0` build log).
- Fix: `np.diff` of the +inf-padded sorted rows inside the `np.errstate(invalid="ignore")` block of `_own_counts`.
- Checks: `guard_rule` calls `_own_counts` on rows with NaN under `warnings.simplefilter("error")` (FAIL on the
  delivered code); `row_groups_fixed` FAILs when a stage log holds a line with "Warning"; the reruns of this step
  (`out1`, `out2`, `out3`) log none.

### CMP-R7 - fixed

- Reproduced: `dossier_section(out0, "gene", 1205, 3)` shows "set 22 (...; genes SYNTH0372, ...: 5 of 6)" without a
  file.
- Fix: `_set_head` passes `comparisons/line_sets.parquet` to `common.k_of_n`.
- Check: `view_rows` requires every capped "k of N" (k < N) of the gene sections to be followed by "(all: <path>)",
  and runs a gene of a set with more than 5 genes (FAIL on the delivered view, PASS now).
