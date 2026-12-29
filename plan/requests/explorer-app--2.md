FROM: explorer-app
TARGET FILE: tahoemap/explorer.py (`Builder.write_core`, `Builder.step_e`, `Builder.finish`) and
  tahoemap/schema_parts/explorer_data.py (the FileSpecs and INNER_SPECS of the files below)
OWNER PACKAGE: explorer-data
STATUS: open
ROUND: 8
ITEM: LOOKUPS-EXPLORER-152 (vault note links by key from .tahoemap-paths.json), -148 (line look-up keys), -161,
  -169, -191, -211 and 70-surfaces 7 item 5 (a), (e) (values computed on display from the stored vectors), the "How
  to cite" block (common.CITATION, LOOKUPS-EXPLORER-114)
CHANGE: the pages (explorer-app) read these files when present and say what is missing otherwise; today they are
  absent, so the pages show no vault link, find lines by cell name only after reading every line file, and do not
  compute predicted z or the full cosine list of a token:
  (a) `d/vault.js` (web): `TAHOE_VAULT({"base": links.vault_base() or null, "paths": <the object of
      OUT/vault/.tahoemap-paths.json as written>})`, written when the vault stage ran; FileSpec json-like js with
      `paths` role label (`label_field = "*"`) and `base` role run_fact;
  (b) `d/keys.js` gains the table `lines_labels`: the columns line, cell_name, depmap_id, cellosaurus_id of
      tables/lines.parquet (labels, R7), so the search finds a line by cell name or DepMap id from the web volume;
  (c) `d/core.js` meta gains `citation` = common.CITATION (dataset, licence, url, paper, doi);
  (d) two whole files of the data volume (projections, like relb): `t/embed.gene_unit_all.js` (embed/gene_unit.npy,
      G x K float32, about 16 MB at REAL_DIMS) and `t/embed.drugdose_vectors_all.js` (embed/drugdose_vectors.npy,
      D x K float32), so the pages compute predicted z = dot(drug-dose vector, gene vector), the cosine of a token
      with every token, and member cosines of a set in blocks (70-surfaces 7 item 5 (a), (e));
  (e) EXPLORER_PATHS gains the kind of the cross-reference search terms, `"xsearch": ("xr/search.js", "-", "data")`,
      so the pages read its path from d/paths.js like every other (LOOKUPS-EXPLORER-214; today the pages hold the
      literal 'xr/search.js', the one data path not in the record).
TEST: test_explorer_rules (rows_complete of the new parts; units_reachable unchanged); test_explorer_app
  (browser_routes: the token page shows a vault link when d/vault.js is present; browser_search finds a line by its
  cell name with the line files not read).
ANSWER:
