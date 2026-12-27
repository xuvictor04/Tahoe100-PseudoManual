FROM: vault
TARGET FILE: tests/test_surfaces_rules.py
OWNER PACKAGE: surfaces-base
STATUS: open
ROUND: 6
ITEM: 70-surfaces 2.6 (the review remainder stays importable until vault deletes it in round 6), contract 1.10
CHANGE: `review_remainder_imports` imports tahoemap.review, tahoemap.review.tools and tahoemap.review.verify;
  vault deletes the three files in round 6 (REVIEW-DATA-DOCS-01, -10, -15, VAULT-03), so the import raises once vault
  has landed. Requested: when "vault" is in schema.landed_packages(), the check passes when tahoemap/review/ is absent
  (a folder holding only __pycache__ counts as absent, contract 1.10) and `test_contract.imports_resolve` lists no
  hit under tahoemap/review/; before that, as now.
TEST: `python3 tests/test_surfaces_rules.py --only review_remainder_imports` PASS on obj/vault (and after its land).
ANSWER:
