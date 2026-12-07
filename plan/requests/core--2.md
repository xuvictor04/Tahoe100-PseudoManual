FROM: core
TARGET FILE: tests/test_contract.py (check_unit_file, c_flags_in_outputs, c_identifiers_out)
OWNER PACKAGE: contract
STATUS: applied in amend-r2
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
ANSWER: amend-r2 (contract): applied in tests/test_contract.py. (1) `check_unit_file` reads CSV / TSV with
  `read_text_table` (columns declared "string" as text with '' kept; the other columns with pandas' default missing
  values) and compares dtypes by family (`text_dtype_ok`: any int declared reads as int64, float32 / float64 as float64
  or int64 for integer-only columns, bool as bool, a column without a value shows no dtype in text); parquet and npy
  stay exact. (2) `c_flags_in_outputs` strips every id (`'; '`-joined legacy lists) and reads CSV flag columns as text.
  Two additions with the same aim, found on the fixture: a flag-role column with `label_field` set holds labels, not
  flag ids (contract 5.3; legacy `failed_wells.csv` sample / plate / drug), so it is not read as ids; and a value of a
  legacy unit (definition starting 'legacy:') that is not a registry id is a LEGACY hit, not a FAIL (`failed_wells.csv`
  `well` holds well names: "D5"). (3) `c_identifiers_out` looks up the unit's Col (`schema.spec_for(rel)`, the column,
  or the JSON key with the fewest '*' segments, new `_json_unit_col` / `_legacy_unit`) and counts a hit as LEGACY when
  the definition starts with 'legacy:', as `c_identifiers_schema` does. On the seed-0 fixture OUT (build .. map; the
  explorer stage stops on request core--4): schema_complete 0 problems outside `explorer.tmp/` (the old check: 41, 34
  int widths, 4 NaN floats, 3 numeric texts); flags_in_outputs LEGACY (105 ids found, 0 unknown outside legacy units);
  identifiers:output LEGACY (the 6 legacy units of core, `stages/direction.json` of the legacy direction stage).
