FROM: lookups
TARGET FILE: tests/compare_outputs.py (`compare_text`, `_tie_rows`); tests/test_invariance.py (`surface_compare`),
  tests/test_inert.py (`surface_compare_inert`: the same keyword)
OWNER PACKAGE: harness
STATUS: applied in amend-r7
ROUND: 7
ITEM: contract 5.6.3 (flags computed from cross-references: XREF_LABEL in R and X, RULE in N and K; requests
  reference--5, xref--4 for files), 5.6.2 step 6 / 5.5 (tie groups relax only their order columns), 5.6.4 (text
  files), 70-surfaces 8.2 (lookups: every look-up on the base and the variants, text compared labels_mapped; the
  dossier the same)
CHANGE: measured with the harness's own `surface_compare` / `compare_text` on the amend-r6 invariance outputs
  (finalized f86fda9f stage code; tool W/tools/one_cmp.py of obj/lookups), one look-up per kind: P, D, S, chunks give
  SAME / OPTION except as in (3); R, N, K, X differ only in (1) and (2), and P only in (3). The dossier texts have the
  same three cases.
  (1) The `Flags` column of a numeric table and the `Flags:` legend lines hold the ids of every flag at the row,
  flags computed from cross-references included (e.g. `dd_gene_cc_share_le_lfc_left_ge`, source `xref:effects`: the
  published S / G2M lists matched by symbol). In R, N, K, X those ids differ with the labels, and compare_text cuts
  Flags columns and lines only in inert modes, so the text gives DIFF. Requested: in invariance mode, variants R, X,
  N, K, for md / txt texts, remove the ids of registry flags whose `source` starts with "xref:" or "suite_list:" from
  every cell of a column headed `Flags` (or `Flags <name>`) and from every line starting `Flags:` (a legend line of
  such an id as a whole) in both texts before the line comparison, and report each text whose removed ids differ as
  XREF_LABEL (R, X) or RULE (N, K; rule = the ids), as `_xref_flag_scope` does for files.
  (2) `surface_compare` calls `compare_text` without `text_label_rules`, so a cross-reference span that differs in N
  or K is DIFF, never RULE (the look-ups mark every cross-reference line with `Cross-reference: ` and head xref columns
  `Xref`). Requested: pass `text_label_rules=tuple(sorted(xref_registry.label_rules()))` for the dossier and look-up
  texts (the vault notes declare the same rules in their FileSpecs).
  (3) A table of tokens holds `gene_key_tie_group` (the look-ups add it beside `col`), so `_tie_rows` compares each
  run of a tie group as a multiset with the `col` cells replaced; but a stored order value of the rows (for example
  `component_gene_rank` of embed, `member_order`, `rank`) follows col inside the group, so in P the members carry
  each other's ranks (line CVCL_0023: L7 component tokens of the zero-read group, `TRIM72 ... 1219` vs `... 1222`).
  Requested: inside a tie-group run, also replace the cells of the columns whose header is an order-role column of
  any FileSpec (role `order`; e.g. rank, rank_ba, member_order, component_gene_rank, component_line_rank) by the
  group marker, as for col (5.5: tie groups relax only their order columns).
  (4) `surface_compare` builds compare_text's Ctx with no OUT folders, so `Ctx.tie_labels` (request tables--4: the
  labels of tied tokens replaced by their group marker) maps nothing: lines of `comparisons_view.dossier_section`
  naming the two identical tokens of a tie group (`level of IDENTICAL_A with response of ...`) come in col order,
  which follows token_id inside the group, so P swaps them (44 gene look-ups). Requested: `compare_text(...,
  outs=(base_out, var_out))` (a new keyword) builds the Ctx with them, and `surface_compare` passes them.
  Measured (tool W/tools/classify.py of obj/lookups: the harness's `_text_units` with an OUT-aware Ctx, all label
  rules, and (1), (3) applied to the logged texts of the 745 look-up commands of every variant): R 685 differing
  commands, X 94, P 49 -> 0 differing after (1)-(4).
TEST: `python3 tests/test_invariance.py --lookups --variants R,N,K,P,X` (or the blocks lookups:<v> on kept outputs):
  PASS with XREF_LABEL / RULE counted; `test_harness` controls: an xref-source id in a Flags cell differs in R ->
  XREF_LABEL, in N -> RULE, a numeric-source id -> DIFF; a tie-group run whose rank cells are permuted in P -> SAME,
  a value cell permuted -> DIFF.
ANSWER: applied in amend-r7 as written (sources xref: and suite_list: in all four variants R, X, N, K, as
  requested). tests/compare_outputs.py: (1) `_cut_flag_ids` in `_text_units` (invariance, R/X/N/K, md/txt/console
  texts): the registry ids of those sources removed from every cell of a column headed `Flags` / `Flags <name>` and
  from `Flags:` lines (a legend line of such an id whole; a list line left empty goes); blank runs squeezed after a
  cut; unit `xref flag ids`: XREF_LABEL (R, X) or RULE (N, K; rule = the ids) when the removed ids differ, SAME
  otherwise; compare_text reads the registry's sources also without OUT folders. (2) test_invariance
  `surface_compare` passes `text_label_rules=tuple(sorted(xref_registry.label_rules()))`. (3) `_tie_rows(text,
  order_heads)`: inside a tie-group run the cells of order-role columns (`Ctx.order_heads`: FileSpec role `order`;
  a table column by name, an array by its stem: rank, rank_ba, mutual_rank, member_order, component_gene_rank,
  component_dd_rank, component_line_rank) are replaced by the group marker like col. (4) `compare_text(...,
  outs=(base_out, var_out))` builds a real-output Ctx; `surface_compare` and test_inert `surface_compare_inert` pass
  them. Controls 43-44 in tests/test_harness.py; docs/testing.md states the rules. TEST: see amendments.md
  (test_invariance --to map --lookups R, N, K, P, X).
