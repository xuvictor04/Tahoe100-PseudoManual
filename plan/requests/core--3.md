FROM: core
TARGET FILE: tahoemap/common.py (dims_for_plan) and tahoemap/cli.py (preflight_report)
OWNER PACKAGE: contract
STATUS: open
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
ANSWER:
