#!/usr/bin/env python3
"""test_invariance.py - rule A1 and A6: the outputs do not depend on labels, row orders or file layout
(contract 5.7, C9 item 4; 80-harness-docs 5).

    python3 tests/test_invariance.py [--to STAGE] [--variants R,N,K,P,D,S,X,K:options,chunks:min,chunks:7]
        [--seed 0] [--genes N --zero-read-tokens N --low-read-tokens N] [--workdir W] [--keep] [--reuse-base]
        [--dossier] [--lookups] [--unread] [--integration] [--force-run]

1. Base data: the run_tests cache (seed, generator arguments); base OUT `python -m tahoemap run --data D --out
   W/inv/base --to STAGE` with the base options (tests/_helpers.BASE_OPTIONS); --reuse-base keeps it while
   W/inv/base.key (data key, options, HEAD, sha1 of git diff) matches.
2. Per variant, one at a time: relabel_synthetic.make_variant into W/inv/<v>/data, the run with the variant's
   options (D: --vehicle VEH_TF0; X: --with-suite-lists and the emptied cache; chunks:min / chunks:7: env
   TAHOEMAP_TEST_CHUNKS, data linked; K:options: both sides with OPTION_BASE, the variant's --exclude-plates label
   mapped through its relabel map so both runs exclude the same plate), then compare_outputs.compare(base,
   var, "invariance", relabel_map, stages up to STAGE, variant). Report JSON: W/inv/<v>/report.json.
3. Block test_invariance::<variant>: PASS when the run exits 0 and Report.ok(); FAIL when the run fails or the report
   is not ok; SKIP "no converted stage up to STAGE" when no stage up to STAGE is converted (round 1: no pipeline is
   run then, the comparison would hold 0 units; --force-run runs it anyway); SKIP naming the cli option a variant
   needs while the cli lacks it. In integration mode every SKIP is a FAIL. Exit code 1 when any block fails.
4. Disk: before each variant, free disk >= the base OUT's bytes + 5 GB, else SKIP "disk: ...". A real-width run
   (--genes) holds _helpers.heavy_lock for its whole duration.
5. --dossier / --lookups (request surfaces-base--1): for every planted gene, drug, drug-dose and line of the truth,
   `python -m tahoemap dossier KIND NAME --out O` (the look-up commands gene, drug, line, pair, module, similar,
   signature for --lookups) on the base and on each variant, NAME mapped by Planted; the console texts compared by
   compare_outputs.compare_text(text_rule="labels_mapped", with the label rules of xref_registry and the two OUT
   folders: request lookups--6). Blocks test_invariance::dossier:<v>, ::lookups:<v>; SKIP while the cli has no such
   command.
6. --unread (TESTS-12): the base data linked without metadata/pseudobulk_differential_expression/, run to
   comparisons, compared with the base in mode "same" (no numeric stage reads the table). Block
   test_invariance::unread.
"""

import argparse
import contextlib
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "harness", "kind": "pipeline", "required": "integration"}
VARIANTS = ["R", "N", "K", "P", "D", "S", "X", "chunks:min", "chunks:7"]
OPTIONS_FROM = "xref"                       # K:options joins the default list once xref has landed (contract 9)
VARIANT_OPTIONS = {"D": ["--vehicle", "VEH_TF0"], "X": ["--with-suite-lists"]}
DISK_MARGIN_GB = 5.0
DE_FOLDER = "metadata/pseudobulk_differential_expression/"
LOOKUP_COMMANDS = ("gene", "drug", "line", "pair", "module", "similar", "signature")


def default_variants(landed):
    return VARIANTS + (["K:options"] if OPTIONS_FROM in set(landed or ()) else [])


def stages_up_to(stage):
    st = H.active_stages()
    if stage and stage not in st:
        raise SystemExit(f"--to {stage}: not a stage ({', '.join(st)})")
    return st[: st.index(stage) + 1] if stage else st


def converted(stages):
    return [s for s in stages if H.stage_converted(s)]


def gen_args(a):
    g = []
    for opt in ("genes", "zero_read_tokens", "low_read_tokens"):
        v = getattr(a, opt, None)
        if v:
            g += ["--" + opt.replace("_", "-"), str(v)]
    return g


def pipeline(data, out, stage, cache, log, extra=(), env=None, opts=None, heavy=False):
    """`python -m tahoemap run --redo --data D --out O --to STAGE` with the base options (or opts); -> RunInfo."""
    o, dropped = (opts if opts is not None else H.base_options(cache or ""))
    argv = [sys.executable, "-m", "tahoemap", "run", "--redo", "--data", data, "--out", out, *o, *extra]
    if stage:
        argv += ["--to", stage]
    if not H.stage_converted("validate") and os.path.exists(os.path.join(data, "ground_truth.json")):
        argv += ["--truth", os.path.join(data, "ground_truth.json")]
    os.makedirs(os.path.dirname(log), exist_ok=True)
    if os.path.exists(log):
        os.remove(log)
    if os.path.lexists(out):
        H.remove_tree(out)
    full_env = dict(os.environ, **(env or {}))
    if heavy:                                   # a real-width run: one at a time on the machine (1.2)
        with H.heavy_lock(f"pipeline {os.path.basename(out)}"):
            info = H.run_streamed(argv, log, env=full_env, cwd=REPO)
    else:
        info = H.run_streamed(argv, log, env=full_env, cwd=REPO)
    return info, dropped


def base_out(work, data, data_key, stage, cache, reuse, opts=None, tag="base"):
    """The base OUT (W/inv/<tag>), kept with --reuse-base while its key matches; -> (out, ok, detail)."""
    out = os.path.join(work, "inv", tag)
    o = opts if opts is not None else H.base_options(cache or "")
    head, diff = H.git_state()
    key = json.dumps({"data": data_key, "stage": stage, "opts": [x for x in o[0] if not os.path.isabs(x)],
                      "head": head, "diff": diff}, sort_keys=True)
    kp = out + ".key"
    if reuse and os.path.exists(kp) and os.path.isdir(out) and open(kp, encoding="utf-8").read() == key:
        return out, True, "reused"
    info, dropped = pipeline(data, out, stage, cache, os.path.join(work, "inv", f"{tag}.log"), opts=o)
    if info.code == 0:
        with open(kp, "w", encoding="utf-8") as fh:
            fh.write(key)
    return out, info.code == 0, (f"base exit {info.code}, {info.seconds / 60:.1f} min, peak "
                                 f"{(info.peak_rss_bytes or 0) / 1e9:.2f} GB" +
                                 (f"; dropped options {dropped}" if dropped else ""))


def needs_missing(variant):
    """The cli options a variant needs that the cli does not have yet."""
    want = list(VARIANT_OPTIONS.get(variant.split(":")[0], []))
    if variant == "K:options":
        want += [x for x in H.OPTION_EXTRA if x.startswith("--")]
    sup = H.cli_option_strings()
    return [x for x in want if x.startswith("--") and sup and x not in sup]


def run_variant(work, variant, data, base, stage, stages, cache, keep, opts=None, surf=None, integration=False):
    """One variant: data, run, compare; -> (status value for to_status, report counts, surface results).
    surf(vdata, vout, relabel) runs on the variant before its files are deleted."""
    import compare_outputs as CO
    import relabel_synthetic as RS
    vd = os.path.join(work, "inv", variant.replace(":", "_"))
    if os.path.lexists(vd):
        H.remove_tree(vd)
    os.makedirs(vd)
    vdata, vout = os.path.join(vd, "data"), os.path.join(vd, "out")
    env, extra, relabel = {}, list(VARIANT_OPTIONS.get(variant.split(":")[0], [])), None
    vcache = cache
    t0 = time.time()
    if variant.startswith("chunks:"):
        env["TAHOEMAP_TEST_CHUNKS"] = variant.split(":", 1)[1]
        os.makedirs(vdata)
        H.link_tree(data, vdata)
    else:
        rv = variant.split(":")[0]
        c = (cache, os.path.join(vd, "cache")) if cache and rv in ("N", "K", "X") else None
        relabel = RS.make_variant(data, vdata, rv, seed=0, cache=c)
        if c:
            vcache = c[1]
    o = variant_options(opts, relabel)
    if o is not None and vcache != cache:
        o = (([vcache if x == cache else x for x in o[0]]), o[1])
    info, _dropped = pipeline(vdata, vout, stage, vcache, os.path.join(vd, "run.log"), extra=extra, env=env, opts=o)
    if info.code != 0:
        return (False, f"variant run exit {info.code} ({os.path.join(vd, 'run.log')})"), {}, []
    rep = CO.compare(base, vout, "invariance", relabel=relabel, stages=stages, variant=variant)
    head_x = ""
    if variant == "X":                                  # compare() kept the numeric stages only (80 2.4)
        rep_x = schema_complete_after(vout, stages, integration)
        left = ", ".join(rep.schema_only) or "none"
        head_x = f"; stages left to schema_complete: {left}" + (f"; schema_complete: {rep_x}" if rep_x else "")
    rep.to_json(os.path.join(vd, "report.json"))
    counts = rep.counts()
    n_comp = sum(counts.get(k, 0) for k in CO.COMPARED)
    head = rep.text().split("\n", 1)[0]
    extra = surf(vdata, vout, relabel) if surf else []
    if not keep:
        for p in (vdata, vout):
            if os.path.lexists(p):
                H.remove_tree(p)
    if n_comp == 0 and not converted(stages):
        return ("skip", f"no converted stage up to {stage}: {head}"), counts, extra
    ok = rep.ok() and "; schema_complete: FAIL" not in head_x
    return (ok, f"{head}{head_x} ({time.time() - t0:.0f} s; relabel, run {info.seconds / 60:.1f} min, compare)"), \
        counts, extra


def variant_options(opts, relabel):
    """The option list of a variant run: the value of every option that names entities by label (--exclude-plates:
    comma-separated plate labels) mapped through the variant's relabel map, so the base and the variant name the same
    plate (K:options: the base's plate-index-0 label names another plate in K; request xref--8). Labels the map does
    not hold, and every other option, are unchanged; no map (chunks, S, D, P, X keep plate labels): opts as given."""
    if opts is None or not relabel:
        return opts
    pm = ((relabel.get("maps") or {}).get("plate") or {}).get("plate_label") or {}
    argv = list(opts[0])
    for i in range(len(argv) - 1):
        if argv[i] in ("--exclude-plates", "--unreliable-plates") and pm:
            argv[i + 1] = ",".join(pm.get(x.strip(), x.strip()) for x in str(argv[i + 1]).split(","))
    return argv, opts[1]


SCHEMA_AFTER = ("reference", "xref", "validate", "vault", "map", "explorer")


def schema_complete_after(out, stages, integration=False):
    """Variant X (5.2 step 4): test_contract.schema_complete(out) for the stages after comparisons; '' when the
    contract test is absent or no such stage is converted, else "<STATUS> <detail>" with the status of the check's
    (status, detail) pair as it is (LEGACY a FAIL in integration mode; _helpers.status_pair)."""
    if not any(s in SCHEMA_AFTER and H.stage_converted(s) for s in stages):
        return ""
    try:
        import test_contract as TC
    except ImportError:
        return ""
    integ = integration or os.environ.get("TAHOEMAP_INTEGRATION") == "1"
    st, det = H.status_pair("test_invariance::X", TC.schema_complete(out), integ)
    return f"{st} {det}"[:400]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--to", dest="stage", default=None)
    ap.add_argument("--variants", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--genes", type=int, default=None)
    ap.add_argument("--zero-read-tokens", type=int, default=None)
    ap.add_argument("--low-read-tokens", type=int, default=None)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--reuse-base", action="store_true")
    ap.add_argument("--integration", action="store_true")
    ap.add_argument("--force-run", action="store_true", help="run the pipelines even with no converted stage")
    ap.add_argument("--dossier", action="store_true")
    ap.add_argument("--lookups", action="store_true")
    ap.add_argument("--unread", action="store_true")
    a = ap.parse_args(argv)
    work = H.workdir_from(a.workdir)
    os.makedirs(work, exist_ok=True)
    H.add_work_root(work)
    results = run_all(work, a)
    n = H.summary(results)
    print(f"\ntest_invariance: {H.summary_text(n)}")
    bad = n.get("FAIL", 0) + (n.get("SKIP", 0) + n.get("LEGACY", 0) if a.integration else 0)
    return 1 if bad else 0


def run_all(work, a, landed=None):
    landed = set(landed if landed is not None else H.landed_packages())
    variants = a.variants.split(",") if a.variants else default_variants(landed)
    stages = stages_up_to(a.stage)
    stage = stages[-1]
    conv = converted(stages)
    res = []

    def put(v, value, required="integration"):
        r = H.run_block(f"test_invariance::{v}", lambda: value, required=required, test="test_invariance")
        if a.integration and r.status == "SKIP":
            r.status, r.detail = "FAIL", "integration mode: " + r.detail
        H.print_result(r)
        res.append(r)
    extra_blocks = ([f"dossier:{v}" for v in variants] if getattr(a, "dossier", False) else []) + \
        ([f"lookups:{v}" for v in variants] if getattr(a, "lookups", False) else []) + \
        (["unread"] if getattr(a, "unread", False) else [])
    if not conv and not a.force_run:
        for v in variants + extra_blocks:
            put(v, ("skip", f"no converted stage up to {stage} (converted: none of {', '.join(stages)}); "
                            "no pipeline run"))
        return res
    lock = H.heavy_lock(f"test_invariance --genes {a.genes}") if a.genes else contextlib.nullcontext()
    with lock:
        _run_variants(work, a, variants, stages, stage, put)
    if not a.keep and os.path.isdir(os.path.join(work, "inv")):
        for d in os.listdir(os.path.join(work, "inv")):
            p = os.path.join(work, "inv", d)
            if os.path.isdir(p) and d not in ("base", "base_options"):
                for sub in ("data", "out", "cache"):
                    if os.path.lexists(os.path.join(p, sub)):
                        H.remove_tree(os.path.join(p, sub))
    return res


def _run_variants(work, a, variants, stages, stage, put):
    import run_tests as RT
    data, key, _made = RT.ensure_data(work, a.seed, gen_args(a))
    cache = RT.fresh_cache(work, a.seed)
    base, ok, detail = base_out(work, data, key, stage, cache, a.reuse_base)
    print(f"base: {detail}", flush=True)
    base_gb = H._glob_bytes(os.path.join(base, "**")) / 1e9 if ok else 0.0
    surf_base = {}
    obase = None
    for v in variants:
        miss = needs_missing(v)
        if miss:
            put(v, ("skip", f"cli option {' '.join(miss)} missing (request-caused: contract)"))
            continue
        if not ok:
            put(v, (False, f"base run failed: {detail}"))
            continue
        free = free_gb(work)
        if free < base_gb + DISK_MARGIN_GB:
            put(v, ("skip", f"disk: {free:.1f} GB free, {base_gb + DISK_MARGIN_GB:.1f} GB needed"))
            continue
        surf = _surface_hook(a, v, data, base, surf_base) if (getattr(a, "dossier", False) or
                                                               getattr(a, "lookups", False)) else None
        extra = []
        try:
            if v == "K:options":
                plate0 = _plate0(data)
                opts = H.option_base(cache, plate0)
                if obase is None:
                    obase = base_out(work, data, key, stage, cache, a.reuse_base, opts=opts, tag="base_options")
                if not obase[1]:
                    put(v, (False, f"option base run failed: {obase[2]}"))
                    continue
                value, _c, extra = run_variant(work, v, data, obase[0], stage, stages, cache, a.keep, opts=opts,
                                               integration=a.integration)
            else:
                value, _c, extra = run_variant(work, v, data, base, stage, stages, cache, a.keep, surf=surf,
                                               integration=a.integration)
        except Exception as e:  # noqa: BLE001
            value = e
        put(v, value)
        for name, val in extra:
            put(name, val)
    if getattr(a, "unread", False):
        try:
            put("unread", run_unread(work, data, base, cache, ok, detail))
        except Exception as e:  # noqa: BLE001
            put("unread", e)


def _surface_hook(a, v, data, base, cache):
    def hook(vdata, vout, relabel):
        return surface_compare(a, v, data, base, vdata, vout, relabel, cache)
    return hook


def free_gb(path):
    p = os.path.abspath(path)
    while not os.path.exists(p):
        p = os.path.dirname(p)
    return shutil.disk_usage(p).free / 1e9


def comparisons_stage():
    st = H.active_stages()
    return "comparisons" if "comparisons" in st else "direction"


def run_unread(work, data, base, cache, ok, detail):
    """5.2 step 6: the base data without the DE table, run to comparisons, compared in mode "same"."""
    import compare_outputs as CO
    if not ok:
        return False, f"base run failed: {detail}"
    cmp_stage = comparisons_stage()
    stages = stages_up_to(cmp_stage)
    if not converted(stages):
        return "skip", f"no converted stage up to {cmp_stage}"
    ud = os.path.join(work, "inv", "unread")
    if os.path.lexists(ud):
        H.remove_tree(ud)
    udata, uout = os.path.join(ud, "data"), os.path.join(ud, "out")
    os.makedirs(udata)
    H.link_tree(data, udata, exclude=lambda rel: rel.startswith(DE_FOLDER))
    info, _d = pipeline(udata, uout, cmp_stage, cache, os.path.join(ud, "run.log"))
    if info.code != 0:
        return False, f"run without the DE table exit {info.code} ({os.path.join(ud, 'run.log')})"
    rep = CO.compare(base, uout, "same", stages=stages)
    rep.to_json(os.path.join(ud, "report.json"))
    return rep.ok(), f"{rep.text().splitlines()[0]} (stages {', '.join(stages)}; DE table left out)"


def planted_entities(data):
    """(kind, base identity) of every planted gene, drug, drug-dose and line of the truth's entities."""
    with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
        ent = json.load(fh).get("entities", {})
    got = set()
    for e in ent.values():
        got |= {("gene", int(g)) for g in e.get("genes", [])}
        got |= {("drug", str(d)) for d in e.get("drugs", [])}
        got |= {("dd", (str(d), float(c))) for d, c in e.get("dd", [])}
        got |= {("line", str(x)) for x in e.get("lines", [])}
    return sorted(got, key=lambda t: (t[0], str(t[1])))


def _gene_symbol(pl, ident):
    """The symbol of a planted token (base token id) in pl's folder: the first symbol of its row of the folder's key
    table (legacy: atlas/effects/genes.csv); the token id as text when the row has none."""
    tok = pl.token(int(ident))
    kind, t = pl._table("gene")                                 # noqa: SLF001 - Planted's own table reader
    col = "token_id" if kind == "keys" else "token"
    rows = t[t[col].astype("int64") == tok]
    sym = str(rows["symbol"].iloc[0]) if len(rows) and "symbol" in rows.columns else ""
    sym = sym.split(";")[0].strip()
    return sym if sym else str(tok)


def _name(pl, kind, ident, gene_by="token"):
    """The argv words naming a planted entity in pl's folder. A gene (ident = base token id) is named by its token id
    in that folder (surfaces.resolve accepts a token id after label and symbol; unique where a symbol may not be), or
    by its symbol there (gene_by="symbol", for look-ups that resolve symbols; request surfaces-base--3)."""
    if kind == "gene":
        return [_gene_symbol(pl, ident)] if gene_by == "symbol" else [str(pl.token(int(ident)))]
    if kind == "drug":
        return [pl.label("drug", "drug", ident)]
    if kind == "dd":
        return [pl.label("drug", "drug", ident[0]), f"{ident[1]:g}"]
    return [pl.label("line", "cell_line_id", ident)]


def surface_commands(a, pl, ents):
    """[(command id, argv)] of the dossier and look-up commands for the planted entities, names from Planted."""
    cmds = []
    if getattr(a, "dossier", False):
        cmds += [(f"dossier {k} {i}", ["dossier", k, *_name(pl, k, i)]) for k, i in ents]
    if getattr(a, "lookups", False):
        genes = [i for k, i in ents if k == "gene"]
        for k, i in ents:
            if k in ("gene", "drug", "line"):
                cmds.append((f"{k} {i}", [k, *_name(pl, k, i, gene_by="symbol")]))
            if k in ("drug", "dd"):
                cmds.append((f"similar {k} {i}", ["similar", *_name(pl, k, i)]))
        if len(genes) >= 2:
            cmds.append(("pair", ["pair", _gene_symbol(pl, genes[0]), _gene_symbol(pl, genes[1])]))
        if len(genes) >= 3:
            cmds.append(("signature", ["signature", "--up", ",".join(_gene_symbol(pl, g) for g in genes[:3])]))
        cmds.append(("module 1", ["module", "1"]))
    return cmds


def _console(argv, out, log):
    import subprocess
    r = subprocess.run([sys.executable, "-m", "tahoemap", *argv, "--out", out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=REPO, timeout=600)
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(f"$ {' '.join(argv)}\n{r.stdout}{r.stderr}\n")
    return r.returncode, r.stdout


def surface_compare(a, v, data, base, vdata, vout, relabel, cache):
    """Blocks dossier:<v> and lookups:<v>: the console texts of base and variant compared (labels_mapped)."""
    import compare_outputs as CO
    have = subcommands()
    out = []
    ents = planted_entities(data)
    pb, pv = H.Planted(data, base), H.Planted(vdata, vout)
    # the entities are base identities (of the base truth): the variant's names come through its relabel map in every
    # variant, also where its truth was rewritten in variant labels (N, K, P, D: labels_of 'variant', so Planted maps
    # nothing by default and the base names reached the variant; request amend-r3--1)
    pv.mapping = pv.relabel is not None
    for what, on in (("dossier", getattr(a, "dossier", False)), ("lookups", getattr(a, "lookups", False))):
        if not on:
            continue
        want = ["dossier"] if what == "dossier" else list(LOOKUP_COMMANDS)
        miss = [c for c in want if c not in have]
        if miss:
            out.append((f"{what}:{v}", ("skip", f"the cli has no {', '.join(miss)} command yet "
                                                f"(request-caused: surfaces-base--1)")))
            continue
        ns = argparse.Namespace(dossier=what == "dossier", lookups=what == "lookups")
        cb, cv = surface_commands(ns, pb, ents), surface_commands(ns, pv, ents)
        log = os.path.join(os.path.dirname(vout), f"{what}.log")
        # the label rules of the cross-references the texts print (the vault notes declare the same in their
        # FileSpecs): a cross-reference span differing in N or K is RULE (request lookups--6 (2))
        try:
            from tahoemap import xref_registry
            rules = tuple(sorted(xref_registry.label_rules()))
        except Exception:  # noqa: BLE001 - no registry: no rules (a differing span stays DIFF)
            rules = ()
        bad, n = [], 0
        for (cid, argv_b), (_cid, argv_v) in zip(cb, cv):
            if cid not in cache:
                cache[cid] = _console(argv_b, base, log)
            code_b, text_b = cache[cid]
            code_v, text_v = _console(argv_v, vout, log)
            n += 1
            if code_b != code_v:
                bad.append(f"{cid}: exit {code_b} / {code_v}")
                continue
            rep = CO.compare_text(text_b, text_v, relabel=relabel, text_rule="labels_mapped", variant=v,
                                  mode="invariance", name=cid, is_path=False, kind="txt", text_label_rules=rules,
                                  outs=(base, vout))
            if not rep.ok():
                bad.append(f"{cid}: {rep.text().splitlines()[0]}")
        out.append((f"{what}:{v}", (not bad and n > 0, f"{n} commands, {len(bad)} differ {bad[:3]} (log {log})")))
    return out


def subcommands():
    try:
        import tahoemap.cli as cli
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


def _plate0(data):
    """The label of plate index 0 (the first plate label in sorted order of the sample metadata)."""
    import pyarrow.parquet as pq
    sm = pq.read_table(os.path.join(data, "metadata", "sample_metadata.parquet"), columns=["plate"])
    return sorted(set(sm.column("plate").to_pylist()))[0]


def run(ctx):
    """run_tests discovery (integration): the default variant list to the last converted stage."""
    conv = converted(H.active_stages())
    ns = argparse.Namespace(stage=conv[-1] if conv else None, variants=None, seed=ctx.seed, genes=None,
                            zero_read_tokens=None, low_read_tokens=None, keep=False, reuse_base=True,
                            integration=ctx.integration, force_run=False, dossier=False, lookups=False,
                            unread=False)
    return run_all(ctx.workdir, ns, ctx.landed)


if __name__ == "__main__":
    sys.exit(main())
