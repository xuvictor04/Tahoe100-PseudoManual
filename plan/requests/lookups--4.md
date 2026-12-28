FROM: lookups
TARGET FILE: tahoemap/cli.py (module docstring lines 7-9; option records `--lines`, `--top` of GLOBAL_OPTIONS)
OWNER PACKAGE: contract
STATUS: applied in amend-r7
ROUND: 7
ITEM: CORE-129, REVIEW-DATA-DOCS-216, -305, LOOKUPS-EXPLORER-73, 70-surfaces 5.1 ("help texts (cli.py:7-9, 115-122) state definitions
  only"), 5.3 (`--lines L1,...`: the per-line score for the given lines)
CHANGE: (1) cli.py lines 7-9 read "similar DRUG [DOSE]  the drug-doses nearest to one drug-dose" and "signature --up
  A,B [--down C,D] [--lines]  drug-doses ranked by their correlation with a gene signature (a null of random gene sets
  matched by expression level)": the score is not a correlation. Requested text: "similar NAME [CONC]  the drug-doses
  of embed/drug_similarity.parquet by stored rank (cos_pooled)" and "signature --up A,B [--down C,D] [--lines [L1,...]]
  drug-doses ranked by score = mean clipped z over the up tokens minus over the down tokens, p from 1,000
  expression-matched random sets". (2) `--lines`: today `action="store_true"` with help "signature: also the cell
  lines with the highest correlations (needs the tensor stage)". Requested: `nargs="?", const=True, default=False`,
  help "signature: also the score per line on tensor/DDL_z, first sig_lines_top drug-doses per line both ways (every
  line, or the lines of a comma list)". query.py already reads both forms (True: every line; a string: the lines
  named; `query._lines_wanted`). (3) `--top` help: "look-ups: rows of every list (default 15; similar 10; signature
  25); --top all (or 0) shows every row". (4) `main` calls the look-ups through `_legacy_call(query.main, a)`, which
  silences RuntimeWarning for the whole look-up (LOOKUPS-EXPLORER-73, R12: no process-wide filter; np.errstate at the
  named computations, NaN counts on the last line). Requested: call `query.main(a)` directly when
  `common.is_converted(query)` (query.py sets CONTRACT = "2.0.0"), as for the converted stages.
TEST: `python -m tahoemap signature --up A,B --lines L1,L2 --out <OUT>` prints the per-line sections of those two
  lines; `--lines` alone prints every line; `test_contract --static` (`cli`, `identifiers`) PASS; docs regenerate the
  options table (test_docs --regenerate).
ANSWER: applied in amend-r7 as written. tahoemap/cli.py: docstring lines 7-9 with the requested text
  (`similar NAME [CONC]` ... by stored rank (cos_pooled); `signature --up A,B [--down C,D] [--lines [L1,...]]`
  ... score = mean clipped z ..., p from 1,000 expression-matched random sets); `--lines` nargs='?', const=True,
  default=False, metavar 'L1,...', the requested help; `--top` help as requested; `main` calls `query.main(a)`
  directly when `common.is_converted(query)` (`_legacy_call` only for an unconverted query). TEST: on a seed-0
  fixture `signature --up MTAP,CDKN1A --lines A549,HCT116` prints the per-line sections of the two lines (all 10:
  5 drug-doses each way per line), a bare `--lines` every line (all 90 = 18 x 5); test_contract --static cli PASS;
  docs regenerated (options table; tests/test_docs.py shows 'off' for a False default).
