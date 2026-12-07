FROM: core
TARGET FILE: tahoemap/schema_parts/contract.py (`STAMP`, FileSpec `stages/*.json`; the key table
  `atlas/effects/keys/genes.parquet`)
OWNER PACKAGE: contract
STATUS: applied in amend-r2
ROUND: 2
ITEM: contract 2.5 (stamps), 5.6 (json: leaves flattened to dotted paths, list positions are segments, "*" = one
  whole segment); 80-harness-docs 2.6 (`test_harness::compare_memory`: the seed-0 OUT against itself, ok() True)
CHANGE: With core's stages converted, `compare_outputs OUT OUT --mode same` on the seed-0 OUT reports EXTRA (JSON
  key not declared) for stamp leaves that `STAMP` does not match, so ok() is False and `test_harness::compare_memory`
  FAILs ("seed-0 OUT out: exit 1, ok() False, ... 'EXTRA': 55"; after core's own JSON FileSpecs were completed,
  only these stamp leaves remain):
  - `stages/effects.json:info.dims.G` (.N, .L, .D, .DR, .P, .NP, .VP, .K) and `stages/tensor.json:info.n_clipped.r`
    (.ddl): the stage's record holds nested objects, and `info.*` matches one segment only;
  - `stages/effects.json:vehicle.matched.0`, `stages/tensor.json:vehicle.matched.0`: `vehicle.matched` is a list,
    its leaves are `vehicle.matched.<i>`;
  - `stages/build.json:vehicle` (null: the build has no vehicle rule) and `stages/build.json:inputs` ({}: no input
    stage).
  Change: add `Col("info.*.*", "json", "statistic", "a value of a nested record the stage returned", nullable=True)`,
  `Col("vehicle.matched.*", "string", "label", "one drug label the vehicle rule matches", entity="drug",
  label_field="drug")`, `Col("vehicle", "json", "option_record", "null for a stage without a vehicle rule",
  nullable=True, option="vehicle")` and `Col("inputs", "json", "statistic", "{} for a stage without input stages",
  nullable=True)`.
  Two more, found by `test_invariance.py --to tensor` (stand-in run):
  - `stages/build.json:info.data` is the data folder the build read (e1e107c stamped the whole build_info.json; cli's
    stale reason for a partial build and export's PUBLISH.md read it). It differs between any two runs on different
    folders, so it is DIFF in every variant under `info.*` (statistic). Add `Col("info.data", "string", "run_fact",
    "the data folder the build read (build stamp only)", nullable=True)`.
  - `atlas/effects/keys/genes.parquet` `symbol` and `ensembl_id`: a token with several gene metadata rows (CORE-60;
    planted `duplicate_gene_row`) holds the distinct values ';'-joined in code-point order. That order depends on the
    labels, so after relabelling the mapped list comes in another order, and the cells are not even mapped (no
    `key_list`): DIFF in R, N, K ("'SYNTH0955;SYNTH0955B' vs 'G_000153;G_000229'"). Declare both with
    `key_list=";"` and `multiset=True`, as core declares `symbol` / `ensembl_id` of `atlas/effects/genes.parquet`.
  - `stages/build.json:info.n_files`, `info.n_files_expected` count expression files, which depend on the source
    layout (variant S: "info.n_files: 39 vs 58"). Core declares them run facts in `info.json` (`build.n_files`,
    `build.n_files_expected`); declare `Col("info.n_files", "int64", "run_fact", ...)` and
    `Col("info.n_files_expected", "int64", "run_fact", ...)` in `STAMP` the same way.
TEST: `python3 tests/compare_outputs.py OUT OUT --mode same` on the seed-0 OUT: EXTRA 0, ok() True;
  `test_harness::compare_memory` PASS; `test_invariance.py --to tensor`: no DIFF in `stages/build.json` or
  `atlas/effects/keys/genes.parquet` (with request `core--8` applied for the multiset mapping).
ANSWER: amend-r2 (contract): applied as written in tahoemap/schema_parts/contract.py. `STAMP` declares `info.*.*`
  (statistic), `info.data`, `info.n_files`, `info.n_files_expected` (run facts; build stamp only),
  `vehicle.matched.*` (label, entity drug, label_field drug), `vehicle` (option_record, null for a stage without a
  vehicle rule) and `inputs` (statistic, {} for a stage without input stages); the exact names win over `info.*` in
  compare_outputs' `_json_col` (fewest wildcard segments). The key table `atlas/effects/keys/genes.parquet` declares
  `symbol` and `ensembl_id` with `key_list=";"` and `multiset=True` (definitions name the ';'-joined distinct values of
  a token with several metadata rows). Checks (compare_outputs OUT OUT --mode same on the seed-0 OUT,
  test_harness::compare_memory, test_invariance --to tensor) in plan/deliveries/amendments.md (amend-r2).
