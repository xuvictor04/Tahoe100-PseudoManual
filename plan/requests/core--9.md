FROM: core
TARGET FILE: tahoemap/common.py (`dims_from_build`)
OWNER PACKAGE: contract
STATUS: applied in amend-r2
ROUND: 2
ITEM: contract 2.8 (preflight dims: `dims_of(out)`, else `dims_from_build(out)`, else `REAL_DIMS`); 10-core 2.3 /
  CORE-27 / CORE-29 (`atlas/sample_map.csv` columns: `conc_source`, `unit`, `n_conc_pairs`, `conc_pairs`; `conc` with
  the vehicle at 0.0 is written by effects, not by build)
CHANGE: `dims_from_build` takes the dose of a well from a `dose` or `conc` column of `atlas/sample_map.csv` and uses
  "" when neither exists. The build's `sample_map.csv` (10-core 2.3 item 4) has neither column: the parsed
  concentration is `conc_source` (with `unit`). So every well gets dose "", D becomes the number of drugs and VP the
  number of plates. Measured at 62,713 tokens (seed-0 synthetic data with extra tokens, build then effects on one OUT):
  `dims_from_build` gives D 95 and VP 7, the effects info.json gives D 283 and VP 20; the preflight of the effects
  stage then plans 1.87 GB of outputs, and effects wrote 2.75 GB (`need()` at the true dims: 2.78 GB). Every run that
  starts at effects or later on an OUT with a build but no effects info.json (`--from effects`, a resumed run) plans
  the (D, G) arrays of effects and tensor at a third of their size.
  Change: read the dose from `conc_source` (with `unit` when present) when the file has neither `dose` nor `conc`,
  e.g. `dose = sm["dose"] if "dose" in sm else sm["conc"] if "conc" in sm else (sm["conc_source"] + " " +
  sm.get("unit", ""))`. On the seed-0 fixture and on the 62,713-token data this gives D 283 and VP 20, equal to
  effects' `dims`. (A vehicle with several parsed concentrations counts once per value, an over-estimate of a few
  rows, which is the safe side for a plan.)
TEST: build the seed-0 fixture into a fresh OUT (`python -m tahoemap build ...`), then
  `common.dims_from_build(OUT)` equals `common.dims_of(OUT)` after `python -m tahoemap effects ...` in every field
  but K (D 283, VP 20 on seed 0).
ANSWER: amend-r2 (contract): applied. `common.dims_from_build` takes the dose of a well from `dose`, else `conc`, else the
  build's `conc_source` with its `unit` (`_dose_key`); a well whose `conc_source` is empty counts once per plate (effects
  groups NaN-conc wells by plate; without this such wells of several plates would count once: a small improvement with
  the same effect). Check: build of seed 0 into a fresh OUT, then `dims_from_build(OUT)` against `dims_of(OUT)` after
  effects (numbers in plan/deliveries/amendments.md, amend-r2).
