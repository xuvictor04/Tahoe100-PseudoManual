# Stage `reference`: source records matched to tokens and drugs

Definitions and numbers only (50-reference-xref section 9). The columns, their roles and their rules are listed in
`reference/README.md` (generated from `tahoemap/schema_parts/reference.py`); the flags in
[docs/flags/reference.md](flags/reference.md).

**Where cross-references enter.** The numeric stages (build to comparisons) use counts and the experimental design
only. Public annotation, drug annotation, published gene lists and lists compiled for this suite enter afterwards,
in two stages: `reference` reads the source files and records which Tahoe token or drug each source record matches,
and `xref` joins those records to the finished numbers. Neither stage changes a number of an earlier stage, and no
earlier stage reads their files. Every column holding source text or a value computed from it has the role `xref` in
the README tables; every column whose value depends on a name rule names that rule.

**reference: one row per token and per drug.** `reference/genes.parquet` has one row for every gene token of Tahoe's
gene metadata (62,713), tokens without reads included. For each token it lists the HGNC record found by the first of
four steps that gives one (Ensembl id, approved symbol, a previous symbol of exactly one record, an alias of exactly
one record), the step used, and how many tokens share that record; Ensembl GTF coordinates with the step that found
the GTF row and the number of candidate rows; the UniProt entry with every matching accession; NCBI GeneIDs and the
NCBI summary as given. Shortened texts (`function`) sit beside the full source text (`function_full`). Every source
table is also written whole: every GTF gene row, every gene-set member with the tokens its symbol reaches, every STRING
protein and link with its combined_score (0-1000), every Compara paralogue pair with both identities, every ChEMBL
candidate of every drug with the route that found it. No size, score or chromosome cut removes a record; readers apply
cuts and state them. `reference/drugs.parquet` has one row per drug of the design with Tahoe's drug metadata as given
(differing rows of one drug are kept, joined with " || "), the name-rule keys and the ChEMBL parent chosen by a fixed
route order. The metadata column of AI-written approval notes is not read; `reference/sources.json` records its name
and the reason under `columns_not_read`, and the URL,
status, size, sha256 and release of every source.

**Matching rules.** A Tahoe symbol reaches every token that carries it; a published symbol also reaches the tokens
matched to the HGNC record that has it as approved symbol, or as the previous symbol of one record only. Drug labels
reach ChEMBL by structure (PubChem CID to InChIKey) and by four name rules (the label; the label without a trailing
bracketed group; a cation written first; trailing salt words removed), each also with Greek letters spelt out. Every
match is kept with the rule that made it; where several records match, the row shows the count and a flag.

**Suite lists.** `tahoemap/data/control_sets.json` and `tahoemap/data/drug_classes.json` were compiled for this suite
and are not published lists. They are read only with `--with-suite-lists` (stage `xref`); the reference stage reads
neither. Its legacy drug files (`drug_annotations.parquet`, `drug_mechanisms.parquet`, `drug_classes.parquet`, kept
for the readers of e1e107c until round 9) hold no suite class: `drug_classes.parquet` has no rows and the text columns
written from rules are empty.

**Flags.** The reference flags (`docs/flags/reference.md`) mark rule results on these tables (several Ensembl ids,
HGNC records, NCBI GeneIDs or GTF rows for one token; one id, record or symbol on several tokens; differing metadata
rows of one drug; several ChEMBL parents; structure and name routes without a shared parent). They change no value.
`genes.parquet` and `drugs.parquet` list the ids of the flags set on each row in `flag_ids` (the gene list also holds
the core flags `no_reads_in_source` and `gene_pooled_cpm_lt_min`).

**Sources and downloads.** HGNC complete set, Ensembl GTF (release 112), UniProt reviewed human entries, NCBI
gene_summary, Reactome pathways, MSigDB hallmark sets, STRING links and proteins (v12.0), Ensembl Compara human
paralogues (release 112, filtered while streamed) and the ChEMBL records of the screen's drugs (with PubChem
InChIKeys). Each download is written to `<cache>/<file>.part` and moved into place; its `.meta.json` sidecar records
the URL, time, bytes, sha256 and release. A source that is offline or fails leaves its tables empty with their
columns, and `sources.json` records its status (`downloaded`, `cached`, `failed`, `offline`, `absent`).
`python -m tahoemap sources --list` prints the Tahoe files a run reads (one include pattern per line).

**Memory and disk at full size** (from `reference.need`): 1.27 GB memory, 0.21 GB output (0.57 GB at most), 0.25
GB downloads when not cached, 0.08 GB temporary (the largest `.part` file). Memory is counted per phase of the stage,
with everything held at once in that phase: the gene tables (0.77 GB), the STRING read (every links line as one
8-byte key and the read block: 0.90 GB), the Compara read (the links table and every Compara row as integer codes:
1.16 GB) and the legacy units (genes, gene sets, links and Compara pairs, and the paralogue token pairs: 1.27 GB, the
peak). The counts come from the cache: after each read the run records the rows of the file in its `.meta.json`
sidecar, and `need` reads them; a file not yet read is counted at its full size (`NEED_PLAN`). The bytes per row
(`MEM_BYTES`) were measured on a synthetic cache with every source at full size (62,713 genes, 13.72 M STRING lines,
3.0 M Compara rows: peak 1.10 GB) and at a quarter of it (peak 0.46 GB), with about 15 % added. Output sizes are per
row (`OUT_BYTES`); the files whose size depends on the text of the sources (genes, annotations) or on the data
(string_pairs, paralogues, gene sets) carry an upper bound as well.

**Every record counted.** A source record that is not written to a table is counted in `sources.json`
(`rows_skipped`, its ids in `skipped_ids`, the reason in `skipped_reason`): UniProt rows not marked reviewed, later
human NCBI rows of a GeneID (the first row's summary is used), Compara rows whose two gene ids are equal and lines
with another number of fields. A STRING protein that the info file lacks still gets a `string_proteins` row (after
the info rows, `placed_by` -1, no preferred name), so every links line is part of a written link;
`proteins_not_in_info` counts them.
