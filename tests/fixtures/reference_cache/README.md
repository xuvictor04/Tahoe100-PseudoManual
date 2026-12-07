# Offline reference fixture

The tests run the reference stage offline (`--offline --reference-cache <copy of this folder>`). The two files here
are cuts of full source files, holding only what the synthetic data names.

| File | Source | Release | Counts |
|---|---|---|---|
| `Homo_sapiens.GRCh38.112.gtf.gz` | Ensembl GTF, `Homo_sapiens.GRCh38.112.gtf.gz` (release 112) | Ensembl 112 | 5 header lines; 295 genes (the 246 Ensembl ids of `tests/tahoe_meta_snapshot.NAMED_GENES` and the 49 further `Driver_Gene_Symbol` genes of its `CELL_LINE_ROWS`) |
| `chembl_drugs.json` | a full ChEMBL fetch of the reference stage (`reference/downloads/chembl_drugs.json`) | ChEMBL_37 (release date 2026-05-01), fetched 2026-11-10T02:15:18Z | 94 synthetic drug labels (`tests/tahoe_meta_snapshot.DRUG_ROWS`), plus the 16 drugs of `tahoe_rows` (110 drug rows), 134 molecules, 129 action records (ChEMBL `drug_mechanism` rows), 75 targets |

## How to cut them

`tools/cut_reference_fixture.py` downloads nothing. With the full GTF and a folder holding the `chembl_drugs.json` of
a full fetch:

```
python3 tools/cut_reference_fixture.py --gtf Homo_sapiens.GRCh38.112.gtf.gz --chembl-cache <cache folder> --out <dir>
```

writes the header lines and every gene, transcript and CDS record of the panel genes, in source order (gzip level 9,
mtime 0), and the ChEMBL records of the 94 synthetic drug labels (keys sorted; `chembl_release`, `fetched` and the
other fetch fields copied from the cache). The committed files differ from that default cut in two ways:

- the committed GTF holds the gene records only (no transcript or CDS record) and its gzip header carries a file
  name and a time stamp; `--features gene` gives the same text;
- the committed `chembl_drugs.json` also holds the 16 real drugs that the reference unit tests read (`tahoe_rows`);
  `--tahoe-rows <file holding those rows>` keeps them.

So the command that gives the committed content (the decompressed GTF text, and the same JSON values) is:

```
python3 tools/cut_reference_fixture.py --gtf Homo_sapiens.GRCh38.112.gtf.gz --chembl-cache <cache folder> \
    --out <dir> --features gene --tahoe-rows tests/fixtures/reference_cache/chembl_drugs.json
```

The earlier cut was made by `make_fixture2.py`, a script that is not in the repository. The fixture bytes are
unchanged since then; `tests/test_harness.py::reference_fixture` checks the counts above.
