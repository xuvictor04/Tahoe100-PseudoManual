# Review of package tables (obj/tables @ 573e79c)

Checked: rules A1-A6 and D1-D5, spec conformance, numbers recomputed against the builder's output, flag inertness (blank, random:1, extreme), scale at fixture size and at real D=1132 dims (bench harnesses), and the brief section 4 lessons.

The rest holds:
- Recomputed samples match.
- The stage is deterministic: a re-run equals the builder's output.
- The stage's own flags are inert: blank, random:1 and extreme give no non-flag differences.
- test_tables_rules re-run: 25 PASS.
- No model names. Lines are within limits.
- docs/flags/tables.md and the README regenerate.

## TABLES-R1 - major - scale: mem_need under-counts the chunk-1 holds
- File and line: tahoemap/tables.py `_holds` 414-439; `flag_neighbour` 845-923; `_obj_lists` 346-353 (used at 1225-1226); `_RowGroups.push` 1088-1106; BYTES_PER_GENE_A.
- Rule: contract 9 scale rule (peak <= 1.10 x mem_need + 0.10 GB with TAHOEMAP_TEST_CHUNKS=min); spec 3.1/3.2; spec 2.2 (key lists as pyarrow ListArray from offsets).
- Problem:
  - D1 holds count masks and the dd block but omit four items:
    - s3, which is still alive: `del ctx.s3` comes after phase_d1, at line 2061;
    - the about 18 dense D x D field arrays of the pair flags (about 55 B per cell);
    - the F4 comp and final D x G masks (2 x D x G);
    - the pair frames.
  - Phase B budgets 120 B per buffered gene_dd row. The row-group buffer actually costs about 800 B per row, for two reasons:
    - lines_*_keys are object arrays of numpy views, built by a Python loop;
    - push() concatenates and copies the pending frames.
- Check:
  - Fixture run with TAHOEMAP_TEST_CHUNKS=min and TAHOEMAP_TEST_MEMORY_GB=6, measured with tools/peak.py (getrusage of the children): peak 0.254 GB against need 0.19 GB.
  - Bench harnesses at real D=1132 and L=50:
    - tools/bench_b.py, G=520, c=1: +0.231 GB over the 0.115 GB base, against about 0.052 GB of B holds.
    - tools/bench_d1.py, G=62713: flag_neighbour adds 0.226 GB (peak 0.383 from base 0.157) that `_holds` does not count.
    - tools/bench_a.py: cal_hist_add uses 28-32 B per cell against the 24 B budget.
  - Projected chunk-min peaks at REAL_DIMS: B about 0.47 GB and D1 about 0.45 GB. The bound is 1.1 x 0.313 + 0.1 = 0.444 GB, so test_scale fails. The delivery left scale DEFERRED.
- Fix:
  - In `_holds("D1")`, add:
    - s3 (its real nbytes);
    - the pair-flag fields, 60*D*D;
    - the F4 masks, 2*D*G;
    - the pair frames.
  - Alternatively, `del ctx.s3` before phase D1 if it is no longer needed there.
  - Build lines_up_keys and lines_down_keys with `pa.ListArray.from_arrays(offsets, values)`, as spec 2.2 says. In `_RowGroups`, write each pending block as its own table or row group, without the pd.concat and mask copies. Then re-measure the per-row buffer cost and set gene_dd_buffer to the measured value, at least about 800 B per row if the current structure stays.
  - Raise BYTES_PER_GENE_A to 32 B per cell.
  - Run test_scale at two sizes with TAHOEMAP_TEST_CHUNKS=min before landing.

## TABLES-R2 - major - corrected values without uncorrected twins
- File and line:
  - tahoemap/tables.py line_effects bests 1250-1270, drug_line_top 1276-1310, phase E drugs 1786-1851, drugdoses top lists (`_dd_rows`), gene_dd key lists 1225-1226;
  - tahoemap/schema_parts/tables.py.
- Rule: user decision D1 (every corrected value has its uncorrected twin); spec 2.1 twin rules 1-3; Part E item TABLES-47 ("genes and line_effects: unscaled counts and bests").
- Problem: these summaries are chosen on, or counted from, the scaled or corrected values only, and no unscaled twin is written:
  - line_effects best_* (dd, n_tied, z) are chosen on DDL_z only;
  - drugdoses top_* lists;
  - drugs max_called, best_dd, best_dd_n_tied, n_doses_active and lowest_active_dose_index;
  - drug_line_top n_cells_passing;
  - gene_dd lines_up_keys and lines_down_keys.
- Check:
  - The builder's parquet schemas (pyarrow.parquet.read_schema) contain no columns named best_up_unscaled_*, top_up_z_unscaled, top_up_lfc_W0, max_called_unscaled, n_cells_passing_unscaled or lines_up_keys_unscaled.
  - Fixture seed 0, recomputed with tools/_load.py plus inline numpy:
    - line_effects: best_up_dd matches the argmax of DDL_z over upT in all 21744 rows. Choosing on DDL_z_unscaled over upTu gives a different dd in 907 rows (682 rows for down).
    - drugdoses: the first top_up_cols entry matches the argmax of z among calls in 194 of 194 dds. Choosing on z_unscaled among call_unscaled gives a different first gene in 43 dds.
    - drugs: max_called is taken from the scaled n_called_by_dose. For example, the row with [1, 5, 30] scaled and [2, 8, 75] unscaled has max_called 30, and there is no unscaled twin.
- Fix: declare each twin with `_tw(...)` in schema_parts/tables.py and compute it in tables.py from the unscaled arrays:
  - line_effects: best_*_unscaled_dd, best_*_unscaled_n_tied and best_*_unscaled_z, chosen on DDL_z_unscaled with upTu / dnTu.
  - drugdoses: top_* lists chosen from call_unscaled / z_unscaled, with their z_unscaled and lfc_W0 values.
  - drugs: max_called_unscaled, best_dd_unscaled, best_dd_unscaled_n_tied, n_doses_active_unscaled and lowest_active_dose_index_unscaled.
  - drug_line_top: n_cells_passing_unscaled.
  - gene_dd: lines_up_keys_unscaled and lines_down_keys_unscaled.

## TABLES-R3 - minor - the package's own rules are skipped whenever any later stage fails
- File and line: tests/test_tables_rules.py 1089-1092.
- Rule: brief section 4 lesson (checks must run; a SKIP is not a PASS).
- Problem: `run()` returns SKIP for every check when `ctx.pipeline_ok` is False, and run_tests.py line 826 sets that flag False when any stage fails. In the delivery's full run_tests the pipeline stopped at the explorer stage, after tables had finished, and all tables checks were SKIP (286 SKIP in total). The package's rules therefore never run in the land or amendment gate while the explorer stage is broken.
- Check: `grep -n pipeline_ok tests/test_tables_rules.py tests/run_tests.py` gives 1090 and 826. The delivery log shows tables checks as SKIP with the reason "the fixture pipeline failed", although stages/tables.json and tables/info.json exist in that out folder.
- Fix: skip only when the tables stage did not complete. Check that `os.path.join(ctx.out, "tables", "info.json")` exists and that stages/tables.json is current, instead of reading ctx.pipeline_ok.

## TABLES-R4 - minor - gene label differs from core's label for multi-symbol tokens
- File and line: tahoemap/tables.py `_labels` 1654-1665; compare tahoemap/atlas_core.py 1429-1433.
- Rule: spec 2.6 (label "as core's genes.csv label"); one label per token across the suite.
- Problem: core uses `_first(symbol)`, while tables uses the ';'-joined symbol. The two outputs disagree, and the joined label also flows into the GMT members.
- Check: fixture gene column 182: core genes.csv label 'SYNTH0955'; tables genes.label 'SYNTH0955;SYNTH0955B'.
- Fix: read the label from core's genes.csv (or call the atlas_core helper). If the joined form is preferred, file a request to core so both packages use one rule.

## Answers of the builder (fix step, contract 8.1 step 6)

Fixes on `obj/tables` after 573e79c4: 2c6648ec (R3), c78a41ee (R2, and the R1 writer), a741e7e0, a5e3092a and
0e947577 (R1), 8f7185ba (R1 disk constants, R4 check and request), and the last commit of this step (delivery). Every
number below was measured in this step with `TAHOEMAP_TEST_MEMORY_GB=6`; logs in the builder's work folder
(`work/tables/logs`), benches in `work/tables/bench` (the reviewer's harnesses, run on the fixed code).

### TABLES-R1 - fixed

- Reproduced first: the delivered code, seed-0 fixture, `TAHOEMAP_TEST_CHUNKS=min`, peak 248 MB against need
  0.19 GB; phase B bench at real D (`bench_b.py`, G 520, chunk 1) +0.188 GB over its base with the first rewrite of
  the writer (+0.231 GB in the review); D1 bench (`bench_d1.py`, G 62,713) +0.226 GB in `flag_neighbour`.
- Held items removed at the root:
  - `del ctx.s3` right after phase C (its only reader), so s3 is not alive in D1;
  - the pair-flag fields are built per flag inside `flag_neighbour` (one flag's dense D x D fields at a time, about
    26 B per pair, instead of the 18 fields of F7-F11 together);
  - `well_pairs` and `dd_pairs` are written by `_write_pairs` after the legacy record and before phase B, so the
    frames are not held through B (phases E and F read only the touching counts and the neighbour record);
  - `_mean_over_used` works in steps of 4,096 columns; `_flag_units_dd` reads the F4 mask in blocks of 64 rows;
  - phase E reads 16 drug-dose rows per step (was 64), keeps the GMT members as int32 and releases them after the
    GMT files, and writes each GMT file line by line through a temporary file (the text was held three times).
- Phase B writer (spec 2.2): `_ArrowParts.write_cols` writes each row group from the buffered column blocks: key lists
  (`lines_*_keys`, their `_unscaled` twins) are `_Lists` (counts and values) turned into
  `pa.ListArray.from_arrays(offsets, values)`; every block of a column is one arrow array of a ChunkedArray (numeric
  blocks wrap the numpy buffer), so there is no `pd.concat`, no mask copy and no concatenated copy; dictionary pages
  are written for the non-float columns only (a float column's dictionary of distinct values cost about the column's
  size while the row group was written: +42 MB against +5 MB on a 44 MB table, `bench/pq_mem.py`, and made the file
  larger); NaN is stored as null, as `PartWriter.write` (pandas) stores it, so the files are equal to the delivered
  ones at the arrow level (`scripts/cmp_arrow.py`: 0 differing columns in gene_dd, line_effects, drug_line_top,
  drug_effects; the first rewrite stored NaN as NaN and `row_groups_fixed` caught it).
- `BYTES_PER_GENE_A = 32` (`bench_a.py`, chunk 8: 28.0 B per cell beyond the slab + 4 = 32.0).
- `_holds` names every held item, measured: the context (340 B per gene, 800 per drug-dose, 300 per well); the pair
  frames held from C to `_write_pairs` (100 B per well pair); D1 by its largest step (F1-F4: computed and final D x G
  masks, the plate arrays (P + VP) x G x 8, one drug-dose block; F7-F11: 26 B per pair; the pair files: 140 B per well
  pair); the five pair masks 5 x D x D (D1, B, E); the legacy imports (tables_legacy with scipy.sparse, 8 MB); B: the
  gene_dd buffer 180 B per row (119-121 B on the fixture, 161 B at D 1,132) plus 80 B per row while a row group is
  written, the legacy drug_effects buffer at the kept rows per gene, line_effects 260 B, drug_line_top 120 B per row;
  E: the gene columns, the drug-dose row block, the GMT members, the genes table (2,500 B per gene; `bench/genes_mem.py`
  measured 2,401 B per gene at G 62,713 through the write) and the small tables.
- Measured after the fix (`TAHOEMAP_TEST_CHUNKS=min`):
  - fixture (G 1,208): peak 196 MB, need 0.172 GB (peak phase B);
  - `tests/test_scale.py --stages tables` at 2,500 and 4,000 genes (precheck of 35 GB free disk lowered by a wrapper,
    `scripts/scale_run.py`; code snapshot of HEAD): see the acceptance list below;
  - phase B bench at real D (G 520, chunk 1): peak 0.205 GB from base 0.114 (+0.091 GB; was +0.188 / +0.231) against
    0.239 GB of B holds at those dims;
  - D1 bench at real D and G: `flag_neighbour` +0.160 GB (was +0.226), `flag_dd_gene` +0.138 GB; D1 holds 0.362 GB;
  - `need(REAL_DIMS)` 0.427 GB, peak phase E (A 0.164, B0 0.236, C 0.336, D1 0.362, B 0.307, E 0.427); the projected
    chunk-1 peaks at real width (B about 0.31, D1 about 0.36, E about 0.43 GB) are within 1.10 x 0.427 + 0.10 =
    0.570 GB, and 0.427 <= 3 x peak + 0.5.
- Disk constants (needed for test_scale's disk rule, which failed before this step: 0.074 GB written against 0.107 at
  4,000 genes): bytes per row measured with the new encoding on the fixture and at 4,006 genes: gene_dd 56 (54.4 /
  55.2), line_effects 27 (27.0 / 23.0), legacy drug_effects 60 (61.0 / 41.3), genes 240 per gene, wells 240 per well,
  well_pairs 2 and dd_pairs 4 per well pair, drug_line_response 70 per (drug-dose, line), README 100 kB. Disk at
  REAL_DIMS 5.18 GB (was 6.54).
- Check that would have caught it: `test_tables_rules::phase_memory` runs the stage alone at chunk 1 under tracemalloc
  and compares each phase's traced peak with its holds without `runtime` (+2 MB). On the delivered code: A 1.8 MB vs
  0.1, D1 16.5 MB vs 0.7, B 64.7 MB vs 27.9 -> FAIL; fixed: A 1.8 vs 1.0, B0 2.9 vs 1.8, C 18.1 vs 29.0, D1 23.3 vs
  24.6, B 27.4 vs 32.0, E 15.6 vs 20.3 -> PASS. And test_scale at two sizes, as the review asked.

### TABLES-R2 - fixed

- Twins declared with `_tw(...)` in `schema_parts/tables.py` and computed from the unscaled arrays in `tables.py`:
  - line_effects: `best_{up,down}_unscaled_dd`, `_unscaled_n_tied`, `_unscaled_z`, chosen on DDL_z_unscaled among the
    unscaled line calls;
  - drugdoses: `top_{up,down}_z_unscaled` and `top_{up,down}_lfc_W0` (twins at the chosen columns), and the lists
    chosen on call_unscaled / z_unscaled: `top_{up,down}_unscaled_cols`, `_unscaled_z`, `_unscaled_n_tied_beyond`;
  - drugs: `max_called_unscaled`, `best_dd_unscaled`, `best_dd_unscaled_n_tied`, `n_doses_active_unscaled`,
    `lowest_active_dose_index_unscaled` (one `_dose_summary` rule for both);
  - drug_line_top: `n_cells_passing_unscaled`;
  - gene_dd: `lines_up_keys_unscaled`, `lines_down_keys_unscaled` (ListArrays, spec 2.2).
- Check that would have caught it: `test_tables_rules::unscaled_twins`: (a) every value chosen on or counted from a
  corrected value has a twin column by the schema's naming rule; (b) each twin recomputed from the unscaled arrays
  (line_effects all rows, gene_dd a 4,000-row sample, drug_line_top, drugdoses through `keys.top_k`, drugs through
  `_dose_summary`). On the fixture the twins differ from the scaled values where the review found it: line_effects
  best dd 907 rows up / 682 down, gene_dd unscaled key lists 32,309 rows, drug_line_top n_cells 1,610 rows, drugdoses
  first top gene 43 dds, drugs max_called 94 drugs; every recomputation equal: PASS.
- The rows of drug_line_top are still the top cells by the scaled z (their twin is the count); the delivery lists it.

### TABLES-R3 - fixed

- `run()` no longer reads `ctx.pipeline_ok`. `tables_state(out)` returns '' when `tables/info.json` exists and
  `stages/tables.json` is of this VERSION and CONTRACT with every recorded input's finish time equal to that input's
  current stamp; otherwise its reason, and only the checks that read the OUT are SKIP with it. The toy checks
  (`stage_gate`, `calibration`, `top_k_cells`, `best_ties`, `nb_toy`, `flags_registry_part`) always run.
- Check that would have caught it: `test_tables_rules::stage_gate` (toy OUT with stamps: finished -> ''; no
  info.json, an older version, a stale input stamp -> a reason): PASS. In this step's `run_tests.py --seed 0` the
  pipeline still stops at the explorer stage and the tables checks run (acceptance list below).

### TABLES-R4 - not a problem in tables (core's label is not label-free); request `tables--6` to core

- The tables label keeps core's key symbol, which for a token with several symbols is the `;`-joined set
  (`SYNTH0955;SYNTH0955B`); core's legacy genes.csv takes `_first(symbol)`, the first part in code-point order. That
  choice depends on label text (A6): with the harness's own maps (`tests/relabel_synthetic.py`, seed 0) SYNTH0955 ->
  SNS4 and SYNTH0955B -> SKM2 under N (SYNTH0178 / SYNTH0172 under K), so the first part becomes the relabelled
  SYNTH0955B, and a GMT member written with core's label would DIFF under N and K after mapping; the joined label maps
  to the same set in every variant (its order inside the cell is the harness's open `tables--2`). Reading core's
  label would therefore break invariance; the review's alternative is taken: request `tables--6` asks core to build
  the legacy genes.csv label from the full key symbol, so one rule holds in both files.
- Check: `test_tables_rules::label_rule` recomputes genes.label by spec 2.6 from the key table (1,208 tokens, 0
  differ) and compares it with core's genes.csv label: 0 of 1,207 single-symbol tokens differ; the one several-symbol
  token is listed (col 182, 'SYNTH0955;SYNTH0955B', core 'SYNTH0955'): PASS.

### Acceptance after the fixes (HEAD 0e947577 for the code; delivery section 7)

- `tests/test_tables_rules.py --seed 0` fresh: 29 PASS, 0 FAIL, 0 SKIP (233 s).
- `tests/run_tests.py --seed 0`: 139 PASS, 6 FAIL, 261 SKIP, 16 LEGACY, 2 RETIRED (983 s); the pipeline still stops at
  the legacy explorer (`tables--1`) and the 29 tables checks run and PASS (the delivered run SKIPped them: R3). The
  other FAILs are those of the delivery (explorer_command_line and deprecated_unused as on `finalized`;
  schema_complete and lists_off_on from the stopped explorer; legacy_and_converted, `tables--3`).
- `tests/test_contract.py --static`: PASS 17, FAIL 1 (deprecated_unused: core's names), LEGACY 11, as delivered.
- Invariance: R, D, S, X, chunks:min, chunks:7 PASS; N and K FAIL (1 DIFF, the GMT line of `tables--2`); P FAIL (3
  DIFF, `tables--4`), as delivered; every new twin unit SAME.
- Inert: blank, extreme, min_cells PASS; random:1 FAIL (1 DIFF, `tables--5`), as delivered.
- `test_scale --stages tables` (chunks min): 2,500 genes peak 0.213 GB / need 0.173 GB, disk 0.043 / 0.049 GB PASS;
  4,000 genes 0.220 / 0.175 GB, 0.074 / 0.078 GB PASS (the d5_tokens block FAILs on a harness mapping, `tables--7`).
