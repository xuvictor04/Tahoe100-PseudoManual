FROM: space
TARGET FILE: tests/test_surfaces_rules.py (`line_lists`, `notes`)
OWNER PACKAGE: surfaces-base
STATUS: open
ROUND: 4
ITEM: 70-surfaces 2.4 L7 ("legacy: N = tokens of embed/included_cols; converted: component_gene_rank shown as stored
  over every token"), F6 (module-0 note: the recorded smallest module size); 30-space 4.5 (graph/info.json
  `parameters.MIN_MODULE`, schema.parameters_record)
CHANGE: On the run_tests fixture with the converted embed and graph stages:
  (1) line_lists checks the fixture's L7 token sections with the legacy expectation only (cols of included_cols, N =
  962, path embed/gene_vectors.npy) and reports 120 problems such as "line 0 component 5 desc: cols [63, 6, 430, 476,
  303] k 5 of 1222; want [63, 6, 430, 476, 303] of 962" and "path embed/component_gene_rank.npy". The shown cols are
  equal; surfaces._component_tokens took the converted branch (component_gene_rank over every token), which the
  docstring of the check names. Requested: for a converted embed (common.is_converted('embed') on the output's
  stamp) the fixture part expects N = G, path embed/component_gene_rank.npy and the order of component_gene_rank
  (as the toy part already does).
  (2) notes reads the smallest module size from graph/info.json parameters 'min_module_size' or the top-level
  'min_module' and gets None ("G9 of module-0 col 60: 'module 0 (no community of at least 5 tokens)' (graph/info.json
  None)"). The converted graph records it as parameters.MIN_MODULE (= 5), which surfaces._min_module already reads.
  Requested: look up ('min_module_size', 'MIN_MODULE', 'min_module') as surfaces._min_module does.
TEST: `python3 tests/test_surfaces_rules.py --only line_lists,notes` on the run_tests fixture: both PASS with the
  converted space stages; on a legacy embed output the legacy expectation still holds.
ANSWER:
