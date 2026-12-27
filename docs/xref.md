# Stage `xref`: cross-references joined to the finished numbers

Definitions and numbers only (50-reference-xref section 9). The columns, their roles and their rules are listed in
`xref/README.md` (generated from `tahoemap/schema_parts/xref.py`); the flags in [docs/flags/xref.md](flags/xref.md);
the source records in [docs/reference.md](reference.md).

**Where cross-references enter.** The numeric stages (build to comparisons) use counts and the experimental design
only. Public annotation, drug annotation, published gene lists and lists compiled for this suite enter afterwards,
in two stages: `reference` reads the source files and records which Tahoe token or drug each source record matches,
and `xref` joins those records to the finished numbers. Neither stage changes a number of an earlier stage, and no
earlier stage reads their files. Every column holding source text or a value computed from it has the role `xref` in
the README tables; every column whose value depends on a name rule names that rule.

**Parts.** The stage runs the parts named by `--xref-parts` (default `effects,crossref,genotype`) in that order; each
part writes only under `xref/<part>/`. A part whose module does not exist yet is listed in
`xref/info.json["parts_skipped"]`; the record of a part not run now is kept from the earlier run.

**xref effects.** The S-phase and G2/M-phase lists of Tirosh et al. (2016), with later HGNC symbols recorded as
additions, are summed into module columns by the same per-column computation core applies to a single token
(`atlas_core.token_set_effects`). For every token the pooled lfc over drug-doses is regressed on the two modules' pooled
lfc (one Huber reweighting at CC_HUBER robust SDs; every drug-dose with values, no flag selects rows); the slopes are
written whenever the 3 x 3 system is solvable, with the number of drug-doses used and the condition number. At every
drug-dose the predicted part `pred = S x slope_S + G x slope_G` uses slopes fitted without that drug-dose, and
`cc_share = min(abs(pred) / abs(lfc), 1)` when pred and lfc have one sign (0 otherwise). The uncorrected pooled lfc
(`DD_lfc_W0`) gives the same columns with suffix `_W0`. `corr_with_s` / `corr_with_g2m` are Pearson r over
non-vehicle wells between the token's well values and the module's after the position correction (`W2` and the
module's `Z_unscaled`); `corr_with_s_W0` / `corr_with_g2m_W0` are the same r on the uncorrected well values (`W1` and
the module's `W1`). The graph modules' pooled z is correlated with
each xref module over drug-doses, with a permutation null of COV_PERM draws.

**xref crossref.** Each gene pair of the relations table and of the comparisons level pairs is written once, with a
bit per table it comes from and both tokens' coordinates (columns of the lower key first, swapped with the pair), the
distance between the two genes, which token is 5' on a shared strand,
the pooled CPM ratio, every shared gene set, the STRING score, Compara identity and the HGNC name rules for
pseudogenes and read-through genes. Each drug carries Tahoe's annotation and ChEMBL's records side by side: the target
sets of both sources (human targets for the comparison; every organism listed), their counts in both, only one, and
shared HGNC groups. Each ordered pair of drug-doses carries whether the drugs share a ChEMBL parent, a Tahoe moa-fine
text or targets, their called-token counts and the pooled cosine; with `--with-suite-lists` also whether they share a
label without bracket suffix.

**Drug-target comparisons (D2).** A class is a (source, action text, target symbol) triple from Tahoe's targets and
moa-fine text or from a ChEMBL record of a single protein, protein family or chimeric protein target; its members are
drugs of the design. For each class, direction (up, down) and token, each drug's value is the largest z (up) or -z
(down) over its drug-doses; drugs are ranked over the screen (ties at the largest rank); for j = 2..N the
hypergeometric tail of finding j members among the top m_j drugs is computed, the smallest is kept, and p = min(1,
(N - 1) x that tail). The z are the position-corrected `DD_z`; the table has no uncorrected twin. Every p is one
of the values (N - 1) x tail(j, m) of a finite table per class size N, so BH q is computed over every finite p of
the table from the counts of those values (the same q as from the sorted p values, without holding them). Every
(class, direction, token) row is
written; the class's own target tokens carry the flag `dt_gene_is_class_target`. The table holds counts, p and q; it
holds no sign, grade or reading.

**Suite lists.** `tahoemap/data/control_sets.json` and `tahoemap/data/drug_classes.json` were compiled for this suite
and are not published lists. They are read only with `--with-suite-lists`; every file and flag from them is labelled
`suite list` and has source `suite_list:<list>`. Without the option no such file or flag exists.

**Flags.** Reference and xref flags (`docs/flags/reference.md`, `docs/flags/xref.md`) mark rule results on these
tables (several records for one token, two drugs sharing a label without bracket suffix with a low pooled cosine,
genes within 50 kb, cell-cycle share at most 0.5). They change no value.

**Memory and disk at full size** (`xref.need` at `common.REAL_DIMS`, G 62,713 tokens, D 1,132 drug-doses, parts
effects and crossref, without suite lists): 0.83 GB memory (0.08 GB interpreter; 0.43 GB process base: the imported
libraries and what earlier phases leave resident, 0.15 GB + 4.5 kB per token as measured; and the largest phase:
0.31 GB for the pair flags of 6.27 M gene pairs, with the STRING pairs, 0.30 GB, and the gene-pair blocks, 0.29 GB,
next), 2.10 GB output (bound 5.97 GB: the drug-target table 0.75 GB, bound 1.63 GB; the gene pairs, whose compressed
size depends on the data, bound 2.51 GB; four cell-cycle arrays of 0.28 GB), 0.50 GB temporary (the drug-target
statistics, int16 x 4 per row). With `--with-suite-lists`: 0.83 GB, 2.19 GB (bound 6.18 GB). The bytes per unit of
every phase were measured (`tests/test_xref.py::phase_memory`, `::stage_memory`). Measured on synthetic data (stage
alone, peak resident size, D 283, 206 drug-target tests): 1,222 tokens 0.25 GB (need 0.30 GB), 6,222 tokens 0.36 GB
(need 0.43 GB), 12,222 tokens 0.44 GB (need 0.67 GB).
