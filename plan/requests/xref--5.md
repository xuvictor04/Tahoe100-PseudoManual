FROM: xref
TARGET FILE: tahoemap/schema_parts/reference.py (`TARGETS`, the FileSpec of reference/chembl_drug_targets.parquet)
OWNER PACKAGE: reference
STATUS: applied in amend-r5
ROUND: 5
ITEM: contract 5.6.3 (RULE: a unit whose FileSpec column names the label rule it depends on), 5.7 (K and N:
  "reference, xref: SAME except RULE units"); 50-reference-xref 2.5 (chembl_drug_targets: every record of every
  candidate parent of a drug, the parent chosen by the name rules)
CHANGE: the record-content columns of `chembl_drug_targets.parquet` (`mec_id`, `moa_text`, `action_type`,
  `target_chembl_id`, `target_pref_name`, `target_type`, `target_organism`, `human`, `accessions`,
  `direct_interaction`, `binding_site`, `refs`, `n_refs`) carry no label rule, while the record a key
  (drug_rank, record) holds is the record of the candidate parent found by the drug-name rules (the columns `record`,
  `parent_chembl_id`, `parent_chosen` already carry `_DRUG_NAME_RULES`, and the table `row_rule` R_CHEMBL covers rows
  on one side only). When a drug's label is '<another drug's label> (citrate)' (the xref bracket_pair plant of the
  shared fixture, obj/xref `tests/synth_plants/xref.py`; such pairs exist in Tahoe's drug list), the bracket and salt
  rules lead to the other drug's ChEMBL parent; in variant K the permuted label leads to a third drug's parent, so the
  same key holds another record. Measured: `test_invariance.py --to xref --variants K` (seed 0, fixture with the
  xref plants): 6 DIFF units in `reference/chembl_drug_targets.parquet`, each "1 of 116 rows differ; first: (21, 1)"
  (moa_text 'Serine-protein kinase ATR inhibitor' vs 'Somatostatin receptor 5 agonist'; action_type, target_chembl_id,
  target_pref_name, accessions, refs). Change: give these columns `label_rule=_DRUG_NAME_RULES` (as `record`), so a
  difference is RULE in N and K; R, P, D, S, chunks unchanged.
TEST: `python3 tests/test_invariance.py --to reference --variants N,K` on the seed-0 fixture with the xref plants:
  `Report.ok()`, these units SAME or RULE.
ANSWER: amend-r5: tahoemap/schema_parts/reference.py: helper `_rec` (an xref Col with `label_rule=_DRUG_NAME_RULES`)
  for the 13 record-content columns of `TARGETS` (mec_id, moa_text, action_type, target_chembl_id, target_pref_name,
  target_type, target_organism, human, accessions, direct_interaction, binding_site, refs, n_refs); target_symbols /
  target_cols keep their HGNC rules. Check: plan/deliveries/amendments.md, amend-r5.
