FROM: space
TARGET FILE: tahoemap/embed.py, tahoemap/relations.py, tahoemap/graph.py, tahoemap/space_legacy.py,
  tahoemap/schema_parts/space.py, tahoemap/surface_parts/space.py, tests/retire/space.txt, docs/flags/space.md
OWNER PACKAGE: space
STATUS: open
ROUND: 4
ITEM: contract 7.2 (legacy units and deprecated names end in round 9), 8.3 (standing final request); 30-space 6.3,
  6.4
CHANGE: Applied in the round-9 amendment step, once the last importer of each deprecated name and the last reader of
  the legacy units have landed (validate-genotype, lookups, vault, explorer-export = explorer-app, map, and the legacy
  test blocks of tests/checks.py, tests/test_surfaces.py, tests/test_explorer.py):
  - delete `tahoemap/space_legacy.py`;
  - in `tahoemap/embed.py` delete `DEPRECATED` (capped: validate-genotype; COLUMN_DOCS: explorer-export) and the
    module `__getattr__`; in `tahoemap/relations.py` delete `DEPRECATED` (expressed_mask, read_sharing_pairs,
    read_sharing_source: validate-genotype; SAME_SIGN, SAME_SIGN_NOTE: lookups; NOVEL_COS, NOVEL_FDR: vault; UNITS,
    COLUMN_DOCS: explorer-export) and `__getattr__`; in `tahoemap/graph.py` delete `DEPRECATED` (COLUMN_DOCS,
    FILE_DOCS: explorer-export) and `__getattr__`;
  - delete every legacy unit (Col and FileSpec definitions starting "legacy:" in `tahoemap/schema_parts/space.py`)
    and its writer: embed `included_cols.npy`, `gene_row_mean.npy`, `gene_row_scale.npy`, `broad_components.csv`;
    genes `label`, `included`, `n_sig_drugdoses_clean`, `line_evidence_clean`, `evidence_flagged_only`, the neutral
    `noise_rna`; contexts
    `drug`, `dose`, `cell_line_id`, `cell_name`; drugdoses `drug`, `dose`, `conc`, `flags`, `active_context`; drugs
    `drug`, `dose`, `dd`, `n_sig_genes`, `flags`; drug_similarity `drug`, `dose`, `other_drug`, `other_dose`,
    `other_flags`; components `top_pos_genes`, `top_neg_genes`, `top_pos_drugdoses`, `top_neg_drugdoses`,
    `most_sensitive_lines`; broad_components `fit`, `component`, `variance_pct`, `genes_following`, `removed`,
    `top_pos_drugdoses`, `top_neg_drugdoses`; relations `symbol_a`, `symbol_b`, `evidence`, `reproducible`,
    `lineage_pair`, `alert` and the neutral `locus`, `readthrough_risk`, `distance_bp`, `same_strand`,
    `shared_gene_group`, `shared_pathway`, `string_score`, `novel_candidate` (relations.LEGACY_NEUTRAL); graph
    nodes `symbol`, `arm`; modules `top_plus`, `top_minus`, `drugs_up`, `drugs_down`, `responsive_lines`;
    `module_scores.npy`; the constants LEGACY_TOP_MEMBERS, LEGACY_RESPONSIVE_LINES,
    COMPONENT_TOP_GENES, COMPONENT_TOP_DD, COMPONENT_TOP_LINES, BROAD_TOP_DD with their Params; `LEGACY_MODULES` and
    the legacy-unit writers of `FLAG_UNIT_WRITERS`;
  - in `tahoemap/surface_parts/space.py` keep only reads of non-legacy units (labels through S._add_labels);
  - delete the entries of `tests/retire/space.txt` whose blocks the harness's final request deleted (the file goes
    when it is empty);
  - regenerate `docs/flags/space.md` and the stage READMEs (no legacy unit listed), bump embed `VERSION` to 7,
    relations to 7 and graph to 9 so every OUT is redone.
TEST: `python3 tests/test_contract.py --static` (no LEGACY hit of space_legacy, deprecated_unused PASS for space);
  `python3 tests/run_tests.py --seed 0` PASS with no legacy unit in embed/, relations/, graph/;
  `python3 tests/test_relations_rules.py` PASS (legacy_units is removed with the legacy units); `grep -rn
  "space_legacy" tahoemap tests` finds nothing.
NOTE (amend-r4): embed VERSION is 7 since request space--9 (SVD_ITER 24); the final bump of embed is to 8.
ANSWER:
