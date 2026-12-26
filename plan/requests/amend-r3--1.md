FROM: amend-r3
TARGET FILE: tests/test_invariance.py (`surface_compare`: the names of the planted entities in the variant)
OWNER PACKAGE: harness
STATUS: applied in amend-r3
ROUND: 3 (amendment step after round 3)
ITEM: 80-harness-docs 1.4 (Planted: entities by base identity), request surfaces-base--1 (blocks dossier:<v>,
  lookups:<v>); found by the TEST of request amend-r2--2 (`--dossier --variants R,N,K`)
CHANGE: `TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/test_invariance.py --to tensor --dossier --variants R,N,K --force-run`
  (amend-r3, seed 0): variant R and block dossier:R PASS (706 commands, 0 differ); block dossier:N FAIL: 706 commands,
  56 differ, every one "exit 0 / 1" with "no drug matches '5-Azacytidine'" (35 drug, 3 dd, 18 line dossiers; the 649
  gene dossiers ran). `planted_entities(data)` gives base identities, and `surface_compare` names them in the variant
  with `H.Planted(vdata, vout)`; for N, K, P and D relabel_synthetic rewrites the variant's truth in variant labels
  (`labels_of` 'variant'), so that Planted maps nothing (`mapping` False) and the variant's commands get the base
  names, which the variant output does not hold (for P also the base token ids). The tool asks for an entity the
  variant does not have; the outputs are not compared. Change: name the variant's entities through its
  relabel_map.json whatever its truth's `labels_of` (`pv.mapping = pv.relabel is not None`), as
  `test_harness._variant_identity` does for K and P.
TEST: `python3 tests/test_invariance.py --to tensor --dossier --variants R,N,K --force-run`: blocks dossier:R,
  dossier:N, dossier:K PASS.
ANSWER: Filed by this step and applied in it (owner landed), as written: `tests/test_invariance.py`
  `surface_compare` sets `pv.mapping = pv.relabel is not None`, so the variant's dossier and look-up commands name
  the planted base identities through the variant's relabel_map.json also where its truth is in variant labels (N,
  K, P, D). `test_invariance.py --to tensor --dossier --variants R,N,K --force-run` (seed 0): 6 of 6 PASS;
  dossier:R, dossier:N, dossier:K 706 commands each, 0 differ (before: dossier:N 56 of 706 differ, exit 0 / 1).
