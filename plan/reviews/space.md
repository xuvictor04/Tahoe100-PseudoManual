# Independent review: package space (obj/space at d2b1c7d8)

Reviewer's re-runs (final head, `TAHOEMAP_TEST_MEMORY_GB=6`, `--memory-gb 6`), scratch folder `review/space`:

| Check | Result |
|---|---|
| embed, relations, graph on the builder's out1 inputs (seed 0 with plants, `--dims 32`) | exit 0; fit 962 of 1,222 tokens; 122,200 relation rows; 38 modules |
| Own recomputation from the inputs (`scripts/check_embed.py`, `check_rel.py`, `check_sim.py`, `check_graph.py`) | fit tokens (962) and fit contexts (1,944) identical; row_mean / row_scale within 1e-7; relations of 60 sampled tokens: partner order, cos, z_gene, rank_ba, cos_half1, of_n identical; drug_similarity cos_pooled / cos_pooled_all within 3e-8, n_shared_sig and rank order identical (79,806 rows); graph module_line_z, module_line_z_unscaled, module_pooled_z and side_code identical for all 38 modules |
| `tests/test_relations_rules.py --out` | 23 of 23 toy PASS; output checks as delivered (every_token FAIL, space--1; output_relations FAIL on norms) |
| `tests/test_invariance.py --to graph --variants R,P,chunks:min` | R FAIL DIFF 1 (graph/modules top_plus, space--2, as delivered); P PASS; chunks:min PASS |
| `tests/test_inert.py --to graph --modes random:1` | PASS (flag units changed 240; DIFF 0) |
| Banned words / signs (common.BANNED_WORDS) in the owned files | only the neutral legacy unit `novel_candidate` and the `NOVEL_*` names served by space_legacy (contract 7.2 (a), deleted by space--final) |
| Lines > 120, model names in the 22 changed files | none |

Findings, most severe first.

## SP-R1 (major): tokens with no reads are fitted, and they move the space

- File: `tahoemap/embed.py` line 458 (`ctx.in_fit = ...`); spec 30-space 2.4.2 ("Zero-read tokens never pass (no
  finite hit)"); rule A1 (numbers from counts) and D5.
- Problem: core writes finite, non-constant z for the 7 fixture tokens with `reads_total == 0` (cols 1215-1221, one
  gene_key tie group; DDL_z in [-2.79, 9.33]), so embed puts all 7 in the fit set (in_fit True, vector_norm 43.4),
  graph gives them module 14 (arm -1, degree 60), and relations rows of cos 1.0 among them. Seven identical rows act as
  one row of weight 7 in the SVD. The delivery lists this as a known limit waiting on `space--1` (core) and states
  that a rule on reads_total "would be a removal by a rule outside the numbers"; reads_total is count data (A1 allows
  counts), and the fit set only chooses the rows the SVD is fitted on: every token is still projected and written
  (2.4.7), so a fit rule on it removes nothing.
- Check (`scripts/zero_read_effect.py`, exact SVD of the standardised fit matrix of out1, k 32): with the 7 rows,
  singular values 232.1, 197.7, 172.1; without them 227.3, 178.2, 168.1; principal-angle cosines of the two 32-dim
  spaces down to 0.924; cosines among the 1,215 other tokens change by median 0.005, p99 0.042, max 0.156. At real
  size every zero-read token joins this tie group, so the distortion grows with their number.
- Fix: either (a) core answers `space--1` (NaN z for tokens without reads) before integration, and the land step keeps
  space--1 as a condition of round 9; or (b) embed implements 2.4.2 as written: `in_fit &= reads_total > 0` (keys
  genes column), recorded in `info.json["fit"]` (`n_genes_zero_reads`), FileSpec definition of `in_fit` and the doc,
  with every token still projected; every_token then holds. In both cases the delivery should state the measured
  effect above, not only the FAIL.

## SP-R2 (major): graph keeps its three module output maps open over all modules: every written page stays resident

- File: `tahoemap/graph.py` lines 952-954 (`common.open_array(...)` for module_line_z, module_line_z_unscaled,
  module_scores without `blocks=True`) and 1109-1131 (`_holds("M")`: one output row); rule: contract 1.7 / 3.1.6
  (Windows-safe writers; resident memory), brief section 4 (mem_need must match); the same hazard the build fixed for
  the input maps (deviation 15: 3.72 GB at the scale fixture).
- Problem: rows written into an open memory map stay in the process's resident set until the map is closed, so phase M
  grows by nm x D x L x 10 bytes. At the scale fixture (C 5,094, 714 modules) that is 0.036 GB and invisible; at the
  real C 56,600 it is 0.566 GB per 1,000 modules (NM_DESIGN), 1.13 GB at 2,000 and 7.1 GB at the bound of 12,542
  modules. Phase M is then runtime 0.1 + relations rows 0.80 + module pages 0.14 + block 0.06 + the output pages:
  1.74 GB at 1,000 modules (= need 1.739), 2.3 GB at 2,000 modules, above `need` and test_scale's rule. The modules at
  real size are not known in advance (714 on the 62,719-token fixture).
- Check (`scripts/bench_outmaps.py`: the three `common.open_array` maps written row by row as in `run_stage`): 1,000 x
  1,132 x 50: RSS + 0.555 GB (file bytes 0.566 GB); 714 x 283 x 18: + 0.038 GB. The same with
  `open_array(..., blocks=True)` (the contract's BlockWriter, `scripts/bench_outmaps_blocks.py`): + 0.003 GB.
- Fix: pass `blocks=True` to the three `open_array` calls (each `A[m] = lz` then maps, writes, flushes and closes one
  row); optionally compute partner preservation before the module loop and drop the relations rows (0.80 GB at real
  size) before phase M. Re-run the fixture graph (outputs byte-identical) and the scale graph case.

## SP-R3 (minor): embed's per-phase memory model is off in both directions at the real context count; test_scale never measured it

- File: `tahoemap/embed.py` lines 181-210 (`_clip`, `BlockOperator.block`), 348-393 (`_block_bytes`, `_holds`),
  601-650 (`projection_pass`); rule: contract 2.8 / brief section 4 ("mem_need counted from the arrays held at once
  with the smallest chunks"; "mem_need must match"); delivery section 8 ("the constants ... carry to the real width").
- Problem: test_scale ran at the real G but with D 283, L 18 (C = 5,094) and k 32, so every C- and k-dependent term of
  the model is extrapolated, and the constants were fitted to that point. `_block_bytes` counts 12 bytes per tensor
  element of a block (2 x 12 in phase P); the code holds the float32 slab and, per operator, `Zb[loc]`, `[:, J]`
  (float32 copies), `asarray(float64)`, `nan_to_num`, `clip`, `- mu`, `/ sc` (float64 copies): about 40-44 bytes per
  element of one 128 x |J| block, about 0.25-0.3 GB at C = 56,600. In S2 the model's `q_y` (15 n_rows x r copies
  summed) over-counts by about as much, because the peak does not hold them all at once; in P nothing offsets it.
- Check (`scripts/bench_s2.py`, `scripts/bench_p.py`: the stage's own `lockstep_svd` / `projection_pass` on synthetic
  float32 G x D x L tensors, blocks_per_read 1, k 64, peak = ru_maxrss of a fresh process minus its base 0.11 GB):

  | phase | G x C | measured | model terms (without runtime, context, mu_sc) |
  |---|---|---|---|
  | S2 (4 operators) | 4,000 x 5,094 | 0.083 GB | 0.083 GB |
  | S2 | 4,000 x 56,600 | 0.746 GB | 0.487 GB |
  | S2 | 8,000 x 56,600 | 0.757 GB | 0.531 GB |
  | S2 | 62,713 x 56,600 (REAL_DIMS) | 0.896 GB | 1.132 GB |
  | P | 2,000 x 5,094 | 0.075 GB | 0.050 GB |
  | P | 2,000 x 56,600 | 0.674 GB | 0.396 GB |
  | P | 4,000 x 56,600 | 0.685 GB | 0.410 GB |
  | P | 62,713 x 56,600 (REAL_DIMS) | 1.039 GB | 0.840 GB |

  At REAL_DIMS the stage peak is therefore phase P, about 0.11 + 1.04 + 0.12 (context) = 1.27 GB, not S2; `need`
  (1.439 GB, "peak phase S2") still covers it, by about 0.17 GB, only because the S2 over-count is larger than the P
  under-count. The phase named in `need().notes` and the per-phase holds in the delivery's section 8 are wrong.
- Fix: (a) cut the copies in `BlockOperator.block`, `_t`, `row_stats` and `projection_pass` (one float64 array per
  block, `np.nan_to_num(x, copy=False, ...)`, `np.clip(x, -Z_CLIP, Z_CLIP, out=x)`, `x -= mu[:, None]`,
  `x /= sc[:, None]`; `TfJ` and the half transforms taken from `Tf`'s columns); (b) model the block as the slab
  (`blocks_per_read x GENE_BLOCK x C x 4`) plus the float64 copies held at once for one block, and `q_y` as the
  copies held at the same moment, not their sum; (c) re-measure with the two scripts at D 1,132, L 50, k 64 and two G
  and add such a measurement to test_scale (or a test_relations_rules block) so the C and k terms are measured.
  Embed at real size also needs about 6 min of CPU per pass over the 14 GB tensor with 4 operators (S2 benchmark:
  4 passes, 49 CPU-min); the delivery could give the expected embed time at REAL_DIMS.

## SP-R4 (minor): the Krylov SVD is far from the SVD it defines in the trailing components, and this is not stated

- File: `tahoemap/embed.py` line 49 (`SVD_ITER = 6`), `docs/vector-space-and-nodal-map.md` section 5, delivery
  section 11 item 2; rule: definitions must describe the numbers written (A5 "numbers and their definitions").
- Problem: the doc calls the gene vectors "principal coordinates" of "the right singular vectors"; the delivery reports
  only the norm relation (3.6e-4). Against the exact SVD of the same standardised fit matrix (out1, k 32): singular
  values off by up to 1.07e-2 (components 27-31), gene-vector components 22-31 differ by 6-137 % of their range, and
  the pairwise unit-vector cosines that relations ranks differ by median 0.015, p99 0.13, max 0.51 (300 sampled
  tokens x all). With n_iter 12: p99 0.035, max 0.14; n_iter 24: p99 0.0018, max 0.007, sv error 2e-5
  (`scripts/krylov_iter.py`, the stage's own `krylov_svd` on an in-memory source).
- Fix: write the accuracy into the outputs and the doc: per component the residual `|X v_j - s_j u_j| / s_j` (one
  extra pass, or from the last iteration's Q) in `embed/components.parquet` and `info.json`, and a sentence in doc
  section 5 that the trailing components are approximate with those residuals; optionally a spec request (owner of
  30-space) to raise SVD_ITER, with the cost (2 tensor passes per iteration at real size).

## SP-R5 (minor): `--relations-top all` (the full partner list) cannot run at real size

- File: `tahoemap/relations.py` (`need`, line 692; rows held whole through pass 2 and the flag pass); rule A4 ("capped
  lists state k of N and the full list is saved elsewhere"); LOOKUPS-EXPLORER-39, SPACE-N12.
- Problem: by default each token keeps 100 of `of_n` = 62,712 partners. The option that writes the full list holds every
  row in memory: `relations.need(REAL_DIMS, relations_top='all')` = 865.6 GB memory and 295 GB disk (1,000 partners:
  14.1 GB memory). So on the user's PC the full list exists only implicitly (`embed/gene_unit.npy`, cos = dot product),
  and nothing says so.
- Fix: stream the rows per row group of 256 col_a (pass 2 needs only the per-rep sorted abs-cos vectors `S_b`, which
  can be rebuilt per block of b, and the flag pass needs only the null bins), so memory no longer scales with the rows
  written; or, if kept, state in the relations README / doc and the G8 note that the full list is `gene_unit.npy`
  (cos = U_a . U_b) and that `--relations-top all` needs n_v (n_v - 1) x 220 bytes of memory.

## Answers of the builder (fix step, contract 8.1 step 6)

Fix commits on `obj/space` after d2b1c7d8 (each saved with `wip_save.sh space`). Every finding was reproduced first
with the reviewer's scripts (copied to the work folder `fix/scripts`), then fixed at the root in space's files, with a
check in `tests/test_relations_rules.py` that FAILs on the delivered tree (d2b1c7d8, the new test file copied in) and
PASSes now. Fixture runs: `embed..graph` on the reviewer's out1 inputs (seed 0 with plants, `--dims 32`,
`--memory-gb 6`).

### SP-R1 - fixed

- Reproduced (`zero_read_effect.py` on out1): 7 zero-read tokens (cols 1215-1221) in the fit set of 962; exact SVD
  with / without their rows: S 232.1 / 197.7 / 172.1 against 227.3 / 178.2 / 168.1; smallest principal-angle cosine
  0.924; cosines among the other 1,215 tokens change by median 0.0047, p99 0.042, max 0.156.
- Fix (spec 2.4.2 as written, the reviewer's option (b)): `embed.fit_set` takes `in_fit = hit rule & reads_total > 0`
  (`keys/genes.parquet` reads_total, count data, A1). Every token is still projected and written: the 7 tokens have
  `in_fit` False, vector_norm 41.30, represented_fraction 0.877 and stay in graph (module 10, arm -1). info.json `fit`
  records `n_genes_zero_reads` 7 and `n_genes_zero_reads_hit_rule` 7 (how many the count term removed). The FileSpec
  definition of in_fit, the `fit.*` definition and doc section 2 state the term. Fixture: fit 955 of 1,222 tokens,
  1,944 contexts; 122,200 relation rows; 45 modules.
- Check: `fit_set_rule` plants 7 zero-read tokens that pass the hit rule and requires none in the fit; delivered
  tree FAIL ("zero-read tokens fitted of 7": 7), now PASS. `every_token` now also requires that no zero-read token is
  fitted (0 now).
- Not so in the finding: "every_token then holds". every_token's last clause asks that every zero-read token is among
  the zero-vector tokens, which needs NaN z for those tokens from core (the projection of finite z is a non-zero
  vector). That clause still FAILs (zero-read 7, fitted 0, zero-vector 0) and is what `space--1` now asks of core
  (request rewritten: the fit part is done in space).

### SP-R2 - fixed

- Reproduced (`bench_outmaps.py`, 1,000 x 1,132 x 50): +0.555 GB RSS with the open maps, +0.003 GB with
  `open_array(..., blocks=True)`.
- Fix: the module loop is now `graph.module_arrays`, which opens module_line_z, module_line_z_unscaled and
  module_scores with `common.open_array(..., blocks=True)` (one BlockWriter row per module: mapped, written, flushed,
  closed). Partner preservation is computed right after the layouts, and the relations rows are freed before the
  module loop (`del`, `gc.collect()`, `pyarrow` pool `release_unused()`: of the 0.397 GB the pool held after reading
  6,271,300 rows, 0.061 GB stay). `_holds("M")` counts `relations_rows_left` (REL_ROW_BYTES_LEFT 10 bytes per row)
  instead of the rows. need(REAL_DIMS) graph phases without the interpreter's 0.08: E 1.370, L 1.522, T 1.659
  (peak; the stage need stays 1.739 GB), M 0.363 GB (was the M items plus the 0.803 GB of relations rows, and the
  open output pages the model did not count).
- Fixture: graph outputs byte-identical to the delivered run (all files but info.json minutes / peak_rss_mb);
  peak RSS 326.9 -> 277.3 MB. Scale case re-run (`test_scale --stages embed,relations,graph --genes 62713`): graph
  PASS, peak 1.560 GB against need 1.731 GB, 22.8 min (the d5_tokens block after it aborts as delivered, `space--8`).
- Check: `module_arrays_memory` runs `graph.module_arrays` in child processes at D 1,132, L 50 with 60 and 240
  modules and requires the RSS growth from 60 to 240 modules below a quarter of the 180 extra rows' bytes: delivered
  tree FAIL (the delivered loop in module_arrays: growth 103.8 MB), now PASS (1.6 MB). The children read their own
  high-water mark (/proc VmHWM after a reset; ru_maxrss keeps the parent's peak across fork and exec, which made
  both memory checks meaningless inside run_tests until this was found in the acceptance run).

### SP-R3 - fixed

- Reproduced (`bench_s2.py`, `bench_p.py`, k 64, one block per read): S2 at C 56,600, G 4,000: 0.746 GB; P at G
  2,000: 0.674 GB, as the review says.
- Fix (code): every block is transformed in place in float64 (`_clip64`: one float64 copy, nan_to_num and clip in
  place; `_standardise_`: `-= mu`, `/= sc` in place) in BlockOperator.block, row_stats and projection_pass; the
  lockstep Krylov loop frees each list (Omega, Q, P, B) as soon as the next one is made and QR-replaces entries in
  place (`_qr_list`); projection_pass takes the half-space parts from the clipped block before standardising it,
  sums squares in steps of ROWS_PER_SUM 16 rows, and at its end replaces each output by its representative copy one
  at a time. `embed._t` is gone. Fixture embed outputs byte-identical (default chunks and TAHOEMAP_TEST_CHUNKS=min;
  all files but info.json run facts).
- Measured after the fix: S2 G 4,000: 0.375 GB, G 8,000: 0.369 GB (was 0.746 / 0.757); P G 2,000: 0.419 GB, G 4,000:
  0.430 GB including its inputs (was 0.674 / 0.685). At REAL_DIMS (synthetic 62,713 x 1,132 x 50 float32 tensor,
  14.2 GB, k 64, one block per read): S2 0.473 GB against the model's 0.519 GB (was 0.896 against 1.132); P 0.722 GB
  with its inputs against the model's 0.717 GB (was 1.039 against 0.840). The real peak is phase P, as need() now
  says.
- Fix (model): `_block_bytes` counts the float32 slabs per read, `_work_bytes` the float64 work of one block held at
  once, `_krylov` the largest step of lockstep_svd (pass, QR, Rayleigh-Ritz) with the lists that exist at that
  moment, `_holds("P")` the projection pass's inputs, accumulators and end copies. need(REAL_DIMS) embed: 1.019 GB
  with the interpreter's 0.08 (was 1.439), peak phase P (notes now list every phase without the interpreter: A 0.375,
  B 0.372, S1 0.487, S2 0.746, P 0.939, M 0.645 GB).
  The pass step counts the copy BLAS makes of the transposed block in T^T B (measured 51 MB at 56,600 columns).
- Check: `embed_phase_memory` runs lockstep_svd (S2, 4 operators) and projection_pass (P) in child processes at the
  real D 1,132 x L 50, k 64, on 512 synthetic tokens, and applies the scale rule (measured <= 1.10 x model + 0.03 GB,
  model <= 3 x measured + 0.05 GB) to the phase's own items: delivered tree FAIL (S2 0.750 against 0.448, P 0.542
  against 0.264 GB), now PASS (S2 0.364 against 0.337, P 0.263 against 0.283 GB). test_scale embed (G 62,719,
  D 283, L 18, k 32): PASS, peak 0.523 GB against need 0.505 GB (delivered 0.710 against 0.767).

### SP-R4 - fixed

- Reproduced (`krylov_acc.py`: the stage's krylov_svd against the exact SVD of the same standardised fit matrix,
  955 x 1,944, k 32): at SVD_ITER 6 singular values differ by up to 1.17e-2 (first 16 components 1.3e-4), the
  residual |X v_j - s_j u_j| / s_j is at most 1.6e-3 for components 1-10, 3.2e-2 for 11-22 and 5.7e-2 for 23-32;
  unit-vector cosines differ by median 0.016, p99 0.13, max 0.50. n_iter 12: sv 2.6e-3, cosines p99 0.026, max 0.094;
  n_iter 24: sv 2.4e-5, p99 0.0019, max 0.007.
- Fix: embed writes the per-component residual `svd_residual` (|X'_o v_j - S_j u_j| / S_j over the fit tokens, the
  removed broad part subtracted for the spaces without it) to `embed/components.parquet` and `info.json
  svd_residual.<space>` (full, with_broad, half0, half1); doc section 5 states that the trailing components are
  approximate, with the numbers above. Fixture full space: component 1 2.1e-7, largest 6.5e-2.
- Check: `svd_residual_rule` (toy: an exact low-rank matrix gives residuals <= 1e-8, a noisy one at n_iter 0 gives
  > 1e-3, and the stage's values equal the direct formula within 1e-10); `output_relations` relation `svd_residual`
  (components.parquet equals info.json, finite, >= 0).
- SVD_ITER stays the spec's 6; request `space--9` puts the choice (12: 26 passes over the tensor instead of 14) to the
  amendment step with the measured cost.

### SP-R5 - fixed (statement; the design stays)

- Reproduced: relations.need(REAL_DIMS, relations_top='all') 865.5 GB memory, 295.0 GB disk; 1,000 partners 14.1 GB.
- Not streamed: streaming pass 2 and the flag pass per row group would remove the memory term but not the 295 GB of
  disk (75 bytes per row x 3.9e9 rows), so the full list still could not be written on the PC; the full list exists
  already as embed/gene_unit.npy (62,713 x 64 float32, 16 MB): cos(a, b) = U_a . U_b.
- Fix: the gene_relations FileSpec definition (README), the `--relations-top` option help, the G8 note and doc
  section 8 state that embed/gene_unit.npy is the full list (cos = U_a . U_b) and that `--relations-top all` holds
  n_v (n_v - 1) x 220 bytes of memory (865 GB and 295 GB of disk at the real size; 14 GB for 1,000 partners).
- Check: `full_list_stated` computes need(REAL_DIMS) for 'all' and '1000' and requires those numbers, ROW_BYTES and
  gene_unit.npy in doc section 8 and the statements in the FileSpec, the option help and the G8 code: delivered tree
  FAIL, now PASS.

### Acceptance after the fixes (fix head; `TAHOEMAP_TEST_MEMORY_GB=6`, `--memory-gb 6`)

- `tests/run_tests.py --seed 0`: 195 PASS, 10 FAIL, 261 SKIP, 16 LEGACY, 2 RETIRED; the 10 FAILs are the delivered
  ones (pipeline / schema_complete / lists_off_on `tables--1`, explorer_command_line, deprecated_unused, twins
  `space--5`, line_lists and notes `space--6`, every_token `space--1` (zero-vector clause only), output_relations
  'norms' `space--9`); the 4 new checks PASS.
- `tests/test_relations_rules.py`: 27 of 27 toy checks PASS; on the fixture 45 PASS, 2 FAIL (every_token,
  output_relations, as above).
- `test_invariance --to graph`: R FAIL DIFF 1 (graph/modules top_plus, `space--2`, as delivered), P PASS, chunks:min
  PASS. `test_inert --to graph` random:1 PASS (flag units changed 240, DIFF 0).
- `test_contract --static`: PASS 17, FAIL 1 (`deprecated_unused`, core's names), LEGACY 11, as delivered.
- `test_scale --stages embed,relations,graph --genes 62713`: embed PASS (0.523 / 0.505 GB), relations PASS (1.593 /
  1.711 GB), graph PASS (1.560 / 1.731 GB); d5_tokens aborts on the address-space cap (`space--8`), as delivered.
- Memory at REAL_DIMS (synthetic 14.2 GB tensor, k 64): S2 0.473 GB (model 0.519), P 0.722 GB (model 0.717); stage
  need 1.019 GB, peak phase P.
