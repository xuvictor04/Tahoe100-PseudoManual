#!/usr/bin/env python3
"""test_inert.py - rule A3: the flag layer changes nothing else (contract 4.6, C9 item 5; 80-harness-docs 6).

    python3 tests/test_inert.py [--to STAGE] [--modes blank,random:1,extreme,min_cells] [--seed 0]
        [--genes N --zero-read-tokens N --low-read-tokens N] [--workdir W] [--keep] [--reuse-base]
        [--integration] [--force-run]

1. Base: the base OUT of test_invariance (W/inv/base, shared cache and key).
2. Modes: blank (env TAHOEMAP_FLAGS_TEST=blank), random:<s> (TAHOEMAP_FLAGS_TEST=random:<s>), extreme
   (TAHOEMAP_FLAG_THRESHOLDS=extreme), min_cells (two runs: --min-cells 1 and --min-cells 100000 instead of 10).
   From the land of xref on, blank, random:1 and extreme also run against a base built with OPTION_BASE
   (blocks <mode>:options).
3. Each run compared with mode "inert": block test_inert::<mode> PASS when the run exits 0, Report.ok() and
   Report.flag_units_changed >= 1 (min_cells: in one of its two runs; blank: only when a flag unit of the
   compared stages holds a set value in the base, compare_outputs.flag_units_set).
   Zero flag units in the compared stages: SKIP "no flag unit" (round 1: no stage up to STAGE is converted, so no
   pipeline is run; --force-run runs them anyway). In integration mode every SKIP is a FAIL.
4. A random mode with --genes is refused (exit 2): random mode is fixture-width only. A real-width run (--genes)
   holds _helpers.heavy_lock for its whole duration.
"""

import argparse
import contextlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "harness", "kind": "pipeline", "required": "integration"}
MODES = ["blank", "random:1", "extreme", "min_cells"]
OPTION_MODES = ["blank:options", "random:1:options", "extreme:options"]
MIN_CELLS_RUNS = ("1", "100000")


def default_modes(landed):
    return MODES + (OPTION_MODES if "xref" in set(landed or ()) else [])


def mode_env(mode):
    m = mode[:-len(":options")] if mode.endswith(":options") else mode
    if m == "blank":
        return {"TAHOEMAP_FLAGS_TEST": "blank"}
    if m.startswith("random:"):
        return {"TAHOEMAP_FLAGS_TEST": m}
    if m == "extreme":
        return {"TAHOEMAP_FLAG_THRESHOLDS": "extreme"}
    return {}


def _with_min_cells(opts, value):
    o = list(opts[0])
    if "--min-cells" in o:
        o[o.index("--min-cells") + 1] = value
    else:
        o += ["--min-cells", value]
    return o, opts[1]


def run_mode(work, mode, data, base, stage, stages, cache, keep, opts=None):
    import compare_outputs as CO
    import test_invariance as TI
    d = os.path.join(work, "inert", mode.replace(":", "_"))
    if os.path.lexists(d):
        H.remove_tree(d)
    os.makedirs(d)
    o = opts if opts is not None else H.base_options(cache or "")
    runs = [(o, "")] if not mode.startswith("min_cells") else [(_with_min_cells(o, v), v) for v in MIN_CELLS_RUNS]
    changed, lines, ok_all, n_flag = 0, [], True, 0
    for ro, tag in runs:
        out = os.path.join(d, "out" + (f"_{tag}" if tag else ""))
        info, _dr = TI.pipeline(data, out, stage, cache, os.path.join(d, f"run{tag}.log"), env=mode_env(mode),
                                opts=ro)
        if info.code != 0:
            return (False, f"run exit {info.code} ({os.path.join(d, f'run{tag}.log')})")
        rep = CO.compare(base, out, "inert", stages=stages, variant=mode)
        rep.to_json(os.path.join(d, f"report{tag}.json"))
        changed = max(changed, rep.flag_units_changed)
        n_flag = max(n_flag, rep.counts().get("EXCLUDED_FLAG", 0))
        ok_all &= rep.ok()
        lines.append(f"{('min-cells ' + tag + ': ') if tag else ''}{rep.text().splitlines()[0]}")
        if not keep:
            H.remove_tree(out)
    if n_flag == 0:
        return ("skip", f"no flag unit up to {stage}: " + "; ".join(lines))
    need_change, why = True, ""
    if mode in ("blank", "blank:options"):
        need_change, why = _base_has_flag(base, stages)
        why = f"; {why}"
    return (ok_all and (changed >= 1 or not need_change), f"flag units changed {changed}{why}; " + "; ".join(lines))


def _base_has_flag(base, stages=None, specs=None):
    """(set, detail): whether a flag unit of the compared stages holds a set value in the base, read from the base
    through the FileSpecs (compare_outputs.flag_units_set: units of role flag / flag_tally, flag record tables); the
    blank mode must change the run only then (80 6 step 3; review H12). Unreadable: True (a change is required)."""
    import compare_outputs as CO
    try:
        found = CO.flag_units_set(base, stages, specs=specs)
    except (ImportError, LookupError, OSError, ValueError) as e:
        return True, f"base flag units unreadable ({e}): a change is required"
    n = sum(x[2] for x in found)
    first = f" (first: {found[0][0]} {found[0][1]})" if found else ""
    return bool(found), f"base: {n} set flag positions in {len(found)} flag units{first}"


def run_all(work, a, landed=None):
    import test_invariance as TI
    landed = set(landed if landed is not None else H.landed_packages())
    modes = a.modes.split(",") if a.modes else default_modes(landed)
    if a.genes and any(m.startswith("random") for m in modes):
        print("random mode is fixture-width only", file=sys.stderr)
        raise SystemExit(2)
    stages = TI.stages_up_to(a.stage)
    stage = stages[-1]
    conv = TI.converted(stages)
    res = []

    def put(m, value):
        r = H.run_block(f"test_inert::{m}", lambda: value, required="integration", test="test_inert")
        if a.integration and r.status == "SKIP":
            r.status, r.detail = "FAIL", "integration mode: " + r.detail
        H.print_result(r)
        res.append(r)
    if not conv and not a.force_run:
        for m in modes:
            put(m, ("skip", f"no flag unit: no converted stage up to {stage} (converted: none of "
                            f"{', '.join(stages)}); no pipeline run"))
        return res
    lock = H.heavy_lock(f"test_inert --genes {a.genes}") if a.genes else contextlib.nullcontext()
    with lock:
        _run_modes(work, a, modes, stages, stage, put)
    return res


def _run_modes(work, a, modes, stages, stage, put):
    import run_tests as RT
    import test_invariance as TI
    data, key, _made = RT.ensure_data(work, a.seed, TI.gen_args(a))
    cache = RT.fresh_cache(work, a.seed)
    base, ok, detail = TI.base_out(work, data, key, stage, cache, a.reuse_base)
    print(f"base: {detail}", flush=True)
    obase = None
    for m in modes:
        if not ok:
            put(m, (False, f"base run failed: {detail}"))
            continue
        try:
            if m.endswith(":options"):
                miss = TI.needs_missing("K:options")
                if miss:
                    put(m, ("skip", f"cli option {' '.join(miss)} missing (request-caused: contract)"))
                    continue
                opts = H.option_base(cache, TI._plate0(data))
                if obase is None:
                    obase = TI.base_out(work, data, key, stage, cache, a.reuse_base, opts=opts, tag="base_options")
                value = run_mode(work, m, data, obase[0], stage, stages, cache, a.keep, opts=opts) if obase[1] \
                    else (False, f"option base run failed: {obase[2]}")
            else:
                value = run_mode(work, m, data, base, stage, stages, cache, a.keep)
        except Exception as e:  # noqa: BLE001
            value = e
        put(m, value)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--to", dest="stage", default=None)
    ap.add_argument("--modes", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--genes", type=int, default=None)
    ap.add_argument("--zero-read-tokens", type=int, default=None)
    ap.add_argument("--low-read-tokens", type=int, default=None)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--reuse-base", action="store_true")
    ap.add_argument("--integration", action="store_true")
    ap.add_argument("--force-run", action="store_true", help="run the pipelines even with no converted stage")
    a = ap.parse_args(argv)
    work = H.workdir_from(a.workdir)
    os.makedirs(work, exist_ok=True)
    H.add_work_root(work)
    results = run_all(work, a)
    n = H.summary(results)
    print(f"\ntest_inert: {H.summary_text(n)}")
    bad = n.get("FAIL", 0) + (n.get("SKIP", 0) + n.get("LEGACY", 0) if a.integration else 0)
    return 1 if bad else 0


def run(ctx):
    """run_tests discovery (integration): the default modes to the last converted stage."""
    import test_invariance as TI
    conv = TI.converted(H.active_stages())
    ns = argparse.Namespace(stage=conv[-1] if conv else None, modes=None, seed=ctx.seed, genes=None,
                            zero_read_tokens=None, low_read_tokens=None, keep=False, reuse_base=True,
                            integration=ctx.integration, force_run=False)
    return run_all(ctx.workdir, ns, ctx.landed)


if __name__ == "__main__":
    sys.exit(main())
