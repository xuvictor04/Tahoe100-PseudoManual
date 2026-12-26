# xref (round 5) build notes

Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/xref (branch obj/xref from finalized c9f98272); work folder
/tmp/claude-0/s/755430931814/scratchpad/work/xref (data_seed0, out0 base OUT up to graph, logs/, scripts/).

## Done (by spec item)
- 4.1 data/gene_set_lists.json (unions equal e1e107c S_GENES 44 / G2M_GENES 56); 1.3 `_suite_list` key and
  `name_patterns` in control_sets.json, `_suite_list` in drug_classes.json.
- 8.2 schema_parts/xref.py (axes xmodule, dt_test; entities; FileSpecs 4.3/5.6; params 3.3; XREF_PARTS, XREF_USES,
  LABEL_RULES, LEGACY_MODULES, FLAG_UNIT_WRITERS, SOURCE_IDENTIFIERS); schema.check_records() == [].
- 7.2 data/flags/xref.json (30 entries); flags.problems() == [].
- 6.1/6.3 mechanisms.py converted (target_text_split, drug_name_keys, suite_rules, suite_classes, DEPRECATED +
  __getattr__); mechanisms_legacy.py (e1e107c copy, imports SALT_WORDS etc. from reference, normcase cache keys).
- 3.1 tahoemap/xref.py (parts_requested, run_stage, need), xref_parts/__init__.py (info helpers).
- 4 xref_parts/effects.py: runs on out0 (2 modules; 22 with suite lists), cc fit solved 1222/1222.
- 5 xref_parts/crossref.py: runs on out0 (75,735 gene pairs; 102 classes / 204 tests; 137 / 274 with suite lists).

## Decisions / deviations
- manifest moved to xref/effects/tahoe_pseudobulk_de_manifest.json (path overlap with tahoe_pseudobulk_de/*).
- row_rule "xref" also on drug_target_classes and drug_target_comparisons (K/N variants change target text).
- suite_drug_classes route -1 = not_members note row (class the drug is not in by a rule); route 3 rows are
  compared only (not memberships): memberships = routes 0-2.
- 4.1 gives 22 modules with suite lists (2 + 19 sets + PROTEASOME pattern); 10.3 says 21. Followed 4.1.
- pseudogene rules 1/3 gated on HGNC locus_type 'pseudogene' (as e1e107c); the e1e107c "two pseudogenes of one
  parent" pairs are not in the spec rules (codes 0, 1, 3) and are not written.
- N < 2: log10_p NaN, j_best/m_best/m_tied 0.
- cli remembers --xref-parts between runs (OUT/run options): pass --xref-parts explicitly in runs.

## Left
surface_parts/xref.py, docs/xref.md, docs/flags/xref.md, tests/test_xref.py, tests/retire/xref.txt (delete
tests/test_mechanisms.py), tests/synth_plants/xref.py, requests xref--2/3/final, acceptance runs, delivery.
