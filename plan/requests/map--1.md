FROM: map
TARGET FILE: tahoemap/explorer.py, tahoemap/export.py
OWNER PACKAGE: explorer-data
STATUS: applied in obj/explorer-data
ROUND: 7
ITEM: SURFACES-N03, MAP-135 (map data parts), 70-surfaces 4.2 and 6.5 (the map page copy in the web volume), R1
CHANGE: the converted map (stage map, VERSION 12) writes OUT/map/gene_map.html and beside it the folder
  OUT/map/gene_map_data/: xref.js (always: the cross-reference values, TAHOE_MAP_XREF(<object>), loaded by a script tag
  of the page), part_<NN>.js (when the data object exceeds map_inline_max_mb MiB: TAHOE_MAP_PART(<NN>, <object>),
  loaded by script tags in part order) and index.json (the parts with their keys, col ranges, bytes and sha256). The
  explorer's copy of the map (e1e107c `e_map`: only gene_map.html, explorer_base replaced by a regex over the page)
  must copy the whole folder map/gene_map_data/ beside web/map/gene_map.html (same relative paths), and set the
  explorer base through the data object: D["stamp"]["explorer_base"] = base, re-encoded, in the inline
  <script id="tm-data"> block or, with parts, in the part file whose index.json keys hold "stamp" (part 1); the
  index.json bytes and sha256 of a rewritten file are updated (70-surfaces 6.5). Without xref.js the page shows
  "Cross-reference file gene_map_data/xref.js not loaded"; without the parts it shows the data error box.
  tahoemap/export.py (`tahoe export DEST`) copies map/gene_map_data/ with map/gene_map.html, and its texts call the
  map "the page with its gene_map_data folder" (no longer one self-contained file). The page also accepts the URL hash
  forms #col=<col>, #dd=<dd>, #drug=<drug_rank>, #line=<line>, #module=<m> (labels are resolved by its search).
TEST: test_explorer_rules (explorer-data): the web copy of the map holds gene_map_data/ with every file of
  index.json; the copied page opened from file:// loads with no script error (test_map.browser's probe on the copy)
  and its stamp.explorer_base is "../".
ANSWER: applied in obj/explorer-data: explorer.Builder.copy_map copies map/gene_map.html and every file of
  map/gene_map_data/ into web/map/ (same relative paths) and sets D["stamp"]["explorer_base"] = "../" through the
  data object (json.loads of the tm-data block, or of the part file whose index.json keys hold "stamp"; re-encoded
  as the map writes it), then rewrites gene_map_data/index.json with the bytes and sha256 of the copies. FileSpecs
  explorer/web/map/gene_map.html (inner map_data), gene_map_data/part_*.js (map_data), xref.js (map_xref),
  index.json. tahoemap/export.py copies map/ with its gene_map_data folder (walk of the whole folder) and its README
  calls the map "gene_map.html with its gene_map_data folder". TEST: test_explorer_rules::map_copy (explorer_base
  '../', every file of index.json present, index.json sha256 equal to the copies) PASS; the browser probe on the
  copy belongs to explorer-app's browser checks (test_explorer_app; this package's acceptance runs no browser).
