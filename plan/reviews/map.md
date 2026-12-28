# Review: package map (round 7)

Independent review of branch `obj/map` at e1dea62d (worktree `/tmp/claude-0/s/755430931814/scratchpad/wt/map`),
against `plan/brief.md`, `plan/spec/read/map.md` and contract sections 1, 8 and 9. Every run used
`TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6`. Scratch: `/tmp/claude-0/s/755430931814/scratchpad/review/map/`.

## Checks run (no finding)

- Map stage rerun from the worktree on a hardlinked copy of the run_tests seed-0 output
  (`review/map/fx`): page 3,940,684 B inline, xref.js 1,353,356 B, peak RSS 0.302 GB, need 0.37 GB.
- Own recomputation from the stage inputs (`review/map/tools/verify.py`, independent of test_map): 62 sampled
  tokens (cols 0 and G-1 included): z > 0 / z < 0 / z == 0 / NaN counts, the 8 + 8 drug rows (dd order, lfc, lfc_W0,
  z, z_unscaled, log10_q of the sign, unscaled, call, call_unscaled, n_lines of the sign, lfc_vs_dmso and W0), the 5
  line rows and 5 of their columns, lines_n, the 15 partner rows (col_b, cos, fdr at 2 digits, of_n), every module's
  10 + 10 module drugs with z_unscaled, node coordinates at 3 significant digits, and the whole int8 tour: 0
  differences.
- `tests/test_map.py --out fx`: 15 PASS. On `fxnan` (a copy with NaN x, y for 5 tokens and one token's embed row
  removed): 15 PASS, and a browser probe of the cards of col 3 and col 100 shows `x, y: no value` with the fit-set
  rule (the fixture itself has 0 undrawn tokens, so `no_layout` is vacuous there; this copy exercised it).
- `tests/test_contract.py --static`: PASS 22, FAIL 1 (deprecated_unused: the 10 baseline cli/surfaces problems), LEGACY
  8; no map hit.
- Banned words (`common.BANNED_WORDS`, arrows, warning sign) over the page, html_map.py (docstrings, comments, JS),
  schema_parts/map.py and tests/test_map.py: 0 hits; xref.js holds 30 hits of source text as stored (ChEMBL action
  types, protein names), role xref.
- Flags: one neutral row marker (`tr.tm-flagged`), no colour or order by flag; no list is selected or ordered by a
  flag or threshold (Python selections read only z, rank, n_dd_up/down, response_sd, member_order, module pooled z).
- Vehicle: no literal of the vehicle label in code; the rule is printed only in `tm-option` spans.
- Same recomputation and test_map on the G 5,322 output (`review/map/g5k/out`): 0 differences; 15 PASS (41 parts at
  0.5 MiB merged equal to the inline object). Disk at G 5,322: page 16.53 MB against need 17.01 MB, xref.js
  6.04 MB against 5.66 MB (6.6 % under, inside 10 % + 1 MB).
- Graph edges: `half_rule_code` of graph/edges.parquet is 1 or 2 by the graph's rule (int8, not null), so code 3 never
  reaches the physics filter in practice.

## Findings

### MAP-R1 - blocker - twins missing on the page (D1, R9)

- File and line: `tahoemap/html_map.py:426-429` (LINE_COLS), `:666-692` (`_line_dd`), page script `lineTable`
  (`:4021-4024`) and `lineCard` (`:4287-4294`).
- Rule: D1 / R9 / brief 3.4: "every corrected value keeps its uncorrected twin", shown "in the next column or after it
  in parentheses".
- Problem: the page prints corrected values whose stored twins are not in the data and not on the page:
  - gene card, Lines table: `response_sd` without `response_sd_W0` (tables/line_effects.parquet, role twin of
    response_sd);
  - line card, "Drug-doses by sel_z descending": `sel_z` without `sel_z_unscaled`, `n_genes` without
    `n_genes_unscaled`, `abundance_z` without `abundance_z_uncorrected`, `log2_rel_abundance` without
    `log2_rel_abundance_uncorrected` (tables/drug_line_response.parquet, role twin).
- Check: `schema.spec(rel)` twin columns of the two inputs versus the columns html_map reads:
  `python3 -c "from tahoemap import schema; print([c.name for c in schema.spec('tables/line_effects.parquet').columns
  if c.role == 'twin'])"` lists `response_sd_W0`; for drug_line_response it lists `sel_z_unscaled`,
  `n_genes_unscaled`, `abundance_z_uncorrected`, `log2_rel_abundance_uncorrected`; all are present in the fixture
  files (`review/map/fx`); `grep -n 'response_sd_W0\|sel_z_unscaled\|abundance_z_uncorrected' tahoemap/html_map.py`
  returns nothing. `test_map::twins` passes because it checks only the twin pairs declared in the map's own INNER_SPECS
  and six hard-coded page snippets.
- Fix: add `response_sd_W0` to LINE_COLS (float tokens at 3 digits) and print `twin(LN.response_sd[r],
  LN.response_sd_W0[r])`; read `sel_z_unscaled`, `n_genes_unscaled`, `abundance_z_uncorrected`,
  `log2_rel_abundance_uncorrected` in `_line_dd`, add them to the `line_dd` table and print each with `twin()` /
  `(n)` beside its value; declare the four + one columns with `twin_of` in the INNER_SPECS of `schema_parts/map.py`.
  Extend `test_map::twins` to walk every column the page shows from an input FileSpec and require the input's twin
  (role twin, `twin_of`) beside it, so a missing twin of any source fails.

### MAP-R2 - minor - NaN written as -1 in integer columns and printed as a number (R15)

- File and line: `tahoemap/html_map.py:518` (`why`), phase D genes block (`n_dd_with_value`, `n_dd_up`, ...,
  `n_lines_expressing`, `n_responsive_contexts`: `np.nan_to_num(..., nan=-1)`), `_line_block` (`fillna(-1)` of
  n_dd_up, n_dd_down and their twins), `_line_dd` (`n_genes.fillna(-1)`), `_small_tables` dd (`fillna(-1)` of
  n_genes_* and n_wells); page `whyText` (`:4076`) and the line and dd tables.
- Rule: R15 (NaN -> null in page JSON), A5 (numbers and their definitions only).
- Problem: an absent value is coded -1 and the page prints it as a value: the card of a token without an
  embed/genes.parquet row reads `n_responsive_contexts = -1 (no row in embed/genes.parquet)`; a NaN n_dd_up in
  line_effects would print `-1 / ...`.
- Check: `review/map/fxnan` (embed row of col 100 removed), browser probe `review/map/tools/nan.js`: the card text
  is `x, y: no value (no map position; in_fit = 0; n_responsive_contexts = -1 (no row in embed/genes.parquet); ...`.
- Fix: write `null` for NaN in these integer columns (an `_int_or_null_tokens` helper: `"null"` when the float is
  NaN) and let the page print `no value` for null (`fmt` already does for floats); keep -1 only where it is a
  documented code (`best_*_dd` = no drug-dose, `why`).

### MAP-R3 - minor - line ranks and `lines_tied_beyond` from a composite float key (A6, R4)

- File and line: `tahoemap/html_map.py:834` (`val = tot_k[o] * 1e6 + sd_k`).
- Rule: R4 (rows equal on value share a rank), A6 (ties by data).
- Problem: rows with equal n_dd_up + n_dd_down and response_sd values that differ by less than the float64 spacing
  of `tot * 1e6` (4.8e-7 at tot 2,000; real D 1,132 allows tot up to 2,264) get the same `val`: they are marked
  tied (`2=`) and counted in `lines_tied_beyond` though the sort ordered them by response_sd.
- Check: `python3 -c "import numpy as np; sd=np.array([0.3, np.nextafter(np.float32(0.3), np.float32(1))],
  np.float32).astype(float); v=-2000*1e6-sd; print(v[0]==v[1])"` prints True for two distinct float32 response_sd
  values.
- Fix: compare the two keys, not a sum: in `_comp_rank` / `_tied_beyond` pass a structured key (e.g. `same = (g[1:]
  == g[:-1]) & (tot_k[o][1:] == tot_k[o][:-1]) & (sd_k[o][1:] == sd_k[o][:-1])`), or rank on
  `np.unique(np.stack([tot_k, sd_k]), axis=1, return_inverse=True)` codes.

### MAP-R4 - minor - NaN counts missing from two k-of-N lines (R4)

- File and line: page `lineCard` (`kOfN(rows.length, nrow, ...)`, `:4287`) and `lineTable` (`kOfN(rows.length,
  GN.lines_n[c], ...)`).
- Rule: R4 "Values that are NaN are counted in the k-of-N line (`, 3 NaN`)".
- Problem: the line card's list (sel_z, NaN "when not measured") and the gene card's Lines list (n_dd_up + n_dd_down
  and response_sd NaN when fewer than 2 values) sort NaN last but do not print how many NaN rows N holds. The drug
  lists and the module drug lists do print them.
- Check: `grep -n 'kOfN(rows.length, nrow' tahoemap/html_map.py` and the lineTable heading: no NaN count is built;
  the fixture holds 0 NaN sel_z, so no test sees it.
- Fix: count NaN sort keys per line in `_line_dd` (`line_dd_nan`) and per token in `_line_block`
  (`lines_nan`), add them to `lines_meta` / `genes`, and print `, n NaN` after the k of N as the module card does.

### MAP-R5 - major - `need()` memory is not honest: measured peak grows ~59 KB per token, need() ~16 KB (contract 9 item 6, 3.1.5)

- File and line: `tahoemap/html_map.py:1559-1611` (`B_*` constants, `need()`), Phase B buffers (`Table.add` with
  `keep=("flags",)` lists, `FlagCodes.records`, `xpairs`, `drug_rows_shown`), `layout()` / `write_all()` text copies.
- Rule: contract 9 item 6 (peak RSS <= 1.10 x mem_need + 0.10 GB and mem_need <= 3 x measured + 0.5 GB at real width);
  brief section 4 lesson "mem_need counted from the arrays held at once" (the comparisons lesson: a stage reporting
  1.6 GB while needing 5-7.5 GB). The delivery left `test_scale --stages map` DEFERRED and calibrated need() on the
  fixture only (G 1,222, where the 0.25 GB interpreter term hides the per-token slope).
- Check (two sizes, same code, run_stage called directly; `review/map/tools/run_map.py`, `phases.py`, `need.py`):

  | OUT | G | D | page + parts | xref.js | measured peak RSS | need() mem |
  |---|---|---|---|---|---|---|
  | `review/map/fxnov` (seed-0 fixture) | 1,222 | 283 | 3.89 MB | 1.35 MB | 0.310 GB | 0.370 GB |
  | `review/map/g5k/out` (generator `--extra-tokens 4000 --zero-read-tokens 50 --low-read-tokens 50`, pipeline to validate) | 5,322 | 283 | 16.3 MB | 6.04 MB | 0.552 GB | 0.435 GB |

  Through the cli as test_scale measures it (`python -m tahoemap map ... --memory-gb 6`, process peak,
  `review/map/tools/peak.py`): G 1,222 0.302 GB, G 5,322 0.574 GB (vault ran; page 16.5 MB): slope 66 KB per
  token, about 4.4 GB at G 62,713.
  At G 5,322 the peak already exceeds need() (0.552 > 0.435; the contract bound 1.10 x 0.435 + 0.10 = 0.578 is met by
  0.026 GB only; with the parts path forced, `write_all(inline_max=1, part_max=4)`, 5 parts: Phase D RSS 0.472 GB,
  peak 0.473 GB, so the slope is not the inline write). Slope: (0.552 - 0.310) / 4,100 = 59 KB per token measured against (0.435 - 0.370) / 4,100 = 16 KB
  per token in need(). Linear extrapolation to G 62,713: 0.310 + 61,491 x 59 KB = about 3.9 GB, against
  need(REAL_DIMS) = 1.49 GB (bound 1.74 GB): test_scale's memory block would FAIL. Phase split at G 5,322 (current
  RSS): Phase A 0.190, Phase B 0.383, Phase D 0.452, write peak 0.527 GB; tracemalloc: 72.5 MB of live Python
  objects after Phase D (13 KB per token, mostly per-row flag lists `html_map.py:462/464`, `806`, `885-886` and the
  xref lists `1245-1268`) and a write peak of 193 MB for a 16 MB inline page (about 7.5 copies of the page text in
  `layout()`, `obj()`, `_js_safe`, the `TAHOE_MAP_PART(`/template concatenations and `encode`).
- Fix: (1) cut the per-row Python objects: code flag ids at the block (a stable code per registry id, e.g. the index
  in `sorted(flags.registry())`, written into `flag_list` with only the used ids listed) instead of keeping one list
  per shown row until `finish()`; keep `FlagCodes.records` and `xpairs` as int64 numpy arrays per block; (2) write
  each part from the joined block strings straight to the file handle (`fh.write(prefix); for piece: fh.write(
  piece.encode())`, sha256 updated per piece) instead of building text, its `TAHOE_MAP_PART` copy and its bytes; the
  inline case likewise writes the template halves and the data pieces; (3) recalibrate need() with a per-token term
  measured at two sizes (as above, D and L at their fixture values; add the gene_dd block at real D), and run
  `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages map` (it needs 35 GB free; if the machine cannot,
  run the map stage on a G >= 15,000 generator output and record the three points in the delivery).

## Responses (fix step)

Fix step of the builder on `obj/map` (from e1dea62d). Every run used `TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6`;
the work folder W is `/tmp/claude-0/s/755430931814/scratchpad/work/map` (notes `plan/notes/map.md`). Each finding was
reproduced on the reviewed code before the fix: W/headsrc is a copy of e1dea62d with the new `tests/test_map.py`,
W/dev_headout the fixture output with the reviewed page.

### MAP-R1 - fixed

- Reproduced: the new `test_map::twins` on the reviewed code and page FAILs with 12 problems: `lines.response_sd: the
  twin response_sd_W0 of tables/line_effects.parquet is not in the page data`; `lines.best_up_z` / `best_down_z`: the
  twins `best_up_unscaled_z` / `best_down_unscaled_z` (the second twin line_effects declares: the drug-dose chosen on
  the unscaled per-line z) not in the data; `line_dd.sel_z`, `n_genes`, `abundance_z`, `log2_rel_abundance`: their
  twins not in the data; their declarations and page cells missing.
- Fix (`tahoemap/html_map.py`, `tahoemap/schema_parts/map.py`): `LINE_COLS` holds `response_sd_W0` and
  `best_{up,down}_unscaled_dd`, `_n_tied`, `_unscaled_z`; `_line_dd` reads `sel_z_unscaled`, `n_genes_unscaled`,
  `abundance_z_uncorrected`, `log2_rel_abundance_uncorrected` (`LINE_DD_COLS`) into `line_dd`; the INNER_SPECS
  declare each with `twin_of` (lines: response_sd_W0 -> response_sd, best_*_unscaled_z -> best_*_z; line_dd: the
  four); the page prints `twin(LN.response_sd[r], LN.response_sd_W0[r])` (header `response_sd (W0)`), the best cell
  `[chosen on unscaled: dd, z_unscaled]` in brackets after the best drug-dose, and in the line card `sel_z (unscaled)`,
  `n_genes (unscaled)`, `abundance_z (uncorrected)`, `log2_rel_abundance (uncorrected)`.
- Test: `test_map::twins` now walks `TWIN_SOURCES` (each page data key with the input FileSpecs its columns come from,
  renames of drugs' log10_q / n_lines included): for every page column taken from an input, each twin the input
  declares for it (role twin, `twin_of`) must be in the page data, declared with that `twin_of` in INNER_SPECS, and
  printed by the page script within 420 characters after the value (the same cell); plus the hard-coded cells, five
  added. On the fix: PASS, "35 twin columns and page cells, each beside its value; 25 twins of the inputs' shown
  columns in the data, declared and printed beside their values". On the reviewed code: FAIL (12 problems, above).

### MAP-R2 - fixed

- Reproduced (W/tools/repro_r2.py: a copy of the fixture with col 100's embed row removed and NaN x, y, and col
  101's tables/genes row removed; built with the reviewed code): data `n_responsive_contexts` -1 (col 100),
  `n_dd_with_value`, `n_dd_up`, `n_dd_down`, `n_lines_expressing` -1 (col 101); card text `n_responsive_contexts = -1
  (no row in embed/genes.parquet)` and `n_dd_with_value -1`, `n_lines_expressing (flag tally) -1`.
- Fix: `_int_or_null_tokens` writes `null` for NaN in every integer column read as float (genes: n_dd_with_value,
  n_dd_up, n_dd_down and their twins, n_lines_expressing, n_responsive_contexts, why (null only for a NaN value; -3
  stays the code of the absent embed row); lines: the counts, best_*_dd / best_*_unscaled_dd (-1 as stored = none,
  NaN = null), the n_tied columns; line_dd n_genes and n_genes_unscaled; dd n_genes_* and n_wells). The page prints
  null as `no value` (`iv()`; `fmt()` already did for floats; the best cell tells null (`no value`) from -1 (`none`)).
  INNER_SPECS declare these columns nullable with "null when the source row or value is absent".
- Same copy with the fix: data null; card text `n_responsive_contexts = no value (no row in embed/genes.parquet)`,
  `n_dd_with_value no value`, `n_lines_expressing (flag tally) no value`.
- Test: `test_map::absent_values` (new): on a copy of OUT with an absent embed row (and NaN x, y), an absent
  tables/genes row, 3 NaN sel_z of the first line and 2 NaN response_sd of col 5, the data hold null (never -1; why
  -3 kept), no negative value in the count columns, and the browser card prints `no value` (not `= -1`). PASS on the
  fix; on the reviewed code it fails.

### MAP-R3 - fixed

- Reproduced with the reviewed `_comp_rank` / `_tied_beyond` on the composite key `tot * 1e6 + sd` for response_sd
  float32 neighbours of 0.3 at n_dd_up + n_dd_down = 2,000 (plus an equal pair and 0.2): ranks [1, 1, 1, 4] and 2 rows
  tied beyond row 1, though the sort ordered the first two rows.
- Fix: `_same_as_previous(groups, keys)` compares each order key on its own; `_comp_rank` and `_tied_beyond` take a
  tuple of key arrays (drug lists: (z,); line card: (sel_z,); lines: (n_dd_up + n_dd_down, response_sd)). The same
  case gives ranks [1, 2, 2, 4] and 0 rows tied beyond row 1.
- Tests: `test_map::tie_keys` (new; asserts the composite sum cannot tell the two values apart, then the ranks
  [1, 2, 2, 4] and the ties beyond rows 1 and 2); `test_map::caps` now recomputes every token's line ranks and
  `lines_tied_beyond` from line_effects comparing the (n_dd_up + n_dd_down, response_sd) pairs exactly (1,222 tokens,
  PASS).

### MAP-R4 - fixed

- Reproduced: the reviewed data have no NaN count for the line card or the Lines list (`lines_meta` has line_dd_n
  only, `genes` has lines_n only); the reviewed page prints `kOfN(rows.length, nrow, ...)` and `kOfN(rows.length,
  GN.lines_n[c], ...)` with nothing after.
- Fix: `_line_dd` counts NaN sel_z per line (`lines_meta.line_dd_nan`), `_line_block` counts per token the
  line_effects rows with a NaN order value (n_dd_up + n_dd_down or response_sd; `genes.lines_nan`); both declared in
  INNER_SPECS; the page prints `, n NaN` after the k of N (`nanOf()`, as the module card), and the definitions say
  that NaN rows sort last.
- Tests: `test_map::caps` checks `lines_nan` and `line_dd_nan` against the source files for every token and line;
  `test_map::absent_values` sets 3 sel_z NaN for the first line and 2 response_sd NaN for col 5 and checks the counts
  (3 and 2), that those lines sort last among the shown, and that the browser prints `, 3 NaN` on the line card and
  `, 2 NaN` on the Lines k of N line.

### MAP-R5 - fixed

- Reproduced at a larger size than the review's: a generator output with G 15,422 (`--extra-tokens 14000
  --zero-read-tokens 100 --low-read-tokens 100`, seed 0, D 283, L 18, K 32, 352 modules, 180,017 edges; pipeline to
  vault: W/scale/run_pipe.sh) and the seed-0 fixture (G 1,222). The reviewed code (W/headsrc) through the cli
  (`python -m tahoemap map --out OUT --memory-gb 6`, process peak, W/tools/peak.py, as test_scale measures): 0.785 GB
  at G 15,422 against need() 0.59 GB printed by the preflight (the contract bound 1.10 x 0.59 + 0.10 = 0.75 GB is
  exceeded); `run_stage` alone (W/tools/run_map.py, no vault): 0.335 GB at G 1,222 and 0.815 GB at G 15,422, 33.8 KB
  per token.
- Fix (`tahoemap/html_map.py`):
  1. flag ids are no longer kept as one Python list per shown row: `FlagCodes.note` codes each block's rows at once
     into a `Csr` (two int arrays; code = the index of the id in the sorted registry, mapped to the flag_list codes
     when the tables are finished, so the output is unchanged), record flag positions are int arrays per call,
     `xpairs` an int64 array per block, the xref flag rows `(level, k1, k2, Csr)` arrays (`Builder.note_rows`);
  2. xref.js columns are `Col` objects (numpy arrays, Series, Csr) encoded in chunks of 65,536 values
     (`json_pieces`), and the page, every part and xref.js are written piece by piece with their bytes and sha256
     counted on the way (`write_all`, `obj_pieces`, `Table.pieces`): no whole text of the page, a part or xref.js,
     and no TAHOE_MAP_PART / template copy, is built;
  3. `run_stage` decodes Arrow data on one thread into the system allocator (`arrow_reads_lean`, restored after the
     stage): with the default pool and one decode thread per CPU the freed read blocks stayed with the process (reads
     alone: +86 MB over the fixture's 5 blocks; +27 MB with the change);
  4. `need()` recalibrated from measured peaks: `M_BASE_GB` 0.15, `M_TOKEN_B` 7,000 B per token, `M_BLOCK_ROW_B`
     250 B per row of a read block (256 x D gene_dd rows; measured with read blocks of 1,024 tokens: +48 MB for 3 x 256
     x 283 more rows), `M_EDGE_B` 64, the page text in blocks (page bytes), record positions, tour; `B_GENE` 3,050 B
     (the twins of MAP-R1 and the vault paths); the record-position estimate without flag files 10 per token
     (measured 0.5-1.2).
  The output is byte-identical to the code before items 1-3 (W/tools/gen2.py on the fixture: page, xref.js, index.json
  inline and with forced parts, 17 files equal).
- Measured with the fix (cli, process peak; need() as the preflight prints it with opts.out):

  | OUT | G | reviewed code | fixed code | need() | bound 1.10 x need + 0.10 |
  |---|---|---|---|---|---|
  | W/seed0 (copy of run_tests out_seed0) | 1,222 | 0.302 GB (review's fx) | 0.200-0.219 GB | 0.262 GB | 0.388 GB |
  | W/dev/out (amend-r6 base) | 1,222 | 0.335 GB (run_stage) | 0.219 GB | 0.262 GB | 0.388 GB |
  | W/scale/g5k/out (`--extra-tokens 3900`, 100 + 100) | 5,322 | 0.583 GB | 0.293 GB | 0.309 GB | 0.440 GB |
  | W/scale/g15k/out | 15,422 | 0.785 GB | 0.369 GB | 0.423 GB | 0.566 GB |

  Each peak is at or below need() (W/tools/measure.py, which runs the phases as run_stage does, gives 0.224, 0.307
  and 0.378 GB). The first fit on G 1,222 and 15,422 alone (base 0.115 GB) left need() 0.274 GB under the 0.293 GB
  of G 5,322: the allocator's share of the freed read blocks ramps with the number of blocks (Phase B growth beyond
  the page text 71, 107, 98 MB), so the base term is 0.15 GB. Slope with the fix: (0.369 - 0.219) / 14,200 = 10.6 KB
  per token (reviewed: 34 KB through the cli, 33.8 KB with run_stage). Linear extrapolation to G 62,713: 0.219 +
  61,491 x 10.6 KB = 0.87 GB, plus the read block at real D (+0.05 GB) about 0.92 GB, against need(REAL_DIMS)
  1.06 GB (bound 1.27 GB; need <= 3 x 0.92 + 0.5 holds).
  tracemalloc at G 15,422: 90.4 MB of live Python objects after Phase D, 47.2 MB of them the page text in blocks;
  write peak 99.4 MB traced (+9 MB over the live objects; the reviewed code's write peak was 7.5 page copies).
  Disk at G 15,422: page and parts 49,936,336 B against need 51,190,715 B (+2.5 %), xref.js 15,854,180 B against
  16,266,870 B (+2.6 %); at G 5,322: 17,269,204 B against 17,825,376 B, xref.js 6,041,181 B against 5,661,870 B
  (-6.3 %); all inside 10 % + 1 MB.
- `TAHOEMAP_TEST_CHUNKS=min tests/test_scale.py --stages map` itself was not run: its precheck asks 35 GB free and the
  machine had 8-12 GB free during the fix step (shared with the lookups builder). The three generator points above
  stand in for it (delivery, section 8).
- Tests: the scale numbers above (W/tools/measure.py, run_map.py, peak.py, phases.py); `test_map` 17 PASS on the
  fixture and on G 15,422 (data in 2 parts, 62,826 lists checked by caps, browser on 15,422 tokens); the parts check
  now allows a part above its forced limit only when it holds one item (the edges table of 180,017 rows at G 15,422).
