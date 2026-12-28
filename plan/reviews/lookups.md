# Independent review: package lookups (round 7)

Branch `obj/lookups` at 3241bf08 (worktree /tmp/claude-0/s/755430931814/scratchpad/wt/lookups), reviewed read-only.
Inputs read: plan/brief.md, plan/spec/read/lookups.md (5.1-5.4, R1-R19, Part E items), contract 1, 8, 9, the delivery
plan/deliveries/lookups.md, the diff finalized...obj/lookups (query.py, schema part, test_lookups, retire file,
requests). Every run below used `TAHOEMAP_TEST_MEMORY_GB=6`; OUT = a hard-link copy of the rt2 fixture
`out_seed0` (seed 0, G 1,222, D 283, L 18) in the scratch folder `review/lookups/out`.

Checked and found correct (no finding):
- 20 look-ups (gene x6 incl. `--single-lines --top all`, drug x4, line x3 incl. an unknown name, pair stored and
  unstored, module 0 and 29, similar, signature, signature --lines; `tools/battery.py`): exit codes as 5.1, 0 hits of
  `common.BANNED_WORDS` in every text; query.py, the schema part and test_lookups have no banned word, no model
  name, no line over 120 characters.
- Recomputed from the arrays with own code: G3 / G4 of col 5 (order by z then dd, N = 146 / 137, values); the
  unstored pair (5, 600): cos, rank among a (929) and among b (1012), both half cosines, per-line r of line 8 (all and
  fit set), pooled r and its fit twin; 300 random stored relations rows through `_computed_pair`: cos, fdr,
  half_rule_code, same_sign_halves, halves and rank all equal (0 differ); module 29 lines by mean abs
  module_line_z (order, values, fit twin); signature s of 3 up + 1 down tokens equal for every row, p within the
  sampling error of an own 20,000-set null (e.g. dd 25: 0.0040 vs 0.0040, dd 99: 0.0080 vs 0.0097).
- `tests/test_lookups.py` (16 checks, peak_real_width left out): 16 PASS on the copy.
- No row, order, cut or seed depends on a label or a flag in query.py (signature seed from sorted cols; deciles ties
  by col; every order with the key last; flags only in `Flags` cells / `Flags:` lines; `_flag_headers` renames only
  columns whose FileSpec role is a flag role: 9 headers checked against the schema). The P-variant differences in the
  builder's logs are tie-group member order only (own diff of the 745 logged text pairs).

## F1 - major - tahoemap/query.py:1013 (cmd_signature), :921-934 (null_scores); surfaces.array_rows
Rule: 70-surfaces 5.3 / 5.4 (signature 0.6 GB at REAL_DIMS; peak below 0.7 GB for every command), scale at real
size.
Problem: the null needs the DD_z columns of every token drawn into any of the 1,000 null sets; with a signature of a
few hundred tokens that is nearly every token, read through `surfaces.array_rows(out, DD_Z, cols=need)`, which
copies twice (the fancy index `a[:, cols]` is already a copy, then `np.array(x, copy=True)`) while the mapped pages
are touched, and `null_scores` then holds float64 blocks of D x 64 x |side| plus an equal `np.where` copy.
`test_lookups::peak_real_width` measures only 3 up + 1 down tokens.
Check: synthetic legacy-layout OUT (D 1,132; `review/lookups/tools/mkwide.py`, peak RSS of the child by
`tools/peak.py`): G 62,713: 3 + 1 tokens 0.455 GB 2.7 s; 200 up + 200 down 0.983 GB 10.1 s; 500 up 1.191 GB
11.2 s. G 31,357, 200 + 200: 0.608 GB 7.1 s. Slope about 12 bytes per (drug-dose, token) of the pool: about three
float32 copies of the needed columns.
Fix: read the needed columns into one preallocated float32 array in row blocks (for each block of drug-doses
`a[r0:r1][:, need]` written into `Zc[r0:r1]`, map closed after the loop), clip in place; in `null_scores` size the
block from a byte budget (`block = max(1, budget // (D * max(|U|, |W|) * 8 * 2))`, budget about 64 MB) and use
`np.nansum` / `np.isfinite(...).sum` without the extra `np.where` copy; add a 200 + 200 token signature to
`peak_real_width` (bound 0.7 GB).

## F2 - major - tahoemap/query.py:1126-1159 (_narrow)
Rule: R9 / D1 (a corrected value is shown with its twin in the next column), 5.1.
Problem: on a terminal without `--wide`, `_narrow` keeps columns left to right while they fit and drops the rest one
by one, so a corrected column is kept while its twin, two columns later, is dropped. The dropped names are listed,
but the default interactive output shows corrected values alone.
Check: `query.run('out', 'gene', ['col:5'], ...)` with a tty of 120 columns: G3 / G4 keep `z` and `call` and leave
out their twins `z_unscaled` and `call_unscaled` ("10 of 22 columns left out for width: z_unscaled, log10_q_up, ...");
G5 keeps `n_dd_down` without `n_dd_down_unscaled`; the vector-space row keeps `n_sig_drugdoses` without
`n_sig_drugdoses_unscaled`.
Fix: in `_narrow` treat a value and its twins as one unit (the twin columns of `S.with_twins` / the FileSpec role
`twin`, and the `_W0`, `_unscaled`, `_uncorrected`, `_unclipped` names that follow a kept column): keep or leave out
the unit as a whole, so no corrected column is printed without its twin; test in `columns_named_when_dropped` that
every kept column with a twin in the section keeps the twin.

## F3 - major - tahoemap/query.py:1090-1123 (_signature_lines), :1018-1029 (p)
Rule: D1 (every corrected value has its uncorrected twin), R9.
Problem: the per-line score `s_line` is computed on `tensor/DDL_z.npy` (after the plate factor) and printed without a
twin, although `tensor/DDL_z_unscaled.npy` exists in every converted output (the main list has `s` / `s_unscaled`).
The signature p (and its order and the `p <= sig_p` count) is given for DD_z only; no p on DD_z_unscaled.
Check: `signature --up col:5 --lines` on the fixture (`bat/19_signature.txt`): per-line tables hold `s_line`,
`n_up_measured`, `n_down_measured`, no unscaled column; `ls out/tensor` shows DDL_z_unscaled.npy.
Fix: in `_signature_lines` read the same rows of `DDL_Z_U` (when present) and add `s_line_unscaled` beside `s_line`
(order unchanged: by s_line); in `cmd_signature` compute `p_unscaled` with the same null sets on the needed columns
of DD_z_unscaled (read after `del Zc`, so the peak does not grow) and print it beside `p`.

## F4 - minor - tahoemap/query.py:1162-1182 (_xref_text), :1233-1245 (render)
Rule: R5 (each output carries one legend of the ids it shows: id, rule with thresholds, level, stage).
Problem: the legend is built by `surfaces.to_markdown` from the non-xref sections' `flag_ids`; ids printed in
cross-reference blocks (`Flags: <ids> (ids set at the rows of this cross-reference block)`) and the ids on the
comparisons rows (the C section has no `flag_ids`) get no legend line.
Check: on the 20 battery texts, ids shown vs `Flags: <id>: ` legend lines: 11 texts miss ids, e.g. every gene
look-up misses 4-7 (`dd_cells_var_p_ge`, `resp_test_flagged_dd_share_ge`, `resp_test_linewide_share_ge`, ...), every
drug look-up 2 (`cells_test_side_lines_lt`, `sel_test_side_lines_lt`), line look-ups 1
(`geno_unit_heavy_lines_ratio_ge`, set in the X9 block).
Fix: in `render`, collect the ids of the xref sections (`s.flag_ids`) and the ids on the `Flags:` lines of the C
section text, and print `S.flag_legend(missing, out)` for those not already in the legend (after the xref blocks; the
lines start `Flags:`, so inert modes read them as flag text); add a check to `test_lookups` that every id shown has
a legend line.

## F5 - minor - tahoemap/query.py:902-919 (null_sets), :921-934 (null_scores), note at :1073
Rule: 5.3 (null sets of the sizes of the query sets), text states the computation.
Problem: when a decile pool holds fewer tokens than the query tokens of that decile, `null_sets` gives -1 for those
members and `null_scores` drops them from the means, so the null set is smaller than the query set and every null is
finite; the printed note says "a pool smaller than its query tokens gives NaN nulls".
Check: `null_sets(dec, [0, 1, 20, 21], [], 5, 123)` with decile 1 holding 3 tokens (pool 1 after the query tokens):
rows `[3 6 -1 -1]`, null scores 100 % finite, null 0 = mean of the 2 drawn members (0.70445).
Fix: set every null of a set with a -1 member to NaN (`X[:, sub < 0]` -> mark the whole set: `acc[:, (sub < 0).any(1)]
= nan`), so p counts only full-size sets (`n_null_finite` shows the count); keep the note.

## F6 - minor - tahoemap/query.py:1050, :1118, :613, :838-842
Rule: R3 (`k_of_n(k, N, path)`: path = the file that holds all N rows).
Problem: lists computed on display name an input array as the place of all N rows: the signature lists "25 of 139
(all: atlas/effects/DD_z.npy)", per-line agreement "15 of 18 (all: tensor/DDL_lfc.npy)", module mean abs z
(graph/module_line_z.npy), signature per line (tensor/DDL_z.npy). Those files hold the inputs, not the scores, r or
means of the list.
Fix: pass `path=None` for computed lists and end the k-of-N note with "--top all lists every row" (as `_no_match`
does), or name the computation ("all: --top all").

## F7 - minor - plan/deliveries/lookups.md section 7 item 6; tests/test_lookups.py:845-927
Rule: contract 9 / 70-surfaces 8.2 (`test_scale --lookups`: time and RSS within 5.4 at real size).
Problem: `test_scale --lookups` was skipped (disk); its stand-in `peak_real_width` runs gene, drug and line on a
legacy-layout output with D = 60 (not 1,132), so the converted readers (gene_dd row groups, `surface_parts`,
`surfaces._level_ids`, `comparisons_view` rows) are not measured at real size, and the signature only with 4
tokens (F1). The delivery reports these numbers as the real-width measurement without saying the layout and D.
Fix: state in the delivery that gene / drug / line were measured on the legacy layout at D = 60; run `test_scale
--lookups` in the integration round (record it in `plan/requests/lookups--final.md`), with the request lookups--7
applied first (a gene look-up spends 16.5 of 18 s in `_level_ids` on dense pair flags).

# Answers of the builder (fix step)

Every finding was reproduced first, fixed in query.py (or the delivery / request files for F7), and covered by a
check that fails on the code of 3241bf08 and passes now (old code run with the new test: `git show HEAD:query.py`
swapped in). Numbers with `TAHOEMAP_TEST_MEMORY_GB=6` on the rt2 fixture (`/tmp/tahoemap_test_5c588e41/out_seed0`)
and on the synthetic legacy OUT of the review's `tools/mkwide.py` (G 62,713, D 1,132).

## F1 - fixed (commit 4f7b9f99, with F3)
Reproduced with the review's `peak.py`: 3 + 1 tokens 0.453 GB, 200 + 200 0.980 GB 11.2 s, 500 up 1.191 GB 13.0 s.
Fix: `query._array_part(out, rel, rows, cols)` reads `a[rows][:, cols]` into one preallocated array in blocks of rows
(each block opens and closes its own memory map, about 32 MB of mapped rows at a time), so the needed DD_z columns are
one float32 copy, clipped in place; `null_scores` gathers the members of every null set one drug-dose row at a time
(`np.take` on the row: n_null x |side| values, no D x block x |side| float64 block and no `np.where` copy);
`null_sets` finds each decile pool's draws by a partition (`_smallest_k`: equal to the first columns of the stable
argsort, checked on 300 random and tied matrices; 4.1 s of the 200 + 200 run was the full argsort). The values are
unchanged: s, p, n_null_finite and the counts of the old and new code are equal for all 283 drug-doses of a fixture
signature. Now: 3 + 1 tokens 0.249 GB 1.2 s; 200 + 200 0.479 GB 7.2 s; 500 up 0.484 GB 8.3 s (the p_unscaled pass of
F3 included). Check: `peak_real_width` adds a signature of 200 up + 200 down tokens over every decile with `--lines`
(every line, sparse DDL_z / DDL_z_unscaled) at G 62,713, D 1,132: 0.490 GB 6.1 s, bound 0.7 GB (old code: 1.006 GB,
FAIL).

## F2 - fixed (commit 9e0f0e1d)
Reproduced: at width 120 G3 / G4 kept z and call without z_unscaled / call_unscaled; at width 70 G2 kept n_call_plus
without n_call_unscaled_plus. Fix: `query.twin_units(cols, path)` groups a value with its twins (the FileSpec's
`twin_of`, and the columns whose name with each twin mark `_unscaled`, `_uncorrected`, `_unclipped`, `_with_broad`,
`_W0` taken out is the value's name: z / z_unscaled, n_call_plus / n_call_unscaled_plus, best_up_z /
best_up_unscaled_z); `_narrow` keeps or leaves out a unit as a whole and names every left-out column as before.
Check: `columns_named_when_dropped` now runs every command's sections at widths 70 and 120 and checks each (value,
twin) pair (FileSpec twin_of or name + mark): 524 cases of 11 commands, 0 split (old code: 98 split, FAIL). Request
lookups--2 now asks surfaces-base to move `twin_units` with `_narrow`.

## F3 - fixed (commit 4f7b9f99, with F1)
Reproduced: `signature --up col:5 --lines` printed s_line only; no p on DD_z_unscaled. Fix: the signature lists give
every value with its `_unscaled` twin in the next column: s / s_unscaled, p / p_unscaled (the same null sets on the
needed DD_z_unscaled columns, read after the DD_z copy is freed: the peak does not grow), n_null_finite, n_up /
n_down measured (DD_z_unscaled) and n_up / n_down called (DD_call_unscaled); `--lines` gives s_line_unscaled on
tensor/DDL_z_unscaled (and the measured counts' twins); the order stays by s_line. Check: `signature_null` recomputes
s, p, s_unscaled, p_unscaled of the first rows of both lists and s_line, s_line_unscaled of 6 per-line rows with a
direct float64 loop (24 rows, 0 differ; old code: KeyError p_unscaled, FAIL).

## F4 - fixed (commit ec9b1f9c)
Reproduced with the review's battery (20 texts): 11 texts show ids without a legend line (same ids as the review).
Fix: `query.render` collects the ids of the cross-reference blocks (`flag_ids`) and the ids on the comparisons rows'
`Flags:` lines (`_ids_beyond_legend`) and prints `surfaces.flag_legend` for those not already in the legend, after
the comparisons and before the cross-reference blocks (lines `Flags: <id>: <rule>; thresholds ...; level ...; stage
...`). Check: new `legend_complete`: on 34 look-up texts every id shown (Flags cells, comparisons and xref `Flags:`
lines) has exactly one legend line: 241 (text, id), 0 problems (old code: 26 texts with ids lacking a line, FAIL);
the review's battery: 0 of 20 texts.

## F5 - fixed (commit d39e78ee)
Reproduced: `null_sets(dec, [0, 1, 20, 21], [], 5, 123)` with a 3-token decile gives rows `[3 6 -1 -1]` and 100 %
finite nulls (null 0 = the mean of 2 members). Fix: `null_scores` sets every null of a set pair with a -1 member to
NaN (a null set always has the query set's size); `p_values` gives NaN when no null is finite (it gave 1/1); the
note says so (`n_null_finite counts the others; p NaN when none`). Check: `signature_null` runs that case: every
null NaN, n_null_finite 0, p NaN, and a pool large enough gives finite nulls (old code: 20 finite nulls, p 0.167,
FAIL).

## F6 - fixed (commit 24989061)
Reproduced: `3 of 18 (all: tensor/DDL_lfc.npy)` (pair per-line r), `3 of 158 (all: atlas/effects/DD_z.npy)`
(signature), the module mean abs z lists (graph/module_line_z.npy). Fix: `query._computed(sec)`: a list computed on
display has `path` None (its k-of-N line names no file) and, when rows are left out, its note ends `--top all lists
every row (computed on display: no file holds these rows)`; the signature per-line note says `--top all lists every
drug-dose of each line`. Applied to pair per-line r, both module mean abs z lists, both signature lists and the
per-line scores (the input arrays stay named in the titles and notes). Check: new `computed_lists` at --top 3:
7 computed lists, no `(all: ...)`, the `--top all` sentence present (old code: 12 problems, FAIL).

## F7 - fixed (commit fb41c826 and the delivery)
The delivery's row 6 and section 10 now say that `peak_real_width` is a stand-in on synthetic LEGACY-layout outputs
(gene, drug, line at D = 60; pair and signature at D = 1,132) and that the converted readers are not measured at real
size; `plan/requests/lookups--final.md` records that `test_scale --lookups` runs in the integration round after
lookups--7 is applied; `peak_real_width` names the layout in its result line and now includes the 200 + 200 token
signature with --lines (F1).
