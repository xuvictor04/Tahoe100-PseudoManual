# Method

What the suite computes, stage by stage, from the counts and the design. The text of each stage is the analysis
description of its spec (contract 2.0.0); each stage part opens with its status at this commit and closes with its
parameters, read from the registered `Param` records by value.

## 1. Scope

"Analysis" here is every computation that turns counts and the design into a number the suite writes. Every rule
applies to every token, drug-dose, line, well and plate the same way; no name, annotation or flag enters a number (A1,
A3); cross-references enter after the numbers (A2). The rules and their tests are in [DESIGN.md](DESIGN.md); every file
and column is in [files.md](files.md); flags are in [flags.md](flags.md).

## 2. The stages

### 2.1 build

<!-- gen:stages build -->
Status of `build`: converted (package core, contract 2.0.0).
<!-- /gen:stages -->

**Build.** For each sample (well) and each `cell_line_id` (a profile), the counts of every gene token are summed
over the cells (list entries 1..end of each cell; entry 0 is the source's marker token, recorded in
`build_info.json`). Cells whose `cell_line_id` is missing form one more line, `cell_line_id = ""`. Nothing is left
out: every token id `0..G-1` and every cell is counted; ids outside `[0, G)` stop the build unless
`--allow-token-overflow`. The well position of a sample is the barcode field value shared by most of its cells
(ties: the smaller value, flagged), or the `--layout` table.

<!-- gen:params build -->
Parameters of stage `build`: none registered.
<!-- /gen:params -->

### 2.2 effects

<!-- gen:stages effects -->
Status of `effects`: converted (package core, contract 2.0.0).
<!-- /gen:stages -->

**Log CPM and plate baseline.** For a profile with counts `c` and library size `tot`:
`Y = log2((c + 0.5) / (tot + 1) x 1e6)` (PSEUDO_COUNT 0.5, LIB_PSEUDO 1.0), for every profile with at least one
cell. The plate baseline of line l is the median of Y over the non-vehicle wells of the plate (`plate_base`). The
vehicle is chosen by `--vehicle` (default: drug labels starting with "DMSO"). `plate_offset` = median over lines of
(baseline - vehicle log CPM of the plate).

**Composition shift.** Per line, the composition tokens are those with pooled CPM >= 2.0, line CPM >= 10.0 and line
CPM >= 0.25 x the median line CPM (COMP_POOLED_MIN_CPM, COMP_MIN_CPM, COMP_LINE_FRAC). With at least 200 of them
(COMP_MIN_GENES), a profile's shift is the median over them of `Y - baseline`; else 0 (flagged). Every corrected
value has a twin without the shift (`W1_raw`, `DD_lfc_raw`, `DDL_lfc_raw`, `beta_uncorrected`).

**Well effect.** `W1` = median over lines of `Y - baseline - shift`, over every line with a value (the number of
lines is written; fewer than 5 is a flag).

**Position correction.** For each well and token, the position effect is the median of W1 over the non-vehicle wells
of other drugs at the same slot on every plate (at least 3 such wells, MIN_SLOT_WELLS; else 0, flagged). A second
pass uses only donor values with |pass-1 z| < 3 (POS_CLEAN_Z). `W2 = W1 - position_effect`; `W1` is its twin.

**z and plate factors.** Per token, the centre and scale of W2 over the non-vehicle wells: median and 1.4826 x MAD
(SD when MAD is 0; no z when both are 0; the source is written). A plate-dose group (>= 20 non-vehicle wells,
PLATE_SCALE_MIN_WELLS; smaller ones join their plate's largest group) has the spread ratio
`MAD(group) / median MAD(same dose on other plates)` per token; its factor is `max(1, median over tokens of the
ratio)` (tokens with pooled CPM >= `--plate-factor-min-cpm`, default 0: every token); a token's divisor is
`max(factor, ratio / 1.3)` (PLATE_SCALE_BAND). `Z = (W2 - centre) / scale / divisor`; `Z_unscaled` without the
divisor; the raw factor (before `max(1, .)`) is written.

**Drug-dose values.** A drug-dose is (drug, conc) (conc NaN: (drug, plate)); the vehicle wells form the vehicle's
drug-dose. Over its wells: `DD_lfc` = mean W2, `DD_lfc_W0` = mean W1, `DD_z = sum Z / sqrt(k)`, one-sided p from
DD_z (log10 form), BH q per token over all drug-doses (log10 form beside q), calls at q < 0.10 and |DD_lfc| >=
log2(1.2) (Q_CUT, LFC_MIN); the same from the unscaled z. Every well is used; flags never remove a well, line, token
or drug-dose from any estimate. The only option that changes the pooled sets is `--exclude-plates LIST` (default
none), whose values are written as an additional view under `atlas/effects/exclude_plates/` beside the default
values.

**Relative abundance.** `A = log2((frac + eps) / (ref + eps))` with `frac` the line's share of the well's cells,
`ref` its median share over the non-vehicle wells of the plate and `eps = 0.5 / median cells per well`; the same
position correction gives `A2`; `zA = (A2 - centre) / sqrt(max(scale^2 - count variance, (0.25 x scale)^2) +
count variance)`; `DD_A` = mean A2 over used wells, `DD_A_uncorrected` = mean A.

**Per-line slope.** For each well of a drug-dose with at least one called token and each line: over the called
tokens, `beta = sum(x y) / sum(y y)` with `x` the line's residual and `y` = DD_lfc, and the Pearson r (n >= 3); n is
written; fewer than 10 tokens and fewer than 20 called tokens are flags.

**Uncorrected abundance z.** `zA_uncorrected` is the same z from A (no position correction), with A's own centre
and scale; `DD_Az_uncorrected` = sum of it over the used wells / sqrt(k).

**Replicate agreement.** For a drug-dose with at least 2 used wells: the REPLICATE_TOP (500) tokens with the largest
|DD_z| (ties at the cut by token key, counted); for each pair of used wells the Pearson r of their Z over these
tokens when at least REPLICATE_MIN_N (10) values are finite in both and both standard deviations are > 0;
`replicate_r` = mean of the pair r's; `replicate_n_genes`, `replicate_n_pairs` written.

**Well context.** Per well: cells, UMI per cell and genes per cell, each as log2 of the value over the median of the
plate's non-vehicle wells (`cells_log2_vs_plate`, `umi_per_cell_log2_vs_plate`, `genes_per_cell_log2_vs_plate`); the
median of that value over the other non-vehicle wells of the same plate row with a value (`row_*_log2`, NaN without
one, `n_row_peers` written); `cells_log2_minus_row`. Per drug-dose: their means over the used wells, the maxima over
used wells (`cells_log2_vs_plate_max_used_well`, `cells_log2_minus_row_max_used_well`), and the maximum over the
drug's higher concentrations (`cells_log2_max_higher_dose`). `DD_poseff` = mean position effect over the used wells.

**Position check.** The well position of a sample is the barcode field value shared by most cells; `slot_purity` =
top / sample cells, ties written (`slot_top_tied`); `well_position_check.csv` gives per field the median and minimum
purity and duplicate positions.

**Keys.** Every entity gets a label-free index (contract 3.3): tokens by reads_total descending then a 128-bit data
digest; identical data form a tie group; lines, plates, wells, drugs and drug-doses the same way from their data.

**Flags.** Each flag is a registry entry with its rule and thresholds (`docs/flags/core.md`). Changing a flag
threshold (`--min-cells`, registry values) changes flags only.

<!-- gen:params effects -->
Parameters of stage `effects` (`schema.param`; 16 records):

| name | value | unit | definition |
|---|---|---|---|
| `ABUND_VAR_FLOOR` | 0.25 |  | abundance z: well variance at least (this x scale)^2 |
| `COMP_LINE_FRAC` | 0.25 |  | composition genes: line CPM at least this fraction of the median line's CPM |
| `COMP_MIN_CPM` | 10.0 | CPM | composition genes: the line's CPM at least this |
| `COMP_MIN_GENES` | 200 | genes | composition genes needed per line and profile, else shift 0 |
| `COMP_POOLED_MIN_CPM` | 2.0 | CPM | composition genes: pooled CPM at least this |
| `LFC_MIN` | 0.2630344058337938 | log2 | calls: \|DD_lfc\| at least this (log2 1.2) |
| `LIB_PSEUDO` | 1.0 | reads | log CPM: library size plus this |
| `MAD_SCALE` | 1.4826 |  | the MAD of a normal sample times this is its standard deviation |
| `MIN_SLOT_WELLS` | 3 | wells | same-slot donor wells needed for a position effect |
| `PLATE_SCALE_BAND` | 1.3 |  | a token's own ratio divided by this bounds its factor below the group's |
| `PLATE_SCALE_MIN_WELLS` | 20 | wells | plate-dose groups with fewer non-vehicle wells take the factor of their plate's largest group |
| `POS_DONOR_Z` | 3.0 |  | pass-2 position donors: \|pass-1 z\| below this for the token |
| `PSEUDO_COUNT` | 0.5 | reads | log CPM: counts plus this |
| `Q_CUT` | 0.1 |  | calls: BH q below this |
| `REPLICATE_MIN_N` | 10 | genes | replicate agreement: values finite in both wells needed |
| `REPLICATE_TOP` | 500 | genes | replicate agreement: top tokens by \|DD_z\| |
<!-- /gen:params -->

### 2.3 tensor

<!-- gen:stages tensor -->
Status of `tensor`: converted (package core, contract 2.0.0).
<!-- /gen:stages -->

**Tensor.** Per (token, well, line): `R_W0 = Y - baseline - shift` and `R = R_W0 - position_effect` (both stored,
float32; `--no-well-tensor` stores neither); `R_raw = R_W0 + shift`. Per (token, drug-dose, line): means of R, R_W0
and `Y - baseline` over the used wells, and z with the line's own centre and scale (and the plate divisor; an
unscaled twin). Values are written for every line with a profile; a line CPM below 0.25 x the median line or below
0.25 x the pooled CPM, and an expected count below 2 (line CPM x profile UMI / 1e6), are flags, not blanks.

<!-- gen:params tensor -->
Parameters of stage `tensor` (`schema.param`; 1 records):

| name | value | unit | definition |
|---|---|---|---|
| `CHECK_TOL` | 0.0001 |  | largest \|difference\| the tensor self-checks accept |
<!-- /gen:params -->

### 2.4 tables

<!-- gen:stages tables -->
Status of `tables`: converted (package tables, contract 2.0.0).
<!-- /gen:stages -->

**The tables stage.** The tables stage writes per-entity tables of the pooled values of the effects stage and the
per-line values of the tensor stage. It writes one row per gene token and drug-dose (`tables/gene_dd.parquet`), per
gene token and line (`line_effects.parquet`), per drug-dose and line (`drug_line_response.parquet`), and one row per
gene token, drug-dose, drug, line, plate, plate-dose group and well. It writes every pair of wells on one plate, every
pair of drug-doses with wells on a common plate, every pair of plates and every pair of doses of one drug. Every value
depends only on the counts and the experimental design; rows are ordered by the label-free keys of `keys.py`. Flags
are written in flag columns and under `tables/flags/`; no value, row, order or cut depends on a flag.

**Calls and counts.** A gene token is called up at a drug-dose when the effects stage's q of the one-sided test is
below Q_CUT and the pooled log2 fold change is at least LFC_MIN (down: the mirror); `call_unscaled` applies the same
rule to the q computed without the plate factor. Per line, a gene token counts toward `n_lines_up` when its per-line z
is at least LINE_Z and its per-line log2 fold change is at least LFC_MIN; `lines_up_keys` lists every such line by
per-line z (ties by line key), so `n_lines_up` is its length. The per-line cut t of line_effects, drug_line_top and
drug_line_response is calibrated on the per-line z of every (gene token, drug-dose) pair with pooled abs(z) below
NULL_POOLED_Z: t is the smallest value from LINE_Z_FLOOR upward, on a grid of CAL_STEP, at which the expected count of
chance values beyond t over the drug-doses of a token (the tail fraction times the median count of drug-doses with a
value) is at most LINE_CHANCE_MAX. `info.json["calibration"]` records the tails, t and whether the grid end was
reached.

**Vehicle-referenced fold change.** `lfc_vs_dmso` = pooled lfc + the mean, over the drug-dose's used wells, of the
plate's vehicle offset (`atlas/effects/plate_offset.npy`, defined by core 3.3 step 5: the median over lines of the
plate baseline minus the vehicle log CPM of the plate); the vehicle is the drug whose label starts with
VEHICLE_PREFIX ("DMSO") or the label given with `--vehicle`, and the number of vehicle wells per plate is in
`tables/plates.parquet` (`n_vehicle_wells`). `lfc_vs_dmso_W0` is the same from the pooled lfc without the
well-position correction. The flag `dd_gene_vehicle_ref_sign_differs` marks a sign difference of at least
its threshold.

**Lists of k of N.** Every capped list states its population: `drug_line_top` holds the first TOP_CELLS (drug-dose,
line) cells per gene token and direction by per-line z beyond t, with `n_cells_passing` (N) and `n_tied_beyond`; the
full set is `tensor/DDL_z.npy`. `drugdoses.top_up_cols` holds the first TOP_GENES called tokens by z, with N =
`n_genes_up`; the full set is `gene_dd.parquet` rows with `call == 1`.

**Line selectivity and abundance.** For a drug-dose and line, `n_genes` counts the gene tokens with abs(per-line z)
at least t; `rel_log2 = log2((n_genes + 1) / (m + 1))` with m the line's median n_genes over drug-doses; `sel_z` is
rel_log2 minus its median over the drug-dose's lines, divided by max(1.4826 x MAD, SEL_MAD_FLOOR). The abundance and
response values are the effects stage's, with their uncorrected twins. The flags `dl_sel_z_ge_and_n_genes_ge` and
`dl_abundance_z_le` mark sel_z and abundance_z beyond their thresholds.

**Neighbouring wells.** For every ordered pair of drug-doses with wells on a common plate, `dd_pairs.parquet` gives
the smallest distance between their wells (Chebyshev distance on the 8 x 12 grid; 1 = side or corner contact) and how
many of the first drug-dose's called gene tokens the second moves with the same sign at abs(z) >= NB_Z (`shared`,
`share`, `top_share`), and the same shares at the first drug's other doses (`other_share`), at the second drug's
other doses (`partner_own_share`) and at its lower doses (`dose_k`). The drug identity is the design drug key; no
annotation enters. The flags `nb_touching_*` mark touching pairs beyond the share thresholds and split them by the
other-dose shares; `info.json["neighbour_flags"]` gives, per flag, the touching pairs set and the count expected from
the pairs three or more wells apart (far pairs set / far pairs judged x touching pairs judged).

**Dose and plate.** `drugs.parquet` gives per drug the drug-doses (ascending conc), the called tokens per dose, and
whether two of its doses share a plate; `wells.parquet` and `drugdoses.plates` give the plate and well of every dose.

**Signatures.** `drugdose_signatures.gmt` holds, per drug-dose, the set of gene tokens with call +1 and the set with
call -1 (members: the token label; one entry per token; empty sets written); `drugdose_signatures_unscaled.gmt` uses
`call_unscaled`.

**What the tables stage does not write.** Drug annotations (Tahoe moa_fine classes and targets), cell-cycle shares and
slopes, module correlations, name-pattern classes, salt-form names and the genotype status columns are cross-references
(xref, round 5; genotype, round 6). The translation-inhibitor class is a suite list, written by xref only with
`--with-suite-lists`.

<!-- gen:params tables -->
Parameters of stage `tables` (`schema.param`; 17 records):

| name | value | unit | definition |
|---|---|---|---|
| `CAL_STEP` | 0.05 | z | calibration grid step and histogram bin width |
| `CAL_Z_MAX` | 50.0 | z | calibration grid end; abs(z) above it fall in the last bin |
| `LINE_CHANCE_MAX` | 0.05 | count | calibration: tail(t) x n_dd_reference <= this |
| `LINE_Z` | 2.0 | z | per-line count rule of gene_dd n_lines_up / n_lines_down: per-line z >= LINE_Z and lfc >= LFC_MIN (and the mirror) |
| `LINE_Z_FLOOR` | 4.0 | z | calibration: t is the smallest grid value >= this with expected chance count <= LINE_CHANCE_MAX |
| `MAX_LINES_LISTED` | 12 | lines | legacy units only (drug_effects lines_up / lines_down text) |
| `MIN_ACTIVE_GENES` | 10 | genes | drugs lowest_active_dose_index and n_doses_active: a dose counts when its called genes >= this |
| `NB_DOSE_TOPK` | 10 | genes | neighbour statistics: the top shared genes for dose_k |
| `NB_TOPK` | 30 | genes | neighbour statistics: the partner's top called genes for top_share |
| `NB_Z` | 3.0 | z | neighbour statistics: s3 = sign(z) where abs(z) >= NB_Z |
| `NULL_POOLED_Z` | 2.0 | z | calibration null: per-line z of (gene, drug-dose) pairs with pooled abs(z) < this |
| `RMS_CLIP` | 10.0 | z | drug_line_response rms_z clips per-line z at +-this (rms_z_unclipped beside it) |
| `ROW_GROUP_GENES` | 256 | genes | genes per row group of the partitioned tables (fixed; never from memory) |
| `SEL_MAD_FLOOR` | 0.25 | log2 | sel_z denominator floor |
| `STRONG_LFC` | 0.5849625007211562 | log2 | per-line count rule of line_effects: per-line z >= t and lfc >= STRONG_LFC (and the mirror) |
| `TOP_CELLS` | 15 | rows | drug_line_top rows per gene and direction (k of N, N = n_cells_passing) |
| `TOP_GENES` | 15 | genes | drugdoses top_up_cols / top_down_cols length (k of N, N = n_genes_up / n_genes_down) |
<!-- /gen:params -->

### 2.5 embed

<!-- gen:stages embed -->
Status of `embed`: converted (package space, contract 2.0.0).
<!-- /gen:stages -->

The stages embed, relations and graph (items 1-7: embed; 8-9: relations; 10-12: graph; 13-15: all three).

1. **Inputs.** The per-line z of every token at every drug-dose x line context (`tensor/DDL_z.npy`, D x L contexts),
   the pooled drug-dose z, log10 q and calls of core (`atlas/effects/DD_*`), per-line baseline CPM (`line_cpm`), the
   compound halves of the drug-dose keys and the per-line z cut calibrated by tables. The uncorrected versions of each
   (`*_unscaled`) give twins. No annotation, name, label or flag is an input of a number.
2. **Fit set.** Drug-doses: at least `min_active` called tokens pooled, or `min_active` tokens at abs z >= 5 in at
   least 2 lines; when fewer than 5 pass, every drug-dose. Tokens: at least `min_responsive` hits (abs per-line z >=
   3) over the fit drug-doses' lines, and called at some drug-dose or with line evidence (2 lines at abs z >= the
   calibrated cut at one drug-dose). Contexts: of fit drug-doses, with a finite z for at least max(10, 20 % of tokens).
   The counts (k of N) are in `embed/info.json`. The fit set only chooses the rows and columns the SVD is fitted on:
   every token, context and drug-dose is then projected.
3. **Standardising.** Per token over the fit contexts: z clipped to +-8, missing values 0, row mean subtracted,
   divided by max(row SD, median row SD of the fit tokens). The same map is applied to every token's row and to the
   uncorrected rows (twins).
4. **Broad components.** A first SVD (10 components) of the standardised fit matrix; each of the first 3 components
   that at least max(200, 5 % of the fit tokens) rows follow with abs cosine >= 0.3 is removed before the main fit. The
   removed components (singular values, token loadings, context and drug-dose loadings) are saved, and the space
   fitted without removal is written as the `*_with_broad` twin.
5. **The space.** A deterministic block Krylov SVD (k components, 6 subspace iterations, 20 extra columns, Gaussian
   start from a seed built from sizes only; signs fixed by the largest entry of each left vector). Token vectors are
   the standardised rows times the right singular vectors (principal coordinates); unit vectors give cosines.
   Context vectors and drug-dose vectors are the standardised columns projected on the left singular vectors and
   divided by the singular values. Lines get baseline vectors (median-centred log2 CPM projected the same way) and
   response slopes (each line's context vectors regressed on the mean context vector of the drug-dose).
6. **Half spaces.** The same fit on the contexts of each compound half (halves from the drug-dose keys, fixed by a
   label-free hash). They give two cosines per token pair for the reproducibility rules.
7. **Drug-dose similarity.** For every ordered pair of drug-doses: the cosine of the pooled signatures (z kept where
   abs z >= 3 or q below core's q cut, clipped to +-10), the cosine of the unthresholded signatures, the cosine of the
   concatenated context vectors, and the number of tokens called in the same direction; all four with uncorrected
   twins. Ranks per drug-dose with ties marked.

<!-- gen:params embed -->
Parameters of stage `embed` (`schema.param`; 22 records):

| name | value | unit | definition |
|---|---|---|---|
| `BROAD_EXAMINED` | 10 | components | components of the first SVD examined for removal |
| `BROAD_FRAC` | 0.05 | share | removal needs max(BROAD_MIN, BROAD_FRAC x n_fit_genes) following tokens |
| `BROAD_MAXPC` | 3 | components | only the first BROAD_MAXPC components may be removed |
| `BROAD_MIN` | 200 | tokens | as BROAD_FRAC |
| `BROAD_R` | 0.3 | cosine | a token follows a component when abs(cosine of its row with the component) >= BROAD_R |
| `BROAD_TOP_DD` | 5 | rows | length of the legacy drug-dose label lists of broad_components.csv |
| `COMPONENT_TOP_DD` | 10 | rows | length of the legacy drug-dose label lists of components.parquet |
| `COMPONENT_TOP_GENES` | 15 | rows | length of the legacy gene label lists of components.parquet |
| `COMPONENT_TOP_LINES` | 8 | rows | length of the legacy line label list of components.parquet |
| `CTX_MIN_FINITE` | 10 | tokens | context rule: finite tokens >= max(CTX_MIN_FINITE, CTX_MIN_FINITE_FRAC x G) |
| `CTX_MIN_FINITE_FRAC` | 0.2 | share | context rule (share of G) |
| `FIT_MIN_DD` | 5 | drug-doses | fewer fit drug-doses by the rule: every drug-dose is fitted (fit_set_rule all_dd) |
| `FIT_MIN_ROWS` | 10 | rows | fewer fit tokens or fit contexts: the stage stops with the counts |
| `HIT_Z` | 3.0 | z | a (token, drug-dose, line) value counts as a hit when abs(per-line z) >= HIT_Z |
| `LINE_ACTIVE_MIN_LINES` | 2 | lines | drug-dose fit rule: lines with line_hits >= min_active |
| `LINE_ACTIVE_Z` | 5.0 | z | line_hits count tokens with abs(per-line z) >= LINE_ACTIVE_Z; also the floor of line_z |
| `LINE_RESP_MIN_LINES` | 2 | lines | token line evidence: lines with abs(per-line z) >= line_z at one drug-dose |
| `SIM_CLIP` | 10.0 | z | signatures clipped to +-SIM_CLIP |
| `SIM_KEEP_Z` | 3.0 | z | keep rule of the pooled signature: abs(DD_z) >= SIM_KEEP_Z or log10 q below log10(Q_CUT) |
| `SVD_ITER` | 24 | iterations | subspace iterations of the Krylov SVD |
| `SVD_OVERSAMPLE` | 20 | columns | oversampling of the Krylov SVD |
| `Z_CLIP` | 8.0 | z | per-line z clipped to +-Z_CLIP in X and every projection input |
<!-- /gen:params -->

### 2.6 relations

<!-- gen:stages relations -->
Status of `relations`: converted (package space, contract 2.0.0).
<!-- /gen:stages -->

8. **Gene relations.** For every token with a vector: its partners among the n - 1 others by absolute cosine (100
   written by default, `--relations-top all` for every pair), the robust z of the cosine within the token's own
   distribution (median and 1.4826 x MAD over the n - 1 others), the same z and the rank seen from the partner, the
   cosines in the two half spaces, and a sign-concordance FDR: among each token's 50 closest partners in one half, the
   share of sign disagreements in the other half above a cut, made monotone. The half rule code (2, 1, 0, -1) states
   which of the fixed rules the two half cosines meet.
9. **Lines shared by a pair.** Lines are counted for a token unless one of the two core line flags is set (line CPM
   below 0.25 of the token's median line or of its pooled CPM). For each pair: the counts, the shared lines, their
   Jaccard index and lineage_p, the share of pairs from a null of up to 8,000 tokens in the same Jaccard bin with at
   least that absolute cosine. These numbers are flag-derived (they change with the flags); the pair flag
   `pair_lines_restricted_jaccard_ge` states the rule.

The null of item 9: P = the tokens with a vector and at least one counted line, in col order; when P has more than
LINEAGE_NULL_MAX (8,000) tokens, that many are drawn without replacement with
`default_rng(label_free_seed("relations.lineage_null", |P|, LINEAGE_NULL_MAX))` and sorted by col (a seed from the
purpose and the sizes only).

<!-- gen:params relations -->
Parameters of stage `relations` (`schema.param`; 11 records):

| name | value | unit | definition |
|---|---|---|---|
| `FDR_GRID_STEP` | 0.01 | cosine | grid of the FDR curve: t = 0.00, 0.01, ..., 1.00 |
| `FDR_TOP` | 50 | rows | partners per token in half A used by the FDR curve |
| `LINEAGE_BIN_WIDTH` | 0.1 | Jaccard index | Jaccard bins of the lineage null: [0, 0.1), ..., [0.9, 1.0] |
| `LINEAGE_COS` | 0.5 | cosine | abs(cos) cut of the per-bin share written to info.json |
| `LINEAGE_NULL_MAX` | 8000 | tokens | tokens in the lineage null sample |
| `LINEAGE_TIE` | 1e-06 | cosine | abs(cos) tolerance of the lineage p count |
| `MAD_FLOOR` | 1e-06 | cosine | lower bound of the MAD in z_gene and z_ba |
| `ONE_HALF` | 0.5 | cosine | half_rule_code 1 needs max_abs_half_cos >= ONE_HALF and min_abs_half_cos < REPRO_MIN |
| `REPRO_FDR` | 0.1 | share | half_rule_code 2 needs fdr <= REPRO_FDR |
| `REPRO_MIN` | 0.2 | cosine | half_rule_code 2 needs min_abs_half_cos >= REPRO_MIN |
| `TOP` | 100 | rows | default partners per token (option --relations-top) |
<!-- /gen:params -->

### 2.7 graph

<!-- gen:stages graph -->
Status of `graph`: converted (package space, contract 2.0.0).
<!-- /gen:stages -->

10. **Gene graph and modules.** Edges: each token's 15 strongest relations rows with abs cosine >= 0.3 and half rule
    code 2, or code 1 with abs cosine >= 0.5 (ties at the cut kept). Louvain communities (resolution 1, seed from
    sizes), split again when larger than 300 tokens or loose (mean abs cosine < 0.3), up to 4 levels. Communities of at
    least 5 tokens are modules, numbered by size, then by their smallest token key. Each module's first singular vector
    splits members by sign of their projection; the two sides are arms when the smaller has at least 5 tokens and the
    mean cosine between sides is <= -0.2.
11. **Maps.** Two t-SNE maps from each node's 90 nearest nodes: the nodal map with distance 1 - abs cosine (opposite
    vectors are near), the signed map with 1 - cosine (opposite vectors are apart). Tokens with identical data share
    one node and one position. Spread layouts place each module (nodal map) or arm (signed map) as a disc at an anchor
    from classical MDS of the module directions, keeping each member's offset. Partner preservation is the share of
    each token's 15 strongest partners found among its 50 nearest map neighbours, with the chance level kk / (n - 1).
12. **Module values.** Per module, every drug-dose and line: the mean per-line z of the plus arm minus the mean of the
    minus arm (single-armed modules: the mean), and the same for pooled z, with uncorrected twins; per line, the mean
    absolute value over the 8 drug-doses of largest absolute pooled module z. Pearson and Spearman correlations of the
    pooled module z with four technical covariates of core (UMI, genes and cells per well relative to the plate,
    composition shift) over every drug-dose with values, and a permutation null of the largest correlation.
13. **What is flagged, not removed.** Tokens with a zero projection, tokens called only at flagged drug-doses, pairs
    restricted to few shared lines, modules whose pooled z correlates with a covariate: each is a registry flag in a
    flag column; nothing is left out of a table or an array because of a flag.
14. **Determinism.** Every order is a key order, every tie is broken by a key or marked, every seed is built from a
    purpose and sizes, the arithmetic is done in fixed blocks of 128 tokens, so results do not change with labels,
    input order, file splits or `--memory-gb`. Library versions are recorded in each `info.json`.
15. **Versions.** embed 6, relations 6, graph 8 (contract 2.0.0).

Modules are named M<id>; list overlaps are xref columns of validation/modules.csv ([validation.md](validation.md)).

<!-- gen:params graph -->
Parameters of stage `graph` (`schema.param`; 24 records):

| name | value | unit | definition |
|---|---|---|---|
| `ARMS_OPPOSITE` | -0.2 | cosine | arms_opposite needs mean_cos_between_arms <= ARMS_OPPOSITE and n_minus >= MIN_MODULE |
| `COV_NULL_Q` | 0.99 | share | quantile of the permutation maximum written per covariate |
| `COV_PERM` | 200 | permutations | permutations of the covariate null |
| `K_EDGES` | 15 | edges | edges per node (plus ties at the cut) |
| `K_LAYOUT` | 90 | nodes | neighbours per node for t-SNE |
| `LOOSE_COS` | 0.3 | cosine | communities with > 2 MIN_MODULE tokens and mean off-diagonal abs cos < LOOSE_COS are split again |
| `MAX_MODULE` | 300 | tokens | communities with more tokens are split again |
| `MIN_EDGE` | 0.3 | cosine | an edge needs abs_cos >= MIN_EDGE |
| `MIN_MODULE` | 5 | tokens | communities with >= MIN_MODULE tokens are modules |
| `N_MOD_DRUGS` | 8 | drug-doses | length of the top_dd lists of modules.parquet |
| `N_SPREAD_DD` | 8 | drug-doses | drug-doses by abs module_pooled_z entering module_line_spread |
| `ONE_HALF_EDGE` | 0.5 | cosine | half_rule_code 1 rows need abs_cos >= ONE_HALF_EDGE |
| `PRESERVE_K` | 50 | nodes | partner preservation: nearest nodes on a layout |
| `PRESERVE_TOP` | 15 | rows | partner preservation: relations rows with rank <= PRESERVE_TOP |
| `RESOLUTION` | 1.0 |  | Louvain resolution |
| `SPLIT_DEPTH` | 4 | levels | refinement levels |
| `SPREAD_FILL` | 0.4 | share | spread layouts: fill of a group's disc |
| `SPREAD_FILL_ISLANDS` | 0.6 | share | spread layouts: fill of the islands |
| `SPREAD_GAP` | 0.3 |  | spread layouts: gap between groups |
| `SPREAD_LINK` | 3.0 |  | spread layouts: link length |
| `SPREAD_NEAR` | 5 | nodes | spread layouts: grouped nodes a free node is placed among |
| `TSNE_INIT_SD` | 0.0001 |  | standard deviation of each t-SNE init axis |
| `TSNE_ITER` | 1000 | iterations | t-SNE iterations |
| `TSNE_PERPLEXITY_MAX` | 30 |  | perplexity = max(2, min(TSNE_PERPLEXITY_MAX, (min neighbours per row - 2) / 3)) |
<!-- /gen:params -->

### 2.8 comparisons

<!-- gen:stages comparisons -->
Status of `comparisons`: converted (package comparisons, contract 2.0.0).
<!-- /gen:stages -->

**The comparisons stage.** The comparisons stage compares groups of cell lines and correlates per-line values over
lines. It reads the outputs of the effects, tensor, tables and relations stages and writes every test it computes:
its contrast or correlation, the standardised statistic, p and BH q as log10 values, the number of lines used on each
side, and the same numbers computed without each correction (the twins). Groups of lines are defined from the counts
only; no genotype record, organ, drug annotation or gene name enters any number. Comparisons of genotype groups,
organ strata and drug-target classes are cross-references, written by the xref layer with the same test
(`comparisons.test_groups`).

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
is 0) and clipped at +-Z_CLIP (10), is its per-line response there (`slots/resp_z.npy`; `resp_z_unclipped.npy` and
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

Full text: [comparisons.md](comparisons.md).

<!-- gen:params comparisons -->
Parameters of stage `comparisons` (`schema.param`; 60 records):

| name | value | unit | definition |
|---|---|---|---|
| `ARR_CAP` | 1000000000000.0 | arrangements | arrangement counts capped at this |
| `CAL_DOF_MIN` | 3 | dof | calibration samples pairs (and genes) with dof >= this |
| `CARRY_Z2` | 1.0 | z^2 | a slot carries the response contrast when its same-direction z^2 is >= this |
| `DISTINCT_MIN` | 0.5 | share | guard: own permutation values with fewer than this share of distinct values |
| `FEW_ARRANGEMENTS` | 1000 | arrangements | guard: fewer arrangements over the target's used lines than this |
| `GC_MIN` | 200 | tests | inflation factor needs this many finite T and null values (else 1) |
| `GC_SEED` | 17 | seed | seed of that subsample (a constant) |
| `GC_SUBSAMPLE` | 200000 | values | null values subsampled for the inflation factor |
| `JACCARD_CO` | 0.5 | Jaccard | two low-count sets overlap when the Jaccard index of their low sides is >= this |
| `K_DD` | 10 | drug-doses | default of --response-drugdoses: drug-doses selected per gene for its responses |
| `LEVEL_CAL_MIN` | 1000 | values | calibration factor computed only from this many null values (else 1) |
| `LEVEL_CAL_PCT` | 99 | percentile | calibration factor = this percentile of null normal scores / norm.isf((1 - pct / 100) / 2) |
| `LEVEL_DD_NULL_DD` | 50 | drug-doses | level-cells calibration: drug-doses sampled |
| `LEVEL_DD_NULL_GENES` | 400 | genes | level-cells calibration: genes sampled |
| `LEVEL_DD_NULL_PERMS` | 50 | permutations | level-cells calibration: permutations per gene |
| `LEVEL_DIR_BOOT` | 1000 | resamples | p_r_diff: bootstrap resamples of lines for kappa |
| `LEVEL_DIR_DRAWS` | 2000 | draws | p_r_diff: draws per grid value |
| `LEVEL_DIR_GRID` | "[0. 0.05 0.1 0.15 0.2 0.25 0.3 0.35 0.4 0.45 0.5 0.55 0.6 0.65\n 0.7 0.75 0.8 0.85 0.9 0.95]" | abs(rho) | p_r_diff: common strengths evaluated (linspace(0, 0.95, 20)) |
| `LEVEL_GENE_BLOCK` | 256 | genes | genes per compute block of level_dd |
| `LEVEL_NULL_PAIRS` | 2000 | pairs | level-pair calibration: pairs sampled |
| `LEVEL_NULL_PERMS` | 100 | permutations | level-pair calibration: Freedman-Lane permutations per sampled pair |
| `LEVEL_PAIR_BLOCK` | 50000 | pairs | directed pairs per compute block |
| `LEVEL_PCS` | 3 | components | principal components of the baseline levels used as covariates |
| `LEVEL_PC_MIN_GENES` | 10 | genes | PCs from the genes used in every line when at least this many, else from every gene |
| `LOW_FRAC` | 0.25 | fraction | low-count line of a gene: line_cpm < LOW_FRAC x pooled_cpm |
| `NULL_BINS` | [10, 50, 200, 600] | sets | overlap bins of n_overlap_sets: <= 10, 11-50, 51-200, 201-600, > 600 |
| `NULL_CONTROL_GENES` | 300 | genes | control targets per control set |
| `NULL_CONTROL_SETS` | 200 | sets | control sets drawn evenly over the overlap bins |
| `NULL_MAX` | 2000000 | values | pooled-null values kept per (set, kind) (subsample) |
| `N_RANDOM` | 60 | sets | random line sets |
| `OTHER_MEDIAN_FRAC` | 0.25 | fraction | other line of a gene: not low and line_cpm >= OTHER_MEDIAN_FRAC x median_line_cpm |
| `OWN_ALPHA` | 0.01 | probability | guard: binomial P(X >= k) of the own exceedances under the pooled p below this |
| `PAIR_ROW_GROUP_GENES` | 256 | genes | genes per row group of level_pairs.parquet |
| `PERMS` | 200 | arrangements | label arrangements per line set when the set has more than PERMS + 1 arrangements |
| `RANDOM_DRAWS` | 200 | draws | candidate draws per random set |
| `RANDOM_PHI_MAX` | 0.5 | abs(phi) | a random set is accepted when abs(phi) to every reference low-count set is below this |
| `RANDOM_REF_SIDE` | 5 | lines | reference low-count sets for that rule: n_low >= this and n_other >= this |
| `REDRAW_MAX` | 20 | rounds | random arrangements equal to the observed one are redrawn up to this many rounds |
| `REF_LINE_DD` | 20 | drug-doses | line-wide responsiveness used only with >= REF_LINE_DD qualifying drug-doses |
| `REF_LINE_DRUGS` | 20 | drugs | ... from >= REF_LINE_DRUGS distinct drugs |
| `REF_LINE_FINITE_SHARE` | 0.5 | share | line-wide row mean taken when the row is finite in more than this share of lines |
| `REF_LINE_GENES` | 10 | genes | line-wide responsiveness: drug-doses with >= REF_LINE_GENES members enter |
| `REF_LINE_R` | 0.5 | r | ... and split-half r over the two compound halves >= REF_LINE_R ... |
| `REF_LINE_SD` | 0.1 | ratio | ... or its SD over lines < REF_LINE_SD |
| `REF_MAX` | 500 | genes | reference members per drug-dose: the first REF_MAX candidates by abs(DD_z) desc, col asc |
| `REF_MEAN_MIN` | 0.5 | z | own reference used when its mean over lines is >= REF_MEAN_MIN; also the line-wide row rule |
| `REF_MIN_GENES` | 50 | genes | a reference value needs this many members with a value in the line (gene and partners left out) |
| `REF_OWN_SHARE` | 0.5 | share | own reference used when finite in more than this share of lines |
| `RESP_BLOCK` | 256 | targets | targets per compute block of a set test |
| `RESP_Z_CLIP` | 10.0 | z | per-line z clipped at +-RESP_Z_CLIP in resp_z (unclipped twin kept) |
| `ROW_GROUP_ROWS` | 250000 | rows | most rows per row group of the set-test tables (whole sets per row group) |
| `R_CLIP` | 0.999999 | r | r clipped at +-R_CLIP before t = r sqrt(dof / (1 - r^2)) |
| `SET_BLOCK` | 2000 | sets | sets per block of the overlap products |
| `TAIL_MIN_COUNT` | 10 | values | the tail is used where fewer than this many null values reach the statistic |
| `TAIL_MIN_EXCESSES` | 50 | values | the tail is fitted only with this many positive excesses |
| `TAIL_N` | 250 | values | pooled null: generalized-Pareto tail fitted to the TAIL_N largest values |
| `TAIL_SHAPE_MAX` | 1.0 | shape | fitted shape capped at this |
| `THREADS` | 4 | threads | workers over compute units |
| `VAR_FLOOR` | 0.1 | share | contrast: pooled within-side variance >= VAR_FLOOR x the row's variance over its used lines |
| `Z_SIG` | 3.0 | z | reference candidates: DD_call != 0 or abs(DD_z) >= Z_SIG |
<!-- /gen:params -->

### 2.9 reference

<!-- gen:stages reference -->
Status of `reference`: converted (package reference, contract 2.0.0).
<!-- /gen:stages -->

**Where cross-references enter.** The numeric stages (build to comparisons) use counts and the experimental design
only. Public annotation, drug annotation, published gene lists and lists compiled for this suite enter afterwards,
in two stages: `reference` reads the source files and records which Tahoe token or drug each source record matches,
and `xref` joins those records to the finished numbers. Neither stage changes a number of an earlier stage, and no
earlier stage reads their files. Every column holding source text or a value computed from it has the role `xref` in
the README tables; every column whose value depends on a name rule names that rule.

**reference: one row per token and per drug.** `reference/genes.parquet` has one row for every gene token of Tahoe's
gene metadata (62,713), tokens without reads included. For each token it lists the HGNC record found by the first of
four steps that gives one (Ensembl id, approved symbol, a previous symbol of exactly one record, an alias of exactly
one record), the step used, and how many tokens share that record; Ensembl GTF coordinates with the step that found
the GTF row and the number of candidate rows; the UniProt entry with every matching accession; NCBI GeneIDs and the
NCBI summary as given. Shortened texts (`function`) sit beside the full source text (`function_full`). Every source
table is also written whole: every GTF gene row, every gene-set member with the tokens its symbol reaches, every STRING
protein and link with its combined_score (0-1000), every Compara paralogue pair with both identities, every ChEMBL
candidate of every drug with the route that found it. No size, score or chromosome cut removes a record; readers apply
cuts and state them. `reference/drugs.parquet` has one row per drug of the design with Tahoe's drug metadata as given
(differing rows of one drug are kept, joined with " || "), the name-rule keys and the ChEMBL parent chosen by a fixed
route order. The metadata column 'gpt-notes-approval' is not read; `reference/sources.json` records this, and the URL,
status, size, sha256 and release of every source.

**Matching rules.** A Tahoe symbol reaches every token that carries it; a published symbol also reaches the tokens
matched to the HGNC record that has it as approved symbol, or as the previous symbol of one record only. Drug labels
reach ChEMBL by structure (PubChem CID to InChIKey) and by four name rules (the label; the label without a trailing
bracketed group; a cation written first; trailing salt words removed), each also with Greek letters spelt out. Every
match is kept with the rule that made it; where several records match, the row shows the count and a flag.

Full text: [reference.md](reference.md).

<!-- gen:params reference -->
Parameters of stage `reference` (`schema.param`; 37 records):

| name | value | unit | definition |
|---|---|---|---|
| `CATIONS` | ["calcium", "sodium", "potassium", "magnesium", "zinc", "lithium"] |  | bracketed words read by cation_first |
| `CHEMBL_API` | https://www.ebi.ac.uk/chembl/api/data |  | ChEMBL web services base URL |
| `CHEMBL_BATCH` | 50 | ids | ids or InChIKeys per ChEMBL request |
| `CHEMBL_MOL_ONLY` | molecule_chembl_id,pref_name,molecule_hierarchy,max_phase,molecule_synonyms,molecule_type,atc_classifications |  | ChEMBL molecule fields requested |
| `CHEMBL_NAME_BATCH` | 40 | names | names per ChEMBL name request |
| `COMPARA` | {"key": "compara", "file": "compara_human_paralogues.tsv.gz", "url": "https://ftp.ensembl.org/pub/release-112/tsv/ensembl-compara/homologies/homo_sapiens/Compara.112.protein_default.homologies.tsv.gz"} |  | Ensembl Compara 112 human homologies: URL and the cached file of the human paralogue rows |
| `COMPARA_BLOCK_ROWS` | 200000 | rows | Compara rows per block written to the gzip cache while streaming |
| `COMPARA_KEEP` | ["gene_stable_id", "homology_gene_stable_id", "homology_type", "identity", "homology_identity"] |  | Compara columns kept in the cache |
| `COMPARA_LINE_BYTES` | 80 | bytes | text bytes of a line of the Compara cache (the read block's byte size) |
| `COMPARA_READ_ROWS` | 25000 | rows | Compara cache rows per read block (at most) |
| `COMPARA_ROW_HOLD` | 2400 | bytes | memory per row of a Compara read block (chunk size and need) |
| `DOWNLOAD_BYTES_PLAN` | {"hgnc": 16000000, "ensembl": 55000000, "uniprot": 15000000, "ncbi": 35000000, "reactome": 1000000, "hallmark": 100000, "string_links": 80000000, "string_info": 2000000, "compara": 40000000, "chembl": 2000000} | bytes | bytes per source assumed by need for a file not yet cached |
| `EMPTY_PARQUET_BYTES` | 4000 | bytes | bytes need counts for an output table without rows (the floor of every table) |
| `FUNCTION_MAX` | 1200 | characters | characters of the shortened UniProt function text in function (whole text: function_full) |
| `GREEK` | {"\u03b1": "alpha", "\u03b2": "beta", "\u03b3": "gamma", "\u03b4": "delta", "\u03b5": "epsilon", "\u03ba": "kappa", "\u03c9": "omega"} |  | Greek letters and their spelt names (greek_spelt) |
| `HASH_BLOCK` | 1048576 | bytes | bytes per sha256 update while streaming a download |
| `LEGACY_BLOCK_ROWS` | 1000000 | rows | STRING links or Compara pairs per block of the legacy string_pairs and paralogues |
| `MEM_BYTES` | {"libraries": 100000000, "hgnc_record": 1300, "gtf_row": 700, "uniprot_entry": 2300, "ncbi_row": 500, "gene": 3700, "gene_peak": 6600, "set_member": 170, "string_line": 16, "string_link": 16, "compara_row": 128, "compara_pair": 125, "paralogue_pair": 245, "legacy_link": 40} | bytes | memory per unit counted by need (measured on a full synthetic cache, about 15 % added): libraries, source rows, per gene (held, and at the gene-table peak), gene-set member, STRING line and link, Compara row and pair, legacy paralogue pair and string_pairs link |
| `NAME_RULES` | ["name", "name_without_bracket_suffix", "cation_first", "salt_words_removed"] |  | drug name rules in code order 0-3 (each also Greek spelt: code + 4) |
| `NEED_PLAN` | {"hgnc": 45000, "ensembl": 63000, "uniprot": 20500, "ncbi": 45000, "hallmark": 10000, "reactome": 460000, "string_links": 6860000, "string_info": 19622, "compara": 1500000} | rows | row counts need assumes for a source file not cached or without counts in its sidecar (full size): HGNC records, GTF genes, UniProt entries, NCBI rows, GMT members, STRING links and proteins, Compara pairs |
| `OUT_BYTES` | {"genes": ["G", 900, 3000], "annotations": ["G", 850, 3000], "token_ensembl_ids": ["G", 14, null], "hgnc_symbols": ["hgnc", 30, 120], "gtf_genes": ["gtf", 46, 120], "gene_coords": ["gtf", 27, 80], "string_proteins": ["proteins", 34, 120], "string_links": ["links", 3.2, 6], "string_pairs": ["links", 2.3, 5], "compara_pairs": ["pairs", 14, 24], "paralogues": ["pairs", 14, 30], "gene_set_members": ["members", 6, 12], "gene_sets": ["members", 6, 12], "drugs": ["DR", 600, null], "drug_metadata_variants": ["DR", 300, null], "chembl_candidates": ["DR", 200, null], "chembl_drug_targets": ["DR", 500, null]} | bytes | output bytes per unit counted by need, per file: the count it scales with, bytes per unit, bytes per unit at most (the disk_bound) or None |
| `PRIMARY_CHROMS` | ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "X", "Y", "MT"] |  | chromosome names counted as primary (the column primary_chrom; no row is left out) |
| `PROGRESS_STEP` | 10485760 | bytes | compressed bytes between progress lines of the Compara stream |
| `PUBCHEM_INCHIKEY` | https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/property/InChIKey/JSON |  | PubChem property URL giving the InChIKey of a CID |
| `SALT_WORDS` | ["acetate", "besylate", "bitartrate", "bromide", "calcium", "chloride", "citrate", "dihydrochloride", "dimaleate", "dimesylate", "disodium", "ditosylate", "fumarate", "hemifumarate", "hydrobromide", "hydrochloride", "hydrate", "lactate", "maleate", "malate", "mesylate", "monohydrate", "phosphate", "potassium", "sesquihydrate", "sodium", "succinate", "sulfate", "tartrate", "tosylate", "trifluoroacetate", "trihydrochloride", "hcl", "tfa"] |  | trailing words removed by salt_words_removed (case-folded, ',.' stripped) |
| `SET_MAX` | 1000 | tokens | legacy unit gene_sets.parquet only: largest number of tokens present in a set written |
| `SET_MIN` | 3 | tokens | legacy unit gene_sets.parquet only: smallest number of tokens present in a set written |
| `SOURCES` | [{"key": "hgnc", "file": "hgnc_complete_set.txt", "url": "https://storage.googleapis.com/public-download-files/hgnc/tsv/tsv/hgnc_complete_set.txt"}, {"key": "ensembl", "file": "Homo_sapiens.GRCh38.112.gtf.gz", "url": "https://ftp.ensembl.org/pub/release-112/gtf/homo_sapiens/Homo_sapiens.GRCh38.112.gtf.gz"}, {"key": "uniprot", "file": "uniprot_human_reviewed.tsv", "probe": false, "tries": 1, "timeout": 180, "url": "https://rest.uniprot.org/uniprotkb/stream?format=tsv&fields=accession,reviewed,gene_primary,protein_name,cc_function,xref_hgnc,xref_geneid&query=organism_id:9606%20AND%20reviewed:true", "paged": "https://rest.uniprot.org/uniprotkb/search?format=tsv&size=500&fields=accession,reviewed,gene_primary,protein_name,cc_function,xref_hgnc,xref_geneid&query=organism_id:9606%20AND%20reviewed:true"}, {"key": "ncbi", "file": "gene_summary.gz", "url": "https://ftp.ncbi.nlm.nih.gov/gene/DATA/gene_summary.gz"}, {"key": "reactome", "file": "ReactomePathways.gmt.zip", "url": "https://reactome.org/download/current/ReactomePathways.gmt.zip"}, {"key": "hallmark", "file": "h.all.v2024.1.Hs.symbols.gmt", "url": "https://data.broadinstitute.org/gsea-msigdb/msigdb/release/2024.1.Hs/h.all.v2024.1.Hs.symbols.gmt"}, {"key": "string_links", "file": "9606.protein.links.v12.0.txt.gz", "url": "https://stringdb-downloads.org/download/protein.links.v12.0/9606.protein.links.v12.0.txt.gz"}, {"key": "string_info", "file": "9606.protein.info.v12.0.txt.gz", "url": "https://stringdb-downloads.org/download/protein.info.v12.0/9606.protein.info.v12.0.txt.gz"}] |  | source URLs and cached files: HGNC complete set, Ensembl GTF 112, UniProt reviewed human, NCBI gene_summary, Reactome GMT, MSigDB hallmark 2024.1, STRING 12.0 links and info |
| `SOURCE_STATUSES` | ["downloaded", "cached", "failed", "offline", "absent"] |  | the one-word source statuses of sources.json |
| `STRING_BLOCK_ROWS` | 40000 | lines | STRING link lines per read block (at most) |
| `STRING_GZ_BYTES_PER_LINE` | 5 | bytes | gzip bytes per STRING links line at least: the first size of the key buffer when the cache sidecar records no line count |
| `STRING_LEGACY_MIN` | 400 |  | legacy unit string_pairs.parquet only: smallest STRING combined_score written |
| `STRING_LINE_BYTES` | 48 | bytes | text bytes of a STRING links line (the read block's byte size) |
| `STRING_ROW_HOLD` | 2000 | bytes | memory per line of a STRING read block (chunk size and need) |
| `UA` | tahoemap-reference/1 (research pipeline; Python urllib) |  | User-Agent header of every request |
| `UNIPROT_FIELDS` | accession,reviewed,gene_primary,protein_name,cc_function,xref_hgnc,xref_geneid |  | UniProt fields requested |
| `UNIPROT_QUERY` | organism_id:9606%20AND%20reviewed:true |  | UniProt query (reviewed human entries) |
<!-- /gen:params -->

### 2.10 xref

<!-- gen:stages xref -->
Status of `xref`: converted (package xref, contract 2.0.0).
<!-- /gen:stages -->

**xref effects.** The S-phase and G2/M-phase lists of Tirosh et al. (2016), with later HGNC symbols recorded as
additions, are summed into module columns by the same per-column computation core applies to a single token
(`atlas_core.token_set_effects`). For every token the pooled lfc over drug-doses is regressed on the two modules' pooled
lfc (one Huber reweighting at CC_HUBER robust SDs; every drug-dose with values, no flag selects rows); the slopes are
written whenever the 3 x 3 system is solvable, with the number of drug-doses used and the condition number. At every
drug-dose the predicted part `pred = S x slope_S + G x slope_G` uses slopes fitted without that drug-dose, and
`cc_share = min(abs(pred) / abs(lfc), 1)` when pred and lfc have one sign (0 otherwise). The uncorrected pooled lfc
(`DD_lfc_W0`) gives the same columns with suffix `_W0`. `corr_with_s` / `corr_with_g2m` are Pearson r over
non-vehicle wells between the token's well values and the module's. The graph modules' pooled z is correlated with
each xref module over drug-doses, with a permutation null of COV_PERM draws.

**xref crossref.** Each gene pair of the relations table is written once with both tokens' coordinates (columns of the
lower key first, swapped with the pair), the distance between the two genes, which token is 5' on a shared strand,
the pooled CPM ratio, every shared gene set, the STRING score, Compara identity and the HGNC name rules for
pseudogenes and read-through genes. Each drug carries Tahoe's annotation and ChEMBL's records side by side: the target
sets of both sources (human targets for the comparison; every organism listed), their counts in both, only one, and
shared HGNC groups. Each ordered pair of drug-doses carries whether the drugs share a label without bracket suffix, a
ChEMBL parent, a Tahoe moa-fine text or targets, their called-token counts and the pooled cosine.

**Drug-target comparisons (D2).** A class is a (source, action text, target symbol) triple from Tahoe's targets and
moa-fine text or from a ChEMBL record of a single protein, protein family or chimeric protein target; its members are
drugs of the design. For each class, direction (up, down) and token, each drug's value is the largest z (up) or -z
(down) over its drug-doses; drugs are ranked over the screen (ties at the largest rank); for j = 2..N the
hypergeometric tail of finding j members among the top m_j drugs is computed, the smallest is kept, and p = min(1,
(N - 1) x that tail). BH q is computed over every finite p of the table. Every (class, direction, token) row is
written; the class's own target tokens carry the flag `dt_gene_is_class_target`. The table holds counts, p and q; it
holds no sign, grade or reading.

**Suite lists.** `tahoemap/data/control_sets.json` and `tahoemap/data/drug_classes.json` were compiled for this suite
and are not published lists. They are read only with `--with-suite-lists`; every file and flag from them is labelled
`suite list` and has source `suite_list:<list>`. Without the option no such file or flag exists.

**Flags.** Reference and xref flags (`docs/flags/reference.md`, `docs/flags/xref.md`) mark rule results on these
tables (several records for one token, two drugs sharing a label without bracket suffix with a low pooled cosine,
genes within 50 kb, cell-cycle share at most 0.5). They change no value.

**Memory and disk at full size**: the `need()` estimates of the reference and xref stages, in the table of
[quick-start.md](quick-start.md#9-resources).

Full text: [xref.md](xref.md).

<!-- gen:params xref -->
Parameters of stage `xref` (`schema.param`; 22 records):

| name | value | unit | definition |
|---|---|---|---|
| `ANTI_MIN_LINES` | 6 | lines | the phi of two definitions is computed over the lines both compare when there are at least this many |
| `CC_COND_MAX` | 1000000000000.0 |  | largest condition number of X'WX (without ridge) for which slopes are written |
| `CC_GENE_BLOCK` | 512 | tokens | tokens per block of the fit and the correlations (memory only: every column is computed on its own) |
| `CC_HUBER` | 2.5 | robust SD | Huber cut in robust SDs of the OLS residuals (weights min(1, CC_HUBER sc / abs(R))) |
| `CC_LISTS` | ["S_PHASE", "G2M_PHASE"] |  | names of the two lists of gene_set_lists.json whose modules enter the cell-cycle fit |
| `CC_MIN_N` | 3 | drug-doses | drug-doses with a value needed for a fit (the 3 x 3 system) |
| `CC_RIDGE` | 1e-09 |  | added to the diagonal of X'WX before solving |
| `DT_GENE_BLOCK` | 2048 | tokens | tokens per block of the drug-target test |
| `DT_MEMBER_TYPES` | ["SINGLE PROTEIN", "PROTEIN FAMILY", "CHIMERIC PROTEIN"] |  | ChEMBL target types whose genes form drug-target classes |
| `DT_TESTS_PLAN` | 1000 | tests | tests assumed by need_part when reference/ is absent |
| `GENO_BLOCK_UNITS` | 8 | units | units passed to one comparisons.test_groups call (memory only) |
| `N_PSEUDO` | 60 | units | pseudo units (label-free negative control of the genotype units) |
| `ORGAN_PERMS` | 2000 | permutations | Monte Carlo permutations of the organ x side chi-square statistic per line group |
| `PAIR_BLOCK` | 250000 | pairs | gene pairs per computation and write block (memory only) |
| `PAIR_SOURCES` | [["relations", "relations/gene_relations.parquet", "col_a", "col_b"], ["comparisons", "comparisons/level_pairs.parquet", "col_x", "col_y"]] |  | pair tables whose rows give the gene pairs: (name, path, column a, column b) |
| `PSEUDOGENE_NAME_STEM` | ["^(.+?)P[0-9]*$", "^(\\S+) pseudogene\\b"] |  | rule pseudogene_name_stem (default on; e1e107c tahoemap/relations.py:374, 376, 428-439, 446-448): the regular expressions of rule 1 (HGNC symbol <stem>P<digits>) and rule 3 (HGNC name '<symbol> pseudogene ...', case ignored), applied to tokens of HGNC locus type 'pseudogene' |
| `PSEUDO_CSET_SIDE` | 5 | lines | the low-count sets entering the PSEUDO_PHI_CSET rule |
| `PSEUDO_DRAWS` | 200 | draws | candidate draws per pseudo unit |
| `PSEUDO_PHI` | 0.3 | abs(phi) | a draw is accepted when abs(phi) to every testable definition unit is below this |
| `PSEUDO_PHI_CSET` | 0.5 | abs(phi) | and abs(phi) to every comparisons low-count set with both sides >= PSEUDO_CSET_SIDE lines is below this |
| `Q_BH_BYTES` | 20 | bytes | need_part(): bytes per test of a q family's BH copies |
| `TSE_PLAN_GB` | 0.3 | GB | memory of token_set_effects assumed by need_part when core gives no token_set_need |
<!-- /gen:params -->

### 2.11 validate and the genotype part

<!-- gen:stages validate -->
Status of `validate`: converted (package validate-genotype, contract 2.0.0).
<!-- /gen:stages -->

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
values when no record defines the sides. A line without a record of a gene reads "no record"; no genotype value is
assigned to it. The validate stage then compares, for every unit and every list, the unit's per-gene contrast on the
list's tokens with that on the other tokens.

**Flags.** Flags are rule outcomes of the registry (`docs/flags/validate-genotype.md`), computed after the numbers and
shown as ids beside them; no number, row, order or cut uses them.

**Numbers of the run.** `validation/report.md` shows the first rows of each table ("k of N", the file with all N
rows named); `validation/metrics.json` holds the counts with their cuts stated in each entry.

Genotype data are in `xref/genotype/`. Full text: [validation.md](validation.md).

<!-- gen:params validate -->
Parameters of stage `validate` (`schema.param`; 29 records):

| name | value | unit | definition |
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
<!-- /gen:params -->

### 2.12 Surfaces and look-ups: vault, map, explorer, look-ups, dossier

<!-- gen:stages vault -->
Status of `vault`: converted (package vault, contract 2.0.0).
<!-- /gen:stages -->

<!-- gen:stages map -->
Status of `map`: converted (package map, contract 2.0.0).
<!-- /gen:stages -->

<!-- gen:stages explorer -->
Status of `explorer`: converted (package explorer-data, contract 2.0.0).
<!-- /gen:stages -->

<!-- gen:stages lookups -->
Status of the look-ups (`gene`, `drug`, `line`, `pair`, `module`, `similar`, `signature`): converted (package lookups,
contract 2.0.0).
<!-- /gen:stages -->

The surfaces compute almost nothing; they select, order and show the numbers the stages wrote. Every rule below is
applied to every entity the same way, from counts and the design only (A1), with ties broken by the label-free keys.

1. **What each surface shows.** For a gene token: its read total and data digest, pooled and per-line expression,
   its pooled response to every drug-dose (log2 fold change against the plate's drug-well median of the line, z after
   the plate factor, one-sided BH q, the call; each with its uncorrected twin), its per-line counts, the single
   (drug-dose, line) cells with the largest per-line z, its place in the vector space and the nodal map, its partners
   by cosine, its module, and its rows in the comparisons tables. For a drug-dose: the same quantities from the other
   side (every token), the lines by selectivity and relative abundance, the nearest drug-doses by cosine, its wells and
   plates. For a line: baseline specificity of every token, the drug-doses by relative abundance and by selectivity,
   the strongest single cells, the components. For a module: members by projection, the pooled module z over every
   drug-dose, the per-line spread.
2. **Lists.** A list shows the first k rows of its stated order and says "k of N" and which file holds all N rows.
   The order is a value (stated), then the entity key; rows equal on value share a rank. No flag, threshold or q value
   adds, removes or moves a row.
3. **Flags.** Flags are shown as ids with the registry rule and thresholds in effect; they mark, they never select.
4. **Cross-references.** Annotations (HGNC, UniProt, ChEMBL, Tahoe metadata, STRING, gene sets, genotype records,
   published S / G2M lists) are shown after the numbers in blocks marked Cross-reference. Lists compiled for this
   suite (drug classes, control sets, line controls, the proteasome name pattern) appear only with
   `--with-suite-lists`.
5. **Computed on display.** (a) predicted z of a token at a drug-dose = dot product of the stored drug-dose vector and
   gene vector (embed); (b) baseline specificity of token g in line l = log2(baseline_cpm[g, l] + 1) minus the median
   over the other lines of log2(baseline_cpm + 1); (c) signature score of a drug-dose = mean clipped z (at +-10) over
   the measured up tokens minus over the measured down tokens, with p = (1 + number of the 1,000 expression-decile
   matched random sets scoring at least as high) / 1,001, random sets drawn without replacement with a seed from the
   query's keys; (d) per-line agreement of two tokens = Pearson r of their per-line lfc over the drug-doses with both
   values (n >= 5), over every drug-dose and over embed's fit set side by side; (e) the cosine of two tokens not stored
   by relations is computed by the relations function on the stored unit vectors.
6. **Files.** The vault (Obsidian notes, one per token with reads, one per tie group of identical tokens, one per drug,
   line, plate and module), the gene map (one HTML page with data parts above 20 MiB), the explorer (a static site: a
   web volume and data volumes of at most 4,500 MiB each, TSF1 shards addressed by the keys), and the look-ups and
   dossier (console text, nothing written).

The physics tabs of the gene map: [DESIGN-physics.md](DESIGN-physics.md). The surfaces: [surfaces.md](surfaces.md).

<!-- gen:params vault -->
Parameters of stage `vault`: none registered.
<!-- /gen:params -->

<!-- gen:params map -->
Parameters of stage `map`: none registered.
<!-- /gen:params -->

<!-- gen:params explorer -->
Parameters of stage `explorer` (`schema.param`; 9 records):

| name | value | unit | definition |
|---|---|---|---|
| `explorer_bucket` | 16 | tokens | tokens per gene bucket file (g/, xr/g/) |
| `explorer_data_volume_max_mb` | 4500 | MiB | the most one data volume holds (a GitHub repository stays below 5 GB); a source above it is listed in d/files.js |
| `explorer_file_max_mb` | 95 | MiB | a file above this size is split by rows into parts |
| `explorer_file_warn_mb` | 50 | MiB | a file above this size is reported |
| `explorer_max_entries` | 1000 | entries | entries per folder at most |
| `explorer_max_path` | 80 | characters | characters of a path inside its volume at most |
| `explorer_pages_max_mb` | 905 | MiB | the most the web volume holds before the size guard moves parts to data_1 |
| `explorer_self_check_every` | 97 | files | the self-check decodes every n-th data file |
| `explorer_zlib_level` | 6 | level | zlib level of the TSF1 shards |
<!-- /gen:params -->

#### Parameters of the surfaces

<!-- gen:params display -->
Parameters of the surfaces (display parameters) (`schema.param`; 105 records):

| name | value | unit | definition |
|---|---|---|---|
| `canvas_grid_x` | 200 | pixels | canvas grid cell width |
| `canvas_grid_y` | 70 | pixels | canvas grid cell height |
| `canvas_node_h` | 50 | pixels | canvas node height |
| `canvas_node_w` | 180 | pixels | canvas node width |
| `canvas_span` | 3000 | rows | members drawn per module canvas |
| `cell_max` | 40 | characters | terminal without --wide: characters of a text cell shown before the cut |
| `console_cell_max` | 40 | characters | console text without --wide (surfaces.to_console): characters of a text cell shown before the cut |
| `dossier_n_arm_lists` | 15 | rows | rows of the arm_lists list shown by the dossier before its k-of-N line |
| `dossier_n_baseline_hi` | 25 | rows | rows of the baseline_hi list shown by the dossier before its k-of-N line |
| `dossier_n_baseline_lo` | 15 | rows | rows of the baseline_lo list shown by the dossier before its k-of-N line |
| `dossier_n_comparisons` | 20 | rows | rows of the comparisons list shown by the dossier before its k-of-N line |
| `dossier_n_components` | 5 | rows | rows of the components list shown by the dossier before its k-of-N line |
| `dossier_n_deplete` | 15 | rows | rows of the deplete list shown by the dossier before its k-of-N line |
| `dossier_n_drugs` | 12 | rows | rows of the drugs list shown by the dossier before its k-of-N line |
| `dossier_n_lines` | 12 | rows | rows of the lines list shown by the dossier before its k-of-N line |
| `dossier_n_members` | 15 | rows | rows of the members list shown by the dossier before its k-of-N line |
| `dossier_n_modules` | 8 | rows | rows of the modules list shown by the dossier before its k-of-N line |
| `dossier_n_near_dd` | 10 | rows | rows of the near_dd list shown by the dossier before its k-of-N line |
| `dossier_n_organs` | 12 | rows | rows of the organs list shown by the dossier before its k-of-N line |
| `dossier_n_partners` | 25 | rows | rows of the partners list shown by the dossier before its k-of-N line |
| `dossier_n_records` | 12 | rows | rows of the records list shown by the dossier before its k-of-N line |
| `dossier_n_responses` | 25 | rows | rows of the responses list shown by the dossier before its k-of-N line |
| `dossier_n_sensitivity` | 12 | rows | rows of the sensitivity list shown by the dossier before its k-of-N line |
| `dossier_n_single` | 10 | rows | rows of the single list shown by the dossier before its k-of-N line |
| `dossier_n_top_genes` | 25 | rows | rows of the top_genes list shown by the dossier before its k-of-N line |
| `dossier_n_units` | 12 | rows | rows of the units list shown by the dossier before its k-of-N line |
| `dossier_n_xref` | 12 | rows | rows of the xref list shown by the dossier before its k-of-N line |
| `map_fn_chars` | 110 | characters | characters of a function text |
| `map_inline_max_mb` | 20 | MiB | largest data object kept inline in the page |
| `map_label_cap` | 450 | labels | labels per physics view |
| `map_mod_labels` | 40 | modules | modules whose number is drawn on the maps (1 to this) |
| `map_n_drugs` | 8 | rows | drug-dose rows per token and sign of z |
| `map_n_line_card` | 10 | rows | drug-doses of a line card |
| `map_n_lines` | 5 | rows | line rows per token |
| `map_n_members` | 15 | rows | members per module arm |
| `map_n_mod_drugs` | 10 | rows | drug-doses per module and direction |
| `map_n_partners` | 15 | rows | partner rows per token |
| `map_n_search` | 14 | rows | search matches listed before k of N |
| `map_nbr_max` | 300 | tokens | default largest neighbourhood |
| `map_palette` | ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948", "#104281", "#9a6324", "#00695c", "#7d8f00", "#a3307a", "#18a7c9", "#8b1a1a", "#9c7ce8", "#7cb518", "#37474f", "#5e2b97", "#bf8040"] | colours | module colours by module number mod 20 |
| `map_part_max_mb` | 45 | MiB | largest part file |
| `map_phys_alpha_decay` | 0.020502271193923338 |  | physics alphaDecay = 1 - 0.002 ** (1 / 300) |
| `map_phys_alpha_min` | 0.002 |  | physics alphaMin |
| `map_phys_centre` | 0.03 |  | physics centre pull |
| `map_phys_dmin2` | 4 |  | physics dmin2 (smallest squared distance) |
| `map_phys_maxd` | 52 | levels | physics MAXD (quadtree depth) |
| `map_phys_push_len` | 6 |  | physics pushLen (rest lengths of a push spring) |
| `map_phys_rep` | 30 |  | physics rep (repulsion) |
| `map_phys_s0` | 30 | pixels | physics s0 (rest length unit) |
| `map_phys_spr` | 1 |  | physics spr (spring strength) |
| `map_phys_theta2` | 0.64 |  | physics theta2 (Barnes-Hut) |
| `map_phys_v_decay` | 0.4 |  | physics vDecay (velocity decay) |
| `map_seed_jiggle` | 7 |  | seed of the physics jiggle LCG |
| `map_seed_placement` | 1234 |  | seed of the placement (plus the number of tokens) |
| `map_seed_tour` | 20261109 |  | seed of the tour planes |
| `map_tour_ends_dd` | 2 | rows | drug-doses at each end of a tour axis |
| `map_tour_ends_genes` | 3 | rows | tokens at each end of a tour axis |
| `module0_shown` | 60 | rows | module 0: members shown before the k-of-N line unless --top is given |
| `n_similar` | 10 | rows | similar: rows of the P6 list before its k-of-N line unless --top is given |
| `sig_lines_top` | 5 | rows | signature --lines: drug-doses shown per line and sign unless --top is given |
| `sig_p` | 0.01 | p | signature: the rows with p at or below this value are counted under each list |
| `sig_show` | 25 | rows | signature: rows of each list before its k-of-N line unless --top is given |
| `specific_min_cpm` | 10.0 | CPM | line: tokens with pooled_cpm below this value are counted under the L2 list (a count, not a cut) |
| `summary_n_arm_lists` | 6 | rows | rows of the arm_lists list shown by the summary before its k-of-N line |
| `summary_n_baseline_hi` | 10 | rows | rows of the baseline_hi list shown by the summary before its k-of-N line |
| `summary_n_baseline_lo` | 5 | rows | rows of the baseline_lo list shown by the summary before its k-of-N line |
| `summary_n_comparisons` | 5 | rows | rows of the comparisons list shown by the summary before its k-of-N line |
| `summary_n_components` | 3 | rows | rows of the components list shown by the summary before its k-of-N line |
| `summary_n_deplete` | 6 | rows | rows of the deplete list shown by the summary before its k-of-N line |
| `summary_n_drugs` | 5 | rows | rows of the drugs list shown by the summary before its k-of-N line |
| `summary_n_lines` | 3 | rows | rows of the lines list shown by the summary before its k-of-N line |
| `summary_n_members` | 6 | rows | rows of the members list shown by the summary before its k-of-N line |
| `summary_n_modules` | 4 | rows | rows of the modules list shown by the summary before its k-of-N line |
| `summary_n_near_dd` | 5 | rows | rows of the near_dd list shown by the summary before its k-of-N line |
| `summary_n_organs` | 4 | rows | rows of the organs list shown by the summary before its k-of-N line |
| `summary_n_partners` | 8 | rows | rows of the partners list shown by the summary before its k-of-N line |
| `summary_n_records` | 6 | rows | rows of the records list shown by the summary before its k-of-N line |
| `summary_n_responses` | 8 | rows | rows of the responses list shown by the summary before its k-of-N line |
| `summary_n_sensitivity` | 4 | rows | rows of the sensitivity list shown by the summary before its k-of-N line |
| `summary_n_single` | 4 | rows | rows of the single list shown by the summary before its k-of-N line |
| `summary_n_top_genes` | 10 | rows | rows of the top_genes list shown by the summary before its k-of-N line |
| `summary_n_units` | 4 | rows | rows of the units list shown by the summary before its k-of-N line |
| `summary_n_xref` | 6 | rows | rows of the xref list shown by the summary before its k-of-N line |
| `top_default` | 15 | rows | rows of every look-up list before its k-of-N line unless --top is given |
| `unknown_shown` | 20 | rows | a name that gives no line: lines listed before the k-of-N line unless --top is given |
| `vault_genes_per_folder` | 1000 | rows | gene notes per folder Genes/G<NN> (NN = col // this) |
| `vault_home_modules` | 12 | rows | modules listed on Home |
| `vault_max_text` | 500 | rows | characters of a registry text before '... (k of N characters)' |
| `vault_n_comparisons` | 15 | rows | comparisons rows per list |
| `vault_n_components` | 5 | rows | components per direction of a line note |
| `vault_n_drugs` | 15 | rows | drug-doses per z list of a gene note |
| `vault_n_genes_dose` | 12 | rows | gene tokens per z list of a dose |
| `vault_n_glance` | 3 | rows | rows of each At a glance list |
| `vault_n_line_list` | 12 | rows | rows of the line and drug-dose lists |
| `vault_n_members` | 15 | rows | members per arm of a module list |
| `vault_n_mod_drugs` | 10 | rows | drug-doses per direction of a module pooled z list |
| `vault_n_near_drugs` | 8 | rows | drug-doses by cos_pooled per dose of a drug note |
| `vault_n_organs` | 12 | rows | organ rows per drug-dose and line |
| `vault_n_own_level` | 15 | rows | tokens per baseline specificity list of a line note |
| `vault_n_partners` | 12 | rows | partners per sign of cos in a gene note |
| `vault_n_pred` | 5 | rows | drug-doses of the predicted-z table per direction |
| `vault_n_similar` | 10 | rows | similar drug-doses listed |
| `vault_n_single` | 3 | rows | single cells in At a glance |
| `vault_n_units` | 12 | rows | genotype records and units per line note |
| `vault_names_per_index` | 5000 | rows | rows per gene index file |
<!-- /gen:params -->
## 3. Analysis inventory

One row per analysis; numbers and definitions only. The output units of a converted stage are FileSpec paths
([files.md](files.md)).

| Stage | Analysis | Inputs | Output units | Full text |
|---|---|---|---|---|
| build | per (well, line) token counts summed over cells; well position by the barcode majority rule or `--layout` | source cells, design | `atlas/` profile counts, `atlas/sample_map.csv` | 2.1 |
| effects | log CPM with pseudo counts; plate baseline (median over non-vehicle wells); composition shift; well effect W1; position correction W2; z with median / 1.4826 MAD; plate-dose factors; drug-dose lfc, z, one-sided p, BH q, calls; relative abundance; per-line slope; twins (W1, `_raw`, unscaled, `_uncorrected`) | build outputs, vehicle rule (D4) | `atlas/effects/*` | 2.2 |
| effects | replicate agreement (`replicate_r`, `replicate_n_genes`, `replicate_n_pairs`); well context (`umi_per_cell`, `genes_per_cell`, `cells_log2_vs_plate`, `umi_per_cell_log2_vs_plate`, `genes_per_cell_log2_vs_plate`, plate-row medians `row_*_log2` with `n_row_peers`, `cells_log2_minus_row`) and the drug-dose context means and maxima; `DD_poseff`; the well position check (`slot_purity`, `slot_top_tied`, `well_position_check.csv`); uncorrected abundance z (`zA_uncorrected`, `DD_Az_uncorrected`) | build outputs, effects values | `atlas/effects/drugdoses.parquet`, `atlas/effects/wells.parquet`, `atlas/effects/DD_poseff.npy`, `atlas/well_position_check.csv` | 2.2 (Replicate agreement, Well context, Position check, Uncorrected abundance z) |
| effects | label-free keys and tie groups of every entity: tokens by reads_total descending, then a 128-bit data digest; identical data form a tie group | counts | `atlas/effects/keys/*` | 2.2 Keys; [DESIGN.md](DESIGN.md#5-keys-and-ties) |
| tensor | per (token, well, line) R and R_W0; per (token, dd, line) means and z; expression-level flags | effects | `tensor/*` | 2.3 |
| tables | per-entity tables; calls and counts; per-line cut calibration; vehicle-referenced lfc; "k of N" lists; line selectivity and abundance; neighbouring wells; dose and plate tables; signatures | effects, tensor | `tables/*` | 2.4 |
| embed | fit set; standardising; broad components; block Krylov SVD; half spaces; drug-dose similarity | tensor, effects, tables cut | `embed/*` | 2.5 items 1-7 |
| relations | gene relations by cosine with FDR curves and the half rule; lines shared by a pair | embed | `relations/*` | 2.6 items 8-9 |
| graph | gene graph and modules; maps; module values | relations, embed | `graph/*` | 2.7 items 10-12 |
| comparisons | low-count line sets; per-line responses; global-sensitivity correction; the set test; BH families and q; random sets and control targets; level pairs; level and cells | tensor, effects, tables, relations | `comparisons/*` | 2.8 |
| reference | one row per token and per drug from the sources; matching rules | downloads or cache | `reference/*` | 2.9 |
| xref | effects part (published S / G2M lists, cell-cycle share); crossref part (pair coordinates, STRING, gene sets); drug-target comparisons (D2); suite lists only with `--with-suite-lists` | numeric outputs, reference | `xref/*` | 2.10 |
| validate | list means per drug-dose; pairs of lists; modules against lists; lines; drug annotations | xref, graph, comparisons | `validation/*` | 2.11 |
| xref genotype | metadata records joined to lines; genotype comparisons (D2) | comparisons, metadata | `xref/genotype/*` | 2.11 |
| vault | Obsidian notes from the numbers and the schema: one per token with reads, one per tie group of identical tokens, one per drug, line, plate and module | every stage | `vault/*` | 2.12 item 6 |
| map | one HTML page: nodal map, signed map, tour, physics tabs; the stored coordinates and values | graph, embed, relations, tables | `map/*` | 2.12 item 6; [DESIGN-physics.md](DESIGN-physics.md) |
| explorer | a static site: a web volume and data volumes of TSF1 shards addressed by the keys | every stage | `explorer/*` | 2.12 item 6 |
| surfaces | selection and order of stored numbers; computed on display: predicted z, baseline specificity, signature score with a 1,000-set null, per-line agreement, cosine of two tokens | every stage | vault, map, explorer, look-ups, dossier | 2.12; [surfaces.md](surfaces.md) |
| look-ups | `gene`, `drug`, `line`, `pair`, `module`, `similar`, `signature` and the dossier: console text of stored and display-computed numbers; nothing written | every stage | none (console text) | 2.12 items 1, 5 |
| flags | rule outcomes from finished numbers or cross-references; never select | every stage | flag columns and files | [flags.md](flags.md) |

## 4. What is and what is not controlled

| Quantity | Controlled by | Not controlled |
|---|---|---|
| library size | log CPM per profile | composition beyond the composition-token shift |
| plate | plate baseline, plate offset, plate-dose factor (twins without) | plate x line interaction beyond the per-line baseline |
| well position | position correction (twin W1) | positions with fewer than MIN_SLOT_WELLS donors (flag) |
| cell number of a line in a well | relative abundance (separate value) | expression values that co-vary with the well's cell number (no term for it in the model) |
| line baseline | per-line baseline and per-line z | variance of a line beyond its per-line scale |
| multiple tests | BH q per declared family, log10 form | dependence between tests (BH assumption) |
| labels | none needed: A1 relabel tests | - |

Each row's quantities are named by their Param and FileSpec names ([files.md](files.md) and the parameter tables
above).

## 5. Source tables not read

The build reads the expression files and the sample, gene and cell-line metadata (the source columns of each stage
are listed in [README.md](../README.md#3-stages)). Tahoe-100M also publishes pseudobulk differential-expression tables
and per-cell metadata; no stage reads them, and `atlas/build_info.json["source_tables_not_read"]` lists them for each
run. `--with-tahoe-de` copies the DE table verbatim into `xref/effects/tahoe_pseudobulk_de/`, as a cross-reference
that no number reads. The drug metadata column 'gpt-notes-approval' is never read or copied
(`reference/sources.json` records this).

## 6. Provenance

The method of commit e1e107c is the starting point of contract 2.0.0; the build and effects stages are checked against
it by `python3 tests/test_core_rules.py --only old_method_equivalence` (the e1e107c build and effects, extracted from
that commit, against this code on the seed-0 synthetic data). Each package lands as one commit that adds its schema part
`tahoemap/schema_parts/<package>.py`; `git log --diff-filter=A -- tahoemap/schema_parts/<package>.py` gives that commit
id, and `plan/deliveries/<package>.md` gives its tests and their counts. Sizes measured at the real width are in
[real-size.md](real-size.md). Each run stamps every stage with its version, the contract and the options in force
(`stages/<stage>.json`); a stage reruns when its version changes. The versions at this commit:

<!-- gen:versions -->
| stage | module | version | contract |
|---|---|---|---|
| build | `tahoemap/stream.py` | 4 | 2.0.0 |
| effects | `tahoemap/atlas_core.py` | 4 | 2.0.0 |
| tensor | `tahoemap/tensor.py` | 3 | 2.0.0 |
| tables | `tahoemap/tables.py` | 8 | 2.0.0 |
| embed | `tahoemap/embed.py` | 7 | 2.0.0 |
| relations | `tahoemap/relations.py` | 6 | 2.0.0 |
| graph | `tahoemap/graph.py` | 8 | 2.0.0 |
| comparisons | `tahoemap/comparisons.py` | 1 | 2.0.0 |
| reference | `tahoemap/reference.py` | 4 | 2.0.0 |
| xref | `tahoemap/xref.py` | 1 | 2.0.0 |
| validate | `tahoemap/validate.py` | 10 | 2.0.0 |
| vault | `tahoemap/vault.py` | 10 | 2.0.0 |
| map | `tahoemap/html_map.py` | 12 | 2.0.0 |
| explorer | `tahoemap/explorer.py` | 5 | 2.0.0 |
<!-- /gen:versions -->
