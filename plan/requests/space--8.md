FROM: space
TARGET FILE: tests/test_contract.py (`check_unit_file`, used by `schema_complete` and test_scale's d5_tokens block)
OWNER PACKAGE: contract
STATUS: open
ROUND: 4
ITEM: contract 9 (scale: every converted stage at real width; the D5 block runs schema_complete on the scale output)
CHANGE: on the scale fixture (G 62,719, D 283, L 18; `test_scale --stages embed,relations,graph`) the d5_tokens block
  ran schema_complete on the whole output folder after the graph stage, and the test_scale process grew to 12.5 GB
  anonymous memory and was killed by the out-of-memory killer (no d5 result, no report.json). check_unit_file reads
  each parquet file whole with `pd.read_parquet(p)` (tables/gene_dd.parquet: 17.7M rows; relations/
  gene_relations.parquet: 6.27M rows with text columns) and then sorts the frame for the order check. Requested: check
  parquet files by row group or record batch (`pyarrow.parquet.ParquetFile(p).iter_batches(...)`): dtypes from the
  schema, nullability and value rules per batch, the row count from the metadata, and the declared order by comparing
  each batch with the last key of the previous one, so the memory of the check is one batch, not the file.
TEST: `ulimit -v 8000000; python3 tests/test_scale.py --stages embed,relations,graph --genes 62713` ends with a
  d5_tokens result and report.json; test_contract::schema_complete on the run_tests fixture gives the same problems
  as now.
ANSWER:
