FROM: explorer-data
TARGET FILE: tests/test_harness.py (`compare_memory`, case (3): the seed-0 OUT against itself)
OWNER PACKAGE: harness
STATUS: open
ROUND: 8
ITEM: 70-surfaces 6.3, R19 (every unit of every source in the explorer's TSF1 parts), contract 5.6.4 (tsf files
  decoded and compared by their INNER_SPECS)
CHANGE: with the converted explorer the seed-0 OUT holds about 2,050 TSF1 containers (explorer/data_1: one x file per
  token, one p file per drug-dose, ...), each decoded by compare_outputs into one npy or parquet file per part (the
  x files hold about 90 parts) and compared unit by unit; `compare_outputs.py OUT OUT --mode same` then takes about
  290 s on an idle machine (546 s at load 15) for about 290,000 explorer units, against the case's 90 s bound. Make
  the time bound of case (3) count the containers: `90 s + 0.25 s x (files of a container kind: tsf, html, js with an
  inner set)`, or measure the explorer folder apart with its own bound (the memory bound of 1.0 GB holds: peak 0.35
  GB); the memory and the other cases stay as they are.
TEST: `python3 tests/run_tests.py --seed 0`: test_harness::compare_memory PASS with the explorer stage converted.
ANSWER:
