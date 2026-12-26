# The vector space, gene relations and the gene graph

This page states what the stages embed, relations and graph compute, from which inputs, and by which rules. Every
rule applies to every token, drug-dose, context and line in the same way: no rule reads a name, a label, an
annotation or a flag to decide a number. A number written below in the form `value (NAME)` is the method parameter
NAME of the stage (`schema.parameters_record`); `test_relations_rules::doc_numbers` checks that each equals the code.
Modules are named M<id>; list overlaps are xref columns of validation/modules.csv (see [validation](validation.md)).

## 1. Inputs

- The per-line z of every token at every drug-dose x line context (`tensor/DDL_z.npy`; D x L contexts).
- The pooled drug-dose z, log10 q and calls of core (`atlas/effects/DD_*`) and the per-line baseline CPM
  (`line_cpm`).
- The compound halves of the drug-dose keys (contract 3.3.5) and the per-line z cut calibrated by tables.
- The uncorrected versions of each input (`*_unscaled`), which give the uncorrected twins of the outputs.

No annotation, name, label or flag is an input of a number. Flags are read only to write flag columns and flag files.

## 2. Fit set

- Drug-doses: at least `--min-active` called tokens pooled, or `--min-active` tokens at abs z >= 5.0
  (LINE_ACTIVE_Z) in at least 2 (LINE_ACTIVE_MIN_LINES) lines. When fewer than 5 (FIT_MIN_DD) drug-doses pass, every
  drug-dose is in the fit set.
- Tokens: at least one read in the source (`reads_total` of the gene keys), at least `--min-responsive` hits (abs
  per-line z >= 3.0 (HIT_Z)) over the lines of the fit drug-doses, and called at some drug-dose or with line evidence
  (2 (LINE_RESP_MIN_LINES) lines at abs z >= the calibrated cut at one drug-dose). Core writes the z of a token
  without reads as computed from the pseudocount, so such a token can pass the hit rule; the read count keeps it out
  of the fit (`fit.n_genes_zero_reads`, and of them `n_genes_zero_reads_hit_rule` would pass the hit rule). Like every
  token it is projected and gets a vector.
- Contexts: of fit drug-doses, with a finite z for at least max(10 (CTX_MIN_FINITE), 0.2 (CTX_MIN_FINITE_FRAC) x the
  number of tokens) tokens.

The counts (k of N) are in `embed/info.json` (`fit`). The fit set only chooses the rows and columns the SVD is fitted
on: every token, context and drug-dose is then projected.

## 3. Standardising

Per token over the fit contexts: z clipped to +-8.0 (Z_CLIP), missing values 0, the row mean subtracted, divided by
max(row SD, median row SD of the fit tokens). The same map (mean and scale of the corrected rows) is applied to every
token's row and to the uncorrected rows (twins).

## 4. Broad components

A first SVD with 10 (BROAD_EXAMINED) components of the standardised fit matrix. Each of the first 3 (BROAD_MAXPC)
components that at least max(200 (BROAD_MIN), 0.05 (BROAD_FRAC) x the fit tokens) rows follow with abs cosine >= 0.3
(BROAD_R) is removed before the main fit. The removed components (singular values, token loadings, context and
drug-dose loadings) are saved (`embed/broad_*`), and the space fitted without removal is written as the
`*_with_broad` twin.

## 5. The space

A deterministic block Krylov SVD: k components (`--dims`), 24 (SVD_ITER) subspace iterations, 20 (SVD_OVERSAMPLE)
extra columns, a Gaussian start from a seed built from sizes only, signs fixed by the largest entry of each left
vector. Token vectors are the standardised rows times the right singular vectors (principal coordinates); unit
vectors give cosines. Context vectors and drug-dose vectors are the standardised columns projected on the left
singular vectors and divided by the singular values. Lines get baseline vectors (median-centred log2 CPM projected
the same way) and response slopes (each line's context vectors regressed on the mean context vector of the
drug-dose).

The Krylov SVD is approximate, and its error grows with the component index: per component j the residual
|X v_j - s_j u_j| / s_j over the fit tokens (0 for an exact SVD) is written in `embed/components.parquet`
(`svd_residual`, full space) and in `embed/info.json` (`svd_residual`, every space). On the synthetic test data
(`tests/run_tests.py --seed 0`: 955 fit tokens x 1,944 fit contexts, k 32) the residuals of every space are below 1e-9
for components 1-10, 1e-4 for components 11-22 and 3e-3 for components 23-32. Against the exact SVD of the same matrix
(full space) the singular values differ by up to 1.1e-5 (relative), and the cosines between the unit gene vectors by
median 0.00016, 99th percentile 0.0013, largest 0.0036. With 6 iterations (embed version 6) the same comparison gave
8.5e-3 for the singular values and 0.011, 0.080 and 0.21 for the cosines, with 12 iterations 0.0023, 0.018 and 0.066.
Each iteration is two more reads of the per-line z of every fit token: a step reads it 2 x SVD_ITER + 2 times.
Cosines and ranks built on the trailing components carry the remaining error.

## 6. Half spaces

The same fit on the contexts of each compound half (halves from the drug-dose keys, fixed by a label-free hash). They
give two cosines per token pair for the reproducibility rules of section 8.

## 7. Drug-dose similarity

For every ordered pair of drug-doses (D (D - 1) rows): the cosine of the pooled signatures (z kept where abs z >= 3.0
(SIM_KEEP_Z) or q below core's q cut, clipped to +-10.0 (SIM_CLIP)), the cosine of the unthresholded signatures, the
cosine of the concatenated context vectors, and the number of tokens called in the same direction; all four with
uncorrected twins. Ranks per drug-dose, ties marked in `rank_tie_group`, rows with no value last.

## 8. Gene relations

For every token with a vector:

- its partners among the n - 1 others by absolute cosine (100 (TOP) rows written by default; `--relations-top all`
  writes every pair), ties at the last place counted in `n_tied_beyond` and marked in `rank_tie_group`. The cosine
  of every pair is in `embed/gene_unit.npy` (cos(a, b) = U_a . U_b): that file is the full list. `--relations-top all`
  holds every row in memory, n_v (n_v - 1) x 220 bytes (865 GB of memory and 295 GB of disk at the real size of
  62,713 tokens; 14 GB of memory for 1,000 partners), so it is an option for small data;
- the robust z of the cosine within the token's own distribution: median and 1.4826 (MAD_TO_SD) x MAD over the n - 1
  others (the token itself is not in the sample);
- the same z and the rank seen from the partner (`z_ba`, `rank_ba`; exact for every row);
- the cosines in the two half spaces and a sign-concordance FDR: among each token's 50 (FDR_TOP) closest partners in
  one half, the share of sign disagreements in the other half above a cut t (grid step 0.01 (FDR_GRID_STEP)), made
  monotone in t;
- the half rule code: 2 when the two half cosines and the full cosine have one sign, min abs half cosine >= 0.2
  (REPRO_MIN) and fdr <= 0.1 (REPRO_FDR); 1 when one half reaches abs cosine >= 0.5 (ONE_HALF) and the other stays
  below 0.2 (REPRO_MIN); 0 otherwise; -1 when a half cosine is missing.

## 9. Lines shared by a pair

A line is counted for a token unless one of the two core line flags is set for it (line CPM below a fraction of the
token's median line CPM or of its pooled CPM; thresholds in the flag registry). For each pair: the counts, the shared
lines, their Jaccard index, and lineage_p: the share of pairs of a null sample of up to 8000 (LINEAGE_NULL_MAX)
tokens, in the same Jaccard bin (width 0.1 (LINEAGE_BIN_WIDTH)), with at least that absolute cosine. These numbers are
flag-derived (they change with the flags); the pair flag `pair_lines_restricted_jaccard_ge` states the rule.

## 10. Gene graph and modules

- Edges: each token's 15 (K_EDGES) strongest relations rows with abs cosine >= 0.3 (MIN_EDGE) and half rule code 2,
  or code 1 with abs cosine >= 0.5 (ONE_HALF_EDGE); ties at the cut kept.
- Louvain communities (resolution 1.0 (RESOLUTION), seed from sizes), split again when larger than 300 (MAX_MODULE)
  tokens or loose (mean abs cosine < 0.3 (LOOSE_COS)), up to 4 (SPLIT_DEPTH) levels.
- Communities of at least 5 (MIN_MODULE) tokens are modules, numbered by size, then by their smallest token key; the
  others keep their community number with module 0.
- Each module's first singular vector splits members by the sign of their projection; the two sides are arms when the
  smaller has at least 5 (MIN_MODULE) tokens and the mean cosine between sides is <= -0.2 (ARMS_OPPOSITE). Equal side
  counts: the side with the larger sum of projections is plus, then the smallest col decides.

## 11. Maps

Two t-SNE maps from each node's 90 (K_LAYOUT) nearest nodes: the nodal map with distance 1 - abs cosine (opposite
vectors are near), the signed map with 1 - cosine (opposite vectors are apart). Tokens with identical data share one
node and one position. Spread layouts place each module (nodal map) or arm (signed map) as a disc at an anchor from
classical MDS of the module directions, keeping each member's offset. Partner preservation is the share of each
token's 15 (PRESERVE_TOP) strongest partners found among its node's 50 (PRESERVE_K) nearest other nodes, with the
chance level kk / (n - 1).

## 12. Module values

Per module, every drug-dose and line: the mean per-line z of the plus arm minus the mean of the minus arm
(single-armed modules: the mean), and the same for pooled z, with uncorrected twins; per line, the mean absolute value
over the 8 (N_SPREAD_DD) drug-doses of largest absolute pooled module z. Pearson and Spearman correlations of the
pooled module z with four technical covariates of core (UMI, genes and cells per well relative to the plate,
composition shift) over every drug-dose with values, and a permutation null (200 (COV_PERM) permutations, quantile
0.99 (COV_NULL_Q)) of the largest correlation.

## 13. What is flagged, not removed

Tokens with a zero projection, tokens called only at flagged drug-doses, pairs restricted to few shared lines,
modules whose pooled z correlates with a covariate: each is a registry flag (`docs/flags/space.md`) in a flag column;
nothing is left out of a table or an array because of a flag.

## 14. Determinism

Every order is a key order, every tie is broken by a key or marked, every seed is built from a purpose and sizes, and
the arithmetic is done in fixed blocks of 128 (GENE_BLOCK) tokens, so results do not change with labels, input order,
file splits or `--memory-gb`. Library versions are recorded in each `info.json`.

## 15. Versions

embed 7, relations 6, graph 8 (this conversion: embed 6; embed 7 raised SVD_ITER from 6 to 24). The e1e107c
history, moved here from the module comments:

- embed 3: called pooled drug-doses with flags counted as evidence; 4: the flagged-only evidence also read per-line
  evidence; 5: the drug-doses' flags of record, the drug-dose similarity table, the drug-dose resemblance and salt
  columns, the drug-doses of each broad component.
- relations 4: a text column of reasons per pair; 5: the lineage numbers of a pair, read-sharing columns and info.json
  counts in rows and pairs.
- graph 4: spread layouts and flagged drug-doses marked in module drug lists; 5: tokens without a module moved with
  one group, capped member lists; 6: flags of record in the drug lists, module covariates, partner preservation,
  modules.gmt; 7: doses written in uM in the module drug lists.

In this conversion the text columns, the read-sharing columns, the resemblance and salt columns and the caps were
removed or replaced by numbers; flags became registry flags; every list is complete.
