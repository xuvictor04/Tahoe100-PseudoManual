FROM: core
TARGET FILE: tahoemap/common.py (dims_for_plan) and tahoemap/cli.py (preflight_report)
OWNER PACKAGE: contract
STATUS: applied in amend-r2
ROUND: 2
ITEM: C2.8 (preflight dims), FEASIBILITY-5; 10-core 2.4, 3.14, 4.4
CHANGE: With build, effects and tensor converted, the preflight of a run on a fresh OUT uses common.REAL_DIMS
  (nothing to count yet) and asks for 130.8 GB of disk (R, R_W0 and the DDL tensors at full width), so every
  synthetic run (`run_tests.py`, test_invariance, test_inert, test_contract's fixture run, test_scale) stops before
  the first stage on a machine with less free disk (24 GB here), although the run needs 0.25 GB. Change: in
  dims_for_plan, after dims_of and dims_from_build, estimate the dims from the data folder before falling back to
  REAL_DIMS: G = max token_id + 1 of the gene metadata (file_index or a fresh tlib.discover of --data), N = rows of
  the sample metadata, P = distinct plates, DR = distinct drugs, D and VP from (drug, drugname_drugconc) and
  (plate, drugname_drugconc), L = rows of the cell-line metadata + 1, NP = N x L (an upper bound); REAL_DIMS only
  when the data folder holds no metadata. Alternatively run the preflight again before each converted stage with
  dims_for_plan(out) read then (the build's sample_map.csv then gives the dims of effects and tensor) and keep the
  first preflight for the build alone.
TEST: `python3 tests/run_tests.py --seed 0` passes the preflight on a machine with 24 GB free; `python3 -m tahoemap
  run --data <full Tahoe> --out <empty>` still refuses with < 131 GB free.
ANSWER: amend-r2 (contract): applied as the first alternative. New `common.dims_from_data(data, out=None)` estimates the
  dims from the metadata of the data folder without writing anything (the build's own `atlas/file_index.json` when it
  was made from that folder, else the tables of `<data>/metadata/*.parquet` classified by `tlib.classify_columns`, else
  every parquet file of the folder outside OUT): G = max token_id + 1 of the gene metadata, N = sample rows, P plates,
  DR drugs, D = (drug, dose) and VP = (plate, dose) with the dose the first parsed (conc, unit) of drugname_drugconc
  (`tlib.parse_conc_pairs`; a well without a number counts once per plate, as effects groups it), L = distinct
  cell-line ids (Cell_ID_Cellosaur) + 1 and NP = N x L. One deviation, same effect: L counts distinct line ids, not
  rows, because Tahoe's cell-line metadata has one row per driver mutation (seed 0: 234 rows for 18 lines).
  `common.dims_for_plan(out, data=None)` uses it after dims_of and dims_from_build, REAL_DIMS only when the folder holds
  no gene or sample metadata; `cli.preflight_report` passes `a.data_in` (else `a.data`). Seed 0: dims_from_data gives
  G 1205, N 672, L 19, D 283, DR 95, P 7, NP 12768, VP 20 in 0.03 s (D and VP equal effects' dims). Negative control:
  a metadata-only folder at real size (62,713 tokens, 1,344 samples, 14 plates, 380 drugs, 50 lines) gives D 1,138 and
  `python3 -m tahoemap run` refuses: "the run needs 133.26 GB of extra disk at its peak (stage tensor ...); 14.08 GB
  are free". Checks: plan/deliveries/amendments.md (amend-r2).
