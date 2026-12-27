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
