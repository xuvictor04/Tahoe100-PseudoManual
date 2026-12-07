# Amendments (contract 8.1 step 8)

## amend-r1 (after round 1; landed packages: contract, harness)

Branch `obj/amend-r1` from `finalized` ff5ed461; worktree checks on synthetic data seed 0 with
`TAHOEMAP_TEST_MEMORY_GB=6`.

### Requests

| Request | Owner | Status | Change |
|---|---|---|---|
| `plan/requests/harness--1.md` | contract | applied in amend-r1 | `tests/retire/contract.txt`: the entry `test_windows::files` (replacement `test_contract::in_use_text`, until `-`, CORE-11) deleted; the harness rewrote the block's FileInUse line in its land repair 1, so the block runs again. 2 entries remain (`checks::stage order ...`, `test_export::basic`). `plan/deliveries/contract.md` retire table: the row notes the deletion. |
| `plan/requests/contract--final.md` | contract | open (deferred) | Standing final request (contract 8.3: STATUS open until round 9); its own text sets it for the round-9 amendment step, once every reader of the deprecated names and legacy units has converted (13 legacy modules still read them). Not applied, not rejected. |
| `plan/requests/harness--final.md` | harness | open (deferred) | Standing final request (contract 8.3: open until round 9); it waits for the legacy truth readers (validate, vault, checks.py, the direction blocks) to go. Not applied, not rejected. |

Requests not counted: `contract--1` (rejected earlier; owner plan tooling, not a package), `contract--2`, `contract--3`
(applied by the harness in its land repair 1).

Precondition of harness--1 (before the change, `finalized` ff5ed461): `python3 tests/test_windows.py`: 43 checks,
43 passed, 0 failed; `test_windows::files` PASS (5 lines).

### Checks (worktree, after the change)

Files changed by the amendment: `tests/retire/contract.txt` (contract), `plan/requests/harness--1.md`,
`plan/deliveries/contract.md`, this file. Landed package whose files changed: contract.

| Command | Result |
|---|---|
| `python3 tests/test_contract.py --static` | 29 checks: PASS 20, LEGACY 9, 0 FAIL; `retire_entries` PASS (0 problems; 2 entries) |
| `python3 tests/test_contract.py` (fresh fixture run, seed 0) | 43 checks: PASS 23, SKIP 6, LEGACY 14, 0 FAIL (107 s); SKIP: twins, keys:output, xref_writes, numeric_beside_xref, lists_off_on:with_suite_lists, explorer_paths (stages of packages not landed); `in_use_text` PASS |
| `python3 tests/run_tests.py --seed 0` | 279 PASS, 0 FAIL, 35 SKIP, 1 WARN, 14 LEGACY, 2 RETIRED, 0 RETIRED_PENDING, exit 0, summary printed (harness land: 278 PASS, 3 RETIRED; `test_windows::files` moves from RETIRED to PASS). RETIRED: `checks::stage order ...` and `test_export::basic` (test_contract::stage_order PASS). `test_contract::in_use_text` PASS; `test_harness::retire_entries` PASS (tests/retire: 2 entries, 0 problems) |
| `python3 tests/run_tests.py --seed 0 --reuse --only "test_windows::*"` (the request's TEST) | 13 PASS, 0 FAIL, 1 SKIP (`real_os`, platform), 0 RETIRED; `test_windows::files` PASS |
| `python3 tests/test_invariance.py --to explorer --seed 0` | 9 SKIP (R, N, K, P, D, S, X, chunks:min, chunks:7): no converted stage up to explorer (HD-C10, round 1) |
| `python3 tests/test_inert.py --to explorer --seed 0` | 4 SKIP (blank, random:1, extreme, min_cells): no flag unit |
| line length and model names (`test_contract::line_length`, `no_model_names`) | LEGACY only: 3 line-length hits and 19 model-name hits, all in legacy files of packages not landed (README.md, docs/*, tahoemap/review/*, atlas_core, html_map, tools/port_from_old.py), unchanged by this step; added lines of the amendment: 0 model-name hits, no Python file changed |
| docs regeneration (8.5 step 5) | not run: docs has not landed |

### Land (from the main checkout, `finalized` def155f4 + `git merge --squash obj/amend-r1`)

`py_compile` of the 70 tracked Python files outside `plan/`: OK. `test_contract.py --static`: 29 checks, PASS 20,
LEGACY 9, 0 FAIL (`retire_entries` 2 entries, 0 problems). `run_tests.py --seed 0`: 279 PASS, 0 FAIL, 35 SKIP,
1 WARN, 14 LEGACY, 2 RETIRED, 0 RETIRED_PENDING, exit 0 (352 s; `test_windows::files` PASS,
`test_contract::in_use_text` PASS). `test_contract.py` (fresh fixture run): 43 checks, PASS 23, SKIP 6, LEGACY 14,
0 FAIL. `test_windows.py`: 43 checks, 43 passed. `test_invariance.py --to explorer --seed 0`: 9 SKIP;
`test_inert.py --to explorer --seed 0`: 4 SKIP (round 1: no converted stage). `plan/wip/amend-r1.bundle` deleted.
