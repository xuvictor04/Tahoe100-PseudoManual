# Objectivity plan: brief for the rebuild

This folder holds the plan that converts the suite (branch `finalized`, base commit e1e107c) so its outputs are
objective and as raw as possible. A first implementation (16 packages, rounds 1-7) was lost with its container
before it was pushed. This brief records everything known from that attempt, so the plan can be rebuilt and the
mistakes the reviews found are designed out from the start. Everything in `plan/` is committed and pushed often.

## 1. The user's requests (verbatim, binding)

Standing requests:
- "The overall project is not searchable or friendly." An HTML explorer linking all information, with each drug's raw
  corrected info accessible. "DO NOT HIDE INFO, like what we saw with MG53."
- Search a gene and see its effects and correlations across cell lines and drugs.
- "If there is a reason to doubt, do not remove, rather alert."
- "I do not want an AI to be re-adding things, I want it to be done by code."

Objectivity requests:
- "Is there any interpretive material within? The only interpretation allowed is mathematical (and done uniformly).
  The actual analysis should be done and sent to appropriate experts. Nothing should be excluded changed or modified
  beyond the initial mathematical sorting and organization. Also describe all that can be considered as analysis done
  within the suite. The results should otherwise be all as raw as possible."
- "The core idea is that there should be no subjective interpretation. Everything must be objective. Something like
  exclusion on the basis that it may be involved in another system is highly subjective. Nothing should be removed. At
  most things can be flagged."
- "Yes, everything must be purely number based. It should be in the rigor that even if drugs genes or some other stuff
  were labeled different (ie swapped around or replaced with a random label) things would be analyized similarly. Only
  after that, can things like cross referencing be applied and only as a flag, with no affect on the data otherwise.
  Flags should have no impact."

Decisions the user made (binding):
- D1: keep the corrections (plate factor, well-position correction, etc.) and save the uncorrected value beside each
  corrected one ("twins").
- D2: genotype and drug-target comparisons go in a separate cross-reference table, with no arrows, signs or grades.
- D3: remove the vault_seed prose and the whole AI literature-review layer (`tahoemap/review`, its agents, skills and
  verdicts); keep the numeric dossiers.
- D4: the vehicle is identified by the 'DMSO' prefix of the drug label, with an option to name it.
- D5: "Every layer, every token": every gene token is kept in every layer. Tokens with zero reads are flagged
  'no reads in the source'. Explorer data may be split over several GitHub data repositories.

Defaults implemented for the open questions (the user has not answered them; each is an option):
- arrays stored as float32; keep both well tensors R and R_W0 (about 34 GB at real size) unless `--no-well-tensor`;
- the AI-compiled lists are off by default (see 3.6); tests carry no minimum-size filters;
- the plate factor is the median over every token.

## 2. Constraints

- API keys are never written to disk or logs; never call the Anthropic API with a real key.
- No model identifiers in code, commits, docs or artifacts. The Tahoe metadata column 'gpt-notes-approval' is a
  dataset column name: it is allowed in code that names it (to exclude it), not as text the suite writes.
- Python 3.10+, lines <= 120 characters. The user's PC is Windows: memory-mapped files must be closed before a rename
  or delete, paths compared with normcase/realpath, both path separators accepted.
- Machine for tests here: 4 CPUs, 15 GB RAM. The user's PC runs the real data.
- Real size: Tahoe-100M, 50 cell lines x 379 drugs x 3 doses (1,132 drug-dose rows incl. the vehicle), 14 plates x 96
  wells, ~96 M cells; about 62,713 gene tokens (G). Memory targets are set by `--memory-gb`; disk need at defaults was
  estimated at ~220 GB free.
- The repo is public. Push only to `finalized` (the user wants frequent pushes). The user's PC must not pull
  `finalized` until the integration round passes.

## 3. Design from the first attempt (reuse unless a reason is written down)

### 3.1 Architecture rules
- A1: the numeric core reads only counts and the experimental design (which well holds which line, drug, dose,
  plate). No name, annotation, name pattern, curated list or label order influences any number. Test: relabel
  genes, drugs, lines and plates (consistently, randomly, permuted) and every numeric output is identical up to the
  relabelling (relative 1e-6; bit-identical where possible).
- A2: cross-references (gene annotations, ChEMBL targets and mechanisms, genotype, published gene lists, curated
  lists) are applied only after the numbers, in a separate xref layer, through a registry (`xref_registry.py`).
- A3: flags are inert. They are computed from finished numbers or from cross-references and written only into flag
  columns (flag ids, flag text, flag tallies, flag records). No numeric value, row, order, cut or file depends on a
  flag or on a flag threshold. Test: blank flags, random flags, extreme thresholds: every non-flag output identical.
- A4: nothing is removed. Every token, drug-dose, line, well, pair and test is written. Capped lists state "k of N"
  and the full list is saved elsewhere.
- A5: no interpretation: no arrows, signs-as-verdicts, grades, "probable", "likely", "mechanism", "clean", "novel",
  "driver" or similar words in outputs; numbers and their definitions only.
- A6: label-free seeds and orders: seeds come from constants and sizes; ties are broken by data (keys below) or
  marked as ties, never by names.

### 3.2 Contract modules (package `contract`, version 2.0.0)
- `tahoemap/common.py`: dims, chunk sizes (`TAHOEMAP_TEST_CHUNKS=min|7` for tests), memory and disk preflight
  (`mem_need`, `disk_need`, temporaries reported separately), atomic writes, vehicle rule (D4).
- `tahoemap/flags.py` + `tahoemap/data/flags_registry.json`: every flag id with rule, source, level, template;
  `flags.mask`; test modes `TAHOEMAP_FLAGS_TEST=blank|random:<seed>` (random masks seeded per id and level) and
  `TAHOEMAP_FLAG_THRESHOLDS=extreme` (negative ints x1000). `docs/flags.md` is generated from the registry.
- `tahoemap/schema.py`: one FileSpec per output file: columns, dtypes, keys, axes, and a role per column (9 roles:
  key, value, twin, statistic, flag, flag_text, flag_tally, flag_record, xref ...), `FT_COLUMNS`, `AXES`,
  `KEY_ENTITY`. Arrays get key roles by entity. Every axis name is unique (lesson: axis S was used for two things).
- `tahoemap/keys.py`: label-free keys. gene_key = (reads_total desc, data_digest); data_digest is 128-bit,
  order-independent, computed in effects pass 1; `keys.digest_ranks`; plate_rank, well_key, line_key, dd_key, vp_key,
  each with tie marks (tied plates' wells marked; dd_key/vp_key marks propagate); `compound_halves`;
  `label_free_seed`. Tokens with identical data form a `gene_key_tie_group`.
- `tahoemap/xref_registry.py`: what each xref part reads and writes; `check_numeric_tree`.
- `tahoemap/cli.py`: stages and options (`--vehicle`, `--with-suite-lists`, `--with-tahoe-de`, `--no-well-tensor`,
  `--xref-parts`, `--memory-gb`, `--redo`, `--to`, `--skip`, `--offline`); `tahoe status`.

### 3.3 Stage order
build, effects, tensor, tables, embed, relations, graph, comparisons (replaces direction), then reference, xref
(parts: effects, crossref, genotype), validate, vault, map, explorer; plus look-ups (`query.py`), export, dossiers.
The numeric stages (up to comparisons) never read reference or xref outputs.

### 3.4 D1 twins
Every corrected value keeps its uncorrected twin: R_W0 beside R, DDL_lfc_W0, VPL_lfc_W0, DD_lfc_W0, z_unscaled beside
z, call_unscaled beside call, q unscaled, response_uncorrected, abundance_uncorrected, diff_uncorrected, unadjusted
twins of adjusted level tests, rz / R_raw.

### 3.5 Removed (D3) and moved
- `tahoemap/review/` (agents, skills, runner, verify, tools, history, keys, fake, definitions) and
  `tahoemap/vault_seed/` are deleted; numeric dossiers move to a surfaces module (`tahoemap/surfaces.py`).
- Tahoe's drug metadata column 'gpt-notes-approval' (AI-written text in the source) is never read or copied;
  `sources.json` records why.
- `direction.py` / `direction_view.py` are replaced by `comparisons.py` / `comparisons_view.py` (no arrows, signs or
  grades; D2 tables in xref). Lesson: vault, html_map and query imported direction_view at module top and broke when
  comparisons landed. Keep the old modules importable (or convert their consumers in the same round).
- Source tables no stage reads (Tahoe's own pseudobulk DE tables, the per-cell metadata) are listed in
  build_info.json `source_tables_not_read` and named in method.md; `--with-tahoe-de` copies the DE table verbatim into
  `xref/effects/tahoe_pseudobulk_de/`.

### 3.6 AI-compiled lists
The 19 `control_sets.json` lists, the 5 line controls, the proteasome rule, `drug_classes.json` and `NAME_PATTERN_RE`
are off by default; `--with-suite-lists` turns them on, labelled as suite lists, in the xref layer only. Published
lists (e.g. Tirosh 2016 S / G2M genes in `tahoemap/data/gene_set_lists.json`) are cross-references matched by symbol.

### 3.7 Test drivers (package `harness`)
`tests/test_invariance.py` (variants R random labels, N new names, K consistent renaming, P permuted order, D vehicle
named differently, S, X), `tests/test_inert.py` (blank, random, extreme, min_cells), `tests/test_scale.py` (real
width, `--genes --zero --low`), `tests/compare_outputs.py`, `tests/relabel_synthetic.py`,
`tests/make_synthetic_tahoe.py` (`--plants core`, `--extra-tokens`, `--zero-read-tokens`, `--low-read-tokens`),
`tests/test_contract.py` (schema_complete, numeric_clean, keys, ft_roles, signatures, xref_inert,
numeric_beside_xref). Each package has its own rules test (`test_core_rules`, `test_tables_rules`,
`test_relations_rules`, `test_comparisons`, `test_xref`, `test_xref_genotype`, `test_validate_rules`,
`test_surfaces_rules`, `test_vault`, ...).

### 3.8 Packages and rounds
| Round | Packages |
|---|---|
| 1 | contract, harness |
| 2 | core, surfaces-base |
| 3 | tables, reference |
| 4 | space (embed, relations, graph), docs |
| 5 | comparisons, xref |
| 6 | validate-genotype, vault |
| 7 | map, lookups |
| 8 | explorer-export |
| 9 | integration (full runs, all invariance/inert/scale tests at real width, run_tests, docs numbers, PC upgrade test) |

Protocol: each package is built in its own worktree on branch obj/<pkg> from `finalized`, changes only the files it
owns, writes requests for other owners' files to `plan/requests/<from>--<n>.md` (FROM, TARGET FILE, OWNER PACKAGE,
STATUS lines) and a delivery to `plan/deliveries/<pkg>.md`. An independent review checks it against the rules; a fix
step answers the review; a land step squash-merges it into `finalized`, runs fast checks and pushes. After each round
an amendment step applies open requests against landed packages and pushes.

## 4. Lessons from the first attempt (design these in from the start)

Test harness:
- compare_outputs: tie groups relax only their order column; (entity, rank) ties compared as whole-row multisets (a
  looser rule hid label and value swaps). Files that were not compared are never counted as identical; a surface
  passes only when every unit was compared; counts by status in every check text.
- Volatile keys are exact names (seconds_per_pass, peak_rss_mb, peak_private_gb, minutes, disk_bytes, ...), never
  broad suffix or "flag" patterns. JSON flag keys are left out by their schema role only.
- Key-holding arrays and key-list columns are compared after mapping their values; included-column lists compared as
  sorted multisets; graph edges as unordered pairs; xref chrom_lo/chrom_hi sided with the gene pair.
- Tokens with identical data (one gene_key tie group) are paired by a data order (space order) in the invariance
  tests; genotype `target` is mapped by its kind.
- The xref layer is evaluated by role in every variant (it must not be always PASS). In variant K, xref columns that
  read label text by rule (name rules such as name_without_bracket_suffix; published lists matched by symbol) are
  rule-caused differences, listed beside the rule; every other K difference is a FAIL.
- numeric_beside_xref and validate_inert compare JSON without run facts.
- The dd_key check must rename drugs too and include negative controls (it was vacuous).
- ft_scan (flag-threshold reads) must catch attribute and import-alias reads and scan every module; flag thresholds
  are read only inside FLAG_FUNCTIONS (no literal thresholds elsewhere).
- test_scale compares disk_need outputs without temporaries; temporaries are listed separately.
- A deletion check must treat a folder holding only `__pycache__` as absent.
- Toy fixtures must write the same `_parts.json` format as the real stage (row_group_genes).

Core and tables:
- Close memory maps before os.replace/delete (Windows), including in flush loops.
- Never build a whole D x G float64 array; chunk by `common.chunk_size(memory_gb)`; slice columns before indexing rows.
- row_context means/maxima over wells with a value (NaN must not propagate).
- Tie-breaks by label-free keys, never plate-name or file order.
- mem_need counted from the arrays held at once with the smallest chunks (interpreter ~0.08 GB); disk_need lists
  temporaries ('tmp:' entries).
- Readers of partitioned tables must filter rows even when the caller's columns leave out the key columns.
- q underflow: write log10_q beside q; print q via the log10 form.
- No interpretation words in docstrings or README texts either.

Space, comparisons, xref, validate:
- Krylov SVD memory estimates include the Rayleigh-Ritz copies; flag text is built per chunk, not all at once.
- comparisons level_pairs (18.4 M rows at real size): memory-mapped columns written in blocks; BH via a sorted copy in
  blocks (~8 B/test); mem_need must match (the first version needed 5-7.5 GB while reporting 1.6 GB).
- validate set_pairs streamed in blocks (the first version needed ~19.8 GB at 3,000 sets).
- xref `run()` must keep the info.json / README blocks of parts run in earlier calls.
- genotype_comparisons rows sorted (kind, target, group), row groups never spanning two kinds; genotype gene order
  label-free; own-permutation p has a floor of 1/(perms+1) (note: exact enumeration when the number of arrangements is
  small is uniform and removes the floor; decide in the spec).
- Identical-data tokens get one signed-map position in the graph.
- Registry texts and templates avoid interpretation words; flag text never glues a label to a word.

Process:
- Land check: judge each model-name grep hit (dataset column names are allowed).
- Builds keep a NOTES.md progress log and commit often (container restarts kill background runs).
- Requests sit in `plan/requests/`, deliveries in `plan/deliveries/`, everything committed and pushed.
- Usage: rounds 3-5 took ~10 M subagent tokens and ~11 h; rounds 6-7 ~5 M and ~8 h, then hit the weekly limit.
