#!/usr/bin/env python3
"""test_inert.py - rule A3: the flag layer changes nothing else (contract 4.6, C9 item 5; 80-harness-docs 6).

    python3 tests/test_inert.py [--to STAGE] [--modes blank,random:1,extreme,min_cells] [--seed 0]
        [--genes N --zero-read-tokens N --low-read-tokens N] [--workdir W] [--keep] [--reuse-base]
        [--dossier] [--lookups] [--integration] [--force-run]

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
5. --dossier / --lookups (request surfaces-base--3; 70-surfaces 8.2): for every planted gene, drug, drug-dose and line
   of the truth, the commands of test_invariance.surface_commands on the base and on each mode's run(s), the console
   texts compared by compare_outputs.compare_text(mode="inert", variant=<mode>): Flags columns and `Flags:` lines
   cut, the `Vehicle:` line by design in min_cells; base texts cached over the modes. Blocks
   test_inert::dossier:<mode>, ::lookups:<mode>; SKIP with the reason while no flag unit exists.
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


def surface_compare_inert(a, mode, data, base, out, tcache, tag=""):
    """[(block, value)] of the dossier / look-up texts of `out` (a run of `mode`) against the base (request
    surfaces-base--3): test_invariance.surface_commands over the planted entities, compare_text in mode "inert"."""
    import compare_outputs as CO
    import test_invariance as TI
    have = TI.subcommands()
    res = []
    ents = TI.planted_entities(data)
    pb, pv = H.Planted(data, base), H.Planted(data, out)
    for what in ("dossier", "lookups"):
        if not getattr(a, what, False):
            continue
        want = ["dossier"] if what == "dossier" else list(TI.LOOKUP_COMMANDS)
        miss = [c for c in want if c not in have]
        if miss:
            res.append((what, ("skip", f"the cli has no {', '.join(miss)} command yet")))
            continue
        ns = argparse.Namespace(dossier=what == "dossier", lookups=what == "lookups")
        cb, cv = TI.surface_commands(ns, pb, ents), TI.surface_commands(ns, pv, ents)
        log = os.path.join(os.path.dirname(out), f"{what}{('_' + tag) if tag else ''}.log")
        bad, n = [], 0
        for (cid, argv_b), (_cid, argv_v) in zip(cb, cv):
            if cid not in tcache:
                tcache[cid] = TI._console(argv_b, base, log)
            code_b, text_b = tcache[cid]
            code_v, text_v = TI._console(argv_v, out, log)
            n += 1
            if code_b != code_v:
                bad.append(f"{cid}: exit {code_b} / {code_v}")
                continue
            rep = CO.compare_text(text_b, text_v, relabel=None, text_rule="labels_mapped",
                                  variant="min_cells" if mode.startswith("min_cells") else mode, mode="inert",
                                  name=cid, is_path=False, kind="txt", outs=(base, out))   # request lookups--6 (4)
            if not rep.ok():
                bad.append(f"{cid}: {rep.text().splitlines()[0]}")
        res.append((what, (not bad and n > 0, f"{('min-cells ' + tag + ': ') if tag else ''}{n} commands, "
                                                f"{len(bad)} differ {bad[:3]} (log {log})")))
    return res


def run_mode(work, mode, data, base, stage, stages, cache, keep, opts=None, surf=None):
    """(value, extra): the block value of `mode` and, with surf = (a, text cache), the [(block, value)] of its dossier
    and look-up blocks."""
    import compare_outputs as CO
    import test_invariance as TI
    d = os.path.join(work, "inert", mode.replace(":", "_"))
    if os.path.lexists(d):
        H.remove_tree(d)
    os.makedirs(d)
    o = opts if opts is not None else H.base_options(cache or "")
    runs = [(o, "")] if not mode.startswith("min_cells") else [(_with_min_cells(o, v), v) for v in MIN_CELLS_RUNS]
    changed, lines, ok_all, n_flag = 0, [], True, 0
    surf_res = {}
    for ro, tag in runs:
        out = os.path.join(d, "out" + (f"_{tag}" if tag else ""))
        info, _dr = TI.pipeline(data, out, stage, cache, os.path.join(d, f"run{tag}.log"), env=mode_env(mode),
                                opts=ro)
        if info.code != 0:
            return (False, f"run exit {info.code} ({os.path.join(d, f'run{tag}.log')})"), []
        rep = CO.compare(base, out, "inert", stages=stages, variant=mode)
        rep.to_json(os.path.join(d, f"report{tag}.json"))
        changed = max(changed, rep.flag_units_changed)
        n_flag = max(n_flag, rep.counts().get("EXCLUDED_FLAG", 0))
        ok_all &= rep.ok()
        lines.append(f"{('min-cells ' + tag + ': ') if tag else ''}{rep.text().splitlines()[0]}")
        if surf is not None and rep.counts().get("EXCLUDED_FLAG", 0):
            for what, val in surface_compare_inert(surf[0], mode, data, base, out, surf[1], tag):
                surf_res.setdefault(what, []).append(val)
        if not keep:
            H.remove_tree(out)
    extra = []
    if surf is not None:
        for what in ("dossier", "lookups"):
            if not getattr(surf[0], what, False):
                continue
            vals = surf_res.get(what, [])
            if n_flag == 0 or not vals:
                extra.append((f"{what}:{mode}", ("skip", f"no flag unit up to {stage}")))
            elif any(v[0] == "skip" for v in vals):
                extra.append((f"{what}:{mode}", next(v for v in vals if v[0] == "skip")))
            else:
                extra.append((f"{what}:{mode}", (all(v[0] is True for v in vals), "; ".join(v[1] for v in vals))))
    if n_flag == 0:
        return ("skip", f"no flag unit up to {stage}: " + "; ".join(lines)), extra
    need_change, why = True, ""
    if mode in ("blank", "blank:options"):
        need_change, why = _base_has_flag(base, stages)
        why = f"; {why}"
    return (ok_all and (changed >= 1 or not need_change), f"flag units changed {changed}{why}; " +
            "; ".join(lines)), extra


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
        surf = [w for w in ("dossier", "lookups") if getattr(a, w, False)]
        for m in modes + [f"{w}:{m}" for m in modes for w in surf]:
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
    want_surf = getattr(a, "dossier", False) or getattr(a, "lookups", False)
    tcache = {}
    for m in modes:
        if not ok:
            put(m, (False, f"base run failed: {detail}"))
            for w in ("dossier", "lookups"):
                if getattr(a, w, False):
                    put(f"{w}:{m}", (False, f"base run failed: {detail}"))
            continue
        extra = []
        try:
            if m.endswith(":options"):
                miss = TI.needs_missing("K:options")
                if miss:
                    put(m, ("skip", f"cli option {' '.join(miss)} missing (request-caused: contract)"))
                    continue
                opts = H.option_base(cache, TI._plate0(data))
                if obase is None:
                    obase = TI.base_out(work, data, key, stage, cache, a.reuse_base, opts=opts, tag="base_options")
                value, extra = run_mode(work, m, data, obase[0], stage, stages, cache, a.keep, opts=opts) \
                    if obase[1] else ((False, f"option base run failed: {obase[2]}"), [])
            else:
                value, extra = run_mode(work, m, data, base, stage, stages, cache, a.keep,
                                        surf=(a, tcache) if want_surf else None)
        except Exception as e:  # noqa: BLE001
            value = e
        put(m, value)
        for name, val in extra:
            put(name, val)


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
    ap.add_argument("--dossier", action="store_true", help="also compare the dossier texts of the planted entities")
    ap.add_argument("--lookups", action="store_true", help="also compare the look-up texts of the planted entities")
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
                            integration=ctx.integration, force_run=False, dossier=False, lookups=False)
    return run_all(ctx.workdir, ns, ctx.landed)


if __name__ == "__main__":
    sys.exit(main())
