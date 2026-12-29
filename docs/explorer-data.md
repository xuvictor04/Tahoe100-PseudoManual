# Explorer data: the file format and every file

What the explorer stage (`python -m tahoemap explorer`, `tahoemap/explorer.py`, VERSION 5) writes into
`OUT/explorer`, and how to read it. The pages that read these files are described in `docs/explorer.md`. Every
number here is a stored value of a stage of the run: the explorer computes nothing; it routes each source file's
rows or array slices to the files of their keys. Nothing is capped, nothing is left out because of a flag, and every
order is the source's order or the key order (value then key; R4): no label orders anything except the alphabetical
look-up index the pages build from `d/keys.js`.

## 1. Where the files are

`OUT/explorer/` holds one folder per volume and `manifest.json`:

| volume | what it holds | published as |
|---|---|---|
| `web` | the pages (`index.html`, `app.js`, `app.css`, copied from `tahoemap/explorer_app`), the meta files `d/*.js`, the search shards `d/search/*.js`, a copy of the gene map (`map/gene_map.html` and `map/gene_map_data/`, with `stamp.explorer_base` set to `../` in the data object) | the branch `site` of the code repository (GitHub Pages, at most `web_max_mb` = 905 MiB) |
| `data_1`, `data_2`, ... | every data file, sorted by path and cut into volumes of at most `data_volume_max_mb` = 4,500 MiB (a file never spans two volumes) | one repository each, `<repo>-data-<k>` |
| `data_dd_1`, ... | with `--with-line-dd`: the `y/` files, cut the same way | `<repo>-data-dd-<k>` |

Each volume holds `README.md` and `MANIFEST.tsv` (path, bytes, sha256 of every file). `d/volumes.js`
(`TAHOE_VOLUMES([...])`) lists per volume its name, first path, last path, files, bytes and the sha256 of its
`MANIFEST.tsv`; a reader finds the volume of a path by binary search on the first paths (`tsf_reader.volume_of`).
`d/hosts.js` (`TAHOE_HOSTS({...})`) gives the base URL of each volume: `--data-url` with `{volume}` replaced by the
volume name, else `https://raw.githubusercontent.com/<owner>/<repo>-data-<k>/main/` for `data_<k>` (and
`<repo>-data-dd-<k>` for `data_dd_<k>`) of the code's repository, the repositories export creates
(`links.data_repo`), else `../<volume>/` (the local layout). `python -m tahoemap export DEST --explorer` rewrites it for the repositories it
publishes to and pins each to its data commit. `manifest.json` lists every file of every volume with bytes and
sha256, the size-guard moves, the run id and `complete`.

## 2. The path scheme (`EXPLORER_PATHS`)

One record, `EXPLORER_PATHS` in `tahoemap/schema_parts/explorer_data.py`, gives the path of every file kind;
`links.data_path(kind, key)` formats it and the pages read the same record from `d/paths.js`. Keys are the
`keys.py` indices (col, dd, line, module, drug_rank, plate, cset, geno_unit): label-free ranks (CORE-136). `t`, `xs`,
`xv` and `meta` files are named by their source (`t/<source path with '.' for '/'>.js`).

<!-- gen:explorer_paths -->
| kind | path pattern | key | volume family |
|---|---|---|---|
| `g` | `g/{b // 100:02d}/{b:04d}.js` | b = col // 16 | data |
| `x` | `x/{col // 1000:02d}/{col:05d}.js` | col | data |
| `p` | `p/{dd // 100:02d}/{dd:04d}.js` | dd | data |
| `y` | `y/{dd // 100:02d}/{dd:04d}.js` | dd | data_dd |
| `l` | `l/{line:02d}.js` | line | data |
| `m` | `m/{module // 100:02d}/{module:04d}.js` | module | data |
| `dr` | `dr/{drug_rank:03d}.js` | drug_rank | data |
| `pl` | `pl/{plate:02d}.js` | plate | data |
| `cs` | `cs/{cset // 100:03d}.js` | cset // 100 | data |
| `t` | `t/{name}.js` | source file name | data |
| `xg` | `xr/g/{b // 100:02d}/{b:04d}.js` | b = col // 16 | data |
| `xd` | `xr/dr/{drug_rank:03d}.js` | drug_rank | data |
| `xl` | `xr/l.js` | - | data |
| `xm` | `xr/m.js` | - | data |
| `xs` | `xr/suite/{name}.js` | suite list name | data |
| `xu` | `xr/u/{geno_unit // 100:02d}.js` | geno_unit // 100 | data |
| `xv` | `xr/v/{name}.js` | validation table name | data |
| `meta` | `d/{name}.js` | name | web |
| `search` | `d/search/{k:02d}.js` | k = col // 4096 | web |
<!-- /gen:explorer_paths -->

A file above `file_max_mb` (95 MiB) is split by rows (tables) and by its first axis (arrays) into
`<path without .js>.part<k>.js`; the header of each part holds `part: {k, of}` (`tsf_reader.read_path` joins them).
Paths hold at most `max_path` (80) characters and folders at most `max_entries` (1,000) files.

Every keyed kind with table parts (g, xg, p, l, m, xu, ...) also has a rest file at key -1 (for example
`m/-1/-001.js`, its meta field `rest` says so): it holds the rows whose key no key table lists (a module id that
graph/modules.parquet does not list) or that have no key, so every row of every source is in a file. It is written in
every run, empty when every row has its file.

## 3. The file format (TSF1)

Every TSF1 file is one ASCII line:

```
TAHOE_SHARD("<id>","<base64 of zlib.compress(container, 6)>");
```

`<id>` is the file's path inside its volume without `.js`. The container, after base64 decoding and zlib inflating:

```
bytes 0..3     b"TSF1"
bytes 4..7     H: the length of the header in bytes (uint32, little-endian)
bytes 8..8+H   the header: UTF-8 JSON (sorted keys, ASCII only, no NaN), then spaces up to a multiple of 8
from B0        the blobs. B0 = 8 + H rounded up to a multiple of 8. Blob offsets are relative to B0 and are
               multiples of 8; zero bytes pad between blobs.
```

The header holds `fmt` (1), `id`, `run` (the run id, `surfaces.run_id` of the stages before explorer), `kind` (the
file kind), `meta` (the file's keys and the source of each part; for a whole JSON source, the source object itself),
`arrays` and `tables`.

- **Types (`t`):** `f32 f16 f64 i8 u8 i16 u16 i32 u32 i64 u64`; an int64 table column is stored as `i32` when every
  value fits, else as `f64` (LOOKUPS-EXPLORER-83); arrays keep their dtype (the per-line tensor slices of `x/` and
  `y/` are float16).
- **`n`:** the blob's length in bytes; **`shape`:** arrays only; **`sh`: 1** = byte-planar (k-byte items stored as
  k planes). Byte order little-endian.
- **Missing values:** NaN in float columns; `"na"` gives the value that marks a missing integer (`-2147483648` for
  `i32`, `255` for `u8` booleans).
- **`str` columns:** the values in the header (`null` = missing); **`dict`:** distinct values `d` and codes `c`;
  **`json`:** one JSON value per row (list cells such as key lists).
- **`pd`:** the pandas dtype the column was written from; `tsf_reader.restore` gives the column back as it was.
- **JSON values (R15):** NaN is `null`, +inf the string `"inf"`, -inf `"-inf"`.

Reading in Python: `tahoemap/tsf_reader.py` (numpy only): `read_shard(path)` gives `(header, arrays, tables)`,
`read_frames(path)` the tables as pandas DataFrames, `read_path(OUT/explorer, kind, key)` and
`read_part(OUT/explorer, kind, key, part)` find the file of a key through `d/paths.js` and `d/volumes.js`;
`python tahoemap/tsf_reader.py FILE.js` prints a file's parts with the schema role of each column (meta values cut at
100 characters with `... (k of N characters)`; `--max-chars 0` prints them whole);
`python -m tahoemap.tsf_reader --root OUT/explorer KIND KEY PART` prints one part whole as JSON (`--max-chars N` cuts
it with the same mark).

## 4. Parts: every file of the run, routed by its keys

Every file of a converted stage of the run (build, effects, tensor, tables, embed, relations, graph, comparisons,
reference, xref, validate) is routed by `schema_parts/explorer_data.routes()` from its FileSpec: the entity of a
table's partition or key column, or of an array's axes, decides the kind; the part's columns are the stored columns
of the source FileSpec, with role, dtype and definition copied, so a decoded part is compared unit by unit like its
source (the inner spec sets `explorer_<kind>` of the schema).

| kind | file | parts |
|---|---|---|
| `g` | a gene bucket of 16 tokens (col // 16) | the rows of every numeric table keyed by col (`gdd` = tables/gene_dd: every (col, dd); `le` line_effects; `dlt` drug_line_top; `gene` tables/genes; `egene` embed/genes; `node` graph/nodes; `rel` relations by col_a and `relb` by col_b; `gedge` / `gedgeb` graph/edges by either end; comparisons/level_pairs by col_x; the key tables; the flag records keyed by col) |
| `x` | one token | the slice at the token of every numeric array with a gene axis: per line and drug-dose (`lfc`, `lfc_W0`, `lfc_raw`, `z`, `z_unscaled`: tensor DDL_*, float16), per well (`w1`, `w1_raw`, `w2`, `position_effect`, `z_well`, `z_well_unscaled`, `position_n_donors_used`, `counts`), per plate and line (`plate_base`), per plate (`plate_offset`), per line (`line_center`, `line_scale`, `line_scale_source`), the embed vectors, the comparisons slot and level arrays; the meta key `ddl_value_clipped_float16` counts the values outside the float16 range |
| `p` | one drug-dose | the row of every numeric array whose first axis is dd (`lfc`, `lfc_W0`, `z`, `z_unscaled`, `call`, `call_unscaled`, `poseff` and every other DD_* array of atlas/effects with its twins, the drug-dose vectors) and the rows of every table keyed by dd (`dlr` drug_line_response, `sim` drug_similarity: every one of D - 1, `ddpairs`, atlas/effects and tables drugdoses) |
| `y` | one drug-dose (`--with-line-dd`) | `lfc`, `lfc_W0`, `lfc_raw`, `z`, `z_unscaled`: tensor DDL_lfc, DDL_lfc_W0, DDL_lfc_raw, DDL_z, DDL_z_unscaled at the drug-dose (G x L, float16 each; every corrected array with its twins) |
| `l` | one line | the rows and slices keyed by line (tables/lines, `dlr` by line, the line vectors, comparisons lines and covariates) |
| `m` | one module | graph/modules row, module_pooled_z and module_line_z rows and their twins |
| `dr` | one drug | tables/drugs, embed/drugs rows and the drug vectors |
| `pl` | one plate | the rows and slices keyed by plate, by its wells (atlas/effects and tables wells, the per-well arrays such as A, zA, beta, rcor and their twins), its plate-doses and its profiles (composition_shift, sample_map) |
| `cs` | 100 comparisons sets (cset // 100) | line_sets, set_overlaps, set_tests_response, set_tests_baseline rows and the set_tests_cells / set_tests_selectivity slices |
| `t` | one numeric file without an entity key | the whole file (a table, an array, or a JSON source as the file's meta); the build's group arrays `atlas/pseudobulk/group<k>.npy` in `t/atlas.pseudobulk/group<k>.js` (a file above `file_max_mb` in `.part<j>.js` parts) |
| `xg` | a gene bucket | cross-references keyed by col: reference/genes, token_ensembl_ids, xref/effects genes, the cc_share / cc_pred slices, xref/crossref gene_pairs and read_sharing_pairs, the xref flag records |
| `xd` | one drug | cross-references keyed by drug_rank or by its drug-doses (xref/crossref drugs, dds, drug_pairs, reference/drugs and ChEMBL records) |
| `xl`, `xm` | every line, every module | cross-references and validation tables keyed by line (xref/genotype lines, records, organs) or by module (validation/modules.csv, enrichment, module_classes, arm_gene_list_cos by module, xref/effects modules) |
| `xu` | 100 genotype units | xref/genotype units, unit_list_tests and the response / baseline / cells / selectivity rows of each unit (docs/validation.md describes them) |
| `xv` | one cross-reference file without an entity key | the whole file |
| `xs` | one suite list (`--with-suite-lists` only) | the whole file |

The genotype parts are joined by line and unit keys (no cell-name text: LOOKUPS-EXPLORER-106, -121); drug
cross-references by `drug_rank` (LOOKUPS-EXPLORER-107). A drug-dose's `lfc_vs_dmso` is the stored column of
`tables/gene_dd` (lfc + the mean plate offset of the vehicle wells over the used wells; the vehicle rule of the run).
Line lists are the stored key lists with their N.

`d/` meta files (web): `core.js` (dims, run id, every stamp's version, contract, options and vehicle record, the
`info.json` parameters of every stage, the per-line z cut of tables with its source or `not recorded`, the modules,
the rows of every source table, the inputs absent), `flags.js` (the registry entry of every flag id with files in the
run: level, stage, rule, template, source and the thresholds in effect; role `flag_record`), `files.js` (every source
file: path, stage, bytes, kind, part, form, rows; the files no part shows with their bytes and the reason: form
`listed` for a size above `data_volume_max_mb`, `text`, `legacy` or `run_fact` for a file with no data unit to show,
`copy` for a run text copied into the web volume), `docs.js`
(the definition of every column of every source FileSpec, and the docs texts), `keys.js` (the key tables of genes,
drug-doses, drugs, lines, plates and wells with their labels), `embed.js` (embed components, contexts,
broad_components, drugdoses), `fdr.js` (relations/fdr_curve.csv), `paths.js`, `volumes.js`, `hosts.js`.
`d/search/<k>.js`: label, symbol, token_id, ensembl_id of the tokens k x 4,096 ..: numeric entities only. The
cross-reference search terms (every string cross-reference value of the gene, drug and line rows) are in
`xr/search.js` of the data volume, loaded when the user ticks "search cross-references" (R1).
`validation/report.md` of the web volume is a copy of the run's validation report as written (shown as text;
70-surfaces 6.1).

Not written (e1e107c files deleted by the objectivity plan): `d/below.js`, `d/groups.js`, `d/dg/`, `d/val.js`,
`d/pooledr.js`, the direction rows and pages, the literature-review entries, flag words and the flag-free bit.
Cross-references never sit in a numeric file; suite lists only in `xr/suite/` with `--with-suite-lists`
(docs/xref.md).

## 5. Files listed, not split into parts

A source one file of which is above `data_volume_max_mb` at `REAL_DIMS` is listed in `d/files.js` with its bytes,
its own bytes at `REAL_DIMS`, its OUT path and the reason "size above data_volume_max_mb", with no explorer option
that includes it: the well tensors `tensor/R.npy` and `tensor/R_W0.npy` (G x N x L, about 15.7 GiB each). They stay
in OUT, and `export DEST --explorer --with-effects` publishes them whole as release files below 2 GiB, cut per well
block (`release/tensor/R.part<k>.npy` with `R.parts.json`; `RELEASE_ASSETS.txt`), beside the per-line tensor with
every twin (`DDL_lfc`, `DDL_lfc_W0`, `DDL_lfc_raw`, `DDL_z`, `DDL_z_unscaled`, cut per drug-dose block) and the
`atlas/effects` arrays. The build's group arrays `atlas/pseudobulk/group<k>.npy` (one plate group each: NP / P x G x
4 B, about 1.2 GB at `REAL_DIMS`) are shown whole in `t/atlas.pseudobulk/group<k>.js`, cut by rows into
`group<k>.part<j>.js` files below `file_max_mb` (each part encoded from a memory-mapped block of rows). Files with no
data unit to show are listed with form `text` (READMEs, notes), `legacy` (legacy units only, kept for the legacy
readers their definition names) or `run_fact` (run facts only); `validation/report.md` is copied into the web
volume (form `copy`).

## 6. Checks the stage makes (and the stamp)

- Rows: for every routed source, the rows (tables) or slices (arrays) written equal the source's (step G); the stage
  stops on a difference.
- Limits: path length, entries per folder, file size (after splitting); the web volume after the size guard.
- Self-check: every 97th data file and every web meta file decoded; the parts of the decoded g, x and p files rebuilt
  from their sources and compared bit for bit.
- Swap: `explorer.tmp/` is swapped in through `explorer.old/` with the move back on failure; when a program holds a
  file of `explorer/` (Windows) the files are replaced one by one; every failure is listed per path in the stamp's
  `info.swap_fallback_errors` (files not moved in) and `info.stale_not_removed` (old files left), and
  `manifest.json` then says `complete: false` with the failed paths, so `export --explorer` refuses it (R14).
- The stamp's `info` holds the run id, the page files' sha256, the volumes with files and bytes, the listed sources,
  the inputs absent, the moves and the self-check counts.

## 7. The size guard

When the web volume is above `--pages-max-mb` (default 905 MiB), the search shards beyond the first and `d/files.js`
move to `data_1` (recorded in `manifest.json` `moves`); nothing is dropped. If the web volume is still too large, the
stage stops and says by how much.

## 8. Sizes on the real data

**Disk.** `need()` estimates every key from the run's sources: an array from its FileSpec axes at the dims (one file
of a pattern times the run's files of it) times the text bytes per raw byte of its parts, measured on the run's own
array (`array_ratio`: six slices along the routed axis, at the stored dtype, byte-planar, in one zlib stream, base64);
a table from its file bytes times `TABLE_RATIO` of its kind (text bytes per parquet or csv byte, measured on the
seed-0 fixture and a fixture of 5,000 tokens), scaled to the dims by the entities of its key columns (gene: G, dd: D,
line: L, well: N); plus about 1.5 KB of header per file, the web volume (pages and d/ files about 1 MB + 80 B per
token, the map copy, the validation report) and the manifests (140 B and 95 B per file). Arrays the run did not write
(files of an option) are left out. `disk_bound` takes the raw bytes (arrays at the stored dtype, tables rows x
`mem_row_bytes`) x 1.4. Without OUT (a run not made yet) the tables of g (130 B per token and drug-dose), cs (11 KB
per token) and the build's group arrays (0.36 of NP x G x 4 B) are added from the same fixtures.

| | seed-0 fixture (G 1,222) | fixture of 5,000 tokens |
|---|---|---|
| written / estimated (MB) | 279.1 / 278.5 | 1,073.1 / 1,069.0 |
| keys within 10 % + 1 MB and their bound | 21 of 21 | 21 of 21 |

At `REAL_DIMS` (G = 62,713) from the fixture's sources: about 75 GB in 16 data volumes of 4,500 MiB (x 49 GB: five
D x L float16 slices of the per-line tensor per token; g 11-12 GB; p 5.5 GB; t 3.5-5.7 GB; xr/g 2.5 GB), 113 GB with
`--with-line-dd` (y 38 GB: five G x L float16 arrays per drug-dose). The synthetic data compress differently from the
real counts; `tests/test_scale.py --stages explorer` and `docs/real-size.md` (integration) record the measured sizes.

**Memory** (`TAHOEMAP_TEST_CHUNKS=min`, the smallest blocks; peak RSS of a child process, `test_explorer_rules::
memory_need`): 0.33 GB at G 1,222 and 0.49 GB at G 5,000 against `need()` 0.71 and 0.76 GB (rule: peak at most 1.10
x need + 0.10 GB, need at most 3 x peak + 0.5 GB). Arrays are read by plain file reads of the slice (`NpyFile`: no
memory map, so no page of a file becomes part of the process); a table not partitioned on its route key and above 4
MiB in memory is read per block with a row filter in batches of 131,072 rows (`scan_rows`), in at most 32 blocks
of at most 0.25 GB; the rows of a cs file (the random sets have G rows each) and the whole arrays of t/ are read part
by part while the file is written (parts of at most 32 MiB raw); each part's text is compressed and base64-encoded
in pieces (`write_text`), so no file is held whole as text; files above 32 MiB raw are written one at a time outside
the writer pool, which holds at most 96 MiB. During the stage Arrow decodes on one thread into the system allocator,
glibc returns freed arrays of 1 MB and more, and the free heap is trimmed after every block. `need()` counts the base
(0.20 GB), the key tables (G x 300 B), what the allocator keeps after the passes (0.075 GB + 13 KB per token: 0.09 GB
at G 1,222, 0.14 GB at G 5,000) and the largest pass: a block of step B (LINE_CHUNK = 256 tokens x the bytes a token
brings x 3), step C (16 drug-doses), one lazily read part (32 MiB x 10), the map data parsed for the copy (at most
20 MiB x 9), the cross-reference terms, step F with `--with-line-dd`. At `REAL_DIMS`: 2.29 GB (the x pass: 1.43 MB
per token), 3.95 GB with `--with-line-dd` at `--memory-gb 6`.
