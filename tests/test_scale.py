"""test_scale.py - each stage at real width against its own need(): memory, disk, temporaries and time
(80-harness-docs 7; contract 2.8, 3.1.5, C9 item 6).

    python3 tests/test_scale.py [--stages LIST|all] [--genes 62713] [--zero-read-tokens 200] [--low-read-tokens 200]
        [--seed 0] [--workdir W] [--memory-gb GB] [--xref-parts LIST] [--line-dd] [--dossier] [--lookups]
        [--timeout-min 360] [--keep] [--integration]

1. Data: the generator with `--extra-tokens E --zero-read-tokens Z --low-read-tokens W`, E = genes - G_base - Z - W
   (G_base = `generator.n_tokens` of the default truth), cached in W/scale/data_g<genes>_seed<S> under a key of the
   generator files and arguments. Block `test_scale::generator`: its peak memory against `gen_need` (4.4):
   peak <= 1.10 x need + 0.10 GB and need <= 3 x peak + 0.5 GB.
2. Stages in `active_stages()` order. A stage whose module is legacy (`common.mem_need` absent or None) gives LEGACY
   "need() missing" (FAIL in integration mode) and is run only as the input of a later measured stage, unmeasured.
   Each measured stage runs alone: `python -m tahoemap <stage> --data D --out O BASE_OPTIONS --memory-gb M
   --workers 1` with TAHOEMAP_TEST_CHUNKS=min; peak RSS of the process; every `tmp_bytes` glob polled each 0.1 s.
3. Block `test_scale::<stage>`: memory (the rule of step 1 with need.mem_gb); disk (keys without a bound: total and
   every key of at least 100 MB within 10 % + 1 MB; keys with a bound: measured <= bound); temporaries (largest
   within 10 % + 1 MB of its entry, contract 9 item 6); files of the stage not covered by any disk_bytes key;
   minutes against --timeout-min.
   After an xref run with the part genotype (`--xref-parts`, default every part), block
   `test_scale::xref_genotype_minutes`: the part's phase minutes and its 'tests' minutes per unit x U_g(REAL) 460,
   PASS at most 60 minutes (request validate-genotype--5).
4. Block `test_scale::d5_tokens`: `test_contract.schema_complete` on the OUT, every added token present, and the
   zero-read tokens carry `no_reads_in_source` once core has landed.
5. W/scale/need_real.json: need(REAL_DIMS) per stage (memory GB, disk GB, largest temporary GB); W/scale/report.json.

Precheck: free disk >= 35 GB, else SKIP (FAIL in integration mode). The whole run holds _helpers.heavy_lock and every
pipeline run passes --memory-gb (TAHOEMAP_TEST_MEMORY_GB, default 6).
"""
import argparse
import fnmatch
import glob
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
if REPO not in sys.path:
    sys.path.insert(0, REPO)
import _helpers as H  # noqa: E402

TEST = {"package": "harness", "kind": "pipeline", "required": "integration"}
FREE_DISK_GB = 35.0
MB = 1 << 20
BIG = 100 * MB
DOSSIER_S, LOOKUP_S, SURFACE_PEAK_GB = 10.0, 15.0, 0.7


# ------------------------------------------------------------------------------------------------ helpers
def _common():
    return importlib.import_module("tahoemap.common")


def mem_rule(peak_gb, need_gb):
    """(ok, text) of peak <= 1.10 x need + 0.10 and need <= 3 x peak + 0.5 (GB)."""
    hi = peak_gb <= 1.10 * need_gb + 0.10
    lo = need_gb <= 3.0 * peak_gb + 0.5
    return hi and lo, (f"peak {peak_gb:.3f} GB, need {need_gb:.3f} GB (peak <= 1.10 x need + 0.10: {hi}; "
                       f"need <= 3 x peak + 0.5: {lo})")


def free_gb(path):
    p = os.path.abspath(path)
    while not os.path.exists(p):
        p = os.path.dirname(p)
    return shutil.disk_usage(p).free / 1e9


def default_truth(work, seed, log):
    """The default truth of this seed: W/data_seed<S>/ground_truth.json (run_tests' data) when present, else a
    default generation in W/scale/default_seed<S>."""
    for d in (os.path.join(work, f"data_seed{seed}"), os.path.join(work, "scale", f"default_seed{seed}")):
        p = os.path.join(d, "ground_truth.json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                t = json.load(fh)
            if isinstance(t.get("generator"), dict) and "n_tokens" in t["generator"]:
                return t
    d = os.path.join(work, "scale", f"default_seed{seed}")
    info = H.run_streamed([sys.executable, os.path.join(HERE, "make_synthetic_tahoe.py"), d, "--seed", str(seed)],
                          log, cwd=REPO)
    if info.code != 0:
        raise RuntimeError(f"default generation exit {info.code} (log {log})")
    with open(os.path.join(d, "ground_truth.json"), encoding="utf-8") as fh:
        return json.load(fh)


def gen_key(args):
    h = hashlib.sha1()
    files = [os.path.join(HERE, "make_synthetic_tahoe.py"), os.path.join(HERE, "tahoe_meta_snapshot.py")]
    files += sorted(glob.glob(os.path.join(HERE, "synth_plants", "*.py")))
    for f in files:
        with open(f, "rb") as fh:
            h.update(os.path.basename(f).encode() + b"\0" + fh.read())
    h.update(json.dumps(args).encode())
    return h.hexdigest()


def generator_block(work, a, g_base, log):
    """Generates (or reuses) the real-width data; -> (data, Result)."""
    z, w = a.zero_read_tokens, a.low_read_tokens
    e = a.genes - g_base - z - w
    if e < 0:
        raise ValueError(f"--genes {a.genes} is below G_base {g_base} + {z} + {w}")
    args = ["--seed", str(a.seed), "--extra-tokens", str(e), "--zero-read-tokens", str(z), "--low-read-tokens", str(w)]
    gen = os.path.join(HERE, "make_synthetic_tahoe.py")
    r = subprocess.run([sys.executable, gen, os.path.join(work, "scale", "need_probe"), *args, "--print-need"],
                       capture_output=True, text=True, cwd=REPO)
    m = re.search(r"gen_need ([0-9.]+) GB", r.stdout)
    if not m:
        raise RuntimeError(f"--print-need gave no number: {(r.stdout + r.stderr)[-300:]}")
    need = float(m.group(1))
    data = os.path.join(work, "scale", f"data_g{a.genes}_seed{a.seed}")
    key = gen_key(args)
    stamp = os.path.join(data, "scale_gen.json")
    rec = None
    if os.path.exists(stamp):
        with open(stamp, encoding="utf-8") as fh:
            rec = json.load(fh)
        if rec.get("key") != key or not rec.get("peak_how") or not rec.get("disk_once"):
            rec = None                                  # another key, or measured before review H2 / H10
    if rec is None:
        if os.path.lexists(data):
            H.remove_tree(data)
        info = H.run_streamed([sys.executable, gen, data, *args], log, cwd=REPO)
        if info.code != 0:
            return data, H.Result("test_scale", "test_scale::generator", "FAIL",
                                  f"generator exit {info.code} (log {log})", info.seconds, "integration")
        rec = {"key": key, "args": args, "seconds": info.seconds, "when": time.strftime("%Y-%m-%d %H:%M:%S"),
               "peak_gb": None if info.peak_rss_bytes is None else info.peak_rss_bytes / 1e9,
               "peak_how": info.peak_how or "not measurable",
               "disk_gb": H._glob_bytes(os.path.join(data, "**")) / 1e9, "disk_once": True}
        H.write_json(rec, stamp)
        how = "generated"
    else:
        how = f"reused (generated {rec['when']})"
    head = (f"E {e:,} extra + {z} zero-read + {w} low-read tokens over G_base {g_base:,}; {how} in "
            f"{rec['seconds'] / 60:.1f} min; data {rec['disk_gb']:.2f} GB")
    if rec["peak_gb"] is None:
        res = H.Result("test_scale", "test_scale::generator", "SKIP", f"{head}; peak memory not measurable here "
                       f"(no wait4 / psutil); gen_need {need:.3f} GB", rec["seconds"], "integration")
    else:
        ok, txt = mem_rule(rec["peak_gb"], need)
        res = H.Result("test_scale", "test_scale::generator", "PASS" if ok else "FAIL",
                       f"{head}; {txt} (peak: {rec['peak_how']})",
                       rec["seconds"], "integration")
    return data, res


def stage_options(stage, cache, a):
    extra = []
    if a.line_dd:
        extra.append("--with-line-dd")
    if stage == "xref" and a.xref_parts:
        extra += ["--xref-parts", a.xref_parts]
    opts, dropped = H.fill_options(H.BASE_OPTIONS + ["--workers", "1"] + extra, cache=cache, memory=a.memory_gb)
    return opts, dropped


def parse_opts(stage, data, out, opts):
    """The cli Namespace of one stage command (the `opts` need() receives)."""
    cli = importlib.import_module("tahoemap.cli")
    return cli.make_parser().parse_args([stage, "--data", data, "--out", out, *opts])


def get_need(stage, dims, ns):
    """common.mem_need(stage, dims, opts); None for a legacy module or before the contract has landed."""
    try:
        common = _common()
    except ImportError:
        return None
    fn = getattr(common, "mem_need", None)
    return None if fn is None else fn(stage, dims, ns)


def dims_for(out):
    """Contract 2.8: dims_of(out), else dims_from_build(out), else REAL_DIMS."""
    common = _common()
    try:
        return common.dims_of(out)
    except Exception:  # noqa: BLE001
        pass
    try:
        d = common.dims_from_build(out)
        if d is not None:
            return d
    except Exception:  # noqa: BLE001
        pass
    return common.REAL_DIMS


def stage_files(out, stage, start):
    """Files the stage wrote in its own folder (mtime >= start), nested folders of other stages left out."""
    common = _common()
    dirs = getattr(common, "STAGE_DIRS", {})
    mine = dirs.get(stage)
    if not mine:
        return []
    root = os.path.join(out, mine)
    others = [os.path.join(out, d) for s, d in dirs.items() if s != stage and d and d != mine]
    got = []
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not any(H.is_inside(os.path.join(r, d), o) for o in others)]
        for f in fs:
            p = os.path.join(r, f)
            try:
                if os.path.getmtime(p) >= start - 1:
                    got.append(os.path.relpath(p, out).replace(os.sep, "/"))
            except OSError:
                pass
    return sorted(got)


def _key_path(key, out, cache):
    return os.path.join(cache, key[6:]) if key.startswith("cache:") else os.path.join(out, key)


def measure_checks(need, info, out, cache, files, timeout_min):
    """(problems, text) of one measured stage against its need."""
    probs, parts = [], []
    if info.peak_rss_bytes is None:
        parts.append("memory not measurable here")
        mem_ok = None
    else:
        mem_ok, txt = mem_rule(info.peak_rss_bytes / 1e9, need.mem_gb)
        parts.append(f"{txt} (peak: {info.peak_how})")
        if not mem_ok:
            probs.append("memory")
    bound = getattr(need, "disk_bound", {}) or {}
    tot_meas = tot_need = 0
    for k, v in sorted(need.disk_bytes.items()):
        got = H._glob_bytes(_key_path(k, out, cache))
        if k in bound:
            if got > bound[k]:
                probs.append(f"disk {k}: {got:,} > bound {bound[k]:,}")
            continue
        tot_meas += got
        tot_need += v
        if max(got, v) >= BIG and abs(got - v) > 0.10 * v + MB:
            probs.append(f"disk {k}: {got:,} B against {v:,}")
    if abs(tot_meas - tot_need) > 0.10 * tot_need + MB:
        probs.append(f"disk total {tot_meas:,} B against {tot_need:,}")
    parts.append(f"disk {tot_meas / 1e9:.3f} GB against {tot_need / 1e9:.3f} GB ({len(bound)} bounded keys)")
    for k, v in sorted(need.tmp_bytes.items()):
        got = info.poll_max.get(k, 0)
        if abs(got - v) > 0.10 * v + MB:                 # contract 9 item 6 (two-sided; it wins over 7.2)
            probs.append(f"temporary {k}: {got:,} B against {v:,}")
    if need.tmp_bytes:
        parts.append(f"temporaries {len(need.tmp_bytes)}: largest {max(info.poll_max.values() or [0]) / 1e9:.3f} GB")
    keys = list(need.disk_bytes)
    loose = [f for f in files if not any(fnmatch.fnmatchcase(f, k) or f == k or f.startswith(k.rstrip("/") + "/")
                                         for k in keys if not k.startswith("cache:"))]
    if loose:
        probs.append(f"outputs not covered by need(): {loose[:10]}")
    minutes = info.seconds / 60
    parts.append(f"{minutes:.1f} min")
    if info.timed_out or minutes > timeout_min:
        probs.append(f"time {minutes:.1f} min over {timeout_min} min")
    return probs, mem_ok, "; ".join(parts)


def need_record(need):
    if need is None:
        return {"legacy": True}
    return {"mem_gb": round(need.mem_gb, 3), "disk_gb": round(sum(need.disk_bytes.values()) / 1e9, 3),
            "largest_tmp_gb": round(max(need.tmp_bytes.values() or [0]) / 1e9, 3),
            "holds": {k: round(v, 3) for k, v in need.mem_holds.items()}}


# ------------------------------------------------------------------------------------------------ d5 and surfaces
def d5_block(out, data, ran_converted, integration=False):
    if not ran_converted:
        return H.Result("test_scale", "test_scale::d5_tokens", "SKIP",
                        "no converted stage ran: the per-token units are legacy (D5 needs core)", 0.0, "integration")
    try:
        tc = importlib.import_module("test_contract")
    except ImportError as e:
        return H.Result("test_scale", "test_scale::d5_tokens", "SKIP", f"tests/test_contract.py missing ({e})", 0.0,
                        "integration")
    st, det = H.status_pair("test_scale::d5_tokens", tc.schema_complete(out), integration)
    with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
        added = json.load(fh).get("added_tokens", [])
    zero = [t["token_id"] for t in added if t.get("kind") == "zero_read"]
    extra = ""
    if zero and "core" in H.landed_packages():
        flags = importlib.import_module("tahoemap.flags")
        mask = flags.read_mask(out, "no_reads_in_source")
        pl = H.Planted(data, out)
        miss = [t for t in zero if not bool(mask[pl.index("gene", t)])]
        extra = f"; {len(zero)} zero-read tokens, {len(miss)} without no_reads_in_source {miss[:5]}"
        if miss:
            st = "FAIL"
    return H.Result("test_scale", "test_scale::d5_tokens", st, f"{len(added):,} added tokens; schema_complete: "
                    f"{st} {det}{extra}", 0.0, "integration")


def surface_blocks(out, data, a, log):
    """--dossier / --lookups: seconds and peak of each command for planted entities (dossier < 10 s, look-ups < 15 s,
    peak < 0.7 GB)."""
    res = []
    pl = H.Planted(data, out)
    ent = pl.truth.get("entities", {})
    gene = next((v["genes"][0] for v in ent.values() if v.get("genes")), None)
    drug = next((v["drugs"][0] for v in ent.values() if v.get("drugs")), None)
    line = next((v["lines"][0] for v in ent.values() if v.get("lines")), None)
    names = {"gene": None if gene is None else pl.symbol(gene), "drug": None if drug is None else
             pl.label("drug", "drug", drug), "line": None if line is None else pl.label("line", "cell_line_id", line)}
    wants = []
    if a.dossier:
        wants += [("dossier", k, ["dossier", k, v], DOSSIER_S) for k, v in names.items() if v]
    if a.lookups:
        wants += [("lookup", k, [k, v], LOOKUP_S) for k, v in names.items() if v]
    have = _subcommands()
    for what, kind, argv, bound in wants:
        bid = f"test_scale::{what}_{kind}"
        if argv[0] not in have:
            res.append(H.Result("test_scale", bid, "SKIP", f"the cli has no `{argv[0]}` command yet", 0.0,
                                "integration"))
            continue
        info = H.run_streamed([sys.executable, "-m", "tahoemap", *argv, "--out", out], log, cwd=REPO)
        peak = None if info.peak_rss_bytes is None else info.peak_rss_bytes / 1e9
        ok = info.code == 0 and info.seconds < bound and (peak is None or peak < SURFACE_PEAK_GB)
        res.append(H.Result("test_scale", bid, "PASS" if ok else "FAIL",
                            f"{' '.join(argv)}: exit {info.code}, {info.seconds:.1f} s (< {bound:g}), peak "
                            f"{'n/a' if peak is None else f'{peak:.3f}'} GB (< {SURFACE_PEAK_GB})", info.seconds,
                            "integration"))
    return res


def _subcommands():
    try:
        cli = importlib.import_module("tahoemap.cli")
        ap = cli.make_parser()
    except Exception:  # noqa: BLE001
        return set()
    got = set()
    for act in ap._actions:                                      # noqa: SLF001
        ch = getattr(act, "choices", None)
        if isinstance(ch, dict):
            got.update(ch)
        elif isinstance(ch, (list, tuple)) and "run" in ch:
            got.update(ch)
    return got


GENO_UNITS_REAL = 460            # U_g at REAL_DIMS (60-validate-genotype 4.3, 8.3 step 7)
GENO_MINUTES_MAX = 60.0          # the bound of the genotype part's set tests at REAL_DIMS


def _part_phase_minutes(rec):
    """A part record's phase minutes: its own key, else under inputs_used (the xref stage file declares no
    part-specific key; the delivery of validate-genotype)."""
    if not isinstance(rec, dict):
        return None
    pm = rec.get("phase_minutes")
    if pm is None and isinstance(rec.get("inputs_used"), dict):
        pm = rec["inputs_used"].get("phase_minutes")
    return pm if isinstance(pm, dict) else None


def xref_minutes(out):
    p = os.path.join(out, "xref", "info.json")
    if not os.path.exists(p):
        return ""
    with open(p, encoding="utf-8") as fh:
        info = json.load(fh)
    parts = info.get("parts", info)
    txt = []
    for name, rec in (parts.items() if isinstance(parts, dict) else []):
        pm = _part_phase_minutes(rec)
        if pm is not None:
            txt.append(f"{name}: {pm}")
    return "; xref phase minutes " + ", ".join(txt) if txt else ""


def genotype_minutes_block(out, integration=False):
    """Request validate-genotype--5 (VALIDATE-GENOTYPE-N06): after an xref run with the part genotype, its phase
    minutes (xref/info.json parts.genotype.inputs_used.phase_minutes) and the extrapolation per_unit_minutes x
    U_g(REAL) = GENO_UNITS_REAL, per_unit_minutes = the 'tests' minutes / the units of xref/genotype/units.parquet;
    PASS at most GENO_MINUTES_MAX minutes. None when the run has no genotype part."""
    p = os.path.join(out, "xref", "info.json")
    up = os.path.join(out, "xref", "genotype", "units.parquet")
    if not (os.path.exists(p) and os.path.exists(up)):
        return None
    with open(p, encoding="utf-8") as fh:
        info = json.load(fh)
    pm = _part_phase_minutes((info.get("parts") or {}).get("genotype"))
    if not pm or "tests" not in pm:
        return H.Result("test_scale", "test_scale::xref_genotype_minutes", "FAIL",
                        "xref/info.json parts.genotype holds no phase_minutes.tests", 0.0, "integration")
    import pyarrow.parquet as pq
    n_units = int(pq.ParquetFile(up).metadata.num_rows)
    tests = float(pm["tests"])
    per = tests / n_units if n_units else float("nan")
    ext = per * GENO_UNITS_REAL
    ok = n_units > 0 and ext <= GENO_MINUTES_MAX
    return H.Result("test_scale", "test_scale::xref_genotype_minutes", "PASS" if ok else "FAIL",
                    f"genotype phase minutes {pm}; tests {tests:.3f} min / {n_units} units = {per:.5f} min per unit; "
                    f"x U_g(REAL) {GENO_UNITS_REAL} = {ext:.1f} min (bound {GENO_MINUTES_MAX:g} min)", 0.0,
                    "integration")


# ------------------------------------------------------------------------------------------------ the run
def run_all(work, a, integration=False):
    os.makedirs(os.path.join(work, "scale"), exist_ok=True)
    H.add_work_root(work)
    logs = os.path.join(work, "scale", "logs")
    os.makedirs(logs, exist_ok=True)
    res = []
    fg = free_gb(work)
    if fg < FREE_DISK_GB:
        return [H.Result("test_scale", "test_scale::precheck", "FAIL" if integration else "SKIP",
                         f"free disk {fg:.1f} GB at {work} < {FREE_DISK_GB:g} GB (one real-width OUT to comparisons "
                         f"is about 25 GB, with the surfaces about 30 GB)", 0.0, "integration")]
    stages_all = H.active_stages()
    want = stages_all if a.stages == "all" else [s.strip() for s in a.stages.split(",") if s.strip()]
    bad = [s for s in want if s not in stages_all]
    if bad:
        raise SystemExit(f"--stages: unknown {bad}; stages {stages_all}")
    with H.heavy_lock(f"test_scale {a.stages} --genes {a.genes}"):
        truth = default_truth(work, a.seed, os.path.join(logs, "default_generator.log"))
        g_base = int(truth["generator"]["n_tokens"])
        data, gres = generator_block(work, a, g_base, os.path.join(logs, "generator.log"))
        res.append(gres)
        H.print_result(gres)
        if gres.status == "FAIL" and "exit" in gres.detail:
            return res
        cache = os.path.join(work, "scale", "reference_cache")
        fx = os.path.join(REPO, "tests", "fixtures", "reference_cache")
        if os.path.lexists(cache):
            H.remove_tree(cache)
        if os.path.isdir(fx):
            shutil.copytree(fx, cache)
        out = os.path.join(work, "scale", f"out_g{a.genes}_seed{a.seed}")
        last = max(stages_all.index(s) for s in want)
        plan = stages_all[:last + 1]
        conv = {s: H.stage_converted(s) for s in plan}
        legacy_req = [s for s in want if not conv[s]]
        measured = [s for s in want if conv[s]]
        need_real = {}
        for s in plan:
            try:
                ns = parse_opts(s, data, out, stage_options(s, cache, a)[0])
                need_real[s] = need_record(get_need(s, _common().REAL_DIMS, ns) if conv[s] else None)
            except Exception as e:  # noqa: BLE001
                need_real[s] = {"error": f"{type(e).__name__}: {e}"}
        H.write_json({"genes": a.genes, "stages": need_real}, os.path.join(work, "scale", "need_real.json"))
        for s in legacy_req:
            r = H.Result("test_scale", f"test_scale::{s}", "FAIL" if integration else "LEGACY",
                         "need() missing (legacy module): not measured" +
                         ("" if measured else "; not run (no converted stage requested)"), 0.0, "integration")
            res.append(r)
            H.print_result(r)
        ran_converted = False
        if measured:
            if os.path.lexists(out):
                H.remove_tree(out)
            os.makedirs(out, exist_ok=True)
            run_to = stages_all.index(measured[-1])
            for s in stages_all[:run_to + 1]:
                opts, dropped = stage_options(s, cache, a)
                argv = [sys.executable, "-m", "tahoemap", s, "--data", data, "--out", out, *opts]
                if not H.stage_converted("validate") and s == "validate":
                    argv += ["--truth", os.path.join(data, "ground_truth.json")]
                env = dict(os.environ, TAHOEMAP_TEST_CHUNKS="min")
                log = os.path.join(logs, f"{s}.log")
                if os.path.exists(log):
                    os.remove(log)
                if s not in measured:
                    info = H.run_streamed(argv, log, env=env, cwd=REPO, timeout_s=a.timeout_min * 60)
                    print(f"  (input {s}: exit {info.code}, {info.seconds / 60:.1f} min, unmeasured)", flush=True)
                    if info.code != 0:
                        r = H.Result("test_scale", f"test_scale::{s}:input", "FAIL",
                                     f"input stage {s} exit {info.code} (log {log})", info.seconds, "integration")
                        res.append(r)
                        H.print_result(r)
                        break
                    continue
                need = get_need(s, dims_for(out), parse_opts(s, data, out, opts))
                if need is None:
                    r = H.Result("test_scale", f"test_scale::{s}", "FAIL" if integration else "LEGACY",
                                 "need() returned None", 0.0, "integration")
                    res.append(r)
                    H.print_result(r)
                    continue
                polls = {k: _key_path(k[4:], out, cache) for k in need.tmp_bytes}
                start = time.time()
                info = H.run_streamed(argv, log, env=env, cwd=REPO, timeout_s=a.timeout_min * 60, poll_paths=polls)
                files = stage_files(out, s, start)
                if info.code != 0:
                    r = H.Result("test_scale", f"test_scale::{s}", "FAIL", f"exit {info.code} after "
                                 f"{info.seconds / 60:.1f} min (log {log})", info.seconds, "integration")
                else:
                    probs, mem_ok, txt = measure_checks(need, info, out, cache, files, a.timeout_min)
                    st = "FAIL" if probs else ("SKIP" if mem_ok is None else "PASS")
                    holds = ", ".join(f"{k} {v:.2f}" for k, v in sorted(need.mem_holds.items(),
                                                                        key=lambda kv: -kv[1])[:5])
                    txt += xref_minutes(out) if s == "xref" else ""
                    r = H.Result("test_scale", f"test_scale::{s}", st,
                                 f"{txt}; holds {holds}" + (f"; problems {probs}" if probs else "") +
                                 (f"; dropped options {dropped}" if dropped else ""), info.seconds, "integration")
                    ran_converted = True
                res.append(r)
                H.print_result(r)
                if s == "xref" and info.code == 0:
                    gm = genotype_minutes_block(out, integration)
                    if gm is not None:
                        res.append(gm)
                        H.print_result(gm)
                if r.status == "FAIL" and "exit" in r.detail:
                    break
        d5 = d5_block(out, data, ran_converted, integration)
        res.append(d5)
        H.print_result(d5)
        if (a.dossier or a.lookups) and ran_converted:
            for r in surface_blocks(out, data, a, os.path.join(logs, "surfaces.log")):
                res.append(r)
                H.print_result(r)
        if not a.keep and os.path.lexists(out):
            H.remove_tree(out)
    H.write_json({"results": [r.as_dict() for r in res], "need_real": need_real},
                 os.path.join(work, "scale", "report.json"))
    return res


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stages", default="all")
    ap.add_argument("--genes", type=int, default=62713)
    ap.add_argument("--zero-read-tokens", type=int, default=200)
    ap.add_argument("--low-read-tokens", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--memory-gb", type=float, default=None)
    ap.add_argument("--xref-parts", default="", help="passed to the measured xref run (default: every part); with "
                                                      "genotype the block xref_genotype_minutes")
    ap.add_argument("--line-dd", action="store_true")
    ap.add_argument("--dossier", action="store_true")
    ap.add_argument("--lookups", action="store_true")
    ap.add_argument("--timeout-min", type=float, default=360)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--integration", action="store_true")
    a = ap.parse_args(argv)
    if a.memory_gb is None:
        a.memory_gb = H.memory_gb()
    return a


def main(argv=None):
    a = parse_args(argv)
    work = H.workdir_from(a.workdir)
    integ = a.integration or os.environ.get("TAHOEMAP_INTEGRATION") == "1"
    t0 = time.time()
    res = run_all(work, a, integ)
    n = H.summary(res)
    print(f"\ntest_scale: {H.summary_text(n)} ({(time.time() - t0) / 60:.1f} min); "
          f"need at real size: {os.path.join(work, 'scale', 'need_real.json')}")
    return 1 if n.get("FAIL") else 0


def run(ctx):
    """run_tests entry (integration): the default stages at real width in ctx.workdir."""
    a = parse_args(["--workdir", ctx.workdir, "--seed", str(ctx.seed)])
    return run_all(ctx.workdir, a, ctx.integration)


if __name__ == "__main__":
    sys.exit(main())
