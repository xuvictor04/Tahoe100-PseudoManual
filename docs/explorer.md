# The explorer pages

The explorer is a static site made by the pipeline stage `explorer`: web pages (`tahoemap/explorer_app`, copied into
`OUT/explorer/web`) over the data files of the run (`OUT/explorer/data_<k>`). The pages show the numbers the stages
stored, the comparisons rows and the cross-references, each with the definition of its column. The data files, their
path scheme, the TSF1 format and the volumes are described in [explorer-data.md](explorer-data.md); the validation and
genotype tables in [validation.md](validation.md).

Rules every page follows (70-surfaces R1-R19):

- every list is the first rows of a stated order (a value with its direction, then the key), says "k of N" and where
  all N rows are; most lists hold every row (N of N). Rows equal on the sort value share a rank, written `2=`;
- a flag is shown as its id (an element of class `tm-flag`) with the registry rule and the thresholds in effect; the
  text of an id is the registry template filled with the record fields of the flag (the same text `flags.render`
  writes). A row with at least one flag id carries one neutral marker (a grey left border). No flag adds, removes,
  moves or colours a row, and no colour or symbol depends on which flag is set;
- cross-references (gene and drug annotations, genotype records and units, published lists, validation tables) come
  after the numbers, in blocks headed `Cross-reference:`; they never sit in a numeric table;
- lists compiled for this suite (drug classes, control sets, line controls, name rules) appear only when the run used
  `--with-suite-lists`, headed `suite_list:<name>`;
- fold changes are against the plate's drug-well median of the line, not the vehicle; `lfc_vs_dmso` is shown under its
  stored name with its definition (lfc plus the mean plate offset of the vehicle wells over the drug-dose's wells);
- the neighbouring-well and annotation-comparison results are flag ids with their rules and numbers (the tables and
  xref flags), not tiers;
- a corrected value is shown with its uncorrected twin beside it (`lfc` / `lfc_W0`, `z` / `z_unscaled`, `call` /
  `call_unscaled`, the `_uncorrected` and `_unscaled` columns of every table);
- q and p values print from their stored `log10_q` / `log10_p` form (`3.16e-52`), so a q below the float32 range
  prints as its value; plots draw `-log10 q` from the stored log10 form without a clamp; the float32 q stays in the
  downloads;
- labels (symbol, drug, dose, cell line id, cell name, plate label) come from the key tables and are joined to the
  keys when a page is drawn; a label given in an address is resolved to keys, and a label shared by several entities
  lists every match with its key form;
- the vehicle rule of the run is printed in one place per page, a line `Vehicle: <rule> <value>` (class `tm-option`);
- the pages compute only the values listed in section 5, each marked "computed in this page" with its formula.

## 1. Opening it

| Where | How |
|---|---|
| On your computer | Open `OUT/explorer/web/index.html`. The data files are read from the folders `OUT/explorer/data_<k>` next to `web`, so no network is needed. |
| Online | The site of the repository (GitHub Pages, branch `site`); the data files come from the data repositories named in `d/hosts.js` (one per volume, read through raw.githubusercontent.com). |

The pages need Chrome or Edge 80 or later, Firefox 113 or later, or Safari 16.4 or later (DecompressionStream). They
use no server, no cookies, no web fonts and no outside script.

The footer of every page names, per data volume, the source it was read from (the local folder or the online copy),
the run id, the explorer version, the version of every stage and the vehicle rule.

### How a page finds a file

- `d/paths.js` holds the path scheme (EXPLORER_PATHS of `tahoemap/schema_parts/explorer_data.py`); the pages format
  a path from it (`TM.path(kind, key)`) and hold no copy of their own (`test_explorer_app::paths_js` compares the two
  for every kind).
- `d/volumes.js` lists the data volumes with their first and last paths; the volume of a path is found by binary
  search on the first paths.
- `d/hosts.js` gives an address per volume. A data file is read first from the local folder `../<volume>/` (a
  script tag), then from that address (fetch of the text). A file split above `file_max_mb` is read as its parts
  `<path>.part<k>.js` and joined. A web file the size guard moved (the search shards beyond the first, `d/files.js`)
  is read from the data volume.
- Every file carries the run id; a file of another run is refused with both run ids.
- Decoded files stay in a cache of 300 MiB (least recently used first out; the `d/` files stay). The peak of the
  cache and of the JavaScript heap after the heaviest token, drug-dose and line pages at real width is measured by
  `test_explorer_app::browser_peak` on the real-width output of `tests/test_scale.py` (the measured numbers are in
  `docs/real-size.md` once the integration round has run it).
- A file that cannot be read gives an error box naming the file, its volume, every source tried with its error, the
  `d/hosts.js` error when that file failed, what still works and how to get the file.

## 2. Search

The search box finds gene tokens by label, symbol, token id and Ensembl id (`d/search/<k>.js`), drugs and
drug-doses by label (`d/keys.js`), lines by cell line id, cell name and DepMap id, plates by label, and every key form:
`col:<col>`, `dd:<dd>`, `drug:<drug_rank>`, `line:<line>`, `plate:<plate>`, `module:<module>` (or `M<module>`),
`set:<cset>`, `unit:<geno_unit>`. Matches rank by tier (the whole value, the start of the value, inside the value),
then text length, then text, then key. The drop-down shows 5 per kind with "k of N shown - all N on the results
page". Enter opens the one whole-value match, else the results page. Without a match the results page lists labels
within two edits.

Cross-reference terms (HGNC names and aliases, Tahoe and ChEMBL drug fields, genotype records: `xr/search.js`) are
searched only when "search cross-references" is ticked on the results page; their matches are listed under
`Cross-reference:` with the entity, the key, the source field and the term.

## 3. The pages

Every page draws the parts of the data files of its entity: a part is the rows or the slice of one source file of the
run, shown with its source path, the definition of the file, a "k of N rows" line and the definition of every column
(`d/docs.js`). The parts of a file that are not the subject of a tab are listed below it, closed, one click away.

| Page | Address | Tabs and blocks |
|---|---|---|
| Home | `#/` | what the run holds (counts from `d/core.js`), the vehicle line, browse links, documents |
| Gene token | `#/gene/col:<col>` or `#/gene/<label>` | `overview`: key and labels, flags set at the token, pooled response counts over every drug-dose (call = +1, -1, 0, the twins, the signs of z), the 10 drug-doses with the largest z > 0 and with the smallest z < 0 (competition rank, k of N with the rows tied with row 10, link to all; lfc, z, q and call each beside its twin), the single (drug-dose, line) cells stored by tables (k of D x L cells), the token rows of tables/genes, atlas/effects/genes, embed/genes, graph/nodes, relations/genes, comparisons/genes; `drugs`: every drug-dose (tables/gene_dd); `lines`: every line (tables/line_effects), heatmaps of the per-line z and lfc (every drug-dose x line, float16) and every (drug-dose, line) cell with its twins; `corr`: pooled r with every token (section 5); `partners`: the stored relations rows (k of N with of_n), the rows with the token as col_b, the graph edges (k of G - 1, with K_EDGES and MIN_EDGE), a link to the FDR curve of the relations (`d/fdr.js`); `comparisons`: comparisons/genes, the level pairs with the token as col_x, the token's per-drug-dose, per-line and per-slot comparisons arrays; `baseline`: per line baseline_cpm, expressed (its rule from tables/line_effects), the token's line arrays and the line-level flag ids; `wells`: every well with the token's per-well arrays (w1, w1_raw, w2, position_effect, z_well, z_well_unscaled, position_n_donors_used, counts) by plate grid (8 x 12 slots), wells without a slot under the grid, the vehicle wells outlined, plate_base and plate_offset per plate; `xref`: the cross-reference bucket of the token (identity, gene pairs, published lists and fits, cc_share) and the genotype units of the token (every unit's D, D_uncorrected, T, T_unscaled, log10_p, log10_q at the token, by log10_q ascending, then geno_unit; the page computes no group mean); `downloads`: the token's files with their sources, and every part of them closed (the token file x whole; the token's rows and slices of the gene bucket g) |
| Token in one line, drug-dose or drug | `#/gene/col:<col>/line/line:<line>`, `/dd/<dd>`, `/drug/drug:<drug_rank>` | the token's values there: per-line values over every drug-dose, or the gene_dd rows and per-line values of the drug-dose(s) |
| Drug | `#/drug/drug:<drug_rank>` | the drug label and drug_rank; `overview`: its doses (conc, then dd) and its rows (tables/drugs, embed/drugs, the drug-dose pairs of the drug); `genes`: every token at every dose (z and lfc with twins; the Simple preset shows z, z_unscaled, lfc, lfc_W0 of the highest dose and counts the hidden columns); `similar`: the cosine of its drug vector with every drug's (section 5); `xref`: Tahoe and ChEMBL annotations side by side as stored, salt words, target members, drug pairs, organ tests |
| Drug-dose | `#/dd/<dd>` | `overview`: the 10 tokens with the largest z > 0 and smallest z < 0 (rank, k of N with the ties at row 10, each value beside its twin), the rows of atlas/effects, tables, embed and comparisons; `genes`: every token's pooled arrays as stored and the volcano (z against -log10 q of the stored log10_q); `lines`: every line (tables/drug_line_response) with the per-line abundance arrays and the (drug-dose, line) flag ids, by sel_z descending; `similar`: every stored row of embed/drug_similarity by rank (cos_pooled and its twins, from -1 to 1); `pairs`: tables/dd_pairs rows on both sides; `wells`: the wells of the drug-dose (tables/wells); `comparisons`: the set tests (cells, selectivity) at the drug-dose of every line set (the p part of the set tests when the run holds it; else read from every set file on request, the values at the drug-dose copied as each file is read); `perline`: every (token, line) cell from the y file (`--line-dd`), read per table page; `xref`: the cross-reference rows of the drug-dose |
| Cell line | `#/line/line:<line>` or `#/line/<label>` | `overview`: tables/lines and the line rows of atlas/effects, embed and comparisons, the Cellosaurus link; `drugs`: every drug-dose in the line (abundance_z ascending; sel_z gives the selectivity order); `baseline`: baseline specificity of every token (section 5); `similar`: the cosine of its line vectors with every line's (section 5); `comparisons`: comparisons/lines and every line set with the line on a side (read on request); `xref`: the genotype records of the line as recorded ("no record" when it has none), the genotype lines row, the genotype definitions and every genotype unit with the line on a side (alt or cmp; read on request) |
| Module | `#/module/module:<m>` | graph/modules row, module pooled z over every drug-dose (and the unscaled twin), module line z (heatmap), the members (graph/nodes rows of the module: the module file's members part when the run holds it, else read from every gene bucket on request, the module's rows copied as each bucket is read), the cross-reference rows of the module (validation lists, classes, organs, covariates) |
| Plate, line set, genotype unit | `#/plate/plate:<p>`, `#/set/<cset>`, `#/unit/<geno_unit>` | every part of its file: the wells by slot with the vehicle wells outlined; the set's rows and tests; the unit's rows and tests (cross-reference) |
| Two tokens | `#/pair/col:<a>/col:<b>` | the stored relations rows of the pair, pooled r and per-line agreement (section 5), the expressed value of each token in each line, the pair's cross-reference row |
| Browse | `#/browse/<genes, drugs, drugdoses, lines, modules, plates, sets>` | every row of the key table (or tables/lines, embed/drugdoses with the other parts of `d/embed.js`, comparisons/line_sets read on request) |
| Gene list | `#/list/<vlist>`, `#/list/cols/<a-b,c,...>` | one list of validation/sets (published lists; with `--with-suite-lists` also the suite lists, headed `suite_list:<source>`, class tm-suite), its members (xref/effects/list_members) and the member cosines (section 5); `cols/` the same cosines of the tokens given by key |
| Data file | `#/file/<kind>/<key or name>` | one data file of `d/paths.js` with every part (a JSON source stored as the file's meta printed as stored); a file whose source is above the page cache is read on request |
| What is where | `#/files` | every source file of the run (`d/files.js`): the explorer kind and part that show it with a link to that data file (`#/file`), the `d/` page files, or the reason it is listed only (its size above data_volume_max_mb), its bytes and rows; the volumes with their manifests |
| About | `#/about`, `/counts`, `/flags`, `/validation` | stages with versions and options in force, every stage parameter, the per-line z cut with its source; every source table with "rows shown of rows in source" and the caps the stages applied (`TM.CAPS`: the parameter, its value, the rows stored of the rows possible as "k of N", where all of them are); the registry entry of every flag id of the run with the thresholds in effect; the validation and reference tables (`xr/v`), each with its column definitions |
| Documents | `#/doc/<name>` | the docs texts (`d/docs.js`) and `validation/report.md` as written |
| Downloads | `#/downloads` | the data file format, the Python reader, the volumes and the path scheme |

## 4. Tables

Every table shows every row of its list: 100, 1,000 or 10,000 rows per page; a click on a header sorts by that column
(empty values last; rows equal on it keep the stored order, which is the key order); the rank column gives the
competition rank of the order shown. Filters are off until chosen; a banner then says "Showing k of N rows; m of N
rows hidden by: ...". Hidden columns are counted, and every column is in the row drawer (a click on a row) with its
definition. Numbers are the stored values written as the shortest text that reads back to the same float32 or float16
bits; "short numbers" in the top bar rounds them to 3 significant digits for reading and says so. Each table has two
CSV buttons: the rows shown, and every row with the exact values. Each corrected value has its uncorrected twin
(R9: the stored name with `_W0`, `_unscaled`, `_uncorrected`, `_unclipped` or `_with_broad`) in the next column of
every table, and a Simple column preset never leaves out the twin of a value it shows. CSV file names longer than 72 characters are cut and
get `-<8 hex of sha256 of the name>`.

## 5. Values computed in the page

The pages compute these values only, each marked "computed in this page":

- rank (tables): the competition rank of the order shown;
- pooled r of two tokens (gene tab `corr`, pair page): Pearson r of the stored pooled lfc (tables/gene_dd) over the
  drug-doses where both have a value; on the pair page also over the drug-doses of the vector space's fit set
  (embed/drugdoses `in_fit`), side by side;
- per-line agreement of two tokens (pair page): per line, Pearson r of the per-line lfc (tensor DDL_lfc, float16) over
  the drug-doses with both values, over every drug-dose and over the fit set side by side;
- every Pearson r of the pages needs n >= 5 pairs with both values (`TM.R_MIN_N`, one constant for the `corr` list,
  the pooled r and the per-line agreement); below it r is empty;
- member cosines of a gene list (`#/list`): cos = dot(u_a, u_b) / (|u_a| |u_b|) of embed/gene_unit (the members' token
  files), every pair of members with a vector, by blocks of 64 members; per member the mean and the max over the other
  members and their count, and the mean over every pair beside the stored mean_cos of validation/sets;
- baseline specificity of token g in line l (line tab `baseline`): log2(baseline_cpm[g, l] + 1) minus the median over
  the other lines of log2(baseline_cpm + 1);
- drug cosines (drug tab `similar`): cos = dot(a, b) / (|a| |b|) of the drug vectors (embed/drug_vectors and the
  `_unscaled` twin) of the drug and every drug; line cosines (line tab `similar`): the same of the line response
  vectors and of the line baseline vectors (embed/line_response_vectors, embed/line_baseline_vectors); the cosines of
  a drug-dose with every other drug-dose are the stored rows of embed/drug_similarity;
- fold = 2^lfc where a page prints a fold next to a stored lfc; the q text from the stored log10_q.

The `corr`, `baseline`, drug `similar` and module members lists read every gene bucket (or drug file), the line
set and genotype unit lists every set or unit file; the page prints the number of files before it reads them, and the
lists that read many files keep only the rows or values they show (no decoded file beyond the page cache of 300 MiB).

The caps of the stages (About, `Rows and caps`; `TM.CAPS`): relations `TOP` (partners per token), `FDR_TOP`; graph
`K_EDGES` (edges per node), `N_MOD_DRUGS` (top_dd per module), `N_SPREAD_DD`; tables `TOP_CELLS` (drug_line_top cells
per token and direction), `TOP_GENES`; comparisons `REF_MAX`; embed `COMPONENT_TOP_GENES`, `_DD`, `_LINES` (legacy
label lists). No stage declares its caps in its records yet (request explorer-app--6).

## 6. When something is missing

A file that cannot be read gives an error box on the page that needs it (section 1); the rest of the page and every
other page work. An input absent from the run (a stage not run) gives "0 of 0 rows" with the reason. A script error
fills the banner at the top with the failure and a "copy diagnostics" button (the page, the run, the data sources,
the errors and the log).

## 7. For developers

`tahoemap/explorer_app/js/*.js` are joined in name order into `app.js` by the explorer stage (`explorer.write_app`;
`explorer.refresh_assets(out)` copies them again without touching the data files). One global object `TM`:
`00_util` (DOM, numbers, readiness), `10_tsf` (TSF1 decoder), `20_load` (paths, volumes, hosts, cache), `30_table`
(tables, flags, the parts of a file), `40_heat` (heatmaps in canvases of at most 16,384 px), `50_plot` (scatter
plots), `60_search`, `70_route` (data model, routes, home, boot), `80_gene`, `81_drug`, `82_dd`, `83_line`,
`84_misc` (module, plate, set, unit, pair, browse, files, about, documents, downloads), `90_csv` (exact number text,
CSV). Each page calls `TM.ready('<kind>/<tab>')` when it has drawn; the browser tests wait on it.

Tests: `tests/test_explorer_app.py` (the JavaScript in node: path scheme, decoder, flag texts, q text, CSV names, no
interpretation words, no literal copy of a parameter; in a browser: every route, search, the line, cross-reference,
similarity, wells and genotype units blocks, values against the sources, data sources and error boxes, layout,
timings; the review checks `top_k` (tie note, ranks, one minimum n of r), `browser_twins` (every shown value beside its
twin), `browser_reachable` (every `d/files.js` row opens its data file; every part of the token's files on the gene
page), `browser_caps`, `set_page` (member cosines against numpy, a 500-member set timed) and `browser_retained` (no
decoded file kept beyond the cache after the pages that read many files). `--page-texts BASE VARIANT --variant K` compares the page texts of two outputs after label mapping.
