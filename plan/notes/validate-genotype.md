# Notes: package validate-genotype (round 6)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/validate-genotype (branch obj/validate-genotype, from finalized cd32a368)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/validate-genotype
Clean base worktree for comparisons: /tmp/claude-0/s/755430931814/scratchpad/wt/vg-base (detached finalized)

## Progress log
- 04:20 fresh start (no worktree, branch or bundle). Spec read (reading file 4,828 lines, contract sections).
- 04:25 schema part + flag registry part committed.
- 04:49 validate.py (VERSION 10) and xref_parts/genotype.py (PART_VERSION 1) first versions; genotype part runs
  (2.5 min at fixture width), validate runs (0.1 min).
- 04:57 suite-list run (xref every part + validate --with-suite-lists) on W/o2: 22 lists, 231 pairs, 2 listed pairs,
  0 line-control rows (the 5 suite controls resolve to no drug in the fixture: counts.line_controls_no_drug 5).
- 05:05 surface part (X4, X8, X9, X10, X11), retire file, docs/flags/validate-genotype.md, docs/validation.md,
  requests --2, --3, --5, --6, --final, synth plant declarations, test_validate_rules (29 checks),
  test_xref_genotype (15 checks).
- 05:09 run_tests.py --seed 0 started in W/rt (log W/logs/run_tests.log, results W/rt_results.json).

## Items done (by id)
- Every file of 60-validate-genotype 2 (2.1-2.18) and 3 (3.1-3.9) is written; FileSpecs, axes, entities, params,
  the --truth option record, the genotype XrefPart (order 3), XrefUses and the two LabelRules are in
  tahoemap/schema_parts/validate_genotype.py; the 9 flags of section 6 in tahoemap/data/flags/validate_genotype.json
  (part name "validate-genotype") with docs/flags/validate-genotype.md generated from it.
- A4: no cut, no minimum size; lists of every source; enrichment rows + counts.enrichment_overlap_0 = A x S;
  unit_list_tests = U_g x S; organ tables every organ (k = 0 included).
- A3: flags computed after every number (validate.flag_modules, flag_list_dd, copy_flag_ids, write_flag_columns;
  genotype.flag_lines, flag_units, flag_definitions, write_flag_columns), thresholds read only there.
- A6: keys.label_free_seed("validate.random_pairs" / "validate.null" / "validate.line_control",
  "genotype.pseudo" / "genotype.organ_chi2"); every order by data keys with tie columns.
- D1 twins: set_dd_mean_z_unscaled, set_dd_mean_lfc_w0, set_dd_cc_share_w0, module_classes *_unscaled,
  drug_class_check *_unscaled, line_controls *_unscaled, every genotype test array twin.
- D2: the genotype tables are xref units under xref/genotype/, no arrows, signs as verdicts or grades.

## Decisions
- D-VG1: the validate report FileSpec declares its single Col with role `xref` (the report quotes list, class and
  record texts in `Cross-reference:` lines and `Xref` columns; contract 1.6 does not scan xref units). The suite's
  own words are checked by test_validate_rules::report_marks, which strips those spans before BANNED_WORDS.
- D-VG2: the genotype part's metadata record, inputs_missing and phase_minutes sit under info.json
  `inputs_used` (the xref stage's FileSpec declares the part keys; a new key would need an xref file change).
- D-VG3: modules.csv list columns (top_plus, top_minus, core_lines) are ';'-joined strings (kind csv; key_list=";").
- D-VG4: X10 serves a drug-dose and a line with one section id; the part tells them apart by the calling function
  (request validate-genotype--6 asks surfaces-base for a second id).
- D-VG5: pseudo units are written even when no draw meets both phi cuts (accepted False, max_abs_phi written), as
  3.5 states; on the fixture (18 lines) none is accepted.

## Left
- run_tests.py --seed 0 (running), test_invariance (10 variants), test_inert (7 modes), test_scale, test_contract
  static + output on the fixture, delivery file.

## Commands that pass
- `python3 tests/test_xref_genotype.py --out W/o1`: 14 PASS, 1 SKIP (planted_genotype: the o1 data predates the
  plant declarations).
- `python3 tests/test_validate_rules.py --out W/o1`: 25 PASS, 2 FAIL (report_marks, legacy_units_header_only:
  both fixed afterwards), 2 SKIP (planted_*: same data).
- `python3 tests/test_contract.py --out W/o1 --only schema_complete,twins,keys`: PASS (686 files, 19 TWIN_NAMES).

## Progress log (continued)
- 07:19 `run_tests.py --seed 0` finished (2.2 h under heavy load): 305 PASS, 16 FAIL, 211 SKIP, 13 LEGACY, 3 RETIRED,
  0 RETIRED_PENDING. test_validate_rules 28 PASS / 1 FAIL (report_marks: a return-value bug of the check, fixed),
  test_xref_genotype 14 PASS / 1 FAIL (planted_genotype: rule-caused, see below). Of the other 14 FAILs, 12 are the
  known pre-existing ones (the explorer stops at step D: request tables--1; core--final / contract--final
  deprecated names; test_docs regenerate; test_harness::compare_memory; test_xref::stage_memory) and 2 were stale
  static results (ft_scan, one_definition, imports_resolve were fixed between the run's static phase and its end;
  rerun standalone: PASS / LEGACY only).
- 07:21 fixed from that run: the suite-list wording of 4 column definitions (test_contract::lists_off_on reads a Col
  whose definition names a suite list as "its values come from one" and wants the column empty without the option;
  `sets.source`, `sets.source_code`, `classes.class_source` and `definitions.source` now describe the suite source
  without naming it), `report_marks` returning a list, `row_rule` on the files whose row set follows a label rule
  (enrichment, arm_gene_list_cos: symbol_tokens; classes, module_classes, drug_class_check: xref; line_controls:
  drug_name_keys), the empty-list paths of `enrichment` and `sets_table` (variants R, N and K match no list token:
  the published lists of data/gene_set_lists.json are not relabelled).
- 07:22 the first invariance suite was stopped and restarted (W/inv, log W/logs/invariance2.log): its base ran before
  the parameter renames (MIX_K -> MAP_MIX_K, BYTES_PAIR_ROW -> PAIR_ROW_BYTES, SOURCES -> LIST_SOURCES) and the
  reworded definitions, so every variant showed the same 74 EXTRA info.json parameter keys and the README text
  difference. Rule for the rest of the build: no change under tahoemap/ while a suite runs.
- 07:22 inert suite started (W/inert, log W/logs/inert.log), 7 modes.

## Rule-caused acceptance failure
- `test_xref_genotype::planted_genotype` (spec 8.2): the KRAS codon-12 unit (6 alt lines, exactly the planted lines)
  has the largest and second largest |T| of all 283 drug-doses in `selectivity/` at the two planted drug-doses, but
  its p is at the permutation floor log10(1/(PERMS + 1)) = -2.303 (comparisons' PERMS = 200 over C(14, 6) = 3,003
  arrangements), so the BH q over the definition family (224 units x 283 drug-doses) cannot reach Q_CUT = 0.1
  (log10_q 0.0) and `log10_q_unit` is -0.414. The planted signal is found (rank 1 and 2 of 283); the spec's q
  expectation is unreachable with the landed PERMS at fixture width. Reported as rule-caused, not fixed by tuning.
- 08:21-08:33 the first full invariance and inert runs found real schema problems (variant R: 23 DIFF, 74 EXTRA;
  blank: 74 EXTRA). Fixed, with a self-comparison of the rerun output (compare_outputs mode same, 1,093 SAME,
  0 DIFF, 0 EXTRA):
  - every unit whose value follows a cross-reference match is role `xref` (RX-C5 for the key lists, CV1 for
    variant R): sets `top_module`, `top_module_n_tied`, `dd_up`, `dd_down`, the two `n_tied_beyond`,
    `rank_auroc_cos`, `rank_tie_group`, `rank_tie_size`; modules.csv `best_<c>_vlist` and `best_<c>_n_tied`;
    classes `drugs`; and the `_parts.json` sidecars of enrichment, arm_gene_list_cos and module_classes (their row
    counts and key ranges follow the row set);
  - every JSON leaf of validation/info.json and metrics.json is declared (compare_outputs matches each leaf against
    a declared key path; a json-typed parent does not cover its children, unlike test_contract.json_declared);
  - the genotype part's info record fits the key shapes the xref stage's FileSpec declares (nan counts flattened
    into `counts` as `nan_<unit>`, the metadata paths and the missing inputs as joined strings);
  - the stamp's info holds label-free counts only (`classes` moved to validation/info.json counts);
  - the report declares a second xref span: a whole Markdown table whose first column is an `Xref` column (its rows
    follow the match, so in variant R whole tables appear or vanish).
- 08:33 both suites restarted (logs W/logs/invariance3.log, W/logs/inert2.log) with fresh bases.
- 09:15-09:19 the third invariance run showed variant R at SAME 3214, DIFF 1, XREF_LABEL 309, EXTRA 0: only the
  report text was left. Two causes, both fixed: (a) a section whose source table was empty printed nothing, so the
  cut placeholders shifted the lines (in R the arm x list table and the ChEMBL class source vanish); the report now
  prints a fixed set of blocks, with `k of N` = "0 of 0" and a header-only table where there is nothing, and
  section 1 and 3 iterate over the fixed source lists; (b) the line "Flags: drug-doses by dd-level flag id of
  record" counts flags whose source is xref (the cell-cycle module flag), so it is now also an xref span of the
  report's marks. Checked locally: the base-like and R-like reports now hold 251 xref spans each (before: a
  different count), and a self-comparison of the whole output gives 1,093 SAME, 0 DIFF, 0 EXTRA.
- 09:19 both suites restarted again (logs W/logs/invariance4.log, W/logs/inert3.log).
- 10:07-10:28 fourth suite run: R PASS (SAME 3215, DIFF 0, XREF_LABEL 309); inert blank, random:1, extreme PASS
  (flag units changed 256, 357, 275). N and K FAIL with the same 6-7 units: the `set_dd_*` arrays, whose FileSpecs
  carried no `label_rule`, so an xref unit that differs in N or K was DIFF instead of RULE; the arrays are means
  over the list's matched tokens, and in N and K the symbols the lists are matched by are renamed (the published
  lists of data/gene_set_lists.json are not). Fixed at 10:10 (`_varr(..., rule=_LIST_RULES)`); a label rule changes
  no output, so the suite kept running and N and K are rerun at the end.
- 11:40 inert: 7 PASS, 0 FAIL (every mode; the flag layer changes in each).
- 12:16 invariance (first pass): R, P, D, S, X, chunks:min, chunks:7 PASS; N, K, K:options FAIL. Causes, all
  declarations: the `set_dd_*` arrays had no label rule; the suite drug classes follow `drug_name_keys` (K:options:
  classes, module_classes, drug_class_check, metrics); the suite hotspot definitions follow the gene names, which
  moves a kind-7 definition and the whole unit order (K:options: definitions, units, every test array, organ_groups,
  unit_list_tests). Declared: a new LabelRule `genotype_hotspot_names`, the rule family `_JL = (line_metadata_join,
  genotype_hotspot_names)` on every genotype unit and array, `row_rule` on definitions, units, organ_groups and
  unit_list_tests, `_CLASS_RULES` on the class tables and the metrics class keys, and the list rules on the
  enrichment tie columns.
- 12:59 N PASS (SAME 3311, RULE 207), K PASS (SAME 3319, RULE 197), K:options PASS (SAME 3348, RULE 446). The whole
  invariance acceptance passes.
- 12:59 a final `run_tests.py --seed 0` started in W/rt2 with the current code.
- 14:08 final `run_tests.py --seed 0` (61 min, HEAD 2e31df22, clean tree): 310 PASS, 10 FAIL, 211 SKIP, 15 LEGACY,
  3 RETIRED, 0 RETIRED_PENDING. test_validate_rules 30 PASS, test_xref_genotype 14 PASS + the rule-caused
  planted_genotype. The other 9 FAILs are the pre-existing ones of finalized (explorer step D / tables--1,
  core--final and contract--final deprecated names, test_docs regenerate, test_xref::stage_memory).
- 14:15 delivery written (plan/deliveries/validate-genotype.md, 11 sections).

## Commands that pass (final)
- `python3 tests/test_contract.py --static`: 30 checks, PASS 18, FAIL 1 (deprecated_unused: core--final /
  contract--final, the same on finalized), LEGACY 11 (legacy modules of other packages only).
- `python3 tests/run_tests.py --seed 0`: 310 PASS, 10 FAIL (9 pre-existing, 1 rule-caused), 0 RETIRED_PENDING.
- `python3 tests/test_validate_rules.py`: 30 PASS.
- `python3 tests/test_xref_genotype.py`: 14 PASS, 1 FAIL (planted_genotype, rule-caused).
- `python3 tests/test_invariance.py --to validate --variants R,N,K,P,D,S,X,chunks:min,chunks:7,K:options`: 10 PASS.
- `python3 tests/test_inert.py --to validate --modes blank,random:1,extreme,min_cells,blank:options,random:1:options,extreme:options`: 7 PASS.
- `need()` at REAL_DIMS: validate 0.309 GB memory, 0.951 GB disk (1.181 with the bounds); genotype 2.419 GB memory,
  4.326 GB disk.

## Independent review
- 14:20 review started (head 29926ff6). Scratch: /tmp/claude-0/s/755430931814/scratchpad/review/validate-genotype/.
  Fixture output reused: W/rt2/out_seed0 (code at 2e31df22 = head code). Findings so far: none yet.
- 14:25 findings so far (evidence in review scratch scripts/):
  - MAJOR arm_gene_list_cos at real size: synthetic G 62,713, S 4,100 (149k memberships), M 235, n_v 40k:
    20.8 M rows, +2.66 GB RSS in the arm phase, 319 MB parquet; need() says validate 0.309 GB (phase R 0.065 GB),
    disk entry 0.019 GB (bound 0.075). Quarter size: 2.8 M rows, +415 MB. Spec 2.9 column temporaries
    (validation/_tmp/arm_gene_list_cos, tmp_bytes) not implemented: all rows held as pandas frames, concat, sort.
  - MAJOR genotype time: one Monte Carlo unit (both test_groups calls, 4 kinds) = 1.75-2.15 s at G 1,222, L 18;
    linear in targets; real G 62,713 -> ~100 s/unit x 460 units ~ 12 h (L 50 adds more) vs N06 bound 60 min;
    delivery section 7 extrapolates 4.0 min (ignores the G factor).
- 14:40 more measurements (synthetic, real dims G 62,713, S 4,100, U_g 460): unit_list_tests +379 MB (need U phase
  0.229 GB); enrichment +215 MB (need E 0.063 GB); genotype _q_families +1.14 GB (need Q 0.602 GB; below T 2.34,
  so the part's total holds). Pseudo units: simulated L 50 metadata (about 270 testable units): 0 of 60 accepted,
  min max_abs_phi 0.475 (a size-2 unit sharing one alt line gives phi 0.478 > PSEUDO_PHI 0.3): delivery D7 claim
  "at real size draws below the cut exist" is not borne out. Recomputed from inputs (fixture): sets mean/median cos,
  set_dd_mean_z (max diff 4.7e-7), dd_up, enrichment p and expected, unit_list_tests (scipy Mann-Whitney), records
  verbatim, all 599 definitions and their order, units, organ_groups, organ_dd: all equal. Genotype rerun on a
  copy: 102 files bit-identical; peak RSS 301 MB vs need_part 0.557 GB at fixture dims.
- 14:40 review written: /tmp/claude-0/s/755430931814/scratchpad/review/validate-genotype/review.md (copied below).

#### Findings

##### VG-R1 (major): `arm_gene_list_cos` holds every row in memory; need() and disk_need are far below the real size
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

##### VG-R2 (major): the genotype part needs hours, not minutes, at real size; the delivery's extrapolation drops the gene factor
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

##### VG-R3 (major): the other phase holds of validate and genotype are under-counted; mem_need fails the scale rule even after VG-R1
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

##### VG-R4 (minor): pseudo units can never be `accepted`; the delivery's claim that they can at real size is not borne out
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

##### VG-R5 (minor): report section 9 truncates the comparisons record with an ellipsis and leaves out comparisons/info.json
- File and line: `tahoemap/validate.py:2207-2212`, `_short_json` `:2236-2239`.
- Rule: A4 (a cut shows "k of N" and the full list elsewhere); spec 2.15 item 9 (numbers of
  `comparisons/controls.json` and `comparisons/info.json`).
- Check: `validation/report.md` lines "- control_targets: {...}…" and "- random_sets: {...}…" end at 399 characters
  with U+2026, without a k-of-N line; the `comparisons/info.json` counts are absent (the delivery lists this as a
  known limit, 10b).
- Fix: print the numbers as a table (key path, value) of every leaf of the two records (they are small), or the first
  rows with `common.k_of_n(k, n, "comparisons/controls.json")`; add the `sets`, `families`, `level`, `level_dd`
  counts of `comparisons/info.json` to the report and to `metrics.json["comparisons"]`.

##### VG-R6 (minor): delivery numbers that do not match the outputs
- File and line: `plan/deliveries/validate-genotype.md` section 5 ("224 definition units (160 testable)"), section 7
  (see VG-R2).
- Check: `xref/genotype/units.parquet` of the fixture: 224 definition units of which 100 testable, plus 60 pseudo
  units (all testable): 160 testable units in all (the report says "definition units: 224, testable 100").
- Fix: "224 definition units (100 testable) + 60 pseudo units (60 testable)".

##### VG-R7 (minor): need() hides errors behind `except Exception`
- File and line: `tahoemap/xref_parts/genotype.py:1219-1222` (`_test_groups_gb`: any exception of
  `comparisons.need` returns 0.55 GB), `:1249` (S0 read), `tahoemap/validate.py:2267` (inputs not counted).
- Rule: VALIDATE-REFERENCE-107 ("no try/except Exception ... any other error is raised").
- Problem: a broken `comparisons.need` makes the preflight report 0.55 GB for phase T instead of 2.1 GB, silently.
- Fix: catch only the absence of an input (FileNotFoundError, KeyError for a missing info key) and let other errors
  raise; note the estimate used in `notes`.

## Fix step (review answers)
- 14:40 fix step started (HEAD 29926ff6). Review copied to plan/reviews/validate-genotype.md in the worktree.
  Plan: VG-R7 (narrow except), VG-R1 (arm temporaries + need X_rows), VG-R3 (holds recount, modules hold, U one
  suffix at a time), VG-R5 (report section 9 leaves table, comparisons/info counts), VG-R2 (parallel unit blocks,
  wider-tile timing, delivery 7 correction, spec request), VG-R4 / VG-R6 delivery corrections.
- 15:00 code fixes committed (VG-R1 arm_gene_list_cos through validation/_tmp column temporaries, per-token
  contiguous rows, row groups gathered by col, report top rows kept while computing; VG-R3 need() rewritten with a
  base (modules imported, space, lists, set_dd pair) + phase holds, X_rows / E_rows / A / n_arm counted
  (_count_rows), tmp entry; unit_list_tests holds float32/int32 values (outputs bit-identical); enrichment overlap
  int32; set_dd arrays dropped after sets_table except cc_share / mean_lfc; genotype _q_families Q float32, family
  slice; need_part Q = Ug G 12 + U_d G Q_BH_BYTES + modules; VG-R7 broad excepts removed; VG-R5 report section 9 =
  every leaf of controls.json and comparisons/info.json sets/families/level/level_dd, metrics comparisons_info).
  Measured (W/fix/scripts): arm real size 20,796,312 rows, +141 MB (was +2,661), 29 s (was 87); quarter +100 MB.
  unit_list_tests real +230 MB (was +379); enrichment +207 (was +215; frames dominate, counted ENR_ROW_BYTES);
  _q_families +837 MB (was +1,142). Fixture outputs bit-identical except arm mean_cos (1 ulp) and arm _parts.json
  (one row group). Genotype time: G 12,220 tile (W/tile10) 5.8 s/unit (0.475 ms per target), L x3 tile 1.17x;
  4 spawned processes with single-thread BLAS 2.1x. Real estimate ~35 s/unit x 460 = 4.5 h one CPU: N06 not met.
- 15:05 own tests on the fixture copy W/fx (xref genotype + validate rerun with the fix code; genotype outputs 101 of
  102 files identical, info.json run facts only): test_validate_rules 35 PASS (5 new: arm_rows_blocks, phase_memory,
  need_raises, need_counts, report_comparisons_complete); test_xref_genotype 16 PASS + planted_genotype (rule-caused,
  as before; 2 new: pseudo_phi_floor, q_family_memory). Requests --8 (N06 time bound) and --9 (pseudo acceptance)
  to the plan written; --7's cost claim corrected. docs/validation.md generated sections regenerated.
- 15:04 run_tests --seed 0 started (W/rt3, log W/logs/run_tests3.log, json W/rt3_results.json); 15:10 invariance
  R,N,K,P,chunks:min,K:options started (W/inv2, log W/logs/invariance6.log). No tahoemap/ change while they run.
- 15:14 measured the arm phase by RSS with the final blocks (pyarrow imported first): real size +100 MB, 11 s
  (group rows 262,144 dominate: Arrow and parquet buffers, not seen by tracemalloc) -> ARM_GROUP_BYTES 70 -> 300
  (f06c8914). Suites stopped and restarted on that head: run_tests (W/rt3, log W/logs/run_tests3.log) and invariance
  R,N,K,P,chunks:min,K:options (W/inv2, log W/logs/invariance6.log), 15:15. Review answers written in
  plan/reviews/validate-genotype.md (worktree); delivery sections 1, 2, 5, 7 updated; 6, 8, 9, 10b, review responses
  section still to do (numbers of the suites pending).
- 15:22 test_contract --static: PASS 18, FAIL 1 (deprecated_unused, pre-existing), LEGACY 11 (as before). Inert
  blank,random:1,extreme started (W/inert2, log W/logs/inert4.log); old W/inert, W/inv, W/rt, o1-o3 removed (disk).
  Delivery sections 8, 9 (D7 corrected, D8-D10 new), 10b, 12 (review responses) written; section 6 waits for the
  suites.
- 15:37 added test_xref_genotype::unit_time_model (5eb9eb6b; on the loaded machine 1.73 ms per gene target, about
  13.9 h for 460 units). Suites running: run_tests at its test_contract output phase; invariance and inert bases
  done (12.1 min each, peak 1.14-1.15 GB).
- 16:01 suites so far: invariance R PASS (SAME 3217, XREF_LABEL 309), N PASS (SAME 3313, RULE 207); inert blank PASS
  (SAME 3046, flag units changed 256), random:1 PASS (changed 357); run_tests in its test files phase.
- 16:10 inert (fix-step head) blank / random:1 / extreme: 3 PASS (SAME 3046 / 3015 / 3037, DIFF 0, flag units
  changed 256 / 357 / 275). Invariance K PASS (SAME 3321, RULE 197).
- 16:25 invariance P PASS (SAME 3508), chunks:min PASS (SAME 3520); K:options running; run_tests in test_comparisons.
- 16:45 suites done on the fix-step code: run_tests 318 PASS, 10 FAIL (8 pre-existing; planted_genotype
  rule-caused; test_xref::stage_memory: this package's need_part disk key named no file -> fixed eb42fce6, validate's
  "other files" key likewise 2f58d3d2, check need_covers_outputs 02ad7d63, standalone rerun PASS); invariance R, N,
  K, P, chunks:min, K:options 6 PASS; inert blank, random:1, extreme 3 PASS; final own tests on W/rt3/out_seed0:
  test_validate_rules 36 PASS, test_xref_genotype 17 PASS + planted_genotype. Delivery sections 5, 6, 10, 10a
  updated.
- 16:57 fix step done. Head obj/validate-genotype ce6d9245 (clean tree). Final: test_contract --static PASS 18,
  FAIL 1 (deprecated_unused, pre-existing), LEGACY 11; own tests 36 PASS / 17 PASS + planted_genotype (rule-caused);
  run_tests 318 PASS / 10 FAIL (stage_memory fixed after, rerun PASS); invariance 6 PASS; inert 3 PASS. Every
  review finding answered in plan/reviews/validate-genotype.md (worktree) and delivery section 12. Requests --8, --9
  to the plan. Not done: parallel genotype unit blocks (spec decision, --8); scale run DEFERRED; invariance D, S, X,
  chunks:7 and inert min_cells / options modes not rerun in the fix step. W/fx removed (disk).
