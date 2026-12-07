#!/usr/bin/env python3
"""pipeline_with_fixtures.py - the pipeline on the synthetic data with the offline reference fixtures.

    python tests/pipeline_with_fixtures.py --workdir W [--seed 0] [--from STAGE] [--to STAGE] [--checks]

A helper for working on one part of the pipeline:
1. Makes or reuses the synthetic data exactly as tests/run_tests.py does (its ensure_data): W/data_seedN; the output
   folder is W/out_seedN.
2. Copies tests/fixtures/reference_cache afresh to W/reference_cache_seedN (run_tests.fresh_cache, through
   _helpers.remove_tree): the ChEMBL records of the 94 synthetic drugs (chembl_drugs.json) and the Ensembl 112 GTF cut
   to the 295 panel genes, so the reference stage has drug annotations, MoA classes and gene coordinates
   offline.
3. Runs run_tests.pipeline_argv (`python -m tahoemap run --data D --out O` with the base options of
   tests/_helpers.BASE_OPTIONS, `--truth D/ground_truth.json` while tahoemap.validate is legacy), with --redo unless
   --from is given, and with --from / --to. Log: W/logs/pipeline_with_fixtures_seedN.log.
4. --checks: runs the blocks of tests/checks.py (run_all through run_tests.Runner) on the output and prints the count
   of each status and every FAIL. Blocks of stages that did not run (after --to) fail. Exit code 1 when the pipeline
   or a block fails.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)

import _helpers as H  # noqa: E402
import run_tests as RT  # noqa: E402
from tahoemap.common import STAGES  # noqa: E402  (an ImportError propagates: no copy of the stage list here)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--from", dest="start", choices=STAGES, default=None)
    ap.add_argument("--to", dest="stop", choices=STAGES, default=None)
    ap.add_argument("--checks", action="store_true", help="run the blocks of tests/checks.py on the output afterwards")
    a = ap.parse_args()
    work = os.path.abspath(a.workdir)
    os.makedirs(work, exist_ok=True)
    H.add_work_root(work)
    data, _key, made = RT.ensure_data(work, a.seed)
    out = os.path.join(work, f"out_seed{a.seed}")
    start = a.start
    if start and (made or not os.path.exists(os.path.join(out, "stages"))):
        print(f"--from {start}: the output folder is new (or was made from other data), so every stage runs.",
              flush=True)
        start = None
    if not start and os.path.lexists(out):
        H.remove_tree(out)
    cache = RT.fresh_cache(work, a.seed)
    argv, dropped = RT.pipeline_argv(data, out, cache)
    if start:
        argv[argv.index("--redo"):argv.index("--redo") + 1] = ["--from", start]
    if a.stop:
        argv += ["--to", a.stop]
    log = os.path.join(work, "logs", f"pipeline_with_fixtures_seed{a.seed}.log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    if os.path.exists(log):
        os.remove(log)
    print("Running:", " ".join(argv) + (f"  (dropped: {' '.join(dropped)})" if dropped else ""), flush=True)
    info = H.run_streamed(argv, log, cwd=REPO)
    print(f"pipeline exit code {info.code} in {info.seconds / 60:.1f} min (log {log})", flush=True)
    n_fail = 0 if info.code == 0 else 1
    if a.checks:
        with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
            truth = json.load(fh)
        import checks
        runner = RT.Runner(integration=False)
        try:
            checks.run_all(out, data, truth, runner.check, planted=H.Planted(data, out))
        except Exception as e:  # noqa: BLE001  (a stage that did not run: its files are missing)
            runner.add(H.Result("checks", "checks::run_all", "FAIL", f"{type(e).__name__}: {e}", 0.0))
        n = H.summary(runner.results)
        with open(os.path.join(work, "pipeline_with_fixtures_results.json"), "w", encoding="utf-8") as fh:
            json.dump({"counts": n, "results": [r.as_dict() for r in runner.results]}, fh, indent=1)
        print("\n" + H.summary_text(n)
              + (f" (the blocks of stages after --to {a.stop} did not run: they fail)" if a.stop else ""))
        for r in runner.results:
            if r.status == "FAIL":
                print(f"  FAIL {r.block} -- {str(r.detail)[:600]}")
        n_fail += n.get("FAIL", 0)
    sys.exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
