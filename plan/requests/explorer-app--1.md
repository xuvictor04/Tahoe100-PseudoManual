FROM: explorer-app
TARGET FILE: tahoemap/links.py (`GENE_TABS`)
OWNER PACKAGE: explorer-data
STATUS: open
ROUND: 8
ITEM: 70-surfaces 6.4 (gene page tab "Wells", COMPLETENESS-1), 6.5 (GENE_TABS), TESTS-182 (the route list)
CHANGE: `GENE_TABS` gains "wells" after "baseline": ("overview", "drugs", "lines", "corr", "partners", "comparisons",
  "baseline", "wells", "xref", "downloads"), so `links.gene(site, col, "wells")` builds `#/gene/col:<col>/wells` (the
  page has the tab: tahoemap/explorer_app/js/80_gene.js TABS). Nothing else changes.
TEST: `python3 tests/test_explorer_app.py --only routes_static,browser_routes`: the gene tabs beyond links.GENE_TABS
  are [] (today ['wells']); test_explorer_rules::links PASS.
ANSWER:
