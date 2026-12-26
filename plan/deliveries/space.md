# Delivery: space (round 4)

Branch `obj/space` from `finalized` b103f489 (contract, harness, core, surfaces-base, tables and reference landed).
Stages owned: embed (VERSION 6), relations (VERSION 6), graph (VERSION 8), converted (CONTRACT "2.0.0"): schema part
`tahoemap/schema_parts/space.py` (67 FileSpecs, plus 8 flag-file FileSpecs made from the registry part; 57 Params, 5
options, 8 axes, 4 entities), flag registry part `tahoemap/data/flags/space.json` (4 flags), surface part
`tahoemap/surface_parts/space.py` (G7-G10, P3, P6, L7), the legacy names served by `tahoemap/space_legacy.py`
(LEGACY_MODULES) until round 9.

FIX STEP (after the review `plan/reviews/space.md`, findings SP-R1..R5): every finding fixed, each with a check
that FAILs on the delivered tree d2b1c7d8 and PASSes now; answers in the review file, summary in section 12, the
re-runs in section 7 ("After the review fixes"). Since then: zero-read tokens are out of the fit set (2.4.2 by a
reads_total term), graph writes the module arrays through BlockWriters, embed's blocks are transformed in place and
its memory model counts each Krylov step (need at REAL_DIMS 1.019 GB, peak phase P, measured at the real size), the
per-component SVD residual is written, and the full partner list is stated to be embed/gene_unit.npy. The status
below is the delivered one, with the changes noted in sections 7-12.

STATUS SUMMARY (delivered): every item of `plan/spec/read/space.md` is implemented in the owned files.
`test_relations_rules`: 23 of 23 toy checks PASS; on the planted fixture 18 of 20 output checks PASS
(relations_top_all included); every_token FAILs because core writes finite z for the 7 zero-read tokens
(request `space--1`, core), and output_relations FAILs
on one of 14 relations (squared fit-vector norms against squared singular values: relative error 3.6e-4 against the
stated 1e-4 at SVD_ITER 6 on synthetic data; not tuned, rule-caused). The fixture pipeline runs every stage through
the legacy vault and map and stops in the legacy explorer on tables/drug_effects, as on `finalized` (`tables--1`).
Invariance: P, D, S, X, chunks:min, chunks:7 PASS; R, N, K FAIL on one unit (graph/modules `top_plus`: a ';'-joined
symbol inside the '; ' list, harness request `space--2`). Inert: blank, random:1, extreme, min_cells PASS.
`test_contract --static`: only the pre-existing `deprecated_unused` FAIL. Every remaining FAIL is request-caused
(`space--1`, `space--2`, `space--5`, `space--6`, `tables--1`), pre-existing on `finalized`, or the rule-caused norm
check. Scale at real width (G 62,719): embed, relations and graph PASS memory and disk after the memory models
were corrected and graph's maps closed per module; the D5 block after them needs `space--8`. Deviations: section 9.

## 1. Files

All within the owned list of the reading file (Part A); no file of another package is changed.

| Kind | Files |
|---|---|
| changed (5) | `tahoemap/embed.py`, `tahoemap/relations.py`, `tahoemap/graph.py` (converted modules), `tests/test_relations_rules.py` (rewritten, 8.1), `docs/vector-space-and-nodal-map.md` (rewritten from section 7) |
| created (7) | `tahoemap/schema_parts/space.py`, `tahoemap/data/flags/space.json`, `docs/flags/space.md` (= `flags.doc_markdown("space")`), `tests/retire/space.txt`, `tests/synth_plants/space.py`, `tahoemap/space_legacy.py`, `tahoemap/surface_parts/space.py` |
| deleted | none |
| plan files | `plan/deliveries/space.md`, `plan/requests/space--1.md` .. `space--9.md`, `space--final.md`, `plan/reviews/space.md` (the review with the builder's answers); notes in the main checkout `plan/notes/space.md` |

## 2. Audit items (183) and how each was done

One row per entry of the reading file's section 12 (12.1 routed items SPACE-01..119, the items routed from other
audits, 12.9 new items SPACE-N01..N16). "What was done" is the entry's rule (its first sentence; the full text is the
reading file's entry, implemented as written unless section 9 names a deviation); "Where" is the owned file that holds
the rule; "Shown by" names the check (`test_relations_rules::<check>` toy or output checks, contract checks, the
invariance and inert variants).

| Item | Disposition | What was done (the entry's rule, first sentence) | Where | Shown by |
|---|---|---|---|---|
| SPACE-01 | NUMBERS-ONLY | The embed module docstring is replaced by the definitions of 2.4 (inputs, fit set, transform, SVD, projections, similarity, components) with consta... | tahoemap/embed.py; docs/vector-space-and-nodal-map.md | test_contract numeric_clean, identifiers |
| SPACE-02 | SCHEMA | Every embed output has a FileSpec (2.5) with dtype, role and a formula definition; | tahoemap/embed.py; tahoemap/space_legacy.py, tahoemap/schema_parts/space.py | test_contract schema_complete |
| SPACE-03 | NUMBERS-ONLY | Label cells hold labels only (symbol, "drug dose" labels, cell names) in label-role legacy units; | tahoemap/embed.py; tahoemap/relations.py | test_contract numeric_clean, identifiers |
| SPACE-04 | UNCAP | The activity rule chooses the fit set only (2.4.2: rule_pooled or rule_lines, k of N in info.json `fit.*`); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-05 | FLAG | The fit set reads no flag (2.4.2); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| SPACE-06 | FLAG | embed no longer imports `tables.dd_flags_of_record`; | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| SPACE-07 | FIX | `line_z = max(LINE_ACTIVE_Z, tables/info.json["line_z_threshold"])` (2.4.1), read after tables makes the calibration flag- and label-free (TABLES-3... | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules |
| SPACE-08 | FIX | `info.json["fit"]["fit_set_rule"]` = "rule" or "all_dd" with the counts (2.4.2, 2.5.10); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules::fit_set_rule |
| SPACE-09 | UNCAP | Every token is projected: `gene_vectors[g] = t_full(x_g) @ V` for all G (2.4.7); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-10 | LABEL-FREE | No name pattern in embed: `noise_rna` is not written (6.5), no token is left out of the fit, the signatures or the similarities by its symbol (2.4.... | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| SPACE-11 | FLAG | `line_evidence` is computed over every drug-dose (2.4.1); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| SPACE-12 | FIX | `tables/drug_effects.parquet` is not read; | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules |
| SPACE-13 | LABEL-FREE | X rows are tokens in col (gene_key) order, columns contexts in j = dd * L + line order with dd and line in key order (1.1); | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| SPACE-14 | LABEL-FREE | Halves are `keys.compound_halves` (`dds.parquet` column `half`) (1.4, 2.4.2); | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| SPACE-15 | KEEP | Clip +-Z_CLIP (8) and NaN -> 0 stay as the uniform transform (2.4.3); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules planted checks |
| SPACE-16 | UNCAP | Contexts below the finite-count rule are not fitted but are projected (2.4.7); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-17 | KEEP | Row scaling by max(sd, median sd of fit tokens) stays (2.4.3); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules planted checks |
| SPACE-18 | TWIN | The removed components are saved (`broad_components.parquet`, `broad_gene_loading.npy`, `broad_context_loading.npy`, `broad_dd_loading.npy`) and th... | tahoemap/embed.py; tahoemap/graph.py | test_contract twins |
| SPACE-19 | UNCAP | `broad_dd_loading.npy` holds every drug-dose's mean loading (2.4.4); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-20 | FIX | `embed.need` lists the holds per phase at chunk 1, Krylov copies included (2.6). | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules |
| SPACE-21 | FIX | No global `warnings` or `np.errstate` change; | tahoemap/embed.py | test_relations_rules |
| SPACE-22 | FIX | Every memory map is closed with `common.close_memmap` after each slice and before any write, replace or delete (1.5, 1.7). | docs/vector-space-and-nodal-map.md | test_relations_rules |
| SPACE-23 | FIX | `DD_posunc` is not read; | tahoemap/embed.py | test_relations_rules |
| SPACE-24 | KEEP | The call rule stays core's (`DD_call`, defined in core's schema); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules planted checks |
| SPACE-25 | TWIN | `*_unscaled` projections of gene, context, drug-dose and drug vectors and signature cosines (2.4.7-2.4.9); | tahoemap/embed.py; tahoemap/graph.py | test_contract twins |
| SPACE-26 | UNCAP | `line_response_vectors` for every line with >= 1 fit context; | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-30 | UNCAP | `drug_similarity.parquet` holds every ordered pair (D (D - 1) = 1,280,292 rows at REAL_DIMS) (2.5.6). | tahoemap/embed.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-31 | LABEL-FREE | Ranks by cos_pooled desc with ties by `other_dd` (dd key order), marked in `rank_tie_group` (2.4.9, 2.5.6). | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| SPACE-32 | TWIN | Signatures from atlas `DD_z` and `DD_log10_q*` (no tables file); | tahoemap/embed.py; tahoemap/graph.py | test_contract twins |
| SPACE-33 | FIX | Gram matrices D x D accumulated over gene blocks in float64 (2.4.9); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules |
| SPACE-34 | UNCAP | Every context has a vector, so `cos_contexts` exists for every pair (2.4.9). | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-35 | DELETE | The resemblance note, its four columns (resembles_class, resembles_n, resembles_drugdoses, resembles_note), its constants and its info.json entries... | tahoemap/data/flags/space.json; tahoemap/space_legacy.py, tahoemap/schema_parts/space.py | test_contract imports_resolve |
| SPACE-36 | DELETE | Deleted with SPACE-35: no annotation word is read by embed. | tahoemap/embed.py | test_contract imports_resolve |
| SPACE-37 | DELETE | Deleted with SPACE-35: no class name order exists in embed. | tahoemap/embed.py | test_contract imports_resolve |
| SPACE-40 | NUMBERS-ONLY | `fit_status` is not written; | tahoemap/embed.py; tahoemap/data/flags/space.json | test_contract numeric_clean, identifiers |
| SPACE-41 | FLAG + UNCAP | `drugdose_vectors_pc.npy` for every drug-dose (2.4.8); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| SPACE-42 | LABEL-FREE | `drugs.parquet` and `drug_vectors.npy` rows in `drug_rank` (drug key) order (2.5.5). | tahoemap/embed.py; tahoemap/data/flags/space.json | test_invariance R, N, K |
| SPACE-44 | FLAG | The alert texts are deleted; | tahoemap/embed.py; tahoemap/data/flags/space.json | test_relations_rules registry_part; test_inert |
| SPACE-45 | UNCAP | `embed.capped` with a mask argument is removed from the converted module (served to validate by `space_legacy`, 6.3); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-46 | UNCAP | Full rankings `component_gene_rank.npy`, `component_dd_rank.npy`, `component_line_rank.npy` with N in `components.parquet` (`n_genes_ranked`, ...); | tahoemap/embed.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-47 | LABEL-FREE | Stable sorts by (value, key) for every component ranking (2.4.10); | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| SPACE-48 | FIX | `broad_components.csv` through `common.write_csv` (atomic, LF); | docs/vector-space-and-nodal-map.md | test_relations_rules |
| SPACE-49 | NUMBERS-ONLY | info.json holds only the keys of 2.5.10 (numbers, parameters, thresholds, run facts); | tahoemap/embed.py; tahoemap/data/flags/space.json | test_contract numeric_clean, identifiers |
| SPACE-50 | NUMBERS-ONLY | Comments and log lines state counts and rule names ("fit tokens <n> of <G>; | tahoemap/embed.py | test_contract numeric_clean, identifiers |
| SPACE-51 | NUMBERS-ONLY | The relations docstring holds the definitions of 3.4 only. | tahoemap/relations.py; docs/vector-space-and-nodal-map.md | test_contract numeric_clean, identifiers |
| SPACE-52 | NUMBERS-ONLY + SCHEMA | Definitions live in FileSpecs (3.5); | tahoemap/relations.py; tahoemap/space_legacy.py, tahoemap/schema_parts/space.py | test_contract numeric_clean, identifiers |
| SPACE-53 | UNCAP | `of_n` and `n_tied_beyond` per token (3.5.1, 3.5.2); | tahoemap/relations.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-54 | LABEL-FREE | Order by (abs_cos desc, col_b asc); | tahoemap/relations.py; tahoemap/graph.py | test_invariance R, N, K |
| SPACE-55 | FIX | Median and MAD over the n_v - 1 others, self removed by index (3.4.1). | tahoemap/relations.py; tahoemap/graph.py | test_relations_rules |
| SPACE-56 | LABEL-FREE | Half cosines, FDR curve and half_rule_code use embed's half spaces built on `keys.compound_halves` (3.4.4). | tahoemap/relations.py; tahoemap/graph.py | test_relations_rules::half_rule_code |
| SPACE-57 | NUMBERS-ONLY | `same_sign_halves`, `min_abs_half_cos`, `max_abs_half_cos`, `fdr`, `half_rule_code` replace `evidence` and `reproducible`, which remain only as leg... | tahoemap/relations.py; tahoemap/graph.py | test_relations_rules::half_rule_code |
| SPACE-58 | KEEP | The target-decoy sign-concordance curve stays (3.4.4); | tahoemap/relations.py; tahoemap/graph.py | test_relations_rules::fdr_curve |
| SPACE-59 | FIX | `rank_ba`, `z_ba`, `mutual_rank`, `specificity` exact for every row through pass 2 (3.4.3). | tahoemap/relations.py; tahoemap/graph.py | test_relations_rules |
| SPACE-66 | DELETE | `novel_candidate`, the NOVEL_* constants (NOVEL_COS and NOVEL_FDR served by `space_legacy` to vault only), the novel counts and `novel_assessed` /... | tahoemap/relations.py; tahoemap/data/flags/space.json | test_contract imports_resolve |
| SPACE-68 | UNCAP | The population is every token with a finite unit vector (3.4); | tahoemap/relations.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-69 | FLAG | The lineage columns are computed in the flag pass from the core line flags (flag_tally / flag_record roles), and `pair_lines_restricted_jaccard_ge`... | tahoemap/relations.py; tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| SPACE-70 | UNCAP | The null is binned over J in [0, 1] (10 bins) and `lineage_p` is written for every row (3.4.6). | tahoemap/relations.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-71 | LABEL-FREE | The null sample is drawn from the tokens in col order with `label_free_seed("relations.lineage_null", ...)` (3.4.6). | tahoemap/relations.py; tahoemap/graph.py | test_invariance R, N, K |
| SPACE-72 | NUMBERS-ONLY | The lineage text is the registry template of numbers (5); | tahoemap/embed.py | test_contract numeric_clean, identifiers |
| SPACE-73 | FIX | L comes from the line keys; | tahoemap/relations.py; tahoemap/data/flags/space.json | test_relations_rules |
| SPACE-77 | FLAG | Per-row flag ids in `flag_ids`; | tahoemap/relations.py; tahoemap/data/flags/space.json | test_relations_rules registry_part; test_inert |
| SPACE-78 | SCHEMA | info.json counts keyed by half_rule_code and flag id (3.5.4), every key declared in the FileSpec. | tahoemap/relations.py; tahoemap/data/flags/space.json | test_relations_rules::half_rule_code |
| SPACE-79 | NUMBERS-ONLY | Comments and logs state counts and rule codes ("rows <n>; | tahoemap/embed.py | test_contract numeric_clean, identifiers |
| SPACE-80 | FIX | Local `np.errstate`; | tahoemap/embed.py | test_relations_rules |
| SPACE-81 | FIX | `relations.need` (3.6) with chunked tiles (`chunk_size(memory_gb)` over GENE_BLOCK blocks); | tahoemap/relations.py | test_relations_rules |
| SPACE-82 | NUMBERS-ONLY | The graph docstring holds the definitions of 4.4 only. | tahoemap/graph.py; docs/vector-space-and-nodal-map.md | test_contract numeric_clean, identifiers |
| SPACE-83 | SCHEMA | COLUMN_DOCS and FILE_DOCS move to FileSpecs (served as deprecated names, 6.3); | tahoemap/space_legacy.py, tahoemap/schema_parts/space.py; docs/vector-space-and-nodal-map.md | test_contract schema_complete |
| SPACE-84 | FIX | Local `np.errstate`; | tahoemap/embed.py | test_relations_rules |
| SPACE-85 | UNCAP | Every token with a vector is on the maps through its rep's node; | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-86 | KEEP + SCHEMA | The edge rule stays; | tahoemap/graph.py | test_relations_rules::half_rule_code |
| SPACE-87 | LABEL-FREE | Stable order (abs_cos desc, partner rep col asc); | tahoemap/graph.py | test_invariance R, N, K |
| SPACE-88 | LABEL-FREE | Nodes inserted in col order; | tahoemap/graph.py | test_invariance R, N, K |
| SPACE-89 | FIX | One node per gene_key tie group (its rep); | tahoemap/graph.py | test_relations_rules |
| SPACE-90 | KEEP | The refinement rule stays with seeds `label_free_seed("graph.louvain", depth)` and a key-ordered queue (4.4.2). | tahoemap/graph.py | test_relations_rules planted checks |
| SPACE-91 | UNCAP | Every community keeps its number in `nodes.community` and `communities.parquet`; | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-92 | LABEL-FREE | Communities numbered by (tokens desc, smallest member col asc) (4.4.2). | tahoemap/graph.py | test_invariance R, N, K |
| SPACE-93 | KEEP + SCHEMA | `side_code` for every member of every module, `arm_code` by the opposite rule; | tahoemap/graph.py | test_relations_rules planted checks |
| SPACE-94 | FIX | Tie rule: counts, then sum(p), then the smallest-col member with p != 0 (4.4.3). | tahoemap/graph.py | test_relations_rules |
| SPACE-95 | FIX | The t-SNE init vectors get the largest-entry-positive sign rule with ties by col (4.4.5). | tahoemap/graph.py | test_relations_rules |
| SPACE-96 | LABEL-FREE | Spread layouts order groups by module number / (module, arm) key; | tahoemap/graph.py | test_invariance R, N, K |
| SPACE-97 | FLAG | Covariate correlations over every drug-dose with values (4.4.9); | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules registry_part; test_inert |
| SPACE-98 | UNCAP | `graph.capped` is deleted; | tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-99 | UNCAP | `module_pooled_z.npy` (module x dd, dd key order) is the full ranking; | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-100 | UNCAP | Membership is `nodes.module`, `arm_code`, `member_order` for every member; | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-101 | FLAG | No mark in any label string; | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules registry_part; test_inert |
| SPACE-102 | LABEL-FREE | `member_order` by (abs axis_proj desc, col asc) (4.4.3). | tahoemap/graph.py | test_invariance R, N, K |
| SPACE-103 | UNCAP | `module_line_spread.npy` (module x line) for every line; | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-105 | FLAG | `covariate_tag` and `covariate_kinds` are deleted; | tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| SPACE-106 | LABEL-FREE | The permutation null shuffles the covariate in dd key order with a seed from sizes and the covariate index (4.4.9). | tahoemap/graph.py | test_invariance R, N, K |
| SPACE-107 | FIX | Covariates come from core's `atlas/effects/drugdoses.parquet` (D rows, required columns; | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules |
| SPACE-108 | FIX | `graph.need` (4.6); | tahoemap/graph.py | test_relations_rules |
| SPACE-109 | FIX | `module_line_z.npy` float32 (and its twin) replace `module_scores.npy`, which stays as a float16 legacy copy for explorer-export only (4.5.5, SPACE... | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules |
| SPACE-110 | TWIN | `module_line_z_unscaled.npy` and `module_pooled_z_unscaled.npy` (4.4.8). | tahoemap/graph.py | test_contract twins |
| SPACE-111 | KEEP | `edges.sign` and `nodes.degree` stay, defined in the FileSpecs (4.5.1, 4.5.2). | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules planted checks |
| SPACE-112 | KEEP + FIX | Self removed by index; | tahoemap/graph.py | test_relations_rules planted checks |
| SPACE-113 | NUMBERS-ONLY | Logs state counts and rule names ("modules <nm> of <nc> communities; | tahoemap/embed.py | test_contract numeric_clean, identifiers |
| SPACE-114 | SCHEMA | info.json holds parameters, thresholds, counts and run facts only (4.5.6). | tahoemap/graph.py; tahoemap/data/flags/space.json | test_contract schema_complete |
| SPACE-115 | KEEP | Every seed is `keys.label_free_seed` with a literal purpose and sizes (1.4). | tahoemap/embed.py | test_relations_rules planted checks |
| SPACE-117 | FIX | `info.json["library"]` records numpy, scipy, sklearn, networkx, pyarrow, pandas versions; | tahoemap/embed.py | test_relations_rules |
| SPACE-118 | TEST | `tests/test_relations_rules.py` covers the kept rules (8.1); | tahoemap/embed.py | test_relations_rules, test_invariance, test_inert, test_xref |
| CORE-127 | UNCAP | Routed FLAG ("space group decides, k of N"); | tahoemap/data/flags/space.json; tahoemap/space_legacy.py, tahoemap/schema_parts/space.py | test_relations_rules every_token / count_units |
| VALIDATE-REFERENCE-20 | LABEL-FREE | The half spaces validate reads (`embed/gene_unit_half1.npy`, `_half2.npy`) are built on `keys.compound_halves` (1.4, 2.4.6), so validate's half-spa... | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| VAULT-78 | LABEL-FREE | The space includes tokens by numbers only (2.4.2) and projects every token (2.4.7); | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| VAULT-79 | FLAG | The space reads no flag (2.4.2); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| VAULT-101 | LABEL-FREE | relations uses embed's half spaces on `keys.compound_halves` (3.4.4); | tahoemap/relations.py; tahoemap/graph.py | test_invariance R, N, K |
| VAULT-116 | FLAG | The neighbouring-well statistic and flag ids come from tables (20-tables.md F7-F11); | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules registry_part; test_inert |
| VAULT-119 | UNCAP | embed writes every ordered pair of drug-doses (2.5.6) with ties ordered by other_dd and marked; | tahoemap/embed.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| MAP-10 | NUMBERS-ONLY | relations writes `cos_half1`, `cos_half2`, `min_abs_half_cos`, `max_abs_half_cos`, `fdr` and `half_rule_code` (3.5.1); | tahoemap/relations.py; tahoemap/data/flags/space.json | test_relations_rules::half_rule_code |
| MAP-25 | LABEL-FREE | graph writes arm membership by col (`nodes.module`, `arm_code`, `member_order`) and the token's flag ids in `nodes.flag_ids` (4.5.1); | tahoemap/graph.py; tahoemap/data/flags/space.json | test_invariance R, N, K |
| MAP-40 | LABEL-FREE | relations writes `rank` for every row with ties ordered by col_b and marked in `rank_tie_group` (3.4.2); | tahoemap/relations.py; tahoemap/graph.py | test_invariance R, N, K |
| MAP-49 | DELETE | `novel_candidate` is not written (SPACE-66); | tahoemap/data/flags/space.json | test_contract imports_resolve |
| MAP-59 | LABEL-FREE | No token is dropped by name (SPACE-10); | tahoemap/data/flags/space.json | test_invariance R, N, K |
| MAP-63 | FLAG | The space is fitted on the numeric fit set of every drug-dose (2.4.2, no flag); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| MAP-64 | LABEL-FREE | Halves from `keys.compound_halves` (1.4); | tahoemap/embed.py | test_invariance R, N, K |
| MAP-83 | UNCAP | `module_line_spread.npy` holds the value of every line for every module (4.4.8); | tahoemap/graph.py; tahoemap/space_legacy.py, tahoemap/schema_parts/space.py | test_relations_rules every_token / count_units |
| MAP-84 | XREF + NUMBERS-ONLY | graph writes `cov_<c>_r`, `cov_<c>_rho`, `cov_<c>_n_dd` and the flag `module_covariate_abs_r_ge` (by covariate index); | tahoemap/data/flags/space.json | test_relations_rules::covariates |
| MAP-107 | XREF | The resembles note is deleted from embed (SPACE-35); | tahoemap/embed.py | test_contract numeric_tree |
| LOOKUPS-EXPLORER-23 | FLAG | Every token is projected; | tahoemap/data/flags/space.json | test_relations_rules registry_part; test_inert |
| LOOKUPS-EXPLORER-37 | LABEL-FREE | Halves from `keys.compound_halves` (SPACE-14, -56); | tahoemap/embed.py | test_invariance R, N, K |
| LOOKUPS-EXPLORER-39 | UNCAP | relations writes `of_n` and `n_tied_beyond` per token and `--relations-top all` exists (3.1, 3.5.2); | tahoemap/relations.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| LOOKUPS-EXPLORER-43 | FLAG | Routed TWIN. | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| LOOKUPS-EXPLORER-51 | LABEL-FREE | The signatures use every token (2.4.9); | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| LOOKUPS-EXPLORER-116 | NUMBERS-ONLY | relations column definitions are the FileSpec definitions of 3.5.1 (formulas, no reading words); | tahoemap/relations.py; tahoemap/data/flags/space.json | test_contract numeric_clean, identifiers |
| LOOKUPS-EXPLORER-157 | LABEL-FREE | No token is kept out of the space by name; | tahoemap/data/flags/space.json | test_invariance R, N, K |
| LOOKUPS-EXPLORER-182 | FLAG | Routed TWIN. | tahoemap/embed.py; tahoemap/data/flags/space.json | test_relations_rules registry_part; test_inert |
| LOOKUPS-EXPLORER-199 | OPTION-OFF | The resembles note and class are not written by embed (SPACE-35); | tahoemap/data/flags/space.json | test_contract lists_off_on |
| LOOKUPS-EXPLORER-204 | UNCAP | Full rankings `component_gene_rank`, `component_dd_rank`, `component_line_rank` and `line_response_vectors` for every line (2.4.10); | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| REVIEW-DATA-DOCS-104 | XREF | The name-grouped alert (salt form) is not written by embed (6.5); | tahoemap/space_legacy.py, tahoemap/schema_parts/space.py; tahoemap/surface_parts/space.py | test_contract numeric_tree |
| REVIEW-DATA-DOCS-330 | FIX | `docs/vector-space-and-nodal-map.md` opens with the definitions of section 7; | docs/vector-space-and-nodal-map.md | test_relations_rules |
| REVIEW-DATA-DOCS-331 | FIX | The cosine is defined as a number (section 7 items 5, 8); | docs/vector-space-and-nodal-map.md | test_relations_rules |
| REVIEW-DATA-DOCS-332 | FIX | The pathway reading is removed; | docs/vector-space-and-nodal-map.md | test_relations_rules |
| REVIEW-DATA-DOCS-334 | FIX | Expectation words are removed; | docs/vector-space-and-nodal-map.md | test_relations_rules |
| REVIEW-DATA-DOCS-335 | FIX | The probability claim is replaced by the FDR curve's definition (section 7 item 8). | docs/vector-space-and-nodal-map.md | test_relations_rules |
| REVIEW-DATA-DOCS-337 | FIX | The doubt wording is replaced by the half rule code definitions (section 7 item 8). | docs/vector-space-and-nodal-map.md | test_relations_rules |
| REVIEW-DATA-DOCS-338 | XREF | Name rules leave the relations description; | tahoemap/space_legacy.py, tahoemap/schema_parts/space.py | test_contract numeric_tree |
| REVIEW-DATA-DOCS-340 | FIX | The mechanism guess in the drug-dose similarity section is removed; | docs/vector-space-and-nodal-map.md | test_relations_rules |
| REVIEW-DATA-DOCS-341 | XREF | The name join (classes, salt forms) leaves the doc; | docs/vector-space-and-nodal-map.md | test_contract numeric_tree |
| REVIEW-DATA-DOCS-342 | FIX | The mechanism claim about lines is removed; | tahoemap/embed.py | test_relations_rules |
| REVIEW-DATA-DOCS-344 | FIX | The pathway reading of the arrows section is removed with the section (section 7, last paragraph). | docs/vector-space-and-nodal-map.md | test_relations_rules |
| REVIEW-DATA-DOCS-345 | FIX | The interpretive caveats of "Limits" are removed; | tahoemap/data/flags/space.json | test_relations_rules |
| TESTS-36 | TEST | The partner and null-token checks move to `test_relations_rules::planted_partners` and `::null_tokens_quiet`, which pick planted and un-planted tok... | tahoemap/embed.py | test_relations_rules::planted_partners, test_relations_rules::null_tokens_quiet |
| TESTS-38 | KEEP | The one-dose planted set stays reported, not judged, in `checks.py` and in `test_relations_rules::planted_modules`. | tahoemap/embed.py | test_relations_rules::planted_modules |
| TESTS-39 | KEEP | The random pairs check stays in `checks.py` (rng 0); | tahoemap/embed.py | test_relations_rules::random_pairs_flat |
| TESTS-42 | KEEP | Module 0 stays out of the spread measure in `checks.py` and in `spread_layouts`. | tahoemap/embed.py | test_relations_rules::spread_layouts |
| TESTS-54 | FIX | The block is retired to `test_relations_rules::module_dd_lists`: modules hold dd keys and values; | tahoemap/data/flags/space.json | test_relations_rules::module_dd_lists |
| TESTS-68 | NUMBERS-ONLY | Retired to `lineage_planted`, which checks the numbers and the flag (10.1). | tahoemap/data/flags/space.json | test_relations_rules::lineage_planted |
| TESTS-69 | NUMBERS-ONLY | Retired to `count_units` with counts keyed by half_rule_code and flag id (10.1). | tahoemap/data/flags/space.json | test_relations_rules::half_rule_code, test_relations_rules::count_units |
| TESTS-70 | UNCAP | Retired to `similarity_every_pair` (D - 1 rows per drug-dose) (10.1). | tahoemap/embed.py | test_relations_rules::similarity_every_pair |
| TESTS-71 | NUMBERS-ONLY | Retired with TESTS-70: no resemblance note is expected. | tahoemap/embed.py | test_contract numeric_clean, identifiers |
| TESTS-72 | XREF | Retired with TESTS-70: salt grouping is an xref name rule (test_xref). | tahoemap/embed.py | test_xref |
| TESTS-73 | UNCAP | Retired with TESTS-70: `broad_dd_loading.npy` gives every drug-dose's loading; | tahoemap/embed.py | test_relations_rules every_token / count_units |
| TESTS-74 | NUMBERS-ONLY | Retired to `graph_tables`: cov_* r and rho, no tags or kinds (10.1). | tahoemap/embed.py | test_relations_rules::graph_tables |
| TESTS-95 | XREF | The read-sharing tests leave `test_relations_rules.py` (the functions are deprecated aliases for validate only); | tahoemap/space_legacy.py, tahoemap/schema_parts/space.py | test_relations_rules |
| TESTS-96 | NUMBERS-ONLY | `lineage_rule` checks the numbers and the template of numbers. | tahoemap/embed.py | test_relations_rules::lineage_rule |
| TESTS-97 | NUMBERS-ONLY | The relations toy drops novel_candidate and locus alerts; | tahoemap/embed.py | test_contract numeric_clean, identifiers |
| TESTS-98 | XREF | The resembles test is deleted from `test_relations_rules.py`; | tahoemap/embed.py | test_relations_rules |
| TESTS-99 | XREF | The salt-form test is deleted here; | tahoemap/embed.py | test_contract numeric_tree |
| TESTS-100 | UNCAP | `similarity_rule` checks every pair (no top = 5). | tahoemap/embed.py | test_relations_rules::similarity_rule |
| TESTS-101 | NUMBERS-ONLY | `covariates` checks r and rho by covariate name and index; | tahoemap/embed.py | test_relations_rules::covariates |
| TESTS-102 | KEEP | Constant seeds stay in the toy tests, built with `keys.label_free_seed`. | tahoemap/embed.py | test_relations_rules planted checks |
| TESTS-147 | UNCAP | Every pair stored with cos (NaN where undefined) (2.5.6); | tahoemap/embed.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| TESTS-148 | LABEL-FREE | Signatures use every token (2.4.9); | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| TESTS-150 | FIX | graph holds dd keys and values (`top_dd_*`); | tahoemap/embed.py | test_relations_rules |
| TESTS-185 | UNCAP | relations writes `of_n`, `n_rows`, `n_tied_beyond` per token (3.5.2) and `--relations-top all`; | tahoemap/relations.py; tahoemap/data/flags/space.json | test_relations_rules every_token / count_units |
| SPACE-N01 | FIX | Every product over tokens uses fixed GENE_BLOCK (128) tiles summed in block order, so results are bit-identical for every `--memory-gb` and test ch... | tahoemap/embed.py | test_relations_rules |
| SPACE-N02 | FIX | Identical-data tokens (one gene_key tie group) are computed once and copied: vectors, relations rows (weighted medians), nodes and positions (1.3,... | tahoemap/relations.py; tahoemap/graph.py | test_relations_rules |
| SPACE-N03 | FLAG | The lineage numbers (n_lines_a/b, lines_shared, lines_jaccard, lineage_p) are flag consequences: computed in the flag pass from the core line flags... | tahoemap/relations.py; tahoemap/graph.py | test_relations_rules registry_part; test_inert |
| SPACE-N04 | FIX | `module_scores.npy` stays as a float16 legacy copy for explorer-export (`ms[:, dd, :]` reads); | tahoemap/graph.py; tahoemap/data/flags/space.json | test_relations_rules |
| SPACE-N05 | FIX | Graph module arrays have data-dependent size: `disk_bytes` uses NM_DESIGN, `disk_bound` uses floor(G / MIN_MODULE), and the stage checks free disk... | tahoemap/graph.py | test_relations_rules |
| SPACE-N06 | FIX | networkx graphs are built with nodes in col order and edges in key order (Louvain results depend on insertion order); | tahoemap/graph.py | test_relations_rules |
| SPACE-N07 | LABEL-FREE | The refinement processes communities in order of smallest member col (e1e107c: a LIFO stack over set order) (4.4.2). | tahoemap/graph.py | test_invariance R, N, K |
| SPACE-N08 | UNCAP | Contexts without any finite value are projected (zero transform) and `contexts.n_finite` records 0 (2.4.7). | tahoemap/embed.py; tahoemap/graph.py | test_relations_rules every_token / count_units |
| SPACE-N09 | LABEL-FREE | Drug-doses with a zero signature have NaN cosines; | tahoemap/embed.py; tahoemap/graph.py | test_invariance R, N, K |
| SPACE-N10 | FIX | `Q_CUT` is read from `atlas_core` (one definition; | tahoemap/embed.py; tahoemap/data/flags/space.json | test_relations_rules |
| SPACE-N11 | SCHEMA | The literals 3.0 (hit), 5.0 (line activity) and the 2-line rules become Params `HIT_Z`, `LINE_ACTIVE_Z`, `LINE_ACTIVE_MIN_LINES`, `LINE_RESP_MIN_LI... | tahoemap/embed.py | test_contract schema_complete |
| SPACE-N12 | FIX | `--relations-top all` is sized by `relations.need` (n_v (n_v - 1) rows); | tahoemap/relations.py | test_relations_rules |
| SPACE-N13 | FIX | Module-top imports of removed names (vault.py:136-139, query.py:105, explorer.py:2525, validate.py:81, :1238) are served by `space_legacy` through... | tahoemap/space_legacy.py, tahoemap/schema_parts/space.py | test_relations_rules |
| SPACE-N14 | UNCAP | nodes.parquet has G rows; | tahoemap/space_legacy.py, tahoemap/schema_parts/space.py | test_relations_rules every_token / count_units |
| SPACE-N15 | LABEL-FREE | Layout neighbours are chosen by (similarity desc, col asc) with `keys.top_k` (e1e107c: `np.argpartition`, unordered at the k-th value) (4.4.4). | tahoemap/graph.py | test_invariance R, N, K |
| SPACE-N16 | FIX | Row groups of drug_similarity (64 dd) and gene_relations (256 col_a) have a fixed size independent of the read chunk, so the parquet files are iden... | tahoemap/embed.py; tahoemap/relations.py | test_relations_rules |
| REVIEW-DATA-DOCS-333 | OPTION-OFF | `docs/vector-space-and-nodal-map.md` names modules `M<id>`; | docs/vector-space-and-nodal-map.md | test_contract lists_off_on |
| REVIEW-DATA-DOCS-336 | OPTION-OFF | The claim about compiled sets is replaced by a link to `docs/validation.md` (request `validate-genotype--4`). | docs/vector-space-and-nodal-map.md | test_contract lists_off_on |
| REVIEW-DATA-DOCS-339 | XREF | The class check is described in `docs/validation.md` as an xref table, linked from the space document (request `validate-genotype--4`). | docs/vector-space-and-nodal-map.md | test_contract numeric_tree |

## 3. Contract parts added

| Part | Content |
|---|---|
| FileSpecs (67 + 8 flag files) | embed: 36 arrays (gene_vectors, gene_unit, singular_values, context_vectors, drugdose_vectors, drug_vectors with `_unscaled` / `_with_broad` / `_half1` / `_half2` twins, drugdose_vectors_pc, line_baseline_vectors, line_response_vectors, broad_gene / context / dd loadings, component_gene / dd / line ranks, the 5 `*_refit_unscaled` twins (when space_uncorrected), the legacy included_cols, gene_row_mean, gene_row_scale), genes, contexts, drugdoses, drugs, drug_similarity (+ `_parts.json`), lines, components, broad_components (+ the legacy `.csv`), info.json, README.md; relations: gene_relations (+ parts), genes, fdr_curve.csv, info.json, README.md; graph: module_line_z (+ unscaled), module_pooled_z (+ unscaled), module_line_spread, the legacy module_scores (float16), nodes, edges, communities, modules, modules.gmt, info.json, README.md |
| flags (4) | `gene_space_row_zero`, `gene_calls_only_at_flagged_dd` (embed), `pair_lines_restricted_jaccard_ge` (relations, sparse record), `module_covariate_abs_r_ge` (graph, two-axis module x covariate); FLAG_UNIT_WRITERS of the three stages; doc `docs/flags/space.md` |
| params (57) | Z_CLIP, HIT_Z, LINE_ACTIVE_Z, LINE_ACTIVE_MIN_LINES, LINE_RESP_MIN_LINES, FIT_MIN_DD, FIT_MIN_ROWS, CTX_MIN_FINITE, CTX_MIN_FINITE_FRAC, BROAD_EXAMINED, BROAD_MAXPC, BROAD_R, BROAD_FRAC, BROAD_MIN, SVD_ITER, SVD_OVERSAMPLE, SIM_KEEP_Z, SIM_CLIP, COMPONENT_TOP_GENES, COMPONENT_TOP_DD, COMPONENT_TOP_LINES, BROAD_TOP_DD, TOP, MAD_FLOOR, FDR_TOP, FDR_GRID_STEP, REPRO_MIN, REPRO_FDR, ONE_HALF, LINEAGE_BIN_WIDTH, LINEAGE_NULL_MAX, LINEAGE_TIE, LINEAGE_COS, K_EDGES, MIN_EDGE, ONE_HALF_EDGE, RESOLUTION, MIN_MODULE, MAX_MODULE, LOOSE_COS, SPLIT_DEPTH, ARMS_OPPOSITE, K_LAYOUT, TSNE_PERPLEXITY_MAX, TSNE_ITER, TSNE_INIT_SD, SPREAD_LINK, SPREAD_GAP, SPREAD_FILL, SPREAD_FILL_ISLANDS, SPREAD_NEAR, N_MOD_DRUGS, N_SPREAD_DD, COV_PERM, COV_NULL_Q, PRESERVE_TOP, PRESERVE_K (relations reads core's MAD_SCALE) |
| options (5) | `--dims`, `--min-active`, `--min-responsive`, `--space-uncorrected`, `--relations-top N\|all` (recorded in the stages' info.json `options`) |
| axes (8) | dim, dim_half, dim_broad, context, gene_b, module, covariate, fit_gene |
| entities (4) | context (`embed/contexts.parquet` j, tie group context_tie_group), module, component, community |
| commands, xref records, label rules | none |
| LEGACY_MODULES | `tahoemap.space_legacy` |
| surface part | `tahoemap/surface_parts/space.py`: G7 (embed genes + nodes row; fit-set parameters in the note), G8 (relations rows by rank; N = stored rows, of_n and relations_top in the note), G9 (module row and arm members by member_order), G10 (module_pooled_z, first n each way), P3, P6 (drug_similarity rows by rank), L7 (components by component_line_rank, tokens by component_gene_rank) |
| plants | `tests/synth_plants/space.py`: identical_tokens (stream 2200: two added tokens, binomial(0.8) thinning of one HDAC_UP token), balanced_arms (2201: 12 tokens at 500 CPM, 3 inert drugs, a +-1 sign per (drug, line)); declared by name: space_planted_sets 2202, space_opposite_pairs 2203, space_nrf2 2204, space_lineage 2205; truth keys at `truth["plants"]["space"]` |

## 4. Retire entries (`tests/retire/space.txt`, 9)

| Block | Replacement | Until | Reason (audit items) and why |
|---|---|---|---|
| checks::HMOX1 moves with the NRF2 core | test_relations_rules::planted_partners | - | TESTS-36: a label-named expectation; the planted NRF2 partners come from the truth keys |
| checks::un-planted genes rarely form strong relations | test_relations_rules::null_tokens_quiet | - | TESTS-36: the null tokens come from the truth keys |
| checks::the module drug lists mark the neighbouring-well copy with '⚠ ... like a neighbouring well' | test_relations_rules::module_dd_lists | - | TESTS-54: flag words left the lists (flag ids) |
| checks::lineage pairs: the planted lineage-restricted genes are marked, their broad twin is not | test_relations_rules::lineage_planted | - | TESTS-68: lineage_p and the flag by id |
| checks::counts in two units (rows and pairs); read-sharing copies not assessed without HGNC and Compara | test_relations_rules::count_units | - | TESTS-69: read sharing is an xref record now |
| checks::drug-dose similarity (50 per drug-dose), flags of record, salt-form and resemblance notes, broad components named | test_relations_rules::similarity_every_pair | - | TESTS-70..73: every pair written, no notes |
| checks::module covariates, partner preservation of the four layouts, modules.gmt | test_relations_rules::graph_tables | - | TESTS-74: covariates as numbers, preservation by index |
| test_surfaces::look-ups: no similarity ranking without a pooled signature; vs DMSO in TOP GENES | test_relations_rules::similarity_every_pair | lookups | TESTS-147, -148: the look-up reads the converted similarity when lookups lands |
| test_surfaces::map: vs DMSO in the drug-dose tables, µM labels, the search's drug lines, one ⚠ on a module card (browser) | test_relations_rules::module_dd_lists | map | TESTS-150: the map reads the converted modules when map lands |

The blocks of `tests/checks.py` and `tests/test_surfaces.py` need the finished fixture pipeline; with the pipeline
stopped at the legacy explorer (`tables--1`) they SKIP in the runner, so no space entry is exercised there (the
runner's 2 RETIRED are other packages' entries). Every entry matches exactly one block of `tests/retire/blocks.tsv`
(`test_harness::retire_entries` PASS: 72 entries, 0 problems), and every replacement check (output checks of
`test_relations_rules`) passed in the same run.

## 5. Deprecated names kept

13 names served by the module-level `__getattr__` of embed, relations and graph from `tahoemap/space_legacy.py`:
embed `capped`, `COLUMN_DOCS`; relations `expressed_mask`, `read_sharing_pairs`, `read_sharing_source`, `SAME_SIGN`,
`SAME_SIGN_NOTE`, `NOVEL_COS`, `NOVEL_FDR`, `UNITS`, `COLUMN_DOCS`; graph `COLUMN_DOCS`, `FILE_DOCS`. Their importers
are legacy modules of later packages (direction, vault, query, html_map, explorer, the reference test's read-sharing
check); the last importer is explorer-export (round 8). `deprecated_unused` names no space name. They are deleted by
`space--final` (round 9), which also lists the legacy units below.

## 6. Legacy units kept and their readers

62 units whose definition starts "legacy:" (contract 7.2; 30-space 6.4), each naming its readers in the schema part:
embed/genes 6 (label, included, n_sig_drugdoses_clean, line_evidence_clean, evidence_flagged_only, and the neutral
noise_rna), contexts 4, drugdoses 5, drugs 5, drug_similarity 5, components 5 (top_* label lists),
broad_components.csv 7, included_cols.npy, gene_row_mean.npy, gene_row_scale.npy (1 each); relations/gene_relations
14 (symbol_a, symbol_b, evidence, reproducible, lineage_pair, alert, and the 8 neutral units of
relations.LEGACY_NEUTRAL); graph/nodes 2 (symbol, arm), modules 5 (top_plus, top_minus, drugs_up, drugs_down,
responsive_lines), module_scores.npy (float16). Readers: validate-genotype, vault, lookups, map, explorer-export and
the harness checks.

The units of 6.5 are not written (fit_status, resembles_*, trusted, alert, moa_fine, targets, salt_form_alert,
same_salt_base, other_moa_fine, other_classes, the other relations annotation columns, the module covariate tags),
except the nine the legacy vault reads without a presence check, which are written with the value e1e107c wrote when
its sources were not loaded (contract 7.2 (a); section 9 item 13): embed genes `noise_rna` False; relations `locus`,
`readthrough_risk`, `same_strand`, `shared_gene_group`, `novel_candidate` False, `distance_bp`, `string_score` NaN,
`shared_pathway` ''. With them the legacy vault (2,690 notes) and map run on the fixture. All are deleted by
`space--final` (round 9).

## 7. Test results

### After the review fixes

Seed 0, `TAHOEMAP_TEST_MEMORY_GB=6`, `--memory-gb 6`, on the fix head (section 12).

| Test | Counts | Notes |
|---|---|---|
| `tests/run_tests.py --seed 0` | 195 PASS, 10 FAIL, 261 SKIP, 0 WARN, 16 LEGACY, 2 RETIRED, 0 RETIRED_PENDING | the 10 FAILs are the delivered ones (section below: pipeline / schema_complete / lists_off_on `tables--1`, explorer_command_line, deprecated_unused, twins `space--5`, line_lists and notes `space--6`, every_token `space--1`, output_relations norms `space--9`); +4 PASS = the new checks. Measured first with the memory checks reading ru_maxrss (embed_phase_memory FAILed: the child inherits the parent's peak; fixed, then `run_tests --only 'test_relations_rules*'` PASS) |
| `tests/test_relations_rules.py --units` | 27 of 27 toy checks PASS | new: `module_arrays_memory` (SP-R2), `embed_phase_memory` (SP-R3), `svd_residual_rule` (SP-R4), `full_list_stated` (SP-R5); `fit_set_rule` plants zero-read tokens (SP-R1). On the delivered tree (new test file copied in) each of the five FAILs |
| `tests/test_relations_rules.py --out` (embed..graph on the reviewer's out1 inputs, `--dims 32`) | 45 PASS, 2 FAIL | FAIL `every_token` on its zero-vector clause only (zero-read tokens 7, fitted 0, zero-vector 0; `space--1`); FAIL `output_relations` on 'norms' only (rel err 4.2e-4; `space--9`). Fit 955 of 1,222 tokens, 1,944 contexts; 122,200 relation rows; 45 modules; embed 0.26 min, relations 0.03 min, graph 1.4 min, peak RSS 229 / 255 / 299 MB |
| fixture outputs before and after the code changes | byte-identical | graph (SP-R2) against the delivered run; embed in place and freed (SP-R3) at default chunks and TAHOEMAP_TEST_CHUNKS=min against the run with the fit rule: every file but info.json run facts |
| `tests/test_contract.py --static` | 29 checks: PASS 17, FAIL 1, LEGACY 11 | as delivered (`deprecated_unused`, core's names) |
| `test_invariance --to graph` R | FAIL: SAME 1986, DIFF 1, XREF_LABEL 48, CERTIFIED 28, EXCLUDED_RUN_FACT 109, EXCLUDED_LABEL 12 | the DIFF is graph/modules `top_plus` (`space--2`), as delivered |
| `test_invariance --to graph` P | PASS: SAME 2040, CERTIFIED 28, EXCLUDED_RUN_FACT 109, EXCLUDED_LABEL 4 | |
| `test_invariance --to graph` chunks:min | PASS: SAME 2044, CERTIFIED 28, EXCLUDED_RUN_FACT 109 | base run 2.1 min, peak 1.14 GB |
| `test_inert --to graph` random:1 | PASS: flag units changed 240; SAME 1704, CERTIFIED 28, EXCLUDED_FLAG 368, EXCLUDED_RUN_FACT 109 | |
| memory at the real size, synthetic float32 tensor G 62,713 x D 1,132 x L 50 (14.2 GB), k 64, one block per read | S2 (lockstep_svd, 4 operators): 0.473 GB over the inputs against the model's 0.519 GB (delivered code: 0.896 against 1.132 GB); P (projection_pass): 0.722 GB with its inputs against the model's 0.717 GB (delivered code: 1.039 against 0.840 GB) | 4 Krylov passes took 18.1 min wall, 43.5 CPU-min (4.5 min per pass on the shared machine) |
| `test_scale --stages embed,relations,graph --genes 62713 --zero-read-tokens 200 --low-read-tokens 200 --memory-gb 6` (G 62,719, D 283, L 18, k 32; TAHOEMAP_TEST_CHUNKS=min; `ulimit -v 8000000`) | generator PASS; embed PASS: peak 0.523 GB, need 0.505 GB (delivered 0.710 / 0.767), disk 0.077 against 0.080 GB, 4.0 min; relations PASS: peak 1.593 GB, need 1.711 GB, disk 0.495 against 0.473 GB, 11.0 min; graph PASS: peak 1.560 GB, need 1.731 GB, disk 0.015 against 0.015 GB, 22.8 min | input stages 48.4 min (tables 33.0). The d5_tokens block after graph aborted again on the address-space cap (`space--8`), as delivered |

### Delivered (d2b1c7d8)

Seed 0, `TAHOEMAP_TEST_MEMORY_GB=6`. `run_tests`, `test_contract --static` and `test_scale` ran on the final code
(e03d214f and later: plan files only); invariance and inert ran on e6c04b20, before the memory-model corrections and
graph's per-module maps (section 9 item 15): those change `need()` (and so the blocks per read, which change no
value: `block_invariance`, chunks:min, chunks:7) and when graph's maps are open (graph outputs byte-identical on the
fixture before and after).

| Test | Counts | Notes |
|---|---|---|
| `tests/test_contract.py --static` | 29 checks: PASS 17, FAIL 1, LEGACY 11 | FAIL `deprecated_unused`: core's 10 names used by `cli.py` / `surfaces.py`, the same 10 on `finalized`; no space name. `numeric_tree` LEGACY (space_legacy 7 problems: the legacy module reads sources.json and the e1e107c read-sharing words; tables_legacy 9); `line_length`, `no_model_names`, `imports_resolve` LEGACY only for other packages' legacy files |
| `tests/run_tests.py --seed 0` | 191 PASS, 10 FAIL, 261 SKIP, 0 WARN, 16 LEGACY, 2 RETIRED, 0 RETIRED_PENDING (15 min; the same counts on e6c04b20) | FAILs: `run_tests::pipeline` (the fixture pipeline runs every stage through vault and map and stops in the legacy explorer's `d_verify` on tables/drug_effects: pre-existing on `finalized`, `tables--1`); `test_contract::schema_complete` (1,520 problems, every one an `explorer.tmp/*` file left by the stopped explorer; `tables--1`); `test_contract::lists_off_on` (explorer has no stamp; `tables--1`); `test_export::explorer_command_line` (fails on `finalized` too); `test_contract::deprecated_unused` (core's names, as on `finalized`); `test_contract::twins` (the 5 refit twins of a `when` FileSpec, `space--5`); `test_surfaces_rules::line_lists` and `notes` (legacy-only expectations, `space--6`); `test_relations_rules::every_token` (`space--1`) and `output_relations` (rule-caused, section 11 item 2). `test_reference::legacy_units` and `test_harness::compare_memory` PASS (they failed in the first acceptance run on space's own faults, fixed) |
| `tests/test_relations_rules.py` (in the runner, planted fixture) | 23 of 23 toy checks PASS; output checks 18 PASS, 2 FAIL | FAIL `every_token` (zero-read tokens 7, zero-vector 0: core writes finite z, request-caused `space--1`); FAIL `output_relations` on 'norms' only (rel err 3.6e-4 against 1e-4: rule-caused, section 11 item 2); `relations_top_all` PASS (1,492,062 rows = n_v (n_v - 1)) |
| `test_invariance` R | FAIL: SAME 1984, DIFF 1, XREF_LABEL 48, CERTIFIED 28, EXCLUDED_RUN_FACT 109, EXCLUDED_LABEL 12 | the DIFF is graph/modules `top_plus` row 36: its element for the duplicate gene row is the token's ';'-joined symbol inside the '; ' list ('SYNTH0955;SYNTH0955B' vs 'G_000153;G_000229'); request-caused, `space--2`. The flag unit changed is reference's `n_chembl_candidates` (XREF_LABEL, `reference--5`) |
| `test_invariance` N | FAIL: SAME 2014, DIFF 1, RULE 15, CERTIFIED 28, EXCLUDED_RUN_FACT 109, EXCLUDED_LABEL 12 | the same `top_plus` element; `space--2` |
| `test_invariance` K | FAIL: SAME 2014, DIFF 1, RULE 15, CERTIFIED 28, EXCLUDED_RUN_FACT 109, EXCLUDED_LABEL 12 | the same; `space--2` |
| `test_invariance` P | PASS: SAME 2038, CERTIFIED 28, EXCLUDED_RUN_FACT 109, EXCLUDED_LABEL 4 | |
| `test_invariance` D | PASS: SAME 2018, OPTION 18, CERTIFIED 28, EXCLUDED_RUN_FACT 109, EXCLUDED_LABEL 6 | |
| `test_invariance` S | PASS: SAME 2042, CERTIFIED 28, EXCLUDED_RUN_FACT 109 | |
| `test_invariance` X | PASS: SAME 1681, OPTION 1, CERTIFIED 28, EXCLUDED_RUN_FACT 94 | schema_complete after X: PASS, 372 files |
| `test_invariance` chunks:min | PASS: SAME 2042, CERTIFIED 28, EXCLUDED_RUN_FACT 109 | |
| `test_invariance` chunks:7 | PASS: SAME 2042, CERTIFIED 28, EXCLUDED_RUN_FACT 109 | base run 3.7 min (loaded machine), peak 1.14 GB |
| `test_inert` blank | PASS: flag units changed 173; SAME 1720, CERTIFIED 28, EXCLUDED_FLAG 350, EXCLUDED_RUN_FACT 109 | base: 1,061,962 set flag positions in 383 flag units |
| `test_inert` random:1 | PASS: flag units changed 240; SAME 1702, CERTIFIED 28, EXCLUDED_FLAG 368, EXCLUDED_RUN_FACT 109 | |
| `test_inert` extreme | PASS: flag units changed 189; SAME 1713, CERTIFIED 28, EXCLUDED_FLAG 355, EXCLUDED_RUN_FACT 109 | |
| `test_inert` min_cells | PASS: flag units changed 11; min-cells 1 and 100000 each SAME 1718, OPTION 2, EXCLUDED_FLAG 323 | |
| `test_scale --stages embed,relations,graph --genes 62713 --zero-read-tokens 200 --low-read-tokens 200 --memory-gb 6` (G 62,719, D 283, L 18, k 32; TAHOEMAP_TEST_CHUNKS=min; run under `ulimit -v 8000000`) | generator PASS; embed PASS: peak 0.710 GB, need 0.767 GB, disk 0.077 against 0.080 GB, 4.0 min; relations PASS: peak 1.586 GB, need 1.711 GB, disk 0.495 against 0.473 GB, 11.4 min (6,271,900 rows); graph PASS: peak 1.547 GB, need 1.731 GB, disk 0.015 against 0.015 GB (9 bounded keys), 20.1 min | the input stages took 47.7 min (tables 32.6). After graph the d5_tokens block (schema_complete of the whole output in the test process) ran out of address space and aborted (in the first run, without the cap, the test process reached 12.5 GB and was killed): request-caused, `space--8`. The first run, before the corrections of section 9 item 15, FAILed memory on all three (embed 0.698 against 0.463, relations 1.569 against 0.682, graph 3.723 against 0.928 GB) and graph disk (14.99 against 18.64 MB) |
| model-name check, line length | own files: no hit | the delivery and the request texts checked with the same pattern list |

Before the fixes of section 9 items 9 and 11-13 and the multiset declarations (section 9 item 12 and the ordered list
units), the round-1 acceptance run gave: the pipeline stopped in the legacy vault (KeyError on `noise_rna`, then on
the relations cross-reference columns), every invariance variant had EXTRA 63 (the dotted info keys), P / S / X had
6 DIFFs on the ordered '*' label lists (declared multiset, sorted by the harness on one side only: `space--3`), inert
random:1 had 1 DIFF (the NaN count of the flag-record column lineage_p in relations/info.json), `schema_complete`
raised on rows "D*(D-1)", and `test_reference::legacy_units` failed on a missing helper in space_legacy.

## 8. need() at common.REAL_DIMS and measured times

`<stage>.need(common.REAL_DIMS, opts)` (G 62,713, N 1,344, L 50, D 1,132, DR 380, P 14, VP 42, K 64; default
options, no OUT):

| Stage | Memory | Disk | Temporaries |
|---|---|---|---|
| embed | 1.019 GB since the fix (peak phase P, the projection pass: block 0.181 (three float32 slabs or two and one block's float64 work), gene_outputs 0.167, u 0.143, context 0.122, v 0.120, context_acc 0.101, runtime 0.10, interpreter 0.08, mu_sc 0.005 GB; phases A 0.375, B 0.372, S1 0.487, S2 0.746, P 0.939, M 0.645 GB without the interpreter; X is never materialised, the operator is matrix-free). Delivered: 1.439 GB, peak phase S2 (review SP-R3: S2 over-counted, P under-counted) | 0.247 GB (drug_similarity.parquet 0.058 GB, each gene x k array 0.016 GB); flag record bounds 1.3 MB and 0.5 MB | none |
| relations | 1.723 GB (peak phase F, the flag pass: rows 1.38 (220 bytes per row), lineage null 0.128, runtime 0.10, u 0.016 GB; rows bound 6,271,300 = every token with a vector x TOP) | 0.473 GB (gene_relations.parquet 0.47 GB); pair flag record bound 0.15 GB | none |
| graph | 1.739 GB (peak phase T: relations rows held 0.803 (128 bytes per row), tsne 0.627, knn 0.113, runtime 0.10, u 0.016 GB); phase M since the fix 0.443 GB (the relations rows freed before it, 10 bytes per row left; module arrays written through BlockWriters, SP-R2) | 0.594 GB at NM_DESIGN = 1,000 modules (module_line_z and its unscaled twin 0.226 GB each, module_scores 0.113 GB); bounds at floor(G / MIN_MODULE) = 12,542 modules: module_line_z 2.84 GB, module_line_z_unscaled 2.84 GB, module_scores 1.42 GB, module_pooled_z (+ unscaled) 0.057 GB each; communities bound G rows | none |

The memory figures were first the spec's design values (embed 1.022, relations 0.714, graph 0.936 GB). The scale
fixture (section 7) measured more for each stage, so the models were corrected to count what the code holds, with
the per-row and per-token constants measured on that fixture (embed `CONTEXT_BYTES_PER_TOKEN` 1950; relations
`ROW_BYTES` 220 and `ROW_BYTES_PASS1` 170; graph `REL_ROW_BYTES_READ` 200 and `REL_ROW_BYTES_HELD` 128; graph disk:
nodes 78 bytes per token, edges 11 bytes per edge slot, communities one row per community), and graph now closes
its input maps after each module (deviation 15).

Measured on the seed-0 fixture with the plants (G 1,222, D 283, L 18, k 32; `--memory-gb 6`): embed 0.17 min, peak
RSS 254 MB; relations 0.02 min, 285 MB; graph 1.4 min, 277 MB with the maps closed per module (739 MB before;
t-SNE of four layouts and the spread layouts); the
whole fixture pipeline to graph 1.0 min wall in an invariance base run on a quiet machine (peak 1.17 GB; 3.7 min on the
loaded machine).
relations with `--relations-top all` on the fixture: 1,492,062 rows.

## 9. Deviations from the spec

1. `graph/nodes.parquet` `node_col` is -1 (not null) for a token without a vector: the schema dtypes have no
   nullable int32 (definition says so).
2. relations' MAD scale is core's Param `MAD_SCALE` (`tlib.MAD_TO_SD`): a second Param of the same name is refused by
   `schema` (one definition).
3. The `*_refit_unscaled` twins (`--space-uncorrected`) refit the full space only; the with_broad refit has no output
   file in 2.5.1, so it is not computed.
4. embed writes a provisional `embed/info.json` `{"k": ...}` right after the SVD step so that the axis `dim`
   (`common.dims_of`) resolves while the arrays are written; the final info.json replaces it at the end of the stage.
5. The relations pair flag record (`pair_lines_restricted_jaccard_ge`) is always sparse (CS6), also when the set
   positions are many.
6. Line baseline vectors (2.4.8): a NaN `line_cpm` cell counts as 0 CPM (log2(0 + 1) = 0) before the median over
   lines; the spec gives no rule for NaN there.
7. The legacy list lengths are named constants in graph.py (`LEGACY_TOP_MEMBERS` = 15, `LEGACY_RESPONSIVE_LINES` = 8),
   not Params: they fix the legacy units' e1e107c lengths and go with them (space--final).
8. `docs/vector-space-and-nodal-map.md` writes every number as `value (NAME)` (40 numbers), so that
   `test_relations_rules::doc_numbers` checks each against its Param.
9. `embed/drug_similarity.parquet` declares `rows=""` instead of "D*(D-1)": `schema.dims_expr` (contract) accepts
   products of Dims fields and numbers only, so `schema_complete` raised SchemaError on the expression; the count is
   checked by `test_relations_rules::similarity_every_pair` (D (D - 1) rows).
10. G8 (dossier) prints k of N with N = the token's stored rows (`relations_top` of them by default) and gives `of_n`
    in the note: R3 asks that the path hold all N rows, and `test_surfaces_rules::caps` checks k = N under `--top
    all`; the reading file's table names N = of_n.
11. The info.json keys whose file names hold a dot (`nonfinite.<stage>/<name>.<ext>.<column>.<kind>`,
    `inputs_read.<folder>/<name>.npy.shape.<i>`) are declared with the extension as its own key segment
    (`nonfinite.*.*.*.*`, `inputs_read.*.*.shape.*`, `inputs_read.*.*.dtype`), and an empty `flag_thresholds` is
    declared as one JSON unit: compare_outputs splits keys at every dot (EXTRA 63 in every variant before).
12. The label units holding a token's symbol (embed genes `symbol`, relations `symbol_a` / `symbol_b`, nodes `symbol`)
    are declared `key_list=";", multiset=True` like tables' symbol units: a token's keys symbol is its distinct
    symbols ';'-joined (core 3.3.7), and the harness maps each part.
13. Neutral legacy units added under contract 7.2 (a) because the legacy vault reads them without a presence check:
    embed genes `noise_rna` (False) and eight relations columns (relations.LEGACY_NEUTRAL: `locus`,
    `readthrough_risk`, `same_strand`, `shared_gene_group`, `novel_candidate` False; `distance_bp`, `string_score`
    NaN; `shared_pathway` ''), role xref; 6.5 lists them as not written.
14. The synthetic plants: identical_tokens copies one HDAC_UP token by binomial(0.8) thinning of its counts (two
    added tokens with identical data, one gene_key tie group); balanced_arms uses 3 inert drugs with a +-1 sign per
    (drug, line) so that the two 6-token arms have opposite responses whose pooled sum is about 0 (a single drug
    gave a decoy module).
15. Memory models (2.6, 3.6, 4.6) corrected after the scale fixture: the spec's per-row and per-phase figures
    (relations `ROW_BYTES = 44` with int32 partner columns; embed Q and Y `2 * G * r * 8` per operator; graph
    relations columns 21 bytes per row) were below what the code holds (int64 partner columns, the per-token row
    lists and tie-group temporaries, three n_rows x r copies per operator in a Krylov pass plus the QR copies, the
    pandas read and select_edges' copies). The constants are measured on the scale fixture and documented at their
    definitions; the spec's design totals at REAL_DIMS move from 1.02 / 0.71 / 0.94 GB to 1.44 / 1.72 / 1.74 GB.
    graph opened the four input maps once for all modules, so every touched page of the two G x D x L tensors stayed
    in the process (3.55 GB at the scale fixture); it now opens and closes them per module (1.5), outputs
    byte-identical.

16. The fit set has an explicit count term: `in_fit` requires `reads_total > 0` (keys genes) besides the hit rule
    (2.4.2 "zero-read tokens never pass"; the spec reached it through core's NaN z, which core does not write:
    `space--1`). Every token is still projected and written; info.json `fit.n_genes_zero_reads` and
    `n_genes_zero_reads_hit_rule` count the tokens and those the term removed (review SP-R1).
17. Added output units (review SP-R4): `embed/components.parquet` `svd_residual` and `embed/info.json`
    `svd_residual.<space>.<component>`: |X'_o v_j - S_j u_j| / S_j over the fit tokens, the residual of each Krylov
    component (2.5 has no such unit).
18. graph computes partner preservation right after the layouts and frees the relations rows before the module loop
    (4.5 order); values unchanged (review SP-R2).

## 10. Requests filed

| Request | Owner | What | Status |
|---|---|---|---|
| `space--1.md` | core | the 7 zero-read tokens have finite DD_z / DDL_z: the zero-vector clause of every_token cannot hold (NaN z, or an answer that keeps the values and drops the clause); the fit part is done in space since the fix | open |
| `space--2.md` | harness | label units with a '; ' key_list whose elements are ';'-joined symbols (graph/modules top_plus, top_minus): split each element again | open |
| `space--3.md` | harness | `map_labels` sorts a multiset '*' label unit on the base side only (it gave P DIFF on the ordered lists while they were declared multiset; no space unit depends on it since they are not) | open |
| `space--4.md` | vault | vault reads noise_rna and the relations xref columns without a presence check | withdrawn (neutral legacy units, deviation 13) |
| `space--5.md` | contract | `c_twins` requires both files of a twin whose FileSpec has `when` (the 5 refit twins) | open |
| `space--6.md` | surfaces-base | `test_surfaces_rules::line_lists` fixture expectation for a converted embed; `notes` reads MIN_MODULE | open |
| `space--7.md` | harness | order columns inside key tie groups (P DIFF on nodes member_order of tied tokens) | withdrawn (SAME once the symbol units were declared ';' multisets) |
| `space--8.md` | contract | `check_unit_file` reads each parquet file whole: test_scale's d5_tokens block ran out of memory at real width (12.5 GB) | open |
| `space--9.md` | space (spec value; the amendment step decides) | SVD_ITER 6 leaves the trailing components approximate (cosines p99 0.13, max 0.50 against the exact SVD); measured accuracy at 12 and 24 and the cost per pass at the real size | open |
| `space--final.md` | space (round 9) | delete space_legacy, DEPRECATED, every legacy unit, retire entries; bump VERSIONs | standing |

No open request was addressed to space.

## 11. Known limits

1. Zero-read tokens: core writes finite z for them ("as computed", 10-core). Since the fix they are out of the fit
   set (deviation 16), but they are projected like every token (vector_norm 41.3, represented_fraction 0.88, a
   module), so every_token's zero-vector clause FAILs until `space--1` is answered. When they were fitted (the
   delivered code) the 7 identical rows moved the space: exact SVD with / without them S 232.1 / 197.7 / 172.1
   against 227.3 / 178.2 / 168.1, smallest principal-angle cosine 0.924, cosines among the other 1,215 tokens changed
   by median 0.005, p99 0.042, max 0.156; at the real size every zero-read token joins that one tie group.
2. Krylov accuracy: at SVD_ITER 6 / SVD_OVERSAMPLE 20 (k 32, fixture fit 955 x 1,944) the components are exact to
   a residual of 1.6e-3 for components 1-10 but only 3.2e-2 (11-22) and 5.7e-2 (23-32); singular values differ from
   the exact SVD by up to 1.17e-2 and pairwise unit-vector cosines by median 0.016, p99 0.13, max 0.50; the squared
   norm relation of 8.1 is off by 4.2e-4 (states 1e-4). The residual is written per component (deviation 17) and
   stated in doc section 5; the constant is the spec's (`space--9` gives the accuracy at 12 and 24 and the cost).
3. The fixture pipeline stops in the legacy explorer stage (tables/drug_effects d_verify, `tables--1`, pre-existing
   on finalized); the tests that need the explorer outputs SKIP or FAIL for that reason.
4. The memory constants of section 8 are measured on the synthetic scale fixture (k 32, 62,719 tokens); they count
   bytes per row or per token, so they carry to the real width, but allocator and pyarrow pool retention can differ
   with the real data's strings and sizes. The real run's peak should be compared with need() once (the stages'
   info.json record `peak_rss_mb`).
5. graph module arrays scale with the number of modules: at the design value of 1,000 modules 0.6 GB, at the bound of
   12,542 modules 7.2 GB of disk (preflight uses the bound). Their memory no longer does (BlockWriters, SP-R2).
6. `--relations-top all` (every ordered pair as rows) holds every row in memory: n_v (n_v - 1) x 220 bytes, 865 GB of
   memory and 295 GB of disk at the real size, so it is an option for small data. The full partner list is
   embed/gene_unit.npy (cos(a, b) = U_a . U_b); README, option help, G8 note and doc section 8 say so (SP-R5).

## 12. Review responses

| Finding | Answer | Fix | Check (delivered tree / now) |
|---|---|---|---|
| SP-R1 (major) zero-read tokens fitted | fixed; "every_token then holds" is not so: its zero-vector clause needs NaN z from core (`space--1`) | `embed.fit_set`: `in_fit = hit rule & reads_total > 0`; fit 955 of 1,222; the 7 tokens projected (norm 41.3), not fitted; info.json fit counts; FileSpec, doc 2 | `fit_set_rule` with 7 planted zero-read tokens: FAIL (7 fitted) / PASS (0) |
| SP-R2 (major) graph module output maps open | fixed | `graph.module_arrays`: three `open_array(..., blocks=True)`; partner preservation before the loop, relations rows freed (pool released); `_holds("M")` 0.443 GB at REAL_DIMS; fixture graph outputs byte-identical, peak 327 -> 277 MB | `module_arrays_memory` (60 vs 240 modules at D 1,132, L 50): FAIL (103.8 MB growth with the delivered loop) / PASS (1.6 MB) |
| SP-R3 (minor) embed phase model wrong both ways at real C | fixed | in-place float64 block transforms, Krylov lists freed per step, P frees as it copies; model per Krylov step and block work; need 1.439 -> 1.019 GB, peak phase P; real size S2 0.473 against 0.519 GB (was 0.896 against 1.132) | `embed_phase_memory` (S2 and P at D 1,132, L 50, k 64): FAIL (S2 0.750 / 0.448, P 0.542 / 0.264 GB) / PASS (S2 0.364 / 0.337, P 0.263 / 0.283) |
| SP-R4 (minor) Krylov accuracy not stated | fixed (stated and written); SVD_ITER left to `space--9` | `svd_residual` per component in components.parquet and info.json; doc section 5 with the measured accuracy at 6, 12 and 24 iterations | `svd_residual_rule` (toy) and `output_relations` relation `svd_residual`: absent / PASS |
| SP-R5 (minor) `--relations-top all` infeasible at real size | fixed (statement; streaming would still need 295 GB of disk) | FileSpec (README), option help, G8 note, doc section 8: the full list is embed/gene_unit.npy, 'all' holds n_v (n_v - 1) x 220 bytes | `full_list_stated` (need(REAL_DIMS) numbers in doc 8 and the statements): FAIL / PASS |
