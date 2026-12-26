FROM: space
TARGET FILE: tests/test_contract.py (`check_unit_file`, used by `schema_complete` and test_scale's d5_tokens block)
OWNER PACKAGE: contract
STATUS: applied in amend-r4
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
ANSWER: amend-r4 (as written): tests/test_contract.py `parquet_problems` checks a parquet file by record batch (`ParquetFile.iter_batches`, PARQUET_BATCH_ROWS 65,536): each batch converted as pandas reads the file, dtypes per batch combined by `combine_dtypes` (an all-null batch says nothing; int batches with a float64 batch read as float64, as the whole file would; a string batch with another type reads as mixed), null counts per batch, the declared order checked inside each batch and against the last row of the previous one, the row count from the metadata; the messages come from the new `schema.validate_columns` (tahoemap/schema.py; validate_frame calls it, its messages unchanged). CSV and TSV files are read whole as before. New static check `parquet_batches`: 11 toy parquet files (9 with a planted problem: order across a batch boundary, NaN before a value in a descending column, an int column with nulls in one batch, a string column null only in the last batch, a float column declared int, an undeclared column, a wrong row count, ...) read at batch sizes 1, 2, 3, 5 and the default give the problems of the whole-frame rule (55 reads, 0 differences); with the dtype combination reduced to the first batch, or without the carried last row, it FAILs (4 each). TEST: `ulimit -v 8000000; python3 tests/test_scale.py --stages embed,relations,graph --genes 62713 --memory-gb 6` (TAHOEMAP_TEST_MEMORY_GB=6, SVD_ITER 24): 5 PASS, 0 FAIL in 155.7 min; d5_tokens PASS (61,511 added tokens; schema_complete PASS 0 problems, 370 files, 370 checked against FileSpecs, 8 converted stages; 200 zero-read tokens, 0 without no_reads_in_source); report.json written. schema_complete on the run_tests fixture: the same 1520 problems as before, all under the leftover explorer.tmp/ (0 problems outside it); the 112 parquet files of the fixture that a FileSpec declares give 0 problems both whole and by batch (batch sizes 65,536, 1,000, 7, and 1 for files under 200 kB).
