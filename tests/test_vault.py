#!/usr/bin/env python3
"""test_vault.py - the rules of stage vault (tahoemap/vault.py; 70-surfaces 3, 8.1).

    python tests/test_vault.py [--workdir W] [--seed 0] [--out OUT] [--data DATA] [--only a,b]

Runs on the seed-0 fixture output of tests/run_tests.py (<W>/out_seed0, <W>/data_seed0) and on small frames:
every_token (paths file has every gene key; every token is in the indexes; the zero-read tie group note lists every
member with no_reads_in_source; the note count computed from the data), names (clash fixture: labels equal after
casefold, labels equal to reserved titles (Home, How to read this vault, index notes) get their key suffix, an
85-character label; CORE-12, V-6), flag_text (every id in a Flags cell or a Flags: line is a registry id; TESTS-139),
row_flags (every shown row of the gene, tie-group and module tables shows the stored ids plus the registry ids at its
keys; R5, V-2), not_run_lines ('<stage> not run' only for a stage without a stamp; V-4), r10_columns (a missing
declared column stops with the R10 text; V-5), no_review_no_seed (D3), xref_after_numbers (R1), suite_lists_off (R2;
TESTS-57, -138: a copy of the output with a suite list gives the suite_list: block), plates (every well listed, wells
without a slot under the grid, vehicle marks from wells.is_vehicle), paths_json (every key of every entity, every path
a file), stale_cleanup (VAULT-25: a stale file that cannot be removed is reported, not raised), no_mmaps_open (R11),
glance (TESTS-118), xref_reads (VAULT-52), similarity_rows (VAULT-119), twins (every shown value with a declared twin
is followed by it in every gene, tie-group, module and plate table; TESTS-140, R9, V-1), values (G3 rows equal
tables/gene_dd), orders (G3 / G4 order by z then dd, k of N), certified_indexes (the rows of the look-up indexes equal
the rows of the files that certify them), deprecated (the names html_map reads serve no review), genotype_units_block
(COMPLETENESS-3; SKIP until the genotype part exists), no_banned_words (notes and the owned sources).
"""
import argparse
import ast
import json
import os
import re
import shutil
import sys
import tempfile
import time
import types

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "vault", "kind": "unit", "required": "land"}

OWNED_SOURCES = ("tahoemap/vault.py", "tahoemap/schema_parts/vault.py")
KN_RE = re.compile(r"^(all [\d,]+|[\d,]+ of [\d,]+( \(all: [^)]+\))?)(, [\d,]+ NaN)?( \(\+\d+ tied with row \d+\))?$")
CONCEPT_TITLES = ("Probable direction", "Corrections and retractions", "Cross-fitting and circularity",
                  "FDR calibration and the inflated null", "Plate batch effects", "Readthrough spillover",
                  "Reliability and disattenuation", "Tahoe-100M", "The p21-DREAM axis", "The p53 pathway",
                  "p53 nullification in cancer cell lines")


def _V():
    import importlib
    return importlib.import_module("tahoemap.vault")


def _need_vault(ctx):
    if not ctx.out or not os.path.isdir(os.path.join(ctx.out, "vault")):
        raise H.Skip("no fixture output with a vault (run tests/run_tests.py --seed 0 first)")
    return ctx.out, os.path.join(ctx.out, "vault")


def _notes(root):
    """{relative path: text} of every Markdown note."""
    res = {}
    for r, _d, fs in os.walk(root):
        for f in fs:
            if f.endswith(".md"):
                p = os.path.join(r, f)
                with open(p, encoding="utf-8") as fh:
                    res[os.path.relpath(p, root).replace(os.sep, "/")] = fh.read()
    return res


_MEMO = {}


def _all(root):
    k = (root, os.path.getmtime(os.path.join(root, ".tahoemap-manifest.json")))
    if k not in _MEMO:
        _MEMO.clear()
        _MEMO[k] = _notes(root)
    return _MEMO[k]


def _paths(root):
    with open(os.path.join(root, ".tahoemap-paths.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _table_after(text, heading):
    """(header cells, rows of cells) of the first Markdown table after the line `heading`."""
    lines = text.split("\n")
    try:
        i = lines.index(heading)
    except ValueError:
        return None, []
    while i < len(lines) and not lines[i].startswith("|"):
        i += 1
    if i >= len(lines):
        return None, []
    head = [c.strip() for c in lines[i].strip().strip("|").split(" | ")]
    rows = []
    j = i + 2
    while j < len(lines) and lines[j].startswith("|"):
        rows.append([c.strip() for c in re.split(r"(?<!\\)\|", lines[j].strip().strip("|"))])
        j += 1
    return head, rows


def _key_of(cell):
    """The key of a key cell: 'k [[note]]' (a link with the key as text) or 'k'."""
    m = re.match(r"^(-?\d+)(?: \[\[[^\]]*\]\])?$", cell)
    return int(m.group(1)) if m else None


# ----------------------------------------------------------------------------- checks
def every_token(ctx):
    out, root = _need_vault(ctx)
    from tahoemap import common, keys
    g = keys.read(out, "gene")
    G = len(g)
    p = _paths(root)
    probs = []
    if sorted(int(k) for k in p["gene"]) != list(range(G)):
        probs.append(f"paths gene keys {len(p['gene'])} of {G}")
    idx = "".join(t for r, t in _all(root).items() if r.startswith("Indexes/Genes by col"))
    cols = [int(m.group(1)) for m in re.finditer(r"(?m)^\| (\d+) \|", idx)]
    if sorted(cols) != list(range(G)):
        probs.append(f"Genes by col rows {len(cols)} of {G}")
    zero = g[g["reads_total"] == 0]
    tie_ok = None
    if len(zero) > 1:
        first = int(zero["gene_key_tie_group"].iloc[0])
        rel = p["gene"][str(first)]
        text = _all(root).get(rel, "")
        listed = [int(m.group(1)) for m in re.finditer(r"(?m)^\| (\d+) \[\[[^\]]*\]\] \| ", text)]
        miss = sorted(set(zero["col"].astype(int)) - set(listed))
        nr = text.count("no_reads_in_source")
        tie_ok = not miss and nr >= len(zero)
        if not tie_ok:
            probs.append(f"zero-read tie group note {rel}: members missing {miss[:5]}, no_reads_in_source x{nr}")
    own = int((g["gene_key_tie_size"] <= 1).sum())
    groups = int(((g["gene_key_tie_group"] >= 0) & (g["gene_key_tie_group"] == g["col"])).sum())
    drugs = len(keys.read(out, "drug"))
    lines = len(keys.read(out, "line"))
    plates = len(keys.read(out, "plate"))
    mods = len(pd.read_parquet(os.path.join(out, "graph", "modules.parquet"), columns=["module"])) \
        if os.path.exists(os.path.join(out, "graph", "modules.parquet")) else 0
    per = _V().VAULT_NAMES_PER_INDEX
    n_idx = 2 * max(1, -(-G // per)) + 6
    want = own + groups + drugs + lines + plates + mods + n_idx + 2
    got = len(_all(root))
    if got != want:
        probs.append(f"notes {got} != {want} (genes {own} + tie groups {groups} + drugs {drugs} + lines {lines} + "
                     f"plates {plates} + modules {mods} + indexes {n_idx} + Home, How to read)")
    _ = common
    return not probs, (f"G {G}; notes {got} = {want}; zero-read tokens {len(zero)} (tie note ok: {tie_ok}); "
                       + ("; ".join(probs) if probs else "every token in paths and indexes"))


def names(ctx):
    V = _V()
    long = "X" * 85
    syms = ["ABC", "abc", "CON", long, "", "DEF", "def"]
    G = len(syms)
    c = types.SimpleNamespace(
        G=G, symbol=np.array(syms, dtype=object), tie_size=np.ones(G, dtype=int), tie_group=-np.ones(G, dtype=int),
        drugs=pd.DataFrame({"drug_rank": [0, 1, 2, 3], "drug": ["Def", "Home", "how to read this VAULT", "Zeta"]}),
        lines=pd.DataFrame({"line": [0, 1, 2]}), line_name=np.array(["L1", "l1", "Plates"], dtype=object),
        plates=pd.DataFrame({"plate": [0, 1], "plate_rank_tie_size": [1, 2]}), modules=pd.DataFrame({"module": [1]}))
    c.own_note = lambda col: True
    c.group_first = lambda col: col
    probs = []
    # V-6: a label equal to a reserved title (Home, How to read this vault, an index note) gets its key suffix and
    # the stage goes on; the reserved titles keep theirs
    try:
        titles, coll = V.assign_names(c)
    except RuntimeError as e:
        return False, f"a label equal to a reserved title stopped the names: {e}"
    for k, v in {("drug", 1): "Home (drug 1)", ("drug", 2): "how to read this VAULT (drug 2)",
                 ("line", 2): "Plates (line 2)"}.items():
        if titles.get(k) != v:
            probs.append(f"{k}: {titles.get(k)!r} != {v!r} (reserved title)")
    for t in V.reserved_titles(G):
        if titles.get(("fixed", t)) != t:
            probs.append(f"reserved title {t!r} became {titles.get(('fixed', t))!r}")
    low = [V.common.safe_filename(t).casefold() for t in titles.values()]
    if len(set(low)) != len(low):
        probs.append("titles not unique after casefold")
    c.drugs = pd.DataFrame({"drug_rank": [0, 1], "drug": ["Def", "Zeta"]})
    c.lines = pd.DataFrame({"line": [0, 1]})
    c.line_name = np.array(["L1", "l1"], dtype=object)
    titles, coll = V.assign_names(c)
    want = {("gene", 0): "ABC (col 0)", ("gene", 1): "abc (col 1)", ("gene", 2): "_CON",
            ("gene", 4): "col 4", ("gene", 5): "DEF (col 5)", ("gene", 6): "def (col 6)",
            ("drug", 0): "Def (drug 0)", ("drug", 1): "Zeta", ("line", 0): "L1 (line 0)",
            ("line", 1): "l1 (line 1)", ("plate", 0): "Plate 01", ("plate", 1): "Plate 02 (tied)",
            ("module", 1): "M1"}
    for k, v in want.items():
        if titles.get(k) != v:
            probs.append(f"{k}: {titles.get(k)!r} != {v!r}")
    t3 = titles.get(("gene", 3), "")
    if not (t3.endswith(" (col 3)") and len(t3) <= 80):
        probs.append(f"85-character label: {t3!r}")
    if not any(set(g["keys"]) == {"gene:0", "gene:1"} for g in coll):
        probs.append(f"collisions {coll}")
    if any(not re.fullmatch(r"[a-z]+:\w+", k) for g in coll for k in g["keys"]):
        probs.append("collision keys hold labels")
    return not probs, f"{len(titles)} titles, {len(coll)} clash groups; " + ("; ".join(probs) or "suffixes as 3.4")


def flag_text(ctx):
    out, root = _need_vault(ctx)
    from tahoemap import flags
    reg = flags.registry()
    bad, n = [], 0
    for rel, text in _all(root).items():
        heads = {}
        for ln in text.split("\n"):
            if ln.startswith("| ") and "Flags" in ln and ln.rstrip().endswith("|"):
                cells = [x.strip() for x in ln.strip().strip("|").split(" | ")]
                heads = {"idx": cells.index("Flags") if "Flags" in cells else None, "n": len(cells)}
                continue
            if heads.get("idx") is not None and ln.startswith("| ") and not ln.startswith("|---"):
                cells = [x.strip() for x in re.split(r"(?<!\\)\|", ln.strip().strip("|"))]
                if len(cells) == heads["n"]:
                    for fid in [x.strip() for x in cells[heads["idx"]].split(";") if x.strip()]:
                        n += 1
                        if fid not in reg:
                            bad.append(f"{rel}: {fid}")
            elif not ln.startswith("|"):
                heads = {}
    legend_bad = []
    for rel, text in _all(root).items():
        for m in re.finditer(r"(?m)^Flags: ([a-z0-9_]+): ", text):
            if m.group(1) not in reg and not rel.startswith("Home"):
                legend_bad.append(f"{rel}: {m.group(1)}")
    probs = bad[:10] + legend_bad[:10]
    return not probs, f"{n} ids in Flags cells, every one a registry id" if not probs else "; ".join(probs)


# Per table heading (start) of gene, tie-group and module notes: the registry levels of a row (key columns), and the
# file whose stored flag_ids join them ((file, key columns of the file, note columns giving those keys)).
ROW_LEVELS = (("Token", (("col",),), ("tables/genes.parquet", ("col",), ("@col",))),
              ("Drug-doses with z", (("dd", "col"),), ("tables/gene_dd.parquet", ("col", "dd"), ("@col", "dd"))),
              ("Lines, by n_dd_up", (("line", "col"),), None),
              ("Single (drug-dose, line) cells", (("dd", "col"), ("dd", "line"), ("line", "col"),
                                                  ("col", "dd", "line")), None),
              ("Single cells by stored rank", (("dd", "col"), ("dd", "line"), ("line", "col"),
                                               ("col", "dd", "line")), None),
              ("Vector space", (("col",),), ("embed/genes.parquet", ("col",), ("@col",))),
              ("Predicted z", (("dd", "col"),), ("tables/gene_dd.parquet", ("col", "dd"), ("@col", "dd"))),
              ("Partners", (("col", "gene_b"), ("gene_b", "col")),
               ("relations/gene_relations.parquet", ("col_a", "col_b"), ("@col", "col_b"))),
              ("Module M", (("module",),), ("graph/modules.parquet", ("module",), ("module",))),
              ("Members of tie group", (("col",),), ("tables/genes.parquet", ("col",), ("col",))),
              ("Members", (("col",),), ("graph/nodes.parquet", ("col",), ("col",))),
              ("Module pooled z", (("dd",),), None))


def _registry_sets(out, levels):
    """{frozenset(key columns): {key tuple in sorted key-column order: set(ids)}} of every registry flag whose
    level's key columns are one of `levels` (flags.read_set: the record, else the dense mask)."""
    from tahoemap import flags
    reg = flags.registry()
    want = {frozenset(x) for x in levels}
    res = {w: {} for w in want}
    for fid in sorted(reg):
        try:
            kc = tuple(flags.key_columns(reg[fid].level))
        except Exception:  # noqa: BLE001 - a flag of a part without a folder
            continue
        if frozenset(kc) not in want:
            continue
        try:
            df = flags.read_set(out, fid)
        except (FileNotFoundError, KeyError, OSError):
            continue
        order = sorted(kc)
        d = res[frozenset(kc)]
        for t in zip(*[df[c].astype(np.int64).to_numpy() for c in order]):
            d.setdefault(t, set()).add(fid)
    return res


def _stored_ids(out, rel, kc):
    """{key tuple: set(ids)} of a file's stored flag_ids column ({} when the file or the column is absent)."""
    import pyarrow.parquet as pq
    p = os.path.join(out, *rel.split("/"))
    if not os.path.exists(p) or "flag_ids" not in pq.read_schema(p).names:
        return {}
    t = pd.read_parquet(p, columns=list(kc) + ["flag_ids"])
    t = t[t["flag_ids"].fillna("").astype(str) != ""]
    return {tuple(int(x) for x in k): {i.strip() for i in re.split(r"[;,]", str(v)) if i.strip()}
            for *k, v in t.itertuples(index=False)}


def _row_tables(text):
    """[(heading, header cells, rows of cells, {row number: xref ids})] of the tables of a note."""
    res = []
    lines = text.split("\n")
    head = None
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("#"):
            head = ln.lstrip("#").strip()
        if ln.startswith("| ") and i + 1 < len(lines) and lines[i + 1].startswith("|---"):
            cells = [c.strip() for c in ln.strip().strip("|").split(" | ")]
            rows, j = [], i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append([c.strip() for c in re.split(r"(?<!\\)\|", lines[j].strip().strip("|"))])
                j += 1
            xr = {}
            if j < len(lines) and lines[j].startswith("Cross-reference flags: ") and lines[j] != \
                    "Cross-reference flags: none":
                for part in lines[j][len("Cross-reference flags: "):].split("; "):
                    m = re.match(r"row (\d+): (.*)$", part)
                    if m:
                        xr[int(m.group(1))] = {x.strip() for x in m.group(2).split(",") if x.strip()}
            if head is not None:
                res.append((head, cells, rows, xr))
            i = j
            continue
        i += 1
    return res


def row_flags(ctx):
    """V-2, R5, brief 1 ('rather alert'): in every gene, tie-group and module note, each shown row of the tables of
    ROW_LEVELS shows in its Flags cell plus its 'Cross-reference flags: row <n>:' entry exactly the stored flag_ids
    of the row joined with the registry ids set at the row's keys (flags.read_set of every registry flag of the
    row's levels; pair levels in both orientations)."""
    out, root = _need_vault(ctx)
    levels = {lv for _h, lvs, _s in ROW_LEVELS for lv in lvs}
    regs = _registry_sets(out, levels)
    stored = {}
    for _h, _l, st in ROW_LEVELS:
        if st and st[0] not in stored:
            stored[st[0]] = _stored_ids(out, st[0], st[1])
    bad, n_rows, n_ids, per = [], 0, 0, {}
    for rel, text in _all(root).items():
        if not rel.startswith(("Genes/", "Modules/")) or rel.endswith(".canvas"):
            continue
        m = re.search(r"(?m)^col: (\d+)$", text)
        note_col = int(m.group(1)) if m else None
        for head, cells, rows, xr in _row_tables(text):
            spec = next(((h, lv, st) for h, lv, st in ROW_LEVELS if head.startswith(h)), None)
            if spec is None:
                continue
            h, lvs, st = spec
            if "Flags" not in cells:
                bad.append(f"{rel} '{head[:40]}': no Flags column ({len(rows)} rows)")
                continue
            fi = cells.index("Flags")
            for r_i, r in enumerate(rows, start=1):
                if len(r) != len(cells):
                    bad.append(f"{rel} '{head[:30]}' row {r_i}: {len(r)} cells, header {len(cells)}")
                    continue

                def key(c, r=r):
                    if c == "@col" or (c == "col" and "col" not in cells):
                        return note_col
                    if c == "gene_b":
                        return _key_of(r[cells.index("col_b")])
                    return _key_of(r[cells.index(c)]) if c in cells else None
                want = set()
                for lv in lvs:
                    kv = [key(c) for c in lv]
                    if any(v is None for v in kv):
                        continue
                    ks = dict(zip(lv, kv))
                    if lv == ("gene_b", "col"):          # the pair in the other orientation
                        ks = {"col": ks["gene_b"], "gene_b": ks["col"]}
                    want |= regs[frozenset(lv)].get(tuple(ks[c] for c in sorted(lv)), set())
                if st:
                    kv = [key(c) for c in st[2]]
                    if all(v is not None for v in kv):
                        want |= stored[st[0]].get(tuple(kv), set())
                got = {x.strip() for x in r[fi].split(";") if x.strip()} | xr.get(r_i, set())
                n_rows += 1
                n_ids += len(got)
                per[h] = per.get(h, 0) + 1
                if got != want:
                    bad.append(f"{rel} '{head[:30]}' row {r_i}: shown {sorted(got)[:4]}, at its keys "
                               f"{sorted(want)[:4]}")
    detail = f"{n_rows} rows ({', '.join(f'{k} {v}' for k, v in sorted(per.items()))}); {n_ids} ids"
    return not bad, (detail + ", each row's ids = stored + registry ids at its keys" if not bad
                     else f"{len(bad)} problem(s): " + "; ".join(bad[:5]) + f" ({detail})")


def not_run_lines(ctx):
    """V-4, R10: a note says '0 of 0 rows: <stage> not run' only when the stage has no stamp; a token without rows in
    a file that exists gets its section with 'all 0' and the file named (G6: the tokens without drug_line_top rows)."""
    out, root = _need_vault(ctx)
    from tahoemap import common
    bad, n_lines, stages = [], 0, {}
    for rel, text in _all(root).items():
        for m in re.finditer(r"(?m)^0 of 0 rows: ([a-z_]+) not run$", text):
            st = m.group(1)
            n_lines += 1
            if st not in stages:
                stages[st] = bool(common.read_stamp(out, st)) if st in common.STAGES else None
            if stages[st]:
                bad.append(f"{rel}: '0 of 0 rows: {st} not run' but {st} ran")
    dlt = os.path.join(out, "tables", "drug_line_top.parquet")
    n_empty = 0
    if os.path.exists(dlt):
        have = set(pd.read_parquet(dlt, columns=["col"])["col"].astype(int))
        p = _paths(root)
        head = "## Single (drug-dose, line) cells, direction up then down, by stored rank"
        for k, rel in p["gene"].items():
            if int(k) in have or "/tie groups/" in rel:
                continue
            text = _all(root)[rel]
            part = text.split(head + "\n", 1)
            if len(part) != 2:
                bad.append(f"{rel}: no G6 section")
                continue
            n_empty += 1
            body = part[1].split("\n## ", 1)[0]
            if not body.startswith("all 0\n") or f"N = rows of col {k} in tables/drug_line_top.parquet" not in body:
                bad.append(f"{rel}: G6 of a token without rows: {body.split(chr(10), 1)[0]!r}")
    if not n_empty and os.path.exists(dlt):
        raise H.Skip("every token has drug_line_top rows in this output (no empty G6 to check)")
    return not bad, (f"{n_lines} 'not run' lines, each of a stage without a stamp {sorted(stages)}; {n_empty} G6 "
                     "sections of tokens without drug_line_top rows say 'all 0' with the file"
                     if not bad else f"{len(bad)} problem(s): " + "; ".join(bad[:5]))


def r10_columns(ctx):
    """V-5, R10: the vault's own reads are checked against the FileSpecs: a copy of the output whose
    tables/gene_dd.parquet lacks lfc_W0 stops with '<rel> has no column lfc_W0: tables version <v>; rerun tables';
    an unreadable tables/gene_dd_parts.json raises instead of changing the blocks."""
    out, root = _need_vault(ctx)
    import pyarrow.parquet as pq
    V = _V()
    S = __import__("tahoemap.surfaces", fromlist=["x"])
    tmp = tempfile.mkdtemp(prefix="vault_r10_")
    probs = []
    try:
        cp = os.path.join(tmp, "out")
        _link_copy(out, cp, skip=("vault",))
        rel = os.path.join(cp, "tables", "gene_dd.parquet")
        pf = pq.ParquetFile(rel)
        keep = [c for c in pf.schema_arrow.names if c != "lfc_W0"]
        w = pq.ParquetWriter(rel + ".new", pf.schema_arrow.remove(pf.schema_arrow.get_field_index("lfc_W0")))
        try:
            for i in range(pf.metadata.num_row_groups):
                w.write_table(pf.read_row_group(i, columns=keep))
        finally:
            w.close()
            del pf
        os.replace(rel + ".new", rel)            # a new file: the hard-linked original is untouched
        c = V.Ctx(cp)
        v = V.Vault(cp, argparse.Namespace(site_url="", out=cp))
        msg = ""
        try:
            V.GeneNotes(v, c)
        except S.InputError as e:
            msg = str(e)
        if not re.fullmatch(r"tables/gene_dd\.parquet has no column lfc_W0: tables version \d+; rerun tables", msg):
            probs.append(f"gene_dd without lfc_W0: {msg or 'no stop'}")
        pj = os.path.join(cp, "tables", "gene_dd_parts.json")
        if os.path.exists(pj):
            os.remove(pj)
            with open(pj, "w", encoding="utf-8") as fh:
                fh.write("{")
            shutil.copy2(os.path.join(out, "tables", "gene_dd.parquet"), rel + ".new")
            os.replace(rel + ".new", rel)
            raised = False
            try:
                V.GeneNotes(v, V.Ctx(cp)).run()
            except ValueError:
                raised = True
            if not raised:
                probs.append("an unreadable gene_dd_parts.json did not raise")
    finally:
        H.remove_tree(tmp)
    return not probs, ("gene_dd without lfc_W0 stops with the R10 text; an unreadable parts file raises" if not probs
                       else "; ".join(probs))


def no_review_no_seed(ctx):
    probs = []
    for d in ("tahoemap/review", "tahoemap/vault_seed"):
        p = os.path.join(REPO, *d.split("/"))
        if os.path.isdir(p):
            left = [f for r, _ds, fs in os.walk(p) for f in fs if "__pycache__" not in r]
            if left:
                probs.append(f"{d}: {len(left)} files")
    root = os.path.join(ctx.out, "vault") if ctx.out else ""
    if root and os.path.isdir(root):
        titles = {os.path.splitext(os.path.basename(r))[0] for r in _all(root)}
        hit = sorted(titles & set(CONCEPT_TITLES))
        if hit:
            probs.append(f"concept notes {hit}")
        if os.path.isdir(os.path.join(root, "Concepts")):
            probs.append("folder Concepts")
    return not probs, "no review layer, no seed folder, no concept note" if not probs else "; ".join(probs)


def xref_after_numbers(ctx):
    out, root = _need_vault(ctx)
    bad, n = [], 0
    for rel, text in _all(root).items():
        lines = text.split("\n")
        first = next((i for i, ln in enumerate(lines) if ln.startswith("Cross-reference:")), None)
        if first is None:
            continue
        n += 1
        for ln in lines[first:]:
            if ln.startswith("## ") and "Cross-reference" not in ln and not ln.startswith("## suite_list:") \
                    and not rel.startswith("Indexes/"):
                bad.append(f"{rel}: '{ln[:60]}' after the first Cross-reference line")
                break
    return not bad, f"{n} notes with cross-reference blocks after the numbers" if not bad else "; ".join(bad[:5])


def suite_lists_off(ctx):
    out, root = _need_vault(ctx)
    hits = [r for r, t in _all(root).items() if "suite_list:" in t]
    info = json.load(open(os.path.join(out, "xref", "info.json"), encoding="utf-8")) \
        if os.path.exists(os.path.join(out, "xref", "info.json")) else {}
    if info.get("with_suite_lists"):
        return bool(hits), f"run with suite lists: {len(hits)} notes hold suite_list: blocks"
    if hits:
        return False, f"suite_list: blocks without the option: {hits[:5]}"
    # with the option: a copy of the output whose xref info records it and holds a suite drug-class table
    tmp = tempfile.mkdtemp(prefix="vault_suite_")
    try:
        cp = os.path.join(tmp, "out")
        _link_copy(out, cp, skip=("vault",))
        xi = os.path.join(cp, "xref", "info.json")
        d = dict(info)
        d["with_suite_lists"] = True
        os.remove(xi)
        with open(xi, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        drugs = pd.read_parquet(os.path.join(out, "atlas", "effects", "keys", "drugs.parquet"), columns=["drug_rank"])
        pd.DataFrame({"drug_rank": drugs["drug_rank"].astype("int32"), "class": "list A",
                      "source": "suite"}).to_parquet(os.path.join(cp, "xref", "crossref",
                                                                  "suite_drug_classes.parquet"))
        V = _V()
        S = __import__("tahoemap.surfaces", fromlist=["x"])
        S._ctx_cached.cache_clear()
        info2 = V.run_stage(cp, argparse.Namespace(site_url="", out=cp))
        on = [r for r, t in _notes(os.path.join(cp, "vault")).items()
              if r.startswith("Drugs/") and "## suite_list:drug_classes" in t]
        maps = S.OPEN_MAPS
    finally:
        H.remove_tree(tmp)
    n_dr = len(drugs)
    ok = len(on) == n_dr and maps == 0
    return ok, (f"no suite_list: block in {len(_all(root))} notes without the option; with the option "
                f"{len(on)} of {n_dr} drug notes hold suite_list:drug_classes; files {info2.get('files_total')}; "
                f"maps open {maps}")


def _link_copy(src, dst, skip=()):
    for r, ds, fs in os.walk(src):
        rel = os.path.relpath(r, src)
        if rel.split(os.sep)[0] in skip:
            ds[:] = []
            continue
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for f in fs:
            a, b = os.path.join(r, f), os.path.join(dst, rel, f)
            try:
                os.link(a, b)
            except OSError:
                shutil.copy2(a, b)


def plates(ctx):
    out, root = _need_vault(ctx)
    w = pd.read_parquet(os.path.join(out, "tables", "wells.parquet"))
    p = _paths(root)
    probs, n_rows, n_noslot, n_v = [], 0, 0, 0
    for pk, rel in p["plate"].items():
        text = _all(root)[rel]
        head, rows = _table_after(text, "## Wells, by w")
        ws = [_key_of(r[0]) if head else None for r in rows]
        mine = w[w["plate"].astype(int) == int(pk)]
        if sorted(x for x in ws if x is not None) != sorted(mine["w"].astype(int).tolist()):
            probs.append(f"plate {pk}: {len(ws)} well rows, {len(mine)} wells")
        n_rows += len(ws)
        bad_slot = mine[(mine["slot"].isna()) | (mine["slot"] < 0)] if "slot" in mine else mine.iloc[:0]
        n_noslot += len(bad_slot)
        m = re.search(r"(?m)^Wells without a slot: (\d+)", text)
        if not m or int(m.group(1)) != len(bad_slot):
            probs.append(f"plate {pk}: wells without a slot line")
        nv = sum(ln.count(" (v)") for ln in text.split("\n") if re.match(r"^\| [A-H] \|", ln))
        n_v += nv
        if "is_vehicle" in mine and nv != int(mine["is_vehicle"].astype(bool).sum()) - len(
                bad_slot[bad_slot["is_vehicle"].astype(bool)] if len(bad_slot) else []):
            probs.append(f"plate {pk}: {nv} vehicle marks, {int(mine['is_vehicle'].sum())} vehicle wells")
    if n_rows != len(w):
        probs.append(f"{n_rows} well rows of {len(w)} wells")
    return not probs, (f"{n_rows} of {len(w)} wells listed; {n_noslot} without a slot; {n_v} vehicle marks"
                       + ("; " + "; ".join(probs[:5]) if probs else ""))


def paths_json(ctx):
    out, root = _need_vault(ctx)
    from tahoemap import keys
    p = _paths(root)
    probs = []
    for ent, kcol in (("gene", "col"), ("drug", "drug_rank"), ("dd", "dd"), ("line", "line"), ("plate", "plate")):
        n = len(keys.read(out, ent, [kcol]))
        if sorted(int(k) for k in p.get(ent, {})) != list(range(n)):
            probs.append(f"{ent}: {len(p.get(ent, {}))} keys of {n}")
    missing = []
    for ent in ("gene", "drug", "dd", "line", "plate", "module"):
        for k, v in p.get(ent, {}).items():
            f = v.split("#")[0]
            if not os.path.isfile(os.path.join(root, *f.split("/"))):
                missing.append(f"{ent} {k}: {v}")
    anchors = 0
    for k, v in p.get("dd", {}).items():
        f, _h, a = v.partition("#")
        if f"\n## {a}\n" not in _all(root).get(f, ""):
            missing.append(f"dd {k}: heading {a} not in {f}")
        anchors += 1
    probs += missing[:10]
    return not probs, (f"{sum(len(p.get(e, {})) for e in ('gene', 'drug', 'dd', 'line', 'plate', 'module'))} keys, "
                       f"every path a file, {anchors} dose headings" + ("; " + "; ".join(probs) if probs else ""))


def stale_cleanup(ctx):
    V = _V()
    from tahoemap import common
    tmp = tempfile.mkdtemp(prefix="vault_stale_")
    real_rename, real_remove = os.rename, common.remove_file
    try:
        final, new = os.path.join(tmp, "vault"), os.path.join(tmp, "vault.tmp")
        os.makedirs(os.path.join(final, "Genes"))
        os.makedirs(os.path.join(new, "Genes"))
        for rel, txt in (("Genes/a.md", "old a"), ("Genes/stale.md", "stale"), ("Genes/locked.md", "locked")):
            with open(os.path.join(final, *rel.split("/")), "w", encoding="utf-8") as fh:
                fh.write(txt)
        with open(os.path.join(final, V.MANIFEST), "w", encoding="utf-8") as fh:
            json.dump({"files": [{"path": p} for p in ("Genes/a.md", "Genes/stale.md", "Genes/locked.md")]}, fh)
        for rel, txt in (("Genes/a.md", "new a"), (V.MANIFEST, json.dumps({"files": [{"path": "Genes/a.md"}]}))):
            with open(os.path.join(new, *rel.split("/")), "w", encoding="utf-8") as fh:
                fh.write(txt)

        def rename(a, b):
            if os.path.abspath(a) == os.path.abspath(final):
                raise PermissionError("a program holds a handle inside the folder")
            return real_rename(a, b)

        def remove(p):
            if p.endswith("locked.md"):
                raise PermissionError("in use")
            return real_remove(p)
        os.rename, common.remove_file = rename, remove
        try:
            res = V.swap_in(new, final)
        finally:
            os.rename, common.remove_file = real_rename, real_remove
        with open(os.path.join(final, "Genes", "a.md"), encoding="utf-8") as fh:
            a_new = fh.read() == "new a"
        stale_gone = not os.path.exists(os.path.join(final, "Genes", "stale.md"))
        locked = [x["path"] for x in res["stale_not_removed"]]
        ok = res["how"] == "in place" and a_new and stale_gone and locked == ["vault/Genes/locked.md"] and \
            not os.path.exists(new)
        return ok, (f"fallback {res['how']}: new file moved {a_new}, stale removed {stale_gone}, not removed "
                    f"{locked}, tmp removed {not os.path.exists(new)}")
    finally:
        os.rename, common.remove_file = real_rename, real_remove
        H.remove_tree(tmp)


def no_mmaps_open(ctx):
    out, root = _need_vault(ctx)
    V = _V()
    S = __import__("tahoemap.surfaces", fromlist=["x"])
    before = S.OPEN_MAPS
    c = V.Ctx(out)
    v = V.Vault(out, argparse.Namespace(site_url="", out=out))
    v.tmp = tempfile.mkdtemp(prefix="vault_maps_")
    try:
        gn = V.GeneNotes(v, c)
        gn.block(0, min(31, c.G - 1))
        v.plate_notes(c)
        v.module_notes(c)
        after = S.OPEN_MAPS
    finally:
        H.remove_tree(v.tmp)
    return after == before == 0, f"OPEN_MAPS {before} before, {after} after gene notes, plates and modules"


def glance(ctx):
    out, root = _need_vault(ctx)
    p = _paths(root)
    bad, n = [], 0
    for k, rel in list(p["gene"].items())[:200]:
        text = _all(root)[rel]
        if "## At a glance" not in text:
            bad.append(f"{rel}: no At a glance")
            continue
        g = text.split("## At a glance", 1)[1].split("\n## ", 1)[0]
        n += 1
        for want in ("### Counts over every drug-dose", "### Drug-doses with z > 0: first",
                     "### Drug-doses with z < 0: first"):
            if want not in g and "0 of 0 rows" not in g:
                bad.append(f"{rel}: {want}")
        kn = [ln for ln in g.split("\n") if KN_RE.match(ln)]
        if len(kn) < 3:
            bad.append(f"{rel}: {len(kn)} k-of-N lines")
    return not bad, f"{n} At a glance blocks" + ("; " + "; ".join(bad[:5]) if bad else "")


def xref_reads(ctx):
    from tahoemap import xref_registry
    src = open(os.path.join(REPO, "tahoemap", "vault.py"), encoding="utf-8").read()
    rels = sorted(set(re.findall(r"\"((?:reference|xref)/[A-Za-z0-9_./*-]+)\"", src)))
    bad = [r for r in rels if xref_registry.covering_use("tahoemap.vault", r) is None]
    direct = [ln.strip() for ln in src.split("\n") if re.search(r"read_parquet\([^)]*(reference|xref)/", ln)]
    ok = not bad and not direct
    return ok, f"{len(rels)} reference / xref paths named, each covered by the XrefUse of tahoemap.vault" if ok \
        else f"not covered {bad}; direct reads {direct[:3]}"


def similarity_rows(ctx):
    out, root = _need_vault(ctx)
    p = _paths(root)
    sim = os.path.join(out, "embed", "drug_similarity.parquet")
    if not os.path.exists(sim):
        raise H.Skip("embed/drug_similarity.parquet absent")
    of = pd.read_parquet(sim, columns=["dd", "of_n"]).groupby("dd")["of_n"].first()
    bad, n = [], 0
    for k, v in list(p["dd"].items())[:60]:
        f = v.split("#")[0]
        text = _all(root)[f]
        m = re.search(rf"(?m)^### dd {k}: Drug-doses by cos_pooled, by rank\n(.*)$", text)
        if not m:
            bad.append(f"dd {k}: no P6 section")
            continue
        n += 1
        want = of.get(int(k))
        if want is not None and f"of {int(want):,}" not in m.group(1) and f"all {int(want):,}" not in m.group(1):
            bad.append(f"dd {k}: '{m.group(1)}' (of_n {want})")
    return not bad, f"{n} P6 sections with k of of_n" + ("; " + "; ".join(bad[:5]) if bad else "")


# The source files of the vault's own tables, by the start of their heading (V-1: every table of every gene, tie-group,
# module and plate note): the twins are those the FileSpecs declare (role twin, twin_of); arrays by TWIN_PAIRS.
TABLE_SOURCES = (("Token", ("atlas/effects/keys/genes.parquet", "tables/genes.parquet")),
                 ("Members of tie group", ("atlas/effects/keys/genes.parquet", "tables/genes.parquet")),
                 ("Drug-doses with z", ("tables/gene_dd.parquet",)),
                 ("Lines, by n_dd_up", ("tables/line_effects.parquet",)),
                 ("Single (drug-dose, line) cells", ("tables/drug_line_top.parquet",)),
                 ("Single cells by stored rank", ("tables/drug_line_top.parquet",)),
                 ("Vector space", ("embed/genes.parquet", "graph/nodes.parquet")),
                 ("Predicted z", ("tables/gene_dd.parquet",)),
                 ("Partners", ("relations/gene_relations.parquet",)),
                 ("Module M", ("graph/modules.parquet",)),
                 ("Members", ("graph/nodes.parquet",)),
                 ("Module pooled z", ()), ("Lines, by module_line_spread", ()),
                 ("Plate-dose groups", ("tables/plate_dose_groups.parquet",)),
                 ("Plate", ("tables/plates.parquet",)), ("Wells, by w", ("tables/wells.parquet",)),
                 ("Cross-reference: published S / G2M", ("xref/effects/genes.parquet",)),
                 ("Cross-reference: identity", ("reference/genes.parquet",)),
                 ("Cross-reference: the partners of G8", ("xref/crossref/gene_pairs.parquet",)),
                 ("Cross-reference: cc_share", ()), ("Cross-reference", ()), ("suite_list:", ()))
TWIN_PAIRS = {"module_pooled_z": ("module_pooled_z_unscaled",), "W2_median_over_genes": ("W1_median_over_genes",)}
LABEL_COLS = ("drug", "dose", "cell_name", "symbol", "b_symbol", "other_drug", "other_dose")


def _tables(text):
    """[(heading text, header cells)] of every Markdown table of a note (the heading above it)."""
    res, head = [], None
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if ln.startswith("#"):
            head = ln.lstrip("#").strip()
        elif ln.startswith("| ") and i + 1 < len(lines) and lines[i + 1].startswith("|---") and head is not None:
            cells = [c.strip() for c in ln.strip().strip("|").split(" | ")]
            res.append((head, [c[len("Xref "):] if c.startswith("Xref ") else c for c in cells]))
    return res


def _twin_specs(rels):
    """{column: (twins, allowed between)} of the FileSpecs of rels: the twins of a column in FileSpec order (the
    columns with twin_of, role twin or xref), and the columns that may stand between a value and its twins (its
    twins, key_ref / tie / label columns, the display companion q_x of log10_q_x and its twins)."""
    from tahoemap import schema
    tw, side = {}, set(LABEL_COLS)
    for rel in rels:
        try:
            cols = schema.spec(rel).columns
        except Exception:  # noqa: BLE001 - a file without a FileSpec: no twin to check
            continue
        for c in cols:
            if c.twin_of:
                tw.setdefault(c.twin_of, []).append(c.name)
            if c.role in ("key_ref", "tie", "label"):
                side.add(c.name)
    def companions(c):          # a q value is shown as log10_q_x and q_x side by side (R8)
        return {c[len("log10_"):]} if c.startswith("log10_") else {"log10_" + c}
    res = {}
    for v, ts in tw.items():
        allowed = set(ts) | side | companions(v)
        for t in ts:
            allowed |= companions(t)
        res[v] = (tuple(ts), allowed)
    for v, ts in TWIN_PAIRS.items():
        res[v] = (ts, set(ts) | side)
    return res


def twins(ctx):
    """V-1, R9, D1: in every table of every gene, tie-group, module and plate note, each shown column with a
    declared twin is followed by its twins (the first twin or the display companion next; between a value and its
    twins only twins, key_ref, tie and label columns)."""
    out, root = _need_vault(ctx)
    cache = {}
    bad, n_tab, n_val = [], 0, 0
    unknown = set()
    for rel, text in _all(root).items():
        if not rel.startswith(("Genes/", "Modules/", "Plates/")):
            continue
        for head, cells in _tables(text):
            src = next((s for pre, s in TABLE_SOURCES if head.startswith(pre)), None)
            if src is None:
                unknown.add(head.split(",")[0][:40])
                continue
            if src not in cache:
                cache[src] = _twin_specs(src)
            spec = cache[src]
            n_tab += 1
            for i, c in enumerate(cells):
                if c not in spec:
                    continue
                ts, allowed = spec[c]
                n_val += 1
                run, j = [], i + 1
                while j < len(cells) and cells[j] in allowed:
                    run.append(cells[j])
                    j += 1
                miss = [t for t in ts if t not in run]
                if miss:
                    bad.append(f"{rel} '{head[:40]}': {c} without {', '.join(miss)} after it")
    unknown = {u for u in unknown if not u.startswith(("Counts", "Pooled response counts", "Slots"))}
    if unknown:
        bad.append(f"tables of no known source: {sorted(unknown)[:5]}")
    return not bad, (f"{n_tab} tables, {n_val} shown values with declared twins, each followed by its twins"
                     if not bad else f"{len(bad)} problem(s): " + "; ".join(bad[:6]))


def _union_twins(skip=("tables/drug_effects.parquet",)):
    """{column: twins declared for it in every FileSpec that holds it} over every FileSpec but `skip` (the legacy
    drug_effects table repeats value names without twins), with the allowed-between columns of _twin_specs."""
    from tahoemap import schema
    sch = schema._merged_parts()
    per, side = {}, set(LABEL_COLS)
    for sp in sch.specs:
        if sp.path in skip:
            continue
        tw = {}
        for c in sp.columns:
            if c.twin_of:
                tw.setdefault(c.twin_of, []).append(c.name)
            if c.role in ("key_ref", "tie", "label"):
                side.add(c.name)
        for c in sp.columns:
            per.setdefault(c.name, []).append(tuple(tw.get(c.name, ())))
    res = {}
    for v, lists in per.items():
        common_t = set(lists[0]).intersection(*map(set, lists[1:])) if lists else set()
        ts = tuple(t for t in lists[0] if t in common_t)
        if ts:
            allowed = set(ts) | side | {v[len("log10_"):] if v.startswith("log10_") else "log10_" + v}
            for t in ts:
                allowed.add(t[len("log10_"):] if t.startswith("log10_") else "log10_" + t)
            res[v] = (ts, allowed)
    return res


def twins_surfaces(ctx):
    """V-1 for the drug and line notes, whose sections the surfaces builders make (owner surfaces-base): each shown
    column whose twins every FileSpec holding it declares is followed by them (as twins). FAIL until request vault--7
    is applied (the drug_line_response, drugs and drug_line_top sections of tahoemap/surfaces.py)."""
    out, root = _need_vault(ctx)
    spec = _union_twins()
    bad, n_tab, n_val = {}, 0, 0
    for rel, text in _all(root).items():
        if not rel.startswith(("Drugs/", "Cell lines/")):
            continue
        for head, cells in _tables(text):
            n_tab += 1
            for i, c in enumerate(cells):
                if c not in spec:
                    continue
                ts, allowed = spec[c]
                n_val += 1
                run, j = [], i + 1
                while j < len(cells) and cells[j] in allowed:
                    run.append(cells[j])
                    j += 1
                for t in ts:
                    if t not in run:
                        k = (rel.split("/")[0], re.sub(r"\d+", "#", head)[:50], c, t)
                        bad[k] = bad.get(k, 0) + 1
    if not bad:
        return True, (f"{n_tab} drug and line note tables, {n_val} shown values with declared twins, each followed "
                      "by them")
    items = sorted(bad.items(), key=lambda kv: -kv[1])
    return False, (f"{len(bad)} (section, value) pairs without their twins (request vault--7, surfaces-base): "
                   + "; ".join(f"{k[0]} '{k[1]}': {k[2]} without {k[3]} x{v}" for k, v in items[:6]))


def values(ctx):
    out, root = _need_vault(ctx)
    from tahoemap import common
    p = _paths(root)
    gd_parts = os.path.join(out, "tables", "gene_dd_parts.json")
    if not os.path.exists(gd_parts):
        raise H.Skip("tables/gene_dd.parquet is not partitioned in this output")
    bad, n = [], 0
    for k in list(p["gene"])[:40]:
        col = int(k)
        text = _all(root)[p["gene"][k]]
        head, rows = _table_after(text, "## Drug-doses with z > 0, by z descending, then dd")
        if not head or not rows:
            continue
        t = common.read_rows(out, "tables/gene_dd.parquet", ["dd", "z", "lfc"], keys=[col])
        z = dict(zip(t["dd"].astype(int), t["z"].astype(float)))
        for r in rows:
            dd = _key_of(r[head.index("dd")])
            v = float(r[head.index("z")])
            n += 1
            if dd is None or abs(v - z[dd]) > 0.006 * max(1.0, abs(z[dd])):
                bad.append(f"col {col} dd {dd}: {v} vs {z.get(dd)}")
    return not bad, f"{n} G3 values equal tables/gene_dd.parquet (3 significant digits)" + (
        "; " + "; ".join(bad[:5]) if bad else "")


def orders(ctx):
    out, root = _need_vault(ctx)
    p = _paths(root)
    bad, n = [], 0
    for k in list(p["gene"])[:150]:
        text = _all(root)[p["gene"][k]]
        for title, desc in (("## Drug-doses with z > 0, by z descending, then dd", True),
                            ("## Drug-doses with z < 0, by z ascending, then dd", False)):
            head, rows = _table_after(text, title)
            if not head or not rows:
                continue
            kn = text.split(title + "\n", 1)[1].split("\n", 1)[0]
            if not KN_RE.match(kn):
                bad.append(f"col {k}: k-of-N line {kn!r}")
            vals = [(float(r[head.index("z")]), _key_of(r[head.index("dd")])) for r in rows]
            keyed = sorted(vals, key=lambda t: ((-t[0] if desc else t[0]), t[1]))
            n += 1
            if [v[1] for v in keyed] != [v[1] for v in vals] and \
                    [round(v[0], 2) for v in keyed] != [round(v[0], 2) for v in vals]:
                bad.append(f"col {k}: order")
    return not bad, f"{n} z lists in order (z, then dd) with k of N" + ("; " + "; ".join(bad[:5]) if bad else "")


def certified_indexes(ctx):
    out, root = _need_vault(ctx)
    notes = _all(root)
    p = _paths(root)

    def rows(prefix):
        res = []
        for r, t in notes.items():
            if r.startswith(prefix):
                res += [ln for ln in t.split("\n") if re.match(r"^\| [^-]", ln) and not ln.startswith("| col |")]
        return sorted(res)
    probs = []
    if rows("Indexes/Genes A-Z") != rows("Indexes/Genes by col"):
        probs.append("Genes A-Z rows differ from Genes by col rows")
    for name, ent in (("Indexes/Drugs.md", "drug"), ("Indexes/Cell lines.md", "line")):
        ks = sorted(int(m.group(1)) for m in re.finditer(r"(?m)^\| [^|]* \| (\d+) \| \[\[", notes.get(name, "")))
        if ks != sorted(int(k) for k in p[ent]):
            probs.append(f"{name}: {len(ks)} keys, paths {len(p[ent])}")
    return not probs, "Genes A-Z = Genes by col rows; Drugs and Cell lines = the paths keys" if not probs \
        else "; ".join(probs)


def links(ctx):
    out, root = _need_vault(ctx)
    notes = _all(root)
    titles = {os.path.splitext(os.path.basename(r))[0] for r in notes}
    canv = {os.path.basename(r) for r in os.listdir(os.path.join(root, "Modules")) if r.endswith(".canvas")} \
        if os.path.isdir(os.path.join(root, "Modules")) else set()
    heads = {}
    bad, n = [], 0
    for rel, text in notes.items():
        for m in re.finditer(r"\[\[([^\]|\\#]*)(#[^\]|\\]*)?(?:\\?\|[^\]]*)?\]\]", text):
            tgt, anchor = m.group(1), (m.group(2) or "")[1:]
            n += 1
            if not tgt:
                if anchor and f"## {anchor}" not in text:
                    bad.append(f"{rel}: [[#{anchor}]]")
                continue
            if tgt not in titles and tgt not in canv:
                bad.append(f"{rel}: [[{tgt}]]")
                continue
            if anchor:
                f = next((r for r in notes if os.path.splitext(os.path.basename(r))[0] == tgt), None)
                if f not in heads:
                    heads[f] = set(re.findall(r"(?m)^#+ (.*)$", notes[f]))
                if anchor not in heads[f]:
                    bad.append(f"{rel}: [[{tgt}#{anchor}]]")
    return not bad, f"{n} links in {len(notes)} notes, every target a note title (and heading)" + (
        "; unresolved: " + "; ".join(bad[:8]) if bad else "")


def explorer_links(ctx):
    out, root = _need_vault(ctx)
    from tahoemap import links as LK
    p = _paths(root)
    rel = p["gene"]["0"]
    text = _all(root)[rel]
    m = re.search(r"(?m)^Explorer: (.*)$", text)
    site = LK.site_url(None)
    want = LK.gene(site, 0) if site else None
    ok = bool(m) and (want is None or m.group(1) == want)
    return ok, f"gene note {rel}: 'Explorer: {m.group(1) if m else ''}' (site {site!r}; links.gene by key)"


def home(ctx):
    out, root = _need_vault(ctx)
    text = _all(root).get("Home.md", "")
    probs = []
    for want in ("## Stages", "## Counts", "## Modules, by n_genes descending, then module"):
        if want not in text:
            probs.append(f"no '{want}'")
    kn = text.split("## Modules, by n_genes descending, then module\n", 1)
    if len(kn) == 2 and not KN_RE.match(kn[1].split("\n", 1)[0]):
        probs.append(f"module list line {kn[1].split(chr(10), 1)[0]!r}")
    if re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", text) or os.path.abspath(out) in text:
        probs.append("a time or the absolute run folder in Home")
    return not probs, "Home: stages, counts, modules by n_genes with k of N, no time, no absolute path" if not probs \
        else "; ".join(probs)


def frontmatter_values(ctx):
    """Every frontmatter value is one plain value or a list (no printed table object), and a line note's ids equal
    the line keys table."""
    out, root = _need_vault(ctx)
    import pandas as pd
    probs, n = [], 0
    for rel, text in _all(root).items():
        if not text.startswith("---\n"):
            continue
        for ln in text.split("\n---\n", 1)[0].split("\n")[1:]:
            n += 1
            if "\\n" in ln or re.search(r"\bdtype: |\bName: ", ln):
                probs.append(f"{rel}: {ln[:80]!r}")
    keys = pd.read_parquet(os.path.join(out, "atlas", "effects", "keys", "lines.parquet"))
    cols = [c for c in ("cell_line_id", "depmap_id") if c in keys.columns]
    lines_ok = 0
    for rel, text in _all(root).items():
        m = re.search(r"(?m)^line: (\d+)$", text) if rel.startswith("Cell lines/") else None
        if not m:
            continue
        row = keys.iloc[int(m.group(1))]
        for c in cols:
            v = row[c]
            if v is not None and v == v and f'{c}: "{v}"' not in text and f"{c}: {v}" not in text:
                probs.append(f"{rel}: {c} is not {v!r}")
        lines_ok += 1
    return not probs, (f"{n} frontmatter lines, every value plain; {lines_ok} line notes with {cols} of the keys table"
                       if not probs else f"{len(probs)} problem(s): " + "; ".join(probs[:5]))


def deprecated(ctx):
    V = _V()
    ok = V.review_fingerprint(ctx.out or ".") is None and V.review_connections(ctx.out or ".") == [] and \
        V.verdict_label({}) == ("", "")
    return ok, "review_fingerprint None, review_connections [], verdict_label ('', '') for the legacy html_map"


def genotype_units_block(ctx):
    out, root = _need_vault(ctx)
    from tahoemap import schema, surface_parts
    if surface_parts.section("X9") is None or "validate-genotype" not in schema.landed_packages():
        raise H.Skip("the genotype part (validate-genotype, round 6) has not landed: X9 prints 0 of 0 rows")
    units = os.path.join(out, "xref", "genotype", "units.parquet")
    if not os.path.exists(units):
        raise H.Skip("xref/genotype/units.parquet absent")
    p = _paths(root)
    n = sum(1 for _k, rel in p["line"].items() if "Cross-reference: genotype definitions and units" in _all(root)[rel])
    return n == len(p["line"]), f"{n} of {len(p['line'])} line notes hold the X9 block"


def no_banned_words(ctx):
    from tahoemap import common
    probs, n = [], 0
    for rel in OWNED_SOURCES:
        src = open(os.path.join(REPO, *rel.split("/")), encoding="utf-8").read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value in _V().DEPRECATED:
                    continue
                hits = common.banned_hits(node.value)
                if hits:
                    probs.append(f"{rel}:{getattr(node, 'lineno', 0)}: {hits[0][0]}")
        n += 1
    if ctx.out and os.path.isdir(os.path.join(ctx.out, "vault")):
        for rel, text in _all(os.path.join(ctx.out, "vault")).items():
            hits = common.banned_hits(_drop_xref_rows(text))
            if hits:
                probs.append(f"{rel}: {hits[0][0]}")
            n += 1
    return not probs, f"{n} sources and notes, 0 hits outside cross-reference spans" if not probs \
        else "; ".join(probs[:8])


def _drop_xref_rows(text):
    """The text without its cross-reference spans (R1: source text quoted as stored): lines starting
    'Cross-reference:' or 'xref: ', and the rows of tables whose header cells start with 'Xref'."""
    out, xr = [], False
    for ln in text.split("\n"):
        if ln.startswith("| Xref"):
            xr = True
            continue
        if xr and ln.startswith("|"):
            continue
        xr = False
        if ln.startswith("Cross-reference:") or ln.startswith("xref: "):
            continue
        out.append(ln)
    return "\n".join(out)


CHECKS = (every_token, names, flag_text, row_flags, not_run_lines, r10_columns, no_review_no_seed, xref_after_numbers,
          suite_lists_off, plates, paths_json, stale_cleanup, no_mmaps_open, glance, xref_reads, similarity_rows, twins,
          twins_surfaces, values, orders, certified_indexes, links, explorer_links, home, frontmatter_values,
          deprecated, genotype_units_block, no_banned_words)


def run(ctx, only=None):
    """[(check name, value)] for the runner (statuses by tests/_helpers.to_status)."""
    res = []
    for fn in CHECKS:
        if only and fn.__name__ not in only:
            continue
        try:
            val = fn(ctx)
        except H.Skip as e:
            val = ("skip", e.reason)
        except H.BLOCK_ERRORS as e:  # noqa: BLE001
            val = e
        res.append((fn.__name__, val))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None, help="a finished fixture output (default <W>/out_seed<S>)")
    ap.add_argument("--data", default=None, help="its data folder (default <W>/data_seed<S>)")
    ap.add_argument("--only", default=None, help="comma-separated check names")
    a = ap.parse_args()
    work = H.workdir_from(a.workdir)
    data = a.data or os.path.join(work, f"data_seed{a.seed}")
    out = a.out or os.path.join(work, f"out_seed{a.seed}")
    truth = {}
    if os.path.exists(os.path.join(data, "ground_truth.json")):
        with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
            truth = json.load(fh)
    ctx = H.Ctx(REPO, work, a.seed, data, out if os.path.isdir(os.path.join(out, "stages")) else "", truth, False,
                landed=set(H.landed_packages() or ()))
    t0 = time.time()
    n = {}
    for name, val in run(ctx, set(a.only.split(",")) if a.only else None):
        st, det = H.to_status(f"test_vault::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_vault", f"test_vault::{name}", st, det, 0.0, package="vault"))
    print(f"\ntest_vault: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
