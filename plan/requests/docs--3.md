FROM: docs
TARGET FILE: tahoemap/cli.py
OWNER PACKAGE: contract
STATUS: open
ROUND: 4
ITEM: review of the docs package, DOCS-R5 (one download size from one source); C2.7 (option help texts);
  C8.3 (another owner's file)
CHANGE: the help of `--stream` (GLOBAL_OPTIONS, line 78 at the docs fix step: "no 430 GB download") names a download
  size that differs from the launcher's (`tahoe`: `cmd_download` prints "the download needs ~340 GB", the usage line
  says "~340 GB"; `stream.N_FILES_STREAMED` 3,388 files at a mean of about 100 MB, `stream.HF_FILE_BYTES` / 2). The
  docs print the help in the generated options table of `docs/quick-start.md` (`gen:options`) and the launcher's
  figure in the generated download block (`gen:download-windows`), so the page states two sizes. Use one figure in
  both places (the launcher's ~340 GB, or one named constant both read); the docs follow at the next `--regenerate`.
TEST: `python3 -m tahoemap --help | grep -n "GB download"` and `grep -n "download needs" tahoe` give the same figure;
  `python3 tests/test_docs.py --only download_sources` PASS with no "cli --stream help names" note in its detail.
ANSWER:
