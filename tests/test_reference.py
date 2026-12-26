#!/usr/bin/env python3
"""test_reference.py - the reference stage (tahoemap/reference.py, VERSION 4; 50-reference-xref 2, 10.1).

    python tests/test_reference.py [--workdir W] [--seed 0] [--out OUT] [--only a,b]

Unit checks on toy sources (a local HTTP server for the downloads; a toy OUT and a toy cache folder for the stage):
fetch_atomic, gtf_cache_digest, compara_blocks, chembl_requests_logged, chembl_without_pubchem_failed,
metadata_absent, no_gpt_column, every_token, hgnc_steps_many_to_one, coords_steps, uniprot_entrez_all,
sets_every_member, symbol_count_any_position, string_every_link, source_rows_counted, chembl_candidates_all,
metadata_variants, empty_on_failure, name_rules, sources_list, legacy_units, need_formula, memory_rule, legacy_writers,
dossier_sections; and the output part output_fixture on the seed-0 fixture run of tests/run_tests.py
(<W>/out_seed0), skipped when that run is absent or not converted.
"""
import argparse
import ast
import contextlib
import dataclasses
import gzip
import hashlib
import http.server
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.parse
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "reference", "kind": "unit", "required": "land"}

SENTINEL = "SENTINEL_NOTE_TEXT_4242"         # the text of the metadata column the stage leaves out
RD = "reference"


def _R():
    return importlib.import_module("tahoemap.reference")


def _not_read_column():
    """The drug metadata column the stage leaves out (reference.DRUG_META_NOT_READ; named once in xref_registry)."""
    cols = list(_R().DRUG_META_NOT_READ)
    assert len(cols) == 1, cols
    return cols[0]


# ============================================================================== helpers
@contextlib.contextmanager
def _patched(obj, **attrs):
    """Sets attributes of a module or object for the block; restores them after."""
    old = {k: getattr(obj, k) for k in attrs}
    for k, v in attrs.items():
        setattr(obj, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(obj, k, v)


@contextlib.contextmanager
def _logs(R):
    """The log lines of tahoemap.reference during the block (a list)."""
    lines = []
    with _patched(R, log=lambda m, *a, **k: lines.append(str(m))):
        yield lines


class _Fake:
    """A local HTTP server: answer(method, path, query, body) -> (status, headers, body bytes, cut). cut: the body is
    sent with a Content-Length twice its size and the connection closed (an interrupted stream)."""

    def __init__(self, answer):
        self.answer = answer
        self.requests = []

    def __enter__(self):
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def _go(self, method):
                u = urllib.parse.urlparse(self.path)
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else b""
                fake.requests.append((method, u.path, u.query))
                status, hdr, data, cut = fake.answer(method, u.path, urllib.parse.parse_qs(u.query), body)
                self.send_response(status)
                for k, v in (hdr or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data) * (2 if cut else 1)))
                self.end_headers()
                if method != "HEAD":
                    self.wfile.write(data)
                    self.wfile.flush()
                self.close_connection = True

            def do_GET(self):  # noqa: N802
                self._go("GET")

            def do_POST(self):  # noqa: N802
                self._go("POST")

            def do_HEAD(self):  # noqa: N802
                self._go("HEAD")

            def log_message(self, *a):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self._env = {k: os.environ.get(k) for k in ("no_proxy", "NO_PROXY")}
        for k in self._env:
            os.environ[k] = ",".join(x for x in ("127.0.0.1", "localhost", self._env[k]) if x)
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return False


def _tmp(ctx, prefix):
    base = ctx.workdir if ctx.workdir and os.path.isdir(ctx.workdir) else None
    return tempfile.mkdtemp(prefix=prefix, dir=base)


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _read(out, name, columns=None):
    return pd.read_parquet(os.path.join(out, RD, name), columns=columns)


def _sources(out):
    with open(os.path.join(out, RD, "sources.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _mask(out, fid):
    from tahoemap import flags
    return np.asarray(flags.read_mask(out, fid), dtype=bool)


# ============================================================================== the toy OUT and cache
# tokens: (token_id, symbol, ensembl_id, reads_total); col = position
TOY_GENES = [(10, "GENEA", "ENSG01", 500),          # c0: HGNC step 0; GTF id on two rows (PAR-style)
             (11, "GENEB", "", 400),                 # c1: HGNC step 1; GTF row on a non-primary contig
             (12, "OLDC", "ENSGX9", 300),            # c2: HGNC step 2 (previous symbol of one record); GTF step 1
             (13, "ALIASD", "", 300),                # c3: HGNC step 3 (alias of one record); GTF step 2
             (14, "SHAREDPREV", "", 200),            # c4: previous symbol of two records: no step 2
             (15, "GENEE", "ENSG05", 200),           # c5: shares ENSG05 and its record with c6; GTF step 2, 2 rows
             (16, "GENEE-AS", "ENSG05", 100),        # c6: GTF step 3 (HGNC symbol)
             (17, "TWOIDS", "ENSG09;ENSG08", 100),   # c7: two Ensembl ids reaching two records
             (18, "ZERO", "", 0),                    # c8: a token without reads
             (19, "LONE", "", 50),                   # c9: no record
             (20, "SHAREDALIAS", "", 50)]            # c10: alias of two records: no step 3
TOY_DRUGS = [("DMSO_TF", True, ""), ("Toposide (hydrochloride)", False, "1001"), ("Lactate (calcium)", False, ""),
             ("Agentin", False, "1003"), ("Combo/Mix", False, "")]
HGNC_COLS = ["hgnc_id", "symbol", "name", "locus_group", "locus_type", "status", "location", "alias_symbol",
             "prev_symbol", "gene_group", "gene_group_id", "entrez_id", "ensembl_gene_id", "uniprot_ids"]
HGNC_ROWS = [
    ("HGNC:1", "GENEA", "gene a", "protein-coding gene", "gene with protein product", "Approved", "1p36", "", "",
     "GroupOne", "11", "101", "ENSG01", "P00001"),
    ("HGNC:2", "GENEB", "gene b", "protein-coding gene", "gene with protein product", "Approved", "2q11", "", "",
     "GroupOne|GroupTwo", "11|12", "102", "ENSG02", ""),
    ("HGNC:3", "GENEC", "gene c", "protein-coding gene", "gene with protein product", "Approved", "3p21", "", "OLDC",
     "", "", "103", "ENSG03", ""),
    ("HGNC:4", "GENED", "gene d", "protein-coding gene", "gene with protein product", "Approved", "4q12", "ALIASD",
     "", "", "", "104", "ENSG04", ""),
    ("HGNC:5", "GENEF", "gene f", "protein-coding gene", "gene with protein product", "Approved", "5q31",
     "SHAREDALIAS", "SHAREDPREV", "", "", "", "ENSG06", ""),
    ("HGNC:6", "GENEG", "gene g", "protein-coding gene", "gene with protein product", "Approved", "6p21",
     "SHAREDALIAS", "SHAREDPREV", "Bad", "13|14", "", "ENSG07", ""),
    ("HGNC:7", "GENEE", "gene e", "protein-coding gene", "gene with protein product", "Approved", "7q22", "", "",
     "", "", "107", "ENSG05", ""),
    ("HGNC:8", "GENEH", "gene h", "protein-coding gene", "gene with protein product", "Approved", "8q24", "",
     "PREVH", "", "", "108", "ENSG08", ""),
    ("HGNC:9", "GENEI", "gene i", "protein-coding gene", "gene with protein product", "Approved", "9q34", "", "",
     "", "", "109", "ENSG09", ""),
    ("HGNC:10", "GONE", "withdrawn", "", "", "Entry Withdrawn", "", "", "", "", "", "", "", "")]
# (chrom, start, end, strand, gene_id, gene_name); gtf_row = position
GTF_GENES = [("5", 500, 900, "+", "ENSG92", "GENEE"), ("1", 100, 200, "+", "ENSG01", "GENEA"),
             ("Y", 100, 200, "+", "ENSG01", "GENEA"), ("KI270728.1", 10, 90, "-", "ENSG02", "GENEB"),
             ("3", 300, 400, "-", "ENSG03", "GENEC"), ("4", 40, 80, "+", "ENSG90", "ALIASD"),
             ("5", 100, 300, "+", "ENSG91", "GENEE")]
UNIPROT_FUNCTION = ("FUNCTION: Binds the toy ligand {ECO:0000269|PubMed:12345}. Second sentence of the source text "
                    "(PubMed:999). {ECO:0000305}.")
UNIPROT_NAMES = "Toy protein A (TPA) (Alternative toy name) [Cleaved into: Toy peptide]"


def _gtf_text(rows, extra=""):
    lines = ["#!genome-build GRCh38.p14", "#!genome-version GRCh38"]
    for ch, s, e, st, gid, gn in rows:
        lines.append(f'{ch}\tensembl\tgene\t{s}\t{e}\t.\t{st}\t.\tgene_id "{gid}"; gene_version "1"; gene_name "{gn}";'
                     f' gene_source "toy"; gene_biotype "protein_coding";')
    lines.append('1\tensembl\tCDS\t110\t190\t.\t+\t0\tgene_id "ENSG01"; transcript_id "ENST01"; protein_id "ENSP01";')
    return ("\n".join(lines) + "\n" + extra).encode()


def _snapshot():
    def drug(name, cid, ik="", sids=(), names=(), parts=()):
        return {"drug": name, "pubchem_cid": cid, "inchikey": ik, "structure_ids": list(sids), "names": list(names),
                "parts": list(parts)}

    def mol(i, pref, parent=None, ik="", phase=4.0):
        return {"id": i, "pref_name": pref, "parent": parent or i, "max_phase": phase, "type": "Small molecule",
                "atc": [], "synonyms": [], "inchikey": ik}
    ik1, ik3 = "AAAAAAAAAAAAAA-BBBBBBBBBB-N", "CCCCCCCCCCCCCC-DDDDDDDDDD-N"
    return {"source": "toy", "chembl_release": "ChEMBL_TOY", "chembl_release_date": "2026-01-01",
            "fetched": "2026-01-01T00:00:00Z", "structure_route": "InChIKeys of 2 of 2 PubChem ids",
            "drugs": [drug("DMSO_TF", ""),
                      drug("Toposide (hydrochloride)", "1001", ik1, ["CHEMBL11"]),
                      drug("Lactate (calcium)", "", names=[{"field": "pref_name", "ids": ["CHEMBL30"],
                                                            "rule": "cation_first", "code": 2,
                                                            "text": "calcium Lactate"}]),
                      drug("Agentin", "1003", ik3, ["CHEMBL10"],
                           names=[{"field": "pref_name", "ids": ["CHEMBL20"], "rule": "name", "code": 0,
                                   "text": "Agentin"}]),
                      drug("Combo/Mix", "", parts=[{"text": "Combo", "hits": [{"field": "pref_name",
                                                                               "ids": ["CHEMBL40"]}]},
                                                   {"text": "Mix", "hits": [{"field": "synonym",
                                                                             "ids": ["CHEMBL41"]}]}])],
            "molecules": {"CHEMBL10": mol("CHEMBL10", "AGENTIN S", ik=ik3), "CHEMBL11": mol("CHEMBL11", "TOPOSIDE HCL",
                                                                                          "CHEMBL12", ik1),
                          "CHEMBL12": mol("CHEMBL12", "TOPOSIDE", ik="AAAAAAAAAAAAAA-ZZZZZZZZZZ-N"),
                          "CHEMBL20": mol("CHEMBL20", "AGENTIN", ik="EEEEEEEEEEEEEE-FFFFFFFFFF-N"),
                          "CHEMBL30": mol("CHEMBL30", "CALCIUM LACTATE"), "CHEMBL40": mol("CHEMBL40", "COMBO"),
                          "CHEMBL41": mol("CHEMBL41", "MIXIN")},
            "mechanisms": [{"parent": "CHEMBL10", "molecule": "CHEMBL10", "mec_id": 5, "action_type": "INHIBITOR",
                            "mechanism_of_action": "Toy kinase inhibitor", "target": "CHEMBL900",
                            "direct_interaction": 1, "binding_site_comment": "",
                            "refs": ["PubMed: 1", "PubMed: 2", "Wikipedia: Agentin"],
                            "ref_ids": ["PubMed:1", "PubMed:2", "Wikipedia:Agentin"]},
                           {"parent": "CHEMBL12", "molecule": "CHEMBL12", "mec_id": 7, "action_type": "INHIBITOR",
                            "mechanism_of_action": "Toy topoisomerase inhibitor", "target": "CHEMBL901",
                            "direct_interaction": None, "binding_site_comment": "", "refs": ["DailyMed: x"],
                            "ref_ids": ["DailyMed:x"]}],
            "targets": {"CHEMBL900": {"pref_name": "Toy kinase", "type": "SINGLE PROTEIN", "organism": "Homo sapiens",
                                      "components": [{"accession": "P00001", "type": "PROTEIN",
                                                      "gene_symbol": "GENEA"}]},
                        "CHEMBL901": {"pref_name": "Toy topoisomerase", "type": "SINGLE PROTEIN",
                                      "organism": "Mus musculus", "components": []}},
            "requests": {"seconds": 0.0}}


def _write_toy_out(out, meta_path):
    """atlas/effects/keys (genes, drugs, dds), atlas/effects/info.json dims, atlas/file_index.json, and the Tahoe
    drug metadata file at meta_path (when not None)."""
    keys = os.path.join(out, "atlas", "effects", "keys")
    os.makedirs(keys, exist_ok=True)
    g = pd.DataFrame({"col": np.arange(len(TOY_GENES), dtype=np.int32),
                      "token_id": np.asarray([t[0] for t in TOY_GENES], dtype=np.int64),
                      "symbol": [t[1] for t in TOY_GENES], "ensembl_id": [t[2] for t in TOY_GENES],
                      "reads_total": np.asarray([t[3] for t in TOY_GENES], dtype=np.int64)})
    g.to_parquet(os.path.join(keys, "genes.parquet"), index=False)
    d = pd.DataFrame({"drug_rank": np.arange(len(TOY_DRUGS), dtype=np.int32), "drug": [x[0] for x in TOY_DRUGS],
                      "is_vehicle": [x[1] for x in TOY_DRUGS]})
    d.to_parquet(os.path.join(keys, "drugs.parquet"), index=False)
    pd.DataFrame({"dd": np.arange(len(TOY_DRUGS), dtype=np.int32),
                  "drug_rank": np.arange(len(TOY_DRUGS), dtype=np.int32)}).to_parquet(
        os.path.join(keys, "dds.parquet"), index=False)
    dims = {"G": len(TOY_GENES), "N": 4, "L": 2, "D": len(TOY_DRUGS), "DR": len(TOY_DRUGS), "P": 1, "NP": 8,
            "VP": 2, "K": 4}
    with open(os.path.join(out, "atlas", "effects", "info.json"), "w", encoding="utf-8") as fh:
        json.dump({"dims": dims}, fh)
    with open(os.path.join(out, "atlas", "file_index.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 3, "drug": [meta_path] if meta_path else []}, fh)
    if meta_path:
        os.makedirs(os.path.dirname(meta_path), exist_ok=True)
        rows = [("DMSO_TF", "", "", "", "", "", "", None),
                ("Toposide (hydrochloride)", "TOP2A", "inhibitor", "TOP2 inhibitor", "yes", "", "", 1001.0),
                ("Toposide (hydrochloride)", "TOP2A, TOP2B", "inhibitor", "TOP2 inhibitor", "yes", "", "", 1001.0),
                ("Lactate (calcium)", "", "other", "", "", "", "", None),
                ("Agentin", "GENEA", "inhibitor", "kinase inhibitor", "", "", "", 1003.0),
                ("Combo/Mix", "", "", "", "", "", "", None),
                ("NotInDesign", "X", "", "", "", "", "", 5.0)]
        m = pd.DataFrame(rows, columns=["drug", "targets", "moa-broad", "moa-fine", "human-approved",
                                        "clinical-trials", "canonical_smiles", "pubchem_cid"])
        m[_not_read_column()] = SENTINEL
        m.to_parquet(meta_path, index=False)


def _write_toy_cache(cache):
    R = _R()
    os.makedirs(cache, exist_ok=True)
    f = {s["key"]: os.path.join(cache, s["file"]) for s in R.SOURCES}
    pd.DataFrame(HGNC_ROWS, columns=HGNC_COLS).to_csv(f["hgnc"], sep="\t", index=False)
    with open(f["ensembl"], "wb") as fh:
        fh.write(gzip.compress(_gtf_text(GTF_GENES)))
    up = pd.DataFrame([("P00001", "reviewed", "GENEA", UNIPROT_NAMES, UNIPROT_FUNCTION, "HGNC:1;", "101;201;"),
                       ("P00002", "reviewed", "GENEA", "Toy protein A2", "", "HGNC:1;", ""),
                       ("P00009", "unreviewed", "GENEZ", "x", "", "", "")],
                      columns=["Entry", "Reviewed", "Gene Names (primary)", "Protein names", "Function [CC]", "HGNC",
                               "GeneID"])
    up.to_csv(f["uniprot"], sep="\t", index=False)
    with gzip.open(f["ncbi"], "wt", encoding="utf-8") as fh:
        fh.write("#tax_id\tGeneID\tSource\tSummary\n9606\t101\tRefSeq\tSummary A of the source.\n"
                 "10090\t101\tRefSeq\tMouse text\n9606\t108\tRefSeq\tSummary H.\n"
                 "9606\t101\tRefSeq\tA later row of GeneID 101.\n")
    with zipfile.ZipFile(f["reactome"], "w") as z:
        z.writestr("ReactomePathways.gmt", "Toy pathway\tR-HSA-1\tGENED\tGENEA\n")
    with open(f["hallmark"], "w", encoding="utf-8") as fh:
        fh.write("HALLMARK_TOY\thttp://www.gsea-msigdb.org/toy\tGENEA\tGENEB\tOLDC\tNOTAGENE\tPREVH\n")
    with gzip.open(f["string_info"], "wt", encoding="utf-8") as fh:
        fh.write("#string_protein_id\tpreferred_name\tprotein_size\tannotation\n9606.ENSP01\tGENEA\t100\tx\n"
                 "9606.ENSP99\tGENEB\t200\ty\n9606.ENSP98\tNOPE\t50\tz\n")
    with gzip.open(f["string_links"], "wt", encoding="utf-8") as fh:
        fh.write("protein1 protein2 combined_score\n9606.ENSP01 9606.ENSP99 700\n9606.ENSP99 9606.ENSP01 650\n"
                 "9606.ENSP01 9606.ENSP98 300\n9606.ENSP01 9606.ENSP77 500\n")
    with gzip.open(os.path.join(cache, R.COMPARA["file"]), "wt", encoding="utf-8") as fh:
        fh.write("\t".join(R.COMPARA_KEEP) + "\n")
        for a, b, t, i, j in (("ENSG01", "ENSG02", "within_species_paralog", "50", "40"),
                              ("ENSG02", "ENSG01", "within_species_paralog", "40", "50"),
                              ("ENSG01", "ENSG02", "other_paralog", "30", "20"),
                              ("ENSG02", "ENSG02", "other_paralog", "100", "100")):
            fh.write(f"{a}\t{b}\t{t}\t{i}\t{j}\n")
    with open(os.path.join(cache, R.CHEMBL_FILE), "w", encoding="utf-8") as fh:
        json.dump(_snapshot(), fh)


def _run_stage(out, cache, **opts):
    R = _R()
    ns = argparse.Namespace(offline=True, reference_cache=cache, memory_gb=6.0, refresh_reference=False, tries=1,
                            timeout=10, sources=None, min_string_score=None, out=out)
    for k, v in opts.items():
        setattr(ns, k, v)
    with _logs(R) as lines:
        R.run_stage(out, ns)
    return lines


_TOY = {}


def _toy(ctx):
    """The toy OUT with every source cached, run once (shared by the checks)."""
    if "out" not in _TOY:
        root = _tmp(ctx, "tm_reference_")
        out, cache = os.path.join(root, "out"), os.path.join(root, "cache")
        _write_toy_out(out, os.path.join(root, "hf", "metadata", "drug_metadata.parquet"))
        _write_toy_cache(cache)
        _TOY.update(root=root, out=out, cache=cache, log=_run_stage(out, cache))
    return _TOY["out"]


def _cleanup():
    if _TOY.get("root"):
        shutil.rmtree(_TOY["root"], ignore_errors=True)
    _TOY.clear()


def _rows_by_col(g):
    return {int(c): r for c, r in zip(g["col"], g.to_dict("records"))}


# ============================================================================== checks: downloads
def fetch_atomic(ctx):
    """A download replaces the cache file through '.part' and writes its sidecar with common.write_json (sha256,
    bytes); an interrupted stream leaves the older file and its sidecar unchanged and no '.part' (VALIDATE-REFERENCE-
    137, -141)."""
    R = _R()
    body1 = b"SET_A\thttp://x\tGENEA\tGENEB\n" * 200
    body2 = b"SET_B\thttp://y\tGENEC\n" * 300

    def answer(method, path, q, body):
        if path == "/ok":
            return 200, {"Last-Modified": "Mon, 01 Jan 2024 00:00:00 GMT"}, body1, False
        return 200, {}, body2, True
    td = _tmp(ctx, "tm_ref_fetch_")
    writes = []
    real_wj = R.write_json
    try:
        with _Fake(answer) as srv, _logs(R), _patched(R, write_json=lambda o, p, *a, **k: (writes.append(p),
                                                                                         real_wj(o, p, *a, **k))[1]):
            src = {"key": "hallmark", "file": "toy.gmt", "url": srv.url + "/ok"}
            p1, r1 = R.fetch(src, td, tries=1, timeout=10)
            dest = os.path.join(td, "toy.gmt")
            with open(dest, "rb") as fh:
                got1 = fh.read()
            side1 = R._read_sidecar(dest)
            mtime1 = os.path.getmtime(R._sidecar_path(dest))
            src2 = dict(src, url=srv.url + "/cut")
            p2, r2 = R.fetch(src2, td, refresh=True, tries=1, timeout=10)
            with open(dest, "rb") as fh:
                got2 = fh.read()
            side2 = R._read_sidecar(dest)
            parts = [f for f in os.listdir(td) if f.endswith(".part")]
    finally:
        shutil.rmtree(td, ignore_errors=True)
    ok1 = (r1["status"] == "downloaded" and got1 == body1 and side1.get("sha256") == _sha(body1)
           and side1.get("bytes") == len(body1) and r1["sha256"] == _sha(body1) and R._sidecar_path(dest) in writes)
    ok2 = (r2["status"] == "failed" and p2 is None and got2 == body1 and side2 == side1
           and not parts and mtime1 > 0)
    return ok1 and ok2, (f"download: status {r1['status']}, bytes {len(got1)}, sidecar sha256 equal "
                         f"{side1.get('sha256') == _sha(body1)}, sidecar written by write_json "
                         f"{R._sidecar_path(dest) in writes}; interrupted: status {r2['status']} ({r2['error'][:80]}),"
                         f" older file kept {got2 == body1}, sidecar unchanged {side2 == side1}, .part left {parts}")


def gtf_cache_digest(ctx):
    """read_gtf reuses the parsed GTF tables only when the sidecar's GTF bytes and sha256 both match
    (VALIDATE-REFERENCE-147)."""
    R = _R()
    td = _tmp(ctx, "tm_ref_gtf_")
    calls = []
    real = R._parse_gtf
    try:
        path = os.path.join(td, "toy.gtf.gz")
        raw = gzip.compress(_gtf_text(GTF_GENES))
        with open(path, "wb") as fh:
            fh.write(raw)
        meta = {"bytes": len(raw), "sha256": _sha(raw)}
        with _logs(R), _patched(R, _parse_gtf=lambda p: (calls.append(p), real(p))[1]):
            g1, _p1 = R.read_gtf(path, meta)                                 # parsed
            g2, _p2 = R.read_gtf(path, meta)                                 # reused
            n_reuse = len(calls)
            R.read_gtf(path, dict(meta, sha256="0" * 64))                    # same bytes, other sha256: parsed
            n_sha = len(calls)
            R.read_gtf(path, meta)                                           # back: parsed (the cache holds 0*64)
            R.read_gtf(path, dict(meta, bytes=len(raw) + 1))                 # other bytes, same sha256: parsed
            n_bytes = len(calls)
            raw2 = gzip.compress(_gtf_text(GTF_GENES[:3]))
            with open(path, "wb") as fh:
                fh.write(raw2)
            g3, _p3 = R.read_gtf(path)                                       # a new file, digest computed: parsed
            n_new = len(calls)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    same = g2.to_dict("list") == g1.to_dict("list")
    ok = (n_reuse == 1 and len(g1) == len(GTF_GENES) and same and n_sha == 2 and n_bytes == 4
          and n_new == 5 and len(g3) == 3)
    return ok, (f"parses: first {1}, after reuse {n_reuse}, other sha256 {n_sha}, other bytes {n_bytes}, new file "
                f"{n_new}; rows {len(g1)} then {len(g3)}; reused table equal {same}")


def _compara_raw(n_rows):
    R = _R()
    cols = list(R.COMPARA_KEEP) + ["homology_species"]
    lines = ["\t".join(cols)]
    for i in range(n_rows):
        lines.append("\t".join([f"ENSG{i:05d}", f"ENSG{i + 1:05d}", "within_species_paralog", "50", "40",
                                "homo_sapiens"]))
        lines.append("\t".join([f"ENSG{i:05d}", f"ENSMUSG{i:05d}", "ortholog_one2one", "70", "60", "mus_musculus"]))
    lines.append("\t".join(["ENSG00000", "ENSG00001", "other_paralog", "30", "20", "homo_sapiens"]))
    lines.append("\t".join(["ENSG00001", "ENSG00000", "within_species_paralog", "45", "55", "homo_sapiens"]))
    return gzip.compress(("\n".join(lines) + "\n").encode(), compresslevel=0)


def compara_blocks(ctx):
    """The Compara stream appends the gzip cache in COMPARA_BLOCK_ROWS blocks, logs the compressed bytes read every
    PROGRESS_STEP, keeps only the human paralogue rows, and compara_pairs keeps every homology type of a pair
    (VALIDATE-REFERENCE-134, -135)."""
    R = _R()
    n_pairs = 3000
    raw = _compara_raw(n_pairs)
    n_kept_want = n_pairs + 2
    block = 500

    def answer(method, path, q, body):
        return 200, {}, raw, False
    td = _tmp(ctx, "tm_ref_compara_")
    blocks = []
    real_open = R.gzip.open

    class _W:
        def __init__(self, fh):
            self.fh = fh

        def __enter__(self):
            self.fh.__enter__()
            return self

        def __exit__(self, *e):
            return self.fh.__exit__(*e)

        def write(self, s):
            return self.fh.write(s)

        def writelines(self, lines):
            lines = list(lines)
            blocks.append(len(lines))
            return self.fh.writelines(lines)

    def gz_open(p, mode="rb", *a, **k):
        fh = real_open(p, mode, *a, **k)
        return _W(fh) if "w" in mode else fh
    shim = types.SimpleNamespace(open=gz_open, GzipFile=R.gzip.GzipFile)
    try:
        with _Fake(answer) as srv, _logs(R) as lines:
            with _patched(R, COMPARA_BLOCK_ROWS=block, PROGRESS_STEP=max(1, len(raw) // 6), gzip=shim,
                          COMPARA=dict(R.COMPARA, url=srv.url + "/compara.tsv.gz")):
                path, rec = R.fetch_compara(td, tries=1, timeout=10)
            pairs, n_read, _n_skip, _ids = R.compara_pairs(path, {"ENSG00000": {0}, "ENSG00001": {1}})
    finally:
        shutil.rmtree(td, ignore_errors=True)
    prog = [x for x in lines if re.search(r"compara: [\d,]+ MB of [\d,]+ \(\d+ s\)", x)]
    full = [b for b in blocks if b]
    one = pairs[(pairs["gene_a"] == "ENSG00000") & (pairs["gene_b"] == "ENSG00001")]
    types_ok = len(one) == 1 and one["homology_types"].iat[0] == "other_paralog|within_species_paralog" \
        and int(one["n_rows"].iat[0]) == 3 and float(one["identity_ab"].iat[0]) == 50.0 \
        and float(one["identity_ba"].iat[0]) == 45.0
    ok = (rec["status"] == "downloaded" and n_read == n_kept_want and sum(blocks) == n_kept_want
          and all(b <= block for b in blocks) and len(full) == -(-n_kept_want // block) and len(prog) >= 2
          and types_ok)
    return ok, (f"status {rec['status']}; {n_read} human paralogue rows kept of {2 * n_pairs + 2}; writes of "
                f"{blocks} rows (block {block}); {len(prog)} progress lines ({prog[:1]}); pair ENSG00000/ENSG00001: "
                f"{one[['homology_types', 'n_rows', 'identity_ab', 'identity_ba']].to_dict('records')}")


def _chembl_answer(pubchem_ok=True):
    snap = _snapshot()

    def answer(method, path, q, body):
        if path.endswith("/pubchem"):
            if not pubchem_ok:
                return 503, {}, b"unavailable", False
            cids = urllib.parse.parse_qs(body.decode()).get("cid", [""])[0].split(",")
            props = [{"CID": int(c), "InChIKey": f"{c:A>14}-BBBBBBBBBB-N"} for c in cids if c]
            return 200, {}, json.dumps({"PropertyTable": {"Properties": props}}).encode(), False
        if path.endswith("/status.json"):
            return 200, {}, json.dumps({"chembl_db_version": "ChEMBL_TOY",
                                        "chembl_release_date": "2026-01-01"}).encode(), False
        if path.endswith("/mechanism.json"):
            recs = [{"parent_molecule_chembl_id": "CHEMBL10", "molecule_chembl_id": "CHEMBL10", "mec_id": 5,
                     "action_type": "INHIBITOR", "mechanism_of_action": "Toy kinase inhibitor",
                     "target_chembl_id": "CHEMBL900", "direct_interaction": True,
                     "mechanism_refs": [{"ref_type": "PubMed", "ref_id": "1", "ref_url": "u1"},
                                        {"ref_type": "PubMed", "ref_id": "2", "ref_url": "u2"}]}]
            return 200, {}, json.dumps({"page_meta": {"next": None}, "mechanisms": recs}).encode(), False
        if path.endswith("/target.json"):
            t = [{"target_chembl_id": "CHEMBL900", "pref_name": "Toy kinase", "target_type": "SINGLE PROTEIN",
                  "organism": "Homo sapiens", "target_components": [{"accession": "P00001",
                                                                     "component_type": "PROTEIN"}]}]
            return 200, {}, json.dumps({"page_meta": {"next": None}, "targets": t}).encode(), False
        mols = []
        if "molecule_structures__standard_inchi_key__in" in q:
            mols = [{"molecule_chembl_id": "CHEMBL10", "pref_name": "AGENTIN S",
                     "molecule_hierarchy": {"parent_chembl_id": "CHEMBL10"}, "max_phase": "4.0",
                     "molecule_type": "Small molecule", "molecule_synonyms": [],
                     "molecule_structures": {"standard_inchi_key": q["molecule_structures__standard_inchi_key__in"][
                         0].split(",")[0]}}]
        elif "pref_name__in" in q and "AGENTIN" in q["pref_name__in"][0].split(","):
            mols = [{"molecule_chembl_id": "CHEMBL20", "pref_name": "AGENTIN", "molecule_hierarchy": None,
                     "max_phase": None, "molecule_type": "Small molecule", "molecule_synonyms": []}]
        return 200, {}, json.dumps({"page_meta": {"next": None}, "molecules": mols}).encode(), False
    return answer, snap


def chembl_requests_logged(ctx):
    """Every ChEMBL and PubChem request of a fetch writes one log line with its running number (replaces
    test_fix_back::chembl_progress)."""
    R = _R()
    answer, _snap = _chembl_answer(True)
    drugs = pd.DataFrame({"drug": ["Agentin", "Combo/Mix"], "pubchem_cid": ["1003", ""]})
    td = _tmp(ctx, "tm_ref_chembl_")
    try:
        with _Fake(answer) as srv, _logs(R) as lines:
            with _patched(R, CHEMBL_API=srv.url + "/chembl", PUBCHEM_INCHIKEY=srv.url + "/pubchem",
                          CHEMBL_ACTION_URL=srv.url + "/chembl/mechanism"):
                snap, rec = R.fetch_chembl(drugs, td, tries=1, timeout=10)
            n_srv = len(srv.requests)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    nums = [int(m.group(1)) for x in lines for m in [re.search(r", request (\d+)( of about \d+)? \(\d+ s\)", x)] if m]
    ok = (rec["status"] == "downloaded" and n_srv > 3 and nums == list(range(1, n_srv + 1))
          and snap is not None and any(m["id"] == "CHEMBL10" for m in snap["molecules"].values()))
    return ok, (f"status {rec['status']}; {n_srv} requests served, {len(nums)} request lines numbered "
                f"{nums[:3]}..{nums[-1:] if nums else []}; first line "
                f"{next((x for x in lines if 'request 1' in x), '')!r}")


def chembl_without_pubchem_failed(ctx):
    """A ChEMBL fetch whose PubChem request fails: status failed, error 'PubChem not reached', the snapshot made by
    name kept; offline it is read (status offline, same error); cli.reference_missing lists chembl (replaces
    test_fix_back::pubchem_failed)."""
    R = _R()
    cli = importlib.import_module("tahoemap.cli")
    answer, _snap = _chembl_answer(False)
    drugs = pd.DataFrame({"drug": ["Agentin"], "pubchem_cid": ["1003"]})
    td = _tmp(ctx, "tm_ref_pubchem_")
    try:
        with _Fake(answer) as srv, _logs(R):
            with _patched(R, CHEMBL_API=srv.url + "/chembl", PUBCHEM_INCHIKEY=srv.url + "/pubchem",
                          CHEMBL_ACTION_URL=srv.url + "/chembl/mechanism"):
                s1, r1 = R.fetch_chembl(drugs, td, tries=1, timeout=10)
                s2, r2 = R.fetch_chembl(drugs, td, offline=True)
                n_before = len(srv.requests)
                s3, r3 = R.fetch_chembl(drugs, td, tries=1, timeout=10)
                fetched_again = len(srv.requests) > n_before
        out = os.path.join(td, "out")
        os.makedirs(os.path.join(out, RD))
        with open(os.path.join(out, RD, "sources.json"), "w", encoding="utf-8") as fh:
            json.dump({"sources": {"chembl": r1, "hgnc": {"status": "cached"}}}, fh)
        missing = cli.reference_missing(out, {})
    finally:
        shutil.rmtree(td, ignore_errors=True)
    ok = (r1["status"] == "failed" and r1["error"] == "PubChem not reached" and s1 is not None
          and str(r1.get("structure_route") or "").startswith("PubChem not reached") and r2["status"] == "offline"
          and r2["error"] == "PubChem not reached" and s2 is not None and fetched_again and r3["status"] == "failed"
          and missing == ["chembl"])
    return ok, (f"online: {r1['status']} / {r1['error']!r}; offline: {r2['status']} / {r2['error']!r}; online again "
                f"fetched {fetched_again} ({r3['status']}); reference_missing {missing}")


# ============================================================================== checks: the toy stage run
def every_token(ctx):
    """genes.parquet: one row per token of the key table (G rows), zero-read tokens included, keyed by col
    (VALIDATE-REFERENCE-114)."""
    out = _toy(ctx)
    g = _read(out, "genes.parquet")
    ok = (len(g) == len(TOY_GENES) and g["col"].tolist() == list(range(len(TOY_GENES)))
          and g["token_id"].tolist() == [t[0] for t in TOY_GENES] and 8 in set(g["col"]))
    return ok, f"{len(g)} rows of {len(TOY_GENES)} tokens; zero-read token col 8 present {8 in set(g['col'])}"


def hgnc_steps_many_to_one(ctx):
    """HGNC steps 0-3 (rule hgnc_match_steps): two tokens reaching one record (hgnc_record_n_tokens 2, flag set); a
    token with two Ensembl ids reaching two records (n_hgnc_records 2, flag set); steps 2 and 3 only for symbols of
    exactly one record; the not-approved record counted and never matched (VALIDATE-REFERENCE-115..118)."""
    out = _toy(ctx)
    g = _rows_by_col(_read(out, "genes.parquet"))
    steps = {c: int(g[c]["hgnc_matched_by"]) for c in g}
    want = {0: 0, 1: 1, 2: 2, 3: 3, 4: -1, 5: 0, 6: 0, 7: 0, 8: -1, 9: -1, 10: -1}
    shared = _mask(out, "gene_hgnc_record_shared_ge")
    many = _mask(out, "gene_hgnc_records_ge")
    ok = (steps == want and int(g[5]["hgnc_record_n_tokens"]) == 2 and int(g[6]["hgnc_record_n_tokens"]) == 2
          and g[5]["hgnc_id"] == "HGNC:7" and shared[[5, 6]].all() and int(shared.sum()) == 2
          and int(g[7]["n_hgnc_records"]) == 2 and g[7]["hgnc_ids"] == "HGNC:8;HGNC:9" and many[7]
          and int(many.sum()) == 1 and g[2]["hgnc_symbol"] == "GENEC" and g[3]["hgnc_symbol"] == "GENED"
          and "gene_hgnc_record_shared_ge" in g[5]["flag_ids"].split(";")
          and _sources(out)["flags"].get("gene_hgnc_records_ge") == 1
          and _sources(out)["flags"].get("gene_hgnc_record_shared_ge") == 2)
    ids_ge = _mask(out, "gene_ensembl_ids_ge")              # c7 holds two Ensembl ids (VALIDATE-REFERENCE-115)
    on_tokens = _mask(out, "gene_ensembl_id_on_tokens_ge")  # ENSG05 is on c5 and c6 (VALIDATE-REFERENCE-131)
    ok = (ok and ids_ge.nonzero()[0].tolist() == [7] and int(g[7]["n_ensembl_ids"]) == 2
          and on_tokens.nonzero()[0].tolist() == [5, 6])
    hc = _sources(out)["hgnc"]          # VALIDATE-REFERENCE-116: the withdrawn record is read, counted, not matched
    counts = (hc["records_read"], hc["approved"], hc["not_approved"])
    ok = ok and counts == (len(HGNC_ROWS), len(HGNC_ROWS) - 1, 1) and not any("HGNC:10" in str(g[c]["hgnc_ids"])
                                                                              for c in g)
    return ok, (f"steps {steps}; c5/c6 record tokens {g[5]['hgnc_record_n_tokens']}/{g[6]['hgnc_record_n_tokens']}, "
                f"flag {shared.nonzero()[0].tolist()}; c7 records {g[7]['n_hgnc_records']} ({g[7]['hgnc_ids']}), flag "
                f"{many.nonzero()[0].tolist()}; HGNC records read / approved / not approved {counts}; two ids "
                f"{ids_ge.nonzero()[0].tolist()}, id on two tokens {on_tokens.nonzero()[0].tolist()}")


def coords_steps(ctx):
    """Coordinates by steps 0-3 (rules gtf_gene_name_match, ensembl_id_choice): the lowest gene_id chosen among the
    candidates, then the lowest row; GTF rows sharing a gene id counted; non-primary chromosomes kept
    (VALIDATE-REFERENCE-119, -120)."""
    out = _toy(ctx)
    g = _rows_by_col(_read(out, "genes.parquet"))
    gt = _read(out, "gtf_genes.parquet")
    steps = {c: int(g[c]["coords_matched_by"]) for c in g}
    want = {0: 0, 1: 1, 2: 1, 3: 2, 4: -1, 5: 2, 6: 3, 7: -1, 8: -1, 9: -1, 10: -1}
    flag = _mask(out, "gene_gtf_rows_for_gene_id_ge")
    ok = (steps == want and g[5]["gtf_gene_id"] == "ENSG91" and int(g[5]["coords_n_candidates"]) == 2
          and g[6]["gtf_gene_id"] == "ENSG91" and g[0]["chrom"] == "1" and int(g[0]["gtf_rows_for_gene_id"]) == 2
          and int(g[0]["coords_n_candidates"]) == 2 and bool(flag[0]) and g[1]["chrom"] == "KI270728.1"
          and not bool(g[1]["primary_chrom"]) and len(gt) == len(GTF_GENES)
          and gt["chrom"].tolist() == [r[0] for r in GTF_GENES]
          and gt["primary_chrom"].tolist() == [r[0] != "KI270728.1" for r in GTF_GENES]
          and gt["n_rows_same_gene_id"].tolist() == [1, 2, 2, 1, 1, 1, 1])
    return ok, (f"steps {steps}; c5 {g[5]['gtf_gene_id']} of {g[5]['coords_n_candidates']} candidates; c0 rows for its "
                f"id {g[0]['gtf_rows_for_gene_id']}; c1 chrom {g[1]['chrom']} primary {g[1]['primary_chrom']}; "
                f"gtf_genes {len(gt)} rows")


def uniprot_entrez_all(ctx):
    """Every UniProt accession and NCBI GeneID of a token kept; full texts equal the source
    (VALIDATE-REFERENCE-121..125)."""
    out = _toy(ctx)
    g = _rows_by_col(_read(out, "genes.parquet"))
    flag = _mask(out, "gene_entrez_ids_ge")
    ok = (g[0]["uniprot"] == "P00001" and g[0]["uniprot_all"] == "P00001;P00002"
          and int(g[0]["uniprot_matched_by"]) == 0
          and g[0]["function_full"] == UNIPROT_FUNCTION and g[0]["protein_names_full"] == UNIPROT_NAMES
          and int(g[0]["function_chars"]) == len(UNIPROT_FUNCTION) and g[0]["protein_name"] == "Toy protein A"
          and g[0]["entrez_ids"] == "101;201" and int(g[0]["n_entrez_ids"]) == 2 and g[0]["entrez_id"] == "101"
          and bool(flag[0]) and g[0]["ncbi_summary"] == "Summary A of the source."
          and g[7]["ncbi_summary"] == "Summary H." and g[9]["ncbi_summary"] == ""
          and g[9]["uniprot_all"] == "")
    return ok, (f"c0 uniprot {g[0]['uniprot']} all {g[0]['uniprot_all']}; entrez {g[0]['entrez_ids']} "
                f"(flag {bool(flag[0])}); full function equal {g[0]['function_full'] == UNIPROT_FUNCTION}; summary "
                f"{g[0]['ncbi_summary']!r}")


def sets_every_member(ctx):
    """Every set and every listed member written (unplaced members as rows with placed False); HGNC group records
    whose name and id lists differ in length skipped and counted with their ids (VALIDATE-REFERENCE-127..129)."""
    out = _toy(ctx)
    ix = _read(out, "gene_set_index.parquet")
    mb = _read(out, "gene_set_members.parquet")
    src = _sources(out)
    hall = ix[ix["source"] == "hallmark"]
    hm = mb[mb["set_id"].isin(hall["set_id"])].sort_values("member_index")
    placed = {s: (list(map(int, c)), list(map(int, k))) for s, c, k in zip(hm["listed_symbol"], hm["cols"],
                                                                           hm["cols_matched_by"])}
    groups = sorted(ix.loc[ix["source"] == "hgnc_group", "set_name"])
    rea = mb[mb["set_id"].isin(ix.loc[ix["source"] == "reactome", "set_id"])]
    ok = (len(ix) == 4 and len(mb) == 10 and hm["listed_symbol"].tolist() == ["GENEA", "GENEB", "OLDC", "NOTAGENE",
                                                                             "PREVH"]
          and placed["NOTAGENE"] == ([], []) and int(hall["n_unplaced"].iat[0]) == 1
          and int(hall["n_listed"].iat[0]) == 5 and int(hall["n_present"].iat[0]) == 4
          and placed["PREVH"] == ([7], [2]) and placed["GENEA"] == ([0], [0])
          and hm["placed"].tolist() == [True, True, True, False, True] and groups == ["GroupOne", "GroupTwo"]
          and src["hgnc"]["group_records_skipped"] == 1 and src["hgnc"]["group_records_skipped_ids"] == ["HGNC:6"]
          and sorted(int(k) for a in rea["cols_matched_by"] for k in a) == [0, 1])
    # rule symbol_tokens returns every token of a symbol (VALIDATE-REFERENCE-126): two tokens with one Tahoe symbol
    R = _R()
    idx = R.SymbolIndex([0, 1, 2], [["DUP"], ["DUP", "OTHER"], ["SOLE"]], ["", "", "HGSOLE"])
    hits = {n: R.symbol_tokens(n, idx) for n in ("dup", "other", "hgsole", "none")}
    g = _read(out, "genes.parquet", ["col", "n_tokens_same_symbol"])
    same = _mask(out, "gene_symbol_on_tokens_ge")
    ok = (ok and hits == {"dup": [(0, 0), (1, 0)], "other": [(1, 0)], "hgsole": [(2, 1)], "none": []}
          and set(g["n_tokens_same_symbol"].astype(int)) == {1} and not same.any())
    return ok, (f"{len(ix)} sets, {len(mb)} members; hallmark members {placed}; HGNC groups {groups}; skipped "
                f"{src['hgnc']['group_records_skipped_ids']}; symbol_tokens {hits}; toy tokens with a shared symbol "
                f"{int(same.sum())}")


def symbol_count_any_position(ctx):
    """n_tokens_same_symbol counts the tokens whose Tahoe symbol list holds the token's first symbol at any position
    (FileSpec definition; = the code-0 tokens of rule symbol_tokens), so flag gene_symbol_on_tokens_ge is set on a
    token whose symbol is a later symbol of another token (review REF-R2)."""
    R = _R()
    from tahoemap import flags
    g = pd.DataFrame({"col": np.arange(4, dtype=np.int32), "token_id": np.arange(4, dtype=np.int64) + 10,
                      "symbol": ["A;B", "B", "C", "b;A"], "ensembl_id": ["", "", "", ""]})
    res = R._gene_tables(g, None, None, None, None, None)
    genes, idx = res[0], res[4]
    n_same = genes["n_tokens_same_symbol"].astype(int).tolist()
    code0 = [len([c for c, k in R.symbol_tokens(s.split(";")[0], idx) if k == 0]) for s in g["symbol"]]
    th = flags.threshold("gene_symbol_on_tokens_ge", "min_tokens")
    flagged = [int(c) for c, v in zip(genes["col"], n_same) if v >= th]
    ok = n_same == [2, 3, 1, 3] and n_same == code0 and flagged == [0, 1, 3] and genes["n_tokens_same_symbol"].dtype \
        == np.int16
    return ok, (f"symbols {g['symbol'].tolist()}: n_tokens_same_symbol {n_same}, symbol_tokens code 0 {code0}; "
                f"flag rule >= {th}: tokens {flagged}")


def string_every_link(ctx):
    """Every STRING link written once with the largest score of its lines and their count; proteins placed by their
    Ensembl gene, else by name (rule string_protein_placement); a protein of the links file that the info file lacks
    gets a string_proteins row after the info rows, so every line is a link (2.4.9, A4; review REF-R4)
    (VALIDATE-REFERENCE-130..133)."""
    out = _toy(ctx)
    p = _read(out, "string_proteins.parquet")
    lk = _read(out, "string_links.parquet")
    src = _sources(out)["sources"]
    sl, si = src["string_links"], src["string_info"]
    links = sorted(zip(lk["protein_a"].astype(int), lk["protein_b"].astype(int), lk["combined_score"].astype(int),
                       lk["n_directed_rows"].astype(int)))
    ok = (p["placed_by"].tolist() == [0, 1, -1, -1] and [list(map(int, c)) for c in p["cols"]] == [[0], [1], [], []]
          and p["ensembl_gene_id"].tolist() == ["ENSG01", "", "", ""]
          and p["string_protein_id"].tolist()[3:] == ["9606.ENSP77"] and p["preferred_name"].tolist()[3:] == [""]
          and links == [(0, 1, 700, 2), (0, 2, 300, 1), (0, 3, 500, 1)] and sum(n for *_x, n in links) == 4
          and sl["n_rows"] == 4 and sl["rows_skipped"] == 0 and sl["proteins_not_in_info"] == 1
          and si["n_rows"] == 3)
    return ok, (f"proteins {p['string_protein_id'].tolist()} placed_by {p['placed_by'].tolist()}; links {links}; "
                f"lines read {sl['n_rows']}, not written {sl['rows_skipped']}; proteins not in the info file "
                f"{sl['proteins_not_in_info']} (info rows {si['n_rows']})")


def source_rows_counted(ctx):
    """Every source record not written to a table is counted in rows_skipped with its id in skipped_ids and the
    reason (rule A4; review REF-R4): the UniProt row not marked reviewed (P00009), the later human NCBI row of GeneID
    101 (the first row's summary used), the Compara row whose two gene ids are equal (ENSG02); STRING: every line is
    a link (0 skipped)."""
    out = _toy(ctx)
    src = _sources(out)["sources"]
    got = {k: (src[k]["n_rows"], src[k]["rows_skipped"], src[k]["skipped_ids"], src[k]["skipped_reason"])
           for k in ("uniprot", "ncbi", "compara", "string_links")}
    g = _read(out, "genes.parquet")
    summ = g.loc[g["entrez_id"] == "101", "ncbi_summary"].tolist()
    ok = (got["uniprot"][:3] == (2, 1, ["P00009"]) and got["ncbi"][:3] == (2, 1, ["101"])
          and got["compara"][1:3] == (1, ["ENSG02"]) and got["compara"][0] == 4
          and got["string_links"][1:3] == (0, []) and all(v[3] for k, v in got.items() if k != "string_links")
          and summ and set(summ) == {"Summary A of the source."})
    return ok, f"(n_rows, rows_skipped, skipped_ids, reason) {got}; GeneID 101 summary {summ}"


def chembl_candidates_all(ctx):
    """Every ChEMBL candidate kept with its route and name rule; a structure/name disagreement keeps the structure
    parent and sets the flag; every reference of an action record kept with n_refs (TABLES-119, -120,
    VALIDATE-REFERENCE-138, -140)."""
    out = _toy(ctx)
    d = _read(out, "drugs.parquet")
    c = _read(out, "chembl_candidates.parquet")
    t = _read(out, "chembl_drug_targets.parquet")
    flag = _mask(out, "drug_structure_and_name_parents_differ")
    ag = c[c["drug_rank"] == 3]
    rows = sorted(zip(ag["route"].astype(int), ag["molecule_chembl_id"], ag["chosen"].astype(bool)))
    cm = c[c["drug_rank"] == 4]
    tg = t[(t["drug_rank"] == 3) & (t["parent_chembl_id"] == "CHEMBL10")]
    la = c[c["drug_rank"] == 2]
    ok = (rows == [(0, "CHEMBL10", True), (1, "CHEMBL20", False)] and d["chembl_parent"].iat[3] == "CHEMBL10"
          and int(d["n_chembl_parents"].iat[3]) == 2 and bool(flag[3]) and int(flag.sum()) == 1
          and sorted(cm["molecule_chembl_id"]) == ["CHEMBL40", "CHEMBL41"]
          and set(cm["name_rule"].astype(int)) == {_R().NAME_RULE_PART}
          and len(tg) == 1 and int(tg["n_refs"].iat[0]) == 3 and tg["refs"].iat[0].count("|") == 2
          and list(map(int, tg["target_cols"].iat[0])) == [0] and la["text"].tolist() == ["calcium Lactate"]
          and d["chembl_parent"].iat[1] == "CHEMBL12" and d["chembl_parent"].iat[0] == "")
    return ok, (f"Agentin candidates {rows}, parent {d['chembl_parent'].iat[3]}, flag {flag.nonzero()[0].tolist()}; "
                f"Combo/Mix parts {sorted(cm['molecule_chembl_id'])}; refs {tg['refs'].tolist()}; Lactate "
                f"{la['text'].tolist()}")


def metadata_variants(ctx):
    """Two differing metadata rows of one drug: both rows in drug_metadata_variants, their values joined with ' || '
    in drugs.parquet, flag drug_metadata_rows_differ (VALIDATE-REFERENCE-113)."""
    out = _toy(ctx)
    d = _read(out, "drugs.parquet")
    v = _read(out, "drug_metadata_variants.parquet")
    flag = _mask(out, "drug_metadata_rows_differ")
    tv = v[v["drug_rank"] == 1]
    other = v[v["drug_rank"] == -1]
    ok = (len(tv) == 2 and sorted(tv["targets"]) == ["TOP2A", "TOP2A, TOP2B"] and tv["variant"].tolist() == [0, 1]
          and d["targets"].iat[1] == "TOP2A || TOP2A, TOP2B" and int(d["n_metadata_rows"].iat[1]) == 2
          and bool(flag[1]) and int(flag.sum()) == 1 and other["drug"].tolist() == ["NotInDesign"]
          and d["pubchem_cid"].iat[1] == "1001")
    return ok, (f"variants of drug 1: {tv['targets'].tolist()}; joined {d['targets'].iat[1]!r}; flag "
                f"{flag.nonzero()[0].tolist()}; rows of drugs not in the design {other['drug'].tolist()}")


def no_gpt_column(ctx):
    """The metadata column named by DRUG_META_NOT_READ is read by no output: its name appears only in sources.json
    tahoe_annotation.columns_not_read, its text nowhere (CORE-26, VALIDATE-REFERENCE-112)."""
    out = _toy(ctx)
    col = _not_read_column()
    hits_name, hits_text, n = [], [], 0
    for root, _d, files in os.walk(os.path.join(out, RD)):
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, out).replace(os.sep, "/")
            n += 1
            if f.endswith(".parquet"):
                t = pd.read_parquet(p)
                blob = " ".join(map(str, t.columns)) + " " + " ".join(
                    t[c].astype(str).str.cat(sep=" ") for c in t.columns if t[c].dtype == object)
            else:
                with open(p, "rb") as fh:
                    blob = fh.read().decode("utf-8", errors="replace")
            if col in blob:
                hits_name.append(rel)
            if SENTINEL in blob:
                hits_text.append(rel)
    src = _sources(out)
    nr = src["tahoe_annotation"].get("columns_not_read") or {}
    src_text = json.dumps(dict(src, tahoe_annotation=dict(src["tahoe_annotation"], columns_not_read={})))
    ok = hits_name == [f"{RD}/sources.json"] and not hits_text and col in nr and col not in src_text
    return ok, (f"{n} files; name in {hits_name} (only under columns_not_read: {col not in src_text}); text in "
                f"{hits_text}")


def metadata_absent(ctx):
    """The Tahoe drug metadata file absent: drugs.parquet still has DR rows, the metadata columns are '', the
    tahoe_annotation status is 'absent'; no fallback to another file (replaces test_fix_back::tahoe_fallback)."""
    root = _tmp(ctx, "tm_ref_nometa_")
    try:
        out, cache = os.path.join(root, "out"), os.path.join(root, "cache")
        _write_toy_out(out, None)
        with open(os.path.join(out, "atlas", "file_index.json"), "w", encoding="utf-8") as fh:
            json.dump({"version": 3, "drug": [os.path.join(root, "moved", "drug_metadata.parquet")]}, fh)
        _run_stage(out, cache)
        d = _read(out, "drugs.parquet")
        v = _read(out, "drug_metadata_variants.parquet")
        ann = _sources(out)["tahoe_annotation"]
        td = _R().tahoe_drugs(out)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    meta = [c for c in _R().DRUG_META_COLUMNS[1:]]
    empty = all((d[c] == "").all() for c in meta)
    ok = (len(d) == len(TOY_DRUGS) and empty and ann["status"] == "absent" and len(v) == 0
          and (d["n_metadata_rows"] == 0).all() and (td["targets"] == "").all() and len(td) == len(TOY_DRUGS))
    return ok, (f"drugs {len(d)} rows of {len(TOY_DRUGS)}; metadata columns empty {empty}; status {ann['status']}; "
                f"variants {len(v)}")


def empty_on_failure(ctx):
    """A source that cannot be read is recorded as failed and its tables are written empty with their declared
    columns; nothing of an earlier run stays (VALIDATE-REFERENCE-136)."""
    from tahoemap import schema
    out0 = _toy(ctx)
    root = _tmp(ctx, "tm_ref_fail_")
    try:
        out, cache = os.path.join(root, "out"), os.path.join(root, "cache")
        shutil.copytree(out0, out)
        shutil.copytree(_TOY["cache"], cache)
        before = len(_read(out, "hgnc_symbols.parquet"))
        hg = os.path.join(cache, "hgnc_complete_set.txt")
        with open(hg, "w", encoding="utf-8") as fh:
            fh.write("not\tan\thgnc\ttable\n1\t2\t3\t4\n")
        _run_stage(out, cache)
        rec = _sources(out)["sources"]["hgnc"]
        hs = _read(out, "hgnc_symbols.parquet")
        g = _read(out, "genes.parquet")
        ix = _read(out, "gene_set_index.parquet")
        spec = schema.spec(f"{RD}/hgnc_symbols.parquet")
        cols_ok = list(hs.columns) == [c.name for c in spec.columns]
    finally:
        shutil.rmtree(root, ignore_errors=True)
    ok = (before > 0 and rec["status"] == "failed" and "HGNC" in rec["error"] and len(hs) == 0 and cols_ok
          and (g["hgnc_id"] == "").all() and "hgnc_group" not in set(ix["source"]) and len(g) == len(TOY_GENES))
    return ok, (f"hgnc: {rec['status']} ({rec['error'][:70]}); hgnc_symbols {before} rows before, {len(hs)} after, "
                f"declared columns {cols_ok}; gene ids from HGNC left {int((g['hgnc_id'] != '').sum())}")


# ============================================================================== checks: rules, commands, legacy
NAME_CASES = {"Doxorubicin (hydrochloride)": "DOXORUBICIN", "Methylprednisolone succinate": "METHYLPREDNISOLONE",
              "Betamethasone dipropionate": "BETAMETHASONE DIPROPIONATE", "Docetaxel (Trihydrate)": "DOCETAXEL",
              "olaparib": "OLAPARIB", "Ixazomib citrate": "IXAZOMIB", "α-Tocopherol": "ALPHA-TOCOPHEROL",
              "Clobetasol propionate": "CLOBETASOL PROPIONATE"}


def name_rules(ctx):
    """The drug name rules on fixed strings: salt_words_removed equals the e1e107c molecule key on its cases;
    name_without_bracket_suffix, cation_first, greek_spelt and combination_parts."""
    R = _R()
    M = importlib.import_module("tahoemap.mechanisms")
    got = {k: R.salt_words_removed(k) for k in NAME_CASES}
    bad = {k: v for k, v in got.items() if v != NAME_CASES[k] or v != M.molecule_key(k)}
    other = [(R.name_without_bracket_suffix("Topotecan (hydrochloride)"), "Topotecan"),
             (R.name_without_bracket_suffix("Drug (a (b))"), "Drug"),
             (R.cation_first("Lactate (calcium)"), "calcium Lactate"),
             (R.cation_first("Topotecan (hydrochloride)"), None), (R.greek_spelt("α-Tocopherol"), "alpha-Tocopherol"),
             (R.combination_parts("Sacubitril/Valsartan"), ["Sacubitril", "Valsartan"]),
             (R.combination_parts("Olaparib"), []),
             (R.name_variants("Lactate (calcium)"), [(0, "Lactate (calcium)"), (1, "Lactate"), (2, "calcium Lactate")])]
    wrong = [(g_, w) for g_, w in other if g_ != w]
    return not bad and not wrong, f"molecule-key cases wrong {bad}; other rules wrong {wrong}"


def sources_list(ctx):
    """`python -m tahoemap sources --list` prints data/*.parquet, the four metadata files and the DE include, one per
    line, nothing else (CORE-143)."""
    stream = importlib.import_module("tahoemap.stream")
    R = _R()
    p = subprocess.run([sys.executable, "-m", "tahoemap", "sources", "--list"], cwd=REPO, capture_output=True,
                       text=True, timeout=120)
    lines = p.stdout.splitlines()
    want = ["data/*.parquet"] + [f"metadata/{t}.parquet" for t in stream.META] + [R.TAHOE_DE_INCLUDE]
    ok = p.returncode == 0 and lines == want and len(stream.META) == 4
    return ok, f"exit {p.returncode}; lines {lines}; expected {want}; stderr {p.stderr.strip()[:200]!r}"


# e1e107c columns and dtypes of the legacy units (2.6); its nullable Int columns are float64 here (NaN: none; the
# schema module has no nullable integer dtype)
LEGACY_E1E107C = {
    "annotations.parquet": [("col", "int64"), ("symbol", "str"), ("ensembl_id", "str"), ("hgnc_id", "str"),
                            ("hgnc_symbol", "str"), ("name", "str"), ("locus_group", "str"), ("locus_type", "str"),
                            ("location", "str"), ("chrom", "str"), ("start", "float64"), ("end", "float64"),
                            ("strand", "str"), ("biotype", "str"), ("aliases", "str"), ("prev_symbols", "str"),
                            ("gene_groups", "str"), ("entrez_id", "float64"), ("uniprot", "str"),
                            ("protein_name", "str"), ("function", "str"), ("ncbi_summary", "str"),
                            ("matched_by", "str")],
    "gene_sets.parquet": [("source", "str"), ("set", "str"), ("col", "int64"), ("symbol", "str"), ("set_id", "str"),
                          ("set_size", "int64"), ("n_present", "int64")],
    "string_pairs.parquet": [("col_a", "int64"), ("col_b", "int64"), ("score", "int32")],
    "gene_coords.parquet": [("ensembl_id", "str"), ("symbol", "str"), ("chrom", "str"), ("start", "int64"),
                            ("end", "int64"), ("strand", "str"), ("biotype", "str")],
    "paralogues.parquet": [("col_a", "int64"), ("col_b", "int64"), ("symbol_a", "str"), ("symbol_b", "str"),
                           ("identity", "float32"), ("homology_identity", "float32"), ("homology_type", "str")],
    "drug_annotations.parquet": [("drug", "str"), ("salt_base", "str"), ("tahoe_targets", "str"),
                                 ("tahoe_moa_fine", "str"), ("tahoe_moa_broad", "str"), ("pubchem_cid", "str"),
                                 ("inchikey", "str"), ("chembl_id", "str"), ("chembl_name", "str"),
                                 ("chembl_max_phase", "float64"), ("chembl_matched_by", "str"),
                                 ("chembl_n_mechanisms", "int32"), ("chembl_mechanisms", "str"),
                                 ("chembl_actions", "str"), ("chembl_targets", "str"), ("chembl_atc", "str"),
                                 ("mechanism_classes", "str"), ("annotation_status", "str"),
                                 ("annotation_alert", "str"), ("annotation_note", "str")],
    "drug_mechanisms.parquet": [("drug", "str"), ("chembl_id", "str"), ("mechanism_of_action", "str"),
                                ("action_type", "str"), ("direction", "str"), ("target_chembl_id", "str"),
                                ("target_name", "str"), ("target_type", "str"), ("target_organism", "str"),
                                ("target_genes", "str"), ("n_target_genes", "int32"), ("binding_site", "str"),
                                ("direct_interaction", "float64"), ("classes", "str"), ("refs", "str")],
    "drug_classes.parquet": [("drug", "str"), ("class", "str"), ("label", "str"), ("effect", "str"),
                             ("poison", "bool"), ("targets", "str"), ("verb", "str"), ("source", "str")]}


def _kind(dt):
    s = str(dt)
    return "str" if s in ("object", "str", "string") or s.startswith("string") else s


def legacy_units(ctx):
    """The legacy units of 2.6 have the e1e107c columns and dtypes (nullable integers as float64); the drug files
    hold no class row and empty prose columns; paralogues.parquet only when the Compara rows were read (e1e107c)."""
    out = _toy(ctx)
    probs, n = [], {}
    for f, cols in LEGACY_E1E107C.items():
        t = _read(out, f)
        n[f] = len(t)
        got = [(c, _kind(t[c].dtype)) for c in t.columns]
        if got != cols:
            probs.append(f"{f}: {[x for x in got if x not in cols]} vs {[x for x in cols if x not in got]}")
    a = _read(out, "drug_annotations.parquet")
    m = _read(out, "drug_mechanisms.parquet")
    prose = [c for c in ("annotation_status", "annotation_alert", "annotation_note") if (a[c] != "").any()]
    if (m["direction"] != "").any():
        prose.append("direction")
    # paralogues.parquet exists only when the Compara rows were read (e1e107c): the legacy reader
    # relations.read_sharing_source takes its presence as "paralogues loaded"
    from tahoemap import relations
    src_with = relations.read_sharing_source(out)
    root = _tmp(ctx, "tm_ref_nocompara_")
    try:
        out2, cache2 = os.path.join(root, "out"), os.path.join(root, "cache")
        shutil.copytree(out, out2)
        shutil.rmtree(os.path.join(out2, RD))       # the runner removes the stage's earlier outputs (cli.clean_before)
        shutil.copytree(_TOY["cache"], cache2)
        os.remove(os.path.join(cache2, _R().COMPARA["file"]))
        _run_stage(out2, cache2)
        par_absent = not os.path.exists(os.path.join(out2, RD, "paralogues.parquet"))
        n_cp = len(_read(out2, "compara_pairs.parquet"))
        src_without = relations.read_sharing_source(out2)
        st = _sources(out2)["sources"]["compara"]["status"]
    finally:
        shutil.rmtree(root, ignore_errors=True)
    ok = (not probs and n["drug_classes.parquet"] == 0 and not prose and n["annotations.parquet"] == len(TOY_GENES)
          and n["paralogues.parquet"] > 0 and src_with.startswith("Compara") and par_absent and n_cp == 0
          and st == "offline" and src_without == "HGNC only (paralogues not loaded)")
    return ok, (f"rows {n}; column problems {probs}; non-empty prose columns {prose}; read-sharing source with "
                f"Compara {src_with!r}; without (status {st}): paralogues.parquet absent {par_absent}, compara_pairs "
                f"{n_cp} rows, {src_without!r}")


def need_formula(ctx):
    """need(REAL_DIMS) with nothing cached: the counts are NEED_PLAN (STRING lines and Compara rows twice the links
    and pairs), the holds are those of the phase with the largest sum (need_phases; 'legacy' at full size: 1.27 GB)
    and equal MEM_BYTES x counts; output files by OUT_BYTES (string_links 3.2 B per link, paralogues 14 B per Compara
    pair, a disk_bound for each data-dependent file), downloads 0.25 GB, temporary 0.08 GB. Offline with nothing
    cached every source hold is 0 and the gene tables are the peak; with a cache whose sidecars record counts, the
    counts come from there (STRING links and Compara pairs from n_rows / 2 when only n_rows is recorded)."""
    R = _R()
    common = importlib.import_module("tahoemap.common")
    D = common.REAL_DIMS
    td = _tmp(ctx, "tm_ref_need_")
    try:
        ns = argparse.Namespace(out=td, reference_cache=None, offline=False, memory_gb=None)
        n = R.need(D, ns)
        phases, cnt, src = R.need_phases(D, ns)
        off = R.need(D, argparse.Namespace(out=td, reference_cache=os.path.join(td, "empty"), offline=True,
                                           memory_gb=None))
        cache = os.path.join(td, "cache")
        os.makedirs(cache)
        sf = {s["key"]: s["file"] for s in R.SOURCES}
        for f, side in ((R.COMPARA["file"], {"n_rows": 3000}), (sf["string_links"], {"n_rows": 800}),
                        (sf["string_info"], {})):
            with open(os.path.join(cache, f), "wb") as fh:
                fh.write(b"x" * 10)
            with open(os.path.join(cache, f + ".meta.json"), "w", encoding="utf-8") as fh:
                json.dump(dict(side, bytes=10), fh)
        _ph, c2, s2 = R.need_phases(D, argparse.Namespace(out=td, reference_cache=cache, offline=True,
                                                          memory_gb=None))
    finally:
        shutil.rmtree(td, ignore_errors=True)
    B, P = R.MEM_BYTES, R.NEED_PLAN
    h = n.mem_holds
    lg = phases["legacy"]
    holds_ok = (h == lg and abs(lg["genes"] - D.G * B["gene"] / 1e9) < 1e-12
                and abs(lg["hgnc"] - P["hgnc"] * B["hgnc_record"] / 1e9) < 1e-12
                and abs(lg["string_links"] - P["string_links"] * B["string_link"] / 1e9) < 1e-12
                and abs(lg["compara_pairs"] - P["compara"] * B["compara_pair"] / 1e9) < 1e-12
                and abs(lg["legacy_units"] - P["compara"] * B["paralogue_pair"] / 1e9) < 1e-12
                and abs(phases["string"]["string_lines"] - 2 * P["string_links"] * B["string_line"] / 1e9) < 1e-12
                and abs(phases["compara"]["compara_rows"] - 2 * P["compara"] * B["compara_row"] / 1e9) < 1e-12
                and abs(phases["gene_tables"]["gene_tables"] - D.G * B["gene_peak"] / 1e9) < 1e-12
                and all(src[k] == "plan" for k in ("hgnc", "gtf", "lines", "links", "rows", "pairs")))
    disk, bound = n.disk_bytes, n.disk_bound
    files_ok = (disk[f"{RD}/genes.parquet"] == D.G * 900 and bound[f"{RD}/genes.parquet"] == D.G * 3000
                and disk[f"{RD}/string_links.parquet"] == round(P["string_links"] * 3.2)
                and disk[f"{RD}/paralogues.parquet"] == P["compara"] * 14
                and disk[f"{RD}/compara_pairs.parquet"] == P["compara"] * 14
                and f"{RD}/token_ensembl_ids.parquet" not in bound)
    output = sum(v for k, v in disk.items() if not k.startswith("cache:")) / 1e9
    down = sum(v for k, v in disk.items() if k.startswith("cache:")) / 1e9
    tmp = sum(n.tmp_bytes.values()) / 1e9
    side_ok = (c2["rows"] == 3000 and c2["pairs"] == 1500 and c2["lines"] == 800 and c2["links"] == 400
               and s2["pairs"] == s2["links"] == "cache" and c2["hgnc"] == 0)
    ok = (holds_ok and files_ok and side_ok and round(n.mem_gb, 2) == 1.27 and round(down, 2) == 0.25
          and round(tmp, 2) == 0.08 and off.mem_holds.get("hgnc") == 0 and "gene_tables" in off.mem_holds
          and not any(k.startswith("cache:") for k in off.disk_bytes))
    return ok, (f"memory {n.mem_gb:.3f} GB (phase legacy: {', '.join(f'{k} {v:.3f}' for k, v in h.items())}; "
                f"{n.notes[1]}); output {output:.3f} GB; downloads {down:.3f} GB; temporary {tmp:.3f} GB; offline "
                f"without cache {off.mem_gb:.3f} GB ({off.notes[1]}); from sidecars n_rows 3000 / 800: pairs "
                f"{c2['pairs']}, links {c2['links']}")


# memory rule (contract 9.6) on a small full synthetic cache: every source of the stage at MEMORY_SIZE x full size
MEMORY_SIZE = 0.1
_CHILD = """import json, sys
sys.path.insert(0, sys.argv[1])
import argparse
from tahoemap import common, reference as R
R.log = lambda *a, **k: None
ns = argparse.Namespace(offline=True, reference_cache=sys.argv[3], memory_gb=6.0, refresh_reference=False, tries=1,
                        timeout=10, sources=None, min_string_score=None, out=sys.argv[2])
R.run_stage(sys.argv[2], ns)
hwm = None
try:
    with open("/proc/self/status") as fh:
        hwm = [int(x.split()[1]) / 1e6 for x in fh if x.startswith("VmHWM")][0]
except (OSError, IndexError):
    mb = common.peak_rss_mb()
    hwm = None if mb is None else mb * 1.048576e-3
print("PEAK_GB", json.dumps(hwm))
"""


def _write_full_cache(out, cache, meta_path, f, seed=7):
    """A toy OUT with G = 62,713 x f tokens and a cache with every source at f x full size (HGNC 45,000 records,
    UniProt and STRING 19,622 proteins, 6.86 M STRING links written in both directions, 1.5 M Compara pairs written
    in both directions, Reactome about 2,700 sets): the shapes of the synthetic full-size run of the delivery."""
    R = _R()
    rng = np.random.default_rng(seed)
    G, NH, NP = int(62713 * f), int(45000 * f), int(19622 * f)
    NL, NC = int(6_860_000 * f), int(1_500_000 * f)
    _write_toy_out(out, meta_path)
    keys = os.path.join(out, "atlas", "effects", "keys")
    gid = np.array([f"ENSG{i:011d}" for i in range(G)], dtype=object)
    sym = [f"GN{i}" for i in range(G)]
    ens = [gid[i] + (";" + gid[(i + 7) % G] if i % 100 == 1 else "") if i % 200 != 3 else gid[i - 1]
           for i in range(G)]
    pd.DataFrame({"col": np.arange(G, dtype=np.int32), "token_id": np.arange(G, dtype=np.int64) + 1000,
                  "symbol": [sym[i] if i % 50 else sym[i - 1] for i in range(G)], "ensembl_id": ens,
                  "reads_total": rng.integers(0, 10 ** 6, G)}).to_parquet(os.path.join(keys, "genes.parquet"),
                                                                       index=False)
    info = os.path.join(out, "atlas", "effects", "info.json")
    with open(info, encoding="utf-8") as fh:
        d = json.load(fh)
    d["dims"]["G"] = G
    with open(info, "w", encoding="utf-8") as fh:
        json.dump(d, fh)
    os.makedirs(cache, exist_ok=True)
    fp = {s["key"]: os.path.join(cache, s["file"]) for s in R.SOURCES}
    cols = HGNC_COLS + [f"x{k}" for k in range(40)]
    with open(fp["hgnc"], "w", encoding="utf-8") as fh:
        fh.write("\t".join(cols) + "\n")
        for j in range(NH):
            r = [f"HGNC:{j + 1}", sym[j], f"gene name number {j} protein coding long text", "protein-coding gene",
                 "gene with protein product", "Approved", f"{j % 22 + 1}q{j % 30}.{j % 9}",
                 f"AL{j}|AK{j}" if j % 3 == 0 else "", f"OLD{j}" if j % 4 == 0 else "",
                 f"Group {j % 900}" if j % 2 else "", str(j % 900) if j % 2 else "", str(10000 + j), gid[j],
                 f"P{j:05d}" if j < NP else ""] + [f"v{j}" if k % 4 == 0 else "" for k in range(40)]
            fh.write("\t".join(r) + "\n")
    with gzip.open(fp["ensembl"], "wt", encoding="utf-8", compresslevel=1) as fh:
        fh.write("#!genome-build GRCh38.p14\n")
        for i in range(G):
            ch = str(i % 22 + 1) if i % 97 else "KI270728.1"
            fh.write(f'{ch}\tensembl\tgene\t{1000 + i * 10}\t{1500 + i * 10}\t.\t{"+-"[i % 2]}\t.\tgene_id '
                     f'"{gid[i]}"; gene_version "1"; gene_name "{sym[i]}"; gene_source "ensembl"; '
                     f'gene_biotype "protein_coding";\n')
            if i < NP:
                fh.write(f'{ch}\tensembl\tCDS\t{1000 + i * 10}\t{1100 + i * 10}\t.\t+\t0\tgene_id "{gid[i]}"; '
                         f'transcript_id "ENST{i:011d}"; protein_id "ENSP{i:011d}";\n')
    fn = "FUNCTION: " + "catalyses a reaction {ECO:0000269|PubMed:123} " * 15
    pd.DataFrame({"Entry": [f"P{j:05d}" for j in range(NP)], "Reviewed": "reviewed",
                  "Gene Names (primary)": sym[:NP],
                  "Protein names": [f"Protein {j} (EC 1.1.1.{j % 9}) [Cleaved into: X]" for j in range(NP)],
                  "Function [CC]": fn, "HGNC": [f"HGNC:{j + 1};" for j in range(NP)],
                  "GeneID": [f"{10000 + j};" for j in range(NP)]}).to_csv(fp["uniprot"], sep="\t", index=False)
    with gzip.open(fp["ncbi"], "wt", encoding="utf-8", compresslevel=1) as fh:
        fh.write("#tax_id\tGeneID\tSource\tSummary\n")
        for j in range(NH):
            fh.write(f"9606\t{10000 + j}\tRefSeq\t{'This gene encodes a protein. ' * 12}\n"
                     f"10090\t{900000 + j}\tRefSeq\tmouse text\n")
    with open(fp["hallmark"], "w", encoding="utf-8") as fh:
        for k in range(50):
            fh.write(f"HALLMARK_{k}\thttp://x/{k}\t" + "\t".join(sym[i] for i in rng.integers(0, NH, 200)) + "\n")
    lines = [f"Pathway {k}\tR-HSA-{k}\t" + "\t".join(sym[i] for i in rng.integers(0, NH, int(rng.integers(5, 300))))
             for k in range(int(2700 * max(f, 0.25)))]
    with zipfile.ZipFile(fp["reactome"], "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("ReactomePathways.gmt", "\n".join(lines) + "\n")
    pid = np.array([f"9606.ENSP{i:011d}" for i in range(NP)], dtype=object)
    with gzip.open(fp["string_info"], "wt", encoding="utf-8") as fh:
        fh.write("#string_protein_id\tpreferred_name\tprotein_size\tannotation\n")
        fh.write("".join(f"{pid[i]}\t{sym[i]}\t300\tannotation text\n" for i in range(NP)))

    def pairs(n):
        a, b = rng.integers(0, NP, int(n * 1.3)), rng.integers(0, NP, int(n * 1.3))
        k = np.unique(np.minimum(a, b).astype(np.int64) * NP + np.maximum(a, b))
        k = k[(k // NP) != (k % NP)][:n]
        return k // NP, k % NP
    lo, hi = pairs(NL)
    sc = rng.integers(150, 1000, len(lo))
    p1, p2, s2 = np.r_[lo, hi], np.r_[hi, lo], np.r_[sc, sc]
    o = np.lexsort((p2, p1))
    with gzip.open(fp["string_links"], "wt", encoding="utf-8", compresslevel=1) as fh:
        fh.write("protein1 protein2 combined_score\n")
        for s in range(0, len(o), 500_000):
            j = o[s:s + 500_000]
            fh.write("\n".join(f"{x} {y} {z}" for x, y, z in zip(pid[p1[j]], pid[p2[j]], s2[j])) + "\n")
    lo, hi = pairs(NC)
    iden = rng.uniform(5, 99, (len(lo), 2))
    with gzip.open(os.path.join(cache, R.COMPARA["file"]), "wt", encoding="utf-8", compresslevel=1) as fh:
        fh.write("\t".join(R.COMPARA_KEEP) + "\n")
        for a, b, (i1, i2) in zip(lo.tolist(), hi.tolist(), iden):
            x, y, t = gid[a], gid[b], "within_species_paralog" if (a + b) % 10 else "other_paralog"
            fh.write(f"{x}\t{y}\t{t}\t{i1:.4f}\t{i2:.4f}\n{y}\t{x}\t{t}\t{i2:.4f}\t{i1:.4f}\n")
    with open(os.path.join(cache, R.CHEMBL_FILE), "w", encoding="utf-8") as fh:
        json.dump(_snapshot(), fh)
    return G


def _measured_run(out, cache):
    """Peak RSS (GB) of the stage run in a fresh interpreter (VmHWM; getrusage elsewhere), or None."""
    r = subprocess.run([sys.executable, "-c", _CHILD, REPO, out, cache], capture_output=True, text=True,
                       timeout=1800, env=dict(os.environ))
    if r.returncode != 0:
        raise AssertionError(f"the stage failed: {r.stderr[-2000:]}")
    got = [x for x in r.stdout.splitlines() if x.startswith("PEAK_GB ")]
    return json.loads(got[-1].split(" ", 1)[1]) if got else None


def memory_rule(ctx):
    """Contract 9.6 memory rule on a small full synthetic cache (MEMORY_SIZE x the full-size sources: every source
    read; STRING lines and Compara rows in both directions): the stage runs twice in a fresh interpreter. Run 1 (the
    cache sidecars record no counts: need from NEED_PLAN): peak RSS <= 1.10 x mem_need + 0.10 GB. The run records the
    row counts in the sidecars; run 2 (need from those counts): peak <= 1.10 x mem_need + 0.10 GB and
    mem_need <= 3 x peak + 0.5 GB; output bytes of each file with a disk_bound <= the bound, the other files within
    10 % + 1 MB of disk_bytes."""
    R = _R()
    common = importlib.import_module("tahoemap.common")
    root = _tmp(ctx, "tm_ref_memory_")
    try:
        out, cache = os.path.join(root, "out"), os.path.join(root, "cache")
        G = _write_full_cache(out, cache, os.path.join(root, "hf", "metadata", "drug_metadata.parquet"), MEMORY_SIZE)
        dims = dataclasses.replace(common.REAL_DIMS, G=G, DR=len(TOY_DRUGS))
        ns = argparse.Namespace(out=out, reference_cache=cache, offline=True, memory_gb=6.0)
        need1 = R.need(dims, ns)
        peak1 = _measured_run(out, cache)
        if peak1 is None:
            raise H.Skip("peak RSS not measurable here (no /proc and no getrusage or psutil)")
        need2 = R.need(dims, ns)
        _ph, cnt, src = R.need_phases(dims, ns)
        shutil.rmtree(os.path.join(out, RD))              # the runner removes the stage's outputs before a run
        peak2 = _measured_run(out, cache)
        bad = []
        for k, v in sorted(need2.disk_bytes.items()):
            p = os.path.join(out, k)
            if k.startswith("cache:") or not os.path.exists(p):
                continue
            got = os.path.getsize(p)
            lim = need2.disk_bound.get(k)
            if (got > lim) if lim is not None else abs(got - v) > 0.10 * v + 2 ** 20:
                bad.append(f"{k} {got:,} against {v:,} (bound {lim})")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    from_cache = all(src[k] == "cache" for k in ("hgnc", "gtf", "uniprot", "ncbi", "lines", "links", "rows", "pairs"))
    ok1 = peak1 <= 1.10 * need1.mem_gb + 0.10
    ok2 = peak2 <= 1.10 * need2.mem_gb + 0.10 and need2.mem_gb <= 3 * peak2 + 0.5
    return (ok1 and ok2 and from_cache and not bad), (
        f"G {G:,}, STRING lines {cnt['lines']:,}, Compara rows {cnt['rows']:,}; run 1 peak {peak1:.3f} GB, "
        f"need {need1.mem_gb:.3f} (limit {1.10 * need1.mem_gb + 0.10:.3f}); run 2 peak {peak2:.3f} GB, need "
        f"{need2.mem_gb:.3f} (limit {1.10 * need2.mem_gb + 0.10:.3f}; {need2.notes[1]}); counts from the sidecars "
        f"{from_cache}; disk problems {bad}")


def legacy_writers(ctx):
    """reference.LEGACY_WRITERS == ('_write_legacy_drug_files',); `mechanisms.assign_classes` is used in
    reference.py only inside that function, and test_contract.deprecated_unused names no use in reference.py
    (FEASIBILITY-8)."""
    R = _R()
    path = os.path.join(REPO, "tahoemap", "reference.py")
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    uses = []
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for n_ in ast.walk(fn):
                if isinstance(n_, ast.Attribute) and n_.attr == "assign_classes":
                    uses.append(fn.name)
    top = [n_ for n_ in tree.body if not isinstance(n_, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
           for x in ast.walk(n_) if isinstance(x, ast.Attribute) and x.attr == "assign_classes"]
    TC = importlib.import_module("test_contract")
    v = TC.c_deprecated_unused()
    text = json.dumps(v, default=str) if not isinstance(v, str) else v
    ref_uses = re.findall(r"tahoemap\.reference:\d+ uses \w+", text)
    ok = (R.LEGACY_WRITERS == ("_write_legacy_drug_files",) and set(uses) == {"_write_legacy_drug_files"}
          and not top and not ref_uses)
    return ok, (f"LEGACY_WRITERS {R.LEGACY_WRITERS}; assign_classes used in {sorted(set(uses))}, at module level "
                f"{len(top)}; deprecated_unused uses in reference.py {ref_uses}")


def _x1_equal(out, keys):
    from tahoemap import schema
    sp = importlib.import_module("tahoemap.surface_parts")
    part = importlib.import_module("tahoemap.surface_parts.reference")
    fn = sp.section("X1")
    order = [c.name for c in schema.spec(f"{RD}/genes.parquet").columns if c.name in part.X1_COLUMNS]
    g = _read(out, "genes.parquet")
    bad = []
    for k in keys:
        s = fn(out, int(k), {})
        want = g.loc[g["col"] == int(k), order].reset_index(drop=True)
        if list(s.rows.columns) != order or not s.rows.equals(want) or s.sid != "X1" or s.k != len(want):
            bad.append(int(k))
    return bad, order


def dossier_sections(ctx):
    """Section X1 (tahoemap/surface_parts/reference.py) of a token equals its row of reference/genes.parquet, columns
    in FileSpec order (8.7), on the toy run and, when present, on the converted fixture run."""
    out = _toy(ctx)
    bad, order = _x1_equal(out, range(len(TOY_GENES)))
    fixture = ""
    if _fixture_converted(ctx):
        g = _read(ctx.out, "genes.parquet", ["col"])
        keys = g["col"].iloc[:: max(1, len(g) // 20)].tolist()
        bad_f, _o = _x1_equal(ctx.out, keys)
        bad += [f"fixture {k}" for k in bad_f]
        fixture = f"; fixture: {len(keys)} tokens"
    return not bad, f"columns {order}; toy: {len(TOY_GENES)} tokens{fixture}; different {bad[:5]}"


# ============================================================================== output part (fixture run)
def _fixture_converted(ctx):
    if not ctx.out:
        return False
    p = os.path.join(ctx.out, "stages", "reference.json")
    try:
        with open(p, encoding="utf-8") as fh:
            st = json.load(fh)
    except (OSError, ValueError):
        return False
    return st.get("version") == _R().VERSION


def output_fixture(ctx):
    """On the seed-0 fixture run: every file of 2.5 exists and validates against its FileSpec; genes rows = G, drugs
    rows = DR; gtf_genes 295 rows; the sources other than the GTF and ChEMBL are offline and their tables empty;
    ChEMBL parents reported."""
    if not ctx.out:
        raise H.Skip("no fixture output (run tests/run_tests.py --seed 0 first)")
    if not _fixture_converted(ctx):
        raise H.Skip("the fixture output's reference stamp is not of this version")
    from tahoemap import common, schema
    out = ctx.out
    dims = common.dims_of(out)
    probs = []
    specs = list(schema.load().specs)
    ref_specs = [s for s in specs if s.package == "reference" and s.stage == RD and "/flags/" not in s.path
                 and "*" not in s.path and "{" not in s.path and s.kind == "parquet"]
    for s in ref_specs:
        p = os.path.join(out, *s.path.split("/"))
        if not os.path.exists(p):
            if s.required:
                probs.append(f"{s.path} missing")
            continue
        t = pd.read_parquet(p)
        pr = schema.validate_frame(t, s)
        if pr:
            probs.append(f"{s.path}: {pr[:2]}")
    g = _read(out, "genes.parquet", ["col"])
    d = _read(out, "drugs.parquet", ["drug_rank", "is_vehicle", "chembl_parent"])
    gt = _read(out, "gtf_genes.parquet", ["gtf_row"])
    src = _sources(out)["sources"]
    off = {k: v["status"] for k, v in src.items() if k not in ("ensembl", "chembl")}
    offline_keys = {"hgnc", "uniprot", "ncbi", "reactome", "hallmark", "string_links", "string_info", "compara"}
    empty = {f: len(_read(out, f, None)) for f in ("hgnc_symbols.parquet", "gene_set_index.parquet",
                                                    "gene_set_members.parquet", "string_proteins.parquet",
                                                    "string_links.parquet", "compara_pairs.parquet")}
    drugs = d[~d["is_vehicle"].astype(bool)]
    n_parent = int((drugs["chembl_parent"] != "").sum())
    ok = (not probs and len(g) == dims.G and len(d) == dims.DR and len(gt) == 295
          and set(off.values()) == {"offline"} and not any(empty.values()) and set(off) == offline_keys
          and src["ensembl"]["status"] == "cached")
    return ok, (f"{len(ref_specs)} parquet files validated, {len(probs)} with problems {probs}; genes {len(g)} "
                f"(G {dims.G}); drugs "
                f"{len(d)} (DR {dims.DR}); gtf_genes {len(gt)}; ChEMBL parent for {n_parent} of {len(drugs)} drugs "
                f"(chembl {src['chembl']['status']}: {src['chembl']['error']}); other sources {off}; their tables "
                f"{empty}")


CHECKS = [fetch_atomic, gtf_cache_digest, compara_blocks, chembl_requests_logged, chembl_without_pubchem_failed,
          metadata_absent, no_gpt_column, every_token, hgnc_steps_many_to_one, coords_steps, uniprot_entrez_all,
          sets_every_member, symbol_count_any_position, string_every_link, source_rows_counted, chembl_candidates_all,
          metadata_variants, empty_on_failure, name_rules, sources_list, legacy_units, need_formula, memory_rule,
          legacy_writers, dossier_sections, output_fixture]


def run(ctx, only=None):
    """[(check name, value)] for the runner (statuses by tests/_helpers.to_status)."""
    res = []
    try:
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
    finally:
        _cleanup()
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
    ctx = H.Ctx(REPO, work, a.seed, data, out if os.path.isdir(os.path.join(out, "stages")) else "", {}, False,
                landed=set(H.landed_packages() or ()))
    t0 = time.time()
    n = {}
    for name, val in run(ctx, set(a.only.split(",")) if a.only else None):
        st, det = H.to_status(f"test_reference::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_reference", f"test_reference::{name}", st, det, 0.0, package="reference"))
    print(f"\ntest_reference: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
