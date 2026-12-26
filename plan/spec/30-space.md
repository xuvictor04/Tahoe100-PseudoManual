# 30 - Package `space` (round 4): stages embed, relations, graph

Binding inputs: `plan/brief.md` (A1-A6, D1-D5, section 4 lessons), `plan/spec/01-contract.md` (version 2.0.0; nothing
here contradicts it; the changes this package needs are listed in section 11 and returned as contract_changes),
`plan/spec/audit/space.md` (inventories EI-01..EI-28, RI-01..RI-15, GI-01..GI-16; items SPACE-01..119), the routed
items of the core, validate-reference, vault, map, lookups-explorer, review-data-docs and tests audits, and the specs
of the packages this one reads (`10-core.md`, `20-tables.md`). Code converted: `tahoemap/embed.py` (VERSION 5, 854
lines), `tahoemap/relations.py` (VERSION 5, 777 lines), `tahoemap/graph.py` (VERSION 7, 734 lines) at e1e107c.

Notation used throughout: `G`, `D`, `L`, `DR` as in `common.Dims`; `C = D * L` contexts; `k` = embedding dimensions
in force; `j = dd * L + line` the context index; "token" = gene token (`col`, gene_key order); "rep" = the first member
(smallest `col`) of a token's `gene_key_tie_group` (`keys.tie_rep(out, "gene")`; itself when untied). Real size
(`common.REAL_DIMS`): G = 62,713, D = 1,132, L = 50, C = 56,600, DR = 380, K = 64. Every byte figure below is
computed from these by the formula next to it.

---------------------------------------------------------------------------------------------------------------------

## 0. Scope

### 0.1 Owned files (contract 7.3)
- Converted: `tahoemap/embed.py`, `tahoemap/relations.py`, `tahoemap/graph.py`.
- Rewritten: `tests/test_relations_rules.py`, `docs/vector-space-and-nodal-map.md`.
- New: `tahoemap/schema_parts/space.py`, `tahoemap/data/flags/space.json`, `docs/flags/space.md`,
  `tests/retire/space.txt`, `tests/synth_plants/space.py`, `tahoemap/space_legacy.py` (CS1, contract 7.3),
  `tahoemap/surface_parts/space.py` (dossier section readers G7-G10, P3, P6, L7; FEASIBILITY-3),
  `plan/requests/space--final.md` (standing final request), `plan/notes/space.md`, `plan/deliveries/space.md`.

### 0.2 Stage modules and versions (contract 2.4)
| stage | module | e1e107c VERSION | new VERSION | CONTRACT |
|---|---|---|---|---|
| embed | `tahoemap/embed.py` | 5 | 7 | "2.0.0" |
| relations | `tahoemap/relations.py` | 5 | 6 | "2.0.0" |
| graph | `tahoemap/graph.py` | 7 | 8 | "2.0.0" |
Each module defines `CONTRACT`, `VERSION`, `run_stage(out, opts) -> dict` and `need(dims, opts) -> common.Need`;
`cli` stamps (no module calls `stamp_stage`). The legacy `run(out, **kw)` functions are deleted; cli's e1e107c kwargs
mapping for embed (cli.py:552) is replaced by the part options of 6.2 (a part option with a legacy dest replaces it,
contract 2.7).

### 0.3 What every number depends on (A1) and what leaves the stages (A2)
- Inputs are only the effects arrays, the tensor arrays, the key tables and the tables stage's calibrated per-line cut
  (2.2, 3.2, 4.2). No stage of this package reads `reference/`, `xref/`, `tahoemap/data/*.json`, a symbol pattern, a
  drug or dose label, an annotation or a flag when it computes a number (the relations lineage numbers are flag
  consequences, computed in the flag pass and declared with flag roles, 3.4.6). Labels are copied into label-role
  columns for convenience only (legacy units, 6.4).
- Every order is a key order (`col`, `dd`, `line`, `drug_rank`, module numbers built from `col`); every tie is broken
  by a key or marked; every seed is `keys.label_free_seed` with a literal purpose and sizes (1.4).
- Leave the stages (to xref, round 5; the xref spec owns them): the noise-class RNA name rule (SPACE-10), salt-form
  grouping and the salt-form comparison (SPACE-29, -38, -39), Tahoe / ChEMBL annotations and drug classes (SPACE-27,
  -43), the "resembles another class" note (deleted here, SPACE-35; an xref flag off by default), genomic distance,
  locus and read-through columns (SPACE-60..62), gene sets and STRING (SPACE-63..65), read-sharing pairs (SPACE-74..76),
  the S-phase and G2M module covariates (SPACE-104), the translation-inhibitor token (SPACE-116).
- Deleted: `novel_candidate` and its constants (SPACE-66), the unexpected-similarity note (SPACE-35..37), every
  verdict text column (fit_status, alert texts, covariate tags), `capped` with a flag argument (SPACE-45, -98).

---------------------------------------------------------------------------------------------------------------------

## 1. Conventions shared by the three stages

### 1.1 Keys, axes and orders
- Token axis `gene` (G, `col` order); drug-dose axis `dd` (D); line axis `line` (L); drug axis `drug` (DR); the
  contexts of a drug-dose x line are the axis `context` (size `D*L`, index `j = dd * L + line`, entity `context` of
  the space part, 6.1). Every array with a context axis has all `D*L` rows.
- New axes (space part): `dim` (entity "", size "K": the k of the space; contract change CS4), `dim_half` and
  `dim_broad` (entity "", size "": not fixed; core's contract change 11.6), `context` (entity `context`, size "D*L"),
  `gene_b` (entity `gene`, size "G": the second token of an ordered token pair; tables C4 naming), `module` (entity
  `module`, size "": number of modules), `covariate` (entity "", size "4").
- Module numbers: communities are numbered 1..nc by (number of tokens desc, smallest member `col` asc); a module is a
  community with at least MIN_MODULE tokens, so modules are communities 1..nm and keep that number (4.4.4). No two
  communities share a smallest member, so the numbering has no ties.
- Rule for every ranked list (contract 3.3.4): order by value, then by the entity key ascending; NaN last; ties that
  remain (only inside a key tie group) are marked in a tie column or covered by the axis tie groups.

### 1.2 Gene blocks: the arithmetic unit is fixed, the read size follows `--memory-gb`
- `GENE_BLOCK = 128` (module constant of `embed.py`, reused by relations and graph; an implementation constant, not a
  Param: it changes no value). Every product over tokens (`X Omega`, `X^T Q`, projections, cosine blocks, Gram
  accumulations) is computed per block of GENE_BLOCK consecutive `col` (the last block shorter), and every sum over
  blocks is accumulated in float64 in block order.
- The read size is a whole number of blocks: `n_blocks = common.chunk_size(memory_gb, BYTES_PER_BLOCK_x, n_blocks_total,
  fixed_gb=FIXED_x)` per phase (2.6, 3.6, 4.6); `TAHOEMAP_TEST_CHUNKS=min` reads one block at a time, `=7` seven.
- Consequence: every result is bit-identical for every `--memory-gb` and test chunk setting on one machine (variants
  `chunks:min`, `chunks:7`). This matters for the Krylov SVD (2.4.5): its trailing components with close singular
  values would move by more than the 1e-6 tolerance under a change of summation order (SPACE-N01).

### 1.3 Identical-data tokens, drug-doses and lines (lesson: one position per tie group)
- Values per token are computed for reps and copied to the other members of the gene_key tie group: gene vectors and
  unit vectors (2.4.7), cosines (3.4.1: computed between reps, a member's cosine is its rep's), graph nodes and map
  coordinates (4.4). Values per drug-dose and per line are computed for the first member of a `dd_key_tie_group` /
  `line_key_tie_group` and copied likewise. Members of a tie group therefore carry bit-identical values, and
  compare_outputs pairs them by data order (contract 5.6.2).
- The fit (2.4) uses every row of X, members included: their rows are bit-identical in every variant because tie
  members have identical data and adjacent `col`.

### 1.4 Seeds (A6; `keys.label_free_seed`, literal purpose, int parts only)
| purpose | parts | used for |
|---|---|---|
| `"embed.svd"` | n_rows, n_cols, k, space_id | Omega of each Krylov SVD (2.4.5); space_id 0 full, 1 half 0, 2 half 1, 3 with_broad, 10..12 the broad SVDs of full / half 0 / half 1, 20.. the refit (2.4.12) |
| `"relations.lineage_null"` | n_pop, LINEAGE_NULL_MAX | the sample of null tokens (3.4.6) |
| `"graph.louvain"` | depth | Louvain at refinement depth 0..SPLIT_DEPTH (`% 2**31`) |
| `"graph.tsne"` | map_id | t-SNE (`% 2**31`; map 0 nodal, 1 signed) |
| `"graph.covariates"` | n_dd_used, COV_PERM, covariate_index | the permutation null (4.4.10) |
Halves come from `atlas/effects/keys/dds.parquet` column `half` (`keys.compound_halves`), never from a name.

### 1.5 Inputs, memory maps, warnings
- Each module names its inputs once in a dict `INPUTS` (key -> OUT-relative path); a missing required input stops the
  stage with a message naming the file and the stage that writes it. No input has a fallback computation (SPACE-107).
- Arrays are opened with `np.load(mmap_mode="r")` per read, the slice is copied, and the map is closed with
  `common.close_memmap` before the next read and before any write, rename or delete (SPACE-22).
- No global `np.errstate` or `warnings.simplefilter` (SPACE-21, -80, -84). Expressions whose defined result is NaN
  (division by a zero count or norm, mean of no value) are wrapped in `np.errstate(invalid="ignore",
  divide="ignore")` locally; `info.json["nonfinite"]` counts NaN, +inf and -inf per written float unit.
- Library versions (SPACE-117): every stage writes `info.json["library"]` = {"numpy", "scipy", "sklearn",
  "networkx", "pyarrow", "pandas"} versions and, for graph, `tsne_argument` ("max_iter" or "n_iter") and
  `tsne_method` (role run_fact). test_invariance compares runs of one environment.

### 1.6 Twin rule in the space (D1)
- Projection twins: the fitted map (row means and scales, singular vectors) applied to the uncorrected input
  (`DDL_z_unscaled`, `DD_z_unscaled`, `DD_call_unscaled`, `DD_log10_q*_unscaled`) gives `*_unscaled` arrays of the
  same shape (2.4.8, 2.4.10, 4.4.8).
- Removal twin: the broad-component removal has the twin space `*_with_broad` (the same fit without removal), and the
  removed components are saved (2.4.4).
- Refit twin (option `--space-uncorrected`, off by default): the whole fit repeated on the uncorrected input with the
  same fit set, files `*_refit_unscaled` (2.4.12).
- Statistics built from many values (cosines, ranks, correlations) are computed from the corrected values and, where
  listed, from the twins.

### 1.7 Windows hazards designed in
- Memory maps: as 1.5; outputs written with `common.open_array` (temporary `<rel>.tmp`, flush, `close_memmap`,
  `replace_file`) and `common.PartWriter` (pyarrow writer closed in `finally` before the replace); no stage replaces or
  deletes a file it holds a map of. `flags.write` is the only flag writer.
- Previous outputs of the stage are removed at start with `common.remove_file` (retries; `common.FileInUse` names the
  file), so preflight's "minus current outputs" holds (core contract change 11.8).
- Text files (README.md, info.json, fdr_curve.csv, modules.gmt, legacy broad_components.csv) are written through the
  atomic writers with `newline="\n"`, UTF-8 (SPACE-48); console lines go through `common.printable`.
- File names hold no label: GMT set names use module numbers; flag file names are registry ids; the longest output path
  is `relations/flags/pair_lines_restricted_jaccard_ge_record.parquet` (62 characters).
- Paths are joined with `os.path.join` from `INPUTS`; no path is parsed from a file.
- `peak_rss_mb` from `common.peak_rss_mb` (psutil on Windows; null when unavailable; run_fact).
- Child processes: none (sklearn t-SNE with `metric="precomputed"` runs in-process; no joblib pool is started).

---------------------------------------------------------------------------------------------------------------------

## 2. Stage embed (`tahoemap/embed.py`, VERSION 7)

### 2.1 Interface and options
```python
CONTRACT = "2.0.0"
VERSION = 7
GENE_BLOCK = 128
def run_stage(out: str, opts: argparse.Namespace) -> dict
def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need
def krylov_svd(op: "BlockOperator", k: int, seed: int, n_iter: int = SVD_ITER,
               oversample: int = SVD_OVERSAMPLE) -> tuple[np.ndarray, np.ndarray, np.ndarray]   # U, S, V (float64)
def flag_genes(out: str, values: dict) -> dict      # FLAG_FUNCTION (5)
```
Options (schema part `OPTIONS`, 6.2; result = embed, so relations and graph rerun after a change):
| option | dest | default | meaning |
|---|---|---|---|
| `--dims K` | dims | 64 | embedding dimensions k requested (k in force = min(dims, n_fit_genes - 1, n_fit_contexts - 1)) |
| `--min-active N` | min_active | 10 | fit-set rule for drug-doses (2.4.2) |
| `--min-responsive N` | min_responsive | 5 | fit-set rule for tokens (2.4.2) |
| `--space-uncorrected` | space_uncorrected | off | also write the refit twin (2.4.12) |

### 2.2 Inputs (`embed.INPUTS`)
| key | path | shape / columns | use |
|---|---|---|---|
| keys | `atlas/effects/keys/{genes,dds,lines,drugs}.parquet` | contract 3.3.7 | order, tie groups, halves, labels for label-role units |
| core drug-doses | `atlas/effects/drugdoses.parquet` | `n_sig_genes`, `n_sig_genes_unscaled` | fit rule, legacy units |
| z, z_u | `atlas/effects/DD_z.npy`, `DD_z_unscaled.npy` | D x G float32 | drug-dose projections, signatures |
| lq | `atlas/effects/DD_log10_qup.npy`, `DD_log10_qdn.npy` and `_unscaled` | D x G float32 | keep rule of the signatures |
| call, call_u | `atlas/effects/DD_call.npy`, `DD_call_unscaled.npy` | D x G int8 | n_sig per token, shared counts |
| line_cpm | `atlas/effects/line_cpm.npy` | L x G float32 | line baseline vectors |
| DDL, DDL_u | `tensor/DDL_z.npy`, `tensor/DDL_z_unscaled.npy` | G x D x L, `--tensor-dtype` | X, context projections |
| line_z | `tables/info.json` key `line_z_threshold` | float | per-line cut t of tables (2.18 of the tables spec) |
| best_dd | `tables/drugs.parquet` | `drug_rank`, `best_dd`, `best_dd_n_tied` | drug vectors |
| cell names | `tables/lines.parquet` | `line`, `cell_name` (label) | legacy label units only |
| dd flags | every registry flag of stage effects or tables with level `["dd"]` or `["dd", "gene"]` (`flags.ids`), read with `flags.read_mask` / `flags.read_set` | registry storage | flag functions and flag-role units only |
Not read any more: `tables/drug_effects.parquet` (SPACE-12), `tables.dd_flags_of_record` (SPACE-06),
`atlas/effects/DD_posunc.npy` (SPACE-23), `DD_qup` / `DD_qdn` / `DD_lfc` (the call is core's `DD_call`), every
`reference/` file and `mechanisms` (SPACE-27, -43), `atlas_core.NOISE_RNA_RE` (SPACE-10), `tlib.salt_base` (SPACE-14).
`info.json["inputs_read"]` lists every array read with its path, shape and dtype (SPACE-23).

### 2.3 Parameters (module constants registered as `Param`, written to `info.json["parameters"]`)
| name | value | unit | definition |
|---|---|---|---|
| `Z_CLIP` | 8.0 | z | per-line z clipped to +-Z_CLIP in X and every projection input (SPACE-15) |
| `HIT_Z` | 3.0 | z | a (token, drug-dose, line) value counts as a hit when abs(per-line z) >= HIT_Z |
| `LINE_ACTIVE_Z` | 5.0 | z | line_hits count: tokens with abs(per-line z) >= LINE_ACTIVE_Z; also the floor of line_z |
| `LINE_ACTIVE_MIN_LINES` | 2 | lines | drug-dose fit rule: lines with line_hits >= min_active |
| `LINE_RESP_MIN_LINES` | 2 | lines | token line evidence: lines with abs(per-line z) >= line_z at one drug-dose |
| `FIT_MIN_DD` | 5 | drug-doses | fewer fit drug-doses by the rule: every drug-dose is fitted (fit_set_rule "all_dd") |
| `FIT_MIN_ROWS` | 10 | tokens, contexts | fewer fit tokens or fit contexts: the stage stops with the counts |
| `CTX_MIN_FINITE` | 10 | tokens | context rule: finite tokens >= max(CTX_MIN_FINITE, CTX_MIN_FINITE_FRAC x G) |
| `CTX_MIN_FINITE_FRAC` | 0.2 | share | as above |
| `BROAD_EXAMINED` | 10 | components | components of the first SVD examined for removal |
| `BROAD_MAXPC` | 3 | components | only the first BROAD_MAXPC may be removed |
| `BROAD_R` | 0.3 | cosine | a token follows a component when abs(cosine of its row with the component) >= BROAD_R |
| `BROAD_FRAC`, `BROAD_MIN` | 0.05, 200 | share, tokens | removal needs max(BROAD_MIN, BROAD_FRAC x n_fit_genes) following tokens |
| `SVD_ITER` | 24 | iterations | subspace iterations of the Krylov SVD (6 until amend-r4, request space--9) |
| `SVD_OVERSAMPLE` | 20 | columns | oversampling of the Krylov SVD |
| `SIM_KEEP_Z` | 3.0 | z | keep rule of the pooled signature: abs(DD_z) >= SIM_KEEP_Z or log10 q below log10(Q_CUT) |
| `SIM_CLIP` | 10.0 | z | signatures clipped to +-SIM_CLIP |
| `COMPONENT_TOP_GENES`, `COMPONENT_TOP_DD`, `COMPONENT_TOP_LINES`, `BROAD_TOP_DD` | 15, 10, 8, 5 | rows | lengths of the legacy label lists only (6.4) |
`Q_CUT` is core's (`atlas_core.Q_CUT`, read as that attribute; no module-level copy, contract 5.9). Deleted constants:
`UNTRUSTED`, `ALERT`, `SIM_TOP`, `SIM_K`, `SIM_MIN_COS`, `SIM_MIN_SHARE`, `SIM_MIN_SHARED`, `SIM_NO_CLASS`, `SALT_*`,
`COLUMN_DOCS` (deprecated alias served by `space_legacy`, 6.3).

### 2.4 Algorithm

#### 2.4.1 Pass A: hits and finite counts (one read of DDL_z, every token)
Per block of tokens, `Zb = abs(DDL_z[g0:g1])` as float32 (NaN kept), shape (b, D, L):
- `hit[g, d]` = lines with `Zb >= HIT_Z` (uint8, held G x D);
- `strong2[g]` = some d with (lines with `Zb >= line_z`) >= LINE_RESP_MIN_LINES (bool; `line_resp`); also
  `n_dd_line_resp[g]` = number of such d (int32);
- `line_hits[d, l] += ` tokens with `Zb >= LINE_ACTIVE_Z` (int64, D x L);
- `n_finite[j] += ` tokens with a finite value at context j (int64, C);
- `n_finite_tok[g]` = contexts with a finite value (int32).
`line_z = max(LINE_ACTIVE_Z, tables/info.json["line_z_threshold"])` (SPACE-07; the tables cut is calibrated over every
token without flags, tables spec 2.18). `n_sig[g]` = drug-doses with `DD_call[d, g] != 0` and `n_sig_u[g]` with
`DD_call_unscaled`, counted by column blocks of the D x G int8 arrays.

#### 2.4.2 Fit set (numbers only; CORE-127, SPACE-04, -05, -08, -16)
- Drug-doses: `rule_pooled[d] = n_sig_genes[d] >= min_active` (core `drugdoses.parquet`); `n_lines_active[d]` = lines
  with `line_hits[d, l] >= min_active`; `rule_lines[d] = n_lines_active[d] >= LINE_ACTIVE_MIN_LINES`;
  `fit_dd = rule_pooled | rule_lines`. When `fit_dd.sum() < FIT_MIN_DD`: `fit_dd[:] = True` and `fit_set_rule =
  "all_dd"`, else `"rule"`. The vehicle drug-doses follow the same rule as every other.
- Tokens: `n_resp[g] = sum over d with fit_dd of hit[g, d]`; `in_fit[g] = n_resp[g] >= min_responsive and (n_sig[g] >
  0 or line_resp[g])`. Zero-read tokens never pass (no finite hit).
- Contexts: `in_fit_ctx[j] = fit_dd[dd(j)] and n_finite[j] >= max(CTX_MIN_FINITE, ceil(CTX_MIN_FINITE_FRAC x G))`.
- Halves: `half[d]` (0/1, keys); the fit contexts of half h are those with `half[dd(j)] == h`.
- Fewer than FIT_MIN_ROWS fit tokens or fit contexts: `SystemExit` naming both counts.
- No flag, label or name pattern enters. `hit` is freed after this step.

#### 2.4.3 Standardised rows (SPACE-15, -17; pass B, one read of DDL_z, every token)
For space s in {full, half 0, half 1} with fit contexts `J_s` (sorted by j): per token g (every token, fit or not),
`x = clip(nan_to_num(DDL_z[g, J_s], nan=0), -Z_CLIP, Z_CLIP)` in float64; `mu_s[g] = mean(x)`; `sd_s[g] =
sqrt(mean((x - mu)^2))`; `floor_s` = median of `sd_s` over fit tokens with `sd_s > 0` (1.0 when none); `sc_s[g] =
max(sd_s[g], floor_s)`. The transform of any row or column of DDL_z over `J_s` is `t_s(x)[g] = (clip(nan_to_num(x)) -
mu_s[g]) / sc_s[g]`. For a token with `sd_s = 0` and `mu_s = 0` (no finite value or all zero) the transformed row is 0.

#### 2.4.4 The operator and the broad components (SPACE-18, -19, -20; EI-10 kept as a uniform rule)
- `X_s` (n_fit_genes x |J_s|) is never materialised: `BlockOperator(s)` reads DDL_z blocks of fit tokens (rows in col
  order), applies `t_s`, and returns `X_s @ A` (rows of the block, no accumulation) and `X_s^T @ B` (accumulated in
  float64 over blocks in block order). All operators of one stage step are served by one read (lockstep, 2.4.5).
- Broad step, per space s: `krylov_svd(X_s, kb, seed)` with `kb = min(BROAD_EXAMINED, n_rows - 1, n_cols - 1)` gives
  `U_b, S_b, V_b`. `norms[i] = |x_i|` (0 -> 1); `r_ij = U_ij S_j / norms_i`; `n_following_j = #{i: |r_ij| >=
  BROAD_R}`; `need = max(BROAD_MIN, ceil(BROAD_FRAC x n_rows))`; `removed_j = j < BROAD_MAXPC and n_following_j >=
  need`; `variance_pct_j = 100 S_j^2 / sum(x_i . x_i)`.
- Removal: `X'_s = X_s - U_r S_r V_r^T` over the removed components r, applied implicitly: `X'_s A = X_s A - U_r (S_r
  (V_r^T A))`, `X'_s^T B = X_s^T B - V_r (S_r (U_r^T B))`.
- Saved (full space): `broad_gene_loading[g, j] = t_full(x_g) . V_b[:, j]` for every token (the projection of every
  token's row on each examined component), `broad_context_loading[j_ctx, j] = (U_b[:, j] . t_full(column j_ctx)) /
  S_b[j]` for every context (fit or not), `broad_dd_loading[d, j]` = mean over the L contexts of d of
  `broad_context_loading` (every drug-dose; SPACE-19). Per space: the table rows of 2.5.9.

#### 2.4.5 Krylov SVD (`embed.krylov_svd`; lesson: memory includes the Rayleigh-Ritz copies)
Block subspace iteration with Rayleigh-Ritz, deterministic:
1. `r = min(k + oversample, n_rows, n_cols)`; `Omega = default_rng(seed).standard_normal((n_cols, r))` (float64).
2. `Y = X Omega`; `Q = qr(Y)` (`numpy.linalg.qr`, mode "reduced").
3. Repeat `n_iter` times: `Z = X^T Q`; `P = qr(Z)`; `Y = X P`; `Q = qr(Y)`.
4. `Bt = X^T Q` (n_cols x r); `Ub_t, s, Wt = numpy.linalg.svd(Bt, full_matrices=False)` (Rayleigh-Ritz: `B = Bt^T =
   Wt^T diag(s) Ub_t^T`); `U = Q @ Wt^T[:, :k]`, `S = s[:k]`, `V = Ub_t[:, :k]`.
5. Sign rule: for each component, the entry of `U[:, j]` with the largest absolute value is made positive (U and V
   flipped together); equal absolute values: the smallest row index (col order) decides.
Reads: `2 n_iter + 2` passes over X (50 at SVD_ITER 24). Steps of one stage run in lockstep: the broad step serves
the full, half 0 and half 1 operators in each pass; the main step serves full (`X'`), with_broad (`X`), half 0 and
half 1 (`X'_h`). The Rayleigh-Ritz SVDs run one after another after the last pass.

#### 2.4.6 The space (main step)
For each operator o in {full, with_broad, half 0, half 1}: `U_o, S_o, V_o = krylov_svd(o, k_o, seed)` with `k_o =
min(dims, n_rows - 1, n_cols_o - 1)`. `remaining_o = sum of squares of X'_o` (float64, accumulated in pass B for X and
corrected by the removed components' `S_r^2`); `variance_captured_pct_o = 100 sum(S_o^2) / remaining_o`.

#### 2.4.7 Projection pass P (one read of DDL_z and DDL_z_unscaled, every token, every context)
Per block of every token (reps computed, members copied, 1.3):
- Gene vectors in principal coordinates: `gvec_o[g] = t_o(x_g) @ V_o` (k_o), for o in {full, with_broad, half 0,
  half 1}; for fit tokens this equals `U_o S_o` within the Krylov accuracy (`test_relations_rules::projection_identity`).
  `vector_norm[g] = |gvec_full[g]|`; `gene_unit_o[g] = gvec_o[g] / |gvec_o[g]|`, NaN row when `|gvec_o[g]| == 0`.
  `represented_fraction[g] = |gvec_full[g]|^2 / (|t_full(x_g)|^2 - sum over removed r of (t_full(x_g) . V_r)^2)` (NaN
  when the denominator is 0).
- Context accumulators: `A_o += U_o[rows of block]^T @ t_o(block over every context)` for o in {full, with_broad}
  (k x C, float64; the fit tokens' rows only); after the pass `cvec_o[j] = A_o[:, j] / S_o` for every context j.
  The same with DDL_z_unscaled through the same `mu`, `sc`, `U`, `S` gives `cvec_unscaled` (twin, 1.6).
- Gene projection twin: `gvec_unscaled[g] = t_full(x_g^unscaled) @ V_full` (the same `mu_full[g]`, `sc_full[g]`).
- Context rows with no finite value at any fit token become the transform of zeros; `contexts.n_finite` states it.

#### 2.4.8 Drug-dose and line projections
- `dvec[d] = (t_full(DD_z[d, fit tokens]) @ U_full) / S_full` for every drug-dose (D x k; EI-14 kept); twins
  `dvec_unscaled` from `DD_z_unscaled`; `dvec_with_broad` with the with_broad space. Principal coordinates
  `dvec_pc = dvec * S_full` (SPACE-41).
- Drug vectors: `drug_vec[r] = dvec_pc[best_dd[r]]` for every drug r in `drug_rank` order, `best_dd` from
  `tables/drugs.parquet` (max called tokens, ties by the higher conc, then dd; the tables rule, no flag; SPACE-41, -42,
  LOOKUPS-EXPLORER-43); twin `drug_vec_unscaled[r] = dvec_unscaled[best_dd[r]] * S_full`.
- Line baseline (EI-15 kept): `yb[l, i] = log2(line_cpm[l, fit_i] + 1) - median over lines`; `lb[l] = ((yb[l] /
  sc_full[fit]) @ U_full) / S_full` (L x k).
- Line sensitivity (EI-16, SPACE-26): `ref_j = mean of cvec_full over the fit contexts of dd(j)`; for every line l:
  `sens[l, m] = sum over fit contexts j of line l of cvec_full[j, m] ref_j[m] / sum of ref_j[m]^2` (NaN when the line has
  no fit context or the denominator is 0); `n_fit_contexts[l]` written beside it.

#### 2.4.9 Drug-dose similarity (SPACE-30..34; EI-17..20 without flags, classes or names)
Per gene block (DD_* arrays read by column slices), accumulated in float64:
- Signatures: `s_keep[d, g] = clip(DD_z[d, g], +-SIM_CLIP)` where `abs(DD_z) >= SIM_KEEP_Z` or `DD_log10_qup <
  log10(Q_CUT)` or `DD_log10_qdn < log10(Q_CUT)`, else 0; `s_all[d, g] = clip(nan_to_num(DD_z[d, g]), +-SIM_CLIP)`
  (every token, the unthresholded twin of the keep rule); the same two from `DD_z_unscaled` and the unscaled log10 q.
  NaN -> 0. No token is left out by a name (SPACE-10).
- Gram matrices `M_x += s_x[:, block] @ s_x[:, block]^T` (D x D float64) for x in {keep, all, keep_u, all_u};
  `cos_x[d, e] = M_x[d, e] / sqrt(M_x[d, d] M_x[e, e])`, NaN when a norm is 0.
- Shared calls: `up = DD_call > 0`, `dn = DD_call < 0` as float64; `n_shared_sig += up_b up_b^T + dn_b dn_b^T`
  (exact integers in float64, cast to int32); `n_shared_sig_unscaled` from `DD_call_unscaled`.
- Context cosine: `c[d] = concatenation over lines of cvec_full[d * L + l]` (L k values, every context);
  `cos_contexts = unit rows of c times their transpose` (D x D float64); `cos_contexts_unscaled` from `cvec_unscaled`.
- Ranks: for each d, the other drug-doses ordered by `cos_keep[d, e]` descending (NaN last), ties by `e` ascending;
  `rank = 1..D-1`; `rank_tie_group` per 2.5.6.

#### 2.4.10 Components (SPACE-46, -47)
`variance_pct_of_space[j] = 100 S_j^2 / sum S^2`. Rank arrays (int32, 1 = largest, NaN last, ties by key):
`component_gene_rank[g, j]` by `gvec_full[:, j]` descending over every token; `component_dd_rank[d, j]` by `dvec[:, j]`;
`component_line_rank[l, j]` by `sens[:, j]`. The full rankings are these arrays; the legacy label lists of 6.4 are
their first COMPONENT_TOP_* rows.

#### 2.4.11 Flag pass (A3; FLAG_FUNCTION `tahoemap.embed.flag_genes`, section 5)
After every numeric output is written: `gene_space_row_zero` from `vector_norm == 0`; `gene_calls_only_at_flagged_dd`
from `DD_call`, the strong per-line counts of pass A (kept as `n_lines_strong` per (token, drug-dose) only for drug-doses
with >= LINE_RESP_MIN_LINES, as a sparse list built in pass A) and the final masks of the effects and tables flags of
level dd and (dd, gene). The flag-role columns of 2.5 (`flag_ids`, `n_sig_dd_flagged`, `n_sig_dd_unflagged`, legacy
units) are written last, by rewriting the small tables (genes, drugdoses, drugs, drug_similarity row groups are
written after the flag pass; no numeric unit is rewritten).

#### 2.4.12 Refit twin (`--space-uncorrected`)
2.4.3-2.4.8 repeated with DDL_z_unscaled and DD_z_unscaled as input and the same fit set (tokens, contexts, halves),
seeds with space_id 20.. (full 20, with_broad 23, broad 30); writes the `*_refit_unscaled` arrays of 2.5.1. Off by
default; `info.json["refit_unscaled"]` records it.

### 2.5 Outputs (FileSpecs in `tahoemap/schema_parts/space.py`, stage embed, package space)
Column tables give `name | dtype | role | definition`. (L) = legacy unit (contract 7.2), built by `space_legacy`
(6.4), definition beginning `legacy: <readers>;`. Every definition is a formula or a count.

#### 2.5.1 Arrays (npy)
| file | axes | dtype | role (twin_of) | definition |
|---|---|---|---|---|
| `embed/gene_vectors.npy` | gene, dim | float32 | value | gvec_full: t_full(row) @ V_full for every token (2.4.7) |
| `embed/gene_vectors_unscaled.npy` | gene, dim | float32 | twin (gene_vectors) | the same map applied to DDL_z_unscaled |
| `embed/gene_vectors_with_broad.npy` | gene, dim | float32 | twin (gene_vectors) | gvec of the space fitted without broad-component removal |
| `embed/gene_unit.npy` | gene, dim | float32 | value | gene_vectors / norm; NaN row when the norm is 0 |
| `embed/gene_unit_with_broad.npy` | gene, dim | float32 | twin (gene_unit) | unit rows of gene_vectors_with_broad |
| `embed/gene_unit_half1.npy`, `gene_unit_half2.npy` | gene, dim_half | float32 | statistic | unit rows of the half-0 / half-1 space projections (file names keep the e1e107c 1-based numbers) |
| `embed/singular_values.npy` | dim | float32 | value | S_full |
| `embed/singular_values_with_broad.npy` | dim | float32 | twin (singular_values) | S_with_broad |
| `embed/singular_values_half1.npy`, `_half2.npy` | dim_half | float32 | statistic | S of the half spaces |
| `embed/context_vectors.npy` | context, dim | float32 | value | cvec_full[j] = (U_full^T t_full(column j)) / S_full for every context (row j = dd * L + line) |
| `embed/context_vectors_unscaled.npy` | context, dim | float32 | twin (context_vectors) | the same map on DDL_z_unscaled |
| `embed/context_vectors_with_broad.npy` | context, dim | float32 | twin (context_vectors) | cvec in the with_broad space |
| `embed/drugdose_vectors.npy` | dd, dim | float32 | value | dvec (2.4.8) |
| `embed/drugdose_vectors_unscaled.npy` | dd, dim | float32 | twin (drugdose_vectors) | dvec from DD_z_unscaled |
| `embed/drugdose_vectors_with_broad.npy` | dd, dim | float32 | twin (drugdose_vectors) | dvec in the with_broad space |
| `embed/drugdose_vectors_pc.npy` | dd, dim | float32 | value | dvec x S_full (principal coordinates) |
| `embed/drug_vectors.npy` | drug, dim | float32 | value | dvec_pc of the drug's best_dd (tables), drug_rank order |
| `embed/drug_vectors_unscaled.npy` | drug, dim | float32 | twin (drug_vectors) | dvec_unscaled x S_full of best_dd |
| `embed/line_baseline_vectors.npy` | line, dim | float32 | value | lb (2.4.8) |
| `embed/line_response_vectors.npy` | line, dim | float32 | statistic | sens (2.4.8) |
| `embed/broad_gene_loading.npy` | gene, dim_broad | float32 | statistic | t_full(row) @ V_b for every token |
| `embed/broad_context_loading.npy` | context, dim_broad | float32 | statistic | (U_b^T t_full(column)) / S_b for every context |
| `embed/broad_dd_loading.npy` | dd, dim_broad | float32 | statistic | mean over the drug-dose's L contexts of broad_context_loading |
| `embed/component_gene_rank.npy` | gene, dim | int32 | order | rank of the token by gene_vectors[:, j] descending, ties by col |
| `embed/component_dd_rank.npy` | dd, dim | int32 | order | rank by drugdose_vectors[:, j] descending, ties by dd |
| `embed/component_line_rank.npy` | line, dim | int32 | order | rank by line_response_vectors[:, j] descending, NaN last, ties by line |
| `embed/gene_vectors_refit_unscaled.npy`, `gene_unit_refit_unscaled.npy`, `singular_values_refit_unscaled.npy`, `context_vectors_refit_unscaled.npy`, `drugdose_vectors_refit_unscaled.npy` | as their corrected units | float32 | twin (the unit without the suffix) | 2.4.12; `when = "space_uncorrected"`, required false |
| `embed/included_cols.npy` (L) | fit_gene | int64 | key_ref (gene; multiset) | legacy: validate-genotype, map, lookups, explorer-export; cols with in_fit, ascending |
| `embed/gene_row_mean.npy`, `gene_row_scale.npy` (L) | fit_gene | float32 | value | legacy: explorer-export; mu_full and sc_full of the fit tokens in included_cols order |
Arrays with axis `context` are compared by compare_outputs with the context tie groups of `embed/contexts.parquet`
(entity `context`, 6.1).

#### 2.5.2 `embed/genes.parquet` (rows G; keys `col`; order `col` asc)
| column | dtype | role | definition |
|---|---|---|---|
| col | int32 | key (gene) | token index |
| symbol | string | label (gene, symbol) | keys symbol |
| in_fit | bool | statistic | fit-set rule of 2.4.2 |
| n_responsive_contexts | int64 | statistic | n_resp: hits (abs per-line z >= HIT_Z) over the lines of the fit drug-doses |
| n_finite_contexts | int32 | statistic | contexts with a finite per-line z |
| n_sig_drugdoses | int32 | statistic | drug-doses with DD_call != 0 |
| n_sig_drugdoses_unscaled | int32 | twin (n_sig_drugdoses) | drug-doses with DD_call_unscaled != 0 |
| line_evidence | bool | statistic | some drug-dose with >= LINE_RESP_MIN_LINES lines at abs(per-line z) >= line_z |
| n_dd_line_evidence | int32 | statistic | drug-doses meeting that rule |
| row_mean, row_sd, row_scale | float32 | value | mu_full, sd_full, sc_full (2.4.3) |
| vector_norm | float32 | value | norm of gene_vectors |
| vector_norm_unscaled | float32 | twin (vector_norm) | norm of gene_vectors_unscaled |
| vector_norm_with_broad | float32 | twin (vector_norm) | norm of gene_vectors_with_broad |
| represented_fraction | float32 | statistic | 2.4.7 |
| flag_ids | string | flag | `flags.ids_column` of the embed gene flags and core's `no_reads_in_source` at the token |
| n_sig_dd_flagged | int32 | flag_tally | drug-doses with DD_call != 0 where an effects or tables flag of level dd or (dd, gene) is set |
| n_sig_dd_unflagged | int32 | flag_tally | n_sig_drugdoses - n_sig_dd_flagged |
| label (L) | string | label (gene, "*") | legacy: map, lookups, explorer-export; symbol, "symbol (ensembl_id)" when the symbol is shared, "token <token_id>" when empty (core 3.11 rule) |
| included (L) | bool | statistic | legacy: vault, validate-genotype, explorer-export; = in_fit |
| n_sig_drugdoses_clean (L) | int32 | flag_tally | legacy: vault, explorer-export; = n_sig_dd_unflagged |
| line_evidence_clean (L) | bool | flag | legacy: explorer-export; line evidence at a drug-dose without an effects or tables dd flag |
| evidence_flagged_only (L) | bool | flag | legacy: validate-genotype, vault, map, explorer-export; final mask of gene_calls_only_at_flagged_dd |
Not written: noise_rna (SPACE-10; C2 of tables, 6.5), n_genes_excluded_chance prose.

#### 2.5.3 `embed/contexts.parquet` (rows `D*L`; keys `j`; order `j` asc; entity `context`)
| column | dtype | role | definition |
|---|---|---|---|
| j | int32 | key (context) | dd * L + line |
| dd | int32 | key_ref (dd) | drug-dose |
| line | int16 | key_ref (line) | line |
| context_tie_group | int32 | tie | j of (tie_rep dd) * L + (tie_rep line) when the drug-dose or the line is in a key tie group, else -1 |
| in_fit | bool | statistic | fit context (2.4.2) |
| n_finite | int32 | statistic | tokens with a finite per-line z at the context |
| half | int8 | design | 1 + dds.parquet half of the drug-dose (e1e107c 1-based numbering) |
| drug, dose (L) | string | label (dd, drug / dose) | legacy: explorer-export; keys labels |
| cell_line_id (L) | string | label (line, cell_line_id) | legacy: explorer-export |
| cell_name (L) | string | label (line, cell_name) | legacy: explorer-export; tables/lines.parquet cell_name (tables C3) |

#### 2.5.4 `embed/drugdoses.parquet` (rows D; keys `dd`; order `dd` asc)
| column | dtype | role | definition |
|---|---|---|---|
| dd | int32 | key (dd) | drug-dose |
| drug_rank | int32 | key_ref (drug) | drug |
| half | int8 | design | 1 + keys half |
| n_sig_genes | int32 | statistic | core n_sig_genes |
| n_lines_active | int16 | statistic | lines with line_hits >= min_active |
| rule_pooled, rule_lines | bool | statistic | the two parts of the drug-dose fit rule |
| in_fit | bool | statistic | fit_dd (2.4.2, including the all_dd case) |
| n_fit_contexts | int16 | statistic | fit contexts of the drug-dose |
| vector_norm | float32 | value | norm of drugdose_vectors |
| vector_norm_unscaled | float32 | twin (vector_norm) | norm of drugdose_vectors_unscaled |
| signature_norm_keep | float64 | statistic | sqrt(M_keep[d, d]); 0 when no token passes the keep rule |
| flag_ids | string | flag | effects and tables flags of level dd set at the drug-dose |
| drug, dose (L) | string | label (dd) | legacy: vault, lookups, explorer-export |
| conc (L) | float64 | design | legacy: as above; keys conc |
| flags (L) | string | flag | legacy: vault, lookups, explorer-export; = flag_ids joined by "; " |
| active_context (L) | bool | statistic | legacy: lookups, explorer-export; = in_fit |
Not written: fit_status (verdict words, SPACE-40), resembles_class, resembles_n, resembles_drugdoses, resembles_note
(SPACE-35); info.json left_out_untrusted (SPACE-49).

#### 2.5.5 `embed/drugs.parquet` (rows DR; keys `drug_rank`; order `drug_rank` asc)
| column | dtype | role | definition |
|---|---|---|---|
| drug_rank | int32 | key (drug) | drug |
| best_dd | int32 | key_ref (dd) | tables/drugs.parquet best_dd |
| best_dd_n_tied | int8 | tie | tables/drugs.parquet best_dd_n_tied |
| vector_norm | float32 | value | norm of drug_vectors |
| flag_ids | string | flag | dd flags of best_dd |
| drug, dose (L) | string | label (drug / dd) | legacy: lookups, explorer-export; drug label, dose label of best_dd |
| dd (L) | int32 | key_ref (dd) | legacy: lookups, explorer-export; = best_dd |
| n_sig_genes (L) | int32 | statistic | legacy: as above; core n_sig_genes of best_dd |
| flags (L) | string | flag | legacy: as above; flag_ids joined by "; " |
Not written: trusted, alert, salt_form_alert, moa_fine, targets (SPACE-41..44, xref).

#### 2.5.6 `embed/drug_similarity.parquet` (rows `D*(D-1)`; keys (`dd`, `other_dd`); order `dd` asc, `rank` asc; partition `dd`; tie_group `rank_tie_group`)
Written through `common.PartWriter(out, rel, key="dd")`, one row group per `SIM_ROW_GROUP_DD = 64` drug-doses.
| column | dtype | role | definition |
|---|---|---|---|
| dd | int32 | key_ref (dd) | drug-dose |
| other_dd | int32 | key_ref (dd) | another drug-dose |
| rank | int16 | order | 1..D-1 by cos_pooled descending, NaN last, ties by other_dd |
| rank_tie_group | int32 | tie | rows of one dd with equal cos_pooled (float64, NaN equal to NaN) share the output position of the group's first row; all rows of the drug-doses of one dd_key tie group share one group; else -1 |
| of_n | int32 | statistic | D - 1 |
| cos_pooled | float32 | statistic | cos_keep[dd, other_dd] (2.4.9) |
| cos_pooled_unscaled | float32 | twin (cos_pooled) | cos_keep_u |
| cos_pooled_all | float32 | statistic | cos_all: every token, no keep rule |
| cos_pooled_all_unscaled | float32 | twin (cos_pooled_all) | cos_all_u |
| cos_contexts | float32 | statistic | cosine of the concatenated context vectors |
| cos_contexts_unscaled | float32 | twin (cos_contexts) | from context_vectors_unscaled |
| n_shared_sig | int32 | statistic | tokens called in the same direction in both (DD_call) |
| n_shared_sig_unscaled | int32 | twin (n_shared_sig) | the same with DD_call_unscaled |
| drug, dose, other_drug, other_dose (L) | string | label (dd) | legacy: vault, lookups, explorer-export |
| other_flags (L) | string | flag | legacy: vault, lookups, explorer-export; dd flag ids of other_dd joined by "; " |
Sidecar `embed/drug_similarity_parts.json` (PartWriter format; key "dd"). Not written: same_salt_base, other_moa_fine,
other_classes (SPACE-27, -29; xref).

#### 2.5.7 `embed/lines.parquet` (new; rows L; keys `line`; order `line` asc)
line int16 key (line); n_fit_contexts int16 statistic; n_contexts_finite int16 statistic (contexts of the line with
n_finite > 0); baseline_norm float32 value (norm of line_baseline_vectors); response_norm float32 statistic (norm of
line_response_vectors, NaN when undefined).

#### 2.5.8 `embed/components.parquet` (rows k; keys `component`; order `component` asc)
| column | dtype | role | definition |
|---|---|---|---|
| component | int16 | key (component) | 0..k-1 (the `dim` index) |
| singular_value | float32 | value | S_full[j] |
| variance_pct_of_space | float64 | statistic | 100 S_j^2 / sum S^2 |
| n_genes_ranked, n_dd_ranked, n_lines_ranked | int32 | statistic | N of each full ranking: tokens with a finite gene vector, D, lines with a finite sens |
| top_pos_genes, top_neg_genes (L) | string | label (gene, symbol; key_list "; ") | legacy: map, explorer-export; symbols of the first COMPONENT_TOP_GENES tokens by component_gene_rank (and its reverse), no marks |
| top_pos_drugdoses, top_neg_drugdoses (L) | string | label (dd, "*"; key_list "; ") | legacy: map, explorer-export; "drug dose" labels of the first COMPONENT_TOP_DD drug-doses |
| most_sensitive_lines (L) | string | label (line, cell_name; key_list "; ") | legacy: map, explorer-export; cell names of the first COMPONENT_TOP_LINES lines by component_line_rank |

#### 2.5.9 `embed/broad_components.parquet` (new; keys (`space`, `component`); order `space`, `component`)
space int8 design (0 full, 1 half 0, 2 half 1); component int16 design (dim_broad index); singular_value float64 value;
variance_pct float64 statistic; n_genes_following int32 statistic; n_genes_following_need int32 statistic (max(BROAD_MIN,
ceil(BROAD_FRAC x n_rows))); removed bool statistic. Legacy file `embed/broad_components.csv` (L; legacy: explorer-
export, harness checks): the e1e107c columns fit ("all", "half1", "half2"), component (1-based), variance_pct,
genes_following, removed, top_pos_drugdoses, top_neg_drugdoses (label lists of the BROAD_TOP_DD drug-doses by
broad_dd_loading, ties by dd, "drug dose" labels without marks; halves: their own loadings); written with
`common.write_csv` (LF).

#### 2.5.10 `embed/info.json` (every key path declared)
| key path | role | content |
|---|---|---|
| `dims.*` | design | G, D, L, DR of the run |
| `k`, `k_half.*`, `k_broad.*` | statistic | components per space |
| `parameters.*` | design | `schema.parameters_record("embed")` |
| `flag_thresholds.*.*` | flag | `flags.thresholds_in_effect("embed")` |
| `options.*` | design | dims, min_active, min_responsive, space_uncorrected |
| `fit.fit_set_rule` | statistic | "rule" or "all_dd" (SPACE-08) |
| `fit.n_dd_fit`, `n_dd_total`, `n_dd_rule_pooled`, `n_dd_rule_lines` | statistic | counts of 2.4.2 (k of N) |
| `fit.n_genes_fit`, `n_genes_total`, `n_genes_vector_zero` | statistic | k of N for tokens |
| `fit.n_contexts_fit`, `n_contexts_total`, `n_contexts_fit_half.*` | statistic | k of N for contexts |
| `fit.line_z`, `fit.line_z_tables` | statistic | line_z and the tables value |
| `broad.*.*` | statistic | per space: removed components (0-based list), need |
| `variance_captured_pct.*` | statistic | per space |
| `singular_values.*` | statistic | per space (lists) |
| `similarity.rows`, `similarity.n_dd_signature_zero` | statistic | rows of drug_similarity; drug-doses with signature_norm_keep 0 |
| `refit_unscaled` | design | bool |
| `inputs_read.*` | design | path -> {shape, dtype} |
| `nonfinite.*.*.*` | statistic | per unit: nan, posinf, neginf |
| `flag_tallies.*.*` | flag_tally | per embed flag id: n_set, n_positions |
| `library.*`, `blocks_per_read.*`, `minutes`, `peak_rss_mb` | run_fact | 1.5 |
Not written: evidence_rule, gene_level_clean, left_out_rule, left_out_untrusted, drug_similarity texts, salt_forms,
flags text, model text (SPACE-49).

#### 2.5.11 `embed/README.md`, `embed/flags/`
`schema.readme("embed")` (text_rule exact). Stage definition string: "embed: a k-dimensional space of the per-line z of
the drug-dose x line contexts, fitted on a numeric fit set and applied to every token, drug-dose, context and line.
Values depend only on counts and the experimental design; flags are in flag columns and in embed/flags/."
`embed/flags/<id>.npy` and `<id>_record.parquet` from the registry (contract 4.4).

### 2.6 Memory, disk and `embed.need` (SPACE-20; lesson: Krylov holds include the Rayleigh-Ritz copies)
Module constants: `RUNTIME_GB = 0.10` (pyarrow, pandas, scipy and sklearn after import; the builder measures it on the
scale fixture as in tables 3.1 and writes the measured value), `BYTES_PER_BLOCK_A = GENE_BLOCK * C * 11` (float32 slab,
float32 abs, three bool masks), `BYTES_PER_BLOCK_X = GENE_BLOCK * C * 12` (float32 slab and float64 transform),
`BYTES_PER_BLOCK_P = 2 * BYTES_PER_BLOCK_X` (corrected and unscaled). Bounds used by `need()`: n_rows = G (every token
may be in the fit), n_cols = C (every context may be), r = dims + SVD_OVERSAMPLE, rb = BROAD_EXAMINED + SVD_OVERSAMPLE.

| phase | held through the phase | at chunk 1, REAL_DIMS (GB) |
|---|---|---|
| A | hit `G * D` uint8 (0.071); line_hits, n_finite (0.001); one block (0.080) | 0.152 + runtime 0.10 |
| B | mu, sd, sc for 3 spaces `G * 3 * 3 * 8` (0.005); one block (0.087) | 0.092 + 0.10 |
| S1 broad step (3 operators) | Omega `(C + C/2 + C/2) * rb * 8` (0.054); Q and Y `3 * 2 * G * rb * 8` (0.150); Z `(2C) * rb * 8` (0.054); Rayleigh-Ritz copies `3 * C * rb * 8` (0.041); block (0.087) | 0.386 + 0.10 |
| S2 main step (4 operators) | Omega `3C * r * 8` (0.114); Q and Y `4 * 2 * G * r * 8` (0.337); Z (0.114); Rayleigh-Ritz copies `3 * C * r * 8` (0.114); U result `G * r * 8` (0.042); broad vectors `3 * (G + C) * BROAD_EXAMINED * 8` (0.029); mu/sc (0.005); block (0.087) | 0.842 + 0.10 |
| P | V of 4 spaces and V_b `C * (4 * k + 10) * 8` (0.121); context accumulators `3 * k * C * 8` (0.087); two blocks (0.174) | 0.382 + 0.10 |
| M | Gram `4 * D * D * 8` (0.041); shared `2 * D * D * 8` (0.021); context concatenations `2 * D * L * k * 8` (0.058); DD slices `D * GENE_BLOCK * 26` (0.004); one row group `64 * D * 80` (0.006) | 0.130 + 0.10 |
```python
def need(dims, opts) -> common.Need:
    holds = {ph: _holds(ph, dims, opts) for ph in ("A", "B", "S1", "S2", "P", "M")}   # GB per held array, chunk 1
    peak = max(holds, key=lambda p: sum(holds[p].values()))
    return common.Need("embed", mem_holds=holds[peak], disk_bytes=_disk(dims, opts), tmp_bytes={},
                       notes=[f"peak phase {peak}", "X is never materialised (matrix-free operator)"])
```
- `mem_holds` at REAL_DIMS (peak S2): runtime 0.100, omega 0.114, q_y 0.337, z 0.114, rayleigh_ritz 0.114, u 0.042,
  broad 0.029, mu_sc 0.005, block 0.087; `mem_gb = 0.08 + 0.942 = 1.02` GB. With `--memory-gb 12` S2 reads 63 blocks
  at a time (peak 6.4 GB); at 4 GB 17 blocks (2.4 GB).
- `disk_bytes` (float32 arrays exact; parquet by bytes-per-row constants the builder calibrates on the scale fixture):
  gene-axis arrays `G * k * 4` x 7 (gene_vectors, _unscaled, _with_broad, gene_unit, _with_broad, half1, half2) =
  0.112 GB; context arrays `C * k * 4` x 3 = 0.043 GB; component_gene_rank 0.016 GB; broad loadings `(G + C + D) *
  10 * 4` = 0.005 GB; dd, drug and line arrays 0.002 GB; drug_similarity `D * (D - 1) * SIM_BYTES_PER_ROW` (45) = 0.058
  GB; genes, contexts, drugdoses, drugs, lines, components, broad tables 0.010 GB; legacy included_cols and row
  arrays at most `G * 16` = 0.001 GB; flags `2 * G` + records; info.json, README.md 1 MB. Total 0.25 GB; with
  `--space-uncorrected` + `(3 * G * k + C * k + D * k + k) * 4` = 0.063 GB.
- `tmp_bytes = {}`: no temporary (X is an operator; each writer's `.tmp` becomes its output and is counted in
  `disk_bytes`).
- Reads at REAL_DIMS: pass A 1, pass B 1, S1 14, S2 14, P 2 (DDL_z and DDL_z_unscaled): 32 reads of a 14.2 GB float32
  tensor (7.1 GB float16). Time estimate for the delivery to replace with a measurement: 30-60 minutes on the 4-CPU
  machine (about 2.4 TFLOP per S2 pass at r = 84 for four operators).

---------------------------------------------------------------------------------------------------------------------

## 3. Stage relations (`tahoemap/relations.py`, VERSION 6)

### 3.1 Interface and options
```python
CONTRACT = "2.0.0"
VERSION = 6
def run_stage(out: str, opts: argparse.Namespace) -> dict
def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need
def partner_table(U: np.ndarray, rep: np.ndarray, top: int | None) -> dict[str, np.ndarray]   # 3.4.1-3.4.3, pure
def fdr_curve(U1: np.ndarray, U2: np.ndarray, rep: np.ndarray) -> pd.DataFrame                # 3.4.4, pure
def half_rule_code(cos, h1, h2, fdr) -> np.ndarray                                             # 3.4.5, pure
def pair_cos(unit_a: np.ndarray, unit_b: np.ndarray) -> float                                  # 3.4.1, pure
def fdr_at(curve: pd.DataFrame, abs_cos: float) -> float                                       # 3.4.4, pure
def flag_pairs(out: str, values: dict) -> dict      # FLAG_FUNCTION (5): pair_lines_restricted_jaccard_ge
```
`pair_cos` and `fdr_at` (request `lookups--1` folded in as spec input; COMPLETENESS-4, FEASIBILITY-9): `pair_cos` =
`float(np.float32(np.dot(unit_a.astype(np.float64), unit_b.astype(np.float64))))`, the formula of 3.4.1 for one pair
of stored float32 unit rows (NaN when a row is NaN); `fdr_at(curve, abs_cos)` = `float(np.interp(abs_cos, curve["t"],
curve["fdr"]))`, the curve lookup of 3.4.4 on `relations/fdr_curve.csv` (the row value rule applies the sign test
before it). The pair look-up (70-surfaces 5.2) imports both. Test: `test_relations_rules::pair_cos_equals_table` (for
every stored row of the fixture, `pair_cos` of the two unit rows is bit-equal to `cos`, and `fdr_at` of the pair's
`min(abs(h1), abs(h2))` equals `fdr` when the signs agree).
Option (schema part `OPTIONS`; result = relations; `recorded` = relations):
| option | dest | default | meaning |
|---|---|---|---|
| `--relations-top N\|all` | relations_top | "100" | partners written per token; `all` writes every ordered pair (n_v (n_v - 1) rows; off by default; preflight states the need and refuses when it exceeds `--memory-gb` or the free disk, 3.6) |
`relations.TOP = 100` stays the default's module constant (readers import it; Param `relations.TOP`).

### 3.2 Inputs (`relations.INPUTS`)
| key | path | use |
|---|---|---|
| unit | `embed/gene_unit.npy` (G x k float32) | cosines; population = tokens with a finite row ("has_vector") |
| half units | `embed/gene_unit_half1.npy`, `embed/gene_unit_half2.npy` (G x k_h float32) | half cosines, FDR curve |
| keys | `atlas/effects/keys/genes.parquet` (`col`, `gene_key_tie_group`), `lines.parquet` | reps (1.3), L |
| embed info | `embed/info.json` keys `k`, `k_half` | shapes |
| line flags (flag pass only) | `flags.read_mask(out, "line_cpm_lt_frac_median_line")` (stage effects, level line x gene) and `flags.read_mask(out, "line_cpm_lt_frac_pooled_cpm")` (stage tensor) | E for the lineage flag (3.4.6) |
Not read any more: `embed/included_cols.npy` (the population is the finite rows), `embed/genes.parquet`
`evidence_flagged_only` (flags are read through the registry), `reference/*`, `tables/genes.parquet` pooled_cpm,
`tensor/line_measured.npy`, `tables/line_effects.parquet` (SPACE-73: L comes from the line keys; no fallback).

### 3.3 Parameters (Params of stage relations)
| name | value | definition |
|---|---|---|
| `TOP` | 100 | default partners per token (option `--relations-top`) |
| `MAD_SCALE` | 1.4826 | MAD to standard deviation factor |
| `MAD_FLOOR` | 1e-6 | lower bound of the MAD in z_gene and z_ba |
| `FDR_TOP` | 50 | partners per token in half A used by the FDR curve |
| `FDR_GRID_STEP` | 0.01 | grid of the FDR curve: t = 0.00, 0.01, ..., 1.00 (101 points) |
| `REPRO_MIN` | 0.2 | half_rule_code 2 needs min_abs_half_cos >= REPRO_MIN |
| `REPRO_FDR` | 0.10 | half_rule_code 2 needs fdr <= REPRO_FDR |
| `ONE_HALF` | 0.5 | half_rule_code 1 needs max_abs_half_cos >= ONE_HALF and min_abs_half_cos < REPRO_MIN |
| `LINEAGE_BIN_WIDTH` | 0.1 | Jaccard bins of the lineage null: [0, 0.1), ..., [0.9, 1.0] (10 bins, the last closed) |
| `LINEAGE_NULL_MAX` | 8000 | tokens in the lineage null sample |
| `LINEAGE_TIE` | 1e-6 | abs(cos) tolerance of the lineage p count |
| `LINEAGE_COS` | 0.5 | abs(cos) cut of the per-bin share written to info.json |
`relations.SAME_SIGN`, `SAME_SIGN_NOTE`, `NOVEL_COS`, `NOVEL_FDR`, `UNITS`, `COLUMN_DOCS`, `expressed_mask`,
`read_sharing_pairs`, `read_sharing_source` become deprecated names served by `space_legacy` (6.3). Deleted:
`NOVEL_MUTUAL_RANK`, `NOVEL_SPECIFICITY`, `NOVEL_SOURCES`, `LOCUS_BP`, `READTHROUGH_*`, `PATHWAY_MAX`, `READSHARE_PID`,
`LINEAGE_MAX_SHARE`, `LINEAGE_MIN_J`, `LINEAGE_BINS`, `LINEAGE_TEXT`, `COUNTS`, `count_info`, `pair_alerts`,
`lineage_columns`, `lineage_null`, `lineage_p_values`, `lineage_reason`, `_load_reference`, `_set_index`.

### 3.4 Algorithm
Population: `V = {g : gene_unit[g] finite}` (n_v tokens; every token with a nonzero projection, SPACE-68); reps
`R = {tie_rep(g) : g in V}` (n_r). `U` = gene_unit[R] as float64. Every token outside V has `has_vector` false, `of_n`
0 and no rows; it carries the embed flag `gene_space_row_zero` (5).

#### 3.4.1 Cosines and robust scale (pass 1; SPACE-55, SPACE-81)
- Per block of GENE_BLOCK reps a (read size: a whole number of blocks, `chunk_size`), `C = U[a] @ U[R]^T` computed per
  (GENE_BLOCK x GENE_BLOCK) tile in float64, then `cos = float32(C)`.
- The partner multiset of token a is the n_v - 1 other tokens of V: rep r carries weight `w_r` = members of r in V,
  and a's own rep carries `w - 1` (self removed by index, never by value).
- `median_cos[a]` = weighted median of `cos` over that multiset (the mean of the two middle values when the count is
  even); `mad_cos[a] = MAD_SCALE x` weighted median of `abs(cos - median_cos[a])`; `z_gene = (cos - median_cos[a]) /
  max(mad_cos[a], MAD_FLOOR)`.

#### 3.4.2 Partners (SPACE-53, SPACE-54)
- The other tokens of V ordered by (`abs_cos` desc, `col_b` asc) (`keys.top_k` with the token key); `rank` = 1, 2, ...
  (int32); the first `N = min(top, n_v - 1)` rows are written (`top` = relations_top; `all` = n_v - 1).
- `n_tied_beyond[a]` = tokens after position N with `abs_cos` equal to the N-th row's (float32 equality).
- `rank_tie_group` (int64): rows of one `col_a` with equal float32 `abs_cos` form one group; all rows of the tokens of
  one gene_key tie group (as col_a) form one group; groups that share a row are merged; the value is the file row index
  of the group's first row; -1 for a row in no group of size > 1.
- Identical-data members are computed once: the rows of a member token a' copy the rows of `tie_rep(a')` with col_a
  replaced and the self row (col_b = a') replaced by the row of the rep (same cosine 1), then re-sorted by the rule
  above; tests check this equals the direct computation (`test_relations_rules::representatives`).

#### 3.4.3 Reverse values for every row (pass 2; SPACE-59)
Per block of reps b: `S_b` = sorted float32 `abs_cos` of b over its own partner multiset (weights as 3.4.1). For every
written row (a, b): `rank_ba` = 1 + (others of b with abs_cos > abs_cos(a, b)) + (others of b with equal abs_cos and
col < col_a) (exact, `np.searchsorted` on `S_b` with the tie count from the weights); `z_ba = (cos - median_cos[b]) /
max(mad_cos[b], MAD_FLOOR)`; `mutual_rank = max(rank, rank_ba)`; `specificity = min(abs(z_gene), abs(z_ba))`. No value
is filled with 0 or NaN for rows outside a partner's first N.

#### 3.4.4 Half cosines and the sign-concordance FDR curve (SPACE-56, SPACE-58)
- `cos_half1 = U1_a . U1_b`, `cos_half2 = U2_a . U2_b` (float64 dot, stored float32; NaN when a half row is NaN).
  Halves come from `keys.compound_halves` through embed (1.4); no name enters.
- Curve: for (A, B) in ((U1, U2), (U2, U1)): every token of V with finite rows in both halves takes its first
  `min(FDR_TOP, n - 1)` partners by (abs cos in A desc, col asc); `s = abs(cos in B)`; agree = sign(cos in A) ==
  sign(cos in B) (both nonzero). Both directions pooled. For t on the grid: `pairs_agree(t)` = agreeing pairs with s >=
  t; `pairs_disagree(t)` likewise; `raw(t) = min(1, (pairs_disagree + 1) / pairs_agree)` (1 when pairs_agree = 0);
  `fdr(t) = np.minimum.accumulate(raw)` over increasing t. Every pair is counted; nothing is thresholded except by t.
- Row value: `fdr = np.interp(min(abs(h1), abs(h2)), t, fdr(t))` when sign(h1) == sign(h2) != 0, 1.0 when the signs
  differ or one is 0, NaN when a half is NaN.

#### 3.4.5 half_rule_code (SPACE-57; replaces the evidence words)
`min_abs_half_cos = min(abs(h1), abs(h2))`, `max_abs_half_cos = max(...)`, `same_sign_halves = sign(h1) == sign(h2) ==
sign(cos) != 0`.
| code | rule |
|---|---|
| 2 | same_sign_halves and min_abs_half_cos >= REPRO_MIN and fdr <= REPRO_FDR |
| 1 | not code 2 and max_abs_half_cos >= ONE_HALF and min_abs_half_cos < REPRO_MIN |
| 0 | neither (both halves finite) |
| -1 | a half cosine is NaN |

#### 3.4.6 Lineage numbers and flag (flag pass; FLAG_FUNCTION `tahoemap.relations.flag_pairs`; SPACE-69..73)
Runs after 3.4.1-3.4.5 have produced every numeric column, before the table is written:
- `E[g, l] = not (mask_median_line[l, g] or mask_pooled_cpm[l, g])` (the two core line flags in their final, mode-
  applied form); `n_lines[g] = sum_l E[g, l]`; E is packed to one uint64 per token (L <= 64; for L > 64, ceil(L / 64)
  words).
- Per row: `n_lines_a`, `n_lines_b` (int16), `lines_shared = popcount(E_a & E_b)` (int16), `lines_jaccard = shared /
  (n_a + n_b - shared)` (float32; 0 when the union is empty).
- Null: `P = {g in V : n_lines[g] >= 1}` in col order; when `|P| > LINEAGE_NULL_MAX`, `LINEAGE_NULL_MAX` tokens drawn
  without replacement with `default_rng(label_free_seed("relations.lineage_null", |P|, LINEAGE_NULL_MAX))`, sorted by
  col. Every pair i < j of the sample (blocks of GENE_BLOCK rows): `abs(U_i . U_j)` (reps' vectors) and their Jaccard;
  bin = `min(floor(J / LINEAGE_BIN_WIDTH), 9)`. Per bin: the sorted abs cos values and the pair count.
- `lineage_p` for every row: `(1 + null pairs of the row's bin with abs cos >= abs_cos_row - LINEAGE_TIE) / (1 + null
  pairs of the bin)` (float32; NaN only when the row has n_a = 0 or n_b = 0).
- Flag `pair_lines_restricted_jaccard_ge` (5): set at row (a, b) when `n_lines_a <= floor(max_share x L + 1e-9)` and
  `n_lines_b <= floor(max_share x L + 1e-9)` and `lines_jaccard >= min_jaccard`; thresholds read with
  `flags.threshold` inside `flag_pairs` only; record fields n_lines_a, n_lines_b, lines_shared, lines_jaccard,
  lineage_p, n_lines (= L). Written with `flags.write` given the set positions as an index pair (sparse storage:
  level gene x gene_b; contract change CS6).
- Under `TAHOEMAP_FLAGS_TEST=blank` E is all True, every lineage number is computed from that E and every flag-role
  column changes while every other column is identical (A3 test, 8.3).

#### 3.4.7 Row output and counts
After the flag pass, rows are written through `common.PartWriter(out, "relations/gene_relations.parquet",
key="col_a")`, one row group per 256 col_a values, in (col_a, rank) order. `info.json` counts (3.5.4) are keyed by
half_rule_code and by flag id. Labels (`symbol_a`, `symbol_b`) are pyarrow dictionary-encoded columns built from the
keys table at write time (no per-row Python strings; SPACE-81). The flag-role text units (`flag_ids`, legacy `alert`,
`lineage_pair`) are built per row group from the flag record rows of that group's col_a values (lesson: flag text built
per chunk); `flags.render` is called once per set row, never for all rows at once.

### 3.5 Outputs (FileSpecs, stage relations)

#### 3.5.1 `relations/gene_relations.parquet`
rows "" (sum of per-token N); keys (`col_a`, `col_b`); order `col_a` asc, `rank` asc; partition `col_a`; tie_group
`rank_tie_group`; no PairRule: rows are ordered pairs ((a, b) and (b, a) are distinct rows; key_ref columns are
mapped through `tie_rep` one by one).
| column | dtype | role | definition |
|---|---|---|---|
| col_a | int32 | key_ref (gene) | token |
| col_b | int32 | key_ref (gene) | partner token |
| rank | int32 | order | position of col_b among the n_v - 1 others of col_a by (abs_cos desc, col_b asc) |
| rank_tie_group | int64 | tie | 3.4.2 |
| of_n | int32 | statistic | n_v - 1: tokens col_b could be |
| cos | float32 | statistic | gene_unit[col_a] . gene_unit[col_b] |
| abs_cos | float32 | statistic | abs(cos) |
| z_gene | float32 | statistic | (cos - median_cos[col_a]) / max(mad_cos[col_a], 1e-6) over the n_v - 1 others of col_a |
| z_ba | float32 | statistic | the same scaled by col_b's median and MAD |
| rank_ba | int32 | order | position of col_a among the others of col_b (3.4.3), every row |
| mutual_rank | int32 | order | max(rank, rank_ba) |
| specificity | float32 | statistic | min(abs(z_gene), abs(z_ba)) |
| cos_half1, cos_half2 | float32 | statistic | cosines in the half-0 / half-1 spaces |
| min_abs_half_cos, max_abs_half_cos | float32 | statistic | min / max of abs(cos_half1), abs(cos_half2) |
| same_sign_halves | bool | statistic | sign(cos_half1) == sign(cos_half2) == sign(cos) != 0 |
| fdr | float32 | statistic | 3.4.4 |
| half_rule_code | int8 | statistic | 3.4.5 |
| n_lines_a, n_lines_b | int16 | flag_tally | lines not set in either core line flag for the token |
| lines_shared | int16 | flag_tally | lines counted for both |
| lines_jaccard | float32 | flag_record | lines_shared / union |
| lineage_p | float32 | flag_record | 3.4.6 |
| flag_ids | string | flag | `flags.ids_column` of the relations pair flags at the row |
| symbol_a, symbol_b (L) | string | label (gene, symbol) | legacy: validate, vault, query, html_map, explorer-export, checks; keys symbol (dictionary-encoded) |
| evidence (L) | string | statistic | legacy: vault, query, html_map, explorer-export; `"half_rule_code <code>"` for codes 0, 1, 2 (numbers only), `""` for code -1 (contract 7.2 exception (a): the e1e107c words were a verdict on the half cosines; OBJECTIVITY-8) |
| reproducible (L) | bool | statistic | legacy: as above; half_rule_code == 2 |
| lineage_pair (L) | bool | flag | legacy: vault, query, html_map, explorer-export, checks; final mask of pair_lines_restricted_jaccard_ge at the row |
| alert (L) | string | flag_text | legacy: validate, vault, query, html_map, explorer-export; `flags.render` of each flag set at the row, joined by "; "; "" when none (no sign character) |
Sidecar `relations/gene_relations_parts.json`. Not written (C2 of tables, 6.5): coords_known, same_chrom, distance_bp,
same_strand, locus, readthrough_risk, shared_gene_group, shared_pathway, string_score, known, both_annotated,
novel_candidate, read_sharing, read_sharing_risk (SPACE-60..67, -74..76; xref).

#### 3.5.2 `relations/genes.parquet` (new; rows G; keys `col`; order `col`)
col int32 key (gene); has_vector bool statistic; rep_col int32 key_ref (gene; the token whose values are copied, itself
when untied); of_n int32 statistic (n_v - 1, 0 without a vector); n_rows int32 statistic (rows written); n_tied_beyond
int32 tie (3.4.2); median_cos float32 statistic; mad_cos float32 statistic (the scaled MAD, before the floor); n_code_2,
n_code_1 int32 statistic (rows with half_rule_code 2 / 1).

#### 3.5.3 `relations/fdr_curve.csv` (rows 101; keys `t`; order `t` asc)
t float64 design (grid); pairs_agree int64 statistic; pairs_disagree int64 statistic; fdr float64 statistic. LF, UTF-8.

#### 3.5.4 `relations/info.json`
| key path | role | content |
|---|---|---|
| `dims.*`, `parameters.*`, `options.relations_top` | design | |
| `flag_thresholds.*.*` | flag | thresholds in effect |
| `population.n_tokens`, `n_with_vector`, `n_reps` | statistic | G, n_v, n_r (k of N) |
| `rows_total`, `pairs_total` | statistic | rows; distinct unordered pairs |
| `rows_by_half_rule_code.*`, `pairs_by_half_rule_code.*` | statistic | keys "-1", "0", "1", "2" |
| `rows_fdr_le_repro_fdr`, `share_rows_code_2` | statistic | counts; share (float64, not rounded) |
| `fdr_curve.n_tokens`, `fdr_curve.pairs` | statistic | tokens and pairs used |
| `lineage.n_lines`, `lineage.null_tokens`, `lineage.null_sampled`, `lineage.null_pairs`, `lineage.pairs_per_bin`, `lineage.share_abs_cos_ge_lineage_cos_per_bin` | flag_record | 3.4.6 |
| `flag_tallies.*.*` | flag_tally | rows and unordered pairs per relations flag id |
| `nonfinite.*.*.*`, `library.*`, `blocks_per_read`, `minutes`, `peak_rss_mb` | statistic / run_fact | 1.5 |
Not written: the units text, evidence text, reference, novel_assessed, novel_blocked_by, read_sharing (SPACE-78).

#### 3.5.5 `relations/README.md`, `relations/flags/`
`schema.readme("relations")`; stage definition: "relations: for each token with a vector, its partners by absolute
cosine in the embed space, with robust z, reverse rank, half-space cosines, a sign-concordance FDR and a half rule
code. Flags are in flag columns and in relations/flags/." Flag files from the registry (sparse record).

### 3.6 Memory, disk and `relations.need` (SPACE-81)
`ROW_BYTES = 44` (held per row through passes 2 and the flag pass: col_a, col_b, rank, rank_ba int32; cos, abs_cos,
z_gene, z_ba, h1, h2, fdr, specificity float32; code int8; padding), `ROW_DISK_BYTES = 75` (calibrated on the scale
fixture by the builder), rows = `n_v x min(top, n_v - 1)` with n_v = G (bound).
| phase | held (chunk 1) | REAL_DIMS, top 100 (GB) |
|---|---|---|
| 1 | U float64 `G * k * 8` (0.032); halves float32 `2 * G * k * 4` (0.032); tile results `GENE_BLOCK * G * (8 + 4 + 4 + 8)` (0.193: float64 C, float32 cos, abs, argsort int64); rows so far `rows * ROW_BYTES` (0.276); medians `G * 16` | 0.534 + runtime 0.10 |
| 2 | U, halves (0.064); rows (0.276); sorted rows of a block `GENE_BLOCK * G * 4` (0.032) | 0.372 + 0.10 |
| F (flag pass) | rows (0.276); E packed `G * 8` and masks `2 * L * G` (0.007); lineage columns `rows * 10` (0.063); null sorted abs cos `LINEAGE_NULL_MAX^2 / 2 * 4` (0.128); null block `GENE_BLOCK * LINEAGE_NULL_MAX * 12` (0.012); U (0.032) | 0.518 + 0.10 |
| W | rows (0.276); one row group `256 * top * 120` (0.003); flags column | 0.28 + 0.10 |
`need()` returns the peak phase's holds: at REAL_DIMS phase 1, `mem_gb = 0.08 + 0.634 = 0.71` GB. With `--relations-top
all` rows = G (G - 1) = 3.93e9, holds 173 GB: preflight refuses unless `--memory-gb` covers it (the synthetic and
scale fixtures run it).
Disk: gene_relations `rows * ROW_DISK_BYTES` = 0.47 GB (top 100); relations/genes.parquet `G * 40` = 0.003 GB;
fdr_curve.csv 4 KB; flag record at most `rows * 24` = 0.15 GB (bound; the set rows only); info.json, README.md 1 MB.
`tmp_bytes = {}`.

---------------------------------------------------------------------------------------------------------------------

## 4. Stage graph (`tahoemap/graph.py`, VERSION 8)

### 4.1 Interface
```python
CONTRACT = "2.0.0"
VERSION = 8
def run_stage(out: str, opts: argparse.Namespace) -> dict
def need(dims: common.Dims, opts: argparse.Namespace) -> common.Need
def select_edges(rows: pd.DataFrame, rep: np.ndarray) -> pd.DataFrame          # 4.4.1, pure
def communities(nodes: np.ndarray, edges: pd.DataFrame, U: np.ndarray) -> tuple[np.ndarray, np.ndarray]  # 4.4.2
def arms(U_members: np.ndarray, cols: np.ndarray) -> dict                         # 4.4.3, pure
def spread_layout(xy, groups, directions, sim, signed: bool) -> tuple[np.ndarray, dict]   # 4.4.6 (kept name)
def module_covariates(pooled, cov) -> dict                                       # 4.4.9 (kept name; numbers only)
def partner_preservation(rows, xy, node_of) -> dict                              # 4.4.11 (kept name)
def write_gmt(path, sets) -> None                                                # 4.5.7 (kept name)
def flag_modules(out: str, values: dict) -> dict     # FLAG_FUNCTION (5): module_covariate_abs_r_ge
```
No command-line option (e1e107c had none; `run(k_edges, resolution)` keywords become Params). `graph.capped` is
deleted (SPACE-98; a deprecated alias would carry a flag argument; no reader imports it).

### 4.2 Inputs (`graph.INPUTS`)
| key | path | use |
|---|---|---|
| unit | `embed/gene_unit.npy` | node vectors, arms, kNN, preservation |
| relations | `relations/gene_relations.parquet` columns col_a, col_b, rank, cos, abs_cos, half_rule_code (`common.read_rows`, row groups) | edges, preservation |
| keys | `atlas/effects/keys/{genes,dds,lines}.parquet` | reps, order, labels for label units |
| z | `tensor/DDL_z.npy`, `tensor/DDL_z_unscaled.npy`; `atlas/effects/DD_z.npy`, `DD_z_unscaled.npy` | module values |
| covariates | `atlas/effects/drugdoses.parquet` columns umi_per_cell_log2_vs_plate, genes_per_cell_log2_vs_plate, cells_log2_vs_plate, composition_shift_log2 (D rows, required; a missing column stops the stage naming it; SPACE-107) | module covariates |
| flags (flag pass only) | effects and tables flags of level dd (`flags.ids(level=("dd",))` of those stages); embed flags of level gene | flag tallies and flag columns |
Not read: `tables/drugdoses.parquet` (the covariates are core's), `atlas/effects/drugdose.csv` (no fallback),
`embed/included_cols.npy`, `embed/genes.parquet` evidence_flagged_only, `tables.dd_flags_of_record`.

### 4.3 Parameters (Params of stage graph; values of e1e107c unless stated)
| name | value | definition |
|---|---|---|
| `K_EDGES` | 15 | edges per node (plus ties at the cut) |
| `MIN_EDGE` | 0.3 | edge needs abs_cos >= MIN_EDGE |
| `ONE_HALF_EDGE` | 0.5 | half_rule_code 1 rows need abs_cos >= ONE_HALF_EDGE |
| `RESOLUTION` | 1.0 | Louvain resolution |
| `MIN_MODULE` | 5 | communities with >= MIN_MODULE tokens are modules |
| `MAX_MODULE` | 300 | communities with more tokens are split again |
| `LOOSE_COS` | 0.3 | communities with > 2 MIN_MODULE tokens and mean off-diagonal abs cos < LOOSE_COS are split again |
| `SPLIT_DEPTH` | 4 | refinement levels |
| `ARMS_OPPOSITE` | -0.2 | arms_opposite needs mean_cos_between_arms <= ARMS_OPPOSITE and n_minus >= MIN_MODULE |
| `K_LAYOUT` | 90 | neighbours per node for t-SNE |
| `TSNE_PERPLEXITY_MAX` | 30 | perplexity = max(2, min(30, (min neighbours per row - 2) / 3)) |
| `TSNE_ITER` | 1000 | t-SNE iterations |
| `TSNE_INIT_SD` | 1e-4 | standard deviation of each init axis |
| `SPREAD_LINK`, `SPREAD_GAP`, `SPREAD_FILL`, `SPREAD_FILL_ISLANDS`, `SPREAD_NEAR` | 3.0, 0.3, 0.4, 0.6, 5 | spread layouts (GI-07) |
| `N_MOD_DRUGS` | 8 | length of the top_dd lists of modules.parquet and of the legacy drugs_up / drugs_down |
| `N_SPREAD_DD` | 8 | drug-doses by abs module_pooled_z entering module_line_spread |
| `COV_PERM`, `COV_NULL_Q` | 200, 0.99 | covariate permutation null |
| `PRESERVE_TOP`, `PRESERVE_K` | 15, 50 | partner preservation |
| `NX_BYTES_PER_EDGE`, `NX_BYTES_PER_NODE`, `TSNE_BYTES_PER_NODE` | 600, 500, 10000 | memory model (4.6; the builder replaces them by values measured on the scale fixture) |
Deleted: `COV_MIN` (becomes the registry threshold `min_abs_r`), `COV_TEXT`, the covariate words and kinds,
`COLUMN_DOCS`, `FILE_DOCS` (deprecated aliases in `space_legacy`), the S-phase and G2M entries of `COVARIATES`
(SPACE-104, xref). `COVARIATES` = (("umi_per_cell", "umi_per_cell_log2_vs_plate"), ("genes_per_cell",
"genes_per_cell_log2_vs_plate"), ("cells", "cells_log2_vs_plate"), ("composition", "composition_shift_log2")); the
covariate axis index is the position in this tuple.

### 4.4 Algorithm
Nodes: `V` and reps `R` as relations (3.4); the graph has one node per rep in R (n_nodes = n_r), inserted in col order
(SPACE-85, -88, -89). A token in V that is not a rep takes every node value of its rep; a token outside V has no node
(NaN coordinates, community and module 0, arm_code 0) and carries `gene_space_row_zero`.

#### 4.4.1 Edges (SPACE-86, -87)
- Candidate rows of gene_relations: `abs_cos >= MIN_EDGE and (half_rule_code == 2 or (half_rule_code == 1 and abs_cos
  >= ONE_HALF_EDGE))`; only rows whose col_a is a rep.
- `b' = tie_rep(col_b)`; rows with `b' == col_a` dropped; for each (col_a, b') the first row in rank order kept.
- Per col_a: rows ordered by (abs_cos desc, b' asc) (stable); the first K_EDGES rows plus every further row with abs_cos
  equal to the K_EDGES-th (float32 equality); `info.json["edges_tied_at_cut"]` counts the extra rows.
- Undirected edge (min(col_a, b'), max(col_a, b')), first occurrence in (col_a, rank) order kept; weight abs_cos; cos,
  sign = sign(cos) (int8), half_rule_code of the kept row.

#### 4.4.2 Communities and refinement (SPACE-90, -91, -92)
- `networkx.Graph`, nodes added in col order, edges in (col_a, col_b) order; `louvain_communities(G, weight="weight",
  resolution=RESOLUTION, seed=label_free_seed("graph.louvain", 0) % 2**31)`.
- Refinement (e1e107c `_refine` rule): a community is split by Louvain on its own subgraph (seed
  `label_free_seed("graph.louvain", depth) % 2**31`) when its tokens > MAX_MODULE, or tokens > 2 MIN_MODULE and the mean
  off-diagonal abs cos of its member vectors < LOOSE_COS; at most SPLIT_DEPTH levels; kept whole when Louvain returns
  one part. Communities are processed in order of their smallest member col (a FIFO queue sorted by that key, not a
  LIFO stack), so the result does not depend on set iteration order (SPACE-N07).
- Token counts: a node counts the tokens of its tie group in V. Communities are numbered 1..nc by (tokens desc,
  smallest member col asc); `module = community` when tokens >= MIN_MODULE, else 0; modules are therefore 1..nm.
  Isolated nodes are communities of their own (Louvain returns them as singletons).

#### 4.4.3 Arms (SPACE-93, -94, -102)
Per module m with member tokens T (col order, tie members included): `M = gene_unit[T]` (float64); `vt0` = first right
singular vector of M (`numpy.linalg.svd`); `p = M vt0`. Orientation: p and vt0 are negated when `#(p > 0) < #(p < 0)`;
when the counts are equal, when `sum(p) < 0`; when that sum is 0, when p of the smallest-col member with p != 0 is
negative. `side_code = 1` where p >= 0, else -1 (every member, every module). `mean_cos(A, B)` = mean of the cosines
between members of A and B (off-diagonal when A = B; NaN with fewer than 2 values). `arms_opposite = n_minus >=
MIN_MODULE and mean_cos(plus, minus) <= ARMS_OPPOSITE`. `arm_code = side_code` when arms_opposite, else 1.
`axis_proj = p` (float32). `member_order` = position of the token within its arm (arm_code) by (abs(axis_proj) desc,
col asc), 1-based.

#### 4.4.4 Layout neighbours (GI-05)
For node blocks of GENE_BLOCK (tiles as 1.2): `C = U_nodes[block] @ U_nodes^T` (float64); nodal similarity S = abs(C),
signed S = C; self excluded by index; the `kk = min(K_LAYOUT, n_nodes - 1)` largest per row by (S desc, col asc)
(`keys.top_k`); distance `max(1 - S, 1e-6)`.

#### 4.4.5 t-SNE maps (SPACE-95, SPACE-117)
- init: the first two left singular vectors of `U_nodes - mean` (numpy.linalg.svd), each sign fixed so that its entry
  with the largest absolute value is positive (ties: smallest col), scaled to standard deviation TSNE_INIT_SD.
- `sklearn.manifold.TSNE(n_components=2, metric="precomputed", init=init, random_state=label_free_seed("graph.tsne",
  map_id) % 2**31, learning_rate="auto", perplexity=..., <iter argument>=TSNE_ITER, method="barnes_hut")` on the
  sparse kNN distance matrix (CSR, rows in node order); the iteration argument is `max_iter` when the installed version
  accepts it, else `n_iter` (recorded). map_id 0 = nodal (x, y), 1 = signed (xs, ys).
- Members of a tie group take their rep's coordinates (one position per tie group).

#### 4.4.6 Spread layouts (SPACE-96)
GI-07 kept with these orders: groups of the nodal map = modules in module number order; groups of the signed map =
(module, arm_code) pairs ordered by key `2 * module + (arm_code == -1)`; group directions nodal = vt0 of the module,
signed = normalised mean member unit vector; every argmax and nearest-neighbour choice breaks ties by the smaller group
number, then the smaller col; coincident centres get the direction angle `(7 a + 3 b)` radians with a, b the group
numbers. Nodes without a group are placed by the GI-07 rule among their SPREAD_NEAR nearest grouped nodes ((distance,
col) order). Stats per map (groups, mixing_tsne, mixing_spread, free_nodes, free_sim_tsne, free_sim_spread) go to
info.json without rounding.

#### 4.4.7 Degree
`degree[node]` = edges of the node; members copy it.

#### 4.4.8 Module values (SPACE-99, -103, -108, -109, -110)
For each module m (module order) and member tokens by arm: per block of GENE_BLOCK member cols (block order),
accumulate in float64 the sums and finite counts of DDL_z[cols] (D x L) and DD_z[:, cols] (D) per arm, and the same for
the unscaled inputs. Then
`module_line_z[m, d, l] = sum_plus / n_plus - sum_minus / n_minus` (arms_opposite modules) or `sum_plus / n_plus`
(single-armed: every member counted, arm_code 1), NaN where a count is 0; `module_pooled_z[m, d]` likewise from DD_z.
`module_line_spread[m, l]` = mean over the N_SPREAD_DD drug-doses with the largest `abs(module_pooled_z[m, :])`
(NaN excluded; ties by dd) of `abs(module_line_z[m, d, l])` (NaN values excluded; NaN when none).
`top_dd_up[m]` = the first N_MOD_DRUGS drug-doses by (module_pooled_z desc, dd asc) among finite values;
`top_dd_down[m]` by (module_pooled_z asc, dd asc); `n_dd_with_value[m]` = finite values; `top_dd_up_n_tied_beyond` /
`top_dd_down_n_tied_beyond` = drug-doses after the cut with the cut value. The full ranking is module_pooled_z itself.

#### 4.4.9 Module covariates (SPACE-97, -105, -106)
For covariate c (COVARIATES order) and module m: `sel` = drug-doses (dd order) with a finite covariate and a finite
module_pooled_z (every drug-dose; no flag selects); `r` = Pearson, `rho` = Spearman (`scipy.stats.rankdata`, average
ties) over sel (NaN with < 3 values or zero spread); `n_dd` = |sel|. Null per covariate: Z = module_pooled_z[:, sel_c]
centred per module (NaN -> 0), sel_c = drug-doses with a finite covariate; `COV_PERM` permutations of the centred
covariate drawn with `default_rng(label_free_seed("graph.covariates", |sel_c|, COV_PERM, c))` over the dd order; per
permutation the largest over modules of `abs(Z_m . x_perm) / max(|Z_m| |x|, 1e-12)`; `covariate_null_max_r[c]` = the
COV_NULL_Q quantile (`numpy.quantile`, linear).

#### 4.4.10 Flag pass (A3; `tahoemap.graph.flag_modules`)
After every numeric file is written: flag `module_covariate_abs_r_ge` from r, rho (threshold `min_abs_r`); flag-role
columns of modules.parquet (`top_dd_up_n_flagged`, `top_dd_down_n_flagged`: drug-doses of the lists with any
effects or tables dd flag set) and of nodes.parquet (`flag_ids`: embed gene flags of the token).

#### 4.4.11 Partner preservation (SPACE-112)
Rows of gene_relations with rank <= PRESERVE_TOP whose two tokens have nodes and different reps (rows within one tie
group are counted in `rows_same_node` and left out). Per layout (x,y; xs,ys; xm,ym; xsm,ysm): for the token's node, the
`kk = min(PRESERVE_K, n_nodes - 1)` nearest other nodes (`scipy.spatial.cKDTree.query` with k = kk + 1 + ties, self
removed by index, all nodes at the kk-th distance included); share = rows whose partner's node is in that set;
`rows_tied_at_cut` counted; chance = kk / (n_nodes - 1).

### 4.5 Outputs (FileSpecs, stage graph)

#### 4.5.1 `graph/nodes.parquet` (rows G; keys `col`; order `col`)
| column | dtype | role | definition |
|---|---|---|---|
| col | int32 | key (gene) | token |
| node_col | int32 | key_ref (gene) | rep col whose node the token shares; null when the token has no vector (nullable) |
| community | int32 | statistic | community number (4.4.2); 0 without a node |
| module | int32 | statistic | community number when tokens >= MIN_MODULE, else 0 |
| side_code | int8 | statistic | 1 / -1 by the sign of axis_proj (modules only; 0 elsewhere) |
| arm_code | int8 | statistic | side_code when arms_opposite, else 1 (modules); 0 elsewhere |
| axis_proj | float32 | statistic | projection on the module's first right singular vector (NaN outside modules) |
| member_order | int32 | order | 1-based position in the arm by (abs axis_proj desc, col asc); 0 outside modules |
| x, y | float32 | statistic | t-SNE nodal map (distance 1 - abs cos) |
| xs, ys | float32 | statistic | t-SNE signed map (distance 1 - cos) |
| xm, ym, xsm, ysm | float32 | statistic | spread layouts of the two maps |
| degree | int32 | statistic | edges of the node |
| flag_ids | string | flag | `flags.ids_column` of the embed gene flags and core's `no_reads_in_source` at the token |
| symbol (L) | string | label (gene, symbol) | legacy: validate, vault, query, html_map, explorer-export, checks |
| arm (L) | string | statistic | legacy: validate, vault, query, html_map, explorer-export, checks; "+" for arm_code 1, "-" for -1, "" for 0 |
Rows of tokens without a node: NaN coordinates (D5: every token is a row).

#### 4.5.2 `graph/edges.parquet` (keys (`col_a`, `col_b`); order `col_a`, `col_b`; pairs `PairRule("col_a", "col_b")`)
col_a int32 key_ref (gene; the smaller rep col); col_b int32 key_ref (gene); cos float32 statistic; abs_cos float32
statistic; sign int8 statistic (sign of cos); half_rule_code int8 statistic. rows "".

#### 4.5.3 `graph/communities.parquet` (rows nc; keys `community`; order `community`)
community int32 key (community); n_tokens int32 statistic; n_nodes int32 statistic; smallest_col
int32 key_ref (gene); depth int8 statistic (refinement level that formed it); module int32 statistic (= community or 0).

#### 4.5.4 `graph/modules.parquet` (rows nm; keys `module`; order `module`; entity `module`)
| column | dtype | role | definition |
|---|---|---|---|
| module | int32 | key (module) | module number |
| n_genes | int32 | statistic | member tokens |
| n_nodes | int32 | statistic | member nodes |
| n_plus, n_minus | int32 | statistic | members with side_code 1 / -1 |
| x, y, xs, ys | float32 | statistic | mean member coordinates (tokens) |
| mean_cos_within_plus, mean_cos_within_minus, mean_cos_between_arms | float32 | statistic | 4.4.3 |
| arms_opposite | bool | statistic | 4.4.3 rule |
| top_dd_up, top_dd_down | list<int32> | key_ref (dd) | 4.4.8 |
| top_dd_up_z, top_dd_down_z | list<float32> | statistic | module_pooled_z at those drug-doses |
| n_dd_with_value | int32 | statistic | finite module_pooled_z (k of N with D) |
| top_dd_up_n_tied_beyond, top_dd_down_n_tied_beyond | int32 | tie | 4.4.8 |
| cov_<c>_r, cov_<c>_rho (c in umi_per_cell, genes_per_cell, cells, composition) | float32 | statistic | 4.4.9 |
| cov_<c>_n_dd | int32 | statistic | drug-doses used |
| top_dd_up_n_flagged, top_dd_down_n_flagged | int32 | flag_tally | 4.4.10 |
| flag_ids | string | flag | `flags.ids_column` of the module flags, a two-axis flag counted as set when set at any covariate |
| n_covariates_flagged | int8 | flag_tally | covariates at which module_covariate_abs_r_ge is set |
| top_plus, top_minus (L) | string | label (gene, symbol; key_list "; ") | legacy: validate, vault, html_map, explorer-export; symbols of the first 15 members of each arm by member_order, no marks |
| drugs_up, drugs_down (L) | string | label (dd, "*"; key_list "; ") | legacy: vault, html_map, query, explorer-export; "<drug> <dose> µM (<z:+.1f>)" for top_dd_up / top_dd_down, no flag text |
| responsive_lines (L) | string | label (line, cell_name; key_list "; ") | legacy: vault, html_map, explorer-export; cell names of the 8 lines with the largest module_line_spread (ties by line) |
Not written: covariate_tag, covariate_kinds (SPACE-105), cov_S_PHASE_*, cov_G2M_PHASE_* (SPACE-104, xref).

#### 4.5.5 Arrays
| file | axes | dtype | role | definition |
|---|---|---|---|---|
| `graph/module_line_z.npy` | module, dd, line | float32 | value | 4.4.8 |
| `graph/module_line_z_unscaled.npy` | module, dd, line | float32 | twin (module_line_z) | from DDL_z_unscaled |
| `graph/module_pooled_z.npy` | module, dd | float32 | value | 4.4.8 |
| `graph/module_pooled_z_unscaled.npy` | module, dd | float32 | twin (module_pooled_z) | from DD_z_unscaled |
| `graph/module_line_spread.npy` | module, line | float32 | statistic | 4.4.8 |
| `graph/module_scores.npy` (L) | module, dd, line | float16 | value | legacy: explorer-export, html_map; float16 of module_line_z (until explorer-export converts) |

#### 4.5.6 `graph/info.json`
dims, parameters, flag_thresholds (flag), counts (statistic: n_tokens, n_tokens_with_node, n_nodes, n_communities,
n_modules, n_tokens_in_modules, modules_split, edges, edges_tied_at_cut), spread.<map>.* (statistic),
covariate_null_max_r.<c> (statistic), covariates.<c>.n_dd (statistic), partner_preservation.<layout>.{share, chance,
rows, rows_same_node, rows_tied_at_cut} (statistic), gmt.sets (statistic), flag_tallies (flag_tally), library.*,
tsne_argument, tsne_method, minutes, peak_rss_mb (run_fact). No rule text, words or kinds (SPACE-114).

#### 4.5.7 `graph/modules.gmt` (kind gmt; text_rule "labels and numbers")
One line per module and arm with members: `module <m> +` / `module <m> -`, tab, `graph module <m>, arm <+|->: <n>
tokens ordered by abs axis_proj`, tab-separated symbols in member_order. Written with `common.write_text` (atomic,
LF). The symbols are labels (A5 scan: label spans).

#### 4.5.8 `graph/README.md`, `graph/flags/`
`schema.readme("graph")`; stage definition: "graph: an edge graph of tokens from relations rows, Louvain communities,
module arms, t-SNE and spread layouts, and per-module mean per-line z over every drug-dose and line."

### 4.6 Memory, disk and `graph.need` (SPACE-108; lesson: tables of data-dependent size get a bound)
| phase | held (chunk 1) | REAL_DIMS (GB) |
|---|---|---|
| E (edges) | relations columns `rows * 21` (0.132); U `G * k * 4` (0.016) | 0.148 + runtime 0.10 |
| L (Louvain) | graph `G * K_EDGES * NX_BYTES_PER_EDGE + G * NX_BYTES_PER_NODE` (0.596); U (0.016); rows for preservation `G * PRESERVE_TOP * 8` (0.008) | 0.620 + 0.10 |
| T (t-SNE) | `G * TSNE_BYTES_PER_NODE` (0.627); kNN `G * K_LAYOUT * 20` (0.113); U (0.016) | 0.756 + 0.10 |
| M (module values) | per-module accumulators `4 * D * L * 8 * 2` (0.007); member block `GENE_BLOCK * D * L * 4 * 2` (0.058); one output row (0.001) | 0.066 + 0.10 |
`mem_gb` at REAL_DIMS = 0.08 + 0.856 = 0.94 GB (phase T).
Disk: module arrays depend on nm. `disk_bytes` uses `NM_DESIGN = 1000` (design estimate, stated in notes):
module_line_z and twin `2 * NM * D * L * 4` = 0.453 GB, legacy module_scores `NM * D * L * 2` = 0.113 GB, pooled
arrays 0.009 GB, spread 0.0002 GB, nodes `G * 64` = 0.004 GB, edges `G * K_EDGES * 14` = 0.013 GB, modules.parquet,
communities, gmt, info 0.01 GB: total 0.60 GB. `disk_bound` (contract change CS2) uses `nm_max = floor(G /
MIN_MODULE)` = 12,542: module arrays 7.12 GB. After the communities are known the stage computes the exact module array
bytes, checks `common.free_disk_bytes` and stops before writing when it is short (message with both numbers).
`tmp_bytes = {}`.

---------------------------------------------------------------------------------------------------------------------

## 5. Flags: `tahoemap/data/flags/space.json` (part "space")

Every flag is computed by a FLAG_FUNCTION after the numeric outputs of its stage are written, written with
`flags.write`, and enters no number (A3). Thresholds are read with `flags.threshold` only inside these functions; no
space module defines a constant named like a threshold (`MAX_SHARE`, `MIN_JACCARD`, `MIN_ABS_R`). Templates hold
numbers and threshold names only. `docs/flags/space.md` = `flags.doc_markdown("space")`.

```json
{"part": "space", "flags": [
 {"id": "gene_space_row_zero",
  "level": ["gene"], "stage": "embed", "source": "numeric",
  "function": "tahoemap.embed.flag_genes",
  "rule": "vector_norm == 0",
  "definition": "the token's projection on the embed space is the zero vector: every standardised value of its row is 0 (no finite per-line z, or a constant row equal to its mean)",
  "inputs": ["embed/genes.parquet:vector_norm", "embed/genes.parquet:n_finite_contexts"],
  "thresholds": {},
  "fields": {"n_finite_contexts": {"dtype": "int32", "definition": "contexts with a finite per-line z"}},
  "template": "projection norm 0; {n_finite_contexts} contexts with a finite per-line z"},
 {"id": "gene_calls_only_at_flagged_dd",
  "level": ["gene"], "stage": "embed", "source": "numeric",
  "function": "tahoemap.embed.flag_genes",
  "rule": "n_sig_drugdoses + n_dd_line_evidence > 0 and n_sig_dd_flagged == n_sig_drugdoses and n_line_dd_flagged == n_dd_line_evidence",
  "definition": "every drug-dose at which the token is called (DD_call != 0), and every drug-dose giving it line evidence, carries at least one flag of stage effects or tables at level dd or (dd, gene)",
  "inputs": ["atlas/effects/DD_call.npy", "tensor/DDL_z.npy", "embed/genes.parquet:n_sig_drugdoses"],
  "thresholds": {},
  "fields": {"n_sig_drugdoses": {"dtype": "int32", "definition": "drug-doses with DD_call != 0"},
             "n_sig_dd_flagged": {"dtype": "int32", "definition": "of those, drug-doses with an effects or tables flag at level dd or (dd, gene)"},
             "n_dd_line_evidence": {"dtype": "int32", "definition": "drug-doses with >= 2 lines at abs per-line z >= line_z"},
             "n_line_dd_flagged": {"dtype": "int32", "definition": "of those, drug-doses with an effects or tables flag at level dd or (dd, gene)"}},
  "template": "{n_sig_dd_flagged} of {n_sig_drugdoses} called drug-doses and {n_line_dd_flagged} of {n_dd_line_evidence} line-evidence drug-doses carry an effects or tables flag"},
 {"id": "pair_lines_restricted_jaccard_ge",
  "level": ["gene", "gene_b"], "stage": "relations", "source": "numeric",
  "function": "tahoemap.relations.flag_pairs",
  "rule": "n_lines_a <= floor({max_share} * n_lines + 1e-9) and n_lines_b <= floor({max_share} * n_lines + 1e-9) and lines_jaccard >= {min_jaccard}",
  "definition": "both tokens of a relations row are counted in at most max_share of the lines (lines not set in line_cpm_lt_frac_median_line nor line_cpm_lt_frac_pooled_cpm) and the Jaccard index of their line sets is at least min_jaccard; evaluated at the rows of relations/gene_relations.parquet",
  "inputs": ["atlas/effects/flags/line_cpm_lt_frac_median_line.npy", "tensor/flags/line_cpm_lt_frac_pooled_cpm.npy", "relations/gene_relations.parquet:abs_cos"],
  "thresholds": {"max_share": {"value": 0.6, "option": null, "unit": "share of lines", "definition": "largest share of lines counted for each token"},
                 "min_jaccard": {"value": 0.5, "option": null, "unit": "Jaccard index", "definition": "smallest Jaccard index of the two line sets"}},
  "fields": {"n_lines_a": {"dtype": "int16", "definition": "lines counted for the first token"},
             "n_lines_b": {"dtype": "int16", "definition": "lines counted for the second token"},
             "lines_shared": {"dtype": "int16", "definition": "lines counted for both"},
             "lines_jaccard": {"dtype": "float32", "definition": "lines_shared / lines counted for either"},
             "lineage_p": {"dtype": "float32", "definition": "(1 + null pairs of the Jaccard bin with abs cos >= the row's abs cos - 1e-6) / (1 + null pairs of the bin)"},
             "n_lines": {"dtype": "int16", "definition": "lines L"}},
  "template": "lines {n_lines_a} and {n_lines_b} of {n_lines}, {lines_shared} shared, Jaccard {lines_jaccard:.2f}, lineage_p {lineage_p:.3g}; flag rule share <= {max_share}, Jaccard >= {min_jaccard}"},
 {"id": "module_covariate_abs_r_ge",
  "level": ["module", "covariate"], "stage": "graph", "source": "numeric",
  "function": "tahoemap.graph.flag_modules",
  "rule": "min(abs(r), abs(rho)) >= {min_abs_r}",
  "definition": "the module's pooled z over drug-doses has Pearson r and Spearman rho with the covariate both at least min_abs_r in absolute value (NaN: not set); covariates in graph.COVARIATES order",
  "inputs": ["graph/modules.parquet:cov_umi_per_cell_r", "graph/modules.parquet:cov_umi_per_cell_rho"],
  "thresholds": {"min_abs_r": {"value": 0.3, "option": null, "unit": "correlation", "definition": "smallest absolute r and rho"}},
  "fields": {"r": {"dtype": "float32", "definition": "Pearson r over the drug-doses used"},
             "rho": {"dtype": "float32", "definition": "Spearman rank correlation over the drug-doses used"},
             "n_dd": {"dtype": "int32", "definition": "drug-doses with a finite covariate and a finite module pooled z"},
             "covariate_index": {"dtype": "int8", "definition": "position in graph.COVARIATES"}},
  "template": "covariate {covariate_index}: r {r:+.2f}, rank r {rho:+.2f} over {n_dd} drug-doses; flag rule min(abs r, abs rho) >= {min_abs_r}"}
]}
```
Storage (contract 4.4): `embed/flags/gene_space_row_zero.npy` (G), `embed/flags/gene_space_row_zero_record.parquet`
(col, n_finite_contexts), the same for `gene_calls_only_at_flagged_dd`; `relations/flags/
pair_lines_restricted_jaccard_ge_record.parquet` only (sparse: G x G > 268,435,456; key columns `col`, `gene_b`
per tables C4); `graph/flags/module_covariate_abs_r_ge.npy` (nm x 4) and its record (module, covariate, fields).
The covariate names are not in the template (labels never glued to words); surfaces name the covariate from
`graph.COVARIATES[covariate_index]`, a design list.

Flags read (not written) by the space stages: effects and tables flags of level dd and (dd, gene) (embed flag pass,
graph flag pass), `line_cpm_lt_frac_median_line`, `line_cpm_lt_frac_pooled_cpm` (relations flag pass),
`no_reads_in_source` (embed: copied into the `flag_ids` column of `embed/genes.parquet` through `flags.ids_column`). The
e1e107c tokens UNTRUSTED / ALERT and `tables.dd_flags_of_record` are not read (SPACE-05, -06).

---------------------------------------------------------------------------------------------------------------------

## 6. Schema part, legacy units, deprecated names, requests

### 6.1 `tahoemap/schema_parts/space.py`
```python
PACKAGE = "space"
AXES = (Axis("dim", "", "K", "embedding component index 0..k-1 of the full space"),
        Axis("dim_half", "", "", "component index of a half space (k_half components)"),
        Axis("dim_broad", "", "", "component index of the broad-component SVD (k_broad components)"),
        Axis("context", "context", "D*L", "drug-dose x line context, index j = dd * L + line"),
        Axis("gene_b", "gene", "G", "second token of an ordered token pair"),
        Axis("module", "module", "", "graph module number 1..nm (row m-1)"),
        Axis("covariate", "", "4", "position in graph.COVARIATES"),
        Axis("fit_gene", "", "", "position in embed/included_cols.npy (legacy arrays of the fit tokens)"))
ENTITIES = (Entity("context", "embed/contexts.parquet", "j", "context_tie_group", (), "space"),
            Entity("module", "graph/modules.parquet", "module", None, (), "space"),
            Entity("component", "embed/components.parquet", "component", None, (), "space"),
            Entity("community", "graph/communities.parquet", "community", None, (), "space"))
FILESPECS = (...)        # every file of 2.5, 3.5, 4.5 (legacy units included, marked "legacy: <readers>")
OPTIONS = (Option(("--dims",), "dims", {"type": int, "default": 64}, result=("embed",), recorded=("embed",)),
           Option(("--min-active",), "min_active", {"type": int, "default": 10}, result=("embed",), recorded=("embed",)),
           Option(("--min-responsive",), "min_responsive", {"type": int, "default": 5}, result=("embed",), recorded=("embed",)),
           Option(("--space-uncorrected",), "space_uncorrected", {"action": "store_true"}, result=("embed",), recorded=("embed",)),
           Option(("--relations-top",), "relations_top", {"type": str, "default": "100"}, result=("relations",), recorded=("relations",)))
PARAMS = (...)           # every constant of 2.3, 3.3, 4.3 (stage, module, attr, definition, unit)
LABEL_RULES = ()
LEGACY_MODULES = ("tahoemap.space_legacy",)
COMMANDS = ()
```
The axis `dim` sizes the arrays of the full space and needs `dims_of(out).K` = k in force (CS4). Arrays of the
with_broad and refit spaces use `dim` too (same k by construction: k = min(dims, n_rows - 1, n_cols - 1) is equal for
the same fit set). Every FileSpec row count is a Dims expression ("G", "D", "DR", "L", "D*L", "D*(D-1)") or "".

### 6.2 Options in cli (contract 2.7)
The part OPTIONS replace cli's `--dims`, `--min-active`, `--min-responsive` (same flags, dests, defaults); the
e1e107c `RESULT_OPTIONS["embed"]` entry is replaced by the part's `result`/`recorded`. Changing an option clears the
stamps from its result stage on (cli). CORE-127 is decided here: the counts stay options (a numeric fit-set rule); they
choose the fit set only, never which tokens, contexts or drug-doses get values (k of N in embed/info.json).

### 6.3 Deprecated names (contract 3.7, tables C1 and C5): `tahoemap/space_legacy.py`
Each converted module defines `DEPRECATED = {name: "<package whose landing ends the need>"}` (contract 3.7 format)
and a module-level `__getattr__(name)` that returns `getattr(space_legacy, name)` for those names and raises
AttributeError otherwise. The converted modules hold no other copy of these names.
| module | name | served value | importers | DEPRECATED value |
|---|---|---|---|---|
| embed | `capped(order, ok, n)` | the e1e107c function (cut with a mask argument) | validate.py:81 | validate-genotype |
| embed | `COLUMN_DOCS` | e1e107c dict with the entries of the units of 6.5 removed | explorer.py:2525 | explorer-export |
| relations | `expressed_mask`, `read_sharing_pairs`, `read_sharing_source` | e1e107c functions (unchanged) | validate.py:1238 | validate-genotype |
| relations | `SAME_SIGN`, `SAME_SIGN_NOTE` | e1e107c strings, the real-data share removed from SAME_SIGN_NOTE | query.py:105, vault.py:139 | lookups |
| relations | `NOVEL_COS`, `NOVEL_FDR` | 0.5, 0.05 | vault.py:139 | vault |
| relations | `UNITS`, `COLUMN_DOCS` | e1e107c texts with the words of `BANNED_WORDS` removed | explorer.py:2525 | explorer-export |
| graph | `COLUMN_DOCS`, `FILE_DOCS` | as e1e107c with the entries of the units of 6.5 removed | explorer.py:2525 | explorer-export |
Kept as real module constants (Params, read by legacy modules too): `relations.TOP`, `REPRO_MIN`, `REPRO_FDR`,
`ONE_HALF` (query.py:2612, explorer.py:2641, vault.py:139), `graph.ARMS_OPPOSITE`, `graph.MIN_MODULE` (vault.py:136),
the three `VERSION`s. `space_legacy` has no `CONTRACT`, is listed in `LEGACY_MODULES` (scanned as legacy) and is
deleted by `space--final` (round 9) when no importer remains. The A5 scan of string constants must not read the
`DEPRECATED` keys as text (`NOVEL_COS` matches `novel\w*`): contract change CS7.

### 6.4 Legacy units (contract 7.2): readers and removal
Every unit marked (L) in 2.5, 3.5, 4.5 carries `legacy: <readers>` in its definition; the readers are verified by the
land pipeline. `space--final` (round 9) removes each unit whose readers have converted, plus `space_legacy.py`.
| unit | readers (package) |
|---|---|
| embed/genes.parquet label, included, n_sig_drugdoses_clean, line_evidence_clean, evidence_flagged_only | map, lookups, vault, validate-genotype, explorer-export |
| embed/contexts.parquet drug, dose, cell_line_id, cell_name | explorer-export |
| embed/drugdoses.parquet drug, dose, conc, flags, active_context | vault, lookups, explorer-export |
| embed/drugs.parquet drug, dose, dd, n_sig_genes, flags | lookups, explorer-export |
| embed/drug_similarity.parquet drug, dose, other_drug, other_dose, other_flags | vault, lookups, explorer-export |
| embed/components.parquet label lists | map, explorer-export |
| embed/broad_components.csv | explorer-export, harness checks |
| embed/included_cols.npy, gene_row_mean.npy, gene_row_scale.npy | validate-genotype, map, lookups, explorer-export |
| relations/gene_relations.parquet symbol_a, symbol_b, evidence, reproducible, lineage_pair, alert | validate-genotype, vault, lookups, map, explorer-export, harness checks |
| graph/nodes.parquet symbol, arm | validate-genotype, vault, lookups, map, explorer-export, harness checks |
| graph/modules.parquet top_plus, top_minus, drugs_up, drugs_down, responsive_lines | validate-genotype, vault, lookups, map, explorer-export |
| graph/module_scores.npy (float16) | explorer-export, map |

### 6.5 e1e107c units not written (tables C2: they would break A1, A2 or A5)
embed/genes.parquet noise_rna (name rule); embed/drugdoses.parquet fit_status (banned words), resembles_class,
resembles_n, resembles_drugdoses, resembles_note (annotations); embed/drugs.parquet trusted, alert, moa_fine, targets,
salt_form_alert; embed/drug_similarity.parquet same_salt_base, other_moa_fine, other_classes; relations columns
coords_known, same_chrom, distance_bp, same_strand, locus, readthrough_risk, shared_gene_group, shared_pathway,
string_score, known, both_annotated, novel_candidate, read_sharing, read_sharing_risk; graph/modules.parquet
covariate_tag, covariate_kinds, cov_S_PHASE_lfc_*, cov_G2M_PHASE_lfc_*. Readers that use them (verified in 9.3): validate
(`novel_candidate`, `alert`) checks presence before use; vault, html_map, query and the explorer read them with
`.get` or column-presence checks at e1e107c, or are listed in the standing request below.

### 6.6 Requests
- Standing final request `plan/requests/space--final.md` (written by this package at landing): after vault, map,
  lookups, explorer-export and validate-genotype land, delete `tahoemap/space_legacy.py`, the `DEPRECATED` entries and
  the legacy units of 6.4.
- To xref (round 5, reference-xref): the units of 6.5 that come from annotations or name rules (salt-form, classes,
  genomic, gene sets, STRING, read sharing, noise RNA, S/G2M covariates, resembles note); the space files give keys and
  numbers only (cosines in relations, pooled z in graph, drug_similarity cosines).
- No request to core or tables: every input of 2.2 is in their specs (9.1).

---------------------------------------------------------------------------------------------------------------------

## 7. Analysis description (the new `docs/vector-space-and-nodal-map.md`)

The doc is rewritten from this section (title "# The vector space, gene relations and the gene graph"). It states
what is computed, from which inputs, and that every rule applies to every token, drug-dose, context and line in the
same way. It holds no drug, gene or line name, no real-data result and no word of `common.BANNED_WORDS`; numbers it
quotes are Params read through `schema.parameters_record` when the doc is generated or checked
(`test_relations_rules::doc_numbers`). Sections and their content:

0. **Removed texts** (requests `map--1` and `validate-genotype--4` folded in as spec input, FEASIBILITY-9): the e1e107c
   section on arrows on maps (lines 238-261; REVIEW-DATA-DOCS-343) is not carried over; the two paragraphs naming
   modules by compiled sets and the class-check paragraph (REVIEW-DATA-DOCS-333, -336, -339) are replaced by the
   sentence "modules are named M<id>; list overlaps are xref columns of validation/modules.csv" and a link to
   `docs/validation.md`.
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
15. **Versions.** embed 7 (6 for this conversion, 7 for SVD_ITER 24: request space--9), relations 6, graph 8;
    the e1e107c history (embed 1-5, relations 1-5, graph 1-7) is summarised as a list of the rule changes, moved here from the module comments (SPACE-83).

The e1e107c sections "What this looks like on planted data / on the real data", "Partners: how far to trust each
relation", "Cell lines, drugs and 'where'", "Arrows on the maps" and "Limits" are removed (REVIEW-DATA-DOCS-330..345);
the planted-data expectations live in `tests/test_relations_rules.py`.

---------------------------------------------------------------------------------------------------------------------

## 8. Tests and acceptance

### 8.1 `tests/test_relations_rules.py` (rewritten; `TEST = {"package": "space", "kind": "unit", "required": "land"}` for the toy checks, with an output part run on the land pipeline's output)
Unit checks on toy arrays (no run; seeds from `keys.label_free_seed`):
- `krylov_svd_exact`: on a 300 x 200 matrix of rank 12 plus noise, `krylov_svd(k=10)` singular values within 1e-8
  relative of `numpy.linalg.svd`; U, V orthonormal to 1e-10; sign rule holds; the same call twice is bit-identical.
- `block_invariance`: the operator products and the SVD with read sizes 1, 7 and all blocks are bit-identical
  (GENE_BLOCK fixed, 1.2).
- `fit_set_rule`: toy hits and counts give the documented fit sets, including `fit_set_rule == "all_dd"` when fewer
  than FIT_MIN_DD drug-doses pass; flags given to the toy change nothing (CORE-127, SPACE-04, -05, -08).
- `standardise`: mu, sd, floor and sc equal the formulas; a constant row and an all-NaN row give a zero row.
- `projection_identity`: for fit tokens `gvec == U S` within 1e-6 relative; a non-fit token gets `x V`; context
  vectors of fit contexts equal V rows within 1e-6 relative (SPACE-09, -16, -34).
- `broad_rule`: a planted broad component followed by > BROAD_MIN rows is removed; the with_broad space equals the
  space fitted without removal; the saved loadings reconstruct the removed part (SPACE-18, -19).
- `similarity_rule`: Gram accumulation by gene blocks equals the direct cosine of the D x G signature (toy sizes);
  every ordered pair present; ties marked in `rank_tie_group`; NaN rows last (SPACE-30..34).
- `partners_median_without_self`: median and MAD over the n - 1 others (the self value is not in the sample)
  (SPACE-55).
- `partner_ties`: 5 partners tied at the 3rd place with top = 3: 3 rows, `n_tied_beyond = 3`, one rank_tie_group;
  order by col (SPACE-54).
- `rank_ba_every_row`: rank_ba, z_ba equal a brute-force computation for every row, including rows outside the
  partner's first N (SPACE-59).
- `half_rule_code`: each code from constructed half cosines; NaN half gives -1 (SPACE-57).
- `fdr_curve`: the curve of a toy equals the formula; monotone non-increasing; 101 rows (SPACE-58).
- `lineage_rule`: n_lines, shared, Jaccard, the null bins over [0, 1] (every bin reachable) and lineage_p equal
  brute force; a sample in col order with the label-free seed; relabelled tokens give the same values (SPACE-69..71).
- `edge_rule`: K_EDGES with 2 rows tied at the cut keeps both; code 1 rows below ONE_HALF_EDGE dropped; member rows
  mapped to reps (SPACE-86, -87).
- `arm_tie_rule`: equal counts with sum(p) < 0 flips; a module of members in reversed col order gives the same arms
  (SPACE-94).
- `module_numbering`: equal-size communities numbered by smallest member col; communities under MIN_MODULE keep their
  community number with module 0 (SPACE-91, -92).
- `representatives`: identical-data tokens share vectors, partner rows (mapped), nodes and coordinates (SPACE-89).
- `covariates`: r, rho over every drug-dose with values; the null over the dd order with the label-free seed; a flag
  set or blank changes no r (SPACE-97, -106).
- `preservation_self_by_index`: a token with a duplicate position counts its partner (self removed by index; ties at
  the cut included) (SPACE-112).
- `registry_part`: space.json entries valid; thresholds read only in the three flag functions; no module constant
  named `MAX_SHARE`, `MIN_JACCARD`, `MIN_ABS_R` (TESTS-49 rule).
- `legacy_units`: the legacy strings (evidence, drugs_up, top_plus, arm) equal their definitions from the new columns
  (`evidence` = `"half_rule_code <code>"` or `""`).
- `pair_cos_equals_table` (3.1).
- `no_vault_filter_expectation` (request `vault--1` folded in; TESTS-94): no check of this file expects the e1e107c
  "the vault filters" behaviour.
- `doc_numbers`: every number the doc quotes equals the Param it names (section 7).
Output checks (on the land pipeline output; planted sets from the generator's truth file by keys, never by symbol
prefix; TESTS-36):
- `every_token`: embed/genes, relations/genes, graph/nodes have G rows; gene_vectors, gene_unit (finite where
  vector_norm > 0), context_vectors (D*L rows), drugdoses (D), drugs (DR) complete; zero-vector tokens are exactly the
  set rows of `gene_space_row_zero`; no zero-read token is in the fit set (2.4.2). (amend-r4, request space--1: the
  clause "every zero-read token is among them" is dropped; core writes the z of zero-read tokens as computed, CORE-63,
  so their projections are written as computed and counted.)
- `planted_modules`: each planted set of >= 8 tokens other than COMPOSITION and the one-drug-dose sets has mean
  within-set cosine >= 0.35 (TESTS-38: the one-dose set reported, not judged).
- `random_pairs_flat`: 3,000 random token pairs from `label_free_seed("space.test_random", G)`: abs mean cosine < 0.05
  (TESTS-39).
- `opposite_vectors`: planted opposite sets have cross-set mean cosine <= -0.4.
- `planted_partners`: for the planted NRF2 core token, at least 5 of its 10 first positive partners are planted NRF2
  tokens (keys from the truth file).
- `null_tokens_quiet`: rows with fdr <= 0.05 and abs_cos >= 0.5 between two un-planted tokens (truth keys) are at most
  10 % of such rows (warn above).
- `opposite_arms`: each planted opposite pair has one module and opposite arm_code.
- `maps_differ`: nodal map mixing >= 0.5 and signed map mixing <= 0.1 for the opposite pairs (validate.map_mixing
  rule copied into the test).
- `spread_layouts`: on both maps the spread layouts lower the mixing of modules (module 0 left out; TESTS-42).
- `similarity_every_pair`: D (D - 1) rows; per dd ranks 1..D-1 in cos_pooled order (NaN last) with ties marked;
  `cos_pooled_all` finite where the signature norm is nonzero; no salt, class or resemblance column (TESTS-70..73,
  TESTS-147, TESTS-148).
- `lineage_planted`: the planted lineage-restricted tokens' rows have `n_lines_a == n_lines_b == |planted lines|`,
  Jaccard 1, the pair flag set and finite lineage_p; rows of their broad twin have no pair flag; the info.json tally
  equals the record rows (TESTS-68).
- `count_units`: info.json rows_total = rows; pairs_total = distinct unordered pairs; rows_by_half_rule_code sums to
  rows_total; no "novel", "known", read-sharing or text key (TESTS-69).
- `module_dd_lists`: top_dd_up / top_dd_down are dd keys in module_pooled_z order with ties by dd; the planted
  neighbouring-well copy drug-dose, when in a list, carries its flag only in `top_dd_*_n_flagged` and in the tables
  flag files, never in a label string (TESTS-54, TESTS-150).
- `graph_tables`: cov_<c>_r / rho for the 4 covariates; covariate_null_max_r in info.json; partner preservation for
  4 layouts in [0, 1]; modules.gmt sets = modules x arms with members; the three VERSIONs (TESTS-74).
- `identical_tokens_one_position`: the planted identical-data tokens share node_col, coordinates and module.
- `balanced_arms`: the planted balanced module has n_plus == n_minus and the documented orientation.
- `relations_top_all` (pipeline part, fixture only): with `--relations-top all` every ordered pair of V is a row
  and the first 100 rows per token equal the default run's rows.

### 8.2 Acceptance commands and expected results
1. `python3 tests/test_contract.py --static`: no FAIL; embed, relations, graph converted (CONTRACT 2.0.0);
   `space_legacy.py` LEGACY; the space registry part valid; `docs/flags/space.md` equals `flags.doc_markdown("space")`;
   `imports_resolve` passes for every name of 6.3 (validate.py:81, :1238; vault.py:136, :139; query.py:105, :2612;
   explorer.py:2525, :2641).
2. `python3 tests/run_tests.py --seed 0`: no FAIL; the blocks of 10.1 RETIRED with PASSing replacements; the other
   space blocks of checks.py (planted modules, random pairs, opposite modules, FDR curve, opposite arms, maps) still
   PASS on the converted outputs.
3. `python3 tests/test_relations_rules.py`: every check of 8.1 PASS.
4. Output relations on the fixture run (checks of `test_relations_rules` or `test_contract`):
   - embed: `sum(genes.in_fit) == info fit.n_genes_fit`; `contexts.in_fit.sum() == fit.n_contexts_fit`; the sum over fit
     tokens of squared gene_vectors norms equals the sum of squared singular_values within 1e-4 relative (Krylov
     accuracy);
     `represented_fraction <= 1 + 1e-6`; drug_similarity rows = D (D - 1); `drug_vectors[r] ==
     drugdose_vectors_pc[best_dd[r]]`.
   - relations: rows per token = min(top, of_n); rank 1..n_rows contiguous; `mutual_rank >= rank`; `fdr` in [0, 1] or
     NaN exactly where a half is NaN; `half_rule_code` reproduces from the four columns.
   - graph: `sum(modules.n_genes) == (nodes.module > 0).sum()`; `n_plus + n_minus == n_genes`; edges col_a < col_b,
     both nodes; `nodes.degree` = edge count; module_line_z NaN exactly where both arm counts are 0.
5. Invariance: `python3 tests/test_invariance.py --to graph --variants R,N,K,P,D,S,X,chunks:min,chunks:7`:
   `Report.ok()` for every converted stage up to graph. Design facts: R, N, K: label units (symbol, label lists, GMT
   members, legacy strings) map through the entity maps; no space unit has a `label_rule`, so a K difference is a FAIL;
   P: every order is a key order and seeds use sizes only; D: the vehicle is a drug-dose like every other (no rule
   reads it); S: no file name is read; X: no reference input; chunks: fixed GENE_BLOCK arithmetic, every file
   bit-identical except run_fact units. Identical-data tokens are paired by data order; edges compared as unordered
   pairs; included_cols as a multiset.
6. Inert: `python3 tests/test_inert.py --to graph --modes blank,random:1,extreme,min_cells`: `Report.ok()` and the
   flag layer changed. Only flag-role units differ: embed `flag_ids`, `n_sig_dd_flagged`, `n_sig_dd_unflagged`, the
   legacy flag units (flags, other_flags, evidence_flagged_only, n_sig_drugdoses_clean, line_evidence_clean); relations
   n_lines_a, n_lines_b, lines_shared, lines_jaccard, lineage_p, flag_ids, lineage_pair, alert, info.json lineage and
   flag keys; graph flag_ids, n_covariates_flagged, top_dd_*_n_flagged; every flag file. `min_cells` changes only
   core's profile flag threshold (contract 4.6): every space number is unchanged, only the flag-role units above differ.
7. Scale: `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages embed,relations,graph --genes 62713
   --zero-read-tokens 200 --low-read-tokens 200`: peak RSS <= 1.10 x mem_need + 0.10 GB and mem_need <= 3 x measured +
   0.5 GB per stage; final bytes within 10 % + 1 MB of `disk_bytes` (graph module arrays: measured <= `disk_bound`,
   the exact bytes reported); `need()` at REAL_DIMS reported: embed mem 1.02 GB, disk 0.25 GB; relations mem 0.71 GB,
   disk 0.62 GB; graph mem 0.94 GB, disk 0.60 GB (bound 7.1 GB); tmp none.
8. Line length <= 120 in every owned `.py`; the model-name check judged; no `BANNED_WORDS` or arrow / warning sign in
   space outputs (legacy units included), docstrings, registry entries and FileSpec definitions.
9. `docs/vector-space-and-nodal-map.md` regenerated from section 7; `doc_numbers` PASS.
Expected numbers at REAL_DIMS (from the formulas): embed/genes 62,713 rows; contexts 56,600; drugdoses 1,132; drugs
380; lines 50; components 64; drug_similarity 1,280,292; relations rows at most 6,271,300 (n_v x 100, n_v <= G); graph nodes
62,713 rows; module arrays nm x 1,132 x 50.

### 8.3 Lessons of brief section 4, as designed in
| lesson | where |
|---|---|
| Krylov SVD memory includes the Rayleigh-Ritz copies | 2.6 phases S1, S2 hold `rayleigh_ritz` = `3 * C * r * 8` |
| flag text built per chunk | 3.4.7 (per row group), 2.4.11 (drug_similarity other_flags per row group) |
| identical-data tokens get one signed-map position | 1.3, 4.4 (one node per gene_key tie group; members copy) |
| registry texts without interpretation words; no label glued to a word | 5 (numbers only; covariate named by index) |
| close memory maps before replace/delete | 1.5, 1.7 |
| no whole D x G float64 array; chunk by memory_gb | 2.4.9 (Gram by gene blocks), 2.6, 3.6, 4.6 |
| tie-breaks by keys | 1.1 and every ranked list (rank, member_order, top_dd, module numbers, kNN) |
| mem_need from the arrays held with the smallest chunks; temporaries separate | 2.6, 3.6, 4.6 (`tmp_bytes` empty) |
| readers of partitioned tables filter rows | graph reads gene_relations with `common.read_rows` (keys requested) |
| toy fixtures write `_parts.json` like the stage | test toys use `common.PartWriter` |
| tie groups relax only their order column | rank_tie_group (rank, rank_ba, mutual_rank are the order columns) |
| key-holding arrays and key lists mapped; edges as unordered pairs; included lists as multisets | included_cols (multiset), top_dd_* (C6), edges (PairRule) |
| identical tokens paired by data order | 1.3 (members bit-identical) |
| volatile keys exact names | run_fact by exact path: `library.*`, `tsne_argument`, `tsne_method`, `blocks_per_read.*`, `minutes`, `peak_rss_mb` |
| ft_scan; no literal thresholds | 5 (three flag functions) |
| no interpretation words in docstrings or README | `schema.readme`; docstrings state inputs, formulas, constants (SPACE-01, -51, -82) |
| model-name grep judged at land; NOTES.md, frequent commits | `plan/notes/space.md`; the build commits and pushes after each passing step |

---------------------------------------------------------------------------------------------------------------------

## 9. Dependencies

### 9.1 On earlier packages (inputs; all present in their specs, no request needed)
- contract (round 1): `common.chunk_size`, `Need`, `PartWriter`, `read_rows`, `open_array`, `close_memmap`,
  `write_csv`, `write_json`, `remove_file`, `peak_rss_mb`, `free_disk_bytes`; `keys.top_k`, `tie_rep`,
  `label_free_seed`, `compound_halves`; `flags.*`; `schema` dataclasses and `parameters_record`, `readme`.
- core (round 2; 10-core.md): `atlas/effects/DD_z(_unscaled).npy`, `DD_log10_qup/qdn(_unscaled).npy`,
  `DD_call(_unscaled).npy`, `line_cpm.npy`, `drugdoses.parquet` (n_sig_genes, n_sig_genes_unscaled and the four
  technical covariates), the key tables with tie groups and `half`, `tensor/DDL_z(_unscaled).npy`, the flags
  `line_cpm_lt_frac_median_line`, `line_cpm_lt_frac_pooled_cpm`, `no_reads_in_source`, the dd and (dd, gene) flags,
  `atlas_core.Q_CUT`.
- tables (round 3; 20-tables.md): `tables/info.json["line_z_threshold"]` (flag- and label-free, TABLES-36/37),
  `tables/drugs.parquet` best_dd and best_dd_n_tied (flag-free), `tables/lines.parquet` cell_name, the tables dd flags.

### 9.2 What later packages get from space
- reference-xref (round 5): keys and numbers to join: relations rows (col_a, col_b, cos), drug_similarity rows,
  module members and module_pooled_z. The units of 6.5 that left the stages are theirs to write as xref columns or
  xref flags (salt form, classes, resembles note off by default, genomic distance, read sharing, gene sets, STRING,
  noise-class name rule, S/G2M covariates).
- validate-genotype, vault, map, lookups, explorer-export (rounds 6-8): the new units (half_rule_code, min/max half
  cos, of_n, rank_tie_group, community, side_code, arm_code, member_order, top_dd_*, module_line_z, module_line_spread,
  the `*_unscaled` and `*_with_broad` twins, broad loadings, component ranks, drug_similarity every pair). Their
  specs receive these requests as input (no amendment):
  - map, explorer-export, vault, lookups: nodes.parquet has G rows; tokens without a vector have NaN coordinates
    and must be left off a map (html_map today writes them at (0, 0) through `nan_to_num`).
  - vault, lookups, map, explorer-export: drug_similarity has D - 1 rows per drug-dose; show k of N; join labels at
    display time; read `evidence` from half_rule_code; drop the novel badge (MAP-49) and resembles note (MAP-107).
  - explorer-export: read `module_line_z.npy` (float32) instead of `module_scores.npy` (float16 legacy copy).
  - lookups (query.py:2617-2630): recompute nothing; read half_rule_code, fdr and the half cosines.
  - validate-genotype: replace `embed.capped` by `common.cap_rows` / `k_of_n`; `read_sharing_*` come from xref.

### 9.3 Legacy readers verified at land (contract 8.5)
The land pipeline runs every legacy stage on the converted outputs. Units 6.4 keep their names and dtypes; units 6.5
are absent: validate guards `novel_candidate` and `alert` by column presence (validate.py:1339 reads novel edges only
when the column exists); vault, html_map, query and explorer read the removed columns with presence checks at
e1e107c or through the legacy units kept here. A legacy reader failing on the converted output is fixed by keeping
the unit it needs (a further legacy unit) before landing, never by editing the reader.

---------------------------------------------------------------------------------------------------------------------

## 10. Retire file and plants

### 10.1 `tests/retire/space.txt` (tab-separated: block id, replacement, until, reasons)
```
checks::HMOX1 moves with the NRF2 core	test_relations_rules::planted_partners	-	TESTS-36
checks::un-planted genes rarely form strong relations	test_relations_rules::null_tokens_quiet	-	TESTS-36
checks::the module drug lists mark the neighbouring-well copy with '⚠ ... like a neighbouring well'	test_relations_rules::module_dd_lists	-	TESTS-54
checks::lineage pairs: the planted lineage-restricted genes are marked, their broad twin is not	test_relations_rules::lineage_planted	-	TESTS-68
checks::counts in two units (rows and pairs); read-sharing copies not assessed without HGNC and Compara	test_relations_rules::count_units	-	TESTS-69
checks::drug-dose similarity (50 per drug-dose), flags of record, salt-form and resemblance notes, broad components named	test_relations_rules::similarity_every_pair	-	TESTS-70, TESTS-71, TESTS-72, TESTS-73
checks::module covariates, partner preservation of the four layouts, modules.gmt	test_relations_rules::graph_tables	-	TESTS-74
test_surfaces::look-ups: no similarity ranking without a pooled signature; vs DMSO in TOP GENES	test_relations_rules::similarity_every_pair	lookups	TESTS-147, TESTS-148
test_surfaces::map: vs DMSO in the drug-dose tables, µM labels, the search's drug lines, one ⚠ on a module card (browser)	test_relations_rules::module_dd_lists	map	TESTS-150
```
Block ids are the e1e107c check texts (the harness assigns `<file stem>::<check text>`; the sign characters are part
of the quoted e1e107c text, not of any output). Conditional entries (added by the builder only if the block fails on
the converted output, with the reason recorded in the delivery):
`test_surfaces::vault: no similarity ranking without a pooled signature, 'k of 50 stored'; vs DMSO in drug notes`
-> `test_relations_rules::similarity_every_pair`, until vault, VAULT-119;
`test_explorer_browser::size guard: moved parts load from the data volume, or say they cannot` ->
`test_relations_rules::every_token`, until explorer-export, TESTS-185 (with the default top 100 the block keeps
passing: 100 rows per token).
The checks.py blocks of TESTS-38, TESTS-39, TESTS-42 stay (KEEP) and are duplicated as output checks of 8.1.

### 10.2 `tests/synth_plants/space.py`
Re-declares through the harness plug-in API the plants the space checks use (planted sets and OPPOSITE pairs, NRF2
core and extension, the lineage plant and its broad twin, the neighbouring-well copy drug-dose) and adds:
- `identical_tokens`: two tokens with identical counts in every cell (one gene_key tie group with reads), so
  `representatives` and `identical_tokens_one_position` test a nonzero tie group;
- `balanced_arms`: a module of 2 x 6 tokens whose two halves move oppositely with equal counts, so the arm tie rule
  (count, then sum, then smallest col) is exercised;
- truth keys for every planted set by token key (TESTS-36), never by a symbol prefix.

---------------------------------------------------------------------------------------------------------------------

## 11. Contract changes (CS1-CS7): applied in `01-contract.md`

- CS1 (`tahoemap/space_legacy.py` in `LEGACY_MODULES`): C7.3, C6.1.
- CS2 (`Need.disk_bound`): C3.1.5 as revised by FEASIBILITY-6: `disk_bytes` holds the estimate and `disk_bound` an
  upper bound for the same key; preflight refuses below the peak with `disk_bytes` and warns below the peak with the
  bounds; nothing is summed twice; `test_scale` checks `measured <= disk_bound` for keys with a bound. The graph module
  arrays of 4.6 therefore list their estimate in `disk_bytes` and their bound in `disk_bound`.
- CS3 (`keys.tie_rep` for every entity with a tie column; identity otherwise): C3.3.4.
- CS4 (`dims_of` K from `embed/info.json`): C3.1.3; axes of size "" checked between files (C5.2).
- CS5 (rows of one tie group compared as multisets after `tie_rep`): C5.6.2 step 6.
- CS6 (sparse (gene, gene_b) records): C3.2, C4.4, with the `evaluated` index tuple of OBJECTIVITY-12: `flag_pairs`
  passes the index pair of every gene_relations row as `evaluated` and a bool vector over it as `computed`; random
  mode draws over `evaluated` only (C4.6).
- CS7 (`numeric_clean` skips `DEPRECATED` keys): C1.6.
- Reused: tables C2-C6, core 11.4, 11.6 (all contract text now).
- Requests folded in as spec input (C6.3): `lookups--1` (3.1 `pair_cos`, `fdr_at`), `vault--1` (8.1
  `no_vault_filter_expectation`), `map--1` and `validate-genotype--4` (7, item 0).
- Surface part (FEASIBILITY-3): `tahoemap/surface_parts/space.py` with `SECTIONS` for G7-G10, P3, P6 and L7 of
  70-surfaces 2.2-2.4; test `test_relations_rules::dossier_sections`.

---------------------------------------------------------------------------------------------------------------------

## 12. Dispositions

Each entry says what changes and where in this spec. "Legacy" units are those of 6.4, removed by `space--final`.
Where the final disposition differs from the routed one, the entry says so.

### 12.1 Items routed from the space audit

#### SPACE-01 — NUMBERS-ONLY — package `space`
The embed module docstring is replaced by the definitions of 2.4 (inputs, fit set, transform, SVD, projections,
similarity, components) with constants by name; every drug, gene or line name and every real-data result is dropped.
Checked by the A5 docstring scan (8.2 step 8).

#### SPACE-02 — SCHEMA — package `space`
Every embed output has a FileSpec (2.5) with dtype, role and a formula definition; `embed.COLUMN_DOCS` becomes a
deprecated alias in `space_legacy` (6.3) until explorer-export reads `schema` definitions.

#### SPACE-03 — NUMBERS-ONLY — package `space`
Label cells hold labels only (symbol, "drug dose" labels, cell names) in label-role legacy units; flags are in `flag_ids`
columns by id (legacy `flags` strings in drugdoses and drugs); no sign character is written in any space output (2.5, 3.5, 4.5).

#### SPACE-04 — UNCAP — package `space`
The activity rule chooses the fit set only (2.4.2: rule_pooled or rule_lines, k of N in info.json `fit.*`); every
drug-dose gets a vector (2.4.8) and every context (D*L) a context vector (2.4.7). Decides CORE-127.

#### SPACE-05 — FLAG — package `space`
The fit set reads no flag (2.4.2); UNTRUSTED and ALERT are deleted; the effects and tables dd flags appear only in
flag columns (`drugdoses.flag_ids`, `drugs.flag_ids`, `n_sig_dd_flagged`) after the flag pass (2.4.11).

#### SPACE-06 — FLAG — package `space`
embed no longer imports `tables.dd_flags_of_record`; its flag pass reads final masks through `flags.ids` /
`flags.read_mask` / `flags.read_set` (2.2, 2.4.11). The suite-list token enters only as a registry flag of its owner.

#### SPACE-07 — FIX — package `space`
`line_z = max(LINE_ACTIVE_Z, tables/info.json["line_z_threshold"])` (2.4.1), read after tables makes the calibration
flag- and label-free (TABLES-36/37 in 20-tables.md); `fit.line_z_tables` records the input.

#### SPACE-08 — FIX — package `space`
`info.json["fit"]["fit_set_rule"]` = "rule" or "all_dd" with the counts (2.4.2, 2.5.10); the fallback is every
drug-dose (no flag subset).

#### SPACE-09 — UNCAP — package `space`
Every token is projected: `gene_vectors[g] = t_full(x_g) @ V` for all G (2.4.7); zero rows get `gene_unit` NaN and
the flag `gene_space_row_zero` (5); zero-read tokens also carry core's `no_reads_in_source`.

#### SPACE-10 — LABEL-FREE — package `space`
No name pattern in embed: `noise_rna` is not written (6.5), no token is left out of the fit, the signatures or the
similarities by its symbol (2.4.2, 2.4.9). The name rule is an xref flag of round 5 (6.6).

#### SPACE-11 — FLAG — package `space`
`line_evidence` is computed over every drug-dose (2.4.1); the gene rule reads no trusted mask; the clean tallies become
`n_sig_dd_flagged` / `n_sig_dd_unflagged` (flag_tally) and `evidence_flagged_only` is the legacy copy of the flag
`gene_calls_only_at_flagged_dd` (2.5.2, 5).

#### SPACE-12 — FIX — package `space`
`tables/drug_effects.parquet` is not read; the signatures come from `DD_z`, `DD_log10_q*` by column blocks (2.4.9).

#### SPACE-13 — LABEL-FREE — package `space`
X rows are tokens in col (gene_key) order, columns contexts in j = dd * L + line order with dd and line in key order
(1.1); the SVD is the deterministic Krylov SVD of 2.4.5 with a size-only seed.

#### SPACE-14 — LABEL-FREE — package `space`
Halves are `keys.compound_halves` (`dds.parquet` column `half`) (1.4, 2.4.2); the salt-form grouping leaves embed (an
xref flag of round 5).

#### SPACE-15 — KEEP — package `space`
Clip +-Z_CLIP (8) and NaN -> 0 stay as the uniform transform (2.4.3); Z_CLIP is a Param.

#### SPACE-16 — UNCAP — package `space`
Contexts below the finite-count rule are not fitted but are projected (2.4.7); `contexts.in_fit`, `n_finite` and
info `fit.n_contexts_fit` of `n_contexts_total` state k of N (2.5.3).

#### SPACE-17 — KEEP — package `space`
Row scaling by max(sd, median sd of fit tokens) stays (2.4.3); `row_mean`, `row_sd`, `row_scale` are saved for every
token (2.5.2) and legacy `gene_row_mean/scale.npy` for the fit tokens.

#### SPACE-18 — TWIN — package `space`
The removed components are saved (`broad_components.parquet`, `broad_gene_loading.npy`, `broad_context_loading.npy`,
`broad_dd_loading.npy`) and the space without removal is written as the `*_with_broad` twin (2.4.4, 2.5.1).

#### SPACE-19 — UNCAP — package `space`
`broad_dd_loading.npy` holds every drug-dose's mean loading (2.4.4); the legacy csv's five-name lists use ties by dd
and carry no marks (2.5.9).

#### SPACE-20 — FIX — package `space`
`embed.need` lists the holds per phase at chunk 1, Krylov copies included (2.6). X is not materialised at all (a
matrix-free operator over DDL_z blocks, 2.4.4), which replaces the routed "X as a memory-mapped array": no 14.2 GB
temporary, `tmp_bytes` empty; the read size follows `chunk_size(memory_gb)`.

#### SPACE-21 — FIX — package `space`
No global `warnings` or `np.errstate` change; local `np.errstate` where NaN is the defined result; counts in
`info.json["nonfinite"]` (1.5).

#### SPACE-22 — FIX — package `space`
Every memory map is closed with `common.close_memmap` after each slice and before any write, replace or delete (1.5,
1.7).

#### SPACE-23 — FIX — package `space`
`DD_posunc` is not read; `info.json["inputs_read"]` lists every array read with its shape and dtype (2.2).

#### SPACE-24 — KEEP — package `space`
The call rule stays core's (`DD_call`, defined in core's schema); embed reads `DD_call` and no longer recomputes it
from q and lfc (2.4.1).

#### SPACE-25 — TWIN — package `space`
`*_unscaled` projections of gene, context, drug-dose and drug vectors and signature cosines (2.4.7-2.4.9); the full
uncorrected space is the refit twin behind `--space-uncorrected`, off by default (2.4.12).

#### SPACE-26 — UNCAP — package `space`
`line_response_vectors` for every line with >= 1 fit context; `embed/lines.parquet` `n_fit_contexts` beside it
(2.4.8, 2.5.7).

#### SPACE-30 — UNCAP — package `space`
`drug_similarity.parquet` holds every ordered pair (D (D - 1) = 1,280,292 rows at REAL_DIMS) (2.5.6).

#### SPACE-31 — LABEL-FREE — package `space`
Ranks by cos_pooled desc with ties by `other_dd` (dd key order), marked in `rank_tie_group` (2.4.9, 2.5.6).

#### SPACE-32 — TWIN — package `space`
Signatures from atlas `DD_z` and `DD_log10_q*` (no tables file); `cos_pooled_all` (unthresholded) beside
`cos_pooled` (keep rule), both with `_unscaled` twins (2.4.9).

#### SPACE-33 — FIX — package `space`
Gram matrices D x D accumulated over gene blocks in float64 (2.4.9); no D x G float64 array (2.6 phase M: 0.13 GB).

#### SPACE-34 — UNCAP — package `space`
Every context has a vector, so `cos_contexts` exists for every pair (2.4.9).

#### SPACE-35 — DELETE — package `space`
The resemblance note, its four columns (resembles_class, resembles_n, resembles_drugdoses, resembles_note), its
constants and its info.json entries are deleted (6.5); xref may provide an off-by-default flag (6.6).

#### SPACE-36 — DELETE — package `space`
Deleted with SPACE-35: no annotation word is read by embed.

#### SPACE-37 — DELETE — package `space`
Deleted with SPACE-35: no class name order exists in embed.

#### SPACE-40 — NUMBERS-ONLY — package `space`
`fit_status` is not written; `in_fit`, `rule_pooled`, `rule_lines`, `n_lines_active`, `n_fit_contexts` give the rule's
numbers; flags by id in `flag_ids` (2.5.4).

#### SPACE-41 — FLAG + UNCAP — package `space`
`drugdose_vectors_pc.npy` for every drug-dose (2.4.8); `drug_vectors.npy` uses tables' flag-free `best_dd` (ties marked
by `best_dd_n_tied`); the flags of that dose are in `drugs.flag_ids` (2.5.5).

#### SPACE-42 — LABEL-FREE — package `space`
`drugs.parquet` and `drug_vectors.npy` rows in `drug_rank` (drug key) order (2.5.5).

#### SPACE-44 — FLAG — package `space`
The alert texts are deleted; `drugs.flag_ids` holds the flag ids of best_dd (2.5.5); doses print as `µM` only in label
units built by `common` label rules.

#### SPACE-45 — UNCAP — package `space`
`embed.capped` with a mask argument is removed from the converted module (served to validate by `space_legacy`, 6.3);
every list is cut by rank only (`keys.top_k`, `common.cap_rows`, `k_of_n`) and the full rankings are written (2.4.10).

#### SPACE-46 — UNCAP — package `space`
Full rankings `component_gene_rank.npy`, `component_dd_rank.npy`, `component_line_rank.npy` with N in
`components.parquet` (`n_genes_ranked`, ...); the text lists stay only as legacy units (2.5.8).

#### SPACE-47 — LABEL-FREE — package `space`
Stable sorts by (value, key) for every component ranking (2.4.10); ties among tokens occur only inside gene_key tie
groups, which compare_outputs pairs by data order.

#### SPACE-48 — FIX — package `space`
`broad_components.csv` through `common.write_csv` (atomic, LF); every array is written before `info.json`, the README
and the stamp (cli stamps last) (1.7).

#### SPACE-49 — NUMBERS-ONLY — package `space`
info.json holds only the keys of 2.5.10 (numbers, parameters, thresholds, run facts); the prose keys are deleted.

#### SPACE-50 — NUMBERS-ONLY — package `space`
Comments and log lines state counts and rule names ("fit tokens <n> of <G>; rule pooled <a>, lines <b> of <D>
drug-doses"); no reading of meaning.

#### SPACE-51 — NUMBERS-ONLY — package `space`
The relations docstring holds the definitions of 3.4 only.

#### SPACE-52 — NUMBERS-ONLY + SCHEMA — package `space`
Definitions live in FileSpecs (3.5); `SAME_SIGN`, `SAME_SIGN_NOTE`, `UNITS`, `COLUMN_DOCS` move to `space_legacy` as
deprecated names (with the real-data share removed) until vault, lookups and explorer-export convert (6.3).

#### SPACE-53 — UNCAP — package `space`
`of_n` and `n_tied_beyond` per token (3.5.1, 3.5.2); `embed/gene_unit.npy` is the full set for any further pair;
`--relations-top all` writes every pair (off by default, 3.1).

#### SPACE-54 — LABEL-FREE — package `space`
Order by (abs_cos desc, col_b asc); ties at the cut counted in `n_tied_beyond`; equal values marked by
`rank_tie_group` (3.4.2).

#### SPACE-55 — FIX — package `space`
Median and MAD over the n_v - 1 others, self removed by index (3.4.1).

#### SPACE-56 — LABEL-FREE — package `space`
Half cosines, FDR curve and half_rule_code use embed's half spaces built on `keys.compound_halves` (3.4.4).

#### SPACE-57 — NUMBERS-ONLY — package `space`
`same_sign_halves`, `min_abs_half_cos`, `max_abs_half_cos`, `fdr`, `half_rule_code` replace `evidence` and
`reproducible`, which remain only as legacy units derived from the code (3.4.5, 3.5.1).

#### SPACE-58 — KEEP — package `space`
The target-decoy sign-concordance curve stays (3.4.4); `fdr_curve.csv` keeps every grid row.

#### SPACE-59 — FIX — package `space`
`rank_ba`, `z_ba`, `mutual_rank`, `specificity` exact for every row through pass 2 (3.4.3).

#### SPACE-66 — DELETE — package `space`
`novel_candidate`, the NOVEL_* constants (NOVEL_COS and NOVEL_FDR served by `space_legacy` to vault only), the novel
counts and `novel_assessed` / `novel_blocked_by` are deleted (3.3, 3.5.4).

#### SPACE-68 — UNCAP — package `space`
The population is every token with a finite unit vector (3.4); tokens without one have `has_vector` false, of_n 0,
and the flag `gene_space_row_zero` (3.5.2).

#### SPACE-69 — FLAG — package `space`
The lineage columns are computed in the flag pass from the core line flags (flag_tally / flag_record roles), and
`pair_lines_restricted_jaccard_ge` is a registry flag with thresholds `max_share`, `min_jaccard` (3.4.6, 5).

#### SPACE-70 — UNCAP — package `space`
The null is binned over J in [0, 1] (10 bins) and `lineage_p` is written for every row (3.4.6).

#### SPACE-71 — LABEL-FREE — package `space`
The null sample is drawn from the tokens in col order with `label_free_seed("relations.lineage_null", ...)` (3.4.6).

#### SPACE-72 — NUMBERS-ONLY — package `space`
The lineage text is the registry template of numbers (5); `LINEAGE_TEXT` is deleted.

#### SPACE-73 — FIX — package `space`
L comes from the line keys; the e1e107c fallbacks (`tensor/line_measured.npy`, `tables/line_effects.parquet`) are not
read; the core flags are required inputs of the flag pass (3.2).

#### SPACE-77 — FLAG — package `space`
Per-row flag ids in `flag_ids`; the legacy `alert` is `flags.render` output joined by "; " without labels or sign
characters (3.5.1).

#### SPACE-78 — SCHEMA — package `space`
info.json counts keyed by half_rule_code and flag id (3.5.4), every key declared in the FileSpec.

#### SPACE-79 — NUMBERS-ONLY — package `space`
Comments and logs state counts and rule codes ("rows <n>; code 2: <n2>").

#### SPACE-80 — FIX — package `space`
Local `np.errstate`; nonfinite counts in info.json (1.5).

#### SPACE-81 — FIX — package `space`
`relations.need` (3.6) with chunked tiles (`chunk_size(memory_gb)` over GENE_BLOCK blocks); labels are dictionary-
encoded columns (no multi-GB string frame).

#### SPACE-82 — NUMBERS-ONLY — package `space`
The graph docstring holds the definitions of 4.4 only.

#### SPACE-83 — SCHEMA — package `space`
COLUMN_DOCS and FILE_DOCS move to FileSpecs (served as deprecated names, 6.3); the version history moves to the
"Versions" section of the doc (7, item 15).

#### SPACE-84 — FIX — package `space`
Local `np.errstate`; NaN-case counts (empty arms, empty modules values) in info.json `nonfinite`.

#### SPACE-85 — UNCAP — package `space`
Every token with a vector is on the maps through its rep's node; nodes.parquet has G rows, tokens without a vector
have NaN coordinates and the flag (4.4, 4.5.1).

#### SPACE-86 — KEEP + SCHEMA — package `space`
The edge rule stays; it reads `half_rule_code` (2, or 1 with abs_cos >= 0.5), not words (4.4.1).

#### SPACE-87 — LABEL-FREE — package `space`
Stable order (abs_cos desc, partner rep col asc); rows tied at the 15th kept and counted (4.4.1).

#### SPACE-88 — LABEL-FREE — package `space`
Nodes inserted in col order; Louvain, kNN, the t-SNE init and t-SNE run in node (col) order with size-only seeds
(4.4.2, 4.4.4, 4.4.5).

#### SPACE-89 — FIX — package `space`
One node per gene_key tie group (its rep); members share every node value and both map positions (1.3, 4.4).

#### SPACE-90 — KEEP — package `space`
The refinement rule stays with seeds `label_free_seed("graph.louvain", depth)` and a key-ordered queue (4.4.2).

#### SPACE-91 — UNCAP — package `space`
Every community keeps its number in `nodes.community` and `communities.parquet`; modules are the communities of >=
MIN_MODULE tokens with k of N in info.json (4.4.2, 4.5.3).

#### SPACE-92 — LABEL-FREE — package `space`
Communities numbered by (tokens desc, smallest member col asc) (4.4.2).

#### SPACE-93 — KEEP + SCHEMA — package `space`
`side_code` for every member of every module, `arm_code` by the opposite rule; the comment says "two sides with mean
cosine <= -0.2" (4.4.3).

#### SPACE-94 — FIX — package `space`
Tie rule: counts, then sum(p), then the smallest-col member with p != 0 (4.4.3).

#### SPACE-95 — FIX — package `space`
The t-SNE init vectors get the largest-entry-positive sign rule with ties by col (4.4.5).

#### SPACE-96 — LABEL-FREE — package `space`
Spread layouts order groups by module number / (module, arm) key; ties by group number then col; coincident
centres by group numbers (4.4.6).

#### SPACE-97 — FLAG — package `space`
Covariate correlations over every drug-dose with values (4.4.9); module drug lists by value with ties by dd (4.4.8);
flags only as `top_dd_*_n_flagged` and the module flag (4.4.10).

#### SPACE-98 — UNCAP — package `space`
`graph.capped` is deleted; lists are cut by rank with `n_tied_beyond` and k of N (4.4.8).

#### SPACE-99 — UNCAP — package `space`
`module_pooled_z.npy` (module x dd, dd key order) is the full ranking; `top_dd_up/down` are dd keys with values; the
label strings remain only as legacy `drugs_up/down` without flag text (4.5.4).

#### SPACE-100 — UNCAP — package `space`
Membership is `nodes.module`, `arm_code`, `member_order` for every member; `top_plus/top_minus` stay only as legacy
symbol lists without marks (4.5.1, 4.5.4).

#### SPACE-101 — FLAG — package `space`
No mark in any label string; the token's flags are in `nodes.flag_ids` (embed gene flags by id) (4.5.1).

#### SPACE-102 — LABEL-FREE — package `space`
`member_order` by (abs axis_proj desc, col asc) (4.4.3).

#### SPACE-103 — UNCAP — package `space`
`module_line_spread.npy` (module x line) for every line; the legacy `responsive_lines` keeps its name for readers only
(4.4.8, 4.5.4).

#### SPACE-105 — FLAG — package `space`
`covariate_tag` and `covariate_kinds` are deleted; `module_covariate_abs_r_ge` (level module x covariate, threshold
`min_abs_r` 0.3) in the registry; r, rho, n_dd stay numbers (4.4.9, 5).

#### SPACE-106 — LABEL-FREE — package `space`
The permutation null shuffles the covariate in dd key order with a seed from sizes and the covariate index (4.4.9).

#### SPACE-107 — FIX — package `space`
Covariates come from core's `atlas/effects/drugdoses.parquet` (D rows, required columns; a missing column stops the
stage naming it); flags are read through the registry; no fallback source (4.2).

#### SPACE-108 — FIX — package `space`
`graph.need` (4.6); kNN tiles and module accumulations by GENE_BLOCK blocks; module arrays written row by row through
`common.open_array`.

#### SPACE-109 — FIX — package `space`
`module_line_z.npy` float32 (and its twin) replace `module_scores.npy`, which stays as a float16 legacy copy for
explorer-export only (4.5.5, SPACE-N04); disk in `disk_bytes` and `disk_bound`.

#### SPACE-110 — TWIN — package `space`
`module_line_z_unscaled.npy` and `module_pooled_z_unscaled.npy` (4.4.8).

#### SPACE-111 — KEEP — package `space`
`edges.sign` and `nodes.degree` stay, defined in the FileSpecs (4.5.1, 4.5.2).

#### SPACE-112 — KEEP + FIX — package `space`
Self removed by index; nodes tied at the kk-th distance included and counted; rows within one tie group counted apart
(4.4.11).

#### SPACE-113 — NUMBERS-ONLY — package `space`
Logs state counts and rule names ("modules <nm> of <nc> communities; tokens in modules <t> of <n_v>").

#### SPACE-114 — SCHEMA — package `space`
info.json holds parameters, thresholds, counts and run facts only (4.5.6).

#### SPACE-115 — KEEP — package `space`
Every seed is `keys.label_free_seed` with a literal purpose and sizes (1.4).

#### SPACE-117 — FIX — package `space`
`info.json["library"]` records numpy, scipy, sklearn, networkx, pyarrow, pandas versions; graph adds `tsne_argument`
and `tsne_method` (1.5). The SVD is the module's own Krylov SVD (no library version dependence beyond LAPACK).

#### SPACE-118 — TEST — package `space`
`tests/test_relations_rules.py` covers the kept rules (8.1); invariance and inertness run through test_invariance and
test_inert up to graph (8.2); tests of moved helpers (salt form, read sharing, resembles) belong to test_xref.

### 12.2 Items routed from the core audit

#### CORE-127 — UNCAP — package `space`
Routed FLAG ("space group decides, k of N"); decided here as UNCAP with SPACE-04: `--min-active` and
`--min-responsive` stay options of the part (6.2) and define the numeric fit set only; every token, drug-dose and
context is projected, and `embed/info.json["fit"]` states k of N for each. No flag enters the rule.

### 12.3 Items routed from the validate-reference audit

#### VALIDATE-REFERENCE-20 — LABEL-FREE — package `space`
The half spaces validate reads (`embed/gene_unit_half1.npy`, `_half2.npy`) are built on `keys.compound_halves` (1.4,
2.4.6), so validate's half-space statistics become label-free when space lands, without a change in validate; the
hash of drug names is gone from every space module.

### 12.4 Items routed from the vault audit

#### VAULT-78 — LABEL-FREE — package `space`
The space includes tokens by numbers only (2.4.2) and projects every token (2.4.7); `noise_rna` is not written. The
vault text (vault.py:2520-2521) follows when vault converts (round 7; request in 9.2: state the fit-set rule from
`embed/info.json["fit"]`).

#### VAULT-79 — FLAG — package `space`
The space reads no flag (2.4.2); `embed/info.json` has no "untrusted" key; vault states the numeric rule and k of N
when it converts.

#### VAULT-101 — LABEL-FREE — package `space`
relations uses embed's half spaces on `keys.compound_halves` (3.4.4); vault's text states the rule from the FileSpec
definition when it converts.

#### VAULT-116 — FLAG — package `space`
The neighbouring-well statistic and flag ids come from tables (20-tables.md F7-F11); the space writes no tier word and
no resembles note (6.5); module drug lists hold dd keys with values and `top_dd_*_n_flagged` (4.5.4). The resembles
note becomes an xref flag off by default (round 5).

#### VAULT-119 — UNCAP — package `space`
embed writes every ordered pair of drug-doses (2.5.6) with ties ordered by other_dd and marked; vault shows k of N
from the rows when it converts (request 9.2).

### 12.5 Items routed from the map audit

#### MAP-10 — NUMBERS-ONLY — package `space`
relations writes `cos_half1`, `cos_half2`, `min_abs_half_cos`, `max_abs_half_cos`, `fdr` and `half_rule_code` (3.5.1);
the map shows these numbers when it converts (the legacy `evidence` unit remains until then).

#### MAP-25 — LABEL-FREE — package `space`
graph writes arm membership by col (`nodes.module`, `arm_code`, `member_order`) and the token's flag ids in
`nodes.flag_ids` (4.5.1); no symbol string carries a mark.

#### MAP-40 — LABEL-FREE — package `space`
relations writes `rank` for every row with ties ordered by col_b and marked in `rank_tie_group` (3.4.2); no fallback
order is needed.

#### MAP-49 — DELETE — package `space`
`novel_candidate` is not written (SPACE-66); the map drops the badge when it converts; an xref flag may state "in no
reference set" (round 5).

#### MAP-59 — LABEL-FREE — package `space`
No token is dropped by name (SPACE-10); the noise-class pattern exists only as an xref flag (round 5).

#### MAP-63 — FLAG — package `space`
The space is fitted on the numeric fit set of every drug-dose (2.4.2, no flag); the map's help text states that rule
when it converts.

#### MAP-64 — LABEL-FREE — package `space`
Halves from `keys.compound_halves` (1.4); the map's help text states the rule from the FileSpec when it converts.

#### MAP-83 — UNCAP — package `space`
`module_line_spread.npy` holds the value of every line for every module (4.4.8); the card shows k of N when the map
converts; the legacy `responsive_lines` remains for the legacy map.

#### MAP-84 — XREF + NUMBERS-ONLY — package `space`
graph writes `cov_<c>_r`, `cov_<c>_rho`, `cov_<c>_n_dd` and the flag `module_covariate_abs_r_ge` (by covariate index);
tags and kinds are deleted (SPACE-105); the S/G2M covariates move to xref (SPACE-104).

#### MAP-107 — XREF — package `space`
The resembles note is deleted from embed (SPACE-35); the similar drug-doses are the numbers of drug_similarity
(cosines, shared calls); any class comparison is an xref unit (round 5).

### 12.6 Items routed from the lookups-explorer audit

#### LOOKUPS-EXPLORER-23 — FLAG — package `space`
Every token is projected; a token whose projection is zero carries `gene_space_row_zero` (and zero-read tokens
`no_reads_in_source`); `embed/genes.parquet` gives `in_fit`, `n_responsive_contexts`, `n_finite_contexts`. query's
`_not_in_space` is replaced in lookups by the flag text (`flags.render`).

#### LOOKUPS-EXPLORER-37 — LABEL-FREE — package `space`
Halves from `keys.compound_halves` (SPACE-14, -56); query's wording follows in lookups.

#### LOOKUPS-EXPLORER-39 — UNCAP — package `space`
relations writes `of_n` and `n_tied_beyond` per token and `--relations-top all` exists (3.1, 3.5.2); query prints "k of
N" from them in lookups; any pair is computable from `gene_unit.npy`.

#### LOOKUPS-EXPLORER-43 — FLAG — package `space`
Routed TWIN. The drug's dose for `drug_vectors.npy` is tables' flag-free `best_dd` (2.4.8), and every dose has a vector
(`drugdose_vectors_pc.npy`), so no flag chooses a dose; the dose's flags are in `drugs.flag_ids`. The twin pair the
route asked for is the vector of every dose beside the drug vector.

#### LOOKUPS-EXPLORER-51 — LABEL-FREE — package `space`
The signatures use every token (2.4.9); no name pattern.

#### LOOKUPS-EXPLORER-116 — NUMBERS-ONLY — package `space`
relations column definitions are the FileSpec definitions of 3.5.1 (formulas, no reading words); the explorer reads
them from `schema` in explorer-export; the deprecated `COLUMN_DOCS` copy has the banned words removed (6.3).

#### LOOKUPS-EXPLORER-157 — LABEL-FREE — package `space`
No token is kept out of the space by name; the explorer's gene page text follows in explorer-export (it shows the
`gene_space_row_zero` flag where it applies).

#### LOOKUPS-EXPLORER-182 — FLAG — package `space`
Routed TWIN. `in_fit` and the rule numbers replace "active, trustworthy"; the drug vector is the flag-free best_dd's;
every dose has its vector and `vector_norm` (2.5.4, 2.5.5). The explorer's wording follows in explorer-export.

#### LOOKUPS-EXPLORER-199 — OPTION-OFF — package `space`
The resembles note and class are not written by embed (SPACE-35); the xref package may provide it as a flag off by
default; the explorer callout shows it only when that flag file exists.

#### LOOKUPS-EXPLORER-204 — UNCAP — package `space`
Full rankings `component_gene_rank`, `component_dd_rank`, `component_line_rank` and `line_response_vectors` for every
line (2.4.10); the explorer shows k of N from `components.parquet` counts in explorer-export.

### 12.7 Items routed from the review-data-docs audit

#### REVIEW-DATA-DOCS-104 — XREF — package `space`
The name-grouped alert (salt form) is not written by embed (6.5); `review/dossier.py` is deleted by surfaces-base, and
the salt-form comparison is an xref unit (round 5).

#### REVIEW-DATA-DOCS-190 — FLAG — package `docs`
DESIGN.md states that the space is fitted on the numeric fit set (2.4.2) and that flags enter no number of the space.

#### REVIEW-DATA-DOCS-191 — TWIN — package `docs`
DESIGN.md names the twins: `*_unscaled` projections, the `*_with_broad` space, the removed components and the
optional refit (1.6).

#### REVIEW-DATA-DOCS-192 — FLAG — package `docs`
DESIGN.md: the drug vector is the vector of tables' flag-free best dose; every dose has one (2.4.8).

#### REVIEW-DATA-DOCS-193 — LABEL-FREE — package `docs`
DESIGN.md: halves from `keys.compound_halves`; seeds from purposes and sizes (1.4).

#### REVIEW-DATA-DOCS-194 — XREF — package `docs`
DESIGN.md removes classes from the space tables; class comparisons are xref units.

#### REVIEW-DATA-DOCS-195 — XREF — package `docs`
DESIGN.md removes the known / novel join from relations; reference joins are xref units of round 5.

#### REVIEW-DATA-DOCS-196 — XREF — package `docs`
DESIGN.md removes the name-derived (read-sharing, locus) alerts from the relations table; they are xref units.

#### REVIEW-DATA-DOCS-197 — FIX — package `docs`
DESIGN.md describes the layouts by their distances (1 - abs cos, 1 - cos) and partner preservation numbers, without a
pathway claim (section 7 items 11).

#### REVIEW-DATA-DOCS-198 — FLAG — package `docs`
DESIGN.md: module lists are cut by value with ties by key and k of N; flags appear as counts beside them (4.4.8).

#### REVIEW-DATA-DOCS-288 — LABEL-FREE — package `docs`
method.md removes the regex exclusion: no token leaves the space by name (SPACE-10).

#### REVIEW-DATA-DOCS-289 — FIX — package `docs`
method.md replaces the cause words by the definitions of section 7 (items 2-5).

#### REVIEW-DATA-DOCS-290 — FLAG — package `docs`
method.md: the drug vector uses the flag-free best dose (as REVIEW-DATA-DOCS-192).

#### REVIEW-DATA-DOCS-291 — FIX — package `docs`
method.md names the projection by its formula (principal coordinates, section 7 item 5).

#### REVIEW-DATA-DOCS-292 — XREF — package `docs`
method.md removes classes from the space description (xref units).

#### REVIEW-DATA-DOCS-293 — LABEL-FREE — package `docs`
method.md: halves from `keys.compound_halves`; the interpretive note is removed.

#### REVIEW-DATA-DOCS-294 — TEST — package `docs`
method.md documents the lineage null sample seed (`label_free_seed("relations.lineage_null", |P|, 8000)`, 3.4.6);
`test_relations_rules::lineage_rule` checks it is label-free.

#### REVIEW-DATA-DOCS-295 — XREF — package `docs`
method.md removes the literature join from the relations description; it is an xref unit.

#### REVIEW-DATA-DOCS-330 — FIX — package `space`
`docs/vector-space-and-nodal-map.md` opens with the definitions of section 7; the agreement with a biological claim is
removed.

#### REVIEW-DATA-DOCS-331 — FIX — package `space`
The cosine is defined as a number (section 7 items 5, 8); the regulatory readings are removed.

#### REVIEW-DATA-DOCS-332 — FIX — package `space`
The pathway reading is removed; modules are defined by the graph rule (section 7 item 10).

#### REVIEW-DATA-DOCS-334 — FIX — package `space`
Expectation words are removed; the doc states the rules and Params only.

#### REVIEW-DATA-DOCS-335 — FIX — package `space`
The probability claim is replaced by the FDR curve's definition (section 7 item 8).

#### REVIEW-DATA-DOCS-337 — FIX — package `space`
The doubt wording is replaced by the half rule code definitions (section 7 item 8).

#### REVIEW-DATA-DOCS-338 — XREF — package `space`
Name rules leave the relations description; read-sharing and locus columns are xref units (6.5, 6.6).

#### REVIEW-DATA-DOCS-340 — FIX — package `space`
The mechanism guess in the drug-dose similarity section is removed; the section states the four cosines (item 7).

#### REVIEW-DATA-DOCS-341 — XREF — package `space`
The name join (classes, salt forms) leaves the doc; xref units.

#### REVIEW-DATA-DOCS-342 — FIX — package `space`
The mechanism claim about lines is removed; line vectors are defined by formula (item 5).

#### REVIEW-DATA-DOCS-344 — FIX — package `space`
The pathway reading of the arrows section is removed with the section (section 7, last paragraph).

#### REVIEW-DATA-DOCS-345 — FIX — package `space`
The interpretive caveats of "Limits" are removed; the determinism and flag sections (items 13, 14) state the facts.

#### REVIEW-DATA-DOCS-352 — XREF — package `docs`
README.md removes known / novel from the relations description; reference joins are xref units.

### 12.8 Items routed from the tests audit

#### TESTS-36 — TEST — package `space`
The partner and null-token checks move to `test_relations_rules::planted_partners` and `::null_tokens_quiet`, which
pick planted and un-planted tokens by keys from the truth file (10.1, 10.2).

#### TESTS-38 — KEEP — package `space`
The one-dose planted set stays reported, not judged, in `checks.py` and in `test_relations_rules::planted_modules`.

#### TESTS-39 — KEEP — package `space`
The random pairs check stays in `checks.py` (rng 0); `random_pairs_flat` uses a label-free seed from sizes.

#### TESTS-42 — KEEP — package `space`
Module 0 stays out of the spread measure in `checks.py` and in `spread_layouts`.

#### TESTS-54 — FIX — package `space`
The block is retired to `test_relations_rules::module_dd_lists`: modules hold dd keys and values; flags are counts
and flag files (10.1).

#### TESTS-68 — NUMBERS-ONLY — package `space`
Retired to `lineage_planted`, which checks the numbers and the flag (10.1).

#### TESTS-69 — NUMBERS-ONLY — package `space`
Retired to `count_units` with counts keyed by half_rule_code and flag id (10.1).

#### TESTS-70 — UNCAP — package `space`
Retired to `similarity_every_pair` (D - 1 rows per drug-dose) (10.1).

#### TESTS-71 — NUMBERS-ONLY — package `space`
Retired with TESTS-70: no resemblance note is expected.

#### TESTS-72 — XREF — package `space`
Retired with TESTS-70: salt grouping is an xref name rule (test_xref).

#### TESTS-73 — UNCAP — package `space`
Retired with TESTS-70: `broad_dd_loading.npy` gives every drug-dose's loading; the check reads it.

#### TESTS-74 — NUMBERS-ONLY — package `space`
Retired to `graph_tables`: cov_* r and rho, no tags or kinds (10.1).

#### TESTS-95 — XREF — package `space`
The read-sharing tests leave `test_relations_rules.py` (the functions are deprecated aliases for validate only); xref
tests them in round 5.

#### TESTS-96 — NUMBERS-ONLY — package `space`
`lineage_rule` checks the numbers and the template of numbers.

#### TESTS-97 — NUMBERS-ONLY — package `space`
The relations toy drops novel_candidate and locus alerts; it checks the numeric columns (8.1); genomic distance in bp
is an xref column.

#### TESTS-98 — XREF — package `space`
The resembles test is deleted from `test_relations_rules.py`; embed writes neighbours as numbers.

#### TESTS-99 — XREF — package `space`
The salt-form test is deleted here; xref tests the name rule.

#### TESTS-100 — UNCAP — package `space`
`similarity_rule` checks every pair (no top = 5).

#### TESTS-101 — NUMBERS-ONLY — package `space`
`covariates` checks r and rho by covariate name and index; no words.

#### TESTS-102 — KEEP — package `space`
Constant seeds stay in the toy tests, built with `keys.label_free_seed`.

#### TESTS-147 — UNCAP — package `space`
Every pair stored with cos (NaN where undefined) (2.5.6); the look-up block is retired until lookups (10.1).

#### TESTS-148 — LABEL-FREE — package `space`
Signatures use every token (2.4.9); retired with TESTS-147.

#### TESTS-150 — FIX — package `space`
graph holds dd keys and values (`top_dd_*`); the map block is retired until map (10.1).

#### TESTS-185 — UNCAP — package `space`
relations writes `of_n`, `n_rows`, `n_tied_beyond` per token (3.5.2) and `--relations-top all`; the browser block keeps
passing with the default 100 rows and is changed by explorer-export to read n_rows of N (conditional entry 10.1).

### 12.9 New items

#### SPACE-N01 — FIX — package `space`
Every product over tokens uses fixed GENE_BLOCK (128) tiles summed in block order, so results are bit-identical for
every `--memory-gb` and test chunk setting (1.2); the Krylov SVD's close singular values otherwise move beyond 1e-6.

#### SPACE-N02 — FIX — package `space`
Identical-data tokens (one gene_key tie group) are computed once and copied: vectors, relations rows (weighted
medians), nodes and positions (1.3, 3.4.2, 4.4).

#### SPACE-N03 — FLAG — package `space`
The lineage numbers (n_lines_a/b, lines_shared, lines_jaccard, lineage_p) are flag consequences: computed in the flag
pass from the core line flags, declared with flag roles, compared only in non-inert modes (3.4.6, 3.5.1).

#### SPACE-N04 — FIX — package `space`
`module_scores.npy` stays as a float16 legacy copy for explorer-export (`ms[:, dd, :]` reads); the value unit is
float32 `module_line_z.npy` (4.5.5).

#### SPACE-N05 — FIX — package `space`
Graph module arrays have data-dependent size: `disk_bytes` uses NM_DESIGN, `disk_bound` uses floor(G / MIN_MODULE),
and the stage checks free disk once nm is known (4.6, CS2).

#### SPACE-N06 — FIX — package `space`
networkx graphs are built with nodes in col order and edges in key order (Louvain results depend on insertion order);
the memory model counts NX_BYTES_PER_EDGE / NODE (4.4.2, 4.6).

#### SPACE-N07 — LABEL-FREE — package `space`
The refinement processes communities in order of smallest member col (e1e107c: a LIFO stack over set order) (4.4.2).

#### SPACE-N08 — UNCAP — package `space`
Contexts without any finite value are projected (zero transform) and `contexts.n_finite` records 0 (2.4.7).

#### SPACE-N09 — LABEL-FREE — package `space`
Drug-doses with a zero signature have NaN cosines; their rows rank last with ties by other_dd, marked
(`similarity.n_dd_signature_zero` in info.json) (2.4.9, 2.5.6).

#### SPACE-N10 — FIX — package `space`
`Q_CUT` is read from `atlas_core` (one definition; contract 5.9); embed holds no copy (2.3).

#### SPACE-N11 — SCHEMA — package `space`
The literals 3.0 (hit), 5.0 (line activity) and the 2-line rules become Params `HIT_Z`, `LINE_ACTIVE_Z`,
`LINE_ACTIVE_MIN_LINES`, `LINE_RESP_MIN_LINES` (2.3).

#### SPACE-N12 — FIX — package `space`
`--relations-top all` is sized by `relations.need` (n_v (n_v - 1) rows); preflight refuses it when memory or disk is
short (3.1, 3.6).

#### SPACE-N13 — FIX — package `space`
Module-top imports of removed names (vault.py:136-139, query.py:105, explorer.py:2525, validate.py:81, :1238) are
served by `space_legacy` through `__getattr__` and `DEPRECATED` until their packages land (6.3, CS1).

#### SPACE-N14 — UNCAP — package `space`
nodes.parquet has G rows; tokens without a vector have NaN coordinates (D5); consumers are told to leave them off the
maps (request in 9.2; the legacy html_map writes them at (0, 0)).

#### SPACE-N15 — LABEL-FREE — package `space`
Layout neighbours are chosen by (similarity desc, col asc) with `keys.top_k` (e1e107c: `np.argpartition`, unordered at
the k-th value) (4.4.4).

#### SPACE-N16 — FIX — package `space`
Row groups of drug_similarity (64 dd) and gene_relations (256 col_a) have a fixed size independent of the read chunk,
so the parquet files are identical in the chunk variants (2.5.6, 3.4.7).
