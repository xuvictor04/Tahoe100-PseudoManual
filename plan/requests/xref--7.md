FROM: xref
TARGET FILE: tests/test_relations_rules.py (`maps_differ`, `balanced_arms`) and/or tests/synth_plants/space.py
OWNER PACKAGE: space
STATUS: withdrawn by xref (review XR-6: the xref plant was changed; both checks PASS with it)
ROUND: 5
ITEM: contract 9 item 2 (`run_tests.py --seed 0`: no FAIL), 4.2 of 80-harness-docs (plug-ins of every package share
  one fixture); 50-reference-xref 12.3 (the three xref plants)
CHANGE: two planted checks of space sit at the edge of their bounds on the shared fixture, and any extra planted
  signal of another package moves them across. `maps_differ` asks nodal mixing >= 0.5 for HDAC_UP/HDAC_DOWN; the
  measured value is 0.51 on the fixture without xref plants. With the xref plants (obj/xref
  `tests/synth_plants/xref.py`; `make_synthetic_tahoe.py --seed 0`, pipeline `--to graph` with the base options,
  then `test_relations_rules.py --only maps_differ,balanced_arms`):
  - target_class only (1 token x 8 at 3 drug-doses, the bracket relabel kept): HDAC nodal 0.52, PASS; balanced
    module 6/6, PASS;
  - cc_shift + target_class (S and G2M list tokens x 3 at 3 drug-doses): HDAC 0.52, PASS; 6/6, PASS;
  - bracket_pair + target_class (130 + 130 tokens x 8 at two 5 uM drug-doses; the flag rule needs 100 called tokens
    on each side): HDAC 0.4999 ("0.50"), FAIL; 6/6, PASS;
  - all three (run_tests seed 0, HEAD of obj/xref): HDAC 0.49 (COLOC 0.79, COLOC2 0.88), FAIL; the balanced module
    gains one unplanted token (SYNTH0820): n_plus 7, n_minus 6, FAIL.
  The added signal changes the embed fit set (955 -> 1,060 tokens; drug-doses 108 -> 107) and through it the maps
  and the community split; no xref plant edits a token or drug of the space plants (the xref plants take their drugs
  outside space's `_drugs` and their tokens among the SYNTH fillers no design list names). Change (space's choice;
  no bound is to be moved by this request): a planted signal with a margin that survives other packages' plants
  (for example a stronger HDAC_UP/HDAC_DOWN separation and balanced-arm module in `synth_plants/space.py`), or these
  two checks run on a fixture made with `--plants space` (the plug-in API allows it).
TEST: `python3 tests/run_tests.py --seed 0` on obj/xref (or finalized with the xref plants): both checks PASS.
ANSWER: withdrawn by xref in its fix step (review XR-6). The bracket_pair plant now reuses the cc_shift drug as the
  bracket base and lowers the same tokens (S and G2M list tokens and the 10 followers) to 1/8 of their counts at the
  relabelled drug's 5 uM wells, so it adds one active drug-dose and no new responsive token (embed fit set 971
  tokens; delivered plants 1,060; no xref plants 955). Seed 0 with every plug-in, `--to graph`, then
  `test_relations_rules.py --only maps_differ,balanced_arms`: maps_differ PASS (HDAC nodal 0.54), balanced_arms PASS
  (n_plus 6, n_minus 6, 12 members). No change to space's files is asked.
