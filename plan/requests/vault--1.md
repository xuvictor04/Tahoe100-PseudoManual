FROM: vault
TARGET FILE: tests/compare_outputs.py
OWNER PACKAGE: harness
STATUS: applied in amend-r6
ROUND: 6
ITEM: contract 5.6.2 steps 1, 3 and 6 for text kinds; 5.7 variants R, N, K, P; 70-surfaces 3.2, 3.4 (note titles
  from labels), R17 (tie-group notes)
CHANGE: three changes for the Markdown notes of stage vault (and the later surfaces that name files and rows by labels):
  (a) `_map_rel`: a placeholder value is looked up in every label-field map of its entity, the field of
      PLACEHOLDER_FIELD first (gene: symbol, ensembl_id; line: cell_line_id, cell_name, depmap_id, cellosaurus_id; drug
      and dd: drug; plate: plate_label), and a value that ends in a key suffix ' (col <n>)', ' (drug <n>)',
      ' (line <n>)' is mapped by the part before the suffix (common.unique_names adds it to every member of a title
      clash), and a value made of labels joined by ';' (a token with several symbols, the title of its gene note) is
      mapped part by part as norm_runs does for text (seen in R: vault/Genes/G00/SYNTH0955;SYNTH0955B.md). Today
      `vault/Cell lines/{line}.md` (title = cell_name, 70-surfaces 3.4) is looked up in the cell_line_id map only, so
      in R, N and K every line note is MISSING_BASE / MISSING_VARIANT.
  (b) text_rule labels_mapped, invariance mode: token ids are labels of the gene entity (variant P permutes them);
      the values of Markdown table columns headed `token_id` and of lines `token_id: <n>` (YAML frontmatter) are
      mapped through the token_id inverse map before the line compare (today P gives DIFF on every gene note line
      that prints the token id: frontmatter, the Token section, the gene indexes, the tie-group member tables).
  (c) text_rule labels_mapped: in a Markdown table with a column headed `gene_key_tie_group` (or
      `Xref gene_key_tie_group`), consecutive rows sharing one non-negative value of that column are compared as a
      multiset of rows after the mapping, with the cells of a `col` / `Xref col` column replaced by the tie group (the
      text form of 5.6.2 step 6: inside a gene_key tie group the col of each token follows token_id, which P
      permutes; the tie-group notes list every member and the member rows of X1, X2 and X3 this way); the same for
      the rows of the gene indexes whose note cell is a tie-group note `[[T<col>]]` (seen in P: Genes by col 1.md).
  (d) `_compare_canvas`: node and edge texts normalised like labels_mapped text (norm_runs: the parts of a run
      'L1;L2' of symbols sorted; tie labels), before the multiset compare (seen in N: vault/Modules/M28.canvas, the
      node of a token whose symbol is a ';'-joined run, mapped in another part order).
TEST: `python3 tests/test_invariance.py --to vault --variants R,N,K,P`: no MISSING_* unit for `vault/Cell lines/*.md`
  and no DIFF in `vault/Genes/**` lines holding token ids; test_harness negative controls for (a)-(c) on toy texts.
ANSWER: applied in amend-r6. tests/compare_outputs.py: (a) `_placeholder_value` / `_map_rel(ctx, mm, rel,
  side)`: a placeholder value is looked up in every label-field map of its entity (LABEL_FIELDS, PLACEHOLDER_FIELD
  first), a value ending in a key suffix ' (col|drug|line|dd|plate|module <n>)' by the part before it, a ';' run part
  by part; the parts of a ';' run are sorted on both sides (the key of the base file too). (b) `_map_token_ids`: in
  invariance mode, labels_mapped md text: the cells of table columns headed token_id (or 'Xref token_id') and the
  lines 'token_id: <n>' mapped through the token_id inverse map. (c) `_tie_rows`: consecutive table rows sharing one
  non-negative gene_key_tie_group value (or, in a table with a `note` column, one tie-group note [[T<col>]]) compared
  as a multiset, their col / 'Xref col' cells replaced by the group (both sides). (d) `_compare_canvas`: node and edge
  texts normalised as labels_mapped text (text_map, norm_runs, tie labels). tests/test_harness.py controls 38-41
  (`vault_text_controls`, 12 cases); with the compare_outputs of finalized 7 of them are wrong. docs/testing.md states
  the rules. Found by this step's invariance run R and fixed with it (owners vault and harness): an xref section with
  rows in one run and none in the other left empty '||' table lines and its count line outside the marks;
  `tahoemap/vault.py` `xref_lines` prints the count line as 'Cross-reference: <k of N>' and `_md_columns` removes a
  table whose every column is cut (control 42). Invariance to vault: plan/deliveries/amendments.md (amend-r6).
