# Independent review: validate-genotype (round 6)

Reviewed: branch `obj/validate-genotype`, head 29926ff6 (code identical to 2e31df22, the commit of the delivery's
final run_tests). Read: plan/brief.md, plan/spec/read/validate-genotype.md (Parts A-C), contract 1, 8, 9, the delivery
and the diff `finalized...obj/validate-genotype`. All runs with `TAHOEMAP_TEST_MEMORY_GB=6` on the shared machine
(load 5-6 from the other builder). Scripts: the review work folder (`scripts/` under it, not kept).

What was checked and found in order (no finding):
- Recomputed from the inputs with independent code on the seed-0 fixture output (W/rt2/out_seed0, copied):
  `sets.parquet` (n_tokens, n_in_space, mean_cos, median_cos of both lists), `set_dd_mean_z` (max abs diff 4.7e-7
  against a nanmean over DD_z columns), `dd_up` (same 5 drug-doses), `enrichment.parquet` (overlap, n_unit,
  log10_p by scipy hypergeom, expected: 4 of 4 rows equal), `unit_list_tests.parquet` (n, mean_T, auroc_T, log10_p
  against scipy `mannwhitneyu(method="asymptotic", use_continuity=False)`: 3 of 3 rows equal), `records.parquet`
  (multiset of the 234 metadata rows equal, verbatim), all 599 `definitions` rows (alt and cmp sets of every kind
  recomputed from the records: equal) and their order (the label-free key of 3.4), 224 definition units = 224
  distinct (alt, cmp) pairs, `organ_groups` hypergeometric rows, `organ_dd` Mann-Whitney rows.
- Determinism: `xref --xref-parts genotype --redo` rerun on a copy of the fixture: 102 files under `xref/genotype/`
  bit-identical to the delivery's run; peak RSS 301 MB against `need_part` 0.557 GB at fixture dims.
- A5 scan (`common.banned_hits`) of every owned .py, the registry part, `docs/validation.md`,
  `docs/flags/validate-genotype.md` and every text unit of `validation/` (with and without `--with-suite-lists`):
  hits only in the e1e107c legacy-unit headers and source column names (RX-C3 identifiers) and one Tahoe class text
  ("activator/agonist") inside an `Xref` column of the report. Python lines <= 120 in every owned .py.
- A3: every flag function writes only flag / flag_tally / flag_record units; `n_alt_heavy` / `n_cmp_heavy` are
  flag_record; thresholds are read only in the five FLAG_FUNCTIONS. A6: seeds from literals and sizes; orders by
  keys and digests with tie columns. AI-compiled lists (control_sets, drug_classes, hotspots, line rules) are read
  only with `--with-suite-lists`.

- The package's own tests rerun by the reviewer on the copied fixture output: `test_validate_rules.py` 30 PASS (two
  checks first failed only because the reviewer's xref rerun had removed the validate stamp; PASS after `validate`
  was rerun), `test_xref_genotype.py` 14 PASS, 1 FAIL `planted_genotype` (the rule-caused failure the delivery
  describes: own-arrangement p floor log10(1/201) = -2.30 at the planted drug-doses, |T| ranks 1 and 2).

## Findings

### VG-R1 (major): `arm_gene_list_cos` holds every row in memory; need() and disk_need are far below the real size
- File and line: `tahoemap/validate.py:953-1007` (`arm_gene_list_cos`), `tahoemap/validate.py:2277` (phase "R arm
  tokens"), `:2286-2291` (`X_b = 50 * G * 24`, disk entry `X_b // 4`, X_rows never counted).
- Rule: contract 3.1.5 / brief section 4 (mem_need counted from the arrays held at once; disk_need honest), spec 2.9
  ("Rows of all arms are sorted by (col, vlist) through column temporaries `validation/_tmp/arm_gene_list_cos/` ...
  counted in tmp_bytes") and 4 (X_rows counted from the inputs). Not implemented and not listed as a deviation (the
  delivery's section 7 says "temporaries: none").
- Problem: one pandas DataFrame is built per (arm unit, overlapping list), all of them are kept in `frames`, then
  concatenated and sorted (two more copies). The row count is sum over arm units of n_u x (lists overlapping the unit),
  which at real size is tens of millions.
- Check: `scripts/arm_scale.py` calls `validate.arm_gene_list_cos` on synthetic inputs (unit vectors, modules with
  lognormal sizes, 2/3 with opposite arms; lists with lognormal sizes, mean about 37 tokens, drawn from 20,000
  annotated tokens: 149,052 memberships, the spec's nnz ~1.6e5):
  - quarter size (G 15,678, S 1,025, M 59, n_v 10,000): 2,827,033 rows, +415 MB RSS, 16 s;
  - real size (G 62,713, S 4,100, M 235, n_v 40,000): 20,796,312 rows, +2,661 MB RSS, 87 s, parquet 319 MB.
  need() at REAL_DIMS: validate memory 0.309 GB in total (phase R 0.065-0.081 GB); disk entry of the file 0.019 GB,
  bound 0.075 GB. Memory is under-reported about 9x, the file's disk about 17x (4x against the bound).
- Fix: implement 2.9 as specified: per arm unit compute the rows with array operations (no DataFrame per list),
  append them to column temporaries under `validation/_tmp/arm_gene_list_cos/` (`common.open_array` / block writer,
  closed after each unit, deleted in `finally`, `temporaries_left` on failure); sort with an int64 key
  `col * S + vlist` (argsort, 16 B per row; or a k-way merge of per-unit sorted runs) and write row groups from the
  memory-mapped columns. In need(): count X_rows from the inputs (Mu^T Mt non-zeros per unit times n_u, the same
  sparse product as enrichment), hold = sort key + order + one unit's block, disk = X_rows x 16 (measured 15.3 B per
  row compressed; or the raw 27 B), `tmp:validation/_tmp/arm_gene_list_cos` = X_rows x 27. Rerun the two sizes above
  and record peak <= 1.10 x mem_need + 0.10 GB.

### VG-R2 (major): the genotype part needs hours, not minutes, at real size; the delivery's extrapolation drops the gene factor
- File and line: `tahoemap/xref_parts/genotype.py:629-680` (`_run_tests`: two `comparisons.test_groups` calls per
  block over every gene); `plan/deliveries/validate-genotype.md` section 7 ("2.459 min / 284 units = 0.0087 min;
  extrapolated to U_g = 460 at REAL_DIMS that is 4.0 min of arrangement work").
- Rule: spec 4.3 and 8.3 step 7 (VALIDATE-GENOTYPE-N06: per-unit minutes x U_g(REAL) <= 60 minutes on the test
  machine); delivery numbers must be honest.
- Problem: a unit's cost is proportional to the targets tested (every gene for response and baseline) times the
  arrangements (PERMS + 1 = 201 when C(n, k) > 201, which holds for nearly every unit with 50 lines). The fixture
  has G = 1,222; real G is 62,713 (51x). The per-unit figure of the delivery also averages over 124 untestable and
  80 exact-enumeration units.
- Check (`scripts/time_tg.py`, `scripts/time_unit.py` on the fixture output, shared machine, load 5-6):
  - one `test_groups` call, response + baseline, unit 9 vs 9 lines (Monte Carlo): targets 100 / 305 / 611 / 900 /
    1,222 -> 0.145 / 0.473 / 0.579 / 0.726 / 1.421 s (linear in targets beside a fixed load cost);
  - one Monte Carlo unit, both calls (plain, organ-stratified), four kinds: 2.15 s (3 vs 10 lines), 1.75 s (5 vs 13),
    1.87 s (3 vs 15); 80 of the 160 testable units are Monte Carlo at L 18.
  - Extrapolation: about 2 s x 51.3 (G) = about 100 s per unit, x 460 units = about 13 h on this machine (half that
    unloaded), before the L factor (50 vs 18 lines per arrangement) and the per-call reload of the comparisons
    arrays (2 x 58 calls, 0.946 GB each at REAL_DIMS). The N06 bound (60 min) is missed by an order of magnitude.
- Fix: (1) correct delivery section 7 with the per-(unit, target, arrangement) cost and the real-size estimate, and
  record N06 as not met (or met only with the measures below); (2) run the unit blocks in parallel processes
  (`--workers`; the seeds depend only on the call kind and side sizes, so the values do not depend on the block
  composition) and apply request `validate-genotype--7` (comparisons context loaded once per run); (3) measure the
  per-unit time on a wider tile (for example G 12,220, as the comparisons review did) and extrapolate from there;
  (4) if the bound still cannot be met, file a spec request (the cost is set by testing every unit on every gene
  with PERMS arrangements twice) instead of reporting PASS.

### VG-R3 (major): the other phase holds of validate and genotype are under-counted; mem_need fails the scale rule even after VG-R1
- File and line: `tahoemap/validate.py:2276` (E), `:2279` (U), `:2266-2280` (no imported-modules hold);
  `tahoemap/xref_parts/genotype.py:1260` (Q families).
- Rule: contract 3.1.5 (holds at once, BH copies included); 8.3 step 7 (peak <= 1.10 x mem_need + 0.10 GB).
- Check (synthetic inputs at REAL_DIMS, the stage functions called directly; `scripts/ult_scale.py`,
  `enr_scale.py`, `q_scale.py`):
  - `unit_list_tests` (U_g 460, S 4,100, G 62,713): +379 MB RSS against phase U 0.229 GB (it holds 3 suffixes x 7
    arrays of U_g x S in float64 / int64: 317 MB, plus the BH copies);
  - `enrichment` (A 549, S 4,100): +215 MB against phase E 0.063 GB;
  - genotype `_q_families` (U_g 460, G 62,713): +1,142 MB against phase Q 0.602 GB (P float32 load, P float64, Q,
    Qu and the family copy are held together); below phase T (2.34 GB), so the part's total stands today, but not
    once request `validate-genotype--7` lowers T.
  - Whole stage on the fixture: `validate` peak RSS 258 MB against mem_need 0.082 GB (INTERPRETER_GB 0.08 + 0.002):
    the imported modules (pandas, pyarrow, scipy) are not counted; comparisons added a `modules imported` hold for
    the same reason (comparisons deviation 8).
  With VG-R1 fixed, validate's peak at real size would be about 0.17 GB (imports) + 0.38 GB (phase U) = 0.55 GB
  against mem_need 0.31 GB: bound 1.10 x 0.31 + 0.10 = 0.44 GB, FAIL.
- Fix: recount the holds from the arrays the code keeps: U = 3 x U_g x S x (4 x 8 + 3 x 8) + BH copies (or compute,
  write and free one suffix at a time with int32 counts, which also lowers the peak); E = A x S x (8 + 8 + 8 + 16)
  plus the row frames; genotype Q = U_g x G x (4 + 8 + 8 + 8) + U_d x G x (8 + 16); add a `modules imported` hold as
  comparisons did. Then run `test_scale.py --stages validate,xref --xref-parts genotype` (item 6, DEFERRED in the
  delivery) or the synthetic calls above at two sizes and record measured vs mem_need per phase.

### VG-R4 (minor): pseudo units can never be `accepted`; the delivery's claim that they can at real size is not borne out
- File and line: `tahoemap/xref_parts/genotype.py:513-576` (`pseudo_units`); delivery section 9 D7 ("at real size
  (50 lines) draws below the cut exist") and 10b.
- Rule: honest delivery; spec 3.5 (PSEUDO_PHI 0.3 against every testable definition unit).
- Check (`scripts/pseudo_sim.py`: 50 lines, 47 recorded, 300 genes with Zipf-distributed line counts plus value
  sub-definitions; `genotype.pseudo_units` called directly): 270 and 280 testable units, 0 of 60 pseudo units
  accepted, smallest max_abs_phi 0.476 / 0.475. A draw whose alt side shares one line with any definition unit of 2
  alt lines has phi = (1 x 44 - 1 x 1) / sqrt(2 x 45 x 2 x 45) = 0.478 > 0.3, and with many 2-line units every draw
  does.
- Fix: correct D7 and 10b (accepted is False for every pseudo unit whenever a 2-line definition unit exists, at
  fixture and real size); report the distribution of max_abs_phi in the delivery; file a spec question to the plan
  owner if a usable acceptance rule is wanted (for example phi only against units with both sides >= PSEUDO_CSET_SIDE).
  No number changes.

### VG-R5 (minor): report section 9 truncates the comparisons record with an ellipsis and leaves out comparisons/info.json
- File and line: `tahoemap/validate.py:2207-2212`, `_short_json` `:2236-2239`.
- Rule: A4 (a cut shows "k of N" and the full list elsewhere); spec 2.15 item 9 (numbers of
  `comparisons/controls.json` and `comparisons/info.json`).
- Check: `validation/report.md` lines "- control_targets: {...}…" and "- random_sets: {...}…" end at 399 characters
  with U+2026, without a k-of-N line; the `comparisons/info.json` counts are absent (the delivery lists this as a
  known limit, 10b).
- Fix: print the numbers as a table (key path, value) of every leaf of the two records (they are small), or the first
  rows with `common.k_of_n(k, n, "comparisons/controls.json")`; add the `sets`, `families`, `level`, `level_dd`
  counts of `comparisons/info.json` to the report and to `metrics.json["comparisons"]`.

### VG-R6 (minor): delivery numbers that do not match the outputs
- File and line: `plan/deliveries/validate-genotype.md` section 5 ("224 definition units (160 testable)"), section 7
  (see VG-R2).
- Check: `xref/genotype/units.parquet` of the fixture: 224 definition units of which 100 testable, plus 60 pseudo
  units (all testable): 160 testable units in all (the report says "definition units: 224, testable 100").
- Fix: "224 definition units (100 testable) + 60 pseudo units (60 testable)".

### VG-R7 (minor): need() hides errors behind `except Exception`
- File and line: `tahoemap/xref_parts/genotype.py:1219-1222` (`_test_groups_gb`: any exception of
  `comparisons.need` returns 0.55 GB), `:1249` (S0 read), `tahoemap/validate.py:2267` (inputs not counted).
- Rule: VALIDATE-REFERENCE-107 ("no try/except Exception ... any other error is raised").
- Problem: a broken `comparisons.need` makes the preflight report 0.55 GB for phase T instead of 2.1 GB, silently.
- Fix: catch only the absence of an input (FileNotFoundError, KeyError for a missing info key) and let other errors
  raise; note the estimate used in `notes`.

## Builder answers (fix step, contract 8.1 step 6)

Fix-step commits on `obj/validate-genotype` after 29926ff6. Measurements: scripts and logs under the builder's work
folder `fix/` (named in `plan/notes/validate-genotype.md`); synthetic inputs are the review's generators (same seeds,
sizes and distributions); `TAHOEMAP_TEST_MEMORY_GB=6`.

### VG-R1 (major): fixed
- Reproduced: the delivered code at real size (review's `arm_scale.py`): 20,796,312 rows, +2,661 MB.
- Fix (`tahoemap/validate.py` `arm_gene_list_cos`, `_ColTemps`, `_arm_unit_rows`, `_arm_top`, `ArmRows`): 2.9 as
  written. Per arm unit and block of its tokens (ARM_BLOCK_ROWS rows) the rows are array operations (Sums =
  Mt[u, lists]^T U[u]; mean = U[u] Sums^T corrected for g in I; max_cos by `np.maximum.reduceat` over the unit's
  float32 Gram columns of each list's members; the halves likewise), appended to the column temporaries
  `validation/_tmp/arm_gene_list_cos/<column>.bin` in (col, vlist) order within the unit. A token belongs to one
  arm unit, so its rows are contiguous there: the file is written in col order by gathering each row group's
  tokens (ARM_GROUP_ROWS rows) through a memory map closed after each read; no frame or sort of all rows. The
  temporaries are removed in `finally`; a file that cannot be removed goes to `info.json temporaries_left`. The
  report's rows (in_list False, mean_cos descending, col, vlist) are kept while computing (REPORT_ROWS rows).
  need(): X_rows, E_rows, A and n_arm are counted from graph/nodes.parquet, graph/modules.parquet,
  embed/gene_unit.npy and the lists (`_count_rows`, the sparse product of the units and the lists); phase R holds the
  unit's Gram, membership and sums and one block (ARM_BLOCK_BYTES per row) or one row group (ARM_GROUP_BYTES per
  row); disk `X_rows x ARM_FILE_ROW_BYTES` (17 B, measured 16.3 at real size and 17.4 at quarter size), bound
  `G x S x 17` when the inputs are not there; `tmp:validation/_tmp/arm_gene_list_cos` = X_rows x 27 (ARM_ROW_BYTES).
- Measured with the same inputs (`fix/scripts/arm_scale2.py`, the modules imported before the base): quarter size
  2,827,033 rows, +75 MB (was +415), 2 s (was 16); real size 20,796,312 rows, +100 MB (was +2,661), 11 s (was 87),
  parquet 332 MB (16.0 B per row), temporaries removed. tracemalloc slope (`arm_slope.py`): 64-70 B per block row,
  62 B per row-group row; by RSS a row group of 262,144 rows costs about 300 B per row (the Arrow table and the
  parquet writer's buffers, which tracemalloc does not see; `arm_scale3.py` with 4,096-262,144 rows per group), so
  ARM_GROUP_BYTES is 300 and phase R's arm part is 0.080 GB at n_arm 1,547; smaller blocks are faster (65,536 rows),
  hence ARM_BLOCK_ROWS 65,536 and ARM_GROUP_ROWS 262,144.
  On the fixture the file has the same 110 rows, keys, in_list, n_annotated, max_cos and half cosines bit for bit;
  mean_cos differs by at most 6e-8 (one float32 step: the sum is taken as U[u] Sums^T instead of over the Gram
  matrix); the report is unchanged.
- Checks: `test_validate_rules::arm_rows_blocks` (blocks of 7 rows and row groups of 11 on synthetic inputs: every
  row equals a direct per-(token, list) computation of 2.9, (col, vlist) strictly ascending, 298 row groups not
  overlapping, temporaries removed, report rows equal, need()'s X_rows / E_rows / units equal the rows written);
  `phase_memory` (traced peak 14.5 / 16.5 MB at 229,812 / 935,200 rows against the 18.4 MB hold: the peak does not
  grow with the rows, which the delivered code fails); `need_counts` (fixture: need() counts 77 units, 4 enrichment
  rows, 110 arm rows = the rows written; tmp entry 2,970 B).

### VG-R2 (major): fixed in the delivery (N06 recorded as not met); spec request filed; parallel blocks not built
- Reproduced: one Monte Carlo unit, both calls, four kinds, every gene a target: 0.79 s at G 1,222 (6 units,
  single-thread BLAS) on this machine.
- Wider tile: the fixture's comparisons arrays tiled 10 x along the genes (G 12,220): 5.80 s per unit (3 units),
  0.475 ms per gene target; lines tripled (L 54): 1.17 x. Profile: 70 % of a call is `comparisons._contrast`
  (targets x K rows x 201 arrangements). Context load: 0.016 s per call at fixture width (request --7's claim that
  the reloads are the part's run time was wrong and is corrected in the request). At REAL_DIMS: 0.475 ms x 62,713 x
  1.17 = about 35 s per unit, x 460 units = about 4.5 h on one CPU of this machine. N06 (60 min) is not met.
- Parallel unit blocks: measured, not built. Four spawned processes with single-thread BLAS ran 8 units in 0.47 x
  the time of one process (2.1 x; 2 processes 1.8 x); threads 1.25-1.38 x. Each process at REAL_DIMS holds
  comparisons' phase E (2.11 GB) plus its block, so `--memory-gb 6` allows 2 processes (about 2.5 h): the bound
  stays out of reach on the test machine, and a process pool brings the Windows process-tree handling the build
  stage has (`stream.run_groups`). Whether to add it, and the bound itself, is a spec decision: request
  `validate-genotype--8` to the plan (options: state the measured bound; parallel blocks with a workers x phase-T
  memory rule; fewer targets; fewer arrangements).
- Delivery section 7 now gives the per-(unit, target) cost, the tile measurements and the REAL_DIMS estimate;
  section 6 records N06 as FAIL (measured extrapolation), not PASS.
- Check: `test_xref_genotype::unit_time_model` (one Monte Carlo unit's two calls at G / 4 and G gene targets on the
  fixture, best of 3: linear in the targets; the detail gives the ms per gene target and the hours for 460 units at
  REAL_DIMS.G; on the loaded machine: 1.73 ms per target, about 13.9 h; the bound itself is the scale run's).

### VG-R3 (major): fixed
- Reproduced (review's scripts at REAL_DIMS): unit_list_tests +379 MB, enrichment +215 MB, `_q_families` +1,142 MB.
- Code: `unit_list_tests` holds the written values only (float32 / int32: mT, aT, p, q per suffix, n, n_other, n_q_lt
  once); the float64 p of one suffix lives until its BH; outputs bit-identical on the fixture. `enrichment` holds
  the overlap matrix as int32 (no float64 dense copy). `run_stage` keeps only set_dd cc_share and mean_lfc after
  sets_table (the two the V4 flag reads). Genotype `_q_families`: Q and log10_q_unit held as float32, a family's
  rows a slice of P when contiguous (no copy), n_q_lt counted on the float64 q (bit-identical counts and arrays:
  101 of 102 genotype files equal on the fixture rerun, info.json run facts only).
- need(): `validate._holds` gives every phase its arrays plus a base held through the stage: `modules imported`
  (comparisons.MODULES_GB, as comparisons), the space (3 G K 4 + node columns), the lists and token matrix, the set_dd
  pair and the list tables; E = A S ENR_CELL_BYTES (40) + E_rows ENR_ROW_BYTES (800, measured); later phases hold the
  enrichment table (E_rows ENR_TABLE_ROW_BYTES); U = U_g S ULT_CELL_BYTES (125, measured) + the T block. Genotype
  need_part: Q = U_g G (8 + 4) + U_d G Q_BH_BYTES (20) + modules; R and O add the modules hold (T already holds
  them through comparisons' phase E). mem_holds names each hold of the peak phase.
- Measured after the fix (real dims, same scripts): unit_list_tests +230 MB (hold 0.236 GB + T block);
  enrichment +207 MB (A 549, 138,047 rows; hold 0.090 + 0.110 GB); `_q_families` +837 MB (hold 0.848 GB). need() at
  REAL_DIMS (estimates): validate 1.052 GB (peak phase E with the estimate E_rows = A S / 4; U 0.750, R 0.534 GB);
  genotype 2.419 GB (T), Q 1.028 GB. Fixture: need() 0.279 GB, the validate stage's peak 239 MB (1.10 x 0.279 + 0.10
  = 0.41 GB).
- Checks: `test_validate_rules::phase_memory` (traced peaks of arm_gene_list_cos, enrichment, unit_list_tests
  within their holds; need() holds the imported modules), `need_formula` (the REAL_DIMS numbers, the tmp entry),
  `test_xref_genotype::q_family_memory` (traced peak 10.5 MB within 1.10 x the 7.55 MB hold + 4 MB; slope 28.7 B
  per unit x gene measured at G 4,000 and 40,000 against the formula's 29.5). The scale run (item 6) stays DEFERRED
  (real-width pipeline); the per-phase measurements above are the two-size check.

### VG-R4 (minor): fixed (delivery corrected); spec question filed
- Reproduced (`pseudo_sim.py`, seeds 0, 1, 2; 50 lines): 270 / 280 / 276 testable units, 0 of 60 accepted each,
  max_abs_phi min 0.476 / 0.475 / 0.375, median 0.478 / 0.477 / 0.477.
- Delivery D7 and 10b now say: `accepted` is False for every pseudo unit whenever the testable 2-4-line definition
  units cover the recorded lines (fixture and real size); phi of a 2-line draw sharing one line with a 2-line unit is
  (R - 4) / (2 (R - 2)) (0.478 at R 47); the distribution is reported. No number changes.
- Check: `test_xref_genotype::pseudo_phi_floor` (the formula against `genotype.phi_vec` for R 8-60; every pseudo
  unit not accepted has max_abs_phi >= PSEUDO_PHI; the simulated counts in its detail). Request
  `validate-genotype--9` asks the plan whether a usable acceptance rule is wanted.

### VG-R5 (minor): fixed
- Reproduced: report lines "- control_targets: {...}…" cut at 399 characters; comparisons/info.json counts absent.
- Fix (`validate.write_report` section 9, `_json_leaves`, `_json_value`, `metrics_record`): section 9 prints every
  leaf of `comparisons/controls.json` and of the records sets, families, level, level_dd of `comparisons/info.json`
  as a (key, JSON value) table, a list being one value, each with a `k of N` line naming the file; no cut.
  `metrics.json` gains `comparisons_info` (the four records; FileSpec keys declared, role statistic).
- Check: `test_validate_rules::report_comparisons_complete` (fixture: 139 leaves, all in section 9 with their
  values, no ellipsis, the two k-of-N lines, metrics comparisons_info equal to the file's records).

### VG-R6 (minor): fixed
- Delivery section 5 now reads "224 definition units (100 testable) + 60 pseudo units (60 testable)" (units.parquet
  of the fixture: 160 testable in all); section 7's time figures follow VG-R2.

### VG-R7 (minor): fixed
- Fix: `genotype._test_groups_gb` has no except: an error of `comparisons.need` propagates, and a need without the
  "E set tests" note raises ValueError (the estimate used is noted); `need_part` and `validate.need` read an input
  only when it exists (a missing one gives the plan value or estimate, noted) and let a read error raise; no
  `except Exception` remains in either need().
- Check: `test_validate_rules::need_raises` (comparisons.need raising RuntimeError propagates; a need without the
  phase note raises; an unreadable graph/nodes.parquet raises in validate.need; a missing input is noted).

### Found during the fix step (not in the review): fixed
- `test_xref::stage_memory` FAILed in run_tests at the delivered head and at the fix-step head; the delivery had it
  as pre-existing on `finalized`, but the cause was this package: `genotype.need_part` listed the part's tables, JSON
  files and flag units under a descriptive disk key that matched no file ("outputs not covered by need()": the
  cset_records, definitions, flag, info and table files of `xref/genotype/`). `validate.need` had the same kind of
  key ("validation/other files"). Fixed (eb42fce6, 2f58d3d2): tables, JSON and flag globs in need_part; the named
  files and csv / json / md globs in need. Rerun standalone: `test_xref::stage_memory` PASS (problems none). Check:
  `test_validate_rules::need_covers_outputs` (fixture: 144 files of `validation/` and `xref/genotype/`, each covered
  by a disk key).
