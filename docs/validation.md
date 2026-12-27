# Validation and the genotype cross-reference

Definitions and numbers only. The validate stage (`tahoemap/validate.py`, folder `validation/`) and the genotype part of the xref stage (`tahoemap/xref_parts/genotype.py`, folder `xref/genotype/`). Flags: `docs/flags/validate-genotype.md`.

**What the validate stage computes.** For every gene list read from a published source (the lists of
`tahoemap/data/gene_set_lists.json`, MSigDB Hallmark, Reactome, HGNC gene groups, and any other source of the
reference stage) the stage writes how the list's tokens lie in the vector space of the embed stage: the mean and
median cosine of the token pairs, the share of positive cosines, the AUROC of the pair cosines against 20,000 random
token pairs, and a p value from 200 random token sets of the same size. Every list is scored, whatever its size;
tokens without a vector are counted and left out. The lists compiled for this suite (`control_sets.json`) are read
only with `--with-suite-lists` and every row from them names the source `suite_list:control_sets`.

**Lists and drug-doses.** For every list and every drug-dose the stage writes the mean z (corrected and uncorrected)
and the mean log2 fold change of the list's tokens, and the share of the mean change that the cell-cycle model of
the xref stage predicts. Each list row names the 5 drug-doses with the largest and the 5 with the smallest mean z
("5 of N"), with their flag ids of record.

**Pairs of lists.** Every pair of lists is a row: shared tokens, Jaccard index, and, with the shared tokens left out
of both lists, the mean cross cosine, the share of cross pairs in one module, and the distance of the two lists'
centroids on the nodal and signed maps. The pairs listed in the suite file additionally get the median cross
cosine, the share of negative cross cosines, the AUROC against random pairs and a map neighbour-mixing number.

**Modules and lists.** Each module of the graph stage, and each arm of a module with two opposite arms, is tested
against every list by the hypergeometric overlap test over the tokens with a vector; every test with at least one
shared token is a row with overlap, expected overlap, fold, log10 p and the Benjamini-Hochberg log10 q over all
tests. The module table names the list with the smallest p per source beside its numbers; a module is named
`M<id>` on every page. The table of arm tokens gives, for every token of an arm and every list sharing tokens with
that arm, the token's mean and largest cosine to the list's other tokens in the arm, and whether the token is on
the list.

**Lines.** For each module the stage counts the lines where its members are not on the low side of the comparisons
stage, the lines where at least half of the members are not low (core lines), and their organs (hypergeometric test
per organ over the lines with a recorded organ, every organ written).

**Drug annotations.** For every class text of the Tahoe metadata (`moa-broad`, `moa-fine`; "unclear" and "unknown"
are texts like any other) and of the ChEMBL records, the stage writes per module the class's drug-doses among the
module's 10 largest and 10 smallest module z, the counts at z >= 3 and z <= -3, the AUROC and a Mann-Whitney p of
the class's z against the other drug-doses. The drug-dose vectors of one class are compared with those of other
classes of the same source (pairs of one molecule left out): mean cosines and the AUROC, for all drug-doses and for
those with at least `min_active` significant genes.

**Genotype (xref part `genotype`).** Every record of the Tahoe cell-line metadata is written as recorded and joined
to a line by its Cellosaurus id, else by its cell name. For every recorded gene and every recorded value of each
field (any record, inferred effect, variant type, zygosity, protein change, codon of a substitution, gene type) the
lines with such a record (alt) are compared with the recorded lines without any record of the gene (cmp); lines with
another record of the gene, and lines without metadata, are on neither side. Definitions with the same two line sets
form one test unit. Each unit is tested on every gene (drug response and baseline level) and every drug-dose (cell
counts and selectivity) by the set test of the comparisons stage, once over all lines and once with arrangements
inside organs. 60 pseudo units of the same sizes, drawn without regard to any record, give the rate of small q
values when no record defines the sides. A line without a record of a gene reads "no record". The validate stage then compares, for every unit and every list, the unit's per-gene contrast on the
list's tokens with that on the other tokens.

**Flags.** Flags are rule outcomes of the registry (`docs/flags/validate-genotype.md`), computed after the numbers and
shown as ids beside them; no number, row, order or cut uses them.

**Numbers of the run.** `validation/report.md` shows the first rows of each table ("k of N", the file with all N
rows named); `validation/metrics.json` holds the counts with their cuts stated in each entry.

## Files and columns of the validate stage

The text below is `schema.readme("validate")` (the same as `validation/README.md` of a run) without the header-only legacy units of the e1e107c files, which are listed in `validation/README.md` until round 9.

## validate (version 10, contract 2.0.0)

Folder `validation/`. Reads the outputs of: build, effects, tensor, tables, embed, relations, graph, comparisons, reference, xref.

### validation/README.md - the validate stage's files and units, generated by schema.readme

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `*` | generated text of schema.readme | string | text |  |

### validation/arm_gene_list_cos.parquet - one row per (token of a module arm, list sharing tokens with that arm): the token's mean and largest cosine to the list's other tokens in the arm

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `col` | the token | int32 | key_ref |  |
| `vlist` | the list | int32 | key_ref |  |
| `in_list` | the token is one of the list's tokens | bool | xref |  |
| `n_annotated` | \|I\|: tokens of the list in the unit except the token | int16 | xref |  |
| `mean_cos` | U[g] . (sum U[I]) / n_annotated | float32 | xref |  |
| `max_cos` | max over I of U[g] . U[i] | float32 | xref |  |
| `mean_cos_half1` | the same as mean_cos on gene_unit_half1 (tokens finite in the half) | float32 | xref |  |
| `mean_cos_half2` | the same on gene_unit_half2 | float32 | xref |  |

### validation/arm_gene_list_cos_parts.json - row groups of the partitioned table arm_gene_list_cos.parquet (common.PartWriter)

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `format` | sidecar format (1) | int64 | design |  |
| `key` | the partition key column ('col') | string | design |  |
| `rows` | rows of the table | int64 | xref |  |
| `row_groups` | one record per row group, in file order | json | xref |  |
| `row_groups.*` | one row group: rows and key range | json | xref |  |
| `row_groups.*.rows` | rows of the row group | int64 | xref |  |
| `row_groups.*.key_lo` | smallest col of the row group | int64 | xref |  |
| `row_groups.*.key_hi` | largest col of the row group | int64 | xref |  |

### validation/classes.parquet - one row per drug class of every class source read

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `vclass` | class index: position in (class_source, class_text) code-point order | int32 | key |  |
| `class_source` | source of the class text: moa-broad, moa-fine, chembl_moa_text, or (only with --with-suite-lists) the drug classes compiled for this suite | string | xref |  |
| `class_text` | the class text as recorded | string | xref |  |
| `n_drugs` | drugs with the class | int32 | xref |  |
| `drugs` | those drugs, drug_rank ascending | list<int32> | xref |  |
| `n_dd` | non-vehicle drug-doses of those drugs | int32 | xref |  |
| `suite_pair_vclass` | with --with-suite-lists: the vclass the suite map pairs this class with (-1 none; -1 in every row without the option) | int32 | key_ref |  |

### validation/drug_class_check.parquet - one row per (class, subset): cosines of the drug-dose vectors within the class against those to the other classes of the same source, pairs of one molecule left out

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `vclass` | class | int32 | key_ref |  |
| `subset` | 0 every non-vehicle drug-dose with a vector, 1 those with n_sig_genes >= min_active | int8 | key |  |
| `n_dd` | drug-doses of the class with a non-zero finite vector in the subset | int32 | xref |  |
| `n_drugs` | distinct drugs among them | int32 | xref |  |
| `n_pairs_within` | pairs of those drug-doses with same_molecule False | int32 | xref |  |
| `n_pairs_between` | pairs (class drug-dose, drug-dose of another class of the same source) with same_molecule False | int32 | xref |  |
| `mean_cos_within` | mean cosine of the within pairs | float32 | xref |  |
| `mean_cos_between` | mean cosine of the between pairs | float32 | xref |  |
| `auroc_within_vs_between` | auroc(within cosines, between cosines); ties 1/2 | float32 | xref |  |
| `mean_cos_within_unscaled` | mean_cos_within on drugdose_vectors_unscaled | float32 | xref |  |
| `mean_cos_between_unscaled` | mean_cos_between on drugdose_vectors_unscaled | float32 | xref |  |
| `auroc_within_vs_between_unscaled` | auroc_within_vs_between on drugdose_vectors_unscaled | float32 | xref |  |
| `n_dd_flagged` | drug-doses of the class with at least one dd-level flag of record | int32 | flag_tally |  |
| `flag_ids` | the dd-level flag ids of record set at a drug-dose of the class, registry order | list<string> | flag |  |
| `flag_id_counts` | per id of flag_ids: drug-doses of the class with it | list<int32> | flag_tally |  |

### validation/enrichment.parquet - one row per (module unit, list) with at least one shared token: hypergeometric overlap test over the tokens with a vector

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `module` | module | int32 | key_ref |  |
| `arm_code` | 0 every member, 1 / -1 an arm of an arms_opposite module | int8 | statistic |  |
| `arm_pos` | 0, 1, 2 for arm_code 0, 1, -1 (the row order) | int8 | statistic |  |
| `vlist` | list | int32 | key_ref |  |
| `n_unit` | members of the unit | int32 | statistic |  |
| `n_list_in_space` | K_s: the list's n_in_space | int32 | xref |  |
| `overlap` | O: tokens of both the unit and the list | int32 | xref |  |
| `expected` | n_unit K_s / n_v (unrounded) | float64 | xref |  |
| `fold` | overlap / expected | float64 | xref |  |
| `log10_p` | hypergeom.logsf(O - 1, n_v, K_s, n_unit) / ln 10 | float32 | xref |  |
| `log10_q` | Benjamini-Hochberg (common.bh_log10) over every (unit, list) entry, O = 0 entries with log10_p 0 included | float32 | xref |  |
| `overlap_cols` | the shared tokens in graph member_order (abs axis_proj descending, col) | list<int32> | key_ref |  |
| `overlap_n_read_sharing` | shared tokens in a read_sharing_pairs row with another shared token | int32 | xref |  |
| `overlap_independent` | connected groups of the shared tokens under the read_sharing_pairs rows among them (a token without such a pair is its own group) | int32 | xref |  |
| `members_digest` | the list's members_digest | string | xref |  |
| `tie_group` | keys.sort_with_ties group over (module, arm_pos, log10_p, members_digest), within a group by vlist (-1 when alone) | int32 | tie |  |
| `tie_size` | size of that group | int32 | tie |  |

### validation/enrichment_parts.json - row groups of the partitioned table enrichment.parquet (common.PartWriter)

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `format` | sidecar format (1) | int64 | design |  |
| `key` | the partition key column ('module') | string | design |  |
| `rows` | rows of the table | int64 | xref |  |
| `row_groups` | one record per row group, in file order | json | xref |  |
| `row_groups.*` | one row group: rows and key range | json | xref |  |
| `row_groups.*.rows` | rows of the row group | int64 | xref |  |
| `row_groups.*.key_lo` | smallest module of the row group | int64 | xref |  |
| `row_groups.*.key_hi` | largest module of the row group | int64 | xref |  |

### validation/flags/module_chry_members_ge.npy - flag module_chry_members_ge: mask over module (true where the rule n_chry_members >= {n_any} or (n_chry_members >= {n_min} and n_chry_members >= {share_min} x n_genes) holds)

Axes: module.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `mask` | flag module_chry_members_ge: n_chry_members >= {n_any} or (n_chry_members >= {n_min} and n_chry_members >= {share_min} x n_genes) | bool | flag |  |

### validation/flags/module_chry_members_ge_record.parquet - flag module_chry_members_ge: one row per set position with its numbers

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `module` | index of axis module of a set position | int32 | key |  |
| `n_chry_members` | members on chromosome Y | int32 | flag_record |  |
| `n_genes` | members of the module | int32 | flag_record |  |

### validation/flags/module_median_lines_not_low_lt.npy - flag module_median_lines_not_low_lt: mask over module (true where the rule median_lines_not_low < {share_max} x n_lines holds)

Axes: module.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `mask` | flag module_median_lines_not_low_lt: median_lines_not_low < {share_max} x n_lines | bool | flag |  |

### validation/flags/module_median_lines_not_low_lt_record.parquet - flag module_median_lines_not_low_lt: one row per set position with its numbers

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `module` | index of axis module of a set position | int32 | key |  |
| `median_lines_not_low` | median over members of the lines where comparisons side is not 1 | float32 | flag_record |  |
| `n_lines` | lines L | int16 | flag_record |  |

### validation/flags/module_read_sharing_share_ge.npy - flag module_read_sharing_share_ge: mask over module (true where the rule n_read_sharing_members >= {share_min} x n_genes and n_read_sharing_members > 0 holds)

Axes: module.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `mask` | flag module_read_sharing_share_ge: n_read_sharing_members >= {share_min} x n_genes and n_read_sharing_members > 0 | bool | flag |  |

### validation/flags/module_read_sharing_share_ge_record.parquet - flag module_read_sharing_share_ge: one row per set position with its numbers

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `module` | index of axis module of a set position | int32 | key |  |
| `n_read_sharing_members` | members in a read_sharing_pairs row with another member | int32 | flag_record |  |
| `n_genes` | members of the module | int32 | flag_record |  |

### validation/flags/vlist_dd_cc_share_rule.npy - flag vlist_dd_cc_share_rule: mask over vlist, dd (true where the rule isfinite(cc_share) and {safety} x cc_share < {share_max} and abs(mean_lfc) x (1 - {safety} x cc_share) >= {rest_min} holds)

Axes: vlist, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `mask` | flag vlist_dd_cc_share_rule: isfinite(cc_share) and {safety} x cc_share < {share_max} and abs(mean_lfc) x (1 - {safety} x cc_share) >= {rest_min} | bool | flag |  |

### validation/flags/vlist_dd_cc_share_rule_record.parquet - flag vlist_dd_cc_share_rule: one row per set position with its numbers

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `vlist` | index of axis vlist of a set position | int32 | key |  |
| `dd` | index of axis dd of a set position | int32 | key |  |
| `cc_share` | set_dd_cc_share at (vlist, dd) | float32 | flag_record |  |
| `mean_lfc` | set_dd_mean_lfc at (vlist, dd) | float32 | flag_record |  |

### validation/info.json - the validate stage's record

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `version` | VERSION of tahoemap/validate.py | int64 | design |  |
| `contract` | CONTRACT of tahoemap/validate.py | string | design |  |
| `parameters` | the stage's parameters (schema.parameters_record) and the read parameters Q_CUT, JACCARD_CO, min_active with their source path | json | statistic |  |
| `parameters.*` | one parameter value | json | statistic |  |
| `parameters.*.*` | the value or the source path of a read parameter | json | statistic |  |
| `counts` | lists per source, duplicate_list_ids, rows per file, enrichment_overlap_0, line_controls_no_drug | json | xref |  |
| `counts.*` | one count or record | json | xref |  |
| `counts.*.*` | one count of that record (a file name with an extension splits at its dot) | json | xref |  |
| `counts.*.*.*` | rows of a file whose name holds a dot | int64 | xref |  |
| `nan_counts` | values not computable (NaN) per unit | json | xref |  |
| `nan_counts.*` | NaN values of one unit (a unit name with an extension splits at its dot) | json | xref |  |
| `nan_counts.*.*` | NaN values of a unit whose name holds a dot | int64 | xref |  |
| `inputs_missing` | optional inputs absent: path and the units written empty | json | xref |  |
| `inputs_missing.*` | one absent input | json | xref |  |
| `inputs_missing.*.*` | its path or its units | json | xref |  |
| `inputs_missing.*.*.*` | one unit written empty | string | xref |  |
| `cc_share_w0_pred` | the prediction array used for set_dd_cc_share_w0 (xref/effects/cc_pred_W0.npy, or '' when absent) | string | xref |  |
| `with_suite_lists` | --with-suite-lists in force | bool | option_record |  |
| `flag_thresholds` | the flag thresholds in effect of the stage's flags | json | flag_record |  |
| `flag_thresholds.*` | the thresholds of one flag | json | flag_record |  |
| `flag_thresholds.*.*` | one threshold in effect | float64 | flag_record |  |
| `flag_tallies` | set positions per flag id of the stage | json | flag_tally |  |
| `flag_tallies.*` | positions where that flag is set | int64 | flag_tally |  |
| `minutes` | minutes the stage ran | float64 | run_fact |  |
| `peak_rss_mb` | peak resident memory of the process (MB) | float64 | run_fact |  |
| `temporaries_left` | temporary files that could not be removed | json | run_fact |  |
| `temporaries_left.*` | one path | string | run_fact |  |

### validation/line_controls.parquet - suite list: one row per (suite line control, token of its gene rule, drug-dose of a drug it names): the selectivity of the control's line group against the other lines

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `control` | position of the control in the suite file | int16 | key |  |
| `control_name` | the suite file's name text | string | xref |  |
| `source` | suite_list:control_sets | string | xref |  |
| `line_rule` | the control's line rule name as written in the suite file | string | xref |  |
| `geno_def` | the genotype definition used (-1 for baseline_high and line_names) | int32 | key_ref |  |
| `col` | baseline_high: the token (-1 otherwise; a rule matching several tokens writes one row per token, so the keys are (control, col, dd)) | int32 | key_ref |  |
| `dd` | drug-dose of a drug the control names | int32 | key_ref |  |
| `n_group` | lines in the group | int16 | xref |  |
| `n_other` | other measured lines | int16 | xref |  |
| `auroc_sel_z` | auroc of sel_z of the group lines against the other measured lines; ties 1/2 | float32 | xref |  |
| `log10_p_sel_z` | log10 of the permutation p (exact or Monte Carlo) | float32 | xref |  |
| `p_method` | 0 exact enumeration, 1 Monte Carlo | int8 | xref |  |
| `n_perm` | arrangements used | int32 | xref |  |
| `auroc_sel_z_unscaled` | the same on sel_z_unscaled | float32 | xref |  |
| `log10_p_sel_z_unscaled` | the same on sel_z_unscaled | float32 | xref |  |
| `auroc_response` | auroc of response_strength | float32 | xref |  |
| `auroc_response_uncorrected` | auroc of response_strength_uncorrected | float32 | xref |  |
| `top_lines` | the first 5 group lines by sel_z descending, ties by line | list<int32> | key_ref |  |
| `top_lines_n_tied_beyond` | keys.top_k n_tied_beyond | int16 | tie |  |
| `flags` | dd-level flag ids of record set at dd | list<string> | flag |  |

### validation/listed_pairs.parquet - suite list: one row per pair listed in the suite file's opposite_pairs: the distribution statistics of the cross cosines of the two lists, shared tokens left out

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `pair` | position of the pair in the suite file's opposite_pairs list | int16 | key |  |
| `source` | suite_list:control_sets | string | xref |  |
| `vlist_a` | the first list (-1 when absent) | int32 | key_ref |  |
| `vlist_b` | the second list (-1 when absent) | int32 | key_ref |  |
| `n_shared_dropped` | matched tokens in both lists (dropped from both) | int32 | xref |  |
| `n_a` | space rows of A \ B | int32 | xref |  |
| `n_b` | space rows of B \ A | int32 | xref |  |
| `median_cross_cos` | median of the n_a n_b cross cosines | float32 | xref |  |
| `frac_cross_neg` | share of cross cosines < 0 | float32 | xref |  |
| `auroc_anti` | auroc(-cross cosines, -random-pair cosines): P(cross cos < random-pair cos), ties 1/2 | float32 | xref |  |
| `mean_cross_cos` | (sum U over A \ B) . (sum U over B \ A) / (n_a n_b) | float32 | xref |  |
| `mean_cross_cos_half1` | the same on gene_unit_half1 (tokens finite in the half) | float32 | xref |  |
| `mean_cross_cos_half2` | the same on gene_unit_half2 | float32 | xref |  |
| `within_cos_a` | mean pair cosine of A \ B | float32 | xref |  |
| `within_cos_b` | mean pair cosine of B \ A | float32 | xref |  |
| `share_same_module` | cross pairs (a in A \ B, b in B \ A) with module(a) == module(b) > 0, / (n_a n_b) | float32 | xref |  |
| `share_opposite_arms` | of those same-module pairs, the share in an arms_opposite module with arm_code(a) = -arm_code(b) (NaN when none) | float32 | xref |  |
| `nodal_centroid_dist` | distance of the mean (x, y) of A \ B and of B \ A over tokens with finite coordinates / the map spread (sqrt of the summed variances of x and y over every token with finite coordinates) | float32 | xref |  |
| `signed_centroid_dist` | the same on (xs, ys) | float32 | xref |  |
| `nodal_mixing` | map_mixing on (x, y): mean over both sides of (share of the MAP_MIX_K nearest tokens from the other list) / (other list's share of the n - 1 other tokens) | float32 | xref |  |
| `signed_mixing` | map_mixing on (xs, ys) | float32 | xref |  |
| `n_tied_at_k` | tokens whose k-th nearest distance is shared by several tokens (slots shared fractionally) | int32 | tie |  |

### validation/metrics.json - counts of the run with their cuts stated in each entry ({cut, k, n})

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `version` | VERSION of tahoemap/validate.py | int64 | design |  |
| `lists` | per source: n_lists, counts with their cut ({cut, k, n}), medians of auroc_cos / auroc_abs | json | xref |  |
| `lists.*` | one source's record | json | xref |  |
| `lists.*.*` | one number or count object of that source | json | xref |  |
| `lists.*.*.*` | cut, k or n of a count object | float64 | xref |  |
| `enrichment` | enrichment rows and rows with log10_q < log10(Q_CUT) ({cut, k, n}); modules with a best list at q < Q_CUT per source | json | xref |  |
| `enrichment.*` | one number or count object | json | xref |  |
| `enrichment.*.*` | cut, k or n of a count object, or one source's record | json | xref |  |
| `enrichment.*.*.*` | cut, k or n of a source's count object | float64 | xref |  |
| `drug_class_check` | per class source, subset (all, active) and vectors (scaled, unscaled): n_dd, n_pairs_same, n_pairs_other, auroc, mean cosines of same-class and other pairs | json | xref |  |
| `drug_class_check.*` | one class source's record | json | xref |  |
| `drug_class_check.*.*` | one subset and vector pair of that source | json | xref |  |
| `drug_class_check.*.*.*` | one number of that subset | float64 | xref |  |
| `genotype` | units, testable units, pseudo units and per family the share of unit x gene response tests with log10_q_unit < log10(Q_CUT) ({cut, k, n}) | json | xref |  |
| `genotype.*` | one number or record | json | xref |  |
| `genotype.*.*` | one family's count object | json | xref |  |
| `genotype.*.*.*` | cut, k or n of it | float64 | xref |  |
| `relations` | relations pairs, and pairs by number of listed links (0, 1, 2 or more) | json | xref |  |
| `relations.*` | one number or record | json | xref |  |
| `relations.*.*` | pairs with that number of listed links | int64 | xref |  |
| `comparisons` | the counts of comparisons/controls.json (copied) | json | statistic |  |
| `comparisons.*` | one record of that file | json | statistic |  |
| `comparisons.*.*` | one record or list of it | json | statistic |  |
| `comparisons.*.*.*` | one value or list of it | json | statistic |  |
| `comparisons.*.*.*.*` | one value of a list | json | statistic |  |
| `comparisons_info` | the records sets, families, level and level_dd of comparisons/info.json (copied) | json | statistic |  |
| `comparisons_info.*` | one record of that file | json | statistic |  |
| `comparisons_info.*.*` | one value or record of it | json | statistic |  |
| `comparisons_info.*.*.*` | one value or record of it | json | statistic |  |
| `comparisons_info.*.*.*.*` | one value | json | statistic |  |

### validation/module_classes.parquet - one row per (module, class with at least one drug-dose): the class's drug-doses among the module's largest and smallest module_pooled_z and a Mann-Whitney test of their z

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `module` | module | int32 | key_ref |  |
| `vclass` | class | int32 | key_ref |  |
| `n_dd` | n_c: class drug-doses with a finite module_pooled_z | int32 | xref |  |
| `n_in_top` | class drug-doses among the module's first MOD_TOP_DD by module_pooled_z descending | int16 | xref |  |
| `n_in_bottom` | class drug-doses among the module's first MOD_TOP_DD by module_pooled_z ascending | int16 | xref |  |
| `n_z_ge` | class drug-doses with z >= MOD_Z | int32 | xref |  |
| `n_z_le` | class drug-doses with z <= -MOD_Z | int32 | xref |  |
| `n_drugs_z_ge` | distinct drugs among the n_z_ge drug-doses | int32 | xref |  |
| `n_drugs_z_le` | distinct drugs among the n_z_le drug-doses | int32 | xref |  |
| `max_z` | largest z over the class drug-doses | float32 | xref |  |
| `min_z` | smallest z over the class drug-doses | float32 | xref |  |
| `mean_z` | mean z over the class drug-doses | float32 | xref |  |
| `auroc_z` | auroc(z over the class, z over the other drug-doses); ties 1/2 | float32 | xref |  |
| `log10_p` | Mann-Whitney two-sided (tie-corrected normal statistic, common.log10_p_from_z) | float32 | xref |  |
| `log10_q` | Benjamini-Hochberg over every row of the file | float32 | xref |  |
| `max_z_unscaled` | max_z on module_pooled_z_unscaled | float32 | xref |  |
| `min_z_unscaled` | min_z on module_pooled_z_unscaled | float32 | xref |  |
| `mean_z_unscaled` | mean_z on module_pooled_z_unscaled | float32 | xref |  |
| `auroc_z_unscaled` | auroc_z on module_pooled_z_unscaled | float32 | xref |  |
| `log10_p_unscaled` | log10_p on module_pooled_z_unscaled | float32 | xref |  |
| `n_dd_flagged` | class drug-doses with z >= MOD_Z or z <= -MOD_Z and at least one dd-level flag of record | int32 | flag_tally |  |
| `top_n_tied_beyond` | keys.top_k n_tied_beyond of the module's top set | int16 | tie |  |
| `bottom_n_tied_beyond` | keys.top_k n_tied_beyond of the module's bottom set | int16 | tie |  |

### validation/module_classes_parts.json - row groups of the partitioned table module_classes.parquet (common.PartWriter)

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `format` | sidecar format (1) | int64 | design |  |
| `key` | the partition key column ('module') | string | design |  |
| `rows` | rows of the table | int64 | xref |  |
| `row_groups` | one record per row group, in file order | json | xref |  |
| `row_groups.*` | one row group: rows and key range | json | xref |  |
| `row_groups.*.rows` | rows of the row group | int64 | xref |  |
| `row_groups.*.key_lo` | smallest module of the row group | int64 | xref |  |
| `row_groups.*.key_hi` | largest module of the row group | int64 | xref |  |

### validation/module_organs.parquet - one row per (module, organ): the module's core lines in the organ, hypergeometric test over the lines with a recorded organ

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `module` | module | int32 | key_ref |  |
| `organ` | organ code | int16 | key_ref |  |
| `k` | core lines of the module in the organ | int16 | xref |  |
| `n_core_known` | core lines with a recorded organ | int16 | xref |  |
| `b` | lines of the organ | int16 | xref |  |
| `n_known` | lines with a recorded organ | int16 | xref |  |
| `expected` | n_core_known b / n_known | float32 | xref |  |
| `log10_p` | hypergeom.logsf(k - 1, n_known, b, n_core_known) / ln 10 (0 for k = 0) | float32 | xref |  |
| `log10_q` | Benjamini-Hochberg over every row of the file | float32 | xref |  |

### validation/modules.csv - one row per module: its members, the overlap test of each source's list with the smallest p over the module's units, read-sharing counts, line counts and chromosome Y counts

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `module` | module | int32 | key |  |
| `n_genes` | members (graph/modules.parquet) | int32 | statistic |  |
| `n_plus` | members on arm_code 1 (graph/modules.parquet) | int32 | statistic |  |
| `n_minus` | members on arm_code -1 (graph/modules.parquet) | int32 | statistic |  |
| `top_plus` | the first MOD_TOP_GENES members of arm_code 1 in graph member_order (abs axis_proj descending, col), ';'-joined | string | key_ref |  |
| `top_minus` | the first MOD_TOP_GENES members of arm_code -1 in graph member_order, ';'-joined | string | key_ref |  |
| `top_plus_n_tied_beyond` | members beyond the cut with the abs axis_proj of the last listed one | int16 | tie |  |
| `top_minus_n_tied_beyond` | members beyond the cut with the abs axis_proj of the last listed one | int16 | tie |  |
| `top_plus_n_flagged` | listed members with at least one gene-level flag of record | int8 | flag_tally |  |
| `top_minus_n_flagged` | listed members with at least one gene-level flag of record | int8 | flag_tally |  |
| `best_published_vlist` | the list of source published with the smallest log10_p among the module's enrichment rows (ties: members_digest, then vlist); -1 when none | int32 | xref |  |
| `best_published_arm_code` | its unit's arm_code (0 when none) | int8 | xref |  |
| `best_published_overlap` | its overlap (0 when none) | int32 | xref |  |
| `best_published_fold` | its fold (NaN when none) | float64 | xref |  |
| `best_published_log10_p` | its log10 p (NaN when none) | float32 | xref |  |
| `best_published_log10_q` | its log10 q (NaN when none) | float32 | xref |  |
| `best_published_n_tied` | enrichment rows of source published of the module with the same log10_p (0 when none) | int16 | xref |  |
| `best_hallmark_vlist` | the list of source hallmark with the smallest log10_p among the module's enrichment rows (ties: members_digest, then vlist); -1 when none | int32 | xref |  |
| `best_hallmark_arm_code` | its unit's arm_code (0 when none) | int8 | xref |  |
| `best_hallmark_overlap` | its overlap (0 when none) | int32 | xref |  |
| `best_hallmark_fold` | its fold (NaN when none) | float64 | xref |  |
| `best_hallmark_log10_p` | its log10 p (NaN when none) | float32 | xref |  |
| `best_hallmark_log10_q` | its log10 q (NaN when none) | float32 | xref |  |
| `best_hallmark_n_tied` | enrichment rows of source hallmark of the module with the same log10_p (0 when none) | int16 | xref |  |
| `best_reactome_vlist` | the list of source reactome with the smallest log10_p among the module's enrichment rows (ties: members_digest, then vlist); -1 when none | int32 | xref |  |
| `best_reactome_arm_code` | its unit's arm_code (0 when none) | int8 | xref |  |
| `best_reactome_overlap` | its overlap (0 when none) | int32 | xref |  |
| `best_reactome_fold` | its fold (NaN when none) | float64 | xref |  |
| `best_reactome_log10_p` | its log10 p (NaN when none) | float32 | xref |  |
| `best_reactome_log10_q` | its log10 q (NaN when none) | float32 | xref |  |
| `best_reactome_n_tied` | enrichment rows of source reactome of the module with the same log10_p (0 when none) | int16 | xref |  |
| `best_hgnc_group_vlist` | the list of source hgnc_group with the smallest log10_p among the module's enrichment rows (ties: members_digest, then vlist); -1 when none | int32 | xref |  |
| `best_hgnc_group_arm_code` | its unit's arm_code (0 when none) | int8 | xref |  |
| `best_hgnc_group_overlap` | its overlap (0 when none) | int32 | xref |  |
| `best_hgnc_group_fold` | its fold (NaN when none) | float64 | xref |  |
| `best_hgnc_group_log10_p` | its log10 p (NaN when none) | float32 | xref |  |
| `best_hgnc_group_log10_q` | its log10 q (NaN when none) | float32 | xref |  |
| `best_hgnc_group_n_tied` | enrichment rows of source hgnc_group of the module with the same log10_p (0 when none) | int16 | xref |  |
| `best_other_vlist` | the list of source other with the smallest log10_p among the module's enrichment rows (ties: members_digest, then vlist); -1 when none | int32 | xref |  |
| `best_other_arm_code` | its unit's arm_code (0 when none) | int8 | xref |  |
| `best_other_overlap` | its overlap (0 when none) | int32 | xref |  |
| `best_other_fold` | its fold (NaN when none) | float64 | xref |  |
| `best_other_log10_p` | its log10 p (NaN when none) | float32 | xref |  |
| `best_other_log10_q` | its log10 q (NaN when none) | float32 | xref |  |
| `best_other_n_tied` | enrichment rows of source other of the module with the same log10_p (0 when none) | int16 | xref |  |
| `best_suite_vlist` | the list of source suite with the smallest log10_p among the module's enrichment rows (ties: members_digest, then vlist); -1 when none | int32 | xref |  |
| `best_suite_arm_code` | its unit's arm_code (0 when none) | int8 | xref |  |
| `best_suite_overlap` | its overlap (0 when none) | int32 | xref |  |
| `best_suite_fold` | its fold (NaN when none) | float64 | xref |  |
| `best_suite_log10_p` | its log10 p (NaN when none) | float32 | xref |  |
| `best_suite_log10_q` | its log10 q (NaN when none) | float32 | xref |  |
| `best_suite_n_tied` | enrichment rows of source suite of the module with the same log10_p (0 when none) | int16 | xref |  |
| `n_lists_q_lt` | enrichment rows of the module with log10_q < log10(Q_CUT) | int32 | xref |  |
| `n_read_sharing_members` | members in a read_sharing_pairs row with another member | int32 | xref |  |
| `n_read_sharing_groups` | connected groups (2 or more members) of those pairs | int32 | xref |  |
| `median_lines_not_low` | median over members of the lines where comparisons gene_line/side != 1 | float32 | statistic |  |
| `n_core_lines` | lines where at least LINEAGE_CORE of the members have side != 1 | int16 | statistic |  |
| `core_lines` | those lines, line ascending, ';'-joined | string | key_ref |  |
| `n_chry_members` | members whose reference chrom is Y or chrY | int32 | xref |  |
| `flags` | ids of the module flags set (flags.ids_column) | string | flag |  |

### validation/report.md - the first rows of each validation table (k of N, the file holding all N named), the design facts and the files

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `*` | generated report text; the list, class and record texts it shows sit in Cross-reference lines and Xref columns (role xref: source text quoted verbatim), the suite's own words outside them are checked by test_validate_rules::report_marks | string | xref |  |

### validation/set_dd_cc_share.npy - min(abs(pred) / abs(lfc), 1) where pred and lfc share their sign and lfc != 0, 0 where the signs differ or lfc == 0; pred = mean of xref cc_pred over the list tokens where cc_pred and DD_lfc are finite, lfc = mean of DD_lfc over the same tokens

Axes: vlist, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | min(abs(pred) / abs(lfc), 1) where pred and lfc share their sign and lfc != 0, 0 where the signs differ or lfc == 0; pred = mean of xref cc_pred over the list tokens where cc_pred and DD_lfc are finite, lfc = mean of DD_lfc over the same tokens | float32 | xref |  |

### validation/set_dd_cc_share_w0.npy - the same with cc_pred_W0 and DD_lfc_W0

Axes: vlist, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | the same with cc_pred_W0 and DD_lfc_W0 | float32 | xref |  |

### validation/set_dd_mean_lfc.npy - mean of DD_lfc[d, t] over the matched tokens with a finite value

Axes: vlist, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | mean of DD_lfc[d, t] over the matched tokens with a finite value | float32 | xref |  |

### validation/set_dd_mean_lfc_w0.npy - the same of DD_lfc_W0

Axes: vlist, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | the same of DD_lfc_W0 | float32 | xref |  |

### validation/set_dd_mean_z.npy - mean of DD_z[d, t] over the list's matched tokens with a finite value

Axes: vlist, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | mean of DD_z[d, t] over the list's matched tokens with a finite value | float32 | xref |  |

### validation/set_dd_mean_z_unscaled.npy - the same of DD_z_unscaled (the uncorrected counterpart)

Axes: vlist, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | the same of DD_z_unscaled (the uncorrected counterpart) | float32 | xref |  |

### validation/set_dd_n_finite.npy - tokens entering set_dd_mean_z

Axes: vlist, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | tokens entering set_dd_mean_z | int32 | xref |  |

### validation/set_pairs.parquet - every pair of lists once (vlist_a < vlist_b): shared tokens and, with the shared tokens left out of both lists, the mean cross cosine, module sharing and map centroid distances

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `vlist_a` | the first list (vlist_a < vlist_b) | int32 | key_ref |  |
| `vlist_b` | the second list | int32 | key_ref |  |
| `n_shared` | matched tokens in both lists | int32 | xref |  |
| `jaccard` | n_shared / matched tokens in either list (NaN when both are empty) | float32 | xref |  |
| `n_a_excl` | space rows of A \ B (shared tokens dropped from both lists) | int32 | xref |  |
| `n_b_excl` | space rows of B \ A | int32 | xref |  |
| `mean_cross_cos` | (sum U over A \ B) . (sum U over B \ A) / (n_a n_b) | float32 | xref |  |
| `mean_cross_cos_half1` | the same on gene_unit_half1 (tokens finite in the half) | float32 | xref |  |
| `mean_cross_cos_half2` | the same on gene_unit_half2 | float32 | xref |  |
| `share_same_module` | cross pairs (a in A \ B, b in B \ A) with module(a) == module(b) > 0, / (n_a n_b) | float32 | xref |  |
| `share_opposite_arms` | of those same-module pairs, the share in an arms_opposite module with arm_code(a) = -arm_code(b) (NaN when none) | float32 | xref |  |
| `nodal_centroid_dist` | distance of the mean (x, y) of A \ B and of B \ A over tokens with finite coordinates / the map spread (sqrt of the summed variances of x and y over every token with finite coordinates) | float32 | xref |  |
| `signed_centroid_dist` | the same on (xs, ys) | float32 | xref |  |

### validation/set_pairs_parts.json - row groups of the partitioned table set_pairs.parquet (common.PartWriter)

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `format` | sidecar format (1) | int64 | design |  |
| `key` | the partition key column ('vlist_a') | string | design |  |
| `rows` | rows of the table | int64 | statistic |  |
| `row_groups` | one record per row group, in file order | json | statistic |  |
| `row_groups.*` | one row group: rows and key range | json | statistic |  |
| `row_groups.*.rows` | rows of the row group | int64 | statistic |  |
| `row_groups.*.key_lo` | smallest vlist_a of the row group | int64 | key_ref |  |
| `row_groups.*.key_hi` | largest vlist_a of the row group | int64 | key_ref |  |

### validation/sets.parquet - one row per gene list of every source read: its tokens, their cosines in the vector space against random token pairs and random token sets, its halves, its top module and its drug-doses with the largest and smallest mean z

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `vlist` | list index: position in the order (source_code, list_id, members_digest) | int32 | key |  |
| `source` | the source's name as the stage records it: published, hallmark, reactome, hgnc_group, the reference source text, or (only with --with-suite-lists) the name of the lists compiled for this suite | string | xref |  |
| `source_code` | 0 published, 1 hallmark, 2 reactome, 3 hgnc_group, 4 other reference source, 5 a list compiled for this suite (only with --with-suite-lists) | int8 | xref |  |
| `list_id` | identifier of the list in its source | string | xref |  |
| `list_name` | name of the list in its source ('' when the source gives none) | string | xref |  |
| `citation` | citation text of the source ('' when the source gives none) | string | xref |  |
| `n_listed` | symbols (or set size) the source lists | int32 | xref |  |
| `n_symbols_matched` | listed names matched to at least one token (label_rule symbol_tokens for source codes 1-4, symbol_match_published_list for 0 and 5) | int32 | xref |  |
| `n_symbols_multi` | listed names matched to two or more tokens (label_rule symbol_tokens for source codes 1-4, symbol_match_published_list for 0 and 5) | int32 | xref |  |
| `n_tokens` | matched tokens (label_rule symbol_tokens for source codes 1-4, symbol_match_published_list for 0 and 5) | int32 | xref |  |
| `n_in_space` | matched tokens with a finite embed/gene_unit row | int32 | xref |  |
| `n_no_vector` | matched tokens without a finite embed/gene_unit row | int32 | xref |  |
| `members_digest` | blake2b (8 bytes, hex) of the sorted tie representatives of the matched tokens (int32 little-endian) | string | xref |  |
| `mean_cos` | mean of the cosines of the n_in_space (n_in_space - 1) / 2 token pairs | float32 | xref |  |
| `median_cos` | median of those cosines | float32 | xref |  |
| `frac_pos` | share of those cosines > 0 | float32 | xref |  |
| `auroc_cos` | auroc(pair cosines, cosines of RANDOM_PAIRS random token pairs); ties count 1/2 | float32 | xref |  |
| `auroc_abs` | auroc(abs pair cosines, abs random-pair cosines) | float32 | xref |  |
| `log10_p_random_cos` | log10((1 + #(null auroc_cos >= auroc_cos)) / (1 + NULL_SETS)) over NULL_SETS random token sets of the list's n_in_space | float32 | xref |  |
| `log10_p_random_abs` | the same for auroc_abs | float32 | xref |  |
| `mean_cos_half1` | (abs(sum v)^2 - sum abs(v)^2) / (n (n - 1)) over the list tokens with a finite gene_unit_half1 row | float32 | xref |  |
| `mean_cos_half2` | the same on gene_unit_half2 | float32 | xref |  |
| `top_module` | module holding the most list tokens; the smallest module among equal counts; 0 when none | int32 | xref |  |
| `top_module_n` | list tokens in top_module | int32 | xref |  |
| `top_module_n_tied` | modules with the same count as top_module (1 when alone) | int16 | xref |  |
| `top_module_share` | top_module_n / n_in_space | float32 | xref |  |
| `top_module_genome_share` | n_genes of top_module / n_v | float32 | xref |  |
| `top_module_arm_share` | max(list tokens on arm_code 1, on arm_code -1) / top_module_n within top_module (1 for single-armed modules) | float32 | xref |  |
| `n_dd_finite` | drug-doses with a finite set_dd_mean_z | int32 | xref |  |
| `dd_up` | the first SET_TOP_DD drug-doses by set_dd_mean_z descending, ties by dd (keys.top_k; finite values only) | list<int32> | xref |  |
| `dd_down` | the first SET_TOP_DD drug-doses by set_dd_mean_z ascending, ties by dd | list<int32> | xref |  |
| `dd_up_mean_z` | set_dd_mean_z at dd_up | list<float32> | xref |  |
| `dd_down_mean_z` | set_dd_mean_z at dd_down | list<float32> | xref |  |
| `dd_up_mean_z_unscaled` | set_dd_mean_z_unscaled at dd_up | list<float32> | xref |  |
| `dd_down_mean_z_unscaled` | set_dd_mean_z_unscaled at dd_down | list<float32> | xref |  |
| `dd_up_cc_share` | set_dd_cc_share at dd_up | list<float32> | xref |  |
| `dd_down_cc_share` | set_dd_cc_share at dd_down | list<float32> | xref |  |
| `dd_up_n_tied_beyond` | drug-doses after the last of dd_up with its set_dd_mean_z | int32 | xref |  |
| `dd_down_n_tied_beyond` | drug-doses after the last of dd_down with its set_dd_mean_z | int32 | xref |  |
| `dd_up_flags` | per drug-dose of dd_up: the dd-level flag ids of record set there (';'-joined, flags.ids_column) | list<string> | flag |  |
| `dd_down_flags` | per drug-dose of dd_down: the dd-level flag ids of record set there | list<string> | flag |  |
| `dd_up_n_flagged` | drug-doses of dd_up with at least one dd-level flag of record | int8 | flag_tally |  |
| `dd_down_n_flagged` | drug-doses of dd_down with at least one dd-level flag of record | int8 | flag_tally |  |
| `rank_auroc_cos` | 1-based rank by (auroc_cos descending, NaN last, members_digest) | int32 | xref |  |
| `rank_tie_group` | keys.sort_with_ties group over (auroc_cos, members_digest) (-1 when alone) | int32 | xref |  |
| `rank_tie_size` | size of that group (1 when alone) | int32 | xref |  |

### validation/unit_list_tests.parquet - one row per (genotype unit, list): the unit's per-gene contrast over the list's tokens against the other tokens

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `geno_unit` | genotype unit | int32 | key_ref |  |
| `vlist` | list | int32 | key_ref |  |
| `family` | 0 definition unit, 1 pseudo unit (the BH family) | int8 | xref |  |
| `n` | list tokens with a finite T | int32 | xref |  |
| `n_other` | other tokens with a finite T | int32 | xref |  |
| `mean_T` | mean of T over the list tokens with a finite value | float32 | xref |  |
| `auroc_T` | (rank sum of the list tokens - n (n + 1) / 2) / (n (N_u - n)) of T, average ranks | float32 | xref |  |
| `log10_p` | two-sided Mann-Whitney normal statistic with the tie-corrected variance (common.log10_p_from_z) | float32 | xref |  |
| `log10_q` | Benjamini-Hochberg over the rows of the row's family | float32 | xref |  |
| `n_q_lt` | list tokens with log10_q_unit < log10(Q_CUT) | int32 | xref |  |
| `mean_T_strat` | mean of T_strat (the organ-stratified twin) over the list tokens with a finite value | float32 | xref |  |
| `auroc_T_strat` | (rank sum of the list tokens - n (n + 1) / 2) / (n (N_u - n)) of T_strat (the organ-stratified twin), average ranks | float32 | xref |  |
| `log10_p_strat` | two-sided Mann-Whitney normal statistic with the tie-corrected variance (common.log10_p_from_z) | float32 | xref |  |
| `log10_q_strat` | Benjamini-Hochberg over the rows of the row's family | float32 | xref |  |
| `mean_T_unscaled` | mean of T_unscaled (the uncorrected counterpart) over the list tokens with a finite value | float32 | xref |  |
| `auroc_T_unscaled` | (rank sum of the list tokens - n (n + 1) / 2) / (n (N_u - n)) of T_unscaled (the uncorrected counterpart), average ranks | float32 | xref |  |
| `log10_p_unscaled` | two-sided Mann-Whitney normal statistic with the tie-corrected variance (common.log10_p_from_z) | float32 | xref |  |
| `log10_q_unscaled` | Benjamini-Hochberg over the rows of the row's family | float32 | xref |  |

### validation/unit_list_tests_parts.json - row groups of the partitioned table unit_list_tests.parquet (common.PartWriter)

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `format` | sidecar format (1) | int64 | design |  |
| `key` | the partition key column ('geno_unit') | string | design |  |
| `rows` | rows of the table | int64 | xref |  |
| `row_groups` | one record per row group, in file order | json | xref |  |
| `row_groups.*` | one row group: rows and key range | json | xref |  |
| `row_groups.*.rows` | rows of the row group | int64 | xref |  |
| `row_groups.*.key_lo` | smallest geno_unit of the row group | int64 | xref |  |
| `row_groups.*.key_hi` | largest geno_unit of the row group | int64 | xref |  |

### Parameters

| parameter | value | unit | definition |
|---|---|---|---|
| `ARM_BLOCK_BYTES` | 80 | bytes | need(): bytes held per row of an arm_gene_list_cos compute block (measured) |
| `ARM_BLOCK_ROWS` | 65536 | rows | arm_gene_list_cos: rows computed at once (memory only) |
| `ARM_FILE_ROW_BYTES` | 17 | bytes | need(): bytes per arm_gene_list_cos row in the file (measured) |
| `ARM_GROUP_BYTES` | 300 | bytes | need(): bytes held per row of an arm_gene_list_cos row group being written: the frame, the Arrow table and the parquet writer's buffers (measured RSS) |
| `ARM_GROUP_ROWS` | 262144 | rows | arm_gene_list_cos: rows per row group of the file (at least one token's rows) |
| `AUROC_CUT` | 0.6 | AUROC | metrics counts: lists with auroc_cos >= AUROC_CUT |
| `ENR_CELL_BYTES` | 40 | bytes | need(): bytes per module unit x list of the enrichment phase (overlap, log10_p, BH copies, log10_q) |
| `ENR_ROW_BYTES` | 800 | bytes | need(): bytes per enrichment row while the rows are built and sorted (measured) |
| `ENR_TABLE_ROW_BYTES` | 300 | bytes | need(): bytes per enrichment row of the table kept for the later phases |
| `LINEAGE_CORE` | 0.5 | share | a line is a core line of a module when at least this share of the members are not low there |
| `LINE_PERM` | 2000 | arrangements | line controls: exact enumeration when C(n, k) - 1 <= LINE_PERM, else LINE_PERM random arrangements |
| `MAP_MIX_K` | 5 | tokens | nearest map neighbours per token in map_mixing |
| `MOD_TOP_DD` | 10 | drug-doses | module x class: drug-doses counted among the module's MOD_TOP_DD largest (smallest) module_pooled_z |
| `MOD_TOP_GENES` | 8 | tokens | members per arm in the top_plus / top_minus columns of modules.csv |
| `MOD_Z` | 3.0 | z | module x class: drug-doses of the class with module_pooled_z >= MOD_Z (<= -MOD_Z) are counted |
| `NAME_CHARS` | 60 | characters | report: list and class names longer than this are shown as their first NAME_CHARS - 1 characters and an ellipsis |
| `NB_TABLE_MAX` | 200 | rows | report section 4: drug-dose pairs shown by share |
| `NULL_SETS` | 200 | sets | random token sets per list size for the random-set p of a list |
| `PAIR_BLOCK_MAX` | 256 | lists | lists per compute block of set_pairs (memory only) |
| `PAIR_ROW_BYTES` | 64 | bytes | need(): bytes per set_pairs row |
| `P_RANDOM_CUT` | 0.05 | p | metrics counts: lists with random-set p <= P_RANDOM_CUT |
| `RANDOM_PAIRS` | 20000 | pairs | random token pairs of the background distribution of cosines |
| `REPORT_LISTS` | 12 | rows | report section 1: lists shown per source |
| `REPORT_MODULES` | 20 | rows | report section 5: modules shown by n_genes |
| `REPORT_PAIRS` | 25 | rows | report sections 2 and 6: pairs shown |
| `REPORT_ROWS` | 25 | rows | report sections 3, 7, 8: rows shown per table |
| `SET_TOP_DD` | 5 | drug-doses | drug-doses per list in the dd_up / dd_down columns |
| `ULT_CELL_BYTES` | 125 | bytes | need(): bytes per genotype unit x list of the unit_list_tests phase (measured) |
| `X_ROWS_PER_TOKEN` | 400 | rows | need(): arm_gene_list_cos rows per token when the inputs are not there to count them |

### Flag thresholds in effect

| Flags: flag id | threshold | value | option |
|---|---|---|---|
| `module_chry_members_ge` | n_any | 3 | - |
| `module_chry_members_ge` | n_min | 2 | - |
| `module_chry_members_ge` | share_min | 0.1 | - |
| `module_median_lines_not_low_lt` | share_max | 0.6 | - |
| `module_read_sharing_share_ge` | share_min | 0.2 | - |
| `vlist_dd_cc_share_rule` | rest_min | 0.263034 | - |
| `vlist_dd_cc_share_rule` | safety | 2 | - |
| `vlist_dd_cc_share_rule` | share_max | 0.5 | - |

## Files and columns of the genotype part

The sections of `schema.readme("xref")` (the same as `xref/README.md` of a run) that describe `xref/genotype/`.

### xref/genotype/baseline/D.npy - baseline test of the unit: contrast of the kind's values (other minus low: cmp minus alt) over the lines with a finite value (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: contrast of the kind's values (other minus low: cmp minus alt) over the lines with a finite value (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/T.npy - baseline test of the unit: T_unscaled / lambda (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: T_unscaled / lambda (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/T_strat.npy - baseline test of the unit: T with arrangements inside organ strata (lines without an organ each their own stratum) (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: T with arrangements inside organ strata (lines without an organ each their own stratum) (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/T_unscaled.npy - baseline test of the unit: (stat_0 - mean) / SD of the statistic over the arrangements (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: (stat_0 - mean) / SD of the statistic over the arrangements (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_n_arr.npy - baseline test of the unit: log10 of the arrangements over the target's used lines (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: log10 of the arrangements over the target's used lines (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_n_arr_strat.npy - baseline test of the unit: log10 of the stratified arrangements over the target's used lines (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: log10 of the stratified arrangements over the target's used lines (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_p.npy - baseline test of the unit: guarded p: log10_p_own where own_used, else log10_p_pooled (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: guarded p: log10_p_own where own_used, else log10_p_pooled (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_p_empirical.npy - baseline test of the unit: log10((1 + cnt) / (1 + n)) of the pooled null (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: log10((1 + cnt) / (1 + n)) of the pooled null (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_p_own.npy - baseline test of the unit: log10((1 + k) / (1 + np)) of the target's own arrangements (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: log10((1 + k) / (1 + np)) of the target's own arrangements (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_p_pooled.npy - baseline test of the unit: pooled-null p with the generalized-Pareto tail (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: pooled-null p with the generalized-Pareto tail (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_p_strat.npy - baseline test of the unit: guarded p of the stratified test (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: guarded p of the stratified test (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_p_unscaled.npy - baseline test of the unit: the same with lambda = 1 (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: the same with lambda = 1 (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_q.npy - baseline test of the unit: Benjamini-Hochberg over the finite values of the kind of the unit's family (definition units, pseudo units) (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: Benjamini-Hochberg over the finite values of the kind of the unit's family (definition units, pseudo units) (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_q_strat.npy - baseline test of the unit: Benjamini-Hochberg of log10_p_strat over the family (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: Benjamini-Hochberg of log10_p_strat over the family (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/log10_q_unit.npy - baseline test of the unit: Benjamini-Hochberg over the unit's row (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: Benjamini-Hochberg over the unit's row (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/baseline/n_alt_used.npy - baseline test of the unit: alt lines with a finite value (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: alt lines with a finite value (comparisons.test_groups) | int16 | xref |  |

### xref/genotype/baseline/n_cmp_used.npy - baseline test of the unit: cmp lines with a finite value (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: cmp lines with a finite value (comparisons.test_groups) | int16 | xref |  |

### xref/genotype/baseline/own_used.npy - baseline test of the unit: the guard replaced the pooled p by the own p (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | baseline test of the unit: the guard replaced the pooled p by the own p (comparisons.test_groups) | bool | xref |  |

### xref/genotype/cells/D.npy - cells test of the unit: contrast of the kind's values (other minus low: cmp minus alt) over the lines with a finite value (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: contrast of the kind's values (other minus low: cmp minus alt) over the lines with a finite value (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/D_uncorrected.npy - cells test of the unit: the same of the uncorrected values (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: the same of the uncorrected values (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/T.npy - cells test of the unit: T_unscaled / lambda (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: T_unscaled / lambda (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/T_strat.npy - cells test of the unit: T with arrangements inside organ strata (lines without an organ each their own stratum) (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: T with arrangements inside organ strata (lines without an organ each their own stratum) (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/T_uncorrected.npy - cells test of the unit: the test on the uncorrected values (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: the test on the uncorrected values (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/T_unscaled.npy - cells test of the unit: (stat_0 - mean) / SD of the statistic over the arrangements (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: (stat_0 - mean) / SD of the statistic over the arrangements (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_n_arr.npy - cells test of the unit: log10 of the arrangements over the target's used lines (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: log10 of the arrangements over the target's used lines (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_p.npy - cells test of the unit: guarded p: log10_p_own where own_used, else log10_p_pooled (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: guarded p: log10_p_own where own_used, else log10_p_pooled (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_p_empirical.npy - cells test of the unit: log10((1 + cnt) / (1 + n)) of the pooled null (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: log10((1 + cnt) / (1 + n)) of the pooled null (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_p_own.npy - cells test of the unit: log10((1 + k) / (1 + np)) of the target's own arrangements (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: log10((1 + k) / (1 + np)) of the target's own arrangements (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_p_pooled.npy - cells test of the unit: pooled-null p with the generalized-Pareto tail (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: pooled-null p with the generalized-Pareto tail (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_p_strat.npy - cells test of the unit: guarded p of the stratified test (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: guarded p of the stratified test (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_p_uncorrected.npy - cells test of the unit: its guarded p (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: its guarded p (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_p_unscaled.npy - cells test of the unit: the same with lambda = 1 (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: the same with lambda = 1 (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_q.npy - cells test of the unit: Benjamini-Hochberg over the finite values of the kind of the unit's family (definition units, pseudo units) (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: Benjamini-Hochberg over the finite values of the kind of the unit's family (definition units, pseudo units) (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_q_strat.npy - cells test of the unit: Benjamini-Hochberg of log10_p_strat over the family (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: Benjamini-Hochberg of log10_p_strat over the family (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_q_uncorrected.npy - cells test of the unit: Benjamini-Hochberg of log10_p_uncorrected over the family (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: Benjamini-Hochberg of log10_p_uncorrected over the family (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/log10_q_unit.npy - cells test of the unit: Benjamini-Hochberg over the unit's row (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: Benjamini-Hochberg over the unit's row (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/cells/n_alt_used.npy - cells test of the unit: alt lines with a finite value (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: alt lines with a finite value (comparisons.test_groups) | int16 | xref |  |

### xref/genotype/cells/n_cmp_used.npy - cells test of the unit: cmp lines with a finite value (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: cmp lines with a finite value (comparisons.test_groups) | int16 | xref |  |

### xref/genotype/cells/own_used.npy - cells test of the unit: the guard replaced the pooled p by the own p (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | cells test of the unit: the guard replaced the pooled p by the own p (comparisons.test_groups) | bool | xref |  |

### xref/genotype/cset_records.parquet - one row per comparisons low-count set: its side lines with metadata and with a record of one of its genes

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `cset` | comparisons low-count set | int32 | key |  |
| `n_low_recorded` | low-side lines with metadata | int16 | xref |  |
| `n_other_recorded` | other-side lines with metadata | int16 | xref |  |
| `n_low_gene_record` | low-side lines with a record of at least one of the set's genes (through the records' cols) | int16 | xref |  |
| `n_other_gene_record` | other-side lines with a record of at least one of the set's genes | int16 | xref |  |
| `variant_types` | the distinct rec_variant_type texts of those records, code-point order | list<string> | xref |  |
| `n_low_gene_record_by_type` | per text of variant_types: low-side lines with such a record | list<int32> | xref |  |
| `n_other_gene_record_by_type` | per text of variant_types: other-side lines with such a record | list<int32> | xref |  |

### xref/genotype/definitions.parquet - one row per (recorded gene, kind, recorded value): the lines with such a record (alt) and the recorded lines without any record of the gene (cmp)

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `geno_def` | definition index: position in (n_alt, n_cmp, alt line keys, cmp line keys, kind, value text, gene text) | int32 | key |  |
| `def_tie` | the definition's geno_unit (definitions of one line partition form a tie group) | int32 | tie |  |
| `geno_unit` | the unit with the same (alt, cmp) | int32 | key_ref |  |
| `gene_text` | the gene text as recorded | string | xref |  |
| `cols` | tokens of gene_text (symbol_tokens) | list<int32> | xref |  |
| `kind` | 0 any record, 1 inferred effect, 2 variant type, 3 zygosity, 4 change, 5 codon of a substitution, 6 gene type, 7 suite hotspot | int8 | xref |  |
| `value_text` | the recorded value ('' for kind 0) | string | xref |  |
| `source` | cell_line_metadata, or (only with --with-suite-lists, kind 7) the name of the hotspot list compiled for this suite | string | xref |  |
| `n_alt` | lines with a record of the gene matching the rule | int16 | xref |  |
| `n_cmp` | recorded lines with no record of the gene | int16 | xref |  |
| `n_neither` | recorded lines with a record of the gene not matching the rule | int16 | xref |  |
| `alt_lines` | the alt side, line ascending | list<int32> | key_ref |  |
| `cmp_lines` | the cmp side, line ascending | list<int32> | key_ref |  |
| `n_alt_organs` | distinct organ codes among alt lines | int16 | xref |  |
| `max_jaccard_other` | largest Jaccard index of alt with the alt lines of the kind-0 definition of another gene (over all lines) | float32 | xref |  |
| `min_phi_other` | smallest phi of (alt vs cmp) with another gene's kind-0 (alt vs cmp) over the lines both compare (at least ANTI_MIN_LINES) | float32 | xref |  |
| `max_jaccard_def` | the definition reaching max_jaccard_other (smallest geno_def on ties; -1 none) | int32 | key_ref |  |
| `min_phi_def` | the definition reaching min_phi_other (-1 none) | int32 | key_ref |  |
| `n_tied_jaccard` | definitions sharing max_jaccard_other | int16 | tie |  |
| `n_tied_phi` | definitions sharing min_phi_other | int16 | tie |  |
| `x_low_alt` | per token of cols: share of alt lines where comparisons gene_line/side == 1 | list<float32> | xref |  |
| `x_kept_cmp` | per token of cols: share of cmp lines where comparisons gene_line/side != 1 | list<float32> | xref |  |
| `n_alt_heavy` | alt lines with n_genes_recorded >= the line_gene_records_ge threshold | int16 | flag_record |  |
| `n_cmp_heavy` | cmp lines with n_genes_recorded >= the line_gene_records_ge threshold | int16 | flag_record |  |
| `flags` | ids of the definition-level flags set (flags.ids_column) | string | flag |  |

### xref/genotype/flags/geno_def_gene_low_in_alt_share_ge.npy - flag geno_def_gene_low_in_alt_share_ge: mask over geno_def (true where the rule for a token of cols: x_low_alt >= {low_min} and x_kept_cmp >= {kept_min} holds)

Axes: geno_def.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `mask` | flag geno_def_gene_low_in_alt_share_ge: for a token of cols: x_low_alt >= {low_min} and x_kept_cmp >= {kept_min} | bool | flag |  |

### xref/genotype/flags/geno_def_gene_low_in_alt_share_ge_record.parquet - flag geno_def_gene_low_in_alt_share_ge: one row per set position with its numbers

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `geno_def` | index of axis geno_def of a set position | int32 | key |  |
| `col` | the token with the largest x_low_alt among those meeting the rule | int32 | flag_record |  |
| `x_low_alt` | share of alt lines with the token low | float32 | flag_record |  |
| `x_kept_cmp` | share of cmp lines with the token not low | float32 | flag_record |  |

### xref/genotype/flags/geno_def_other_gene_jaccard_ge.npy - flag geno_def_other_gene_jaccard_ge: mask over geno_def (true where the rule max_jaccard_other >= {jaccard_min} holds)

Axes: geno_def.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `mask` | flag geno_def_other_gene_jaccard_ge: max_jaccard_other >= {jaccard_min} | bool | flag |  |

### xref/genotype/flags/geno_def_other_gene_jaccard_ge_record.parquet - flag geno_def_other_gene_jaccard_ge: one row per set position with its numbers

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `geno_def` | index of axis geno_def of a set position | int32 | key |  |
| `max_jaccard_other` | largest Jaccard index with another gene's any-record lines | float32 | flag_record |  |
| `max_jaccard_def` | the definition reaching it | int32 | flag_record |  |

### xref/genotype/flags/geno_def_other_gene_phi_le.npy - flag geno_def_other_gene_phi_le: mask over geno_def (true where the rule min_phi_other <= {phi_max} holds)

Axes: geno_def.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `mask` | flag geno_def_other_gene_phi_le: min_phi_other <= {phi_max} | bool | flag |  |

### xref/genotype/flags/geno_def_other_gene_phi_le_record.parquet - flag geno_def_other_gene_phi_le: one row per set position with its numbers

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `geno_def` | index of axis geno_def of a set position | int32 | key |  |
| `min_phi_other` | smallest phi with another gene's any-record sides | float32 | flag_record |  |
| `min_phi_def` | the definition reaching it | int32 | flag_record |  |

### xref/genotype/flags/geno_unit_heavy_lines_ratio_ge.npy - flag geno_unit_heavy_lines_ratio_ge: mask over geno_unit (true where the rule n_alt_heavy >= {k_min} and n_alt_heavy / n_alt >= {ratio_min} x n_cmp_heavy / n_cmp holds)

Axes: geno_unit.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `mask` | flag geno_unit_heavy_lines_ratio_ge: n_alt_heavy >= {k_min} and n_alt_heavy / n_alt >= {ratio_min} x n_cmp_heavy / n_cmp | bool | flag |  |

### xref/genotype/flags/geno_unit_heavy_lines_ratio_ge_record.parquet - flag geno_unit_heavy_lines_ratio_ge: one row per set position with its numbers

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `geno_unit` | index of axis geno_unit of a set position | int32 | key |  |
| `n_alt_heavy` | alt lines with the line flag | int16 | flag_record |  |
| `n_alt` | alt lines | int16 | flag_record |  |
| `n_cmp_heavy` | cmp lines with the line flag | int16 | flag_record |  |
| `n_cmp` | cmp lines | int16 | flag_record |  |

### xref/genotype/flags/line_gene_records_ge.npy - flag line_gene_records_ge: mask over line (true where the rule n_genes_recorded >= {n_min} holds)

Axes: line.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `mask` | flag line_gene_records_ge: n_genes_recorded >= {n_min} | bool | flag |  |

### xref/genotype/flags/line_gene_records_ge_record.parquet - flag line_gene_records_ge: one row per set position with its numbers

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `line` | index of axis line of a set position | int32 | key |  |
| `n_genes_recorded` | distinct recorded genes of the line | int16 | flag_record |  |

### xref/genotype/info.json - the genotype part's record

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `part` | the part name | string | design |  |
| `part_version` | PART_VERSION of the part module | int64 | design |  |
| `contract` | CONTRACT of the part module | string | design |  |
| `options.with_suite_lists` | --with-suite-lists in force | bool | option_record |  |
| `options.with_tahoe_de` | --with-tahoe-de in force | bool | option_record |  |
| `options.memory_gb` | --memory-gb in force | float64 | run_fact |  |
| `rows` | rows written per file of the part | json | xref |  |
| `rows.*` | rows (tables) or units (arrays) of the file | int64 | xref |  |
| `inputs_used` | read status of each input (ok, absent), the metadata location record (status, paths, candidates, error), the inputs missing and the minutes per phase | json | run_fact |  |
| `inputs_used.*` | read status of one input | string | run_fact |  |
| `inputs_used.*.*` | read status of one input whose path has an extension | string | run_fact |  |
| `parameters` | the part's method parameters in force, the read parameters JACCARD_CO, PERMS, Q_CUT and the source column positions of the output columns | json | statistic |  |
| `parameters.*` | one parameter value | json | statistic |  |
| `parameters.*.*` | an element of a list or tuple parameter | json | statistic |  |
| `parameters.*.*.*` | an element of a nested tuple parameter | json | statistic |  |
| `flag_thresholds` | the flag thresholds in effect of the part's flags | json | flag_record |  |
| `flag_thresholds.*.*` | a flag threshold in effect (flag id, name) | float64 | flag_record |  |
| `flags` | set positions per flag id of the part | json | flag_tally |  |
| `flags.*` | positions where the flag is set | int64 | flag_tally |  |
| `counts` | counts of the part (records, joins, lines, genes, definitions by kind, units by class) and the values not computable per unit (nan_counts) | json | xref |  |
| `counts.*` | one count | int64 | xref |  |
| `finished` | time the part finished (UTC, ISO 8601) | string | run_fact |  |
| `minutes` | minutes the part ran | float64 | run_fact |  |
| `peak_rss_mb` | peak resident memory of the process (MB) | float64 | run_fact |  |
| `temporaries_left` | temporary files that could not be removed | list<string> | run_fact |  |
| `temporaries_left.*` | one path | string | run_fact |  |

### xref/genotype/lines.parquet - one row per line: its joined records counted, its organ

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `line` | line | int32 | key |  |
| `recorded` | the line has at least one joined record | bool | xref |  |
| `n_records` | joined records | int16 | xref |  |
| `n_genes_recorded` | distinct non-empty rec_gene texts of the joined records | int16 | xref |  |
| `organ` | the organ text of its records ('' when none, or when they disagree) | string | xref |  |
| `n_organ_texts` | distinct non-empty organ texts of its records | int8 | xref |  |
| `organ_code` | organ code (-1 none) | int16 | key_ref |  |
| `flags` | ids of the line-level flags of the part set (flags.ids_column) | string | flag |  |

### xref/genotype/organ_dd.parquet - one row per (drug-dose, organ): sel_z of the organ's measured lines against the other measured lines with an organ code

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `dd` | drug-dose | int32 | key_ref |  |
| `organ` | organ code | int16 | key_ref |  |
| `n_organ` | measured lines of the organ with a finite sel_z | int16 | xref |  |
| `n_other` | other measured lines with an organ code and a finite sel_z | int16 | xref |  |
| `auroc_sel_z` | auroc of sel_z of the organ's lines against the other lines; ties 1/2 | float32 | xref |  |
| `log10_p` | Mann-Whitney two-sided (tie-corrected normal statistic) | float32 | xref |  |
| `log10_q` | Benjamini-Hochberg over every row | float32 | xref |  |
| `auroc_sel_z_unscaled` | the same on sel_z_unscaled | float32 | xref |  |
| `log10_p_unscaled` | the same on sel_z_unscaled | float32 | xref |  |
| `log10_q_unscaled` | the same on sel_z_unscaled | float32 | xref |  |

### xref/genotype/organ_groups.parquet - one row per (group kind, group, organ): side lines in the organ, hypergeometric test over the group's lines with an organ code, and the group's chi-square of side x organ

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `group_kind` | 0 genotype unit (side = alt among alt and cmp), 1 comparisons low-count set (side = low among low and other) | int8 | xref |  |
| `group` | the geno_unit (group_kind 0) or the cset (group_kind 1) | int32 | xref |  |
| `organ` | organ code | int16 | key_ref |  |
| `k` | side lines in the organ | int16 | xref |  |
| `n_side` | side lines with an organ code | int16 | xref |  |
| `b` | group lines in the organ | int16 | xref |  |
| `n_known` | group lines with an organ code | int16 | xref |  |
| `expected` | n_side b / n_known | float32 | xref |  |
| `log10_p` | hypergeom.logsf(k - 1, n_known, b, n_side) / ln 10 (0 for k = 0) | float32 | xref |  |
| `log10_q` | Benjamini-Hochberg per group_kind over all rows | float32 | xref |  |
| `chi2` | chi-square statistic of the side x organ table of the group | float32 | xref |  |
| `log10_p_chi2` | log10 of the Monte Carlo p over ORGAN_PERMS label permutations: (1 + #(chi2_perm >= chi2 - 1e-12)) / (1 + ORGAN_PERMS) | float32 | xref |  |

### xref/genotype/organ_groups_parts.json - row groups of the partitioned table organ_groups.parquet (common.PartWriter)

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `format` | sidecar format (1) | int64 | design |  |
| `key` | the partition key column ('group_kind') | string | design |  |
| `rows` | rows of the table | int64 | xref |  |
| `row_groups` | one record per row group, in file order | json | xref |  |
| `row_groups.*` | one row group: rows and key range | json | xref |  |
| `row_groups.*.rows` | rows of the row group | int64 | xref |  |
| `row_groups.*.key_lo` | smallest group_kind of the row group | int64 | xref |  |
| `row_groups.*.key_hi` | largest group_kind of the row group | int64 | xref |  |

### xref/genotype/organs.parquet - one row per organ text of the joined records: its lines

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `organ` | position in the order of each organ's smallest line key | int16 | key |  |
| `organ_text` | the organ text as recorded | string | xref |  |
| `n_lines` | lines of the organ | int16 | xref |  |
| `lines` | those lines, ascending | list<int32> | key_ref |  |

### xref/genotype/records.parquet - one row per record of the Tahoe cell-line metadata, fields as recorded, with the line it is joined to

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `line` | joined line (-1 none) | int32 | key_ref |  |
| `line_tie` | = line (the tie group of the line's records) | int32 | tie |  |
| `matched_by` | 1 Cellosaurus id, 2 cell name, 0 none | int8 | xref |  |
| `record_digest` | blake2b (8 bytes, hex) of the seven recorded fields joined by U+001F | string | xref |  |
| `n_identical` | records of the line with the same digest | int16 | xref |  |
| `meta_cell_name` | the record's cell name field as recorded | string | label |  |
| `meta_cellosaurus_id` | the record's Cellosaurus id field as recorded | string | label |  |
| `meta_depmap_id` | the record's DepMap id field as recorded | string | label |  |
| `organ` | the organ field as recorded (cell_line:0; '' when empty) | string | xref |  |
| `rec_gene` | the gene field as recorded (cell_line:1) | string | xref |  |
| `rec_zygosity` | the zygosity field as recorded (cell_line:2) | string | xref |  |
| `rec_variant_type` | the variant type field as recorded (cell_line:3) | string | xref |  |
| `rec_change` | the protein or cDNA change field as recorded (cell_line:4) | string | xref |  |
| `rec_infer_dm` | the inferred effect field as recorded (cell_line:5) | string | xref |  |
| `rec_gene_type_dm` | the gene type field as recorded (cell_line:6) | string | xref |  |
| `cols` | tokens of rec_gene (symbol_tokens) | list<int32> | xref |  |

### xref/genotype/response/D.npy - response test of the unit: contrast of the kind's values (other minus low: cmp minus alt) over the lines with a finite value (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: contrast of the kind's values (other minus low: cmp minus alt) over the lines with a finite value (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/D_uncorrected.npy - response test of the unit: the same of the uncorrected values (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: the same of the uncorrected values (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/T.npy - response test of the unit: T_unscaled / lambda (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: T_unscaled / lambda (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/T_strat.npy - response test of the unit: T with arrangements inside organ strata (lines without an organ each their own stratum) (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: T with arrangements inside organ strata (lines without an organ each their own stratum) (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/T_uncorrected.npy - response test of the unit: the test on the uncorrected values (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: the test on the uncorrected values (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/T_unscaled.npy - response test of the unit: (stat_0 - mean) / SD of the statistic over the arrangements (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: (stat_0 - mean) / SD of the statistic over the arrangements (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_n_arr.npy - response test of the unit: log10 of the arrangements over the target's used lines (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: log10 of the arrangements over the target's used lines (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_n_arr_strat.npy - response test of the unit: log10 of the stratified arrangements over the target's used lines (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: log10 of the stratified arrangements over the target's used lines (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_p.npy - response test of the unit: guarded p: log10_p_own where own_used, else log10_p_pooled (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: guarded p: log10_p_own where own_used, else log10_p_pooled (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_p_empirical.npy - response test of the unit: log10((1 + cnt) / (1 + n)) of the pooled null (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: log10((1 + cnt) / (1 + n)) of the pooled null (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_p_own.npy - response test of the unit: log10((1 + k) / (1 + np)) of the target's own arrangements (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: log10((1 + k) / (1 + np)) of the target's own arrangements (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_p_pooled.npy - response test of the unit: pooled-null p with the generalized-Pareto tail (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: pooled-null p with the generalized-Pareto tail (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_p_strat.npy - response test of the unit: guarded p of the stratified test (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: guarded p of the stratified test (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_p_uncorrected.npy - response test of the unit: its guarded p (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: its guarded p (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_p_unscaled.npy - response test of the unit: the same with lambda = 1 (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: the same with lambda = 1 (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_q.npy - response test of the unit: Benjamini-Hochberg over the finite values of the kind of the unit's family (definition units, pseudo units) (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: Benjamini-Hochberg over the finite values of the kind of the unit's family (definition units, pseudo units) (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_q_strat.npy - response test of the unit: Benjamini-Hochberg of log10_p_strat over the family (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: Benjamini-Hochberg of log10_p_strat over the family (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_q_uncorrected.npy - response test of the unit: Benjamini-Hochberg of log10_p_uncorrected over the family (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: Benjamini-Hochberg of log10_p_uncorrected over the family (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/log10_q_unit.npy - response test of the unit: Benjamini-Hochberg over the unit's row (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: Benjamini-Hochberg over the unit's row (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/response/n_alt_used.npy - response test of the unit: alt lines with a finite value (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: alt lines with a finite value (comparisons.test_groups) | int16 | xref |  |

### xref/genotype/response/n_cmp_used.npy - response test of the unit: cmp lines with a finite value (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: cmp lines with a finite value (comparisons.test_groups) | int16 | xref |  |

### xref/genotype/response/own_used.npy - response test of the unit: the guard replaced the pooled p by the own p (comparisons.test_groups)

Axes: geno_unit, gene.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | response test of the unit: the guard replaced the pooled p by the own p (comparisons.test_groups) | bool | xref |  |

### xref/genotype/selectivity/D.npy - selectivity test of the unit: contrast of the kind's values (other minus low: cmp minus alt) over the lines with a finite value (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: contrast of the kind's values (other minus low: cmp minus alt) over the lines with a finite value (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/D_uncorrected.npy - selectivity test of the unit: the same of the uncorrected values (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: the same of the uncorrected values (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/T.npy - selectivity test of the unit: T_unscaled / lambda (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: T_unscaled / lambda (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/T_strat.npy - selectivity test of the unit: T with arrangements inside organ strata (lines without an organ each their own stratum) (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: T with arrangements inside organ strata (lines without an organ each their own stratum) (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/T_uncorrected.npy - selectivity test of the unit: the test on the uncorrected values (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: the test on the uncorrected values (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/T_unscaled.npy - selectivity test of the unit: (stat_0 - mean) / SD of the statistic over the arrangements (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: (stat_0 - mean) / SD of the statistic over the arrangements (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_n_arr.npy - selectivity test of the unit: log10 of the arrangements over the target's used lines (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: log10 of the arrangements over the target's used lines (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_p.npy - selectivity test of the unit: guarded p: log10_p_own where own_used, else log10_p_pooled (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: guarded p: log10_p_own where own_used, else log10_p_pooled (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_p_empirical.npy - selectivity test of the unit: log10((1 + cnt) / (1 + n)) of the pooled null (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: log10((1 + cnt) / (1 + n)) of the pooled null (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_p_own.npy - selectivity test of the unit: log10((1 + k) / (1 + np)) of the target's own arrangements (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: log10((1 + k) / (1 + np)) of the target's own arrangements (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_p_pooled.npy - selectivity test of the unit: pooled-null p with the generalized-Pareto tail (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: pooled-null p with the generalized-Pareto tail (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_p_strat.npy - selectivity test of the unit: guarded p of the stratified test (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: guarded p of the stratified test (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_p_uncorrected.npy - selectivity test of the unit: its guarded p (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: its guarded p (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_p_unscaled.npy - selectivity test of the unit: the same with lambda = 1 (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: the same with lambda = 1 (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_q.npy - selectivity test of the unit: Benjamini-Hochberg over the finite values of the kind of the unit's family (definition units, pseudo units) (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: Benjamini-Hochberg over the finite values of the kind of the unit's family (definition units, pseudo units) (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_q_strat.npy - selectivity test of the unit: Benjamini-Hochberg of log10_p_strat over the family (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: Benjamini-Hochberg of log10_p_strat over the family (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_q_uncorrected.npy - selectivity test of the unit: Benjamini-Hochberg of log10_p_uncorrected over the family (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: Benjamini-Hochberg of log10_p_uncorrected over the family (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/log10_q_unit.npy - selectivity test of the unit: Benjamini-Hochberg over the unit's row (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: Benjamini-Hochberg over the unit's row (comparisons.test_groups) | float32 | xref |  |

### xref/genotype/selectivity/n_alt_used.npy - selectivity test of the unit: alt lines with a finite value (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: alt lines with a finite value (comparisons.test_groups) | int16 | xref |  |

### xref/genotype/selectivity/n_cmp_used.npy - selectivity test of the unit: cmp lines with a finite value (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: cmp lines with a finite value (comparisons.test_groups) | int16 | xref |  |

### xref/genotype/selectivity/own_used.npy - selectivity test of the unit: the guard replaced the pooled p by the own p (comparisons.test_groups)

Axes: geno_unit, dd.

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `value` | selectivity test of the unit: the guard replaced the pooled p by the own p (comparisons.test_groups) | bool | xref |  |

### xref/genotype/units.parquet - one row per distinct (alt, cmp) line partition of the definitions (definition units), then the pseudo units of the same sizes drawn without regard to any record

| column | definition | dtype | role | unit |
|---|---|---|---|---|
| `geno_unit` | unit index: position in (unit_class, n_alt, n_cmp, alt line keys, cmp line keys) | int32 | key |  |
| `unit_class` | 0 definition unit, 1 pseudo unit | int8 | xref |  |
| `n_alt` | lines of the alt side | int16 | xref |  |
| `n_cmp` | lines of the cmp side | int16 | xref |  |
| `alt_lines` | the alt side, line ascending | list<int32> | key_ref |  |
| `cmp_lines` | the cmp side, line ascending | list<int32> | key_ref |  |
| `testable` | both sides hold at least 2 lines | bool | xref |  |
| `n_defs` | definitions with this partition (0 for pseudo units) | int16 | xref |  |
| `first_def` | the smallest of them (-1 for pseudo units) | int32 | key_ref |  |
| `pseudo_draw` | pseudo units: the draw used (-1 for definition units) | int16 | xref |  |
| `accepted` | pseudo units: the draw met both phi rules (False for definition units) | bool | xref |  |
| `max_abs_phi` | pseudo units: the draw's largest abs(phi) (NaN for definition units) | float32 | xref |  |
| `n_strata` | organ strata among the unit's lines | int16 | xref |  |
| `n_alt_heavy` | alt lines with n_genes_recorded >= the line_gene_records_ge threshold | int16 | flag_record |  |
| `n_cmp_heavy` | cmp lines with n_genes_recorded >= the line_gene_records_ge threshold | int16 | flag_record |  |
| `cset_best` | comparisons low-count set whose low side has the largest Jaccard with alt (ties: smallest cset; -1 none) | int32 | key_ref |  |
| `cset_best_jaccard` | that Jaccard (NaN none) | float32 | xref |  |
| `cset_n_tied` | low-count sets sharing that Jaccard | int16 | tie |  |
| `n_csets_jaccard_ge` | low-count sets with Jaccard >= JACCARD_CO with alt | int32 | xref |  |
| `n_q_lt_response` | response rows of the unit with log10_q < log10(Q_CUT) | int32 | xref |  |
| `n_q_lt_response_strat` | response rows of the unit with log10_q_strat < log10(Q_CUT) | int32 | xref |  |
| `n_q_lt_baseline` | baseline rows of the unit with log10_q < log10(Q_CUT) | int32 | xref |  |
| `n_q_lt_baseline_strat` | baseline rows of the unit with log10_q_strat < log10(Q_CUT) | int32 | xref |  |
| `n_q_lt_cells` | cells rows of the unit with log10_q < log10(Q_CUT) | int32 | xref |  |
| `n_q_lt_cells_strat` | cells rows of the unit with log10_q_strat < log10(Q_CUT) | int32 | xref |  |
| `n_q_lt_selectivity` | selectivity rows of the unit with log10_q < log10(Q_CUT) | int32 | xref |  |
| `n_q_lt_selectivity_strat` | selectivity rows of the unit with log10_q_strat < log10(Q_CUT) | int32 | xref |  |
| `flags` | ids of the unit-level flags set (flags.ids_column) | string | flag |  |
