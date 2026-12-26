# Notes: package space (round 4)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/space (branch obj/space, from finalized b103f489)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/space

## Log
- 2026-12-26 02:23 start; worktree created fresh from finalized (no branch, no bundle before). No open request
  addressed to space (grep 'OWNER PACKAGE: space' in plan/requests: none). Read brief and plan/spec/read/space.md in full.

## Status
- items done: none yet
- next: study landed code (tables.py / schema_parts/tables.py / tables_legacy.py patterns, core outputs, contract
  APIs), e1e107c embed.py / relations.py / graph.py; then implement embed, relations, graph, schema part, flags.
- 02:40 schema part (tahoemap/schema_parts/space.py), flags part (data/flags/space.json; npy inputs with ':value' /
  ':mask'), space_legacy.py, docs/flags/space.md committed (6b25920b). embed.py converted (VERSION 6) and runs on
  the seed-0 fixture (W/out0): k 32, fit 945/1208 tokens, 102/283 dd, 1836/5094 contexts; TAHOEMAP_TEST_CHUNKS=min
  run bit-identical on every embed array and table (W/out_min). Decisions: relations MAD scale = core Param
  MAD_SCALE (tlib.MAD_TO_SD; a second Param of the same name is refused by schema); embed writes a provisional
  embed/info.json {"k"} after S2 so the axis 'dim' (dims_of K) checks the arrays; refit twin fits full only (the
  with_broad refit has no output).
- W/out0_tables: hard-link copy of the run up to tables (base for stage reruns).
- 02:53 relations.py (VERSION 6) and graph.py (VERSION 8) converted and run on W/out0: relations 120,800 rows,
  74,447 pairs, code 2 on 38,586 rows, rank_ba brute force on 500 rows 0 mismatches; graph 11,273 edges, 58
  communities, 48 modules (12 split), 1,175 tokens in modules. Decision: nodes.node_col = -1 for a token without a
  vector (schema has no nullable int32). Next: surface part, test_relations_rules, synth plants, retire file, doc,
  acceptance.
- 03:12 surface part (G7-G10, P3, P6, L7), retire file (9 entries, all match blocks.tsv), synth plants
  (identical_tokens: 2 added tokens = binomial 0.8 thinning of HDAC_UP[0]; balanced_arms: 12 added tokens, 3 inert
  drugs [Retinoic acid, XRK3F2, vincristine], per-(drug, line) signs; truth keys of every planted set) committed.
  On W/data1 -> W/out1 (with plants): balanced module exactly 6/6 tokens, identical pair shares node and module.
  Pair flag now always sparse (CS6). Next: tests/test_relations_rules.py, doc, acceptance.
- Known: zero-read tokens get finite non-constant DDL_z from tensor (core writes values "as computed", 10-core
  1358), so they get vectors; the every_token check's "zero-read tokens are zero vectors" clause cannot hold.
