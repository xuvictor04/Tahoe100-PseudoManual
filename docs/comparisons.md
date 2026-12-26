# Comparisons of line groups and correlations over lines

Definitions and numbers only. Where a page shows a parameter it prints the value from `comparisons/info.json["parameters"]`; the values below are the defaults.

**The comparisons stage.** The comparisons stage compares groups of cell lines and correlates per-line values over
lines. It reads the outputs of the effects, tensor, tables and relations stages and writes every test it computes:
its contrast or correlation, the standardised statistic, p and BH q as log10 values, the number of lines used on each
side, and the same numbers computed without each correction (the twins). Groups of lines are defined from the counts
only; no genotype record, organ, drug annotation or gene name enters any number. Comparisons of genotype groups,
organ strata and drug-target classes are cross-references, written by the xref layer with the same test
(`comparisons.test_groups`).

**Inputs.** `comparisons/info.json["inputs_used"]` lists every input file with its path, shape and the finish time of the stage that wrote it. Every input is required: when one is absent or unreadable (the relations pairs included) the stage stops with a message naming the file and the stage that writes it; nothing is skipped.

**Low-count line sets.** For a gene token, a line is on the low side when the token's CPM in the line is below
LOW_FRAC (0.25) x its pooled CPM, and on the other side when it is not low and its CPM is at least OTHER_MEDIAN_FRAC
(0.25) x the token's median line CPM; the remaining lines take no part. A token with at least 2 lines on each side
defines a line set; tokens with the same two sides share one set, which lists all of them (`genes`).
`comparisons/line_sets.parquet` gives each set's sides as lists of line keys, their sizes, the number of other sets
whose low sides overlap (Jaccard index of the low sides at least JACCARD_CO, 0.5) and the per-kind counts;
`set_overlaps.parquet` lists every overlapping pair.

**Per-line responses.** For each gene token the K drug-doses with the largest abs(pooled z) are selected (K = 10 by
default, `--response-drugdoses`; ties by drug-dose key; `slots/selected_dd.npy`, with N, the drug-doses with a
value). The token's per-line z at a selected drug-dose, multiplied by the sign of its pooled z (+1 when the pooled z
is 0) and clipped at +-RESP_Z_CLIP (10), is its per-line response there (`slots/resp_z.npy`; `resp_z_unclipped.npy` and
`n_clipped.npy` are kept).

**Global-sensitivity correction.** For each drug-dose a reference of up to REF_MAX (500) genes (core's call is not 0,
or abs(pooled z) >= Z_SIG, 3; by abs(pooled z), ties by gene key) gives per line the mean oriented per-line z of the
reference members, leaving out the gene and its relations partners. The ratio s of that line mean to its mean over
lines is the line's relative response to the drug-dose; b x (s - 1), with b the gene's mean response over lines, is
subtracted from the gene's per-line response (`slots/resp_adj.npy`). When a drug-dose's own reference does not meet
REF_MEAN_MIN and REF_OWN_SHARE, the line-wide responsiveness is used instead (the median over drug-doses with at least
REF_LINE_GENES reference members, used only with at least REF_LINE_DD drug-doses of REF_LINE_DRUGS drugs and a
split-half r of at least REF_LINE_R between the two halves of the drugs, or an SD over lines below REF_LINE_SD);
otherwise the response is not corrected. `slots/adj_kind.npy` records which (2 own reference, 1 line-wide, 0 none);
`adj_rbar`, `adj_b` and `resp_s` give the numbers. Every test on responses is also computed on the uncorrected
responses (`D_uncorrected`, `T_uncorrected`, `log10_p_uncorrected`, `log10_q_uncorrected`).

**The set test.** For a line set and one value per line, the contrast D is the mean over the other side minus the
mean over the low side, over the lines with a value; t uses the pooled within-side variance, floored at VAR_FLOOR
(0.1) x the variance over the used lines, and is converted to a signed z (`z^2 = (nu - 0.5) ln(1 + t^2 / nu)`). The
values tested are: a target gene's responses at its K drug-doses (statistic: the sum of z^2 over the K slots; upper
tail), its baseline level log2(CPM + 1), a drug-dose's cell number DD_A, and a drug-dose's per-line response count
rel_log2 of the tables stage (two-sided). The statistic is standardised by its mean and SD over arrangements of the
side labels: every arrangement when there are at most PERMS + 1 (201), else PERMS random arrangements drawn with a
seed made from the set key and the side sizes; the observed arrangement is not among the random ones. T is divided by
the set's inflation factor lambda (interquartile range of the observed T over that of the permutation values, at
least 1; `T_unscaled` keeps T before the division). p comes from the permutation values of every target of the set
pooled (`log10_p_empirical`), with a generalised-Pareto tail fitted to the TAIL_N largest values where fewer than
TAIL_MIN_COUNT values reach T (`log10_p_pooled`). Where the target's own permutations give significantly more values
at or above T than the pooled p predicts (binomial p below OWN_ALPHA), or the target's values take few distinct
values or arrangements, the larger of the pooled and the own permutation p is used (`own_used`, `log10_p_own`); with
few arrangements p is at least 1 / (number of arrangements). Each of these p values is written.

**Families and q.** BH q is computed per family: the partner and own-gene targets of the low-count sets, the control
targets, the random sets; for cells and selectivity, every (set, drug-dose) cell of the low-count sets, and of the
random sets; every directed level pair; every (gene, drug-dose) level test, and the tests of each drug-dose.
`log10_q_set` is BH within one set's rows. No test leaves a family because of its q, its side sizes or a flag. Counts
of tests with q below Q_CUT (0.10) are columns (per set, per gene, per drug-dose); the cut changes no row and no
order.

**Random sets and control targets.** N_RANDOM (60) random line sets take the side sizes of low-count sets spread over
the size range; each is the first of RANDOM_DRAWS draws (seeded by the sizes) whose low side has abs(phi) below
RANDOM_PHI_MAX (0.5) with every low-count set of at least RANDOM_REF_SIDE lines per side. They are tested on every gene
and every drug-dose. Their rate of tests at the family's BH cut gives, per low-count set and kind, the expected count
at the cut and a false share with a Poisson 95 % upper bound (`line_sets.parquet`, `controls.json`). Control targets:
for up to NULL_CONTROL_SETS (200) low-count sets spread over five overlap bins, about NULL_CONTROL_GENES (300) genes
that are neither genes of the set nor partners of them, matched to the set's targets by deciles of pooled CPM, are
tested like partners in their own family; `controls.json` gives their rate at the cut beside the partners' rate.

**Level pairs.** For every pair of the relations stage in both orientations (x, y): the Pearson r over lines of x's
baseline level log2(CPM + 1) and y's mean response over its K slots, both residualised on an intercept and the first
LEVEL_PCS (3) principal components of the baseline levels (no organ or label covariate). p from t with n - k_cov - 1
degrees of freedom, divided by a calibration factor of at least 1 estimated by Freedman-Lane permutations of sampled
pairs (`log10_p_uncalibrated` keeps p without it). `r_swapped` is r of the row (y, x). For rows below the family's BH
cut, `log10_p_r_diff` is the p of abs(r) - abs(r_swapped) when both correlations are drawn from a common strength
truncated at the selection threshold (the largest p over a grid of strengths). Twins: r without covariates
(`r_unadjusted`), r with the uncorrected responses (`r_resp_uncorrected`). A permuted-level control gives the number
of rows at the cut when the levels are permuted among lines.

**Level and cells.** Every gene token against every drug-dose: r over lines of the residualised level and the
residualised cell number DD_A, calibrated in the same way (`level_dd/`), with the twins without covariates; q over all
tests and over the tests of each drug-dose.

**What the stage does not write.** It writes no direction between genes, no sign used as a reading, no grade, alert
or note, and no genotype group, organ stratum or enrichment, drug-target class, gene coordinate or compiled control
list. The direction stage of e1e107c (version 6) is replaced as follows:

| e1e107c `direction/` | comparisons |
|---|---|
| edges, kind `null_response` | `set_tests_response.parquet` (target_role 0 and 1) |
| kind `null_baseline` | `set_tests_baseline.parquet` |
| kind `null_sensitivity` | `set_tests_cells/` |
| kind `null_selectivity` | `set_tests_selectivity/` |
| kind `level` | `level_pairs.parquet` |
| kind `level_sensitivity` | `level_dd/` |
| kinds `genotype_*`, `drug_target` | xref parts (genotype: validate-genotype; drug-target classes: xref crossref, suite lists only with `--with-suite-lists`) |
| `groups.parquet` (null sets) | `line_sets.parquet`, `set_overlaps.parquet` |
| `gene_tests.parquet` | `genes.parquet` |
| `controls.json` | `controls.json` (numbers only) |
| `top_drugdoses`, `drugdoses_all` | `set_tests_response_slots/z.npy` with `slots/selected_dd.npy` |
| grade, sign, reading, alerts, notes, reason tiers, `direction_clear` | none; flags in `comparisons/flags/` (section 5) |

The columns of every file are listed in `comparisons/README.md` (written by the stage from its FileSpecs); the flags of the stage, their levels, thresholds and texts are in [docs/flags/comparisons.md](flags/comparisons.md).
