# Review: package core (round 2)

Branch `obj/core` at 02d019ba, worktree `/tmp/claude-0/s/755430931814/scratchpad/wt/core`. Reviewed against
`plan/brief.md`, `plan/spec/read/core.md`, contract sections 1, 8, 9, the delivery `plan/deliveries/core.md` and
`git diff finalized...obj/core`.

How the checks were run: a copy of the committed tree (`git archive HEAD`) with one stand-in for request `core--3`
(`common.dims_for_plan` returns dims from `TAHOEMAP_PLAN_DIMS` for a fresh output; no core file touched), every run
with `TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6`. Scratch folder: `/tmp/claude-0/s/755430931814/scratchpad/review/core`
(scripts in `scripts/`, logs in `logs/`).

## What was checked and found correct (no finding)

- Independent recomputation from the expression files (own code, `scripts/recount.py`, `recompute.py`,
  `recompute2.py`, `recompute3.py`) on seed 0 with the core plants: profile recount equals the build's group files
  (12,083 profiles, max |diff| 0, n_cells equal); `line_cpm`, `plate_base`, composition shift, `W1`, `W1_raw`,
  `plate_offset`, group choice `group_vp`, `position_effect`, `W2`, gene centre and scale, vps `factor`,
  `plate_scale_gene`, `Z_unscaled`, `Z`, `DD_lfc`, `DD_lfc_W0`, `DD_z`, `DD_log10_pup`, `DD_log10_qup`, `DD_call`
  (0 of 341,864 differ, 3,178 calls), `beta`, `beta_n`, `A`, `A2`, `zA`; tensor `R`, `R_W0`, `line_center`,
  `line_scale`, `DDL_lfc`, `DDL_z`, `well_counts`: all equal within 1e-5 (most bit-identical), finiteness identical.
- `token_set_effects` with one-token sets (cols 0, 5, 600, 1207) reproduces the saved W1, W1_raw, Z, Z_unscaled,
  DD_lfc, DD_lfc_W0, DD_lfc_raw, DD_z, DD_z_unscaled columns within 1e-5.
- NaN-concentration path (not planted in the fixture): all Aspirin wells given `'n/a'` concentrations; the run passes,
  7 dd rows `(drug, plate p)` with dose `plate <index>`, ordered by data keys, NaN vps join their plate's largest
  candidate group, `cells_log2_max_higher_dose` NaN.
- `test_core_rules.py --seed 0` on the stand-in copy: 49 PASS, 0 FAIL, 1 SKIP (`old_method_equivalence`, cut), 124 s.
- `need()` at `REAL_DIMS`: build 1.667 GB / 16.876 GB, effects 0.487 / 8.310 / tmp 0.337, tensor 0.601 / 105.252
  (as delivered).
- Scale at two widths (synthetic seed 0, `--extra-tokens 4000` / `16000`, 200 zero-read and 200 low-read tokens,
  `TAHOEMAP_TEST_CHUNKS=min`, one process per stage, peak RSS by wait4): build 0.342 / 0.421 GB (need 0.491 / 0.574),
  disk within 1.2 %; effects 0.238 / 0.271 GB (need 0.248 / 0.283), W2_pass1 tmp 0.015 / 0.047 GB = need; with
  `--memory-gb 2` and no test chunks effects peaks at 1.24 GB and tensor at 1.37 GB (budget held). Build at real width
  (one plate, 4,800 rows x 62,713 tokens, row groups of 5.25 M entries so batches reach `BUILD_BATCH_ENTRIES`): peak
  1.773 GB vs need 1.655 GB (rule 1.92 GB: passes). Tensor: finding CORE-R1.
- A5 scan of every text/CSV/JSON file and every string cell under `atlas/` and `tensor/`: only the legacy `drivers`
  column of `lines.csv` (declared `legacy:`, required by 10-core 3.11). Docstrings of the four modules, registry part,
  `docs/flags/core.md`: no banned word outside backticked identifiers. No model name or API key in the diff; no line
  over 120 characters.
- A1/A6 code reading: every order and tie in build, effects and tensor goes through `keys` builders, data counts or
  plate/vp indices; no AI-compiled list, name pattern or curated list is read (`NOISE_RNA_RE` and the e1e107c
  constants remain only as deprecated names). Flag thresholds are read only inside the flag functions; legacy units
  derived from flags carry flag roles.
- Invariance (`test_invariance.py --to tensor --variants R,P,K,D`, seed 0, stand-in copy): 4 PASS, 0 FAIL;
  R SAME 597 DIFF 0, P SAME 599 DIFF 0, K SAME 597 DIFF 0, D SAME 593 DIFF 0 (OPTION 8), EXCLUDED_FLAG 0 in all;
  log `logs/inv.log`.

## Findings

### CORE-R1 - major - `tahoemap/tensor.py` lines 288-313 (`flag_clipped`) and 330-355 (`need`)

- Rule: contract 2.8 / 3.1.5 and C9 item 6 (mem_need and disk_need honest; brief 4 "mem_need counted from the
  arrays held at once").
- Problem: `flag_clipped` writes the two float16-clipping flags `r_value_clipped_float16` (gene x well x line) and
  `ddl_value_clipped_float16` (gene x dd x line) as dense masks whenever the level's size is at most
  `storage_dense_max` (268,435,456), also with the default `--tensor-dtype float32` where no value can be clipped. It
  allocates `np.zeros(G x N x L, bool)` and writes it, and `tensor.need()` counts neither the memory nor the two files.
  At real width the levels are sparse (4.2e9 and 3.5e9 positions), so the delivery's `need_real_dims` and a
  `--genes 62713` scale run do not see it; at every smaller width (fixtures, partial downloads, `--limit-files`) the
  stage needs more than it reports.
- Check: `scripts/scale_run.sh 16000` (G 17,608, N 672, L 18, D 283): tensor peak RSS 0.470 GB vs `mem_need` 0.294 GB
  (rule `<= 1.10 x 0.294 + 0.10 = 0.423 GB`: FAIL); `flag_clipped` alone on a copy of that OUT raises peak RSS from
  0.107 to 0.327 GB and writes `tensor/flags/r_value_clipped_float16.npy` 212,986,496 B and
  `ddl_value_clipped_float16.npy` 89,695,280 B; measured tensor output 3.861 GB vs `disk_bytes` 3.559 GB (+8.5 %). At
  G 5,608: the two files are 67.8 MB + 28.6 MB, output +8.4 % over `disk_bytes`.
- Fix: in `tensor.need`, for each of the two flags add the dense mask bytes (`G*N*L`, `G*D*L`) to `disk_bytes` when
  `G*N*L` (resp. `G*D*L`) `<= flags.storage_dense_max()`, and add a memory hold of the larger dense mask plus what
  `flags.write` copies (measure it; about 1x the mask) when dense. Optionally, with `tensor_dtype == float32` write
  the flags as all-unset without materialising `comp` (e.g. a zero-stride `np.broadcast_to(False, shape)` if
  `flags.write` accepts it). Add a `test_core_rules` check that runs tensor at a width where the levels are dense and
  applies the scale rule.

### CORE-R2 - major - `tests/test_core_rules.py` line 798 (`c_old_method_equivalence`); delivery section 2

- Rule: spec 10.2 `old_method_equivalence` (TESTS-24, CORE-15), the test named by CORE-66, CORE-72, CORE-76, CORE-84,
  CORE-90, CORE-N03, CORE-N04 in the delivery's item table; C9 item 3 (own rules tests PASS).
- Problem: the check is a bare `Skip("cut ...")`, so the port of the e1e107c method is not checked, and eight audit
  items cite a test that never runs. Run by hand as the spec describes, the check would FAIL on its own list:
  W2 / position effect / DD_lfc / DD_poseff differ in 72 values because the pass-1 plate factors `f1` (which select
  the pass-2 position donors) are computed from the e1e107c masked columns in the old run.
- Check (`scripts/oldeq.py`): seed-0 data with the cells and the metadata row of the e1e107c failed well `smp_1727`
  removed; e1e107c (`git archive e1e107c`) `run --to effects --unreliable-plates none --min-cells 1` reports 0 failed
  wells; new code `run --to effects --plate-factor-min-cpm 2`. Comparable columns 1,179 of 1,198 (98.4 %).
  Equal (max |diff|): line_cpm 0, plate_offset 6e-8, W1 0, A2 0, zA 5e-7, DD_A 1e-7. Not equal: W2 and position
  effect 72 of 791,109 values (max 0.154), DD_lfc and DD_poseff 72 of 332,478 (max 0.132), in wells of all 7 plates;
  `factor_raw_pass1` differs (plate1 1.044418 old vs 1.045718 new).
- Fix: implement the check (the script above is a template: map rows by sample / cell_line_id / (drug, conc) and
  columns by token); compare W2, position effect, DD_lfc, DD_poseff with the old pass-1 factor `f1` (e.g. assert
  equality where the donor's `clean` test is the same in both runs, or rerun the new sweeps with the old `f1`) and
  report the rest as "expected not equal: f1 from masked columns"; update the spec's list (W2, position effect,
  DD_lfc, DD_poseff move to the expected-not-equal list unless the old f1 is injected).

### CORE-R3 - minor - `tahoemap/atlas_core.py` line 1435 (legacy `expr_mask`, `genes.csv:n_lines_expressing`), `tahoemap/tensor.py` line 326 (legacy `line_measured`)

- Rule: C7.2 legacy units keep their e1e107c meaning for their readers; brief "nothing changed beyond ... sorting".
- Problem: the legacy "expressed" mask is `not line_cpm_lt_frac_median_line`; for a token with zero reads
  `0 < 0.25 x 0` is false, so every zero-read token is "expressed" in every line, and `line_measured` likewise. In
  e1e107c those tokens were never columns (pooled CPM >= 2 kept). The legacy readers (tables, embed, relations,
  direction, validate, explorer) now select zero-read tokens as expressed; the delivery already retired one validate
  block for this (token 0 joins a module).
- Check: `out0` (seed 0 with core plants): 7 tokens with `reads_total == 0`; `genes.csv` `n_lines_expressing` = 18
  (every line) for all 7; `expr_mask[:, zero]` and `tensor/line_measured[:, zero]` all True.
- Fix: derive the legacy units from both flags: `expr = ~(mask("line_cpm_lt_frac_median_line") |
  mask("line_no_reads"))` (and the same `line_no_reads` term in `line_measured`); keep the role `flag`; state it in
  the FileSpec definition; drop the retire entry of validate block `(f)` if it then passes.

### CORE-R4 - minor - `tahoemap/stream.py` line 714 (`_workers`) and line 1122 (`need`, streamed `tmp_bytes`)

- Rule: C2.8 preflight, 10-core 2.4 (memory and disk of the build).
- Problem: (a) the worker count is `chunk_size(mem, rows*G*4 + BUILD_BATCH_ENTRIES*44, ..., fixed_gb=0.15,
  share=1.0)`: each spawned worker process also holds its own interpreter and imported modules (~0.23 GB) and the
  measured per-batch overhead is above 44 B per entry, so on a machine with many CPUs the workers together exceed
  `--memory-gb`. (b) For `--stream`, `need` counts the files in flight for `opts.workers or 1` worker, not for the
  number `_workers` will choose, so the preflight's disk peak is low by that factor.
- Check: one plate at real width (`scripts/craft_build.py`: 4,800 profile rows x 62,713 tokens, 5.25 M entries per
  row group), `--workers 1`: peak 1.773 GB, of which about 1.54 GB is the job beyond the 0.23 GB base, vs 1.424 GB
  assumed per worker. Example: `--memory-gb 25.6` with 24 CPUs gives 17 workers x about 1.7 GB = about 29 GB.
  `common.mem_need("build", REAL_DIMS, parse_args(["run","--stream"])).tmp_bytes` = 0.6 GB whatever the worker count.
- Fix: per worker use `rows*G*4 + BUILD_BATCH_ENTRIES*60 + (INTERPRETER_GB + 0.15)*1e9` bytes (the 60 B per entry
  from the measurement; keep `fixed_gb` for the main process); in `need`, compute the in-flight bytes with the worker
  count `_workers` would choose at those dims (or state the per-worker figure in `notes` and multiply).

### CORE-R5 - minor - `tahoemap/stream.py` lines 742-801 (`build`, streamed)

- Rule: 10-core 2.2 step 6 (CORE-46: missing files stop the build unless `--allow-partial`; `partial = bool(missing)
  and not limit_files`) and 2.3 file 2a (`source_columns_not_copied` names the dropped column).
- Problem: (a) the streamed branch calls `finish_build(..., missing=max(0, expected - len(names)), partial=False)`: a
  listing with fewer than 3,388 files neither stops nor sets `partial`. (b) `_drop_not_copied` rewrites
  `hf/metadata/drug_metadata.parquet` in place; a second streamed build finds the column already gone and records
  `source_columns_not_copied: []`.
- Check: code reading of lines 748, 797-801 and 725-739 (`fetch_metadata` does not fetch again a file that exists).
- Fix: (a) `partial = bool(missing) and not limit`; stop with the local build's message unless `allow_partial`.
  (b) record the dropped names in a small run-fact file beside the copy (or compare against the source schema read
  through `RangeFile` before the copy) and write them to `build_info.json` on every build.

### CORE-R6 - minor - `tahoemap/tlib.py` line 508-533 (`read_npy_rows`), callers `tensor.run_stage` (chunk loop), `atlas_core.pass2` (pass 2b), `atlas_core.token_set_effects` line 1772

- Rule: 10-core 1.2 / 4.2 step 1 ("strided reads"; columns sliced before rows), scale at real size.
- Problem: `read_npy_rows` reads whole profile rows and then keeps `cols`; the chunk's columns are in gene-key order,
  i.e. scattered token ids, so every column chunk reads the whole pseudobulk of the plate (pass 2b) or of all plates
  (tensor). At `REAL_DIMS` with `--memory-gb 6` tensor has 70 chunks x 16.9 GB = about 1.18 TB of reads (from the
  page cache only if about 17 GB of it fit); `token_set_effects` reads the full 16.9 GB once per set.
- Check: x16000 run: tensor 138 chunks x 0.851 GB of group files = 117 GB read in 84 s; with `--memory-gb 2`
  (9 chunks) 57 s. Extrapolation to real width: 70 chunks x 16.9 GB (6 GB budget), 15 chunks at 25 GB.
- Fix: in tensor iterate chunks over token-id blocks (contiguous byte ranges of each group-file row: read only
  `[t0*4, t1*4)` per row) and write each token's results at row `col_of[token]` of the gene-major outputs (values do
  not change: every column is computed independently); in `token_set_effects` read each group's rows once and sum
  every set's tokens from that read before the per-set pipeline.

### CORE-R7 - minor - `tests/synth_plants/core.py`; delivery section 10 (cuts)

- Rule: 10-core 12.2 plants; spec 10.2 checks `every_line_written`, `group_choice_tie`, `row_no_peers`,
  `scale_source`, `composition_branch`, `beta_small_n`, `q_underflow` on planted cases.
- Problem: the plants `small_line`, `nan_conc_dose`, `tied_group_size`, `lone_row_well`, `constant_token`,
  `few_comp_genes`, `few_called`, `huge_z` are not planted; these checks run on the unplanted fixture or on toy
  inputs, so the branch paths of the stage (NaN dose rows, a line under 200 cells, a lone row well, the composition
  fallback, small-n slopes) are not exercised by invariance and inert runs either.
- Check: `grep -n Plant tests/synth_plants/core.py` lists 3 metadata plants only. The NaN-dose path was run by hand
  here (works; see above), the others were not.
- Fix: add the eight plants (metadata or count edits with their own random streams, as the plug-in API allows) and
  point the named checks at them; or record each as a reasoned deviation with the replacement unit test.

### CORE-R8 - minor - `README.md` lines 293-308 and 411 (owner docs); no request filed

- Rule: C8.3 (changes to another owner's file go through a request); A4/documentation consistency.
- Problem: core deleted `tools/port_from_old.py` and `tests/test_port.py`; the top README still tells the user to run
  `python3 tests/test_port.py` and lists `tools/port_from_old.py`.
- Check: `grep -n "test_port\|port_from_old" README.md` -> lines 293, 297, 308, 411.
- Fix: file `plan/requests/core--10.md` to docs (TARGET FILE `README.md`): remove or replace those lines (the port
  check is replaced by `test_core_rules::old_method_equivalence`).

## Answers of the builder (fix step, contract 8.1 step 6)

Fixes on `obj/core` after 02d019ba: 84fcb198 (R1, R6, R3), 213b182e (R4, R5, R8), d3c11982 and 636a18a4 (R2),
1b1dde8a (R7), and the last commit of this step (delivery, retire reason). Every number below is from the stand-in
copy (`core--3` to `core--8` stand-ins, as in the review) unless stated; logs in the builder's work folder
(`work/core/logs`).

### CORE-R1 - fixed

- `tensor.flag_clipped`: a dense flag level with nothing clipped (every `--tensor-dtype float32` run) is written from
  zero-stride `np.broadcast_to` arrays, so no `G x N x L` mask is allocated; with values clipped the mask, code and
  value arrays are allocated once and freed after the write.
- `tensor.need()` counts every output file under its own key (R, R_W0, DDL_*, well_counts, plate_base, line_center,
  line_scale, line_scale_source, line_measured, well_umi, well_line_cells, well_line_umi, info.json, README.md) and
  every tensor flag file through `tlib.flag_disk_bytes` (the registry's level and the dense / record storage rule:
  the two clipping masks at `G*N*L` and `G*D*L` bytes + header where dense). Memory: `tensor.need_steps` gives the
  three steps (column chunk; well-count pass; flag step = the largest dense clipping level x 7 with float16, x 1
  otherwise, + the line x gene arrays), `need()` holds the largest plus the line x gene arrays. The same rule now
  covers effects and build (`atlas_core.need`, `stream.need`: every file keyed).
- Checks that would have caught it: `test_core_rules::need_covers_outputs` (test_scale's disk rule on the fixture's
  own files: build 0.063 GB vs 0.066, effects 0.055 vs 0.055, tensor 0.265 vs 0.265, every file covered by a key);
  `test_core_rules::tensor_step_memory` (in-process tensor under tracemalloc, per step against `need_steps`: with the
  old `flag_clipped` the flag step peaks at 29.3 MB vs 15.2 MB need -> FAIL; fixed: 14.7 MB, PASS).
- The review's scale run repeated after the fix (`--extra-tokens 16000`, G 17,608, `TAHOEMAP_TEST_CHUNKS=min`, one
  process per stage, wait4 peak): tensor peak 0.446 GB vs need 0.464 GB (rule 0.610: PASS; was 0.470 vs 0.294),
  written 3.861 GB vs disk_bytes 3.861 GB (was 3.559); build 0.438 vs 0.654 GB, 0.856 vs 0.859 GB; effects 0.267
  vs 0.283 GB, 0.774 vs 0.774 GB (delivery 6.5).
- `need()` at REAL_DIMS: tensor 0.664 GB / 105.255 GB (was 0.601 / 105.252; the levels are record-stored there).

### CORE-R2 - fixed

- `test_core_rules::old_method_equivalence` is built as 10.2 describes: data = `make_synthetic_tahoe.py --plants
  none` for the run's seed with the cells and the metadata row of the e1e107c failed well (`ground_truth.json`
  `failed_well`, `smp_1727`) removed; old = `git archive e1e107c tahoemap` run `build`, `effects` with
  `--unreliable-plates none --min-cells 1` (0 failed wells, else FAIL "input copy still has a well set by the old
  rule"); new = this code with `--plate-factor-min-cpm 2`. Rows by sample, cell_line_id, (drug, conc), plate label;
  columns by token where the old `expr_mask` is true in every line: 1,179 of 1,198 (98.4 %).
- The pass-1 factor `f1`: a second new effects run takes the e1e107c `factor_pass1` of each well's group in place of
  the first `_raw_fac` result of the sweeps (a subprocess wrapper; 9 of 9 groups, 5 differ from the new f1). On that
  run every item of the 10.2 list is equal within 1e-5: line_cpm 0 of 21,222 differ, plate_offset 0/8,253, shift
  0/671, W1, W2 and position effect 0/791,109, gene centre and scale 0/1,179, Z_unscaled vs Z x FG 0/791,109 (max
  2.6e-6), DD_lfc, DD_poseff, DD_lfc_W0 vs mean W1, DD_z_unscaled vs sum(Z x FG)/sqrt(k) 0/332,478, A2, zA 0/12,078,
  DD_A, DD_Az, DD_A_uncorrected vs mean A 0/5,076; the dd cell flags equal the e1e107c labels ("toxic" 2 of 2,
  "low cells (technical?)" 13 of 13). On the plain run every item that does not read f1 is checked equal; the f1
  items are reported as expected not equal (f1 from the masked columns): W2, position effect, DD_lfc, DD_poseff 72
  values each (the review's count), gene centre 8 / scale 10 of 1,179, Z_unscaled 6,705, DD_z_unscaled 2,827.
  Reported as expected not equal (10.2): factor 479/671, Z, DD_z, DD_qup, n_sig_genes 35/282, beta 8,298/12,078.
- The spec's list is kept: the f1 items are asserted on the run with the old f1 and reported on the plain run
  (delivery section 9, item 27; CORE-84 / CORE-90 test text vs 10.2: item 28). SKIP with the reason when the commit
  is not in the clone.
- Result: PASS standalone (33 s with the data reused) and inside run_tests.

### CORE-R3 - fixed

- Legacy `expr_mask`, `genes.csv` `n_lines_expressing` (atlas_core) and `tensor/line_measured` (tensor) exclude the
  positions of `line_no_reads` as well; FileSpec definitions state it. Checks: `legacy_units` (the 7 tokens without
  reads have `n_lines_expressing` 0 and an all-false `expr_mask` column), `tensor_values_and_flags`,
  `line_measured_flag` (measured in 0 lines).
- Validate block `(f)`: run without its retire entry on the stand-in copy it still FAILs ("module 9 (37 genes) ...
  median lines expressing 18.0"): the 6 lineage genes now read 3 lines each and the 7 tokens without reads 0 lines,
  but the legacy embed puts 22 tokens expressed in 18 lines into that module, so its median is 18. The entry stays
  with the reason corrected (embed's module composition on core's numbers; cause within embed not isolated).

### CORE-R4 - fixed

- `stream.worker_bytes(G)` = `rows*G*4 + BUILD_BATCH_ENTRIES*60 + (INTERPRETER_GB + WORKER_MODULES_GB 0.15)*1e9`
  per worker (60 B per entry measured); `_workers` uses it with the main process's 0.15 GB fixed; `need()` with
  `--stream` counts the files in flight of the worker count `_workers` chooses at those dims.
- Check `test_core_rules::build_workers_memory` (64 CPUs simulated): `--memory-gb 2` -> 1 worker, 6 -> 3 (5.4 GB with
  the main process), 25.6 -> 14 (24.5 GB); in flight at 25.6 GB 8.4 GB. `need(build --stream)` at REAL_DIMS: tmp
  2.40 GB (was 0.6). Build memory at REAL_DIMS 1.747 GB (was 1.667; review measured 1.773 at one real-width plate).

### CORE-R5 - fixed

- (a) The streamed build computes expected / missing / partial like the local build: a short file list stops with
  the message naming `--allow-partial`; with it, `partial` = true and `missing` recorded; a `--limit-files` build is
  not partial. (b) `_drop_not_copied` writes the dropped names into the copy's schema metadata
  (`tahoemap_columns_not_copied`) and reads them back, so every later build records the same
  `source_columns_not_copied`; the FileSpec says so.
- Checks `test_core_rules::streamed_partial` (network steps replaced by stand-ins: stop without the option, partial
  and missing with it, not partial with --limit-files) and `not_copied_kept` (first and second build both record
  the dropped column): PASS.

### CORE-R6 - fixed

- `tlib.iter_npy_rows` reads each row's contiguous byte range of the wanted columns (seek + readinto) when that
  range is at most half a row, else whole-row blocks; `tlib.token_chunks` cuts the columns into runs of token ids
  (gene-key columns ordered by token). tensor's chunk loop and effects' pass 2b iterate those runs and write each
  token's results at its gene-key rows / columns; `token_set_effects` reads every group once and sums all sets from
  that read. Values unchanged: tensor and effects outputs bitwise equal to the review's `out0` at chunk sizes 1,
  min and 7 (`work/core/fix/cmp_tree.py`); invariance `chunks:min`, `chunks:7` PASS.
- Check: `tensor_step_memory` counts the read buffers (`2 x ROW_READ_BYTES` in `need_steps`); bytes read per chunk
  are now `rows x run width x 4` instead of whole rows.

### CORE-R7 - fixed (planted outside the shared fixture: delivery section 9, items 25-26)

- `test_core_rules` makes a planted copy of the fixture's data with `small_line` (150 cells, 12 wells),
  `few_comp_genes` (408 cells reading 150 tokens), `nan_conc_dose` (one drug 'n/a' on two plates),
  `tied_group_size` (four plate-doses of 19 wells on one plate), `lone_row_well`, `few_called` (5 tokens x 16) and
  `huge_z` (20 reads of one token added per cell) and runs build -> tensor (about 20 s). `constant_token`: an
  effects rerun with one W1 column set to 0 before the sweeps (counts cannot give a constant column).
- Pointed checks (PASS): `every_line_written` (planted line 150 cells, flag set, finite line_cpm, A, DD_A, DDL_lfc),
  `composition_branch` (planted line 149 composition genes: flag, shift 0), `row_no_peers` (lone well: 0 peers, NaN
  row values), `group_choice_tie` (planted plate: every vp uses vp 12, marked tied), `beta_small_n` (planted dd: 6
  calls incl. the 5 tokens, `dd_called_genes_lt_min` set, 36 well-line fits with n 6 < 10: finite beta, flag set),
  `q_underflow` (planted dd: DD_z 41.3, DD_qup 0 in float32, log10 q -369.6, called), `scale_source` (constant
  column: source 2, NaN scale, Z, Z_unscaled, DD_z, counted), new `nan_conc_dose` (2 rows `plate 4` / `plate 5`).
- Not in the shared fixture because they change lines, wells, doses and counts that the other packages' fixture
  tests read; invariance and inert do not run on the planted data (stated in the delivery).

### CORE-R8 - fixed (request)

- `plan/requests/core--10.md` to docs (TARGET FILE `README.md`; also `docs/quick-start.md`, `docs/method.md`,
  `docs/DESIGN.md` where they name them): remove the `tests/test_port.py` / `tools/port_from_old.py` lines; the
  replacement check is `python3 tests/test_core_rules.py --only old_method_equivalence`. STATUS open.

### Acceptance after the fixes (stand-in copy refreshed from the fixed tree)

- `run_tests.py --seed 0`, measured with the `(f)` retire entry removed from the copy: 310 PASS, 5 FAIL, 33 SKIP,
  1 WARN (non-required), 13 LEGACY, 9 RETIRED, 15 RETIRED_PENDING; the FAILs are `(f)` (see CORE-R3), `core--2` x 3
  and `core--final`. With the entry (the committed tree) `(f)` reads RETIRED: 4 FAIL, 10 RETIRED. `test_core_rules`
  inside it: 56 PASS.
- `test_core_rules.py --seed 0` standalone: 56 PASS, 0 FAIL, 0 SKIP (223 s).
- `test_invariance.py --to tensor`, R N K P D S X chunks:min chunks:7: 9 PASS (DIFF 0 everywhere).
- `test_inert.py --to tensor`, blank random:1 extreme min_cells: 4 PASS.
- `test_contract.py --static`: 18 PASS, 1 FAIL (`deprecated_unused`, `core--final`), 10 LEGACY.
- `test_scale.py`: SKIP (precheck 35 GB free; 12 GB free on the shared machine); by-hand x16000 above.
- `need()` at REAL_DIMS: build 1.747 / 16.876 / 0, effects 0.487 / 8.288 / 0.337, tensor 0.664 / 105.255 / 0 GB
  (`need_real_dims` PASS against the updated `EXPECTED_NEED`).
