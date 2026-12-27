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
