# 10 - Package `core` (round 2): stages build, effects, tensor

Binding inputs: `plan/brief.md` and `plan/spec/01-contract.md` (contract 2.0.0). Nothing here changes the contract;
the changes core needs are listed in section 11 and in the `contract_changes` of this step. Section numbers of the
contract are written "C2.4", "C3.3.4", ...; brief sections "B3.4", "B4".

Real size used for every estimate: `common.REAL_DIMS = Dims(G=62713, N=1344, L=50, D=1132, DR=380, P=14, NP=67200,
VP=42, K=64)`. GB = 1e9 bytes.

---------------------------------------------------------------------------------------------------------------------

## 0. Scope

### 0.1 Owned files (C7.3)
- Changed: `tahoemap/stream.py` (stage module of build), `tahoemap/atlas_core.py` (stage module of effects),
  `tahoemap/tensor.py` (stage module of tensor), `tahoemap/tlib.py` (shared helpers of the three).
- Deleted: `tahoemap/PORT_MANIFEST.tsv`, `tools/port_from_old.py`, `tests/test_port.py`.
- New: `tahoemap/schema_parts/core.py`, `tahoemap/data/flags/core.json`, `docs/flags/core.md`,
  `tests/test_core_rules.py`, `tests/retire/core.txt`, `tests/synth_plants/core.py`.
- Plan files: `plan/notes/core.md`, `plan/deliveries/core.md`, `plan/requests/core--<n>.md`,
  `plan/requests/core--final.md`, `plan/wip/core.bundle` (C8.1).

`tahoemap/tsf_reader.py` and `tahoemap/links.py` are owned by explorer-export (C7.4); core changes neither (the
audit lists them as presentation helpers, AN-31). `tahoemap/xref_parts/effects.py` (the module-score part of the xref
stage: S phase, G2/M, and the proteasome rule with `--with-suite-lists`) is owned by the xref package; core provides
the function it calls (`atlas_core.token_set_effects`, 3.12) and no file under `xref/`.

### 0.2 Stage modules and versions (C2.4)
| Stage | Module | `CONTRACT` | `VERSION` | e1e107c value |
|---|---|---|---|---|
| build | `tahoemap/stream.py` | "2.0.0" | 4 | 3 (shared `atlas_core.EFFECTS_VERSION`) |
| effects | `tahoemap/atlas_core.py` | "2.0.0" | 4 | 3 |
| tensor | `tahoemap/tensor.py` | "2.0.0" | 3 | 2 |

`tlib.py` sets `CONTRACT = "2.0.0"` (converted helper module; it is in `xref_registry.NUMERIC_MODULES`, so the static
checks apply to it) and has no `VERSION`. Each stage module defines `run_stage(out, opts) -> dict` and
`need(dims, opts) -> common.Need` (C2.4). `cli` writes the stamps.

The three stage modules convert together in one landing (audit "Order of changes": the tensor re-derivation checks
stop the run when effects and tensor disagree). Every output of build, effects and tensor at e1e107c becomes out of
date at the first run after the landing (versions above), so the user's PC reruns from build (task 3 of the plan).

### 0.3 What every number depends on (A1)
Counts of the expression files (`genes`, `expressions` per cell), the identity of each cell's `sample`,
`cell_line_id`, `plate` and `drug`, the dose parsed from `drugname_drugconc`, the well position (barcode field chosen
by data, or `--layout`), the vehicle rule (`--vehicle`), and the options listed in 3.13 and 4.6. No gene symbol, drug
name text, line name text, plate name text, file name or row order enters a number; labels are only identities
(same / different drug, dose, plate, line, slot), which every relabelling variant (R, N, K, P, D, S) preserves.

---------------------------------------------------------------------------------------------------------------------

## 1. Conventions shared by the three stages

### 1.1 Column blocks, profile chunks, units of work
- `COL_BLOCK = 128` (module constant of `tlib`; not a `Param`: no value depends on it): the unit of every gene-column
  chunk. A column chunk is `k` consecutive blocks, `k = common.chunk_size(memory_gb, bytes_per_block, n_blocks,
  fixed_gb=<holds of the step>)`, `n_blocks = ceil(G / 128)`. With `TAHOEMAP_TEST_CHUNKS=min` a chunk is one block
  (128 columns); with `=7`, seven blocks. Every per-column computation is independent of the other columns, so
  results do not depend on the chunk (variants `chunks:min`, `chunks:7`).
- Columns are processed in gene-key order (`col` 0..G-1 of `atlas/effects/keys/genes.parquet`); the token of column
  `col` is `token_of[col]` (int64). Pseudobulk arrays are indexed by token id; every read maps `col -> token` with
  `token_of`.
- Profile chunks (pass 1 of effects): `c = common.chunk_size(memory_gb, G * 28, n_profiles)` profiles; `min` -> 1.
- Units that are not chunked (their size is fixed by the design, at most 96 wells or 51 lines): one (plate, line)
  in effects pass 2a; one well in effects pass 3; one drug-dose in `replicate_r`.

### 1.2 Reading and writing arrays (lesson: close maps; RSS bounded)
- Reading a block of a saved `.npy`: `np.load(path, mmap_mode="r")`, slice rows/columns, `np.array(..., copy=True)`,
  then `common.close_memmap` on the map. Columns are sliced before rows are indexed (lesson B4).
- Writing large arrays: through the contract block writer (C3.1.6; core 11.2, applied in the contract):
  `with common.open_array(out, rel, shape, dtype, blocks=True) as w: w[rows, cols] = block` maps the temporary file
  for each assignment and closes the map after it, so resident pages are bounded by one block; on exit the file is
  validated (FileSpec dtype, axes, shape from dims) and replaced.
- Small arrays (at most 64 MB at REAL_DIMS) are built in memory and written with `common.write_array`.
- Tables: `common.write_table` (validated against the FileSpec); JSON: `common.write_json`; CSV legacy views:
  `common.write_table` as well (FileSpec kind `csv`). No file of core is written in place (CORE-41, 104, 120).
- Every memory map is closed before `replace_file` / `remove_file`, also inside loops (lesson B4).

### 1.3 Missing cell-line ids
A cell whose `cell_line_id` is null, or whose text after `strip()` and `lower()` is one of `""`, `"none"`, `"nan"`,
`"<na>"`, `"null"` (`tlib.LINE_ID_MISSING_TEXTS`, the encodings of a null in the source and in pyarrow/pandas text
conversion), belongs to the no-line-id group: one line entry with `cell_line_id = ""` and `no_line_id = True`
(contract keys C3.3.4). The rule is declared as a `LabelRule` "line_id_missing_text" (it reads label text to decide
membership of one group). The build writes these cells under `cell_line_id = ""`; the number of cells seen per raw
form is recorded in `atlas/build_info.json["line_id_missing"]` (`{"null": n, "text": n}`).

### 1.4 Vehicle
`rule = common.vehicle_rule(opts.vehicle)`; `is_vehicle = common.is_vehicle(drug_labels, rule)`;
`common.vehicle_record` goes into `atlas/effects/info.json["vehicle"]` (the stamp gets it from cli). Only effects and
tensor apply the rule; build writes no vehicle column (its outputs do not depend on `--vehicle`, which is a RESULT
option of effects only, C2.7). `tlib.DMSO_PREFIX` is deleted (C3.1.4).

### 1.5 Dose, concentration and plate identities
- `conc_source` (float64): the concentration of the first (conc, unit) pair parsed from `drugname_drugconc`;
  `n_conc_pairs` (int16) the number of pairs parsed; `conc_pairs` (string) every pair as `"<conc:.6g> <unit>"` joined
  by `";"` in source order (CORE-27).
- `conc` (float64, design): `conc_source`, except 0.0 for vehicle wells (C3.3.4); `conc_source` is its twin (CORE-29).
- `unit` (string, design): unit of the first pair.
- `dose` (string, label of the dd entity): `f"{conc:.6g}"` when `conc` is finite, else `f"plate {plate}"` with
  `plate` the plate index of `keys/plates.parquet` (CORE-36: no plate label in a key).
- Drug-dose identity (a dd row): (drug, conc) when conc is finite; (drug, plate) when conc is NaN.
- Plate-dose identity (a vp row): (plate, conc), NaN conc as its own value.
- Stops (with the sample labels named, at most 20, then "k of N"): a drug with two different units over its wells
  (`UnitConflict`); one sample with two metadata rows whose `drugname_drugconc`, `plate` or `drug` differ
  (`SampleConflict`, CORE-27 / CORE-49). Identical duplicate rows are counted (`build_info.json
  ["sample_metadata_duplicate_rows"]`) and accepted.

### 1.6 Robust centre and scale (one rule, CORE-74)
`tlib.robust_center_scale(M, rows) -> (c, s, src)` per column over the given rows, ignoring NaN:
`c = median`; `mad = 1.4826 * median(|x - c|)`; `sd = std (ddof 0)`; `s = mad` where `mad > 0` and finite (`src = 0`),
else `sd` where `sd > 0` (`src = 1`), else NaN (`src = 2`). Used by effects (gene centre/scale of W2 and of the
abundance A2) and by tensor (line centre/scale of R). A NaN scale gives NaN z for that column; the number of columns
per source is written to `info.json["scale_source_counts"]`. (e1e107c: effects used 1.0, tensor NaN.)

### 1.7 Medians, means and NaN
- `tlib.nanmedian0(V)`: median over axis 0 ignoring NaN, by sorting (as e1e107c `atlas_core.nanmedian0`); all-NaN ->
  NaN. Warnings of all-NaN slices are silenced only at these call sites (`warnings.catch_warnings()` around the call);
  `atlas_core.quiet()` (global `filterwarnings("ignore")` and `np.seterr(all="ignore")`) is deleted (CORE-52).
- Means over wells: `np.nanmean` over the finite values; no finite value -> NaN.
- Every array written by effects and tensor has its NaN and +-inf counts in `info.json["nonfinite"][<file>]` =
  `{"nan": n, "posinf": n, "neginf": n, "size": n}` (CORE-52), counted per block while writing.

### 1.8 Windows hazards designed in (B2, B4)
1. Memory maps closed before every replace/delete (1.2), including the block writer and the build's group files.
2. Source paths compared with `os.path.normcase(os.path.realpath(p))` (CORE-23), both separators accepted.
3. Every write atomic (`.tmp` then `common.replace_file`, which retries and raises `FileInUse` naming the holders).
4. Deletes through `common.remove_file` (retries; `FileInUse`), never `os.remove` (CORE-118, CORE-120).
5. The build's worker processes: spawn context, the job object that ends workers with the build
   (`_tie_children_to_this_process`, kept), `taskkill /T /F` in `_stop_pool` (kept); `workers == 1` runs the group
   jobs in the main process (no pool: memory measured on one process, 2.6).
6. No file handle left open: `json.load(open(...))` replaced by `common.read_json` (CORE-40).
7. Paths in messages printed with `common.printable`.
8. Long runs: `tlib.keep_awake` kept (cli calls it).

---------------------------------------------------------------------------------------------------------------------

## 2. Stage build (`tahoemap/stream.py`)

### 2.1 Interface
- `run_stage(out, opts) -> dict`: does what cli's legacy build branch did, inside the module: refuses a linked build
  folder (as cli at e1e107c), removes `atlas/build_info.json`, `atlas/sample_map.csv` and
  `atlas/effects/complete.json` before building (so a stopped build is never taken as complete), applies `--redo`
  (removes the group files of the plates rebuilt), then builds from local files (`build_local`) or streamed
  (`opts.stream`, `build`), writes the outputs of 2.3 and returns `{"n_files": .., "n_groups": .., "n_cells": ..,
  "partial": .., "limit_files": .., "file_list_source": ..}`.
- Options read: `data`, `out`, `stream`, `reindex`, `workers`, `batch_size`, `limit_files`, `allow_partial`, `layout`,
  `redo`, `memory_gb`, and the new `allow_token_overflow` (2.4 step 4; core part option, RESULT for build, default off).
- Kept names (imported by tests or cli until their owners land; `DEPRECATED` dict, 7.2): `build(args, hf)`,
  `build_local(args)`, `fetch_metadata(dest)`, `FILE_PLATES`, `IN_FLIGHT`, `T`, `_JOB`, `_stop_pool`,
  `_tie_children_to_this_process`, `subprocess`. `build(args, hf)` keeps its signature; it reads new options with
  `getattr(args, name, default)` so `tests/test_windows.py::stream_build` (harness) passes unchanged.

### 2.2 Algorithm
1. Index (`tlib.discover(data, out_atlas, refresh=opts.reindex)`): every parquet file under `data`, except folders
   holding `file_index.json` or `.not_tahoe_input` and the output folder, compared by
   `normcase(realpath)` (CORE-23). Classification by column sets, without the column names of
   `xref_registry.XREF_SOURCE_COLUMNS` (check_numeric_tree (4)):
   expression `{genes, expressions, sample, cell_line_id}`; pseudobulk `{gene_name, log2FoldChange, drug, plate}`;
   gene `{token_id, gene_symbol}`; per_cell_metadata `{BARCODE_SUB_LIB_ID}` (no `genes`); sample
   `{sample, drugname_drugconc}`; cell_line `{Cell_ID_Cellosaur, cell_name}`; drug: a remaining table with a `drug`
   column and no `sample` column; other: the rest; unreadable: schema read failed (listed with the error text).
   `INDEX_VERSION = 3` (indexes of version 2 are rebuilt once).
2. File list and plates. Local: the expression files of the index, sorted by normalized path. Streamed: the API
   listing; when the listing fails, the assumed naming `data/train-{i:05d}-of-03388.parquet` and
   `file_list_source = "assumed naming"` (else `"api"`) in `build_info.json` (CORE-44). `--limit-files N` keeps the
   first N names (KEEP, CORE-45). Plate of a file: the `plate` values of its row-group statistics; a file whose
   statistics hold two plates is assigned to the smallest plate value in code-point order (KEEP, CORE-39); its rows
   of the other plate become partial profiles summed by effects (3.2 step 1). A file whose `plate` column cannot be
   read stops the build naming the file and the exception (CORE-50).
3. Groups: one group per plate; group index = order of (total input bytes of the plate's files descending, plate
   label); the group index is a layout fact (`group_index.json`, role run_fact) and no value depends on it; effects
   orders everything by keys (CORE-38).
4. Per group (worker job `_build_group`):
   a. Key pre-pass: read the columns `sample` and `cell_line_id` of the group's files (column projection) and fix
      the distinct (sample, normalized line id) pairs in first-seen order: `n_rows`. The accumulator
      `acc = np.zeros((n_rows, G), float32)` is allocated once (no growth by concatenation, CORE-43).
   b. Batches: rows per batch = `max(1, min(batch_size, floor(BUILD_BATCH_ENTRIES * rg_rows / rg_entries)))` with
      `rg_entries` the `num_values` of the `genes` leaf column chunk of the row group and `BUILD_BATCH_ENTRIES =
      5_000_000` (`stream` constant; no value depends on it), so one batch holds at most about 5 M list entries.
   c. Entry 0 of every cell's list is the source format's marker (KEEP, CORE-48): it is not summed; the build counts
      per distinct (token id, value) at entry 0 and stops when entry 0 holds more than one distinct token id over the
      whole build (`MarkerError`, naming the ids and counts); `build_info.json["entry0"] = {"token_ids":
      {"<id>": n_cells}, "value_min": v, "value_max": v}`.
   d. Entries with a token id outside `[0, G)` are counted per group (`n_entries_outside_token_range`,
      `value_outside_token_range` = their summed value); the build stops after the group when the count is above 0,
      unless `--allow-token-overflow` (then they are dropped and the counts recorded) (CORE-47).
   e. `acc[row, token] += value` for entries 1..end of each cell; `n_cells[row] += 1`;
      `n_genes[row] += len(list) - 1`; integer counts are exact in float32 up to 2^24 per (profile, token): the build
      stops when any accumulated value exceeds 16,777,216 (`CountOverflow`; not reached at real size).
   f. Barcode fields: `BARCODE_SUB_LIB_ID` split at the first "-", then at "_": the first three fields parsed as
      numbers; per (sample, field, value) the cell count.
   g. Sample identity: per sample the distinct (plate, drug) pairs; more than one -> stop naming the sample and the
      pairs (`SampleConflict`, CORE-49; e1e107c kept the first silently).
   h. Writes (atomic): `group{gid:03d}.npy` (`acc`), `_profiles.csv`, `_barcodes.csv`, `_samples.csv`,
      `_files.txt`, `_build.json` (2.3). Resume (KEEP): a group whose four outputs exist and whose `_files.txt`
      equals its file list is not rebuilt.
5. Workers: `workers = opts.workers` if given, else `max(1, min(cpu_count, floor((memory_gb - 0.08 - 0.15) /
   worker_gb)))` with `worker_gb` of 2.6; `TAHOEMAP_TEST_CHUNKS=min` -> 1 (`common.chunk_size(memory_gb,
   worker_bytes, n_groups)` gives the count). `workers == 1` runs in the main process (1.8 item 5).
6. Completeness (KEEP + FLAG, CORE-46): `n_files_expected` (3,388 for the streamed source; the index count locally);
   missing files stop the build unless `--allow-partial`; `partial = bool(missing) and not limit_files`;
   `n_files_missing`.
7. Sample map (2.3 file 4): from the `_samples.csv` of every group (sample -> plate, drug, cells), the sample
   metadata table (`sample`, `drugname_drugconc`, `mean_gene_count`, `mean_tscp_count`, `mean_pcnt_mito`) and the
   well positions.
8. Well positions: with `--layout CSV`: its `slot` (0-based; a 1-based `slot` column is detected by max 96 and
   min 1 and shifted) or its `well` column (`A1` -> 0 ... `H12` -> 95); `slot_purity = 1.0`. Else per barcode field
   f in 0..2: per sample the top value by cell count; ties at the top are broken by the smaller value (stable sort by
   (n desc, value asc)) and marked `slot_top_tied = True` with `slot_top_n`, `slot_second_n` (CORE-30);
   `purity = n_top / n_sample`; `dup` = samples sharing (plate, top value) beyond the first; score =
   `median(purity) - 0.01 * dup` (KEEP, CORE-31); the field with the highest score (ties: the lower field index)
   gives the positions; values are mapped to `slot = value - min_value_of_field` when the field's minimum is 1 (1-based
   numbering) else `value`; slots outside 0..95 -> -1. `well = "ABCDEFGH"[slot // 12] + str(slot % 12 + 1)`, `""` for
   -1. `build_info.json["well_position"] = {"source": "layout" | "barcode field <f+1>", "median_purity": x,
   "min_purity": x, "n_samples_purity_lt_0_9": n, "n_slot_top_tied": n}` (the alert reaches the outputs; the flags
   are written by effects, 3.9).
9. `build_info.json["source_tables_not_read"]` (CORE-24): one entry per index class no stage reads in the numeric
   layer: `{"kind": "pseudobulk", "files": [...], "reason": "Tahoe's pseudobulk differential-expression table: not
   used by the numeric stages; copied verbatim by xref with --with-tahoe-de"}`, `{"kind": "per_cell_metadata", ...,
   "reason": "per-cell metadata: the build reads the same per-cell fields from the expression files"}`, `{"kind":
   "other", ...}`, `{"kind": "unreadable", ...}`.

### 2.3 Outputs (FileSpecs in `schema_parts/core.py`, stage build, package core)
Role abbreviations: K key, KR key_ref, Lb label, Ds design, V value, Tw twin, St statistic, F flag, RF run_fact.

1. `atlas/file_index.json` (json, RF for every key: paths and the index version; the file depends on the source
   layout, variant S). Keys: `version`, `data_dir`, `expression`, `pseudobulk`, `gene`, `sample`, `cell_line`, `drug`,
   `per_cell_metadata`, `other`, `unreadable` (lists of paths).
2. `hf/file_plates.json` (json, `required=False`, `when="stream"`, RF): file -> plate label; written with
   `common.write_json` after each newly read file (CORE-40).
2a. `hf/metadata/gene_metadata.parquet`, `hf/metadata/sample_metadata.parquet`, `hf/metadata/cell_line_metadata.parquet`,
   `hf/metadata/drug_metadata.parquet` (COMPLETENESS-6): the source metadata tables a streamed build downloads
   (e1e107c `stream.py:220-226, 256`, `fetch_metadata(os.path.join(hf_dir, "metadata"))`). Kind parquet,
   `required=False`, `when="stream"`, `columns=(Col("*"),)` (C5.1, RX-C6: a verbatim copy of a source table;
   `schema_complete` checks presence and row count against the source manifest only); compared in no variant beyond
   presence (they are source files, relabelled by the variant generator itself). The drug metadata copy holds every
   column of the downloaded file except 'gpt-notes-approval', which the build drops before writing (brief 3.5: never
   read or copied; `build_info.json["source_columns_not_copied"]` names it, role run_fact).
3. `atlas/pseudobulk/group*.npy`, `group*_profiles.csv`, `group*_barcodes.csv`, `group*_samples.csv`,
   `group*_files.txt`, `group*_build.json`, `atlas/pseudobulk/group_index.json`: layout files. Their FileSpecs carry
   `certified_by = ("atlas/effects/keys/profiles.parquet:fingerprint", "atlas/effects/keys/profiles.parquet:n_cells",
   "atlas/effects/keys/genes.parquet:data_digest", "atlas/effects/keys/genes.parquet:reads_total")` (contract change
   11.1): the profile fingerprints and token digests of 3.3.2 are a label- and layout-free certificate of the whole
   pseudobulk content. Columns (for validation): `.npy` float32, axes (`build_row`, `token`) - two plain axes added by
   the core part (`build_row`: size "" (not fixed), `token`: size "G"); `_profiles.csv`: row int32, sample string,
   cell_line_id string, no_line_id bool, n_cells int64, n_genes int64, total_counts float64; `_barcodes.csv`: sample,
   field int8, value float64, n int64; `_samples.csv`: sample, plate, drug, n_cells int64; `_files.txt` text
   (`text_rule = "exact"`, RF); `_build.json`: `files`, `n_cells`, `n_entries`, `n_entries_outside_token_range`,
   `value_outside_token_range`, `entry0` (RF: per group, layout-dependent; the totals are in `build_info.json`);
   `group_index.json`: `{"<gid>": "<plate label>"}` (RF).
4. `atlas/sample_map.csv` (csv, keys `("sample",)`, no declared order: rows are aligned by the key; the ordered
   well table is `atlas/effects/keys/wells.parquet`). Columns:
   | column | dtype | role | definition |
   |---|---|---|---|
   | sample | string | Lb (well, sample) | Tahoe sample label |
   | plate | string | Lb (plate, plate_label) | plate label |
   | drug | string | Lb (drug, drug) | drug label |
   | n_cells | int64 | St | cells of the sample in the expression files (every cell_line_id, missing ones included) |
   | conc_source | float64 | Ds | first parsed concentration of `drugname_drugconc` |
   | unit | string | Ds | unit of the first pair |
   | n_conc_pairs | int16 | Ds | (conc, unit) pairs parsed |
   | conc_pairs | string | Ds | every pair, `"<conc:.6g> <unit>"`, ";"-joined |
   | mean_gene_count, mean_tscp_count, mean_pcnt_mito | float64 | St | sample metadata values, as read |
   | slot | int16 | Ds | 0..95 row-major (A1 = 0, H12 = 95), -1 unknown |
   | well | string | Ds | `A1`..`H12` from slot, "" when unknown |
   | slot_purity | float64 | St | n_top / n_sample of the chosen field |
   | slot_top_n, slot_second_n | int64 | St | cells with the top and the second barcode value |
   | slot_top_tied | bool | St | slot_top_n == slot_second_n (> 0) |
   The e1e107c columns `is_dmso` (vehicle by prefix: moved to effects, 1.4) and `plate_num` (deleted, CORE-28) are
   gone; `conc` (vehicle 0.0) is written by effects (`atlas/effects/wells.parquet`). Legacy readers of
   `sample_map.csv` (explorer: generic column listing; vault: `plate`, `well`, `drug`) need neither column.
5. `atlas/well_position_check.csv` (csv, keys `("barcode_field",)`): barcode_field int8 (Ds; 1-based field number, as
   e1e107c), median_purity, min_purity
   float64 (St), distinct_values int32, max_value float64, duplicate_positions_within_plate int32 (St), chosen bool
   (St).
6. `atlas/build_info.json` (json): `G` (int, St: max token_id + 1 of the gene metadata), `cells` (St), `n_profiles`
   (St: distinct (sample, line) pairs), `profile_rows` (RF: rows over group files), `groups` (RF), `how` (RF: "local
   files" / "streamed"), `data` (RF), `n_files`, `n_files_expected`, `n_files_missing` (RF: layout), `partial` (St),
   `limit_files` (St), `file_list_source` (St), `well_position.*` (St), `entry0.*` (St), `line_id_missing.*` (St),
   `n_entries_outside_token_range`, `value_outside_token_range` (St), `sample_metadata_duplicate_rows` (St),
   `source_tables_not_read` (RF: paths), `version` (St: `stream.VERSION`).

The stamp of build carries `options.limit_files`, `options.layout` (C2.5); the build record (`partial`,
`n_files`, `n_files_expected`, `limit_files`, `file_list_source`) goes into every later stamp through the contract
change 11.5 and into `atlas/effects/info.json["build"]` and `tensor/info.json["build"]` (CORE-45, CORE-46).

### 2.4 Memory and disk (`stream.need`)
- `rows_per_plate = ceil(NP / P)` (4,800 at REAL_DIMS).
- `worker_gb = rows_per_plate * G * 4 / 1e9 + BUILD_BATCH_ENTRIES * 44 / 1e9` (44 bytes per list entry held: arrow
  int64 + float32 buffers 12, numpy token ids 8, values 4, masks and index copies 20) = 1.204 + 0.220 = 1.424 GB.
- `mem_holds` (one worker, chunk size 1): `{"modules imported (numpy, pandas, pyarrow)": 0.15, "acc (one plate)":
  1.204, "batch buffers": 0.220, "barcode and key tables": NP * 3 * 64 / 1e9 = 0.013}`; `mem_gb` = 0.08 + 1.587 =
  1.67 GB at REAL_DIMS.
- `disk_bytes`: `atlas/pseudobulk/group*.npy` = NP * G * 4 = 16,857,254,400; `atlas/pseudobulk/group*_profiles.csv` =
  NP * 80; `group*_barcodes.csv` = N * 3 * 2 * 40; `atlas/sample_map.csv` = N * 200; small files 1 MB in all.
- `tmp_bytes`: local build `{}` (the `.tmp` of a group file becomes that group file: counted in `disk_bytes`;
  finished groups are kept and reused, so the preflight subtracts them as current outputs); streamed build:
  `tmp:hf/in_flight/*` = `(PREFETCH + 1) * workers * HF_FILE_BYTES` with `PREFETCH = 2` and
  `HF_FILE_BYTES = 200_000_000` (twice the mean of ~340 GB over 3,388 files; a sizing constant) = 0.6 GB at one worker.
- `notes`: "workers = min(CPUs, (memory_gb - 0.23) / 1.424 GB) at REAL_DIMS".

---------------------------------------------------------------------------------------------------------------------

## 3. Stage effects (`tahoemap/atlas_core.py`)

### 3.1 Interface
- `run_stage(out, opts) -> dict` (returns `{"dims": {...}, "n_zero_read_tokens": .., "n_no_line_id_cells": ..,
  "vehicle_labels": n, "exclude_plates": [...]}`); `need(dims, opts) -> Need` (3.14).
- Reads: `atlas/` (build outputs), the gene metadata (`token_id`, `gene_symbol`, `ensembl_id`: labels), the sample
  metadata (`sample`, `drugname_drugconc`: through `atlas/sample_map.csv`) (C2.3), and, only for the legacy
  `lines.csv` label columns, the cell-line metadata columns `Cell_ID_Cellosaur`, `cell_name`, `Cell_ID_DepMap`
  (labels; contract change 11.10; dropped with the legacy unit). It reads no drug metadata and no genotype column
  (the e1e107c joins `load_cell_lines`, `line_driver_changes`, `load_drugs` are deleted: CORE-37/91/92 go to
  validate-genotype and xref).
- Options: `vehicle`, `exclude_plates` (None = no plate excluded), `memory_gb`, `plate_factor_min_cpm` (3.13). It does
  not read `min_cells`: that is the flag threshold of `profile_cells_lt_min_cells`, read by `flags.threshold` inside the
  flag function (C2.7, C4.5).
- Writes `atlas/effects/complete.json` (`{"version": 4, "exclude_plates": [<excluded plate labels>]}`; `version`
  role statistic, `exclude_plates` role label, entity plate, label_field `plate_label`) last; it removes it first (as
  e1e107c) and removes `atlas_bundle.zip` of the output folder if present (as e1e107c). The e1e107c key
  `unreliable_plates` is not written: its only e1e107c reader, `cli.effects_complete`, reads only `version`, and the
  explorer copies the file as a whole (explorer-data converts that copy in round 8) (OBJECTIVITY-14).

### 3.2 Pass 1: profiles, digests, keys
1. Profile table: every row of every `atlas/pseudobulk/group*_profiles.csv` with its file and row. A profile is one
   (sample, cell_line_id) pair; a profile with rows in several group files (a plate split over groups, CORE-39) is the
   sum of its rows (counts, `n_cells`, `n_genes`, `total_counts`). Sums of float32 integer counts are exact
   (build check 2.2 4e).
2. Stream the profiles in chunks (1.1), reading each chunk's rows sorted by (file, row) from memory maps (closed after
   each chunk), summing split rows: `counts` (c x G float32, token order). For each chunk:
   `pf = DigestAccumulator.add(counts, n_cells)` (C3.3.2); `tot = counts.sum(axis=1, dtype=float64)`;
   `line_sum[line_raw] += counts` (float64, L x G); per profile `tot` must equal the summed `total_counts` of its rows
   (`|tot - total_counts| <= 1e-6 * max(1, tot)`, else `TotalMismatch` naming the profile's file and row).
   `reads_total, data_digest = acc.tokens()`.
3. Entities and keys (keys.py builders, C3.3.4; written with `keys.write` to `atlas/effects/keys/*.parquet`):
   - lines: every distinct `cell_line_id` (the no-line-id group as `""`, `no_line_id = True`); entity digests over the
     line's profiles (`C_LINE`); `line_keys`.
   - plates: every plate label of the sample map; digests over the plate's profiles (`C_PLATE`); `plate_ranks`.
   - wells: every sample of the sample map (failed ones included, A4); digests (`C_WELL`); `well_keys(plate, slot,
     ...)` with `plate` the plate index.
   - drugs: every drug label; `is_vehicle` by the rule (1.4); digests (`C_DRUG`); `drug_keys`.
   - drug-doses: identities of 1.5 (vehicle wells form the vehicle's drug-dose rows, CORE-81); `dose` text from 1.5;
     digests (`C_DD`); `dd_keys`; `half` by `keys.compound_halves`.
   - vps: every (plate, conc) present; `n_drug_wells` = non-vehicle wells; `vp_keys`.
   - genes: `gene_keys(reads_total, data_digest, token_id = arange(G), symbol, ensembl_id)`; `symbol` and `ensembl_id`
     are the distinct non-null values of the gene metadata rows of the token, sorted in code-point order and joined by
     ";" ("" when the token has no row: tokens 0, 1, 2 of the source and any id without a row) (CORE-59, CORE-60).
   - profiles: `profile` index = rank by (w, line); `fingerprint = pf`.
   `token_of[col]` = `token_id` of each `col`. `info.json["dims"]` = `{"G", "N", "L", "D", "DR", "P", "NP", "VP",
   "K": 64}` from these tables (C3.1.3 `dims_of`).
4. Line levels (float64 sums, float32 stored): `line_tot[l] = sum of tot over the line's profiles`;
   `line_cpm[l, col] = 1e6 * line_sum[l, token_of[col]] / line_tot[l]` (NaN row when `line_tot == 0`);
   `pooled_cpm[col] = 1e6 * sum_l line_sum / sum_l line_tot`; `median_line_cpm[col] = median over lines of line_cpm`
   (`np.median`, every line including the no-line-id group and lines under 200 cells).
5. Composition gene set (method rule, unchanged from e1e107c except that symbols no longer decide membership):
   `comp[l, col] = (pooled_cpm >= COMP_POOLED_MIN_CPM) & (line_cpm >= COMP_MIN_CPM) &
   (line_cpm >= COMP_LINE_FRAC * median_line_cpm)` with `COMP_POOLED_MIN_CPM = 2.0`, `COMP_MIN_CPM = 10.0`,
   `COMP_LINE_FRAC = 0.25` (Params of atlas_core); `n_comp_genes[l] = comp[l].sum()`. These parameters select the genes
   of the size estimate; they are method parameters, not flag thresholds (their flags of 3.9 have their own registry
   thresholds, so changing a flag threshold moves no value).

### 3.3 Pass 2a: per (plate p, line l) - log CPM, plate base, composition shift, vehicle offset
Wells of p with a profile of line l (n_cells >= 1). Their counts `c` (w x G, token order) and `tot`, `nc`:
1. `Y = (np.log2((c.astype(float64) + 0.5) / (tot[:, None] + 1.0) * 1e6)).astype(float32)` for every profile with
   `nc >= 1` (CORE-56: no min-cells cut); a well without a profile of l has NaN.
2. `base_l = np.nanmedian(Y[non-vehicle wells of p], axis=0)` (float32); written to `plate_base[p, l, :]`.
3. `r1 = Y - base_l`; `shift[w, l] = nanmedian0 over comp columns of r1[w]` when `n_comp_genes[l] >= COMP_MIN_GENES`
   (200, Param) and the profile has at least 200 finite values there, else 0.0 (the branch is flagged:
   `line_composition_shift_not_computed`, CORE-65).
4. Vehicle offset: vehicle wells of p with a profile of l: `dc = sum c`, `dt = sum tot`, `dn = sum nc`,
   `k = max(#(tot > 0), 1)`; `dy = log2((dc + 0.5 k) / (dt + k) * 1e6)` when `dn >= 1`, else NaN;
   `diff[p, l, :] = base_l - dy`.
5. After all lines of p: `plate_offset[p, col] = np.nanmedian over lines of diff` (float32).
6. Per well context of p (all profiles of the well, every line): `cells = sum nc`, `umi_per_cell = sum tot / cells`,
   `genes_per_cell = sum n_genes / cells`; `<x>_log2_vs_plate = log2(max(x, 1e-9) / median over non-vehicle wells of p
   of x)`; plate row of a well = `slot // 12` (wells with slot -1 have no row); `row_<x> = median over the OTHER
   non-vehicle wells of the same plate row with a finite value` (NaN without such a well; `n_row_peers`; CORE-69);
   `cells_log2_minus_row = cells_log2_vs_plate - row_cells_log2` (plain value, CORE-34);
   `composition_shift_log2 = median over the well's profiles of shift`.
7. Abundance per plate: `frac[w, l] = nc / sum over lines of nc`; `eps = 0.5 / max(median over wells of p of cells,
   1)`; `ref_l = median over non-vehicle wells of p of frac[:, l]`; `A = log2((frac + eps) / (ref + eps))`;
   `VA = 1 / ((nc + 0.5) * ln(2)^2)`; for every line (CORE-64: no 0.02 cut).

### 3.4 Pass 2b: per (plate p, column chunk) - well effects
For the chunk's columns, all profiles of p: `Y` as 3.3 step 1 (same arithmetic, same bits), `r1 = Y - plate_base[p]`,
`r1c = r1 - shift[w, l]`:
- `W1[w, col] = np.nanmedian(r1c[w, :, col])` over lines; `W1_n_lines[w, col]` = finite count (int16);
  `W1_raw[w, col] = np.nanmedian(r1[w, :, col])` (no shift: the composition twin, CORE-66). W1 is NaN only where no
  line has a value (CORE-68: no 5-line cut; flag `well_gene_lines_lt_n_lines_min`).
- Written with the block writer to `W1.npy`, `W1_raw.npy`, `W1_n_lines.npy` (rows of p).

### 3.5 Plate-dose groups (plate factors' groups; CORE-70)
`n[vp]` = non-vehicle wells of the vp. Candidates: vps with `n >= PLATE_SCALE_MIN_WELLS` (20, Param). A plate without a
candidate: its vp with the largest `n > 0` becomes a candidate. Every vp that is not a candidate joins the candidate of
its plate with the largest `n`. Ties of `n` (plate's own largest, or the joined one) are broken by the smaller `vp`
index (vp key order: plate, conc, NaN last) and marked `group_choice_tied = True`. `group_vp[vp]` = the candidate's vp
index (-1 when the plate has no non-vehicle well). Group of a well = `group_vp[vp of the well]`.

### 3.6 Position correction, plate factors, z (column-chunk sweeps)
Notation: `use` = non-vehicle wells with `slot >= 0` (position donors; all plates); `ref` = non-vehicle wells not on an
excluded plate (all non-vehicle wells when that set is empty) (centre and scale); peers of group g = candidate groups
with the same conc (equal float64, NaN never equal) on another plate that is not excluded; `pf_cols` = columns with
`pooled_cpm >= opts.plate_factor_min_cpm` (default 0.0: every token, brief default).
`loo(M, clean)`: for each (slot, drug) of the wells with `slot >= 0`: donors = `use` wells at that slot whose drug
differs; `n_donors[w] = #donors`; with fewer than `MIN_SLOT_WELLS` (3, Param) donors the effect is 0 for every
column (flag `well_position_donors_lt_min`); else per column the values of donors that are finite (and `clean` when
given): `k` = their count; effect = `nanmedian0` of them when `k >= 3`, else 0 (flag
`well_gene_position_donors_lt_min`); `n_used[w, col] = k` (int16). Wells with slot -1 have effect 0 and 0 donors.

Sweep A (each column chunk): `eff1 = loo(W1, None)`; `W2_1 = W1 - eff1` (to `tmp:atlas/effects/W2_pass1.npy.tmp`);
`(c1, s1, _) = robust_center_scale(W2_1, ref)`; per candidate group g: `mad1[g, col] = 1.4826 * nanmedian0(|W2_1[non-
vehicle wells of g] - c1|)`; `ratio1[g, col] = mad1[g] / nanmedian0(mad1[peers(g)])` (NaN without peers or when that
median is <= 0). After the sweep: `raw1[g] = np.median(finite ratio1[g, pf_cols])` (NaN when none);
`fac1[g] = max(1.0, raw1[g])` (1.0 when NaN); `f1[w] = fac1[group of w]` (1.0 when -1).

Sweep B: `clean = |(W2_1 - c1) / (s1 * f1[:, None])| < POS_CLEAN_Z` (3.0, Param; NaN -> False);
`eff = loo(W1, clean)` -> `position_effect` (saved, CORE-106), `position_n_donors_used` (int16), `n_donors`;
`W2 = W1 - eff`; `(c, s, src) = robust_center_scale(W2, ref)` -> `genes.parquet` `gene_center`, `gene_scale`,
`gene_scale_source`; `mad2`, `ratio2` as in sweep A from W2 and c; `slot_median[slot, col] = np.nanmedian(W1[non-
vehicle wells at that slot])` (slot 0..95). After the sweep: `raw2`, `fac2` as above; `FG[vp, col] = max(fac2[g],
ratio2[g, col] / PLATE_SCALE_BAND)` where `ratio2` is finite, else `fac2[g]`, with `g = group_vp[vp]`; `FG = 1` for
vps with `g = -1` (`PLATE_SCALE_BAND = 1.3`, Param). Arrays `plate_scale_gene` (FG), `plate_ratio_gene` (ratio2,
NaN rows for non-candidates), `plate_ratio_gene_pass1` (ratio1).

Sweep C: `Z_unscaled = (W2 - c) / s`; `Z = Z_unscaled / FG[vp of w]` (CORE-73 twin) and the drug-dose values of 3.7
for the chunk's columns; written with the block writer.

### 3.7 Drug-dose values (D rows, the vehicle rows included; CORE-81)
Used wells of a dd: its wells not on an excluded plate; all its wells when every one is on an excluded plate (flag
`dd_all_wells_on_excluded_plates`). Default (no plate excluded): every well of the dd, failed ones included (A4; the
failed-well rule is a flag, CORE-53).
- `DD_lfc = nanmean(W2[used])`; `DD_lfc_W0 = nanmean(W1[used])` (CORE-72); `DD_lfc_raw = nanmean(W1_raw[used])`
  (CORE-66); `DD_poseff = nanmean(eff[used])`.
- `DD_z = sum(Z[used]) / sqrt(k)` over the finite values, `k` their count (NaN when k = 0); `DD_z_unscaled` the same
  from `Z_unscaled`.
- Tests (C3.1.8, CORE-83): `DD_log10_pup = log10_p_from_z(DD_z, "up")`, `DD_log10_pdn = log10_p_from_z(DD_z, "down")`;
  `DD_log10_qup = bh_log10(DD_log10_pup)` per gene column over the D rows (one family per column; the vehicle rows are
  members); `DD_qup = q_from_log10(DD_log10_qup)` (float32); the same for `dn`; the same four for the unscaled z with
  suffix `_unscaled`. All log10 arrays are computed in float64 and stored float32.
- Calls (KEEP, CORE-84; one rule applied to every dd x gene): `DD_call = +1` where `DD_log10_qup < log10(Q_CUT)` and
  `DD_lfc >= LFC_MIN`; `-1` where `DD_log10_qdn < log10(Q_CUT)` and `DD_lfc <= -LFC_MIN`; else 0 (int8);
  `Q_CUT = 0.10`, `LFC_MIN = log2(1.2)` (Params). `DD_call_unscaled` from the unscaled q (CORE-73).
  `n_genes_up`, `n_genes_down`, `n_sig_genes` (and `_unscaled`) count them per dd.
- Abundance: `effA = loo(A, None)` over lines (as e1e107c `loo_matrix`), `A2 = A - effA`, `(cA, sA, _) =
  robust_center_scale(A2, ref)`, `cvar = np.nanmedian(VA[ref])`, `wellvar = max(sA^2 - cvar, (ABUND_VAR_FLOOR * sA)^2)`
  (`ABUND_VAR_FLOOR = 0.25`, Param), `zA = (A2 - cA) / sqrt(wellvar + VA)`; `DD_A = nanmean(A2[used])`,
  `DD_A_uncorrected = nanmean(A[used])` (CORE-76), `DD_Az = sum(zA[used]) / sqrt(k)`.
- Uncorrected twin of the abundance z (D1; OBJECTIVITY-11): `(cA0, sA0, _) = robust_center_scale(A, ref)`,
  `wellvar0 = max(sA0^2 - cvar, (ABUND_VAR_FLOOR * sA0)^2)`, `zA_uncorrected = (A - cA0) / sqrt(wellvar0 + VA)`
  (well x line, float32, role twin, `twin_of = zA`); `DD_Az_uncorrected = sum(zA_uncorrected[used]) / sqrt(k)` (dd x
  line, float32, role twin, `twin_of = DD_Az`). Tables writes `abundance_z_uncorrected` from `DD_Az_uncorrected`.
- Context means over used wells: `cells_log2_vs_plate`, `umi_per_cell_log2_vs_plate`, `genes_per_cell_log2_vs_plate`,
  `row_cells_log2`, `row_umi_per_cell_log2`, `row_genes_per_cell_log2`, `cells_log2_minus_row`,
  `composition_shift_log2`; maxima over used wells: `cells_log2_vs_plate_max_used_well`,
  `cells_log2_minus_row_max_used_well` (CORE-95 names); `cells_log2_max_higher_dose` = max over the drug's dds with a
  larger conc of their `cells_log2_vs_plate` (NaN when none; CORE-95); `plate_factor` = mean over used wells of
  `fac2[group]`; `plate_factor_pass1` likewise from `fac1`; `position_n_donors_mean` = mean `n_donors` over used
  wells; `n_wells_all`, `n_wells` (used), `used_w` (list of well indices, CORE-82).
- Replicate agreement (CORE-85): for a dd with >= 2 used wells: `idx, n_tied_beyond, n = keys.top_k(|DD_z[d]|,
  REPLICATE_TOP, key=col)` (`REPLICATE_TOP = 500`, Param; ties at the cut by `col`, counted); for each pair of used
  wells: values finite in both on `idx`; when at least `REPLICATE_MIN_N = 10` (Param) and both standard deviations are
  > 0: Pearson r; `replicate_r` = mean of the pair r's (NaN when none); `replicate_n_genes = len(idx)`,
  `replicate_n_tied_beyond`, `replicate_n_pairs` (pairs with an r), `replicate_n_pairs_total`.

### 3.8 Pass 3: per-line slope on the drug-dose profile (CORE-88/89/90)
For each used well w of a dd with at least one called gene (`sig = DD_call[d] != 0`; no 20-gene cut): read the well's
profiles (L x G rows), `Y`, `r1 = Y - plate_base[p]`, `r1c = r1 - shift`; per line l: `x = r1c[l, sig] - eff[w, sig]`,
`y = DD_lfc[d, sig]`; over the finite pairs: `n`; `beta = sum(x y) / sum(y y)` when `n >= 1` and `sum(y y) > 0` (else
NaN); `rcor` = Pearson r when `n >= 3` and both variances > 0 (else NaN); `beta_n[w, l] = n` (int32). Twin (CORE-90):
`x_raw = r1[l, sig]`, `y_raw = DD_lfc_raw[d, sig]` -> `beta_uncorrected`, `rcor_uncorrected`. `DD_beta`, `DD_rcor`,
`DD_beta_uncorrected`, `DD_rcor_uncorrected` = nanmean over used wells. Flags: `well_line_fit_n_lt_min` (n < 10),
`dd_called_genes_lt_min` (< 20 called genes).

### 3.9 Flag functions of effects (FLAG_FUNCTIONS; entries in 6)
`tahoemap.atlas_core.flag_genes`, `flag_lines`, `flag_line_genes`, `flag_profiles`, `flag_wells`, `flag_well_genes`,
`flag_well_lines`, `flag_dds`, `flag_dd_genes`, `flag_plates`, `flag_vps`. Each reads finished values (tables and
arrays of this stage, read back from disk or passed in), calls `flags.threshold` for its thresholds, and writes with
`flags.write(out, id, computed, fields)`. Nothing computed before them reads a flag; the flag-text columns `flags` of
the tables are filled from the final masks (`flags.ids_column`) after all flags are written; the legacy units derived
from flags (3.11) are written after that.

### 3.10 Outputs (stage effects; FileSpecs in `schema_parts/core.py`)
Tables (parquet; `rows` as Dims expressions; order = the key column ascending):

`atlas/effects/genes.parquet` (rows G, keys `col`): col int32 K; token_id int64 Lb; symbol string Lb (key_list ";",
multiset); ensembl_id string Lb (key_list ";", multiset); reads_total int64 St; pooled_cpm float32 St; median_line_cpm
float32 St; n_lines_with_reads int16 St; n_comp_lines int16 St; gene_center float32 V; gene_scale float32 V;
gene_scale_source int8 St (0 MAD, 1 SD, 2 none); flags string F.

`atlas/effects/lines.parquet` (rows L, keys `line`): line int16 K; cell_line_id Lb; no_line_id bool Ds; n_cells int64
St; n_profiles int32 St; n_wells int32 St; reads_total int64 St; line_tot float64 St; n_comp_genes int32 St; flags F.

`atlas/effects/plates.parquet` (rows P, keys `plate`): plate int16 K; plate_label Lb; n_wells int32 Ds; n_vehicle_wells
int32 Ds; n_cells int64 St; flags F.

`atlas/effects/vps.parquet` (rows VP, keys `vp`): vp int32 K; plate int16 KR; conc float64 Ds; dose string Lb;
n_drug_wells int32 Ds; group_vp int32 KR (vp); group_choice_tied bool tie; n_peer_groups int32 St; factor_raw_pass1
float64 Tw (twin_of factor_pass1); factor_pass1 float64 V; factor_raw float64 Tw (twin_of factor); factor float64 V;
flags F.

`atlas/effects/wells.parquet` (rows N, keys `w`): w int32 K; sample Lb; plate int16 KR; slot int16 Ds; well string Ds;
drug_rank int32 KR; dd int32 KR; vp int32 KR; group_vp int32 KR (vp); is_vehicle bool Ds; conc float64 Ds;
conc_source float64 Tw (twin_of conc); unit string Ds; n_conc_pairs int16 Ds; conc_pairs string Ds; n_cells int64 St;
n_profiles int16 St; umi_per_cell float64 St; genes_per_cell float64 St; cells_log2_vs_plate,
umi_per_cell_log2_vs_plate, genes_per_cell_log2_vs_plate float64 St; row_cells_log2, row_umi_per_cell_log2,
row_genes_per_cell_log2 float64 St; n_row_peers int16 St; cells_log2_minus_row float64 St; composition_shift_log2
float64 V; slot_purity float64 St; slot_top_tied bool St; position_n_donors int32 St;
position_n_donors_used_median float64 St (median over columns of `position_n_donors_used`, CORE-75);
plate_factor_pass1 float32 V; plate_factor float32 V; used_in_dd bool Ds; flags F.

`atlas/effects/drugdoses.parquet` (rows D, keys `dd`): dd int32 K; drug_rank int32 KR; drug Lb; dose Lb; conc float64
Ds; unit Ds; is_vehicle Ds; plate int16 KR (-1 unless conc is NaN); n_wells_all int32 Ds; n_wells int32 Ds; used_w
list<int32> KR (well, multiset); n_plates int16 Ds; the context means and maxima of 3.7 (float64 St);
plate_factor_pass1, plate_factor float64 V; position_n_donors_mean float64 St; n_genes_up, n_genes_down, n_sig_genes
int32 St; n_genes_up_unscaled, n_genes_down_unscaled, n_sig_genes_unscaled int32 Tw (twin_of the scaled count);
replicate_r float64 St; replicate_n_genes int32 St; replicate_n_tied_beyond int32 tie; replicate_n_pairs,
replicate_n_pairs_total int32 St; flags F.

`atlas/effects/composition_shift.parquet` (rows NP, keys `profile`; the e1e107c file, now every profile, CORE-67):
profile int32 K; w int32 KR; line int16 KR; sample Lb; cell_line_id Lb; n_cells int32 St; total_counts float64 St;
n_genes int64 St; shift_log2 float32 V; flags F (profile flags).

Arrays (npy; axes, dtype, role; float arrays float32):
| file | axes | dtype | role (twin_of) | definition |
|---|---|---|---|---|
| line_cpm | line, gene | float32 | St | 3.2 step 4 |
| plate_base | plate, line, gene | float32 | V | 3.3 step 2 |
| plate_offset | plate, gene | float32 | St | 3.3 step 5 |
| W1 | well, gene | float32 | Tw (W2) | 3.4 |
| W1_raw | well, gene | float32 | Tw (W1) | 3.4 |
| W1_n_lines | well, gene | int16 | St | 3.4 |
| position_effect | well, gene | float32 | V | 3.6 sweep B |
| position_n_donors_used | well, gene | int16 | St | 3.6 |
| W2 | well, gene | float32 | V | W1 - position_effect |
| Z | well, gene | float32 | V | 3.6 sweep C |
| Z_unscaled | well, gene | float32 | Tw (Z) | 3.6 sweep C |
| slot_median | slot, gene | float32 | St | 3.6 sweep B |
| plate_scale_gene | vp, gene | float32 | V | FG |
| plate_ratio_gene, plate_ratio_gene_pass1 | vp, gene | float32 | St | ratio2, ratio1 |
| DD_lfc | dd, gene | float32 | V | 3.7 |
| DD_lfc_W0 | dd, gene | float32 | Tw (DD_lfc) | 3.7 |
| DD_lfc_raw | dd, gene | float32 | Tw (DD_lfc_W0) | 3.7 |
| DD_poseff | dd, gene | float32 | St | 3.7 |
| DD_z | dd, gene | float32 | V | 3.7 |
| DD_z_unscaled | dd, gene | float32 | Tw (DD_z) | 3.7 |
| DD_log10_pup, DD_log10_pdn, DD_log10_qup, DD_log10_qdn | dd, gene | float32 | St | 3.7 |
| DD_qup, DD_qdn | dd, gene | float32 | St | 3.7 |
| DD_log10_pup_unscaled, DD_log10_pdn_unscaled, DD_log10_qup_unscaled, DD_log10_qdn_unscaled, DD_qup_unscaled, DD_qdn_unscaled | dd, gene | float32 | Tw (the scaled array of the same name) | 3.7 |
| DD_call | dd, gene | int8 | St | 3.7 |
| DD_call_unscaled | dd, gene | int8 | Tw (DD_call) | 3.7 |
| A | well, line | float32 | Tw (A2) | 3.3 step 7 |
| A2, zA | well, line | float32 | V, St | 3.7 |
| VA | well, line | float32 | St | 3.3 step 7 |
| DD_A | dd, line | float32 | V | 3.7 |
| DD_A_uncorrected | dd, line | float32 | Tw (DD_A) | 3.7 |
| DD_Az | dd, line | float32 | St | 3.7 |
| zA_uncorrected | well, line | float32 | Tw (zA) | 3.7 (OBJECTIVITY-11) |
| DD_Az_uncorrected | dd, line | float32 | Tw (DD_Az) | 3.7 (OBJECTIVITY-11) |
| beta, rcor | well, line | float32 | V, St | 3.8 |
| beta_uncorrected, rcor_uncorrected | well, line | float32 | Tw (beta), Tw (rcor) | 3.8 |
| beta_n | well, line | int32 | St | 3.8 |
| DD_beta, DD_rcor, DD_beta_uncorrected, DD_rcor_uncorrected | dd, line | float32 | V, St, Tw, Tw | 3.8 |

JSON and text: `atlas/effects/info.json` (`dims` St; `parameters` and `flag_thresholds` (C3.1.10; thresholds role
flag_record); `vehicle` (`matched` Lb, `rule` and `value` option_record with option `vehicle` (C5.3;
OBJECTIVITY-2), `n_labels` St); `exclude_plates` (Lb list, entity plate); `build` (St, 2.3);
`nonfinite` (St); `scale_source_counts` (St); `n_zero_read_tokens`, `n_no_line_id_cells`, `n_tokens_metadata_conflict`
(St); `flag_counts` (flag_tally); legacy keys `min_cells` (flag_record: the threshold in effect, `legacy: tables,
explorer-export`), `unreliable_plates` (Lb, `legacy: tables, vault, explorer-export`), `comp_min_cpm`,
`comp_min_genes`, `pos_clean_z`, `plate_scale_min_wells`, `method_version` (St, legacy)); `atlas/effects/README.md`
(`schema.readme("effects")`, text_rule exact, `flag_text_marks` of C5.8; CORE-93); `atlas/effects/complete.json`
(`version` St, `exclude_plates` Lb; 3.1).

Flags (C4.4; FileSpecs generated from the registry): `atlas/effects/flags/<id>.npy` and `<id>_record.parquet`.

Deleted e1e107c outputs: `r2_modules.npy`, `DD_r2_modules.npy`, `modules.json` (module columns leave the numeric layer,
CORE-61, reference-xref), `README_effects.md` (replaced by README.md), the `kind == "module"` rows of `genes.csv`.

### 3.11 Legacy units (C7.2; until the named reader packages land; listed in `core--final`)
Each is declared with its true role and a definition starting `legacy: <reader packages>`; units derived from flags
have role `flag`.
- `atlas/effects/genes.csv` (G rows, col order): col, kind (= "gene" for every row), token (= token_id), symbol (first
  of the ";" list), label (symbol; `symbol (ensembl_id)` when the symbol is shared by several columns; "" symbol ->
  `token <token_id>`; role label with `label_field = "*"`, contract change 11.4), pooled_cpm, median_line_cpm,
  n_lines_expressing (role flag_tally: lines not set in `line_cpm_lt_frac_median_line`). Readers: tables, embed,
  relations, direction, vault, query, explorer-export, checks (harness), reference.
- `atlas/effects/wells.csv` (N rows, w order): `w`, `dd`, `vp` (key_ref, as in wells.parquet, for converted
  readers such as tables) and the e1e107c column set with these definitions: sample, plate, drug,
  n_cells, is_dmso (= is_vehicle), conc, unit, mean_gene_count, mean_tscp_count, mean_pcnt_mito, slot (legacy 1-based:
  `slot + 1`, NaN for -1), slot_purity, well, dose, cells, umi_per_cell, genes_per_cell, the three `_log2_vs_plate`,
  the three `row_*` (NaN without peers), cells_log2_beyond_row (role flag: `where(|row| > row_shift, max(c, c - row),
  c)` with the threshold `row_shift` in effect, row NaN as 0), composition_shift_log2, unreliable_plate (role flag:
  plate set in `plate_excluded_by_option`), position_wells_used (= position_n_donors),
  position_donors_used_median (renamed by A5), position_not_correctable (role flag: `well_position_donors_lt_min`),
  plate_scale_group_id (= group_vp, the row of plate_scale_gene.npy), plate_scale_pass1, plate_scale (= plate factors
  per well), drugdose_row (= dd for non-vehicle wells, -1 for vehicle wells), used_in_drugdose (non-vehicle and used).
  Readers: tables, direction, vault, explorer-export, embed, relations.
- `atlas/effects/drugdose.csv` (D rows, dd order; the vehicle rows included): drug, dose, conc, n_wells, n_wells_all,
  wells (sorted distinct well names of used wells), plates (sorted distinct plate labels, label list ","),
  wells_left_out (`plate:well` of the not-used wells, label `*`), unreliable_plate_only (role flag), the context
  columns, cells_log2_best_well (role flag: max over used wells of b(c, row), the row_shift switch of
  `dd_cells_lt_row_well_dose_rules`), cells_log2_best_higher_dose (= cells_log2_max_higher_dose), plate_scale (=
  plate_factor), position_wells_used, position_not_correctable (role flag), flags (role flag: ids of the dd flags joined
  by "; "), n_genes_up, n_genes_down, n_sig_genes, replicate_r. No annotation column (targets, moa_fine, moa_broad,
  approved) and no module column: every legacy reader checks for their presence (tables 655-656, embed 486, graph
  685-690, validate 454, query 2658). Readers: tables, embed, graph, direction, direction_view, mechanisms, validate,
  vault, query, explorer-export.
- `atlas/effects/lines.csv` (L rows, line order): cell_line_id, cell_name and Cell_ID_DepMap (role label, entity line;
  read from the cell-line metadata joined on `Cell_ID_Cellosaur == cell_line_id`, "" when absent; contract change 11.10:
  embed 738 and graph 644 index `lines["cell_name"]` without a guard), n_cells_total, in_growth_analysis (role flag:
  not set in `line_cells_lt_frac_median_line`), wells_usable (role flag_tally: profiles of the line not set in
  `profile_cells_lt_min_cells`), pct_wells_usable (flag_tally). No Organ, drivers, driver_changes (genotype
  annotations: xref; every reader guards them: direction 956 and 1617, tables 1406, explorer `_names`). Readers:
  tables, embed, graph, direction, explorer-export, vault, query, harness checks.
- `atlas/effects/plates.csv` (P rows, plate order): plate (label). Readers: common.read_effects_index, explorer-export.
- `atlas/effects/plate_scale.csv` (VP rows): plate (label), dose, n_wells, factor_raw, factor, conc, group (label `*`:
  "<plate label> <dose>" of the group vp), group_n_wells, n_peer_groups, factor_raw_pass1, factor_pass1,
  unreliable_plate (role flag). Readers: explorer-export, tables.
- `atlas/effects/failed_wells.csv`: the wells set in `well_cells_lt_low_same_drug_gt_high`, columns sample, plate, drug,
  n_cells, conc, cells_log2_vs_plate; every column role flag (rows chosen by a flag). Readers: explorer-export, tables.
- Arrays: `expr_mask.npy` (line, gene, bool, role flag: not set in `line_cpm_lt_frac_median_line`), `posunc.npy` (well,
  gene, bool, role flag: `well_gene_position_donors_lt_min`), `DD_posunc.npy` (dd, gene, bool, role flag:
  `dd_gene_position_donors_lt_min`). Readers: tables, direction, embed, explorer-export, checks (harness).
- Old names with new shapes (no legacy mark needed: same name, same meaning, full axes): W1, W2, Z, DD_lfc, DD_z,
  DD_qup, DD_qdn, DD_poseff, line_cpm, plate_offset, slot_median, plate_scale_gene, A2, zA, VA, DD_A, DD_Az, beta,
  rcor, DD_beta, DD_rcor. Legacy readers index them through the legacy CSV views above (rows of genes.csv = `col`,
  rows of drugdose.csv = `dd`, rows of wells.csv = `w`), so the new row and column orders reach them consistently.

### 3.12 API for the xref part (`tahoemap.xref_parts.effects`, owned by xref)
`atlas_core.token_set_effects(out: str, sets: dict[str, np.ndarray], memory_gb: float) -> dict[str, dict[str,
np.ndarray]]`: for each named set of token ids, the summed-token column computed with the identical pipeline of 3.3-3.7
(profile counts summed over the set's tokens; Y, base per (plate, line), the saved shift of each profile, W1, W1_raw,
loo with the saved donor rules and the pass-1/pass-2 centre, scale and the set column's own mad ratio, FG from the saved
group factors, Z, Z_unscaled, DD_lfc, DD_lfc_W0, DD_lfc_raw, DD_z, DD_z_unscaled, log10 p/q). Returns arrays keyed by
those names (shapes N or D per set); writes nothing; reads only `atlas/`. Test: `test_core_rules::token_set_one_token`
(a set of one token reproduces that token's saved columns within C1.1).

`atlas_core.token_set_need(dims: common.Dims, n_sets: int, memory_gb: float) -> dict[str, int]` (request `xref--1`
folded in as spec input; COMPLETENESS-4, FEASIBILITY-9): the holds of `token_set_effects` at the smallest chunk, in
bytes, keyed by name (the set's profile sums `NP * n_sets * 4`, Y and base per (plate, line) of one set column
`Wp * L * 4 * 3`, the saved donor and factor tables it reads `N * 96 + VP * 8`, the returned arrays
`n_sets * (6 * N + 9 * D) * 4`); xref's `need_part` sums it. Test: `test_core_rules::token_set_need_bound` (measured
RSS of a one-set call <= 1.10 x the sum + 0.10 GB).

### 3.13 Options of effects
| Option | dest | Default | result | Owner |
|---|---|---|---|---|
| `--vehicle LABEL` | vehicle | none (prefix 'DMSO') | effects | contract |
| `--exclude-plates LIST` (alias `--unreliable-plates`) | exclude_plates | none | effects | contract |
| `--min-cells N` | min_cells | none (registry 30) | effects (flags only) | contract |
| `--plate-factor-min-cpm X` | plate_factor_min_cpm | 0.0 | effects | core part (`OPTIONS`) |
| `--allow-token-overflow` | allow_token_overflow | off | build | core part |
Help of `--plate-factor-min-cpm`: "effects: tokens whose pooled CPM is below X are left out of the median ratio that
gives each plate-dose group's factor (default 0: every token; the e1e107c method used 2)". Help of
`--allow-token-overflow`: "build: drop list entries whose token id is outside the gene metadata's range and record
their count (default: stop)".

The excluded view (CORE-54, `--exclude-plates`): when the option names plates, effects computes 3.6-3.8 twice: once
with no plate excluded (the files of 3.10, identical to a run without the option) and once with the plates excluded
from `ref`, the peers and the used wells; the second set is written under `atlas/effects/exclude_plates/` with the same
file names and FileSpecs (`when = "exclude_plates"`): W2, position_effect, position_n_donors_used, Z, Z_unscaled,
plate_scale_gene, plate_ratio_gene, plate_ratio_gene_pass1, zA, zA_uncorrected, the 20 dd x gene arrays of 3.7, DD_A,
DD_A_uncorrected, DD_Az, DD_Az_uncorrected, beta, beta_uncorrected, rcor, rcor_uncorrected, beta_n, DD_beta, DD_rcor, DD_beta_uncorrected,
DD_rcor_uncorrected, genes.parquet, wells.parquet, drugdoses.parquet, vps.parquet. The excluded plates are the flag
`plate_excluded_by_option` (source option) in both sets. Tensor reads the default set only.

### 3.14 Memory and disk (`atlas_core.need`)
Sizes in bytes at REAL_DIMS (`Wp = ceil(N / P) = 96`, `cb = COL_BLOCK = 128`).
`mem_holds` (chunk size 1; the step with the largest sum is the flag step at the end, listed with the fixed holds):
| hold | formula | GB |
|---|---|---|
| modules imported (numpy, pandas, pyarrow) | constant | 0.150 |
| profile and well tables | NP * 96 + N * 400 | 0.007 |
| line_sum (pass 1) | L * G * 8 | 0.025 |
| line_cpm, pooled, median, comp counts | L * G * 4 + 4 * G * 8 | 0.015 |
| group arrays (mad1, ratio1, ratio2, FG) | 4 * VP * G * 4 | 0.042 |
| flag step: dense (well, gene) computed and final mask | 2 * N * G | 0.169 |
| largest working set of the other steps (pass 2a, for comparison) | Wp * G * 24 + L * G * 4 | 0.157 |
`mem_gb = 0.08 + 0.150 + 0.007 + 0.025 + 0.015 + 0.042 + 0.169 = 0.488` at REAL_DIMS. With larger memory, chunk sizes
grow by `common.chunk_size` with `bytes_per_block` = pass 2b `Wp * L * cb * 28`, sweeps `N * cb * 48 + D * cb * 96`,
pass 1 `G * 28` per profile.
`disk_bytes`: N x G float32 arrays (W1, W1_raw, position_effect, W2, Z, Z_unscaled) 6 * 337,145,088; N x G int16
(W1_n_lines, position_n_donors_used) 2 * 168,572,544; D x G float32 (18 arrays of 3.7) 18 * 283,964,464; D x G int8
(DD_call, DD_call_unscaled) 2 * 70,991,116; plate_base 175,596,400; VP x G (3) 3 * 10,535,784; slot_median 24,081,792;
plate_offset 3,511,928; line_cpm 12,542,600; legacy bool arrays 84,286,272 + 70,991,116 + 3,135,650; dense flags
(well, gene) 2 * 84,286,272, (dd, gene) 70,991,116, (line, gene) 2 * 3,135,650; N x L and D x L arrays 22 * 268,800
(zA_uncorrected N x L x 4 B and DD_Az_uncorrected D x L x 4 B added, OBJECTIVITY-11; the 268,800 B per array is the
larger N x L x 4 B, an upper bound for the D x L arrays);
tables, keys and legacy CSV views 40,000,000. Total 8.31 GB; with `--exclude-plates` +6.90 GB (`exclude_plates/*`).
`tmp_bytes`: `tmp:atlas/effects/W2_pass1.npy.tmp` 337,145,088 (sweeps A-B; the only temporary that is not an
output). The `.tmp` file of each output is the output itself before its rename and is counted in `disk_bytes`: cli
removes each converted stage's previous outputs (the files its FileSpecs match, and unmatched files of its folder)
after the preflight and before `run_stage` (C2.8; core 11.8 is applied in the contract), so the disk peak is the new
outputs plus the temporaries, as the C2.8 peak formula assumes. Build is `RESUMABLE` (C2.8) and keeps finished group
files.

---------------------------------------------------------------------------------------------------------------------

## 4. Stage tensor (`tahoemap/tensor.py`)

### 4.1 Interface
`run_stage(out, opts) -> dict`, `need(dims, opts)`. Options: `tensor_dtype` (float32 default | float16; RESULT),
`no_well_tensor` (RESULT), `memory_gb`. Reads `atlas/` and `atlas/effects/` only (C2.3). No module global of another
module is set (CORE-119); no value depends on `min_cells`.

### 4.2 Algorithm (gene-column chunks; no temporary R, CORE-117, CORE-118)
For each column chunk (unit COL_BLOCK; `chunk_size(memory_gb, bytes_per_block, n_blocks)`):
1. For each plate p: counts of every profile of p for the chunk's tokens (strided reads; split profiles summed),
   `Y` exactly as effects 3.3 step 1, `r1 = Y - plate_base[p]` (read from `atlas/effects/plate_base.npy`),
   `r1c = r1 - shift` (from `composition_shift.parquet`).
2. `R_W0[col, w, l] = r1c`; `R[col, w, l] = r1c - position_effect[w, col]` (CORE-111); NaN where the profile does not
   exist.
3. Checks (KEEP, CORE-121): `np.nanmedian` over lines of `R_W0` equals `W1` and of `r1` equals `W1_raw`, and
   `W1 - position_effect` equals `W2`, for the chunk: max |difference| over finite pairs and equal finiteness;
   `CHECK_TOL = 1e-4` (Param); above it, or a finiteness difference, stops the stage naming the array, the column and
   the difference; `info.json` `check_W1_max_diff`, `check_W1_raw_max_diff`, `check_W2_max_diff`.
4. Line centre and scale over `ref` wells (as effects: non-vehicle wells, every plate in the default set):
   `(line_center[l, col], line_scale[l, col], src) = robust_center_scale(R[col, :, l], ref)` (1.6, CORE-74);
   `Zl = (R - line_center) / line_scale / FG[vp of w, col]`; `Zl_unscaled` without `FG` (CORE-112).
5. Pooling per dd over its used wells (`wells.parquet` `dd`, `used_in_dd`): `DDL_lfc[col, d, l] = mean over finite
   R`; `DDL_lfc_W0` from R_W0; `DDL_lfc_raw` from `r1` (no shift, no position: the pooled R_raw twin);
   `DDL_z = sum(Zl) / sqrt(k)`; `DDL_z_unscaled` from `Zl_unscaled`. The vehicle dd rows are pooled the same way
   (CORE-114).
6. Raw layer: `well_counts[w, col]` (int64) = sum over every profile of the well (every line, the no-line-id group
   included) of the counts (CORE-115); `well_umi[w]` (float64) = sum of tot; `well_line_cells[w, l]` (int32),
   `well_line_umi[w, l]` (float64).
7. Writes through the block writer: R, R_W0 (unless `--no-well-tensor`: then neither is computed to disk and no
   temporary exists), DDL_* in `--tensor-dtype`; values beyond the float16 range are clipped to +-65504 and recorded
   (`ddl_value_clipped_float16`, `r_value_clipped_float16`; `info.json["n_clipped"]`) (CORE-113).
8. Flags: `tahoemap.tensor.flag_line_genes` (`line_cpm_lt_frac_pooled_cpm`), `flag_profiles`
   (`profile_expected_count_lt_expected_min`), `flag_clipped` (the two clipping flags).

R_raw (the per-well twin without shift and position) is not stored (brief default: R and R_W0, 34 GB at real size):
`R_raw[col, w, l] = R_W0[col, w, l] + shift_log2[profile(w, l)]` exactly (float32 addition of the saved values);
`test_core_rules::r_raw_derivation` checks it against a recomputation from counts; its pooled form `DDL_lfc_raw` is
stored.

### 4.3 Outputs (stage tensor)
| file | axes | dtype | role (twin_of) | required |
|---|---|---|---|---|
| R | gene, well, line | tensor_dtype | V | `when` = not no_well_tensor |
| R_W0 | gene, well, line | tensor_dtype | Tw (R) | as R |
| DDL_lfc | gene, dd, line | tensor_dtype | V | yes |
| DDL_lfc_W0 | gene, dd, line | tensor_dtype | Tw (DDL_lfc) | yes |
| DDL_lfc_raw | gene, dd, line | tensor_dtype | Tw (DDL_lfc_W0) | yes |
| DDL_z | gene, dd, line | tensor_dtype | V | yes |
| DDL_z_unscaled | gene, dd, line | tensor_dtype | Tw (DDL_z) | yes |
| line_center, line_scale | line, gene | float32 | V | yes |
| line_scale_source | line, gene | int8 | St | yes |
| well_counts | well, gene | int64 | St | yes |
| well_umi | well | float64 | St | yes |
| well_line_cells | well, line | int32 | St | yes |
| well_line_umi | well, line | float64 | St | yes |
| plate_base | plate, line, gene | float32 | V | legacy copy of `atlas/effects/plate_base.npy` (`legacy: explorer-export`) |
| line_measured | line, gene | bool | F | legacy: not set in `line_cpm_lt_frac_median_line` nor `line_cpm_lt_frac_pooled_cpm` (`legacy: tables, direction, query, explorer-export, checks`) |
`tensor_dtype` arrays declare their dtype through the option (contract change 11.3). `tensor/info.json`: `dtype`,
`keep_well`, `check_*` (St), `n_clipped` (St), `nonfinite` (St), `build` (St), `parameters`, `flag_thresholds`
(flag_record), `scale_source_counts` (St), legacy keys `min_cells`, `e_min`, `amb_frac` (flag_record: thresholds in
effect), `n_ambient_line_gene_pairs`, `n_low_count_values` (flag_tally), `line_z_threshold` (absent: no reader needs it
beyond the explorer's tolerant `get`). `tensor/README.md` from `schema.readme("tensor")`.

### 4.4 Memory and disk (`tensor.need`)
Per column block (cb = 128) at REAL_DIMS: well block arrays (R, R_W0, Zl, Zl_unscaled, finite masks)
`N * L * cb * 24` = 0.206 GB; dd block arrays (5 outputs) `D * L * cb * 20` = 0.145 GB; one plate's counts and Y
`Wp * L * cb * 16` = 0.010 GB; tables 0.010 GB; modules 0.150 GB. `mem_gb = 0.08 + 0.521 = 0.60` at chunk size 1.
`disk_bytes` (float32): R, R_W0 `G * N * L * 4` = 16,857,254,400 each (0 with `--no-well-tensor`); DDL_* (5)
`G * D * L * 4` = 14,198,223,200 each; well_counts `N * G * 8` = 674,290,176; plate_base 175,596,400; line_center,
line_scale `L * G * 4` each; line_measured, flag masks (line, gene) `L * G` each; small arrays 2 MB; total 105.6 GB
(float16: 52.9 GB; `--no-well-tensor` float32: 71.9 GB). `tmp_bytes`: none (`{}`): no temporary R
(e1e107c wrote a 16.86 GB `R.npy.tmp` also with `--no-well-tensor`, CORE-118); the `.tmp` of each output is counted in
`disk_bytes` and the previous outputs are removed at start (3.14).
`notes`: "R and R_W0 34 GB (float32) unless --no-well-tensor; DDL 71 GB float32 (35.5 GB float16)".

---------------------------------------------------------------------------------------------------------------------

## 5. `tahoemap/tlib.py` after conversion

Kept (shared helpers; behaviour as at e1e107c unless stated): `log`, `safe_console`, `start_run_log`, `log_exit`,
`keep_awake`, `disk_kind`, `py_cmd`, `REINDEX_HINT`, `data_parquets` (realpath, CORE-23), `discover` (2.2 step 1;
`INDEX_VERSION = 3`), `read_tables` (unchanged signature; logs the missing columns) and new `read_tables_checked(files, columns) -> (df,
missing)` (CORE-25: callers record `missing` in `build_info.json["metadata_columns_missing"]` /
`info.json["metadata_columns_missing"]`), `to_text`, `mem_available_gb`, `auto_workers`, `parse_conc_pairs(text) ->
list[(float, str)]` (every pair, CORE-27), `slot_of_well(text) -> int` (0..95, -1), `well_of_slot(slot) -> str`,
`robust_center_scale` (1.6; new signature `(M, rows)`, its only caller is atlas_core), `nanmedian0` (moved
from atlas_core), `fmt_list` (tables imports it: kept), `slot_from_well` (tables, vault import it: kept with its 1-based
e1e107c meaning, deprecated), `salt_base` (deprecated, 7.2), `LINE_ID_MISSING_TEXTS`, `COL_BLOCK`.

Deleted: `DMSO_PREFIX` (C3.1.4), `MIN_CELLS`, `LFC_MIN` (duplicates, CORE-17), `NULL_FRAC` and `null_threshold`
(CORE-18), `MIN_LINE_CELLS`, `MIN_LINES`, `ROW_SHIFT`, `TOXIC_BEST_WELL`, `COMPOSITION_FLAG`, `NOISY_PLATE` (flag
thresholds: registry only, C4.5), `UNRELIABLE_PLATES`, `unreliable_plates`, `mark_unreliable` (CORE-20), `S_GENES`,
`G2M_GENES`, `PROTEASOME_RE`, `PROTEASOME_EXCLUDE` (CORE-21/22: the xref package recreates them from the e1e107c text in
`tahoemap/data/gene_set_lists.json`), `METHOD_VERSION`, `parse_conc` (replaced), `well_name` (replaced),
`build_sample_map` (moved into `stream`), `dose_text`, `dose_key` (1.5), `feature_factors` (inlined in 3.6),
`cells_beyond_row` (inside `flag_dds` and the legacy unit), `is_toxic`, `find_failed_wells` (flag functions),
`load_cell_lines`, `load_drugs` (CORE-26/37/92: annotations are read by the xref and validate-genotype packages), `ROWS`
(replaced by `well_of_slot`), `bh` (no importer outside atlas_core; replaced by `common.bh_log10`). Constants
`MIN_SLOT_WELLS`, `POS_CLEAN_Z`, `PLATE_SCALE_MIN_WELLS`, `PLATE_SCALE_BAND` move to `atlas_core` (their only user) as
Params.

`atlas_core` keeps only the effects stage: `CONTRACT`, `VERSION = 4`, `run_stage`, `need`, the pass functions, the
flag functions of 3.9, `token_set_effects`, Params (7.1) and the deprecated names of 7.2. Deleted: `quiet` (CORE-52),
`norm_sf`, `t_sf` (replaced by common log10 functions), `bh_columns` (common.bh_log10), `robust_z`, `spearman`
(unused), `loo_matrix` (one `loo`), `dose_shape` (CORE-96, tables), `flags_for` (flag functions), `gene_flags`
(deprecated stub until tables lands: CORE-97 is the tables package's), `has_artifact`, `ARTIFACT_FLAGS` (CORE-87),
`_build_group`, `_file_plate`, `cmd_build` (CORE-51; the build code moves to `stream`), `load_profiles` (replaced),
`gene_columns`, `plate_block`, `log_cpm`, `plate_residuals`, `composition_shift`, `set_min_cells` (CORE-57),
`line_driver_changes`, `effects_ready`, `save_npy` (CORE-103: common writers), `unreliable_plates`, `row_medians`,
`best_higher_dose`, `replicate_r` (rewritten), `update_info`, `cmd_effects` (stub calling `run_stage`, kept for cli's
import until contract's final request), `EFFECTS_README` (CORE-93), class `FX`, `position_flag`, `gene_flag_col`,
`signif`, `drug_best_dose` (CORE-98..100), `N_PCS`, `TOP` (CORE-101), `MIN_CPM`, `EXPR_FRAC`, `ABUND_MIN_FRAC`,
`MIN_CELLS`, `BAD_IDS` (now `tlib.LINE_ID_MISSING_TEXTS`, applied to line ids only), `COMPOSITION_FLAG`,
`DISAGREE_*` (registry thresholds and `REPLICATE_*` Params).

`tensor` keeps `CONTRACT`, `VERSION = 3`, `run_stage`, `need`, its flag functions, and deprecated `AMB_FRAC = 0.25`,
`E_MIN = 2.0`, `measured_mask(expr_mask, line_cpm, pooled_cpm)` (the e1e107c rule, for legacy importers; no core
computation uses them). Deleted: `run` (replaced by `run_stage`), `_position_effect` (tensor reads `position_effect`),
the `R.npy.tmp` path.

---------------------------------------------------------------------------------------------------------------------

## 6. Flag registry part `tahoemap/data/flags/core.json`

`{"part": "core", "flags": [...]}` with the entries below (format C4.2). Common values: `source` "numeric" unless
stated; `fields` dtypes from `schema.DTYPES`; `inputs` name the files of 3.10 / 4.3. A branch flag (marks where a
method parameter chose a fallback value) has no threshold and carries the parameter's value as a field.

```json
[
 {"id": "no_reads_in_source", "level": ["gene"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_genes", "rule": "reads_total == 0",
  "definition": "the token has no read in any profile of the source",
  "inputs": ["atlas/effects/keys/genes.parquet:reads_total"], "thresholds": {}, "fields": {},
  "template": "no reads in the source (reads_total == 0: 0 reads in every profile)"},
 {"id": "gene_pooled_cpm_lt_min", "level": ["gene"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_genes", "rule": "pooled_cpm < {min_cpm}",
  "definition": "counts per million of the token over every profile pooled are below min_cpm",
  "inputs": ["atlas/effects/genes.parquet:pooled_cpm"],
  "thresholds": {"min_cpm": {"value": 2.0, "option": null, "unit": "CPM",
                             "definition": "pooled counts per million below which the flag is set"}},
  "fields": {"pooled_cpm": {"dtype": "float32", "definition": "pooled counts per million"}},
  "template": "pooled CPM {pooled_cpm:.3g}; flag rule pooled_cpm < {min_cpm}"},
 {"id": "line_cells_lt_min_line_cells", "level": ["line"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_lines", "rule": "n_cells < {min_line_cells}",
  "definition": "the line holds fewer cells over every well than min_line_cells",
  "inputs": ["atlas/effects/lines.parquet:n_cells"],
  "thresholds": {"min_line_cells": {"value": 200, "option": null, "unit": "cells",
                                    "definition": "cells per line below which the flag is set"}},
  "fields": {"n_cells": {"dtype": "int64", "definition": "cells of the line"}},
  "template": "{n_cells} cells in the line; flag rule n_cells < {min_line_cells}"},
 {"id": "line_without_line_id", "level": ["line"], "stage": "effects", "source": "design",
  "function": "tahoemap.atlas_core.flag_lines", "rule": "no_line_id",
  "definition": "the line groups the cells whose cell_line_id is null or one of '', none, nan, <na>, null",
  "inputs": ["atlas/effects/lines.parquet:no_line_id"], "thresholds": {},
  "fields": {"n_cells": {"dtype": "int64", "definition": "cells in the group"}},
  "template": "{n_cells} cells without a cell_line_id in the source, kept as one line"},
 {"id": "line_cells_lt_frac_median_line", "level": ["line"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_lines", "rule": "n_cells < {frac} * median over lines of n_cells",
  "definition": "the line holds fewer cells than frac times the median line",
  "inputs": ["atlas/effects/lines.parquet:n_cells"],
  "thresholds": {"frac": {"value": 0.02, "option": null, "unit": "fraction",
                          "definition": "fraction of the median line's cells below which the flag is set"}},
  "fields": {"n_cells": {"dtype": "int64", "definition": "cells of the line"},
             "median_n_cells": {"dtype": "float64", "definition": "median over lines of n_cells"}},
  "template": "{n_cells} cells; median line {median_n_cells:.0f}; flag rule n_cells < {frac} x median"},
 {"id": "line_composition_shift_not_computed", "level": ["line"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_lines", "rule": "n_comp_genes < COMP_MIN_GENES (shift set to 0)",
  "definition": "fewer composition genes than COMP_MIN_GENES: the composition shift of the line's profiles is 0",
  "inputs": ["atlas/effects/lines.parquet:n_comp_genes"], "thresholds": {},
  "fields": {"n_comp_genes": {"dtype": "int32", "definition": "composition genes of the line"},
             "comp_min_genes": {"dtype": "int32", "definition": "method parameter COMP_MIN_GENES"}},
  "template": "{n_comp_genes} composition genes < {comp_min_genes}: shift 0 for every profile of the line"},
 {"id": "line_cpm_lt_frac_median_line", "level": ["line", "gene"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_line_genes", "rule": "line_cpm < {frac} * median over lines of line_cpm",
  "definition": "the line's CPM of the token is below frac times the median line's CPM",
  "inputs": ["atlas/effects/line_cpm.npy", "atlas/effects/genes.parquet:median_line_cpm"],
  "thresholds": {"frac": {"value": 0.25, "option": null, "unit": "fraction",
                          "definition": "fraction of the median line's CPM below which the flag is set"}},
  "fields": {}, "template": "line CPM < {frac} x median line CPM"},
 {"id": "line_no_reads", "level": ["line", "gene"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_line_genes", "rule": "line_sum == 0",
  "definition": "no read of the token in any profile of the line",
  "inputs": ["atlas/effects/line_cpm.npy"], "thresholds": {}, "fields": {},
  "template": "0 reads of the token in the line"},
 {"id": "profile_cells_lt_min_cells", "level": ["profile"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_profiles", "rule": "n_cells < {min_cells}",
  "definition": "the profile (one well, one line) holds fewer cells than min_cells",
  "inputs": ["atlas/effects/keys/profiles.parquet:n_cells"],
  "thresholds": {"min_cells": {"value": 30, "option": "min_cells", "unit": "cells",
                               "definition": "cells per profile below which the flag is set"}},
  "fields": {"n_cells": {"dtype": "int32", "definition": "cells in the profile"}},
  "template": "{n_cells} cells in the profile; flag rule n_cells < {min_cells}"},
 {"id": "well_cells_lt_low_same_drug_gt_high", "level": ["well"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_wells",
  "rule": "cells_log2_vs_plate < {low} and max over other wells of the drug at conc >= this conc of cells_log2_vs_plate > {high}",
  "definition": "log2 cells of the well vs its plate is below low while another well of the same drug at an equal or larger conc is above high",
  "inputs": ["atlas/effects/wells.parquet:cells_log2_vs_plate", "atlas/effects/wells.parquet:conc"],
  "thresholds": {"low": {"value": -3.0, "option": null, "unit": "log2", "definition": "log2 cells vs plate below which the well counts as low"},
                 "high": {"value": -1.0, "option": null, "unit": "log2", "definition": "log2 cells vs plate above which another well counts as not low"}},
  "fields": {"cells_log2_vs_plate": {"dtype": "float64", "definition": "log2 cells of the well vs the plate's median non-vehicle well"},
             "max_other": {"dtype": "float64", "definition": "max cells_log2_vs_plate of the other wells of the drug at conc >= this"}},
  "template": "log2 cells vs plate {cells_log2_vs_plate:.2f} < {low}; same drug at >= dose {max_other:.2f} > {high}"},
 {"id": "well_position_tie", "level": ["well"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_wells", "rule": "slot_top_n == slot_second_n",
  "definition": "two barcode values of the chosen field have the top cell count of the sample; the smaller value gives the slot",
  "inputs": ["atlas/sample_map.csv:slot_top_n", "atlas/sample_map.csv:slot_second_n"], "thresholds": {},
  "fields": {"slot_top_n": {"dtype": "int64", "definition": "cells with the top barcode value"}},
  "template": "{slot_top_n} cells with each of two barcode values; slot from the smaller value"},
 {"id": "well_slot_purity_lt_min", "level": ["well"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_wells", "rule": "slot_purity < {min_purity}",
  "definition": "the share of the sample's cells with the top barcode value is below min_purity",
  "inputs": ["atlas/effects/wells.parquet:slot_purity"],
  "thresholds": {"min_purity": {"value": 0.9, "option": null, "unit": "fraction", "definition": "share below which the flag is set"}},
  "fields": {"slot_purity": {"dtype": "float64", "definition": "share of cells with the top barcode value"}},
  "template": "slot purity {slot_purity:.3f}; flag rule slot_purity < {min_purity}"},
 {"id": "well_position_donors_lt_min", "level": ["well"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_wells", "rule": "position_n_donors < MIN_SLOT_WELLS (position_effect 0)",
  "definition": "fewer non-vehicle wells of other drugs at the same slot than MIN_SLOT_WELLS: position effect 0 in every column",
  "inputs": ["atlas/effects/wells.parquet:position_n_donors"], "thresholds": {},
  "fields": {"position_n_donors": {"dtype": "int32", "definition": "other-drug wells at the slot"},
             "min_slot_wells": {"dtype": "int32", "definition": "method parameter MIN_SLOT_WELLS"}},
  "template": "{position_n_donors} other-drug wells at the slot < {min_slot_wells}: position effect 0"},
 {"id": "well_gene_lines_lt_n_lines_min", "level": ["well", "gene"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_well_genes", "rule": "W1_n_lines < {n_lines_min}",
  "definition": "W1 of the well and token is the median over fewer lines than n_lines_min",
  "inputs": ["atlas/effects/W1_n_lines.npy"],
  "thresholds": {"n_lines_min": {"value": 5, "option": null, "unit": "lines", "definition": "lines with a value below which the flag is set"}},
  "fields": {}, "template": "W1 from fewer than {n_lines_min} lines"},
 {"id": "well_gene_position_donors_lt_min", "level": ["well", "gene"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_well_genes",
  "rule": "position_n_donors >= MIN_SLOT_WELLS and position_n_donors_used < MIN_SLOT_WELLS (position_effect 0)",
  "definition": "pass-2 donors with a value and |pass-1 z| < POS_CLEAN_Z fewer than MIN_SLOT_WELLS: position effect 0 for this token",
  "inputs": ["atlas/effects/position_n_donors_used.npy", "atlas/effects/wells.parquet:position_n_donors"],
  "thresholds": {}, "fields": {}, "template": "pass-2 donors with a value fewer than MIN_SLOT_WELLS: position effect 0"},
 {"id": "well_line_fit_n_lt_min", "level": ["well", "line"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_well_lines", "rule": "beta_n < {n_min}",
  "definition": "the per-line slope of the well uses fewer called tokens with values than n_min",
  "inputs": ["atlas/effects/beta_n.npy"],
  "thresholds": {"n_min": {"value": 10, "option": null, "unit": "tokens", "definition": "tokens below which the flag is set"}},
  "fields": {}, "template": "slope from fewer than {n_min} tokens"},
 {"id": "dd_cells_lt_row_well_dose_rules", "level": ["dd"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dds",
  "rule": "cells < {cells_max} and b(cells, row) < {cells_max} and not cells_higher >= {higher_min} and not b_well_max >= {well_min}; b(c, r) = max(c, c - r) if |r| > {row_shift} else c; NaN r as 0",
  "definition": "mean log2 cells vs plate of the used wells is below cells_max, also after the row term b, the largest b over used wells is below well_min, and no larger conc of the drug reaches higher_min",
  "inputs": ["atlas/effects/drugdoses.parquet:cells_log2_vs_plate", "atlas/effects/drugdoses.parquet:row_cells_log2",
             "atlas/effects/drugdoses.parquet:cells_log2_max_higher_dose", "atlas/effects/wells.parquet:cells_log2_vs_plate",
             "atlas/effects/wells.parquet:row_cells_log2"],
  "thresholds": {"cells_max": {"value": -1.0, "option": null, "unit": "log2", "definition": "log2 cells vs plate below which the drug-dose counts as low"},
                 "row_shift": {"value": 0.8, "option": null, "unit": "log2", "definition": "|row value| above which the row counts as shifted"},
                 "higher_min": {"value": -1.0, "option": null, "unit": "log2", "definition": "larger-dose value at or above which the flag is not set"},
                 "well_min": {"value": -0.5, "option": null, "unit": "log2", "definition": "largest used-well value at or above which the flag is not set"}},
  "fields": {"cells": {"dtype": "float64", "definition": "mean cells_log2_vs_plate of the used wells"},
             "row": {"dtype": "float64", "definition": "mean row_cells_log2 of the used wells"},
             "b_well_max": {"dtype": "float64", "definition": "max over used wells of b(cells, row)"},
             "cells_higher": {"dtype": "float64", "definition": "cells_log2_max_higher_dose"}},
  "template": "log2 cells vs plate {cells:.2f} < {cells_max}, beyond row; largest used well {b_well_max:.2f} < {well_min}; larger dose {cells_higher:.2f} < {higher_min}"},
 {"id": "dd_cells_lt_other", "level": ["dd"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dds", "rule": "cells < {cells_max} and dd_cells_lt_row_well_dose_rules not set",
  "definition": "mean log2 cells vs plate of the used wells is below cells_max and the row, well and dose conditions of dd_cells_lt_row_well_dose_rules do not all hold",
  "inputs": ["atlas/effects/drugdoses.parquet:cells_log2_vs_plate"],
  "thresholds": {"cells_max": {"value": -1.0, "option": null, "unit": "log2", "definition": "log2 cells vs plate below which the flag can be set"}},
  "fields": {"cells": {"dtype": "float64", "definition": "mean cells_log2_vs_plate of the used wells"}},
  "template": "log2 cells vs plate {cells:.2f} < {cells_max}"},
 {"id": "dd_plate_row_shift", "level": ["dd"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dds", "rule": "|row_cells_log2| > {row_shift} or row_umi_per_cell_log2 < {row_umi_max}",
  "definition": "the other non-vehicle wells of the plate rows of the used wells differ from the plate in cells or UMI per cell",
  "inputs": ["atlas/effects/drugdoses.parquet:row_cells_log2", "atlas/effects/drugdoses.parquet:row_umi_per_cell_log2"],
  "thresholds": {"row_shift": {"value": 0.8, "option": null, "unit": "log2", "definition": "|row log2 cells| above which the flag is set"},
                 "row_umi_max": {"value": -0.4, "option": null, "unit": "log2", "definition": "row log2 UMI per cell below which the flag is set"}},
  "fields": {"row_cells_log2": {"dtype": "float64", "definition": "mean row log2 cells"},
             "row_umi_per_cell_log2": {"dtype": "float64", "definition": "mean row log2 UMI per cell"}},
  "template": "row log2 cells {row_cells_log2:.2f} (|x| > {row_shift}) or row log2 UMI/cell {row_umi_per_cell_log2:.2f} (< {row_umi_max})"},
 {"id": "dd_umi_or_genes_per_cell_lt", "level": ["dd"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dds",
  "rule": "(gpc < {gpc_max} and gpc - row_gpc < {gpc_max}) or (upc < {upc_max} and upc - row_upc < {upc_max}); NaN row as 0",
  "definition": "log2 genes per cell or log2 UMI per cell of the used wells vs the plate is below its threshold, also after subtracting the row value",
  "inputs": ["atlas/effects/drugdoses.parquet:genes_per_cell_log2_vs_plate", "atlas/effects/drugdoses.parquet:umi_per_cell_log2_vs_plate",
             "atlas/effects/drugdoses.parquet:row_genes_per_cell_log2", "atlas/effects/drugdoses.parquet:row_umi_per_cell_log2"],
  "thresholds": {"gpc_max": {"value": -0.3, "option": null, "unit": "log2", "definition": "log2 genes per cell below which the condition holds"},
                 "upc_max": {"value": -0.5, "option": null, "unit": "log2", "definition": "log2 UMI per cell below which the condition holds"}},
  "fields": {"gpc": {"dtype": "float64", "definition": "mean genes_per_cell_log2_vs_plate"},
             "upc": {"dtype": "float64", "definition": "mean umi_per_cell_log2_vs_plate"}},
  "template": "log2 genes/cell {gpc:.2f} (< {gpc_max}) or log2 UMI/cell {upc:.2f} (< {upc_max}), also against the row"},
 {"id": "dd_composition_shift_abs_ge", "level": ["dd"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dds", "rule": "|composition_shift_log2| >= {shift_min}",
  "definition": "the mean composition shift of the used wells is at least shift_min in absolute value",
  "inputs": ["atlas/effects/drugdoses.parquet:composition_shift_log2"],
  "thresholds": {"shift_min": {"value": 0.2, "option": null, "unit": "log2", "definition": "|shift| at or above which the flag is set"}},
  "fields": {"composition_shift_log2": {"dtype": "float64", "definition": "mean composition shift"}},
  "template": "composition shift {composition_shift_log2:+.3f} log2; flag rule |x| >= {shift_min}"},
 {"id": "dd_plate_factor_gt", "level": ["dd"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dds", "rule": "plate_factor > {factor_max}",
  "definition": "the mean plate factor (z divisor of the plate-dose group) of the used wells is above factor_max",
  "inputs": ["atlas/effects/drugdoses.parquet:plate_factor"],
  "thresholds": {"factor_max": {"value": 1.2, "option": null, "unit": "ratio", "definition": "factor above which the flag is set"}},
  "fields": {"plate_factor": {"dtype": "float64", "definition": "mean plate factor of the used wells"}},
  "template": "plate factor {plate_factor:.3f}; flag rule > {factor_max}"},
 {"id": "dd_all_wells_on_excluded_plates", "level": ["dd"], "stage": "effects", "source": "option",
  "function": "tahoemap.atlas_core.flag_dds", "rule": "every well of the drug-dose is on a plate named in --exclude-plates",
  "definition": "the excluded view pools every well of this drug-dose because none is on a plate left in",
  "inputs": ["atlas/effects/wells.parquet:plate", "atlas/effects/flags/plate_excluded_by_option.npy"], "thresholds": {},
  "fields": {"n_wells_all": {"dtype": "int32", "definition": "wells of the drug-dose"}},
  "template": "all {n_wells_all} wells on plates named in --exclude-plates"},
 {"id": "dd_well_position_donors_lt_min", "level": ["dd"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dds", "rule": "any used well set in well_position_donors_lt_min",
  "definition": "at least one used well has fewer other-drug wells at its slot than MIN_SLOT_WELLS",
  "inputs": ["atlas/effects/flags/well_position_donors_lt_min.npy"], "thresholds": {},
  "fields": {"n_wells_set": {"dtype": "int32", "definition": "used wells set in well_position_donors_lt_min"}},
  "template": "{n_wells_set} used wells with position effect 0 (too few other-drug wells at the slot)"},
 {"id": "dd_replicate_r_lt", "level": ["dd"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dds",
  "rule": "n_wells >= {min_wells} and n_sig_genes >= {min_sig} and replicate_r < {r_max}",
  "definition": "the mean pairwise Pearson r of the used wells' z over the top tokens by |DD_z| is below r_max",
  "inputs": ["atlas/effects/drugdoses.parquet:replicate_r", "atlas/effects/drugdoses.parquet:n_sig_genes",
             "atlas/effects/drugdoses.parquet:n_wells"],
  "thresholds": {"min_wells": {"value": 2, "option": null, "unit": "wells", "definition": "used wells needed"},
                 "min_sig": {"value": 100, "option": null, "unit": "tokens", "definition": "called tokens needed"},
                 "r_max": {"value": 0.1, "option": null, "unit": "r", "definition": "r below which the flag is set"}},
  "fields": {"replicate_r": {"dtype": "float64", "definition": "mean pairwise r"},
             "n_sig_genes": {"dtype": "int32", "definition": "called tokens"},
             "n_wells": {"dtype": "int32", "definition": "used wells"}},
  "template": "replicate r {replicate_r:.3f} < {r_max} over {n_wells} wells; {n_sig_genes} called tokens"},
 {"id": "dd_called_genes_lt_min", "level": ["dd"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dds", "rule": "n_sig_genes < {min_called_genes}",
  "definition": "the per-line slopes of the drug-dose use fewer called tokens than min_called_genes",
  "inputs": ["atlas/effects/drugdoses.parquet:n_sig_genes"],
  "thresholds": {"min_called_genes": {"value": 20, "option": null, "unit": "tokens", "definition": "called tokens below which the flag is set"}},
  "fields": {"n_sig_genes": {"dtype": "int32", "definition": "called tokens"}},
  "template": "{n_sig_genes} called tokens; flag rule < {min_called_genes}"},
 {"id": "dd_gene_position_donors_lt_min", "level": ["dd", "gene"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_dd_genes", "rule": "any used well set in well_gene_position_donors_lt_min for the token",
  "definition": "at least one used well has position effect 0 for the token because of too few pass-2 donors",
  "inputs": ["atlas/effects/flags/well_gene_position_donors_lt_min.npy"], "thresholds": {}, "fields": {},
  "template": "a used well with too few pass-2 donors for this token (position effect 0)"},
 {"id": "plate_excluded_by_option", "level": ["plate"], "stage": "effects", "source": "option",
  "function": "tahoemap.atlas_core.flag_plates", "rule": "plate label named in --exclude-plates",
  "definition": "the plate is left out of the reference spread, the peers and the pooled wells of the excluded view",
  "inputs": ["atlas/effects/plates.parquet:plate_label"], "thresholds": {}, "fields": {},
  "template": "named in --exclude-plates"},
 {"id": "vp_plate_factor_no_peers", "level": ["vp"], "stage": "effects", "source": "numeric",
  "function": "tahoemap.atlas_core.flag_vps", "rule": "n_peer_groups == 0 (factor 1)",
  "definition": "no group of the same conc on another plate: the plate factor of the group is 1",
  "inputs": ["atlas/effects/vps.parquet:n_peer_groups"], "thresholds": {}, "fields": {},
  "template": "no group of the same dose on another plate: factor 1"},
 {"id": "line_cpm_lt_frac_pooled_cpm", "level": ["line", "gene"], "stage": "tensor", "source": "numeric",
  "function": "tahoemap.tensor.flag_line_genes", "rule": "line_cpm < {frac} * pooled_cpm",
  "definition": "the line's CPM of the token is below frac times the token's pooled CPM",
  "inputs": ["atlas/effects/line_cpm.npy", "atlas/effects/genes.parquet:pooled_cpm"],
  "thresholds": {"frac": {"value": 0.25, "option": null, "unit": "fraction", "definition": "fraction of pooled CPM below which the flag is set"}},
  "fields": {}, "template": "line CPM < {frac} x pooled CPM"},
 {"id": "profile_expected_count_lt_expected_min", "level": ["profile"], "stage": "tensor", "source": "numeric",
  "function": "tahoemap.tensor.flag_profiles",
  "rule": "n_tokens_below > 0 with n_tokens_below = #tokens with line_cpm * umi / 1e6 < {expected_min}",
  "definition": "tokens whose expected count in the profile (line CPM x profile UMI / 1e6) is below expected_min; per token: line_cpm < cpm_cut",
  "inputs": ["atlas/effects/line_cpm.npy", "tensor/well_line_umi.npy"],
  "thresholds": {"expected_min": {"value": 2.0, "option": null, "unit": "counts", "definition": "expected count below which a token counts"}},
  "fields": {"umi": {"dtype": "float64", "definition": "UMI of the profile"},
             "cpm_cut": {"dtype": "float64", "definition": "expected_min x 1e6 / umi"},
             "n_tokens_below": {"dtype": "int32", "definition": "tokens with line_cpm < cpm_cut"}},
  "template": "{n_tokens_below} tokens with expected count < {expected_min} (line CPM < {cpm_cut:.3g}; profile UMI {umi:.0f})"},
 {"id": "ddl_value_clipped_float16", "level": ["gene", "dd", "line"], "stage": "tensor", "source": "numeric",
  "function": "tahoemap.tensor.flag_clipped", "rule": "|value| > 65504 before the float16 cast",
  "definition": "a DDL value outside the float16 range was stored as +-65504 (--tensor-dtype float16)",
  "inputs": ["tensor/DDL_lfc.npy", "tensor/DDL_z.npy"], "thresholds": {},
  "fields": {"array": {"dtype": "int8", "definition": "0 DDL_lfc, 1 DDL_lfc_W0, 2 DDL_lfc_raw, 3 DDL_z, 4 DDL_z_unscaled"},
             "value": {"dtype": "float64", "definition": "value before the cast"}},
  "template": "value {value:.6g} stored as +-65504 (float16; array code {array})"},
 {"id": "r_value_clipped_float16", "level": ["gene", "well", "line"], "stage": "tensor", "source": "numeric",
  "function": "tahoemap.tensor.flag_clipped", "rule": "|value| > 65504 before the float16 cast",
  "definition": "an R or R_W0 value outside the float16 range was stored as +-65504 (--tensor-dtype float16)",
  "inputs": ["tensor/R.npy", "tensor/R_W0.npy"], "thresholds": {},
  "fields": {"array": {"dtype": "int8", "definition": "0 R, 1 R_W0"},
             "value": {"dtype": "float64", "definition": "value before the cast"}},
  "template": "value {value:.6g} stored as +-65504 (float16; array code {array})"}
]
```
Notes:
- Levels and storage (C4.4): (well, gene) 84.3 M, (dd, gene) 71.0 M, (line, gene) 3.1 M, (profile) 67,200 positions at
  REAL_DIMS: dense; (gene, dd, line) and (gene, well, line): sparse records (rows only where set; zero rows with
  float32).
- Thresholds that equal no module constant name upper-cased (C4.5): `min_cpm`, `min_line_cells`, `frac`, `min_cells`,
  `low`, `high`, `min_purity`, `n_lines_min`, `n_min`, `cells_max`, `row_shift`, `higher_min`, `well_min`,
  `row_umi_max`, `gpc_max`, `upc_max`, `shift_min`, `factor_max`, `min_wells`, `min_sig`, `r_max`,
  `min_called_genes`, `expected_min`. Core deletes the constants `MIN_CPM`, `MIN_LINE_CELLS`, `MIN_CELLS`,
  `ROW_SHIFT` that would collide; the deprecated `MIN_LINES`, `MIN_SIG_BETA`, `PLATE_SCALE_FLAG`, `AMB_FRAC`,
  `E_MIN` do not collide with any threshold name.
- `cell-cycle shift` (e1e107c, from the S/G2M module values) is not a core flag: the xref effects part computes the
  module values and its flag (CORE-86, A2).
- `docs/flags/core.md` = `flags.doc_markdown("core")` (C4.8).

---------------------------------------------------------------------------------------------------------------------

## 7. Schema part `tahoemap/schema_parts/core.py`

### 7.1 Contents
- `PACKAGE = "core"`; `FILESPECS`: every file of 2.3, 3.10, 3.11, 3.13 (excluded view), 4.3, stage READMEs and
  info.json files, with the columns, axes, rows, keys, order and roles above.
- `AXES`: `build_row` (entity "", size "" - rows of one group file), `token` (entity "", size "G": source token id
  order of the pseudobulk arrays).
- `OPTIONS`: `--plate-factor-min-cpm` and `--allow-token-overflow` (3.13).
- `PARAMS` (`Param(name, stage, module, attr, definition, unit, package="core")`; method parameters only: the sizing
  constants `COL_BLOCK`, `BUILD_BATCH_ENTRIES`, `HF_FILE_BYTES`, `PREFETCH` change no value and are not Params):
  effects: `COMP_POOLED_MIN_CPM` (2.0 CPM), `COMP_MIN_CPM` (10.0 CPM), `COMP_LINE_FRAC` (0.25), `COMP_MIN_GENES` (200),
  `MIN_SLOT_WELLS` (3), `POS_CLEAN_Z` (3.0), `PLATE_SCALE_MIN_WELLS` (20), `PLATE_SCALE_BAND` (1.3), `MAD_SCALE`
  (1.4826), `PSEUDO_COUNT` (0.5), `LIB_PSEUDO` (1.0), `ABUND_VAR_FLOOR` (0.25), `REPLICATE_TOP` (500), `REPLICATE_MIN_N`
  (10), `Q_CUT` (0.10), `LFC_MIN` (log2 1.2); tensor: `CHECK_TOL` (1e-4).
- `LABEL_RULES`: `LabelRule("line_id_missing_text", "cell_line_id null, or its stripped lower-case text in
  {'', 'none', 'nan', '<na>', 'null'}: the cell joins the no-line-id group", "core")`.
- `ENTITIES`, `COMMANDS`, `XREF_*`: none.

### 7.2 Deprecated names (C3.7, C7.2), in each module's `DEPRECATED` dict and in `plan/requests/core--final.md`
| Module | Name | Importers (e1e107c) | Until package |
|---|---|---|---|
| atlas_core | `EFFECTS_VERSION` (= VERSION), `cmd_effects` (calls run_stage) | cli | contract (final) |
| atlas_core | `MIN_LINES` (5), `MIN_SIG_BETA` (20) | explorer | explorer-export |
| atlas_core | `PLATE_SCALE_FLAG` (1.2) | explorer, tables | explorer-export |
| atlas_core | `NOISE_RNA_RE` | embed, query, tables | lookups (last of space, lookups, tables) |
| atlas_core | `gene_flags` (e1e107c body, reading its own literals) | tables | tables |
| tensor | `AMB_FRAC`, `measured_mask` | direction, tables, vault | explorer-export (direction is deleted by explorer-export / comparisons) |
| tensor | `E_MIN` | vault | vault |
| tlib | `salt_base` | direction, direction_view, embed, mechanisms, query, reference, review/dossier, tables, validate, vault, tests/test_direction.py | explorer-export |
| tlib | `slot_from_well` (1-based) | tables, vault | vault |
| tlib | `fmt_list` | tables | tables |
| stream | `build`, `build_local`, `fetch_metadata`, `FILE_PLATES` | cli | contract (final) |
| stream | `IN_FLIGHT`, `T`, `_JOB`, `_stop_pool`, `_tie_children_to_this_process`, `subprocess` | tests/test_windows.py | harness (final) |
`atlas_core.LFC_MIN` and `Q_CUT` are not deprecated: they are core's Params, imported by legacy modules until those
read `info.json["parameters"]` (C5.9). Converted modules of core use none of the deprecated names.

---------------------------------------------------------------------------------------------------------------------

## 8. Dispositions of the items routed to core

Tests named `test_core_rules::<check>` are checks of `tests/test_core_rules.py` (section 10.2); "inert" and
"invariance" are the harness drivers `tests/test_inert.py` and `tests/test_invariance.py` (C6).

#### CORE-18 — DELETE — package `core`
`tlib.NULL_FRAC` and `tlib.null_threshold` are deleted (no stage calls them; no importer outside tlib). The genotype
verdict they encoded is not recreated anywhere in core. Test: `test_contract.imports_resolve`; `grep -n
"null_threshold\|NULL_FRAC" tahoemap` returns nothing.

#### CORE-19 — FLAG — package `core`
Every distinct `cell_line_id` is a line of every effects and tensor array (3.2 step 3); `MIN_LINE_CELLS` is deleted.
Lines with `n_cells < 200` carry the flag `line_cells_lt_min_line_cells` (threshold `min_line_cells` 200, registry
only). Test: `test_core_rules::every_line_written` (the synthetic line planted with 150 cells is a row of
`lines.parquet`, has finite `line_cpm`, `A`, `DD_A` and tensor values, and its flag is set).

#### CORE-20 — OPTION-OFF — package `core`
`tlib.UNRELIABLE_PLATES`, `unreliable_plates`, `mark_unreliable` are deleted. Plates are excluded only when the user
names them with `--exclude-plates` (alias `--unreliable-plates`, default none; option owned by contract); names are
matched exactly against `plate_label` (no digit matching); a name that matches no plate stops the stage listing the
plate labels. Excluded values are an additional view (3.13); the default files are always the no-exclusion values.
Test: `test_core_rules::exclude_plates_view` (default files equal a run without the option bitwise; the view under
`atlas/effects/exclude_plates/` differs only in the listed arrays; the flag `plate_excluded_by_option` is set for the
named plate in both).

#### CORE-23 — FIX — package `core`
`tlib.data_parquets` compares `os.path.normcase(os.path.realpath(p))` of the data folder, the output folder and every
file (1.8 item 2). Test: `test_core_rules::realpath_output` (an output folder reached through a symlink inside the
data folder is not indexed; on Windows the harness case uses a junction).

#### CORE-24 — SCHEMA — package `core`
`build_info.json["source_tables_not_read"]` lists every index class no numeric stage reads, with files and reason
(2.2 step 9); FileSpec key role run_fact (paths). The verbatim copy of Tahoe's DE table is the xref package's
(`--with-tahoe-de`). Test: `test_core_rules::source_tables_recorded` (the synthetic pseudobulk DE file is listed with
kind "pseudobulk").

#### CORE-25 — FIX — package `core`
New `tlib.read_tables_checked(files, columns) -> (df, missing)`: `missing` = requested columns absent from at least
one file, with the files; `read_tables` keeps its signature and logs the same list. Build and effects record them in
`build_info.json["metadata_columns_missing"]` / `info.json["metadata_columns_missing"]` (`{column: [files]}`, role
run_fact for the paths). A key column (`sample`, `token_id`, `cell_line_id`, `plate`, `drug`) missing stops the stage.
Test: `test_core_rules::missing_columns_recorded` (gene metadata without `ensembl_id`: recorded, labels fall back as
3.2 step 3 states).

#### CORE-27 — FIX — package `core`
`tlib.parse_conc_pairs` returns every (conc, unit) pair; `sample_map.csv` gets `conc_source`, `unit`, `n_conc_pairs`,
`conc_pairs` (2.3). Two units within one drug stop the build (`UnitConflict`, naming drug, units and up to 20 samples);
duplicate sample-metadata rows that differ stop it (`SampleConflict`), identical ones are counted
(`sample_metadata_duplicate_rows`). `drop_duplicates("sample")` is deleted. Tests: `test_core_rules::conc_pairs`,
`unit_conflict`, `sample_conflict` (synthetic inputs built in the test's scratch folder).

#### CORE-28 — DELETE — package `core`
`plate_num` is not written (sample_map.csv, wells.csv legacy view). Plates are ordered by `keys.plate_ranks`
(`plates.parquet` `plate`). Readers of `plate_num` at e1e107c: none outside tlib (tables/explorer list columns
generically). Test: `test_contract.schema_files` (the column is not in any FileSpec).

#### CORE-29 — TWIN — package `core`
`conc_source` (parsed value) beside `conc` (vehicle 0.0) in `sample_map.csv` and `wells.parquet` (role twin, `twin_of`
conc). Test: `test_core_rules::conc_pairs` (vehicle wells: `conc == 0`, `conc_source` the parsed value).

#### CORE-30 — FIX — package `core`
Well positions: per (sample, field) the top value by a stable sort on (n desc, value asc); a tie at the top writes
`slot_top_tied`, `slot_top_n`, `slot_second_n` and the flag `well_position_tie` (2.2 step 8). Test:
`test_core_rules::barcode_tie` (a sample planted with two values of equal count gets the smaller value and the flag;
the result is the same with the `_barcodes.csv` rows reversed).

#### CORE-31 — KEEP + FLAG — package `core`
The field choice rule (score = median purity - 0.01 x duplicate positions) is kept. `build_info.json["well_position"]`
records source, median and min purity, the count of samples with purity < 0.9 and of tied samples; per well
`slot_purity` and the flag `well_slot_purity_lt_min` (threshold `min_purity` 0.9). The log line stays and quotes the
numbers. Test: `test_core_rules::well_position_record`.

#### CORE-32 — FLAG — package `core`
`find_failed_wells` is deleted; its rule is the flag `well_cells_lt_low_same_drug_gt_high` (thresholds `low` -3.0,
`high` -1.0; registry entry, section 6) computed by `atlas_core.flag_wells` from `wells.parquet`. No well is removed
(CORE-53). The legacy `failed_wells.csv` lists the flagged wells (3.11, role flag). The docstring states the
inequalities only. Test: `test_core_rules::every_well_flagged`.

#### CORE-33 — FLAG + NUMBERS-ONLY — package `core`
`is_toxic` and `TOXIC_BEST_WELL` are deleted; the four inequalities are the flag `dd_cells_lt_row_well_dose_rules`
(thresholds `cells_max` -1.0, `row_shift` 0.8, `higher_min` -1.0, `well_min` -0.5) and the remainder
`dd_cells_lt_other`; templates quote the values and thresholds. Test: `test_core_rules::dd_cell_flags` (on the planted
dd the flag sets equal the e1e107c labels "toxic" / "low cells (technical?)" computed by `old_method_equivalence`).

#### CORE-34 — FIX — package `core`
`cells_beyond_row` is deleted from tlib. Written values are `cells_log2_vs_plate` and `cells_log2_minus_row = c - row`
(plain, NaN when the row has no peer). The switch at `|row| > row_shift` exists only inside `flag_dds` (and the legacy
flag-role column `cells_log2_beyond_row` of wells.csv, 3.11). Test: `test_contract.ft_scan` (no read of `row_shift`
outside FLAG_FUNCTIONS); inert `extreme` (thresholds at extremes move no value).

#### CORE-36 — LABEL-FREE — package `core`
An unknown dose (NaN conc) is keyed by the plate index: dose text `f"plate {plate}"`, dd identity (drug, plate index)
(1.5). Test: invariance variant N (plate labels renamed: dd rows, keys and values identical).

#### CORE-38 — LABEL-FREE — package `core`
Group files are numbered by (total input bytes desc, plate label) and that numbering is a run fact
(`group_index.json`); no output row order depends on it: effects orders by keys (plates by `plate_rank`, wells by
`well_key`). `sample_map.csv` has no declared order (keyed by sample). Test: invariance variant N and S (layout).

#### CORE-39 — KEEP + TEST — package `core`
The smallest-plate assignment of a two-plate file is kept; effects sums the rows of one profile over group files
(3.2 step 1). Test: `test_core_rules::split_plate_sum` (the synthetic file planted with rows of two plates: profile
counts equal a recount from the expression files; the same result when the file is assigned to the other plate by
renaming plate labels, variant N).

#### CORE-40 — FIX — package `core`
`hf/file_plates.json` is read with `common.read_json` and written with `common.write_json` (atomic) after each new
file. Test: `test_core_rules::atomic_writes` (static: no `open(..., "w")`, `json.dump(` to a handle, `.to_csv(`,
`np.save(`, `os.remove(`, `os.replace(` in stream, atlas_core, tensor, tlib).

#### CORE-41 — FIX — package `core`
`build_info.json`, `sample_map.csv`, `well_position_check.csv` are written with `common.write_json` /
`common.write_table` (FileSpec-validated). `build_info.json` gains `source_tables_not_read`, `file_list_source`,
`entry0`, `n_entries_outside_token_range`, `value_outside_token_range`, `line_id_missing`, `well_position`,
`metadata_columns_missing`, `sample_metadata_duplicate_rows`. The vehicle rule is not a build fact (1.4): it is
recorded by effects. Test: `atomic_writes`; `test_contract.schema_files`.

#### CORE-42 — FIX — package `core`
Side-file names are derived from the base name: `os.path.join(dirname(m), basename(m).replace("_profiles.csv",
"_barcodes.csv"))` (and `_samples.csv`), in stream and in effects pass 1. Test: `test_core_rules::base_name_replace`
(an output folder named `x_profiles` runs build and effects).

#### CORE-43 — FIX — package `core`
Worker count from `stream.need` and `--memory-gb` (2.2 step 5, 2.4); the accumulator is allocated once from the key
pre-pass (2.2 step 4a), no concatenation growth. Test: `test_scale` at `--stages build` reports peak RSS <= `mem_gb`
of `need` (scale check, 10.4).

#### CORE-44 — KEEP — package `core`
The assumed naming is kept as the fallback; `build_info.json["file_list_source"]` = "api" | "assumed naming" (role
statistic) and is copied to `atlas/effects/info.json["build"]` and `tensor/info.json["build"]`. Test:
`test_core_rules::build_record` (local build: "local index").

#### CORE-45 — KEEP — package `core`
`--limit-files` unchanged (off by default); `limit_files` in `build_info.json`, in the build stamp (options) and in
`info.json["build"]` of effects and tensor. Test: `build_record`.

#### CORE-46 — KEEP + FLAG — package `core`
`partial`, `n_files_missing`, `n_files_expected` are written to `build_info.json` and copied into
`info.json["build"]` of effects and tensor; the stamps carry them through contract change 11.5; the explorer header
reads them (explorer-export). Test: `build_record` (a run with one expression file removed and `--allow-partial`:
`partial = true`, `n_files_missing = 1` in all three).

#### CORE-47 — FIX — package `core`
Out-of-range token ids are counted per group and in total (`n_entries_outside_token_range`,
`value_outside_token_range`); the build stops when the count is > 0 unless `--allow-token-overflow` (new core option,
RESULT for build). Test: `test_core_rules::token_overflow` (planted entry with id G: stop; with the option: dropped,
counts 1 and its value).

#### CORE-48 — KEEP + TEST — package `core`
Entry 0 of each cell list is not summed; `build_info.json["entry0"]` records its distinct token ids with cell counts
and the value range; more than one distinct id stops the build (`MarkerError`). Test: `test_core_rules::marker_entry0`
(synthetic data: one id; a planted second id stops the build).

#### CORE-49 — FIX — package `core`
`smeta.setdefault` is replaced by the per-sample (plate, drug) set; more than one pair stops the build
(`SampleConflict`, naming the sample and pairs). Test: `sample_conflict`.

#### CORE-50 — FIX — package `core`
A file whose `plate` statistics or column cannot be read stops the build with the file path (`common.printable`) and
the exception text; there is no "unknown" group. Test: `test_core_rules::unreadable_file_stops`.

#### CORE-51 — DELETE — package `core`
`atlas_core.cmd_build` and its helpers `_build_group`, `_file_plate` are deleted from atlas_core (the build lives in
stream; `check_extra_groups` keeps finished groups). Test: `test_contract.imports_resolve`.

#### CORE-52 — FIX — package `core`
`atlas_core.quiet()` is deleted (no importer). The process-wide `warnings.filterwarnings("ignore",
category=RuntimeWarning)` of `cli.py` (line 840 at e1e107c) is the contract's: change 11.11 removes it. All-NaN warnings
are silenced only around `nanmedian0`/`np.nanmedian` calls; NaN and inf counts per written array go to
`info.json["nonfinite"]` (1.7). Tests: `test_core_rules::no_global_warnings` (static: no `filterwarnings("ignore"`
without a `catch_warnings` block, no `np.seterr(` in core modules) and `nonfinite_counts` (counts equal a recount of the
saved arrays).

#### CORE-53 — FLAG — package `core`
Every well of the sample map is a row of `wells.parquet` and of every well-axis array (W1 ... Z, A, beta, R, R_W0) and
is pooled into its dd (default: used); the e1e107c rule is the flag `well_cells_lt_low_same_drug_gt_high`. Test:
`every_well_flagged` (the planted well: present in every layer, finite where it has counts, flag set; DD_lfc of its dd
includes it: equals the mean over all wells).

#### CORE-54 — OPTION-OFF — package `core`
Default: no plate is excluded, so `ref`, peers and used wells cover every plate. With `--exclude-plates`, the excluded
view of 3.13; the columns `unreliable_plate`, `unreliable_plate_only`, `wells_left_out` exist only in the legacy CSV
views (role flag / label), and the flag `plate_excluded_by_option` / `dd_all_wells_on_excluded_plates` replace them.
Test: `exclude_plates_view`.

#### CORE-55 — FLAG — package `core`
Cells without a cell-line id form one line entry (`cell_line_id = ""`, `no_line_id = True`, flag
`line_without_line_id`) in every line axis; their counts are in the well totals, the well context and
`tensor/well_counts.npy`. The membership rule is the LabelRule `line_id_missing_text` (1.3). Test:
`test_core_rules::no_line_id_group` (planted cells with null and "nan" ids: one line, counts equal the recount).

#### CORE-56 — FLAG — package `core`
`Y` is computed for every profile with >= 1 cell (3.3 step 1); `MIN_CELLS` decides nothing in effects or tensor;
`profile_cells_lt_min_cells` (threshold `min_cells` 30, option `--min-cells`) is the flag. Test: inert mode
`min_cells` (every value bitwise equal with `--min-cells 1` and `--min-cells 1000`; only the flag units differ).

#### CORE-57 — FLAG — package `core`
The data-dependent reset of `MIN_CELLS` (`med < 4 * MIN_CELLS`) and the module global are deleted; the threshold in
effect is `flags.threshold("profile_cells_lt_min_cells", "min_cells")`, recorded in `info.json["flag_thresholds"]` and,
for legacy readers, `info.json["min_cells"]` (role flag_record). Test: inert `min_cells`; `test_contract.ft_scan`.

#### CORE-58 — DELETE — package `core`
The column filter `pooled >= MIN_CPM` is deleted: every token `0..G-1` is a column of genes.parquet and of every gene
axis. Tokens with `reads_total == 0` carry `no_reads_in_source`; tokens under 2 CPM carry `gene_pooled_cpm_lt_min`.
Values that used the filter as a method choice keep their e1e107c sets through method parameters: composition gene set
(`COMP_POOLED_MIN_CPM`, CORE-N03) and plate-factor median (`--plate-factor-min-cpm`, CORE-N04). Test:
`every_token_column` (G = 1205 columns at seed 0; zero-read tokens flagged; R/DDL have G gene rows).

#### CORE-59 — LABEL-FREE — package `core`
Presence by token id only; `symbol` is a label (empty allowed, ";"-joined when several rows). Test:
`every_token_column` (the tokens without a gene-metadata row are columns); invariance variant K (symbols renamed:
identical values).

#### CORE-60 — KEEP + FIX — package `core`
The label rule is kept for the legacy `genes.csv` `label` column; `genes.parquet` writes every distinct symbol and
ensembl id (";"-joined, sorted), so no metadata row is dropped; `info.json["n_tokens_metadata_conflict"]` counts tokens
with more than one distinct symbol or ensembl id. Test: `test_core_rules::gene_metadata_conflict` (planted duplicate
row with another symbol: both in `symbol`, count 1).

#### CORE-62 — FLAG — package `core`
`Y[:, ~expr_mask] = nan` is deleted: values exist for every (line, gene). The rule is the flag
`line_cpm_lt_frac_median_line` (level line x gene, `frac` 0.25); `expr_mask.npy` is a legacy flag-role unit (3.11);
`n_lines_expressing` exists only in legacy genes.csv (role flag_tally) and genes.parquet has `n_lines_with_reads`.
Test: `tensor_values_and_flags` (values finite where the old mask was false; mask equals the flag's complement).

#### CORE-63 — FLAG + TEST — package `core`
Zero-read tokens are columns with values computed by the same formulas (Y from the pseudocount) and flagged
`no_reads_in_source` (gene) and `line_no_reads` (line x gene); they form one `gene_key_tie_group` (identical
data_digest). Tests: `every_token_column` (4 zero-read tokens at seed 0: {0, 1, 2, 221} before plants; their values
written as computed; flags set); scale check with `--zero-read-tokens 200`; inert modes include them.

#### CORE-64 — FLAG — package `core`
`abund_ok` is deleted: A, A2, zA, VA, DD_A, DD_A_uncorrected, DD_Az for every line; `line_cells_lt_frac_median_line`
(`frac` 0.02) is the flag; `lines.parquet` has no `in_growth_analysis`; the legacy `lines.csv` keeps it as a
flag-role unit (3.11, listed in core--final). Test: `every_line_written` (planted small line has finite A).

#### CORE-65 — FLAG — package `core`
Shift 0 because of `n_comp_genes < COMP_MIN_GENES` is flagged `line_composition_shift_not_computed` (field
`comp_min_genes`); profile-level shifts are in `composition_shift.parquet` with the line flag. Test:
`test_core_rules::composition_branch` (a planted line with < 200 composition genes: flag set; shift 0).

#### CORE-66 — TWIN — package `core`
Values without the composition shift: `W1_raw` (well), `DD_lfc_raw` (dd), `beta_uncorrected`, `rcor_uncorrected`,
`DD_beta_uncorrected`, `DD_rcor_uncorrected`, `DDL_lfc_raw` (tensor), and the shift itself (`composition_shift.parquet`
`shift_log2`, wells `composition_shift_log2`), from which `R_raw = R_W0 + shift` (4.2). Test:
`r_raw_derivation`; `old_method_equivalence` (W1_raw recomputed from counts).

#### CORE-67 — UNCAP — package `core`
`composition_shift.parquet` has every profile (NP rows), with `n_cells` and the profile flags. Test:
`every_well_flagged` (row count = NP from keys).

#### CORE-68 — FLAG — package `core`
`W1[cnt < MIN_LINES] = nan` is deleted: W1 wherever >= 1 line has a value; `W1_n_lines` written; flag
`well_gene_lines_lt_n_lines_min` (`n_lines_min` 5). `MIN_LINES` stays only as a deprecated name (7.2). Test:
`tensor_checks` (W1 equals the nanmedian of R_W0 over lines for every column, no count cut).

#### CORE-69 — FIX — package `core`
`row_<x>` is NaN when the well has no slot or no other non-vehicle well of its plate row with a value; `n_row_peers`
written; means over wells use finite values only (B4 lesson). Test: `test_core_rules::row_no_peers`.

#### CORE-70 — LABEL-FREE — package `core`
Group choice ties are broken by the vp index (vp key order) and marked `group_choice_tied` in `vps.parquet` (3.5).
Test: `test_core_rules::group_choice_tie` (planted equal-size plate-doses; invariance N and R unchanged).

#### CORE-71 — KEEP — package `core`
Same/different drug, dose, plate and slot are design identities (0.3); no change. Test: invariance R, N, K, P, D.

#### CORE-72 — TWIN — package `core`
`DD_lfc_W0 = nanmean(W1[used])` (role twin of DD_lfc); the z twin without position correction is not computed
(z is defined on W2's centre and scale), stated in the FileSpec definition. Test: `old_method_equivalence`.

#### CORE-73 — TWIN — package `core`
`Z_unscaled`, `DD_z_unscaled`, `DD_log10_p*_unscaled`, `DD_log10_q*_unscaled`, `DD_q*_unscaled`, `DD_call_unscaled`,
`n_*_unscaled`, `DDL_z_unscaled`; the factor before the floor at 1 (`factor_raw`, `factor_raw_pass1`); docstrings
state `fac = max(1, raw)` and `FG = max(fac, ratio / 1.3)` only. Test: `test_core_rules::unscaled_twins`
(Z_unscaled * FG == Z within 1e-6 relative).

#### CORE-74 — FIX — package `core`
One rule `tlib.robust_center_scale` (MAD -> SD -> NaN) for effects and tensor; `gene_scale_source`,
`line_scale_source` and `info.json["scale_source_counts"]`. Values differ from e1e107c only for columns with zero
MAD and zero SD (e1e107c effects used 1.0): such columns have NaN z, listed by source 2. Test:
`test_core_rules::scale_source` (planted constant column: source 2, z NaN).

#### CORE-75 — NUMBERS-ONLY — package `core`
Column `position_n_donors_used_median` (median over columns of the pass-2 donors with a value and |pass-1 z| < 3);
log lines and docstrings say "pass 2: donors with |pass-1 z| < 3". The legacy wells.csv column is
`position_donors_used_median`. Test: `test_contract.numeric_clean`.

#### CORE-76 — TWIN — package `core`
`A` (before the position correction of abundance) and `DD_A_uncorrected = nanmean(A[used])` saved (role twin). Test:
`old_method_equivalence`.

#### CORE-77 — LABEL-FREE — package `core`
dd rows in `keys.dd_keys` order (`drugdoses.parquet` `dd`), every dd x gene and dd x line array and the legacy
drugdose.csv follow it; ties marked by keys. Test: invariance R and D.

#### CORE-78 — LABEL-FREE — package `core`
Line axis in `keys.line_keys` order. Test: invariance R.

#### CORE-79 — LABEL-FREE — package `core`
Plates in `keys.plate_ranks` order, wells in `keys.well_keys` order (plate index, slot, digest). Test: invariance N, S.

#### CORE-80 — LABEL-FREE — package `core`
Gene columns in `keys.gene_keys` order (reads_total desc, data_digest; tie groups). Test: invariance P (token order
permuted) and K.

#### CORE-81 — SCHEMA — package `core`
The vehicle wells form the vehicle's dd rows (`is_vehicle = True`) with every dd value of 3.7-3.8 and the DDL rows;
they are members of the BH families. The legacy `drugdose.csv` includes them; `wells.csv` `drugdose_row` stays -1 for
vehicle wells for its legacy readers. Test: `vehicle_dd_row` (D = 283 at seed 0 including the vehicle row; finite
DD_lfc).

#### CORE-82 — UNCAP — package `core`
`drugdoses.parquet` `used_w` lists every used well index (key_ref, multiset); `n_plates`; legacy `wells` and `plates`
strings stay as label views. Test: `test_contract.schema_files` (key_ref mapping); invariance N.

#### CORE-83 — TWIN — package `core`
`DD_log10_pup`, `DD_log10_pdn` (and `_unscaled`) and `DD_log10_qup`, `DD_log10_qdn` via `common.log10_p_from_z` /
`bh_log10` in float64, stored float32; `DD_qup`/`DD_qdn` from the log form. Calls use the log form. Test:
`test_core_rules::q_underflow` (planted dd with z = 40: `DD_qup == 0` in float32 is not used; log10 q finite and
equal to the float64 computation).

#### CORE-84 — KEEP — package `core`
`DD_call` rule unchanged (Q_CUT 0.10, LFC_MIN log2 1.2, Params), role statistic with its definition; unscaled twin.
Test: `old_method_equivalence` (n_sig_genes equal for the kept columns).

#### CORE-85 — FIX — package `core`
`replicate_r` uses `keys.top_k(|DD_z|, 500, key=col)` (stable, ties counted `replicate_n_tied_beyond`) and writes
`replicate_n_genes`, `replicate_n_pairs`, `replicate_n_pairs_total`. Test: `test_core_rules::replicate_top_ties`
(invariance P unchanged; a planted tie at rank 500 counted).

#### CORE-86 — FLAG — package `core`
`flags_for` is deleted; each label is a registry flag (section 6): "toxic" / "low cells (technical?)" ->
`dd_cells_lt_row_well_dose_rules` / `dd_cells_lt_other`; "plate-row cell shift" -> `dd_plate_row_shift`;
"transcription drop" -> `dd_umi_or_genes_per_cell_lt`; "composition shift" -> `dd_composition_shift_abs_ge`;
"noisy plate (z scaled)" -> `dd_plate_factor_gt`; "unreliable plate only" -> `dd_all_wells_on_excluded_plates`;
"position not correctable" -> `dd_well_position_donors_lt_min`; "wells disagree" -> `dd_replicate_r_lt`. Literal
thresholds live only in `data/flags/core.json`. "cell-cycle shift" is computed by the xref module-score part (it reads
published lists). Tests: `test_contract.flags_registry`, `ft_scan`; `dd_cell_flags`.

#### CORE-87 — DELETE — package `core`
`atlas_core.ARTIFACT_FLAGS` and `has_artifact` are deleted with `tests/test_port.py` (contract TESTS-25). Test:
`test_contract.imports_resolve`.

#### CORE-88 — FLAG — package `core`
Pass 3 runs for every used well of a dd with >= 1 called gene; `dd_called_genes_lt_min` (`min_called_genes` 20) is the
flag; `MIN_SIG_BETA` stays only as a deprecated name. Test: `test_core_rules::beta_small_n`.

#### CORE-89 — FLAG — package `core`
Slope with `n >= 1` and `sum(y^2) > 0`, correlation with `n >= 3` and both variances > 0; `beta_n` written;
`well_line_fit_n_lt_min` (`n_min` 10) the flag. Test: `beta_small_n` (planted dd with 5 called genes: finite beta,
flag set).

#### CORE-90 — TWIN — package `core`
`beta_uncorrected`, `rcor_uncorrected` (x = r1 without shift and position, y = DD_lfc_raw) and their dd means. Test:
`old_method_equivalence` (beta for kept columns equals e1e107c within 1e-5).

#### CORE-93 — NUMBERS-ONLY — package `core`
`EFFECTS_README` is deleted; `atlas/effects/README.md` and `tensor/README.md` are `schema.readme(stage)` from the
FileSpec definitions (formulas, constants, flags). Test: `test_contract.numeric_clean`, `schema_files`.

#### CORE-94 — NUMBERS-ONLY — package `core`
Run-log texts state numbers and rules ("plates excluded by --exclude-plates: <list>", "plate factors: max(1, median
ratio)", "relative abundance A", "dd flags: <id> <n>", "pass 3: per-line slope on DD_lfc over called tokens"). Test:
`test_contract.numeric_clean` (docstrings and string constants of core modules).

#### CORE-95 — NUMBERS-ONLY — package `core`
Columns `cells_log2_vs_plate_max_used_well`, `cells_log2_minus_row_max_used_well`, `cells_log2_max_higher_dose`; legacy
views keep `cells_log2_best_higher_dose` (= the max column) for their readers; docstrings state formulas. Test:
`numeric_clean`.

#### CORE-98 — DELETE — package `core`
`position_flag` deleted (no caller).

#### CORE-99 — DELETE — package `core`
`drug_best_dose` deleted (no caller).

#### CORE-100 — DELETE — package `core`
Class `FX`, `gene_flag_col`, `signif` deleted (no stage uses them). Test: `imports_resolve` (no importer).

#### CORE-101 — DELETE — package `core`
`N_PCS`, `TOP` deleted.

#### CORE-103 — FIX — package `core`
`atlas_core.save_npy` deleted; arrays through `common.write_array` / the block writer (1.2), which retry and raise
`FileInUse`. Test: `atomic_writes`.

#### CORE-104 — FIX — package `core`
Every table and JSON of effects through `common.write_table` / `write_json`; `complete.json` written last. Test:
`atomic_writes`; `test_core_rules::complete_version` (complete.json absent when the stage stops in the flag step:
simulated by a planted stop).

#### CORE-105 — FIX — package `core`
Effects is chunked by gene-column blocks (1.1) from `common.chunk_size(memory_gb)`; Y uses float64 arithmetic for one
(plate, line, block) only (at most 96 x 128 x 8 bytes); BH per column over D rows inside the block; `need` from the
holds of 3.14. Test: scale check (peak RSS <= `mem_gb` at real G with `TAHOEMAP_TEST_CHUNKS=min`); invariance
`chunks:min`, `chunks:7`.

#### CORE-106 — SCHEMA — package `core`
`gene_center`, `gene_scale`, `gene_scale_source` (genes.parquet), `position_effect`, `position_n_donors_used`,
`plate_scale_gene`, `plate_ratio_gene(_pass1)`, `slot_median` saved, so `Z = (W1 - position_effect - gene_center) /
gene_scale / FG` is recomputable from files. Test: `test_core_rules::z_from_parts`.

#### CORE-108 — SCHEMA — package `core`
One definition per name: `cells_log2_vs_plate` = log2(cells of the well over every line / median over non-vehicle
wells of the plate); the legacy failed_wells.csv carries the same column from wells.parquet (no second definition).
Test: `schema_files` (one definition per column name within the stage).

#### CORE-109 — FLAG — package `core`
`measured_mask` decides nothing in tensor: R, R_W0, DDL_* for every (gene, well/dd, line) with a profile; flags
`line_cpm_lt_frac_median_line` and `line_cpm_lt_frac_pooled_cpm` (`frac` 0.25); `tensor/line_measured.npy` is the
legacy flag-role unit (not set in either). `AMB_FRAC` and `measured_mask` stay deprecated (7.2). Test:
`line_measured_flag`, `tensor_values_and_flags`.

#### CORE-110 — FLAG — package `core`
`r2[low] = nan` is deleted; `well_line_umi` saved so the expected count `line_cpm * umi / 1e6` is derivable;
`profile_expected_count_lt_expected_min` (`expected_min` 2.0) records per profile the number of tokens below and the
CPM cut. Test: `tensor_values_and_flags`.

#### CORE-111 — TWIN — package `core`
`R_W0` stored beside `R` (both unless `--no-well-tensor`); `R_raw` derivable (4.2) and tested. Disk in `tensor.need`
(4.4). Test: `r_raw_derivation`, `tensor_checks`.

#### CORE-112 — TWIN — package `core`
`DDL_lfc_W0`, `DDL_lfc_raw`, `DDL_z_unscaled` stored. Test: `tensor_values_and_flags` (DDL_lfc_W0 equals the mean of
R_W0 over used wells for sampled cells).

#### CORE-113 — SCHEMA — package `core`
DDL_* and R, R_W0 use `--tensor-dtype` (default float32, brief); float16 clipping recorded in `info.json["n_clipped"]`
and the two clipping flags. Test: `test_core_rules::float16_clipping` (`--tensor-dtype float16` with a planted value
> 65504: counted and flagged).

#### CORE-114 — SCHEMA — package `core`
Tensor pools the used wells of `wells.parquet` (default: every well) and the vehicle dd rows. Test: `vehicle_dd_row`
(DDL has D rows; the vehicle row finite).

#### CORE-115 — UNCAP — package `core`
`tensor/well_counts.npy` int64, N x G, over every cell of the well (all lines, no-line-id included); `well_umi`
float64. Test: `test_core_rules::well_counts_recount` (equals a recount from the expression files).

#### CORE-116 — FIX — package `core`
Chunk from `common.chunk_size(memory_gb, bytes_per_block, n_blocks)` (4.4). Test: invariance `chunks:min`, `chunks:7`;
scale check.

#### CORE-117 — FIX — package `core`
Tensor reads `plate_base`, the shift and `position_effect` from effects and computes Y per (plate, block); no whole-K
plate residual; `need` checked in preflight. Test: scale check; `tensor_checks`.

#### CORE-118 — FIX — package `core`
No temporary R (R is written per block); `--no-well-tensor` writes no R or R_W0; deletions through
`common.remove_file`. `tensor.need` `tmp_bytes = {}`. Test: `test_core_rules::need_real_dims`; `atomic_writes`.

#### CORE-119 — FIX — package `core`
Tensor sets no global of atlas_core; min_cells is not read by tensor (it changes no value). Test: static check in
`no_global_warnings` (no assignment `A.<NAME> =` in tensor); inert `min_cells`.

#### CORE-120 — FIX — package `core`
`tensor/info.json` through `common.write_json`; removals through `common.remove_file`. Test: `atomic_writes`.

#### CORE-121 — KEEP + TEST — package `core`
The W1, W1_raw and W2 re-derivation checks stay on (CHECK_TOL 1e-4) and now cover zero-read tokens, flagged wells,
small lines and the no-line-id group. Test: `tensor_checks` (the run on seed 0 with plants passes; a planted
corruption of one W1 value stops the stage naming array and column).

#### CORE-122 — NUMBERS-ONLY — package `core`
Tensor docstrings, comments and logs state formulas and thresholds only. Test: `numeric_clean`.

#### CORE-132 — KEEP — package `core`
`--tensor-dtype` stays a RESULT option of tensor; the dtype is in `tensor/info.json["dtype"]` and the FileSpecs
(contract change 11.3). Test: `schema_files` with float16 run.

#### TABLES-60 — FLAG — package `core`
Core writes the per-line values without masking (CORE-109); the old mask is the flag pair of CORE-109 and the legacy
`line_measured.npy`. Tables stops re-masking in its own package (tables spec). Test: `tensor_values_and_flags`.

#### TABLES-87 — XREF — package `core`
Core writes no module columns (S_PHASE, G2M_PHASE, PROTEASOME) in any effects file; it provides
`atlas_core.token_set_effects` (3.12) for the xref module-score part. Test: `token_set_one_token`;
`test_contract.check_numeric_tree` (no module literal in core).

#### TABLES-89 — FLAG — package `core`
No default plate list; `plate_excluded_by_option` (source option) marks user-named plates; the legacy
`info.json["unreliable_plates"]` lists exactly those (empty by default). Test: `exclude_plates_view`.

#### TABLES-90 — UNCAP — package `core`
`wells.parquet` and the legacy wells.csv have every well of every plate; the e1e107c failed wells carry
`well_cells_lt_low_same_drug_gt_high`. Test: `every_well_flagged`.

#### LOOKUPS-EXPLORER-16 — FLAG — package `core`
Core writes the per-line values and the flags `line_cpm_lt_frac_median_line`, `line_cpm_lt_frac_pooled_cpm` whose
templates state the rule in numbers; query prints them (lookups package). Test: `tensor_values_and_flags`.

#### LOOKUPS-EXPLORER-89 — FLAG — package `core`
Every token is a column (CORE-58); `gene_pooled_cpm_lt_min` and `no_reads_in_source` are the gene flags the
explorer shows in place of `d/below.js` (explorer-export). Test: `every_token_column`.

#### LOOKUPS-EXPLORER-90 — OPTION-OFF — package `core`
Core builds no module columns; the module list comes from the xref part's meta (PROTEASOME only with
`--with-suite-lists`). Test: `check_numeric_tree`.

#### LOOKUPS-EXPLORER-96 — KEEP — package `core`
`plate_offset` (vehicle offset) is kept with definition "base - vehicle log CPM"; the vehicle is the `--vehicle` rule
(1.4); the explorer's column name follows in explorer-export. Test: `test_core_rules::plate_offset_vehicle`
(invariance D: the vehicle renamed with `--vehicle`: identical values).

#### LOOKUPS-EXPLORER-115 — TWIN — package `core`
Core saves `W1_raw`, `DD_lfc_raw`, `DD_lfc_W0`, `W1` and the shift (CORE-66, CORE-72), which the pages show beside the
corrected values (explorer-export). Test: `unscaled_twins`, `old_method_equivalence`.

#### LOOKUPS-EXPLORER-119 — TWIN — package `core`
`factor_raw`, `factor_raw_pass1` (vps.parquet, plate_scale.csv) and the unshifted twins are saved. Test:
`unscaled_twins`.

#### LOOKUPS-EXPLORER-145 — FLAG — package `core`
No token is removed (CORE-58): tokens under 2 CPM pooled are columns with values and the flag
`gene_pooled_cpm_lt_min` (template "pooled CPM x; flag rule pooled_cpm < 2"); zero-read tokens carry
`no_reads_in_source`. The search and home-page texts change in explorer-export (they show the flags). Test:
`every_token_column`.

#### LOOKUPS-EXPLORER-164 — TWIN — package `core`
Per dd: `composition_shift_log2` (mean over used wells), `DD_lfc_raw` and `DD_poseff`. Test: `schema_files`.

#### LOOKUPS-EXPLORER-167 — FLAG — package `core`
Values kept; flags `line_cpm_lt_frac_median_line`, `line_cpm_lt_frac_pooled_cpm`, `profile_cells_lt_min_cells`,
`profile_expected_count_lt_expected_min` carry the numbers. Test: `tensor_values_and_flags`.

#### LOOKUPS-EXPLORER-178 — FLAG — package `core`
W1 and the pooled values exist wherever one line has a value; `well_gene_lines_lt_n_lines_min` is the flag. Test:
`tensor_checks`.

#### LOOKUPS-EXPLORER-193 — FLAG — package `core`
The e1e107c failed wells are rows of the wells table with `well_cells_lt_low_same_drug_gt_high`. Test:
`every_well_flagged`.

#### LOOKUPS-EXPLORER-194 — FLAG — package `core`
A, A2, zA, DD_A for every well x line; `line_cells_lt_frac_median_line` is the flag. Test: `every_line_written`.

#### REVIEW-DATA-DOCS-105 — OPTION-OFF — package `core`
No PROTEASOME column in core outputs; the xref part builds it only with `--with-suite-lists`. Test:
`check_numeric_tree` (no PSM regex or list in core).

#### REVIEW-DATA-DOCS-184 — LABEL-FREE — package `core`
Core writes no `noise_rna` column; `NOISE_RNA_RE` stays a deprecated name for tables, embed, query until they land
(reference-xref recreates it as a suite name rule). Test: `check_numeric_tree` (core modules use no name pattern).

#### REVIEW-DATA-DOCS-274 — FIX — package `core`
Section 9 describes the baseline as "median over the non-vehicle wells of the plate of the line's log CPM"; the docs
package replaces the method.md sentence with it. Test: `test_docs` (docs package).

#### REVIEW-DATA-DOCS-275 — LABEL-FREE — package `core`
No plate is named in any default; section 9 states the exclusion option. Docs package removes the sentence. Test:
`check_numeric_tree` (no plate label literal in core).

#### REVIEW-DATA-DOCS-277 — FLAG — package `core`
No estimator of core leaves out a flagged unit; section 9 says so and lists the only option that changes pooled sets
(`--exclude-plates`, written as an additional view). Test: inert modes `extreme`, `min_cells`.

#### REVIEW-DATA-DOCS-278 — FIX — package `core`
The flag table of method.md is replaced by `docs/flags/core.md` (`flags.doc_markdown("core")`), registry texts only.
Test: `test_contract.flags_registry` (A5 on registry texts).

#### REVIEW-DATA-DOCS-280 — TWIN — package `core`
No per-line value is blanked (CORE-109/110); twins as CORE-111/112. Section 9 states it. Test:
`tensor_values_and_flags`.

#### REVIEW-DATA-DOCS-281 — FIX — package `core`
Section 9 has no genotype example. Docs package removes the sentence. Test: `test_docs`.

#### REVIEW-DATA-DOCS-311 — LABEL-FREE — package `core`
The option is `--exclude-plates LIST` (default none); quick-start text from the contract's option help. Test:
`test_docs`.

#### TESTS-24 — TEST — package `core`
`tests/test_port.py` is deleted. Its replacement `test_core_rules::old_method_equivalence` (10.2) runs the e1e107c
`tahoemap` package (extracted with `git archive e1e107c tahoemap` into the test's scratch folder) and the new code on
the same synthetic input with the old rules neutralised, and requires the twins and the unchanged quantities to match
the old outputs on the comparable rows and columns within 1e-5 (absolute and relative). SKIP (with the reason) when
the commit is not in the clone's history.

#### TESTS-27 — TEST — package `core`
`tahoemap/PORT_MANIFEST.tsv` and `tools/port_from_old.py` are deleted with test_port.py; the label rules they listed
are accounted for in `plan/deliveries/core.md`: DMSO_PREFIX -> `common.vehicle_rule` (contract), UNRELIABLE_PLATES ->
deleted (option), PROTEASOME_RE / NOISE_RNA_RE / S_GENES / G2M_GENES / salt_base -> xref (reference-xref), BAD_IDS ->
LabelRule `line_id_missing_text`, is_toxic / mark_unreliable -> flags. Test: `test_contract.imports_resolve`.

#### TESTS-30 — FIX — package `core`
The `checks.py` check "plate13 unreliable, failed well removed" is retired (12.1) and replaced by
`every_well_flagged` (the e1e107c failed well is present in every layer with `well_cells_lt_low_same_drug_gt_high`;
its twins exist) and `exclude_plates_view` (plate13 named with `--exclude-plates` in the unit run: flag and view).
Test: those checks.

#### TESTS-31 — FLAG — package `core`
The `checks.py` check "ambient-only lines and low-count profiles are NaN" (`masks_applied`) is retired (12.1) and
replaced by `tensor_values_and_flags`: values at every (gene, dd, line) with a profile; the flags equal the e1e107c
masks recomputed from `line_cpm`, `pooled_cpm`, `well_line_umi`; the legacy `line_measured.npy` equals the rule.
"per-line fold changes collapse to the atlas's" (`median_matches`) keeps running on the legacy `min_cells`, `e_min`,
`expr_mask`, `line_measured` units. Test: those checks; inert `min_cells`.

#### TESTS-84 — KEEP — package `core`
`--redo` removes the group files of the rebuilt plates (2.1); the check stays (harness file). Test: the existing block.

#### TESTS-194 — FLAG — package `core`
Values from every well and profile; min-cells is the profile flag; the browser text change is explorer-export's.
Test: inert `min_cells`.

#### TESTS-211 — FIX — package `core`
No core code: `common.in_use_text` names no review run (contract, CORE-11); the `tests/test_windows.py::files` check
must assert `dst` and "Excel" without "review run" (harness file; request to harness in 11.9). Test: `test_windows`
passes after round 2.

### 8.1 New items found while writing this spec

#### CORE-N01 — FIX — package `core`
Large arrays written through a block writer that maps the temporary file per assignment (1.2): bounded resident memory
for every N x G, D x G and tensor array: `common.open_array(..., blocks=True)` (C3.1.6).
Test: scale check (peak RSS of effects and tensor <= `mem_gb`).

#### CORE-N02 — FIX — package `core`
Tensor re-implemented effects' residuals (`plate_residuals`, `_position_effect`); now effects saves `plate_base`,
the shift and `position_effect`, and tensor reads them (one implementation; the checks of CORE-121 compare against
the saved W1/W1_raw/W2). Test: `tensor_checks`.

#### CORE-N03 — FIX — package `core`
The composition gene set of e1e107c was a subset of the 2-CPM-filtered, symbol-filtered columns; it is now the
method parameter `COMP_POOLED_MIN_CPM = 2.0` (no symbol rule), so deleting the column filter (CORE-58) does not move
the shift except through the symbol rule (CORE-59). Test: `old_method_equivalence` (shift equal where no token
without symbol passes the composition rule; seed 0 has none).

#### CORE-N04 — OPTION-OFF — package `core`
The plate-factor median ratio used the kept columns (pooled >= 2 CPM). Brief default: median over every token. Option
`--plate-factor-min-cpm X` (default 0.0; X = 2 reproduces e1e107c), RESULT for effects. Test:
`old_method_equivalence` runs with `--plate-factor-min-cpm 2`; `test_core_rules::plate_factor_option`.

#### CORE-N05 — TWIN — package `core`
R_raw is derivable (R_W0 + shift, float32) instead of stored (34 GB saved); its pooled form `DDL_lfc_raw` is stored.
Test: `r_raw_derivation`.

#### CORE-N06 — SCHEMA — package `core`
Slots are 0-based in new outputs (keys, wells.parquet, sample_map.csv), 1-based only in the legacy wells.csv; a
1-based `--layout` CSV is detected (min 1, max 96) and shifted. Test: `test_core_rules::layout_csv` (0- and 1-based
layouts give identical outputs).

#### CORE-N07 — FIX — package `core`
Each core stage's previous outputs (files matched by its FileSpecs) are removed by cli after the preflight and before
`run_stage` (C2.8; core 11.8 is applied in the contract, so core does not do it itself; build is `RESUMABLE`); `tmp_bytes` lists only temporaries that are not outputs (`W2_pass1`, streamed
`in_flight`). Test: `need_real_dims`; `test_contract.preflight` numbers.

#### CORE-N08 — FIX — package `core`
Profile integrity checks: summed counts equal `total_counts` (`TotalMismatch`); float32 accumulation exact
(`CountOverflow` at 2^24). Test: `test_core_rules::profile_integrity` (planted mismatch stops effects).

#### CORE-N09 — SCHEMA — package `core`
`atlas_core.token_set_effects` (3.12): the only way the xref module-score part computes summed-token columns, so
module columns use exactly the gene-column pipeline. Test: `token_set_one_token`.

#### CORE-N10 — SCHEMA — package `core`
One log-CPM function `atlas_core.log_cpm_block(counts, tot) -> float32` (float64 arithmetic, then cast) used by
effects pass 2a/2b/3, tensor and `token_set_effects`: identical bits across stages, so the CHECK_TOL checks test the
pipeline and not rounding. Test: `tensor_checks` (max diff 0 on seed 0).

#### CORE-N11 — SCHEMA — package `core`
Legacy units (3.11) and deprecated names (7.2) declared with their readers; listed in `plan/requests/core--final.md`
for removal when the readers land. Test: `test_contract.imports_resolve`, `schema_files` (legacy definitions).

#### CORE-N12 — FIX — package `core`
`workers == 1` runs group jobs in the main process (no pool), so test memory is measured on one process; worker
count from memory (2.2 step 5). Test: scale check at `--stages build`.

#### CORE-N13 — TEST — package `core`
Synthetic plants (`tests/synth_plants/core.py`, section 12) for every rule above that the seed-0 data does not
exercise. Test: `test_core_rules` runs on `make_synthetic_tahoe.py --seed 0 --plants core`.

---------------------------------------------------------------------------------------------------------------------

## 9. Analysis description for the docs (text the docs package uses in `docs/method.md`; numbers only)

The text below is the core part of the method description. It replaces the e1e107c sentences of method.md named in
REVIEW-DATA-DOCS-274, 275, 277, 278, 280, 281 and the `--unreliable-plates plate13|none` line of quick-start.md
(REVIEW-DATA-DOCS-311). Constants are written with their Param or registry names so the docs test can check them
against `info.json["parameters"]` and `docs/flags/core.md`.

> **Build.** For each sample (well) and each `cell_line_id` (a profile), the counts of every gene token are summed
> over the cells (list entries 1..end of each cell; entry 0 is the source's marker token, recorded in
> `build_info.json`). Cells whose `cell_line_id` is missing form one more line, `cell_line_id = ""`. Nothing is left
> out: every token id `0..G-1` and every cell is counted; ids outside `[0, G)` stop the build unless
> `--allow-token-overflow`. The well position of a sample is the barcode field value shared by most of its cells
> (ties: the smaller value, flagged), or the `--layout` table.
>
> **Log CPM and plate baseline.** For a profile with counts `c` and library size `tot`:
> `Y = log2((c + 0.5) / (tot + 1) x 1e6)` (PSEUDO_COUNT 0.5, LIB_PSEUDO 1.0), for every profile with at least one
> cell. The plate baseline of line l is the median of Y over the non-vehicle wells of the plate (`plate_base`). The
> vehicle is chosen by `--vehicle` (default: drug labels starting with "DMSO"). `plate_offset` = median over lines of
> (baseline - vehicle log CPM of the plate).
>
> **Composition shift.** Per line, the composition tokens are those with pooled CPM >= 2.0, line CPM >= 10.0 and line
> CPM >= 0.25 x the median line CPM (COMP_POOLED_MIN_CPM, COMP_MIN_CPM, COMP_LINE_FRAC). With at least 200 of them
> (COMP_MIN_GENES), a profile's shift is the median over them of `Y - baseline`; else 0 (flagged). Every corrected
> value has a twin without the shift (`W1_raw`, `DD_lfc_raw`, `DDL_lfc_raw`, `beta_uncorrected`).
>
> **Well effect.** `W1` = median over lines of `Y - baseline - shift`, over every line with a value (the number of
> lines is written; fewer than 5 is a flag).
>
> **Position correction.** For each well and token, the position effect is the median of W1 over the non-vehicle wells
> of other drugs at the same slot on every plate (at least 3 such wells, MIN_SLOT_WELLS; else 0, flagged). A second
> pass uses only donor values with |pass-1 z| < 3 (POS_CLEAN_Z). `W2 = W1 - position_effect`; `W1` is its twin.
>
> **z and plate factors.** Per token, the centre and scale of W2 over the non-vehicle wells: median and 1.4826 x MAD
> (SD when MAD is 0; no z when both are 0; the source is written). A plate-dose group (>= 20 non-vehicle wells,
> PLATE_SCALE_MIN_WELLS; smaller ones join their plate's largest group) has the spread ratio
> `MAD(group) / median MAD(same dose on other plates)` per token; its factor is `max(1, median over tokens of the
> ratio)` (tokens with pooled CPM >= `--plate-factor-min-cpm`, default 0: every token); a token's divisor is
> `max(factor, ratio / 1.3)` (PLATE_SCALE_BAND). `Z = (W2 - centre) / scale / divisor`; `Z_unscaled` without the
> divisor; the raw factor (before `max(1, .)`) is written.
>
> **Drug-dose values.** A drug-dose is (drug, conc) (conc NaN: (drug, plate)); the vehicle wells form the vehicle's
> drug-dose. Over its wells: `DD_lfc` = mean W2, `DD_lfc_W0` = mean W1, `DD_z = sum Z / sqrt(k)`, one-sided p from
> DD_z (log10 form), BH q per token over all drug-doses (log10 form beside q), calls at q < 0.10 and |DD_lfc| >=
> log2(1.2) (Q_CUT, LFC_MIN); the same from the unscaled z. Every well is used; flags never remove a well, line, token
> or drug-dose from any estimate. The only option that changes the pooled sets is `--exclude-plates LIST` (default
> none), whose values are written as an additional view under `atlas/effects/exclude_plates/` beside the default
> values.
>
> **Relative abundance.** `A = log2((frac + eps) / (ref + eps))` with `frac` the line's share of the well's cells,
> `ref` its median share over the non-vehicle wells of the plate and `eps = 0.5 / median cells per well`; the same
> position correction gives `A2`; `zA = (A2 - centre) / sqrt(max(scale^2 - count variance, (0.25 x scale)^2) +
> count variance)`; `DD_A` = mean A2 over used wells, `DD_A_uncorrected` = mean A.
>
> **Per-line slope.** For each well of a drug-dose with at least one called token and each line: over the called
> tokens, `beta = sum(x y) / sum(y y)` with `x` the line's residual and `y` = DD_lfc, and the Pearson r (n >= 3); n is
> written; fewer than 10 tokens and fewer than 20 called tokens are flags.
>
> **Tensor.** Per (token, well, line): `R_W0 = Y - baseline - shift` and `R = R_W0 - position_effect` (both stored,
> float32; `--no-well-tensor` stores neither); `R_raw = R_W0 + shift`. Per (token, drug-dose, line): means of R, R_W0
> and `Y - baseline` over the used wells, and z with the line's own centre and scale (and the plate divisor; an
> unscaled twin). Values are written for every line with a profile; a line CPM below 0.25 x the median line or below
> 0.25 x the pooled CPM, and an expected count below 2 (line CPM x profile UMI / 1e6), are flags, not blanks.
>
> **Uncorrected abundance z.** `zA_uncorrected` is the same z from A (no position correction), with A's own centre
> and scale; `DD_Az_uncorrected` = sum of it over the used wells / sqrt(k).
>
> **Replicate agreement.** For a drug-dose with at least 2 used wells: the REPLICATE_TOP (500) tokens with the largest
> |DD_z| (ties at the cut by token key, counted); for each pair of used wells the Pearson r of their Z over these
> tokens when at least REPLICATE_MIN_N (10) values are finite in both and both standard deviations are > 0;
> `replicate_r` = mean of the pair r's; `replicate_n_genes`, `replicate_n_pairs` written.
>
> **Well context.** Per well: cells, UMI per cell and genes per cell, each as log2 of the value over the median of the
> plate's non-vehicle wells (`cells_log2_vs_plate`, `umi_per_cell_log2_vs_plate`, `genes_per_cell_log2_vs_plate`); the
> median of that value over the other non-vehicle wells of the same plate row with a value (`row_*_log2`, NaN without
> one, `n_row_peers` written); `cells_log2_minus_row`. Per drug-dose: their means over the used wells, the maxima over
> used wells (`cells_log2_vs_plate_max_used_well`, `cells_log2_minus_row_max_used_well`), and the maximum over the
> drug's higher concentrations (`cells_log2_max_higher_dose`). `DD_poseff` = mean position effect over the used wells.
>
> **Position check.** The well position of a sample is the barcode field value shared by most cells; `slot_purity` =
> top / sample cells, ties written (`slot_top_tied`); `well_position_check.csv` gives per field the median and minimum
> purity and duplicate positions.
>
> **Keys.** Every entity gets a label-free index (contract 3.3): tokens by reads_total descending then a 128-bit data
> digest; identical data form a tie group; lines, plates, wells, drugs and drug-doses the same way from their data.
>
> **Flags.** Each flag is a registry entry with its rule and thresholds (`docs/flags/core.md`). Changing a flag
> threshold (`--min-cells`, registry values) changes flags only.

---------------------------------------------------------------------------------------------------------------------

## 10. Acceptance checks

### 10.1 Commands (order of the build step)
1. `python3 tests/test_contract.py --static`
2. `python3 tests/run_tests.py --seed 0` (with `tests/synth_plants/core.py` active; includes `test_contract` output
   checks, `tests/test_core_rules.py`, and the legacy blocks not retired)
3. `python3 tests/test_core_rules.py --seed 0` (also run standalone; prints counts by status)
4. `python3 tests/test_invariance.py --to tensor` (variants R, N, K, P, D, S, X, chunks:min, chunks:7)
5. `python3 tests/test_inert.py --to tensor` (modes blank, random:1, extreme, min_cells)
6. `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages build,effects,tensor --genes 62713
   --zero-read-tokens 200 --low-read-tokens 200`
7. `python3 -c "from tahoemap import cli, common; a = cli.make_parser().parse_args(['run']);
   [print(common.mem_need(s, common.REAL_DIMS, a)) for s in ('build', 'effects', 'tensor')]"` (need() at REAL_DIMS
   with default options, copied into the delivery; expected numbers in 10.4).
8. `python3 tests/test_windows.py` (harness file; must pass: the core cases `stream_build`, `files`).

### 10.2 `tests/test_core_rules.py` (`TEST = {"package": "core", "kind": "pipeline", "required": "land"}`)
Runs on the fixture run of `run_tests.py` (seed 0 with core plants, 12) unless stated; unit checks build their own
inputs in the test's scratch folder. Seed-0 base numbers (before plants): G = 1205 (gene metadata 1,202 rows, max
token_id 1204; tokens 0, 1, 2 have no row), L = 18, P = 7, N = 672, NP = 12,083, DR = 95, D = 283 (282 non-vehicle
drug-doses of the e1e107c run + the vehicle row), zero-read tokens {0, 1, 2, 221}. With plants the test recomputes
the expected numbers from the input files (it never hard-codes a planted count without recounting).

| check | expectation |
|---|---|
| `complete_version` | `atlas/effects/complete.json` version 4; stamps build 4, effects 4, tensor 3, contract "2.0.0"; a planted stop in the flag step leaves no complete.json |
| `every_token_column` | genes.parquet has G rows; every gene axis of effects and tensor has size G; `no_reads_in_source` set exactly for the tokens with reads_total 0 (recount); those tokens share one `gene_key_tie_group`; their W1/Z/DD values are finite where the profile exists |
| `every_line_written` | lines.parquet rows = distinct cell_line_id values + 1 when a missing id exists (recount); the planted 150-cell line and the no-line-id group have finite `line_cpm`, `A`, `DD_A`, `R`; `line_cells_lt_min_line_cells` set for the 150-cell line only |
| `no_line_id_group` | one line with `no_line_id = True`, cells = planted null + "nan" + "" cells; `build_info.json["line_id_missing"]` counts by raw form |
| `every_well_flagged` | wells.parquet rows = samples of sample_map (672 + planted); the e1e107c failed well (sample of the e1e107c failed_wells.csv) is a row with finite W1, Z, A where it has counts and with `well_cells_lt_low_same_drug_gt_high` set; DD_lfc of its dd = mean over all its wells; composition_shift.parquet rows = NP |
| `vehicle_dd_row` | drugdoses.parquet has one row with is_vehicle per (vehicle drug, conc); D = 283 before plants; DD_lfc and DDL rows of the vehicle finite; `wells.csv` drugdose_row -1 for vehicle wells |
| `tensor_checks` | the stage's own checks passed (`check_W1_max_diff`, `check_W1_raw_max_diff`, `check_W2_max_diff` = 0.0 on seed 0, CORE-N10); a planted corruption of one W1 value (unit run on a copy) stops tensor naming `W1` and the column |
| `tensor_values_and_flags` | R, DDL_* finite at every (gene, well/dd, line) whose profile exists and whose baseline is finite, including where the e1e107c masks were false; `flags.read_mask("line_cpm_lt_frac_median_line")` equals the complement of the e1e107c `expr_mask` rule recomputed from line_cpm; DDL_lfc_W0 equals the mean of R_W0 over used wells for 1,000 sampled cells (1e-6) |
| `line_measured_flag` | legacy `tensor/line_measured.npy` = not (either line CPM flag) |
| `r_raw_derivation` | `R_W0 + shift` equals `Y - baseline` recomputed from the pseudobulk counts for every column of two plates (1e-5) |
| `token_set_one_token` | `token_set_effects(out, {"t": [k]})` for 5 tokens k equals their saved W1, W1_raw, Z, Z_unscaled, DD_lfc, DD_z columns within 1e-6 |
| `old_method_equivalence` | see below |
| `split_plate_sum` | the planted two-plate file: every profile's counts equal a recount from the expression files; group files of both plates hold rows of the split profiles |
| `marker_entry0`, `token_overflow`, `sample_conflict`, `unit_conflict`, `conc_pairs`, `unreadable_file_stops`, `profile_integrity` | unit runs on small inputs: each stop raises the named exception and the message names the sample / file / id; `conc_pairs` gives `n_conc_pairs` 2 and the ";" text for a planted two-pair value |
| `barcode_tie`, `group_choice_tie`, `replicate_top_ties` | the documented tie-break chosen and the tie mark set; result unchanged when the input rows are reversed |
| `well_position_record`, `build_record`, `source_tables_recorded`, `missing_columns_recorded` | the named build_info / info.json keys exist with the recounted values |
| `realpath_output`, `base_name_replace` | build and effects run; no output file indexed as source |
| `row_no_peers` | a well alone in its plate row has NaN row values and `n_row_peers` 0; drug-dose means use finite values only |
| `composition_branch`, `beta_small_n`, `dd_cell_flags`, `q_underflow`, `scale_source`, `unscaled_twins`, `z_from_parts`, `plate_offset_vehicle`, `plate_factor_option`, `float16_clipping`, `well_counts_recount`, `gene_metadata_conflict`, `layout_csv`, `exclude_plates_view` | as stated in the items of section 8 |
| `nonfinite_counts` | `info.json["nonfinite"]` equals a recount of each saved array |
| `atomic_writes`, `no_global_warnings` | static scans of `stream.py`, `atlas_core.py`, `tensor.py`, `tlib.py` (AST: calls named in CORE-40 and CORE-52; assignments to another module's attribute) |
| `need_real_dims` | `need(REAL_DIMS)` of build, effects, tensor equal the numbers of 2.4, 3.14, 4.4 within 1 % |

`old_method_equivalence` (TESTS-24): inputs = the seed-0 synthetic data without plants, copied with the cells of the
e1e107c failed well removed; old = the e1e107c package (git archive) run `build`, `effects` with `--unreliable-plates
none --min-cells 1`, which must report 0 failed wells (else FAIL: "input copy still has a well set by the old rule");
new = this code with `--plate-factor-min-cpm 2`. Comparable rows: every well, line and dd of the old outputs (mapped
by sample, cell_line_id, (drug, dose)). Comparable columns: the old gene columns (by token) whose old `expr_mask` is
true for every line (1,182 of 1,198 in the e1e107c fixture run; the test recounts). Equal within 1e-5 absolute or
relative: `plate_offset`, composition shift, `W1`, `W1 - W2` (position effect), `W2`, gene centre and scale of W2,
`Z_unscaled` vs old `Z x` old FG (`plate_scale_gene` row of the well's group), `DD_lfc`, `DD_poseff`, `DD_lfc_W0`
vs the mean of old W1 over used wells, `DD_z_unscaled` vs `sum(old Z x FG) / sqrt(k)`, `line_cpm`, `A2`, `zA`,
`DD_A`, `DD_Az`. Expected not equal (reported, not failed): `factor_raw` / `Z` / `DD_z` / q / calls / beta (the
plate-factor median and the called sets read the masked columns of the old run). FAIL when fewer than 90 % of the old
columns are comparable or any comparable value differs. SKIP with the reason when `git cat-file -e e1e107c` fails.

### 10.3 Invariance and inert
- `tests/test_invariance.py --to tensor`, variants R, N, K, P, D, S, X, `chunks:min`, `chunks:7`: `Report.ok()` for
  every FileSpec of build (layout files through `certified_by`, 11.1), effects and tensor; expected RULE units: none
  (core has no label rule that changes a value; `line_id_missing_text` reads only the missing-id encodings, which no
  variant renames). Variant D runs with `--vehicle <renamed label>`.
- `tests/test_inert.py --to tensor`, modes `blank`, `random:1`, `extreme`, `min_cells`: every unit with a role outside
  FLAG_ROLES identical; the flag layer changed in every mode (the harness checks that at least one flag unit
  differs); `min_cells` runs `--min-cells 1` and `--min-cells 1000`.

### 10.4 Scale
`TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages build,effects,tensor --genes 62713 --zero-read-tokens
200 --low-read-tokens 200`: per stage measured peak RSS <= 1.10 x mem_need + 0.10 GB and mem_need <= 3 x measured +
0.5 GB; output bytes within 10 % + 1 MB of `disk_bytes`; the largest temporary within 10 % + 1 MB of its `tmp_bytes`
entry (effects `W2_pass1`); `need()` at REAL_DIMS reported: build mem 1.67 GB, disk 16.9 GB (+ CSV), tmp 0 (local);
effects mem 0.49 GB, disk 8.31 GB, tmp 0.34 GB; tensor mem 0.60 GB, disk 105.6 GB (float32), tmp 0.

### 10.5 Lessons of brief section 4 designed in
| Lesson | Where | Test |
|---|---|---|
| close memory maps before replace/delete, also in flush loops | 1.2, 1.8 | `test_windows` (`files`, `stream_build`), `atomic_writes` |
| never a whole D x G float64 array; chunk by `chunk_size`; slice columns before rows | 1.1, 3.4-3.7, 4.2 | scale, invariance `chunks:*` |
| row-context means/maxima over wells with a value | 3.3 step 6, 3.7 | `row_no_peers` |
| tie-breaks by label-free keys | 2.2 step 8, 3.5, 3.7, keys | `barcode_tie`, `group_choice_tie`, `replicate_top_ties`, invariance N, R, P |
| mem_need from arrays held at once with the smallest chunks; tmp listed | 2.4, 3.14, 4.4 | scale, `need_real_dims` |
| readers of partitioned tables filter rows | core writes no partitioned table; reads keys with `keys.read` | `test_contract` |
| q underflow: log10 q beside q | 3.7 | `q_underflow` |
| no interpretation words in docstrings, READMEs, registry | 3.10 README, 6, 8 (CORE-93/94/95/122) | `numeric_clean`, `flags_registry` |
| flag thresholds only inside FLAG_FUNCTIONS | 3.9, 6 | `ft_scan`, inert `extreme` |
| identical-data tokens in one tie group | 3.2 step 3 | `every_token_column`, invariance P |
| test_scale compares outputs without temporaries | 2.4, 3.14, 4.4 (`tmp_bytes` only non-output temporaries) | scale |
| commit often, NOTES log | `plan/notes/core.md`, `plan/wip/core.bundle` (C8.1) | - |
| model-name check | core reads no 'gpt-notes-approval' (2.2, C2.3) | `test_contract.no_model_names` |

---------------------------------------------------------------------------------------------------------------------

## 11. Dependencies, requests and contract changes

### 11.0 Dependencies
- contract (round 1): `common` (REAL_DIMS, Dims, dims_of, chunk_size, Need, writers, read_json, remove_file,
  replace_file, printable, log10_p_from_z, bh_log10, q_from_log10, vehicle_rule / is_vehicle / vehicle_record),
  `keys` (DigestAccumulator, entity key builders, top_k, compound_halves, write/read), `flags` (threshold, write,
  ids_column, read_mask, doc_markdown), `schema` (load, readme, Param, Option, LabelRule), `xref_registry`
  (check_numeric_tree), `cli` (run_stage dispatch, stamps, `--vehicle`, `--exclude-plates`, `--min-cells`,
  `--memory-gb`, `--tensor-dtype`, `--no-well-tensor`).
- harness (round 1): `run_tests.py` (retire runner), `compare_outputs.py`, `test_invariance.py`, `test_inert.py`,
  `test_scale.py`, `make_synthetic_tahoe.py` with the plant plug-in API, `test_windows.py`.
- Readers of core outputs (later rounds): tables (legacy CSV views and arrays, then `keys/*.parquet`, `*.parquet` and
  flags), embed, relations, graph, comparisons/direction, reference, xref (`token_set_effects`), validate, vault,
  query, explorer-export. Name map for converting readers:

| e1e107c unit | new unit |
|---|---|
| wells.csv `is_dmso` | wells.parquet `is_vehicle` |
| wells.csv `slot` (1-based) | wells.parquet `slot` (0-based) |
| wells.csv `unreliable_plate`, drugdose.csv `unreliable_plate_only`, info `unreliable_plates` | flags `plate_excluded_by_option`, `dd_all_wells_on_excluded_plates`; info `exclude_plates` |
| failed_wells.csv | flag `well_cells_lt_low_same_drug_gt_high` |
| expr_mask.npy, genes.csv `n_lines_expressing` | flag `line_cpm_lt_frac_median_line` |
| tensor/line_measured.npy | flags `line_cpm_lt_frac_median_line`, `line_cpm_lt_frac_pooled_cpm` |
| lines.csv `in_growth_analysis` | flag `line_cells_lt_frac_median_line` |
| lines.csv `cell_name`, `Cell_ID_DepMap` | the reader's own read of the cell-line metadata (labels; tables, xref) |
| posunc.npy, DD_posunc.npy | flags `well_gene_position_donors_lt_min`, `dd_gene_position_donors_lt_min` |
| wells.csv `position_not_correctable` | flag `well_position_donors_lt_min` |
| drugdose.csv `flags` (text) | dd flags (section 6) through `flags.ids_column` |
| drugdose.csv `cells_log2_best_well` | `cells_log2_minus_row_max_used_well` (plain) and the flag rule |
| drugdose.csv `cells_log2_best_higher_dose` | `cells_log2_max_higher_dose` |
| wells.csv `position_clean_donors_median` | `position_n_donors_used_median` |
| plate_scale.csv | vps.parquet (`factor`, `factor_raw`, `group_vp`, ...) |
| module rows of genes.csv, r2_modules, DD_r2_modules, modules.json | xref module-score part |
| `atlas_core.MIN_LINES`, `MIN_SIG_BETA`, `PLATE_SCALE_FLAG`, `tensor.AMB_FRAC`, `E_MIN` | registry thresholds `n_lines_min`, `min_called_genes`, `factor_max`, `frac`, `expected_min` via `flags.threshold` |

### Contract changes (11.1 - 11.11): applied in `01-contract.md`
The changes core asked for are now contract text; core builds against them:
- 11.1 `FileSpec.certified_by` and status CERTIFIED: C5.1, C5.6.2 step 1 (used by the group files of 2.3).
- 11.2 `common.open_array(..., blocks=True)` and `BlockWriter`: C3.1.6 (request `core--1` folded in; core uses the
  contract writer from round 2, no `tlib._BlockArray`).
- 11.3 `Col.dtype = "option:<dest>"`: C5.1, C5.2 (tensor R, R_W0, DDL_*).
- 11.4 `Col.label_field = "*"` and status EXCLUDED_LABEL: C5.1, C5.6.2 step 3.
- 11.5 build record in `inputs.build` of every later stamp: C2.5, C3.1.7; `status` prints it (C2.6).
- 11.6 `Axis.size = ""`: C5.1 (axis `build_row`).
- 11.7 negated `FileSpec.when` (`"!no_well_tensor"`): C5.1.
- 11.8 cli removes previous outputs before `run_stage`; `tmp_bytes` without outputs: C2.8, C3.6, with the
  exceptions `SWAP_STAGES`, the reference cache, xref parts not run, and `RESUMABLE` stages (build); the peak formula
  of FEASIBILITY-5 and the removal of unmatched files of FEASIBILITY-7 (`info.removed_unmatched`).
- 11.9 harness items (test_windows FileInUse text, the core plant plug-in, build measured with one worker): C7.3
  harness spec input and 80-harness-docs 18.2.
- 11.10 `STAGE_READS["effects"]` cell-line label columns: C2.3.
- 11.11 no process-wide warnings filter in cli: C3.6.

### Requests filed by core
- `plan/requests/core--1.md` (contract): written with "STATUS: applied (spec input)" (C6.3): the block writer is
  contract text (C3.1.6).
- `plan/requests/core--final.md` (STATUS open until round 9): deprecated names of 7.2 and legacy units of 3.11 (and
  `tensor/plate_base.npy`, `tensor/line_measured.npy`), each with its reader packages;
  `stream` names kept for cli and test_windows; `complete.json` holds no `unreliable_plates` key (3.1).

---------------------------------------------------------------------------------------------------------------------

## 12. Retire entries and test plants

### 12.1 `tests/retire/core.txt` (format C8.6: block, replacement, until, reason)
The block ids are the harness's ids of the e1e107c checks named here by their file and check text (C8.6; the build
step writes the harness's id in the first field). Known breaks:
```
checks::<"method v3 complete">	test_core_rules::complete_version	-	CORE-107 (effects VERSION 4)
checks::<"plate13 unreliable, failed well removed">	test_core_rules::every_well_flagged	-	TESTS-30 CORE-20 CORE-53 CORE-54
checks::<"ambient-only lines and low-count profiles are NaN">	test_core_rules::tensor_values_and_flags	-	TESTS-31 CORE-109 CORE-110
test_explorer_browser::<module route "#/module/S_PHASE" and DD_r2_modules.npy checks>	test_explorer_rules::module_pages	explorer-export	CORE-61 TABLES-87 LOOKUPS-EXPLORER-90
test_explorer_browser::<cells_wells reason text (min_cells)>	test_explorer_rules::flag_texts	explorer-export	TESTS-194 CORE-56
checks::<tables block reading the e1e107c dd flag words ("unreliable plate only", "position not correctable", "wells disagree")>	test_tables_rules::flags_from_registry	tables	CORE-86
```
Expected to keep passing (no entry): `checks` "per-line residuals reproduce the atlas exactly" (`check_W1_max_diff`,
`check_W2_max_diff` kept), "per-line fold changes collapse to the atlas's" (legacy `min_cells`, `e_min`,
`line_measured`, `expr_mask` kept; without masks the relation holds on more values), "a gene made by few lines is
measured only in those" (legacy `line_measured` = the e1e107c rule), "p53 targets rise only in TP53-wild-type lines"
(legacy `lines.csv` `cell_name` kept, 11.10), the explorer's failed-well checks (legacy `failed_wells.csv` kept),
`redo_removes_plates` (TESTS-84). The build step runs `run_tests.py --seed 0` after the change and adds an entry for
every other block that fails, with a core replacement when the block tests a core rule and a pending replacement of
the reader's package otherwise (C8.6); the delivery lists each with its cause. `tests/test_port.py` is deleted with
its checks (owned by core; contract TESTS-25), so it needs no entry.

### 12.2 `tests/synth_plants/core.py` (plug-in API of the harness; all plants seeded by `keys.label_free_seed("core
plants", seed)`)
| plant | what is added to the synthetic source | exercises |
|---|---|---|
| `small_line` | a line with 150 cells over 12 wells of one plate | CORE-19, 64, LOOKUPS-EXPLORER-194 |
| `no_line_id` | 60 cells with `cell_line_id` null, 20 with "nan", 20 with "" in 6 wells | CORE-55, 1.3 |
| `split_plate_file` | one expression file holding rows of two plates | CORE-39 |
| `nan_conc_dose` | a drug whose `drugname_drugconc` has no number on two plates | CORE-36, 1.5 |
| `two_conc_pairs` | one sample's `drugname_drugconc` with two (conc, unit) pairs of one unit | CORE-27 |
| `tied_barcode` | a sample whose top two barcode values have equal counts | CORE-30 |
| `tied_group_size` | two plate-doses of one plate with equal non-vehicle well counts below 20 | CORE-70 |
| `lone_row_well` | a non-vehicle well alone in its plate row | CORE-69 |
| `constant_token` | a token with identical counts per cell in every profile (MAD 0, SD 0 of W2) | CORE-74 |
| `extra_zero_tokens` | gene metadata rows for 3 tokens never read | CORE-58, 63 |
| `duplicate_gene_row` | a second gene metadata row for one token with another symbol | CORE-60 |
| `few_comp_genes` | a line whose line CPM passes the composition rule for < 200 tokens | CORE-65 |
| `few_called` | a drug-dose with a strong effect on 5 tokens only | CORE-88, 89 |
| `huge_z` | a drug-dose with an effect giving `DD_z` > 38 on one token (q below float32 range) | CORE-83 |
`unit_conflict`, `sample_conflict`, `marker`, `token_overflow`, `unreadable_file` are not plants of the shared
fixture (they stop the build): the unit checks of 10.2 build them in their own scratch folders.
The plants change the expected counts of other packages' fixture tests only through recounted numbers (no other
package hard-codes L, N, D or G of the base seed-0 data; packages that do are listed by the harness when it merges
plant parts).
