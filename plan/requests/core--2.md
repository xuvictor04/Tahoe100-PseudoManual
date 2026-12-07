FROM: core
TARGET FILE: tests/test_contract.py (check_unit_file, c_flags_in_outputs, c_identifiers_out)
OWNER PACKAGE: contract
STATUS: open
ROUND: 2
ITEM: C5.2 (schema_complete), C4.4 (flag ids in outputs), C7.2 (legacy units); 10-core 2.3, 3.11
CHANGE: Three output checks read back what the converted stages write and judge it by rules the writers cannot meet.
  (1) check_unit_file reads CSV / TSV with `pd.read_csv(..., keep_default_na=False)` and compares the dtypes with
  the FileSpec exactly. A CSV cannot carry int8 / int16 / int32 or float32 (pandas reads int64 / float64), a float
  column with NaN comes back as strings ('' kept), and a string column whose values look numeric ('0.5' doses) comes
  back as float64. On the core run of seed 0 this gives 35 int-width hits (sample_map.csv n_conc_pairs and slot,
  well_position_check.csv, group*_profiles.csv row, group*_barcodes.csv field, ...), 3 NaN-float hits
  (drugdose.csv replicate_r, cells_log2_best_higher_dose) and 3 numeric-string hits (dose of wells.csv,
  drugdose.csv, plate_scale.csv). Change: for csv / tsv read with
  `dtype={c.name: str for c in spec.columns if c.dtype == "string"}` and the default NaN handling for the other
  columns, and compare by family (any int* declared: int64 read; float32 / float64 declared: float64 read, or int64
  when the column holds integers only; bool declared: bool read). Parquet and npy stay exact.
  (2) c_flags_in_outputs splits a flag-id list on ';' without stripping: the legacy drugdose.csv `flags` column is
  joined by '; ' (10-core 3.11) and gives ' dd_...' ids. Change: `x.strip()` on every id.
  (3) c_identifiers_out reports the legacy units named in 10-core 3.11 (wells.csv / plate_scale.csv
  `unreliable_plate`, drugdose.csv `unreliable_plate_only`, info.json `unreliable_plates`, `pos_clean_z`) as FAIL,
  while c_identifiers_schema reports the same units as LEGACY by their 'legacy:' definition. Change: look up the
  unit's Col (schema.spec_for(rel) and the column or dotted key) and count it as legacy when its definition starts
  with 'legacy:', as the schema check does.
TEST: `python3 tests/test_contract.py --out <a run of build..tensor>` gives schema_complete PASS, flags_in_outputs
  PASS, identifiers:output LEGACY (5 legacy units) on the core outputs of seed 0.
ANSWER:
