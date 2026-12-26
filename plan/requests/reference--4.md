FROM: reference
TARGET FILE: tahoemap/schema.py (`dtype_of_series`, `_dtype_ok`; used by `validate_frame` and
  `test_contract::schema_complete`)
OWNER PACKAGE: contract
STATUS: open
ROUND: 3
ITEM: contract 5.1 (`Col.dtype` "list<int32>"), 5.2, 11 (`schema_complete`); 50-reference-xref 2.5 (list columns
  `cols`, `cols_matched_by`, `cols_a`, `cols_b`, `target_cols`), VALIDATE-REFERENCE-136 (a failed or offline source
  writes its tables empty with their schema)
CHANGE: a table with no rows read back from Parquet has object columns without any value, and `dtype_of_series`
  returns "string" for such a column, so a declared `list<...>` column of an empty table fails both
  `common.write_table` (SchemaError before the write) and `schema_complete` on the finished run ("column cols: dtype
  string, declared list<int32>"), although the Parquet file carries the declared Arrow type `list<int32>`. The
  offline fixture run (hgnc, reactome, hallmark, STRING and Compara offline) has six such columns:
  reference/compara_pairs.parquet cols_a, cols_b; gene_set_members.parquet cols, cols_matched_by;
  hgnc_symbols.parquet cols; string_proteins.parquet cols. Variant X (cache emptied of its records) adds three:
  gtf_genes.parquet cols, cols_by_name; chembl_drug_targets.parquet target_cols (`test_invariance.py --to reference
  --variants X`: "schema_complete: FAIL ... 9 problem(s)", every one of this form). Change: an object column with no non-null value has no
  element type: `dtype_of_series` returns "empty" for it (or `validate_frame` skips the dtype test of a column with
  no non-null value when the declared dtype is string, json or list<...>), and `_dtype_ok(want, "empty")` is True
  for those declared dtypes. (Reference writes such tables now through its own `_write`, which gives pyarrow the
  declared types; that work-around can then go.)
TEST: `python3 tests/test_contract.py --out <seed-0 fixture OUT>` -> `schema_complete` has no "dtype string, declared
  list<int32>" problem; `test_invariance.py --to reference --variants X`: schema_complete passes.
ANSWER:
