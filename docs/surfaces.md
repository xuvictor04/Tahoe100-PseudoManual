# The surfaces: what they select, order and compute on display

The surfaces are the vault (`vault/`), the gene map (`map/`), the explorer (`explorer/`; its pages:
[explorer.md](explorer.md), its data files: [explorer-data.md](explorer-data.md)), the look-ups and the dossier. The
text below is 70-surfaces section 7 of the objectivity spec.

<!-- gen:stages vault -->
Status of `vault`: e1e107c behaviour until package vault lands.
<!-- /gen:stages -->

<!-- gen:stages map -->
Status of `map`: e1e107c behaviour until package map lands.
<!-- /gen:stages -->

<!-- gen:stages explorer -->
Status of `explorer`: e1e107c behaviour until package explorer-data lands.
<!-- /gen:stages -->

<!-- gen:stages lookups -->
Status of the look-ups (`gene`, `drug`, `line`, `pair`, `module`, `similar`, `signature`): e1e107c behaviour until
package lookups lands.
<!-- /gen:stages -->

The surfaces compute almost nothing; they select, order and show the numbers the stages wrote. Every rule below is
applied to every entity the same way, from counts and the design only (A1), with ties broken by the label-free keys.

1. **What each surface shows.** For a gene token: its read total and data digest, pooled and per-line expression,
   its pooled response to every drug-dose (log2 fold change against the plate's drug-well median of the line, z after
   the plate factor, one-sided BH q, the call; each with its uncorrected twin), its per-line counts, the single
   (drug-dose, line) cells with the largest per-line z, its place in the vector space and the nodal map, its partners
   by cosine, its module, and its rows in the comparisons tables. For a drug-dose: the same quantities from the other
   side (every token), the lines by selectivity and relative abundance, the nearest drug-doses by cosine, its wells and
   plates. For a line: baseline specificity of every token, the drug-doses by relative abundance and by selectivity,
   the strongest single cells, the components. For a module: members by projection, the pooled module z over every
   drug-dose, the per-line spread.
2. **Lists.** A list shows the first k rows of its stated order and says "k of N" and which file holds all N rows.
   The order is a value (stated), then the entity key; rows equal on value share a rank. No flag, threshold or q value
   adds, removes or moves a row.
3. **Flags.** Flags are shown as ids with the registry rule and thresholds in effect; they mark, they never select.
4. **Cross-references.** Annotations (HGNC, UniProt, ChEMBL, Tahoe metadata, STRING, gene sets, genotype records,
   published S / G2M lists) are shown after the numbers in blocks marked Cross-reference. Lists compiled for this
   suite (drug classes, control sets, line controls, the proteasome name pattern) appear only with
   `--with-suite-lists`.
5. **Computed on display.** (a) predicted z of a token at a drug-dose = dot product of the stored drug-dose vector and
   gene vector (embed); (b) baseline specificity of token g in line l = log2(baseline_cpm[g, l] + 1) minus the median
   over the other lines of log2(baseline_cpm + 1); (c) signature score of a drug-dose = mean clipped z (at +-10) over
   the measured up tokens minus over the measured down tokens, with p = (1 + number of the 1,000 expression-decile
   matched random sets scoring at least as high) / 1,001, random sets drawn without replacement with a seed from the
   query's keys; (d) per-line agreement of two tokens = Pearson r of their per-line lfc over the drug-doses with both
   values (n >= 5), over every drug-dose and over embed's fit set side by side; (e) the cosine of two tokens not stored
   by relations is computed by the relations function on the stored unit vectors.
6. **Files.** The vault (Obsidian notes, one per token with reads, one per tie group of identical tokens, one per drug,
   line, plate and module), the gene map (one HTML page with data parts above 20 MiB), the explorer (a static site: a
   web volume and data volumes of at most 4,500 MiB each, TSF1 shards addressed by the keys), and the look-ups and
   dossier (console text, nothing written).

The physics tabs of the gene map: [DESIGN-physics.md](DESIGN-physics.md). The display parameters (rows shown before
each "k of N" line) are listed in [method.md](method.md#parameters-of-the-surfaces).
