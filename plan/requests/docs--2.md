FROM: docs
TARGET FILE: tahoemap/vault.py
OWNER PACKAGE: vault
STATUS: open
ROUND: 4
ITEM: REVIEW-DATA-DOCS-316 (docs deletes `docs/review.md` in round 4); D3; VAULT-192; C8.3 (another owner's file)
CHANGE: `tahoemap/vault.py` names the deleted `docs/review.md` (lines 101, 881 and 5822 at the docs land: the review
  notes, the verification contract and the note text that points readers to it). With the review layer removed by
  vault in round 6 (D3), drop these mentions with the code that reads `OUT/review`; no vault text names
  `docs/review.md`, `tahoemap/review` or `tahoe review`.
TEST: `grep -n "docs/review.md\|tahoe review" tahoemap/vault.py` returns nothing; `test_contract.deleted` has no LEGACY
  hit of the review layer once vault has landed.
ANSWER:
