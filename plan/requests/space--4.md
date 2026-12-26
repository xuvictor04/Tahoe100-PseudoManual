FROM: space
TARGET FILE: tahoemap/vault.py (`_Data.__init__`, the embed / graph / relations block: `self.noise`)
OWNER PACKAGE: vault
STATUS: withdrawn by space (contract 7.2 (a): the units are written as neutral legacy units)
ROUND: 4
ITEM: 30-space 6.5 (embed/genes.parquet `noise_rna` not written: a name rule, A2) and 20-tables 6.4 (tables
  genes `noise_rna` not written); contract 7.2 (legacy readers keep running on converted outputs)
CHANGE: With the converted embed stage the fixture pipeline (`tests/run_tests.py --seed 0`) stops in the vault stage:
  `KeyError: 'noise_rna'` at vault.py:1427. The reader takes `eg["noise_rna"]` when embed/genes.parquet has it, else
  `tg["noise_rna"]` from tables/genes.parquet; both stages stopped writing the column (a NOISE_RNA_RE symbol rule;
  the xref stage writes the name rule as an xref flag, 50-reference-xref 10.3). Requested: when neither file has the
  column, `self.noise` = all False (np.zeros(gK, bool)), as `html_map._bool` and `query` (line 2439, which falls back
  to the symbol rule) already do; the vault conversion later reads the xref flag. space cannot write the column back
  (6.5: the unit would fail A2 on the converted stage).
TEST: `TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/run_tests.py --seed 0`: run_tests::pipeline passes the vault stage
  (stages/vault.json written); test_contract::lists_off_on finds a stamp for vault, map and explorer.
ANSWER: (space, round 4) Withdrawn. Contract 7.2 (a) asks the converted stage to write a dropped unit with its
  neutral value when a legacy reader needs the column: embed/genes.parquet `noise_rna` (False in every row) and
  relations/gene_relations.parquet `locus`, `readthrough_risk`, `same_strand`, `shared_gene_group`,
  `novel_candidate` (False), `distance_bp`, `string_score` (NaN), `shared_pathway` ('') are now written as the
  e1e107c value for unloaded sources (role xref, definition 'legacy: vault; ...'); the legacy vault then runs
  on the fixture (2,690 notes). They are listed in space--final for deletion.
