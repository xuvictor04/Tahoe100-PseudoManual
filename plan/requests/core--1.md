FROM: core
TARGET FILE: tahoemap/common.py (open_array, BlockWriter)
OWNER PACKAGE: contract
STATUS: applied (spec input)
ROUND: 2
ITEM: CORE-103, 10-core 11.2 (contract change folded into C3.1.6)
CHANGE: A block writer for arrays written in column or row blocks: `common.open_array(out, rel, shape, dtype,
  blocks=True)` yields a writer whose `w[index] = block` maps the `.tmp` file, writes the block, flushes and closes
  the map before returning (Windows-safe), and whose exit renames `.tmp` to the final name (removed on an exception).
  core uses it for every block-written output from round 2 (no `tlib._BlockArray`).
TEST: test_contract::signatures (open_array, BlockWriter); tests/test_windows.py `files`; core's own outputs.
ANSWER: Applied as spec input: C3.1.6 holds open_array(..., blocks=True) and BlockWriter (contract round 1).
