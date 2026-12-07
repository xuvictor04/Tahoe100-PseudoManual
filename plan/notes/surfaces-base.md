# Notes: package surfaces-base (round 2)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/surfaces-base (branch obj/surfaces-base, from finalized 9f9b7eb4)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/surfaces-base

## Status
- 2026-12-07 02:29 started; worktree created from finalized; spec read (brief, read/surfaces-base.md).
- No open requests addressed to surfaces-base.
- 02:30 baseline run_tests --seed 0 on the unchanged tree (W/rt0, log W/logs/rt0_baseline.log): 278 PASS, 2 FAIL,
  36 SKIP, 1 WARN, 12 LEGACY, 2 RETIRED. The 2 FAIL are test_contract::deleted and ::no_model_names, both on the
  review files this package deletes.
- 02:51 commit 0cd451bd (surfaces.py, schema part, surface_parts loader, review files deleted, retire entry,
  standing request); wip_save pushed.
- 02:57 tests/test_surfaces_rules.py written; first run on W/rt0 fixture in progress.

## Decisions
- Legacy G3/G4 read the atlas/effects arrays (every drug-dose with z > 0 / z < 0, label-free, complete) instead of
  tables/drug_effects (rows stored only for abs(z) >= 3 or q < 0.10); the drug_effects columns n_lines_*, n_wells,
  lfc_vs_dmso are joined where stored, and the note says so.
- Legacy entity keys: before core converts, the keys come from atlas/effects/genes.csv, drugdose.csv, lines.csv
  (row = col / dd / line); drug_rank = position in the sorted drug labels (legacy only; core's keys replace it).
- Absent arrays (DD_z_unscaled, DD_lfc_W0, DD_call...) are named in the section note, not printed as empty columns.
  One q form per output: log10_q (converted) with a q text column (R8), or the stored float32 q (legacy).
- Lists whose N is "finite values" (G10, P3, L2, L3) hold the finite rows; the NaN count is on the k-of-N line.
- comparisons_view is imported with importlib inside comparisons_section (R18 behaviour); a `from . import
  comparisons_view` of a module that does not exist yet is a FAIL of test_contract.imports_resolve.
- Cross-reference blocks: `## <title>`, `Cross-reference: <path> (<n> fields)`, table with `Xref <col>` headers,
  then the k-of-N line.
- --json: {"entity": ..., "sections": [...]} (to_json(sections, head=...)); numbers as stored, NaN null, inf "inf".
- main raises SystemExit(1 / 2) for none / several matches (cli's __main__ ignores main's return value).
- Request surfaces-base--2 (contract, tests/test_contract.py): imports_resolve must give LEGACY for
  tahoemap/review/tools.py:701 and RETIRED for tests/test_windows.py:495 (contract 7.2); today both are FAIL.

## Done (item ids)
- 70-surfaces 1.1 API, 1.2 dispatch (surface_parts.section), 2.1 command, 2.2 G1-G10 X1-X4 X11 C, 2.3 D1 D2 P1-P7
  X5-X7 X10 C, 2.4 L1-L7 X8-X10 C, 2.5 (no writes, maps closed, console replace count), 2.6 deletions.
- 12.1 schema part (OPTIONS --json, PARAMS dossier_n_* / summary_n_*, XREF_USES), 12.3 standing request.
- 10 retire entry test_windows::signals.

## Commands that pass (TAHOEMAP_TEST_MEMORY_GB=6)
- python -m tahoemap dossier gene col:434 / drug Bortezomib / dd Bortezomib 5 / line A549 --out W/rt0/out_seed0:
  exit 0; --json exit 0; unknown name exit 1.

## Left
- test_surfaces_rules run; run_tests --seed 0; test_contract --static; invariance --dossier; inert; delivery.
