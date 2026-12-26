FROM: tables
TARGET FILE: tahoemap/atlas_core.py (`write_flag_units`, the legacy `genes.csv` view: `sym = [_first(s) ...]`,
  `ens = [_first(s) ...]` and the `label` built from them)
OWNER PACKAGE: core
STATUS: applied in amend-r3
ROUND: 3
ITEM: 20-tables 2.6 (genes `label` "as core's genes.csv label": symbol; "symbol (ensembl_id)" where the symbol is
  shared by several tokens; "token <token_id>" for an empty symbol); A6 (no value decided by label text); review
  finding TABLES-R4 (one label per token across the suite)
CHANGE: for a token with several symbols, core's key table `atlas/effects/keys/genes.parquet` holds them joined with
  ';' (`SYNTH0955;SYNTH0955B` on the seed-0 fixture, col 182). `tables/genes.parquet` `label` uses that key symbol
  (20-tables 2.6); the legacy `atlas/effects/genes.csv` `label` uses `_first(symbol)`, the first part in code-point
  order (`SYNTH0955`). The first part is chosen by label text, so it is not invariant under relabelling: with the
  harness's maps (tests/relabel_synthetic.py, seed 0) SYNTH0955 -> SNS4 and SYNTH0955B -> SKM2 under N, SYNTH0178
  and SYNTH0172 under K, and the first part becomes the relabelled SYNTH0955B in both. The joined symbol maps to the
  same multiset in every variant (its order is request tables--2). Change: build the legacy genes.csv `symbol`,
  `label` (and the `ensembl_id` used in its "symbol (ensembl_id)" form) from the key table's full `;`-joined values,
  as tables does, so that both files give one label per token; or, if core keeps `_first` for its legacy readers,
  answer with the reason, and tables will keep the joined label (label-free up to order) and say so in its README.
TEST: `python3 tests/test_tables_rules.py --only label_rule` (it compares genes.parquet `label` with core's genes.csv
  `label` on single-symbol tokens and lists the several-symbol tokens: after the change the list's core labels equal
  the tables labels); core's own label check on the fixture: genes.csv `label` of col 182 is `SYNTH0955;SYNTH0955B`.
ANSWER: Applied as written: `tahoemap/atlas_core.py` `write_flag_units` builds the legacy `atlas/effects/genes.csv`
  `symbol` and `label` (and the ensembl_id of the 'symbol (ensembl_id)' form) from the key table's whole ';'-joined
  values, as tables' genes label; `_first` deleted (no other user). `tahoemap/schema_parts/core.py` definitions of
  the two columns say so. Fixture: genes.csv label of col 182 is `SYNTH0955;SYNTH0955B`;
  `test_tables_rules::label_rule` PASS (1208 tokens: rule differs 0; several-symbol tokens 1, core's label = tables'
  label).
