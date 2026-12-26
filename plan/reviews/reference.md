# Review: package `reference` (obj/reference, head d4aba045)

Independent review against plan/brief.md, plan/spec/read/reference.md, contract sections 1, 8, 9 and the delivery.
Scratch work: the review scratch folder (tools/gen.py builds synthetic inputs and a full
source cache at a size factor; tools/phases.py runs the stage offline on that cache with the peak RSS of every phase
(VmHWM reset through /proc/self/clear_refs); tools/recompute.py recomputes outputs with independent code). Every run
with TAHOEMAP_TEST_MEMORY_GB=6 and `memory_gb=6`.

Checks that found no problem:
- `python3 tests/test_reference.py`: 22 PASS, 1 SKIP (output_fixture needs a fixture run).
- Recomputation at real size (G 62,713; STRING 13.72 M lines / 6.86 M links; Compara 3.0 M rows / 1.5 M pairs; HGNC
  45,000; log `recompute100.log`): string_links (every link, max score, n_directed_rows) identical; compara_pairs
  (2,000 sampled pairs: identity_ab/ba, n_rows, homology_types) 0 different; genes.parquet HGNC steps 0/1, hgnc_ids,
  n_hgnc_records, hgnc_record_n_tokens 0 different of 62,713; coords step 0 (lowest gene_id) 0 different; drugs
  metadata join 0 different; hallmark member cols 0 different of 3,000; the approval-note column absent from drugs.parquet.
- Banned words: no hit in outputs, docs, docstrings or registry text beyond identifiers (`mechanism_*` source field
  names and `tahoemap/mechanisms.py` paths, declared in SOURCE_IDENTIFIERS or role xref).
- Files changed are the owned list; no Python line over 120; flags written only into flag units; AI-compiled lists
  off (EMPTY_RULES, drug_classes.parquet 0 rows).

## REF-R1 - major - `reference.need` memory is 6.5 x below the measured peak at real size

- File: `tahoemap/reference.py` `need` (lines 2206-2236), `compara_pairs` (1607-1629), `read_compara` (669-678),
  `string_links` (1565-1604); `docs/reference.md` (memory paragraph); delivery section 7.
- Rule: contract 9.6 (peak RSS <= 1.10 x mem_need + 0.10 GB) and brief section 4 ("mem_need counted from the arrays
  held at once"; "memory of every call counted").
- Problem: `need` has no hold for the Compara phase at all; `n_pairs` is always `COMPARA_PAIRS_PLAN`, not taken from
  the cache. `compara_pairs` holds every paralogue row as Python strings (`_compara_rows` builds a list of 5-string
  lists, then an object DataFrame, then object `np.where` copies and a two-key object groupby with a Python lambda per
  pair) and writes `cols_a` / `cols_b` as one numpy array object per row. The STRING hold counts `n_links x 26` with
  n_links the unique links (6.86 M), but `string_links` holds every directed line (13.72 M) in A/B/S, their
  concatenation, the lexsort index and the sorted copies. The read block is counted as 64 MB, but the block is
  `chunk_size(memory_gb, 200, 2_000_000)` = 2,000,000 lines of two Python-string columns (about 0.3 GB at 6 GB).
  The delivery's scale run was offline with the fixture cache (no HGNC, STRING or Compara file), so none of these
  phases was measured.
- Check: `TAHOEMAP_TEST_MEMORY_GB=6 python3 tools/phases.py syn100 syn100/cache <worktree>` (logs `phases100.log`,
  `phases025.log`):

  | size factor | G | STRING lines | Compara rows | peak RSS | need memory | 1.1 x need + 0.1 |
  |---|---|---|---|---|---|---|
  | 0.25 | 15,678 | 3.43 M | 0.75 M | 1.139 GB | 0.295 GB | 0.425 GB (FAIL) |
  | 1.00 | 62,713 | 13.72 M | 3.00 M | 3.881 GB | 0.598 GB | 0.758 GB (FAIL) |

  Phase peaks at size 1.0: `string_links` 0.796 -> 1.461 GB (+0.665 GB against the 0.242 GB of the string and
  read-block holds); `compara_pairs` 1.037 -> 3.881 GB (+2.84 GB, about 950 B per row; hold 0); the RSS stays at
  2.2-2.5 GB after it, and `_legacy_gene_units` peaks at 3.32 GB; `_set_tables` +0.24 GB, `_gene_tables` +0.34 GB.
  Linear in the sizes (0.25 -> 1.0: 1.14 -> 3.88 GB).
- Fix: (1) `read_compara` / `compara_pairs`: read the filtered cache with `pd.read_csv(usecols=COMPARA_KEEP,
  dtype={...identity: float32}, chunksize=COMPARA_BLOCK_ROWS)`, factorize the gene ids once (`pd.factorize(...,
  sort=True)` keeps code-point order) to int32 codes, order the (lo, hi) code pairs with `np.lexsort`, take identities
  and `n_rows` with `np.maximum.reduceat` / `np.diff`, and the homology types as a bitmask over the factorized type
  codes (joined text per distinct mask); (2) build every `list<int32>` column (`cols_a`, `cols_b`, string_proteins
  `cols`, gene_set_members `cols` / `cols_matched_by`, gtf_genes `cols*`) as a pyarrow `ListArray.from_arrays(offsets,
  values)` instead of one numpy object per row; (3) in `need`, count a `compara` hold from the cached file's rows
  (sidecar `n_rows`, else `2 x COMPARA_PAIRS_PLAN`) at the measured bytes per row, the STRING hold per directed line
  (`n_rows` of the sidecar, else `2 x STRING_LINKS_PLAN`), the read block as block lines x measured bytes per line, and
  the holds alive across phases (genes frame, links and proteins frames during Compara and the legacy units);
  (4) re-measure at two sizes with a full synthetic cache (tools/gen.py, tools/phases.py) and add a test_reference check
  that runs the stage on a small full cache and asserts the 9.6 memory rule; update `docs/reference.md` and
  `TR::need_formula`.

## REF-R2 - major - `n_tokens_same_symbol` counts only first symbols, not its definition

- File: `tahoemap/reference.py` lines 1386-1388 (`_gene_tables`); flag `gene_symbol_on_tokens_ge`.
- Rule: correctness (the FileSpec definition "tokens whose Tahoe symbol list holds the token's first symbol", the flag
  definition "the token's first Tahoe symbol is carried by at least min_tokens tokens").
- Problem: the code counts tokens whose first symbol equals the token's first symbol (`value_counts` of
  `first_sym`); a token holding the symbol in a later position of its ';'-joined list is not counted, so the value is
  low and the flag is not set, while `symbol_tokens` (the rule the xref layer uses) reaches both tokens.
- Check: `_gene_tables` on tokens with symbols `["A;B", "B", "C"]`: `n_tokens_same_symbol` = [1, 1, 1];
  `symbol_tokens("B")` = [(0, 0), (1, 0)], so token 1 should hold 2 and carry `gene_symbol_on_tokens_ge`.
- Fix: count over every symbol of every token: `cnt = Counter(x.upper() for s in sym for x in set(map(str.upper, s)))`;
  `n_same = [cnt[s[0].upper()] if s else 0 for s in sym]` (equal to `len(idx.tahoe[first])`); add the case to
  `TR::hgnc_steps_many_to_one` or a new check.

## REF-R3 - minor - `disk_need` sizes of string_links and paralogues are off by 3 x

- File: `tahoemap/reference.py` `need` (disk dict, lines 2233-2245).
- Rule: contract 9.6 (output bytes within 10 % + 1 MB of `disk_bytes`).
- Problem: `string_links.parquet` is sized at `n_links x 10` B, `paralogues.parquet` at a fixed 6 MB; both depend on
  counts, not on source text. Measured at 6.86 M links and 1.5 M Compara pairs: string_links 21,626,150 B (3.15 B per
  link) against 68,600,000; paralogues 20,447,333 B (1,529,619 rows) against 6,000,000 (3.4 x under). `n_pairs` does
  not read the cached Compara file (spec 2.7: "STRING and Compara sizes from the cache when present").
- Check: `python3` per-file listing of `syn100/reference` against `need(REAL_DIMS, opts)` (this review, section REF-R1
  run).
- Fix: size string_links at about 4 B per link (or declare a `disk_bound`), paralogues at about 14 B per Compara pair,
  and take the pair count from the Compara cache sidecar (`n_rows / 2`) when present.

## REF-R4 - minor - source rows dropped without being written or counted

- File: `tahoemap/reference.py` `string_links` (1580: lines whose protein is not in the info file), `read_uniprot`
  (555: rows not marked reviewed), `read_ncbi` (614: later rows of a GeneID), `compara_pairs` (1618: rows with
  gene_a == gene_b).
- Rule: A4 (nothing removed; a removed record is at least counted and named), spec 2.4.9 ("Every link is written").
- Problem: STRING lines with an unknown protein are counted (`rows_skipped`) but their links are not written; UniProt,
  NCBI and Compara rows are dropped with `rows_skipped` 0 (`_set_n_rows(..., 0)`), so a reader cannot see them.
- Check: `TR::string_every_link` shows 4 lines read, 1 with an unknown protein, 2 links written; the other three are
  visible in the code lines named (n_rows set after the filter, skipped 0).
- Fix: append unknown STRING protein ids as extra `string_proteins` rows (after the info rows, `placed_by` -1) so every
  line becomes a link; count the dropped UniProt / NCBI / Compara rows in `rows_skipped` with their ids in
  `skipped_ids` (or keep them: NCBI summaries joined, Compara self rows as pairs with gene_a == gene_b).

## REF-R5 - minor - model name in a committed plan file

- File: `plan/deliveries/reference.md` line 7.
- Rule: no model names in code, docs or outputs (task rules; contract 8.5 step 4).
- Problem: the log folder is written as a scratch path that contains a model name.
- Check: the model-name grep of contract 8.5 step 4 over `git diff finalized...obj/reference` (one hit, this line).
- Fix: write the folder as `<work folder>/logs` (or a path relative to the work folder).

## Responses (fix step)

Every number below was measured with `TAHOEMAP_TEST_MEMORY_GB=6` and `memory_gb=6` on the same synthetic full caches
as the review (size factors 0.25 and 1.0), copied into the work folder (`<work folder>/syn`). The per-phase peaks
come from the review's phase tool with two more functions wrapped (logs `<work folder>/logs/fix_phases025_h.log`,
`fix_phases100_h.log`, `fix_phases100nc_h.log`). The outputs at size 0.25 are the same as before the fix, table by
table: every parquet file has the same rows and values. `sources.json` differs only in the new keys
`skipped_reason` and `proteins_not_in_info`.

### REF-R1 - fixed

- Reproduced: at size 1.0 the peak was 3.88 GB against a `need` of 0.598 GB, as reported. At size 0.25 it was 1.13
  GB against 0.295 GB.
- Fix 1, the arrays. Commits e4828405..ba1eb227.
  - `read_compara` and `compara_pairs` read the cache with pyarrow, in blocks of `COMPARA_READ_ROWS`. Gene and type
    names become first-seen codes, ranked in code-point order. The pairs are ordered with one int64 key, sorted in
    place. Identities come from `np.fmax.reduceat`, the types from a bit mask per pair (`np.bitwise_or.reduceat`),
    with one joined text per distinct mask. `n_rows` comes from `np.diff`.
  - `string_links` reads in blocks of `STRING_BLOCK_ROWS` lines. Each line is held as one int64 (lower index, higher
    index, score) and sorted once, in place.
  - Every `list<int32>` column is a pyarrow `ListArray` built from offsets and values: `cols_a` / `cols_b`,
    string_proteins `cols`, gene_set_members `cols` / `cols_matched_by`, and the gtf_genes and hgnc_symbols cols.
  - The legacy `string_pairs` and `paralogues` work in blocks. The token crosses use int32, and the text columns are
    Arrow `take`s.
  - Between phases the frames that are no longer needed are deleted, and the C heap and the Arrow pool are trimmed.
- Fix 2, `need`. Commit a9f61a74.
  - `need_phases` counts four phases, each with everything alive in it at once:
    - gene tables: the source tables plus `MEM_BYTES["gene_peak"]` per gene;
    - STRING: genes, gene sets, every links line as `MEM_BYTES["string_line"]`, and the read block
      (block lines x `STRING_ROW_HOLD`);
    - Compara: genes, gene sets, the links frame, every Compara row (`compara_row`), and the read block
      (block rows x `COMPARA_ROW_HOLD`);
    - legacy: genes, gene sets, links and Compara pairs frames, and the larger of the paralogue pairs and the
      string_pairs links.
  - `need` returns the holds of the largest phase. The counts come from the cache sidecars: after each read the run
    records `n_rows`, `n_links`, `n_pairs` or `n_members` there. STRING links and Compara pairs are taken as
    `n_rows / 2` when only `n_rows` is recorded. A file without counts is counted at `NEED_PLAN`: twice the planned
    links for STRING lines and twice the planned pairs for Compara rows.
  - Every per-unit constant was measured at both sizes, with about 15 % added.
- Check (the 9.6 rule: peak <= 1.10 x need + 0.10 GB and need <= 3 x peak + 0.5 GB):

  | size factor | peak RSS | need (sidecar counts) | 1.1 x need + 0.1 | result |
  |---|---|---|---|---|
  | 0.25 | 0.463 GB | 0.468 GB (peak phase Compara) | 0.615 | PASS |
  | 1.00 | 1.103 GB | 1.259 GB (peak phase legacy) | 1.485 | PASS |
  | 1.00 without Compara | 0.859 GB | 0.978 GB (peak phase legacy) | 1.176 | PASS |

  At size 1.0, `need` before the first run uses `NEED_PLAN` for the small sources and gives 1.267 GB.
  The phase peaks at size 1.0 against the need of each phase are:
  - gene tables: 0.668 GB against 0.764 GB;
  - STRING: 0.788 GB against 0.893 GB;
  - Compara: 0.965 GB against 1.148 GB;
  - legacy: 1.103 GB against 1.259 GB.
- Added checks:
  - `TR::memory_rule` writes a small full synthetic cache: 0.1 x every source, G 6,271, 1.37 M STRING lines,
    0.3 M Compara rows. It runs the stage twice in a fresh interpreter and measures VmHWM.
    - Run 1 uses plan counts and asserts the upper side: peak 0.320 GB against a need of 1.058 GB.
    - Run 2 uses the sidecar counts and asserts both sides: peak 0.324 GB against a need of 0.343 GB (limit 0.477).
    - With `TAHOEMAP_TEST_CHUNKS=min`, run 2 has a peak of 0.307 GB against a need of 0.300 GB (limit 0.430).
    - It also checks each output file: within its disk_bound, or within 10 % + 1 MB of its estimate.
  - `TR::need_formula` was rewritten for the phases and the sidecar counts.
  - `docs/reference.md` gives the phases and the 1.27 GB.

### REF-R2 - fixed

- Reproduced: tokens `["A;B", "B", "C"]` gave `n_tokens_same_symbol` [1, 1, 1].
- Fix (commit e4828405): the count covers every token whose ';' list holds the token's first symbol, case-folded. It
  equals the number of `symbol_tokens` hits with code 0.
- Added check: `TR::symbol_count_any_position`.
  - Symbols `["A;B", "B", "C", "b;A"]` give [2, 3, 1, 3], which equals `symbol_tokens`.
  - Flag `gene_symbol_on_tokens_ge` (>= 2) is set on tokens [0, 1, 3]; the dtype is int16.

### REF-R3 - fixed

- Reproduced: string_links was sized at 10 B per link and paralogues at a fixed 6 MB, and `n_pairs` was always the
  plan.
- Fix (commits a9f61a74 and ac35bb39):
  - `OUT_BYTES` sizes every file per unit. Each unit is a source count from the sidecars or a dimension. The values
    were measured at both sizes:
    - string_links: 3.2 B per link;
    - string_pairs: 2.3 B per link;
    - compara_pairs and paralogues: 14 B per Compara pair;
    - gene sets: 6 B per member;
    - gtf_genes: 46 B per GTF row; gene_coords: 27 B per GTF row;
    - hgnc_symbols: 30 B per HGNC record.
  - Each data-dependent file also gets a `disk_bound`. This covers the files with source texts (genes,
    annotations), the files that depend on scores, placement or tokens per gene, and the flag record files, which tlib
    sizes at one row per position.
  - `n_pairs` comes from the Compara sidecar (`n_pairs`, else `n_rows / 2`).
- Check at size 1.0 (sidecar counts):

  | file | measured | need |
  |---|---|---|
  | string_links | 21,626,150 B | 21,952,000 B |
  | string_pairs | 15,701,974 B | 15,778,000 B |
  | compara_pairs | 20,330,533 B | 21,000,000 B |
  | paralogues | 20,447,313 B | 21,000,000 B |

  Every file is within 10 % + 1 MB of its estimate or within its bound. The same holds at size 0.25 (log
  `fix_phases025_h.log`).
- The by-hand run of test_scale's steps (G 62,719, offline fixture cache, `TAHOEMAP_TEST_CHUNKS=min`; delivery
  section 7) now passes the disk rule. The 22 keys with a bound are within it, and the other keys come to 0.002 GB
  against 0.002 GB. At delivery that run failed it: 4.7 MB against 124 MB. The memory rule passes too: peak 0.323 GB
  against a need of 0.638 GB.
- Added checks: `TR::need_formula` (the per-unit sizes and the sidecar counts), and the disk part of
  `TR::memory_rule`.

### REF-R4 - fixed

- Reproduced: in `TR::string_every_link` before the fix, 4 lines were read, 1 had an unknown protein and 2 links were
  written. The UniProt, NCBI and Compara drops had `rows_skipped` 0.
- Fix (commit b87eb5f3):
  - A STRING protein that the info file lacks gets a `string_proteins` row after the info rows: `placed_by` -1, no
    cols, an empty preferred name. Every line is therefore part of a written link. `proteins_not_in_info` counts these
    proteins, and `rows_skipped` counts the lines with another number of fields.
  - The UniProt rows not marked reviewed are counted in `rows_skipped` with their accessions in `skipped_ids` and the
    reason in the new `skipped_reason`. The same applies to the later human NCBI rows of a GeneID (their GeneIDs) and
    to the Compara rows whose two gene ids are equal (the gene ids) or that have another number of fields.
- Added checks:
  - `TR::string_every_link`: 4 proteins with `placed_by` [0, 1, -1, -1], links [(0, 1, 700, 2), (0, 2, 300, 1),
    (0, 3, 500, 1)], `rows_skipped` 0, `proteins_not_in_info` 1.
  - `TR::source_rows_counted`:
    - uniprot: n_rows 2, skipped 1, ['P00009'];
    - ncbi: n_rows 2, skipped 1, ['101'], with the first row's summary used;
    - compara: n_rows 4, skipped 1, ['ENSG02'];
    - each with its reason.

### REF-R5 - fixed

- Reproduced: delivery line 7 named the scratch log folder by its absolute path.
- Fix: the delivery names it `<work folder>/logs`. No committed file of the package names a scratch path, and the
  model-name grep over `git diff finalized...obj/reference` finds no hit (the delivery, section 6, row 8).
