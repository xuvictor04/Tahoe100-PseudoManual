FROM: comparisons
TARGET FILE: tahoemap/cli.py (HARDLINK_DIRS)
OWNER PACKAGE: contract
STATUS: applied (spec input; contract 3.6)
ROUND: 5
ITEM: CORE-125
CHANGE: cli.HARDLINK_DIRS derived from the folders of the numeric stages in common.active_stages() (comparisons once
  tahoemap/comparisons.py exists and replaces direction, direction before); no data-folder argument for comparisons.
TEST: python3 -c "from tahoemap import cli; print(cli.HARDLINK_DIRS)" names comparisons on a checkout with
  tahoemap/comparisons.py (checked in obj/comparisons).
ANSWER: applied in the contract (3.6) before round 5; nothing left for the owner.
